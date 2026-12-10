# Phát hiện dữ liệu đến muộn, thiếu kỳ và ngừng cập nhật

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **dữ liệu đến muộn**, **kỳ dữ liệu bị thiếu** và **luồng ngừng cập nhật**; xác định bằng chứng cần có trước khi phát cảnh báo.
2. Phân biệt **event time**, **source commit time**, **ingest time**, **available/publish time**, **business period**, **cutoff** và **watermark** để định nghĩa SLA tính kịp thời chính xác.
3. Thiết lập **lịch kỳ vọng** theo nguồn, vùng giờ, ngày làm việc và phiên bản; không coi kỳ không có dữ liệu hợp lệ là một kỳ bị mất.
4. Tính **delivery latency**, **tỷ lệ đúng hạn**, **độ bao phủ kỳ**, **số kỳ quá hạn**, **tuổi dữ liệu** và **thời gian ngừng tiến triển** với mẫu số được công bố.
5. Phát hiện và phân loại lỗi qua **PostgreSQL** và **Java 17+**, bao gồm trường hợp đến muộn nhưng đã phục hồi, kỳ chưa đến hạn, kỳ chỉ có bản tạm và dữ liệu chờ nguồn xác nhận.
6. Thiết kế evidence, dashboard, cảnh báo, retry/backfill và chính sách xử lý dữ liệu muộn mà **không làm mất lịch sử sự cố**.

**Bối cảnh:** Bài thuộc chương **Tính kịp thời** của module **DATA_QUALITY**. Module đánh giá độ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, kết hợp data profiling, thiết kế quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Chỉ kiểm tra timestamp đúng định dạng không đủ: một timestamp hoàn toàn hợp lệ vẫn có thể được công bố **sau thời điểm người dùng cần nó**, hoặc dữ liệu **không xuất hiện** đúng một kỳ cam kết.

## 1. Ba loại sự cố khác nhau

Giả sử pipeline nhận báo cáo bán hàng hằng ngày; theo hợp đồng, dữ liệu **ngày D theo giờ Việt Nam** phải sẵn sàng trước **08:00 ngày D+1**.

| Trường hợp | Dữ liệu kỳ 09/12 | Thời điểm kiểm tra 10/12 12:00 +07 | Nhận định |
| --- | --- | --- | --- |
| A | Đã công bố hoàn chỉnh lúc 07:45 ngày 10/12 | Đã có và trước hạn | **Đúng hạn** |
| B | Đã công bố hoàn chỉnh lúc 10:30 ngày 10/12 | Có, nhưng sau hạn 2 giờ 30 phút | **Đến muộn, đã phục hồi** |
| C | Không có bản công bố cuối cùng, hạn 08:00 đã qua | Chưa có kỳ dữ liệu cần thiết | **Thiếu kỳ sau hạn** |
| D | Có dữ liệu bản tạm, chưa có bằng chứng `FINALIZED` | Không thể xem bản tạm là đã hoàn tất | **Kỳ chưa hoàn chỉnh/quá hạn** |
| E | Các kỳ 07/12, 08/12, 09/12 đều thiếu và checkpoint không tiến triển | Nhiều kỳ liên tiếp không cập nhật | **Nghi ngờ ngừng cập nhật** |
| F | Theo lịch nghiệp vụ không có batch chủ nhật | Không kỳ vọng dữ liệu vào ngày nghỉ đó | **Không áp dụng**, không phải kỳ bị thiếu |

**Dữ liệu đến muộn** đòi hỏi ta biết **hạn** và **thời điểm hoàn tất thực tế**. **Thiếu kỳ** đòi hỏi ta biết **kỳ nào bắt buộc phải tồn tại** và **đã quá hạn chưa**. **Ngừng cập nhật** thường là một **triệu chứng kéo dài** của không có tiến triển khi **đáng lẽ phải có**, cần kết hợp lịch kỳ vọng, dữ liệu công bố và tín hiệu vận hành. Ba loại này có quan hệ nhưng không đồng nhất.

### 1.1. Một cảnh báo chỉ dựa trên `MAX(updated_at)` có thể sai

Nếu nguồn chỉ chạy trong ngày làm việc, thứ Hai sau một kỳ nghỉ dài có thể thấy `last_updated_at` cách hiện tại vài ngày; điều đó **không tự chứng minh pipeline đã dừng**. Ngược lại, pipeline ghi heartbeat mỗi phút nhưng không cập nhật bảng nghiệp vụ có thể khiến `MAX(heartbeat_at)` luôn mới, trong khi dữ liệu thực tế đã ngừng.

Phải phân biệt **sự sống của hạ tầng** với **tiến triển của dữ liệu nghiệp vụ**.

## 2. Chọn đúng đồng hồ và định nghĩa “đến”

Một hệ thống có thể ghi nhiều mốc thời gian cho cùng một sự kiện:

| Trường | Ý nghĩa | Ứng dụng |
| --- | --- | --- |
| `event_at` | Thời điểm sự kiện diễn ra trong nghiệp vụ | Phân kỳ theo event time, độ trễ từ sự kiện |
| `produced_at` / `source_committed_at` | Khi producer phát sự kiện hoặc transaction được commit | Đo độ trễ nguồn, queue và CDC |
| `broker_received_at` | Khi broker tiếp nhận thông điệp | Tách độ trễ producer → broker |
| `ingested_at` | Khi pipeline/consumer đã đọc hoặc ghi staging | Đo thời gian vận chuyển vào kho |
| `transformed_at` | Khi job biến đổi kết thúc | Đo thời gian xử lý biến đổi |
| `available_at` / `published_at` | Khi bản dữ liệu đạt điều kiện sử dụng của downstream | Đo **độ kịp thời người dùng thực nhận** |
| `evaluated_at` | Khi công cụ DQ thực hiện kiểm tra | Mốc kiểm tra, không phải mốc dữ liệu được công bố |

Ví dụ:

```text
event_at       = 2026-12-09T23:58:00+07:00
source_commit  = 2026-12-09T23:59:00+07:00
ingested_at    = 2026-12-10T00:02:00+07:00
available_at   = 2026-12-10T00:10:00+07:00
```

Độ trễ từ sự kiện đến khả dụng: **12 phút**; độ trễ từ commit nguồn đến ingest: **3 phút**; độ trễ từ ingest đến khả dụng: **8 phút**. Khi SLA là “dữ liệu khả dụng trong vòng 15 phút kể từ event”, đây là **đúng hạn**. Nếu chỉ so `event_at` với `ingested_at` thì đo nhầm một chặng và có thể báo đạt dù lớp phục vụ dữ liệu vẫn chưa xuất bản.

### 2.1. Các công thức cơ bản

Với sự kiện `i` có thời điểm sự kiện `t_event,i` và khả dụng `t_available,i`:

\[
L_i=t_{\mathrm{available},i}-t_{\mathrm{event},i}.
\]

Với SLA độ trễ tối đa `s_i`, khi các đồng hồ hợp lệ và sự kiện được phép đo:

\[
\operatorname{onTime}(i)=\mathbb{1}(0\le L_i\le s_i).
\]

Giá trị **`L_i < 0`** không nên tự coi là “cực kỳ nhanh”: có thể nguồn đặt thời gian tương lai, đồng hồ bị lệch, trường mốc không cùng ngữ nghĩa hoặc sự kiện được lên lịch trước khi xuất bản. Cần mã `CLOCK_SKEW_OR_TIME_SEMANTICS` hoặc rule validity tương ứng. Đôi khi nghiệp vụ **cho phép event time tương lai**; khi đó hợp đồng độ trễ phải có cách hiểu khác.

Với kỳ `p` có hạn công bố `due_at,p` và mốc công bố **hoàn chỉnh** `final_available_at,p`:

\[
\Delta_p=t_{\mathrm{final\_available},p}-t_{\mathrm{due},p}.
\]

Nếu `Δ_p > 0`: kỳ **hoàn tất muộn**. Nếu tại cutoff `as_of` đã qua hạn mà chưa có bản hoàn chỉnh: **kỳ chưa đáp ứng**; không thể tính một `Δ_p` kết thúc chính xác, nhưng có thể đo **overdue age** tính tới `as_of`.

### 2.2. Dùng instant để đo, dùng zone để định nghĩa kỳ

Lưu `event_at`, `available_at`, `due_at` dưới dạng instant (`TIMESTAMPTZ` trong PostgreSQL, `Instant` trong Java), kèm **IANA zone ID** nếu cần chuyển từ lịch địa phương thành ranh giới kỳ. Ngày nghiệp vụ của chi nhánh Việt Nam có thể bắt đầu lúc `00:00` ở `Asia/Ho_Chi_Minh`; chi nhánh New York dùng quy tắc vùng riêng và có ngày DST dài **23 hoặc 25 giờ**.

Không mặc định **mỗi ngày kinh doanh luôn dài đúng 24 giờ**, hoặc chia epoch giây cho 86.400 để tìm ngày địa phương ở mọi vùng. Với scheduler có giờ địa phương nằm vào DST gap/overlap, phải có chính sách phân giải hoặc lịch kỳ vọng đã được duyệt. Không dùng timezone của session SQL làm định nghĩa nghiệp vụ không công bố.

## 3. Ba lớp thời gian cần theo dõi đồng thời

**Thời gian sự kiện (event time)** trả lời “sự kiện thuộc kỳ nào?”. **Thời gian xử lý (processing time)** trả lời “hệ thống thấy nó khi nào?”. **Thời điểm đóng sổ/cutoff (assessment as-of)** trả lời “đến lúc đánh giá, ta đã biết những gì?”.

Ví dụ sự kiện thuộc ngày 09/12 nhưng được nạp lúc 10/12 09:00:

- Khi đo **dữ liệu ngày 09/12**, dùng `event_at` hoặc `business_date`, **không** phân nhóm theo ngày `ingested_at`.
- Khi đo **đến muộn**, dùng `available_at` so với hạn của kỳ 09/12.
- Khi tái hiện báo cáo lúc 10/12 08:00, **không** dùng bản được công bố 09:00 để nói kỳ đó đã có đúng hạn.
- Khi đánh giá lại lúc 12:00, kỳ có thể là **LATE_RECOVERED**, nhưng kết luận **MISSING_AT_DEADLINE** tại 08:00 cần được giữ nếu báo cáo SLA có yêu cầu lịch sử.

Đối với luồng sự kiện thời gian thực, còn cần định nghĩa **watermark**, **allowed lateness/grace** và mốc đóng cửa sổ. Watermark là một **khẳng định/ước lượng của hệ thống xử lý về tiến triển event time**; nó **không tự chứng minh mọi event ID kỳ vọng đã tới**. Để kết luận đầy đủ, có thể cần manifest, số sequence, checksum, source commit offset hoặc đối soát source–target.

## 4. Thiết kế lịch kỳ vọng trước khi phát hiện “thiếu”

Muốn biết kỳ nào bị thiếu, trước hết phải biết **những kỳ nào đáng lẽ tồn tại**. Nếu chỉ quan sát các partition đang có và tìm khoảng trống giữa hai ngày, ta dễ:

- Báo thiếu **ngày nghỉ hợp lệ**.
- Bỏ qua **ngày đầu hoặc ngày cuối của phạm vi đang kiểm tra** nếu không có bản ghi nào ở gần ranh giới.
- Không phân biệt “source không có giao dịch” với “pipeline không tạo output dù đáng lẽ phải có”.
- Không phát hiện pipeline **dừng hoàn toàn** nếu dựa vào `MAX(partition_date)` từ bảng đích mà không biết lịch phải chạy tiếp.

Một bảng **expected periods** được sinh từ hợp đồng lịch/nguồn có thể chứa:

```text
expected_periods(
    pipeline_id,
    period_id,             -- ví dụ orders-2026-12-09
    business_date,
    period_start_at,       -- TIMESTAMPTZ
    period_end_at,         -- TIMESTAMPTZ, nửa mở
    due_at,                -- hạn hoàn tất theo SLA
    is_required,           -- kỳ có bắt buộc kiểm tra không
    minimum_rows,          -- NULL = chưa có ràng buộc về số dòng
    schedule_version,
    source_manifest_ref
)
```

**Định nghĩa `minimum_rows` rất quan trọng:**

- `minimum_rows=0`: bản công bố **hoàn chỉnh và rỗng** có thể hợp lệ; không được gọi là thiếu kỳ nếu manifest đã chứng minh kỳ đó kết thúc hợp lệ.
- `minimum_rows>0`: sau khi chốt, bản rỗng không thỏa điều kiện số lượng.
- `minimum_rows=NULL`: không có căn cứ đặt số dòng tối thiểu. Có thể kiểm tra **sự tồn tại của công bố cuối cùng** nhưng không suy ra số dòng 0 đúng hay sai.
- Nếu nguồn có **expected event IDs/count** từ một manifest đã chốt, hãy đối soát trực tiếp tập kỳ vọng để phân biệt **đủ kỳ** với **đủ từng sự kiện**. Một partition có 100 dòng có thể vẫn thiếu 20 event và chứa 20 bản trùng.

### 4.1. Lịch kỳ vọng không chỉ là chuỗi ngày liên tục

| Nguồn | Lịch được phép | Ví dụ hạn | Trường hợp không phát sinh là hợp lệ |
| --- | --- | --- | --- |
| Bán hàng hằng ngày | Mỗi ngày lịch theo vùng nghiệp vụ | 08:00 ngày kế tiếp | Không mặc định; tùy `minimum_rows`/manifest |
| Quyết toán | Ngày làm việc theo lịch tài chính | 10:00 ngày kế tiếp có xử lý | Cuối tuần/ngày nghỉ có thể không có kỳ |
| Cảm biến | Mỗi 5 phút khi thiết bị `ACTIVE` | 1 phút sau mỗi cửa sổ | Thiết bị bảo trì có kế hoạch |
| CDC | Liên tục khi bảng nguồn hoạt động | SLA độ trễ 2 phút | Nguồn không đổi dữ liệu, heartbeat vẫn có thể hợp lệ |
| Báo cáo tuần | Mỗi tuần kết thúc vào thứ được quy định | Thứ Hai 09:00 vùng nghiệp vụ | Không cần có partition theo từng ngày |

**Không tự tạo mọi ngày rồi gắn `MISSING`.** Lịch có chủ sở hữu, vùng, hiệu lực và phiên bản; ngày nghỉ hoặc lịch bảo trì phải được xác minh. Một khoảng `is_required=false` có thể là `NOT_APPLICABLE`, không phải sự cố.

### 4.2. Hạn và khoảng chờ

Tách:

- **Period end:** thời điểm cửa sổ dữ liệu đóng về mặt nghiệp vụ.
- **Due time:** hạn cam kết sản phẩm dữ liệu sẵn sàng.
- **Grace period:** độ trễ bổ sung dùng cho xử lý kỹ thuật/cảnh báo nếu được duyệt. Không tự âm thầm cộng grace vào SLA gốc.
- **Evaluation cutoff:** mốc thực hiện phép kiểm tra, cố định trong bằng chứng.

Ví dụ kỳ ngày 09/12 kết thúc `2026-12-10 00:00+07`, phải sẵn sàng `08:00+07`; grace cảnh báo 15 phút. Tại 08:05:

- **SLA đã quá hạn** nếu dữ liệu chưa hoàn tất.
- Hệ thống cảnh báo có thể đang trong **grace trước khi paging**.
- Không được đổi sự thật “quá hạn” thành “đúng hạn” chỉ vì chưa gọi người trực.

Nên lưu cả `due_at` và `alert_after_at` nếu có grace, phân biệt **SLA compliance** với **alert routing policy**.

## 5. Hợp đồng phát hiện timeliness

Một rule chuẩn nên mô tả:

| Thành phần | Nội dung cần công bố |
| --- | --- |
| `rule_id` / `rule_version` | Rule nào và định nghĩa nào của “kịp thời” |
| `pipeline_id` / `source_system` | Nguồn được đo và người chịu trách nhiệm |
| `grain` | Một event, một kỳ dữ liệu, một partition hay một job run |
| `business_window` / `time_zone` | Ngày, giờ, vùng và lịch hiệu lực |
| `expected_schedule_version` | Nguồn lịch có thẩm quyền |
| `due_at` / `max_latency` | Hạn kỳ hoặc SLA từng sự kiện |
| `readiness_condition` | Khi nào được xem là “đã công bố hoàn chỉnh” |
| `source_manifest_ref` | Bằng chứng kỳ vọng từ nguồn |
| `as_of` / `snapshot_id` | Mốc và phiên bản đánh giá |
| `severity` / `owner` / `retry_policy` | Phản ứng khi phát hiện sự cố |

Ví dụ hợp đồng:

```yaml
rule_id: DQ.ORDERS.DAILY_PERIOD_TIMELINESS
rule_version: "1.0.0"
pipeline_id: orders-daily-vn
scope: PERIOD
business_timezone: Asia/Ho_Chi_Minh
period: calendar_day
required_schedule: all_calendar_days
deadline_local_time: "08:00:00"
deadline_relation: next_calendar_day
completeness_condition: FINALIZED_PUBLICATION
minimum_rows_policy: from_approved_source_manifest
warning_grace_minutes: 15
as_of_policy: fixed_in_each_run
```

Đây là **cấu hình minh họa**, không phải định dạng mặc định của một công cụ cụ thể. Nếu pipeline quyết toán chạy theo **ngày làm việc**, thay `all_calendar_days` bằng lịch tài chính có phiên bản và áp dụng quy tắc ngày làm việc tiếp theo rõ ràng.

## 6. Phân loại trạng thái phát hiện

Để không biến thiếu dữ liệu thành lỗi sai hoặc thành công giả, nên có các trạng thái:

| `outcome` | Điều kiện | Phản ứng |
| --- | --- | --- |
| `NOT_APPLICABLE` | Kỳ không nằm trong lịch bắt buộc hoặc nguồn đang được tạm dừng có phê duyệt | Không tính như kỳ lỗi |
| `WINDOW_OPEN` | Kỳ đang diễn ra, chưa đến thời điểm kết thúc | Quan sát, không kết luận thiếu |
| `AWAITING_DEADLINE` | Kỳ đã kết thúc nhưng chưa đến `due_at` và chưa có công bố cuối | Chờ hoặc cảnh báo dự đoán |
| `ON_TIME` | Có bản `FINALIZED` hợp lệ trước hoặc đúng `due_at` | Đạt SLA kỳ |
| `LATE_RECOVERED` | Bản `FINALIZED` hợp lệ đầu tiên xuất hiện sau hạn | Ghi thời gian muộn và sự cố đã phục hồi |
| `MISSING_PERIOD` | Quá hạn, có kỳ bắt buộc, không có công bố cuối | Điều tra nguồn/ingest, yêu cầu backfill |
| `PARTIAL_AFTER_DEADLINE` | Quá hạn, chỉ có bản tạm/đang xử lý | Theo dõi tiến triển và điều kiện chốt |
| `EMPTY_WHEN_DATA_EXPECTED` | Bản cuối có 0 dòng nhưng manifest yêu cầu có dữ liệu | Điều tra completeness, không gọi ON_TIME |
| `INSUFFICIENT_ROWS` | Bản cuối ít hơn số tối thiểu có căn cứ | Đối soát ID/count nguồn, không tự bù |
| `REFERENCE_NOT_READY` | Lịch/manifest/chứng cứ nguồn thiếu hoặc chưa được chốt | Không gắn sai lệch cho đích |
| `EVALUATION_ERROR` | Truy vấn, hạ tầng đo hoặc parser gặp lỗi | Báo lỗi hệ thống DQ |

Một kỳ `MISSING_PERIOD` sau đó có dữ liệu được nạp bù có thể chuyển sang **`LATE_RECOVERED` trong lần đánh giá mới**. Không sửa âm thầm kết quả lịch sử tại cutoff cũ; giữ cả hai bản để tính SLA và điều tra.

### 6.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Kỳ kỳ vọng + cutoff + schedule version"] --> B{"Lịch/manifest đã xác minh?"}
    B -->|Chưa| C["REFERENCE_NOT_READY"]
    B -->|Có| D{"Kỳ bắt buộc?"}
    D -->|Không| E["NOT_APPLICABLE"]
    D -->|Có| F{"Đã đóng cửa sổ?"}
    F -->|Chưa| G["WINDOW_OPEN"]
    F -->|Đã| H{"Có bản FINALIZED hợp lệ tại as-of?"}
    H -->|Có| I{"Số dòng/chứng cứ đạt điều kiện?"}
    I -->|Không| J["EMPTY / INSUFFICIENT_ROWS"]
    I -->|Có| K{"Lần FINALIZED hợp lệ đầu <= due_at?"}
    K -->|Có| L["ON_TIME"]
    K -->|Không| M["LATE_RECOVERED"]
    H -->|Không| N{"as-of đã quá due_at?"}
    N -->|Chưa| O["AWAITING_DEADLINE"]
    N -->|Rồi| P{"Có bản PROVISIONAL?"}
    P -->|Có| Q["PARTIAL_AFTER_DEADLINE"]
    P -->|Không| R["MISSING_PERIOD"]
```

**Điều kiện “FINALIZED hợp lệ”** không chỉ là cờ do đích tự ghi. Nếu sản phẩm yêu cầu đối soát đủ các ID nguồn, một bản `FINALIZED` nhưng thiếu event vẫn không đủ. Đặt điều kiện hoàn tất theo **định nghĩa người tiêu dùng** và nguồn tham chiếu đáng tin.

## 7. Các chỉ số cần đi cùng nhau

Gọi:

- `P`: số **kỳ bắt buộc và đã đến hạn** trong phạm vi đánh giá.
- `F`: số kỳ trong `P` đã hoàn tất hợp lệ tại `as_of`.
- `T`: số kỳ trong `P` hoàn tất đúng hạn.
- `L`: số kỳ trong `P` hoàn tất muộn.
- `M`: số kỳ trong `P` còn thiếu/chưa hoàn tất tại cutoff.

Khi các kỳ được phân loại loại trừ nhau và không có trường hợp tham chiếu không thể xác minh:

\[
P=T+L+M,
\qquad F=T+L.
\]

Một dashboard nên công bố:

\[
\text{Period completion coverage}=\frac{F}{P},\quad P>0.
\]

\[
\text{Period on-time rate}=\frac{T}{P},\quad P>0.
\]

\[
\text{Timeliness among completed periods}=\frac{T}{F},\quad F>0.
\]

Hai tỷ lệ cuối **khác nhau**: `T/F` có thể cao dù phần lớn kỳ chưa tới. Vì thế, luôn dùng **on-time/expected** hoặc coverage đi kèm **on-time/completed**. Với kỳ `REFERENCE_NOT_READY`, hãy để chúng trong nhóm **chưa đủ căn cứ** và công bố `reference_coverage` riêng thay vì tự coi chúng là `M`.

### 7.1. Event-level metrics không thấy sự kiện chưa nhận

Trong tập sự kiện **đã nhận và kiểm tra được**:

\[
\text{Observed event on-time rate}=
\frac{\#(\text{delivered events with valid latency}\le SLA)}
{\#(\text{delivered events with valid latency})}.
\]

Ví dụ nguồn có **1.000 sự kiện được manifest xác nhận**, pipeline mới nhận **900**, trong 900 đó **882** có latency đúng hạn, **18** muộn:

- `observed_on_time_rate=882/900=98%`.
- `received_coverage=900/1000=90%`.
- `verified_on_time_share_of_expected=882/1000=88,2%`.

**Không** công bố “98% sự kiện của kỳ đúng hạn” mà bỏ qua **100 sự kiện chưa đến**. Nếu chưa có manifest/source count, phải ghi rõ không xác định được độ bao phủ thực sự, không suy đoán 100% sự kiện đã tới.

### 7.2. Percentile và SLA

Độ trễ trung bình nhỏ không đảm bảo tail latency tốt. Nên đo `p50`, `p95`, `p99` và số sự kiện vượt ngưỡng, với **đơn vị, cửa sổ và số mẫu**. Trước khi tính percentile cần bỏ/đánh dấu:

- Timestamp bị thiếu hoặc sai định dạng.
- Latency âm cần điều tra clock skew.
- Các dòng duplicate/retry được đếm lặp nhưng contract chỉ cho một event ID.
- Sự kiện lịch sử được backfill có SLA khác.

Nếu `p95=12 phút` và SLA mỗi sự kiện là 10 phút, không suy ra chính xác có bao nhiêu phần trăm sự kiện vi phạm mà không xem phân bố và cách định nghĩa percentile. Để báo SLA, nên đếm trực tiếp số sự kiện `latency > 10 phút` trên tập đánh giá được.

### 7.3. Freshness và stagnation

`freshness_age(as_of) = as_of - last_available_business_update_at` đo tuổi của cập nhật nghiệp vụ gần nhất. Nhưng:

- Nguồn không có biến động hợp lệ vẫn có thể “cũ” dù pipeline khỏe.
- Job có thể ghi lại chính bảng mỗi phút mà dữ liệu nguồn không tiến triển.
- Thời gian heartbeat gần nhất chỉ chứng minh thành phần có gửi tín hiệu, **không** chứng minh dữ liệu đã xuất bản.

Để phát hiện ngừng cập nhật, kết hợp **kỳ đến hạn chưa có công bố**, **cursor/offset không tiến triển**, **job run/heartbeat** và **lịch bảo trì/đóng nguồn**. Cần dùng cả **tín hiệu tiến triển có ý nghĩa** lẫn bằng chứng kỳ được kỳ vọng.

## 8. PostgreSQL: mô hình dữ liệu cho bài thực hành

Các truy vấn dưới đây minh họa **PostgreSQL**, dùng cửa sổ và cutoff cố định để tái hiện kết quả. Cấu trúc nguồn giả định:

```text
event_delivery_audit(
    event_id TEXT,                 -- một event logic đã được khử trùng
    pipeline_id TEXT,
    event_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ,
    business_date DATE,
    source_system TEXT
)

expected_periods(
    pipeline_id TEXT,
    period_id TEXT,
    period_start_at TIMESTAMPTZ,
    period_end_at TIMESTAMPTZ,
    business_date DATE,
    due_at TIMESTAMPTZ,
    is_required BOOLEAN,
    minimum_rows BIGINT,
    schedule_version TEXT,
    source_manifest_ref TEXT
)

partition_publications(
    publication_id TEXT,
    pipeline_id TEXT,
    period_id TEXT,
    publication_version BIGINT,
    state TEXT,                    -- PROVISIONAL / FINALIZED
    row_count BIGINT,
    available_at TIMESTAMPTZ,
    source_snapshot_id TEXT,
    target_snapshot_id TEXT
)

pipeline_heartbeats(
    pipeline_id TEXT,
    component TEXT,                -- PRODUCER / CONSUMER / TRANSFORM
    observed_at TIMESTAMPTZ,
    sequence_position TEXT,
    health_state TEXT
)
```

**Giả định và yêu cầu trước khi dùng truy vấn:**

1. `expected_periods` do lịch được chủ sở hữu phê duyệt sinh ra. Các kỳ loại trừ nhau theo `(pipeline_id, period_id, schedule_version)` và có `period_start_at < period_end_at <= due_at` theo contract.
2. `event_delivery_audit` có **một dòng cho mỗi event ID logic** trong snapshot đang đo; nếu lưu nhiều retry, cần xác định lúc nào event **đầu tiên thực sự khả dụng** và không đếm lặp.
3. `partition_publications` có version, lịch sử bất biến và nguồn chứng cứ. `state='FINALIZED'` phải được xác nhận đủ điều kiện người tiêu dùng, không chỉ là job chạy xong.
4. Các ví dụ dùng một phiên bản `schedule_version='daily-v1'`. Nếu nhiều bản lịch có hiệu lực chồng nhau, cần giải quyết version trước khi đo; không tính nhiều kỳ “ảo” trùng nhau.
5. Mốc `as_of` trong ví dụ: `2026-12-10 12:00:00+07`. Không sử dụng `now()` âm thầm cho báo cáo cần tái hiện.

## 9. SQL: phát hiện từng sự kiện đến muộn

Giả sử nguồn `payments-stream-vn` cam kết sự kiện khả dụng cho downstream trong **15 phút kể từ `event_at`**, và dữ liệu sự kiện sau khi parse đã được giữ dưới dạng `TIMESTAMPTZ`.

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of,
        INTERVAL '15 minutes' AS max_latency
),
scoped AS (
    SELECT a.*
    FROM event_delivery_audit AS a
    CROSS JOIN params AS p
    WHERE a.pipeline_id = 'payments-stream-vn'
      AND a.event_at >= TIMESTAMPTZ '2026-12-09 00:00:00+07'
      AND a.event_at <  TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND a.available_at <= p.as_of
),
evaluated AS (
    SELECT a.*,
        EXTRACT(EPOCH FROM (available_at - event_at))
            AS latency_seconds,
        CASE
            WHEN event_at IS NULL OR available_at IS NULL
                THEN 'INDETERMINATE_MISSING_TIME'
            WHEN available_at < event_at
                THEN 'CLOCK_SKEW_OR_TIME_SEMANTICS'
            WHEN available_at - event_at > p.max_latency
                THEN 'LATE'
            ELSE 'ON_TIME'
        END AS latency_outcome
    FROM scoped AS a
    CROSS JOIN params AS p
)
SELECT event_id, source_system, event_at, ingested_at,
       available_at, latency_seconds, latency_outcome
FROM evaluated
ORDER BY event_at, event_id;
```

**Giới hạn có chủ đích:** Query lấy sự kiện **đã có `available_at` trước cutoff**. Sự kiện **chưa tới** không xuất hiện trong bảng và không thể suy ra từ query này; phải dùng manifest/source event ID hoặc đối soát để tính coverage. Nếu `event_at` là `NULL`, điều kiện `WHERE a.event_at >= ...` loại dòng ngay từ `scoped`; cần **rule completeness/timestamp validity riêng** trên toàn bộ đầu vào để đếm những dòng chưa định kỳ được. Vì vậy nhánh `event_at IS NULL` trong `evaluated` chỉ là phòng vệ và **không thay thế** phép đo thiếu timestamp.

Tương tự, `available_at` null không được xem là đã giao; nếu cần theo dõi **chưa công bố**, dùng bảng sự kiện kỳ vọng hoặc trạng thái pending riêng, không chỉ dựa trên `event_delivery_audit` đã có mốc available. Latency âm cũng cần được phân loại trước khi tính trung bình/p95.

### 9.1. Tổng hợp tỷ lệ và phân vị trên sự kiện đã đánh giá được

Dùng các CTE `params`, `scoped` và `evaluated` trong câu SQL phía trên, thay `SELECT` cuối bằng:

```sql
SELECT
    COUNT(*) AS observed_events,
    COUNT(*) FILTER (
        WHERE latency_outcome = 'ON_TIME'
    ) AS on_time_events,
    COUNT(*) FILTER (
        WHERE latency_outcome = 'LATE'
    ) AS late_events,
    COUNT(*) FILTER (
        WHERE latency_outcome NOT IN ('ON_TIME', 'LATE')
    ) AS not_evaluable_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE latency_outcome = 'ON_TIME'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE latency_outcome IN ('ON_TIME', 'LATE')
            ), 0
        ), 2
    ) AS observed_on_time_pct,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY latency_seconds
    ) FILTER (
        WHERE latency_outcome IN ('ON_TIME', 'LATE')
    ) AS p95_latency_seconds
FROM evaluated;
```

**Chú ý:** `evaluated` là CTE của truy vấn trước, không phải bảng có sẵn. PostgreSQL hỗ trợ `FILTER` trên phép tổng hợp có thứ tự theo cú pháp trên. Không đưa độ trễ âm vào percentile chỉ vì nó kéo trung bình xuống. Cần kèm count, rule/SLA version và coverage của source event IDs.

## 10. SQL: phát hiện kỳ thiếu, kỳ muộn và kỳ chưa hoàn chỉnh

Quy tắc period-level không thể chỉ `LEFT JOIN` từng hàng dữ liệu, vì **một kỳ có thể có hàng triệu sự kiện**. Ta đối chiếu bảng **expected periods** với **lịch sử công bố partition** đã được phiên bản hóa.

Ví dụ sau dùng hai phép tra:

- **Bản công bố cuối cùng mới nhất đã có tại cutoff** để xác định dữ liệu hiện đủ điều kiện sử dụng chưa.
- **Mốc hoàn tất hợp lệ đầu tiên** để tính SLA đúng hạn/đến muộn.

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
expected AS (
    SELECT e.*
    FROM expected_periods AS e
    WHERE e.pipeline_id = 'orders-daily-vn'
      AND e.schedule_version = 'daily-v1'
      AND e.business_date BETWEEN DATE '2026-12-01'
                              AND DATE '2026-12-09'
),
observed AS (
    SELECT
        e.pipeline_id,
        e.period_id,
        e.business_date,
        e.period_end_at,
        e.due_at,
        e.is_required,
        e.minimum_rows,
        p.as_of,
        f.first_valid_finalized_at,
        latest.state AS latest_state,
        latest.available_at AS latest_publication_at,
        latest.row_count AS latest_row_count,
        latest.publication_id AS latest_publication_id
    FROM expected AS e
    CROSS JOIN params AS p
    LEFT JOIN LATERAL (
        SELECT MIN(x.available_at) AS first_valid_finalized_at
        FROM partition_publications AS x
        WHERE x.pipeline_id = e.pipeline_id
          AND x.period_id = e.period_id
          AND x.state = 'FINALIZED'
          AND x.available_at <= p.as_of
          AND x.row_count IS NOT NULL
          AND (
              e.minimum_rows IS NULL
              OR x.row_count >= e.minimum_rows
          )
    ) AS f ON true
    LEFT JOIN LATERAL (
        SELECT
            x.publication_id, x.state,
            x.row_count, x.available_at
        FROM partition_publications AS x
        WHERE x.pipeline_id = e.pipeline_id
          AND x.period_id = e.period_id
          AND x.available_at <= p.as_of
        ORDER BY x.available_at DESC,
                 x.publication_version DESC
        LIMIT 1
    ) AS latest ON true
),
classified AS (
    SELECT o.*,
        CASE
            WHEN is_required IS NULL
                THEN 'REFERENCE_NOT_READY'
            WHEN NOT is_required
                THEN 'NOT_APPLICABLE'
            WHEN period_end_at > as_of
                THEN 'WINDOW_OPEN'
            WHEN latest_state = 'FINALIZED'
             AND latest_row_count IS NULL
                THEN 'REFERENCE_NOT_READY'
            WHEN latest_state = 'FINALIZED'
             AND latest_row_count < minimum_rows
                THEN 'INSUFFICIENT_ROWS'
            WHEN first_valid_finalized_at IS NOT NULL
             AND latest_state = 'FINALIZED'
             AND first_valid_finalized_at <= due_at
                THEN 'ON_TIME'
            WHEN first_valid_finalized_at IS NOT NULL
             AND latest_state = 'FINALIZED'
                THEN 'LATE_RECOVERED'
            WHEN as_of <= due_at
                THEN 'AWAITING_DEADLINE'
            WHEN latest_state IS NOT NULL
                THEN 'PARTIAL_AFTER_DEADLINE'
            ELSE 'MISSING_PERIOD'
        END AS period_outcome
    FROM observed AS o
)
SELECT
    pipeline_id, period_id, business_date,
    due_at, latest_publication_at,
    first_valid_finalized_at,
    latest_row_count,
    period_outcome,
    CASE
        WHEN period_outcome = 'LATE_RECOVERED'
        THEN EXTRACT(EPOCH FROM (
            first_valid_finalized_at - due_at
        )) / 60.0
    END AS minutes_late,
    CASE
        WHEN period_outcome IN (
            'MISSING_PERIOD',
            'PARTIAL_AFTER_DEADLINE',
            'INSUFFICIENT_ROWS'
        ) AND as_of > due_at
        THEN EXTRACT(EPOCH FROM (as_of - due_at)) / 60.0
    END AS minutes_overdue_as_of
FROM classified
ORDER BY business_date, pipeline_id;
```

**Cách giải thích và điểm cần điều chỉnh:**

1. `expected_periods` là nguồn **lịch kỳ vọng**, không phải suy ra từ các partition hiện đang có. Một kỳ không có bản xuất bản vẫn hiện diện để phát hiện thiếu.
2. `first_valid_finalized_at` chỉ chọn bản `FINALIZED` có row count đầy đủ theo **ngưỡng tối thiểu** nếu đã khai báo. Nó **chưa chứng minh mọi event ID đều đủ**; nếu sản phẩm yêu cầu manifest/completeness reconciliation, hãy thay điều kiện bằng bằng chứng hoàn tất mạnh hơn.
3. `latest_state` được giữ để phát hiện bản hiện tại là `PROVISIONAL`. Nếu một bản cuối hợp lệ từng được công bố nhưng sau đó bị rút về bản tạm, cần có chính sách **REVOKED/SUPERSEDED** rõ ràng; truy vấn minh họa sẽ không tự coi bản tạm mới là `ON_TIME`.
4. Với `minimum_rows = 0` hoặc `NULL`, một bản `FINALIZED` có `row_count=0` có thể hợp lệ. Nếu nghiệp vụ yêu cầu phân biệt **kỳ trống được xác nhận**, có thể thêm outcome `FINALIZED_EMPTY_EXPECTED`, không tự gắn `MISSING_PERIOD`.
5. Bảng `expected_periods` phải được kiểm tra uniqueness của `(pipeline_id,period_id,schedule_version)`. Nếu lịch bị nhân phiên bản hoặc chồng lấn, số kỳ và tỷ lệ sẽ sai.
6. Query giả định thời điểm `available_at` của bản `FINALIZED` chính là lúc bản đó thực sự sẵn sàng. Nếu bản finalize sớm nhưng upstream công bố cho người dùng muộn, **SLA phải dùng mốc sẵn sàng của sản phẩm**, không chỉ mốc ghi metadata.
7. Một bản cập nhật sau cutoff **không được nhìn thấy** trong kết quả as-of cũ. Hệ thống phải lưu snapshot/history để việc filter theo `available_at` thực sự có ý nghĩa.

**Cải tiến cho production:** Tách trạng thái `FINALIZED` và việc **đủ ID/count/chứng từ nguồn** thành hai điều kiện có chứng cứ và phiên bản. Hạn chế việc một bản được gắn FINALIZED trước khi kiểm tra source manifest. Với lỗi `REFERENCE_NOT_READY` do manifest, tránh đánh giá đích như thể đã hoàn tất.

### 10.1. Thống kê outcome theo kỳ và mẫu số

Giả sử đã lưu kết quả chạy query 10 vào bảng `dq_period_timeliness_results` với các trường `run_id`, `rule_id`, `rule_version`, `pipeline_id`, `period_id`, `period_outcome`. Sau khi xác nhận chỉ có một outcome hiệu lực cho mỗi kỳ:

```sql
SELECT
    pipeline_id,
    COUNT(*) FILTER (
        WHERE period_outcome IN (
            'ON_TIME', 'LATE_RECOVERED', 'MISSING_PERIOD',
            'PARTIAL_AFTER_DEADLINE', 'INSUFFICIENT_ROWS'
        )
    ) AS due_required_periods,
    COUNT(*) FILTER (
        WHERE period_outcome = 'ON_TIME'
    ) AS on_time_periods,
    COUNT(*) FILTER (
        WHERE period_outcome = 'LATE_RECOVERED'
    ) AS late_recovered_periods,
    COUNT(*) FILTER (
        WHERE period_outcome IN (
            'MISSING_PERIOD', 'PARTIAL_AFTER_DEADLINE',
            'INSUFFICIENT_ROWS'
        )
    ) AS overdue_or_incomplete_periods,
    COUNT(*) FILTER (
        WHERE period_outcome = 'REFERENCE_NOT_READY'
    ) AS reference_not_ready_periods,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE period_outcome = 'ON_TIME'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE period_outcome IN (
                    'ON_TIME', 'LATE_RECOVERED',
                    'MISSING_PERIOD', 'PARTIAL_AFTER_DEADLINE',
                    'INSUFFICIENT_ROWS'
                )
            ), 0
        ), 2
    ) AS period_on_time_pct
FROM dq_period_timeliness_results
WHERE run_id = 'dq-run-20261210-1200'
  AND rule_id = 'DQ.ORDERS.DAILY_PERIOD_TIMELINESS'
GROUP BY pipeline_id;
```

Đây là phép tổng hợp cho **những kỳ đã có đủ điều kiện phân loại**. `REFERENCE_NOT_READY` được báo riêng; nếu chúng chiếm tỷ lệ lớn, kết quả `period_on_time_pct` không đại diện cho toàn bộ lịch kỳ vọng. Một kỳ chỉ đang mở hoặc chưa tới hạn cũng không đi vào mẫu số **due required periods**.

## 11. SQL: phát hiện ngừng cập nhật qua các kỳ đến hạn liên tiếp

Một pipeline có thể vẫn tạo heartbeat trong khi dữ liệu đầu ra ngừng tiến triển. Ví dụ chính sách: **ba kỳ bắt buộc liên tiếp đã quá hạn mà không có bản FINALIZED** ⇒ báo `SUSPECTED_STALL`. Đây là **ngưỡng minh họa**, không phải chuẩn chung; phải chọn theo mức rủi ro của nguồn.

Truy vấn sau lấy ba kỳ **gần nhất đã đến hạn** của mỗi pipeline và kiểm tra có bản công bố cuối tại cutoff hay không:

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
due AS (
    SELECT
        e.pipeline_id, e.period_id, e.due_at,
        ROW_NUMBER() OVER (
            PARTITION BY e.pipeline_id
            ORDER BY e.due_at DESC, e.period_id DESC
        ) AS recent_rank,
        EXISTS (
            SELECT 1
            FROM partition_publications AS p
            CROSS JOIN params AS v
            WHERE p.pipeline_id = e.pipeline_id
              AND p.period_id = e.period_id
              AND p.state = 'FINALIZED'
              AND p.available_at <= v.as_of
        ) AS has_finalized
    FROM expected_periods AS e
    CROSS JOIN params AS v
    WHERE e.is_required = true
      AND e.due_at < v.as_of
      AND e.schedule_version = 'daily-v1'
),
last_three AS (
    SELECT *
    FROM due
    WHERE recent_rank <= 3
)
SELECT
    pipeline_id,
    COUNT(*) AS recent_due_periods_count,
    COUNT(*) FILTER (
        WHERE NOT has_finalized
    ) AS recent_unfinished_periods,
    CASE
        WHEN COUNT(*) < 3
            THEN 'INSUFFICIENT_HISTORY'
        WHEN COUNT(*) FILTER (WHERE has_finalized) = 0
            THEN 'SUSPECTED_STALL'
        ELSE 'SOME_PROGRESS'
    END AS stall_signal
FROM last_three
GROUP BY pipeline_id
ORDER BY pipeline_id;
```

**Giới hạn:** `has_finalized` ở đây chỉ chứng minh có bản gắn `FINALIZED`, **chưa xác minh row count/source completeness**. Để đánh giá mạnh hơn, sử dụng cùng tiêu chí hợp lệ như truy vấn 10. Nếu pipeline bị **pause có phê duyệt**, lịch `is_required` phải phản ánh khoảng ngừng đó; nếu không, cả ba kỳ sẽ bị báo thiếu giả.

Một pipeline có hai kỳ gần nhất bị thiếu và kỳ thứ ba đã hoàn tất thì `SOME_PROGRESS`, **không** có nghĩa mọi kỳ đều đúng hạn. Vẫn phải ghi từng outcome `MISSING_PERIOD`. **`SUSPECTED_STALL` là cảnh báo nghi ngờ**, không khẳng định nguyên nhân là job chết; có thể nguồn dừng phát, quyền truy cập bị thu hồi hoặc pipeline lọc sai.

### 11.1. Dùng heartbeat để định vị, không thay thế kỳ vọng

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
)
SELECT
    h.pipeline_id,
    h.component,
    MAX(h.observed_at) AS last_heartbeat_at,
    EXTRACT(EPOCH FROM (
        MAX(p.as_of) - MAX(h.observed_at)
    )) / 60.0 AS heartbeat_age_minutes
FROM pipeline_heartbeats AS h
CROSS JOIN params AS p
WHERE h.observed_at <= p.as_of
GROUP BY h.pipeline_id, h.component
ORDER BY h.pipeline_id, h.component;
```

Nếu heartbeat cũ nhưng các kỳ vẫn được công bố đúng hạn, có thể **monitor heartbeat hỏng**, không phải dữ liệu hỏng. Nếu heartbeat mới và `SUSPECTED_STALL` vẫn đúng, có thể tiến trình còn chạy nhưng **không xử lý dữ liệu có ý nghĩa** (stuck cursor, bộ lọc sai, source rỗng hoặc lỗi publish). Để phân biệt, lưu cursor/sequence và đo **cursor tiến triển** giữa các heartbeat, nhưng một cursor không tăng cũng có thể hợp lệ nếu nguồn thực sự không thay đổi và lịch không yêu cầu dữ liệu mới.

**Lưu ý về `heartbeat_age_minutes`:** Query chỉ xuất những component từng có heartbeat. Nếu một pipeline chưa gửi heartbeat lần nào, nó **không xuất hiện**; dashboard phải dùng **danh mục component kỳ vọng** `LEFT JOIN` để phát hiện trạng thái `NO_HEARTBEAT_HISTORY`, không coi vắng hàng là đạt.

## 12. Java 17+: đánh giá kỳ đến muộn, thiếu hoặc chưa hoàn tất

Mã dưới đây sử dụng **`Instant`** để tránh lệch múi giờ và phân biệt **kỳ chưa đến hạn**, **kỳ đã hoàn tất đúng hạn**, **kỳ hoàn tất muộn**, **bản tạm quá hạn** và **kỳ mất sau deadline**. Chính sách số dòng tối thiểu là dữ liệu **được xác nhận từ nguồn**, không phải phỏng đoán từ lần chạy trước.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public class TimelinessPeriodChecks {
    enum Outcome {
        NOT_APPLICABLE,
        WINDOW_OPEN,
        AWAITING_DEADLINE,
        ON_TIME,
        LATE_RECOVERED,
        MISSING_PERIOD,
        PARTIAL_AFTER_DEADLINE,
        INSUFFICIENT_ROWS,
        REFERENCE_NOT_READY
    }

    record ExpectedPeriod(
        String pipelineId,
        String periodId,
        Instant start,
        Instant endExclusive,
        Instant dueAt,
        Boolean required,
        Long minimumRows
    ) {}

    record Publication(
        String publicationId,
        Instant availableAt,
        boolean finalized,
        Long rowCount,
        long version
    ) {}

    record Check(
        String periodId,
        Outcome outcome,
        Instant firstValidFinalizedAt,
        Duration overdueOrDelay,
        String evidencePublicationId
    ) {}

    static Check evaluate(
        ExpectedPeriod period,
        List<Publication> publications,
        Instant asOf
    ) {
        Objects.requireNonNull(period);
        Objects.requireNonNull(publications);
        Objects.requireNonNull(asOf);
        String key = period.periodId();

        if (period.required() == null
                || period.start() == null
                || period.endExclusive() == null
                || period.dueAt() == null
                || !period.start().isBefore(period.endExclusive())
                || period.endExclusive().isAfter(period.dueAt())) {
            return new Check(
                key, Outcome.REFERENCE_NOT_READY, null, null, null
            );
        }
        if (!period.required()) {
            return new Check(
                key, Outcome.NOT_APPLICABLE, null, null, null
            );
        }
        if (asOf.isBefore(period.endExclusive())) {
            return new Check(
                key, Outcome.WINDOW_OPEN, null, null, null
            );
        }

        List<Publication> visible = publications.stream()
            .filter(Objects::nonNull)
            .filter(p -> p.availableAt() != null
                && !p.availableAt().isAfter(asOf))
            .toList();

        Optional<Publication> latest = visible.stream()
            .max(Comparator.comparing(Publication::availableAt)
                .thenComparingLong(Publication::version));
        Optional<Publication> firstValidFinal = visible.stream()
            .filter(Publication::finalized)
            .filter(p -> p.rowCount() != null
                && (period.minimumRows() == null
                    || p.rowCount() >= period.minimumRows()))
            .min(Comparator.comparing(Publication::availableAt)
                .thenComparingLong(Publication::version));

        if (latest.isPresent() && latest.get().finalized()
                && latest.get().rowCount() == null) {
            return new Check(
                key, Outcome.REFERENCE_NOT_READY, null, null,
                latest.get().publicationId()
            );
        }
        if (latest.isPresent() && latest.get().finalized()
                && period.minimumRows() != null
                && latest.get().rowCount() != null
                && latest.get().rowCount() < period.minimumRows()) {
            return new Check(
                key, Outcome.INSUFFICIENT_ROWS,
                null, Duration.between(period.dueAt(), asOf),
                latest.get().publicationId()
            );
        }
        if (latest.isPresent() && latest.get().finalized()
                && firstValidFinal.isPresent()) {
            Publication first = firstValidFinal.get();
            Outcome outcome =
                first.availableAt().isAfter(period.dueAt())
                    ? Outcome.LATE_RECOVERED : Outcome.ON_TIME;
            return new Check(
                key, outcome, first.availableAt(),
                outcome == Outcome.LATE_RECOVERED
                    ? Duration.between(period.dueAt(), first.availableAt())
                    : Duration.ZERO,
                first.publicationId()
            );
        }
        if (!asOf.isAfter(period.dueAt())) {
            return new Check(
                key, Outcome.AWAITING_DEADLINE,
                null, null, null
            );
        }
        Outcome outcome = latest.isPresent()
            ? Outcome.PARTIAL_AFTER_DEADLINE
            : Outcome.MISSING_PERIOD;
        return new Check(
            key, outcome, null,
            Duration.between(period.dueAt(), asOf),
            latest.map(Publication::publicationId).orElse(null)
        );
    }

    public static void main(String[] args) {
        ExpectedPeriod day = new ExpectedPeriod(
            "orders-daily-vn", "orders-2026-12-09",
            Instant.parse("2026-12-08T17:00:00Z"),
            Instant.parse("2026-12-09T17:00:00Z"),
            Instant.parse("2026-12-10T01:00:00Z"), // 08:00 +07
            true, 1L
        );
        Instant asOf = Instant.parse("2026-12-10T05:00:00Z");

        Publication late = new Publication(
            "pub-v1", Instant.parse("2026-12-10T03:30:00Z"),
            true, 120L, 1L
        );
        Check recovered = evaluate(day, List.of(late), asOf);
        System.out.println(recovered.outcome()); // LATE_RECOVERED
        System.out.println(recovered.overdueOrDelay().toMinutes()); // 150

        Check missing = evaluate(day, List.of(), asOf);
        System.out.println(missing.outcome()); // MISSING_PERIOD
        System.out.println(missing.overdueOrDelay().toMinutes()); // 240
    }
}
```

**Giải thích:**

- Hạn `2026-12-10T01:00:00Z` tương đương 08:00 +07. Công bố cuối lúc 03:30Z tức 10:30 +07 → **muộn 150 phút**. Tại 05:00Z tức 12:00 +07, kỳ chưa có gì → **quá hạn 240 phút**.
- `Duration` có thể âm khi cutoff chưa tới hạn, nhưng code không gắn lỗi cho nhánh đó. Không dùng `Duration.between(asOf, dueAt)` rồi đổi dấu tùy tiện khi báo hệ thống.
- Mã nhận một danh sách publication **đã được chọn đúng `period_id`**; ở production phải ràng buộc khóa `(pipeline_id, period_id)` và nguồn/đích snapshot. Tránh lấy bản kỳ khác để tính.
- Ví dụ dùng `Boolean required` để biểu diễn thiếu nguồn lịch bằng `null`. Hệ thống thực tế nên có thêm trạng thái `SCHEDULE_NOT_READY`, manifest và permission errors.
- Một snapshot có `row_count >= minimumRows` vẫn có thể thiếu event cụ thể hoặc có trùng; cần source manifest/đối soát completeness và uniqueness nếu yêu cầu.
- Mã trả `INSUFFICIENT_ROWS` cho bản `FINALIZED` hiện hành có số dòng dưới tối thiểu; nên coi đây là **kỳ chưa đạt điều kiện hoàn tất**, không gọi `LATE_RECOVERED` chỉ vì từng tồn tại một bản trước đó.
- Khi bản công bố mới thay đổi dữ liệu lịch sử, kết quả thời điểm cũ phải lưu trong run khác. Hàm thuần chỉ **đánh giá tại `asOf`**, không sửa dữ liệu nguồn.

### 12.1. Phát hiện dấu hiệu dừng cập nhật trong Java

Giả sử có danh sách **những kỳ bắt buộc đã quá hạn**, sắp theo `dueAt` giảm dần. Nếu **ba kỳ gần nhất đều chưa hoàn tất hợp lệ**, có thể phát cảnh báo:

```java
import java.time.Instant;
import java.util.List;

public class StalledPipelineSignal {
    record DuePeriod(String id, Instant dueAt, boolean finalizedValid) {}

    static boolean suspectedStall(
        List<DuePeriod> recentDuePeriods,
        int consecutiveMissingThreshold
    ) {
        if (consecutiveMissingThreshold <= 0
                || recentDuePeriods.size() < consecutiveMissingThreshold) {
            return false; // Chưa đủ lịch sử để kết luận ngưỡng này.
        }
        // Đầu vào đã sắp xếp: kỳ quá hạn gần nhất trước.
        return recentDuePeriods.stream()
            .limit(consecutiveMissingThreshold)
            .noneMatch(DuePeriod::finalizedValid);
    }
}
```

Đây là **tín hiệu nghi ngờ**, không phải chẩn đoán nguyên nhân. Nếu nguồn có lịch nghỉ, pause có phê duyệt, hoặc không phát dữ liệu khi không có giao dịch, bộ kỳ đầu vào phải đã loại những kỳ **không bắt buộc**. Trong sản phẩm thật, cần validate thứ tự và tính duy nhất của danh sách kỳ, kết hợp **heartbeat, tiến triển cursor/offset, trạng thái source và job run** để phân biệt ngừng phát, ngừng tiêu thụ, ngừng transform và ngừng publish.

## 13. Bằng chứng sự cố và quy trình phản ứng

Một kết quả kiểm tra kỳ dữ liệu nên lưu ít nhất:

```json
{
  "run_id": "dq-timeliness-20261210-1200",
  "rule_id": "DQ.ORDERS.DAILY_PERIOD_TIMELINESS",
  "rule_version": "1.0.0",
  "dimension": "TIMELINESS",
  "scope_type": "PERIOD",
  "scope_key": {
    "pipeline_id": "orders-daily-vn",
    "business_date": "2026-12-09",
    "period_id": "orders-2026-12-09"
  },
  "schedule_version": "daily-v1",
  "source_manifest_ref": "source-orders-20261209-v1",
  "due_at": "2026-12-10T01:00:00Z",
  "first_valid_finalized_at": "2026-12-10T03:30:00Z",
  "as_of": "2026-12-10T05:00:00Z",
  "outcome": "LATE_RECOVERED",
  "reason_code": "FINAL_PUBLICATION_AFTER_DEADLINE",
  "minutes_late": 150,
  "publication_id": "orders-20261209-pub-v1",
  "source_snapshot_id": "src-orders-20261209-final",
  "target_snapshot_id": "dwh-orders-20261209-final",
  "owner": "orders-data-platform",
  "remediation_state": "INVESTIGATING"
}
```

Đây là **số liệu minh họa**, không phải giao dịch thật. Với lỗi `MISSING_PERIOD`, `first_valid_finalized_at` nên là `null`, lưu `due_at`, `as_of`, dấu vết đã tra manifest/partition và **`overdue_minutes_as_of`**; không bịa một thời điểm hoàn tất bằng `now()`.

### 13.1. Mã lỗi có tính hành động

| Reason code | Bằng chứng gợi ý | Nhóm xử lý có thể liên quan |
| --- | --- | --- |
| `FINAL_PUBLICATION_AFTER_DEADLINE` | Due time, first finalized time, phiên bản kỳ | Pipeline/SLA owner |
| `EXPECTED_PERIOD_NOT_PUBLISHED` | Kỳ bắt buộc đã quá hạn, manifest nguồn và đích | Ingest / scheduler / publishing |
| `ONLY_PROVISIONAL_PUBLICATIONS` | Bản tạm, checkpoint, thời điểm lần thử cuối | Transform/validation |
| `SOURCE_MANIFEST_NOT_READY` | Manifest chưa chốt hoặc chưa có | Chủ sở hữu nguồn |
| `EMPTY_FINAL_WITH_EXPECTED_ROWS` | Source expected count, target count 0 | Ingest/đối soát completeness |
| `STALLED_CONSUMER_CURSOR` | Cursor không tăng khi nguồn tiếp tục phát | Consumer/queue |
| `NO_HEARTBEAT_HISTORY` | Component kỳ vọng có 0 heartbeat tại cutoff | Monitoring/agent |
| `NEGATIVE_EVENT_LATENCY` | Event time sau availability; zone/clock provenance | Chủ sở hữu nguồn timestamp |
| `SCHEDULE_VERSION_CONFLICT` | Hai lịch cùng hiệu lực/chưa có bản duyệt | Chủ sở hữu lịch dữ liệu |

Đừng cố quy mọi chênh lệch cho một team từ tên rule. Sự kiện đến muộn có thể do **producer phát muộn**, **broker backlog**, **consumer lag**, **transform chậm**, **quality gate cách ly** hoặc **publish bị chặn**. Hãy đo nhiều chặng để khoanh vùng, không sửa timestamp chỉ để giảm số trễ.

### 13.2. Triển khai cảnh báo theo mức độ

- **Tín hiệu sớm:** dự báo nguy cơ trễ khi nguồn chưa công bố trước hạn, queue lag tăng hoặc job chạy lâu. Chưa gắn `MISSING_PERIOD` khi chưa quá hạn.
- **Vi phạm SLA:** kỳ bắt buộc quá `due_at` mà chưa có dữ liệu đạt điều kiện. Ghi incident và bảng kết quả, áp dụng grace **chỉ cho việc paging nếu được duyệt**.
- **Sự cố dai dẳng:** nhiều kỳ liên tiếp trễ/mất, cursor không tiến triển; tăng severity và điều phối on-call phù hợp.
- **Khắc phục:** xác minh nguồn, cho chạy lại/replay idempotent, kiểm soát trùng lặp, bảo vệ dữ liệu gốc, đánh giá lại bằng snapshot/run mới.
- **Hậu kiểm:** phân tích nguyên nhân gốc, thời gian phát hiện, thời gian phục hồi, tỷ lệ đúng hạn trước/sau và rủi ro downstream.

Không cập nhật `status=ON_TIME` cho một kỳ chỉ vì nó **cuối cùng đã có dữ liệu**. Nếu nó tới lúc 10:30 sau hạn 08:00, trạng thái lịch sử phải phản ánh **LATE_RECOVERED**.

### 13.3. Khi nào cần cách ly hoặc chặn?

Một kỳ dữ liệu muộn ảnh hưởng **báo cáo tài chính/quyết toán** có thể cần chặn công bố báo cáo chưa đủ nguồn, hoặc gắn nhãn `PROVISIONAL`. Một luồng telemetry cho dashboard không trọng yếu có thể cho hiển thị dữ liệu cũ với `last_updated_at` và cảnh báo độ tươi. Chính sách phụ thuộc người dùng dữ liệu và mức rủi ro, không có một ngưỡng phù hợp mọi pipeline.

Nếu dữ liệu muộn được backfill, cần:

1. Gắn `source_event_id`/`idempotency_key` để không nhân đôi khi replay.
2. Giữ `event_at` nguyên nghĩa và `available_at` thực, không viết lại `event_at` thành ngày nạp.
3. Cập nhật partition đúng **business period**, không chỉ ngày ingest.
4. Ghi run/snapshot/version mới, giữ kết quả SLA cũ và metadata thay đổi.
5. Thông báo downstream nếu số liệu báo cáo đã chốt cần điều chỉnh.

## 14. Những bẫy thường gặp khi đo dữ liệu đến muộn

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng `ingested_at` làm ngày sự kiện | Sự kiện đêm được tính sang ngày hôm sau | Tách event time và processing time |
| Dùng `received_at` thay `available_at` | Báo đúng hạn dù downstream chưa đọc được | Chốt mốc “có thể sử dụng” trong contract |
| Chỉ nhìn `MAX(updated_at)` | Ngày nghỉ bị báo dừng hoặc job ghi heartbeat che lỗi | Lịch kỳ vọng + dữ liệu tiến triển + health |
| Không có bảng kỳ kỳ vọng | Không phát hiện kỳ mất ở biên hoặc luồng dừng hoàn toàn | Sinh expected periods từ lịch đã duyệt |
| Coi mọi ngày đều bắt buộc | Báo sai ngày nghỉ/maintenance | Lịch nguồn, trạng thái hoạt động và version |
| Không tách `due_at` với grace | Che SLA breach hoặc paging quá sớm | Lưu hạn và alert policy riêng |
| Tính tỷ lệ đúng hạn chỉ trên sự kiện đã đến | Bỏ qua sự kiện chưa tới | Source manifest/coverage, công bố mẫu số |
| `COUNT(*)` bằng source count ⇒ đủ dữ liệu | Mất sự kiện và bản trùng bù nhau | Đối soát ID và uniqueness |
| Coi watermark là bằng chứng tuyệt đối | Miss late event/đánh giá sai completeness | Kết hợp manifest, offset, late-data policy |
| Coi bản `PROVISIONAL` là đã hoàn tất | Báo ON_TIME khi dữ liệu chưa sẵn sàng | Điều kiện FINALIZED có chứng cứ |
| Một nguồn trống luôn là mất dữ liệu | Kỳ rỗng hợp lệ bị gắn FAIL | Manifest, minimumRows và expected empty |
| Coi latency âm là tốt | Che sai đồng hồ/zone/contract | Phân loại và kiểm tra timestamp |
| Cộng cứng 24 giờ cho mọi business day | Sai ở vùng có DST | Dùng IANA zone và lịch được duyệt |
| Dùng `now()` không lưu cutoff | Không thể tái hiện kết quả | Cố định `as_of` và snapshot |
| Coi heartbeat mới là pipeline khỏe | Job sống nhưng cursor/data không tiến | Quan sát progression và due periods |
| Coi không có dòng lỗi là PASS | Rule không chạy / timeout cũng không có lỗi | Lưu `run_status` và coverage |
| Sau backfill xóa lịch sử cảnh báo | Mất bằng chứng SLA đã vi phạm | Run/revision bất biến, outcome LATE_RECOVERED |
| Quarantine rồi loại khỏi mẫu số | Tỷ lệ timeliness đẹp giả | Báo raw expected và available-for-use riêng |

## 15. Bài tập thực hành

Đơn vị có pipeline `sales-daily-vn`, thời gian nghiệp vụ theo `Asia/Ho_Chi_Minh`, mọi ngày lịch đều yêu cầu một bản `FINALIZED` trước **08:00 sáng ngày kế tiếp**, với `minimum_rows=1`. Đánh giá tại `2026-12-10 12:00+07`.

| Kỳ dữ liệu | Tình trạng công bố | Số dòng | Kết quả cần phân loại |
| --- | --- | ---: | --- |
| 05/12 | FINALIZED lúc 06/12 07:55 | 100 | ? |
| 06/12 | FINALIZED lúc 07/12 09:10 | 120 | ? |
| 07/12 | Không có bản nào | — | ? |
| 08/12 | PROVISIONAL lúc 09/12 07:30 | 90 | ? |
| 09/12 | FINALIZED lúc 10/12 07:50 | 0 | ? |
| 10/12 | Chưa đóng cửa sổ ngày | — | ? |

**Yêu cầu:**

1. Phân loại 6 kỳ theo `ON_TIME`, `LATE_RECOVERED`, `MISSING_PERIOD`, `PARTIAL_AFTER_DEADLINE`, `INSUFFICIENT_ROWS` và `WINDOW_OPEN`. Nêu khác biệt giữa **FINALIZED nhưng thiếu dữ liệu tối thiểu** và **không có kỳ**.
2. Tính độ trễ của kỳ 06/12 so với hạn 07/12 08:00. Vì sao kỳ này không được đánh dấu ON_TIME chỉ vì đã có dữ liệu lúc 12:00 ngày 10/12?
3. Trong các kỳ đã đến hạn 05–09/12, có bao nhiêu kỳ đạt `ON_TIME`? Có bao nhiêu kỳ đã hoàn tất **hợp lệ**? Tính tỷ lệ dựa trên kỳ đã đến hạn và giải thích mẫu số.
4. Một luồng có 1.000 event IDs được manifest chốt, trong số 900 đã đến có 882 đúng hạn và 18 muộn. Tính `observed_on_time_rate`, `received_coverage` và `verified_on_time_share_of_expected`.
5. Một CDC stream không có sự kiện mới trong 2 giờ nhưng heartbeat/offset vẫn khỏe và bảng nguồn không đổi. Có thể báo `STALLED` không? Bạn cần bằng chứng gì để biết có sự kiện đáng lẽ phải có?
6. Job `FINALIZED` hôm nay có 0 dòng; lịch source `minimum_rows=NULL` và không có danh sách event kỳ vọng. Có thể kết luận kỳ sai vì 0 dòng không? Phải ghi trạng thái và hạn chế nào?
7. Một sự kiện `event_at` là 09:00, `available_at` là 08:58. Có nên tính latency -2 phút là “nhanh hơn SLA”? Liệt kê ít nhất ba nguyên nhân cần điều tra.
8. Tại 08:05 một kỳ chưa hoàn tất, chính sách paging grace là 15 phút. Hãy phân biệt **SLA breach** với **thời điểm gửi cảnh báo khẩn** và chỉ ra metadata cần lưu.
9. Thiết kế evidence JSON cho kỳ 07/12 bị thiếu: rule/version, period, due, as-of, status nguồn/đích, manifest refs, owner, reason code và bằng chứng không có publication.
10. Sau backfill kỳ 07/12 vào ngày 11/12, nên cập nhật kết quả tại cutoff 10/12 như thế nào? Đề xuất run mới và cách công bố báo cáo đã điều chỉnh.

### Đáp án định hướng

- **05/12:** `ON_TIME` (07:55 trước 08:00).
- **06/12:** `LATE_RECOVERED` (09:10 sau 08:00 **70 phút**).
- **07/12:** `MISSING_PERIOD` vì đã quá hạn và chưa có công bố.
- **08/12:** `PARTIAL_AFTER_DEADLINE` vì chỉ có bản tạm.
- **09/12:** `INSUFFICIENT_ROWS` do `minimum_rows=1` nhưng bản `FINALIZED` có 0 dòng; dù mốc 07:50 trước hạn, điều kiện hoàn tất **hợp lệ** chưa đạt.
- **10/12:** `WINDOW_OPEN` tại 12:00 khi kỳ ngày 10/12 chưa đóng; không vào mẫu số kỳ đã đến hạn.
- Trong 5 kỳ đã đến hạn, có **1 kỳ ON_TIME**, **1 kỳ LATE_RECOVERED**, **3 kỳ chưa hoàn tất hợp lệ**. `on_time_rate_over_due=1/5=20%`; `valid_completion_coverage=2/5=40%`. Các con số chỉ đúng theo giả định và phiên bản quy tắc của bài.
- Ở luồng 1.000 sự kiện: `882/900=98%` đúng hạn trên tập đã nhận; `900/1000=90%` coverage; `882/1000=88,2%` đã xác nhận đúng hạn trên tập kỳ vọng.
- Grace 15 phút chỉ ảnh hưởng **quyết định paging**, không thay `due_at` 08:00. Latency âm cần xem đồng hồ nguồn, zone, timestamp định nghĩa khác nhau hoặc sự kiện dự kiến tương lai.
- Khi backfill, tạo **bản đánh giá sau** có `LATE_RECOVERED` và liên kết incident cũ; **không xóa** `MISSING_PERIOD` của lần đo tại cutoff trước.

## Checklist trước khi triển khai

- [ ] Xác định rõ event time, source commit, ingest time, available time, business date và đánh giá as-of.
- [ ] Chọn instant cho phép so thời gian; dùng zone/lịch có phiên bản để tạo biên kỳ nghiệp vụ.
- [ ] Xác nhận grain kỳ/event, khóa, manifest, tập ID kỳ vọng và trạng thái nguồn/đích đã chốt.
- [ ] Có bảng **expected periods** từ lịch có thẩm quyền, gồm ngày nghỉ/bảo trì/kỳ không bắt buộc.
- [ ] Đặt `period_end_at`, `due_at`, `alert_after_at` và cutoff riêng, không đánh tráo grace thành SLA.
- [ ] Chỉ gọi `FINALIZED` khi đủ tiêu chí sử dụng; kiểm tra minimumRows/source coverage nếu cần.
- [ ] Phân biệt `WINDOW_OPEN`, `AWAITING_DEADLINE`, `NOT_APPLICABLE`, `ON_TIME`, `LATE_RECOVERED`, `MISSING_PERIOD`, `PARTIAL_AFTER_DEADLINE` và `REFERENCE_NOT_READY`.
- [ ] Dùng `[start,end)` để không đếm trùng biên và không mặc định ngày nào cũng 24 giờ.
- [ ] Tách số kỳ bắt buộc, kỳ đã đến hạn, kỳ hoàn tất và kỳ đúng hạn; công bố mẫu số.
- [ ] Đo latency event-level chỉ trên tập có căn cứ; công bố coverage từ manifest để tránh thiên lệch survivor.
- [ ] Theo dõi progress/cursor, heartbeat, last successful publish và nhiều kỳ thiếu liên tiếp.
- [ ] Không suy ra lỗi chỉ từ tuổi dữ liệu khi nguồn có lịch nghỉ hoặc hoạt động theo sự kiện.
- [ ] Lưu evidence gồm rule/version, period, due, first finalized, as-of, manifest/snapshot, reason, owner và severity.
- [ ] Quản lý retry/backfill idempotent, tránh trùng event khi replay và giữ event time gốc.
- [ ] Giữ kết quả lịch sử khi phục hồi; phát hành snapshot/run/revision mới nếu báo cáo đã chốt thay đổi.
- [ ] Kiểm thử batch rỗng, nguồn im lặng hợp lệ, kỳ DST, sai clock, mốc đúng hạn, muộn 1 giây, dữ liệu đến sau cutoff và pipeline không có heartbeat.

## Ghi nhớ

**Phát hiện dữ liệu đến muộn, thiếu kỳ và ngừng cập nhật** phải bắt đầu từ **lịch kỳ vọng và hợp đồng thời gian**, không phải từ một phép `MAX(updated_at)` hay `COUNT(*)` riêng lẻ. Dữ liệu **đến muộn** khi bản hoàn chỉnh xuất hiện **sau hạn**; **thiếu kỳ** khi kỳ bắt buộc đã quá hạn mà chưa có bản hợp lệ; **ngừng cập nhật** là tín hiệu thiếu tiến triển lặp lại cần đối chiếu thêm heartbeat, cursor và trạng thái nguồn. Trong **DATA_QUALITY**, SQL và Java chỉ đáng tin khi **cutoff, thời gian sự kiện, thời gian khả dụng, tính sẵn sàng của nguồn và mẫu số** được công bố minh bạch. Hãy giữ cả bằng chứng ban đầu lẫn lần phục hồi sau backfill, để quản trị timeliness thực sự bảo vệ quyết định nghiệp vụ thay vì che mất những kỳ đã từng bị trễ.
