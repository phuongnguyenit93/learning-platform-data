# Kiểm tra độ trễ, khoảng trống và thời điểm dữ liệu hoàn tất

> **Chương:** Nguồn dữ liệu  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt thời điểm phát sinh sự kiện và thời điểm dữ liệu đến hệ thống; nhận diện dữ liệu thiếu hoặc đến muộn; xác định khi nào một kỳ báo cáo đủ điều kiện công bố là hoàn tất.

## 1. Vấn đề kinh doanh: chỉ số giảm hay dữ liệu chưa về đủ?

Nhà quản lý nhìn thấy số đơn thành công ngày hôm qua thấp hơn những ngày trước và hỏi: **“Có phải doanh số đang giảm?”** Người phân tích chưa nên trả lời ngay. Số lượng quan sát trên dashboard có thể thấp vì hoạt động kinh doanh thực sự giảm, hoặc vì sự kiện đơn hàng **chưa đến đủ** tại thời điểm báo cáo.

Ba câu hỏi phải được trả lời trước khi kết luận:

1. **Độ trễ (latency):** mỗi sự kiện mất bao lâu từ lúc xảy ra đến lúc xuất hiện trong tập dữ liệu có thể phân tích?
2. **Khoảng trống (gap):** thiếu cả một ngày/phân vùng, một đoạn thời gian, một nhóm đối tượng hay một số bản ghi so với nguồn đáng tin cậy?
3. **Thời điểm hoàn tất (finalization):** thời điểm nào số liệu được phép xem là đã chốt; nếu có dữ liệu đến muộn sau đó thì xử lý phiên bản báo cáo thế nào?

Một kết quả phân tích tốt phải ghi **kỳ sự kiện** và **thời điểm quan sát dữ liệu**. Ví dụ, “Có 9 đơn thành công từ ngày 01 đến 05/11, **tính theo dữ liệu đã nhận đến 00:00 ngày 06/11**” khác với khẳng định “Cả kỳ chỉ có 9 đơn”.

## 2. Các mốc thời gian cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|:--|:--|:--|
| **`event_at` / event time** | Thời điểm nghiệp vụ thực sự xảy ra. | Khách tạo đơn thành công lúc 15:00 ngày 04/11. |
| **`source_updated_at`** | Thời điểm bản ghi nguồn được tạo/cập nhật lần cuối; có thể khác event time. | Nguồn sửa trạng thái đơn lúc 15:10. |
| **`ingested_at` / ingestion time** | Thời điểm bản ghi được pipeline nhận vào kho phân tích. | Sự kiện 04/11 chỉ đến kho lúc 09:00 ngày 06/11. |
| **`processed_at`** | Thời điểm phép biến đổi/ghi bảng kết quả hoàn tất. | Job tổng hợp hoàn tất lúc 09:05 ngày 06/11. |
| **`as_of` / data cutoff** | Mốc chặn dữ liệu có mặt tại thời điểm xuất báo cáo. | Snapshot lúc 00:00 ngày 06/11 không thấy dữ liệu nhận lúc 09:00. |
| **`business_date`** | Ngày kinh doanh suy ra từ event time theo múi giờ và quy tắc nghiệp vụ. | Sự kiện 15:00 ngày 04/11 thuộc ngày 04/11, dù tới kho 06/11. |
| **Watermark** | Mốc tiến độ event time được pipeline công bố theo quy tắc xử lý sự kiện muộn. | Hệ thống có thể tuyên bố đã xử lý phần lớn sự kiện đến hết một mốc; vẫn cần biết cam kết về bản ghi đến sau. |
| **Allowed lateness / grace period** | Khoảng chờ bổ sung sau khi kỳ sự kiện kết thúc trước khi cân nhắc chốt. | Chờ 48 giờ sau cuối kỳ để các bản ghi muộn có cơ hội đến. |

**Độ trễ nạp dữ liệu** của một sự kiện, nếu hai thời điểm đủ tin cậy, được tính:

```text
ingestion_latency = ingested_at - event_at
```

**Độ trễ công bố** có thể còn bao gồm thời gian xử lý, kiểm tra và phê duyệt báo cáo. Đừng nhầm “dữ liệu vừa được tải lên” với “tất cả dữ liệu của kỳ đã đến”. Một pipeline vẫn chạy đều có thể bỏ sót riêng một ngày, một khu vực hoặc một loại sự kiện.

### Mốc thời gian và múi giờ

Trong ví dụ dưới đây, mọi mốc đã được biểu diễn theo giờ Việt Nam (**UTC+07:00**, không đổi giờ theo mùa). Hệ thống thực nên lưu timestamp có múi giờ hoặc quy đổi về UTC nhất quán, rồi xác định `business_date` theo **múi giờ báo cáo**. Không lọc ngày bằng cách lấy giờ UTC rồi ngầm coi là ngày địa phương: sự kiện gần nửa đêm có thể rơi sang ngày khác.

## 3. Bộ dữ liệu minh họa: sự kiện đơn hàng đến muộn

Giả sử cửa hàng muốn theo dõi **số đơn thành công phát sinh trong năm ngày 01–05/11/2026**, tính theo **ngày phát sinh đơn**, không theo ngày dữ liệu được nạp.

Đây là **bộ dữ liệu giả định dành cho học tập**, gồm 10 đơn thành công, mỗi đơn được biểu diễn bằng một sự kiện duy nhất. `event_at` là thời điểm đơn thành công; `ingested_at` là lần đầu sự kiện xuất hiện trong kho phân tích.

| order_id | event_at (UTC+07) | ingested_at (UTC+07) | Độ trễ nạp |
|:--|:--|:--|--:|
| O01 | 01/11 09:00 | 01/11 09:02 | 2 phút |
| O02 | 01/11 16:00 | 01/11 16:05 | 5 phút |
| O03 | 02/11 08:00 | 02/11 08:01 | 1 phút |
| O04 | 02/11 18:00 | 04/11 08:00 | **38 giờ** |
| O05 | 03/11 10:00 | 03/11 10:01 | 1 phút |
| O06 | 03/11 17:00 | 03/11 17:02 | 2 phút |
| O07 | 04/11 11:00 | 04/11 11:03 | 3 phút |
| O08 | 04/11 15:00 | 06/11 09:00 | **42 giờ** |
| O09 | 05/11 09:30 | 05/11 09:31 | 1 phút |
| O10 | 05/11 16:00 | 05/11 16:02 | 2 phút |

Các ngày trong bảng đều thuộc **11/2026**. Sự kiện O08 xảy ra ngày **04/11** nhưng chỉ được nạp ngày **06/11**. Nó phải được tính về ngày 04/11 nếu KPI dựa trên thời điểm sự kiện.

**Giả định kiểm soát nguồn:** đến lúc đối soát cuối kỳ, hệ thống nghiệp vụ độc lập xác nhận số đơn thành công đúng của mỗi ngày là 2. Đó là **bằng chứng đối chiếu có sẵn trong bài**, không phải quy luật “mỗi ngày luôn phải có 2 đơn” để áp dụng cho dữ liệu thực.

### Snapshot tại 00:00 ngày 06/11

Đặt `as_of = 2026-11-06 00:00:00+07:00` và chỉ xét sự kiện có `ingested_at < as_of`. Lúc đó O08 **chưa có mặt** trong kho.

| Ngày sự kiện | Số đơn đã nhận đến cutoff | Số đơn nguồn được đối soát sau kỳ | Tỷ lệ đầy đủ theo đối soát |
|:--|--:|--:|--:|
| 01/11 | 2 | 2 | 100% |
| 02/11 | 2 | 2 | 100% |
| 03/11 | 2 | 2 | 100% |
| 04/11 | **1** | **2** | **50%** |
| 05/11 | 2 | 2 | 100% |
| **Toàn kỳ** | **9** | **10** | **90%** |

**Tính toán:** ngày 04/11 bị thiếu 1 đơn so với nguồn đối soát; số đơn cả kỳ quan sát tại cutoff là **9**, ít hơn số đúng **10**. Nếu báo cáo 9 như kết quả cuối cùng thì số lượng đã bị đánh giá thấp **10% so với tổng nguồn**. Không suy từ bảng rằng ngày 04/11 có nhu cầu giảm; nó chỉ đang thiếu dữ liệu ở thời điểm quan sát.

Khi O08 đến lúc **09:00 ngày 06/11**, số quan sát cho ngày 04/11 tăng từ **1 lên 2**, và tổng kỳ tăng từ **9 lên 10**. Vì vậy cần lưu mốc `as_of` và quản lý việc tính lại dữ liệu ngày cũ.

## 4. Kiểm tra độ trễ theo một cách có thể tái lập

Một báo cáo độ trễ nên tính trên **từng sự kiện**, từ hai timestamp xác định rõ. Trong ví dụ:

- **8/10** sự kiện được nhận trong vòng **24 giờ** kể từ lúc phát sinh; **2/10** sự kiện vượt 24 giờ (O04 và O08).
- **Độ trễ lớn nhất:** **42 giờ** (O08).
- **Trung vị độ trễ:** **2 phút**; dù trung vị rất nhỏ, phần đuôi của phân bố vẫn chứa các sự kiện muộn hàng chục giờ.

Chỉ báo cáo trung bình hoặc trung vị là chưa đủ để quyết định thời điểm chốt dữ liệu. Nên theo dõi **tỷ lệ đến muộn so với một ngưỡng**, các phân vị độ trễ khi có đủ quan sát, độ trễ lớn nhất và phân bố theo nguồn/khu vực/loại sự kiện. Với mẫu ít như bảng này, không nên suy rộng phân vị mẫu thành cam kết độ trễ cho tương lai.

### Phân biệt độ trễ và tính mới

**Data freshness** thường đo từ lúc cập nhật gần nhất đến hiện tại. Ví dụ, `now - MAX(ingested_at)` cho biết kho nhận dữ liệu mới gần đây hay không; **không bảo đảm** đủ sự kiện từ các ngày trước. Ngược lại, một nguồn phát sinh rất ít sự kiện có thể không có dữ liệu mới trong nhiều giờ nhưng vẫn hoàn toàn bình thường. Hãy ghép freshness với:

- lịch nạp dự kiến và tình trạng job;
- số bản ghi theo ngày sự kiện (không chỉ ngày nạp);
- tỷ lệ đầy đủ so với tổng nguồn hoặc bảng kiểm soát độc lập;
- danh sách bản ghi/batch đến muộn và cần xử lý lại.

Một đơn có `ingested_at < event_at` là tín hiệu cần kiểm tra múi giờ, đồng hồ nguồn, ý nghĩa của timestamp hoặc cập nhật ngược thời gian; không tự động thay bằng 0 để che lỗi.

## 5. Phát hiện khoảng trống: “không có dữ liệu” khác “giá trị bằng 0”

Một bảng tổng hợp ngày có thể **không xuất hiện dòng nào** cho một ngày. Điều này có ít nhất ba cách giải thích:

1. **Đúng là không có hoạt động:** hệ thống đã xác nhận đầy đủ và tổng sự kiện thật bằng 0.
2. **Phân vùng/batch không được tạo hoặc nạp:** cả ngày bị thiếu do lỗi pipeline.
3. **Dữ liệu chưa hoàn tất:** bản ghi có thể đến muộn, hoặc còn đợi xử lý trạng thái.

Không được tự động dùng `COALESCE(count, 0)` để gọi một ngày vắng bản ghi là “không có đơn” trước khi kiểm tra trạng thái nạp. Hãy tạo **lịch kỳ vọng** gồm mọi ngày của khoảng báo cáo, sau đó ghép bảng số lượng theo ngày lên lịch. Một ngày chưa có dòng vẫn được hiển thị dưới trạng thái **thiếu/chưa xác minh**, không biến mất khỏi biểu đồ.

### Phân loại khoảng trống cần kiểm tra

| Dạng khoảng trống | Tín hiệu | Kiểm tra bổ sung |
|:--|:--|:--|
| **Thiếu toàn bộ phân vùng ngày** | Ngày có trong lịch nhưng không có partition/file tương ứng. | Lịch chạy job, manifest, trạng thái tải và watermark. |
| **Thiếu một phần ngày** | Chỉ một số giờ/khu vực/loại sự kiện giảm bất thường. | Phân nhóm theo nguồn, cửa hàng, giờ, kiểu sự kiện và so với hệ thống nghiệp vụ. |
| **Thiếu khóa/bản ghi** | Tổng bản ghi không khớp số lượng nguồn hoặc có lỗ hổng chuỗi ID. | Đối chiếu mã định danh/kiểm soát batch; ID có thể không liên tục một cách hợp lệ. |
| **Thiếu vì lọc sai** | Có sự kiện ở nguồn, nhưng không xuất hiện sau biến đổi. | Quy tắc trạng thái, thời điểm event, múi giờ, phép JOIN và điều kiện WHERE. |
| **Dữ liệu đến muộn** | Số liệu ngày cũ tăng khi chạy lại. | So sánh snapshot theo `as_of` và thống kê độ trễ. |
| **Vắng hoạt động thực sự** | Nguồn xác nhận số sự kiện bằng 0 và kỳ đã chốt. | Ghi rõ `confirmed_zero` hoặc trạng thái tương đương. |

Một số nguồn không có lịch nạp mỗi ngày (ví dụ dữ liệu hàng tuần hoặc theo sự kiện). Khi đó **lịch kỳ vọng phải theo hợp đồng dữ liệu thực tế**; không đánh dấu ngày không phát sinh sự kiện là lỗi chỉ vì một mô hình mẫu thường có dữ liệu mỗi ngày.

## 6. Khi nào có thể coi dữ liệu đã hoàn tất?

“Hoàn tất” là **trạng thái có quy tắc và bằng chứng**, không đơn thuần là qua một số giờ. Một chính sách chốt dữ liệu nên nêu:

- **Đơn vị chốt:** ngày sự kiện, tuần hay tháng; thuộc múi giờ nào.
- **Grace period:** đợi bao lâu sau **cuối khoảng sự kiện**. Trong ví dụ, chọn **48 giờ** như một *quy tắc minh họa*, không phải SLA chung cho mọi tổ chức.
- **Điều kiện kỹ thuật:** các batch/phân vùng trong phạm vi đã chạy thành công, watermark phù hợp, không còn xử lý lại đang mở.
- **Điều kiện nghiệp vụ:** KPI, trạng thái và khóa được xác thực; số lượng đối chiếu với nguồn nằm trong ngưỡng chấp nhận; các ngoại lệ đã được xử lý hoặc chấp thuận rõ ràng.
- **Quy trình điều chỉnh sau chốt:** late event, backfill và sửa dữ liệu được gắn phiên bản, lưu lý do và phát hành lại nếu thay đổi quyết định kinh doanh.

Với quy ước **kỳ tính theo khoảng nửa mở** `[start, end)`, một kỳ kết thúc tại `end` chỉ **đủ điều kiện xem xét chốt** khi `as_of >= end + 48 giờ`, đồng thời các bước kiểm tra đều đạt. Đợi 48 giờ **không tự chứng minh** không còn dữ liệu đến muộn hơn.

**Áp vào ví dụ:**

| Đối tượng báo cáo | Cuối khoảng event time (`end`, UTC+07) | Đủ thời gian chờ 48 giờ lúc | Ghi chú |
|:--|:--|:--|:--|
| Ngày 02/11 | 03/11 00:00 | 05/11 00:00 | O04 đến 04/11 08:00, trước mốc xem xét chốt. |
| Ngày 04/11 | 05/11 00:00 | 07/11 00:00 | O08 đến 06/11 09:00, trước mốc xem xét chốt. |
| **Toàn kỳ 01–05/11** | **06/11 00:00** | **08/11 00:00** | Chỉ chốt nếu kiểm tra dữ liệu nguồn và job đều đạt. |

Theo đó, snapshot **06/11 00:00** là **sơ bộ**. Tại **08/11 00:00**, kỳ 01–05/11 có thể được đánh dấu **hoàn tất** nếu số liệu 10 đơn đã được đối soát với nguồn và không còn ngoại lệ đang mở. Việc tất cả 10 đơn đã đến kho từ 06/11 09:00 không tự làm báo cáo “hoàn tất” trước khi đạt chính sách chốt.

Một cách thể hiện trạng thái rõ ràng:

| Trạng thái | Ý nghĩa sử dụng |
|:--|:--|
| `PROVISIONAL` | Kỳ đang nhận dữ liệu hoặc chưa hết thời gian chờ; số liệu có thể thay đổi. |
| `READY_FOR_RECONCILIATION` | Đã qua thời gian chờ; đang/đợi đối soát nguồn và kiểm tra batch. |
| `FINAL` | Đã vượt qua các điều kiện chốt đã công bố, có mốc phiên bản và người/hệ thống phê duyệt. |
| `REVISED` | Có backfill hoặc sửa số sau khi chốt; phải lưu lịch sử thay đổi và lý do. |

Watermark có thể hỗ trợ xác định tiến độ xử lý event time, nhưng một watermark đi qua cuối kỳ **không thay thế** việc kiểm tra khoảng trống, độ phủ nguồn hay xử lý dữ liệu quá hạn theo chính sách.

## 7. Tự kiểm tra bằng Python

Mã sau sử dụng thư viện chuẩn Python và **chính 10 sự kiện trong bảng minh họa**. Các timestamp chứa offset `+07:00` nên phép so sánh là nhất quán. Chương trình tạo snapshot theo `ingested_at` nhưng gán đơn về ngày `event_at`, rồi đối soát với số đơn nguồn đã được xác nhận sau kỳ.

```python
from collections import Counter
from datetime import datetime, timedelta

# order_id, event_at, ingested_at; tất cả ở UTC+07:00
raw = [
    ("O01", "2026-11-01T09:00:00+07:00", "2026-11-01T09:02:00+07:00"),
    ("O02", "2026-11-01T16:00:00+07:00", "2026-11-01T16:05:00+07:00"),
    ("O03", "2026-11-02T08:00:00+07:00", "2026-11-02T08:01:00+07:00"),
    ("O04", "2026-11-02T18:00:00+07:00", "2026-11-04T08:00:00+07:00"),
    ("O05", "2026-11-03T10:00:00+07:00", "2026-11-03T10:01:00+07:00"),
    ("O06", "2026-11-03T17:00:00+07:00", "2026-11-03T17:02:00+07:00"),
    ("O07", "2026-11-04T11:00:00+07:00", "2026-11-04T11:03:00+07:00"),
    ("O08", "2026-11-04T15:00:00+07:00", "2026-11-06T09:00:00+07:00"),
    ("O09", "2026-11-05T09:30:00+07:00", "2026-11-05T09:31:00+07:00"),
    ("O10", "2026-11-05T16:00:00+07:00", "2026-11-05T16:02:00+07:00"),
]

events = [
    (order_id, datetime.fromisoformat(event_at),
     datetime.fromisoformat(ingested_at))
    for order_id, event_at, ingested_at in raw
]

# Đây là số liệu kiểm soát từ nguồn, chỉ dùng sau khi đối soát.
source_audit = {
    "2026-11-01": 2, "2026-11-02": 2, "2026-11-03": 2,
    "2026-11-04": 2, "2026-11-05": 2,
}

def snapshot_counts(as_of):
    eligible = [row for row in events if row[2] < as_of]
    # Ví dụ giả định mỗi order_id xuất hiện đúng một lần.
    assert len({row[0] for row in eligible}) == len(eligible)
    return Counter(row[1].date().isoformat() for row in eligible)

early = snapshot_counts(datetime.fromisoformat("2026-11-06T00:00:00+07:00"))
final = snapshot_counts(datetime.fromisoformat("2026-11-08T00:00:00+07:00"))

for day, expected in source_audit.items():
    print(day, early.get(day, 0), final.get(day, 0), expected)
    assert final.get(day, 0) == expected

print("Tổng tại cutoff đầu:", sum(early.values()))  # 9
print("Tổng sau đối soát:", sum(final.values()))     # 10

delays = [ingested - occurred for _, occurred, ingested in events]
assert all(delay >= timedelta(0) for delay in delays)
print("Số sự kiện trễ >24 giờ:", sum(d > timedelta(hours=24) for d in delays))
# 2 sự kiện: O04 (38 giờ), O08 (42 giờ)
print("Độ trễ lớn nhất:", max(delays))  # 1 day, 18:00:00 = 42 giờ
```

**Giới hạn của đoạn mã:** bộ dữ liệu cố ý có đủ 10 sự kiện trong danh sách `raw` để minh họa hai thời điểm `as_of`. Trong thực tế, bản ghi chưa được nạp **không thể biết trước** từ chính bảng đích; muốn kết luận “thiếu 1 đơn” phải có bằng chứng độc lập như số lượng nguồn, manifest, log giao nhận hoặc đối soát ID. Ngoài ra, nếu một đơn sinh nhiều sự kiện cập nhật, phải xác định grain và chọn phiên bản/deduplicate trước khi đếm.

## 8. Bộ tiêu chí giám sát và ứng phó

| Kiểm tra | Câu hỏi/đại lượng | Hành động nếu không đạt |
|:--|:--|:--|
| **Tính đúng hạn** | Bao nhiêu phần trăm sự kiện được nạp trong 1h, 24h, 48h? Đuôi độ trễ theo nguồn nào? | Truy vết hàng đợi, batch lỗi, kết nối nguồn và sự kiện bị phát lại. |
| **Tính đầy đủ** | Số bản ghi/khóa duy nhất có khớp nguồn theo ngày, nhóm, trạng thái? | Đối soát và nạp bù trước khi chốt, ghi tỷ lệ thiếu. |
| **Liên tục thời gian** | Có ngày/giờ/batch kỳ vọng nào không xuất hiện? | So lịch kỳ vọng với manifest, kiểm tra zero thực sự hay missing. |
| **Tính nhất quán** | Có timestamp âm, sự kiện trùng, lệch múi giờ, bản ghi cập nhật ngược? | Chuẩn hóa timestamp, khóa, quy tắc cập nhật và chạy lại chỉ số. |
| **Độ sẵn sàng của kỳ** | Đã qua grace period, batch thành công và đối soát đạt chưa? | Giữ `PROVISIONAL`; công bố độ phủ và ngày dự kiến chốt. |
| **Thay đổi sau chốt** | Có bản ghi đến sau `FINAL` hoặc sửa ngược kỳ không? | Mở quy trình `REVISED`, cập nhật phiên bản dashboard và lịch sử thay đổi. |

Trong một dự án thật, nên định nghĩa ngưỡng cảnh báo và mức chấp nhận theo chi phí sai lệch của KPI. Ví dụ, một dashboard hoạt động thời gian thực có thể chấp nhận bản ghi thiếu trong phút đầu nhưng phải gắn nhãn sơ bộ; báo cáo quyết toán cuối kỳ có thể yêu cầu đối soát khớp tuyệt đối một số chỉ tiêu. **Không áp một SLA tùy ý cho mọi nguồn**.

### Khi người quản lý cần số ngay trước khi chốt

Nếu phải báo cáo trước thời điểm `FINAL`, hãy cung cấp **số quan sát được**, `as_of`, mức độ đầy đủ đã kiểm chứng và dấu hiệu dữ liệu có thể đến muộn. Không tự bù số bằng cách giả định các ngày giống nhau. Mọi ước lượng hoàn thiện số liệu dựa trên mô hình cần được gắn nhãn **ước lượng**, trình bày phương pháp và độ bất định riêng với số đo thực tế.

Ví dụ cách viết phù hợp: “Từ 01–05/11/2026 có **9 đơn thành công đã được nạp tính đến 00:00 ngày 06/11**, trạng thái **sơ bộ**. Đối soát nguồn sau kỳ ghi nhận **10 đơn**; bản ghi O08 đến muộn ngày 06/11. Báo cáo được chốt theo chính sách 48 giờ sau cuối kỳ và kiểm tra đối soát.”

## 9. Bài tập thực hành và tự đối chiếu

**Tình huống độc lập** với bảng 10 đơn ở trên:

Nguồn nghiệp vụ xác nhận có **3 đơn thành công ngày 01/12/2026** và **2 đơn ngày 02/12/2026**. Snapshot kho lúc **00:00 ngày 03/12/2026** đã nhận 3 đơn của ngày 01/12 và chỉ 1 đơn của ngày 02/12. Đơn còn lại của ngày 02/12 đến kho lúc **07:00 ngày 04/12/2026**. Các mốc dùng giờ Việt Nam; giả sử nguồn đối soát chính xác, không trùng bản ghi, không còn sự kiện khác đang chờ, các batch đã chạy thành công và chính sách chốt là **48 giờ sau cuối ngày sự kiện**, cộng với điều kiện đối soát.

Hãy trả lời:

1. Snapshot 03/12 00:00 đã nhận bao nhiêu đơn và tỷ lệ đầy đủ cả hai ngày là bao nhiêu?
2. Ngày nào thiếu dữ liệu? Tỷ lệ đầy đủ của ngày đó tại cutoff là bao nhiêu?
3. Sớm nhất lúc nào có thể **xem xét chốt** riêng ngày 01/12 và ngày 02/12 theo chính sách trên?
4. Sau khi đơn đến muộn, có nên chuyển ngay báo cáo ngày 02/12 thành `FINAL` lúc 07:00 ngày 04/12 không? Vì sao?

### Đáp án tự đối chiếu

1. Đã nhận `3 + 1 = 4` trong tổng nguồn `3 + 2 = 5` đơn, nên tỷ lệ đầy đủ cả hai ngày tại cutoff là **4/5 = 80%**.
2. Ngày **02/12** thiếu 1 đơn, mới nhận **1/2 = 50%**; ngày 01/12 đủ **3/3 = 100%** theo nguồn đối soát.
3. Cuối ngày 01/12 là **02/12 00:00**, cộng 48 giờ thành **04/12 00:00**. Cuối ngày 02/12 là **03/12 00:00**, cộng 48 giờ thành **05/12 00:00**. Đây là **mốc đủ thời gian chờ**, không tự động xác nhận các điều kiện chất lượng khác.
4. **Chưa.** Dù đơn còn thiếu đã đến lúc 04/12 07:00 và dữ liệu được đối soát, ngày 02/12 chưa hết thời gian chờ 48 giờ; sớm nhất có thể xem xét `FINAL` lúc **05/12 00:00**, nếu các điều kiện chốt vẫn đạt.

## 10. Ghi nhớ

**Event time** quyết định sự kiện thuộc kỳ kinh doanh nào; **ingestion time** quyết định dữ liệu đã có mặt tại snapshot nào; **as-of** giúp tái hiện một báo cáo tại một thời điểm xác định. Độ trễ phải được đo, khoảng trống phải được đối soát với nguồn/lịch kỳ vọng và trạng thái “hoàn tất” phải có điều kiện kiểm chứng. Đó là cách tránh nhầm **dữ liệu đến chậm** với **biến động kinh doanh thật**, giúp các bước khám phá, kiểm định, phân khúc và dự báo của DATA_ANALYTICS có nền tảng đáng tin cậy.
