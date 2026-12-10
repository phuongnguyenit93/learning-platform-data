# Đo độ mới theo bảng, phân vùng và nhóm dữ liệu

> **Chương:** Tính kịp thời  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Đo *freshness* của dữ liệu đúng **tầng bảng, phân vùng và nhóm nghiệp vụ**, phân biệt thời gian sự kiện, thời gian nhận, thời gian xuất bản và watermark nguồn; thiết kế ngưỡng theo SLA, xác định tập kỳ vọng, xử lý nhóm không có dữ liệu và giám sát pipeline bằng SQL/Java.

## 1. Bảng vừa cập nhật không có nghĩa mọi dữ liệu đều mới

Một báo cáo doanh thu tổng hợp từ ba nguồn:

- **WEB_A:** đơn mới được chuyển vào kho đều đặn.
- **POS_B:** giao dịch cửa hàng đến chậm vì một máy đồng bộ bị ngắt.
- **PARTNER_C:** doanh số đối tác được gửi theo lô cuối ngày.

Ở thời điểm kiểm tra **10:00, ngày 10/12/2026 (UTC+07:00)**, bảng `sales.orders` có bản ghi với `ingested_at = 09:59`. Nếu chỉ lấy `MAX(ingested_at)`, hệ thống có thể thông báo “dữ liệu mới cách đây một phút”.

Nhưng phép đo đó **không chứng minh**:

1. Nguồn POS_B đã cập nhật; bản ghi lúc 09:59 có thể toàn là WEB_A.
2. Các phân vùng ngày hôm qua đã đầy đủ; pipeline có thể chỉ nạp ngày hôm nay.
3. Nhóm đơn doanh nghiệp đã đến đủ; nhiều đơn bán lẻ mới có thể che nhóm doanh nghiệp bị thiếu.
4. Event được xử lý là **sự kiện mới**; có thể là bản ghi của tuần trước được backfill lúc 09:59.
5. Hệ thống nguồn có phát sinh giao dịch mới hay không; một nhóm không có giao dịch hôm nay có thể hoàn toàn bình thường.

Vì vậy, tính kịp thời phải được đo dựa trên **đối tượng cần cập nhật**, **mốc thời gian có ngữ nghĩa**, **tần suất kỳ vọng**, **phạm vi nhóm** và **bằng chứng đã nhận đủ dữ liệu**.

**Nguyên tắc:** “Bảng có ít nhất một dòng mới” khác hẳn với “mọi phân vùng/nhóm phải cập nhật đã đáp ứng SLA”.

## 2. Tính kịp thời và độ mới là gì?

**Timeliness** mô tả mức dữ liệu được cung cấp và sẵn sàng vào thời điểm người sử dụng cần. **Freshness** thường mô tả dữ liệu mới đến mức nào so với thời điểm/tiến độ kỳ vọng của nguồn, nhưng phải ghi rõ phép đo dùng timestamp nào.

Một tập dữ liệu có thể hợp lệ về kiểu, đầy đủ ở những dòng đã nhận, không có khóa trùng mà vẫn **quá cũ** để dùng quyết định. Ví dụ: bảng giá đúng nhưng không cập nhật từ trước đợt thay đổi giá; hoặc một dashboard doanh thu ngày 10/12 vẫn hiển thị dữ liệu cuối ngày 09/12.

### 2.1. Bốn timestamp thường gặp

| Trường | Mốc thời gian | Dùng để trả lời câu hỏi |
| --- | --- | --- |
| `event_time` / `occurred_at` | Khi **sự kiện nghiệp vụ** thực sự xảy ra. | Dữ liệu mô tả khoảng thời gian nghiệp vụ nào? |
| `source_updated_at` | Khi bản ghi được cập nhật tại **hệ thống nguồn**. | Có thay đổi mới từ nguồn chưa, kể cả cập nhật sự kiện cũ? |
| `ingested_at` | Khi pipeline **nhận hoặc nạp** bản ghi. | Dòng đã tới hệ thống trung gian bao lâu trước? |
| `published_at` | Khi dữ liệu **được xuất bản và sẵn sàng dùng** ở đích. | Người tiêu thụ nhận được dữ liệu sau bao lâu? |

Ngoài ra, cần phân biệt `evaluated_at` (mốc đo cố định của một lần kiểm), `batch_completed_at` (job kết thúc), `partition_day` (khóa phân vùng nghiệp vụ) và **source watermark** (nguồn chứng nhận đã xử lý/bao phủ sự kiện tới đâu theo ngữ nghĩa đã thỏa thuận).

**Không dùng thay nhau:** `MAX(ingested_at)` cao có thể chỉ là replay dữ liệu cũ; `MAX(event_time)` thấp có thể là bình thường nếu nguồn không phát sinh hoạt động; job chạy thành công không chứng minh bảng đích đã có dữ liệu mới.

### 2.2. Những phép đo khác nhau

Giả sử `t_eval` là mốc kiểm:

```text
age_of_newest_event = t_eval - MAX(event_time)
age_of_last_ingest  = t_eval - MAX(ingested_at)
age_of_last_publish = t_eval - MAX(published_at)

event_to_ingest_latency  = ingested_at - event_time
ingest_to_publish_latency = published_at - ingested_at
end_to_end_latency       = published_at - event_time

watermark_lag = t_eval - source_watermark
```

Các công thức đầu tiên chỉ có nghĩa khi nhóm **được kỳ vọng có hoạt động liên tục** và các timestamp thật sự phản ánh cùng loại tiến độ. `watermark_lag` được diễn giải theo **SLA và phạm vi watermark**: watermark ở nguồn theo ngày hay theo event stream có thể không dùng được để suy luận mọi tenant đã được bao phủ.

**Tỷ lệ đến đúng hạn** là một chỉ số khác:

```text
on_time_share =
    số sự kiện được xuất bản trước hạn tương ứng
    / số sự kiện kỳ vọng có hạn đã kết luận
```

Sự kiện chưa đến hoặc chưa được xuất bản không thể âm thầm biến mất khỏi mẫu số. Nếu không biết tập sự kiện kỳ vọng, chỉ số tính từ **những dòng đã đến** là latency của phần quan sát được, chưa phải tỷ lệ đúng hạn của toàn nguồn.

### 2.3. Giá trị âm và timestamp “tương lai”

Nếu `event_time > ingested_at`, hiệu `ingested_at - event_time` âm. Có thể là lệch đồng hồ, timezone sai, nghiệp vụ lên lịch tương lai hoặc dữ liệu sai. Không tự đổi thành 0 bằng `GREATEST(0, ...)` vì cách đó che tín hiệu cần điều tra. Thay vào đó, phân nhóm và có rule clock/time-domain riêng.

Giá trị `MAX(event_time)` thuộc tương lai cũng có thể làm `age_of_newest_event < 0`. Điều này **không có nghĩa dữ liệu “siêu mới”**; cần kiểm giới hạn clock skew và ngữ nghĩa của timestamp.

## 3. Ba cấp đo: bảng, phân vùng và nhóm dữ liệu

### 3.1. Độ mới ở cấp bảng (*table-level freshness*)

Ví dụ `sales.orders_current`: đo thời điểm xuất bản mới nhất hoặc lần materialization thành công, cùng mốc nguồn đã được bao phủ.

Các chỉ số có ích:

- `latest_published_at` và `time_since_last_publish`.
- `latest_source_watermark` nếu bảng có tiến độ nguồn đáng tin.
- `active_source_count`, số partition mới được xuất bản và số nguồn bị quá hạn.
- Số bản ghi, số khóa duy nhất và trạng thái job/manifest theo lần chạy.

**Giới hạn quan trọng:** `MAX` ở cấp bảng phản ánh **nhóm mới nhất**, dễ che nhóm cũ. Kết luận bảng đạt nên dựa trên **điều kiện tổng hợp các nhóm bắt buộc**, không chỉ `MAX(timestamp)`.

### 3.2. Độ mới theo phân vùng (*partition-level freshness*)

Nếu dữ liệu được chia theo `partition_day`, `partition_month` hoặc tenant, từng phân vùng có **kỳ vọng khác nhau**:

- Phân vùng ngày hôm nay còn **đang mở**, dự kiến cập nhật nhiều lần.
- Phân vùng ngày hôm qua có **hạn chốt**, cần đủ dữ liệu trước thời hạn.
- Phân vùng lịch sử đã đóng **không cần nhận sự kiện mới mỗi giờ**. Đo `NOW() - MAX(event_time)` của phân vùng năm trước sẽ làm nó “cũ” dù thực tế đã hoàn chỉnh đúng hạn.
- Một phân vùng lịch sử được backfill phải kiểm **đúng nội dung và phiên bản**; timestamp nạp mới không tự chứng minh sự kiện nghiệp vụ mới.

Vì vậy, hãy xác định **`target_watermark`** và **`deadline_at`** theo từng phân vùng/chu kỳ, thay vì áp một ngưỡng “5 phút kể từ bây giờ” cho mọi ngày lịch sử.

### 3.3. Độ mới theo nhóm (*group/segment freshness*)

Ví dụ nhóm theo `source_system`, `customer_segment`, `region`, `payment_method`, hoặc `business_unit`. Cấp nhóm giúp phát hiện:

- WEB_A/RETAIL cập nhật, WEB_A/BUSINESS ngừng cập nhật.
- POS_B chỉ thiếu một cửa hàng/tenant.
- Một phương thức thanh toán bị ngắt sự kiện, nhưng các phương thức khác vẫn bình thường.
- Một nhánh sản phẩm ngừng nạp dữ liệu nhưng tổng doanh số vẫn tăng.

**Chú ý cardinality:** nhóm quá nhỏ có thể thường xuyên không có sự kiện. Phải gắn kỳ vọng hoạt động theo nhóm, có thể gom nhóm ổn định, dùng heartbeat hoặc manifest, và tránh phạt những nhóm không được kỳ vọng có dữ liệu.

### 3.4. Mối quan hệ giữa các cấp

| Cấp | Một đơn vị kiểm | Điều kiện đạt | Ví dụ lỗi bị che nếu chỉ đo cấp cao |
| --- | --- | --- | --- |
| **Bảng** | Một dataset/phiên bản xuất bản | Các nhóm/phân vùng **bắt buộc** đạt, không chỉ job chạy | Một nguồn không nạp nhưng nguồn khác vẫn nạp. |
| **Phân vùng** | Một ngày/tháng/partition key | Dữ liệu của kỳ phải đạt hạn chốt riêng | Phân vùng hôm qua chưa đầy đủ, hôm nay vẫn có dòng mới. |
| **Nhóm** | Một source/tenant/segment trong kỳ | Tiến độ đủ theo SLA và expected coverage | Một phân khúc bị mất nhưng tổng phân vùng vẫn cập nhật. |
| **Sự kiện** | Một event/record có deadline riêng | Đến hoặc được publish đúng hạn | P95 latency đẹp nhưng vài event trọng yếu bị trễ rất lâu. |

Đây là các phép đo **bổ sung**, không thể thay thế nhau. Một nhóm có thể đạt độ mới nhưng thiếu khóa; một partition đầy đủ nhưng xuất bản trễ; một bản ghi mới nhưng sai tiền hoặc trùng khóa.

## 4. Định nghĩa chính sách đo trước khi viết SQL

Một đặc tả freshness có thể gồm:

| Thành phần | Nội dung cần xác nhận | Ví dụ minh họa |
| --- | --- | --- |
| `dataset` / `grain` | Bảng snapshot, event stream, bản ghi sự kiện hay kết quả tổng hợp? | `sales.order_events`, một event ID trong một nguồn. |
| `partition_key` | Dựa vào ngày sự kiện hay ngày ingest? Timezone nào? | `partition_day` theo ngày nghiệp vụ UTC+07:00. |
| `group_dimensions` | Các nhóm phải đo độc lập. | `source_system + customer_segment`. |
| `expected_set` | Nhóm, kỳ và **khóa/số sự kiện kỳ vọng** từ nguồn độc lập. | Manifest có expected event IDs/counts. |
| `expected_through` | Nguồn phải bao phủ sự kiện **tới mốc nào**. | 09:50 UTC+07:00 cho cửa sổ gần nhất. |
| `deadline_at` | Đến lúc nào phải đạt `expected_through`. | 09:55 UTC+07:00. |
| `source_watermark` | Mốc tiến độ được nguồn/connector xác nhận. | Đã xử lý tới 09:54 theo hợp đồng. |
| `max_lag` / `grace` | Dung sai trễ, lịch chạy, thời hạn chốt và xử lý đến muộn. | 5 phút hoặc hạn chốt cuối ngày do owner duyệt. |
| `no_data_policy` | Không có event có bình thường không, bằng chứng nào xác nhận? | Nguồn gửi `NO_EVENTS_CONFIRMED` cho kỳ. |
| `severity`, `owner`, `action` | Ngưỡng xử lý, đội chịu trách nhiệm và phản ứng. | Cảnh báo, chặn xuất bản, mở ticket. |

Không tự suy ra expected count bằng cách lấy số dòng **đã nhận**: nếu thiếu cả batch thì `observed=expected` giả. Manifest, event offsets, danh sách khóa nguồn hoặc kết quả đối soát độc lập là cơ sở tốt hơn.

### 4.1. Chốt thời gian theo SLA và lịch nghiệp vụ

Các nguồn có nhịp khác nhau:

- **Streaming:** có thể cần dữ liệu được xuất bản trong vài phút kể từ event, theo cam kết.
- **Batch hằng giờ:** kỳ 09:00–10:00 có hạn nhận sau khi kỳ kết thúc.
- **Batch cuối ngày:** dữ liệu ngày D có thể cần chốt trước 08:00 ngày D+1.
- **Ngày làm việc:** có thể không phát sinh batch vào cuối tuần/ngày nghỉ nếu hợp đồng quy định.
- **Nguồn theo yêu cầu:** không có event mới không chắc là lỗi; cần heartbeat hoặc cơ chế xác nhận không phát sinh.

Một ngưỡng “dữ liệu phải mới trong vòng 15 phút” dùng chung có thể báo sai hàng loạt trên batch cuối ngày. Ngược lại, miễn trừ mọi lúc “nguồn ít hoạt động” có thể làm mất khả năng phát hiện pipeline đã ngừng nhận dữ liệu.

### 4.2. Hai mốc độc lập: tiến độ nguồn và thời điểm xuất bản

**Nguồn bắt kịp chưa chắc người dùng đã nhận được dữ liệu.** Một connector có watermark tới 09:50, nhưng bảng curated vẫn chưa được publish do job downstream lỗi. Ngược lại, bảng curated vừa publish lại dữ liệu cũ thì timestamp xuất bản mới nhưng **nguồn chưa bắt kịp**.

Do đó có thể cần hai SLA:

1. **Source coverage SLA:** `source_watermark >= expected_through` trước `deadline_at`.
2. **Publication SLA:** dữ liệu của kỳ/nhóm đã được materialize và sẵn sàng truy vấn ở bảng đích trước `publish_deadline_at`.

Không thay thế watermark bằng `MAX(published_at)`, hoặc ngược lại.

## 5. Bộ ví dụ: cùng bảng, các nhóm có độ mới khác nhau

Giả sử kiểm lúc **2026-12-10 10:00:00+07:00**, với sự kiện tới mốc **09:50** phải có trước **09:55** cho các nhóm đang hoạt động. `expected_events` là **số event ID khác nhau kỳ vọng tới 09:50**, không phải số event của cả ngày.

| Phân vùng | Nhóm | Expected IDs | Đã thấy IDs | Watermark nguồn | Bằng chứng | Kết luận |
| --- | --- | ---: | ---: | --- | --- | --- |
| 2026-12-10 | WEB_A / RETAIL | 120 | 120 | 09:54 | Nguồn đã xác nhận sẵn sàng | **`PASS`** |
| 2026-12-10 | WEB_A / BUSINESS | 50 | 41 | 09:47 | Manifest cho biết còn thiếu | **`FAIL`** |
| 2026-12-10 | APP_C / RETAIL | 60 | 60 | 09:40 | Đủ số ID nhưng tiến độ nguồn chưa phủ tới 09:50 | **`FAIL`** |
| 2026-12-10 | POS_B / RETAIL | 0 | 0 | Không cần theo rule record | Nguồn xác nhận kỳ không có giao dịch | **`NOT_APPLICABLE`** đối với freshness của event |
| 2026-12-10 | PARTNER_D / BUSINESS | 20 | 20 | Chưa có | Thiếu bằng chứng tiến độ tham chiếu | **`INSUFFICIENT_DATA`** |

WEB_A/RETAIL có thể chứa dòng `ingested_at = 09:59` khiến `MAX(ingested_at)` cấp bảng trông rất mới, nhưng điều đó **không xóa** hai nhóm đang `FAIL`. `PARTNER_D` có đủ số event đã quan sát nhưng chưa có bằng chứng watermark: chưa thể kết luận **đạt** đầy đủ độ mới.

**Lưu ý:** Nếu một nhóm có `expected_events=0` được xác nhận không phát sinh event, freshness ở **cấp bản ghi sự kiện** có thể `NOT_APPLICABLE`, nhưng **SLA nhận heartbeat/manifest** của nguồn vẫn cần đo riêng. “Không có sự kiện” không tự chứng minh nguồn đang hoạt động.

### 5.1. Phân vùng lịch sử không cần mới theo đồng hồ hiện tại

Phân vùng `2026-11-01` đã chốt đúng hạn và không có điều chỉnh nào được thông báo. `MAX(event_time)` của nó cách ngày 10/12 nhiều tuần, nhưng **đó là điều được kỳ vọng**. Kết luận freshness của phân vùng phải dựa vào việc đã được xuất bản trước hạn và có chứng cứ hoàn tất kỳ, không lấy tuổi của sự kiện cuối so với 10/12.

Khi có **backfill** vào ngày 10/12 cho phân vùng 01/11, cần hai phép đo: (a) bản vá được publish sau yêu cầu backfill bao lâu; (b) nội dung lịch sử sau sửa có đầy đủ/chính xác không. Sự kiện lịch sử vẫn có `event_time` cũ dù `published_at` mới.

## 6. Trạng thái đánh giá: đạt, vi phạm, chưa đủ bằng chứng, không áp dụng

Để tránh nhầm sự cố dữ liệu với sự cố telemetry, lưu kết quả theo từng rule:

| Outcome | Ví dụ trong đo freshness | Hành động |
| --- | --- | --- |
| `PASS` | Nhóm bắt buộc đã bao phủ tới target watermark và đủ các khóa kỳ vọng trước hạn. | Lưu chứng cứ, tiếp tục kiểm các chiều khác. |
| `FAIL` | Hạn đã qua, manifest chứng minh thiếu event ID; hoặc nguồn xác nhận watermark chưa tới mốc bắt buộc. | Cảnh báo/truy tìm partition, hỗ trợ backfill và đánh giá tác động. |
| `INSUFFICIENT_DATA` | Chưa đến hạn; thiếu manifest; thiếu metadata watermark cần thiết để kết luận. | Ghi nguyên nhân, người chịu trách nhiệm và thời hạn kiểm lại. |
| `NOT_APPLICABLE` | Nhóm có **0 sự kiện được kỳ vọng** và nguồn đã xác nhận rõ trạng thái không phát sinh. | Không cộng vào mẫu số event freshness; kiểm heartbeat/nguồn riêng. |
| `EXECUTION_ERROR` (riêng) | SQL timeout, không đọc được bảng chứng cứ hoặc job không chạy. | Ghi trạng thái kỹ thuật; không gán bản ghi `PASS`. |

**Một sự cố có thể tạo hai kết quả:** nếu thiếu watermark sau hạn, rule **chất lượng dữ liệu qua bằng chứng** có thể là `INSUFFICIENT_DATA`, còn rule **SLA cập nhật telemetry/heartbeat** là `FAIL`. Cần ghi hai rule ID riêng, không sửa ý nghĩa của trạng thái để KPI trông tốt.

### 6.1. Thuật toán ra quyết định có điều kiện

```mermaid
flowchart TD
    A["Manifest và chính sách theo dataset/partition/group"] --> B{"Thông tin expected/target/deadline hợp lệ?"}
    B -->|Không| C["INSUFFICIENT_DATA: thiếu tiền đề"]
    B -->|Có| D{"Expected events = 0?"}
    D -->|Có, no-events confirmed| E["NOT_APPLICABLE cho event freshness"]
    D -->|Có, chưa xác minh| C
    D -->|Không| F{"Đủ event ID và tiến độ >= target?"}
    F -->|Có và evidence ready| G["PASS"]
    F -->|Chưa| H{"Đã hết deadline?"}
    H -->|Chưa| C
    H -->|Đã, có bằng chứng thiếu / watermark sau| I["FAIL"]
    H -->|Đã, nhưng không có evidence quyết định| C
    C --> J["Recheck, telemetry alert và owner"]
```

Đây là **quy trình minh họa**; thứ tự ưu tiên giữa lỗi khóa, thiếu dòng, thiếu watermark và quá hạn phải được đặc tả rõ để hai triển khai SQL/Java trả kết luận tương đương.

### 6.2. Khi nào được kết luận `FAIL` từ số lượng?

Nếu manifest đáng tin nói cần có **50 event ID duy nhất**, nhưng sau hạn consumer mới ghi nhận 41 ID, đây là bằng chứng **thiếu ít nhất 9 event trong phạm vi đã chốt**. Ta có thể `FAIL` completeness/timeliness của kỳ, kể cả khi watermark không sẵn sàng.

Ngược lại, nếu số 50 chỉ là ước lượng từ trung bình ngày trước, không được dùng như manifest chắc chắn để gán `FAIL` từng event. Khi đó nên tạo một **anomaly alert** về lưu lượng hoặc trạng thái chờ xác minh, không biến baseline thống kê thành nguồn sự thật.

## 7. Chỉ số độ mới và mẫu số ở nhiều cấp

### 7.1. Các chỉ số theo bảng và nhóm

| Metric | Định nghĩa | Mẫu số/điểm cần chú ý |
| --- | --- | --- |
| `latest_event_at` | Event time lớn nhất trong nhóm đã nhận. | Không biết event chưa đến; chỉ quan sát. |
| `latest_ingested_at` | Thời điểm nạp lớn nhất. | Có thể tăng vì replay/backfill. |
| `latest_published_at` | Thời điểm xuất bản lớn nhất. | Có thể là re-publish dữ liệu cũ. |
| `source_watermark` | Mốc tiến độ nguồn đã xác minh. | Phải hiểu ngữ nghĩa và phạm vi watermark. |
| `watermark_gap` | `expected_through - source_watermark`. | Chênh lệch tiến độ so với mục tiêu của **kỳ/nhóm**, không phải tuổi hiện tại. |
| `deadline_delay` | `evaluated_at - deadline_at` khi kỳ quá hạn chưa đạt. | Không gọi trễ nếu dữ liệu đã đạt trước deadline. |
| `arrival_coverage` | `observed_distinct_event_ids / expected_event_ids`. | Chỉ hợp lệ khi manifest IDs/counts đáng tin, cùng scope. |
| `decision_coverage` | `(P+F)/(P+F+U)`. | Tính trên các nhóm **ứng viên bắt buộc**, tách nhóm N/A. |
| `group_pass_share_decided` | `P/(P+F)`. | Không tính U thành PASS và không suy ra toàn tập tốt. |
| `event_on_time_share` | Event được publish trước deadline / event kỳ vọng đã xác định. | Cần tính cả event bị mất/đến sau hạn. |

**Lưu ý về “đã đủ số dòng”:** số *delivery* không bằng số *event*. 100 delivery có thể chỉ là 70 event ID do retry; và 100 event ID không chứng minh đúng tập 100 ID kỳ vọng nếu bị thay thế bằng ID khác. Nếu manifest chứa danh sách ID, so **tập khóa** thay vì chỉ so `COUNT(DISTINCT)`; phép đếm là bước sàng lọc, không phải chứng nhận completeness tuyệt đối.

### 7.2. Tổng hợp từ nhóm lên phân vùng và bảng

Giả sử `P`, `F`, `U`, `A` là số **nhóm được kỳ vọng** có kết quả tương ứng:

```text
required_candidates = P + F + U
decided_groups = P + F
decision_coverage = decided_groups / required_candidates
pass_share_on_decided = P / decided_groups
```

Nếu `required_candidates = 0`, tỷ lệ cần báo **không xác định hoặc không áp dụng** theo chính sách; không tự ghi 100%.

Chính sách tổng hợp **không dung sai**:

```text
if any required group = FAIL: overall = FAIL
else if any required group = INSUFFICIENT_DATA: overall = INSUFFICIENT_DATA
else if all required groups = PASS: overall = PASS
else if only N/A groups and evidence sound: overall = NOT_APPLICABLE
```

Một hệ thống khác có thể dùng trọng số/severity hoặc ngưỡng tỷ lệ đạt, nhưng phải công bố rõ. **Không thay `MIN`/ `MAX` timestamp bằng một overall status duy nhất** mà không biết nhóm nào bị lỗi và ảnh hưởng tới người dùng nào.

### 7.3. Cận dưới và cận trên khi có nhóm chưa đánh giá

Với các nhóm ứng viên `N=P+F+U` và mọi nhóm có trọng số bằng nhau, cận cho tỷ lệ nhóm vi phạm:

```text
confirmed_failure_lower_bound = F / N
possible_failure_upper_bound = (F + U) / N
```

Đây là **biên kịch bản theo nhóm đang xét**, không phải khoảng tin cậy thống kê. Nếu một số U sau đó được chứng minh không phải nhóm phải cập nhật, mẫu số thay đổi; đừng dùng biên này để khẳng định phần trăm dữ liệu thật của toàn doanh nghiệp khi chưa kiểm coverage nguồn.

## 8. PostgreSQL: profiling thời gian theo bảng, phân vùng và nhóm

Giả sử các bảng/vật liệu minh họa:

```text
order_event_deliveries(
    batch_id text,
    dataset_name text,
    partition_day date,
    source_system text,
    customer_segment text,
    event_id text,
    event_time timestamptz,
    ingested_at timestamptz,
    published_at timestamptz
)
```

Một dòng là **một lần nhận event**; có thể có retry. `partition_day` là ngày nghiệp vụ đã quy ước ở UTC+07:00, **không** mặc định là `DATE(ingested_at)`. Phải đảm bảo `dataset_name, partition_day, source_system, customer_segment` có giá trị và được chuẩn hóa theo hợp đồng; thiếu khóa nhóm là một rule completeness riêng.

### 8.1. Mốc mới nhất theo bảng

```sql
SELECT
    dataset_name,
    COUNT(*) AS delivery_rows,
    COUNT(DISTINCT event_id) AS distinct_known_event_ids,
    COUNT(*) FILTER (WHERE event_id IS NULL) AS missing_event_id_rows,
    MAX(event_time) AS newest_observed_event_at,
    MAX(ingested_at) AS latest_ingest_at,
    MAX(published_at) AS latest_publish_at
FROM order_event_deliveries
WHERE batch_id = :batch_id
GROUP BY dataset_name;
```

`COUNT(DISTINCT event_id)` bỏ qua `NULL`, còn `MAX` bỏ qua timestamp `NULL`. Các tham số `:batch_id` và các `:...` bên dưới là bind parameters của ứng dụng/driver, **không phải** biến PostgreSQL tự sinh.

Nếu bảng rỗng, `GROUP BY dataset_name` không sinh ra dòng nào. **Không được** diễn giải việc không có hàng kết quả là “không có vi phạm”; cần dùng danh sách dataset/partition **kỳ vọng** từ manifest để phát hiện bảng không cập nhật.

### 8.2. Mốc theo phân vùng

```sql
SELECT
    dataset_name,
    partition_day,
    COUNT(*) AS deliveries,
    COUNT(DISTINCT (source_system, event_id))
        AS distinct_known_source_events,
    MAX(event_time) AS newest_event_at,
    MAX(ingested_at) AS latest_ingest_at,
    MAX(published_at) AS latest_publish_at
FROM order_event_deliveries
WHERE batch_id = :batch_id
GROUP BY dataset_name, partition_day
ORDER BY dataset_name, partition_day;
```

Trong PostgreSQL, cú pháp `COUNT(DISTINCT (source_system, event_id))` đếm các cặp composite khác nhau; các cặp có khóa thành phần thiếu cần được kiểm **riêng** thay vì được mặc định xem là event hợp lệ. Trong dữ liệu nhiều tenant, khóa phải có thêm `tenant_id` nếu hợp đồng yêu cầu.

**Không lấy** `latest_ingest_at` của partition cũ để suy luận tất cả event lịch sử đều mới: backfill cũng làm timestamp nạp tăng.

### 8.3. Mốc theo cả phân vùng và nhóm

```sql
SELECT
    dataset_name,
    partition_day,
    source_system,
    customer_segment,
    COUNT(*) AS delivery_rows,
    COUNT(DISTINCT event_id) AS distinct_event_ids,
    COUNT(*) FILTER (
        WHERE event_id IS NULL OR BTRIM(event_id) = ''
    ) AS missing_event_id_rows,
    MAX(event_time) AS newest_observed_event_at,
    MAX(ingested_at) AS latest_ingest_at,
    MAX(published_at) AS latest_publish_at
FROM order_event_deliveries
WHERE batch_id = :batch_id
GROUP BY dataset_name, partition_day, source_system, customer_segment
ORDER BY dataset_name, partition_day, source_system, customer_segment;
```

Đây là bước **profiling quan sát**, chưa phải freshness check đầy đủ vì nó **không thể cho ra nhóm hoàn toàn vắng mặt**. Muốn xác nhận `POS_B/RETAIL` không nạp dữ liệu trong khi đáng lẽ phải có, cần nối từ **manifest kỳ vọng** bằng `LEFT JOIN`.

## 9. PostgreSQL: đánh giá độ mới bằng manifest và watermark

Giả sử hệ thống có ba bảng metadata **được quản trị**:

```text
dq_run_context(
    run_id text PRIMARY KEY,
    evaluated_at timestamptz NOT NULL
)

dq_expected_groups(
    run_id text,
    dataset_name text,
    partition_day date,
    source_system text,
    customer_segment text,
    expected_distinct_events bigint,
    expected_through timestamptz,
    deadline_at timestamptz,
    no_events_confirmed boolean
)

dq_source_progress(
    run_id text,
    dataset_name text,
    partition_day date,
    source_system text,
    customer_segment text,
    watermark_at timestamptz,
    reference_ready boolean
)
```

**Hợp đồng dữ liệu quan trọng:**

1. Mỗi `dq_expected_groups` có **một dòng** trên `(run_id,dataset_name,partition_day,source_system,customer_segment)`; `dq_source_progress` có tối đa một dòng tương ứng.
2. `expected_distinct_events` là số **event ID riêng biệt kỳ vọng đến `expected_through`** trong nhóm, lấy từ nguồn/manifest độc lập. Không dùng số delivery hay chính bảng đích làm expected.
3. `deadline_at` là hạn dữ liệu phải có **đầy đủ theo cửa sổ**, không nhất thiết trùng `expected_through`.
4. `watermark_at` là watermark có ngữ nghĩa **bao phủ tới thời điểm** cho đúng **nguồn, nhóm và phân vùng**. Nếu chỉ có watermark toàn nguồn mà hợp đồng không đảm bảo bao phủ tất cả nhóm, **không** được suy ra từng nhóm đã đủ.
5. `reference_ready` phải có chứng cứ về độ tin cậy của watermark; không chỉ kiểm timestamp khác `NULL`.
6. Những bản ghi không có `event_id` hoặc nhóm/partition chưa xác định cần báo riêng; ví dụ dưới dùng đếm event ID đã biết.

### 9.1. Tạo kết quả cho cả nhóm không có dữ liệu

```sql
WITH actual AS (
    SELECT
        dataset_name,
        partition_day,
        source_system,
        customer_segment,
        COUNT(*) AS delivery_rows,
        COUNT(DISTINCT event_id) FILTER (
            WHERE event_id IS NOT NULL AND BTRIM(event_id) <> ''
        ) AS distinct_event_ids,
        COUNT(*) FILTER (
            WHERE event_id IS NULL OR BTRIM(event_id) = ''
        ) AS missing_event_id_rows,
        MAX(event_time) AS newest_event_at,
        MAX(ingested_at) AS latest_ingest_at,
        MAX(published_at) AS latest_publish_at
    FROM order_event_deliveries
    WHERE batch_id = :batch_id
    GROUP BY dataset_name, partition_day, source_system, customer_segment
),
assessed AS (
    SELECT
        m.run_id,
        m.dataset_name,
        m.partition_day,
        m.source_system,
        m.customer_segment,
        c.evaluated_at,
        m.expected_distinct_events,
        m.expected_through,
        m.deadline_at,
        COALESCE(a.delivery_rows, 0) AS delivery_rows,
        COALESCE(a.distinct_event_ids, 0) AS observed_distinct_events,
        COALESCE(a.missing_event_id_rows, 0) AS missing_event_id_rows,
        a.newest_event_at,
        a.latest_ingest_at,
        a.latest_publish_at,
        p.watermark_at,
        p.reference_ready,
        CASE
            WHEN m.expected_distinct_events IS NULL
              OR m.expected_distinct_events < 0
              OR m.expected_through IS NULL
              OR m.deadline_at IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN m.expected_distinct_events = 0
             AND m.no_events_confirmed IS TRUE
             AND COALESCE(a.delivery_rows, 0) = 0
                THEN 'NOT_APPLICABLE'
            WHEN m.expected_distinct_events = 0
             AND m.no_events_confirmed IS TRUE
             AND COALESCE(a.delivery_rows, 0) > 0
                THEN 'FAIL'
            WHEN m.expected_distinct_events = 0
                THEN 'INSUFFICIENT_DATA'
            WHEN COALESCE(a.distinct_event_ids, 0) >=
                 m.expected_distinct_events
             AND COALESCE(a.missing_event_id_rows, 0) = 0
             AND p.reference_ready IS TRUE
             AND p.watermark_at >= m.expected_through
                THEN 'PASS'
            WHEN c.evaluated_at < m.deadline_at
                THEN 'INSUFFICIENT_DATA'
            WHEN COALESCE(a.distinct_event_ids, 0) <
                 m.expected_distinct_events
                THEN 'FAIL'
            WHEN p.reference_ready IS TRUE
             AND p.watermark_at < m.expected_through
                THEN 'FAIL'
            ELSE 'INSUFFICIENT_DATA'
        END AS freshness_outcome
    FROM dq_expected_groups AS m
    JOIN dq_run_context AS c ON c.run_id = m.run_id
    LEFT JOIN actual AS a
      ON a.dataset_name = m.dataset_name
     AND a.partition_day = m.partition_day
     AND a.source_system = m.source_system
     AND a.customer_segment = m.customer_segment
    LEFT JOIN dq_source_progress AS p
      ON p.run_id = m.run_id
     AND p.dataset_name = m.dataset_name
     AND p.partition_day = m.partition_day
     AND p.source_system = m.source_system
     AND p.customer_segment = m.customer_segment
    WHERE m.run_id = :run_id
)
SELECT
    *,
    CASE
        WHEN watermark_at IS NULL OR expected_through IS NULL
            THEN NULL
        ELSE EXTRACT(EPOCH FROM (expected_through - watermark_at))
    END AS watermark_gap_seconds,
    CASE
        WHEN freshness_outcome = 'FAIL'
         AND evaluated_at >= deadline_at
            THEN EXTRACT(EPOCH FROM (evaluated_at - deadline_at))
        ELSE NULL
    END AS overdue_seconds_if_failed
FROM assessed
ORDER BY dataset_name, partition_day, source_system, customer_segment;
```

**Diễn giải và giới hạn:**

- `LEFT JOIN` xuất phát từ manifest nên **nhóm chưa có dòng nào** vẫn xuất hiện. Điều này tốt hơn `GROUP BY` chỉ từ bảng event.
- `PASS` đòi đủ **số ID đã biết**, không có khóa event thiếu trong nhóm, cùng watermark được chứng nhận >= target. Nếu thiếu khóa event ở phần quan sát, hệ thống cần rule completeness riêng.
- Sau hạn, thiếu số event ID so với manifest được `FAIL` dù không có watermark, vì **manifest độc lập** đã cung cấp bằng chứng thiếu. Nếu đã đủ số lượng nhưng mất watermark, kết luận `INSUFFICIENT_DATA` và cần một **rule SLA telemetry** riêng để báo lỗi quá hạn.
- Nếu `reference_ready IS TRUE` và watermark < target khi đã hết hạn, kết luận `FAIL` độ mới; trước hạn giữ `INSUFFICIENT_DATA` thay vì báo trễ sớm.
- Với expected = 0 và bằng chứng “không có event” đáng tin, `NOT_APPLICABLE` chỉ áp cho **event freshness**. Nếu xuất hiện event dù manifest đã xác nhận 0, có mâu thuẫn manifest–nguồn cần điều tra (`FAIL` chính sách ví dụ).
- Query dùng `COUNT(DISTINCT event_id)` như **kiểm số lượng**. Nếu manifest có **tập event ID cụ thể**, hãy so membership bằng anti-join: đúng số ID chưa chắc đúng **những** ID phải có. Dữ liệu extra/duplicate, event rơi sang nhầm partition hoặc ngày cần rule riêng.
- Một watermark có thể vượt target nhưng do nguồn phát sai ngữ nghĩa hoặc có lỗ hổng event; phải kiểm chính sách watermark, event sequence và checksum/manifest. Không lấy cờ readiness từ các dòng của chính bảng đích.
- Khóa ghép nhóm phải **không `NULL`**, có unique constraint theo hợp đồng. Nếu metadata trùng khóa, `LEFT JOIN` làm nhân dòng, ảnh hưởng KPI; cần kiểm tính duy nhất trước khi chạy.
- Đây là **kết luận về bao phủ và thời hạn ở nhóm**, chưa xác nhận mọi event chính xác, hợp lệ hoặc đã được publish ở bảng tiêu thụ. SLA xuất bản cần rule độc lập khi `latest_publish_at` không thể chứng minh tất cả ID đã publish.

### 9.2. Tổng hợp theo phân vùng rồi theo bảng

Lưu kết quả mục 9.1 vào `dq_group_freshness_results(run_id,dataset_name,partition_day,source_system,customer_segment,freshness_outcome)` với khóa duy nhất. Khi đó:

```sql
WITH per_partition AS (
    SELECT
        run_id,
        dataset_name,
        partition_day,
        COUNT(*) FILTER (WHERE freshness_outcome = 'PASS') AS p,
        COUNT(*) FILTER (WHERE freshness_outcome = 'FAIL') AS f,
        COUNT(*) FILTER (
            WHERE freshness_outcome = 'INSUFFICIENT_DATA'
        ) AS u,
        COUNT(*) FILTER (
            WHERE freshness_outcome = 'NOT_APPLICABLE'
        ) AS a
    FROM dq_group_freshness_results
    WHERE run_id = :run_id
    GROUP BY run_id, dataset_name, partition_day
)
SELECT
    *,
    ROUND(p::numeric / NULLIF(p + f, 0), 4) AS pass_share_decided,
    ROUND((p + f)::numeric / NULLIF(p + f + u, 0), 4)
        AS decision_coverage,
    CASE
        WHEN f > 0 THEN 'FAIL'
        WHEN u > 0 THEN 'INSUFFICIENT_DATA'
        WHEN p > 0 THEN 'PASS'
        WHEN a > 0 THEN 'NOT_APPLICABLE'
        ELSE 'INSUFFICIENT_DATA'
    END AS partition_outcome
FROM per_partition
ORDER BY dataset_name, partition_day;
```

Sau đó bảng có thể được tổng hợp bằng chính chính sách **không dung sai** theo các partition thuộc danh sách **kỳ vọng**. Đừng chỉ nhóm các partition có kết quả: nếu một partition **không được tạo ở manifest**, nó có thể biến mất khỏi báo cáo. Cần kiểm completeness của **chính manifest** dựa trên lịch partition dự kiến.

**Chính sách tổng hợp quan trọng:** một partition `FAIL` có thể chặn xuất bản báo cáo trọng yếu, trong khi một partition lịch sử ngoại vi `INSUFFICIENT_DATA` có thể cho phép cảnh báo thay vì dừng pipeline; sự khác biệt phải do owner xác nhận bằng severity, không lén thay mẫu số.

### 9.3. Đo nhóm không có bản ghi và missing partition

Một câu hỏi không thể trả lời từ bảng event đơn lẻ là “nhóm nào không xuất hiện?” Hãy chạy phép kiểm anti-join từ danh sách `dq_expected_groups`:

```sql
SELECT
    m.run_id,
    m.dataset_name,
    m.partition_day,
    m.source_system,
    m.customer_segment,
    m.expected_distinct_events,
    m.deadline_at
FROM dq_expected_groups AS m
WHERE m.run_id = :run_id
  AND m.expected_distinct_events > 0
  AND NOT EXISTS (
      SELECT 1
      FROM order_event_deliveries AS e
      WHERE e.batch_id = :batch_id
        AND e.dataset_name = m.dataset_name
        AND e.partition_day = m.partition_day
        AND e.source_system = m.source_system
        AND e.customer_segment = m.customer_segment
  )
ORDER BY m.dataset_name, m.partition_day, m.source_system, m.customer_segment;
```

Kết quả là **những nhóm có kỳ vọng dương nhưng hoàn toàn vắng mặt trong batch kiểm**; còn cần đối chiếu `deadline_at` với `evaluated_at` để phân biệt *chưa đến hạn* và *đã quá hạn*. Nếu một nhóm có nhiều batch để bổ sung cùng kỳ, điều kiện `batch_id = :batch_id` phải được thay bằng **cửa sổ dữ liệu thực sự thuộc SLA**, tránh báo thiếu vì chọn sai batch.

## 10. Phân phối độ trễ và phần bản ghi chưa xuất bản

Một `MAX(published_at)` đúng giờ không đủ để biết **toàn bộ event** đến đúng hạn. Cần tính latency theo bản ghi (trên tập đã đến), đồng thời so với manifest để phát hiện phần không xuất hiện.

### 10.1. Các phép đo latency trên bản ghi đã biết

```sql
WITH delays AS (
    SELECT
        source_system,
        customer_segment,
        event_id,
        event_time,
        ingested_at,
        published_at,
        EXTRACT(EPOCH FROM (ingested_at - event_time))
            AS event_to_ingest_seconds,
        EXTRACT(EPOCH FROM (published_at - ingested_at))
            AS ingest_to_publish_seconds,
        EXTRACT(EPOCH FROM (published_at - event_time))
            AS end_to_end_seconds
    FROM order_event_deliveries
    WHERE batch_id = :batch_id
)
SELECT
    source_system,
    customer_segment,
    COUNT(*) AS received_deliveries,
    COUNT(*) FILTER (
        WHERE published_at IS NULL
    ) AS not_yet_published_deliveries,
    COUNT(*) FILTER (
        WHERE end_to_end_seconds < 0
    ) AS negative_latency_deliveries,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY end_to_end_seconds
    ) AS p50_end_to_end_seconds,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY end_to_end_seconds
    ) AS p95_end_to_end_seconds,
    MAX(end_to_end_seconds) AS max_end_to_end_seconds
FROM delays
GROUP BY source_system, customer_segment
ORDER BY source_system, customer_segment;
```

`PERCENTILE_CONT` bỏ qua các giá trị thời gian không tính được (`NULL`). Tỷ lệ p95/p50 ở đây chỉ đo **những delivery đã có `published_at`**, có thể có replay làm một event được đếm nhiều lần. Muốn đo độ trễ theo **event ID duy nhất**, phải chọn kết quả publish hợp lệ của mỗi event theo hợp đồng (ví dụ publish đầu tiên thành công), rồi tính phân phối. Nếu có **event chưa tới**, cả `p95` và `max` từ bảng này vẫn không đo được phần bị mất.

Hơn nữa, `published_at` có thể ghi thời điểm từng event được xuất bản hoặc thời điểm batch; phải xác nhận ngữ nghĩa. `ingest_to_publish_seconds` và `event_to_ingest_seconds` có thể phân tích riêng để tìm nghẽn ở nguồn hay ở downstream.

### 10.2. Tỷ lệ đúng hạn cần deadline của từng event

Giả sử `dq_expected_events(source_system,event_id,deadline_at,partition_day)` là manifest theo **event ID**, và bảng `dq_canonical_publications` có tối đa một thời điểm publish đầu tiên được xác nhận cho mỗi event:

```sql
SELECT
    m.source_system,
    m.partition_day,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE p.first_published_at <= m.deadline_at
    ) AS on_time_events,
    COUNT(*) FILTER (
        WHERE p.first_published_at > m.deadline_at
    ) AS late_published_events,
    COUNT(*) FILTER (
        WHERE p.first_published_at IS NULL
    ) AS not_yet_published_events,
    ROUND(
        COUNT(*) FILTER (
            WHERE p.first_published_at <= m.deadline_at
        )::numeric / NULLIF(COUNT(*), 0), 4
    ) AS on_time_share_of_expected
FROM dq_expected_events AS m
LEFT JOIN dq_canonical_publications AS p
  ON p.source_system = m.source_system
 AND p.event_id = m.event_id
GROUP BY m.source_system, m.partition_day;
```

**Giới hạn:** nếu chạy trước deadline, event chưa publish **chưa trễ**; chỉ số `on_time_share_of_expected` là tiến độ tạm thời, không phải tỷ lệ SLA cuối kỳ. Cần so `evaluated_at` với hạn của từng event để phân loại `PENDING` hay `MISSED_DEADLINE`. Bảng manifest phải chứa đúng event kỳ vọng và khóa không trùng; `dq_canonical_publications` phải xác định được publish đầu tiên hợp lệ, không nhân event do retry.

## 11. Java 17: đánh giá freshness theo từng nhóm

Mẫu Java 17 dưới đây nhận **chính sách theo partition/nhóm** và **bằng chứng quan sát** đã được xác minh từ pipeline. Truyền `now` (mốc `evaluated_at`) làm tham số cố định để chạy lại cùng snapshot có thể tái lập, thay vì gọi `Instant.now()` giữa từng bản ghi.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;

public final class GroupFreshnessEvaluator {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record Policy(
        String dataset,
        LocalDate partitionDay,
        String sourceSystem,
        String customerSegment,
        Long expectedDistinctEvents,
        Instant expectedThrough,
        Instant deadlineAt,
        boolean noEventsConfirmed
    ) {}

    public record Evidence(
        long observedDistinctEvents,
        long deliveryRows,
        long missingEventIdRows,
        Instant sourceWatermark,
        Boolean referenceReady
    ) {}

    public record Result(
        Outcome outcome,
        String reasonCode,
        long observedDistinctEvents,
        Long expectedDistinctEvents
    ) {}

    public static Result evaluate(
        Policy policy, Evidence evidence, Instant evaluatedAt
    ) {
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(evidence, "evidence");
        Objects.requireNonNull(evaluatedAt, "evaluatedAt");

        if (evidence.observedDistinctEvents() < 0
                || evidence.deliveryRows() < 0
                || evidence.missingEventIdRows() < 0
                || evidence.observedDistinctEvents() >
                   evidence.deliveryRows()
                || evidence.missingEventIdRows() >
                   evidence.deliveryRows()) {
            throw new IllegalArgumentException(
                "Invalid aggregated evidence counters");
        }

        Long expected = policy.expectedDistinctEvents();
        if (expected == null || expected < 0
                || policy.expectedThrough() == null
                || policy.deadlineAt() == null) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "EXPECTED_MANIFEST_OR_DEADLINE_MISSING",
                evidence, expected);
        }

        if (expected == 0L) {
            if (policy.noEventsConfirmed()
                    && evidence.deliveryRows() == 0L) {
                return result(
                    Outcome.NOT_APPLICABLE,
                    "CONFIRMED_NO_EVENTS_EXPECTED", evidence, expected);
            }
            if (policy.noEventsConfirmed()
                    && evidence.deliveryRows() > 0L) {
                return result(
                    Outcome.FAIL,
                    "OBSERVED_EVENTS_CONTRADICT_ZERO_MANIFEST",
                    evidence, expected);
            }
            return result(
                Outcome.INSUFFICIENT_DATA,
                "ZERO_EVENT_EXPECTATION_UNCONFIRMED",
                evidence, expected);
        }

        boolean watermarkReady =
            Boolean.TRUE.equals(evidence.referenceReady())
            && evidence.sourceWatermark() != null;
        boolean enoughEventIds =
            evidence.observedDistinctEvents() >= expected;

        if (enoughEventIds
                && evidence.missingEventIdRows() == 0L
                && watermarkReady
                && !evidence.sourceWatermark()
                    .isBefore(policy.expectedThrough())) {
            return result(
                Outcome.PASS,
                "EVENTS_AND_WATERMARK_REACHED_TARGET",
                evidence, expected);
        }

        if (evaluatedAt.isBefore(policy.deadlineAt())) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "WAITING_BEFORE_DEADLINE", evidence, expected);
        }
        if (!enoughEventIds) {
            return result(
                Outcome.FAIL,
                "EXPECTED_EVENT_IDS_MISSING_AFTER_DEADLINE",
                evidence, expected);
        }
        if (watermarkReady
                && evidence.sourceWatermark()
                    .isBefore(policy.expectedThrough())) {
            return result(
                Outcome.FAIL,
                "WATERMARK_BEHIND_AFTER_DEADLINE",
                evidence, expected);
        }
        return result(
            Outcome.INSUFFICIENT_DATA,
            "KEY_OR_REFERENCE_EVIDENCE_UNRESOLVED",
            evidence, expected);
    }

    private static Result result(
        Outcome outcome, String reason,
        Evidence e, Long expected
    ) {
        return new Result(
            outcome, reason, e.observedDistinctEvents(), expected);
    }
}
```

### 11.1. Kỳ vọng và giới hạn

- `Policy` và `Evidence` phải cùng **dataset, partition, source, group và mốc đánh giá**. Ví dụ tinh gọn không chứa toàn bộ khóa ở `Evidence`; tầng đọc dữ liệu phải join/validate đúng khóa và unique constraint.
- `expectedDistinctEvents` phải đến từ **manifest độc lập đã xác minh**. Nếu dùng số ước lượng, không được tự động gọi bản ghi thiếu là `FAIL` chắc chắn.
- `sourceWatermark` chỉ đáng tin khi `referenceReady=true` có bằng chứng và ngữ nghĩa watermark phù hợp với **cùng nhóm**.
- Việc `observedDistinctEvents >= expected` là kiểm **số lượng**. Nếu manifest liệt kê event ID cụ thể, phải so tập khóa; cùng số lượng không chứng minh đúng event.
- `missingEventIdRows > 0` nên được đánh giá **`FAIL` của rule completeness ID riêng** nếu event ID bắt buộc. Rule freshness giữ `INSUFFICIENT_DATA` khi không thể xác nhận toàn bộ phần đã nhận.
- `Result` không biểu diễn các lỗi kỹ thuật như query timeout; những lỗi đó phải ghi ở `execution_status` của run và không chuyển thành `FAIL` bản ghi.
- Các policy cũ có thể đã thay đổi khi lịch nguồn đổi; lưu `rule_version`, `policy_version`, `manifest_version`, `dataset_version` và `evaluated_at` để chạy lại nhất quán.

### 11.2. Kiểm thử biên

| Trường hợp | Kết quả kỳ vọng | Lý do |
| --- | --- | --- |
| Expected=120, observed=120, watermark đạt, ready=true | `PASS` | Có đủ tiến độ và số event theo ví dụ. |
| Expected=50, observed=41, hết deadline | `FAIL` | Manifest xác nhận thiếu event. |
| Expected=50, observed=41, còn trước deadline | `INSUFFICIENT_DATA` | Chưa có kết luận trễ; còn thời gian chờ. |
| Expected=60, observed=60, watermark sau hạn vẫn chưa tới target | `FAIL` | Tiến độ chưa đạt. |
| Expected=20, observed=20, watermark mất | `INSUFFICIENT_DATA` | Chưa chứng minh bao phủ; theo dõi telemetry SLA riêng. |
| Expected=0, observed=0, `noEventsConfirmed=true` | `NOT_APPLICABLE` | Không phát sinh được nguồn xác nhận. |
| Expected=0, observed=5, `noEventsConfirmed=true` | `FAIL` | Quan sát mâu thuẫn manifest 0. |
| Expected=0 nhưng chưa có bằng chứng `noEventsConfirmed` | `INSUFFICIENT_DATA` | Không tự coi nguồn im lặng là bình thường. |
| Expected unknown hoặc deadline missing | `INSUFFICIENT_DATA` | Thiếu đặc tả kiểm. |
| Event ID bị thiếu dù nguồn có nhiều delivery | Có thể `INSUFFICIENT_DATA` freshness, rule ID riêng `FAIL` | Không thể xác nhận uniqueness/coverage. |

## 12. Nhận diện tình huống gây báo sai hoặc bỏ sót

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng `MAX(ingested_at)` cấp bảng. | **Bỏ sót** một nguồn/partition stale vì nguồn khác có ingest mới. | Đo theo manifest, partition và group bắt buộc. |
| So partition lịch sử với `NOW() - 5 phút`. | **Báo sai** phân vùng đã đóng hợp lệ. | Chọn `expected_through` và `deadline_at` theo kỳ. |
| Lấy `MAX(event_time)` làm bằng chứng nguồn đầy đủ. | Bỏ sót các event thấp hơn bị mất/lỗ hổng ID. | Dùng manifest, offset/sequence hoặc watermark có hợp đồng. |
| Coi nhóm rỗng là `PASS`. | Bỏ sót cả batch hoặc nhóm nguồn ngừng nạp. | So danh sách nhóm kỳ vọng, xác minh “no events” qua heartbeat. |
| Đếm số delivery thay cho event ID. | Replay làm tăng coverage giả. | `COUNT(DISTINCT event_id)`, kiểm khóa thiếu và event set. |
| Chỉ xem latency của dòng đã publish. | Không thấy event chưa đến/chưa publish. | Bổ sung expected IDs và các trạng thái pending/missed. |
| Dùng timestamp ingest mới sau backfill làm bằng chứng event mới. | Bảng trông rất fresh dù sự kiện nguồn cũ. | Giữ `event_time`, `ingested_at`, watermark, phiên bản. |
| Trộn đồng hồ timezone hoặc clock skew. | Latency âm/dương sai, cảnh báo giả. | Dùng `timestamptz`, mốc UTC/offset có nghĩa, đồng bộ clock. |
| Một ngưỡng cho mọi nhóm. | Báo sai nguồn batch, bỏ sót nguồn streaming. | Policy theo source, segment, lịch nghiệp vụ và severity. |
| Coi watermark mất là luôn dữ liệu chắc chắn trễ. | Nhầm sự cố quan sát với sự cố thực tế. | `INSUFFICIENT_DATA` cho rule cần chứng cứ; rule telemetry riêng. |

### 12.1. Phát hiện bất thường không đồng nghĩa xác nhận trễ

Nếu sản lượng nhóm giảm 90% so với tuần trước, đó là **tín hiệu bất thường**. Có thể do ngày nghỉ, chiến dịch kết thúc hoặc thực sự mất dữ liệu. Khi chưa có manifest kỳ vọng cho kỳ hiện tại, hãy ghi cảnh báo để điều tra, **không tự gán số event thiếu** theo một mức trung bình lịch sử.

Ngược lại, khi manifest nguồn xác nhận phải có 100 event, mới thấy 70 sau hạn thì đã có bằng chứng **thiếu 30 event**, không cần chờ detector học máy.

### 12.2. Freshness khác completeness và accuracy

- Một nhóm nhận đủ **100 event ID** nhưng đến 2 giờ sau deadline: completeness có thể đạt, **timeliness FAIL**.
- Một nhóm nhận đúng hạn nhưng thiếu **20 event ID**: timeliness theo độ sẵn sàng cho người dùng và completeness của kỳ có thể đều vi phạm; giữ kết quả **hai rule** tách biệt.
- Một nhóm có watermark tới target nhưng số tiền trong sự kiện sai: freshness có thể `PASS`, **accuracy FAIL** sau đối soát.
- Một nhóm có nhiều replay: `MAX(ingested_at)` mới, nhưng **uniqueness ở delivery** khác với event uniqueness và nguồn có thể vẫn thiếu event thật.
- Một nhóm có mã trạng thái ngoài tập cho phép: **validity** vi phạm dù sự kiện đến đúng hạn.

Không dùng một tỷ lệ freshness thay thế toàn bộ sáu chiều chất lượng.

## 13. Triển khai giám sát và xử lý sự cố trong pipeline

```mermaid
flowchart LR
    A["Lịch nguồn + manifest nhóm/partition"] --> B["Ingest raw với event ID, event_time, ingested_at"]
    B --> C["Profiling + kiểm schema/uniqueness"]
    C --> D["Đọc watermark, expected_through, deadline"]
    D --> E["Đánh giá freshness theo group/partition"]
    E --> F{"PASS / FAIL / U / N/A"}
    F -->|PASS| G["Theo dõi publication SLA và chất lượng khác"]
    F -->|FAIL| H["Ticket / quarantine / replay / backfill"]
    F -->|U| I["Bổ sung evidence / owner / recheck"]
    F -->|N/A| J["Giám sát heartbeat/no-events SLA"]
    H --> K["Sửa nguồn, kiểm idempotency và re-evaluate"]
    I --> K
    K --> E
    G --> L["Dashboard + trend + cảnh báo theo nhóm"]
    J --> L
```

### 13.1. Lưu bằng chứng cho từng kết quả

```yaml
run_id: "dq-20261210-1000"
dataset: "sales.order_events"
dataset_version: "snapshot-20261210-0958"
partition_day: "2026-12-10"
source_system: "WEB_A"
customer_segment: "BUSINESS"
rule_id: "GROUP_FRESHNESS"
rule_version: "1.0"
policy_version: "hourly-202612"
manifest_version: "source-web-a-20261210-0950"
expected_distinct_events: 50
observed_distinct_events: 41
expected_through: "2026-12-10T09:50:00+07:00"
deadline_at: "2026-12-10T09:55:00+07:00"
source_watermark: "2026-12-10T09:47:00+07:00"
evaluated_at: "2026-12-10T10:00:00+07:00"
outcome: "FAIL"
reason_code: "EXPECTED_EVENTS_MISSING_AFTER_DEADLINE"
execution_status: "SUCCEEDED"
owner: "web-a-order-ingestion"
recheck_at: "2026-12-10T10:10:00+07:00"
```

Đây là **định dạng minh họa**, không phải schema bắt buộc. Nó giúp truy vết vì sao một nhóm bị đánh trễ, tránh việc kết quả thay đổi chỉ vì đồng hồ hiện tại tăng. Bằng chứng nguồn phải có khả năng kiểm tra lại, có version và giới hạn truy cập phù hợp.

### 13.2. Hành động theo mức độ quan trọng

| Tình huống | Phản ứng được cân nhắc | Trách nhiệm |
| --- | --- | --- |
| Streaming nguồn quan trọng chậm quá SLA | Cảnh báo ngay theo ngưỡng, điều tra connector và source offset. | Data platform + owner nguồn. |
| Partition tài chính chưa đủ trước giờ chốt báo cáo | Có thể **chặn publish**/gắn nhãn preliminary theo chính sách. | Owner báo cáo + đội dữ liệu. |
| Nhóm ít hoạt động và chưa có sự kiện | Xác minh heartbeat/manifest, không tự báo lỗi chỉ vì `MAX(event_time)` cũ. | Owner nguồn + giám sát. |
| Nguồn có watermark nhưng downstream chưa publish | Kiểm publication job, bảng đích, `published_at` và quyền truy cập. | Data pipeline/serving. |
| Dữ liệu tới muộn/backfill | Replay idempotent; cập nhật đúng partition, refresh aggregate và giữ lịch sử kết quả đo. | Pipeline + downstream consumers. |
| Không có manifest hoặc mất telemetry | Đánh dấu `INSUFFICIENT_DATA`, mở alert quản trị, xác minh bên nguồn. | Source/observability owner. |

**Không tự sửa timestamp** thành giờ hiện tại để “qua freshness”; cách đó phá vỡ sự thật về thời điểm sự kiện và che giấu trễ. Khi backfill, giữ nguyên event time, lưu ingest/publish time mới và lý do.

### 13.3. Dashboard nên thể hiện gì?

- Số **dataset/partition/group kỳ vọng**, đã quan sát và chưa có bằng chứng.
- Số nhóm `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`; hiển thị **tử số/mẫu số** và chính sách tổng hợp.
- `watermark_gap` và độ trễ so với deadline theo **source + partition + segment**, không chỉ trung bình toàn bảng.
- Tỷ lệ event đã đến/được publish trước hạn, số **event chưa tới** theo manifest và số event đã nhận nhưng chưa publish.
- Tỷ lệ sự kiện có timestamp âm/đến tương lai, thiếu event ID, replay, trùng khóa.
- P50/P95/P99 latency theo nhóm đủ mẫu, số bản ghi bị ảnh hưởng và thời gian khắc phục.
- Xu hướng từng nhóm sau thay đổi pipeline/schema, lịch batch, sự kiện ngày nghỉ hoặc chiến dịch.

Dashboard có thể cho phép drill-down: **Bảng → phân vùng → nhóm → event ID/run ID**. Giữ phiên bản policy và source watermark trong từng lần đo để so sánh theo thời gian công bằng.

## 14. Bài thực hành

### Bài 1 — Nhận diện khi đo cấp bảng bị sai

Bảng `sales.orders` có `MAX(ingested_at) = 09:59` lúc 10:00, nhưng tất cả dòng 10 phút gần nhất đều từ WEB_A. POS_B có manifest cần có giao dịch đến 09:50 trước 09:55, và watermark của POS_B mới là 09:30.

**Hỏi:** Có thể báo bảng “fresh toàn bộ” không? Kết luận cho POS_B sau hạn là gì?

**Đáp án:** Không. `MAX(ingested_at)` toàn bảng chỉ chứng minh có ít nhất một lần nạp mới. Nếu watermark POS_B đáng tin và hợp đồng yêu cầu bao phủ đến 09:50 trước 09:55, POS_B `FAIL` freshness sau hạn. Cần báo trạng thái riêng từng nguồn, rồi tổng hợp bảng theo chính sách đã duyệt.

### Bài 2 — Phân biệt event time, ingest time và publish time

Một sự kiện có:

```text
event_time     = 2026-12-10 09:00:00 +07:00
ingested_at    = 2026-12-10 09:07:00 +07:00
published_at   = 2026-12-10 09:12:00 +07:00
evaluated_at   = 2026-12-10 09:15:00 +07:00
```

Tính `event_to_ingest`, `ingest_to_publish`, `end_to_end`, tuổi từ `event_time` đến `evaluated_at`.

**Đáp án:** `7 phút`, `5 phút`, `12 phút`, `15 phút`. Nếu SLA end-to-end là 10 phút theo cùng hợp đồng, sự kiện **xuất bản trễ 2 phút** dù bảng đã có dòng ở 09:12.

### Bài 3 — Phân vùng lịch sử

Partition `2026-11-01` đã được chốt đúng hạn, tất cả event ID của kỳ đều được manifest xác nhận, không có yêu cầu backfill mới. Tại 10/12, `MAX(event_time)` của partition đó cách hiện tại hơn một tháng.

**Hỏi:** Có nên `FAIL` vì `age_of_newest_event > 15 phút` không?

**Đáp án:** Không. Rule “có event mới trong 15 phút” không áp dụng cho partition lịch sử đã đóng. Kiểm trạng thái chốt kỳ/hạn publish/backfill theo chính sách riêng; không lấy tuổi sự kiện lịch sử so với đồng hồ hiện tại.

### Bài 4 — Tính coverage và mẫu số nhóm

Một lần đo có 12 nhóm cần xét: `PASS = 7`, `FAIL = 2`, `INSUFFICIENT_DATA = 2`, `NOT_APPLICABLE = 1`.

**Yêu cầu:** Tính `required_candidates`, `decision_coverage`, `pass_share_on_decided`, cận dưới/cận trên tỷ lệ vi phạm của tập ứng viên.

**Đáp án:**

```text
N = P + F + U = 7 + 2 + 2 = 11
D = P + F     = 7 + 2 = 9
decision_coverage = 9 / 11 ≈ 81.82%
pass_share_on_decided = 7 / 9 ≈ 77.78%
lower_confirmed_failure_share = 2 / 11 ≈ 18.18%
upper_possible_failure_share = (2 + 2) / 11 ≈ 36.36%
```

Theo chính sách **không dung sai**, tổng hợp run là `FAIL` vì có hai nhóm đã xác nhận vi phạm. Hai nhóm chưa đủ dữ liệu phải tiếp tục theo dõi và không được tính thành `PASS`.

### Bài 5 — Không có sự kiện là bình thường hay lỗi?

Ba nhóm đều có 0 event đã nhận:

1. Nguồn gửi manifest có **0 sự kiện kỳ vọng**, đã xác minh không có phát sinh.
2. Manifest có **100 sự kiện kỳ vọng**, nhưng hiện tại chưa tới deadline.
3. Manifest có **100 sự kiện kỳ vọng**, deadline đã qua và không có event nào.

**Đáp án:** (1) `NOT_APPLICABLE` với rule freshness **cấp event**, và theo dõi heartbeat riêng; (2) `INSUFFICIENT_DATA`/chờ đến hạn; (3) `FAIL` khi manifest đáng tin. Không thể cho cả ba trường hợp cùng `PASS` chỉ vì không thấy dòng dữ liệu.

### Bài 6 — Thực hành SQL/Java

1. Viết truy vấn tìm các nhóm **có trong manifest nhưng vắng hoàn toàn** trong bảng event, chỉ gắn `FAIL` khi đã qua deadline.
2. Thêm `tenant_id` vào khóa group; kiểm bằng constraint rằng metadata manifest không có **hai dòng cùng khóa trong run**.
3. Tạo một nguồn không có `reference_ready` dù đã đủ số event; xác minh SQL và Java đều trả `INSUFFICIENT_DATA` đối với freshness, và rule SLA telemetry riêng báo quá hạn.
4. Giả lập 100 delivery chứa 80 event ID vì 20 replay; chứng minh vì sao dùng `COUNT(*)` làm expected coverage có thể báo đạt giả.
5. Viết rule SLA publish từ `dq_expected_events` tới `dq_canonical_publications`, phân biệt trước và sau deadline, và kiểm event chưa có dòng đích.
6. Giả lập backfill một partition cũ lúc 10:00 hôm nay; xác minh `latest_ingest_at` thay đổi nhưng không tự cho rằng `event_time` đã mới.
7. Thêm test chênh lệch timestamp âm và timezone; ghi một `reason_code` thay vì tự ép độ trễ âm thành 0.

### Bài 7 — Đánh giá phát biểu

| Phát biểu | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “`MAX(ingested_at)` mới nghĩa là mọi nhóm đều cập nhật.” | **Sai** | Nó chỉ phản ánh ít nhất một dòng mới, có thể là replay. |
| “Phân vùng tháng trước không có event trong 5 phút là lỗi.” | **Sai** | Partition lịch sử đã chốt có kỳ vọng khác với partition đang mở. |
| “Watermark nguồn và timestamp publish cùng một ý nghĩa.” | **Sai** | Một cái là tiến độ bao phủ nguồn, một cái là sẵn sàng dữ liệu đích. |
| “Không có dòng mới luôn là `NOT_APPLICABLE`.” | **Sai** | Cần xác minh kỳ không có sự kiện và sự sống của nguồn. |
| “Nếu manifest kỳ vọng 50 ID, mới có 40 ID sau hạn thì có bằng chứng thiếu.” | **Đúng**, khi manifest đã xác minh | Nguồn kỳ vọng độc lập giúp phát hiện thiếu event. |
| “P95 latency của dòng đã publish chứng minh mọi event đến đúng hạn.” | **Sai** | Event chưa đến/chưa publish không thuộc tập quan sát đó. |
| “Replay nhiều lần có thể làm số delivery lớn hơn số event.” | **Đúng** | Cần khóa event/idempotency, không chỉ đếm dòng. |
| “Một bảng có thể tươi ở cấp tổng quan nhưng stale ở một nhóm quan trọng.” | **Đúng** | Phải đo theo group/partition và tổng hợp theo policy. |
| “Mất watermark có thể là lỗi quan sát, không nhất thiết dữ liệu nguồn trễ chắc chắn.” | **Đúng** | Tách rule telemetry và rule freshness cần evidence. |

## 15. Ghi nhớ

- **Độ mới phải có đối tượng và thời gian kỳ vọng cụ thể:** bảng, phân vùng, nhóm, loại sự kiện; `event_time`, `ingested_at`, `published_at` và `source_watermark` không thay thế nhau.
- **Bảng có dòng mới không chứng minh mọi partition/segment đều fresh.** Đo từ manifest các nhóm kỳ vọng và đối chiếu deadline, watermark, event ID; không chỉ dùng `MAX(timestamp)` của phần đã nhận.
- **Partition đang mở và lịch sử đã chốt** có chính sách khác nhau. Nhóm không có giao dịch có thể hợp lệ nhưng phải có bằng chứng `NO_EVENTS_CONFIRMED` hoặc heartbeat theo hợp đồng.
- Giữ riêng `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`, **execution status**, số nhóm chưa kết luận, độ bao phủ nguồn và SLA xuất bản. Không ép trường hợp chưa có bằng chứng thành đạt hoặc vi phạm chắc chắn.
- Kết hợp **data profiling, quy tắc và chỉ số PostgreSQL/Java, kiểm lệch thời gian, xử lý retry/backfill, giám sát watermark và pipeline**; tiếp tục kiểm đầy đủ, hợp lệ, chính xác, nhất quán và duy nhất cho cùng tập dữ liệu.
