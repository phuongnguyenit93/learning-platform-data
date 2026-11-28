# Bảo vệ thông tin xác thực và kết nối TLS liên hệ thống trong RabbitMQ

## 1. Bối cảnh và mục tiêu

Chương **Kết nối nhiều hệ thống** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** mở rộng hệ thống nhắn tin bất đồng bộ từ một RabbitMQ broker/cluster thành các luồng giao tiếp giữa **nhiều dịch vụ, vhost, cluster, data center hoặc đối tác**. Các khái niệm exchange, queue, binding, routing, Java Client và Spring AMQP vẫn giữ vai trò chính; publisher confirms, consumer acknowledgements, retry, dead-letter queues và quorum queues vẫn cần thiết để bảo toàn thông điệp khi kết nối bị gián đoạn.

Khi kết nối qua biên mạng, một ứng dụng có thể phải vượt qua:

- Mạng nội bộ của hai tổ chức hoặc hai vùng cloud;
- Load balancer, reverse proxy, service mesh, ingress và firewall;
- Nhiều chứng chỉ do các Certificate Authorities (CA) khác nhau phát hành;
- Các hệ thống xác thực khác nhau: RabbitMQ user/password, LDAP, OAuth 2.0 hoặc mTLS;
- Một cầu nối RabbitMQ **Federation**, **Shovel** hoặc Java/Spring application bridge;
- Secret store, CI/CD pipeline, Kubernetes Secret, file cấu hình, runtime parameters và backup definitions.

Một URL `amqp://user:password@broker.internal` có thể giúp kết nối nhanh trong lab, nhưng nếu bị in trong log, commit lên Git hoặc gửi qua mạng không được mã hóa, nó có thể làm lộ quyền đọc hoặc gửi message nghiệp vụ. Đổi URL sang `amqps://` chỉ là **bước đầu**: phải xác minh **CA, hostname/SAN, danh tính, quyền vhost/resource**, thời hạn chứng chỉ và cơ chế thay secret khi luồng đang hoạt động.

### 1.1. Học xong bạn có thể

1. Xác định các trust boundaries và threat model khi truyền RabbitMQ messages qua nhiều mạng/hệ thống.
2. Phân biệt **TLS encryption, server certificate verification, hostname verification, mutual TLS, authentication và authorization**.
3. Cấu hình RabbitMQ AMQPS listener và thử nghiệm TLS bằng `openssl s_client`, `rabbitmq-diagnostics listeners`.
4. Kết nối Java Client/Spring Boot qua TLS với **truststore**, tùy chọn **client keystore** và kiểm tra hostname.
5. Cấu hình bảo vệ outbound connections của **Shovel** và **Federation** bằng `amqps`, CA, certificate/key và SNI.
6. Nhận diện nơi URI, mật khẩu, token, private key và password hashes có thể bị lưu trong runtime parameters, definitions export, shell history hoặc logs.
7. Thiết kế danh tính và permissions độc lập cho nguồn/đích, phân quyền tối thiểu và quản lý secrets/rotation.
8. Hiểu giới hạn của TLS với message data, publisher confirms, retries, idempotency, dead-lettering và availability.
9. Xây kế hoạch kiểm thử positive/negative cho lỗi certificate, hostname, expired token, wrong vhost, revoke và MITM.
10. Lập runbook xoay vòng chứng chỉ mà không gây mất message hoặc retry storm.

> **Giả định:** Bài tập chủ yếu sử dụng RabbitMQ AMQP 0-9-1 trên cổng TLS thường gặp `5671`; các giao thức khác như Streams, MQTT, STOMP, AMQP 1.0 và Management HTTPS có cấu hình TLS riêng. Tham số và CLI nên được xác nhận với RabbitMQ release và Spring Boot version thực tế.

## 2. Sơ đồ hệ thống nhiều miền tin cậy

Một cửa hàng có ba hệ thống:

- **Orders** tại DC-A, dùng RabbitMQ Cluster A;
- **Fulfillment** tại DC-B, dùng RabbitMQ Cluster B;
- **Finance** tại cloud/đối tác C, chỉ chấp nhận events đã được chứng thực.

```mermaid
flowchart LR
    subgraph A["DC-A — Order domain"]
      API["Order API / Java-Spring Publisher"]
      BKA["RabbitMQ Cluster A"]
      API -->|"AMQPS 5671"| BKA
    end
    subgraph L["Bridge — outbound client identity"]
      SH["Shovel hoặc Federation link"]
    end
    subgraph B["DC-B — Fulfillment"]
      BKB["RabbitMQ Cluster B"]
      WK["Fulfillment Workers"]
      BKB -->|"AMQPS"| WK
    end
    subgraph C["Đối tác C"]
      ERP["ERP / HTTPS API"]
    end
    BKA -->|"source AMQPS + authz"| SH
    SH -->|"dest AMQPS + authz"| BKB
    WK -->|"HTTPS / OAuth2 / mTLS"| ERP
```

Trong sơ đồ có **nhiều kết nối TLS độc lập**. Chẳng hạn, Shovel là một chương trình client đối với **cả RabbitMQ A lẫn RabbitMQ B**; nó phải xác minh server certificate của cả hai, và mỗi broker phải kiểm tra danh tính/quyền của Shovel theo vhost của mình.

### 2.1. Câu hỏi phải trả lời cho mỗi mũi tên

| Câu hỏi | Ví dụ điều cần chứng minh |
| --- | --- |
| Ai chủ động mở TCP connection? | Bridge ở A kết nối RabbitMQ A và RabbitMQ B |
| Dùng giao thức/cổng nào? | AMQPS 5671; không nhầm với HTTPS 15671 |
| TLS kết thúc ở đâu? | Broker hay proxy có TLS termination, có hop nào plaintext không? |
| Client tin server certificate từ đâu? | Truststore chứa CA đúng, chain hợp lệ |
| Client kiểm tra hostname nào? | SAN trên cert khớp hostname dùng trong URI |
| Server có yêu cầu client cert? | mTLS hay chỉ username/password trên TLS |
| RabbitMQ nhận dạng user nào? | `bridge_source` khác `bridge_destination` |
| Vhost/resource permissions là gì? | Source read queue, destination write exchange/queue |
| Secrets nằm ở đâu? | Secret manager, read-only mounted file; không in CLI/log |
| Khi mất mạng/rotate cert? | Reconnect có giới hạn, retry, confirms, idempotency |

**Không chỉ kiểm tra cổng mở.** TCP connect thành công chưa có nghĩa TLS handshake, SASL authentication, vhost access hoặc routing/consumer processing thành công.

## 3. Threat model: điều gì có thể bị tấn công?

### 3.1. Các rủi ro chính

| Mối đe dọa | Ví dụ | Hàng rào tương ứng |
| --- | --- | --- |
| Nghe lén | Sniff username/password, payload AMQP giữa hai DC | TLS end-to-end hoặc phân đoạn TLS có bảo đảm từng hop |
| Man-in-the-middle | Kết nối tới server giả dùng certificate khác | Verify CA **và** hostname/SAN |
| Lộ credentials trong cấu hình | URI chứa user:password được export vào definitions JSON | Secret storage, review/export scrub, hạn chế access |
| Lộ credentials trong logs | Exception in nguyên `amqps://user:pass@host` | Redaction; chỉ log endpoint đã bỏ userinfo |
| Giả mạo publisher | Bridge bị lấy cắp account có `write=.*` | Identity riêng, quyền tối thiểu, rotation |
| Đọc trái phép ở nguồn | Bridge destination credential bị dùng để consume source queue | Accounts tách biệt, vhost/resource/topic permissions |
| Tấn công qua certificate/key | Private key client bị copy từ container | File ownership/RBAC, secrets at rest, rotation/revoke |
| Replay/delivery trùng | Network đứt sau commit ở destination trước ack nguồn | `on-confirm`, eventId, idempotent consumer |
| Chuyển nhầm đích | Federation/Shovel cấu hình sai vhost/routing | Kiểm tra topology, mandatory returns, canary messages |
| Từ chối dịch vụ | Backlog lớn, reconnect storm, TLS handshake flood | Firewall, limits, backoff/jitter, capacity alerts |
| Lateral movement | Service account được quyền `configure/read/write=.*` nhiều vhost | Scope mỗi identity, least privilege, audit |
| Supply-chain/script exposure | CI hiển thị CLI arguments, env secrets vào artifact | Masking, secret scanning, không hardcode URLs |

### 3.2. TLS bảo vệ đến đâu?

TLS có thể cung cấp:

- **Confidentiality:** dữ liệu trên đoạn kết nối TLS không được đọc trực tiếp bởi kẻ nghe lén mạng;
- **Integrity:** phát hiện dữ liệu truyền bị thay đổi trong transit;
- **Server authentication:** client có thể xác minh server certificate, chain và hostname;
- **Client certificate authentication (khi có mTLS):** broker/proxy có thể xác minh certificate của client.

TLS **không tự động**:

- Tự phân quyền ai được publish/consume queue nào;
- Mã hóa message lúc nằm trong disk, log, DLQ hoặc backup;
- Đảm bảo publisher confirm hay consumer ack;
- Ngăn duplicate/replay sau disconnect;
- Kiểm tra tính đúng đắn business của JSON payload;
- Xác thực danh tính người dùng cuối nằm trong header do một app khác tự gán;
- Bảo đảm dữ liệu giữ nguyên end-to-end nếu một proxy terminate TLS rồi forward bằng plaintext.

### 3.3. TLS không có nghĩa đã xác thực RabbitMQ user

Ví dụ **server-authenticated TLS + username/password**:

```text
Client -- TCP+TLS --> RabbitMQ
         |
         +-- Kiểm tra CA và SAN của RabbitMQ server.
         +-- Sau handshake, gửi AMQP SASL PLAIN qua kênh đã mã hóa.
         +-- Broker kiểm tra user/password và vhost permissions.
```

Còn với **mTLS + SASL EXTERNAL**:

```text
Client -- TCP+TLS --> RabbitMQ
         |
         +-- Client xác minh server CA + SAN.
         +-- Server yêu cầu và xác minh client certificate.
         +-- SASL EXTERNAL ánh xạ client certificate sang RabbitMQ identity.
         +-- Broker vẫn kiểm tra vhost và resource/topic permissions.
```

Có thể triển khai mTLS cho **transport** nhưng vẫn dùng username/password hoặc OAuth2 để xác thực ở ứng dụng. Chỉ khi bật `rabbitmq_auth_mechanism_ssl` và `EXTERNAL` phù hợp, certificate mới đóng vai trò RabbitMQ identity.

## 4. Phân biệt giao thức và cổng an toàn

| Giao thức | Scheme/cổng thường gặp | Lưu ý |
| --- | --- | --- |
| AMQP 0-9-1 plaintext | `amqp://...:5672` | Không phù hợp để lộ credential/payload qua WAN |
| AMQP 0-9-1 qua TLS | `amqps://...:5671` | TLS handshake **ngay sau TCP connect**, không STARTTLS |
| AMQP 1.0 qua TLS | `amqps` hoặc cấu hình TLS của AMQP 1.0 client | Có tính năng/đường cấu hình khác AMQP 0-9-1 |
| RabbitMQ Streams | TLS listener thường `5551` | Java stream client/protocol và replica discovery riêng |
| MQTT over TLS | Thường `8883` | Cần MQTT plugin và cấu hình TLS phù hợp |
| STOMP over TLS | Cổng theo cấu hình STOMP plugin | Không dùng AMQP client để nối STOMP |
| Management API HTTPS | HTTPS, cổng thường `15671` | Khác với AMQPS, có RBAC quản trị riêng |
| Federation/Shovel | Kết nối AMQP outbound `amqps` | Cả source và destination cần TLS/auth phù hợp |
| Erlang inter-node distribution | Cổng clustering theo cấu hình | Có cơ chế TLS riêng; **không tự bật** vì AMQPS đã bật |

Cổng có thể tùy chỉnh; firewall và client phải dùng endpoint **thực tế**. Bật AMQPS listener trên broker **không tự động bảo vệ** Management HTTP, Erlang distribution, Stream hoặc Shovel/Federation nếu các liên kết đó đang dùng giao thức khác.

## 5. PKI: CA, leaf certificate, SAN, truststore và private key

### 5.1. Các vai trò khác nhau

| Thành phần | Vai trò | Có được công khai? |
| --- | --- | --- |
| Root/intermediate **CA certificate** | Điểm tin cậy để xác thực chain | Bản public certificate có thể phân phối; integrity phải bảo vệ |
| Server certificate | Broker chứng minh server identity, SAN/hostname | Public certificate |
| Server private key | Chứng minh quyền sở hữu certificate server | **Bí mật**, chỉ broker/proxy liên quan được đọc |
| Client certificate | Shovel/Federation/Java client chứng minh identity khi mTLS | Public certificate |
| Client private key | Chứng minh quyền sở hữu client identity | **Bí mật**, file permissions nghiêm |
| Truststore | Danh sách CA/anchor mà client tin | Không chứa private key khi là truststore thuần |
| Keystore | Có thể chứa certificate chain + private key | **Bí mật**, cần password/OS permissions |
| Certificate Revocation List/OCSP | Tình trạng thu hồi cert theo hạ tầng | Cần thiết kế revocation rõ ràng nếu rủi ro cao |

Trong Java, `JKS`/`PKCS12` là các định dạng store; trong Erlang/RabbitMQ thường dùng file PEM cho `certfile`, `keyfile` và `cacertfile`. Đừng đặt **client private key** vào truststore rồi chuyển cho nhiều hệ thống không cần dùng.

### 5.2. Chain validation và hostname validation là hai phép kiểm tra

Một certificate có thể:

- Được CA hợp lệ ký (**chain valid**), nhưng SAN là `broker-staging.local`;
- Client lại kết nối `broker-prod.internal`;
- Nếu chỉ kiểm tra CA, client có thể chấp nhận server **không đúng danh tính**.

Do đó cần **cả hai**:

1. Kiểm tra chain tới CA tin cậy, thời gian hiệu lực và usages phù hợp;
2. So sánh DNS name/IP mà client kết nối với **SAN** trên certificate. Nếu dùng proxy/load balancer, cert phải hợp lệ cho tên **thực tế client kết nối**.

Không thêm một CA không kiểm soát hoặc tắt hostname verification để “chữa” certificate không khớp môi trường. Hãy phát lại certificate với SAN đúng hoặc thay endpoint DNS phù hợp.

### 5.3. Server Name Indication (SNI)

SNI là thông tin hostname gửi trong TLS handshake để server/proxy chọn certificate thích hợp. Với Shovel/Federation (Erlang client), URI có thể dùng `server_name_indication`.

Ví dụ dạng **schematic** (không chứa credential):

```text
amqps://broker-b.example.internal:5671/shop
    ?cacertfile=/etc/rabbitmq/ca/partner-ca.pem
    &certfile=/etc/rabbitmq/certs/bridge-client.pem
    &keyfile=/etc/rabbitmq/certs/bridge-client.key
    &verify=verify_peer
    &server_name_indication=broker-b.example.internal
```

**Các dòng trong khối chỉ để đọc cho rõ, không copy nguyên newline làm một URI.** Trong cấu hình thật, query parameters nằm cùng một URI hoặc phải URI-encode đúng theo công cụ.

`verify=verify_peer` kiểm tra certificate chain; `server_name_indication` giúp kiểm tra danh tính hostname phía server của Erlang client theo tài liệu RabbitMQ. Không dùng `verify=verify_none` trong production.

### 5.4. Client certificate và key có thể cần ngay cả khi chỉ muốn verify server

Một chi tiết liên quan **Erlang 26+**: RabbitMQ hướng dẫn rằng TLS outbound clients của Shovel/Federation có **peer verification mặc định được bật**. Khi cấu hình TLS Shovel/Federation mà không có client certificate/key pair, kết nối có thể thất bại theo hướng dẫn plugin; cần provision `certfile` và `keyfile` phù hợp dù bạn chỉ nghĩ rằng “bridge là client”.

Vì sao? Broker destination có thể yêu cầu client certificate và Erlang TLS peer verification semantics khác một số Java Client examples. **Đừng sửa bằng `verify=verify_none`**; xác minh đúng yêu cầu của broker, client TLS options và bản Erlang/OTP đang chạy.

## 6. Bật AMQPS trên RabbitMQ server

### 6.1. Cấu hình server TLS cơ bản

Ví dụ `rabbitmq.conf` cho một broker chỉ chấp nhận AMQPS theo chính sách (mẫu; đường dẫn/cert giả định đã được provision an toàn):

```ini
# AMQP TLS listener, cổng mặc định 5671.
listeners.ssl.default = 5671

# Server chain và private key phải thuộc cùng identity.
ssl_options.cacertfile = /etc/rabbitmq/pki/ca.pem
ssl_options.certfile = /etc/rabbitmq/pki/server-chain.pem
ssl_options.keyfile = /etc/rabbitmq/pki/server.key

# Bật kiểm tra client certificate nếu có được trình bày.
ssl_options.verify = verify_peer

# FALSE: client không bắt buộc có cert; còn có thể auth bằng user/password.
ssl_options.fail_if_no_peer_cert = false
```

Trong một hệ thống thực cần thêm policy bật/tắt plaintext listeners theo deployment. `listeners.ssl.default` tạo listener TLS **nhưng không đảm bảo** plaintext listener 5672 đã bị tắt nếu deployment vẫn bật nó. Kiểm tra listeners đang hoạt động chứ không suy từ file.

Nếu bắt buộc client certificate:

```ini
# Thay đổi này là chính sách mTLS: client không có cert sẽ bị reject.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true
```

**Bật `fail_if_no_peer_cert=true` không tự bật SASL EXTERNAL.** Nó yêu cầu client present certificate ở TLS layer; cơ chế xác thực AMQP có thể vẫn là user/password nếu không cấu hình EXTERNAL.

### 6.2. Ánh xạ certificate thành user bằng EXTERNAL

Khi chủ đích dùng certificate làm RabbitMQ login identity, bật plugin `rabbitmq_auth_mechanism_ssl`, cơ chế `EXTERNAL` và mapping tên:

```ini
# Chỉ có hiệu lực khi plugin rabbitmq_auth_mechanism_ssl đã bật.
auth_mechanisms.1 = EXTERNAL

# Ví dụ ánh xạ Common Name của client certificate thành tên user.
ssl_cert_login_from = common_name
```

Phải đảm bảo user/backend nhận dạng đúng tên lấy từ client certificate và có permissions ở vhost. Cấu hình chỉ cho phép `EXTERNAL` có thể **loại bỏ PLAIN**, vì thế không được rollout đột ngột khi các producers/consumers còn login user/password.

Nếu client certificate chỉ dùng làm hàng rào mTLS ở proxy, còn broker dùng OAuth2/user/password, **không** tự bật EXTERNAL khi chưa thiết kế ánh xạ danh tính.

### 6.3. Phân biệt đường truyền nội bộ cluster

```text
Application -> Broker A: AMQPS 5671.
Broker A -> Broker B (cùng RabbitMQ cluster): Erlang distribution.
Bridge -> RabbitMQ remote cluster: AMQPS 5671.

Bật TLS cho Application -> A KHÔNG tự bật TLS cho Erlang distribution.
```

Có thể sử dụng TLS cho Erlang distribution, nhưng đó là cấu hình khác với `listeners.ssl.*`. Không dùng Federation/Shovel để tạo cluster membership xuyên WAN chỉ nhằm mã hóa kết nối; cluster federation và cluster internode là các cơ chế khác nhau.

### 6.4. TLS termination ở proxy có phải end-to-end?

```text
Client --TLS--> Load Balancer --plain TCP--> RabbitMQ
            [TLS kết thúc tại LB]
```

Đường này mã hóa **client → LB**, nhưng đoạn **LB → broker** là plaintext. Nó chỉ chấp nhận được nếu trust boundary, network isolation và yêu cầu bảo mật cho phép.

Muốn mã hóa từng hop:

```text
Client --TLS--> LB --TLS--> RabbitMQ
```

Ở mô hình TLS re-encryption, cần kiểm tra **chứng chỉ server ở cả hai hop**, cấu hình SNI/SAN và phương án client identity. Không mặc nhiên forward client certificate qua proxy sẽ khiến RabbitMQ nhận diện đúng user: cần thiết kế passthrough TLS hoặc một cơ chế identity propagation đáng tin cậy.

## 7. Kiểm tra TLS bằng công cụ có thể quan sát

### 7.1. Kiểm tra listener và cấu hình broker

```bash
# Chỉ đọc, chạy trên node được cấp quyền CLI.
rabbitmq-diagnostics listeners

# Kiểm tra server runtime, cổng và các thông tin vận hành.
rabbitmq-diagnostics status

# Lệnh kiểm tra health khác chỉ xác nhận RabbitMQ app đang chạy.
rabbitmq-diagnostics check_running
```

Cần quan sát listener `amqp/ssl` hoặc TLS listener đúng cổng, không chỉ trông thấy `amqp`/5672. Với nhiều nodes, phải xác minh **tất cả endpoints trong load balancer pool**, không chỉ một node.

### 7.2. Kiểm tra certificate chain và hostname

```bash
# Chạy từ host mạng giống Shovel/Federation client tới broker remote.
openssl s_client \
  -connect broker-b.example.internal:5671 \
  -servername broker-b.example.internal \
  -verify_hostname broker-b.example.internal \
  -CAfile /etc/bridge/partner-ca.pem \
  -verify_return_error \
  </dev/null
```

Quan sát chain, `Verification: OK`/`Verify return code: 0 (ok)` và certificate SAN. Dùng timeout có giới hạn trong automation. `s_client` có thể vẫn chờ giao thức AMQP sau TLS handshake; đừng nhầm **TLS đã pass** với **AMQP login + publish đã pass**.

Kiểm tra certificate date/subject khi có file PEM:

```bash
openssl x509 -in /etc/bridge/partner-server.pem \
  -noout -dates -subject -issuer -ext subjectAltName

# Tránh in private key; chỉ xem chứng chỉ public.
```

### 7.3. Phân biệt lỗi

| Triệu chứng | Lớp lỗi | Điều cần kiểm tra |
| --- | --- | --- |
| TCP connection refused | Network/listener | DNS, firewall, host, port |
| `wrong version number` hoặc `unknown protocol` | TLS/client gửi sai giao thức/cổng | `amqp` tới 5671 hoặc `amqps` tới 5672 |
| `certificate verify failed` | Trust chain | CA, intermediate, expiry, truststore |
| `hostname mismatch` | Identity server | SAN vs hostname trong URI/SNI |
| `bad certificate`, `unknown ca` ở server | Client certificate/mTLS | Client cert/key, EKU, client CA |
| TLS handshake pass nhưng `PLAIN login refused` | AMQP authentication | Username/password, SASL/backend |
| Login pass nhưng `access to vhost refused` | Authorization | User permission entry trên vhost |
| `ACCESS_REFUSED` lúc publish/consume | Resource/topic authorization | `configure/write/read` hoặc topic permissions |
| Publish confirm nhưng không vào queue | Routing | Exchange/binding, mandatory returns |
| Shovel báo reconnect liên tục | Có thể TLS, auth, queue missing hoặc WAN | Plugin status + sanitized logs, client cert và broker alarms |

## 8. Java Client: TLS server verification bằng truststore

### 8.1. Cấu hình mẫu production-safe

Trong ứng dụng Java 17+ với `com.rabbitmq:amqp-client`:

```java
package example.multisystem;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

public final class VerifiedRabbitConnection {

    public static Connection connect() throws Exception {
        Path truststorePath = Path.of(
            System.getenv("RABBIT_TRUSTSTORE_PATH")
        );

        char[] truststorePassword =
            System.getenv("RABBIT_TRUSTSTORE_PASSWORD").toCharArray();

        KeyStore truststore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(truststorePath)) {
            truststore.load(in, truststorePassword);
        }

        TrustManagerFactory trustManagerFactory =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );
        trustManagerFactory.init(truststore);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(
            null, // Không có client cert ở ví dụ user/password này
            trustManagerFactory.getTrustManagers(),
            new SecureRandom()
        );

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("broker-b.example.internal");
        factory.setPort(5671);
        factory.setVirtualHost("/fulfillment");
        factory.setUsername(System.getenv("RABBIT_BRIDGE_USERNAME"));
        factory.setPassword(System.getenv("RABBIT_BRIDGE_PASSWORD"));

        factory.useSslProtocol(tls);
        factory.enableHostnameVerification();

        return factory.newConnection("fulfillment-bridge");
    }

    public static void main(String[] args) throws Exception {
        try (Connection connection = connect();
             Channel channel = connection.createChannel()) {
            // Passive check chỉ minh họa connectivity và quyền phù hợp.
            // Không tự khai báo queue nếu runtime identity không có configure.
            channel.queueDeclarePassive("fulfillment.events");
            System.out.println("TLS, AMQP authentication and queue check OK");
        }
    }
}
```

**Ý nghĩa bảo mật:**

- Truststore hạn chế các CA được client tin.
- `enableHostnameVerification()` xác minh tên DNS đã kết nối khớp certificate server.
- Username/password đi trong **TLS session**, không phải TCP plaintext.
- Không dùng `useTlsWithNoVerification()` hoặc trust-all `TrustManager` trong production.
- Không log `factory`/URI có credentials; không in `RABBIT_BRIDGE_PASSWORD` ra stdout.
- `queueDeclarePassive` là một AMQP operation thật; nó có thể bị chặn bởi quyền/protocol semantics. Nếu chỉ muốn đo TLS handshake, dùng `openssl` và không đòi quyền queue.

**Quản lý bí mật:** `System.getenv()` được dùng cho ví dụ đơn giản; trong hệ thống thật, prefer secret injection/credential provider có quản lý truy cập, rotation và chính sách không đưa secrets vào crash dumps. Giữ plaintext trong memory là rủi ro cần giảm, không có cách bảo mật tuyệt đối khi ứng dụng phải dùng credential.

### 8.2. Java mTLS và SASL EXTERNAL (phác thảo)

Nếu broker yêu cầu client certificate, bên Java phải có **KeyManager** nạp certificate + private key từ keystore. Có thể giữ username/password login qua TLS hoặc đổi sang `EXTERNAL` nếu server hỗ trợ.

```java
// Các biến trustManagers và trustStore được khởi tạo như ở ví dụ trên.
KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (var in = java.nio.file.Files.newInputStream(
        java.nio.file.Path.of("/run/secrets/bridge-client.p12"))) {
    clientKeyStore.load(in, clientKeyStorePassword);
}

var kmf = javax.net.ssl.KeyManagerFactory.getInstance(
    javax.net.ssl.KeyManagerFactory.getDefaultAlgorithm()
);
kmf.init(clientKeyStore, clientKeyStorePassword);

SSLContext tlsContext = SSLContext.getInstance("TLS");
tlsContext.init(
    kmf.getKeyManagers(),
    trustManagerFactory.getTrustManagers(),
    new java.security.SecureRandom()
);

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("broker-b.example.internal");
factory.setPort(5671);
factory.useSslProtocol(tlsContext);
factory.enableHostnameVerification();

// Chỉ khi broker bật RabbitMQ SSL auth plugin và EXTERNAL:
// factory.setSaslConfig(... EXTERNAL theo Java Client version).
// Nếu broker vẫn xác thực bằng user/password, giữ SASL PLAIN qua mTLS.
```

Đoạn là **phần bổ sung vào chương trình ở mục 8.1**, không phải class độc lập compile ngay. Với mTLS bắt buộc, key usage/EKU, CA và identity mapping phải khớp. Không cung cấp cùng client private key cho nhiều service không liên quan.

### 8.3. Kết nối tới nhiều broker không có nghĩa chỉ cần một truststore

Nếu app cần nối **Cluster A** và **Cluster B** có hai PKI khác nhau, hãy dùng connection factories và truststores/credentials độc lập nếu chính sách yêu cầu. Không thêm CA của mọi nhà cung cấp vào một truststore toàn cục chỉ để tiện nếu cần cách ly niềm tin.

```text
ConnectionFactory A:
  A hostnames + A truststore + svc-a-pub + vhost /shop

ConnectionFactory B:
  B hostnames + B truststore + svc-b-cons + vhost /fulfillment

Không chia sẻ password, client key hoặc quyền administrator.
```

## 9. Spring Boot / Spring AMQP: cấu hình TLS và secret injection

### 9.1. Ví dụ sử dụng truststore

```yaml
spring:
  rabbitmq:
    addresses: broker-a1.example.internal:5671,broker-a2.example.internal:5671
    virtual-host: /shop
    # Username/password được inject qua:
    # SPRING_RABBITMQ_USERNAME, SPRING_RABBITMQ_PASSWORD.
    ssl:
      enabled: true
      trust-store: file:/run/secrets/rabbit-truststore.p12
      trust-store-type: PKCS12
      # trust-store-password cấp qua:
      # SPRING_RABBITMQ_SSL_TRUST_STORE_PASSWORD
      validate-server-certificate: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Các thuộc tính trên áp dụng cho **RabbitMQ AMQP 0-9-1** (`spring.rabbitmq.*`). Với Spring Boot phiên bản mới, có thể sử dụng **SSL bundles** `spring.rabbitmq.ssl.bundle` để tách cấu hình TLS và reuse trust/key material. Nếu dùng AMQP 1.0 client, đường property là `spring.amqp.rabbitmq.*`, không tự nhầm với 0-9-1.

### 9.2. Nếu broker đòi mTLS

Bổ sung `key-store`/`key-store-password`/`key-store-type` hoặc SSL bundle có **client keypair**. Broker phải tin client CA, còn app phải tin server CA. Username/password hoặc EXTERNAL là một quyết định **khác**: Spring config không tự chuyển từ PLAIN sang EXTERNAL chỉ vì có keystore.

```yaml
spring:
  rabbitmq:
    ssl:
      enabled: true
      trust-store: file:/run/secrets/rabbit-truststore.p12
      trust-store-type: PKCS12
      key-store: file:/run/secrets/bridge-client.p12
      key-store-type: PKCS12
      verify-hostname: true
      validate-server-certificate: true
      # Secret-backed:
      # SPRING_RABBITMQ_SSL_TRUST_STORE_PASSWORD
      # SPRING_RABBITMQ_SSL_KEY_STORE_PASSWORD
```

**Không nên:** `spring.rabbitmq.ssl.validate-server-certificate=false` hoặc `spring.rabbitmq.ssl.verify-hostname=false` trong production. Hai cài đặt này biến TLS thành kênh được mã hóa nhưng không xác minh danh tính đối tác đáng tin cậy.

### 9.3. Nhiều hệ thống với Spring

Với hai RabbitMQ clusters, thông thường tạo **hai ConnectionFactory/CachingConnectionFactory instances** khác nhau, mỗi instance có riêng:

- Endpoints và vhost;
- Credentials + role;
- Truststore/client keystore hoặc SSL bundle;
- RabbitTemplate, listener container factory và topology owner;
- Publisher confirm/return callbacks và monitoring labels.

Không cố dùng một `spring.rabbitmq.addresses` để kết nối đồng thời hai **cluster độc lập** như một cluster duy nhất. Danh sách addresses dùng cho các nodes tương đương của **một cụm logic**, không tự route message giữa A và B.

### 9.4. Broker trust và application trust

Một Spring Boot app publish ở Cluster A và consume từ Cluster B là **hai kết nối** với hai broker; thư viện không tự xây **Federation/Shovel**. Nếu dùng app bridge làm trung gian, chính app chịu trách nhiệm consume/ack phía nguồn, publish/confirm phía đích, chuyển đổi schema, retry và idempotency. TLS chỉ bảo vệ hai hop, không chứng minh bridge xử lý đúng.

## 10. Federation: TLS là cấu hình outbound, không chỉ inbound

### 10.1. Ai chủ động mở kết nối?

Trong RabbitMQ Federation, **downstream cluster** khai báo một **upstream** và link tại downstream chủ động kết nối tới RabbitMQ upstream. Hai clusters vẫn độc lập về metadata, users, vhosts và quyền.

```mermaid
sequenceDiagram
    participant A as Cluster A / upstream
    participant F as Federation link tại B
    participant B as Cluster B / downstream
    F->>A: AMQPS: verify CA, SNI/SAN, authenticate
    A-->>F: Messages theo policy Federation
    F->>B: Forward tới downstream exchange/queue
    Note over A,B: Không phải một cluster Raft/Khepri chung
```

Một Federation link phải đồng thời có:

- Upstream `amqps://` URI đúng broker/vhost/port;
- CA trust bundle, client certificate/key nếu cấu hình/Erlang TLS yêu cầu;
- `verify=verify_peer` và `server_name_indication` với hostname certificate hợp lệ;
- Danh tính và quyền **remote upstream** đúng resource;
- Federation policy trên downstream áp dụng tới exchange/queue mong muốn;
- Monitoring link status, backlog và tình trạng auth/certificate expiration.

TLS listener `5671` trên Cluster B **không có nghĩa link outbound B → A tự bật TLS**.

### 10.2. Federation upstream URI

```text
# URI cấu trúc minh họa, không có credentials:
amqps://broker-a.example.internal:5671/%2Fshop
  ?cacertfile=/etc/rabbitmq/ca/a-ca.pem
  &certfile=/etc/rabbitmq/client/federation.pem
  &keyfile=/etc/rabbitmq/client/federation.key
  &verify=verify_peer
  &server_name_indication=broker-a.example.internal

# URI thực phải viết thành MỘT chuỗi và có cơ chế auth hợp lệ.
# Nếu không có userinfo hoặc EXTERNAL phù hợp, Erlang client có thể
# dùng user guest mặc định, thường không được phép kết nối remote.
```

| Thành phần | Đúng | Sai thường gặp |
| --- | --- | --- |
| `amqps` | TLS từ đầu đến cuối phiên TCP | Dùng `amqp` qua WAN và cho rằng broker tự STARTTLS |
| `%2Fshop` | Vhost `/shop` được percent-encode | Dùng `/shop` không đúng URI parsing |
| `cacertfile` | CA tin cậy và chain hợp lệ | Tin mọi CA/nhầm cert server leaf |
| `certfile` / `keyfile` | Cặp client cert/private key ở node chạy link | Mount file ở node khác, key không đọc được |
| `verify_peer` | Xác minh peer certificate | `verify_none` “để hết lỗi” |
| `server_name_indication` | Chỉ định hostname/SNI kiểm tra cert | Thiếu SAN/hostname mismatch |
| user/password hoặc EXTERNAL | Danh tính upstream riêng cho bridge | Để guest/guest, dùng administrator |
| `connection_timeout`/`heartbeat` | Hạn chế phiên lỗi/mất kết nối | Retry nhanh vô hạn hoặc không phát hiện đứt WAN |

### 10.3. Runtime parameters là cấu hình nhạy cảm

Upstream được khai báo ở downstream bằng runtime parameter loại `federation-upstream`; policy định nghĩa exchanges/queues áp dụng. Ví dụ **schema minh họa, đã che secret, không chạy trực tiếp**:

```json
{
  "uri": "amqps://BRIDGE_USER:REDACTED@broker-a.example.internal:5671/%2Fshop?cacertfile=/etc/rabbitmq/ca/a-ca.pem&certfile=/etc/rabbitmq/client/federation.pem&keyfile=/etc/rabbitmq/client/federation.key&verify=verify_peer&server_name_indication=broker-a.example.internal",
  "expires": 3600000
}
```

Lệnh cấu hình có dạng:

```bash
# MẪU THAO TÁC, KHÔNG đặt URI với password thật trực tiếp vào shell history:
# rabbitmqctl set_parameter -p /fulfillment \
#   federation-upstream upstream-orders '<SECURE_JSON>'

# Policy giới hạn exchange được federate:
# rabbitmqctl set_policy -p /fulfillment --apply-to exchanges \
#   federate-orders '^orders\.' \
#   '{"federation-upstream":"upstream-orders"}'
```

Chú ý: `federation-upstream` và policy thuộc **vhost phía downstream**. Khi dùng Management UI/HTTP API để thay đổi parameter, account provisioning cần management privileges phù hợp; credential runtime upstream **không cần được cấp administrator**.

### 10.4. Kiểm tra link không làm lộ URI

```bash
# Chỉ đọc; plugin rabbitmq_federation phải được bật:
rabbitmqctl federation_status

# Chỉ hiển thị các links đang down (nếu release hỗ trợ):
rabbitmqctl federation_status --only-down

rabbitmqctl list_policies -p /fulfillment
```

Tránh xuất nguyên `list_parameters` hoặc UI upstream details vào ticket/chat/log nếu chứa password URI. Link `running` là dấu hiệu transport/replication, **không chứng minh event đã được consumer downstream commit DB**.

## 11. Shovel: bảo vệ đồng thời source và destination

### 11.1. Shovel có hai AMQP connections độc lập

```mermaid
flowchart LR
    SRC["RabbitMQ A: source queue"] -->|"AMQPS + source user/read"| SH["Shovel bridge"]
    SH -->|"AMQPS + destination user/write"| DST["RabbitMQ B: destination"]
    SEC["Secret manager, CA, client keys"] -.->|"Mount tại mọi node có thể chạy link"| SH
```

Dynamic Shovel được lưu trong runtime parameters của hosting cluster và có thể chạy trên một trong nhiều nodes có plugin. Khi node giữ Shovel hỏng, plugin có thể chuyển link sang node khác. **Nếu node thay thế không có CA/client cert/key cùng đường dẫn, failover sẽ không kết nối được**, dù RabbitMQ clusters đều khỏe.

### 11.2. Cấu trúc Dynamic Shovel dùng predeclared topology

```json
{
  "src-protocol": "amqp091",
  "src-uri": "amqps://SRC_USER:REDACTED@broker-a.example.internal:5671/%2Fshop?cacertfile=/etc/bridge/ca-a.pem&certfile=/etc/bridge/source-client.pem&keyfile=/etc/bridge/source-client.key&verify=verify_peer&server_name_indication=broker-a.example.internal",
  "src-queue": "orders.events.out",
  "src-predeclared": true,
  "dest-protocol": "amqp091",
  "dest-uri": "amqps://DST_USER:REDACTED@broker-b.example.internal:5671/%2Ffulfillment?cacertfile=/etc/bridge/ca-b.pem&certfile=/etc/bridge/destination-client.pem&keyfile=/etc/bridge/destination-client.key&verify=verify_peer&server_name_indication=broker-b.example.internal",
  "dest-queue": "fulfillment.orders.in",
  "dest-predeclared": true,
  "ack-mode": "on-confirm",
  "reconnect-delay": 5
}
```

Đây là **mẫu đọc schema đã redact**, không phải bí mật có thể đem triển khai. Tài khoản, vhost, queue names và certificate paths phải thay theo môi trường, credential được cấp qua quy trình provisioning an toàn.

Lợi ích của `src-predeclared`/`dest-predeclared` khi được hỗ trợ: Shovel chờ queue đã provision thay vì tự tạo queue, tránh phải cấp `configure` cho bridge và tránh tạo nhầm classic queue khi đích đáng ra là quorum.

### 11.3. Shovel `ack-mode` liên quan trực tiếp tới mất/trùng message

| Mode | Khi nào source được ack? | Đánh đổi |
| --- | --- | --- |
| `on-confirm` (mặc định) | Destination broker đã xác nhận publish | An toàn hơn trước lỗi mạng/broker, nhưng **có thể duplicate** sau sự cố |
| `on-publish` | Shovel đã publish nhưng chưa có destination confirm | Nguy cơ mất message nếu destination chết trước khi ghi nhận |
| `no-ack` | Không đợi source acknowledgement | Nguy cơ mất message cao, không dùng cho dữ liệu quan trọng |

**TLS chỉ bảo vệ đường truyền, không đổi semantics `ack-mode`.**

```mermaid
sequenceDiagram
    participant A as Source RabbitMQ A
    participant S as Shovel
    participant B as Destination RabbitMQ B
    participant DB as Business DB
    A->>S: Deliver eventId=E-42
    S->>B: Publish qua AMQPS
    B-->>S: Publisher confirm
    Note over S: WAN lỗi trước khi source ack tới A
    A->>S: Redeliver E-42 sau reconnect
    S->>B: Publish E-42 lần nữa
    B->>DB: Dedupe bằng eventId / unique constraint
```

Khi đích đã commit nhưng source chưa nhận ack, Shovel có thể forward lại message. Consumer downstream phải **idempotent**, không giả định “TLS + on-confirm = exactly once”.

### 11.4. Không dùng permission quá rộng để plugin tự declare

Nếu dynamic Shovel không cấu hình predeclared và cần tự khai báo source/destination queue, account có thể cần thêm `configure`. Việc này dẫn tới:

- Bridge có thể tạo/xóa queue ngoài mong muốn nếu ACL quá rộng;
- Queue được tạo mặc định classic thay vì quorum/stream nếu không có arguments đúng;
- Xung đột `x-queue-type`, `durable` hoặc bindings gây `PRECONDITION_FAILED`;
- Vô tình tạo một đường gửi dữ liệu tới đích không được review.

Tốt hơn: **pre-provision topology** bằng identity CI/IaC riêng, kiểm chứng đúng queue types, DLX và bindings; account Shovel runtime chỉ có quyền thật sự dùng.

### 11.5. Kiểm tra Shovel status

```bash
# rabbitmq_shovel plugin phải được bật:
rabbitmqctl shovel_status --formatter=pretty_table

# Khi rabbitmq_shovel_management enabled:
# GET /api/shovels
# GET /api/shovels/{vhost-percent-encoded}
```

Phải kiểm tra **source messages, destination confirms, consumer progress và event IDs**, không chỉ link status. Một Shovel `running` vẫn có thể đẩy message vào một queue downstream không có consumer.

## 12. Nơi URI, password và private key có thể bị lộ

### 12.1. AMQP URI là một secret nếu có userinfo

```text
# KHÔNG bao giờ commit credential thực vào cấu hình tương tự:
amqps://bridge_reader:REDACTED@broker-a.example.internal:5671/%2Fshop
```

URI có thể lọt vào:

- CLI command arguments, shell history, process listing, pipeline logs;
- Federation/Shovel runtime parameters lưu trong cluster metadata;
- `rabbitmqctl list_parameters` hoặc Management HTTP API;
- Definitions JSON khi export/import;
- Static shovel `advanced.config`;
- Application configuration, stack traces, exception messages và debug logs;
- Ticket, screenshot, clipboard/chat, email và tài liệu hướng dẫn.

Đặt `amqps://` **không mã hóa secret đã nằm trong JSON/file hoặc in trên terminal**.

### 12.2. Percent-encode đúng ký tự đặc biệt

AMQP URI có dạng:

```text
amqps://<user>:<password>@<host>:5671/<vhost-uri-encoded>
```

Vhost `/shop` cần `%2Fshop`, còn username/password chứa `@`, `:`, `/`, `?`, `#`, `%` phải được percent-encode đúng. Nếu URI không encode đúng, lỗi có thể giống sai password hoặc access to vhost refused.

Không tự nối chuỗi URL từ input ngoài không tin cậy; sử dụng thư viện URI encoding chuẩn và kiểm tra resultant URI **mà không log password**.

### 12.3. Definitions export: runtime parameters không mặc nhiên được scrub

```text
definitions.json:
  users[]           -> password_hash (sensitive)
  permissions[]     -> thông tin ACL
  parameters[]      -> dynamic shovel src-uri/dest-uri
                    -> federation-upstream URI
  policies[]        -> cấu hình luồng dữ liệu
```

Bản export production phải được coi là **sensitive backup**. Khi chỉ cần topology chia sẻ qua Git/test, dùng transformation loại users/permissions/runtime parameters:

```bash
# rabbitmqadmin v2, không làm thay đổi broker:
rabbitmqadmin definitions export \
  --file ./topology-only.json \
  --transformations exclude_runtime_parameters,exclude_users,exclude_permissions
```

Transformation chỉ giảm rủi ro; vẫn phải rà soát JSON còn chứa hostname nội bộ, policy fields, endpoint, credentials trong phần không được transform không. Không import bản đã scrub rồi kỳ vọng Federation/Shovel tự có secret để hoạt động.

### 12.4. Phân loại secrets theo vai trò

| Secret / metadata | Nơi lưu phù hợp | Không làm |
| --- | --- | --- |
| AMQP source password | Secret manager, scope theo source account | Share với destination hoặc embed trong Git |
| AMQP destination password | Secret riêng, scope theo destination | Cấp administrator |
| Client private key PEM/P12 | Read-only mounted secret, file permission chặt | Chèn vào image layer hoặc ConfigMap công khai |
| CA certificate | Phân phối có bảo đảm integrity/rotation | Tin CA ngoài yêu cầu |
| Keystore password | Secret manager, hạn chế logs | Ghi trong `application.yml` |
| OAuth2 access token | Token ngắn hạn, controlled provider | Log vào URI, HTTP headers hoặc exception |
| Shovel/Federation runtime parameter | Quyền xem/sửa giới hạn, export scrub | Giả định tự động encrypted at rest |
| Definitions nguyên bản | Kho backup mã hóa, access/audit | Đưa nguyên file vào ticket/Git công khai |
| Certificate serial/fingerprint | Inventory/audit | Nhầm với private key hoặc bí mật không được phép chia sẻ |

RabbitMQ có cơ chế **configuration value encryption** cho một số config entries trong `rabbitmq.conf`/`advanced.config`. Không suy rằng mọi dynamic Shovel/Federation runtime parameter tự được mã hóa theo cơ chế đó. Decryption passphrase cũng là một secret riêng cần bảo vệ.

## 13. Quyền tối thiểu ở cả hai đầu kết nối

### 13.1. Tách identity theo việc thật sự làm

| Identity | Phạm vi | Quyền chính |
| --- | --- | --- |
| `bridge-source-reader` | Cluster A, vhost `/shop` | Chỉ consume/read source queue hoặc quyền Federation source phù hợp |
| `bridge-destination-writer` | Cluster B, vhost `/fulfillment` | Chỉ publish/write đúng exchange/queue đích |
| `bridge-configurator` | Hosting cluster management | Tạo/update link parameters/policies theo change approval |
| `ops-bridge-monitor` | Management UI/API | Xem trạng thái/metrics, không publish/consume |
| `platform-admin` | IAM/cluster admin | Cấp/revoke accounts, xử lý sự cố, không dùng làm bridge runtime |

**Federation** có thể cần internal queue/binding permissions riêng; ACL cần test theo đúng loại Federation exchange/queue và plugin release. **Shovel** có thể cần configure nếu không dùng predeclared topology.

### 13.2. Ví dụ ACL cho một Shovel predeclared

```bash
# Tại source RabbitMQ A:
rabbitmqctl set_permissions -p /shop bridge-source-reader \
  '^$' '^$' '^orders\.events\.out$'

# Tại destination RabbitMQ B (publish vào exchange đã có):
rabbitmqctl set_permissions -p /fulfillment bridge-destination-writer \
  '^$' '^fulfillment\.ingress$' '^$'
```

Đây là ACL tối thiểu **theo AMQP consume/publish thuần**, không nhất thiết đủ cho Shovel nếu `dest-queue` yêu cầu publish qua default exchange `amq.default` hoặc plugin cần declare/bind thêm. Khi `dest-queue`, phải kiểm tra chính xác quyền write exchange thực tế, không chỉ copy mẫu `fulfillment.ingress` một cách máy móc.

Cả source và destination nên có topic permissions nếu routing key cần bị giới hạn; broker không tự validate `tenantId` trong JSON payload.

### 13.3. Management tags không phải AMQP privileges

Tài khoản có tag `policymaker` có thể quản lý policies/runtime parameters trong phạm vi của nó; không có nghĩa nó có `write`/`read` trên mọi exchange/queue. Ngược lại, bridge account có thể read/write hợp lệ mà không được truy cập Management UI.

Đừng cấp tag `administrator` cho runtime bridge để chữa một lỗi `ACCESS_REFUSED`; hãy xác minh operation cụ thể, vhost và regex ACL.

## 14. TLS và broker reliability phải đi song hành

### 14.1. Những bước hoàn toàn độc lập

```text
1. TCP connect
2. TLS handshake + verify CA + hostname / client certificate
3. AMQP SASL authentication, vhost access
4. Resource/topic authorization
5. Exchange routing tới queue đích
6. Publisher confirms / mandatory returns
7. Consumer delivery, DB commit, acknowledgement
8. Business side effects / idempotency
```

Pass ở bước 2 **không bảo đảm** những bước 3–8. TLS bảo vệ confidentiality/integrity trên mạng, không bảo vệ broker khỏi xóa nhầm queue, mất quorum, consumer ack trước DB commit, hoặc duplicate publish sau timeout.

### 14.2. Khi connection mất trong lúc publish

Nếu destination broker đã commit message nhưng confirm không đến bridge vì mạng bị cắt, kết quả là **UNKNOWN**. Bridge có thể retry; nếu nguồn chưa ack, cũng có thể redeliver.

Cần:

1. Event ID ổn định qua retries (`eventId`/`messageId`);
2. `ack-mode=on-confirm` của Shovel nếu dữ liệu quan trọng;
3. Retry/backoff/jitter, giới hạn tải và tránh reconnect storm;
4. Destination quorum queue/stream khi SLA cần replication;
5. Idempotent consumer/transactional inbox ở destination DB;
6. Outbox/inbox nếu ứng dụng còn side effects cần phục hồi;
7. DLQ/quy trình reprocessing với audit và security controls.

### 14.3. Mã hóa trong transit khác mã hóa at rest

Message đã đi qua TLS nhưng:

- Có thể nằm plaintext trong RabbitMQ disk, DLQ, logs hoặc consumer DB;
- Có thể chứa PII, secrets, tokens nếu producer gửi thiếu kiểm soát;
- Có thể được forward sang nhiều hệ thống có retention khác nhau;
- Được backup/snapshot theo chính sách storage riêng.

Với dữ liệu nhạy cảm cao, cân nhắc **application-level encryption/signing** kèm key lifecycle và key separation. Khi message được chuyển tới đối tác, TLS chỉ xác thực **hop endpoint**, không chứng minh toàn bộ downstream xử lý dữ liệu đúng chính sách.

## 15. Xoay vòng certificate, CA và credentials

### 15.1. Hai loại vòng đời khác nhau

| Đối tượng | Khi thay đổi | Hệ quả |
| --- | --- | --- |
| Server TLS cert/key | Expiry, rotate, compromise | Client trust CA/SAN phải hợp lệ |
| Client mTLS cert/key | Expiry/revoke | Broker phải tin client CA, mapping EXTERNAL đúng nếu dùng |
| CA trust bundle | Thay root/intermediate | Có thể làm đồng thời nhiều links mất kết nối |
| RabbitMQ account password | Phân kỳ hoặc compromise | New connections cần credential mới, existing may survive |
| OAuth2 token | Hết hạn/revoke | Refresh/re-authenticate và permissions mapping |
| Shovel/Federation URI | Cập nhật endpoint/secret | Runtime parameter có thể lưu giá trị nhạy cảm |
| Proxy TLS certificate | Thay ở ingress/LB | SAN phải khớp hostname client thật |
| Secret mount trên node | Pod/VM replacement | Mọi node chạy bridge cần file mới |

### 15.2. Runbook rotation có overlap

1. **Kiểm kê** toàn bộ endpoints, certificates, SANs, CA chains, Shovel/Federation hosting nodes, Java/Spring apps.
2. **Chuẩn bị** cert/key mới với đúng EKUs và hạn dùng, private key lưu trong secret store.
3. **Thêm trust CA mới** vào client truststores cùng CA cũ trong cửa sổ chuyển tiếp nếu PKI cho phép.
4. **Rotate server cert** trên từng RabbitMQ node/proxy theo rolling change; xác minh handshake qua endpoint thực.
5. **Rotate client cert/key** ở Java/Spring và **mọi node có thể chạy Shovel/Federation**.
6. **Reconnect có kiểm soát** để dùng cert/credential mới, không mặc định connection hiện tại tự chuyển TLS identity.
7. **Monitor** links, publisher confirms/returns, consumer ack, outbox/DLQ/backlog, duplicate-skipped.
8. **Rotate user/password** từng source/destination độc lập nếu cần, không thay mọi biến số cùng lúc.
9. **Thu hồi CA/cert cũ** sau khi tất cả endpoints đã chuyển; đóng outstanding connections nếu compromise.
10. **Ghi audit** cert serial/fingerprint, thời điểm, scope, metric pass/fail và rollback plan.

### 15.3. RabbitMQ TLS PEM cache

Erlang TLS runtime có thể cache PEM certificate và key. RabbitMQ có hướng dẫn clear cache sau khi thay file:

```bash
# Chỉ chạy theo change window đã phê duyệt trên node đích:
rabbitmqctl eval 'ssl:clear_pem_cache().'
```

Không coi lệnh này là “rotate hoàn tất”; phải thử TLS handshake mới, kiểm tra SAN, permissions và cân nhắc reconnect Shovel/Federation/Java clients để sử dụng certificate mới. Việc clear cache không làm các TCP connections hiện tại tự renegotiate certificate.

### 15.4. Rotation không đồng nghĩa revoke connections cũ tức thời

Đổi password nội bộ/IdP hoặc thay file client key **không nhất thiết cắt các session đã authenticated**. Khi có nghi ngờ lộ credential:

- Xác định phạm vi vhost/resource/management tags của identity đó;
- Revoke hoặc disable account/token/cert theo policy;
- Đóng connections hiện hữu liên quan nếu cần chặn ngay;
- Cấp identity/secret mới hạn quyền hơn;
- Đối soát event bất thường, queue reads/purges, publisher giả, policy changes;
- Lưu audit bảo mật nhưng không giữ plaintext secret trong ticket.

## 16. Observability để chứng minh kết nối còn an toàn

| Chỉ số | Công cụ | Tín hiệu |
| --- | --- | --- |
| Cert expiry theo SAN/serial | PKI monitoring | Sắp hết hạn, cần rotation trước SLA |
| TLS handshake failures | Broker/proxy/client logs | Sai CA, SAN, client cert, protocol |
| Authn/authz failures | RabbitMQ/IdP | Secret hết hạn, user revoke, scope thiếu |
| Federation link status | `federation_status` / UI | Link up/down, retry |
| Shovel link status | `shovel_status` / API | Link chuyển message |
| Source queue age/Ready/Unacked | Broker A metrics | Backlog do WAN/bridge |
| Destination queue + DLQ | Broker B metrics | Đích xử lý và lỗi nghiệp vụ |
| Publisher confirms/returns | Bridge/Java/Spring | Đích broker nhận/routing |
| Duplicate skipped | Consumer DB/inbox | Retry/redelivery được chống trùng |
| Secret access audits | Secret manager | Identity bất thường đọc credentials |
| Definitions exports | CI/management audit | Rủi ro phát tán runtime parameters |

Log an toàn chỉ nên có `host`, `vhost`, danh tính alias, số lần retry và certificate fingerprint (nếu chính sách cho phép), không in URI có userinfo, raw JWT, message body PII hay client private key.

```text
INFO bridge.name=orders-to-fulfillment src=broker-a dst=broker-b tls=true
INFO bridge.eventId=E-550 destinationConfirmed=true sourceAckSent=true
WARN bridge.tls_failure dst=broker-b reason=HOSTNAME_MISMATCH
WARN bridge.auth_failure dst=broker-b identity=bridge-dst reason=ACCESS_REFUSED
WARN bridge.retry eventId=E-551 count=3 backoffMs=5000
```

Đây là **log minh họa**, không phải nguyên văn RabbitMQ logs.

## 17. Ma trận kiểm thử security và data safety

| Test | Cấu hình / fault injection | Kết quả mong muốn |
| --- | --- | --- |
| T01 | CA/SAN đúng, credentials hợp lệ | TLS + AMQP login pass |
| T02 | CA không tin cậy | TLS fail, không fallback plaintext |
| T03 | CA đúng, SAN hostname sai | Hostname verification fail |
| T04 | Server cert hết hạn | TLS fail |
| T05 | Client cert hết hạn, broker yêu cầu mTLS | TLS fail |
| T06 | Client key không khớp cert | TLS fail |
| T07 | Server yêu cầu client cert, client không có | TLS fail |
| T08 | Server không tin client CA | TLS fail |
| T09 | `amqps` nối cổng plaintext | Protocol mismatch |
| T10 | `amqp` nối cổng TLS | Protocol mismatch |
| T11 | TLS-only policy nhưng port 5672 còn mở | Security validation fail |
| T12 | LB certificate không khớp SNI | TLS fail |
| T13 | Source password sai | Shovel/Federation không login |
| T14 | Vhost URI encode sai | Vhost/login fail |
| T15 | Source account thiếu `read` | AMQP ACCESS_REFUSED |
| T16 | Destination account thiếu `write` | AMQP ACCESS_REFUSED |
| T17 | Topic permission cấm routing key | Publish bị từ chối |
| T18 | Remote URI không có credentials/auth | `guest` restriction hoặc auth fail |
| T19 | OAuth token sai audience/issuer | Token validation fail |
| T20 | Monitor không có `read` | Không được consume dù thấy UI |
| T21 | Export definitions có runtime parameters | Secret scanner phát hiện / export scrub |
| T22 | Node Shovel failover thiếu CA/key | Link fail có alert, không âm thầm đổi verify_none |
| T23 | Server cert rotation có trust overlap | Reconnect pass |
| T24 | User password cũ sau rotation | New connection bị từ chối |
| T25 | Shovel `on-confirm` gặp WAN drop sau dest confirm | Có thể duplicate nhưng DB side effect đúng một lần |
| T26 | Shovel `on-publish` mất WAN trước destination confirm | Test chứng minh data-loss risk |
| T27 | Broker B nhận message nhưng binding sai | Mandatory return/route validation phát hiện |
| T28 | WAN downtime nhiều phút | Source backlog/disk alerts, reconnect có backoff |
| T29 | TLS termination tại proxy nhưng plaintext phía sau | Security threat review phát hiện |
| T30 | Event đúng RabbitMQ identity nhưng sai tenantId | Application business authz chặn |

**Không thực hiện certificate-failure hoặc MITM tests trên production**. Sử dụng RabbitMQ test clusters/certificates riêng và assertions có timeout hữu hạn.

## 18. Bài lab A — Java/Spring kết nối AMQPS tới remote cluster

1. Dựng hai RabbitMQ brokers test A/B, cùng vhosts và topology riêng.
2. Mỗi broker có server certificate đúng SAN; Java/Spring có truststore đúng CA.
3. Kiểm tra listeners với `rabbitmq-diagnostics listeners`.
4. Chạy `openssl s_client` với `-verify_hostname` và `-CAfile`.
5. Dùng Java Client với `SSLContext`, `enableHostnameVerification`, user/password có quyền tối thiểu.
6. Dùng Spring Boot `spring.rabbitmq.ssl.*` và secret injection; test publish confirm/return/consumer ack.
7. Đổi CA trong truststore thành sai, TLS phải fail.
8. Kết nối qua hostname không có trong SAN, TLS phải fail.
9. Thử account thiếu `read` hoặc `write`, TLS pass nhưng AMQP operation fail.
10. Ghi kết quả theo lớp TCP/TLS/Auth/Routing/Business, không ghi raw secrets.

**Tiêu chí đạt:** biết TLS server verification không đồng nghĩa RabbitMQ resource authorization.

## 19. Bài lab B — Dynamic Shovel giữa hai hệ thống

1. Provision source queue và destination queue/exchange bằng identity riêng.
2. Tạo `bridge-source-reader` và `bridge-destination-writer`.
3. Cấu hình AMQPS source/destination URIs có CA, client cert/key và SNI phù hợp.
4. Đảm bảo mọi hosting nodes có files và quyền đọc cần thiết.
5. Cấu hình `src-predeclared`/`dest-predeclared` và `ack-mode=on-confirm`.
6. Kiểm tra `rabbitmqctl shovel_status` và event IDs ở đích.
7. Tạm ngắt WAN, quan sát reconnect và source backlog.
8. Khôi phục WAN, đối soát tất cả event IDs và DB idempotency.
9. Giả lập confirm/ack race để thấy duplicate nhưng không double business effect.
10. Thử export definitions và tạo bản scrub không có URI credentials.

**Tiêu chí đạt:** bảo vệ **cả hai TLS legs** và xử lý replay an toàn.

## 20. Bài lab C — Federation và quản trị quyền

1. Bật Federation plugin trong Cluster B test.
2. Provision upstream URI tới Cluster A với `amqps`, CA, `verify_peer`, SNI.
3. Apply policy tới **chỉ** các exchanges/queues cần federation.
4. Xem `rabbitmqctl federation_status`, test link up và data flow.
5. Thử wrong vhost, wrong password, wrong CA và wrong SAN; mỗi lỗi phải được phân loại.
6. Thử `bridge-configurator` có management scope phù hợp và runtime account không có tag admin.
7. Thử revoke một identity và xác minh connection mới thất bại.
8. Test phục hồi/reconnect và queue state trước/sau.
9. Kiểm tra không có secret bị lộ trong exported definitions/CI logs.

**Tiêu chí đạt:** tách thành công danh tính **người tạo link** với danh tính **link dùng để kết nối remote**.

## 21. Bài lab D — Rotation certificate và credential có kiểm soát

1. Chuẩn bị CA/cert mới với SAN đúng.
2. Cập nhật truststores để có overlap CA cũ/mới trong giai đoạn chuyển.
3. Rotate server certificate trên node hoặc proxy từng bước, xác minh TLS handshake.
4. Rotate client cert/private key trên **mọi node** có thể chạy bridge.
5. Reconnect có kiểm soát; theo dõi Shovel/Federation link status.
6. Rotate nguồn/đích credentials độc lập nếu có user/password.
7. Kiểm tra New connection dùng password cũ bị từ chối.
8. Đối soát messages, publisher confirms/returns, consumer ack và event IDs.
9. Thu hồi cert/CA cũ khi hết dùng; test lại negative connections.
10. Đưa phần phát hiện cert expiry vào monitoring.

**Tiêu chí đạt:** không có bước nào phải tắt peer/hostname verification để hệ thống chạy.

## 22. Troubleshooting theo tầng lỗi

| Triệu chứng | Lớp/nguyên nhân | Xử lý |
| --- | --- | --- |
| TCP connection refused | DNS/firewall/listener | Kiểm tra cổng và host đúng |
| `certificate verify failed` | CA/chain | Phân phối CA đúng và intermediate |
| `hostname mismatch` | SAN/SNI | Phát cert đúng hoặc sửa DNS, không tắt verification |
| `bad certificate` ở server | mTLS client cert/key | Kiểm tra client CA, EKU, key, hạn dùng |
| Wrong TLS version | Cổng/scheme/client cipher | Đối chiếu AMQP vs AMQPS và runtime |
| TLS pass, login fail | User/password/token/SASL | Kiểm tra backend/secret, không cấp admin |
| Vhost access denied | `%2Fshop` hoặc permission | Kiểm tra URI encoding và vhost rights |
| Resource ACCESS_REFUSED | `configure/write/read` / topic | Xác định operation và regex |
| Link status down sau failover | CA/client key không có trên node mới | Provision files trên mọi hosting nodes |
| Shovel up nhưng đích không có message | Routing, exchange/queue, bindings | Mandatory returns, queue state |
| `on-confirm` gặp duplicate | Source ack thất lạc sau dest commit | Dedupe theo eventId |
| `on-publish` gặp mất message | Source ack quá sớm | Chọn `on-confirm` theo SLA |
| URI secret lộ trong definitions | Runtime parameter export | Thu hồi/rotate, scrub, audit |
| Existing connections vẫn chạy sau password change | Session cũ chưa bị đóng | Close/reconnect theo runbook |
| Cert rotation chỉ hỏng một node | PEM cache, secret mounts, SAN/CA khác | Kiểm tra từng endpoint và cache |
| Broker B bị full disk sau WAN outage | Backlog/capacity | Alarm, throttle, retry/backoff |
| TLS proxy terminate rồi chuyển plaintext | Trust boundary không an toàn | Reencrypt hoặc quản lý mạng phù hợp |

## 23. Checklist trước production

- [ ] Trust boundaries, đầu nguồn/đích và chủ thể mở kết nối được vẽ rõ.
- [ ] Mọi hop AMQP qua WAN dùng AMQPS hoặc bảo vệ tương đương đã được thẩm định.
- [ ] Cả CA chain và hostname/SAN được xác minh, SNI đúng.
- [ ] Không có `verify_none` hoặc trust-all TLS trong production.
- [ ] Cả source và dest Shovel URIs có cấu hình TLS/auth phù hợp.
- [ ] Federation upstream URI dùng TLS, có policy giới hạn và scope chính xác.
- [ ] Client certificate/private key và CA files có trên mọi node có thể chạy plugin.
- [ ] Secrets từ Secret Manager; file keys được mount an toàn, permissions hạn chế.
- [ ] Runtime parameters/definitions exports được coi là dữ liệu nhạy cảm, scrub khi chia sẻ.
- [ ] URI percent encoding đúng, không in userinfo/password/token ở log và shell history.
- [ ] Accounts source/destination tách biệt, least privilege theo vhost/resource/topic.
- [ ] Không dùng admin identity để chạy bridge.
- [ ] Mọi plugin/lệnh được áp dụng theo đúng RabbitMQ version.
- [ ] Java Client dùng SSLContext với truststore, `enableHostnameVerification`.
- [ ] Spring Boot dùng `ssl.enabled`, `trust-store`/`bundle`, verify-hostname.
- [ ] Nếu mTLS, `EXTERNAL` và identity mapping là quyết định riêng có test.
- [ ] OAuth2 token đúng issuer/audience/scopes và có refresh/reconnect plan.
- [ ] Shovel `ack-mode=on-confirm` khi cần dữ liệu an toàn.
- [ ] Publisher confirms/returns, consumer acks, DLQ, outbox, idempotency được kiểm thử.
- [ ] Monitoring có cert expiry, handshake errors, link state, backlog, disk alarms.
- [ ] Có negative tests cho CA/SAN/credentials/vhost/permission sai.
- [ ] Rotation có trust overlap, từng node endpoint test và rollback plan.
- [ ] Mỗi event ID được đối soát sau WAN outage/bridge failover.

## 24. Câu hỏi tự kiểm tra

1. **TLS có thay thế user/password và resource permissions không?** — Không.
2. **Vì sao `verify_peer` chưa đủ nếu không kiểm tra hostname?** — Cert hợp lệ nhưng có thể sai host.
3. **`amqps` thường dùng cổng nào?** — 5671, có thể cấu hình khác.
4. **AMQP 0-9-1 có STARTTLS để nâng cấp từ `amqp` không?** — Không.
5. **SNI có tác dụng gì?** — Giúp định danh hostname/server certificate đúng trong TLS handshake.
6. **Bật mTLS trên server có tự bật SASL EXTERNAL không?** — Không.
7. **Client cert có tự cấp quyền publish/consume không?** — Không.
8. **Shovel có bao nhiêu outbound legs?** — Hai: source và destination.
9. **Tại sao cần certs trên mọi node hosting Shovel?** — Link có thể failover sang node khác.
10. **Vhost `/shop` trong AMQP URI encode thế nào?** — `%2Fshop`.
11. **Uri không userinfo có thể dùng user nào?** — Guest nếu không có cơ chế khác, thường bị giới hạn loopback.
12. **Federation upstream được khai báo ở đâu?** — Downstream cluster runtime parameters.
13. **Management tag có thay quyền AMQP resource không?** — Không.
14. **`on-confirm` khác `on-publish` thế nào?** — Chờ destination confirm rồi mới ack source.
15. **`on-confirm` có exactly-once không?** — Không; có thể duplicate sau network failure.
16. **Dynamic Shovel URI có thể lộ ở đâu?** — Runtime parameters, definitions export, logs/CLI.
17. **Làm sao export topology không mang runtime secrets?** — `exclude_runtime_parameters` và review JSON.
18. **Đổi password có tự ngắt mọi connection cũ?** — Không chắc; cần xử lý session.
19. **Trong Java bật TLS mà không hostname verification nguy hiểm gì?** — Có thể tin server sai danh tính.
20. **Spring Boot `spring.rabbitmq.addresses` có kết nối đồng thời hai clusters độc lập không?** — Không phải bridge đa cluster tự động.
21. **TLS proxy terminate rồi backend plaintext có thật sự end-to-end?** — Không.
22. **Khi source backlog tăng vì WAN đứt, nên làm gì?** — Backoff, capacity/alerts, điều phối replay/idempotency.
23. **Tại sao TLS handshake pass không chứng minh dữ liệu đã tới consumer?** — Còn authz, routing, confirms, ack, DB commit.
24. **Sau certificate rotation cần kiểm tra gì?** — Trust chain, SAN, links, connections, end-to-end messages.
25. **Khi lộ runtime parameter có password, chỉ xóa JSON backup là đủ không?** — Không; phải rotate/revoke credentials, kiểm tra logs/audit và impact.

## 25. Kết luận

**Bảo vệ RabbitMQ liên hệ thống là bảo vệ từng trust boundary**, không chỉ chuyển cổng `5672` sang `5671`. Mỗi kết nối phải có TLS peer verification, hostname/SAN, tài khoản/vhost/resource permissions đúng và quản lý secrets riêng. Federation và Shovel tạo các outbound AMQP connections với TLS URI parameters, thường lưu thông tin endpoints/credentials trong runtime parameters có thể đi theo definitions exports.

Thiết kế an toàn kết hợp **AMQPS, verify_peer, hostname verification, least privilege, Secret Manager, certificate rotation**, đồng thời dùng **publisher confirms, consumer ack, retry, DLQ, outbox và idempotency** cho tính tin cậy dữ liệu. Khi có lỗi, chẩn đoán theo thứ tự **TCP → TLS → authentication → authorization → routing → message processing**, không tắt verification hay cấp administrator để “cho chạy”.

## Tài liệu tham khảo

- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): AMQPS, TLS verification, mTLS, Java TLS và certificate rotation.
- [RabbitMQ — TLS Troubleshooting](https://www.rabbitmq.com/docs/troubleshooting-ssl): phân biệt lỗi TLS, CA, handshake và server setup.
- [RabbitMQ — URI Specification](https://www.rabbitmq.com/docs/uri-spec): `amqp`/`amqps` và percent-encoding.
- [RabbitMQ — URI Query Parameters](https://www.rabbitmq.com/docs/uri-query-parameters): `cacertfile`, `certfile`, `keyfile`, `verify`, SNI của Erlang client.
- [RabbitMQ — Federation](https://www.rabbitmq.com/docs/federation): upstream, TLS links, policies, status.
- [RabbitMQ — Federation Reference](https://www.rabbitmq.com/docs/federation-reference): upstream parameters và link semantics.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): source/destination URIs và HA/failover.
- [RabbitMQ — Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): runtime parameters, predeclared topology, ack-mode, status.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): user, vhost, resource/topic permissions.
- [RabbitMQ — OAuth2 Authentication](https://www.rabbitmq.com/docs/oauth2): JWT issuer/audience/scopes và auth backend.
- [RabbitMQ — Definitions Export/Import](https://www.rabbitmq.com/docs/definitions): runtime parameter export và transformations.
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure): configuration value encryption và secrets handling.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): ConnectionFactory, TLS, hostname verification.
- [Spring Boot — AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ 0-9-1 settings, SSL bundles, clients.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.ssl.*` and publisher confirms/returns.


