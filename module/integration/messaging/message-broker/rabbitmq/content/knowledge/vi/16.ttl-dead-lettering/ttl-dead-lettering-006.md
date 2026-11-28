# Cấu hình DLX bằng policy hoặc optional arguments

> **Chương:** TTL và dead lettering  
> **Bài học:** Cấu hình DLX bằng policy hoặc optional arguments  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding, routing và cơ chế gửi nhận qua Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu và vấn đề cần giải quyết

Một consumer nhận thông điệp `order.created` nhưng phát hiện payload sai schema, rồi gọi `basic.reject(tag, false)`. Nếu source queue không có cơ chế dead-letter hoặc broker không route được thông điệp bị từ chối, dữ liệu có thể bị loại mà đội vận hành không có bản để kiểm tra. RabbitMQ cung cấp **Dead Letter Exchange (DLX)** để republish thông điệp đã chết từ **source queue** sang một exchange khác, thường được bind tới **Dead Letter Queue (DLQ)**.

Câu hỏi trung tâm của bài: **Nên chỉ định DLX qua RabbitMQ policy hay bằng optional arguments khi declare queue? Cấu hình ở đâu để lỗi thực sự đến DLQ?**

Sau bài này, bạn có thể:

1. Phân biệt **source queue**, **DLX (exchange)**, **DLQ (queue)**, routing key và binding.
2. Nêu nguyên nhân dead-letter: consumer reject/NACK không requeue; message TTL hết hạn; queue length overflow; và quorum delivery limit.
3. Cấu hình `dead-letter-exchange` / `dead-letter-routing-key` bằng RabbitMQ **policy**, với regex/priority/vhost đúng.
4. Cấu hình `x-dead-letter-exchange` / `x-dead-letter-routing-key` bằng **optional queue arguments** ở Java Client hoặc Spring AMQP.
5. Giải thích **precedence: client x-arguments thắng regular policy** nếu cùng đặt DLX key; vì sao hardcode khó thay đổi sau khi queue đã tồn tại.
6. Xác nhận quyền **configure/read/write**, exchange và binding **trong cùng vhost**; tránh missing DLX/unroutable/loop.
7. Phân biệt message TTL (`message-ttl`, `x-message-ttl`, `expiration`) và queue TTL (`expires`, `x-expires`).
8. Đọc `x-death` và các headers first/last death để điều tra nguồn gốc lỗi.
9. Hiểu tính tin cậy của dead-lettering mặc định và điều kiện bật **at-least-once dead-lettering** trên source quorum queue.
10. Thực hành Java 17, Spring AMQP, Management UI/CLI/HTTP API; quan sát DLQ sau reject và TTL, rồi chọn policy triển khai an toàn.

**Nghiệm thu lab:** tạo một DLX direct, một DLQ và ba source queues độc lập: queue nhận DLX qua policy; queue nhận DLX qua x-arguments; queue có TTL+DLX qua policy. Publish message có event ID, reject không requeue hoặc đợi message hết TTL. Đọc message trong DLQ và xác nhận nguyên nhân `x-death.reason` là `rejected` hoặc `expired`. Không phải xóa/purge queue production.

> **Nguyên tắc:** DLX là **exchange**, không phải một loại queue đặc biệt; RabbitMQ không tự tạo DLQ hoặc binding chỉ vì bạn đặt `dead-letter-exchange`. Muốn không mất thông điệp, phải hoàn thiện cả topology, permissions, monitoring và quy trình xử lý DLQ.

## 2. Sơ đồ luồng dead-letter

```mermaid
flowchart LR
    P["Publisher"] -->|"orders.created"| E{"business.events"}
    E --> Q[("orders.work.q\nsource queue")]
    Q -->|"delivery"| C["Consumer"]
    C -->|"basic.reject(tag,false)"| Q
    Q -->|"dead-letter republish\nroutingKey=failed"| X{"orders.dlx\ndirect exchange"}
    X -->|"binding failed"| D[("orders.dead.q\nDLQ")]
    D -->|"manual inspect / controlled redrive"| O["Operator hoặc DLQ worker"]
```

1. Publisher gửi vào exchange nghiệp vụ, message được route tới source queue.
2. Consumer nhận delivery theo chế độ acknowledgement phù hợp; khi message không xử lý được, nó quyết định ACK, retry hay reject.
3. Với điều kiện dead-letter, **source queue** republish qua DLX đã cấu hình.
4. **DLX route theo routing key**, binding và exchange type để message vào target queue.
5. Target DLQ là một queue thông thường, cần lifecycle, retention, alert, permissions, consumer/quy trình redrive riêng.

| Thuật ngữ | Định nghĩa | Cần cấu hình gì? |
|---|---|---|
| Source queue | Queue thông điệp được tiêu thụ và có thể chết. | DLX policy/arguments; TTL, queue limit hoặc consumer ACK handling. |
| DLX | Exchange dùng khi broker republish thông điệp chết. | Declare exchange, type/durability và đúng vhost. |
| DLQ | Queue nhận thông điệp sau DLX routing. | Declare target, bind vào DLX; retention và monitoring. |
| Dead-letter routing key | Key dùng khi republish tới DLX. | Optional trong policy/argument; nếu thiếu thì dùng routing key(s) gốc. |
| Retry queue | Queue dùng để trì hoãn thử lại (không nhất thiết là DLQ cuối). | TTL + DLX trở lại nguồn hoặc delayed retry native tùy loại queue. |
| Publisher outbox | Lưu sự kiện chưa được broker xác nhận publish. | Thành phần ứng dụng, không tự được DLX thay thế. |

### 2.1 DLX được gắn trên source queue, không phải DLQ

```mermaid
flowchart TB
    S[("SOURCE queue\npolicy: dead-letter-exchange=orders.dlx")] -->|"dead-letter"| X{"orders.dlx"}
    X -->|"binding failed"| D[("DLQ\norders.dead.q")]
```

**Đúng:** policy/x-arguments nằm trên **source queue**. **Sai:** chỉ declare một queue tên `orders.dead.q` rồi tưởng mọi message reject của toàn vhost sẽ tự chuyển đến đó. RabbitMQ không biết bạn muốn dùng DLQ nào nếu thiếu cấu hình trên nguồn và binding đích.

## 3. Những sự kiện nào tạo dead letter?

| Trigger | AMQP/điều kiện | `x-death.reason` thường gặp | Diễn giải |
|---|---|---|---|
| Reject không requeue | `channel.basicReject(tag, false)` | `rejected` | Source queue chuyển message qua DLX nếu được cấu hình. |
| NACK không requeue | `channel.basicNack(tag, false, false)` | `rejected` | Hai `false` lần lượt là `multiple` và `requeue`. |
| Hết hạn **message** | `message-ttl`/`x-message-ttl`/`expiration` | `expired` | Message có TTL đã quá hạn trong queue. |
| Bị loại vì length limit | `max-length`, `max-length-bytes` và overflow phù hợp | `maxlen` | Message bị evict/dead-letter theo chính sách queue type. |
| Vượt quorum delivery limit | `delivery-limit` trên quorum queue | `delivery_limit` | Nhiều lần delivery thất bại vượt hạn mức. |

**Những hành động không tự kích hoạt DLX:**

- `basicAck(tag,false)`: đã ACK nên rời queue bình thường.
- `basicNack(tag,false,true)`: **requeue**, không dead-letter ngay.
- Publisher gửi vào exchange không tồn tại: channel có thể bị đóng `404 NOT_FOUND` trước khi message đến source queue.
- Publisher gửi tới exchange không có binding khớp: không có source queue để thực hiện dead-letter; dùng `mandatory/basic.return` hoặc alternate exchange.
- **Queue** hết lease `expires`/`x-expires` và bị xóa: RabbitMQ **không dead-letter** những message còn bên trong.
- `queue.purge`: xóa Ready messages, **không phải** dead-letter trigger.
- Consumer mất connection chưa ACK: broker thường requeue delivery, không mặc định đẩy DLQ ngay (trừ các điều kiện/quy tắc riêng khác sau đó).

### 3.1 Chọn ACK, NACK hay DLQ

```mermaid
flowchart TD
    A["Nhận delivery\nmanual ack"] --> B{"Xử lý thế nào?"}
    B -->|"COMMIT thành công"| K["basicAck(tag,false)"]
    B -->|"Transient, cần retry"| R["Retry có backoff\nhoặc basicNack(...,true)"]
    B -->|"Permanent / invalid"| N["basicReject(tag,false)"]
    N --> X{"Source có DLX\nvà DLX route tới DLQ?"}
    X -->|"Có"| D[("DLQ")]
    X -->|"Không"| L["Có thể mất message"]
```

**Chú ý:** lặp liên tục `basicNack(...,requeue=true)` khi DB down có thể tạo redelivery storm. DLX không tự thêm độ trễ, giới hạn thử lại hoặc sửa lỗi payload; bạn phải thiết kế retry/alert/quarantine.

## 4. Policy hay optional arguments?

| Tiêu chí | **RabbitMQ policy** | **Optional queue arguments** |
|---|---|---|
| Keys | `dead-letter-exchange`, `dead-letter-routing-key` | `x-dead-letter-exchange`, `x-dead-letter-routing-key` |
| Vị trí | RabbitMQ server policy trong một vhost, áp theo pattern. | AMQP `queue.declare` ở client/JAVA/Spring. |
| Thay đổi khi queue đã tồn tại | Có thể cập nhật policy động. | Hardcoded args có thể cần tạo queue mới/migration khi đổi. |
| Phạm vi | Nhiều queue theo regex, `--apply-to queues`. | Cấu hình riêng cho mỗi queue declare. |
| Quản lý | Admin CLI/UI/HTTP API, phù hợp IaC/operational rollout. | Theo release của ứng dụng, khó điều chỉnh khẩn cấp. |
| Khi cả hai cùng đặt một key DLX | **Thua client x-argument**. | **Thắng regular policy**. |
| Rủi ro | Regex quá rộng, sai vhost, policy priority khác. | Redeclare arguments không tương đương → `406 PRECONDITION_FAILED`. |
| Chọn dùng | Production, nhiều queues, routing thay đổi theo vận hành. | Lab, topology cố định, tạo queue hoàn toàn mới. |

Tài liệu RabbitMQ khuyến nghị ưu tiên **policies** thay vì hardcoded x-arguments cho DLX. Lưu ý **một regular policy được chọn** cho mỗi queue tại một thời điểm: không nên đặt TTL một policy và DLX một policy cùng pattern rồi kỳ vọng RabbitMQ tự merge tất cả definitions.

### 4.1 Quy tắc namespace key

**Đúng khi set policy:**

```json
{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}
```

**Đúng khi queue declare:**

```java
Map<String, Object> args = Map.of(
    "x-dead-letter-exchange", "lab.dlx.006.exchange",
    "x-dead-letter-routing-key", "failed"
);
```

Không tự thêm prefix `x-` vào **policy key**, hoặc bỏ prefix `x-` trong **optional queue arguments**.

## 5. Cấu hình DLX bằng policy

### 5.1 Topology cho phần lab

```text
RabbitMQ test vhost: /
DLX: lab.dlx.006.exchange             (direct, durable)
Binding key: failed
DLQ: lab.dlx.006.dead.q               (durable)
Source 1: lab.dlx.006.policy.q         (DLX bằng policy)
Source 2: lab.dlx.006.arguments.q      (DLX bằng x-arguments)
Source 3: lab.dlx.006.ttl.q            (TTL và DLX bằng policy)
```

Bước đầu nên tạo **DLX, target queue và binding**, rồi tạo source queues, cuối cùng apply policy. Bởi RabbitMQ cho phép queue tham chiếu một DLX **chưa tồn tại** khi khai báo, nhưng nếu DLX vẫn thiếu **tại thời điểm dead-letter**, thông điệp có thể bị mất.

### 5.2 Policy gán DLX + routing key cho source

Trên RabbitMQ node mà bạn được phép quản trị **vhost test**, chạy Bash:

```bash
rabbitmqctl set_policy -p / lab-dlx-006-source \
  '^lab\.dlx\.006\.policy\.q$' \
  '{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 5
```

- `-p /`: vhost `/`; thay khi triển khai ở vhost khác.
- `lab-dlx-006-source`: tên policy dành riêng cho lab.
- Regex `^lab\.dlx\.006\.policy\.q$` chỉ match **một source queue**, không ảnh hưởng queue khác.
- `dead-letter-exchange` là tên **exchange cùng vhost**, không phải queue name.
- `dead-letter-routing-key=failed` phải khớp binding của target DLQ.
- `--priority 5` là **priority của regular policy**, không phải priority của message.
- `--apply-to queues`: chỉ áp policy cho queue (không áp lên exchange).

**Đây chỉ là thao tác policy**. Nó không tự declare exchange `lab.dlx.006.exchange`, không tạo DLQ và không tạo binding; phải provisioning topology trước.

### 5.3 Policy gộp message TTL và DLX

```bash
rabbitmqctl set_policy -p / lab-dlx-006-ttl \
  '^lab\.dlx\.006\.ttl\.q$' \
  '{"message-ttl":2000,"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 5
```

TTL `2000` tính bằng **mili-giây**. Khi message chưa được consumer nhận mà quá hạn trong queue, message được dead-letter. Điều quan sát thực tế có thể trễ hơn đúng 2000 ms vì quét TTL, scheduling và queue type.

Đặt **TTL và DLX trong cùng policy được chọn**, tránh hai regular policies có regex chồng lấn chỉ áp dụng một nửa cấu hình.

### 5.4 PowerShell

JSON quoting của PowerShell 5.1 khác Bash. Để không phụ thuộc nối dòng, viết lệnh trên một dòng:

```powershell
rabbitmqctl.bat set_policy -p / lab-dlx-006-source '^lab\.dlx\.006\.policy\.q$' "{""dead-letter-exchange"":""lab.dlx.006.exchange"",""dead-letter-routing-key"":""failed""}" --apply-to queues --priority 5

rabbitmqctl.bat set_policy -p / lab-dlx-006-ttl '^lab\.dlx\.006\.ttl\.q$' "{""message-ttl"":2000,""dead-letter-exchange"":""lab.dlx.006.exchange"",""dead-letter-routing-key"":""failed""}" --apply-to queues --priority 5
```

Nếu CLI không sẵn có ở máy người học, có thể sử dụng Management UI/HTTP API với quyền được cấp. **Không** chạy lệnh trên vhost production chỉ để kiểm tra bài.

### 5.5 Xem policy và xác nhận hiệu lực

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_operator_policies -p /
rabbitmqctl list_queues -p / \
  name type arguments policy operator_policy \
  messages_ready messages_unacknowledged consumers
```

Management UI → **Admin → Policies** để kiểm tra pattern, definition và policy priority. Trong **Queues and Streams → source queue**, kiểm tra policy và arguments hiện tại. Nếu không thấy policy được áp, kiểm tra vhost, regexp, regular policy priority và x-arguments đã hardcode.

### 5.6 Cập nhật và rollback policy

Giả sử đội vận hành muốn đổi từ binding `failed` sang `failed.v2`:

```bash
rabbitmqctl set_policy -p / lab-dlx-006-source \
  '^lab\.dlx\.006\.policy\.q$' \
  '{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed.v2"}' \
  --apply-to queues --priority 5
```

**Phải tạo binding `failed.v2` trước**. Không có binding, dead-lettering at-most-once có thể làm mất message. Policy mới chỉ chi phối **những lần dead-letter sau khi có hiệu lực**, không tự chuyển message từ DLQ cũ sang mới.

Chỉ khi kết thúc lab và được phép bỏ policy lab:

```bash
rabbitmqctl clear_policy -p / lab-dlx-006-source
rabbitmqctl clear_policy -p / lab-dlx-006-ttl
```

Xóa policy **không** đồng nghĩa xóa DLX/queue/binding hay dữ liệu đã chuyển. Nếu còn message chưa xử lý, giữ topology cho đến khi đã đối soát.

## 6. Cấu hình DLX bằng optional arguments của queue

Java Client cho phép chỉ định x-arguments trong `queueDeclare`:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import java.util.Map;

// Cần provisioning DLX, DLQ và binding:
channel.exchangeDeclare(
    "lab.dlx.006.exchange", BuiltinExchangeType.DIRECT, true);
channel.queueDeclare(
    "lab.dlx.006.dead.q", true, false, false, null);
channel.queueBind(
    "lab.dlx.006.dead.q", "lab.dlx.006.exchange", "failed");

// Arguments gắn trên SOURCE, không phải target DLQ:
Map<String, Object> args = Map.of(
    "x-queue-type", "classic",
    "x-dead-letter-exchange", "lab.dlx.006.exchange",
    "x-dead-letter-routing-key", "failed"
);
channel.queueDeclare(
    "lab.dlx.006.arguments.q",
    true, false, false, args);
```

### 6.1 Thiếu explicit dead-letter routing key

Khi chỉ đặt `x-dead-letter-exchange` mà không đặt `x-dead-letter-routing-key`, RabbitMQ sẽ dùng **routing key(s) gốc** khi republish. Với một direct DLX có binding chỉ `failed`, message ban đầu mang key `orders.created` có thể **không tới DLQ**.

Vì vậy cấu hình “chỉ DLX name” có thể đúng cho topic/fanout hoặc topology bind theo key gốc, nhưng **không** phù hợp với lab direct exchange chỉ bind `failed`.

### 6.2 Hardcode có thể gây `406 PRECONDITION_FAILED`

Nếu queue đã được declare với `x-dead-letter-routing-key=failed`, phiên bản ứng dụng sau declare lại cùng queue với `failed.v2`, broker có thể coi arguments **không tương đương** và đóng channel `406`. Không xóa queue đang chứa đơn hàng để sửa. Dùng policy ngay từ đầu nếu cần chuyển DLX động, hoặc lên kế hoạch tạo queue mới/cutover có kiểm soát.

### 6.3 Queue nguồn khác DLQ

```mermaid
flowchart LR
    S[("arguments.q\nx-dead-letter-exchange=lab.dlx.006.exchange")] -->|"dead-letter"| X{"lab.dlx.006.exchange"}
    X -->|"binding failed"| D[("dead.q\nkhông cần x-dead-letter-exchange")]
```

DLQ **không cần x-dead-letter-exchange để nhận** message. Nếu lại cấu hình DLX trên DLQ, hãy kiểm tra vòng lặp, điều kiện dừng và retry budget.

## 7. Precedence, policy priority và operator policy

### 7.1 Client arguments thắng regular policy

Giả sử source queue có:

```java
Map<String,Object> args = Map.of(
    "x-dead-letter-exchange", "lab.dlx.006.exchange.A",
    "x-dead-letter-routing-key", "failed.a"
);
```

và regular policy đặt:

```json
{
  "dead-letter-exchange": "lab.dlx.006.exchange.B",
  "dead-letter-routing-key": "failed.b"
}
```

**DLX A và routing key failed.a có precedence cao hơn B/failed.b** vì chúng đã được hardcode trong client arguments. Đổi regular policy không ghi đè được keys tương ứng.

Nếu chỉ một key bị hardcode (ví dụ exchange A), key khác có thể đến từ policy (ví dụ routing key failed). Kiểm tra **effective configuration theo từng key**, không xem policy name là đủ.

### 7.2 Chỉ một regular policy được chọn

Nếu một policy TTL và một policy DLX cùng match queue nhưng có priority khác, thường chỉ policy có ưu tiên cao nhất được áp cho queue. Để có cả TTL và DLX, gộp definitions trong **một policy** hoặc dùng patterns tách biệt.

`--priority` ở lệnh `set_policy` không liên quan AMQP message priority; nó chỉ giúp RabbitMQ chọn chính sách khi nhiều regular policies cùng match.

### 7.3 Operator policies và numeric guardrails

Operator policy có thể áp giới hạn bảo vệ tài nguyên cho các keys được hỗ trợ (thường là numeric TTL/queue length). Khi một numeric key được giới hạn bởi operator policy, giá trị nhỏ hơn thường có hiệu lực theo quy tắc guardrail. **Không mặc định** mọi key dạng chuỗi, nhất là DLX exchange name, đều có thể bị operator policy override như numeric key. Cần kiểm tra danh sách policy keys được hỗ trợ của RabbitMQ version/queue type.

**Khuyến nghị:** nếu muốn đội vận hành có thể thay DLX, đừng hardcode `x-dead-letter-*` trong ứng dụng.

## 8. Vhost, permissions, routing và những lỗi âm thầm

### 8.1 DLX luôn ở cùng vhost

`dead-letter-exchange` là **tên exchange trong cùng virtual host** với source queue, không phải URL, filesystem path hay tên queue ở vhost khác. Muốn chuyển dữ liệu liên vhost/cluster, cần bridge/relay hoặc federation/shovel được thiết kế riêng.

### 8.2 Permissions khi khai báo nguồn có DLX

RabbitMQ yêu cầu tại thời điểm queue declare (ngoài quyền configure nguồn):

- **read** trên source queue;
- **write** trên dead-letter exchange.

Còn việc tạo exchange/queue/bind target và sử dụng Management API cần quyền tương ứng. Nếu principal không có quyền đúng, không “fix” bằng cách cấp wildcard `.*` trên production cho mọi user.

### 8.3 Thiếu exchange, binding và target

| Hiện tượng | Vì sao xảy ra? | Cách xử lý |
|---|---|---|
| Consumer reject nhưng DLQ luôn rỗng | Source không có DLX, policy không match hoặc x-args bị precedence. | Xem effective source policy/arguments. |
| DLX exchange chưa tồn tại lúc dead-letter | At-most-once dead-lettering có thể làm mất message. | Provisioning DLX trước, kiểm tra vhost/name. |
| DLX có nhưng không có binding khớp | Message unroutable sau dead-letter republish. | Bind DLQ đúng key hoặc chỉnh routing rule. |
| Routing key gốc khác `failed` | Không đặt explicit dead-letter key mà DLX direct bind `failed`. | Set dead-letter-routing-key hoặc bind key gốc. |
| Target queue đầy/reject publish | Dead-letter republish không được target nhận. | Theo dõi DLQ capacity, cân nhắc quorum at-least-once. |
| DLQ consumer xử lý và ACK rồi | DLQ Ready=0 nhưng không phải chưa từng có dead letters. | Đối chiếu consumer logs, metrics, event IDs. |
| Tạo policy nhầm vhost | Queue ở vhost khác không nhận policy. | Kiểm tra `-p`, regex, object names. |
| Source x-arguments thắng policy | Đổi policy không làm đổi DLX. | Dùng queue mới/migration để bỏ hardcode. |
| Permission lỗi | Thiếu configure/read/write hoặc quản trị. | Phân quyền theo least privilege, test declaration. |

### 8.4 Vòng lặp dead-letter

Nếu DLX đưa message quay lại queue đã dead-letter mà không có điều kiện dừng, hệ thống có thể loop. RabbitMQ có cơ chế phát hiện vòng dead-letter và có thể loại message khi **không có rejection trong toàn chu kỳ**; nhưng không nên dựa vào cơ chế này làm retry budget.

**Phân biệt retry** (lỗi tạm thời, có delay/backoff và hạn mức) với **quarantine** (lỗi vĩnh viễn, giữ ở DLQ tới khi xử lý thủ công). Đặc biệt, nếu source quorum queue hỗ trợ native delayed retry trên broker version hiện hành, nên cân nhắc nó thay cho tự xây vòng TTL+DLX phức tạp.

## 9. TTL và DLX: phân biệt hết hạn message với hết hạn queue

### 9.1 Message TTL bằng policy

```bash
rabbitmqctl set_policy -p / lab-dlx-006-ttl \
  '^lab\.dlx\.006\.ttl\.q$' \
  '{"message-ttl":2000,"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues
```

`message-ttl` tính bằng **mili-giây**, là thời gian tối đa message còn nằm trong queue chờ delivery. Trên queue lab có một message đứng đầu, không có consumer, sau hơn khoảng 2 giây nó có thể được dead-letter với `x-death.reason=expired`.

**Không** dựa vào việc dead-letter xảy ra chính xác tại mili-giây thứ 2000; queue quét theo semantics/implementation, Management metrics cập nhật theo chu kỳ.

### 9.2 Message TTL bằng x-argument

```java
Map<String, Object> args = Map.of(
    "x-message-ttl", 2000,
    "x-dead-letter-exchange", "lab.dlx.006.exchange",
    "x-dead-letter-routing-key", "failed"
);
channel.queueDeclare(
    "lab.dlx.006.ttl-argument-example.q",
    true, false, false, args);
```

Đây là **queue minh họa khác**, không phải queue `ttl.q` trong lab chính. Cấu hình hardcoded TTL có hạn chế lifecycle giống DLX arguments; khi cần thay TTL động trên nhiều queues, ưu tiên policy.

### 9.3 Per-message expiration từ publisher

```java
AMQP.BasicProperties p = new AMQP.BasicProperties.Builder()
    .messageId("evt-expire-001")
    .deliveryMode(2)
    .expiration("1500") // chuỗi số mili-giây
    .build();
```

Nếu queue có TTL 2000 ms nhưng message có `expiration="1500"`, RabbitMQ dùng **ngưỡng hiệu lực thấp hơn**. `expiration` là chuỗi số milli giây, **không phải ISO timestamp**.

**Một message publish vào hai queues** có thể hết hạn ở queue A nhưng không ở queue B (vì TTL mỗi queue khác nhau). Dead-letter ở A không tự làm bản ở B biến mất.

### 9.4 `expires`/`x-expires` là TTL của queue, không phải message

```bash
# Ví dụ trên một QUEUE TẠM lab riêng; KHÔNG dùng làm retry delay:
rabbitmqctl set_policy -p / lab-dlx-006-unused-lease \
  '^lab\.dlx\.006\.temporary\.q$' \
  '{"expires":60000}' --apply-to queues
```

Khi một queue không được sử dụng trong thời gian `expires` và bị xóa, các message còn trong queue **không tự được dead-letter**. Không nên nhầm với `message-ttl`: message TTL là một trong các trigger dead-letter, queue TTL **không**.

### 9.5 TTL retroactive và message đứng sau head

Khi áp TTL mới cho queue đã chứa messages, có message đã vượt TTL; broker đánh dấu expired theo semantics của queue type và loại/dead-letter khi các điều kiện quét phù hợp. Đặc biệt với per-message TTL, message hết hạn nằm sau một message chưa hết hạn có thể **chưa được dọn tức thì**, dù không được giao cho consumer khi đã quá hạn.

Trong RabbitMQ 4.3+, quorum queues có cơ chế expiration theo mức priority; classic priority queues có những đặc tính dọn expired messages khác. Đừng dùng số Ready chụp ở một thời điểm để kết luận TTL policy chưa hoạt động.

## 10. Metadata của dead-letter: `x-death`, lý do và lịch sử

RabbitMQ bổ sung thông tin về lần dead-letter trong message. Với AMQP 0-9-1, header `x-death` chứa mảng các entries; các entries nén theo cặp **(queue, reason)** để tránh history phình không giới hạn. Phần tử mới/được cập nhật gần nhất thường đứng đầu.

Ví dụ rút gọn khi consumer reject message `evt-bad-001` từ source `lab.dlx.006.policy.q`:

```text
messageId: evt-bad-001
headers:
  x-first-death-queue: lab.dlx.006.policy.q
  x-first-death-reason: rejected
  x-first-death-exchange: ""
  x-last-death-queue: lab.dlx.006.policy.q
  x-last-death-reason: rejected
  x-last-death-exchange: ""
  x-death:
    - queue: lab.dlx.006.policy.q
      reason: rejected
      count: 1
      exchange: ""
      routing-keys: [lab.dlx.006.policy.q]
```

Đây là **dạng giải thích** từ một message publish qua default exchange, không phải JSON API payload chính xác của RabbitMQ Java Client. Trong Java, `getProps().getHeaders().get("x-death")` trả về AMQP table/list objects; có thể in `toString()` để quan sát hoặc parse theo library/version.

### 10.1 Những trường thường cần đọc

| Trường | Ý nghĩa |
|---|---|
| `queue` trong `x-death` | Source queue thực hiện dead-letter. |
| `reason` | `rejected`, `expired`, `maxlen`, `delivery_limit`. |
| `count` | Số lần dead-letter với cặp queue + reason được nén. |
| `exchange` | Exchange của lần publish trước dead-letter theo entry. |
| `routing-keys` | Routing keys trước dead-letter theo entry. |
| `original-expiration` (nếu có) | TTL property gốc của message trước lần dead-letter tương ứng. |
| `x-first-death-*` | Thông tin lần chết đầu tiên; không sửa trong các lần sau. |
| `x-last-death-*` | Thông tin lần chết gần nhất theo metadata hỗ trợ. |

**Lưu ý:** broker có thể loại bỏ AMQP property `expiration` khi dead-letter để tránh message tiếp tục hết hạn tức thì ở tất cả target queues. Vì vậy khi thấy expiration không còn trên bản tại DLQ, hãy đối chiếu `x-death.original-expiration` và policy TTL ở source.

### 10.2 Những điều không thể kết luận chỉ từ `x-death`

- Không xem `x-death.count` là số lần consumer đã thử xử lý trong mọi tình huống. Requeue ngay qua `basicNack(...,true)` không nhất thiết tạo một x-death entry.
- Không dùng `x-death` làm business ID. Publisher retry có thể tạo **hai message độc lập** cùng event ID với histories khác nhau.
- Không lấy một `x-death.reason` của nguồn A rồi cho rằng mọi queue có cùng nguyên nhân.
- Không xem headers đã có x-death là bằng chứng message đã được người vận hành chấp nhận replay.
- Khi redrive, giữ `eventId` và xác minh ý nghĩa event, phiên bản schema và số lần thử của **ứng dụng** để tránh duplicate effects/hot loop.

### 10.3 Vì sao cần lưu body và error context riêng?

RabbitMQ DLX cho biết **cách message rời source queue**, nhưng không tự lưu Java stack trace, DB exception, bản schema validation, request ID từ downstream hoặc quyết định của operator. Consumer nên ghi **sanitized error metadata** bằng tracing/logs hoặc một cấu trúc nghiệp vụ phù hợp, tránh đưa PII/secrets vào DLQ dài hạn.

Ví dụ một consumer reject do JSON schema sai, `reason=rejected` không nói chính xác field nào thiếu; phải có application log/structured error liên kết `eventId`, không dựa riêng vào header.

## 11. Độ tin cậy của dead-lettering và quorum queues

### 11.1 DLX mặc định không có transaction nguyên tử giữa hai queues

Theo tài liệu RabbitMQ, dead-lettering thường republish **không dùng publisher confirms nội bộ**; nguồn có thể loại message trước khi target queue chứng minh đã nhận. Nếu DLX exchange không tồn tại, target queue thiếu binding, quorum target mất majority, hoặc target queue đầy và reject, message có thể mất trong quá trình chuyển.

Vì vậy:

- DLX **không bảo đảm end-to-end exactly-once**.
- Durable source queue + persistent message **không đủ** để cam kết DLQ đã nhận message.
- Tên exchange chính xác và binding đầy đủ là **điều kiện cần** chứ không thay thế quan sát/trách nhiệm chuyển tiếp.
- Publisher confirm ACK ở lần publish ban đầu **không phải** confirm của dead-letter transfer sau này.

### 11.2 Quorum source có `at-least-once` dead-lettering khi cấu hình phù hợp

Quorum queues hỗ trợ chiến lược dead-letter an toàn hơn, trong đó một internal dead-letter worker giữ message ở source cho đến khi các target queues xác nhận nhận được (publisher confirms nội bộ).

Policy minh họa trên một **quorum source queue khác**:

```bash
rabbitmqctl set_policy -p / lab-dlx-006-quorum \
  '^lab\.dlx\.006\.quorum\.q$' \
  '{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed","dead-letter-strategy":"at-least-once","overflow":"reject-publish","max-length":10000}' \
  --apply-to quorum_queues
```

Điều kiện theo tài liệu RabbitMQ:

1. **Source là quorum queue** (không phải classic).
2. `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish`; **`drop-head` không phù hợp**, có thể khiến fallback về at-most-once.
4. Có `dead-letter-exchange`, routing/binding hợp lệ và target queue có thể xác nhận.
5. Feature flag `stream_queue` phải được enable trên phiên bản yêu cầu nếu chưa bật; xác minh RabbitMQ version/feature flags trước.
6. Khuyến nghị `max-length` hoặc `max-length-bytes` để giới hạn retained dead letters khi target không sẵn sàng.

**Lưu ý:** CLI `--apply-to quorum_queues` phải được broker version hỗ trợ; nếu không, tham khảo tài liệu/policy CLI version đó trước khi áp.

### 11.3 Tại sao at-least-once vẫn không có nghĩa exactly-once?

Internal worker của source quorum queue giữ message cho đến khi target confirms. Nếu transfer đã tới một target nhưng confirm bị thất lạc, worker có thể **republish lại**, sinh duplicate ở DLQ. Consumer DLQ cần **idempotency** và sự kiện có `eventId` ổn định.

Nếu source DLX route đến **nhiều target queues**, một target mất quorum hoặc reject sẽ giữ message pending lâu hơn; RabbitMQ có thể thử lại và target khác đã nhận trước đó có thể thấy duplicate.

### 11.4 Rủi ro khi đổi strategy hoặc overflow lúc đang pending

Nếu chuyển `dead-letter-strategy` từ `at-least-once` sang `at-most-once`, hoặc gián tiếp đổi `overflow` từ `reject-publish` sang `drop-head` khi còn dead-letter messages chưa được target confirm, các retained messages **có thể bị xóa**. Đây là thay đổi **ảnh hưởng tính toàn vẹn dữ liệu**, phải có change plan/rollback và kiểm tra backlog trước.

### 11.5 DLQ vẫn cần capacity và retention

At-least-once transfer giữ retained messages trong source, tính vào resource limits của quorum queue và tốn CPU/RAM/disk; nếu target không có chỗ, source có thể bị chặn bởi backlog dead letters. Không đặt DLQ cùng length limit `reject-publish` quá thấp mà không có alert và capacity plan.

**Quorum queue cũng không hỗ trợ `reject-publish-dlx` overflow**, đừng nhầm nó với `dead-letter-strategy=at-least-once`. Hai thuộc tính phục vụ mục đích khác nhau.

### 11.6 Dead-letter cycle và native delayed retry

Một mẫu classic quen thuộc:

```mermaid
flowchart LR
    S[("source work queue")] -->|"reject requeue=false"| X{"retry DLX"}
    X --> R[("retry delay queue\nmessage-ttl=5000")]
    R -->|"expired"| RX{"return DLX"}
    RX --> S
```

Mẫu này có ích để minh họa, nhưng cần **retry budget, idempotency, DLQ cuối cùng** và tránh cycle vô hạn. Trên các phiên bản quorum hỗ trợ **native delayed retry**, đây thường là lựa chọn đơn giản/tin cậy hơn vòng dead-letter TTL khi áp dụng đúng use case. Không xây retry loop ngay trong lab DLX cơ bản — lab ở đây tập trung vào cấu hình policy/x-arguments và quan sát nguyên nhân chết.

## 12. Kiến trúc lab: ba source queues, một DLQ

Chương trình Java ở phần sau tạo:

```mermaid
flowchart TB
    P["Java publisher\npublisher confirms"] --> A[("lab.dlx.006.policy.q\nDLX do regular policy")]
    P --> B[("lab.dlx.006.arguments.q\nDLX do x-arguments")]
    P --> T[("lab.dlx.006.ttl.q\nmessage-ttl + DLX do policy")]
    A -->|"reject=false"| X{"lab.dlx.006.exchange\ndirect"}
    B -->|"reject=false"| X
    T -->|"expired"| X
    X -->|"key=failed"| D[("lab.dlx.006.dead.q\nDLQ")]
    D --> O["Read-and-ACK lab\nx-death inspection"]
```

| Queue | DLX configuration | Trigger lab | Kết quả |
|---|---|---|---|
| `policy.q` | Policy `lab-dlx-006-source` | `basicReject(tag,false)` | Bản vào DLQ, `reason=rejected`. |
| `arguments.q` | Queue arguments `x-dead-letter-*` | `basicReject(tag,false)` | Bản vào DLQ, `reason=rejected`. |
| `ttl.q` | Policy `lab-dlx-006-ttl` gồm TTL 2000 ms + DLX | Không có consumer, đợi TTL | Bản vào DLQ, `reason=expired`. |
| `dead.q` | Queue thường được bind vào DLX | Nhận dead letters | Có thể có nhiều bản từ ba source queues. |

**Quy tắc an toàn lab:** không dùng queue production, không purge/delete tài nguyên chung. Nếu chạy lại khi source hoặc DLQ còn message từ vòng trước, số liệu tuyệt đối có thể khác; ghi nhận **message ID và mức tăng** thay vì đoán DLQ phải đúng 1.

## 13. Lab Java 17/Maven: topology và publisher

### 13.1 Điều kiện

- RabbitMQ AMQP listener hoạt động trên `127.0.0.1:5672` hoặc một broker test do bạn sở hữu.
- Java 17+, Maven 3.9+; RabbitMQ user có configure/read/write trên vhost test.
- Quản trị viên có quyền `set_policy` trong vhost lab.
- Không có consumer khác tiêu thụ các queue `lab.dlx.006.*` trong lúc kiểm thử.
- Management Plugin (thường cổng `15672`) nếu muốn kiểm tra UI/HTTP API.
- Chỉ dùng event ID giả lập, không chứa PII/credential/payment thật.

Nếu test ở broker quản lý tập trung, hãy sử dụng **vhost test riêng** và tránh thay policies của queue đồng nghiệp. Các nguồn lab là **classic durable queues** để dễ tái hiện; không dùng lab này để giả lập at-least-once quorum mặc định.

### 13.2 Cấu trúc project

```text
rabbitmq-dlx-config-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── DlxPolicyLab.java
```

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-dlx-config-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Phiên bản dependency mang tính minh họa cho cú pháp API. Dự án thực dùng dependency management/BOM và kiểm tra tương thích bảo mật với broker đang triển khai. Lab này không tự chạy build trên module đang được biên soạn.

### 13.3 Bộ lệnh chương trình

| Mode | Hành động |
|---|---|
| `setup` | Declare DLX, DLQ, binding, ba source queues; không tự set policy vì policy là trách nhiệm quản trị riêng. |
| `send <alias> <eventId>` | Publish message JSON giả lập tới source queue, chờ publisher confirm. |
| `send-expire policy <eventId>` | Gửi vào policy queue kèm `expiration="1500"`; minh họa per-message TTL. |
| `reject <policy\|arguments>` | Lấy một delivery manual và `basicReject(tag,false)`. |
| `requeue <policy\|arguments>` | Lấy một delivery rồi `basicNack(tag,false,true)`; **không** tạo dead letter ngay. |
| `inspect` | Passive declare source/DLQ, in Ready và consumer subscription count. |
| `read-dlq` | Lấy **một** message DLQ, in body/`x-death` và ACK; **có tác dụng xóa delivery**. |

**Thứ tự setup bắt buộc:** chạy Java `setup` trước; chạy CLI policy `lab-dlx-006-source` và `lab-dlx-006-ttl` sau đó; **kiểm tra policies đã hiệu lực**; cuối cùng mới publish/reject/TTL. Không dùng `send` để “test” khi chưa có binding hoặc policy.

### 13.4 Mã Java phần 1 — khai báo class và topology

Lưu ba code blocks Java tại mục 13.4–13.6 **liên tiếp vào một file** `src/main/java/demo/DlxPolicyLab.java`. Block đầu mở class; block cuối đóng class.

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DlxPolicyLab {

    private static final String PREFIX = "lab.dlx.006.";
    private static final String DLX = PREFIX + "exchange";
    private static final String DLQ = PREFIX + "dead.q";
    private static final String DEAD_KEY = "failed";

    private static final String POLICY = PREFIX + "policy.q";
    private static final String ARGUMENTS = PREFIX + "arguments.q";
    private static final String TTL = PREFIX + "ttl.q";

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        cf.setRequestedHeartbeat(30);

        // Lab: tự tạo connection mới cho mỗi lần chạy.
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static String sourceName(String alias) {
        return switch (alias) {
            case "policy" -> POLICY;
            case "arguments" -> ARGUMENTS;
            case "ttl" -> TTL;
            default -> throw new IllegalArgumentException(
                    "Unknown source alias: " + alias);
        };
    }

    private static void setup(Channel channel)
            throws Exception {

        // Tạo target exchange và target queue trước.
        channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(
                DLQ, true, false, false, null);
        channel.queueBind(DLQ, DLX, DEAD_KEY);

        // Source 1: KHÔNG có x-dead-letter-*
        // để regular policy có thể cấp DLX.
        channel.queueDeclare(
                POLICY, true, false, false,
                Map.of("x-queue-type", "classic"));

        // Source 2: DLX HARD-CODED vào queue arguments.
        channel.queueDeclare(
                ARGUMENTS, true, false, false,
                Map.of(
                        "x-queue-type", "classic",
                        "x-dead-letter-exchange", DLX,
                        "x-dead-letter-routing-key", DEAD_KEY
                ));

        // Source 3: KHÔNG hardcode DLX hoặc TTL;
        // policy lab-dlx-006-ttl cung cấp cả hai.
        channel.queueDeclare(
                TTL, true, false, false,
                Map.of("x-queue-type", "classic"));

        System.out.println(
                "Declared DLX, DLQ, binding and source queues.");
        System.out.println(
                "NEXT: set source/TTL policies via rabbitmqctl.");
    }

    private static void validateEventId(String eventId) {
        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException(
                    "Event ID must be 1..100 safe chars");
        }
    }

    private static AMQP.BasicProperties properties(
            String eventId, String expiration) {

        AMQP.BasicProperties.Builder builder =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .deliveryMode(2)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .type("lab.dead-letter-test");

        if (expiration != null) {
            builder.expiration(expiration);
        }
        return builder.build();
    }

    private static String body(
            String alias, String eventId) {

        // Both alias and event ID are controlled and validated.
        return """
                {"eventId":"%s","kind":"dead-letter-test",
                 "sourceAlias":"%s"}
                """.formatted(eventId, alias).trim();
    }
```

**Vì sao `policy.q` và `ttl.q` không có `x-dead-letter-*`?** Nếu bạn hardcode chúng ở lúc declare, các policy sau có thể không override. Bài này cần phân biệt rõ tác dụng của **policy** và **arguments**.

### 13.5 Mã Java phần 2 — publisher confirms và consumer reject

```java
    private static void publishOne(
            Connection connection,
            String alias,
            String eventId,
            boolean expirePerMessage)
            throws Exception {

        validateEventId(eventId);

        String queue = sourceName(alias);
        String expiration = expirePerMessage ? "1500" : null;

        try (Channel channel = connection.createChannel()) {
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);

            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println(
                        "BASIC.RETURN messageId="
                        + message.getProperties().getMessageId()
                        + " reason=" + message.getReplyText());
            });

            channel.basicPublish(
                    "", // default exchange
                    queue,
                    true, // mandatory
                    properties(eventId, expiration),
                    body(alias, eventId)
                            .getBytes(StandardCharsets.UTF_8));

            try {
                boolean ack = channel.waitForConfirms(5_000);

                if (!ack) {
                    System.out.println(
                            "PUBLISHER NACK; do not mark success.");
                } else if (returned.get()) {
                    System.out.println(
                            "UNROUTABLE; check queue name/vhost.");
                } else {
                    System.out.println(
                            "PUBLISH CONFIRMED eventId="
                            + eventId
                            + ", source=" + queue
                            + ", expiration=" + expiration);
                }

            } catch (TimeoutException unknown) {
                System.out.println(
                        "PUBLISH UNKNOWN (confirm timeout) "
                        + eventId
                        + "; do not assume broker lost it.");
            }
        }
    }

    private static void takeOne(
            Channel channel, String alias, boolean requeue)
            throws Exception {

        if (alias.equals("ttl")) {
            throw new IllegalArgumentException(
                    "Use policy or arguments alias "
                    + "for reject/requeue demo");
        }

        String queue = sourceName(alias);
        GetResponse delivery = channel.basicGet(queue, false);

        if (delivery == null) {
            System.out.println(
                    queue + ": no Ready message");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        String eventId = delivery.getProps().getMessageId();

        System.out.println(
                "Delivery eventId=" + eventId
                + ", tag=" + tag
                + ", redelivered="
                + delivery.getEnvelope().isRedeliver());

        if (requeue) {
            // Không tạo DLX ngay: đưa lại vào source queue.
            channel.basicNack(tag, false, true);
            System.out.println(
                    "NACK requeue=true (no DLX now).");
        } else {
            // Source có DLX hợp lệ thì broker republish tới DLX.
            channel.basicReject(tag, false);
            System.out.println(
                    "REJECT requeue=false (expect DLQ).");
        }
    }

    private static void inspect(Channel channel)
            throws Exception {

        String[] names = {
                POLICY, ARGUMENTS, TTL, DLQ
        };

        for (String name : names) {
            AMQP.Queue.DeclareOk q =
                    channel.queueDeclarePassive(name);

            System.out.printf(
                    "%s Ready=%d Consumers=%d%n",
                    name,
                    q.getMessageCount(),
                    q.getConsumerCount());
        }

        System.out.println(
                "Ready is not Total. Check Management UI/CLI "
                + "for Unacked, policies, arguments and DLX.");
    }
```

**Ý nghĩa các tín hiệu:**

- `confirm ACK` là xác nhận lần publish vào source; **không** chứng minh message sau đó đã dead-letter hay DLQ có message.
- `basic.return` chỉ phản ánh unroutable ở lần publish ban đầu khi `mandatory=true`, **không** phải confirm bảo đảm về lần republish DLX nội bộ.
- `basicReject(tag,false)` yêu cầu broker **không requeue**. Source queue tự dùng DLX/route dựa trên policy/arguments.
- `basicNack(tag,false,true)` chỉ requeue; nếu gọi liên tục có thể tạo redelivery hot loop, không phải retry có backoff.
- `timeout` chờ publisher confirm cho kết quả **UNKNOWN**; lab chỉ in log. Production phải giữ event ID/payload trong publisher outbox và retry an toàn.

### 13.6 Mã Java phần 3 — đọc DLQ và command-line

```java
    private static void readOneDlq(Channel channel)
            throws Exception {

        // Có tác dụng phụ: ACK và loại 1 message khỏi DLQ.
        GetResponse delivery = channel.basicGet(DLQ, false);

        if (delivery == null) {
            System.out.println("DLQ has no Ready message");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        AMQP.BasicProperties props = delivery.getProps();

        String body = new String(
                delivery.getBody(), StandardCharsets.UTF_8);

        System.out.println("DLQ messageId=" + props.getMessageId());
        System.out.println("DLQ body=" + body);

        Map<String, Object> headers = props.getHeaders();
        if (headers != null) {
            System.out.println(
                    "x-death=" + headers.get("x-death"));
            System.out.println(
                    "x-first-death-queue="
                    + headers.get("x-first-death-queue"));
            System.out.println(
                    "x-first-death-reason="
                    + headers.get("x-first-death-reason"));
            System.out.println(
                    "x-last-death-reason="
                    + headers.get("x-last-death-reason"));
        }

        // ACK sau khi đã in thông tin và kiểm tra thủ công.
        channel.basicAck(tag, false);
        System.out.println(
                "ACKed one LAB DLQ delivery (destructive).");
    }

    private static void usage() {
        System.out.println("""
                Usage:
                  DlxPolicyLab setup
                  DlxPolicyLab send policy|arguments|ttl <eventId>
                  DlxPolicyLab send-expire policy <eventId>
                  DlxPolicyLab reject policy|arguments
                  DlxPolicyLab requeue policy|arguments
                  DlxPolicyLab inspect
                  DlxPolicyLab read-dlq
                """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length < 1 || args.length > 3) {
            usage();
            return;
        }

        String mode = args[0];

        boolean isPublish =
                mode.equals("send")
                || mode.equals("send-expire");
        boolean isTake =
                mode.equals("reject")
                || mode.equals("requeue");

        if ((isPublish && args.length != 3)
                || (isTake && args.length != 2)
                || (!isPublish && !isTake && args.length != 1)) {
            usage();
            return;
        }

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            switch (mode) {
                case "setup" -> setup(channel);

                case "send" ->
                        publishOne(
                                connection, args[1], args[2], false);

                case "send-expire" -> {
                    if (!args[1].equals("policy")) {
                        throw new IllegalArgumentException(
                                "send-expire: policy only");
                    }
                    publishOne(
                            connection, args[1], args[2], true);
                }

                case "reject" ->
                        takeOne(channel, args[1], false);

                case "requeue" ->
                        takeOne(channel, args[1], true);

                case "inspect" -> inspect(channel);
                case "read-dlq" -> readOneDlq(channel);

                default -> usage();
            }
        }
    }
}
```

**Giới hạn:** chương trình không tạo/admin policy qua Java; vì vậy mode `setup` phải được theo sau bằng **lệnh `set_policy`**. Chương trình cũng không có business database, outbox/inbox, retry budget hay DLQ worker production. Mục tiêu chỉ là xác minh topology, policy so với queue arguments và headers dead-letter.

## 14. Các bước chạy lab và kết quả mong đợi

### 14.1 Cấu hình kết nối

Mặc định chương trình kết nối `127.0.0.1:5672`, vhost `/`, user `guest`. RabbitMQ user `guest` thông thường chỉ được kết nối từ loopback. Với môi trường test:

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Trên hệ thống thật cần secret manager, TLS và quyền tối thiểu. Không commit mật khẩu vào code hoặc ghi raw message chứa dữ liệu khách hàng vào logs.

### 14.2 Setup topology trước khi apply policies

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=setup
```

Dự kiến:

```text
Declared DLX, DLQ, binding and source queues.
NEXT: set source/TTL policies via rabbitmqctl.
```

Kiểm tra Management UI: các queues `policy.q`, `arguments.q`, `ttl.q`, `dead.q` tồn tại và exchange `lab.dlx.006.exchange` có binding key `failed` tới DLQ.

### 14.3 Apply đúng hai policies

Chạy trên broker node trong **đúng vhost test**:

```bash
rabbitmqctl set_policy -p / lab-dlx-006-source \
  '^lab\.dlx\.006\.policy\.q$' \
  '{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 5

rabbitmqctl set_policy -p / lab-dlx-006-ttl \
  '^lab\.dlx\.006\.ttl\.q$' \
  '{"message-ttl":2000,"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 5
```

**Không apply** chính sách trên `arguments.q`; queue đó đã dùng client x-arguments và nhằm chứng minh cấu hình ở cấp declare. Không dùng pattern `.*` để tiện tay áp DLX vào mọi queue.

### 14.4 Test A — source DLX qua policy

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="send policy evt-policy-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="reject policy"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=inspect
```

Dự kiến (khi source lab ban đầu trống, không có consumer cạnh tranh, policy/binding đúng):

```text
PUBLISH CONFIRMED eventId=evt-policy-001
REJECT requeue=false (expect DLQ)
lab.dlx.006.policy.q Ready=0
lab.dlx.006.dead.q Ready tăng 1
```

Mở DLQ, kiểm tra `x-death.reason=rejected` và `x-first-death-queue=lab.dlx.006.policy.q`.

### 14.5 Test B — source DLX qua x-arguments

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="send arguments evt-args-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="reject arguments"
```

`arguments.q` có `x-dead-letter-exchange` và `x-dead-letter-routing-key` ở queue arguments, **không cần regular DLX policy**. Khi reject, DLQ tăng thêm một message có reason `rejected`. Điều này chứng minh hai cách cấu hình đều có thể đưa message vào DLQ khi topology hợp lệ.

### 14.6 Test C — message TTL qua policy

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="send ttl evt-ttl-001"

# Sau khi gửi, đợi hơn TTL=2000ms trước khi inspect:
sleep 3

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=inspect
```

Trên Windows PowerShell thay `sleep 3` bằng `Start-Sleep -Seconds 3`.

Nếu không có consumer khác và message nằm ở head, source `ttl.q` sẽ không giữ message hết hạn; DLQ có thể tăng thêm một message có `x-death.reason=expired`. Để chứng minh origin, đọc header `x-first-death-queue=lab.dlx.006.ttl.q`.

### 14.7 Test D — per-message expiration

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="send-expire policy evt-per-message-001"

sleep 3

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=inspect
```

Message mang property `expiration="1500"` và source `policy.q` có DLX theo policy. Sau expiry, DLQ tăng; ở `x-death` có thể thấy `original-expiration`, còn property `expiration` gốc có thể đã bị broker loại khi dead-letter.

### 14.8 Test E — requeue không tự dead-letter

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="send policy evt-requeue-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="requeue policy"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=inspect
```

Source queue có thể vẫn còn Ready=1 sau requeue; DLQ **không tăng chỉ vì basicNack(...,true)**. Sau đó, nếu muốn kết thúc kịch bản bằng DLX:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="reject policy"
```

Message sẽ được dead-letter khi reject không requeue. **Không** tạo vòng requeue vô hạn trên queue production.

### 14.9 Đọc DLQ: có tác dụng phụ

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=read-dlq
```

Mỗi lần chạy chỉ **đọc và ACK một message** từ DLQ. Nếu trước đó test A/B/C/D, DLQ có thể chứa nhiều message; đọc lặp khi cần nhưng **chỉ trên queue lab**. Trước khi dùng `read-dlq` hãy ghi nhận số liệu/UI screenshot nếu cần, vì ACK làm message rời queue.

Output minh họa:

```text
DLQ messageId=evt-policy-001
DLQ body={"eventId":"evt-policy-001", ...}
x-death=[{queue=lab.dlx.006.policy.q, reason=rejected, count=1, ...}]
x-first-death-queue=lab.dlx.006.policy.q
x-first-death-reason=rejected
ACKed one LAB DLQ delivery (destructive).
```

Output thực tế của AMQP table objects có thể khác định dạng minh họa; đừng so sánh toàn bộ `toString()` một cách máy móc. Kiểm tra đúng `messageId`, source queue và `reason`.

### 14.10 PowerShell chạy lab

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=send policy evt-policy-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=reject policy"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=send arguments evt-args-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=reject arguments"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=send ttl evt-ttl-001"

Start-Sleep -Seconds 3

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=inspect"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=read-dlq"
```

### 14.11 Bảng nghiệm thu

| Scenario | Source DLX từ đâu? | Hành động | Source sau điều kiện | DLQ mong đợi |
|---|---|---|---|---|
| A: policy | Policy `dead-letter-*` | `basicReject(false)` | Message bị loại | Có message reason `rejected`. |
| B: arguments | `x-dead-letter-*` | `basicReject(false)` | Message bị loại | Có message reason `rejected`. |
| C: queue TTL | Policy TTL + DLX | Chờ TTL 2 s không có consumer | Message hết hạn | Có message reason `expired`. |
| D: per-message TTL | Policy DLX, message `expiration="1500"` | Chờ TTL 1.5 s | Message hết hạn | Có message reason `expired`. |
| E: requeue | Policy DLX | `basicNack(...,true)` | Quay lại Ready (khi không bị nhận tiếp) | Không tăng ngay. |

Tất cả kết quả trên giả định policies đã được áp đúng, không có consumer cạnh tranh, không có policy/operator khác xung đột và DLX/DLQ/binding hoạt động. **Không kỳ vọng DLQ Ready bằng đúng một số tuyệt đối** nếu đã chạy nhiều kịch bản. Đối chiếu `messageId` và mức tăng theo từng test.

## 15. Spring AMQP: hai cách khai báo và manual acknowledgement

Spring AMQP có thể khai báo exchange, binding và queues qua `RabbitAdmin` / Spring Boot auto-declaration. **Policy vẫn nên được quản trị bên ngoài ứng dụng** nếu muốn thay DLX động; Spring không tự tạo một policy RabbitMQ chỉ bằng một `Queue` Bean không có DLX arguments.

### 15.1 Tạo DLX, DLQ và hai source queues bằng Spring

Ví dụ một cấu hình **riêng** để tránh trùng resources với Java lab:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SpringDlxTopology {

    static final String DLX = "lab.dlx.006.spring.exchange";
    static final String DLQ = "lab.dlx.006.spring.dead.q";
    static final String POLICY_SOURCE =
            "lab.dlx.006.spring.policy.q";
    static final String ARG_SOURCE =
            "lab.dlx.006.spring.arguments.q";

    @Bean
    DirectExchange springDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue springDlq() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding springDlqBinding(
            Queue springDlq,
            DirectExchange springDlx) {
        return BindingBuilder
                .bind(springDlq)
                .to(springDlx)
                .with("failed");
    }

    @Bean
    Queue springPolicySource() {
        // Không có x-dead-letter-*.
        // DLX được cấp qua RabbitMQ policy phía server.
        return QueueBuilder.durable(POLICY_SOURCE).build();
    }

    @Bean
    Queue springArgumentsSource() {
        // Chỉ dùng khi muốn cố định DLX từ lúc khai báo.
        return QueueBuilder.durable(ARG_SOURCE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("failed")
                .build();
    }
}
```

**Chú ý cấu hình Spring:** nếu môi trường ứng dụng đã có beans `Queue` cùng tên nhưng khác arguments hoặc queue type, tự động redeclare có thể làm broker đóng channel `406 PRECONDITION_FAILED`. Hãy để infrastructure provisioning quản lý tên/arguments và kiểm soát thời điểm khởi động ứng dụng.

### 15.2 Cấp policy cho Spring source không có DLX arguments

Trên vhost lab:

```bash
rabbitmqctl set_policy -p / lab-dlx-006-spring \
  '^lab\.dlx\.006\.spring\.policy\.q$' \
  '{"dead-letter-exchange":"lab.dlx.006.spring.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 5
```

Spring `springPolicySource()` chưa có hardcoded DLX nên policy có thể quyết định DLX. Spring `springArgumentsSource()` đã có `x-dead-letter-*`, vì thế cùng một regular policy mới không ghi đè các giá trị đó.

### 15.3 Listener MANUAL: ACK thành công, reject lỗi dữ liệu

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
class DlxListenerConfig {

    @Bean("manualDlxFactory")
    SimpleRabbitListenerContainerFactory manualDlxFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();
        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        f.setPrefetchCount(5);
        return f;
    }
}

@Component
class DlxConsumer {

    private final TransactionalEventService service;

    DlxConsumer(TransactionalEventService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.dlx.006.spring.policy.q",
            containerFactory = "manualDlxFactory")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // Service riêng, transaction/inbox phải COMMIT
            // trước khi return thành công.
            service.processOnce(message.getBody());
            channel.basicAck(tag, false);

        } catch (IllegalArgumentException invalidPayload) {
            // Lỗi hợp đồng vĩnh viễn -> source DLX.
            channel.basicReject(tag, false);
        }
    }
}
```

`TransactionalEventService` là service của ứng dụng, **chưa có implementation trong ví dụ**. Trong production cần xử lý riêng các lỗi DB transient, timeout và tác dụng phụ HTTP, có transaction inbox/idempotency. Ví dụ không chủ động NACK requeue khi lỗi DB vì muốn nhấn mạnh rằng retry cần backoff/chính sách; Spring container error handler có thể có behavior khác tùy cấu hình, nên phải kiểm thử.

**Đừng nhầm:** Spring `AcknowledgeMode.AUTO` thường cho container ACK **sau khi listener thành công** theo cấu hình; Java Client `autoAck=true` là no-ack tại broker. Cả hai không thay thế việc commit nghiệp vụ bền vững và consumer idempotency.

### 15.4 Spring publisher và confirms

`RabbitTemplate.send(...)` chỉ gửi message, không tự chứng minh broker đã confirm, DLX sẽ được áp dụng, hay DLQ đã nhận message. Với tác vụ quan trọng, bật correlated publisher confirms, returns, event ID ổn định và transactional outbox.

Ví dụ Spring Boot YAML:

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    virtual-host: /
    username: lab-admin
    password: SECRET_ENV_PLACEHOLDER
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`SECRET_ENV_PLACEHOLDER` là chuỗi minh họa; ứng dụng thực lấy password từ environment/secret manager (ví dụ biến `RABBITMQ_PASS`). Không commit credentials vào source code. Publisher confirm ACK của message vào **source** không phải chứng cứ rằng message khi chết đã được chuyển qua **DLX**; hai giai đoạn khác nhau.

## 16. Kiểm tra qua Management UI, CLI và HTTP API

### 16.1 Management UI

Vào **Queues and Streams** trong RabbitMQ Management UI, chọn đúng vhost, lần lượt kiểm tra source queues và DLQ:

| Cần quan sát | Ý nghĩa |
|---|---|
| Source queue arguments | Queue `arguments.q` có `x-dead-letter-exchange`/`x-dead-letter-routing-key`; `policy.q` không có. |
| Policy / operator policy | `policy.q`/`ttl.q` đã nhận regular policy tương ứng hay chưa? |
| Exchange bindings | DLX direct `lab.dlx.006.exchange` có binding `failed` tới DLQ không? |
| Source Ready / Unacked | Message chờ hoặc đã được consumer nhận nhưng chưa ACK. |
| DLQ Ready / Unacked | Message đã được route đến DLQ hoặc có DLQ consumer đang xử lý. |
| Publish/Deliver/Ack/Dead-letter rates | Liên hệ nguồn phát, xử lý, dead-letter, redrive. |
| Quorum source leader/replicas | Khi test quorum at-least-once, kiểm tra target confirmations/retry và resource limits. |
| Queue TTL | `ttl.q` có `message-ttl=2000` hiệu lực không? |
| Message detail / headers | `x-death` và `x-first-death-*`; xem bằng tool/consumer phù hợp. |

**Đừng dùng `Consumers=0` để chứng minh không ai vừa xử lý.** Java lab dùng `basic.get` không tạo subscription lâu dài; DLQ có thể đã được read/ACK mà consumer count vẫn 0.

### 16.2 RabbitMQ CLI

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_operator_policies -p /

rabbitmqctl list_queues -p / \
  name type arguments policy operator_policy \
  messages_ready messages_unacknowledged messages consumers

rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key
```

Tên một số field CLI có thể phụ thuộc broker version. Dùng `rabbitmqctl help list_queues` và Management UI nếu version không hỗ trợ field đã liệt kê.

### 16.3 Management HTTP API: đọc queue/policy

Vhost `/` cần encode thành `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.dlx.006.policy.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.dlx.006.arguments.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.dlx.006.dead.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/policies/%2F"
```

Một response rút gọn minh họa cho source via arguments:

```json
{
  "name": "lab.dlx.006.arguments.q",
  "vhost": "/",
  "type": "classic",
  "messages_ready": 0,
  "messages_unacknowledged": 0,
  "arguments": {
    "x-queue-type": "classic",
    "x-dead-letter-exchange": "lab.dlx.006.exchange",
    "x-dead-letter-routing-key": "failed"
  }
}
```

Response thực tế có nhiều field khác; các giá trị trên chỉ minh họa khi queue đã xử lý message và không còn backlog.

### 16.4 HTTP API: tạo/cập nhật policy có kiểm soát

Trên một môi trường test có user được cấp quyền quản trị, RabbitMQ HTTP API cho phép `PUT` policy:

```bash
curl --user lab-admin \
  -X PUT \
  -H "content-type: application/json" \
  --data '{"pattern":"^lab\\.dlx\\.006\\.policy\\.q$","definition":{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"},"priority":5,"apply-to":"queues"}' \
  "http://127.0.0.1:15672/api/policies/%2F/lab-dlx-006-source"
```

**JSON regex:** ở JSON body, dấu `\` phải được escape thành `\\`, vì vậy `^lab\\.dlx\\.006\\.policy\\.q$` trong JSON tương đương biểu thức `^lab\.dlx\.006\.policy\.q$` sau parse. Khi dùng CLI Shell ở mục 5, regexp truyền qua single quotes có escaping khác với JSON string trong HTTP body.

**Không cần gọi HTTP API nếu đã set CLI policy.** Đây là hai cách quản trị cùng một resource, không phải hai lớp policy chồng lên nhau.

### 16.5 Bốn nguồn bằng chứng khi DLQ không tăng

1. **Source queue effective settings:** `arguments`, `policy`, vhost, routing key và operator restrictions.
2. **Topology:** exchange tồn tại, type, binding, target queue và target availability.
3. **Trigger thực tế:** consumer đã gọi `basicReject(...,false)` hay chỉ requeue? TTL của **message** đã hết chưa? Queue có đang bị consume trước TTL không?
4. **Broker/target results:** DLQ Ready/Unacked, dead-letter rates, broker logs, quorum source at-most/at-least-once và khả năng target confirm.

Một ảnh màn hình DLQ Ready=0 **không đủ** để kết luận DLX lỗi. Message có thể đã vào rồi bị DLQ consumer ACK, TTL hết hạn hoặc bị chính DLQ policy loại.

## 17. Vận hành: cảnh báo, retry, redrive và thay đổi an toàn

### 17.1 Phân biệt lỗi transient với poison message

| Loại lỗi | Hành động tham khảo | Điều cần tránh |
|---|---|---|
| Payload sai schema/contract | Reject không requeue → quarantine DLQ, điều tra và sửa producer/contract. | Requeue nóng mãi không thể tự sửa. |
| DB deadlock/timeout nhất thời | Retry có backoff và giới hạn; có thể dùng retry queue hoặc quorum delayed retry phù hợp. | `basicNack(...,true)` liên tục không delay. |
| API thanh toán timeout với outcome không chắc chắn | Query trạng thái/timeout handling với **idempotency key cố định**. | Tạo charge mới bằng event ID mới. |
| Delivery vượt quorum delivery limit | DLX/quarantine, phân tích lỗi consumer/poison data. | Cứ replay ngay mà không sửa nguyên nhân. |
| DLQ target đầy hoặc unavailable | Giảm tải, tăng capacity/khôi phục; theo dõi retained messages nếu quorum at-least-once. | Xóa source/target queue hoặc đổi strategy vô kế hoạch. |
| Sai binding/permission | Sửa topology và quyền trước khi tiếp tục dead-letter hàng loạt. | Đổi DLX name mù quáng khiến message thất lạc. |

### 17.2 Redrive phải bảo toàn định danh nghiệp vụ

Khi operator quyết định đưa message từ DLQ về source:

1. **Phân loại** reason (`rejected`, `expired`, `maxlen`, `delivery_limit`) và lỗi nghiệp vụ từ logs.
2. Sửa bug/schema/topology/capacity trước; đừng redrive nếu lỗi gốc vẫn còn.
3. Dùng **event ID và payload hợp lệ ổn định**; xác định schema version, retry budget và deadline business.
4. Có một công cụ/worker kiểm soát quota, bắt publisher confirms và mandatory returns; không “get from DLQ rồi publish source rồi ACK DLQ” nếu chưa có chính sách xử lý kết quả publish UNKNOWN.
5. **ACK DLQ chỉ sau khi đã có bằng chứng bàn giao bền vững**; nếu publish đã tới source nhưng confirm mất, duplicate có thể xuất hiện và consumer cần idempotency.
6. Kiểm tra consumer inbox/business DB trước khi lặp tác dụng phụ.
7. Ghi audit operator, số message redrive thành công, thất bại, UNKNOWN, retention và giới hạn tốc độ.

**Không dùng `x-death.count` duy nhất làm retry count** cho mọi trường hợp; ứng dụng có thể retry không qua DLX hoặc publisher có thể gửi lại message mới.

### 17.3 Alert tối thiểu

| Metric/cảnh báo | Tại sao cần theo dõi |
|---|---|
| `dlq_ready_total` và `dlq_oldest_age_seconds` | Message lỗi đang tích tụ và quá hạn xử lý. |
| `dead_letter_rate_by_reason` | `rejected`/`expired`/`maxlen`/`delivery_limit` tăng bất thường. |
| `source_requeue_rate` | Phát hiện retry loop. |
| `quorum_dead_letter_pending_total` | At-least-once transfer giữ message ở source khi target chưa confirm. |
| `dlx_publish_failure_total` hoặc broker log alerts | Missing exchange, no binding, unavailable/rejecting target. |
| `publisher_confirm_nack_total` / `confirm_timeout_total` | Vấn đề ở giai đoạn publish/replay, khác consumer ACK. |
| `consumer_duplicate_event_total` | Duplicate do redrive, publisher retry hoặc consumer redelivery. |
| `source_oldest_ready_age_seconds` | Backlog source dù DLQ chưa tăng. |
| `dlq_disk_usage_bytes` và retention budget | Dead letters có thể chứa payload lớn/nhạy cảm lâu ngày. |

Tên metric là **gợi ý triển khai dashboard/exporter**, không cam kết RabbitMQ gốc phát chính xác mọi tên ở mọi phiên bản. Đối với event IDs, dùng structured logs/tracing thay vì biến từng ID thành metric label cardinality cao.

### 17.4 Change plan từ x-arguments sang policy

Nếu source queue production đang hardcode `x-dead-letter-exchange=old.dlx`, **đổi regular policy** sang `new.dlx` **không tự ghi đè** arguments. Kế hoạch khả thi:

1. Inventory queue names, bindings, arguments, policies, vhost, message Ready/Unacked/Total và DLQ.
2. Chọn một **queue mới**, cấu hình không hardcode DLX; tạo DLX mới/binding đích trước.
3. Áp **regular policy** hẹp cho queue mới; test reject/TTL bằng message giả lập và xác nhận `x-death`.
4. Chuyển producer route/consumer subscription có phối hợp, tránh publish mất; chuẩn bị outbox/idempotency nếu dual publish.
5. Drain/đối soát queue cũ theo nghiệp vụ; không purge/delete khi vẫn còn tác vụ chưa hoàn tất.
6. Rollback routing nếu phát hiện policy không match/binding sai, giữ cả hai queues đủ thời gian.
7. Sau giai đoạn ổn định mới cleanup topology cũ theo change approval.

**Tuyệt đối không xóa queue đang chứa message production chỉ để redeclare lại với DLX mới.**

### 17.5 Security và retention

DLQ thường chứa dữ liệu **lỗi**, có nguy cơ giữ PII/secrets lâu hơn queue bình thường. Áp least privilege theo vhost, mã hóa kết nối (TLS), log sanitization, retention có chủ đích và công cụ redrive được audit. Không cấp quyền write DLX/read source cho mọi user bằng wildcard chỉ vì muốn hết lỗi `ACCESS_REFUSED`.

## 18. Bảng chẩn đoán nhanh

| Triệu chứng | Phân tích | Cách khắc phục |
|---|---|---|
| Source reject nhưng DLQ Ready=0 | Source không có DLX, key sai, target không bind hoặc message đã bị DLQ consumer ACK. | Đối chiếu source effective settings và binding + logs. |
| Policy tồn tại nhưng queue vẫn dùng old DLX | Client hardcode `x-dead-letter-exchange`. | Migration bỏ hardcode; regular policy không override. |
| Apply policy mà TTL không hoạt động | Policy khác priority cao hơn match; TTL key không nằm trong policy được chọn. | Gộp TTL+DLX, kiểm tra priority/pattern. |
| DLQ không có message dù DLX tồn tại | Không có binding đúng routing key gốc/explicit. | Kiểm tra direct/topic exchange binding, vhost. |
| `406 PRECONDITION_FAILED` khi redeclare source | Queue arguments không tương đương. | Queue mới hoặc policy cho future topology, không xóa dữ liệu. |
| `403 ACCESS_REFUSED` khi declare queue | Thiếu configure/read source hoặc write DLX. | Kiểm tra RabbitMQ permissions theo vhost. |
| Message TTL đã qua nhưng Ready tạm chưa giảm | TTL scanning/queue head/metric timing. | Quan sát thêm, xác nhận không có consumer/Unacked. |
| Message rời queue do `expires` nhưng DLQ không tăng | Queue TTL không dead-letter message khi xóa queue. | Dùng message TTL, không dùng queue TTL. |
| `basicNack(tag,false,true)` nhưng DLQ không tăng | `requeue=true`, không dead letter. | Dùng reject/NACK requeue=false khi muốn quarantine. |
| DLQ reason là `maxlen` | Queue length overflow, không phải schema failure. | Kiểm tra max-length/overflow/capacity. |
| Quorum source DLQ không nhận nhưng source vẫn giữ dead letters | At-least-once đang chờ target confirm/route. | Khôi phục target/exchange, theo dõi retained backlog. |
| Đổi quorum `overflow=drop-head` làm message pending mất | Phá điều kiện at-least-once strategy. | Thực hiện change plan, đừng đổi khi còn pending. |
| DLQ có hai message cùng `eventId` | Publisher retry, quorum transfer retry hoặc replay. | Consumer inbox/idempotency, đối soát x-death và logs. |
| DLQ đầy khiến source quorum chậm nhận publish | Target reject và retained dead letters tính vào source resource limits. | DLQ capacity/retention, giảm tải, worker recovery. |
| DLQ chứa data sensitive | Retention dài và access rộng. | Xóa/mask theo chính sách, quyền tối thiểu, audit. |

## 19. Bài tập vận dụng và biên bản nghiệm thu

### Bài tập A — Policy và optional arguments đều phải đến DLQ

Dùng lab Java:

1. Tạo topology bằng `setup`.
2. Gán hai policy cho `policy.q` và `ttl.q`.
3. Publish `evt-homework-policy-001` vào `policy.q`, reject không requeue.
4. Publish `evt-homework-args-001` vào `arguments.q`, reject không requeue.
5. Đọc headers của hai message tại DLQ.
6. Chứng minh một nguồn lấy DLX từ regular policy, nguồn kia lấy DLX từ x-arguments, nhưng đều route qua exchange và binding key `failed`.

**PASS:** giải thích được hai cặp keys không thể tráo namespace và cả hai nguồn có `x-death.reason=rejected`.

### Bài tập B — TTL khác queue expiration

1. Publish `evt-homework-ttl-001` vào `ttl.q`.
2. Đợi khoảng 3 giây khi source không có consumer.
3. Quan sát DLQ tăng và `reason=expired`.
4. Phân biệt `message-ttl` với `x-expires`/`expires`.
5. Nếu source `ttl.q` được consumer nhận/ACK trước khi message hết hạn, giải thích vì sao DLQ có thể không nhận được message.

**PASS:** không nói queue hết lease sẽ tự dead-letter các messages còn trong queue.

### Bài tập C — Precedence giữa policy và queue arguments

Giả sử source queue declare:

```java
Map<String, Object> args = Map.of(
    "x-dead-letter-exchange", "old.dlx",
    "x-dead-letter-routing-key", "old.failed"
);
```

Regular policy mới đặt:

```json
{
  "dead-letter-exchange": "new.dlx",
  "dead-letter-routing-key": "new.failed"
}
```

Yêu cầu:

1. Xác định DLX/routing key hiệu lực khi cả hai cùng được set.
2. Mô tả vì sao update policy không đổi kết quả.
3. Đề xuất migration sang source queue mới không hardcode DLX mà **không xóa backlog production**.
4. Chọn metric/đối soát cần kiểm tra trong cutover.

**PASS:** nói rõ client x-arguments thắng regular policy, chỉ đổi bằng migration/lifecycle thích hợp.

### Bài tập D — Missing binding và same-vhost requirement

Một source có `dead-letter-exchange=orders.dlx` và explicit key `failed`. Exchange tồn tại, nhưng DLQ chỉ có binding `invalid`.

1. Message `basicReject(requeue=false)` có được target nhận không?
2. Publisher confirm ACK cho publish gốc có giúp biết DLQ đã nhận không?
3. Sửa binding thế nào?
4. Có thể chỉ định `dead-letter-exchange=other-vhost/orders.dlx` không?
5. Nêu quyền configure/read/write cần thiết.

**PASS:** nhận ra DLX không tự route khi key không khớp, và DLX ở cùng virtual host.

### Bài tập E — Quorum at-least-once

Một source quorum queue dùng `dead-letter-strategy=at-least-once`, `overflow=reject-publish` và DLX route sang quorum target đang mất majority.

Yêu cầu:

1. Giải thích vì sao dead letters có thể còn bị giữ tại source.
2. Tại sao retained messages vẫn tính vào queue limits và cần capacity?
3. Liệt kê điều kiện bật at-least-once.
4. Nếu đổi overflow sang `drop-head` lúc còn retained messages, điều gì có thể xảy ra?
5. Nếu target đã nhận nhưng confirmation thất lạc, có thể có duplicate không?
6. Vì sao vẫn cần consumer idempotency?

**PASS:** không tuyên bố at-least-once = exactly-once, không đổi strategy vô kế hoạch.

### Bài tập F — Thiết kế retry có giới hạn

Consumer xử lý lệnh gửi email, external provider timeout 5 lần liên tiếp. Đội vận hành muốn dùng:

```text
work.q --reject--> retry.dlx --> retry.q --TTL--> return.dlx --> work.q
                                   |
                             after N attempts
                                   |
                                final.dlq
```

Hãy thiết kế:

- Retry budget, backoff và thời hạn nghiệp vụ.
- Điều kiện đưa vào final DLQ, không loop vô hạn.
- Cách ghi event ID và operation ID cố định để chống email trùng.
- `x-death` và application retry counter nên dùng thế nào.
- Trường hợp DLX/binding mất hoặc DLQ đầy phải alert ra sao.
- Cách redrive khi đã sửa lỗi.
- Nếu source là quorum hỗ trợ native delayed retry, so sánh vì sao có thể ưu tiên tính năng đó.

**PASS:** tách transient retry và permanent quarantine; không dùng `basicNack(...,true)` nóng vô hạn và không bảo đảm exactly-once chỉ vì dùng DLQ.

### Bài tập G — Kế hoạch thay DLX production

Queue source đã có 800.000 message Ready, 20.000 Unacked và hardcoded `x-dead-letter-exchange=old.dlx`. Đội sản phẩm muốn chuyển sang `new.dlx`.

Yêu cầu:

1. Xác định vì sao không nên trực tiếp redeclare cùng queue với x-argument mới.
2. Viết checklist topology mới: DLX, target queue, binding, permissions, policy regex, operator policy.
3. Đề xuất cutover producer/consumer có quản lý trạng thái in-flight và event IDs.
4. Đề xuất rollback và đối soát message mất/trùng.
5. Nêu lý do không purge old queue trong giờ cao điểm.

**PASS:** migration có kiểm soát, không đổi policy rồi tưởng nó ghi đè client x-arguments.

### Mẫu biên bản lab

```text
Thời gian:
RabbitMQ broker/version/node/vhost:
User và permissions (không ghi mật khẩu):
Source queue name/type:
Source arguments:
Regular policy name/pattern/definition/priority:
Operator policy có ảnh hưởng?:
Effective DLX:
Effective dead-letter-routing-key:
DLX exchange type/durability:
Target DLQ và binding key:
Trigger: rejected / expired / maxlen / delivery_limit:
Publisher event ID/message ID:
Publisher confirm ACK/NACK/UNKNOWN:
Consumer action: ACK / NACK(requeue true/false) / reject(false):
Trước: source Ready/Unacked/Total, DLQ Ready/Unacked/Total:
Sau: source Ready/Unacked/Total, DLQ Ready/Unacked/Total:
x-death reason/queue/count:
x-first-death-queue/reason:
Broker errors/logs:
Redrive/retry policy:
Lỗi còn chưa chắc chắn:
Bằng chứng UI/CLI/HTTP API:
Kết luận PASS/FAIL:
```

## 20. Câu hỏi tự kiểm tra

1. DLX là exchange hay queue?
2. DLQ có bắt buộc là loại queue đặc biệt của RabbitMQ không?
3. Cấu hình dead-letter exchange nằm trên source queue hay target DLQ?
4. Những nguyên nhân phổ biến nào làm source queue dead-letter message?
5. `basicAck(tag,false)` có làm dead-letter không?
6. `basicReject(tag,false)` có đưa message sang DLX nếu source được cấu hình và route đúng không?
7. `basicNack(tag,false,true)` có dead-letter ngay không?
8. Policy dùng key `dead-letter-exchange` hay `x-dead-letter-exchange`?
9. Queue args dùng key `dead-letter-routing-key` hay `x-dead-letter-routing-key`?
10. Nếu policy và x-arguments cùng đặt DLX, bên nào thắng?
11. Tại sao RabbitMQ khuyến nghị dùng policies cho DLX?
12. Regular policies chồng pattern có tự merge tất cả definitions không?
13. Policy có cần đặt đúng vhost không?
14. Giá trị DLX có thể là exchange thuộc một vhost khác không?
15. DLX exchange có cần tồn tại trước source queue declare không?
16. DLX exchange có cần tồn tại khi message thực sự dead-letter không?
17. Nếu direct DLX không có binding key khớp, điều gì có thể xảy ra?
18. Nếu thiếu `dead-letter-routing-key`, RabbitMQ dùng key gì?
19. Khi declare source có DLX, user cần những quyền nào ngoài configure?
20. Thay hardcoded x-argument trên queue tồn tại có thể gây lỗi AMQP nào?
21. `message-ttl` có đơn vị gì?
22. `expiration` của per-message TTL là số hay chuỗi ở AMQP property?
23. Nếu cả per-message TTL và queue TTL cùng tồn tại, ngưỡng nào hiệu lực?
24. `x-expires` có tự chuyển message của queue bị xóa sang DLQ không?
25. `x-death.reason=rejected` nói điều gì?
26. `x-death.reason=expired` nói điều gì?
27. `x-death.reason=maxlen` và `delivery_limit` khác nhau thế nào?
28. `x-death.count` có luôn bằng số lần consumer xử lý không?
29. Publisher confirm ACK của lần publish ban đầu có chứng minh DLQ đã nhận không?
30. Dead-letter transfer mặc định có đảm bảo an toàn tuyệt đối khi target queue unavailable không?
31. Source quorum muốn at-least-once dead-lettering phải đặt những keys nào?
32. Tại sao quorum at-least-once vẫn có thể tạo duplicate?
33. Nếu đổi `overflow` sang `drop-head` trong lúc at-least-once pending, có rủi ro gì?
34. Queue `reject-publish` có tự dead-letter tất cả messages mới bị reject không?
35. `reject-publish-dlx` có hỗ trợ trên quorum queue không?
36. Nếu consumer DLQ ACK thành công thì `Ready=0` có nghĩa trước đó DLQ chưa từng có message không?
37. Nên làm gì trước khi redrive một message lỗi vĩnh viễn?
38. Tại sao redrive phải giữ event ID và cần consumer inbox?
39. Một message có thể dead-letter nhiều lần và `x-death` có nén lịch sử không?
40. Những dấu hiệu nào giúp phát hiện DLX policy chưa được áp đúng?

**Đáp án gợi ý:** (1) Exchange. (2) Không. (3) Source. (4) Reject/NACK requeue=false, message TTL, length overflow và quorum delivery limit. (5) Không. (6) Có khi topology/semantics chuyển tiếp hợp lệ. (7) Không, requeue. (8) `dead-letter-exchange`. (9) `x-dead-letter-routing-key`. (10) Client x-arguments. (11) Dễ cập nhật động, không cần redeclare/delete queue. (12) Không, regular policy được chọn theo priority. (13) Có. (14) Không, DLX là exchange cùng vhost. (15) Không bắt buộc nhưng nên tạo trước. (16) Có để dead-letter at-most-once không mất. (17) Message có thể không tới DLQ. (18) Routing key(s) gốc. (19) Read source và write DLX. (20) `406 PRECONDITION_FAILED`. (21) Mili-giây. (22) Chuỗi biểu diễn số mili-giây. (23) Ngưỡng nhỏ hơn. (24) Không. (25) Bị reject/NACK không requeue. (26) Hết hạn message. (27) Vượt số lượng/bytes vs vượt số lần delivery thất bại trên quorum. (28) Không. (29) Không. (30) Không. (31) Quorum source, `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, DLX; feature flag/quorum requirements. (32) Target nhận nhưng confirm thất lạc dẫn đến retry. (33) Có thể mất retained dead letters chưa được confirm. (34) Không. (35) Không. (36) Không. (37) Sửa nguyên nhân, phân loại và kiểm tra policy/permissions. (38) Tránh duplicate side effect. (39) Có, theo queue+reason. (40) Sai vhost/pattern, policy priority, client x-args ghi đè, thiếu exchange/binding, xem UI/CLI/API.

## 21. Tài liệu tham khảo

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — triggers, policy vs optional arguments, precedence, permissions, routing key, cycle detection và x-death.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies) — priority, regex matching, definitions và operator policies.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues) — declaration, x-arguments, property equivalence và vhost.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl) — message TTL vs queue TTL, `expiration` property và TTL retroactive.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength) — length overflow và dead-letter triggers.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — quorum delivery limit, at-least-once dead-lettering, retained messages, overflow và caveats.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — consumer ACK/NACK và publisher confirm là hai cơ chế khác.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `queueDeclare`, message properties, `basicReject`/`basicNack`.
- [RabbitMQ — Management](https://www.rabbitmq.com/docs/management) — HTTP API, Management UI, policy/queue observation.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue metrics, logs, alarms và operational diagnostics.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — QueueBuilder, RabbitAdmin, RabbitTemplate, manual acknowledgement và listener configuration.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — giữ sự kiện bền vững khi publisher outcome chưa rõ.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — xử lý duplicate khi redrive/retry.

> **Ghi nhớ:** **Cấu hình DLX trên source queue**, dùng **policy keys `dead-letter-exchange`/`dead-letter-routing-key`** khi cần thay đổi vận hành; chỉ dùng **x-arguments `x-dead-letter-*`** khi bạn kiểm soát queue mới/bất biến. Client x-arguments **thắng regular policy** cho cùng DLX key. DLX phải là exchange cùng vhost, có binding hợp lệ tới DLQ và quyền phù hợp; **không phải mọi dead-letter transfer đều chắc chắn thành công**. Với quorum source, at-least-once dead-lettering đòi `overflow=reject-publish` và cấu hình bổ sung, vẫn có thể tạo duplicate. Kiểm chứng bằng policy hiệu lực, routing, `x-death`, metrics và business event ID thay vì chỉ nhìn số message trong DLQ.









