# Đổi chứng chỉ, gia hạn và kế hoạch kiểm chứng

Chứng chỉ TLS là một phần quan trọng của đường truy cập HTTPS tới ứng dụng web chạy trên Apache Tomcat. Chứng chỉ có ngày hết hạn, có thể phải thay khi đổi tên miền, chuyển nhà cung cấp CA, thay thuật toán khóa hoặc xử lý sự cố lộ private key. Nếu chỉ copy file chứng chỉ mới lên server rồi cho rằng đã xong, hệ thống vẫn có thể trả **chứng chỉ cũ**, thiếu intermediate certificate, không khớp hostname hoặc gián đoạn khi restart.

Thay chứng chỉ an toàn là một **quy trình phát hành có kiểm chứng**: xác định đúng nơi kết thúc TLS, chuẩn bị certificate/key/chain, kiểm tra trước khi cài, kích hoạt trên từng điểm phục vụ, thử kết nối với SNI và hostname thật, theo dõi lỗi, rồi lưu hồ sơ để gia hạn lần sau. Trong Tomcat, việc kích hoạt có thể là cấu hình `SSLHostConfig`/`Certificate` trên HTTPS Connector; trong kiến trúc có reverse proxy hoặc load balancer kết thúc TLS, chứng chỉ công khai lại nằm **ngoài Tomcat**.

## 1. Xác định nơi TLS thực sự kết thúc

Trước khi thay bất kỳ tệp nào, phải vẽ được đường đi HTTPS của người dùng. Có ba kiểu phổ biến:

| Kiến trúc | Nơi dùng chứng chỉ người dùng nhìn thấy | Việc cần cập nhật |
|---|---|---|
| Browser → **Tomcat HTTPS Connector** | Tomcat trên cổng HTTPS, ví dụ 8443 hoặc 443 | Cấu hình chứng chỉ/keystore của Tomcat và cơ chế reload/restart |
| Browser → **load balancer/reverse proxy (TLS offload)** → Tomcat HTTP | Listener TLS của proxy/LB | Chứng chỉ ở proxy/LB; cấu hình HTTP và forwarded headers tới Tomcat vẫn phải an toàn |
| Browser → **load balancer HTTPS** → **Tomcat HTTPS** (TLS re-encryption) | Chứng chỉ public ở LB và chứng chỉ backend ở Tomcat | Quản lý **hai** quan hệ tin cậy, hai bộ certificate và thời hạn riêng |

```mermaid
flowchart TD
    U[Browser dùng https://app.example.test] --> P{TLS kết thúc ở đâu?}
    P -->|Tại Tomcat| T[Tomcat HTTPS Connector: SSLHostConfig]
    P -->|Tại proxy/LB| L[Proxy/LB TLS listener]
    L -->|HTTP nội bộ| H[Tomcat HTTP Connector]
    L -->|HTTPS backend| B[Tomcat HTTPS Connector thứ hai]
    T --> APP[Web application / WAR]
    H --> APP
    B --> APP
```

**Không suy đoán bằng URL `https://...`:** browser thấy HTTPS không chứng minh Tomcat sở hữu private key hay chứng chỉ công khai. Kiểm tra tài liệu kiến trúc triển khai, cấu hình listener và backend thực tế. Nếu chứng chỉ được quản lý tại CDN, ingress controller hoặc cloud load balancer, thay file trong `$CATALINA_BASE/conf` không làm chứng chỉ browser thay đổi.

Với TLS offload, vẫn cần kiểm tra Tomcat hiểu đúng request scheme, `isSecure()`, redirect, cookie `Secure` và HTTPS URL được tạo. Chỉ tin `Forwarded`/`X-Forwarded-*` từ reverse proxy đã được cấu hình tin cậy; không nhận tùy ý header do client gửi trực tiếp.

## 2. Những thành phần phải phân biệt

Một bộ tài liệu TLS thường có:

| Thành phần | Ý nghĩa | Cách xử lý |
|---|---|---|
| **Leaf/server certificate** | Chứng chỉ cấp cho tên miền dịch vụ; chứa public key và thông tin danh tính | Có thể công khai; cần kiểm tra SAN, hạn sử dụng và thuật toán |
| **Private key** | Khóa bí mật tương ứng với public key của leaf certificate | Phải được bảo vệ nghiêm ngặt; không commit Git, không ghi log |
| **Intermediate CA certificates** | Các chứng chỉ trung gian tạo chuỗi tin cậy từ leaf đến trust anchor | Server thường cần gửi chain phù hợp cho client |
| **Root CA** | Trust anchor do client/trust store tin cậy | Thường không cần gửi root trong TLS chain |
| **Trust store** | Danh sách CA mà một phía tin tưởng | Cần kiểm tra khi dùng private CA hoặc mutual TLS |
| **Keystore** | Tập tin chứa private key và chứng chỉ, ví dụ PKCS#12 | Có password/quyền file; cần chọn alias đúng |

### 2.1. SAN quan trọng hơn tên file

Hostname HTTPS phải khớp `Subject Alternative Name` (SAN) của leaf certificate. File tên `app.example.test.pem` không làm chứng chỉ trở nên hợp lệ cho tên miền đó. Ví dụ leaf có:

```text
X509v3 Subject Alternative Name:
    DNS:app.example.test, DNS:api.example.test
```

Chứng chỉ trên phù hợp cho hai DNS name nêu trong SAN theo quy tắc hostname verification. Chứng chỉ wildcard như `*.example.test` thường chỉ khớp một cấp tên bên dưới `example.test`, **không** tự bao phủ `example.test` hay `a.b.example.test`. Nên dựa vào hostname verification của TLS client, không cố sửa lỗi bằng cách vô hiệu kiểm tra certificate.

### 2.2. Certificate chain phải đúng thứ tự và đủ trung gian

Nếu CA cung cấp `leaf.pem` và `intermediates.pem`, hãy lưu chúng có phân biệt rõ. Trong trường hợp dùng file full chain, chuỗi thường bắt đầu bằng leaf, sau đó là intermediate phù hợp; không ghép tùy ý nhiều root hoặc các intermediate không liên quan. Chuỗi đầy đủ không thay thế việc client phải tin cậy root CA.

Một browser có thể thành công nhờ intermediate đã cache trong khi một HTTP client Java hoặc công cụ kiểm thử mới lại báo thiếu chain. Vì vậy, **không dùng một browser đã từng truy cập thành công làm kiểm chứng duy nhất**.

### 2.3. Chứng chỉ khác private key

Certificate là tài liệu public được CA ký. Private key là bí mật phải khớp với public key trong leaf. Nếu cập nhật certificate mà giữ một private key không tương ứng, HTTPS Connector có thể không khởi tạo được hoặc handshake thất bại. Đổi chứng chỉ theo **cùng key** và đổi chứng chỉ theo **key mới** là hai quy trình khác nhau; khi nghi ngờ khóa cũ bị lộ, phải tạo khóa mới và xử lý thu hồi chứng chỉ cũ theo chính sách CA.

## 3. Kiểm kê trước khi gia hạn hoặc thay thế

Trước khi thao tác, lập danh sách toàn bộ endpoint TLS, không chỉ URL chính:

1. Public hostname, port và các alias như `www`, `api`, tên miền khu vực hoặc endpoint cũ.
2. Nơi TLS kết thúc tại từng hop: CDN, LB, reverse proxy, ingress hay Tomcat.
3. Tên SSL virtual host/SNI, certificate alias và kiểu lưu trữ PEM, PKCS#12 hoặc JKS.
4. CA phát hành, serial/fingerprint, SAN và thời điểm `notBefore`/`notAfter`.
5. Cơ chế cấp/gia hạn: ACME, cổng CA nội bộ hoặc quy trình doanh nghiệp.
6. Quyền sở hữu DNS và phương án chứng minh quyền kiểm soát tên miền.
7. Danh sách node/instance và cách cập nhật: rolling, blue-green hoặc thay trên listener tập trung.
8. Cơ chế reload TLS của phiên bản Tomcat/LB đang dùng, yêu cầu restart và drain window.
9. Phạm vi trust của các client: browser, mobile, Java runtime cũ, partner và hệ thống gọi nội bộ.
10. Điều kiện rollback, nơi lưu bộ chứng chỉ cũ và cách thu hồi khi có sự cố khóa bị lộ.

Trong production có thể tồn tại nhiều certificate khác nhau cho cùng hệ thống. Ví dụ browser truy cập `shop.example.test:443`, health check nội bộ dùng `shop-internal.example.test:8443`, còn Tomcat giao tiếp với database qua TLS khác. **Không thay nhầm chứng chỉ server HTTPS bằng trust store client** hoặc ngược lại.

## 4. Thiết kế vòng đời gia hạn

Đừng đợi đến ngày hết hạn mới chạy thủ tục renew. Một quy trình có thể gồm các mốc minh họa:

| Mốc | Hành động | Điều kiện đạt |
|---|---|---|
| Trước hạn khoảng 30 ngày | Cảnh báo, xác nhận ownership và phương thức renew | Có người/nhóm chịu trách nhiệm, biết nơi TLS kết thúc |
| Trước hạn khoảng 14 ngày | Thử renewal, kiểm tra CA/DNS challenge và tạo bundle ứng viên | Chứng chỉ mới hợp lệ, không có lỗi cấp phát |
| Trước hạn khoảng 7 ngày | Kiểm chứng trên staging/canary, lên kế hoạch deploy | SAN/key/chain đúng, các client tiêu biểu kết nối được |
| Trong cửa sổ phát hành | Chuyển từng listener/node sang bộ mới | Không tăng TLS handshake failure, 5xx hoặc timeout |
| Sau phát hành | Kiểm tra từng node và truy cập thực tế, lưu fingerprint mới | Tất cả endpoint đã trình đúng certificate mới |
| Sau đó liên tục | Giám sát expiry, thử định kỳ automation và khôi phục | Có thể lặp lại mà không phụ thuộc thao tác thủ công |

Các mốc chỉ minh họa; cần phù hợp thời hạn certificate, tốc độ xử lý CA, lịch release và SLO. Chứng chỉ hết hạn hôm nay, hoặc nghi ngờ khóa bị xâm phạm, đòi hỏi quy trình ứng cứu nhanh hơn. Automation phải chạy **trước** khi hạn cuối đến và có cảnh báo khi gia hạn không thành công.

### 4.1. Phân biệt renew, reissue và key rotation

- **Renewal:** xin chứng chỉ mới cho cùng bộ tên miền khi chứng chỉ cũ gần hết hạn; CA có thể yêu cầu chứng minh quyền kiểm soát tên miền lại.
- **Reissue:** phát hành lại khi cần đổi SAN, CA, chính sách hoặc thông tin certificate.
- **Key rotation:** tạo private key mới và nhận leaf certificate tương ứng; nên có kế hoạch định kỳ và bắt buộc khi nghi ngờ key cũ bị lộ.

Không giả định mọi CA đều giữ nguyên serial, fingerprint, issuer hoặc chain qua lần renew. Hãy coi certificate mới là **artifact mới**, dù tên file mà ACME client sử dụng vẫn giống trước.

## 5. Chuẩn bị bộ chứng chỉ ứng viên an toàn

Ví dụ CA cấp các file:

```text
tls-candidate/
├── leaf.pem              # Chứng chỉ cho app.example.test
├── intermediates.pem     # CA intermediate hợp lệ
└── private.key           # Private key khớp với leaf, quyền truy cập hạn chế
```

Đây là tên file minh họa. Không đặt bộ chứng chỉ dưới `webapps/`, `WEB-INF` công khai qua ứng dụng sai cấu hình, thư mục chứa artifact được tải xuống hay repository. Hãy lưu trong vùng dành cho vận hành TLS và cấp quyền tối thiểu cho tiến trình thực sự đọc khóa.

### 5.1. Kiểm tra hostname, issuer và thời hạn

```bash
# In thông tin công khai, không in private key.
openssl x509 -in leaf.pem -noout \
  -subject -issuer -serial -dates -ext subjectAltName

# Kiểm tra certificate còn giá trị sau 30 ngày tới hay không.
openssl x509 -in leaf.pem -noout -checkend 2592000
```

`-checkend` trả exit status cho biết chứng chỉ có hết hạn trong khoảng giây được cung cấp hay không. Kết quả này chỉ kiểm tra thời hạn, **không** chứng minh SAN, chain, key hay trạng thái thu hồi đã hợp lệ.

### 5.2. Kiểm tra certificate và private key có cùng public key

Với OpenSSL hỗ trợ `pkey`, có thể so fingerprint của **public key** rút từ hai nguồn:

```bash
openssl x509 -in leaf.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in private.key -pubout -outform DER \
  | openssl dgst -sha256
```

Hai digest phải giống nhau. Phương pháp này dùng được cho các loại key phổ biến như RSA và EC, không dựa vào `openssl rsa -modulus` vốn chỉ phù hợp RSA. Với private key có mã hóa, OpenSSL có thể yêu cầu passphrase tương ứng. **Không dùng tùy chọn in nội dung private key ra log, CI output hoặc ticket.**

### 5.3. Kiểm tra chuỗi CA

Với một trust anchor phù hợp đã được cung cấp và kiểm tra riêng, có thể thử:

```bash
openssl verify \
  -CAfile trusted-root.pem \
  -untrusted intermediates.pem \
  leaf.pem
```

Chỉ dùng đúng CA/trust anchor được chính sách client tin cậy; không lấy root CA từ nguồn ngẫu nhiên rồi kết luận chuỗi hợp lệ. Lệnh này xác minh đường tin cậy theo OpenSSL tại môi trường chạy lệnh; việc client Java/browsers khác tin cùng root hay không còn phụ thuộc trust store riêng của chúng. Kiểm tra hostname với TLS client ở bước triển khai vẫn là bắt buộc.

### 5.4. Kiểm tra thuật toán và khả năng tương thích

Chứng chỉ RSA và ECDSA có đặc điểm hỗ trợ client khác nhau; TLS 1.2/1.3, cipher suites, protocol và JDK/Connector có thể đặt thêm giới hạn. Nếu thay từ RSA sang ECDSA hoặc đổi CA chain, hãy thử với các client thực sự được hỗ trợ, kể cả Java runtime, thiết bị và hệ thống partner. Không bật lại protocol đã lỗi thời chỉ để làm một client cũ kết nối được mà không có đánh giá an ninh.

## 6. Cấu hình HTTPS trực tiếp trên Tomcat bằng PEM

Khi Tomcat là điểm kết thúc TLS, cấu hình điển hình dùng `<Connector>`, `<SSLHostConfig>` và `<Certificate>` trong `server.xml` của instance. Ví dụ khái niệm cho Tomcat hiện đại có thể dùng PEM:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig hostName="_default_"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateFile="/etc/tomcat/tls/current/leaf.pem"
            certificateKeyFile="/etc/tomcat/tls/current/private.key"
            certificateChainFile="/etc/tomcat/tls/current/intermediates.pem"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Ý nghĩa chính:

- `SSLEnabled="true"`: bật TLS cho Connector.
- `SSLHostConfig`: tập cấu hình TLS theo tên host, liên quan SNI; `_default_` là cấu hình mặc định cho các trường hợp phù hợp.
- `certificateFile`: leaf certificate theo định dạng được Connector hỗ trợ.
- `certificateKeyFile`: private key khớp với leaf certificate.
- `certificateChainFile`: intermediate chain theo cách định dạng/phiên bản Tomcat yêu cầu.
- `type="RSA"`: mô tả loại certificate/key trong ví dụ. Khi dùng ECDSA hoặc nhiều certificate trên cùng SSLHostConfig phải cấu hình loại và phiên bản hỗ trợ cho đúng.
- `protocols`: ví dụ chỉ cho TLS 1.2 và 1.3; danh sách thực tế phải phù hợp JDK, connector implementation và chính sách tổ chức.

**Đây là một đoạn cấu hình minh họa**, không phải `server.xml` hoàn chỉnh hay lệnh đảm bảo chạy trên mọi nhánh Tomcat. Các tham số PEM, định dạng chain và hỗ trợ TLS phụ thuộc phiên bản Tomcat, JSSE/OpenSSL implementation và JDK. Cần kiểm tra tài liệu chính thức của nhánh Tomcat đang dùng trước khi áp dụng. Tomcat phục vụ TLS ở cổng 8443 trong ví dụ; người dùng public có thể truy cập cổng 443 qua một thiết bị mạng khác.

### 6.1. Nhiều hostname: SNI và chứng chỉ mặc định

Khi một HTTPS Connector phục vụ nhiều tên miền, TLS SNI cho phép client gửi tên hostname trong handshake để server chọn `SSLHostConfig` tương ứng. Cần có certificate khớp SAN của từng hostname, kiểm tra đường đi request vào đúng Host và xác định hành vi với client không gửi SNI.

Ví dụ về yêu cầu kiểm chứng:

```text
app.example.test    -> certificate SAN có app.example.test
api.example.test    -> certificate SAN có api.example.test
No SNI / unknown SNI -> xử lý theo default SSLHostConfig của Connector
```

Không kiểm tra certificate chỉ bằng IP rồi kết luận cấu hình hostname đúng. Kết nối không gửi SNI có thể thấy certificate mặc định khác với certificate browser nhận khi dùng DNS name. Cần kiểm tra từng hostname bằng SNI thật và hostname verification.

### 6.2. Reload hay restart để certificate mới có hiệu lực?

**Chỉ thay file trên đĩa không chứng minh Tomcat đã dùng certificate mới cho handshake.** Connector có thể giữ key/certificate đã được nạp vào cấu trúc TLS khi khởi động. Một số phiên bản Tomcat hỗ trợ reload SSL host configuration qua chức năng quản trị/JMX thích hợp; trường hợp khác hoặc quy trình của đơn vị có thể cần restart Connector/Tomcat.

Trước khi triển khai, phải xác định cách kích hoạt được hỗ trợ bởi **đúng version và Connector implementation** đang chạy. Không tự gọi một endpoint/JMX operation chưa được xác minh, không giả định auto-reload theo symlink, và không thay toàn bộ node cùng lúc nếu cần duy trì availability. Sau reload/restart, **bắt buộc kiểm tra fingerprint và thời hạn của certificate được server thực sự trình ra**.

## 7. Cấu hình PKCS#12 keystore

Trong môi trường Java, Tomcat cũng có thể đọc private key và certificate chain từ keystore PKCS#12 (`.p12`/`.pfx`). Khi certificate và private key được cấp dưới dạng PEM, có thể tạo một PKCS#12 candidate:

```bash
openssl pkcs12 -export \
  -inkey private.key \
  -in leaf.pem \
  -certfile intermediates.pem \
  -name tomcat \
  -out https-candidate.p12
```

OpenSSL yêu cầu nhập mật khẩu bảo vệ keystore; không đặt mật khẩu trong source code, command history, pipeline log hoặc shell argument nếu không cần thiết. Sau khi tạo, xem nội dung public metadata/alias bằng `keytool`:

```bash
keytool -list -v \
  -keystore https-candidate.p12 \
  -storetype PKCS12
```

Một Connector cấu hình PKCS#12 có dạng minh họa:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig hostName="_default_">
        <Certificate
            certificateKeystoreFile="/etc/tomcat/tls/current/https.p12"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="tomcat"
            certificateKeystorePassword="${tls.keystore.password}"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

`${tls.keystore.password}` ở đây là **placeholder**, không phải cú pháp tự lấy mật khẩu từ một secret manager. Trước khi sử dụng, hệ thống phải cấu hình rõ nguồn property replacement mà phiên bản Tomcat đang hỗ trợ, chẳng hạn Java system property được truyền an toàn vào process. Nếu placeholder không được resolve, keystore có thể không mở được. Không lộ secret qua `server.xml`, access log, command line bị đọc bởi user khác hoặc log của hệ thống triển khai.

PKCS#12 có thể chứa nhiều alias và certificate chain. Nếu cấu hình alias sai, có thể chọn nhầm certificate hoặc Connector không khởi động. Khi migrate từ JKS sang PKCS#12, phải kiểm tra password, entry type, alias, chain, file permission và khả năng đọc trên JDK hiện tại; đừng chỉ đổi đuôi file.

## 8. TLS ở reverse proxy, ingress hoặc load balancer

Nếu browser → proxy HTTPS → Tomcat HTTP, chứng chỉ public nằm trên listener của proxy. Khi đó:

1. Cập nhật certificate tại kho quản lý của proxy/LB/cloud service, không phải trong WAR.
2. Kiểm tra việc binding certificate vào đúng hostname/SNI của listener.
3. Xác định reload/hot swap của proxy có làm gián đoạn connection đang tồn tại hay không.
4. Dùng HTTPS hostname công khai để kiểm chứng certificate được trình cho client.
5. Kiểm tra redirect, cookie `Secure`, host header và proxy-trust configuration tới Tomcat.

Khi có **TLS re-encryption** đến Tomcat, cần quản lý cả backend certificate và chính sách trust từ proxy đến Tomcat. Proxy phải xác thực hostname/certificate của backend theo cấu hình an toàn; không vô hiệu backend verification chỉ để vượt lỗi CA. Với certificate nội bộ do private CA cấp, trust store của proxy cần chứa CA phù hợp; nếu backend là Tomcat gọi dịch vụ TLS khác, JVM trust store của Tomcat process lại là một đối tượng riêng.

| Vị trí kiểm chứng | Câu hỏi |
|---|---|
| Browser → public LB | Người dùng nhìn thấy certificate mới đúng SAN/issuer/chain chưa? |
| LB → Tomcat HTTPS | Backend certificate còn hợp lệ và LB tin CA tương ứng không? |
| Tomcat → service ngoài | HTTP client Java còn tin certificate của upstream không? |

Không lấy kết quả `curl` qua CDN để kết luận Tomcat backend đã đổi certificate. Và ngược lại, backend 8443 đã đúng cũng không chứng minh LB public 443 đã dùng certificate mới.

## 9. Kích hoạt an toàn: prepare, validate, switch, verify

Quy trình phát hành nên tách certificate **ứng viên** khỏi certificate đang được phục vụ:

```text
/etc/tomcat/tls/
├── releases/
│   ├── release-old/
│   │   ├── leaf.pem
│   │   ├── intermediates.pem
│   │   └── private.key
│   └── release-new/
│       ├── leaf.pem
│       ├── intermediates.pem
│       └── private.key
└── current -> releases/release-old
```

Đây là một ví dụ về **bố cục triển khai**, không phải yêu cầu bắt buộc. Đối với PKCS#12, mỗi release có thể chứa `https.p12` thay cho các file PEM. Nếu dùng symlink, cập nhật con trỏ release bằng một thao tác phù hợp với filesystem và nền tảng; không thay từng file key/cert riêng lẻ trên đường dẫn đang phục vụ theo cách tạo ra tổ hợp lệch nhau giữa chừng.

Các bước nên là:

1. **Prepare:** nhận certificate mới, private key, chain, lưu ở release directory chỉ người được phép truy cập.
2. **Validate offline:** kiểm tra SAN, time, public key match, chain và các client/JDK cần hỗ trợ.
3. **Stage:** đưa bộ file lên node thử nghiệm hoặc vào nơi backend sẽ đọc, bảo đảm owner và file permission đúng.
4. **Switch:** đổi tham chiếu tới release mới theo một thao tác có kiểm soát; dùng reload TLS hoặc restart đã được xác minh.
5. **Verify:** kết nối đến **đúng node** với SNI và hostname verification, đối chiếu fingerprint/serial/expiry.
6. **Expand rollout:** đưa thêm node sang release mới nếu các chỉ số vẫn đạt ngưỡng.
7. **Record:** lưu version, fingerprint và kết quả test; bảo vệ key và giữ release trước theo chính sách rollback.

**Không đặt private key trong `/webapps`, không làm file world-readable và không dùng khóa/chứng chỉ từ nguồn không xác minh.** Trên Linux, quyền file có thể tham khảo owner là user/group vận hành Tomcat với quyền đọc tối thiểu; trên Windows, áp dụng ACL tương đương. Cần kiểm tra runtime thực sự đọc được file sau khi khởi động, không chỉ tài khoản admin có quyền.

### 9.1. Rolling update nhiều Tomcat instance

```mermaid
flowchart TD
    A[Inventory TLS nodes + baseline] --> B[Chuẩn bị candidate key/cert/chain]
    B --> C{Offline validation đạt?}
    C -->|Không| X[Không phát hành, sửa candidate]
    C -->|Có| D[Drain hoặc cô lập node canary]
    D --> E[Switch bundle + reload/restart có kiểm soát]
    E --> F[Kiểm chứng SNI, chain, SAN, fingerprint trên node]
    F --> G{TLS + smoke tests đạt?}
    G -->|Không| R[Rollback an toàn hoặc chuyển node ra khỏi pool]
    G -->|Có| H[Đưa node vào pool và quan sát]
    H --> I[Tiếp tục node tiếp theo]
    I --> J[Kiểm chứng toàn bộ listener và endpoint]
```

Trước khi drain, xác nhận capacity còn đủ cho các node khác. Tránh restart tất cả node đồng thời khiến LB không còn backend healthy. TLS handshake mới có thể gặp lỗi dù những HTTPS connection đã mở trước đó vẫn chạy; vì vậy phải tạo **kết nối mới** khi kiểm chứng chứ không chỉ tải lại một trang dùng kết nối cũ.

## 10. Kiểm chứng certificate từ góc nhìn client

### 10.1. OpenSSL s_client với SNI và kiểm tra hostname

Ví dụ endpoint mà Tomcat trực tiếp sở hữu TLS:

```bash
openssl s_client \
  -connect app.example.test:8443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -showcerts < /dev/null
```

Các tùy chọn quan trọng:

- `-connect`: đích mạng thực sự kết nối.
- `-servername`: gửi SNI để server chọn certificate của hostname cần kiểm tra.
- `-verify_hostname`: kiểm tra certificate có hợp lệ cho hostname này theo OpenSSL hiện có.
- `-verify_return_error`: kết thúc lỗi khi xác minh chain không đạt thay vì chỉ ghi cảnh báo.
- `-showcerts`: hiển thị chain server gửi, giúp phát hiện thiếu intermediate hoặc chọn sai certificate.

Kiểm tra `Verify return code: 0 (ok)` khi môi trường tin cậy CA tương ứng. Kết quả hợp lệ còn phụ thuộc trust store của OpenSSL ở máy thử, thời gian hệ thống và phiên bản công cụ. Với private CA, cần cung cấp CA phù hợp bằng tùy chọn trust tương ứng thay vì dùng chế độ bỏ qua xác minh.

Nếu chỉ mở kết nối TCP tới IP mà không gửi `-servername`, bạn có thể thấy certificate default khác và đưa ra kết luận sai. Kiểm chứng cần đủ cả **đích kết nối, SNI, hostname verification và trust chain**.

### 10.2. Lấy leaf certificate mà server thực sự trả

```bash
echo | openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test 2>/dev/null \
  | openssl x509 -noout -subject -issuer -serial -dates -fingerprint -sha256
```

Đoạn lệnh trên trích thông tin certificate đầu tiên được trình trong handshake để so với candidate đã chuẩn bị. **Nó không thay thế xác minh hostname/chain** ở bước trước; pipeline `openssl x509` chỉ đọc public certificate. Với proxy/CDN, kết quả tại 443 là certificate do listener đó trình, không nhất thiết do Tomcat backend trình.

Khi kiểm tra nhiều node sau LB, kết nối qua hostname chung có thể liên tục rơi vào một backend. Cần một cách định tuyến kiểm thử đến từng node (địa chỉ backend được cho phép, LB test route hoặc canary listener), đồng thời giữ SNI/hostname đúng.

### 10.3. curl kiểm tra HTTPS ứng dụng và node cụ thể

```bash
# Kiểm tra TLS lẫn HTTP status qua hostname public.
curl -Iv https://app.example.test/health/ready

# Ví dụ IP thuộc dải tài liệu, thay bằng địa chỉ backend/route test hợp lệ.
# Giữ URL hostname để curl vẫn dùng SNI và verify hostname tương ứng.
curl --resolve app.example.test:443:203.0.113.10 \
  -Iv https://app.example.test/health/ready
```

`--resolve` ánh xạ tên host sang địa chỉ chỉ định trong lệnh, không đổi hostname của URL. Cơ chế proxy được cấu hình sẵn trong môi trường `curl` có thể ảnh hưởng tuyến kết nối; cần biết request thật đang đến đâu. Nếu client thuộc mạng nội bộ sử dụng private CA, cấu hình trust store hoặc `--cacert` với CA đã được tin cậy, **không dùng `curl -k`/`--insecure` làm tiêu chí đạt production**.

### 10.4. Test HTTP sau TLS

Một certificate đúng vẫn chưa chứng minh ứng dụng hoạt động. Kiểm tra thêm:

- Endpoint readiness trả đúng status và payload mong đợi.
- Redirect HTTP → HTTPS không tạo vòng lặp hoặc chuyển về scheme sai.
- `Secure` cookie, login/session và authorization hoạt động sau chuyển certificate.
- API client Java, mobile và partner thực sự hoàn tất handshake và request.
- HTTP/2/ALPN và HTTP/1.1 fallback hoạt động theo các protocol được hỗ trợ.
- LB health check không đánh dấu backend unhealthy do trust hoặc hostname mismatch.

## 11. Gia hạn tự động bằng ACME và deploy hook

ACME (ví dụ một ACME client như Certbot) tự động hóa việc chứng minh quyền kiểm soát tên miền và xin chứng chỉ mới. Có nhiều challenge như HTTP-01 hoặc DNS-01; chọn challenge phụ thuộc DNS, firewall, kiến trúc LB/CDN và chính sách CA.

Nếu hệ thống sử dụng Certbot đã được cấu hình đúng, có thể kiểm tra luồng gia hạn:

```bash
# Môi trường đã có Certbot và renewal configuration hợp lệ.
sudo certbot renew --dry-run

# Gia hạn thật theo lịch tự động được quản lý bởi hệ thống.
sudo certbot renew
```

Không dùng ví dụ như hướng dẫn cài Certbot cho mọi Tomcat instance. Nơi cấp và nơi kích hoạt certificate có thể khác nhau; một node phụ trách renewal rồi phân phối bundle an toàn tới các listener. Nếu DNS challenge cần token API, quản lý credential bằng secret store và quyền tối thiểu; đừng đặt token DNS vào source hoặc gửi kèm log.

**Gia hạn thành công không đồng nghĩa listener đã dùng certificate mới.** Với Tomcat đọc PEM/PKCS#12, còn phải có deploy hook hoặc pipeline phát hành đáng tin cậy:

```text
ACME/CA renew thành công
  -> nhận leaf + chain + private key (hoặc key đã chọn)
  -> xác minh SAN/expiry/key/chain
  -> tạo bundle candidate và kiểm tra quyền file
  -> switch một node/listener và reload/restart được hỗ trợ
  -> TLS handshake mới với SNI/hostname verification
  -> nếu PASS, rollout tiếp; nếu FAIL, cô lập/rollback có kiểm soát
  -> cập nhật inventory/fingerprint và metric expiry
```

Với Certbot, `deploy-hook` có thể được cấu hình để chỉ thực hiện hành động sau renewal thành công theo hợp đồng công cụ. Hook production nên gọi quy trình triển khai đã kiểm soát, thay vì restart tất cả Tomcat node ngay lập tức, không drain và không xác minh. Cần thử kịch bản renewal thất bại, hook không chạy, hook chạy lại, disk full, permission sai và một node offline.

## 12. Rollback chứng chỉ: điều gì được phép quay lui?

Rollback TLS có ràng buộc đặc biệt: không phải bất kỳ certificate cũ nào cũng còn đáng tin hoặc còn hạn.

| Tình huống | Hướng khôi phục |
|---|---|
| Bundle mới bị sai path/alias, certificate cũ còn hạn và key an toàn | Có thể chuyển lại release cũ theo quy trình, reload/restart và xác minh |
| Bundle mới thiếu intermediate, key vẫn đúng | Sửa chain candidate, kiểm chứng rồi triển khai lại; không cần thay private key nếu không có sự cố key |
| Certificate cũ đã hết hạn | **Không** rollback về certificate hết hạn như phương án vận hành bình thường; cần phát hành và triển khai bộ hợp lệ |
| Private key cũ bị lộ hoặc certificate đã bị thu hồi | **Không** tái sử dụng khóa/chứng chỉ bị nghi xâm phạm; rotate key, reissue và thực hiện quy trình incident response |
| Lỗi chỉ xảy ra ở một Tomcat node | Loại node khỏi LB, kiểm tra path/permissions/keystore, giữ node khác phục vụ |
| Browser thấy chứng chỉ cũ sau khi Tomcat backend đã đổi | Kiểm tra LB/CDN/proxy/SNI/cache TLS và endpoint public, đừng rollback Tomcat khi chưa tìm đúng điểm kết thúc TLS |

Kế hoạch rollback cần ghi trước:

1. Ai có quyền thay certificate, trigger reload và điều chỉnh LB.
2. Bộ chứng chỉ cũ nào còn thời hạn, còn khóa an toàn, nằm tại đâu và được truy cập thế nào.
3. Cách chuyển traffic ra khỏi node lỗi trong lúc sửa.
4. Lệnh hoặc quy trình phục hồi phù hợp **phiên bản Tomcat/LB đang chạy**.
5. Cách kiểm chứng bằng fresh handshake/SNI/fingerprint sau rollback.
6. Khi nào phải dừng rollback và chuyển sang reissue/emergency certificate.

Không xóa ngay candidate đã thất bại nếu cần phục vụ điều tra, nhưng không để private key nằm trong nơi lưu trữ debug không được bảo vệ. Không đưa private key vào ticket hoặc artifact của pipeline để chứng minh rollback.

## 13. Monitoring và cảnh báo hết hạn

Nên theo dõi ít nhất hai nguồn:

- **Certificate inventory:** certificate dự kiến trong kho cấp phát, gồm SAN, CA, serial, fingerprint, `notAfter` và người chịu trách nhiệm.
- **Certificate đang phục vụ:** certificate thực sự được public endpoint và từng backend trình trên TLS handshake mới.

Hai nguồn có thể không giống nhau nếu renewal đã chạy nhưng reload thất bại, LB vẫn dùng binding cũ hoặc một node bị bỏ sót. Vì vậy, metric expiry cần được thu thập **từ endpoint thật**, không chỉ đọc file certificate trên disk.

| Chỉ số / cảnh báo | Lý do quan trọng |
|---|---|
| Days until expiry của endpoint public | Cảnh báo trước khi người dùng thấy lỗi chứng chỉ hết hạn |
| Days until expiry của backend HTTPS | Phát hiện certificate nội bộ bị bỏ sót khi có TLS re-encryption |
| Handshake error rate theo listener/SNI | Phát hiện certificate/chain/algorithm hoặc protocol không tương thích |
| Certificate fingerprint/serial mismatch giữa nodes | Phát hiện rollout không đồng đều |
| ACME renew failure và lần renewal thành công cuối | Phát hiện pipeline ngừng chạy trước khi certificate hết hạn |
| LB backend unhealthy / 502, 503, 504 | Phát hiện lỗi TLS backend và ảnh hưởng dịch vụ |
| HTTP login/redirect error sau deploy | Phát hiện cấu hình proxy, scheme, cookie bị ảnh hưởng |

Ngưỡng cảnh báo có thể thiết kế theo nhiều mức (ví dụ 30 ngày, 14 ngày và 7 ngày), với escalation rõ ràng khi renewal không thành công. Khi kỳ hạn certificate ngắn hơn, điều chỉnh ngưỡng theo chu kỳ thực tế. Tránh chỉ có một cảnh báo tới mailbox không ai theo dõi.

### 13.1. Có nên giám sát certificate trong file?

Có, nhưng chỉ để kiểm tra chuẩn bị release. Ví dụ lệnh:

```bash
openssl x509 -in /etc/tomcat/tls/current/leaf.pem \
  -noout -enddate -fingerprint -sha256
```

Kết quả này mô tả file tại đường dẫn đó, **không chứng minh Connector hiện tại đã nạp nó**. Phải song song kiểm chứng qua hostname+SNI trên port thực tế.

## 14. Các lỗi hay gặp khi thay chứng chỉ

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra đầu tiên |
|---|---|---|
| `certificate has expired` | Leaf hoặc một thành phần chain hết hạn, client/server sai thời gian | Đọc `notAfter` của certificate đang phục vụ, kiểm tra chain và đồng hồ |
| `hostname mismatch` | SAN không có hostname, SNI/hostname sai hoặc chọn default certificate | Dùng `-servername`, `-verify_hostname`, kiểm tra SSLHostConfig và SAN |
| `unable to get local issuer certificate` | Server thiếu intermediate hoặc client thiếu trust anchor | Xem `-showcerts`, đối chiếu chain và trust store của client |
| Tomcat không khởi động HTTPS Connector | Private key/certificate không khớp, file permission sai, keystore password/alias sai | Đọc startup log TLS, so public-key digests, kiểm tra quyền và keystore |
| Tomcat chạy nhưng vẫn trình cert cũ | Chưa reload SSL config, đang kết nối tới node/proxy khác hoặc SNI chọn cấu hình khác | Đối chiếu fingerprint endpoint với bundle, kiểm tra listener/hop |
| Chỉ client Java cũ lỗi | Trust store JDK, TLS protocol/cipher, chain hoặc thuật toán không tương thích | Test bằng đúng JDK/client version và trust store thực tế |
| Chỉ một backend báo 502/SSL handshake failed | LB không tin backend CA, hostname không khớp hoặc backend cert hết hạn | Test TLS LB → đúng backend với trust/hostname tương ứng |
| Certificate PEM hợp lệ nhưng `.p12` lỗi | Alias, password, entry type hoặc chain sai khi export | `keytool -list -v` và kiểm tra config Certificate trong Tomcat |
| Gia hạn ACME thành công nhưng public endpoint hết hạn | Deploy hook/reload thất bại hoặc cert cập nhật sai listener | So serial/fingerprint tại file, LB và từng node |
| Đổi TLS certificate kéo theo login/redirect loop | Proxy scheme/secure headers sai, cookie Secure/Domain/Path thay đổi | Kiểm tra URL redirect, `Set-Cookie`, trusted proxy và Context |
| Test bằng IP báo sai cert, browser dùng hostname lại đúng | Không gửi SNI khi test | Test lại với DNS hostname/SNI và hostname verification |
| Sau rollout chỉ vài client thất bại | Thiếu intermediate, mTLS trust, client pinning hoặc thuật toán mới | Thu thập handshake alert theo client, kiểm tra policy và pinning |

Không chẩn đoán bằng cách lập tức tắt certificate verification hoặc bật các protocol lỗi thời. Làm như vậy che giấu nguyên nhân và có thể tạo lỗ hổng bảo mật. Cần xác định lỗi thuộc certificate/chain/key, trust store, SNI, TLS protocol hay routing trước khi thay đổi.

## 15. Kế hoạch kiểm chứng thực tế sau triển khai

Một kế hoạch tốt cần thử từ **nhiều điểm nhìn**:

### A. Kiểm chứng trước khi kích hoạt

- [ ] SAN bao phủ tất cả hostname dự kiến và certificate có thời hạn hợp lệ.
- [ ] Private key khớp public key của leaf, được lưu với quyền tối thiểu.
- [ ] Intermediate chain đúng và trust anchor phù hợp với các client cần hỗ trợ.
- [ ] Đã kiểm tra phiên bản Tomcat, JDK, Connector và phương thức SSL reload/restart.
- [ ] Certificate alias hoặc cấu hình PEM path đúng, không trộn key/cert của hai release.
- [ ] Có bản cấu hình và certificate trước phát hành còn hợp lệ nếu cần rollback.

### B. Kiểm chứng trên node canary

- [ ] Node đã được drain/cô lập trước thao tác có thể ngắt kết nối.
- [ ] TLS listener khởi động, Connector không có lỗi nạp key/keystore.
- [ ] Handshake mới với SNI và hostname verification thành công.
- [ ] Serial/fingerprint của certificate đang phục vụ khớp candidate.
- [ ] Chuỗi chứng chỉ server gửi đầy đủ, client Java/browser được hỗ trợ kết nối được.
- [ ] Readiness endpoint, login/session và smoke test nghiệp vụ đều đạt.
- [ ] Không tăng handshake failure, error rate, latency hoặc restart count.

### C. Kiểm chứng sau khi chuyển toàn bộ traffic

- [ ] Kiểm tra certificate public tại mọi hostname, port, SNI và endpoint quan trọng.
- [ ] Kiểm tra từng backend HTTPS, không chỉ đi qua một VIP/load balancer duy nhất.
- [ ] Nếu TLS re-encryption, kiểm tra riêng public và backend chain/trust.
- [ ] Không còn node đang trình certificate cũ ngoài thời gian chuyển tiếp được phê duyệt.
- [ ] Đã kiểm chứng cookie `Secure`, redirect HTTPS và HTTP/2 hoặc HTTP/1.1 theo yêu cầu.
- [ ] Monitoring expiry và renewal automation đang nhìn **certificate thực sự được trình**.
- [ ] Ghi lại version, fingerprint, thời điểm, người thực hiện và kết quả release gate.

### D. Kiểm chứng khả năng ứng cứu

- [ ] Có thể tách một node TLS lỗi khỏi pool mà không dừng toàn bộ dịch vụ.
- [ ] Biết khi nào được rollback certificate cũ và khi nào phải reissue/rotate khẩn cấp.
- [ ] Đã thử renewal dry-run và đường báo động khi CA challenge thất bại.
- [ ] Không có private key, password hay cookie nhạy cảm trong log, ticket hoặc artifact không được bảo vệ.
- [ ] Người trực vận hành có hướng dẫn kiểm tra `s_client`, `curl`, keytool và quy trình escalation.

## 16. Tình huống minh họa: thay chứng chỉ cho cụm Tomcat ba node

Giả sử `portal.example.test` chạy sau load balancer, TLS được giải mã trực tiếp tại ba Tomcat backend `app-1`, `app-2`, `app-3`; LB chỉ phân phối kết nối đến các backend HTTPS. Chứng chỉ hiện tại sẽ hết hạn trong vài tuần, bản mới đã được CA cấp với SAN đúng.

1. Tạo release certificate mới trên vùng lưu trữ được bảo vệ; xác minh key/chain/SAN/expiry.
2. Kiểm tra cấu hình SSLHostConfig và cơ chế reload trên phiên bản Tomcat của ba node.
3. Drain `app-1`, đưa bundle mới vào đúng path, kích hoạt SSL config bằng phương thức đã phê duyệt.
4. Kết nối trực tiếp đến `app-1` qua tuyến được phép, gửi SNI `portal.example.test`; kiểm tra hostname, trust chain, serial và fingerprint.
5. Chạy smoke test login, API và readiness, đưa `app-1` lại vào LB, quan sát TLS errors và 5xx.
6. Lặp lại với `app-2` và `app-3`, mỗi lần bảo đảm cluster còn capacity.
7. Từ mạng client, kiểm tra lại `https://portal.example.test/` qua LB và từng endpoint phụ.
8. Xác nhận cả ba node trình đúng certificate mới; lưu kết quả và theo dõi expiry.

Nếu chứng chỉ được terminate ngay ở **LB** thay vì Tomcat, quy trình sẽ đổi: chỉ thay binding certificate ở LB, nhưng vẫn phải kiểm chứng backend connectivity và public HTTPS. Sự khác biệt ấy là lý do bước đầu tiên luôn phải xác định **đúng nơi TLS kết thúc**.

## Kết luận

Đổi hoặc gia hạn chứng chỉ TLS cho ứng dụng chạy trên Apache Tomcat không đơn thuần là thay tệp `.pem` hay `.p12`. Cần biết nơi TLS kết thúc, kiểm tra leaf certificate, SAN, private key, intermediate chain, trust store và sự tương thích với JDK/Connector. Sau khi kích hoạt, phải thực hiện fresh TLS handshake với **SNI, hostname verification và trust validation**, so sánh fingerprint certificate đang phục vụ, thử API/nghiệp vụ và kiểm tra từng node hoặc listener. Một quy trình tốt luôn có lịch gia hạn sớm, tự động hóa kèm giám sát, rollout từng bước và phương án rollback **không tái sử dụng certificate hết hạn hoặc key đã bị lộ**. Chỉ khi certificate mới được xác nhận ở đúng endpoint và toàn bộ dịch vụ vẫn hoạt động, việc thay chứng chỉ mới thực sự hoàn tất.
