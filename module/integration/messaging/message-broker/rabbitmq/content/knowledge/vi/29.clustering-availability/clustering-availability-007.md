# Client kết nối nhiều địa chỉ và vai trò của bộ cân bằng tải

> **Chương:** Cụm và tính sẵn sàng  
> **Phạm vi:** RabbitMQ cluster, AMQP 0-9-1, Java/Spring AMQP, Spring Boot, cân bằng tải TCP, DNS và khôi phục sau lỗi node.

## 1. Bài toán: RabbitMQ có ba node nhưng ứng dụng chỉ biết một địa chỉ

Giả sử hệ thống xử lý đơn hàng có cụm RabbitMQ:

- `rabbit-a.internal.example:5672`
- `rabbit-b.internal.example:5672`
- `rabbit-c.internal.example:5672`

Ứng dụng Spring Boot chỉ cấu hình:

```yaml
spring:
  rabbitmq:
    host: rabbit-a.internal.example
    port: 5672
```

Khi node A dừng để bảo trì, B và C có thể còn hoạt động, nhưng producer và consumer dùng **chỉ A** vẫn mất kết nối. Tính sẵn sàng của cluster **không tự động chuyển một TCP connection của client** sang node sống khác. Đường kết nối từ ứng dụng đến cluster cũng phải có phương án dự phòng.

Có hai cách phổ biến:

1. **Client biết nhiều địa chỉ:** thư viện chọn một endpoint đang sẵn sàng khi tạo kết nối hoặc khi phục hồi kết nối.
2. **Client chỉ biết một endpoint logic của load balancer:** bộ cân bằng tải chọn node đích cho kết nối TCP mới; client phải nối lại khi connection cũ mất.

Hai cách có thể dùng độc lập hoặc kết hợp, nhưng đều **không** thay thế quorum queue, publisher confirms, consumer acknowledgements và idempotency.

**Sau bài học, bạn có thể:**

- Phân biệt connection failover, load balancing, queue leader failover và message durability.
- Dùng `spring.rabbitmq.addresses`, `address-shuffle-mode` và `CachingConnectionFactory` để kết nối nhiều node.
- Giải thích cách Java client thuần dùng `Address[]` hoặc `AddressResolver`.
- Thiết kế TCP load balancer, health check, TLS, heartbeat và timeout cho kết nối AMQP dài hạn.
- Nhận biết giới hạn của DNS round-robin, load balancer một điểm lỗi và kết nối xuyên node đến queue leader.
- Viết kịch bản kiểm thử ngắt node, ngắt LB, mất quorum, publisher confirm mơ hồ và consumer redelivery.

## 2. Một kết nối AMQP luôn đi vào một node tại một thời điểm

Client AMQP 0-9-1 thiết lập **TCP connection** với một node RabbitMQ cụ thể, sau đó mở các **channel** trên connection đó. Trong thời gian connection còn sống, các lần publish/consume không tự được chia đều theo từng message giữa ba địa chỉ đã cấu hình.

```mermaid
flowchart TB
    APP["Order Service / RabbitTemplate"] --> CF["Spring CachingConnectionFactory"]
    CF -->|"một TCP connection đang hoạt động"| A["rabbit-a"]
    CF -. "địa chỉ dự phòng khi tạo connection mới" .-> B["rabbit-b"]
    CF -. "địa chỉ dự phòng khi tạo connection mới" .-> C["rabbit-c"]
    A <-->|"cluster communication"| B
    B <-->|"cluster communication"| C
    A <-->|"cluster communication"| C
    B --> Q[("orders.quorum — leader hoặc replica")]
    C --> Q
```

RabbitMQ cluster chia sẻ metadata cần thiết để ứng dụng có thể kết nối vào **một node phù hợp** và làm việc với các queue trong cluster. Một request AMQP vào node A có thể phải đi tiếp qua mạng nội bộ cluster đến node đang giữ **leader** của queue, tùy queue type và topology.

Ba khái niệm cần tách:

| Khái niệm | Câu hỏi | Ai chịu trách nhiệm? |
| --- | --- | --- |
| **Connection failover** | TCP tới A chết, client kết nối được B không? | Java client/Spring recovery + danh sách địa chỉ hoặc LB |
| **Queue leader failover** | Leader queue mất, replica nào được bầu thay? | RabbitMQ và loại queue (ví dụ quorum queue) |
| **Message durability** | Message đã publish/đã nhận có mất hoặc lặp không? | Queue type, persistence, publisher confirm, ACK, idempotency |
| **Load balancing** | Các connection mới được phân bổ thế nào giữa A/B/C? | Thứ tự/chiến lược chọn địa chỉ của client hoặc TCP load balancer |

**Điểm mấu chốt:** ba endpoint trong `addresses` là danh sách **nơi có thể kết nối**, không phải ba bản sao của một lần `basic.publish`. RabbitMQ tự xử lý việc chuyển tiếp trong cluster; producer không được tùy tiện publish một message giống nhau vào cả ba node để “tăng HA”.

## 3. Điều kiện bắt buộc: các endpoint phải thuộc đúng một cluster

Một sai lầm nguy hiểm là đặt địa chỉ của **ba RabbitMQ broker độc lập** (mỗi broker có vhost, queue và metadata riêng) vào một danh sách `addresses` rồi tưởng chúng là một cluster.

```text
Sai:
  broker A độc lập có queue orders
  broker B độc lập không có queue orders
  broker C độc lập có queue orders khác nội dung
  client addresses = A,B,C

=> Kết nối tới B có thể thành công ở TCP/AMQP
   nhưng queue và message KHÔNG đồng nhất giữa các broker.
```

Danh sách endpoint dùng làm **failover của cùng hệ thống dữ liệu** nên trỏ tới các node thuộc **cùng RabbitMQ cluster**, cùng môi trường và vhost logic; credentials/TLS và chính sách truy cập phải tương thích.

Trước khi cấu hình multi-address, xác minh trên broker test:

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics -s listeners
rabbitmqctl list_vhosts name
```

Các lệnh này là ví dụ chạy với quyền trên node RabbitMQ; `cluster_status` dùng để xác nhận membership/node health, còn `listeners` cho biết port AMQP thực tế. Không dùng kết quả “port 5672 mở” làm bằng chứng các broker chia sẻ cùng queue.

Một **quorum queue** cần đa số replica hoạt động để tiếp tục một số thao tác; hai node còn TCP listener không đồng nghĩa một queue cụ thể đã có quorum. Classic queue gắn với node lưu dữ liệu cũng có thể không sẵn sàng khi node đó chết dù node khác nhận được connection.

## 4. Cách 1: cấu hình nhiều địa chỉ trong Spring Boot

Với Spring Boot dùng RabbitMQ AMQP 0-9-1 và Spring AMQP, cấu hình `spring.rabbitmq.addresses`. Ví dụ môi trường private network có TLS:

```yaml
spring:
  rabbitmq:
    addresses: "rabbit-a.internal.example:5671,rabbit-b.internal.example:5671,rabbit-c.internal.example:5671"
    address-shuffle-mode: random
    virtual-host: prod.orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
    connection-timeout: 5s
    requested-heartbeat: 30s

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        prefetch: 20
```

Các hostname và giá trị chỉ minh họa; phải thay bằng DNS, vhost và secrets đã được cấp trên môi trường thực. TLS endpoint `5671` phải thực sự được mở trên **cả ba node**, certificate SAN/trust chain phải khớp tên client sử dụng. Không bật `ssl.enabled=true` mà giữ backend chỉ phục vụ AMQP plaintext.

**Ý nghĩa các cấu hình:**

| Thuộc tính | Vai trò | Không được nhầm với |
| --- | --- | --- |
| `addresses` | Danh sách các endpoint để thiết lập connection | Tự phát mỗi message tới ba node |
| `address-shuffle-mode` | Cách sắp thứ tự/chọn địa chỉ khi tạo connection mới | RabbitMQ queue leader election |
| `connection-timeout` | Timeout cho **một lần thử kết nối TCP** | Toàn bộ thời gian ứng dụng sẽ cố phục hồi |
| `requested-heartbeat` | Giá trị heartbeat AMQP được thương lượng với broker | Tốc độ gửi message, thời gian broker ACK |
| `ssl.enabled` | Bật TLS phía client AMQP | Bảo mật quản trị/cluster giữa node |
| `publisher-confirm-type` | Nhận xác nhận broker cho publish | Consumer đã xử lý nghiệp vụ |
| `publisher-returns` + `mandatory` | Phát hiện message không route tới queue | Phát hiện mọi queue replica đã online |
| `listener.simple.*` | Điều chỉnh listener container/ACK/prefetch | Lựa chọn node kết nối |

Khi `spring.rabbitmq.addresses` đã được cung cấp, các giá trị `spring.rabbitmq.host` và `port` đơn lẻ thường **bị bỏ qua**. Đừng cấu hình cả hai rồi kỳ vọng framework kết hợp tất cả thành danh sách.

Trong Spring Boot 3.5, `spring.rabbitmq.address-shuffle-mode` có default công bố là `none`. Spring AMQP kể từ 3.0 có mô tả hành vi lựa chọn ngẫu nhiên ở cấp connection factory khi dùng nhiều địa chỉ. Vì lớp auto-configuration và phiên bản có thể ảnh hưởng kết quả, hãy **đặt tường minh `random` hoặc `none`** theo mục tiêu và kiểm tra trên đúng phiên bản ứng dụng, thay vì suy luận từ một tài liệu khác phiên bản.

### 4.1. Có nên dùng URI trong danh sách?

Spring Boot hỗ trợ AMQP URI trong `addresses`. Ví dụ một endpoint:

```yaml
spring:
  rabbitmq:
    addresses: "amqps://rabbit-a.internal.example:5671"
```

Khi URI chứa username/password/vhost, thứ tự ưu tiên và URL encoding cần khớp theo Spring Boot phiên bản đang dùng. Với nhiều node cùng credential và vhost, cấu hình `host:port` cộng các thuộc tính `username`, `password`, `virtual-host` thường dễ đọc và tránh lộ secrets trong connection URL.

**Không log nguyên URI có password** và không đặt credential trực tiếp trong file cấu hình commit lên git.

## 5. Spring AMQP: `CachingConnectionFactory` xử lý kết nối ra sao?

`CachingConnectionFactory` là cơ chế kết nối phổ biến trong Spring AMQP. Chế độ mặc định `CacheMode.CHANNEL` thường dùng **một physical connection được chia sẻ** trong ứng dụng, và cache các channel trên nó.

Điều này có hai hệ quả:

1. `addresses=A,B,C` không có nghĩa ứng dụng luôn có **ba TCP connection** hoạt động cùng lúc.
2. Khi connection tới A bị đóng, Spring có thể tạo connection mới và chọn B hoặc C; **listener container** sẽ tạo lại consumer, còn publisher phải xử lý việc gửi lỗi trong giai đoạn gián đoạn.

Ví dụ Java cấu hình thủ công (chỉ dùng khi thật sự cần thay Spring Boot auto-configuration):

```java
import org.springframework.amqp.rabbit.connection.AbstractConnectionFactory.AddressShuffleMode;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MultiNodeConnectionConfig {

    @Bean
    CachingConnectionFactory rabbitConnectionFactory() {
        CachingConnectionFactory cf = new CachingConnectionFactory();

        cf.setAddresses(
            "rabbit-a.internal.example:5672," +
            "rabbit-b.internal.example:5672," +
            "rabbit-c.internal.example:5672"
        );
        cf.setUsername(System.getenv("RABBITMQ_USERNAME"));
        cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        cf.setVirtualHost("prod.orders");

        // Không để thứ tự node tạo hotspot cố định ở node A.
        cf.setAddressShuffleMode(AddressShuffleMode.RANDOM);
        return cf;
    }
}
```

Đây là **ví dụ connection factory thủ công cho endpoint không TLS trong mạng lab riêng**, không phải cấu hình production đầy đủ. Nếu tự định nghĩa bean `ConnectionFactory`, Spring Boot có thể lùi khỏi auto-configuration và không áp dụng toàn bộ `spring.rabbitmq.*` như trước. Khi triển khai thật phải xử lý SSL/TLS, credentials, timeouts, publisher confirms, channel cache và listener tuning; thường **ưu tiên `application.yml`** ở mục 4.

### 5.1. Các chế độ thứ tự địa chỉ

| Chế độ | Ý nghĩa thực tế | Khi phù hợp |
| --- | --- | --- |
| `NONE` | Giữ thứ tự danh sách; thử từ đầu đến khi kết nối được | Muốn ưu tiên node/site cụ thể; có nguy cơ dồn traffic vào endpoint đầu |
| `RANDOM` | Xáo địa chỉ khi thiết lập connection | Phân tán connection mới giữa nhiều node khỏe mạnh |
| `INORDER` | Sau lần kết nối thành công, quay vòng vị trí địa chỉ đầu trong danh sách | Mẫu phân tán có thứ tự theo nhiều lần tạo connection |

**Cẩn trọng với `INORDER`:** Nếu `CachingConnectionFactory` chỉ giữ một connection lâu dài, có thể không thấy xoay vòng liên tục. Không tăng số connection hay chuyển `CacheMode.CONNECTION` chỉ để “thấy cả ba node đều được dùng”. Spring AMQP cảnh báo rằng automatic declaration của `RabbitAdmin` **không được hỗ trợ** khi dùng `CacheMode.CONNECTION`; thay đổi cache mode cần thiết kế riêng.

Nếu cần kiểm soát địa chỉ theo service discovery, `CachingConnectionFactory` còn hỗ trợ `AddressResolver`; cơ chế này có thể **ghi đè** danh sách `addresses` và `host/port`. Khi đã cấu hình resolver riêng, phải kiểm tra endpoint nào thật sự được trả về theo từng lần tạo connection.

## 6. Java client thuần: danh sách `Address[]` không phải connection pool

Nếu không dùng Spring, RabbitMQ Java client chấp nhận danh sách endpoint khi gọi `newConnection`:

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class MultiAddressClientDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("lab");

        Address[] addresses = {
            new Address("rabbit-a.internal.example", 5672),
            new Address("rabbit-b.internal.example", 5672),
            new Address("rabbit-c.internal.example", 5672)
        };

        try (Connection connection = factory.newConnection(addresses)) {
            System.out.println("Connected to RabbitMQ cluster");
            // Tạo channel, khai báo topology và xử lý message ở đây.
        }
    }
}
```

Client thử các địa chỉ cho tới khi thiết lập được **một connection**. Với Java client thuần, automatic recovery của connection/topology được bật mặc định trong các phiên bản hiện đại. Sau khi mất connection, client có thể thử lại các endpoint, nhưng **initial connection failure** không tự được Java client “recover” nếu `newConnection(...)` lần đầu ném lỗi; ứng dụng phải retry initial connect theo chính sách riêng.

Trong **Spring AMQP**, không bật thêm automatic recovery của Java client bên dưới `CachingConnectionFactory`, vì Spring đã quản lý lại connection, consumer và topology. Chồng hai cơ chế dễ gây vòng recovery phức tạp. Một dự án dùng cả Spring và Java client trực tiếp nên tạo connection factory riêng cho phần Java thuần.

### 6.1. `AddressResolver` và DNS

Java client hỗ trợ `AddressResolver` và các cách giải quyết hostname qua DNS. Resolver hữu ích khi node được thêm/xóa trong môi trường động: danh sách endpoint có thể cập nhật trong lần tạo hoặc khôi phục connection tiếp theo.

Tuy nhiên:

- DNS response và Java/JVM DNS cache có TTL/behavior riêng.
- Một IP đã bị xóa khỏi DNS không làm TCP connection hiện tại biến mất ngay.
- Resolver không chữa được lỗi authentication, sai vhost, thiếu queue, hoặc queue mất quorum.
- Đối với địa chỉ đổi liên tục, phải kiểm tra cả DNS TTL, cơ chế refresh ở client, kết nối dài hạn và monitoring.

## 7. Cách 2: dùng TCP load balancer ở trước cluster

Một **TCP load balancer (L4)** nhận connection từ ứng dụng rồi kết nối tới một node backend đang được coi là healthy:

```mermaid
flowchart LR
    APP["Ứng dụng Spring Boot"] -->|"amqps://rabbitmq.internal:5671"| LB{{"TCP load balancer"}}
    LB -->|"connection #1"| A["rabbit-a:5671"]
    LB -. "connection mới tiếp theo" .-> B["rabbit-b:5671"]
    LB -. "connection mới khác" .-> C["rabbit-c:5671"]
    A <-->|"cluster routing"| B
    B <-->|"cluster routing"| C
```

Client chỉ biết hostname ổn định như `rabbitmq.internal.example`. Khi node backend bị gỡ vì bảo trì, LB tránh chọn nó cho **connection mới**. LB không tự di chuyển một **TCP connection đang sống** sang backend khác mà giữ nguyên AMQP channel/consumer state; khi backend cũ mất, connection client có thể bị cắt hoặc timeout và **client vẫn phải reconnect**.

Đối với AMQP 0-9-1, client connection thường **sống lâu**; đây không phải HTTP request/response để load balancer chọn backend lại sau mỗi request.

### 7.1. LB giải quyết gì và không giải quyết gì?

| LB làm được | LB **không** tự làm |
| --- | --- |
| Cung cấp hostname/địa chỉ ổn định khi đổi danh sách node | Replicate queue data hoặc tự bầu quorum leader |
| Phân bổ **kết nối TCP mới** lên các backend khỏe | Cân bằng **từng message** qua các node |
| Tách network endpoint client khỏi IP nội bộ node | Bảo đảm RabbitMQ queue trên node vừa chọn đang sẵn sàng |
| Health check và ngừng cấp connection mới cho node lỗi | Tái tạo message/chạy lại consumer logic sau connection reset |
| Drain backend trước nâng cấp có kế hoạch | Duy trì channel/transaction/ACK của connection đã chết |
| Hạn chế truy cập trực tiếp node từ subnet ứng dụng | Thay thế TLS, AMQP credentials và network ACL |

Nếu HAProxy/NLB là **một điểm lỗi duy nhất**, cụm RabbitMQ ba node vẫn có thể bị “mất dịch vụ” đối với client khi LB chết. Hạ tầng LB cũng cần thiết kế high availability: managed LB nhiều zone, cặp proxy HA hoặc DNS failover có thời gian chuyển hợp lý. Không nên chuyển SPOF từ broker node sang proxy.

## 8. Ví dụ HAProxy cho AMQP TLS passthrough

Một cấu hình HAProxy minh họa khi **cả ba RabbitMQ node đều có AMQP TLS listener ở 5671**:

```haproxy
global
    maxconn 4096

defaults
    mode tcp
    timeout connect 5s
    timeout client  1h
    timeout server  1h

frontend rabbitmq_amqps
    bind 10.20.0.20:5671
    mode tcp
    default_backend rabbitmq_nodes

backend rabbitmq_nodes
    mode tcp
    balance leastconn
    option tcp-check
    server rabbit_a 10.20.0.11:5671 check inter 3s fall 2 rise 2
    server rabbit_b 10.20.0.12:5671 check inter 3s fall 2 rise 2
    server rabbit_c 10.20.0.13:5671 check inter 3s fall 2 rise 2
```

Đây là mẫu **hạ tầng giả định**: IP nội bộ, chứng chỉ, timeouts và giới hạn `maxconn` phải được điều chỉnh theo thực tế. `mode tcp` cần thiết cho AMQP: **không** đặt AMQP traffic qua một HTTP reverse proxy thông thường chỉ hiểu HTTP headers/path.

Với **TLS passthrough**, HAProxy không giải mã payload AMQP. RabbitMQ node phía sau phải trả certificate đáng tin cậy và phù hợp với **hostname mà client kiểm tra** (ví dụ `rabbitmq.internal.example`), hoặc SAN được thiết kế cho endpoint đó. Nếu mỗi node chỉ có cert cho `rabbit-a.internal.example`, client kết nối với LB DNS có thể thất bại ở hostname verification.

**Health check trên TCP** chỉ chứng minh backend chấp nhận TCP connection ở cổng kiểm tra. Nó không xác minh một quorum queue đã có đa số replica, message đang route đúng, vhost/credentials hợp lệ hoặc broker không bị flow control. Có thể mở rộng bằng kiểm tra application-aware phù hợp RabbitMQ (và quyền cần thiết), nhưng nên tách **LB readiness** khỏi kiểm thử end-to-end nghiệp vụ.

**Idle timeout:** Broker và client cần duy trì kết nối dài hạn. Nếu LB đóng TCP connection “nhàn rỗi” quá sớm, consumer liên tục disconnect/reconnect dù node khỏe. Giá trị `1h` ở đây chỉ minh họa timeout TCP tương đối dài; thiết lập thực tế phải nhất quán với heartbeat và giới hạn nhà cung cấp LB.

### 8.1. TLS termination thay vì passthrough?

Nếu LB terminate TLS:

```text
Client --TLS--> LB --(plain TCP hoặc TLS)--> RabbitMQ
```

Phải quyết định rõ mức tin cậy của chặng LB–RabbitMQ. Với dữ liệu nhạy cảm, **re-encrypt backend** hoặc dùng TLS passthrough, không giả định TLS client–LB đã bảo vệ mọi hop. Nếu bật PROXY protocol để giữ IP nguồn, RabbitMQ và LB phải được cấu hình **đồng bộ**; chỉ bật ở một phía có thể phá AMQP handshake.

## 9. Heartbeat, TCP keepalive và timeout LB

RabbitMQ dùng **AMQP heartbeats** để phát hiện peer chết khi TCP không thông báo đóng kết nối rõ ràng. Tần suất frame heartbeat thường xấp xỉ một nửa giá trị timeout heartbeat được thương lượng, và lưu lượng AMQP bình thường cũng có thể đáp ứng liveness.

Ví dụ:

```yaml
spring:
  rabbitmq:
    requested-heartbeat: 30s
    connection-timeout: 5s
```

Giá trị 30 giây là mốc thực hành, không phải thời hạn bắt buộc cho mọi môi trường. Khi heartbeat timeout được thương lượng là 30 giây, lưu lượng heartbeat có thể xuất hiện khoảng 15 giây/lần. LB nên có idle timeout dài hơn khoảng không hoạt động hợp lệ của connection.

Phân biệt:

- **Connection timeout:** một lần mở TCP connection được phép chờ bao lâu.
- **Heartbeat timeout:** phát hiện connection tưởng còn sống nhưng peer không còn phản hồi.
- **LB idle timeout:** LB chủ động đóng connection thiếu lưu lượng trong khoảng thời gian đã cấu hình.
- **Consumer recovery interval/backoff:** Spring listener container chờ bao lâu trước lần thử lại.
- **Publish timeout/confirm timeout:** ứng dụng chờ phản hồi từ broker bao lâu; có thể mơ hồ khi network lỗi.

**Tránh heartbeat quá ngắn** trên đường mạng có jitter, pause GC hoặc độ trễ cao: false positive có thể tạo reconnect storm. Ngược lại, disable heartbeat mà không có TCP keepalive phù hợp khiến phát hiện kết nối chết mất rất lâu. Cần quan sát logs/metrics khi điều chỉnh.

LB có thể phát hiện backend chết nhanh hơn heartbeat, nhưng **client trên connection cũ vẫn cần cơ chế phát hiện và tạo connection mới**. Việc LB chuyển node trong danh sách backend không tương đương làm AMQP connection hiện tại được hồi phục.

## 10. DNS, round-robin và service discovery

Nếu cluster có hostname `rabbitmq.internal.example` trả nhiều IP backend, client có thể chọn một địa chỉ theo DNS resolution. Đây là kiểu cân bằng đơn giản nhưng có giới hạn:

| Cách | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Danh sách hostname tường minh ở client | Dễ hiểu, chọn node dự phòng chủ động | Thay cluster membership cần cập nhật cấu hình |
| DNS A/AAAA nhiều bản ghi | Endpoint logic ổn định, có thể đổi IP | Cache TTL/JVM và dead record có thể làm failover chậm |
| TCP load balancer | Health check, vận hành backend tập trung | Thêm hop, thêm tầng lỗi, LB có thể quá tải |
| Multi-address gồm **hai LB độc lập** | Dự phòng cả endpoint LB | Cấu hình hai lớp, cần tránh route sai cluster |
| Service discovery/AddressResolver | Thích hợp môi trường node đổi động | Cần triển khai/kiểm thử resolver và failure handling |

**DNS TTL ngắn không bắt buộc Java process ngay lập tức chuyển địa chỉ**: JVM/OS có cache, connection đã mở vẫn giữ IP cũ, và client chỉ resolve lại khi thực sự kết nối mới hoặc resolver được gọi. DNS round-robin cũng không tự kiểm tra khả năng xử lý quorum queue.

**Ví dụ kiến trúc kết hợp:** Spring Boot dùng danh sách `lb-zone-a.internal:5671,lb-zone-b.internal:5671`; hai LB độc lập cùng dẫn tới node khỏe của một cluster, khác zone hoặc có cơ chế failover. Khi một LB unavailable, client có lựa chọn khác. Cần xác minh LB không đưa client tới **hai cluster dữ liệu khác nhau**.

## 11. Kết nối tới node khác có thể làm tăng hop nội bộ

RabbitMQ có thể tiếp nhận AMQP ở node A trong khi queue `orders.qq` có leader trên node C. Khi đó request có thể cần đi qua mạng nội bộ cluster.

```mermaid
flowchart LR
    P["Producer"] --> A["Node A — ingress AMQP"]
    A -->|"nội bộ cluster"| C["Node C — quorum leader"]
    C --> B["Node B — quorum follower"]
    C --> D["Node D — quorum follower"]
```

Kết nối đến một node không giữ leader **không nhất thiết sai**. RabbitMQ đã thiết kế để client có thể sử dụng cluster qua các node khác nhau. Tuy nhiên, trong workload lớn, các hop mạng có thể tăng latency hoặc lượng traffic giữa node.

Một số tùy chọn nâng cao trong Spring AMQP cho phép routing connection theo node phù hợp (ví dụ `LocalizedQueueConnectionFactory` dùng thông tin từ Management API để xác định vị trí queue). Đây là tối ưu có điều kiện:

- Cần API management và quyền phù hợp, tạo thêm phụ thuộc vào management plane.
- Leader có thể thay đổi sau failover, không thể cache vị trí mãi mãi.
- Một số listener container/connection routing bị giới hạn theo số queue mỗi listener.
- Việc tối ưu leader affinity **không** làm mất yêu cầu HA, publisher confirm và idempotency.

**Khuyến nghị:** Đầu tiên làm đúng failover và bảo đảm dữ liệu, sau đó đo intra-cluster traffic/latency để xác định có cần queue locality hay không. Đừng hardcode mọi consumer vào leader cố định.

## 12. Mối quan hệ giữa client failover và quorum queue

Xét một quorum queue có ba replica, leader ban đầu ở node A, followers ở B và C.

| Sự cố | Client có thể mở TCP ở B/C? | Quorum queue có thể xử lý? | Vì sao? |
| --- | --- | --- | --- |
| A khỏe, B/C khỏe | Có | Có | Tất cả replica đang hoạt động |
| A chết, B và C còn hoạt động, leader mới được bầu | Có | Thường có sau failover | Đa số 2/3 còn hoạt động |
| A và B chết, chỉ C còn hoạt động | Có thể vẫn mở TCP tới C | **Không thể** tiếp tục thao tác yêu cầu quorum | Không còn đa số replica |
| Mất kết nối từ app tới A, broker cluster vẫn khỏe | Có thể mở B/C | Có nếu client reconnect và queue healthy | Sự cố đường mạng client |
| LB vẫn nhận TCP tới node nhưng leader election đang diễn ra | Có thể | Có thể tạm không | Health TCP không kiểm tra trạng thái queue |

Con số chỉ minh họa quorum queue 3 replica. Với quorum queue cấu hình nhóm khác, tỷ lệ đa số thay đổi. Queue classic có quy tắc availability riêng: node còn hoạt động không nhất thiết truy cập được queue cổ điển từng lưu trên node vừa chết.

**Quorum chỉ trả lời “bên broker có đủ replica để hoạt động không?”**; multi-address/LB trả lời “client còn đường kết nối tới broker không?”. Hai điều kiện đều cần nhưng **không đủ** để suy ra end-to-end exactly-once.

## 13. Failover không phải replay tự động message đã mất xác nhận

Một producer gửi sự kiện `evt-42` qua connection A:

```mermaid
sequenceDiagram
    participant P as Order producer
    participant A as RabbitMQ node A
    participant B as RabbitMQ node B
    participant C as Consumer
    P->>A: basic.publish(evt-42)
    A--xP: publisher confirm không đến do connection đứt
    Note over P: Chưa rõ message đã được broker nhận hay chưa
    P->>B: reconnect
    P->>B: retry evt-42 với cùng eventId
    B->>C: một hoặc nhiều delivery của evt-42
    Note over C: Phải idempotent theo eventId
```

Sau connection loss, publisher có thể ở **trạng thái mơ hồ**:

- Message có thể chưa đến broker.
- Message có thể đã được broker chấp nhận nhưng **publisher confirm bị mất**.
- Khi retry, message có thể được lưu **hai lần**; consumer có thể nhận trùng.

Do đó cần:

1. **Publisher confirms:** kiểm tra broker xác nhận publish, không chỉ kiểm tra `convertAndSend` không ném lỗi.
2. **Mandatory + returns:** nếu exchange không route vào queue đích, broker có thể trả `NO_ROUTE`; confirm ACK vẫn có thể xảy ra.
3. **Stable event ID:** retry cùng sự kiện giữ nguyên định danh nghiệp vụ.
4. **Idempotent consumer:** unique constraint/inbox theo `eventId` trong cùng transaction với business effect.
5. **Transactional outbox** (khi cần): bảo toàn sự kiện cần publish khi DB commit và broker unavailable.
6. **Bounded backoff + jitter:** tránh hàng trăm instance retry đồng bộ gây reconnect storm.

**Không** dùng “đa node + LB” làm lý do bỏ publisher confirms. Connection đang sống không chứng minh thông điệp đã được route và ghi bền vững.

## 14. Consumer redelivery và ACK sau chuyển node

Một consumer nhận event, commit database rồi mất connection trước khi broker nhận `basic.ack`:

```text
T0: Consumer trên node A nhận delivery eventId=evt-42.
T1: Ghi DB thành công.
T2: Connection A đứt trước khi broker chắc chắn nhận ACK.
T3: Spring listener container tạo consumer mới trên node B.
T4: Event có thể được redeliver do delivery cũ chưa ACK.
T5: Consumer kiểm tra eventId, bỏ qua side effect đã commit,
    sau đó trả thành công để ACK delivery mới.
```

Các lưu ý:

- Delivery tag thuộc **channel**. Tag cũ không có ý nghĩa để ACK trên channel mới.
- `AcknowledgeMode.AUTO` của Spring ACK khi listener xử lý thành công; nó không thay idempotency.
- `AcknowledgeMode.MANUAL` đòi code ACK/NACK trên **channel hiện tại**.
- Failover giữa node có thể tạo **redelivery**, không đồng nghĩa RabbitMQ “gửi sai”.
- Nếu không còn quorum, consumer có thể không tiếp tục được dù đã kết nối TCP sang node còn sống.

Khôi phục connection/consumer là cơ chế **liveness**, còn tránh xử lý nghiệp vụ trùng là cơ chế **correctness**.

## 15. So sánh bốn kiến trúc phổ biến

| Phương án | Cấu hình phía client | Ưu điểm | Rủi ro/chú ý |
| --- | --- | --- | --- |
| Một node cố định | `host=rabbit-a` | Đơn giản | Node A thành SPOF ở đường kết nối |
| Nhiều node trực tiếp | `addresses=a,b,c` | Không cần thêm LB; client tự chọn endpoint | Danh sách stale, cần config update/service discovery |
| Một TCP LB | `host=rabbitmq.internal` | Endpoint ổn định, health check, phân phối connection | LB thành SPOF nếu không HA; timeout và health check cần đúng |
| Hai LB + client nhiều địa chỉ | `addresses=lb-a,lb-b` | Dự phòng tầng LB và backend | Chi phí vận hành/quan sát cao; phải route vào cùng cluster |

**Chọn phương án theo yêu cầu:** Nếu có managed private LB sẵn sàng cao và vận hành tập trung, endpoint LB thường đơn giản. Với ít node và client hỗ trợ danh sách địa chỉ tốt, multi-address trực tiếp có thể tránh thêm tầng proxy. Với yêu cầu rất cao, có thể kết hợp nhưng không nên phức tạp hóa khi chưa xác định failure domain và phương án kiểm thử.

Đối với **Kubernetes**: một Service TCP trước các pod RabbitMQ có thể tạo endpoint ứng dụng ổn định, nhưng Service routing/readiness phải phân biệt traffic client với peer discovery của cluster. StatefulSet headless Service thường phục vụ định danh node/peer discovery; nó **không tự động là endpoint cân bằng tải đủ tốt** cho mọi loại client. Đừng để readiness check dựa riêng trên TCP nếu ứng dụng cần bảo đảm một queue cụ thể hoạt động.

## 16. Quan sát hệ thống để phân biệt lỗi

| Tín hiệu | Phản ánh điều gì? | Khi cảnh báo |
| --- | --- | --- |
| Connections by node | Phân bố TCP connections giữa A/B/C | Tất cả connections dồn vào một node ngoài dự kiến |
| Connect attempts / reconnects | Khả năng truy cập node/LB, mạng có ổn định không? | Liên tục reconnect dù node khỏe |
| Heartbeat misses / socket resets | Kết nối bị cắt hoặc peer không phản hồi | LB idle timeout, network flap |
| LB backend health | Node được LB coi là reachable | TCP khỏe nhưng app/queue lỗi vẫn có thể xảy ra |
| LB connection count/throughput | Có điểm nghẽn tại proxy không? | Băng thông/conn limit chạm ngưỡng |
| Cluster membership / net split | Node còn nhìn thấy nhau không? | Node ra khỏi cluster, phân vùng |
| Quorum leader/reports/replica health | Queue có đủ replica và leader không? | Thiếu quorum, leader election kéo dài |
| Queue ready/unacked | Backlog và các message đang xử lý | Backlog tăng sau failover |
| Publisher confirm latency/nacks | Broker xử lý publish chậm/lỗi | Confirm timeout trong lúc reconnect/leader election |
| Consumer count / redelivered | Listener đã hoạt động lại và có xử lý trùng không? | Consumer không trở lại, redelivery tăng đột biến |
| Connection names / client properties | Phân biệt app instance và target node | Khó xác định service nào đang lỗi |

Một metric **số connection đang mở** chưa đủ chứng minh **message processing** đã phục hồi. Cần một phép kiểm tra end-to-end trên queue thử nghiệm: publish sự kiện có ID riêng → broker confirm → consumer nhận → commit nghiệp vụ → ACK/metric thành công.

### 16.1. Lệnh xem trên cluster test

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics -s listeners
rabbitmqctl list_connections name user vhost peer_host state
rabbitmqctl list_queues name type messages_ready messages_unacknowledged consumers
```

Tùy phiên bản RabbitMQ và quyền, danh sách column của `list_queues` có thể khác; kiểm tra help/CLI của phiên bản đang chạy. Các lệnh trên dành cho node có quyền quản trị, không chạy thông qua credential runtime publisher.

## 17. Kịch bản kiểm thử failover có thể lặp lại

Thực hiện trên **cluster test ba node thực sự**, không phải ba broker độc lập; nếu có LB, dùng một LB test riêng. Không dừng node hay sửa firewall trên môi trường đang chia sẻ với người dùng khác.

### Kịch bản A — initial connect khi node đầu tiên chết

1. Xác nhận node B và C nằm trong cùng cluster với A và các vhost/queue cần thiết đã tồn tại.
2. Cấu hình client `addresses=A,B,C` với `address-shuffle-mode=none` để thứ tự thử rõ ràng.
3. Dừng node A **trên cluster test** trước khi khởi động client; xác minh client kết nối được B/C.
4. Gửi sự kiện test, chờ publisher confirm, đọc/ACK từ queue thử nghiệm.
5. Ghi node được chọn, connect latency và số lần failed attempt.

**Đạt:** Client kết nối được node còn sống và luồng message hoạt động, không chỉ thành công ở TCP.

### Kịch bản B — mất node trong khi đang consume

1. Dùng quorum queue ba replica trên cluster test, xác minh leader và số replica.
2. Khởi chạy listener Spring, theo dõi consumer count và số message đã xử lý.
3. Dừng node đang giữ TCP connection của client; không đồng thời giết hai node.
4. Quan sát connection error, listener recovery, kết nối mới tới node sống, consumer đăng ký lại.
5. Gửi thêm sự kiện mới và đối chiếu số message theo `eventId`.

**Đạt:** Listener hồi phục không cần restart application; có thể giải thích redelivery sau connection loss.

### Kịch bản C — LB backend health và connection đang sống

1. Cho Spring kết nối vào LB test, xác minh backend thực tế (A).
2. Đánh dấu A không nhận **connection mới** ở LB nhưng chưa đóng connection cũ.
3. Ghi nhận rằng connection đang sống có thể **tiếp tục đi tới A**; LB không tự chuyển nó sang B.
4. Chủ động đóng connection test hoặc dừng A theo quy trình đã phê duyệt; quan sát Spring reconnect qua LB tới B/C.
5. Kiểm tra consumer/publisher confirm sau reconnect.

**Đạt:** Phân biệt backend draining với live TCP migration, không kỳ vọng LB di chuyển channel.

### Kịch bản D — mất LB đơn

1. Dùng kiến trúc chỉ một LB test.
2. Dừng LB, giữ ba RabbitMQ node khỏe.
3. Ghi nhận ứng dụng không còn endpoint truy cập dù cluster khỏe.
4. Khôi phục LB hoặc dùng secondary LB đã cấu hình; quan sát reconnect.

**Đạt:** Chỉ ra LB single point of failure và phương án HA.

### Kịch bản E — mất đa số quorum queue

1. Trong cluster test có quorum queue ba replica, ghi nhận nó hoạt động ban đầu.
2. Thực hiện mô phỏng hỏng hai replica **chỉ khi được phép và đã có phương án khôi phục**.
3. Kết nối tới node còn sống, quan sát TCP/AMQP có thể vẫn mở trong khi thao tác queue không thể hoàn tất vì thiếu quorum.
4. Phục hồi node/replica, kiểm tra leader, confirm và queue health.

**Đạt:** Không đánh đồng “client connected” với “quorum queue available”.

### Kịch bản F — xác nhận publish bị mất

1. Dùng một sự kiện test có `eventId` cố định.
2. Mô phỏng network failure khi publish/confirm xảy ra, không tạo sự cố production.
3. Ghi trạng thái mơ hồ của publisher thay vì mặc định “chưa gửi”.
4. Retry có kiểm soát, giữ `eventId` và xác minh consumer idempotent.
5. So sánh số lần publish, queue delivery và số lần business side effect.

**Đạt:** Chỉ ra publisher confirms + idempotency/outbox mới giải quyết được nguy cơ duplicate/loss.

### Kịch bản G — kiểm tra heartbeat và LB idle timeout

1. Trên LB test, đặt idle timeout quá ngắn có chủ đích.
2. Cho consumer không nhận message trong một khoảng nhưng vẫn bật AMQP heartbeats.
3. Quan sát connection reset hoặc heartbeat/liveness tương ứng.
4. Tăng idle timeout hợp lý, đối chiếu số lần reconnect.

**Đạt:** Diễn giải đúng sự khác biệt giữa idle timeout của proxy và connection timeout/heartbeat của AMQP.

## 18. Sai lầm thường gặp và cách xử lý

| Anti-pattern | Vì sao sai? | Khuyến nghị |
| --- | --- | --- |
| Liệt kê ba broker độc lập trong `addresses` | Không có shared queue state, failover tạo sai dữ liệu | Chỉ trỏ các node của **cùng cluster** |
| Cho rằng `addresses=A,B,C` tạo ba connection luôn sẵn | Mỗi connection chỉ chọn một endpoint, `CachingConnectionFactory` mặc định chia sẻ connection | Đo physical connections, hiểu cache mode |
| Cho rằng LB chuyển được TCP session sang node mới | Không thể giữ nguyên AMQP channel khi backend chết | Thiết kế reconnect/recovery |
| Tạo connection cho từng lần publish để “cân bằng” | Tốn TCP/TLS handshake, broker resources | Dùng connection/channel lâu dài và pool/cache phù hợp |
| Dùng HTTP LB cho AMQP | AMQP 0-9-1 không phải HTTP | TCP/L4 LB hoặc proxy AMQP-aware được hỗ trợ |
| Dùng TCP health check thay kiểm tra quorum | Listener TCP có thể sống khi queue thiếu đa số | End-to-end health + quorum metrics |
| Một LB duy nhất phục vụ mọi app | LB trở thành SPOF | HA LB / secondary endpoint |
| Chỉ ưu tiên node đầu danh sách trên mọi client | Node A bị dồn connection | `address-shuffle-mode=random` hoặc LB |
| Heartbeat bị tắt và LB idle timeout ngắn | Connection chết âm thầm hoặc bị đóng liên tục | Cấu hình heartbeat/keepalive/idle nhất quán |
| Bật Java client auto-recovery bên dưới Spring | Hai tầng cùng quản lý connection/consumer | Để Spring phục hồi |
| Có connection mới nên retry publish bất kỳ | Confirm trước outage có thể đã được broker nhận | Stable event ID, confirms, outbox |
| Producer bỏ publisher confirms vì có quorum queue | Không biết publish đã được xác nhận chưa | Luôn phân biệt durability và connection HA |
| Hardcode queue leader IP để tối ưu | Failover leader làm route sai | Ưu tiên failover; chỉ tối ưu affinity theo API thích hợp |
| Chỉ xem connection count | Không xác nhận queue/consumer hoạt động | End-to-end business probe |

## 19. Quy trình triển khai vào production

1. **Định nghĩa yêu cầu:** thời gian cho phép mất kết nối, độ trễ phục hồi, RPO/RTO cho message và chiến lược ACK/confirm.
2. **Xác minh cluster:** endpoint là node của cùng cluster, đúng vhost, quyền, TLS, queue type và quorum size.
3. **Chọn phương án:** multi-address trực tiếp, HA TCP LB hay kết hợp. Kiểm kê failure domain node/zone/LB/DNS.
4. **Chọn cơ chế chọn địa chỉ:** random hoặc none có chủ đích; không phụ thuộc default mơ hồ giữa các phiên bản.
5. **Chọn timeouts:** connection timeout, heartbeat, LB idle timeout, consumer recovery interval, publish confirm timeout và backoff có jitter.
6. **Bảo vệ endpoint:** AMQP TLS, đúng hostname verification/SAN; không expose Erlang distribution/Management API công khai chỉ để hỗ trợ LB.
7. **Chuẩn bị readiness/health check:** TCP check cho LB nếu cần, bổ sung metrics queue/quorum và end-to-end probe; không ép LB đưa mọi connection tới leader queue.
8. **Diễn tập:** dừng một node, mất LB, thay DNS, lỗi mạng từng chiều, quorum loss trên cluster test; theo dõi khả năng hồi phục.
9. **Đánh giá correctness:** publisher confirms, returns, duplicate, redelivery, business idempotency và outbox.
10. **Giám sát và rollback:** theo dõi node/connection distribution, queue availability, backlog, reconnection rate và SLO; có đường quay lại cấu hình cũ khi cần.

### 19.1. Câu hỏi thường gặp khi review kiến trúc

**Có cần client kết nối tới đúng leader của quorum queue không?** Không phải điều kiện bắt buộc của AMQP 0-9-1. RabbitMQ có khả năng nhận kết nối qua node trong cluster; tối ưu affinity chỉ đáng cân nhắc khi đo được intra-cluster hop thực sự gây vấn đề.

**Có nên để một load balancer phân phối theo từng message?** Không. Với AMQP, một TCP connection có thể chứa nhiều channel và chạy lâu; LB thường phân phối **connection mới**. Phân chia message thuộc exchange, queue và competing consumer semantics ở RabbitMQ.

**Có thể dùng cả `addresses` và LB không?** Có: liệt kê hai LB độc lập như hai endpoint. Nhưng các LB phải đưa tới **cùng cluster** và cần xem chi phí/tính phức tạp; không phải mặc định cần hai tầng.

**Thêm node mới có tự khiến các TCP connection cũ dồn đều lại không?** Không. Client/LB có thể đưa **connection mới** đến node mới; những connection cũ thông thường tiếp tục giữ backend hiện tại. Muốn phân bố lại phải tính tới lifecycle/drain có kiểm soát.

**LB healthy có nghĩa queue nhận được publish không?** Không. TCP healthy chỉ là liveness ở một tầng; queue có thể thiếu quorum, bị policy hạn chế, không có binding hoặc tài khoản không được phép.

## 20. Câu hỏi tự kiểm tra

1. Khi `CachingConnectionFactory` có `addresses=A,B,C`, một lần `convertAndSend` có tạo ba bản sao message không?
2. Vì sao cluster ba node chưa đủ để app có HA nếu chỉ cấu hình `host=A`?
3. Điều gì xảy ra khi đặt ba broker độc lập vào danh sách `addresses`?
4. `address-shuffle-mode=none` có thể tạo hotspot như thế nào?
5. `RANDOM` và `INORDER` tác động tới lần tạo connection hay từng lần gửi message?
6. Vì sao `CachingConnectionFactory` mặc định không mở ba TCP connection cùng lúc?
7. Lỗi ở lần `newConnection(...)` đầu tiên của Java client được xử lý giống automatic recovery của một connection đã tồn tại không?
8. Vì sao không bật automatic recovery của Java client thuần dưới Spring AMQP?
9. Tại sao L4 load balancer không thể chuyển TCP connection đã mở từ node A sang B mà giữ nguyên consumer?
10. Vì sao cần HA cho chính TCP load balancer?
11. Điểm khác nhau giữa heartbeat, connection timeout và LB idle timeout là gì?
12. Với TLS passthrough, client phải kiểm tra certificate khớp hostname nào?
13. Vì sao TCP health check không chứng minh quorum queue healthy?
14. Khi chỉ một replica của quorum queue ba replica còn sống, client có thể nối TCP nhưng publish vẫn lỗi/timeout vì sao?
15. Điều gì có thể xảy ra khi publisher mất connection sau khi broker nhận publish nhưng trước confirm?
16. Vì sao consumer có thể redeliver event sau failover dù đã commit DB?
17. Multi-A DNS có tự chuyển mọi connection cũ khi một IP bị loại khỏi DNS không?
18. Vì sao tập trung mọi consumer vào queue leader cố định có thể phản tác dụng sau failover?
19. Số connection by node có đủ chứng minh end-to-end service khỏe không?
20. Khi nào bạn chọn multi-address trực tiếp, khi nào chọn HA TCP LB?
21. Phép thử nào giúp chứng minh LB chỉ đưa **connection mới** tới backend khỏe?
22. Các thành phần nào phải phối hợp để đạt at-least-once + idempotency khi mất node?

## Tài liệu tham khảo

- [RabbitMQ — Clustering Guide: Connecting Clients to Clusters](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Networking: Proxies and Load Balancers](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Java Client API Guide: Lists of Endpoints and Automatic Recovery](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Heartbeats and TCP Keepalives](https://www.rabbitmq.com/docs/heartbeats)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [Spring AMQP — Connection and Resource Management / Connecting to a Cluster](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring Boot — RabbitMQ AMQP Configuration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — Common Application Properties (address-shuffle-mode)](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
