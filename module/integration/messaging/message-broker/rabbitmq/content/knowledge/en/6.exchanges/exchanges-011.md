# Alternate exchange cho thông điệp không có đường định tuyến

**Chương:** Exchange  
**Phạm vi:** RabbitMQ AMQP 0.9.1, exchange, queue, binding, routing; thực hành bằng Java client hoặc Spring AMQP, kết hợp publisher confirm, xử lý thông điệp không định tuyến được, giới hạn tải, bảo mật và vận hành.

Một publisher gửi sự kiện `OrderCreated` vào exchange `orders.events`. Lúc bình thường, exchange có binding đến queue xử lý đơn hàng. Tuy nhiên, khi publisher dùng sai routing key, đội triển khai chưa tạo binding hoặc topology đang được chuyển đổi, thông điệp có thể **không tìm được queue đích**. Nếu không có biện pháp theo dõi, ứng dụng có thể nhận publisher confirm dương mà thông điệp không đến bất kỳ queue nào.

**Alternate exchange (AE)** là cơ chế dự phòng ở **tầng định tuyến** của RabbitMQ: nếu exchange chính không thể định tuyến thông điệp đến queue nào, RabbitMQ thử định tuyến thông điệp qua một exchange khác được chỉ định làm AE. Tính năng này phù hợp để thu thập thông điệp không có tuyến, vận hành trong giai đoạn đổi topology hoặc thiết lập quy tắc “nếu không khớp tuyến thông thường thì gửi về nơi xử lý dự phòng”.

> **Điểm cần nhớ ngay:** Alternate exchange giải quyết **unroutable khi publish**. Dead-letter exchange (DLX) giải quyết các tình huống **message đã vào queue rồi bị từ chối, hết TTL, vượt giới hạn...** Hai cơ chế có tên gần giống nhưng được kích hoạt ở các giai đoạn khác nhau.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích thế nào là **unroutable message** và phân biệt không có binding với publish vào exchange không tồn tại.
- Mô tả cách RabbitMQ chuyển thông điệp từ exchange chính sang alternate exchange.
- Thiết kế một topology gồm exchange chính, AE kiểu fanout, queue xử lý thông thường và queue giữ message chưa có tuyến.
- Khai báo AE qua **policy** (khuyến nghị) hoặc argument `alternate-exchange` khi tạo exchange.
- Dự đoán tương tác giữa AE, cờ `mandatory`, `basic.return` và publisher confirm.
- Phân biệt AE với DLX, binding mặc định và binding wildcard.
- Viết ví dụ Java AMQP 0.9.1 và Spring AMQP, đo kết quả khi định tuyến đúng/sai.
- Xác định các giới hạn: AE không tự tạo queue, không tự chứng minh xử lý nghiệp vụ, không tự bảo đảm dữ liệu bền vững, không thay thế việc quan sát routing failures.

## 2. Khi nào một thông điệp không được định tuyến?

Với AMQP 0.9.1, publisher publish đến một **exchange** cùng **routing key**. Exchange sử dụng loại exchange và binding để tìm các queue nhận thông điệp.

Ví dụ exchange `orders.events` kiểu **direct** có binding:

```text
Exchange: orders.events (direct)

Binding key "order.created"  → Queue "orders.created.work"
Binding key "order.cancelled" → Queue "orders.cancelled.work"
```

| Routing key khi publish | Binding phù hợp | Kết quả |
|---|---|---|
| `order.created` | `order.created` | Đến queue `orders.created.work` |
| `order.cancelled` | `order.cancelled` | Đến queue `orders.cancelled.work` |
| `order.shipped` | Không có | **Unroutable** tại exchange chính |
| `order.created.v2` | Không có đối với direct exchange này | **Unroutable** tại exchange chính |

**Unroutable** nghĩa là kết quả định tuyến không đưa thông điệp tới queue nào. Các nguyên nhân thường gặp:

- Exchange có **0 binding** đến queue phù hợp.
- Routing key bị gõ sai, ví dụ `orders.created` thay vì `order.created`.
- Publisher dùng khóa của phiên bản event mới trong khi binding chưa được cập nhật.
- Queue hoặc binding đã bị xóa trong quá trình triển khai.
- Điều kiện của `topic`, `direct`, `headers` hoặc graph binding không dẫn đến queue đích.
- Dịch vụ muốn xử lý “event khác” bằng một tuyến mặc định nhưng chưa thiết kế tuyến đó.

**Không nhầm với các lỗi khác:**

- Publish vào **exchange không tồn tại**: broker trả channel exception, thường là `404 NOT_FOUND` và đóng channel. Đây không phải một lần “unroutable tại exchange chính” để AE xử lý.
- Publisher bị từ chối do **không có quyền write** hoặc broker gặp lỗi: cần xử lý xác thực/quyền hay vận hành; AE không phải cơ chế sửa lỗi.
- Có queue đích nhưng **không có consumer**: message vẫn được route vào queue. AE **không chạy** chỉ vì consumer đang tắt.
- Có queue đích nhưng consumer **reject/nack**, message **hết TTL** hoặc queue **vượt giới hạn**: đây là phạm vi dead-letter/queue policy, không phải AE của exchange lúc publish.
- Exchange mặc định `""` là một trường hợp đặc biệt của RabbitMQ và **không hỗ trợ alternate exchange**. Khi cần AE, sử dụng **exchange tự đặt tên**.

## 3. Cơ chế hoạt động của alternate exchange

Giả sử bạn có:

- Exchange chính `lab.orders.events` kiểu `direct`.
- Queue chính `lab.orders.created`, binding key `order.created`.
- Alternate exchange `lab.orders.unrouted` kiểu `fanout`.
- Queue dự phòng `lab.orders.parking` bind với AE.

```mermaid
flowchart LR
    P["Java / Spring publisher"] -->|"lab.orders.events<br/>routingKey = order.created hoặc order.unknown"| M{"Direct exchange<br/>lab.orders.events"}
    M -->|"Khớp order.created"| Q[("lab.orders.created")]
    M -.->|"Không queue đích<br/>→ fallback AE"| AE{"Fanout alternate exchange<br/>lab.orders.unrouted"}
    AE --> PARK[("lab.orders.parking")]
    Q --> C["Consumer xử lý đơn"]
    PARK --> TRIAGE["Consumer/nhóm điều tra routing"]
```

**Trình tự khi publish:**

1. Publisher gửi message vào `lab.orders.events`.
2. RabbitMQ thử định tuyến theo các binding của exchange chính.
3. Nếu có ít nhất một queue đích, message được giao cho queue đó theo routing thông thường; **không đi qua AE chỉ vì có AE được khai báo**.
4. Nếu không queue nào nhận, RabbitMQ thử định tuyến lại cùng thông điệp qua `lab.orders.unrouted`.
5. AE `fanout` gửi bản message đến mọi queue được bind với nó, bất kể routing key.
6. Nếu `lab.orders.parking` còn hoạt động và binding phù hợp, message được giữ trong queue dự phòng để điều tra.

Tài liệu RabbitMQ mô tả message được chuyển qua AE **giữ nguyên nội dung và các message properties**, vì đây là **routing fallback**, không phải một sự kiện nghiệp vụ mới. Routing key ban đầu vẫn có ý nghĩa khi AE là `direct` hoặc `topic`.

### 3.1. Các trường hợp và kết quả mong đợi

| Đầu vào | Exchange chính có queue đích? | AE có queue đích? | Kết quả |
|---|---|---|---|
| `order.created` | Có | Không cần xét | `lab.orders.created` nhận |
| `order.unknown` | Không | Có | `lab.orders.parking` nhận |
| `order.unknown` | Không | AE chưa được cấu hình | Message có thể bị drop hoặc return tùy `mandatory` |
| `order.unknown` | Không | AE có tồn tại nhưng không có binding đích | Có thể bị drop/return nếu không có tuyến nào khác |
| `order.created` nhưng consumer chính dừng | **Có**, queue vẫn tồn tại | Không cần xét | Message chờ trong queue chính; không chuyển qua AE |
| Publish đến `lab.orders.typo` không tồn tại | Không áp dụng | Không áp dụng | **Channel error**; không được AE của `lab.orders.events` cứu |

### 3.2. Chọn loại alternate exchange

AE cũng là một exchange AMQP 0.9.1 bình thường, nên có thể chọn loại phù hợp:

| Kiểu AE | Cách định tuyến | Dùng khi nào? |
|---|---|---|
| **Fanout** | Bỏ qua routing key, gửi đến mọi queue được bind | Cần **catch-all** thông điệp chưa có tuyến để lưu/điều tra |
| **Direct** | So khớp chính xác routing key | Muốn nhiều hàng đợi dự phòng theo một số khóa cụ thể |
| **Topic** | So khớp mẫu routing key như `orders.#` | Muốn phân nhóm message chưa có tuyến theo namespace |
| **Headers** | Dựa trên headers/binding arguments | Có quy tắc phân loại đặc thù và được kiểm thử rõ ràng |

Trong bài lab, **fanout** là lựa chọn rõ ràng nhất vì ta muốn giữ tất cả message không được exchange chính route, bất kể khóa nào bị sai. **Một AE kiểu direct với một binding duy nhất không phải catch-all**; nếu routing key không khớp binding đó thì fallback cũng không tới queue nào.

### 3.3. AE có thể nối tiếp nhau không?

Có. Một AE có thể được cấu hình để khi chính nó cũng không định tuyến được message, tiếp tục sang AE khác. RabbitMQ dừng chuỗi khi message tìm được queue, hết chuỗi hoặc gặp lại exchange đã thử định tuyến (tránh vòng lặp vô hạn).

Tuy nhiên, **không thiết kế chuỗi fallback dài khi không thật sự cần**: các nhánh ẩn làm khó truy vết message. Một AE fanout với queue parking và chính sách theo dõi rõ ràng thường dễ vận hành hơn.

## 4. Cấu hình bằng policy và bằng exchange argument

RabbitMQ hỗ trợ hai cách liên kết alternate exchange với exchange chính (không áp dụng cho default exchange):

1. **Policy**: khai báo tại broker, có thể thay đổi mà không cần sửa code ứng dụng; đây là **cách tài liệu RabbitMQ khuyến nghị**.
2. **Client-provided exchange arguments**: gắn tham số `alternate-exchange` khi gọi `exchange.declare`.

**Khi cả hai cùng khai báo AE cho một exchange, giá trị trong client arguments được ưu tiên hơn policy**. Đây là điểm quan trọng khi đội vận hành muốn đổi AE mà ứng dụng vẫn liên tục declare exchange với arguments cố định.

### 4.1. Policy qua RabbitMQ Management UI

Giả sử topology `lab.orders.events` và `lab.orders.unrouted` đã được tạo.

Trong Management UI, mở mục **Admin → Policies** (vị trí chính xác phụ thuộc phiên bản), thêm policy:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Name | `lab-ae-orders` |
| Pattern | `^lab\.orders\.events$` |
| Apply to | **Exchanges** |
| Definition key | `alternate-exchange` |
| Definition value | `lab.orders.unrouted` |
| Priority | Ví dụ `10` để tránh vô tình xung đột các policy khác |

Pattern là biểu thức chính quy, nên dấu chấm literal được escape bằng `\.`. Sử dụng anchor `^` và `$` để **chỉ áp dụng cho exchange chính dự kiến**, tránh match các exchange khác.

Ví dụ tương đương dùng `rabbitmqctl` ở môi trường Bash:

```bash
rabbitmqctl set_policy lab-ae-orders '^lab\.orders\.events$' \
  '{"alternate-exchange":"lab.orders.unrouted"}' \
  --apply-to exchanges --priority 10
```

Với RabbitMQ chạy trong Docker, có thể thực hiện lệnh quản trị trong container hoặc dùng Management UI. **PowerShell và Bash có quy tắc quoting khác nhau**; nếu chạy CLI trên Windows, hãy dùng cú pháp PowerShell trong tài liệu RabbitMQ thay vì sao chép nguyên dấu quote của ví dụ Bash.

Để kiểm tra policy:

```bash
rabbitmqctl list_policies -p /
```

**Chú ý:** policy chỉ áp dụng trong **vhost** tương ứng; nếu không chỉ định `-p`, công cụ thường dùng vhost mặc định `/`. Cần chắc chắn exchange chính, AE và queue đều thuộc cùng vhost. Khi vận hành, kiểm tra các policy khác có cùng pattern/priority, và kiểm tra exchange chính có bị client cung cấp argument lấn át không.

### 4.2. Exchange argument khi khai báo bằng Java client

Trong lab, có thể khai báo AE trực tiếp:

```java
Map<String, Object> arguments = new HashMap<>();
arguments.put("alternate-exchange", "lab.orders.unrouted");

channel.exchangeDeclare(
        "lab.orders.events",
        "direct",
        true,   // durable
        false,  // autoDelete
        arguments
);
```

Tên argument chính xác theo tài liệu RabbitMQ là `alternate-exchange`. Đừng tự thêm tiền tố `x-` thành `x-alternate-exchange`. “Exchange x-arguments” là tên nhóm tùy chọn trong giao thức, không có nghĩa mọi khóa đều bắt đầu bằng `x-`.

**Quy tắc triển khai:** nếu đội vận hành dùng policy để thay AE linh hoạt, ứng dụng nên khai báo exchange chính **không kèm argument AE**. Nếu hard-code `alternate-exchange` rồi đổi policy, policy có thể không còn hiệu lực như bạn kỳ vọng. Với exchange đã tồn tại, khai báo lại cùng tên nhưng arguments không tương thích có thể trả `PRECONDITION_FAILED`; không tự xóa exchange đang dùng chỉ để cập nhật argument.

### 4.3. Quyền truy cập

Khi declare exchange có argument AE, tài liệu RabbitMQ nêu ứng dụng cần quyền **configure** trên exchange được khai báo, **read** trên exchange đó và **write** trên AE. Ngoài ra, việc publish, tạo queue và binding còn yêu cầu quyền phù hợp với resource/vhost.

Không trao quyền toàn vhost cho mọi publisher chỉ vì một tác vụ cần AE. Trong môi trường production, một thành phần triển khai topology/đội vận hành có thể quản lý exchange/binding/policy, còn publisher chỉ có quyền publish tối thiểu.

## 5. Alternate exchange và cờ mandatory

Trong AMQP 0.9.1, publisher có thể bật cờ `mandatory=true` khi publish:

```java
channel.basicPublish(
        "lab.orders.events",
        "order.unknown",
        true,                 // mandatory
        properties,
        body
);
```

Nếu cuối cùng **không queue nào nhận được message**, RabbitMQ gửi `basic.return` cho publisher; client phải đăng ký **return callback/handler** để quan sát. Đây là tín hiệu **không có đích đến**, không phải tín hiệu consumer xử lý lỗi.

**Quy tắc quan trọng:** nếu message không được route ở exchange chính nhưng **được AE route thành công vào queue parking**, RabbitMQ tính message là **đã được route** cho mục đích `mandatory`. Vì vậy publisher **không nhận `basic.return`**, dù queue nghiệp vụ thông thường không nhận message.

### 5.1. Ma trận kết hợp AE, mandatory và confirms

| Điều kiện | `mandatory` | Return (`basic.return`)? | Publisher confirm? |
|---|---:|---|---|
| Exchange chính route vào queue | `true` hoặc `false` | Không | Có confirm theo kết quả broker xử lý |
| Exchange chính không route, AE route vào parking queue | `true` hoặc `false` | **Không** | Có confirm theo kết quả broker xử lý |
| Exchange chính không route, không AE hoặc AE cũng không route | `false` | Không; message có thể bị loại bỏ | **Vẫn có thể ACK confirm**, không chứng minh có queue |
| Exchange chính không route, không AE hoặc AE cũng không route | `true` | **Có**, thông báo không được route | Có confirm; return được gửi trước confirm tương ứng |
| Publish đến exchange không tồn tại | Bất kỳ | Không phải trường hợp `NO_ROUTE` thông thường | Channel bị đóng bởi lỗi giao thức; phải xử lý lỗi và state chưa rõ nếu có publish dở |

Như vậy:

- **Không có returned message ≠ message đã đến queue nghiệp vụ mong muốn.** Có thể nó đã được AE chuyển đến parking queue.
- **Confirm dương ≠ consumer đã xử lý**, và không khẳng định message được route vào queue nghiệp vụ cụ thể.
- Để xác nhận chính xác queue đích theo yêu cầu nghiệp vụ, cần có theo dõi/trạng thái ở tầng ứng dụng; AE là một tuyến dự phòng nên không thay thế hợp đồng phản hồi kết quả.
- Với `mandatory=true` và **không có queue nào nhận**, RabbitMQ gửi `basic.return` **trước** publisher confirm tương ứng. Client cần xử lý cả hai callback và liên kết chúng theo message ID/correlation.

### 5.2. Ví dụ thứ tự callback

```mermaid
sequenceDiagram
    participant P as Publisher
    participant M as lab.orders.events
    participant AE as lab.orders.unrouted
    participant Q as lab.orders.parking

    P->>M: publish(order.unknown, mandatory=true)
    Note over M: Không có binding phù hợp
    M->>AE: Chuyển message sang AE
    AE->>Q: Route vào queue parking
    Note over P,Q: Đã có queue nhận message
    M-->>P: Publisher confirm ACK
    Note over P: Không phát basic.return vì AE đã route
```

Nếu binding từ AE tới queue parking bị gỡ và không còn tuyến fallback khác, trường hợp `mandatory=true` mới trở thành tình huống trả về `basic.return`.

## 6. Phân biệt AE với dead-letter exchange, wildcard và publisher return

| Cơ chế | Khi nào được kích hoạt? | Đích xử lý | Dùng để giải quyết |
|---|---|---|---|
| **Alternate exchange** | Exchange chính không tìm được **queue đích khi publish** | Exchange dự phòng và các queue bind vào đó | Thu thập message không có tuyến, tuyến fallback |
| **Dead-letter exchange (DLX)** | Message **đã vào queue** nhưng bị reject/nack không requeue, hết TTL hoặc gặp điều kiện dead-letter được hỗ trợ | Exchange được queue khai báo/policy làm DLX | Xử lý message không được xử lý/giữ được trong queue nguồn |
| **Mandatory return** | Cuối quá trình routing không có queue nào nhận và publisher bật `mandatory` | Trả message về publisher qua callback | Phát hiện publish không có tuyến |
| **Publisher confirm** | Broker phản hồi trạng thái xử lý publish theo cơ chế confirm | Callback publisher | Xác định broker chấp nhận/xử lý publish ở mức giao thức |
| **Topic wildcard binding** | Exchange topic có binding pattern khớp routing key, ví dụ `#` | Queue đích thông thường | Đăng ký các nhóm routing key bằng pattern |

### 6.1. Vì sao AE không thay DLX?

Giả sử message `OrderCreated` có routing key đúng và đã vào `orders.created.work`. Consumer đọc thấy JSON hỏng, gọi `basicReject(tag, false)`. **AE của `orders.events` không xử lý trường hợp này**, vì lần publish ban đầu đã được route thành công.

Nếu muốn giữ message lỗi, queue nguồn cần DLX và binding phù hợp. Một kiến trúc có thể **dùng đồng thời**:

```mermaid
flowchart LR
    PUB["Publisher"] --> E{"orders.events"}
    E -->|"Có tuyến"| WORK[("orders.created.work")]
    E -.->|"Không có tuyến"| AE{"orders.unrouted.ae"}
    AE --> PARK[("orders.routing.parking")]
    WORK --> C["Consumer"]
    C -->|"Reject / TTL / policy"| DLX{"orders.errors.dlx"}
    DLX --> DLQ[("orders.processing.dlq")]
```

Ở đây, `orders.routing.parking` giúp tìm lỗi **topology/routing key**; `orders.processing.dlq` giúp điều tra lỗi **delivery/processing**. Đặt tên, dashboard và runbook khác nhau sẽ tránh trộn nguyên nhân.

### 6.2. Vì sao không luôn dùng binding `#`?

Một binding `#` ở **topic exchange chính** sẽ match hầu như mọi routing key. Khi đó thông điệp vốn lẽ ra “không có tuyến” lại được đưa vào queue catch-all như một tuyến thông thường. Điều này có thể hợp lệ nếu chủ ý thiết kế, nhưng có hai khác biệt:

- AE chỉ nhận message khi **không route đến bất kỳ queue nào** ở exchange chính.
- Wildcard queue có thể nhận cả message **đã có queue đích khác**, tạo thêm bản message và khiến đường giám sát không còn chỉ báo lỗi routing.

Do đó AE thường phù hợp hơn cho queue thu thập **chỉ message không có tuyến**.

### 6.3. AE có “re-publish” theo nghĩa một lần publish mới từ ứng dụng không?

Tài liệu RabbitMQ mô tả RabbitMQ chuyển message sang AE để thử định tuyến lần nữa. Đây là xử lý **bên trong broker**, không phải ứng dụng tự gọi `basicPublish` lần thứ hai. Message không tự có `x-death` hoặc mã lý do mới chỉ vì đi qua AE; `x-death` chủ yếu liên quan cơ chế dead-letter.

Nếu muốn ghi lý do nghiệp vụ “UNKNOWN_ROUTING_KEY”, hãy gắn log/metadata trong hệ thống xử lý parking hoặc một kho kiểm toán riêng; đừng giả định có sẵn header báo lỗi routing cụ thể.

## 7. Thực hành topology đầy đủ bằng Java AMQP 0.9.1

Mục tiêu: dùng một connection/channel để khai báo topology và publish hai thông điệp:

- `order.created` → vào queue thông thường.
- `order.unknown` → qua AE vào queue parking.
- Khi `mandatory=true` và AE hoạt động, **không có basic.return** cho hai message trên.

### 7.1. Chuẩn bị môi trường lab

Cần RabbitMQ AMQP 0.9.1 đang chạy, JDK và Java client tương thích. Với RabbitMQ trên máy riêng, điều chỉnh host/port/user/vhost. Ví dụ Maven dependency Java thuần:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Đây là phiên bản minh họa của client dòng 5.x để bài dễ tái hiện. Khi làm dự án thật, tra release và chính sách hỗ trợ của RabbitMQ Java client. Không chọn Java client có cùng số phiên bản với broker chỉ vì muốn số major giống nhau.

Nếu cần một broker độc lập để học, có thể chạy container RabbitMQ có management plugin:

```bash
docker run -d --name rabbitmq-ae-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Tài khoản `labuser/labpass` và ánh xạ loopback chỉ dùng cho lab. Nếu cổng đã được sử dụng, đổi host port và cập nhật client; không chạy lệnh đè lên broker đang phục vụ bài khác.

### 7.2. Khai báo exchange và queue

Đoạn mã dưới đây dùng **exchange argument** để việc thử nghiệm tự chứa. Với ứng dụng production, ưu tiên dùng policy như Mục 4.

```java
import com.rabbitmq.client.Channel;
import java.util.HashMap;
import java.util.Map;

public final class AlternateExchangeTopology {
    public static final String MAIN = "lab.orders.events";
    public static final String ALTERNATE = "lab.orders.unrouted";
    public static final String BUSINESS_QUEUE = "lab.orders.created";
    public static final String PARKING_QUEUE = "lab.orders.parking";

    public static void declare(Channel channel) throws Exception {
        // 1. Tạo alternate exchange và queue parking trước.
        channel.exchangeDeclare(ALTERNATE, "fanout", true);
        channel.queueDeclare(PARKING_QUEUE, true, false, false, null);
        channel.queueBind(PARKING_QUEUE, ALTERNATE, "");

        // 2. Gắn alternate-exchange cho exchange direct chính.
        Map<String, Object> arguments = new HashMap<>();
        arguments.put("alternate-exchange", ALTERNATE);
        channel.exchangeDeclare(MAIN, "direct", true, false, arguments);

        // 3. Chỉ routing key hợp lệ mới vào queue nghiệp vụ.
        channel.queueDeclare(BUSINESS_QUEUE, true, false, false, null);
        channel.queueBind(BUSINESS_QUEUE, MAIN, "order.created");
    }
}
```

**Vì sao khai báo AE và queue parking trước?** Điều này tránh một khoảng thời gian exchange chính đã có fallback nhưng điểm đến chưa sẵn sàng. Nếu AE tham chiếu đến exchange chưa tồn tại, RabbitMQ có thể ghi warning và không thể route theo fallback như mong đợi.

**Vì sao durable?** Exchange và queue được khai báo bền vững, giúp topology tồn tại qua restart theo khả năng và cấu hình broker. Tuy nhiên message muốn được lưu bền còn cần `deliveryMode=2` (persistent), publisher confirms và loại queue/cấu hình broker phù hợp; **durable topology không tự bảo đảm mọi message đã được lưu**.

**Cẩn trọng khi chạy lại:** nếu `lab.orders.events` đã tồn tại **không có** argument AE hoặc có argument khác, khai báo lại có thể báo `PRECONDITION_FAILED`. Không tự xóa exchange đang có dữ liệu/routing thật; thực hành trên vhost/namespace lab riêng.

### 7.3. Publisher có confirms và return callback

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class AlternateExchangeLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        try (Connection connection =
                     factory.newConnection("alternate-exchange-lab");
             Channel channel = connection.createChannel()) {

            AlternateExchangeTopology.declare(channel);

            channel.addReturnListener(returned -> {
                String id = returned.getProperties().getMessageId();
                System.out.println("RETURN: messageId=" + id
                        + ", code=" + returned.getReplyCode()
                        + ", text=" + returned.getReplyText()
                        + ", routingKey=" + returned.getRoutingKey());
            });

            channel.confirmSelect();

            send(channel, "order.created");
            send(channel, "order.unknown");

            // Confirm là trạng thái broker chấp nhận publish;
            // không đồng nghĩa consumer đã xử lý nghiệp vụ.
            channel.waitForConfirmsOrDie(5000);
            System.out.println("Publisher confirms received");
        }
    }

    private static void send(Channel channel, String routingKey)
            throws Exception {
        String eventId = UUID.randomUUID().toString();
        String payload = "{\"eventId\":\"" + eventId
                + "\",\"eventType\":\"OrderCreated\"}";

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .messageId(eventId)
                        .build();

        channel.basicPublish(
                AlternateExchangeTopology.MAIN,
                routingKey,
                true,  // mandatory: yêu cầu return nếu cuối cùng không route
                properties,
                payload.getBytes(StandardCharsets.UTF_8));

        System.out.println("Published: " + routingKey
                + ", messageId=" + eventId);
    }
}
```

Bài minh họa cố ý dùng payload JSON rất đơn giản để tập trung vào **routing**. Consumer nghiệp vụ thật vẫn cần hợp đồng message đầy đủ, schema validation, idempotency và quy trình xử lý lỗi.

Sau khi chạy, chương trình dự kiến in hai lần `Published` và `Publisher confirms received`. **Không có `RETURN`** khi cả hai message được route (một vào queue chính, một qua AE vào queue parking). Nếu vẫn có return, cần kiểm tra exchange/binding/AE và log broker.

### 7.4. Kiểm chứng queue bằng Management UI

Truy cập `http://127.0.0.1:15672` với tài khoản lab, xem **Queues and Streams**:

| Queue | Ready tăng sau lần chạy đầu, khi chưa có consumer |
|---|---:|
| `lab.orders.created` | +1 |
| `lab.orders.parking` | +1 |

Số `+1` ở đây là **mức tăng dự kiến**, không nhất thiết là tổng số Ready bằng 1 nếu đã có message từ lần chạy trước. Để đo chính xác, tạo lab trống, không chạy consumer và ghi nhận chỉ số trước/sau.

Mở trang exchange `lab.orders.events` và kiểm tra binding `order.created`; mở `lab.orders.unrouted` và kiểm tra binding tới parking queue. Trong GUI của RabbitMQ, policy/arguments có thể được hiển thị tại phần thông tin exchange; hãy đối chiếu **cấu hình có hiệu lực** chứ không chỉ nhìn thấy AE tồn tại.

### 7.5. Thí nghiệm khi không còn đường fallback

Trong một **lab cô lập**, dừng publisher và consumer, gỡ binding giữa `lab.orders.unrouted` và `lab.orders.parking`. Sau đó publish `order.unknown` với `mandatory=true`.

Kỳ vọng:

1. Exchange chính không tìm được queue đích.
2. AE `fanout` không có queue được bind.
3. RabbitMQ gửi **`basic.return`** cho publisher.
4. Broker vẫn có thể gửi **publisher confirm ACK** theo semantics của thông điệp không có tuyến; confirm dương không nghĩa là đã lưu vào queue.
5. Đăng ký callback trước khi publish để không bỏ lỡ return.

Khôi phục binding tới parking queue sau thử nghiệm nếu cần. **Không thử gỡ binding ở production** chỉ để mô phỏng lỗi.

### 7.6. Thí nghiệm khi consumer chính ngừng

Để nguyên binding `order.created` đến `lab.orders.created`, nhưng không chạy consumer. Publish một `order.created` mới.

Kỳ vọng: message chờ trong queue `lab.orders.created`; **không sang parking**. AE không quan tâm consumer có online hay không, miễn exchange chính vẫn route tới queue.

## 8. Cấu hình tương đương với Spring AMQP

Trong ứng dụng Spring Boot, Spring AMQP hỗ trợ `ExchangeBuilder.alternate(...)`. Mẫu dưới dùng AMQP 0.9.1 với `RabbitTemplate` và `@RabbitListener`.

> **Lưu ý version:** chọn đúng Spring Rabbit/AMQP starter theo Spring Boot đang dùng. Dòng Boot 3.x thường sử dụng `spring-boot-starter-amqp`; ở Boot 4.2, starter AMQP 0.9.1 là `spring-boot-starter-rabbitmq`. Đối chiếu tài liệu của đúng version trước khi cấu hình.

### 8.1. Topology dưới dạng Spring beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderAlternateExchangeConfig {

    @Bean
    public FanoutExchange parkingExchange() {
        return ExchangeBuilder
                .fanoutExchange("lab.orders.unrouted")
                .durable(true)
                .build();
    }

    @Bean
    public DirectExchange ordersExchange() {
        return ExchangeBuilder
                .directExchange("lab.orders.events")
                .durable(true)
                .alternate("lab.orders.unrouted")
                .build();
    }

    @Bean
    public Queue createdQueue() {
        return QueueBuilder.durable("lab.orders.created").build();
    }

    @Bean
    public Queue parkingQueue() {
        return QueueBuilder.durable("lab.orders.parking").build();
    }

    @Bean
    public Binding createdBinding(
            @Qualifier("createdQueue") Queue queue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersExchange)
                .with("order.created");
    }

    @Bean
    public Binding parkingBinding(
            @Qualifier("parkingQueue") Queue queue,
            FanoutExchange parkingExchange) {
        return BindingBuilder.bind(queue).to(parkingExchange);
    }
}
```

Spring AMQP thường dùng `RabbitAdmin` để khai báo các bean exchange/queue/binding trên broker khi kết nối; cần bảo đảm application có quyền declare và không có topology cũ xung đột.

**Ở production dùng policy:** bỏ `.alternate("lab.orders.unrouted")` khỏi bean exchange chính và quản lý AE bằng broker policy. Cách này giúp đội vận hành thay AE mà không thay/redeploy ứng dụng; tránh client arguments lấn át policy.

### 8.2. Cấu hình publisher confirms và returns

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Nạp password qua SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Đặt biến môi trường `SPRING_RABBITMQ_PASSWORD` trong lab. Không commit mật khẩu thật vào source code.

- `publisher-confirm-type: correlated`: bật publisher confirms để liên kết kết quả broker với lần publish.
- `publisher-returns: true`: chuẩn bị callback cho message `mandatory` không route được.
- `template.mandatory: true`: yêu cầu broker trả message khi cuối cùng không có queue đích.
- Khi message được AE route thành công, returns callback **không được gọi**, dù message không đến queue nghiệp vụ.

### 8.3. Publisher với hai callback

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.UUID;

@Configuration
public class OrderPublisherDemo {

    @Bean
    public ApplicationRunner publishDemo(RabbitTemplate template) {
        return args -> {
            template.setReturnsCallback(returned ->
                    System.out.println("RETURN: "
                            + returned.getReplyText()
                            + ", routingKey=" + returned.getRoutingKey()));

            template.setConfirmCallback((correlationData, ack, cause) ->
                    System.out.println("CONFIRM: "
                            + (correlationData == null
                            ? "unknown" : correlationData.getId())
                            + ", ack=" + ack + ", cause=" + cause));

            String a = UUID.randomUUID().toString();
            template.convertAndSend(
                    "lab.orders.events",
                    "order.created",
                    "normal-" + a,
                    new CorrelationData(a));

            String b = UUID.randomUUID().toString();
            template.convertAndSend(
                    "lab.orders.events",
                    "order.unknown",
                    "fallback-" + b,
                    new CorrelationData(b));
        };
    }
}
```

`RabbitTemplate` tự quản lý channel qua connection factory; callback được gọi bất đồng bộ, có thể xuất hiện sau khi `ApplicationRunner` trả về. Ở ứng dụng thật, không đặt logic publish cố định mỗi lần startup nếu điều đó gây gửi trùng; ví dụ này chỉ để kiểm chứng routing.

Một `RabbitTemplate` chỉ hỗ trợ một returns callback theo cơ chế hiện hành, nên cần quản lý callback tập trung nếu nhiều service dùng chung template. Không để một component vô tình ghi đè callback của component khác.

### 8.4. Consumer parking queue

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class UnroutedMessageObserver {
    @RabbitListener(queues = "lab.orders.parking")
    public void observe(String payload) {
        // Bài lab: chỉ in định danh sự kiện hoặc thông tin kiểm soát.
        System.out.println("Captured unroutable event: " + payload);
    }
}
```

Khi listener này chạy, số Ready trong parking queue có thể về 0 nhanh vì message được consume và ACK tự động theo cơ chế container nếu listener thành công. Để **kiểm tra queue depth**, tạm ngừng listener và không chạy consumer trong khi publish. Trong production, cần lưu/triage message theo quy trình riêng; không log toàn bộ payload nếu chứa dữ liệu nhạy cảm.

## 9. Tại sao không dùng AE như một cơ chế “gửi thành công”?

AE chỉ đảm bảo một tuyến **fallback có thể được thử**. Nó không cung cấp kết quả nghiệp vụ cho publisher. Các mức thành công khác nhau:

```mermaid
flowchart TD
    A["Publisher tạo message"] --> B["Broker nhận và xác định route"]
    B --> C{"Exchange chính có queue đích?"}
    C -->|"Có"| D["Queue nghiệp vụ nhận message"]
    C -->|"Không"| E["Alternate exchange"]
    E --> F{"AE có queue đích?"}
    F -->|"Có"| G["Queue parking nhận message"]
    F -->|"Không"| H["Return nếu mandatory<br/>hoặc drop"]
    D --> I["Consumer xử lý và ACK"]
    G --> J["Triage / sửa topology / replay"]
```

| Mức xác nhận | Trả lời câu hỏi | Điều chưa được xác nhận |
|---|---|---|
| Lệnh publish không ném exception ngay | Client đã gọi API gửi | Broker có chắc đã nhận và lưu message chưa? |
| Publisher confirm ACK | Broker đã xử lý publish theo semantics tương ứng | Message có đến đúng **queue nghiệp vụ** và consumer xử lý chưa? |
| Không có `basic.return` khi `mandatory=true` | Cuối routing có thể đã có queue nhận, bao gồm queue qua AE | Message có đi theo tuyến nghiệp vụ dự kiến không? |
| Message xuất hiện trong queue parking | Fallback đã bắt message chưa có tuyến | Lỗi routing đã sửa chưa và replay đã an toàn chưa? |
| Consumer nghiệp vụ ACK | Consumer xác nhận delivery theo chế độ ack | Side effect có thật sự idempotent/nhất quán không nếu code sai? |

Để đạt độ tin cậy end-to-end, ứng dụng vẫn cần publisher confirm, theo dõi return, lưu sự kiện/outbox khi phù hợp, consumer acknowledgement, idempotency và truy vết correlation ID.

## 10. Xử lý queue parking và quyết định replay

Queue parking là một **cơ chế giữ lại thông điệp** để tìm nguyên nhân. Nếu chỉ tăng số lượng message mà không có người/ứng dụng xử lý, AE chỉ biến silent loss thành backlog khó quản lý.

Một quy trình triage đề xuất:

1. **Phát hiện:** metric parking queue Ready tăng hoặc tuổi message vượt ngưỡng.
2. **Nhóm lỗi:** phân loại theo exchange nguồn, routing key, message type/version, producer, thời điểm bắt đầu.
3. **Xác định nguyên nhân:** producer sai routing key, binding chưa triển khai, queue bị xóa, hợp đồng event thay đổi hoặc sự kiện không nên xuất bản.
4. **Khắc phục topology/producer:** kiểm tra schema/routing trên môi trường thử trước khi áp dụng.
5. **Quyết định replay:** với message cần xử lý nghiệp vụ, phát lại có kiểm soát vào **exchange/routing key đúng**. Không tự động replay mọi message mà chưa có xác minh.
6. **Theo dõi kết quả:** publisher confirm, returns, message ID, queue đích, ACK và tác động nghiệp vụ.
7. **Dọn dữ liệu sau xử lý:** chỉ purge/archive parking message theo chính sách retention và kiểm toán.

### 10.1. Nguy cơ khi replay

Message trong parking queue có thể đã tồn tại lâu; trong thời gian đó:

- Trạng thái đơn hàng đã thay đổi hoặc giao dịch đã bị hủy.
- Cùng một event đã được xử lý theo tuyến khác rồi.
- Producer đã phát lại event với routing key mới.
- Schema version cũ không còn được consumer mới hỗ trợ.
- Replay cùng lúc quá nhiều message gây tải đột biến ở consumer/database.

Vì vậy, replay cần **idempotency theo eventId**, kiểm tra trạng thái hiện tại và giới hạn tốc độ. Với event có yêu cầu thứ tự, phải xem xét ordering theo `orderId` hoặc aggregate key. Không có bảo đảm “replay từ AE luôn đúng thứ tự ban đầu”.

### 10.2. Bổ sung nguồn thông tin để điều tra

Vì AE không tự thêm `x-death` hay một “reason header” bắt buộc, nên publisher nên cung cấp các metadata hợp lệ:

```json
{
  "eventId": "4a2bc50c-d79f-42bc-99fa-270f9b26996d",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T04:30:00Z",
  "orderId": "ORD-1001"
}
```

Properties có thể gồm `messageId`, `correlationId`, `type` và `contentType`. Consumer parking hoặc hệ thống quan sát ghi lại **exchange/routing key khi nhận**, thông tin producer và thời điểm để tìm nguồn gốc; nếu message đi qua exchange graph phức tạp, cần kiểm tra xem metadata nào thực sự có sẵn ở delivery, đừng suy rằng mọi exchange đã đi qua đều được broker lưu thành một lịch sử đầy đủ.

Không log trọn payload chứa email, số điện thoại hoặc secret; DLQ/parking queue cần ACL và retention phù hợp.

## 11. Giới hạn tải, độ bền và vận hành

### 11.1. Parking queue vẫn có giới hạn

Nếu mỗi phút có 1.000 message bị sai routing key và không có consumer parking, queue có thể tăng thêm khoảng **60.000 message/giờ**. Với payload trung bình 2 KiB, chỉ phần body đã khoảng **117 MiB/giờ** (không tính metadata, replication, log và overhead).

```text
1.000 messages/min × 60 min = 60.000 messages
60.000 × 2 KiB ≈ 117 MiB body/giờ
```

AE không tự giới hạn tốc độ, không tự xóa backlog cũ và không biến broker thành bộ lưu trữ vô hạn. Cần dự tính:

- Message ingress/egress của parking queue, lượng Ready/Unacked, tuổi message và dung lượng đĩa.
- Queue type, durability, persistent delivery mode và publisher confirm.
- Queue length/byte limit, TTL, overflow policy, disk alarm và flow control.
- Số consumer/worker triage, chính sách backoff và giới hạn tốc độ replay.
- Khả năng cảnh báo khi parking queue tăng bất thường sau release mới.

Nếu cần độ bền cao, cân nhắc **quorum queue** cho parking theo yêu cầu nghiệp vụ và khả năng vận hành; quorum queue có chi phí replication và resource riêng. **Không đánh đồng “AE đã route” với “đã lưu bền sau sự cố node”**.

### 11.2. Cẩn trọng với mất dữ liệu khi đích AE lỗi

Các trường hợp cần diễn tập:

| Sự cố | Ảnh hưởng có thể xảy ra | Cần theo dõi |
|---|---|---|
| AE không tồn tại | Fallback không thực hiện được, broker cảnh báo; message có thể mất/return tùy cấu hình | Broker logs, returns, routing metrics |
| AE tồn tại nhưng không có queue/binding đích | Message vẫn không có tuyến sau fallback | Mandatory returns, queue topology |
| Parking queue đầy hoặc áp dụng overflow/TTL | Message có thể không được giữ như mong đợi | Queue limits, dead-letter policy, confirms/nacks |
| Publisher mất kết nối trước confirm | Trạng thái publish không chắc chắn | Outbox, retry an toàn, eventId |
| Consumer parking xử lý sai rồi ACK | Mất bằng chứng trước khi triage | Bảo trì consumer, ACK sau khi lưu kết quả |
| Thay policy nhưng exchange có client argument AE | Policy không điều khiển AE như mong đợi | Exchange arguments, policy effective state |
| Topology được ứng dụng tự declare lại | Binding/argument có thể tái xuất hiện hoặc lỗi mismatch | RabbitAdmin, client startup logs |

Để tránh mất thông tin khi AE không hoạt động, publisher **vẫn nên bật mandatory returns và confirms** khi yêu cầu sản phẩm cần phát hiện trường hợp message không đến queue nào. Nếu dùng AE kiểu fanout và một queue, việc xác nhận đã vào parking cần kết hợp quan sát queue và kết quả publish.

### 11.3. Bảo mật

AE không vượt qua quy tắc vhost hoặc permission của RabbitMQ. Khi thiết kế, cần:

- Đặt exchange chính và AE đúng vhost, phân quyền declare/publish/bind riêng.
- Hạn chế quyền đọc parking queue; message có thể chứa nội dung từ nhiều publisher/loại sự kiện.
- Dùng TLS khi có kết nối qua mạng không tin cậy; không hard-code credential production.
- Tránh dùng một catch-all parking queue không có quota với dữ liệu có thể do bên không tin cậy gửi vào.
- Gắn tên rõ cho policy và tránh regex quá rộng, ví dụ `.*` áp dụng AE cho mọi exchange.

## 12. Phân tích lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Message sai key không xuất hiện trong parking queue | Chưa gắn AE, AE sai tên, không có binding từ AE đến queue, khác vhost | Kiểm tra exchange arguments/policies, binding và vhost |
| Message sai key vẫn vào queue nghiệp vụ | Primary exchange có binding wildcard hoặc binding khác match key | Kiểm tra toàn bộ graph binding trước khi suy rằng message unroutable |
| Publisher không thấy `basic.return` | **AE đã route thành công** hoặc publisher không bật mandatory/callback | Kiểm tra parking queue; bật returns và mandatory nếu cần |
| Publisher confirm ACK nhưng business consumer không nhận | AE đã route vào parking hoặc chưa có consumer | Kiểm tra queue đích và trạng thái consumers/Ready |
| Publish vào exchange sai tên làm channel đóng | Exchange không tồn tại (`404 NOT_FOUND`) | Sửa tên/khai báo topology, tạo channel mới sau lỗi |
| Exchange declare gặp `406 PRECONDITION_FAILED` | Exchange đã tồn tại với type/durable/arguments không tương thích | Kiểm tra topology cũ, không tự xóa để sửa trên môi trường thật |
| Đổi policy mà AE không thay | Có argument `alternate-exchange` do client cung cấp ưu tiên hơn policy | Kiểm tra exchange arguments và cách khai báo ứng dụng |
| Parking queue tăng rất nhanh | Producer gửi sai key hàng loạt, binding bị mất hoặc release mismatch | Cảnh báo, xác định producer/version, sửa topology, điều tiết tải |
| Parking queue Ready vẫn 0 khi có message | Consumer parking đang nhận/ACK nhanh | Dừng consumer trong lab để đo, hoặc theo dõi deliver/ack rates |
| Message từ parking được replay nhiều lần | Không có idempotency hoặc workflow replay thiếu kiểm soát | Dùng `eventId`, log trạng thái, giới hạn replay |

Với command-line, có thể dùng các lệnh **chỉ đọc** trên broker lab:

```bash
rabbitmqctl list_exchanges -p / name type
rabbitmqctl list_bindings -p /
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
rabbitmqctl list_policies -p /
```

Khi chạy trong Docker, dùng `docker exec rabbitmq-ae-lab rabbitmqctl ...` (đổi tên container theo thực tế). Các metrics trong Management UI hoặc Prometheus cũng cần đối chiếu với logs ứng dụng, vì một message đã vào parking có thể không được tính là “unroutable dropped/returned”.

## 13. Bài thực hành tổng hợp

**Bối cảnh:** một hệ thống ban đầu chỉ hiểu `order.created`. Sau khi producer triển khai `order.refunded`, binding chưa có; nhóm vận hành muốn nhìn thấy thông điệp mới và tránh mất dấu trong thời gian triển khai.

### Nhiệm vụ A — Dựng topology và dự đoán kết quả

1. Tạo `lab.orders.events` kiểu direct.
2. Tạo `lab.orders.created` và bind `order.created`.
3. Tạo `lab.orders.unrouted` kiểu fanout và `lab.orders.parking`.
4. Bind parking queue vào AE.
5. Gắn AE bằng policy hoặc argument. **Không gắn cả hai cách nếu muốn dễ quan sát hiệu lực.**
6. Publish `order.created`, `order.refunded`, `order.typ0` với `mandatory=true`.

**Bảng tự điền:**

| Routing key | Queue nghiệp vụ | Parking queue | Return callback |
|---|---|---|---|
| `order.created` | ... | ... | ... |
| `order.refunded` | ... | ... | ... |
| `order.typ0` | ... | ... | ... |

Kỳ vọng: chỉ `order.created` vào queue nghiệp vụ; hai key còn lại vào parking nếu AE hoạt động, **không return**.

### Nhiệm vụ B — Kiểm tra mandatory return khi AE không có binding

Trong **lab riêng**, tạm gỡ binding AE → parking queue, publish một message không có key phù hợp. Ghi lại `basic.return`, publisher confirm và broker log. Khôi phục binding sau thí nghiệm. Giải thích tại sao confirm dương vẫn có thể xuất hiện dù không queue nào nhận message.

### Nhiệm vụ C — Chứng minh AE khác DLX

1. Cho message với key hợp lệ vào `lab.orders.created`.
2. Tạo consumer rồi reject message với `requeue=false`.
3. Quan sát message **không tự chuyển vào AE**; nếu queue chính chưa có DLX, message không có nơi dead-letter.
4. Cấu hình một DLX và queue lỗi riêng trong lab, lặp lại thử nghiệm để so sánh.
5. Trình bày sơ đồ hai nhánh: lỗi routing từ exchange và lỗi xử lý từ queue.

### Nhiệm vụ D — Đổi policy không cần redeploy publisher

1. Trong lab **dùng policy**, tạo thêm AE khác `lab.orders.unrouted.v2` và queue parking mới, có binding hợp lệ.
2. Đổi policy của exchange chính sang AE mới.
3. Publish message sai routing key và kiểm tra queue parking nhận.
4. Nếu thay policy mà message vẫn đi vào queue cũ, kiểm tra exchange chính có argument `alternate-exchange` lấn át policy không.
5. Ghi lại thời điểm thay policy và thử một message mới để xác nhận cấu hình có hiệu lực.

### Nhiệm vụ E — Tính tải và thiết kế cảnh báo

Giả sử tỉ lệ sai routing tăng từ 5 message/phút lên 500 message/phút sau một lần release. Hãy chọn cảnh báo cho:

- Số message trong parking queue và độ tuổi message cũ nhất.
- Tốc độ publish với routing key mới.
- Tỉ lệ xử lý thành công sau replay và số message replay trùng.
- Disk/memory alarms và độ trễ publisher confirms.
- Mục tiêu thời gian xử lý lỗi routing (ví dụ 15 phút cho event quan trọng), được công bố theo SLA lab giả định.

Không chọn ngưỡng cứng từ ví dụ nếu chưa đo tải thật.

## 14. Câu hỏi tự kiểm tra

1. Khi nào RabbitMQ dùng AE của một exchange?
2. Consumer ngừng hoạt động có đủ để kích hoạt AE không? Vì sao?
3. `mandatory=true` có tạo `basic.return` khi AE fanout đã đưa message vào parking queue không?
4. Vì sao publisher confirm ACK không đồng nghĩa message tới queue nghiệp vụ?
5. AE có thay được DLX khi consumer reject `requeue=false` không?
6. Vì sao cần lựa chọn policy thay vì hard-code AE khi muốn đổi topology linh hoạt?
7. RabbitMQ ưu tiên policy hay client argument nếu cả hai cấu hình AE?
8. Có thể gắn alternate exchange cho default exchange `""` không?
9. Nếu AE kiểu direct không có binding khớp, kết quả ra sao?
10. Nếu publish vào exchange **không tồn tại**, AE của một exchange khác có xử lý message không?
11. Khi nào nên dùng queue parking riêng cho routing lỗi thay vì binding `#` ở exchange chính?
12. Những bước nào bảo đảm replay từ parking queue không làm tăng tác động nghiệp vụ trùng lặp?

**Gợi ý:** tư duy theo hai mốc: **route lúc publish** và **xử lý sau khi message đã vào queue**. AE chủ yếu liên quan mốc thứ nhất.

## 15. Checklist khi dùng AE trong hệ thống thật

- [ ] Exchange chính là exchange tự đặt tên (không phải default exchange).
- [ ] AE tồn tại, đúng vhost và có queue/binding đích hợp lệ.
- [ ] Đã chọn loại AE (fanout/direct/topic) theo ý nghĩa fallback.
- [ ] Policy được giới hạn theo tên exchange; không bị client argument lấn át ngoài ý muốn.
- [ ] Publisher có confirm và returns/mandatory khi cần phát hiện no-route cuối cùng.
- [ ] Đã kiểm thử ba ca: route chính thành công, route chính lỗi nhưng AE thành công, cả hai không route.
- [ ] Đã chứng minh không có consumer **không** tự động chuyển message sang AE.
- [ ] Đã phân biệt queue parking của AE với DLQ của consumer.
- [ ] Queue parking có cấu hình độ bền, quota/retention, cảnh báo và quyền truy cập phù hợp.
- [ ] Có runbook triage/replay, giữ eventId và idempotency.
- [ ] Đã đo queue Ready/Unacked, tỷ lệ routing fallback, publisher confirms và resource alarms.
- [ ] Không log nguyên payload nhạy cảm hoặc để parking queue trở thành điểm tập trung dữ liệu không kiểm soát.

## 16. Tổng kết và tài liệu tham khảo

**Những điều cần nhớ:**

- **Alternate exchange là tuyến dự phòng ở tầng exchange** khi message không được định tuyến đến bất kỳ queue nào qua exchange chính.
- **AE route thành công được tính là đã route**, kể cả khi publisher bật `mandatory=true`; vì vậy publisher không nhận `basic.return` trong trường hợp message được giữ ở parking queue.
- **Publisher confirm, mandatory return, AE và DLX giải quyết những câu hỏi khác nhau**. Sử dụng kết hợp đúng cách giúp phát hiện lỗi topology và duy trì dữ liệu để xử lý tiếp.
- **Policy là cách quản trị AE được RabbitMQ khuyến nghị**. Client argument `alternate-exchange` có thể ghi đè lựa chọn của policy.
- **Queue parking cần được vận hành như một nguồn dữ liệu thật**: có bảo mật, giới hạn tài nguyên, giám sát, phân loại và replay an toàn.

Tài liệu chính thức nên đối chiếu theo phiên bản broker/framework đang sử dụng:

1. [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae): cơ chế AE, policy, client argument, chain và mandatory.
2. [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange, binding, default exchange và optional arguments.
3. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): unroutable message, publisher return, confirm và flow control.
4. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm/ACK và thứ tự basic.return trước confirm khi no-route.
5. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): khác biệt với AE và các nguyên nhân dead-letter.
6. [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): cách định nghĩa, ưu tiên và quản lý broker policies.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): lập trình AMQP 0.9.1, publisher confirms và returns.
8. [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `ExchangeBuilder.alternate(...)` và khai báo topology.
9. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms và returns callback.

Hiểu alternate exchange giúp phát hiện message **không có tuyến** ngay từ lớp routing, trong khi các bài tiếp theo về publisher confirm, consumer acknowledgement, retry, dead-letter và quorum queue sẽ bổ sung độ tin cậy cho toàn bộ vòng đời thông điệp.
