# Kiểm tra chất lượng theo sự kiện và theo cửa sổ thời gian

## 1. Vì sao một luồng dữ liệu cần hai cấp kiểm tra?

Trong hệ thống **DATA_QUALITY**, giao dịch phát sinh liên tục từ ứng dụng, POS hoặc CDC. Mỗi sự kiện có thể được kiểm tra ngay khi nhận: có khóa nguồn, định dạng đúng, số tiền hợp lệ, tham chiếu tồn tại, không trùng event version và đủ bằng chứng để kết luận hay chưa. Tuy nhiên, ngay cả khi nhiều sự kiện đã PASS, **luồng theo thời gian** vẫn có thể thiếu một nguồn, giảm đột ngột lưu lượng, đến muộn hoặc bị lệch phân bố.

Ví dụ hệ thống nhận những sự kiện có `event_time` trong khoảng **10:00–10:05 UTC**:

- Bốn sự kiện có amount hợp lệ đã được kiểm tra PASS.
- Một sự kiện có `SALE amount=-20` bị FAIL.
- Một sự kiện kỳ vọng chưa đến trước lúc cửa sổ được chốt.
- Broker gửi lại một bản sao của sự kiện đã nhận, nên số message vật lý nhiều hơn số sự kiện logic.

Nếu chỉ tính **event-level validity**, hệ thống phát hiện amount âm nhưng không thấy chắc chắn rằng còn thiếu sự kiện kỳ vọng. Nếu chỉ tính `COUNT(*)` theo cửa sổ, redelivery có thể làm số đếm khớp giả. Nếu chỉ chấm chất lượng lúc ingest, dữ liệu event-time đến sau khi cửa sổ đã công bố có thể làm thay đổi kết quả nhưng lịch sử không thể giải thích.

Vì vậy phải phân biệt:

1. **Kiểm tra theo sự kiện (event-level DQ):** xác định outcome `PASS`, `FAIL`, `NOT_EVALUATED` hoặc `NOT_APPLICABLE` của từng rule đối với đúng một logical event/version; có reason/evidence và policy.
2. **Kiểm tra theo cửa sổ thời gian (window-level DQ):** tổng hợp các sự kiện thuộc một khoảng **event time**, đo tỷ lệ lỗi, độ đầy đủ, số trùng, số đến muộn, tổng kiểm soát, tính ổn định và mức độ sẵn sàng phát hành.
3. **Kiểm tra cấp nguồn và luồng (stream/pipeline controls):** giám sát heartbeat, watermark, offset/sequence, idle partition, lag, retry, downstream publish và trạng thái quiescence.

**Không được lấy kết quả ở một cấp làm kết luận thay cho hai cấp còn lại.** Một cửa sổ không có event FAIL có thể là cửa sổ thiếu toàn bộ nguồn. Một event PASS không chứng minh event đó đến đúng SLA. Một cửa sổ có tỷ lệ PASS cao không cho phép bỏ qua một critical FAIL.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **event time, ingestion time, processing time, publish time** và giải thích event-time windows không phải processing-time windows.
2. Thiết kế các rule theo sự kiện và các metric theo cửa sổ, có đúng **grain, tử số, mẫu số và điều kiện áp dụng**.
3. Hiểu **watermark, out-of-order, allowed lateness, quá hạn chấp nhận, cửa sổ provisional/final và correction**; không xem watermark là bằng chứng rằng mọi event nguồn đã tới.
4. Bảo vệ tính đúng khi broker phát lặp, ID conflict, cập nhật CDC, reprocessing hoặc downstream sink dùng at-least-once.
5. Tính một bộ số liệu thực hành bằng **PostgreSQL** và **Java 17**, có phân biệt hai thời điểm công bố cửa sổ.
6. Thiết kế quality gates, dashboard, alert, quarantine, DLQ, replay/backfill và bằng chứng cho dữ liệu đến muộn.

## 2. Chốt hợp đồng sự kiện và đồng hồ trước khi viết rule

### 2.1. Event envelope tối thiểu

Một logical event trong ví dụ có những trường:

```json
{
  "source_system": "POS",
  "tenant_id": "training",
  "event_id": "e05",
  "source_event_version": "v1",
  "event_type": "SALE",
  "event_time": "2026-12-09T10:04:40Z",
  "amount": "120.00",
  "currency": "VND",
  "schema_version": "sales-v1",
  "payload_signature": "sig05"
}
```

`event_time` phải được producer định nghĩa rõ (ví dụ **thời điểm nghiệp vụ xảy ra**), không phải do consumer tự đặt bằng `now()` nếu mất timestamp nguồn. Trong production, nếu có timestamp do client gửi, cần kiểm soát clock skew, đơn vị milliseconds/seconds, timezone và phạm vi hợp lệ.

**Logical identity** phải có phạm vi. Trong bài này, tất cả message thuộc cùng một `source_system`, `tenant_id`, một event type và source version `v1`, nên dùng `event_id` trong ví dụ cho gọn. Ở hệ thống thật:

```text
(source_system, tenant_id, event_id, source_event_version)
```

thường là một phần của khóa nhận diện. Retry broker dùng `receipt_id` khác nhau nhưng **không sinh business event mới**. Source revision `v2` có thể là correction hợp lệ và cần quy tắc valid-time/version riêng. Nếu cùng identity/version nhưng payload khác, đó là **conflict** cần lưu cả hai bản và điều tra; không tự lấy bản cuối đến.

### 2.2. Bốn thời gian khác nhau

| Trường | Nghĩa | Dùng để |
|---|---|---|
| `event_time` | Thời điểm nghiệp vụ phát sinh sự kiện theo source contract. | Gán **event-time window**, thứ tự nghiệp vụ và freshness. |
| `ingested_at` | Thời điểm hệ thống nhận receipt đầu tiên hoặc nhận raw tại ingestion boundary. | Tính arrival delay, phát hiện event đến muộn. |
| `processed_at` | Lúc evaluator/stream worker kiểm tra và chuyển trạng thái. | Processing lag, SLA của rule evaluation. |
| `published_at` | Lúc kết quả/cửa sổ được commit và có thể tiêu thụ. | Publication SLA, audit version, correction/retraction. |

Đối với một sự kiện:

\[
\mathrm{ArrivalDelay}=\mathrm{ingested\_at}-\mathrm{event\_time}.
\]

Nếu `event_time` được gán dựa trên clock không đồng bộ, hiệu số có thể âm; không tự `ABS(delay)` hoặc clamp thành 0 để che lỗi. Tách **clock skew** khỏi event-lateness, và ghi rõ thời gian nào được hệ thống có thẩm quyền xác nhận.

Đối với một cửa sổ, `window_end` là **ranh giới event time**, không có nghĩa ngay tại mốc ấy mọi data đã tới hoặc kết quả phải được publish.

### 2.3. Tumbling window nửa kín nửa hở

Trong ví dụ, định nghĩa cửa sổ **5 phút không chồng lấn**, timezone UTC:

\[
W_k=[t_0+5k\text{ phút},\,t_0+5(k+1)\text{ phút}).
\]

| Cửa sổ | Khoảng event time | Lưu ý |
|---|---|---|
| `W0` | `[10:00:00,10:05:00)` | Event lúc `10:04:59.999` thuộc W0. |
| `W1` | `[10:05:00,10:10:00)` | Event lúc **đúng 10:05:00** thuộc W1. |

Phân định nửa kín nửa hở tránh đếm hai lần event tại ranh giới. Một window **không** tự có logical record chỉ vì không nhận message; muốn đo completeness cần expected population/heartbeat/sequence manifest độc lập.

### 2.4. Các loại cửa sổ khác

| Loại | Đặc điểm | Hệ quả kiểm soát |
|---|---|---|
| **Tumbling** | Các cửa sổ cố định không chồng lấn. | Mỗi event-time point thuộc đúng một window của một key. |
| **Hopping/sliding** | Các cửa sổ có thể chồng lấn. | Một event có thể thuộc nhiều window: không SUM các window counts để gọi là unique daily count. |
| **Session** | Nhóm theo khoảng cách giữa hai event (inactivity gap). | Event đến muộn có thể nối hai session, thay đổi window identity và output cũ. |
| **Processing-time window** | Phân nhóm theo lúc worker xử lý. | Kết quả phụ thuộc tốc độ/lag/replay, không trực tiếp đại diện khoảng thời gian nghiệp vụ. |

Các ví dụ SQL và Java ở bài dùng **event-time tumbling window**; nếu consumer cần hopping/session, phải đổi quy tắc membership, correction và deduplication tương ứng.

## 3. Watermark, allowed lateness và khi nào một cửa sổ được “đóng”?

### 3.1. Watermark không phải event đã tới hết

**Watermark** `WM=T` là tín hiệu tiến độ event time của một source/stream operator: hệ thống **dự đoán/khẳng định theo hợp đồng** rằng ít event với timestamp trước `T` còn xuất hiện. Nó **không phải phép chứng minh tuyệt đối** rằng dữ liệu không thể đến muộn; nếu một source chậm hoặc clock sai, các event cũ vẫn có thể tới sau watermark.

Trong một pipeline nhiều input partitions, watermark tổng của operator thường bị quyết định bởi **partition có watermark chậm nhất còn active**. Cần chính sách đánh dấu **idle source** rõ: không để một partition tạm không gửi message giữ watermark mãi, nhưng cũng không tự giả định idle nghĩa là nguồn đã hoàn tất mọi event kỳ vọng.

### 3.2. Allowed lateness và cửa sổ provisional/final

Một mô hình vận hành trong bài:

1. Sự kiện tới trước khi window end và processor xử lý: đóng góp vào kết quả đang mở.
2. Sự kiện tới sau `window_end` nhưng trước finalization theo watermark/grace: **late relative to window end**, vẫn được đưa vào aggregate đã chờ, có thể phát update provisional.
3. Sự kiện tới **sau finalization**: **late-after-final**. Không tự nhét vào kết quả đã ký; tùy policy có thể side output/quarantine hoặc phát hành **correction version** sau re-evaluation.

Mô hình học tập quy định một **grace/event-time allowed lateness = 3 phút**, và controller chỉ finalize khi watermark đạt/ngang qua ngưỡng `window_end + grace` theo quy ước biên của engine. Việc finalization xảy ra **tại wall-clock nào** phụ thuộc tốc độ watermark, không lấy `window_end + 3 phút` trên đồng hồ thực làm lịch mặc định.

**Ví dụ:** W0 kết thúc event time 10:05, ngưỡng event-time đóng sau grace là 10:08. Nếu watermark chưa đạt 10:08 dù wall-clock đã là 10:11, W0 vẫn có thể chưa đủ điều kiện final. Ngược lại watermark có thể tiến nhanh nếu source phát heartbeat/tín hiệu tiến độ đáng tin.

### 3.3. Cutoff huấn luyện được chốt độc lập

Để đối chiếu số liệu nhất quán bằng SQL/Java mà không cần chạy một engine stream, bài cung cấp **hai mốc snapshot do controller đã commit**:

| Window | Kết thúc event time | Sau grace, controller finalizes ở wall-clock | Sự kiện đến sau mốc này |
|---|---|---|---|
| W0 | 10:05 UTC | **10:12 UTC** | Phải vào correction/late path theo policy. |
| W1 | 10:10 UTC | **10:13 UTC** | Phải vào correction/late path theo policy. |

Giả định controller có **watermark/nguồn tiến độ đủ điều kiện tại các thời điểm này**. Mốc 10:12/10:13 ở đây là **thời điểm finalization thực tế đã được ghi**, không được suy rằng mọi hệ thống luôn finalize muộn 7 hay 3 phút. PostgreSQL demo dùng các mốc này như **snapshot cutoffs**, chứ không tự mô phỏng tất cả semantics của Apache Flink/Kafka Streams.

### 3.4. Đến muộn khác lệch thứ tự và khác xử lý chậm

| Hiện tượng | Ví dụ | Đánh giá |
|---|---|---|
| **Out-of-order** | Event W0 đến sau event đầu của W1 nhưng khi W0 vẫn mở. | Vẫn xử lý theo **event time** nếu policy và watermark cho phép. |
| **Late-after-final** | Event có `event_time` thuộc W0 nhưng nhận sau snapshot W0 đã final. | Không sửa bản final cũ trong im lặng; correction/replay. |
| **Processing lag** | Receipt nhận lúc 10:01 nhưng evaluator xử lý lúc 10:07. | Vi phạm processing SLA nếu vượt ngưỡng; không đồng nghĩa source arrival muộn. |
| **Source occurrence delay** | Nghiệp vụ xảy ra thực tế muộn so với lịch nguồn. | Cần lịch expected events riêng, không suy từ ingest delay. |
| **Future timestamp/clock skew** | Event time nằm xa tương lai so với receive time. | Rule timestamp/clock skew, không cho đẩy watermark quá mức. |
| **Redelivery** | Broker giao lại cùng event ID/version/payload. | Không cộng thêm logical event/window count. |

### 3.5. Không “âm thầm bỏ” quá hạn

Nếu event tới sau finalization:

- Ghi **late event receipt** với `window_id, original_run, source_event_time, ingested_at, watermark/cutoff và reason`.
- Kiểm tra identity, schema, security và rule như sự kiện khác.
- Quyết định rõ **correction/upsert, retraction + new value, side output, restricted quarantine hoặc business rejection**.
- Lưu outcome và consumer impact; theo dõi **late-after-final count/rate** theo source/window.
- Nếu source contract đòi window completeness, việc xuất hiện event quá hạn có thể chứng minh source watermark không đủ tin cậy và cần incident.

Không được gọi event hợp lệ đến muộn là **amount invalid**; timeliness và validity là hai chiều độc lập.

## 4. Bộ dữ liệu thực hành: 14 receipts, 12 logical events, hai cửa sổ

Tất cả sự kiện thuộc ngày **09/12/2026**, source POS, tenant training, event type SALE, currency VND; timestamp dưới đây theo **UTC**. `payload_signature` của hai redelivery đã được xác minh cùng source version và canonical payload với receipt gốc.

### 4.1. Danh sách raw receipts

| Receipt | Event | Event time UTC | Ingested at UTC | Amount VND | Ý nghĩa |
|---|---|---|---|---:|---|
| r01 | e01 | 10:00:15 | 10:00:20 | 100 | PASS, W0. |
| r02 | e02 | 10:01:05 | 10:01:08 | 200 | PASS, W0. |
| r03 | e03 | 10:02:00 | 10:02:03 | **−20** | FAIL `NEGATIVE_SALE_AMOUNT`, W0. |
| r04 | e04 | 10:03:30 | 10:03:32 | 150 | PASS, W0. |
| r05 | e05 | 10:04:40 | **10:06:20** | 120 | PASS, W0, **đến sau W0 end** nhưng trước final. |
| r06 | e06 | 10:05:10 | 10:05:11 | 70 | PASS, W1. |
| r07 | e07 | 10:06:10 | 10:06:12 | **NULL** | FAIL `MISSING_AMOUNT`, W1. |
| r08 | e08 | 10:07:00 | 10:07:03 | 100 | PASS, W1. |
| r09 | e09 | 10:08:00 | 10:08:02 | 90 | PASS, W1. |
| r10 | e10 | 10:09:40 | **10:11:05** | 50 | PASS, W1, đến sau W1 end nhưng trước final. |
| r11 | e11 | 10:02:20 | **10:13:00** | 80 | PASS về validity, W0, **late-after-final**. |
| r12 | e12 | 10:08:30 | **10:14:00** | 110 | PASS về validity, W1, **late-after-final**. |
| r13 | e02 | 10:01:05 | 10:05:30 | 200 | Receipt lặp đã xác minh của e02. |
| r14 | e09 | 10:08:00 | 10:12:30 | 90 | Receipt lặp đã xác minh của e09. |

**Trật tự bảng không phải processing order.** Cần sắp theo `ingested_at`/receipt sequence nếu muốn mô phỏng thứ tự nhận; đặt r13 và r14 ở cuối bảng chỉ để dễ nhận diện redelivery. Mọi event gắn window bằng **event_time**, không phải bằng thứ tự dòng hay thời gian ingest.

### 4.2. Manifest kỳ vọng phục vụ phép kiểm completeness

Bài giả định producer có **manifest độc lập và đã được xác thực**, chứa:

```text
W0 expected event IDs: e01, e02, e03, e04, e05, e11
W1 expected event IDs: e06, e07, e08, e09, e10, e12
```

Mỗi window kỳ vọng **6 logical events**. Manifest chỉ phục vụ **presence/coverage**; nó **không khẳng định các event đều PASS**. Trong luồng thật, không phải nguồn nào cũng có expected ID list; khi không có manifest/sequence contract đáng tin, không được tự lấy observed events làm expected rồi chấm completeness 100%.

### 4.3. Outcome của rule `SALE_AMOUNT_VALIDITY`

Trong ví dụ:

```text
PASS: amount khác NULL và amount >= 0 (cùng VND, SALE, schema hợp lệ)
FAIL_MISSING_AMOUNT: amount IS NULL
FAIL_NEGATIVE_SALE_AMOUNT: amount < 0
```

Các rule trên chỉ minh họa **completeness/validity của amount**. Chúng chưa chứng minh amount đúng chứng từ nguồn (**accuracy**) hay ledger khớp (**consistency**). Rule production cần amount scale/range, event type, reference snapshot, tolerance và policy version. Mỗi FAIL có reason/evidence, không tự `COALESCE(NULL,0)` hoặc `ABS(-20)` để PASS.

### 4.4. Hai snapshot chất lượng theo cửa sổ

**Tại thời điểm vừa final theo controller** (chưa xử lý late-after-final):

| Window | Expected IDs | Unique seen by cutoff | PASS | FAIL | Pass / evaluated | Expected presence | Valid PASS amount sum |
|---|---:|---:|---:|---:|---:|---:|---:|
| W0 | 6 | **5** | **4** | 1 | **80%** | **83,33%** | **570** |
| W1 | 6 | **5** | **4** | 1 | **80%** | **83,33%** | **310** |
| **Tổng** | **12** | **10** | **8** | **2** | **80%** | **83,33%** | **880** |

Trong bảng này, `e11` và `e12` chưa đến nên **không** được tính `FAIL` của rule amount; chúng là **expected-but-missing**, ảnh hưởng tới presence/coverage, không phải bằng chứng amount sai.

**Sau khi hai sự kiện muộn được thẩm định và áp dụng correction version**:

| Window | Expected IDs | Unique seen | PASS | FAIL | Pass / evaluated | Expected presence | Valid PASS amount sum |
|---|---:|---:|---:|---:|---:|---:|---:|
| W0 | 6 | **6** | **5** | 1 | **83,33%** | **100%** | **650** |
| W1 | 6 | **6** | **5** | 1 | **83,33%** | **100%** | **420** |
| **Tổng** | **12** | **12** | **10** | **2** | **83,33%** | **100%** | **1.070** |

**Đừng thay dòng kết quả snapshot đầu bằng số mới trong im lặng.** Nó là trạng thái đúng của lượng dữ liệu đã biết tại cutoff cũ. Correction nên có `correction_version`, `parent_window_run_id`, `new_snapshot_at` và bằng chứng những event bổ sung.

### 4.5. Những số không được đánh đồng

- **14 physical receipts** sau mọi lần nhận, nhưng chỉ **12 logical events** vì có hai redelivery e02/e09.
- Trong snapshot final đầu, **10 distinct events** đã đến kịp các cutoff (5 W0 + 5 W1); **2 expected events chưa đến**.
- **2 FAIL** là sự kiện đã được đánh giá không hợp lệ (e03/e07), **không** bao gồm hai event missing.
- **2 late-after-final arrivals** (e11/e12) hợp lệ về amount nhưng vi phạm kỳ vọng timeliness/window finality.
- **2 out-of-order/after-window-end-before-final arrivals** (e05/e10) vẫn được tính trong snapshot đầu vì controller chưa final window.
- Tổng `1.070` là **tổng amount trên các sự kiện PASS**, không phải doanh thu khẳng định đúng trên sổ cái, cũng không phải SUM của mọi amount kể cả e03 âm.

### 4.6. Minh họa đường thời gian

```mermaid
flowchart LR
    A["Event time W0: 10:00–10:05"] --> B["Event time W1: 10:05–10:10"]
    A --> C["e05 received 10:06:20; W0 chưa final"]
    B --> D["e10 received 10:11:05; W1 chưa final"]
    C --> E["W0 finalized 10:12"]
    D --> F["W1 finalized 10:13"]
    E --> G["e11 received 10:13; W0 correction"]
    F --> H["e12 received 10:14; W1 correction"]
```

**Giới hạn biểu đồ:** sơ đồ tập trung vào đường đi của hai event đến muộn; nó không biểu diễn toàn bộ watermark values, broker offsets hay thứ tự của 14 receipts. Engine thực phải ghi watermark/cutoff và event/receipt IDs để tái hiện.

## 5. Thiết kế rule theo sự kiện: đúng identity, đúng kết luận, có evidence

Một sự kiện chưa đủ điều kiện không nên được “vá cho qua” chỉ để window aggregate trông sạch. Event-level DQ là nền tảng của window-level DQ.

### 5.1. Các rule cần có cho một sự kiện SALE

| Rule ID minh họa | Dimension/chức năng | Khi nào PASS | Khi nào FAIL hoặc không thể đánh giá |
|---|---|---|---|
| `DQ-ENVELOPE` | Schema / completeness | Nhận diện được source, tenant, event ID/version, event time và schema. | Parse/envelope FAIL; không bịa event ID từ payload chưa đọc được. |
| `DQ-TIME-DOMAIN` | Validity / timeliness | Event time hợp lệ, timezone đúng, không lệch tương lai bất thường. | Timestamp sai miền hoặc clock skew cần triage. |
| `DQ-IDEMPOTENCY` | Uniqueness | Chỉ một logical version được chấp nhận; verified redeliveries không tính thêm. | Cùng ID/version nhưng payload khác: conflict, cách ly. |
| `DQ-AMOUNT-REQUIRED` | Completeness | Amount không NULL khi SALE bắt buộc có amount. | e07 amount NULL → **FAIL**, không coi là 0. |
| `DQ-AMOUNT-VALID` | Validity | Amount numeric, đúng currency/type và miền được duyệt. | e03 amount âm → **FAIL**. Nếu amount vắng, validation phụ thuộc có thể `NOT_EVALUATED`, còn required rule FAIL. |
| `DQ-LEDGER-MATCH` | Consistency / accuracy context | Order/ledger đối soát cùng version, currency, cutoff và tolerance. | Mismatch có evidence → FAIL; ledger chưa qua watermark → NOT_EVALUATED. |
| `DQ-ARRIVAL-SLA` | Timeliness | Nhận trước thời hạn cho event/source/partition. | Đến muộn theo SLA → FAIL timeliness, dù amount PASS. |
| `DQ-SECURITY-CONTRACT` | Governance | Payload chỉ chứa dữ liệu được phép lưu/đưa qua sink. | Vi phạm → restricted quarantine, không in raw vào cảnh báo. |

Không đồng nhất `MISSING_AMOUNT` với `LEDGER_NOT_READY`. Trường hợp thứ nhất có bằng chứng **vắng trường bắt buộc**, có thể kết luận FAIL completeness ngay. Trường hợp thứ hai chưa thể kết luận có khớp ledger hay không; kiểm tra ledger **NOT_EVALUATED**, đồng thời có thể phát alert availability của phụ thuộc.

### 5.2. Kết quả tại grain đúng

Một bản ghi final rule result nên có khóa:

```text
(run_id, source_system, tenant_id,
 event_id, source_event_version, rule_id, rule_version)
```

và các metadata `outcome, reason_code, evidence_ref, event_time, ingested_at, evaluated_at, source_snapshot_id, reference_snapshot_id, policy_version`. Đối với attempts/retries, lưu lịch sử ở một quan hệ khác hoặc có `attempt_id`; không JOIN tất cả attempts vào denominator và gọi chúng là events.

**Outcome phải có miền rõ:**

- `PASS`: rule đã đánh giá và không phát hiện vi phạm theo hợp đồng.
- `FAIL`: có bằng chứng rule bị vi phạm; giữ reason/evidence.
- `NOT_EVALUATED`: rule chưa thể có kết luận do phụ thuộc, source/manifest chưa sẵn, chưa tới cutoff hoặc lỗi evaluator.
- `NOT_APPLICABLE`: rule không áp cho event type/đối tượng này theo policy đã duyệt.
- **Missing final result:** khác với `NOT_EVALUATED` đã có dòng; được phát hiện khi đối soát expected applicability với results.

Trong golden dataset, để tính gọn ta sử dụng **một composite event rule `SALE_AMOUNT_VALIDITY`**, trong đó cả amount âm và amount NULL là **FAIL có reason riêng**. Vì mọi 12 event được nhận đều có kết luận này, `evaluated=received unique` ở các snapshots. Production có thể có nhiều rules với applicability và coverage khác nhau; không suy rằng một event được chấm một rule đồng nghĩa đã chấm hết các rule.

### 5.3. Quarantine, retry và review là quyết định vận hành, không phải outcome của mọi rule

| Event-level signal | Quyết định gợi ý | Vì sao |
|---|---|---|
| e03: negative SALE amount | **Quarantine** | Retry nguyên payload không sửa được lỗi deterministic. |
| e07: missing mandatory amount | **Quarantine/source correction** | Không tự gán 0 để tính tổng. |
| e05: amount hợp lệ, đến sau window end nhưng trước final | **Accept vào W0** | Event time thuộc W0; controller vẫn mở. |
| e10: amount hợp lệ, đến sau window end nhưng trước final | **Accept vào W1** | Window còn nhận late-within-grace. |
| e11/e12: amount hợp lệ, đến sau final | **Correction/side output** | Không tự ghi đè số đã publish. |
| Verified duplicate e02/e09 | **Dedupe/ack** | Không tạo event mới hoặc làm tăng window count. |
| Same ID/version nhưng payload conflict | **Identity quarantine/review** | Chưa xác định representative hợp lệ. |
| Ledger service 503 trong một rule khác | **Bounded retry + NOT_EVALUATED** | Chưa đủ điều kiện kết luận consistency. |

Một event PASS về amount **không có nghĩa PASS về timeliness**. Một event late-after-final phải được kiểm tra schema, identity, reference và security trước khi áp correction, không chỉ vì amount dương mà chấp nhận tất cả.

## 6. Thiết kế metric theo cửa sổ với mẫu số không nhập nhằng

### 6.1. Cửa sổ có nhiều quần thể quan sát

Ký hiệu `w` là window:

- `N_w`: số **expected event IDs** trong manifest có thẩm quyền, nếu tồn tại.
- `R_w`: số **physical receipts** đã quan sát tại cutoff, kể cả verified redelivery.
- `O_w`: số **distinct logical events hợp lệ về identity** đã quan sát ở snapshot.
- `M_w`: số expected event IDs đã match observed cùng window/partition.
- `X_w`: số observed logical events **ngoài expected scope**.
- `P_w`: số events được kết luận `PASS` cho rule áp dụng.
- `F_w`: số events được kết luận `FAIL`.
- `U_w`: số observed applicable events **chưa có kết luận PASS/FAIL**, có thể gồm explicit NOT_EVALUATED hoặc missing result.
- `L_w`: số logical events đến **sau window finalization**.

**Các công thức chỉ dùng được khi grain và population đã được xác minh.** `O_w=P_w+F_w+U_w` nếu một composite rule áp cho toàn bộ observed logical events, có một final outcome mỗi event, không còn identity conflict và không có event ngoài applicability. Nếu có `NOT_APPLICABLE`, phải tách denominator applicability.

### 6.2. Pass rate, failure rate và evaluation coverage

\[
\mathrm{PassAmongEvaluated}_w
=\frac{P_w}{P_w+F_w},\quad P_w+F_w>0.
\]

\[
\mathrm{RuleCoverageOnObserved}_w
=\frac{P_w+F_w}{\mathrm{ApplicableObserved}_w}.
\]

\[
\mathrm{ConfirmedPassOnExpected}_w
=\frac{P_w^{\text{matched expected}}}{N_w},
\quad N_w>0.
\]

Trong golden dataset **ở snapshot final đầu**:

- W0: `P=4,F=1` ⇒ **pass among evaluated 80%**.
- W1: `P=4,F=1` ⇒ **80%**.
- Composite amount rule được kết luận trên toàn bộ 5 observed events mỗi window ⇒ **event-rule evaluation coverage on observed = 100%**.
- Expected presence là `M/N=5/6≈83,33%`, **không** phải 100%.

Việc quy tắc đã đánh giá mọi event **đã nhận** không chứng minh sự kiện **chưa từng tới** đã được đánh giá. Không báo “100% dữ liệu nguồn đã kiểm tra” chỉ dựa trên một bảng results vốn không chứa missing expected IDs.

### 6.3. Presence/uniqueness và late metrics

\[
\mathrm{ExpectedPresence}_w
=\frac{M_w}{N_w},\qquad N_w>0.
\]

\[
\mathrm{VerifiedRedeliverySurplus}_w
=R_w-O_w
\]

**chỉ nếu** mọi receipt đều được giải thích là một logical event trong scope, duplicates đã xác minh và không có parse/conflict/unexpected. Nếu các điều kiện không đạt, đo dư receipt bằng bảng mapping riêng và ghi `identity_coverage`; không tự lấy phép trừ như bằng chứng duplicate.

Với **toàn bộ 14 receipts** sau late corrections, có hai verified redeliveries trên 12 logical events:

\[
\mathrm{RedeliverySurplusRate}
=\frac{2}{14}\approx14{,}29\%.
\]

Late-after-final rate theo **logical event cohort** sau khi mọi receipt trong ví dụ được nhận:

\[
\mathrm{LateAfterFinalRate}
=\frac{2}{12}\approx16{,}67\%.
\]

Tỷ lệ này **khác** late relative to window end: có bốn event ingest sau window end (e05, e10, e11, e12) nhưng chỉ hai event tới **sau thời điểm final**. Chỉ số arrival delay hoặc SLA cũng khác, vì một event có thể có `ingested_at` sau window end nhưng vẫn trong grace và trong SLA cụ thể của nguồn.

**Nếu không có manifest** thì expected presence là `N/A`/`NOT_EVALUATED_NO_REFERENCE`; có thể theo dõi heartbeat, sequence gaps hoặc source watermark, nhưng không tự nhận đã đo được tỷ lệ đầy đủ của tất cả event.

### 6.4. Tổng kiểm soát không được bỏ qua amount NULL hoặc nhận trùng

Trong ví dụ tính:

\[
\mathrm{ValidPassAmountSum}_w
=\sum_{e\in w:\mathrm{outcome}(e)=PASS}\mathrm{amount}(e).
\]

Tại final snapshot đầu, W0 = **570**, W1 = **310**. Sau correction, W0 = **650**, W1 = **420**.

**Giới hạn kết luận:** `ValidPassAmountSum` không phải một control total độc lập chứng minh sổ cái khớp; nó chỉ là SUM của những event đạt rule amount. Muốn dùng `BC-CONTROL-TOTAL`, producer phải có **expected amount sum** độc lập theo đúng window/currency/event type, có số record eligible và cách xử lý failed/pending. Không được đưa amount NULL e07 thành 0 rồi gọi `SUM(raw amount)` là đủ kiểm soát.

Đặc biệt khi làm sliding windows, một event có thể đóng góp vào nhiều windows. Muốn tính tổng ngày, dùng một **partition không chồng lấn** hoặc deduped event set, không cộng tổng các overlapping windows rồi gọi là doanh thu.

### 6.5. Nhóm metric tổng quan

| Nhóm | Metric | Mẫu số và lưu ý |
|---|---|---|
| **Độ đầy đủ** | Expected presence, missing IDs, source heartbeat completeness. | Expected manifest/sequence contract, không chỉ observed. |
| **Rule-level validity** | PASS/FAIL/NOT_EVALUATED per rule, per window. | Applicable evaluated, với coverage riêng. |
| **Uniqueness** | Verified duplicate receipt count, same-ID conflict count. | Physical receipts và logical identities khác grain. |
| **Timeliness** | Arrival delay p95/p99, late-after-final rate, processing lag. | Event cohort, cutoff/watermark và SLA đúng scope. |
| **Control total** | Valid amount sum, expected amount delta nếu có. | Cùng currency, sign, time scope, source semantics. |
| **Distribution** | Event count/rate theo source/channel, baseline drift. | Min sample, source mix và seasonality. |
| **Pipeline** | Watermark lag, input partition idle, replay/side-output backlog. | Không coi queue rỗng là source complete. |
| **Audit** | Corrected windows, revision count, SLA sau correction. | Tách original vs corrected output versions. |

### 6.6. Cửa sổ rỗng không được tự nhận 100% sạch

Nếu `O_w=0`:

- `P/(P+F)` không xác định, nên dùng **N/A** thay vì 0% hay 100%.
- Nếu manifest kỳ vọng `N_w>0` và snapshot đã đóng, **presence=0%** và có thể source completeness FAIL.
- Nếu contract cho phép cửa sổ **không có event**, dùng source heartbeat/empty-window marker đã được xác minh để đánh **EXPECTED_EMPTY**; vẫn có thể kiểm tra source liveness.
- Nếu không có manifest và không heartbeat, **không đủ bằng chứng** để biết “không có giao dịch” hay “mất nguồn”. Ghi `NOT_EVALUATED_NO_SOURCE_EVIDENCE`.

## 7. Luồng xử lý có trạng thái và cơ chế correction

### 7.1. Sơ đồ processing tổng quan

```mermaid
flowchart TD
    A["Broker/source + raw receipt"] --> B["Durable inbox + schema/envelope"]
    B --> C["Dedupe & source identity/version"]
    C --> D{"Preflight hợp lệ?"}
    D -->|"Không"| E["Quarantine + evidence + owner"]
    D -->|"Có"| F["Event-level rules: PASS/FAIL/NOT_EVALUATED"]
    F --> G["Assign event-time window"]
    G --> H["Window state theo key + event ID"]
    H --> I{"Trước finalization?"}
    I -->|"Có"| J["Provisional aggregate/update"]
    I -->|"Không"| K["Late side output/correction request"]
    J --> L["Watermark + grace + manifest controls"]
    L --> M{"Window ready?"}
    M -->|"Chưa"| N["WAIT/NOT_EVALUATED + monitor"]
    M -->|"Đủ điều kiện"| O["Finalize version + quality gate"]
    O --> P["Transactional outbox / sink"]
    K --> Q["Validate + approved correction version"]
    Q --> P
    E --> R["Quarantine/retry/review metrics"]
    N --> R
    O --> R
    Q --> R
```

**Điểm quan trọng:** A–P là mô hình **at-least-once processing có idempotency**, không phải lời hứa exactly-once toàn bộ qua broker/database/external sinks. Trước ACK nguồn, phải lưu bền vững receipt/idempotency và route/aggregate transaction/outbox theo năng lực nền tảng. Crash sau commit nhưng trước ACK có thể tạo redelivery; consumer phải nhận ra và không nhân business effect.

### 7.2. State machine của một window version

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> PROVISIONAL: Event rules + aggregate
    PROVISIONAL --> PROVISIONAL: New/reordered event within grace
    PROVISIONAL --> FINAL_CANDIDATE: Watermark/grace reached
    FINAL_CANDIDATE --> FINAL: Manifest/policy ready
    FINAL_CANDIDATE --> HOLD: Missing expected/critical FAIL
    HOLD --> FINAL: Approved resolution/exception for same version
    FINAL --> CORRECTION_PENDING: Late-after-final arrives
    CORRECTION_PENDING --> REEVALUATING: Approved new run/version
    REEVALUATING --> FINAL_CORRECTED: Correction gate complete
    REEVALUATING --> HOLD: Still failed
    FINAL_CORRECTED --> [*]
```

**Ghi rõ sự khác nhau giữa “event-time finalizable” và “business certified”:** watermark/grace đạt mốc có thể cho phép **chốt aggregate version**, nhưng không tự bảo đảm expected completeness hay không có critical FAIL. Trong ví dụ W0/W1 có initial finalized snapshots theo controller, song presence mỗi cửa sổ chỉ 83,33% và mỗi cửa sổ có một amount FAIL; quality gate cho **CERTIFIED/BUSINESS_PUBLISH** có thể phải `HOLD`. Có thể lưu **FINAL_WITH_DQ_FAILURE** phục vụ giám sát mà không phát hành như dữ liệu đã chứng nhận.

### 7.3. Upsert, append và retraction

Khi event e11 tới sau bản W0 đầu đã publish:

- **Upsert by stable window key:** phát `(source,tenant,window_start,window_end,rule_set_version,revision=2)` với count/sum mới; sink giữ version mới nhất theo revision policy.
- **Retract previous + emit new:** phát sự kiện bù trừ/rút kết quả cũ và kết quả mới; consumer phải hiểu semantic update, không cộng cả hai thành doanh thu.
- **Side output/quarantine:** giữ event và evidence, không sửa báo cáo nếu policy không cho correction trực tiếp; mở incident/backfill.

Không áp dụng tùy tiện một loại update cho mọi consumer. Dashboard có thể upsert, nhưng sổ cái giao dịch thường cần correction/adjustment semantics riêng. Khi snapshot cũ đã được dùng ra quyết định, phải lưu **before/after, owner, cutoff, effect on downstream, reason và approval**.

### 7.4. Retry và state không được nhân sự kiện

Event e02 có hai receipts. Nếu `COUNT(*)` trên broker messages mỗi khi window cập nhật, W0 có thể đếm e02 hai lần, khiến accepted amount tăng **200** giả. Hệ thống phải kiểm tra **idempotency trước aggregate**, ghi dấu event ID/version trong state hoặc sử dụng sink có unique constraints theo business identity.

Nếu e02 được source gửi correction version v2 amount 210, đó **không** phải duplicate transport. Theo contract có thể cần thay v1 bằng v2, tăng amount sum 10 nhưng **không tăng logical event count**. Trong model append-only change events, có thể phải phát delta/correction, không update raw. Quy tắc revision phải được version hóa, không đơn thuần dùng event có `ingested_at` lớn nhất.

## 8. PostgreSQL 14+: tái hiện cả hai snapshot và không đếm redelivery

Truy vấn sau **chạy độc lập trên PostgreSQL 14+** vì sử dụng `date_bin`. Nó mô phỏng phép đối chiếu **hai snapshot của cùng hai event-time windows**. SQL không thay thế engine watermark: những mốc `finalized_at` được giả định đã đến từ controller, còn query chỉ **tái hiện những receipt mà mỗi snapshot có thể quan sát**, kiểm tra uniqueness và tổng hợp metrics.

### 8.1. Dataset tự chứa và quy tắc snapshot

```sql
WITH
raw_receipts(
    receipt_id, event_id, event_time, ingested_at,
    amount, payload_signature, source_event_version
) AS (
    VALUES
        ('r01'::text, 'e01'::text,
         TIMESTAMPTZ '2026-12-09 10:00:15+00',
         TIMESTAMPTZ '2026-12-09 10:00:20+00',
         100::numeric, 'sig01'::text, 'v1'::text),
        ('r02','e02','2026-12-09 10:01:05+00',
         '2026-12-09 10:01:08+00',200,'sig02','v1'),
        ('r03','e03','2026-12-09 10:02:00+00',
         '2026-12-09 10:02:03+00',-20,'sig03','v1'),
        ('r04','e04','2026-12-09 10:03:30+00',
         '2026-12-09 10:03:32+00',150,'sig04','v1'),
        ('r05','e05','2026-12-09 10:04:40+00',
         '2026-12-09 10:06:20+00',120,'sig05','v1'),
        ('r06','e06','2026-12-09 10:05:10+00',
         '2026-12-09 10:05:11+00',70,'sig06','v1'),
        ('r07','e07','2026-12-09 10:06:10+00',
         '2026-12-09 10:06:12+00',NULL::numeric,'sig07','v1'),
        ('r08','e08','2026-12-09 10:07:00+00',
         '2026-12-09 10:07:03+00',100,'sig08','v1'),
        ('r09','e09','2026-12-09 10:08:00+00',
         '2026-12-09 10:08:02+00',90,'sig09','v1'),
        ('r10','e10','2026-12-09 10:09:40+00',
         '2026-12-09 10:11:05+00',50,'sig10','v1'),
        ('r11','e11','2026-12-09 10:02:20+00',
         '2026-12-09 10:13:00+00',80,'sig11','v1'),
        ('r12','e12','2026-12-09 10:08:30+00',
         '2026-12-09 10:14:00+00',110,'sig12','v1'),
        ('r13','e02','2026-12-09 10:01:05+00',
         '2026-12-09 10:05:30+00',200,'sig02','v1'),
        ('r14','e09','2026-12-09 10:08:00+00',
         '2026-12-09 10:12:30+00',90,'sig09','v1')
),
windows(window_start, finalized_at) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-09 10:00:00+00',
         TIMESTAMPTZ '2026-12-09 10:12:00+00'),
        (TIMESTAMPTZ '2026-12-09 10:05:00+00',
         TIMESTAMPTZ '2026-12-09 10:13:00+00')
),
expected(event_id, window_start) AS (
    VALUES
        ('e01'::text,TIMESTAMPTZ '2026-12-09 10:00:00+00'),
        ('e02','2026-12-09 10:00:00+00'),
        ('e03','2026-12-09 10:00:00+00'),
        ('e04','2026-12-09 10:00:00+00'),
        ('e05','2026-12-09 10:00:00+00'),
        ('e11','2026-12-09 10:00:00+00'),
        ('e06','2026-12-09 10:05:00+00'),
        ('e07','2026-12-09 10:05:00+00'),
        ('e08','2026-12-09 10:05:00+00'),
        ('e09','2026-12-09 10:05:00+00'),
        ('e10','2026-12-09 10:05:00+00'),
        ('e12','2026-12-09 10:05:00+00')
),
window_snapshots AS (
    SELECT
        'INITIAL'::text AS snapshot,
        w.window_start, w.finalized_at,
        w.finalized_at AS as_of
    FROM windows AS w
    UNION ALL
    SELECT
        'CORRECTED'::text AS snapshot,
        w.window_start, w.finalized_at,
        TIMESTAMPTZ '2026-12-09 10:15:00+00' AS as_of
    FROM windows AS w
),
scoped_receipts AS (
    SELECT
        s.snapshot, s.window_start, s.finalized_at,
        r.receipt_id, r.event_id,
        r.event_time, r.ingested_at,
        r.amount, r.payload_signature, r.source_event_version
    FROM window_snapshots AS s
    JOIN raw_receipts AS r
      ON date_bin(
          INTERVAL '5 minutes', r.event_time,
          TIMESTAMPTZ '2026-12-09 10:00:00+00'
      ) = s.window_start
     AND r.ingested_at <= s.as_of
),
receipt_profile AS (
    SELECT
        snapshot, window_start, event_id,
        COUNT(*) AS receipt_n,
        COUNT(DISTINCT (
            event_time, amount, payload_signature,
            source_event_version
        )) AS payload_variants
    FROM scoped_receipts
    GROUP BY snapshot, window_start, event_id
),
ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY r.snapshot, r.window_start, r.event_id
            ORDER BY r.ingested_at, r.receipt_id
        ) AS receipt_rank
    FROM scoped_receipts AS r
    JOIN receipt_profile AS p
      ON p.snapshot = r.snapshot
     AND p.window_start = r.window_start
     AND p.event_id = r.event_id
    WHERE p.payload_variants = 1
),
canonical AS (
    SELECT
        snapshot, window_start, event_id,
        amount, ingested_at,
        CASE
            WHEN amount IS NULL THEN 'FAIL_MISSING_AMOUNT'
            WHEN amount < 0 THEN 'FAIL_NEGATIVE_SALE_AMOUNT'
            ELSE 'PASS'
        END AS outcome
    FROM ranked
    WHERE receipt_rank = 1
),
receipt_metrics AS (
    SELECT
        s.snapshot, s.window_start,
        COALESCE(SUM(p.receipt_n),0) AS raw_receipts_n,
        COALESCE(SUM(p.receipt_n - 1) FILTER (
            WHERE p.payload_variants = 1
        ),0) AS verified_redelivery_surplus,
        COUNT(p.event_id) FILTER (
            WHERE p.payload_variants > 1
        ) AS conflicting_event_ids
    FROM window_snapshots AS s
    LEFT JOIN receipt_profile AS p
      ON p.snapshot = s.snapshot
     AND p.window_start = s.window_start
    GROUP BY s.snapshot, s.window_start
),
event_metrics AS (
    SELECT
        s.snapshot, s.window_start,
        COUNT(c.event_id) AS observed_unique_n,
        COUNT(c.event_id) FILTER (
            WHERE c.outcome = 'PASS'
        ) AS pass_n,
        COUNT(c.event_id) FILTER (
            WHERE c.outcome <> 'PASS'
        ) AS fail_n,
        COALESCE(SUM(c.amount) FILTER (
            WHERE c.outcome = 'PASS'
        ),0::numeric) AS valid_pass_amount_sum,
        COUNT(c.event_id) FILTER (
            WHERE c.ingested_at > s.finalized_at
        ) AS late_after_final_n
    FROM window_snapshots AS s
    LEFT JOIN canonical AS c
      ON c.snapshot = s.snapshot
     AND c.window_start = s.window_start
    GROUP BY s.snapshot, s.window_start
),
expected_metrics AS (
    SELECT
        s.snapshot, s.window_start,
        COUNT(e.event_id) AS expected_n,
        COUNT(c.event_id) AS matched_n,
        COUNT(e.event_id) FILTER (
            WHERE c.event_id IS NULL
        ) AS missing_n
    FROM window_snapshots AS s
    JOIN expected AS e
      ON e.window_start = s.window_start
    LEFT JOIN canonical AS c
      ON c.snapshot = s.snapshot
     AND c.window_start = s.window_start
     AND c.event_id = e.event_id
    GROUP BY s.snapshot, s.window_start
),
unexpected_metrics AS (
    SELECT
        s.snapshot, s.window_start,
        COUNT(c.event_id) FILTER (
            WHERE e.event_id IS NULL
        ) AS unexpected_n
    FROM window_snapshots AS s
    LEFT JOIN canonical AS c
      ON c.snapshot = s.snapshot
     AND c.window_start = s.window_start
    LEFT JOIN expected AS e
      ON e.window_start = s.window_start
     AND e.event_id = c.event_id
    GROUP BY s.snapshot, s.window_start
)
SELECT
    s.snapshot,
    s.window_start,
    e.expected_n, m.observed_unique_n, e.matched_n,
    e.missing_n, x.unexpected_n,
    r.raw_receipts_n, r.verified_redelivery_surplus,
    r.conflicting_event_ids,
    m.pass_n, m.fail_n, m.valid_pass_amount_sum,
    m.late_after_final_n,
    ROUND(
        100 * m.pass_n::numeric /
            NULLIF(m.pass_n + m.fail_n,0), 2
    ) AS pass_among_evaluated_pct,
    ROUND(
        100 * e.matched_n::numeric /
            NULLIF(e.expected_n,0), 2
    ) AS expected_presence_pct,
    CASE
        WHEN r.conflicting_event_ids > 0
            THEN 'NOT_EVALUATED_IDENTITY_CONFLICT'
        WHEN e.missing_n > 0 OR x.unexpected_n > 0
          OR m.fail_n > 0 THEN 'HOLD_DQ'
        ELSE 'ELIGIBLE_FOR_REVIEW'
    END AS window_gate
FROM window_snapshots AS s
JOIN receipt_metrics AS r
  ON r.snapshot = s.snapshot
 AND r.window_start = s.window_start
JOIN event_metrics AS m
  ON m.snapshot = s.snapshot
 AND m.window_start = s.window_start
JOIN expected_metrics AS e
  ON e.snapshot = s.snapshot
 AND e.window_start = s.window_start
JOIN unexpected_metrics AS x
  ON x.snapshot = s.snapshot
 AND x.window_start = s.window_start
ORDER BY s.snapshot, s.window_start;
```

### 8.2. Kết quả cần đối chiếu

| Snapshot | Window | Expected | Observed unique | PASS | FAIL | Presence | PASS rate | PASS amount sum | Late after final |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CORRECTED | W0 | 6 | 6 | 5 | 1 | **100,00%** | **83,33%** | **650** | **1** |
| CORRECTED | W1 | 6 | 6 | 5 | 1 | **100,00%** | **83,33%** | **420** | **1** |
| INITIAL | W0 | 6 | 5 | 4 | 1 | **83,33%** | **80,00%** | **570** | **0** |
| INITIAL | W1 | 6 | 5 | 4 | 1 | **83,33%** | **80,00%** | **310** | **0** |

Truy vấn sắp theo text `snapshot` trước: `CORRECTED` rồi `INITIAL` theo thứ tự alphabet. Thứ tự trình bày không có nghĩa corrected xảy ra trước; khi làm báo cáo phải dùng `snapshot_at/revision` thay cho sort lexical.

Các cột kiểm tra khác:

| Snapshot/window | Raw receipts | Verified redelivery surplus | Conflicting IDs | Missing / unexpected | Gate |
|---|---:|---:|---:|---:|---|
| INITIAL W0 | 6 | 1 | 0 | 1 / 0 | HOLD_DQ |
| INITIAL W1 | 6 | 1 | 0 | 1 / 0 | HOLD_DQ |
| CORRECTED W0 | 7 | 1 | 0 | 0 / 0 | HOLD_DQ do e03 FAIL |
| CORRECTED W1 | 7 | 1 | 0 | 0 / 0 | HOLD_DQ do e07 FAIL |

**Lưu ý:** kết quả cuối vẫn HOLD_DQ dù presence 100% vì hai amount FAIL **không tự biến thành PASS** khi nhận đủ dữ liệu. DQ gate dùng ở ví dụ yêu cầu **không có FAIL amount**; các consumer khác có thể dùng rule severity và cho phép phát hành partition/bản ghi hợp lệ riêng, nhưng không bỏ lịch sử lỗi.

### 8.3. Vì sao truy vấn này phải lọc snapshot trước khi dedupe?

`scoped_receipts` lọc theo `ingested_at <= as_of` **trước** bước nhóm và chọn canonical. Nhờ vậy:

- Snapshot INITIAL W0 chỉ thấy e01–e05 và duplicate e02; **chưa thể “biết trước” e11**.
- Snapshot INITIAL W1 chỉ thấy e06–e10 và duplicate e09; **chưa thể “biết trước” e12**.
- Snapshot CORRECTED thấy thêm e11/e12; matched presence tăng đúng hai sự kiện.
- Nếu một receipt mâu thuẫn chỉ đến **sau** snapshot INITIAL, kết luận initial không được tự sửa ngược chỉ vì hệ thống đang nhìn bảng dữ liệu mới.

Chạy một truy vấn trên current raw table mà không giới hạn cutoff khiến lịch sử **look-ahead bias**: báo cáo 10:12 có thể chứa sự kiện 10:13. Trong production cần snapshot transaction, offsets/sequence high watermark hoặc time-travel table có đủ bảo đảm để tái hiện đúng `known_at_time`, không chỉ dựa một cột timestamp do client có thể ghi sai.

### 8.4. Hai điểm bảo vệ không được bỏ

**Identity conflict:** query này loại event có `payload_variants>1` khỏi canonical và ghi `conflicting_event_ids`. Khi conflicts lớn hơn 0, **không công bố score/coverage là certified** cho window đó; phải quarantine hai raw versions và phân giải bằng source/version contract. Trường hợp production cần count conflicting logical IDs riêng để không biến chúng thành missing vô giải thích.

**Applicability:** ở dataset này một rule áp mọi event và amount luôn được phân loại PASS hoặc FAIL. Khi có nhiều rule cần reference data, phải giữ `NOT_EVALUATED`, `NOT_APPLICABLE` và missing final results riêng; không đưa mọi null/reference-lag vào FAIL amount chỉ vì thiếu kết luận.

### 8.5. Sửa dataset để tự thử

Thay `r13` thành `e02/amount=201` nhưng vẫn cùng `event_id=e02` và `source_event_version=v1`. Lúc đó `payload_variants(e02)>1`; **không** dùng `ROW_NUMBER=1` để tùy tiện chọn một bản. `window_gate` phải có lý do identity conflict, không được đưa kết quả aggregate ra downstream như đã được chứng nhận.

Thêm event đúng `10:05:00+00`: `date_bin` sẽ đưa event vào **W1**, không phải W0. Nếu event này không có trong manifest, nó phải bị đánh dấu **unexpected**, không tự coi số đếm tăng là nguồn cung cấp thêm đúng dữ liệu.

## 9. PostgreSQL production: từ final rule results đến window-level quality gate

Ở hệ thống thật, số đo cửa sổ phải có **input contract**. Chỉ đếm các dòng đã được evaluator chấm không thể đo source completeness; và dùng tất cả raw receipts sẽ đếm trùng. Nên tách ba quan hệ:

```text
dq_stream_expected_events(
  manifest_id, manifest_version, source_system, tenant_id,
  event_id, source_event_version, event_time,
  expected_window_start, manifest_closed_at
)

dq_stream_event_rule_results_final(
  evaluation_run_id, source_system, tenant_id,
  event_id, source_event_version, event_time,
  first_ingested_at, rule_id, rule_version,
  outcome, reason_code, evidence_ref,
  input_snapshot_id, checked_at
)

dq_stream_window_publications(
  publication_id, source_system, tenant_id, rule_id,
  rule_version, window_start, window_end,
  window_revision, watermark_at_close,
  event_count, pass_count, fail_count, pending_count,
  expected_count, matched_expected_count,
  presence_status, rule_status, publish_status,
  as_of, published_at, parent_publication_id
)
```

**Tên bảng là giao diện minh họa, không có nghĩa chúng tồn tại sẵn**. Production có thể sử dụng Kafka state stores, Flink keyed state, Iceberg/Delta tables hoặc database khác, nhưng cần giữ nguyên các khái niệm grain, version, cutoff, expected và audit.

### 9.1. Các bất biến trước khi aggregate

Kiểm tra độc lập:

1. Mỗi `(source,tenant,event_id,source_event_version)` có một **selected canonical logical event** tại snapshot; source version change phải có resolution policy.
2. Mỗi `(run,source,tenant,event_id,source_version,rule_id,rule_version)` có tối đa một **final rule result**. Attempts/retries nằm bảng history.
3. `event_time` có source of truth, timezone UTC hoặc conversion policy rõ; window assignment dùng **event time**, không dùng `checked_at`.
4. `manifest_version` và `rule_version` nhất quán theo snapshot; một expected ID không xuất hiện ở hai expected windows nếu contract là tumbling.
5. `PASS`/`FAIL`/`NOT_EVALUATED`/`NOT_APPLICABLE` được phân biệt; missing final result không tự thành PASS/FAIL.
6. `amount/currency` hợp lệ trước SUM; nếu chưa có amount, gắn `AMOUNT_NOT_EVALUATED`/rule FAIL thích hợp và đo coverage.
7. Snapshot/window publications có **revision và watermark-at-close**, downstream hiểu upsert/retraction semantics.

**Preflight trùng final result:**

```sql
SELECT
    evaluation_run_id, source_system, tenant_id,
    event_id, source_event_version,
    rule_id, rule_version,
    COUNT(*) AS duplicate_final_count
FROM dq_stream_event_rule_results_final
WHERE evaluation_run_id = :evaluation_run_id
  AND rule_id = :rule_id
  AND rule_version = :rule_version
GROUP BY
    evaluation_run_id, source_system, tenant_id,
    event_id, source_event_version,
    rule_id, rule_version
HAVING COUNT(*) > 1;
```

Nếu có duplicate, **chặn phép chấm** và xác minh final state, không dùng `MAX(outcome)` hay `COUNT(DISTINCT event_id)` để che nhiều kết quả mâu thuẫn. Null keys và expected rows trùng cũng cần preflight riêng.

### 9.2. Đếm PASS/FAIL cùng expected presence, không làm mất event vắng

Giả sử một run có **manifest chứa expected event IDs** đã đóng cho hai windows, mỗi event có một rule applicability và một selected source version phù hợp. Truy vấn sau dùng `LEFT JOIN` expected→final results:

```sql
WITH expected AS (
    SELECT
        e.source_system, e.tenant_id,
        e.event_id, e.source_event_version,
        e.expected_window_start
    FROM dq_stream_expected_events AS e
    WHERE e.manifest_id = :manifest_id
      AND e.manifest_version = :manifest_version
      AND e.source_system = :source_system
      AND e.tenant_id = :tenant_id
),
results AS (
    SELECT
        r.source_system, r.tenant_id, r.event_id,
        r.source_event_version, r.event_time,
        r.first_ingested_at, r.outcome, r.reason_code,
        r.evidence_ref
    FROM dq_stream_event_rule_results_final AS r
    WHERE r.evaluation_run_id = :evaluation_run_id
      AND r.rule_id = :rule_id
      AND r.rule_version = :rule_version
      AND r.source_system = :source_system
      AND r.tenant_id = :tenant_id
),
joined AS (
    SELECT
        e.expected_window_start,
        e.event_id AS expected_event_id,
        r.event_id AS observed_event_id,
        r.outcome,
        r.event_time,
        r.first_ingested_at
    FROM expected AS e
    LEFT JOIN results AS r
      ON r.source_system = e.source_system
     AND r.tenant_id = e.tenant_id
     AND r.event_id = e.event_id
     AND r.source_event_version = e.source_event_version
),
counts AS (
    SELECT
        expected_window_start,
        COUNT(*) AS expected_n,
        COUNT(observed_event_id) AS observed_matched_n,
        COUNT(*) FILTER (WHERE outcome = 'PASS')
            AS pass_n,
        COUNT(*) FILTER (WHERE outcome = 'FAIL')
            AS fail_n,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_EVALUATED'
        ) AS explicit_not_evaluated_n,
        COUNT(*) FILTER (
            WHERE observed_event_id IS NULL
        ) AS missing_final_n,
        COUNT(*) FILTER (
            WHERE outcome IS NOT NULL
              AND outcome NOT IN (
                  'PASS','FAIL','NOT_EVALUATED','NOT_APPLICABLE'
              )
        ) AS unexpected_outcome_n
    FROM joined
    GROUP BY expected_window_start
)
SELECT
    expected_window_start,
    expected_n, observed_matched_n,
    pass_n, fail_n,
    explicit_not_evaluated_n, missing_final_n,
    unexpected_outcome_n,
    ROUND(
        100 * observed_matched_n::numeric /
            NULLIF(expected_n,0), 2
    ) AS final_result_presence_pct,
    ROUND(
        100 * pass_n::numeric /
            NULLIF(pass_n + fail_n,0), 2
    ) AS pass_among_evaluated_pct
FROM counts
ORDER BY expected_window_start;
```

**Phân biệt quan trọng:**

- Cột `observed_matched_n` ở truy vấn này là **số expected events có một final rule result**, không phải **số raw source events đã đến**. Nếu raw đã tới nhưng evaluator bị lỗi, source presence có thể cao hơn final-result presence. Để đo source presence, cần JOIN expected vào **canonical received events** độc lập.
- Một `NOT_EVALUATED` đã có dòng được tính vào final-result presence nhưng không tính vào evaluated PASS/FAIL.
- Một expected record **chưa có final result** có thể là event chưa đến, parse fail, worker lag hoặc lỗi lưu kết quả. Cần **diagnostic status riêng**, không mặc định là missing source.
- `NOT_APPLICABLE` phải được xử lý từ **applicability manifest/policy**. Nếu rule không áp cho event, đừng để nó trong expected rule denominator mà không ghi lý do; query đơn giản giả định cả tập áp dụng rule.
- Nếu event có trong results nhưng **ngoài expected ID scope**, query expected LEFT JOIN không tự báo unexpected. Cần anti-join ngược và group đúng window/tenant; không chỉ kiểm một phía.

### 9.3. Truy vấn tìm results ngoài manifest

```sql
WITH expected AS (
    SELECT
        source_system, tenant_id,
        event_id, source_event_version
    FROM dq_stream_expected_events
    WHERE manifest_id = :manifest_id
      AND manifest_version = :manifest_version
),
results AS (
    SELECT
        source_system, tenant_id, event_id,
        source_event_version, event_time
    FROM dq_stream_event_rule_results_final
    WHERE evaluation_run_id = :evaluation_run_id
      AND rule_id = :rule_id
      AND rule_version = :rule_version
)
SELECT
    r.source_system, r.tenant_id,
    r.event_id, r.source_event_version, r.event_time
FROM results AS r
LEFT JOIN expected AS e
  ON e.source_system = r.source_system
 AND e.tenant_id = r.tenant_id
 AND e.event_id = r.event_id
 AND e.source_event_version = r.source_event_version
WHERE e.event_id IS NULL;
```

Trong production, anti-join này phải được **scope đúng manifest/source/tenant/time** và preflight expected uniqueness. Nếu không có expected ID manifest, kết luận phải là **ID_SET_NOT_EVALUATED**, có thể đo counts/sequence nhưng không tự khẳng định “mọi IDs đã khớp”.

### 9.4. Tạo time-grid để thấy cả window không có dữ liệu

Một bài toán phổ biến: worker chỉ tạo một dòng cho window **có event**. Nếu window 10:10–10:15 bị mất hoàn toàn, dashboard không có dòng lỗi và dễ báo “đường ống hoạt động tốt”.

```sql
WITH expected_windows AS (
    SELECT generate_series(
        TIMESTAMPTZ '2026-12-09 10:00:00+00',
        TIMESTAMPTZ '2026-12-09 10:10:00+00',
        INTERVAL '5 minutes'
    ) AS window_start
),
observed_counts AS (
    SELECT
        date_bin(
            INTERVAL '5 minutes',
            event_time,
            TIMESTAMPTZ '1970-01-01 00:00:00+00'
        ) AS window_start,
        COUNT(*) AS observed_events
    FROM dq_stream_event_rule_results_final
    WHERE evaluation_run_id = :evaluation_run_id
      AND rule_id = :rule_id
      AND rule_version = :rule_version
      AND source_system = :source_system
      AND tenant_id = :tenant_id
    GROUP BY 1
)
SELECT
    e.window_start,
    e.window_start + INTERVAL '5 minutes' AS window_end,
    COALESCE(o.observed_events,0) AS observed_events
FROM expected_windows AS e
LEFT JOIN observed_counts AS o
  ON o.window_start = e.window_start
ORDER BY e.window_start;
```

**Giả định bắt buộc:** `observed_counts` phải được tạo từ kết quả **unique final ở grain event** (một rule, một event). Truy vấn tính window từ `event_time` bằng `date_bin` trên PostgreSQL 14+; nếu hệ thống có materialized `window_start` đã được gán theo cùng policy, có thể dùng cột ấy sau khi xác minh version/semantics. Không tự dùng `checked_at` để gán window.

Hơn nữa, **time-grid phải xuất phát từ lịch/source contract**: không phải cửa sổ trống nào cũng là lỗi. Chỉ khi source kỳ vọng dữ liệu hoặc heartbeat xác nhận hoạt động, sự vắng mặt mới có cơ sở làm alert. `COALESCE(observed_events,0)` có ý nghĩa **zero observed**, không chứng minh expected=0.

### 9.5. Window publications cần immutable history và current pointer

Một gợi ý bảng kết quả:

```text
window_publication_history(
  publication_id,
  source_system, tenant_id, rule_set_version,
  window_start, window_end,
  source_watermark_at_close,
  first_finalized_at, revised_at,
  revision_number, parent_publication_id,
  expected_n, observed_n, evaluated_n,
  pass_n, fail_n, pending_n,
  valid_amount_sum, presence_pct,
  pass_rate_pct, critical_fail_n,
  data_quality_status, publish_status,
  input_snapshot_id, manifest_version,
  evidence_summary_ref
)
```

**Version mới là append**, còn current pointer/sink upsert chọn revision hợp lệ nhất theo policy. Nếu sink chỉ hỗ trợ append, nó phải hiểu retractions hoặc lọc revision trước khi SUM. Phải có cơ chế chống phát lại cùng publication id và kiểm tra transactional outbox, không để retry broker nhân đôi aggregate.

### 9.6. Có thể giữ snapshot nào trong truy vấn realtime?

Trong production, việc chọn final results **theo `checked_at<=cutoff`** không tự đủ để tạo snapshot lịch sử nếu records bị UPDATE trực tiếp. Cần append-only history/time travel hoặc recorded offsets/source snapshot IDs để biết kết quả đã có tại thời điểm ấy.

Phân biệt:

- **Earliest receipt:** dùng để tính arrival delay lần đầu, đã lưu bền vững.
- **Latest correction/version:** dùng cho current semantic state theo source revision.
- **Historical known-at-time state:** dùng reproduce báo cáo cửa sổ cũ.

Nếu hệ thống không lưu lịch sử thì không nên tuyên bố có thể tính lại chính xác số liệu 10:12 sau khi đã ingest event 10:13 và update bản ghi cũ. Phải thiết kế provenance trước khi xây dashboard chính thức.

## 10. Java 17: đối soát rule theo event và metric theo window

Ví dụ Java dưới đây là **chương trình độc lập**. Nó nhận đúng golden dataset 14 receipts, expected IDs của hai cửa sổ, cutoff controller của mỗi window và thời điểm corrected snapshot. Thuật toán:

1. Kiểm tra input, receipt ID uniqueness và timestamp.
2. Tính `window_start` bằng `event_time` nửa kín nửa hở.
3. Với mỗi snapshot, **lọc receipts theo `ingested_at<=as_of` trước**.
4. Dedupe receipts có cùng event identity/version/payload; từ chối conflict.
5. Chấm amount PASS/FAIL; tính count, expected presence, late-after-final và valid sum.
6. Kết luận gate; **không** coi completeness PASS chỉ vì không còn FAIL trong các event đã nhận.

**Phạm vi cố ý của demo:** chỉ một source/tenant/event type/currency và tất cả events là source version v1. Trong production cần composite key chứa source/tenant/version, provenance của raw/canonical state và outcome theo nhiều rules.

### 10.1. Bộ phân tích hoàn chỉnh

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class StreamWindowQualityAnalyzer {
    private static final long WINDOW_SECONDS = 300L;
    private static final MathContext MC = MathContext.DECIMAL128;

    public record Receipt(
        String receiptId,
        String eventId,
        Instant eventTime,
        Instant ingestedAt,
        BigDecimal amount,
        String sourceVersion,
        String payloadSignature
    ) {}

    public record WindowSpec(
        Instant start,
        Instant finalizedAt,
        Set<String> expectedIds
    ) {}

    public record WindowReport(
        String snapshot,
        Instant windowStart,
        Instant asOf,
        long expected,
        long observedUnique,
        long matched,
        long missing,
        long unexpected,
        long rawReceipts,
        long verifiedRedeliverySurplus,
        long passed,
        long failed,
        long lateAfterFinal,
        BigDecimal validPassAmountSum,
        BigDecimal passAmongEvaluated,
        BigDecimal expectedPresence,
        String gateDecision
    ) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    public static Instant windowStart(Instant eventTime) {
        Objects.requireNonNull(eventTime);
        long epochSeconds = eventTime.getEpochSecond();
        long bucketSeconds =
            Math.floorDiv(epochSeconds, WINDOW_SECONDS)
            * WINDOW_SECONDS;
        return Instant.ofEpochSecond(bucketSeconds);
    }

    private static BigDecimal ratio(long numerator, long denominator) {
        return denominator == 0 ? null :
            BigDecimal.valueOf(numerator).divide(
                BigDecimal.valueOf(denominator), MC);
    }

    private static boolean samePayload(Receipt a, Receipt b) {
        return a.eventTime().equals(b.eventTime())
            && Objects.equals(a.amount(), b.amount())
            && a.sourceVersion().equals(b.sourceVersion())
            && a.payloadSignature().equals(b.payloadSignature());
    }

    private static void validateReceipt(Receipt r) {
        Objects.requireNonNull(r);
        if (!present(r.receiptId())
                || !present(r.eventId())
                || !present(r.sourceVersion())
                || !present(r.payloadSignature())
                || r.eventTime() == null
                || r.ingestedAt() == null) {
            throw new IllegalArgumentException(
                "INVALID_RECEIPT_ENVELOPE");
        }
        // Amount có thể NULL để rule required-field kết luận FAIL;
        // không biến null thành BigDecimal.ZERO.
    }

    private static void validateWindows(
        List<WindowSpec> windows
    ) {
        if (windows.isEmpty()) {
            throw new IllegalArgumentException(
                "NO_EXPECTED_WINDOWS");
        }
        Set<Instant> starts = new HashSet<>();
        Set<String> expectedIdsAcrossWindows = new HashSet<>();
        for (WindowSpec w : windows) {
            Objects.requireNonNull(w);
            if (w.start() == null || w.finalizedAt() == null
                    || w.expectedIds() == null
                    || w.expectedIds().isEmpty()
                    || !starts.add(w.start())
                    || !windowStart(w.start()).equals(w.start())) {
                throw new IllegalArgumentException(
                    "INVALID_WINDOW_SPEC");
            }
            for (String eventId : w.expectedIds()) {
                if (!present(eventId)
                        || !expectedIdsAcrossWindows.add(eventId)) {
                    throw new IllegalArgumentException(
                        "INVALID_DUPLICATE_EXPECTED_ID");
                }
            }
        }
    }

    private static WindowReport evaluateOne(
        String snapshot,
        WindowSpec w,
        Instant asOf,
        List<Receipt> allReceipts
    ) {
        List<Receipt> scoped = allReceipts.stream()
            .filter(r -> windowStart(r.eventTime()).equals(w.start()))
            .filter(r -> !r.ingestedAt().isAfter(asOf))
            .toList();

        Map<String, List<Receipt>> grouped = new HashMap<>();
        for (Receipt r : scoped) {
            grouped.computeIfAbsent(
                r.eventId(), ignored -> new ArrayList<>()).add(r);
        }

        Map<String, Receipt> canonical = new HashMap<>();
        long duplicateReceiptSurplus = 0;
        for (var group : grouped.entrySet()) {
            Receipt first = group.getValue().get(0);
            if (group.getValue().stream()
                    .anyMatch(r -> !samePayload(first, r))) {
                throw new IllegalStateException(
                    "NOT_EVALUATED_IDENTITY_CONFLICT: "
                    + group.getKey());
            }
            duplicateReceiptSurplus += group.getValue().size() - 1;
            Receipt selected = group.getValue().stream()
                .min(
                    Comparator.comparing(Receipt::ingestedAt)
                        .thenComparing(Receipt::receiptId)
                ).orElseThrow();
            canonical.put(group.getKey(), selected);
        }

        long passed = 0;
        long failed = 0;
        long lateAfterFinal = 0;
        BigDecimal validPassAmountSum = BigDecimal.ZERO;

        for (Receipt event : canonical.values()) {
            if (event.ingestedAt().isAfter(w.finalizedAt())) {
                lateAfterFinal++;
            }
            if (event.amount() == null
                    || event.amount().signum() < 0) {
                failed++;
            } else {
                passed++;
                validPassAmountSum =
                    validPassAmountSum.add(event.amount());
            }
        }

        long matched = canonical.keySet().stream()
            .filter(w.expectedIds()::contains).count();
        long missing = w.expectedIds().size() - matched;
        long unexpected = canonical.keySet().stream()
            .filter(eventId -> !w.expectedIds().contains(eventId))
            .count();

        BigDecimal passRate = ratio(passed, passed + failed);
        BigDecimal presence = ratio(matched, w.expectedIds().size());
        String gate = (missing > 0 || unexpected > 0 || failed > 0)
            ? "HOLD_DQ"
            : "ELIGIBLE_FOR_REVIEW";

        return new WindowReport(
            snapshot, w.start(), asOf,
            w.expectedIds().size(), canonical.size(),
            matched, missing, unexpected,
            scoped.size(), duplicateReceiptSurplus,
            passed, failed, lateAfterFinal,
            validPassAmountSum,
            passRate, presence, gate);
    }

    public static List<WindowReport> analyze(
        List<WindowSpec> windows,
        List<Receipt> receipts,
        Instant correctionAsOf
    ) {
        Objects.requireNonNull(windows);
        Objects.requireNonNull(receipts);
        Objects.requireNonNull(correctionAsOf);
        validateWindows(windows);

        Set<String> receiptIds = new HashSet<>();
        Set<Instant> knownWindows = new HashSet<>();
        for (WindowSpec w : windows) knownWindows.add(w.start());
        for (Receipt receipt : receipts) {
            validateReceipt(receipt);
            if (!receiptIds.add(receipt.receiptId())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_RECEIPT_ID");
            }
            if (!knownWindows.contains(
                    windowStart(receipt.eventTime()))) {
                throw new IllegalArgumentException(
                    "UNEXPECTED_EVENT_WINDOW");
            }
        }

        List<WindowSpec> sorted = windows.stream()
            .sorted(Comparator.comparing(WindowSpec::start))
            .toList();
        List<WindowReport> reports = new ArrayList<>();

        for (WindowSpec w : sorted) {
            if (correctionAsOf.isBefore(w.finalizedAt())) {
                throw new IllegalArgumentException(
                    "CORRECTION_BEFORE_INITIAL_FINAL");
            }
            reports.add(evaluateOne(
                "INITIAL", w, w.finalizedAt(), receipts));
        }
        for (WindowSpec w : sorted) {
            reports.add(evaluateOne(
                "CORRECTED", w, correctionAsOf, receipts));
        }
        return List.copyOf(reports);
    }

    public static String percent(BigDecimal fraction) {
        if (fraction == null) return "N/A";
        return fraction.multiply(BigDecimal.valueOf(100))
            .setScale(2, RoundingMode.HALF_UP)
            .toPlainString() + "%";
    }
}
```

### 10.2. Chạy đúng 14 receipts của ví dụ

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Set;

class StreamWindowQualityDemo {
    static final String D = "2026-12-09T";

    static StreamWindowQualityAnalyzer.Receipt receipt(
        String receiptId,
        String eventId,
        String eventTimeUtc,
        String ingestedUtc,
        String amountOrNull,
        String signature
    ) {
        return new StreamWindowQualityAnalyzer.Receipt(
            receiptId, eventId,
            Instant.parse(D + eventTimeUtc + "Z"),
            Instant.parse(D + ingestedUtc + "Z"),
            amountOrNull == null
                ? null : new BigDecimal(amountOrNull),
            "v1", signature);
    }

    public static void main(String[] args) {
        var windows = List.of(
            new StreamWindowQualityAnalyzer.WindowSpec(
                Instant.parse(D + "10:00:00Z"),
                Instant.parse(D + "10:12:00Z"),
                Set.of("e01","e02","e03","e04","e05","e11")),
            new StreamWindowQualityAnalyzer.WindowSpec(
                Instant.parse(D + "10:05:00Z"),
                Instant.parse(D + "10:13:00Z"),
                Set.of("e06","e07","e08","e09","e10","e12"))
        );
        var receipts = List.of(
            receipt("r01","e01","10:00:15","10:00:20","100","sig01"),
            receipt("r02","e02","10:01:05","10:01:08","200","sig02"),
            receipt("r03","e03","10:02:00","10:02:03","-20","sig03"),
            receipt("r04","e04","10:03:30","10:03:32","150","sig04"),
            receipt("r05","e05","10:04:40","10:06:20","120","sig05"),
            receipt("r06","e06","10:05:10","10:05:11","70","sig06"),
            receipt("r07","e07","10:06:10","10:06:12",null,"sig07"),
            receipt("r08","e08","10:07:00","10:07:03","100","sig08"),
            receipt("r09","e09","10:08:00","10:08:02","90","sig09"),
            receipt("r10","e10","10:09:40","10:11:05","50","sig10"),
            receipt("r11","e11","10:02:20","10:13:00","80","sig11"),
            receipt("r12","e12","10:08:30","10:14:00","110","sig12"),
            receipt("r13","e02","10:01:05","10:05:30","200","sig02"),
            receipt("r14","e09","10:08:00","10:12:30","90","sig09")
        );

        var results = StreamWindowQualityAnalyzer.analyze(
            windows,
            receipts,
            Instant.parse(D + "10:15:00Z")
        );

        for (var row : results) {
            System.out.println(
                row.snapshot() + " " + row.windowStart()
                + " expected=" + row.expected()
                + " observed=" + row.observedUnique()
                + " pass=" + row.passed()
                + " fail=" + row.failed()
                + " presence="
                + StreamWindowQualityAnalyzer.percent(
                    row.expectedPresence())
                + " passRate="
                + StreamWindowQualityAnalyzer.percent(
                    row.passAmongEvaluated())
                + " validSum=" + row.validPassAmountSum()
                + " lateAfterFinal=" + row.lateAfterFinal()
                + " gate=" + row.gateDecision());
        }
    }
}
```

### 10.3. Kết quả golden phải khớp PostgreSQL

```text
INITIAL   W0  expected=6 observed=5 pass=4 fail=1
               presence=83.33% passRate=80.00%
               validSum=570 lateAfterFinal=0 gate=HOLD_DQ

INITIAL   W1  expected=6 observed=5 pass=4 fail=1
               presence=83.33% passRate=80.00%
               validSum=310 lateAfterFinal=0 gate=HOLD_DQ

CORRECTED W0  expected=6 observed=6 pass=5 fail=1
               presence=100.00% passRate=83.33%
               validSum=650 lateAfterFinal=1 gate=HOLD_DQ

CORRECTED W1  expected=6 observed=6 pass=5 fail=1
               presence=100.00% passRate=83.33%
               validSum=420 lateAfterFinal=1 gate=HOLD_DQ
```

### 10.4. Điều kiện để triển khai ngoài thực tế

Bộ Java này cố ý **fail fast** nếu event không thuộc một trong các windows đã khai báo hoặc cùng event ID có payload conflict. Production cần giữ **receipt/quarantine record**, trả metric `UNEXPECTED_WINDOW` hoặc `NOT_EVALUATED_CONFLICT` để không đánh mất evidence, thay vì chỉ ném exception rồi bỏ message.

Những phần production phải bổ sung:

- Composite identity `(source,tenant,event_id,source_version)` và rule mapping cho CDC revisions.
- **Raw receipt registry** với transaction/idempotent source offset; không chỉ giữ một list trong RAM.
- **Versioned window state** và durable checkpoint, source partitions/offsets/watermark, phục hồi sau crash.
- Rule result history có `rule_id, rule_version, outcome, reason, evidence, applicability`; bộ ví dụ chỉ có một composite rule.
- Control totals theo currency, source reference và amount semantics; `validPassAmountSum` không phải sổ cái.
- Correction/retraction/outbox với **business idempotency key**, không làm sink nhận lại amount nhiều lần.
- Giám sát empty windows/heartbeat, idle source/watermark lag và source lateness theo SLA.
- Phân quyền raw/evidence nếu event có PII hoặc dữ liệu nhạy cảm.

**Đồng hồ Java:** `windowStart` dùng Unix epoch seconds và `floorDiv` nên xử lý cả timestamp trước epoch và event có fractional seconds tại ranh giới; ví dụ dùng thời gian UTC. Production với calendar/DST business windows cần `ZoneId` và business calendar tương thích, không tự coi mọi ngày có chính xác 24 giờ địa phương.

### 10.5. Golden tests đề xuất

| Thao tác | Kỳ vọng |
|---|---|
| Đảo thứ tự 14 receipts. | Cùng window membership, counts, totals và late classification. |
| Bỏ r13 hoặc r14. | Giảm raw receipt và duplicate surplus, **không** đổi logical DQ metrics. |
| Đổi event_time e06 thành đúng 10:05:00. | e06 vẫn thuộc W1, không rơi về W0. |
| Sửa r13 amount thành 201 nhưng giữ event ID/version. | Reject **identity conflict**, không tự chọn r02 hay r13. |
| Bỏ r11 và giữ expected e11. | CORRECTED W0 vẫn presence 5/6, PASS amount 570. |
| Bỏ r12 và giữ expected e12. | CORRECTED W1 vẫn presence 5/6, PASS amount 310. |
| Đưa r11 đến lúc 10:11:00 trước W0 final 10:12. | INITIAL W0 nhận 6 sự kiện, late-after-final 0. |
| Đổi e07 amount NULL thành 0 từ nguồn có correction hợp lệ. | Composite amount rule chuyển FAIL→PASS trong **re-evaluation version**, không sửa raw cũ. |
| Thêm một expected ID mới chưa có receipt. | Presence giảm; PASS rate among evaluated có thể giữ nguyên. |
| Thêm 100 duplicate receipts của e02. | Không tăng unique observed count/valid sum; tăng transport redelivery. |
| Source không có heartbeat/manifest và cửa sổ rỗng. | `NOT_EVALUATED_NO_SOURCE_EVIDENCE`, không tự cho 100% quality. |

**Giới hạn kiểm thử trong nội dung:** STEP 4 viết ví dụ để người học tự chạy. Vòng QA chuyên môn và test thực thi của hệ thống được thực hiện ở công đoạn tiếp theo, không phải một thay đổi được phép trong worker task này.

## 11. Quality gates: chốt aggregate không đồng nghĩa được phát hành dữ liệu

Trong hệ thống stream thường có hai quyền quyết định khác nhau:

1. **Window finalization:** engine/controller xác định đã tới điểm có thể xuất bản một **phiên bản aggregate** dựa vào watermark, allowed lateness, snapshot và policy.
2. **Business quality certification:** DATA_QUALITY kết luận dữ liệu trong window đáp ứng **quy tắc về completeness, validity, uniqueness, timeliness, consistency, accuracy, criticality và evidence** cho consumer cụ thể.

Một cửa sổ có thể **FINALIZED_WITH_DQ_FAILURE**: số liệu tại mốc ấy được khóa để audit, nhưng không được công bố như dữ liệu hoàn chỉnh/đạt chất lượng.

### 11.1. Một gate policy minh họa

| Điều kiện | Rule/gate | Phản ứng nếu không đạt |
|---|---|---|
| Source/manifest đã đóng đúng window và cutoff | `SOURCE_READY` | `NOT_EVALUATED` nếu chưa qua SLA; incident sau SLA nếu nguồn vắng. |
| Không còn same-ID/version payload conflicts | `IDENTITY_CONFLICT_ZERO` | Block affected events/window; quarantine evidence. |
| Expected ID set đủ theo manifest độc lập | `EXPECTED_PRESENCE_100` | Hold sau cutoff nếu missing; provisional trước cutoff. |
| Không có unexpected IDs ngoài scope | `UNEXPECTED_ZERO` | Quarantine/reconcile; không tự tính là source đã gửi thêm đúng. |
| Required rule coverage đầy đủ | `EVALUATION_COVERAGE` | Hold nếu critical rule còn NOT_EVALUATED/missing result. |
| Critical event FAIL bằng 0 hoặc có exception đúng scope | `CRITICAL_RULES` | Block affected scope, giữ raw FAIL/waiver. |
| Window hợp lệ về thời gian | `LATE_POLICY` | Late-after-final phải xử lý correction/version; có thể incident watermark. |
| Tổng kiểm soát, currency và tham chiếu nhất quán | `CONTROL_TOTAL/CONSISTENCY` | Hold/review khi nguồn reference không đủ hoặc total mismatch. |
| Evidence và reviewer hợp lệ | `AUDIT_ELIGIBILITY` | Không cho CERTIFIED chỉ vì pass rate cao. |

Threshold **100% expected presence** ở đây là minh họa cho một stream tài chính nghiêm ngặt. Dashboard phân tích nội bộ có thể được phép publish provisional với tỷ lệ bao phủ và hạn chế được hiển thị nổi bật; chính sách phải được data owner/data consumer phê duyệt và có version.

### 11.2. Kết luận cho hai snapshot của golden dataset

**INITIAL W0/W1:**

- Cửa sổ đã đủ điều kiện **chốt aggregate** theo watermark/grace đã mô tả.
- Có **5/6 expected IDs** ở mỗi window, nên `EXPECTED_PRESENCE_100` **FAIL**.
- Có **một amount FAIL** mỗi window (e03/e07); với policy amount critical thì `CRITICAL_RULES` **FAIL**.
- Vì vậy `FINALIZED_WITH_DQ_FAILURE/HOLD`, dù event-rule evaluated coverage của những event đã tới là 100%.

**CORRECTED W0/W1:**

- Đã ghi nhận e11/e12 theo correction, expected presence tăng **100%**.
- Amount FAIL e03/e07 **vẫn giữ nguyên**.
- Không vì tổng PASS rate tăng 80%→83,33% mà kết luận mọi event sạch. Nếu consumer cấm mọi critical FAIL, **vẫn HOLD**.

Tại một cơ sở dữ liệu đã đối soát, có thể cho **PASS event subsets** được publish riêng theo source/partition policy, trong khi **whole-window certification** bị giữ. Consumer phải hiểu đây là partial/provisional, không cộng nó như tổng cuối không có giới hạn.

### 11.3. Các trạng thái nên công bố tách biệt

| Thuộc tính | Ví dụ giá trị | Câu hỏi |
|---|---|---|
| `window_lifecycle` | `OPEN, PROVISIONAL, FINALIZED, CORRECTED` | Đang ở giai đoạn event-time/processing nào? |
| `dq_evaluation_status` | `PASS, FAIL, NOT_EVALUATED` | Kiểm tra chất lượng có đủ bằng chứng kết luận? |
| `publish_decision` | `ALLOW, HOLD, BLOCK, CONDITIONAL` | Consumer được phép tiêu thụ phạm vi nào? |
| `manifest_presence` | `5/6` hay `6/6` | Nguồn đã cung cấp đủ expected IDs chưa? |
| `event_rule_coverage` | `5/5` hay `6/6` | Các event đã tới có đủ rule outcome chưa? |
| `revision` | `1, 2, ...` | Bản publish nào là original/correction? |

Không lưu một cột `status='SUCCESS'` chung cho “Kafka worker chạy xong”, “window finalized” và “mọi quality gates PASS”. Ba điều này khác nhau.

### 11.4. Critical rule và lỗi nghiêm trọng số lượng nhỏ

Một window có `99,9% PASS` vẫn có thể chứa một giao dịch sai tài khoản nhận tiền hoặc sai amount lớn. Trọng số hay tỷ lệ tổng không được thay thế rule bắt buộc. Ngược lại, một sự kiện đến muộn nhưng amount đúng không được dùng làm bằng chứng amount validity FAIL. **Severity theo từng rule và consumer impact** phải là một trục quyết định độc lập với tỷ lệ PASS.

## 12. Giám sát stream theo thời gian: không chỉ vẽ biểu đồ FAIL rate

### 12.1. Các metric cần hiển thị đồng thời

| Nhóm metric | Định nghĩa / đơn vị | Hạn chế |
|---|---|---|
| **Source liveness** | Heartbeat age / last received source watermark. | Heartbeat không tự chứng minh các expected events đã tới. |
| **Watermark lag** | `processing_now − watermark_event_time`, có giải thích clock policy. | So hai đồng hồ có clock skew; watermark là estimate. |
| **Event-time window completeness** | Matched expected IDs / expected IDs. | Chỉ có ý nghĩa nếu manifest/sequence đáng tin. |
| **Observed event throughput** | Unique logical events / event-time hoặc ingest-time interval. | Nêu rõ timestamp lựa chọn; không trộn counts. |
| **Receipt redelivery** | Verified duplicate receipts / raw receipts. | Conflict không được coi verified duplicate. |
| **Rule pass rate** | PASS / (PASS + FAIL) per rule/window. | Cần evaluation coverage và min sample. |
| **Rule evaluation coverage** | Evaluated / applicable observed events. | Không thay expected source presence. |
| **Critical FAIL** | Số logical events có FAIL severity critical. | Có thể chặn kể cả tỷ lệ nhỏ. |
| **Arrival-delay p95/p99** | Percentiles của `ingested_at - event_time`. | Cỡ mẫu nhỏ/clock skew; không đồng nghĩa processing lag. |
| **Processing delay** | `processed_at - ingested_at`. | Queue congestion và evaluator lag. |
| **Late-after-final** | Logical events đến sau bản initial final / observed cohort. | Ghi snapshot/revision, không dùng raw receipt count. |
| **Correction backlog** | Late events/affected windows chưa re-evaluate. | Queue rỗng có thể do DLQ, không tự là recovered. |
| **Window revision count** | Bản correction/retraction theo stable window ID. | Không cộng revision như nhiều windows độc lập. |
| **Control total delta** | Actual vs authoritative expected total theo currency/semantics. | Không chứng minh record-level accuracy tuyệt đối. |
| **Source/segment mix** | Tỷ trọng event theo source/channel/tenant. | Mix shift có thể làm pooled rate đổi dù nhóm ổn định. |

### 12.2. Khi không có event, không được chỉ báo “0 lỗi”

Giả sử cửa sổ W2 **10:10–10:15** không có receipt nào. Có ít nhất ba giải thích:

1. Đây là khoảng **không có giao dịch hợp lệ** theo lịch source — có expected-empty evidence.
2. Producer hoặc broker **ngừng gửi** — source liveness/presence FAIL sau SLA.
3. Event đang bị **kẹt upstream** hoặc watermark chưa tới — chưa có căn cứ kết luận final completeness.

Dashboard chỉ `COUNT(FAIL)=0` không phân biệt được các trường hợp. Cần **window grid dựa trên lịch/hợp đồng**, heartbeat, expected partition/source presence và trạng thái `IN_PROGRESS/EXPECTED_EMPTY/MISSING_AFTER_SLA`.

### 12.3. Một cửa sổ có ít event dễ dao động mạnh

Nếu chỉ có hai event đã đánh giá, PASS rate đổi từ `1/2=50%` sang `2/2=100%` chỉ vì một event khác. Khi phát hiện bất thường:

- Báo count và denominator, không chỉ phần trăm.
- Dùng `min_sample_n` hoặc gộp nhiều cửa sổ theo policy nhưng giữ event-time scope.
- Xem seasonality, source mix, ngày trong tuần, traffic campaign và reference data freshness.
- Cảnh báo critical FAIL độc lập với sample size; một sự kiện nguy hiểm không được bỏ qua vì `n<min_sample`.
- Nếu áp statistical monitoring, công bố phương pháp/baseline và giới hạn tin cậy; đừng gọi biến động phần trăm nhỏ là concept drift mà không có bằng chứng.

### 12.4. Idle source/partition phải được quan sát riêng

Một stream operator có thể nhận watermark từ nhiều Kafka partitions. Nếu partition A tiếp tục tiến nhưng B im lặng:

- Watermark global bị B giữ lại nếu không có idle detection.
- Đánh dấu B idle có thể giúp global watermark tiến, nhưng **không đảm bảo B đã giao đủ expected data**.
- Source-level manifest, sequence/offset range và heartbeat phải xác định xem B đã hoàn tất hay đang lỗi.
- Khi B hoạt động lại và gửi event time cũ, có thể xuất hiện **late-after-final** cần correction, không coi toàn bộ dữ liệu cũ là vô nghĩa.

Giữ metric `partition_idle_duration`, `last_source_heartbeat`, `last_offset` và `watermark_per_partition`; không dùng một watermark global duy nhất để giải thích mọi nguồn.

### 12.5. Backpressure và retry storm làm ảnh hưởng đến DQ

Khi consumer chậm:

- `ingestion→processing lag` tăng; event có thể tới source đúng SLA nhưng được xử lý muộn.
- Broker redelivery tạo nhiều physical receipts; nếu dedupe lỗi, count/window totals tăng giả.
- Late events sau finalization tăng; nếu finalization policy quá gấp, correction backlog lớn.
- Retry dependency outage có thể làm rule reference `NOT_EVALUATED` nhưng không chứng minh dữ liệu sai.

Giám sát **độ trễ từng giai đoạn** và source/consumer liveness, không tự gán mọi lỗi pipeline là lỗi payload.

## 13. Evidence, replay và runbook khi cửa sổ không đạt

### 13.1. Schema audit tối thiểu

```text
run_id / source_system / tenant_id / event_type / currency
window_start / window_end / window_type / timezone
event_time_policy_version / source_event_version
manifest_id / manifest_version / expected_event_ids_ref
source_watermark / watermark_at_close / allowed_lateness
first_finalized_at / snapshot_as_of / input_offsets
observed_receipt_n / canonical_logical_n / expected_n
matched_n / unexpected_n / missing_n
pass_n / fail_n / not_evaluated_n / not_applicable_n
late_within_grace_n / late_after_final_n
valid_amount_sum / authoritative_amount_sum / currency
rule_ids / rule_versions / rule_outcomes
failure_reason_codes / evidence_refs / critical_fail_count
window_revision / parent_publication_id / correction_reason
source_snapshot_id / reference_snapshot_id
publish_decision / gate_reasons / owner / reviewer
published_at / downstream_correction_ref
```

**Không đưa raw PII vào dashboard công khai** chỉ để chứng minh FAIL. Dùng evidence refs, secure store, access policy, checksum và retention; chỉ người có quyền mới mở được record-level examples.

### 13.2. Runbook khi event FAIL tăng đột ngột

1. Xác định **rule ID/version**, window type, cutoff, source/tenant/event type và sample denominator.
2. Kiểm tra có **mất source/manifest** hay chưa; không đọc 100% PASS từ một nguồn gần như không gửi gì.
3. Tách FAIL deterministic (negative amount, missing mandatory ID), NOT_EVALUATED (ledger unavailable), schema mismatch, identity conflict và security violations.
4. Giữ failing events trong quarantine cùng reason/evidence; không cố retry cùng payload không đổi để làm đẹp score.
5. Đối chiếu source release, schema version, catalog/ledger watermark, CDC changes và source mix.
6. Xác định phạm vi ảnh hưởng; quyết định hold event/window/partition hoặc cho phép partial publish có cảnh báo.
7. Sau correction được phê duyệt, đánh giá lại cùng source/rule và phát **revision mới**, giữ prior outcome.

### 13.3. Runbook khi late-after-final tăng

1. Xem timeline **event_time → ingested_at → processed_at → published_at**.
2. Kiểm tra source clock skew, event-time timestamps và partition idle/watermark advancement.
3. So với **allowed lateness**, window end, source SLA, source heartbeat và operator watermark-at-close.
4. Phân loại: producer phát muộn, network/backpressure, consumer retry, schema parser chậm hay watermark quá lạc quan.
5. Ghi late side output/quarantine có event ID/version, window ID, source and original publication revision.
6. Quyết định correction: upsert, retract+emit, controlled backfill hoặc reject theo hợp đồng; kiểm tra idempotent downstream.
7. Kiểm tra bản corrected và original có cùng rule/model semantics; nếu đổi policy, ghi **re-evaluation reason** khác với chỉ “event đến muộn”.
8. Đo backlog và thời gian hoàn tất correction; không đóng incident chỉ vì hàng đợi live đã rỗng.

### 13.4. Runbook khi cửa sổ rỗng hoặc watermark đứng yên

1. Xác minh source có lịch phát event hay expected-empty marker hợp lệ.
2. Kiểm tra source topic/partition, offsets, CDC/connector status, auth và rate limit.
3. Kiểm tra idle detection và per-partition watermark, tránh một partition giữ global watermark.
4. Xác minh engine đã ghi durable receipt nhưng chưa process, hay chưa nhận raw.
5. Nếu source kỳ vọng event và SLA đã quá, mở **SOURCE_PRESENCE_FAIL**, không tạo event giả để bù count.
6. Tách hướng remediation: sửa producer, retry connector, restore checkpoint, backfill, hoặc chấp nhận expected-empty theo approval.

### 13.5. Reproduce và re-evaluate không giống nhau

**Reproduce:** chọn đúng offsets, raw receipt history, source version, event_time rule, reference snapshot, watermark/cutoff, allowed lateness, rule version và idempotency policy **đã được dùng lúc ban đầu**. Kết quả phải khớp snapshot INITIAL.

**Re-evaluate:** nhận e11/e12 hoặc source correction mới, giải quyết rule FAIL, thay đổi manifest/rule, hay backfill. Tạo **window revision/new run**, ghi before/after và lý do, và thông báo consumer nếu đã sử dụng dữ liệu provisional.

Ví dụ:

```text
W0 revision 1:
  observed=5, PASS=4, FAIL=1,
  expected_presence=5/6, valid_PASS_sum=570

W0 revision 2:
  observed=6, PASS=5, FAIL=1,
  expected_presence=6/6, valid_PASS_sum=650

delta:
  +1 unique event (e11), +1 PASS,
  +80 valid_PASS_sum, 0 changes to old FAIL e03
```

Không xóa revision 1, không cộng 570 + 650 thành doanh thu và không tuyên bố FAIL e03 đã được sửa chỉ vì có thêm e11.

## 14. Bài thực hành

Các bài tập sử dụng golden dataset `r01–r14`, 12 logical events, hai cửa sổ W0/W1 và manifest ở mục 4. Mọi timestamps là UTC. Các câu hỏi thay đổi dữ liệu là **kịch bản độc lập** nếu không nói khác; người học cần ghi rõ **population, window semantics, cutoff, numerator/denominator và revision**.

### Bài 1 — Event time và phân loại đến muộn

1. Vì sao e05 có event time 10:04:40 thuộc W0 dù được ingest lúc 10:06:20?
2. Vì sao e06 có event time 10:05:10 thuộc W1? Nếu event time **đúng 10:05:00** thì thuộc cửa sổ nào?
3. Phân loại e05, e10, e11 và e12 thành **late relative to window end but before final** hay **late-after-final**.
4. Tính `ingested_at − event_time` cho e05, e10, e11 và e12 theo phút/giây.
5. Giải thích vì sao allowed lateness 3 phút **không** có nghĩa mọi cửa sổ luôn chốt đúng 3 phút sau `window_end` trên wall-clock.
6. Một source gửi event_time tương lai xa hơn processing time. Có thể tự tăng watermark theo timestamp này không?
7. Vì sao processing-time window có thể cho kết quả khác event-time window khi replay cùng raw receipts?
8. Một event đúng tại `10:10:00` sẽ thuộc W1 hay W2?

### Bài 2 — Tính đúng metric tại snapshot INITIAL

1. Đếm expected IDs, distinct events đến trước initial cutoff, PASS/FAIL theo từng window.
2. Tính PASS rate trong phần evaluated và expected presence của W0/W1.
3. Đếm raw receipts trong initial snapshot mỗi window và duplicate receipt surplus.
4. Tính `validPassAmountSum` theo cửa sổ và toàn bộ INITIAL.
5. e11/e12 chưa có receipt trước final. Có được ghi chúng là **FAIL_MISSING_AMOUNT** không?
6. Nếu người quản lý chỉ nhìn **80% PASS**, thông tin nào bị che?
7. Vì sao `rule_evaluation_coverage_on_observed=100%` không đủ để nói toàn nguồn đã đầy đủ?

### Bài 3 — Tính sau correction và không cộng trùng phiên bản

1. Tính unique events, PASS/FAIL, expected presence và valid PASS sum ở W0/W1 sau correction.
2. Tính delta số event và delta sum của mỗi window so với INITIAL.
3. Tính PASS rate chung và expected presence chung sau correction.
4. Tính late-after-final count/rate trên **12 logical events**, không tính hai redeliveries.
5. Tính số **unique events** có ingest time sau `window_end`; tỷ lệ trên 12 logical events?
6. Nếu sink lưu cả revision 1 và revision 2 rồi `SUM(valid_amount_sum)` không lọc revision, tổng bị sai thế nào?
7. Vì sao quality gate vẫn HOLD sau correction mặc dù expected presence đã 100%?

### Bài 4 — Watermark, nguồn idle và cửa sổ rỗng

1. W0 có `end=10:05` và grace=3 phút event time. Ngưỡng watermark để được xem xét final là khoảng nào?
2. Nếu wall-clock đã 10:12 mà watermark chỉ 10:07, đã có đủ điều kiện để finalize W0 theo policy chưa?
3. Một input Kafka partition B không gửi dữ liệu. Có nên tự kết luận B không có event cần nhận và cho watermark global tiến không?
4. Nếu B được đánh dấu idle, rồi gửi một event W0 sau khi W0 đã final, cần xử lý ra sao?
5. Một window rỗng nhưng manifest báo expected=10. Các metric và trạng thái nên là gì?
6. Một window rỗng, không có manifest và không heartbeat. Có đủ cơ sở để đánh source completeness PASS không?
7. Khi một event đến sau watermark nhưng **trước** finalization, phải dựa vào quy ước allowed-lateness/window lifecycle nào để xác định đường xử lý?

### Bài 5 — PostgreSQL và thay đổi data

1. Chạy truy vấn `date_bin` tự chứa ở mục 8, xác minh bốn hàng và các số **5/6, 4/5, 570/310, 650/420**.
2. Bỏ r13 khỏi dữ liệu. Metric nào đổi và metric nào không đổi?
3. Đổi r13 thành e02/amount201 với cùng event ID/source version; truy vấn preflight báo gì?
4. Đưa `r11/ingested_at` thành 10:11:00 trước W0 final. Bảng INITIAL W0 đổi thế nào?
5. Thêm một event e99 event time 10:02:30, received 10:03:00, amount 30, không có trong manifest. Vì sao W0 **observed_unique=expected_count** có thể đúng nhưng gate vẫn FAIL?
6. Nếu thay `date_bin(event_time)` bằng `date_bin(ingested_at)`, e05 và e10 bị chuyển sang những cửa sổ nào?
7. Thay expected→observed `LEFT JOIN` bằng `INNER JOIN` thì sự kiện nào biến mất trong snapshot INITIAL và mẫu số nào bị sai?
8. Tại sao không được dùng `COUNT(DISTINCT event_id)` để che payload conflict khi cùng source ID/version có amount khác nhau?

### Bài 6 — Java 17, idempotency và correctness

1. Chạy `StreamWindowQualityDemo` và đối chiếu kết quả với PostgreSQL.
2. Đảo thứ tự receipts, thêm nhiều bản sao e02 có cùng signature/version: counts theo logical event có thay đổi không?
3. Sửa r13 amount, giữ source version; Java phải xử lý conflict như thế nào?
4. Nếu e07 có amount null, Java tính FAIL hay NOT_EVALUATED? Nó có tương ứng rule composite đã định nghĩa không?
5. Nếu một rule phụ thuộc ledger chưa sẵn, có được tái sử dụng logic e07-null để kết luận ledger FAIL không?
6. Nếu source gửi correction e07 amount=0, cần những bước/revision nào trước khi báo PASS?
7. Nếu event IDs chỉ unique theo tenant, điều gì xảy ra khi sử dụng map khóa `event_id` trần trên nhiều tenants?
8. Vì sao lease/checkpoint và idempotent sink quan trọng khi broker gửi lại r13 sau crash?

### Bài 7 — Quality gate và phân đoạn nguồn

1. Với golden dataset, window lifecycle và DQ status có giống nhau không? Nêu kết luận INITIAL và CORRECTED.
2. Nếu consumer cho phép phát hành **chỉ các sự kiện PASS**, có thể xuất bản những records nào và phải nêu giới hạn gì?
3. Một cửa sổ có 1.000 PASS và 1 FAIL critical. Điểm cao có tự cho phép chứng nhận toàn bộ không?
4. Tại một source mới, sau source release observed traffic giảm 80% nhưng FAIL count cũng giảm. Vì sao đây có thể là dấu hiệu **thiếu nguồn**?
5. Vì sao cần cùng rule version và segment/source mix khi so PASS rate qua thời gian?
6. Một window có reference data chưa sẵn, nhưng mọi event amount đều hợp lệ. Có được báo consistency=PASS không?
7. Một reviewer phê duyệt tạm một FAIL. Nên ghi waiver ra sao và có được xóa event FAIL gốc không?

### Bài 8 — Thiết kế dashboard có thể kiểm toán

1. Lập bảng summary tối thiểu cho W0/W1 gồm `expected, observed_unique, pass, fail, presence, pass_rate, late_after_final, revision, gate_status`.
2. Nêu các metrics riêng cho **source liveness, watermark progress, processing lag, event FAIL, late correction backlog và downstream publication**.
3. Nếu bảng results chỉ giữ latest state, cần bổ sung storage/cơ chế gì để reproduce snapshot INITIAL?
4. Nếu một corrected output được sink nhận hai lần, làm sao tránh cộng sum hai lần?
5. Với nghiệp vụ nhạy cảm, evidence nên được liên kết thế nào mà không lộ raw PII ra dashboard?
6. Đề xuất quy trình incident khi cửa sổ W1 đã chốt nhưng xuất hiện e12; ai phê duyệt correction và consumer được thông báo thế nào?
7. Viết một thông báo hai câu cho nhà quản lý, phân biệt **kết quả đã kiểm tra**, **độ đầy đủ nguồn** và **các lỗi còn tồn tại**.

### Bài 9 — Trường hợp không có expected manifest

Một stream click events không có danh sách ID kỳ vọng, chỉ có heartbeat, broker offsets và lịch sử số lượng events theo cửa sổ. Hãy trả lời:

1. Có thể công bố `100% expected presence` được không? Vì sao?
2. Có thể đo những metric DQ nào một cách có cơ sở?
3. Một cửa sổ có event count giảm 50% so baseline nhưng source heartbeat vẫn bình thường. Có thể kết luận mất đúng 50% event không?
4. Nếu số broker messages tăng gấp đôi do redelivery, raw throughput và logical throughput khác nhau thế nào?
5. Có thể thiết kế bổ sung source sequence/manifest để tăng khả năng xác minh completeness ra sao?
6. Khi dùng một drift/throughput model để cảnh báo, phải ghi những điều kiện seasonality, confidence/min sample và source mix nào?

## 15. Đáp án và lời giải đối chiếu

### 15.1. Bài 1 — Event time và ba kiểu “muộn”

**W0** có event-time interval `[10:00,10:05)`; e05 lúc **10:04:40** thuộc W0 dù nhận lúc **10:06:20**. Đây là event đến sau `window_end` nhưng trước W0 final **10:12**, nên được tính trong snapshot đầu. e06 lúc **10:05:10** và mọi event lúc **đúng 10:05:00** thuộc **W1** vì boundary cuối W0 là **exclusive**. Tương tự event tại **10:10:00** thuộc **W2**, không thuộc W1.

| Event | Arrival delay | Phân loại theo window |
|---|---|---|
| e05 | **1 phút 40 giây** | W0, sau end nhưng **trước final**. |
| e10 | **1 phút 25 giây** | W1, sau end nhưng **trước final**. |
| e11 | **10 phút 40 giây** | W0, **sau final**. |
| e12 | **5 phút 30 giây** | W1, **sau final**. |

Allowed lateness 3 phút là **khoảng event-time tolerance so với watermark/logic của engine**, không là timer wall-clock buộc mọi cửa sổ đóng đúng `window_end + 3 phút thực`. Wall-clock finalization phụ thuộc watermark progress và controller. Timestamp tương lai bất thường cần `DQ-TIME-DOMAIN`/clock skew gate; không tự dùng nó đẩy watermark hoặc đẩy sự kiện sang partition không hợp lệ. Processing-time grouping có thể khác khi worker chậm, restart hay replay, nên không phải thay thế tương đương event-time grouping.

### 15.2. Bài 2 — INITIAL snapshots

| Window | Expected | Observed unique | PASS | FAIL | Pass rate | Presence | PASS amount |
|---|---:|---:|---:|---:|---:|---:|---:|
| W0 | 6 | 5 | 4 | 1 | **80,00%** | **83,33%** | **570** |
| W1 | 6 | 5 | 4 | 1 | **80,00%** | **83,33%** | **310** |
| **Tổng** | **12** | **10** | **8** | **2** | **80,00%** | **83,33%** | **880** |

INITIAL W0 có **6 physical receipts**: r01–r05 và r13 (duplicate e02). INITIAL W1 có **6 physical receipts**: r06–r10 và r14 (duplicate e09). Vì mỗi window có 5 unique events, mỗi window có **1 verified redelivery surplus**.

e11/e12 chưa tới trước cutoff **không** phải `FAIL_MISSING_AMOUNT`; đó là missing source events làm expected presence còn 5/6. Chỉ e03 (amount âm) và e07 (amount null) có **event-level FAIL**. Người quản lý chỉ xem “80% PASS” sẽ không thấy **mỗi cửa sổ còn thiếu 1/6 expected IDs**, lệch timeliness, duplicate transport và tình trạng published snapshot. Rule evaluation coverage **trên observed** có thể 5/5=100% nhưng expected presence chỉ 5/6=83,33%.

### 15.3. Bài 3 — CORRECTED snapshots

| Window | Observed unique | PASS | FAIL | Pass rate | Presence | PASS amount |
|---|---:|---:|---:|---:|---:|---:|
| W0 | **6** | **5** | 1 | **83,33%** | **100%** | **650** |
| W1 | **6** | **5** | 1 | **83,33%** | **100%** | **420** |
| **Tổng** | **12** | **10** | **2** | **83,33%** | **100%** | **1.070** |

Delta INITIAL→CORRECTED: W0 **+1 unique event, +1 PASS, +80 amount**, W1 **+1 unique event, +1 PASS, +110 amount**. Đã nhận đủ 12/12 expected IDs, nhưng **e03 và e07 vẫn FAIL**. Hai event e11/e12 đến sau final nên:

\[
\mathrm{LateAfterFinalRate}=2/12\approx16{,}67\%.
\]

Bốn unique events có **first ingested_at sau window_end**: e05, e10, e11, e12 ⇒ `4/12≈33,33%`. Hai redelivery receipts nhận sau window end **không** tạo thêm logical event.

Nếu sink giữ revision 1 và 2 như hai khoản cộng độc lập:

```text
Wrong sum across revisions = 570 + 650 + 310 + 420 = 1950
Correct latest-revision total = 650 + 420 = 1070
Overcount = 880
```

Đúng là **chọn revision cuối theo stable window key hoặc áp retract/delta semantics đã duyệt**. Gate vẫn HOLD nếu amount FAIL là critical trong policy, cho dù completeness đã 100%.

### 15.4. Bài 4 — Watermark và source idle

W0 `window_end=10:05`, grace 3 phút ⇒ event-time watermark phải đạt ngưỡng đóng **10:08** theo policy của ví dụ. Nếu wall-clock đã 10:12 nhưng watermark mới 10:07, điều kiện event-time **chưa đạt**. Không tự final chỉ vì timer wall-clock chạy đủ một khoảng.

Partition B im lặng có thể do **ít traffic hoặc lỗi nguồn/connector**. Idle detection cho phép watermark operator tiến theo policy, nhưng **không** tự chứng minh B đã gửi đủ event. Khi B trở lại, event có timestamp cũ có thể vào **late-after-final**; cần side output/correction, audit và SLA điều tra.

Với window rỗng nhưng expected=10 sau SLA:

```text
observed_unique=0
expected=10
expected_presence=0/10=0%
pass_among_evaluated=N/A
source_presence=FAIL after deadline (nếu manifest đáng tin)
```

Nếu không manifest và không heartbeat, trạng thái nên **NOT_EVALUATED_NO_SOURCE_EVIDENCE**. Nếu event đến sau watermark nhưng trước finalization, cần kiểm tra **allowed lateness, watermark boundary semantics và window state của engine cụ thể**; không dùng quy tắc “mọi event sau watermark đều bị vứt” hoặc “mọi event trước wall-clock cutoff đều hợp lệ” một cách máy móc.

### 15.5. Bài 5 — SQL

Truy vấn mục 8 trả đúng bốn hàng INITIAL/CORRECTED × W0/W1 và các giá trị ở mục 8.2. Bỏ r13:

- INITIAL W0 raw receipts từ **6 xuống 5**, duplicate surplus từ **1 xuống 0**.
- CORRECTED W0 raw receipts từ **7 xuống 6**, duplicate surplus từ **1 xuống 0**.
- `observed_unique`, PASS/FAIL, presence và PASS amount **không đổi**.

Sửa r13 amount=201 nhưng giữ e02/v1 tạo **payload identity conflict**. `payload_variants(e02)>1`; không chọn một trong hai theo thứ tự đến, và không được chứng nhận window khi conflict chưa được giải quyết.

Đưa r11 đến **10:11:00**:

```text
INITIAL W0: expected=6, observed=6,
PASS=5, FAIL=1, presence=100%,
passRate=5/6=83.33%, validPassSum=650,
lateAfterFinal=0
```

Thêm e99 tại 10:02:30, nhận 10:03, amount 30:

```text
INITIAL W0:
  expected=6
  observed_unique=6 (bằng expected về count)
  matched_expected=5
  missing_expected=1 (e11)
  unexpected=1 (e99)
  PASS=5, FAIL=1, validPassSum=600
  expected_presence=5/6=83.33%
  gate=HOLD_DQ
```

Đây là trường hợp **count bằng nhau nhưng tập ID khác**. Nếu gán cửa sổ bằng `ingested_at`, e05 bị đưa sang **W1**, e10 bị đưa sang **W2 (10:10–10:15)** thay vì cửa sổ event-time đúng. `INNER JOIN` expected/results làm e11/e12 mất khỏi snapshot INITIAL; coverage dễ bị nhầm thành 100% nếu mẫu số lấy từ dòng đã JOIN. `COUNT(DISTINCT event_id)` che các receipt có payload mâu thuẫn cùng ID/version, nên cần preflight/identity evidence.

### 15.6. Bài 6 — Java 17 và idempotency

Java trả INITIAL W0/W1: observed=5, PASS=4, FAIL=1, presence=83,33%, PASS sums 570/310; CORRECTED: observed=6, PASS=5, FAIL=1, presence=100%, sums650/420. Đảo thứ tự input hoặc thêm verified identical receipts **không** làm thay đổi logical counts/sums, chỉ làm tăng raw receipts và redelivery surplus.

Sửa r13 thành amount201 cùng e02/v1 làm cùng identity có hai payload khác nhau; Java từ chối `NOT_EVALUATED_IDENTITY_CONFLICT`. Trong ví dụ composite required amount rule, e07 có amount NULL ⇒ **FAIL_MISSING_AMOUNT**. Một ledger chưa đủ reference không chứng minh mismatch: rule ledger **NOT_EVALUATED**, không gán FAIL validity của amount.

Nếu source gửi correction e07/v2 amount0:

1. Lưu raw/v1 và FAIL gốc.
2. Xác minh source correction/version và business semantics.
3. Áp policy chọn selected semantic event version, không coi v2 là retry của v1.
4. Re-evaluate rule và window, phát revision mới qua outbox/retraction/upsert.
5. Kiểm tra downstream đã idempotent và có consumer correction contract.

Trong training amount0 có thể đạt required/valid rule, nhưng production cần kiểm tra business domain và nguồn có thẩm quyền. Map theo `event_id` trần có thể gộp hai tenant; thêm source/tenant/version đúng scope. Sau crash, broker phát lại r13 mà không idempotency sẽ làm window count/sum tăng giả; cần durable inbox/state/checkpoint/outbox và consumer idempotency.

### 15.7. Bài 7 — Gate và nguồn

**INITIAL:** lifecycle đã FINALIZED theo mốc controller nhưng DQ **HOLD** vì thiếu expected e11/e12 và có hai event FAIL. **CORRECTED:** có đủ expected IDs nhưng **vẫn HOLD** nếu policy cấm amount FAIL critical. Lifecycle và certification là hai trạng thái khác nhau.

Nếu được phép phát hành **partial PASS events**, trước correction:

```text
W0: e01, e02, e04, e05
W1: e06, e08, e09, e10
```

Sau correction có thể bổ sung e11/e12 **sau review và với revision phù hợp**. Phải công bố rằng đây **không phải toàn bộ nguồn/window**, và e03/e07 vẫn quarantine/FAIL. Một critical FAIL trong 1.001 events có thể đủ BLOCK dù tỷ lệ PASS gần 100%. FAIL count giảm khi source throughput giảm có thể chỉ phản ánh **ít dữ liệu đến để kiểm tra**; cần source liveness/expected presence.

So sánh các cửa sổ cần **cùng rule semantics/version, denominator, cutoff và source mix** để tránh nhầm phân bố thay đổi với cải thiện chất lượng. Amount PASS không đồng nghĩa ledger consistency PASS khi reference chưa sẵn. Waiver phải có `waiver_id,scope,approved_by,valid_from/valid_to,reason,evidence` và vẫn giữ FAIL gốc.

### 15.8. Bài 8 — Dashboard và audit

Một summary đạt yêu cầu có:

| Window/revision | Expected | Observed unique | PASS | FAIL | Presence | PASS rate | Late after final | Gate |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| W0/1 | 6 | 5 | 4 | 1 | 83,33% | 80,00% | 0 đã biết | HOLD |
| W1/1 | 6 | 5 | 4 | 1 | 83,33% | 80,00% | 0 đã biết | HOLD |
| W0/2 | 6 | 6 | 5 | 1 | 100% | 83,33% | 1 | HOLD |
| W1/2 | 6 | 6 | 5 | 1 | 100% | 83,33% | 1 | HOLD |

Dashboard cũng cần source heartbeat/sequence progress, per-partition watermark lag, event/processing/publish latency, critical fail reason counts, correction backlog, current revision và consumer publish status. Để reproduce INITIAL sau khi CORRECTED, phải có **append-only receipt/final-rule history, source offsets/snapshots và historical window publication**; current latest table đơn lẻ không đủ.

Sink tránh nhận corrected output hai lần bằng **unique stable window ID + revision**, inbox/outbox idempotency và upsert/retract semantics. Raw PII nằm ở secure evidence store có ACL/retention; dashboard chỉ hiển thị reason summary, counts và opaque evidence refs.

Khi W1 đã final nhưng e12 đến, operator xác minh source/version và arrival evidence, reviewer/data owner theo policy phê duyệt correction, tạo **W1 revision 2**, tính lại gate, giữ revision1 và thông báo consumer về upsert/retract/backfill.

Thông báo gợi ý:

> “Ở lần công bố đầu, mỗi cửa sổ 5 phút đã đánh giá 5/6 sự kiện kỳ vọng: tỷ lệ PASS trong phần đã kiểm tra là 80%, còn nguồn mới đạt 83,33% expected presence. Sau khi nhận hai sự kiện đến sau finalization, coverage tăng lên 100% và tỷ lệ PASS lên 83,33%, nhưng hai lỗi amount e03/e07 vẫn tồn tại; các cửa sổ chưa đủ điều kiện chứng nhận theo gate hiện tại.”

### 15.9. Bài 9 — Không có manifest

Không thể khẳng định `100% expected presence` nếu source không cung cấp expected event IDs/count hoặc một contract sequence hoàn tất có thẩm quyền. Các metrics vẫn có cơ sở gồm:

- PASS/FAIL/NOT_EVALUATED trên **các event đã nhận và rule đã áp dụng**, kèm denominator.
- Unique event count sau dedupe, conflict count, verified transport redelivery.
- Arrival/processing delays, late-after-final counts và correction backlog.
- Source heartbeat/offset/watermark progress và liveness.
- Throughput/drift **so với baseline thống kê** có cảnh báo uncertainty, không gọi là exact missing count.

Traffic giảm 50% khi heartbeat vẫn hoạt động có thể do nhu cầu thực giảm, giờ trong ngày, ngày nghỉ, chuyển channel hoặc mất một phần nguồn; **không** chứng minh thiếu đúng 50% sự kiện. Broker messages tăng gấp đôi do retry cũng không chứng minh logical business throughput tăng.

Để có completeness evidence mạnh hơn, producer có thể cung cấp **monotonic sequence per partition**, signed manifest counts/ID ranges, explicit end-of-window marker, transactional CDC source offsets và heartbeat có semantics rõ. Một mô hình cảnh báo thống kê phải nêu baseline seasonality, source mix, min sample, false-positive/false-negative và cách xử lý những window rỗng.

## 16. Checklist kiểm tra chất lượng theo sự kiện và theo cửa sổ

### 16.1. Định nghĩa input và thời gian

1. **Chốt grain:** logical source event/version khác physical broker receipt và rule evaluation attempt.
2. **Event identity có scope:** source, tenant, event ID, source event version, schema/correction semantics.
3. **Không dựa vào receipt ID để dedupe business event:** broker redelivery có thể mang receipt ID mới.
4. **Chốt event time:** ý nghĩa nghiệp vụ, timestamp format, UTC/timezone và kiểm tra clock skew.
5. **Chốt window type:** tumbling, hopping, sliding hay session, kích thước và ranh giới nửa kín nửa hở.
6. **Không dùng ingest/processing time thay event time** khi người tiêu thụ yêu cầu window nghiệp vụ.
7. **Có lifecycle/cutoff:** watermark, grace/allowed lateness, source idle policy, thời gian finalization và revision.
8. **Không coi watermark là nguồn bảo đảm completeness tuyệt đối:** đối chiếu manifest/sequence khi có yêu cầu exact source coverage.

### 16.2. Kiểm tra từng event

9. **Preflight schema/envelope:** event ID, source, version, currency, event type, event time và payload format.
10. **Dedupe có bằng chứng:** cùng identity/version/payload mới là verified redelivery; conflict phải quarantine.
11. **Tách rule outcomes:** PASS, FAIL, NOT_EVALUATED, NOT_APPLICABLE, missing final result.
12. **Có reason/evidence:** dữ liệu FAIL phải có rule version, nguyên nhân và raw/snapshot refs theo quyền truy cập.
13. **Không tự sửa giá trị để đạt:** không `ABS(-20)` hay `COALESCE(NULL,0)` nếu chưa có correction được xác nhận.
14. **Tách validity khỏi timeliness:** event đến muộn có thể amount PASS, nhưng vẫn FAIL arrival SLA.
15. **Lỗi phụ thuộc không phải dữ liệu sai:** ledger/reference chưa có thì rule phụ thuộc NOT_EVALUATED.

### 16.3. Kiểm tra theo window và population

16. **Đếm ở đúng grain:** physical receipts, canonical events, expected IDs, evaluated events và published effects.
17. **Có expected evidence:** nếu không có source manifest/sequence thì expected presence là N/A, không tự 100%.
18. **Không bỏ window rỗng:** dùng time grid/heartbeat/source schedule và kiểm tra expected-empty rõ ràng.
19. **So key-set hai chiều:** missing và unexpected ID không được bù nhau trong count tổng.
20. **Công bố cả PASS rate và coverage:** rule evaluation coverage khác source expected presence.
21. **Giữ riêng late-within-grace và late-after-final:** không đếm raw retry thành logical late event.
22. **Kiểm soát control totals:** numeric/decimal, cùng currency, sign, event type, grain và nguồn tham chiếu.
23. **Không cộng overlapping windows hoặc revisions:** giữ key và update/retraction semantics đúng.
24. **Công bố cỡ mẫu và phân nhóm:** source/tenant/channel mix, min sample, seasonality và confidence/limitations.

### 16.4. Vận hành, quality gate và bảo mật

25. **Window finalized không mặc nhiên certified:** rule/gate quality có kết luận và publish status riêng.
26. **Critical FAIL có quyền chặn độc lập:** không để PASS rate cao làm mờ một lỗi nghiêm trọng.
27. **ACK sau durable commit:** inbox/dedupe, event state/outbox và retry phải có transaction/idempotency.
28. **Checkpoint/recovery có version:** restore không làm duplicate effect hay mất event đã ACK.
29. **Correction có lineage:** parent publication, revision, event IDs, source/manifest/rule versions và owner.
30. **Không overwrite lịch sử:** reproduce snapshot đầu với known-at-time, re-evaluate thành run/revision mới.
31. **Giữ late side outputs/quarantine:** có deadline, owner, backlog và quy trình redrive được duyệt.
32. **Bảo vệ evidence:** mã hóa, tenant isolation, ACL, masking, retention và audit truy cập.
33. **Giám sát các đồng hồ khác nhau:** source/ingestion/processing/publication lag và per-partition watermarks.
34. **Không nhìn một biểu đồ FAIL đơn lẻ:** heartbeat, source coverage, throughput, redelivery, critical, correction backlog và release state phải cùng xuất hiện.

### 16.5. Những sai lầm cần nhận diện nhanh

| Câu nói hoặc cách làm sai | Vì sao sai | Phương án đúng |
|---|---|---|
| “Window không có lỗi nên source đã hoàn chỉnh.” | Có thể mất toàn bộ nguồn hoặc chưa tới cutoff. | Manifest/heartbeat/expected coverage và trạng thái phù hợp. |
| “Đã qua window end nên không được nhận thêm event.” | Event time và event arrival khác nhau; grace có thể còn mở. | Kiểm tra watermark + allowed lateness + lifecycle. |
| “Event time W0 đến lúc W1 nên thuộc W1.” | Lẫn event time với ingestion/processing time. | Gán window bằng event-time contract. |
| “Mỗi Kafka message là một giao dịch.” | Broker redelivery làm nhân event. | Logical identity/idempotency, không chỉ `COUNT(*)`. |
| “Có cùng event ID thì chọn message mới nhất.” | Cùng ID/version nhưng payload khác có thể là conflict. | Quarantine conflict hoặc source-approved revision semantics. |
| “NULL amount là 0 trong SUM.” | Làm mất dấu missing mandatory field. | Rule completeness FAIL, tách valid amount sum. |
| “Watermark đã tiến nên không thể còn event cũ.” | Watermark không phải chứng minh tuyệt đối source complete. | Late side output/correction và source manifest controls. |
| “Score cao nên critical FAIL không đáng kể.” | Một event nhạy cảm vẫn có thể gây thiệt hại lớn. | Severity gate và consumer impact độc lập. |
| “Correction revision 2 là doanh thu mới.” | Cộng các revisions gây nhân đôi. | Stable window ID + version-aware upsert/retraction. |
| “Không có expected IDs thì completeness=100%.” | Chỉ biết observed không biết phần vắng. | N/A + liveness/sequence/manifest evidence. |
| “Hai window có PASS rate như nhau nghĩa là chất lượng giống nhau.” | Counts, coverage, source mix và error severity có thể khác. | Công bố tử/mẫu, segment và các dimensions. |
| “Replay data mới nhưng vẫn gọi là báo cáo cũ.” | Look-ahead bias, mất audit snapshot. | Reproduce vs re-evaluate có version. |

### 16.6. Tự kiểm bằng bốn câu hỏi

1. **Sự kiện e05 nhận sau window end thuộc W0 hay W1?** W0, vì event time nằm trong W0; controller chưa final lúc e05 đến.
2. **e11 đến sau W0 final thì có biến e03 FAIL thành PASS không?** Không; e11 tăng unique/PASS/valid amount và cần correction, e03 vẫn lỗi.
3. **W0 có 5/5 observed events được chấm, vậy source có đủ 100% không?** Không; manifest kỳ vọng 6, presence mới 5/6.
4. **Nếu consumer chỉ giữ một số SUM cuối mà không có revision/manifest/watermark, có thể kiểm toán event muộn không?** Không đủ; cần event-level evidence, snapshot và publication history.

**Ghi nhớ:** **Kiểm tra theo sự kiện** xác định từng logical event có đạt rule nào, có chứng cứ gì và có thể xử lý ra sao; **kiểm tra theo cửa sổ thời gian** đo việc toàn bộ tập sự kiện trong khoảng event time có đủ, đúng, kịp thời và nhất quán hay không. Watermark giúp điều phối thời điểm chốt nhưng không thay thế manifest; redelivery không tạo thêm giao dịch; event muộn sau final phải có correction và audit; quality gate không được xóa critical FAIL chỉ vì phần trăm tổng đẹp. Khi áp dụng **SQL/Java, grain rõ ràng, mẫu số độc lập, lifecycle versioned và giám sát pipeline**, hệ thống **DATA_QUALITY** mới có thể phát hiện sớm bất thường trong luồng mà không đánh mất dữ liệu, làm sai tổng hoặc che giấu kết quả ở các cửa sổ đã công bố.
