# Phân biệt bản ghi trùng với nhiều sự kiện hợp lệ của cùng thực thể

> **Chương:** Tính duy nhất  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Nhận biết bản ghi **trùng không hợp lệ** và **nhiều sự kiện hợp lệ của cùng thực thể** bằng cách xác định đúng *grain*, khóa nghiệp vụ, danh tính sự kiện, phiên bản và thời điểm. Người học thực hành data profiling, thiết kế rule uniqueness, xử lý retry/CDC, đo chỉ số, phát hiện lỗi và kiểm soát pipeline bằng SQL/Java.

## 1. Tình huống: một đơn hàng xuất hiện ba lần có phải bị trùng?

Hệ thống quản lý đơn gửi luồng sự kiện:

| `event_id` | `order_id` | `event_type` | `event_seq` | `occurred_at` |
| --- | --- | --- | ---: | --- |
| `E101` | `O900` | `CREATED` | 1 | 09:00 |
| `E102` | `O900` | `PAID` | 2 | 09:05 |
| `E103` | `O900` | `SHIPPED` | 3 | 11:00 |

Nếu chạy:

```sql
SELECT order_id, COUNT(*)
FROM order_events
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Kết quả sẽ báo `O900` có **ba dòng**. Nhưng đây **chưa phải lỗi uniqueness**: một đơn có thể trải qua nhiều sự kiện trong vòng đời. Ở **bảng sự kiện**, một dòng là **một sự kiện**; ở **bảng snapshot hiện tại**, một dòng thường là **một đơn**. Hai bảng có grain khác nhau.

Giả sử cùng `E102` được broker phát lại:

| `event_id` | `order_id` | `event_type` | `event_seq` | `occurred_at` |
| --- | --- | --- | ---: | --- |
| `E102` | `O900` | `PAID` | 2 | 09:05 |
| `E102` | `O900` | `PAID` | 2 | 09:05 |

Hai dòng này có thể là **một sự kiện bị giao hai lần** (*retry/replay*). Nhưng nếu hai bản ghi cùng `event_id = E102` mang **số tiền hoặc trạng thái khác nhau**, đó có thể là **xung đột danh tính sự kiện**; không nên tự chọn một dòng rồi xóa phần còn lại.

**Quy tắc then chốt:** Trước khi hỏi “có trùng không?”, phải trả lời **“một dòng biểu diễn điều gì, và cái gì được phép xuất hiện đúng một lần trong phạm vi nào?”**

## 2. Tính duy nhất luôn phụ thuộc grain và phạm vi

*Grain* là ý nghĩa của **một bản ghi** trong một tập dữ liệu. Một bảng càng chi tiết có thể chứa càng nhiều dòng cho cùng thực thể mà vẫn hoàn toàn hợp lệ.

| Tập dữ liệu | Một dòng biểu diễn | Khóa duy nhất khả dĩ | Cùng `order_id` xuất hiện nhiều lần |
| --- | --- | --- | --- |
| `orders_current` | Trạng thái **hiện tại** của một đơn trong một nguồn | `(source_system, order_id)` | **Đáng nghi** nếu có hơn một dòng trong cùng snapshot. |
| `order_events` | Một sự kiện có danh tính riêng | `(source_system, event_id)` | **Bình thường** khi sự kiện khác nhau. |
| `order_status_history` | Một phiên bản/trạng thái tại một mốc | `(source_system, order_id, version)` nếu hợp đồng đảm bảo | **Bình thường** nếu version khác nhau. |
| `order_lines` | Một dòng hàng trong đơn | `(source_system, order_id, line_id)` | **Bình thường** vì một đơn có nhiều dòng hàng. |
| `payments` | Một lần thu/hoàn tiền hoặc một giao dịch | `(source_system, payment_id)` | **Bình thường** nếu đơn được thanh toán nhiều đợt. |
| `raw_ingest` | Một lần **giao nhận payload** | `(ingest_run_id, raw_row_id)` | Có thể có nhiều lần giao cùng một sự kiện do retry. |

Các khóa trong bảng chỉ là **giả định ví dụ**, phải được xác nhận bằng hợp đồng và khảo sát dữ liệu. Có hệ thống `order_id` chỉ duy nhất trong tenant, cửa hàng hoặc năm; khi đó khóa phải bổ sung chiều tương ứng.

### 2.1. Khóa thực thể, khóa sự kiện, khóa phiên bản

- **Khóa thực thể (*entity key*)** định danh đơn hàng, khách hàng hoặc tài khoản: `(source_system, order_id)`.
- **Khóa sự kiện (*event key*)** định danh một hành động đã xảy ra: `(source_system, event_id)`.
- **Khóa phiên bản (*version key*)** định danh một trạng thái/lần thay đổi của thực thể: `(source_system, order_id, version)`.
- **Khóa giao nhận (*delivery/ingest key*)** định danh một lần nhận payload: `(ingest_run_id, raw_row_id)`.
- **Khóa idempotency** có thể do producer cung cấp để nhận biết nhiều request/attempt thực chất thuộc **cùng một thao tác nghiệp vụ**.

Không được thay thế tùy tiện khóa này bằng khóa khác. Một `order_id` xuất hiện trong năm sự kiện không có nghĩa năm đơn hàng; ngược lại, hai payload khác nhau cùng `event_id` không thể tự coi là hai sự kiện hợp lệ.

### 2.2. Phạm vi duy nhất

Một ràng buộc có thể chỉ đúng:

- Trong **một nguồn** hoặc **một tenant**.
- Trong **một snapshot** hoặc trên **toàn bộ lịch sử sự kiện**.
- Trong **một phiên bản** hay trong **khoảng hiệu lực**.
- Với những dòng **đang active**; bản ghi lịch sử đã đóng có thể cùng mã.
- Trên dữ liệu **đã chốt**; dòng CDC đang cập nhật không nhất thiết có cấu trúc như snapshot cuối.

Ví dụ, `payment_id` có thể duy nhất **trong một gateway** chứ không toàn bộ các gateway. `event_seq` có thể tăng từ 1 **theo từng đơn**, không phải toàn hệ thống.

### 2.3. `NULL` và khóa rỗng là vấn đề riêng

`COUNT(DISTINCT order_id)` và `GROUP BY order_id` không tương đương trong cách xử lý `NULL`. Trong PostgreSQL, `COUNT(DISTINCT col)` bỏ qua `NULL`, còn `GROUP BY col` gom các dòng `NULL` vào cùng một nhóm. Vì vậy cần đo riêng:

1. **Khóa thiếu**: `NULL`, rỗng/whitespace, placeholder không được chấp thuận.
2. **Khóa trùng trong phần khóa đã biết**.
3. **Số dòng kỳ vọng từ nguồn**, để phát hiện cả dữ liệu bị mất trước khi kiểm.

Không được tự gán giá trị `UNKNOWN` giống nhau cho mọi khóa thiếu rồi xem đó là một thực thể hợp lệ.

## 3. Các dạng “trùng” cần phân loại khác nhau

| Dạng quan sát | Có phải lỗi uniqueness? | Cách xác minh |
| --- | --- | --- |
| **Nhiều sự kiện hợp lệ của một đơn** | **Không**, nếu mỗi sự kiện có ID riêng và thỏa hợp đồng event. | So `event_id`, loại sự kiện, trình tự, version. |
| **Broker giao lại cùng sự kiện** | **Có thể trùng ở tầng giao nhận**, nhưng là hành vi hợp lệ của cơ chế *at-least-once*. | Cùng event key, payload có ý nghĩa giống nhau, attempt/ingest ID khác. |
| **Một event ID có hai payload khác nhau** | **Xung đột**, chưa được phép gộp. | So các trường nghiệp vụ, version, source, event time, căn cứ producer. |
| **Hai event ID khác nhau nhưng thông điệp giống hệt** | **Chưa đủ bằng chứng** để khẳng định trùng. | Có thể là hai giao dịch thật cùng số tiền; kiểm idempotency key. |
| **Hai dòng một đơn trong bảng current** | **Vi phạm** nếu hợp đồng xác nhận chỉ một dòng/snapshot và khóa đúng phạm vi. | Nhóm theo business key trong snapshot đã chốt. |
| **Hai phiên bản của cùng đơn** | **Hợp lệ** ở bảng history nếu version/time khác nhau. | Kiểm version và khoảng hiệu lực; không áp uniqueness của current lên history. |
| **Một sự kiện có nhiều lần cập nhật CDC** | Có thể hợp lệ trong log CDC. | Phân biệt `op`, commit position, transaction và key phiên bản. |
| **Một dòng bị nhân sau JOIN** | Không nhất thiết nguồn bị trùng; có thể **fanout** do quan hệ 1-n hoặc điều kiện join sai. | Kiểm số dòng ở mỗi đầu vào, grain join và số bản ghi tham chiếu. |

**Trùng kỹ thuật** không luôn là **trùng nghiệp vụ**. Ví dụ Kafka hoặc một hệ thống hàng đợi có thể phát lại thông điệp hợp lệ; consumer phải xử lý idempotent. Nhưng một lần thanh toán bị tạo mới hai lần vì retry thiếu idempotency có thể là **lỗi nghiệp vụ nghiêm trọng**, dù mỗi giao dịch được cấp `payment_id` khác nhau.

## 4. Ví dụ sự kiện trạng thái đơn hàng

Giả sử nguồn `WEB_A` cung cấp event log với schema minh họa:

```text
order_events(
    batch_id text,
    ingest_id text,             -- mỗi lần nhận payload
    source_system text,
    order_id text,              -- danh tính thực thể
    event_id text,              -- danh tính sự kiện do producer cấp
    event_seq bigint,           -- thứ tự theo order_id
    event_type text,
    event_time timestamptz,
    payload_hash text,          -- fingerprint của nội dung nghiệp vụ đã chuẩn hóa
    ingested_at timestamptz
)
```

**Chốt hợp đồng của ví dụ:** `event_id` là duy nhất theo `source_system`; `event_seq` tăng cho **mỗi đơn**; `payload_hash` được tính từ tập trường nghiệp vụ được xác định rõ, loại những metadata chỉ khác nhau do giao nhận, ví dụ `ingested_at` và `ingest_id`.

### 4.1. Tập quan sát

| Ingest | Event | Đơn | Seq | Loại | Hash | Đánh giá sơ bộ |
| --- | --- | --- | ---: | --- | --- | --- |
| I01 | E01 | O100 | 1 | CREATED | H1 | Sự kiện đầu tiên hợp lệ. |
| I02 | E02 | O100 | 2 | PAID | H2 | Sự kiện tiếp theo hợp lệ. |
| I03 | E03 | O100 | 3 | SHIPPED | H3 | Sự kiện tiếp theo hợp lệ. |
| I04 | E02 | O100 | 2 | PAID | H2 | Có thể là **replay cùng event**, cần xác thực. |
| I05 | E02 | O100 | 2 | CANCELLED | H4 | **Xung đột** event ID/payload. |
| I06 | E04 | O100 | 4 | NOTE_ADDED | H5 | Sự kiện mới, cùng đơn: **không trùng**. |
| I07 | E05 | O101 | 1 | CREATED | H6 | Đơn khác. |

Nếu đếm `COUNT(*)` theo `order_id`, O100 có nhiều dòng nhưng **có nhiều sự kiện hợp lệ**. Nếu đếm theo `event_id`, E02 xuất hiện ba lần: hai bản ghi hash H2 và một bản H4. Không được xóa toàn bộ nhóm E02 rồi chỉ giữ một bản bất kỳ vì nhóm có **xung đột**.

### 4.2. `payload_hash` không phải bằng chứng tuyệt đối

Hash hữu ích để nhận biết bản sao byte/giá trị đã chuẩn hóa, nhưng:

- Hai sự kiện **khác ID** có payload giống nhau vẫn có thể là hai sự kiện thật.
- Hai payload có khác metadata vận chuyển vẫn có thể cùng một sự kiện.
- Hai payload khác nhau có thể là cập nhật hợp lệ **nếu hợp đồng producer cho phép sửa cùng ID**; phải có version/change ID.
- Hash có xác suất va chạm; không được dùng hash đơn độc làm danh tính nghiệp vụ có tính pháp lý hoặc tài chính cao.
- Phải ghi **version của thuật toán chuẩn hóa và danh sách trường băm**, nếu không kết quả không tái lập.

**Ưu tiên khóa ổn định được producer xác nhận** hơn là suy danh tính từ “gần giống”. Nếu producer không cung cấp event ID hoặc idempotency key, cần thỏa thuận lại giao thức thay vì âm thầm đoán rằng mọi sự kiện cùng thời gian/số tiền đều trùng.

## 5. Event log, snapshot, lịch sử trạng thái và CDC

### 5.1. Event log: nhiều dòng cho một thực thể là mục đích thiết kế

Một đơn có thể phát ra `CREATED`, `CONFIRMED`, `PAID`, `SHIPPED`, `DELIVERED`; kể cả hai `PAYMENT_ATTEMPTED` khác nhau cũng có thể hợp lệ. Quy tắc duy nhất thường nằm ở **event ID**, còn quy tắc thứ tự chuyển trạng thái là **consistency/validity** độc lập.

Không dùng `SELECT DISTINCT order_id` trên event log để “sửa trùng”: cách đó xóa gần như toàn bộ lịch sử sự kiện.

### 5.2. Snapshot current: một dòng cho một thực thể theo phạm vi

Ở `orders_current`, hợp đồng có thể yêu cầu một dòng cho `(source_system, order_id)`. Khi ingest nhiều event, consumer cập nhật trạng thái cuối **đã xác minh** của mỗi đơn. Vì thế, hai dòng current của cùng khóa trong cùng phiên bản snapshot là lỗi uniqueness cần điều tra.

Tuy vậy, bảng current không thể chỉ lấy “dòng có `ingested_at` mới nhất”: một sự kiện **đến muộn** có thể có `ingested_at` mới hơn nhưng `event_seq` cũ hơn. Cần chốt thứ tự dựa trên **event version/sequence đã tin cậy** và chính sách xử lý replay/backfill.

### 5.3. Lịch sử trạng thái / SCD Type 2

Một khách hàng có thể có nhiều phiên bản địa chỉ. Bảng lịch sử:

| `customer_id` | `valid_from` | `valid_to` | `address` |
| --- | --- | --- | --- |
| C10 | 2026-01-01 | 2026-06-01 | A |
| C10 | 2026-06-01 | `NULL` | B |

Hai dòng C10 là **hợp lệ** nếu biểu diễn hai khoảng thời gian **không chồng lấn**. Rule hợp lý không phải “`customer_id` chỉ xuất hiện một lần toàn bảng” mà là: mỗi version có khóa riêng, và tại một thời điểm có **tối đa một bản ghi active** theo hợp đồng.

### 5.4. CDC: phân biệt thay đổi với phát lại

Trong Change Data Capture, bản ghi có thể mang `op = INSERT/UPDATE/DELETE`, transaction ID, log sequence number (LSN) hoặc commit position. Một thực thể được cập nhật nhiều lần tạo nhiều bản ghi CDC hợp lệ. Nếu cùng **change event ID hoặc commit position có ý nghĩa danh tính**, cùng nội dung xuất hiện nhiều lần, đó có thể là replay. Nếu cùng position nhưng nội dung xung đột, phải tra nguồn CDC, không loại tùy tiện.

Một bản `DELETE` và một bản `INSERT` của cùng khóa có thể là hai sự kiện hợp lệ; phải hiểu hợp đồng vòng đời, giao dịch và thứ tự.

## 6. Quy trình ra quyết định: phân loại thay vì xóa ngay

```mermaid
flowchart TD
    A["Nhiều dòng cùng một khóa được quan sát"] --> B{"Khóa đó định danh thực thể, event, version hay ingest?"}
    B -->|Chưa rõ| C["INSUFFICIENT_DATA: xác nhận grain và hợp đồng"]
    B -->|Entity key trên event/history| D["Kiểm từng event/version riêng"]
    D --> E{"Event/version có danh tính riêng hợp lệ?"}
    E -->|Có| F["MULTIPLE_VALID_EVENTS: không dedup theo entity"]
    E -->|Không rõ| C
    B -->|Event key hoặc snapshot business key| G{"Cùng phạm vi và cùng khóa thật?"}
    G -->|Không| H["Không phải duplicate theo rule này"]
    G -->|Có| I{"Payload/phiên bản có xung đột?"}
    I -->|Có| J["CONFLICT: cách ly và đối soát producer"]
    I -->|Không| K{"Có bằng chứng replay/idempotency?"}
    K -->|Có| L["DUPLICATE_DELIVERY: xử lý idempotent"]
    K -->|Chưa đủ| C
```

Để diễn đạt rõ hơn trong kết quả đánh giá có thể dùng các nhãn:

| Nhãn phân tích | Ý nghĩa |
| --- | --- |
| `UNIQUE` | Có một sự kiện/snapshot row theo khóa và phạm vi của rule. |
| `MULTIPLE_VALID_EVENTS` | Nhiều sự kiện khác danh tính của cùng thực thể; không vi phạm entity-event cardinality. |
| `DUPLICATE_DELIVERY` | Cùng sự kiện/ý định nghiệp vụ được giao lại, bằng chứng trùng ổn định. |
| `CONFLICTING_IDENTITY` | Cùng danh tính sự kiện nhưng dữ liệu nghiệp vụ không thống nhất. |
| `DUPLICATE_SNAPSHOT_ROW` | Nhiều dòng cùng entity key trong snapshot yêu cầu một dòng. |
| `INSUFFICIENT_DATA` | Thiếu định nghĩa khóa, phiên bản, evidence hoặc chưa biết phạm vi. |

Đây là **taxonomy minh họa để điều tra**; khi lưu kết quả rule chất lượng, vẫn có thể ánh xạ các nhóm thành `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` theo chính sách đã duyệt. Ví dụ `MULTIPLE_VALID_EVENTS` là **`PASS` của rule event cardinality**, không đồng nghĩa các sự kiện đó đều đúng về trạng thái, tiền hoặc timestamp.

### 6.1. Bằng chứng tối thiểu trước khi dedup

1. **Định nghĩa grain** của bảng đích và bảng nguồn.
2. **Khóa được producer bảo đảm**; nếu key thiếu, biết rõ chính sách `NULL`.
3. **Phạm vi** của uniqueness (tenant, nguồn, ngày, snapshot, version).
4. **Phân biệt delivery với event** và biết cơ chế retry/backfill.
5. **Quy tắc xử lý xung đột** khi cùng key nhưng payload khác.
6. **Thứ tự/version** để xác định trạng thái hiện tại, không dùng thời điểm ingest một cách tùy tiện.
7. **Hành động idempotent**: phát lại cùng dữ liệu không tạo thêm đơn/thanh toán.

Nếu thiếu nhiều thông tin này, việc “loại trùng bằng `ROW_NUMBER()` và giữ dòng đầu” có thể làm mất dữ liệu đúng.

## 7. Data profiling: đo trùng theo đúng đơn vị

Profiling giúp phát hiện nhóm khóa nhiều dòng, nhưng kết luận uniqueness phải theo hợp đồng.

| Phép đo | Ý nghĩa | Cảnh báo diễn giải |
| --- | --- | --- |
| `received_rows` | Số lần nhận payload trong batch. | Gồm cả replay; không phải số sự kiện duy nhất. |
| `distinct_entity_keys` | Số thực thể khác nhau đã biết. | Một thực thể nhiều event là hợp lệ. |
| `distinct_event_keys` | Số event ID khác nhau đã biết. | Không tính `NULL`; phải tính riêng event ID thiếu. |
| `replayed_event_rows` | Số dòng nhận vượt một bản trên mỗi event key, theo bằng chứng. | Không tự phân loại replay nếu cùng ID có nội dung xung đột. |
| `conflicting_event_keys` | Số nhóm event key có nội dung khác nhau không được giải thích. | Không tự chọn một payload để xóa phần còn lại. |
| `duplicate_snapshot_keys` | Số entity key có hơn một dòng current. | Phải chốt snapshot/grain và loại bản ghi lịch sử khỏi current. |
| `missing_key_rows` | Số dòng thiếu khóa áp dụng. | Không thể chứng minh uniqueness của khóa thiếu. |
| `expected_events` | Tổng số sự kiện/khoảng ID kỳ vọng từ nguồn độc lập. | Số event đã quan sát ít hơn manifest là vấn đề completeness. |

### 7.1. Mẫu số cho uniqueness

Giả sử `orders_current` có 1.000 dòng và đã xác nhận tất cả khóa `(source_system, order_id)` đều không thiếu. Có 10 nhóm khóa xuất hiện hai lần, 980 nhóm xuất hiện một lần. Khi đó:

```text
observed_rows = 1,000
distinct_known_keys = 990
extra_rows_beyond_one_per_key = 1,000 - 990 = 10
duplicate_key_groups = 10
rows_in_duplicate_groups = 20

extra_row_rate = 10 / 1,000 = 1%
affected_row_rate = 20 / 1,000 = 2%
affected_key_rate = 10 / 990 ≈ 1.01%
```

Ba tỷ lệ đo **ba góc nhìn khác nhau**, không được gọi chung chung “tỷ lệ trùng = 1%” mà không mô tả mẫu số. Nếu có khóa thiếu, cần báo riêng; phép trừ `COUNT(*) - COUNT(DISTINCT key)` không được dùng mà bỏ qua `NULL`.

Đối với event stream, phải tính theo **event key** nếu đang đo duplicate delivery. Không chia `COUNT(*)` theo `order_id` rồi coi các event hợp lệ là lỗi.

### 7.2. Độ bao phủ dữ liệu nguồn

Khi producer báo 1.200 event được tạo nhưng consumer mới thấy 1.100 event ID, 100 event có thể đang đến muộn hoặc bị mất. Một consumer nhận 1.300 **delivery** do retry vẫn có thể thiếu event thật; `received_rows > expected_events` không chứng minh completeness. Cần manifest/event sequence/watermark, cùng phạm vi và khóa nguồn.

## 8. SQL PostgreSQL: kiểm duplicate theo đúng grain

Các ví dụ sau dùng hai bảng minh họa:

- `orders_current(batch_id, source_system, order_id, order_status, updated_at)`: dữ liệu current đã chốt, grain một dòng theo `(batch_id, source_system, order_id)`.
- `order_events(batch_id, ingest_id, source_system, order_id, event_id, event_seq, event_type, event_time, payload_hash, ingested_at)`: mỗi dòng là một **lần giao nhận** event, không chắc là event riêng biệt.

Các placeholder `:batch_id`, `:source_system` là **tham số do ứng dụng/driver truyền vào**, không phải biến tự sinh của PostgreSQL.

### 8.1. Khóa thực thể trong snapshot current

```sql
-- Bước 1: đo khóa thiếu (completeness của khóa).
SELECT
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (
        WHERE source_system IS NULL OR BTRIM(source_system) = ''
           OR order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_business_key_rows
FROM orders_current
WHERE batch_id = :batch_id;
```

```sql
-- Bước 2: tìm các nhóm business key bị trùng trong cùng snapshot.
SELECT
    source_system,
    order_id,
    COUNT(*) AS rows_per_key,
    MIN(updated_at) AS first_update,
    MAX(updated_at) AS last_update
FROM orders_current
WHERE batch_id = :batch_id
  AND source_system IS NOT NULL
  AND BTRIM(source_system) <> ''
  AND order_id IS NOT NULL
  AND BTRIM(order_id) <> ''
GROUP BY source_system, order_id
HAVING COUNT(*) > 1
ORDER BY rows_per_key DESC, source_system, order_id;
```

Kết quả là **những khóa bị trùng theo hợp đồng current**, không trực tiếp cho biết bản ghi nào đúng. Nếu hai dòng cùng key nhưng `order_status` khác nhau, cần xác minh trạng thái hiện tại từ nguồn/version thay vì chọn dòng mới hơn theo `updated_at` chưa rõ ngữ nghĩa.

### 8.2. Đếm ba loại chỉ số trùng trong snapshot

```sql
WITH key_counts AS (
    SELECT source_system, order_id, COUNT(*) AS n
    FROM orders_current
    WHERE batch_id = :batch_id
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND order_id IS NOT NULL
      AND BTRIM(order_id) <> ''
    GROUP BY source_system, order_id
)
SELECT
    COALESCE(SUM(n), 0) AS rows_with_known_keys,
    COUNT(*) AS distinct_known_business_keys,
    COUNT(*) FILTER (WHERE n > 1) AS duplicate_key_groups,
    COALESCE(SUM(n) FILTER (WHERE n > 1), 0)
        AS rows_in_duplicate_groups,
    COALESCE(SUM(n - 1) FILTER (WHERE n > 1), 0)
        AS extra_rows_beyond_one_per_key
FROM key_counts;
```

Nếu không có dòng nào, kết quả trả các tổng bằng 0; **tỷ lệ không thể mặc định 100% đạt** khi kỳ vọng dữ liệu chưa rõ. Để tính phần trăm, chia các số đếm tương ứng cho mẫu số bằng `NULLIF(...,0)`, đồng thời kiểm manifest và số khóa thiếu.

### 8.3. Phân nhóm replay và xung đột event ID

```sql
WITH event_groups AS (
    SELECT
        source_system,
        event_id,
        COUNT(*) AS delivery_rows,
        COUNT(DISTINCT payload_hash) AS known_hash_variants,
        COUNT(*) FILTER (
            WHERE payload_hash IS NULL
        ) AS missing_hash_rows,
        MIN(ingested_at) AS first_delivery,
        MAX(ingested_at) AS last_delivery
    FROM order_events
    WHERE batch_id = :batch_id
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
    GROUP BY source_system, event_id
)
SELECT
    source_system,
    event_id,
    delivery_rows,
    known_hash_variants,
    missing_hash_rows,
    CASE
        WHEN delivery_rows = 1 THEN 'ONE_DELIVERY'
        WHEN missing_hash_rows > 0 THEN 'INSUFFICIENT_DATA'
        WHEN known_hash_variants > 1 THEN 'CONFLICTING_IDENTITY'
        ELSE 'DUPLICATE_DELIVERY_CANDIDATE'
    END AS classification
FROM event_groups
WHERE delivery_rows > 1
ORDER BY delivery_rows DESC, source_system, event_id;
```

Đây là **bước sàng lọc**, không phải bằng chứng cuối cùng:

- `COUNT(DISTINCT payload_hash)` bỏ qua `NULL`, nên phải đếm `missing_hash_rows` riêng.
- `DUPLICATE_DELIVERY_CANDIDATE` chỉ thành replay chắc chắn nếu `event_id` là danh tính ổn định do producer cam kết và hash cùng ngữ nghĩa. Hash không chứng minh tuyệt đối nội dung giống nhau.
- `CONFLICTING_IDENTITY` phải điều tra: có thể producer tái dùng ID sai, hợp đồng cho phép sửa payload cùng ID nhưng thiếu version, hoặc phép băm thiếu chuẩn hóa.
- Truy vấn chỉ kiểm các event ID trùng **trong batch đang lọc**. Nếu replay xuất hiện **ở batch khác**, cần kiểm trên toàn cửa sổ lưu trữ theo phạm vi danh tính, không chỉ group từng batch.

### 8.4. Phân tích khóa sự kiện trùng xuyên batch

Nếu `event_id` duy nhất toàn đời trong mỗi `source_system`, kiểm trên tập các batch thuộc **cửa sổ đã được thống nhất**, không tự giới hạn một batch:

```sql
SELECT
    source_system, event_id,
    COUNT(*) AS total_deliveries,
    COUNT(DISTINCT batch_id) AS batches_seen,
    MIN(ingested_at) AS first_seen,
    MAX(ingested_at) AS last_seen
FROM order_events
WHERE ingested_at >= :window_start
  AND ingested_at < :window_end
  AND event_id IS NOT NULL
  AND source_system IS NOT NULL
GROUP BY source_system, event_id
HAVING COUNT(*) > 1
ORDER BY total_deliveries DESC;
```

Cửa sổ này vẫn **không chứng minh không có trùng ngoài cửa sổ**; retention và backfill có thể vượt khoảng lưu. Đối với dedup mạnh, cần một kho **idempotency state** hoặc unique constraint trong phạm vi đủ dài theo hợp đồng.

### 8.5. Không dùng `SELECT DISTINCT` để che lỗi JOIN

Giả sử `orders_current` có một dòng mỗi đơn, còn `order_lines` có nhiều dòng hàng:

```sql
-- Một đơn có 3 dòng hàng -> JOIN trả 3 dòng; đó là quan hệ 1-n.
SELECT o.order_id, o.order_status, l.line_id
FROM orders_current AS o
JOIN order_lines AS l
  ON l.source_system = o.source_system
 AND l.order_id = o.order_id
WHERE o.batch_id = :batch_id;
```

Thấy `order_id` lặp trong kết quả JOIN **không có nghĩa current bị duplicate**. Nếu mục tiêu là một dòng/đơn, hãy **tổng hợp ở grain đơn trước khi join**:

```sql
WITH line_agg AS (
    SELECT
        source_system, order_id,
        COUNT(*) AS line_count,
        SUM(line_amount_minor::numeric) AS total_line_amount_minor
    FROM order_lines
    GROUP BY source_system, order_id
)
SELECT
    o.source_system, o.order_id, o.order_status,
    a.line_count, a.total_line_amount_minor
FROM orders_current AS o
LEFT JOIN line_agg AS a
  ON a.source_system = o.source_system
 AND a.order_id = o.order_id
WHERE o.batch_id = :batch_id;
```

Nếu bảng tham chiếu `line_agg` lẽ ra một dòng/key nhưng vẫn tạo fanout, kiểm dữ liệu và khóa JOIN. **`SELECT DISTINCT` không sửa được logic sai**: nó có thể chỉ loại bớt những dòng giống hệt, che số lượng nhân bản và làm tổng tiền/số sự kiện sai.

## 9. Quy tắc uniqueness trong database và tầng ingest

### 9.1. Khóa duy nhất ở bảng current

Trong bảng **current** chỉ giữ một trạng thái của đơn trong mỗi nguồn:

```sql
-- Tùy mô hình thực tế có thể cần tenant_id hoặc thêm business scope.
CREATE UNIQUE INDEX uq_orders_current_source_order
ON orders_current (source_system, order_id);
```

**Giả định của ví dụ:** bảng `orders_current` không chứa nhiều snapshot theo `batch_id` mà chỉ lưu trạng thái hiện tại toàn hệ thống. Nếu bảng **lưu nhiều snapshot**, index trên chỉ `(source_system, order_id)` sẽ sai: phải thêm `snapshot_id` hoặc `batch_id` đúng hợp đồng.

Một unique index đơn giản của PostgreSQL cho phép nhiều dòng có `NULL` ở một cột khóa theo ngữ nghĩa mặc định. Để thực thi “khóa luôn có”, cần `NOT NULL` hoặc kiểm completeness; không coi unique index tự giải quyết khóa thiếu. Với bảng đã có duplicate, tạo index có thể thất bại và phải điều tra trước.

### 9.2. Dedup event bằng khóa sự kiện

Đối với một bảng đích đã quyết định **chỉ lưu một bản chuẩn cho mỗi event**:

```sql
-- Một dòng chuẩn cho mỗi sự kiện đã xác minh.
CREATE TABLE canonical_order_events (
    source_system text NOT NULL,
    event_id text NOT NULL,
    order_id text NOT NULL,
    event_seq bigint NOT NULL,
    event_type text NOT NULL,
    payload_hash text NOT NULL,
    PRIMARY KEY (source_system, event_id)
);
```

Có thể ghi idempotent:

```sql
INSERT INTO canonical_order_events (
    source_system, event_id, order_id, event_seq, event_type, payload_hash
)
VALUES (
    :source_system, :event_id, :order_id, :event_seq, :event_type, :payload_hash
)
ON CONFLICT (source_system, event_id) DO NOTHING;
```

**Cảnh báo:** `ON CONFLICT DO NOTHING` giúp chống tạo **dòng mới** cho cùng event key, nhưng **không phát hiện sự kiện ID trùng với payload mâu thuẫn**. Khi cần đảm bảo an toàn, sau conflict phải đọc lại bản chuẩn và so `payload_hash` **cùng các trường nghiệp vụ quan trọng**, ghi `CONFLICTING_IDENTITY` nếu khác; hoặc dùng một quy trình atomic/transaction được thiết kế để không mất cảnh báo xung đột.

Ở hệ thống yêu cầu độ tin cậy cao, dùng bảng inbox với khóa event và trạng thái xử lý trong **cùng giao dịch** với cập nhật nghiệp vụ; khi có retry, thao tác phải idempotent. Điều này khác với việc mặc định rằng broker “exactly once” đảm bảo mọi hiệu ứng trên database/API ngoài đều xảy ra một lần.

### 9.3. `ROW_NUMBER()` có ích nhưng cần chính sách chọn dòng

```sql
WITH ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, event_id
            ORDER BY ingested_at, ingest_id
        ) AS delivery_rank
    FROM order_events AS e
    WHERE batch_id = :batch_id
)
SELECT *
FROM ranked
WHERE delivery_rank = 1;
```

Đây chỉ là **chọn một lần giao nhận đại diện**, không tự chứng minh dữ liệu còn lại an toàn để xóa. Trước khi áp dụng, cần:

- Bảo đảm `ingest_id` có thứ tự ổn định và dùng được làm tie-breaker.
- Chứng minh các dòng cùng event key **không xung đột**; nếu có, đưa vào hàng đợi xử lý.
- Không dùng cách này để lấy trạng thái mới nhất của **thực thể**: phải phân vùng theo entity key và dùng `event_seq`/version đã xác minh, không phải thứ tự nhận.
- Kiểm xuyên batch, CDC và backfill; một lần chạy theo batch có thể không thấy các bản sao ở batch khác.

## 10. Java 17: phân biệt replay với sự kiện mới

Đoạn mã sau mô hình hóa một bộ phân loại đơn giản dựa trên danh tính event được producer đảm bảo. Dữ liệu `Event` chứa các trường nghiệp vụ đã chuẩn hóa; `canonicalPayload` trong ví dụ là chuỗi đại diện nhất quán do caller xây từ **danh sách trường nghiệp vụ cố định**, không chứa `ingestId` hoặc thời điểm nhận.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class EventUniquenessClassifier {
    enum Outcome {
        FIRST_EVENT,
        DUPLICATE_DELIVERY,
        CONFLICTING_IDENTITY,
        INSUFFICIENT_DATA
    }

    record Event(
        String sourceSystem,
        String eventId,
        String orderId,
        long eventSeq,
        String eventType,
        String canonicalPayload
    ) {}

    record Key(String sourceSystem, String eventId) {}

    record Assessment(Outcome outcome, String reasonCode) {}

    private final Map<Key, Event> seen = new HashMap<>();

    public Assessment assess(Event incoming) {
        Objects.requireNonNull(incoming, "incoming");
        if (blank(incoming.sourceSystem())
                || blank(incoming.eventId())
                || blank(incoming.orderId())
                || blank(incoming.eventType())
                || incoming.eventSeq() <= 0
                || incoming.canonicalPayload() == null) {
            return new Assessment(
                Outcome.INSUFFICIENT_DATA, "MISSING_EVENT_IDENTITY_OR_CONTEXT"
            );
        }

        Key key = new Key(incoming.sourceSystem(), incoming.eventId());
        Event previous = seen.get(key);
        if (previous == null) {
            seen.put(key, incoming);
            return new Assessment(Outcome.FIRST_EVENT, "NEW_EVENT_KEY");
        }

        boolean sameMeaning =
            Objects.equals(previous.orderId(), incoming.orderId())
            && previous.eventSeq() == incoming.eventSeq()
            && Objects.equals(previous.eventType(), incoming.eventType())
            && Objects.equals(previous.canonicalPayload(),
                              incoming.canonicalPayload());

        if (sameMeaning) {
            return new Assessment(
                Outcome.DUPLICATE_DELIVERY, "SAME_EVENT_ID_AND_CONTENT"
            );
        }
        return new Assessment(
            Outcome.CONFLICTING_IDENTITY, "EVENT_ID_REUSED_WITH_DIFFERENT_DATA"
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

**Diễn giải:** E01, E02, E03 có cùng `orderId` nhưng `eventId` khác nhau, vì vậy cả ba lần đầu là `FIRST_EVENT`. Gửi lại E02 với cùng payload tạo `DUPLICATE_DELIVERY`. Gửi E02 với nội dung khác tạo `CONFLICTING_IDENTITY`.

### 10.1. Những giới hạn của ví dụ

- `HashMap` chỉ lưu trong **một tiến trình**: restart, mở nhiều consumer hoặc phân vùng luồng có thể làm mất state. Trong production cần **persistent state** hoặc unique constraint với cơ chế xử lý giao dịch, có chính sách retention theo hợp đồng.
- Code **không thread-safe**. Nếu nhiều thread xử lý, cần khóa hoặc thao tác atomic, tránh hai thread cùng thấy “chưa có event” rồi xử lý tác động nghiệp vụ hai lần.
- `canonicalPayload` không tự là nguồn sự thật; caller phải chuẩn hóa deterministic và có `schema_version`/quy tắc tính. Với nghiệp vụ tiền, nên đối chiếu các trường chính thay vì chỉ hash.
- Nếu producer có thể **sửa cùng event ID qua version**, khóa cần bao gồm hoặc xác minh version theo hợp đồng; code hiện tại sẽ coi bản sửa là conflict.
- `FIRST_EVENT` **không** có nghĩa event hợp lệ về nội dung hoặc trình tự; vẫn phải kiểm kiểu, allowed code, `eventSeq`, trạng thái và accuracy riêng.
- `DUPLICATE_DELIVERY` có thể là hành vi giao nhận dự kiến; liệu hệ thống phải báo `FAIL`, cảnh báo hay chỉ bỏ qua việc xử lý lại phụ thuộc hợp đồng và tầng đo.

### 10.2. Đảm bảo hiệu ứng nghiệp vụ không bị thực hiện hai lần

Giả sử consumer nhận sự kiện `PAYMENT_CAPTURED`. Nếu retry khiến cùng event được xử lý hai lần, **không** nên gọi API tạo hóa đơn hai lần hoặc cộng doanh thu hai lần.

Mô hình *transactional inbox* thường:

1. Bắt đầu một transaction tại database đích.
2. Chèn `(source_system,event_id)` vào bảng inbox có unique constraint.
3. Nếu event đã được xử lý, xác nhận payload/phiên bản; không áp lại tác động.
4. Nếu event mới hợp lệ, cập nhật bảng nghiệp vụ và đánh dấu đã xử lý **trong cùng transaction**, rồi commit.
5. Với tác động **ngoài database** (HTTP API, email...), cần thiết kế idempotency key hoặc **outbox/retry** tương ứng; transaction database không tự bao trùm API bên ngoài.

Không được suy rằng chỉ cần `SELECT` kiểm event chưa có rồi `INSERT` riêng lẻ là an toàn: nhiều consumer có thể tranh chấp (*race condition*). Cần khóa/constraint và xử lý xung đột atomic.

## 11. Nhiều sự kiện hợp lệ vẫn có thể vi phạm quy tắc khác

Một event log có `event_id` duy nhất nhưng vẫn có những lỗi khác:

| Dữ liệu quan sát | Uniqueness của event ID | Quy tắc khác cần kiểm |
| --- | --- | --- |
| `CREATED`, `PAID`, `SHIPPED` với ID riêng | **Đạt** | Tính hợp lệ của trình tự và thời điểm. |
| Hai sự kiện `PAYMENT_CAPTURED` ID khác nhau cho cùng đơn | **Có thể đạt** | Có phải thanh toán hai lần, chia đợt hợp lệ hay lỗi business idempotency? |
| Event `PAID` có `amount = -100` | Event ID duy nhất | Validity của số tiền, chính xác theo chứng từ. |
| Sự kiện `SHIPPED` đến trước `PAID` theo ingest time | Event ID duy nhất | Consistency của event sequence và độ trễ ingest; không kết luận theo ingest time. |
| Không có event `CREATED` vì mất batch | Các event đã nhận có ID duy nhất | Completeness và timeliness cấp nguồn. |
| Hai event ID khác nhau nhưng cùng payload `NOTE_ADDED` | Event ID duy nhất | Có thể là hai lần ghi chú hợp lệ; cần business identity nếu chống thao tác lặp. |

**Tính duy nhất** trả lời “một danh tính theo grain và phạm vi có xuất hiện quá số lần cho phép không?”. Nó **không** trực tiếp trả lời “mỗi đơn có phải chỉ thu một lần không?”: thanh toán có thể chia nhiều đợt, có capture/refund và có payment attempt. Rule nghiệp vụ phải định nghĩa khoản thu nào được phép lặp và cách cộng tiền.

### 11.1. Sự kiện trùng thời gian không đủ chứng minh replay

Hai sự kiện có cùng `order_id`, `event_type`, `event_time` đến mili giây vẫn có thể khác nhau nếu đồng hồ nguồn chỉ có độ phân giải thấp, batch hóa timestamp hoặc người dùng thực sự thao tác hai lần. Tương tự, việc cùng `amount` hoặc cùng `payload_hash` không chứng minh có một sự kiện duy nhất.

Phải ưu tiên ID đã có ý nghĩa nghiệp vụ, transaction position, idempotency key và chứng cứ từ producer. Khi thiếu bằng chứng, đánh dấu `INSUFFICIENT_DATA` để điều tra, không xóa.

### 11.2. Khoảng hiệu lực ở lịch sử thực thể

Với SCD Type 2, hai bản ghi cùng entity có thể hợp lệ nếu hai khoảng `[valid_from, valid_to)` **không chồng lấn** và có đúng số bản ghi active theo hợp đồng. Có thể kiểm số current đang mở:

```sql
SELECT
    source_system,
    customer_id,
    COUNT(*) AS open_versions
FROM customer_address_history
WHERE valid_to IS NULL
GROUP BY source_system, customer_id
HAVING COUNT(*) > 1;
```

Truy vấn chỉ phát hiện **nhiều bản ghi đang mở**; chưa kiểm các khoảng lịch sử **đã đóng nhưng chồng lấn**. Để kiểm tất cả khoảng, cần rule overlap theo cùng key và cùng quy ước cận đóng/mở, đồng thời kiểm `valid_from`/ `valid_to` không thiếu và thứ tự thời gian hợp lệ.

## 12. Phát hiện báo sai, bỏ sót và đo chất lượng rule

### 12.1. Báo sai (*false positive*) thường gặp

Rule `GROUP BY order_id HAVING COUNT(*) > 1` trên event log sẽ báo hầu hết đơn có nhiều trạng thái là “trùng”. Đây là **báo sai do grain không đúng**.

Một rule dedup chỉ dựa trên payload cũng có thể xóa hai sự kiện hợp lệ giống nhau. Ví dụ hai lần trả lời một câu hỏi trong khảo sát cùng lựa chọn `YES`, nhưng có hai attempt ID được hợp đồng cho phép.

### 12.2. Bỏ sót (*false negative*) thường gặp

- Chỉ kiểm `(batch_id,event_id)`, nên replay **xuyên batch** không bị phát hiện dù event ID phải duy nhất trên toàn lịch sử.
- Chỉ kiểm trùng `order_id` trong `orders_current` mà không bao gồm `source_system` đúng phạm vi, dẫn đến báo sai; hoặc thiếu `tenant_id` trong khóa khiến nhiều tenant bị gộp.
- Lấy một `DISTINCT` sau `JOIN` sai rồi mất dấu những dòng bị nhân.
- Bỏ qua `NULL` trong `COUNT(DISTINCT)` và không có rule completeness cho khóa.
- Producer retry thao tác **thanh toán** tạo **event ID mới** mỗi lần; kiểm trùng event ID không phát hiện trùng nghiệp vụ, cần idempotency key giao dịch.

### 12.3. Đánh giá bộ phát hiện bằng ground truth

Khi đã có tập nhãn được nghiệp vụ/producer xác minh:

```text
TP = dự đoán trùng, và thực sự trùng theo hợp đồng
FP = dự đoán trùng, nhưng là nhiều sự kiện hợp lệ
FN = dự đoán không trùng, nhưng thực tế trùng
TN = dự đoán không trùng, và thực tế không trùng

precision = TP / (TP + FP)
recall    = TP / (TP + FN)
```

Nếu chỉ xem các nhóm bị detector cảnh báo, **không thể đo FN** ở phần không cảnh báo. Nhãn cần cùng **grain/phạm vi**: không lấy số *đơn* có nhiều event làm nhãn cho rule *event-id duplication*. Các trường hợp thiếu thông tin về định danh hoặc chưa kết luận không được tự đẩy vào `TN`.

## 13. Vận hành pipeline và xử lý bản ghi lỗi

```mermaid
flowchart LR
    A["Nguồn + event contract + manifest"] --> B["Ingest raw, giữ delivery ID"]
    B --> C["Profiling khóa, grain, NULL, version"]
    C --> D["Rule uniqueness theo event/snapshot"]
    D --> E{"Kết quả"}
    E -->|Event mới hợp lệ| F["Apply idempotent, cập nhật snapshot"]
    E -->|Replay đã xác nhận| G["Không áp lại hiệu ứng; ghi metric"]
    E -->|Xung đột key/payload| H["Quarantine và đối soát producer"]
    E -->|Thiếu bằng chứng| I["INSUFFICIENT_DATA, owner, recheck"]
    F --> J["Kiểm consistency, accuracy, completeness, freshness"]
    G --> J
    H --> K["Sửa nguồn/phiên bản, reprocess an toàn"]
    I --> K
    K --> D
    J --> L["Dashboard uniqueness, latency, coverage"]
```

### 13.1. Thông tin cần lưu trong kết quả

```yaml
run_id: "dq-20261210-1200"
dataset: "sales.order_events"
batch_id: "orders-20261210-11"
grain: "one_delivery_of_order_event"
source_system: "WEB_A"
order_id: "O100"
event_id: "E02"
ingest_id: "I04"
rule_id: "EVENT_ID_UNIQUENESS"
rule_version: "1.0"
classification: "DUPLICATE_DELIVERY"
outcome: "PASS"
reason_code: "IDEMPOTENT_REPLAY_CONFIRMED"
canonical_payload_version: "v1"
reference_event_id: "E02"
evaluated_at: "2026-12-10T12:00:00+07:00"
execution_status: "SUCCEEDED"
owner: "order-stream-platform"
```

Trong ví dụ này, `outcome: PASS` phản ánh **chính sách consumer chấp nhận replay đã được xử lý an toàn**, **không** có nghĩa các lần giao là duy nhất ở tầng raw. Nếu KPI đặt mục tiêu “mỗi event delivery một lần”, same replay có thể được báo `FAIL` của **rule vận hành giao nhận** riêng. Phải công bố rõ **rule đo ở tầng nào và chính sách chấp nhận**. Đây là schema minh họa, không phải quy ước bắt buộc.

### 13.2. Không tự xóa bản ghi khi chưa đủ bằng chứng

Với **duplicate delivery đã xác nhận**: giữ một bản chuẩn cho xử lý nghiệp vụ, không áp lại hiệu ứng; lưu sự kiện giao lại và metric để theo dõi broker.

Với **conflicting event ID**: cách ly nhóm xung đột, đối chiếu producer/transaction log; không dùng `MIN`, `MAX` hoặc “first row wins” thiếu căn cứ.

Với **duplicate snapshot**: tìm nguyên nhân ingest/upsert/JOIN, xác định version trạng thái đúng, sửa nguồn hoặc tái tạo snapshot an toàn.

Với **nhiều sự kiện hợp lệ**: giữ tất cả lịch sử; chỉ áp dụng projection theo thứ tự/version đã được xác nhận.

Với **khóa thiếu**: lưu bản ghi raw, kết quả rule completeness và `INSUFFICIENT_DATA` của rule cần khóa; không tự phát sinh chung một khóa giả `UNKNOWN`.

### 13.3. Dashboard nên có những chỉ số nào?

| Chỉ số | Câu hỏi quản trị | Phạm vi/denominator |
| --- | --- | --- |
| Số delivery và event ID khác nhau | Luồng đang bị retry nhiều không? | Theo nguồn, cửa sổ thời gian và contract ID. |
| `replay_delivery_rows` | Có bao nhiêu lần giao lại đã xác nhận? | Delivery, không phải entity. |
| `conflicting_event_keys` | Có event key tái sử dụng với nội dung khác? | Số nhóm event key xung đột. |
| `duplicate_snapshot_key_groups` | Current snapshot có nhiều dòng cùng business key? | Entity key theo snapshot và nguồn. |
| `missing_event_id_rows` | Có bao nhiêu event thiếu danh tính? | Tổng delivery theo scope. |
| Tỷ lệ/tuổi `INSUFFICIENT_DATA` | Bao nhiêu nhóm chưa thể kết luận duplicate? | Số nhóm cần evidence, thời gian chờ. |
| Precision/recall của bộ phát hiện | Có báo sai hoặc bỏ sót duplicate thật không? | Tập gán nhãn đúng grain, coverage được công bố. |
| Arrival / expected-event coverage | Có mất event dù delivery rất nhiều không? | Manifest event ID/sequence và watermark. |
| P95 độ trễ xử lý và số lần replay | Pipeline idempotent có chậm/đắt không? | Theo batch/consumer; đo từ telemetry thực. |

Khi tính tỷ lệ, luôn công khai tử số/mẫu số, cách loại `NULL`, thời gian và mức độ đầy đủ của nguồn. Không dùng một chỉ số “duplicate rate” mơ hồ chung cho cả event stream và snapshot.

## 14. Bài thực hành

### Bài 1 — Phân loại theo grain

Một nguồn gửi các dòng:

| `event_id` | `order_id` | `event_type` | `event_seq` | Hash |
| --- | --- | --- | ---: | --- |
| E10 | O20 | CREATED | 1 | H10 |
| E11 | O20 | PAID | 2 | H11 |
| E12 | O20 | SHIPPED | 3 | H12 |
| E11 | O20 | PAID | 2 | H11 |
| E11 | O20 | CANCELLED | 2 | H13 |
| E13 | O21 | CREATED | 1 | H14 |

**Yêu cầu:** Phân loại nhóm O20 theo **khóa thực thể**, **khóa sự kiện**, bản phát lại và xung đột.

**Gợi ý đáp án:** O20 có nhiều sự kiện hợp lệ E10/E11/E12 theo grain event log. E11 được giao lại với hash H11: ứng viên duplicate delivery. E11 với hash H13 và trạng thái khác: xung đột danh tính, cần đối soát. Không được xóa E10/E12 chỉ vì `order_id = O20`.

### Bài 2 — Chọn khóa uniqueness

Hãy đề xuất grain và khóa:

1. Snapshot hiện tại của đơn từ nhiều nguồn.
2. Event log có `event_id` riêng theo nguồn.
3. Lịch sử trạng thái theo `version` của một đơn.
4. Dòng hàng trong mỗi đơn.
5. Một request thanh toán có thể bị retry nhưng phải tạo tối đa một hiệu ứng thu tiền.

**Đáp án hướng dẫn:** (1) `(source_system,order_id)`; (2) `(source_system,event_id)`; (3) `(source_system,order_id,version)`; (4) `(source_system,order_id,line_id)`; (5) dùng **idempotency key của thao tác thanh toán** trong phạm vi producer/merchant và hợp đồng, không chỉ dùng event ID từng lần gửi.

### Bài 3 — Tính tỷ lệ trùng snapshot

Một bảng current có 1.020 dòng, không thiếu khóa. Trong đó 20 business key xuất hiện hai lần, còn các key khác một lần.

**Hỏi:** Số key khác nhau, số dòng dư và tỷ lệ dòng thuộc nhóm trùng?

**Đáp án:**

```text
duplicate_key_groups = 20
rows_in_duplicate_groups = 20 * 2 = 40
extra_rows_beyond_one_per_key = 20
distinct_known_keys = 1,020 - 20 = 1,000
affected_row_rate = 40 / 1,020 ≈ 3.92%
extra_row_rate = 20 / 1,020 ≈ 1.96%
affected_key_rate = 20 / 1,000 = 2.00%
```

Ba mẫu số **không được hoán đổi**. Nếu có khóa thiếu, phải báo riêng và tránh coi chúng là cùng một thực thể hợp lệ.

### Bài 4 — Vì sao `SELECT DISTINCT` nguy hiểm?

Một đơn `O20` có ba dòng hàng và một dòng trong `orders_current`. JOIN đơn-dòng hàng trả ba dòng `O20`.

**Yêu cầu:** Giải thích vì sao đây không phải duplicate của bảng current, và viết một cách lấy **một dòng trên mỗi đơn** mà không làm mất tổng tiền.

**Gợi ý:** Tính `SUM(line_amount_minor)` và `COUNT(*)` theo `(source_system,order_id)` trong CTE, rồi JOIN với current như mục 8.5. Không dùng `DISTINCT order_id` để xóa hai dòng hàng.

### Bài 5 — Thiết kế idempotency cho event stream

Đầu vào: broker giao lại sự kiện `PAYMENT_CAPTURED` có cùng `event_id` ba lần, song consumer có thể chạy song song trên hai worker.

**Yêu cầu:** Mô tả cơ chế không cộng doanh thu ba lần. Có nên chỉ kiểm `HashMap` trong từng worker không?

**Đáp án:** Không. Cần state chia sẻ/persistent và ràng buộc uniqueness; dùng transactional inbox để kiểm và ghi event key, cập nhật doanh thu trong một transaction atomic. Với API ngoài database, cần idempotency key/outbox tương ứng. Phải phân biệt replay đã xác nhận với hai giao dịch thu tiền thật có idempotency key khác nhau.

### Bài 6 — Xét nhận định

| Nhận định | Đúng/Sai | Lý do |
| --- | --- | --- |
| “Một `order_id` xuất hiện nhiều lần trong event log luôn là dữ liệu trùng.” | **Sai** | Một đơn có nhiều sự kiện hợp lệ. |
| “Một event ID xuất hiện hai lần với payload khác nhau vẫn có thể tự giữ dòng đến sau.” | **Sai** | Phải có hợp đồng version và bằng chứng xác định bản đúng. |
| “`COUNT(DISTINCT order_id)` kiểm được cả khóa `NULL`.” | **Sai** | `NULL` bị bỏ qua; cần rule completeness độc lập. |
| “Hai payment event khác ID có thể là hai khoản thu thật.” | **Đúng** | Kiểm nghiệp vụ thanh toán và idempotency key trước khi gộp. |
| “Retry do cơ chế at-least-once có thể tạo duplicate delivery hợp lệ.” | **Đúng** | Consumer phải idempotent; không nhất thiết là sai nghiệp vụ. |
| “`SELECT DISTINCT` sau JOIN là cách sửa chắc chắn lỗi fanout.” | **Sai** | Có thể che join sai và làm mất dữ liệu nhiều dòng hàng. |
| “Uniqueness đạt không chứng minh sự kiện đúng thứ tự, chính xác và đủ.” | **Đúng** | Các chiều chất lượng phải kiểm riêng. |
| “Bảng current và event log có thể dùng hai khóa uniqueness khác nhau.” | **Đúng** | Do grain và mục đích lưu trữ khác nhau. |

## 15. Ghi nhớ

- **Trùng hay hợp lệ phải xét đúng grain:** nhiều event của một đơn là bình thường; nhiều dòng cho cùng đơn trong **snapshot một dòng/đơn** mới là vi phạm uniqueness theo hợp đồng đó.
- Phân biệt rõ **entity key, event key, version key, ingest key và idempotency key**; đừng dùng `order_id` để tự dedup lịch sử sự kiện.
- **Replay cùng event** khác với **xung đột cùng event ID** và cũng khác với **hai thao tác nghiệp vụ thật** có payload giống nhau. Không tự loại dữ liệu khi danh tính hoặc bằng chứng chưa rõ.
- Dùng **profiling, SQL PostgreSQL, Java 17, unique constraint và xử lý idempotent** để kiểm soát trùng; báo số khóa thiếu, duplicate groups, extra rows, tỷ lệ theo đúng mẫu số và độ bao phủ nguồn.
- Kiểm soát DATA_QUALITY phải tiếp tục đánh giá **đầy đủ, hợp lệ, chính xác, nhất quán và kịp thời**; một luồng không trùng vẫn có thể thiếu sự kiện, sai tiền, sai thứ tự hoặc đến muộn.
