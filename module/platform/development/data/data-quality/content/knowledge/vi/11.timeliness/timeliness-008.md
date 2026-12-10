# Phân biệt dữ liệu đến muộn và dữ liệu phát sinh muộn

## 1. Hai kiểu “muộn” có nguyên nhân và cách xử lý khác nhau

Hệ thống **DATA_QUALITY** nhận dữ liệu từ một đối tác phải phát sinh sự kiện “chốt doanh số” lúc 10:00 mỗi ngày. Hợp đồng cho phép sự kiện xảy ra muộn nhất lúc **10:05**, còn pipeline phải nhận dữ liệu trước **10:20**.

Hai tình huống sau có thể xuất hiện:

- Sự kiện chốt **xảy ra lúc 10:03**, đúng hạn nghiệp vụ, nhưng dữ liệu chỉ **đến pipeline lúc 10:26**. Đó là **dữ liệu đến muộn** (*late-arriving data*); nguyên nhân có thể là khâu phát thông điệp, mạng, hàng đợi hoặc ingestion.
- Sự kiện chốt **chỉ xảy ra lúc 10:12**, muộn so với giờ nghiệp vụ, nhưng được **gửi và nhận lúc 10:14**, trước hạn nhận 10:20. Đó là **dữ liệu phát sinh muộn** (*late-occurring event/data*), không phải bằng chứng pipeline truyền dữ liệu chậm.

Hai kiểu muộn **có thể đồng thời xuất hiện**, nhưng không đồng nghĩa nhau. Nếu không phân biệt, dashboard sẽ đổ lỗi “pipeline chậm” cho một nghiệp vụ xảy ra trễ, hoặc đổ lỗi “nguồn phát sinh trễ” khi chính hàng đợi dữ liệu đang bị nghẽn.

Trong chương **Tính kịp thời**, bài này tập trung vào **thời điểm nghiệp vụ** và **thời điểm dữ liệu di chuyển trong pipeline**. Tính kịp thời là một trong sáu chiều chất lượng của module DATA_QUALITY, cùng với **đầy đủ**, **hợp lệ**, **chính xác**, **nhất quán** và **duy nhất**. Một bản ghi có thể đủ trường và hợp lệ nhưng không kịp phục vụ quyết định; một bản ghi đến rất nhanh cũng có thể chứa sự kiện được phát sinh quá muộn để đáp ứng SLA nghiệp vụ.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt thời điểm **sự kiện thực sự xảy ra**, **nguồn ghi nhận**, **nguồn phát dữ liệu**, **pipeline tiếp nhận**, **xử lý** và **công bố**.
2. Viết hai quy tắc độc lập cho **hạn phát sinh sự kiện** và **hạn dữ liệu đến**.
3. Phân biệt **arrival deadline**, **transport latency**, **late capture**, **event-time window lateness** và **freshness của bảng công bố**.
4. Phát hiện bốn trường hợp đúng/muộn độc lập, kể cả bản ghi chưa đến và timestamp không đáng tin.
5. Dùng **PostgreSQL** và **Java 17** tính độ trễ, phân loại nguyên nhân và lập chỉ số theo tập kỳ vọng.
6. Thiết kế watermark, allowed lateness, quality gate, quarantine, replay và cảnh báo theo đúng đội chịu trách nhiệm.

## 2. Sáu mốc thời gian cần tách bạch

Một bản ghi sự kiện nên chứa càng nhiều mốc có ngữ nghĩa rõ ràng càng tốt:

| Mốc | Tên cột minh họa | Ý nghĩa | Ai thường sở hữu? |
|---|---|---|---|
| **Mốc kỳ vọng nghiệp vụ** | `expected_at` | Lúc sự kiện theo lịch đáng lẽ xảy ra. | Data owner/quy trình nghiệp vụ. |
| **Thời điểm sự kiện xảy ra** | `event_at` | Lúc hành động thực sự diễn ra, theo đồng hồ nghiệp vụ. | Hệ thống nguồn/thiết bị đo. |
| **Thời điểm nguồn ghi nhận** | `source_created_at` | Lúc nguồn lưu thành bản ghi hoặc transaction. | Ứng dụng/database nguồn. |
| **Thời điểm nguồn phát** | `source_emitted_at` | Lúc bản ghi được đưa lên API, message broker hoặc luồng CDC. | Producer/connector nguồn. |
| **Thời điểm pipeline nhận** | `ingested_at` | Lúc hệ thống tiếp nhận ghi nhận bản ghi. | Ingestion service. |
| **Thời điểm công bố** | `published_at` | Lúc dữ liệu sẵn sàng cho consumer ở bảng/API đích. | Pipeline/serving system. |

Ngoài ra có thể dùng `processed_at` để đo riêng thời gian xử lý giữa ingestion và publish. **Không dùng một cột `updated_at` chung cho mọi mục đích** nếu chưa rõ đó là mốc nghiệp vụ, mốc ghi nhận ở nguồn hay mốc ETL.

### Sơ đồ đường đi của một sự kiện

```mermaid
flowchart LR
    A["Lịch nghiệp vụ: expected_at"] --> B["Sự kiện xảy ra: event_at"]
    B --> C["Nguồn ghi: source_created_at"]
    C --> D["Nguồn phát: source_emitted_at"]
    D --> E["Pipeline nhận: ingested_at"]
    E --> F["Xử lý: processed_at"]
    F --> G["Công bố: published_at"]
```

Đây là **trật tự khái niệm**. Nếu đồng hồ lệch, dữ liệu được backfill hoặc một nguồn phát hiện sự kiện sau khi nó thực sự xảy ra, các timestamp ghi nhận có thể không tuân thủ thứ tự này. Khi phát hiện bất thường, cần kiểm tra đồng hồ, độ chính xác timestamp và định nghĩa nguồn, **không tự sửa mốc để công thức cho ra độ trễ dương**.

### 2.1. “Phát sinh muộn” có hai ngữ nghĩa gần nhau nhưng không giống nhau

Trong nhiều đội dữ liệu, cụm “dữ liệu phát sinh muộn” có thể được hiểu theo hai cách:

1. **Sự kiện nghiệp vụ xảy ra muộn:** `event_at > expected_occurrence_deadline`, chẳng hạn phiên chốt doanh số đáng lẽ hoàn tất trước 10:05 nhưng thực tế xảy ra 10:12.
2. **Bản ghi được tạo ở nguồn muộn:** `source_created_at - event_at` vượt SLA ghi nhận; chẳng hạn giao dịch xảy ra lúc 10:02 nhưng ứng dụng chỉ ghi vào cơ sở dữ liệu lúc 10:30.

Trong bài này, khi nói **sự kiện phát sinh muộn** chúng ta dùng **nghĩa (1)**; nghĩa (2) gọi rõ là **nguồn ghi nhận muộn (late capture/source-record creation)**. Cần có cả hai timestamp mới phân biệt được. Nếu chỉ thấy `source_created_at` mà không có `event_at` đáng tin, không thể khẳng định nghiệp vụ thực tế xảy ra muộn.

**Không phải sự kiện nào cũng có lịch phát sinh.** Đơn hàng do khách tự đặt vào 10:12 không phải “phát sinh muộn” chỉ vì không xuất hiện lúc 10:00. Muốn đánh giá nghĩa (1), phải có **sự kiện được kỳ vọng** và **hạn phát sinh theo hợp đồng**: chốt sổ, kết thúc phiên giao dịch, gửi báo cáo định kỳ, ghi nhận một sự kiện sau tác nhân kích hoạt, v.v.

## 3. Viết SLA thành các quy tắc độc lập

Giả sử một feed chốt doanh số `DAILY_CLOSE` có lịch `expected_at = 2026-12-10 10:00:00 UTC`. Các ngưỡng **giả định đào tạo**:

| Quy tắc | Điều kiện | Giới hạn minh họa | Trả lời câu hỏi |
|---|---|---|---|
| **Occurrence deadline** | `event_at <= expected_at + 5 phút` | 10:05 | Nghiệp vụ có xảy ra đúng hạn? |
| **Arrival deadline** | `ingested_at <= expected_at + 20 phút` | 10:20 | Dữ liệu có đến hệ thống đúng hạn lịch? |
| **Source capture latency** | `source_created_at - event_at <= 5 phút` | 5 phút | Nguồn có lưu sự kiện nhanh sau lúc xảy ra? |
| **Transport latency** | `ingested_at - source_emitted_at <= 10 phút` | 10 phút | Dữ liệu có bị chậm trên đường truyền/ingestion? |
| **Publication deadline** | `published_at <= expected_at + 35 phút` | 10:35 | Consumer có dữ liệu đúng hạn? |

Các phép đo này **không thay thế nhau**. Một sự kiện xảy ra muộn có thể được chuyển rất nhanh, còn một sự kiện xảy ra đúng giờ có thể bị tồn đọng ở message broker.

### 3.1. Công thức

\[
\text{Occurrence Lateness} =
\text{event\_at}-\text{expected\_occurrence\_deadline}
\]

\[
\text{Scheduled Arrival Lateness} =
\text{ingested\_at}-\text{expected\_arrival\_deadline}
\]

\[
\text{Source Capture Delay} =
\text{source\_created\_at}-\text{event\_at}
\]

\[
\text{Transport Delay} =
\text{ingested\_at}-\text{source\_emitted\_at}
\]

\[
\text{End-to-End Delay} =
\text{published\_at}-\text{event\_at}
\]

Khi muốn báo **thời gian trễ vượt SLA**, có thể dùng `max(0, actual - deadline)`; khi muốn chẩn đoán **đồng hồ sai**, phải giữ cả giá trị âm thay vì làm tròn thành 0 trước khi kiểm tra.

**Ba điểm dễ nhầm:**

- `Arrival deadline` tính từ **lịch kỳ vọng**, không tính từ `event_at`. Nó phản ánh dữ liệu đến kịp **giờ tiêu thụ** hay không.
- `Transport delay` tính từ **lúc nguồn phát** đến lúc **pipeline nhận**. Nó phản ánh một đoạn đường truyền, không phản ánh nghiệp vụ có xảy ra đúng hạn.
- `End-to-end delay` tính từ **sự kiện xảy ra** tới lúc **consumer được phục vụ**. Một giá trị thấp không chứng minh sự kiện đã xảy ra đúng lịch, nếu lịch nghiệp vụ chưa được đối chiếu.

### 3.2. Bốn trạng thái độc lập

Khi cả `event_at` và `ingested_at` có đủ và các deadline đã được phê duyệt:

| Phát sinh đúng hạn? | Đến đúng hạn? | Kết luận | Hướng điều tra |
|---|---|---|---|
| Có | Có | **ON_TIME_BOTH** | Theo dõi bình thường; kiểm tra publish riêng. |
| Có | Không | **ARRIVAL_LATE_ONLY** | Kiểm tra nguồn phát, queue, mạng, ingestion. |
| Không | Có | **OCCURRENCE_LATE_ONLY** | Điều tra quy trình nghiệp vụ xảy ra trễ; không vội quy lỗi ETL. |
| Không | Không | **BOTH_LATE** | Phân rã trễ nghiệp vụ, ghi nhận nguồn, vận chuyển và công bố. |

Một sự kiện **không có lịch phát sinh** vẫn có thể đo transport latency, nhưng **không thể xếp vào cả bốn nhóm này** nếu thiếu deadline occurrence hợp lệ. Trong trường hợp đó, trả `NOT_APPLICABLE` cho rule occurrence theo contract, chứ không suy đoán từ giờ nhận.

## 4. Bộ dữ liệu minh họa: 6 feed theo lịch, 5 bản ghi đã đến

Giả sử sáu nguồn `F1`–`F6` đều phải phát sinh sự kiện chốt ngày 10/12/2026 lúc 10:00 UTC. Tại **11:30 UTC** pipeline đánh giá. Deadline phát sinh 10:05, nhận 10:20, công bố 10:35. Có **5 bản ghi quan sát được**:

| Feed | `event_at` | `source_created_at` | `source_emitted_at` | `ingested_at` | `published_at` |
|---|---|---|---|---|---|
| `F1` | 10:02 | 10:02:30 | 10:03 | 10:04 | 10:05 |
| `F2` | 10:03 | 10:04 | 10:04 | 10:26 | 10:28 |
| `F3` | 10:12 | 10:12:30 | 10:13 | 10:14 | 10:16 |
| `F4` | 10:12 | 10:20 | 10:21 | 10:30 | 10:40 |
| `F5` | 10:04 | 10:04:30 | 10:05 | 10:10 | 11:05 |
| `F6` | **Chưa có** | — | — | — | — |

Các giờ đều cùng ngày và cùng timezone **UTC**, không phải các giờ địa phương thiếu offset. Khi triển khai thật, nên lưu `timestamptz`/`Instant` và quy định rõ múi giờ của lịch nghiệp vụ.

### 4.1. Phân tích từng nguồn

| Feed | Phát sinh | Đến pipeline | Ghi nhận nguồn | Transport | Công bố | Ý nghĩa |
|---|---|---|---|---|---|---|
| `F1` | PASS | PASS | PASS | PASS | PASS | Mọi deadline đều đạt. |
| `F2` | PASS | **FAIL** | PASS | **FAIL** | PASS | Sự kiện đúng hạn, kẹt vận chuyển **22 phút**. |
| `F3` | **FAIL** | PASS | PASS | PASS | PASS | Nghiệp vụ xảy ra trễ nhưng truyền nhanh. |
| `F4` | **FAIL** | **FAIL** | **FAIL** | PASS | **FAIL** | Cùng trễ nghiệp vụ, trễ ghi nhận và đến muộn; vận chuyển chỉ 9 phút. |
| `F5` | PASS | PASS | PASS | PASS | **FAIL** | Nhận đúng hạn nhưng xử lý/công bố muộn. |
| `F6` | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | Không có bản ghi để đánh giá timestamp; rule **feed presence** phải FAIL sau hạn. |

Điểm then chốt:

- Với `F2`: `ingested_at - emitted_at = 22 phút`, vượt SLA 10 phút. Đây là một ví dụ rõ ràng về dữ liệu **đến muộn**.
- Với `F3`: `event_at = 10:12 > 10:05`; transport = 1 phút, arrival = 10:14 trước 10:20. **Muộn ở nghiệp vụ, không muộn ở ingestion** theo SLA định nghĩa.
- Với `F4`: sự kiện phát sinh muộn, nguồn ghi nhận thêm 8 phút, transport 9 phút; arrival 10:30 và công bố 10:40 đều sau hạn. **Không đổ toàn bộ 10 phút trễ arrival cho mạng**.
- Với `F5`: arrival đúng hạn nhưng `published_at = 11:05` trễ 30 phút so với hạn công bố 10:35. Kiểm tra ở cổng ingestion không đủ bảo đảm kịp thời ở bảng báo cáo.
- Với `F6`: **không có hàng** để tính `event_at` hoặc `ingested_at`. Sự vắng mặt phải phát hiện qua **manifest/lịch kỳ vọng**, không báo “0 bản ghi muộn”.

### 4.2. Tính chỉ số trên tập kỳ vọng

Sáu feed được kỳ vọng, năm feed có dữ liệu quan sát; giả sử metadata và thứ tự timestamp của năm feed đều hợp lệ:

- **Occurrence deadline miss rate trong các feed đánh giá được:** `2/5 = 40%` (`F3`, `F4`).
- **Arrival deadline miss rate trong các feed đánh giá được:** `2/5 = 40%` (`F2`, `F4`).
- **Both-late rate trong các feed đánh giá được:** `1/5 = 20%` (`F4`).
- **Transport latency breach rate:** `1/5 = 20%` (`F2`).
- **Source capture SLA breach rate:** `1/5 = 20%` (`F4`).
- **Publication deadline miss rate:** `2/5 = 40%` (`F4`, `F5`).
- **Timeliness evaluation coverage:** `5/6 ≈ 83,33%` cho các rule cần event timestamp.
- **Feed presence failure rate:** `1/6 ≈ 16,67%` (`F6`), tại thời điểm kiểm tra đã quá hạn.

Không dùng `2/5` làm “tỷ lệ toàn bộ hệ thống phát sinh muộn” mà bỏ qua `F6`; phải báo thêm **coverage và missing feed**. Một batch không có dòng có thể có **0 phép kiểm tra thất bại được ghi**, nhưng không có cơ sở để công bố chất lượng đạt 100%.

## 5. Thời gian sự kiện và thời gian xử lý trong stream

Ngoài hạn phát sinh và hạn nhận theo lịch, hệ thống streaming dùng hai hệ quy chiếu:

- **Event time:** thời điểm sự kiện thực sự xảy ra, ví dụ `10:08`.
- **Processing/arrival time:** thời điểm engine nhìn thấy hoặc xử lý bản ghi, ví dụ `10:25`.

Giả sử tạo cửa sổ event-time **`[10:00, 10:10)`**, được chốt lúc **10:20** theo chính sách allowed lateness. Sự kiện có `event_at = 10:08` nhưng đến lúc **10:25** thuộc cửa sổ 10:00–10:10 về mặt nghiệp vụ, nhưng **đến sau khi cửa sổ đã chốt**.

Đây là **late-arriving event cho một event-time window**. Nó khác với **sự kiện phát sinh muộn so với lịch 10:05**: sự kiện xảy ra lúc 10:08 cũng muộn theo lịch chốt doanh số, nhưng nhiều loại sự kiện khác không có lịch phát sinh và vẫn có thể đến sau cửa sổ.

### 5.1. Watermark và allowed lateness

**Watermark** thường là mốc tiến độ event-time mà engine cho rằng các sự kiện cũ hơn mốc đó **không còn được kỳ vọng thường xuyên**. Khi watermark vượt ranh giới cửa sổ và các điều kiện chốt đã đạt, engine có thể phát kết quả final. Chính sách **allowed lateness** quyết định có tiếp nhận/điều chỉnh các sự kiện đến sau hay đưa chúng sang nhánh xử lý riêng.

Nhưng cần phân biệt:

1. **Sự kiện đến sai thứ tự (out-of-order):** một sự kiện cũ đến sau sự kiện mới hơn, nhưng **cửa sổ vẫn còn mở**; chưa chắc “late” theo chính sách.
2. **Sự kiện đến sau ngưỡng chốt:** bản ghi có event time thuộc cửa sổ đã đóng; cần backfill/side output/retraction tùy engine.
3. **Sự kiện phát sinh muộn:** sự kiện thực sự xảy ra sau deadline nghiệp vụ; nó có thể đi vào một cửa sổ **sau** hoàn toàn bình thường.

**Không đồng nhất watermark với “đã chứng minh nguồn gửi đủ 100%”.** Watermark phụ thuộc giả định/thuật toán, và mỗi công cụ streaming có cơ chế chốt/reopen/retraction khác nhau. Nếu nguồn cần bảo đảm completeness tuyệt đối, kết hợp manifest, expected keys, sequence và đối soát số lượng.

### 5.2. Ví dụ hai cửa sổ

| Sự kiện | Event time | Arrival time | Event-time window | Đánh giá |
|---|---|---|---|---|
| `X` | 10:08 | 10:25 | `[10:00, 10:10)` | Đến sau giờ chốt 10:20: late-arrival cho cửa sổ đầu. |
| `Y` | 10:12 | 10:14 | `[10:10, 10:20)` | Không đến muộn cho cửa sổ thứ hai; nhưng muộn so với lịch chốt nghiệp vụ 10:05. |
| `Z` | 10:06 | 10:09 | `[10:00, 10:10)` | Event xảy ra sau 10:05 nhưng vẫn đến trước giờ chốt cửa sổ đầu. |

Chính vì vậy, metric **late-arrival-rate của stream**, **occurrence-SLA-breach-rate** và **scheduled-arrival-miss-rate** có thể rất khác nhau. Tất cả đều có ích nếu đã công bố cách tính, population và watermark policy.

## 6. PostgreSQL: dữ liệu minh họa chạy được

Truy vấn đầu tiên tạo đúng sáu kỳ vọng và năm bản ghi quan sát của mục 4. Vì ở đây chỉ có một bản ghi trên mỗi feed, ta chưa cần xử lý duplicate. Nó cho thấy cách tính hai cờ **độc lập**, không dùng độ trễ `ingested_at - event_at` để thay thế hạn nghiệp vụ.

```sql
WITH expected(feed_id, expected_at) AS (
    VALUES
        ('F1', '2026-12-10 10:00+00'::timestamptz),
        ('F2', '2026-12-10 10:00+00'::timestamptz),
        ('F3', '2026-12-10 10:00+00'::timestamptz),
        ('F4', '2026-12-10 10:00+00'::timestamptz),
        ('F5', '2026-12-10 10:00+00'::timestamptz),
        ('F6', '2026-12-10 10:00+00'::timestamptz)
),
events(
    feed_id, event_at, source_created_at, source_emitted_at,
    ingested_at, published_at
) AS (
    VALUES
        ('F1', '2026-12-10 10:02+00'::timestamptz,
               '2026-12-10 10:02:30+00'::timestamptz,
               '2026-12-10 10:03+00'::timestamptz,
               '2026-12-10 10:04+00'::timestamptz,
               '2026-12-10 10:05+00'::timestamptz),
        ('F2', '2026-12-10 10:03+00'::timestamptz,
               '2026-12-10 10:04+00'::timestamptz,
               '2026-12-10 10:04+00'::timestamptz,
               '2026-12-10 10:26+00'::timestamptz,
               '2026-12-10 10:28+00'::timestamptz),
        ('F3', '2026-12-10 10:12+00'::timestamptz,
               '2026-12-10 10:12:30+00'::timestamptz,
               '2026-12-10 10:13+00'::timestamptz,
               '2026-12-10 10:14+00'::timestamptz,
               '2026-12-10 10:16+00'::timestamptz),
        ('F4', '2026-12-10 10:12+00'::timestamptz,
               '2026-12-10 10:20+00'::timestamptz,
               '2026-12-10 10:21+00'::timestamptz,
               '2026-12-10 10:30+00'::timestamptz,
               '2026-12-10 10:40+00'::timestamptz),
        ('F5', '2026-12-10 10:04+00'::timestamptz,
               '2026-12-10 10:04:30+00'::timestamptz,
               '2026-12-10 10:05+00'::timestamptz,
               '2026-12-10 10:10+00'::timestamptz,
               '2026-12-10 11:05+00'::timestamptz)
),
scored AS (
    SELECT
        e.feed_id,
        o.event_at,
        o.ingested_at,
        CASE
            WHEN o.feed_id IS NULL THEN 'NOT_EVALUATED'
            WHEN o.event_at <= e.expected_at + INTERVAL '5 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS occurrence_status,
        CASE
            WHEN o.feed_id IS NULL THEN 'NOT_EVALUATED'
            WHEN o.ingested_at <= e.expected_at + INTERVAL '20 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS arrival_status,
        CASE
            WHEN o.feed_id IS NULL THEN 'NOT_EVALUATED'
            WHEN o.published_at <= e.expected_at + INTERVAL '35 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS publication_status,
        EXTRACT(EPOCH FROM (
            o.ingested_at - o.source_emitted_at
        )) / 60 AS transport_minutes
    FROM expected AS e
    LEFT JOIN events AS o USING (feed_id)
)
SELECT
    feed_id, occurrence_status, arrival_status,
    publication_status, transport_minutes,
    CASE
        WHEN occurrence_status = 'PASS'
         AND arrival_status = 'PASS'
            THEN 'ON_TIME_BOTH'
        WHEN occurrence_status = 'PASS'
         AND arrival_status = 'FAIL'
            THEN 'ARRIVAL_LATE_ONLY'
        WHEN occurrence_status = 'FAIL'
         AND arrival_status = 'PASS'
            THEN 'OCCURRENCE_LATE_ONLY'
        WHEN occurrence_status = 'FAIL'
         AND arrival_status = 'FAIL'
            THEN 'BOTH_LATE'
        ELSE 'NOT_EVALUATED'
    END AS lateness_class
FROM scored
ORDER BY feed_id;
```

**Kết quả kỳ vọng:** `F1 = ON_TIME_BOTH`, `F2 = ARRIVAL_LATE_ONLY`, `F3 = OCCURRENCE_LATE_ONLY`, `F4 = BOTH_LATE`, `F5 = ON_TIME_BOTH`, `F6 = NOT_EVALUATED`.

Truy vấn `VALUES` minh họa **giả định timestamp hoàn chỉnh, hợp lệ, không trùng và đã cùng timezone** đối với năm nguồn có event. Khi chạy trên dữ liệu raw thực tế, **không copy nguyên `CASE` này mà không có preflight**: nếu `event_at` là `NULL` trong hàng đã có, nhánh `ELSE 'FAIL'` sẽ không phân biệt được thiếu đầu vào với sự kiện thật sự muộn. Hãy dùng truy vấn production có xử lý trạng thái và kiểm soát thời gian ở mục tiếp theo.

## 7. PostgreSQL: đánh giá an toàn trên manifest và sự kiện thực

Giả sử bảng `dq_expected_feed_runs` định nghĩa một feed phải phát sinh **đúng một sự kiện chốt** trong một run. Mỗi dòng có `run_id`, `feed_id`, `expected_at`. Bảng `dq_feed_events` chứa `run_id`, `feed_id`, `event_id`, `event_at`, `source_created_at`, `source_emitted_at`, `ingested_at`, `published_at` và cả `ingest_row_id` để truy vết. Mọi thời điểm đều là `timestamptz`.

Khóa:

- `dq_expected_feed_runs`: `UNIQUE(run_id, feed_id)`.
- `dq_feed_events`: nhiều lần tiếp nhận có thể hợp lệ ở tầng raw, nhưng trước khi đối soát feed cấp run phải xác định **một sự kiện logic được kỳ vọng**, giải quyết retry và xung đột trước.
- `dq_timeliness_results`: một kết quả cuối mỗi `(run_id, feed_id, rule_id, rule_version)`; attempt retry phải lưu riêng.

### 7.1. Phát hiện feed bị nhân event

```sql
SELECT
    run_id, feed_id,
    COUNT(*) AS raw_receipts,
    COUNT(DISTINCT event_id) AS distinct_event_ids
FROM dq_feed_events
WHERE run_id = :run_id
GROUP BY run_id, feed_id
HAVING COUNT(DISTINCT event_id) <> 1
    OR COUNT(*) FILTER (
        WHERE event_id IS NULL OR BTRIM(event_id) = ''
    ) > 0;
```

Truy vấn này phát hiện nhiều event ID hoặc ID không hợp lệ trong cùng feed/run. Nó **không đủ** để kết luận nhiều receipt cùng event ID là retry giống hệt: phải so **payload logic**, kiểm tra uniqueness của `ingest_row_id`, so version và nguồn trước khi dedupe. Nếu event ID bị tái sử dụng cho nội dung khác, mở incident **DUPLICATE_EVENT_ID_CONFLICT** chứ không tự lấy `MAX(ingested_at)`.

### 7.2. Kết quả rule theo từng feed, không làm mất feed vắng mặt

Đoạn sau giả định bảng `dq_feed_events` đã được giới hạn đúng run, nhưng chưa mặc nhiên có một dòng duy nhất. Nó dùng `COUNT` để bảo đảm chỉ đánh giá khi đúng **một receipt đã được xác minh** cho feed. Nếu pipeline đã dedupe trước, thay bằng bảng sự kiện logic sạch và khóa duy nhất.

```sql
WITH expected AS (
    SELECT run_id, feed_id, expected_at
    FROM dq_expected_feed_runs
    WHERE run_id = :run_id
),
observed AS (
    SELECT
        run_id, feed_id,
        COUNT(*) AS receipt_count,
        MAX(event_at) AS event_at,
        MAX(source_created_at) AS source_created_at,
        MAX(source_emitted_at) AS source_emitted_at,
        MAX(ingested_at) AS ingested_at,
        MAX(published_at) AS published_at
    FROM dq_feed_events
    WHERE run_id = :run_id
    GROUP BY run_id, feed_id
),
classified AS (
    SELECT
        e.run_id, e.feed_id, e.expected_at,
        o.receipt_count,
        o.event_at, o.source_created_at,
        o.source_emitted_at, o.ingested_at, o.published_at,
        CASE
            WHEN o.receipt_count IS NULL
                 AND CAST(:evaluated_at AS timestamptz)
                     > e.expected_at + INTERVAL '20 minutes'
                THEN 'FAIL'
            WHEN o.receipt_count IS NULL THEN 'NOT_EVALUATED'
            WHEN o.receipt_count <> 1 THEN 'NOT_EVALUATED'
            ELSE 'PASS'
        END AS feed_presence,
        CASE
            WHEN o.receipt_count IS DISTINCT FROM 1
                 OR o.event_at IS NULL THEN 'NOT_EVALUATED'
            WHEN o.event_at <= e.expected_at + INTERVAL '5 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS occurrence_status,
        CASE
            WHEN o.receipt_count IS DISTINCT FROM 1
                 OR o.ingested_at IS NULL THEN 'NOT_EVALUATED'
            WHEN o.ingested_at <= e.expected_at + INTERVAL '20 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS arrival_status,
        CASE
            WHEN o.receipt_count IS DISTINCT FROM 1
                 OR o.event_at IS NULL
                 OR o.source_created_at IS NULL
                 OR o.source_created_at < o.event_at
                THEN 'NOT_EVALUATED'
            WHEN o.source_created_at - o.event_at
                 <= INTERVAL '5 minutes' THEN 'PASS'
            ELSE 'FAIL'
        END AS capture_status,
        CASE
            WHEN o.receipt_count IS DISTINCT FROM 1
                 OR o.source_emitted_at IS NULL
                 OR o.ingested_at IS NULL
                 OR o.ingested_at < o.source_emitted_at
                THEN 'NOT_EVALUATED'
            WHEN o.ingested_at - o.source_emitted_at
                 <= INTERVAL '10 minutes' THEN 'PASS'
            ELSE 'FAIL'
        END AS transport_status,
        CASE
            WHEN o.receipt_count IS DISTINCT FROM 1 THEN 'NOT_EVALUATED'
            WHEN o.published_at IS NULL
                 AND CAST(:evaluated_at AS timestamptz)
                     > e.expected_at + INTERVAL '35 minutes'
                THEN 'FAIL'
            WHEN o.published_at IS NULL THEN 'NOT_EVALUATED'
            WHEN o.ingested_at IS NULL
                 OR o.published_at < o.ingested_at
                THEN 'NOT_EVALUATED'
            WHEN o.published_at <= e.expected_at + INTERVAL '35 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS publication_status
    FROM expected AS e
    LEFT JOIN observed AS o
      ON o.run_id = e.run_id AND o.feed_id = e.feed_id
)
SELECT
    c.run_id, c.feed_id, c.expected_at,
    x.rule_id, x.outcome
FROM classified AS c
CROSS JOIN LATERAL (
    VALUES
        ('DQ-TIME-PRESENCE', c.feed_presence),
        ('DQ-TIME-OCCURRENCE', c.occurrence_status),
        ('DQ-TIME-ARRIVAL', c.arrival_status),
        ('DQ-TIME-CAPTURE', c.capture_status),
        ('DQ-TIME-TRANSPORT', c.transport_status),
        ('DQ-TIME-PUBLISH', c.publication_status)
) AS x(rule_id, outcome)
ORDER BY c.feed_id, x.rule_id;
```

### 7.3. Các giới hạn phải công bố

1. **`MAX(timestamp)` ở bảng `observed` chỉ để giữ một hàng kỹ thuật.** Khi `receipt_count <> 1`, các rule phụ thuộc không được đánh `PASS/FAIL`; phải giải quyết retry/conflict trước. Không dùng `MAX` làm giá trị đại diện thật khi có nhiều bản ghi.
2. **`DQ-TIME-PRESENCE`** trả `FAIL` khi không có feed sau **hạn nhận 10:20** theo ví dụ; trước hạn là `NOT_EVALUATED` vì chưa thể kết luận mất dữ liệu. Nếu contract yêu cầu feed xuất hiện ngay lúc 10:00, điều chỉnh policy rõ ràng.
3. **`DQ-TIME-OCCURRENCE`** trả `NOT_EVALUATED` khi thiếu `event_at`; đồng thời rule completeness phải báo lỗi timestamp nguồn. Không tự suy thời điểm nghiệp vụ từ `ingested_at`.
4. Với **capture/transport**, timestamp đảo thứ tự được đánh `NOT_EVALUATED` để không suy ra latency đáng tin. Một **rule timestamp-order validity** độc lập cần trả `FAIL` và cảnh báo đồng hồ hoặc mapping.
5. **Publication deadline:** nếu feed đã có nhưng `published_at` chưa có, trước deadline trả `NOT_EVALUATED`, sau deadline trả `FAIL` (quá hạn công bố). Nếu một feed hoàn toàn vắng, publication timeliness vẫn `NOT_EVALUATED` và presence rule chịu trách nhiệm.
6. Query giả định mọi feed có **một** sự kiện đúng loại trong một run. Nếu một feed có nhiều event hợp lệ, phải dùng khóa `event_type/sequence` và expected-event grain tương ứng; không đặt giới hạn `COUNT(*) = 1` một cách sai nghiệp vụ.
7. `:evaluated_at` phải được **chốt một lần cho run**, không dùng `now()` ở các lần replay khác nhau rồi mong kết quả giống nhau. Quy tắc của ví dụ là **hạn cứng**; sự kiện đến đúng lúc deadline được xem là đạt vì so `<=`.

### 7.4. Phân loại nguồn gây trễ thay vì chỉ nhìn tổng số phút

Ở hệ thống có đủ timestamp, có thể khảo sát riêng ba đoạn:

```sql
SELECT
    feed_id,
    EXTRACT(EPOCH FROM (
        source_created_at - event_at
    )) AS capture_seconds,
    EXTRACT(EPOCH FROM (
        source_emitted_at - source_created_at
    )) AS source_queue_seconds,
    EXTRACT(EPOCH FROM (
        ingested_at - source_emitted_at
    )) AS transport_seconds,
    EXTRACT(EPOCH FROM (
        published_at - ingested_at
    )) AS serving_seconds
FROM dq_feed_events
WHERE run_id = :run_id
  AND event_at IS NOT NULL
  AND source_created_at IS NOT NULL
  AND source_emitted_at IS NOT NULL
  AND ingested_at IS NOT NULL
  AND published_at IS NOT NULL
  AND event_at <= source_created_at
  AND source_created_at <= source_emitted_at
  AND source_emitted_at <= ingested_at
  AND ingested_at <= published_at;
```

Truy vấn này chỉ giúp **phân rã các bản ghi đã có timeline hợp lệ**. Cần báo **số dòng bị loại do thiếu/đảo thời gian** trước khi tổng hợp, vì nếu chỉ phân tích các dòng có đủ timestamp thì phân phối latency có thể bị thiên lệch.

## 8. Java 17: hai quy tắc độc lập và kiểm tra timeline

Java thường được dùng trong gateway, consumer hoặc dịch vụ đánh giá sau ingestion. Dùng `Instant`/`Duration` để không phụ thuộc timezone mặc định của máy chủ; dùng `BigDecimal` cho tiền ở rule khác, không có lý do dùng `double` để lưu epoch milliseconds hay phút chậm.

Ví dụ sau trả **một kết quả cho mỗi quy tắc**, giữ riêng trạng thái sự kiện phát sinh muộn và dữ liệu đến muộn. Để đơn giản, input là **một sự kiện logic đã được xác minh ID**; dedupe và conflict xử lý ở tầng ingest.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class TimelinessClassifier {
    enum Status { PASS, FAIL, NOT_EVALUATED }

    record Policy(
        Duration occurrenceGrace,
        Duration arrivalGrace,
        Duration captureSla,
        Duration transportSla,
        Duration publicationGrace
    ) {
        Policy {
            if (occurrenceGrace == null || arrivalGrace == null
                    || captureSla == null || transportSla == null
                    || publicationGrace == null
                    || occurrenceGrace.isNegative()
                    || arrivalGrace.isNegative()
                    || captureSla.isNegative()
                    || transportSla.isNegative()
                    || publicationGrace.isNegative()) {
                throw new IllegalArgumentException(
                    "All durations must be present and non-negative");
            }
        }
    }

    record Expected(
        String feedId, Instant expectedAt
    ) {}

    record Observed(
        String feedId, Instant eventAt,
        Instant sourceCreatedAt, Instant sourceEmittedAt,
        Instant ingestedAt, Instant publishedAt
    ) {}

    record Result(
        String feedId, String ruleId,
        Status status, String reasonCode
    ) {}

    private static Result outcome(
        String feed, String rule, Status status, String reason
    ) {
        return new Result(feed, rule, status, reason);
    }

    public static List<Result> evaluate(
        Expected expected,
        Observed observed,
        Policy policy,
        Instant evaluatedAt
    ) {
        Objects.requireNonNull(expected);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(evaluatedAt);
        if (expected.expectedAt() == null
                || expected.feedId() == null) {
            throw new IllegalArgumentException(
                "Missing expected-feed schedule");
        }
        if (observed != null
                && !expected.feedId().equals(observed.feedId())) {
            throw new IllegalArgumentException(
                "Observed event belongs to another expected feed");
        }

        String feed = expected.feedId();
        Instant eventDeadline = expected.expectedAt()
            .plus(policy.occurrenceGrace());
        Instant arrivalDeadline = expected.expectedAt()
            .plus(policy.arrivalGrace());
        Instant publicationDeadline = expected.expectedAt()
            .plus(policy.publicationGrace());

        if (observed == null) {
            Status presence = evaluatedAt.isAfter(arrivalDeadline)
                ? Status.FAIL : Status.NOT_EVALUATED;
            String reason = presence == Status.FAIL
                ? "EXPECTED_FEED_MISSING" : "AWAITING_FEED";
            return List.of(
                outcome(feed, "PRESENCE", presence, reason),
                outcome(feed, "OCCURRENCE", Status.NOT_EVALUATED,
                    "NO_EVENT"),
                outcome(feed, "ARRIVAL", Status.NOT_EVALUATED,
                    "NO_EVENT"),
                outcome(feed, "CAPTURE", Status.NOT_EVALUATED,
                    "NO_EVENT"),
                outcome(feed, "TRANSPORT", Status.NOT_EVALUATED,
                    "NO_EVENT"),
                outcome(feed, "PUBLISH", Status.NOT_EVALUATED,
                    "NO_EVENT"));
        }

        Status occurrence = observed.eventAt() == null
            ? Status.NOT_EVALUATED
            : observed.eventAt().isAfter(eventDeadline)
                ? Status.FAIL : Status.PASS;

        Status arrival = observed.ingestedAt() == null
            ? Status.NOT_EVALUATED
            : observed.ingestedAt().isAfter(arrivalDeadline)
                ? Status.FAIL : Status.PASS;

        Status capture;
        if (observed.eventAt() == null
                || observed.sourceCreatedAt() == null
                || observed.sourceCreatedAt().isBefore(observed.eventAt())) {
            capture = Status.NOT_EVALUATED;
        } else {
            capture = Duration.between(
                observed.eventAt(), observed.sourceCreatedAt())
                .compareTo(policy.captureSla()) > 0
                ? Status.FAIL : Status.PASS;
        }

        Status transport;
        if (observed.sourceEmittedAt() == null
                || observed.ingestedAt() == null
                || observed.ingestedAt().isBefore(
                    observed.sourceEmittedAt())) {
            transport = Status.NOT_EVALUATED;
        } else {
            transport = Duration.between(
                observed.sourceEmittedAt(), observed.ingestedAt())
                .compareTo(policy.transportSla()) > 0
                ? Status.FAIL : Status.PASS;
        }

        Status publication;
        if (observed.publishedAt() == null) {
            publication = evaluatedAt.isAfter(publicationDeadline)
                ? Status.FAIL : Status.NOT_EVALUATED;
        } else if (observed.ingestedAt() == null
                || observed.publishedAt().isBefore(
                    observed.ingestedAt())) {
            publication = Status.NOT_EVALUATED;
        } else {
            publication = observed.publishedAt()
                .isAfter(publicationDeadline)
                ? Status.FAIL : Status.PASS;
        }

        return List.of(
            outcome(feed, "PRESENCE", Status.PASS, "EVENT_OBSERVED"),
            outcome(feed, "OCCURRENCE", occurrence,
                occurrence == Status.FAIL ? "BUSINESS_EVENT_LATE"
                    : occurrence == Status.PASS ? "OK" : "NO_EVENT_TIME"),
            outcome(feed, "ARRIVAL", arrival,
                arrival == Status.FAIL ? "ARRIVAL_DEADLINE_MISSED"
                    : arrival == Status.PASS ? "OK" : "NO_INGEST_TIME"),
            outcome(feed, "CAPTURE", capture,
                capture == Status.FAIL ? "SOURCE_CAPTURE_SLOW"
                    : capture == Status.PASS ? "OK"
                    : "INVALID_CAPTURE_TIMELINE"),
            outcome(feed, "TRANSPORT", transport,
                transport == Status.FAIL ? "TRANSPORT_SLOW"
                    : transport == Status.PASS ? "OK"
                    : "INVALID_TRANSPORT_TIMELINE"),
            outcome(feed, "PUBLISH", publication,
                publication == Status.FAIL ? "PUBLISH_DEADLINE_MISSED"
                    : publication == Status.PASS ? "OK"
                    : "AWAITING_OR_INVALID_PUBLISH_TIME")
        );
    }
}
```

### Ví dụ gọi Java

```java
import java.time.Duration;
import java.time.Instant;

class Example {
    public static void main(String[] args) {
        var policy = new TimelinessClassifier.Policy(
            Duration.ofMinutes(5),
            Duration.ofMinutes(20),
            Duration.ofMinutes(5),
            Duration.ofMinutes(10),
            Duration.ofMinutes(35));
        var expected = new TimelinessClassifier.Expected(
            "F3", Instant.parse("2026-12-10T10:00:00Z"));
        var observed = new TimelinessClassifier.Observed(
            "F3",
            Instant.parse("2026-12-10T10:12:00Z"),
            Instant.parse("2026-12-10T10:12:30Z"),
            Instant.parse("2026-12-10T10:13:00Z"),
            Instant.parse("2026-12-10T10:14:00Z"),
            Instant.parse("2026-12-10T10:16:00Z"));

        var results = TimelinessClassifier.evaluate(
            expected, observed, policy,
            Instant.parse("2026-12-10T11:30:00Z"));
        results.forEach(System.out::println);
        // OCCURRENCE = FAIL; ARRIVAL = PASS; TRANSPORT = PASS.
    }
}
```

Trong production:

- Cố định `Policy` cùng `rule_version` cho một run; không đọc lại tham số ở mỗi record khiến nửa batch dùng ngưỡng mới.
- Trước Java phải kiểm tra **event uniqueness/deduplication**, bản ghi thuộc đúng feed và đúng event type. Ví dụ giả định tất cả đã được xác minh.
- Đối với **timeline âm** như `ingested_at < source_emitted_at`, không dùng latency âm để đánh `PASS`; cần rule riêng `DQ-TIME-TIMESTAMP-ORDER` trả `FAIL` và điều tra đồng hồ/ánh xạ.
- `observed == null` không đồng nghĩa sự kiện phát sinh muộn; không có bằng chứng về `event_at`. Chỉ `PRESENCE` mới chuyển sang `FAIL` sau deadline nếu kỳ vọng nguồn đã được xác nhận.
- Khi chạy lại `F6` sau ngày khác, nếu không chốt `evaluatedAt`, trạng thái presence có thể đổi; muốn **reproduce**, lưu cả mốc đánh giá và dữ liệu nguồn.

## 9. Chọn metric đúng tử số/mẫu số

Một dashboard có thể hiển thị nhiều chỉ số timeliness. Cần công bố **population** và cách xử lý `NOT_APPLICABLE` / `NOT_EVALUATED`:

| Metric | Tử số | Mẫu số | Giá trị |
|---|---|---|---|
| **Occurrence deadline miss rate** | Feed có `event_at` sau hạn phát sinh | Feed có event time đủ tin cậy, **phải xảy ra theo lịch** | Đo chậm nghiệp vụ. |
| **Scheduled arrival miss rate** | Feed có `ingested_at` sau hạn nhận | Feed đã được đánh giá arrival | Đo dữ liệu đến trễ so với hạn tiêu thụ. |
| **Capture SLA breach rate** | `source_created_at - event_at` vượt SLA | Feed có cặp timestamp hợp lệ | Đo trễ ghi nhận nguồn. |
| **Transport SLA breach rate** | `ingested_at - source_emitted_at` vượt SLA | Feed có cặp timestamp hợp lệ | Đo trễ trong vận chuyển/ingestion. |
| **Publication SLA breach rate** | Feed công bố sau hạn hoặc chưa công bố khi đã quá hạn | Feed phải có bản công bố trong kỳ | Đo độ kịp thời tại điểm tiêu thụ. |
| **Timeliness evaluation coverage** | Feed có outcome `PASS` hoặc `FAIL` cho rule bắt buộc | Feed kỳ vọng cần kiểm tra rule | Biết được bao nhiêu feed đã có kết luận. |
| **Feed/batch presence rate** | Feed/partition nhận đủ theo policy | Feed/partition được lên lịch/manifest | Phát hiện sự vắng mặt hoàn toàn. |
| **Event-time late-window rate** | Event đến sau chính sách chốt window | Event thuộc cửa sổ/window expected | Đo tác động đến kết quả stream đã chốt. |

Với một rule bắt buộc trên population `R`:

\[
\mathrm{BreachRate}(\%) =
100 \times \frac{\#\mathrm{FAIL}}
{\#\mathrm{PASS}+\#\mathrm{FAIL}}
\]

\[
\mathrm{EvaluationCoverage}(\%) =
100 \times \frac{\#\mathrm{PASS}+\#\mathrm{FAIL}}
{\#\mathrm{ExpectedEligible}}
\]

**Đừng lấy trung bình đơn giản tỷ lệ theo từng nguồn** nếu lượng feed khác nhau; cần tổng tử số/tổng mẫu số. Khi mẫu số bằng 0, báo `N/A` và kiểm tra lịch/manifest thay vì gán 100% hoặc 0% tùy tiện.

### 9.1. SQL tính rate và coverage từ expected checks

Giả sử `dq_expected_timeliness_checks` có một dòng cho mỗi `(run_id, feed_id, rule_id)` thực sự bắt buộc; `dq_timeliness_results` có một kết quả cuối cho cùng khóa và `rule_version`.

```sql
WITH expected AS (
    SELECT feed_id, rule_id
    FROM dq_expected_timeliness_checks
    WHERE run_id = :run_id
),
results AS (
    SELECT feed_id, rule_id, outcome
    FROM dq_timeliness_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT e.rule_id, e.feed_id, r.outcome
    FROM expected AS e
    LEFT JOIN results AS r
      ON r.feed_id = e.feed_id AND r.rule_id = e.rule_id
)
SELECT
    rule_id,
    COUNT(*) AS expected_checks,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome IS NULL OR outcome = 'NOT_EVALUATED'
    ) AS not_evaluated_or_missing,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS','FAIL')), 0
        ), 2
    ) AS breach_rate_evaluated_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS evaluation_coverage_pct
FROM joined
GROUP BY rule_id
ORDER BY rule_id;
```

**Điều kiện trước khi chạy:** cả expected và results phải có **khóa duy nhất ở grain nêu trên**; nếu một rule được retry và ghi nhiều kết quả cuối, phép JOIN sẽ nhân mẫu số. Cũng cần anti-join để phát hiện kết quả thuộc feed/rule **ngoài** tập kỳ vọng, và policy rõ cho `NOT_APPLICABLE`.

**Ghi nhận riêng count và rate**: một feed có 1/1 trễ (100%) khác nhiều so với 1.000/1.000 trễ (100%). Đối với alert chất lượng, nên kết hợp **số lượng vi phạm**, tỷ lệ, xu hướng và độ quan trọng của nguồn.

## 10. Kiểm tra sự bất thường của timestamp trước khi suy nguyên nhân

Các công thức latency chỉ đáng tin nếu timestamp có nguồn gốc và ngữ nghĩa ổn định. Những vấn đề phổ biến:

| Bất thường | Nguyên nhân có thể | Ứng xử đúng |
|---|---|---|
| `event_at > ingested_at` | Đồng hồ nguồn đi trước; định nghĩa event time khác; dữ liệu tương lai. | Kiểm tra offset/clock skew và contract; không tự coi latency âm là đạt SLA. |
| `source_emitted_at > ingested_at` | Đồng hồ hai máy lệch hoặc sai mốc ghi. | Đánh `NOT_EVALUATED` cho transport latency và `FAIL` ở rule timestamp-order. |
| `event_at` thiếu | Nguồn không cung cấp mốc nghiệp vụ. | Rule completeness `FAIL`, occurrence timeliness `NOT_EVALUATED`. |
| `event_at` đã bị thay bởi `ingested_at` | ETL mất dấu thời điểm nghiệp vụ. | Sửa mapping/schema, giữ raw; tránh kết luận “luôn đúng giờ”. |
| Timestamp không có offset/timezone | Giờ địa phương có thể bị hiểu như UTC hoặc đổi DST. | Dùng quy ước timezone nguồn và parser chặt chẽ. |
| Thời gian bên nguồn được làm tròn về ngày | Không đủ độ phân giải để đo SLA 5–10 phút. | Ghi `NOT_EVALUATED` hoặc dùng rule cấp ngày phù hợp; không bịa phần giờ. |
| Quá nhiều event có `00:00:00` | Có thể là sentinel hoặc chỉ có ngày. | Profiling phân bố, đối chiếu schema và chủ nguồn. |
| Bản ghi backfill có `ingested_at` mới | Đến muộn là có thật, nhưng có thể là **replay có chủ đích**. | Tách `ingestion_mode` và chế độ đánh giá SLA, không xóa dấu vết. |

Với lịch theo giờ địa phương, ví dụ 10:00 Asia/Ho_Chi_Minh, hãy chuyển deadline sang **thời điểm tuyệt đối** theo timezone đã duyệt trước khi so. Không dùng một chuỗi “10:00” không có ngày và timezone để tính SLA giữa nhiều hệ thống.

## 11. Watermark, late data và chiến lược sửa kết quả

Khi event đến sau khi cửa sổ đã công bố, có vài chiến lược vận hành:

1. **Giữ cửa sổ mở trong thời gian cho phép:** tăng allowed lateness phù hợp với nhu cầu, nhưng có thể tăng độ trễ công bố.
2. **Xuất bản tạm rồi cập nhật:** hỗ trợ upsert/retraction/change log để tính lại aggregate khi late event đến. Consumer phải hiểu metric có thể bị hiệu chỉnh.
3. **Đưa late event vào side output hoặc quarantine:** giữ event, reason và thời điểm; dùng batch backfill sau khi có phê duyệt.
4. **Backfill theo partition:** tính lại kỳ bị ảnh hưởng một cách idempotent, công bố phiên bản/snapshot mới, không nhân doanh thu hoặc đếm trùng.
5. **Chặn hẳn dữ liệu đến quá muộn:** chỉ khi contract thực sự cho phép, có owner phê duyệt và cơ chế lưu bằng chứng; không âm thầm drop.

Một event xảy ra **sau** kỳ nghiệp vụ dự kiến có thể thuộc **kỳ khác**, hoặc là vi phạm quy trình “phải chốt kỳ X trước deadline”. Không tự động **đổi `event_at` thành `ingested_at`** để dồn mọi event vào kỳ xử lý hiện tại, vì sẽ làm sai báo cáo theo event time.

### 11.1. Reproduce và re-evaluate

**Reproduce:** dùng cùng raw snapshot, expected schedule, `evaluated_at`, cutoff, timestamp policy, watermark, allowed lateness và rule version để tái tạo kết quả trước.

**Re-evaluate:** chấp nhận event đến muộn, chỉnh sửa timestamp đã được xác minh, hoặc policy mới; ghi run/version mới cùng kết quả trước–sau. Chẳng hạn `F6` lúc 11:30 chưa đến nên presence `FAIL`; ngày hôm sau có bản backfill với `event_at = 10:04` và `ingested_at` thật của ngày hôm sau. Khi đánh giá lại:

- **Sự kiện thực tế có thể đã phát sinh đúng hạn** theo `event_at`.
- **Dữ liệu đã đến muộn** theo `ingested_at`.
- **Lần chạy cũ** vẫn phản ánh đúng rằng lúc 11:30 chưa có dữ liệu để phục vụ consumer.

Không ghi đè kết quả cũ rồi báo rằng ngày 10/12 không từng có sự cố.

## 12. Quality gate và xử lý theo nguyên nhân gốc

Tính kịp thời cấp bản ghi phải kết hợp với **đúng/sai về sự hiện diện** và SLA ở dataset:

| Sự cố | Đội chịu trách nhiệm chính (minh họa) | Hành động |
|---|---|---|
| `BUSINESS_EVENT_LATE` | Đơn vị nghiệp vụ vận hành sự kiện. | Điều tra quy trình phát sinh/chốt; xem upstream dependency. |
| `SOURCE_CAPTURE_SLOW` | Đội ứng dụng/DB nguồn. | Kiểm tra transaction, batch scheduler, backlog ghi nhận. |
| `TRANSPORT_SLOW` | Đội producer/broker/ingestion. | Kiểm tra queue lag, retry, mạng và consumer offset. |
| `ARRIVAL_DEADLINE_MISSED` | Điều phối liên hệ nguồn và ingestion. | Phân rã capture/transport; không gán một nguyên nhân khi chưa đủ timestamp. |
| `PUBLISH_DEADLINE_MISSED` | Đội transform/serving. | Kiểm tra xử lý, tài nguyên, publish transaction, downstream freshness. |
| `EXPECTED_FEED_MISSING` | Đội điều phối nguồn/manifest. | Kiểm tra lịch, partition, nguồn chưa gửi và cảnh báo quá hạn. |
| `INVALID_TIMESTAMP_TIMELINE` | Đội schema/nguồn và data platform. | Xác minh timezone, clock drift, mapping, nguồn tạo timestamp. |
| `LATE_EVENT_AFTER_WINDOW_CLOSE` | Đội streaming và owner metric. | Side output/retract/backfill theo policy, ghi các kỳ bị ảnh hưởng. |

Các SLA thực tế phụ thuộc mức quan trọng: dữ liệu tài chính, sự kiện cảnh báo hoặc bảng phục vụ quyết định thời gian thực có thể cần **quality gate chặn publish**; dữ liệu quan sát ít quan trọng có thể cho publish có nhãn **provisional/stale** và cảnh báo phù hợp.

Không đặt một ngưỡng duy nhất cho mọi nguồn. Một đối tác `PARTNER` gửi theo lô mỗi 30 phút không thể đo bằng SLA 5 phút của kênh `WEB` nếu contract đã duyệt cho phép nhịp khác. Cần **rule catalog có tham số** theo `source, event_type, timezone, business_calendar, effective_from/to, rule_version`.

### 12.1. Dấu vết tối thiểu

Với một lỗi timeliness, lưu:

```text
run_id / batch_id / source_system / feed_id / event_id
rule_id / rule_version / schedule_version
expected_at / occurrence_deadline / arrival_deadline
event_at / source_created_at / source_emitted_at
ingested_at / processed_at / published_at / evaluated_at
watermark / allowed_lateness / snapshot_cutoff
outcome / reason_code / measured_seconds / sla_seconds
owner / raw_payload_reference / checked_at
```

Phần metadata có thể được lưu tại bảng kết quả và lineage theo quyền truy cập. Nếu payload chứa thông tin cá nhân hoặc bí mật kinh doanh, không đính kèm bản ghi thô vào kênh cảnh báo công cộng.

### 12.2. Những cảnh báo đáng theo dõi

- **Arrival breach tăng nhưng occurrence vẫn đạt**: nghi nghẽn broker, mạng hoặc ingestion.
- **Occurrence breach tăng nhưng arrival còn đạt**: quy trình nghiệp vụ phát sinh chậm, pipeline không nhất thiết có lỗi.
- **Capture delay tăng một nguồn**: dịch vụ nguồn đang tạo bản ghi muộn so với sự kiện thực.
- **Published freshness xấu dù ingestion nhanh**: bottleneck transform, validation, materialization hoặc serving.
- **Watermark không tiến nhưng số receipt vẫn tăng**: có thể chỉ nhận lại event cũ hoặc nguồn không phát event-time mới.
- **`NOT_EVALUATED` tăng trong khi số `FAIL` giảm**: độ bao phủ suy giảm; không phải cải thiện chất lượng.
- **Có 0 dòng ở nguồn phải gửi**: phải kiểm tra manifest/lịch, không suy từ tỷ lệ lỗi trên các dòng đã nhận.

## 13. Bài thực hành: phân loại đúng hai kiểu trễ

Sử dụng dữ liệu sáu feed ở mục 4. Đề bài dùng một timezone UTC, mỗi feed dự kiến có đúng một event, không có retry và timestamp đã được xác minh.

### Bài 1 — Nhận diện nguyên nhân

1. Gán `ON_TIME_BOTH`, `ARRIVAL_LATE_ONLY`, `OCCURRENCE_LATE_ONLY`, `BOTH_LATE` hoặc `NOT_EVALUATED` cho `F1`–`F6`.
2. Vì sao `F3` không được gọi là late-arriving theo arrival deadline 10:20?
3. `F2` có `event_at = 10:03`, `source_emitted_at = 10:04`, `ingested_at = 10:26`. Tính transport latency và chỉ ra team cần điều tra đầu tiên.
4. `F4` có arrival muộn 10 phút so với hạn 10:20. Có thể khẳng định **10 phút này đều là trễ vận chuyển** không? Dùng các mốc nguồn và ingestion để giải thích.
5. `F5` được nhận lúc 10:10 nhưng công bố 11:05. Chiều chất lượng nào liên quan và rule nào phải `FAIL`?

### Bài 2 — Công thức và mẫu số

1. Tính occurrence breach rate, arrival breach rate, both-late rate, source capture breach rate, transport breach rate và publication breach rate trên **năm feed đã được đánh giá**.
2. Tính feed presence failure rate và evaluation coverage trên sáu feed kỳ vọng.
3. Nếu chỉ có `F1`, `F2`, `F3` trong dữ liệu raw, trong khi manifest vẫn yêu cầu sáu feed, việc tính `COUNT(*) FILTER (WHERE arrival_late) / COUNT(*)` có đủ không?
4. Nếu một feed `F7` được ghi “on-demand”, không có `expected_at` hay deadline occurrence, nên đánh `NOT_APPLICABLE` hay `FAIL` cho rule occurrence? Phải dựa trên điều kiện nào?

### Bài 3 — Event-time window và watermark

Một engine streaming có cửa sổ `[10:00, 10:10)` và chốt lúc 10:20.

1. Event `X` xảy ra 10:08, đến 10:25: thuộc cửa sổ nào, có được coi là late arrival cho cửa sổ không?
2. Event `Y` xảy ra 10:12, đến 10:14: vì sao nó **không** late-arriving cho cửa sổ `[10:10, 10:20)`?
3. Nếu kết quả cửa sổ đầu đã publish vào báo cáo, nêu hai phương án xử lý `X` và tác động đến consumer.
4. Vì sao watermark không thể thay thế manifest hoặc expected-event contract để bảo đảm nguồn đã gửi đủ?

### Bài 4 — SQL/Java và vận hành

1. Từ SQL mục 7, viết thêm một rule kiểm tra thứ tự `event_at <= source_created_at <= source_emitted_at <= ingested_at <= published_at` trên các mốc thực sự có mặt; đưa lỗi đồng hồ vào reason riêng.
2. Thử `source_emitted_at > ingested_at`; vì sao phải đánh transport `NOT_EVALUATED` và timestamp-order `FAIL`, không tính transport latency âm là PASS?
3. Dùng Java `TimelinessClassifier` với `F3`; kiểm tra occurrence `FAIL` nhưng arrival/transport `PASS`.
4. Giả sử `F6` đến ngày hôm sau dưới dạng backfill có `event_at = 10:04`. Hãy mô tả kết quả reproduce tại 11:30 ngày đầu và re-evaluate sau khi backfill.
5. Đề xuất một dashboard có ba đồ thị riêng cho occurrence breach, arrival breach, publication breach; ghi rõ mẫu số, rule version, nguồn và kỳ nghiệp vụ.

### Đáp án đối chiếu

| Feed | Loại trễ | Lý do |
|---|---|---|
| `F1` | `ON_TIME_BOTH` | Phát sinh 10:02 và đến 10:04. |
| `F2` | `ARRIVAL_LATE_ONLY` | Phát sinh 10:03 đúng hạn, đến 10:26 sau hạn 10:20; transport 22 phút. |
| `F3` | `OCCURRENCE_LATE_ONLY` | Phát sinh 10:12 sau 10:05, đến 10:14 vẫn trước 10:20. |
| `F4` | `BOTH_LATE` | Phát sinh 10:12, đến 10:30; capture 8 phút, transport 9 phút. |
| `F5` | `ON_TIME_BOTH` | Phát sinh 10:04, đến 10:10; nhưng publish trễ lúc 11:05. |
| `F6` | `NOT_EVALUATED` | Chưa có event; presence sau hạn là `FAIL`. |

Trên năm feed có dữ liệu:

- Occurrence breach `= 2/5 = 40%`.
- Arrival breach `= 2/5 = 40%`.
- Both late `= 1/5 = 20%`.
- Capture breach `= 1/5 = 20%`.
- Transport breach `= 1/5 = 20%`.
- Publication breach `= 2/5 = 40%`.

Trên sáu feed kỳ vọng:

- Presence failure `= 1/6 ≈ 16,67%`.
- Timeliness evaluation coverage `= 5/6 ≈ 83,33%`.

Đối với `X`, event time 10:08 thuộc cửa sổ `[10:00, 10:10)`; arrival 10:25 sau khi đã chốt 10:20 nên cần cập nhật lại kết quả hoặc đưa sang nhánh late-event theo policy. `Y` thuộc cửa sổ `[10:10, 10:20)` và đến nhanh; việc nó xảy ra sau **deadline nghiệp vụ 10:05** không tự làm nó late-arriving trong cửa sổ thứ hai.

Nếu `F6` được backfill ngày sau, lần chạy tại 11:30 vẫn có bằng chứng đúng rằng feed **chưa hiện diện**; lần đánh giá mới có thể xác nhận `event_at = 10:04` đúng hạn phát sinh nhưng `ingested_at` thật đã quá hạn nhận. Không viết đè lịch sử cũ mà không có run/version.

## 14. Checklist đưa quy tắc timeliness vào DATA_QUALITY

1. **Xác định event được kỳ vọng:** có lịch hoặc trigger thực sự không? Không đánh mọi sự kiện on-demand là “phát sinh muộn”.
2. **Lưu các mốc có nguồn gốc rõ:** `event_at`, `source_created_at`, `source_emitted_at`, `ingested_at`, `processed_at`, `published_at` và `expected_at`.
3. **Tách các SLA:** occurrence, source capture, transport, scheduled arrival, publication và late-window policy.
4. **Chốt timezone và độ chính xác:** ISO timestamps có offset/`timestamptz`/`Instant`; không tự điền timestamp nguồn bằng giờ nhận.
5. **Kiểm tra timestamp trước tính độ trễ:** thiếu, đảo thứ tự, thời điểm tương lai, clock skew và độ phân giải không đủ.
6. **Giữ population độc lập:** manifest, expected feed/partition, event ID, uniqueness và batch presence.
7. **Tách outcome:** `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED`; lưu reason và không tính kết quả chưa đánh giá thành đạt.
8. **Metric đúng mẫu số:** tỷ lệ SLA miss theo phần đã kiểm tra, coverage theo tập kỳ vọng, số lượng vi phạm và độ trễ theo từng chặng.
9. **Watermark có policy:** phân biệt out-of-order với late-arrival sau cửa sổ; chọn retraction, backfill, quarantine hoặc drop có phê duyệt.
10. **Có thể tái hiện:** chốt `evaluated_at`, snapshot, rule/schedule version, cutoff, watermark, ngưỡng và lịch sử kết quả khi replay.
11. **Giao đúng trách nhiệm:** nghiệp vụ xử lý occurrence-late, nguồn xử lý capture-late, ingestion xử lý transport-late, serving xử lý publish-late.
12. **Giám sát xuyên pipeline:** cảnh báo theo nguồn, ca làm việc và kỳ nghiệp vụ; kết hợp completeness, validity, consistency, uniqueness và accuracy ở các bước liên quan.

**Ghi nhớ:** Một bản ghi **đến muộn** là bản ghi **không đến đúng hạn đã định**; một sự kiện **phát sinh muộn** là hoạt động nghiệp vụ **không xảy ra đúng hạn**, với điều kiện thực sự tồn tại lịch/trigger để kiểm tra. Thời điểm nguồn ghi nhận, nguồn phát, pipeline tiếp nhận và bảng công bố còn tạo thêm những dạng trễ độc lập. Khi định nghĩa đúng từng mốc, đo đúng mẫu số và xử lý sự kiện đến muộn bằng SQL/Java có kiểm soát, hệ thống DATA_QUALITY mới biết **điều gì trễ, trễ ở đâu, ai xử lý và ảnh hưởng đến kết quả nào**.
