# Luồng đẩy và luồng kéo dưới góc độ nhận dữ liệu

Một hệ thống thanh toán muốn chuyển các sự kiện `PAID` đến pipeline tổng hợp doanh thu. Có hai cách tổ chức giao tiếp phổ biến:

- **Luồng đẩy (push):** bên phát sự kiện chủ động chuyển dữ liệu đến đầu nhận, chẳng hạn dịch vụ thanh toán gọi **HTTP webhook** khi có giao dịch.
- **Luồng kéo (pull):** bên nhận chủ động hỏi nguồn xem có sự kiện mới hay không, chẳng hạn consumer **poll** một log sự kiện theo partition/offset.

Nhìn bề ngoài, hai cách đều đưa một sự kiện đến bước xử lý Java. Nhưng góc nhìn **nhận dữ liệu** rất khác: bên nào quyết định lúc gửi, bên nào giới hạn tốc độ, ai lưu sự kiện khi đầu nhận bị chậm, khi nào xác nhận đã tiếp nhận, và điều gì xảy ra sau mất kết nối?

Bài thuộc chương **Luồng sự kiện** của module **DATA_PROCESSING**. Ta sẽ dùng ví dụ thanh toán để nối hoạt động nhận dữ liệu với các bước **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** bằng Java Collections và Stream API. Đồng thời, bài phân tích sự khác nhau trong **batch, streaming và xử lý phân tán**, có xét **state, cửa sổ thời gian, backpressure, lỗi, phát lại và đối soát kết quả**.

## 1. Push và pull nói về quyền chủ động ở một ranh giới

**Push** và **pull** mô tả *ai khởi động việc chuyển dữ liệu qua một ranh giới cụ thể*, không mô tả toàn bộ kiến trúc của một hệ thống.

| Câu hỏi | Push | Pull |
| --- | --- | --- |
| Ai chủ động bắt đầu chuyển dữ liệu? | Nguồn/producer hoặc bên trung gian phát | Consumer/đầu nhận gửi yêu cầu |
| Điều gì kích hoạt? | Sự kiện mới, lịch đẩy, thông báo subscription | Lệnh poll, lịch kéo, hoặc yêu cầu đọc tiếp |
| Ai thường điều khiển nhịp nhận trực tiếp? | Nguồn cần tuân theo tín hiệu từ phía nhận | Consumer chọn thời điểm, kích thước batch và số lượt đọc |
| Khi đầu nhận chậm? | Cần backpressure/flow control, buffer có giới hạn, retry hoặc broker | Consumer giảm poll/giảm in-flight; nguồn lưu backlog nếu được thiết kế để giữ |
| Trạng thái đọc thường nằm ở đâu? | Có thể cần tracking delivery/ack/retry ở bên phát | Thường có cursor, checkpoint, offset hoặc continuation token ở bên kéo |
| Ví dụ dễ hình dung | Webhook, event subscription callback | HTTP polling API, consumer đọc broker theo offset |

**Một pipeline có thể đồng thời sử dụng cả hai.** Ví dụ:

```mermaid
flowchart LR
    A["Payment service"] -->|"PUSH webhook"| B["Ingress HTTP"]
    B -->|"Ghi bền vững"| C["Event log / broker"]
    D["Java consumer"] -->|"PULL poll"| C
    C -->|"Batch/records"| D
    D --> E["Validate → dedup → transform → aggregate"]
```

Webhook từ payment service đến ingress là **push**. Consumer lấy bản ghi từ broker là **pull**. Không có mâu thuẫn: mỗi chữ mô tả **một cạnh của pipeline**.

> Đừng đồng nhất “push = thời gian thực, pull = chạy batch”. Một consumer pull có thể dùng **long poll** và nhận dữ liệu với độ trễ thấp; một hệ push cũng có thể gom sự kiện thành batch rồi mới gửi.

### 1.1. Khái niệm “dữ liệu đã đến” cần được định nghĩa

Một sự kiện có thể đã:

1. Đến card mạng hoặc socket;
2. Được HTTP handler hoặc poll client đọc;
3. Được đặt vào hàng đợi RAM;
4. Được ghi bền vững vào log/state store;
5. Được chuẩn hóa/kiểm tra và ra quyết định;
6. Được ghi kết quả nghiệp vụ vào sink;
7. Được checkpoint/commit tiến độ nguồn.

Các mốc này **không tương đương**. Một HTTP response `200 OK` chỉ xác nhận **điều mà hợp đồng của endpoint định nghĩa**, không tự chứng minh sự kiện đã góp vào báo cáo doanh thu. Một consumer tăng offset chỉ cho biết tiến độ đã được ghi nhận theo cơ chế cụ thể; nếu tăng quá sớm, dữ liệu có thể bị mất sau crash.

Để so sánh push và pull công bằng, hãy tách:

- **Delivery:** đưa một bản ghi từ nguồn sang consumer.
- **Durability:** sự kiện đã được lưu ở đâu để phục hồi khi lỗi.
- **Processing:** chuẩn hóa, lọc, dedup, join và tính toán.
- **Acknowledgement/commit:** thông báo phần việc nào đã được hoàn tất.
- **Publication:** kết quả đầu ra nào đã có hiệu lực với bên tiêu thụ.

## 2. Luồng đẩy: nguồn chủ động gửi, đầu nhận phải sẵn sàng

Một kịch bản push điển hình là webhook:

```mermaid
sequenceDiagram
    participant P as Payment producer
    participant I as Ingress API
    participant Q as Durable queue
    participant W as Processing worker
    P->>I: POST event E1 + delivery ID
    I->>I: Xác thực, kiểm tra envelope, giới hạn dung lượng
    I->>Q: Ghi sự kiện bền vững
    Q-->>I: Ghi thành công
    I-->>P: HTTP 2xx: đã nhận theo hợp đồng ingress
    W->>Q: Nhận sự kiện để xử lý
    W->>W: Validate, dedup, tổng hợp
    W->>Q: Xác nhận/commit sau khi lưu hiệu ứng đúng
```

Trong sơ đồ, ingress **chỉ trả thành công sau khi việc nhận bền vững đã được xác nhận**. Đó là một hợp đồng nhận dữ liệu an toàn thường dùng; không phải mọi webhook ngoài thực tế đều làm như vậy.

### 2.1. Ưu điểm của push

- **Ít độ trễ chờ poll** khi producer gửi ngay sau khi sự kiện xuất hiện và mạng thông suốt.
- Không cần gửi yêu cầu định kỳ chỉ để nhận câu trả lời “chưa có dữ liệu”.
- Phù hợp với nguồn bên ngoài chỉ hỗ trợ callback/notification.
- Có thể tách kết nối qua ingress/broker để worker xử lý và mở rộng độc lập.

### 2.2. Các khó khăn của push

- **Burst:** 10.000 sự kiện đến cùng lúc có thể vượt worker, queue, giới hạn kết nối hoặc ngân sách RAM.
- **Đầu nhận không sẵn sàng:** producer cần chính sách retry, backoff và cách giữ payload cho đến khi được xác nhận.
- **Không kiểm soát nguồn ngoài:** mỗi đối tác có giới hạn retry, thời gian timeout và định nghĩa status code riêng.
- **Bảo mật endpoint:** phải xác thực nguồn, kiểm tra chữ ký/token, hạn chế replay và không tin tưởng payload vừa tới.
- **Nhiều delivery:** nếu response thành công bị thất lạc, producer có thể gửi lại cùng một sự kiện.

Push không có nghĩa “nguồn muốn gửi bao nhiêu cũng được”. Một server nhận sự kiện tốt cần **giới hạn kết nối đồng thời, payload size, thời gian xử lý, in-flight và byte đang chờ**, đồng thời báo quá tải theo giao thức.

### 2.3. ACK trong push: nhận được hay xử lý xong?

Giả sử endpoint nhận E1, thêm E1 vào `ArrayDeque` trong RAM rồi lập tức trả `200`. Máy chủ crash trước khi worker xử lý; E1 biến mất khỏi RAM nhưng producer đã được báo thành công. Đây là lỗi **ACK sớm**.

Ba thiết kế thường gặp:

| Hợp đồng phản hồi | Được coi là hoàn thành khi nào? | Điều cần có |
| --- | --- | --- |
| **Đã chuyển vào bộ nhớ** | Server đọc và lưu tạm trong RAM | Chỉ phù hợp khi chủ đích chấp nhận mất dữ liệu |
| **Đã nhận bền vững** | Event được ghi vào durable log/inbox | Worker xử lý async, producer có thể ngừng retry |
| **Đã xử lý nghiệp vụ** | Sink đã ghi hiệu ứng đúng và có thể xác minh | Latency phản hồi dài, timeout/retry phức tạp hơn |

Không được **trả `2xx` trước rồi hy vọng** một hàng đợi chưa bền sẽ không mất điện, nếu hợp đồng yêu cầu không mất sự kiện.

Với webhook HTTP, `429 Too Many Requests` hoặc `503 Service Unavailable` có thể là tín hiệu quá tải **nếu bên gửi có quy tắc retry phù hợp**. Kiểm tra tài liệu/thỏa thuận bên gửi: không phải nguồn webhook nào cũng retry mọi mã lỗi, và độ trễ/backoff có thể khác nhau. Không sử dụng mã lỗi như một hàng đợi bền vững nếu producer không có cam kết giữ và gửi lại.

## 3. Luồng kéo: consumer chủ động hỏi nguồn

Pull thường có hai hình thức:

- **Polling API:** định kỳ gọi endpoint để lấy các bản ghi hoặc phần dữ liệu mới hơn cursor/timestamp.
- **Đọc log/broker:** consumer yêu cầu dữ liệu theo partition/offset, lấy tối đa một lượng dữ liệu trong mỗi lượt và commit tiến độ đã xử lý.

```mermaid
sequenceDiagram
    participant C as Java consumer
    participant B as Event broker
    participant S as Durable sink
    C->>B: poll(partition, offset, maxRecords)
    B-->>C: batch E1, E2, E3
    C->>C: Validate + dedup + aggregate
    C->>S: Ghi state/kết quả theo checkpoint
    S-->>C: Ghi thành công
    C->>B: Commit offset phù hợp
    C->>B: poll(next offset, maxRecords)
```

### 3.1. Ưu điểm của pull

- Consumer chủ động quyết định **kích thước batch**, số công việc đồng thời và tần suất lấy.
- Dễ **tạm dừng nhận thêm** khi CPU, state hoặc sink bị quá tải, nếu nguồn lưu backlog đủ lâu.
- Có thể replay một phạm vi từ **offset/cursor** đã lưu nếu nguồn hỗ trợ retention và đọc lại.
- Phù hợp cho ingest nhiều partition, micro-batch, backfill hoặc consumer nhóm theo khóa.

### 3.2. Các khó khăn của pull

- **Empty polls:** hỏi quá thường xuyên gây tốn request và CPU khi ít sự kiện; hỏi quá thưa tăng độ trễ.
- **Quản lý cursor/offset:** sai một đơn vị, bỏ qua khoảng offset hoặc commit sớm có thể mất dữ liệu; commit muộn có thể dẫn đến phát lại.
- **Retention:** nếu consumer chậm lâu hơn thời gian dữ liệu được giữ, một số log có thể không còn đủ dữ liệu để replay.
- **Pagination/rate limit:** cursor API có thể hết hạn, trang có bản ghi bị thêm/xóa trong lúc phân trang hoặc dữ liệu không có thứ tự ổn định.
- **Lỗi phân vùng:** một partition chậm hoặc một khóa nóng có thể làm độ trễ tăng mặc dù tổng throughput hệ thống vẫn tốt.

### 3.3. Polling ngắn, long polling và luồng kết nối dài

| Cơ chế | Cách nhận | Lưu ý |
| --- | --- | --- |
| Short polling | Gửi request theo chu kỳ, nguồn trả ngay | Có thể nhiều response rỗng và độ trễ giữa các kỳ poll |
| Long polling | Gửi request, nguồn đợi đến khi có dữ liệu/timeout | Giảm empty polls; vẫn là consumer chủ động yêu cầu |
| Server-Sent Events | Client mở kết nối; server phát event trên kết nối đó | Xét trên kết nối đã mở, server **đẩy** dữ liệu; cần xử lý reconnect và cursor |
| WebSocket | Hai chiều sau handshake | Cần xét **ai chủ động phát từng message**; không mặc nhiên toàn kết nối là push hoặc pull |
| Reactive Streams / Flow | Publisher phát theo số phần tử Subscriber đã yêu cầu | Kết hợp **delivery kiểu push** với **backpressure dựa trên demand** |
| Broker consumer poll | Consumer yêu cầu batch theo position | Broker lưu log và cung cấp cơ chế theo dõi tiến độ tùy sản phẩm |

Trong Java, `java.util.concurrent.Flow` định nghĩa giao thức publisher/subscriber có `Subscription.request(n)`. Nguồn có thể **gọi `onNext` để đẩy**, nhưng chỉ theo **demand** được subscriber yêu cầu. Đó là ví dụ phản chứng cho ý nghĩ “push chắc chắn không thể backpressure”.

Ngược lại, consumer pull gọi `poll` không có nghĩa nó đã áp dụng backpressure end-to-end: producer khác vẫn có thể ghi dữ liệu vào broker nhanh hơn consumer đọc, làm **lag tăng**.

## 4. Push và pull không quyết định bảo đảm delivery

Một sự kiện E1 có thể được phát nhiều lần hoặc bị mất trong **cả hai mô hình**, tùy cơ chế ACK, lưu trữ, retry và commit.

### 4.1. At-most-once, at-least-once, exactly-once effect

| Cách hiểu | Cách vận hành điển hình | Đánh đổi |
| --- | --- | --- |
| **At-most-once delivery** | Xác nhận/bỏ qua tiến độ trước khi hiệu ứng bền vững hoàn tất | Không nhân bản theo đường delivery đó, nhưng có thể mất |
| **At-least-once delivery** | Chỉ xác nhận khi đã xử lý đủ an toàn; lỗi có thể phát lại | Không mất trong phạm vi retention/retry được bảo đảm, nhưng có thể trùng |
| **Exactly-once processing effect** | Dedup/transaction/state+sink+source progress phối hợp đúng | Hiệu ứng logic xuất hiện một lần; không có nghĩa network chỉ truyền một lần |

**Exactly-once không phải tính chất tự động của push hay pull.** Nếu webhook gửi lại E1 do timeout, hoặc consumer đọc lại E1 sau crash trước commit, đầu xử lý phải ngăn một giao dịch được cộng hai lần.

### 4.2. Phải phân biệt ba định danh

```text
sourceRef          = orders-webhook/request-0082
deliveryAttemptId  = attempt-3
businessEventKey   = (tenantId=T1, eventId=E1)
```

- `sourceRef` truy vết bản ghi đến từ đâu; offset có thể là source reference của log.
- `deliveryAttemptId` có thể thay đổi mỗi lần phát lại **cùng sự kiện**.
- `businessEventKey` là định danh logic mà pipeline dùng để chống cộng trùng nếu hợp đồng bảo đảm ổn định.

**Không dedup theo HTTP request ID nếu mỗi retry tạo request ID mới.** Cũng không được dedup chỉ theo `eventId` khi nhiều tenant có thể tạo cùng ID. Nếu nguồn gửi hai payload khác nhau cho cùng một event key, cần tách **xung đột phiên bản** khỏi **duplicate cùng nội dung**.

### 4.3. Tình huống crash và quyết định ACK

```text
A. Nhận E1
B. Chuẩn hóa, dedup
C. Cộng vào state
D. Ghi snapshot kết quả hoặc durable state
E. Commit offset / trả ACK
```

Nếu crash **trước D**, cần có cách đọc lại E1; state RAM chưa được chốt không thể tự cứu. Nếu crash **sau D nhưng trước E**, E1 có thể được gửi lại; khi đó phải biết **E1 đã có hiệu lực ở D** để tránh cộng lần nữa.

Các cách giải quyết có thể dùng **transaction** gắn kết state và tiến độ, **inbox/outbox**, idempotent upsert theo khóa/phiên bản, hoặc trạng thái dedup bền vững đi cùng output. `HashSet` trong RAM chỉ là ví dụ thuật toán, **không đủ bảo đảm sau restart**.

## 5. Backpressure, queue và giới hạn tài nguyên

Giả sử nguồn tạo `1.200 sự kiện/giây`, phía xử lý chỉ hoàn thành `900 sự kiện/giây`:

```text
inputRate = 1200/s
processingRate = 900/s
backlogGrowth ≈ max(0, 1200 - 900) = 300/s
after 5 minutes ≈ 300 × 300 = 90.000 events
```

Đây là ước lượng cho tốc độ đều; lưu lượng thực có thể bùng phát và một số bản ghi tốn thời gian xử lý hơn nhiều. Nếu mỗi event trong queue chiếm trung bình 600 byte đã tính sơ bộ cả payload/object, 90.000 bản ghi có thể chiếm khoảng **54 MB**, chưa kể overhead khác, dedup state, join buffer, GC và checkpoint.

### 5.1. Push: giới hạn in-flight và trả quyền nhận

Một cổng nhận push nên:

1. Giới hạn **kết nối đồng thời**, request size, payload byte và số sự kiện chờ.
2. Xác thực request, kiểm tra schema/envelope ở bước thích hợp.
3. Khi nhận đủ, ghi event vào **durable queue** hoặc xử lý/commit trực tiếp theo hợp đồng.
4. Khi đầy, phát tín hiệu backpressure (demand, quota, protocol flow control) hoặc trả phản hồi quá tải theo thỏa thuận.
5. Giữ metric: rejected admission, queue depth, backlog, tuổi chờ và tỉ lệ retry.

**Queue đầy không phải lý do hợp lệ để âm thầm loại giao dịch đã được chấp nhận.** `offer()` trả `false` phải được xử lý. Nếu không giữ được bản ghi mà vẫn trả thành công, đó có thể là mất dữ liệu.

### 5.2. Pull: giảm lượt đọc mà không làm mất offset

Consumer pull có thể điều chỉnh:

- `maxRecords`, `maxBytes` và số request/partition đang xử lý;
- Số worker xử lý, tốc độ ghi sink và cơ chế queue giữa poll và processor;
- Tần suất poll, thời gian long poll, tốc độ tiếp nhận theo quota nguồn;
- Thời điểm commit **sau xử lý bền vững**, không commit khi chỉ mới nhận vào RAM.

Một nguồn log có retention giới hạn sẽ trở thành nút rủi ro nếu consumer liên tục chậm: backlog trên broker có thể vượt retention. Vì vậy, **pull dễ điều tiết lượt nhận hơn nhưng không được phép bỏ qua bài toán công suất và tuổi backlog**.

### 5.3. Bộ đệm hữu hạn không chỉ đếm phần tử

Giới hạn `1000 bản ghi` chưa đủ nếu một bản ghi có thể chứa payload 30 MB. Nên đặt **cả giới hạn theo số lượng, byte, chiều dài trường, số khóa state, dung lượng pending join và concurrency**.

Nếu một nguồn yêu cầu thời gian phản hồi thấp nhưng sink rất chậm, tách ingress và worker bằng broker bền vững có thể giúp chống burst. Tuy nhiên, broker không phải kho vô hạn: cần theo dõi dung lượng, retention và rate end-to-end.

## 6. Hợp đồng sự kiện dùng chung cho push và pull

Không nên để đường push và pull tạo hai ý nghĩa doanh thu khác nhau chỉ vì transport khác. Sau khi **nhận an toàn**, cùng một pipeline nghiệp vụ nên xử lý:

```text
Envelope:
  sourceSystem / sourceRef / partition / offset (nếu có)
  deliveryAttemptId
  tenantId, eventId, eventTime, ingestedAt
  schemaVersion, payload, integrity/authentication metadata

Domain:
  status: PAID | CANCELLED
  amountVnd: số nguyên không âm
  businessDay: LocalDate(eventTime at Asia/Ho_Chi_Minh)
  groupKey: (businessDay, tenantId)
```

`ingestedAt` cho biết khi đầu nhận thấy một sự kiện; `eventTime` chỉ thời điểm nghiệp vụ xảy ra. Hai đồng hồ có thể rất khác nhau khi mạng gián đoạn hoặc consumer có backlog. **Không được dùng ngày nhận thay ngày sự kiện** nếu dashboard được định nghĩa theo event time.

### 6.1. Nhận khác với chấp nhận vào chỉ số

Sau parsing/normalization và kiểm tra:

```text
RECEIVED
  ├─ ACCEPTED_UNIQUE ─┬─ INCLUDED_BY_RULE  (PAID)
  │                  └─ EXCLUDED_BY_RULE  (CANCELLED)
  ├─ DUPLICATE_DELIVERY                 (cùng event key/nội dung)
  └─ REJECTED                           (sai schema, amount, ID xung đột...)
```

Trong ví dụ này, các nhánh loại trừ nhau tại cùng một phạm vi:

```text
received = acceptedUnique + duplicateDeliveries + rejected
acceptedUnique = includedByRule + excludedByRule
sum(group.count) = includedByRule
sum(group.sum) = sum(amountVnd của các included events)
```

Nếu còn `PENDING_REFERENCE`, `RETRYING` hay bản cập nhật revision, phương trình số lần nhận phải bổ sung nhánh hoặc phân định thời điểm chốt phù hợp. **REJECTED nghiệp vụ** (đã có quyết định cách ly theo hợp đồng) khác **lỗi hạ tầng tạm thời**: khi chưa ghi được audit/quarantine, không thể coi bản ghi đã xử lý an toàn chỉ vì parse thất bại.

### 6.2. Thứ tự: offset không phải event time

- Log thường bảo đảm **thứ tự vị trí trong một partition**, không tự đảm bảo thứ tự thời gian giữa mọi partition.
- Webhook từ nhiều nguồn có thể đến **không theo thứ tự sự kiện xảy ra**.
- Batch poll có thể nhận một phần theo cursor nhưng các worker xử lý **song song** và hoàn thành khác thứ tự.
- Nếu hai bản ghi là revision của cùng đơn, dùng **revision/version hoặc quy tắc phân xử**; không mặc định “bản nhận cuối cùng là đúng” khi dữ liệu đến lệch.
- Sắp xếp output theo event time là một bước xử lý riêng, không phải bảo đảm mặc định của cơ chế push hoặc pull.

## 7. Java 17: hai cách nhận, một kết quả nghiệp vụ

Ví dụ dưới đây dùng **cùng 10 lượt delivery** để mô phỏng:

1. **Push:** nguồn lần lượt chuyển delivery vào `ArrayDeque` có capacity 2. Khi queue đầy, demo **xử lý một delivery đang chờ trước khi nhận tiếp**; số lần gặp giới hạn được đếm thành `backpressureSignals`.
2. **Pull:** consumer đọc các delivery từ một danh sách giả lập log theo **batch tối đa 3 bản ghi**, rồi ghi nhận cursor sau khi xử lý trọn batch.
3. Hai nhánh dùng cùng `normalize()` và `IngestionState`; cùng nhận một sự kiện gửi trùng ở timestamp khác biểu diễn nhưng cùng `Instant`, một amount sai và một event key xung đột.
4. So sánh tập nhóm, số đếm và tổng tiền để chứng minh rằng **khác kiểu delivery không bắt buộc làm khác kết quả nghiệp vụ**.

**Đây là mô phỏng trong một JVM, không phải một máy chủ HTTP, broker, state store hay giao thức ACK bền vững.** Queue và cursor chỉ ở RAM. Đối với dữ liệu thật, nguồn phải có cơ chế giữ và phát lại, việc công bố kết quả và checkpoint phải phối hợp bền vững. Ví dụ chủ ý **không chạy build/QA chuyên môn** trong bước viết bài.

### 7.1. Bộ dữ liệu

Trong 10 lượt nhận:

| Delivery | Tenant/eventId | Status | Tiền VND | Quyết định |
| ---: | --- | --- | ---: | --- |
| 1 | T1/E1 | PAID | 100 | ACCEPTED |
| 2 | T1/E2 | PAID | 200 | ACCEPTED |
| 3 | T1/E3 | CANCELLED | 300 | ACCEPTED nhưng EXCLUDED |
| 4 | T2/E1 | PAID | 50 | ACCEPTED, cùng eventId nhưng tenant khác |
| 5 | T1/E4 | PAID | 75 | ACCEPTED, thuộc ngày 28/11 |
| 6 | T1/E5 | PAID | -5 | REJECTED: tiền âm |
| 7 | T1/E2 | ` paid ` | 200 | DUPLICATE: cùng Instant sau chuẩn hóa |
| 8 | T2/E2 | PAID | 25 | ACCEPTED |
| 9 | T1/E6 | PAID | 125 | ACCEPTED |
| 10 | T1/E1 | PAID | 101 | REJECTED: ID xung đột với delivery 1 |

Đầu ra đúng: **7 sự kiện hợp lệ duy nhất**, trong đó **6 PAID** đóng góp **575 VND**, **1 CANCELLED** bị loại theo quy tắc; **1 duplicate**, **2 rejected**. Các sự kiện được gom theo ngày nghiệp vụ Việt Nam và tenant.

### 7.2. Chương trình độc lập

Lưu nội dung sau thành `PushPullReceivingDemo.java` khi tự thực hành:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class PushPullReceivingDemo {
    static final ZoneId BUSINESS_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    static final int PUSH_QUEUE_CAPACITY = 2;
    static final int PULL_BATCH_SIZE = 3;

    record Raw(String tenant, String eventId, String status,
               String amountVnd, String eventTime) {}
    record Delivery(int sourceOffset, Raw payload) {
        String sourceRef() { return "sample-log#" + sourceOffset; }
    }
    record EventKey(String tenant, String eventId) {}
    record Event(EventKey key, String status, BigDecimal amountVnd,
                 Instant eventTime, LocalDate businessDay) {}
    record GroupKey(LocalDate day, String tenant)
            implements Comparable<GroupKey> {
        @Override public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0 ? byDay : tenant.compareTo(other.tenant);
        }
    }
    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(count + other.count, sum.add(other.sum));
        }
    }
    record Decision(String sourceRef, String kind, String reason) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String reason) { super(reason); }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenant(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        return new Event(
            new EventKey(tenant, id), status, amount, time,
            time.atZone(BUSINESS_ZONE).toLocalDate()
        );
    }

    static final class IngestionState {
        final Map<EventKey, Event> unique = new LinkedHashMap<>();
        final Map<GroupKey, Stats> groups = new TreeMap<>();
        final List<Decision> audit = new ArrayList<>();
        long received, accepted, duplicate, rejected, included, excluded;

        void consume(Delivery delivery) {
            received++;
            Event event;
            try {
                event = normalize(delivery.payload());
            } catch (DataProblem ex) {
                rejected++;
                audit.add(new Decision(
                    delivery.sourceRef(), "REJECTED", ex.getMessage()));
                return;
            }

            Event previous = unique.putIfAbsent(event.key(), event);
            if (previous != null) {
                if (previous.equals(event)) {
                    duplicate++;
                    audit.add(new Decision(
                        delivery.sourceRef(), "DUPLICATE", "SAME_EVENT"));
                } else {
                    rejected++;
                    audit.add(new Decision(
                        delivery.sourceRef(), "REJECTED",
                        "CONFLICTING_EVENT_ID"));
                }
                return;
            }

            accepted++;
            audit.add(new Decision(
                delivery.sourceRef(), "ACCEPTED", "VALID_UNIQUE"));
            if (!event.status().equals("PAID")) {
                excluded++;
                return;
            }
            included++;
            GroupKey group = new GroupKey(
                event.businessDay(), event.key().tenant());
            groups.merge(group, new Stats(1, event.amountVnd()), Stats::plus);
        }

        long groupedCount() {
            return groups.values().stream().mapToLong(Stats::count).sum();
        }
        BigDecimal groupedSum() {
            return groups.values().stream().map(Stats::sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
        void checkInvariants() {
            if (received != audit.size()
                    || received != accepted + duplicate + rejected
                    || accepted != unique.size()
                    || accepted != included + excluded
                    || included != groupedCount()) {
                throw new IllegalStateException(
                    "INGESTION_RECONCILIATION_FAILED");
            }
        }
    }

    record PushResult(IngestionState state,
                      int peakQueueSize, int backpressureSignals) {}
    record PullResult(IngestionState state, int polls,
                      int committedExclusiveOffset) {}

    static PushResult simulatePush(List<Delivery> source) {
        ArrayDeque<Delivery> pending = new ArrayDeque<>();
        IngestionState state = new IngestionState();
        int peak = 0;
        int backpressureSignals = 0;

        for (Delivery delivery : source) {
            if (pending.size() == PUSH_QUEUE_CAPACITY) {
                // Giả lập nguồn chờ khi ingress hết chỗ:
                // xử lý một delivery trước khi cho phép nhận thêm.
                backpressureSignals++;
                state.consume(pending.removeFirst());
            }
            pending.addLast(delivery);
            peak = Math.max(peak, pending.size());
        }
        while (!pending.isEmpty()) {
            state.consume(pending.removeFirst());
        }
        return new PushResult(state, peak, backpressureSignals);
    }

    static PullResult simulatePull(List<Delivery> source) {
        IngestionState state = new IngestionState();
        int nextOffset = 0;
        int committedExclusive = 0;
        int polls = 0;

        while (nextOffset < source.size()) {
            int end = Math.min(
                nextOffset + PULL_BATCH_SIZE, source.size());
            // Giả lập poll một đoạn log cố định theo vị trí.
            for (int pos = nextOffset; pos < end; pos++) {
                state.consume(source.get(pos));
            }
            // Chỉ là biến mô phỏng: chưa có durable checkpoint.
            committedExclusive = end;
            polls++;
            nextOffset = end;
        }
        return new PullResult(state, polls, committedExclusive);
    }

    static void assertEquivalent(
            IngestionState pushed, IngestionState pulled) {
        pushed.checkInvariants();
        pulled.checkInvariants();
        if (pushed.received != pulled.received
                || pushed.accepted != pulled.accepted
                || pushed.duplicate != pulled.duplicate
                || pushed.rejected != pulled.rejected
                || pushed.included != pulled.included
                || pushed.excluded != pulled.excluded
                || !pushed.groups.equals(pulled.groups)
                || pushed.groupedSum().compareTo(pulled.groupedSum()) != 0) {
            throw new IllegalStateException("PUSH_PULL_MISMATCH");
        }
    }

    static void report(String mode, IngestionState state) {
        System.out.printf(
            "%s received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d sum=%s%n",
            mode, state.received, state.accepted,
            state.duplicate, state.rejected,
            state.included, state.excluded,
            state.groupedSum().toPlainString());
    }

    public static void main(String[] args) {
        List<Raw> data = List.of(
            new Raw("T1", "E1", "PAID", "100",
                "2026-11-28T17:01:00Z"),
            new Raw("T1", "E2", "PAID", "200",
                "2026-11-28T17:02:00Z"),
            new Raw("T1", "E3", "CANCELLED", "300",
                "2026-11-28T17:03:00Z"),
            new Raw("T2", "E1", "PAID", "50",
                "2026-11-28T17:04:00Z"),
            new Raw("T1", "E4", "PAID", "75",
                "2026-11-28T16:59:00Z"),
            new Raw("T1", "E5", "PAID", "-5",
                "2026-11-28T17:05:00Z"),
            new Raw("T1", "E2", " paid ", "200",
                "2026-11-29T00:02:00+07:00"),
            new Raw("T2", "E2", "PAID", "25",
                "2026-11-28T17:08:00Z"),
            new Raw("T1", "E6", "PAID", "125",
                "2026-11-28T17:10:00Z"),
            new Raw("T1", "E1", "PAID", "101",
                "2026-11-28T17:01:00Z")
        );
        List<Delivery> deliveries = IntStream.range(0, data.size())
            .mapToObj(i -> new Delivery(i, data.get(i)))
            .collect(Collectors.toList());

        PushResult push = simulatePush(deliveries);
        PullResult pull = simulatePull(deliveries);
        assertEquivalent(push.state(), pull.state());

        if (push.state().received != 10
                || push.state().accepted != 7
                || push.state().duplicate != 1
                || push.state().rejected != 2
                || push.state().included != 6
                || push.state().excluded != 1
                || push.state().groupedSum()
                    .compareTo(new BigDecimal("575")) != 0
                || push.peakQueueSize() > PUSH_QUEUE_CAPACITY
                || push.backpressureSignals() != 8
                || pull.polls() != 4
                || pull.committedExclusiveOffset() != 10) {
            throw new IllegalStateException("EXAMPLE_EXPECTATION_FAILED");
        }

        report("PUSH", push.state());
        System.out.printf(
            "PUSH peakQueue=%d capacity=%d backpressure=%d%n",
            push.peakQueueSize(), PUSH_QUEUE_CAPACITY,
            push.backpressureSignals());
        report("PULL", pull.state());
        System.out.printf(
            "PULL polls=%d batchSize=%d committedExclusive=%d%n",
            pull.polls(), PULL_BATCH_SIZE,
            pull.committedExclusiveOffset());
        pull.state().groups.forEach((key, stats) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenant(), stats.count(),
                stats.sum().toPlainString()));
        System.out.println("RECONCILIATION=PASS");
    }
}
```

Chạy thử khi thực hành ở môi trường Java 17:

```text
javac PushPullReceivingDemo.java
java PushPullReceivingDemo
```

**Kết quả dự kiến:**

```text
PUSH received=10 accepted=7 duplicate=1 rejected=2 included=6 excluded=1 sum=575
PUSH peakQueue=2 capacity=2 backpressure=8
PULL received=10 accepted=7 duplicate=1 rejected=2 included=6 excluded=1 sum=575
PULL polls=4 batchSize=3 committedExclusive=10
2026-11-28 | T1 | count=1 sum=75 VND
2026-11-29 | T1 | count=3 sum=425 VND
2026-11-29 | T2 | count=2 sum=75 VND
RECONCILIATION=PASS
```

**Diễn giải:**

- `T1/E2` ở delivery 7 có status khác cách viết nhưng cùng giá trị chuẩn hóa và cùng `Instant` với delivery 2, nên được xem là **DUPLICATE**, không cộng thêm 200 VND.
- `T2/E1` không trùng `T1/E1` vì khóa logic có cả tenant.
- Delivery 6 có amount âm và delivery 10 có cùng key `T1/E1` nhưng tiền khác; cả hai là **REJECTED** theo hợp đồng ví dụ.
- Sự kiện `CANCELLED` hợp lệ nhưng không thuộc doanh thu; không được gộp vào nhánh dữ liệu lỗi.
- Sự kiện `T1/E4` xảy ra lúc `16:59Z` nên vẫn thuộc **ngày 28/11 ở Việt Nam**, dù phần lớn sự kiện khác thuộc ngày 29.
- Queue push chưa từng vượt 2 phần tử; 8 lần tiếp theo sau khi queue đã đầy làm mô phỏng phải **xử lý trước rồi mới tiếp nhận**.
- Pull dùng batch 3,3,3,1 và cập nhật `committedExclusive=10`: trong mô hình đánh số 0–9, vị trí **10 là ranh giới kế tiếp chưa đọc**, không phải một delivery đã được xử lý.

### 7.3. Những giới hạn của chương trình minh họa

Chương trình **không làm HTTP request, không đọc Kafka, không ghi database**; cả nguồn `List`, queue và `Map` đều tồn tại trong bộ nhớ. Nó không bảo đảm **không mất dữ liệu sau crash**, dù in ra `RECONCILIATION=PASS`. Đây chỉ là kiểm tra **logic xử lý hai đường nhận trên cùng một tập hữu hạn**.

Trong sản xuất, phải thiết kế ít nhất:

- Durable inbox/log cho push; nguồn có retry và tín hiệu admission minh bạch.
- Consumer progress/offset có liên hệ với state và sink đã ghi bền vững.
- Dedup bền vững và chính sách replay horizon/TTL; nếu nguồn có **revision**, không dùng xử lý conflict đơn giản như ví dụ.
- Giới hạn theo byte và payload, authentication, checksum, timeouts, dead-letter/quarantine có nguồn truy vết.
- Flow control thật giữa nhiều luồng/worker; ví dụ `ArrayDeque` không thread-safe và không thích hợp để dùng chung không đồng bộ trong server đa luồng.
- Trạng thái `Map` và `audit` trong demo tăng theo số event/khóa. Với nguồn lớn phải thay bằng state store, batch checkpoint, partition và retention phù hợp.

### 7.4. Từ Collections/Stream API đến nguồn thật

`List.stream()`, `map/filter` và `Collectors.groupingBy` là công cụ mạnh khi tập đang xử lý **hữu hạn và vừa bộ nhớ**. Nhưng gọi `toList()` hoặc `collect(...)` trên một stream không giới hạn sẽ không tạo kết quả toàn cục “lúc nào cũng sẵn” như một engine streaming có state/window.

Để nhận **push** thật, adapter có thể đặt sự kiện vào **bounded durable handoff** trước khi ACK. Để nhận **pull** thật, adapter có thể poll từng batch, đưa vào cùng hàm `normalize/consume` và commit sau khi sink/state được xác nhận. Những phần còn lại của pipeline có thể dùng **chung logic nghiệp vụ** thay vì tạo hai thuật toán xử lý tiền khác nhau.

## 8. Event time, cửa sổ và dữ liệu đến muộn

Thời điểm **nhận** không quyết định sự kiện thuộc cửa sổ nào nếu chỉ số dùng **event time**.

Ví dụ cửa sổ tumbling:

```text
window A = [10:00, 10:05)
window B = [10:05, 10:10)

E1.eventTime   = 10:03
E1.ingestedAt  = 10:12 (đầu nhận khôi phục sau ngắt kết nối)

E1 thuộc window A theo event time,
không phải window B chỉ vì nhận trễ.
```

Trong **push**, webhook có thể bị retry sau vài phút. Trong **pull**, consumer có thể bị lag 10 phút vì sink chậm rồi mới đọc lại một offset cũ. **Cả hai** có thể tạo dữ liệu đến muộn hoặc không theo thứ tự thời gian. Không gán sự kiện sang cửa sổ mới chỉ để che độ trễ vận hành.

### 8.1. Cửa sổ và watermark

- **Event time:** thời điểm nghiệp vụ được ghi trong sự kiện, cần parse timezone/offset chính xác.
- **Processing time:** lúc worker thực sự xử lý; thay đổi khi retry hoặc backlog.
- **Ingestion time:** lúc một ranh giới nhận ghi nhận sự kiện; có thể khác processing time.
- **Watermark:** ước lượng tiến độ event time mà engine dùng để quản lý thời điểm phát kết quả và dọn state; không phải bằng chứng tuyệt đối rằng sẽ không còn sự kiện cũ.
- **Allowed lateness:** khoảng xử lý bổ sung cho dữ liệu đến muộn; phải đi cùng chính sách cập nhật/retract/quarantine.

Nếu cửa sổ `[10:00,10:05)` đã phát `count=10, sum=500` nhưng E1 từ 10:03 đến lúc 10:12:

1. Nếu chính sách còn cho phép cập nhật, cần **tính lại trạng thái** cửa sổ và phát **upsert hoặc changelog delta** theo cùng khóa/phiên bản.
2. Nếu cửa sổ đã được chốt và state dọn, có thể cần **batch backfill** hoặc tuyến xử lý late-event riêng; không cộng E1 sang cửa sổ 10:10.
3. Consumer downstream phải phân biệt **snapshot mới** với **delta thay đổi**. Cộng cả snapshot cũ lẫn snapshot mới như hai nhóm khác nhau sẽ nhân đôi số liệu.

### 8.2. Backpressure tác động đến lateness

Thời gian chờ ở push queue và pull broker làm tăng khoảng cách giữa event time và processing time. Nếu chỉ đo latency trong worker mà không tính queue lag, dashboard có thể báo “xử lý 5 ms” trong khi sự kiện thực tế đã chờ 30 phút.

Vì thế nên đo **end-to-end event-time lag**, lag theo partition/tenant, tuổi bản ghi chờ và tỉ lệ late. Nếu watermark dừng tiến vì một partition không có dữ liệu, cần cơ chế **idle partition handling** theo tính năng/giả định engine; không tự giả định toàn hệ đã vượt qua timestamp chỉ vì một partition chạy nhanh.

### 8.3. Push/pull và nhóm dữ liệu liên tục

Một lời gọi:

```java
var groups = finiteBatch.stream()
    .collect(java.util.stream.Collectors.groupingBy(
        Event::businessDay));
```

chỉ tạo kết quả sau khi **tập hữu hạn đã kết thúc**. Trong streaming thực sự, phải duy trì keyed state và window, cập nhật dần theo sự kiện đã nhận; không chờ “hết tất cả sự kiện” trong một luồng vô hạn. Đối với một batch đã chốt từ nguồn pull, ta có thể `groupingBy` trên batch rồi merge partial theo khóa, **nhưng không được coi mỗi batch là một nhóm cuối cùng độc lập** nếu khóa xuất hiện ở nhiều batch.

## 9. Tổ chức batch, streaming và phân tán

### 9.1. Batch/micro-batch từ nguồn pull

Một ETL có thể chạy mỗi 5 phút:

```text
checkpoint trước: offset 100
poll được: offsets [100..149]
validate + transform + aggregate / ghi partial
commit output và checkpoint mới: nextOffset=150
```

Phải thống nhất **ranh giới half-open `[100,150)`** trong logic đọc, xử lý và commit. Nếu job lỗi giữa chừng, replay từ ranh giới đã commit có thể phát lại một số record; cách ghi partial/sink phải idempotent. Nếu source trả trang theo `nextPageToken` thay vì offset số, cần lưu token và snapshot/consistency contract tương ứng.

**Micro-batch không tự biến pull thành batch-only**: một hệ streaming có thể poll nhiều lần mỗi giây, và một job batch có thể nhận dữ liệu từ nguồn push đã đệm vào inbox.

### 9.2. Nhận push trong hệ phân tán

Nhiều ingress replica giúp cân bằng yêu cầu HTTP, nhưng cần bảo đảm:

- Một `eventId` có thể được gửi tới **bất kỳ replica nào**; dedup không thể chỉ nằm trong `HashSet` RAM của từng replica.
- Một nguồn retry sang replica khác vẫn phải sinh **một hiệu ứng logic**.
- Retry/ACK cần cùng trạng thái bền vững với queue/sink, tránh phản hồi thành công rồi làm mất payload.
- Nếu có yêu cầu thứ tự theo khóa, phải thiết kế route theo `(tenantId,orderId)` hoặc revision; load balancer HTTP không tự tạo thứ tự nghiệp vụ.
- Mỗi replica phải có quota/limit, còn tổng hệ thống phải có chính sách chống quá tải và vận hành khi broker/sink không sẵn sàng.

### 9.3. Nhận pull từ nhiều partition

Consumer group có thể chia các partition để tăng song song. Điều quan trọng:

- `offset` thường thuộc **một partition**; không dùng một offset toàn cục cho nhiều partition.
- Khi partition được chuyển chủ (rebalance), consumer cũ phải kết thúc/ghi nhận state phù hợp; consumer mới tiếp tục từ checkpoint chính thức.
- Cùng business key nên có **cơ chế partitioning** hoặc trạng thái nhất quán để revision của một thực thể không bị áp sai thứ tự.
- Nếu một partition bị poison record và không thể tiến, không được lặng lẽ commit vượt nó mà không có quyết định xử lý lỗi và audit.
- Nếu checkpoint của nhóm phụ thuộc đầu ra của nhiều partition, chỉ công bố kết quả tương ứng **một ranh giới nhất quán**.

### 9.4. Không mặc nhiên kỳ vọng thứ tự toàn cục

Giả sử partition 0 có `E1(eventTime=10:05)`, partition 1 có `E2(eventTime=10:01)`. Consumer poll partition 0 trước có thể xử lý E1 trước E2. Điều này **không chứng minh nguồn hỏng**: poll/arrival order và event-time order là hai khái niệm.

Nếu kết quả yêu cầu thứ tự toàn cục cho một snapshot hữu hạn, phải có bước sắp xếp hoặc merge theo comparator. Nếu là stream vô hạn, không thể chờ sự kiện nhỏ nhất trong tương lai vô hạn; phải định nghĩa **cửa sổ, watermark và giới hạn lateness**.

## 10. Cân nhắc bảo mật và khả năng quan sát

### 10.1. Webhook/push không được coi payload là đáng tin

Với ingress nhận từ bên ngoài:

- Xác thực đối tác qua **HMAC/chữ ký, mTLS hoặc cơ chế được thống nhất**; xử lý xoay vòng khóa và thay đổi phiên bản giao thức.
- Chữ ký phải được kiểm tra trên **nội dung gốc và quy tắc canonicalization chính xác** mà bên gửi quy định; parse rồi serialize lại có thể thay đổi byte và làm xác minh sai.
- Kiểm tra timestamp/nonce nếu giao thức có, giới hạn cửa sổ replay và dùng khóa idempotency; **chữ ký hợp lệ không chứng minh delivery chưa từng nhận**.
- Giới hạn payload size, depth và định dạng; từ chối content không đạt schema và không log token/bí mật hoặc toàn bộ dữ liệu nhạy cảm.
- Phân biệt **authentication failure** với **data validation failure**; phản hồi và retention khác nhau theo chính sách bảo mật.

Một webhook có chữ ký đúng nhưng `amountVnd=-5` vẫn **không hợp lệ về nghiệp vụ** trong schema chỉ cho tiền không âm. Ngược lại, một sự kiện nghiệp vụ có cấu trúc đúng nhưng chữ ký sai **không nên được xử lý như dữ liệu tin cậy**.

### 10.2. Pull phải bảo vệ cursor, token và quyền đọc

Consumer pull thường lưu credential, cursor/offset, subscription/group identity và checkpoint. Cần:

- Quyền tối thiểu cho topic/API, TLS và bảo vệ secret ở nơi phù hợp.
- Tránh log access token, payload nhạy cảm, thông tin khách hàng không cần thiết.
- Phát hiện cursor hết hạn, offset nằm ngoài retention, snapshot thay đổi giữa các trang.
- Ghi lại nguồn, partition, offset, lần thử và version để có thể đối soát.
- Áp dụng rate limit/backoff theo API thay vì request vô hạn khi gặp `429`.

Không được xem `offset` là một định danh event **ổn định xuyên mọi nguồn**, hoặc dùng `offset` của partition này để dedup event thuộc partition khác.

## 11. Xử lý lỗi: quyết định tiếp tục, retry hay dừng

Một pipeline cần phân loại lỗi **trước** khi chọn ACK, retry hoặc commit offset.

| Sự cố | Push nên làm gì? | Pull nên làm gì? | Bất biến cần giữ |
| --- | --- | --- | --- |
| Bản ghi đúng nhưng **gửi lại** | ACK lại sau khi xác nhận đã có hiệu ứng phù hợp | Dedup trước cộng, commit đúng tiến độ | Cùng event key không làm doanh thu tăng hai lần |
| Payload sai schema hoặc tiền âm | Cách ly/audit theo hợp đồng rồi ACK hay phản hồi lỗi có chủ đích | Ghi quarantine bền vững rồi commit nếu đã xử lý lỗi xong | Received được đối soát với rejected |
| Cùng event ID nhưng dữ liệu xung đột | Không chọn ngẫu nhiên delivery sau; đưa vào nhánh conflict | Tương tự, không ghi đè bừa state | Không âm thầm đổi doanh thu |
| Network timeout **sau** khi server nhận | Producer có thể retry cùng logical ID | Poll có thể phải lấy lại batch sau lỗi kết nối | Idempotency xử lý delivery trùng |
| Broker hoặc durable inbox lỗi | Ngừng ACK thành công; phản hồi quá tải/lỗi theo contract | Dừng/giảm poll, retry khi phục hồi | Không nói đã nhận bền vững khi chưa ghi |
| Sink viết thất bại | Không chốt hiệu ứng/ACK vượt checkpoint | Không commit offset vượt phần đã xử lý an toàn | Không mất dữ liệu hoặc nhân đôi do retry |
| Queue đầy | Flow control, trả quá tải có chính sách, buffer bền | Giảm poll/in-flight, giữ backlog ở broker | Không drop im lặng |
| Một partition có poison record | Chặn hoặc chuyển DLQ theo quy tắc, có audit | Xử lý/quarantine bền vững trước khi tiến offset | Không bỏ gap không dấu vết |
| Reference/join service tạm lỗi | Durable pending/retry; không tự gán UNKNOWN_CUSTOMER | Tạm dừng hoặc retry batch liên quan | Lỗi kỹ thuật không hóa thành lỗi nghiệp vụ |
| Reference thật sự thiếu trong snapshot hoàn chỉnh | Áp chính sách `REJECTED/PENDING` đã chốt | Tương tự | Phân biệt không khớp với lỗi hạ tầng |
| Consumer chạy chậm hơn producer | Điều tiết, mở rộng, giảm overhead và bảo vệ durable queue | Tối ưu batch/concurrency; theo dõi retention và lag | Giữ dữ liệu trong phạm vi cam kết |

### 11.1. Retry không có giới hạn cũng là lỗi thiết kế

Nếu một payload sai schema bị retry vô hạn, sự kiện sẽ liên tục chiếm tài nguyên mà không bao giờ thành công. Ngược lại, một lỗi mạng thoáng qua có thể phục hồi sau vài giây; đưa nó vào DLQ ngay cũng gây mất dữ liệu vận hành.

Một retry policy tốt phân biệt **lỗi có thể phục hồi** và **lỗi dữ liệu không thể tự biến thành đúng**; đặt giới hạn số lần, backoff có jitter, giới hạn tuổi chờ và nguồn audit. Nếu sau thời hạn vẫn chưa xử lý được, phải có cách quản lý **DLQ/replay** mà không phá vỡ idempotency hoặc thứ tự theo khóa.

### 11.2. ACK/DLQ cũng phải có dấu vết

Nếu một bản ghi sai tiền được cách ly, việc commit offset hoặc trả ACK chỉ an toàn khi **quyết định cách ly đã được ghi bền** theo hợp đồng; nếu không, có thể bỏ qua bản ghi mà không còn bằng chứng tại sao.

Khi replay từ DLQ, dùng lại **logical event identity** và ghi nguồn/replay run ID, không tự tạo ID mới khiến cùng giao dịch được nhận như sự kiện hoàn toàn khác.

## 12. Chọn mô hình nhận cho từng tình huống

| Nhu cầu | Thường chọn | Vì sao | Cần bổ sung |
| --- | --- | --- | --- |
| SaaS thanh toán chỉ cung cấp webhook | **Push** đến ingress | Nguồn chủ động thông báo | Xác thực chữ ký, durable inbox, dedup, retry |
| Log bền vững có consumer group và offset | **Pull** từ broker | Consumer điều khiển batch, replay | Checkpoint, retention, lag, partition ownership |
| Giao diện cần thông báo nhanh qua kết nối đang mở | **Push** trên SSE/WebSocket phù hợp | Server phát cập nhật khi có dữ liệu | Reconnect, resume cursor, giới hạn in-flight |
| Đồng bộ lịch sử API theo trang | **Pull** | Cần cursor, pagination, snapshot | Backfill, gap detection, rate limit |
| Đối tác gửi burst lớn, worker nội bộ có tốc độ khác | **Push ingress → broker → pull worker** | Tách admission khỏi xử lý | Durable ACK, quota, capacity và end-to-end lag |
| Hệ thống telemetry cho phép mất một phần theo hợp đồng | Push/pull tùy giao thức | Có thể áp sampling | Công bố sampling/error và metric drop |
| Sổ cái/tài chính yêu cầu đối soát chính xác | Cả hai đều được nếu thiết kế đúng | Delivery mode không quyết định tính đúng | Immutable source, idempotency, audit, reconcile |

**Không nên chọn chỉ dựa trên latency mong muốn.** Một push trực tiếp vào dịch vụ quá tải có thể chậm hoặc mất dữ liệu hơn pull từ log được vận hành tốt. Ngược lại, pull dùng interval 1 phút sẽ có độ trễ polling không cần thiết khi nguồn hỗ trợ long poll. Cần cân nhắc quyền kiểm soát nguồn, tính bền, replay, lưu lượng burst, vận hành, bảo mật và ngân sách xử lý.

## 13. Quan sát và đối soát end-to-end

Để biết lỗi nằm ở cách nhận hay logic xử lý, cần metric cả ở **nguồn**, **ranh giới ingress/consumer** và **output**:

| Metric | Ý nghĩa | Dấu hiệu bất thường |
| --- | --- | --- |
| `source_emitted_count` | Số logical events/deliveries nguồn đã phát theo phạm vi | Không khớp với những gì nguồn cam kết |
| `push_requests_total/status` | Yêu cầu push theo status code | Nhiều timeout/429/503 |
| `push_ack_latency` | Thời gian nhận và xác nhận | Đầu nhận chậm, queue hoặc storage lỗi |
| `pull_poll_count`, `empty_poll_count` | Số lượt kéo và poll rỗng | Poll quá dày hoặc nguồn ít dữ liệu |
| `pull_batch_records/bytes` | Số lượng/byte mỗi lần poll | Batch quá lớn, GC hoặc sink chậm |
| `inflight_records/bytes` | Số event đang chờ trong RAM | Gần budget; nguy cơ mất khi crash |
| `broker_lag_records`, `oldest_unprocessed_age` | Backlog và tuổi bản ghi chưa xử lý | Vượt retention hoặc SLO |
| `accepted_unique`, `duplicate_delivery` | Số sự kiện được nhận thật so với phát lại | Duplicate tăng sau mất kết nối |
| `rejected_by_reason`, `quarantine_write_failures` | Lỗi dữ liệu và tính bền của tuyến lỗi | Không thể commit an toàn |
| `checkpoint_age`, `commit_failures` | Tiến độ bền vững của consumer | Replay hoặc gap tăng |
| `event_time_lag_p95/p99`, `late_event_count` | Chậm so với thời điểm nghiệp vụ | Window phát sai hoặc sửa nhiều |
| `output_group_count/sum`, `reconciliation_diff` | Count, tiền và lệch so với nguồn | Nhân đôi, bỏ sót, lỗi join/group |

### 13.1. Đối soát phải dùng cùng phạm vi

Không so `sourceEmittedToday` với `consumerProcessedToday` nếu “today” bên nguồn theo UTC, bên consumer theo `Asia/Ho_Chi_Minh`, hoặc consumer còn backlog từ ngày trước. Cần chốt:

```text
sourceSnapshot / partitionOffsetVector
schemaVersion, filterRuleVersion, dedupRuleVersion
referenceSnapshot, eventTimeZone, windowVersion
sinkCheckpoint / outputVersion

received = acceptedUnique + duplicates + rejected [+ pending...]
acceptedUnique = included + excluded
sum(group.count) = included (với tumbling/nhóm không nhân đóng góp)
sum(group.sum) = sum(included.amountVnd)
```

Nếu source có nhiều partition, offset vector phải phản ánh **đúng tập delivery đã xử lý**. Trong streaming có window chồng nhau, một sự kiện có thể góp vào nhiều cửa sổ nên công thức group count cần tính tới membership. Nếu join một–nhiều, phải kiểm soát bội số, không lấy nguyên công thức bảo toàn count mà bỏ qua nhân cặp.

### 13.2. Kiểm thử biên cần có

| Trường hợp | Điều phải kiểm tra |
| --- | --- |
| Nguồn không có sự kiện | Pull không vòng nóng vô hạn, push ingress vẫn sẵn sàng |
| Push burst vượt capacity | Có backpressure/429/queue bền, không ACK rồi drop |
| Pull batch cuối không đủ `maxRecords` | Xử lý hết và commit đúng ranh giới |
| Mất response push thành công | Sender retry nhưng logical effect chỉ tính một lần |
| Crash sau sink write trước offset commit | Consumer phát lại không cộng trùng |
| Schema sai hoặc payload quá lớn | Từ chối/cách ly có audit, không nuốt lặng lẽ |
| Trùng event ID xuyên tenant | Hai key hợp lệ riêng biệt |
| Cùng key/revision nhưng payload xung đột | Conflict policy, không tùy tiện chọn bản đến sau |
| Hai partition đến khác thứ tự event time | Vẫn nhóm theo event time đúng |
| Dữ liệu đến muộn sau window đã phát | Upsert/retraction/backfill đúng hợp đồng |
| Consumer lag vượt retention | Phát hiện và xử lý gap/rebuild, không báo đủ dữ liệu |
| Rebalance partition trong khi đang xử lý | Không có hai owner commit hiệu ứng mâu thuẫn |
| DLQ được replay sau khi sửa schema | Không mất dấu vết và không tính trùng |
| Webhook signature đúng nhưng nội dung sai | Vẫn phải kiểm tra schema/nghiệp vụ |

## 14. Bài tập vận dụng

**Bài 1 — Phân loại từng ranh giới.** Payment service gọi webhook vào ingress, ingress ghi event vào broker, consumer dùng `poll` đọc log, dashboard nhận thông báo qua WebSocket. Hãy phân loại push/pull **ở từng cạnh**, và nói rõ vì sao không thể gán một nhãn push/pull duy nhất cho toàn hệ.

**Bài 2 — Backpressure.** Producer tạo 1.200 event/s, consumer xử lý 900 event/s. Sau 5 phút hàng đợi tăng thêm khoảng bao nhiêu bản ghi nếu không điều tiết? Nếu một queue RAM chỉ chứa 20.000 event, nên làm gì ở trường hợp push và pull để không âm thầm mất sự kiện?

**Bài 3 — Thời điểm ACK.** Webhook đã được đặt vào `ArrayDeque` nhưng chưa ghi log bền vững. Server trả `200` rồi bị mất điện. Vì sao producer có thể không retry? Hãy đề xuất một giao thức ACK/durable inbox an toàn hơn.

**Bài 4 — Cursor và retry.** Pull batch offsets `[100,150)`, xử lý và ghi output thành công nhưng crash trước khi commit next offset 150. Sau restart, cùng batch được đọc lại. Làm thế nào giữ hiệu ứng một lần? Vì sao commit offset 150 trước khi ghi output cũng nguy hiểm?

**Bài 5 — Thứ tự và event time.** Một sự kiện xảy ra 10:03 đến lúc 10:12 do push retry; một consumer khác đọc từ broker sự kiện xảy ra 10:07 ngay lúc 10:07. Nếu chỉ số theo window event time 5 phút, mỗi sự kiện thuộc cửa sổ nào? Đầu nhận có thể dùng thứ tự arrival để tính đúng hay không?

**Bài 6 — Dedup.** Hai sự kiện có cùng `eventId=E1` nhưng ở tenant T1 và T2; sau đó nguồn gửi lại `T1/E1` với `deliveryAttemptId` khác. Chọn khóa dedup nào? Nếu cùng `T1/E1` nhưng amount khác, vì sao không được coi là duplicate đơn giản?

**Bài 7 — Chọn kiến trúc.** Một đối tác chỉ có webhook, lưu lượng tăng gấp 20 trong ngày hội mua sắm, còn worker tổng hợp có giới hạn. Hãy chọn giữa push trực tiếp vào worker, push qua durable inbox rồi pull nội bộ, hoặc polling API đối tác không hỗ trợ. Giải thích quyết định qua backpressure, ACK, replay và lag.

**Bài 8 — Phân tán và offset.** Consumer có 3 partition với tiến độ `p0=110, p1=95, p2=240`. Vì sao không đủ để lưu một offset `240` cho toàn job? Nếu p1 bị chậm, việc đối soát output với nguồn phải chọn phạm vi thế nào?

**Bài 9 — Java demo.** Với 10 delivery của ví dụ, tính tay `received`, `acceptedUnique`, `duplicate`, `rejected`, `included` và `sum`. Tại sao mô phỏng push có 8 lần gặp queue đầy? Tại sao pull có 4 polls và cursor cuối là 10? Việc `RECONCILIATION=PASS` đã chứng minh durability hay exactly-once sau crash chưa?

**Gợi ý đối chiếu:** Bài 1: payment→ingress push, consumer→broker pull, dashboard qua WebSocket nhận message do server đẩy; bài 2 backlog tăng khoảng **90.000 event**, phải điều tiết hoặc giữ backlog bền; bài 3 ACK RAM có thể làm mất dữ liệu, cần xác nhận ghi durable; bài 4 phải phối hợp sink/state và offset, không commit sớm; bài 5 thuộc `[10:00,10:05)` và `[10:05,10:10)`; bài 6 khóa `(tenantId,eventId)` và conflict riêng; bài 7 push→broker→pull worker thường là cách tách tải phù hợp khi nguồn chỉ có webhook; bài 8 cần vector offset; bài 9 `10=7+1+2`, `7=6+1`, tổng **575 VND**, số lượt queue đầy **8**, pull có **4 batch**, cursor kế tiếp **10**, nhưng demo chưa có durability.

### Ghi nhớ

- **Push** là nguồn chủ động chuyển dữ liệu; **pull** là đầu nhận chủ động yêu cầu dữ liệu. Hai hình thức có thể **cùng tồn tại trong một pipeline** và không tự quyết định tốc độ, độ bền hay bảo đảm delivery.
- **ACK, durable handoff, cursor/offset và retry** cần một hợp đồng nhất quán. Chỉ nhận vào RAM chưa đủ để báo sự kiện đã được lưu an toàn; phát lại phải đi kèm idempotency.
- **Push vẫn có backpressure**, pull vẫn có thể bị backlog vượt retention. Cả hai cần giới hạn theo bản ghi/byte, capacity planning và giám sát end-to-end lag.
- **Event time khác processing/ingestion time**; push retry hoặc pull lag đều có thể tạo sự kiện đến muộn. Cần watermark, allowed lateness, window state và đường cập nhật/bù phù hợp.
- Trong batch, streaming và phân tán, chỉ số cuối phải được **chuẩn hóa, lọc, chống trùng, join, group và đối soát trên cùng tập dữ liệu/phiên bản**. Chọn push hay pull là quyết định giao tiếp; tính đúng vẫn phụ thuộc thiết kế dữ liệu, state và commit.
