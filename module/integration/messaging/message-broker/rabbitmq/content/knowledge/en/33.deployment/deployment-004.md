# DNS, hostname và địa chỉ mà client có thể truy cập

## 1. Bối cảnh: broker chạy rồi, vì sao ứng dụng vẫn không kết nối được?

Một nhóm triển khai RabbitMQ trên ba máy `mq-1`, `mq-2` và `mq-3`. Lệnh `rabbitmqctl cluster_status` hiển thị đủ ba node. Trong container của broker, `rabbitmq-diagnostics ping` trả lời thành công. Tuy nhiên, `Order Service` chạy trên laptop hoặc một Kubernetes namespace khác liên tục báo:

```text
java.net.UnknownHostException: rabbitmq
java.net.ConnectException: Connection refused
com.rabbitmq.client.AuthenticationFailureException: ACCESS_REFUSED
javax.net.ssl.SSLHandshakeException: No subject alternative DNS name matching ...
```

Bốn lỗi này có thể xuất hiện ở **bốn tầng khác nhau**: DNS, kết nối TCP/listener, xác thực AMQP và xác minh danh tính TLS. Việc broker khỏe trong cluster không chứng minh đường từ **process của client** đến đúng AMQP endpoint đã hoạt động.

Bài thuộc chương **Triển khai** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module hướng đến xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing và Java/Spring AMQP, đi kèm publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và vận hành cụm.

**Sau bài học, bạn có thể:**

1. Phân biệt **OS hostname**, **Erlang nodename**, **địa chỉ broker lắng nghe** và **hostname/port mà AMQP client phải dùng**.
2. Xác định khi nào dùng `localhost`, tên Docker Compose service, Kubernetes Service DNS, headless Service, FQDN hoặc load balancer.
3. Giải thích các loại lỗi `UnknownHostException`, `Connection refused`, `timeout`, `ACCESS_REFUSED` và lỗi TLS hostname verification.
4. Cấu hình Java Client và Spring Boot/Spring AMQP truy cập đúng endpoint, có phương án reconnect khi node thay đổi.
5. Thiết kế DNS/TLS/NetworkPolicy/health checks hợp lý cho môi trường nhiều node và nhiều hệ thống.
6. Thực hiện checklist preflight, thử nghiệm thực tế từ client runtime và lập runbook khi triển khai/đổi địa chỉ broker.

## 2. Bốn tên/địa chỉ hay bị nhầm lẫn

| Khái niệm | Ví dụ | Ai dùng? | Không đồng nghĩa với |
| --- | --- | --- | --- |
| **OS hostname** | `mq-1` | Hệ điều hành, DNS, công cụ quản trị. | AMQP endpoint public cho tất cả clients. |
| **Erlang/RabbitMQ nodename** | `rabbit@mq-1` hoặc `rabbit@mq-1.internal.example` | RabbitMQ nodes và Erlang CLI/distribution. | Username RabbitMQ hoặc AMQP connection URI. |
| **Listener bind address** | `0.0.0.0:5672`, `10.0.0.12:5671` | Broker mở socket trên interface/port. | Hostname mà client từ nơi khác phân giải được. |
| **Client-facing hostname/endpoint** | `amqp.internal.example:5671` | Java Client, Spring AMQP, load balancer, DNS của ứng dụng. | Bắt buộc phải bằng nodename của queue leader. |
| **Broker management endpoint** | `https://mq-admin.internal.example:15671` | Người vận hành, Management API/UI nếu plugin bật. | AMQP endpoint để publish/consume. |

Ví dụ một node có thể có:

```text
OS hostname:               mq-1
RabbitMQ nodename:         rabbit@mq-1.internal.example
AMQP listener (trên node): 0.0.0.0:5672
TLS listener (trên node):  0.0.0.0:5671
Service DNS cho Java:      orders-mq.internal.example
External Load Balancer:    orders-mq.internal.example:5671
Management API:            mq-admin.internal.example:15671
```

Những giá trị này có thể liên quan nhau nhưng **không bắt buộc giống nhau**. `0.0.0.0` nghĩa là socket bind trên mọi interface IPv4 phù hợp; nó **không** phải hostname để client kết nối. `rabbit@mq-1...` là node identity dùng cho cluster, **không** phải `spring.rabbitmq.host`.

### Không có “advertised.listeners” kiểu Kafka cho AMQP 0-9-1

RabbitMQ không tự yêu cầu Java AMQP 0-9-1 client khám phá toàn bộ cluster nodes từ broker và thay đổi host theo một cấu hình `advertised.listeners` kiểu Kafka. Client kết nối tới **địa chỉ mà ứng dụng được cấu hình**, một danh sách addresses hoặc một proxy/LB. Khi node mất, client muốn reconnect đến node khác phải có **đường truy cập thực sự**, cấu hình địa chỉ/độ bền connection phù hợp và xử lý recovery.

RabbitMQ broker có thể route publish/consume từ node mà client đang kết nối đến nơi đặt queue leader trong cluster. Do đó Java client **không nhất thiết** phải biết nodename của leader; client chỉ cần một endpoint khỏe, có quyền truy cập đúng vhost và cluster vẫn phục vụ queue tương ứng.

## 3. Bản đồ đường đi từ ứng dụng tới RabbitMQ

```mermaid
flowchart LR
    A["Spring Boot / Java app"] --> DNS["DNS resolver của môi trường client"]
    DNS --> E["Client-facing endpoint: amqp.internal.example:5671"]
    E --> LB["TCP Load Balancer / Service"]
    LB --> N1["Broker mq-1"]
    LB --> N2["Broker mq-2"]
    LB --> N3["Broker mq-3"]
    N1 <--> N2
    N2 <--> N3
    N1 <--> N3
    N2 --> Q["Quorum queue leader/member(s)"]
```

Sơ đồ thể hiện **ba mặt phẳng độc lập**:

1. **DNS:** từ nơi client chạy, tên dịch vụ phải được phân giải đúng thành địa chỉ có thể route.
2. **TCP/TLS/AMQP:** port, firewall, listener, chứng chỉ và user/vhost phải đúng.
3. **Cluster/queue:** broker nodes liên lạc được với nhau và queue cần dùng có leader/majority healthy.

Một health check TCP chỉ chứng minh mặt phẳng thứ hai ở mức socket; nó không đảm bảo quorum queue đủ majority, binding chính xác hoặc consumer đã xử lý message.

## 4. DNS resolution phụ thuộc vị trí client

Tên `rabbitmq` không có nghĩa toàn cục. Trong Docker Compose, đó có thể là DNS service name **chỉ tồn tại trong network của Compose**. Trong Kubernetes, `rabbitmq.default.svc.cluster.local` có thể tồn tại **chỉ trong cluster DNS**. Trên máy phát triển, tên `localhost` trỏ về **chính máy/process network namespace của client**, không phải broker từ xa.

| Client ở đâu? | Broker ở đâu? | Tên/địa chỉ thường phù hợp | Nhầm lẫn phổ biến |
| --- | --- | --- | --- |
| Ứng dụng chạy trực tiếp trên máy có broker | Cùng host và listener cho loopback | `localhost:5672` (lab) | Dùng `localhost` trên máy khác. |
| Container ứng dụng cùng Docker Compose network | Container `rabbitmq` | `rabbitmq:5672` | Dùng `localhost` từ container ứng dụng. |
| Ứng dụng trên host truy cập container broker có publish ports | Docker host | `localhost:5672` nếu map port tương ứng | Dùng tên service `rabbitmq` từ host không có DNS nội bộ. |
| Pod ứng dụng trong Kubernetes | RabbitMQ qua ClusterIP Service | `rabbitmq.<ns>.svc.cluster.local:5672` | Dùng pod IP thay vì Service DNS ổn định. |
| Pod RabbitMQ cần tìm peer trong StatefulSet | Headless Service riêng | Tên DNS riêng của từng pod, nếu deployment/operator thiết kế như vậy | Dùng client-facing LB làm Erlang nodename. |
| Ứng dụng ngoài Kubernetes | Broker trong Kubernetes | FQDN private/public tới LoadBalancer/Ingress TCP/proxy | Dùng `*.svc.cluster.local` từ máy ngoài cluster mà không có DNS/routing. |
| Ứng dụng ở mạng VPN khác | Broker nội bộ | Private FQDN có DNS/routing/ACL phù hợp | Tên resolve thành private IP mà mạng client không route được. |

**Kiểm tra DNS từ chính nơi Java process chạy.** `nslookup` trên laptop hoạt động không chứng minh `getent hosts` trong pod ứng dụng cũng trả được kết quả. Container, VM, pod và máy host có thể dùng DNS servers, search domains, network policies và split-horizon DNS khác nhau.

### 4.1. FQDN, short name, CNAME, A/AAAA

- **FQDN** như `mq-1.internal.example` cho phép định danh ổn định hơn khi nhiều mạng có search suffix khác nhau.
- **Short name** như `mq-1` chỉ phân giải đúng nếu DNS suffix hoặc host mapping được cấu hình.
- **A record** ánh xạ hostname → IPv4; **AAAA record** → IPv6. Nếu DNS trả IPv6 mà listener/network chỉ hỗ trợ IPv4, client có thể thử địa chỉ không dùng được trước khi fallback.
- **CNAME** cho phép bí danh dịch vụ trỏ tới một tên canonical khác; không tự chứng minh IP đích khỏe hoặc TLS certificate hợp lệ.
- **TTL DNS** điều khiển thời gian cache đề xuất, nhưng JVM, container runtime, OS và proxy có caching riêng. Không dùng TTL thấp như một cam kết chuyển tuyến tức thời.

Trên client Java, việc thiết lập connection mới thường phải resolve hostname ở lần kết nối đó; **connection TCP đã mở không tự chuyển sang IP khác khi DNS record thay đổi**. Muốn chuyển endpoint đang sử dụng cần kế hoạch drain/reconnect/rolling restart theo kiến trúc.

### 4.2. Node names: dùng shortname hay longname nhất quán

RabbitMQ nodename thường mang dạng `rabbit@hostname`. Với môi trường có FQDN, tổ chức có thể chọn longnames:

```text
rabbit@mq-1.internal.example
rabbit@mq-2.internal.example
rabbit@mq-3.internal.example
```

Các node và CLI cần thống nhất cơ chế **shortname/longname**, hostname resolution và Erlang cookie. Môi trường dùng longnames có thể cần cấu hình `RABBITMQ_USE_LONGNAME=true` và nodename tương ứng theo version/packaging. Kiểm tra bằng `rabbitmq-diagnostics status` và `rabbitmqctl cluster_status`.

**Không tự đổi hostname/nodename của một node đang chứa data** chỉ để làm đẹp DNS hoặc đổi cách đánh địa chỉ. Node identity có quan hệ với metadata/storage/cluster membership; đổi tùy tiện có thể khiến broker không nhận state cũ hoặc xuất hiện như một node mới. Phải theo quy trình migrate/replace node được phiên bản/Operator hỗ trợ.

## 5. Listener, port, firewall và NAT: DNS đúng vẫn có thể không kết nối

RabbitMQ cần listener phù hợp và mạng cho phép client đi tới listener ấy. Các port mặc định phổ biến:

| Port | Giao thức/chức năng | Đối tượng truy cập | Cảnh báo |
| --- | --- | --- | --- |
| `5672/TCP` | AMQP 0-9-1 không TLS theo cấu hình thường gặp. | Java/Spring client trong mạng lab hoặc vùng tin cậy theo chính sách. | Không truyền credential plaintext qua mạng không tin cậy. |
| `5671/TCP` | AMQP over TLS nếu listener TLS được bật. | Java/Spring AMQPS client. | DNS name/SAN/CA/hostname verification phải khớp. |
| `15672/TCP` | Management HTTP nếu plugin và listener phù hợp được bật. | UI/HTTP API. | Không dùng như port AMQP; kiểm soát tài khoản và mạng. |
| `15671/TCP` | Management HTTPS khi cấu hình listener HTTPS. | UI/HTTP API qua TLS. | Không tự bật chỉ vì `5671` đang hoạt động. |
| `15692/TCP` | Prometheus plugin HTTP metrics nếu được bật/cấu hình. | Prometheus scraper. | Không tùy tiện expose ra internet. |
| `5552/TCP` | RabbitMQ Stream protocol mặc định phổ biến khi plugin/listener bật. | Stream clients. | Không phải AMQP 0-9-1. |
| `4369/TCP` | EPMD cho Erlang node discovery. | RabbitMQ peers/CLI tương ứng. | **Không** mở public để “sửa lỗi client 5672”. |
| `25672/TCP` | Erlang distribution thường gặp của RabbitMQ nodes. | Cluster peers/CLI. | Có thể đổi theo port configuration; thuộc mạng nội bộ cụm. |

Các port trên là **giá trị phổ biến, không phải trạng thái mặc định đã bật trong mọi deployment**. Hãy đọc listeners thật từ node:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
```

Trên broker có `listeners.tcp.default = 5672`, một cấu hình minh họa trong `rabbitmq.conf`:

```ini
# Mẫu dành cho mạng lab/private; production cần chính sách TLS/firewall.
listeners.tcp.default = 5672
```

Nếu cần TLS, phải **cấu hình listener TLS và chứng chỉ** theo đúng phiên bản RabbitMQ, không chỉ đổi Java port từ 5672 sang 5671. Trường hợp cần AMQP qua proxy, xác định rõ TLS termination tại proxy hay TLS pass-through đến broker; nó ảnh hưởng hostname trong chứng chỉ, client trust store và khả năng nhìn thấy danh tính client.

### 5.1. Ba lớp địa chỉ trên cùng một kết nối

```text
Tên app được cấu hình:   orders-mq.internal.example:5671
DNS trả về:              10.20.30.10
Load Balancer VIP:       10.20.30.10:5671
Broker backend:          10.20.4.21:5671 (mq-1)
Node Erlang identity:    rabbit@mq-1.internal.example
```

App **không cần cấu hình** `rabbit@mq-1.internal.example` để publish. Nó cần TCP/TLS tới `orders-mq.internal.example:5671`. Nếu VIP route tới backend đúng nhưng security group chặn 5671, DNS vẫn có thể trả lời thành công. Nếu LB gửi tới backend dùng sai certificate hoặc backend không có listener TLS, TCP mở nhưng TLS handshake vẫn có thể thất bại.

### 5.2. NAT và port mapping không thay đổi bên trong container

Khi Docker dùng `ports: ["127.0.0.1:5673:5672"]`:

- **Host** có thể kết nối `127.0.0.1:5673`.
- **Container khác trong cùng Docker network** thường dùng `rabbitmq:5672`.
- `5673` là host-side published port; **bên trong broker vẫn nghe `5672`**.
- Một máy ở ngoài host **không** kết nối được host-mapped port bị bind vào `127.0.0.1` của Docker host; nếu muốn truy cập từ xa, cần ingress/listener an toàn và firewall policy tương ứng.

Đừng dùng `host.docker.internal`, `localhost` hoặc host IP theo thói quen mà không xét vị trí của process client. Những tên đó có semantics khác nhau theo Docker Desktop, Linux và network mode.

## 6. Docker Compose: tên service chỉ dùng trong network phù hợp

Ví dụ nhỏ có RabbitMQ và một Java service dùng cùng Compose network. File `compose.yaml` **chỉ dành cho lab**:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: mq-lab
    environment:
      RABBITMQ_DEFAULT_USER: ${RABBITMQ_USER:?required}
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?required}
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

  orders:
    image: example/orders-service:local
    depends_on:
      rabbitmq:
        condition: service_healthy
    environment:
      SPRING_RABBITMQ_HOST: rabbitmq
      SPRING_RABBITMQ_PORT: "5672"
      SPRING_RABBITMQ_USERNAME: ${RABBITMQ_USER:?required}
      SPRING_RABBITMQ_PASSWORD: ${RABBITMQ_PASSWORD:?required}

volumes:
  rabbitmq-data:
```

Trong network Compose mặc định, service `orders` có thể phân giải `rabbitmq`, dù container broker có `hostname: mq-lab`. **Docker Compose service name** là tên phù hợp cho container client trong cùng network. Khi chạy `Order Service` trực tiếp trên host thay vì trong Compose, thông thường cấu hình là `localhost:5672` theo host port mapping ở ví dụ, không phải `rabbitmq:5672`.

Những lưu ý:

- `rabbitmq:4-management` chỉ minh họa image family; production nên **pin phiên bản đã kiểm thử/digest**, cấu hình volume, monitoring, TLS và update policy. Không giả định tag trôi là nguồn triển khai bất biến.
- `RABBITMQ_DEFAULT_USER/PASS` thường phục vụ **bootstrap** của broker mới. Thay environment vars trên volume đã có data **không bảo đảm** cập nhật password cho user đang tồn tại; rotation credential cần quy trình riêng.
- Không commit file `.env` chứa password thật, dù Compose có cú pháp `${...}`. Secret store, CI variables và quyền Docker host vẫn cần bảo vệ.
- `depends_on: condition: service_healthy` giúp chờ broker process có tín hiệu health, nhưng **không** bảo đảm topology, user/vhost, quorum và business flow đã sẵn sàng. Ứng dụng vẫn cần reconnect/retry an toàn.
- Đừng đổi `hostname`/volume của broker có data chỉ để thuận tiện DNS; RabbitMQ nodename và state phải được quản lý nhất quán.

### 6.1. Kiểm tra từ đúng container

```bash
# Tên service rabbitmq nên được giải quyết từ container orders.
docker compose exec orders getent hosts rabbitmq

# Kiểm tra broker đã mở AMQP listener nào.
docker compose exec rabbitmq rabbitmq-diagnostics listeners

# Từ host (theo port mapping ở ví dụ).
curl --fail --silent --show-error http://127.0.0.1:15672/
```

`getent` có thể **không được cài** trong minimal/distroless image; lúc đó dùng `nslookup`, một Java diagnostic hoặc debug container được phép. Lệnh `curl` ở port Management HTTP có thể trả response/redirect/auth challenge tùy broker/plugin; một trang login hiển thị **không** chứng minh AMQP handshake và quyền publish thành công.

Nếu container orders không có sẵn (image demo chưa build), dùng một container debug trên **cùng network được ủy quyền**, không kết luận DNS nội bộ từ host. Không dùng password trong URL/lệnh chụp màn hình để thử Management API.

## 7. Kubernetes: Service DNS cho client, DNS riêng cho cluster members

Trong Kubernetes, có hai nhu cầu độc lập:

1. **Client discovery:** một Service đại diện cho các RabbitMQ pods đủ điều kiện nhận AMQP connections.
2. **Peer discovery/ổn định danh tính:** RabbitMQ pods/StatefulSet có địa chỉ riêng ổn định để các nodes tìm và nhận diện nhau.

Ví dụ namespace `messaging` và ba pods `mq-0`, `mq-1`, `mq-2`. Một tên DNS client-facing có thể là:

```text
rabbitmq-amqp.messaging.svc.cluster.local
```

Tên riêng của một pod trong StatefulSet/headless Service **có thể** là:

```text
mq-0.rabbitmq-nodes.messaging.svc.cluster.local
mq-1.rabbitmq-nodes.messaging.svc.cluster.local
mq-2.rabbitmq-nodes.messaging.svc.cluster.local
```

Các tên pod FQDN trên chỉ đúng nếu **StatefulSet name, serviceName, headless Service và DNS** được cấu hình tương ứng. Kubernetes namespace, search path và endpoint readiness cũng ảnh hưởng việc DNS record xuất hiện.

### 7.1. Mẫu Service dành cho AMQP clients

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rabbitmq-amqp
  namespace: messaging
spec:
  type: ClusterIP
  selector:
    app: rabbitmq
  ports:
    - name: amqps
      port: 5671
      targetPort: 5671
      protocol: TCP
```

Ví dụ này **không triển khai RabbitMQ**, không tạo StatefulSet, không bật TLS listener và không kiểm tra quorum. Nó chỉ định nghĩa Service AMQPS trỏ tới các pods có label `app: rabbitmq` và port `5671`. Nếu các pods không có listener TLS, kết nối vẫn lỗi dù DNS/Service có sẵn.

### 7.2. Headless Service phục vụ nhận diện từng pod

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rabbitmq-nodes
  namespace: messaging
spec:
  clusterIP: None
  selector:
    app: rabbitmq
  ports:
    - name: epmd
      port: 4369
      targetPort: 4369
    - name: distribution
      port: 25672
      targetPort: 25672
```

Đây chỉ là **hình minh họa cơ chế headless DNS** để từng pod có địa chỉ có thể tìm được; không phải bộ manifests triển khai cluster hoàn chỉnh. Các hình thức RabbitMQ peer discovery/operator có thể yêu cầu cấu hình **khác**, bao gồm service labels, readiness policy, security, TLS, DNS records và đặc điểm startup. Nếu dùng **RabbitMQ Cluster Operator**, hãy để operator quản lý Service/StatefulSet/peer discovery theo API được hỗ trợ; không ghi đè thủ công rồi mong reconciliation giữ nguyên thay đổi.

**Đừng đưa client ứng dụng vào headless peer Service chỉ vì nó trả nhiều pod IPs.** Client có thể thấy một pod chưa readiness hoặc thay đổi IP; client-facing Service/LB và health policy nên được thiết kế tách biệt. Trong nội bộ RabbitMQ, peer discovery thường có những yêu cầu đặc biệt lúc bootstrap, nên **readiness cho peers** cũng không nhất thiết giống **readiness cho client traffic**.

### 7.3. Pod ở namespace khác và máy ở ngoài cluster

Trong pod cùng namespace, `rabbitmq-amqp` có thể phân giải qua Kubernetes search suffix; khác namespace nên dùng tối thiểu `rabbitmq-amqp.messaging` hoặc FQDN `rabbitmq-amqp.messaging.svc.cluster.local`.

Một process ở **ngoài Kubernetes** thường không truy cập được ClusterIP/private `*.svc.cluster.local`. Khi cần kết nối từ mạng doanh nghiệp hoặc đám mây khác, cần Service `LoadBalancer`, VPN/private route, TCP ingress/controller hoặc một proxy được quản lý; DNS client-facing phải phân giải tới **địa chỉ mạng thực sự reachable** từ nơi client chạy.

**Không tự công bố Management, Erlang distribution hoặc AMQP plaintext ra internet.** Mỗi endpoint cần TLS, authentication, least-privilege permissions, firewall/NetworkPolicy và audit theo chính sách.

## 8. Spring Boot/Spring AMQP: cấu hình địa chỉ kết nối chính xác

Spring Boot thường cung cấp các thuộc tính `spring.rabbitmq.*` cho RabbitMQ AMQP 0-9-1. Chọn **một trong các mô hình** phù hợp:

### 8.1. Một endpoint ổn định qua Service hoặc Load Balancer

Ví dụ RabbitMQ có AMQP over TLS trên `rabbitmq-amqp.messaging.svc.cluster.local:5671`:

```yaml
# application.yml của ứng dụng Spring Boot 3.x.
spring:
  rabbitmq:
    host: rabbitmq-amqp.messaging.svc.cluster.local
    port: 5671
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    connection-timeout: 10s
    requested-heartbeat: 30s
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Điều kiện tiên quyết: broker/backend đúng vhost `orders`, listener TLS đã cấu hình, client trust CA tương ứng và chứng chỉ TLS hợp lệ cho **hostname được dùng để kết nối**. `verify-hostname: true` là yêu cầu quan trọng; **không tắt nó để che sai hostname/certificate**.

Trong deployment thực tế:

- `RABBITMQ_USERNAME`/`RABBITMQ_PASSWORD` phải lấy từ secret store/secret injection.
- `connection-timeout` áp dụng cho giai đoạn tạo connection theo ngữ nghĩa client/library; nó không phải SLA cho business processing.
- Heartbeat chỉ giúp phát hiện connection chết theo cơ chế AMQP; không làm queue mất quorum trở thành khả dụng.
- `mandatory`/returns và publisher confirms xác định kết quả publish tốt hơn, **không** tự đảm bảo consumer đã commit nghiệp vụ.
- Nếu `spring.rabbitmq.addresses` cũng được đặt, nó có thể được ưu tiên thay các trường `host`/`port`; kiểm tra cấu hình thực tế thay vì nhìn một file duy nhất.

### 8.2. Nhiều node addresses cho connection/recovery

Với môi trường Java có thể đi tới các broker nodes riêng biệt, Spring Boot có thể dùng:

```yaml
spring:
  rabbitmq:
    addresses: "mq-1.internal.example:5671,mq-2.internal.example:5671,mq-3.internal.example:5671"
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
```

Danh sách `addresses` cho connection factory biết **những endpoint có thể thử khi mở/reconnect**. Nó không tạo ba kết nối active đồng thời cho cùng một `RabbitTemplate`, không xác định queue leader và không tự đồng bộ client với `rabbitmqctl cluster_status`.

Các địa chỉ trong ví dụ phải:

1. Có DNS record giải được từ **runtime của ứng dụng**.
2. Có listener AMQPS và TLS certificate được tin cậy với **hostname tương ứng** (hoặc có cơ chế TLS termination hợp lệ).
3. Có network route/firewall cho phép kết nối TCP tới port 5671.
4. Thuộc cùng RabbitMQ cluster/vhost/schema mà ứng dụng kỳ vọng; không trộn hai clusters độc lập trong một danh sách như chúng là một cluster.

Nếu dùng một TCP load balancer ổn định, `host`/`port` đơn thường đơn giản hơn; nếu cần mô hình danh sách node, phải kiểm thử behavior phiên bản Spring AMQP/Java Client khi một địa chỉ lỗi hoặc DNS/IP thay đổi.

### 8.3. Những trường hợp cấu hình gây lỗi

| Cấu hình | Triệu chứng | Giải thích |
| --- | --- | --- |
| `host: localhost` trong Pod | `Connection refused` hoặc kết nối nhầm service. | `localhost` là network namespace của **pod/container**, không phải cluster RabbitMQ ở pod khác. |
| `host: rabbitmq` trong VM ngoài Docker | `UnknownHostException`. | Docker service DNS không tồn tại trong DNS của VM. |
| `host: rabbitmq-amqp.messaging.svc.cluster.local` trên laptop không có cluster DNS | `UnknownHostException`. | Tên `svc.cluster.local` thường chỉ dành cho Kubernetes internal DNS. |
| `addresses` gồm các nodes trên private IP không route được | Timeout trên một hoặc nhiều attempts. | Client cần **reachability**, không chỉ biết tên cluster member. |
| SSL bật nhưng broker chỉ nghe `5672` plaintext | TLS handshake fail/connection reset. | Client dùng sai protocol/port. |
| SSL tắt nhưng client kết nối `5671` TLS | Handshake/protocol error. | Hai bên không cùng giao thức. |
| Vhost `/` trong app nhưng queue ở `orders` | Queue “không tồn tại” hoặc access errors. | Vhost là không gian logic riêng. |
| `addresses` còn node đã decommission | Kết nối lại lâu hoặc failure rate cao. | Cần update config/address list và rollover clients. |

**Không đưa user/password vào AMQP URI** khi đã có cấu hình properties riêng, trừ khi hệ thống có secret reference/encoding/redaction phù hợp. URI có thể chứa thông tin nhạy cảm trong stack traces, logs, process arguments hoặc dashboard.

## 9. RabbitMQ Java Client: chọn address và kiểm tra kết nối

Ví dụ Java Client 5.x mở connection đến một trong ba nodes dùng TLS và default trust manager đã được hệ thống cung cấp. File `RabbitConnectionCheck.java`:

```java
package example.deployment;

import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.List;
import java.util.concurrent.TimeoutException;
import javax.net.ssl.SSLContext;

public final class RabbitConnectionCheck {
    private RabbitConnectionCheck() {}

    public static void main(String[] args)
            throws IOException, TimeoutException, GeneralSecurityException {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(requireEnv("RABBITMQ_USERNAME"));
        factory.setPassword(requireEnv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("orders");
        factory.setConnectionTimeout(10_000);
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        // Trust store hệ thống phải tin CA ký certificate của broker/LB.
        factory.useSslProtocol(SSLContext.getDefault());
        factory.enableHostnameVerification();

        List<Address> endpoints = List.of(
                new Address("mq-1.internal.example", 5671),
                new Address("mq-2.internal.example", 5671),
                new Address("mq-3.internal.example", 5671)
        );

        Connection connection =
                factory.newConnection(endpoints, "deployment-connectivity-check");
        try {
            System.out.println("AMQP connection established");
            // Cần test exchange/queue/permissions và business flow riêng.
        } finally {
            connection.close();
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

**Cách đọc ví dụ:**

- `ConnectionFactory.newConnection(endpoints, ...)` chọn một endpoint khả dụng theo hành vi của Java Client/version và kết nối; **không** mở cùng lúc ba connections để publish ba bản của mỗi message.
- `SSLContext.getDefault()` dùng cấu hình trust mặc định của JVM; nếu broker dùng private CA, cần cấp trust store đúng cách, không dùng “trust all certificates” trong production.
- `enableHostnameVerification()` yêu cầu TLS peer name khớp hostname client dùng; cả ba backend names phải được chứng chỉ/chains hỗ trợ nếu client truy cập trực tiếp từng node.
- `automaticRecovery` giúp khôi phục connection/topology theo khả năng của client, nhưng **không tự phát lại mọi publish chưa nhận confirm**. Ứng dụng phải xử lý unknown outcomes, bounded retry và idempotency.
- Connection thành công chỉ chứng minh DNS/TCP/TLS/AMQP auth/vhost ở mức kết nối. Một account có thể kết nối nhưng thiếu `write` trên exchange hoặc `read` trên queue.

Nếu có một LB tên `orders-mq.internal.example` thay vì ba node endpoints, thay `endpoints` bằng một `Address("orders-mq.internal.example", 5671)`; cert phải khớp tên LB khi TLS passthrough hoặc termination được thiết kế phù hợp. Đừng sửa hostname verification để vượt lỗi `No subject alternative DNS name`.

### 9.1. Java DNS cache và reconnect

JVM có thể cache kết quả DNS theo security properties/runtime settings. Khi đổi record, các kết nối đã mở vẫn có thể dùng socket cũ; new connections có thể chịu ảnh hưởng DNS caching của JVM, resolver/OS và proxy.

Trong môi trường dynamic infrastructure:

- Cấu hình FQDN ổn định qua Service/LB nếu có thể.
- Đảm bảo **reconnection logic** thực sự tạo connection mới và không tự giữ một IP literal cũ.
- Kiểm tra effective DNS/cache TTL của chính JVM và hạ tầng trước khi điều chỉnh; không áp một con số TTL “chuẩn RabbitMQ” cho mọi ứng dụng.
- Kết hợp rollout/connection drain theo thời điểm thay đổi backend.
- Không hardcode Pod IP hoặc container IP trong code Java.

### 9.2. TLS certificate xác định tính hợp lệ theo tên kết nối

Một chứng chỉ chỉ có SAN `DNS:mq-1.internal.example` **không** tự hợp lệ khi client kết nối `orders-mq.internal.example`. Nếu dùng hostname của load balancer, phải:

1. Cấp cert cho **tên LB** tại điểm TLS được terminate; hoặc
2. Có cấu trúc cert trên backend phù hợp với hostname client xác minh khi TLS passthrough; hoặc
3. Thiết kế TLS proxy/forwarding và trust chain đúng cơ chế bảo mật đã duyệt.

Certificate Common Name (CN) không phải giải pháp thay SAN trong các hệ thống TLS hiện đại. Đừng dựa vào một cert chỉ có CN và hy vọng mọi Java Client chấp nhận; thiết kế phải dùng SAN và hostname verification phù hợp.

## 10. Load balancer: tính sẵn sàng của TCP không phải của queue

Một TCP LB thường có một hostname/VIP ổn định, phân bổ **những connection mới** tới các RabbitMQ nodes được đánh giá healthy. Nó không tự load-balance **mỗi message** trên connection đã mở, vì AMQP client thường giữ connection/channels lâu dài.

```mermaid
flowchart LR
    APP["Spring Boot publisher"] --> DNS["orders-mq.internal.example"]
    DNS --> LB["TCP load balancer :5671"]
    LB --> M1["mq-1 :5671"]
    LB --> M2["mq-2 :5671"]
    LB --> M3["mq-3 :5671"]
    M1 --- M2
    M2 --- M3
    M1 --- M3
```

### 10.1. TCP health check chỉ kiểm tra một phần

| Check | Điều chứng minh | Điều **không** chứng minh |
| --- | --- | --- |
| DNS trả record | Tên được resolver phân giải. | IP reachable, TLS đúng, broker còn healthy. |
| TCP connect port 5671 thành công | Socket listener/proxy chấp nhận kết nối. | TLS handshake, user/vhost/queue readiness. |
| TLS handshake và hostname verification | Chứng chỉ và kênh TLS hợp lệ. | AMQP auth/permission hoặc queue có quorum. |
| AMQP connection/open vào vhost | Username/password/vhost được chấp nhận. | Exchange/queue/binding và business routing đúng. |
| Publish + correlated confirm/return | Broker xác nhận publish theo contract. | Consumer/DB side effect đã commit. |
| Consume + business processing/ACK | Đường xử lý end-to-end hoạt động. | Mọi queue khác của cluster có đủ majority. |

Nếu một quorum queue mất majority nhưng các broker nodes vẫn nhận TCP, LB có thể tiếp tục gửi connection tới chúng. **Không gọi TCP check “application-ready”**. Cần thêm queue-specific/application health và alerting, nhưng cũng phải cẩn trọng không làm LB loại tất cả nodes chỉ vì một queue nghiệp vụ bị lỗi.

### 10.2. Drain khi bảo trì một node

Trong bảo trì có kế hoạch:

1. Loại backend node khỏi danh sách **nhận kết nối mới** hoặc đưa vào LB drain mode.
2. Quan sát các AMQP connections cũ; chúng có thể tồn tại rất lâu, nên chỉ LB drain **không** đảm bảo node đã hết traffic.
3. Dùng cơ chế maintenance/drain của RabbitMQ version và kế hoạch chuyển leader/replicas theo đúng queue type, nếu cần.
4. Đợi các publishers hoàn thành confirms trong phạm vi có thể, consumers xử lý deliveries unacked và ứng dụng sẵn sàng reconnect.
5. Khi cần ngắt connection cũ, làm có kiểm soát: consumer redelivery và publisher confirm outcome unknown có thể xảy ra.
6. Kiểm tra client thực sự reconnect vào node khác, publish/consume vẫn đúng và backlog không vượt SLO.

**Không xóa RabbitMQ node khỏi cluster chỉ vì LB không còn gửi kết nối mới tới nó.** Cluster membership, quorum queue members và stream replicas phải được xử lý trước khi decommission node.

## 11. Quy trình chẩn đoán theo từng tầng, bắt đầu từ client

Một lỗi “không kết nối được RabbitMQ” cần được chia theo lớp. **Không** bắt đầu bằng `rabbitmqctl reset`, xóa volume, tạo cluster mới hoặc thay credential khi chưa biết lỗi ở đâu.

### Tầng 1 — Tên có được phân giải từ nơi client chạy?

Trong container/pod Linux có công cụ phù hợp:

```bash
getent hosts orders-mq.internal.example

# Tùy image, có thể dùng nslookup hoặc dig nếu chúng được cài sẵn.
nslookup orders-mq.internal.example
```

Trên Windows PowerShell:

```powershell
Resolve-DnsName orders-mq.internal.example
```

Đầu ra cần chỉ tới IP/VIP đúng môi trường. Nếu DNS trả nhiều A/AAAA records, đối chiếu từng địa chỉ với backend/hạ tầng thật. `UnknownHostException` thường liên quan tới không resolve được hostname hoặc DNS thất bại; nhưng phải kiểm tra **ở process namespace của client**, không chỉ ở máy cá nhân.

### Tầng 2 — Có route TCP tới đúng port?

Trong image Linux có `nc`:

```bash
nc -vz orders-mq.internal.example 5671
```

Trên Windows:

```powershell
Test-NetConnection orders-mq.internal.example -Port 5671
```

Nếu DNS hoạt động nhưng TCP timeout, kiểm tra network route, VPN, firewall, security group, Kubernetes NetworkPolicy, Service/Endpoints, LB backend và port mapping. Nếu **connection refused**, kiểm tra đúng IP/port, broker listener đã bật chưa và proxy/LB có backend lắng nghe không.

**TCP connect thành công không chứng minh AMQP đúng:** một HTTP/TLS listener khác cũng có thể mở port, hoặc proxy chấp nhận kết nối trước khi phát hiện broker không khỏe.

### Tầng 3 — TLS handshake và certificate hostname

Từ máy có OpenSSL phù hợp:

```bash
openssl s_client \
  -connect orders-mq.internal.example:5671 \
  -servername orders-mq.internal.example \
  -verify_hostname orders-mq.internal.example \
  -CAfile /path/to/ca.pem
```

Đây là công cụ **kiểm tra TLS**, không phải AMQP authenticated client. Xác minh certificate chain được tin cậy, SAN chứa hostname, thời hạn, issuer và cipher/TLS version được phép. Nếu dùng một internal CA, `-CAfile` phải trỏ tới certificate CA được duyệt; đừng bỏ hostname verification hay dùng trust-all.

Nếu LB terminate TLS và tiếp tục kết nối plaintext hoặc TLS tới backend, phải kiểm tra **cả hai chặng** theo sơ đồ hạ tầng. Chứng chỉ của LB có thể khớp `orders-mq.internal.example` nhưng chặng LB → broker vẫn có lỗi hoặc không được bảo vệ theo chính sách.

### Tầng 4 — Broker có listener và AMQP authentication hoạt động?

Trên broker được phép quản trị:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Tại client, mở một connection AMQP thực bằng Java/Spring hoặc một client test **được ủy quyền** với username/password/vhost đúng. Các kết quả cần được phân biệt:

- **TLS thành công, AMQP auth bị từ chối:** kiểm tra user, secret version, virtual host, authentication backend và loopback restriction.
- **AMQP connection thành công, publish thất bại:** kiểm tra quyền `write`, exchange, routing key/binding, queue type và topology owner.
- **AMQP connection thành công, consumer không nhận:** kiểm tra quyền `read`, queue name/vhost, số lượng consumers, backlog, binding và availability/quorum.
- **Một broker node kết nối được nhưng queue vẫn lỗi:** cluster membership và quorum queue voting members có thể chưa healthy; health check ứng dụng phải đi xa hơn TCP.

### Tầng 5 — Xác minh kết quả nghiệp vụ, không dừng tại connect

Với event test có `eventId` riêng:

1. Publish vào exchange/routing key đúng, ghi `messageId` và `correlationId`.
2. Theo dõi publisher confirm và returned message (nếu mandatory).
3. Xác minh consumer đọc từ queue đích, không phải một queue nhầm vhost.
4. Xác minh xử lý/commit và consumer acknowledgement theo contract.
5. Xem retries, DLQ, queue ready/unacked và latency end-to-end.

Khi test chạm production, **không phát dữ liệu giả có side effect nghiệp vụ**. Dùng namespace/vhost/queue test riêng hoặc luồng synthetic được hệ thống hỗ trợ và đánh dấu rõ.

## 12. Lệnh quan sát Docker/Kubernetes không phá trạng thái

### 12.1. Docker Compose

```bash
# Xem service/port mapping và process trạng thái.
docker compose ps

# Xem broker listeners và identity.
docker compose exec rabbitmq rabbitmq-diagnostics listeners
docker compose exec rabbitmq rabbitmq-diagnostics status

# Nếu service orders có sẵn getent:
docker compose exec orders getent hosts rabbitmq
```

Nếu một container app thuộc Compose project/network khác, tên `rabbitmq` có thể không resolve. Kiểm tra **network attachment** và project service DNS, không cố sửa vấn đề bằng cách hardcode IP container.

### 12.2. Kubernetes Services, EndpointSlices và pods

Các lệnh ví dụ giả định namespace `messaging` có Service `rabbitmq-amqp`, RabbitMQ pods có label `app=rabbitmq`:

```bash
kubectl -n messaging get svc rabbitmq-amqp
kubectl -n messaging describe svc rabbitmq-amqp
kubectl -n messaging get endpointslices \
  -l kubernetes.io/service-name=rabbitmq-amqp
kubectl -n messaging get pods -l app=rabbitmq -o wide
kubectl -n messaging get networkpolicy
```

Nếu một Service resolve được nhưng **không có ready endpoints**, kube-proxy/LB không có backend hợp lệ. Tìm nguyên nhân ở readiness, selector labels, pod status và operator configuration. Một Pod có port mở nhưng không đủ quorum có thể vẫn đáp ứng một TCP health probe; cần quyết định readiness policy dựa trên yêu cầu ứng dụng.

Từ một pod ứng dụng giả định ở namespace `orders`:

```bash
kubectl -n orders exec deploy/orders -- \
  getent hosts rabbitmq-amqp.messaging.svc.cluster.local
```

Đây là mẫu lệnh, chỉ chạy khi deployment `orders` thực sự tồn tại và image có `getent`. Với distroless/minimal image, dùng **debugging phương án được tổ chức cho phép** (ví dụ ephemeral debug container) mà không làm thay đổi image production chỉ để cài network tools.

Kubernetes NetworkPolicy có thể hạn chế cả egress từ namespace `orders` lẫn ingress vào pods RabbitMQ ở `messaging`. Với CNI/network platform đang chạy, xác minh policy được thực thi và traffic thực tế, không suy từ sự tồn tại của một YAML rule.

## 13. Các lỗi thường gặp và cách phân biệt

| Triệu chứng | Nguyên nhân có khả năng | Cách điều tra/khắc phục |
| --- | --- | --- |
| `java.net.UnknownHostException: rabbitmq` | Tên Docker Compose không tồn tại trong DNS của process. | Tìm đúng host context; dùng Service/LB FQDN khi client chạy ngoài Compose. |
| `UnknownHostException` với `*.svc.cluster.local` từ laptop | Không có cluster DNS/split DNS. | Dùng endpoint ngoài cluster qua VPN/LB được cấp phép. |
| DNS resolve thành IP cũ | TTL/cache trên JVM/OS/resolver hoặc record chưa đổi. | Kiểm tra cả authoritative DNS và DNS trong runtime, kết nối mới, DNS cache. |
| DNS trả đúng VIP nhưng connect timeout | Firewall, NetworkPolicy, routing, VPN hoặc LB không phục vụ. | Test TCP từ client, Service/EndpointSlices, security rules. |
| `Connection refused` tại `localhost:5672` trong container ứng dụng | Không có broker listener trong chính container đó. | Dùng tên Compose service hoặc Kubernetes Service DNS đúng. |
| Container host mở `5673` nhưng service nội bộ thử `5673` | Nhầm host port với container port. | Dùng `rabbitmq:5672` từ container cùng network. |
| TCP thành công nhưng TLS handshake fail | Sai protocol/port, CA không được tin, cert hết hạn hoặc SNI/SAN sai. | Kiểm tra TLS mode, CA, `openssl s_client` và client hostname. |
| `No subject alternative DNS name matching` | Client dùng alias/LB name không nằm trong cert SAN. | Cấp certificate đúng tên kết nối hoặc sửa FQDN theo thiết kế; không disable verification. |
| `ACCESS_REFUSED - Login was refused` | User/password sai, vhost sai, account không tồn tại, guest loopback restriction, backend auth khác. | Đối chiếu secret/backend/vhost; không in password ra logs. |
| `NOT_ALLOWED - access to vhost refused` | Tài khoản không có quyền vào vhost đích. | Kiểm tra user permissions và vhost đúng môi trường. |
| Connection mở, `basic.publish` bị từ chối | User thiếu write permission, exchange chưa có hoặc topology sai. | Kiểm tra permissions/write/exchange/routing. |
| RabbitAdmin khai báo queue bị lỗi | Account runtime thiếu configure, queue arguments không khớp. | Tách topology provisioning hoặc sửa đúng mismatch; không tự cấp admin. |
| Spring dùng host khác so với `application.yml` | `addresses`, env vars hoặc ConfigMap/secret override property. | Kiểm tra **effective configuration** an toàn, không expose password. |
| LB tiếp tục gửi tới Pod không sẵn sàng | Health check/EndpointSlice/selector thiếu điều kiện phù hợp. | Kiểm tra readiness/health policy và broker/application SLO. |
| Client vẫn kết nối IP cũ sau thay DNS | Connection TCP lâu dài không tự chuyển; JVM/proxy cache DNS. | Drain/reconnect/rolling rollout, xác minh connection endpoints. |
| `cluster_status` đúng nhưng Java không truy cập | Node internal network khỏe, client DNS/firewall/credential riêng bị lỗi. | Debug từ process client theo các tầng 1–5. |
| Xóa Pod mới khiến queue quorum không hoạt động | Queue chưa đủ voting members, leader/recovery vấn đề. | Kiểm tra queue placement/quorum health trước khi coi là DNS lỗi. |
| Management UI hoạt động nhưng AMQP không | Các plugin/listeners/ports khác nhau. | Kiểm tra AMQP listener riêng, không dùng 15672 cho Java AMQP. |
| Java dùng IPv6 rồi timeout | DNS AAAA, network route, listener chỉ IPv4. | Kiểm tra records/socket bind/IPv6 support đúng runtime; đừng hardcode IPv4 vô điều kiện. |
| Broker chạy trên host mới nhưng nodename thay đổi | Data volume/nodename mismatch, peer resolution sai. | Dùng operator/playbook replace node; không tự reset state production. |

### Phân biệt lỗi 403 HTTP và lỗi AMQP

Management API có authorization/tags/permissions riêng theo tài nguyên. Một user đăng nhập được Management UI có thể **chưa được cấp write permission** cho exchange cần publish; một AMQP user hợp lệ cũng không nhất thiết có quyền dùng Management UI. Kiểm tra đúng giao thức và role, không copy nguyên quyền administrator cho mọi service.

## 14. Thay đổi DNS, hostname hoặc node: kế hoạch chuyển đổi không gián đoạn

Giả sử hiện tại Java services kết nối `amqp-old.internal.example:5671` và hệ thống muốn chuyển sang `orders-mq.internal.example:5671`. Không nên chỉ sửa DNS rồi tuyên bố tất cả connections đã đổi: AMQP dùng TCP connection lâu dài, DNS caching và load balancer có thể giữ phiên cũ.

### 14.1. Trước thay đổi: ghi nhận baseline

1. Xác định **mục tiêu**: đổi alias client-facing, thay LB, đổi backend node hay thay cả RabbitMQ cluster? Bốn việc này có phạm vi ảnh hưởng khác nhau.
2. Kiểm tra cluster, quorum/stream replicas, queue leaders, memory/disk alarms và publisher/consumer backlog.
3. Liệt kê các ứng dụng, batch jobs, scripts, monitoring agents và integrations đang dùng hostname cũ.
4. Kiểm tra DNS từ từng client environment, network route, port listener, TLS certificate SAN và secret/vhost/permissions.
5. Xác định TTL/caching behavior của DNS resolvers và JVMs, LB connection draining, retry budgets và expected connection lifetime.
6. Chuẩn bị rollback target, cửa sổ theo dõi, người chịu trách nhiệm, cảnh báo confirm latency/error rate.

### 14.2. Chuyển một alias client-facing

Quy trình mẫu cho hai endpoints đều hợp lệ:

```mermaid
flowchart TD
    A["Cấu hình hostname mới + cert SAN"] --> B["DNS phân giải được từ clients"]
    B --> C["Test TCP + TLS + AMQP login"]
    C --> D["Canary Spring Boot/Java trên endpoint mới"]
    D --> E{"Publish/consume/confirm ổn?"}
    E -->|Không| F["Dừng rollout, điều tra và rollback canary"]
    E -->|Có| G["Rolling rollout phần còn lại"]
    G --> H["Drain connections dùng endpoint cũ"]
    H --> I{"Không còn client phụ thuộc cũ?"}
    I -->|Chưa| J["Kiểm kê batch jobs, stale config, DNS cache"]
    J --> H
    I -->|Đã xong| K["Thu hồi alias/backend cũ theo phê duyệt"]
```

**Tại sao cần canary?** Vì DNS lookup thành công không chứng minh certificate của từng backend khớp tên mới. Một broker có thể chấp nhận TCP/TLS và login nhưng user/vhost hoặc topology bị sai. Canary phải thử **một publish/consume có event ID test** hoặc các kiểm tra được tổ chức cho phép.

### 14.3. Chuyển backend node thay vì đổi public alias

Nếu `orders-mq.internal.example` đang trỏ LB và chỉ thay `mq-3` bằng `mq-4`, **giữ client DNS ổn định** thường đơn giản hơn:

1. Provision node mới với hostname/nodename, data volume và RabbitMQ/Erlang version hợp lệ.
2. Join/peer discovery theo quy trình version/operator.
3. Kiểm tra queue members/replicas và tính sẵn sàng sau khi thêm node.
4. Đưa node mới vào backend LB khi listener/TLS/AMQP health đạt yêu cầu.
5. Drain node cũ, di chuyển queue members/leader và client connections có kiểm soát.
6. Loại membership cũ theo runbook RabbitMQ, không tự `reset` node đang chứa dữ liệu cần thiết.
7. Xem lại DNS, monitoring targets, network allowlists và cert lifecycle.

Đây là **một đợt thay node**, không phải việc “DNS record update” đơn thuần. Nếu queue replication và membership bị bỏ qua, việc đổi backend có thể làm mất quorum dù người dùng vẫn resolve được hostname LB.

### 14.4. Rollback khi endpoint mới lỗi

- **Lỗi DNS/route/TLS trước canary:** giữ nguyên endpoint cũ, sửa cấu hình, không thay toàn bộ clients.
- **Canary mở connection nhưng publish lỗi:** kiểm tra quyền `write`, exchange/vhost/queue bindings; quay canary về endpoint cũ nếu nó còn khỏe và security policy cho phép.
- **Sau rollout có reconnect storm:** giảm tốc độ rollout, điều chỉnh bounded backoff/jitter, kiểm tra DNS cache, LB health và cluster resources.
- **Endpoint cũ đã decommission:** không tự dựng lại node cũ từ data volume hoặc reset cluster theo suy đoán. Dùng kế hoạch khôi phục đã được phê duyệt; nếu cần tạo endpoint mới, provision đúng identity/cert/queue placement.

Khi rollback, **publisher confirm chưa rõ kết quả** vẫn là một rủi ro. Không chuyển endpoint rồi tự retry mọi message bằng ID mới; giữ logical `eventId` và để consumer idempotent để xử lý duplicate.

## 15. Kết nối nhiều vùng mạng và nhiều cluster khác nhau

Không phải mọi nơi dùng RabbitMQ chung đều cần chung **cluster membership**. Nếu service ở Region B cần giao tiếp với RabbitMQ Region A qua WAN, lựa chọn:

| Mô hình | Khi phù hợp | Điều cần đảm bảo |
| --- | --- | --- |
| **Client B kết nối broker A qua private DNS/VPN** | Một workload phụ thuộc broker ở A, latency chấp nhận được. | Private DNS, TLS, firewall, retry, liên vùng outage và backlog. |
| **Client B dùng LB của cluster A** | Cần endpoint ổn định khi node A thay đổi. | LB TCP health/drain, hostname SAN, queue availability và reconnect. |
| **Mỗi region có RabbitMQ cluster riêng, kết nối Shovel/Federation/bridge** | Muốn cô lập lỗi và có luồng event giữa các hệ thống. | Cấu hình routing theo hướng, at-least-once/idempotency, retry/DLQ, capacity WAN. |
| **Một RabbitMQ cluster kéo rộng qua WAN** | Chỉ sau đánh giá rất kỹ RTT/partition/quorum và hướng dẫn version. | Network stability, majority, replication và operational blast radius; thường không phải lựa chọn mặc định. |

**Không đưa addresses của hai cluster độc lập vào một `spring.rabbitmq.addresses` list** để “failover” application một cách tự động. Cùng vhost name ở hai clusters không có nghĩa chúng có cùng message data, queues hoặc consumer state; một lần reconnect ngẫu nhiên có thể đưa publisher vào hệ thống khác mà không có replication contract.

### 15.1. DNS split-horizon và quyền truy cập

Một tên `orders-mq.example` có thể trả private IP cho clients trong VPN và public IP cho máy bên ngoài nếu tổ chức cấu hình split-horizon DNS. Điều đó có thể hợp lệ, nhưng cần:

- Xác minh DNS view **từ mỗi mạng** và route tới đúng listener.
- Bảo đảm TLS SAN/trust chain phù hợp với cùng hostname hoặc hostname của từng view.
- Không để client từ môi trường test vô tình trỏ vào production vì cùng short name.
- Tách vhost/user credentials theo môi trường, bảo vệ quyền `configure/write/read`.
- Kiểm tra failover của DNS/proxy và giá trị cache trên JVM thật.

Trong hệ thống nhiều namespace/cloud accounts, **FQDN và môi trường phải rõ ràng**, tránh tên ngắn `rabbitmq` trùng nhau khiến application publish nhầm cluster. Lỗi publish nhầm môi trường có thể nguy hiểm hơn một `Connection refused` dễ phát hiện.

## 16. Bảo mật trong thiết kế DNS và client endpoints

### 16.1. Đường truy cập tối thiểu

- Listener AMQP chỉ expose vào mạng mà ứng dụng cần; với WAN/public network cần TLS và kiểm soát firewall/LB.
- Management API, Prometheus endpoint, EPMD/Erlang distribution và AMQP là **những bề mặt truy cập khác nhau**. Không tự công bố tất cả cùng một rule.
- Dùng tài khoản service riêng theo ứng dụng/vhost, không dùng `guest` để kết nối từ xa. Tài khoản `guest` mặc định thường chỉ được phép từ loopback và không nên tắt bảo vệ này để giải quyết lỗi auth.
- Cấp `read`/`write`/`configure` tối thiểu theo tên queue/exchange, tách quyền topology provision khỏi runtime.
- Dùng secret manager/Kubernetes Secret với RBAC/encryption/rotation, không ghi password vào Docker image, Java source hoặc logs.
- Bảo vệ **Erlang cookie** riêng với AMQP password; không đưa cookie vào cấu hình Spring Boot.

### 16.2. TLS và hostname validation

| Mục tiêu | Thiết kế | Anti-pattern |
| --- | --- | --- |
| Xác minh server thực | Certificate SAN khớp hostname client kết nối, CA được tin cậy. | Tắt verify-hostname hoặc trust-all certificates. |
| Bảo mật đường truyền | TLS listener, cipher/protocol policy hợp lệ. | Chạy plaintext AMQP qua internet chỉ vì `5672` mở. |
| Thay backend an toàn | Cert/LB/SNI tương thích trước khi DNS/endpoint đổi. | Chuyển `CNAME` tới backend không có SAN phù hợp. |
| Giới hạn quyền | User theo app/vhost, least-privilege broker permissions. | Dùng một admin credential cho cả publisher và consumer. |
| Phân cách môi trường | Hostnames, DNS views, secrets và vhosts phân biệt rõ. | `rabbitmq` trỏ tùy môi trường mà không có inventory. |

Nên thử **hostname verification bằng chính Java Client hoặc Spring AMQP** ngoài công cụ OpenSSL, vì trust store/hostname verification của JVM có thể khác bộ CA mà OpenSSL đọc. Một OpenSSL handshake thành công không đảm bảo JVM có CA phù hợp.

### 16.3. Ngăn rò thông tin qua lỗi kết nối

Trong structured logs, có thể ghi service, endpoint hostname, cổng, vhost, environment, error class và correlation ID để điều tra; **không** ghi:

- `amqp://user:password@host` có credential.
- Spring `Environment` hoặc toàn bộ config values chưa redact.
- PEM private key, client certificate key, Erlang cookie, access tokens.
- Body message chứa dữ liệu nghiệp vụ nhạy cảm chỉ để “test connectivity”.

Nếu connection fails do hostname, log hostname/port/exception type, không dump toàn bộ TLS connection URI kèm secret.

## 17. Ma trận kiểm thử triển khai: đúng từ DNS tới business flow

Các ca lỗi giả lập nên chạy trong **lab/staging cô lập**, tránh vô tình cắt network hoặc ngừng broker production. Với test làm thay đổi LB/DNS, cần có rollback và kiểm tra TTL/caching thực tế.

| Ca | Mô phỏng / thao tác | Kết quả phải kiểm chứng |
| --- | --- | --- |
| **T1 — Localhost đúng ngữ cảnh** | Java chạy trên host, RabbitMQ container publish `127.0.0.1:5672` tới host. | Kết nối qua host-mapped port khi broker lab hoạt động. |
| **T2 — Localhost sai ngữ cảnh** | Java chạy trong container khác, dùng `localhost:5672`. | Thất bại đúng kỳ vọng; sửa thành tên Compose service. |
| **T3 — Compose DNS** | Container orders resolve `rabbitmq`. | DNS trả IP của container broker và AMQP connection thành công. |
| **T4 — Compose host-port** | Dùng `127.0.0.1:5672` từ Docker host trong ví dụ. | Host truy cập được; client ngoài host không tự truy cập được bind loopback. |
| **T5 — Kubernetes Service DNS** | Pod orders resolve `rabbitmq-amqp.messaging.svc.cluster.local`. | Service record đúng; EndpointSlices có ready backends và TCP reachable. |
| **T6 — Missing Service endpoint** | Lab tạo Service selector không khớp labels. | DNS có thể vẫn tồn tại nhưng connection lỗi; không đổ lỗi cho RabbitMQ auth. |
| **T7 — Cross-namespace DNS** | Pod ở `orders` truy cập Service ở `messaging`. | Dùng tên có namespace/FQDN phù hợp thay vì short name nhầm. |
| **T8 — Outside cluster DNS** | Laptop không có cluster DNS thử `*.svc.cluster.local`. | Nhận biết scope DNS; dùng private LB/VPN/proxy được phép. |
| **T9 — TCP bị chặn** | Chặn port AMQPS trong network lab. | DNS vẫn resolve; connect timeout/refused được phân loại đúng. |
| **T10 — Wrong port/protocol** | Java SSL kết nối 5672 plaintext hoặc Java non-SSL tới 5671. | TLS/AMQP handshake không thành công; sửa listener và client mode. |
| **T11 — TLS SAN mismatch** | Kết nối qua LB alias không có trong cert SAN. | Java hostname verification từ chối; không disable security để pass test. |
| **T12 — CA chưa tin cậy** | Java JVM trust store chưa có CA của broker. | TLS fails; cài trust chain hợp lệ rồi thử lại. |
| **T13 — Sai vhost/credentials** | Test account hợp lệ ở vhost A nhưng không được vào vhost B. | Phân biệt login/vhost permission với DNS/TCP failure. |
| **T14 — Login được nhưng publish sai quyền** | User không có `write` vào exchange test. | Connection mở, channel/publish bị từ chối theo quyền; không coi connect là success. |
| **T15 — Queue không có binding** | Publish mandatory tới exchange test với routing key không có binding. | Nhận returned outcome theo contract; không coi publisher confirm ACK là business delivered. |
| **T16 — Một backend LB bị ngắt** | Tắt node lab hoặc loại backend khỏi LB. | New connections chọn backend còn khỏe, existing connections phục hồi theo cơ chế client; unknown confirms được theo dõi. |
| **T17 — DNS record đổi** | Trong lab, đổi endpoint alias sang LB mới. | Client có new connection tới đích mới; existing connection không bị kỳ vọng tự di chuyển. |
| **T18 — JVM DNS caching** | Lab thay record khi ứng dụng đang chạy. | Ghi effective cache/reconnect behavior; không chỉ đo authoritative TTL. |
| **T19 — Node hostname rename** | *Chỉ lập kế hoạch trên dữ liệu giả*, mô phỏng node được thay thế đúng playbook. | Phân biệt reconfigure client endpoint với thay RabbitMQ nodename và storage state. |
| **T20 — Quorum không sẵn sàng** | Trong cluster test, làm mất majority của một quorum queue. | AMQP connect vẫn có thể thành công, nhưng publish/consume queue đó không còn đáp ứng như trước. |
| **T21 — Client reconnect + duplicate** | Đóng connection khi publisher confirm đang chờ. | Retry giữ logical `eventId`; consumer idempotent; không suy unknown là chưa publish. |
| **T22 — Rolling endpoint rollout** | Chuyển một canary rồi toàn bộ replicas sang endpoint mới. | Metrics/errors trong ngưỡng, không còn kết nối cũ cần thiết và rollback đã được kiểm thử. |

### 17.1. Đợi trạng thái thật, không chỉ sleep vài giây

Nếu viết integration test Java/Spring AMQP, dùng Testcontainers hoặc một cluster lab phù hợp; các assertions cần chờ **điều kiện có thể quan sát**, chẳng hạn:

- Test DNS: resolver trả đúng hostname/IP có thể route từ app runtime.
- Test AMQP: connection đến vhost bằng account test thành công; một publish tới exchange test được xác nhận/không returned.
- Test consumer: một `eventId` riêng đã được xử lý và commit tại consumer theo contract.
- Test failover: sau khi một backend lab bị ngắt, một **new connection** hoạt động trên backend khác, cùng lúc xác minh timeout/unknown handling.

Ví dụ pseudocode sử dụng Awaitility để chờ một kết quả nghiệp vụ, không thay thế setup của một dự án cụ thể:

```java
String eventId = UUID.randomUUID().toString();
publisher.publish(eventId); // publisher test gửi vào topology test

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() ->
        assertThat(processedEventRepository.existsByEventId(eventId))
            .isTrue());
```

`UUID`, `Duration`, `await`, `assertThat`, `publisher` và repository cần imports/dependencies và setup của ứng dụng test, đoạn trên không phải test chạy độc lập. **ACK broker hoặc confirm không thể được suy ra** chỉ từ repository test; hãy có các assertions riêng đúng sự kiện và boundary khi cần.

### 17.2. Mẫu báo cáo sau mỗi kịch bản

```text
Scenario ID / time window:
Client environment / namespace / container:
Client configured host / port / SSL enabled:
DNS answer (redact sensitive infrastructure detail if needed):
Network route / TCP connectivity:
TLS SAN / CA / hostname verification outcome:
AMQP virtual-host / account role (không ghi password):
Broker listener / backend selected:
RabbitMQ cluster status / quorum queue status:
Publish confirm / returned / consume/business outcome:
Reconnect attempts / latency / errors / DLQ:
Rollback action / final status:
```

Không đưa IP/tên nội bộ nhạy cảm vào báo cáo public nếu chính sách tổ chức hạn chế. Với production, công cụ kiểm tra có thể được chạy từ một debug pod có quyền hạn rõ thay vì chạy một bản scan diện rộng ngoài network cần thiết.

## 18. Bài tập thực hành

### Bài A — Ba process, ba cách hiểu `localhost`

Giả sử RabbitMQ ở trong Docker container `rabbitmq`, port 5672 được map lên host `127.0.0.1:5673`. Ứng dụng Java chạy ở ba nơi: (1) ngay trên Docker host, (2) một container khác **trong cùng Compose network**, (3) một VM ở máy khác. Hãy chọn địa chỉ đúng:

| Client | Gợi ý địa chỉ | Lý do |
| --- | --- | --- |
| Trên Docker host | `127.0.0.1:5673`. | Dùng published host port. |
| Container cùng Compose network | `rabbitmq:5672`. | Docker service DNS tới container port. |
| VM khác | Cần endpoint mạng được publish an toàn (thường private LB/VPN) thay vì `localhost` của VM. | Host đang chỉ bind loopback, không reachable từ VM. |

**Thực hành:** dùng `getent`/`nslookup` và một Java connection check ở từng runtime. Xác nhận lỗi có thể là DNS, TCP hoặc auth; không chỉ xem `docker compose ps`.

### Bài B — Kubernetes DNS và Service

Trong Kubernetes lab namespace `messaging`:

1. Provision RabbitMQ bằng Operator/deployment được hỗ trợ.
2. Xác định Service client-facing và headless Service (nếu dùng StatefulSet/peer discovery).
3. Liệt kê DNS đầy đủ của Service, của từng node/pod và kiểu IP của Service.
4. Từ pod ứng dụng namespace khác, kiểm tra DNS, TCP, TLS và AMQP bằng account test.
5. Tạo một `NetworkPolicy` thử nghiệm chỉ trong namespace lab để thấy DNS có thể hoạt động nhưng TCP bị chặn.
6. Xác minh sau khi mở rule đúng, ứng dụng kết nối và publish/consume có confirm/ACK phù hợp.

**Câu hỏi:** Nếu Service có tên DNS nhưng EndpointSlices không có ready backends, người vận hành nên điều tra thành phần nào trước? Vì sao không nên thử sửa bằng cách đổi Erlang cookie?

### Bài C — Chứng chỉ TLS theo DNS alias

Giả định client dùng `amqp.internal.example`, nhưng broker cert chỉ có SAN `mq-1.internal.example`. Trình bày ít nhất hai thiết kế đúng: TLS termination tại LB với cert cho `amqp.internal.example`, hoặc chứng chỉ backend có SAN hợp lệ cho hostname client dùng khi TLS pass-through. Dùng `openssl s_client` và Java hostname verification để chứng minh; **không tắt hostname verification**.

### Bài D — DNS cutover không mất tín hiệu nghiệp vụ

Trong lab, triển khai `amqp-old.internal.example` và `orders-mq.internal.example` trỏ tới hai endpoint có cùng topology/trạng thái phù hợp theo kiến trúc test. Viết kế hoạch:

1. Canary Spring Boot chuyển hostname mới và xác nhận connectivity/TLS/auth/vhost.
2. Publish `eventId` riêng, quan sát publisher confirm/returns.
3. Kiểm tra consumer xử lý và commit; theo dõi ready/unacked và DLQ.
4. Rolling rollout có giám sát reconnect; không kỳ vọng TCP connection cũ tự chuyển theo DNS TTL.
5. Khi có lỗi, rollback canary/đợt rollout; giữ logical event IDs để chống trùng.
6. Thu hồi endpoint cũ chỉ sau khi inventory không còn clients/jobs phụ thuộc.

**Lưu ý:** Nếu hai endpoints thực ra thuộc **hai cluster độc lập**, phải thiết kế đồng bộ/di chuyển messages và trạng thái nghiệp vụ, không chỉ đổi DNS rồi coi các queues giống nhau.

### Bài E — Phân loại bảy thông báo lỗi

Ghép từng lỗi với lớp nguyên nhân cần kiểm tra đầu tiên:

1. `UnknownHostException` → DNS/resolver.
2. `Connection refused` → TCP listener/port/backend.
3. `Connect timed out` → network route/firewall/LB.
4. `SSLHandshakeException`/SAN mismatch → TLS/certificate hostname.
5. `ACCESS_REFUSED` → AMQP authentication/authorization.
6. `PRECONDITION_FAILED` khi redeclare queue → queue arguments/type/topology, không phải DNS.
7. Publisher confirm timeout trong khi TCP vẫn mở → broker/queue/replication/load hoặc network/connection bất định; kiểm tra pending confirms và queue availability.

Giải thích vì sao thay `spring.rabbitmq.host` hoặc thêm password vào logs không giải quyết đúng mọi lỗi trên.

## 19. Checklist trước khi đưa RabbitMQ endpoint vào production

### DNS và network

- [ ] Có sơ đồ nơi client chạy, nơi broker chạy, DNS server/vùng mạng và FQDN sử dụng.
- [ ] OS hostname, Erlang nodename, listener bind address và client endpoint được ghi rõ, **không nhầm vai trò**.
- [ ] RabbitMQ node names resolvable/ổn định theo yêu cầu cluster peer discovery.
- [ ] Client-facing DNS phân giải đúng **từ process runtime**, không chỉ từ laptop của người vận hành.
- [ ] Tên service Kubernetes/Compose chỉ được dùng trong mạng/namespace thích hợp.
- [ ] Có TCP route, đúng port listener, firewall/security group/NetworkPolicy và LB backend readiness.
- [ ] IPv4/IPv6, DNS CNAME/A/AAAA, caching và hostname search suffix đã được thử với JVM thật.
- [ ] Không hardcode pod/container IP vào ứng dụng khi có Service/LB ổn định.

### TLS, credentials và protocol

- [ ] AMQP TCP hay AMQPS được chọn rõ, listener broker tương ứng thật sự tồn tại.
- [ ] Client TLS verify hostname và trust CA, SAN hợp lệ cho hostname được cấu hình.
- [ ] Nếu qua proxy/LB, rõ điểm TLS termination/pass-through và bảo mật của chặng tới backend.
- [ ] Account AMQP, vhost và `configure/write/read` permissions theo nguyên tắc least privilege.
- [ ] Secret không nằm trong Git, command-line URL hoặc logs; Erlang cookie tách khỏi password của client.
- [ ] Management API, Prometheus, EPMD/distribution ports không được expose ngoài phạm vi cần thiết.

### Tính sẵn sàng và vận hành

- [ ] RabbitMQ nodes đang running, không có resource alarms/partitions không mong muốn.
- [ ] Quorum queue quan trọng có leader/majority/replica health phù hợp, không chỉ TCP health.
- [ ] Load balancer đã được test với new connections, failover và draining connections cũ.
- [ ] Java/Spring AMQP reconnect theo endpoint list/LB, không kỳ vọng DNS TTL tự di chuyển connection.
- [ ] Publish confirms, mandatory returns, consume ACK, idempotency, retry/DLQ đã được kiểm chứng khi failover.
- [ ] Có monitoring về connection errors, auth/TLS failures, reconnect churn, queue ready/unacked, DLQ và p99 latency.
- [ ] Runbook đổi DNS/backend/node, canary, rollback và khôi phục message unknown outcomes được chuẩn bị.
- [ ] Không decommission node chỉ vì nó đã bị loại khỏi LB; cluster/quorum/stream state có quy trình riêng.

## 20. Câu hỏi tự đánh giá

1. OS hostname, RabbitMQ nodename, listener bind address và AMQP client hostname khác nhau như thế nào?
2. Vì sao `0.0.0.0:5672` không phải một hostname mà Java client nên kết nối?
3. Spring Boot có thể connect `rabbitmq:5672` trong Docker Compose nhưng lại báo `UnknownHostException` khi chạy trên host vì sao?
4. `localhost` trong một Kubernetes Pod trỏ đến broker RabbitMQ ở Pod khác hay chính Pod đó?
5. Khác biệt giữa host-mapped port `5673` và container port `5672` là gì?
6. Vì sao `rabbitmq-amqp.messaging.svc.cluster.local` thường không dùng trực tiếp được từ laptop ngoài Kubernetes?
7. Kubernetes ClusterIP Service và headless Service phục vụ hai mục đích DNS khác nhau như thế nào?
8. Một Service DNS resolve được nhưng không có ready EndpointSlices thì chuyện gì có thể xảy ra?
9. Java client có tự khám phá toàn bộ cluster membership từ `rabbitmqctl cluster_status` hoặc một `advertised.listeners` không?
10. `spring.rabbitmq.addresses` có đồng nghĩa một `RabbitTemplate` sẽ mở ba connections đồng thời không?
11. Vì sao không nên đưa addresses của hai RabbitMQ clusters độc lập vào cùng một danh sách failover như thể chúng chung dữ liệu?
12. Bật `spring.rabbitmq.ssl.enabled` có đủ nếu broker chưa bật TLS listener không?
13. TLS certificate có SAN `mq-1.internal.example` có nhất thiết hợp lệ cho alias `amqp.internal.example` không?
14. Tại sao không tắt hostname verification chỉ để bỏ lỗi `SSLHandshakeException`?
15. Nếu DNS record đã đổi, vì sao AMQP connection cũ vẫn tiếp tục đi tới IP cũ?
16. RabbitMQ TCP LB health check thành công có chứng minh một quorum queue đủ majority không?
17. Tại sao một user login được vào RabbitMQ vẫn có thể không publish vào exchange cụ thể?
18. `guest` loopback restriction liên quan thế nào đến việc client chạy từ container/VM khác?
19. Nếu cluster có ba nodes healthy nhưng ứng dụng ở VLAN khác timeout, nên điều tra ở những tầng nào?
20. Khi decommission broker node, tại sao phải xử lý queue replica/leader trước khi xóa khỏi cluster?
21. Trong failover, publisher chưa nhận confirm có thể kết luận broker chưa nhận message không?
22. Khi thay DNS alias, cần những bằng chứng nào trước khi thu hồi endpoint cũ?
23. Vì sao xác minh Management UI thành công không thay được phép thử AMQP publish/consume?
24. Những rủi ro nào khi đổi nodename của RabbitMQ node đã có persistent data?
25. Kiểm tra nào phải được thực hiện **từ đúng runtime client** thay vì trên máy người vận hành?

**Tiêu chí hoàn thành:** người học xác định đúng DNS scope, OS hostname, RabbitMQ Erlang nodename, listener address và client-facing AMQP endpoint; cấu hình được Spring Boot/Java Client truy cập broker qua Docker Compose, Kubernetes Service hoặc TCP Load Balancer; xác minh TLS SAN/CA, username/vhost/permissions; phân loại và xử lý lỗi DNS → TCP → TLS → AMQP → queue/business; và lập được quy trình đổi endpoint, drain, reconnect, rollback an toàn. Một triển khai chỉ được xem là thành công khi **client runtime thật sự publish/consume đúng queue và xác nhận kết quả nghiệp vụ**, không chỉ khi `cluster_status` hoặc trang Management UI báo healthy.
