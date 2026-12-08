# Dùng OpenSSL s_client để kiểm tra thương lượng TLS

Một ứng dụng báo “không thể kết nối an toàn” chưa cho biết lỗi nằm ở DNS, đường mạng, TCP, phiên bản TLS, chứng chỉ, xác thực hai chiều hay HTTP phía sau. Công cụ `openssl s_client` giúp chủ động đóng vai **TLS client**, kết nối tới một địa chỉ/cổng xác định và hiển thị thông tin thương lượng: server có nhận kết nối không, phiên bản giao thức và bộ mã hóa nào được chọn, chứng chỉ nào được gửi, việc kiểm tra chuỗi tin cậy/tên máy chủ có thành công không, và server có yêu cầu chứng chỉ client hay không.

Bài học thuộc chương **Bộ công cụ** của mô-đun **NETWORK_TROUBLESHOOTING**. Trọng tâm là đặt `s_client` vào quy trình chẩn đoán có bằng chứng: mô tả triệu chứng và phạm vi ảnh hưởng; tách DNS/IP/routing/TCP khỏi TLS; ghi nhận kết quả chính xác; đối chiếu với `curl`, bản tin gói tin và log máy chủ; chỉ thay cấu hình khi có giả thuyết được kiểm chứng. Các ví dụ dùng tên miền `example.com` hoặc các tên miền con minh họa, và IP thuộc dải tài liệu; thay bằng tài nguyên bạn được phép kiểm thử.

## 1. Mục tiêu và giới hạn của công cụ

Sau bài học, bạn có thể:

1. Chạy phép thử TLS có **SNI** và **kiểm tra hostname** đúng cách; không lẫn lộn việc nhận được chứng chỉ với việc xác thực chứng chỉ thành công.
2. Đọc kết quả về **TLS version, cipher suite, certificate chain, verification, ALPN** và thông báo lỗi/alert; biết các trường nào chỉ là dấu hiệu, chưa đủ làm nguyên nhân gốc.
3. So sánh từng địa chỉ IP, TLS 1.2/TLS 1.3, một hoặc nhiều tên SNI, trust store và mTLS để khoanh vùng lỗi.
4. Kiểm tra tình huống **STARTTLS** và đường qua proxy khi chúng thuộc phạm vi kết nối thực tế.
5. Ghép kết quả `s_client` với DNS, TCP, `curl`, packet capture và server logs để phân biệt lỗi TLS với lỗi mạng/HTTP.
6. Ghi lại phép thử có thể tái hiện và xác nhận sau khi khắc phục, thay vì tắt xác minh TLS để “thử cho chạy”.

`s_client` không phải trình duyệt: nó không tự kiểm tra mọi chức năng ứng dụng, không dùng nhất thiết cùng trust store/proxy/cấu hình TLS như trình duyệt hoặc mobile app, và một TLS handshake thành công không chứng minh HTTP request đã được xử lý thành công. Các lệnh `-connect` thông thường kiểm tra **TLS qua TCP**, không thay thế phép thử **HTTP/3 qua QUIC/UDP**.

## 2. Nằm ở đâu trong chuỗi kết nối?

Một lượt truy cập `https://app.example.com:443` thường gồm:

~~~mermaid
flowchart TD
    A["Phân giải DNS: hostname -> địa chỉ IP"] --> B["IP/routing: chọn đường và địa chỉ nguồn"]
    B --> C["TCP: SYN -> SYN-ACK -> ACK"]
    C --> D["TLS: ClientHello, ServerHello, xác thực, Finished"]
    D --> E["HTTP request / HTTP response"]
    A -. "DNS lỗi" .-> X["Khoanh vùng ở tầng tương ứng"]
    C -. "TCP timeout/reset" .-> X
    D -. "Alert / verification failure" .-> X
    E -. "4xx/5xx hoặc nội dung sai" .-> X
~~~

Ví dụ, khi `s_client` in “CONNECTED” (hoặc một dòng xác nhận socket đã kết nối ở phiên bản cụ thể), điều đó thường chứng minh **kết nối TCP đã được thiết lập**, chứ chưa chứng minh TLS handshake đã hoàn tất. Ngược lại, kết quả “Verification: OK” cùng phiên bản TLS/cipher hợp lệ xác nhận việc kiểm tra TLS **từ phía OpenSSL theo các tham số của lệnh đó**; nó không khẳng định ứng dụng nghiệp vụ hoạt động.

### Nhìn vào quá trình thương lượng

Với TLS 1.3, luồng ở mức khái niệm:

~~~text
Client                                         Server
  |-------------- TCP connect ----------------->|
  |<------------- TCP established ---------------|
  |-- ClientHello ------------------------------->|  SNI, supported versions,
  |                                               |  cipher suites, groups, ALPN...
  |<-- ServerHello -------------------------------|  Version/cipher/key share được chọn
  |<-- EncryptedExtensions, Certificate,         |
  |    CertificateVerify, Finished --------------|  Chứng chỉ và xác thực server
  |-- Finished ---------------------------------->|  Client hoàn tất handshake
  |<========== TLS Application Data ============>|  Dữ liệu ứng dụng
~~~

Sơ đồ đơn giản hóa: một số handshake có thể yêu cầu chứng chỉ client (mTLS), session resumption hoặc cơ chế đặc biệt khác. TLS 1.2 có trình tự bản tin và cơ chế khóa khác TLS 1.3; không đọc biểu diễn của TLS 1.3 như một transcript TLS 1.2. Trong TLS 1.3, phần lớn bản tin sau ServerHello được mã hóa, nên packet capture ngoài đường đi có thể **không nhìn thấy nội dung** mà `s_client` phân tích ở đầu cuối.

Những câu hỏi tương ứng:

| Pha | Bằng chứng cần | Ý nghĩa |
| --- | --- | --- |
| DNS | IP được phân giải, resolver, A/AAAA | Đang thử đúng địa chỉ/phiên bản IP? |
| TCP | Có socket kết nối, timeout hay refused | Đã liên lạc được tới listener? |
| TLS hello | Server có trả ServerHello/alert không | Hai phía có thương lượng được TLS? |
| Chứng chỉ | Certificate chain, SAN, issuer, thời hạn | Danh tính endpoint và chuỗi tin cậy có phù hợp? |
| Thương lượng | TLS version, cipher suite, group, ALPN | Hai phía có chọn được các tham số mong muốn? |
| Xác minh | Kết quả kiểm tra CA và hostname | Có xác thực peer theo chính sách test không? |
| Ứng dụng | HTTP response, request ID, upstream logs | Dịch vụ thực sự trả lời yêu cầu đúng? |

## 3. Chuẩn bị phép thử có thể tái hiện

Trước khi chạy lệnh, ghi lại **nguồn kiểm tra**, thời gian và múi giờ, hostname, cổng, IP đích thực tế, mạng/VPN/proxy đang dùng, kết quả ứng dụng và lỗi nguyên văn. Nếu có nhiều IP từ DNS hoặc nhiều load balancer nodes, ghi kết quả riêng từng IP.

Kiểm tra phiên bản OpenSSL và các tùy chọn mà binary thực sự hỗ trợ:

~~~bash
openssl version -a
openssl s_client -help
~~~

Các hệ Linux/macOS thường có OpenSSL hoặc biến thể khác nhau; Windows có thể cài OpenSSL riêng. Một số tùy chọn và cách trình bày output thay đổi theo phiên bản. Trước khi đối chiếu hai máy, hãy ghi cả `openssl version`, hệ điều hành, trust store và chính sách proxy. Không suy ra TLS server thay đổi chỉ vì hai máy dùng thư viện OpenSSL hoặc CA bundle khác nhau.

Giả sử endpoint được phép kiểm tra là `app.example.com:443`:

~~~bash
# Phép thử TLS căn bản; thoát stdin để tránh phiên tương tác chờ nhập.
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error \
  -brief </dev/null
~~~

**Ý nghĩa chính xác của các tham số:**

- `-connect app.example.com:443`: nơi công cụ thiết lập kết nối TCP. DNS của hệ máy đang chạy có thể ảnh hưởng IP được chọn.
- `-servername app.example.com`: đặt **SNI (Server Name Indication)** trong ClientHello để server/load balancer chọn đúng virtual host/chứng chỉ; nên chỉ rõ thay vì dựa vào hành vi mặc định theo phiên bản.
- `-verify_hostname app.example.com`: yêu cầu xác minh chứng chỉ server khớp **hostname mong đợi** (thông thường qua Subject Alternative Name, SAN).
- `-verify_return_error`: làm phép thử thất bại khi OpenSSL phát hiện lỗi xác minh certificate chain/hostname thay vì chỉ in lỗi rồi tiếp tục; rất quan trọng khi dùng `s_client` làm kiểm tra tự động.
- `-brief`: hiển thị tóm tắt handshake, phiên bản, cipher và trạng thái xác minh; nếu cần phân tích chain/alert sâu hơn thì bỏ `-brief` hoặc thêm các tùy chọn theo mục dưới.
- `</dev/null`: cung cấp EOF cho stdin trên shell kiểu Bash, tránh chờ người dùng nhập dữ liệu; đây không phải tùy chọn của OpenSSL.

**Lưu ý tương thích:** trên Windows PowerShell 5.1, cú pháp xuống dòng bằng dấu `\` và `</dev/null` không tương đương Bash. Có thể viết lệnh trên **một dòng** không kèm chuyển hướng, và nhấn Ctrl+C sau khi đọc đủ output; hoặc chạy trong Bash/WSL/Git Bash theo môi trường. Đừng copy nguyên command Linux rồi xem lỗi shell là lỗi TLS.

## 4. Đọc output: phân biệt kết nối, thương lượng và xác thực

### 4.1. Output thành công (minh họa)

Dòng chữ thực tế thay đổi theo phiên bản OpenSSL và cấu hình endpoint:

~~~text
CONNECTION ESTABLISHED
Protocol version: TLSv1.3
Ciphersuite: TLS_AES_256_GCM_SHA384
Peer certificate: CN = app.example.com
Hash used: SHA256
Signature type: RSA-PSS
Verification: OK
~~~

Diễn giải:

1. Đã tạo được kết nối và hoàn tất handshake theo công cụ đang dùng.
2. Hai phía thương lượng **TLS 1.3** và cipher suite được liệt kê; không đồng nghĩa server *chỉ* hỗ trợ TLS 1.3.
3. `Peer certificate` là chứng chỉ server gửi; tên ở `CN` không thay việc kiểm tra SAN/hostname.
4. `Verification: OK` chỉ có giá trị trong **ngữ cảnh tham số xác minh và CA store đã dùng**. Nếu không có `-verify_hostname`, kết quả “verify OK” có thể **chưa xác minh đúng tên miền**. Nếu công cụ chạy sau TLS-intercepting proxy tin cậy với CA nội bộ, kết quả hợp lệ đối với proxy đó, chưa chắc là certificate origin server.

### 4.2. Output chi tiết

~~~bash
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error \
  -showcerts </dev/null
~~~

Tìm các nhóm thông tin:

- `Certificate chain` / các khối `-----BEGIN CERTIFICATE-----`: chuỗi chứng chỉ mà **peer gửi**; không phải lúc nào có root CA trong dữ liệu server gửi. `-showcerts` không tự chứng minh đường xác minh tin cậy hoàn chỉnh.
- `subject` / `issuer`: danh tính và tổ chức cấp của chứng chỉ; không dùng tên issuer nổi tiếng như bằng chứng duy nhất về trust.
- `Protocol`, `Cipher`, `Server Temp Key`: tham số phiên và trao đổi khóa; output thay đổi giữa TLS 1.2 và TLS 1.3.
- `ALPN protocol`: giao thức ứng dụng server chọn nếu hai phía đã thương lượng ALPN.
- `Verify return code: 0 (ok)`: kiểm tra certificate theo chính sách OpenSSL báo hợp lệ; chỉ bao gồm hostname nếu đã yêu cầu đúng bằng `-verify_hostname` (hoặc cấu hình tương đương).
- `SSL-Session` hoặc `New/Reuse`: thông tin phiên, có thể khác khi TLS 1.3 dùng session ticket/resumption; không phải tiêu chí xác minh danh tính.

Không phụ thuộc vào một chuỗi output cố định như “Cipher is ...” trong script vì phiên bản/OpenSSL provider có thể in khác. Phân biệt **exit code của quy trình**, thông tin chứng chỉ và kết quả giao dịch; với kiểm tra tự động nên bật `-verify_return_error` và đọc log stderr khi thất bại.

### 4.3. Lấy metadata chứng chỉ leaf

Ví dụ sau tóm tắt **chứng chỉ đầu tiên** xuất hiện trong kết quả peer gửi. Dùng trên máy Linux/macOS nơi có pipeline shell:

~~~bash
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -showcerts </dev/null 2>/dev/null |
openssl x509 -noout \
  -subject -issuer -dates -ext subjectAltName -fingerprint -sha256
~~~

Đây là phép **quan sát metadata**, không thay thế xác minh TLS đầy đủ ở mục 3: pipeline cố tình ẩn stderr của `s_client` và kiểm tra `x509` riêng có thể thành công dù TLS handshake có lỗi. Muốn kết luận certificate được tin cậy và khớp tên miền, dùng lệnh có `-verify_hostname` và `-verify_return_error`; đồng thời kiểm tra exit status/kết quả từ chính `s_client`.

Các trường quan trọng:

- `notBefore` / `notAfter`: cửa sổ hiệu lực theo thời gian; đồng hồ hệ thống sai cũng có thể gây lỗi xác minh.
- `subjectAltName`: DNS names/IP addresses mà chứng chỉ khai báo; wildcard có quy tắc khớp cụ thể, không phải khớp mọi cấp tên miền.
- `issuer`: ai đã ký chứng chỉ; có thể có nhiều intermediate trước root.
- `SHA256 Fingerprint`: nhận dạng chứng chỉ trong việc so sánh các node; không chứng minh CA/hostname hợp lệ.

Không dán toàn bộ chuỗi chứng chỉ, private key hoặc log chứa định danh nội bộ lên diễn đàn khi chưa kiểm tra chính sách chia sẻ.

## 5. SNI, hostname và IP đích là ba biến khác nhau

Một lỗi rất hay gặp khi chẩn đoán HTTPS là kết nối tới IP nhưng bỏ tên SNI, rồi nhận default certificate của server và kết luận sai rằng mọi client đều gặp lỗi.

### 5.1. Kết nối tới IP cụ thể nhưng vẫn xác minh hostname

Giả sử hostname có hai IP và nghi node `192.0.2.40` lỗi:

~~~bash
openssl s_client \
  -connect 192.0.2.40:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error \
  -brief </dev/null
~~~

`192.0.2.0/24` là dải IP dành cho tài liệu, cần thay bằng IP đích thực tế được phép kiểm thử. Lệnh này tách ba ý:

| Thành phần | Giá trị | Tác dụng |
| --- | --- | --- |
| IP kết nối | `192.0.2.40` | Chọn đúng node/đường TCP thay vì để DNS tự chọn. |
| SNI | `app.example.com` | Cho server biết virtual host cần phục vụ. |
| Hostname xác minh | `app.example.com` | Kiểm tra danh tính DNS của certificate server gửi. |

Nếu lệnh tới IP A thành công nhưng tới IP B lỗi trong cùng điều kiện, hãy so **certificate fingerprint, chain, TLS version, cipher, SNI behavior, log node**. Bằng chứng này định hướng kiểm tra cấu hình theo node; chưa tự chỉ ra phần mềm, firewall hay trust store là nguyên nhân.

### 5.2. Khi hostname và IP có chủ ý khác nhau

Một ứng dụng gọi `api.example.com` nhưng dùng IP nội bộ `10.20.30.40` thông qua split-horizon DNS. Trên server, chứng chỉ thường chứa `api.example.com` (không nhất thiết chứa IP). Do đó hãy dùng:

~~~bash
openssl s_client \
  -connect 10.20.30.40:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error </dev/null
~~~

Đừng đổi `-verify_hostname` thành IP chỉ vì `-connect` dùng IP, trừ khi mục đích thật là xác thực một **định danh IP** có trong chứng chỉ và dùng tùy chọn xác minh IP tương ứng theo phiên bản. Trong HTTPS thông thường, định danh dự kiến là hostname từ URL.

### 5.3. Các bẫy thường gặp

- `-servername` **không tự kiểm tra** certificate khớp tên; đây là extension để server chọn cấu hình.
- `-verify_hostname` **không quyết định** IP kết nối; nó chỉ xác minh tên dự kiến của peer.
- Nếu có TLS termination proxy, `s_client` kiểm tra chứng chỉ của điểm kết thúc TLS mà nó thực sự nói chuyện cùng.
- Một chứng chỉ có CN “đẹp” vẫn có thể sai SAN, hết hạn hoặc không tin cậy.
- Nhiều IP từ DNS có thể do geo-DNS, anycast hoặc cân bằng tải; test từ các nguồn khác nhau, ghi chính xác IP và thời gian. Đừng mặc định thứ tự bản ghi A/AAAA là thứ tự kết nối của ứng dụng.

## 6. Kiểm tra khả năng tương thích TLS version, cipher và ALPN

### 6.1. Chủ động thử TLS 1.2 và TLS 1.3

Dùng cùng host/IP, tên SNI và tiêu chí xác minh:

~~~bash
# Ép phép thử chỉ sử dụng TLS 1.2.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -tls1_2 -brief </dev/null

# Ép phép thử chỉ sử dụng TLS 1.3.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -tls1_3 -brief </dev/null
~~~

Giả sử TLS 1.3 thành công còn TLS 1.2 thất bại:

- Có thể server chỉ cho phép TLS 1.3; nếu ứng dụng yêu cầu tối thiểu TLS 1.2 thì cần so với chính sách được công bố.
- Có thể TLS 1.2 có lỗi cipher, signature algorithm, chứng chỉ, chính sách load balancer hoặc middlebox. Đọc alert và log trước khi quy kết “server không hỗ trợ TLS 1.2”.
- Nếu thử nghiệm từ client cũ thất bại còn client mới thành công, kiểm tra phiên bản thư viện, chính sách cryptography và cipher suites được hỗ trợ.

Không kích hoạt TLS 1.0/1.1 hay cipher yếu trên production chỉ để “giải quyết” lỗi client cũ. Cần cân nhắc nâng cấp client hoặc phương án tương thích đã qua đánh giá bảo mật.

### 6.2. Cipher suites theo thế hệ TLS

Một số bản OpenSSL cho phép hạn chế bộ mã thử nghiệm:

~~~bash
# Ví dụ TLS 1.2: -cipher kiểm soát danh sách cipher TLS 1.2 trở về trước.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -tls1_2 \
  -cipher 'ECDHE-RSA-AES128-GCM-SHA256' \
  -verify_hostname app.example.com -verify_return_error \
  -brief </dev/null

# Ví dụ TLS 1.3: -ciphersuites kiểm soát cipher suites TLS 1.3.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -tls1_3 \
  -ciphersuites 'TLS_AES_128_GCM_SHA256' \
  -verify_hostname app.example.com -verify_return_error \
  -brief </dev/null
~~~

Hai ví dụ chỉ là **phép thử tương thích có giới hạn**, không phải cấu hình cipher khuyến nghị chung. TLS 1.3 tách việc chọn cipher suite khỏi một phần cơ chế key exchange/signature; `-cipher` không phải cách lọc cipher suites TLS 1.3. Trong TLS 1.2, ví dụ có `ECDHE-RSA` phụ thuộc khả năng và certificate của server; không hỗ trợ không tự chứng minh thiếu bảo mật. Hãy ghi lỗi nguyên văn và so với yêu cầu thực của client/app.

### 6.3. ALPN: TLS thành công nhưng HTTP vẫn có thể không tương thích

ALPN (*Application-Layer Protocol Negotiation*) cho phép hai phía chọn giao thức ứng dụng chạy bên trên TLS, thường là `h2` hoặc `http/1.1`:

~~~bash
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com -verify_return_error \
  -alpn h2,http/1.1 </dev/null
~~~

Khi output có `ALPN protocol: h2`, server đã chọn HTTP/2 cho phiên thử. Nếu chỉ có `No ALPN negotiated` hoặc không hiển thị ALPN, cần xem server có hỗ trợ/đã bật ALPN và client đã gửi danh sách đúng chưa. TLS handshake có thể hoàn tất dù không thương lượng ALPN; **ứng dụng** có thể áp chính sách riêng về giao thức HTTP được phép.

Đừng gõ thủ công dòng `GET / HTTP/1.1` vào phiên đã chọn `h2`: HTTP/2 dùng framing nhị phân. Để kiểm tra HTTP/2/HTTP/1.1 hoàn chỉnh, dùng `curl --http2`/`--http1.1` nếu bản curl hỗ trợ, và theo dõi mã HTTP.

## 7. Chứng chỉ, chain, CA và thời gian hệ thống

### 7.1. “Server gửi chứng chỉ” khác “client tin chứng chỉ”

Một server có thể gửi certificate leaf hợp lệ về mặt cú pháp nhưng bị client từ chối vì:

- Không có trust anchor (root CA) phù hợp trong trust store đang sử dụng.
- Thiếu intermediate chain hoặc gửi sai thứ tự/chuỗi, khiến client không xây được đường xác minh hợp lệ.
- Chứng chỉ hết hạn, chưa đến thời điểm có hiệu lực hoặc đồng hồ client lệch.
- SAN không khớp hostname dự kiến; tên SNI chọn sai certificate.
- Thuật toán/kích thước khóa hoặc mục đích sử dụng chứng chỉ không phù hợp chính sách; cơ chế revocation có thể phụ thuộc ứng dụng.

Một kết quả ví dụ:

~~~text
verify error:num=20:unable to get local issuer certificate
...
Verify return code: 20 (unable to get local issuer certificate)
~~~

Đây là **lỗi xây dựng đường chứng thực** theo trust store và chain được OpenSSL nhìn thấy; có thể do server gửi thiếu intermediate hoặc client thiếu CA gốc/cấu hình trust. Không được kết luận chắc chắn server cấu hình sai chỉ từ thông báo này.

### 7.2. Thử với CA nội bộ được cấp phát hợp lệ

Nếu hệ thống dùng CA riêng, tham số `-CAfile` chỉ rõ bundle CA tin cậy dành cho phép thử:

~~~bash
openssl s_client \
  -connect internal.example.com:443 \
  -servername internal.example.com \
  -verify_hostname internal.example.com \
  -verify_return_error \
  -CAfile /path/to/approved-ca-bundle.pem \
  -brief </dev/null
~~~

Chỉ dùng CA bundle do tổ chức quản lý/xác minh. Việc chỉ định `-CAfile` có thể làm trust chain khác so với hệ thống hoặc trình duyệt; phải ghi điều kiện kiểm tra trong báo cáo. Đừng thêm certificate của server vào root trust một cách tùy tiện chỉ để hết lỗi, vì thao tác ấy có thể che việc thiếu chain hoặc sai mô hình tin cậy.

Đối với tập lệnh kiểm tra, hãy tránh phân tích output kiểu `grep 'Verify return code: 0'` làm điều kiện duy nhất: mọi trường hợp lỗi không nhất thiết tạo cùng format. Xác minh chính xác handshake, tham số hostname, chain và kết thúc lệnh; đặc biệt không quên `-verify_return_error`.

### 7.3. OCSP stapling không đồng nghĩa kiểm tra thu hồi toàn diện

~~~bash
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com -verify_return_error \
  -status </dev/null
~~~

`-status` yêu cầu server cung cấp **OCSP stapled response** nếu cấu hình và giao thức hỗ trợ. Không có response không tự chứng minh certificate bị thu hồi, còn có response cũng không thay toàn bộ chính sách kiểm tra thu hồi của ứng dụng. Cần phân biệt “server không stapling” với “client không kiểm tra revocation theo cách mong muốn”.

## 8. mTLS: server cũng kiểm tra chứng chỉ client

Trong **mutual TLS (mTLS)**, server thường yêu cầu client xuất trình certificate và chứng minh quyền sở hữu private key. Khi client không có cert phù hợp, server có thể từ chối handshake hoặc yêu cầu bị ứng dụng/proxy từ chối, tùy triển khai và TLS version.

Ví dụ khi bạn có certificate và private key thử nghiệm được cấp phép:

~~~bash
openssl s_client \
  -connect api.internal.example.com:443 \
  -servername api.internal.example.com \
  -verify_hostname api.internal.example.com \
  -verify_return_error \
  -CAfile /path/to/approved-ca-bundle.pem \
  -cert /secure/path/client-test.crt \
  -key /secure/path/client-test.key \
  -brief </dev/null
~~~

Tách hai chiều xác minh:

| Bên thực hiện | Kiểm tra cái gì? | Bằng chứng |
| --- | --- | --- |
| Client/OpenSSL | Server certificate chain và hostname | `-verify_hostname`, `-verify_return_error`, thông tin verify. |
| Server | Client certificate, CA, mục đích sử dụng và chính sách danh tính | TLS alert, server log, client identity mapping, kết quả truy cập. |

Nếu output có `Acceptable client certificate CA names`, đây là danh sách CA server gợi ý/chấp nhận theo handshake, không nhất thiết là toàn bộ chính sách xác thực cuối cùng. Với TLS 1.3, alert như `certificate required` có thể gợi ý mTLS; phải ghép với **server log** trước khi kết luận. Một TLS handshake thành công không chứng minh client certificate đã được **ủy quyền** truy cập một API cụ thể.

**Bảo vệ khóa:** không in private key ra màn hình/log, không copy key vào ticket, không thay bằng việc bỏ xác minh peer. Khi dùng `-key`, file phải được quản lý theo chính sách quyền truy cập; đừng tạo key mẫu trong thư mục mã nguồn hay đính kèm PCAP chứa bí mật.

## 9. STARTTLS và proxy: không phải cổng nào cũng bắt đầu bằng TLS

### 9.1. STARTTLS

Một số giao thức kết nối bằng plaintext rồi mới nâng cấp thành TLS sau lệnh STARTTLS. Ví dụ SMTP submission cổng 587:

~~~bash
openssl s_client \
  -starttls smtp \
  -connect mail.example.com:587 \
  -servername mail.example.com \
  -verify_hostname mail.example.com \
  -verify_return_error \
  -brief </dev/null
~~~

`-starttls smtp` khiến OpenSSL thực hiện phần trao đổi SMTP ban đầu cần thiết để khởi động TLS. Nếu chỉ dùng `-connect mail.example.com:587` mà gửi ClientHello ngay, có thể thấy lỗi như `wrong version number` hoặc đóng kết nối vì peer đang chờ lệnh SMTP. Tình huống tương tự có thể gặp ở IMAP/LDAP/POP3 với chế độ STARTTLS phù hợp, nhưng cú pháp và hỗ trợ tùy phiên bản/ứng dụng.

Một banner SMTP nhận được không có nghĩa nâng cấp TLS thành công; cần tách **SMTP greeting/EHLO, chấp thuận STARTTLS, handshake TLS, xác minh certificate**. Không nhập mật khẩu thật qua kết nối khi chưa chứng minh TLS và chính sách xác minh phù hợp.

### 9.2. Proxy CONNECT, TLS interception và điểm cuối thật

Trong mạng doanh nghiệp, client có thể kết nối tới HTTP proxy, thực hiện CONNECT, rồi tạo TLS qua tunnel; hoặc proxy chấm dứt TLS và cấp certificate thay thế. Nếu OpenSSL hỗ trợ tùy chọn `-proxy`:

~~~bash
openssl s_client \
  -proxy proxy.internal.example.com:3128 \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -brief </dev/null
~~~

Để kết luận chính xác, hãy ghi:

- Phép thử **đi trực tiếp** hay **qua proxy**; một đường thành công không chứng minh đường kia tốt.
- Proxy có yêu cầu authentication hay không; một lỗi `407 Proxy Authentication Required` là lỗi trong đàm phán với proxy, không phải TLS alert từ origin server.
- Certificate được trình bày có phải của origin hay do TLS inspection phát hành. Máy dùng CA doanh nghiệp có thể xác minh được certificate proxy trong khi thiết bị khác không tin CA đó.
- Log CONNECT, proxy policy, upstream route và timeout, nếu có quyền truy cập.

Không tự thêm CA của proxy ngoài quy trình tổ chức. Nếu ứng dụng dùng PAC file hoặc biến môi trường proxy, lệnh `s_client` không mặc nhiên đi qua cùng đường đó; phải tái hiện đúng cách kết nối thực tế.

## 10. Tăng chi tiết handshake khi lỗi chưa rõ

Trong một số trường hợp, output tóm tắt không đủ. Có thể bật state transition hoặc thông tin bản tin TLS:

~~~bash
# Trạng thái ở phía thư viện TLS.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -state </dev/null

# Thông tin các bản tin handshake; output nhiều, chỉ dùng có mục tiêu.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -msg </dev/null
~~~

`-state` giúp nhận ra handshake dừng quanh ClientHello, xử lý certificate, Finished... `-msg` hiển thị bản tin TLS ở mức tương đối thấp, có thể nhiều và khó đọc. Tên trạng thái và mức chi tiết tùy OpenSSL version; không nên dựa vào một dòng in ra để gán chính xác trách nhiệm cho server.

Thường gặp các tình huống:

- **Chỉ thấy ClientHello gửi, không có phản hồi TLS**: có thể dữ liệu bị chặn trên đường đi/về, listener không phải TLS, proxy/IDS đóng kết nối, server treo hoặc capture/log chưa đúng. Kiểm tra TCP packet sequence tại hai đầu và server logs.
- **Nhận TLS alert sau ClientHello**: server hoặc middlebox đã gửi thông tin từ chối TLS; đọc alert và policy, đừng gọi chung là “mất mạng”.
- **Nhận certificate rồi xác minh thất bại**: tập trung SAN, chain, trust store, hạn và clock trước khi sửa route/firewall.
- **TLS bắt tay hoàn tất nhưng HTTP vẫn lỗi**: chuyển sang HTTP endpoint, request headers, authentication, upstream dependencies, application log.

Packet capture bằng `tcpdump` có ích khi cần phân biệt chiều đi/chiều về; lưu ý TLS 1.3 mã hóa phần lớn handshake sau ServerHello nên không mong thấy mọi alert/certificate như plaintext ngoài dây. Không chia sẻ capture, `-msg` output hoặc log chứa dữ liệu định danh, cookies, token khi chưa kiểm tra chính sách nội bộ.

## 11. Kết hợp s_client với DNS, TCP và HTTP để khoanh vùng

Có thể thực hiện chuỗi phép thử từ hẹp tới rộng, luôn ghi timestamp và nguồn.

### Bước 1 — Xác định DNS và IP được thử

~~~bash
dig +time=2 +tries=1 app.example.com A
dig +time=2 +tries=1 app.example.com AAAA
~~~

DNS NXDOMAIN/SERVFAIL/timeout thuộc phạm vi phân giải tên; một kết quả A thành công không chứng minh AAAA hoặc resolver của ứng dụng đang hoạt động. Nếu hệ thống có nhiều IP, lặp `s_client -connect IP:443 -servername HOST -verify_hostname HOST` cho từng IP cần khảo sát.

### Bước 2 — Kiểm tra TCP trước TLS

~~~bash
# Chỉ thử mở cổng TCP, chưa kiểm tra TLS.
nc -vz -w 3 app.example.com 443

# Nếu có quyền và công cụ, xem route host dự kiến.
ip route get 192.0.2.40
~~~

`nc` thành công chỉ xác nhận có thể thiết lập kết nối TCP tới cổng ở thời điểm thử. Nếu TCP timeout, `s_client` cũng không hoàn tất TLS; cần điều tra route/firewall/endpoint trước. `ip route get` là quyết định route cục bộ, không mô tả toàn tuyến.

### Bước 3 — Kiểm tra TLS xác thực đầy đủ

~~~bash
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -brief </dev/null
~~~

Ghi version TLS/cipher, verify result, IP thực tế, thời điểm, exit code và error string. Lặp lại từ ít nhất một nguồn đối chứng nếu lỗi chỉ xảy ra tại một mạng/ISP.

### Bước 4 — Kiểm tra HTTP thật và thời gian các pha

~~~bash
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

Các trường thời gian cURL thường là **mốc tích lũy từ đầu request**; ví dụ ước lượng pha TLS bằng `time_appconnect - time_connect` với HTTPS/TCP và kết nối mới thích hợp. Không cộng các số trên với nhau; không gán toàn bộ TTFB cho mạng. `http=000` chỉ nói chưa thu được phản hồi HTTP hoàn chỉnh: đọc exit code và stderr để biết nguyên nhân.

Nếu nghi một IP cụ thể:

~~~bash
curl --resolve app.example.com:443:192.0.2.40 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  https://app.example.com/health
~~~

`--resolve` giữ hostname trong URL để HTTP Host/SNI phù hợp nhưng ép IP; kết quả còn phụ thuộc proxy và policy mạng. Không dùng `curl -k` như cách “khắc phục” vì nó tắt kiểm tra certificate.

### Bước 5 — Khi cần, kiểm tra HTTP/1.1 thủ công qua phiên TLS

Nếu endpoint thật sự dùng HTTP/1.1 và muốn xác định dữ liệu có đi qua TLS tới server:

~~~bash
printf 'GET /health HTTP/1.1\r\nHost: app.example.com\r\nConnection: close\r\n\r\n' |
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error \
  -alpn http/1.1 -quiet
~~~

Trong phép thử này cần quan sát **cả kết quả xác minh TLS và HTTP response**. `-quiet` ẩn nhiều thông tin handshake, nên không thay thế phép thử chi tiết có `-brief`/`-showcerts`. Đây là request đơn giản, không phù hợp với endpoint yêu cầu authentication, HTTP/2 frame, redirect phức tạp hoặc application headers đặc thù. Để kiểm tra nghiệp vụ, ưu tiên `curl` hoặc client của ứng dụng.

## 12. Bảng lỗi thường gặp và cách đối chiếu

Thông điệp cụ thể phụ thuộc OpenSSL version, OS, stack TCP, server và nơi phát sinh alert; bảng sau chỉ hướng tới các **giả thuyết kiểm chứng được**.

| Triệu chứng trong phép thử | Có thể liên quan | Bằng chứng/khoanh vùng tiếp |
| --- | --- | --- |
| `connect: Connection refused` / lỗi connect tương tự | TCP port không lắng nghe, RST từ endpoint hoặc thiết bị trung gian. | `nc`, firewall/host logs, listener trên đúng IP/port. |
| `Connection timed out` trước TLS | Mất SYN/SYN-ACK, route/ACL, service không phản hồi; có thể là đường về. | Capture TCP hai phía, route và firewall state. |
| `wrong version number` | Đang nói TLS trực tiếp với dịch vụ plaintext/STARTTLS, proxy hoặc endpoint/gateway cấu hình sai. | Xác nhận port, protocol, STARTTLS/CONNECT, capture byte đầu phiên. |
| `tlsv1 alert protocol version` hoặc alert tương tự | Peer không chấp nhận phiên bản đề xuất/chính sách protocol; đôi khi middlebox gửi alert. | So `-tls1_2` / `-tls1_3` với policy, server TLS logs. |
| `no shared cipher` / `handshake failure` | Cipher/signature/group không giao nhau, mTLS, SNI sai hoặc chính sách khác. | Thử phiên bản/cipher có kiểm soát, SNI, log server và mTLS. |
| `unable to get local issuer certificate` | Chain/trust store không xây được đường xác minh. | `-showcerts`, CA bundle, intermediate, so với client thực. |
| `certificate has expired` / `not yet valid` | Thời hạn certificate hoặc clock sai. | `notBefore/notAfter`, NTP/clock, certificate theo từng node. |
| `hostname mismatch` / verify hostname thất bại | SAN sai, SNI sai, đang tới default virtual host hoặc TLS interception. | So hostname từ URL, `-servername`, `-verify_hostname`, SAN và IP đích. |
| `alert certificate required` / `bad certificate` | Có thể server yêu cầu client certificate hoặc từ chối credential. | Dùng cert test hợp lệ, log mTLS/server, CA client, EKU, thời hạn. |
| `no peer certificate available` | Handshake chưa tới bước peer trình bày certificate; không mặc định server không có cert. | Xem alert, tcpdump và server logs để biết dừng ở đâu. |
| `unexpected eof while reading` / reset | Peer/middlebox đóng kết nối mà chưa hoàn tất diễn biến dự kiến. | Capture RST/FIN, SNI, TLS version, idle timeout, server log. |
| TLS verify OK nhưng HTTP 502/503/504 | Lỗi có thể ở proxy, upstream TCP/TLS, backend hoặc timeout. | `curl`, gateway upstream logs, request ID, trace backend. |

Ví dụ điển hình: nếu server chỉ hỗ trợ TLS 1.3 còn client gửi TLS 1.2, phía client có thể nhận alert version/handshake failure. Nếu client gửi sai SNI, server có thể trả certificate của host mặc định và fail ở bước hostname verification. Hai triệu chứng “HTTPS không mở” có hành động điều tra **rất khác nhau**.

## 13. Ba ca thực hành theo bằng chứng

### Ca A — HTTPS lỗi trên một IP của nhóm cân bằng tải

**Triệu chứng:** cùng một ứng dụng, client gọi `app.example.com` thỉnh thoảng báo chứng chỉ không khớp hostname. DNS trả về hai IP hợp lệ. Lưu lượng ứng dụng vẫn có các lần thành công.

**Phép đo:**

1. Ghi DNS response và IP thực sự client dùng tại từng lần lỗi.
2. Thử `s_client -connect <IP_A>:443 -servername app.example.com -verify_hostname app.example.com -verify_return_error` rồi lặp với IP B.
3. Bỏ `-brief`, dùng `-showcerts` và metadata để so SAN/fingerprint theo IP. Kiểm tra server/load balancer logs theo node.

**Bằng chứng giả định:** IP A trả certificate có SAN `app.example.com`, verify OK; IP B trả SAN `legacy.example.com` và verify hostname thất bại. Cả hai đều hoàn tất TCP.

**Kết luận có giới hạn:** lỗi **gián đoạn theo IP đích**, do cấu hình certificate/SNI ở nhánh B trong phạm vi thử; không phải lỗi DNS không phân giải hoặc TCP không tới server. Cần sửa đúng certificate/virtual host ở B theo quy trình.

**Xác minh:** kiểm tra tất cả IP trong DNS từ các mạng bị ảnh hưởng bằng cả `s_client` và `curl`; cert identity đúng và HTTP nghiệp vụ hoạt động.

### Ca B — Máy A thành công, máy B fail “unable to get local issuer”

**Triệu chứng:** hai máy trong cùng mạng thử cùng hostname/IP/SNI, cùng phiên bản TLS và cipher; máy A verify OK, máy B báo không xác minh được issuer.

**Phép đo:**

1. So `openssl version -a`, CA trust store và đồng hồ hai máy.
2. Dùng `-showcerts` ghi chain server gửi tới cả hai máy; so fingerprint leaf và intermediates.
3. Dùng CA bundle đã phê duyệt của tổ chức cho thử nghiệm `-CAfile` trên máy B, không bật chế độ bỏ xác minh.
4. Đối chiếu trình duyệt/app trên B có dùng trust store khác không.

**Bằng chứng giả định:** server gửi cùng chain, nhưng B thiếu root CA nội bộ đã được duyệt; với CA bundle chính thức, `-verify_return_error -verify_hostname` thành công.

**Kết luận:** sự khác nhau ở trust store của client B; chưa có bằng chứng cần thay server cert hay route. Khắc phục bằng phân phối CA chính thức theo cơ chế quản trị thiết bị, không lấy certificate bất kỳ rồi “trust” thủ công.

**Xác minh:** sau cập nhật trust theo chính sách, cả `s_client` và app trên B đều xác minh thành công; loại bỏ các CA thử nghiệm không cần thiết.

### Ca C — TLS thành công nhưng API vẫn báo lỗi

**Triệu chứng:** `s_client` verify OK, TLS 1.3, ALPN h2 trên gateway; người dùng gọi `/orders` nhận HTTP 504 sau khoảng 10 giây.

**Phép đo:**

1. `curl` trên endpoint thật, ghi `time_connect`, `time_appconnect`, `time_starttransfer`, HTTP status và request ID.
2. Lấy gateway log theo request ID: upstream address, upstream connect/tls times, timeout.
3. Kiểm tra nếu gateway mở một kết nối **riêng** tới backend thì điều tra TCP/TLS của kết nối ấy, không suy từ client→gateway.
4. Đối chiếu backend logs, pool connections, DB latency và trạng thái tải.

**Bằng chứng giả định:** client→gateway TLS ổn định; gateway không nhận được upstream HTTP response đúng hạn vì backend queue tăng cao. Không có TCP loss bất thường ở kết nối đầu.

**Kết luận:** TLS giữa client và gateway **không phải điểm thất bại được quan sát**; cần xử lý nút thắt upstream có bằng chứng. Một TLS handshake thành công không phải giấy chứng nhận “mạng và ứng dụng đều khỏe”.

**Xác minh:** sau điều chỉnh ở đúng tầng, chạy lại giao dịch, đối chiếu latency/HTTP 2xx và log backend dưới tải tương đương.

## 14. Quy trình chuẩn khi trực sự cố

Có thể dùng trình tự ngắn sau mỗi khi nhận một lỗi HTTPS/TLS:

1. **Ghi bối cảnh:** ai lỗi, từ mạng nào, tới hostname/port nào, bắt đầu lúc nào, IPv4/IPv6, proxy/VPN, tỉ lệ lỗi, thay đổi gần nhất và ảnh hưởng nghiệp vụ.
2. **Xác nhận DNS/IP và TCP:** resolve A/AAAA, ghi IP thực sự, kiểm tra cổng, route và tình trạng TCP. Nếu TCP không tới, dừng suy luận về chứng chỉ.
3. **Chạy baseline xác thực:** `s_client -connect ... -servername ... -verify_hostname ... -verify_return_error -brief`; ghi nguyên văn lỗi và exit code.
4. **Rẽ theo kết quả:** lỗi certificate → SAN/chain/CA/hạn/clock; alert/protocol → TLS version/cipher/SNI/mTLS; không có phản hồi → capture hai chiều; handshake OK nhưng app lỗi → HTTP/proxy/backend.
5. **Tạo đối chứng:** cùng host nhưng IP A/B; cùng IP nhưng nguồn mạng khác; TLS 1.2 so TLS 1.3; direct so proxy; có/không client cert test; chỉ thay **một yếu tố mỗi phép thử**.
6. **Khoanh vùng bằng log/packet:** đối chiếu timestamps, 5-tuple qua NAT, source/destination, TLS alert, server và gateway logs. Nếu bắt gói, lọc giao thức/host/time để giảm dữ liệu nhạy cảm.
7. **Khắc phục và đo lại:** thực hiện thay đổi có kiểm soát, so kết quả trước/sau trong điều kiện tương tự; xác nhận không chỉ TLS mà còn HTTP và thao tác thực tế, đủ thời gian để bắt lỗi gián đoạn.

Khi lỗi ngẫu nhiên hoặc chỉ xảy ra dưới tải, một lần chạy `s_client` thành công không đủ. Cần đo nhiều lần, ghi hostname/IP, phân nhóm kết quả theo server node, nguồn mạng và mức tải; tránh gửi hàng nghìn handshake đồng thời vào production chỉ để tái hiện.

## 15. Mẫu biên bản phép thử

~~~text
SỰ CỐ / TRIỆU CHỨNG:
Thời gian đo, timezone và cửa sổ quan sát:
Nguồn kiểm tra (host, subnet, VPN/proxy/ISP):
OpenSSL version và platform:
Hostname ứng dụng mong đợi:
IP thực tế / port và phiên bản IP:
Giao thức (TLS trực tiếp hay STARTTLS) / proxy path:

LỆNH S_CLIENT NGUYÊN VĂN:
- -connect:
- -servername:
- -verify_hostname:
- -verify_return_error: có/không
- CAfile/trust store:
- TLS version/cipher/ALPN nếu ép hoặc thương lượng:
- Client certificate có dùng không (KHÔNG ghi private key):

KẾT QUẢ:
- TCP connect:
- Có ServerHello/TLS alert:
- Phiên bản TLS/cipher được chọn:
- Certificate leaf SAN/issuer/notAfter/fingerprint:
- Chain/server gửi intermediate nào:
- Verification result, exit code và lỗi nguyên văn:
- ALPN và yêu cầu chứng chỉ client (nếu có):
- HTTP response (kiểm bằng công cụ HTTP riêng):

ĐỐI CHỨNG:
- IP A vs IP B:
- Mạng A vs mạng B:
- TLS 1.2 vs 1.3 / proxy vs direct / mTLS:
- Log gateway/server và trace/request ID:

KẾT LUẬN CÓ BẰNG CHỨNG:
Giả thuyết đã xác minh:
Điểm chưa chắc chắn:
Hành động sửa và khả năng hoàn nguyên:
Kết quả xác minh sau sửa (TLS + HTTP + nhóm người dùng):
~~~

**Ví dụ câu kết luận tốt:** “Từ client C lúc 09:20 UTC, TCP tới IP B:443 thành công nhưng `s_client` với SNI và hostname `app.example.com` báo sai SAN; IP A verify OK với cùng CA store. Nhánh B đang phục vụ certificate của host cũ; cần sửa cấu hình TLS ở nhánh B và kiểm tra lại cả hai IP.” Câu này nêu điều kiện, dữ liệu và điểm cần sửa; tránh mô tả chung “SSL lỗi”.

## 16. Bài tập và đáp án định hướng

**Bài 1.** `s_client -connect 192.0.2.40:443 -brief` báo certificate của `default.example.com`, còn người dùng truy cập `app.example.com`. Bạn cần thêm tham số nào trước khi kết luận server sai?

*Đáp án:* Thêm `-servername app.example.com` để server chọn virtual host và `-verify_hostname app.example.com -verify_return_error` để xác minh danh tính/trust; đo lại cùng IP. Không lấy certificate default (khi không gửi SNI) làm bằng chứng thay cho kết nối thật của ứng dụng.

**Bài 2.** Một kỹ sư nói “`Verify return code: 0 (ok)` nghĩa là HTTPS chắc chắn đúng tên miền”. Nhận xét?

*Đáp án:* Chưa đủ. `s_client` có thể báo chain verify OK dù chưa kiểm tra hostname nếu không yêu cầu. Cần bật `-verify_hostname HOST`, `-verify_return_error` và dùng đúng CA trust; HTTP/ứng dụng vẫn cần kiểm tra riêng.

**Bài 3.** Sau khi bật `-tls1_3`, handshake thành công; `-tls1_2` báo alert protocol version. Nên làm gì?

*Đáp án:* Ghi nhận server chấp nhận TLS 1.3 trong phép thử và không thương lượng TLS 1.2 với bộ tham số hiện tại. So chính sách TLS và server logs để xem version bị tắt hay có yếu tố cipher/signature; kiểm tra yêu cầu của client. Không bật TLS yếu vô điều kiện.

**Bài 4.** SMTP submission chạy trên cổng 587; lệnh `openssl s_client -connect mail.example.com:587` in lỗi “wrong version number”. Giả thuyết ưu tiên?

*Đáp án:* Cổng có thể khởi đầu bằng SMTP plaintext và yêu cầu STARTTLS. Thử lại với `-starttls smtp -servername mail.example.com -verify_hostname mail.example.com -verify_return_error`, quan sát quá trình nâng cấp và kiểm tra log mail server.

**Bài 5.** Một API yêu cầu mTLS; client không đưa certificate và nhận TLS alert. `s_client` đã xác minh certificate server OK. Điều này chứng minh request phải được chấp nhận không?

*Đáp án:* Không. Xác minh server và việc server xác thực/ủy quyền client là **hai kiểm tra khác nhau**. Cần test với client cert/key hợp lệ được cấp phép, đối chiếu server log mTLS và policy API. Verify OK của server không đồng nghĩa authn/authz phía client thành công.

**Bài 6.** `s_client` TLS 1.3 verify OK tới gateway nhưng HTTP `/checkout` nhận 504. Ba bước tiếp theo là gì?

*Đáp án:* (1) Dùng `curl` gọi giao dịch/endpoint thật, ghi timings, status, request ID; (2) xem log/trace gateway và kết nối gateway→upstream; (3) đo route/TCP/TLS/latency/backend queue theo tầng nơi quan sát timeout. Không thay certificate ở gateway nếu chưa có bằng chứng liên quan.

## Kết luận

`openssl s_client` là công cụ sắc bén để **nhìn thấy và chủ động thay đổi các tham số của TLS handshake**. Giá trị chẩn đoán cao nhất đến từ việc dùng đúng `-connect`, `-servername`, `-verify_hostname`, `-verify_return_error`, hiểu trust store, đọc alert và đối chiếu với ứng dụng.

Khi báo cáo sự cố, hãy trả lời bằng bằng chứng: **đang kết nối tới IP nào, bằng tên SNI nào, chứng chỉ nào được gửi, client xác minh bằng CA nào, TLS đã hoàn tất hay dừng ở pha nào, và request HTTP có thành công không?** Câu trả lời đầy đủ sẽ đưa việc xử lý lỗi từ phỏng đoán sang khoanh vùng có thể tái hiện và xác minh.

