# TLS cho kết nối client và xác minh danh tính máy chủ trong RabbitMQ

## Mục tiêu bài học

RabbitMQ thường được sử dụng để kết nối publisher và consumer bất đồng bộ qua exchange, queue, binding và routing. Khi ứng dụng Java hoặc Spring AMQP trao đổi message qua mạng, dữ liệu nghiệp vụ và thông tin xác thực có thể bị lộ nếu kênh truyền không được bảo vệ. **TLS** mã hóa kết nối; **xác minh chứng chỉ và danh tính máy chủ** giúp ứng dụng xác nhận đang kết nối đúng RabbitMQ broker, thay vì một máy chủ giả mạo.

Bài này thuộc chương **Bảo mật** và tập trung vào TLS của **kết nối AMQP giữa ứng dụng với RabbitMQ**. Sau bài học, bạn có thể:

1. Phân biệt mã hóa TLS, kiểm tra chuỗi tin cậy của chứng chỉ và kiểm tra hostname trong Subject Alternative Name (SAN).
2. Bật TLS listener trong `rabbitmq.conf`; hiểu khác biệt giữa **server-authenticated TLS** và **mutual TLS (mTLS)**.
3. Cấu hình RabbitMQ Java Client và Spring Boot/Spring AMQP để **xác minh chứng chỉ server và hostname**.
4. Kiểm tra TLS handshake bằng OpenSSL, nhận diện lỗi chứng chỉ/hostname, phân biệt với lỗi xác thực và phân quyền AMQP.
5. Thiết kế kết nối an toàn khi dùng nhiều node, load balancer, Kubernetes và cơ chế thay mới chứng chỉ.

> Các DNS, username, vhost, file certificate và password trong ví dụ chỉ là minh họa. Sử dụng chứng chỉ phù hợp môi trường, bảo vệ private key và lấy secret từ hệ thống quản lý bí mật.

## 1. TLS được dùng để giải quyết vấn đề gì?

Kết nối AMQP plaintext thường dùng cổng **5672**, scheme `amqp://`. Kết nối AMQP qua TLS thường dùng **5671**, scheme `amqps://`. TLS bảo vệ luồng truyền tin nhưng có nhiều mức cấu hình:

| Khía cạnh | Cơ chế | Nếu không cấu hình đúng |
| --- | --- | --- |
| **Mã hóa** | TLS handshake tạo khóa phiên để mã hóa dữ liệu AMQP | Message và thông tin đăng nhập có thể bị đọc trên đường truyền nếu dùng plaintext |
| **Xác minh chuỗi chứng chỉ** | Client kiểm tra chữ ký, hiệu lực và đường dẫn đến một Certificate Authority (CA) được tin cậy | Có thể tin cậy chứng chỉ không được CA hợp lệ cấp |
| **Xác minh danh tính máy chủ** | Client so khớp hostname đích với SAN của server certificate | Chứng chỉ hợp lệ nhưng **của một server khác** có thể được sử dụng để mạo danh RabbitMQ |
| **Xác thực và phân quyền AMQP** | Username/password hoặc SASL EXTERNAL; quyền trên virtual host | TLS thành công nhưng ứng dụng chưa được phép gửi/nhận message |

Ví dụ, ứng dụng định kết nối `rmq.prod.example.internal`. Kẻ tấn công có chứng chỉ hợp lệ cho `other.prod.example.internal` (cùng CA nội bộ). Kiểm tra chuỗi CA thôi chưa đủ: **hostname verification phải từ chối** vì tên `rmq.prod.example.internal` không nằm trong SAN phù hợp.

```text
Spring AMQP / RabbitMQ Java Client
         |
         | TCP + TLS tới rmq.prod.example.internal:5671
         v
   RabbitMQ TLS listener
         |
         +-- Gửi server certificate và chain
         |
Client kiểm tra:
         1. CA / chain đáng tin; certificate hợp lệ, chưa hết hạn
         2. SAN có DNS:rmq.prod.example.internal
         3. Nếu cả hai PASS, mới bắt đầu xác thực AMQP
         |
         +-- PASS --> username/password và quyền vhost/queue
         +-- FAIL --> đóng handshake; không gửi message và thông tin đăng nhập
```

**Bật TLS chưa đồng nghĩa client đã kiểm tra danh tính broker.** Đặc biệt, ví dụ đơn giản `ConnectionFactory.useSslProtocol()` không tham số trong tài liệu RabbitMQ Java Client tạo một kết nối TLS **không kiểm tra chứng chỉ server**. Không sao chép cách đó vào production.

### 1.1. Các thành phần của PKI

- **Server certificate**: chứng chỉ công khai do RabbitMQ trình bày, xác định danh tính của endpoint.
- **Server private key**: khóa bí mật tương ứng; không đưa vào Git, không chia sẻ cùng CA/trust store công khai.
- **CA certificate**: chứng chỉ của CA mà client chấp nhận tin cậy; có thể là CA nội bộ hoặc CA công cộng phù hợp.
- **Certificate chain**: các intermediate CA kết nối server certificate tới CA gốc được tin cậy; server cần trình bày chuỗi phù hợp.
- **Trust store**: nơi client lưu những CA/chứng chỉ được chấp nhận để xác minh **máy chủ**.
- **Key store**: thường chứa chứng chỉ và private key **của client**, dùng khi RabbitMQ yêu cầu mTLS.

Một chứng chỉ server hiện đại cần có **Subject Alternative Name (SAN)** cho địa chỉ client kết nối. Với DNS, SAN thường có dạng `DNS:rmq.prod.example.internal`. Nếu client kết nối bằng IP, cần **IP SAN** tương ứng. **Common Name (CN)** không nên được dùng thay SAN trong thiết kế chứng chỉ mới.

### 1.2. SNI và hostname verification không giống nhau

**SNI** (Server Name Indication) là tên DNS do client gửi trong TLS handshake, để server/load balancer chọn đúng chứng chỉ khi phục vụ nhiều tên miền. **Hostname verification** là bước *client kiểm tra* server certificate có hợp lệ cho hostname mong đợi hay không. Gửi SNI đúng **không** bảo đảm client đã bật hostname verification.

## 2. Cấu hình TLS listener trên RabbitMQ

### 2.1. Server-authenticated TLS: client xác minh broker

Trong mô hình phổ biến, RabbitMQ trình bày server certificate, Java/Spring client xác minh chuỗi CA và hostname, sau đó ứng dụng đăng nhập AMQP qua TLS với username/password. Client **không cần gửi chứng chỉ riêng**.

Ví dụ `rabbitmq.conf`:

```ini
# Cho phép AMQP qua TLS trên port 5671.
# Chỉ tắt plaintext sau khi đã chuyển ứng dụng sang TLS.
listeners.tcp = none
listeners.ssl.default = 5671

# File và đường dẫn minh họa
ssl_options.cacertfile = /etc/rabbitmq/tls/ca-chain.pem
ssl_options.certfile   = /etc/rabbitmq/tls/server-fullchain.pem
ssl_options.keyfile    = /etc/rabbitmq/tls/server-key.pem

# Broker không yêu cầu chứng chỉ TLS từ client;
# Java/Spring client vẫn phải xác minh chứng chỉ server.
ssl_options.verify = verify_none
ssl_options.fail_if_no_peer_cert = false
```

Giải thích:

- `listeners.ssl.default = 5671` mở TLS listener. `listeners.tcp = none` tắt AMQP plaintext.
- `ssl_options.certfile` và `ssl_options.keyfile` chứa server certificate và private key khớp nhau. Chứng chỉ gửi cho client nên có các intermediate cần thiết nếu dùng CA trung gian.
- `ssl_options.cacertfile` là CA bundle mà RabbitMQ sử dụng trong bối cảnh peer verification; nó **không tự thiết lập trust store cho Java client**.
- `ssl_options.verify = verify_none` quyết định **RabbitMQ không kiểm tra chứng chỉ client**. Nó không có quyền bật/tắt bước Java client kiểm tra certificate của RabbitMQ.
- Password AMQP vẫn được xác thực và quyền truy cập vhost vẫn phải được cấu hình tương ứng.

Muốn dùng TLS-only, triển khai client mới và xác minh hoạt động trên 5671 **trước khi** tắt 5672. Khi nâng cấu hình trên cluster, kiểm tra từng node; việc sửa file trên một node không tự đồng bộ sang node khác.

### 2.2. Mutual TLS (mTLS): hai phía cùng xác minh chứng chỉ

Nếu yêu cầu RabbitMQ chỉ chấp nhận client có chứng chỉ hợp lệ:

```ini
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/tls/client-ca-chain.pem
ssl_options.certfile   = /etc/rabbitmq/tls/server-fullchain.pem
ssl_options.keyfile    = /etc/rabbitmq/tls/server-key.pem

ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true
```

Ở đây, RabbitMQ yêu cầu client certificate và kiểm tra chuỗi của nó với CA mà broker tin cậy. Để thật sự là mTLS, **client cũng cần kiểm tra server certificate và hostname**.

Phân biệt rõ:

1. `ssl_options.verify = verify_peer` ở **broker** quy định cách broker xác minh **client certificate**, **không** tự bật `enableHostnameVerification()` trong Java.
2. Có client certificate hợp lệ **không tự động đồng nghĩa AMQP user được đăng nhập**. Nếu muốn sử dụng chứng chỉ x.509 làm danh tính AMQP, cần cấu hình plugin `rabbitmq_auth_mechanism_ssl`, cơ chế `EXTERNAL` và quyền user/vhost tương ứng. Một hệ thống cũng có thể triển khai mTLS kết hợp với username/password theo chính sách riêng.
3. Nếu ứng dụng chỉ dùng username/password, đừng bật `fail_if_no_peer_cert = true` khi ứng dụng chưa được cấp client certificate: handshake sẽ thất bại.

### 2.3. Cấu hình phiên bản TLS

Ưu tiên **TLS 1.3** và **TLS 1.2** theo khả năng hỗ trợ của RabbitMQ, Erlang/OTP, OpenSSL và các Java runtime đang sử dụng. Ví dụ, có thể cho phép cả hai phiên bản:

```ini
# Chỉ dùng khi Erlang/OTP, OpenSSL và client đều hỗ trợ
ssl_options.versions.1 = tlsv1.3
ssl_options.versions.2 = tlsv1.2
```

Không khóa server thành TLS 1.3 only nếu còn client/JDK không hỗ trợ. Khi giới hạn cipher suites, phải đối chiếu các cipher thực sự hỗ trợ trên server và client; cài một danh sách sai có thể khiến mọi TLS handshake thất bại.

## 3. Kiểm tra chứng chỉ đúng với tên kết nối

Giả sử ứng dụng kết nối:

```text
Host: rmq.prod.example.internal
Port: 5671
Virtual host: orders-prod
```

Server certificate cần có SAN hợp lệ, ví dụ:

```text
X509v3 Subject Alternative Name:
  DNS:rmq.prod.example.internal
```

Nếu ứng dụng truy cập riêng từng node qua `rmq-a.prod.example.internal` và `rmq-b.prod.example.internal`, chứng chỉ mà mỗi node trình bày phải hợp lệ với **tên node client đang dùng**. Nếu ứng dụng truy cập một tên chung qua load balancer, chứng chỉ trên endpoint TLS thực tế phải hợp lệ cho **tên chung đó**.

Trước khi triển khai, kiểm tra:

| Thuộc tính | Điều cần đạt |
| --- | --- |
| **SAN** | DNS SAN hoặc IP SAN khớp chính xác tên/địa chỉ client kết nối |
| **Validity** | `Not Before` / `Not After` hợp lệ, đồng hồ hệ thống được đồng bộ |
| **Chain** | Server trình bày đủ intermediate, client tin CA phù hợp |
| **Purpose** | Chứng chỉ server phù hợp `TLS Web Server Authentication` nếu EKU được sử dụng |
| **Private key** | Khớp cert, được bảo vệ và RabbitMQ có quyền đọc |
| **CA rollover** | Client có kế hoạch tin CA mới trước khi hết thời gian sử dụng CA cũ |

Kiểm tra nội dung chứng chỉ lưu trên disk:

```bash
openssl x509 \
  -in /etc/rabbitmq/tls/server-fullchain.pem \
  -noout -subject -issuer -dates -ext subjectAltName
```

Lệnh này chỉ xem **file tại chỗ**. Để biết chứng chỉ mà endpoint **đang thực sự phục vụ**, phải kiểm tra kết nối TLS trên mạng như phần 6.

## 4. RabbitMQ Java Client: bật cả chain validation và hostname verification

### 4.1. Tạo trust store từ CA đã xác thực

Giả sử ứng dụng dùng CA nội bộ do bộ phận PKI cấp; trước khi nhập CA, xác nhận fingerprint từ kênh đáng tin. Trên máy có JDK:

```bash
keytool -importcert \
  -alias rabbitmq-internal-ca \
  -file /opt/certs/rabbitmq-ca.pem \
  -keystore /opt/certs/rabbitmq-truststore.p12 \
  -storetype PKCS12
```

`rabbitmq-truststore.p12` chứa CA mà ứng dụng tin cậy để xác minh broker. Nó **khác** với client key store chứa private key dùng cho mTLS.

### 4.2. Ví dụ Java Client có xác minh máy chủ

Ví dụ dưới đây sử dụng `TrustManagerFactory` và `SSLContext`, không sử dụng trình kiểm tra “trust all”:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

public class RabbitMqTlsExample {
    public static void main(String[] args) throws Exception {
        String storeFile = "/opt/certs/rabbitmq-truststore.p12";
        char[] password = System.getenv("RABBITMQ_TRUSTSTORE_PASSWORD")
            .toCharArray();

        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(Path.of(storeFile))) {
            trustStore.load(in, password);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trustStore);

        SSLContext tlsContext = SSLContext.getInstance("TLS");
        // Không có client certificate; trust manager sẽ xác minh server.
        tlsContext.init(null, tmf.getTrustManagers(), new SecureRandom());

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rmq.prod.example.internal");
        factory.setPort(5671);
        factory.setVirtualHost("orders-prod");
        factory.setUsername("orders_app");
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        factory.useSslProtocol(tlsContext); // Mã hóa + kiểm tra chain CA
        factory.enableHostnameVerification(); // Kiểm tra SAN/hostname

        try (Connection connection = factory.newConnection()) {
            System.out.println("Đã thiết lập kết nối TLS đã xác minh");
            // Chỉ sau đây mới publish/consume message bằng Channel.
        }
    }
}
```

Cơ chế theo từng bước:

1. `trustStore.load` tải CA đáng tin và `tmf.init` tạo bộ xác minh certificate chain; Java sẽ kiểm tra các ràng buộc hợp lệ của chứng chỉ.
2. `factory.useSslProtocol(tlsContext)` yêu cầu TLS với trust manager đó.
3. **`factory.enableHostnameVerification()` yêu cầu đối chiếu hostname được cấu hình ở `setHost` với SAN của chứng chỉ server**.
4. `newConnection()` chỉ thành công nếu TLS handshake hoàn tất và các bước xác thực cần thiết ở tầng AMQP thành công.

**Không dùng** `factory.useSslProtocol()` không tham số làm cấu hình production nếu chưa thiết lập server verification; tài liệu RabbitMQ mô tả ví dụ đơn giản đó là **không kiểm tra chứng chỉ server**. Cũng không tạo `TrustManager` tự viết chấp nhận mọi chứng chỉ hoặc bỏ qua `SSLHandshakeException`.

Ví dụ chỉ xác minh server. Nếu broker yêu cầu mTLS, client còn cần một `KeyStore` chứa chứng chỉ/private key client và `KeyManagerFactory`; tạo `SSLContext` với cả `keyManagerFactory.getKeyManagers()` và `trustManagerFactory.getTrustManagers()`, sau đó **vẫn** gọi `enableHostnameVerification()`.

## 5. Spring Boot / Spring AMQP: cấu hình TLS an toàn

Spring Boot cung cấp thuộc tính để cấu hình RabbitMQ TLS. Ví dụ `application.yml` cho ứng dụng xử lý đơn hàng dùng username/password qua TLS:

```yaml
spring:
  rabbitmq:
    host: rmq.prod.example.internal
    port: 5671
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      trust-store: file:/etc/app/certs/rabbitmq-truststore.p12
      trust-store-type: PKCS12
      trust-store-password: ${RABBITMQ_TRUSTSTORE_PASSWORD}
      validate-server-certificate: true
      verify-hostname: true
```

**Hai thuộc tính quan trọng nhất về xác minh:**

- `validate-server-certificate: true` bảo đảm certificate phía server được kiểm tra theo trust store.
- `verify-hostname: true` yêu cầu so khớp danh tính server với hostname mà client kết nối.

Các tên thuộc tính này được liệt kê trong tài liệu Spring Boot 3.x/4.x; kiểm tra đúng phiên bản sử dụng. Spring Boot còn hỗ trợ SSL bundles ở các bản mới, cho phép quản lý trust material qua bundle.

Nếu cần mTLS, **bổ sung** key store client (giữ nguyên các thuộc tính xác minh phía trên):

```yaml
spring:
  rabbitmq:
    ssl:
      key-store: file:/etc/app/certs/rabbitmq-client.p12
      key-store-type: PKCS12
      key-store-password: ${RABBITMQ_CLIENT_KEYSTORE_PASSWORD}
```

Đây là đoạn bổ sung, **không** phải file đầy đủ thay thế cấu hình trước. Nếu dùng SASL EXTERNAL, phải cấu hình cơ chế xác thực tương ứng phía broker và client, cùng quyền của user trên vhost.

### 5.1. Một số lỗi cấu hình Spring thường gặp

- Bật `ssl.enabled` nhưng quên trust store khi dùng CA nội bộ → lỗi `PKIX path building failed`.
- Đổi hostname trong `spring.rabbitmq.host` sang IP để “né DNS” → hostname verification có thể thất bại vì chứng chỉ chỉ có DNS SAN.
- Đặt `verify-hostname: false` để chạy tạm → làm mất hàng rào chống server giả mạo; phải sửa SAN/DNS hoặc cấu hình PKI.
- Dùng `amqp://` trên port 5672 trong khi broker chỉ bật TLS → kết nối bị từ chối.
- Nhầm lỗi `ACCESS_REFUSED` của RabbitMQ với lỗi handshake; TLS thành công không tự cấp quyền vhost.

Publisher confirm, consumer acknowledgement, retry, dead-letter và quorum queue đều thuộc tầng AMQP **sau** TLS handshake và xác thực. Lỗi TLS xảy ra trước khi ứng dụng gửi message vào exchange hoặc nhận message từ queue.

## 6. Thực hành kiểm tra TLS đầu cuối

### 6.1. Xác nhận RabbitMQ có TLS listener

Trên máy quản trị RabbitMQ:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics environment
```

Kết quả `listeners` phải cho thấy TLS listener port 5671. Nếu triển khai TLS-only, kiểm tra AMQP TCP port 5672 đã được tắt. Đồng thời xác minh đường dẫn cert/key trong cấu hình hiệu lực của node và quyền đọc file.

### 6.2. Kiểm tra chain CA và hostname với OpenSSL

Từ máy có kết nối mạng tới broker:

```bash
openssl s_client \
  -connect rmq.prod.example.internal:5671 \
  -servername rmq.prod.example.internal \
  -CAfile /opt/certs/rabbitmq-ca.pem \
  -verify_return_error \
  -verify_hostname rmq.prod.example.internal
```

Ý nghĩa:

- `-connect`: endpoint TCP.
- `-servername`: gửi SNI để server/LB chọn chứng chỉ.
- `-CAfile`: CA được client chấp nhận tin cậy.
- `-verify_return_error`: không bỏ qua lỗi certificate verification.
- **`-verify_hostname`: kiểm tra certificate được cấp cho hostname mong đợi**.

Kết quả đạt thường có:

```text
Verify return code: 0 (ok)
```

Dòng trên chỉ xác nhận chứng chỉ/hostname đã được kiểm tra thành công theo OpenSSL và CA đã cấp; nó **không** xác nhận AMQP username/password hay quyền vhost.

### 6.3. Negative tests: trường hợp phải bị từ chối

Thử một hostname sai SAN, vẫn kết nối tới endpoint cũ:

```bash
openssl s_client \
  -connect rmq.prod.example.internal:5671 \
  -servername rmq.prod.example.internal \
  -CAfile /opt/certs/rabbitmq-ca.pem \
  -verify_return_error \
  -verify_hostname wrong.prod.example.internal
```

Kết quả đúng là lỗi hostname mismatch. Một bộ kiểm thử đầy đủ nên bao gồm:

| Điều kiện | Kết quả mong đợi |
| --- | --- |
| CA và hostname đúng, AMQP user đúng | Kết nối thành công |
| CA chưa được tin cậy hoặc chain sai | **TLS handshake thất bại** |
| Chứng chỉ hợp lệ nhưng hostname sai SAN | **TLS handshake thất bại** |
| Chứng chỉ hết hạn/chưa hiệu lực | **TLS handshake thất bại** |
| TLS đúng nhưng mật khẩu AMQP sai | TLS đạt, **AMQP authentication thất bại** |
| TLS + login đúng nhưng thiếu quyền vhost/queue | Kết nối có thể đạt, **thao tác AMQP bị từ chối** |

**Một kết nối thành công chưa đủ chứng minh an toàn.** Bài kiểm tra phủ định xác nhận ứng dụng thực sự *từ chối* server có certificate hoặc hostname sai.

## 7. Chẩn đoán lỗi kết nối

| Triệu chứng | Giả thuyết | Cách xác minh |
| --- | --- | --- |
| `Connection refused` port 5671 | Không có listener hoặc mạng/firewall chặn | `rabbitmq-diagnostics listeners`, firewall, Service và DNS |
| `PKIX path building failed` / `unable to find valid certification path` | Trust store thiếu CA hoặc chain intermediate chưa đầy đủ | Đọc certificate chain bằng OpenSSL; kiểm tra trust store |
| `No subject alternative names matching` / `No name matching ... found` | SAN không khớp DNS/IP client dùng | Xem SAN và hostname thật của client/LB; cấp cert đúng tên |
| `certificate expired` / `not yet valid` | Cert hết hạn/chưa hiệu lực, đồng hồ lệch | Kiểm tra `Not Before/Not After` và NTP |
| `bad_certificate` hoặc `certificate_required` | Broker yêu cầu mTLS nhưng client cert thiếu/sai | Kiểm tra client keystore, CA broker và EKU clientAuth |
| `handshake_failure` / `protocol_version` | TLS version/cipher không giao nhau | So sánh version trên RabbitMQ, Erlang/OTP/OpenSSL, JDK |
| TLS thành công nhưng `ACCESS_REFUSED` | User/password sai hoặc permission thiếu | Kiểm tra RabbitMQ authentication và quyền vhost |
| Qua IP lỗi, qua DNS được | Chứng chỉ có DNS SAN nhưng không có IP SAN | Dùng DNS phù hợp hoặc cấp IP SAN hợp lệ nếu cần |
| Sau rotation, một số client còn lỗi | LB/node chưa cập nhật cert, client trust store còn CA cũ | Kiểm tra từng TLS endpoint và plan CA rollover |

Quy trình điều tra nên đi từ ngoài vào trong:

```mermaid
flowchart TD
    A["Không kết nối được RabbitMQ"] --> B{"TCP 5671 có mở?"}
    B -- "Không" --> C["Kiểm tra listener / network / firewall"]
    B -- "Có" --> D{"CA / certificate chain hợp lệ?"}
    D -- "Không" --> E["Sửa CA, chain, thời hạn hoặc trust store"]
    D -- "Có" --> F{"Hostname đúng SAN?"}
    F -- "Không" --> G["Sửa DNS, SAN hoặc certificate"]
    F -- "Có" --> H{"AMQP login thành công?"}
    H -- "Không" --> I["Kiểm tra user/password hoặc SASL EXTERNAL"]
    H -- "Có" --> J{"Có quyền trên vhost/queue?"}
    J -- "Không" --> K["Cấp quyền theo phạm vi cần thiết"]
    J -- "Có" --> L["Phân tích publish/consume, confirm/ack"]
```

Không sửa lỗi trust hoặc hostname bằng cách tắt `validate-server-certificate` hay `verify-hostname`. Hành động đó che giấu cấu hình PKI/DNS sai và khiến client mất khả năng chống server giả mạo.

## 8. TLS trong cluster, load balancer và Kubernetes

### 8.1. TLS passthrough và TLS termination

| Kiến trúc | Certificate mà client nhìn thấy | Yêu cầu |
| --- | --- | --- |
| Client → broker node trực tiếp | Chứng chỉ broker node | SAN chứa đúng DNS/IP mà client kết nối |
| Client → LB **TLS passthrough** → broker | Chứng chỉ broker sau LB | Broker được chọn phải có chứng chỉ hợp lệ cho DNS chung của LB nếu client dùng tên chung |
| Client → LB **TLS termination** → broker | Chứng chỉ LB | SAN của LB khớp DNS client; hop LB → broker cần bảo vệ riêng |
| Client → LB **termination + re-encryption** → broker | Client xác minh cert LB; LB xác minh cert broker | Xác minh CA và hostname ở **cả hai hop** |

Một load balancer có thể cho ứng dụng cảm giác “đang dùng TLS” nhưng hop LB → broker vẫn là plaintext nếu chưa cấu hình re-encryption. Muốn bảo vệ toàn tuyến, phải xác định và kiểm tra từng điểm kết thúc TLS.

### 8.2. Kubernetes và nhiều node

- Nếu ứng dụng dùng Service DNS `rabbitmq.messaging.svc.cluster.local`, chứng chỉ mà client thấy phải có SAN hợp lệ cho tên đó.
- Khi triển khai nhiều node, mỗi node hoặc endpoint TLS thật phải có chứng chỉ phù hợp; không giả định chứng chỉ của node A tự hợp lệ với DNS node B.
- Mount private key từ Secret được quản lý, hạn chế quyền đọc, tránh đưa key vào image hoặc Git.
- Bật TLS cho AMQP client **không tự bật TLS cho kết nối giữa các RabbitMQ node** hoặc HTTPS của Management UI; các luồng này có cấu hình riêng.

### 8.3. Theo dõi và xoay vòng chứng chỉ

1. Giám sát ngày hết hạn của **certificate thực sự được TLS endpoint phục vụ**, không chỉ file nằm trên đĩa.
2. Lên kế hoạch phát hành certificate mới trước hạn; kiểm tra SAN, CA chain, EKU và private key.
3. Nếu đổi CA, cho ứng dụng tin đồng thời CA cũ/mới trong giai đoạn chuyển tiếp, rồi loại CA cũ đúng thời điểm.
4. Thực hiện reload/restart listener hoặc node theo khả năng hỗ trợ của phiên bản RabbitMQ và cách triển khai, có kiểm tra rolling restart khi chạy cluster.
5. Test **kết nối mới** sau rotation, theo dõi TLS handshake errors, tốc độ reconnect, publisher confirms và consumer acknowledgements.

## 9. Tình huống thực hành và tự kiểm tra

**Tình huống:** Hệ thống đơn hàng dùng Spring Boot publisher và Java consumer. Broker được truy cập qua `rmq.prod.example.internal:5671` và vhost `orders-prod`. Chứng chỉ RabbitMQ do CA nội bộ cấp, có SAN `DNS:rmq.prod.example.internal`.

**Bước 1 — Broker:** cấu hình listener TLS 5671, certificate/server key đúng, lên lịch chuyển client rồi tắt port 5672.

**Bước 2 — Publisher Spring Boot:** cấu hình trust store CA, `validate-server-certificate: true`, `verify-hostname: true`, đúng DNS; sử dụng secret môi trường cho AMQP password.

**Bước 3 — Consumer Java:** tạo `SSLContext` với `TrustManagerFactory` dựa trên CA; dùng `factory.useSslProtocol(sslContext)` và `factory.enableHostnameVerification()`.

**Bước 4 — Kiểm tra phủ định:** nếu CA không tin cậy hoặc SAN không khớp, client phải từ chối handshake; chỉ tiếp tục AMQP khi xác minh thành công.

**Bước 5 — Kiểm tra nghiệp vụ:** publisher gửi message, nhận publisher confirm; consumer nhận và acknowledgement; lỗi routing/queue/dead-letter/quorum queue thuộc tầng AMQP, chẩn đoán sau khi TLS đã hoạt động.

### Câu hỏi tự kiểm tra

1. **Vì sao chỉ tin CA chưa đủ?** Vì một server khác cũng có thể có chứng chỉ hợp lệ từ cùng CA; phải kiểm tra hostname trong SAN.
2. **`ssl_options.verify = verify_peer` phía RabbitMQ có bật hostname verification của Java không?** Không; nó quy định xác minh chứng chỉ client ở broker.
3. **Client đăng nhập AMQP bằng username/password qua TLS có bắt buộc có client certificate không?** Không, nếu broker chỉ dùng server-authenticated TLS.
4. **Trust store khác key store thế nào?** Trust store dùng kiểm tra peer; key store có chứng chỉ/private key mà client có thể trình bày trong mTLS.
5. **OpenSSL `-servername` có thay thế `-verify_hostname` không?** Không; SNI chỉ giúp lựa chọn chứng chỉ.
6. **Login AMQP thành công có chứng minh server hostname đã được xác minh không?** Không; cần xác minh TLS độc lập.
7. **Vì sao client kết nối bằng IP có thể lỗi khi cert hợp lệ cho DNS?** Vì chứng chỉ có DNS SAN nhưng không có IP SAN phù hợp.

## Tài liệu tham khảo

- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS listener, xác minh peer, Java Client và hostname verification.
- [RabbitMQ — Troubleshooting TLS-enabled Connections](https://www.rabbitmq.com/docs/troubleshooting-ssl): các bước kiểm tra chain, format và lỗi handshake.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): cấu hình listener AMQP/TLS, tắt cổng plaintext.
- [RabbitMQ — Client Certificate Authentication](https://www.rabbitmq.com/docs/ssl#using-the-trust-store-for-client-x509-certificate-authentication): SASL EXTERNAL và danh tính x.509.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.ssl.*`, certificate validation và hostname verification.
- [Java — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html): trust manager, key manager, SSLContext.

**Ghi nhớ:** dùng `amqps://` là bước đầu. Client cần **tin đúng CA**, **xác minh SAN/hostname**, rồi mới **xác thực AMQP** và thực thi quyền vhost/queue. Nếu dùng mTLS, RabbitMQ còn phải xác minh certificate của client; các cơ chế này bổ sung cho nhau.
