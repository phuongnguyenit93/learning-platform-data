# Kết nối bị từ chối: phân biệt DNS, TCP, cổng và broker chưa sẵn sàng

> **Chương:** Chẩn đoán sự cố  
> **Phạm vi:** RabbitMQ dùng cho Java/Spring AMQP qua AMQP 0-9-1 (thường ở cổng TCP 5672/5671), chạy trên VM, container, Kubernetes hoặc sau load balancer. Bài tập trung vào lỗi kết nối trước và trong bắt tay AMQP; đồng thời phân biệt việc **kết nối đã thành công** với việc cluster/queue **đã sẵn sàng phục vụ nghiệp vụ**.
>
> **Quy tắc an toàn:** Chạy lệnh thăm dò từ **đúng môi trường có lỗi**, ưu tiên read-only, không in mật khẩu/URI chứa secret, không restart hoặc reset cả cụm chỉ vì một thông báo “connection refused”. Lệnh và đường dẫn minh họa phải đối chiếu với hệ điều hành, RabbitMQ và thư viện client đang dùng.

## 1. Tình huống mở đầu: cùng chữ “refused” nhưng ba sự cố khác nhau

Một nhóm phát triển có ba ứng dụng:

- `order-api` dùng Spring `RabbitTemplate` gửi `orders.created`.
- `order-worker` dùng `@RabbitListener` đọc `orders.created.q`.
- Một ứng dụng quản trị truy cập Management UI.

Đội vận hành nhận ba log gần thời điểm nhau:

```text
A. java.net.ConnectException: Connection refused
   target = rabbitmq.internal:5672

B. java.net.UnknownHostException: rabbitmq.internal

C. ACCESS_REFUSED - Login was refused using authentication mechanism PLAIN
   target = rabbitmq.internal:5672
```

Dù người dùng có thể gọi cả ba là “RabbitMQ từ chối kết nối”, đây là **ba tầng sự cố khác nhau**:

| Dấu hiệu | Tầng trước tiên cần kiểm tra | Giả thuyết |
| --- | --- | --- |
| `UnknownHostException` | DNS/name resolution | Tên sai, DNS không trả lời, search domain/split DNS |
| `ConnectException: Connection refused` | TCP connect | Đã tới một IP nhưng port không có listener hoặc bị chủ động reject |
| `ACCESS_REFUSED` khi login | AMQP authentication/authorization | TCP đã kết nối; broker từ chối credential/virtual host theo thông điệp |
| `SocketTimeoutException: connect timed out` | TCP đường truyền | SYN không nhận phản hồi kịp, bị drop hoặc endpoint/path bị sự cố |
| `SSLHandshakeException` | TLS | CA/SAN/cipher/protocol/mTLS/certificate chưa hợp lệ |
| `AMQP handshake timeout` | Bắt tay AMQP, proxy hoặc broker bị kẹt | TCP có thể đã thông nhưng phía kia không hoàn thành protocol |
| `connection.close` sau khi đã chạy | AMQP session, broker/client policy | Kiểm tra close reason, heartbeat, channel/connection limits |

**Bài học đầu tiên:** không sửa password để chữa `ECONNREFUSED`, không đổi cổng để chữa DNS `NXDOMAIN`, và không coi một `TCP connect success` là bằng chứng message đã được route/commit.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định điểm thất bại trong chuỗi DNS → TCP → TLS → AMQP authentication → vhost/queue.
2. Phân biệt `ECONNREFUSED`, DNS failure, timeout, TLS handshake error và `ACCESS_REFUSED`.
3. Chọn đúng cổng RabbitMQ, giao thức plaintext/TLS và endpoint thực tế.
4. Kiểm tra listener, process readiness, startup logs, Erlang runtime và cluster.
5. Chẩn đoán Kubernetes Service/Endpoints, Docker port publishing, LB/Ingress, firewall và DNS TTL.
6. Sử dụng `nslookup`/`getent`/`nc`/`openssl`, PowerShell và RabbitMQ diagnostics mà không gây thay đổi dữ liệu.
7. Phân tích nguyên nhân trong Java client và Spring AMQP, tránh retry storm.
8. Phân biệt broker đang mở AMQP listener với quorum queue/consumer đang sẵn sàng.
9. Viết runbook có thứ tự, điều kiện dừng, tiêu chí khôi phục và bằng chứng business SLO.
10. Thử các lỗi điển hình trong môi trường lab, không inject fault vào production tùy tiện.

## 2. Mô hình nhiều tầng: tìm điểm hỏng sớm nhất

```mermaid
flowchart TB
    APP[Java / Spring AMQP application] --> DNS{Resolve hostname}
    DNS -->|Failed| DERR[DNS: NXDOMAIN / SERVFAIL / timeout]
    DNS -->|A / AAAA addresses| TCP{TCP SYN to IP:port}
    TCP -->|RST / active reject| REF[Connection refused]
    TCP -->|No timely response| TIME[Connect timed out]
    TCP -->|Connected| TLS{TLS required?}
    TLS -->|Yes, handshake fails| SSL[TLS cert / protocol / SNI error]
    TLS -->|Complete or plaintext| AMQP{AMQP 0-9-1 handshake}
    AMQP -->|Auth / vhost fails| AUTH[ACCESS_REFUSED / NOT_ALLOWED]
    AMQP -->|Accepted| CONN[Connection/channel established]
    CONN --> QUEUE{Queue and business workflow healthy?}
    QUEUE -->|No| QERR[Quorum / routing / consumer / downstream issue]
    QUEUE -->|Yes| OK[Publish confirm + business commit/ACK]
```

Luồng có nhiều lớp nhưng **thất bại ở lớp trước phải giải quyết trước**. Khi `newConnection()` thất bại vì tên DNS không có, việc kiểm tra DLQ hoặc consumer prefetch chỉ làm loãng điều tra.

### Năm câu hỏi triage đầu tiên

1. **Thông báo lỗi nguyên văn/cause sâu nhất là gì?** `ConnectException` khác AMQP `connection.close`.
2. **Từ đâu đến đâu?** Pod/VM/container, hostname, resolved IP, port, TLS scheme, vhost, thời điểm.
3. **Có lặp lại được từ chính máy/pod có lỗi không?** Khác biệt network namespace rất quan trọng.
4. **Có bao nhiêu endpoint bị ảnh hưởng?** Một IP, một zone, toàn cluster hay chỉ một service?
5. **Thay đổi gần nhất là gì?** DNS, Service selector, firewall, TLS rotation, secret, upgrade, storage, broker startup.

## 3. Thuật ngữ “refused” phải đọc theo tầng giao thức

### TCP `ECONNREFUSED`

Ở tầng TCP, client gửi SYN; một host, proxy hoặc thiết bị trung gian có thể trả RST/active reject. OS báo “connection refused”. Điều đó **thường** xảy ra khi đích không có listener trên port đó, nhưng chưa chứng minh chính RabbitMQ chủ động từ chối: port mapping, local proxy, firewall `REJECT` hoặc load balancer cũng có thể tạo phản hồi.

```text
Client                    Target / Middlebox
  | ---- TCP SYN -------> |
  | <---- TCP RST --------|
  |  ECONNREFUSED         |
```

### TCP timeout

```text
Client                    Network / Target
  | ---- TCP SYN -------> |
  |       (no timely reply)
  | ---- retransmit ----> |
  |       (timeout)
  |  connect timed out    |
```

Có thể do firewall `DROP`, route/NetworkPolicy, sai IP, target unavailable, network congestion. **Không được kết luận chắc chắn “firewall chặn” chỉ từ timeout.** Cần so sánh DNS answer, routes và nhiều endpoints.

### AMQP `ACCESS_REFUSED`

TCP (và TLS nếu sử dụng) đã bắt tay xong; RabbitMQ nhận các frame của AMQP 0-9-1 và có thể từ chối username/password, cơ chế auth hoặc vhost access. Các lỗi có thể bọc trong `ShutdownSignalException`, `AuthenticationFailureException` hoặc `AmqpAuthenticationException` tùy client/framework.

```text
Client                          RabbitMQ
  | -------- TCP open --------> |
  | ===== TLS if enabled ====== |
  | ------ AMQP protocol -----> |
  | ------ start-ok/auth -----> |
  | <--- connection.close ----- |  ACCESS_REFUSED
```

**Đừng dùng cụm “broker từ chối kết nối” chung cho TCP RST và AMQP login close**. Hai nhóm khác nhau cả đội xử lý lẫn cách xác minh.

## 4. Bảng phân biệt triệu chứng nhanh

| Triệu chứng ứng dụng | Bằng chứng nên lấy | Nghi ngờ ban đầu | Không nên làm vội |
| --- | --- | --- | --- |
| `UnknownHostException` | DNS result, hostname runtime | Sai tên/DNS/search domain | Restart RabbitMQ |
| `Name or service not known` | `getent`, `nslookup` | Không resolve được | Thay password |
| `ECONNREFUSED` | Resolved IP, port, SYN/RST, listener | Sai port/host, listener chưa lên, active reject | Purge queue |
| `Connect timed out` | Route, security group, NetworkPolicy, LB targets | Packet drop/path failure | Tăng vô hạn connect timeout |
| TLS `wrong version number` | TLS/plaintext port pairing | AMQPS client chạm 5672 hoặc proxy plaintext | Tắt TLS verification |
| `certificate_unknown`/`PKIX path building failed` | Certificate chain và truststore | CA chưa tin cậy | Bật `trust-all` |
| `No subject alternative names matching` | SAN và hostname/SNI | DNS/cert mismatch | Tắt hostname verification |
| AMQP `ACCESS_REFUSED` | Auth logs, username/vhost, secret version | Password/user/permissions | Mở tài khoản `guest` remote |
| `PRECONDITION_FAILED` khi declare | Queue/exchange arguments | Topology mismatch | Xóa queue có messages |
| `NOT_FOUND` khi consume | Vhost/queue/binding name | Resource thiếu | Xóa PVC |
| Login OK nhưng publisher confirm timeout | Queue quorum, alarms, channel state | Broker/queue unavailable, network, backpressure | Retry với event ID mới |
| Listener connect OK nhưng không nhận message | Binding, consumer state, prefetch, ACK | Application/topic/routing lỗi | Reset cluster |
| `up=0` ở exporter nhưng AMQP OK | Metrics scrape plugin/network | Monitoring target lỗi | Tuyên bố toàn bộ broker down |

**Nguyên tắc:** ghi **timestamp, resolved IP và port** cùng thông báo. “RabbitMQ lỗi lúc 10:02” thiếu dữ liệu để khoanh vùng.

## 5. Các cổng RabbitMQ dễ bị nhầm

| Cổng mặc định thường gặp | Giao thức/chức năng | Nên kiểm tra khi |
| --- | --- | --- |
| **5672/TCP** | AMQP 0-9-1 plaintext | Java/Spring client không dùng TLS |
| **5671/TCP** | AMQP over TLS (AMQPS) | Client đã bật TLS |
| **15672/TCP** | Management HTTP UI/API | Truy cập UI hoặc `/api/*` |
| **15671/TCP** | Management HTTPS khi được cấu hình | Quản trị có TLS |
| **15692/TCP** | Prometheus plugin HTTP endpoint | Scrape metrics |
| **4369/TCP** | Erlang Port Mapper Daemon (EPMD) | Erlang distribution/cluster |
| **25672/TCP** | Erlang distribution thường gặp | Cluster/CLI nodes kết nối |
| **5552/TCP** | RabbitMQ Stream protocol mặc định khi bật | Stream client, **không phải AMQP 0-9-1** |
| **1883/8883** | MQTT/TLS khi plugin và listeners được bật | MQTT clients, không phải RabbitTemplate |
| **61613/61614** | STOMP/TLS nếu plugin/config bật | STOMP clients |

**Các cổng là mặc định hoặc giá trị thường thấy, không phải chân lý cho mọi deployment.** NetworkPolicy, operator, load balancer và config có thể đổi. Phải lấy **effective listeners** và service port mapping hiện tại.

### Những kết nối sai thường gặp

- Spring `addresses=rmq:15672` → HTTP Management port, **không phải AMQP**.
- AMQPS client gửi TLS ClientHello tới 5672 plaintext → lỗi handshake/disconnect.
- Plain AMQP client gửi protocol header tới 5671 TLS → TLS server không thể giải mã.
- Chỉ mở 5672 giữa RabbitMQ nodes nhưng chặn EPMD/distribution → **clients có thể connect**, cluster node join thất bại.
- Chỉ kiểm tra HTTP UI 15672 → không chứng minh AMQP listener 5672/5671 đang hoạt động.
- `curl` vào 5672 như HTTP → output lỗi/malformed protocol; không phải kiểm tra AMQP đúng.

### Phân biệt listener thực tế với Service port

Trong Kubernetes, `service.port=5671` có thể map vào `targetPort=5671`, nhưng cũng có thể map sang cổng khác do proxy/TLS terminator. Không chỉ dựa vào giá trị hiển thị ở Service; kiểm tra cả Pod listener và mapping.

## 6. Quy trình thu thập evidence tối thiểu

Không bắt đầu bằng đổi config. Thu thập cùng một timeline:

```text
Incident ID: INC-...
First failure: 2026-11-28T09:14:12+07:00
Application: order-api / pod order-api-7c...
Source namespace/VM: orders-prod / ...
Configured host: rabbitmq.orders.svc.cluster.local
Configured port: 5671
TLS enabled: yes
Configured virtual host: orders
Resolved addresses: 10.80.15.24, ...
Exception deepest cause: java.net.ConnectException: Connection refused
TCP probe: failed immediately on 10.80.15.24:5671
RabbitMQ pod/node: starting, listener absent at 09:14:12
Change event: cert/config rollout at 09:13
```

Đây là **minh họa cách ghi evidence**, không phải dữ liệu thực hay kết luận về một môi trường cụ thể.

### Redaction bắt buộc

Được phép lưu: hostname nội bộ khi policy cho phép, port, node/cluster alias, timestamp, error class, không gian tên/vhost đã được duyệt.

Không đưa vào public ticket/log:

- Mật khẩu, cookie Erlang, key TLS, bearer token.
- Full AMQP URI chứa `user:password@host`.
- Message payload, email khách hàng hoặc payment data.
- Toàn bộ secret manifest hoặc definitions export có password hashes.
- Headers chứa authentication hoặc PII.

Với logs, giảm stack trace lặp và correlation ID cardinality. **Không dùng eventId/customerId làm Prometheus metric label.**

## 7. Bước 1 — Xác minh DNS đúng nơi phát sinh lỗi

Nếu ứng dụng chạy trong Pod, kiểm tra DNS **từ chính pod hoặc một pod debug trong cùng namespace/network policy**. Chạy `nslookup` ở laptop không chứng minh DNS trong Kubernetes hoạt động.

### Linux/container

```bash
# Ví dụ hostname chỉ là placeholder; không chứa credential.
getent ahosts rabbitmq.orders.svc.cluster.local
getent hosts rabbitmq.orders.svc.cluster.local

# Có thể không cài sẵn trong minimal container:
nslookup rabbitmq.orders.svc.cluster.local
dig +short A rabbitmq.orders.svc.cluster.local
dig +short AAAA rabbitmq.orders.svc.cluster.local
```

`getent` dựa vào NSS của OS và có thể phản ánh `/etc/hosts`, trong khi `dig` hỏi DNS theo resolver. Nếu kết quả khác nhau, kiểm tra NSS order, stub resolver và hosts file. Trong Kubernetes, `nslookup` và DNS search paths có thể khác kết quả resolver của JDK khi hostname không đủ FQDN.

### Windows/PowerShell

```powershell
Resolve-DnsName rabbitmq.internal
Resolve-DnsName rabbitmq.internal -Type A
Resolve-DnsName rabbitmq.internal -Type AAAA

# Dùng khi điều tra local resolver cache:
Get-DnsClientCache | Where-Object Entry -Like "*rabbitmq*"
```

Không xóa cache DNS như phản xạ đầu tiên khi chưa ghi lại kết quả, vì mất evidence của bản ghi lỗi.

### Kết quả DNS cần diễn giải

| Kết quả | Ý nghĩa có thể | Điều kiểm tra tiếp |
| --- | --- | --- |
| `NXDOMAIN` | DNS trả lời tên không tồn tại | Typo, namespace, zone, record/Service |
| `SERVFAIL` | Resolver/server không xử lý thành công | CoreDNS/forwarder/zone/loop |
| DNS timeout | Resolver/network tới DNS có sự cố | /etc/resolv.conf, DNS service, policy |
| Đúng tên nhưng IP cũ | Stale cache/TTL hoặc record không cập nhật | Pod IP/Service IP/rollout |
| Trả nhiều IPs | LB hoặc DNS round-robin | Test từng IP/zone, một backend có thể lỗi |
| Chỉ AAAA, app dùng IPv4 | Address family mismatch | IPv6 route/bind, resolver/JVM policy |
| A+AAAA nhưng IPv6 fail | IPv6 path hoặc target listen mismatch | Test A/AAAA riêng, tránh kết luận DNS sai |
| `127.0.0.1` trong container | Thường trỏ về **chính container** | Kiểm tra service hostname thay vì localhost |

**Nếu DNS đã FAIL thì chưa cần kiểm tra RabbitMQ account permissions.** Nếu DNS PASS, lưu cả hostname và **từng IP** được trả về rồi sang TCP.

## 8. DNS cache và hostname nhiều địa chỉ

Một hostname có thể trỏ tới nhiều A/AAAA records. Java client hoặc proxy chọn một IP trong số đó. Khi một backend cũ đã bị xóa, chỉ một phần traffic có thể gặp `Connection refused`.

Ví dụ:

```text
rabbitmq.internal:
  10.10.1.12  -> Node A, AMQPS healthy
  10.10.2.13  -> Node B, port 5671 closed
  10.10.3.14  -> Node C, AMQPS healthy

Result:
  ~some connection attempts fail, others succeed.
```

Đừng kiểm tra hostname đúng một lần rồi nói “DNS và broker OK”. Cần test **tất cả resolved endpoints**. Nếu dùng load balancer VIP, DNS chỉ trả VIP; phải kiểm tra backend target health ở LB.

### DNS TTL trong Java

JVM có cache DNS riêng với TTL phụ thuộc security properties và runtime/implementation. `networkaddress.cache.ttl` là một **Java security property**, không phải tùy ý một Spring Boot application property. Java client còn có connection/recovery address resolution behavior riêng.

- Kiểm tra effective JDK security settings và container resolver.
- Đo thời điểm IP được resolve so với khi backend đổi.
- Nếu app reconnect kéo dài vào địa chỉ đã chết, xem connection factory/address resolver và DNS refresh strategy.
- Không ép TTL bằng 0 hoặc tắt cache vô điều kiện; có thể tăng DNS load và không sửa được LB target bị lỗi.

## 9. Bước 2 — Kiểm tra TCP từ đúng source tới đúng IP:port

### Linux/macOS với Netcat

```bash
# Timeout ngắn giúp không treo thao tác.
nc -vz -w 3 rabbitmq.internal 5672
nc -vz -w 3 rabbitmq.internal 5671

# Với IP cụ thể để tách DNS và backend:
nc -vz -w 3 10.10.2.13 5671
```

Các biến thể Netcat có flags khác nhau (`-w`, `-G`, `-z`); xác minh `nc -h` trên image. `nc -vz` chỉ chứng minh **TCP handshake**, không xác minh AMQP protocol, credential, TLS chain hoặc quorum queue.

### PowerShell/Windows

```powershell
Test-NetConnection -ComputerName rabbitmq.internal -Port 5671
Test-NetConnection -ComputerName rabbitmq.internal -Port 5672

# Lấy DNS answer và thử từng IP nếu cần.
Resolve-DnsName rabbitmq.internal
```

`TcpTestSucceeded=True` không chứng minh AMQP login hoặc publish. `False` cần kiểm tra thông báo/timeouts và routing, không tự đồng nghĩa broker process đã chết.

### Khi có TCP refusal

Chuỗi điều tra:

1. Resolved IP có đúng endpoint đang được route traffic không?
2. Port có đúng protocol? `5671` khác `5672`.
3. RabbitMQ listener trên **đúng IP/interface** có hoạt động không?
4. Container/Kubernetes/LB có ánh xạ service port sang targetPort đúng không?
5. Local host firewall/security group trả active reject không?
6. Listener đang ở trạng thái startup hoặc vừa bị restart?
7. Có nhiều backend, chỉ một backend không có listener?
8. Có sidecar/proxy tạo RST dù RabbitMQ phía sau vẫn chạy không?

**Không mở cổng ra Internet để “thử cho nhanh”.** Mọi thay đổi ingress/security group phải theo least-privilege và có review.

## 10. Bước 3 — Kiểm tra listener thực tế trên RabbitMQ node

Chạy trên node/pod broker **được cấp quyền**:

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms
```

Các lệnh này giao tiếp qua Erlang CLI/distribution và yêu cầu cookie/node name thích hợp; CLI lỗi **không tự chứng minh** AMQP socket lỗi. `ping` chứng minh có thể liên hệ Erlang node, **không chứng minh queue quorum hoặc business flow**.

### Linux OS socket listeners

```bash
# Chạy trên broker node/container nếu có các tiện ích.
ss -ltnp

# Tập trung vào cổng nếu cần:
ss -ltnp 'sport = :5672'
ss -ltnp 'sport = :5671'
```

Nếu RabbitMQ chạy trong container, process đang listen trên IP/container network namespace khác host. `ss` chạy trên host có thể không thấy listener trong container dù đã có Docker port publishing/NAT.

### Phân biệt bound interface

```text
127.0.0.1:5672  -> chỉ local loopback trong namespace của broker
0.0.0.0:5672    -> tất cả IPv4 interfaces khả dụng
[::]:5672       -> IPv6 wildcard; dual-stack behavior tùy OS/config
10.0.2.5:5671   -> chỉ địa chỉ cụ thể
```

**Không suy ra 0.0.0.0 là an toàn**. Cần firewall/NetworkPolicy/TLS và giới hạn nguồn. Ngược lại, listener chỉ bind `127.0.0.1` có thể tạo `Connection refused` từ Pod khác hoặc VM khác.

### Một ví dụ cấu hình

```ini
# rabbitmq.conf — ví dụ AMQP plaintext chỉ cho mạng lab:
listeners.tcp.default = 5672

# Production có thể tắt plaintext và dùng TLS:
# listeners.tcp = none
# listeners.ssl.default = 5671
```

Các dòng comment không được kích hoạt cùng lúc vô ý. Nếu production đã cấu hình `listeners.tcp = none` thì app gửi `rabbitmq:5672` **đương nhiên có thể bị TCP refused**; sửa **app port + TLS setting** thường đúng hơn mở lại cổng plaintext.

## 11. Không tìm thấy listener: phân biệt config, startup và process crash

Khi `rabbitmq-diagnostics listeners` không có cổng mong đợi, hỏi:

- Broker process có đang chạy hay restart loop?
- File config **effective** có nằm đúng vị trí? Có chồng nhiều files hoặc env overrides không?
- Listener TCP đã bị tắt, chỉ SSL được bật?
- TLS cert/key path có đọc được không, certificate format hợp lệ không?
- Port đã được process khác chiếm?
- Broker không thể mở data directory/PVC hoặc bị OS permission denied?
- Erlang/OTP có đúng phiên bản tương thích RabbitMQ?
- Erlang cookie, node name, cluster formation hoặc peer discovery có lỗi?
- Khi node boot, đang chờ file sync/quorum reconciliation hoặc bị memory/disk pressure?
- Container OOMKilled, thiếu CPU, disk full, startup probe quá gắt, restart storm?

### Logs trên systemd

```bash
# Chỉ khi RabbitMQ chạy dưới service tương ứng.
systemctl status rabbitmq-server
journalctl -u rabbitmq-server -n 200 --no-pager
```

### Logs trong Docker/Kubernetes

```bash
# Nếu bạn sở hữu deployment lab:
docker logs --tail 200 rabbitmq

# Kubernetes (namespace và selector minh họa):
kubectl -n messaging get pods -l app.kubernetes.io/name=rabbitmq -o wide
kubectl -n messaging describe pod rabbitmq-server-0
kubectl -n messaging logs rabbitmq-server-0 --tail=200
kubectl -n messaging logs rabbitmq-server-0 --previous --tail=200
```

Tên Pod/labels phụ thuộc operator và namespace thực tế. **Không chạy `kubectl delete pod` như bước đầu**; nó có thể gây replica churn, mất leader hoặc quorum nếu node này đang quorum-critical.

## 12. Broker có process không có nghĩa đã sẵn sàng

```mermaid
flowchart LR
    A[Container/VM started] --> B[Erlang VM started]
    B --> C[RabbitMQ application booted]
    C --> D[AMQP listener active]
    D --> E[Client authenticated]
    E --> F[Cluster quorum available]
    F --> G[Publisher confirm + consumer business ACK]
```

Các mốc không luôn tuần tự theo nghĩa mọi queue: listener có thể mở trong khi **một quorum queue cụ thể chưa có majority**, hoặc cluster đã healthy nhưng một app user chưa có permission. Sơ đồ nhằm chỉ ra **các điều kiện độc lập cần đo**.

### Ý nghĩa của các kiểm tra

| Kiểm tra | Kết luận có thể rút ra | Không được kết luận |
| --- | --- | --- |
| Pod `Running` | Container process đang chạy | RabbitMQ application đã nhận AMQP |
| Pod `Ready` | Đạt readiness probe đang cấu hình | Mọi queue/quorum/SLO đều đạt |
| `rabbitmq-diagnostics ping` | CLI liên hệ được Erlang runtime | TCP 5671 mở từ app namespace |
| `check_running` | RabbitMQ application running trên node | Cluster members và all queues healthy |
| `listeners` | Các listener mà broker khai báo/đang hoạt động | Routing/auth của một vhost chính xác |
| `nc` TCP thành công | Endpoint đã accept TCP | TLS/auth/quorum/business OK |
| AMQP login thành công | Credentials/vhost được chấp nhận | Queue có binding và majority |
| Publisher confirm ACK | Broker xác nhận publish theo semantics | Consumer đã COMMIT business transaction |
| Consumer ACK | Broker có ACK delivery | Không có duplicate business effect |

**Readiness**, **cluster health**, **queue availability** và **end-to-end processing SLO** phải được phân biệt.

## 13. Broker startup: các giai đoạn lỗi và hướng đọc logs

Lần khởi động RabbitMQ có thể phải tải cấu hình, TLS files, plugins, metadata, quorum replicas, network listeners và cluster state. Những lỗi có thể làm listener chưa xuất hiện:

| Log/dấu hiệu | Kiểm tra ưu tiên |
| --- | --- |
| `could not start listener` / `eaddrinuse` | Port bind conflict, IP interface |
| `enoent` cert/key file | Secret volume/mount path hoặc file chưa đến |
| `permission denied` đọc key | File owner/mode/Secret ACL |
| `unsupported Erlang` hoặc boot failure | Compatibility matrix và exact image |
| `cannot access data dir` | PVC, permissions, storage driver, disk full |
| Cookie mismatch/distribution refused | Node name, Erlang cookie, peer network |
| Kubernetes `CrashLoopBackOff` | Exit code, `--previous` logs, probes |
| Pod `Pending`/MountVolume failure | Storage/PVC/scheduler/AZ |
| `resource alarm` | Memory/disk pressure, publisher flow control |
| Plugin boot failure | Enabled plugin và RabbitMQ/Erlang version |

Nếu systemd nói service active nhưng listener chưa có, **đọc timestamp startup log và readiness**. Nếu listener biến mất sau vài phút, nghĩ đến process crash/OOM, rolling restart, certificate reload hoặc operator reconciliation.

### Không chữa startup bằng xóa dữ liệu

**Không tự ý:**

- Xóa Mnesia/quorum data directory hoặc Kubernetes PVC.
- Chạy `rabbitmqctl reset` hay `forget_cluster_node`.
- Tắt TLS validation hoặc dùng `guest` remote.
- Restart đồng thời ba nodes trong quorum cluster.
- Purge queues để giải phóng dung lượng mà chưa có data owner/reconciliation.

Đây là các thao tác có thể làm mất message, identity và khả năng đạt quorum. Chỉ sử dụng theo DR/runbook đã được phê duyệt.

## 14. Bước 4 — Phân biệt TLS handshake với AMQP handshake

Nếu TCP đã connect nhưng Java báo `SSLHandshakeException` hoặc `SocketException` khi giao thức bắt đầu, kiểm tra **client scheme ↔ server listener**.

| Client | Server listener | Kỳ vọng |
| --- | --- | --- |
| AMQP plaintext | `5672` plaintext | Có thể bắt tay AMQP |
| AMQPS/TLS | `5671` TLS | Có thể TLS rồi AMQP |
| AMQPS/TLS | `5672` plaintext | Thường TLS handshake error/reset |
| AMQP plaintext | `5671` TLS | Server không hiểu protocol header |
| AMQPS/TLS | LB terminate TLS rồi forward TCP plaintext | Chỉ đúng nếu kiến trúc/port mapping cố ý như vậy |
| AMQPS/TLS | LB TCP passthrough tới broker TLS | Broker certificate cần khớp hostname client |

**Cổng không quyết định giao thức nếu proxy remap**; cần xác minh end-to-end TLS termination/passthrough. Nhưng trong direct RabbitMQ deployment, 5671/TLS và 5672/plaintext là mặc định thường gặp.

### Kiểm tra với OpenSSL

```bash
# Chỉ kiểm tra TLS endpoint; không gửi AMQP user/password.
openssl s_client \
  -connect rabbitmq.internal:5671 \
  -servername rabbitmq.internal \
  -CAfile /etc/ssl/certs/rabbitmq-ca.pem \
  -verify_return_error </dev/null
```

Kiểm tra certificate chain, expiry, SAN/hostname và verify result. `openssl s_client` kiểm tra certificate chain theo flags đã chỉ định; **không phải AMQP login test**. Với mTLS, cần client cert/key được cấp phép; không chép private key lên máy debug công cộng.

### Các lỗi TLS thường gặp

- `PKIX path building failed`: Java không tin CA/chain.
- `No subject alternative names matching...`: hostname DNS không nằm trong SAN.
- `certificate expired`: cert server/client hết hạn.
- `handshake_failure`: không có cipher/protocol chung hoặc mTLS thiếu cert, cần đọc server logs.
- `wrong version number`: nhiều trường hợp do TLS client chạm plaintext endpoint.
- `connection reset` khi handshake: proxy, firewall, TLS incompatibility hoặc broker shutdown; cần packet/server logs để xác định.

**Không chọn `trust-all`/disable hostname verification để đi tắt** trong production. Hãy sửa truststore, certificate, endpoint mapping và rotation plan.

## 15. Bước 5 — AMQP authentication và vhost permission

Khi TLS đã xong và broker gửi lỗi login, network ít nhất đã đi qua các tầng trước. Xác minh:

1. Username/password từ **runtime secret reference**, không phải file mẫu trong Git.
2. Host/port/protocol đã đúng cluster **production** hoặc staging, tránh gửi credential vào cluster khác.
3. User tồn tại, không bị disabled, được phép authentication mechanism đang dùng.
4. `virtual-host` có đúng (ví dụ `orders` khác `/`).
5. User có quyền truy cập vhost và read/write/configure phù hợp.
6. Auth backend LDAP/OAuth/x509 đang khỏe, token/certificate còn hiệu lực.
7. Application có load secret version mới sau rotation hay vẫn dùng connection factory cũ?
8. Broker user default `guest` bị giới hạn loopback mặc định; không mở remote guest để chữa lỗi.

### Lệnh kiểm tra theo quyền quản trị

```bash
# Read-only, dùng CLI identity trên broker.
rabbitmqctl list_users
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p orders

# Kiểm tra user/vhost permission theo admin-approved process:
rabbitmqctl list_user_permissions orders_service
```

CLI dùng Erlang cookie/cluster permissions, **không phải** cùng cơ chế login AMQP của Java app. Nếu CLI thành công nhưng app AMQP login fail, kiểm tra credentials/vhost/auth plugin của application.

### Ba loại quyền cần phân biệt

| Hành động | Quyền thường cần |
| --- | --- |
| Publish vào exchange | `write` trên exchange |
| Consume từ queue | `read` trên queue |
| Declare exchange/queue/binding | `configure` (và các quyền đối tượng liên quan) |
| Login vào vhost | User được cấp quyền trong vhost |

Một Spring app dùng `RabbitAdmin` auto-declare queue với user chỉ có read/write có thể **login thành công** nhưng declare thất bại (`ACCESS_REFUSED` hoặc channel close). Đây **không phải TCP connection refused**.

### Một tình huống khác: sai vhost trong URI

AMQP URI có cách encode vhost đặc biệt; dấu `/` mặc định cần biểu diễn phù hợp theo URI syntax. Khi dùng `ConnectionFactory.setUri` hoặc Spring `addresses/virtual-host`, kiểm tra **effective vhost** và percent encoding, không đoán từ text URI có dấu gạch chéo.


## 16. Bước 6 — Broker nghe AMQP nhưng queue vẫn chưa phục vụ được

Sau khi client đã đăng nhập, có thể gặp một sự cố ở **tầng message/queue** mà mọi phép thử DNS/TCP/TLS đều PASS:

- Quorum queue `orders.created.q` đang thiếu majority.
- Exchange hoặc binding sai, message bị `basic.return`.
- Consumer chưa đăng ký hoặc bị hủy do missing queue.
- Message persistence chậm khi disk/memory alarm hoặc I/O bão hòa.
- Producer confirm timeout tạo trạng thái `IN_DOUBT`.
- Consumer có nhiều unacked messages vì DB/downstream bị nghẽn.
- Lệnh passive declare đóng channel vì queue không tồn tại.

### Quorum queue không phải TCP listener

Với quorum queue ba replicas:

```text
3/3 online -> majority 2 of 3 exists, normal operation possible
2/3 online -> majority still exists; redundancy reduced
1/3 online -> majority missing; queue cannot operate normally
```

Trong lúc đó, `rabbitmq.internal:5671` có thể vẫn accept TCP và AMQP login. Một publisher có thể tạo channel thành công nhưng không nhận confirms đúng deadline cho queue thiếu quorum.

```bash
# Kiểm tra cluster và quorum queue (lệnh đọc).
rabbitmqctl cluster_status
rabbitmq-diagnostics -q alarms

# Cú pháp và dữ liệu trả về tùy RabbitMQ release.
rabbitmq-queues quorum_status -p orders orders.created.q

# Check trước bảo trì, không phải health/liveness restart trigger.
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Không reset, delete PVC hoặc restart node còn sống chỉ vì TCP endpoint có lỗi tạm thời.** Với quorum queue, ưu tiên khôi phục network/replicas/majority theo runbook đã được duyệt.

### Vì sao cần publisher confirms và mandatory returns?

Một TCP connect/AMQP login thành công mới chứng minh có phiên làm việc. Để biết message đã được broker tiếp nhận theo cơ chế publisher confirm, producer phải chờ confirm ACK/NACK. Để phát hiện message không route được vào queue nào, cần publish với `mandatory=true` và xử lý `basic.return`. Confirm ACK **không tự chứng minh consumer business COMMIT**.

## 17. Docker: `localhost` và port publishing dễ gây sai đích

Trong Docker Compose hoặc container network:

- `localhost` trong app container là **chính container app**, không phải RabbitMQ container.
- Các containers cùng Compose network thường truy cập broker bằng **service name** và container port, ví dụ `rabbitmq:5672`.
- Host laptop truy cập qua **published port**, ví dụ `127.0.0.1:5672` nếu Compose map host port.
- Một published host port khác container port, ví dụ `127.0.0.1:5673 → rabbitmq:5672`; app container khác dùng `rabbitmq:5672`, không phải `rabbitmq:5673`.
- Container RabbitMQ có thể chạy nhưng plugin/listener vẫn booting.
- Image bắt đầu bằng config TLS-only có thể không listen trên 5672.

### Ví dụ Compose dùng trong lab, không phải production template

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: lab_user
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_LAB_PASSWORD}
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq

  worker:
    build: ./worker
    environment:
      SPRING_RABBITMQ_HOST: rabbitmq
      SPRING_RABBITMQ_PORT: "5672"
      SPRING_RABBITMQ_USERNAME: lab_user
      SPRING_RABBITMQ_PASSWORD: ${RABBITMQ_LAB_PASSWORD}

volumes:
  rabbitmq_data:
```

**Đây là ví dụ học tập**, không đầy đủ TLS/HA/monitoring/secrets. Image tag minh họa nên được pin exact version/digest trong production. Không commit file `.env` chứa mật khẩu vào repository. Khi dùng RabbitMQ 4.x trên image thực, kiểm tra image tag có tồn tại và đúng khả năng hỗ trợ trước khi deploy.

### Chẩn đoán Docker

```bash
docker compose ps
docker compose logs --tail=150 rabbitmq

# Trong container app, nếu có nc:
docker compose exec worker sh -c 'nc -vz -w 3 rabbitmq 5672'

# Từ host:
nc -vz -w 3 127.0.0.1 5672
```

Nếu host connect OK còn worker connect FAIL, xem service discovery/internal network. Nếu worker connect OK nhưng host FAIL, xem host port publishing/firewall. **Không xóa `rabbitmq_data` volume** để sửa một lỗi name resolution.

## 18. Kubernetes: Pod Running, Service Ready và endpoint thật

Kubernetes có nhiều lớp khiến lỗi kết nối giống nhau nhưng root cause khác:

```mermaid
flowchart TD
    A[Spring Boot pod] --> D[CoreDNS / Service DNS]
    D --> S[Kubernetes Service: ClusterIP + port]
    S --> EP[EndpointSlice: ready pod IPs + target port]
    EP --> R1[RabbitMQ pod A: listener]
    EP --> R2[RabbitMQ pod B: listener]
    EP --> R3[RabbitMQ pod C: listener]
    SEC[NetworkPolicy / CNI / firewall] -.-> A
    SEC -.-> EP
    R1 --> Q[Queue quorum and cluster health]
    R2 --> Q
    R3 --> Q
```

### Kiểm tra Service và EndpointSlice

```bash
# Tên namespace/Service là ví dụ.
kubectl -n messaging get svc
kubectl -n messaging get svc rabbitmq -o yaml
kubectl -n messaging get endpointslice \
  -l kubernetes.io/service-name=rabbitmq -o wide

# Xem selector và trạng thái pods:
kubectl -n messaging get pods -o wide
kubectl -n messaging describe svc rabbitmq
```

Không có EndpointSlice backend **ready** có thể khiến Service connection fail/timeout theo dataplane implementation. `Connection refused` đến từ Service VIP hay backend còn tùy kube-proxy, CNI, IPVS/eBPF, network policy và hệ điều hành; **không được kết luận duy nhất một nguyên nhân từ exception**.

### Ba sai sót thường gặp

1. **Sai selector:** Service chọn không đúng pods, EndpointSlices trống.
2. **Sai targetPort:** Service 5672 nhưng target pod chỉ listen 5671 TLS hoặc named port không khớp.
3. **Probe readiness sai:** Pod đang khởi động/không Ready nên bị loại khỏi Service, nhưng operator lại báo process Running.

Một ví dụ Service fragment:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rabbitmq-amqps
  namespace: messaging
spec:
  selector:
    app: rabbitmq
  ports:
    - name: amqps
      port: 5671
      targetPort: 5671
      protocol: TCP
```

Đây là fragment **chưa đủ** cho RabbitMQ Cluster Operator; selector thực tế do operator quản lý có thể khác. Không dùng nó để tạo Service mới chồng lên operator-managed Service mà không kiểm tra ownership.

### Tên DNS nào cần dùng?

- `rabbitmq-amqps.messaging.svc.cluster.local`: Service FQDN minh họa.
- `rabbitmq-amqps`: có thể resolve khi app pod nằm cùng namespace, tùy DNS search path.
- `rabbitmq-amqps.messaging`: có thể resolve theo search domain.
- Tên **headless service/pod FQDN**: thường dùng cho peer discovery/stable member identity, không mặc định là endpoint AMQP của applications.

Dùng FQDN từ một namespace khác để tránh shadowing hoặc nhầm Service cùng tên.

## 19. Kiểm tra trực tiếp trong Kubernetes mà không làm hỏng cluster

### Bước A: xác nhận app config từ resource metadata

```bash
kubectl -n orders get deployment order-worker -o yaml
kubectl -n orders describe pod order-worker-xxxxx

# Đọc event & endpoints, không đọc secret value:
kubectl -n messaging get events --sort-by=.lastTimestamp
kubectl -n messaging get svc rabbitmq -o wide
```

**Không paste toàn bộ Deployment/Pod YAML lên ticket công khai** nếu có environment variables chứa secrets. Chỉ ghi lại host, port, TLS flag, namespace và secret **key reference**, không in resolved value.

### Bước B: thăm dò từ cùng nguồn mạng

Một container ứng dụng tối giản có thể không có `nslookup` hoặc `nc`. Có thể dùng ephemeral debug container/pod với approval và RBAC, **cùng namespace/NetworkPolicy** hoặc attached vào target pod theo quy trình bảo mật:

```bash
# Ví dụ minh họa, image cần được approved; không deploy tùy ý.
kubectl -n orders exec order-worker-xxxxx -- \
  getent hosts rabbitmq.messaging.svc.cluster.local

kubectl -n orders exec order-worker-xxxxx -- \
  sh -c 'nc -vz -w 3 rabbitmq.messaging.svc.cluster.local 5671'
```

Nếu app image không có binary, **không coi thiếu `nc` là RabbitMQ lỗi**. Dùng debug pod có policy/identity tương đương; chú ý NetworkPolicy chọn theo Pod labels, nên debug pod khác labels có thể **không tái hiện** đúng path.

### Bước C: kiểm tra RabbitMQ từ chính broker pod

```bash
# Pod name là placeholder; dùng đúng pod mà operator tạo.
kubectl -n messaging exec rabbitmq-server-0 -- \
  rabbitmq-diagnostics -q listeners

kubectl -n messaging exec rabbitmq-server-0 -- \
  rabbitmq-diagnostics -q status
```

Nếu pod không Ready, xem logs, PVC/mounts, startup probes, Operator events và Node conditions. **Không bật liveness probe kiểm tra “quorum critical”**, vì restart pods để “chữa” quorum còn thiếu có thể làm tình hình tệ hơn.

## 20. NetworkPolicy, firewall và security groups

Một lỗi TCP giữa Pod và RabbitMQ có thể xảy ra vì:

- NetworkPolicy chặn **egress** từ app namespace.
- NetworkPolicy chặn **ingress** vào RabbitMQ pods.
- CNI/host firewall chặn đường tới Pod/Node.
- Cloud security group/NACL chặn cổng giữa node subnets/AZs.
- Proxy/service mesh sidecar intercept kết nối, không hỗ trợ raw AMQP/TLS như mong đợi.
- LB backend health sai hoặc target port không mở.
- Inter-node Erlang distribution bị chặn gây cluster boot/join failure.
- DNS tới CoreDNS hoặc upstream resolver bị chặn, làm lỗi trước TCP.

### Vì sao `Connection refused` và timeout đều có thể liên quan firewall?

Firewall `REJECT` có thể trả active rejection, còn `DROP` không phản hồi. Tuy nhiên cách biểu hiện còn phụ thuộc CNI/OS/proxy; không được suy kết luận tuyệt đối. So sánh:

1. DNS answer.
2. `nc` tới IP/port.
3. Listener status trên broker.
4. Security policy đường đi.
5. Packets/logs ở source/destination/LB (nếu được cấp phép).
6. Có thay đổi policy gần thời điểm lỗi không?

### Khi cần packet capture

Network team có thể dùng `tcpdump` hoặc flow logs trong môi trường được phép, lọc metadata SYN/SYN-ACK/RST, không thu payload chứa message/credential nếu không cần. Đây là phương án **sau** khi các kiểm tra ít xâm lấn chưa giải thích được lỗi.

**Không mở `0.0.0.0/0` vào AMQP, Management hoặc Erlang distribution** để sửa timeout trong production.

## 21. Load balancer và DNS round-robin: một endpoint khỏe không đủ

RabbitMQ clients thường hỗ trợ danh sách nhiều broker addresses hoặc một LB TCP endpoint. Các phương án:

| Mô hình | Ưu điểm | Rủi ro cần kiểm tra |
| --- | --- | --- |
| App → từng RabbitMQ node qua address list | Client có thể thử nhiều nodes | DNS, retry policy, endpoint health/version |
| App → internal TCP LB → RabbitMQ | Endpoint ổn định | LB health check, target mapping, stickiness/idle timeout |
| DNS round-robin nhiều A records | Không cần LB layer riêng | Stale DNS, một record lỗi, JVM caching |
| Service mesh proxy | Routing/observability | ALPN/TLS/SNI/AMQP byte stream, connection draining |
| K8s Service ClusterIP | Service discovery đơn giản | EndpointSlices, selectors, probes, kube-proxy/CNI |

### TCP health check có thể cho false positive

Broker mở `5671` nhưng queue `orders.created.q` thiếu majority vẫn có thể accept TCP/TLS/AMQP. Ngược lại, LB health check có thể đánh dấu node down khi TLS handshake probe không phù hợp, dù broker vẫn hoạt động.

Một health check đáng tin cho mục đích routing clients phải hiểu giới hạn của nó. Đừng triển khai deep queue health vào **liveness** mà khiến LB loại toàn bộ nodes khi quorum một queue bị lỗi; dùng business SLO/synthetic alert riêng.

### Thử từng backend

```text
Host=rmq.internal, port=5671
DNS returns VIP=10.0.10.5
LB target A=10.1.10.7:5671 -> healthy
LB target B=10.1.20.8:5671 -> refused
LB target C=10.1.30.9:5671 -> healthy

Observed:
  Intermittent Connection refused during new connection attempts.

Action:
  inspect target health, broker listener on B, recent rollout on B.
  do not reset RabbitMQ cluster or rotate app password.
```

Nếu LB TLS terminates rồi kết nối plaintext tới broker, kiểm tra cấu hình TLS ở **hai hops**, certificate SAN/SNI, port translation và chính sách security. Không giả định `5671` luôn được terminate tại broker khi có proxy.

## 22. Java: exception và cause chain cần đọc đến đáy

Java RabbitMQ client thường tạo connection bằng `ConnectionFactory.newConnection()`, còn Spring AMQP bọc nguyên nhân trong `AmqpConnectException` hoặc các exception thích hợp.

```text
org.springframework.amqp.AmqpConnectException:
  java.net.ConnectException: Connection refused

java.net.UnknownHostException:
  rabbitmq.service.internal

javax.net.ssl.SSLHandshakeException:
  PKIX path building failed

com.rabbitmq.client.AuthenticationFailureException:
  ACCESS_REFUSED - Login was refused ...
```

**Tên exception ở framework có thể thay đổi theo phiên bản**; điểm quan trọng là root cause và thông báo từ AMQP `connection.close`.

### Bảng từ exception tới phép thử

| Java exception/root cause | Phép thử kế tiếp |
| --- | --- |
| `UnknownHostException` | `getent`/`Resolve-DnsName` từ app runtime |
| `ConnectException: refused` | IP/port, `nc`, listener, LB/Service mapping |
| `SocketTimeoutException: connect timed out` | Firewall/drop/route/LB/target availability |
| `SSLHandshakeException` | `openssl s_client`, CA, SAN, cipher, mTLS |
| `EOFException` / `SocketException: reset` | Protocol mismatch, proxy, broker logs, startup/close reason |
| `AuthenticationFailureException` | Auth backend, secret version, vhost permission |
| `ShutdownSignalException` | AMQP reply code + text; phân biệt connection vs channel close |
| `TimeoutException` trên publisher confirm | Queue/quorum/flow control, không chứng minh message mất |
| `AlreadyClosedException` | Channel/connection close reason trước đó, reconnection lifecycle |
| `AmqpIOException` | Tìm `getCause()` hoặc nested exception, không chỉ wrapper |

**Không bật DEBUG logging chứa password hoặc message headers** chỉ để lấy root cause. Chỉ bật phạm vi package/time window cần thiết và sanitize logs.

## 23. Java Socket probe nhỏ: tách DNS khỏi TCP

Một chương trình Java độc lập có thể thử từng resolved IP với thời gian chờ ngắn. Nó **không cần username/password** và không xác thực TLS/AMQP, nên phù hợp để tách tầng đầu tiên.

```java
package com.example.rabbitmq.diagnostics;

import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.UnknownHostException;

public final class TcpProbe {

    public static void main(String[] args) {
        if (args.length != 2) {
            System.err.println("Usage: TcpProbe <host> <port>");
            System.exit(2);
        }

        String host = args[0];
        int port = Integer.parseInt(args[1]);
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid TCP port");
        }

        InetAddress[] ips;
        try {
            ips = InetAddress.getAllByName(host);
        } catch (UnknownHostException error) {
            System.err.println("DNS FAILED: " + error.getMessage());
            System.exit(1);
            return;
        }

        for (InetAddress ip : ips) {
            String ipText = ip.getHostAddress();
            long started = System.nanoTime();

            try (Socket socket = new Socket()) {
                socket.connect(new InetSocketAddress(ip, port), 3_000);
                double ms = (System.nanoTime() - started) / 1_000_000.0;

                System.out.printf(
                    "TCP OK host=%s ip=%s port=%d connectMs=%.1f%n",
                    host, ipText, port, ms
                );
            } catch (IOException error) {
                System.err.printf(
                    "TCP FAILED host=%s ip=%s port=%d type=%s detail=%s%n",
                    host, ipText, port,
                    error.getClass().getSimpleName(),
                    error.getMessage()
                );
            }
        }
    }

    private TcpProbe() {
    }
}
```

### Giới hạn và cách hiểu

- Thử **mọi IP** cho hostname, hữu ích khi DNS trả nhiều địa chỉ.
- `Socket.connect` chỉ kiểm tra TCP; `TCP OK` không chứng minh server nói AMQP.
- Khi dùng IP trực tiếp, bài test **không kiểm tra TLS SNI/hostname verification**.
- Trong mô hình LB chỉ trả VIP, chương trình không biết backend nào nhận.
- Chương trình không cần và **không ghi** secret; không thêm credential vào argv.
- Một TCP probe lặp liên tục có thể tạo connection churn; chỉ chạy tần suất thấp có kiểm soát.
- Java exceptions có thể khác giữa OS/JDK: đo thêm source/destination/network evidence.

## 24. Java RabbitMQ client: thử TLS và AMQP login đúng nghĩa

Sau khi DNS/TCP PASS, dùng RabbitMQ Java client để thử **AMQP 0-9-1 handshake**. Ví dụ đặt secret trong environment/injection do hệ thống bảo mật quản lý.

```java
package com.example.rabbitmq.diagnostics;

import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class AmqpLoginProbe {

    public static void main(String[] args) throws Exception {
        String host = required("RABBITMQ_HOST");
        String user = required("RABBITMQ_USER");
        String pass = required("RABBITMQ_PASSWORD");
        String vhost = required("RABBITMQ_VHOST");

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(host);
        factory.setPort(5671);
        factory.setUsername(user);
        factory.setPassword(pass);
        factory.setVirtualHost(vhost);

        factory.useSslProtocol();
        factory.enableHostnameVerification();
        factory.setConnectionTimeout(5_000);
        factory.setHandshakeTimeout(5_000);
        factory.setRequestedHeartbeat(30);

        // One-shot diagnosis: don't retry indefinitely or hide root cause.
        factory.setAutomaticRecoveryEnabled(false);

        try (Connection connection = factory.newConnection("amqp-login-probe")) {
            System.out.println("AMQP LOGIN PASS; vhost authorized");
            // Không suy ra queue có leader/majority hay business SLO đạt.
        } catch (Exception failure) {
            // Chỉ log exception class; cần sanitize message/cause chain
            // theo chính sách trước khi chuyển vào central logging.
            System.err.println(
                "AMQP LOGIN FAILED: " + failure.getClass().getName());
            throw failure;
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing secret/config ref: " + name);
        }
        return value;
    }

    private AmqpLoginProbe() {
    }
}
```

### Bảo mật quan trọng

- `useSslProtocol()` dùng TLS; cần cấu hình **CA/truststore** đúng theo JDK/deployment. Bật `enableHostnameVerification()` **không thay** việc cài truststore đúng.
- Với mTLS, cần key/cert client được cấp hợp lệ; mẫu trên chỉ minh họa TLS server authentication.
- Vhost phải tồn tại và user được cấp quyền.
- Không in password, AMQP URI hoặc TLS private key ra log.
- Disable auto recovery **chỉ trong one-shot diagnostic**, không phải khuyến nghị production.
- `setConnectionTimeout` giới hạn bước TCP connect, còn `setHandshakeTimeout` cho quá trình AMQP handshake; chúng không tự rút ngắn DNS resolution hoặc mọi TLS operation trong tất cả runtime.
- Nếu login thành công, vẫn phải test queue/binding/quorum và publisher confirms/consumer ACK riêng.

## 25. Spring Boot configuration: kiểm tra đúng effective host/port/TLS/vhost

Ví dụ application config cho AMQPS:

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5671,rmq-b.internal:5671,rmq-c.internal:5671
    virtual-host: orders
    username: orders_service
    password: ${RABBITMQ_ORDERS_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    requested-heartbeat: 60s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Đây là cấu hình minh họa; kiểm tra property keys và semantics của phiên bản Spring Boot đang chạy.** Mật khẩu phải từ Secret Manager/Kubernetes Secret/approved provider, không commit `application-prod.yml` với giá trị thật.

### Các nguồn config dễ chồng lên nhau

- `application.yml` và `application-prod.yml`.
- Profiles Spring đang active.
- Environment variables `SPRING_RABBITMQ_HOST`, `SPRING_RABBITMQ_PORT`, `SPRING_RABBITMQ_ADDRESSES`.
- Config Server/Helm values/Kubernetes ConfigMap.
- URL/URI được tự tạo bởi application code.
- Tùy chỉnh `CachingConnectionFactory` hoặc `ConnectionFactoryCustomizer`.
- Custom address resolver hoặc load balancer.
- Secret mới được rotate nhưng app process chưa refresh.

**`spring.rabbitmq.addresses` có thể quyết định endpoint được dùng thay vì cặp host/port đơn lẻ.** Nếu config cùng lúc có cả hai, đối chiếu effective runtime binding, không đoán dựa vào một dòng trong Git.

### Rà soát lỗi phổ biến

| Sai cấu hình | Triệu chứng | Hướng xử lý |
| --- | --- | --- |
| `localhost` trong container | TCP refused từ app container | Dùng Service/Compose DNS name |
| `addresses` trỏ 15672 | EOF/protocol mismatch | AMQP 5672 hoặc TLS 5671 |
| `ssl.enabled=true`, port 5672 plaintext | TLS handshake fail | Chọn port TLS đúng |
| `ssl.enabled=false`, port 5671 TLS | Reset/handshake fail | Bật TLS hoặc sửa endpoint |
| Vhost `/` thay vì `orders` | Auth/vhost denied | Sửa vhost/permission |
| Secret key sai | Empty/wrong password | Chỉnh secret reference, rotation |
| DNS trỏ cluster staging | Login failure hoặc sai queue | Kiểm tra endpoint inventory |
| Client truststore thiếu CA | PKIX error | Cài CA/chain đúng |
| LB backend unhealthy | Intermittent refused/timeout | Kiểm tra target health và rollout |
| Listener concurrency=0/sai queue | Login OK, không có consumer | Kiểm tra listener container |
| App retry liên tục không giới hạn | Logs/connection storm | Backoff có giới hạn và alert |

Không coi một dòng log “Attempting to connect to [hosts]” là bằng chứng client đã thực sự kết nối thành công; cần log connected/AMQP handshake result.

## 26. Spring `@RabbitListener` có thể chưa khởi động dù app đã Ready

Một ứng dụng Spring Boot mở HTTP port 8080 thành công nhưng listener chưa consume vì:

- Broker connection refused hoặc timeout khi listener container start.
- Queue chưa được provision, passive declare/auto-declare fail.
- App thiếu quyền `configure` để RabbitAdmin tạo topology.
- Consumer `read` permission thiếu.
- Queue type mismatch `PRECONDITION_FAILED` đóng channel.
- Listener bean không được tạo do profile/conditional config.
- App chạy ở namespace khác, không resolve Service.
- Consumer đang bị auto recovery loop với backoff.
- Vhost đúng nhưng queue name typo.
- DB/downstream chưa sẵn sàng khiến listener xử lý lỗi ngay.

### Phân biệt trạng thái application

```text
HTTP readiness of order-worker = 200
does NOT necessarily imply:
  AMQP connection established
  @RabbitListener consumer registered
  queue exists with expected type
  quorum majority available
  messages being ACKed after business COMMIT
```

Đo **consumer registration count**, `messages_ready`/`unacked`, ACK rate, processing success và business pending age. Không làm app liveness fail chỉ vì RabbitMQ outage rồi tạo restart storm cho tất cả pods; readiness/availability và monitoring cần thiết kế theo vai trò service.

### Logs cần đối chiếu

- Bean/context startup exceptions.
- Spring `SimpleMessageListenerContainer`/`DirectMessageListenerContainer` lifecycle.
- `Cannot prepare queue for listener` và passive declaration errors.
- `AmqpConnectException` root cause.
- `AmqpAuthenticationException`.
- `ShutdownSignalException` channel vs connection.
- Recovery schedule và endpoint được thử.
- Bản Spring Boot/Spring AMQP/Java client thực tế trong dependency tree.

## 27. Đừng tạo reconnect storm trong lúc broker khởi động

Khi RabbitMQ startup chưa xong, hàng trăm Java apps có thể đồng thời reconnect. Nếu tất cả retry liên tục mỗi vài mili giây, broker/proxy/DNS có thể chịu thêm áp lực lúc cần phục hồi.

### Nguyên tắc retry ở tầng kết nối

1. **Bounded backoff:** tăng khoảng chờ theo nấc, có giới hạn.
2. **Jitter:** tránh tất cả pods retry đồng bộ.
3. **Timeout hợp lý:** TCP connect, TLS/AMQP handshake và operation timeout phân biệt.
4. **Không log stack trace mỗi lần retry** khi lỗi cùng loại; giữ số lượng và mẫu thống kê.
5. **Không restart process hàng loạt** chỉ vì dependency tạm thời không reachable.
6. **Không nhầm retry connection với retry business event:** outbox và message ID ổn định vẫn cần.
7. **Reconnect đến nhiều broker endpoints** nếu cấu hình và cluster semantics cho phép.
8. **Không dùng retry vô hạn không cảnh báo:** có thể backoff lâu nhưng phải có alert/SLO.

```mermaid
flowchart LR
    E[Connect failure] --> C{Classify}
    C -->|DNS/TCP transient| R[Backoff + jitter; retry]
    C -->|TLS/credential mismatch| F[Alert config/security owner]
    C -->|Queue/quorum unavailable| Q[Keep outbox + alert data plane]
    R --> S{Recovered?}
    S -->|Yes| V[Verify confirms and consumer ACK]
    S -->|No| R
```

**TLS/credential mismatch không nên bị “chữa” bằng tăng số lần retry**. Chỉ cần một instance thử lại thưa với alert cũng đủ để chứng minh sai cấu hình kéo dài, còn đội vận hành cần sửa secret/CA/endpoint.

## 28. Phân biệt heartbeat timeout và connection refused

AMQP heartbeat phát hiện **connection đã được thiết lập nhưng mất tiến triển/đứt**; nó không giúp client **mở TCP socket** khi port chưa listen.

| Hiện tượng | Xuất hiện khi | Cần kiểm tra |
| --- | --- | --- |
| `ConnectException: refused` | Trước TCP establishment | Listener/port/IP/proxy |
| `connect timed out` | TCP establishment chưa hoàn tất | Route/firewall/target |
| `AMQP handshake timeout` | TCP established, AMQP handshake chưa xong | TLS/proxy/broker boot/auth |
| Heartbeat timeout | Connection trước đó đã tồn tại | Network idle drop, process pause, blocked IO |
| Idle LB timeout | Connection TCP bị proxy đóng sau idle | LB settings vs heartbeat |
| Channel `PRECONDITION_FAILED` | Đã có AMQP connection/channel | Queue declaration arguments |

### Heartbeat quá thấp có thể gây false positives

Nếu JVM có GC pause dài, network congested hoặc broker CPU bị stress, heartbeat timeout quá ngắn có thể làm reconnect storm. Ngược lại, heartbeat quá dài kéo dài thời gian phát hiện kết nối chết. Chọn mức theo network/LB và docs; không coi `requested-heartbeat=0` là cách sửa connection refused.

## 29. Các thay đổi gần nhất: dựng timeline thay vì suy đoán

| Change gần thời điểm lỗi | Triệu chứng phổ biến | Đối chiếu |
| --- | --- | --- |
| RabbitMQ config chuyển sang TLS-only | TCP refused trên 5672 | `listeners` và app TLS config |
| New Service/Helm chart | Một namespace không resolve | DNS, selector, EndpointSlice |
| Cloud firewall/NetworkPolicy rollout | Timeout theo subnet/zone | Policy diff, flow logs |
| Certificate rotation | SSL handshake failure | SAN, CA overlap, secret propagation |
| Password rotation | AMQP ACCESS_REFUSED | Secret version, app refresh |
| Operator rolling restart | Refused trong vài giây trên một node | Pod readiness, LB backends |
| Storage/PVC failure | Broker không boot/listen | Pod events, logs, mount |
| RabbitMQ/Erlang upgrade | Process crash hoặc plugin không load | Version matrix/release notes |
| Queue type migration | AMQP channel `PRECONDITION_FAILED` | Actual queue args vs declaration |
| DNS record change | Intermittent refused từ một IP cũ | Resolver cache/TTL/all A records |
| Erlang cookie mismatch | Node không join cluster; CLI errors | Cluster logs, distribution ports |
| Resource alarm | Publishing bị block, confirms chậm | `alarms`, disk/memory metrics |
| Producer deployment mới | Sai vhost/port/profile | Effective config, release manifest |

**Root cause là một giả thuyết cho tới khi có bằng chứng trước/sau thay đổi.** Một network fault không phải lúc nào cũng do release gần nhất; nhưng timestamp và diff giúp khoanh vùng nhanh.


## 30. Runbook A — DNS không phân giải được hostname RabbitMQ

**Triệu chứng:** `UnknownHostException`, `Name or service not known`, `NXDOMAIN` hoặc DNS query timeout.

### Bước 1: Khoanh vùng đúng source

```text
Application: order-worker
Runtime: Kubernetes namespace orders
Configured host: rabbitmq.messaging.svc.cluster.local
Port: 5671
Root cause: UnknownHostException
Timestamp: incident start
```

Dùng `getent`/`nslookup` từ app Pod hoặc debug Pod có DNS policy và network tương đương.

### Bước 2: Kiểm tra control plane

- Service tên đúng trong namespace `messaging`?
- CoreDNS có hoạt động và nhận đúng domain/search suffix?
- Cluster DNS suffix có đúng `cluster.local` không (có thể tùy môi trường)?
- App có truyền FQDN hay short service name bị shadow namespace?
- DNS record A/AAAA có trả IP hợp lệ?
- Pod `dnsPolicy` và `dnsConfig` có override ngoài dự kiến?
- NetworkPolicy chặn traffic tới DNS pods/service?
- DNS cache trong JVM/sidecar có stale records?

### Bước 3: Thay đổi an toàn

Sửa host/namespace/zone record hoặc DNS service configuration theo owner. Không tạo `/etc/hosts` tạm trên mọi Pod để bypass Kubernetes service discovery lâu dài; một IP pod cố định có thể đổi sau reschedule.

### Bước 4: Tiêu chí phục hồi

- Query DNS thành công từ app runtime, trả đúng Service/LB IP.
- TCP tới **đúng port** có phản hồi.
- TLS/AMQP login thành công, producer/consumer vận hành trở lại.
- Business pending age/backlog giảm và events được đối soát.

**Không kết thúc incident chỉ khi `nslookup` thành công.**

## 31. Runbook B — TCP connection refused ngay lập tức

**Triệu chứng:** `java.net.ConnectException: Connection refused`.

### Bước 1: Chụp evidence

- Host/port và protocol ứng dụng thực dùng.
- Resolved IP và subnet/zone.
- Error từ nhiều app instances hay một Pod?
- Kết quả `nc -vz -w 3` từ cùng source.
- Listener status và broker startup logs cùng timestamp.
- LB/Service target mapping và health.

### Bước 2: Cây quyết định

```mermaid
flowchart TD
    A[ECONNREFUSED] --> D{DNS answer correct?}
    D -->|No| DNS[Fix DNS / endpoint inventory]
    D -->|Yes| P{Expected port and protocol?}
    P -->|No| CFG[Fix host/port/TLS config]
    P -->|Yes| L{Broker listener present?}
    L -->|No| BOOT[Inspect startup, crash, bind, cert and storage]
    L -->|Yes| MAP{Same IP:port reachable within broker network?}
    MAP -->|No| NET[Interface bind, local firewall or namespace]
    MAP -->|Yes| PROXY[Inspect Service, LB, proxy or reject policy]
    BOOT --> V[Recover listener safely]
    PROXY --> V
    CFG --> V
    DNS --> V
    NET --> V
    V --> TEST[Retest TCP then TLS then AMQP and SLO]
```

### Bước 3: Hành động theo nguyên nhân

| Bằng chứng | Hành động ưu tiên |
| --- | --- |
| App dùng 5672, broker chỉ bật TLS 5671 | Sửa client endpoint/TLS; không tự bật plaintext |
| Broker process crash trước listener | Sửa nguyên nhân boot; bảo vệ data directory |
| Port 5671 đã bị process khác chiếm | Đối chiếu listener conflicts, không kill tùy tiện |
| Service port map vào targetPort sai | Sửa manifest qua owner/operator |
| 1/3 backend LB bị refused | Loại backend lỗi theo quy trình, điều tra riêng node đó |
| Listener bind loopback | Sửa binding/interface trong mạng tin cậy + firewall |
| Pod chưa Ready khi rolling | Khắc phục readiness/endpoint reconciliation |
| Firewall REJECT trên đường đi | Sửa policy scoped, không mở Internet-wide |

### Bước 4: Điều kiện đóng

TCP connect thành công **ổn định trên các endpoints dự định**; AMQPS/AMQP auth thành công; worker consumers đăng ký; publisher confirms và consumer business commits đáp ứng SLO. Nếu vẫn có in-doubt events, cần xử lý trong outbox/ledger.

## 32. Runbook C — TCP connect timed out

**Triệu chứng:** `java.net.SocketTimeoutException: connect timed out` hoặc Netcat không nhận phản hồi đúng thời hạn.

### Tìm khác biệt với refused

- Refused thường là phản hồi chủ động/nhanh; timeout là **thiếu phản hồi kịp thời**.
- Timeout không chứng minh service có listener hoặc không có listener.
- Nếu ping/ICMP fail, chưa đủ chứng minh TCP fail vì nhiều mạng chặn ICMP.
- Chỉ một region/AZ fail → xem route, NACL, security group hoặc LB target.
- Mọi endpoints fail từ một app namespace → xem egress/NetworkPolicy/CNI.
- Node dùng resource exhaustion có thể accept rất chậm; xem CPU/load, TCP backlog và alarms.

### Trình tự

1. Từ app runtime, lưu DNS A/AAAA và resolved IPs.
2. Test `nc`/`Test-NetConnection` trên từng IP:port với timeout.
3. So với một **known-good source** cùng network policy nếu có.
4. Kiểm tra OS/LB/security-group flow logs và deny events.
5. Kiểm tra listener ở target, network interfaces và route.
6. Kiểm tra thay đổi cấu hình hoặc cloud maintenance gần đây.
7. Sửa đúng hop bị drop và retest.
8. Sau TCP PASS, tiếp tục TLS/AMQP/business tests.

### Không nên làm

- Tăng `connection-timeout` từ 5 giây lên 5 phút chỉ để che route lỗi.
- Tạo vòng lặp reconnect hàng trăm lần/giây.
- Đổi user/password khi TCP chưa connect.
- Tắt NetworkPolicy hoặc security group toàn cụm vì một Pod không tới broker.

## 33. Runbook D — TLS thành công ở TCP nhưng AMQP không vào được

**Triệu chứng:** `SSLHandshakeException`, `PKIX path building failed`, `wrong version number`, handshake reset, cert hostname mismatch.

### Phân loại

```text
TCP OK, TLS fail:
  -> port/protocol mismatch
  -> untrusted CA/expired cert/SAN wrong
  -> mTLS client cert/key missing
  -> TLS version/cipher mismatch
  -> proxy termination/passthrough mismatch
  -> broker key/cert mount unreadable or reload not applied

TCP OK, TLS OK, AMQP fail:
  -> credential/mechanism/vhost denial
  -> broker handshake timeout
  -> non-AMQP endpoint behind proxy
  -> stale route/backend/application limits
```

### Test an toàn

```bash
openssl s_client \
  -connect rmq.internal:5671 \
  -servername rmq.internal \
  -CAfile /etc/ssl/certs/rabbitmq-ca.pem \
  -verify_return_error </dev/null

# Kiểm tra listener được broker khai báo:
rabbitmq-diagnostics -q listeners
```

Không đưa private key vào issue tracker. Với mTLS, chạy test từ approved tool có credential client phù hợp, hạn chế sao chép key. Nếu Java báo `PKIX` còn OpenSSL thành công, hai bên có thể sử dụng **truststore khác nhau**; kiểm tra Java runtime truststore và configured CA path.

### Kiểm chứng sau sửa

1. TLS certificate hostname/CA verify PASS.
2. AMQP 0-9-1 login PASS.
3. Publisher confirms/mandatory returns và listener ACK hoạt động.
4. Alert certificate expiration và rotation plan được cập nhật.
5. Không còn clients tạm bật insecure trust-all.

## 34. Runbook E — AMQP authentication hoặc vhost bị từ chối

**Triệu chứng:** `ACCESS_REFUSED` trong AMQP startup, login không thành công dù TCP và TLS OK.

### Kiểm tra theo thứ tự

1. Ứng dụng đang kết nối **đúng môi trường** hay DNS trỏ nhầm staging?
2. Vhost có tồn tại không, user có permission trong vhost?
3. Secret manager đã cấp đúng username/password key và version?
4. Ứng dụng đã load secret mới sau rotation chưa?
5. RabbitMQ authentication backend có khỏe không?
6. User có bị disabled hoặc bị thay authentication mechanism không?
7. Nếu dùng OAuth/JWT, token expired/audience/scope đúng?
8. Nếu dùng mTLS/x509 auth, SAN/identity mapping đúng policy không?
9. Broker logs có auth failure cùng timestamp/client IP?
10. Đã tới được AMQP connection stage hay lỗi chỉ là passive declare/channel permission?

### Phục hồi an toàn

- Sửa secret reference/identity/vhost permissions đúng scope.
- Nếu xoay password, dùng overlap/dual identity khi phù hợp để không gây disconnect đồng loạt.
- Rollout Java/Spring apps theo nấc, đo login successes/denials.
- Không vô hiệu remote guest restriction hoặc cấp administrator cho application.
- Không đặt `.*` cho mọi configure/write/read chỉ để tránh lỗi.
- Không đăng password/URI lên log để so sánh.

### Khi login PASS nhưng declare FAIL

Lỗi có thể là **channel-level** `ACCESS_REFUSED`/`PRECONDITION_FAILED` vì topology hoặc permission, khác `connection.close` tại login. Kiểm tra `RabbitAdmin`, queue arguments bất biến và owner của topology; không tạo queue mới cùng tên khác type để “chữa” nhanh.

## 35. Runbook F — Broker khởi động lại, cụm có nguy cơ mất quorum

**Triệu chứng:** sau node restart, một số clients gặp refused hoặc timeout; các clients khác login OK nhưng publish confirm lag hoặc quorum queue unavailable.

### Bước 1: kiểm tra tập lỗi

- Node nào đang boot, node nào đã online?
- AMQP listeners nào đã mở?
- Quorum queue target có bao nhiêu online members, leader ở node nào?
- Node đang offline có giữ replica quan trọng không?
- Cluster có partitions, memory/disk alarms không?
- PVC/data dir/node name có giữ nguyên sau pod reschedule?
- Có rolling upgrade/operator reconciliation diễn ra không?

### Bước 2: chặn hành động làm tệ hơn

- **Dừng rolling restart** nếu critical queue còn 2/3 members, chưa chắc an toàn để dừng node tiếp.
- Không sửa Erlang cookie trên một node tùy ý.
- Không reset queue cluster membership hoặc xóa PVC.
- Không purge queues backlog.
- Giữ outbox producer và consumer idempotency trong thời gian reconnect.
- Không lấy TCP listener làm phép đo duy nhất của quorum.

### Bước 3: khôi phục

Khôi phục node/network/storage/quorum members theo runbook version cụ thể. Khi đa số members đã online, test publisher confirms, consumer ACK-after-business-COMMIT và backlog drain. Các attempt `IN_DOUBT` phải đối soát cùng stable logical event ID.

### Bước 4: tiêu chí hoàn thành

Cluster stable, queue majority/leader online; các AMQP endpoints dự định phục vụ được; publisher returns/NACK/IN_DOUBT trở về baseline; consumers commit thành công và event ledger không có IDs chưa được giải thích.

## 36. Một bảng điều phối giữa đội phát triển và vận hành

| Bước hỏng | Đội ưu tiên | Bằng chứng cần chuyển | Hành động không thuộc bước đó |
| --- | --- | --- | --- |
| DNS | Platform/network/K8s owner | Source namespace, FQDN, DNS response, TTL | Không giao queue migration |
| TCP refused | Broker platform + network/LB | Resolved IP, port, listener/Service mapping, RST | Không yêu cầu DBA sửa transaction |
| TCP timeout | Network/security/CNI | Route, NetworkPolicy, flow logs, affected AZs | Không reset node/data dir |
| TLS handshake | Platform/security/app | CA fingerprint, SAN, TLS version, redacted logs | Không tắt TLS toàn cục |
| AMQP auth/vhost | IAM/platform/app owner | User alias, vhost, auth failure, secret version | Không mở `guest` remote |
| Channel declare | Topology/platform/app | Queue type/args, vhost, permission, close reason | Không xóa queue chứa dữ liệu |
| Queue quorum | RabbitMQ/SRE | Per-queue leader/members, node status | Không restart mọi node |
| Publisher return | Application/topology | Exchange/key/mandatory return, event ID | Không coi TCP issue |
| Consumer processing | Application/DB/downstream | ACK rate, ready/unacked, errors, ledger | Không purge backlog |

**Escalation có thể cần nhiều đội**, nhưng luôn có một incident owner/timeline duy nhất. Hạn chế lặp các lệnh có thể thay đổi state trong lúc nhiều người cùng xử lý.

## 37. Sơ đồ quyết định một trang cho on-call

```mermaid
flowchart TD
    E[Java/Spring failed to connect] --> ER{Root exception}
    ER -->|UnknownHostException| A[DNS, records, search domains]
    ER -->|ConnectException refused| B[IP, TCP port, listeners, LB]
    ER -->|Connect timeout| C[Network path, DROP, security policy]
    ER -->|SSLHandshakeException| D[TLS CA/SAN/mTLS/protocol]
    ER -->|AMQP ACCESS_REFUSED| F[User, password, vhost, auth backend]
    ER -->|Channel error after login| G[Queue type, declarations, permissions]
    ER -->|Connect OK but publish fail| H[Quorum, alarms, routing, confirms]
    A --> RET[Retest from affected runtime]
    B --> RET
    C --> RET
    D --> RET
    F --> RET
    G --> RET
    H --> RET
    RET --> DONE[Check consumer ACK after business COMMIT + SLO]
```

Nếu người trực không biết root cause, không nên gắn nhãn “RabbitMQ refused” rồi restart. Ghi nguyên văn lỗi và loại nó vào một nhánh dựa trên evidence.

## 38. Giám sát để phát hiện lỗi trước khi người dùng báo

Giám sát đa tầng:

| Metric/quan sát | Nguồn | Ý nghĩa |
| --- | --- | --- |
| DNS resolution time/error | App/client synthetic monitor | Hostname không resolve/chậm |
| TCP connect failure by category | App-side telemetry | Refused vs timeout theo endpoint |
| TLS handshake failures | Java/Proxy/Broker logs | CA/cert/protocol/mTLS |
| AMQP authentication failures | RabbitMQ logs/Management/API khi có | Sai user/vhost/token |
| Connections opened/closed rate | RabbitMQ + app | Connection churn/reconnect storm |
| Active AMQP listeners | RabbitMQ diagnostics/health | Cổng configured đang listen |
| Node restarts/crashes | Systemd/K8s/operator | Startup hoặc rollout instability |
| Queue ready/unacked, consumers | RabbitMQ queue metrics | Downstream throughput/backlog |
| Per-queue quorum online members | RabbitMQ quorum health hoặc collector có kiểm soát | Data-plane queue availability |
| Publisher confirm timeouts/returns | Producer metrics | Publish/routing reliability |
| Consumer commit/ACK latency | App + broker metrics | End-to-end processing |
| Prometheus `up` | Scrape target | **Metrics exporter reachable**, không chứng minh AMQP healthy |

### Mẫu custom application counter

```text
app_rabbitmq_connection_attempts_total{
  service="orders-producer",
  environment="prod",
  stage="tcp|tls|amqp",
  result="success|refused|timeout|dns_error|tls_error|auth_error"
}

app_rabbitmq_publish_outcomes_total{
  outcome="confirmed_routed|nacked|returned|in_doubt"
}
```

Các tên metric trên là **minh họa do ứng dụng tự instrument**, không phải RabbitMQ exporter có sẵn. Labels `stage`/`result` có tập giá trị nhỏ; **không gắn raw hostname chứa tenant ID, event ID, password hoặc exception message** làm label.

### Ví dụ PromQL theo tỷ lệ lỗi kết nối

```promql
sum by (service, environment) (
  rate(app_rabbitmq_connection_attempts_total{
    result=~"refused|timeout|dns_error"
  }[5m])
)
/
clamp_min(
  sum by (service, environment) (
    rate(app_rabbitmq_connection_attempts_total[5m])
  ),
  0.001
)
> 0.05
```

Đây là ngưỡng **minh họa 5%**; thêm minimum-traffic condition và `for` thích hợp với SLO để tránh noise khi chỉ có 1 attempt. Nếu mất scrape, series có thể biến mất; cần alert riêng cho telemetry targets.

### Không alert theo một tỷ lệ “TCP refused” mà bỏ qua business impact

Trong rolling restart có kiểm soát, một vài failed attempts có thể chấp nhận được nếu clients reconnect và business SLO vẫn đạt. Ngược lại, lỗi 1% trên luồng giao dịch rất quan trọng vẫn có thể đáng page. Kết hợp latency/error budget, unpublished outbox age và oldest pending event age để lựa chọn severity.

## 39. Lệnh và phép thử thường gây nhầm kết quả

| Lệnh/thao tác | Đúng khi dùng để | Kết luận sai cần tránh |
| --- | --- | --- |
| `ping rabbitmq.internal` | Kiểm tra ICMP/resolve tùy môi trường | “ICMP fail → TCP 5671 fail” |
| `nslookup` | Kiểm tra DNS từ nguồn gọi | “DNS PASS → broker đã boot” |
| `nc -z host 5671` | TCP connect handshake | “TCP PASS → auth/quorum OK” |
| `openssl s_client` | TLS certificate/handshake | “TLS PASS → AMQP accepted” |
| `curl http://host:15672` | HTTP Management endpoint | “HTTP PASS → AMQP 5672 OK” |
| `rabbitmq-diagnostics ping` | Erlang node reachable cho CLI | “Java app từ namespace khác sẽ connect OK” |
| `rabbitmq-diagnostics listeners` | Broker listener state | “LB mapping và network path đúng” |
| `kubectl get pods` | Container/pod lifecycle | “Queue majority và consumer đã xử lý” |
| `kubectl get svc` | Service mapping | “Service có ready endpoints” |
| `kubectl get endpointslice` | Backend discovery | “Client TLS/AMQP handshake OK” |
| `rabbitmqctl cluster_status` | Node membership/status | “Mọi queue có quorum members đầy đủ” |
| `rabbitmq-queues quorum_status` | Quorum membership/leader của queue | “Không có producer in-doubt” |
| Java `factory.newConnection()` | AMQP login/session | “Message đã đến queue đúng” |
| Publisher confirm | Broker confirm theo contract | “Consumer business effect đã commit” |

**Đi từ phép thử rẻ/read-only tới phép thử sâu và có side effect**, thu evidence trước khi thay đổi config.

## 40. Thực hành có kiểm soát: tái tạo từng loại lỗi

**Môi trường bắt buộc:** RabbitMQ **lab riêng**, vhost/queue chuyên dụng, application test không chứa dữ liệu thật. Không sử dụng tài khoản production, không sửa DNS/firewall/pod của cluster dùng chung và không làm chaos test trên production chưa được phê duyệt.

### Chuẩn bị

- Một RabbitMQ broker lab có listener plaintext 5672 hoặc TLS 5671 theo cấu hình.
- Một producer Java hoặc Spring Boot, một consumer test.
- Một exchange `diag.events`, queue `diag.q`, binding key `diag.test`.
- Hai hostname test: hostname đúng và hostname cố ý không tồn tại.
- Công cụ `getent`/`nslookup`/`nc` hoặc PowerShell, RabbitMQ diagnostics và logs.
- Message ID cố định theo logical event, consumer dedup ledger, publisher confirms và manual/Spring AUTO ACK.
- Logging đã redacted, không có password/PII.

### Kịch bản 1 — DNS lỗi

1. Cấu hình hostname test không tồn tại, ví dụ `rmq-does-not-exist.invalid`.
2. Chạy Java diagnostic một lần; ghi root cause.
3. Xác minh `getent`/`nslookup` từ container.
4. Sửa endpoint bằng hostname đúng; xác nhận chuyển từ DNS FAIL sang TCP test.

**Kỳ vọng:** lỗi name resolution; không gửi AMQP frames. Không cần thay broker credentials.

### Kịch bản 2 — TCP refused vì port không có listener

1. Chỉ ở lab, chọn port **không được broker listen**, ví dụ `rabbitmq.lab:5689`.
2. Chạy `nc` và Java `Socket.connect`.
3. Dùng `rabbitmq-diagnostics listeners` chứng minh không có 5689.
4. Sửa port đúng, test TCP và AMQP lại.

**Kỳ vọng:** thường `Connection refused` (trường hợp firewall/hạ tầng có thể chuyển thành timeout); không phải `ACCESS_REFUSED`.

### Kịch bản 3 — TCP timeout

1. Trong lab được phép, cấu hình NetworkPolicy/firewall **scoped** chặn riêng đường tới broker theo mode DROP.
2. Ghi time-to-failure và so sánh với refused.
3. Khôi phục policy; xác nhận route hoạt động.
4. Không disable NetworkPolicy toàn cluster.

**Kỳ vọng:** client connect timeout theo hạ tầng/OS; không suy rằng mọi network luôn trả cùng exception.

### Kịch bản 4 — TLS/plaintext mismatch

1. Dùng TLS client connect tới 5672 plaintext của lab.
2. Ghi TLS error và server logs.
3. Đổi sang 5671 TLS listener có certificate hợp lệ/truststore đúng.
4. Xác minh `openssl s_client` rồi AMQP login.

**Kỳ vọng:** TLS handshake error ở cấu hình sai; không được bật `trust-all` để che mismatch.

### Kịch bản 5 — AMQP login bị từ chối

1. Sử dụng user lab với password sai hoặc vhost không được cấp.
2. Xác minh DNS/TCP/TLS vẫn PASS.
3. Đọc AMQP auth failure log; không ghi password.
4. Sửa user/permission đúng scope, test login và routing.

**Kỳ vọng:** lỗi auth/vhost **sau** khi TCP established; không phải connect refused.

### Kịch bản 6 — Broker chưa sẵn sàng sau restart

1. Restart **broker lab đơn node** hoặc một node staging đã được phê duyệt.
2. Quan sát process/container status, `listeners`, logs và TCP probe theo thời gian.
3. Ghi thời gian từ process start tới first successful AMQP login.
4. Kiểm tra producer recovery/backoff và consumer registration.
5. Nếu cluster staging quorum, chỉ dừng node được chứng minh an toàn; không thực hiện nếu không có runbook.

**Kỳ vọng:** có thể thấy refusal/timeout tạm thời trước listener, sau đó recover; không đòi business SLA chỉ từ Pod Running.

### Kịch bản 7 — AMQP OK nhưng queue unavailable

1. Chỉ trong cluster staging, ngừng đủ quorum members của queue test để mất majority **theo kế hoạch phục hồi đã duyệt**.
2. Kiểm tra TCP/AMQP login vẫn có thể PASS ở một số nodes.
3. Quan sát publisher confirm outcomes, queue/quorum status và consumer behavior.
4. Phục hồi majority, đối soát messages/event IDs.
5. Không reset/force recovery trong bài thực hành.

**Kỳ vọng:** làm rõ sự khác biệt giữa broker listener và queue availability.

### Kịch bản 8 — Kubernetes wrong Service targetPort

1. Trong namespace lab, tạo Service thử nghiệm với `targetPort` không có listener.
2. Xem DNS/EndpointSlice và `nc`.
3. Sửa targetPort theo listener; xác minh client.
4. Không sửa operator-managed production Service.

**Kỳ vọng:** DNS có thể PASS nhưng TCP FAIL vì mapping; nguyên nhân không nằm ở Java password.

## 41. Bảng nghiệm thu từng phép thử

| Test | DNS | TCP | TLS | AMQP | Queue/business | Kỳ vọng |
| --- | --- | --- | --- | --- | --- | --- |
| Healthy plaintext lab | PASS | PASS | N/A | PASS | PASS | Publish/consume test thành công |
| Unknown hostname | FAIL | Not reached | Not reached | Not reached | Not reached | `UnknownHostException` |
| Wrong non-listening port | PASS | Refused hoặc hạ tầng timeout | Not reached | Not reached | Not reached | `ConnectException`/timeout |
| Firewall DROP | PASS | Timeout thường gặp | Not reached | Not reached | Not reached | Chẩn đoán network |
| TLS to plaintext port | PASS | PASS | FAIL | Not reached | Not reached | Handshake fail |
| Untrusted server CA | PASS | PASS | FAIL | Not reached | Not reached | PKIX/verify fail |
| Bad password | PASS | PASS | PASS nếu dùng | FAIL | Not reached | `ACCESS_REFUSED` |
| Wrong vhost permission | PASS | PASS | PASS nếu dùng | FAIL | Not reached | Access denied |
| Queue declaration mismatch | PASS | PASS | PASS nếu dùng | Login PASS | FAIL at channel | `PRECONDITION_FAILED` |
| Missing quorum queue majority | PASS | PASS | PASS nếu dùng | Login có thể PASS | Queue unavailable | Confirms/processing failure |
| Wrong binding with mandatory | PASS | PASS | PASS nếu dùng | PASS | Unroutable | `basic.return` |
| Broker startup incomplete | PASS tùy DNS | Fail có thể | Not reached | Not reached | Not reached | Startup evidence |
| Stale DNS one backend | PASS, wrong/stale IP | Intermittent fail | Variable | Variable | Variable | Per-IP diff |

Không ép mọi test dùng cùng exception tuyệt đối; network/CNI/runtime có thể tạo các kiểu từ chối kết nối khác nhau khi port chưa sẵn sàng. Kết luận dựa vào **tầng nào PASS và tầng nào FAIL**, không chỉ tên exception.

## 42. Bài tập xử lý sự cố theo dấu vết

### Tình huống A

```text
Application:
  java.net.ConnectException: Connection refused

DNS:
  rabbitmq.internal -> 10.10.0.21

TCP:
  nc -vz 10.10.0.21 5672 -> refused
  nc -vz 10.10.0.21 5671 -> succeeded

Broker:
  listeners -> AMQP TLS on 5671 only
```

**Phân tích:** lỗi port/TLS scheme, không phải DNS hoặc password. Sửa app dùng AMQPS cổng 5671 và trust CA/hostname đúng. Sau đó phải kiểm tra AMQP login và business flow.

### Tình huống B

```text
Application:
  ACCESS_REFUSED - Login was refused ...

DNS:
  PASS
TCP 5671:
  PASS
TLS:
  PASS

Change:
  AMQP password rotated 8 minutes earlier
  App pod was not restarted/reloaded
```

**Phân tích:** khả năng cao app còn credential cũ khi reconnect. Xác minh secret reference/version và auth logs, rollout từng pod theo overlap plan. Không mở Management port hoặc thay firewall.

### Tình huống C

```text
Pods:
  RabbitMQ pod A Running but not Ready
  RabbitMQ pod B Running and Ready
  RabbitMQ pod C Pending due to PVC attach error

Cluster:
  orders.created.q quorum 3 members
  only B online

Spring:
  newConnection() may succeed on B
  publish confirm times out
```

**Phân tích:** không phải một TCP refusal tổng quát, mà queue thiếu majority và storage/node readiness cần khôi phục. Không restart B, không xóa PVC C. Khôi phục members/majority và đối soát events.

### Tình huống D

```text
Windows laptop:
  Test-NetConnection rabbitmq.local -Port 5672 -> True

Production pod:
  UnknownHostException: rabbitmq.local
```

**Phân tích:** laptop và pod có DNS/network khác nhau. Kiểm tra FQDN/namespace/resolver trong Pod; thành công trên laptop không chứng minh application cluster environment tương đương.

### Tình huống E

```text
AMQP login: PASS
Passive queue declare: NOT_FOUND
Publisher confirm: ACK
Mandatory publish: RETURNED
```

**Phân tích:** vấn đề topology/routing, không phải DNS/TCP/TLS. Một message không route vào queue hợp lệ có thể được broker ACK publish nhưng returned theo mandatory contract. Sửa exchange/binding/queue và giữ outbox; không đánh dấu giao dịch business thành công trước khi có bằng chứng.

## 43. Câu hỏi tự kiểm tra

1. Vì sao TCP `ECONNREFUSED` khác `ACCESS_REFUSED` của AMQP?
2. `UnknownHostException` xảy ra ở tầng nào?
3. Trong TCP SYN, RST và timeout có ý nghĩa gì?
4. Vì sao một middlebox/LB có thể làm `Connection refused` dù RabbitMQ không phát RST trực tiếp?
5. Tại sao kiểm tra DNS trên laptop không đủ cho application trong Kubernetes?
6. Khác nhau giữa `getent` và `dig` khi `/etc/hosts` có mapping?
7. A/AAAA records có thể gây lỗi ngắt quãng bằng cách nào?
8. `localhost` trong Docker app container trỏ về đâu?
9. Tại sao `rabbitmq:15672` không dùng làm AMQP endpoint?
10. Port 5671 và 5672 khác gì?
11. RabbitMQ Prometheus plugin thường dùng cổng nào?
12. Vì sao `nc -vz` success không xác nhận AMQP user login?
13. Vì sao `openssl s_client` success không xác nhận queue có majority?
14. `listeners.tcp = none` có ảnh hưởng thế nào tới client còn dùng 5672?
15. Listener chỉ bind `127.0.0.1` có nhận được kết nối từ VM khác không?
16. Khi `rabbitmq-diagnostics ping` PASS, Java app từ Pod khác có chắc connect được không?
17. Port đang bị process khác chiếm tạo dấu hiệu nào trong startup logs?
18. Docker `ports` ánh xạ host:container khác service DNS thế nào?
19. Service selector sai trong Kubernetes làm gì với EndpointSlice?
20. Pod `Running` và `Ready` khác nhau thế nào?
21. Vì sao NetworkPolicy có thể tạo timeout hoặc refused tùy implementation?
22. Khi LB có ba targets mà một target lỗi, nên test ra sao?
23. Vì sao `SSLHandshakeException` không giải quyết bằng thay AMQP password?
24. Làm sao phân biệt trusted CA issue với SAN hostname mismatch?
25. TLS terminate tại LB khác TCP passthrough ở điểm nào?
26. Vì sao `guest` mặc định không thích hợp cho client remote?
27. AMQP `connection.close` và `channel.close` khác gì về thời điểm/lỗi?
28. RabbitAdmin auto-declare thiếu `configure` tạo lỗi ở tầng nào?
29. Vì sao một quorum queue thiếu majority có thể xảy ra khi TCP listener vẫn mở?
30. Publisher confirm ACK có chứng minh consumer COMMIT không?
31. Vì sao cần `mandatory=true` và `basic.return` khi kiểm tra routing?
32. Spring Boot `addresses` có thể làm cặp `host/port` trong file khác bị bỏ qua không?
33. Spring `@RabbitListener` có thể chưa chạy dù HTTP actuator health trả 200 không?
34. Tăng retry frequency vô hạn có giúp broker vừa restart phục hồi không?
35. AMQP heartbeat dùng để phát hiện loại lỗi nào?
36. Vì sao cần phân biệt connect timeout và AMQP handshake timeout?
37. Khi certificate/credential rotation xảy ra, cần đối chiếu những artifact nào?
38. Vì sao không được xóa PVC để “reset kết nối” RabbitMQ?
39. Incident được đóng khi TCP connect OK hay khi business SLO và data reconciliation đã phục hồi?
40. Những loại metric nào giúp phân loại DNS/TCP/TLS/AMQP failures?

## 44. Ghi nhớ

**“RabbitMQ kết nối bị từ chối” không phải một chẩn đoán đầy đủ.** Hãy xác định **tầng hỏng sớm nhất** và dùng phép thử phù hợp:

- **DNS:** hostname không phân giải hoặc trả IP sai/stale → `UnknownHostException`, `NXDOMAIN`, `SERVFAIL`.
- **TCP:** đã có IP nhưng port không có listener/active reject → `ECONNREFUSED`; thiếu phản hồi kịp → `connect timed out`.
- **Port/giao thức:** 5672 thường là AMQP plaintext, 5671 thường là AMQP over TLS; 15672 là HTTP Management, không phải AMQP.
- **TLS:** TCP thành công nhưng handshake thất bại → kiểm tra CA/SAN/hostname, certificate expiry, mTLS, cipher và proxy termination.
- **AMQP:** TCP/TLS thành công nhưng broker từ chối login/vhost hoặc channel declaration → kiểm tra user, permissions, credentials, queue type và close reason.
- **Broker readiness:** container Running, TCP listener và AMQP login **không bảo đảm** quorum queue, routing, publisher confirm hay consumer business COMMIT đã đạt.
- **Ứng dụng:** Java/Spring AMQP cần reconnect/backoff có kiểm soát, xử lý `IN_DOUBT`, publisher confirms/mandatory returns, ACK sau business COMMIT và idempotency.

Thực hiện kiểm tra từ **cùng nguồn mạng với ứng dụng lỗi**, ghi hostname, resolved IP, port, protocol, timestamp và root exception; sau đó đối chiếu listeners, Pod/Service/EndpointSlice, LB/firewall, TLS và RabbitMQ logs. **Không reset cluster, purge queues, xóa PVC, mở guest remote hoặc tắt TLS verification** để làm một check chuyển xanh. Phục hồi chỉ hoàn tất khi **đường kết nối, luồng message và business SLO** đều được xác minh.

## Tài liệu tham khảo chính thức

### RabbitMQ

- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Troubleshooting Network Connectivity](https://www.rabbitmq.com/docs/troubleshooting-networking)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Heartbeats](https://www.rabbitmq.com/docs/heartbeats)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)

### Java, Spring và Kubernetes

- [Java SE — Socket API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/Socket.html)
- [Java SE — InetAddress API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — AMQP/RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — Pod Lifecycle / Conditions](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
