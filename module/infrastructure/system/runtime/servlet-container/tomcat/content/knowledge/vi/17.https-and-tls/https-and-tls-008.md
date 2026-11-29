# mTLS và xác minh chứng chỉ máy khách

Khi triển khai HTTPS trên Apache Tomcat, cấu hình thông thường chỉ yêu cầu **client xác minh chứng chỉ của server**. Browser hoặc HTTP client xác nhận nó đang kết nối đúng server, sau đó hai bên trao đổi dữ liệu qua kênh TLS được mã hóa. Trong một số hệ thống tích hợp B2B, API nội bộ và kết nối giữa các service, cần thêm bước **server cũng xác minh chứng chỉ của client**. Cơ chế này gọi là **mutual TLS (mTLS)** hay xác thực TLS hai chiều.

Với mTLS, Tomcat có thể yêu cầu client trình chứng chỉ X.509, xác minh chuỗi tin cậy và yêu cầu client chứng minh sở hữu khóa riêng tương ứng trước khi chấp nhận kết nối TLS. Tuy nhiên, chứng chỉ hợp lệ theo một CA được tin cậy chỉ chứng minh client đáp ứng một chính sách tin cậy ở tầng kết nối; ứng dụng vẫn phải xác định client là đối tác nào và được phép gọi API nào.

Bài học giới thiệu quy trình handshake, cách xây dựng truststore/keystore, cấu hình `SSLHostConfig` và `certificateVerification` của Tomcat 11, sử dụng `CLIENT-CERT` authentication và `Realm`, xử lý mTLS ở reverse proxy, kiểm tra bằng curl/OpenSSL, vòng đời chứng chỉ, revocation, lỗi thường gặp và checklist vận hành production.

## 1. TLS một chiều và mutual TLS

### 1.1. HTTPS thông thường

Trong HTTPS một chiều, server cung cấp chứng chỉ và client xác minh server:

~~~text
Browser / API client                    Tomcat HTTPS
        |                                     |
        |--------- TLS ClientHello --------->|
        |<---- Server cert + handshake ------|
        |                                     |
        |  Client xác minh server identity    |
        |  + CA chain + tên miền + hạn        |
        |                                     |
        |======= TLS encrypted channel ======|
        |------------ HTTP request --------->|
        |<----------- HTTP response ---------|
~~~

Client không nhất thiết có certificate/key pair riêng; ứng dụng có thể xác thực người dùng bằng password, OAuth token, session hoặc các cơ chế khác ở lớp HTTP.

### 1.2. mTLS thêm xác thực phía client

Trong mTLS, server có thể yêu cầu client đưa chứng chỉ vào handshake:

~~~text
Client có private key                   Tomcat HTTPS
        |                                     |
        |---------- ClientHello ------------>|
        |<----- Server certificate ----------|
        |<----- CertificateRequest ----------|
        |                                     |
        |-- Client certificate + chain ----->|
        |-- Proof of private key ownership ->|
        |                                     |
        |   Tomcat/TLS provider kiểm tra:     |
        |   CA chain, hạn, chính sách, ...   |
        |                                     |
        |==== Handshake thành công ==========|
        |---------- HTTP request ----------->|
        |<--------- HTTP response -----------|
~~~

Sơ đồ chỉ mang tính khái niệm: thứ tự các thông điệp thực tế khác nhau giữa TLS 1.2 và TLS 1.3. Việc client chứng minh sở hữu private key được thực hiện bằng cơ chế ký phù hợp trong TLS handshake; client **không bao giờ gửi private key** sang server.

### 1.3. So sánh

| Khía cạnh | TLS một chiều | mTLS |
|---|---|---|
| Client kiểm tra chứng chỉ server | Có | Có |
| Server yêu cầu chứng chỉ client | Không bắt buộc | Có theo chính sách |
| Server kiểm tra CA chain của client | Không bắt buộc | Có khi cấu hình verification tương ứng |
| Client phải giữ private key riêng | Không bắt buộc | Có |
| Xác thực danh tính ở lớp HTTP | Có thể cần | Vẫn có thể cần |
| Phân quyền theo API/role | Ứng dụng chịu trách nhiệm | Ứng dụng/Realm vẫn chịu trách nhiệm |
| Trường hợp thường dùng | Website, API công khai | B2B, service-to-service, admin endpoint |

**mTLS không thay thế hoàn toàn authorization**. Một đối tác có chứng chỉ do CA hợp lệ cấp có thể vẫn không được phép gọi endpoint quản trị hoặc đọc dữ liệu của đối tác khác.

## 2. Ba lớp cần phân biệt

Để thiết kế đúng, hãy tách ba tầng:

1. **Xác minh ở TLS layer.** Client có cung cấp chứng chỉ không? Chuỗi có dẫn đến CA tin cậy không? Chứng chỉ có hết hạn, sai mục đích sử dụng hoặc bị thu hồi theo chính sách không?
2. **Ánh xạ danh tính.** Chứng chỉ này đại diện cho service, tổ chức hoặc tài khoản nào? Có định danh ổn định và được cấp phát trước không?
3. **Phân quyền nghiệp vụ.** Danh tính vừa được xác minh được gọi endpoint nào, với scope/role và dữ liệu nào?

~~~text
Client mTLS
    |
    v
TLS certificate verification
    |
    | CA hợp lệ, chữ ký hợp lệ, client giữ private key
    v
Identity mapping
    |
    | Partner A / service payment-processor
    v
Authorization
    |
    | Có quyền POST /api/orders?
    v
Business request
~~~

Lỗi xảy ra ở lớp TLS thường khiến **không hình thành HTTP request** để servlet xử lý. Lỗi ánh xạ danh tính hoặc phân quyền có thể trả HTTP 401/403 nếu TLS handshake đã thành công.

## 3. Chứng chỉ X.509 và chain of trust

### 3.1. Những trường quan trọng

Một client certificate thường có:

| Thuộc tính | Ý nghĩa |
|---|---|
| Subject | Danh tính được khai báo trong chứng chỉ |
| Subject Alternative Name (SAN) | Danh tính bổ sung: DNS, URI, email hoặc IP tùy loại |
| Issuer | CA đã phát hành chứng chỉ |
| Serial Number | Số serial do CA cấp |
| Validity | `Not Before` và `Not After` |
| Public Key | Khóa công khai gắn với private key của client |
| Key Usage | Giới hạn mục đích của khóa |
| Extended Key Usage (EKU) | Ví dụ `clientAuth` cho TLS client authentication |
| Signature | Chữ ký CA trên chứng chỉ |

Không nên chỉ kiểm tra chuỗi `CN=partner-a` rồi tự coi kết nối đã an toàn. Subject/CN là trường danh tính, còn tính tin cậy đến từ việc chứng chỉ được **xác minh mật mã và chuỗi CA** theo chính sách.

### 3.2. Chain và trust anchor

Ví dụ cấu trúc:

~~~text
Trusted Client Root CA (trust anchor trong Tomcat)
               |
               v
Intermediate Partner CA
               |
               v
Client certificate: partner-a
               |
               v
Client chứng minh giữ private key partner-a
~~~

Tomcat hoặc TLS provider cần xây dựng được chuỗi từ client certificate đến trust anchor đã cấu hình. Nếu thiếu intermediate certificate hoặc CA root không được tin cậy, kết nối có thể thất bại.

**Truststore của server để kiểm tra client** và **keystore chứa danh tính server** là hai thứ khác nhau. Việc server có chứng chỉ HTTPS hợp lệ không tự khiến nó tin client certificate bất kỳ.

### 3.3. Root CA công khai và CA nội bộ

Trong mTLS B2B, nên xác định rõ CA nào được phép cấp chứng chỉ cho client và có chính sách phát hành ra sao. Nhiều tổ chức dùng private PKI hoặc CA chuyên dụng cho client authentication.

Nhập toàn bộ hệ thống public root CA vào truststore mTLS một cách tùy tiện có thể mở rộng quá mức nhóm chứng chỉ được chấp nhận. Nên dùng trust anchor hạn chế và kiểm tra thêm danh tính đã được đăng ký.

Cũng không nên dùng cùng một CA rộng cho cả server certificate và tất cả client certificate nếu không có chính sách tách mục đích phát hành, EKU và quản lý vòng đời phù hợp.

### 3.4. EKU và mục đích sử dụng

Chứng chỉ client thường có Extended Key Usage `id-kp-clientAuth` (OID `1.3.6.1.5.5.7.3.2`). Chứng chỉ server thường có `serverAuth`.

Tùy provider và cấu hình, việc kiểm tra EKU/Key Usage được thực hiện ở tầng TLS. Với yêu cầu nghiệp vụ nghiêm ngặt, phải xác minh chính sách thực tế và test chứng chỉ chỉ dành cho serverAuth có bị từ chối khi dùng làm client certificate hay không. Không suy đoán chỉ từ việc một kết nối thử đã thành công.

## 4. Keystore, truststore và private key

### 4.1. Phân biệt chức năng

| Thành phần | Chứa gì | Dùng cho việc gì |
|---|---|---|
| Server keystore | Private key server và server certificate/chain | Tomcat chứng minh danh tính server |
| Client truststore trên Tomcat | CA hoặc chứng chỉ được tin cậy để xác minh client | Tomcat xác minh client certificate |
| Client keystore/PEM | Private key client và client certificate/chain | Client chứng minh danh tính với Tomcat |
| Truststore của client | CA tin cậy của server | Client xác minh server certificate |

Trong Java có thể dùng PKCS#12 (`.p12`/`.pfx`) hoặc những store được provider hỗ trợ. Trong ví dụ dưới đây, server dùng PKCS#12 chứa khóa riêng, còn truststore PKCS#12 chứa CA tin cậy.

### 4.2. Private key không bao giờ được đưa vào truststore CA

Để Tomcat xác minh client, thông thường chỉ cần CA certificate public trong truststore, **không cần private key của CA**. Không sao chép file CA private key tới Tomcat instance.

Private key của client cũng không được đưa vào Tomcat. Mỗi đối tác phải giữ khóa của chính họ tại nơi được bảo vệ, lý tưởng là key store/HSM hoặc cơ chế secret management của môi trường đó.

### 4.3. Tạo truststore từ CA certificate

Ví dụ có CA certificate đáng tin cậy được nhận qua kênh xác thực độc lập:

~~~bash
keytool -importcert \
  -alias partner-client-ca \
  -file partner-client-ca.pem \
  -keystore client-truststore.p12 \
  -storetype PKCS12
~~~

`keytool` có thể yêu cầu nhập mật khẩu để tạo/truy cập PKCS#12. Hãy kiểm tra fingerprint CA qua kênh tin cậy trước khi chấp nhận import và hạn chế quyền đọc/ghi file truststore.

Kiểm tra alias và nội dung:

~~~bash
keytool -list -v \
  -keystore client-truststore.p12 \
  -storetype PKCS12
~~~

Không đưa private key của CA vào file; `-importcert` dùng chứng chỉ public.

### 4.4. Kiểm tra certificate của client

~~~bash
openssl x509 -in partner-client.crt \
  -noout -subject -issuer -serial -dates \
  -fingerprint -sha256
~~~

Kiểm tra thêm extension:

~~~bash
openssl x509 -in partner-client.crt \
  -noout -text
~~~

Quan sát SAN, Key Usage, Extended Key Usage, CA:FALSE, thời hạn và thuật toán. Không chỉ kiểm tra fingerprint rồi bỏ qua chính sách trust chain/validity/revocation.

## 5. Cấu hình mTLS trực tiếp ở Tomcat

### 5.1. Vị trí cấu hình

Với HTTPS Connector, Tomcat 11 sử dụng `SSLHostConfig` để cấu hình TLS theo SNI host; server certificate/key được đặt trong phần tử `Certificate` bên trong.

Ví dụ sơ đồ:

~~~text
server.xml
  Service
    Connector port=8443, SSLEnabled=true
      SSLHostConfig
        certificateVerification=required
        truststoreFile=...
        Certificate
          certificateKeystoreFile=...
~~~

`certificateVerification` thuộc **SSLHostConfig**, không phải thuộc `Certificate`. `Certificate` phục vụ danh tính server; truststore trong SSLHostConfig phục vụ xác minh client.

### 5.2. Ví dụ JSSE + PKCS#12

Đoạn dưới đây chỉ là phần Connector; cần ghép vào `server.xml` hiện hữu đúng vị trí, không thay toàn bộ file bằng snippet.

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">

    <SSLHostConfig
        protocols="TLSv1.3,TLSv1.2"
        certificateVerification="required"
        certificateVerificationDepth="10"
        truststoreFile="conf/client-truststore.p12"
        truststoreType="PKCS12"
        truststorePassword="${tls.client.truststore.password}">

        <Certificate
            certificateKeystoreFile="conf/server-identity.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePasswordFile="conf/secrets/server-keystore.pass"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Giải thích:

- `SSLEnabled="true"` bật TLS cho Connector.
- `certificateVerification="required"` yêu cầu client có certificate chain hợp lệ trước khi chấp nhận kết nối.
- `certificateVerificationDepth` giới hạn số intermediate certificate; mặc định là `10`.
- `truststoreFile` trỏ tới CA tin cậy dùng để kiểm tra client.
- `certificateKeystoreFile` chứa private key/certificate của server.
- `certificateKeystorePasswordFile` đọc password file của server keystore (hỗ trợ JSSE trong Tomcat 11).
- `truststorePassword` cần được đưa qua cơ chế quản lý cấu hình bí mật, không hard-code vào repository.

Trong ví dụ, `type="RSA"` giả định server certificate dùng khóa RSA; phải chọn giá trị tương thích với certificate thực tế. Nếu một `SSLHostConfig` chỉ chứa đúng một phần tử `Certificate`, có thể bỏ `type` để Tomcat dùng mặc định `UNDEFINED`. Nếu keystore có nhiều key entry, nên khai báo `certificateKeyAlias` để chọn đúng server identity.

Placeholder `${tls.client.truststore.password}` trong ví dụ sẽ được Tomcat thay bằng system property hoặc property source được cấu hình tương ứng; **nó không tự lấy được secret** nếu chưa cấu hình nguồn. Trong môi trường production, sử dụng cơ chế inject secret được tổ chức hỗ trợ, giới hạn quyền file và tránh lộ password qua command line/process listing. Giá trị trong file mẫu không phải mật khẩu dùng được.

Tomcat resolve đường dẫn tương đối như `conf/client-truststore.p12` dựa trên `CATALINA_BASE`. Đảm bảo file tồn tại, không để user chạy WAR tự sửa được và tài khoản chạy Tomcat có quyền đọc.

**Kiểm tra kỹ password và integrity của truststore.** Tài liệu Tomcat ghi rằng khi `truststorePassword` không hợp lệ, Tomcat có thể ghi warning rồi thử mở truststore không dùng password, khiến bước kiểm tra tính toàn vẹn nội dung truststore bị bỏ qua. Do đó, khởi động Connector thành công không đủ để chứng minh secret đã được nạp đúng; cần kiểm tra log khởi động và test xác minh CA thực tế.

### 5.3. Truststore type phải chỉ rõ

Trong Tomcat 11, `truststoreType` là cấu hình **JSSE style**; nếu không có thông tin suy ra từ hệ thống, mặc định có thể là `JKS`. Vì vậy khi file thực tế là PKCS#12, nên khai báo rõ:

~~~xml
truststoreType="PKCS12"
~~~

Tương tự, không trông chờ Tomcat tự đoán đúng server keystore type. `certificateKeystoreType="PKCS12"` giúp tránh lỗi khác biệt môi trường/JDK.

### 5.4. Mặc định certificateVerification

Nếu không cấu hình, `certificateVerification` mặc định là `none`, nghĩa là connector không yêu cầu client certificate trong handshake thông thường, trừ tình huống tài nguyên được bảo vệ bằng `CLIENT-CERT` authentication theo cơ chế của Tomcat.

Để bảo vệ một endpoint độc lập và không phụ thuộc đàm phán chứng chỉ muộn, cấu hình `required` ở SSLHostConfig dành riêng cho cổng/hostname mTLS thường dễ kiểm chứng hơn.

### 5.5. TLS version và provider

Ví dụ sử dụng TLS 1.2 và TLS 1.3. Phiên bản thực sự được hỗ trợ phụ thuộc JDK, TLS provider và policy môi trường. Không bật TLS 1.0/1.1 chỉ để tương thích một client lỗi thời.

Tomcat NIO/NIO2 có thể dùng implementation JSSE hoặc OpenSSL. Khi chọn cấu hình, cần **nhất quán cách khai báo JSSE/OpenSSL trong cùng nhóm thuộc tính**, tránh trộn hai kiểu trust configuration. Kiểm tra log startup để biết provider thực tế.

## 6. Chọn certificateVerification phù hợp

Tomcat 11 định nghĩa các chế độ:

| Giá trị | Yêu cầu | Khi nào dùng |
|---|---|---|
| `none` | Không yêu cầu chứng chỉ client ở handshake thông thường | HTTPS một chiều; có ngoại lệ khi `CLIENT-CERT` security constraint được dùng |
| `optional` | Yêu cầu client trình chứng chỉ nếu có; không lỗi chỉ vì client không trình | Dùng khi cùng endpoint có cả client dùng mTLS và client không dùng mTLS |
| `required` | Bắt buộc client trình chain hợp lệ; nếu không, TLS không được chấp nhận | B2B/private API cần mTLS nghiêm ngặt |
| `optionalNoCA` | Client cert tùy chọn, **không** yêu cầu kiểm tra CA như `optional` | Chỉ dùng trong trường hợp được thiết kế và kiểm chứng đặc biệt |

### 6.1. optional không có nghĩa chấp nhận chứng chỉ lỗi

Khi `certificateVerification="optional"`, việc client **không có** chứng chỉ không làm TLS handshake thất bại. Nhưng nếu client trình một chứng chỉ không hợp lệ theo trust policy, TLS provider vẫn có thể từ chối kết nối.

Nếu ứng dụng yêu cầu mTLS trên một số route, hãy kiểm tra attribute certificate và chính sách authorization rõ ràng ở những route đó.

### 6.2. Cảnh báo optionalNoCA

`optionalNoCA` có khác biệt implementation:

- Tomcat document ghi OpenSSL hỗ trợ chế độ này.
- JSSE **không hỗ trợ** và xử lý tương đương `optional`.
- Khi dùng `optionalNoCA`, kiểm tra OCSP cũng bị tắt theo hành vi Tomcat.

Không coi `optionalNoCA` là một dạng mTLS đã xác thực CA. Khi không kiểm tra CA, sự hiện diện của một certificate **không chứng minh certificate đáng tin cậy**. Đây không phải lựa chọn phù hợp cho API production muốn xác minh danh tính B2B theo CA.

### 6.3. TLS policy theo connection, không theo servlet

`certificateVerification` được áp dụng cho cấu hình TLS của connection/SSLHostConfig. Nó không phải một flag có thể thay đổi tùy mỗi URL path.

Nếu chỉ `/partner/*` cần client certificate còn `/public/*` không cần, lựa chọn rõ ràng là:

- Dùng hostname/cổng riêng cho mTLS; hoặc
- Dùng `optional` ở listener chung và cưỡng chế identity + authorization cho route cần bảo vệ; hoặc
- Có thiết kế container-managed `CLIENT-CERT` security constraint đã kiểm thử kỹ trên TLS provider hiện tại.

Đừng kỳ vọng `required` chỉ ảnh hưởng `/partner/*` khi cùng một HTTPS Connector cũng phục vụ `/public/*`. Client không có chứng chỉ có thể không qua được TLS handshake ngay từ đầu, kể cả chỉ muốn truy cập route public.

## 7. Danh tính chứng chỉ khác quyền truy cập

### 7.1. Trust CA là một bước, không phải whitelist đối tác

Giả sử Tomcat tin một CA đã cấp chứng chỉ cho 50 service. `certificateVerification="required"` có thể cho phép cả 50 hoàn tất handshake nếu certificate hợp lệ. Nhưng API `POST /api/transfers` có thể chỉ dành cho 3 service.

Vì vậy, sau TLS verification cần ánh xạ **certificate identity** sang một client record đã được phê duyệt. Sau đó mới kiểm tra scope/role.

### 7.2. Nguồn identity

Có thể dùng:

- Subject DN (phải có quy tắc canonicalization).
- SAN URI hoặc DNS theo profile PKI cụ thể.
- Issuer và Serial Number theo cơ chế định danh của CA.
- Fingerprint SHA-256 của certificate leaf.
- Một định danh riêng trong certificate extension theo profile được cấp phát.

Mỗi cách có đánh đổi. Fingerprint thay đổi khi xoay/reissue certificate; Subject CN có thể tái sử dụng hoặc không đảm bảo duy nhất. Issuer DN đơn thuần không nhất thiết phân biệt hai CA có cùng tên. SAN URI cần được ràng buộc với CA và namespace được quản lý.

**Không map danh tính chỉ bằng một chuỗi CN không qua xác thực chain và không có registry/allowlist.**

### 7.3. Authorization riêng

Sau khi xác định identity `partner-a`, ứng dụng mới quyết định:

~~~text
partner-a:
  GET /api/reports      => ALLOW
  POST /api/orders      => ALLOW
  DELETE /api/accounts  => DENY

partner-b:
  GET /api/reports      => ALLOW
  POST /api/orders      => DENY
~~~

Với yêu cầu có audit, ghi lại client ID đã được ánh xạ, request ID và kết quả authorization. Không ghi private key, toàn bộ certificate chain hoặc thông tin nhạy cảm không cần thiết vào log.

## 8. Lấy client certificate từ Servlet API

### 8.1. Request attribute chuẩn

Khi Tomcat thấy client certificate trên connection, Servlet API dùng request attribute:

~~~java
"jakarta.servlet.request.X509Certificate"
~~~

Giá trị là `java.security.cert.X509Certificate[]`, đại diện cho certificate chain do client trình, nếu có. Phần tử đầu thông thường là leaf client certificate.

Ví dụ Servlet kiểm tra sự hiện diện:

~~~java
package com.example.security;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.security.cert.X509Certificate;

@WebServlet("/internal/certificate-check")
public class ClientCertServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        Object attribute = request.getAttribute(
                "jakarta.servlet.request.X509Certificate");

        if (!(attribute instanceof X509Certificate[] chain)
                || chain.length == 0) {
            response.sendError(
                    HttpServletResponse.SC_UNAUTHORIZED,
                    "Client certificate required");
            return;
        }

        X509Certificate clientCertificate = chain[0];

        // Chứng chỉ chỉ là dữ liệu đầu vào cho identity mapping;
        // quyền truy cập còn phụ thuộc registry/role của ứng dụng.
        String subject =
                clientCertificate.getSubjectX500Principal().getName();

        // Không trả nguyên Subject DN cho mọi client trên production.
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write(
                "Client certificate presented; subject length="
                        + subject.length());
    }
}
~~~

Đoạn code minh họa việc truy xuất attribute, **không** phải một implementation authorization hoàn chỉnh. Trên một HTTPS Connector trực tiếp có `certificateVerification="required"`, request thiếu certificate thường không tới servlet vì handshake đã thất bại. Đường kiểm tra 401 có ích khi dùng `optional` hoặc ở một kiến trúc proxy được thiết kế riêng.

### 8.2. Attribute không tự nói rằng certificate đáng tin cậy

Sự xuất hiện của một `X509Certificate[]` **không phải bằng chứng tự thân** rằng ứng dụng được phép tin mọi trường trong certificate. Phải xét certificate đến từ:

- Một TLS Connector trực tiếp đã verify theo truststore/chính sách hợp lệ, hay
- Reverse proxy đã verify và chuyển thông tin qua kênh được tin cậy, hay
- Header/request attribute mà client có thể làm giả.

Với TLS Connector trực tiếp và `required/optional`, TLS stack chịu trách nhiệm kiểm tra certificate phù hợp. Với `optionalNoCA` hoặc proxy nhận certificate từ header, bắt buộc có trust boundary và verification policy riêng.

### 8.3. Dùng fingerprint cho allowlist có quản lý

Nếu tổ chức dùng fingerprint certificate để map tới service identity, có thể tính SHA-256:

~~~java
import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.HexFormat;

public final class CertificateFingerprint {

    public static String sha256(X509Certificate certificate)
            throws Exception {

        byte[] der = certificate.getEncoded();
        byte[] digest =
                MessageDigest.getInstance("SHA-256").digest(der);

        return HexFormat.of().formatHex(digest);
    }
}
~~~

Cách dùng:

~~~java
String fingerprint =
        CertificateFingerprint.sha256(clientCertificate);

String partnerId = approvedClientRegistry
        .findPartnerByCertificateFingerprint(fingerprint);

if (partnerId == null) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
~~~

`approvedClientRegistry` là abstraction của ứng dụng: phải có nguồn dữ liệu chính thức, audit và cơ chế cập nhật khi rotate/revoke certificate. Fingerprint chỉ bổ sung ràng buộc danh tính **sau khi** trust chain được xác minh trên connection; nó không thay thế chính sách TLS.

Nếu dùng fingerprint chính xác của leaf, mọi lần reissue certificate sẽ có fingerprint khác; cần chuẩn bị đăng ký certificate mới trước thời điểm chuyển đổi và xóa bản cũ đúng hạn.

## 9. CLIENT-CERT authentication và Realm trong Tomcat

### 9.1. TLS verify khác container authentication

Chỉ đặt `certificateVerification="required"` giúp TLS stack từ chối certificate không hợp lệ, nhưng không tự cấu hình web application user/role.

Để Servlet có `request.getUserPrincipal()` hoặc `request.isUserInRole(...)` theo cơ chế container-managed authentication, có thể dùng `CLIENT-CERT` authentication trong `web.xml` kết hợp một `Realm` được cấu hình.

### 9.2. Cấu hình bảo vệ endpoint theo role

Ví dụ `WEB-INF/web.xml`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Partner API</web-resource-name>
            <url-pattern>/partner/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>partner-api</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>CLIENT-CERT</auth-method>
    </login-config>

    <security-role>
        <role-name>partner-api</role-name>
    </security-role>
</web-app>
~~~

Cấu hình này chỉ là **một phần** của giải pháp. Cần Realm mapping từ certificate identity sang Principal có role `partner-api`. Nếu Realm không biết đối tác hoặc không trả role tương ứng, request có thể thất bại ở authentication/authorization dù handshake TLS thành công.

### 9.3. Realm xác định username

Trong một số Tomcat Realm, thuộc tính `X509UsernameRetrieverClassName` cho phép chọn cách trích xuất username từ X.509 certificate. Mặc định thường dùng **Subject DN**.

Điều đó tạo ra yêu cầu quản trị: username trong identity store/Realm phải khớp format Subject DN mà implementation sử dụng. Không nên dùng substring CN một cách tùy tiện vì encoding, thứ tự RDN và escaping có thể khác nhau.

Nếu dùng custom retriever, nó phải tuân theo interface `org.apache.catalina.realm.X509UsernameRetriever` và có kiểm thử với certificate thật. Cần xác định role mapping nhất quán giữa Realm và ứng dụng.

### 9.4. Kiểm tra Principal và role

~~~java
Principal principal = request.getUserPrincipal();

if (principal == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}

if (!request.isUserInRole("partner-api")) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
~~~

`getUserPrincipal()` chỉ xuất hiện khi một cơ chế xác thực đã ánh xạ identity vào request. Việc chỉ có mTLS certificate trên Connector không bảo đảm field này khác null nếu ứng dụng chưa dùng `CLIENT-CERT`/Realm hoặc cơ chế tương đương.

### 9.5. Authorization bổ sung theo nghiệp vụ

Role `partner-api` thường vẫn chưa đủ để xác định resource ownership: service partner A có thể không được đọc đơn hàng của partner B. Authorization theo tenant, scope, account ID và action vẫn cần thực hiện trong business service.

## 10. TLS 1.2, TLS 1.3 và client certificate theo endpoint

### 10.1. Handshake-time verification an toàn hơn yêu cầu muộn

TLS 1.2 hỗ trợ cơ chế renegotiation trong một số điều kiện; TLS 1.3 thay đổi mô hình và dùng post-handshake authentication tùy implementation. Không nên giả định mọi client/library, proxy và TLS provider đều hỗ trợ yêu cầu chứng chỉ sau khi HTTP request đã bắt đầu.

Tomcat có thể yêu cầu client certificate khi tài nguyên protected sử dụng `CLIENT-CERT` auth trong một số tình huống. Nhưng với yêu cầu nghiêm ngặt, cách dễ dự đoán là **yêu cầu certificate từ handshake đầu** bằng `certificateVerification="required"` trên một listener/hostname chuyên dụng.

### 10.2. Tách public API và private API

Ví dụ:

~~~text
https://www.example.com/                 -> HTTPS one-way
https://partner-api.example.com/         -> mTLS required

                         +-----------------------+
Browser ---------------->| public HTTPS endpoint |
                         +-----------------------+

Partner with cert ------->+-----------------------+
                          | mTLS HTTPS endpoint   |
                          +-----------------------+
                                     |
                                     v
                              Tomcat/Services
~~~

Có thể dùng các Connector khác cổng, nhiều SSLHostConfig với SNI hoặc các proxy/backend pool khác nhau. Điều quan trọng là kiểm chứng mối quan hệ **SNI host → SSLHostConfig → HTTP Host/Context**; hai tầng chọn host không phải cùng một phép đối sánh.

### 10.3. Lưu ý connection reuse

mTLS verification về bản chất thuộc **TLS connection**, không phải chứng chỉ được yêu cầu và kiểm tra từ đầu cho từng HTTP request. Một kết nối keep-alive hoặc HTTP/2 có thể mang nhiều request.

Ứng dụng vẫn phải áp dụng authorization với từng request và gắn identity đã được xác minh vào đúng connection/request. Không lưu identity client của một request rồi tái sử dụng tùy tiện cho request ở connection khác.

## 11. Reverse proxy và ranh giới tin cậy

### 11.1. mTLS kết thúc ở đâu?

Có hai cách triển khai chính:

~~~text
A. End-to-end:
Partner --mTLS--> Tomcat
  Tomcat kiểm tra client certificate

B. Termination ở edge:
Partner --mTLS--> Reverse Proxy --TLS/mTLS--> Tomcat
          Proxy kiểm tra client certificate
          Proxy chuyển identity đã xác minh tới backend
~~~

Trong sơ đồ B, Tomcat không trực tiếp nhìn thấy client certificate trên kết nối ngoài. TLS connection từ proxy tới Tomcat có danh tính của **proxy**, không phải client cuối, trừ khi có cơ chế chuyển thông tin đã xác thực.

### 11.2. Không tin header do Internet client tự đặt

Một cấu hình lỗi nguy hiểm:

~~~http
X-Client-Cert-Subject: CN=trusted-partner
~~~

Nếu Tomcat đọc header do bên ngoài gửi mà không xác nhận proxy đã thay thế và xác minh nội dung đó, attacker có thể giả mạo identity.

Nếu proxy truyền certificate metadata:

1. Proxy phải thật sự yêu cầu và verify certificate ở edge.
2. Proxy **xóa mọi header identity đến từ client** trước khi thêm giá trị mới.
3. Tomcat chỉ chấp nhận request qua đường mạng từ proxy đã được tin cậy.
4. Kết nối proxy → backend cần bảo vệ bằng TLS/mTLS hoặc biện pháp phù hợp.
5. Không dùng header username/Subject DN không có xác nhận nguồn để cấp quyền.

### 11.3. SSLValve của Tomcat

Tomcat cung cấp `org.apache.catalina.valves.SSLValve` để nhận thông tin SSL do reverse proxy chuyển qua HTTP headers và đưa vào request attributes. Chỉ dùng khi ranh giới tin cậy và chính sách strip/replace header đã được cấu hình chắc chắn.

Ví dụ khai báo một Valve:

~~~xml
<Valve className="org.apache.catalina.valves.SSLValve" />
~~~

Cấu hình trên **không tự làm cho proxy an toàn**, không tự bật mTLS tại proxy và không xác minh chữ ký của một header tùy ý. Cần tham khảo tài liệu đúng web server (Apache httpd/Nginx/Envoy) để map các header mà SSLValve mong đợi.

### 11.4. RemoteIpValve không thay thế SSL verification

`RemoteIpValve` giúp chuẩn hóa thông tin như remote address, scheme hoặc forwarded headers từ proxy tin cậy. Nó **không tự biến X-Forwarded-Proto: https thành bằng chứng client certificate hợp lệ**.

Tương tự, request.isSecure() là thông tin về đường vận chuyển, không phải quyết định rằng client certificate có chain hợp lệ và đã được authorize.

### 11.5. Mô hình hai lớp mTLS

Ở các môi trường cần zero-trust/service identity, có thể yêu cầu:

- Partner → edge: mTLS, certificate của partner.
- Edge → Tomcat: mTLS khác, certificate của edge.
- Identity của partner được truyền trong một assertion/header đã được xác thực tại trust boundary.

Phải phân biệt identity của edge proxy với identity cuối. Việc Tomcat thấy certificate của proxy không có nghĩa Tomcat đã trực tiếp xác minh certificate partner.

## 12. CRL, OCSP và thu hồi chứng chỉ

### 12.1. Hết hạn không phải tiêu chí duy nhất

Một certificate chưa đến `Not After` vẫn có thể bị thu hồi vì:

- Private key bị lộ.
- Đối tác không còn hợp đồng.
- Service bị xóa.
- Certificate bị phát hành sai.
- Thiết bị giữ khóa bị mất.

Vì vậy, chỉ kiểm tra chain + validity chưa đủ cho những môi trường có yêu cầu revocation nghiêm ngặt.

### 12.2. CRL trong Tomcat

Tomcat hỗ trợ `certificateRevocationListFile` ở `SSLHostConfig`:

~~~xml
<SSLHostConfig
    certificateVerification="required"
    certificateRevocationListFile="conf/client-revocations.pem">
    ...
</SSLHostConfig>
~~~

File là PEM-encoded certificate revocation list của CA phù hợp. Đường dẫn tương đối được resolve từ `CATALINA_BASE`. Nếu không cấu hình CRL và không có cơ chế revocation thay thế, **không nên giả định Tomcat tự kiểm tra CRL**.

Một số tùy chọn như `certificateRevocationListPath` chỉ áp dụng OpenSSL implementation. Cần kiểm tra đúng implementation đang vận hành.

### 12.3. OCSP

Ở `SSLHostConfig`, Tomcat 11 có:

- `ocspEnabled`: mặc định `false`; nếu bật, Tomcat kiểm tra client certificate có OCSP responder URI qua Authority Information Access.
- `ocspSoftFail`: mặc định `true`; khi responder không phản hồi hoặc có sự cố, có thể cho phép TLS handshake tiếp tục theo định nghĩa.
- `ocspVerify`: tùy chọn liên quan OpenSSL để cấu hình các verification flags.

Với yêu cầu revocation nghiêm ngặt, cần hiểu rõ **soft-fail vs hard-fail**. Soft-fail tăng availability khi responder lỗi nhưng có thể chấp nhận certificate mà trạng thái thu hồi chưa xác định được.

### 12.4. Không dùng optionalNoCA nếu cần revocation theo CA

Tomcat ghi rõ `optionalNoCA` khiến OCSP bị vô hiệu hóa. Không chọn chế độ này cho API yêu cầu certificate đã được xác minh qua CA và được kiểm tra thu hồi.

### 12.5. Phương án phòng vệ bổ sung

Bên cạnh CRL/OCSP, có thể quản lý allowlist certificate identity, trạng thái partner trong registry và cơ chế khóa ngay lập tức ở tầng ứng dụng. Với đối tác bị thu hồi quyền, cập nhật authorization registry có thể có hiệu lực độc lập với việc CA đã phát hành CRL mới hay chưa.

Phân quyền ứng dụng không thay thế hoàn toàn revocation ở TLS, nhưng cung cấp defense in depth.

## 13. Chu kỳ sống, cấp phát và rotation

### 13.1. Onboarding client mới

Một quy trình B2B mTLS thường gồm:

1. Xác định service/client ID và mức quyền của đối tác.
2. Thống nhất PKI profile: CA, SAN URI/DNS, EKU clientAuth và thời hạn.
3. Đối tác tự tạo private key ở môi trường được bảo vệ.
4. Đối tác gửi CSR theo quy trình CA.
5. CA phát hành certificate theo policy.
6. Tomcat truststore chứa CA/issuer phù hợp.
7. Registry ánh xạ certificate identity sang partner ID và scopes.
8. Kiểm thử positive/negative trước production.
9. Thiết lập nhắc hết hạn, rotation và revocation.

Không gửi private key qua email hoặc đưa private key vào ticket để “nhờ server ký hộ”.

### 13.2. Xoay chứng chỉ không gây downtime

Có thể chuẩn bị một khoảng overlap có kiểm soát:

~~~text
T0: certificate A đang hoạt động
T1: cấp certificate B
T2: đăng ký B trong registry / trust policy
T3: chuyển client dùng B
T4: xác minh log và metric B hoạt động
T5: vô hiệu A sau thời gian overlap
~~~

Nếu identity được map theo fingerprint của certificate, phải đăng ký B trước khi client chuyển. Nếu map bằng SAN và issuer, vẫn phải bảo đảm certificate B hợp lệ và thuộc đối tác đúng.

Một số thay đổi keystore/truststore cần restart hoặc reload cấu hình TLS theo khả năng Tomcat/management interface. Không giả định chỉ thay file trên disk sẽ khiến mọi SSL context hiện có tự tải lại ngay.

### 13.3. Theo dõi hết hạn

Nên theo dõi:

- Client certificate NotAfter.
- Intermediate/root CA NotAfter.
- Thời hạn server certificate.
- Trạng thái revocation.
- Fingerprint/serial còn hoạt động.
- Tỷ lệ handshake failure theo client/partner.
- Sự thay đổi bất thường của issuer, SAN hoặc thuật toán.

Cần cảnh báo trước khi certificate hết hạn và có runbook chuyển đổi khi một CA hoặc client key bị compromise.

## 14. Kiểm tra mTLS bằng curl

### 14.1. Giả định file test

Trong môi trường test riêng:

~~~text
server-ca.pem       CA để client kiểm tra server
partner-client.crt  client certificate (có thể gồm chain)
partner-client.key  private key của client
~~~

Trên production, không sao chép file private key client vào máy vận hành không có quyền cần thiết. Mẫu dưới đây nên chạy trên workstation/runner được phép.

### 14.2. Positive case

~~~bash
curl --verbose \
  --cacert server-ca.pem \
  --cert partner-client.crt \
  --key partner-client.key \
  https://api.example.com:8443/partner/health
~~~

Ý nghĩa:

- `--cacert` chỉ CA dùng để **client xác minh server**.
- `--cert` và `--key` đưa certificate/key của **client** để tham gia mTLS.
- URL hostname phải khớp Subject Alternative Name của server certificate.
- Nếu handshake qua, HTTP endpoint vẫn có thể trả 403 nếu role/identity chưa được phép.

Không dùng `-k` hoặc `--insecure` để “sửa” lỗi trust ở production, vì nó tắt xác minh chứng chỉ server và làm bài kiểm thử mTLS thiếu một chiều xác thực.

### 14.3. Test localhost nhưng vẫn giữ hostname đúng

Nếu server dùng DNS `api.example.test` nhưng đang thử tới Tomcat trên localhost:

~~~bash
curl --verbose \
  --resolve api.example.test:8443:127.0.0.1 \
  --cacert server-ca.pem \
  --cert partner-client.crt \
  --key partner-client.key \
  https://api.example.test:8443/partner/health
~~~

`--resolve` giữ hostname cho SNI và hostname verification nhưng ép kết nối tới IP test. Cách này hữu ích khi kiểm tra `SSLHostConfig` gắn với một SNI host.

### 14.4. Negative cases

| Thử nghiệm | Kỳ vọng |
|---|---|
| Không gửi client certificate khi required | TLS handshake không được chấp nhận |
| Gửi certificate do CA không tin cậy cấp | TLS verification failure |
| Gửi certificate hết hạn | TLS verification failure |
| Gửi certificate không khớp private key | TLS handshake/signature error |
| Certificate hợp lệ nhưng chưa đăng ký đối tác | TLS có thể thành công; ứng dụng từ chối |
| Certificate hợp lệ nhưng thiếu role | HTTP 403 từ authorization |
| Server cert hostname không khớp URL | Client hostname validation failure |
| CA server không được client tin | Client từ chối server certificate |

Một số client/tool có thể in HTTP status giả như `000` cho lỗi TLS vì không có HTTP response thực tế. Phân biệt rõ lỗi handshake với HTTP 401/403.

### 14.5. Ghi nhận exit status

Với curl:

~~~bash
curl --fail-with-body --show-error --verbose \
  --cacert server-ca.pem \
  --cert partner-client.crt \
  --key partner-client.key \
  https://api.example.com:8443/partner/health
~~~

`--fail-with-body` trả exit status khác 0 cho HTTP response 4xx/5xx mà vẫn giữ body; các lỗi TLS/certificate cũng có exit status riêng. Trong automation, không đánh giá thành công chỉ bằng việc command in ra vài dòng log.

## 15. Kiểm tra TLS bằng OpenSSL

### 15.1. s_client có SNI và client certificate

~~~bash
openssl s_client \
  -connect api.example.com:8443 \
  -servername api.example.com \
  -CAfile server-ca.pem \
  -cert partner-client.crt \
  -key partner-client.key \
  -verify_return_error
~~~

Công cụ in thông tin TLS handshake và certificate chain. `-CAfile` ở đây dùng để **xác minh server**. `-cert/-key` dùng trình client certificate.

`s_client` không phải HTTP client đầy đủ; handshake thành công chưa chứng minh servlet đã trả status đúng hoặc identity đã được authorize. Dùng curl để kiểm tra HTTP path/role.

### 15.2. Kiểm tra chain offline

Để xác minh client certificate theo CA đã được cấp và các intermediate tương ứng (khi tập hợp file đã chuẩn bị chính xác):

~~~bash
openssl verify \
  -purpose sslclient \
  -CAfile trusted-client-root.pem \
  -untrusted partner-intermediates.pem \
  partner-client.crt
~~~

Nếu chain chứa intermediate, việc thiếu file `partner-intermediates.pem` có thể làm lệnh thất bại dù leaf certificate hợp lệ. Lệnh này chỉ kiểm tra các điều kiện OpenSSL được cấu hình; không chứng minh chính sách Tomcat truststore, OCSP hoặc allowlist của ứng dụng đã đúng.

### 15.3. Không làm lộ private key

Tránh dùng `openssl pkey -text` trong log hoặc ticket nếu công cụ có khả năng in private material. Khi cần kiểm tra key và certificate có khớp, có thể so sánh public key fingerprint thay vì in private key:

~~~bash
openssl x509 -in partner-client.crt \
  -pubkey -noout > cert-public.pem

openssl pkey -in partner-client.key \
  -pubout > key-public.pem

openssl pkey -pubin -in cert-public.pem \
  -outform DER | openssl dgst -sha256

openssl pkey -pubin -in key-public.pem \
  -outform DER | openssl dgst -sha256
~~~

Hai digest phải bằng nhau nếu certificate và private key khớp. Hãy giới hạn quyền truy cập các file test và xóa artifact tạm theo chính sách.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| TLS alert `certificate_required` | `required` nhưng client không trình cert | Kiểm tra client keystore và cấu hình mTLS |
| `unknown_ca` | Server không tin CA client hoặc client không tin CA server | Phân biệt chiều verify, kiểm tra truststore và chain |
| `bad_certificate` | Certificate/key, purpose hoặc validation không hợp lệ | Xem EKU, validity, chain và log TLS |
| `PKIX path building failed` | Không xây được chain đến trust anchor | Kiểm tra CA, intermediate và truststore |
| `handshake_failure` | Protocol/cipher/certificate policy không khớp | Xem log provider, TLS versions và client config |
| Không tìm thấy PKCS#12 | Đường dẫn sai hoặc CATALINA_BASE khác dự kiến | Kiểm tra đường dẫn và quyền của Tomcat service |
| Password keystore không đúng | Secret inject sai, alias/key entry không đọc được | Kiểm tra keytool và cấu hình secret |
| mTLS handshake thành công nhưng 401 | Chưa map identity/Realm, hoặc endpoint yêu cầu app auth | Kiểm tra Principal, CLIENT-CERT config và registry |
| mTLS handshake thành công nhưng 403 | Client không có role/scope hoặc resource ownership | Kiểm tra authorization và tenant binding |
| Servlet không thấy X509Certificate | mTLS terminate ở proxy hoặc chưa yêu cầu cert | Xác định TLS termination và request attribute |
| Header client-cert bị giả mạo | Proxy không strip/replace header đầu vào | Khóa backend, cấu hình SSLValve và trust boundary |
| Cert mới hoạt động ở client A, không hoạt động client B | CA chain, truststore, key alias hoặc SNI khác | So sánh config và hostname/CA |
| Client cert hết hạn bất ngờ | Thiếu expiry alert hoặc rotation | Thiết lập monitoring và overlap window |
| Certificate bị thu hồi vẫn qua | CRL/OCSP chưa bật, soft-fail hoặc allowlist chưa cập nhật | Xem revocation policy và hệ thống kiểm chứng |
| Chỉ một SNI host dùng đúng truststore | SSLHostConfig bị cấu hình khác nhau | Kiểm tra hostName, defaultSSLHostConfigName và SNI |

### 16.1. TLS handshake fail chưa chắc có access log HTTP

Nếu client bị từ chối trong TLS handshake, Connector có thể chưa tạo HttpServletRequest. Vì vậy ứng dụng không ghi access log của servlet tương ứng và không thể trả JSON error body.

Khi điều tra, xem log TLS/connector, JDK provider và log ở client. Chỉ tăng mức debug như `javax.net.debug=ssl,handshake` trong môi trường chẩn đoán có kiểm soát vì log có thể rất lớn và tiết lộ metadata về certificate/connection.

### 16.2. Không log certificate đầy đủ cho mọi request

Subject DN, SAN, issuer, serial và certificate chain có thể chứa thông tin nhạy cảm. Thay vì log tất cả, ghi client ID đã ánh xạ, fingerprint rút gọn khi cần, request ID, thời điểm và kết quả authorization. Bảo vệ log theo chính sách.

## 17. Bài thực hành đề xuất

### 17.1. Mục tiêu

Trong lab riêng, cấu hình một Tomcat 11 HTTPS Connector yêu cầu mTLS và một servlet cho biết có chứng chỉ client hay chưa. Sau đó thử ba trường hợp:

1. Certificate client hợp lệ từ CA đã tin cậy.
2. Không có certificate client.
3. Certificate client do CA khác cấp.

Mở rộng: thêm registry allowlist để chứng chỉ hợp lệ nhưng chưa được cấp quyền phải nhận 403.

### 17.2. Chuẩn bị PKI thử nghiệm

Tạo hai CA khác nhau cho mục đích kiểm thử:

- Server CA ký server certificate có SAN DNS `api.example.test`.
- Client CA ký client certificate có EKU `clientAuth`.

Giữ khóa riêng của CA và client trong lab bảo mật. Không dùng private key test cho production.

Từ server certificate/key có thể tạo `server-identity.p12` theo quy trình PKI/keystore được phê duyệt. Import **client CA public certificate** vào `client-truststore.p12` rồi đặt hai store tại đường dẫn mà Connector đọc được.

### 17.3. Bật mTLS tại Connector

Chỉnh `server.xml` của đúng `CATALINA_BASE` theo mẫu mục 5, dùng `certificateVerification="required"`. Xác nhận không trộn cấu hình trust JSSE và OpenSSL ngoài dự kiến, password source đọc được và server certificate đúng hostname.

Khởi động lại Tomcat theo quy trình quản trị và xem log Connector. Không đưa cấu hình chưa kiểm tra vào cổng public của production.

### 17.4. Kiểm thử chính/âm

~~~bash
# Thành công TLS nếu server/client chain và key hợp lệ.
curl --resolve api.example.test:8443:127.0.0.1 \
  --cacert server-ca.pem \
  --cert partner-client.crt \
  --key partner-client.key \
  https://api.example.test:8443/internal/certificate-check

# Không có client certificate: phải bị từ chối ở TLS.
curl --resolve api.example.test:8443:127.0.0.1 \
  --cacert server-ca.pem \
  https://api.example.test:8443/internal/certificate-check
~~~

Thử thêm một client certificate ký bởi CA khác không có trong Tomcat truststore.

Nếu bạn vô tình thấy request không có client certificate vẫn được xử lý khi `required`, kiểm tra đường gọi có đi qua proxy/Connector khác hay cấu hình SSLHostConfig nào đang được chọn.

### 17.5. Test permission

Sau khi TLS chạy, bổ sung identity registry:

- Certificate A → partner-a → role `partner-api`.
- Certificate B → partner-b → chỉ role `partner-readonly`.
- Certificate C hợp lệ theo CA nhưng không có trong registry.

Các kịch bản cần kiểm tra HTTP 200/403 theo role và resource ownership, không chỉ đánh giá handshake.

### 17.6. Test rotation và revocation

Cấp certificate mới cho partner-a, đăng ký trước rồi chuyển client sang certificate mới. Xác nhận request thành công, ghi audit theo fingerprint mới và sau đó vô hiệu bản cũ.

Nếu dùng CRL/OCSP, tạo scenario revocation trên PKI test và xác nhận chính sách fail-open/fail-closed theo thiết kế. Đừng kiểm thử bằng cách thu hồi certificate production.

## 18. Checklist production

Trước khi công khai endpoint mTLS:

1. Xác định đúng listener/SNI host/Connector tiếp nhận request.
2. Bật `SSLEnabled=true` và cấu hình TLS version phù hợp.
3. Chọn `certificateVerification=required` nếu mọi client của endpoint phải có cert.
4. Chỉ tin CA client được phê duyệt; không nhập root quá rộng.
5. Server keystore và client truststore được phân biệt rõ.
6. Private key client/CA không xuất hiện trên Tomcat hoặc trong repo.
7. Secret/password được cấp phát qua cơ chế an toàn, permission tối thiểu.
8. Server certificate có SAN khớp hostname public.
9. Client certificate có mục đích `clientAuth` và chain phù hợp.
10. Policy revocation CRL/OCSP và soft-fail được quyết định rõ.
11. Có registry mapping certificate identity sang client/service ID.
12. Authorization kiểm tra role, scope, tenant và resource riêng.
13. Nếu dùng `CLIENT-CERT`/Realm, username retriever và role mapping đã được test.
14. Nếu có reverse proxy, xác định chính xác tầng terminate mTLS.
15. Proxy strip/replace header certificate; Tomcat không tin header Internet gửi.
16. Backend chỉ nhận request qua mạng và TLS policy đã được bảo vệ.
17. Đã thử certificate hợp lệ, không có cert, CA sai, hết hạn, key sai và valid-but-unauthorized.
18. Có monitoring expiry, handshake failure, revocation và client identity mapping.
19. Có kế hoạch rotate certificate không downtime và revoke khẩn cấp.
20. Có audit log vừa đủ, không lộ chain/private key/secrets.
21. Không dựa vào TLS handshake để thay thế phân quyền từng request.
22. Cấu hình đã được xác minh trên đúng Tomcat/JDK/TLS provider.
23. Có phương án rollback nếu một thay đổi truststore gây từ chối toàn bộ đối tác.
24. Không bỏ qua xác minh server bằng `curl -k` trong production.

## 19. Tổng kết

**Mutual TLS** giúp Tomcat yêu cầu và xác minh client certificate ngay ở tầng TLS. Để sử dụng mTLS trực tiếp trên Tomcat 11, cấu hình `SSLHostConfig certificateVerification="required"` cùng truststore chứa CA client tin cậy, trong khi `Certificate` cung cấp danh tính server. Kiểm tra chuỗi CA, hạn, purpose và revocation cần được thiết kế theo mức bảo mật thực tế.

Cần phân biệt ba quyết định: **certificate hợp lệ**, **certificate đại diện cho identity nào**, và **identity được phép làm gì**. `CLIENT-CERT` authentication/Realm hoặc identity registry có thể giúp ánh xạ certificate sang Principal/service, nhưng phân quyền endpoint, scope và dữ liệu vẫn phải được kiểm soát.

Khi đặt reverse proxy trước Tomcat, phải xác định nơi TLS terminate, ngăn giả mạo header client certificate và bảo vệ kết nối backend. Vòng đời CA, chứng chỉ, khóa riêng, kiểm thử negative, rotation và revocation quan trọng không kém việc bật một thuộc tính trong `server.xml`.

## Tài liệu tham khảo

- [Apache Tomcat 11 – HTTP Connector, SSLHostConfig and Certificate](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `certificateVerification`, truststore, revocation, OCSP và SNI.
- [Apache Tomcat 11 – SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html): HTTPS, server certificate, TLS Connector và client certificate authentication.
- [Apache Tomcat 11 – Realm Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/realm.html): Realm và `X509UsernameRetrieverClassName`.
- [Apache Tomcat 11 – SSL Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): chuyển thông tin SSL qua reverse proxy và yêu cầu ngăn header spoofing.
- [Apache Tomcat 11 – Runtime Attributes](https://tomcat.apache.org/tomcat-11.0-doc/config/runtime-attributes.html): `jakarta.servlet.request.X509Certificate`.
- [Jakarta Servlet 6.1 – HttpServletRequest](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/http/HttpServletRequest.html): `getUserPrincipal`, `isUserInRole`, `getAuthType` và CLIENT_CERT.
- [RFC 8446 – TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): CertificateRequest, CertificateVerify và post-handshake authentication.
- [RFC 5280 – Internet X.509 PKI](https://www.rfc-editor.org/rfc/rfc5280): path validation, certificate profiles và revocation.

