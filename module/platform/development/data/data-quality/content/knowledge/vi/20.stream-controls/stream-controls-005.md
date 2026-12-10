# Khử trùng khi sự kiện được giao lại hoặc phát lại

## Mục tiêu học tập

Trong chương **Kiểm soát luồng** của module **DATA_QUALITY**, một sự kiện nghiệp vụ có thể xuất hiện nhiều lần tại consumer ngay cả khi hệ thống nguồn chỉ phát sinh sự kiện đó một lần. Broker gửi lại sau khi chưa nhận ACK, consumer khởi động lại từ checkpoint cũ, một job backfill phát lại lịch sử hoặc đội vận hành chủ động replay DLQ đều có thể tạo **nhiều lần giao cùng một logical event**.

Nếu mỗi lần nhận được xử lý thành một giao dịch mới, pipeline có thể **đếm trùng đơn hàng, cộng trùng doanh thu, ghi trùng ledger hoặc phát lặp thông báo**. Ngược lại, nếu dùng khóa khử trùng sai, hệ thống có thể xóa nhầm **hai sự kiện nghiệp vụ khác nhau** hoặc bỏ một **correction hợp lệ**.

Bài này áp dụng trong phạm vi **DATA_QUALITY**: đánh giá theo độ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, thay vì chỉ kiểm tra định dạng. Người học sẽ làm data profiling, đặt quy tắc và chỉ số, phát hiện bất thường, phân loại bản ghi lỗi, giám sát pipeline và thực hành bằng **PostgreSQL/Java 17**.

Sau bài học, người học có thể:

1. Phân biệt **logical event**, **delivery attempt**, **redelivery**, **replay**, **correction** và **business state update**.
2. Giải thích vì sao giao nhận **at-least-once** thường tạo bản giao lại; phân biệt **deduplication**, **idempotency** và giới hạn của tuyên bố **exactly-once**.
3. Thiết kế khóa khử trùng theo **namespace của nguồn + tenant + stable event_id**, không dùng một cách máy móc order_id, received_at, offset hoặc số tiền.
4. Phân loại **FIRST_ACCEPTED**, **DUPLICATE_REDELIVERY**, **CONFLICT_SAME_EVENT_ID** và **UNKNOWN_DEPENDENCY**, có phân biệt payload giống và payload mâu thuẫn.
5. Tính đúng **tử số/mẫu số**, theo dõi lỗi mất hoặc nhân sự kiện và kiểm soát điều kiện phát hành.
6. Dùng **PostgreSQL** phân tích bộ 12 deliveries; kiểm tra 8 logical events, 3 lần giao trùng hoàn toàn, 1 conflict và tổng tiền.
7. Dùng **Java 17** tái hiện kết quả, nhận biết giới hạn của Map in-memory khi restart/replay.
8. Thiết kế **inbox idempotency ledger, transaction/ACK ordering, outbox, concurrency safety, TTL, watermark, backfill và DLQ replay**.
9. Xử lý sự kiện đến không đúng thứ tự, CDC/tombstone, nhiều partitions, nâng cấp schema và correction có version mà không xóa mất thông tin hợp lệ.

> **Nguyên tắc:** Dùng **danh tính sự kiện nghiệp vụ ổn định** để kiểm soát **số lần xử lý tác động**, không đồng nhất nó với số lần broker giao. Một bản giao lại đúng payload cần được bỏ qua ở tác động nghiệp vụ; một payload khác dùng lại cùng event_id cần **điều tra xung đột**, không được tự ghi đè.

## 1. Từ sự kiện nguồn đến tác động nghiệp vụ

### 1.1. Sự kiện logic khác bản giao của broker

| Khái niệm | Ý nghĩa | Có thể thay đổi giữa các lần nhận? |
|---|---|---|
| **Logical event** | Một sự thật/chuyển trạng thái do nguồn phát hành, có danh tính ổn định | Danh tính và nội dung bất biến theo contract |
| **Event ID** | Khóa nhận diện logical event trong namespace của nguồn | **Không** với redelivery cùng logical event |
| **Delivery attempt** | Một lần broker đưa message tới consumer | **Có**, có thể có attempt ID hoặc receive time khác |
| **Transport offset** | Vị trí trong một topic/partition/queue cụ thể | Có thể đổi khi republish sang luồng khác |
| **Redelivery** | Giao lại vì consumer chưa ACK hoặc bị retry | Payload nghiệp vụ thường giống |
| **Replay/backfill** | Đọc và phát lại dữ liệu lịch sử có chủ đích | Có thể dùng topic, offset, envelope khác |
| **Correction event** | Sự kiện mới sửa trạng thái/giá trị được chấp nhận trước đó | **Event ID mới** hoặc revision ID hợp lệ theo contract |
| **Business entity ID** | Ví dụ order_id, đại diện thực thể tồn tại qua nhiều sự kiện | **Có thể lặp ở nhiều logical events hợp lệ** |

Một đơn O104 có thể phát lần lượt **ORDER_CREATED**, **ORDER_PAID** và **ORDER_REFUNDED**. Ba sự kiện có cùng order_id nhưng **khác event_id và ngữ nghĩa**; dùng order_id làm dedupe key sẽ xóa mất hai sự kiện hợp lệ.

Ngược lại, một event_id có thể được giao bốn lần do retry: **một logical event, bốn deliveries**. Mục tiêu là một tác động nghiệp vụ tương ứng với logical event, không phải bốn tác động.

### 1.2. Tình huống ACK bị mất

~~~text
Nguồn phát E101
    |
    v
Broker lưu E101
    |
    v
Consumer nhận E101 (attempt #1)
    |
    v
Database commit cập nhật doanh thu thành công
    |
    x  Consumer crash trước khi ACK offset/message
    |
    v
Broker gửi lại E101 (attempt #2)
    |
    v
Consumer phải phát hiện E101 đã commit để không cộng tiếp lần 2
~~~

Đây là hành vi bình thường có thể có khi **at-least-once delivery**. Không thể đơn giản ACK trước xử lý để khỏi nhận lại: nếu crash **sau ACK nhưng trước DB commit**, hệ thống có thể **mất dữ liệu**.

Một consumer đáng tin thường:

1. Nhận envelope và kiểm tra danh tính sự kiện.
2. Trong một ranh giới transaction nhất quán, **ghi nhận event_id đã xử lý và tác động nghiệp vụ**.
3. Commit transaction bền vững.
4. Chỉ sau đó ACK/commit offset.
5. Nếu broker giao lại, tra ledger thấy đã xử lý → **không lặp side effect** nhưng vẫn ACK thành công.

Đây là **at-least-once + idempotent processing**, không phải lời hứa tuyệt đối rằng mọi hệ thống bên ngoài sẽ chỉ thấy một lần tác động.

### 1.3. At-most-once, at-least-once và exactly-once

| Ngữ nghĩa | Lợi ích | Rủi ro/điều kiện |
|---|---|---|
| **At-most-once** | Tránh một số retry/duplicate | Có thể mất message nếu ACK trước khi xử lý |
| **At-least-once** | Có thể phục hồi sau crash | Phải kiểm duplicate/redelivery ở consumer |
| **Exactly-once trong phạm vi engine** | Trạng thái/ghi ra hệ thống được engine hỗ trợ có thể nhất quán theo transaction | Phạm vi cụ thể; side effect tới API ngoài không tự được bảo đảm |
| **Effectively-once ở business state** | Mỗi logical event tạo tối đa một tác động nghiệp vụ bền vững | Cần stable key, ledger, atomic commit, idempotent downstream và replay policy |

**Không nhầm thông điệp giao một lần với tác động nghiệp vụ một lần.** Một sản phẩm có thể bảo đảm transaction trong broker nhưng vẫn gọi HTTP API thanh toán hai lần nếu không dùng idempotency key phía API.

### 1.4. Dedupe không thay thế các chiều dữ liệu chất lượng khác

- **Uniqueness:** một logical event không bị áp nhiều lần.
- **Completeness:** mọi event kỳ vọng có tới và được xử lý không? Bỏ duplicate không giúp tìm event chưa bao giờ tới.
- **Validity:** event_id đúng schema, amount thuộc miền hợp lệ, trạng thái có thể chuyển hợp pháp?
- **Accuracy:** nội dung event phản ánh nghiệp vụ đúng không? Duplicate đúng payload vẫn có thể chứa amount sai.
- **Consistency:** thứ tự, version, currency và trạng thái giữa các hệ thống có nhất quán không?
- **Timeliness:** event_at → received_at → processed_at và backfill/replay lag có đạt SLA không?

Nếu chỉ đếm raw messages và thấy tổng tăng sau replay, không thể kết luận **đơn hàng tăng thật**. Nếu dedupe bỏ mọi raw message trùng rồi chỉ nhìn số ACCEPTED, vẫn cần **expected-event manifest/ledger** để biết có mất event nào không.

## 2. Chọn khóa khử trùng có ngữ nghĩa đúng

### 2.1. Khóa đề xuất

Với hệ thống đa nguồn/đa tenant, hợp đồng ví dụ:

~~~text
logical_event_key =
    (source_system, tenant_id, event_id)

Ví dụ:
    (PAYMENT, T1, EVT-101)
~~~

Các field phải có ý nghĩa ổn định:

- **source_system** phân biệt không gian định danh của từng nhà phát hành.
- **tenant_id** tránh trùng event_id ở các tenant khác nhau.
- **event_id** do nguồn bảo đảm **ổn định qua redelivery/replay**.
- Nếu event_id chỉ duy nhất theo aggregate hoặc theo stream partition, phải bổ sung **scope thực sự được nguồn bảo đảm**, không tùy tiện cắt/ghép key.
- Nếu event_type là một phần namespace chính thức, có thể bổ sung theo contract; không tự thêm các field dễ thay đổi để làm cho mọi bản giao khác nhau thành key mới.

**event_version không mặc nhiên là một phần khóa**: có hệ thống event_id đại diện một bản ghi bất biến và version biểu thị business entity; có hệ thống revision_id là định danh sự kiện mới. Phải nêu rõ hợp đồng nguồn. Bài dùng event_id bất biến; correction hợp lệ phát **event_id mới**.

### 2.2. Những khóa thường gây sai

| Khóa tự chọn | Vì sao nguy hiểm |
|---|---|
| **order_id** | Cùng order có nhiều sự kiện hợp lệ |
| **amount/currency** | Hai giao dịch khác nhau có thể cùng số tiền |
| **received_at/ingested_at** | Mỗi redelivery có thời gian tiếp nhận mới |
| **delivery_attempt_id** | ID thay đổi theo lần giao lại |
| **Kafka offset đơn lẻ** | Offset chỉ có nghĩa trong topic+partition, có thể đổi sau republish |
| **Payload hash đơn thuần** | Hai logical events khác nhau có thể có payload nghiệp vụ giống |
| **event_at đơn thuần** | Nhiều sự kiện xảy ra cùng timestamp |
| **UUID mới tạo tại consumer** | Mỗi lần nhận tạo khóa mới nên không khử trùng |
| **(event_id, received_at)** | Vô tình khiến bản giao lại thành sự kiện mới |

Offset/partition và delivery ID vẫn hữu ích cho **truy vết vận chuyển, checkpoint, diagnosis**; không mặc nhiên là khóa logical event xuyên replay.

### 2.3. Kiểm payload sau khi khóa trùng

Khi thấy key đã tồn tại:

- **Payload nghiệp vụ canonical giống hoàn toàn bản chấp nhận đầu tiên:** **DUPLICATE_REDELIVERY**, không áp lại business side effect.
- **Payload nghiệp vụ khác với key cũ:** **CONFLICT_SAME_EVENT_ID**, giữ raw/evidence, chặn tác động tự động, mở incident.
- **Không truy cập được idempotency ledger:** **UNKNOWN_DEPENDENCY**, retry/hold; không coi đó là “chưa thấy nên cứ nhận”.
- **Event có cùng order_id nhưng event_id khác:** không tự kết luận duplicate; dùng state machine/version để xử lý đúng ngữ nghĩa update.

Một payload conflict có thể do nguồn **tái sử dụng ID**, bug serialization hoặc một correction được gửi **không đúng giao thức**. Không được dùng “last write wins” theo giờ nhận để thay amount nếu contract quy định event_id bất biến.

### 2.4. Byte equality, canonical equality và schema evolution

Hai envelopes có thể khác nhau vì **trace_id, broker offset, delivery_attempt, received_at, số lần retry**, dù logical event không đổi. Vì vậy phép so sánh duplicate không nên so nguyên envelope nếu metadata vận chuyển thay đổi.

Ngược lại, canonicalization quá mạnh có thể che conflict: loại bỏ một field nghiệp vụ quan trọng như currency, event_type hoặc version khiến hai payload khác được xem là bằng nhau.

Chính sách đúng cần liệt kê chính xác **immutable business fields**:

~~~text
Canonical logical payload (ví dụ):
    order_id
    event_type
    order_version
    amount + currency
    event_at/source_occurred_at

Không đưa vào canonical payload:
    received_at
    transport_offset
    delivery_attempt_id
    trace_id (nếu là metadata vận chuyển)

Nhưng phải giữ các metadata này trong raw/audit.
~~~

Có thể dùng **cryptographic digest** của serialized canonical payload, nhưng cần:
- Serialization xác định, thứ tự field ổn định, encoding thống nhất.
- Quy tắc decimal/currency/timezone/null/Unicode rõ ràng.
- Ghi **hash_algorithm + canonical_schema_version**.
- Khi có hash mismatch thì **so hoặc giữ bản gốc để điều tra**; không phụ thuộc mù quáng vào hash.
- Không đổi canonicalization giữa các run mà không ghi policy/version và có kế hoạch migration.

## 3. Nơi nào cần khử trùng?

### 3.1. Ba tầng có nhiệm vụ khác nhau

| Tầng | Vai trò | Điều không được suy diễn |
|---|---|---|
| **Broker / transport** | Có thể bảo đảm thứ tự trong một partition, checkpoint/ACK hoặc producer idempotency theo phạm vi cụ thể | Không tự dedupe mọi side effect ở DB/API |
| **Stream processor** | Dedup state, windowing, watermark, xử lý out-of-order và checkpoint | Không thể bảo đảm mãi mãi nếu state TTL bị xóa |
| **Durable business store/inbox** | Unique logical event key và transaction business effect | Vẫn cần xử lý source conflict, replay và downstream side effect |

Ở hệ thống quan trọng, kết hợp **state/cache để giảm tải** với **durable uniqueness ledger tại ranh giới side effect**. Cache có thể giúp tốc độ, nhưng TTL cache không thể là bằng chứng chắc chắn rằng một event hai tháng trước chưa từng xử lý.

### 3.2. Khử trùng ở raw hay ở business projection?

**Raw delivery log** có thể chứa nhiều bản giao cùng event_id để lưu provenance, audit, retry count và điều tra. Không nhất thiết xóa raw duplicates về mặt vật lý.

**Logical accepted events** mới cần unique key và một kết quả xử lý bền vững.

**Business projection** (ví dụ doanh thu, trạng thái order, tổng đơn theo ngày) phải phản ánh **mỗi logical event hợp lệ đúng một lần** theo ngữ nghĩa chuyển trạng thái.

~~~text
Raw deliveries:       12 hàng
Logical event inbox:   8 key được chấp nhận
Duplicate evidence:    3 bản giao trùng payload
Conflict evidence:     1 bản giao trùng ID, khác payload
Published projection:  chặn nếu conflict chưa xử lý theo policy
~~~

**Đừng bỏ raw row trùng khỏi toàn bộ hệ thống kiểm toán chỉ để báo rằng luồng có 100% uniqueness.** Raw là số lần giao; accepted events là số sự kiện logic.

### 3.3. Khi nào cần chặn phân vùng hoặc cả stream?

- **Duplicate chính xác, có key và ledger bền vững:** bỏ qua side effect, tiếp tục xử lý; có thể tăng metrics/cảnh báo nếu tỷ lệ cao.
- **Conflict cùng event_id, payload khác:** quarantine key và chặn phân vùng/batch/projection bị ảnh hưởng theo policy.
- **Mất truy cập ledger/transaction:** không thể khẳng định “đã xử lý chưa”, cần fail-closed/retry.
- **ID namespace sai hàng loạt sau deploy:** circuit breaker, điều tra schema và source ID generation.
- **Business state update out-of-order:** giữ pending/version reconciliation, không coi đó là duplicate.
- **Manifest thiếu sự kiện nguồn:** báo completeness lỗi riêng, không để dedupe làm mất dấu.

Lỗi cấp một key có thể cách ly để giữ luồng tiếp tục phân tích, nhưng **data product yêu cầu reconciliation** vẫn phải **chặn phát hành** khi còn conflict trọng yếu.


## 4. Bộ dữ liệu mẫu: 12 lượt giao cho 8 logical events

### 4.1. Hợp đồng nguồn và phép đo

Giả sử một nguồn **PAYMENT** phục vụ tenant **T1**, phát các sự kiện **ORDER_PAID**. Mỗi event có:
- **source_system, tenant_id, event_id**: logical event key.
- **order_id**: đối tượng nghiệp vụ, không dùng thay cho event_id.
- **order_version**: phiên bản trạng thái của order trong payload, không dùng để làm mỗi delivery thành key mới.
- **event_type, amount_usd, currency_code, event_at**: nội dung nghiệp vụ bất biến của một event_id.
- **received_at, arrival_no**: metadata vận chuyển, không nằm trong canonical payload.
- **source manifest** kỳ vọng tám logical events, tổng số tiền của tám sự kiện PAID là **555 USD**.
- **Source đã FINAL** tại thời điểm đối soát fixture. Một conflict chưa giải quyết là lý do **HOLD publication**.

Đơn vị của ví dụ là **sự kiện ORDER_PAID**, mỗi event ứng với một order. Trong hệ thống thực, một order có thể có nhiều sự kiện trạng thái; cần state machine và chính sách tính revenue để không nhầm event count với paid order count.

### 4.2. Tám logical events nguồn

| event_id | order_id | version | amount_usd | event_at (UTC) |
|---|---|---:|---:|---|
| EVT-101 | O101 | 1 | 100,00 | 15/11/2026 02:00 |
| EVT-102 | O102 | 1 | 50,00 | 15/11/2026 02:01 |
| EVT-103 | O103 | 1 | 75,00 | 15/11/2026 02:02 |
| EVT-104 | O104 | 1 | 120,00 | 15/11/2026 02:03 |
| EVT-105 | O105 | 1 | 40,00 | 15/11/2026 02:04 |
| EVT-106 | O106 | 1 | 80,00 | 15/11/2026 02:05 |
| EVT-107 | O107 | 1 | 60,00 | 15/11/2026 02:06 |
| EVT-108 | O108 | 1 | 30,00 | 15/11/2026 02:07 |
| **Tổng** | 8 đơn | | **555,00** | |

\[
100+50+75+120+40+80+60+30=\mathbf{555\ USD}
\]

Tất cả là USD và event_type=ORDER_PAID. UTC 02:00 tương ứng 09:00 giờ Asia/Ho_Chi_Minh; cần dùng timestamp có timezone để không tạo lại event ID theo một “ngày” tính sai.

### 4.3. Mười hai deliveries đến consumer

| arrival_no | event_id | amount | received_at (UTC) | Ý nghĩa |
|---:|---|---:|---|---|
| **1** | EVT-101 | 100 | 15/11 02:00:05 | First seen |
| **2** | EVT-102 | 50 | 15/11 02:01:05 | First seen |
| **3** | EVT-103 | 75 | 15/11 02:02:05 | First seen |
| **4** | EVT-104 | 120 | 15/11 02:03:05 | First seen |
| **5** | EVT-105 | 40 | 15/11 02:04:05 | First seen |
| **6** | EVT-106 | 80 | 15/11 02:05:05 | First seen |
| **7** | EVT-107 | 60 | 15/11 02:06:05 | First seen |
| **8** | EVT-108 | 30 | 15/11 02:07:05 | First seen |
| **9** | EVT-103 | 75 | 15/11 03:00:00 | **Exact redelivery** |
| **10** | EVT-101 | 100 | 15/11 04:00:00 | **Exact redelivery** |
| **11** | EVT-106 | 80 | 17/11 03:00:00 | **Replay sau hơn 48 giờ** |
| **12** | EVT-104 | **999** | 17/11 04:00:00 | **Conflict cùng ID** |

Ở arrival 9–11, tất cả các field của **canonical business payload** giống bản giao đầu tiên; chỉ metadata nhận khác. Arrival 12 **giữ cùng event_id EVT-104, order_id, event_type, version, event_at** nhưng số tiền đổi từ 120 thành 999 USD. Đây là **CONFLICT_SAME_EVENT_ID**, không phải một correction hợp lệ theo hợp đồng nguồn của ví dụ.

Điểm có chủ đích:
- **Arrival 11** đến hơn hai ngày sau bản đầu. Nếu hệ thống chỉ giữ cache dedupe **24 giờ**, bản phát lại này có thể được nhận nhầm thành sự kiện mới.
- **Arrival 12** không được coi là duplicate chính xác, cũng không được thay số tiền 120 bằng 999 theo chiến lược last-write-wins.
- Received time có thể chênh rất xa event time; **không thay event_at bằng received_at** để sửa thống kê.
- Không lấy số tiền, order_id hoặc thời điểm nhận làm khóa dedupe.

### 4.4. Quy tắc phân loại

~~~text
Với mỗi delivery hợp lệ và key=(source, tenant, event_id):

Nếu key chưa tồn tại trong durable idempotency ledger:
    ACCEPT_FIRST
    Ghi canonical payload và business effect trong transaction.

Nếu key đã tồn tại và canonical payload giống:
    DUPLICATE_REDELIVERY
    Không tác động nghiệp vụ lần nữa; ghi duplicate attempt.

Nếu key đã tồn tại và canonical payload khác:
    CONFLICT_SAME_EVENT_ID
    Không tự ghi đè; quarantine, alert và HOLD theo policy.

Nếu ledger/transaction không sẵn sàng:
    UNKNOWN_DEPENDENCY
    Retry/hold, không tự cho rằng key chưa được xử lý.
~~~

Bộ ví dụ đã giả định mọi delivery có event_id/schema/currency hợp lệ. Production phải **validate key, payload và tenant/source contract trước khi nhận**; không để key NULL, event_id rỗng hoặc payload sai định dạng làm ô nhiễm ledger.

### 4.5. Bảng kết quả mong đợi

| Verdict | Arrival | Count | Ý nghĩa |
|---|---|---:|---|
| **ACCEPT_FIRST** | 1–8 | **8** | Tám logical events đầu tiên |
| **DUPLICATE_REDELIVERY** | 9, 10, 11 | **3** | Bản giao trùng payload |
| **CONFLICT_SAME_EVENT_ID** | 12 | **1** | Cùng ID nhưng amount đổi |
| **UNKNOWN_DEPENDENCY** | — | **0** | Ledger giả định sẵn sàng |
| **Tổng deliveries** | 1–12 | **12** | Tất cả lượt giao đều được kiểm kê |

\[
12=8+3+1
\]

Các chỉ số đúng mẫu số:

\[
\text{Exact duplicate delivery rate}
=\frac{3}{12}=\mathbf{25,00\%}
\]

\[
\text{Conflict delivery rate}
=\frac{1}{12}=\mathbf{8,33\%}
\]

\[
\text{Not-first delivery rate}
=\frac{3+1}{12}=\mathbf{33,33\%}
\]

\[
\text{Accepted logical event coverage}
=\frac{8}{8}=\mathbf{100\%}
\]

Coverage **8/8** dựa trên manifest nguồn **độc lập** và chỉ nói đã thấy đủ tám logical IDs trong fixture; nó không chứng minh conflict đã được giải quyết hoặc dữ liệu đã đủ điều kiện phát hành.

### 4.6. Vì sao raw SUM bị phóng đại?

Nếu một pipeline cộng tất cả **12 deliveries** vào paid revenue:

~~~text
Tám logical events đầu tiên      555 USD
Exact duplicate EVT-103           75 USD
Exact duplicate EVT-101          100 USD
Late replay EVT-106               80 USD
Conflicting duplicate EVT-104    999 USD
----------------------------------------
Naive delivery sum              1809 USD

Correct first-accepted sum       555 USD
Naive inflation                 1254 USD
~~~

\[
1809-555=\mathbf{1254\ USD}
\]

**Duplicate volume** chỉ là **3 deliveries**, conflict volume **1 delivery**. Không được gộp conflict vào “đã dedupe thành công” để làm đẹp chỉ số, vì còn một bất nhất nguồn cần điều tra.

### 4.7. Batch/publication gate trong bài

Hợp đồng output yêu cầu:
- Source manifest đã FINAL, có đúng tám logical event IDs và 555 USD.
- Các accepted keys không bị nhân tác động.
- Mọi conflict cùng event_id được xử lý có chứng cứ.
- Projection đã chốt không lấy amount từ delivery conflict.
- Có audit cho duplicate/replay và transaction đảm bảo side effects.

~~~text
SOURCE_MANIFEST_MATCH       PASS (8/8 keys, 555 USD)
ACCEPTED_EVENT_UNIQUENESS  PASS (8 unique keys)
EXACT_REDELIVERIES         3, skipped business side effects
CONFLICTING_DELIVERIES     1 (EVT-104)
BATCH_GATE                 HOLD_CONFLICT_IDENTITY
PUBLICATION                BLOCKED
CLEAN_CANDIDATE            8 logical events, 555 USD
~~~

**Tám sự kiện sạch nằm ở staging**. Nếu data product cần công bố số tiền **đã đối soát toàn lô**, không publish snapshot khi còn conflict chưa điều tra. Một hệ thống có thể cho phép **chỉ quarantine key conflict** và tiếp tục xử lý phân vùng độc lập, nhưng điều đó **không tự đồng nghĩa được công bố báo cáo toàn bộ**.

## 5. Phân biệt redelivery với correction và update

### 5.1. Một sự kiện mới cho cùng order không nhất thiết là duplicate

Ví dụ sau khi EVT-104 (ORDER_PAID, O104, v1, 120 USD) được xác nhận, hệ thống nghiệp vụ phát một sự kiện **mới**:

~~~text
event_id = EVT-109
order_id = O104
event_type = ORDER_AMOUNT_CORRECTED
order_version = 2
new_amount_usd = 125
reason = adjustment approved by source
~~~

Event EVT-109 có **event_id mới**, vì vậy **không phải redelivery của EVT-104**. Consumer cần xử lý ngữ nghĩa correction để cập nhật projection từ **120 → 125**, chứ không cộng thêm 125 như một khoản doanh thu độc lập.

Nếu source correction dùng **same event ID + revision number**, policy phải định nghĩa một cách rõ ràng rằng identity của revision là gì, ví dụ (event_id, immutable revision_id), và không để broker re-delivery làm thay đổi nó. Bài dùng event_id bất biến để dễ kiểm chứng.

### 5.2. State version và out-of-order delivery

Ví dụ consumer nhận version 2 của order trước version 1. Đó có thể là **out-of-order**, không phải duplicate. Hệ thống có các lựa chọn theo data contract:

- Chỉ áp version mới nếu **version > current_version**, có kiểm gap và lineage.
- Đưa version chưa đủ tiền nhiệm vào **pending/reorder buffer**.
- Dùng cơ chế sequence per aggregate/partition để giữ thứ tự nếu nguồn bảo đảm.
- Nếu nhận version **thấp hơn** current và nguồn chứng minh đây là event đã xử lý, có thể bỏ qua tác động projection nhưng vẫn giữ audit.
- Nếu version mới có cùng event_id cũ nhưng payload mâu thuẫn, phải theo **conflict protocol**, không tự biến thành update.

**Deduplication không tự giải quyết ordering**. Có thể xử lý mỗi logical event đúng một lần nhưng vẫn tạo trạng thái cuối sai do sự kiện được áp theo thứ tự nghiệp vụ không đúng.

### 5.3. CDC replay, snapshots và tombstones

Với Change Data Capture:

- **Snapshot row** có thể mô tả trạng thái hiện tại, khác với update event; không tự cộng cả hai vào cùng metric event count.
- Các CDC records có thể dùng **source commit position + transaction ID + row ordinal** để nhận dạng **một biến đổi**, nhưng chỉ khi connector/source cung cấp hợp đồng ổn định qua backfill.
- Một **DELETE/tombstone** hợp lệ là một thay đổi nghiệp vụ, không được lọc mất chỉ vì payload rỗng.
- Khi reset connector, republish có thể đổi transport offset, nên dedupe dựa vào offset của topic mới có thể thất bại.
- Khi snapshot cũ và live stream overlap, cần **snapshot boundary/LSN/version reconciliation** để không áp cùng sự thay đổi hai lần.
- Có thể cần **per-entity last-applied version** bên cạnh **inbox event_id ledger**.

Nói “khử trùng CDC theo primary key của bảng nguồn” chỉ đúng nếu mục tiêu là **giữ trạng thái cuối của entity**, không đúng cho hệ thống muốn **giữ đầy đủ lịch sử mọi update**.

## 6. TTL, watermark và khoảng thời gian kiểm tra

### 6.1. Dedupe-state TTL không đồng nghĩa độ trễ sự kiện được phép

Một stream processor có thể xóa state key sau một **time-to-live** để tránh tăng bộ nhớ vô hạn. Nhưng cần hỏi:

- Replay lịch sử tối đa bao lâu?
- Consumer hoặc broker có thể gửi lại sau mấy ngày?
- DLQ có thể được vận hành phát lại sau mấy tháng?
- Có batch backfill nào đọc từ archive cũ?
- Data product được phép sửa quá khứ trong bao lâu?
- Có durable inbox/unique constraint phía DB giữ được identity cũ không?

Nếu TTL là **24 giờ** mà arrival 11 đến **hơn 48 giờ sau**, cache có thể quên EVT-106 và chấp nhận lại. Với báo cáo tài chính, nên có **durable idempotency ledger** với retention theo policy nghiệp vụ; không lấy TTL RAM làm ranh giới correctness duy nhất.

### 6.2. Watermark và allowed lateness phục vụ mục đích khác

- **Event time:** thời điểm nghiệp vụ; xác định cửa sổ báo cáo.
- **Received time:** thời điểm broker/consumer thấy lần giao; dùng đo ingest lag và retry.
- **Processing time:** lúc consumer xử lý; dùng đo throughput/latency.
- **Watermark:** tiến độ event-time theo policy của processor; dùng quyết định cửa sổ đã có thể chốt chưa.
- **Allowed lateness:** chính sách xử lý sự kiện đến sau khi watermark tiến triển; có thể cho side output, correction hoặc drop theo hợp đồng.
- **Dedup retention:** khoảng giữ danh tính đã thấy để tránh áp lại; không tự bằng allowed lateness.

Một event có **event_at thuộc tháng trước** nhưng được phát lại tháng này vẫn là **same logical event** nếu key giống; không được biến nó thành sự kiện mới chỉ vì window event-time trước đã đóng.

### 6.3. Tạo cửa sổ theo event time, không theo received_at

Sự kiện nhận lại hôm nay có thể thuộc cửa sổ doanh thu tuần trước. Nếu dùng received_at để GROUP BY, một redelivery có thể xuất hiện như giao dịch tuần này, gây **drift và tăng doanh thu giả**.

Dedupe trước khi tính business projection, giữ event_at gốc, chỉ publish correction/backfill vào kỳ trước thông qua **revision policy**. Không xóa mất dấu vết rằng dữ liệu đến muộn khi đánh giá timeliness.

### 6.4. Không để replay vượt retention làm mất tính đúng

Các biện pháp:

1. Giữ durable key ledger qua khoảng replay cần bảo vệ.
2. Nếu purge theo retention, phải có chiến lược **idempotent recompute from snapshot** hoặc unique constraint dài hạn ở đích.
3. Replay trong namespace/batch riêng với **run_id**, nhưng vẫn dùng **logical event key cũ** để tránh áp business effect hai lần.
4. Không để replay-run ID thành một phần khóa dedupe của logical events, trừ khi đang xây output cô lập hoàn toàn và không nhập lại vào trạng thái cũ.
5. Kiểm tra idempotency khi **broker retry, service restart, long-term archive replay và operator DLQ replay**.
6. Nếu không bảo đảm được dedupe cho lịch sử đã xóa ledger, phải trả **UNKNOWN_REPLAY_HISTORY**, không tự coi key là mới và apply vào sản phẩm đã chốt.


## 7. PostgreSQL: kiểm kê deliveries và xác định trùng đúng nghĩa

Phần này dùng **PostgreSQL** với bảng/view tạm để có thể tái hiện ví dụ mà không đụng dữ liệu sản xuất. Các câu lệnh trong mục 7.1–7.9 có thể chạy tuần tự trong một kết nối. Hợp đồng đã xác minh event_id ổn định theo **source_system + tenant_id**; có thứ tự arrival_no xác định chỉ để tái dựng fixture.

### 7.1. Nạp 12 deliveries ở dạng đã parse

~~~sql
CREATE TEMP TABLE dq_stream_deliveries (
    arrival_no integer PRIMARY KEY,
    scope_id text NOT NULL,
    source_system text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    order_id text NOT NULL,
    event_type text NOT NULL,
    order_version integer NOT NULL CHECK (order_version > 0),
    amount_usd numeric(12,2) NOT NULL CHECK (amount_usd >= 0),
    currency_code text NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL
);

INSERT INTO dq_stream_deliveries
(arrival_no, scope_id, source_system, tenant_id,
 event_id, order_id, event_type, order_version,
 amount_usd, currency_code, event_at, received_at)
VALUES
(1,'SCOPE-A','PAYMENT','T1','EVT-101','O101','ORDER_PAID',1,
 100.00,'USD','2026-11-15 02:00:00+00','2026-11-15 02:00:05+00'),
(2,'SCOPE-A','PAYMENT','T1','EVT-102','O102','ORDER_PAID',1,
  50.00,'USD','2026-11-15 02:01:00+00','2026-11-15 02:01:05+00'),
(3,'SCOPE-A','PAYMENT','T1','EVT-103','O103','ORDER_PAID',1,
  75.00,'USD','2026-11-15 02:02:00+00','2026-11-15 02:02:05+00'),
(4,'SCOPE-A','PAYMENT','T1','EVT-104','O104','ORDER_PAID',1,
 120.00,'USD','2026-11-15 02:03:00+00','2026-11-15 02:03:05+00'),
(5,'SCOPE-A','PAYMENT','T1','EVT-105','O105','ORDER_PAID',1,
  40.00,'USD','2026-11-15 02:04:00+00','2026-11-15 02:04:05+00'),
(6,'SCOPE-A','PAYMENT','T1','EVT-106','O106','ORDER_PAID',1,
  80.00,'USD','2026-11-15 02:05:00+00','2026-11-15 02:05:05+00'),
(7,'SCOPE-A','PAYMENT','T1','EVT-107','O107','ORDER_PAID',1,
  60.00,'USD','2026-11-15 02:06:00+00','2026-11-15 02:06:05+00'),
(8,'SCOPE-A','PAYMENT','T1','EVT-108','O108','ORDER_PAID',1,
  30.00,'USD','2026-11-15 02:07:00+00','2026-11-15 02:07:05+00'),

-- Exact redelivery: immutable payload giữ nguyên.
(9,'SCOPE-A','PAYMENT','T1','EVT-103','O103','ORDER_PAID',1,
  75.00,'USD','2026-11-15 02:02:00+00','2026-11-15 03:00:00+00'),
(10,'SCOPE-A','PAYMENT','T1','EVT-101','O101','ORDER_PAID',1,
 100.00,'USD','2026-11-15 02:00:00+00','2026-11-15 04:00:00+00'),
-- Replay hơn 48 giờ sau, vượt một cache TTL 24h.
(11,'SCOPE-A','PAYMENT','T1','EVT-106','O106','ORDER_PAID',1,
  80.00,'USD','2026-11-15 02:05:00+00','2026-11-17 03:00:00+00'),
-- Cùng event_id EVT-104 nhưng amount 999 thay vì 120.
(12,'SCOPE-A','PAYMENT','T1','EVT-104','O104','ORDER_PAID',1,
 999.00,'USD','2026-11-15 02:03:00+00','2026-11-17 04:00:00+00');
~~~

**arrival_no** chỉ xác định thứ tự của fixture. Trong môi trường nhiều consumers/partitions, không thể lấy một thứ tự nhận toàn cục đáng tin bằng một số giả định; phải dùng transaction/unique constraint và semantics của nguồn.

**Scope-A** là phạm vi đánh giá trải qua cả ngày 15 và 17/11, không có nghĩa 12 deliveries đều thuộc cùng một ngày event time. Nó không phải thành phần của logical key.

### 7.2. Profiling từng key và số delivery attempts

~~~sql
SELECT
    source_system,
    tenant_id,
    event_id,
    count(*) AS delivery_attempts,
    min(arrival_no) AS first_arrival,
    min(received_at) AS first_received_at,
    max(received_at) AS last_received_at
FROM dq_stream_deliveries
GROUP BY source_system, tenant_id, event_id
ORDER BY event_id;
~~~

Kỳ vọng 8 keys: EVT-101, EVT-103, EVT-104 và EVT-106 mỗi key có **2 deliveries**; bốn key khác có một. Nhưng **count=2 chưa đủ** phân biệt redelivery chính xác với conflict payload.

~~~sql
SELECT
    count(*) AS delivery_rows,
    count(DISTINCT (
        source_system, tenant_id, event_id
    )) AS distinct_logical_keys,
    sum(amount_usd) AS naive_delivery_amount
FROM dq_stream_deliveries;
~~~

Kỳ vọng:

~~~text
delivery_rows=12
distinct_logical_keys=8
naive_delivery_amount=1809.00
~~~

**Không gộp tất cả các rows có cùng key bằng DISTINCT và kết luận đã khử trùng an toàn.** Phải xác minh nội dung có giống bản đã chấp nhận không; nếu khác phải báo conflict.

### 7.3. Xác định delivery đầu tiên trong bộ fixture

~~~sql
CREATE TEMP VIEW dq_first_deliveries AS
SELECT DISTINCT ON (
    source_system, tenant_id, event_id
)
    arrival_no AS first_arrival_no,
    scope_id,
    source_system,
    tenant_id,
    event_id,
    order_id,
    event_type,
    order_version,
    amount_usd,
    currency_code,
    event_at,
    received_at AS first_received_at
FROM dq_stream_deliveries
ORDER BY
    source_system,
    tenant_id,
    event_id,
    arrival_no;
~~~

**DISTINCT ON ở đây chỉ dùng để dựng bản đầu tiên phục vụ đối chiếu**, không xóa 4 bản giao còn lại và không phải kỹ thuật đảm bảo race-free khi nhiều consumers cùng xử lý. Dữ liệu production cần một unique key và transaction.

### 7.4. Phân loại tất cả deliveries, kể cả conflict

~~~sql
CREATE TEMP VIEW dq_delivery_audit AS
SELECT
    r.scope_id,
    r.arrival_no,
    r.source_system,
    r.tenant_id,
    r.event_id,
    r.order_id,
    r.amount_usd,
    r.event_at,
    r.received_at,
    f.first_arrival_no,
    f.amount_usd AS first_amount_usd,
    CASE
        WHEN r.arrival_no = f.first_arrival_no
            THEN 'ACCEPT_FIRST'
        WHEN ROW(
            r.order_id,
            r.event_type,
            r.order_version,
            r.amount_usd,
            r.currency_code,
            r.event_at
        ) IS NOT DISTINCT FROM ROW(
            f.order_id,
            f.event_type,
            f.order_version,
            f.amount_usd,
            f.currency_code,
            f.event_at
        )
            THEN 'DUPLICATE_REDELIVERY'
        ELSE 'CONFLICT_SAME_EVENT_ID'
    END AS delivery_verdict
FROM dq_stream_deliveries AS r
JOIN dq_first_deliveries AS f
  ON f.source_system = r.source_system
 AND f.tenant_id = r.tenant_id
 AND f.event_id = r.event_id;
~~~

**ROW ... IS NOT DISTINCT FROM ROW ...** so từng field, kể cả semantics của NULL. Fixture đã yêu cầu các field nghiệp vụ NOT NULL; production vẫn nên validate trước, không cho payload thiếu các field bắt buộc đi vào ledger.

**received_at không được so trong payload**, vì nó phải khác giữa các lần giao. Amount 999 ở arrival 12 khác 120 nên thành **CONFLICT_SAME_EVENT_ID**.

~~~sql
SELECT
    arrival_no,
    event_id,
    amount_usd,
    first_arrival_no,
    first_amount_usd,
    delivery_verdict
FROM dq_delivery_audit
ORDER BY arrival_no;
~~~

Kết quả trọng tâm:

~~~text
1..8:   ACCEPT_FIRST
9:      EVT-103 75.00  -> DUPLICATE_REDELIVERY
10:     EVT-101 100.00 -> DUPLICATE_REDELIVERY
11:     EVT-106 80.00  -> DUPLICATE_REDELIVERY
12:     EVT-104 999.00 -> CONFLICT_SAME_EVENT_ID
~~~

### 7.5. Tổng hợp kết quả và tỷ lệ đúng mẫu số

~~~sql
SELECT
    scope_id,
    count(*) AS deliveries,
    count(*) FILTER (
        WHERE delivery_verdict = 'ACCEPT_FIRST'
    ) AS first_accepted,
    count(*) FILTER (
        WHERE delivery_verdict = 'DUPLICATE_REDELIVERY'
    ) AS exact_redeliveries,
    count(*) FILTER (
        WHERE delivery_verdict = 'CONFLICT_SAME_EVENT_ID'
    ) AS conflicting_deliveries,
    sum(amount_usd) AS naive_all_deliveries_amount,
    sum(amount_usd) FILTER (
        WHERE delivery_verdict = 'ACCEPT_FIRST'
    ) AS first_accepted_amount,
    sum(amount_usd) FILTER (
        WHERE delivery_verdict = 'DUPLICATE_REDELIVERY'
    ) AS duplicate_delivery_amount,
    sum(amount_usd) FILTER (
        WHERE delivery_verdict = 'CONFLICT_SAME_EVENT_ID'
    ) AS conflicting_delivery_amount,
    round(
        100.0 * count(*) FILTER (
            WHERE delivery_verdict = 'DUPLICATE_REDELIVERY'
        ) / nullif(count(*), 0), 2
    ) AS exact_redelivery_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE delivery_verdict = 'CONFLICT_SAME_EVENT_ID'
        ) / nullif(count(*), 0), 2
    ) AS conflict_pct
FROM dq_delivery_audit
GROUP BY scope_id;
~~~

Kết quả:

~~~text
deliveries                 = 12
first_accepted             = 8
exact_redeliveries         = 3
conflicting_deliveries     = 1
naive_all_deliveries_amount= 1809.00
first_accepted_amount      = 555.00
duplicate_delivery_amount  = 255.00
conflicting_delivery_amount= 999.00
exact_redelivery_pct       = 25.00
conflict_pct               = 8.33
~~~

Kiểm toán bất biến:

\[
12=8+3+1;\qquad
1809=555+255+999
\]

Đối với **đầu ra báo cáo đã chốt**, chỉ số tiền 555 USD là **candidate đúng theo lần giao đầu tiên**; vì vẫn có conflict cần xét, publication gate có thể chặn cả scope.

### 7.6. Đối soát với danh sách logical events kỳ vọng

Một manifest chỉ chứa số lượng 8 có thể bị lừa nếu **một ID thiếu và một ID lạ xuất hiện thay thế**. Cần nguồn độc lập cung cấp tập expected event IDs hoặc ledger nhận dạng có thể đối soát.

~~~sql
CREATE TEMP TABLE dq_expected_logical_events (
    scope_id text NOT NULL,
    source_system text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    PRIMARY KEY (
        source_system, tenant_id, event_id
    )
);

INSERT INTO dq_expected_logical_events VALUES
('SCOPE-A','PAYMENT','T1','EVT-101'),
('SCOPE-A','PAYMENT','T1','EVT-102'),
('SCOPE-A','PAYMENT','T1','EVT-103'),
('SCOPE-A','PAYMENT','T1','EVT-104'),
('SCOPE-A','PAYMENT','T1','EVT-105'),
('SCOPE-A','PAYMENT','T1','EVT-106'),
('SCOPE-A','PAYMENT','T1','EVT-107'),
('SCOPE-A','PAYMENT','T1','EVT-108');
~~~

Tìm logical events **nguồn yêu cầu nhưng chưa hề nhận**:

~~~sql
SELECT e.event_id
FROM dq_expected_logical_events AS e
LEFT JOIN dq_first_deliveries AS f
  ON f.source_system = e.source_system
 AND f.tenant_id = e.tenant_id
 AND f.event_id = e.event_id
WHERE f.event_id IS NULL
ORDER BY e.event_id;
~~~

Tìm logical events **đã nhận nhưng không thuộc manifest**:

~~~sql
SELECT f.event_id
FROM dq_first_deliveries AS f
LEFT JOIN dq_expected_logical_events AS e
  ON e.source_system = f.source_system
 AND e.tenant_id = f.tenant_id
 AND e.event_id = f.event_id
WHERE e.event_id IS NULL
ORDER BY f.event_id;
~~~

Trong fixture, **cả hai truy vấn trả 0 dòng**. Trong production có thể có event đến sau cutoff, event của scope khác hoặc manifest chưa chốt; cần reason UNKNOWN/OUT_OF_SCOPE theo hợp đồng thay vì tự xóa.

### 7.7. Manifest cấp scope và quality gate

~~~sql
CREATE TEMP TABLE dq_stream_manifest (
    scope_id text PRIMARY KEY,
    expected_unique_events integer NOT NULL
        CHECK (expected_unique_events >= 0),
    expected_amount numeric(14,2) NOT NULL,
    source_final boolean NOT NULL,
    reference_final boolean NOT NULL
);

INSERT INTO dq_stream_manifest VALUES
('SCOPE-A', 8, 555.00, true, true);
~~~

~~~sql
CREATE TEMP VIEW dq_stream_release_gate AS
WITH stats AS (
    SELECT
        scope_id,
        count(*) AS deliveries,
        count(*) FILTER (
            WHERE delivery_verdict = 'ACCEPT_FIRST'
        ) AS first_accepted,
        count(*) FILTER (
            WHERE delivery_verdict = 'DUPLICATE_REDELIVERY'
        ) AS exact_duplicates,
        count(*) FILTER (
            WHERE delivery_verdict = 'CONFLICT_SAME_EVENT_ID'
        ) AS conflicts,
        coalesce(
            sum(amount_usd) FILTER (
                WHERE delivery_verdict = 'ACCEPT_FIRST'
            ), 0
        ) AS accepted_amount
    FROM dq_delivery_audit
    GROUP BY scope_id
)
SELECT
    m.scope_id,
    m.expected_unique_events,
    coalesce(s.deliveries, 0) AS deliveries,
    coalesce(s.first_accepted, 0) AS first_accepted,
    coalesce(s.exact_duplicates, 0) AS exact_duplicates,
    coalesce(s.conflicts, 0) AS conflicts,
    m.expected_amount,
    coalesce(s.accepted_amount, 0) AS accepted_amount,
    CASE
        WHEN m.source_final IS NOT TRUE
          OR m.reference_final IS NOT TRUE
            THEN 'UNKNOWN_SOURCE_NOT_FINAL'
        WHEN coalesce(s.first_accepted, 0)
             <> m.expected_unique_events
          OR coalesce(s.accepted_amount, 0)
             <> m.expected_amount
            THEN 'FAIL_MANIFEST_RECONCILIATION'
        WHEN coalesce(s.conflicts, 0) > 0
            THEN 'HOLD_CONFLICT_IDENTITY'
        ELSE 'PASS_RELEASE'
    END AS batch_verdict
FROM dq_stream_manifest AS m
LEFT JOIN stats AS s
  ON s.scope_id = m.scope_id;
~~~

~~~sql
SELECT
    scope_id,
    expected_unique_events,
    deliveries,
    first_accepted,
    exact_duplicates,
    conflicts,
    expected_amount,
    accepted_amount,
    batch_verdict
FROM dq_stream_release_gate;
~~~

Kết quả:

~~~text
scope_id= SCOPE-A
expected_unique_events=8
deliveries=12
first_accepted=8
exact_duplicates=3
conflicts=1
expected_amount=555.00
accepted_amount=555.00
batch_verdict=HOLD_CONFLICT_IDENTITY
~~~

**Số lượng và tổng tiền candidate khớp manifest nhưng batch vẫn bị HOLD vì conflict cùng event ID.** Gate này ngăn việc số tiền 999 USD bị ngầm ghi đè hoặc việc bỏ qua xung đột mà không có quyết định.

**Giới hạn minh họa:** Truy vấn gate chỉ kiểm những rule đã nêu; production cần thêm schema/version, source checksum, finalized watermark, completeness theo partition, validity của amount/currency, quyền phê duyệt correction, idempotency ledger và rollback plan. Nếu danh sách expected IDs là bắt buộc, hai phép anti-join mục 7.6 phải được đưa vào **gate chính thức**, không chỉ dùng để kiểm thủ công.

### 7.8. Lưu bảng accepted candidate và conflict riêng biệt

~~~sql
CREATE TEMP VIEW dq_accepted_event_candidates AS
SELECT
    scope_id,
    source_system,
    tenant_id,
    event_id,
    order_id,
    amount_usd,
    event_at
FROM dq_delivery_audit
WHERE delivery_verdict = 'ACCEPT_FIRST';

CREATE TEMP VIEW dq_delivery_conflicts AS
SELECT
    scope_id,
    arrival_no,
    source_system,
    tenant_id,
    event_id,
    first_amount_usd,
    amount_usd AS conflicting_amount,
    received_at
FROM dq_delivery_audit
WHERE delivery_verdict = 'CONFLICT_SAME_EVENT_ID';
~~~

Có **8 clean candidates** và **1 conflicting delivery**. Đó là hai tập quan sát phục vụ validation và điều tra, **không đồng nghĩa đã publish**.

Nếu có duplicate exact, vẫn nên giữ **audit delivery attempt** với received_at, transport offset, retry count, origin và trace ID thích hợp, nhưng không đưa bản giao trùng vào tổng doanh thu.

### 7.9. Truy vấn chứng minh bản replay sau hơn 24 giờ

~~~sql
SELECT
    r.event_id,
    f.first_received_at,
    r.received_at AS replay_received_at,
    r.received_at - f.first_received_at AS elapsed_since_first,
    r.amount_usd
FROM dq_stream_deliveries AS r
JOIN dq_first_deliveries AS f
  ON f.source_system = r.source_system
 AND f.tenant_id = r.tenant_id
 AND f.event_id = r.event_id
WHERE r.arrival_no = 11;
~~~

Với EVT-106, first_received_at là **15/11 02:05:05 UTC**, replay_received_at **17/11 03:00:00 UTC**; khoảng cách là **hơn 48 giờ**. Cache dedupe TTL 24 giờ đã hết hạn sẽ không còn đủ để chặn replay, nếu không có ledger dài hạn hoặc output idempotency khác.


## 8. Thiết kế consumer idempotent bằng transaction bền vững

### 8.1. Sổ idempotency/inbox và business effects

Tại database phục vụ, **idempotency ledger (inbox)** cần có **PRIMARY KEY trên logical event identity**. Các side effects nằm trong cùng database nên được cập nhật **trong cùng transaction** với việc đánh dấu key đã xử lý.

Ví dụ bảng tham khảo cho PostgreSQL:

~~~sql
-- Mô hình minh họa kiến trúc; không bắt buộc
-- chạy với bộ bảng tạm ở mục 7.
CREATE TABLE IF NOT EXISTS example_event_inbox (
    source_system text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    order_id text NOT NULL,
    event_type text NOT NULL,
    order_version integer NOT NULL,
    amount_usd numeric(12,2) NOT NULL,
    currency_code text NOT NULL,
    event_at timestamptz NOT NULL,
    canonical_schema_version integer NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source_system, tenant_id, event_id)
);

CREATE TABLE IF NOT EXISTS example_event_business_effect (
    source_system text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    order_id text NOT NULL,
    amount_usd numeric(12,2) NOT NULL,
    PRIMARY KEY (source_system, tenant_id, event_id)
);
~~~

Mô hình production cần thêm FK, source snapshot, partitioning, audit, retention, security và migration phù hợp.

Ví dụ **một logical event** được ghi trong cùng transaction:

~~~sql
BEGIN;

WITH newly_claimed AS (
    INSERT INTO example_event_inbox (
        source_system, tenant_id, event_id,
        order_id, event_type, order_version,
        amount_usd, currency_code, event_at,
        canonical_schema_version
    )
    VALUES (
        'PAYMENT','T1','EVT-101',
        'O101','ORDER_PAID',1,
        100.00,'USD',
        TIMESTAMPTZ '2026-11-15 02:00:00+00',
        1
    )
    ON CONFLICT (source_system, tenant_id, event_id)
        DO NOTHING
    RETURNING
        source_system, tenant_id, event_id,
        order_id, amount_usd
)
INSERT INTO example_event_business_effect (
    source_system, tenant_id, event_id, order_id, amount_usd
)
SELECT
    source_system, tenant_id, event_id, order_id, amount_usd
FROM newly_claimed;

COMMIT;
~~~

Nếu là lần đầu, **newly_claimed** có một row, tạo một business effect. Nếu key đã tồn tại, không ghi thêm effect.

**Quan trọng:** Đoạn code minh họa nhánh claim chưa xử lý **conflict payload**. Khi ON CONFLICT DO NOTHING không trả row, chương trình còn phải tra canonical payload đã lưu, xác định giống hay mâu thuẫn và ghi audit thích hợp. Không được đồng nhất mọi unique-key conflict với redelivery chính xác.

Đừng tách việc **SELECT xem key có chưa** và **INSERT business effect** thành các transaction độc lập, không có unique constraint. Hai consumers cùng lúc có thể đều đọc “chưa tồn tại” rồi cùng tác động. **PK/UNIQUE** phải là ranh giới phân xử cạnh tranh; cách xử lý nhánh không claim được cũng cần transaction/isolation phù hợp.

### 8.2. Commit trước ACK

~~~mermaid
flowchart TD
    A["Consumer nhận event"] --> B["Validate key, schema và payload"]
    B --> C["Mở DB transaction"]
    C --> D{"Logical event key đã được claim?"}
    D -->|Chưa có| E["Ghi inbox + business effect"]
    D -->|Đã có| F{"Canonical payload giống?"}
    F -->|Có| G["Duplicate attempt, không tác động lại"]
    F -->|Không| H["Conflict audit + quarantine + HOLD"]
    E --> I["COMMIT DB"]
    G --> I
    H --> I
    I --> J["ACK/commit broker offset"]
    J --> K["Tiếp tục"]
~~~

Nếu transaction thất bại, không ACK như thể xử lý thành công. Broker có thể giao lại và chính ledger/unique constraint chặn side effect lần thứ hai.

Với poison message/conflict, có thể **quarantine bền vững rồi ACK để tiến offset** hoặc **tạm dừng partition** tùy hợp đồng. Không ACK và bỏ payload mà không giữ raw, reason, source/version và retry state.

### 8.3. Phân tích crash points

| Điểm crash | Business effect trong DB | Broker có thể giao lại? | Hành vi đúng |
|---|---|---|---|
| Trước khi BEGIN | Chưa có | Có | Xử lý lại |
| Trong transaction, trước COMMIT | Rollback | Có | Thử lại |
| Sau COMMIT, trước ACK | **Đã commit một effect** | Có | Dedupe chặn effect thêm |
| Sau ACK | Đã commit | Có thể replay thủ công về sau | Ledger vẫn chặn |
| Sau side effect API ngoài, trước ledger commit | API có thể đã tác động | Có | Cần idempotency phía API/outbox |

Không có một thứ tự ACK đơn lẻ nào thay thế được **transaction và idempotency ở điểm phát sinh tác động**.

### 8.4. Outbox cho side effects ngoài DB

Nếu consumer cần gửi email, phát message hay gọi API thanh toán:

1. Trong **cùng transaction DB**, ghi inbox processed event và **outbox command** với idempotency key ổn định.
2. Outbox worker có thể gửi command nhiều lần do crash.
3. Dịch vụ đích cần áp **idempotency key** và ghi receipt theo contract.
4. Worker đánh dấu hoàn tất sau khi nhận confirmation đáng tin.
5. Lưu attempt count, response, deadline và chính sách retry/compensation.

**Outbox giúp không mất ý định gửi trong transaction**, nhưng **không tự chứng minh API bên ngoài chỉ xử lý một lần**. Nếu phía đích không hỗ trợ idempotency, phải thiết kế đối soát/compensation.

### 8.5. Tính bền vững, concurrency và retention

- Có **unique index/PK** theo namespace + tenant + event_id; không tin khóa Map in-memory khi nhiều consumer instances.
- Chỉ ghi nhận event xử lý thành công và business effect **trong cùng transaction**.
- Với payload conflict, giữ bản cũ và bản mới để điều tra; không last-write-wins.
- Khi chia partition hoặc shard, cần bảo đảm **cùng logical key có một điểm phân xử nhất quán**.
- Nếu reference/DB không khả dụng, trả **UNKNOWN_DEPENDENCY**, retry hoặc hold thay vì tự coi event mới.
- Quản lý retention dài đủ cho replay policy, hoặc dùng **isolated rebuild từ raw/snapshot** để không cộng dồn lại trạng thái hiện tại.
- Khi buộc xóa ledger cũ, nếu không còn bằng chứng key đã xử lý, **không tự áp replay cũ vào báo cáo đã chốt**; dùng verdict UNKNOWN_REPLAY_HISTORY.
- Không giữ payload cá nhân quá mức; có thể lưu key/fingerprint tối thiểu, nhưng phải có bảo mật và audit đúng nghĩa.


## 9. Java 17: tái hiện cùng phép đo và chính sách

Chương trình dưới đây dùng **Map in-memory** để **giải thích thuật toán phân loại**, **không phải triển khai exactly-once bền vững**. Khi khởi động lại, Map mất trạng thái; hệ thống production phải dùng inbox/DB hoặc state store đã checkpoint cùng side-effect transaction.

### 9.1. Code Java 17 đầy đủ

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class StreamRedeliveryDedupInspector {
    enum Verdict {
        ACCEPT_FIRST,
        DUPLICATE_REDELIVERY,
        CONFLICT_SAME_EVENT_ID
    }

    enum Publication {
        PASS_RELEASE,
        FAIL_SOURCE_MANIFEST,
        HOLD_CONFLICT_IDENTITY
    }

    record EventKey(
        String sourceSystem,
        String tenantId,
        String eventId
    ) {}

    record Payload(
        String orderId,
        String eventType,
        int orderVersion,
        BigDecimal amountUsd,
        String currencyCode,
        Instant eventAt
    ) {}

    record Delivery(
        int arrivalNo,
        String scopeId,
        EventKey key,
        Payload payload,
        Instant receivedAt
    ) {}

    record Decision(
        int arrivalNo,
        EventKey key,
        BigDecimal amount,
        Verdict verdict
    ) {}

    static Delivery d(
            int arrival,
            String eventId,
            String orderId,
            String amount,
            String eventAt,
            String receivedAt) {
        return new Delivery(
            arrival,
            "SCOPE-A",
            new EventKey("PAYMENT", "T1", eventId),
            new Payload(
                orderId,
                "ORDER_PAID",
                1,
                new BigDecimal(amount).setScale(
                    2, RoundingMode.UNNECESSARY),
                "USD",
                Instant.parse(eventAt)
            ),
            Instant.parse(receivedAt)
        );
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void assertMoney(
            BigDecimal actual, String expected) {
        if (actual.compareTo(new BigDecimal(expected)) != 0) {
            throw new AssertionError(
                "Expected " + expected + ", got " + actual);
        }
    }

    public static void main(String[] args) {
        List<Delivery> deliveries = List.of(
            d(1, "EVT-101", "O101", "100.00",
                "2026-11-15T02:00:00Z",
                "2026-11-15T02:00:05Z"),
            d(2, "EVT-102", "O102", "50.00",
                "2026-11-15T02:01:00Z",
                "2026-11-15T02:01:05Z"),
            d(3, "EVT-103", "O103", "75.00",
                "2026-11-15T02:02:00Z",
                "2026-11-15T02:02:05Z"),
            d(4, "EVT-104", "O104", "120.00",
                "2026-11-15T02:03:00Z",
                "2026-11-15T02:03:05Z"),
            d(5, "EVT-105", "O105", "40.00",
                "2026-11-15T02:04:00Z",
                "2026-11-15T02:04:05Z"),
            d(6, "EVT-106", "O106", "80.00",
                "2026-11-15T02:05:00Z",
                "2026-11-15T02:05:05Z"),
            d(7, "EVT-107", "O107", "60.00",
                "2026-11-15T02:06:00Z",
                "2026-11-15T02:06:05Z"),
            d(8, "EVT-108", "O108", "30.00",
                "2026-11-15T02:07:00Z",
                "2026-11-15T02:07:05Z"),

            d(9, "EVT-103", "O103", "75.00",
                "2026-11-15T02:02:00Z",
                "2026-11-15T03:00:00Z"),
            d(10, "EVT-101", "O101", "100.00",
                "2026-11-15T02:00:00Z",
                "2026-11-15T04:00:00Z"),
            d(11, "EVT-106", "O106", "80.00",
                "2026-11-15T02:05:00Z",
                "2026-11-17T03:00:00Z"),
            d(12, "EVT-104", "O104", "999.00",
                "2026-11-15T02:03:00Z",
                "2026-11-17T04:00:00Z")
        );

        Map<EventKey, Payload> seen = new HashMap<>();
        Map<Verdict, Integer> counts =
            new EnumMap<>(Verdict.class);
        for (Verdict v : Verdict.values()) {
            counts.put(v, 0);
        }
        List<Decision> audit = new ArrayList<>();

        BigDecimal acceptedAmount = BigDecimal.ZERO;
        BigDecimal naiveDeliveryAmount = BigDecimal.ZERO;
        BigDecimal duplicateAmount = BigDecimal.ZERO;
        BigDecimal conflictAmount = BigDecimal.ZERO;

        for (Delivery delivery : deliveries) {
            check(
                !delivery.receivedAt()
                    .isBefore(delivery.payload().eventAt()),
                "Invalid time order");

            EventKey key = delivery.key();
            Payload candidate = delivery.payload();

            if (key.sourceSystem().isBlank()
                    || key.tenantId().isBlank()
                    || key.eventId().isBlank()
                    || candidate.amountUsd().signum() < 0
                    || !"USD".equals(candidate.currencyCode())) {
                throw new IllegalArgumentException(
                    "Invalid key/value at arrival "
                    + delivery.arrivalNo());
            }

            naiveDeliveryAmount =
                naiveDeliveryAmount.add(candidate.amountUsd());

            Verdict result;
            Payload previous = seen.get(key);
            if (previous == null) {
                seen.put(key, candidate);
                acceptedAmount =
                    acceptedAmount.add(candidate.amountUsd());
                result = Verdict.ACCEPT_FIRST;
            } else if (previous.equals(candidate)) {
                duplicateAmount =
                    duplicateAmount.add(candidate.amountUsd());
                result = Verdict.DUPLICATE_REDELIVERY;
            } else {
                conflictAmount =
                    conflictAmount.add(candidate.amountUsd());
                result = Verdict.CONFLICT_SAME_EVENT_ID;
            }

            counts.merge(result, 1, Integer::sum);
            audit.add(new Decision(
                delivery.arrivalNo(), key,
                candidate.amountUsd(), result));
            System.out.printf(
                "%02d %s %s %s%n",
                delivery.arrivalNo(),
                key.eventId(),
                candidate.amountUsd(),
                result);
        }

        int first = counts.get(Verdict.ACCEPT_FIRST);
        int duplicates =
            counts.get(Verdict.DUPLICATE_REDELIVERY);
        int conflicts =
            counts.get(Verdict.CONFLICT_SAME_EVENT_ID);

        // Manifest mô phỏng từ nguồn độc lập.
        int expectedUniqueEvents = 8;
        BigDecimal expectedAmount =
            new BigDecimal("555.00");

        Publication publication;
        if (first != expectedUniqueEvents
                || acceptedAmount.compareTo(expectedAmount) != 0) {
            publication = Publication.FAIL_SOURCE_MANIFEST;
        } else if (conflicts > 0) {
            publication = Publication.HOLD_CONFLICT_IDENTITY;
        } else {
            publication = Publication.PASS_RELEASE;
        }

        check(audit.size() == 12, "Delivery audit incomplete");
        check(seen.size() == 8, "Logical key count");
        check(first == 8, "First count");
        check(duplicates == 3, "Duplicate count");
        check(conflicts == 1, "Conflict count");
        check(
            first + duplicates + conflicts == deliveries.size(),
            "Missing delivery verdicts");

        assertMoney(acceptedAmount, "555.00");
        assertMoney(duplicateAmount, "255.00");
        assertMoney(conflictAmount, "999.00");
        assertMoney(naiveDeliveryAmount, "1809.00");

        check(
            publication == Publication.HOLD_CONFLICT_IDENTITY,
            "Expected blocked publication");

        Delivery lateReplay = deliveries.get(10);
        Delivery firstE106 = deliveries.get(5);
        Duration elapsed = Duration.between(
            firstE106.receivedAt(),
            lateReplay.receivedAt());
        check(
            elapsed.compareTo(Duration.ofHours(48)) > 0,
            "Replay must be later than 48h");

        System.out.println("DELIVERIES=12");
        System.out.println(
            "FIRST=8 DUPLICATES=3 CONFLICTS=1");
        System.out.println(
            "ACCEPTED_AMOUNT_USD=" + acceptedAmount);
        System.out.println(
            "NAIVE_AMOUNT_USD=" + naiveDeliveryAmount);
        System.out.println("PUBLICATION=" + publication);
    }
}
~~~

### 9.2. Kết quả kỳ vọng

~~~text
01 EVT-101 100.00 ACCEPT_FIRST
02 EVT-102 50.00 ACCEPT_FIRST
03 EVT-103 75.00 ACCEPT_FIRST
04 EVT-104 120.00 ACCEPT_FIRST
05 EVT-105 40.00 ACCEPT_FIRST
06 EVT-106 80.00 ACCEPT_FIRST
07 EVT-107 60.00 ACCEPT_FIRST
08 EVT-108 30.00 ACCEPT_FIRST
09 EVT-103 75.00 DUPLICATE_REDELIVERY
10 EVT-101 100.00 DUPLICATE_REDELIVERY
11 EVT-106 80.00 DUPLICATE_REDELIVERY
12 EVT-104 999.00 CONFLICT_SAME_EVENT_ID

DELIVERIES=12
FIRST=8 DUPLICATES=3 CONFLICTS=1
ACCEPTED_AMOUNT_USD=555.00
NAIVE_AMOUNT_USD=1809.00
PUBLICATION=HOLD_CONFLICT_IDENTITY
~~~

### 9.3. Hạn chế và điều kiện production

- **Map chỉ là mô hình học tập**, restart mất trạng thái; không dùng nó để cam kết exactly-once.
- **Claim logical key phải atomic với business effect**, dùng PK/UNIQUE và transaction.
- Payload.equals dùng các field canonical với BigDecimal đã chuẩn hóa scale=2. Khi thay đổi canonical schema, cần version và migration.
- Source validation thực tế còn cần schema, required fields, event_id namespace, signature/checksum, manifest và currency semantics.
- Không tự ACK conflict nếu không giữ raw/evidence bền vững; tiến offset phải theo quarantine hoặc pause policy.
- Timestamp UTC và received_at được tách khỏi event_at. Timeliness, clock skew và business time zone cần rule riêng.
- Correction hợp lệ cần identity/phiên bản theo hợp đồng; không được thay payload cũ trong ledger chỉ vì một delivery trùng ID.
- Với nhiều consumer instances, cần DB/stream state store có cơ chế tranh chấp an toàn, không dùng một Map chung không khóa.
- External side effects đòi outbox và idempotency tại hệ thống đích.
- Arrival 11 chứng minh TTL 24 giờ không đủ cho replay dài hai ngày nếu không có ledger dài hạn.
- Accepted candidates không đồng nghĩa đã được phép publish khi còn conflict.


## 10. Chỉ số giám sát khử trùng và tính kịp thời

### 10.1. Những phép đo cần công bố riêng

Không nên gộp mọi delivery “không được ACCEPT_FIRST” thành một loại lỗi. **Redelivery chính xác** có thể bình thường khi broker retry, trong khi **conflict cùng ID** là lỗi nguồn nghiêm trọng cần giải quyết.

| Metric | Tử số / mẫu số | Ý nghĩa |
|---|---|---|
| **DELIVERY_ATTEMPTS** | Tổng raw deliveries theo scope | Tải vận chuyển thực nhận |
| **FIRST_ACCEPTED_COUNT** | Số logical keys lần đầu được nhận hợp lệ | Sự kiện logic mới |
| **EXACT_DUPLICATE_DELIVERY_RATE** | Exact duplicates / deliveries | Tần suất giao trùng đúng payload |
| **CONFLICT_DELIVERY_RATE** | Conflicts / deliveries | Tần suất cùng ID nhưng payload khác |
| **NOT_FIRST_DELIVERY_RATE** | (Exact duplicates + conflicts) / deliveries | Không phải sự kiện logic mới; cần chia hai loại |
| **UNIQUE_EVENT_COVERAGE** | Unique accepted IDs / expected source IDs | Có đủ logical events hay không |
| **ACCEPTED_AMOUNT_RECONCILIATION** | Accepted sum − source expected sum | Sai lệch tiền sau dedupe |
| **BUSINESS_EFFECT_DUPLICATE_COUNT** | Số logical keys có hơn một tác động bền vững | Rủi ro tính duy nhất ở đích |
| **CONFLICT_QUARANTINE_BACKLOG** | Conflicts chưa resolved | Nợ điều tra |
| **CONFLICT_AGE_P95** | P95 tuổi conflict chưa resolved | SLA xử lý |
| **REDELIVERY_AGE** | received_at hiện tại − first_seen_at | Khoảng replay/redelivery |
| **REDELIVERY_AFTER_TTL_RATE** | Lượt giao sau TTL / duplicate deliveries | Phơi bày nguy cơ quên key |
| **INBOX_LEDGER_ERROR_RATE** | Lỗi đọc/ghi ledger / lần thử truy cập | Độ tin cậy bộ kiểm soát |
| **SOURCE_FRESHNESS/INGEST_LAG** | received_at − event_at | Tính kịp thời, khác dedupe |
| **CONSUMER_LAG** | Khoảng chênh tiến độ broker/consumer theo cơ chế broker | Backlog xử lý, không phải duplicate count |
| **DLQ_REPLAY_SUCCESS_RATE** | Replay được xác minh / replay đã kết thúc | Chất lượng phục hồi |
| **PUBLICATION_BLOCK_RATE** | Scope/batch bị HOLD/BLOCKED / scope kỳ vọng | Tác động tới consumer |

**Một chỉ số đầu vào thấp không chứng minh sản phẩm đầu ra đúng.** Đường dẫn xử lý có thể mất một event hoàn toàn nên không có duplicate nào để phát hiện. Cần nguồn manifest/ledger độc lập để đánh giá completeness.

### 10.2. Mẫu số của ví dụ phải rõ ràng

~~~text
Scope SCOPE-A:
  Expected logical events (source manifest): 8
  Raw deliveries received:                   12
  First accepted keys:                        8
  Exact redeliveries:                          3
  Payload conflicts:                           1
  Unknown dependency:                          0

  Unique accepted coverage:             8/8 = 100.00%
  Exact duplicate delivery rate:       3/12 = 25.00%
  Conflict delivery rate:              1/12 = 8.33%
  Not-first delivery rate:             4/12 = 33.33%

  Naive delivery sum:                  1809.00 USD
  Accepted candidate sum:               555.00 USD
  Expected source sum:                  555.00 USD
  Publication:                          BLOCKED
~~~

**Coverage 100%** ở đây không có nghĩa tất cả raw deliveries đều hợp lệ hoặc không còn conflict. **Publication BLOCKED** không có nghĩa tám logical events bị mất; chúng vẫn ở accepted candidate staging.

Nếu expected source count bằng **0**, coverage phải trả **N/A/EMPTY_EXPECTED** theo hợp đồng và xác minh rằng kỳ đó thực sự không có nghĩa vụ gửi sự kiện, không tự tính thành 100%.

### 10.3. Phân đoạn để tránh che bất thường

Nên phân tích theo:
- source_system, tenant_id, topic/partition hoặc stream shard;
- producer_version, schema_version, consumer_version và deployment;
- event_type, currency, region, business effective window;
- retry_attempt, replay_run_id, DLQ reason và nguồn phát lại;
- các nhóm có SLA/retention khác nhau.

Một tỷ lệ duplicate tổng 2% có thể che một tenant bị replay **90%** số event, trong khi các tenant còn lại hầu như bình thường. Khi nhóm lỗi tăng sau deploy, cần báo **theo nguồn, phiên bản và thời điểm phát hành**.

### 10.4. Những trường audit để tái hiện run

~~~text
evaluation_run_id / metric_id / metric_version
source_system / tenant_id / event_id
source_snapshot_id / expected_manifest_version
canonical_payload_schema_version / fingerprint_algorithm
event_type / entity_id / source_event_version
event_at / received_at / processed_at / as_of
broker/topic/partition/offset / delivery_attempt
first_seen_at / first_processed_at / last_replayed_at
logical_key_status / delivery_verdict / reason_codes
first_payload_reference / conflicting_payload_reference
inbox_tx_id / idempotency_record_version
business_effect_id / outbox_id / downstream_receipt
retry_count / next_retry_at / DLQ incident_id / owner
watermark / finalization_state / TTL_policy_version
batch_gate / publication_state / published_at
revision / supersedes_evaluation_run_id
~~~

Không cần hiển thị raw PII hoặc thông tin thanh toán trong dashboard. Giữ **pointer bảo mật, quyền truy cập, retention và mã định danh audit** đủ để hậu kiểm, nhưng tuân theo giới hạn thu thập và lưu dữ liệu.

### 10.5. Đừng sửa tỷ lệ bằng cách đổi mẫu số

Một số cách báo cáo sai:

- Chỉ lấy **8 accepted events** làm mẫu số cho duplicate rate, rồi tuyên bố không có duplicate. Đúng hơn phải dùng **12 delivery attempts** cho tỷ lệ giao trùng.
- Đếm conflict vào exact duplicate vì key trùng, khiến nguồn mâu thuẫn “biến mất” trong dashboard.
- Chỉ tính expected source từ các event đã nhận; sự kiện mất hoàn toàn không bao giờ được phát hiện.
- Dùng raw_delivery_count như business order_count khiến doanh thu tăng giả.
- Lọc những messages sau TTL khỏi log, mất dấu nguy cơ replay muộn.
- Coi sự kiện đến muộn là sự kiện mới của ngày nhận, làm sai timeliness và event-time window.
- Xóa bản lỗi sau khi correction mà không ghi revision, làm sai lịch sử điều tra.

Giữ **tử số, mẫu số, scope, time window, version và P/F/UNKNOWN** cùng mỗi metric.

## 11. Runbook khi trùng lặp, replay hoặc conflict tăng

### 11.1. Phân loại nguyên nhân trước khi xử lý

| Tín hiệu | Khả năng | Owner ưu tiên | Hành động đầu |
|---|---|---|---|
| Exact duplicates tăng sau restart | ACK/offset sau commit, checkpoint cũ | Consumer/platform | Kiểm idempotency ledger, ACK sequence |
| Duplicate tăng sau broker failover | Broker redelivery | Messaging platform | Kiểm retry, backlog, partition |
| Cùng ID có payload khác | Producer reuse ID, schema/canonical mismatch | Producer/data owner | HOLD key, so raw source, contract |
| Replay sau nhiều ngày vượt TTL | Dedupe state hết hạn | State/DB owner | Chặn merge, kiểm durable ledger |
| Nhiều events mất sau dedupe | Khóa chọn quá rộng, dùng order_id/amount | DQ/data product | Xác minh legitimate distinct events |
| Source event_id đổi mỗi retry | ID tạo ở consumer/envelope thay vì source | Producer/integration | Sửa identity contract |
| Projection áp update sai thứ tự | State version/gap chưa được kiểm | Business consumer | Kiểm per-entity version và ordering |
| DLQ replay tạo thêm doanh thu | Idempotency ở DB/output thiếu | Platform/finance | Freeze publish, đối soát ledger |
| Inbox DB timeout | Không biết key đã processed chưa | DB/platform | UNKNOWN_DEPENDENCY, retry có giới hạn |
| Accepted count thấp hơn manifest | Missing source, validation reject hoặc dedupe quá mức | Ingestion/data owner | Source coverage và reason breakdown |

### 11.2. Quy trình xử lý một conflict cùng event_id

Ví dụ arrival 12 dùng EVT-104 với 999 USD trong khi ledger đã có 120 USD.

1. **Giữ nguyên raw cả hai deliveries**, event_id, event_at, received_at, transport source và canonical schema version.
2. **Không thay amount accepted 120 bằng 999**, không tự cộng 999 hoặc xóa bằng DISTINCT không lưu chứng cứ.
3. Xác nhận event_id namespace, producer deployment, rule canonicalization và khả năng có lỗi currency/serializer.
4. Đối soát **source outbox/transaction ledger**: nguồn thực tế đã phát sự kiện nào, payload gốc được ký/ghi nhận ra sao?
5. Nếu 999 là bản gửi sai ID, yêu cầu nguồn phát correction theo **protocol hợp lệ** hoặc hủy event sai với audit.
6. Re-evaluate scope và các bảng projection chịu ảnh hưởng theo **snapshot/rule version** mới.
7. Khi conflict được giải quyết, cập nhật **incident verdict, reviewer, resolved_at và reason code**.
8. Chỉ phát hành sau các gates; nếu đã publish sai, tạo **revision và thông báo consumer**, không viết lại lịch sử không dấu vết.

Có thể một conflict chỉ ảnh hưởng một order, nhưng đối với report tài chính đã chốt, policy có thể yêu cầu **giữ cả kỳ**. Không tự suy rằng xử lý riêng key đồng nghĩa release toàn bộ batch.

### 11.3. An toàn khi vận hành DLQ replay

Trước khi replay:
- Xác định **scope, source snapshot, event ID namespace, replay run ID, retention và cutoff**.
- Kiểm rằng **durable idempotency key ledger** vẫn bao phủ lịch sử đó.
- Nếu muốn chạy lại toàn bộ pipeline, cân nhắc xây **projection phiên bản mới cô lập**, so checksum/count/totals rồi **atomic swap** thay vì cộng vào bảng hiện hành.
- Giữ **event_at gốc** và thông tin lần replay, không biến received_at mới thành ngày phát sinh.
- Đặt **rate limit và circuit breaker** cho replay để tránh làm nghẽn consumer live.
- Có **rollback/abort condition** nếu conflict, mismatch hoặc side effect tăng bất ngờ.
- Có **owner, phê duyệt và kế hoạch thông báo consumer** trước khi sửa kỳ đã FINAL.

Sau replay, đối chiếu **expected source IDs, accepted first IDs, exact duplicates, conflicting IDs, totals, event-time revisions và downstream receipts**. Đừng coi replay thành công chỉ vì queue đã về 0.

### 11.4. Xử lý duplicate storm

Giả sử một broker lỗi khiến hàng trăm nghìn lượt giao lại cùng 1.000 logical events:

1. Giảm tải bằng cache/bloom-filter **chỉ để tối ưu**, không thay durable uniqueness check.
2. Nhóm alert theo **incident/source/partition** thay vì tạo ticket cho từng delivery.
3. Đo backlog, retry rate, inbox latency, consumer lag và tỷ lệ conflict.
4. Xác minh business effects tại đích **không tăng theo delivery attempts**.
5. Kiểm tra khả năng ACK sau commit, checkpoint offset, retry chính sách exponential backoff.
6. Nếu DB ledger không đáp ứng được tải, dùng circuit breaker/queue buffering và bảo vệ chính sách không mất.
7. Sau khôi phục, đối soát manifest và output totals; nếu có duplication đã publish, lập revision/correction.

Bloom filter có **false positives**; không được dùng nó làm nguồn duy nhất để loại một logical event tài chính, vì có thể **bỏ nhầm sự kiện chưa từng xử lý**.

### 11.5. Chặn publication khác với dừng mọi xử lý

Một scope có một conflict có thể:
- Tiếp tục ghi raw attempts, validate các event khác và chuẩn bị clean candidates.
- Ngăn **business side effect mâu thuẫn** và báo cáo FINAL liên quan.
- Đưa conflict vào quarantine/DLQ có reason và owner.
- Nếu có nhiều partitions độc lập, chỉ tạm dừng phần thực sự phụ thuộc.
- Nếu consumer chỉ có một đối tượng nghiệp vụ liên quan, có thể cô lập key; song hợp đồng báo cáo tổng cần **batch gate** riêng.

Điều phối như vậy giữ khả năng chẩn đoán mà không âm thầm đưa dữ liệu mâu thuẫn vào consumer.

## 12. Kiểm thử fault injection và hồi quy

### 12.1. Ma trận tình huống tối thiểu

| Trường hợp | Kết quả cần chứng minh |
|---|---|
| Một event mới hợp lệ | Một lần ACCEPT_FIRST, một business effect |
| Giao lại same key/same canonical payload | DUPLICATE_REDELIVERY, không tăng business effect |
| Giao lại same key/different amount | CONFLICT_SAME_EVENT_ID, quarantine và HOLD |
| Hai event_ids khác nhau có cùng amount | **Cả hai được nhận** nếu hợp lệ; không dedupe theo amount |
| Cùng order_id, event_type khác hợp lệ | Không xóa sự kiện mới; state machine quyết định tác động |
| Consumer crash trước DB COMMIT | Retry xử lý bình thường, không mất event |
| Consumer crash sau COMMIT trước ACK | Retry thấy ledger, không nhân effect |
| Hai consumers xử lý cùng key đồng thời | Unique constraint phân xử, chỉ một effect |
| DB ledger unavailable | UNKNOWN_DEPENDENCY, không tự nhận key là mới |
| Replay sau TTL cache | Durable ledger vẫn ngăn áp lại |
| DLQ replay sau khi kỳ đã FINAL | Có revision/manifest reconciliation, không sửa ngầm |
| Update v2 nhận trước v1 | Không coi là duplicate; dùng version/order policy |
| CDC tombstone | Không lọc nhầm event DELETE hợp lệ |
| Producer đổi canonical schema | Có migration/version, không tạo conflict giả |
| Broker republish đổi offset | Logical event ID vẫn ngăn side effect lặp |
| Thiếu một event từ source manifest | FAIL/UNKNOWN_COMPLETENESS, không được coi PASS chỉ vì không duplicate |

Nên kiểm thử các trường hợp trên trong môi trường cách ly với **fixtures xác định**, có expected counts/amount và kiểm cả trạng thái DB **sau retry**. Dùng lịch sử dữ liệu nguồn đã biết tại thời điểm đánh giá nếu muốn backtest operational as-of, tránh dùng correction tương lai.

### 12.2. Kiểm thử SQL và Java theo cùng hợp đồng

Hai phần thực hành của bài dùng chung:
- key gồm **source_system, tenant_id, event_id**;
- canonical fields: **order_id, event_type, order_version, amount, currency, event_at**;
- thứ tự fixture theo **arrival_no**;
- **12 deliveries, 8 logical IDs**;
- **8 ACCEPT_FIRST, 3 DUPLICATE_REDELIVERY, 1 CONFLICT_SAME_EVENT_ID**;
- accepted amount **555 USD**, raw naive sum **1.809 USD**;
- conflict dẫn tới **HOLD_CONFLICT_IDENTITY**, bất kể manifest total khớp;
- arrival 11 **hơn 48 giờ** sau first arrival EVT-106.

Cần kiểm tra thêm: NULL/empty key, số tiền có scale khác nhưng tương đương theo contract, schema evolution, khác timezone nhưng cùng Instant, event_id trùng ở tenant khác, source version cập nhật, dữ liệu chưa FINAL và concurrency thật.

**Không dùng số chữ số thập phân đã làm tròn để quyết định hai amount bằng nhau.** Cần canonical decimal theo domain, scale/rounding policy đã được duyệt.


## 13. Bài tập tình huống

### Bài 1 — Logical event và delivery attempt

Một logical event E100 được broker giao ba lần vì consumer crash hai lần sau khi lưu DB nhưng trước ACK. Có mấy logical events và mấy delivery attempts? Số lần ghi business effect mong muốn là bao nhiêu?

### Bài 2 — Chọn dedupe key

Hệ thống có hai tenants T1, T2. Cả hai phát event_id EVT-500 từ source PAYMENT. Bạn chọn khóa chỉ event_id, (tenant_id,event_id) hay (source_system,tenant_id,event_id)? Giải thích các rủi ro khi bỏ namespace.

### Bài 3 — Trùng order_id có luôn là trùng sự kiện?

Một order O101 có ORDER_CREATED, ORDER_PAID và ORDER_REFUNDED với ba event_id khác nhau. Có được khử trùng theo order_id không? Phải kiểm tra thêm điều gì để projection trạng thái đúng?

### Bài 4 — Phân loại 12 deliveries

Trong fixture, tám arrivals đầu tiên là tám event IDs riêng; arrivals 9, 10, 11 giống hoàn toàn bản trước, arrival 12 dùng EVT-104 nhưng amount đổi 120 → 999. Tính số ACCEPT_FIRST, DUPLICATE_REDELIVERY và CONFLICT_SAME_EVENT_ID.

### Bài 5 — Tính tỷ lệ giao trùng

Với 12 deliveries, 3 exact duplicates và 1 conflict, tính exact duplicate rate, conflict rate và not-first rate. Vì sao không được gọi cả bốn attempts là exact duplicates?

### Bài 6 — Tổng tiền bị nhân

Tổng của tám event đầu tiên là 555 USD. Ba exact duplicates có amount 75, 100 và 80; conflict có amount 999. Tính tổng naive trên 12 rows và inflation. Vì sao không được chọn amount 999 làm bản mới chỉ vì nhận muộn hơn?

### Bài 7 — Source manifest khớp nhưng publication vẫn HOLD

Manifest độc lập kỳ vọng tám logical IDs và tổng 555 USD. Accepted candidates khớp hoàn toàn, nhưng có một conflict cùng event_id. Data product yêu cầu số liệu đã kiểm toán. Batch verdict nên là gì?

### Bài 8 — Cache TTL và long replay

Dedupe cache giữ key 24 giờ, còn một bản replay E106 xuất hiện 48 giờ 54 phút sau lần đầu. Nếu không có idempotency ledger khác, hậu quả có thể là gì? Hãy nêu hai chiến lược khắc phục.

### Bài 9 — Thứ tự ACK và commit

Consumer đã commit vào DB nhưng crash trước ACK. Broker gửi lại. Làm gì để tránh tăng doanh thu lần hai? Nếu ACK trước DB commit rồi crash thì có rủi ro nào?

### Bài 10 — Hai consumers tranh cùng key

Hai consumer instances cùng nhận EVT-101. Cả hai chạy SELECT và thấy chưa có key. Vì sao SELECT rồi INSERT ở hai transactions không bảo đảm idempotency? Cần ranh giới atomic nào?

### Bài 11 — Payload hash và thay đổi schema

Một nguồn thêm field không ảnh hưởng nghiệp vụ vào transport envelope. Nếu consumer hash nguyên envelope, liệu có thể nhận redelivery thành conflict giả không? Những field nào nên nằm trong canonical payload và metadata nào phải loại khỏi phép so?

### Bài 12 — Hai sự kiện có cùng amount

EVT-301 và EVT-302 đều có amount 100 USD nhưng thuộc hai order khác nhau. Nếu dedupe bằng hash của amount, hệ thống có thể làm mất dữ liệu gì? Dùng khóa nào?

### Bài 13 — Correction hợp lệ

Sau EVT-104 v1 amount 120, nguồn phát EVT-109 ORDER_AMOUNT_CORRECTED v2 amount 125 cho cùng order. Đây là duplicate không? Nếu data product cần current order amount, total của order tăng thêm bao nhiêu so với version trước?

### Bài 14 — Out-of-order update

Consumer nhận trạng thái version 3 của order trước version 2. Dedupe key hai event IDs khác nhau nên cả hai có thể ACCEPT_FIRST. Vì sao current state vẫn có thể sai, và cần rule nào ngoài dedupe?

### Bài 15 — Exactly-once với HTTP API ngoài

Inbox + business effect trong PostgreSQL đã dùng transaction, nhưng consumer cũng gọi API thanh toán ngoài transaction. Sau khi API thành công consumer crash, gọi lại trong retry. Có bảo đảm một lần tính tiền không? Đề xuất cách giảm rủi ro.

### Bài 16 — Replay về kỳ event-time cũ

Một event_at thuộc tuần trước được replay hôm nay. Dashboard đang GROUP BY received_at. Dữ liệu sai lệch như thế nào? Khi nào cần tạo revision của kỳ cũ?

### Bài 17 — Mất event nhưng không có duplicates

Một producer gửi thiếu 20 trong 100 logical events kỳ vọng; 80 events còn lại đều duy nhất, không conflict. Nếu chỉ giám sát exact duplicate rate=0, có được nói data quality đạt không? Cần metric/nguồn nào?

### Bài 18 — DLQ replay đã hết retention

Operator muốn replay các events cách đây một năm, nhưng bảng inbox chỉ lưu sáu tháng, còn projection hiện tại đã tính cả năm trước. Có thể đưa các messages replay thẳng vào consumer hiện tại không? Thiết kế cách an toàn hơn.

### Bài 19 — Bloom filter bị false positive

Một engineer muốn dùng Bloom filter làm điều kiện duy nhất để bỏ event vì tiết kiệm truy vấn DB. Tại sao nguy hiểm với các giao dịch tài chính? Bloom filter nên đóng vai trò nào?

### Bài 20 — Runbook incident

Hãy thiết kế một runbook cho trường hợp conflict_same_event_id tăng 100 lần sau deploy. Cần giữ chứng cứ nào, ai là owner, tạm dừng phạm vi nào, khi nào được phát hành lại và cách đối soát impact với consumer?

### Bài 21 — Định nghĩa metric contract

Tạo cấu hình cho **STREAM_LOGICAL_EVENT_DEDUP**: grain, logical key, event time, immutable fields, manifest, outcomes, denominator, retention, P/F/UNKNOWN, SLA, batch gate, owner và replay policy.

### Đáp án và gợi ý

1. **Một logical event, ba deliveries, một business effect** nếu hệ thống idempotent đúng. Broker có thể giao nhiều lần nhưng không được cộng tiền nhiều lần.
2. Chọn **(source_system,tenant_id,event_id)** nếu event_id duy nhất trong namespace đó. Chỉ event_id có thể làm mất sự kiện hợp lệ của tenant/source khác.
3. **Không.** order_id là entity key, ba event IDs phản ánh các chuyển trạng thái hợp lệ. Dùng logical event dedupe riêng và **state machine/version ordering** cho projection.
4. **8 ACCEPT_FIRST, 3 DUPLICATE_REDELIVERY, 1 CONFLICT_SAME_EVENT_ID**. Conflict phải được giữ để điều tra.
5. Exact duplicate rate=**3/12=25,00%**, conflict=**1/12≈8,33%**, not-first=**4/12≈33,33%**. Delivery 12 có payload khác nên không phải exact duplicate.
6. Naive=**555+75+100+80+999=1.809 USD**, inflation=**1.254 USD**. Event ID bất biến; last-write-wins không có căn cứ và có thể sửa sai giao dịch đã chốt.
7. **HOLD_CONFLICT_IDENTITY**, publication BLOCKED. Manifest khớp không chứng minh conflicting delivery vô hại.
8. Cache đã quên key, có thể **áp business effect lần hai**. Giải pháp: durable ledger/unique constraint có retention dài phù hợp; hoặc **rebuild projection cô lập và atomic replace** khi replay lịch sử.
9. Sau COMMIT trước ACK, redelivery phải thấy ledger và **không ghi lại effect**; sau đó ACK. ACK trước commit có thể khiến event **mất vĩnh viễn khi crash**.
10. Hai SELECT cùng thấy “chưa tồn tại”. Cần **PK/UNIQUE, transaction và claim + side effect atomic**, có xử lý payload conflict an toàn khi claim thất bại.
11. Có. Trace/offset/received_at khác giữa deliveries nên hash envelope có thể tạo conflict giả. So immutable business fields và version theo contract; ghi canonical schema version.
12. Dedupe bằng amount có thể **loại một giao dịch hợp lệ**. Dùng stable logical event key có source/tenant scope, không dùng giá trị tiền.
13. **Không.** EVT-109 có logical key mới; current amount của O104 được sửa **120 → 125**, chênh **+5 USD**, không cộng thêm nguyên 125.
14. Dedupe chỉ đảm bảo mỗi event ID xử lý tối đa một lần; state v2 đến sau v3 có thể ghi lùi. Cần **source sequence/entity version**, rules về gap và out-of-order.
15. **Chưa bảo đảm.** Cần transaction outbox hoặc mechanism tương đương và **idempotency key ở API đích**. Nếu API không hỗ trợ, cần đối soát/compensation.
16. GROUP BY received_at làm **doanh thu tuần này tăng giả** và tuần trước thiếu. Dùng event_at gốc, dedupe, rồi revision của kỳ cũ khi policy cho phép correction.
17. **Không.** Duplicate rate=0 không phát hiện 20 events chưa tới. Cần **source manifest/ledger**, expected vs accepted ID coverage, source partitions và freshness.
18. **Không đưa thẳng** vào projection hiện tại khi đã quên key. Cần archive/manifest key lookup hoặc **rebuild riêng theo snapshot/epoch mới**, đối soát rồi atomic swap; nếu chưa đủ chứng cứ, UNKNOWN_REPLAY_HISTORY.
19. Bloom filter có **false positive** nên có thể loại nhầm event chưa xử lý, phá completeness. Chỉ dùng như **bộ tối ưu sàng lọc**, bước quyết định cuối cần durable authoritative ledger.
20. Freeze phát hành bị ảnh hưởng; giữ raw conflicting payload, source outbox/ledger, producer+schema version, canonicalization và audit; gán producer/data owner; rollback deploy nếu cần; replay/đối soát trước FINAL và thông báo consumer.
21. Ghi **metric_id/version, key=(source,tenant,event_id), immutable payload fields, event_at/received_at, expected source IDs, dedupe retention, duplicate/conflict/UNKNOWN rates, manifest and publication gate, owner/SLA, retry/DLQ/replay version, run/snapshot/audit references**.

## 14. Checklist trước khi khử trùng và phát hành stream

- [ ] Đã xác định **logical event grain**, entity key, source namespace và stable event_id.
- [ ] Không dùng order_id, amount, received_at, delivery ID hoặc offset đơn lẻ làm dedupe key khi không đúng contract.
- [ ] Phân biệt **new event, exact redelivery, conflicting same-ID payload và legitimate correction**.
- [ ] Có **canonical immutable business payload**, version và chính sách equality/hashing.
- [ ] Không bỏ raw attempts khỏi audit chỉ để làm đẹp uniqueness metrics.
- [ ] Có **durable inbox/unique constraint** thay vì chỉ dựa vào Map/cache TTL.
- [ ] Có **transaction chứa claim key và business effect**.
- [ ] ACK/commit offset **sau DB commit**, với cách xử lý crash/retry rõ ràng.
- [ ] Side effects ngoài DB có **outbox, downstream idempotency hoặc cơ chế đối soát/compensation**.
- [ ] Không tự chuyển unique-key conflict thành exact duplicate mà không so payload.
- [ ] Đã kiểm **concurrency, retries, service restart và broker failover**.
- [ ] TTL/retention bao phủ replay policy hoặc có cơ chế rebuild cô lập.
- [ ] Đã thử **replay sau 48 giờ, sau TTL và sau khi batch đã FINAL**.
- [ ] Có **event time, received time, processing time, watermark và allowed-lateness policy** riêng.
- [ ] Có **version ordering/state machine** cho updates, correction và CDC/tombstone.
- [ ] Có expected-event **manifest/ledger độc lập**, không tự suy expected count từ accepted data.
- [ ] Công bố **8/3/1** theo từng verdict trong fixture, không gọi tất cả là duplicate.
- [ ] Kiểm tra **accepted amount, naive amount, side effect duplication và source reconciliation**.
- [ ] Có **PASS/FAIL/UNKNOWN**, rõ tử số/mẫu số, source maturity và publication gate.
- [ ] Có quarantine/DLQ cho conflict, owner, SLA, reason code và durable raw pointer.
- [ ] Có **idempotent replay, incident grouping, alerting và run revision**.
- [ ] Có cơ chế **atomic publish/hold scope**, không tự công bố sạch khi còn conflict trọng yếu.
- [ ] Có test giữa **PostgreSQL và Java 17**, cùng key/canonical semantics.
- [ ] Đánh giá độc lập **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**.

**Kết luận:** Khử trùng trong stream không đơn giản là gọi DISTINCT trên những messages đã nhận. **Một logical event có thể được giao nhiều lần**, nhưng chỉ được tác động nghiệp vụ theo chính sách **idempotent**; đồng thời **hai logical events khác nhau không được bị xóa nhầm chỉ vì giống entity ID hoặc amount**. Khi dùng key ổn định theo namespace, phân biệt exact replay với same-ID conflict, ghi inbox và side effect trong transaction, quản lý TTL/watermark/correction, đối soát manifest và đặt batch publication gate, nhóm **DATA_QUALITY** có thể phục hồi sau retry/replay mà vẫn giữ số liệu đáng tin và lịch sử kiểm toán.
