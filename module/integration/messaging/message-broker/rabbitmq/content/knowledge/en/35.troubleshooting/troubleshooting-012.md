# DLX không nhận được dữ liệu và kiểm tra đường dead lettering trong RabbitMQ

Trong một hệ thống xử lý đơn hàng, producer Java gửi sự kiện `orders.created` vào queue `orders.process`. Khi xử lý lỗi, consumer báo đã ném exception nhưng queue `orders.dlq` vẫn trống. Người vận hành kiểm tra thấy exchange `orders.dlx` tồn tại, nên kết luận RabbitMQ bị lỗi dead lettering. **Kết luận đó chưa đủ căn cứ**: message có thể đang được `requeue=true`, đã ACK trước khi lỗi xảy ra, queue không áp dụng policy DLX, routing key không khớp binding, message vẫn chưa hết TTL, hoặc broker đã thử gửi sang DLX nhưng đích không còn khả dụng.

Bài thuộc chương **Chẩn đoán sự cố** của module RabbitMQ, hướng tới các hệ thống AMQP 0-9-1 dùng Java Client hoặc Spring AMQP. Ta sẽ truy ngược **toàn bộ đường đi từ nguyên nhân dead-letter đến queue đích**, phân biệt sự cố cấu hình với tính chất delivery của broker, đọc `x-death`, sử dụng CLI/Management API và thiết kế bài kiểm thử có message IDs xác định. Các ví dụ dùng semantics RabbitMQ **4.4**; cần xác minh phiên bản và queue type thực tế trước khi thao tác trên production.

> **Nguyên tắc điều tra:** Queue DLQ trống không tự chứng minh message chưa từng được dead-letter. Muốn kết luận phải kiểm lần lượt **trigger → effective DLX configuration → exchange tồn tại → routing key/bindings → target queue availability → durability/confirmation → consumer hoặc TTL trên DLQ**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Liệt kê chính xác các nguyên nhân khiến RabbitMQ đưa message vào dead-letter exchange.
2. Phân biệt `basic.ack`, `basic.reject`, `basic.nack(requeue=true/false)`, channel close và consumer exception.
3. Xác định một queue đang áp dụng DLX từ **policy**, **queue declaration x-arguments** hay operator policy khác.
4. Kiểm vhost, exchange type, routing key, binding key, target queue và user permissions theo đúng thứ tự.
5. Giải thích vì sao exchange DLX tồn tại nhưng message vẫn không đến DLQ.
6. Chẩn đoán TTL trễ vì message chưa ở đầu queue, và phân biệt **message TTL** với **queue TTL**.
7. Đọc `x-death`/`x-first-death-*`/`x-last-death-*` để xác định source queue và lý do dead-letter.
8. Phân tích quorum queue `delivery-limit`, at-most-once và at-least-once dead lettering.
9. Viết Java Client lab để tạo topology, publish persistent message với confirms, `basicNack(false,false)` và kiểm DLQ.
10. Cấu hình Spring AMQP để exception thực sự dẫn đến **reject without requeue**, tránh retry/requeue vô hạn.
11. Phân biệt broker DLX với application-level republish/recoverer.
12. Thiết kế runbook, metrics, checklist kiểm chứng và thử nghiệm lỗi an toàn.

## 2. Sơ đồ dòng dữ liệu: DLX không phải một queue

```mermaid
flowchart LR
    P["Publisher Java/Spring"] -->|basic.publish| X{{"orders.events<br/>direct/topic exchange"}}
    X -->|binding orders.created| Q[("orders.process<br/>source queue")]
    Q --> C["Consumer"]
    C -->|"success + basic.ack"| OK["Business done"]
    C -->|"basic.reject / basic.nack<br/>requeue=false"| D{{"orders.dlx<br/>DL exchange"}}
    Q -. "TTL expired, maxlen, quorum delivery_limit" .-> D
    D -->|"binding dead.orders"| DLQ[("orders.dlq<br/>target queue")]
    C -->|"basic.nack(requeue=true)"| Q
    DLQ --> W["DLQ inspector / recovery worker"]
```

**DLX (Dead Letter Exchange) là một exchange bình thường**, có thể là `direct`, `topic`, `fanout` hoặc `headers`. DLQ (Dead Letter Queue) là **queue được bind** vào exchange đó. DLX không tự lưu message; exchange chỉ route message tới những queue có binding phù hợp. Nếu **không có queue đích phù hợp**, việc tạo DLX thôi chưa đủ.

| Thành phần | Ví dụ | Vai trò và câu hỏi cần hỏi |
| --- | --- | --- |
| Source queue | `orders.process` | Message có thực sự vào đây không? Queue thuộc vhost nào? |
| DLX name | `orders.dlx` | Giá trị effective `dead-letter-exchange` của **source queue** là gì? |
| Exchange type | `direct` | Loại exchange nào quyết định cách match routing key? |
| Dead-letter routing key | `dead.orders` | Queue có `dead-letter-routing-key` hay giữ routing key gốc? |
| DLQ binding | `orders.dlx → orders.dlq`, key `dead.orders` | Binding khớp với key message dead-letter không? |
| Target queue | `orders.dlq` | Có tồn tại, đủ quorum, còn capacity, không bị consumer xóa ngay? |
| Source client | `orders-worker` | Consumer đã ACK, NACK với `requeue=false` hay chỉ ném exception? |

**Lưu ý về namespace:** DLX và source queue đều thuộc **một virtual host** trong cơ chế dead lettering của RabbitMQ; không thể cấu hình DLX name ở vhost `orders` rồi kỳ vọng nó tìm exchange cùng tên ở vhost `/`. Muốn chuyển messages liên vhost/cluster, cần một cơ chế tích hợp riêng như Shovel/Federation/bridge.

## 3. Bốn điều kiện dead-letter — và những điều kiện không phải

Theo RabbitMQ 4.4, một message đang trong queue có thể được dead-letter khi:

| Trigger | Điều kiện thực tế | Giá trị `x-death.reason` |
| --- | --- | --- |
| Consumer reject | `basic.reject(deliveryTag, requeue=false)` hoặc `basic.nack(deliveryTag, multiple, requeue=false)` | `rejected` |
| Message TTL | Message hết hạn theo `x-message-ttl`/policy hoặc thuộc tính `expiration` | `expired` |
| Queue max length | Message bị loại vì queue đạt giới hạn `max-length`/`max-length-bytes` với cơ chế phù hợp | `maxlen` |
| Quorum delivery limit | Message của quorum queue vượt ngưỡng số lần giao lại (`delivery-limit`) | `delivery_limit` |

**Không được suy ra có DLX chỉ vì các hiện tượng sau:**

- `basic.ack`: message được consumer xác nhận, broker gỡ khỏi queue **không dead-letter**.
- `basic.nack(requeue=true)` hay `basic.reject(requeue=true)`: message được trả về **cùng queue**, không phải DLX.
- Consumer process crash/channel close khi delivery chưa ACK: thường message được **requeue**, không dead-letter chỉ vì connection mất.
- Một Java method ném `RuntimeException`: RabbitMQ **không tự hiểu exception của ứng dụng**; container/client phải gửi NACK/REJECT với tham số thích hợp.
- Xóa **toàn bộ queue** vì queue TTL `x-expires` hoặc thao tác `queue.delete`: các message trong queue **không được dead-letter hàng loạt** chỉ vì queue bị xóa.
- Publisher gửi tới exchange không route được vào source queue: message **chưa bao giờ ở source queue** để phát sinh dead-letter.
- DLQ consumer đã ACK message: DLQ hiện trống **không có nghĩa message chưa tới DLQ**.

RabbitMQ 4.x quorum queues cũng có cơ chế delayed retries riêng; không đồng nhất nó với việc tất cả message bị requeue đều đi qua DLX. Các điều kiện ở bảng là bốn nguyên nhân dead-letter được broker công bố. Tham khảo: <https://www.rabbitmq.com/docs/dlx>.

### 3.1. Bảng ACK/NACK cho Java AMQP 0-9-1

| Lệnh consumer | Message sau lệnh | Có tạo dead-letter event? |
| --- | --- | --- |
| `basicAck(tag, false)` | Xóa delivery đã ACK khỏi nguồn | **Không** |
| `basicNack(tag, false, true)` | Requeue lại nguồn nếu broker có thể | **Không**, nhưng có thể redeliver |
| `basicNack(tag, false, false)` | Reject delivery, không requeue | **Có**, nếu DLX cấu hình; nếu không có thể bị drop |
| `basicReject(tag, false)` | Reject một delivery, không requeue | **Có**, nếu DLX cấu hình |
| `basicReject(tag, true)` | Requeue delivery | **Không** |
| `basicNack(tag, true, false)` | Reject nhiều unacked deliveries đến tag | **Có thể nhiều message được DLX** |
| Channel/connection close khi chưa ACK | Broker requeue unacked deliveries theo semantics | **Không mặc nhiên** |

**Cảnh báo:** `multiple=true` không có nghĩa “thử nhiều lần”. Nó áp dụng một ACK/NACK cho **toàn bộ unacked delivery tags trước hoặc bằng tag** trên channel. Trong sự cố, dùng nhầm `basicNack(tag, true, false)` có thể đẩy hàng loạt message sang DLQ.

### 3.2. DLX không phải application retry handler

Một listener có thể bắt exception rồi **ACK** message sau khi ghi log và phát một event khác. Trường hợp này không có broker dead-letter event, và `x-death` sẽ không xuất hiện tự động. Ngược lại, Spring AMQP `RepublishMessageRecoverer` có thể publish một **message mới** tới error exchange qua RabbitTemplate, nhưng đó là **application-level republish**, không nhất thiết là broker `x-death`. Khi debug, cần xác định **ai thực sự publish** message vào DLQ.

## 4. Cây quyết định chẩn đoán DLQ trống

```mermaid
flowchart TD
    S["DLQ không có dữ liệu"] --> A{"Message thật sự vào<br/>source queue?"}
    A -->|"Không"| B["Kiểm publisher confirms/returns,<br/>exchange binding nguồn, vhost"]
    A -->|"Có"| C{"Dead-letter trigger<br/>đã thực sự xảy ra?"}
    C -->|"Không"| D["ACK? requeue=true?<br/>TTL chưa tới head? queue TTL?"]
    C -->|"Có"| E{"Source queue có effective<br/>dead-letter-exchange?"}
    E -->|"Không"| F["Policy không match, bị x-args<br/>override, sai vhost/priority"]
    E -->|"Có"| G{"DL exchange tồn tại<br/>và đúng loại?"}
    G -->|"Không"| H["Sửa topology có kiểm soát;<br/>at-most-once có thể đã mất"]
    G -->|"Có"| I{"Routing key match<br/>binding tới DLQ?"}
    I -->|"Không"| J["Kiểm DL routing key gốc/<br/>explicit + direct/topic rules"]
    I -->|"Có"| K{"Target queue sẵn sàng,<br/>không đầy/bị consumer lấy?"}
    K -->|"Không"| L["Kiểm queue depth, consumers,<br/>limit, quorum, TTL"]
    K -->|"Có"| M["Đối chiếu x-death, broker metrics,<br/>IDs, dead-letter strategy"]
```

**Thứ tự điều tra có ích:** Ưu tiên quan sát **trạng thái hiện hành** bằng lệnh đọc/Management UI, sau đó mới tạo test message trên vhost lab. Không sửa policy rộng, purge queue hoặc vô hiệu hóa consumer production chỉ để “thấy DLQ có message”.

## 5. Phân biệt đường publish ban đầu với đường dead lettering

```text
Initial publish:
  producer -> orders.events (key orders.created)
           -> source queue orders.process

Broker dead letter:
  source queue orders.process -> orders.dlx (key dead.orders)
                              -> queue orders.dlq
```

Đó là **hai lần route qua hai exchanges**. Publisher confirm từ lần publish ban đầu chỉ xác nhận broker đã xử lý publish trong phạm vi broker/queue semantics, **không** tự bảo đảm một sự kiện dead-letter tương lai sẽ đến target queue. `mandatory=true` trên publish ban đầu cũng **không tự áp dụng** cho việc dead-letter nội bộ.

Nếu mã nguồn dùng `basicPublish("", "orders.process", ...)` qua **default exchange**, source message vẫn có thể có routing key là `orders.process`. Nếu source queue **không đặt `dead-letter-routing-key`**, broker có thể tiếp tục dùng routing key cũ `orders.process` để route tại DLX, dù developer nghĩ nó sẽ tự thành `dead.orders`.

### 5.1. Ví dụ sai binding phổ biến

| Thành phần | Đang cấu hình | Kết quả |
| --- | --- | --- |
| Source queue DLX | `orders.dlx` | Hợp lệ nếu exchange tồn tại lúc dead-letter |
| Source queue DL routing key | *Không đặt* | Giữ key gốc `orders.created` |
| DLX type | `direct` | So khớp **chính xác** |
| DLQ binding | `dead.orders` | **Không khớp** `orders.created` |
| DLQ depth | 0 | Không đủ để kết luận broker chưa reject |

**Khắc phục nhỏ nhất** là (A) dùng policy `dead-letter-routing-key=dead.orders` cho source queue, hoặc (B) đổi binding của DLQ để match key thật `orders.created`. Chọn một phương án theo contract hiện hành và kiểm cả các routing keys khác; không sửa cả hai tùy tiện.

### 5.2. Với fanout/topic exchange

- `fanout` bỏ qua routing key trong quyết định route; chỉ cần DLQ có binding, nhưng vẫn phải kiểm exchange/vhost và target availability.
- `direct` chỉ match key chính xác; phân biệt `dead.order` và `dead.orders`.
- `topic` dùng các từ phân tách bởi dấu chấm, `*` cho một từ và `#` cho không hoặc nhiều từ; `dead.orders` sẽ match `dead.*` nhưng không nhất thiết match `dead.order.#`.
- `headers` dùng header matching, không phải routing key pattern; lỗi thường ở binding arguments/header types.
- Nếu source message có nhiều routing keys nhờ `CC`/routing extensions, việc **không đặt explicit dead-letter-routing-key** có thể giữ các keys được áp dụng; khi đặt explicit key, broker thay đổi routing-key và làm thay đổi `CC`/`BCC` theo rules tương ứng.

Đặt `dead-letter-routing-key` rõ ràng khi muốn đường DLX độc lập với routing key của producer. Không tự tin vào tên queue đích như một binding ngầm, trừ khi dùng default exchange và routing semantics đúng.

## 6. Kiểm tra effective DLX: policy, x-arguments và thứ tự ưu tiên

Một lỗi thường gặp: đội vận hành tạo policy `dead-letter-exchange=orders.dlx` và nhìn thấy policy trong danh sách nhưng **source queue thực tế không nhận policy**. Nguyên nhân có thể là pattern sai, policy có ưu tiên thấp hơn policy khác, queue thuộc vhost khác hoặc client đã hardcode `x-dead-letter-exchange` khi tạo queue.

### 6.1. Kiểm trên broker bằng CLI — chỉ đọc

```bash
# Chạy bằng operator có quyền trên RabbitMQ LAB hoặc production read-only.
# Thay tên vhost theo service thực tế, không mặc định dùng /.
rabbitmqctl list_vhosts
rabbitmqctl list_queues -p orders_lab \
  name type durable arguments policy operator_policy \
  messages_ready messages_unacknowledged consumers

# Chính sách trong vhost cần điều tra:
rabbitmqctl list_policies -p orders_lab
rabbitmqctl list_operator_policies -p orders_lab

# Exchanges và bindings CÙNG vhost:
rabbitmqctl list_exchanges -p orders_lab name type durable
rabbitmqctl list_bindings -p orders_lab \
  source_name destination_name destination_kind routing_key arguments
```

Đầu ra minh họa:

```text
source queue:
 name              arguments                    policy
 orders.process    []                           ORDER_DLX

policy ORDER_DLX:
 pattern: ^orders[.]process$
 definition: {"dead-letter-exchange":"orders.dlx",
              "dead-letter-routing-key":"dead.orders"}

bindings:
 orders.dlx -> orders.dlq (queue), routing_key: dead.orders
```

**Đây là minh họa**, không phải kết quả CLI đã chạy. Dạng/field hiển thị có thể khác RabbitMQ version; kiểm policy name trong `list_queues` rồi xem định nghĩa từ `list_policies` hoặc Management API để xác định **effective configuration**.

### 6.2. Policy đúng cú pháp

Trong **lab** đã có vhost `orders_lab`, queue `orders.process` và DLX `orders.dlx`:

```bash
rabbitmqctl set_policy -p orders_lab \
  ORDER_DLX '^orders[.]process$' \
  '{"dead-letter-exchange":"orders.dlx", "dead-letter-routing-key":"dead.orders"}' \
  --apply-to queues --priority 20

# Sau khi đã được phê duyệt, KIỂM thay đổi có hiệu lực:
rabbitmqctl list_policies -p orders_lab
rabbitmqctl list_queues -p orders_lab name arguments policy
```

**Không chạy lệnh này trên production mà chưa rà soát:** nó là thao tác **ghi chính sách**, ảnh hưởng toàn bộ queues match regex. Đối với vhost/queue thật, cần xác định policy hiện tại có định nghĩa TTL, length limit, quorum strategy và các keys khác hay không. **Mỗi queue chỉ có tối đa một user policy phù hợp được áp dụng**; ghi đè bằng một policy mới có ưu tiên cao hơn nhưng chỉ chứa DLX có thể **làm mất các settings khác** của policy cũ.

### 6.3. Bảng ưu tiên thường gây nhầm

| Nguồn DLX | Ví dụ | Hành vi |
| --- | --- | --- |
| Queue `x-dead-letter-exchange` | Hardcode `legacy.dlx` trong Java | Thường **ưu tiên hơn** cùng key trong user policy |
| User policy | `dead-letter-exchange=orders.dlx` | Áp dụng cho queues match pattern nếu không bị override |
| Policy khác priority cao | Pattern `^orders[.].*$`, priority 30 | Có thể được chọn thay policy priority 20 |
| Không có key DLX hiệu lực | Queue không match policy nào | Message reject/expire có thể **bị discard**, không có DLX |

RabbitMQ khuyến nghị **policies thay vì hardcoded x-arguments** vì policies có thể cập nhật runtime, trong khi thay `x-arguments` của queue đã tạo thường đòi hỏi migration/recreate queue. Không xóa queue chứa message để “cho policy mới ăn” — hãy xác định chính xác nguồn cấu hình và lập kế hoạch thay đổi không mất dữ liệu.

### 6.4. Vì sao Management UI có chữ DLX nhưng không đúng?

Trên UI cần phân biệt:

- **Arguments** đã được client khai báo cố định cho queue, ví dụ `x-dead-letter-exchange`.
- **Policy** được áp dụng theo name/regex/priority.
- **Effective policy/arguments** theo tổng hợp thực tế.
- **Exchange DLX hiện đang tồn tại hay không** — một string policy không tự tạo exchange.
- Queue thuộc đúng **vhost** và **type** (classic/quorum).

Khi UI gây mâu thuẫn với cấu hình trong GitOps, lấy **output read-only của broker** và xác định cơ chế override, không chỉ nhìn YAML của ứng dụng.

## 7. Exchange DLX phải tồn tại và có bindings phù hợp

RabbitMQ cho phép khai báo source queue với tên dead-letter exchange **chưa tồn tại**, nhưng đến lúc cần dead-letter, **exchange phải tồn tại trong cùng vhost**. Nếu thiếu exchange, với chiến lược dead-letter at-most-once mặc định, message **có thể bị mất** thay vì chờ exchange được tạo sau.

Kiểm độc lập ba câu hỏi:

1. `orders.dlx` có trong `list_exchanges -p orders_lab` không?
2. Exchange có **type** đúng không? `direct` khác `topic`; một exchange không thể active redeclare cùng tên với type khác.
3. Có binding `orders.dlx → orders.dlq` và routing key/head arguments đúng không?

### 7.1. Đừng chỉ xem tên target queue

```text
DLX exchange type = direct
DL routing key     = dead.orders

Binding A: orders.dlx --dead.orders--> orders.dlq    => match
Binding B: orders.dlx --orders.created--> orders.dlq => not match
Binding C: orders.dlx --dead.*--> orders.dlq         => not match
                (vì direct exchange không hiểu wildcard)
```

Nếu đổi DLX sang `topic`, key `dead.*` mới là wildcard có ý nghĩa; phải bảo đảm không có ứng dụng đang phụ thuộc direct semantics. Exchange type là thuộc tính khai báo, không đổi in-place chỉ vì cập nhật binding.

### 7.2. Default exchange như DLX

Có thể đặt DLX là **default exchange** bằng tên rỗng `""`, nếu routing key đúng **tên queue đích**. Nhưng default exchange dùng binding ngầm theo tên queue, nên đường dead-letter có thể vô tình **quay lại chính queue nguồn** nếu giữ original routing key. RabbitMQ có cơ chế phát hiện dead-letter cycles và có thể drop message nếu **không có rejection** trong toàn chu kỳ.

Với bài toán dễ quan sát, nên dùng **tên exchange riêng** như `orders.dlx` và explicit `dead-letter-routing-key` thay vì dựa vào default exchange và các chu kỳ khó chẩn đoán.

## 8. Target DLQ có tồn tại nhưng **không sẵn sàng nhận message**

Nếu binding đúng mà DLQ vẫn trống, kiểm:

| Tình huống | Triệu chứng | Cách kiểm |
| --- | --- | --- |
| DLQ chưa tồn tại | DLX không có destination queue phù hợp | `list_queues`, `list_bindings`, deployment logs |
| DLQ thuộc vhost khác | UI thấy queue cùng tên nhưng sai namespace | Vhost selector, `-p orders_lab` |
| DLQ quá giới hạn | `max-length`/`max-length-bytes`, `overflow=reject-publish` | Queue arguments + effective policies, publish NACK |
| Quorum DLQ mất majority | Node/Pod đang chạy nhưng target không có leader/quorum | `rabbitmq-queues quorum_status`, cluster status |
| DLQ có consumer hoạt động | Message có thể vào rồi bị consume/ACK ngay | `consumers`, ack rate, app logs |
| DLQ có TTL/purge | Message vào rồi expired/re-dead-letter hoặc bị xóa | Policies DLQ, `x-death`, audit |
| DLQ auto-delete/exclusive | Queue đích bị hủy theo connection lifecycle | `durable`/`exclusive`/`auto_delete` |
| DLQ không durable/transient messages | Message không sống sót sau restart như kỳ vọng | Queue type/durable + publish delivery mode |
| Đích là nhiều queues | Một target nhận, target khác từ chối | Từng destination health/confirm |

Với quorum queue source và `dead-letter-strategy=at-least-once`, broker có thể **giữ dead-letter messages ở source** trong khi target không confirm; do đó chưa thấy message ở DLQ **không đồng nghĩa dữ liệu đã mất**. Với `at-most-once`, broker không giữ được cùng bảo đảm và message có thể mất lúc DLX không route/target unavailable.

### 8.1. Queue depth không cho biết toàn bộ lịch sử

`messages_ready=0` chỉ cho biết tại thời điểm đọc không có messages sẵn chờ; những message đã chuyển thành `messages_unacknowledged` hoặc đã được DLQ consumer ACK sẽ không nằm trong `ready`. Nếu DLQ recovery worker chạy liên tục, sử dụng metrics **enqueue/deliver/ack**, event IDs và audit để thấy toàn bộ dòng.

**Không dùng `queue.purge` hoặc tắt các consumers sản xuất để tạo “bằng chứng”** nếu việc này có thể ảnh hưởng xử lý nghiệp vụ. Tạo một queue lab riêng với một test event và quan sát trong phạm vi được phép.

## 9. Kiểm tra permissions: user nào được phép declare DLX?

Khi một client khai báo queue và gắn `x-dead-letter-exchange`, tài liệu RabbitMQ quy định user cần:

- `configure` trên queue được khai báo;
- `read` trên source queue;
- `write` trên dead-letter exchange đã chỉ định.

Những quyền này được **kiểm ở thời điểm queue declaration**, không chỉ lúc message thực sự bị dead-letter. Vì vậy, lỗi `403 ACCESS_REFUSED` khi startup có thể phát sinh từ **khai báo queue với DLX**, không phải message đã tới exchange DLX rồi bị từ chối.

Ví dụ:

```text
user: orders_consumer
vhost: orders_lab
configure = ^orders[.]process$
read      = ^orders[.]process$
write     = ^orders[.]dlx$
```

User như trên có đủ quyền cho declaration có DLX theo tên trên, nhưng **không nhất thiết có quyền publish vào exchange nguồn** `orders.events`. Trong production, nên dùng **topology deployer** có quyền khai báo, còn runtime consumer chỉ cần `read` queue và app không tự active-declare để giữ least privilege.

### 9.1. Tại sao đã set policy vẫn có ACCESS_REFUSED?

Khi user không đủ `configure/read/write` cần thiết, một active queue declaration với x-DLX có thể bị broker từ chối. Tuy nhiên, nếu DLX đến từ **policy** do operator tạo và runtime không phải chủ sở hữu topology, đừng vội cấp `.*` cho mọi field. Phân biệt:

- App có tự `queue.declare` với `x-dead-letter-exchange` không?
- Broker trả `ACCESS_REFUSED` cho **queue.declare** hay publish/consume?
- Cơ chế định nghĩa queue là **x-arguments do app** hay **policy/operator**?
- User có thực sự cần khả năng khai báo topology, hay chỉ cần consumer hoạt động?

**Không mặc định** rằng mọi DLX nội bộ kiểm lại credentials của publisher ban đầu. RabbitMQ thực hiện việc dead-letter ở phía broker, và vấn đề quan trọng là **authorization lúc khai báo**, topology và bảo đảm republish. Tài liệu: <https://www.rabbitmq.com/docs/dlx>.

## 10. TTL: vì sao đã hết hạn nhưng chưa tới DLX?

TTL là một nguồn false alarm phổ biến. RabbitMQ có **message TTL**, **per-message expiration** và **queue TTL**; ba cơ chế khác nhau.

| Cấu hình | Phạm vi | Ví dụ | Có DLX? |
| --- | --- | --- | --- |
| Policy `message-ttl` | Messages trong queue | `60000` ms | Khi message expired và được xử lý expiration |
| Queue argument `x-message-ttl` | Messages trong queue | `x-message-ttl=60000` | Như trên |
| Publish property `expiration` | Một message | `"60000"` (string ms) | Như trên |
| Queue argument `x-expires` hoặc policy `expires` | **Cả queue** không được sử dụng | `3600000` ms | **Không** dead-letter messages của queue đã bị xóa |

Nếu cả queue-level TTL và per-message TTL cùng có hiệu lực, giới hạn **ngắn hơn** được áp dụng. `expiration` của AMQP 0-9-1 là **chuỗi số mili-giây**, không phải timestamp tuyệt đối.

### 10.1. Head-of-line và TTL đến muộn

Với per-message TTL, RabbitMQ có thể chỉ dead-letter expired messages khi chúng **đến đầu queue**, hoặc ở một số sự kiện bổ sung như policy change đối với classic queues. Ví dụ:

```text
orders.retry queue:
  head: Event A, TTL = 120 giây, mới vào
        Event B, TTL = 10 giây, đã ở queue 20 giây

B đã expired theo thời gian.
Nhưng B có thể chưa bị dead-letter cho tới khi A rời đầu queue.
```

RabbitMQ **không deliver** message expired cho consumer khi nhận ra expiration; tuy nhiên metric `messages_ready` và thời điểm DLX có thể gây nhầm do cách dọn expired messages. **Không kết luận TTL bị hỏng chỉ vì sau đúng 10 giây DLQ chưa có B**. Với delay retry theo TTL, queue không có consumer và backlog/head-of-line cần được cân nhắc.

### 10.2. Đừng thử TTL bằng một queue đang có consumer thật

Nếu consumer nhanh chóng nhận và ACK trước khi message hết hạn thì **không có expiration dead-letter**. Với lab, tạo **queue riêng không consumer**, đặt `message-ttl` ngắn và quan sát message ID. Trên production, kiểm metrics/lifecycle thực tế thay vì publish message hết hạn vào queue nghiệp vụ.

### 10.3. TTL của DLQ đích cũng quan trọng

Nếu DLQ có một policy TTL chỉ 100 ms, một message có thể đi tới DLQ rồi **hết hạn gần như ngay**, khiến Management UI nhìn thấy 0. Kiểm cả **source policy** lẫn **target policy**. Nếu DLQ lại cấu hình DLX về nguồn, có thể tạo cycle/retention vô ý; cần phân biệt một luồng retry có kiểm soát với loop không giới hạn.

## 11. Queue length, overflow và nguyên nhân `maxlen`

Khi queue chạm giới hạn `max-length` hoặc `max-length-bytes`, **hành vi tùy `overflow`**. Không được giả định cứ đến giới hạn là **message publish mới nhất** được dead-letter.

| `overflow` | Hành vi cơ bản | Message nào bị ảnh hưởng? | Ghi chú |
| --- | --- | --- | --- |
| `drop-head` (mặc định khi có limit) | Loại các messages cũ ở đầu queue để nhường chỗ | Message cũ; có thể dead-letter với reason `maxlen` nếu có DLX | Đây là nơi `maxlen` thường xuất hiện |
| `reject-publish` | Từ chối các publishes mới vào queue đầy | Publish mới bị reject, có thể NACK publisher khi confirms bật | **Không** tự động dead-letter publish mới |
| `reject-publish-dlx` | Từ chối publish mới và dead-letter chúng | Publish mới ở classic queue | **Không được quorum queues hỗ trợ** |

Chi tiết có thể khác theo classic/quorum queue và nhiều routing destinations. Khi `basic.publish` route tới nhiều queues, một queue đầy `reject-publish` có thể NACK publisher, **nhưng những queues khác vẫn có thể chấp nhận bản copy của message**. Không suy “không nơi nào nhận” từ duy nhất publisher NACK.

### 11.1. Ví dụ sai kỳ vọng

```text
orders.process max-length=2
overflow=reject-publish

Queue đã có A, B.
Publisher gửi C.

Kết quả: C có thể bị reject (publisher receives NACK);
không tự động có C trong orders.dlq.
```

Để kiểm chứng đúng, nhìn **effective overflow** trước khi debug DLX. Nếu cần xử lý messages bị loại vì `drop-head`, đảm bảo DLX được cấu hình và route đúng. Nếu yêu cầu lưu những publish mới bị reject, **thiết kế publisher retry/outbox** hoặc dùng chính sách có hỗ trợ phù hợp với queue type; không mặc nhiên mong `reject-publish` tự đẩy chúng sang DLX.

### 11.2. Quorum khác classic ở số lượng messages tính vào limit

Với classic queue, các ready messages thường là đối tượng chịu queue length limit. Với quorum queue, giới hạn còn tính **delayed messages/đang pending at-least-once dead lettering**. Nếu source quorum queue bị tắc DLX target, messages đang chờ confirm tại đích vẫn có thể làm source queue đạt length limit và chặn publisher mới.

Do đó, khi quorum source `messages_ready` nhỏ mà publisher vẫn bị reject do limit, phải xem **pending delayed/dead-lettered messages**, không kết luận broker đo sai.

Tài liệu: <https://www.rabbitmq.com/docs/maxlength>.

## 12. Đọc `x-death` để biết message đã đi đường nào

RabbitMQ thêm metadata vào message khi broker thực hiện dead-lettering. Trên **AMQP 0-9-1**, header `x-death` là một mảng bảng giá trị được **nén theo cặp {queue, reason}**; phần tử mới nhất đứng trước.

| Trường `x-death` | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `queue` | Queue nơi message bị dead-letter | Xác định source queue thực |
| `reason` | `rejected`, `expired`, `maxlen`, `delivery_limit` | Xác định trigger |
| `count` | Số sự kiện dead-letter cho **cặp queue/reason đó** | Không phải tổng global retry của mọi queue |
| `time` | Thời điểm đầu tiên của cặp queue/reason | Đối chiếu timeline |
| `exchange` | Exchange trước lần dead-letter liên quan | Đối chiếu original routing |
| `routing-keys` | Routing keys trước dead-letter | Kiểm routing history |
| `original-expiration` | TTL ban đầu nếu thuộc tính `expiration` có mặt | Gợi ý TTL đã bị loại khi dead-letter |

RabbitMQ 4.4 còn thêm các headers:

- `x-first-death-queue`, `x-first-death-reason`, `x-first-death-exchange` — ghi sự kiện đầu tiên, thường không bị thay đổi qua các lần dead-letter sau.
- `x-last-death-queue`, `x-last-death-reason`, `x-last-death-exchange` — ghi sự kiện gần nhất và được cập nhật khi dead-letter tiếp.

Với **AMQP 1.0**, metadata tương ứng là message annotation `x-opt-deaths`, không phải tự đọc header `x-death` như Java Client AMQP 0-9-1. Phân biệt protocol khi so log giữa các ứng dụng dùng client khác nhau.

### 12.1. Một ví dụ thực tế để phân tích

```text
Received at orders.dlq
messageId = order-evt-382

x-first-death-queue: orders.process
x-first-death-reason: rejected
x-last-death-queue: orders.retry.5s
x-last-death-reason: expired

x-death:
  - queue: orders.retry.5s
    reason: expired
    count: 2
    exchange: orders.retry.exchange
  - queue: orders.process
    reason: rejected
    count: 2
    exchange: orders.events
```

Đây là **fixture minh họa**, không phải payload thực từ broker. Nó cho thấy message từng bị reject ở source và expired trong retry queue; không thể suy message bị NACK bốn lần chỉ vì cộng `count` của hai queues (một số event là TTL expiry, không phải listener failure).

### 12.2. Khi không thấy `x-death`

Có ít nhất bốn khả năng:

1. Message **chưa** trải qua broker dead-letter event; nó được ứng dụng publish trực tiếp vào DLQ.
2. Có application republish theo `RepublishMessageRecoverer` và tự tạo headers khác.
3. Client hoặc gateway biến đổi/loại bỏ headers khi bridge giữa protocols.
4. Bạn đang đọc **message khác** cùng body nhưng event ID không trùng.

Không lấy body JSON giống nhau làm bằng chứng tuyệt đối. Dùng **stable eventId/messageId**, lưu riêng nguồn publish, broker dead-letter count và business commit state.

### 12.3. `x-death` không phải nguồn duy nhất để kiểm retry

Với `basic.nack(requeue=true)`, broker trả message lại queue, **không có dead-letter event** nên `x-death.count` không tăng chỉ vì redelivery. Quorum queues có thể có `x-delivery-count` để theo dõi redeliveries, nhưng nó **không phải `x-death.count`**. Một ứng dụng cần tổng số attempt thường phải kết hợp broker headers, application retry metadata và inbox/outbox tracking.

**Quan trọng:** `x-death` do broker sinh, không nên tự tăng/ghi đè header này từ producer để “mô phỏng dead-letter” trong production. Với RabbitMQ hiện đại, broker kiểm soát metadata và có các quy tắc nội bộ, việc giả mạo dễ làm sai logic retry/poison-message.

## 13. DLX cycles và retry loop: message biến mất dù từng quay lại

Một vòng dead-letter:

```mermaid
flowchart LR
    MAIN[("orders.process")] -->|"reject false"| DLX{{"dead exchange"}}
    DLX --> RETRY[("orders.retry.5s<br/>TTL = 5000 ms")]
    RETRY -->|"expired"| BACK{{"orders.events"}}
    BACK --> MAIN
```

Vòng này có thể **có chủ đích** để delayed retry. Nhưng các cấu hình default exchange và routing key không đúng có thể tạo vòng **không có consumer rejection**, ví dụ queue tự dead-letter rồi quay lại chính mình do TTL. RabbitMQ có **dead-letter cycle detection**: nếu trong toàn bộ chu kỳ không có rejection, broker có thể drop message để tránh loop tự động vô hạn.

### 13.1. Vì sao DLQ cuối cùng không nhận?

Nếu message cứ đi `source → retry TTL → source` rồi consumer tiếp tục `nack(requeue=true)`, nó không đi theo nhánh “quarantine/DLQ” mà đội vận hành mong. Cần giới hạn attempts và **sau khi hết số lần cho phép**, reject không requeue để chuyển vào DLQ phù hợp; hoặc dùng cơ chế delayed retry do quorum queues hỗ trợ.

Với RabbitMQ 4.4, **quorum queues có native delayed retry** được tài liệu khuyến nghị thay việc thiết lập nhiều TTL dead-letter cycles cho transient errors trong trường hợp phù hợp. Nó giảm nhu cầu republish/message rewrite và giúp tách retry khỏi final dead-letter. Tuy nhiên, **không tự thay đổi production topology** khi đang xử lý sự cố nếu chưa có thiết kế/test tương thích.

### 13.2. Không dùng `x-death.count` như retry counter toàn hệ thống

`x-death` là lịch sử các dead-letter events **nén theo từng queue/reason**. Một consumer xử lý lại qua nhiều queues hoặc được requeue trực tiếp có thể không tăng count theo cách mong đợi. Nếu chính sách “tối đa 5 attempts”, xác định **attempt** là lần business handler thực sự chạy hay lần dead-letter; dùng một logic có thể kiểm tra được và không phụ thuộc blind trust vào một header.

## 14. Quorum queue: `delivery-limit` không giống DLX policy

Quorum queues hỗ trợ **poison message handling**: khi một message bị redeliver quá ngưỡng, broker có thể **dead-letter** với `reason=delivery_limit` nếu có DLX phù hợp; nếu **không có DLX**, message có thể bị drop.

### 14.1. Những điều kiện dẫn tới delivery limit

- Quorum queue có `delivery-limit` định nghĩa qua policy/queue arguments phù hợp.
- Consumer nhận rồi requeue hoặc connection đóng trước ACK khiến message bị giao lại.
- Sau khi số lần giao lại vượt ngưỡng, broker loại message khỏi retry thông thường và dead-letter/drop theo configuration.

RabbitMQ 4.0+ có **default delivery limit là 20** cho quorum queue trong các điều kiện/version được tài liệu mô tả. Khi dùng RabbitMQ 3.x/cluster upgrade, có thể có khác biệt nếu queue tạo trước hoặc được khai báo policy. **Đừng hardcode 20 như một giá trị bất biến cho mọi queue/version.**

### 14.2. Trường hợp DLQ trống vì message chỉ đang requeue

Một consumer `basicNack(tag,false,true)` hai lần liên tiếp sẽ **không tự làm DLX nhận message ở lần thứ hai**. Với quorum queue, sau đủ redeliveries có thể chạm `delivery-limit`; với classic queue, không có cùng cơ chế quorum delivery limit mặc định. Trong lúc debug, xem loại queue và `x-delivery-count`/policy thay vì so một con số attempts tự tưởng tượng.

### 14.3. Điều kiện an toàn khi dùng delivery limit

Chỉ bật/giảm limit sau khi đánh giá traffic và transient failures:

- Một **node outage** có thể gây redeliver nhiều message unacked cùng lúc.
- `prefetch` lớn và consumer crashes có thể khiến nhiều messages chạm limit đồng thời.
- Nếu DLX route sai, một chính sách poison handling tưởng an toàn có thể dẫn đến **drop**.
- Khi thay limit, xem DLQ capacity, consumer group, idempotency và alerting.

**Tách “poison message” khỏi “DB bị chậm 30 giây”.** Message có thể hoàn toàn hợp lệ nhưng bị đưa vào DLQ do infrastructure/retry policy; cần replay có kiểm soát sau khi nguyên nhân phục hồi.

## 15. Quorum `at-most-once` và `at-least-once` dead lettering

Đây là khác biệt quan trọng khi nguồn dead-letter là **quorum queue**.

### 15.1. At-most-once mặc định

Với chiến lược mặc định `at-most-once`, RabbitMQ republish nội bộ sang DLX **không chờ publisher confirms của target queue** theo cơ chế bảo vệ riêng. Source có thể loại message trước khi đích chấp nhận thực sự. Vì thế khi DLX exchange sai, binding thiếu, target queue down hoặc quorum target không có majority, **message có thể bị mất**.

**Một publisher confirm ACK khi message ban đầu vào source queue không bảo đảm bước dead-letter sau đó được lưu an toàn.**

### 15.2. At-least-once trên quorum queue

Quorum queue có thể bật một **internal dead-letter consumer**. Source giữ các messages bị dead-letter cho đến khi việc republish sang target queue(s) được **publisher-confirmed**. Nếu exchange chưa tồn tại, không có route, target không available hoặc target reject do limit, worker có thể **thử lại**.

```mermaid
sequenceDiagram
  participant Q as Source quorum queue
  participant W as Internal DL worker
  participant X as Dead-letter exchange
  participant D as Target DLQ
  Q->>W: Dead-letter message E1
  Note over Q: Retain E1 until confirmed
  W->>X: Republish E1
  X->>D: Route E1
  D-->>W: Target confirm / publisher ACK
  W-->>Q: Mark dead-letter completed
  Note over Q: Remove retained E1
```

**Yêu cầu cấu hình theo tài liệu RabbitMQ 4.4:**

1. **Source** phải là quorum queue.
2. `dead-letter-strategy` = `at-least-once`.
3. `overflow` = `reject-publish` (**không** dùng `drop-head`).
4. Có `dead-letter-exchange` hợp lệ, optional `dead-letter-routing-key`.
5. `stream_queue` feature flag được bật nếu phiên bản/cluster yêu cầu.
6. Đích có thể là classic queue, quorum queue hoặc stream, nhưng **mỗi đích được route tới phải confirm được**.

### 15.3. Policy mẫu chỉ áp dụng cho quorum source

```bash
# Chỉ dùng trên vhost LAB có queue orders.process.qq
rabbitmqctl set_policy -p orders_lab QQ_SAFE_DLX \
  '^orders[.]process[.]qq$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"dead.orders",
    "dead-letter-strategy":"at-least-once",
    "overflow":"reject-publish",
    "max-length":100000}' \
  --apply-to quorum_queues --priority 30
```

Đây là **mẫu policy**: cần đánh giá max length, disk/CPU/memory, group size, queue arguments và policies hiện tại trước khi áp dụng. Đừng cho rằng cứ cấu hình `dead-letter-strategy` mà giữ `drop-head` vẫn được bảo đảm; theo docs, khi không đáp ứng điều kiện **nó có thể fallback thành at-most-once**.

### 15.4. Vì sao cấu hình an toàn hơn vẫn gây DLQ trống?

Trong trường hợp **at-least-once**:

- DLX exchange chưa có: message có thể được **giữ ở nguồn**, chưa đến DLQ.
- Routing key không match: worker chưa confirm được destination đúng, sẽ retry.
- Một target queue từ chối nhận hoặc quorum target mất majority: source chưa được gỡ.
- Worker retry có thể tạo **duplicates ở target** khi một đích đã nhận nhưng chưa thể hoàn tất toàn bộ fan-out.
- Những messages đang chờ DLX **vẫn được tính vào queue length** ở source; nếu nhiều, publisher mới có thể bị chặn dù `messages_ready` thấp.

Đây không phải lỗi của cơ chế at-least-once, mà là **cái giá của không mất message trước khi đích xác nhận**. Cần monitoring chờ DLX, limits và năng lực của target queue.

### 15.5. Thao tác đổi chiến lược có thể gây mất dữ liệu

Theo RabbitMQ, nếu chuyển từ `at-least-once` sang `at-most-once` hoặc đổi `overflow` từ `reject-publish` sang `drop-head`, **những dead-letter messages đang pending chưa được confirm bởi mọi target có thể bị xóa**.

**Không đổi những policy keys này để “cho source queue giảm nhanh” trong incident** khi chưa có owner approval và kế hoạch đối soát logical event IDs. Tương tự, đừng giảm max-length/disk capacity mà không tính pending dead-letter retention.

### 15.6. Durability khi tới target

At-least-once bảo vệ **việc chuyển từ source tới target**; nếu target là classic queue cần survive restart, phải **durable** và message có delivery mode **persistent**. Quorum source lưu messages trên disk ngay cả nếu delivery mode transient, nhưng dead-letter republish **giữ delivery mode gốc**; không mặc định message transient trở nên persistent khi đến classic DLQ.

Tài liệu: <https://www.rabbitmq.com/docs/quorum-queues>.

## 16. Bài thực hành Java Client: tái hiện broker dead-letter end-to-end

Đây là bài kiểm thử cơ sở cho **classic source queue**, dùng một vhost **lab riêng** `orders_lab`. Nó tạo exchange nguồn, DLX, source queue, target DLQ, bindings **đúng loại**, publish một persistent message có ID, đợi publisher confirm, dùng `basicNack(false,false)` trên source rồi kiểm message đến DLQ và header `x-death`.

**Vì sao không dùng ngay app Spring?** Bài kiểm thử Java Client bỏ qua listener error handler/retry của framework, cô lập **broker configuration**. Nếu mã Java test broker DLX thành công nhưng Spring app không DLX, nghi vấn tập trung vào **ACK/requeue/retry path** của ứng dụng.

### 16.1. Chuẩn bị tài khoản và vhost

Đăng nhập vào RabbitMQ **lab**, dùng một user có quyền `configure/write/read` **chỉ trên vhost test**. Với broker thật, tách topology user và runtime publisher/consumer; ở ví dụ học tập một user được phép declare toàn bộ resources để dễ quan sát, **không phải mẫu least-privilege production**.

```bash
# Cài dependency rabbitmq Java client trong project học:
# Maven coordinate: com.rabbitmq:amqp-client
#
# Không dùng một queue production; app dưới đây tự tạo tên lab unique.
export RABBITMQ_LAB_USER='lab_admin'
export RABBITMQ_LAB_PASSWORD='REPLACE_WITH_LAB_SECRET'
```

### 16.2. Mã `DeadLetterProbe.java`

```java
package example.rabbitmq.troubleshooting;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DeadLetterProbe {

    private static String env(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");  // Broker lab, không phải production
        factory.setPort(5672);
        factory.setVirtualHost("orders_lab");
        factory.setUsername(env("RABBITMQ_LAB_USER"));
        factory.setPassword(env("RABBITMQ_LAB_PASSWORD"));
        factory.setConnectionTimeout(5_000);

        String runId = UUID.randomUUID().toString().substring(0, 8);
        String prefix = "lab.dlx." + runId;
        String sourceExchange = prefix + ".events";
        String sourceQueue = prefix + ".source";
        String dlx = prefix + ".dead";
        String dlq = prefix + ".dlq";
        String eventId = prefix + ".event-001";
        System.out.println("LAB_SOURCE=" + sourceQueue
                + " DLX=" + dlx + " DLQ=" + dlq);

        try (Connection connection =
                     factory.newConnection("dlx-lab-" + runId);
             Channel channel = connection.createChannel()) {

            // Bước 1: khai báo topology nguồn + đích trong CÙNG vhost.
            channel.exchangeDeclare(sourceExchange, "direct", true);
            channel.exchangeDeclare(dlx, "direct", true);
            channel.queueDeclare(
                    dlq, true, false, false,
                    Map.of("x-queue-type", "classic"));
            channel.queueBind(dlq, dlx, "dead.test");

            Map<String, Object> sourceArguments = Map.of(
                    "x-queue-type", "classic",
                    "x-dead-letter-exchange", dlx,
                    "x-dead-letter-routing-key", "dead.test");
            channel.queueDeclare(
                    sourceQueue, true, false, false, sourceArguments);
            channel.queueBind(sourceQueue, sourceExchange, "test.created");

            // Bước 2: publish persistent và chờ broker confirm.
            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener((code, message, exchange,
                    routingKey, properties, bytes) -> returned.set(true));

            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("application/json")
                            .build();

            channel.basicPublish(
                    sourceExchange, "test.created", true, properties, body);
            channel.waitForConfirmsOrDie(5_000);
            if (returned.get()) {
                throw new IllegalStateException(
                        "Source message returned: verify source binding");
            }
            System.out.println("PUBLISHED_CONFIRMED=" + eventId);

            // Bước 3: basic.get (MANUAL ACK) rồi reject không requeue.
            GetResponse source = channel.basicGet(sourceQueue, false);
            if (source == null) {
                throw new IllegalStateException("Source queue empty");
            }
            if (!eventId.equals(source.getProps().getMessageId())) {
                // Không xóa message lạ trong lab.
                channel.basicNack(
                        source.getEnvelope().getDeliveryTag(), false, true);
                throw new IllegalStateException("Unexpected source event");
            }
            channel.basicNack(
                    source.getEnvelope().getDeliveryTag(), false, false);
            System.out.println("SOURCE_NACK_REQUEUE_FALSE=" + eventId);

            // Bước 4: poll DLQ vì dead lettering không phải Java return value.
            long deadline = System.currentTimeMillis() + 10_000;
            GetResponse dead = null;
            while (System.currentTimeMillis() < deadline) {
                dead = channel.basicGet(dlq, false);
                if (dead != null) {
                    break;
                }
                Thread.sleep(100);
            }
            if (dead == null) {
                throw new IllegalStateException(
                        "DLQ empty; check DLX/binding/trigger/availability");
            }

            long tag = dead.getEnvelope().getDeliveryTag();
            String receivedId = dead.getProps().getMessageId();
            if (!eventId.equals(receivedId)) {
                channel.basicNack(tag, false, true);
                throw new IllegalStateException("Unexpected DLQ event");
            }

            Map<String, Object> headers = dead.getProps().getHeaders();
            if (headers == null || headers.get("x-death") == null) {
                channel.basicNack(tag, false, true);
                throw new IllegalStateException(
                        "No broker x-death header on DLQ message");
            }
            System.out.println("DLQ_RECEIVED=" + receivedId);
            System.out.println("X_DEATH=" + headers.get("x-death"));

            // LAB ONLY: ACK test message sau khi xác minh.
            channel.basicAck(tag, false);
            System.out.println("LAB_PASS=" + runId);
        }
    }
}
```

**Chú ý khi copy code:** Mẫu dùng Java 17, `com.rabbitmq:amqp-client` và một vhost tồn tại `orders_lab`. Trong Java source, chuỗi JSON cần escape dấu `"` bằng `\"` đúng một lần; không biến thành `\\\"` sau khi dán vào IDE. Chạy bằng project/JAR đã cấu hình classpath đúng — không thể gọi tên lớp bằng `java ...` nếu chưa biên dịch và chưa có thư viện Java Client.

### 16.3. Kết quả kỳ vọng

```text
PUBLISHED_CONFIRMED=lab.dlx.ab12cd34.event-001
SOURCE_NACK_REQUEUE_FALSE=lab.dlx.ab12cd34.event-001
DLQ_RECEIVED=lab.dlx.ab12cd34.event-001
X_DEATH=[{queue=lab.dlx.ab12cd34.source, reason=rejected, count=1, ...}]
LAB_PASS=ab12cd34
```

Output chỉ **minh họa**, run ID thay đổi. Nếu không có `LAB_PASS`, đừng sửa broker bằng cách purge/xóa queue; dùng chính những names mà program in hoặc lưu trong debug logs, kiểm `list_queues`, `list_exchanges`, `list_bindings` và arguments của source queue. Đặc biệt, **một số failure sẽ tới qua channel closure bất đồng bộ**, nên xem server logs nếu exception không chỉ ra nguyên nhân ngay.

### 16.4. Cleanup và cô lập dữ liệu

Chương trình trên tạo **tên unique cho từng lần chạy** và không tự xóa queues/exchanges; điều này giúp giữ bằng chứng khi test thất bại. Sau khi hoàn tất và được phép xóa **đúng các resources có prefix `lab.dlx.<runId>`**, dọn bằng deployer/owner của lab. **Không chạy lệnh wildcard purge/delete** trên vhost chia sẻ hoặc production.

**Giới hạn:** Lab test classic source và một target. Nó chưa chứng minh điều gì về at-least-once quorum, fan-out nhiều target, mất node, topic ACL, consumer Spring, database commit hoặc DLQ retention. Các bài sau kiểm từng biến độc lập.

## 17. Phân biệt broker DLX với Spring AMQP listener retry

Nếu Java Client lab PASS nhưng một `@RabbitListener` ném exception mà DLQ vẫn trống, thường phải kiểm **listener container ACK/requeue strategy**.

### 17.1. Spring default thường requeue khi listener exception

Với Spring AMQP 3.x, container mặc định có thể **reject và requeue** message khi listener thất bại. Như vậy:

```mermaid
sequenceDiagram
    participant Q as Source queue
    participant L as Spring @RabbitListener
    participant D as DLX
    Q->>L: Delivery E1
    L-->>Q: exception → reject/requeue=true
    Q->>L: Redelivery E1
    Note over D: Không có dead-letter vì requeue=true
```

Đây là một trong những nguyên nhân phổ biến nhất của “DLX không nhận message”. `RuntimeException` từ Java không tự dẫn đến `requeue=false`; hành vi cuối cùng do **Spring listener container, error handler, retry interceptor và broker queue type** quyết định.

### 17.2. Một cấu hình Spring Boot phù hợp để thử trong lab

```yaml
spring:
  rabbitmq:
    host: rabbitmq.lab.internal
    port: 5672
    virtual-host: orders_lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 20
```

**Cảnh báo quan trọng:** Spring `acknowledge-mode: auto` **khác** RabbitMQ Java Client `autoAck=true`. Với Spring `AUTO`, listener container xử lý ACK/NACK sau khi listener thực thi, còn Java Client `autoAck=true` nghĩa là broker coi delivery được ACK ngay lúc giao, không thể dead-letter vì listener thất bại sau đó.

`default-requeue-rejected: false` làm **những listener errors không bị xử lý thành công** đi vào hướng **reject không requeue**; nếu source queue có DLX hợp lệ, broker dead-letter. Nhưng việc đặt global `false` cũng có thể đưa các lỗi tạm thời (DB timeout, API outage) vào DLQ sớm, nên production thường dùng **retry có giới hạn/backoff, phân loại lỗi**, rồi mới reject cuối cùng.

### 17.3. Chủ động từ chối không requeue theo loại lỗi

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {

    @RabbitListener(queues = "orders.process")
    public void consume(String json) {
        if (json == null || !json.contains("eventId")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid order event format");
        }

        // Phần xử lý nghiệp vụ thực phải có transaction/idempotency
        // và phân loại lỗi tạm thời để retry bounded.
        processBusinessTransaction(json);
    }

    private void processBusinessTransaction(String json) {
        // Ví dụ giáo dục: nơi gọi business service thực tế.
    }
}
```

`AmqpRejectAndDontRequeueException` giúp chọn **reject without requeue**, bất kể `defaultRequeueRejected` của container khi ngoại lệ được container xử lý phù hợp. Nhưng nếu code ứng dụng **nuốt exception** hoặc `ErrorHandler` trả về như đã xử lý, container có thể ACK và broker không dead-letter.

### 17.4. Chú ý lỗi xảy ra **trước khi vào listener**

Với JSON converter/DTO validation, một message có thể fail **trước khi gọi method `consume`**. Spring AMQP sử dụng `ConditionalRejectingErrorHandler` mặc định để xử lý một số loại lỗi fatal như conversion/argument mismatch; nó có thể reject không requeue **ngay cả khi default requeue là true**. Do đó:

- Nếu listener log **không xuất hiện**, không tự khẳng định message không lỗi; xem error handler/container logs.
- Nếu Spring converter **reject without requeue** nhưng DLQ trống, điều tra **broker DLX topology**.
- Nếu listener được gọi và error handler **swallow** exception, có thể ACK thay vì DLX.
- Nếu retry interceptor bắt và retry trong process nhiều lần rồi **recover bằng callback/republish**, đó là luồng khác broker DLX.

Tài liệu: <https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html>.

### 17.5. `RepublishMessageRecoverer` không phải broker DLX

Một `RepublishMessageRecoverer` có thể gửi message tới error exchange qua `RabbitTemplate` khi retry exhausted. Khi đó:

| Hành vi | Broker DLX | Spring RepublishMessageRecoverer |
| --- | --- | --- |
| Ai publish message vào error exchange? | RabbitMQ broker | Application Spring |
| Điều kiện | NACK/REJECT false, TTL, maxlen, delivery limit | Retry/recoverer logic |
| `x-death` có được tạo tự động? | **Có** khi broker dead-letter | Không mặc định từ republish mới |
| Metadata lỗi | `x-death` và death headers | `x-exception-message`/stacktrace hoặc header do recoverer tạo |
| Publisher confirms nội bộ? | Default at-most-once hoặc quorum at-least-once | Theo cấu hình RabbitTemplate/Recoverer |

Nếu app dùng recoverer, hãy kiểm **target exchange/routing key và publisher outcome của recoverer**, không dựa hoàn toàn vào policy DLX trên source queue. Tránh thiết kế chạy **cả broker DLX lẫn app republish** mà không biết đường nào sở hữu event để khỏi tạo double routing.

### 17.6. Manual ack trong Spring

Khi container dùng `AcknowledgeMode.MANUAL`, chính code listener phải gọi đúng `Channel.basicAck`/`basicNack`:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import java.io.IOException;

@RabbitListener(queues = "orders.process",
                ackMode = "MANUAL")
public void consumeRaw(Message message, Channel channel)
        throws IOException {

    long tag = message.getMessageProperties().getDeliveryTag();
    try {
        validateAndCommit(message);          // business success
        channel.basicAck(tag, false);
    } catch (PermanentBusinessException ex) {
        channel.basicNack(tag, false, false); // dead-letter if DLX exists
    } catch (TransientBusinessException ex) {
        channel.basicNack(tag, false, true);  // requeue, NOT DLX
    }
}
```

Đoạn này **minh họa phương pháp**: `validateAndCommit`, `PermanentBusinessException`, `TransientBusinessException` là loại nghiệp vụ ứng dụng phải triển khai, không phải classes built-in. Bản production cần xử lý lỗi khi gọi `basicAck/basicNack`, tránh double ACK, giới hạn requeue và idempotency để không tạo retry storm.

## 18. Thu thập bằng chứng: nhìn cả source, DLX lẫn DLQ

Một bản ghi `orders.dlq messages_ready = 0` không đủ. Để chẩn đoán theo từng mắt xích, thu thập **cùng khoảng thời gian** và **cùng virtual host**:

| Thành phần | Chỉ số/thuộc tính | Câu hỏi giải thích |
| --- | --- | --- |
| Publisher | Sent, ACK/NACK publisher confirms, returns, messageId | Message đã vào source queue chưa? |
| Source queue | `messages_ready`, `messages_unacknowledged`, consumers, type | Có consumer đang xử lý, ACK hay requeue không? |
| Source queue config | `arguments`, `policy`, `operator_policy` | Effective DLX/DL routing key là gì? |
| Source queue metrics | Ingress/deliver/ack/redeliver/dead-letter rates | Trigger xảy ra với tốc độ nào? |
| DL exchange | Type, bindings, routed/unroutable activity | Message được route đúng key chưa? |
| Target DLQ | `messages_ready`, `messages_unacknowledged`, consumers | Message vào rồi được consume ngay không? |
| Quorum source | Member state, `dead-letter-strategy`, pending DL messages | At-least-once worker đang đợi confirms? |
| Target quorum | Quorum member health, leader, limits | Có thể chấp nhận/confirm republish không? |
| App Spring | Listener exceptions, requeue setting, retry recoverer | Broker nhận ACK/NACK loại nào? |
| Broker logs | Failed route/DLX/target availability, resource alarms | Có lỗi vận hành khiến dead-letter thất bại? |

### 18.1. Lệnh kiểm nhanh read-only

```bash
# Thay orders_lab và queue names theo môi trường cần xem.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
rabbitmqctl list_queues -p orders_lab \
  name type durable arguments policy operator_policy \
  messages_ready messages_unacknowledged consumers
rabbitmqctl list_exchanges -p orders_lab name type durable
rabbitmqctl list_bindings -p orders_lab \
  source_name destination_name destination_kind routing_key arguments
rabbitmqctl list_policies -p orders_lab
rabbitmqctl list_operator_policies -p orders_lab

# Nếu target/source là quorum queue:
rabbitmq-queues quorum_status --vhost orders_lab orders.process.qq
rabbitmq-queues quorum_status --vhost orders_lab orders.dlq.qq
```

**Không dùng `rabbitmqctl list_queues -p /` rồi kết luận về `orders_lab`.** Vhosts tách biệt resources và permissions. Nếu lệnh CLI fail do Erlang cookie/node connectivity, đó lại là sự cố CLI→node; không đồng nghĩa consumer Java bị từ chối dead-letter.

### 18.2. Management UI và HTTP API

Trong Management UI, khi có quyền:

1. Chọn đúng **vhost**.
2. Mở source queue: kiểm type, arguments, policies, ready/unacked, deliver/ack/redelivery.
3. Mở exchange `orders.dlx`: kiểm type, bindings to queues và thống kê routing.
4. Mở DLQ: kiểm consumers, ingress/egress, depth và effective limits.
5. Quan sát **cùng một cửa sổ thời gian**, không so thống kê trước/sau restart không liên quan.

HTTP API (chỉ dùng credentials lab được phép; không để password trong URL/log) có thể đọc:

```text
GET /api/queues/{vhost}/{queue}
GET /api/exchanges/{vhost}/{exchange}
GET /api/bindings/{vhost}
GET /api/policies/{vhost}
```

Path segments phải URL-encode: vhost mặc định `/` được biểu diễn `%2F`. Response có fields như `arguments`, `policy`, `operator_policy`, `messages_ready`, `messages_unacknowledged`, rates tùy phiên bản/plugin. Đừng dựa vào trường rate đã không được bật/không có mẫu mà kết luận bằng 0.

### 18.3. Prometheus/Grafana

Nếu `rabbitmq_prometheus` plugin bật, endpoint broker mặc định thường là `:15692/metrics`. Với nhiều queues/exchanges, dùng **detailed/per-object metrics** có chọn lọc để tránh cardinality lớn; names thay đổi theo version/exporter, nên kiểm `/metrics` và docs thay vì đoán series.

Khuyến nghị panel:

- Source: published-to/deliver/ack/redeliver và queue length.
- DLX: dead-letter traffic/outgoing route success/unroutable, nếu exporter hỗ trợ.
- DLQ: ingress, ready/unacked, consumer ACK và oldest event age theo app metrics.
- Quorum: leader/members, dead-letter pending/retained khi có metric phù hợp.
- Broker: disk/memory alarms, blocked publishers và replication availability.
- Business: event IDs failed, rejected, recovered, replayed, duplicates.

**Lưu ý các loại counter:** Một message dead-letter sang **hai target queues** có thể tạo hai queue copies, còn broker dead-letter event ở source là một. Không lấy `DLQ enqueue total` trừ `source reject total` rồi tuyên bố mất message nếu fan-out/duplicate/consumer retry chưa được xét.

### 18.4. Khả năng không quan sát được bằng queue depth

Trong at-most-once DLX, message có thể đã bị loại khỏi nguồn nhưng đích chưa nhận; **queue depth cả hai cùng bằng 0** không chứng minh an toàn. Trong at-least-once quorum, message có thể pending ở source nhưng không hiện như một ready message bình thường. Để chứng minh không mất logical event, cần **messageId/eventId audit**, publisher confirms và consumer DLQ receipt/broker metrics có granularity phù hợp.

## 19. Bảng triệu chứng → nguyên nhân → hành động tối thiểu

| Triệu chứng | Nguyên nhân khả dĩ | Bằng chứng cần tìm | Hành động ưu tiên |
| --- | --- | --- | --- |
| Listener báo exception, DLQ trống | Spring default requeue `true` | Container ACK/NACK behavior, redeliver count | Retry bounded hoặc reject false sau khi phân loại |
| Source queue trống, DLQ trống | Consumer đã ACK hoặc at-most-once DL drop | App commit/ACK logs, broker routing | Đối soát IDs trước khi kết luận |
| Message vẫn ở source `unacked` | Handler đang xử lý hoặc chặn ACK | `messages_unacknowledged`, listener threads | Chẩn đoán consumer, không đổi DLX |
| Message ở source ready, không bị DLX | Chưa gặp consumer/TTL chưa expired/đang sau head | Ready, oldest age, TTL config | Kiểm trigger và head-of-line |
| Chỉ policy hiển thị, queue không có DLX | Pattern sai/priority khác/x-args override | `list_queues arguments policy`, policies | Điều chỉnh đúng effective config |
| DLX exchange không tồn tại | Chưa tạo hoặc bị xóa | `list_exchanges`, broker logs | Khôi phục topology có kiểm soát |
| Direct DLX có binding nhưng DLQ trống | Key sai hoặc binding hướng ngược | `list_bindings` và effective DL key | Sửa binding hoặc routing-key |
| DLQ có ingress nhưng ready luôn 0 | Consumer DLQ xử lý nhanh | Consumer count/ACK, business audit | Không kết luận mất; kiểm receipts |
| DLQ TTL ngắn | Expired tại đích | Policy DLQ, `x-death`, age | Review retention và DLQ DLX |
| Queue source max-length, publish mới bị NACK | `overflow=reject-publish` | Effective overflow, confirms | Publisher retry/backpressure; không chờ DLQ |
| Classic queue limit làm message cũ vào DLX | `drop-head` | `reason=maxlen` | Dự trù limits/retention |
| Quorum source at-least-once, DLQ không nhận | Target unavailable/unroutable | Quorum status, pending DL worker, logs | Sửa đích, giữ source data/policy |
| Đổi overflow, pending DL messages biến mất | `at-least-once` fallback | Policy diff + target confirmation | Incident data loss risk, reconcile IDs |
| Nhiều copies ở DLQ | At-least-once retry/fan-out | Event IDs, x-death, target status | Idempotent DLQ processing |
| Queue retry không về nguồn | TTL head-of-line hoặc DLX routing khác | Retry queue + bindings | Kiểm key, TTL, queue head |
| Message về lại nguồn mãi | Dead-letter cycle/retry policy | `x-death`/logs, redelivery | Bounded retry/quarantine |
| Quorum poison không vào DLQ | No DLX hoặc target sai lúc `delivery-limit` | Policy/type/x-delivery-count | Restore correct DLX + audit |
| Queue bị xóa bằng TTL, DLQ không có message | `x-expires` áp dụng cho queue | Queue lifecycle/config | Không mong queue TTL dead-letter |
| `queue.declare 403 ACCESS_REFUSED` | User thiếu configure/read/write DLX | Broker channel error | Tách topology deployer/least privilege |
| `PRECONDITION_FAILED` sau khi thêm x-DLX | Queue đã có args khác | Declared arguments vs existing | Dùng policies/migration, không delete queue |
| Publisher confirm OK, DLX sau đó mất message | Confirms khác thời điểm DLX, at-most-once | Source confirm log, DLX strategy | Thiết kế at-least-once + audit nếu critical |

### 19.1. Không chẩn đoán bằng một tín hiệu đơn lẻ

Một log `basic.nack invoked` từ app không chứng minh broker đã nhận `requeue=false` nếu channel mất kết nối trước khi frame tới broker. Tương tự, thấy queue empty sau deploy không nói được nó **bị consumer ACK**, **bị TTL**, **được DLX**, **bị purge**, hay **chưa từng được publish**.

**Trục kiểm chứng chính:** Có source event ID được publish/confirm? Có broker trigger? Source queue config hiệu lực? Exchange route? DLQ receipt ID? Business audit? Chỉ khi nối được chuỗi này mới kết luận nguyên nhân.

## 20. Runbook chẩn đoán production theo mức rủi ro

### Phase A — Khoanh vùng và ngăn thiệt hại thêm

1. Ghi thời điểm UTC, affected vhost/queue/exchange, RabbitMQ version, queue type, incident owner.
2. Xác định producer/consumer instance, có retry storm hoặc messages bị drop hay không.
3. Nếu đang nghi **loss dữ liệu**, **không** thay `dead-letter-strategy`/`overflow`, purge queue, xóa policy hoặc drop connections vô điều kiện.
4. Cảnh báo business owners nếu DLQ là control bắt buộc của luồng thanh toán/đơn hàng.
5. Bắt đầu lưu audit/event IDs ở nguồn độc lập với RabbitMQ, bảo vệ diagnostics logs.

### Phase B — Thu bằng chứng read-only

1. Xác minh initial publish path: exchange nguồn, binding, publisher confirm/return.
2. Xác định trigger: `reject=false requeue`, TTL, maxlen hoặc quorum delivery limit.
3. Đọc **effective queue DLX policy/arguments**; so vhost và priority.
4. Kiểm DLX exchange type/existence và binding/routing keys.
5. Kiểm DLQ status: queue existence, target quorum, limits, consumers, TTL.
6. Đọc broker logs/metrics, app ACK/NACK/retry logs và các event IDs có thể đối soát.

### Phase C — Phân nhánh theo dữ liệu đang ở đâu

| Vị trí nghi vấn | Ý nghĩa | Quyết định tạm thời |
| --- | --- | --- |
| Ở source ready/unacked | Có thể còn recoverable; chưa có broker dead-letter | Không xóa source; chẩn đoán consumer/trigger |
| Pending trong at-least-once quorum source | Broker giữ chờ target confirm | Sửa target topology/quorum, giữ strategy |
| Ở DLQ ready/unacked | Đường DLX đã hoạt động | Điều tra DLQ consumer hoặc retention |
| Ở consumer inbox/DB | Business đã xử lý, DLQ có thể trống hợp lệ | Không replay mù quáng |
| Không còn ở đâu và là at-most-once | Có thể đã mất trong DLX route | Tìm publisher outbox/replayable journal |
| Chưa từng confirmed vào source | Chưa có bằng chứng queue phải dead-letter | Điều tra initial publisher path |

### Phase D — Thay đổi nhỏ nhất, có phê duyệt

- Thiếu DLX exchange: deploy đúng exchange trong **cùng vhost**, version/type đã được duyệt.
- Sai binding/key: sửa routing có kiểm soát, kiểm ảnh hưởng các consumers khác.
- Policy không match: chỉnh pattern/priority, **giữ các keys khác của policy**.
- Hardcoded x-DLX khác: thiết kế migration/queue recreation an toàn thay vì xóa queue có dữ liệu.
- Spring requeue vô hạn: sửa retry/requeue behavior và **bounded attempts**; test trên staging.
- Quorum target unavailable: phục hồi member/quorum, không force recovery thiếu đa số.
- DLQ có consumer ăn nhanh: nâng audit/retention/alert, không dừng xử lý thật chỉ để thấy depth.

### Phase E — Kiểm hậu thay đổi

1. Dùng **test event ID trong queue riêng** hoặc replay được phê duyệt.
2. Tạo đúng dead-letter trigger, kiểm `reason` và queue/route.
3. Kiểm target receipt + stable event ID + `x-death` (đối với broker DLX).
4. Kiểm **negative scenario**: `requeue=true` không DLX, ACK không DLX.
5. Giám sát source/destination rates, duplicate IDs, DLQ consumers, alarms và pending DL messages.
6. So backlog/oldest event age và business recovery SLO, không dừng ở “policy đã update”.
7. Ghi audit: thay đổi gì, vì sao, dữ liệu có thể mất ở khoảng nào, ai phê duyệt.

### 20.1. Stop conditions — những thao tác không nên thử khi chưa biết nguyên nhân

- **Không** `queue.purge` nguồn/DLQ để “kiểm lại từ đầu” nếu còn dữ liệu cần xử lý.
- **Không** `queue.delete` rồi redeclare x-arguments chỉ để bật DLX, không có migration.
- **Không** đổi quorum `at-least-once` → `at-most-once` hoặc `overflow=drop-head` để “giảm backlog”.
- **Không** vô hiệu hóa publisher confirms/consumer manual ACK để làm lệnh test nhanh.
- **Không** replay mọi message DLQ về nguồn mà thiếu idempotency và bounded attempts.
- **Không** sửa DLX policy pattern `.*` trên toàn vhost vì một queue cụ thể đang lỗi.
- **Không** kết luận có/không mất message chỉ dựa `messages_ready=0`.

Nếu đủ bằng chứng để nghi at-most-once loss, ưu tiên **source outbox/event journal** để replay với stable IDs; xác định nguồn nào đã business commit để tránh double side effects.

## 21. Bài thực hành có hướng dẫn

**Điều kiện áp dụng:** Chỉ thực hiện trên RabbitMQ **lab/staging cô lập**, với vhost `orders_lab` và tên queues/exchanges chuyên dụng. Chuẩn bị Java 17+, `com.rabbitmq:amqp-client`, quyền quản trị lab và khả năng xem broker/queue metrics. Không publish dữ liệu thật, không purge queues đang có business data. Mỗi bài ghi **expected vs observed**, version, type và event ID.

### Lab A — Đường dead-letter đúng từ đầu đến cuối

1. Dùng `DeadLetterProbe` ở phần 16 để tạo source queue và DLQ với names unique.
2. Kiểm source queue arguments có `x-dead-letter-exchange` và `x-dead-letter-routing-key`.
3. Publish message persistent rồi đợi publisher confirm.
4. Gửi `basicNack(deliveryTag,false,false)` trên delivery lấy từ source.
5. Kiểm queue đích nhận đúng `messageId`, `x-death.reason=rejected` và `x-death.queue` là source name.
6. Ghi elapsed time từ NACK đến DLQ receipt.

**Đạt:** Cùng một ID xuất hiện ở source publish và DLQ nhận; không dựa vào cảm nhận “queue depth thay đổi”.

### Lab B — Lỗi routing key trên direct DLX

1. Tạo exchange `lab.dead.direct`, source queue `lab.dead.source`, DLQ `lab.dead.target`.
2. Set dead-letter-routing-key trên source là `dead.orders`.
3. Bind DLQ vào DLX bằng **key sai** `orders.dead`.
4. Publish một message có ID, reject không requeue.
5. Quan sát DLQ trống trong chiến lược at-most-once và broker logs/route evidence.
6. Sửa **binding** thành `dead.orders`. Publish **một message ID mới** và reject.
7. So hai IDs: message thứ nhất không mặc nhiên “quay lại” khi binding được sửa.

**Đạt:** Giải thích được tại sao DLX tồn tại vẫn không có messages ở đích và tại sao sửa binding **không hồi phục** message đã bị loại theo at-most-once.

### Lab C — Chọn policy sai và x-arguments override

1. Tạo source queue mới với `x-dead-letter-exchange=lab.old.dlx`.
2. Tạo policy match queue đặt `dead-letter-exchange=lab.new.dlx`.
3. Kiểm **effective** DLX của queue qua `arguments`, `policy` và Management API.
4. Trigger reject false, xem exchange nào thực sự nhận đường republish.
5. Ghi vì sao user policy không override được x-DLX cùng key.
6. Với một queue **khác chưa có hardcoded x-DLX**, áp policy và chứng minh dynamic update có hiệu lực.

**Đạt:** Không cố xóa queue có data để sửa chỉ vì file policy trông đúng.

### Lab D — `basic.nack(requeue=true)` không tạo `x-death`

1. Dùng source queue có DLX đã xác minh đúng.
2. Publish một message test và lấy bằng `basicGet(..., false)`.
3. Gọi `basicNack(tag,false,true)`.
4. Quan sát message trở lại source/được redeliver, không tăng DLQ như trường hợp `false`.
5. Lần nhận sau gọi `basicNack(tag,false,false)`, kiểm DLQ có `reason=rejected`.
6. Đối chiếu `x-delivery-count` với `x-death` nếu source là quorum queue.

**Đạt:** Phân biệt **redelivery** và **dead-letter**, không dùng `x-death.count` làm tổng số attempts.

### Lab E — Message TTL và queue TTL

1. Tạo source queue không có consumer, policy message TTL 2.000 ms và DLX hợp lệ.
2. Publish một test event, không ACK/consume.
3. Quan sát message chuyển sang DLQ với `x-death.reason=expired` trong khoảng thích hợp.
4. Tạo một queue **khác hoàn toàn**, có `x-expires`; để queue unused cho tới khi nó tự bị xóa.
5. Chứng minh queue expiry **không dead-letter toàn bộ messages**.
6. Thử per-message expiration sau message đầu có TTL lâu để quan sát **head-of-line delay**.

**Đạt:** Biết lúc nào kiểm `expired` và lúc nào việc queue biến mất không liên quan DLX.

### Lab F — Classic max-length và `overflow`

1. Tạo **classic queue mới** với `max-length=2`, `overflow=drop-head`, DLX hợp lệ.
2. Publish A, B, C bằng confirms, không có consumer.
3. Quan sát A có thể chuyển sang DLQ với `reason=maxlen` khi giới hạn được thực thi.
4. Tạo queue mới khác với `overflow=reject-publish` và cùng limit.
5. Publish A, B, C; kiểm confirm NACK cho C theo limit semantics, **không mặc nhiên có C ở DLQ**.
6. Tách kết quả khỏi `reject-publish-dlx`, cơ chế chỉ có cho **classic queues** khi được cấu hình.

**Đạt:** Không kết luận “overflow không hoạt động” chỉ vì message mới bị reject mà không vào DLQ.

### Lab G — Quorum `delivery-limit` và dead-letter

1. Tạo cluster lab đủ members cho một source quorum queue.
2. Cấu hình `delivery-limit` thấp **chỉ cho queue test**, DLX/target đã tạo và được xác minh.
3. Publish một message có stable ID, dùng consumer manual ACK và nhiều lần requeue có kiểm soát.
4. Kiểm khi vượt limit, broker đưa message qua DLX với `reason=delivery_limit`.
5. So `x-delivery-count`/queue type với số lần listener test thực sự chạy.
6. Kiểm nếu không có DLX, message poison có thể bị drop.

**Đạt:** Không coi delivery limit là listener retry interceptor hay một thiết lập áp dụng y hệt cho classic queues.

### Lab H — Quorum at-least-once khi target không khả dụng

1. Tạo source quorum queue ba members và một DLQ **lab** có DLX bindings đúng.
2. Bật `dead-letter-strategy=at-least-once`, `overflow=reject-publish` và kiểm feature requirements.
3. Tạm **làm target unavailable** trong lab theo cách không hủy dữ liệu, ví dụ dừng đủ members của target quorum queue độc lập khi đã có runbook an toàn; không làm trên cluster đang phục vụ traffic khác.
4. Publish/reject message từ source; kiểm **source giữ pending dead-letter** và target chưa có receipt.
5. Khôi phục target availability, chờ internal DL worker retry; kiểm đúng ID tới DLQ.
6. Kiểm cả trường hợp target nhận duplicate để xác nhận DLQ consumer cần idempotency.
7. **Không** chuyển strategy về at-most-once trong khi pending, vì có thể xóa dữ liệu đang chờ.

**Đạt:** Hiểu sự khác nhau giữa “DLQ trống do đang retry an toàn” và “at-most-once đã drop message”.

### Lab I — Spring Boot exception bị requeue

1. Dùng source queue/DLX/DLQ đúng topology trong lab, consumer Spring `@RabbitListener`.
2. Để `default-requeue-rejected=true`, ném business exception có kiểm soát.
3. Quan sát message có thể tiếp tục redelivery ở source và DLQ không tăng.
4. Chuyển sang bounded retry rồi dùng `AmqpRejectAndDontRequeueException` khi hết attempts.
5. Xác nhận DLQ nhận message có `x-death.reason=rejected`.
6. So với `RepublishMessageRecoverer` gửi tới error exchange; kiểm metadata khác với broker DLX.

**Đạt:** Tìm ra cơ chế ACK/requeue thực, không kết luận broker DLX sai chỉ vì Java ném exception.

### Lab J — DLQ consumer ăn hết message

1. Tạo DLQ listener ghi **eventId vào inbox table test** và ACK sau transaction commit.
2. Publish/reject vài messages từ source.
3. Quan sát DLQ ready thường 0 nhưng business inbox chứa IDs và DLQ ingress/ack metrics tăng.
4. Tạm dừng **duy nhất consumer lab được phép**, publish thêm message test; queue ready sẽ có thể tăng để kiểm đường route.
5. Khôi phục consumer lab và so logical event IDs, không publish duplicates để làm đẹp số đo.

**Đạt:** Nhận ra queue trống là hiện tượng đúng khi DLQ worker xử lý nhanh.

### 21.1. Bảng kết quả mẫu

| Run | Trigger | Effective DLX / key | Expected | Actual/Evidence |
| --- | --- | --- | --- | --- |
| DLX-A | Reject false | `lab.dead` / `dead.test` | DLQ nhận, `reason=rejected` | (điền sau test) |
| DLX-B | Reject false + key sai | Direct DLX / key không match | DLQ trống, at-most-once loss risk | (điền) |
| DLX-C | Policy vs x-args | x-DLX thắng cùng key | Route theo x-DLX | (điền) |
| DLX-D | Requeue true | DLX đúng nhưng trigger sai | Source redeliver | (điền) |
| DLX-E | Message TTL | `message-ttl=2000` | `reason=expired` | (điền) |
| DLX-F | Classic drop-head | `max-length=2` | `reason=maxlen` | (điền) |
| DLX-G | Quorum delivery-limit | DLX đúng | `reason=delivery_limit` | (điền) |
| DLX-H | Quorum at-least-once | Target unavailable rồi restore | Pending → DLQ receipt | (điền) |
| DLX-I | Spring retry | Requeue true rồi reject false | Không DLX → có DLX | (điền) |
| DLX-J | DLQ worker | DLQ ingress + consumer ACK | Ready=0 nhưng receipt có ID | (điền) |

**Expected chỉ là kỳ vọng học thuật.** Không tuyên bố kết quả PASS nếu chưa thực sự chạy broker test. Ghi cả trường hợp version behavior khác tài liệu và nguyên nhân đang điều tra.

## 22. Các mẫu cấu hình đáng kiểm tra trước khi triển khai

### 22.1. Production-like policy cho classic source

```bash
# Chỉ minh họa trong vhost lab, queue name chính xác.
rabbitmqctl set_policy -p orders_lab \
  ORDERS_FAILURE_DLX '^orders[.]process$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"dead.orders"}' \
  --apply-to classic_queues --priority 20
```

Policy này **chỉ định tuyến dead letters**, không định nghĩa retry policy, không tạo exchange/queue/binding và **không đảm bảo at-least-once**. Trong hạ tầng thật phải có một bước deploy topology:

```text
exchange orders.dlx (direct, durable)
queue orders.dlq (durable, policy retention phù hợp)
binding orders.dlx --dead.orders--> orders.dlq
source queue orders.process (durable, đúng queue type)
```

### 22.2. Quorum source cần dữ liệu dead-letter bền vững

```bash
rabbitmqctl set_policy -p orders_lab \
  ORDERS_QQ_SAFE '^orders[.]process[.]qq$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"dead.orders",
    "dead-letter-strategy":"at-least-once",
    "overflow":"reject-publish",
    "max-length":100000}' \
  --apply-to quorum_queues --priority 30
```

Đây **không phải** con số limit được khuyến nghị mặc định cho mọi production. Cần xét số events/s, message sizes, replication, retention, DLQ backlog, broker alarms, CPU/memory của internal DL worker và khả năng chịu lỗi target queue.

### 22.3. Java queue declaration dùng x-arguments khi nào?

```java
Map<String, Object> arguments = Map.of(
    "x-dead-letter-exchange", "orders.dlx",
    "x-dead-letter-routing-key", "dead.orders"
);
channel.queueDeclare(
    "orders.process", true, false, false, arguments);
```

Đây là cú pháp hợp lệ để **khai báo một queue mới** hoặc queue có arguments đã hoàn toàn tương đương. Nhưng RabbitMQ khuyến nghị policies vì thay `x-dead-letter-exchange` hardcoded trên queue đang tồn tại có thể gây `PRECONDITION_FAILED` nếu args không tương đương. Không xóa queue hiện hữu để đổi một argument khi chưa có migration/message preservation plan.

### 22.4. DLQ cần retention và ownership riêng

DLQ là **quarantine** cho dữ liệu không xử lý được, không phải điểm xóa bỏ vô thời hạn:

- Ai được phép **read/ack/purge/replay** DLQ?
- Có TTL, max-length, disk budget và cảnh báo khi retention gần hết không?
- Có business audit IDs và lý do lỗi gốc không?
- Khi replay, có **idempotency** và giới hạn số attempts không?
- Có route sai làm DLQ lại dead-letter về nguồn không?
- Có khả năng mất target quorum/region và cơ chế bảo vệ phù hợp không?

**Đừng cấp quyền `.* .* .*` cho mọi service** chỉ để cho nó tạo DLX/DLQ. Tách quyền topology-deployer và runtime publisher/consumer, dùng `rabbitmqctl list_user_permissions`/logs để phân loại lỗi quyền.

## 23. Checklist bàn giao incident “DLX không nhận message”

| Hạng mục | Bằng chứng tối thiểu để đóng incident |
| --- | --- |
| Phạm vi | Vhost, source queue, queue type, target DLQ, broker version |
| Initial publish | Exchange nguồn, routing key, publisher ACK/NACK/return, event IDs |
| Trigger | Reject `requeue=false`, TTL expiry, maxlen hoặc delivery limit đã xảy ra |
| Source config | `arguments` + effective user/operator policies, priority và overrides |
| DLX | Exchange tồn tại, cùng vhost, đúng type |
| Binding | Key/headers/fanout route đúng target queue |
| Target | DLQ tồn tại, durable/quorum availability, limits, TTL/consumers |
| Permission | Topology declare ACL đúng; không nới quyền quá mức |
| Strategy | Classic/quorum, `at-most-once` hay `at-least-once` |
| Durability | Persistent messages, target durable, quorum member health |
| DL event audit | Event ID ở source và DLQ/inbox, `x-death.reason`/`queue` |
| Loss risk | IDs unrecoverable hoặc đang pending/source replayable |
| Spring behavior | ACK/NACK, requeue setting, converter error handler, retry/recoverer |
| RTO | Lúc incident bắt đầu tới khi đúng luồng xử lý đã phục hồi |
| Backlog | Source/DLQ backlog và oldest-message age trong SLO |
| Regression | Positive trigger + negative ACK/requeue cases đạt |
| IaC drift | Policy/topology/credentials được cập nhật trong source of truth |
| Security | Không log secrets, không purge/rewrite data khi chưa được duyệt |
| Ownership | Có change approver, runbook, follow-up owner và thời hạn |

### 23.1. Mẫu báo cáo nguyên nhân gốc

```text
Incident: DLX routing failure
UTC start: 2026-11-28T08:00:00Z
RabbitMQ node/version: rabbit@rmq1 / 4.4.x
Vhost: orders_lab
Source: orders.process (classic)
Trigger: basic.nack(requeue=false), reason=rejected
Effective DLX: orders.dlx (direct)
Effective DL routing key: orders.created
Observed DLQ binding: orders.dlx --dead.orders--> orders.dlq
Root cause: direct exchange routing key mismatch

Before mitigation:
  at-most-once strategy: yes
  accepted message IDs potentially affected: [audit reference]
  DLQ receipt IDs: [audit reference]
Mitigation:
  approved binding/policy fix, no queue purge
  test eventId dr-001 routed to DLQ
  x-death reason/queue validated
Result:
  RabbitMQ route restored
  backlog/business status verified
  data loss still subject to independent reconciliation
Action:
  CI topology/ACL test and dead-letter canary
```

Đây là **mẫu giả định**, không phải một sự cố đã xảy ra. Với các trường `[audit reference]`, thay bằng internal evidence links sau khi có dữ liệu. Không công bố “không mất message” chỉ vì test event mới đã được chuyển tới DLQ; phải đánh giá **những message bị ảnh hưởng trước khi sửa**.

## 24. Những hiểu lầm thường gặp

### 24.1. “Ném exception thì RabbitMQ tự đẩy sang DLX”

Không. RabbitMQ chỉ thấy ACK/NACK/REJECT và queue events. Spring/Java framework phải biến exception thành broker operation. Nếu `requeue=true`, message quay lại source.

### 24.2. “Có exchange DLX rồi nên đủ”

Không. Cần effective config trên source queue, cùng vhost, binding match, target tồn tại/available và trigger thực sự.

### 24.3. “Tạo policy sẽ ghi đè mọi x-arguments”

Không. Client `x-dead-letter-exchange` hardcoded thường **ưu tiên** hơn user policy cùng key. Một policy priority cao hơn cũng có thể làm policy mong muốn không được áp dụng.

### 24.4. “DLQ trống chứng minh chưa từng nhận message”

Không. DLQ consumer có thể đã ACK, target TTL có thể đã xóa, hoặc dead-letter at-most-once đã drop do routing failure. Xem ingress/ack/event IDs.

### 24.5. “Queue TTL giống message TTL”

Không. `x-expires` xóa queue sau thời gian không dùng; messages trong queue không được dead-letter như từng message expired.

### 24.6. “TTL hết 5 giây thì chắc chắn DLQ có message sau 5 giây”

Không. Với per-message TTL, head-of-line và thời điểm xử lý expiration có thể trì hoãn dead-letter; message cũng có thể bị consumer nhận và ACK trước khi hết TTL.

### 24.7. “Publisher confirm ACK bảo đảm message được dead-letter an toàn”

Không. Publisher confirm là cho **publish ban đầu**; broker dead-letter nội bộ mặc định là `at-most-once`. Muốn bảo đảm chuyển đến target hơn, cân nhắc quorum `at-least-once` đúng điều kiện.

### 24.8. “At-least-once nghĩa là DLQ không có duplicates”

Không. Retry nội bộ có thể phát lại message khi fan-out hoặc confirm chưa rõ kết quả; target consumers vẫn cần idempotency theo stable IDs.

### 24.9. “At-least-once enabled là đủ, không cần overflow config”

Không. Quorum at-least-once yêu cầu `overflow=reject-publish`. `drop-head` không đáp ứng điều kiện; đổi từ cấu hình an toàn về fallback có thể làm mất messages đang pending.

### 24.10. “x-death.count là tổng số lần consumer chạy”

Không. `x-death` đếm dead-letter events theo cặp **queue/reason**. `basic.nack(requeue=true)` không tạo death event; một DLQ consumer có thể thấy counts từ nhiều queues và reasons.

### 24.11. “Đặt max-length rồi publish mới vào DLQ”

Không mặc định. `drop-head` loại messages cũ; `reject-publish` từ chối publishes mới mà không DLX chúng; `reject-publish-dlx` là behavior riêng của classic queue khi được cấu hình.

### 24.12. “Đổi queue x-DLX bằng cách redeclare”

Không được xem là thao tác an toàn. Khác x-arguments trên queue có sẵn có thể gây `406 PRECONDITION_FAILED`; dùng policies khi phù hợp hoặc migration theo runbook có bảo toàn dữ liệu.

### 24.13. “Đường retry TTL không thể làm mất message”

Có thể xảy ra dead-letter cycles, routing failure hoặc at-most-once loss trong các bước chuyển queue. Đối với quorum queues hiện đại, xem cơ chế delayed retry phù hợp; với retry topology cũ, test từng phase và có bounds.

### 24.14. “Quorum source có majority thì đích cũng an toàn”

Quorum source giữ message tốt hơn khi được confirm ban đầu, nhưng dead-letter target có thể là classic queue không durable hoặc quorum queue mất majority. Kiểm cả **source và target durability/availability**.

## 25. Câu hỏi tự kiểm tra

1. DLX là queue hay exchange? Nó có tự lưu message không?
2. Bốn nguyên nhân RabbitMQ 4.4 có thể dead-letter một message là gì?
3. `basicAck` có làm message đi DLX không?
4. `basicNack(tag,false,true)` khác `basicNack(tag,false,false)` như thế nào?
5. Java listener ném exception có đảm bảo RabbitMQ nhận `requeue=false` không?
6. Channel bị đóng khi delivery chưa ACK sẽ luôn dead-letter message chứ?
7. Tại sao xóa toàn bộ queue qua `x-expires` không tạo dead-letter từng message?
8. Source queue có DLX trong policy, nhưng `x-dead-letter-exchange` trong queue arguments trỏ tới exchange khác. Cái nào thường ưu tiên?
9. Nếu hai policies cùng match một queue, priority quyết định thế nào?
10. Vì sao thêm một policy mới priority cao có thể vô tình làm mất TTL/max-length keys cũ?
11. Source queue ở `orders_lab` có dùng DLX exchange ở vhost `/` trực tiếp được không?
12. DLX direct có binding `dead.orders`, message dead-letter với key `orders.created`. Kết quả gì?
13. Nếu không đặt `dead-letter-routing-key`, RabbitMQ dùng routing keys nào?
14. `fanout`, `direct` và `topic` khác nhau thế nào khi route dead letters?
15. Tại sao `orders.dlx` tồn tại nhưng DLQ có thể vẫn không nhận một message nào?
16. Một message expired theo per-message TTL có thể phải chờ phía sau một message chưa expired không?
17. `x-message-ttl` và `expiration` khác nhau ở điểm nào?
18. Nếu queue source có consumer đã ACK trước thời điểm message hết hạn, còn lý do `expired` để đưa sang DLX không?
19. `x-expires` có ảnh hưởng queue hay message? Kết quả với dữ liệu trong queue?
20. Với `overflow=drop-head`, message cũ hay publish mới bị ảnh hưởng khi queue full?
21. Với `overflow=reject-publish`, publisher nhận tín hiệu gì khi bật confirms?
22. `reject-publish-dlx` có được quorum queues hỗ trợ không?
23. `x-death.reason=maxlen` thường có ý nghĩa gì?
24. `x-death` là header AMQP 0-9-1 hay AMQP 1.0 annotation? Tương ứng bên AMQP 1.0 là gì?
25. Vì sao `x-death.count` không nhất thiết bằng số listener attempts?
26. `x-first-death-queue` và `x-last-death-queue` có giống nhau trong một retry loop không?
27. Quorum queue `delivery-limit` khác gì với việc consumer gọi `requeue=false` ngay lần đầu?
28. Khi không có DLX, message vượt quorum delivery-limit có thể gặp hậu quả gì?
29. Vì sao quorum `at-most-once` có thể mất message trong đường dead-letter khi DLX missing?
30. Những điều kiện nào bắt buộc để quorum `at-least-once` dead lettering hoạt động?
31. Tại sao `overflow=drop-head` làm mất bảo đảm at-least-once?
32. Nếu DLX target queue mất majority, source quorum at-least-once có thể làm gì với pending dead letters?
33. Vì sao at-least-once có thể tạo duplicate ở target DLQ?
34. Nếu chuyển `at-least-once` sang `at-most-once` giữa incident, rủi ro cụ thể là gì?
35. Một target classic queue không durable, message transient: có survive restart chỉ vì source quorum queue durable không?
36. Vì sao một Spring `@RabbitListener` throw exception có thể bị redeliver mãi thay vì vào DLQ?
37. Spring `acknowledge-mode=AUTO` khác Java Client `autoAck=true` ra sao?
38. `AmqpRejectAndDontRequeueException` làm thay đổi quyết định gì của listener container?
39. `RepublishMessageRecoverer` có bắt buộc tạo `x-death` không? Vì sao?
40. Sau khi sửa DLX policy, bằng chứng nào cần có trước khi khẳng định hệ thống đã phục hồi và không còn mất message?

## Tài liệu tham khảo

- [RabbitMQ 4.4 — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): bốn triggers, DLX policies/x-args, routing, cycles, internal confirm semantics và `x-death`.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue TTL, per-message expiration và head-of-line.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, `overflow`, reject vs dead-letter.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): `delivery-limit`, `at-least-once` dead lettering, worker retries và failure limitations.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): policy pattern, priority, operator policy và precedence so với x-arguments.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout/headers và binding routing semantics.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`/`basic.nack`, confirms và kết quả publish.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): configure/read/write checks lúc queue declaration với DLX.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel exceptions như `403 ACCESS_REFUSED` và `406 PRECONDITION_FAILED`.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queues/exchanges/node metrics và log.
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): exporter và detailed metrics.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): resource namespaces và permissions.
- [RabbitMQ — rabbitmqctl CLI](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues`, `list_exchanges`, `list_bindings`, `list_policies`, `set_policy`.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `basicReject`, `basicNack`, queue declare, publisher confirms.
- [Spring AMQP — Resilience and Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): requeue policy, `AmqpRejectAndDontRequeueException` và retry.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler` và fatal conversion failures.
- [Spring AMQP — Receiving Messages / Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `@RabbitListener`, listener container và acknowledgement.

**Ghi nhớ:** Khi **DLX không nhận được dữ liệu**, đừng vội thay đổi policy hoặc xóa queue. Trước hết xác minh message đã vào source và **đã gặp một trong bốn trigger**; tiếp đó kiểm **effective DLX config, vhost, exchange, routing key, bindings, target availability**. Đọc `x-death` theo ID để biết lịch sử thật, phân biệt `nack requeue=true` với `false`, và nhớ **quorum at-least-once** có thể giữ messages tại nguồn trong lúc target lỗi. Chỉ kết luận thành công sau khi test **cùng eventId đi đúng source → DLX → DLQ**, không nới quyền/hủy message và có bằng chứng xử lý backlog hoặc replay khi cần.
