# Bảo đảm ít nhất một lần (at-least-once)

> **Chương:** Bảo đảm kết quả  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Phân biệt batch, streaming và xử lý phân tán; quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa chính xác **at-least-once** ở các phạm vi **delivery, xử lý state và hiệu ứng ở sink**, phân biệt nó với **at-most-once** và **exactly-once**.
2. Giải thích vì sao **chỉ xác nhận offset/ACK sau khi xử lý** giúp tránh bỏ qua thông điệp khi consumer lỗi nhưng có thể làm **nhận lại và áp dụng trùng**.
3. Phân tích các **crash window**: trước xử lý, sau cập nhật state, sau sink commit, trước ACK, và thời điểm checkpoint không tương thích.
4. Thiết kế **idempotent effect** dựa trên event ID, business revision, unique constraint, upsert, transaction, output change ID hoặc transactional outbox, thay vì chỉ tin vào số lần delivery.
5. Viết ví dụ **Java 17** cố ý làm consumer lỗi **sau khi ghi sink nhưng trước khi ACK**, khôi phục từ offset cũ và so sánh sink append thuần với sink có idempotency.
6. Xử lý **batch/micro-batch, stateful aggregation, join, dedup, cửa sổ event time và correction**, giữ state đúng qua ranh giới chunk/partition/worker.
7. Thiết kế **retry, backoff, poison event, DLQ/quarantine, TTL dedup, backpressure, checkpoint và tái cân bằng** để không mất dữ liệu nghiệp vụ khi có lỗi.
8. Thiết lập metric, bất biến, test crash/replay và đối soát **count, sum, source offsets, event IDs, output revisions**.

## 2. Bài toán: một sự kiện thanh toán được giao lại

Một pipeline DATA_PROCESSING nhận sự kiện thanh toán từ **nhật ký nguồn có thể đọc lại**. Với từng sự kiện hợp lệ, pipeline cần:

- Validate schema, mã tài khoản, đơn vị VND, event time.
- Chỉ đưa **CAPTURED** vào KPI đã thu; **FAILED** không tạo đóng góp tiền thu.
- Dedup theo định danh nghiệp vụ phù hợp, trong ví dụ này là **eventId** của các sự kiện CAPTURED đã xác nhận.
- Gom theo **(accountId, phút UTC từ occurredAt)**.
- Ghi trạng thái/kết quả rồi xác nhận tiến trình đọc của nguồn.
- Khi consumer chết và chạy lại, vẫn tính đúng các khoản thu.

Ví dụ nguồn có **sáu bản ghi ở một partition**, offset từ 0 đến 5:

| Offset | eventId | accountId | Loại | occurredAt (UTC) | amountVnd |
| ---: | --- | --- | --- | --- | ---: |
| 0 | E01 | A | CAPTURED | 10:00:05 | 100000 |
| 1 | E02 | A | CAPTURED | 10:00:45 | 50000 |
| 2 | E03 | B | CAPTURED | 10:00:50 | 70000 |
| 3 | E04 | A | FAILED | 10:01:05 | 30000 |
| 4 | E05 | B | CAPTURED | 10:01:20 | 20000 |
| 5 | E06 | A | CAPTURED | 10:01:35 | 30000 |

Tất cả mốc thời gian thuộc **29/11/2026 UTC**. Trong tập này **không có business correction hay refund**. Mỗi eventId đại diện một sự kiện nguồn duy nhất; eventId E03 có thể được **giao lại do lỗi**, chứ không trở thành giao dịch thứ hai.

Kết quả nghiệp vụ đúng khi xử lý đủ nguồn một lần về **hiệu ứng**:

| GroupKey | count CAPTURED | sumVnd |
| --- | ---: | ---: |
| A / 10:00 UTC | 2 | 150000 |
| A / 10:01 UTC | 1 | 30000 |
| B / 10:00 UTC | 1 | 70000 |
| B / 10:01 UTC | 1 | 20000 |
| **Tổng** | **5** | **270000** |

Bất biến:

\[
6\ \text{source records}=5\ \text{CAPTURED}+1\ \text{FAILED}.
\]

\[
100000+50000+70000+20000+30000
=270000\ \text{VND}.
\]

**Tình huống lỗi:** consumer đã đưa E03 (+70000) vào sink nhưng chết **trước khi xác nhận offset 2**. Sau khi khởi động lại, nguồn có thể giao **lại E03**.

- Nếu sink chỉ **append rồi SUM** mà không nhận diện E03 đã được áp dụng, KPI có thể thành **340000 VND**.
- Nếu sink cho **một hiệu ứng nghiệp vụ E03** dù xử lý lại, tổng vẫn là **270000 VND**.
- Cả hai consumer có thể đang tuân thủ **at-least-once delivery** của nguồn; khác biệt nằm ở **idempotency của việc áp dụng hiệu ứng**.

Đây là vấn đề trung tâm: **“ít nhất một lần” nói về không bỏ sót cơ hội xử lý khi retry, không hứa rằng chỉ có một lần thực thi hoặc chỉ có một hiệu ứng ở sink.**

## 3. Định nghĩa at-least-once theo đúng phạm vi

### 3.1. Nghĩa cơ bản

Trong phạm vi một nguồn có **dữ liệu được giữ bền vững và còn trong thời hạn lưu**, một cơ chế at-least-once cố gắng bảo đảm rằng mỗi thông điệp thuộc phạm vi đã nhận sẽ được giao/xử lý **một lần hoặc nhiều lần** cho tới khi được xác nhận thành công theo contract.

Khi gặp lỗi có thể khôi phục, cơ chế thường:

1. Không đánh dấu thông điệp hoàn tất trước khi hoàn tất công việc thuộc phạm vi yêu cầu.
2. Nếu consumer dừng trước khi ACK/checkpoint, nguồn giữ quyền **giao lại** thông điệp.
3. Khi consumer hoạt động trở lại, đọc từ vị trí **chưa được xác nhận**.
4. Do không biết chắc side effect bên ngoài đã xảy ra hay chưa, một event có thể được xử lý **hai lần**.

At-least-once **không** có nghĩa dữ liệu luôn được xử lý thành công vô điều kiện: nguồn có thể mất do retention, cấu hình không bền vững, không còn consumer, lỗi dữ liệu vĩnh viễn, giới hạn retry hoặc vi phạm SLA. Phải nêu rõ **giả định về độ bền nguồn, khả năng khôi phục, phạm vi ACK và chính sách lỗi**.

### 3.2. Giao ít nhất một lần khác hiệu ứng đúng một lần

Có thể tách thành ba lớp:

| Lớp bảo đảm | Câu hỏi | Điều at-least-once có thể cho |
| --- | --- | --- |
| **Delivery** | Consumer có thể nhận E03 mấy lần? | Ít nhất một, có thể nhiều |
| **Processing/state** | Hàm transform hoặc state update chạy mấy lần? | Có thể chạy lại sau restart |
| **External effect** | Database/HTTP/sink đã được thay đổi mấy lần? | Có thể bị áp dụng lặp nếu không có biện pháp riêng |

Đừng viết “pipeline là at-least-once nên thanh toán chắc chắn chỉ được cộng một lần”. At-least-once delivery thường đòi hỏi **idempotency/dedup ở tầng effect** nếu nghiệp vụ chỉ cho phép một đóng góp.

### 3.3. So sánh ba mức bảo đảm phổ biến

| Mô hình | Xử lý thất bại giữa compute và ACK | Rủi ro chính | Đòi hỏi bổ sung |
| --- | --- | --- | --- |
| **At-most-once** | Tiến trình có thể được xác nhận trước khi xử lý xong | **Mất** event/effect | Chỉ phù hợp nơi chấp nhận mất |
| **At-least-once** | Chưa ACK → nguồn có thể giao lại | **Trùng** execution/effect | Idempotency/retry/state |
| **Exactly-once effect** | Replay vẫn tạo đúng một hiệu ứng logic | Cần phối hợp transaction/checkpoint/sink | Phạm vi và giao thức chứng minh rõ |

Exactly-once processing ở **một engine** không tự suy ra exactly-once **ở database, file hoặc HTTP API bên ngoài**. Có các kiến trúc đạt hiệu ứng một lần theo contract bằng transactional sink, idempotency key, versioned upsert hoặc atomic state/offset processing; phải đánh giá **toàn pipeline**.

### 3.4. Không nhầm “event” với “delivery”

- **Event**: một thông tin nghiệp vụ được định danh, ví dụ E03 đại diện thanh toán của B.
- **Delivery attempt**: một lần nguồn chuyển event đến worker. Cùng E03 có thể có hai attempts.
- **Processing attempt**: một lần business handler thực thi.
- **Effect**: thay đổi được consumer/sink quan sát, ví dụ thêm một record vào bảng hoặc tăng tổng tiền.
- **ACK/commit progress**: dấu mốc rằng consumer cho phép nguồn coi một phạm vi đã xử lý, không cần giao lại theo cơ chế thường.

Một event có thể có **2 deliveries, 2 handler executions nhưng chỉ 1 accepted effect**, nếu sink kiểm soát idempotency đúng.

## 4. ACK, offset, checkpoint và thứ tự thao tác

### 4.1. Xác nhận trước khi xử lý: nguy cơ mất

Một trình tự nguy hiểm nếu nghiệp vụ yêu cầu không mất:

~~~text
Nhận E03 ở offset 2
ACK/commit offset 2
Consumer crash
Chưa ghi E03 vào sink
Restart bắt đầu sau offset 2
=> E03 có thể không được xử lý lại: MẤT đóng góp.
~~~

Đây là lý do cách **ACK trước hiệu ứng bền vững** thường không phù hợp cho pipeline at-least-once yêu cầu xử lý thành công trước khi đánh dấu hoàn tất.

### 4.2. Xác nhận sau khi xử lý: nguy cơ nhận lại

~~~text
Nhận E03 ở offset 2
Ghi E03 vào sink thành công
Consumer crash trước ACK/commit offset 2
Restart từ offset 2
Nhận E03 lần nữa
=> At-least-once giúp không bỏ qua E03,
   nhưng sink phải ngăn E03 tạo hiệu ứng lần hai.
~~~

Quy tắc **ACK sau sink commit** thường tránh cửa sổ mất do ACK sớm. Nhưng nó **không đóng** cửa sổ trùng khi sink đã commit mà ACK chưa lưu.

### 4.3. Bảng crash window

| Điểm xảy ra lỗi | Trạng thái đã xảy ra | Hành vi khi restart | Rủi ro nếu không bảo vệ |
| --- | --- | --- | --- |
| Trước nhận | Chưa có event ở consumer | Nguồn tiếp tục giao | Thường chưa có effect |
| Đã nhận, chưa áp dụng | Event chưa tạo effect | Giao lại từ vị trí cũ | Cần retry cho tới khi đủ điều kiện |
| Sau tính toán in-memory, trước sink | State tạm có thể mất | Tính lại | Nếu checkpoint source đi trước sẽ mất |
| Sau ghi sink, trước ACK | Sink có effect | Event có thể được giao lại | **Double apply** |
| Sau ACK nhưng sink chưa commit | Tiến trình nguồn đi trước effect | Event có thể không được giao lại | **Lost apply** |
| Sau sink commit và ACK | Event đã hoàn tất trong phạm vi | Bình thường không giao lại | Vẫn cần xử lý replay ngoài dự kiến và restore/version |
| Giữa nhiều sink độc lập | Một sink xong, sink khác chưa | Retry một phần hoặc cả pipeline | Một nơi trùng, nơi khác thiếu |

Bảng mô tả **mô hình đơn giản**, không phải bảo đảm của mọi broker/engine. Các hệ hỗ trợ transaction/offset-in-transaction có thể phối hợp ranh giới khác; phải xác minh contract cụ thể.

### 4.4. Offset là một vị trí theo partition

Với một nguồn phân vùng như Kafka:

- Offset có nghĩa **trong một partition**, không phải số thứ tự toàn hệ thống.
- Có thể có nhiều in-flight records/partitions nên không được commit vượt qua **lỗ hổng xử lý chưa xong** trong cùng partition.
- Các API có quy ước commit offset khác nhau: chẳng hạn commit position có thể là **offset kế tiếp cần đọc**, không phải offset cuối vừa hoàn tất.
- Ví dụ Java ở mục 7 dùng biến **lastAckedOffset** cho mô hình học tập, **không phải lời gọi Kafka API thật**.

Nếu offset 5 hoàn tất nhưng offset 4 chưa được ghi an toàn, commit một vị trí nói rằng “đã xử lý hết tới 5” có thể làm **bỏ qua offset 4** sau restart. Với concurrency, cần theo dõi tiến trình **liên tục, không có lỗ hổng** hoặc dùng checkpoint engine hỗ trợ.

### 4.5. ACK message không nhất thiết tương đương transaction của nghiệp vụ

- Với queue/broker, ACK có thể chỉ xác nhận **delivery**.
- Với file/source snapshot, tiến trình có thể là **file ID, byte offset, record index hoặc partition cursor**.
- Với micro-batch, checkpoint có thể mô tả **một tập offsets của nhiều partitions**.
- Với stream window, checkpoint còn phải lưu **keyed state, timers và output progress**.
- Với HTTP/Webhook, nguồn có thể retry khi timeout trước hoặc sau khi server đã tạo effect.

Hãy tách **“đã đọc”**, **“đã áp dụng state”**, **“sink đã commit”**, **“nguồn đã được ACK”** trong logging và thiết kế.

## 5. Những cách tránh trùng hiệu ứng nghiệp vụ

### 5.1. Idempotency: áp dụng lại không làm đổi kết quả cuối

Một thao tác `f` idempotent nếu về **hiệu ứng logic đã chốt**:

\[
f(f(x))=f(x).
\]

Ví dụ:

- **UPSERT** một bản ghi E03 theo **khóa bất biến** với payload xác định: gọi lại cùng payload thường không tạo bản ghi thứ hai.
- **SET total = 270000** với revision đúng và snapshot đúng: phát lại cùng revision có thể cho cùng kết quả.
- **ADD total += 70000**: **không** idempotent. Phát lại khiến tổng tăng tiếp.
- **Gửi email/thanh toán lần hai** qua API không có idempotency key: có thể tạo tác dụng lần hai dù handler của bạn là thread-safe.

Idempotency phải có **phạm vi**: theo eventId, business entity/revision, outputKey hoặc changeId. Chọn sai khóa có thể bỏ nhầm event hợp lệ hoặc cộng trùng khi retry.

### 5.2. Unique event key ở sink

Ví dụ nguồn CAPTURED append-only và eventId là một sự kiện không đổi:

~~~text
Sink bảng canonical_events:
  PRIMARY KEY (source_namespace, event_id)

Khi nhận E03:
  INSERT canonical event E03
  Nếu đã có E03 cùng payload:
      coi là replay, không insert/cộng thêm
  Nếu đã có E03 nhưng khác payload:
      báo conflict; không âm thầm xem như duplicate
~~~

Bảng các **event canonical duy nhất** có thể làm nguồn tính SUM/COUNT khi cần hoặc làm đầu vào materialized aggregate. Nếu thêm một marker ID vào bảng rồi cập nhật summary ở bảng khác, hai bước đó phải **cùng transaction** hoặc có giao thức bù/khôi phục; nếu không crash giữa chừng có thể làm mất đóng góp.

### 5.3. Upsert tổng thay thế thay vì cộng delta thiếu khóa

Một output aggregate có thể là:

~~~text
Key = (accountId, minuteStartUtc)
Value = (count, totalVnd, outputRevision, sourceCut)
Mode = UPSERT (thay thế giá trị tổng cũ)
~~~

Khi consumer nhận revision 7 rồi revision 7 lần nữa, effect có thể không đổi. Khi nhận revision 6 trễ hơn, sink phải **không cho stale version ghi đè** revision 7. Khi nhận revision 8, đó là **tổng mới thay thế**, không phải một khoản cộng thêm.

Nếu output là delta:

~~~text
ChangeId=C101, GroupKey=B/10:00, delta=+70000
~~~

sink phải áp dụng `C101` **tối đa một lần**, ngay cả khi network timeout khiến producer gửi lại. Không dùng UUID mới mỗi lần retry làm idempotency key vì mỗi lần retry sẽ trông như thay đổi khác.

### 5.4. Transaction gộp dedup marker với aggregate update

Một ý tưởng gần với hệ SQL transactional, không phụ thuộc dialect cụ thể:

~~~text
BEGIN TRANSACTION

  INSERT processed_event(namespace, event_id, fingerprint)
      với UNIQUE(namespace, event_id)

  Nếu INSERT thật sự tạo bản ghi mới:
      UPDATE group_total của account/minute
          count += 1, totalVnd += amount

  Nếu đã tồn tại cùng fingerprint:
      Không cộng lại

  Nếu trùng ID nhưng fingerprint khác:
      Báo CONFLICT và rollback

COMMIT
Sau khi COMMIT được xác nhận bền vững:
  ACK source progress theo partition và ranh giới an toàn
~~~

**Toàn bộ dedup decision và aggregate update** phải thuộc cùng transaction/isolation có bảo vệ tranh chấp. Nếu consumer crash **sau commit trước ACK**, replay gặp UNIQUE key, không cộng lần hai. Nếu crash **trước commit**, transaction rollback và replay có thể áp dụng hợp lệ.

Nếu DB commit thật nhưng client nhận timeout, client **không được suy rằng chắc chắn rollback**; retry với cùng idempotency key và kiểm tra trạng thái commit. Với nhiều sink không cùng transaction, cần outbox/inbox, saga/compensation hoặc giao thức phù hợp.

### 5.5. Idempotency key không phải luôn là eventId

| Loại công việc | Một khóa có thể phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Append event canonical | `(source, eventId)` | ID duy nhất trong namespace nào? |
| CDC update | `(table, businessKey, revision)` | Thứ tự revision, before/after |
| Output delta từ một event | `(sourceEventId, ruleVersion, branchId, outputIndex)` | Fan-out ổn định khi retry |
| Upsert aggregate snapshot | `(GroupKey, outputRevision)` | Stale revision và source cut |
| Một job batch partition | `(runId, sourcePartitionId, attempt/commitEpoch)` | Chỉ một attempt được publish |
| HTTP side effect | ID nghiệp vụ của yêu cầu | Server thực sự hỗ trợ lưu khóa/idempotency horizon? |

Khóa dedup quá thô có thể bỏ **hai giao dịch khác nhau**. Khóa quá mịn/random khi retry có thể không chặn được **hiệu ứng trùng**. Cần phân biệt **sự kiện được giao lại** với **một business revision mới hợp lệ**.

### 5.6. Dedup retention có hạn

Nếu chỉ lưu eventId trong bộ nhớ 10 phút nhưng broker có thể replay sau 24 giờ, một event cũ bị giao lại sau TTL có thể được coi là mới. Cần:

- Giữ idempotency ledger đủ **replay horizon** hoặc dùng nguồn/sink có cơ chế bảo vệ dài hơn.
- Phân biệt retention của **event log, state, window, output ledger**.
- Có chính sách rõ khi bản ghi vượt horizon (recompute, query durable history, quarantine/correction).
- Không dùng Bloom filter có **false positive** để âm thầm bỏ giao dịch tiền thu nếu yêu cầu chính xác tuyệt đối.
- Không giữ vô hạn toàn bộ ID trên heap một JVM nếu volume lớn; dùng DB/state store/partition/external sort và tính chi phí.

## 6. At-least-once trong các công đoạn xử lý dữ liệu

### 6.1. Các phép stateless có thể chạy lại

Với `normalize(event)` và `filter(event)` **thuần, xác định**, chạy hai lần từ cùng input tạo cùng output logic. Nhưng nếu mỗi lần đều `INSERT` một hàng mới hoặc gọi HTTP tạo side effect, hiệu ứng vẫn có thể bị nhân.

Nếu một `map` phụ thuộc `System.currentTimeMillis()`, random UUID mới hoặc lookup “latest” thay đổi, hai lần replay có thể tạo **hai output khác nhau** từ một event. Cần pin **rule, timezone, reference version và output identity** để áp dụng idempotency đáng tin.

### 6.2. Group-by và aggregate có trạng thái

Một hàm:

~~~java
totals.merge(key, payment.amountVnd(), Long::sum);
~~~

có thể thread-safe theo key nếu `totals` là `ConcurrentHashMap` và phép merge đúng, nhưng **vẫn cộng trùng** khi cùng eventId được giao lại. Thread safety giải quyết race trên heap; **at-least-once effect** cần dedup/transaction/replay contract.

Một phép combine partial summaries ở nhiều partitions chỉ đúng khi các đóng góp **không trùng** và thuộc cùng source cut. Retry cùng chunk mà gửi hai partials được merge đều sẽ nhân tổng, dù combiner hoàn toàn associative.

### 6.3. Join và fan-out

Một input event có thể sinh **nhiều output rows**, ví dụ join với nhiều sản phẩm hoặc nổ `flatMap`. Khi retry, cần định danh đầu ra **ổn định**:

~~~text
outputKey = (sourceEventId, branchId, matchedEntityId, ruleVersion)
~~~

Nếu mỗi lần retry sinh một UUID mới, sink không thể nhận ra output giống nhau. Với join **one-to-many**, phải xác nhận multiplicity là hợp đồng thật, không phải dimension key trùng bất thường làm nhân tiền.

Với stream–stream join, state cả hai phía, watermark và late-event policy phải được checkpoint; replay một sự kiện chỉ ở một phía có thể tạo **matched pair** lặp nếu sink/changelog không có khóa ổn định.

### 6.4. Window và late events

Nếu KPI tổng theo phút **event time**, cùng event ở offset 2 vẫn thuộc cùng `minuteStartUtc` khi được replay ở thời điểm consumer khác. Không gán nó sang **processing-time window** mới chỉ vì retry xảy ra muộn hơn.

Khi event mới đến muộn **hợp lệ** cho một window cũ, đó không phải duplicate và có thể cần cập nhật aggregate. Ngược lại, một delivery lặp của event cũ chỉ được áp dụng theo idempotency contract.

**Watermark không tự chống trùng.** Nó giúp tiến triển event time và quản lý timers/retention, nhưng không thay thế eventId ledger, business revision hoặc output changelog version.

### 6.5. Session window có thể đổi identity sau replay/correction

Với session inactivity gap, một event mới đến muộn có thể nối hai phiên đã công bố thành một. Khi đó cần:

- Merge state của các phiên còn hợp lệ.
- **Retract/supersede** hai session outputs cũ.
- **Upsert** session mới kèm revision.
- Đảm bảo replay cùng event cầu nối không khiến merge/retract được áp dụng hai lần như hai thay đổi độc lập.
- Chốt state khi watermark/allowed lateness cho phép, có đường correction/backfill nếu quá hạn.

At-least-once chỉ giải thích vì sao nhận lại event, **không quyết định đúng thuật toán session merge**.

## 7. Java 17: mô phỏng crash sau sink trước ACK

### 7.1. Mục đích và giới hạn

Ví dụ sau có thể lưu thành `AtLeastOnceExample.java` và chạy với **Java 17**. Nó giả lập:

1. Một `Broker` có sáu event nguồn, offset 0..5 và `lastAckedOffset`.
2. Một `AppendSink` chỉ append CAPTURED; replay sẽ tạo bản ghi trùng.
3. Một `IdempotentSink` giữ event theo **eventId**; replay cùng payload không thêm lần nữa, payload khác cùng ID báo conflict.
4. Consumer thứ nhất xử lý E01, E02, ghi E03 vào **cả hai sink**, rồi cố ý crash **trước khi ACK E03**.
5. Consumer thứ hai được tạo mới, đọc từ offset chưa ACK, gặp E03 lần nữa, rồi xử lý E04, E05, E06.
6. Đối soát 7 lần handler thực thi, 6 source records, 5 CAPTURED phân biệt và hai kết quả sink.

**Đây là mô phỏng một JVM.** Chương trình giữ Broker và Sink object qua lần “restart” để tượng trưng cho nguồn và kho bên ngoài đã bền vững. Nó **không kill JVM thật**, không lưu dữ liệu lên disk, không mô phỏng WAL/fsync/DB transaction và **không tự chứng minh durability/exactly-once production**.

### 7.2. Chương trình đầy đủ

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class AtLeastOnceExample {

    enum Kind { CAPTURED, FAILED }

    record Event(
        String eventId,
        String accountId,
        Kind kind,
        Instant occurredAt,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || kind == null || occurredAt == null
                    || amountVnd < 0L
                    || (kind == Kind.CAPTURED && amountVnd == 0L)) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record GroupKey(
        String accountId,
        Instant minuteStartUtc
    ) {}

    record Summary(long count, long sumVnd) {
        static Summary one(Event e) {
            return new Summary(1L, e.amountVnd());
        }

        static Summary merge(Summary a, Summary b) {
            return new Summary(
                Math.addExact(a.count(), b.count()),
                Math.addExact(a.sumVnd(), b.sumVnd())
            );
        }
    }

    static final class Broker {
        final List<Event> source;
        int lastAckedOffset = -1;

        Broker(List<Event> source) {
            this.source = List.copyOf(source);
        }

        void ack(int offset) {
            // Ví dụ một partition, xử lý tuần tự,
            // ACK phải liên tục, không bỏ lỗ hổng.
            if (offset != lastAckedOffset + 1) {
                throw new IllegalStateException(
                    "Non-contiguous ACK at " + offset
                );
            }
            lastAckedOffset = offset;
        }
    }

    static final class AppendSink {
        final List<Event> accepted = new ArrayList<>();

        void apply(Event event) {
            if (event.kind() == Kind.CAPTURED) {
                accepted.add(event);
            }
        }

        List<Event> snapshot() {
            return List.copyOf(accepted);
        }
    }

    static final class IdempotentSink {
        final Map<String, Event> byId = new LinkedHashMap<>();

        void apply(Event event) {
            if (event.kind() != Kind.CAPTURED) {
                return;
            }

            Event before = byId.putIfAbsent(
                event.eventId(), event
            );

            if (before != null && !before.equals(event)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + event.eventId()
                );
            }
        }

        List<Event> snapshot() {
            return List.copyOf(byId.values());
        }
    }

    static final class SimulatedCrash
        extends RuntimeException {
        SimulatedCrash() {
            super("Crash after sink write, before source ACK");
        }
    }

    static final class Consumer {
        final Broker broker;
        final AppendSink appendSink;
        final IdempotentSink idempotentSink;
        final boolean crashAfterE03;

        int deliveryAttempts;

        Consumer(
            Broker broker,
            AppendSink appendSink,
            IdempotentSink idempotentSink,
            boolean crashAfterE03
        ) {
            this.broker = broker;
            this.appendSink = appendSink;
            this.idempotentSink = idempotentSink;
            this.crashAfterE03 = crashAfterE03;
        }

        void drain() {
            for (int offset = broker.lastAckedOffset + 1;
                    offset < broker.source.size(); offset++) {
                Event event = broker.source.get(offset);
                deliveryAttempts++;

                // Hai sink cùng nhận một attempt,
                // chỉ để minh họa hai lựa chọn đầu ra.
                appendSink.apply(event);
                idempotentSink.apply(event);

                if (crashAfterE03 && offset == 2) {
                    // E03 đã vào sink, offset 2 CHƯA ACK.
                    throw new SimulatedCrash();
                }

                // ACK chỉ sau khi sink apply trả thành công.
                broker.ack(offset);
            }
        }
    }

    static Map<GroupKey, Summary> aggregate(
        Iterable<Event> accepted
    ) {
        Map<GroupKey, Summary> result = new HashMap<>();

        for (Event event : accepted) {
            if (event.kind() != Kind.CAPTURED) {
                continue;
            }
            GroupKey key = new GroupKey(
                event.accountId(),
                event.occurredAt().truncatedTo(
                    ChronoUnit.MINUTES
                )
            );
            result.merge(key, Summary.one(event), Summary::merge);
        }

        return Map.copyOf(result);
    }

    static Summary grandTotal(
        Map<GroupKey, Summary> grouped
    ) {
        return grouped.values().stream().reduce(
            new Summary(0L, 0L), Summary::merge
        );
    }

    static List<Event> sourceEvents() {
        return List.of(
            new Event("E01", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:05Z"), 100_000L),
            new Event("E02", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:45Z"), 50_000L),
            new Event("E03", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:50Z"), 70_000L),
            new Event("E04", "A", Kind.FAILED,
                Instant.parse("2026-11-29T10:01:05Z"), 30_000L),
            new Event("E05", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:20Z"), 20_000L),
            new Event("E06", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:35Z"), 30_000L)
        );
    }

    public static void main(String[] args) {
        Broker broker = new Broker(sourceEvents());
        AppendSink append = new AppendSink();
        IdempotentSink safe = new IdempotentSink();

        Consumer first = new Consumer(
            broker, append, safe, true
        );

        boolean crashed = false;
        try {
            first.drain();
        } catch (SimulatedCrash expected) {
            crashed = true;
            System.out.println(
                "CRASH after E03 effect, before ACK offset=2"
            );
        }
        if (!crashed || broker.lastAckedOffset != 1) {
            throw new AssertionError("Crash injection failed");
        }

        // Consumer object được tạo mới; Broker và Sinks
        // là mock cho dịch vụ bên ngoài còn tồn tại.
        Consumer restarted = new Consumer(
            broker, append, safe, false
        );
        restarted.drain();

        int attempts =
            first.deliveryAttempts + restarted.deliveryAttempts;

        Map<GroupKey, Summary> unsafeGroups =
            aggregate(append.snapshot());
        Map<GroupKey, Summary> safeGroups =
            aggregate(safe.snapshot());

        Summary unsafe = grandTotal(unsafeGroups);
        Summary correct = grandTotal(safeGroups);

        Map<GroupKey, Summary> expected = Map.of(
            new GroupKey("A",
                Instant.parse("2026-11-29T10:00:00Z")),
                new Summary(2L, 150_000L),
            new GroupKey("A",
                Instant.parse("2026-11-29T10:01:00Z")),
                new Summary(1L, 30_000L),
            new GroupKey("B",
                Instant.parse("2026-11-29T10:00:00Z")),
                new Summary(1L, 70_000L),
            new GroupKey("B",
                Instant.parse("2026-11-29T10:01:00Z")),
                new Summary(1L, 20_000L)
        );

        if (broker.source.size() != 6
                || attempts != 7
                || broker.lastAckedOffset != 5
                || !unsafe.equals(new Summary(6L, 340_000L))
                || !correct.equals(new Summary(5L, 270_000L))
                || !safeGroups.equals(expected)) {
            throw new AssertionError("Reconciliation failed");
        }

        System.out.printf(
            "sourceRecords=%d deliveryAttempts=%d lastAck=%d%n",
            broker.source.size(), attempts,
            broker.lastAckedOffset
        );
        System.out.printf(
            "appendCount=%d appendVnd=%d%n",
            unsafe.count(), unsafe.sumVnd()
        );
        System.out.printf(
            "safeCount=%d safeVnd=%d%n",
            correct.count(), correct.sumVnd()
        );

        safeGroups.entrySet().stream()
            .sorted(
                Comparator.comparing(
                    (Map.Entry<GroupKey, Summary> entry) ->
                        entry.getKey().accountId()
                ).thenComparing(
                    entry -> entry.getKey().minuteStartUtc()
                )
            )
            .forEach(entry -> System.out.printf(
                "%s@%s count=%d sumVnd=%d%n",
                entry.getKey().accountId(),
                entry.getKey().minuteStartUtc(),
                entry.getValue().count(),
                entry.getValue().sumVnd()
            ));

        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Lưu `AtLeastOnceExample.java`, chạy:

~~~text
javac AtLeastOnceExample.java
java AtLeastOnceExample
~~~

Kết quả kỳ vọng:

~~~text
CRASH after E03 effect, before ACK offset=2
sourceRecords=6 deliveryAttempts=7 lastAck=5
appendCount=6 appendVnd=340000
safeCount=5 safeVnd=270000
A@2026-11-29T10:00:00Z count=2 sumVnd=150000
A@2026-11-29T10:01:00Z count=1 sumVnd=30000
B@2026-11-29T10:00:00Z count=1 sumVnd=70000
B@2026-11-29T10:01:00Z count=1 sumVnd=20000
RECONCILIATION=PASS
~~~

### 7.3. Vì sao có đúng bảy attempts?

- Consumer đầu: xử lý **offset 0, 1, 2** = ba attempts. Offset 0 và 1 đã ACK; offset 2 **chưa**.
- Consumer sau restart: xử lý **offset 2, 3, 4, 5** = bốn attempts.
- Tổng là \(3+4=7\) attempts cho **6 source records**, trong đó E03 được giao **hai lần**.

Đây là số đếm của **kịch bản mô phỏng này**, không phải công thức phổ quát để tính duplicate từ mọi metrics. Một hệ thực có thể redeliver nhiều hơn một bản, giao lại cả batch, hoặc có nhiều attempts cùng lúc.

### 7.4. Vì sao hai sink cho tổng khác nhau?

`AppendSink` chỉ append mọi lần áp dụng CAPTURED. E03 bị append hai lần: tổng thêm **70000**, thành **340000** và count=6.

`IdempotentSink` dùng `eventId` làm khóa. Lần thứ hai gặp E03 có cùng payload, `putIfAbsent` không thêm bản mới, nên danh sách canonical CAPTURED vẫn có **5 events**, tổng **270000**.

Nếu cùng E03 nhưng amount/account/time khác, sink **báo conflict**; nó không tự coi đó là business UPDATE hợp lệ. Muốn hỗ trợ correction phải có `paymentId`, `revision`, before/after hoặc delta contract.

### 7.5. Giới hạn quan trọng của mô phỏng

- Một `LinkedHashMap` trong bộ nhớ **không phải** sink bền vững khi JVM chết thật. Trong ví dụ object sink cố ý còn sống qua việc **tạo lại Consumer object** để minh họa database bên ngoài.
- Hai lời gọi tới `AppendSink` và `IdempotentSink` không phải **một transaction nhiều sink**. Nếu lỗi giữa hai lời gọi, hai nơi có thể lệch; ví dụ chỉ tiêm lỗi **sau cả hai**.
- `lastAckedOffset` được lưu trong mock Broker; trong triển khai thật phải dựa trên **progress được commit bền vững** hoặc cơ chế đọc lại có contract.
- Idempotent event store và việc **tính lại tổng từ canonical events** là một mô hình dễ chứng minh. Nếu muốn **cập nhật materialized aggregate ngay** trong database, phải commit thêm bước aggregate cùng event insert/ledger.
- `Map.putIfAbsent` chỉ minh họa semantics theo ID trong JVM. Tính nguyên tử, concurrency và durability tại DB/state backend thực **phụ thuộc transaction, uniqueness và engine**.
- Demo xử lý **một partition theo thứ tự**; chưa mô phỏng asynchronous worker, partial ACK, rebalancing, out-of-order versions hoặc event time windows đến muộn.

## 8. Phân tích kết quả mô phỏng theo hợp đồng

### 8.1. Điều được bảo đảm và điều chưa được chứng minh

| Quan sát trong demo | Kết luận có thể đưa ra | Không thể suy ra |
| --- | --- | --- |
| Last ACK sau restart = 5 | Mọi offset của nguồn mẫu đã được ACK liên tục | Broker ngoài đời luôn bền vững |
| E03 được xử lý hai lần | Crash sau effect trước ACK gây replay | Mọi lỗi chỉ replay một event |
| Append sink total=340000 | Ghi nối tiếp không idempotent làm cộng trùng | Mọi append sink đều không thể có dedup |
| Idempotent sink total=270000 | Event ID ledger tránh cộng E03 lần hai trong mô hình | Toàn pipeline đạt exactly-once end-to-end |
| Hai consumer object nối tiếp | Mô phỏng quá trình tạo worker mới | Một process crash thật bảo toàn memory |
| `Math.addExact` được dùng | Phát hiện overflow trên các phép cộng của ví dụ | Số tiền/currency business đã đúng mọi mặt |

### 8.2. “Mỗi event đã nhận ít nhất một lần” là tiền đề, không phải phép kiểm sum

Nếu broker giao lại E03, chỉ nhìn `deliveryAttempts=7` không biết có bị nhân tiền hay không. Phải kiểm tra hai tầng:

1. **Source progress**: offset của mỗi partition đã được ACK/commit đúng ranh giới và còn có thể replay khi chưa hoàn tất.
2. **Business effects**: E03 đóng góp **một lần** vào báo cáo, bất kể nó được nhận bao nhiêu lần.

Một hệ ghi nhật ký đầy đủ có thể có **nhiều attempts** nhưng **ít hiệu ứng**; đó là hành vi mong muốn khi chọn at-least-once delivery cộng idempotent sink.

### 8.3. Tránh nhầm event time với thời gian retry

E03 có event time **10:00:50 UTC**. Nếu nó được giao lại lúc **10:06**, contribution hợp lệ của E03 vẫn thuộc nhóm **B/10:00**, không phải B/10:06. Cần parse/canonical event time từ payload và giữ cùng rule version; không lấy `Instant.now()` để tính nhóm business trong lần retry.

Nếu eventId chưa từng xử lý tới muộn nhưng **vẫn hợp lệ**, đó là một contribution mới có thể cập nhật window cũ. Nếu là **delivery lặp**, nó không tạo contribution mới. Hai tình huống có thể cùng “đến muộn so với processing time” nhưng cần phân biệt bằng ID, version và late policy.


## 9. At-least-once với batch, chunk và micro-batch

### 9.1. Một batch nghiệp vụ có thể gồm nhiều đơn vị xử lý

Phân biệt:

- **Batch nghiệp vụ:** tập dữ liệu của một snapshot/kỳ đã xác định, ví dụ mọi khoản CAPTURED trong ngày.
- **Chunk trong RAM:** nhóm tối đa C records để đọc, transform và ghi trong một tiến trình.
- **Micro-batch:** tập deliveries được engine thu thập/thực thi theo tick hoặc giới hạn nguồn.
- **Checkpoint/commit unit:** phạm vi source progress và state/output đã được ghi nhận an toàn.

Bốn ranh giới **không tự trùng nhau**. Ví dụ một snapshot 10 triệu records có thể được chia thành 1000 chunks, xử lý trên 8 workers, xuất 200 tệp part, nhưng chỉ **publish một manifest cuối** khi tất cả partitions hoàn tất.

Việc một chunk ghi xuống buffer **không phải** một ACK bền vững cho nguồn; việc một micro-batch tính xong **không đồng nghĩa** state và sink đã được commit đúng.

### 9.2. Retry cả vi lô có thể phát lại nhiều bản ghi

Với dữ liệu mục 2, giả sử micro-batch B1 gồm offsets `0,1,2` và chỉ checkpoint nguồn **sau khi cả B1 thành công**:

~~~text
B1 attempt 1:
    E01 -> sink +100000
    E02 -> sink  +50000
    E03 -> sink  +70000
    crash trước checkpoint B1

B1 attempt 2:
    E01 -> sink +100000 (nếu không idempotent)
    E02 -> sink  +50000
    E03 -> sink  +70000
    checkpoint B1
~~~

Khi toàn nguồn gồm cả E05/E06 được xử lý, tổng sai có thể là:

\[
270000+220000=490000\ \text{VND}.
\]

At-least-once theo **cả vi lô** có thể replay toàn phạm vi chưa checkpoint, không chỉ record cuối. Sink cần dedup/transaction/upsert phù hợp ở **đơn vị effect**.

Trong một hệ engine có transaction và rollback state/output, kết quả có thể khác; phải kiểm chứng **phạm vi commit cụ thể**, không suy “micro-batch luôn lặp cả lô” trong mọi nền tảng.

### 9.3. Ghi từng chunk và công bố nguyên job

Với batch input bất biến, một chiến lược dễ giải thích:

~~~text
runId=R42
sourceSnapshot=S100
ruleVersion=v5

Worker đọc part-002:
    -> ghi staging/R42/part-002-attemptA
    -> tính count/sum/checksum
    -> xác nhận output được ghi an toàn

Coordinator:
    -> chỉ chọn một committed attempt cho mỗi source partition
    -> kiểm tra đủ mọi partition + đối soát
    -> publish manifest duy nhất R42
~~~

Nếu worker chết sau khi ghi part nhưng trước khi coordinator nhận ACK, retry có thể sinh `part-002-attemptB`. Manifest phải chọn **đúng một bản hợp lệ**, không lấy cả A và B.

**Tên tệp tạm, attempt ID và commit winner** là một phần của giao thức idempotency ở mức job. Chỉ ghi file bằng `CREATE_NEW` rồi tin rằng không có duplicate không đủ nếu input partition, source cut hoặc rule version đã khác.

### 9.4. ACK nhiều partition phải độc lập và không có lỗ hổng

Giả sử một consumer đọc các offset 10,11,12 cùng partition:

~~~text
offset 10: xử lý thành công
offset 11: sink lỗi, chưa thành công
offset 12: xử lý thành công
~~~

Nếu commit tiến trình “đã xong tới 12” trong khi offset 11 chưa xử lý an toàn, restart có thể **bỏ qua offset 11**. Với at-least-once, phải giữ mốc commit **liên tục** hoặc dùng một engine tracking hoàn thành có chính sách phục hồi tương đương.

Đối với nhiều source partitions, offset **của partition A** không thể thay cho offset của partition B. Checkpoint cần một **vector positions** và metadata epoch/source version tương thích.

### 9.5. Backfill không phải replay tự do trên output đã publish

Khi chạy lại một snapshot với rule version mới, output có thể thay đổi vì nghiệp vụ chứ không chỉ vì delivery lặp. Không dùng cùng eventId ledger cũ để **im lặng bỏ toàn bộ dữ liệu** nếu mục đích là tái tính với rule mới.

Phải phân biệt:

- **Retry cùng hiệu ứng:** cùng source cut, cùng business/rule version, cùng output identity.
- **Backfill/recompute có chủ đích:** có run/version mới, có thể thay snapshot output cũ.
- **Business correction:** thay đổi paymentId/revision, cần before/after hoặc delta để rút và cộng đúng.

Kết quả nên được công bố có **sourceSnapshotId, ruleVersion, outputVersion và status**, tránh cộng chồng các snapshot như thể đó là nhiều dữ liệu mới.

## 10. Transaction, sink và giao thức khôi phục

### 10.1. Transactional inbox + aggregate

Một triển khai thường dùng **bảng canonical events có unique eventId** kết hợp **transaction database**.

Pseudocode:

~~~text
BEGIN DB TRANSACTION

  ACCEPT event:
    verify schema/currency/eventType
    INSERT canonical event with unique(sourceNamespace, eventId)

  IF first insertion:
    UPDATE aggregate for (accountId, minuteStartUtc)
    count = old.count + 1
    total = old.total + amount

  ELSE IF event exists with identical canonical payload:
    no-op: this is replay

  ELSE:
    raise identity conflict

COMMIT DB TRANSACTION

COMMIT source progress only after durable DB commit
~~~

Điều kiện chính:

1. **Unique constraint** có hiệu lực khi nhiều consumers cạnh tranh.
2. Quyết định “đã thấy ID chưa” và cập nhật tổng ở **cùng giao dịch**; nếu split transaction sẽ có crash window mất đóng góp.
3. Nếu commit thành công nhưng client nhận timeout, retry cùng ID được xử lý **no-op**, không cộng lại.
4. Nếu có **hai khóa aggregate** trong một correction, chúng cũng cần ranh giới commit thích hợp.
5. Các phép cộng cần miền số đủ lớn và overflow policy; transaction không tự sửa kết quả số học sai.

Một số DB có UPSERT và transaction hỗ trợ mô hình này, nhưng isolation, constraint, retry deadlock, error handling và kiểu dữ liệu phải được kiểm tra theo DB thực tế.

### 10.2. Transactional outbox cho hiệu ứng ngoài DB

Giả sử sau khi cập nhật tổng, hệ còn phải phát một thông báo cho service khác:

~~~text
Trong CÙNG database transaction:
    ghi canonical event/aggregate update
    ghi outbox message với outboxId ổn định
COMMIT

Outbox dispatcher:
    đọc các thông báo chưa giao
    gửi tới broker/API
    đánh dấu tiến trình giao
~~~

Nếu dispatcher chết sau khi gửi nhưng trước khi đánh dấu đã giao, outbox message có thể được gửi lại. Vì thế **outbox thường đem lại at-least-once message delivery**, và bên nhận phải dùng **inbox/idempotency key** nếu chỉ muốn một hiệu ứng logic.

**Không quảng cáo outbox một mình là exactly-once toàn hệ** khi downstream không có khả năng nhận diện duplicate.

### 10.3. API bên ngoài không rõ trạng thái sau timeout

Một request `POST /charge` timeout không cho biết server **đã** hay **chưa** trừ tiền. Retry bằng request mới có ID mới có thể tạo giao dịch thứ hai.

Thiết kế an toàn phụ thuộc provider và hợp đồng:

- Gửi **idempotency key** dựa trên **business operation ID ổn định**.
- Retry cùng key và cùng payload canonical.
- Khi timeout, query trạng thái giao dịch nếu API hỗ trợ.
- Tôn trọng thời hạn lưu idempotency key của provider.
- Nếu provider không hỗ trợ idempotency, cần cơ chế reconcile/manual review hoặc compensation thích hợp; không tự suy an toàn.

Ở pipeline DATA_PROCESSING chỉ ghi báo cáo, tình huống thường là database hoặc file output; nhưng bất kỳ external side effect nào cũng cần phân tích cùng crash window.

### 10.4. Ghi file: staging và publish

Với file output, có thể:

1. Ghi vào tệp/partition staging theo runId và source partition.
2. Verify count/sum/checksum của part.
3. Không cho consumer đọc staging như final.
4. Publish **một manifest/version** khi đủ mọi part và không có conflict.
5. Khi retry, dùng commit winner/attempt fencing để loại output cũ.

`Files.move(..., ATOMIC_MOVE)` cho **một file trên filesystem hỗ trợ** không tự là giao dịch của nhiều tệp hoặc DB. Atomic rename không tự bảo đảm mọi byte đã được `fsync`/durable qua mất điện; yêu cầu durability phải được thiết kế riêng theo storage.

### 10.5. Hai hệ thống không cùng transaction

Nếu nguồn, state backend và sink nằm ở ba công nghệ độc lập, một giao dịch database đơn lẻ không bảo vệ toàn bộ. Có thể cần:

- Engine checkpoint/state+source nhất quán và **idempotent sink**.
- Transactional source/sink trong phạm vi được hỗ trợ.
- Outbox/inbox cho messaging giữa các service.
- Versioned snapshots và manifest.
- Reconciliation sau crash với bù/truy thu hoặc backfill.

Nên ghi **đúng phạm vi đạt được**: at-least-once delivery, idempotent sink effect, exactly-once state processing hoặc end-to-end exactly-once effect trong điều kiện nào. Không dùng một nhãn bảo đảm cho mọi tầng.

## 11. UPDATE/DELETE và business revision trong at-least-once

### 11.1. Trùng delivery khác business event mới

Hai deliveries cùng `eventId=E03` và cùng payload là bản lặp để retry.

Nhưng một payment `paymentId=P1` có thể có:

~~~text
eventId=E100, paymentId=P1, revision=1,
    state=CAPTURED, amountVnd=100000

eventId=E101, paymentId=P1, revision=2,
    state=CORRECTED, amountVnd=80000
~~~

Đây có thể là **hai thay đổi nghiệp vụ hợp lệ**. Dedup theo eventId không nói rằng rev2 thay rev1; phải có **business key, revision và semantics**.

Nếu rev2 là snapshot thay thế:

\[
newTotal=oldTotal-100000+80000,
\]

chứ không phải `oldTotal+100000+80000`.

### 11.2. Một correction đổi khóa tổng hợp

Giả sử P1 trước thuộc `(A,10:00)` với 100000 VND, rev2 chuyển sang `(B,10:01)` với 80000:

~~~text
Rút khỏi A/10:00:
    count -= 1
    total -= 100000

Cộng vào B/10:01:
    count += 1
    total += 80000
~~~

Nếu ở hai keyed partitions hoặc hai hàng DB, cần transaction/changelog/output revision cho phép **recovery và publish nhất quán**. Hai lần `ConcurrentHashMap.merge` riêng lẻ trong hai worker không tự atomic xuyên hai group.

Khi E101 bị replay, không được **rút/cộng thêm một lần nữa**. Idempotency key có thể là `(paymentId, revision)` hoặc `eventId` gắn với một change ledger đã xác thực, không phải chỉ `paymentId` nếu cần cho phép rev2.

### 11.3. Out-of-order revision

Nếu rev3 đến trước rev2:

- Không được đơn giản “last arrival wins” khi business logic yêu cầu revision mới hơn.
- Có thể dùng **conditional upsert** chỉ chấp nhận revision cao hơn.
- Nếu cần before image của rev2 để áp dụng rev3, có thể phải buffer/truy vấn nguồn/snapshot.
- Retry rev2 sau rev3 không được ghi đè kết quả rev3.
- Nếu hai revisions đổi group/window, correctness còn phụ thuộc bước rút đóng góp cũ.

**Idempotency và ordering là hai vấn đề độc lập**. Dedupe event ID không tự bảo đảm đúng business revision khi thứ tự đến bị đảo.

### 11.4. Dữ liệu nguồn thay đổi trong batch retry

Nếu một batch đọc database mà không pin snapshot/transaction cut, retry một partition có thể đọc **version mới hơn** so với partitions đã chạy trước. Khi đó hai attempts không còn tương đương.

Cần pin nguồn bằng immutable file manifest, database snapshot/CDC position hoặc source version rõ. Nếu muốn recompute trên nguồn mới, tạo **run/output version mới** và định nghĩa phương thức thay thế kết quả cũ.

## 12. Event time, window và state retention

### 12.1. Delivery retry không đổi event time

At-least-once có thể giao E03 nhiều lần tại processing time khác nhau, nhưng `occurredAt` của E03 vẫn **10:00:50 UTC**. Nếu KPI nhóm theo event time:

~~~text
E03 attempt 1 (processing time 10:01): Group B/10:00
E03 attempt 2 (processing time 10:06): Group B/10:00
~~~

Đúng là **một contribution** vào **B/10:00**. Nếu retry làm phát sinh một bucket mới theo giờ xử lý, kết quả nghiệp vụ thay đổi theo lag/crash.

### 12.2. Window state và dedup state phải tương thích

Một window aggregate có thể giữ 2 giờ để chấp nhận sự kiện đến muộn, nhưng dedup store chỉ giữ 10 phút. Nếu E03 được replay sau 30 phút và window vẫn đang mở, sự kiện cũ có thể bị cộng lần hai.

Cần cân đối:

- Source replay/retention horizon.
- Dedup event ID TTL.
- Allowed lateness và window state retention.
- Output ledger/revision retention.
- Khả năng backfill khi hết state.

Nếu không thể giữ ID toàn thời hạn do chi phí, phải có giao thức thay thế như **durable canonical event table**, source compaction/version ledger hoặc tái tính snapshot theo key và source cut.

### 12.3. Watermark không thay thế dedup

Watermark giúp engine ước lượng tiến triển **event time** để đóng/evict windows. Nó không có nghĩa mọi event trước watermark chắc chắn đã đến và **không** xác nhận event ID chưa từng được áp dụng.

Khi một late event hợp lệ bị nhận sau watermark, hệ thống cần quyết định:

- Còn nằm trong allowed lateness: update/upsert/retract.
- Quá hạn nhưng nghiệp vụ cho phép correction: backfill/adjustment.
- Sai/không hợp lệ: quarantine có lý do rõ.
- Không âm thầm bỏ CAPTURED hợp lệ vì thiếu memory mà vẫn báo tổng đúng.

### 12.4. State snapshot và output snapshot

Một stream có thể checkpoint **keyed aggregates, dedup IDs, timers và source offsets** cùng version. Nhưng sink bên ngoài có thể đã nhìn thấy output giữa hai checkpoints.

Để at-least-once state processing không gây double effect ở sink, có thể:

- Phát giá trị tổng **upsert theo key/revision**.
- Đánh dấu output change IDs đã áp dụng.
- Dùng transactional sink/commit protocol nếu engine hỗ trợ.
- Cho consumer chỉ đọc **finalized window snapshot** và không cộng các revision tạm.

Một `Map.copyOf` hoặc tệp checkpoint cục bộ trong Java không tự giải quyết độ bền của toàn hệ thống trước lỗi máy.

## 13. Phân tán, checkpoint và rebalancing

### 13.1. Một source partition có thể chuyển owner

Trong hệ phân tán, broker có thể giao partition cho worker khác sau khi consumer cũ chết hoặc rebalance. Nếu worker cũ chưa bị vô hiệu hóa nhưng vẫn ghi sink, **hai worker** có thể cùng tạo hiệu ứng của một event.

Cần:

- **Owner/epoch/fencing token** cho writer hoặc task attempt.
- Source progress và state checkpoint tương thích epoch.
- Restore keyed dedup/window state trước khi áp dụng bản ghi mới.
- Idempotent sink hoặc transaction để duplicate attempts không nhân output.
- Đối soát source partitions và output commits sau rescale.

Một `synchronized` trong JVM cũ **không** bảo vệ sự cạnh tranh với JVM mới.

### 13.2. At-least-once task execution trong batch phân tán

Coordinator có thể retry một task khi không nhận ACK kịp, ngay cả khi task ban đầu vẫn đang chạy. Nếu hai attempts cùng tính source partition và cùng viết:

~~~text
attempt A -> partial(part-004) count=100, sum=900000
attempt B -> partial(part-004) count=100, sum=900000
~~~

Nếu reducer gộp cả hai, thành count=200/sum=1800000 — **double contribution**.

Task output cần key theo **source partition và run/version**; coordinator chọn **một committed attempt**. Đừng chỉ gộp toàn bộ các file vừa thấy trong staging.

### 13.3. Checkpoint không đồng nghĩa ACK một record

Một checkpoint của engine có thể mang:

~~~text
epoch=42
sourcePositions={
  partition-0: nextOffset=126,
  partition-1: nextOffset=83
}
stateVersion=42
outputCommitVersion=42
~~~

Đây là định dạng **minh họa**. Giá trị `nextOffset` có quy ước khác với `lastAckedOffset` trong chương trình Java. Điều quan trọng là source positions, keyed state, timers và sink progress cùng đại diện **một mốc khôi phục hợp lệ**.

Nếu restore offset mới nhưng state cũ → có thể **bỏ sót** event. Nếu restore state mới nhưng offset cũ → có thể **replay** event và cần idempotency/rollback phù hợp.

### 13.4. Không dùng một counter global trong heap làm ledger

Một `AtomicLong` cho tổng tiền có thể cập nhật atomic trong JVM nhưng không sống sót qua crash; nhiều JVM cũng không chia sẻ cùng atomic đó. Để có tổng sau restart đúng, cần:

- Durable state/changelog có khả năng restore.
- Source progress/checkpoint nhất quán.
- Dedupe ID/revision đủ để replay không nhân.
- Sink publish có version/transaction.
- Test restart thực và failover giữa nodes.

Tính thread-safe là điều kiện có ích cho một process, nhưng không đủ cho **at-least-once end-to-end**.

## 14. Retry, poison event, DLQ và backpressure

### 14.1. Retry lỗi tạm có giới hạn và quan sát

Một sink có thể trả timeout hoặc lỗi 503. Đừng retry vòng lặp sát nhau vô hạn:

~~~text
on transient failure:
    retry with exponential backoff + jitter
    cap number of attempts/time per policy
    preserve stable event/output identity
    do not ACK prematurely
    record attempts and last error
~~~

Retry phải dùng **cùng idempotency key** và payload canonical khi đó thực sự là **cùng thao tác**. Với timeout kết quả không rõ, có thể cần tra trạng thái transaction trước khi gửi lại.

Một giới hạn retry không tự giải quyết số phận dữ liệu sau khi vượt giới hạn: cần chuyển sang **quarantine/DLQ/human review** hoặc chính sách dừng pipeline được chấp thuận.

### 14.2. Poison record khác lỗi hạ tầng tạm

Một record sai schema hoặc currency không hợp lệ **không tự trở nên hợp lệ** sau 100 retries. Cần:

1. Phân loại lỗi dữ liệu không thể retry so với lỗi tạm.
2. Lưu source partition/offset, record ID, mã lỗi và rule/schema version.
3. Quarantine hoặc DLQ theo hợp đồng; bảo vệ dữ liệu nhạy cảm.
4. Chỉ ACK source sau khi **việc chuyển tới nơi xử lý lỗi được commit bền vững**, nếu chính sách cho phép coi đó là hoàn tất tuyến xử lý.
5. Có quy trình khắc phục và replay/reprocess bản ghi lỗi.

**ACK sau DLQ không có nghĩa event đã tạo effect thanh toán thành công.** Nó chỉ có thể nghĩa là event đã được **xử lý theo một nhánh lỗi đã phê duyệt**. KPI cần tách **processed, accepted, rejected, quarantined**.

Nếu yêu cầu “mọi CAPTURED hợp lệ phải vào KPI”, không được âm thầm đưa các giao dịch hợp lệ sang DLQ rồi coi nghiệp vụ đã bảo đảm.

### 14.3. Backpressure: retry không làm throughput tăng

Giả sử producer gửi **12000 events/giây** còn sink chỉ commit bền vững **9000 events/giây**. Backlog tăng:

\[
12000-9000=3000\ \text{events/giây}.
\]

Sau một phút:

\[
3000\times60=180000\ \text{events chưa được phục vụ}.
\]

At-least-once giúp giữ khả năng retry khi nguồn đủ bền vững, nhưng **không tăng khả năng xử lý vật lý**. Nếu kéo quá nhiều records vào heap/queue, có thể OOM, restart rồi replay cùng dữ liệu, tạo **retry storm**.

Giải pháp:

- Bounded queues, giới hạn **in-flight events/batches**.
- Pause/pull từ broker khi downstream bão hòa.
- Giới hạn số connection/request và batch size.
- Durable broker/spool thay vì chỉ RAM.
- Backoff/jitter và circuit breaker phù hợp.
- Scale phần bottleneck có thể phân tán; sửa sink quota/hot key nếu đó là nghẽn.
- Theo dõi queue depth, source lag, retry attempts, checkpoint duration và p99 latency.

Một queue giới hạn **số record** nhưng không giới hạn kích thước từng record không có cận byte đáng tin; cần thêm max payload/field/record size.

### 14.4. Retention và khả năng phục hồi

Nếu broker chỉ giữ dữ liệu trong 24 giờ nhưng consumer downtime 36 giờ, không thể mặc định at-least-once còn bảo đảm mọi event cũ có thể replay. Phải:

- Thiết kế retention đủ cho **downtime, backlog, replay và backfill SLA**.
- Theo dõi khoảng cách giữa oldest available offset và committed consumer position.
- Cảnh báo trước khi dữ liệu nguồn bị xóa.
- Có archive/snapshot hoặc kế hoạch backfill khi vượt retention.
- Kiểm tra source durability replication và RPO/RTO, không chỉ cấu hình retries.

## 15. Quan sát và cách chứng minh bảo đảm thực tế

### 15.1. Phân biệt các chỉ số đếm

| Metric | Ý nghĩa | Với demo |
| --- | --- | ---: |
| `sourceRecords` | Bản ghi thực trong source partition | 6 |
| `deliveryAttempts` | Số lần consumer nhận và chạy handler | 7 |
| `replayedDeliveries` | Số lần nhận lại được nhận diện | 1 (E03) |
| `failedFiltered` | Sự kiện FAILED không vào KPI | 1 |
| `acceptedUniqueCaptured` | CAPTURED phân biệt có effect | 5 |
| `appendSinkRows` | Rows của sink không idempotent | 6 |
| `idempotentSinkRows` | Rows canonical của sink có ID ledger | 5 |
| `correctTotalVnd` | Tổng KPI sau dedup | 270000 |
| `incorrectAppendTotalVnd` | Tổng KPI khi E03 cộng đôi | 340000 |
| `lastAckedOffset` | Offset đã xác nhận liên tục trong demo | 5 |

Trong một hệ thực, `sourceRecords + replayedDeliveries = deliveryAttempts` **chỉ đúng nếu mọi record trong source cut được xử lý một lần cơ bản và phần còn lại toàn replay như mô hình**, không nên dùng làm bất biến phổ quát với filtering, retries một phần, fan-out và multi-partition.

### 15.2. Các metric vận hành

| Nhóm | Metric | Cảnh báo |
| --- | --- | --- |
| Delivery | Attempts, redelivery count/rate | Retry storm |
| Source | Committed offset, source lag, oldest available offset | Có nguy cơ mất do retention |
| Handler | Success, failure, retryable/permanent errors | Poison record |
| Idempotency | Dedup hit, ID conflict, ledger size/TTL | Trùng tác dụng hoặc thiếu horizon |
| Sink | Commit latency, unknown outcome timeout, upsert conflicts | Double effect |
| Checkpoint | Duration, size, restore count, source/state position | Mốc khôi phục lệch |
| State | Keyed/window state bytes, dedup entries, eviction | OOM hoặc dedup hết hạn |
| Windows | Watermark lag, late/too-late count | KPI chưa hoàn tất |
| Resources | Heap/RSS, queue depth/bytes, GC, in-flight calls | Backpressure thất bại |
| Correctness | Unique count, sum by group, checksum mismatch | KPI sai dù job không lỗi |
| Versions | Source cut, schema/rule/reference version, output revision | Kết quả không tái lập |

Cần thu thập đủ bằng chứng để trả lời: **E03 đã được giao bao nhiêu lần, khi nào sink commit, eventId nào được coi là duplicate, output revision nào đã công bố và có lỗ hổng offset nào không?**

### 15.3. Đối soát nguồn và sink

Khi input có thể đọc lại và source cut bất biến, một cách kiểm chứng:

~~~text
SOURCE MANIFEST / REPLAY ORACLE:
    6 distinct source records
    1 FAILED
    5 CAPTURED:
        A/10:00 -> (2,150000)
        A/10:01 -> (1,30000)
        B/10:00 -> (1,70000)
        B/10:01 -> (1,20000)

SINK:
    compare canonical event IDs
    compare (count,sum) per GroupKey
    compare output version/source cut
    ensure no missing partitions or stale revisions

EXPECTED:
    unique CAPTURED = 5
    total VND = 270000
~~~

**Chỉ kiểm tra grand total là chưa đủ.** Một lỗi có thể bỏ thiếu 20000 ở B/10:01 rồi cộng nhầm 20000 sang A/10:00, khiến tổng toàn tập vẫn 270000. Cần kiểm tra **key, window, count, sum và identity**.

### 15.4. Độ trễ đầu ra và tính nhất quán nhìn thấy được

At-least-once delivery có thể làm consumer nhận bản trùng và sink phải retry, khiến dữ liệu đến chậm. Một số output modes có **early/provisional aggregates**, sau đó upsert revision mới.

Dashboard phải hiểu trạng thái:

- **IN_PROGRESS:** còn partitions/checkpoints chưa commit.
- **PROVISIONAL:** có thể thay đổi vì late event/correction.
- **PUBLISHED/FINALIZED:** đã đạt điều kiện của reporting contract.
- **CORRECTED:** có version mới thay thế output cũ.

Không xem **mỗi lần handler phát một tổng** là một dòng thu nhập mới. Việc chỉ tiêu KPI sau cùng đúng còn phụ thuộc quy tắc công bố và cách consumer xử lý revision.

## 16. Ma trận kiểm thử at-least-once

### 16.1. Bất biến cần xác minh

**Bất biến 1 — Không ACK trước xử lý an toàn.** Nếu nghiệp vụ yêu cầu sink effect, source progress không được vượt event chưa có effect bền vững hoặc chưa được định tuyến theo một nhánh lỗi đã phê duyệt.

**Bất biến 2 — Retry không mất event.** Với nguồn có thể replay, crash trước ACK phải cho worker mới cơ hội xử lý lại phần chưa hoàn tất.

**Bất biến 3 — Idempotent effect.** Cùng E03 và cùng payload được nhận hai lần nhưng canonical sink chỉ chứa **một** E03.

**Bất biến 4 — Identity conflict không im lặng.** Cùng ID khác payload/phiên bản không được bỏ như duplicate bình thường.

**Bất biến 5 — Đếm đúng theo nguồn mẫu.** Có 6 records, 1 FAILED, 5 CAPTURED phân biệt; tổng tiền **270000 VND**.

**Bất biến 6 — Event time ổn định.** E03 luôn thuộc B/10:00 dù được replay vào phút xử lý khác.

**Bất biến 7 — Không lỗ hổng offset.** Không xác nhận vượt bản ghi chưa hoàn tất trong cùng source partition.

**Bất biến 8 — Transaction dedup và state.** Nếu cập nhật materialized aggregate, không để marker “đã thấy” commit riêng trước aggregate hoặc ngược lại dẫn tới mất/nhân đóng góp.

**Bất biến 9 — Một committed attempt.** Một input partition/chunk được retry không tạo hai partial được merge như hai nguồn độc lập.

**Bất biến 10 — Replay sau worker failover.** Owner mới restore checkpoint/source position/sink progress hợp lệ, không có stale writer làm lệch phiên bản.

**Bất biến 11 — Output revision.** Tổng thay thế không được cộng chồng; delta phải có unique change ID.

**Bất biến 12 — Dedup horizon đủ.** Retention của ID/output ledger phải bảo vệ phạm vi replay đã cam kết hoặc có fallback backfill/reconciliation.

### 16.2. Ma trận tình huống

| Tình huống | Kết quả mong đợi | Lỗi cần phát hiện |
| --- | --- | --- |
| Chạy nguồn 6 records không crash | 5 CAPTURED, total 270000 | Lọc/tổng sai |
| Crash **trước** E03 sink effect và ACK | Replay E03, áp dụng đúng một lần | ACK sớm gây mất |
| Crash **sau** E03 sink nhưng trước ACK | E03 được giao lại, sink idempotent không nhân | Double apply |
| ACK E03 trước khi ghi sink rồi crash | Thiết kế bị từ chối cho yêu cầu không mất | Lost apply |
| Consumer restart object với same external sink | Dedup E03 còn hiệu lực | Dedupe chỉ trong consumer |
| Consumer/JVM chết thật, sink data mất | Không đạt yêu cầu durability | Dùng in-memory ledger |
| Giao E03 ba lần cùng payload | Một effect, nhiều attempts | Sum tăng theo attempts |
| Cùng eventId khác amount/time | Conflict/revision path | Im lặng bỏ hoặc cộng cả hai |
| Replay nguyên micro-batch offsets 0..2 | Không nhân 220000 VND | Dedupe chỉ theo lần xử lý |
| Offset 12 xong, offset 11 chưa xong | Không commit vượt 11 | Bỏ event trong lỗ hổng |
| Sink timeout sau commit | Retry cùng ID không nhân | Timeout bị coi là rollback |
| Sink timeout trước commit | Retry cuối cùng áp dụng một effect | Bỏ lỡ vì tưởng đã ghi |
| Transaction rollback sau insert marker | Marker không tồn tại một mình | Mất contribution |
| Transaction commit insert + aggregate | Replay thấy duplicate, no-op | Double-count |
| Hai worker xử lý cùng ID đồng thời | UNIQUE/transaction/owner bảo vệ | Race check-then-act |
| DLQ ghi fail trước ACK | Không đánh dấu thành công route lỗi | Mất bản ghi lỗi |
| Poison record sai schema | Quarantine có reason/version | Retry vô hạn |
| Dedup TTL ngắn hơn replay horizon | Policy/backfill đủ bảo vệ | Duplicate sau TTL |
| Late event thuộc window đã phát | Correction/upsert đúng | Đẩy sang processing window mới |
| CDC rev2 thay rev1 | Rút before, cộng after | Cộng hai snapshots |
| Rev3 đến trước rev2 | Không áp dụng revision cũ đè mới | Last-arrival-wins sai |
| Join fan-out + replay | Stable child output IDs | Tạo duplicate children |
| Worker restart khi còn keyed state | Restore đúng state và offsets | State/offset mismatch |
| Rebalance có old/new owners | Fencing hoặc version guard | Hai writer |
| Duplicate task attempt trong batch | Chỉ một part được publish | Merge cả hai attempts |
| Sink chậm hơn nguồn lâu dài | Backpressure/lag được đo | Heap queue tăng vô hạn |
| Source retention hết trước khi replay | Cảnh báo và có backfill/archive | Mất sự kiện âm thầm |

### 16.3. Test injection theo một quy trình lặp lại

1. Pin **source snapshot S1** chứa E01..E06; pin schema/rule/reference versions.
2. Tạo oracle tuần tự **count/sum theo GroupKey**, lưu canonical event IDs.
3. Chạy consumer ở chế độ không inject fault, đối soát sink.
4. Chạy lại trên output/version tách biệt, inject lỗi **trước effect**, xác minh replay.
5. Inject lỗi **sau sink commit trước ACK**, xác minh duplicate được nhận nhưng không tăng effect.
6. Inject lỗi **sau ACK nhưng trước sink** để chứng minh đó là thiết kế không an toàn.
7. Tiêm timeout kết quả không rõ và duplicate deliveries đồng thời.
8. Đổi chunk size, micro-batch size và số workers; đối soát cùng source cut.
9. Test business revision/late event/fan-out/join conflict riêng.
10. Mất worker/host và thực hiện restore, kiểm tra source positions, state bytes và output revisions.
11. Đo throughput, p99 latency, heap/RSS, queue, retries, sink commits và TTL boundaries.
12. Chỉ **publish** khi mọi phần của run đã hoàn tất, số liệu khớp và không còn lỗi chưa xử lý.

Việc một test chạy 1000 lần không thấy duplicate **không chứng minh** giao thức đúng. Phải chủ động tiêm lỗi ở những ranh giới giữa **write/commit/ACK** và xem trạng thái sau restart.

## 17. Bài tập vận dụng

**Bài 1 — Định nghĩa.** At-least-once có bảo đảm handler chạy đúng một lần không?

**Đáp án:** Không. Handler có thể chạy lại khi ACK/checkpoint chưa hoàn tất. Cần idempotency nếu chỉ muốn một effect nghiệp vụ.

**Bài 2 — Crash trước ACK.** E03 đã commit vào DB nhưng consumer chết trước khi ACK offset 2. Điều gì có thể xảy ra khi restart?

**Đáp án:** E03 có thể được giao lại. Nếu sink không idempotent, có thể cộng thêm 70000 VND lần nữa; nếu có ledger/transaction đúng, không cộng lại.

**Bài 3 — Đếm theo demo.** Có 6 source records, E03 xử lý hai lần, một FAILED. Bao nhiêu delivery attempts và bao nhiêu khoản CAPTURED phân biệt?

**Đáp án:** **7 attempts**, **5 CAPTURED phân biệt**. Attempts không phải số khoản đã thu.

**Bài 4 — Tổng không idempotent.** Vì sao sink append của demo ghi total 340000 thay vì 270000?

**Đáp án:** Replay E03 +70000 được append lần hai; 270000+70000=340000.

**Bài 5 — ACK sớm.** Nếu ACK offset 2 trước khi DB ghi E03, rồi consumer crash, có khả năng nào?

**Đáp án:** E03 bị **bỏ qua sau restart**, gây thiếu 70000. Không đạt yêu cầu không mất của pipeline.

**Bài 6 — Partial batch.** B1 gồm E01..E03, đã ghi cả ba nhưng crash trước checkpoint cả B1. Nếu xử lý lại cả B1 không có idempotency, tổng có thể sai đến bao nhiêu sau khi xử lý đủ E05/E06?

**Đáp án:** Có thể **490000 VND** vì B1 đóng góp thêm 220000 một lần nữa.

**Bài 7 — Chọn key.** Có hai payments khác nhau dùng business ID khác nhưng cùng account/phút. Có nên dùng `accountId+minute` làm dedup key cho từng khoản không?

**Đáp án:** Không. Hai payments hợp lệ trong cùng nhóm sẽ bị gộp nhầm. Cần ID của từng event/business operation hoặc revision, còn GroupKey dùng cho aggregation.

**Bài 8 — Dedup marker.** Consumer commit ID E03 vào bảng `seen` rồi crash trước khi cộng total. Vì sao retry có thể làm thiếu tiền?

**Đáp án:** Retry thấy E03 đã được xử lý và bỏ qua, trong khi total chưa được cộng. Cần transaction cho marker và aggregate, hoặc recompute từ canonical event table.

**Bài 9 — UPDATE.** Payment P1 rev1=100000, rev2=80000 là snapshot thay thế. Nếu rev2 có eventId khác, chỉ dedup theo eventId có đủ không?

**Đáp án:** Không. Cần business revision, rút 100000 rồi cộng 80000; E101 không phải delivery trùng của E100.

**Bài 10 — Event time.** E03 xảy ra 10:00:50 nhưng replay khi consumer chạy lúc 10:06. Nó thuộc nhóm phút nào?

**Đáp án:** **B/10:00 UTC**, không phải B/10:06; retry không thay event time.

**Bài 11 — Kafka-like offset.** Offset 10 và 12 hoàn tất, 11 chưa được commit vào sink. Có thể báo nguồn rằng đã xong toàn bộ tới 12 không?

**Đáp án:** Không. Tiến trình liên tục của partition còn lỗ hổng ở 11, commit vượt có thể làm mất 11 sau restart.

**Bài 12 — DLQ.** Một record sai schema được chuyển vào DLQ theo chính sách. ACK nguồn sau khi DLQ commit có nghĩa giao dịch đã tính thành công trong KPI không?

**Đáp án:** Không. Nó có thể chỉ là **hoàn thành tuyến lỗi**, cần report/quarantine và quy trình sửa; KPI accepted riêng.

**Bài 13 — TTL.** Source có thể replay trong 24 giờ nhưng dedup IDs chỉ giữ 10 phút. Nguy cơ?

**Đáp án:** Delivery cũ sau TTL bị coi mới, tạo effect trùng. Cần horizon dài hơn hoặc có cơ chế bảo vệ/backfill.

**Bài 14 — Retry HTTP.** API báo timeout nhưng có thể đã thực hiện side effect. Nên retry với UUID mới không?

**Đáp án:** Không nếu đó là cùng business operation. Dùng **idempotency key ổn định**, kiểm tra trạng thái nếu hỗ trợ và tuân TTL/contract của API.

**Bài 15 — Nhiều sinks.** Một DB đã commit, HTTP API bên ngoài chưa thành công. Dùng một DB transaction có bảo vệ cả HTTP không?

**Đáp án:** Không. Cần outbox/inbox, idempotency, compensation hoặc giao thức phù hợp với phạm vi nhiều hệ thống.

**Bài 16 — Backpressure.** Nguồn 12000 events/s, sink 9000 events/s. Sau 60 giây backlog tăng bao nhiêu nếu tải ổn định?

**Đáp án:** Khoảng **180000 events**. Cần điều tiết, tăng năng lực sink hoặc durable queue; retry không tự xóa bottleneck.

**Bài 17 — Changelog.** Consumer nhận hai tổng `B/10:00` revision 1 là 70000, revision 2 là 90000. Có được cộng chúng thành 160000 không?

**Đáp án:** Không nếu chúng là **hai tổng thay thế**. Phải dùng revision mới nhất, hoặc xử lý delta riêng có change ID.

**Bài 18 — Báo cáo bảo đảm.** Hệ dùng at-least-once broker, database unique eventId và checkpoint state, nhưng còn gọi một external API không idempotent. Có thể ghi “exactly-once toàn pipeline” không?

**Đáp án:** Không khi chưa chứng minh external side effect được bảo vệ. Phải mô tả từng lớp: at-least-once delivery, idempotent DB effect, và API vẫn có nguy cơ duplicate.

## 18. Checklist triển khai và tổng kết

### 18.1. Checklist trước khi công bố bảo đảm

1. **Phạm vi bảo đảm:** delivery, state processing hay sink effect? Với source, partitions, version nào?
2. **Nguồn có thể replay:** retention, durability, replication, source snapshot/offset và khả năng phục hồi đã rõ chưa?
3. **ACK sau điều gì:** handler trả về, state checkpoint, sink durable commit hay DLQ commit?
4. **Offset/partition:** có lỗ hổng in-flight không? Quy ước offset cần commit là next offset hay last processed?
5. **Idempotency identity:** eventId, paymentId+revision, output changeId hoặc run-partition-attempt? Có thể nhầm hai sự kiện khác không?
6. **Dedup durability:** ledger có sống qua worker/JVM/host crash không? TTL có phù hợp replay horizon?
7. **Atomic boundary:** marker dedup, aggregate state, source progress và sink commit tương thích ở điểm nào?
8. **Timeout ambiguity:** nếu sink đã commit nhưng client không nhận ACK, retry có kiểm tra/cùng ID không?
9. **Business revision:** UPDATE/DELETE/compensating events có before/after, version và chuyển khóa đúng không?
10. **Event time và windows:** replay có thay đổi group key không? Watermark/late policy có xử lý correction không?
11. **Micro-batch:** có thể replay nguyên lô không? Partial commits và output attempts được nhận diện thế nào?
12. **Distributed ownership:** worker cũ/mới có cùng ghi key không? Có checkpoint/rescaling/fencing không?
13. **Backpressure:** queue, in-flight, retry, sink QPS, source lag có giới hạn và metric không?
14. **Poison events:** lỗi dữ liệu nào được DLQ, khi nào ACK, ai chịu trách nhiệm reprocess?
15. **Đối soát:** canonical IDs, count/sum theo key, source cut, output revision có khớp oracle không?
16. **Publish:** có phân biệt staging/provisional/finalized và bảo vệ consumer khỏi output dở không?
17. **Kiểm thử lỗi:** có inject crash ở **trước/sau sink commit và trước/sau source ACK** không?
18. **Cam kết ngôn từ:** tài liệu SLA có nói đúng điều hệ thật hỗ trợ, thay vì gọi chung “exactly-once” không?

### 18.2. Một hợp đồng mẫu

> “Nguồn sự kiện được lưu bền vững theo partition và giữ đủ replay horizon đã cam kết. Consumer chỉ xác nhận source progress sau khi sink effect hoặc tuyến xử lý lỗi đã được commit an toàn. Các event CAPTURED VND có ID bất biến và được áp dụng một lần theo unique event ledger; cập nhật aggregate cùng transaction với ghi ledger. Delivery có thể xảy ra nhiều lần sau timeout/restart. Output tổng theo `(accountId, minuteStartUtc)` được công bố dưới dạng snapshot/upsert versioned; consumer không cộng các tổng thay thế. Checkpoint, retry, DLQ và backfill có quy trình riêng. Kết quả được đối soát theo canonical event IDs, count/sum, source snapshot và output revision.”

Đặc tả này **không che giấu rằng delivery có thể trùng**; nó mô tả rõ cách bảo vệ **hiệu ứng nghiệp vụ** và các giả định cần duy trì.

### 18.3. Điều quan trọng nhất cần nhớ

**At-least-once** bảo vệ khả năng **nhận/xử lý lại** phần chưa được xác nhận khi lỗi, trong phạm vi nguồn và hợp đồng có thể replay. Giá phải trả là cùng event **có thể được giao và chạy nhiều lần**. Vì thế:

- **ACK sau durable effect** giúp tránh mất vì ACK sớm, nhưng mở cửa sổ nhận lại sau khi sink đã ghi.
- **Idempotency, transaction và output revision** giúp một lần replay không biến thành hai khoản tiền, hai kết quả cuối hoặc hai external side effects.
- **Checkpoint/source position, dedup state, event time, window state và sink** phải được thiết kế chung; mỗi thành phần riêng lẻ không chứng minh đúng end-to-end.
- **Đối soát theo event ID, group key, count, sum, version** mới cho thấy kết quả kinh doanh đúng, không chỉ việc handler chạy không lỗi.

**Kết luận:** Chọn at-least-once là lựa chọn thực dụng cho nhiều pipeline DATA_PROCESSING cần tránh bỏ sót dữ liệu, nhưng để báo cáo **đúng**, phải chủ động thiết kế **replay an toàn và idempotent effect** ở ranh giới nghiệp vụ/sink.
