# Phân biệt dead-letter queue với tính năng DLX của broker

**Chương:** TTL và dead lettering  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding, routing, Java hoặc Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Một dịch vụ xử lý đơn hàng nhận được message không hợp lệ. Consumer gọi `basicReject(deliveryTag, false)` để không tiếp tục xử lý. Nhóm vận hành thấy tên `orders.dlq` trong tài liệu và nghĩ rằng “RabbitMQ có DLQ built-in, cứ reject là message tự chuyển vào đó”.

Thực tế, **RabbitMQ không tự tạo một queue tên DLQ cho mọi nguồn**. Broker có **dead-lettering**: một cơ chế **republish** message từ queue nguồn tới một **dead-letter exchange (DLX)** khi gặp các sự kiện được hỗ trợ. **DLX là exchange**, xử lý routing như exchange thông thường. **Dead-letter queue (DLQ) là một queue bình thường** do chúng ta tự khai báo, bind và vận hành, được chọn làm đích tiếp nhận message thông qua DLX.

Vì thế, hai cấu hình khác nhau là:

- `orders.work` có `dead-letter-exchange=orders.dlx`: queue **nguồn** biết phải gửi message chết tới exchange nào.
- `orders.dlq` có binding tới `orders.dlx`: exchange biết **queue đích** nào sẽ nhận message với routing key phù hợp.

Thiếu một trong các mắt xích này, việc từ chối message **không bảo đảm** message sẽ nằm trong `orders.dlq`. Đặc biệt, mặc định dead-lettering nội bộ **không bật publisher confirms** giữa queue nguồn và queue đích, nên trong một số failure mode message có thể mất ngay cả khi topology đúng. <https://www.rabbitmq.com/docs/dlx>

> **Ghi nhớ:** **DLX = cơ chế routing qua exchange của broker; DLQ = nơi lưu message bị dead-letter và chờ quan sát/xử lý.** DLX không phải một queue, còn DLQ không phải một exchange đặc biệt.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khác nhau giữa **DLX**, **DLQ**, **source queue**, **binding**, **dead-letter routing key** và **dead-lettering event**.
2. Vẽ toàn bộ luồng publish ban đầu → source queue → dead-letter → DLX → DLQ.
3. Kể đúng bốn nhóm nguyên nhân mà RabbitMQ có thể dead-letter một message, cùng những trường hợp **không** tạo dead-letter.
4. Cấu hình DLX bằng **policy** hoặc queue `x-arguments`, hiểu quy tắc ưu tiên và giới hạn thay đổi.
5. Phân biệt `basic.reject`/`basic.nack` với `requeue=false`, `requeue=true` và `basic.ack`.
6. Hiểu TTL **message** khác TTL **queue**, và vì sao queue hết hạn không tự đưa toàn bộ nội dung sang DLQ.
7. Giải thích DLX có thể route tới **0, 1 hoặc nhiều queue**, không bắt buộc một DLQ cố định.
8. Đọc header `x-death` / `x-first-death-*` / `x-last-death-*`, biết giới hạn khi dùng header này làm retry counter.
9. Viết bài lab Java AMQP 0.9.1 minh họa hai trường hợp `rejected` và `expired` cùng đi qua một DLX vào DLQ.
10. Cấu hình Spring AMQP với dead-letter topology và listener từ chối message an toàn.
11. Phân biệt dead-lettering **at-most-once mặc định** với **at-least-once** của source quorum queue được cấu hình đúng.
12. Thiết kế retry, parking lot, replay, metrics và runbook mà không tạo vòng lặp vô hạn hoặc xóa dữ liệu sản xuất.

## 2. Bốn khái niệm cần tách rõ

### 2.1. Source queue — nơi message đang ở khi sự cố xảy ra

Ví dụ: `orders.work` nhận event qua exchange `orders.events`. Consumer của `orders.work` xử lý và ACK nếu thành công.

Source queue là nơi quyết định **cấu hình DLX áp dụng cho message** khi message bị dead-letter. Các queues khác dù cùng chung exchange publisher vẫn có cấu hình DLX độc lập.

### 2.2. DLX — Dead-Letter Exchange

`orders.dlx` là **một exchange RabbitMQ bình thường**:

- Có thể là `direct`, `topic`, `fanout` hoặc exchange type được hỗ trợ.
- Có tên và nằm trong **cùng virtual host** với source queue.
- Có bindings tới các queue đích.
- Có thể route tới **nhiều queue** nếu nhiều bindings match.
- Không có consumer đăng ký trực tiếp vào exchange; consumer đọc **queue**.

Tên `*.dlx` chỉ là **quy ước đặt tên**. Một exchange tên `parking.events` vẫn có thể làm DLX nếu source queue trỏ tới nó.

### 2.3. DLQ — Dead-Letter Queue

`orders.dlq` là **queue đích thông thường**:

- Được khai báo bằng `queueDeclare` hoặc công cụ quản trị.
- Có các thuộc tính riêng: classic/quorum, durable, TTL, max-length, DLX khác, policy, giới hạn lưu giữ.
- Có thể bind vào một DLX qua routing key, topic pattern hoặc fanout.
- Consumer của DLQ có thể triage, inspect, lưu lâu dài, sửa lỗi rồi replay.
- **Không tự tồn tại chỉ vì source queue khai báo `x-dead-letter-exchange`.**

DLQ có thể tên `orders.failed`, `orders.parking` hoặc `audit.poison`. RabbitMQ không nhận diện một queue là “DLQ” dựa vào tên; nó vẫn là queue và cần cấu hình/giám sát như queue khác.

### 2.4. Dead-lettering event — lý do kích hoạt chuyển hướng

Một message trở thành dead letter do một số tác nhân như consumer reject, TTL hết hạn, queue length overflow hoặc quorum delivery-limit. Broker gắn metadata nguồn gốc, rồi chuyển nó qua DLX.

Điều này khác một publisher **chủ động publish** vào `orders.dlq`: publish trực tiếp không tự tạo lịch sử `x-death` như dead-letter do broker thực hiện.

### 2.5. Bảng đối chiếu nhanh

| Đặc điểm | DLX | DLQ |
|---|---|---|
| Loại resource RabbitMQ | **Exchange** | **Queue** |
| Vai trò | Route message đã bị dead-letter | Lưu và cung cấp message cho consumer/triage |
| Tạo bằng | `exchangeDeclare`, policy trỏ tới exchange đã có | `queueDeclare` và binding |
| Được cấu hình ở đâu để làm đích? | `dead-letter-exchange` trên **source queue** | `queueBind` ở **queue đích** |
| Có message Ready/Unacked? | **Không**; exchange không giữ backlog kiểu queue | **Có** |
| Có consumers? | Không đăng ký consumer vào exchange | Có thể có DLQ consumer |
| Có thể dùng chung? | Một DLX phục vụ nhiều source queues | Một DLQ nhận từ nhiều DLXs/bindings |
| Một source có thể chuyển tới nhiều DLQs? | Có, tùy type và bindings | Mỗi DLQ nhận bản được route tới nó |
| Tự bảo đảm không mất message? | **Không** | Không; cần durability/retention/safety |
| Có phải một tính năng “được tạo tự động” khi bật reject? | Không; cần topology/policy | Không; phải khai báo/bind |

## 3. Sơ đồ đường đi: vì sao phải có cả DLX và DLQ?

```mermaid
flowchart LR
    P["Publisher<br/>OrderCreated"] --> X{"orders.events<br/>normal exchange"}
    X -->|"orders.created"| SRC[("orders.work<br/>source queue")]
    SRC --> C["Consumer<br/>business handler"]
    C -->|"basic.ack"| DONE["Hoàn tất"]
    C -->|"basic.reject<br/>requeue=false"| DL{"orders.dlx<br/>DLX (direct exchange)"}
    SRC -.->|"TTL / maxlen / delivery-limit"| DL
    DL -->|"dead.orders"| TARGET[("orders.dlq<br/>normal queue")]
    TARGET --> TRIAGE["DLQ consumer / operator<br/>triage, replay, archive"]
```

**Chú ý:** mũi tên từ source queue sang DLX là hoạt động **republish nội bộ** của broker, không phải client tự mở một producer mới để publish lần hai. DLX sau đó thực hiện **routing thông thường**.

### 3.1. Đường đi bình thường

```text
Publisher → orders.events → orders.work → Consumer → basicAck
```

Message được hoàn tất, không đi qua DLX.

### 3.2. Đường đi bị từ chối không requeue

```text
Publisher → orders.events → orders.work
                                     |
                         Consumer basicReject(tag,false)
                                     |
                                  orders.dlx
                                     |
                         routingKey=dead.orders
                                     |
                                 orders.dlq
```

Message được dead-letter **chỉ khi source queue có DLX và tuyến đến đích hợp lệ**. Nếu DLX thiếu hoặc không route tới queue nào, thông điệp **có thể bị mất/bỏ**, không tự được giữ trong một “DLQ ẩn”.

### 3.3. Tách biệt hẳn “đích được yêu cầu” và “đích thực sự”

Ví dụ:

```text
orders.work:
  dead-letter-exchange = orders.dlx
  dead-letter-routing-key = dead.orders

orders.dlx:
  type = direct

orders.dlq:
  binding (exchange=orders.dlx, routingKey=dead.orders)
```

Chính binding cuối quyết định `orders.dlq` có nhận message hay không. Nếu queue được bind nhầm `dead.order` (thiếu chữ s), exchange `direct` **không** route được dù DLX và DLQ đều đang tồn tại.

## 4. RabbitMQ dead-letter message trong những trường hợp nào?

Theo [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx), các nguyên nhân chính gồm:

| ID | Nguyên nhân | Điều kiện cụ thể | Giá trị `x-death.reason` |
|---|---|---|---|
| **D-01** | Consumer từ chối | AMQP 0.9.1 `basic.reject(tag,false)` hoặc `basic.nack(tag,multiple,false)` | `rejected` |
| **D-02** | Message hết hạn | Message TTL theo queue hoặc per-message expiration đã hết, message còn thuộc queue | `expired` |
| **D-03** | Độ dài queue vượt giới hạn | Message bị loại do queue length limit/overflow phù hợp | `maxlen` |
| **D-04** | Poison message của quorum queue | Message bị trả lại thất bại quá `delivery-limit` | `delivery_limit` |

**Không phải mọi nguyên nhân đều tác động giống nhau trên mọi queue type/policy**. Ví dụ với `overflow=reject-publish`, broker từ chối **publish mới**, không đơn giản xem đó là một message cũ đã bị dead-letter. Với `drop-head`, message cũ bị loại để nhường chỗ có thể dead-letter theo DLX.

### 4.1. Consumer reject vs nack: hai API, cùng trigger khi requeue=false

```java
// Reject đúng một delivery và yêu cầu KHÔNG đưa lại source queue:
channel.basicReject(deliveryTag, false);

// NACK đúng một delivery, KHÔNG requeue:
channel.basicNack(deliveryTag, false, false);

// NACK nhiều delivery chưa ACK <= deliveryTag trên cùng channel:
channel.basicNack(deliveryTag, true, false);
```

Ở cả ba trường hợp, nếu source queue có DLX phù hợp, broker sẽ **dead-letter** message. Tham số `multiple=true` của `basic.nack` ảnh hưởng **tập delivery trên channel**, không phải số queues nhận bản sao.

**Không làm:**

```java
channel.basicAck(deliveryTag, false);  // ACK bình thường: KHÔNG DLX
channel.basicReject(deliveryTag, true); // Requeue: CHƯA DLX
channel.basicNack(deliveryTag, false, true); // Requeue: CHƯA DLX
```

Một message requeued nhiều lần có thể **sau này** đi DLX do quorum delivery-limit, nhưng đó là trigger `delivery_limit` riêng, không phải vì mọi lần requeue ngay lập tức tạo dead letter.

### 4.2. TTL của message: hết hạn trong source queue

Hai cách phổ biến:

```java
// Queue-level message TTL, ví dụ 5 giây.
Map<String, Object> args = Map.of("x-message-ttl", 5_000);
channel.queueDeclare("orders.work", true, false, false, args);
```

```java
// Per-message expiration: giá trị milliseconds dưới dạng STRING.
AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
                .expiration("5000")
                .build();
```

Khi message hết TTL trong queue và bị loại theo semantics expiry, RabbitMQ có thể dead-letter nó tới DLX đã cấu hình.

**Phân biệt:** TTL của message không phải thời điểm xử lý theo lịch chính xác từng mili-giây. Expiration có thể được xử lý khi message lên đầu queue hoặc khi broker thực hiện housekeeping; không dùng TTL+DLX làm đồng hồ scheduling chính xác cho nhiệm vụ tài chính.

### 4.3. Queue length limit

Ví dụ cấu hình `max-length=100`, `overflow=drop-head`: khi message mới đến vượt giới hạn, broker có thể loại message cũ ở đầu queue và dead-letter nếu có DLX.

Ngược lại, `reject-publish` là một cơ chế từ chối publish, thường hiện ra bằng publisher NACK; không có chuyện mọi publish bị từ chối sẽ tự chuyển thành message DLQ. Khi một publish fanout nhiều queues, một queue có thể từ chối và queue khác đã nhận, nên retry cần idempotency.

### 4.4. Quorum delivery-limit

Quorum queue quản lý message bị redeliver thất bại nhiều lần; khi quá giới hạn, message có thể bị loại hoặc dead-letter nếu cấu hình DLX.

Từ RabbitMQ 4.0, quorum queue có default delivery limit (mặc định 20 theo tài liệu hiện hành). Từ RabbitMQ 4.3, `basic.reject(requeue=true)` được tính là failed delivery, còn `basic.nack(requeue=true)` **không** làm tăng failure count theo semantics mới; header `x-delivery-count` khác `x-acquired-count`. Vì vậy không lấy “đã gọi nack 20 lần” làm bằng chứng chắc chắn message sẽ đi DLQ. <https://www.rabbitmq.com/docs/quorum-queues>

## 5. Những trường hợp KHÔNG tự tạo dead letter

| Hành động/sự kiện | Có dead-letter không? | Ghi chú |
|---|---|---|
| Consumer `basicAck` | **Không** | Message hoàn thành bình thường |
| `basicReject(tag,true)` | **Không ngay** | Requeue source queue |
| `basicNack(tag,false,true)` | **Không ngay** | Requeue; có thể dẫn tới giới hạn quorum về sau theo semantics |
| Consumer mất connection với delivery Unacked | **Không ngay** | Broker có thể requeue/redeliver |
| Publisher gửi tới exchange không tồn tại | **Không** | Channel-level error trước khi message tới source queue |
| Publish tới exchange có thật nhưng không route tới queue | **Không** | Có thể `basic.return` nếu mandatory; DLX của source queue không liên quan |
| Publisher nhận confirm ACK | **Không** | Chỉ xác nhận publish, không phải consumer failure |
| **Queue** hết hạn do `x-expires` | **Không** | Queue bị xóa; message bên trong không được dead-letter |
| Operator xóa queue chứa message | **Không** | Xóa resource/message, không phải trigger dead-letter |
| Operator purge queue | **Không** | Purge xóa message, không đẩy sang DLX |
| Consumer tự publish message lỗi tới queue khác | **Không phải broker DLX** | App-level republish không tự thêm `x-death` |
| Message bị retention/delete ngoài chính sách | Không tự được bảo đảm | Cần xem queue type, config và cách thao tác |

**Quan trọng:** `x-expires` là **queue TTL** (lifecycle của resource), khác với `x-message-ttl` (lifetime của message). RabbitMQ nêu rõ: khi một **queue hết hạn**, các message trong queue **không bị dead-letter**. <https://www.rabbitmq.com/docs/dlx>

## 6. Policy cấu hình DLX ở source queue, không phải khai báo “DLQ mode”

RabbitMQ hỗ trợ cấu hình qua **policies** và qua **queue optional arguments**.

### 6.1. Production: ưu tiên policy

Ví dụ **chỉ để tham khảo cú pháp**, chạy trên **vhost lab riêng**, thay tên/pattern theo hệ thống:

```bash
rabbitmqctl set_policy -p / order-dead-letter \
  '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"dead.orders"}' \
  --apply-to queues --priority 10
```

Ý nghĩa:

- `dead-letter-exchange`: **tên exchange**, không phải tên queue.
- `dead-letter-routing-key`: routing key broker dùng khi republish tới DLX.
- Pattern chọn **source queue** được áp policy.
- `--apply-to queues` giới hạn áp dụng cho queue.
- `--priority 10` giúp quản lý thứ tự chọn policy khi nhiều policies match theo quy tắc của RabbitMQ.

**Chạy lệnh trên hệ thống thật chỉ sau quy trình change approval**. Pattern `.*` không kiểm soát có thể vô tình thay DLX cho tất cả queues trong vhost.

### 6.2. Vì sao policy tốt hơn hard-coded x-arguments?

Nếu application khai báo:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-dead-letter-exchange", "orders.dlx");
args.put("x-dead-letter-routing-key", "dead.orders");

channel.queueDeclare("orders.work", true, false, false, args);
```

các x-arguments thường gắn với định nghĩa queue; đổi khác ở lần khai báo sau có thể nhận `PRECONDITION_FAILED` do bất đồng thuộc tính với queue đã có. Muốn thay nhiều x-arguments có thể phải tái triển khai và migrate/recreate resource.

Policy linh hoạt hơn để đổi DLX/routing mà không buộc toàn bộ ứng dụng đổi code. RabbitMQ **khuyến nghị policy** thay cho hardcoded `x-arguments` trong production. Nếu **cả policy và queue argument** đều khai báo DLX, argument khai báo khi tạo queue được ưu tiên. <https://www.rabbitmq.com/docs/dlx>

### 6.3. Lab được phép dùng x-arguments để tự chứa

Bài lab Java ở Mục 12 dùng `x-dead-letter-exchange` và `x-dead-letter-routing-key` trên **queue mới với suffix ngẫu nhiên**, vì cần tự tạo topology độc lập và không sửa policy của vhost.

Đây là **lựa chọn nhằm đơn giản hóa thí nghiệm**, không phải khuyến nghị hardcode trong mọi service production.

### 6.4. Quyền truy cập

Khi khai báo source queue có DLX, user cần quyền phù hợp:

- `configure` trên queue được khai báo;
- `read` trên queue nguồn;
- `write` trên DLX.

Các quyền được RabbitMQ kiểm tra theo quy tắc cấu hình tại thời điểm declare. Consumer triage của DLQ cần quyền `read` trên DLQ; publisher/replay cần quyền `write` vào exchange đích tương ứng.

**Đừng cấp quyền `.*` trên mọi resource/vhost chỉ để “cho DLX hoạt động”.** Kiểm soát quyền tối thiểu, vhost riêng, TLS, secret rotation và audit thay đổi policy.

## 7. DLX có thể route tới 0, 1 hoặc nhiều DLQs

### 7.1. Không có queue đích

```text
source queue → orders.dlx (direct)
               routingKey=dead.orders
               không có binding phù hợp
               → KHÔNG có orders.dlq nhận message
```

Trong default dead-lettering at-most-once, message có thể bị loại do không route được. **Không** có cơ chế “broker tự tạo DLQ cho routingKey=dead.orders”.

### 7.2. Một queue đích

```text
orders.dlx direct
  binding key=dead.orders → orders.dlq
```

Đây là topology thường gặp nhất cho parking/quarantine.

### 7.3. Nhiều queue đích

```mermaid
flowchart LR
    S[("orders.work")] --> DLX{"orders.dlx<br/>fanout"}
    DLX --> Q1[("orders.parking")]
    DLX --> Q2[("orders.audit")]
    DLX --> Q3[("orders.alerts")]
```

Với fanout exchange, một lần dead-letter có thể route tới **nhiều queue đích**, mỗi queue nhận bản sao. Từ “dead-letter queue” ở số ít là quy ước thiết kế, không phải ràng buộc kỹ thuật.

Nếu một target từ chối publish hoặc unavailable, mức bảo đảm chuyển tiếp khác nhau giữa default at-most-once và source quorum at-least-once. Đừng suy một DLQ có message nghĩa mọi DLQs khác cũng đã có.

### 7.4. Routing key mặc định và routing key thay thế

**Có cấu hình `dead-letter-routing-key`:**

```text
Original publish:
  exchange=orders.events, routingKey=order.created

Source queue config:
  dead-letter-exchange=orders.dlx
  dead-letter-routing-key=dead.orders

Broker republish:
  exchange=orders.dlx, routingKey=dead.orders
```

**Không cấu hình `dead-letter-routing-key`:** broker dùng các routing keys gắn với lần publish tới source queue, bao gồm các cơ chế sender-selected routing tương ứng.

Chọn `direct` và explicit dead-letter routing key giúp topology dễ đọc, nhưng vẫn cần binding đúng ở đích.

### 7.5. Default exchange cũng có thể được dùng

Default exchange có tên chuỗi rỗng `""` và tự route tới queue bằng **tên queue**. Có thể cấu hình DLX trỏ tới default exchange (giá trị exchange name rỗng) kết hợp dead-letter-routing-key bằng tên DLQ. Tuy nhiên:

- Dễ nhầm dấu `""` với “chưa khai báo DLX”.
- Nếu giữ routing key nguồn trùng tên source queue, message có thể quay về source queue hoặc tạo cycle.
- Cần hiểu RabbitMQ dead-letter cycle detection; broker có thể drop chu trình không có rejection trong vòng.

Cho hệ thống vừa/nhiều consumers, thường **dễ vận hành hơn** nếu dùng DLX đặt tên rõ, queue bind rõ và vẽ topology thành sơ đồ. <https://www.rabbitmq.com/docs/dlx>

## 8. Message TTL, queue TTL và retry queue không phải DLQ

### 8.1. Message TTL

`x-message-ttl` trên source queue hoặc per-message `expiration` xác định tuổi tối đa của **message**. Khi hết hạn và bị loại khỏi source queue, nếu có DLX, broker có thể dead-letter với `reason=expired`.

```text
orders.retry.wait (queue, x-message-ttl=5000)
   |
   | sau khi message hết TTL
   v
orders.retry.dlx (exchange)
   |
   | binding routingKey=orders.work
   v
orders.work (queue)
```

Đây là một **retry delay queue**, không nhất thiết là **DLQ cuối cùng**. Message đi qua DLX để trở về work queue.

### 8.2. Queue TTL

`x-expires` xóa queue **khi queue không được sử dụng đủ lâu theo semantics queue expiry**. Xóa cả queue không đưa hàng loạt message bên trong sang DLQ.

**Chú ý:**

| Cấu hình | Áp vào | Khi hết hạn |
|---|---|---|
| `x-message-ttl: 5000` | Message nằm trong queue | Có thể dead-letter từng message nếu cấu hình |
| Per-message `expiration: "5000"` | Message cụ thể | Có thể dead-letter khi expire tại queue |
| `x-expires: 5000` | Vòng đời queue khi không sử dụng | Queue bị xóa; message **không** dead-letter |
| `x-max-length` | Sức chứa queue | Drop-head hoặc reject-publish theo overflow strategy |
| DLX | Routing sau trigger | **Không** tự là bộ đếm thời gian |

### 8.3. Per-message expiration bị gỡ khi dead-letter

RabbitMQ **xóa property expiration gốc** của message khi dead-letter để tránh message lại expire ngay ở queue đích. Thông tin về TTL gốc có thể xuất hiện trong `x-death.original-expiration` (AMQP 0.9.1).

Vì vậy không giả định một message từng có expiration=5000 vẫn tiếp tục hết hạn sau 5 giây trong DLQ. Nếu DLQ có queue-level TTL riêng, đó là một quy tắc độc lập.

### 8.4. TTL không bảo đảm thời điểm chuyển tuyệt đối chính xác

Một message expired có thể **vẫn tạm chiếm số lượng/bộ nhớ queue** cho tới khi broker loại nó. Với một số loại queue và cách duyệt, việc loại message expired phụ thuộc vị trí/housekeeping; không dùng DLQ arrival time làm timestamp nghiệp vụ chính xác.

### 8.5. Dead-letter cycle và delayed retry

Pattern lịch sử:

```mermaid
flowchart LR
    WORK[("orders.work")] -->|"nack requeue=false"| RDLX{"retry.dlx"}
    RDLX --> WAIT[("orders.retry.wait<br/>message TTL=5 s")]
    WAIT -->|"expired"| BDLX{"back-to-work.dlx"}
    BDLX --> WORK
```

Pattern này hợp lý nếu hiểu rõ rủi ro:

- Mỗi vòng có một hoặc nhiều lần **republish nội bộ** và routing mới.
- Default dead-lettering **at-most-once** có nguy cơ mất message khi target unavailable.
- Có thể tạo retry loop không giới hạn nếu không có max attempts và DLQ cuối.
- Có thể thay đổi thứ tự xử lý; một message cũ quay lại sau message mới.
- Queue-level TTL không phải scheduler chính xác.

**RabbitMQ 4.3+ có native delayed retry cho quorum queues**, được tài liệu 4.4 khuyên dùng trong trường hợp retry tạm thời, thay cho vòng DLX+TTL khi phù hợp. Nó giảm republishing và một số rủi ro truyền qua DLX. Vẫn cần giới hạn retry/poison policy và kiểm chứng version đang chạy. <https://www.rabbitmq.com/docs/quorum-queues>

## 9. Header x-death: bằng chứng message đã bị broker dead-letter

RabbitMQ ghi thông tin lịch sử dead-letter vào headers của message được republish.

### 9.1. Ví dụ metadata

Một message `E-101` bị consumer reject từ `orders.work` có thể mang:

```text
messageId: E-101
headers:
  x-first-death-queue:    orders.work
  x-first-death-reason:   rejected
  x-first-death-exchange: orders.events
  x-last-death-queue:     orders.work
  x-last-death-reason:    rejected
  x-last-death-exchange:  orders.events
  x-death:
    - queue: orders.work
      reason: rejected
      count: 1
      exchange: orders.events
      routing-keys: [order.created]
      time: ...
```

Đây là biểu diễn **minh họa**; Java client trả AMQP table với kiểu dữ liệu khác JSON/YAML đơn giản. Các giá trị timestamp/header có kiểu cụ thể và có thể khác theo protocol/version.

### 9.2. Những trường thường dùng

| Trường | Ý nghĩa |
|---|---|
| `x-death` | Danh sách các dead-letter events được nén |
| `x-death.queue` | Source queue nơi message bị dead-letter |
| `x-death.reason` | `rejected`, `expired`, `maxlen`, `delivery_limit` |
| `x-death.count` | Số lần nhóm theo cặp queue/reason bị dead-letter |
| `x-death.exchange` | Exchange trước khi message bị dead-letter từ queue đó |
| `x-death.routing-keys` | Các routing keys trước dead-letter |
| `x-death.original-expiration` | Per-message expiration gốc, nếu có |
| `x-first-death-*` | Nguồn gốc của lần dead-letter đầu, giữ nguyên sau này |
| `x-last-death-*` | Thông tin lần dead-letter gần nhất, được cập nhật |

Danh sách `x-death` được **sắp từ gần nhất tới xa hơn**, nhưng **nén theo cặp `(queue, reason)`** để không tăng vô hạn. `count` không phải “số lần consumer handler chạy” hoặc “số lần publisher publish”. <https://www.rabbitmq.com/docs/dlx>

### 9.3. Đọc x-death trong Java

```java
Map<String, Object> headers = delivery.getProps().getHeaders();
if (headers != null) {
    Object history = headers.get("x-death");

    if (history instanceof List<?> entries) {
        for (Object row : entries) {
            if (row instanceof Map<?, ?> details) {
                String sourceQueue =
                        String.valueOf(details.get("queue"));
                String reason =
                        String.valueOf(details.get("reason"));
                Object count = details.get("count");

                System.out.printf(
                        "source=%s reason=%s deadLetterCount=%s%n",
                        sourceQueue, reason, count);
            }
        }
    }
}
```

Trên Java client, value kiểu AMQP `longstr` không nhất thiết là Java `String`; `String.valueOf(...)` phù hợp để hiển thị trong lab. Với production parsing nghiêm ngặt, cần kiểm tra kiểu theo client version.

### 9.4. Vì sao x-death không phải retry counter hoàn hảo?

- Nó tăng khi message **thực sự dead-letter**, không tăng với mọi lần redelivery.
- Nó được **nén theo queue+reason**, không là lịch sử từng handler attempt.
- Khi ứng dụng tạo **message mới và republish**, `x-death` có thể không tồn tại hoặc không còn đại diện cho mọi lần thử.
- Đường đi từ source → retry queue → source có thể tạo nhiều entries khác nhau.
- Không nên tin header từ nguồn bên ngoài như một bằng chứng không thể giả mạo cho hành động bảo mật.

Nếu cần max retry nghiêm ngặt, có `eventId` ổn định và **attempt counter do ứng dụng kiểm soát trong nguồn bền**, hoặc sử dụng cơ chế delivery limit/delayed retry đúng version để đảm bảo giới hạn.

## 10. Default dead-lettering và at-least-once của quorum queue

### 10.1. Dead-lettering mặc định có thể mất message

RabbitMQ nêu rõ: cơ chế dead-lettering mặc định **republish không dùng publisher confirms** ở bên trong. Source queue có thể loại message sau khi giao cho DLX dù đích không thực sự nhận thành công trong một số failure modes.

```mermaid
sequenceDiagram
    participant S as Source queue
    participant DLX as Dead-letter exchange
    participant T as Target DLQ
    S->>DLX: Republish dead letter
    DLX--xT: Target down / không có quorum / reject
    Note over S: Ở strategy mặc định, message có thể<br/>đã bị loại khỏi source, gây mất
```

**Không được tuyên bố:** “Đã cấu hình DLX và DLQ nên không thể mất message bị lỗi.”

Đúng hơn: “Đã cấu hình tuyến dead-letter; mức an toàn truyền sang đích phụ thuộc queue type, strategy, topology, policy và failure model.”

### 10.2. Source quorum queue với at-least-once dead-lettering

RabbitMQ có lựa chọn **at-least-once dead-lettering** cho **source quorum queue**. Cơ chế nội bộ giữ dead letter ở source cho tới khi các target queues liên quan xác nhận đã nhận; publisher confirms được dùng bên trong. Điều này tăng an toàn khi đích tạm unavailable. <https://www.rabbitmq.com/docs/quorum-queues>

Điều kiện cấu hình theo tài liệu hiện hành:

1. Source là **quorum queue**.
2. `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish`, không phải `drop-head`.
4. Có `dead-letter-exchange` hợp lệ và routing đến target queue.
5. Các feature/capability cần thiết được bật trên phiên bản đang vận hành; với các bản triển khai có feature flag `stream_queue`, kiểm tra trạng thái flag.
6. Theo dõi tài nguyên, backlog và target availability.

Policy minh họa trên vhost lab:

```bash
rabbitmqctl set_policy -p / qq-at-least-once-dlx \
  '^orders\.qq\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"dead.orders","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --apply-to quorum_queues --priority 20
```

**Không áp vào queue classic** rồi kỳ vọng source classic được tăng an toàn theo strategy quorum. **Không copy lệnh lên production** mà thiếu kiểm tra syntax/type hỗ trợ đúng RabbitMQ version, policy hiện có và change plan.

### 10.3. At-least-once vẫn có thể tạo duplicate

Nếu target đã nhận message nhưng broker/source chưa quan sát được confirm, cơ chế nội bộ có thể retry. Target DLQ có thể chứa **duplicate logical events**.

```text
Source quorum retained E-101
  → DLX → DLQ nhận E-101
  → Confirm từ target bị mất
  → Source retry
  → DLQ có thể nhận thêm E-101
```

Do đó DLQ triage/replay vẫn cần eventId/idempotency và không suy “at-least-once = exactly once”.

### 10.4. Hậu quả khi target DLQ không có quorum hoặc đầy

Source quorum có thể giữ dead letters pending, chiếm:

- Queue resource budget (`max-length`/`max-length-bytes`).
- Bộ nhớ/công việc của internal dead-letter consumer.
- Thời gian/bandwidth retry.
- Công suất nhận message mới khi queue gần đầy.

Nếu một target không xác nhận, dead-letter internal worker có thể retry định kỳ, và **một source queue có thể bị nghẽn chỉ bởi dead letters pending**. Đây là trade-off cần dự trù khi yêu cầu reliability cao.

### 10.5. Đổi policy sai có thể xóa pending

RabbitMQ cảnh báo chuyển strategy từ `at-least-once` sang `at-most-once`, hoặc đổi overflow từ `reject-publish` sang `drop-head`, có thể làm **xóa các dead letters đang pending chưa được tất cả target confirm**.

Đây không phải một thay đổi vô hại để “giải quyết queue đầy”. Cần đánh giá backlog và phương án di chuyển/recovery trước khi chỉnh policy. <https://www.rabbitmq.com/docs/quorum-queues>

### 10.6. Bảng so sánh

| Cơ chế | Source queue | Transfer source→target | Rủi ro mất khi target down | Rủi ro duplicate | Tài nguyên |
|---|---|---|---|---|---|
| Dead-lettering mặc định | Classic hoặc quorum | Republish nội bộ không có confirms | **Có** | Có thể có tùy retries ngoài | Thường thấp hơn |
| At-least-once dead-lettering | **Quorum** được cấu hình đúng | Retain source tới target confirms | Giảm rủi ro trong failure model hỗ trợ | **Có** | Cao hơn, giữ pending |
| App tự publish sang parking rồi ACK nguồn | Bất kỳ nếu triển khai | Client publish + confirms + ACK đúng thứ tự | Phụ thuộc code/failure handling | **Có** | Phức tạp hơn |
| Không DLX và reject no-requeue | Bất kỳ | Không có transfer | Message bị loại | Không có target | Ít tài nguyên nhưng không lưu chứng cứ |

## 11. Thiết kế DLQ tốt: parking lot, retry queue và audit queue

### 11.1. Parking DLQ

```text
orders.work
  rejected permanently
      ↓
orders.dlx
      ↓
orders.parking.dlq
      ↓
operator triage / repair / controlled replay
```

Hữu ích cho schema bất hợp lệ, message vượt số lần thử, unknown event type hoặc lỗi nghiệp vụ không thể tự phục hồi.

**Không có nghĩa “mọi message trong DLQ phải được replay”.** Có message cần discard có audit, có message cần sửa nguồn, có message là độc hại và không nên chạy lại.

### 11.2. Retry queue

```text
orders.work
  transient failure → retry exchange
      ↓
orders.retry.5s queue (message TTL)
      ↓
DLX back-to-work → orders.work
```

Đây là cấu trúc delay/retry. Không nhầm “retry queue” với “DLQ parking cuối cùng”: retry queue là phần của state machine đang tiếp tục xử lý, còn parking DLQ là điểm dừng/triage.

**RabbitMQ 4.3+ quorum delayed retry** là lựa chọn cần xem xét để giảm vòng dead-letter khi kiến trúc cho phép.

### 11.3. Audit DLQ

Một queue `orders.audit.dead` nhận các dead letters để lập báo cáo lỗi. Nếu cùng event được gửi cả vào parking và audit qua fanout, cần hiểu mỗi queue có bản sao và chính sách retention độc lập.

### 11.4. Multi-tenant isolation

Có thể thiết kế một DLX chung `dead.events` nhưng DLQ tách theo service, tenant hoặc data classification. Tuy nhiên không được vô tình route dữ liệu nhạy cảm của tenant A sang DLQ mà người vận hành tenant B có quyền xem.

Các tiêu chí:

- Vhost/permission boundary.
- Exchange type và binding patterns rõ ràng.
- Payload retention, encryption và PII redaction.
- Audit việc replay, sửa payload, xóa message.
- Capacity planning theo nguồn lỗi.

## 12. Bài lab Java đầy đủ: reject và TTL cùng đến một DLQ

Lab minh họa đúng sự khác biệt giữa hai resource:

- **Một DLX** là direct exchange `lab.dlx.exchange.<runId>`.
- **Một DLQ** là queue `lab.dlx.dead.<runId>` được bind **hai routing keys** vào DLX.
- **Hai source queues**: một nhận consumer reject, một có `x-message-ttl` để tự expire.
- Publisher confirms chỉ dùng cho **publish ban đầu**; không chứng minh dead-letter transfer an toàn trong failure mode.
- Reader kiểm tra **hai message trong DLQ**, mỗi message có `x-death.reason` đúng `rejected` hoặc `expired`.

### 12.1. Môi trường

JDK 17+, RabbitMQ AMQP 0.9.1 local, Java client 5.x. Có thể tạo broker **lab riêng** nếu cổng trống:

```bash
docker run -d --name rabbitmq-dlx-vs-dlq-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Không chạy lệnh trên máy đã có broker khác chiếm cổng; không thay thế container/volume của dịch vụ dùng chung. Password mẫu chỉ dành cho lab local; production cần secrets, TLS và least privilege.

Dependency Maven ví dụ:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Mỗi run dùng tên resource chứa UUID suffix để tránh đụng bài thử khác.

### 12.2. Topology thực tế của lab

```mermaid
flowchart LR
    P["Publisher confirm mode"] --> R[("source.reject")]
    P --> T[("source.ttl<br/>message TTL=1.5s")]
    R -->|"Consumer reject(false)"| E{"lab.dlx.exchange<br/>direct"}
    T -->|"Message expired"| E
    E -->|"dead.reject"| D[("lab.dlx.dead<br/>DLQ")]
    E -->|"dead.expired"| D
    D --> I["Reader kiểm tra x-death"]
```

**Vì sao hai source queues?** Để ghi rõ `x-death.queue` và `x-death.reason` cho hai nguyên nhân độc lập; không lẫn việc một message bị reject với cùng một message đã hết TTL.

### 12.3. Mã Java có thể chạy

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class DlxVersusDlqLab {
    private static final long CONFIRM_TIMEOUT_MS = 10_000;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().substring(0, 8);

        String dlx = "lab.dlx.exchange." + runId;
        String dlq = "lab.dlx.dead." + runId;
        String rejectQueue = "lab.dlx.source.reject." + runId;
        String ttlQueue = "lab.dlx.source.ttl." + runId;

        try (Connection connection =
                     factory.newConnection("dlx-vs-dlq-" + runId);
             Channel admin = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel worker = connection.createChannel();
             Channel deadReader = connection.createChannel()) {

            // 1. Khai báo DLX như exchange bình thường.
            admin.exchangeDeclare(
                    dlx, BuiltinExchangeType.DIRECT, true);

            // 2. Khai báo DLQ như queue bình thường.
            Map<String, Object> dlqArgs = Map.of(
                    "x-queue-type", "classic");

            admin.queueDeclare(
                    dlq, true, false, false, dlqArgs);

            // DLQ phải có bindings để nhận routing keys.
            admin.queueBind(dlq, dlx, "dead.reject");
            admin.queueBind(dlq, dlx, "dead.expired");

            // 3. Queue nguồn cho trường hợp consumer reject.
            Map<String, Object> rejectArgs = new HashMap<>();
            rejectArgs.put("x-queue-type", "classic");
            rejectArgs.put("x-dead-letter-exchange", dlx);
            rejectArgs.put(
                    "x-dead-letter-routing-key", "dead.reject");

            admin.queueDeclare(
                    rejectQueue, true, false, false, rejectArgs);

            // 4. Queue nguồn cho trường hợp message TTL.
            Map<String, Object> ttlArgs = new HashMap<>();
            ttlArgs.put("x-queue-type", "classic");
            ttlArgs.put("x-message-ttl", 1_500);
            ttlArgs.put("x-dead-letter-exchange", dlx);
            ttlArgs.put(
                    "x-dead-letter-routing-key", "dead.expired");

            admin.queueDeclare(
                    ttlQueue, true, false, false, ttlArgs);

            // 5. Publisher confirms dành cho publish ban đầu.
            publisher.confirmSelect();

            publish(publisher, rejectQueue, "E-REJECT");
            publish(publisher, ttlQueue, "E-EXPIRE");
            publisher.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);

            // 6. Consumer lấy E-REJECT và từ chối không requeue.
            GetResponse rejected =
                    worker.basicGet(rejectQueue, false);
            require(rejected != null,
                    "Expected delivery in rejectQueue");
            require("E-REJECT".equals(
                            rejected.getProps().getMessageId()),
                    "Unexpected reject source message");

            worker.basicReject(
                    rejected.getEnvelope().getDeliveryTag(),
                    false); // Trigger reason=rejected

            // 7. TTL queue KHÔNG có consumer. Sau khi expire,
            // broker dead-letter E-EXPIRE với reason=expired.

            Map<String, String> expectedReasons = Map.of(
                    "E-REJECT", "rejected",
                    "E-EXPIRE", "expired");
            Map<String, String> expectedSources = Map.of(
                    "E-REJECT", rejectQueue,
                    "E-EXPIRE", ttlQueue);

            Set<String> seen = new HashSet<>();
            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(12);

            while (seen.size() < 2
                    && System.nanoTime() < deadline) {

                GetResponse dead =
                        deadReader.basicGet(dlq, false);

                if (dead == null) {
                    Thread.sleep(50);
                    continue;
                }

                String eventId = dead.getProps().getMessageId();
                require(expectedReasons.containsKey(eventId),
                        "Unknown dead letter eventId=" + eventId);
                require(seen.add(eventId),
                        "Unexpected duplicate in clean lab=" + eventId);

                Map<?, ?> death = firstDeath(dead);
                String reason =
                        String.valueOf(death.get("reason"));
                String source =
                        String.valueOf(death.get("queue"));

                require(
                        expectedReasons.get(eventId).equals(reason),
                        "Wrong x-death.reason for " + eventId
                                + ": " + reason);
                require(
                        expectedSources.get(eventId).equals(source),
                        "Wrong x-death.queue for " + eventId
                                + ": " + source);

                System.out.println(
                        "DLQ eventId=" + eventId
                                + " source=" + source
                                + " reason=" + reason);

                deadReader.basicAck(
                        dead.getEnvelope().getDeliveryTag(),
                        false);
            }

            require(seen.size() == 2,
                    "Expected 2 dead letters, got " + seen.size());

            // RPC với broker sau ACK; chỉ kiểm Ready,
            // không thay thế metric Unacked/business commit.
            require(
                    admin.queueDeclarePassive(dlq)
                            .getMessageCount() == 0,
                    "DLQ Ready should be zero after ACK");

            System.out.println("PASS: 1 DLX routes 2 reasons"
                    + " into 1 ordinary DLQ");
            System.out.println("Lab resources:");
            System.out.println(" DLX: " + dlx);
            System.out.println(" DLQ: " + dlq);
            System.out.println(" Sources: " + rejectQueue
                    + ", " + ttlQueue);

            // Chỉ dọn bốn resource có suffix runId này
            // SAU KHI đã lưu kết quả kiểm chứng.
        }
    }

    private static void publish(
            Channel channel, String queue, String eventId)
            throws Exception {

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .deliveryMode(2) // Persistent
                        .contentType("text/plain")
                        .contentEncoding("UTF-8")
                        .build();

        // Default exchange route tới queue tên trùng routing key.
        channel.basicPublish(
                "", queue, true, props,
                eventId.getBytes(StandardCharsets.UTF_8));
    }

    private static Map<?, ?> firstDeath(GetResponse delivery) {
        Map<String, Object> headers =
                delivery.getProps().getHeaders();

        require(headers != null, "Missing message headers");
        Object value = headers.get("x-death");

        require(
                value instanceof List<?>,
                "x-death should be an AMQP array/list");

        List<?> history = (List<?>) value;
        require(!history.isEmpty(), "x-death history is empty");

        Object first = history.get(0);
        require(first instanceof Map<?, ?>,
                "x-death element is not an AMQP table");

        return (Map<?, ?>) first;
    }

    private static void require(
            boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

### 12.4. Kết quả dự kiến

```text
DLQ eventId=E-REJECT source=lab.dlx.source.reject.<id>
    reason=rejected
DLQ eventId=E-EXPIRE source=lab.dlx.source.ttl.<id>
    reason=expired
PASS: 1 DLX routes 2 reasons into 1 ordinary DLQ
Lab resources:
 DLX: lab.dlx.exchange.<id>
 DLQ: lab.dlx.dead.<id>
 Sources: lab.dlx.source.reject.<id>, lab.dlx.source.ttl.<id>
```

Thứ tự hai dòng DLQ có thể khác tùy timing. `E-REJECT` thường tới sớm hơn `E-EXPIRE` trong lab, nhưng **không assert** thứ tự này vì dead-letter routing và TTL là bất đồng bộ.

### 12.5. Giải thích từng bước

| Bước | Thao tác | Vì sao chứng minh DLX khác DLQ? |
|---|---|---|
| 1 | `exchangeDeclare(dlx)` | DLX là exchange |
| 2 | `queueDeclare(dlq)` | DLQ là queue độc lập |
| 3 | `queueBind` hai routing keys | Exchange cần binding để route |
| 4 | `queueDeclare(rejectQueue,... DLX args)` | Source queue chọn DLX + key |
| 5 | `queueDeclare(ttlQueue,... x-message-ttl)` | TTL có thể tạo dead-letter |
| 6 | `basicReject(tag,false)` | Consumer từ chối tạo reason=rejected |
| 7 | Đợi message TTL hết | Expiration tạo reason=expired |
| 8 | `basicGet(dlq)` | Reader tiêu thụ từ queue, **không** từ exchange |
| 9 | Kiểm `x-death` | Broker ghi nguồn gốc dead-letter |

### 12.6. Những giới hạn của bài lab

- Chạy ổn định trên **một broker lab**, không mô phỏng quorum failover.
- Sử dụng x-arguments vì tạo queue mới; production ưu tiên policy.
- Queue classic và publisher confirms chỉ minh họa nguồn publish tin cậy, **không chứng minh** default DLX transfer at-least-once.
- Không có consumer khác hoặc policy TTL/overflow chồng lên topology lab.
- Dùng `basicGet` để kiểm chứng hữu hạn hai messages, không phải mô hình worker production throughput cao.
- Java client phải biên dịch với dependency phù hợp; code hướng Java 17.
- Lab đọc rồi ACK dead letters, nên sau đó DLQ Ready=0 là **kết quả mong đợi**. Nếu muốn inspect bằng UI, sửa lab để in headers trước ACK và ghi log hoặc dùng queue mới cho lần test khác.
- Các resource durable được giữ sau khi connection đóng; chỉ xóa đúng resource chứa `runId` của mình.

## 13. Spring AMQP: DLX topology và listener xử lý lỗi

### 13.1. Topology Java config dành cho lab hoặc queue mới

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DeadLetterTopologyConfig {

    @Bean
    Declarables orderDeadLetterTopology() {
        DirectExchange dlx =
                new DirectExchange("orders.dlx", true, false);

        Queue work = QueueBuilder.durable("orders.work")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("dead.orders")
                .build();

        Queue dead = QueueBuilder.durable("orders.dlq")
                .build();

        Binding dlqBinding = BindingBuilder.bind(dead)
                .to(dlx)
                .with("dead.orders");

        return new Declarables(dlx, work, dead, dlqBinding);
    }
}
```

**Điểm quan trọng:** `QueueBuilder.deadLetterExchange(...)` tạo **queue argument ở source queue**; `BindingBuilder.bind(dead).to(dlx)` tạo tuyến cho **DLQ**. Chúng là hai bước riêng.

**Cảnh báo production:** ví dụ dùng hard-coded x-arguments. Nếu `orders.work` đã tồn tại với thuộc tính DLX khác, Spring `RabbitAdmin` redeclare có thể gây `PRECONDITION_FAILED`. Với production, tạo queues/bindings một cách có kiểm soát và dùng **broker policy** để gắn DLX.

### 13.2. Manual ACK và quyết định reject/no-requeue

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersManualListener {
    private final OrderService service;

    public OrdersManualListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.work",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // Business transaction + idempotency commit bên trong.
            service.processOnce(message.getBody());

        } catch (InvalidOrderPayloadException invalid) {
            // Lỗi vĩnh viễn: điều hướng tới DLX/parking queue.
            channel.basicReject(tag, false);
            return;

        } catch (TemporaryOrderDependencyException temporary) {
            // Chỉ dùng đường này nếu topology có retry/DLX
            // hoặc policy đảm bảo triage, không im lặng discard.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK sau business commit thành công.
        channel.basicAck(tag, false);
    }
}
```

`OrderService` và hai exception nghiệp vụ là **các class do application triển khai**, không phải thư viện RabbitMQ có sẵn.

**Phân biệt rõ:** hai nhánh `basicReject(false)` và `basicNack(false,false)` đều dead-letter khi source queue có DLX. Việc message vào **retry queue** hay **parking DLQ** là quyết định **topology/routing** của DLX, không phải một thuộc tính “retry” của `basicNack`.

Nếu chỉ có binding từ DLX tới `orders.dlq`, cả lỗi temporary và invalid đều vào parking; không tự quay lại queue chính sau 5 giây. Muốn phân tầng tạm thời/vĩnh viễn cần chiến lược riêng: native quorum delayed retry, route có chủ đích qua retry topology hoặc application republish kèm metadata/confirm.

### 13.3. Spring AUTO acknowledgement

Nếu container dùng Spring `AcknowledgeMode.AUTO`, listener **không** tự gọi `basicAck`/`basicReject`. Có thể ném:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "orders.work")
public void handleOrder(String body) {
    if (!isValid(body)) {
        throw new AmqpRejectAndDontRequeueException(
                "Invalid order payload");
    }

    processBusinessOnce(body);
}
```

Trong Spring AUTO, container xác nhận khi listener thành công và có thể reject no-requeue khi exception thích hợp. Cách này thường dễ kiểm soát hơn việc vừa dùng container AUTO vừa gọi `Channel.basicAck` thủ công trên cùng delivery.

**Không hiểu sai:** Spring AUTO là container quản lý ACK sau listener; **khác broker autoAck=true** và không phải at-most-once mặc định.

### 13.4. Vì sao exception không luôn có nghĩa đi DLQ?

Nhiều Spring listener container mặc định có `defaultRequeueRejected=true` hoặc retry/error-handler tùy cấu hình. Nếu throw RuntimeException thông thường, message có thể **requeue và lặp vô hạn** thay vì đi DLQ.

Khi thiết kế:

- Phân loại permanent vs transient vs unknown outcome.
- Cấu hình error-handler và retry policy phù hợp.
- Có max retries/delay, không làm vòng hot requeue.
- Test có DLX/binding và xác minh `x-death.reason`.
- Đảm bảo DB commit rồi ACK để tránh mất task và idempotency khi redelivery.

## 14. DLQ có phải hệ thống retry tự động không?

**Không.** DLQ có thể là nơi giữ message cần điều tra, không phải “hàng đợi xử lý lại ngay”.

| Nhu cầu | Topology phù hợp | Cách xử lý |
|---|---|---|
| Payload schema không hỗ trợ | Work → DLX → parking DLQ | Triage, sửa producer/schema |
| API tạm thời unavailable | Work → retry delay → Work | Bounded retry, backoff, alert |
| Quorum poison message quá delivery limit | Source quorum → DLX → DLQ | Điều tra root cause, không hot loop |
| Expired business event | Source → DLX → expiry archive | Có thể ghi audit, không mặc định replay |
| Fraud/security event | Source → restricted DLQ | Least-privilege, audit, retention |
| Manual operator replay | DLQ consumer → publish xác nhận → destination | Idempotency, eventId không đổi, audit |

Nếu DLQ consumer **tự động đọc và publish ngược về work queue mọi message**, nó có thể trở thành **infinite retry loop**, nhất là khi lỗi không thể sửa bằng retry.

### 14.1. Replay an toàn từ DLQ

Quy trình thường gồm:

1. Xác định `eventId`/`aggregateId`, `x-death.reason` và lịch sử.
2. Xác định nguyên nhân: bug trong producer, schema mismatch, target outage, DB deadlock, poison event, permission hay queue policy.
3. Xác minh còn hợp lệ theo business state hiện tại; event cũ có thể không nên chạy lại.
4. Chọn destination và routingKey rõ ràng; không tự đoán dựa vào `x-death`.
5. Publish bằng một publisher **có confirms và mandatory routing checks**.
6. Chỉ ACK/xóa message ở DLQ khi có bằng chứng tái publish phù hợp.
7. Giữ `eventId` ổn định để consumer chống trùng; tạo riêng `replayAttemptId` và audit record.
8. Nếu publish ACK bị mất, outcome UNKNOWN: retry có thể trùng, nên consumer idempotent.
9. Kiểm tra thứ tự nghiệp vụ/version nếu replay event cũ tới queue đang có events mới.
10. Ghi operator, thời gian, ticket và lý do replay.

**Không purge DLQ** chỉ để làm queue length trở lại zero mà chưa có quy trình xử lý.

### 14.2. Vì sao republish của ứng dụng khác DLX?

Nếu app đọc DLQ rồi gọi `basicPublish`, đó là **publish attempt mới do application khởi tạo**. Nó không tự tạo một lần `x-death` mới vì `x-death` là metadata broker gắn khi **dead-lettering** xảy ra.

Nếu app tạo message mới từ body/properties, cũng phải quyết định có giữ metadata cũ hay chuyển sang headers audit riêng. Đừng coi `x-death.count` bằng số lần app replay.

## 15. Failure matrix: chứng minh topology thực sự hoạt động

| ID | Điều kiện/lỗi | Kết quả có thể | Oracle |
|---|---|---|---|
| **F-00** | Reject(false), DLX direct, binding đúng | DLQ nhận message | `x-death.reason=rejected`, đúng eventId |
| **F-01** | Source có DLX nhưng DLQ chưa khai báo/bind | Không có queue đích | **Không** coi “đã reject” là DLQ saved |
| **F-02** | DLX name sai hoặc exchange chưa tồn tại khi dead-letter | Message có thể bị drop | Alert topology, test routing |
| **F-03** | Dead-letter routing key sai | Message không vào DLQ mong đợi | Kiểm bind và DLQ |
| **F-04** | `basicReject(tag,true)` | Requeue source, chưa DLQ | Source Unacked/Ready và redelivery |
| **F-05** | `basicAck` | Không DLQ | Message hoàn tất |
| **F-06** | Per-message TTL hết hạn | Dead-letter expired | `x-death.reason=expired` |
| **F-07** | Entire queue `x-expires` | Queue xóa, messages không dead-letter | Test resource deletion trên lab |
| **F-08** | `max-length + drop-head` | Message cũ bị dead-letter | `x-death.reason=maxlen` |
| **F-09** | `max-length + reject-publish` | New publish bị reject | Publisher confirm NACK/flow; không mặc định DLQ |
| **F-10** | Quorum vượt delivery-limit | Dead-letter hoặc discard | `x-death.reason=delivery_limit` nếu đã vào DLQ |
| **F-11** | Default dead-letter, target down | Có rủi ro mất trong transfer | Không hứa at-least-once |
| **F-12** | Source quorum at-least-once, target down | Source retain pending, retry sau recover | Target eventual receive; source backlog |
| **F-13** | At-least-once DLX, target confirm bị mất | Có thể duplicate ở DLQ | Idempotency by eventId |
| **F-14** | Chuyển `overflow=drop-head` khi còn pending | Pending có thể bị xóa | Policy change được chặn/cảnh báo |
| **F-15** | DLX fanout hai targets, một target reject | Partial target success/pending theo strategy | Đếm eventId ở từng DLQ |
| **F-16** | DLX tự route vòng về source | Dead-letter cycle | Broker cycle detection và không tạo vòng vô hạn |
| **F-17** | Operator replay không dùng confirm | Outcome không rõ/lost risk | Thiết kế republish confirm-first |
| **F-18** | DLQ max-length/TTL quá nhỏ | Dead letters có thể bị loại ở đích | Retention policy, alerts |
| **F-19** | Consumer lỗi schema, Spring AUTO requeue mặc định | Hot retry thay vì DLQ | `AmqpRejectAndDontRequeueException` hoặc error policy |
| **F-20** | Duplicate logical event trong DLQ | Có thể trùng do retries | Unique eventId/replay idempotency |

### 15.1. Test “DLX tồn tại” chưa đủ

Một integration test chỉ kiểm `exchangeDeclarePassive("orders.dlx")` mà không kiểm binding tới DLQ **không chứng minh message sẽ đến DLQ**.

Tối thiểu phải:

1. Publish một message có `eventId` duy nhất.
2. Đợi publisher confirm ban đầu nếu dùng confirmations.
3. Reject `requeue=false` ở source.
4. Đợi đúng message xuất hiện ở DLQ.
5. Kiểm `x-death.queue` và `x-death.reason`.
6. ACK DLQ sau khi đã thu thập kết quả.
7. Có negative tests khi thiếu binding và khi target unavailable.

### 15.2. Không đánh giá test bằng Ready=0 đơn lẻ

`source Ready=0` có thể nghĩa là:

- Consumer đang giữ Unacked.
- Message đã ACK bình thường.
- Message đã expired.
- Message đã dead-letter tới DLQ.
- Message bị drop vì topology hỏng hoặc queue policy.
- Message chưa từng được route vào source.

**Oracle phải có message identity + source + reason + target**. Nếu bài test có hai nguồn cùng đẩy về một DLQ, phải phân biệt `x-death.queue` tương ứng.

## 16. Quan sát và cảnh báo

### 16.1. Broker metrics

| Metric/quan sát | Câu hỏi |
|---|---|
| Source `messages_ready` | Work queue đang tồn backlog? |
| Source `messages_unacknowledged` | Consumer đã nhận nhưng chưa ACK? |
| DLQ `messages_ready` | Bao nhiêu dead letters chờ triage? |
| DLQ `messages_unacknowledged` | Triage consumer có đang giữ message không? |
| DLQ oldest message age | Có event lỗi nằm lâu chưa xử lý? |
| Dead-letter reasons | `rejected`, `expired`, `maxlen`, `delivery_limit` tỷ lệ bao nhiêu? |
| Dead-letter transfer failures | DLX thiếu route, target unavailable/reject? |
| Quorum source pending dead letters | At-least-once transfer có bị backlog không? |
| Publisher confirms/returns | Publish ban đầu có route/ACK phù hợp? |
| Queue overflow/disk/memory alarms | DLQ hoặc source có sắp chạm giới hạn? |
| Retry/replay attempts | Có reprocessing loop hoặc storm không? |
| Event idempotency duplicates | Dead-letter/replay có tạo side effects trùng không? |

Tên metric cụ thể tùy RabbitMQ exporter và instrumentation; đừng khẳng định mọi tên trong bảng là metric built-in. Tránh dùng `messageId` làm Prometheus label cardinality cao; đưa eventId vào logs/traces có giới hạn truy cập.

### 16.2. Các lệnh read-only trên vhost lab

```bash
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_queues -p / name type durable messages_ready messages_unacknowledged
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key
rabbitmqctl list_policies -p /
```

Dấu `\` ở cuối dòng (nếu dùng tiếp dòng trong Bash) không áp dụng nguyên trạng cho Windows PowerShell. Các tên cột của CLI có thể khác theo RabbitMQ version; kiểm `--help` khi cần.

**Không dùng `purge`, `delete` hoặc `down -v` để “kiểm tra” DLQ**. Đó là thao tác phá dữ liệu và không tạo dead-letter.

### 16.3. Lập cảnh báo theo nguyên nhân, không chỉ số lượng

Ví dụ vận hành:

- `dead_letter_rejected_rate` tăng đột biến: có thể bug schema/consumer.
- `dead_letter_expired_rate` tăng: producer gửi quá nhanh hoặc consumer không đáp ứng TTL.
- `dead_letter_delivery_limit_rate` tăng: poison retry loop/consumer crash.
- `dlq_oldest_age` vượt SLO: triage backlog.
- Quorum source pending dead letters tăng dù DLQ Ready=0: target routing/confirm có thể lỗi.
- Một DLX route vào nhiều DLQs nhưng chỉ một đích có eventId: kiểm target availability/overflow và strategy.

### 16.4. Truy vết một dead letter

Log nên có:

```json
{
  "eventId": "E-101",
  "sourceQueue": "orders.work",
  "deadLetterExchange": "orders.dlx",
  "deadLetterRoutingKey": "dead.orders",
  "deadLetterTarget": "orders.dlq",
  "deadLetterReason": "rejected",
  "consumer": "orders-worker",
  "businessErrorCode": "INVALID_SCHEMA",
  "replayAttemptId": null
}
```

Đừng mặc định ghi toàn bộ payload vào log khi chứa PII, bí mật hoặc dữ liệu thanh toán.

## 17. Bảo mật và data retention của DLQ

DLQ thường giữ **dữ liệu lỗi mà đường chính chưa xử lý**. Đôi khi đó chính là dữ liệu nhạy cảm nhất: token sai format, request body không hợp lệ, payload chứa thông tin khách hàng, hoặc message bị poison.

Cần:

- Vhost và user permissions riêng phù hợp.
- TLS cho client/broker, secrets không hardcode production.
- DLQ retention có chủ đích (TTL/limits theo data policy), hiểu rằng retention có thể loại messages.
- Mã hóa dữ liệu nhạy cảm theo quy định hệ thống.
- Hạn chế ai được dùng Management UI `Get messages`.
- Audit xem, tải, replay và purge messages.
- Không route message giữa các tenants vượt ranh giới phân quyền.
- Data minimization: nếu cần audit lâu dài, cân nhắc lưu metadata/hash thay vì toàn payload.
- Quota để lỗi hàng loạt không ăn hết disk khiến broker bị alarm.

**DLQ không phải kho lưu trữ vĩnh viễn**. Nếu yêu cầu retention dài hạn/audit không mất, cần chiến lược bền và backup riêng, không chỉ `x-message-ttl=-1` hoặc bỏ TTL.

## 18. Bài tập thực hành

### Bài A — Vẽ DLX và DLQ

Cho:

```text
Queue A: invoices.work
DLX: invoices.failed.exchange (direct)
DLQ: invoices.parking
Dead-letter routing key: invoice.failed
```

Hãy vẽ tối thiểu:

1. Publisher exchange → queue A.
2. Queue A → DLX khi reject false.
3. Binding DLX → DLQ với routingKey phù hợp.
4. Consumer bình thường và consumer/triage của DLQ.

**Đáp án gợi ý:** DLX là **exchange**; DLQ là **queue**; cần cả source config và binding.

### Bài B — Nhận diện trigger

Các trường hợp nào tự dead-letter?

1. `basicAck(tag,false)`.
2. `basicReject(tag,false)`.
3. `basicNack(tag,false,true)`.
4. Message hết `x-message-ttl`.
5. Queue hết `x-expires`.
6. Queue `max-length + drop-head` làm loại message cũ.
7. Quorum message vượt delivery-limit.
8. Publisher `mandatory=true` nhận `basic.return` vì không có binding.

**Đáp án:** (2), (4), (6), (7) là các trường hợp có thể kích hoạt dead-letter nếu broker/source config phù hợp; (1), (3), (5), (8) không tạo DLX trực tiếp.

### Bài C — Có DLX nhưng không có DLQ

Một source queue có `dead-letter-exchange=orders.dlx`. Exchange đã tồn tại, nhưng chưa bind queue đích nào.

1. `basicReject(tag,false)` có tự tạo `orders.dlq` không?
2. Có bảo đảm message vẫn nằm ở source không?
3. Làm sao để sửa topology mà không thay code business handler?
4. Test oracle phải kiểm những gì?

### Bài D — TTL và queue expiry

Một queue có `x-message-ttl=5000` và `x-expires=60000`.

1. Message chưa được consume có thể dead-letter vì TTL khi nào?
2. Khi cả queue bị xóa vì không sử dụng đủ lâu, messages còn lại có được dead-letter không?
3. TTL của message gốc có tiếp tục tác động trong DLQ sau dead-letter không?
4. DLQ có thể đặt TTL riêng không, và hậu quả retention là gì?

### Bài E — Giải thích x-death

Một message trong DLQ có:

```text
x-death:
  - queue: orders.retry.wait
    reason: expired
    count: 2
  - queue: orders.work
    reason: rejected
    count: 2
```

Hãy giải thích:

- Có thể suy đã có bao nhiêu dead-letter events theo từng cặp queue/reason?
- Có được suy consumer handler đã chạy đúng bốn lần không?
- Nếu application publish lại một message mới, lịch sử có luôn được tự động cập nhật như broker DLX không?

**Đáp án:** `count` nén theo queue/reason; không phải số lần handler chạy hay số attempts của ứng dụng.

### Bài F — Một DLX, hai DLQs

Thiết kế `fanout` DLX route một dead letter tới `parking.dlq` và `audit.dlq`. Nếu audit target đầy và reject, hãy mô tả khác biệt giữa default at-most-once và source quorum at-least-once về partial success, pending và duplicate.

### Bài G — Khi nào dùng policy?

Một nhóm đã hardcode `x-dead-letter-exchange=legacy.dlx` lúc queue creation, nay muốn dùng `orders.dlx` qua policy.

1. Nếu thêm policy, giá trị nào có ưu tiên?
2. Vì sao redeclare cùng queue với x-arguments khác có thể fail?
3. Kế hoạch migration/config nên như thế nào?
4. Vì sao không được tự ý xóa queue production để thay argument?

### Bài H — Spring exception và requeue

Một listener Spring AUTO throw `RuntimeException` khi schema sai. Message liên tục redeliver mà không vào DLQ.

1. Tại sao có thể xảy ra?
2. `AmqpRejectAndDontRequeueException` giải quyết phần nào?
3. Ngoài exception, còn cần cấu hình topology nào?
4. Retry tạm thời nên thiết kế khác retry cho schema vĩnh viễn ra sao?

### Bài I — Quorum at-least-once DLX

Source quorum dùng `dead-letter-strategy=at-least-once`, `overflow=reject-publish`. Target DLQ không có online quorum.

1. Source có thể giữ dead letters pending không?
2. Chúng chiếm queue limits không?
3. Nếu target đã nhận nhưng confirm bị mất, duplicate có thể xuất hiện không?
4. Nếu đổi `overflow=drop-head` trong lúc pending, rủi ro gì?
5. DLQ consumer cần idempotency vì sao?

### Bài J — Kiểm tra và replay

Thiết kế runbook cho 100 message `reason=rejected` do schema v2 chưa được consumer hỗ trợ. Nêu cách:

- Xác định schema version nào lỗi.
- Sửa consumer/producer đúng nguồn.
- Xác minh eventId và business state trước replay.
- Publish có confirms và mandatory routing check.
- ACK DLQ **sau** bằng chứng republish thích hợp.
- Ghi audit/replayAttemptId, idempotency, ordering theo aggregate.
- Dừng batch nếu NACK/RETURN hoặc downstream quá tải.

## 19. Các câu hỏi thường gặp

### 19.1. DLX có phải là queue lưu message lỗi không?

Không. DLX là **exchange**: message được broker republish qua đó, rồi định tuyến theo bindings. DLQ mới là queue giữ message.

### 19.2. Có thể tạo queue tên orders.dlx không?

Có thể đặt tên queue như vậy, nhưng tên không biến nó thành exchange. `dead-letter-exchange=orders.dlx` đòi **exchange** có tên đó. Queue trùng tên không thay thế được exchange.

### 19.3. Có nhất thiết đặt tên queue là *.dlq không?

Không. `orders.parking` vẫn là dead-letter destination nếu được bind đúng DLX. Tên chỉ hỗ trợ vận hành và nhận diện.

### 19.4. Một DLX có thể phục vụ nhiều source queues không?

Có. Nhiều source queues có thể dùng cùng exchange; dùng routing key/topic pattern/headers để chia queue đích. Cần kiểm tra thông tin x-death để biết message đến từ queue nào.

### 19.5. Một dead letter có thể đến nhiều queues không?

Có. DLX như exchange thông thường có thể fanout tới nhiều queues theo bindings. Mỗi target có retention và availability riêng.

### 19.6. Reject với requeue=true có làm message vào DLQ không?

Không ngay. Nó trả message về source. Về sau quorum delivery-limit có thể kích hoạt DLX tùy version/policy, nhưng không đồng nghĩa mọi requeue tạo dead letter.

### 19.7. Queue bị xóa có chuyển messages sang DLQ không?

Không. Xóa resource/purge và queue expiry không phải cách làm dead-letter; cần backup/recovery hoặc quy trình migration khác.

### 19.8. Publisher confirm ACK có đảm bảo dead letter đã đến DLQ không?

Không. Confirm của publisher ban đầu nói về **publish ban đầu**. Dead-lettering diễn ra sau đó qua cơ chế nội bộ riêng, có semantics an toàn riêng.

### 19.9. Vì sao DLQ trống dù work queue bị reject?

Kiểm tra source DLX config, policy override, exchange existence, routing key, binding, target type/availability, quyền, queue TTL/overflow và sự kiện thực sự đã `requeue=false` hay chưa. `DLQ Ready=0` còn có thể vì DLQ consumer đã đọc/ACK.

### 19.10. Quorum at-least-once có làm DLQ exactly-once không?

Không. Retry nội bộ khi confirm mơ hồ có thể tạo duplicate. Cần consumer idempotency và eventId ổn định.

### 19.11. DLQ có thể tự động quay lại work queue không?

Chỉ khi có topology/retry policy hoặc application xử lý rõ ràng. Một queue DLQ riêng tự nó **không có tính năng “retry back”**.

### 19.12. Có nên dùng DLX để gửi mọi message lỗi sang một queue chung?

Tùy security, retention và năng lực vận hành. Một DLQ chung quá lớn khó phân loại, dễ chứa payload nhạy cảm của nhiều nhóm và trở thành bottleneck. Cần phân vùng theo service/tenant/severity khi phù hợp.

## 20. Checklist triển khai

- [ ] Đã xác định source queue, DLX **exchange**, DLQ **queue** và bindings rõ ràng.
- [ ] Cấu hình `dead-letter-exchange` nằm tại **source queue**, không nhầm với queue đích.
- [ ] Có `dead-letter-routing-key` phù hợp exchange type/bindings; biết hành vi mặc định khi bỏ qua.
- [ ] DLX và DLQ đã tồn tại lúc cần dead-letter; có monitoring cho topology drift.
- [ ] Production ưu tiên RabbitMQ policy; hiểu precedence với hard-coded `x-arguments`.
- [ ] Không redeclare queue đang có với arguments không tương thích rồi kỳ vọng broker tự migrate.
- [ ] RabbitMQ user có quyền configure/read/write cần thiết, không cấp quá rộng.
- [ ] Consumer phân biệt ACK, reject no-requeue, nack và requeue đúng nghĩa.
- [ ] Không dùng `basicNack(requeue=true)` vô hạn khi payload vĩnh viễn lỗi.
- [ ] Biết message TTL khác queue TTL; x-expires không dead-letter nội dung queue.
- [ ] Đã kiểm tra max-length/overflow và target DLQ capacity.
- [ ] Đã đọc `x-death` và biết `count` không phải số lần handler retry.
- [ ] Có alert cho reason rejected/expired/maxlen/delivery_limit và DLQ oldest age.
- [ ] Không dùng publisher confirm ban đầu để khẳng định DLX transfer thành công.
- [ ] Nếu yêu cầu at-least-once transfer, đánh giá source quorum, strategy và reject-publish.
- [ ] Khi quorum DLX at-least-once, biết pending dead letters tốn tài nguyên và có duplicate.
- [ ] Không đổi at-least-once → at-most-once hoặc reject-publish → drop-head khi pending chưa đánh giá.
- [ ] Có DLQ retention, triage/replay workflow, audit và quyền truy cập an toàn.
- [ ] Replay với eventId ổn định, publisher confirms, returns checks và consumer idempotency.
- [ ] Không tạo DLX cycle vô hạn, retry queues có max attempts/backoff.
- [ ] Đã test reject false, expired TTL, no-binding, target unavailable và duplicate.
- [ ] Lab sử dụng queue/exchange suffix riêng, không purge/xóa production.
- [ ] Không ghi secrets/PII vào logs hoặc metrics labels cardinality cao.
- [ ] Có quy trình backup/DR nếu DLQ chứa bằng chứng cần lưu dài hạn.

## 21. Tổng kết và tài liệu tham khảo

**Sáu kết luận quan trọng:**

1. **DLX không phải DLQ.** DLX là một exchange bình thường, được broker dùng để route message đã dead-letter; DLQ là queue đích do ứng dụng tạo và bind. Chỉ khai báo DLX **không tự tạo DLQ**.
2. **Dead-lettering cần trigger hợp lệ:** `reject/nack(requeue=false)`, message TTL, queue length overflow hoặc quorum delivery-limit. ACK, requeue thường và queue expiry **không tự đưa message vào DLQ**.
3. **Topology và routing quyết định kết quả:** dead-letter-exchange ở source, dead-letter-routing-key và binding tại target; một DLX có thể route tới 0, 1 hoặc nhiều queues.
4. **`x-death` ghi dấu nguyên nhân và nguồn**, nhưng không đồng nghĩa số lần business handler chạy; consumer/replay phải bảo toàn `eventId` và idempotency.
5. **Dead-lettering mặc định không bảo đảm an toàn chuyển tiếp at-least-once.** Source quorum có thể bật at-least-once DLX với cấu hình thích hợp nhưng phải xử lý pending, duplicate, backlog và policy changes.
6. **DLQ là công cụ vận hành, không phải hệ thống retry tự động.** Cần phân biệt parking, retry delay, audit; có retention, kiểm tra topology, replay có confirm và runbook xử lý lỗi.

Tài liệu chính thức nên đọc theo phiên bản RabbitMQ và Spring AMQP thực tế:

1. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): định nghĩa DLX, bốn trigger, policy vs x-arguments, routing, x-death, safety và dead-letter cycle.
2. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): at-least-once dead-lettering, delivery-limit, internal confirms, pending retention và RabbitMQ 4.3+ delayed retry.
3. [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL vs queue TTL, per-message expiration và expiry semantics.
4. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): overflow `drop-head`/`reject-publish`, max-length và dead-lettering.
5. [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout routing và default exchange.
6. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): reject/nack, requeue, delivery tags, publisher confirms.
7. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failure, retry, duplicate và at-least-once processing conditions.
8. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel lifecycle, basicGet, ack/nack, confirms.
9. [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): vhosts và quyền configure/read/write cho queue/exchange.
10. [Spring AMQP — Declaring Exchanges, Queues and Bindings](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): QueueBuilder, Declarables, RabbitAdmin và topology.
11. [Spring AMQP — Listener Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `AmqpRejectAndDontRequeueException`, conditional reject và DLQ.
12. [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): ACK timing, rollback/requeue và giới hạn phối hợp DB.
13. [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): Spring AUTO/MANUAL, requeue/reject và error policy.

Hiểu chính xác **DLX là cơ chế của broker dùng exchange để định tuyến** còn **DLQ là queue thật để lưu và xử lý thông điệp lỗi** giúp tránh hai nhầm lẫn lớn nhất: tưởng reject tự có nơi lưu, và tưởng có DLQ thì chắc chắn không mất message. Một thiết kế tốt phải kiểm chứng cả **trigger, source policy, exchange routing, queue destination, mức an toàn chuyển tiếp và quy trình replay** — không chỉ dựa vào tên của một queue.
