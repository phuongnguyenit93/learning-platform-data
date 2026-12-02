# Chọn loại exchange theo yêu cầu nghiệp vụ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt nhiệm vụ của **exchange**, **queue**, **binding**, **routing key** và **message body** trong RabbitMQ.
- Chọn đúng giữa **direct**, **topic**, **fanout** và **headers exchange** dựa trên cách các nhóm consumer cần nhận thông điệp.
- Giải thích **default exchange** và lý do nó thuận tiện cho hàng đợi đơn giản nhưng ít phù hợp với topology tích hợp phức tạp.
- Thiết kế trường hợp một công việc do một worker xử lý, nhiều hệ thống cùng nhận sự kiện, định tuyến phân cấp và định tuyến bằng metadata.
- Khai báo, thử nghiệm topology bằng RabbitMQ Java Client hoặc Spring AMQP; phát hiện tình huống **unroutable** và tránh các lỗi thiết kế thường gặp.

## 1. Bắt đầu từ câu hỏi nghiệp vụ, không từ tên exchange

Giả sử nền tảng thương mại điện tử có Order Service, Billing Service, Notification Service và Analytics Service. Một lần tạo đơn hàng có thể phát sinh nhiều việc:

- Billing Service cần biết đơn mới để lập hóa đơn.
- Notification Service muốn nhận tất cả thay đổi trạng thái đơn hàng.
- Analytics Service cần thu thập nhiều loại sự kiện kinh doanh.
- Một nhóm worker chỉ cần chia nhau xử lý các yêu cầu tạo báo cáo.

Các nhóm có **quy tắc phân phối khác nhau**. Nếu chỉ chọn exchange theo thói quen, chúng ta dễ tạo topology khiến consumer không nhận đủ sự kiện, nhận quá nhiều sự kiện hoặc xử lý trùng nghiệp vụ.

RabbitMQ giải quyết phần **định tuyến thông điệp** bằng exchange. Từ yêu cầu “ai cần nhận thông điệp nào”, hãy xác định quy tắc trước, sau đó mới chọn loại exchange.

**Nguyên tắc nền tảng:** publisher gửi thông điệp tới **exchange** kèm **routing key** và **properties/headers**; broker dựa trên exchange và **binding** để chuyển thông điệp vào **queue**; consumer lấy thông điệp từ queue.

```mermaid
flowchart LR
    P["Publisher<br/>Order Service"] -->|"publish + routing key + headers"| E{"Exchange"}
    E -->|"binding A"| Q1[("Queue Billing")]
    E -->|"binding B"| Q2[("Queue Notification")]
    E -->|"binding C"| Q3[("Queue Analytics")]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Notification consumer"]
    Q3 --> C3["Analytics consumer"]
```

Exchange không trực tiếp chạy logic nghiệp vụ, không parse body JSON để hiểu `orderId`, và không giữ công việc chờ consumer theo cách một queue làm. **Loại exchange quyết định cách chọn queue; loại queue và các chính sách khác quyết định cách lưu/phân phối message trong queue.**

### 1.1. Những phần thường bị nhầm

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Exchange** | Dùng quy tắc nào để tìm queue nhận thông điệp? | `direct`, `topic`, `fanout`, `headers` |
| **Routing key** | Publisher gắn nhãn định tuyến gì? | `invoice.issue`, `commerce.order.created.v1` |
| **Binding key/arguments** | Queue đăng ký nhận loại message nào? | `invoice.issue`, `commerce.order.*.v1`, `x-match=all` |
| **Queue** | Message nằm ở đâu để được xử lý? | `lab.choose.invoice-jobs` |
| **Message body** | Dữ liệu nghiệp vụ nào được chuyển? | JSON UTF-8 chứa `eventId` và `orderId` |
| **Consumer** | Ai thực hiện nghiệp vụ sau khi nhận? | Billing worker, Notification worker |

**Một exchange có thể kết nối với nhiều queue.** Một queue cũng có thể có nhiều binding với cùng hoặc khác exchange. Khi nhiều binding cùng khớp vào **cùng một queue**, RabbitMQ không tự đưa nhiều bản sao của **một lần publish** vào queue đó chỉ vì có nhiều binding khớp; nhưng message vẫn có thể bị gửi lại hoặc redeliver do những cơ chế khác.

**Một queue có nhiều consumer** thường là mô hình *competing consumers*: các instance chia nhau nhận message. Nếu muốn hai nhóm nghiệp vụ khác nhau đều nhận một sự kiện, hãy tạo **queue riêng cho từng nhóm** thay vì cho hai nhóm tiêu thụ cạnh tranh trên cùng queue.

## 2. Bốn loại exchange cần biết

| Loại | Dựa vào đâu để định tuyến? | Khi chọn | Điểm phải chú ý |
|---|---|---|---|
| **Direct** | Routing key khớp **chính xác** binding key | Phân loại lệnh, lựa chọn queue theo tên công việc cụ thể | Nhiều queue có cùng binding key đều có thể nhận |
| **Topic** | Routing key phân thành từ; binding hỗ trợ `*` và `#` | Sự kiện theo miền/thực thể/hành động/version | Pattern quá rộng có thể đưa dữ liệu mới tới consumer cũ |
| **Fanout** | Đưa vào mọi queue được binding, **không xét routing key** | Phát thông báo chung cho mọi nhóm đăng ký | Một bản sao ở mỗi queue; tốn thêm tài nguyên khi số nhóm tăng |
| **Headers** | So khớp **AMQP message headers** với binding arguments | Quyết định theo nhiều thuộc tính metadata | Khó quan sát hơn routing key; phải thống nhất kiểu và tên header |

Ngoài bốn loại thường dùng, RabbitMQ có **default exchange** tên rỗng (`""`), thuộc cơ chế direct đặc biệt để gửi theo tên queue. Những exchange bổ sung do plugin cung cấp có thể tồn tại, nhưng không nên coi chúng là built-in mặc định.

## 3. Direct exchange: định tuyến bằng nhãn chính xác

Giả sử một command `invoice.issue` phải đến queue xử lý hóa đơn, còn `report.generate` đến queue xử lý báo cáo.

```mermaid
flowchart LR
    P["Publisher"] -->|"invoice.issue"| D{"Direct exchange"}
    D -->|"binding: invoice.issue"| I[("invoice-jobs")]
    D -->|"binding: report.generate"| R[("report-jobs")]
    I --> W1["Invoice workers"]
    R --> W2["Report workers"]
```

**Quy tắc:** routing key của publisher bằng binding key thì binding khớp. Dấu chấm trong `invoice.issue` chỉ là ký tự thường đối với direct exchange; `*` và `#` **không có ý nghĩa wildcard** tại đây.

### Ví dụ

| Publisher gửi routing key | Queue bind `invoice.issue` | Queue bind `report.generate` |
|---|:---:|:---:|
| `invoice.issue` | Có | Không |
| `report.generate` | Không | Có |
| `invoice.cancel` | Không | Không |
| `invoice.*` | Không | Không |

**Direct không có nghĩa “mỗi message chỉ vào một queue”.** Nếu hai queue cùng bind bằng `invoice.issue`, cả hai có thể nhận message cùng key. Nếu yêu cầu mỗi công việc được một worker xử lý, cần sử dụng **một queue với nhiều worker cạnh tranh**; đây là quyết định về queue/consumer, không phải một bảo đảm của direct exchange.

**Chọn direct khi:**

- Danh sách lệnh/đích phân phối có tên rõ và ít biến thể.
- Cần tách các loại tác vụ, ví dụ `invoice.issue` và `report.generate`.
- Không cần chọn cả một họ sự kiện theo nhiều cấp.

Không nên chọn direct rồi kỳ vọng binding `commerce.order.*` tự khớp mọi sự kiện order: direct chỉ so sánh **chuỗi chính xác**.

## 4. Topic exchange: chọn một nhóm sự kiện theo cấu trúc key

Khi ứng dụng có hàng chục sự kiện như `commerce.order.created.v1`, `commerce.order.paid.v1`, `commerce.payment.failed.v1`, một direct binding riêng cho từng event có thể khó bảo trì.

**Topic exchange** phân routing key thành các từ ngăn bởi dấu `.` rồi so khớp với binding:

- `*`: khớp **đúng một** từ.
- `#`: khớp **không hoặc nhiều** từ.

Ví dụ chọn quy ước:

```text
<domain>.<entity>.<event>.<schemaVersion>
commerce.order.created.v1
commerce.order.paid.v1
commerce.payment.failed.v1
```

Quy ước bốn thành phần là **thỏa thuận giữa các đội**. RabbitMQ không bắt buộc tên theo mẫu này; lợi ích là các binding trở nên dễ đọc và dễ dự đoán.

| Binding pattern | `commerce.order.created.v1` | `commerce.order.paid.v1` | `commerce.payment.failed.v1` | `commerce.order.created.v2` |
|---|:---:|:---:|:---:|:---:|
| `commerce.order.created.v1` | ✓ | – | – | – |
| `commerce.order.*.v1` | ✓ | ✓ | – | – |
| `commerce.*.failed.v1` | – | – | ✓ | – |
| `commerce.#` | ✓ | ✓ | ✓ | ✓ |
| `commerce.order.#` | ✓ | ✓ | – | ✓ |

### Dễ nhầm với wildcard

Binding `commerce.order.*.v1` **không khớp** `commerce.order.fulfillment.shipped.v1` vì routing key sau có **năm** thành phần. Binding `commerce.order.#` khớp cả `commerce.order` vì `#` có thể khớp **0 thành phần**.

```text
Binding                   Routing key                          Khớp?
commerce.order.*.v1       commerce.order.created.v1            Có
commerce.order.*.v1       commerce.order.created.fast.v1       Không
commerce.order.#          commerce.order                       Có
commerce.order.#          commerce.order.created.fast.v1       Có
```

### Khi nào nên chọn topic?

- Một hệ thống có nhiều loại sự kiện chia theo miền, thực thể, hành động hoặc phiên bản hợp đồng.
- Các consumer muốn nhận **một nhóm** thay vì phải đăng ký từng sự kiện.
- Cần thêm sự kiện mới mà không phải sửa mọi binding của các consumer có khả năng xử lý nhóm đó.

### Đánh đổi của topic

Binding quá rộng như `commerce.#` hoặc `#` có thể đưa sự kiện **khác schema** tới consumer không hỗ trợ, khiến queue tích backlog hoặc retry lỗi vô hạn. Đặc biệt, `commerce.order.created.*` sẽ nhận cả `v1`, `v2` dù consumer cũ có thể chỉ hiểu V1.

**Đặt binding theo đúng khả năng xử lý**. Nếu phát sinh thay đổi schema phá vỡ, nâng consumer trước hoặc tách routing/queue theo version; không mở rộng wildcard chỉ để “nhận được message”.

## 5. Fanout exchange: một sự kiện gửi đến mọi nhóm đã đăng ký

Giả sử khi cần bảo trì hệ thống, một thông báo `maintenance.started` phải được phát cho nhóm logging, monitoring và notification. Các nhóm này cần biết cùng thông báo nhưng không cần phân loại theo routing key.

```mermaid
flowchart LR
    P["Publisher"] --> F{"Fanout exchange"}
    F --> LOG[("Queue logging")]
    F --> MON[("Queue monitoring")]
    F --> NOTI[("Queue notification")]
    LOG --> L["Logging service"]
    MON --> M["Monitoring service"]
    NOTI --> N["Notification service"]
```

**Fanout bỏ qua routing key** và định tuyến vào tất cả queue được binding với exchange. Nhiều người gọi đây là “broadcast”, nhưng cần hiểu đúng: RabbitMQ **broadcast tới các queue**, không phát trực tiếp cho mọi instance consumer trên cùng một queue.

### Ví dụ hai trường hợp rất khác nhau

| Thiết kế | Kết quả |
|---|---|
| Một fanout exchange bind **ba queue** riêng, mỗi nhóm một queue | Ba nhóm có thể nhận độc lập cùng một lần publish |
| Một fanout exchange bind **một queue** có ba instance consumer | Thông điệp thường được giao cho một trong các instance đang cạnh tranh |

**Chọn fanout khi:**

- Mọi nhóm đăng ký đều cần một bản sao, không cần phân lọc theo routing key.
- Muốn thêm consumer group chỉ bằng cách tạo queue và binding mới.
- Sự kiện cần phát cho nhiều chức năng độc lập mà nội dung/mục đích cùng một loại.

**Không chọn fanout nếu chỉ một vài nhóm được nhận từng loại sự kiện.** Khi đó mọi queue sẽ nhận tất cả và phải lọc tại consumer, tăng traffic, dung lượng queue và nguy cơ xử lý nhầm.

## 6. Headers exchange: định tuyến bằng thuộc tính metadata

Một số quyết định định tuyến dựa trên **nhiều đặc tính** của message thay vì một đường dẫn phân cấp.

Ví dụ hệ thống tiếp nhận dữ liệu cần gửi tới một queue khi:

- `format=json`, và
- `priority=high`.

Với **headers exchange**, binding mang các key/value của header và thuộc tính `x-match`:

| Binding argument | Giá trị | Ý nghĩa |
|---|---|---|
| `x-match` | `all` | Tất cả điều kiện header phải khớp |
| `format` | `json` | Header của message cần có `format=json` |
| `priority` | `high` | Header của message cần có `priority=high` |

```mermaid
flowchart LR
    P["Publisher<br/>headers: format=json, priority=high"] --> H{"Headers exchange"}
    H -->|"x-match=all<br/>format=json<br/>priority=high"| Q[("Queue priority-json")]
    Q --> C["Priority consumer"]
```

Với `x-match=all`, message có `format=json` nhưng `priority=low` sẽ không khớp. Với `x-match=any` và cùng hai điều kiện, message có **ít nhất một** điều kiện khớp có thể được định tuyến. `x-match` là tham số của **binding**, không phải một trường mà publisher cần gửi trong mỗi message.

### Headers phù hợp khi nào?

- Nhóm tiêu chí định tuyến là **nhiều thuộc tính độc lập**, khó biểu diễn bằng một cấu trúc routing key duy nhất.
- Đội ngũ đã thống nhất tên, kiểu và tập giá trị header.
- Có nhu cầu định tuyến dựa trên metadata mà không muốn ghép quá nhiều trường biến động vào routing key.

### Cân nhắc trước khi chọn

- Headers exchange khó đọc topology hơn topic trong nhiều trường hợp; người vận hành phải xem binding arguments, không chỉ đọc một pattern.
- Giá trị header cần **khớp đúng kiểu dữ liệu**, ví dụ chuỗi `"1"` khác số nguyên `1` ở những cách so khớp tương ứng.
- Với một số kiểu metadata, việc đưa vào routing key theo quy ước `domain.entity.event.version` vẫn đơn giản và dễ kiểm thử hơn.
- Header `priority=high` trong ví dụ là metadata **do ứng dụng đặt**, không có nghĩa RabbitMQ tự bật tính năng priority queue; đây là hai cơ chế khác nhau.
- Không đặt token, mật khẩu hoặc dữ liệu cá nhân nhạy cảm vào header chỉ vì nó không nằm trong body.

Nếu có thể biểu diễn yêu cầu bằng routing key ổn định và một vài wildcard, **topic thường dễ theo dõi hơn**; dùng headers khi tiêu chí thực sự mang bản chất đa thuộc tính.

## 7. Default exchange: đường đi ngắn cho một queue đã biết

AMQP 0-9-1 có một **default exchange**, tên là chuỗi rỗng `""`. Đây là một direct exchange đặc biệt; khi khai báo queue, RabbitMQ tự tạo binding từ default exchange đến queue đó, với routing key là **chính tên queue**.

Ví dụ:

```java
channel.queueDeclare("lab.choose.jobs", true, false, false, null);
channel.basicPublish(
        "",                                // Default exchange
        "lab.choose.jobs",                 // Routing key = tên queue
        null,
        "job-123".getBytes(java.nio.charset.StandardCharsets.UTF_8));
```

Sử dụng khi producer biết chính xác queue cần gửi và ứng dụng/lab nhỏ chưa cần topology định tuyến độc lập. Tuy nhiên, producer lúc này **phụ thuộc vào tên queue**, nên việc đổi queue hoặc thêm nhóm nhận độc lập dễ làm tăng coupling.

Trong hệ thống tích hợp nhiều dịch vụ, exchange **được đặt tên** thường phù hợp hơn: publisher gửi sự kiện theo **hợp đồng nghiệp vụ**, consumer và người vận hành quyết định queue/binding.

**Lưu ý:** default exchange là cơ chế đặc biệt; không nên coi nó như một direct exchange tự tạo có thể thêm binding tùy ý. Nếu cần nhiều routing key/queue, hãy khai báo exchange riêng.

## 8. Chọn exchange theo yêu cầu: bảng quyết định

| Câu hỏi nghiệp vụ | Lựa chọn khởi đầu | Giải thích |
|---|---|---|
| Mỗi command được đưa đến **một loại queue cụ thể** theo nhãn chính xác? | **Direct** | Dễ thấy mapping routing key → queue |
| Nhiều worker chia nhau làm các job của **một queue**? | **Direct hoặc default exchange** | Việc chia tải do queue/consumer đảm nhiệm, không do loại exchange |
| Một sự kiện có tên phân cấp và mỗi consumer chỉ cần **một tập con**? | **Topic** | Binding wildcard chọn nhóm theo cấu trúc key |
| Mọi nhóm đã đăng ký đều cần **bản sao** mọi sự kiện đến exchange? | **Fanout** | Gửi đến mọi queue được binding |
| Quyết định định tuyến dựa trên **nhiều header độc lập**? | **Headers** | Dùng `x-match=all/any` và cặp key/value |
| Producer chỉ biết **tên một queue** trong lab đơn giản? | **Default exchange** | Publish bằng tên queue làm routing key |
| Cần đọc lại lịch sử sự kiện sau nhiều ngày? | **Không thể quyết định chỉ bằng exchange** | Xem RabbitMQ Streams/retention và mô hình consumer offset |
| Cần chịu lỗi node và bảo vệ message bền vững? | **Không thể quyết định chỉ bằng exchange** | Xem queue type, durability, quorum queue, publisher confirms |

### Sơ đồ lựa chọn

```mermaid
flowchart TD
    A["Bắt đầu từ yêu cầu phân phối"] --> B{"Mọi queue đăng ký đều nhận?"}
    B -->|Có| F["Fanout"]
    B -->|Không| C{"Cần chọn theo nhiều header?"}
    C -->|Có| H["Headers"]
    C -->|Không| D{"Có phân cấp nhóm sự kiện / wildcard?"}
    D -->|Có| T["Topic"]
    D -->|Không| E{"Gửi đúng một queue đã biết?"}
    E -->|Có, lab đơn giản| X["Default exchange"]
    E -->|Không / nhiều nhãn chính xác| R["Direct"]
```

**Đây là điểm khởi đầu để thiết kế**, không phải luật cứng. Ví dụ topic với binding chính xác có hành vi giống direct cho nhãn đó; fanout có thể được mô phỏng bằng direct/topic khi mọi queue cùng bind một key. Khi chọn, cân nhắc thêm **độ dễ quan sát**, khả năng mở rộng hợp đồng, phân quyền và chi phí vận hành.

## 9. Bốn tình huống nghiệp vụ và thiết kế đề xuất

### 9.1. Tạo hóa đơn: mỗi job chỉ cần một worker thực hiện

**Yêu cầu:** Order Service phát lệnh `invoice.issue`; hệ thống có ba instance Billing Worker để xử lý song song. Mỗi lệnh chỉ cần **một worker tại một thời điểm**.

**Thiết kế:**

```text
Publisher
  └── Direct exchange: lab.choose.commands
        └── routing key: invoice.issue
              └── Queue: lab.choose.invoice-jobs
                    ├── Billing Worker 1
                    ├── Billing Worker 2
                    └── Billing Worker 3
```

Một **queue duy nhất** giúp các worker cạnh tranh nhận job; direct exchange chọn đúng queue bằng key `invoice.issue`. Khi worker xử lý thành công, dùng acknowledgement theo chính sách. Nếu connection mất trước ack, message có thể được phát lại, do đó hệ thống **phải chống lập hóa đơn trùng** bằng mã lệnh hoặc khóa nghiệp vụ.

**Không dùng ba queue riêng** chỉ vì có ba worker, nếu mục tiêu là chia job. Ba queue nhận cùng key có thể khiến mỗi job được thực hiện ba lần ở ba nhóm.

### 9.2. Theo dõi đơn hàng: mỗi nhóm nhận một tập sự kiện

**Yêu cầu:** Billing chỉ đọc `order.created.v1`, Notification đọc mọi sự kiện Order V1, Analytics đọc mọi sự kiện miền Commerce.

**Thiết kế topic:**

| Queue | Binding |
|---|---|
| `lab.choose.billing` | `commerce.order.created.v1` |
| `lab.choose.notify` | `commerce.order.*.v1` |
| `lab.choose.analytics` | `commerce.#` |

Order Service publish `commerce.order.created.v1` đến **topic exchange** `lab.choose.events`. Cả ba queue đều nhận được lần publish này. Với `commerce.payment.failed.v1`, chỉ Analytics nhận; với `commerce.order.cancelled.v1`, Notification và Analytics nhận.

**Điểm đánh đổi:** khi Order Service phát V2, Analytics có thể nhận thêm sự kiện V2 qua `commerce.#`. Analytics phải hỗ trợ V2 hoặc có quy tắc loại bỏ có kiểm soát. Binding rộng không tự tạo khả năng tương thích schema.

### 9.3. Thông báo bảo trì: mọi bộ phận đều phải biết

**Yêu cầu:** một thông báo chung về thời điểm bảo trì phải đến audit log, monitoring và notification, không cần tách theo routing key.

**Thiết kế:** fanout exchange `lab.choose.broadcast`, mỗi nhóm một queue độc lập. Khi có nhóm mới, thêm queue/binding là đủ; publisher không cần biết danh sách nhóm.

**Điểm đánh đổi:** nếu mọi ngày publisher bắt đầu gửi hàng triệu message không liên quan, mỗi queue vẫn nhận tất cả, gây dư thừa. Khi sự kiện đa dạng và consumer chỉ cần một tập con, cân nhắc topic thay fanout.

### 9.4. Xử lý tài liệu theo thuộc tính: nhiều điều kiện đồng thời

**Yêu cầu:** chỉ chuyển tài liệu có metadata `format=json` **và** `priority=high` vào hàng đợi xử lý ưu tiên.

**Thiết kế:** headers exchange `lab.choose.headers`; binding queue `lab.choose.priority-json` với `x-match=all`, `format=json` và `priority=high`.

Nếu publisher gửi `format=json, priority=low`, message không khớp queue ưu tiên. Nếu nghiệp vụ chỉ có hai hoặc ba kiểu tài liệu cố định, một direct key như `document.json.high` cũng có thể **đơn giản hơn**. Headers chỉ mang lại lợi ích khi cần kết hợp nhiều điều kiện độc lập và điều kiện thay đổi thường xuyên.

## 10. Thực hành Java Client: so sánh bốn kiểu exchange

Ví dụ bên dưới dùng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), Java 17+, một RabbitMQ node tại `localhost:5672` và vhost `rabbitmq_lab`. User `lab_student` cần có quyền khai báo/publish trên exchange và queue mang tiền tố `lab.` như bài lab tạo tài khoản.

Đặt mật khẩu vào biến môi trường `RABBITMQ_PASSWORD`. Các tên exchange/queue trong ví dụ đều là **tên riêng** để tránh va chạm với exchange `lab.events` có thể đã được tạo là kiểu topic ở các bài khác.

### 10.1. Khai báo topology và gửi thử

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Map;

public class ExchangeChoiceLab {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // 1. Direct: một loại lệnh đi vào một work queue.
            channel.exchangeDeclare(
                    "lab.choose.commands", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    "lab.choose.invoice-jobs", true, false, false, null);
            channel.queueBind(
                    "lab.choose.invoice-jobs",
                    "lab.choose.commands", "invoice.issue");

            // 2. Topic: các consumer group nhận tập sự kiện riêng.
            channel.exchangeDeclare(
                    "lab.choose.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "lab.choose.billing", true, false, false, null);
            channel.queueDeclare(
                    "lab.choose.notify", true, false, false, null);
            channel.queueBind(
                    "lab.choose.billing",
                    "lab.choose.events", "commerce.order.created.v1");
            channel.queueBind(
                    "lab.choose.notify",
                    "lab.choose.events", "commerce.order.*.v1");

            // 3. Fanout: mỗi nhóm được binding nhận một bản sao.
            channel.exchangeDeclare(
                    "lab.choose.broadcast", BuiltinExchangeType.FANOUT, true);
            channel.queueDeclare(
                    "lab.choose.audit", true, false, false, null);
            channel.queueDeclare(
                    "lab.choose.monitor", true, false, false, null);
            channel.queueBind(
                    "lab.choose.audit", "lab.choose.broadcast", "");
            channel.queueBind(
                    "lab.choose.monitor", "lab.choose.broadcast", "");

            // 4. Headers: khớp hai metadata cùng lúc.
            channel.exchangeDeclare(
                    "lab.choose.headers", BuiltinExchangeType.HEADERS, true);
            channel.queueDeclare(
                    "lab.choose.priority-json", true, false, false, null);
            channel.queueBind(
                    "lab.choose.priority-json", "lab.choose.headers", "",
                    Map.of(
                            "x-match", "all",
                            "format", "json",
                            "priority", "high"));

            // Bắt unroutable message khi mandatory=true.
            channel.addReturnListener(
                    (code, text, exchange, key, props, body) ->
                            System.err.println(
                                    "Unroutable: " + exchange
                                    + " key=" + key + " reason=" + text));

            channel.confirmSelect();

            publish(channel, "lab.choose.commands", "invoice.issue",
                    "{\"eventId\":\"cmd-1\",\"invoiceId\":\"inv-1\"}",
                    "cmd-1", null);
            publish(channel, "lab.choose.events",
                    "commerce.order.created.v1",
                    "{\"eventId\":\"evt-1\",\"orderId\":\"ord-1\"}",
                    "evt-1", null);
            publish(channel, "lab.choose.broadcast", "",
                    "{\"eventId\":\"evt-2\",\"kind\":\"maintenance\"}",
                    "evt-2", null);
            publish(channel, "lab.choose.headers", "",
                    "{\"eventId\":\"evt-3\",\"documentId\":\"doc-1\"}",
                    "evt-3", Map.of(
                            "format", "json", "priority", "high"));

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker has confirmed the publishes");
        }
    }

    private static void publish(
            Channel channel, String exchange, String routingKey,
            String json, String messageId, Map<String, Object> headers)
            throws Exception {

        AMQP.BasicProperties.Builder builder =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .messageId(messageId)
                        .deliveryMode(2);

        if (headers != null) {
            builder.headers(headers);
        }

        channel.basicPublish(
                exchange, routingKey, true, builder.build(),
                json.getBytes(StandardCharsets.UTF_8));
    }
}
```

### 10.2. Dự đoán kết quả

Với các queue **đang rỗng** trước khi chạy và chưa có consumer hoạt động:

| Exchange được publish | Queue nhận | Số message mới |
|---|---|---:|
| `lab.choose.commands` (direct) | `lab.choose.invoice-jobs` | 1 |
| `lab.choose.events` (topic) | `lab.choose.billing`, `lab.choose.notify` | 1 ở mỗi queue |
| `lab.choose.broadcast` (fanout) | `lab.choose.audit`, `lab.choose.monitor` | 1 ở mỗi queue |
| `lab.choose.headers` (headers) | `lab.choose.priority-json` | 1 |

Nếu chương trình chạy nhiều lần, message cũ vẫn còn trong queue nên tổng số sẽ tăng; nếu consumer khác đã nhận/ack, số `ready` có thể giảm. **Publisher confirm** chỉ phản ánh xác nhận từ broker ở phạm vi publish; không đồng nghĩa consumer đã xử lý thành công.

Ví dụ bật `mandatory=true` để nhận returned message nếu không tìm được đường đến queue. Để thử, hãy publish thêm một routing key `invoice.cancel` vào `lab.choose.commands` khi chỉ có binding `invoice.issue`. Lúc này callback `addReturnListener` có thể báo không định tuyến được. Nếu exchange có alternate exchange và được định tuyến sang queue khác, kết quả return sẽ phụ thuộc topology thực tế.

**Hãy phân biệt ba tình huống:**

1. **Publish xác nhận thành công:** broker đã xác nhận thao tác publish theo cơ chế confirm.
2. **Có đường đến queue mong muốn:** cần đúng exchange/binding/routing key hoặc xử lý returned message.
3. **Nghiệp vụ được xử lý:** còn phụ thuộc consumer, acknowledgements và cơ sở dữ liệu; không suy ra từ hai tình huống trên.

### 10.3. Kiểm tra bằng RabbitMQ CLI

Nếu broker lab được chạy trong container tên `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name destination_kind routing_key arguments
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages_ready messages_unacknowledged consumers
```

Quan sát `name` và `type` của bốn exchange, binding key/arguments và lượng message ở từng queue. Với **headers exchange**, tham số binding mới là nơi mô tả `x-match=all` và các cặp metadata; routing key có thể để rỗng.

Bạn cũng có thể sử dụng RabbitMQ Management UI khi plugin `rabbitmq_management` được bật; giao diện cho phép xem exchange, queue, binding và các trường metadata của message trong giới hạn quyền tài khoản.

### 10.4. Những giới hạn của demo

Code trên minh họa **routing**, chưa triển khai consumer, retry/dead-letter, mã hóa thông điệp phức tạp hoặc phục hồi kết nối. Một hệ thống thực cần thêm idempotency, xử lý ack/confirm, kiểm soát sai schema, giới hạn tải và bảo mật. Các queue durable và message persistent là những cấu hình liên quan đến lưu trữ, nhưng không đủ để khẳng định toàn bộ luồng “không bao giờ mất message”.

Nếu một exchange cùng tên đã tồn tại nhưng khác **loại** hoặc một thuộc tính không tương thích, thao tác `exchangeDeclare` có thể thất bại với lỗi `PRECONDITION_FAILED` và channel bị đóng. **Không thể đổi loại exchange đang tồn tại chỉ bằng cách declare lại với type mới.** Hãy thiết kế exchange tên mới, cập nhật binding/publisher có kiểm soát rồi dừng sử dụng exchange cũ theo kế hoạch.

## 11. Cấu hình tương đương bằng Spring AMQP

Trong Spring Boot có dependency `spring-boot-starter-amqp`, các bean `Exchange`, `Queue` và `Binding` biểu diễn cùng topology. Ví dụ dưới khai báo direct, topic và fanout; headers có thể khai báo tương tự bằng `HeadersExchange` cùng binding arguments khi nhu cầu thực tế cần.

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ExchangeChoiceConfig {
    @Bean
    Declarables exchangeChoiceTopology() {
        DirectExchange commands =
                new DirectExchange("lab.choose.commands", true, false);
        TopicExchange events =
                new TopicExchange("lab.choose.events", true, false);
        FanoutExchange broadcast =
                new FanoutExchange("lab.choose.broadcast", true, false);

        Queue invoice =
                QueueBuilder.durable("lab.choose.invoice-jobs").build();
        Queue billing =
                QueueBuilder.durable("lab.choose.billing").build();
        Queue notify =
                QueueBuilder.durable("lab.choose.notify").build();
        Queue audit =
                QueueBuilder.durable("lab.choose.audit").build();
        Queue monitor =
                QueueBuilder.durable("lab.choose.monitor").build();

        return new Declarables(
                commands, events, broadcast,
                invoice, billing, notify, audit, monitor,
                BindingBuilder.bind(invoice)
                        .to(commands).with("invoice.issue"),
                BindingBuilder.bind(billing)
                        .to(events).with("commerce.order.created.v1"),
                BindingBuilder.bind(notify)
                        .to(events).with("commerce.order.*.v1"),
                BindingBuilder.bind(audit).to(broadcast),
                BindingBuilder.bind(monitor).to(broadcast)
        );
    }
}
```

Spring AMQP có thể sử dụng `RabbitAdmin` để khai báo các `Declarables` khi kết nối theo cấu hình framework. Nếu hệ thống chia trách nhiệm khai báo topology cho hạ tầng, ứng dụng publisher/consumer có thể chỉ cần biết đúng tên exchange/queue và được cấp quyền tương ứng.

Một publisher bằng `RabbitTemplate` và consumer minh họa:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderEventProducer {
    private final RabbitTemplate rabbitTemplate;

    OrderEventProducer(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void publishOrderCreated() {
        String json =
                "{\"eventId\":\"evt-1001\","
                + "\"orderId\":\"ord-9001\",\"schemaVersion\":1}";

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setMessageId("evt-1001");

        rabbitTemplate.send(
                "lab.choose.events", "commerce.order.created.v1",
                new Message(json.getBytes(StandardCharsets.UTF_8), props));
    }
}

@Component
class BillingEventConsumer {
    @RabbitListener(queues = "lab.choose.billing")
    public void handle(Message message) {
        // Demo: ở production cần parse/validate JSON và idempotency.
        System.out.println(
                new String(
                        message.getBody(), StandardCharsets.UTF_8));
    }
}
```

Đoạn Spring minh họa **topology và tuyến dữ liệu**. Nếu dùng `convertAndSend` với DTO, cần cấu hình MessageConverter/JSON schema phù hợp; RabbitMQ vẫn vận chuyển body dưới dạng byte.

### Cấu hình kết nối cho lab

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
```

Trên môi trường container, `localhost` là container đang chạy ứng dụng; thay bằng hostname RabbitMQ khả dụng qua network nếu broker nằm ở container khác. Không dùng tài khoản `guest` từ xa và không ghi mật khẩu thật vào cấu hình đưa lên Git.

Khi chạy nhiều instance ứng dụng, cần phân biệt **mỗi instance khai báo cùng topology** (thường có thể thực hiện nếu thuộc tính nhất quán) với việc **mỗi instance nhận toàn bộ thông điệp**: các instance đọc **cùng queue** vẫn cạnh tranh, còn nhóm có queue độc lập mới có luồng nhận riêng.

## 12. Các yếu tố vận hành không nên quyết định nhầm bằng exchange

### 12.1. Không được định tuyến: xử lý thế nào?

Một message publish đến exchange có thể **không khớp bất kỳ binding nào**. Ví dụ `lab.choose.commands` chỉ bind `invoice.issue`, nhưng publisher gửi `invoice.cancel`.

Các cách xử lý:

1. Với AMQP 0-9-1, publisher dùng cờ `mandatory=true` và xử lý **basic.return** để nhận biết message không thể đến queue theo đường định tuyến áp dụng.
2. Cấu hình **alternate exchange** khi muốn đưa message không được định tuyến sang một exchange khác, chẳng hạn để gom message cần điều tra. Đây là thuộc tính/đường xử lý của exchange, không phải một loại exchange cơ bản thứ năm.
3. Bật và xử lý **publisher confirms** để biết broker đã xác nhận thao tác publish ở ranh giới tương ứng, đồng thời phân biệt confirm với basic.return.
4. Theo dõi returned/unroutable messages, lỗi binding và các chỉ số quan sát broker.

**Publisher confirm không tự chứng minh đã có queue nghiệp vụ nhận message.** Nếu message bị trả về do không có route, broker vẫn có thể xác nhận thao tác publish theo cơ chế confirm. Nếu alternate exchange định tuyến được message, xử lý `mandatory`/return còn phụ thuộc topology đường thay thế.

### 12.2. Exchange và độ bền dữ liệu là những lớp khác nhau

| Câu hỏi | Cấu hình/thiết kế liên quan |
|---|---|
| Exchange tồn tại sau broker restart? | Thuộc tính **durable** của exchange |
| Queue có tồn tại và giữ thông điệp phù hợp sau restart/sự cố? | Queue type, durable, message persistence, replication và cơ chế broker |
| Publisher biết publish đã được broker xác nhận? | **Publisher confirms** |
| Consumer xử lý xong mới hoàn tất delivery? | **Consumer acknowledgement** |
| Consumer lỗi liên tục thì message đi đâu? | Retry có giới hạn, **dead-letter exchange/queue** |
| Message bị redeliver thì nghiệp vụ có bị lặp? | **Idempotency** tại consumer |
| Broker chịu được lỗi node như thế nào? | Quorum queues/stream replication, topology cluster, chính sách vận hành |

Ví dụ một topic exchange durable có thể định tuyến tới **queue không durable**; sự tồn tại bền vững của exchange không tự biến mọi message/queue thành dữ liệu có thể phục hồi trong tất cả kịch bản. Ngược lại, một quorum queue giúp cải thiện một số đặc tính chịu lỗi của queue nhưng không sửa được routing key sai hoặc consumer hiểu nhầm schema.

### 12.3. Tải và tài nguyên

Khi một message khớp **10 queue** khác nhau, broker cần phân phối message tới 10 queue. Nếu một nhóm consumer xử lý chậm, queue của nhóm đó có thể tích lũy backlog dù các queue khác vẫn hoạt động bình thường.

Với topic binding rộng, fanout có nhiều nhóm và headers binding nhận nhiều dữ liệu, cần theo dõi:

- Publish rate, deliver rate, consumer acknowledgement rate.
- Số message `ready`, `unacked` và độ trễ xử lý.
- Disk/RAM và cảnh báo giới hạn tài nguyên của broker.
- Retry, redelivery, dead-letter rate.
- Số connection/channel, thời gian heartbeat và sức khỏe cluster.

Khi backlog tăng, điều chỉnh số consumer, prefetch, concurrency, queue limit, backpressure và năng lực broker theo đặc tính workload. **Đổi fanout sang topic chỉ có ích nếu yêu cầu phân phối thực sự cho phép lọc bớt queue**, chứ không phải “mẹo” chữa mọi vấn đề hiệu năng.

### 12.4. Phân quyền và bảo mật

RabbitMQ hỗ trợ tài khoản, vhost và các quyền theo tài nguyên `configure`/`write`/`read`. Với topic exchange, có thể cấu hình **topic permissions** để kiểm soát thêm việc publish/consume theo routing key trong những tình huống cần hạn chế chi tiết hơn.

Lưu ý:

- User chỉ cần publish thường không cần toàn quyền khai báo/xóa queue.
- Đặt tên exchange/queue rõ ràng để phân quyền theo regex có thể kiểm soát.
- Không đưa thông tin nhạy cảm vào routing key hoặc headers vì có thể xuất hiện trong log và công cụ quản trị.
- Dùng TLS khi kết nối đi qua mạng không tin cậy; quản lý mật khẩu/secret riêng cho từng dịch vụ.
- **Tính đúng đắn của routing key và body là trách nhiệm publisher**. Broker không tự đối chiếu `commerce.order.created.v1` với `schemaVersion=1` trong JSON.

## 13. Các lỗi thiết kế thường gặp

| Triệu chứng hoặc suy luận sai | Nguyên nhân | Cách khắc phục |
|---|---|---|
| “Chọn direct là message chỉ có thể tới một queue” | Nhiều queue có thể bind cùng key | Dùng một queue với competing consumers nếu chỉ cần một worker xử lý |
| “Fanout gửi từng message tới tất cả instance” | Fanout gửi tới **queue**, không tới mọi instance trên một queue | Mỗi nhóm cần nhận độc lập thì dùng queue riêng |
| “Topic `*` khớp cả nhiều dấu chấm” | `*` chỉ khớp một thành phần | Dùng `#` khi hợp đồng cho phép nhiều thành phần |
| “`commerce.order.#` không khớp `commerce.order`” | `#` có thể khớp 0 thành phần | Kiểm tra cả mẫu key ngắn |
| “Headers exchange đọc JSON body” | Nó so khớp AMQP headers | Truyền metadata đúng vào properties/headers |
| “Header `priority=high` tự ưu tiên xử lý queue” | Chỉ là header tùy chọn của ứng dụng | Nếu cần ưu tiên ở queue, nghiên cứu cơ chế priority queue và đánh đổi riêng |
| “Dùng publisher confirm là chắc chắn message đến Billing” | Confirm và routing là hai câu hỏi khác nhau | Xử lý mandatory/return, kiểm tra binding |
| “Đã khai báo durable exchange thì message không mất” | Exchange không thay thế queue durability/confirm | Thiết kế queue type, persistence, confirms và phục hồi |
| “Đổi exchange từ direct sang topic bằng declare lại” | Thuộc tính type của exchange không tương thích | Dùng exchange mới và migration có kiểm soát |
| “Consumer mới chưa hỗ trợ V2 nhưng binding `#` vẫn ổn” | Consumer nhận schema lạ và có thể retry vô hạn | Giới hạn binding theo version, cập nhật consumer trước |
| “Đổi tên queue không ảnh hưởng publisher dùng default exchange” | Publisher phụ thuộc tên queue làm routing key | Dùng exchange có tên để giảm phụ thuộc khi mở rộng |

### 13.1. Một thay đổi topology cần migration, không chỉ sửa code

Ví dụ hệ thống bắt đầu với direct exchange `orders.events`; sau này muốn phân nhóm `commerce.order.*.v1` bằng topic. Nếu đang có exchange `orders.events` loại direct, không thể khai báo lại cùng tên dưới type topic.

Cách chuyển an toàn:

1. Tạo exchange mới, ví dụ `orders.events.topic` với type topic.
2. Tạo các binding và queue cần thiết; xác định trường hợp message cần đi song song trong giai đoạn chuyển.
3. Nâng consumer để hiểu routing/schema mới, kiểm thử riêng từng nhóm.
4. Chuyển publisher theo kế hoạch; sử dụng confirm và xử lý trường hợp không có route.
5. Theo dõi backlog, dead-letter và các producer/consumer còn dùng exchange cũ.
6. Chỉ ngừng exchange cũ khi đã xác nhận không còn luồng xử lý và phụ thuộc hoạt động.

Nếu dual-publish cùng một sự kiện sang cả hai exchange trong giai đoạn chuyển, consumer nhận cả hai đường có thể xử lý trùng; cần **eventId ổn định** và idempotency, hoặc cơ chế cô lập luồng theo nhóm.

## 14. Bài tập thực hành

### Bài 1 — Chọn exchange cho từng yêu cầu

Ghép từng yêu cầu với loại exchange phù hợp:

1. Mọi dịch vụ audit, monitoring, notification đều nhận bản sao của **một thông báo chung**.
2. Các worker chia nhau job có key chính xác `report.generate`.
3. Consumer nhận tất cả sự kiện `commerce.order.*.v1`, nhưng không nhận payment.
4. Consumer chỉ nhận message có `format=pdf` và `region=apac`, hai thuộc tính đặt ở headers.
5. Một script nhỏ gửi vào queue `lab.choose.jobs` theo đúng tên queue.

**Đáp án gợi ý:** (1) fanout; (2) direct và một queue với competing consumers; (3) topic; (4) headers với `x-match=all`; (5) default exchange.

### Bài 2 — Dự đoán queue nhận message

Với topic exchange `lab.choose.events`:

| Queue | Binding |
|---|---|
| Q1 | `commerce.order.created.v1` |
| Q2 | `commerce.order.*.v1` |
| Q3 | `commerce.#` |

Hãy dự đoán queue nhận các key `commerce.order.created.v1`, `commerce.order.paid.v2` và `commerce.payment.failed.v1`.

**Đáp án:**

- `commerce.order.created.v1` → Q1, Q2, Q3.
- `commerce.order.paid.v2` → chỉ Q3.
- `commerce.payment.failed.v1` → chỉ Q3.

Nếu thêm binding `commerce.order.#` cho Q2, Q2 bắt đầu nhận cả V2. Trước khi làm vậy, cần kiểm tra consumer Q2 có hiểu V2 hay không.

### Bài 3 — Kiểm chứng fanout và competing consumers

Tạo một fanout exchange với hai queue A và B; mỗi queue có hai instance consumer. Publish 10 message.

**Dự đoán:** mỗi queue có thể nhận 10 message được định tuyến; hai instance consumer của **cùng queue** chia nhau các delivery tùy tình trạng tải, prefetch và cơ chế ack. Không thể suy luận mỗi instance sẽ xử lý đúng 5 message trong mọi lần chạy.

### Bài 4 — Thử điều kiện headers

Tạo binding `x-match=all, format=json, priority=high`. Publish lần lượt:

- Headers `format=json, priority=high`.
- Headers `format=json, priority=low`.
- Headers `format=xml, priority=high`.
- Headers `format=json`, không có priority.

**Đáp án:** chỉ message thứ nhất khớp binding mẫu. Đổi `x-match=any` thì những message khớp **ít nhất một** điều kiện có thể đi vào queue; hãy so sánh kết quả trước/sau.

### Bài 5 — Phát hiện message không định tuyến được

Trong lab, direct exchange chỉ bind `invoice.issue`. Publish `invoice.cancel` với `mandatory=true` và đăng ký callback trả về. Quan sát returned message, publisher confirm, rồi bổ sung binding `invoice.cancel` vào một queue thử nghiệm để so sánh.

**Kết quả mong đợi:** trước khi có route, message có thể được trả về bởi `basic.return`; sau khi có binding phù hợp, exchange định tuyến vào queue. Confirm cần được hiểu riêng với câu hỏi “message tới queue nào”.

## 15. Câu hỏi ôn tập

**Câu 1.** Nhiều queue bind cùng `invoice.issue` vào direct exchange có nhận cùng một lần publish không?

**Đáp án:** Có, mỗi queue phù hợp có thể nhận message. Direct không giới hạn chỉ một queue.

**Câu 2.** Topic binding `commerce.order.*.v1` có nhận `commerce.order.fulfillment.shipped.v1` không?

**Đáp án:** Không, vì `*` chỉ khớp một từ, còn key mẫu có thêm thành phần `fulfillment`.

**Câu 3.** Fanout có cần publisher đặt routing key ý nghĩa không?

**Đáp án:** Không để quyết định định tuyến: fanout bỏ qua routing key.

**Câu 4.** Headers exchange có tự đọc và so khớp trường `currency` trong JSON body không?

**Đáp án:** Không. Nó chỉ xét các header AMQP/binding arguments đã được cấu hình, không parse body.

**Câu 5.** Đặt `schemaVersion=2` trong body có khiến RabbitMQ tự gửi đến binding `order.created.v2` không?

**Đáp án:** Không. Publisher phải phát đúng routing key; broker không tự suy luận từ JSON body.

**Câu 6.** Một nhóm consumer chạy bốn instance có cần tạo bốn queue để chia tải không?

**Đáp án:** Thông thường không. Bốn instance có thể cùng consume từ một queue để chia việc.

**Câu 7.** Nếu đã có direct exchange `orders.events`, có thể declare lại cùng tên thành topic để đổi chiến lược không?

**Đáp án:** Không. Khai báo khác type có thể bị `PRECONDITION_FAILED`; cần chuyển đổi topology có kế hoạch.

## 16. Checklist lựa chọn trước khi triển khai

Trước khi chốt một loại exchange, hãy trả lời:

1. **Mỗi lần publish cần vào những queue nào?** Một queue công việc, một số queue theo nhóm hay mọi queue đăng ký?
2. **Nên định tuyến theo giá trị chính xác, cấu trúc phân cấp hay nhiều header?**
3. **Mỗi nhóm nghiệp vụ có queue riêng chưa?** Consumer cạnh tranh hay mỗi nhóm cần một bản sao?
4. **Routing key có quy ước ổn định và được kiểm thử không?** Điều gì xảy ra khi thêm event/schema V2?
5. **Có xử lý unroutable không?** Cần mandatory return hoặc alternate exchange?
6. **Dữ liệu đã có hợp đồng mã hóa/schema và ID chống trùng chưa?**
7. **Queue type, publisher confirm, consumer ack, retry/DLQ và giới hạn tải đã được thiết kế chưa?**
8. **Quyền truy cập vhost/exchange, topic permissions và TLS có phù hợp chưa?**
9. **Có cách quan sát exchange, binding, queue depth và nguyên nhân message không đến nơi không?**

## 17. Tổng kết

**Direct** phù hợp với nhãn định tuyến chính xác; **topic** phù hợp với các nhóm sự kiện có routing key phân cấp; **fanout** phân phối tới mọi queue đã binding; **headers** định tuyến theo nhiều thuộc tính metadata. **Default exchange** tiện cho tình huống chỉ cần gửi đến một queue đã biết tên.

Lựa chọn tốt phải xuất phát từ **quy tắc phân phối của nghiệp vụ**, số nhóm consumer, nhu cầu tiến hóa schema và khả năng quan sát. Trong hệ thống tích hợp bất đồng bộ dùng RabbitMQ với Java hoặc Spring AMQP, exchange cần được thiết kế cùng **queue, binding, publisher confirms, consumer acknowledgements, retry/dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm** để dữ liệu đến đúng nơi và được xử lý tin cậy.
