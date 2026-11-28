# Tài khoản, virtual host, địa chỉ broker và cấu hình TLS

Một ứng dụng **Spring Boot** muốn gửi hoặc nhận thông điệp qua RabbitMQ phải giải quyết bốn câu hỏi trước khi khai báo exchange, queue và binding: **kết nối tới broker nào, dùng tài khoản nào, làm việc trong virtual host nào và có mã hóa/xác thực kết nối bằng TLS hay không?** Nếu cấu hình sai một trong bốn phần này, ứng dụng có thể kết nối thất bại, không thấy queue cần đọc, bị từ chối quyền khai báo topology hoặc không xác thực được chứng chỉ máy chủ.

Bài học thuộc chương **Spring Boot và topology** của module RabbitMQ. Các ví dụ tập trung vào **Spring AMQP qua AMQP 0-9-1**, dùng `spring-boot-starter-rabbitmq`, `RabbitTemplate` và `@RabbitListener`. Chúng áp dụng trực tiếp cho hệ thống nhắn tin bất đồng bộ có producer, consumer, exchange, queue, binding, routing, publisher confirm, ACK, retry và DLQ. Không nhầm nhóm thuộc tính `spring.rabbitmq.*` với `spring.amqp.*` dành cho các client AMQP 1.0 trong các phiên bản Spring Boot mới.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **authentication** (xác thực user) và **authorization** (cấp quyền vào vhost và tài nguyên RabbitMQ).
2. Tạo tài khoản ứng dụng, virtual host, quyền `configure/write/read`; giải thích liên hệ của quyền với thao tác khai báo exchange, queue, binding và publish/consume.
3. Cấu hình `host`, `port`, `addresses`, `username`, `password` và `virtual-host` bằng `application.yml` và biến môi trường.
4. Phân biệt `amqp://` cổng 5672 và `amqps://` cổng 5671; cấu hình RabbitMQ listener TLS và **SSL bundle** cho Spring Boot.
5. Giải thích khác biệt giữa **TLS xác thực server**, **mTLS xác thực client** và cơ chế xác thực tài khoản AMQP của RabbitMQ.
6. Kiểm tra kết nối, chứng chỉ, quyền vhost, lỗi DNS/TCP/TLS và lỗi quyền khi Spring tự khai báo topology.

## 2. Sơ đồ tổng thể một kết nối Spring Boot → RabbitMQ

```mermaid
flowchart LR
    A["Ứng dụng Spring Boot"] -->|"DNS + TCP :5671"| B["TLS listener trên broker"]
    B -->|"Chứng chỉ server / CA / hostname"| T["TLS handshake"]
    T -->|"AMQP login: user/password"| U["Xác thực tài khoản"]
    U -->|"Mở virtual host"| V["Vhost: orders-dev"]
    V -->|"configure/write/read"| X["Exchange: orders.events"]
    X -->|"binding: created"| Q["Queue: orders.created"]
    Q --> C["Spring @RabbitListener"]
```

Đường đi của một lần kết nối gồm nhiều lớp riêng:

| Lớp | Cấu hình / kiểm tra | Khi thất bại thường thấy |
|---|---|---|
| Mạng | DNS, host, port, firewall, Kubernetes Service / Load Balancer | `UnknownHostException`, timeout, `Connection refused` |
| TLS (nếu bật) | CA tin cậy, certificate chain, thời hạn, SAN/hostname, client certificate khi mTLS | `SSLHandshakeException`, `PKIX path building failed` |
| AMQP authentication | Username/password hoặc cơ chế SASL được broker hỗ trợ | `ACCESS_REFUSED - Login was refused` |
| AMQP virtual host | Vhost tồn tại, user được phép truy cập | `ACCESS_REFUSED` khi mở connection/vhost |
| Quyền tài nguyên | Regex `configure/write/read` trong vhost | `ACCESS_REFUSED` khi `queue.declare`, `basic.publish` hoặc `basic.consume` |

**TLS không tạo quyền truy cập queue** và user hợp lệ cũng không tự được phép làm mọi thao tác trong vhost.

## 3. Tài khoản RabbitMQ: dùng identity riêng cho ứng dụng

Trên một node RabbitMQ mới khởi tạo, broker thường có vhost mặc định `/` và user `guest/guest`. Theo cấu hình mặc định, **user `guest` chỉ được đăng nhập từ loopback interface**; một Spring Boot container khác hoặc máy khác sẽ bị từ chối ngay cả khi nhập đúng mật khẩu. Vì vậy cần tạo tài khoản riêng cho ứng dụng và cấp quyền phù hợp.

Các loại identity nên tách theo công việc:

- **Service account:** dùng bởi ứng dụng để publish/consume, không gán tag quản trị nếu không cần.
- **Operator/administrator:** dùng để tạo vhost, user, quyền, chính sách và quản lý broker.
- **Monitoring account:** chỉ phục vụ quan sát theo đúng phạm vi quyền cần thiết.

Trong môi trường production, nên tạo tài khoản riêng theo service hoặc boundary nghiệp vụ, sử dụng mật khẩu ngẫu nhiên, giữ trong secret manager và luân chuyển theo quy trình. Tránh đưa username/password vào URI, log, mã nguồn, ảnh Docker hoặc file commit.

### Authentication khác authorization

**Authentication** xác minh một tài khoản là ai, ví dụ `orders_app` cung cấp password đúng. **Authorization** xác định tài khoản đó có được sử dụng vhost `orders-dev` hay không và được thao tác lên tài nguyên có tên nào.

Ba quyền RabbitMQ phổ biến được khai báo bằng **biểu thức chính quy** trên tên tài nguyên:

| Quyền | Ý nghĩa với AMQP 0-9-1 | Ví dụ |
|---|---|---|
| `configure` | Khai báo hoặc xóa exchange/queue | `exchange.declare`, `queue.declare` |
| `write` | Publish vào exchange; binding tới queue đòi quyền write trên queue | `basic.publish`, `queue.bind` |
| `read` | Consume/get từ queue; binding còn cần read trên exchange nguồn | `basic.consume`, `basic.get`, `queue.bind` |

Với `queue.bind`, người dùng cần **write trên queue đích** và **read trên exchange nguồn**. Nếu queue được khai báo kèm dead-letter exchange (DLX), broker còn kiểm tra quyền liên quan đến DLX và queue. Vì vậy cấp quyền chỉ cho đúng queue nhận message nhưng lại yêu cầu Spring tự tạo binding có thể dẫn đến lỗi khi khởi động.

Tag `administrator`/`management` của user dùng cho giao diện/quản lý theo quyền tương ứng; **tag không thay thế quyền `configure/write/read` trên vhost**.

## 4. Virtual host là không gian topology độc lập về mặt logic

Một RabbitMQ broker/cluster có thể chứa nhiều **virtual host (vhost)**. Mỗi vhost có không gian riêng cho exchange, queue, binding, policy và quyền user. Vhost giúp phân chia ứng dụng hoặc môi trường theo logic, nhưng **không phải một RabbitMQ cluster riêng**: chúng vẫn dùng chung CPU, RAM, disk và mạng của node/cluster.

Ví dụ:

```text
RabbitMQ cluster
├── vhost "/"
│   └── các tài nguyên mặc định
├── vhost "orders-dev"
│   ├── exchange: orders.events
│   └── queue:    orders.created
└── vhost "orders-prod"
    ├── exchange: orders.events
    └── queue:    orders.created

Cùng một tên "orders.created" ở 2 vhost
-> là 2 queue khác nhau, không cùng message.
```

Một AMQP connection chỉ gắn với **một vhost**. Để giao tiếp giữa hai vhost, ứng dụng cần kết nối riêng và gửi lại message, hoặc dùng công cụ tích hợp thích hợp như Shovel. Vhost không tự chia sẻ message hay binding.

Không dùng tên vhost như một đường dẫn hệ thống tệp. Giá trị `/` là tên vhost đặc biệt nhưng hợp lệ; tên `orders-dev` đơn giản hơn khi truyền qua URI. Khi nhúng vhost vào AMQP URI, cần **percent-encode** ký tự đặc biệt: vhost `/` biểu diễn bằng `/%2F` trong URI. Nếu dùng thuộc tính `spring.rabbitmq.virtual-host` riêng, chỉ cần đặt chính xác tên vhost, ví dụ `"/"` hoặc `"orders-dev"`.

## 5. Thực hành tạo vhost, user và phân quyền

Thí nghiệm dưới đây dùng RabbitMQ cục bộ. Nếu đã có container/broker riêng, thay tên container hoặc chạy `rabbitmqctl` trực tiếp trên broker tương ứng.

```bash
docker run -d --name rabbitmq-topology-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management

# Tạo vhost tách biệt cho bài thực hành.
docker exec rabbitmq-topology-lab rabbitmqctl add_vhost orders-dev

# Chạy ở terminal tương tác: lệnh sẽ hỏi password,
# không cần ghi password trực tiếp trên command line.
docker exec -it rabbitmq-topology-lab rabbitmqctl add_user orders_app

# Cấp quyền cho demo vừa khai báo topology vừa publish/consume.
docker exec rabbitmq-topology-lab rabbitmqctl set_permissions \
  -p orders-dev orders_app \
  '^orders\.(events|created)$' \
  '^orders\.(events|created)$' \
  '^orders\.(events|created)$'

# Đọc lại quyền trên vhost.
docker exec rabbitmq-topology-lab rabbitmqctl list_permissions -p orders-dev
docker exec rabbitmq-topology-lab rabbitmqctl list_user_permissions orders_app
```

**Giải thích:** ví dụ cấp cho `orders_app` quyền trên đúng hai tài nguyên `orders.events` và `orders.created`. Trong bài, exchange `orders.events` sẽ có loại direct, queue `orders.created` là durable, binding dùng routing key `created`. Regex `^orders\.(events|created)$` khớp đúng hai tên đó; thêm queue retry/DLQ hoặc exchange khác cần mở rộng quyền tương ứng.

Nếu triển khai bằng CI/CD, bootstrap definitions hoặc GitOps, có thể tạo user/vhost/quyền từ quy trình provisioning riêng. RabbitMQ hỗ trợ quản lý qua CLI, management HTTP API và import definitions. Không buộc ứng dụng Spring phải có tài khoản administrator để tự tạo user và vhost lúc startup.

### Quyền tối thiểu khi tách producer và consumer

Giả sử topology đã được quản trị viên khai báo trước:

| Tài khoản | Configure | Write | Read | Tác vụ |
|---|---|---|---|---|
| `orders_publisher` | `^$` | `^orders\.events$` | `^$` | Chỉ publish lên exchange |
| `orders_consumer` | `^$` | `^$` | `^orders\.created$` | Chỉ consume queue |
| `orders_topology` | Regex các tài nguyên cần tạo | Queue đích của binding | Exchange nguồn của binding | Khai báo exchange, queue, binding |

`^$` là regex không khớp tên tài nguyên thông thường, thường được dùng để **không cấp** quyền đó. Nếu chạy Spring Boot với các bean `Queue`, `Exchange` và `Binding` được tự động khai báo bằng `RabbitAdmin`, hai user runtime có quyền hạn chế ở bảng trên **không đủ để tự declare topology**. Khi đó tách bước provisioning khỏi runtime hoặc cấu hình không auto-declare trên ứng dụng chỉ publish/consume.

## 6. Cấu hình Spring Boot theo một địa chỉ broker

Thêm starter vào `pom.xml` của ứng dụng Spring Boot (phiên bản được quản lý bởi BOM của Spring Boot):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Spring Boot tự cấu hình kết nối RabbitMQ thông qua `CachingConnectionFactory`, `RabbitTemplate`, listener container và `RabbitAdmin` theo các bean/tính năng có sẵn.

Tạo `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:orders_app}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:orders-dev}
    connection-timeout: 5s
    requested-heartbeat: 30s
```

Khi chạy local, gán biến môi trường `RABBITMQ_PASSWORD` bằng password đã nhập lúc tạo user. Nếu chạy trên máy host, `localhost:5672` là cổng Docker publish của broker; nếu chạy trong container khác trên cùng Docker network, dùng **tên DNS/service** của container RabbitMQ thay vì `localhost`. Trên Kubernetes thường dùng DNS của Service, ví dụ `rabbitmq.messaging.svc.cluster.local`, cùng port đã công bố.

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `spring.rabbitmq.host` | DNS/IP của một broker | `rabbitmq.internal` |
| `spring.rabbitmq.port` | Port AMQP 0-9-1 của listener | `5672` (TCP), `5671` (TLS) |
| `spring.rabbitmq.username` | User để RabbitMQ xác thực | `orders_app` |
| `spring.rabbitmq.password` | Secret của user | Biến môi trường / secret manager |
| `spring.rabbitmq.virtual-host` | Vhost **đã tồn tại** trên broker | `orders-dev` |
| `spring.rabbitmq.connection-timeout` | Giới hạn thời gian thiết lập kết nối | `5s` |
| `spring.rabbitmq.requested-heartbeat` | Heartbeat yêu cầu, thực tế do hai bên thương lượng | `30s` |

**Lưu ý:** `spring.rabbitmq.virtual-host` không tạo vhost mới. Vhost và quyền user cần được provision trước. Spring có thể tự tạo exchange/queue/binding trong vhost nếu ứng dụng có quyền, nhưng không tự tạo vhost.

## 7. Cấu hình nhiều địa chỉ broker (addresses)

Trong cụm RabbitMQ, ứng dụng có thể được cấu hình danh sách địa chỉ để kết nối tới node khả dụng:

```yaml
spring:
  rabbitmq:
    addresses: "amqp://rabbit-1.internal:5672,amqp://rabbit-2.internal:5672,amqp://rabbit-3.internal:5672"
    username: ${RABBITMQ_USERNAME:orders_app}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-dev
```

Khi `spring.rabbitmq.addresses` được khai báo, Spring Boot **bỏ qua `host` và `port`**. Danh sách địa chỉ hỗ trợ việc chọn broker khi mở một connection và tái kết nối; đây không phải cơ chế gửi mỗi message tới tất cả node, cũng không thay thế replication của quorum queue hoặc stream.

Nếu bạn sử dụng DNS/load balancer, có thể cấu hình một endpoint do hạ tầng quản lý:

```yaml
spring:
  rabbitmq:
    host: rabbitmq-lb.internal
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-dev
```

**Chọn địa chỉ đúng ở nơi ứng dụng chạy.** `localhost` trong container ứng dụng chỉ là chính container đó; không phải RabbitMQ chạy ở container khác. Khi broker cluster phân phối qua load balancer, mỗi TCP connection vẫn nối tới một node; RabbitMQ quản lý việc route và đồng bộ dữ liệu ở phía broker.

Với URI `amqp://` hoặc `amqps://`, một số cú pháp cho phép nhúng credentials/vhost trong URI. Để dễ quản lý secret và tránh lỗi percent-encoding, các ví dụ trên **để username, password, virtual-host thành thuộc tính riêng**. Không nhúng password vào `addresses` hoặc ghi toàn bộ URI chứa password ra log.

## 8. TLS: mã hóa dữ liệu và xác thực broker

RabbitMQ AMQP 0-9-1 có thể hoạt động qua TCP thường hoặc TLS:

| Kết nối | URI | Port thông dụng | Đặc điểm |
|---|---|---|---|
| AMQP không có TLS | `amqp://` | `5672` | Không mã hóa dữ liệu trên đường truyền |
| AMQP có TLS | `amqps://` | `5671` | Mã hóa, xác thực certificate của server khi client kiểm tra đúng |

Port là quy ước phổ biến và có thể được thay đổi trên broker. **Chỉ thay port sang 5671 chưa đủ**: RabbitMQ phải có TLS listener, còn Spring Boot phải bật TLS với trust material phù hợp.

### 8.1. Server certificate, CA và hostname verification

Khi bật TLS, broker trình bày **server certificate**. Client cần kiểm tra ít nhất:

1. Certificate còn hạn và chữ ký hợp lệ, chuỗi tin cậy tới CA được cấu hình.
2. Tên DNS mà ứng dụng kết nối trùng **Subject Alternative Name (SAN)** của certificate (hoặc có cấu hình kiểm tra hostname tương đương).
3. Certificate được cấp để phục vụ broker đang kết nối, không phải chứng chỉ tùy ý.

Ví dụ ứng dụng kết nối tới `rabbitmq.prod.internal`, certificate phải bao gồm DNS tương ứng trong SAN. Nếu bạn kết nối trực tiếp bằng địa chỉ IP, cần có IP SAN hợp lệ. Trust CA thành công **không tự động đồng nghĩa** tên server khớp certificate; cần để các kiểm tra hostname của client/framework hoạt động theo phiên bản thư viện được sử dụng.

Không khắc phục lỗi certificate bằng cách đặt `validate-server-certificate: false`, tắt hostname verification hoặc chấp nhận tất cả certificate. Cách sửa đúng là dùng CA đáng tin cậy, đường dẫn truststore đúng và certificate có SAN phù hợp.

### 8.2. Cấu hình TLS listener trên RabbitMQ

Ví dụ tối giản trong `rabbitmq.conf` **trên máy broker**:

```ini
# TLS listener cho AMQP 0-9-1
listeners.ssl.default = 5671

# CA, server certificate và private key phải tồn tại trên broker.
ssl_options.cacertfile = /etc/rabbitmq/certs/ca.pem
ssl_options.certfile   = /etc/rabbitmq/certs/server.pem
ssl_options.keyfile    = /etc/rabbitmq/certs/server-key.pem

# Xác minh certificate client nếu client trình bày,
# nhưng không yêu cầu client certificate khi dùng username/password.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false
```

Cấu hình trên **chỉ minh họa TLS listener**, chưa chứa phần cấp chứng chỉ hợp lệ. Bạn phải mount/cấp CA, server certificate và private key, đặt permission phù hợp và bảo vệ private key. Trong production có thể đặt `listeners.tcp = none` nếu muốn chỉ cho phép AMQPS; khi đó các client `amqp://...:5672` sẽ không thể kết nối.

Lệnh kiểm tra broker (trên môi trường đã cấu hình TLS):

```bash
rabbitmq-diagnostics listeners
rabbitmqctl list_connections name user vhost ssl ssl_protocol
```

Ở kết quả `list_connections`, trường `ssl` phải cho biết connection sử dụng TLS; `ssl_protocol` cho biết phiên bản TLS được thương lượng. Port 15672 dành cho RabbitMQ Management HTTP, không phải AMQP/TLS; nếu Management chạy qua HTTPS thì đó là listener/configuration riêng.

## 9. Cấu hình TLS trong Spring Boot bằng SSL bundle

Spring Boot hỗ trợ **SSL bundles** để tập trung cấu hình truststore/keystore cho nhiều loại client. Với RabbitMQ dùng `spring.rabbitmq.*`, tên bundle được tham chiếu bằng `spring.rabbitmq.ssl.bundle`.

Ví dụ broker dùng certificate do CA nội bộ ký; container ứng dụng đã có file `/etc/ssl/rabbitmq/ca.pem`:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.internal
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-client
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
```

Ở đây **truststore** là CA tin cậy để kiểm tra certificate **của broker**. Server vẫn xác thực user/password tại lớp AMQP. Với chứng chỉ do CA công khai đã có trong truststore của JVM, có thể không cần thêm CA riêng, nhưng vẫn phải bảo đảm cấu hình TLS và hostname hợp lệ.

Với nhiều node, kết hợp SSL bundle và `amqps` addresses:

```yaml
spring:
  rabbitmq:
    addresses: "amqps://rabbit-1.prod.internal:5671,amqps://rabbit-2.prod.internal:5671"
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-client
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
```

Mỗi tên DNS trong `addresses` phải được certificate của broker tương ứng bao phủ. Cần bảo đảm certificate, DNS, listener và CA nhất quán giữa các node.

### SSL bundle dạng JKS/PKCS12

Nếu doanh nghiệp quản lý CA bằng truststore Java, dùng bundle loại JKS thay cho PEM:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.internal
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-jks
  ssl:
    bundle:
      jks:
        rabbitmq-jks:
          truststore:
            location: file:/etc/ssl/rabbitmq/truststore.p12
            password: ${RABBITMQ_TRUSTSTORE_PASSWORD}
            type: PKCS12
```

Đối với các dự án Spring Boot cũ chưa hỗ trợ SSL bundle, có thể cấu hình trực tiếp `spring.rabbitmq.ssl.trust-store`, `trust-store-password`, `trust-store-type` và `ssl.enabled` theo bảng thuộc tính của phiên bản Spring Boot đó. Không trộn lẫn các cấu hình thay thế mà chưa xác định rõ thứ tự ưu tiên.

## 10. mTLS khác gì với TLS dùng username/password?

**TLS server authentication**: ứng dụng xác thực broker qua CA/certificate; ứng dụng vẫn có thể đăng nhập AMQP bằng `username/password` bên trong kênh TLS đã mã hóa.

**Mutual TLS (mTLS)**: broker cũng yêu cầu ứng dụng trình bày **client certificate**. Hai bên xác thực danh tính ở tầng TLS. Chứng chỉ client phải có private key tương ứng và được broker tin cậy.

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant RMQ as RabbitMQ TLS Listener
    App->>RMQ: ClientHello
    RMQ-->>App: Server certificate
    App->>App: Kiểm tra CA + SAN + hạn certificate
    Note over App,RMQ: Nếu mTLS: server yêu cầu client certificate
    App->>RMQ: Client certificate + proof-of-private-key
    RMQ->>RMQ: Kiểm tra CA của client
    Note over App,RMQ: TLS handshake hoàn tất
    App->>RMQ: AMQP OPEN / SASL authentication
    RMQ->>RMQ: Kiểm tra user, vhost, permissions
```

Trên broker, mTLS có thể yêu cầu client certificate:

```ini
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/certs/ca.pem
ssl_options.certfile   = /etc/rabbitmq/certs/server.pem
ssl_options.keyfile    = /etc/rabbitmq/certs/server-key.pem
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true
```

Trên Spring Boot, thêm **client certificate và private key** vào SSL bundle:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.internal
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-mtls
  ssl:
    bundle:
      pem:
        rabbitmq-mtls:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
          keystore:
            certificate: file:/etc/ssl/rabbitmq/client.pem
            private-key: file:/etc/ssl/rabbitmq/client-key.pem
```

Trong cấu hình này, RabbitMQ kiểm tra certificate của client tại TLS layer, nhưng **tài khoản AMQP vẫn đăng nhập bằng username/password**. Nếu muốn dùng chính certificate client để đăng nhập RabbitMQ thay cho password, cần bật và cấu hình cơ chế `EXTERNAL` cùng plugin `rabbitmq_auth_mechanism_ssl`, cách ánh xạ certificate sang username và cấu hình SASL phía client phù hợp. Không tự suy luận rằng bật `fail_if_no_peer_cert=true` là đủ để loại bỏ username/password.

### So sánh nhanh

| Cơ chế | Server certificate | Client certificate | AMQP identity |
|---|---|---|---|
| TCP AMQP không TLS | Không | Không | Thường username/password |
| TLS + username/password | Có | Không bắt buộc | Username/password |
| mTLS + username/password | Có | Có | Username/password, cộng với kiểm tra TLS certificate |
| mTLS + SASL EXTERNAL | Có | Có | Ánh xạ danh tính từ certificate, cần plugin/cấu hình bổ sung |

## 11. Spring tự khai báo topology trong vhost đã chọn

Khi sử dụng `spring-boot-starter-rabbitmq`, có thể tạo các bean Exchange, Queue và Binding. Spring AMQP sử dụng `RabbitAdmin` để tự khai báo tài nguyên trên **vhost của connection**. User kết nối phải có quyền phù hợp với những tài nguyên đó.

Ví dụ `OrderTopologyConfiguration.java`:

```java
package example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderTopologyConfiguration {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created";

    @Bean
    DirectExchange ordersEvents() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return new Queue(QUEUE, true);
    }

    @Bean
    Binding ordersCreatedBinding(
            DirectExchange ordersEvents, Queue ordersCreatedQueue) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersEvents)
                .with("created");
    }
}
```

Ví dụ gửi và nhận:

```java
package example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderMessagingService {
    private final RabbitTemplate rabbitTemplate;

    public OrderMessagingService(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderTopologyConfiguration.EXCHANGE,
                "created",
                "order-created:" + orderId);
    }

    @RabbitListener(queues = OrderTopologyConfiguration.QUEUE)
    public void consumeCreated(String payload) {
        System.out.println("Received: " + payload);
        // Production: validate, idempotent processing, error handling.
    }
}
```

Kiểm chứng cách ánh xạ:

1. Khi `spring.rabbitmq.virtual-host=orders-dev`, exchange và queue được khai báo **trong orders-dev**.
2. Đổi `virtual-host` sang `orders-prod` thì ứng dụng sẽ nhìn vào vhost khác. Nó không tự thấy `orders.created` ở vhost `orders-dev`.
3. User `orders_app` ở mục 5 có quyền trên `orders.events` và `orders.created` nên có thể khai báo exchange, queue, binding, publish vào exchange và consume từ queue.
4. Nếu user chỉ có quyền `read` queue mà không có quyền `configure` exchange/queue hoặc `write` queue cho binding, bước auto-declare sẽ lỗi. Khi quản trị topology ngoài ứng dụng, có thể vô hiệu auto-declare trong cấu hình Spring AMQP thích hợp và chỉ giữ các quyền runtime.

Đừng nhầm quyền user với topology. Cấu hình có thể xác thực thành công nhưng `@RabbitListener` vẫn không hoạt động nếu queue chưa tồn tại, binding sai hoặc quyền read queue bị thiếu.

## 12. Tách cấu hình local, staging và production

Một mẫu tổ chức cấu hình:

```text
application.yml        cấu hình dùng chung, không chứa secret
application-local.yml  broker local, amqp:// hoặc host localhost
application-prod.yml   AMQPS, addresses, vhost production, trust bundle
environment/secret     username, password, đường dẫn cert/key
```

Ví dụ local:

```yaml
# application-local.yml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBITMQ_USERNAME:orders_app}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-dev
```

Ví dụ production:

```yaml
# application-prod.yml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:orders-prod}
    ssl:
      enabled: true
      bundle: rabbitmq-client
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
```

Khi chạy production cần cấp `RABBITMQ_ADDRESSES` bằng các URI `amqps://...:5671` truy cập được từ môi trường triển khai, mount CA đúng path và cung cấp secret qua nền tảng triển khai. Tên profile `prod` chỉ là ví dụ, nên kiểm tra profile active trước khi khởi động.

**Quản lý secrets:** ưu tiên secret manager, Kubernetes Secret kết hợp kiểm soát truy cập hoặc cơ chế tương đương. Không commit password, client private key hay file keystore có private key vào repository. Không bật log DEBUG toàn bộ connection options nếu có nguy cơ ghi URI chứa mật khẩu.

## 13. Kiểm tra kết nối từng lớp

Khi gặp lỗi, kiểm tra theo thứ tự **DNS → TCP → TLS → AMQP authentication → vhost → quyền tài nguyên → topology** để không sửa nhầm nguyên nhân.

### Kiểm tra trên broker

```bash
# Chạy trên máy/container có rabbitmqctl và quyền quản trị:
rabbitmqctl list_vhosts
rabbitmqctl list_users
rabbitmqctl list_permissions -p orders-dev
rabbitmqctl list_user_permissions orders_app

# Kiểm tra listener TCP/TLS và các connection đang kết nối.
rabbitmq-diagnostics listeners
rabbitmqctl list_connections name user vhost ssl ssl_protocol
```

### Kiểm tra mạng và TLS từ nơi chạy ứng dụng

```bash
# DNS: phải phân giải hostname được từ pod/container ứng dụng.
getent hosts rabbitmq.prod.internal

# TCP: kiểm tra listener đang nhận kết nối.
nc -vz rabbitmq.prod.internal 5671

# TLS handshake, chuỗi certificate và hostname:
openssl s_client \
  -connect rabbitmq.prod.internal:5671 \
  -servername rabbitmq.prod.internal \
  -CAfile /etc/ssl/rabbitmq/ca.pem \
  -verify_hostname rabbitmq.prod.internal \
  -verify_return_error
```

Các công cụ như `getent`/`nc`/`openssl` phải có trong môi trường đang kiểm tra; nếu container tối giản không có, dùng debug pod/container riêng cùng network. Kết quả `Verify return code: 0 (ok)` cho thấy TLS chain/hostname được xác minh theo CA đã chỉ định, **chưa** xác nhận username/password, vhost hay quyền RabbitMQ.

### Kiểm tra kết nối ngay từ Spring Boot

Trong ví dụ đã khai báo bean topology, có thể dùng `RabbitTemplate` để thực hiện passive check queue:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class RabbitStartupCheck implements ApplicationRunner {
    private final RabbitTemplate rabbitTemplate;

    public RabbitStartupCheck(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @Override
    public void run(ApplicationArguments args) {
        rabbitTemplate.execute(channel -> {
            channel.queueDeclarePassive("orders.created");
            return null;
        });
        System.out.println("RabbitMQ connection and queue check passed");
    }
}
```

Đoạn mã buộc ứng dụng thực sự mở channel và kiểm tra queue. Trong thực tế, kết nối Spring AMQP có thể được tạo **khi có nhu cầu**, do đó chỉ thấy application startup thành công chưa đủ kết luận broker luôn sẵn sàng. Passive declare cũng cần quyền tương ứng theo phiên bản RabbitMQ và chỉ kiểm tra queue đã tồn tại; khi ứng dụng không được phép nhìn topology, hãy chọn phép kiểm tra phù hợp với quyền thật.

## 14. Lỗi thường gặp và nguyên nhân

| Biểu hiện | Nguyên nhân thường gặp | Cách khắc phục |
|---|---|---|
| `UnknownHostException` | DNS broker sai, không phân giải được từ pod/container | Kiểm tra DNS và tên Service thực tế |
| `Connection refused` hoặc timeout | Sai host/port, listener chưa mở, firewall/network policy | Kiểm tra port 5672/5671, listener và đường mạng |
| `guest/guest` chạy trên host nhưng thất bại từ container khác | User `guest` bị giới hạn loopback theo mặc định | Tạo service account riêng và cấp quyền vhost |
| `ACCESS_REFUSED - Login was refused` | Sai user/password hoặc backend xác thực | Kiểm tra secret, user tồn tại và broker auth log |
| `ACCESS_REFUSED` khi mở vhost | Sai tên vhost hoặc user chưa được cấp quyền trong vhost | Tạo đúng vhost, kiểm tra `list_user_permissions` |
| Đăng nhập được nhưng `queue.declare` bị từ chối | User thiếu `configure` trên queue | Cấp quyền đúng tài nguyên hoặc provision topology ngoài app |
| `queue.bind` bị từ chối | Thiếu `write` trên queue hoặc `read` trên exchange | Kiểm tra regex quyền theo cả hai tài nguyên |
| `@RabbitListener` không tìm thấy queue | Sai vhost, queue chưa khai báo, auto-declare bị lỗi | Kiểm tra vhost, tên queue, quyền và Spring RabbitAdmin |
| `SSLHandshakeException` / `PKIX path building failed` | CA sai/thiếu, chain certificate không đầy đủ | Kiểm tra truststore/bundle, certificate chain |
| Hostname verification thất bại | DNS kết nối không có trong SAN server certificate | Dùng hostname đúng hoặc cấp lại certificate với SAN đúng |
| `bad_certificate` / `certificate_required` khi bật mTLS | Client không gửi cert, cert sai CA hoặc không có private key | Cấp client cert/key hợp lệ, kiểm tra yêu cầu mTLS của broker |
| TLS client nối vào cổng 5672 thông thường | Port 5672 chưa bật TLS | Dùng listener TLS thực tế (thường 5671) |
| Cấu hình `host` đúng nhưng vẫn kết nối node khác | `spring.rabbitmq.addresses` đang được cấu hình | Xem effective config, vì `addresses` ghi đè `host/port` |
| Ứng dụng chỉ khai báo được một phần topology | Regex không bao phủ exchange/queue/DLX hay binding | Đối chiếu từng lệnh với bảng `configure/write/read` |
| Thay password nhưng connection cũ còn hoạt động | Password được dùng khi xác thực connection; thay đổi thường có hiệu lực với kết nối mới | Quản lý vòng đời connection và rolling restart có kiểm soát |

**Về lỗi TLS:** không tắt xác minh chứng chỉ hoặc ép TLS phiên bản lỗi thời chỉ để chương trình kết nối được. Sửa đúng CA, SAN, certificate và chính sách listener của broker.

## 15. Bài thực hành tổng hợp

Thực hành theo từng giai đoạn:

1. Chạy RabbitMQ local, tạo vhost `orders-dev` và user `orders_app` với quyền phù hợp theo mục 5.
2. Tạo ứng dụng Spring Boot có `spring-boot-starter-rabbitmq`; dùng `application.yml` ở mục 6 và biến `RABBITMQ_PASSWORD`.
3. Thêm `OrderTopologyConfiguration`, `OrderMessagingService` và chạy ứng dụng. Gọi `publishCreated("O-1001")` từ luồng nghiệp vụ/test để gửi một sự kiện.
4. Kiểm tra trên Management rằng exchange và queue có trong vhost `orders-dev`, binding `created` đúng và `@RabbitListener` nhận được message.
5. Chuyển cấu hình vhost sang một tên chưa được tạo để quan sát lỗi. Sau đó tạo vhost nhưng chưa cấp quyền, quan sát lỗi xác thực/quyền và khắc phục đúng nguyên nhân.
6. Thử tách user publisher/consumer chỉ có quyền runtime như mục 5. Nếu Spring tự declare topology, ghi nhận lỗi thiếu quyền và chuyển sang provisioning topology bằng tài khoản riêng.
7. Trong môi trường riêng có CA và server certificate hợp lệ, bật listener TLS cổng 5671 và dùng SSL bundle; xác minh bằng `openssl s_client` và lệnh `list_connections` trên broker.
8. Với mTLS, yêu cầu client cert trên broker, cấu hình client certificate/private key trong SSL bundle và kiểm tra hành vi khi thiếu certificate.

**Câu hỏi phân tích:** nếu một ứng dụng đọc queue `orders.created` trên vhost `orders-dev` nhưng producer phát vào exchange cùng tên trong `orders-prod`, vì sao consumer sẽ không thấy message? Cần thay đổi vhost, cấu hình routing hay quyền nào để hai bên thực sự gặp nhau?

## 16. Tự kiểm tra kiến thức

1. Khác biệt giữa xác thực username/password và quyền `configure/write/read` là gì?
2. Vì sao `guest` thường chỉ dùng được với kết nối loopback?
3. User mới tạo có tự được quyền truy cập vhost `orders-dev` không?
4. Hai vhost có thể chứa queue cùng tên `orders.created` không? Có chia sẻ message không?
5. Khi khai báo `spring.rabbitmq.addresses`, Spring Boot còn ưu tiên `host/port` không?
6. Vì sao ứng dụng nối cổng TLS 5671 nhưng vẫn báo lỗi certificate?
7. Vì sao mTLS không tự động thay thế username/password AMQP?
8. Tại sao `@RabbitListener` có thể lỗi quyền ngay cả khi user kết nối vhost thành công?
9. Tại sao một client chỉ có quyền `read` trên queue không thể tự tạo binding queue với exchange?
10. Vì sao không thể dùng `localhost` để kết nối đến RabbitMQ ở container khác?

**Gợi ý đáp án:** (1) Authentication nhận diện user, authorization giới hạn hành động/tài nguyên; (2) RabbitMQ giới hạn user mặc định với loopback; (3) không, phải cấp `set_permissions`; (4) có, độc lập; (5) không, `addresses` ưu tiên; (6) chưa có CA tin cậy, cert hết hạn hoặc SAN không khớp; (7) mTLS xác thực ở tầng TLS, muốn dùng certificate làm AMQP identity phải cấu hình SASL EXTERNAL; (8) thiếu configure/write/read khi auto-declare; (9) binding cần write trên queue và read trên exchange; (10) `localhost` luôn là loopback của chính container đang chạy client.

## 17. Những điều cần ghi nhớ

- Tạo user ứng dụng riêng, cấp quyền **theo vhost và theo tên tài nguyên**; đừng dùng `guest/guest` cho workload ở xa hoặc production.
- `virtual-host` xác định không gian exchange, queue, binding và policy mà connection có thể truy cập. Vhost cách ly logic, không chia tách tài nguyên vật lý của cluster.
- Với Spring Boot RabbitMQ AMQP 0-9-1, dùng `spring.rabbitmq.*`; `addresses` ghi đè `host/port` và có thể chứa nhiều broker endpoint.
- Với TLS, dùng `amqps://` hoặc bật `ssl.enabled`, cấu hình truststore/SSL bundle và kiểm tra certificate chain cùng hostname.
- Với mTLS, thêm client certificate/private key; muốn certificate thay thế thông tin đăng nhập AMQP cần cấu hình **SASL EXTERNAL** riêng.
- Khi Spring tự khai báo topology, user cần đủ quyền `configure/write/read`. Nếu muốn runtime permissions tối thiểu, nên provision topology bằng tài khoản/tiến trình khác.
- Khi chẩn đoán lỗi, đi từ **DNS/TCP → TLS → authentication → vhost → quyền → topology** để xác định đúng lớp gây lỗi.

## Tài liệu tham khảo

- [Spring Boot — AMQP (RabbitMQ AMQP 0.9.1)](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): starter, `spring.rabbitmq.*`, địa chỉ broker và auto-configuration.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): danh sách thuộc tính RabbitMQ và TLS.
- [Spring Boot — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html): SSL bundle PEM/JKS, truststore và keystore.
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): user mặc định, `configure/write/read`, bảng quyền theo thao tác AMQP.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): không gian tài nguyên, tạo vhost và quyền truy cập.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS listener, certificate verification, mTLS và SASL EXTERNAL.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): listener TCP/TLS và port broker.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection factory, SSL và quản lý kết nối.
