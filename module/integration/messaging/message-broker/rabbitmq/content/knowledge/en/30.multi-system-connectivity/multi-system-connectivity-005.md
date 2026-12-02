# Shovel và quá trình chuyển thông điệp giữa các đầu nối

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích RabbitMQ **Shovel** là worker chuyển message **một chiều** bằng cách consume từ đầu nguồn và publish lại tới đầu đích, không phải replication trong cluster.
2. Phân biệt **dynamic Shovel**, **static Shovel**, queue-to-queue, queue-to-exchange, Shovel và Federation.
3. Cấu hình đúng `src-uri`, `dest-uri`, vhost, protocol, `src-queue`/`src-exchange`, `dest-queue`/`dest-exchange`, routing key và predeclared topology.
4. So sánh `ack-mode=on-confirm`, `on-publish` và `no-ack`; giải thích cửa sổ duplicate dù đã dùng publisher confirms.
5. Tạo một dynamic Shovel chuyển sự kiện giữa hai RabbitMQ brokers bằng `rabbitmqctl`/Management API và Java Client/Spring AMQP.
6. Thiết kế account, TLS và monitoring trên cả nguồn lẫn đích; xử lý reconnect, one-shot migration, at-least-once và đích không route được.
7. Viết ma trận integration test để chứng minh message đã tới queue đích, chịu được lỗi mạng và vẫn idempotent khi redelivery.

Đây là bài thuộc chương **Kết nối nhiều hệ thống** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module tập trung xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ qua exchange, queue, binding, routing, Java/Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cluster. Shovel là giải pháp đặc biệt hữu ích khi **hai hệ thống không chia sẻ một RabbitMQ cluster** hoặc cần chuyển message giữa các vhosts và các endpoint AMQP khác nhau.

> **Phạm vi:** Tham chiếu RabbitMQ 4.x đến tháng 11/2026, trong đó dynamic Shovel là kiểu được khuyến nghị. RabbitMQ **4.2+** còn hỗ trợ nguồn kiểu `local` khi dữ liệu nằm ngay trong cluster chứa Shovel. Ví dụ chính dùng **AMQP 0-9-1** giữa hai brokers để học viên áp dụng được với RabbitMQ Java Client và Spring AMQP.

## 1. Shovel chuyển message như thế nào?

Một Shovel worker thực hiện chu trình:

1. Kết nối tới source và destination bằng endpoint/protocol được khai báo.
2. Consume message từ **source queue**. Nếu nguồn được cấu hình dưới dạng exchange, Shovel có thể tự tạo **exclusive queue** và binding để subscribe.
3. Re-publish message đến destination queue hoặc exchange.
4. Theo cấu hình `ack-mode`, ACK message ở source ngay khi nhận, sau khi publish hoặc sau khi **destination confirm**.
5. Khi kết nối gián đoạn, chờ `reconnect-delay` rồi thử kết nối lại; với chế độ xác nhận thích hợp, message chưa ACK có thể được giao lại.

~~~mermaid
flowchart LR
    P["Producer A"] --> X{"source.orders.x"}
    X -->|"order.created"| Q[("source.orders.transfer.q")]
    Q -->|"consume"| SH["Shovel worker<br/>một chiều A → B"]
    SH -->|"republish"| DX{"destination.orders.x"}
    DX -->|"order.created"| DQ[("destination.orders.q")]
    DQ --> C["Consumer B"]
    DX -. "publisher confirm" .-> SH
    SH -. "ACK nguồn sau confirm" .-> Q
~~~

Shovel **không** mặc định chuyển đổi cấu trúc JSON, xác thực quy tắc kinh doanh, gọi REST hay ghi database. Nếu cần lọc thông tin nhạy cảm, ký số hoặc biến đổi schema, phải có một **integration service** được kiểm thử riêng thay vì kỳ vọng Shovel tự làm.

### Move khác với copy/fan-out

Với source queue và `on-confirm`, Shovel sẽ **ACK ở queue nguồn** sau khi destination confirm: message được xem là đã xử lý khỏi queue nguồn. Nếu Shovel và một consumer ứng dụng **cùng lấy từ một queue**, chúng trở thành **competing consumers**; không phải mỗi message tự đến cả hai.

Khi ứng dụng ở broker A cũng cần xử lý event, tạo **hai queues** có binding phù hợp:

~~~mermaid
flowchart TD
    X{"source.orders.x"} -->|"order.created"| QA[("orders.local-processing.q")]
    X -->|"order.created"| QB[("orders.bridge-transfer.q")]
    QA --> LA["Ứng dụng A"]
    QB --> SH["Shovel sang broker B"]
    SH --> DB[("orders.inbound.q")]
    DB --> LB["Ứng dụng B"]
~~~

**Quy tắc:** muốn bảo đảm Shovel nhận **mọi event**, hãy dùng một **dedicated durable source queue** được bind vào exchange nguồn, không share cùng queue với app consumer khác.

## 2. Khi nào chọn Shovel, Federation, cluster hoặc code integration?

| Nhu cầu | Công cụ thường phù hợp | Lý do |
| --- | --- | --- |
| Chuyển backlog từ cluster A sang cluster B | **Shovel** | Consume và republish có kiểm soát, hỗ trợ one-shot |
| Gửi các event liên tục giữa hai vhosts | **Shovel** | Source/destination URI riêng |
| Kết nối brokers ở các vùng mạng khác nhau | **Shovel** hoặc Federation | Không yêu cầu tạo một cluster WAN |
| Queue federation chỉ kéo message khi upstream không có local consumers | **Queue Federation** | Semantics kéo có điều kiện, khác Shovel chuyển vô điều kiện |
| Chuyển event đến nhiều consumer độc lập tại mỗi site | Exchange Federation hoặc dedicated source queues + Shovels | Chọn theo routing/fan-out và mô hình sở hữu |
| Nhân bản queue có majority trong cùng một cluster | **Quorum queue/stream replication** | Replicate dữ liệu, không consume/re-publish |
| Đọc lại lịch sử theo offset cho nhiều độc giả | **Stream** | Shovel của queue thường không tạo log replay |
| Biến đổi payload, gọi DB/HTTP, nghiệp vụ phức tạp | **Integration service** | Cần code/transactions/validation |
| Đồng bộ hai chiều giữa A và B | Thiết kế nghiệp vụ riêng, có dedup/loop prevention | Hai Shovels ngược chiều có thể tạo vòng lặp |

**Shovel di chuyển vô điều kiện theo một hướng.** Queue Federation có cơ chế chuyển khác: theo tài liệu RabbitMQ, Queue Federation chỉ chuyển từ upstream khi phía upstream không có local consumers theo semantics của nó. Shovel chỉ nhìn source queue và tiến hành consume khi có message. Không thiết kế bi-directional Shovel một cách đối xứng nếu destination lại route về source.

~~~mermaid
flowchart LR
    A[("Queue A")] --> S1["Shovel A → B"]
    S1 --> B[("Queue B")]
    B -. "Nếu Shovel B → A cùng route" .-> S2["Shovel B → A"]
    S2 -. "Vòng lặp liên tục" .-> A
~~~

## 3. Ba chế độ xác nhận nguồn quyết định rủi ro

| `ack-mode` | ACK source khi nào? | Hệ quả |
| --- | --- | --- |
| **`on-confirm`** *(mặc định)* | Sau khi broker đích **publisher-confirm ACK** publish | An toàn nhất trong ba chế độ cho at-least-once; có thể duplicate |
| `on-publish` | Sau khi Shovel **gửi lệnh publish** tới đích, chưa có confirm | Có cửa sổ mất dữ liệu nếu mạng/đích lỗi |
| `no-ack` | Khi source delivery vừa được nhận, do automatic ACK | Nhanh hơn nhưng có thể mất ngay khi Shovel chết |

### Luồng on-confirm

~~~mermaid
sequenceDiagram
    participant A as Source queue
    participant S as Shovel
    participant B as Destination broker
    A->>S: Deliver evt-1001 (unacked)
    S->>B: Publish evt-1001
    B-->>S: Publisher confirm ACK
    S-->>A: ACK nguồn
    Note over A,B: Destination confirm đi trước source ACK
~~~

`on-confirm` giảm khả năng mất message trong các lỗi mạng/broker được hỗ trợ, **không tạo distributed transaction** giữa source ACK và destination publish. Có cửa sổ sau khi broker B nhận event, nhưng ACK về broker A bị thất lạc:

~~~mermaid
sequenceDiagram
    participant A as Source A
    participant S as Shovel
    participant B as Destination B
    A->>S: Deliver eventId=evt-1001
    S->>B: Publish evt-1001
    B-->>S: Confirm ACK
    Note over S: Source connection mất trước ACK
    S-xA: ACK nguồn thất lạc
    A->>S: Redeliver evt-1001
    S->>B: Publish evt-1001 lần nữa
    Note over B: Có thể có duplicate cùng eventId
~~~

**At-least-once không phải exactly-once.** Producer phải giữ `eventId` ổn định khi retry; Shovel chuyển message mà không tự bảo đảm một bản; consumer đích cần bảng idempotency/unique constraint và chỉ ACK sau khi business transaction hoàn tất.

### Publisher confirm khác routing và consumer ACK

Khi Shovel publish tới một **destination exchange**, broker có thể confirm ACK ngay cả khi **không có queue binding nào nhận message**. `ack-mode=on-confirm` khi đó chỉ chứng minh broker đích xử lý publish theo protocol, **không chắc message đã đến một queue**.

Vì thế phải kiểm tra exchange/routing key/binding bằng broker thật, hoặc chọn `dest-queue` đã tồn tại khi cần chuyển trực tiếp đến queue cố định. Cả hai đều không chứng minh consumer nghiệp vụ đã commit database.

## 4. Dynamic và static Shovels

| Đặc tính | **Dynamic Shovel** | Static Shovel |
| --- | --- | --- |
| Định nghĩa | Runtime parameter, có tên/vhost quản lý | File `advanced.config` của broker |
| Tạo/sửa/xóa | Không cần restart RabbitMQ node | Cập nhật config/restart phù hợp |
| Công cụ | `rabbitmqctl set_parameter`, `rabbitmqadmin`, HTTP API, UI | Công cụ quản lý file cấu hình |
| Có thể export definitions | Có, vì metadata trong schema database | Không cùng cơ chế runtime parameter |
| Phù hợp | Bridge vận hành dài hạn và one-shot migration | Các hệ thống hạ tầng quản trị hoàn toàn bằng config files |

RabbitMQ khuyến nghị ưu tiên **dynamic Shovel** trong phần lớn trường hợp. Trong một cluster hosting, dynamic Shovel có runtime definition trên các nodes phù hợp nhưng **chỉ chạy một Shovel instance** tại một thời điểm. Nếu node đang chạy worker lỗi, nó có thể được khởi chạy lại trên node khác **có plugin và quyền kết nối đúng**.

### Bật plugin

~~~bash
# Thao tác quản trị trên broker/cluster hosting.
rabbitmq-plugins enable rabbitmq_shovel

# Cần thêm để xem quản trị Shovel trong Management UI.
rabbitmq-plugins enable rabbitmq_shovel_management

rabbitmq-plugins list -E
~~~

`rabbitmq_shovel` thực hiện transfer. `rabbitmq_shovel_management` bổ sung phần theo dõi/quản trị ở UI/API. Enable plugin **chưa tạo ra worker nào** nếu chưa có cấu hình Shovel.

### Giao thức của nguồn và đích

| Loại | Cấu hình | Lưu ý |
| --- | --- | --- |
| AMQP 0-9-1 | `src-protocol=amqp091`, `dest-protocol=amqp091` | Dùng `src-queue`, `dest-queue`, exchange/key, AMQP vhost URI |
| AMQP 1.0 | `src-protocol=amqp10`, `dest-protocol=amqp10` | Dùng `src-address`/`dest-address`, URI khác 0-9-1 |
| Local, từ RabbitMQ 4.2 | `src-protocol=local` hoặc loại local theo endpoint | Dùng API nội bộ trong **cùng cluster hosting** thay client connection ở đầu local |

Shovel có thể nối AMQP 0-9-1 và AMQP 1.0 **khác protocol ở hai đầu**. Tuy nhiên không thể chỉ đổi tên protocol rồi giữ mọi key cũ: AMQP 1.0 dùng link addresses và quy tắc URI khác, cần test trên đúng broker/version.

## 5. Chọn nguồn và đích theo topology

### `src-queue`: có backlog bền vững

~~~json
{"src-protocol":"amqp091","src-queue":"orders.bridge.q"}
~~~

Nguồn là một queue tên cố định. Nếu đích offline, message chưa ACK có thể nằm ở source queue để chuyển lại khi reconnect. Đó là lý do **dedicated durable queue** thường là lựa chọn an toàn cho bridge quan trọng.

**Cẩn thận:** Nếu Shovel tự khai báo source queue chưa tồn tại, mặc định nó có thể tạo **durable classic queue**. Nếu muốn quorum queue, hãy provision trước với `x-queue-type=quorum` và chọn `src-predeclared=true`, hoặc cấu hình `src-queue-args` phù hợp. Không để Shovel khai báo classic trước khiến deploy quorum gặp `PRECONDITION_FAILED`.

### `src-exchange`: subscribe qua queue tạm

~~~json
{
  "src-protocol": "amqp091",
  "src-exchange": "orders.events.x",
  "src-exchange-key": "order.*"
}
~~~

Shovel tạo **exclusive queue** và binding với exchange nguồn. Nó phù hợp khi chỉ cần nhận **các publish mới trong thời gian Shovel online**, nhưng không phải backlog migration: khi queue tạm chưa tồn tại hoặc bị xóa lúc offline, các event được publish trong khoảng ấy có thể không được giữ cho Shovel.

**Muốn không bỏ sót backlog khi Shovel offline:** tự tạo durable source queue, bind exchange tới queue đó, sau đó chọn `src-queue`.

### `dest-queue`: trực tiếp đến queue đích

~~~json
{"dest-protocol":"amqp091","dest-queue":"orders.inbound.q"}
~~~

Shovel dùng **default exchange** với routing key bằng tên destination queue. Nếu queue chưa tồn tại và không chọn predeclared, Shovel có thể khai báo một durable classic queue. Destination user cần **write trên `amq.default`** để publish; cần thêm configure nếu Shovel tự khai báo queue.

### `dest-exchange`: để broker đích thực hiện routing

~~~json
{
  "dest-protocol": "amqp091",
  "dest-exchange": "orders.events.x",
  "dest-exchange-key": "order.created"
}
~~~

Exchange đích **phải tồn tại** trước; Shovel không tự khai báo exchange chỉ do `dest-exchange` được thiết lập. Nếu bỏ `dest-exchange-key`, routing key gốc được giữ lại. Destination account cần **write trên exchange này**, và bindings phù hợp để message tới queue nghiệp vụ.

| Source | Destination | Ý nghĩa |
| --- | --- | --- |
| `src-queue` | `dest-queue` | Queue-to-queue, tốt cho backlog/migration |
| `src-queue` | `dest-exchange` | Chuyển vào event bus đích, routing/fan-out qua bindings |
| `src-exchange` | `dest-queue` | Subscribe qua queue tạm, không có durable backlog mặc định |
| `src-exchange` | `dest-exchange` | Forward các publish mới; phải ngăn message loop |

## 6. Những trường cấu hình quan trọng

| Option | Công dụng | Ghi nhớ |
| --- | --- | --- |
| `src-uri` / `dest-uri` | URI kết nối nguồn và đích | Có thể là chuỗi hoặc danh sách endpoint URIs |
| `src-protocol` / `dest-protocol` | Protocol từng phía | AMQP 0-9-1, AMQP 1.0 và local tùy phiên bản |
| `src-queue` / `src-exchange` | Điểm lấy message | Không đặt cả hai cùng lúc |
| `dest-queue` / `dest-exchange` | Điểm nhận republish | Không đặt cả hai cùng lúc |
| `src-predeclared` / `dest-predeclared` | Chờ queue đã tồn tại, không tự declare | Hữu ích với least privilege, quorum/stream queue type |
| `ack-mode` | Thứ tự ACK nguồn | Ưu tiên `on-confirm` |
| `src-prefetch-count` | Số in-flight source unacked | Mặc định 1000; giới hạn theo RAM/WAN latency |
| `reconnect-delay` | Giây đợi trước reconnect | Mặc định 1 giây |
| `src-delete-after` | Xóa Shovel sau số message hoặc `queue-length` | Cho migration one-shot |
| `src-delete-after-duration` | Xóa Shovel sau một số giây | Không phải message TTL |
| `dest-exchange-key` | Ghi đè routing key đích | Cần binding đích tương ứng |
| `dest-add-forward-headers` | Thêm `x-shovelled` metadata | Giúp trace transfer |
| `dest-publish-properties` | Ghi đè một số properties | Không hỗ trợ ghi đè headers tự do theo cách này |

**Lưu ý:** `reconnect-delay` và `src-delete-after-duration` tính theo **giây**, khác `x-message-ttl` tính bằng mili-giây. Cấu hình prefetch/number-of-messages không đồng nghĩa có cơ chế rate limiting chính xác theo giây.

## 7. Kiến trúc lab hai RabbitMQ brokers

Ví dụ có broker A chứa các event Orders và broker B xử lý Inventory:

~~~mermaid
flowchart LR
    PA["Orders Publisher"] --> XA{"Broker A: source.orders.x"}
    XA -->|"order.created"| QA[("Broker A: source.orders.transfer.q")]
    QA --> SH["Dynamic Shovel A → B<br/>on-confirm"]
    SH --> QB[("Broker B: destination.orders.inbound.q")]
    QB --> CB["Inventory Consumer"]
~~~

| Thông số | Nguồn A | Đích B |
| --- | --- | --- |
| Host nội bộ ví dụ | `rabbit-a.internal` | `rabbit-b.internal` |
| Vhost | `bridge-src` | `bridge-dst` |
| Exchange | `source.orders.x` (direct) | Dùng default exchange khi gửi thẳng queue |
| Queue | `source.orders.transfer.q` | `destination.orders.inbound.q` |
| Shovel user | `shovel_src` | `shovel_dst` |
| Quyền data-plane tối thiểu | `read` trên source queue | `write` trên `amq.default` |
| Broker data | Source queue durable | Destination queue durable |

Các hostname là **giả định cho lab**, thay bằng địa chỉ thực trong container network/DNS. Nếu Shovel chạy trong container A, `localhost` chỉ A, không chỉ container B.

### 7.1. Phân quyền cho hai đầu

Sau khi tạo hai vhosts và hai users bằng công cụ quản trị, chạy:

~~~bash
# Chạy trên RabbitMQ A, sau khi đã tạo shovel_src.
rabbitmqctl set_permissions -p bridge-src shovel_src \
  '^$' '^$' '^source\.orders\.transfer\.q$'

# Chạy trên RabbitMQ B, sau khi đã tạo shovel_dst.
rabbitmqctl set_permissions -p bridge-dst shovel_dst \
  '^$' '^amq\.default$' '^$'
~~~

Thứ tự ba regex là **configure, write, read**. Đây là quyền của hai user **được Shovel dùng để kết nối AMQP**. Người dùng tạo Shovel qua Management API lại cần tag `policymaker` hoặc quyền quản trị phù hợp trong vhost quản lý.

Vì source/destination queue được provision trước, ta sẽ dùng `src-predeclared=true` và `dest-predeclared=true` để Shovel không cần `configure`. **Không tự cấp `.* .* .*`** hoặc tag administrator cho user runtime để che lỗi khai báo topology.

### 7.2. Định nghĩa dynamic Shovel

~~~json
{
  "src-protocol": "amqp091",
  "src-uri": "amqps://shovel_src:URL_ENCODED_SRC_SECRET@rabbit-a.internal:5671/bridge-src",
  "src-queue": "source.orders.transfer.q",
  "src-predeclared": true,
  "src-prefetch-count": 100,
  "dest-protocol": "amqp091",
  "dest-uri": "amqps://shovel_dst:URL_ENCODED_DST_SECRET@rabbit-b.internal:5671/bridge-dst",
  "dest-queue": "destination.orders.inbound.q",
  "dest-predeclared": true,
  "ack-mode": "on-confirm",
  "reconnect-delay": 5,
  "dest-add-forward-headers": true
}
~~~

Mẫu có **secret placeholders**, không phải lệnh sẵn dùng. Trong production, thay placeholders qua quy trình secret an toàn, percent-encode các thành phần URI, cấu hình CA/server certificate verification của TLS và giới hạn quyền xem/export definitions. **Không đưa password thật vào Git, log CI, shell history hoặc ticket.**

Dynamic Shovel có tên và vhost **quản lý**. Với vhost `bridge-src`:

~~~text
rabbitmqctl set_parameter -p bridge-src shovel orders-a-to-b '<SHOVEL_JSON>'
~~~

Đây là cú pháp mẫu: `<SHOVEL_JSON>` phải được thay bằng JSON hợp lệ một dòng. **Không thực thi lệnh với placeholder**. Tên Shovel là `orders-a-to-b`; đích vẫn có thể nằm ở vhost `bridge-dst` của cluster khác.

### 7.3. Ví dụ CLI chạy trên một node lab loopback

Nếu chỉ có một RabbitMQ node local với hai queues `source-queue` và `target-queue` cùng vhost mặc định `/`:

~~~bash
rabbitmqctl set_parameter -p / shovel local-move \
  '{"src-protocol":"amqp091","src-uri":"amqp://","src-queue":"source-queue","dest-protocol":"amqp091","dest-uri":"amqp://","dest-queue":"target-queue","ack-mode":"on-confirm"}'
~~~

Lệnh này theo cấu trúc RabbitMQ Dynamic Shovel; source/destination queues phải có hoặc được Shovel tạo hợp lệ theo quyền. URI thiếu userinfo trong ví dụ **loopback lab** dùng tài khoản mặc định `guest`; không dùng `guest` kết nối từ host khác hoặc trên production.

### 7.4. Management HTTP API

~~~http
PUT /api/parameters/shovel/bridge-src/orders-a-to-b
Content-Type: application/json

{
  "value": {
    "src-protocol": "amqp091",
    "src-uri": "amqps://shovel_src:SRC_SECRET@rabbit-a.internal:5671/bridge-src",
    "src-queue": "source.orders.transfer.q",
    "src-predeclared": true,
    "dest-protocol": "amqp091",
    "dest-uri": "amqps://shovel_dst:DST_SECRET@rabbit-b.internal:5671/bridge-dst",
    "dest-queue": "destination.orders.inbound.q",
    "dest-predeclared": true,
    "ack-mode": "on-confirm"
  }
}
~~~

Đây là **minh họa request body**, không phải request có thể chạy khi placeholders chưa được thay. API caller cần quyền quản trị runtime parameter (ví dụ tag `policymaker`). Management UI có thể cung cấp **Admin → Shovel Management → Add a new shovel** khi plugin tương ứng được bật.

## 8. Ví dụ Java đầy đủ để kiểm chứng việc chuyển message

Shovel là worker chạy trong broker, vì vậy **Java application không phải tự viết vòng consume A rồi publish B**. Các đoạn sau giúp provision topology và kiểm tra dữ liệu end-to-end.

### 8.1. Provisioner khai báo resources trước khi bật Shovel

Tạo lớp `BridgeTopologyProvisioner.java`; cần dependency `com.rabbitmq:amqp-client`. Mỗi đầu dùng **provision credentials** (có configure trên đúng tài nguyên), khác với Shovel user chỉ read/write.

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class BridgeTopologyProvisioner {
    static final String SOURCE_EXCHANGE = "source.orders.x";
    static final String SOURCE_QUEUE = "source.orders.transfer.q";
    static final String DEST_QUEUE = "destination.orders.inbound.q";

    static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Missing environment variable: " + key);
        }
        return value;
    }

    static ConnectionFactory factory(
            String host, String vhost,
            String user, String password) {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(required(host));
        factory.setVirtualHost(required(vhost));
        factory.setUsername(required(user));
        factory.setPassword(required(password));
        return factory;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory source = factory(
            "SOURCE_HOST", "SOURCE_VHOST",
            "SOURCE_PROVISION_USER", "SOURCE_PROVISION_PASSWORD");
        ConnectionFactory destination = factory(
            "DEST_HOST", "DEST_VHOST",
            "DEST_PROVISION_USER", "DEST_PROVISION_PASSWORD");

        try (Connection connection =
                 source.newConnection("source-topology-provision");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                SOURCE_EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                SOURCE_QUEUE, true, false, false, null);
            channel.queueBind(
                SOURCE_QUEUE, SOURCE_EXCHANGE, "order.created");
        }

        try (Connection connection =
                 destination.newConnection("dest-topology-provision");
             Channel channel = connection.createChannel()) {
            channel.queueDeclare(
                DEST_QUEUE, true, false, false, null);
        }
        System.out.println("Source and destination topology ready");
    }
}
~~~

Với queue đích muốn dùng **quorum queue**, thay declaration bằng `Map.of("x-queue-type","quorum")` và bảo đảm broker B là cluster có số replica phù hợp. Một quorum queue trên broker đơn node không chứng minh được high availability.

**Lưu ý bảo mật:** ví dụ chỉ cấu hình host, vhost và credentials để minh họa; trong môi trường có TLS phải cấu hình `ConnectionFactory` dùng `amqps`/TLS, CA và hostname verification. Không dùng account admin cho publisher/consumer runtime. Nếu queue đã tồn tại khác type/durability/arguments, RabbitMQ có thể trả `PRECONDITION_FAILED`; cần migration, không xóa tài nguyên chứa dữ liệu để làm bài.

### 8.2. Publisher ở A giữ eventId và publisher confirms

Tạo `BridgeSourcePublisher.java`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

public final class BridgeSourcePublisher {
    public static void main(String[] args) throws Exception {
        // Khi retry cùng event do kết quả UNKNOWN, dùng lại eventId.
        String eventId = args.length == 1
            ? args[0] : UUID.randomUUID().toString();

        ConnectionFactory factory = BridgeTopologyProvisioner.factory(
            "SOURCE_HOST", "SOURCE_VHOST",
            "SOURCE_PUBLISH_USER", "SOURCE_PUBLISH_PASSWORD");

        try (Connection connection =
                 factory.newConnection("orders-source-publisher");
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            AtomicReference<String> returned = new AtomicReference<>();
            channel.addReturnListener(result ->
                returned.set(result.getReplyText()));

            // Lab: ID chỉ do ứng dụng sinh. Production nên dùng
            // serializer và schema validation thay vì nối chuỗi JSON.
            String body = "{\"eventId\":\"" + eventId
                + "\",\"orderId\":\"ORD-42\",\"schemaVersion\":1}";

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .deliveryMode(2)
                    .headers(Map.of("eventType", "OrderCreated"))
                    .build();

            channel.basicPublish(
                "source.orders.x", "order.created",
                true, // mandatory: ask for return if unroutable
                properties,
                body.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000);
            if (returned.get() != null) {
                throw new IllegalStateException(
                    "Source publish was returned: " + returned.get());
            }
            System.out.println("Source confirmed " + eventId);
        }
    }
}
~~~

Hai tín hiệu **publisher confirm** và **mandatory return** không thay thế nhau. Một publish không có binding có thể nhận RETURN nhưng vẫn được publisher ACK. Lớp trên chỉ kiểm tra producer → broker A, **không** chứng minh Shovel đã hoàn tất chuyển sang broker B.

**Nếu không nhận confirm:** broker A có thể đã nhận message nhưng callback/connection bị gián đoạn. Trước khi retry, dùng **cùng eventId** của nghiệp vụ và consumer đích phải idempotent. Không tạo UUID mới rồi tưởng đó là retry an toàn.

### 8.3. Consumer ở B: ACK sau xử lý

Tạo `BridgeDestinationConsumer.java`:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;

public final class BridgeDestinationConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = BridgeTopologyProvisioner.factory(
            "DEST_HOST", "DEST_VHOST",
            "DEST_CONSUME_USER", "DEST_CONSUME_PASSWORD");

        try (Connection connection =
                 factory.newConnection("inventory-destination-reader");
             Channel channel = connection.createChannel()) {
            GetResponse message = channel.basicGet(
                "destination.orders.inbound.q", false);

            if (message == null) {
                System.out.println(
                    "Not transferred yet; inspect Shovel and retry");
                return;
            }

            String eventId = message.getProps().getMessageId();
            String body = new String(
                message.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received " + eventId + ": " + body);

            // Production: parse/validate, then commit idempotent
            // business transaction based on eventId BEFORE ACK.
            channel.basicAck(
                message.getEnvelope().getDeliveryTag(), false);
        }
    }
}
~~~

Đoạn này cố tình đọc **một message** để làm smoke test, không phải consumer production liên tục. Nếu Shovel còn đang chuyển, `basicGet` trả `null`; cần kiểm tra status rồi chạy lại. Trong CI, dùng Awaitility/CountDownLatch hoặc polling có timeout hữu hạn, **không dùng `Thread.sleep` cố định làm oracle**.

**Bảo đảm idempotency thật** cần lưu eventId vào database hoặc kho trạng thái có unique constraint/transaction, không chỉ in eventId rồi ACK. Shovel `on-confirm` có thể gửi lại cùng eventId khi ACK source thất lạc.

### 8.4. Tích hợp bằng Spring AMQP

Ở ứng dụng Orders có thể dùng `RabbitTemplate` để gửi vào exchange của broker A:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersBridgePublisher {
    private final RabbitTemplate template;

    public OrdersBridgePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String jsonEvent) {
        template.convertAndSend(
            "source.orders.x", "order.created", jsonEvent);
    }
}
~~~

Ứng dụng Inventory nhận ở broker B:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryBridgeConsumer {
    @RabbitListener(queues = "destination.orders.inbound.q")
    public void onOrder(String jsonEvent) {
        // Parse, validate, commit idempotent transaction rồi return.
        System.out.println("Inventory event: " + jsonEvent);
    }
}
~~~

Hai service kết nối **hai brokers/vhosts khác nhau**; chúng không phải gọi Shovel trực tiếp. Với Spring Boot 3.x/4.0–4.1, RabbitMQ AMQP 0-9-1 dùng `spring-boot-starter-amqp`; từ Boot 4.2 dùng `spring-boot-starter-rabbitmq`. Nếu runtime account chỉ write/read, không để `RabbitAdmin` tự declare topology ngoài quyền; provision trước rồi kiểm tra startup.

**Lưu ý:** các ví dụ Spring dùng String để tập trung vào network bridge. Với JSON record thực tế, dùng converter đúng Spring AMQP version, validate content type/schema và quản lý `messageId`/`eventId`; không coi việc gửi String là đã tự định nghĩa một hợp đồng JSON chuẩn.

## 9. Monitoring, restart và xóa dynamic Shovel

### 9.1. Runtime parameter không phải trạng thái đang chạy

`rabbitmqctl set_parameter` thành công nghĩa là broker chấp nhận định nghĩa; không chứng minh source và destination đã connect. Phải kiểm tra:

~~~bash
# Được hỗ trợ khi rabbitmq_shovel plugin đã bật.
rabbitmqctl shovel_status --formatter=pretty_table

# Chỉ đọc trên môi trường quản trị bảo mật:
# Runtime parameters có thể chứa URI/credentials.
rabbitmqctl list_parameters -p bridge-src
~~~

| Trạng thái | Diễn giải | Điều tra |
| --- | --- | --- |
| `starting` | Worker khởi động hoặc đang kết nối | DNS, hostname, URI/vhost, TLS, source/dest status |
| `running` | Kết nối được và đang xử lý luồng message | Queue backlog, unacked, message age, destination receive |
| `terminated` | Đã dừng hoặc có exception | Lỗi quyền/TLS/network, cấu hình, broker logs |

Trong Management UI: **Admin → Shovel Status** khi `rabbitmq_shovel_management` được bật. HTTP API `GET /api/shovels/vhost/{vhost}/{name}` cần **percent-encode** vhost/name; chỉ mở Management API trong phạm vi network và identity phù hợp.

### 9.2. Khởi động lại

~~~bash
rabbitmqctl restart_shovel orders-a-to-b
~~~

Restart làm Shovel reconnect hai đầu. Với `on-confirm`, các message còn in-flight nhưng chưa ACK source có thể được requeue/redeliver sau reconnect. Nếu đích đã nhận message nhưng nguồn chưa ACK, **duplicate event** là điều có thể xảy ra.

### 9.3. Dừng Shovel bằng xóa runtime parameter

~~~bash
# Chỉ thực hiện trong vhost lab có quyền quản trị.
rabbitmqctl clear_parameter -p bridge-src shovel orders-a-to-b
~~~

Xóa định nghĩa Shovel **không tự xóa queue nguồn, queue đích hay hoàn nguyên message đã chuyển**. Trước khi xóa trên production cần dừng producer hoặc có cutover boundary, kiểm tra ready/unacked, đối soát event IDs và có rollback plan.

### 9.4. Shovel chạy trên một node hay mọi nodes?

Trong cluster hosting, dynamic Shovel có định nghĩa được quản lý trong metadata, nhưng **một instance hoạt động trên một node được chọn**. Khi node hosting lỗi, RabbitMQ có thể chạy Shovel trên node khác **đã bật plugin**, có network/TLS/secrets phù hợp. Đây không phải ba bản worker độc lập cùng consume queue.

Khi test failover:

- Kiểm tra plugin và phiên bản trên các nodes.
- Kiểm tra từ node mới có kết nối được **cả source lẫn destination**.
- Kiểm tra xác thực và certificate paths có giống nhau không.
- Dùng messageId để phát hiện duplicate khi source delivery bị redeliver.
- Đo thời gian gián đoạn; không hứa **zero downtime**.

## 10. Bảo mật Shovel trên các endpoint

Shovel hoạt động như **client** trên cả hai đầu, nên mỗi đầu cần username/secret riêng và quyền phù hợp.

| Identity | Quyền dữ liệu tối thiểu | Không nên cấp |
| --- | --- | --- |
| `shovel_src` | `read` source queue, thêm configure nếu chủ động declare | Write mọi exchanges, administrator |
| `shovel_dst` | `write` destination exchange hoặc `amq.default` với dest-queue | Read toàn bộ destination queues |
| Topology provisioner | Configure exchange/queue, quyền bind phù hợp | Dùng cho runtime Shovel không cần |
| Parameter manager | Tag `policymaker`/quyền Management API trong vhost quản lý | Dùng làm credentials hai đầu |
| Producer Orders / Consumer Inventory | Write exchange nguồn / read queue đích | Quyền cross-cluster không cần thiết |

### TLS và thông tin nhạy cảm

- Với kết nối WAN hoặc không tin cậy, dùng `amqps://`, xác minh **CA/server hostname**, áp dụng trust store và client certificate/key khi môi trường yêu cầu.
- Từ Erlang 26, peer TLS verification được bật mặc định ở nhiều Shovel client paths; thiếu chứng chỉ hoặc CA hợp lệ có thể ngăn Shovel kết nối. **Không dùng `verify_none` như workaround production**.
- URI có username/password có thể xuất hiện trong runtime parameters, definitions export, backup, admin tools. Bảo vệ các bề mặt này như secrets.
- Không chèn secret thật vào shell command có thể lưu history, ticket, stdout CI hoặc chat. Nếu cần automation, dùng secret manager và API được kiểm soát, giảm log.
- Password/vhost có ký tự reserved (như `@`, `:`, `/`, `%`) cần **percent-encoding** theo AMQP URI specification.
- Đối với vhost mặc định `/`, URI path phải biểu diễn vhost đúng, ví dụ `/%2F` khi ghi tường minh.
- `guest` mặc định chỉ được kết nối ở loopback; không mở remote guest để làm bridge.
- Giới hạn egress từ node hosting Shovel đến đúng host/port nguồn và đích. Đừng mở toàn bộ kết nối đến mọi broker.

### AMQP 1.0 khác AMQP 0-9-1

Ví dụ AMQP 1.0 Shovel cần link addresses:

~~~json
{
  "src-protocol": "amqp10",
  "src-uri": "amqps://source-broker:5671",
  "src-address": "/queues/source-queue",
  "dest-protocol": "amqp10",
  "dest-uri": "amqps://dest-broker:5671",
  "dest-address": "/queues/destination-queue",
  "ack-mode": "on-confirm"
}
~~~

Đây là **minh họa cấu trúc**, cần bổ sung SASL/TLS/username theo backend. AMQP 1.0 dùng `src-address`/`dest-address`, không dùng `src-queue`/`dest-queue` như AMQP 0-9-1; cách chỉ định vhost trong URI RabbitMQ AMQP 1.0 cũng khác. Không đổi protocol một cách máy móc.

## 11. Throughput, reconnect và độ tin cậy

### Khi destination ngừng hoạt động

Với source queue durable và `on-confirm`:

1. Shovel không nhận được destination confirms.
2. Những message chưa xử lý có thể còn `ready`; những message đã giao cho Shovel nhưng chưa ACK còn `unacked` ở nguồn.
3. Khi connection lỗi, message chưa ACK có thể được requeue.
4. Khi destination phục hồi, Shovel reconnect rồi nhận/publish lại, có thể có duplicate.

**Không nhầm việc nguồn giảm backlog với business success**: message có thể bị TTL, consumer cạnh tranh, overflow hoặc `no-ack` làm mất mà không tới destination. Phải đối chiếu cả hai broker bằng event ID.

### Prefetch và số message in-flight

`src-prefetch-count` có mặc định **1000**. Khi payload lớn hoặc WAN latency cao, giữ 1000 in-flight có thể gây memory pressure và tạo burst redelivery khi reconnect. Bắt đầu thử `100` hoặc `200` rồi benchmark theo message size, disk/CPU, confirm latency và queue depth.

`reconnect-delay` tính bằng **giây**, mặc định 1. Không nên thiết lập quá thấp khi đích lỗi kéo dài khiến nhiều nodes tạo connection storm. Không dùng reconnect-delay như cơ chế scheduling retry từng business event; đó là retry **kết nối**, không phải retry nghiệp vụ.

### Hỗ trợ nhiều endpoint URIs

`src-uri` và `dest-uri` có thể là danh sách URI cho các endpoints có thể kết nối:

~~~json
{
  "src-uri": [
    "amqps://src-user:SRC_SECRET@rabbit-a1.internal:5671/bridge-src",
    "amqps://src-user:SRC_SECRET@rabbit-a2.internal:5671/bridge-src"
  ],
  "dest-uri": [
    "amqps://dst-user:DST_SECRET@rabbit-b1.internal:5671/bridge-dst",
    "amqps://dst-user:DST_SECRET@rabbit-b2.internal:5671/bridge-dst"
  ]
}
~~~

Đây là **một phần định nghĩa**, không phải Shovel JSON đầy đủ. Mỗi endpoint phải thuộc **đúng cluster được phê duyệt**, có TLS và vhost permission tương ứng. Danh sách URI là phương án tăng khả năng tìm endpoint còn sống, **không phải bảo đảm round-robin load balancing**.

### Destination exchange có thể nhận confirm nhưng không route

Với `dest-exchange` và key không match binding, publisher confirm ACK **không bảo đảm** queue nhận. Bảo vệ đường message quan trọng bằng:

- Predeclare và test tất cả routing keys/bindings ở destination.
- Ưu tiên `dest-queue` cố định nếu hợp đồng chỉ cần một queue.
- Thu thập end-to-end delivery metrics và eventId reconciliation.
- Không dựa duy nhất vào `shovel_status=running` hoặc count nguồn giảm.
- Nếu tự viết bridge cần phát hiện unroutable, bật mandatory returns và confirms. Shovel không thay thế bài toán verify consumer business commit.

## 12. One-shot migration với src-delete-after

Shovel có thể chuyển một tập backlog đã chốt từ broker cũ sang broker mới.

| Setting | Ý nghĩa |
| --- | --- |
| `src-delete-after=1000` | Kết thúc sau khi chuyển lượng message theo số đếm đã cấu hình |
| `src-delete-after=queue-length` | Đo chiều dài source queue khi khởi động rồi kết thúc sau lượng đó |
| `src-delete-after-duration=300` | Tự kết thúc theo khoảng thời gian **giây**, không phụ thuộc số message |
| `src-delete-after=never` | Mặc định Shovel tiếp tục chạy |

**Không dùng `src-delete-after` với `ack-mode=no-ack`.** Một source queue vẫn nhận message mới trong quá trình di chuyển có thể khiến số lượng khi start **khác** tổng backlog cuối cùng; cấu hình `queue-length` không tự xử lý message đến muộn.

### Quy trình di chuyển có đối soát

1. Xác định **cutover boundary**: tạm ngừng producer hoặc phân lô event IDs/time range cần chuyển.
2. Lưu snapshot queue depths và publisher/consumer state, kiểm tra queue types và DLX/TTL/retention.
3. Predeclare destination queue/exchange/bindings và xác nhận quyền hai đầu.
4. Bật Shovel `on-confirm`, `src-predeclared` và `dest-predeclared`; có thể dùng `src-delete-after` khi nguồn đã được chốt.
5. Theo dõi source `ready/unacked`, destination queue, event IDs, Shovel status và lỗi reconnect.
6. Kiểm tra consumer đích idempotent; duplicates không được tạo business effect mới.
7. Khi xác nhận số event IDs đầy đủ, dừng/xóa Shovel; giữ queue cũ theo retention/rollback policy, không xóa ngay.

Không dùng Shovel để “nâng schema” tự động: nó không đổi JSON v1 thành v2. Nếu consumer đích yêu cầu schema khác, cần compatibility contract hoặc một integration service biến đổi dữ liệu được kiểm thử.

### Một mẫu Shovel one-shot

~~~json
{
  "src-protocol": "amqp091",
  "src-uri": "amqps://source-user:SECRET@old-rmq.internal:5671/old-vhost",
  "src-queue": "orders.migration.q",
  "src-predeclared": true,
  "src-delete-after": "queue-length",
  "src-prefetch-count": 100,
  "dest-protocol": "amqp091",
  "dest-uri": "amqps://dest-user:SECRET@new-rmq.internal:5671/new-vhost",
  "dest-queue": "orders.migration.q",
  "dest-predeclared": true,
  "ack-mode": "on-confirm"
}
~~~

Chỉ là mẫu cấu hình có placeholders để review. Không dùng thực tế khi chưa cấp secrets, TLS, ACL và predeclare đúng queue types.

## 13. Ma trận kiểm thử trên broker thật

| Case | Tạo điều kiện | Kỳ vọng và bằng chứng |
| --- | --- | --- |
| S01 – happy path | Hai brokers khỏe, topology/bindings đúng | `eventId` từ source xuất hiện trong destination queue |
| S02 – destination offline | Dừng broker B **lab** khi message được publish | Source còn backlog, sau khi B phục hồi message được chuyển |
| S03 – ACK source bị mất | Ngắt source connection sau confirm đích trong lab | Có thể duplicate ở đích, consumer idempotent |
| S04 – sai routing key dest-exchange | Publish key không khớp binding | Detect bằng consumer/destination queue assertion; status running không đủ |
| S05 – source thiếu read | Thu hẹp quyền trong vhost **lab** | Shovel báo lỗi read/authorization, không chuyển |
| S06 – destination thiếu write | Gỡ write `amq.default` trên broker B lab | Shovel không publish thành công, cần sửa permission |
| S07 – TLS CA/hostname sai | Dùng endpoint test có cert không tin cậy | Shovel không connect; không bật `verify_none` để che |
| S08 – plugin hosting failover | Dừng node hosting trong cluster nhiều nodes | Shovel chuyển sang node khác đủ plugin/secret/network, có interruption |
| S09 – src-exchange khi offline | Publish trong lúc Shovel exclusive queue không có | Event có thể không được giữ; chuyển qua dedicated source queue |
| S10 – Shovel tự tạo classic thay quorum | Để destination chưa tồn tại không dùng predeclared | Detect wrong queue type; không redeclare cùng tên khác type |
| S11 – duplicate `eventId` | Gửi hai deliveries cùng eventId | Một business effect; cả hai deliveries được ACK đúng |
| S12 – migration một lượt | Chốt N event IDs rồi chuyển | Đích có đủ IDs, nguồn được đối soát; không mất event do stop sớm |

**Kiểm thử bất đồng bộ:** dùng thời hạn chờ hữu hạn qua Awaitility, `CountDownLatch` hoặc consumer poll; tránh `Thread.sleep(3000)` cố định. Không có consumer cạnh tranh cùng queue test, nếu không một message đến đích có thể bị consumer khác lấy trước assertion.

**Đừng gọi hai Docker containers là RabbitMQ cluster:** Shovel không cần chúng thuộc cùng cluster; hai brokers độc lập là đúng bài test chuyển liên-cluster. Nhưng để test **node hosting Shovel failover**, phải tạo một cluster hosting có nhiều members thật, không phải hai container tách biệt.

### Kiểm thử số lượng và duplicate

Chỉ so sánh `messages_ready` ở nguồn và đích có thể sai vì:

- Consumer đích ACK trước khi test đếm.
- Có message `unacknowledged` ở nguồn.
- Nhiều event có cùng ID do producer retry.
- TTL/overflow/DLX hoặc một consumer khác thay đổi backlog.

Đo theo **tập event IDs**, message age và kết quả xử lý nghiệp vụ; không kết luận exactly-once chỉ vì đếm được một message trong một lần chạy.

## 14. Observability và giới hạn vận hành

| Chỉ số | Đánh giá |
| --- | --- |
| `shovel_status` và lần đổi trạng thái gần nhất | `starting` quá lâu, `terminated`, reconnect liên tục |
| `source.messages_ready` | Backlog tăng nhanh hơn throughput chuyển |
| `source.messages_unacknowledged` | In-flight cao hoặc đích chưa confirm |
| `destination.messages_ready` | Đích nhận nhưng consumer xử lý chậm |
| End-to-end event latency | Từ publish nguồn đến consumer đích theo event time |
| Destination route failures | Sai exchange/binding/key, message bị return/drop |
| Source/destination disk alarms | Backlog có nguy cơ đầy disk/flow control |
| Duplicate eventId / idempotency hit | Tăng sau reconnect/failover |
| Connection/TLS/auth failures | Secrets hết hạn, quyền sai, certificate change |

**Không coi source queue trống là Shovel khỏe.** Queue có thể trống do consumer cạnh tranh hoặc do TTL, hoặc Shovel `no-ack` làm mất dữ liệu khi lỗi. Luôn kiểm tra **đầu nguồn + worker + đích + business outcome**.

### Checklist vận hành

1. Broker Shovel plugin được bật và có monitoring hoạt động.
2. Các node dự phòng có certificate/key, DNS, network policy và plugin versions phù hợp.
3. Secrets/permissions của source và destination được quản lý độc lập.
4. `ack-mode=on-confirm` nếu message quan trọng; consumer đích idempotent.
5. Source dedicated durable queue, không competing consumer ngoài thiết kế.
6. Destination queue/exchange/binding được provision và test thật.
7. Alert trên Shovel `terminated`/`starting`, queue lag, disk alarms và duplicate spike.
8. Có runbook restart, delete, replay, rollback, schema migration và đối soát event IDs.
9. Mọi thay đổi được test trên vhost/cluster lab trước khi triển khai production.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Shovel config có nhưng `starting` mãi | Sai URI/port/vhost/DNS, TLS, source queue chưa tồn tại | `shovel_status`, broker logs, kiểm tra hai endpoints |
| `ACCESS_REFUSED` ở nguồn | Shovel source user thiếu read queue | `list_user_permissions` trên source vhost |
| `ACCESS_REFUSED` ở đích | Thiếu write `amq.default` nếu dùng `dest-queue`, hoặc write exchange đích | Kiểm tra kiểu destination và permissions |
| Shovel bị từ chối declare queue | Thiếu configure, predeclared chưa bật | Provision topology trước, bật `src-predeclared/dest-predeclared` |
| Queue đích bị tạo classic thay vì quorum | Shovel tự declare mặc định | Tạo quorum từ trước, test queue type, không redeclare sai type |
| Source backlog giảm mà đích không có message | Competing consumer, sai binding, TTL/overflow, Shovel đang dùng on-publish/no-ack | Kiểm tra end-to-end event IDs và cả hai queue states |
| Event trùng ở broker B | Confirm đích tới trước ACK nguồn nhưng ACK thất lạc | Idempotent consumer; đây là failure window bình thường |
| Hai brokers truyền qua lại vô tận | Shovels hai chiều cùng route về nguồn | Thiết kế một chiều/namespace riêng, kiểm tra đường đi |
| Source là exchange và thiếu message khi Shovel offline | Exclusive queue không có khi offline | Dedicated durable source queue |
| Shovel chạy nhưng routing đích bị drop | `dest-exchange` không có binding match | Test destination routing và queue receive thực |
| `guest` không kết nối broker remote | Guest giới hạn loopback | Tạo Shovel users riêng và ACL hẹp |
| TLS kết nối thất bại | CA/hostname/cert/key/verify không phù hợp | Sửa TLS trust; không tắt peer verification |
| Node hosting chết mà Shovel không failover | Plugin thiếu trên node khác hoặc node mới không thấy endpoints | Kiểm tra plugin, TLS/secret/network ở các nodes |
| One-shot Shovel dừng khi nguồn còn message | `queue-length` snapshot hoặc producer vẫn đang gửi | Freeze source, xác nhận cutover và đối soát |
| Chuyển AMQP 1.0 nhưng cấu hình `src-queue` | AMQP 1.0 dùng link address | Đổi sang `src-address/dest-address` theo tài liệu |

## 16. Bài thực hành

### Lab A — Chuyển một message giữa hai brokers

1. Chuẩn bị broker A/B hoặc hai vhosts riêng, provision source exchange/queue và destination queue.
2. Tạo `shovel_src` (read source queue) và `shovel_dst` (write `amq.default`), cùng quyền management cho người khai báo Shovel.
3. Tạo `orders-a-to-b` với `ack-mode=on-confirm`, hai option `predeclared=true` và `src-prefetch-count=100`.
4. Kiểm tra `rabbitmqctl shovel_status` trả `running`.
5. Chạy `BridgeSourcePublisher`, ghi lại eventId; chạy `BridgeDestinationConsumer` và xác minh eventId tại đích.
6. Đọc nguồn `messages_ready/unacknowledged`, giải thích vì sao nguồn được ACK sau khi đích confirm.

### Lab B — Lỗi đích và duplicate

1. Dừng broker B **lab** trong khi A vẫn nhận message.
2. Ghi lại source backlog, status, kết quả reconnect.
3. Khôi phục B và chờ message sang đích, dùng timeout hữu hạn.
4. Gây lỗi ở cửa sổ destination confirmed/source ACK lost trong test fault injection nếu công cụ hỗ trợ.
5. Tạo idempotent consumer theo eventId để chỉ có một business effect dù nhận trùng.

### Lab C — Destination exchange và binding

1. Dùng destination exchange trên một topology mới, bind queue đích với `order.created`.
2. Thử event có routing key đúng rồi key sai; quan sát broker queue và routing.
3. Giải thích vì sao `ack-mode=on-confirm` không tự chứng minh một destination queue nhận được message khi exchange unroutable.
4. Vẽ một cấu hình hai chiều có nguy cơ loop và đề xuất tách namespace/đường đi để tránh.

### Lab D — Migration một lượt

1. Chốt N event IDs ở source queue lab, dừng producer hoặc định nghĩa cutover.
2. Khai báo `src-delete-after=queue-length` với `on-confirm`.
3. Theo dõi đến khi Shovel dừng; đối soát IDs ở đích và message còn ở nguồn.
4. Không xóa source queue trước khi xác nhận migration đầy đủ và có rollback.
5. Viết quy trình xử lý nếu schema consumer đích không tương thích.

### Câu hỏi tự kiểm tra

1. Shovel khác cluster replication ra sao?
2. Vì sao Shovel và consumer khác cùng đọc một queue không tạo fan-out?
3. Khi nào chọn `src-queue` thay vì `src-exchange`?
4. Với `on-confirm`, thứ tự publisher confirm đích và ACK nguồn là gì?
5. Vì sao `on-confirm` vẫn có thể chuyển trùng một event?
6. Khi dùng `dest-queue`, cần write trên exchange nào?
7. Với `dest-exchange`, publisher confirm đã chứng minh message vào queue đích chưa?
8. `src-delete-after=queue-length` xử lý message mới sau lúc Shovel start không?
9. Vì sao cần kết nối TLS và account riêng cho hai đầu?
10. Khi nào Federation hoặc một integration service hợp lý hơn Shovel?

**Tiêu chí hoàn thành:** thiết kế và kiểm chứng được một đường **queue A → Shovel → queue B** bằng eventId thực, có `on-confirm`, topology đúng, TLS/ACL phù hợp, theo dõi status và biết xử lý timeout, duplicate, thiếu binding và migration rollback.

## 17. Tài liệu tham khảo chính thức

- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): tổng quan, vai trò message pump, khác Federation, cluster failover, TLS và monitoring.
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): set_parameter, predeclared topology, nguồn/đích, ack-mode, src-delete-after, restart và status.
- [RabbitMQ — Configuring Static Shovels](https://www.rabbitmq.com/docs/shovel-static): cấu hình file và những khác biệt so với dynamic.
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation): mô hình chuyển message nhiều cluster với policy/upstreams.
- [RabbitMQ — Distributed RabbitMQ](https://www.rabbitmq.com/docs/distributed): chọn cluster, federation và shovel theo topology/failure domains.
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): vhost, user tags và quyền read/write/configure ở từng endpoint.
- [RabbitMQ — TLS](https://www.rabbitmq.com/docs/ssl): xác minh CA/hostname và bảo mật kết nối.
- [RabbitMQ — AMQP URI Specification](https://www.rabbitmq.com/docs/uri-spec): encoding password, vhost và URI path.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): sự khác nhau giữa publish confirm và ACK consumer, redelivery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, unknown outcomes, duplicate deliveries.
- [RabbitMQ — Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference): quản lý runtime parameters và status.
- [RabbitMQ Java Client — API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): khai báo queue/exchange/binding, mandatory returns, publisher confirms và ACK.

> **Ghi nhớ:** **Shovel = consume nguồn + republish đích + ACK theo `ack-mode`**. Nó không phải cơ chế replication, không tự chuyển đổi schema và **không bảo đảm exactly-once**. Dành source queue riêng nếu cần giữ mọi event; ưu tiên `on-confirm`, kiểm thử routing đích, quản lý TLS/ACL hai phía và để **consumer đích idempotent** trước khi đưa vào production.
