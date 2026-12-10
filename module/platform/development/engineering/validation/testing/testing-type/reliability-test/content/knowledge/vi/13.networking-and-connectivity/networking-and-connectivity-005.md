# TLS handshake thất bại và chứng thư không còn hợp lệ

Một kết nối TLS chỉ được thiết lập khi hai đầu thống nhất phiên bản giao thức và thuật toán mật mã, hoàn tất trao đổi khóa, đồng thời xác thực danh tính của peer theo chính sách tin cậy. Vì vậy, dịch vụ vẫn có thể hoạt động ở tầng TCP nhưng request thất bại ngay trong TLS handshake: máy chủ gửi chứng thư hết hạn, tên host không khớp, chuỗi chứng thư thiếu CA trung gian, client không tin CA phát hành, chứng thư client không hợp lệ trong mTLS, hoặc hai bên không có bộ cipher/protocol chung.

Trong kiểm thử độ tin cậy, TLS handshake không chỉ là chi tiết bảo mật. Nó là điều kiện sẵn sàng của mọi request mới, của kết nối tới dependency và của quá trình khởi động, failover hoặc certificate rotation. Một lỗi chứng thư có thể làm toàn bộ node không nhận được traffic mới; lỗi cấu hình chỉ trên một node có thể khiến load balancer trả lỗi ngắt quãng; OCSP/CRL không truy cập được có thể làm handshake chậm hoặc thất bại theo chính sách xác minh. Nếu kiểm thử chỉ ping TCP hoặc gọi endpoint health không thực hiện TLS thật, nhóm có thể bỏ sót lỗi này.

Bài học này trình bày cách đọc handshake, phân loại nguyên nhân, thiết kế test cho chứng thư và mTLS, quan sát lỗi trong Java, mô phỏng có kiểm soát, kiểm tra certificate rotation và chứng minh phục hồi theo SLI/SLO, RTO/RPO. Mục tiêu là phát hiện lỗi xác thực sớm, giữ nguyên nguyên tắc fail-closed và chứng minh ứng dụng phục hồi mà không bỏ qua kiểm tra chứng thư.

## 1. TLS handshake đảm nhiệm những gì?

TLS (Transport Layer Security) thiết lập một kênh được mã hóa và xác thực giữa hai peer. Trong kết nối HTTPS thông thường, client là bên khởi tạo handshake và server chứng minh danh tính bằng chứng thư máy chủ. Với mutual TLS (mTLS), server cũng yêu cầu client chứng minh danh tính bằng chứng thư client.

Một handshake thành công thường cần các nhóm điều kiện:
- Hai bên có phiên bản TLS tương thích.
- Hai bên chọn được cipher suite và các tham số trao đổi khóa phù hợp.
- Thuật toán chữ ký và nhóm khóa được hỗ trợ.
- Server cung cấp chứng thư và thông tin chain đủ để client xây dựng đường dẫn tin cậy.
- Client xác minh chain, thời hạn, mục đích sử dụng và danh tính host.
- Nếu bật mTLS, server xác minh chứng thư client theo trust policy riêng.
- Các thông điệp xác nhận handshake hoàn tất và khóa phiên được thiết lập.

TLS 1.2 và TLS 1.3 có trình tự, mức độ mã hóa và cách thương lượng khác nhau. Không nên suy luận rằng mọi bản ghi hoặc alert xuất hiện theo cùng một thứ tự. Trong TLS 1.3, phần lớn handshake sau ServerHello được mã hóa; TLS 1.2 có cách truyền một số thông điệp khác. Khi phân tích, phải biết phiên bản đang được thương lượng thay vì chỉ đối chiếu một sơ đồ tổng quát.

Sơ đồ khái niệm:

~~~text
Client                                      Server
  | -------- TCP connect ------------------> |
  | -------- ClientHello ------------------> |
  | <------- ServerHello ------------------- |
  | <------- Certificate / proof ----------- |
  |         (server authentication)          |
  | -------- validate chain + hostname       |
  | <------- Finished ----------------------- |
  | -------- Finished (nếu cần) ------------ |
  | ======== TLS application data ========== |
~~~

Sơ đồ rút gọn để giải thích vai trò, không phải trace byte-for-byte cho mọi TLS version. Nếu dùng mTLS, server gửi yêu cầu chứng thư client và client gửi certificate/proof tương ứng theo phiên bản và cấu hình.

## 2. Phân biệt TCP connect, TLS handshake và request nghiệp vụ

Ba giai đoạn này có kết quả độc lập:

| Giai đoạn | Điều được xác nhận | Ví dụ lỗi |
|---|---|---|
| TCP connect | Có thể mở socket tới địa chỉ/port | Connection refused, timeout, route failure |
| TLS handshake | Có thể thương lượng và xác thực kênh | Certificate expired, unknown CA, protocol mismatch |
| Application request | Ứng dụng xử lý request sau khi TLS hoàn tất | HTTP 401/500, business validation, dependency error |

TCP connect thành công không chứng minh TLS thành công. Ngược lại, TLS handshake thành công cũng không chứng minh ứng dụng sẵn sàng xử lý nghiệp vụ. Health check chỉ kiểm tra TCP hoặc chỉ kiểm tra process có thể báo healthy trong khi mọi request HTTPS mới đều thất bại.

Thiết kế probe theo lớp:
1. TCP probe xác nhận listener có thể nhận kết nối.
2. TLS probe thực hiện handshake và xác minh certificate chain cùng hostname như client thực.
3. Application probe gửi request có ý nghĩa và xác nhận response contract.
4. Dependency probe xác minh những TLS connection outbound quan trọng.

Không dùng tùy chọn bỏ qua certificate verification như curl insecure, trust-all TrustManager hoặc tắt hostname verification để biến lỗi TLS thành success. Các cách đó loại bỏ chính điều kiện đang cần kiểm thử và có thể che giấu lỗi production.

## 3. Cách client xác minh chứng thư máy chủ

Chứng thư leaf thường chứa public key và danh tính của server. Chứng thư được CA ký; một hoặc nhiều intermediate CA nối leaf tới trust anchor mà client tin cậy.

Client thường kiểm tra:
- **Path building:** có thể tạo chuỗi chữ ký từ leaf tới trust anchor hợp lệ không?
- **Signature:** chữ ký chứng thư có xác minh được bằng public key của issuer không?
- **Validity:** thời gian hiện tại nằm trong Not Before và Not After không?
- **Hostname:** SAN của chứng thư có khớp hostname client yêu cầu không?
- **Key usage:** key có được phép dùng cho mục đích tương ứng không?
- **Extended key usage:** chứng thư có mục đích serverAuth hoặc clientAuth phù hợp không?
- **Basic constraints và policy:** CA/intermediate có quyền phát hành theo path constraints và policy không?
- **Revocation:** chứng thư có bị thu hồi theo chính sách CRL/OCSP của client không?
- **Algorithm policy:** thuật toán, độ dài khóa và chữ ký có được runtime chấp nhận không?

Một chứng thư có chữ ký hợp lệ vẫn có thể không được chấp nhận nếu hết hạn, sai hostname, sai EKU hoặc chain không dẫn tới trust anchor. Cần đọc toàn bộ nguyên nhân thay vì kết luận đơn giản “certificate invalid”.

## 4. Hết hạn và chưa tới thời điểm hiệu lực

Mỗi chứng thư X.509 có hai mốc Not Before và Not After. Client so sánh các mốc này với đồng hồ hệ thống khi xác minh.

Hai lỗi thường gặp:
- **Expired:** thời điểm hiện tại muộn hơn Not After.
- **Not yet valid:** thời điểm hiện tại sớm hơn Not Before.

Nguyên nhân có thể là:
- Certificate rotation không chạy hoặc renewal thất bại.
- Secret/certificate cũ vẫn được mount vào một số pod.
- Một node không reload keystore sau khi gia hạn.
- Đồng hồ hệ thống lệch do NTP/time synchronization lỗi.
- Certificate được phát hành với Not Before ở tương lai nhưng rollout bắt đầu quá sớm.
- Client hoặc server có clock skew vượt quá tolerance được cấu hình.

Kiểm tra thời gian UTC trên client, server, container và hệ thống cấp chứng thư. Không tự tăng clock tolerance rộng để che lỗi đồng bộ thời gian. Trong test, dùng chứng thư fixture có thời hạn ngắn và thời điểm được kiểm soát; không chờ chứng thư production hết hạn mới xác minh cảnh báo.

## 5. Hostname không khớp và Subject Alternative Name

Hostname verification xác minh danh tính server mà client định kết nối. Client hiện đại dựa vào Subject Alternative Name (SAN), gồm DNS name hoặc IP address phù hợp. Không nên dựa vào Common Name (CN) như một fallback phổ quát.

Ví dụ:
- Client gọi api.test.example; chứng thư có SAN api.test.example: phù hợp.
- Client gọi api.test.example; chứng thư chỉ có SAN gateway.test.example: không phù hợp.
- Client gọi bằng IP; chứng thư chỉ có DNS SAN: thường không phù hợp nếu không có IP SAN tương ứng.
- Client gọi service alias nội bộ nhưng certificate chỉ có public hostname: cần quyết định rõ hostname nào là danh tính hợp lệ.

Lỗi này thường xuất hiện sau thay đổi DNS, ingress, service discovery, reverse proxy hoặc load balancer. Test phải dùng đúng hostname mà application client cấu hình, không chỉ kiểm tra trực tiếp IP backend.

SNI (Server Name Indication) cho phép client gửi tên server trong ClientHello để server chọn certificate phù hợp khi nhiều hostname dùng chung một listener. Nếu SNI thiếu hoặc sai, server có thể trả default certificate; handshake sau đó thất bại do SAN mismatch. Hãy kiểm tra cả SNI và hostname verification, vì chúng là hai chức năng liên quan nhưng không đồng nhất.

## 6. Chain không đầy đủ, CA không tin cậy và sai cấu trúc chứng thư

Các lỗi chain thường gặp:
- Server chỉ gửi leaf certificate, thiếu intermediate CA cần thiết.
- Intermediate hết hạn hoặc bị thay bằng phiên bản không tương thích.
- Leaf được ký bởi CA không có trong truststore của client.
- Intermediate không có Basic Constraints phù hợp hoặc path length bị vi phạm.
- Chữ ký không xác minh được hoặc certificate file bị hỏng.
- Truststore của một node khác với các node còn lại.
- Ứng dụng dùng truststore cũ sau khi CA được thay thế.

Server thường cần gửi leaf cùng intermediate cần thiết; trust anchor thường được cấu hình trong truststore của client. Không mặc định rằng mọi client sẽ tự tìm intermediate qua AIA hoặc có thể tải chúng từ Internet. Cần kiểm tra chain mà server thực sự gửi trong handshake.

Khi chuyển CA, dùng giai đoạn overlap có kế hoạch:
1. Thêm CA mới vào truststore client trong khi vẫn tin CA cũ.
2. Xác minh mọi client instance đã nhận truststore mới.
3. Triển khai server certificate chain được CA mới ký.
4. Kiểm tra handshake trên mọi node và vùng.
5. Chỉ loại CA cũ sau khi không còn server/client hợp lệ nào phụ thuộc nó.

Nếu bỏ CA cũ quá sớm, rollout có thể làm các client cũ không kết nối được. Nếu giữ CA cũ vô thời hạn, phạm vi tin cậy rộng hơn dự kiến. Ghi rõ owner, thời điểm và điều kiện kết thúc overlap.

## 7. Key Usage, Extended Key Usage và thuật toán

Certificate có thể có chain hợp lệ nhưng vẫn sai mục đích. Với TLS server, client thường mong đợi EKU serverAuth; trong mTLS, server có thể yêu cầu clientAuth. Key Usage, EKU, Basic Constraints và policy cần phù hợp với vai trò của chứng thư.

Một số trường hợp:
- Client certificate chỉ có serverAuth, không có clientAuth.
- Leaf certificate bị phát hành nhầm với CA:TRUE.
- Key Usage không cho phép thao tác chữ ký cần thiết.
- Khóa quá yếu hoặc thuật toán chữ ký bị runtime/security policy từ chối.
- Chứng thư dùng thuật toán đã bị vô hiệu hóa trong phiên bản JDK hoặc crypto policy mới.

Khi runtime được nâng cấp, security policy có thể thay đổi dù file certificate không đổi. Vì vậy, regression test cần chạy trên đúng JDK, TLS provider, security configuration và container image sẽ phát hành.

Không chỉ assert rằng certificate parser đọc được file. Hãy thực hiện handshake thật bằng client/server runtime mục tiêu.

## 8. mTLS: chứng thư client không hợp lệ

Trong mTLS, server yêu cầu client gửi certificate để xác thực danh tính. Lỗi có thể xảy ra ở cả hai phía:
- Client không có private key tương ứng hoặc không tìm thấy certificate phù hợp.
- Client gửi certificate hết hạn, sai chain hoặc sai EKU.
- Server không tin CA phát hành client certificate.
- Server yêu cầu certificate nhưng client không gửi.
- Certificate selection chọn nhầm alias khi keystore chứa nhiều key entry.
- Truststore server chưa được cập nhật sau khi đổi CA client.
- Certificate rotation chỉ cập nhật một phần worker hoặc pod.

Phân biệt **keystore** và **truststore**:
- Keystore phía client thường chứa private key cùng certificate chain mà client trình bày.
- Truststore phía server chứa CA hoặc trust anchor dùng để xác minh client certificate.
- Với kết nối outbound TLS thông thường, client cũng cần truststore để xác minh server certificate.

Không chia sẻ private key trong log, artifact hoặc test report. Dùng certificate/key fixture riêng cho test, giới hạn quyền đọc và hủy chúng sau khi kết thúc. Không sao chép private key production vào test environment.

## 9. SNI, ALPN, phiên bản TLS và cipher mismatch

Không phải mọi handshake failure đều là lỗi chứng thư. Các nguyên nhân thương lượng gồm:
- Client chỉ bật TLS version mà server không hỗ trợ.
- Không có cipher suite chung.
- Không có nhóm key exchange hoặc signature algorithm tương thích.
- Server chọn certificate không phù hợp do SNI.
- ALPN không có protocol chung, ví dụ client yêu cầu h2 nhưng server chỉ chấp nhận protocol khác.
- Proxy hoặc TLS terminator cấu hình khác với backend mà nhóm nghĩ đang kiểm tra.

Các alert có thể gặp gồm protocol_version, handshake_failure, no_application_protocol, unknown_ca, certificate_expired, bad_certificate hoặc certificate_required. Alert và exception cụ thể phụ thuộc phiên bản TLS, vị trí lỗi, runtime và cách peer đóng kết nối. Không dựa vào một alert đơn lẻ để suy ra nguyên nhân duy nhất.

Khi debug, ghi lại:
- Client/server TLS version thực tế.
- Cipher suite và ALPN được thương lượng nếu handshake thành công.
- SNI/hostname client dùng.
- Certificate fingerprint/serial và SAN của leaf mà server trả.
- Chain issuer/subject và thời hạn.
- Runtime/provider và cấu hình security.
- Peer/endpoint/node cụ thể xảy ra lỗi.

Không ghi private key, session secret hoặc dữ liệu nhạy cảm. TLS debug log có thể chứa metadata nhạy cảm; chỉ bật trong môi trường cô lập và thời gian ngắn, giới hạn quyền truy cập và xóa theo chính sách lưu trữ.

## 10. OCSP, CRL và kiểm tra thu hồi

Certificate revocation là một chiều kiểm tra riêng với validity period. CA có thể thu hồi chứng thư trước Not After, ví dụ private key bị lộ hoặc certificate được cấp sai.

Cơ chế phổ biến:
- **CRL:** danh sách chứng thư bị thu hồi do CA phát hành.
- **OCSP:** client hỏi responder trạng thái một certificate.
- **OCSP stapling:** server gửi kèm response OCSP đã được ký, giảm việc client phải truy vấn trực tiếp responder trong một số cấu hình.

Kiểm tra thu hồi có thể ảnh hưởng availability nếu client cần truy cập responder nhưng DNS/network/proxy không sẵn sàng. Hành vi khi responder unreachable tùy policy: soft-fail có thể tiếp tục trong một số trường hợp; hard-fail có thể từ chối handshake. Không mặc định tất cả runtime đều dùng cùng policy.

Scenario cần xác định rõ:
- Chứng thư đã bị thu hồi.
- OCSP responder unreachable hoặc timeout.
- CRL cũ hoặc không thể tải.
- OCSP response hết hạn hoặc không hợp lệ.
- Stapling thiếu, stale hoặc sai certificate.
- Client dùng cache trạng thái cũ.

Đặt policy security rõ ràng và test đúng policy thực tế. Không tắt revocation checking chỉ để làm test pass. Khi test responder outage, xác minh handshake behavior đúng policy, latency có giới hạn và cảnh báo đủ rõ.

## 11. Proxy, load balancer và TLS termination

Một đường kết nối có thể có nhiều TLS hop:

~~~text
Application Client
   | TLS leg A
   v
Ingress / Load Balancer
   | TLS leg B (nếu re-encrypt)
   v
Backend Service
~~~

Nếu TLS termination xảy ra ở ingress, client xác minh certificate của ingress; backend có thể dùng TLS riêng hoặc plain TCP tùy thiết kế. Khi có re-encryption, phải test cả hai leg. Một certificate hợp lệ ở ingress không chứng minh certificate backend hợp lệ.

Các nguồn sai lệch thường gặp:
- Một load balancer node còn certificate cũ.
- Một availability zone trả chain khác.
- SNI routing gửi tới virtual host mặc định.
- TLS inspection proxy thay certificate bằng CA nội bộ mà client không trust.
- Backend certificate rotation không đồng bộ với truststore của proxy.
- Health check của load balancer không xác minh certificate giống traffic thật.

Dùng test từ đúng network path của ứng dụng và kiểm tra mọi node/zone. Nếu có thể, ghi lại certificate fingerprint theo từng endpoint để phát hiện node drift. Không giả định một lần handshake thành công trên một node đại diện cho toàn fleet.

## 12. Lỗi TLS trong Java: đọc exception và cấu hình

Java JSSE thường báo các exception như:
- SSLHandshakeException: handshake không hoàn tất; cần đọc cause và peer alert để biết nguyên nhân.
- CertificateExpiredException: chứng thư đã hết hạn.
- CertificateNotYetValidException: chứng thư chưa có hiệu lực.
- CertificateException: lỗi xác minh hoặc xử lý certificate.
- SSLPeerUnverifiedException: peer không được xác minh trong ngữ cảnh yêu cầu.
- UnknownHostException: lỗi DNS trước khi TLS handshake bắt đầu.
- SocketTimeoutException: có thể là timeout ở kết nối hoặc đọc dữ liệu; phải xác định giai đoạn.

Không phải mọi certificate error đều được ném thành đúng một lớp exception ở mọi JDK/provider. Một số client library bọc exception trong CompletionException, IOException hoặc wrapper riêng. Log cả cause chain, exception type và endpoint; không log secret.

Ví dụ xử lý lỗi theo cách không bỏ qua xác minh:

~~~java
try {
    HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

    // Chỉ xử lý response sau khi TLS handshake hoàn tất.
    verifyBusinessResponse(response);
} catch (SSLHandshakeException ex) {
    logTlsFailure(endpoint, rootCauseType(ex), correlationId);
    throw new DependencyTlsUnavailableException(
        "TLS handshake to dependency failed", ex);
}
~~~

client, request, verifyBusinessResponse, logTlsFailure và exception nghiệp vụ là thành phần minh họa. Không chuyển certificate failure thành retry vô hạn. Retry chỉ có ý nghĩa khi có điều kiện phục hồi dự kiến, có backoff/jitter và budget; lỗi cấu hình certificate không tự biến mất sau một lần retry.

## 13. Xác minh chứng thư và chain trước khi triển khai

Checklist kiểm tra certificate artifact:
1. Đọc subject, issuer, serial, fingerprint, SAN và validity.
2. Xác minh leaf được ký bởi intermediate đúng.
3. Kiểm tra chain đầy đủ mà server sẽ gửi.
4. Kiểm tra Key Usage, EKU và Basic Constraints.
5. Kiểm tra thuật toán chữ ký, key size và policy runtime.
6. Kiểm tra SAN khớp DNS name/IP thực tế.
7. Kiểm tra truststore ở tất cả client/server instance liên quan.
8. Kiểm tra private key khớp public key của leaf.
9. Kiểm tra quyền truy cập file/secret và thời điểm mount.
10. Thực hiện handshake bằng runtime thực tế, không chỉ parse certificate.

Các công cụ như keytool và openssl hữu ích để đọc certificate, chain và TLS handshake. Ví dụ:
- **keytool -printcert -file server-cert.pem** để xem thông tin chứng thư.
- **keytool -list -v -keystore truststore.p12 -storetype PKCS12** để kiểm tra truststore.
- **openssl x509 -in server-cert.pem -noout -subject -issuer -dates -ext subjectAltName** để đọc thuộc tính leaf.
- **openssl s_client -connect host:443 -servername host -showcerts -verify_return_error** để kiểm tra handshake và chain từ một điểm mạng cụ thể.

Cú pháp và output phụ thuộc phiên bản OpenSSL/JDK. Không gửi password keystore trên command line hoặc ghi vào shell history; dùng secret injection phù hợp. Chạy lệnh từ đúng network segment và với đúng SNI. Một kiểm tra OpenSSL thành công không thay thế test bằng Java runtime nếu production client dùng truststore/provider khác.

## 14. Thiết kế fixture TLS an toàn cho test

Dùng một CA test riêng và chứng thư dùng một lần cho môi trường cô lập. Bộ fixture nên có:
- Test root CA và intermediate CA.
- Server certificate hợp lệ cho hostname kiểm thử.
- Certificate hết hạn và certificate chưa tới Not Before.
- Certificate có SAN sai.
- Leaf do CA không được trust ký.
- Chain thiếu intermediate.
- Certificate sai EKU/Key Usage.
- Certificate bị thu hồi cùng dữ liệu OCSP/CRL tương ứng nếu test revocation.
- Client certificate hợp lệ, hết hạn, sai CA và không có client certificate cho mTLS.

Không dùng chứng thư hết hạn thật hoặc private key production để tạo negative test. Tạo certificate fixture trong pipeline test hoặc secret store chuyên dụng; đặt validity dates xác định và lưu fingerprint để xác nhận đúng fixture đã được dùng.

Một test server cục bộ có thể được cấu hình với keystore fixture và hostname/SNI cố định. Client test dùng truststore riêng để mô tả trust policy. Mỗi negative scenario chỉ thay đổi một thuộc tính tại một thời điểm; nếu cùng lúc chain sai, SAN sai và certificate hết hạn thì khó xác định nguyên nhân chính.

Ví dụ kiểm tra:
1. Khởi động TLS test server với certificate hợp lệ.
2. Gọi bằng Java client có truststore test và hostname verification bình thường.
3. Xác nhận baseline handshake thành công.
4. Chuyển server sang certificate hết hạn hoặc CA không tin cậy.
5. Gọi lại cùng client và xác nhận handshake thất bại đúng loại.
6. Khôi phục certificate hợp lệ.
7. Gửi request mới và xác nhận recovery.
8. Kiểm tra log/metric không làm lộ key hoặc token.

## 15. Java: tạo SSLContext bằng truststore cụ thể

Trong Java, SSLContext có thể được khởi tạo từ KeyStore riêng để test trust policy. Ví dụ dưới đây chỉ minh họa client xác minh server bằng truststore test; nó không cài trust-all manager và không tắt hostname verification.

~~~java
KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(trustStorePath)) {
    trustStore.load(in, trustStorePassword);
}

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
    TrustManagerFactory.getDefaultAlgorithm());
tmf.init(trustStore);

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(null, tmf.getTrustManagers(), new SecureRandom());

HttpClient client = HttpClient.newBuilder()
    .sslContext(sslContext)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
~~~

Đoạn code giả định các biến path/password đã được cung cấp an toàn và import phù hợp. Không hardcode password vào source hoặc log. Hostname verification của HttpClient vẫn phải được giữ nguyên; đừng đặt property tắt endpoint identification để làm test qua.

Với mTLS, khởi tạo KeyManagerFactory từ client keystore chứa private key và certificate chain; truyền key managers cùng trust managers vào SSLContext. Dùng alias/key material riêng cho test. Kiểm tra server yêu cầu client certificate và xác minh đúng CA, EKU, validity của client certificate.

## 16. Kiểm thử mTLS và lựa chọn certificate alias

Khi keystore chứa nhiều key entry, client có thể chọn certificate không đúng theo yêu cầu của server. Cần test:
- Keystore chỉ có một client identity hợp lệ.
- Keystore có nhiều alias với CA/EKU khác nhau.
- Certificate hết hạn nằm trước certificate hợp lệ trong alias selection.
- Private key không khớp certificate.
- Server thay đổi acceptable CA list.
- Client không có certificate phù hợp.
- Rotation client certificate trong khi connection pool đang giữ connection cũ.

Xác nhận bằng server-side log/metric certificate subject hoặc fingerprint, không chỉ dựa vào client báo kết nối thành công. Tránh log full distinguished name nếu chứa dữ liệu định danh nhạy cảm; có thể dùng fingerprint hoặc alias test.

## 17. Certificate rotation không gây gián đoạn

Certificate rotation là thay certificate hoặc key trước khi chứng thư hiện tại hết hạn. Rotation an toàn cần quản lý cả server leaf, intermediate chain, client truststore, secret distribution, process reload và connection pool.

Một quy trình thường gồm:
1. Phát hành certificate mới và kiểm tra SAN, EKU, validity, chain, key pair.
2. Cập nhật truststore client để tin CA mới trong khi CA cũ vẫn còn hiệu lực nếu cần.
3. Phân phối secret/certificate mới tới mọi instance.
4. Xác minh fingerprint và serial đang được từng instance phục vụ.
5. Reload TLS context hoặc rolling restart theo cơ chế của ứng dụng.
6. Chạy handshake probe từ các network path đại diện.
7. Chuyển traffic hoặc hoàn tất rollout.
8. Theo dõi handshake error, request error và certificate expiry.
9. Chỉ gỡ CA/certificate cũ sau khi không còn client/server hợp lệ phụ thuộc chúng.

Cần xác minh ứng dụng có hot-reload certificate thật hay chỉ đọc keystore lúc khởi động. Nếu không có hot reload, cập nhật file trên đĩa chưa chắc làm certificate mới được dùng. Connection pool và TLS session đã tồn tại có thể tiếp tục hoạt động trong khi kết nối mới thất bại; test phải tạo kết nối mới để kiểm tra handshake sau rotation.

Kiểm tra rollback: nếu certificate mới có SAN/chain sai, quy trình phải khôi phục certificate hợp lệ trước khi hết cửa sổ phục hồi. Rollback không được hạ cấp sang TLS không mã hóa hoặc tắt certificate verification.

## 18. Mô phỏng certificate fault đúng lớp

Toxiproxy hoặc TCP proxy tương đương có thể tạo latency, timeout hoặc reset trên đường truyền, nhưng không tự thay nội dung certificate trong TLS pass-through. Vì vậy, không dùng proxy TCP để khẳng định đã mô phỏng certificate expired, hostname mismatch hay unknown CA.

Chọn stimulus theo lớp:
- **Certificate expired/not-yet-valid:** cấu hình test server dùng leaf fixture với validity tương ứng.
- **Hostname mismatch:** server trả certificate có SAN khác hostname client yêu cầu.
- **Unknown CA:** dùng certificate được ký bởi test CA không có trong truststore client.
- **Missing intermediate:** cấu hình server chỉ gửi chain thiếu intermediate.
- **Revoked certificate:** dùng CA/OCSP/CRL fixture để trả trạng thái revoked.
- **mTLS client certificate invalid:** test server yêu cầu client cert và xác minh bằng test truststore; client dùng fixture sai.
- **Handshake latency/reset:** dùng proxy hoặc network fault tool để trì hoãn hoặc ngắt TCP stream.
- **Protocol/cipher mismatch:** cấu hình TLS test server và client có bộ phiên bản/thuật toán không giao nhau.

Tách certificate fault khỏi network fault trong test đầu tiên để biết nguyên nhân. Sau khi từng fault độc lập có kết quả rõ ràng, mới kết hợp ví dụ OCSP responder chậm cùng handshake load hoặc rotation trong khi có connection churn.

## 19. Kịch bản test certificate hết hạn

Mục tiêu: chứng minh client từ chối certificate hết hạn, ghi nhận lỗi có thể chẩn đoán và phục hồi sau khi server chuyển sang certificate hợp lệ.

Thiết kế:
1. Khởi động TLS test server với certificate hợp lệ.
2. Gọi qua hostname đúng và xác nhận handshake baseline.
3. Ghi fingerprint, serial, SAN và expiry của leaf.
4. Thay certificate server bằng fixture đã hết hạn; không thay truststore hoặc hostname.
5. Tạo connection mới từ client production-equivalent.
6. Xác nhận handshake bị từ chối và error được phân loại là certificate validity failure.
7. Xác minh request nghiệp vụ không được gửi qua kênh chưa xác thực.
8. Khôi phục certificate hợp lệ và reload/restart server theo cơ chế thật.
9. Tạo connection mới, xác nhận handshake và synthetic transaction thành công.
10. Đo thời gian từ phát hiện tới phục hồi và kiểm tra cảnh báo expiry.

Điều kiện đạt:
- Baseline handshake thành công.
- Certificate hết hạn bị từ chối; không có trust bypass.
- Lỗi gắn với endpoint/node và certificate fingerprint có thể truy vết.
- Retry được giới hạn; không tạo retry storm.
- Sau khi certificate hợp lệ được triển khai, kết nối mới thành công trong recovery objective.
- Không có request hoặc transaction bị ghi nhận sai trạng thái.

## 20. Kịch bản hostname mismatch và SNI sai

Mục tiêu: phát hiện certificate sai danh tính khi endpoint được gọi qua DNS alias, ingress hoặc load balancer.

Thiết kế:
1. Client gọi hostname A; server fixture ban đầu trả SAN A.
2. Xác nhận handshake thành công.
3. Cấu hình server trả certificate chỉ có SAN B hoặc dùng SNI sai để nhận default certificate.
4. Gọi lại bằng hostname A.
5. Xác nhận hostname verification thất bại.
6. Kiểm tra log ghi hostname/SNI và certificate fingerprint, nhưng không lộ dữ liệu nhạy cảm.
7. Khôi phục virtual host/SNI mapping và certificate SAN A.
8. Tạo kết nối mới và xác nhận recovery.

Test thêm trường hợp client gọi bằng IP, wildcard SAN ở ranh giới domain, alias nội bộ và nhiều virtual host trên cùng listener. Không suy rộng rằng wildcard hợp lệ cho mọi cấp subdomain; xác minh theo hostname matching rules của runtime/client thực tế.

## 21. Kịch bản CA rotation và truststore overlap

Mục tiêu: chuyển từ CA cũ sang CA mới mà không làm mất kết nối giữa các phiên bản client/server đang rollout.

Ma trận:
| Client truststore | Server leaf issuer | Kết quả kỳ vọng |
|---|---|---|
| Chỉ CA cũ | CA cũ | Thành công |
| CA cũ + CA mới | CA cũ | Thành công |
| CA cũ + CA mới | CA mới | Thành công |
| Chỉ CA mới | CA mới | Thành công |
| Chỉ CA mới | CA cũ | Thất bại có chủ đích |
| Chỉ CA cũ | CA mới | Thất bại có chủ đích |

Chạy ma trận trên từng phiên bản client và server có thể cùng tồn tại trong rollout. Ghi truststore version, CA fingerprint và server certificate fingerprint. Chỉ bỏ CA cũ sau khi xác nhận toàn bộ fleet đã chuyển sang chain mới và rollback window đã kết thúc.

## 22. Kịch bản mTLS client certificate rotation

Mục tiêu: thay client identity mà không tạo outage cho kết nối outbound tới dependency yêu cầu mTLS.

Thiết kế:
1. Server test tin CA client cũ và client dùng certificate cũ hợp lệ.
2. Thêm CA client mới vào truststore server trong overlap window.
3. Phát hành client certificate mới với clientAuth EKU và chain hợp lệ.
4. Cập nhật keystore/secret ở một nhóm client canary.
5. Tạo kết nối mới và xác minh server nhận đúng fingerprint mới.
6. Mở rộng rollout, theo dõi handshake error và request success.
7. Khi mọi client đã chuyển, gỡ CA cũ theo kế hoạch.
8. Xác nhận client certificate cũ bị từ chối sau thời điểm thu hồi trust.

Kiểm tra trường hợp keystore mới được mount nhưng process không reload, alias selection sai, client gửi chain thiếu hoặc server truststore không đồng bộ. Đối với connection pool, phân biệt kết nối cũ còn sống với kết nối mới phải thực hiện handshake.

## 23. Kịch bản OCSP/CRL responder không sẵn sàng

Mục tiêu: hiểu tác động availability của revocation checking theo policy đã cấu hình.

Thiết kế:
1. Dùng certificate fixture có OCSP/CRL endpoint thuộc test environment.
2. Xác nhận trạng thái good và baseline handshake.
3. Làm responder timeout hoặc không thể truy cập từ client network.
4. Tạo kết nối TLS mới, không chỉ tái sử dụng session/connection cũ.
5. Ghi handshake duration, responder error và quyết định accept/reject.
6. Xác nhận kết quả đúng soft-fail/hard-fail policy đã công bố.
7. Khôi phục responder và xác minh client lấy trạng thái mới.
8. Kiểm tra cache/TTL để chắc rằng kết quả cũ không tồn tại lâu hơn policy.

Không biến test responder outage thành lý do để tắt revocation checking. Nếu policy là hard-fail, kết quả handshake thất bại có thể là hành vi đúng; điều cần đánh giá là alerting, blast radius, retry budget và recovery.

## 24. Kiểm tra handshake khi tải cao và chạy dài hạn

Handshake tạo chi phí CPU cho asymmetric cryptography, certificate path validation, OCSP/CRL lookup và key exchange. Khi connection churn tăng, TLS handshake có thể trở thành bottleneck dù request trên connection keep-alive vẫn ổn định.

Theo dõi:
- Handshake attempts và success rate.
- Handshake failure theo reason, endpoint, node và TLS version.
- p50/p95/p99 handshake latency.
- CPU, memory, thread và socket ở client/server.
- Connection pool active/idle/pending và connection creation rate.
- TLS session resumption hit/miss nếu runtime cung cấp.
- OCSP/CRL lookup latency và cache behavior.
- Certificate expiry lead time và renewal status.
- Request error rate và dependency availability.

Chạy baseline với connection reuse và scenario connection churn riêng. Không gộp hai loại workload vì chúng có chi phí TLS khác nhau. Trong soak test, kiểm tra rotation/expiry cảnh báo theo thời gian, truststore reload, memory/resource leak và lỗi chỉ xuất hiện trên một node.

Không cố tình đặt tải làm sập production endpoint. Dùng staging/canary cô lập, giới hạn concurrency, thời gian, request rate và có abort threshold.

## 25. Failover, node drift và blast radius

Trong cluster, mỗi node có thể phục vụ certificate hoặc truststore khác nhau. Một node sai chain có thể gây lỗi ngắt quãng tùy load balancing; client retry có thể che lỗi trong một số lượt nhưng không khắc phục drift.

Kịch bản:
- Thu fingerprint/serial/issuer/SAN từ từng node hoặc zone.
- Gửi handshake probe trực tiếp tới từng backend trong môi trường kiểm thử.
- Gửi thêm probe qua load balancer bằng hostname/SNI production-equivalent.
- Đánh dấu node có certificate hoặc truststore khác baseline.
- Thực hiện failover sang node/zone khác.
- Xác minh node dự phòng có chain và policy tương thích.
- Sau phục hồi, xác minh traffic không tiếp tục bị route tới node lỗi.

Không chỉ assert load balancer health. Kiểm tra handshake mới trên từng backend và application journey end-to-end. Đặt ngưỡng abort nếu certificate failure vượt blast radius cho phép.

## 26. Retry, circuit breaker và trạng thái nghiệp vụ

Handshake failure thường xảy ra trước khi HTTP request được gửi, nhưng client library có thể không phân biệt rõ lỗi xảy ra trước hay sau một lần ghi dữ liệu trong các tình huống connection reset. Không giả định mọi lỗi TLS/network đều an toàn để retry vô hạn.

Chính sách đề xuất:
- Certificate expired, hostname mismatch, unknown CA hoặc EKU sai thường là lỗi cấu hình/security; retry nhanh liên tục không sửa được.
- OCSP responder timeout hoặc network reset có thể tạm thời; retry cần backoff, jitter, deadline và budget.
- Circuit breaker nên cô lập dependency lỗi, nhưng không biến certificate validation failure thành fallback không xác thực.
- Fallback phải có cùng mức bảo mật và kiểm soát danh tính; không chuyển sang HTTP plain hoặc endpoint không xác minh.
- Với request ghi, dùng idempotency key hoặc reconciliation nếu client không chắc request đã được xử lý trước khi connection lỗi.

Sau fault, đối soát request count, transaction ID, duplicate, missing và unknown outcome. Handshake failure xảy ra trước application data thường không tạo side effect ở peer, nhưng lỗi có thể xảy ra ở lần reconnect sau một transaction trước đó; kiểm tra đúng ranh giới request.

## 27. SLI/SLO, RTO và RPO cho TLS dependency

Định nghĩa SLI từ hành vi quan sát được:
- TLS handshake success ratio trên kết nối mới.
- TLS handshake latency p95/p99.
- Tỷ lệ request thất bại do certificate/handshake.
- Tỷ lệ node có certificate/truststore drift.
- Số certificate sắp hết hạn trong các ngưỡng cảnh báo.
- Certificate renewal và reload success rate.
- Thời gian từ alert đến khi phát hiện node lỗi.
- Thời gian phục hồi sau rollback/renewal.
- Business journey success rate qua dependency TLS.

SLO nên quy định phạm vi, cửa sổ đo, sample count, loại kết nối và loại lỗi. Không trộn handshake retry vào request success nếu không thể truy vết cùng một logical request. Ghi rõ connection reuse để tránh báo cáo handshake success cao trong khi các connection mới đều fail.

RTO là thời gian từ lúc dịch vụ bị gián đoạn do TLS đến khi hành trình được phục hồi theo tiêu chí đã thống nhất. RPO không chỉ là số phút dữ liệu: với thao tác ghi, kiểm tra số transaction đã commit, chưa rõ, duplicate hoặc mất; đảm bảo reconciliation và idempotency giữ dữ liệu đúng. TLS handshake failure thuần túy thường ngăn request mới trước application data, nhưng các request đã gửi trước khi kết nối đứt vẫn cần đối soát.

## 28. Chẩn đoán theo bằng chứng

Một bản ghi sự cố đủ hữu ích nên có:
- Timestamp UTC và clock offset.
- Correlation ID, logical request ID và client instance.
- Hostname, SNI, IP, port, proxy/load balancer path.
- TLS version, cipher, ALPN nếu có.
- Exception type, cause chain và peer alert nếu quan sát được.
- Certificate fingerprint, serial, subject, issuer, SAN, Not Before/Not After.
- Chain được server gửi và trust anchor client dùng.
- JDK/runtime, TLS provider và security policy.
- Truststore/keystore version hoặc secret version, không phải password/key.
- OCSP/CRL status, responder latency và cache state.
- Node/zone và certificate rotation event.
- Request outcome và business reconciliation.

Dùng fingerprint/serial để định danh chứng thư; không ghi private key hoặc session secrets. Khi bật TLS debug, giới hạn log access và thời gian lưu. Tránh ghi authorization header, token hoặc payload nghiệp vụ trong trace phục vụ debug TLS.

## 29. Tiêu chí PASS, FAIL, INCONCLUSIVE và ABORTED

**PASS** khi:
- Baseline TLS handshake và application probe thành công.
- Negative fixture bị từ chối đúng theo policy, không có trust bypass.
- Certificate/hostname/chain error được phân loại và quan sát.
- Certificate rotation hoặc rollback hoàn tất trong objective.
- Handshake mới trên mọi node/zone hợp lệ sau phục hồi.
- SLI/SLO và business invariants đạt; không có duplicate/missing transaction ngoài contract.
- Không còn certificate fixture lỗi, secret test hoặc cấu hình fault sau cleanup.

**FAIL** khi:
- Client chấp nhận certificate sai hoặc hostname mismatch.
- Node dùng certificate/chain/truststore không hợp lệ nhưng vẫn được báo healthy.
- Rotation làm gián đoạn vượt SLO/RTO.
- mTLS cho phép client identity không hợp lệ.
- Retry storm, fallback không an toàn hoặc transaction duplicate/mất.
- Certificate hết hạn mà cảnh báo/renewal không đáp ứng objective.

**INCONCLUSIVE** khi:
- Test không tạo kết nối mới nên không chạy handshake.
- Client dùng truststore khác runtime production dự kiến.
- Không xác định được certificate thực sự được node trả.
- OCSP/CRL fixture không phản ánh policy thực.
- Telemetry thiếu hoặc test traffic không đi qua endpoint cần kiểm tra.

**ABORTED** khi safety guard dừng test, blast radius vượt ngưỡng hoặc fixture/test environment không còn cô lập. Ghi trạng thái certificate đang active và cleanup còn lại.

## 30. Checklist trước khi merge reliability test TLS

- [ ] Giả thuyết xác định client/server role và TLS hop cần kiểm tra.
- [ ] Baseline thực hiện TLS handshake và application probe thật.
- [ ] Test dùng CA/certificate fixture riêng, không dùng private key production.
- [ ] Có case expired và not-yet-valid.
- [ ] Có case SAN/hostname mismatch và SNI routing.
- [ ] Có case unknown CA và missing intermediate.
- [ ] Có case EKU/Key Usage và protocol/cipher mismatch phù hợp.
- [ ] Có case mTLS client certificate thiếu/sai/hết hạn.
- [ ] OCSP/CRL behavior được test theo policy đã công bố.
- [ ] Test tạo connection mới, không chỉ tái sử dụng session cũ.
- [ ] Java test giữ nguyên trust validation và hostname verification.
- [ ] Certificate rotation kiểm tra overlap, reload và rollback.
- [ ] Probe kiểm tra từng node/zone và load balancer path.
- [ ] Metrics có handshake ratio, latency, error reason và certificate fingerprint.
- [ ] Retry/circuit breaker có deadline, budget và không hạ cấp bảo mật.
- [ ] Transaction đã gửi được reconciliation khi outcome không rõ.
- [ ] Recovery đo theo RTO/SLO và kiểm tra business state.
- [ ] Cleanup xóa fixture/secret và khôi phục certificate hợp lệ.

TLS handshake failure và certificate invalidity là sự cố độ tin cậy ở ranh giới bảo mật của mọi kết nối mới. Kiểm thử đúng phải tách TCP, TLS và application health; xác minh chain, thời hạn, hostname, EKU, revocation, SNI và mTLS bằng handshake thực; đồng thời kiểm tra certificate rotation, node drift, retry và recovery. Không dùng proxy TCP để giả vờ tạo certificate fault, không tắt certificate verification để làm test pass, và không kết luận toàn fleet khỏe từ một node. Khi có fixture an toàn, telemetry theo fingerprint và tiêu chí phục hồi rõ ràng, nhóm có thể chứng minh hệ thống từ chối danh tính sai, tiếp tục phục vụ với certificate hợp lệ và giữ dữ liệu nhất quán trong suốt quá trình khôi phục.