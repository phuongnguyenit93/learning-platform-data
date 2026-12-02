# Kiểm tra quyền, hết hạn chứng chỉ và nhật ký truy cập

Một ứng dụng Java hoặc Spring Boot sử dụng RabbitMQ có thể hoạt động bình thường trong nhiều tháng, sau đó không kết nối được khi **chứng chỉ TLS hết hạn**, bị từ chối khi service account đổi quyền hoặc không thể xác định nguồn gốc của hàng loạt kết nối bất thường. Những sự cố này không được giải quyết bằng việc tăng số consumer, retry vô hạn hay bật `configure/write/read=.*` cho mọi tài khoản.

Để quản trị an toàn, cần kiểm tra đồng thời **ba mặt**: quyền của tài khoản trên đúng **virtual host và tài nguyên**, hiệu lực của **chứng chỉ X.509/CA/truststore** ở tất cả các điểm TLS và **nhật ký xác thực/từ chối truy cập/kết nối** để điều tra. Chúng liên quan nhưng không thay thế nhau: TLS handshake thành công không có nghĩa tài khoản được consume queue; ngược lại, user có quyền read vẫn không kết nối được nếu client không tin server certificate.

Bài thuộc chương **Bảo mật** trong module RabbitMQ: trao đổi thông điệp bất đồng bộ qua exchange, queue, binding và routing bằng Java hoặc Spring AMQP, bảo vệ publisher confirms, consumer acknowledgements, retry, DLQ, quorum queue và vận hành cluster. Ví dụ sử dụng RabbitMQ AMQP 0-9-1 cùng Spring Boot 3.5/Java 17+. Những lệnh thay đổi quyền, chứng chỉ và cấu hình chỉ thực hiện trên môi trường **test riêng**; production cần change review và kế hoạch rollback.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt authentication, vhost authorization, resource permissions và Management tags; đọc quyền `configure/write/read`.
2. Tìm nguyên nhân `403 ACCESS_REFUSED` trong các lệnh `basic.publish`, `basic.consume`, `queue.declare`, `queue.bind`; phân biệt lỗi 403 với 404/406.
3. Kiểm tra `notBefore/notAfter`, Subject Alternative Name (SAN), issuer, chain, CA, private key và client certificate.
4. Dùng `openssl x509`, `openssl s_client`, `rabbitmq-diagnostics certificates` và `check_certificate_expiration`.
5. Thiết lập theo dõi hạn chứng chỉ bằng CLI/HTTP health endpoint và lập quy trình rotate trên nhiều node.
6. Thu thập log RabbitMQ từ stdout, file hoặc SIEM để tra authentication/authorization/TLS failures.
7. Hiểu **RabbitMQ không mặc định log từng lần publish, deliver, consumer ACK**; thiết kế audit nghiệp vụ riêng.
8. Kiểm chứng ALLOW/DENY, gia hạn TLS và truy vết kết nối bằng tình huống thực hành an toàn.

## 2. Mô hình ba lớp và ranh giới trách nhiệm

```mermaid
flowchart TD
    A["Java / Spring Boot"] --> T{"TLS: chain, hạn, SAN, trust"}
    T -->|"Fail"| TL["TLS alert / SSLHandshakeException"]
    T -->|"Pass"| I{"Authentication: user/token/certificate"}
    I -->|"Fail"| AL["Login refused log"]
    I -->|"Pass"| V{"Có permission tại vhost?"}
    V -->|"Fail"| VL["Vhost access refused"]
    V -->|"Pass"| P{"configure/write/read đúng tên tài nguyên?"}
    P -->|"Fail"| PL["403 ACCESS_REFUSED channel"]
    P -->|"Pass"| M["Thao tác AMQP được phép"]
    M --> D["Publisher confirm / consumer ACK / business outcome"]
```

| Kiểm tra | Câu hỏi | Bằng chứng | Giới hạn |
|---|---|---|---|
| TLS | Client có thực sự tin server, và server có yêu cầu tin client cert? | OpenSSL, diagnostics, TLS logs | Không xác minh quyền vhost |
| Authentication | Tài khoản là ai và credential còn hợp lệ? | Auth logs, attempts metrics | Không xác nhận mọi AMQP operation |
| Authorization | User được đọc/ghi/khai báo resource nào trong vhost? | `list_permissions`, broker 403 logs | Không chứng minh message đã được route |
| Messaging | Publish được broker chấp nhận, consume/commit đúng chưa? | Confirms/returns, ACK, queue metrics, app DB | Không thay thế kiểm toán TLS và ACL |

**Đừng lấy việc cổng 5671 mở hoặc `RabbitTemplate.send()` không ném exception để kết luận bảo mật và giao hàng đều tốt.** Phải kiểm tra từng lớp bằng phép thử tương ứng.

## 3. Inventory trước khi kiểm tra

Lập danh sách:

| Đối tượng | Cần ghi nhận | Rủi ro nếu bỏ sót |
|---|---|---|
| Vhost | `orders-prod`, `billing-prod` | Quyền chỉ có hiệu lực trong từng vhost |
| Users | Publisher, consumer, provisioning, monitoring | Dùng chung credentials gây khó truy trách nhiệm |
| Nodes | `rabbit@mq-a`, `rabbit@mq-b`, `rabbit@mq-c` | Một node có certificate cũ có thể gây lỗi ngẫu nhiên |
| TLS endpoints | AMQPS, Management HTTPS, proxy/LB, inter-node, mTLS clients | Chứng chỉ khác nhau, hết hạn tại thời điểm khác |
| PKI | Leaf, intermediate, root, truststore, SAN | Có certificate còn hạn nhưng chain hoặc DNS sai |
| Log sinks | File, stdout, container logs, SIEM | Không thấy log không có nghĩa không có lỗi |
| Owners | App, platform, PKI, security team | Không ai phụ trách rotate/revoke khi incident |

Một load balancer có thể trình certificate của nó thay vì certificate từ RabbitMQ node. Muốn kiểm tra đầy đủ phải kết nối **đúng DNS/cổng mà ứng dụng dùng** và kiểm tra certificate trên **từng broker node**. Một lệnh chạy ở node A không đại diện cho toàn cluster.

## 4. Đọc permissions theo user và vhost

RabbitMQ kiểm tra **user + vhost** trước khi kiểm tra từng thao tác. Tài khoản có username/password đúng vẫn có thể bị từ chối nếu không có permission entry ở vhost mà client yêu cầu.

Các lệnh kiểm tra **không làm thay đổi dữ liệu**:

```bash
rabbitmqctl list_users
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p orders-prod
rabbitmqctl list_user_permissions orders-publisher
rabbitmqctl list_user_permissions orders-consumer
rabbitmqctl list_topic_permissions -p orders-prod
rabbitmqctl list_user_topic_permissions orders-publisher
```

`list_permissions` liệt kê `user / configure / write / read`. Đây là ba **regular expressions so với tên exchange/queue**, không phải các bộ lọc body hay routing key. Ví dụ:

```text
user=orders-publisher   vhost=orders-prod
configure = ^$
write     = ^orders[.]events$
read      = ^$

user=orders-consumer    vhost=orders-prod
configure = ^$
write     = ^$
read      = ^orders[.]created[.]q$
```

`^$` không khớp tên resource thông thường (coi như không có quyền). `[.]` khớp dấu chấm thật; `.*` khớp gần như mọi tên resource. Không dùng `^orders.*` nếu chỉ muốn `orders.` vì dấu chấm trần là wildcard và có thể mở quyền cho tên khác.

### Bảng đối chiếu AMQP 0-9-1

| Thao tác | Quyền cần kiểm tra | Tài nguyên |
|---|---|---|
| `basic.publish` | **write** | Exchange được publish |
| `basic.consume` / `basic.get` | **read** | Queue được consume |
| `queue.declare` / `queue.delete` | **configure** | Queue đích |
| `exchange.declare` / `exchange.delete` | **configure** | Exchange đích |
| `queue.bind` | **write + read** | Write queue đích, read exchange nguồn |
| `exchange.bind` | **write + read** | Write exchange đích, read exchange nguồn |
| `queue.purge` | **read** | Queue được purge |
| Khai báo queue có DLX | **configure + read + write** | Configure/read queue; write dead-letter exchange |

**Điểm cần thuộc:** `queue.bind("orders.created.q","orders.events","created")` cần **write trên queue `orders.created.q`** và **read trên exchange `orders.events`**; đây không phải cùng bộ quyền với publisher.

**Quyền read không tương đương read-only vô hại.** Vì `queue.purge` dùng read queue, tài khoản consumer bị lộ credential có thể làm mất backlog. Tách credentials, khóa truy cập mạng và chỉ cấp read đúng queue.

### Default exchange và topic permission

`basic.publish("", "orders.created.q", ...)` dùng **default exchange**, tên ACL thường được RabbitMQ kiểm tra là `amq.default`. Quyền write trên `orders.events` **không** tự mở quyền publish qua default exchange.

Resource ACL khớp **tên exchange**, không tự giới hạn routing key. Với **topic exchange** có thể cấu hình thêm `set_topic_permissions` để giới hạn routing key; đừng copy topic binding pattern `orders.#` thành regex ACL rồi mong cùng semantics.

## 5. Điều tra 403, 404, 406 và lỗi đăng nhập

| Triệu chứng/log | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `PLAIN login refused` | Password sai hoặc auth backend từ chối | Credentials/secret rotation, backend |
| `access to vhost refused` | User chưa được cấp quyền trong vhost | `list_user_permissions`, vhost trong URI |
| `403 ACCESS_REFUSED` khi publish | Thiếu write exchange | Tên exchange, default exchange, regex |
| `403` khi consume | Thiếu read queue | Tên queue và user thực tế |
| `403` khi declare | Thiếu configure hoặc quyền phụ thuộc DLX | RabbitAdmin, queue/exchange owner |
| `403` khi bind | Thiếu write queue đích/read exchange nguồn | Hai nguồn quyền riêng |
| `404 NOT_FOUND` | Queue/exchange không tồn tại | Provision topology và đúng vhost |
| `406 PRECONDITION_FAILED` | Queue đã có nhưng properties/x-args không tương đương | Sửa declaration contract/migration |
| `SSLHandshakeException` | Trust, chain, SAN, hết hạn, TLS version | Xử lý TLS trước ACL |

Khi nhận 403 sau khi mở connection, broker thường **đóng channel đang thực hiện lệnh**. Dùng channel mới để kiểm tra ca tiếp theo, không gửi lệnh liên tục trên channel đã đóng rồi đổ lỗi cho ACL.

**Không sửa 403 bằng cách cấp cả ba regex `.*`.** Đọc rõ operation, user, vhost, resource và quyền thực sự cần.

### Authorization cache

RabbitMQ có thể cache các phép kiểm tra quyền theo connection/channel hoặc backend. `clear_permissions` không đảm bảo cắt ngay các kết nối đã mở. Khi kiểm thử quyền mới, tạo **connection mới**. Khi cần thu hồi khẩn vì lộ credential, dùng quy trình revoke account/đóng connections/rotate secrets có kiểm soát; xóa user sẽ đóng các connections của user đó.

## 6. TLS X.509: thời hạn chỉ là một điều kiện

| Thành phần | Điều cần kiểm tra |
|---|---|
| `notBefore` và `notAfter` | Cert đã có hiệu lực chưa; còn bao lâu đến hạn |
| Subject và SAN | DNS/IP của endpoint có nằm trong SAN đúng cách |
| Issuer và trust chain | Intermediate/root CA có được tin cậy |
| EKU/Key Usage | Cert dùng đúng vai trò TLS server/client |
| Cert ↔ private key | Public key trong cert khớp private key; khóa được bảo vệ |
| Clock | Máy client/server đồng bộ UTC/NTP |
| Certificate bundle | Không giữ CA hết hạn hoặc chain thiếu |
| TLS termination | RabbitMQ, ingress/LB hay reverse proxy trình chứng chỉ |

Một chứng chỉ có `notAfter` năm sau nhưng SAN không chứa `mq.example.internal` **vẫn không hợp lệ với endpoint đó**. Một cert còn hạn nhưng client không tin CA cũng không đủ. Tuyệt đối không tắt hostname/chain verification trong production để che lỗi.

### Mỗi certificate cần inventory riêng

Bao gồm **server leaf certificate** trên listener AMQPS (thường 5671), **Management HTTPS**, **mTLS client certificate**, **inter-node TLS**, **Federation/Shovel**, **load balancer TLS termination**, và **CA/truststore trong Java**. Quorum queue, classic queue và stream đều có thể bị ngưng phục vụ nếu client không qua được TLS; lựa chọn loại queue không sửa được lỗi PKI.

## 7. Kiểm tra certificate trên disk bằng OpenSSL

```bash
openssl x509 -in /etc/rabbitmq/certs/server.crt \
  -noout -subject -issuer -dates -serial -fingerprint -sha256

openssl x509 -in /etc/rabbitmq/certs/server.crt \
  -noout -ext subjectAltName

# Check cert còn hiệu lực ÍT NHẤT 30 ngày tiếp theo.
openssl x509 -in /etc/rabbitmq/certs/server.crt \
  -noout -checkend 2592000
```

`2592000` giây tương đương 30 ngày. Với `-checkend N`, exit **0** nếu cert không hết hạn trong cửa sổ N giây; nonzero nếu cert sắp hết hạn/đã hết hạn hoặc lỗi đọc file. Đừng diễn giải **mọi** nonzero là lỗi thời hạn mà không kiểm tra stderr.

Với CA hoặc intermediate:

```bash
openssl x509 -in /etc/rabbitmq/certs/intermediate-ca.pem \
  -noout -subject -issuer -dates
```

Nếu file chứa **nhiều PEM certificate**, `openssl x509 -in bundle.pem` thông thường chỉ đọc **một cert**; phải duyệt toàn bộ bundle bằng công cụ PKI phù hợp. Không đưa private key hoặc mật khẩu vào log.

### Kiểm tra cặp certificate/private key

Đội PKI có thể so hash của public key trích ra từ cert và key **trong môi trường có quyền**:

```bash
openssl x509 -in server.crt -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in server.key -pubout -outform DER \
  | openssl dgst -sha256
```

Hai hash cần giống nhau. Lệnh thứ hai đọc **private key**, nên chỉ chạy trên máy có quyền phù hợp, không bật shell trace hoặc gửi output mang secret.

## 8. Kiểm tra certificate endpoint đang thật sự phục vụ

Certificate mới trên disk **chưa chắc đã được TLS listener sử dụng**, và endpoint qua load balancer có thể mang certificate khác broker node.

```bash
openssl s_client \
  -connect mq.example.internal:5671 \
  -servername mq.example.internal \
  -verify_hostname mq.example.internal \
  -CAfile /etc/ssl/certs/rabbitmq-ca.pem \
  -verify_return_error \
  -showcerts </dev/null
```

Các tham số quan trọng:

- `-servername` gửi **SNI**; `-verify_hostname` đối chiếu hostname với cert.
- `-CAfile` đặt CA đáng tin, không tắt kiểm tra peer.
- `-verify_return_error` làm lỗi chain verification hiển thị rõ.
- `-showcerts` in chain server trình; cần kiểm tra certificate và CA thực sự mà **client production** tin.

Kết quả kỳ vọng có `Verify return code: 0 (ok)` và SAN phù hợp. Chỉ thấy `CONNECTED` nghĩa là TCP có kết nối, **chưa chứng minh TLS verification hoặc AMQP authorization**.

```bash
# Xem hạn leaf cert hiện được endpoint trình ra.
openssl s_client \
  -connect mq.example.internal:5671 \
  -servername mq.example.internal \
  -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
```

Pipeline trên thường đọc **leaf cert đầu tiên**, không đánh giá toàn chain; cần kết hợp với kiểm tra `-CAfile/-verify_hostname` và broker certificate inventory. Nếu endpoint TLS là ingress, lệnh xem cert của ingress.

| Lỗi | Gợi ý nguyên nhân | Không nên làm |
|---|---|---|
| `certificate has expired` | Leaf/chain hết hạn | Tắt xác minh certificate |
| `certificate is not yet valid` | `notBefore` hoặc clock sai | Tự chỉnh thời gian hệ thống tùy tiện |
| `unable to get local issuer certificate` | CA/intermediate thiếu hoặc sai | Trust tất cả certificate |
| `hostname mismatch` | SAN không có DNS/IP dùng kết nối | Tắt hostname verification |
| `unknown ca` | Một phía không tin CA của peer | Copy CA tùy tiện không kiểm chứng |
| `handshake_failure` | Có thể do TLS version/cipher/cert/EKU | Quy hết thành password sai |

## 9. RabbitMQ diagnostics: chứng chỉ sắp hết hạn

RabbitMQ có lệnh kiểm tra trực tiếp các TLS listeners của node:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics certificates

# Fail nếu certificate thuộc TLS listener sắp hết hạn
# trong 6 tuần tiếp theo theo cơ chế health check.
rabbitmq-diagnostics check_certificate_expiration \
  --unit weeks --within 6
```

Chạy **từng node** trong cluster:

```bash
rabbitmq-diagnostics -n rabbit@mq-a check_certificate_expiration \
  --unit days --within 30
rabbitmq-diagnostics -n rabbit@mq-b check_certificate_expiration \
  --unit days --within 30
rabbitmq-diagnostics -n rabbit@mq-c check_certificate_expiration \
  --unit days --within 30
```

Node names ở trên chỉ minh họa; dùng `--longnames` nếu cluster cấu hình long Erlang node names. CLI cần quyền/cookie phù hợp. **Giới hạn:** diagnostics kiểm tra certificate mà node RabbitMQ biết; không bao quát certificate của load balancer, Java client hoặc API gateway bên ngoài, và không thay kiểm tra SAN/chain từ phía client.

## 10. HTTP health check và chứng cứ từ Monitoring API

RabbitMQ Management HTTP API cung cấp:

```text
GET /api/health/checks/certificate-expiration/{within}/{unit}
GET /api/health/checks/port-listener/{port}
GET /api/health/checks/protocol-listener/{protocols}
```

Ví dụ giám sát cửa sổ 30 ngày:

```bash
# RMQ_MGMT_URL là URL HTTPS của node, ví dụ
# https://mq-a.example.internal:15671.
# Curl sẽ hỏi password thay vì ghi literal secret trong command.
curl --fail-with-body \
  --cacert /etc/ssl/certs/rabbitmq-management-ca.pem \
  --user "monitoring-user" \
  "${RMQ_MGMT_URL}/api/health/checks/certificate-expiration/30/days"
```

API certificate expiration kiểm tra **tất cả certificate trong PEM bundles** cho TLS-enabled listeners trên node, gồm leaf/intermediate/CA. Thông thường trả **HTTP 200** khi đạt hoặc **HTTP 503** khi health check không đạt; valid units gồm `days`, `weeks`, `months`, `years`. Một CA cũ đã hết hạn nhưng còn nằm trong bundle có thể làm check fail: cần đánh giá và làm sạch bundle, **không bỏ qua cảnh báo mù quáng**.

`port-listener/5671` hoặc `protocol-listener/amqps` chỉ chứng minh listener còn tồn tại, **không chứng minh certificate, hostname hay auth hợp lệ**. Health check chạy trên một node **không** khẳng định mọi node và TLS terminator đều an toàn.

## 11. Lập lịch cảnh báo và quản trị vòng đời chứng chỉ

Mỗi certificate cần một bản ghi inventory: **issuer, serial, SAN, notAfter, endpoint, node, file/secret location, owner, renewal mechanism và last verified time**. Đừng lưu duy nhất trường "RabbitMQ certificate expires on..." vì mTLS clients, load balancer và inter-node connections có thể dùng chứng chỉ khác.

Một ví dụ chính sách cảnh báo:

| Cửa sổ | Mức cảnh báo minh họa | Việc cần làm |
|---|---|---|
| Trước hạn 45 ngày | Early warning | Giao ticket cho PKI/owner, kiểm tra CA/trust |
| Trước hạn 30 ngày | Warning | Cấp cert mới, kiểm thử staging, xếp lịch rotate |
| Trước hạn 14 ngày | Critical nếu chưa rotate | Phê duyệt thay đổi, bảo đảm rollback |
| Trước hạn 7 ngày | Escalation | Ưu tiên rollout an toàn, monitor từng node |
| Đã hết hạn / handshake fail | Incident | Cô lập lỗi, khôi phục dịch vụ, đối soát message |

Đây là **chính sách vận hành tham khảo**, không phải các mốc mà RabbitMQ tự đặt. Nếu certificate chỉ có lifetime vài ngày, tự động gia hạn phải bắt đầu trước hạn theo **tỷ lệ tuổi thọ** thay vì chờ mốc 30 ngày.

Alert nên phân biệt:

- **Expiry check không thể chạy** do node/network/credential vấn đề.
- **Expiry check chạy và fail** do certificate trong cửa sổ cảnh báo.
- **TLS handshake fail** do SAN/trust/EKU dù certificate còn hạn.
- **Certificate trên disk đã đổi nhưng endpoint vẫn trình cert cũ**.
- **Nhiều authentication failures** sau rotate user secret hoặc mTLS client certificate.

### Metrics và nhãn

Theo dõi ổn định theo `cluster`, `node`, `endpoint` và `certificate_role`. Có thể lưu serial/issuer trong ticket hoặc inventory, nhưng cân nhắc không dùng một số lượng certificate serial thay đổi liên tục làm nhãn metric có cardinality cao.

## 12. Gia hạn chứng chỉ: thay file chưa chắc listener đã đổi

RabbitMQ/Erlang TLS có cơ chế cache PEM certificate/private key. Theo hướng dẫn RabbitMQ, thay server certificate cần:

1. Thay **certificate**, **private key** và CA bundle liên quan tại đường dẫn đã cấu hình.
2. **Xóa TLS PEM cache trên node** hoặc thực hiện cơ chế reload tương ứng.
3. Mở **kết nối TLS mới** để kiểm tra chứng chỉ listener đang thực sự trình.

Thao tác xóa cache (chỉ người quản trị, đúng target node):

```bash
rabbitmqctl -n rabbit@mq-a eval 'ssl:clear_pem_cache().'
```

Lệnh này **không phát hành certificate**, không tự sửa private key và **không cưỡng chế mọi kết nối AMQP đã mở phải handshake lại**. Với node chạy trên Kubernetes, thao tác reload có thể được quản lý qua operator/rolling rollout thay vì shell thủ công; phải theo runbook của nền tảng triển khai.

```mermaid
flowchart TD
    A["Inventory node / LB / client certs"] --> B["Phát hành cert: SAN/EKU/chain đúng"]
    B --> C["Staging test: OpenSSL + Java TLS"]
    C --> D["Thay node đầu, kiểm tra file permissions"]
    D --> E["Clear PEM cache / reload phù hợp"]
    E --> F{"Handshake mới + diagnostics + app canary OK?"}
    F -->|Không| R["Giữ node ngoài LB, điều tra/rollback"]
    F -->|Có| G["Thực hiện từng node tiếp theo"]
    G --> H["Kiểm tra LB và mọi endpoint"]
    H --> I["Quan sát TLS/auth errors, queue lag, confirms"]
```

### Checklist trước và sau rotation

**Trước rotation:** kiểm tra SAN, issuer, EKU, chain, notBefore/notAfter, khớp private key, quyền file và CA mà Java clients tin; xem có node quorum-critical hoặc cần giữ availability; lưu certificate bundle cũ ở vị trí an toàn để rollback nếu còn hợp lệ.

**Trong rotation:** thay từng node, xác minh cert đang phục vụ sau khi clear cache, mở connection thật qua đúng host. Tránh thay tất cả các node cùng lúc khiến mất quorum queue/stream availability hoặc tạo reconnect storm.

**Sau rotation:** xác nhận từng node, LB/ingress và client mTLS; kiểm tra certificate serial/expiry, `SSLHandshakeException`, authentication failures, publisher confirm latency, queue Ready/Unacked và việc consumer phục hồi.

**Đổi CA cần pha chuyển tiếp.** Đầu tiên phân phối CA mới tới **client truststores**, sau đó đổi server certificate, cuối cùng mới gỡ CA cũ khi không còn client phụ thuộc. Nếu đổi root CA trước khi client tin CA mới, toàn bộ connection mới có thể thất bại.

## 13. Spring Boot: kiểm tra SSL từ phía Java client

Với Spring Boot 3.5 và `spring-boot-starter-amqp` (AMQP 0-9-1), cấu hình có xác thực server:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:mq.example.internal}
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:orders-prod}
    ssl:
      enabled: true
      trust-store: file:/run/secrets/rabbitmq-truststore.p12
      trust-store-type: PKCS12
      trust-store-password: ${RABBITMQ_TRUSTSTORE_PASSWORD}
      validate-server-certificate: true
      verify-hostname: true
    dynamic: false
```

Spring Boot 3.5 hỗ trợ `spring.rabbitmq.ssl.validate-server-certificate` và `ssl.verify-hostname`. **Không chuyển chúng thành `false` để sửa lỗi cấu hình chứng chỉ**. Với Spring Boot 4.x, starter/properties có thể khác; kiểm tra đúng major version của ứng dụng.

### Tạo truststore từ CA certificate đã xác minh

```bash
# Keytool hỏi password tương tác; không hard-code secret.
keytool -importcert \
  -alias rabbitmq-ca \
  -file rabbitmq-ca.crt \
  -keystore rabbitmq-truststore.p12 \
  -storetype PKCS12
```

Truststore chứa CA được tin, **khác** keystore chứa private key/client certificate dùng cho mTLS. Mật khẩu truststore **khác** password đăng nhập RabbitMQ. Không commit keystore/secret thật vào repository.

Nếu broker yêu cầu mTLS, client cần keystore/truststore và broker cần cấu hình `ssl_options.verify=verify_peer`, `ssl_options.fail_if_no_peer_cert=true`, CA tin client. Nếu dùng chứng chỉ làm danh tính đăng nhập, cấu hình cơ chế EXTERNAL và identity mapping đúng; **mTLS thành công không tự cấp permissions vhost**.

### Java Client: kết nối TLS và kiểm tra hostname

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

// JVM đã được cấu hình CA truststore phù hợp,
// hoặc app cung cấp SSLContext có TrustManager xác minh CA.
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("mq.example.internal");
factory.setPort(5671);
factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
factory.setVirtualHost("orders-prod");
factory.useSslProtocol();
factory.enableHostnameVerification();

try (Connection connection = factory.newConnection("rabbitmq-security-check")) {
    System.out.println("TLS and AMQP connection established");
}
```

`useSslProtocol()` **không tự nạp** một file truststore tùy ý trên disk; phải cấu hình JVM trust anchors hoặc cấp `SSLContext` riêng. `newConnection()` thành công chỉ xác nhận TLS/authentication/vhost, **chưa chứng minh** user có write/read trên từng queue/exchange.

### Tách account topology khỏi runtime

Nếu Spring ứng dụng dùng `RabbitAdmin` tự khai báo exchanges, queues, bindings, việc dùng consumer-only account thường gây `403 ACCESS_REFUSED` lúc startup. `spring.rabbitmq.dynamic=false` ngăn auto-create `AmqpAdmin` mặc định của Boot; không vô hiệu một `RabbitAdmin` tự khai báo thủ công. Runtime consumer chỉ read queue đã provision, runtime publisher chỉ write exchange được giao; provisioning có account riêng, quyền cấu hình giới hạn.

## 14. Nhật ký truy cập RabbitMQ: ghi gì và không ghi gì?

RabbitMQ logs nhiều sự kiện về connection và lỗi truy cập:

| Sự kiện | Log tiêu biểu | Ý nghĩa |
|---|---|---|
| TCP connection gửi dữ liệu | Accepting AMQP connection | IP/cổng phía nguồn và node đích |
| Authentication thành công | User authenticated, access to vhost granted | Danh tính và vhost mở thành công |
| Password sai | `PLAIN login refused` | Lỗi authentication/backend |
| Không có quyền vào vhost | `access to vhost ... refused` | Lỗi authorization tại connection |
| Thiếu quyền tài nguyên | `operation queue.declare ... access_refused` | Channel bị từ chối theo regex |
| TLS handshake fail | TLS alert/handshake logs | Chain, SAN, CA, client cert, TLS version |
| Connection đóng clean/abrupt | Close logs | Phân biệt deploy và sự cố mạng |
| Channel error | 404/406/403 theo resource | Thiếu topology, conflict hay thiếu quyền |

**Giới hạn quan trọng:** RabbitMQ **không mặc định log từng lần** publish, route, deliver, consumer ACK, unroutable message hay consumer registration/cancelation vì các event này có thể ở tốc độ rất cao. Phần lớn lỗi đáng chú ý vẫn được log, nhưng broker logs **không phải audit ledger đầy đủ của mọi message**. Cần application logs, business DB/outbox và metrics khi muốn kiểm toán từng event.

Ví dụ **minh họa**, không phải log từ môi trường thật:

```text
INFO accepting AMQP connection <conn> (192.0.2.30:52000 -> 192.0.2.10:5671)
INFO user 'orders-consumer' authenticated and granted access to vhost 'orders-prod'
ERROR operation queue.declare caused a channel exception access_refused:
      access to queue 'orders.created.q' in vhost 'orders-prod'
      refused for user 'orders-consumer'
INFO closing AMQP connection <conn>
```

Khi điều tra, ghi cả **timestamp UTC, node, Erlang PID/connection name, IP nguồn, user, vhost, operation, resource, reply-code**. Wording/severity có thể khác giữa phiên bản, không dựa hoàn toàn vào grep một chuỗi cụ thể.

## 15. Nơi lấy log: stdout, file và SIEM

RabbitMQ có thể log ra file, stdout/stderr và syslog. Cần xác định nguồn thực tế:

```bash
# Vị trí file log (nếu node có file logging).
rabbitmq-diagnostics -q log_location

# Đọc 300 dòng cuối khi broker dùng file logging.
rabbitmq-diagnostics log_tail -N 300

# Stream log từ file (Ctrl+C để dừng).
rabbitmq-diagnostics log_tail_stream

# Container được cấu hình output ra stdout/stderr.
docker logs --since 10m rabbitmq-security-lab

# Hệ thống Linux systemd, nếu unit tên rabbitmq-server.
journalctl -u rabbitmq-server --since "30 minutes ago"
```

**`log_tail`/`log_tail_stream` cần file log**; nếu chỉ có console logging, chúng có thể lỗi `enoent`. Trên container/Kubernetes, dùng cơ chế log collector/platform cho stdout/stderr thay vì đoán một đường dẫn `/var/log/...`.

Ví dụ `rabbitmq.conf` cho console JSON:

```ini
log.console = true
log.console.level = info
log.console.formatter = json
log.file = false
```

Nếu dùng `RABBITMQ_LOGS=-`, biến môi trường có thể **override** các tùy chọn logging từ `rabbitmq.conf`. Phải đọc effective runtime configuration, không chỉ file mẫu.

```bash
# Lọc gợi ý trên container test, không thay thế đọc ngữ cảnh log.
docker logs --since 30m rabbitmq-security-lab 2>&1 \
  | grep -Ei 'access_refused|login refused|authentication|vhost|TLS|handshake|certificate'

# Tăng log level tạm thời khi cần (chỉ môi trường/đợt điều tra được duyệt).
rabbitmqctl set_log_level debug

# Trả lại mức thường dùng ngay sau điều tra.
rabbitmqctl set_log_level info
```

Đừng bật debug vô thời hạn trên production để cố "bắt mọi message": tốn tài nguyên, tăng rủi ro lộ metadata và vẫn không phải một audit ledger đủ chặt.

## 16. Xác thực thất bại: Management API và metrics

RabbitMQ hỗ trợ thống kê số authentication attempts theo node:

```text
GET /api/auth/attempts/{node}
GET /api/auth/attempts/{node}/source
```

Endpoint thứ hai chia theo địa chỉ nguồn/username **khi source tracking được bật**. Cần thận trọng vì theo dõi nhiều IP/user có thể gây **high-cardinality** và memory overhead. Không mặc định bật chi tiết theo nguồn lâu dài trong cluster production có lượng người dùng/IP không bị giới hạn.

Prometheus plugin có các counters như:

```text
rabbitmq_auth_attempts_total{protocol="amqp091"}
rabbitmq_auth_attempts_succeeded_total{protocol="amqp091"}
rabbitmq_auth_attempts_failed_total{protocol="amqp091"}
```

Tên metric/exposure tùy RabbitMQ version và plugin settings. **Auth attempt metrics không đếm mọi lần kiểm tra quyền tài nguyên**. Để theo dõi lỗi permission `403`, thu thập broker logs và canary tests, kết hợp số reconnect/queue lag để xác định ảnh hưởng.

### Chọn alert có khả năng hành động

| Alert | Nguồn | Hướng xử lý |
|---|---|---|
| Certificate gần hết hạn | `check_certificate_expiration`, HTTP health | Giao ticket PKI, rotate theo runbook |
| TLS handshake lỗi tăng | Broker/Java logs | So cert serial, CA, SAN, mTLS |
| Authentication failures tăng | Counter theo node/protocol | Kiểm tra secret, auth backend, nguồn bất thường |
| Authorization denials | `access_refused` log | Xác định operation/user/vhost/resource, ACL drift |
| Permission regex mở rộng | IaC diff, `list_permissions` | Review/revoke least-privilege |
| Reconnect storm/backlog | App logs, queue metrics | Kiểm tra broker/PKI và khả năng phục hồi consumer |

Một ngưỡng cụ thể phải dựa trên baseline và SLA, không đặt giá trị chung bất kể quy mô.

## 17. Audit trail có thể đối soát và bảo vệ dữ liệu

**Broker logs ≠ business audit.** Nếu cần biết đơn hàng đã gửi/nhận/được xử lý chính xác thế nào, phải xây chứng cứ ở ứng dụng:

| Bằng chứng | Nơi lưu | Ý nghĩa |
|---|---|---|
| Connection/auth/403/TLS errors | Broker logs/SIEM | Truy vết identity, hành vi bị từ chối |
| `eventId`/`messageId`/trace ID | Publisher/application logs | Liên kết các bước của một message |
| Transactional outbox row | Publisher DB | Có ý định phát event sau transaction nghiệp vụ |
| Publisher confirms/returns | Publisher telemetry/outbox status | Broker chấp nhận publish; không chứng minh consumer xử lý |
| Consumer inbox/processed-event | Consumer DB | Chống side effect lặp do redelivery |
| Consumer ACK sau commit | Consumer/broker state | Settle delivery, không thay business transaction |
| Domain audit entry | Business DB/audit service | Outcome nghiệp vụ, người/tác vụ và thời điểm |

Giữ audit logs với UTC timestamps, correlation, integrity/retention policy, quyền truy cập thấp nhất và quy trình kiểm toán thay đổi ACL/cert/user. Không ghi password, token, private key, full URI chứa credentials hoặc toàn bộ body chứa PII/thông tin thanh toán.

Khi cần stream log đến dịch vụ riêng, RabbitMQ có thể forward logs đến system topic exchange `amq.rabbitmq.log` nếu bật `log.exchange=true`. Tính năng này **mặc định tắt**, cần queue/binding và quyền phù hợp; nó đưa **các log entries**, không biến RabbitMQ thành event store của từng publish/ACK.

## 18. Lab A: kiểm tra quyền và truy vết nhật ký từ chối

Khởi chạy RabbitMQ **dùng riêng** để kiểm thử ACL. Môi trường này **chưa bật TLS**, do đó kiểm tra chứng chỉ sẽ được thực hành riêng ở Lab B. Bind các cổng Docker vào loopback để hạn chế vô tình mở dịch vụ ra mạng:

```bash
docker run -d --name rabbitmq-security-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=lab_operator \
  -e RABBITMQ_DEFAULT_PASS=local_lab_password_only \
  rabbitmq:4-management

docker exec rabbitmq-security-lab rabbitmqctl add_vhost audit-lab

# Admin demo cần quyền trên vhost vừa tạo.
docker exec rabbitmq-security-lab rabbitmqctl set_permissions \
  -p audit-lab lab_operator '.*' '.*' '.*'
```

`local_lab_password_only` là mật khẩu minh họa yếu cho container **không có dữ liệu thật**; không dùng cho production. Để lab có quyền hẹp hơn, tạo account bằng password prompt tương tác:

```bash
docker exec -it rabbitmq-security-lab rabbitmqctl add_user audit_consumer

docker exec rabbitmq-security-lab rabbitmqctl set_permissions \
  -p audit-lab audit_consumer \
  '^$' '^$' '^audit[.]events[.]q$'

docker exec rabbitmq-security-lab rabbitmqctl list_permissions -p audit-lab
docker exec rabbitmq-security-lab \
  rabbitmqctl list_user_permissions audit_consumer
```

**Topology thử nghiệm:** tài khoản `lab_operator` tạo exchange `audit.events` kiểu direct, queue `audit.events.q` và binding routing key `audit.created`. Dùng Management UI trên `http://127.0.0.1:15672` hoặc chương trình provisioning với account operator.

### Ma trận kiểm tra ALLOW/DENY

| Tài khoản | AMQP operation | Kỳ vọng | Giải thích |
|---|---|---|---|
| `audit_consumer` | `basic.consume("audit.events.q")` | ALLOW | Có read queue |
| `audit_consumer` | `basic.get("audit.events.q")` | ALLOW | Có read queue |
| `audit_consumer` | Active `queue.declare("audit.events.q")` | **DENY 403** | Không có configure queue |
| `audit_consumer` | `basic.publish("audit.events",...)` | **DENY 403** | Không có write exchange |
| `audit_consumer` | `queue.bind(...)` | **DENY 403** | Thiếu write queue và read exchange nguồn |
| `lab_operator` | Provision exchanges, queue, binding | ALLOW | Có đủ rights trong vhost |
| User không được cấp quyền vào `audit-lab` | Open connection tới `audit-lab` | DENY | Vhost authorization |

**Dùng một channel riêng cho mỗi negative case** vì lỗi `403 ACCESS_REFUSED` có thể đóng channel. Kiểm tra nested exception và reply code, không coi mọi `IOException` là chứng minh ACL.

### Probe Java: một thao tác cố ý bị từ chối

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import java.util.Map;

ConnectionFactory f = new ConnectionFactory();
f.setHost("localhost");
f.setPort(5672);
f.setVirtualHost("audit-lab");
f.setUsername("audit_consumer");
f.setPassword(System.getenv("AUDIT_CONSUMER_PASSWORD"));

try (Connection c = f.newConnection();
     Channel ch = c.createChannel()) {
    // User READ-only -> active declare cần CONFIGURE nên sẽ bị 403.
    ch.queueDeclare("audit.events.q", true, false, false, Map.of());
    throw new AssertionError("Unexpected permission for queue.declare");
} catch (IOException error) {
    // Test thực: kiểm tra ShutdownSignalException và reply-code 403
    // trong cause chain; không bắt bừa bất kỳ IOException nào.
    System.out.println("Inspect broker reply code and logs: "
            + error.getClass().getSimpleName());
}
```

**Giới hạn:** đoạn này minh họa nguồn lỗi, không phải assertion đầy đủ. Trong integration test, duyệt cause chain tới `ShutdownSignalException` và response `AMQP.Channel.Close.getReplyCode()`, chỉ PASS nếu bằng **403 ACCESS_REFUSED** với resource thích hợp.

Sau ca kiểm tra, đọc log:

```bash
docker logs --since 5m rabbitmq-security-lab 2>&1 \
  | grep -Ei 'access_refused|channel error|audit.events.q|audit_consumer'
```

Ghi lại **timestamp, user, vhost, operation, queue/exchange và reply code**. Trên production, lọc/mask địa chỉ/identity theo chính sách dữ liệu nhưng không xóa bằng chứng cần điều tra.

### Test lỗi authentication

Dùng password **sai** một lần trên broker test với `audit_consumer`, rồi kiểm tra authentication failure log và attempts metrics. Không gửi hàng nghìn request sai để tạo "attack simulation" trên broker chia sẻ; điều đó có thể làm tăng log và gây áp lực lên auth backend.

## 19. Lab B: chứng chỉ TLS và kiểm thử gia hạn

Container Lab A chỉ expose AMQP plaintext ở `5672`; **không dùng nó để kết luận gì về certificate expiry**. Muốn thực hành TLS, cần một broker test khác được cấu hình listener `5671` với cert/key/CA do môi trường test cấp.

Ví dụ `rabbitmq.conf` cho server TLS (đường dẫn phải trùng file đã mount/cấp quyền đọc):

```ini
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/certs/ca.pem
ssl_options.certfile = /etc/rabbitmq/certs/server.crt
ssl_options.keyfile = /etc/rabbitmq/certs/server.key

ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false
```

Với `fail_if_no_peer_cert=false`, client **không bắt buộc** trình client certificate; password-based authentication vẫn có thể chạy trên TLS. Nếu yêu cầu **mTLS**, dùng `fail_if_no_peer_cert=true` và cài client certificate hợp lệ; nếu dùng certificate để **đăng nhập**, cần EXTERNAL authentication mechanism/identity mapping riêng. Không suy luận có mTLS chỉ vì broker bật TLS.

### Kịch bản có thể kiểm chứng

1. Dùng PKI test cấp certificate với SAN `mq-test.example.internal`, `notAfter` sắp tới nhưng vẫn còn hiệu lực.
2. Khởi động broker TLS, xác minh `rabbitmq-diagnostics listeners` thấy cổng 5671.
3. Dùng `openssl s_client -connect ... -verify_hostname ... -CAfile ... -verify_return_error`; xác nhận verify code 0.
4. Dùng `rabbitmq-diagnostics check_certificate_expiration --unit days --within 30`; xem check FAIL khi certificate nằm trong cửa sổ cảnh báo.
5. Cấp certificate mới hợp lệ và thay cert/key trên disk; clear cache bằng `ssl:clear_pem_cache().`.
6. **Mở connection TLS mới**, so serial/notAfter của cert được trình ra; không chỉ đọc file đã ghi.
7. Chạy Spring Boot/Java Client với hostname verification bật; xác minh user được phép publish/consume đúng tài nguyên.
8. Xem logs/metrics sau rotation, chứng minh không có đợt tăng handshake failures/reconnect bất thường.

**Thử nghiệm phải cách ly** khỏi payment/order thật; không đưa chứng chỉ hết hạn, private key hoặc password production vào kho mã nguồn, CI logs hay bài lab.

## 20. Kịch bản tổng hợp: TLS hợp lệ nhưng vẫn bị 403

Giả sử sau gia hạn, ứng dụng chạy:

```text
TLS handshake:
  OK: certificate trong hạn, chain trusted, SAN đúng
SASL authentication:
  OK: user orders-consumer
Vhost opening:
  OK: orders-prod
Spring RabbitAdmin:
  FAIL: queue.declare orders.created.q -> 403 ACCESS_REFUSED
```

**Nguyên nhân không phải certificate.** Runtime consumer có read queue nhưng `RabbitAdmin` gọi active declare cần configure; nếu queue có DLX còn cần read queue và write DLX khi khai báo. Giải pháp là provision topology qua tài khoản riêng và vô hiệu autodeclaration runtime khi không cần, **không** cấp publisher/consumer full ACL.

Ngược lại, nếu `SSLHandshakeException` xuất hiện **trước** khi broker ghi authentication success, tăng quyền queue không sửa được. Xác minh đúng endpoint, SAN, chain, truststore, client cert, thời hạn và TLS parameters.

## 21. Runbook xử lý sự cố trong production

| Triệu chứng | Kiểm tra ưu tiên | Bằng chứng chốt | Hành động |
|---|---|---|---|
| Không kết nối AMQPS | `s_client` + app exception + logs | Cert expired/SAN/chain/CA | Rotate cert/CA/truststore, test handshake mới |
| Chỉ một số connection fail ngẫu nhiên | Per-node cert + LB backend | Một node/ingress có serial cũ | Rotate còn thiếu, giảm traffic tới node lỗi |
| Login refused sau đổi secret | Auth logs + secret version | Credentials/mapping không khớp | Rotate/đồng bộ secret, reconnect |
| Authentication OK, vhost refused | `list_user_permissions` | Không có entry permission đúng vhost | Cấp quyền vhost theo least privilege |
| Consumer startup 403 | `RabbitAdmin`/queue declarations | Thiếu configure/other rights | Tách topology provisioner |
| Publisher 403 | Tên exchange và write regex | Đã publish nhầm exchange/`amq.default` | Sửa exchange hoặc quyền đúng scope |
| 404/406 ở channel | Topology state + x-args | Missing/inequivalent resource | Provision/migration; không cấp `.*` |
| Disk cert mới, endpoint cert cũ | `s_client` + diagnostics | PEM cache hoặc LB terminator | Reload/cache clear; verify đúng endpoint |
| Queue backlog tăng sau TLS incident | Queue metrics + app reconnect | Producer/consumer chưa phục hồi | Kiểm tra outbox, unacked, redelivery và DLQ |
| Không thấy mỗi publish trong broker logs | Logging semantics | RabbitMQ không log từng message | App audit, confirms/returns, metrics |

### Trình tự điều tra có thể kiểm toán

1. Ghi **timestamp UTC**, node, vhost, user, endpoint, app version và correlation ID.
2. Đọc-only trước: permission lists, certificate status, broker/app logs, auth attempts metrics.
3. Xếp lỗi vào đúng lớp: TLS → authentication → vhost → resource ACL → messaging/business.
4. So với thay đổi gần nhất: PKI rotation, secret, deployment, topology/policy/ACL.
5. Sửa tối thiểu và có owner phê duyệt; không tắt TLS verification hoặc mở `.*`.
6. Kiểm thử bằng **connection mới**, service account đúng và resource đúng.
7. Xác minh publisher confirms/returns, consumer ACK và business DB, không chỉ health listener.
8. Lưu RCA/timeline/bằng chứng rồi bổ sung monitor/runbook để tránh tái diễn.

## 22. Bảng kiểm bảo mật định kỳ

| Chu kỳ gợi ý | Hoạt động | Bằng chứng lưu |
|---|---|---|
| Mỗi deploy | TLS canary, ALLOW/DENY trên ACL quan trọng, broker errors | Test output, deployment ID |
| Hằng ngày | Auth failure rate, 403 logs, reconnect spikes, cert expiry alert | Dashboard/alert history |
| Hằng tuần | Diff user/vhost/permissions, tìm `.*` quá rộng | IaC change report |
| Hằng tuần | Kiểm tra CA/leaf/client certificates mọi node/LB | Inventory với `notAfter` và owner |
| Trước rotation | Chain/SAN/hostname, rollback, CA transition | PKI ticket/approval |
| Sau rotation | Serial trên endpoint thật, new TLS handshake, queue recovery | Canary test, metrics |
| Sau incident | Security review, secret revocation, audit logs, business reconciliation | RCA và action items |

Chỉ dùng lịch này làm gợi ý, không thay policy bảo mật và yêu cầu kiểm toán của tổ chức. Với certificate vòng đời ngắn, monitor và rotate phải **tự động** và thường xuyên hơn.

## 23. Những anti-pattern cần loại bỏ

| Anti-pattern | Nguy cơ | Phương án đúng |
|---|---|---|
| Thấy 403 thì cấp `.* .* .*` | Mở quyền không cần thiết, che sai topology | Chỉ sửa regex trên resource cần |
| Chỉ xem `list_users` | User có thể không có quyền tại vhost | Đọc permissions theo user/vhost |
| `notAfter` còn hạn nên tuyên bố TLS tốt | Chain/SAN/trust/EKU vẫn có thể sai | Test handshake thật có hostname verify |
| Chỉ kiểm tra node A của cluster | Node B/C hoặc proxy còn cert cũ | Kiểm tra từng node và endpoint |
| Thay file cert rồi coi rotation xong | TLS PEM cache/terminator chưa cập nhật | Clear cache/reload và thử connection mới |
| Tắt SSL verification để ứng dụng chạy | Phá xác thực peer, có nguy cơ MITM | Sửa cert/CA/SAN |
| Bật debug vĩnh viễn làm message audit | Overhead và rủi ro lộ dữ liệu | Business audit riêng |
| Không thấy từng ACK trong log → "mất log" | Broker cố ý không log mỗi delivery | Metrics + publisher/consumer logs |
| Cho rằng `read` chỉ có thể xem queue | `queue.purge` cũng cần read | Bảo vệ consumer credential |
| `clear_permissions` là revoke tức thì | Connection có thể cache authorization | Đóng connection/revoke user |
| Chỉ monitor authentication failures | User hợp lệ vẫn có thể gây 403 ACL | Monitor authz logs + test |
| Log password/private key/payload PII | Vi phạm bảo mật | Mask secrets và audit minimal metadata |
| Xem publisher ACK như business ACK | Broker confirm không chứng minh xử lý | Outbox/inbox, consumer ACK và DB state |

## 24. Câu hỏi tự kiểm tra

1. Tại sao TLS handshake thành công chưa chứng minh publisher được publish?
2. User có password đúng nhưng chưa có permission ở `orders-prod` gặp lỗi tại đâu?
3. `basic.publish` cần quyền gì trên exchange? `basic.consume` cần gì trên queue?
4. `queue.bind` cần quyền nào trên queue đích và exchange nguồn?
5. Vì sao `queue.purge` làm quyền read trở nên nhạy cảm?
6. Tại sao `^orders[.]events$` an toàn hơn `^orders.*` khi chỉ muốn một exchange?
7. Khi đổi ACL, vì sao phải kiểm tra lại trên connection mới?
8. `403 ACCESS_REFUSED`, `404 NOT_FOUND` và `406 PRECONDITION_FAILED` khác nhau thế nào?
9. Cert còn 90 ngày nhưng SAN sai có hợp lệ với client không?
10. `openssl x509 -checkend 2592000` exit 0 có nghĩa gì?
11. Vì sao không chỉ chạy `openssl x509 -in bundle.pem` nếu bundle có nhiều cert?
12. `openssl s_client` đến LB và `rabbitmq-diagnostics certificates` trên node có thể cho kết quả khác nhau vì sao?
13. API certificate expiration có thể fail vì root/intermediate CA cũ không?
14. Lệnh `ssl:clear_pem_cache().` có cấp certificate mới không?
15. Tại sao CA rotation cần giai đoạn client trust CA mới trước khi broker thay cert?
16. RabbitMQ có tự log mỗi lần publish/deliver/ACK không?
17. Muốn audit từng giao dịch, cần chứng cứ gì ngoài broker logs?
18. Tại sao auth-attempt-by-source metrics có thể gây vấn đề cardinality?
19. `spring.rabbitmq.dynamic=false` có tắt custom `RabbitAdmin` không?
20. Tài khoản consumer bị từ chối active declare trong khi consume được có phải lỗi TLS không?

**Gợi ý đáp án:** (1) TLS chỉ bảo vệ/xác nhận peer, còn ACL riêng; (2) mở vhost; (3) write exchange/read queue; (4) write queue đích/read exchange nguồn; (5) purge xóa backlog; (6) regex giới hạn đúng tên; (7) authz cache; (8) thiếu quyền/không tồn tại/khai báo không tương đương; (9) không; (10) không hết hạn trong 30 ngày; (11) chỉ một PEM cert; (12) endpoint terminator/cache khác; (13) có; (14) không, chỉ xóa cache; (15) tránh mất trust; (16) không; (17) app audit, eventId, outbox/inbox, DB outcomes, confirms/ACK; (18) số nguồn/username có thể không giới hạn; (19) không; (20) không, thiếu configure.

## 25. Ghi nhớ

- Bảo mật RabbitMQ cần kiểm tra **TLS certificate/chain/hostname**, **authentication**, **vhost**, **resource permissions** và **message/business outcome** theo từng lớp.
- `ACCESS_REFUSED` không phải lúc nào cũng do sai mật khẩu: xác định user, vhost, operation, resource và mã lỗi; không mở `.*` để che vấn đề.
- **Chứng chỉ còn hạn chưa đủ**: phải kiểm tra SAN, CA chain, truststore, EKU, client certificate và endpoint thực tế.
- Dùng `openssl x509 -checkend`, `openssl s_client`, `rabbitmq-diagnostics check_certificate_expiration` và HTTP health API **trên từng node và endpoint**.
- Gia hạn TLS gồm thay cert/key/CA, kiểm tra PEM cache, thử **connection mới**, theo dõi lỗi sau rollout và có kế hoạch trust transition/rollback.
- RabbitMQ ghi connection/authentication/authorization errors nhưng **không ghi từng publish/ACK theo mặc định**; business audit phải đến từ application logs, outbox/inbox, database và hệ thống giám sát phù hợp.
- Giữ **least privilege**, secrets an toàn, log không chứa PII, cảnh báo certificate expiration và auth failures, runbook có owner và khả năng kiểm toán thay đổi.

## Tài liệu tham khảo

- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): vhost permissions, configure/write/read, 403, revocation và auth cache.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): listener TLS, X.509 chain/SAN, Java Client, mTLS và `ssl:clear_pem_cache().`.
- [RabbitMQ — Troubleshooting TLS-enabled Connections](https://www.rabbitmq.com/docs/troubleshooting-ssl): handshake failures, file/key formats và quyền đọc PEM.
- [RabbitMQ — Logging](https://www.rabbitmq.com/docs/logging): những event được/không được log, log outputs, file/console, log tail và debug.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): certificate expiration health endpoint, auth attempts và listener checks.
- [RabbitMQ — rabbitmq-diagnostics Reference](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `certificates`, `check_certificate_expiration`, `listeners` và `log_tail`.
- [RabbitMQ — Prometheus Monitoring](https://www.rabbitmq.com/docs/prometheus): auth attempts/connection metrics và lưu ý cardinality.
- [RabbitMQ — Authentication Failure Notifications](https://www.rabbitmq.com/docs/auth-notification): login failure và thông báo cho AMQP client.
- [Spring Boot 3.5 — Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.ssl.*`, `dynamic`, listener config.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, exchange/queue/binding provisioning.
