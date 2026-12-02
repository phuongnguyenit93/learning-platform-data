# Kết nối tới replica của stream và khám phá topology

## Mục tiêu

Sau bài này, bạn có thể:

1. Phân biệt **leader**, **follower/replica**, **node đầu mối** và **topology** của một RabbitMQ Stream.
2. Giải thích cách RabbitMQ Stream Protocol dùng lệnh `metadata` để tìm node phù hợp cho publisher và consumer.
3. Cấu hình Java Stream Client kết nối nhiều node, ưu tiên đọc từ replica và tự phục hồi khi leader hoặc replica thay đổi.
4. Xử lý lỗi `advertised_host`/`advertised_port` trong Docker, Kubernetes, mạng riêng, TLS và load balancer.
5. Kiểm tra trạng thái replication thực tế và nhận biết trường hợp mất quorum, replica không sẵn sàng hoặc dữ liệu không còn trong retention.

Chương **Streams** thuộc module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, kết hợp kiến thức exchange–queue–binding–routing, producer confirm, consumer acknowledgement, retry và vận hành cụm. Bài này tập trung vào **đường đi của kết nối Stream Protocol trong cluster**; cách kết nối trực tiếp với node chứa dữ liệu ảnh hưởng lớn đến throughput và khả năng phục hồi.

## 1. Một stream có leader và các replica

RabbitMQ Stream là một nhật ký ghi nối tiếp (append-only log) được lưu bền vững. Với stream có replication, broker duy trì một **leader** và các **follower** (replica) ở những node được chọn. Thuật ngữ `replica` đôi khi bao gồm cả leader như một “thành viên” của stream; trong bài này, khi nói **đọc từ replica** nghĩa là ưu tiên một **follower**, còn **thành viên stream** có thể là leader hoặc follower.

Ví dụ minh họa cluster ba node:

| Node | Thành viên của stream `orders.events`? | Vai trò hiện tại |
| --- | --- | --- |
| `rmq-a.internal` | Có | Follower |
| `rmq-b.internal` | Có | Leader |
| `rmq-c.internal` | Có | Follower |

~~~mermaid
flowchart LR
    P["Order Service<br/>Producer"] -->|ghi vào leader| B["rmq-b<br/>LEADER"]
    B -->|replicate| A["rmq-a<br/>FOLLOWER"]
    B -->|replicate| C["rmq-c<br/>FOLLOWER"]
    A -->|đọc| R1["Analytics Consumer"]
    C -->|đọc| R2["Audit Consumer"]
    subgraph cluster["RabbitMQ cluster: orders.events"]
        A
        B
        C
    end
~~~

Quy tắc:

- **Ghi:** chỉ leader thực hiện ghi chính thức vào stream. Producer đi vào node khác vẫn có thể được chuyển tiếp nội bộ đến leader, nhưng sẽ tốn thêm một chặng mạng.
- **Đọc bằng Stream Protocol:** node phục vụ trực tiếp consumer phải chứa **một thành viên** của stream đó. Đọc từ follower thường giúp giảm tải cho leader. Nếu không có follower sẵn sàng, client có thể đọc từ leader.
- **Replica không đồng nghĩa consumer group:** hai consumer đọc từ hai follower vẫn có offset độc lập và có thể đọc lại cùng sự kiện. Việc giữ/xóa dữ liệu tuân theo **retention**, không phụ thuộc consumer đã đọc xong hay chưa.
- **Replication factor** quyết định số thành viên của stream; không phải “số consumer”, “số partition” hay “số bản sao thêm ngoài leader”. Ví dụ stream có ba thành viên thường gồm một leader và hai follower.

Trong cluster năm node, một stream có ba thành viên chỉ nằm trên **ba node đã được chọn**, không nhất thiết trên cả năm. Vì thế một địa chỉ node bất kỳ trong cluster có thể dùng làm **điểm vào để khám phá topology**, nhưng không mặc nhiên là điểm hợp lệ để stream consumer nhận dữ liệu.

### Vì sao nên đọc từ follower?

RabbitMQ Stream Protocol có thể chuyển dữ liệu dưới dạng chunk trực tiếp từ file trên node chứa thành viên stream đến socket của consumer (tối ưu `sendfile`). Nếu consumer kết nối tới node không có bản sao của stream, node đó không có dữ liệu cục bộ để phục vụ theo cơ chế này. Nếu mọi consumer đổ vào leader, tải đọc còn cạnh tranh với việc ghi và replication.

Ví dụ hệ thống bán hàng: `orders.events` nhận sự kiện liên tục; dịch vụ dashboard có thể đọc trên `rmq-a`, dịch vụ audit đọc trên `rmq-c`, còn `rmq-b` chuyên xử lý ghi. Cấu hình này giảm traffic chuyển tiếp và tránh đặt toàn bộ I/O lên leader. Đây là **ưu tiên tối ưu**, không phải cam kết consumer luôn ở follower trong mọi thời điểm.

## 2. Khám phá topology bằng lệnh `metadata`

Stream Protocol cung cấp lệnh `metadata` để truy vấn vị trí leader và các replica của **một hoặc nhiều stream**. Cơ chế thường gặp ở thư viện client:

1. Ứng dụng có một hoặc nhiều **seed endpoints** (node đầu mối), ví dụ `rmq-a.internal:5552`, `rmq-b.internal:5552` và `rmq-c.internal:5552`.
2. Client thiết lập kết nối đến một seed node và xác thực vào vhost.
3. Client gửi yêu cầu `metadata` cho `orders.events`.
4. Broker trả về địa chỉ host/port của leader và các replica của stream này.
5. Thư viện chọn endpoint thích hợp: **leader cho publisher**; ưu tiên **follower cho consumer**, hoặc leader khi cần.
6. Khi topology thay đổi, thư viện xử lý sự kiện mất kết nối/di chuyển thành viên, tra cứu lại metadata và tạo hoặc tái sử dụng kết nối phù hợp.

~~~mermaid
sequenceDiagram
    participant C as Stream Java Client
    participant S as Seed node rmq-a
    participant L as rmq-b (leader)
    participant F as rmq-c (follower)
    C->>S: Kết nối Stream Protocol :5552
    C->>S: metadata("orders.events")
    S-->>C: leader=rmq-b; replicas=rmq-a,rmq-c
    C->>L: Mở kết nối publisher
    C->>F: Mở kết nối consumer
    L-->>F: Replication của stream
    F-->>C: Deliver chunks (read)
~~~

Ví dụ dữ liệu metadata **đã giản lược để dễ hình dung**:

~~~text
stream: orders.events
leader:   rmq-b.internal:5552
replicas: [rmq-a.internal:5552, rmq-c.internal:5552]
~~~

Đây **không phải** JSON hoặc wire format chính thức của `metadata`. Ứng dụng thông thường dùng `Environment` của Java Stream Client; chính thư viện thực hiện truy vấn và chọn node. Không cần tự định nghĩa giao thức hay tự hard-code bảng leader/follower vào business code.

| Khái niệm | Ý nghĩa |
| --- | --- |
| Seed endpoint | Địa chỉ ban đầu để mở kết nối khám phá; không nhất thiết chứa stream hoặc là leader. |
| Metadata endpoint | Host và port node trả về từ topology của một stream tại thời điểm truy vấn. |
| Leader | Thành viên nhận ghi; có thể thay đổi sau bầu chọn. |
| Follower | Thành viên khác chứa dữ liệu replica và có thể phục vụ consumer. |
| Locator connection | Kết nối mà Java Stream Client sử dụng cho các thao tác hạ tầng như lấy metadata. |
| Data connection | Kết nối dành cho publisher hoặc consumer đến node được chọn. |

**Ranh giới quan trọng:** metadata là **ảnh chụp topology tại thời điểm truy vấn**, không phải danh sách vĩnh viễn. Không cache kết quả này vô hạn hoặc giả định leader luôn nằm trên một node.

### Phân biệt với AMQP 0-9-1

Với AMQP 0-9-1, ứng dụng làm việc qua queue/exchange và broker có cơ chế định tuyến riêng; không dùng Stream Protocol `metadata` theo cách trên. Bài này nói về **đường kết nối của client dùng RabbitMQ Stream Protocol**, mặc dù hai giao thức có thể cùng truy cập một RabbitMQ Stream. Không lấy nguyên logic mở một TCP connection AMQP cho tất cả queue để suy ra cách đọc stream native trong cluster.

## 3. Java Stream Client: kết nối nhiều node và chọn replica

### Điều kiện trước khi chạy

- Cụm RabbitMQ có ít nhất ba node, plugin `rabbitmq_stream` đã bật và listener Stream Protocol đang sẵn sàng (cổng TCP mặc định `5552`).
- Đã khai báo stream `orders.events.lab` và kiểm tra nó có thành viên trên ba node. Có thể tạo stream test từ Management UI với loại `stream` và cấu hình replication thích hợp, hoặc dùng AMQP 0-9-1 với `x-queue-type=stream` và `x-initial-cluster-size=3` **lúc khai báo** (không áp dụng ngược cho stream đã tạo).
- DNS `rmq-a.internal`, `rmq-b.internal`, `rmq-c.internal` phân giải được **từ máy chạy ứng dụng**, cổng metadata trả về truy cập được.
- Java 17+ và dependency `com.rabbitmq:stream-client` phiên bản tương thích với broker. Ví dụ API dưới đây theo Java Stream Client 1.x; không cần `amqp-client` cho kết nối native.
- Tài khoản ứng dụng có quyền truy cập vhost và quyền đọc/ghi stream tương ứng. Dùng biến môi trường để cung cấp mật khẩu, không ghi password thật vào code.

### Ví dụ Java: producer và consumer dùng chung một `Environment`

Tạo lớp `StreamTopologyDemo.java`. Chương trình dùng **ba seed URI** và một sự kiện có ID duy nhất để đảm bảo consumer xác nhận đúng message của lần chạy này. Stream phải được tạo sẵn.

~~~java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import com.rabbitmq.stream.Producer;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class StreamTopologyDemo {
    public static void main(String[] args) throws Exception {
        String stream = args.length > 0 ? args[0] : "orders.events.lab";

        String username = System.getenv("RMQ_USER");
        String password = System.getenv("RMQ_PASSWORD");
        if (username == null || password == null) {
            throw new IllegalArgumentException(
                "Thiếu biến môi trường RMQ_USER / RMQ_PASSWORD");
        }

        // Seed nodes: đây là điểm truy cập metadata, KHÔNG phải
        // danh sách leader/follower được hard-code.
        List<String> seeds = List.of(
            "rabbitmq-stream://rmq-a.internal:5552/%2f",
            "rabbitmq-stream://rmq-b.internal:5552/%2f",
            "rabbitmq-stream://rmq-c.internal:5552/%2f"
        );

        try (Environment environment = Environment.builder()
                .uris(seeds)
                .username(username)
                .password(password)
                .build()) {

            String eventId = "OrderCreated:" + UUID.randomUUID();
            CountDownLatch received = new CountDownLatch(1);
            CountDownLatch published = new CountDownLatch(1);
            AtomicBoolean publishConfirmed = new AtomicBoolean(false);

            // Mặc định client sẽ tìm topology rồi ưu tiên follower để đọc.
            Consumer consumer = environment.consumerBuilder()
                .stream(stream)
                .offset(OffsetSpecification.first())
                .messageHandler((context, message) -> {
                    String body = new String(
                        message.getBodyAsBinary(), StandardCharsets.UTF_8);
                    if (eventId.equals(body)) {
                        System.out.printf(
                            "Received event=%s offset=%d%n",
                            body, context.offset());
                        received.countDown();
                    }
                })
                .build();

            // Mặc định client sẽ tìm và dùng leader để publish.
            Producer producer = environment.producerBuilder()
                .stream(stream)
                .build();

            try {
                producer.send(
                    producer.messageBuilder()
                        .addData(eventId.getBytes(StandardCharsets.UTF_8))
                        .build(),
                    confirmation -> {
                        publishConfirmed.set(confirmation.isConfirmed());
                        published.countDown();
                    }
                );

                if (!published.await(20, TimeUnit.SECONDS)
                        || !publishConfirmed.get()) {
                    throw new IllegalStateException(
                        "Broker chưa confirm message được publish");
                }
                if (!received.await(20, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Consumer chưa đọc được event của lần chạy này");
                }
            } finally {
                producer.close();
                consumer.close();
            }
        }
    }
}
~~~

**Giải thích:**

- `.uris(seeds)` cho thư viện nhiều lựa chọn kết nối đầu mối. Nó **không** buộc producer gửi đến seed URI đầu tiên, cũng không khiến consumer chỉ đọc ở node đó.
- Khi tạo `Producer`/`Consumer`, thư viện lấy thông tin topology và mở kết nối phù hợp. `forceLeaderForProducers` mặc định bật; consumer ưu tiên follower nhưng có thể fallback về leader.
- `OffsetSpecification.first()` phục vụ bài lab bằng cách đọc từ dữ liệu đầu tiên **còn giữ**; code lọc theo `eventId` để không nhầm với message cũ. Trong hệ thống có stream lớn, dùng offset tracking hoặc `next()` theo đúng nhu cầu thay cho replay toàn bộ mỗi lần khởi động.
- `publishConfirmed` là publisher confirm, liên quan tới việc broker nhận/persist dữ liệu; nó **khác** tín hiệu `received` báo callback consumer đã đọc một sự kiện. Hai thao tác không phải một giao dịch end-to-end.
- Chương trình cố tình **không ghi tên node** trong dòng `Received`: callback xử lý message không phải API để suy đoán node TCP đang được sử dụng. Muốn xác nhận consumer đang đọc từ follower nào, đối chiếu connection trong Management UI/metrics/log và lệnh kiểm tra topology trên broker.
- Thư viện xử lý connection recovery và topology update, nhưng ứng dụng vẫn phải quản lý idempotency, offset/checkpoint, timeout và ngừng chạy an toàn cho tác vụ thực tế.

### Khi nào dùng `forceReplicaForConsumers(true)`?

Java Stream Client bình thường **ưu tiên follower** nhưng cho phép đọc leader nếu follower không sẵn sàng. Nếu ứng dụng có rất nhiều consumer và muốn giảm tải đọc lên leader trong một cluster có follower khỏe mạnh, có thể cấu hình:

~~~java
Environment environment = Environment.builder()
    .uris(seeds)
    .username(username)
    .password(password)
    .forceReplicaForConsumers(true)
    .build();
~~~

Cờ này khiến client **thử tìm follower trước khi fallback**, có thể làm chậm tạo/khôi phục consumer. Tùy phiên bản thư viện, client thử tìm replica một số lần rồi vẫn có thể dùng leader; đây **không phải cam kết vĩnh viễn cấm dùng leader**. Không bật cờ trong cluster **một node** vì stream chỉ có leader. Chỉ bật khi tải đọc và mục tiêu phân tán I/O thực sự cần thiết.

### Không áp dụng nhầm cho mọi stream cùng một node

Ví dụ `orders.events` có leader trên `rmq-b`, nhưng `payments.events` có leader trên `rmq-a`. Cùng một Java `Environment` có thể tạo nhiều producer/consumer; **mỗi stream cần metadata riêng**. Việc seed URI đầu tiên trỏ `rmq-a` không có nghĩa mọi stream đều ghi vào `rmq-a`.

## 4. Địa chỉ mà broker trả về: `advertised_host` và `advertised_port`

Trong một cluster triển khai Docker/Kubernetes, máy ứng dụng có thể kết nối seed node nhưng **không thể kết nối node đích** được metadata trả về. Đây là lỗi hay gặp nhất khi code chạy tốt trên máy local và lỗi ở môi trường thật.

### Ví dụ lỗi

- Từ bên ngoài container, ứng dụng kết nối được `stream-entry.example.net:5552`.
- Broker trả về follower `rabbit@rabbitmq-2` dưới dạng host `rabbitmq-2` và cổng `5552`.
- Máy ứng dụng không biết DNS `rabbitmq-2` vì đó là tên container chỉ dùng trong mạng Docker.
- Metadata đã được trả về, nhưng kết nối đọc trực tiếp đến follower lại lỗi `UnknownHostException`/`ConnectException`.

Broker mặc định quảng bá hostname liên quan đến node name. **Tên node hợp lệ trong cluster chưa chắc là tên truy cập được từ client.** Để sửa khi client kết nối trực tiếp từng broker node, cấu hình trên từng node `rabbitmq.conf`:

~~~ini
# Cấu hình trên node rmq-a, giá trị ví dụ
stream.listeners.tcp.1 = 5552
stream.advertised_host = rmq-a.example.net
stream.advertised_port = 5552
~~~

Node `rmq-b` phải có host **riêng**, chẳng hạn `rmq-b.example.net`; node `rmq-c` là `rmq-c.example.net`. Đảm bảo DNS, firewall, network policy và mapping port thực sự cho phép ứng dụng kết nối đến các giá trị mà metadata trả về. Broker không tự kiểm tra hostname quảng bá có truy cập được từ máy ứng dụng.

Nếu dùng TLS, Stream Plugin hỗ trợ cấu hình endpoint TLS được quảng bá (`stream.advertised_tls_host`, `stream.advertised_tls_port`) bên cạnh listener TLS (cổng thông dụng `5551`). Certificate phải hợp lệ cho tên host mà client dùng sau khi discovery:

~~~ini
# Minh họa khi tổ chức triển khai TLS riêng cho Stream Protocol
stream.listeners.ssl.1 = 5551
stream.advertised_tls_host = rmq-a.example.net
stream.advertised_tls_port = 5551
~~~

Client Java dùng URI có scheme `rabbitmq-stream+tls` và cấu hình trust material phù hợp. Không vô hiệu hóa xác thực hostname trong production để che lỗi metadata/DNS.

### Điểm đặc biệt khi thử với `localhost`

Java Stream Client có ngoại lệ tiện lợi cho môi trường phát triển: khi bootstrap host là `localhost`, username `guest` và không cấu hình custom address resolver, client có thể **tiếp tục sử dụng localhost** khi mở các kết nối tiếp theo. Vì vậy bài lab trên một broker local có thể chạy dù hostname được quảng bá chưa đúng. Muốn kiểm tra thật sự cơ chế metadata, dùng địa chỉ, tài khoản và mạng tương đương production; hoặc chủ động đặt `.addressResolver(address -> address)` để giữ nguyên kết quả discovery.

## 5. Khi có load balancer ở phía trước cluster

Giả sử ba node chỉ truy cập được thông qua một TCP load balancer `stream-gateway.internal:5552`.

**Vấn đề:** client kết nối vào load balancer để truy vấn metadata, sau đó muốn mở kết nối đến node follower đã khám phá; nếu client dùng trực tiếp hostname node đó, kết nối có thể bị firewall chặn. Cấu hình `stream.advertised_host` của **mọi node** cùng trỏ về load balancer là cách xử lý dễ nghĩ tới nhưng **không phù hợp**: client sẽ không nhận diện được node thực tế, và không thể bảo đảm consumer luôn tới node có thành viên stream.

Java Stream Client cung cấp `AddressResolver` để kiểm soát địa chỉ TCP thực sự được kết nối. Với load balancer, có thể đưa **mọi lần mở kết nối** qua load balancer, đồng thời để thư viện so khớp danh tính broker sau kết nối với topology và thử lại nếu được node không phù hợp:

~~~java
import com.rabbitmq.stream.Address;
import com.rabbitmq.stream.Environment;

Address gateway = new Address("stream-gateway.internal", 5552);

Environment environment = Environment.builder()
    .host(gateway.host())
    .port(gateway.port())
    .username(username)
    .password(password)
    .addressResolver(discoveredNode -> gateway)
    .locatorConnectionCount(3)
    .build();

// Từ environment trên, tạo Producer/Consumer như ví dụ trước.
// Đóng environment khi ứng dụng dừng.
~~~

Ở đây `discoveredNode` vẫn có ý nghĩa cho **việc kiểm tra node đích đúng topology**, còn `gateway` là địa chỉ **TCP kết nối thực tế**. Thư viện có thể đóng kết nối sai node và mở lại qua load balancer cho tới khi kết nối được node thích hợp.

Các điều kiện vận hành:

1. Load balancer phải phân phối kết nối TCP **đến các backend broker khác nhau** (ví dụ round-robin), không pin mọi connection mới vào một node cố định. Nếu cứ nhận node sai, client sẽ retry không đạt mục tiêu.
2. Mỗi broker phải duy trì danh tính node khác nhau trong metadata để client có thể phân biệt backend thực tế. **Không cấu hình mọi node cùng quảng bá hostname của load balancer**.
3. `.locatorConnectionCount(3)` duy trì nhiều locator connection cho cluster; chỉ một gateway URI thường dẫn tới mặc định ít locator hơn.
4. Listener, firewall, health check và timeouts của load balancer phải hỗ trợ các kết nối Stream Protocol **dài hạn**. Kiểm tra idle timeout và TCP keepalive/heartbeat phù hợp.
5. Đánh giá phiên bản thư viện và cấu hình `forceLeaderForProducers`: mặc định cố gắng tìm đúng leader để tối ưu locality. Nếu ứng dụng publish rất ít và việc kết nối phải retry quá nhiều, có thể cân nhắc `forceLeaderForProducers(false)`, chấp nhận thêm bước chuyển tiếp bên trong cluster.

Mẫu load balancer này là **phương án cho hạ tầng bắt buộc qua gateway**. Nếu các node có hostname/port riêng truy cập được từ ứng dụng, cấu hình DNS và `advertised_host` hợp lệ để client kết nối trực tiếp sẽ đơn giản và tối ưu hơn.

## 6. Khi leader thay đổi hoặc replica bị lỗi

Topology động vì broker có thể bảo trì, mạng gián đoạn, hoặc leader bị lỗi. Stream dùng cơ chế quorum: cần đủ thành viên còn hoạt động theo quorum để tiếp tục vận hành an toàn. Khi leader mất và vẫn còn quorum, một replica đủ điều kiện có thể được bầu thành leader mới; một follower trở lại sẽ bắt kịp dữ liệu. Nếu **mất quorum**, stream có thể không phục vụ bình thường đến khi đủ thành viên quay lại.

~~~mermaid
flowchart TD
    A["Consumer đang đọc từ follower rmq-c"] --> B{"rmq-c mất kết nối?"}
    B -->|Không| C["Tiếp tục xử lý và checkpoint"]
    B -->|Có| D["Client tái kết nối và khám phá topology"]
    D --> E{"Có member stream khả dụng?"}
    E -->|Có| F["Kết nối follower/leader phù hợp"]
    F --> G["Resume theo offset/checkpoint"]
    E -->|Không hoặc mất quorum| H["Backoff, theo dõi lỗi và chờ cluster phục hồi"]
~~~

Hành vi thực tiễn cần hiểu:

- Thư viện Stream Java xử lý phục hồi kết nối, cập nhật topology và subscribe lại consumer. `EnvironmentBuilder` có các chính sách backoff như `recoveryBackOffDelayPolicy` và `topologyUpdateBackOffDelayPolicy`.
- Việc chuyển sang replica khác có thể làm consumer nhận **lại** một số message trước checkpoint. Offset tracking và xử lý idempotent quyết định kết quả nghiệp vụ; topology recovery **không đồng nghĩa exactly-once**.
- Producer cần theo dõi publisher confirmations. Nếu leader đổi khi đang publish, có thể có message chưa được confirm hoặc confirm bị mất trên đường về. Ứng dụng phải có chính sách retry và chống trùng (ví dụ producer deduplication hoặc khóa nghiệp vụ).
- Khả năng đọc lại dữ liệu còn bị giới hạn bởi retention. Sau một khoảng offline dài, consumer không thể yêu cầu broker khôi phục segment đã xóa chỉ bằng đổi replica.
- Không giữ kết quả `metadata` cố định bên ngoài thư viện. Khi cần log/quản trị, tra cứu lại topology sau mỗi sự kiện lớn và so sánh với trạng thái thực tế của cluster.

### Quorum và replication factor

| Thành viên stream | Một cấu hình ví dụ | Tính sẵn sàng cần lưu ý |
| --- | --- | --- |
| 1 | 1 leader, không follower | Không có nơi khác để đọc nếu node duy nhất lỗi. |
| 3 | 1 leader + 2 follower | Có thể tiếp tục khi một node hỏng nếu hai thành viên còn lại đủ quorum. |
| 5 | 1 leader + 4 follower | Chịu lỗi nhiều thành viên hơn nhưng tăng chi phí lưu trữ, I/O và replication. |

Không tự thêm/xóa replica như một phần xử lý reconnect của ứng dụng. Thay đổi membership là **thao tác vận hành cluster** và phải giữ quorum. Việc thêm node vào cluster **không tự động** đưa node đó vào mọi tập replica của stream hiện có.

## 7. Kiểm tra topology và chẩn đoán kết nối

### 7.1. Quan sát từ broker

Trên máy hoặc container có RabbitMQ CLI, dùng các lệnh sau với đúng vhost và tên stream:

~~~bash
# Xem trạng thái cluster, node nào đang online
rabbitmq-diagnostics cluster_status

# Xác nhận listener Stream Protocol đã mở
rabbitmq-diagnostics listeners

# Xem leader, replica và trạng thái replication của một stream
rabbitmq-streams stream_status -p / orders.events.lab
~~~

Tên node và nội dung bảng phụ thuộc phiên bản RabbitMQ; tập trung đối chiếu **leader hiện tại**, các **thành viên/follower**, trạng thái đồng bộ và node không khả dụng. Từ phía ứng dụng, kiểm tra kết nối TCP tới **tất cả hostname:port** mà broker quảng bá, không chỉ seed endpoint. Với TLS, thêm kiểm tra chuỗi chứng chỉ và tên host khớp SAN.

CLI `rabbitmq-streams` còn có `add_replica` và `delete_replica` dành cho người vận hành; **không thực hiện thử trên stream production** chỉ để khắc phục lỗi kết nối. Bài lab chỉ cần xem `stream_status`.

### 7.2. Bảng xử lý sự cố

| Triệu chứng | Nguyên nhân thường gặp | Cách khoanh vùng |
| --- | --- | --- |
| Kết nối seed thành công, tạo consumer thất bại | Node được metadata chọn không truy cập được; follower vắng mặt hoặc DNS sai | Kiểm tra `stream_status` và hostname/port quảng bá của từng node |
| `UnknownHostException` sau khi tạo `Environment` | Hostname container/internal trả về trong `metadata` | Cấu hình `stream.advertised_host` khác nhau trên từng node; kiểm tra DNS từ ứng dụng |
| `Connection refused` tới cổng `5552` | Plugin/listener chưa bật, port mapping/firewall sai | Kiểm tra `rabbitmq_stream`, `rabbitmq-diagnostics listeners` và đường TCP |
| Publisher chạy nhưng throughput thấp | Kết nối đi qua node không phải leader; tốn hop chuyển tiếp | Đối chiếu leader, topology, load balancer và `forceLeaderForProducers` |
| Consumer chỉ chạy ở một node / leader quá tải | Chưa phân tán consumer, replica chưa có hoặc client fallback về leader | Kiểm tra số thành viên và vị trí connection, cân nhắc `forceReplicaForConsumers` |
| Lỗi khi dùng load balancer | Client bỏ qua gateway để kết nối trực tiếp, hoặc LB pin vào sai backend | Dùng `AddressResolver`, nhiều locator connection; đảm bảo LB phân phối backend |
| TLS handshake hoặc hostname verification lỗi | Certificate không khớp host trả về sau discovery | Sửa SAN, CA/trust store và `advertised_tls_host`/`advertised_tls_port` |
| Sau failover consumer xử lý lại message | Checkpoint chưa được lưu hoặc subscriber bắt đầu ở offset cũ | Kiểm tra offset tracking, database idempotency và logic resume |
| Stream không phục vụ sau khi mất nhiều node | Không đủ quorum hoặc follower chưa đồng bộ | Khôi phục node theo quy trình vận hành, quan sát `stream_status` |
| Replay từ `first` nhưng không thấy dữ liệu cũ | Retention đã xóa segment | Kiểm tra `x-max-age`, `x-max-length-bytes` và độ trễ consumer |

### 7.3. Những điều không nên suy đoán

**Không suy ra replica được chọn từ thứ tự seed URI.** Thư viện dùng metadata riêng cho từng stream.

**Không suy ra lỗi replica chỉ vì consumer tạm thời chuyển sang leader.** Đó có thể là fallback hợp lệ khi follower không sẵn sàng.

**Không suy ra replication factor bằng số node trong RabbitMQ cluster.** Stream chỉ có bản sao trên những node thuộc membership của chính nó.

**Không suy ra producer confirm là consumer đã xử lý sự kiện.** Confirm, offset tracking và trạng thái replica giải quyết các khâu khác nhau của pipeline.

## 8. Bài lab kiểm chứng trên cluster

Giả sử có ba node `rmq-a`, `rmq-b`, `rmq-c` được cấu hình DNS, plugin và Stream Protocol listener. Tiến hành trong môi trường test:

1. Tạo stream mới `orders.events.lab` với ba thành viên. Dùng `rabbitmq-streams stream_status -p / orders.events.lab` ghi lại node leader và follower trước khi chạy app.
2. Cấu hình `RMQ_USER`, `RMQ_PASSWORD`; sửa ba seed URI trong `StreamTopologyDemo` thành host thực tế, chạy app. Xác nhận producer nhận confirm và consumer đọc được `eventId` tương ứng.
3. Mở kết nối/metrics trong Management UI để xác định publisher và consumer đang gắn vào broker node nào. Đối chiếu với leader/follower ở bước 1; đừng chỉ dựa vào dòng `Received`.
4. Dừng riêng một follower **trong môi trường test**, quan sát app phục hồi hoặc chuyển reader sang thành viên khác. Khởi động lại và xác nhận replica bắt kịp theo `stream_status`.
5. Đổi thứ tự seed URI, chạy lại app và kiểm tra publisher vẫn ưu tiên leader của stream, consumer vẫn ưu tiên follower theo topology. Không kỳ vọng thứ tự seed quyết định node nhận dữ liệu.
6. Mô phỏng DNS metadata sai trong một cluster test container, ví dụ advertised host chỉ phân giải được bên trong container. Xác nhận lỗi và sửa `stream.advertised_host` theo địa chỉ phía client truy cập được.
7. Nếu có TCP load balancer, chạy biến thể `AddressResolver` và quan sát các lượt kết nối thử lại. Kiểm tra rằng mỗi backend có hostname định danh riêng và gateway không pin toàn bộ kết nối về cùng một node.

**Tiêu chí hoàn thành:** mô tả chính xác đường đi `seed → metadata → leader/follower → data connection`; giải thích được tại sao consumer cần node có thành viên stream, tại sao publisher nên kết nối leader và cách xử lý hai nguyên nhân phổ biến của lỗi topology discovery là DNS quảng bá sai và load balancer.

## Tài liệu tham khảo

- [RabbitMQ — Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): cấu trúc leader/replica, metadata, locality, Docker và load balancer.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): cấu hình listener, advertised host/port và TLS.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): replication factor, leader election, quorum và `rabbitmq-streams stream_status`.
- [RabbitMQ Stream Java Client — Reference Guide](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): `Environment`, `uris`, `AddressResolver`, producer/consumer, topology recovery.
- [RabbitMQ Stream Java Client — EnvironmentBuilder API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/EnvironmentBuilder.html): lựa chọn `forceReplicaForConsumers`, `forceLeaderForProducers` và `locatorConnectionCount`.

> **Ghi nhớ:** Với RabbitMQ Stream Protocol, kết nối thành công đến **một** broker chỉ là bước đầu. Client còn phải **khám phá topology** và đi tới **node có thành viên của stream**: leader cho đường ghi hiệu quả, follower hoặc leader cho đường đọc. Metadata phải chứa địa chỉ mà ứng dụng có thể truy cập, và phải được cập nhật khi vai trò cluster thay đổi.
