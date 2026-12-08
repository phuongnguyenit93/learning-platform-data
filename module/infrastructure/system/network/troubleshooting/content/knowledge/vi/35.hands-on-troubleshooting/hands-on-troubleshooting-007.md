# Chẩn đoán chứng thư sai tên, thiếu intermediate hoặc trust store Java không khớp

Ứng dụng Java trong container gọi `https://payments.example.com` và báo `javax.net.ssl.SSLHandshakeException`. Một người chạy `curl -k` từ laptop thấy API HTTP 200 rồi kết luận “mạng không lỗi”. Người khác chạy `openssl s_client` không truyền SNI, nhận chứng thư mặc định và đề xuất thay toàn bộ hệ thống chứng thư. Đội ứng dụng import leaf vào `cacerts` của JDK trên laptop, nhưng Pod production vẫn có `PKIX path building failed`. Ba thử nghiệm này đã dùng **nguồn, TLS identity, certificate verification và trust store khác nhau**, nên chưa có kết luận nào được chứng minh.

Bài thực hành này tách ba nhóm lỗi thường bị gộp dưới thông báo TLS chung: **chứng thư sai tên (SAN/hostname mismatch)**, **máy chủ gửi thiếu intermediate**, và **trust store Java không có CA phù hợp hoặc ứng dụng không dùng trust store mà người vận hành nghĩ**. Sau khi nhận diện, người học còn phải kiểm từ nguồn thật, qua DNS/IP, TCP, TLS, proxy và HTTP, không đổi cấu hình theo phỏng đoán.

Bài thuộc chương **Thực hành tổng hợp**, mô-đun **NETWORK_TROUBLESHOOTING**: rèn quy trình chẩn đoán từ triệu chứng/phạm vi đến DNS, IP, routing, TCP, TLS, HTTP bằng công cụ đo, phân tích gói tin và log. Mọi hostname `payments.example.com`, `lab-api.example.test` và IP `192.0.2.20`, `198.51.100.40`, `203.0.113.80` đều dùng làm ví dụ, không phải đích để phát thử nghiệm. Chỉ chạy lệnh với hệ thống/lab được cấp quyền; không đăng chứng thư kèm private key, truststore password hay token vào issue/log.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Vẽ đường **DNS → TCP → TLS ClientHello/SNI → server certificate chain → PKIX path validation → hostname verification → HTTP/gRPC**.
2. Phân biệt TCP remote IP, HTTPS hostname, TLS SNI, HTTP Host/:authority và certificate SAN khi có nhiều virtual hosts/proxy.
3. Đọc `SSLHandshakeException`, `PKIX path building failed`, `SunCertPathBuilderException`, `No subject alternative DNS name matching` và OpenSSL `unable to get local issuer certificate` theo đúng nguyên nhân.
4. Kiểm DNS SAN, IP SAN, wildcard, CA constraints, certificate validity, key usage/EKU, signature, trust anchor và intermediate.
5. Dùng `openssl s_client` với đúng `-servername`, `-verify_hostname`, `-verify_return_error` và `-showcerts`; hiểu cái nào xác minh chain, cái nào xác minh tên.
6. Dùng `openssl x509`/`openssl verify` và `keytool` để đọc chain/CA stores, không import mù hoặc bỏ verification.
7. Xác định JDK/`java.home`, truststore, `jssecacerts`/`cacerts`, JVM TLS properties và custom `SSLContext` của tiến trình thật.
8. Thu Java JSSE debug logs có giới hạn và ghép với SNI, selected IP, reverse proxy TLS leg, TCP capture và request ID.
9. Dựng lab tái hiện sai tên, thiếu intermediate và lệch Java trust store; có phép thử đối chứng.
10. Thực hiện remediation tối thiểu, positive/negative controls, canary/rollback và xác minh HTTP nghiệp vụ từ nguồn ban đầu.

## 2. Ba câu hỏi TLS identity thường bị trộn

| Câu hỏi | Ví dụ | Khi sai thường gặp |
| --- | --- | --- |
| **Đúng tên không?** | URL `payments.example.com` khớp DNS SAN của leaf | `No subject alternative DNS name matching` |
| **Đủ chain không?** | Leaf → Intermediate I → Root R | Path building fail do thiếu intermediate |
| **Client tin CA đó không?** | JVM production truststore chứa Root R | PKIX fail dù server có full chain |
| **Chứng thư hợp lệ cho server TLS không?** | thời gian, `serverAuth`, key usage, CA constraints | Validity/policy/algorithm errors |
| **Server đã chọn đúng virtual host chưa?** | ClientHello SNI định tuyến tới correct cert | Default certificate sai tên hoặc chain |

Một chứng thư có thể **đồng thời sai SAN và thiếu intermediate**; lỗi phát hiện đầu tiên không chứng minh các điều kiện khác đều đúng. Cần kiểm từng giả thuyết độc lập, không đổi cả client truststore lẫn LB certificate cùng lúc nếu chưa có bằng chứng.

### 2.1. Mô hình kết nối thực tế

~~~mermaid
flowchart LR
  APP["Java client / runtime trust manager"] --> DNS["DNS/selected IP"]
  DNS --> TCP["TCP tới endpoint hoặc proxy"]
  TCP --> SNI["TLS ClientHello + SNI"]
  SNI --> TLS["LB / TLS terminator"]
  TLS --> CERT["Leaf + intermediate certs"]
  CERT --> VERIFY["Trust path + SAN + policy"]
  VERIFY --> HTTP["HTTP / gRPC request"]
  TLS --> BACK["Optional second TLS connection to backend"]
~~~

Nếu Java sử dụng HTTP CONNECT proxy hoặc sidecar, client TCP peer có thể là proxy, còn origin được proxy resolve/dial. Nếu TLS bị terminate và bắt đầu lại phía backend, tồn tại **hai TLS legs với truststores/CA và SNI khác nhau**. Không coi `curl` thành công từ laptop là bằng chứng Java Pod nhìn cùng chứng thư.

## 3. TLS handshake, certificate và nơi lỗi xuất hiện

### 3.1. Các bước lý tưởng

~~~text
1. Java resolver chọn A/AAAA => remote IP
2. TCP SYN -> SYN-ACK -> ACK trên IP:443 (hoặc proxy)
3. TLS ClientHello: SNI=payments.example.com; ALPN=h2,http/1.1
4. Server chọn certificate chain phù hợp virtual host
5. Client xây đường chứng thư tới trust anchor và kiểm policy
6. Client HTTPS kiểm certificate SAN theo hostname URL
7. TLS handshake thành công
8. HTTP/gRPC request và application response
~~~

TLS 1.2 và TLS 1.3 có thứ tự/cơ chế mã hóa handshake khác nhau. **PCAP bên ngoài không mặc định thấy certificate payload khi dùng TLS 1.3**; có thể dùng `s_client`/Java debug và logs của TLS terminator. Một TCP handshake hoàn tất chỉ chứng minh kết nối TCP, không chứng minh TLS identity hoặc HTTP.

### 3.2. Stacktrace phải đọc hết chuỗi `Caused by`

~~~text
javax.net.ssl.SSLHandshakeException
  caused by java.security.cert.CertificateException:
  No subject alternative DNS name matching payments.example.com found
~~~

khác với:

~~~text
javax.net.ssl.SSLHandshakeException
  caused by sun.security.validator.ValidatorException
  caused by sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

`SSLHandshakeException` là lớp lỗi chung. `PKIX path building failed` có thể do missing intermediate, untrusted root, wrong store, path constraints, algorithm policy hoặc những vấn đề xác thực khác; không nên dịch ngay thành “server chưa gửi intermediate”. Nếu thấy `Received fatal alert: certificate_unknown` trong mTLS, phải xác định **bên nào gửi alert**, vì có thể server từ chối **client certificate**.

### 3.3. Phân biệt các tầng với số liệu

| Triệu chứng | Tầng ưu tiên | Không khẳng định |
| --- | --- | --- |
| `UnknownHostException` | DNS | SAN sai |
| `ConnectException: Connection refused` | TCP listener/REJECT | Java truststore trống |
| SYN retransmits | Forward/return path | Certificate hết hạn |
| TCP pass, TLS hostname mismatch | SAN/SNI/URL/cert selection | Port 443 bị drop |
| PKIX builder fail | Certificate chain/trust/constraints | Chỉ thiếu intermediate |
| TLS verified, HTTP 403 | Auth/WAF/application | TLS sai |
| TLS verified, HTTP 503 | Backend/proxy/app | DNS sai |
| `curl -k` pass, curl normal fail | Certificate verification | Có thể tắt verify production |

Một biên bản tốt: “Từ Pod X, TCP đến `192.0.2.20:443` pass. SNI `payments.example.com` trả leaf với SAN `api.example.com`, hostname verifier fail trước HTTP request.” Thông tin này đã nêu source, peer, SNI, SAN, giai đoạn và điều còn chưa kiểm.

## 4. SAN, wildcard, SNI và IP literal

### 4.1. SAN cần khớp hostname mục tiêu

~~~text
Subject: CN=payment-gateway
X509v3 Subject Alternative Name:
  DNS:payments.example.com
  DNS:api.payments.example.com
  IP Address:192.0.2.20
~~~

Khi URL là `https://payments.example.com`, HTTPS verifier kiểm DNS SAN. Khi URL là `https://192.0.2.20`, cần `iPAddress` SAN khớp IP literal theo client rules; `DNS:192.0.2.20` không tương đương. Trong HTTPS hiện đại, không nên dựa vào Common Name (CN) thay SAN; CN fallback khác theo version và có thể bị bỏ.

### 4.2. Bảng wildcard

| SAN | URL hostname | Nhận định |
| --- | --- | --- |
| `DNS:*.example.com` | `api.example.com` | Thường match một nhãn |
| `DNS:*.example.com` | `example.com` | Không match apex |
| `DNS:*.example.com` | `v1.api.example.com` | Không match hai cấp |
| `DNS:*.payments.example.com` | `api.payments.example.com` | Thường match |
| `DNS:api.example.com` | `API.example.com` | DNS hostname so sánh không phân biệt hoa/thường |
| `IP Address:192.0.2.20` | `https://192.0.2.20` | Match nếu verifier hỗ trợ đúng |

Wildcard/IDNA/Unicode hostname rules còn phụ thuộc client verifier và CA policy. Không dùng regex tùy chỉnh để biến một SAN không phù hợp thành đúng hoặc cấp wildcard vượt phạm vi cần thiết.

### 4.3. Ba tên có thể khác nhau

- **SNI** trong ClientHello: server dùng để chọn virtual host/cert.
- **Hostname verification**: client so SAN chứng thư với hostname mà nó định truy cập.
- **HTTP Host/:authority**: application route sau TLS; có thể chọn upstream khác.
- **TCP IP:port**: physical peer, không là tên được certificate bảo đảm.

Vì vậy `openssl s_client -connect 192.0.2.20:443` thiếu `-servername payments.example.com` có thể nhận **default certificate**, không phải certificate đúng vhost. Một phép thử `https://192.0.2.20` thay cho `https://payments.example.com` có thể tạo mismatch do URL identity khác; hãy giữ Host/SNI khi ép IP.

## 5. Leaf, intermediate, root CA và trust anchor

### 5.1. Chuỗi hợp lệ

~~~mermaid
flowchart TD
  L["Leaf: SAN payments.example.com, CA:FALSE"]
  I["Intermediate I: CA:TRUE, keyCertSign"]
  R["Root R: trust anchor mà client đã tin"]
  L -->|"được ký bởi"| I
  I -->|"được ký bởi"| R
~~~

Server thường cần **gửi leaf cùng intermediates cần thiết**, thường theo thứ tự leaf trước intermediate trong fullchain/server config. **Root tự ký thường không cần gửi** từ server vì trust anchor do client quản lý. Một số clients tự có intermediate hoặc có cơ chế fetch từ AIA, nên thiếu intermediate có thể chỉ lỗi ở Java/version nhất định; đó vẫn là tình huống cần kiểm cấu hình server chain đúng.

### 5.2. Ba dạng path failure khác nhau

~~~text
Case A: leaf only, signed by Intermediate I
  Java truststore: Root R
  Client missing I => could fail PKIX path building

Case B: leaf + Intermediate I
  Java truststore: no Root R
  => untrusted issuer/root path failure

Case C: leaf + Intermediate I
  Java truststore: Root R
  => path may pass if validity, signatures, constraints, algorithms OK
  => hostname SAN still needs checking separately
~~~

Path building không nối file chỉ theo tên CN: nó xem chữ ký, issuer/subject, AKI/SKI, Basic Constraints, keyCertSign, validity, name constraints, trust policy và JDK algorithm restrictions. Cross-signed intermediate có thể tạo nhiều đường xây chain; laptop và Java container có thể chọn khác nhau.

### 5.3. Những trường cần đọc trên từng cert

| Trường | Ý nghĩa kiểm |
| --- | --- |
| Subject/Issuer | Tên cấp/được cấp, chưa đủ để kiểm chữ ký |
| SHA-256 fingerprint/serial | Xác định đúng phiên bản chứng thư |
| SAN | DNS/IP identities được chứng thư bao phủ |
| NotBefore/NotAfter | Thời gian hiệu lực; đồng hồ nguồn thực |
| Basic Constraints CA:TRUE/FALSE | Phân biệt CA và end entity |
| Key Usage/EKU | Quyền ký chain và mục đích TLS server |
| AKI/SKI | Hỗ trợ dựng đúng issuer chain |
| Signature algorithm | JDK/certpath policy chấp nhận hay không |
| AIA/CRL/OCSP | Thông tin issuer/revocation; client fetch tùy policy |

Nếu Root R có mặt nhưng intermediate của server hết hạn, hoặc leaf thiếu `serverAuth`, việc import Root một lần nữa không chữa được. Không tắt `jdk.certpath.disabledAlgorithms` để chấp nhận chứng thư dùng thuật toán bị cấm.




## 6. Trust store Java: tìm đúng bộ CA mà **tiến trình** sử dụng

### 6.1. Keystore khác truststore

- **Identity keystore**: có thể chứa private key và certificate chain của client/server (dùng trong mTLS/server-side TLS).
- **Truststore**: lưu các CA/trust anchors mà trust manager dùng để xác minh peer; không cần/không nên chứa private key cho việc chỉ trust server.
- Các định dạng thường gặp gồm **JKS** và **PKCS12**; đuôi file không đủ để biết thực tế bên trong hay provider đang dùng.
- `Connection reset` hoặc TCP timeout không được sửa bằng import CA; trust store chỉ có tác dụng khi đã tới bước certificate validation.

### 6.2. Thứ tự tìm trust material trong JSSE thường gặp

Với standard SunJSSE/default SSLContext trong nhiều JDK:

1. System property `javax.net.ssl.trustStore` nếu cấu hình, cùng `trustStoreType`/`trustStoreProvider` và password/secret material theo yêu cầu.
2. Runtime security directory file `jssecacerts` nếu không cấu hình custom path và file đó tồn tại trong phiên bản/provider phù hợp.
3. Runtime `cacerts` ở `java.home` security directory; vị trí thư mục cụ thể tùy JDK/JRE vendor/version.
4. Nếu ứng dụng tạo **custom `TrustManager` / `SSLContext`**, hoặc thư viện HTTP/gRPC/Netty dùng thiết lập TLS riêng, thứ tự mặc định có thể không còn áp dụng.

**Không giả định Java luôn dùng trust store OS hay trust store JDK chạy trên laptop.** Trong container, `java.home` thuộc image/container thực. Sửa `$JAVA_HOME/lib/security/cacerts` trên host thường không ảnh hưởng app Pod. Nếu `javax.net.ssl.trustStore` trỏ tới file không tồn tại/không đọc được, kết quả có thể là không có đúng trust anchors; đừng tự giả định fallback thành công.

### 6.3. Bảng nguồn gây lệch trust

| Quan sát | Nguyên nhân nghi vấn | Cách bác bỏ/xác minh |
| --- | --- | --- |
| cURL trên laptop pass; Java Pod fail | OS CA bundle và Java CA trust khác, hoặc TLS endpoint khác | Đúng Pod, SNI, chain, java.home, CA fingerprint |
| Cùng code, chỉ image tag mới fail | JDK vendor/version/root bundle và config khác | Diff JDK runtime/truststore mà không đọc file ngoài phạm vi được giao trong task thực hành |
| Root CA mới có ở host, app vẫn fail | Java Pod truststore không đổi hoặc SSLContext đã init | Runtime property, mounted store, restart/reload policy |
| `-Djavax.net.ssl.trustStore` cấu hình | App dùng custom store thay default | `VM.system_properties`, trustmanager logs |
| Root R tồn tại, PKIX vẫn lỗi | Thiếu intermediate, wrong chain, time/constraint/algorithm | Server chain, certpath debug, policy |
| Browser pass, Java fail | Browser OS trust/update/intermediate fetch khác | So trust anchors, chain và hostname tại cùng source |
| Java pass ở JVM 1, fail JVM 2 | khác image/store/JDK security settings | Runtime identity/CA fingerprints |

### 6.4. Java properties không được đoán theo tên

Các properties thường dùng: `javax.net.ssl.trustStore`, `javax.net.ssl.trustStoreType`, `javax.net.ssl.trustStoreProvider`, `javax.net.ssl.trustStorePassword`, `javax.net.debug`. Trong file security properties còn có `jdk.certpath.disabledAlgorithms` và `jdk.tls.disabledAlgorithms`; chúng có thể khiến CA/leaf bị từ chối ngay cả khi CA đã được import. **Không giảm security policy chỉ để “cấp quyền” một chứng thư yếu**. Tên biến môi trường do framework cung cấp có thể khác hẳn JVM properties.

## 7. Nguồn, SNI và điểm kết thúc TLS: chốt trước khi chẩn đoán

### 7.1. Một bảng nguồn duy nhất

~~~text
Incident UTC:
Affected source: app Pod/VM, namespace, service account, zone
Runtime: JVM vendor/version, java.home, client library
URL: https://payments.example.com/api/orders
DNS selected A/AAAA: 192.0.2.20:443
TCP peer: 192.0.2.20:443 (hay proxy?)
Proxy/mesh: none / HTTP CONNECT / terminating gateway
SNI: payments.example.com
HTTP Host/:authority: payments.example.com
ALPN: http/1.1 hoặc h2
mTLS: client certificate enabled? source of identity?
TLS exception full chain and time:
Observed leaf subject/SAN/issuer/fingerprint:
Observed intermediate count/subjects:
Root CA expected by PKI owner:
Actual Java trust store source:
~~~

Đường dẫn `/api/orders` là ví dụ; chọn phép thử GET read-only hoặc sandbox không gây giao dịch thật. Nếu lỗi chỉ xảy ra ở một backend sau LB/geo/DNS weighted routing, thử cả các IP/targets đang được client chọn, không chỉ một endpoint healthy.

### 7.2. Phân biệt TLS termination legs

~~~text
Browser --TLS #1--> Public LB --TLS #2 / mTLS--> Backend Java
Java client --TLS #3--> Corporate proxy/mesh --TLS #4--> External API
~~~

`curl` direct origin từ laptop chỉ kiểm một đường. Ingress có thể chọn chứng thư đúng cho public hostname, nhưng backend service mesh thiếu intermediate/mTLS CA khác. Khi nhận một cert lạ, hỏi **“Đây là cert ở chặng nào?”** trước khi import CA hoặc thay public cert.

### 7.3. DNS A/AAAA và IPv6

Một hostname có thể có nhiều A/AAAA. Client Java chọn endpoint khác cURL; TLS certificate ở IPv4 LB có thể mới còn IPv6 LB vẫn cert cũ. Chỉ kiểm `dig A` chưa loại trừ AAAA; dùng actual selected remote IP, kiểm cả IPv4/v6 và per-LB target certificate fingerprint. DNS không tự sửa certificate chain ở một endpoint.

### 7.4. Đồng hồ thiết bị

Certificate có NotBefore/NotAfter theo UTC; client có clock drift có thể báo `not yet valid` hoặc `expired` dù server chain đúng. Kiểm đồng hồ/UTC/time synchronization của **nguồn từng lỗi**, không hạ verification. Revocation checking qua OCSP/CRL phụ thuộc cấu hình JSSE/network và có thể tạo failure khác PKIX basic path; kiểm policy thay vì vô hiệu hóa revocation bừa bãi.

## 8. Cách chọn phép thử có đối chứng

Phép thử tốt phải giữ nguyên: **hostname URL, SNI, source/zone, selected IP/port, proxy path, certificate-validation policy và loại client**. Khi chỉ cần tách một biến, thay đúng biến đó:

| So sánh | Giữ nguyên | Chỉ thay | Ý nghĩa |
| --- | --- | --- | --- |
| SNI đúng/sai | IP:port, CA, verify_hostname | `-servername` | Server virtual host chọn cert nào |
| Hostname A/B | IP:port, CA, server chain | `-verify_hostname` | SAN bao phủ tên nào |
| Complete vs leaf-only chain | Leaf private key, Root R, URL | Server sends intermediate I? | Thiếu intermediate có gây fail không |
| Java default vs custom trust | Same JVM/client/SNI/server | Effective trust anchor R | Có đúng store không |
| Java source A vs Pod B | Same URL/SNI/endpoint | Runtime/store/identity | Lỗi có phụ thuộc deployment không |
| IPv4 vs IPv6 | Hostname/SNI/path | Selected IP family | Endpoint/LB cert skew |
| cURL vs Java | Same TCP peer/SNI/name | Trust policy/runtime | Không mặc định cùng CA store |
| New vs reused HTTP/2 channel | Hostname/backend | Connection lifecycle | Old TLS sessions/old remote endpoint |

**Không coi `curl -k` là phép thử “fix”**. Nó chỉ giúp tách kết nối/HTTP khỏi certificate validation bằng cách cố ý bỏ kiểm tra, và phải được ghi là **diagnostic-only / security fail** nếu dùng; tốt hơn là dùng CA file dành cho lab cùng hostname verify.

## 9. OpenSSL s_client: kiểm đúng SNI và hostname

### 9.1. Lệnh đầy đủ đối với endpoint được phép

~~~bash
# Thay hostname bằng FQDN thuộc hệ thống được cấp quyền.
openssl s_client \
  -connect payments.example.com:443 \
  -servername payments.example.com \
  -verify_hostname payments.example.com \
  -verify_return_error \
  -showcerts \
  -brief < /dev/null
~~~

- `-connect`: TCP destination. Nếu DNS chọn nhiều IP, log selected IP hoặc thử từng IP một.
- `-servername`: gửi SNI trong ClientHello; nếu bỏ, có thể nhận default certificate.
- `-verify_hostname`: yêu cầu xác minh hostname theo OpenSSL verifier; **không** được bỏ khi kết luận HTTPS identity pass.
- `-verify_return_error`: trả lỗi certificate verification thay vì chỉ in lỗi rồi tiếp tục handshake trong một số chế độ.
- `-showcerts`: hiển thị chain **server gửi**, hữu ích để xem intermediate; output/`-brief` có thể khác phiên bản, nên nếu muốn full PEM hãy bỏ `-brief`.
- `< /dev/null`: tránh giữ stdin tương tác. Đọc exit status, verify output, certificate details và protocol; không chỉ thấy `CONNECTED` là kết luận.

**Lưu ý trust:** OpenSSL dùng CA trust/config của môi trường chạy, không nhất thiết dùng Java trust store. `Verification: OK` chỉ có nghĩa path validation thành công với **trust policy đó** và các hostname checks đã yêu cầu, không chứng minh Java cũng chấp nhận.

### 9.2. Cố định IP nhưng giữ SNI và hostname

~~~bash
openssl s_client \
  -connect 192.0.2.20:443 \
  -servername payments.example.com \
  -verify_hostname payments.example.com \
  -verify_return_error \
  -showcerts < /dev/null
~~~

Dùng IP được phê duyệt trong môi trường thật, không gửi traffic tới dải IP tài liệu. Lệnh này giúp tách **DNS selection** khỏi certificate của một LB target; `-servername` vẫn chọn đúng virtual host. Nếu server thuộc môi trường có proxy bắt buộc, `s_client` direct có thể không đi cùng đường Java; phải ghi khác biệt.

### 9.3. Đo có CA file cụ thể của lab

~~~bash
# root-lab.pem là public root certificate của LAB, không là private key.
openssl s_client \
  -connect lab-api.example.test:8443 \
  -servername lab-api.example.test \
  -verify_hostname lab-api.example.test \
  -CAfile root-lab.pem \
  -verify_return_error < /dev/null
~~~

Khi `root-lab.pem` tin đúng root và server gửi đủ intermediate, đây là cách xác minh chain độc lập với CA store OS. Không dùng root file chưa xác minh danh tính từ một nguồn không đáng tin; fingerprint root cần được PKI owner xác nhận qua kênh an toàn.

### 9.4. Phân loại output

| Output/hiện tượng | Diễn giải cẩn trọng |
| --- | --- |
| `Verify return code: 0 (ok)` với đúng flags | Chain và hostname checks đã yêu cầu pass theo CA store OpenSSL |
| `unable to get local issuer certificate` | Client không dựng được issuer path; có thể missing intermediate hoặc untrusted root |
| `self-signed certificate in certificate chain` | Có root/self-signed cert trong path không được tin theo context đó |
| `hostname mismatch` | Leaf SAN không match hostname được verify (hoặc cert vhost sai) |
| `certificate has expired` | Validity failure, cần kiểm UTC và cert cụ thể |
| `no peer certificate available` | Handshake/negotiation fail trước nhận chain; không nhất thiết trust |
| `CONNECTED` nhưng verify failed | TCP established, TLS identity/trust chưa được chứng minh |

## 10. OpenSSL x509: đọc leaf và từng intermediate

Nếu PKI owner đã cung cấp **public cert files** trong lab, hoặc bạn đã trích đúng chain từ `s_client -showcerts` một cách có kiểm soát, dùng:

~~~bash
openssl x509 -in leaf.pem -noout \
  -subject -issuer -serial -dates -fingerprint -sha256

openssl x509 -in leaf.pem -noout -ext subjectAltName
openssl x509 -in leaf.pem -noout -ext basicConstraints
openssl x509 -in leaf.pem -noout -ext extendedKeyUsage
openssl x509 -in intermediate.pem -noout -subject -issuer -dates
openssl x509 -in intermediate.pem -noout -ext basicConstraints
openssl x509 -in intermediate.pem -noout -ext keyUsage
~~~

Một số phiên bản OpenSSL khác về `-ext` formatting/độ hỗ trợ; nếu không có `-ext`, dùng `openssl x509 -text -noout -in leaf.pem` rồi đọc trường tương ứng. Không cần đọc/giải mã private key để điều tra trust path. Public certificates có thể có hostnames nội bộ; bảo vệ log theo chính sách.

### 10.1. Cần đối chiếu thực tế, không chỉ Subject text

~~~text
Leaf:
  subject=CN=payments.example.com
  issuer=CN=Intermediate I
  SAN=DNS:api.example.com (payments.example.com MISSING)

Intermediate I:
  subject=CN=Intermediate I
  issuer=CN=Root R
  CA:TRUE, keyCertSign

Expected URL: payments.example.com
=> Hostname failure even if issuer chain is complete and trusted.
~~~

**Thực tế:** CN `payments.example.com` không đủ chữa leaf SAN không có `payments.example.com`. Nếu server gửi chứng thư A ở SNI B, kiểm ingress virtual host/cert binding; đừng thêm SAN vô tội vạ cho toàn bộ domains.

## 11. Verify chain offline: chứng minh intermediate thiếu hay root chưa tin

### 11.1. Test leaf + intermediate + root do lab owner cấp

~~~bash
# Root tin cậy và intermediate được đưa rõ làm untrusted chain helper:
openssl verify \
  -CAfile root-lab.pem \
  -untrusted intermediate.pem \
  -verify_hostname lab-api.example.test \
  leaf.pem
~~~

`-CAfile` là trust anchor đầu vào cho **phép thử này**; `-untrusted intermediate.pem` là chứng thư trung gian giúp xây path, **không biến intermediate thành trust anchor**. Nếu test này pass còn lệnh không có `-untrusted intermediate.pem` fail (với cùng CA/leaf và không có intermediate trong store), evidence ủng hộ missing intermediate; vẫn cần xem **server thực sự gửi chain nào** từ `s_client`.

### 11.2. Phép thử đối chứng hữu ích

~~~bash
# A: Root trusted, nhưng không cung cấp intermediate:
openssl verify -CAfile root-lab.pem \
  -verify_hostname lab-api.example.test leaf.pem

# B: Root trusted, intermediate supplied:
openssl verify -CAfile root-lab.pem \
  -untrusted intermediate.pem \
  -verify_hostname lab-api.example.test leaf.pem

# C: Same chain, deliberately different hostname:
openssl verify -CAfile root-lab.pem \
  -untrusted intermediate.pem \
  -verify_hostname wrong-api.example.test leaf.pem
~~~

Nếu A fail, B pass, C fail đúng mục đích, ta phân biệt **chain dependency** và **name identity** trong lab. Đừng dùng kết quả offline làm chứng cứ server production đã gửi intermediate: cần `-showcerts` và đúng SNI/remote IP. OpenSSL verify path building có thể khác JSSE (CA policy, cross-sign, algorithms, revocation), nên Java vẫn cần test riêng.

## 12. keytool: xem nội dung Java trust store và fingerprints

### 12.1. Xác định Java runtime đúng trước

~~~bash
java -version
java -XshowSettings:properties -version 2>&1
# Nếu jcmd có quyền attach JVM đang chạy:
jcmd -l
jcmd PID VM.system_properties
jcmd PID VM.command_line
~~~

`PID` là placeholder; chạy trên đúng host/container/runtime. Output `jcmd` có thể chứa system properties nhạy cảm (passwords, URLs, tokens), phải redacted trước khi chia sẻ. Một `java` trong PATH của shell có thể **không cùng** Java runtime đang chạy process; ghi vendor, version và `java.home` từ process đúng. Nếu không có `jcmd` trong distroless/JRE, dùng app instrumentation/manifest có phê duyệt thay vì đòi cấp quyền vô hạn.

### 12.2. Danh sách CA certificates có sẵn

~~~bash
# Hỗ trợ ở JDK keytool hiện đại; chỉ đọc local default cacerts của JDK này.
keytool -list -cacerts

# Với custom truststore/PKCS12:
keytool -list -v -keystore /approved/path/client-trust.p12 -storetype PKCS12

# Xem một alias trong truststore (không thay đổi file):
keytool -list -v -alias lab-root -keystore /approved/path/client-trust.p12 \
  -storetype PKCS12
~~~

Các lệnh có thể hỏi password tương tác. **Không đưa `-storepass secret` trực tiếp vào terminal/history/ticket**, không gửi toàn `keytool -list -v` nếu có internal CA names nhạy cảm. Với `keytool -list -cacerts`, phải dùng **keytool của cùng Java runtime** hoặc đọc đúng custom store của process; danh sách laptop khác là bằng chứng yếu.

### 12.3. Xác minh CA Root R

Nếu `keytool -list -v` hiển thị một alias tên Root R, vẫn phải kiểm **SHA-256 fingerprint, subject, issuer, validity và chứng thư thực**. Alias có thể đặt tùy ý, nhiều chứng thư root cross-signed có subject giống nhau. **Không tin một CA chỉ vì tên trông quen**. Với private CA, fingerprint/out-of-band PKI approval quan trọng hơn CN/alias.

### 12.4. Đừng tự động import leaf vào cacerts

Import leaf vào JDK global `cacerts` có thể biến nó thành trust anchor không mong muốn, che missing intermediate và khó quản lý rotation. Cách sửa mặc định khi server thiếu intermediate là **sửa full chain trên TLS terminator**; khi Java thiếu private CA đúng thiết kế, phân phối **trusted root/corporate CA** qua managed, scoped truststore và policy, không sửa toàn máy hoặc tắt certificate verification.



## 13. JSSE debug: bằng chứng trong đúng tiến trình Java

### 13.1. Bật debug có giới hạn, không bật toàn production vô thời hạn

Với JVM có quyền cấu hình và **canary** đã được phê duyệt:

~~~bash
# Ví dụ thêm JVM options khi khởi chạy canary; các flags cụ thể tùy JDK.
java -Djavax.net.debug=ssl,handshake,trustmanager \
  -jar demo-client.jar
~~~

Một số JDK hỗ trợ các nhóm `certpath`/`ssl,handshake,data` khác nhau; khi cần xem path building, có thể dùng Java security debugging `-Djava.security.debug=certpath` trên canary theo hướng dẫn runtime. Output rất nhiều, có thể chứa hostnames, certificate details, handshake metadata và application internals; dùng time-bounded logging, redaction, hạn chế quyền truy cập và tắt khi thu đủ bằng chứng. Không bật `all` hoặc capture private secrets/SSLKEYLOGFILE ở production tùy tiện.

### 13.2. Cách đọc đoạn debug

Một chuỗi chứng cứ giả định:

~~~text
javax.net.ssl|DEBUG|...|ClientHello|... server_name: payments.example.com
javax.net.ssl|DEBUG|...|Certificate|... Subject: CN=api.example.com
javax.net.ssl|DEBUG|...|X509TrustManagerImpl|... trusted certificate list
javax.net.ssl|ERROR|...|Fatal (CERTIFICATE_UNKNOWN):
  java.security.cert.CertificateException:
  No subject alternative DNS name matching payments.example.com found
~~~

Format log, event order và tên class **thay theo JDK/vendor/version**. Log trên chỉ để minh họa; không dùng đúng một pattern string làm điều kiện duy nhất. Cần kiểm selected remote IP, SNI, peer certificate SAN, trust store được load và full exception chain.

### 13.3. Path building failure

~~~text
... ValidatorException: PKIX path building failed
... SunCertPathBuilderException:
    unable to find valid certification path to requested target

Server presented:
  leaf payments.example.com (Issuer Intermediate I)
  no intermediate I

Client trust:
  Root R present; intermediate I unavailable
~~~

Dữ liệu bổ sung “leaf only” + “Root R present” ủng hộ **missing intermediate**. Nếu server đã gửi I đầy đủ mà Java vẫn fail, kiểm root CA, trusted fingerprint, algorithm constraints, validity, revocation và **đúng SSLContext**; message PKIX không tự chọn một root cause.

### 13.4. Đừng suy từ JSSE logs nếu thư viện không dùng JSSE

Netty/OpenSSL native provider, Conscrypt hoặc HTTP libraries tùy biến có thể dùng trust manager/SSLContext riêng; debug `javax.net.debug` không nhất thiết phản ánh toàn TLS handshake do native engine thực hiện. Khi JSSE logs không xuất hiện, xác nhận TLS provider bằng configuration, client library và application logs; không kết luận “Java không gửi ClientHello”.

## 14. Java HttpClient: phép thử TLS bảo mật mặc định

### 14.1. Ví dụ client gọi endpoint read-only

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class TlsValidationProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Supply authorized HTTPS URL");
        }
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
        HttpRequest request = HttpRequest.newBuilder(URI.create(args[0]))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();
        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());
        System.out.println("status=" + response.statusCode());
        System.out.println("protocol=" + response.version());
        // Do not print response body or credentials into diagnostics by default.
    }
}
~~~

JDK `java.net.http.HttpClient` có từ Java 11; ví dụ không dùng insecure `SSLContext`, không thay trust manager, không disable hostname verification. `BodyHandlers.ofString()` thu toàn body, chỉ thích hợp endpoint nhỏ; trong production cần size limits/streaming theo use case. Java 11–17 có lifecycle APIs khác Java mới; không giả định mọi HttpClient implements AutoCloseable.

### 14.2. Liên kết đúng host và DNS-selected IP

Nếu lỗi production chỉ xảy ra ở backend B, Java HttpClient trên host debug có thể resolve IP A; test pass không phủ định. Một phép `curl --resolve` có thể giúp tách B, nhưng Java HttpClient không có cùng CLI interface để ép arbitrary IP mà giữ HTTPS hostname. Muốn test đúng Java source có thể dùng lab DNS/hosts mapping trong sandbox được phép hoặc custom resolver/proxy theo API version, đồng thời **giữ URL hostname và TLS verifier**. Không chuyển URL sang IP literal rồi tắt hostname verification để “cùng đích”.

### 14.3. Không làm theo các anti-pattern

~~~java
// PHẢN VÍ DỤ — KHÔNG DÙNG THỰC TẾ:
// X509TrustManager kiểm bất kỳ cert nào đều OK.
// HostnameVerifier luôn trả true.
// System.setProperty("jdk.internal.httpclient.disableHostnameVerification", "true");
// Tắt revocation/disabledAlgorithms để chấp nhận chain sai.
~~~

Các cách này làm mất xác minh danh tính endpoint, dễ dẫn đến MITM và che cấu hình sai. Đặc biệt không copy snippets “trust all” từ Internet vào production và không gửi yêu cầu gỡ bỏ security validation chỉ vì một test cần pass. Thay vào đó cần **CA trust material đúng, chain đủ và SAN/SNI hợp lệ**.

## 15. mTLS: tách server trust và client identity

### 15.1. Hai chiều chứng thư độc lập

Trong mTLS:
- **Java client xác thực server**: server leaf SAN khớp hostname, issuer path tới trust anchors mà Java tin.
- **Server xác thực Java client**: Java xuất trình client certificate/private key từ identity keystore; server cần tin issuing CA, kiểm clientAuth EKU/identity và policy.
- Hai chuỗi/CA truststores có thể khác nhau. Một handshake fail có thể nằm ở một chiều, hoặc cả hai.

### 15.2. Dấu hiệu cần phân biệt

| Dấu hiệu | Kiểm chứng |
| --- | --- |
| Java PKIX builder fail trong trust manager server cert | Java outbound **server trust** path |
| Remote gửi TLS alert `bad_certificate` sau CertificateRequest | Remote có thể không chấp nhận client cert |
| Java không gửi client cert khi server yêu cầu | KeyManager/keystore, alias, SNI/backend, cert chain |
| Java client cert expired/missing clientAuth | Identity certificate policy/rotation |
| mTLS mesh giữa ingress/backend fail | **Backend TLS leg** và SPIFFE/service identity, không public cert |

Phải xem **ai gửi alert** và handshake step. `s_client` không có `-cert/-key` chỉ kiểm non-mTLS hoặc có thể bị server yêu cầu client certificate và fail sau server cert validation; không từ đó kết luận server chain của endpoint lỗi.

### 15.3. Test mTLS với dữ liệu lab đã được cấp phép

~~~bash
# Dùng cặp client cert/key dành riêng cho lab; private key được giữ an toàn.
openssl s_client \
  -connect mtls.lab.example.test:8443 \
  -servername mtls.lab.example.test \
  -verify_hostname mtls.lab.example.test \
  -CAfile root-server.pem \
  -cert client.pem -key client.key \
  -verify_return_error < /dev/null
~~~

Không upload/share `client.key` hoặc sử dụng cert production trong ví dụ. Nếu server gửi `CertificateRequest`, xem danh sách acceptable CAs (nếu có), server trust policy và identity client. OpenSSL test dùng cặp cert/key khác có thể pass trong khi Java app keystore alias/chain sai — vì thế cuối cùng phải kiểm **Java client thật**.

## 16. L7 load balancer, CDN, ingress và chain chỉ sai ở một target

### 16.1. SNI default certificate

Một LB có nhiều virtual hosts:
- `payments.example.com` → cert P, chain P.
- `api.example.com` → cert A, chain A.
- Không SNI hoặc SNI không được map → **default certificate D**.

Nếu `s_client -connect LB_IP:443` không `-servername`, kết quả D có thể hoàn toàn bình thường. Sửa chứng thư D vì ứng dụng lỗi với SNI P là **nhầm vị trí**; phải test SNI P và đọc ingress certificate binding.

### 16.2. Target skew khi rolling cert update

~~~text
Same hostname payments.example.com
DNS A 192.0.2.10 -> LB-1: leaf SAN correct, full chain
DNS A 192.0.2.20 -> LB-2: leaf SAN correct, missing intermediate
DNS AAAA 2001:db8::20 -> LB-3: old default cert
Result: only some clients/timeouts show TLS handshake errors
~~~

Đây là một nguyên nhân thường khiến TLS trông “gián đoạn”. Đo **per selected IP/target**, cùng SNI, OpenSSL verify, SHA-256 leaf fingerprint và chain count. Đừng chỉ hỏi DNS từ laptop rồi test một IP ngẫu nhiên; Java có thể chọn AAAA/target khác.

### 16.3. Termination khác truststore

~~~text
External Java client --TLS #1--> Public ingress
Ingress --TLS/mTLS #2--> Internal Java backend
Backend --TLS #3--> Database or partner
~~~

`s_client` từ ngoài tới public ingress chỉ kiểm cert #1. Nếu backend app báo `PKIX path building failed` khi gọi partner qua outbound proxy, sửa public ingress certificate không giúp gì. Với L7 proxy terminate/re-originate TLS, mỗi leg có hostname/SNI, CA trust và source IP riêng.

### 16.4. Health check và certificate rotation

Một TCP/443 health check pass không bảo đảm HTTPS hostname verify hoặc chain full; một HTTPS health check có thể bỏ verification theo cấu hình. Khi cert rotation diễn ra, kiểm actual backend path, client trust rollover và **cả old/new CA chains** trong canary window. Một root/intermediate thay đổi mà truststore Java chưa rollout sẽ gây lỗi chỉ ở nhóm Pods/version nhất định.

## 17. Chẩn đoán trust mismatch giữa cURL, browser và Java

### 17.1. Vì sao cùng URL có kết quả khác?

- cURL có thể được build với OpenSSL/Schannel/Secure Transport và OS trust bundle khác JSSE.
- Browser có store/enterprise policies và intermediate caching riêng, cộng TLS proxy/DoH.
- Java app có `javax.net.ssl.trustStore` custom, Java security defaults hoặc library-specific `SSLContext`.
- Các nguồn có thể resolve khác IP, dùng IPv4/IPv6 khác, SNI khác, VPN/proxy khác.
- Một số clients có thể fetch intermediates từ AIA hoặc cache chúng; Java không nên bị giả định tự fetch ở mọi version.
- Revocation/algorithm constraints/path building behavior có thể khác.
- JVM hot reload truststore **không tự xảy ra** trong mọi implementation; một trust manager đã khởi tạo có thể giữ cũ.

### 17.2. Ma trận đối chứng

| Nguồn + chính sách | Đích/SNI | Kết quả | Suy luận hợp lệ |
| --- | --- | --- | --- |
| laptop cURL default CA | A / correct SNI | Pass | Laptop trust/path hợp lệ cho A |
| laptop s_client with root.pem | B / correct SNI | Missing issuer | B thiếu chain hoặc CA path khác |
| Java Pod #1 default JSSE | B / correct SNI | PKIX fail | Check actual truststore and B chain |
| Java Pod #2 same app image | B / correct SNI | Pass | So mount/JDK/CA/sidecar/SNI |
| browser through corporate proxy | Proxy certificate | Pass | Browser trusts corporate proxy path, không chứng minh origin chain |

Cần ít nhất **same endpoint + same hostname + same source network** trước khi quy khác biệt cho truststore. Nếu máy A và Pod B dùng different egress/inspection, CA trust có thể không phải biến duy nhất.

### 17.3. Custom SSLContext là một bước rẽ

Spring Boot/RestTemplate/WebClient/Apache HttpClient/OkHttp/gRPC Java có thể cho cấu hình trust manager hoặc TLS provider riêng. Nếu JVM system properties chỉ đến truststore R nhưng library tạo SSLContext từ keystore S, sửa R không có tác dụng. Kiểm client bean/library version, cấu hình TLS mà application nạp, hot-reload behavior và certificate fingerprint của peer. Không suy “Java luôn tuân `javax.net.ssl.trustStore`” trong mọi framework.

## 18. Thực hiện triage theo phase, không nhảy ngay tới CA

1. **Chốt symptom:** exception nguyên văn, `Caused by`, URL, request ID và UTC.
2. **Chốt source thật:** Java process/JDK/container/Pod/zone, DNS resolver, actual remote IP và proxy.
3. **Xác minh TCP tới đúng peer:** SYN/SYN-ACK, connect or route failure; nếu không qua, chữa network trước khi đụng certificates.
4. **Ghi SNI và HTTP Host:** có virtual host/CDN/ingress khác nhau không?
5. **Thu leaf và server-provided chain:** `s_client -showcerts` đúng SNI và selected target.
6. **Đọc SAN và validity:** tên/IP literal, wildcard, thời gian, serverAuth EKU.
7. **Đọc issuer chain:** leaf→intermediate(s)→root path, Basic Constraints, signature/cross-sign.
8. **Kiểm OpenSSL verify:** CAfile của PKI owner, hostname verify bật, compare with/without intermediate.
9. **Kiểm JVM identity:** `java.home`, vendor/version, truststore path/type/anchors, custom SSLContext, proxy TLS.
10. **Đọc JSSE/native provider debug:** liệu fail chain/hostname/time/revocation/mTLS?
11. **Sửa hẹp:** endpoint SAN/SNI binding, server fullchain hoặc scoped trust anchor tùy bằng chứng.
12. **Hậu kiểm:** from affected Java client, same URL/peer/Host, TLS verified, HTTP/gRPC business success, other IPs/negative controls still safe.

### 18.1. Cách trình bày kết luận có giới hạn

“`s_client` không SNI hiển thị cert mặc định” là **quan sát có giới hạn**, không đủ nói hostname đang sai với traffic app. “Java import root thì pass” có thể ủng hộ trust mismatch nhưng không chứng minh server fullchain đúng, vì root might be imported as anchor khác, client process khác hoặc hostname check chưa bật. Hãy lưu tên test flags/identity/time trước khi nâng giả thuyết thành root cause.

## 19. Matrix ứng dụng Java, runtime và client library

| Client / framework | Chỗ kiểm cấu hình | Bẫy |
| --- | --- | --- |
| JDK HttpClient/JSSE | SSLContext mặc định, JVM properties, java.home | Truststore của đúng JVM, SNI/URL; JDK version |
| HttpsURLConnection | Default/custom SSLSocketFactory, HostnameVerifier | Insecure HostnameVerifier tùy biến |
| Apache HttpClient 4/5 | TLS strategy/socket factory, truststore/SSLContext | API và config khác phiên bản; per-route proxies |
| OkHttp | sslSocketFactory/TrustManager, CertificatePinner/HostnameVerifier | Pinning mismatch khác CA chain, không bypass verifier |
| Spring RestTemplate | Underlying request factory (JDK/Apache/OkHttp) | Config Spring không tự áp cho mọi client |
| Spring WebClient | Reactor Netty/Spring connector/provider | Netty native OpenSSL vs JSSE trust |
| gRPC Java | Channel credentials, TLS provider, authority override | HTTP/2 channel, mTLS, authority/SNI khác URL |
| JDBC driver with TLS | JDBC URL SSL parameters/driver truststore | DB hostname/CA/SSL mode khác HTTP |
| Service mesh sidecar | Envoy TLS origination/mTLS route | JVM có thể không trực tiếp thấy upstream cert |

Một lỗi `PKIX path building failed` trong JDBC DB TLS có thể tương tự HTTP, nhưng không copy lệnh cURL GET để chứng minh JDBC đã pass. Từng driver có truststore/hostname settings riêng; xác minh theo protocol thực (JDBC auth/query, gRPC status, HTTP body), không dừng ở TCP/443.




## 20. Những trường hợp “PKIX fail” không đơn thuần do CA thiếu

### 20.1. Thời gian và chuỗi hết hạn

- Leaf `NotBefore` nằm trong tương lai đối với đồng hồ client → chứng thư chưa có hiệu lực.
- Leaf/intermediate đã hết `NotAfter` → client có thể từ chối dù root vẫn tin.
- Root hoặc cross-signed path có validity/policy khác nhau giữa runtime → kết quả Java/OpenSSL khác.
- Clock drift/NTP mất đồng bộ ở Pod/VM → chỉ một nhóm clients báo lỗi.
- Một cert mới có SAN đúng nhưng rotated intermediate khác → trust path thay đổi.

Không đổi truststore trước khi đọc `-dates` của **mọi cert trong chain** và đồng hồ nguồn. Gia hạn leaf mà không cập nhật intermediate/root nếu chúng hết hiệu lực sẽ không chữa toàn path.

### 20.2. Thuật toán và key usage

Java phiên bản mới có thể từ chối SHA-1 signatures/keys ngắn hoặc những cấu hình CA bị policy cấm. Intermediate với `CA:FALSE` hoặc không có `keyCertSign` khi cần sẽ không hợp lệ làm issuer. Leaf thiếu EKU `serverAuth` có thể fail trong TLS server authentication. **Không tắt `jdk.certpath.disabledAlgorithms` hoặc đổi client sang protocol yếu để qua bài lab**; cần PKI owner tái phát hành chain đáp ứng chính sách.

### 20.3. Revocation, OCSP và CRL

OCSP/CRL behavior tùy JDK config, security policy và mạng outbound; một số hệ có OCSP stapling/soft-fail/hard-fail. Một lỗi fetch revocation responder có thể chỉ xuất hiện trong subnet thiếu outbound DNS/TCP, nhưng không có nghĩa nên tắt revocation. Thu exact exception/certpath logs và policy; sửa reachability hoặc CA infrastructure nếu phù hợp thay vì bỏ kiểm chứng chứng thư.

### 20.4. Certificate pinning

OkHttp/ứng dụng có thể pin public key/certificate ngoài CA trust. Khi leaf/chain rotation, PKIX trust pass nhưng pin check fail; đây không giống “Java truststore thiếu CA”. Kiểm effective CertificatePinner/pinset và policy rotation, cập nhật pins an toàn theo chủ sở hữu; không gỡ pin để làm test xanh khi chưa đánh giá rủi ro.

### 20.5. Session resumption và old sockets

Một số kết nối TLS đã establish vẫn tồn tại qua certificate rotation; chỉ **kết nối mới** thực hiện full certificate handshake theo cách có thể thấy chain mới. TLS session resumption có thể giảm lượng handshake data tùy phiên bản. Một s_client mới pass không chứng minh các pooled client channels đã được drain; muốn nghiệm thu thay cert cần kiểm new connections từ **nguồn lỗi** cùng SNI, rồi application requests, reconnect/idle paths theo cấu hình.

## 21. Lab tổng hợp: mục tiêu và cấu trúc an toàn

### 21.1. Không dùng CA hoặc key sản xuất

Lab dùng một root CA tự ký **chỉ tồn tại trong thư mục lab cô lập**, một intermediate CA, và leaf SAN đúng cho `lab-api.example.test`. Không import root lab vào truststore dùng chung/global của production, không cấp cert wildcard public, không đăng private keys lên repository. Root lab có hiệu lực ngắn; máy thử nghiệm phải có OpenSSL và JDK phù hợp.

~~~text
LAB CA:
  Root R (private key root.key, public root.pem)
  Intermediate I (private key intermediate.key, public intermediate.pem)
  Leaf L (private key leaf.key, public leaf.pem)
  Leaf SAN=DNS:lab-api.example.test
  Root R -> signs Intermediate I -> signs Leaf L

LAB SERVER:
  TLS on 127.0.0.1:8443
  Variant 1: leaf only (missing intermediate)
  Variant 2: leaf + intermediate (proper chain)

LAB CLIENTS:
  OpenSSL s_client trusted root.pem
  Java HTTPS client with default JDK trust (no R) or scoped lab truststore (has R)
~~~

Hãy hiểu các khóa private được tạo ra khi thực hành là **bí mật**, dù chỉ trong lab. Dùng máy riêng được phép, quyền file hạn chế, không đưa chúng vào bài nộp nếu không cần và xóa theo quy trình lab sau nghiệm thu. Phần ví dụ lệnh dưới đây dành cho **Bash trên Linux/macOS**, không dán nguyên vào PowerShell 5.1; trên Windows có thể chạy trong WSL/lab shell tương thích.

### 21.2. Bảng kết quả cần thu trước khi thao tác

| Test | Server chain | Client trust | Hostname verify | Expected |
| --- | --- | --- | --- | --- |
| LAB-A | leaf + intermediate | Root R | `lab-api.example.test` | Pass |
| LAB-B | leaf + intermediate | Root R | `wrong-api.example.test` | Name mismatch |
| LAB-C | leaf only | Root R | `lab-api.example.test` | May fail path (no intermediate) |
| LAB-D | leaf + intermediate | Java default without R | `lab-api.example.test` | PKIX/trust fail |
| LAB-E | leaf + intermediate | Java scoped store with R | `lab-api.example.test` | Pass |
| LAB-F | leaf + intermediate | Java scoped store with R | wrong name | Name mismatch |

Kết quả phụ thuộc phiên bản/vị trí CA; nếu default Java truststore **đã có** root lab do ai đó import (điều không nên xảy ra), LAB-D sẽ không còn là phép thử chứng minh CA missing. Với LAB-C, nếu client có intermediate I trong local store/AIA retrieval, có thể pass; cần ghi rõ context và kiểm `s_client -showcerts`. **Không ép chương trình fail bằng cách giảm security**; thay trust inputs trong lab đúng cách.

## 22. Lab phần 1: tự tạo root và intermediate CA

### 22.1. Tạo root CA ngắn hạn

~~~bash
# Chạy trong thư mục lab riêng đã được cấp quyền; OpenSSL 1.1.1+/3.x.
umask 077
openssl req -x509 -newkey rsa:2048 -nodes -sha256 \
  -days 7 \
  -subj "/CN=Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:1" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -keyout root.key -out root.pem

# Kiểm public root, không in private key.
openssl x509 -in root.pem -noout -subject -issuer -dates -fingerprint -sha256
openssl x509 -in root.pem -noout -ext basicConstraints
~~~

`-nodes` tạo private key không mã hóa, **chỉ dùng trong lab cô lập** với file permissions chặt chẽ; trong PKI production cần key protection/HSM và quy trình phê duyệt. OpenSSL version có thể cảnh báo tùy key algorithms, options hoặc security settings; không sửa JDK production để chạy lab.

### 22.2. Tạo yêu cầu ký intermediate

~~~bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout intermediate.key -out intermediate.csr \
  -subj "/CN=Lab Intermediate CA"

# File extension của intermediate, chỉ trong lab:
cat > intermediate.ext <<'EOF'
basicConstraints=critical,CA:TRUE,pathlen:0
keyUsage=critical,keyCertSign,cRLSign
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF

openssl x509 -req -in intermediate.csr \
  -CA root.pem -CAkey root.key -CAcreateserial \
  -days 5 -sha256 \
  -extfile intermediate.ext -out intermediate.pem
~~~

Đây là ví dụ ký certificate bằng OpenSSL trong **lab**, không thay thế hệ PKI doanh nghiệp. `-CAcreateserial` tạo serial tracking file tại thư mục lab; không dùng cách tự phát hành/serial như vậy cho PKI production. Phải bảo vệ `root.key` và `intermediate.key`, không commit source control.

### 22.3. Đọc intermediate và path

~~~bash
openssl x509 -in intermediate.pem -noout \
  -subject -issuer -dates -fingerprint -sha256
openssl x509 -in intermediate.pem -noout -ext basicConstraints
openssl x509 -in intermediate.pem -noout -ext keyUsage

openssl verify -CAfile root.pem intermediate.pem
~~~

Expected trong lab: certificate subject Intermediate I, issuer Lab Root CA, `CA:TRUE`, `keyCertSign`, verify OK. Nếu không, **dừng** và kiểm extension generation; đừng tiếp tục xây leaf trên một CA certificate sai constraints.

## 23. Lab phần 2: cấp leaf đúng SAN và chạy TLS server

### 23.1. Tạo leaf certificate

~~~bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout leaf.key -out leaf.csr \
  -subj "/CN=lab-api.example.test"

cat > leaf.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:lab-api.example.test,DNS:alt.lab-api.example.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF

openssl x509 -req -in leaf.csr \
  -CA intermediate.pem -CAkey intermediate.key -CAcreateserial \
  -days 2 -sha256 \
  -extfile leaf.ext -out leaf.pem

openssl x509 -in leaf.pem -noout -subject -issuer -dates
openssl x509 -in leaf.pem -noout -ext subjectAltName
~~~

Nếu `leaf.pem` không có SAN mong đợi, **đừng dùng CN để chữa**; kiểm `leaf.ext`, CSR/CA signing và OpenSSL options, tạo lại đúng chứng thư trong lab. Private key ở `leaf.key` là bí mật; trong production server key rotation và CA policy phải do owner kiểm soát.

### 23.2. Kiểm chain offline trước server

~~~bash
openssl verify -CAfile root.pem \
  -untrusted intermediate.pem \
  -verify_hostname lab-api.example.test leaf.pem

openssl verify -CAfile root.pem \
  -untrusted intermediate.pem \
  -verify_hostname wrong-api.example.test leaf.pem
~~~

Kỳ vọng phép đầu pass; phép thứ hai fail hostname. **Không thêm `-verify_hostname`** thì có thể xác minh issuer path nhưng **chưa xác minh HTTPS identity** — một lỗi thiết kế test phổ biến.

### 23.3. Chạy server với full intermediate chain

~~~bash
# Trong một terminal lab. -cert_chain hỗ trợ trên OpenSSL 3.x / bản phù hợp.
openssl s_server \
  -accept 127.0.0.1:8443 \
  -cert leaf.pem -key leaf.key \
  -cert_chain intermediate.pem \
  -www
~~~

Nếu OpenSSL bản lab không hỗ trợ `-cert_chain`, xem `openssl s_server -help` theo version hoặc dùng server TLS thử nghiệm có cấu hình fullchain PEM (leaf + intermediate), không giả định mọi implementation nhận chain theo cùng cách. Chạy **loopback only**, không bind `0.0.0.0` nếu không cần. Không khởi chạy server TLS tự ký trên production hoặc mở port ra Internet.

### 23.4. Kiểm full chain, SNI và hostname

Từ terminal khác trên cùng lab host:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername lab-api.example.test \
  -verify_hostname lab-api.example.test \
  -CAfile root.pem \
  -verify_return_error -showcerts < /dev/null

# Kiểm wrong hostname mà vẫn giữ cùng TLS server/CA:
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername lab-api.example.test \
  -verify_hostname wrong-api.example.test \
  -CAfile root.pem \
  -verify_return_error < /dev/null
~~~

Phép đầu kiểm server chain và name, phép thứ hai cố tình mismatch. SNI vẫn là `lab-api.example.test` khi thử wrong verify hostname để **chỉ thay một biến**; nếu cùng lúc đổi SNI, server có thể trả chứng thư khác và phép thử sẽ không cô lập hostname verifier.

### 23.5. Tạo biến thể thiếu intermediate

Dừng server lab (Ctrl+C trong terminal được phép), rồi khởi động lại **không có** `-cert_chain`:

~~~bash
openssl s_server -accept 127.0.0.1:8443 \
  -cert leaf.pem -key leaf.key -www
~~~

Client thử như phần 23.4 với `-CAfile root.pem` nhưng **không cung cấp intermediate I ở trust context**. Trên môi trường lab mới, phép xác minh thường fail `unable to get local issuer certificate` hoặc tương tự. Nếu vẫn pass, kiểm root/issuer/cached intermediate và OpenSSL chain-building settings; **ghi kết quả thực**, không sửa dữ liệu cho khớp dự đoán. Lệnh `-showcerts` phải chỉ ra server gửi leaf mà không gửi I.

Để đối chứng, khởi động full-chain server lại và thử lần nữa; nếu pass với cùng URL/CA nhưng missing-chain server fail, có bằng chứng mạnh rằng **việc gửi intermediate** là yếu tố gây lỗi.

## 24. Lab phần 3: Java truststore và phép thử trên đúng runtime

### 24.1. Tạo truststore **riêng cho lab** chứa root public certificate

~~~bash
# Chỉ thao tác trong thư mục LAB đã phê duyệt.
keytool -importcert -alias lab-root -file root.pem \
  -keystore lab-trust.p12 -storetype PKCS12

# keytool hỏi password tương tác; không hardcode trong command/history.
keytool -list -v -alias lab-root \
  -keystore lab-trust.p12 -storetype PKCS12
~~~

Khi import, xác nhận SHA-256 fingerprint của root CA do chính bạn tạo và keytool prompt. Không copy password vào chat, logs hay source control. Không import `root.key` hoặc `leaf.key` vào truststore; đó là private keys. Nếu dùng CI/container, secret handling phải theo cơ chế quản lý bí mật của tổ chức, không đặt plaintext trong JVM args hiển thị qua `ps`.

### 24.2. Java HTTPS client với truststore có kiểm soát và không tắt verifier

Code dưới đây phù hợp Java 11+; người học có thể lưu là `LabClient.java` **trong thư mục lab của họ**. Nó đọc password truststore từ terminal tương tác thay vì hardcode, dựng `TrustManagerFactory` và `SSLContext` tin đúng Root R, rồi gọi URL hostname được cấp phép:

~~~java
import java.io.Console;
import java.io.FileInputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class LabClient {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: LabClient truststore.p12 https://lab-api.example.test:8443/");
        }
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                "Run interactively in lab or use an approved secret manager");
        }
        char[] password = console.readPassword("Truststore password: ");
        try {
            KeyStore store = KeyStore.getInstance("PKCS12");
            try (FileInputStream in = new FileInputStream(args[0])) {
                store.load(in, password);
            }
            TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());
            tmf.init(store);

            SSLContext context = SSLContext.getInstance("TLS");
            context.init(null, tmf.getTrustManagers(), new SecureRandom());

            HttpClient client = HttpClient.newBuilder()
                    .sslContext(context)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
            HttpRequest req = HttpRequest.newBuilder(URI.create(args[1]))
                    .timeout(Duration.ofSeconds(10))
                    .GET().build();
            HttpResponse<String> response =
                    client.send(req, HttpResponse.BodyHandlers.ofString());
            System.out.println("HTTP status=" + response.statusCode());
        } finally {
            java.util.Arrays.fill(password, '\0');
        }
    }
}
~~~

**Quan trọng:** Java URL vẫn phải là `https://lab-api.example.test:8443/` để HTTPS hostname verifier so SAN đúng. Bởi server lab chỉ bind loopback `127.0.0.1`, cần **giải pháp phân giải tên riêng trong lab** (như tên trong file hosts của sandbox/isolated DNS, hoặc server name mapped đúng trong lab), có quyền và rollback. Nếu URL đổi thành `https://127.0.0.1:8443/` thì leaf không có IP SAN 127.0.0.1 nên phép thử **đúng ra phải báo mismatch**. Đừng thêm insecure hostname verifier; nếu không thể tạo hostname mapping an toàn, chỉ dùng OpenSSL `-connect 127.0.0.1 -verify_hostname lab-api.example.test` để minh họa tên, ghi Java lab chưa được chạy.

### 24.3. Các phép thử Java

1. Server **full chain**, `lab-trust.p12` có Root R, URL `lab-api.example.test` → kỳ vọng TLS pass và HTTP response server lab (nếu đường DNS/port đúng).
2. Server **leaf only**, same truststore/URL → có thể PKIX fail vì intermediate bị thiếu.
3. Server full chain nhưng Java dùng **default JDK trust** chưa có Root R → kỳ vọng PKIX fail.
4. Server full chain và scoped truststore có Root R nhưng URL **wrong-api.example.test** cùng server IP → hostname verification fail.
5. Lặp với JSSE debug `ssl,handshake,trustmanager` có giới hạn; ghi chain, SAN, trust anchor và exception class.

Phép thử phải được thực hiện với **cùng Java runtime/source/hostname IP mapping** trừ biến cần thay. Nếu app dùng Netty native TLS provider hoặc custom host verifier, ví dụ Java HttpClient này **không** đại diện cho app đó; cần thêm app-specific probe.

### 24.4. Tiêu chí lab hoàn thành

- Có bảng 5 test results, actual exit/error, không chỉ “pass/fail”.
- Phân biệt `wrong hostname` lỗi dù root+intermediate đầy đủ.
- Phân biệt `missing intermediate` fail dù root trust đúng.
- Phân biệt `untrusted root` fail dù server full chain đúng.
- Có `s_client -showcerts` cho leaf-only/fullchain và Root R fingerprint.
- Không import leaf hoặc tắt hostname verification để chạy qua.
- Chạy/cấu hình truststore chỉ trong **lab**, không thay Java global cacerts của production.
- Ghi rõ khi một client có AIA/cache intermediate làm LAB-C pass và cách đối chứng vẫn chứng minh server thiếu intermediate.




## 25. Tình huống A — Đổi DNS sang LB mới, nhưng thiếu SNI nên nhận chứng thư mặc định

**Bối cảnh giả định:** 10% Java clients báo `No subject alternative DNS name matching payments.example.com found`. Browser từ văn phòng thường pass. Dịch vụ chuyển sang LB chung, chứa hai virtual hosts, một số health probes hoặc custom Java TLS clients không gửi SNI.

~~~text
LB virtual hosts:
  SNI payments.example.com -> cert P, SAN=payments.example.com
  SNI api.example.com      -> cert A, SAN=api.example.com
  no/mismatched SNI        -> default cert D, SAN=default.example.com

Observed:
  Client Java #1 SNI payments.example.com -> cert P, verified HTTPS 200
  Client Java #2 no SNI -> cert D, hostname verifier rejects
  openssl s_client without -servername -> cert D
  openssl s_client with -servername payments.example.com -> cert P
~~~

**Giả thuyết cần kiểm:** client hoặc proxy chặng đó không gửi SNI theo expected configuration, LB default certificate được chọn. Không khẳng định cert P sai chỉ vì test không SNI thấy D.

**Điểm đo:** source Java process/client library version, actual selected LB IP, ClientHello SNI via authorized endpoint logs/JSSE debug, LB virtual host mapping, leaf SAN/fingerprint với và không có `-servername`. Kiểm URL hostname mà Java verifier sử dụng; một `Host` HTTP header đúng **không thay thế** ClientHello SNI.

**Sửa hẹp:** cấu hình client TLS/SNI hoặc LB vhost/certificate binding đúng tên; nếu client cũ không hỗ trợ SNI theo yêu cầu, phải có phương án kiến trúc phù hợp và security review, không tắt hostname verifier. Không tạo certificate wildcard tràn lan chỉ để che SNI sai.

**Hậu kiểm:** cùng client/Pod previously failing gửi SNI phù hợp, nhận cert P SAN đúng, OpenSSL verified và Java HTTPS business GET pass; other vhosts tiếp tục nhận đúng cert và unknown hostname vẫn bị từ chối.

## 26. Tình huống B — Alias CNAME mới nhưng leaf thiếu DNS SAN tên alias

**Bối cảnh giả định:** nhóm chuyển `payments.example.com` thành CNAME tới `api-gw.example.net`. Route/TCP/TLS handshake tới gateway có thể chạy được với hostname `api-gw.example.net`. Nhưng ứng dụng Java tiếp tục dùng URL `https://payments.example.com` và gặp hostname mismatch.

~~~text
DNS:
  payments.example.com CNAME api-gw.example.net
  api-gw.example.net A 192.0.2.20

Java URL:
  https://payments.example.com/api/read

Server leaf:
  Subject CN=api-gw.example.net
  SAN DNS:api-gw.example.net
  SAN DNS:payments.example.com MISSING

Tests:
  -verify_hostname api-gw.example.net -> chain/name pass
  -verify_hostname payments.example.com -> mismatch
~~~

**Phân tích:** DNS CNAME là cơ chế phân giải/routing, **không tự cấp thêm identity** cho chứng thư của target. URL host `payments.example.com` phải được SAN bao phủ; HTTP Host/SNI theo URL hoặc theo proxy policy cần nhất quán. Root CA import không sửa SAN.

**Đối chứng:** đọc leaf SAN với đúng SNI source app; test fixed IP bằng `s_client -connect IP:443 -servername payments.example.com -verify_hostname payments.example.com`; compare với target hostname trong lab. Kiểm server vhost: có thể cert đúng cho alias nhưng LB trả default cert.

**Sửa:** PKI owner cấp leaf bao phủ các DNS identities thực cần dùng, cấu hình ingress SNI certificate binding, không tắt hostname verification hay thay app URL sang raw IP. Nếu hệ thống thực thiết kế dùng target hostname duy nhất, cập nhật URL/service discovery có review và kiểm redirects/Host/auth.

**Hậu kiểm:** Java cùng URL alias TLS verified và HTTP business pass, các old hostnames/wildcard cases cần thiết vẫn hợp lệ, những hostname trái quyền vẫn fail; no global truststore bypass.

## 27. Tình huống C — Chỉ LB thứ hai quên gửi intermediate

**Bối cảnh giả định:** DNS `payments.example.com` có hai A records tới LB-A và LB-B. Cùng certificate leaf có SAN đúng và issuer Intermediate I, nhưng LB-B chỉ cấu hình `leaf.pem` thay vì `fullchain.pem`. Java app gặp `PKIX path building failed` trên khoảng 15% new TLS connections; một số browsers pass do intermediate cached/managed trust.

~~~text
LB-A 192.0.2.10:
  s_client -showcerts -> leaf + Intermediate I
  -CAfile root-R.pem -verify_hostname payments.example.com -> OK

LB-B 192.0.2.20:
  s_client -showcerts -> leaf only
  -CAfile root-R.pem -verify_hostname payments.example.com -> issuer/path error

Java trust store:
  Root R fingerprint present
  No Intermediate I cached or available in path builder
  selected remote IP on failing attempts = 192.0.2.20
~~~

**Phân tích:** đây là missing intermediate **trên đúng một TLS terminator**, không phải toàn Java app thiếu root. `PKIX path building failed` tự nó không đủ để khẳng định missing intermediate; sự khác biệt `-showcerts` A/B cùng root/trust và Java selected IP làm chứng cứ mạnh.

**Đối chứng:** cùng source/port/Host/SNI, ép lần lượt LB-A/B với OpenSSL/cURL `--resolve`, đọc leaf/issuer/chain count, Root R fingerprint ở đúng JVM, DNS/weighted routing distribution và request IDs. Không lấy `curl -k` pass để công nhận LB-B khỏe.

**Sửa:** cấu hình LB-B gửi leaf + Intermediate I chính xác và có chain order/hot reload theo server product. Không import intermediate vào global Java `cacerts` để che lỗi server thiếu chain nếu người quản trị terminator có thể sửa đúng.

**Hậu kiểm:** LB-A/B đều verify pass cùng CAfile, Java clients từng lỗi không còn PKIX, business HTTP pass, toàn bộ LB nodes/IPv4/IPv6 targets có fingerprint/chain nhất quán.

## 28. Tình huống D — Java container dùng JDK cacerts cũ dù host/cURL đã tin CA mới

**Bối cảnh giả định:** internal API vừa chuyển sang private Root R2. Linux host được cập nhật OS root bundle và cURL pass; một Java 17 container image cũ vẫn có trust anchors chỉ tới Root R1. Java logs trên Pod có `unable to find valid certification path` trong khi server gửi leaf + Intermediate R2-I đầy đủ.

~~~text
Host:
  curl with OS CA store -> HTTPS 200, verify OK

Java Pod:
  java.home=/opt/java/openjdk (inside container)
  custom/default trust store fingerprint set -> Root R2 absent
  server chain leaf + R2-I supplied, SAN correct
  SSLHandshakeException -> PKIX path building failed

Another Pod built with new image:
  Root R2 trusted -> HTTPS 200
~~~

**Phân tích:** trust anchor lệch giữa **OS bundle** và **JDK runtime của Pod**, không phải hostname mismatch hoặc thiếu intermediate. Cần xác nhận chính xác Pod JDK, truststore effective, image digest, mounts, custom SSLContext và Root R2 fingerprint; không chỉ nhìn file trên host.

**Sửa hẹp:** phối hợp PKI/security xác nhận Root R2 qua trusted channel, rollout trust anchor tới **scoped Java client truststore/image** với phương án overlap R1/R2 theo CA rotation, không sửa host-wide CA hay import leaf vào global JDK cho mọi applications. Nếu custom SSLContext đã init, cần config reload/restart canary có kế hoạch.

**Hậu kiểm:** chính Java Pod phiên bản mới trust R2, SAN/TLS/HTTP business pass, Root R1 retirement theo schedule và các origins khác tiếp tục xác minh; deliberate untrusted cert vẫn fail.




## 29. Tình huống E — JVM property đúng nhưng ứng dụng dùng custom SSLContext khác

**Bối cảnh giả định:** SRE đã mount truststore `client-trust.p12` chứa corporate Root R, thêm `-Djavax.net.ssl.trustStore` vào JVM options. Cùng JVM, một JDK HttpClient probe pass; Spring WebClient dùng Reactor Netty native TLS provider vẫn fail certificate verification ở outbound API.

~~~text
JVM system properties:
  javax.net.ssl.trustStore=/etc/certs/client-trust.p12
  javax.net.ssl.trustStoreType=PKCS12

Client A:
  JDK HttpClient, default JSSE SSLContext
  HTTPS verification -> PASS

Client B:
  Reactor Netty WebClient bean
  Application configured separate SslContextBuilder with old CA bundle
  Selected peer/SNI same origin
  Certificate validation -> FAIL
~~~

**Phân tích:** JVM properties không tự áp cho tất cả SSLContexts. Netty/OpenSSL native TLS và custom trust managers có thể dùng trust material riêng, thậm chí chạy mà không tạo JSSE trust debug tương ứng. Nếu các client thực ra dùng proxy/remote endpoint khác, phải loại trừ trước khi quy truststore.

**Bằng chứng:** WebClient connector/client factory config, TLS provider/version, selected IP/SNI, server chain fingerprint, JDK settings, client-specific CA bundle/trust manager; test hai clients từ cùng Pod/namespace với URI giống nhau. Đừng copy stacktrace “PKIX” từ one library sang giả định về library khác.

**Sửa:** cấu hình đúng **client bean** trust CA theo certificate policy của service, không thay global truststore cho tất cả workloads. Đồng bộ CA rotation với SslContext reload lifecycle, bảo vệ file mounts. Tuyệt đối không sửa thành `InsecureTrustManagerFactory` hoặc custom trust-all.

**Hậu kiểm:** WebClient thật HTTPS verified và business response pass; JDK HttpClient cùng Pod vẫn pass, deliberately untrusted/mismatched cert vẫn bị từ chối, không regression khác sau TLS provider update.

## 30. Tình huống F — mTLS server từ chối client cert, bị nhầm thành Java không tin server

**Bối cảnh giả định:** Java service gọi `https://mtls.partner.example.com`. Server leaf có SAN đúng, chain được Java trust. Handshake vẫn fail; client log có `Received fatal alert: bad_certificate`. Team đề xuất import thêm root CA server vào Java truststore, dù root đã có.

~~~text
Client verifies server chain:
  leaf + intermediate, trusted Root R
  SAN mtls.partner.example.com correct

Server sends CertificateRequest:
  Request client TLS certificate

Java:
  configured identity keystore missing expected alias/private key
  or client cert expired / no clientAuth EKU
  server rejects client identity
  fatal alert: bad_certificate / certificate_required (version dependent)
~~~

**Phân tích:** lỗi nằm ở **hướng xác thực client→server**, không phải Java xác minh server certificate. Cần xác nhận ai phát alert, giai đoạn CertificateRequest/Certificate/CertificateVerify và service identity. Nếu Java báo local PKIX trước, đó có thể là vấn đề khác; không suy chỉ từ chuỗi `bad_certificate`.

**Đối chứng:** test mTLS từ client đúng bằng identity keystore/alias trong lab, kiểm client cert validity/EKU/issuer, server acceptable CAs/trust policy, JSSE keymanager debug. Không sử dụng private client key ở terminal/laptop không được phép.

**Sửa:** cung cấp/rotate đúng client identity certificate chain và private key qua secret manager theo PKI owner; cập nhật alias/KeyManager selection hoặc server trust client CA khi policy cho phép. Không tắt server cert verification hoặc bật anonymous/no-client-cert để che lỗi.

**Hậu kiểm:** đúng Java client với service identity được ủy quyền có TLS mTLS và HTTP response mong đợi; một client thiếu/không hợp lệ vẫn bị từ chối; keys/logs được bảo vệ.

## 31. Tình huống G — IPv4 LB đúng certificate, IPv6 LB còn chứng thư cũ

**Bối cảnh giả định:** DNS `payments.example.com` trả A và AAAA. Java clients có khả năng IPv6 chọn endpoint IPv6 theo policy, nhưng LB IPv6 chưa được cập nhật chứng thư sau rotation; cURL trên laptop IPv4-only pass.

~~~text
DNS:
  A    192.0.2.20 -> LB v4: SAN payments.example.com, full chain R2
  AAAA 2001:db8::20 -> LB v6: SAN old-payments.example.com, chain R1

Client A (IPv4):
  selected IP=192.0.2.20, TLS verified, HTTP 200

Client B (dual-stack):
  selected IP=2001:db8::20, TLS hostname mismatch
  occasionally falls back to IPv4 depending on client behavior
~~~

**Phân tích:** lỗi TLS “gián đoạn” vì **endpoint selection/IP family**, không nhất thiết DNS cache sai hoặc Java truststore thiếu CA. Nếu LB v6 còn cert cũ đúng SAN nhưng Root R1 retired, lỗi có thể thành PKIX thay vì SAN mismatch. Phải thu cert fingerprints của cả families, SNI và actual Java remote IP.

**Kiểm chứng:** `dig A`/`dig AAAA` tại source, `curl -4/-6` có verify và `openssl s_client -connect [IPv6]:443 -servername payments.example.com -verify_hostname payments.example.com` theo OpenSSL syntax, LB instance/target config và health. Khi IPv6 TCP không qua được, chữa route/security trước khi quy cert.

**Sửa:** deploy chứng thư/chain đúng nhất quán cho IPv4 và IPv6 TLS termination, hoặc rollback AAAA có kiểm soát nếu kiến trúc chưa hỗ trợ dual-stack. Không tắt IPv6 toàn fleet hoặc bỏ verify trên Java để che rotation không đồng bộ.

**Hậu kiểm:** Java dual-stack clients trên affected zone verified HTTPS cả A/AAAA theo policy, remote IP/family được ghi, response business đúng, negative controls giữ nguyên và rotation status consistent.

## 32. Tình huống H — Trust anchor có nhưng intermediate hết hạn hoặc bị policy từ chối

**Bối cảnh giả định:** Java container đã trust Root R. Server gửi full chain leaf→Intermediate I→R, SAN đúng. Sau JDK security update, chỉ một số clients báo certificate path validation failure. Kỹ sư nhìn `keytool -list` thấy Root R và khẳng định “Java bị bug”.

~~~text
Server leaf:
  SAN payments.example.com
  valid until next month
  EKU serverAuth

Intermediate I:
  validity expired yesterday
  or signature algorithm disabled by newer JDK policy
  or keyUsage/basicConstraints inappropriate

Java runtimes:
  Image v1 JDK older policy may accept a different path
  Image v2 JDK newer policy rejects invalid chain
  Truststore root R present in both images
~~~

**Phân tích:** **Có root** chỉ là một điều kiện. PKIX path còn cần intermediate signature, validity, constraints, algorithms và policy; có thể có cross-sign path khác nếu server chọn chain không phù hợp. Đừng import thêm leaf hoặc tắt `jdk.certpath.disabledAlgorithms`/clock validation vì sẽ che chính sách bảo mật.

**Kiểm chứng:** đọc từng cert `-dates`, fingerprint, issuer, BasicConstraints, keyUsage, signatureAlgorithm; `openssl verify -CAfile root -untrusted intermediate -verify_hostname`; Java certpath debug cùng JDK version/alg constraints. Nếu nguồn có clock drift, kiểm UTC/NTP; nếu lỗi revocation, điều tra OCSP/CRL/egress/policy thay vì gán chung “expired”.

**Sửa:** PKI owner phát hành/triển khai chain hợp lệ với intermediate còn hiệu lực và thuật toán được phép, phối hợp root/chain rollover; cập nhật JVM truststore/PKI policy đúng quy trình nếu cần. Không tắt verification hoặc lùi đồng hồ.

**Hậu kiểm:** cả JDK images/affected Pods kiểm certificate mới qua PKIX+hostname, business HTTPS pass, previous supported clients còn hoạt động trong migration window; chứng thư quá hạn/wrong-name/trust-unapproved vẫn fail.




## 33. Ba mươi bài tập tự kiểm tra có đáp án

### Bài 1 — TLS lỗi sau TCP connect

Java TCP `192.0.2.20:443` bắt tay được nhưng sau ClientHello báo `SSLHandshakeException`. Có thể nói firewall đã chặn SYN không?

**Đáp án:** Không. TCP handshake đã thành công cho 5-tuple đó. Kiểm SNI, server certificate, chain/trust manager, TLS protocol/mTLS và exception cause. Không quy lỗi route mà chưa có packet evidence.

### Bài 2 — SNI và SAN có phải cùng một thứ?

Client truyền SNI `payments.example.com` nhưng nhận leaf SAN chỉ `api.example.com`. SNI đã đúng thì hostname verification phải pass?

**Đáp án:** Không. SNI giúp server chọn cert, còn client vẫn kiểm SAN có `payments.example.com`. Có thể LB binding sai hoặc leaf không bao phủ tên.

### Bài 3 — OpenSSL không truyền SNI

`openssl s_client -connect IP:443` hiển thị default cert `default.example.com`. Đã chứng minh HTTPS `payments.example.com` sẽ nhận chứng thư sai chưa?

**Đáp án:** Chưa. Phải lặp đúng `-servername payments.example.com -verify_hostname payments.example.com -verify_return_error` và so SAN/fingerprint của cert được trả ở same IP.

### Bài 4 — CN đúng, SAN sai

Leaf có `CN=payments.example.com` nhưng chỉ `DNS:api.example.com` trong SAN. Có nên dựa vào CN để Java accept không?

**Đáp án:** Không. HTTPS hiện đại ưu tiên SAN; cần phát hành cert có DNS SAN đúng URL và cấu hình vhost, không bật CN fallback tùy ý.

### Bài 5 — Wildcard một nhãn

`DNS:*.example.com` có match `a.b.example.com` và `example.com` không?

**Đáp án:** Thông thường không; wildcard kiểu này khớp một nhãn như `api.example.com`, không khớp apex hay nhiều cấp. Phải tuân verifier/CA policy thực và dùng SAN chính xác.

### Bài 6 — Literal IP URL

Leaf có `DNS:payments.example.com`, không có IP SAN. `curl https://192.0.2.20/` báo hostname mismatch. Sửa bằng cách thêm `-k`?

**Đáp án:** Không. Test HTTPS với hostname URL và ép IP bằng `--resolve payments.example.com:443:192.0.2.20`; giữ SNI và hostname verification. Chỉ cấp IP SAN nếu thiết kế thực cần URL IP literal và PKI cho phép.

### Bài 7 — CNAME sang host mới

`payments.example.com CNAME edge.example.net`; cert chỉ có `DNS:edge.example.net`. Java dùng URL `payments.example.com` có được match không?

**Đáp án:** Không. CNAME không tự cấp identity SAN cho alias. Cần cert SAN `payments.example.com` hoặc sửa URL theo kiến trúc đã được phê duyệt, không tắt verifier.

### Bài 8 — Full chain là gì?

Leaf do Intermediate I ký, I do Root R ký. Server thường cần gửi gì trong TLS?

**Đáp án:** Leaf và intermediate I cần thiết; root trust anchor thường đã có ở client và không cần gửi. Client phải tin Root R, và path/validity/constraints vẫn phải pass.

### Bài 9 — Missing intermediate và root đã tin

Java tin Root R, server chỉ gửi leaf Issuer I, và client không có I. `PKIX path building failed` có thể do gì?

**Đáp án:** Thiếu intermediate giúp dựng chain. Xem `s_client -showcerts` đúng SNI/IP, so offline `openssl verify -CAfile R -untrusted I -verify_hostname`; ưu tiên sửa server fullchain.

### Bài 10 — Full chain nhưng Java fail

Server gửi leaf+I đầy đủ, OpenSSL với Root R pass, Java app vẫn PKIX fail. Có thể chắc chắn Java bug không?

**Đáp án:** Không. Kiểm Java runtime/truststore thật, custom SSLContext/proxy, Root R fingerprint, JDK algorithm constraints, certificate dates/revocation và server chain Java thực nhận.

### Bài 11 — Lệnh OpenSSL thiếu verify hostname

`openssl s_client -connect host:443 -CAfile root.pem -verify_return_error` trả verification OK. Có chứng minh cert SAN đúng hostname ứng dụng không?

**Đáp án:** Chưa chắc. Cần chỉ định `-verify_hostname expected-host` và đúng `-servername`, hoặc dùng HTTPS client bật verification phù hợp.

### Bài 12 — `CONNECTED` có nghĩa gì?

`s_client` in `CONNECTED(00000003)` rồi báo `unable to get local issuer certificate`. TLS đã hoàn toàn được xác minh chưa?

**Đáp án:** Không. CONNECTED chỉ thể hiện đã mở TCP; issuer path không xác thực được. Kiểm exit status, verify return code và chain/trust.

### Bài 13 — `-CAfile` và `-untrusted`

Trong `openssl verify -CAfile root.pem -untrusted intermediate.pem leaf.pem`, intermediate có trở thành trust anchor không?

**Đáp án:** Không mặc định. `-untrusted` cung cấp chain candidate, `-CAfile` chỉ định trust material. Vẫn cần kiểm SAN với `-verify_hostname`.

### Bài 14 — Browser pass, Java fail

Browser trên laptop pass URL, Java Pod fail PKIX. Nêu ba biến cần so trước khi sửa CA.

**Đáp án:** Source/selected remote IP/SNI/proxy chain có giống không; Java `java.home`/effective truststore có Root đúng không; intermediate/path policy/AIA differences. Browser pass không xác minh Pod truststore.

### Bài 15 — Keytool ở laptop

`keytool -list -cacerts` trên laptop chứa Root R, Pod Java vẫn fail. Có đủ nói Root R trong Pod không?

**Đáp án:** Không. Phải xem đúng JDK vendor/java.home và truststore trong **Pod/process**, custom `SSLContext` và CA fingerprint. Laptop JDK không đại diện production runtime.

### Bài 16 — Alias tên đẹp nhưng fingerprint khác

Truststore có alias `corp-root`; PKI owner nói Root R fingerprint mới khác. Đã có đúng Root R chưa?

**Đáp án:** Chưa. Alias tùy đặt; kiểm subject, SHA-256 fingerprint, certificate chain/issuer qua out-of-band PKI approval. Không import một CA giả chỉ vì alias giống tên.

### Bài 17 — Import leaf để hết PKIX

Kỹ sư định import leaf production vào global `cacerts`. Vì sao không nên là cách sửa mặc định?

**Đáp án:** Có thể tạo trust anchor/hardcode endpoint gây rủi ro rotation và che server thiếu intermediate/untrusted root, áp toàn JVM. Sửa server fullchain hoặc scoped trusted root CA theo PKI policy.

### Bài 18 — Java custom SSLContext

JVM property chỉ đúng `client-trust.p12`, nhưng Netty WebClient dùng trust manager được tạo từ file khác. Đổi JVM property có chắc giải quyết không?

**Đáp án:** Không. Xác định effective TLS provider/SSLContext của WebClient; cập nhật đúng scoped trust material, không dùng trust-all. Kiểm same IP/SNI để loại biến khác.

### Bài 19 — mTLS bad_certificate

Server leaf SAN đúng, Java trust server chain OK, nhưng server gửi `bad_certificate` sau CertificateRequest. Root cause nghi ở đâu?

**Đáp án:** Có thể server từ chối **client certificate**: keystore/key alias, private key, expired client cert, clientAuth EKU hoặc server trust/policy. Xác định bên gửi alert và full handshake; không chỉ import thêm server CA.

### Bài 20 — Cert thời gian không hợp lệ

Certificate có `NotBefore` ngày mai nhưng client hôm nay đang đúng UTC. Root R được trust. TLS có pass không?

**Đáp án:** Không nên pass; leaf chưa có hiệu lực. PKI owner cần phát hành/triển khai cert đúng validity hoặc thay lịch rotation; không chỉnh đồng hồ client để lách.

### Bài 21 — Intermediate CA:FALSE

Một certificate được dùng làm issuer của leaf nhưng Basic Constraints `CA:FALSE`. Có đủ khi root đã trust?

**Đáp án:** Không. Non-CA không được dùng như intermediate CA hợp lệ trong PKIX path; cần issuer CA có CA:TRUE và keyCertSign đúng, chứ không import leaf để lách.

### Bài 22 — Key Usage/EKU

Leaf có `extendedKeyUsage=clientAuth` duy nhất và được dùng làm TLS server cert. Trust root đã đủ chưa?

**Đáp án:** Chưa. Client có thể từ chối do purpose mismatch; cần serverAuth và key usage phù hợp TLS implementation/policy. Không giảm policy để chấp nhận.

### Bài 23 — JDK update gây certpath fail

Sau cập nhật JDK, chain sử dụng signature algorithm yếu bị từ chối. Cách khắc phục đúng?

**Đáp án:** Đọc `jdk.certpath.disabledAlgorithms`/actual chain và phối hợp PKI owner phát hành chain thuật toán được hỗ trợ; không tắt algorithm restrictions chỉ để restore tạm không kiểm soát.

### Bài 24 — Revocation

Lỗi TLS chỉ ở subnet không tới được OCSP/CRL responder; có nên tắt revocation toàn fleet không?

**Đáp án:** Không. Xác định revocation policy, responder endpoint, DNS/TCP/Proxy và fail-open/fail-closed behavior; khắc phục connectivity/PKI theo owner. Không mặc định mọi JSSE client đều bật revocation.

### Bài 25 — IPv4/v6 cert skew

`curl -4` verified 200; Java dual-stack chọn AAAA và báo hostname mismatch. Điều gì cần kiểm?

**Đáp án:** Actual selected IPv6 IP, SNI, cert SAN/fingerprint/chain tại IPv6 terminator và route; không coi IPv4 TLS success là bằng chứng IPv6. Sửa rotation/bind tại đúng target.

### Bài 26 — Một LB thiếu intermediate

LB-A gửi leaf+I, LB-B chỉ leaf; Java error chỉ với remote IP B. Nên sửa gì?

**Đáp án:** TLS terminator LB-B phải gửi đủ intermediate I/fullchain phù hợp. Test với đúng SNI/CA/root/hostname trên cả LB-A/B, không import intermediate vào mọi Java client để che server misconfiguration.

### Bài 27 — Cùng Java version, nhưng trust khác

Hai Pods cùng Java 17, một dùng mounted `client-trust.p12`, một dùng default `cacerts`. Chỉ Pod thứ hai fail. Kết luận gì?

**Đáp án:** Nghi effective trust anchors khác; kiểm path/type/load/reload và CA fingerprint. “Cùng Java 17” không đủ chứng minh cùng truststore.

### Bài 28 — Proxy terminate TLS

Browser cURL public LB pass; service mesh ingress→backend mTLS fail. Sửa public cert giải quyết?

**Đáp án:** Chưa có căn cứ. Cần kiểm TLS leg nội bộ, mesh identity/SPIFFE, internal CA, trust and mTLS policies; public TLS #1 có thể vẫn đúng. Không kết luận từ ngoài vào thay cho backend leg.

### Bài 29 — New connection vs existing socket

Cert mới đã rollout, một long-lived gRPC channel vẫn giao tiếp được trên TLS connection cũ. Đã kiểm chắc new cert/truststore Java chưa?

**Đáp án:** Chưa. Existing channel không nhất thiết làm full certificate validation lại. Kiểm new TLS handshakes từ đúng source/SNI, selected endpoint/cert fingerprint, rồi gRPC method và drain path.

### Bài 30 — Điều kiện đóng incident

Sau khi import Root R vào scoped Java truststore, GET `/health` pass nhưng chưa kiểm SAN trên IPv6 target, business API và negative controls. Được tuyên bố khắc phục hoàn toàn chưa?

**Đáp án:** Chưa. Cần xác minh source client thật, all affected IPs/termination legs, fullchain/hostname verification, application-level HTTP/gRPC, security negative tests (wrong name/untrusted cert vẫn fail), SLO và rollback/canary. Nếu thiếu, ghi `PARTIALLY VERIFIED` với chủ sở hữu rủi ro.




## 34. Mẫu biên bản điều tra TLS: lỗi sai tên, thiếu chain và Java truststore

Mẫu dùng cho mỗi **nguồn Java × URL hostname × selected TLS endpoint**. Nếu hệ thống có CDN/LB/proxy/mesh, hãy mở rộng thành nhiều records cho từng TLS leg. Báo cáo không chỉ ghi `SSLHandshakeException` mà phải nêu **trong giai đoạn nào thất bại, server gửi chain gì, Java tin CA nào và hostname nào đang được verify**.

~~~text
INCIDENT & IMPACT:
Ticket ID / severity / owner / security reviewer:
UTC first failure and affected time window:
Application service, request/trace ID, failed business path:
Error rate, affected regions/zones/Pods/replicas, retry rate:
Exact top-level exception + all nested causes (sanitized):
Change history: cert rotation, DNS/LB, JDK image, truststore mount, proxy:
Canary/rollback plan and stop criteria:

REAL CLIENT CONTEXT:
Actual Java process / PID / image/version / java.home / vendor/JDK:
Operating system / container / network namespace / region/AZ:
Source IP/interface/Pod, source-to-target TCP port and protocol:
FQDN/URL hostname and HTTP Host/:authority:
DNS A/AAAA/CNAME answer and actual selected remote IP:
Forward proxy, CONNECT, sidecar, CDN, TLS LB/ingress/mesh:
Is the certificate checked on leg #1 or #2/#3?
TLS version, ALPN, ClientHello SNI:
mTLS? client keystore, identity issuer/alias (do not copy private keys):
Client TLS provider/library, whether custom SSLContext is active:

SERVER CERTIFICATE EVIDENCE:
Target IP:port at exact UTC and SNI:
s_client options (including verify_hostname and verify_return_error):
Leaf Subject/Issuer/serial/fingerprint SHA-256:
SAN DNS/IP entries, expected hostname, wildcard check:
NotBefore/NotAfter and source clock UTC:
Leaf KeyUsage/EKU/serverAuth and signature algorithm:
Server-presented intermediates (count, Subject/Issuer, fingerprints):
Intermediate CA:TRUE/keyCertSign, validity, AKI/SKI:
Expected issuing CA/Root R fingerprint from PKI owner:
Fullchain configured at actual TLS terminator/version:
Other A/AAAA/LB nodes with same hostname and SNI:
OpenSSL verify outcome with known CAfile and hostname:
Any differences from output with SNI absent/altered?

JAVA TRUST EVIDENCE:
Effective javax.net.ssl.trustStore path/type/provider:
Runtime jssecacerts/cacerts if default trust manager is used:
Root R/expected anchors present? SHA-256 fingerprints:
Custom SSLContext/TrustManager/Netty native SSL provider?
Trust store mount loaded at app startup or dynamically reloaded?
JDK certpath/disabledAlgorithms/revocation policy:
JSSE or client-provider handshake logs (time bounded):
Does Java recognize intermediate chain and root?
Is the error PKIX path building vs hostname mismatch vs mTLS alert?
What other cert/path checks fail after first error is fixed?

CONTROLLED COMPARISONS:
Same IP:port and SNI, verify hostname A vs B:
Same URL/SNI, leaf-only vs fullchain in lab (if applicable):
Root R trusted vs absent in scoped lab truststore:
Correct SNI vs no SNI; note default cert behavior:
Same Java runtime source vs laptop OpenSSL/OS trust:
IPv4 vs IPv6 target and different LB backend nodes:
New TLS connection vs pooled/reused HTTP2 channel:
Same source and same proxy/mesh route?
Each test exit code, verify output, log ID, UTC timestamp:
What observation would falsify the leading hypothesis?

CHANGE & APPROVAL:
Confirmed cause or most likely cause with remaining gaps:
Smallest remedy: SAN/cert binding, complete server chain,
or approved scoped Java trust anchor/custom SSLContext:
Any independent issues (expiry/EKU/algorithm/mTLS) handled?
Security/P KI approval, cert issuance, rollout/rollback:
Private keys protected; no global trust-all/hostname bypass:
Canary target/source, zero-downtime chain overlap if needed:
Stop conditions and other services dependent on same CA:
How existing TLS sessions/channels will drain safely:

POST-CHANGE VERIFICATION:
From exact affected Java source, same hostname/SNI/remote IP:
TCP connected, TLS handshake OK, hostname verified, chain trusted:
All relevant IPv4/IPv6 and LB/ingress endpoints verified:
Application HTTP/gRPC business result and SLO:
Java certificate/path errors gone without -k or bypass:
Negative controls: wrong name and untrusted CA still rejected:
mTLS negative: unauthorized client cert rejected:
Other vhosts, clients/JDK images, root/chain rollover stable:
No new TLS handshake storm, excessive retries or connectivity regression:
Monitoring window covers relevant deployment, TTL and reconnect:
Final status PASS/PARTIAL/FAIL/ROLLED BACK, owner and residual risks:
~~~

### 34.1. Báo cáo không đủ bằng chứng

“`openssl s_client` kết nối được port 443 nên TLS không lỗi. Java vẫn PKIX thì import cert vào cacerts để hết lỗi, hoặc tạm dùng trust-all.”

**Vấn đề:** không có `-servername`/`-verify_hostname`, không biết CA path được kiểm với store nào, không biết Java process/truststore nào đang dùng, và không kiểm full chain/mTLS. Trust-all là phá điều kiện bảo mật chứ không giải quyết nguyên nhân. TCP connected không chứng minh bất kỳ điều kiện certificate nào.

### 34.2. Mẫu kết luận có chứng cứ: LB thiếu intermediate

“09:00–09:20 UTC, Java Pod `payments-worker-3` (JDK image v2, runtime truststore chứa Root R SHA-256 fingerprint đã được PKI xác nhận) thất bại kết nối tới `payments.example.com` khi chọn LB-B `192.0.2.20`. Trong cùng Pod, `openssl s_client -connect 192.0.2.20:443 -servername payments.example.com -verify_hostname payments.example.com -CAfile R.pem -verify_return_error -showcerts` trả issuer/path error; output chỉ có leaf do Intermediate I ký. Với LB-A `192.0.2.10`, leaf cùng SAN và intermediate I được gửi, verify pass. PKI team xác nhận I còn hiệu lực, CA:TRUE/keyCertSign và issuer chain tới R. Change C-102 sửa cấu hình TLS terminator LB-B gửi fullchain. Canary từ same Java source tới cả IPs verified TLS và GET API read-only pass; negative test wrong hostname vẫn fail. Không mở bất kỳ trust-all hoặc global cacerts override. Tiếp tục theo dõi TLS error rate/target distribution và rolled cert version trong window đã phê duyệt.”

Đây là **ví dụ giả định**, chỉ diễn đạt như đã xác nhận khi log/chain/fingerprint và tests thực sự có. Nếu CAfile R chỉ có trong laptop chứ không có ở Pod, phải ghi khác biệt, không copy assertion “JVM đã trust R”.

### 34.3. Mẫu kết luận có giới hạn: Java custom truststore chưa xác minh

“Bản cURL từ jumpbox verified HTTPS 200 qua public LB; Java WebClient trong Pod `api-7` có TLS certificate error khi gọi cùng FQDN. Chưa biết WebClient dùng JSSE hay Netty native/custom SslContext và cũng chưa ghi selected remote IP của Pod. Không có cơ sở kết luận root CA thiếu. Trạng thái: **PARTIAL — cần kiểm client connector/truststore, SNI và selected backend**, chưa đề nghị import CA hoặc thay certificate.”

Báo cáo thừa nhận thiếu evidence mạnh hơn một kết luận sai rồi gây sửa phạm vi rộng.

### 34.4. Lưu trữ bằng chứng an toàn

Lưu log IDs, timestamps, CA/cert fingerprints và config revision trong hệ thống có phân quyền. Chứng thư public có thể chứa hostname nội bộ; truststores và JSSE debug có thể lộ infrastructure identity. **Không** xuất client private key, keystore passwords, TLS session secrets, `Authorization` hoặc toàn bộ network capture vào ticket công khai. Khi cần so CA, phân phối public Root certificate qua nguồn PKI đã xác minh SHA-256 fingerprint riêng.

## 35. Checklist nghiệm thu

- [ ] Chủ đề đúng: **“Chẩn đoán chứng thư sai tên, thiếu intermediate hoặc trust store Java không khớp”** trong chương **Thực hành tổng hợp**.
- [ ] Có URL hostname, exact error/`Caused by`, request ID, UTC và actual Java source/PID/Pod/JDK image.
- [ ] Xác định TCP peer/remote IP, port, IPv4/IPv6, DNS selected endpoint và proxy/LB/TLS termination leg.
- [ ] Phân biệt lỗi DNS/TCP với TLS handshake và HTTP/gRPC; không gọi SYN timeout là PKIX.
- [ ] Đã biết Java client gửi SNI gì; không dùng một s_client **thiếu SNI** để kết luận vhost sai.
- [ ] Phân biệt SNI (cert selection), hostname verification (SAN), HTTP Host/:authority và TCP remote IP.
- [ ] Không dùng Common Name thay SAN khi HTTPS verifier hiện đại yêu cầu SAN.
- [ ] SAN có DNS/IP type đúng cho URL, kể cả IP literal và IDNA/wildcard boundaries.
- [ ] Kiểm wildcard chỉ bao phủ đúng nhãn và không mở rộng chứng thư vượt phạm vi cần thiết.
- [ ] Đã thu server leaf certificate đúng SNI/IP và SHA-256 fingerprint/serial.
- [ ] Đã thu **toàn chain server gửi** bằng `-showcerts`; không chỉ đọc `Subject`.
- [ ] Phân biệt leaf, intermediate CA và root trust anchor; không coi root phải được gửi trong mọi handshake.
- [ ] Leaf issuer dẫn tới đúng intermediate, signature/AKI/SKI hợp lý.
- [ ] Intermediate có CA:TRUE và keyCertSign, không hết hiệu lực hoặc vi phạm path constraints.
- [ ] Certificate NotBefore/NotAfter và client UTC đúng; không chỉnh clock để lách validity.
- [ ] Leaf có key usage/EKU phù hợp server TLS, thuật toán không bị JDK policy cấm.
- [ ] Khi có PKIX path error, đã tách missing intermediate và untrusted root bằng same CAfile/`-untrusted` test.
- [ ] `openssl s_client` có `-servername`, `-verify_hostname` và `-verify_return_error` khi tuyên bố verified.
- [ ] `openssl verify` offline có `-CAfile` trust anchor và `-untrusted` intermediate đúng, không lẫn issuer với anchor.
- [ ] Không coi `CONNECTED` hoặc `-k` HTTP 200 là certificate verification pass.
- [ ] Có thông tin Java `java.home`/vendor/version từ process thực, không từ JDK laptop.
- [ ] Đã kiểm effective `javax.net.ssl.trustStore`, `trustStoreType`, `jssecacerts`/`cacerts`, mounts và file load status.
- [ ] Có đối chiếu root CA SHA-256 fingerprint từ nguồn PKI tin cậy, không dựa alias/keytool tên đẹp.
- [ ] Đã kiểm custom SSLContext, HttpClient/WebClient/Netty/OkHttp/gRPC/JDBC TLS provider và trust manager khi dùng.
- [ ] Không mặc định browser/cURL OS CA bundle và Java truststore giống nhau.
- [ ] Khi JSSE debug không xuất hiện, đã xét native TLS provider/custom engine thay vì kết luận không có handshake.
- [ ] JSSE/certpath debug thu trên canary có time limit và redaction, không bật `all` vô hạn.
- [ ] Nếu thấy `certificate_unknown`/`bad_certificate` trong mTLS, đã kiểm đúng chiều và bên phát alert.
- [ ] Khi mTLS, identity keystore/private key/clientAuth được xử lý riêng server truststore; không chia sẻ private keys.
- [ ] Với L7 proxy/ingress/mesh, đã tách TLS leg client→proxy và proxy→backend, cùng trust CA của từng leg.
- [ ] Với DNS nhiều A/AAAA/LB targets, đã xác minh cert SAN/chain trên **mọi endpoint bị ảnh hưởng**, không chỉ một IP.
- [ ] Đã xét certificate rotation, cross-sign/root rollover, intermediate expiry và JDK algorithm constraints theo policy.
- [ ] Nếu revocation/OCSP/CRL có liên quan, đã kiểm policy/network responder thay vì tắt revocation vô điều kiện.
- [ ] Nếu certificate pinning được dùng, đã kiểm pinset/rotation riêng với PKIX trust.
- [ ] Lab root/intermediate/leaf và private keys chỉ nằm trong workspace cô lập, không import vào global production cacerts.
- [ ] Lab tái hiện **name mismatch** với full chain và trusted root, giữ cùng SNI.
- [ ] Lab tái hiện **missing intermediate** với server leaf-only và đối chứng fullchain khi client không có I.
- [ ] Lab tái hiện **wrong Java truststore/untrusted root** với full server chain và đối chứng scoped store có Root R.
- [ ] Đã nêu trường hợp LAB-C có thể pass do AIA/cached intermediate và không bịa kết quả cho khớp kỳ vọng.
- [ ] Sửa tên sai bằng SAN/cert binding đúng, không global `HostnameVerifier=true` hoặc disableHostnameVerification.
- [ ] Sửa thiếu intermediate **tại TLS terminator** bằng proper fullchain, không import leaf vào truststore để che lỗi.
- [ ] Sửa truststore Java bằng root/CA đã xác minh và scoped deployment, không trust-all hoặc giảm disabledAlgorithms.
- [ ] Change có owner, PKI/security approval, config revision, canary, stop criteria và rollback.
- [ ] Hậu kiểm từ **đúng Java process/source/SNI/IP/port** và cùng auth/HTTP business route, không chỉ `s_client` trên laptop.
- [ ] Positive control verified TLS+HTTP/gRPC pass; **negative control wrong hostname/untrusted issuer vẫn fail**.
- [ ] Khi mTLS, unauthorized client identity vẫn bị từ chối và các service khác không regression.
- [ ] Existing HTTP/2/gRPC channels/old TLS sessions được drain/rollover theo plan khi certificate rotation.
- [ ] Giám sát handshake failure counts, error rates, source cohorts, backend target distribution và p95.
- [ ] Mẫu biên bản tách rõ **quan sát, nguyên nhân được chứng minh, phần chưa kiểm và trạng thái PASS/PARTIAL/FAIL**.
- [ ] Không đóng incident chỉ vì TLS handshake pass nếu HTTP/business operation hoặc policy bảo mật chưa đạt.

**Nguyên tắc cốt lõi:** **Chứng thư sai tên phải sửa tên/SNI/SAN; server thiếu intermediate phải sửa chain ở TLS terminator; Java thiếu trust anchor phải sửa truststore thực mà ứng dụng sử dụng.** Hãy bắt đầu từ đúng nguồn và remote IP, so SAN với hostname URL, đối chiếu leaf→intermediate→root, kiểm CA fingerprint và JSSE/client TLS provider, rồi xác minh cả TLS *và* HTTP/gRPC nghiệp vụ. Không dùng `curl -k`, trust-all, hostname verification bypass hoặc import leaf bừa vào `cacerts` để biến một kết nối không được xác thực thành “đã sửa”. Khi kết quả chỉ đúng trong một client/lab/hostname, hãy ghi phạm vi; chỉ xác nhận khắc phục khi **client từng lỗi đã thành công với certificate verification bật và negative controls vẫn từ chối danh tính sai**.
