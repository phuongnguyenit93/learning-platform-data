# Phương thức AMQP, frame và vòng trao đổi giữa client với broker

> **Chương:** Kiến trúc và giao thức  
> **Phạm vi:** RabbitMQ khi dùng **AMQP 0-9-1** qua TCP/TLS, đặc biệt với Java client (`com.rabbitmq:amqp-client`) hoặc Spring AMQP (`RabbitTemplate`, `@RabbitListener`). Bài giải thích **method của giao thức**, **frame trên wire**, **channel**, **connection**, **content header/body**, **heartbeat** và chuỗi trao đổi từ lúc bắt tay tới lúc xác nhận, xử lý và đóng kết nối.
>
> **Phân biệt ngay:** AMQP **0-9-1** và AMQP **1.0** là hai giao thức có mô hình frame, session/link và semantics khác nhau. Bài này nói về **AMQP 0-9-1**, không lấy mô hình link/delivery của AMQP 1.0 áp sang RabbitMQ Java client 5.x hoặc Spring RabbitTemplate.

## 1. Tình huống mở đầu: một lệnh `basicPublish` thực sự làm gì?

Một ứng dụng Java gọi:

```java
channel.basicPublish(
        "orders.events",
        "orders.created",
        true,
        properties,
        payload);
```

Có thể hình dung sai rằng đây là “một gói TCP chứa message” rồi RabbitMQ gửi “OK” ngay. Thực tế:

1. Ứng dụng trước đó đã **mở TCP socket**, có thể thiết lập TLS, hoàn thành **AMQP connection handshake** và mở **channel**.
2. Java client mã hóa **method `basic.publish`** thành **method frame** trên channel đó.
3. Vì `basic.publish` mang nội dung (content-bearing), client gửi tiếp **content header frame** chứa kích thước body và properties, rồi **một hoặc nhiều content body frames**.
4. Broker tiếp nhận các frames theo giao thức, định tuyến qua exchange/binding tới queue đích nếu có.
5. Bản thân `basic.publish` **không có** response `basic.publish-ok`. Nếu channel bật publisher confirms, broker gửi **`basic.ack`/`basic.nack`** cho publish sequence; nếu `mandatory=true` và không route được, broker gửi **`basic.return` cùng nội dung**.
6. Khi consumer nhận message, broker gửi **`basic.deliver` + content header + body** qua **channel của consumer**. Consumer xử lý, rồi có thể gửi **`basic.ack`** với delivery tag tương ứng.
7. **Publisher confirm** và **consumer acknowledgement** là hai tín hiệu ở **hai đầu khác nhau của pipeline**. Không tín hiệu nào tự chứng minh database nghiệp vụ đã commit.

Vì thế, để chẩn đoán một message “đã gửi nhưng không được xử lý”, phải xác định **frame/method nào đã đi qua ở đâu**, không chỉ xem một lời gọi Java đã trở về.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa method, class, frame, connection và channel của AMQP 0-9-1.
2. Vẽ cấu trúc một frame và đọc frame type, channel ID, payload size, frame-end.
3. Phân biệt method frames, content header frames, content body frames và heartbeat frames.
4. Mô tả chuỗi `Connection.Start → Start-Ok → Tune → Tune-Ok → Open → Open-Ok`.
5. Giải thích vì sao channel multiplexing khác TCP connection và vì sao delivery tag gắn với channel.
6. Mô tả khai báo exchange/queue/binding và các method `*-ok` tương ứng.
7. Diễn giải chuỗi publish/return/confirm, các trường hợp routable và unroutable.
8. Diễn giải basic.consume/deliver/ack/nack, prefetch, redelivery và flow control.
9. Phân biệt heartbeat, TCP keepalive, application health check và connection.blocked.
10. Đọc lỗi `channel.close` và `connection.close` không nhầm với TCP connection refused.
11. Ánh xạ Java Client/Spring AMQP APIs sang method frames.
12. Dùng trace/metrics/câu lệnh chẩn đoán có kiểm soát mà không tiết lộ payload hoặc secret.

## 2. Bốn lớp nhìn cùng một đường truyền

```mermaid
flowchart LR
    A["Java / Spring business code"] --> B["RabbitMQ Java Client"]
    B --> C["AMQP 0-9-1 methods + frames"]
    C --> D["TCP socket, optionally TLS"]
    D --> E["RabbitMQ broker"]
    E --> X["Exchange / routing"]
    X --> Q["Queue"]
    Q --> F["Consumer channel"]
    F --> G["Business transaction / ACK"]
```

| Lớp | Đối tượng nhìn thấy | Ví dụ |
| --- | --- | --- |
| **Ứng dụng** | Đơn hàng, message DTO, error handler | `orderService.create()`, `@RabbitListener` |
| **Client library** | ConnectionFactory, Connection, Channel, listener callback | `channel.basicPublish(...)` |
| **AMQP 0-9-1** | Class/method, content header/body, delivery tag, channel ID | `basic.publish`, `basic.ack`, `queue.declare-ok` |
| **TCP/TLS** | Byte stream, TCP sockets, TLS records | `host:5672`, `host:5671` |

Không có ánh xạ 1:1 bắt buộc giữa:

- Một method Java và một frame AMQP; Java API có thể kích hoạt nhiều method/frames hoặc xử lý asynchronous callbacks.
- Một message và một TCP packet; message lớn có thể được chia thành nhiều body frames, rồi TCP lại phân mảnh/tập hợp bytes theo MTU và socket buffers.
- Một frame AMQP và một TLS record; TLS có buffering/fragmentation riêng.
- Một consumer ACK và một publisher confirm; cả hai có thể mang tên `basic.ack` nhưng sử dụng **delivery tags và hướng truyền khác nhau**.

### Ngôn ngữ chính xác

- **Message**: payload + metadata/properties được publish và đưa đến queue/consumer.
- **Method**: lệnh hoặc tín hiệu của protocol, ví dụ `queue.declare`, `basic.publish`.
- **Frame**: đơn vị đóng gói AMQP vận chuyển trên TCP byte stream.
- **Channel**: phiên giao thức logic được multiplex trong một AMQP connection.
- **Connection**: phiên AMQP chạy qua một TCP socket, sau negotiation và authentication.
- **Exchange**: nơi broker nhận published message để route theo bindings.
- **Queue**: nơi broker giữ/giao message theo queue type và chính sách.
- **Delivery**: một lần broker giao message cho consumer; có thể lặp cho cùng logical message.

## 3. Phân biệt AMQP 0-9-1 với AMQP 1.0 và các protocol khác

| Công nghệ | Protocol wire | Mô hình cần nhớ |
| --- | --- | --- |
| RabbitMQ AMQP 0-9-1 Java Client (`amqp-client` 5.x) | AMQP **0-9-1** | Connection → channels; exchange/queue/binding; basic.* methods |
| Spring RabbitTemplate, Spring `@RabbitListener` thông dụng | AMQP **0-9-1** | Trên Java client, listener container quản lý channels/ACK |
| RabbitMQ AMQP 1.0 Java Client | AMQP **1.0** | Connection/session/link và settlement/transfer riêng |
| RabbitMQ Streams Java Client | **Stream protocol** | Stream, offsets, publish confirms và tracking khác |
| RabbitMQ MQTT/STOMP plugins | MQTT/STOMP | Frames/packets và QoS/ACK theo giao thức riêng |
| Management UI/API | HTTP/HTTPS | Quản trị/metrics, **không phải AMQP 0-9-1** |

Dù tất cả có thể cùng nối vào RabbitMQ broker, **không** lấy wire layout hoặc phương thức của AMQP 0-9-1 để giải mã AMQP 1.0/Streams/MQTT/STOMP.

**Phạm vi số liệu:** Các class IDs, method IDs và frame types trong bài thuộc AMQP 0-9-1 và extensions được RabbitMQ triển khai; khi dùng giao thức khác phải đọc tài liệu riêng.

## 4. Connection, channel, TCP: ba cấp khác nhau

```mermaid
flowchart TB
    APP[Application process] --> TCP["One TCP socket, optional TLS"]
    TCP --> CONN["One AMQP connection"]
    CONN --> CH1["Channel 1: publish"]
    CONN --> CH2["Channel 2: consume"]
    CONN --> CH3["Channel 3: admin / declare"]
    CH1 --> BROKER[RabbitMQ node]
    CH2 --> BROKER
    CH3 --> BROKER
```

Một **connection** AMQP 0-9-1 thường dùng một TCP connection. Bên trong, nhiều **channels** được đánh số và multiplex vào cùng byte stream.

### Vì sao không mở TCP socket cho từng message?

Mở TCP/TLS/auth cho từng publish tạo overhead lớn. Giữ connection sống, dùng channels hợp lý giúp giảm handshake, giảm số sockets và quản lý broker resources hiệu quả.

### Vì sao cũng không nhét mọi thao tác vào một channel dùng chung?

- Channels là protocol sessions có state, delivery tags và publisher confirm sequences riêng.
- Một lỗi `PRECONDITION_FAILED` thường đóng **channel**, không nhất thiết đóng TCP connection.
- Java client `Channel` **không nên được chia sẻ để publish đồng thời giữa threads**; interleaving của các publishing sequences có thể làm sai framing và gây lỗi giao thức.
- Listener container Spring AMQP quản lý channel lifecycles; không tự lấy một channel từ listener rồi chuyển sang thread khác để ACK.
- Số channels và connections vẫn tiêu thụ broker/client memory. Đừng tạo hàng chục nghìn channels vì “miễn phí hơn TCP”.

**Quy tắc:** dùng connection pooling/caching được framework hỗ trợ, channels theo workload/thread ownership phù hợp; đo thực tế channel count và broker limits.

## 5. Vì sao cần method ở cấp giao thức?

Một method xác định **hành động** hoặc **sự kiện** giữa client và broker. Trong AMQP 0-9-1, method thuộc một **class** giao thức, ví dụ `Connection`, `Channel`, `Exchange`, `Queue`, `Basic`.

| Method | Hướng thường gặp | Tác dụng |
| --- | --- | --- |
| `connection.start` | Broker → client | Chào và công bố mechanisms/locales |
| `connection.start-ok` | Client → broker | Chọn auth mechanism, response, locale |
| `connection.tune` / `tune-ok` | Broker → client / client → broker | Thỏa thuận channel/frame/heartbeat limits |
| `connection.open` / `open-ok` | Client → broker / broker → client | Mở virtual host |
| `channel.open` / `open-ok` | Client → broker / broker → client | Mở channel logic |
| `exchange.declare` / `declare-ok` | Client → broker / broker → client | Khai báo exchange |
| `queue.declare` / `declare-ok` | Client → broker / broker → client | Khai báo queue |
| `queue.bind` / `bind-ok` | Client → broker / broker → client | Gắn binding |
| `basic.qos` / `qos-ok` | Client → broker / broker → client | Thiết lập giới hạn prefetch |
| `basic.consume` / `consume-ok` | Client → broker / broker → client | Đăng ký consumer |
| `basic.publish` | Client → broker | Publish message tới exchange |
| `basic.deliver` | Broker → client | Giao delivery tới consumer |
| `basic.ack` | Cả hai hướng ở các ngữ cảnh khác nhau | Publisher confirm ACK **hoặc** consumer delivery ACK |
| `basic.nack` | Cả hai hướng khi được hỗ trợ | Publisher NACK hoặc consumer NACK |
| `basic.reject` | Client → broker | Reject một delivery |
| `basic.return` | Broker → publisher | Trả message unroutable khi mandatory |
| `channel.close` / `close-ok` | Hai chiều | Đóng channel |
| `connection.close` / `close-ok` | Hai chiều | Đóng AMQP connection |

**Method không phải JVM method.** Cú pháp Java `channel.basicPublish(...)` là lời gọi thư viện; `basic.publish` là thực thể được mã hóa trên wire theo protocol spec.

## 6. Class ID và method ID trong frame

AMQP 0-9-1 dùng **class ID** và **method ID** để định danh method trên wire. Ví dụ:

| Protocol class | Class ID (decimal) | Một số method ID tiêu biểu |
| --- | ---: | --- |
| Connection | 10 | `start=10`, `start-ok=11`, `tune=30`, `tune-ok=31`, `open=40`, `open-ok=41` |
| Channel | 20 | `open=10`, `open-ok=11`, `close=40`, `close-ok=41` |
| Exchange | 40 | `declare=10`, `declare-ok=11` |
| Queue | 50 | `declare=10`, `declare-ok=11`, `bind=20`, `bind-ok=21` |
| Basic | 60 | `qos=10`, `consume=20`, `publish=40`, `return=50`, `deliver=60`, `ack=80` |
| Tx | 90 | `select=10`, `commit=20`, `rollback=30` |
| Confirm (RabbitMQ extension) | 85 | `select=10`, `select-ok=11` |

Trong payload của **method frame**, hai octets đầu là class ID, hai octets tiếp theo là method ID (dùng network byte order), rồi tới method arguments.

```text
Method frame payload for basic.publish:
  class-id    = 60  (0x003c)
  method-id   = 40  (0x0028)
  arguments   = ticket, exchange, routing-key, mandatory, immediate...
```

**Không nhầm method ID với channel ID:** channel ID thuộc **frame header** và xác định phiên logic; class/method ID thuộc **method frame payload** và xác định loại hành động.

### Chú ý các extensions

RabbitMQ hỗ trợ `confirm.select` và `basic.nack` như những mở rộng AMQP 0-9-1 quan trọng. Trên các broker khác, cần kiểm tra capabilities. Field `immediate` trong `basic.publish` của AMQP 0-9-1 không được RabbitMQ hỗ trợ sử dụng như một tính năng ứng dụng; nên luôn dùng `immediate=false` qua Java API phù hợp.

## 7. Cấu trúc một frame AMQP 0-9-1

Một frame trên wire có header cố định 7 octets, phần payload tùy độ dài và một byte kết thúc:

```text
+----------+------------+-------------------+----------------------+-----------+
| Type     | Channel    | Size              | Payload              | Frame-end |
| 1 byte   | 2 bytes    | 4 bytes           | N bytes              | 1 byte    |
+----------+------------+-------------------+----------------------+-----------+
    0         1–2           3–6                  7…(7+N-1)          7+N

frame-end = 0xCE (206 decimal)
total bytes = 7 + N + 1 = N + 8
```

| Trường | Ý nghĩa |
| --- | --- |
| `type` | Loại frame: method, content header, content body hoặc heartbeat |
| `channel` | Channel number (16-bit), giúp multiplex nhiều sessions |
| `size` | Số **octets payload**, không bao gồm header 7 bytes và frame-end 1 byte |
| `payload` | Dữ liệu cụ thể của frame type |
| `frame-end` | Marker cố định `0xCE` |

**Big-endian/network byte order** được dùng cho những integer fields của wire protocol. Một frame AMQP có thể nằm trong nhiều TCP segments hoặc nhiều frames có thể cùng một TCP segment. Khi TLS bật, wire bytes bên ngoài còn là TLS records, nên không nhìn thấy AMQP fields bằng capture TCP plaintext thông thường.

### Ví dụ khung nhìn giả định

```text
type = 1                 # method frame
channel = 1              # app channel
size = 5                 # ví dụ minh họa, không phải basic.publish thực tế
payload = <method bytes>
frame-end = 0xCE
```

Không tự gán rằng `size=5` là độ dài thực của `basic.publish`; method có arguments và độ dài phụ thuộc exchange/routing-key.

## 8. Bốn frame types cần nhớ

| Type ID | Tên | Chức năng | Có thể chứa message body? |
| ---: | --- | --- | --- |
| **1** | Method frame | Ra lệnh/sự kiện giao thức, ví dụ `basic.publish` | **Không** chứa body payload của message |
| **2** | Content header frame | Class, body size, property flags/properties | **Không** chứa bytes body |
| **3** | Content body frame | Một đoạn bytes của message body | **Có** |
| **8** | Heartbeat frame | Giữ heartbeat/liveness của connection | Không |

**Một message có content** thường đi qua **ít nhất** method frame và content header frame; với body không rỗng thì có một hoặc nhiều body frames. Không phải mọi method đều mang content. `queue.declare` hoặc `basic.ack` thường chỉ cần một **method frame**.

### Khác biệt giữa “method” và “content”

- `basic.publish` cho broker biết publish vào exchange, dùng routing key, mandatory.
- Content header đi sau mô tả **body size** và metadata/properties (content-type, delivery-mode, headers…).
- Content body frames mang bytes của payload JSON/Protobuf/nhị phân.
- `basic.ack` là một method frame độc lập, **không có content header/body**.

## 9. Content header: những trường nào nằm ở đây?

Một AMQP 0-9-1 content header có thông tin:

```text
content class ID (e.g. Basic = 60)
weight (normally 0)
body size (64-bit unsigned integer)
property flags
properties present according to flags:
  content-type, content-encoding, headers, delivery-mode,
  priority, correlation-id, reply-to, expiration, message-id,
  timestamp, type, user-id, app-id, ...
```

**Properties không phải method arguments.** Ví dụ:

```text
Method basic.publish:
  exchange      = "orders.events"
  routing-key   = "orders.created"
  mandatory     = true

Content properties:
  delivery_mode = 2
  content_type  = "application/json"
  message_id    = "evt-a79..."
  headers       = {"schemaVersion": 1}

Content body:
  {"orderId":"ord-42","amount":120000}
```

### Những property hay nhầm

| Property | Mục đích | Giới hạn |
| --- | --- | --- |
| `delivery_mode=2` | Đánh dấu persistent message | Cần durable queue và confirms để đạt bảo đảm mong muốn; không thay HA/backup |
| `content_type` | Gợi ý cách giải mã body | Broker không tự hiểu business JSON schema |
| `message_id` | ID do ứng dụng đặt | RabbitMQ không tự dedup mọi message theo ID |
| `correlation_id` | Ghép request/reply hoặc trace | Không tự tạo transaction exactly-once |
| `reply_to` | Địa chỉ/queue trả lời | Cần reply consumer và timeout/correlation |
| `expiration` | TTL message, là chuỗi biểu diễn milliseconds theo protocol | Message có thể expire mà không được xử lý |
| `headers` | Metadata tùy ứng dụng hoặc middleware | Giới hạn kích thước/type; không bỏ secret vào headers |
| `priority` | Ưu tiên theo hỗ trợ của queue type/config | Không đảm bảo fairness tuyệt đối |

**Kích thước body header là số bytes** body, không phải số frame chunks. Một body có thể chia nhiều frames, nhưng header chỉ mô tả tổng kích thước.

## 10. Content body có thể chia thành nhiều frames

Giả sử ứng dụng publish body JSON/nhị phân 260 KiB. Negotiated `frame-max` có thể thấp hơn tổng message, nên client phải chia body thành nhiều content body frames.

```text
basic.publish METHOD [channel 3]
  ↓
CONTENT HEADER [channel 3, body size = 266,240 bytes]
  ↓
CONTENT BODY frame #1 [channel 3, chunk bytes]
  ↓
CONTENT BODY frame #2 [channel 3, chunk bytes]
  ↓
CONTENT BODY frame #3 [channel 3, remaining bytes]
```

Ví dụ **nếu** frame-max được đàm phán là **131072 bytes tính cả frame overhead 8 bytes**, một body frame sẽ có payload tối đa **131064 bytes** theo giới hạn đó. Với 266240 bytes, tối thiểu ba body frames. Đây là phép tính **minh họa**, giới hạn thực còn tùy negotiated settings và client/broker implementation.

### Ba hệ quả

1. **Một AMQP message khác một AMQP body frame**; body lớn được chia frame.
2. **Một body frame khác một TCP packet**, TCP có thể chia/gom bytes tùy network.
3. **Tăng frame-max không đồng nghĩa tăng throughput vô hạn**: còn network, disk, CPU, heap, serialization, queue type, confirms và broker memory alarms.

### Nội dung và điều phối trên cùng channel

AMQP 0-9-1 yêu cầu content frames theo đúng thứ tự của content-bearing method trên channel. Nếu nhiều threads cố publish đồng thời trên **một Java Channel** mà không bảo đảm serialization, interleaving có thể làm broker không xác định được body thuộc method nào, gây protocol error hoặc message corruption. Giải pháp là channel ownership theo thread hoặc cơ chế concurrency hỗ trợ của framework, **không phải tắt publisher confirms**.

## 11. Heartbeat frame: không phải business message

Heartbeat frames (type **8**) dùng để kiểm tra độ sống của **connection** khi đã đàm phán heartbeat. Frame heartbeat dùng **channel 0** và không mang content message.

```text
TCP connection established
    |
AMQP connection.tune / tune-ok agree heartbeat interval
    |
Normal AMQP frames flowing can count as activity
    |
When idle, client/broker exchange heartbeat frames
    |
No traffic for negotiated timeout window
    -> peer may conclude connection lost; close/recover
```

### Heartbeat giúp gì?

- Phát hiện kết nối mất khi TCP socket chưa báo lỗi nhanh.
- Giữ một số network proxies/LBs không đóng connection rỗi.
- Hỗ trợ client library phát hiện cần reconnect.

### Heartbeat không giúp gì?

- Không phát hiện một queue mất quorum khi AMQP connection còn sống.
- Không chứng minh publisher confirm hoặc consumer DB commit.
- Không thay TCP connect timeout, TLS handshake timeout hoặc HTTP health check.
- Không sửa firewall chặn TCP port trước khi bắt tay.
- Không phải lý do để đặt giá trị quá thấp và tạo false positive khi JVM GC pause/network congestion.

Trong RabbitMQ, heartbeat được thương lượng giữa client/server; cách chọn giá trị chịu ảnh hưởng client implementation và RabbitMQ version. **Không tự suy heartbeats luôn được gửi chính xác một lần mỗi giây**.

## 12. Đường đi chính của client: từ socket tới `connection.open-ok`

AMQP 0-9-1 kết nối bắt đầu bằng **protocol header 8 bytes**, trước các method frames:

```text
ASCII:  "AMQP" + 0x00 + 0x00 + 0x09 + 0x01
Hex:    41 4D 51 50 00 00 09 01
Meaning: AMQP protocol header for 0-9-1
```

Sau header, broker/client trao đổi:

```mermaid
sequenceDiagram
    participant C as AMQP client
    participant B as RabbitMQ broker
    C->>B: TCP connect (optionally TLS first)
    C->>B: Protocol header AMQP 0-9-1 (8 bytes)
    B-->>C: connection.start (mechanisms, server-properties)
    C->>B: connection.start-ok (auth mechanism, response, locale)
    B-->>C: connection.tune (channel-max, frame-max, heartbeat)
    C->>B: connection.tune-ok (negotiated limits)
    C->>B: connection.open (virtual-host)
    B-->>C: connection.open-ok
    Note over C,B: AMQP connection established, now channels can be opened
```

### Các bước cần hiểu

| Bước | Ý nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| TCP connect | Socket tới IP:port | DNS, `ECONNREFUSED`, timeout |
| Optional TLS | Kênh bảo mật trước AMQP | CA/SAN/cipher/protocol mismatch |
| AMQP protocol header | Chọn protocol version | Nhầm cổng HTTP/AMQP 1.0/stream |
| `connection.start` | Broker công bố auth mechanisms/server properties | Client không hiểu/không hỗ trợ auth |
| `connection.start-ok` | Client gửi auth response | User/pass/mechanism sai |
| `connection.tune`/`tune-ok` | Đàm phán limits/heartbeat | Values không tương thích |
| `connection.open` | Yêu cầu virtual host | Vhost không tồn tại/permission |
| `connection.open-ok` | Broker chấp nhận vhost | Kết nối AMQP sẵn để mở channels |

**Sự kiện nhận `connection.open-ok` mới chứng minh hoàn thành AMQP connection handshake**, không chứng minh exchange/queue nào tồn tại hoặc business flow sẵn sàng.


## 13. `channel 0` và ý nghĩa của các giới hạn được đàm phán

Trong AMQP 0-9-1, **connection-level methods** và heartbeat sử dụng **channel 0**. Các channel ứng dụng thường được đánh số **1, 2, 3…** trong phạm vi connection.

Trong `connection.tune`, broker công bố ba giá trị quan trọng:

| Tham số | Ý nghĩa | Hệ quả khi vận hành |
| --- | --- | --- |
| `channel-max` | Giới hạn số channel ID/độ rộng multiplex cho connection | Quá nhiều channels có thể chạm giới hạn hoặc tiêu thụ nhiều broker resources |
| `frame-max` | Kích thước frame AMQP tối đa được đàm phán | Body lớn phải tách thành nhiều content body frames |
| `heartbeat` | Chu kỳ/timeout heartbeat theo cơ chế protocol/client | Cần cân bằng phát hiện failure và false positives |

**`connection.tune-ok` là kết quả thương lượng**, không phải chỉ copy mọi giá trị của broker. Java client có thể đề xuất limits thông qua `ConnectionFactory` trước `newConnection()`.

### Channel-max không phải consumer prefetch

`channel-max` nói về số **channels** trong một connection; `basic.qos(prefetch-count)` nói về giới hạn số **deliveries chưa ACK** đối với consumer/channel theo cách RabbitMQ áp dụng. Hai tham số hoàn toàn khác.

### Frame-max không phải maximum message size

`frame-max` giới hạn từng **frame**; content body có thể đi qua nhiều frames. Broker có thể có **giới hạn message size** riêng, độc lập với frame-max. Tăng frame-max không giúp gửi message lớn vượt broker message-size limit.

### Heartbeat = 0 có nên dùng?

Một số configuration cho phép heartbeat 0 để vô hiệu hóa heartbeat theo quy tắc thương lượng, nhưng **không nên dùng để che vấn đề timeout hoặc network path**. Trong mạng có LB/proxy idle timeout, tắt heartbeat có thể làm mất cơ chế phát hiện lỗi nhanh.

## 14. Kết nối đã mở vẫn cần `channel.open`

Client có thể mở các channels logic sau `connection.open-ok`:

```mermaid
sequenceDiagram
    participant C as Java client
    participant B as RabbitMQ
    Note over C,B: Existing AMQP connection on TCP/TLS
    C->>B: channel.open (channel 1)
    B-->>C: channel.open-ok (channel 1)
    C->>B: channel.open (channel 2)
    B-->>C: channel.open-ok (channel 2)
    Note over C,B: Channel 1 publishes, channel 2 consumes
    C->>B: exchange.declare (channel 1)
    B-->>C: exchange.declare-ok (channel 1)
    C->>B: basic.consume (channel 2)
    B-->>C: basic.consume-ok (channel 2)
```

Mỗi frame có **channel ID**. Broker biết frame của `queue.declare` thuộc channel 1 và `basic.deliver` thuộc channel 2 ngay cả khi bytes của các frames được interleave trên cùng TCP socket.

### Phân loại lỗi theo phạm vi

- Sai queue declaration arguments có thể dẫn tới **channel.close** (ví dụ `PRECONDITION_FAILED`), nhưng connection còn sống và các channels khác có thể tiếp tục.
- Authentication hoặc virtual host error xảy ra ở **connection negotiation** có thể làm **connection không mở thành công**.
- Network/TLS failure làm socket đóng, kéo theo **mọi channels** bên trong connection mất.
- Nếu channel bị đóng, các consumer deliveries chưa ACK trên channel đó có thể được đưa ra để giao lại theo semantics/queue type.
- Java client automatic recovery có thể mở lại connection/channels và consumers nhưng **không “quay ngược thời gian”** cho các publish chưa được confirm. Application/outbox vẫn chịu trách nhiệm retry và idempotency.

## 15. Các loại method theo mô hình request–response và asynchronous

Không phải method nào cũng có response ngay lập tức:

| Kiểu trao đổi | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Synchronous request/ok** | `channel.open → open-ok` | Client đợi broker xác nhận channel |
| **Synchronous request/ok** | `queue.declare → declare-ok` | Broker phản hồi khai báo hoặc lỗi |
| **Synchronous request/ok** | `queue.bind → bind-ok` | Broker phản hồi binding |
| **Asynchronous command** | `basic.publish` | Không có method `basic.publish-ok` |
| **Asynchronous delivery** | `basic.deliver` | Broker đẩy message tới consumer |
| **Asynchronous acknowledge** | `basic.ack` | Một chiều, không có `basic.ack-ok` |
| **Asynchronous return** | `basic.return` | Broker trả unroutable message khi mandatory |
| **Protocol error** | `channel.close`/`connection.close` | Peer thông báo đóng với reply code/text |
| **Control/heartbeat** | Heartbeat frame | Không phải user business request |

Một số methods có cờ `no-wait` để không đợi `*-ok`; việc bỏ đợi response **không chứng minh operation thành công**. Nếu dùng no-wait mà khai báo sai, lỗi có thể xuất hiện dưới dạng **channel.close** bất đồng bộ.

### Không nhầm Java return value với broker confirmation

`channel.basicPublish(...)` thường trả về sau khi client library đã xử lý lời gọi/writes theo implementation; **không** có bảo đảm business message đã durably accepted chỉ vì method Java trả về không exception. Muốn biết broker acceptance theo protocol, dùng **publisher confirms**.

## 16. Exchange, queue, binding: chuỗi khai báo topology

Một application cần exchange `orders.events` (topic), queue `orders.created.q` (durable) và binding key `orders.created`.

```mermaid
sequenceDiagram
    participant C as Client on channel 1
    participant B as RabbitMQ broker
    C->>B: exchange.declare orders.events topic durable
    B-->>C: exchange.declare-ok
    C->>B: queue.declare orders.created.q durable
    B-->>C: queue.declare-ok
    C->>B: queue.bind orders.created.q to orders.events routing_key=orders.created
    B-->>C: queue.bind-ok
    Note over C,B: Topology created; this did not publish any business message
```

### Đặc điểm từng method

- `exchange.declare`: đặt tên exchange, type (`direct`/`topic`/`fanout`/`headers` hoặc plugin exchange), durability và flags.
- `queue.declare`: khai báo queue type, durable/exclusive/auto-delete và optional arguments.
- `queue.bind`: gắn queue với exchange theo routing key/arguments.
- `queue.unbind`: gỡ binding; **có thể làm message đi vào đường khác hoặc không route**.
- `exchange.delete` và `queue.delete`: thao tác **thay đổi/xóa topology**, cần ownership/data-safety gate.

### Idempotent declaration có giới hạn

Khai báo lặp **cùng tên và cùng các thuộc tính tương đương** thường được chấp nhận. Nhưng khai báo durable queue cũ thành non-durable, hoặc từ classic sang quorum bằng `queue.declare` với arguments khác có thể gây `PRECONDITION_FAILED`, broker đóng channel.

**Không purge/xóa queue có dữ liệu chỉ để “thử lại declaration”.** Kiểm tra topology hiện trạng, queue type, policies và phương án migration.

### Passive declaration

`queue.declare(passive=true)` kiểm tra queue đã tồn tại; không tạo mới. Khi queue thiếu, broker có thể đóng channel với `NOT_FOUND`. Đây là công cụ hữu ích cho canary nhưng có **side effect đóng channel** trong trường hợp lỗi, nên không nên chạy trên channel đang mang consumer deliveries quan trọng.

## 17. Một ví dụ gửi message hoàn chỉnh trên wire

Giả sử producer đã có connection, mở channel 1 và exchange/binding tồn tại:

```text
Client → Broker, Channel 1

FRAME type=1 (METHOD):
  class=Basic(60), method=Publish(40)
  exchange="orders.events"
  routing-key="orders.created"
  mandatory=true
  immediate=false

FRAME type=2 (CONTENT HEADER):
  content-class=Basic(60)
  body-size=27  # chỉ minh họa; cần khớp UTF-8 bytes thực tế
  properties:
    content-type="application/json"
    delivery-mode=2
    message-id="evt-101"

FRAME type=3 (CONTENT BODY):
  bytes="{... JSON payload ...}"  # độ dài phụ thuộc body thực

Broker:
  exchange routing → matching queues
  queues accept according to semantics
```

**Lưu ý độ dài:** Dòng `body-size=27` trong sơ đồ là ví dụ, không tương ứng với literal text `"{... JSON payload ...}"`. Trên wire thực, content header phải ghi **chính xác số bytes body** và body frames cộng lại đúng độ dài đó.

### Nếu broker không route được?

Với `mandatory=true` và không có queue destination hợp lệ, broker gửi:

```text
Broker → Client, same publisher channel:
  basic.return (reply-code, reply-text, exchange, routing-key)
  content header
  content body carrying returned message

If publisher confirms enabled:
  basic.ack or basic.nack for publish sequence as appropriate
```

Đừng nghĩ `basic.return` là consumer reject hay NACK. Return nói về **routing tới queue**, không nói consumer xử lý thành công hay thất bại.

## 18. `basic.publish` khác `basic.deliver` như thế nào?

```mermaid
flowchart LR
    P[Producer] -->|"basic.publish + header + body"| EX[Exchange]
    EX -->|"routing via bindings"| Q[(Queue)]
    Q -->|"basic.deliver + header + body"| C[Consumer]
    C -->|"basic.ack delivery-tag"| Q
    EX -.->|"basic.return + header + body when mandatory/unroutable"| P
```

| Thuộc tính | `basic.publish` | `basic.deliver` |
| --- | --- | --- |
| Ai gửi method frame? | Producer client | Broker |
| Ai nhận? | Broker exchange | Consumer client |
| Chỉ định exchange/routing-key? | Có | Broker gửi exchange/routing-key gốc trong delivery |
| Có content header/body? | Có | Có |
| Có delivery tag? | Publish không dùng consumer delivery tag | Có, tag scoped theo consumer channel |
| Có consumer tag? | Không | Có |
| Có `redelivered` flag? | Không | Có |
| Xác nhận? | Publisher confirms nếu bật | Consumer ACK/NACK nếu dùng manual ack |
| Ý nghĩa business? | Phát thông điệp | Giao một delivery, chưa phải DB commit |

Một message đã publish có thể route tới **nhiều queues**. Broker sẽ giao riêng tới consumers của từng queue, có **delivery tags khác nhau**. Vì thế không thể dùng publisher publish sequence hoặc consumer delivery tag làm **global business event ID**.

## 19. Publisher confirms: protocol extension giải quyết khoảng mù nào?

Without confirms, nếu connection mất sau `basic.publish`, producer không biết broker đã nhận/commit message chưa. RabbitMQ hỗ trợ publisher confirms:

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: confirm.select on channel 1
    B-->>P: confirm.select-ok
    P->>B: basic.publish #1 + header/body
    B->>Q: Route/accept under queue semantics
    B-->>P: basic.ack delivery-tag=1 (confirm)
    P->>B: basic.publish #2 + header/body
    B->>Q: Process #2
    B-->>P: basic.nack delivery-tag=2 (failure scenario)
```

Sau `confirm.select-ok`, mỗi publish trên **channel đó** có sequence number theo cơ chế confirms. Broker gửi `basic.ack` hoặc `basic.nack` với `delivery-tag` để producer map tới outstanding publishes. `multiple=true` có thể xác nhận **một dải** sequence numbers.

### Điều cần nhớ

- Sequence numbers dùng cho **publisher confirms trên channel xuất bản**, không phải business IDs.
- Broker có thể xác nhận **không đồng nhất với thứ tự publish** trong các tình huống xử lý nội bộ; producer phải map đúng sequence numbers và xử lý `multiple`.
- Confirm ACK chứng minh broker **đã chấp nhận publish** theo queue/routing/durability semantics, nhưng **không chứng minh consumer đã ACK hoặc DB commit**.
- Confirm NACK cho biết broker không thể xác nhận publish đó; application cần giữ event để retry.
- Timeout hoặc connection drop **không tự đồng nghĩa NACK**. Trạng thái là **IN_DOUBT**; retry cùng logical `messageId` với consumer idempotency.
- Kết hợp `mandatory=true` và `basic.return` để phát hiện unroutable; confirm ACK **có thể đi kèm return** cho message không route.

### Bẫy tên `basic.ack`

**Cùng tên method `basic.ack`, hai ngữ cảnh:**

1. Broker → publisher: xác nhận publish sequence **trên publisher confirm channel**.
2. Consumer → broker: xác nhận delivery **trên consumer channel**.

Hướng truyền, tag state và business meaning hoàn toàn khác. Khi đọc packet trace, luôn ghi **direction + channel ID + connection + tag**.

## 20. Mandatory return và thứ tự với publisher confirm

Với publisher confirms và mandatory flag trên channel, RabbitMQ sẽ gửi `basic.return` cho message unroutable rồi mới gửi confirm cho publish đó.

```mermaid
sequenceDiagram
    participant P as Publisher channel
    participant B as Broker
    P->>B: basic.publish mandatory=true
    P->>B: content header + body
    Note over B: No matching destination queue
    B-->>P: basic.return (NO_ROUTE) + header/body
    B-->>P: basic.ack (publish confirm sequence)
    Note over P: Publish confirmed but returned: routing failed
```

### Vì sao "confirm ACK" vẫn có thể là lỗi ứng dụng?

Broker có thể xử lý một publish attempt hợp lệ về mặt giao thức và xác nhận nó đã được xem xét, dù **không có queue nhận message**. Trong tình huống mandatory return, producer phải giữ business event pending/retry sau khi sửa topology.

| Tình huống | Return | Confirm | Cách hiểu |
| --- | --- | --- | --- |
| Exchange+binding route tới queue, broker xử lý bình thường | Không | ACK | Broker-level publish accepted; chưa biết consumer outcome |
| Không có matching queue, mandatory=true | Có | ACK có thể xảy ra | **Unroutable**, không đánh dấu business delivered |
| Broker không thể xử lý attempt | Tùy tình huống | NACK có thể xảy ra | Retry/error investigation |
| Connection mất trước khi confirm | Có thể chưa thấy | Không thấy | **IN_DOUBT** |
| Không có matching queue, mandatory=false | Không | ACK có thể xảy ra | Message có thể bị drop silently theo routing semantics |

**Khuyến nghị ứng dụng:** bật correlated publisher confirms + mandatory returns, có outbox và stable event ID; không thay thế bằng `Thread.sleep` rồi kiểm tra queue depth.

## 21. Consumer đăng ký qua `basic.consume`

Một consumer subscribe queue với `basic.consume`, broker xác nhận bằng `basic.consume-ok` (trừ trường hợp no-wait). Khi message sẵn và có credit, broker gửi asynchronous `basic.deliver`.

```mermaid
sequenceDiagram
    participant C as Consumer channel
    participant B as RabbitMQ
    C->>B: basic.qos(prefetch_count=10)
    B-->>C: basic.qos-ok
    C->>B: basic.consume(queue=orders.created.q, autoAck=false)
    B-->>C: basic.consume-ok (consumer-tag)
    B-->>C: basic.deliver(tag=1, redelivered=false)
    B-->>C: content header + body
    Note over C: Validate, execute DB transaction, COMMIT
    C->>B: basic.ack(delivery-tag=1, multiple=false)
    B-->>C: basic.deliver(tag=2,...)
    B-->>C: content header + body
    C->>B: basic.nack(tag=2, multiple=false, requeue=false)
```

### Consumer tag khác delivery tag

- **Consumer tag:** tên/ID đăng ký consumer trong channel; broker dùng để xác định consumer subscription.
- **Delivery tag:** số tăng theo **channel delivery scope** giúp client ACK/NACK đúng delivery.
- **Message ID:** business identifier trong properties; có thể do producer set và không bắt buộc unique theo broker.
- **Publisher sequence:** số của confirm publish trên publisher channel, tách khỏi consumer delivery tag.

Không lấy `deliveryTag=5` của channel 2 để ACK trên channel 4. Broker có thể đóng channel với `PRECONDITION_FAILED / unknown delivery tag`.

## 22. `basic.ack`, `basic.reject`, `basic.nack` của consumer

| Method | Fields quan trọng | Ý nghĩa |
| --- | --- | --- |
| `basic.ack` | `delivery-tag`, `multiple` | Xác nhận đã xử lý delivery; broker bỏ trạng thái unacked |
| `basic.reject` | `delivery-tag`, `requeue` | Reject **một** delivery |
| `basic.nack` (RabbitMQ extension) | `delivery-tag`, `multiple`, `requeue` | Negative acknowledge một delivery hoặc nhiều deliveries theo tag |
| `basic.recover` | `requeue` | Yêu cầu recover outstanding unacked deliveries theo semantics |

### `multiple` hoạt động thế nào?

- `multiple=false`: ACK/NACK một delivery tag.
- `multiple=true`: ACK/NACK những outstanding deliveries có tag **tối đa tới tag được chỉ định** trên **cùng channel**.
- Nếu nhiều worker threads cùng dùng một channel và gửi bulk ACK mà không quản lý các in-flight tasks, có thể vô tình ACK một delivery chưa xử lý xong.

### `requeue=false` có phải chắc chắn sang DLQ?

**Không.** Nếu queue có DLX phù hợp, message có thể được dead-letter; nếu không có hoặc routing DLX thất bại, message có thể bị discard. Dead-lettering durability/transfer guarantees còn tùy queue type, version và strategy. Không dùng `basicNack(tag,false,false)` như “một lệnh retry chắc chắn”.

### Manual ACK và at-least-once

Consumer nên ACK **sau khi commit local business transaction**. Nếu crash sau commit trước ACK, broker có thể redeliver; do đó ứng dụng cần inbox/idempotency để giữ **một logical business effect**, không hứa exactly-once physical delivery.

## 23. `basic.get` khác `basic.consume`

AMQP 0-9-1 có hai cách nhận:

| Phương thức | Tính chất | Khi nên dùng |
| --- | --- | --- |
| `basic.consume` | Broker đẩy deliveries bất đồng bộ khi có message/credit | Consumers xử lý liên tục; recommended phần lớn workloads |
| `basic.get` | Client hỏi một message, broker trả `basic.get-ok` + content hoặc `basic.get-empty` | Ad-hoc tools, thử nghiệm, một số diagnostic được phép |

`basic.get` poll liên tục có thể kém hiệu quả hơn push consumer và tạo CPU/network overhead. Trong Spring AMQP, `RabbitTemplate.receive` thường liên quan basic.get; trong listener containers, broker đẩy basic.deliver.

**Không dùng Management API “get messages” ở production như phương pháp peek vô hại**: ACK/requeue modes có tác dụng lên delivery state, thứ tự, TTL và message retention.

## 24. Prefetch: giới hạn những deliveries chưa ACK

`basic.qos(prefetch-count=N)` điều khiển lượng deliveries chưa được ACK mà broker có thể cấp cho consumer/channel theo semantics. RabbitMQ có khác biệt đáng chú ý so với cách hiểu channel-scoped thuần từ AMQP 0-9-1:

- Theo cách RabbitMQ áp dụng, `prefetch_count` thường được giới hạn **theo mỗi consumer mới trên channel** khi `global=false` (mặc định trong nhiều APIs).
- Nếu bật `global=true`, RabbitMQ áp dụng **giới hạn chung ở channel** theo cách triển khai của RabbitMQ.
- Khi có cả per-consumer và shared channel limits, broker có thể phải phối hợp để không vượt bất kỳ giới hạn nào, làm tăng overhead.
- Tùy RabbitMQ version/config, có thể có default consumer prefetch nếu client không chỉ định.
- Prefetch không thay concurrency count hoặc thread pool capacity trong application.

### Ví dụ

```text
Channel 2
  consumer A: prefetch=10, unacked=8
  consumer B: prefetch=10, unacked=10

In RabbitMQ per-consumer interpretation:
  A can receive roughly 2 additional deliveries
  B should wait for ACK before more deliveries

This is NOT the same as an unconditional total of 10
for the entire channel.
```

**Tối ưu:** chọn prefetch theo processing latency, payload size, downstream DB capacity, consumer fairness và desired throughput. Prefetch quá lớn giữ nhiều deliveries `unacked` và có thể tạo load/duplicate spike khi consumer chết.

## 25. `basic.cancel`, consumer cancellation và server-initiated events

Consumer không phải một thread blocking "đọc mãi" theo nghĩa protocol. Có các tín hiệu control:

- `basic.cancel`: client yêu cầu hủy consumer registration.
- `basic.cancel-ok`: broker trả lời yêu cầu hủy (theo semantics).
- RabbitMQ có thể gửi **server-initiated consumer cancellation notifications**, ví dụ khi queue bị xóa hoặc không còn khả dụng. Java client cần có handler phù hợp.
- `basic.recover` yêu cầu recover unacked deliveries; không phải một “khôi phục transaction DB”.
- Khi connection/channel đóng, unacked deliveries cần được xử lý theo queue semantics và có thể redeliver cho consumer khác.

### Spring AMQP abstraction

`@RabbitListener` không trực tiếp cho developer thấy mọi `basic.consume-ok`, `basic.deliver`, `basic.cancel`. Listener container quản lý:

- Tạo/reconnect connection và channel.
- Đăng ký consumers, prefetch, concurrency.
- Gọi listener method khi nhận delivery.
- ACK/NACK theo `AcknowledgeMode` và error handler.
- Khôi phục consumer nếu connection bị gián đoạn.

Điều đó không loại bỏ wire protocol. Khi listener không xử lý message, cần nhìn log container và RabbitMQ consumer state để biết lỗi đã xảy ra ở **connection**, **channel**, **subscription**, **delivery** hay **business handler**.


## 26. Lỗi channel và lỗi connection: phạm vi đóng khác nhau

AMQP 0-9-1 có các method `channel.close` và `connection.close` cùng reply code/text. Lỗi khi khai báo một queue có thể chỉ đóng **channel đó**, trong khi lỗi socket, TLS hoặc connection-level protocol khiến mọi channels cùng mất.

```mermaid
sequenceDiagram
    participant C as Client
    participant B as Broker
    C->>B: queue.declare with conflicting durable flag (channel 1)
    B-->>C: channel.close 406 PRECONDITION_FAILED
    C->>B: channel.close-ok
    Note over C,B: TCP connection may still be open
    C->>B: channel.open (new channel 2)
    B-->>C: channel.open-ok
```

| Lỗi | Gợi ý nguyên nhân | Phạm vi thường gặp |
| --- | --- | --- |
| `404 NOT_FOUND` | Passive declare/consume queue không tồn tại | Channel close |
| `403 ACCESS_REFUSED` | Thiếu quyền với vhost/queue/exchange | Channel hoặc connection tùy bước |
| `405 RESOURCE_LOCKED` | Exclusive queue thuộc connection khác | Channel close |
| `406 PRECONDITION_FAILED` | Queue arguments khác, unknown delivery tag | Channel close |
| `connection.close` | Protocol/auth/session error | Connection và mọi channels |
| TCP `ECONNREFUSED` | Đích không có listener/active reject | Trước AMQP handshake |
| `SSLHandshakeException` | CA/SAN/cipher/protocol | Trước AMQP methods |

**Không phải login error nào cũng xuất hiện một `connection.close` method quan sát được**: broker hoặc proxy có thể đóng socket trước/giữa handshake. Đọc cả log broker và exception chain.

Khi channel đóng, outstanding publisher confirms có thể **IN_DOUBT**, consumer subscriptions bị hủy và unacked deliveries có thể redeliver. Không tiếp tục gọi methods trên Channel đã closed. Nếu declaration vẫn sai, tạo channel mới rồi lặp câu lệnh không làm hệ thống khỏe.

## 27. Đóng sạch và mất TCP socket đột ngột

```mermaid
sequenceDiagram
    participant C as Client
    participant B as Broker
    C->>B: channel.close (channel 1)
    B-->>C: channel.close-ok
    C->>B: connection.close (channel 0)
    B-->>C: connection.close-ok
    Note over C,B: TCP socket closes gracefully
```

Ngược lại, khi process bị kill hoặc mạng đứt, **không bắt buộc có close/close-ok**:

```text
Process crash / TCP path failure
    -> broker eventually detects disconnect or heartbeat timeout
    -> unacked deliveries eligible for redelivery
    -> unconfirmed publishes may have IN_DOUBT outcomes
    -> client recovery can reopen channels and consumers
    -> app-level event IDs/outbox/inbox still required
```

Graceful protocol close cũng **không chứng minh** consumer đã commit transaction. Trước shutdown, producer xử lý pending confirms/outbox và consumer cần ACK-after-commit.

## 28. Connection blocked và backpressure

RabbitMQ có thể chủ động hạn chế publishers khi memory/disk resource alarm xảy ra. Extension `connection.blocked`/`connection.unblocked` và TCP flow control là những tín hiệu hữu ích.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as Broker
    P->>B: basic.publish frames
    Note over B: Disk/memory resource alarm
    B-->>P: connection.blocked(reason)
    Note over P,B: Backpressure; writes/confirm callbacks may stall
    Note over B: Pressure resolved
    B-->>P: connection.unblocked
```

- AMQP 0-9-1 định nghĩa `channel.flow`, nhưng RabbitMQ **không nên được giả định** điều khiển publishers bằng method đó; broker dùng connection blocking/TCP backpressure.
- `connection.blocked` **không phải** publisher `basic.nack`; còn outstanding confirms phải được theo dõi.
- `basic.qos` là consumer delivery credit/prefetch, **không phải** publish rate limiter.
- Khi publishers bị block, ưu tiên kiểm tra `rabbitmq-diagnostics alarms`, consumers/ACK rate, queue age, disk headroom và quorum.
- Không purge message hoặc tắt publisher confirms chỉ để biểu đồ throughput tăng; dùng outbox, bounded in-flight và backoff.

## 29. AMQP transactions khác publisher confirms và PostgreSQL transaction

AMQP 0-9-1 có `Tx` class với `tx.select`, `tx.commit`, `tx.rollback` và các `*-ok` methods. Nhưng:

```text
PostgreSQL BEGIN / COMMIT
    !=
AMQP tx.select / tx.commit
    !=
Publisher confirms
    !=
Consumer basic.ack
```

- AMQP transactions áp dụng trên **channel/protocol scope**, không tự điều phối PostgreSQL/HTTP.
- Publisher confirms và AMQP transaction mode không nên kích hoạt cùng nhau trên một channel; chúng là những cơ chế khác nhau.
- Dùng RabbitMQ transaction không tự giải quyết **dual-write gap** nếu DB commit thành công mà AMQP commit thất bại, hoặc ngược lại.
- Để xây nghiệp vụ reliable, dùng **transactional outbox + publisher confirms + idempotent consumer/inbox**, tùy requirements.

## 30. RPC qua request/reply: method frames vẫn là publish/deliver

Một request/reply pattern thực chất cũng publish/consume thông điệp:

```mermaid
sequenceDiagram
    participant R as Requester
    participant B as Broker
    participant W as RPC worker
    R->>B: basic.publish request (reply_to, correlation_id=K)
    B-->>W: basic.deliver request
    W->>B: basic.publish reply (correlation_id=K)
    W->>B: basic.ack request after business processing
    B-->>R: basic.deliver reply
    R->>B: basic.ack reply if manual ACK
```

`correlation_id` giúp requester ghép reply với request, `reply_to` chỉ đích reply. Không có "exactly-once RPC" tự động: worker có thể hoàn thành nhưng reply chậm/mất, client timeout rồi retry. Dùng server-side idempotency và timeouts được kiểm soát. Trong Spring AMQP, `RabbitTemplate.convertSendAndReceive(...)`/`AsyncRabbitTemplate` là abstractions; cần test implementation reply queue/direct reply-to theo version.

## 31. Giải mã một heartbeat frame và một method frame bằng hex

Heartbeat frame không payload, tổng cộng **8 bytes**:

```text
08 00 00 00 00 00 00 CE
|  |     |           |
|  |     |           +-- frame-end = 0xCE
|  |     +-------------- size = 0 bytes
|  +-------------------- channel = 0
+----------------------- type = 8 (heartbeat)
```

Method frame `channel.open` với `out-of-band` shortstr rỗng, trên channel **1**:

```text
01 00 01 00 00 00 05 00 14 00 0A 00 CE
|  |     |           |     |     |  |
|  |     |           |     |     |  +-- 0xCE frame-end
|  |     |           |     |     +----- empty shortstr, length=0
|  |     |           |     +----------- method-id=10 (Channel.Open)
|  |     |           +----------------- class-id=20 (Channel)
|  |     +----------------------------- payload-size=5
|  +----------------------------------- channel-id=1
+-------------------------------------- frame type=1
```

| Offset | Bytes | Nghĩa |
| --- | --- | --- |
| 0 | `01` | Method frame |
| 1–2 | `00 01` | Channel 1 |
| 3–6 | `00 00 00 05` | Payload dài 5 bytes |
| 7–8 | `00 14` | Class ID 20 |
| 9–10 | `00 0A` | Method ID 10 |
| 11 | `00` | Empty shortstr |
| 12 | `CE` | Frame-end |

**Toàn frame dài 13 bytes, payload dài 5 bytes.** Đây là framing của AMQP 0-9-1, không phải một TCP packet cố định 13 bytes.

## 32. Java client: từ API tới `connection.open`/`channel.open`

Ví dụ sử dụng `com.rabbitmq:amqp-client` (5.x), broker lab AMQPS và một vhost có quyền `configure`:

```java
package lab.amqp;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class AmqpMethodWalkthrough {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_LAB_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalArgumentException(
                "Provide secret-backed lab AMQPS URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(5_000);

        try (Connection connection =
                     factory.newConnection("amqp-methods-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "demo.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                "demo.events.q", true, false, false, null);
            channel.queueBind(
                "demo.events.q", "demo.events", "demo.created");

            System.out.println("Topology declared");
        }
    }

    private AmqpMethodWalkthrough() {}
}
```

| Java call | Protocol methods/steps |
| --- | --- |
| `factory.newConnection` | TCP/TLS, AMQP protocol header, `connection.start`, `tune`, `open` |
| `createChannel` | `channel.open → open-ok` |
| `exchangeDeclare` | `exchange.declare → declare-ok` |
| `queueDeclare` | `queue.declare → declare-ok` |
| `queueBind` | `queue.bind → bind-ok` |
| `channel.close` | `channel.close → close-ok` |
| `connection.close` | `connection.close → close-ok` |

**Bảo mật:** Đây là một lab riêng với CA/truststore đúng; `enableHostnameVerification` không tự tin CA. Production nên provision topology qua CI/Operator với identity riêng. Không dùng `guest` remote hoặc hardcode password.

## 33. Java publisher: confirms và mandatory returns

Ví dụ **một message** trên một publisher channel, exchange/binding đã được provision. Không chia channel này cho nhiều publishing threads.

```java
package lab.amqp;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ConfirmedPublisher {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_LAB_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalArgumentException("Missing lab AMQPS URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {

            channel.exchangeDeclarePassive("demo.events");
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(ret -> {
                returned.set(true);
                System.err.println(
                    "AMQP return code: " + ret.getReplyCode());
            });

            String eventId = UUID.randomUUID().toString();
            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                .getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .deliveryMode(2)
                    .messageId(eventId)
                    .build();

            channel.basicPublish(
                "demo.events", "demo.created",
                true, props, body);

            channel.waitForConfirmsOrDie(10_000);

            if (returned.get()) {
                throw new IllegalStateException("Unroutable message");
            }

            System.out.println("Broker confirm ACK; eventId=" + eventId);
            // Consumer business COMMIT is NOT proven by this line.
        }
    }

    private ConfirmedPublisher() {}
}
```

**Chú ý:** Đây là lab sequential/one-shot. Trong hệ thống xử lý nhiều events, cần ghép return/confirm theo correlation, map publish sequence đúng, dùng async confirms và bounded outstanding. Khi confirm timeout hoặc connection close, phải coi publish là **IN_DOUBT**; retry cùng logical `eventId` bằng outbox/idempotency.

### Method sequence

```text
confirm.select -> confirm.select-ok
basic.publish (method frame) -> content header -> body frame(s)
broker basic.return + returned content (if unroutable, mandatory)
broker basic.ack / basic.nack (publisher confirm)
```

Lời gọi `basicPublish` **không có `basic.publish-ok`**.

## 34. Java consumer: manual ACK theo delivery tag

Ví dụ cần queue `demo.events.q` đã có sẵn. `applyBusinessTransaction` chỉ là placeholder để diễn giải thứ tự; production bắt buộc có **transactional inbox/DB idempotency**.

```java
package lab.amqp;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class AckingConsumer {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_LAB_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalArgumentException("Missing lab AMQPS URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();

        try (Connection conn = factory.newConnection();
             Channel consumer = conn.createChannel()) {

            consumer.queueDeclarePassive("demo.events.q");
            consumer.basicQos(10);
            CountDownLatch processed = new CountDownLatch(1);

            DeliverCallback callback = (consumerTag, delivery) -> {
                long deliveryTag =
                    delivery.getEnvelope().getDeliveryTag();

                try {
                    String messageId =
                        delivery.getProperties().getMessageId();
                    applyBusinessTransaction(
                        messageId, delivery.getBody());
                    // This must be AFTER real DB COMMIT in production.
                    consumer.basicAck(deliveryTag, false);
                    processed.countDown();

                } catch (Exception error) {
                    // Lab only: reject without hot requeue.
                    // Requires verified DLX/DLQ in production.
                    consumer.basicNack(deliveryTag, false, false);
                }
            };

            String consumerTag = consumer.basicConsume(
                "demo.events.q",
                false, // AMQP autoAck=false
                callback,
                cancelledTag -> System.err.println(
                    "Consumer cancelled: " + cancelledTag)
            );

            processed.await(20, TimeUnit.SECONDS);
            consumer.basicCancel(consumerTag);
        }
    }

    private static void applyBusinessTransaction(
            String messageId, byte[] body) {
        if (messageId == null || body.length == 0) {
            throw new IllegalArgumentException("Invalid event");
        }
        // DEMO PLACEHOLDER: no DB write actually performed.
        // Real code: local transaction with inbox unique eventId.
    }

    private AckingConsumer() {}
}
```

### Những điều không được hiểu nhầm

- Code trên **chưa thật sự COMMIT DB**; chỉ dùng để hiểu frame/method flow. Thay placeholder bằng service transaction và inbox độc lập trước production.
- `deliveryTag` thuộc **consumer channel hiện tại**; không ACK qua channel khác hoặc ACK hai lần.
- `basicNack(tag,false,false)` không chắc đưa message vào DLQ nếu chưa có DLX/route và reliability strategy.
- Không truyền raw payload/secret vào logs.
- Consumer may receive redelivery sau crash; stable `messageId` và unique constraint là trọng tâm idempotency.
- `processed.await(...)` chỉ giữ process test sống, không phải lifecycle production.

## 35. So sánh hai `basic.ack` cùng tên

```java
// Producer channel: wait for broker confirmation.
publisher.confirmSelect();
publisher.basicPublish(
    "demo.events", "demo.created", true, props, body);
publisher.waitForConfirmsOrDie(10_000);

// Consumer channel: ACK received delivery after DB COMMIT.
long tag = delivery.getEnvelope().getDeliveryTag();
businessService.commitIdempotently(message);
consumer.basicAck(tag, false);
```

| | Publisher ACK | Consumer ACK |
| --- | --- | --- |
| Hướng frame | Broker → producer | Consumer → broker |
| Channel | Publish/confirm channel | Deliver/consumer channel |
| Delivery tag | Publish confirm sequence | Consumer delivery tag |
| Ý nghĩa | Broker chấp nhận publish | Delivery được consumer xác nhận |
| Không đồng nghĩa | Business processing success | Producer publication succeeded end-to-end |
| Crash window | Broker accept, client chưa thấy ACK | DB commit, consumer ACK chưa tới |
| Bảo vệ | Outbox + stable event ID | Inbox + unique event ID |

**Từ khóa:** `direction + channel + tag + business eventId`. Chỉ nhìn dòng log “basic.ack received” là chưa đủ để biết ACK thuộc nghiệp vụ nào.

## 36. Spring AMQP: mapping lên AMQP protocol

```mermaid
flowchart TB
    T[RabbitTemplate.convertAndSend] --> P[Channel.basicPublish]
    P --> PF[basic.publish + content header/body]
    C[CorrelationData/Confirm callback] --> PC[Broker basic.ack / basic.nack]
    R[Returns callback] --> PR[Broker basic.return + returned content]
    L["@RabbitListener"] --> D[basic.consume + basic.deliver]
    A[AcknowledgeMode.MANUAL] --> ACK[basic.ack / basic.nack]
    ADM[RabbitAdmin topology] --> TO[exchange.declare / queue.declare / queue.bind]
```

### Spring Boot 3.x lab configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: lab
    username: lab_user
    password: ${LAB_RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

Đây là **loopback lab plaintext**; production cần AMQPS/TLS, CA/hostname verification, secret manager, least privilege và version-specific Spring Boot property validation.

```java
@RabbitListener(queues = "orders.created.q", ackMode = "MANUAL")
public void onEvent(
        Message message, com.rabbitmq.client.Channel channel)
        throws java.io.IOException {

    long tag = message.getMessageProperties().getDeliveryTag();
    // Must return only after a REAL business database COMMIT.
    businessService.commitIdempotently(message);
    channel.basicAck(tag, false);
}
```

**Spring `AcknowledgeMode.AUTO` khác AMQP `autoAck=true`.** Spring AUTO thường ACK sau khi listener đồng bộ hoàn tất; Spring NONE tương ứng broker auto-ACK, còn MANUAL do application ACK. Nếu listener ủy quyền async task rồi return sớm, cần cấu hình async-aware listener phù hợp để tránh ACK sớm; test crash scenarios.

## 37. Bảng lỗi thường gặp: xác định tầng nào hỏng

| Log/triệu chứng | Tầng | Kiểm tra |
| --- | --- | --- |
| `UnknownHostException` | DNS | Resolver, Service hostname |
| `ConnectException: Connection refused` | TCP | Port/listener/LB/backend |
| `SSLHandshakeException` | TLS | Truststore/CA/SAN/cipher |
| `ACCESS_REFUSED` khi login | AMQP connection | User/pass/vhost/auth plugin |
| `channel.close 404` | AMQP channel | Queue/exchange chưa tồn tại |
| `PRECONDITION_FAILED` | AMQP channel | Queue args/type mismatch hoặc ACK tag sai |
| `AlreadyClosedException` | Channel/connection lifecycle | Tìm close reason gốc |
| RPC method continuation timeout | Method request/ok | Broker load, network, channel state |
| `basic.return` | Publish routing | Mandatory flag, exchange/bindings |
| Confirm timeout | Publish/queue | Quorum/disk alarms/network; IN_DOUBT |
| Heartbeat timeout | Existing connection | Idle proxy, network stall, GC pause |
| `connection.blocked` | Resource protection | Broker memory/disk alarm |
| Consumer cancellation | Subscription/queue lifecycle | Queue deleted, consumer recovery |
| Business side effect duplicate | Application | Inbox, ACK-after-commit, event ID |

Không chữa TCP refused bằng đổi AMQP password, không chữa `PRECONDITION_FAILED` bằng xóa/purge queue và không biến confirm timeout thành “chắc chắn chưa nhận”. Luôn ghi connection, channel, direction, timestamp và source để khoanh vùng.


## 38. Một vòng trao đổi end-to-end: request đến ACK

Xem một đơn hàng `OrderCreated` đi qua producer, broker và consumer:

```mermaid
sequenceDiagram
    participant P as Producer channel 1
    participant B as RabbitMQ
    participant Q as Queue orders.created.q
    participant C as Consumer channel 2
    participant DB as Order/inventory DB
    Note over P,B: TCP/TLS + connection handshake already done
    P->>B: channel.open (ch=1), confirm.select
    B-->>P: channel.open-ok, confirm.select-ok
    C->>B: channel.open (ch=2), basic.qos(10), basic.consume(autoAck=false)
    B-->>C: channel.open-ok, basic.qos-ok, consume-ok
    P->>B: basic.publish(exchange,key,mandatory)
    P->>B: Content header(properties, body-size)
    P->>B: Content body frame(s)
    B->>Q: Route and accept according to queue semantics
    B-->>P: basic.ack (publisher confirm tag=1)
    Q-->>C: basic.deliver (consumer delivery tag=1)
    Q-->>C: Content header + body frame(s)
    C->>DB: Idempotent business transaction + COMMIT
    DB-->>C: Commit success
    C->>B: basic.ack (consumer delivery tag=1)
    Note over P,C: Both ACKs share a method name, not a purpose
```

**Đọc sơ đồ:**

- `ch=1` và `ch=2` là **channel IDs**, có thể nằm trên cùng hay khác TCP connections.
- Publisher confirm `tag=1` và consumer delivery `tag=1` tình cờ bằng số nhau; chúng **không tham chiếu cùng protocol state**.
- Publish content và delivery content đều cần header/body vì body không nằm trong `basic.publish`/`basic.deliver` method frame.
- Broker có thể gửi publisher confirm **trước hoặc sau khi consumer đã bắt đầu nhận** tùy queue/consumer timing và queue semantics; sơ đồ chỉ là một happy-path illustration.
- Để chứng minh kết quả đơn hàng, kiểm tra **DB COMMIT**, không chỉ publisher hoặc consumer frame.

### Điều gì xảy ra nếu crash giữa các bước?

| Vị trí crash | Kết quả có thể | Bảo vệ ứng dụng |
| --- | --- | --- |
| Sau DB order commit nhưng trước publish | Broker chưa có message | Transactional outbox |
| Sau broker accept, trước producer thấy confirm | `IN_DOUBT`, retry có thể duplicate | Stable messageId, inbox |
| Sau broker confirm, trước consumer delivery | Message chờ queue nếu durable/retained đúng | Queue durability, monitoring, DR |
| Sau consumer delivery, trước DB commit | Unacked delivery có thể redeliver | Manual ACK, local transaction |
| Sau DB commit, trước consumer ACK | Redelivery, double application invocation | Inbox unique ID + idempotency |
| Sau consumer ACK | Broker delivery đã xong | Business ledger đã commit trước ACK |

**At-least-once delivery ≠ exactly-once physical delivery.** Phân biệt từng crash window giúp chọn đúng phương pháp.

## 39. Những điều Wireshark hoặc protocol trace có thể chứng minh

Khi quan sát traffic **AMQP plaintext trong lab có quyền**, có thể thấy:

- AMQP 0-9-1 protocol header.
- Connection/class methods và channel IDs.
- Method frame type 1, header type 2, body type 3, heartbeat type 8.
- `queue.declare-ok`, `basic.consume-ok`, `basic.deliver`, `basic.ack`.
- `basic.return` trong tình huống mandatory/unroutable.
- `channel.close` reply codes khi declaration sai.
- Độ lớn message body và số body frames.

### Giới hạn quan sát

| Quan sát | Kết luận được | Không chứng minh |
| --- | --- | --- |
| TCP SYN/SYN-ACK/ACK | TCP path mở | AMQP login hoặc routing |
| AMQP `connection.open-ok` | Broker chấp nhận vhost/connection | Queue/consumer healthy |
| `queue.declare-ok` | Declaration request accepted | Message đã đến queue |
| `basic.publish` frames | Client phát message attempt | Broker đã confirm |
| `basic.return` | Mandatory route không có queue đích | Consumer đã reject |
| Publisher `basic.ack` | Broker confirm publish attempt | Consumer DB COMMIT |
| `basic.deliver` | Broker đã giao delivery | Consumer đã xử lý |
| Consumer `basic.ack` | Client ACK delivery | Side effects local DB đúng |
| Heartbeat | Connection có traffic theo negotiated rules | Quorum queue có majority |
| `channel.close` | Protocol channel đã đóng | TCP socket cũng bắt buộc đóng |

### TLS và packet capture

- Với `amqps://...:5671`, frame AMQP được mã hóa bên trong TLS. Không giải mã được bằng cách chỉ xem TCP bytes trên network.
- Packet capture hoặc tracing ở proxy/broker có thể làm lộ **username/password, payload, headers, token và PII** nếu bật không kiểm soát.
- Chỉ thực hiện với approval, traffic synthetic, phạm vi/cửa sổ ngắn và chính sách redaction/retention.
- Không hướng dẫn giải mã traffic production bằng cách trích private keys hoặc lưu unencrypted payloads.
- **Ưu tiên** RabbitMQ metrics, logs, app correlation IDs và contract tests trước khi bật tracing sâu.

## 40. Các lệnh RabbitMQ chẩn đoán không cần đọc raw payload

Trong môi trường được cấp quyền, những lệnh read-only hữu ích:

```bash
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms
rabbitmqctl cluster_status

# Chỉ xem tên và trạng thái queue, không đọc message body.
rabbitmqctl list_queues -p lab \
  name type messages_ready messages_unacknowledged consumers

# Chẩn đoán channels và connections, kiểm tra fields phù hợp release.
rabbitmqctl list_connections
rabbitmqctl list_channels

# Plugin list và feature flags, nếu phù hợp:
rabbitmq-plugins list -e
rabbitmqctl list_feature_flags
```

**Read-only không có nghĩa zero-cost.** Trên cluster lớn, liệt kê mọi connections/channels hoặc scrape high-cardinality per-object metrics có overhead. Giới hạn tần suất, scope và quyền.

### Trường hợp cần thông tin giao thức từ logs

Một log có:

```text
channel error:
  class_id=50, method_id=10
  reply_code=406 PRECONDITION_FAILED
```

Có thể suy:

- Class 50 = Queue.
- Method 10 = Declare.
- Lỗi xảy ra ở `queue.declare`.
- Channel bị đóng, cần tìm mismatch queue properties/arguments.

**Không nhầm lớp 50 với TCP port 50**; class ID là namespace của **AMQP method**.

## 41. Bảo mật ở mỗi lớp protocol

| Lớp | Rủi ro | Biện pháp |
| --- | --- | --- |
| TCP network | Port 5672/15672 bị mở quá rộng | Private networking, firewall/NetworkPolicy |
| TLS | CA/SAN/cipher mismatch; plaintext credential lộ | AMQPS/TLS, CA trust, hostname verification |
| Connection auth | User/password/PAM/OAuth/cert sai | Scoped identity, secrets rotation |
| Vhost permissions | Producer/consumer có quyền vượt nhu cầu | Least privilege, isolate vhosts |
| Channel methods | App tự delete/purge topology hoặc declare sai | Separate provisioner, controlled ACL |
| Content header | PII/token nằm trong properties/headers | Schema validation và redaction |
| Content body | Payload nhạy cảm được trace/log | Encryption in transit, minimum retention, controlled logging |
| Publish routing | Message vào sai queue/vhost | Mandatory returns, ownership/contract tests |
| Consumer ACK | ACK trước business commit gây mất nghiệp vụ | Idempotent inbox, ACK after COMMIT |
| Management API | Admin HTTP port không liên quan AMQP data plane | TLS, RBAC, private exposure, audit |

### SASL PLAIN và TLS

Ở AMQP 0-9-1, authentication có thể dùng cơ chế `PLAIN` trong `connection.start-ok`. Cơ chế này **không tự mã hóa credentials**; **TLS là lớp bảo vệ dữ liệu khi truyền**. Đừng capture/unredact auth frames ở môi trường thật. Không coi xác thực AMQP tương đương Erlang cookie (dành cho node/CLI distribution).

### Ports không nên nhầm

| Port thường gặp | Chức năng |
| ---: | --- |
| 5672/TCP | AMQP 0-9-1 plaintext nếu bật |
| 5671/TCP | AMQP over TLS nếu cấu hình |
| 15672/TCP | Management UI/API HTTP, **không phải AMQP** |
| 15671/TCP | Management HTTPS nếu cấu hình |
| 15692/TCP | Prometheus metrics plugin HTTP |
| 4369/25672/TCP | Erlang distribution/cluster/CLI, **không phải Java AMQP client** |

Port numbers có thể đổi qua config/proxy. Cần đọc **effective listeners** bằng `rabbitmq-diagnostics listeners`.

## 42. Performance: nhìn từ frames tới broker và business SLO

Mỗi message có protocol overhead. Message nhỏ tạo nhiều method/header/body frames so với bytes payload; message lớn cần nhiều body frames và tăng memory/network pressure.

### Các knobs cần phân biệt

| Knob | Ảnh hưởng | Không nên suy |
| --- | --- | --- |
| `frame-max` | Kích thước mỗi AMQP frame | Tăng không tự tăng throughput |
| `channel-max` | Số channels trong connection | Không bằng consumer prefetch |
| Heartbeat | Phát hiện connection không alive | Không đo business health |
| Prefetch | In-flight deliveries chưa ACK | Không giới hạn producer publish rate |
| Concurrent consumers | Processing parallelism | Scale vô hạn có thể quá tải DB |
| Publisher confirms | Publisher knows broker acceptance outcome | Confirm ACK không phải consumer ACK |
| Batching / outstanding confirms | Amortize round trips, tăng throughput | Không được để in-flight vô hạn |
| TCP buffers / TLS | Network throughput/latency | Không chữa queue thiếu quorum |
| Queue type/replication | Storage/consensus overhead | Durable classic không tự HA |
| TTL/max-length | Retention/capacity | Có thể drop dữ liệu hợp lệ |

### Ước lượng số body frames

```text
body_bytes = 400,000
negotiated_frame_max = 131,072 bytes total
per_body_frame_payload_capacity ≈ 131,064 bytes
minimum_body_frames = ceil(400000 / 131064) = 4

Total protocol frames per content-bearing publish:
  1 basic.publish METHOD frame
  1 CONTENT HEADER frame
  4 CONTENT BODY frames
= 6 AMQP frames
```

Điều kiện minh họa: không có các protocol constraints khác khiến chunk nhỏ hơn; giá trị negotiated `frame-max` phải được kiểm tra trong runtime. TCP segments/TLS records **không** nhất thiết bằng 6.

### Tại sao không đo chỉ bằng frame count?

Lượng I/O còn gồm exchange routing, queue storage, persistence/replication, disk flush, confirms, ACKs, consumer processing và downstream transactions. Một bài benchmark có ích nên báo:

- Payload size distribution và message body size.
- Durable/classic/quorum/stream queue type và members.
- Publisher concurrent channels/in-flight confirms.
- Consumer count, prefetch, ACK mode, processing time.
- TLS, CPU, memory, disk and network headroom.
- Throughput và p95/p99 publish-confirm latency.
- Oldest unprocessed event age và business commit SLO.

## 43. Lab chuẩn bị: quan sát frame và method ở một vhost disposable

**Chỉ dùng RabbitMQ lab/staging riêng**, có quyền cấu hình, synthetic payload và không có thông tin cá nhân. Có thể chạy RabbitMQ trong Docker trên localhost hoặc một broker dev đã được cấp. Không truy cập/purge/extract payload của production queue.

### Chuẩn bị

1. RabbitMQ đang chạy với listener AMQP 5672 plaintext **chỉ bind localhost ở lab**, hoặc AMQPS 5671 với CA đã cấu hình.
2. Vhost `lab` có user `lab_user` đủ quyền thao tác trên `demo.*`.
3. Java 17+ với thư viện `com.rabbitmq:amqp-client` 5.x được version pin.
4. Hai terminals cho publisher và consumer.
5. RabbitMQ Management UI để xem queue/channel metrics.
6. Log ở INFO/DEBUG scoped, không in credentials/payload sensitive.
7. Nếu muốn xem raw frame bytes: capture chỉ trên loopback lab plaintext, tắt ngay sau bài test.

### Kiểm tra môi trường

```bash
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms
rabbitmqctl list_vhosts

# Nếu đã provision lab queue:
rabbitmqctl list_queues -p lab \
  name messages_ready messages_unacknowledged consumers
```

Không dùng `rabbitmqctl reset`, `purge_queue` hoặc delete vhost để "reset bài" nếu còn dữ liệu khác. Chỉ sử dụng queue disposable được tạo riêng cho lab với ownership rõ.

## 44. Lab A — nhận diện connection/channel handshake

### Các bước

1. Tạo TCP connection tới đúng AMQP endpoint qua Java `ConnectionFactory`.
2. Ghi lại connection name, vhost và negotiated heartbeat/frame/channel settings nếu library diagnostics cho phép.
3. Tạo channel và dùng `exchangeDeclare`/`queueDeclare`/`queueBind` trong vhost lab.
4. Quan sát broker metrics/logs, không cần đọc message body.
5. Nếu dùng protocol trace được phép, xác định chuỗi:
   - Protocol header `AMQP 0-9-1`.
   - `connection.start/start-ok`.
   - `connection.tune/tune-ok`.
   - `connection.open/open-ok`.
   - `channel.open/open-ok`.
   - `exchange.declare/declare-ok`.
   - `queue.declare/declare-ok`.
   - `queue.bind/bind-ok`.
6. Đóng channel/connection theo thứ tự và ghi `close/close-ok` khi có trace.

### Câu hỏi nghiệm thu

- Có bao nhiêu TCP connections và bao nhiêu AMQP channels?
- Các frames của connection methods dùng channel nào?
- Exchange declaration có body content frame không?
- `connection.open-ok` chứng minh những gì, còn chưa chứng minh gì?
- Vì sao khai báo queue không cần gửi `basic.publish`?

**PASS:** giải thích đúng thứ tự frame/method và sự khác nhau giữa connection và channel.

## 45. Lab B — publish/return/confirm và body frames

### Test B1: routing đúng

1. Provision `demo.events` topic exchange, `demo.events.q` và binding `demo.created`.
2. Bật publisher confirms trên một publisher channel.
3. Publish JSON message có `mandatory=true` và `messageId` stable.
4. Quan sát `basic.publish` method, content header, body frame(s).
5. Đợi publisher confirm ACK.
6. Nếu có consumer, chờ consumer ACK sau xử lý; đó là **giai đoạn riêng**.

**PASS:** confirm ACK, không mandatory return; consumer có thể nhận message. Không kết luận business success chỉ từ confirm.

### Test B2: routing không có queue phù hợp

1. Trong lab, publish routing key `demo.unbound` không có binding.
2. Vẫn dùng `mandatory=true`.
3. Quan sát `basic.return` và returned content trước publisher confirm.
4. Kiểm tra publisher **không** đánh dấu event thành công chỉ vì confirm ACK.
5. Sửa routing hoặc dùng key `demo.created` rồi retry **cùng logical eventId**.

**PASS:** phân biệt `returned`, `confirmed` và `processed`.

### Test B3: body lớn

1. Tạo synthetic body trên 256 KiB, **nằm trong giới hạn broker**.
2. Ghi negotiated frame-max.
3. Quan sát có nhiều content body frames nếu body lớn hơn frame payload capacity.
4. Xác nhận tổng bytes body frames bằng `body-size` trong content header.
5. So sánh số AMQP frames với số TCP segments nếu capture được phép.

**PASS:** không nhầm một message với một frame hoặc một TCP packet.

## 46. Lab C — consume, ACK, redelivery và prefetch

### Test C1: manual ACK

1. Tạo consumer `autoAck=false`, `prefetch=2`.
2. Gửi năm synthetic messages vào queue test.
3. Giữ processing của hai deliveries đầu chậm có kiểm soát, quan sát `messages_unacknowledged`.
4. ACK một delivery, theo dõi broker giao delivery tiếp theo.
5. Ghi consumer tag, delivery tag và business message ID **khác nhau như thế nào**.

**PASS:** số unacked được giới hạn theo prefetch trong điều kiện lab, ACK giải phóng credit.

### Test C2: crash trước ACK

1. Với một event synthetic, giả lập consumer process bị kill **sau business COMMIT** nhưng trước ACK.
2. Khởi động consumer có inbox unique event ID.
3. Quan sát redelivery và cùng `messageId`.
4. Xác nhận DB effect chỉ một lần và consumer ACK duplicate.

**PASS:** nhiều delivery attempts, một logical business effect.

### Test C3: ACK sai channel

Không cần cố gửi ACK sai trên production. Trong lab disposable, nếu thử `basicAck` trên channel không sở hữu delivery tag, broker có thể đóng channel với `PRECONDITION_FAILED`. Chứng minh bằng trace/log và giải thích vì sao phải dùng channel gắn với callback.

**PASS:** xác định channel-level protocol error, không quy thành broker mất TCP socket.

## 47. Lab D — lỗi protocol, heartbeat và broker readiness

### Test D1: wrong declaration

Trong queue test đã có durable, thử declare cùng tên với non-durable hoặc arguments khác (chỉ trong vhost disposable). Quan sát `channel.close 406 PRECONDITION_FAILED`. Tạo **channel mới** để tiếp tục, nhưng **không** purge queue để làm declaration cũ "đúng".

### Test D2: wrong port

- Gửi AMQP 0-9-1 tới 15672 (Management HTTP) hoặc TLS client tới plaintext 5672 trong lab để quan sát lỗi handshake/protocol.
- Phân biệt TCP connect thành công nhưng AMQP negotiation không hoàn tất.
- Không dùng `curl` tới 5672 như một AMQP test.

### Test D3: heartbeat timeout

Chỉ trên lab, mô phỏng đứt network/stop broker có kiểm soát. Quan sát connection recovery, heartbeat detection và outstanding confirms. Không tuyên bố mọi timeout có thể suy ra message mất; dùng outbox/`IN_DOUBT`.

### Test D4: resource alarm concept

Ưu tiên mô phỏng logic bằng test harness/config riêng thay vì cố làm đầy disk của laptop. Xác minh rằng `connection.blocked`/`unblocked` (nếu có) khác publisher `basic.nack` và consumer ACK; nêu điều kiện để kiểm tra disk/memory alarms bằng metrics.

**PASS:** xác định đúng lỗi nằm ở DNS/TCP/TLS/connection/channel/queue/business, không dùng những thao tác xóa/reset làm cách chữa mặc định.

## 48. Ma trận kết quả của lab

| Test | Protocol evidence | Application evidence | Tiêu chí PASS |
| --- | --- | --- | --- |
| Connection handshake | `start/start-ok/tune/open` | Java Connection created | Vhost chấp nhận, auth đúng |
| Channel open | `channel.open-ok` | Channel usable | Không nhầm TCP socket |
| Topology declare | `declare-ok`/`bind-ok` | Queue/binding hiện hữu | Không có conflicting arguments |
| Publish correct route | `basic.publish` + header/body; confirm ACK | Event pending consumer | Không có mandatory return |
| Unroutable publish | `basic.return` + content | Routing error recorded | Không mark delivered |
| Large payload | Header body-size + multiple body frames | Body reassembled correctly | Correct bytes |
| Consumer registration | `consume-ok` | Consumer active | Queue subscription established |
| Manual ACK | `basic.deliver` + `basic.ack` | Business commit before ACK | No ACK-before-commit |
| Crash after commit | Redelivery after channel close | Inbox duplicate no-op | One logical effect |
| Queue declare mismatch | `channel.close 406` | Channel replaced after fix | No purge |
| Heartbeat/network loss | Timeout/close/reconnect | Outbox IN_DOUBT handling | No loss claims without evidence |
| Broker pressure | Blocked/slow flow | Pending confirms monitored | No infinite retries |

**Lưu ý:** Một số protocol events không hiện đầy đủ trên Management UI. Cần kết hợp Java instrumentation, broker logs, metrics và synthetic tests; không giả định UI tự hiển thị toàn bộ wire frames.

## 49. Checklist thiết kế và troubleshooting production

- [ ] Protocol đúng **AMQP 0-9-1**, không nhầm AMQP 1.0/Streams.
- [ ] Host/port/vhost/TLS CA/SAN được kiểm tra trong runtime.
- [ ] AMQP protocol header + connection negotiation thành công.
- [ ] Channels được tái sử dụng hợp lý, không shared unsafe giữa publishing threads.
- [ ] Queue/exchange/binding declarative topology có một owner, arguments tương thích.
- [ ] Basic properties không chứa secrets hoặc PII trong logs/traces.
- [ ] Publisher confirms enabled, handles ACK/NACK and IN_DOUBT.
- [ ] Mandatory returns được xử lý cho unroutable publishes.
- [ ] Consumer ACK/NACK dùng đúng channel và delivery tags.
- [ ] Business DB COMMIT **trước** ACK, idempotency/unique event ID được kiểm thử.
- [ ] Prefetch/concurrency phù hợp downstream capacity và failure recovery.
- [ ] Heartbeat/idle LB timeout phù hợp, không tắt kiểm soát tùy tiện.
- [ ] Broker alarms, quorum queues, confirm latency, ready/unacked/ACK rate được giám sát.
- [ ] Không tự purge/delete queue hoặc reset node để sửa lỗi frame/channel.
- [ ] Client library/Spring AMQP versions được kiểm chứng với RabbitMQ target release.
- [ ] Tracing/capture ở production chỉ khi có authorization và redaction plan.
- [ ] Incident closure dựa vào business SLO, event reconciliation, không chỉ port open.

## 50. Những sai lầm phổ biến

| Sai lầm | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Một publish = một TCP packet” | TCP là byte stream | Publish gồm method/header/body frames |
| “Một message = một body frame” | Body lớn được split | Header ghi tổng body-size |
| “Method ID là channel ID” | Hai namespace khác nhau | Channel trong frame header; class/method trong payload |
| “Publisher `basicPublish` trả về = broker ACK” | Không có publish-ok | Cần confirms |
| “Confirm ACK = consumer xử lý” | Broker và consumer khác tầng | Cần business COMMIT và ACK |
| “Returned message là consumer NACK” | Return do routing | Kiểm tra binding/mandatory |
| “Confirm ACK không thể đi cùng return” | Unroutable có thể confirm | Đánh giá cả return và confirm |
| “Delivery tag là event ID” | Scope theo channel | Stable messageId do app định nghĩa |
| “Có thể ACK trên channel khác” | Tag/channel state cục bộ | ACK từ channel sở hữu delivery |
| “Auto ACK tránh mất message” | ACK sớm có thể mất task | Manual/Spring AUTO after COMMIT |
| “NACK(false) bảo đảm vào DLQ” | Phụ thuộc DLX/topology/strategy | Verify routing/durability |
| “Prefetch là channel-max” | Kiểm soát khác nhau | Consumer credit vs channel count |
| “Heartbeat chứng minh queue healthy” | Chỉ connection liveness | Quorum/confirm/business SLO riêng |
| “Tăng frame-max nghĩa message limit tăng” | Frame != message | Broker size/capacity policies riêng |
| “channel.close = cả TCP connection chết” | Channel scope có thể độc lập | Kiểm tra close reason/scope |
| “Mở channel mới sửa được queue args sai” | Root cause còn | Sửa topology/migrate |
| “RabbitMQ AMQP 1.0 giống AMQP 0-9-1” | Wire/protocol models khác | Chọn đúng client |
| “Spring AUTO = AMQP autoAck=true” | Spring container ACK khác | Phân biệt AUTO và NONE |
| “Đóng TCP êm = không có event in-doubt” | Confirms vẫn có thể pending | Outbox/reconciliation |
| “Thấy frame trong Wireshark tức là production trace an toàn” | Có thể lộ credentials/payload | Lab synthetic, redaction, approval |

## 51. Câu hỏi tự kiểm tra

1. Vì sao lời gọi Java `basicPublish` không tương đương một packet TCP?
2. Những thành phần cố định nào có trong AMQP 0-9-1 frame?
3. Frame-end luôn có giá trị hex nào?
4. Method frame khác content header frame ở điểm nào?
5. Content body của message lớn bị chia như thế nào?
6. Content header ghi body size theo đơn vị nào?
7. Vì sao `delivery_mode` nằm ở properties thay vì method `basic.publish`?
8. Frame types 1, 2, 3, 8 tương ứng loại nào?
9. Frame heartbeat thường dùng channel nào?
10. AMQP 0-9-1 protocol header có tám bytes nào?
11. Chuỗi `Connection.Start → Start-Ok → Tune → Tune-Ok → Open → Open-Ok` làm gì?
12. Khi nào mới được mở channel ứng dụng?
13. Channel-max khác prefetch-count thế nào?
14. Frame-max khác maximum message size thế nào?
15. Vì sao có thể dùng nhiều channels trong một TCP connection?
16. Vì sao không nên publish concurrent trên một Java Channel dùng chung?
17. Class ID 60 và method ID 40 đại diện điều gì?
18. Channel ID nằm ở phần nào của frame?
19. `queue.declare-ok` có phải bằng chứng message đã route không?
20. `basic.publish` có response `basic.publish-ok` không?
21. Publisher confirms được bật bằng method nào?
22. Publisher confirm `delivery-tag` gắn với scope nào?
23. `basic.return` xảy ra trong tình huống nào?
24. Vì sao confirm ACK có thể đi kèm mandatory return?
25. Khi confirm timeout, producer biết chắc broker chưa nhận message không?
26. `basic.consume-ok` là tín hiệu gì?
27. `basic.deliver` thường mang những fields nào?
28. Consumer tag và delivery tag khác nhau như thế nào?
29. `basic.ack` của publisher và consumer khác gì về hướng truyền?
30. `multiple=true` ở consumer ACK có rủi ro gì?
31. `basic.reject` khác `basic.nack` ở đâu?
32. `basic.nack(requeue=false)` có đảm bảo durable DLQ copy không?
33. `basic.get` và `basic.consume` dùng vào các tình huống nào?
34. RabbitMQ xử lý `basic.qos(global=false)` theo consumer như thế nào?
35. `channel.close 406` thường liên quan lỗi gì?
36. Nếu channel đóng, TCP connection có bắt buộc đóng không?
37. Khi connection rớt, outstanding confirms phải phân loại thế nào?
38. `connection.blocked` khác publisher NACK ra sao?
39. Vì sao AMQP transaction không bảo đảm atomic với PostgreSQL?
40. `reply_to` và `correlation_id` đóng vai trò gì trong RPC?
41. Vì sao heartbeat không phải application health probe?
42. Wireshark trên AMQPS/TLS có thấy raw AMQP payload ngay không?
43. Vì sao capture AMQP plaintext có rủi ro bảo mật?
44. Spring `AcknowledgeMode.AUTO` khác AMQP autoAck ra sao?
45. Những signals nào chứng minh end-to-end business processing đã hoàn tất?

## 52. Ghi nhớ

**AMQP 0-9-1 là giao thức hướng method và frame, được multiplex qua channels trong một connection TCP/TLS.** Một business message không đơn giản là một “gói tin”: phương thức `basic.publish` được gửi trong method frame, content header mô tả properties/body-size, content body được truyền trong một hoặc nhiều body frames. Khi broker giao tới consumer, cấu trúc tương tự bắt đầu bằng `basic.deliver`.

Bắt tay cơ bản: **TCP → TLS (nếu cấu hình) → protocol header → `connection.start/start-ok` → `connection.tune/tune-ok` → `connection.open/open-ok` → `channel.open/open-ok`**. Sau đó mới khai báo topology, publish và consume. `channel-max`, `frame-max` và `heartbeat` có ý nghĩa riêng; không nhầm channels, frames, messages hoặc TCP packets.

Các điểm đáng nhớ nhất:

- **Không có `basic.publish-ok`**; sử dụng publisher confirms và mandatory returns.
- **Cùng tên `basic.ack` nhưng khác hướng/state**: broker xác nhận publish, consumer xác nhận delivery.
- **Delivery tag thuộc channel**, không phải global event ID.
- **Manual ACK sau DB COMMIT** cùng inbox idempotency giúp chống duplicate business effects.
- **Heartbeat và `connection.open-ok` chỉ phản ánh mức connection**, chưa chứng minh queue quorum hay kết quả nghiệp vụ.
- **`channel.close` không nhất thiết là `connection.close`**, và TCP/TLS errors còn nằm ngoài AMQP methods.
- **Bảo vệ payload/credentials khi trace**, không sửa sự cố bằng purge/reset vô căn cứ.

Hiểu rõ ranh giới từng tín hiệu giúp bạn không tuyên bố message “thành công” quá sớm, cũng không kết luận “mất dữ liệu” chỉ vì một connection timeout.

## Tài liệu tham khảo chính thức

### AMQP 0-9-1 protocol và RabbitMQ

- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — AMQP 0-9-1 Protocol Reference](https://www.rabbitmq.com/amqp-0-9-1-reference)
- [RabbitMQ — AMQP 0-9-1 Complete Specification](https://www.rabbitmq.com/amqp-0-9-1-protocol)
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections)
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Heartbeats](https://www.rabbitmq.com/docs/heartbeats)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)

### Java và Spring AMQP

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Java Client API Reference](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot — AMQP/RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
