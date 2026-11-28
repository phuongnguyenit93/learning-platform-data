# Định nghĩa tiêu chí mất dữ liệu, giao trùng và thời gian phục hồi

Khi đưa RabbitMQ vào hệ thống bất đồng bộ, câu hỏi “Có mất message không?” chưa đủ chính xác để đánh giá độ tin cậy. Một message có thể đang chờ trong queue, đã được publisher confirm nhưng chưa tới consumer, đã được consumer nhận nhiều lần hoặc đã được ACK trong khi giao dịch nghiệp vụ vẫn thất bại. Cũng có thể cả hệ thống broker hoạt động lại sau 30 giây nhưng backlog phải mất hai giờ mới xử lý xong. Vì vậy, cần **định nghĩa tiêu chí có thể đo và kiểm thử** cho ba vấn đề: **mất dữ liệu**, **giao trùng** và **thời gian phục hồi**.

Bài thuộc chương **Bảo đảm giao nhận**, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` (`INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`): xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Ở bài này, các cơ chế đó không chỉ được giải thích riêng lẻ mà được dùng để thiết kế **tiêu chí chấp nhận và quy trình đo lường end-to-end**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết **định nghĩa có thể kiểm chứng** cho sự kiện mất, sự kiện trễ, delivery trùng và side effect nghiệp vụ trùng.
2. Phân biệt **producer đã commit**, **broker đã confirm**, **queue đang giữ message**, **consumer đã nhận** và **nghiệp vụ đã commit**.
3. Xác định các mẫu số và cửa sổ thời gian cho SLI/SLO: loss rate, duplicate-delivery rate, duplicate-business-effect rate, end-to-end latency và recovery time.
4. Giải thích **RPO, RTO, MTTR** trong bối cảnh broker và toàn bộ pipeline, tránh đánh đồng thời gian node online với thời gian mọi đơn hàng đã được xử lý.
5. Xây dựng bảng đối soát bằng `eventId`/`subscriberName` và chuỗi trạng thái outbox, publish attempt, consumer processing.
6. Thiết kế thí nghiệm có chủ đích khi mất connection, failover, dừng consumer, sai binding, queue TTL và retry.
7. Đưa kết quả đo vào tiêu chí release, cảnh báo, runbook và quyết định kiến trúc.

## 2. Phải xác định phạm vi bảo đảm trước khi đo

RabbitMQ không tự biết một sự kiện có ý nghĩa nghiệp vụ gì. Trước khi chọn công thức, nhóm phải thống nhất:

- **Nguồn sự thật (source of truth):** bảng `orders`, `outbox_events`, hệ thống thanh toán hay nơi khác?
- **Đơn vị cần bảo vệ:** mỗi *sự kiện nghiệp vụ* `eventId`, mỗi *publish attempt*, mỗi *delivery*, hay mỗi *business effect* như tạo hóa đơn?
- **Subscriber bắt buộc:** Billing và Audit đều phải xử lý, hay chỉ Billing? Với một topic exchange nhiều queue, mỗi subscriber có outcome riêng.
- **Điểm bắt đầu:** khi transaction nghiệp vụ commit, khi outbox có record, hay khi publisher bắt đầu gửi?
- **Điểm kết thúc:** khi RabbitMQ nhận publisher confirm, khi consumer ACK, hay khi kết quả đã được ghi bền vững vào hệ thống đích?
- **Cửa sổ quan sát:** sau 5 phút chưa xử lý là *late*, hay thực sự *lost*? Cần phân loại hai trường hợp.
- **Ngoại lệ được phép:** message bị từ chối do schema không hợp lệ, đã hết business deadline hoặc được lọc theo hợp đồng có tính là mất không?

Ví dụ dùng xuyên suốt:

```text
Order Service:
  DB transaction -> order O-1001 + outbox event evt-1001
  publish exchange="orders.events", routingKey="orders.created"

RabbitMQ topic exchange:
  billing.orders <- orders.created
  audit.orders   <- orders.#

Billing:
  xử lý evt-1001 -> tạo invoice -> commit DB -> consumer ACK

Audit:
  xử lý evt-1001 -> ghi audit record -> commit DB -> consumer ACK
```

Với hợp đồng này, **một event hợp lệ được commit** tạo ra **hai nghĩa vụ xử lý**: Billing và Audit. Billing hoàn tất không làm Audit hoàn tất; broker đã xác nhận publish cũng không làm hai nghĩa vụ đó tự động được coi là thành công.

### Hệ thống đang đo điều gì?

```mermaid
flowchart LR
    API["Order API"] --> TX[("DB commit: order + outbox")]
    TX --> PUB["Outbox publisher"]
    PUB -->|"basic.publish"| E["Exchange: orders.events"]
    E -->|"binding"| QB[("billing.orders")]
    E -->|"binding"| QA[("audit.orders")]
    QB --> CB["Billing consumer"]
    QA --> CA["Audit consumer"]
    CB --> DBB[("Invoice committed")]
    CA --> DBA[("Audit committed")]
    PUB -.->|"publisher confirm / return"| TX
    CB -.->|"consumer ACK"| QB
    CA -.->|"consumer ACK"| QA
```

Mỗi mũi tên là một ranh giới có thể hỏng. Nếu chỉ đo số `publisher confirm ACK`, ta mới biết một phần đường đi; nếu chỉ đo `messages_ready=0`, ta cũng chưa biết invoice/audit có được commit hay chưa.

## 3. Từ vựng chuẩn: event, attempt, delivery và effect

| Đơn vị | Ví dụ ID | Khi nào có nhiều bản? | Dùng để đo gì? |
| --- | --- | --- | --- |
| **Business event** | `eventId=evt-1001` | Một event có thể được publish/replay nhiều lần | Mất sự kiện và tính đầy đủ end-to-end |
| **Publish attempt** | `evt-1001:attempt:2` | Retry vì NACK, return sau sửa topology hoặc kết quả UNKNOWN | Confirm, return, publish latency, retry |
| **Broker message instance** | Bản message trong queue | Một publish route tới nhiều queue; nhiều publish có cùng event ID | Backlog/storage/routing |
| **Consumer delivery** | `channel + deliveryTag` | Requeue/redelivery hoặc publish trùng | Delivery attempts, redelivery rate |
| **Business effect** | `invoiceId=INV-O-1001` | Side effect có thể bị thực hiện lại nếu không idempotent | Duplicate nghiệp vụ, tính đúng đắn |

**Không lấy AMQP delivery tag làm event ID.** Delivery tag có phạm vi channel; channel mới hoặc consumer khác có thể dùng lại cùng số. Publisher confirm sequence number cũng có phạm vi channel publisher và không định danh một event xuyên retry.

Một event ID phải **ổn định** qua các lần retry của cùng sự kiện. Khi phát sinh một nghiệp vụ mới thật sự, mới tạo event ID mới. Consumer nên kiểm tra cả `eventId` và một dấu nhận dạng payload/version phù hợp để tránh trường hợp cùng ID bị tái sử dụng cho hai payload khác nhau mà hệ thống lặng lẽ bỏ qua một bản.

## 4. Định nghĩa “mất dữ liệu” theo điều kiện có thể chứng minh

Không nên đặt tên mọi event chưa thấy ở consumer là `LOST`. Hãy phân biệt:

| Phân loại | Điều kiện quan sát | Ý nghĩa |
| --- | --- | --- |
| **IN_PROGRESS** | Event đã commit, còn outbox/queue hoặc consumer đang xử lý, chưa hết deadline | Chưa mất |
| **LATE / SLO_VIOLATION** | Hết deadline xử lý nhưng vẫn còn đường khôi phục hợp lệ | Trễ; không mặc nhiên mất |
| **UNKNOWN** | Không xác định được publish/delivery nào đã hoàn tất vì mất tín hiệu | Thiếu bằng chứng; cần đối soát |
| **RECOVERABLE** | Event thiếu business effect nhưng còn bản ở outbox, DLQ, nguồn sự thật hoặc replay log | Có thể phục hồi theo quy trình |
| **UNRECOVERABLE_LOSS** | Event cần xử lý đã commit nhưng **không còn nguồn hợp lệ để tái tạo/replay** và không có business effect cần thiết | Mất công việc/dữ liệu theo hợp đồng |
| **INTENTIONALLY_EXCLUDED** | Event bị loại theo chính sách nghiệp vụ được phê duyệt, có dấu vết | Không được gọi là mất nếu contract cho phép |

Định nghĩa vận hành gợi ý:

> Một sự kiện được coi là **mất không thể khôi phục** đối với subscriber S nếu sự kiện ấy đã được nguồn sự thật commit và thuộc phạm vi bắt buộc của S, S chưa có kết quả nghiệp vụ được xác nhận bền vững, và không còn đường phục hồi/replay hợp lệ nào theo chính sách retention hoặc nguồn dữ liệu còn có thể truy cập.

Với yêu cầu “mọi event phải hoàn thành trước 5 phút”, event bị xử lý sau 8 phút là **vi phạm thời gian xử lý**, không nhất thiết là **mất dữ liệu**. Nếu gộp cả hai vào cùng một chỉ số, đội vận hành có thể báo sai mức độ nghiêm trọng và chọn sai cách sửa.

### Những giới hạn của khả năng chứng minh

Trong hệ thống phân tán, một bên có thể không nhận được confirm/ACK dù phía kia đã commit. **Thiếu tín hiệu không chứng minh thao tác chưa xảy ra**. Vì vậy:

- Định nghĩa `UNKNOWN` riêng thay vì ép thành `FAILED` hoặc `SUCCESS`.
- Đối soát bằng **source-of-truth** và trạng thái đích, không chỉ callback.
- Giữ event ID ổn định để retry an toàn.
- Định nghĩa rõ khi nào một trường hợp `UNKNOWN` đủ điều kiện chuyển thành `RECOVERABLE`, `PROCESSED` hoặc `UNRECOVERABLE_LOSS`.

## 5. Các chỉ số mất dữ liệu: mẫu số quan trọng hơn tử số

Đối với nhóm event bắt buộc xử lý, định nghĩa một tập:

\[
E_W = \{\text{các event hợp lệ, đã commit, trong cửa sổ }W\}
\]

Với subscriber `s`, gọi `required(e,s)` là hợp đồng đòi subscriber ấy phải xử lý event `e`. Tập nghĩa vụ:

\[
O_W = \{(e,s)\mid e\in E_W,\ \operatorname{required}(e,s)\}
\]

Sau một **cửa sổ đủ trưởng thành** (đã hết deadline và đủ thời gian đối soát), có thể định nghĩa:

\[
\text{Unrecoverable loss rate}
=\frac{\#\{\text{nghĩa vụ trong }O_W\text{ xác minh mất không thể khôi phục}\}}
{\#O_W}
\]

Và:

\[
\text{Late completion rate}
=\frac{\#\{\text{nghĩa vụ hoàn tất sau deadline}\}}
{\#O_W}
\]

**Không tính denominator bằng số message được consumer nhận**: những event thực sự mất trước consumer sẽ biến mất khỏi mẫu số và chỉ số nhìn có vẻ đẹp giả tạo. Mẫu số phải xuất phát từ **những sự kiện nguồn đã commit và các nghĩa vụ subscriber đã xác định**.

### Ví dụ tính tay

Trong ngày thử nghiệm có 10.000 event `orders.created` hợp lệ, và chỉ **Billing** là subscriber bắt buộc cho phép đo này. Kết quả đối soát cuối kỳ:

| Kết quả | Số event | Phân loại |
| --- | ---: | --- |
| Billing commit trong 5 phút | 9.950 | Đúng hạn |
| Billing commit sau 5 phút | 45 | Trễ nhưng không mất |
| Chưa commit, còn trong DLQ và replay được | 4 | Đang cần phục hồi |
| Không commit và mọi nguồn replay đã mất | 1 | Mất không thể phục hồi |
| **Tổng** | **10.000** | **Mẫu số từ producer DB** |

Trong ví dụ này, **unrecoverable loss rate = 1/10.000 = 0,01%**; tỷ lệ hoàn tất đúng hạn tại thời điểm đối soát là **9.950/10.000 = 99,5%**; bốn event còn trong DLQ **không phải mất không thể phục hồi**, nhưng có thể đã vi phạm SLO xử lý đúng hạn. Cần tách các chỉ số thay vì báo “hệ thống đạt 99,99%” mà không nói đang đo điều gì.

Nếu thêm Audit là subscriber bắt buộc, mẫu số **nghĩa vụ xử lý** sẽ thành 20.000 cho cùng 10.000 event, trừ khi hợp đồng định nghĩa một công thức khác. Không được tự cộng số ACK của Billing và Audit để gọi đó là số event duy nhất.

## 6. Giao trùng: ba hiện tượng khác nhau

**Duplicate delivery** nghĩa là cùng business event được delivery nhiều lần, nhưng không nhất thiết có lỗi nghiệp vụ. **Duplicate business effect** nghĩa là cùng event gây tác động nghiệp vụ vượt số lần cho phép.

| Hiện tượng | Ví dụ | Có nhất thiết là lỗi? | Cách đo |
| --- | --- | --- | --- |
| **Duplicate publish** | Outbox worker gửi `evt-1` lần 2 khi confirm lần 1 mất | Có thể là hành vi phục hồi đúng | Số publish attempts cho mỗi event |
| **Duplicate delivery** | Consumer nhận `evt-1` hai lần do ACK mất | Có thể chấp nhận trong at-least-once | Số delivery attempts theo subscriber/event ID |
| **Duplicate processing attempt** | Consumer thực thi lại handler, nhưng gặp unique key nên bỏ qua | Bình thường nếu idempotency hoạt động | Handler invocations so với distinct event IDs |
| **Duplicate business effect** | Tạo hai hóa đơn cho cùng `orderId`/`eventId` | **Lỗi nghiêm trọng** nếu hợp đồng yêu cầu một | Đối soát DB/system of record |

Một nhận định quan trọng:

**Duplicate-delivery rate tăng sau failover không tự chứng minh độ tin cậy giảm.** Có thể đây là kết quả bình thường của at-least-once, với consumer idempotent bảo đảm không gây tác động trùng. Cần đo **hai chỉ số độc lập** để không nhầm mục tiêu:

\[
\text{Duplicate delivery fraction}
=\frac{\#\text{delivery attempts vượt quá lần đầu của mỗi }(eventId,subscriber)}
{\#\text{tổng delivery attempts}}
\]

\[
\text{Duplicate business effect rate}
=\frac{\#\text{event/subscriber có tác động nghiệp vụ vượt quá hợp đồng}}
{\#\text{event/subscriber đã xử lý thành công}}
\]

Ví dụ Billing nhận 1.020 delivery cho 1.000 event khác nhau; giả sử 20 lần là giao lại của event đã từng nhận, thì duplicate delivery fraction **20/1.020 ≈ 1,96%**. Nếu tất cả đều bị phát hiện và bỏ qua đúng bằng transaction idempotent, **duplicate business effect rate = 0**. Hai con số này không mâu thuẫn nhau.

### Đừng đánh đồng cờ `redelivered` với “tổng số giao trùng”

RabbitMQ envelope có thể có cờ `redelivered` cho lần giao lại, giúp quan sát nhưng **không phải lịch sử đầy đủ mọi publish có cùng event ID**. Một publisher retry có thể đưa **message mới mang cùng event ID** vào queue; lần giao đầu của message mới không nhất thiết có `redelivered=true`. Muốn đếm duplicate nghiệp vụ chính xác, cần đối chiếu **`eventId` + subscriber ID**, không chỉ nhìn cờ envelope.

### Khi nào duplicate được chấp nhận?

- **Giao lại:** có thể chấp nhận nếu consumer chống trùng, ACK đúng và SLA cho phép.
- **Báo cáo lặp:** chỉ chấp nhận nếu hợp đồng cho phép tạo nhiều kết quả độc lập; khi đó phải định nghĩa **idempotency scope** thích hợp.
- **Thanh toán:** thường không chấp nhận **hai lần thu tiền** cho cùng một yêu cầu; cần idempotency key hoặc fencing/đối soát với bên thanh toán.
- **Email/notification:** có thể chịu một mức duplicate khác thanh toán nhưng vẫn cần xác định tác động đến người dùng và chính sách chống gửi trùng.

## 7. Thời gian phục hồi: RPO, RTO, MTTR và độ trễ backlog

Đối với RabbitMQ, nên phân biệt **mục tiêu không mất dữ liệu** với **mục tiêu sớm xử lý trở lại**.

| Khái niệm | Cách hiểu phù hợp | Lưu ý |
| --- | --- | --- |
| **RPO — Recovery Point Objective** | Mức mất dữ liệu tối đa chấp nhận, thường biểu diễn bằng độ dài thời gian dữ liệu bị mất khi phục hồi; có thể bổ sung số event tối đa | Phải xác định **loại dữ liệu và điểm commit** nào được bảo vệ |
| **RTO — Recovery Time Objective** | Thời gian tối đa từ thời điểm sự cố được định nghĩa đến khi chức năng cần thiết được khôi phục | Broker online chưa chắc đồng nghĩa toàn bộ pipeline phục hồi |
| **MTTR — Mean Time To Recovery/Restore** | Trung bình thời gian khôi phục qua các sự cố theo định nghĩa đo | Số trung bình có thể che giấu đuôi p95/p99 rất dài |
| **Backlog drain time** | Thời gian giải quyết lượng message tích lũy sau outage | Có thể dài hơn nhiều so với thời gian broker quay lại |
| **End-to-end event latency** | Từ event nguồn commit tới business outcome của subscriber | Phản ánh trải nghiệm hệ thống hơn là chỉ broker uptime |
| **Detection time** | Từ lúc sự cố bắt đầu đến khi phát hiện/cảnh báo | Một thành phần quan trọng của thời gian khôi phục |

Không nên nói đơn giản “RPO của RabbitMQ bằng 0” nếu không xác định **nguồn** và **failure model**. Với outbox bền vững, publisher confirm, queue quorum và các nguồn replay được giữ, hệ thống có thể đặt **mục tiêu không mất những event đã commit** trong một số kịch bản lỗi đã định nghĩa; điều đó **không phải lời hứa tuyệt đối** trước mất toàn bộ dữ liệu, xóa nhầm, bug ứng dụng, retention sai hoặc sự cố tương quan nhiều thành phần.

### Hai định nghĩa RTO thường được dùng nhưng khác nhau

**Infrastructure RTO:** từ `broker unavailable` tới thời điểm client kết nối, queue/quorum có thể publish/consume lại.

**Business pipeline RTO:** từ lúc sự cố làm vi phạm tiêu chí nghiệp vụ tới khi **các event bắt buộc tiếp tục được xử lý trong SLA**, và backlog/đối soát theo định nghĩa phục hồi đã đạt.

```mermaid
flowchart LR
    A["10:00 Sự cố bắt đầu"] --> B["10:10 Broker lên lại"]
    B --> C["10:15 Queue/quorum sẵn sàng"]
    C --> D["10:25 Publisher gửi tiếp"]
    D --> E["11:10 Consumer drain backlog"]
    E --> F["11:20 Đối soát hoàn tất"]
```

Theo lịch minh họa, broker bắt đầu không khả dụng lúc 10:00 và sẵn sàng khoảng 10:15 nên **infrastructure recovery ≈ 15 phút**. Nhưng nếu tiêu chí kết thúc là **backlog đã xử lý và đối soát xong lúc 11:20**, **business recovery ≈ 80 phút** tính từ 10:00. Báo chỉ “phục hồi trong 15 phút” sẽ che giấu phần 65 phút tác vụ người dùng vẫn bị chậm.

### Đặt mốc đo rõ ràng

```text
t0 = thời điểm đầu tiên khả năng xử lý bắt buộc bị gián đoạn
t1 = phát hiện/cảnh báo sự cố
t2 = broker/queue sẵn sàng nhận và giao message trở lại
t3 = publisher/consumer đã reconnect và xử lý luồng mới thành công
t4 = backlog và các event quá hạn được đối soát theo ngưỡng

Detection latency = t1 - t0
Broker availability recovery = t2 - t0
Pipeline restart recovery = t3 - t0
Business recovery = t4 - t0
Backlog catch-up after broker = t4 - t2
```

Phải ghi các mốc bằng log/metrics có đồng bộ thời gian đủ tốt. Nếu timestamp từ nhiều hệ thống lệch nhau, cần hiệu chỉnh clock skew và định nghĩa sai số phép đo. Với duration trong cùng một process, ưu tiên monotonic clock; với đối soát giữa hệ thống, dùng thời gian chuẩn hóa UTC có kiểm soát.

## 8. Một bộ SLI/SLO mẫu để ký nhận

Ví dụ minh họa cho event `orders.created`. Các ngưỡng **không phải giá trị mặc định RabbitMQ khuyến nghị**, cần chốt theo nhu cầu và năng lực vận hành.

| SLI | Định nghĩa đề xuất | SLO ví dụ |
| --- | --- | --- |
| **Event conservation** | Tỷ lệ event nguồn đã commit còn có business outcome hoặc đường replay hợp lệ sau cửa sổ đối soát | Không có event bắt buộc bị mất không thể khôi phục trong kịch bản lỗi đã cam kết |
| **Timely Billing processing** | Số event Billing commit trong 5 phút / tổng event Billing bắt buộc đã commit và đủ tuổi quan sát | ≥ 99,9% trên cửa sổ 30 ngày |
| **Duplicate business effect** | Số event tạo >1 invoice trong cùng idempotency scope / số event có invoice | 0 trường hợp trong cửa sổ đo |
| **Recovery time** | Từ sự cố làm gián đoạn xử lý tới khi luồng mới và backlog về trạng thái phục hồi theo ngưỡng | ≤ 30 phút với single-node failure thuộc failure model |
| **Publish confirmation latency** | p99 của thời gian publish attempt → confirm/return được phân loại | Ngưỡng được đặt theo p99 đã đo và SLA của outbox |
| **Outbox age** | Tuổi event nguồn cũ nhất đang READY/UNKNOWN/RETRY_WAIT | Cảnh báo trước khi có nguy cơ vượt processing SLO |
| **DLQ actionable backlog** | Số nghĩa vụ có message trong DLQ chờ điều tra vượt hạn xử lý | Không có event ở DLQ quá SLA nếu thiếu ticket/owner |

**Điều kiện để SLO có ý nghĩa:**

1. **Mẫu số đầy đủ:** lấy từ transaction nguồn và nghĩa vụ subscriber, không chỉ từ những message broker nhìn thấy.
2. **Cửa sổ đủ tuổi:** không đánh giá event mới commit 2 giây như “quá hạn 5 phút”.
3. **Phân loại kết quả:** `processed`, `late`, `recoverable`, `unrecoverable` và `excluded` phải tách riêng.
4. **Thời hạn xử lý cho mỗi subscriber:** Billing và Audit có thể có deadline khác nhau.
5. **Phạm vi failure model:** single worker crash, node failover, mất network hay mất toàn bộ region không thể dùng chung lời hứa nếu kiến trúc không hỗ trợ.
6. **Tác động người dùng:** zero duplicate delivery không nhất thiết khả thi trong at-least-once; mục tiêu hợp lý hơn là **zero duplicate business effect**.

### SLO xử lý đúng hạn và “error budget”

Nếu 30 ngày có 1.000.000 nghĩa vụ Billing hợp lệ, SLO 99,9% xử lý trong 5 phút cho phép tối đa **1.000 nghĩa vụ** quá hạn trong cửa sổ đó. Đây là ngân sách **trễ xử lý**, **không phải ngân sách cho 1.000 event bị mất không thể khôi phục**. Hai chỉ tiêu có cấp độ rủi ro khác nhau nên phải báo riêng.

Với một SLO mất dữ liệu bằng 0, tỷ lệ quan sát được bằng 0 trong một khoảng đo **không chứng minh xác suất mất dữ liệu bằng 0**; đó là một mục tiêu vận hành có giới hạn bằng chứng và phạm vi lỗi. Khi truyền đạt ra ngoài, cần mô tả chính xác.

## 9. Các điểm thất bại và tiêu chí chấp nhận tương ứng

| Cửa sổ lỗi | Kết quả có thể xảy ra | Bằng chứng cần có | Tiêu chí chấp nhận |
| --- | --- | --- | --- |
| API commit order rồi crash trước publish | Event chưa vào broker | Order + outbox record | Outbox worker gửi lại sau restart |
| Publisher mất connection khi đang publish | UNKNOWN; có thể đã tới queue | Attempt state, confirm/return, event ID | Giữ event; retry idempotent |
| Exchange không có binding | Unroutable/discarded | Mandatory return, topology snapshot | Có cảnh báo; không lặng lẽ đánh dấu đã giao |
| Broker node crash trước confirm | Có thể chưa ghi bền vững | Confirm state, queue type/quorum health | Retry pending, không tạo effect trùng |
| Consumer auto-ack rồi crash | Broker có thể đã loại delivery | Consumer mode, business state | Workload bắt buộc không dùng auto-ack |
| Consumer commit rồi ACK mất | Redelivery | Processed-event marker | Không thêm business effect thứ hai |
| Queue hit TTL/length limit | Expire/drop/reject theo policy | Queue policy, DLQ, reject/confirm | Không làm mất nghĩa vụ mà không có nguồn replay |
| DLX target không có quorum | Dead-letter có thể thất bại | Dead-letter strategy và source queue | Chấp nhận chỉ khi có cơ chế chuyển an toàn/replay |
| Quorum leader failover | Tạm unavailable/confirm trễ | Queue majority, reconnect | Thỏa RTO và không mất event đã commit |
| Consumer treo/processing timeout | Unacked lâu hoặc bị cancel/channel close | Delivery age, redelivery, logs | Recovery + idempotency, không để job vô thời hạn |
| Backlog sau outage | Event trễ dù broker online | Queue depth, outbox age, business commit | Đạt business recovery time theo định nghĩa |
| Sai quyền truy cập/vhost | Publish hoặc consume thất bại | Auth errors, routing/connection metadata | Phát hiện và xử lý trước retention expiry |

Đây là **ma trận acceptance test**, không phải lời hứa rằng mọi tình huống đều tự được RabbitMQ sửa. Mỗi dòng cần có test setup, điều kiện quan sát, nguồn bằng chứng, ngưỡng và người chịu trách nhiệm.

## 10. Phân tích bằng số: vì sao broker phục hồi rồi vẫn không đạt RTO?

Giả sử khi broker ngừng phục vụ, producer vẫn ghi outbox với tốc độ **200 event/giây**. Outage 10 phút tạo thêm:

\[
200\times 600=120.000\ \text{event chờ phát}
\]

Khi broker trở lại, nếu tổng năng lực pipeline xử lý bền vững là **500 event/giây**, trong lúc producer tiếp tục phát **200 event/giây**, tốc độ giảm backlog ròng chỉ là:

\[
500-200=300\ \text{event/giây}
\]

Thời gian drain tối thiểu trong mô hình đơn giản:

\[
\frac{120.000}{300}=400\ \text{giây}\approx 6\ \text{phút}\ 40\ \text{giây}
\]

Đây chỉ là **ước lượng thông lượng ổn định**, chưa tính reconnect, publisher confirm latency, DLQ/retry, consumer DB bottleneck, burst size và message size. Nếu năng lực xử lý bền vững chỉ là **180 event/giây** khi đầu vào vẫn 200 event/giây, backlog **không thể tự giảm**; không có RTO hữu hạn cho điều kiện đó nếu không scale hoặc giảm load.

Vì vậy, tiêu chí recovery phải đi kèm **năng lực xử lý dự phòng và giới hạn tải**, không chỉ số replica RabbitMQ.

### Độ trễ đầu-cuối nên đo qua phân phối, không chỉ trung bình

Nên thu thập latency từ `event committed at source` đến `business outcome committed`:

```text
event_id           source_commit           billing_commit            elapsed
evt-1001           10:00:00.000            10:00:03.300              3.3 s
evt-1002           10:00:01.000            10:06:15.000              374 s
evt-1003           10:00:02.000            pending                    chưa đo completion
```

Không đưa `evt-1003` ra khỏi mẫu số chỉ vì chưa có completion; nếu làm vậy p99 có thể đẹp giả tạo khi event kẹt biến mất khỏi latency histogram. Cần báo riêng số **pending quá tuổi**, violation rate và distribution của **đã hoàn tất**, cùng quy tắc xử lý dữ liệu bị right-censored khi phân tích.

## 11. Một bảng đối soát đủ để tìm event thất lạc

Một thiết kế tối thiểu có thể dùng:

```sql
CREATE TABLE outbox_events (
    event_id          VARCHAR(100) PRIMARY KEY,
    event_type        VARCHAR(120) NOT NULL,
    payload_hash      VARCHAR(128) NOT NULL,
    exchange_name     VARCHAR(200) NOT NULL,
    routing_key       VARCHAR(200) NOT NULL,
    status            VARCHAR(32) NOT NULL,
    committed_at      TIMESTAMP NOT NULL,
    last_attempt_at   TIMESTAMP,
    attempt_count     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE publish_attempts (
    attempt_id        VARCHAR(150) PRIMARY KEY,
    event_id          VARCHAR(100) NOT NULL,
    result            VARCHAR(32) NOT NULL,
    started_at        TIMESTAMP NOT NULL,
    finished_at       TIMESTAMP
);

CREATE TABLE processed_events (
    subscriber_name   VARCHAR(100) NOT NULL,
    event_id          VARCHAR(100) NOT NULL,
    payload_hash      VARCHAR(128) NOT NULL,
    committed_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (subscriber_name, event_id)
);
```

Mẫu SQL này là **mô hình khái niệm**, cần khóa ngoại, indexes, unique constraints theo contract, transaction boundaries, retention, locking/lease, concurrency và kiểm soát dữ liệu nhạy cảm. Khi cần đo đúng số lần **delivery**, thêm bảng/stream telemetry `consumer_attempts` hoặc log có retention đủ, thay vì đếm hàng trong `processed_events` (bảng này cố ý chỉ có một hàng cho mỗi event/subscriber).

### Logic đối soát theo nghĩa vụ

```text
Với mỗi event nguồn đã commit và đủ tuổi để đối soát:
    tìm danh sách subscriber bắt buộc theo contract/version ở thời điểm event
    với mỗi subscriber:
        nếu có business completion bền vững:
            đánh dấu PROCESSED, tính latency
        nếu chưa có completion và còn source replay/outbox/queue/DLQ hợp lệ:
            nếu đã quá deadline: LATE_RECOVERABLE
            ngược lại: IN_PROGRESS
        nếu trạng thái gửi/delivery không biết chắc:
            UNKNOWN; tiếp tục đối soát, không loại khỏi báo cáo
        nếu không còn completion và không còn đường phục hồi hợp lệ:
            UNRECOVERABLE_LOSS
    kiểm tra effect count/idempotency theo business key
    ghi nhận duplicate business effect nếu vượt hợp đồng
```

**Nguồn danh sách subscriber là một phần của hợp đồng versioned.** Khi thêm Analytics queue sau ngày phát event, không nên tự động coi toàn bộ event quá khứ là “mất ở Analytics” nếu Analytics không có nghĩa vụ nhận trước khi subscriber đó ra đời.

### Tại sao cần payload hash và không dùng hash làm event ID?

`payload_hash` giúp phát hiện việc cùng event ID bị phát với body khác nhau, hoặc phiên bản schema bị đổi khi replay. Tuy nhiên, hash của hai event có payload giống nhau **không làm chúng thành cùng một event**; business ID, event ID và version mới xác định idempotency scope. Không ghi body chứa PII/token vào log để đối soát; có thể ghi hash, event type và metadata không nhạy cảm khi chính sách cho phép.

## 12. Ghi nhận bằng Java Client: publisher confirms và returns

Ví dụ sau minh họa **một publish attempt** trên channel riêng trong môi trường lab. Nó tạo queue demo, bật confirm mode, đăng ký return listener, gửi JSON và phân biệt broker confirmed với routing failed/unknown. **Nó không thay thế transactional outbox**; mục tiêu là chỉ ra các tín hiệu cần lưu để đo loss/unknown.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class DeliverySliPublishDemo {
    enum Outcome { BROKER_CONFIRMED, UNROUTABLE, UNKNOWN }

    static Outcome publishAttempt(String eventId, byte[] payload)
            throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(
                    "delivery.sli.lab", true, false, false, null);
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener((code, text, exchange, key, props, body) -> {
                returned.set(true);
                // Chỉ ghi metadata an toàn; không dump body production.
                System.err.println("RETURN code=" + code + " key=" + key);
            });

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .build();

            try {
                channel.basicPublish(
                        "", "delivery.sli.lab", true, props, payload);
                channel.waitForConfirmsOrDie(5_000L);
                return returned.get()
                        ? Outcome.UNROUTABLE
                        : Outcome.BROKER_CONFIRMED;
            } catch (TimeoutException | java.io.IOException uncertain) {
                return Outcome.UNKNOWN;
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                return Outcome.UNKNOWN;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String eventId = "sli-lab-1001";
        byte[] payload = ("{\"eventId\":\"" + eventId + "\"}")
                .getBytes(StandardCharsets.UTF_8);
        System.out.println(publishAttempt(eventId, payload));
    }
}
```

Trong code trên, trường hợp `IOException` khi chờ confirm được xếp **UNKNOWN thận trọng** để không vội kết luận mất. **NACK có thể phát sinh exception riêng trong API đồng bộ** và cần được phân loại theo phiên bản client khi chuyển sang production. Để đo chính xác nhiều publish đồng thời, ứng dụng nên dùng **asynchronous confirms** với mapping `(channel, sequence) → attemptId` và tracking return riêng.

### Bộ đếm cần ghi ở producer

```text
outbox_committed_total{eventType}
publish_attempts_total{result=confirmed|nacked|unroutable|unknown}
publish_confirm_latency_seconds{eventType}
outbox_pending_events{status}
outbox_oldest_event_age_seconds
```

Không đưa từng `eventId` làm label Prometheus hoặc metrics backend vì cardinality rất cao. Event ID nên xuất hiện trong **log/tracing/DB đối soát** với retention và quyền phù hợp; metrics dùng nhóm nhãn hữu hạn như event type, service và result.

## 13. Ghi nhận bằng Java Client: consumer ACK sau business commit

Để đo duplicate-delivery và tránh duplicate effect, consumer cần giữ event ID cùng kết quả nghiệp vụ, thay vì chỉ ghi số lần callback chạy.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

public final class AccountableConsumer {
    public static DeliverCallback handler(
            Channel channel, BillingService billing) {
        return (tag, delivery) -> {
            long deliveryTag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProperties().getMessageId();

            try {
                // Hàm tự triển khai: validate body/eventId, kiểm tra hash,
                // transaction cùng processed marker và invoice.
                BillingResult result =
                        billing.processIdempotently(eventId, delivery.getBody());

                if (result == BillingResult.ALREADY_PROCESSED) {
                    // Đếm duplicate attempt, KHÔNG tạo invoice thứ hai.
                    recordDuplicateAttempt();
                } else {
                    recordBusinessCommit();
                }
                channel.basicAck(deliveryTag, false);

            } catch (InvalidEventException invalid) {
                // Chỉ dùng requeue=false khi DLX/quarantine phù hợp.
                channel.basicNack(deliveryTag, false, false);
            } catch (TransientBillingException retryable) {
                // Ví dụ không requeue nóng; cần retry/DLX đã thiết kế.
                channel.basicNack(deliveryTag, false, false);
            }
        };
    }

    // Điểm tích hợp vào metrics đã được cấu hình trong ứng dụng.
    private static void recordDuplicateAttempt() {}
    private static void recordBusinessCommit() {}
}
```

`BillingService`, `BillingResult`, `InvalidEventException` và `TransientBillingException` là các thành phần **nghiệp vụ cần triển khai**. Hai phương thức `record...` ở đây là stub để chỉ ra chỗ ghi metrics, **không phải bộ đếm hoạt động**. Khi xây production, phải xử lý ngoại lệ ngoài dự kiến và trường hợp ACK thất bại, không để callback giữ delivery unacked vô hạn. Tính đúng đắn đến từ **transaction/idempotency của BillingService**, không đến từ các dòng log.

### Một ví dụ transaction logic

```sql
-- Pseudocode với một transaction DB:
BEGIN;
-- INSERT processed_events(subscriber='billing', eventId='evt-1001')
-- với unique constraint. Nếu đã có:
--     kiểm tra payload hash/version
--     không tạo thêm invoice
-- nếu INSERT mới:
--     tạo/cập nhật invoice trong CÙNG transaction
COMMIT;
-- Sau COMMIT mới gửi basic.ack cho delivery RabbitMQ.
```

Nếu transaction rollback thì **cả marker và invoice** phải rollback. Nếu external API có side effect nằm ngoài transaction DB, cần idempotency key/fencing hoặc reconciliation với hệ thống đích. Gửi ACK trước khi commit sẽ phá tiêu chí mất dữ liệu ngay cả khi code dùng manual mode.

## 14. Spring AMQP: quan sát confirm và kết quả listener

Spring AMQP hỗ trợ `RabbitTemplate` với correlated confirms/returns và `@RabbitListener` với ACK do container hoặc ứng dụng quản lý.

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

Cấu hình minh họa cho Spring Boot/Simple listener container; cần kiểm tra version của dự án, TLS, vhost, credentials và quyền. **Spring `acknowledge-mode: auto` không phải RabbitMQ AMQP `autoAck=true`**: container thường ACK sau khi listener thành công. Spring `NONE` mới tương ứng no-ack mode của giao thức.

### Theo dõi một publish bằng `CorrelationData`

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class MeasuredOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public MeasuredOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public PublishObservation sendAttempt(
            String eventId, String attemptId, byte[] jsonBytes) {
        Message msg = MessageBuilder.withBody(jsonBytes)
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId)
                .build();

        CorrelationData correlation = new CorrelationData(attemptId);
        long start = System.nanoTime(); // Monotonic duration trong JVM.
        try {
            rabbitTemplate.send(
                    "orders.events", "orders.created", msg, correlation);

            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);
            long durationNs = System.nanoTime() - start;

            if (correlation.getReturned() != null) {
                return new PublishObservation(
                        "UNROUTABLE", durationNs);
            }
            return new PublishObservation(
                    confirm.isAck() ? "CONFIRMED" : "NACKED",
                    durationNs);
        } catch (Exception uncertain) {
            // Bản mẫu: production phải phân loại ngoại lệ chi tiết,
            // bảo toàn interrupt flag, lưu outbox và theo dõi late confirms.
            return new PublishObservation(
                    "UNKNOWN", System.nanoTime() - start);
        }
    }

    public record PublishObservation(String result, long durationNs) {}
}
```

Code dùng **Java record (Java 16+)** và Spring AMQP có `CorrelationData.getFuture()`. Với Java cũ hơn, thay record bằng một lớp thông thường. Trong production, không nuốt `InterruptedException`: phải giữ interrupt flag, phân loại lỗi routing/permission/connection và không coi mọi exception đều như nhau. **Timeout khi chờ future không hủy publish đã gửi**, nên `UNKNOWN` vẫn có thể được broker xử lý thành công.

### Listener chỉ kết thúc khi nghiệp vụ đã hoàn tất

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MeasuredBillingListener {
    private final BillingService billing;

    public MeasuredBillingListener(BillingService billing) {
        this.billing = billing;
    }

    @RabbitListener(queues = "billing.orders", ackMode = "AUTO")
    public void onOrderCreated(byte[] body) {
        // Phải validate eventId, schema và xử lý idempotent.
        // Hàm chỉ return sau khi transaction business thật sự COMMIT.
        billing.processIdempotently(body);
    }
}
```

Đừng chỉ submit sang thread pool rồi return, vì Spring container có thể ACK trước khi task async commit. Nếu framework hỗ trợ async completion, phải cấu hình đầy đủ và kiểm thử ngữ nghĩa ACK theo phiên bản, hoặc dùng **durable job handoff** trước khi ACK. Lỗi nghiệp vụ cần được phân loại theo error handler/retry/DLX, không nên nuốt rồi return thành công.

## 15. Không đo mất dữ liệu bằng mỗi RabbitMQ metrics

Một số metrics broker rất quan trọng nhưng **không đủ** để chứng minh kết quả nghiệp vụ:

| Broker metric | Nó cho biết | Điểm mù |
| --- | --- | --- |
| `messages_ready` | Số message đang sẵn sàng giao | Không gồm message đã auto-ack/drop/expire hoặc unacked |
| `messages_unacknowledged` | Delivery broker đang chờ consumer ACK | Không nói DB đã commit chưa |
| Publish/confirm rate | Broker nhận và phản hồi publish nhanh đến đâu | Không xác minh business effect |
| Return/unroutable rate | Vấn đề routing được phát hiện qua returns/metrics | Không chứng minh đúng queue business nếu có đích khác |
| Redelivery rate | Dấu hiệu giao lại từ queue | Không đếm mọi duplicate do publisher retry |
| Dead-letter count/DLQ depth | Message lỗi/expire được chuyển/giữ | Không chứng minh DLX chuyển luôn bền vững hoặc đã replay |
| Quorum status/leader changes | Queue có đủ khả năng phục vụ và vừa failover không | Không tự bảo đảm transaction ứng dụng |

**Cách đầy đủ hơn:** đối soát event nguồn, outbox attempts, publisher confirms/returns, queue state, consumer processing records và business system of record. Khi các nguồn số liệu mâu thuẫn, ưu tiên truy tìm **event ID cụ thể** trước khi đổi toàn bộ cấu hình broker.

### An toàn quan sát

Không đưa `eventId`, email, order ID, token hoặc toàn bộ payload làm label của time series metrics vì có thể gây cardinality cao hoặc lộ dữ liệu. Dùng nhãn hữu hạn như `service`, `eventType`, `queueClass`, `result`, `region`; dùng log/tracing có quyền truy cập và retention phù hợp để tra event cụ thể. Không cần dump body để chứng minh một event được ACK.

## 16. Chuẩn hóa các mốc thời gian đo độ trễ

Để time-to-recovery và end-to-end latency có ý nghĩa, định nghĩa timestamp:

| Timestamp | Nguồn gốc | Ý nghĩa |
| --- | --- | --- |
| `source_committed_at` | Transaction DB producer | Mốc xuất phát của event nghiệp vụ |
| `publish_attempt_started_at` | Outbox worker | Bắt đầu một lần thử publish |
| `confirm_observed_at` | Publisher callback | Producer thấy confirm ACK/NACK |
| `consumer_delivery_at` | Consumer | Bắt đầu nhận delivery |
| `business_committed_at` | System of record của subscriber | Kết quả nghiệp vụ đã bền vững |
| `consumer_ack_sent_at` | Consumer | Ứng dụng gửi ACK; không phải bằng chứng broker đã nhận |
| `incident_started_at` | SLI alert/event injection | Mốc đầu phục hồi |
| `recovery_verified_at` | Probe + reconciliation | Mốc hoàn tất phục hồi theo contract |

Không lấy `confirm_observed_at - source_committed_at` làm toàn bộ business latency vì nó bỏ qua backlog và consumer. Khi đo cross-system duration, cần đồng hồ được đồng bộ tốt và ghi sai số. Một phép đo latency trong cùng process nên dùng monotonic timer; event timestamps trong DB phải có timezone nhất quán.

### Khác nhau giữa detection, mitigation và recovery

Một sự cố có thể phát triển:

```text
09:00  Consumer không còn commit invoice (incident starts)
09:03  Alert on business completion lag fires
09:10  Thay consumer instance / khôi phục downstream
09:12  Event mới bắt đầu commit trở lại
09:35  Backlog cũ đã drain và reconciliation hoàn tất
```

- **Detection:** 3 phút.
- **Mitigation:** 10 phút đến khi thay consumer/khôi phục nguyên nhân.
- **New traffic recovered:** 12 phút.
- **Business recovery theo định nghĩa drain+reconciliation:** 35 phút.

Không nên trộn bốn con số này khi báo cáo incident.

## 17. Ma trận kiểm thử fault injection có tiêu chí đỗ/trượt

Các thí nghiệm phải chạy trên **vhost/cluster lab** hoặc môi trường được phép. Mỗi test sử dụng event ID nhân tạo, không dùng thanh toán thật, PII hoặc payload production.

| Thí nghiệm | Tín hiệu cần tạo | Kỳ vọng để PASS | Nếu FAIL |
| --- | --- | --- | --- |
| **Crash sau DB commit, trước publish** | Kill producer sau transaction outbox | Outbox vẫn giữ event; worker phục hồi gửi được | Mất ý định publish |
| **Mất confirm sau khi broker nhận** | Cắt network trong cửa sổ confirm | Attempt UNKNOWN; retry giữ event ID; một business effect | Thiếu recovery hoặc effect trùng |
| **Routing key không khớp** | Publish `orders.unknown` vào topic thiếu binding | Mandatory return/alert, event chưa bị đánh dấu routed | Mất âm thầm |
| **Consumer autoAck crash** | Worker nhận rồi chết trước commit | Test nhận diện mất công việc và đánh dấu thiết kế không đạt | Không phát hiện lỗi |
| **Manual ACK crash trước commit** | Đóng connection trước ACK | Redelivery sau khi broker phát hiện mất connection | Event không phục hồi |
| **Crash sau business commit, trước ACK** | Ngắt connection trước ACK | Redelivery, không tạo effect thứ hai | Duplicate business effect |
| **Queue TTL/length policy** | Cho message expire/overflow | Có policy và cơ chế replay/alert đúng contract | Dữ liệu bị bỏ mà không phát hiện |
| **DLX target lỗi** | Target queue unavailable trong lab | Đánh giá mất/trùng theo strategy, có recovery | Giả định DLQ luôn giữ được |
| **Quorum leader failover** | Dừng một node lab đúng quy trình | Đạt RTO, outbox/consumer phục hồi, không mất committed obligations | RTO/loss SLO vi phạm |
| **Backlog cao sau outage** | Ngưng consumer có kiểm soát rồi mở lại | Drain trong hạn và đúng effect count | Luồng phục hồi chậm/không ổn định |

**PASS phải dựa trên trạng thái DB/event đối soát, không chỉ “process không crash”**. Mỗi test cần lưu số event nguồn, số nghĩa vụ subscriber, số processed unique, số duplicate deliveries, số duplicate effects và các mốc thời gian khôi phục.

## 18. Ví dụ một bài kiểm thử RTO end-to-end

Giả sử yêu cầu:

```text
Workload:
  100 events/s, 2 mandatory subscribers: Billing + Audit
  Producer vẫn có thể commit outbox trong suốt broker outage

Failure model:
  Mất một node RabbitMQ, các node còn lại đủ quorum

Acceptance criteria:
  - Không mất event đã commit và không thể replay.
  - Không có invoice trùng cho cùng business id.
  - Confirm/consume có thể tiến triển lại sau failover.
  - Business recovery ≤ 30 phút.
  - Mọi event quá 5 phút phải được ghi nhận SLO violation.
```

Quy trình:

1. Gửi baseline event ID tuần tự và lưu tập event commit từ database.
2. Bắt đầu đồng hồ sự cố ở thời điểm mất tính năng nghiệp vụ (không chỉ lúc script dừng node).
3. Ghi thời gian publisher connection loss/reconnect, confirms/NACK/UNKNOWN.
4. Theo dõi trạng thái queue quorum/leader và sự thay đổi consumer delivery/ACK.
5. Sau khi node phục hồi, đo tốc độ drain outbox và backlog ở từng subscriber.
6. Đối soát từng event đã commit với processed record của Billing/Audit.
7. Kiểm tra invoice unique key, tổng duplicate attempts, duplicate effects.
8. Đánh dấu `recovery_verified_at` khi các điều kiện business recovery cùng đạt, không chỉ khi broker health xanh.
9. Xuất báo cáo gồm RPO observed, RTO observed, p50/p95/p99 event latency, SLO violations và số UNKNOWN chưa phân loại.

Nếu 10.000 event đã commit, Billing chỉ có 9.999 processed records và event còn lại vẫn có thể replay từ outbox, thì kết luận là **chưa hoàn tất phục hồi/đang trễ**, chưa đủ bằng chứng để gọi **mất không thể khôi phục**. Nếu event không còn bất kỳ nguồn hợp lệ nào và business chưa xử lý, cần ghi là **unrecoverable loss** theo hợp đồng.

## 19. Runbook điều tra khi chỉ số mất/giao trùng tăng

### 19.1. Khi nghi mất event

1. Lấy event ID từ **producer source of truth**, xác nhận transaction đã commit.
2. Kiểm tra outbox còn record/retention không, số attempt và kết quả `CONFIRMED/RETURNED/NACKED/UNKNOWN`.
3. Kiểm tra vhost, exchange type, routing key, binding và alternate exchange; một event có thể route nhầm queue.
4. Kiểm tra queue durable/type, TTL, queue expiry, overflow, delivery limit và sự kiện delete/purge.
5. Kiểm tra publisher confirm/return logs, resource alarms, quorum leader/majority.
6. Kiểm tra consumer ACK mode, redelivery, listener exceptions, DLQ/retention và transaction DB.
7. Đối soát processed marker với business effect; phân loại **late, recoverable, unknown hoặc unrecoverable**.
8. Chỉ replay khi đã xác minh idempotency và chủ sở hữu nghiệp vụ phê duyệt quy trình cần thiết.

### 19.2. Khi số delivery trùng tăng

1. Phân biệt duplicate do **publisher retry**, **consumer redelivery** hay event nguồn thực sự được tạo hai lần.
2. Xác nhận event ID ổn định qua retry; inspect attempt IDs và callback confirms/UNKNOWN.
3. Kiểm tra ACK lost, consumer reconnect, timeout, NACK requeue, prefetch, failover.
4. Kiểm tra `processed_events` unique key và transaction với side effect.
5. Đo **duplicate business effect**, không chỉ tần suất cờ `redelivered`.
6. Nếu xuất hiện thanh toán/hóa đơn trùng, kích hoạt quy trình đối soát/hoàn tác nghiệp vụ, không chỉ chỉnh RabbitMQ.

### 19.3. Khi thời gian phục hồi kéo dài

1. Xác định incident bắt đầu khi nào, và đang đo **infrastructure** hay **business recovery**.
2. Đo tốc độ producer input, outbox publish, queue ingress, consumer processing và backlog drain **ròng**.
3. Kiểm tra worker/prefetch/downstream DB/HTTP rate limits; tăng consumer không luôn tăng throughput.
4. Kiểm tra quorum majority, queue leader, disk/memory alarms và connection blocked.
5. Giới hạn retry storm, xử lý poison messages, ưu tiên event quá hạn theo chính sách an toàn.
6. Xác minh backlog đã giảm về ngưỡng và không còn nghĩa vụ bị bỏ sót trong đối soát.
7. Báo lại nhiều mốc thời gian: detection, broker recovery, new traffic recovery, business recovery.

### Lệnh CLI hỗ trợ

```bash
# Khảo sát topology trong vhost /.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Quan sát các queue và consumer:
rabbitmqctl list_queues -p / name type durable arguments messages_ready messages_unacknowledged consumers
rabbitmqctl list_connections name state channels

# Tình trạng broker và cluster:
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Các tùy chọn, tên cột và metrics hỗ trợ có thể thay đổi theo RabbitMQ release. Dùng Management/Prometheus nếu được bật, kết hợp log/trace và DB đã kiểm soát quyền. Không dump body hay dữ liệu nhạy cảm để tra một event.

## 20. Quy tắc bảo mật khi định nghĩa độ tin cậy

Nhiều pipeline phát hiện dữ liệu “mất” bằng cách replay từ DLQ hoặc outbox. Điều này có thể vô tình **mở rộng thời gian lưu thông tin cá nhân**, lưu nhiều bản message có secret hoặc đưa payload vào log kiểm toán. Vì vậy, khi chốt loss/recovery SLO phải thống nhất:

- Dữ liệu nào thực sự cần giữ để replay: **event ID, schema version, payload reference, checksum** hay toàn bộ body?
- Cơ chế mã hóa dữ liệu lưu ở outbox, queue, DLQ, backup và object storage.
- Quyền `configure/write/read` theo vhost/exchange/queue; không để tool replay có quyền rộng hơn cần thiết.
- Thời hạn retention và quy định xóa dữ liệu, kể cả khi vẫn có SLO khôi phục.
- Truy vết an toàn: hash/ID không nhạy cảm, redaction headers/body, không để token vào routing key.
- Nếu sự kiện đã bị xóa theo yêu cầu tuân thủ hợp lệ, định nghĩa rõ **đây có phải loại trừ được phê duyệt** hay là lỗi bảo đảm giao nhận.

Không dùng mục tiêu “không mất event bằng mọi giá” để giữ dữ liệu nhạy cảm vô hạn trái chính sách. Độ tin cậy và bảo mật/retention phải được thiết kế cùng nhau.

## 21. Các bài tập tình huống

**A — Không confirm không có nghĩa mất:** Publisher gửi `evt-A`, broker lưu vào quorum queue nhưng publisher mất TCP trước confirm. Hệ thống quan sát trạng thái nào? Nếu retry, số delivery và số business effects mong muốn là bao nhiêu?

**B — Queue trống, DB trống:** Consumer dùng AMQP `autoAck=true` rồi crash trước khi ghi DB. Broker queue ready/unacked đều bằng 0. Đây có phải bằng chứng đã xử lý thành công không? Tiêu chí loss nào phát hiện được sự cố?

**C — Hai subscriber:** Có 100 event `orders.created`, Billing xử lý đủ 100, Audit xử lý 90 và 10 nằm trong DLQ. Nếu cả hai là mandatory subscribers, có bao nhiêu nghĩa vụ xử lý? Bao nhiêu event đã mất không thể phục hồi ở thời điểm này nếu DLQ vẫn replay được?

**D — Duplicate delivery nhưng không duplicate invoice:** Billing nhận 1.050 delivery cho 1.000 event khác nhau; có 50 delivery lặp, nhưng unique key ngăn tạo hóa đơn trùng. Tính duplicate delivery fraction và duplicate business effect rate.

**E — RTO báo cáo sai:** Broker hồi phục sau 2 phút, nhưng outbox và queue mất 40 phút drain. Nếu contract yêu cầu backlog và nghiệp vụ hoàn tất mới coi recovery, có được báo RTO 2 phút không?

**F — RPO bằng 0 có điều kiện:** Quorum queue ba thành viên, publisher confirm ACK, nhưng người quản trị purge nhầm queue. Tại sao đây có thể là mất dữ liệu dù có quorum replication? Nguồn replay nào phải còn tồn tại để đạt mục tiêu?

**G — TTL và retention:** Audit queue giữ message tối đa 24 giờ, nhưng SLA xử lý cuối tuần có thể ngừng hai ngày. Những tiêu chí nào mâu thuẫn và cần thay đổi điều gì trước khi chấp nhận triển khai?

**H — Replay sau UNKNOWN:** Outbox retry với event ID mới cho cùng đơn hàng; consumer dedup theo messageId. Vì sao vẫn có invoice trùng? Nên phân biệt event ID với attempt ID thế nào?

**I — Khả năng drain:** Đầu vào là 300 event/s, consumer xử lý ổn định 250 event/s sau broker failover. Liệu backlog có thể giảm mà không thay đổi hệ thống không? Điều kiện nào cần để có business RTO hữu hạn?

**J — Thêm subscriber mới:** Analytics được thêm ngày 15, nhưng kho event nguồn có record từ ngày 1. Có nên coi mọi event ngày 1–14 là “mất ở Analytics” không? Làm sao version hóa nghĩa vụ?

## 22. Câu hỏi tự kiểm tra

1. Vì sao phải xác định **nguồn sự thật** trước khi tính tỷ lệ mất event?
2. Một event chưa xử lý sau deadline có phải chắc chắn mất không? Phân biệt `LATE`, `UNKNOWN`, `RECOVERABLE` và `UNRECOVERABLE_LOSS`.
3. Publisher confirm ACK có chứng minh consumer đã ghi DB chưa?
4. Tại sao `messages_ready=0` và `messages_unacknowledged=0` không chứng minh toàn bộ nghiệp vụ hoàn tất?
5. Phân biệt duplicate publish, duplicate delivery, duplicate processing attempt và duplicate business effect.
6. Vì sao RabbitMQ `redelivered` flag không đo được mọi trường hợp duplicate do publisher retry?
7. Tại sao consumer phải idempotent ngay cả khi publisher dùng outbox và quorum queue?
8. Nếu một event có ba mandatory subscribers, mẫu số nghĩa vụ xử lý được tính thế nào?
9. Khi đo end-to-end latency, mốc bắt đầu và kết thúc nào phản ánh đúng nghiệp vụ?
10. RPO khác RTO ở đâu? Vì sao không hứa RPO=0 một cách vô điều kiện?
11. Broker online sau 5 phút nhưng backlog drain 2 giờ. Bạn báo những recovery metrics nào?
12. Nếu năng lực drain nhỏ hơn input rate, business recovery có thể hoàn tất khi đầu vào không đổi không?
13. SLO 99,9% trong 5 phút có cho phép 0,1% event bị mất vĩnh viễn không?
14. Nếu processed marker commit riêng trước invoice transaction, có thể tạo lỗ hổng mất công việc không?
15. Cần kiểm thử những cửa sổ crash nào để chứng minh idempotency?
16. Vì sao phân tích loss phải tính các trường hợp TTL, DLX, overflow và purge?
17. RTO có thể bị đo sai ra sao khi chỉ quan sát cluster health mà không đo business completion?
18. Tại sao không nên đưa từng event ID vào Prometheus label?
19. Một message đi từ exchange vào nhiều queue; consumer ACK ở queue A có xác nhận queue B xử lý không?
20. Vì sao “0 duplicate delivery” chưa chắc là mục tiêu tốt hơn “0 duplicate business effect” trong at-least-once?

## 23. Tài liệu tham khảo chính thức

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): ranh giới lỗi mạng, broker, publisher và consumer, khả năng phục hồi/at-least-once.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, confirms, delivery tags, redelivery và độc lập hai chiều xác nhận.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, message returns, exchange routing và những kết quả không chắc chắn.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): consensus, replication, delivery limit, failure recovery và dead-letter strategy.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): sự kiện dead-letter, chuyển tiếp và điều kiện/rủi ro khi target không khả dụng.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): theo dõi RabbitMQ, queue/connection/cluster và metrics liên quan.

## 24. Ghi nhớ

**Bảo đảm giao nhận không thể đánh giá chỉ bằng việc RabbitMQ còn chạy, queue đã trống hay publisher nhận confirm ACK.** Trước tiên phải định nghĩa **đơn vị cần bảo vệ**, **subscriber bắt buộc**, **mốc bắt đầu/kết thúc**, **cửa sổ quan sát**, **nguồn replay** và **failure model**. Từ đó mới tính đúng mất không thể khôi phục, vi phạm deadline, duplicate delivery, duplicate business effect và thời gian phục hồi.

Một hệ thống RabbitMQ đáng tin cậy thường chấp nhận **at-least-once delivery** và **UNKNOWN sau lỗi mạng**, nhưng giữ event nguồn trong transactional outbox, dùng publisher confirms/mandatory returns, queue durability/quorum phù hợp, consumer ACK sau commit và idempotency để tránh trùng nghiệp vụ. **RPO bảo vệ mức mất dữ liệu chấp nhận; RTO đo thời gian phục hồi theo tiêu chí đã thống nhất; business recovery phải bao gồm backlog và reconciliation nếu hợp đồng yêu cầu.** Chỉ khi các tiêu chí được kiểm thử bằng crash/failover, đo bằng dữ liệu nguồn–đích và có runbook phản ứng rõ ràng, lời cam kết “không mất dữ liệu, không xử lý trùng, phục hồi nhanh” mới trở thành một tiêu chuẩn kỹ thuật có thể kiểm chứng.
