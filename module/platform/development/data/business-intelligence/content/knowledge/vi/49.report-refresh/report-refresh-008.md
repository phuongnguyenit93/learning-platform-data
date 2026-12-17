# Hiển thị thời điểm dữ liệu mới nhất và cảnh báo dữ liệu quá hạn

## Mục tiêu bài học

Người xem báo cáo cần biết số liệu đang phản ánh dữ liệu đến thời điểm nào và có còn nằm trong cam kết cập nhật hay không. Một dashboard có thể vừa được mở lúc 09:00 nhưng dữ liệu bên dưới chỉ được nạp đến 06:00. Nếu chỉ hiển thị thời gian mở báo cáo hoặc thời gian refresh gần nhất của giao diện, người dùng có thể hiểu nhầm rằng dữ liệu đã mới.

Để hiển thị độ mới đáng tin cậy, cần có metadata về phạm vi dữ liệu đã hoàn tất, thời điểm batch nạp thành công, trạng thái lần chạy gần nhất và ngưỡng freshness được thống nhất. Dashboard cần phân biệt dữ liệu mới, sắp quá hạn, quá hạn, đang chạy, lần chạy thất bại và không xác định được thời điểm dữ liệu.

Bài học này hướng dẫn **hiển thị thời điểm dữ liệu mới nhất và cảnh báo dữ liệu quá hạn**. Bạn sẽ thiết kế metadata freshness, phân biệt event time với load time và data-as-of watermark, tính tuổi dữ liệu, xây dựng trạng thái cảnh báo, hiển thị timestamp có múi giờ, xử lý refresh lỗi hoặc dữ liệu đến muộn và kiểm tra cách trình bày trong Power BI, Tableau, Looker, Looker Studio và Excel.

Sau bài học, bạn có thể:

- Phân biệt thời điểm sự kiện, watermark dữ liệu, batch hoàn tất, model refresh và dashboard query.
- Xác định timestamp nào có ý nghĩa đối với người xem báo cáo.
- Thiết kế bảng metadata freshness cho từng dataset hoặc pipeline.
- Tính tuổi dữ liệu và phân loại Fresh, Aging, Stale, Unknown.
- Hiển thị riêng trạng thái pipeline và trạng thái freshness.
- Xử lý batch thất bại nhưng dữ liệu thành công gần nhất vẫn còn dùng được.
- Phân biệt dữ liệu mới nhất với thời điểm giao diện vừa được tải.
- Chuẩn hóa UTC, timezone báo cáo và định dạng timestamp.
- Hiển thị cảnh báo rõ ràng, có ngưỡng và owner xử lý.
- Xây dựng measure hoặc field phục vụ thẻ freshness trong công cụ BI.
- Kiểm tra freshness với dữ liệu rỗng, batch đến muộn, timestamp tương lai và refresh một phần.
- Thiết kế SLA và quy trình xác nhận cảnh báo trước khi phát hành dashboard.

Bài thuộc chương **Cập nhật báo cáo** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Dashboard Sales Operations được mở lúc 09:10 ICT. Batch warehouse gần nhất hoàn tất lúc 08:05, nhưng dữ liệu nguồn chỉ được xác nhận đầy đủ đến 07:55. SLA yêu cầu dữ liệu không quá 90 phút; ngưỡng cảnh báo sớm là 60 phút. Người xem cần thấy “Dữ liệu đến 07:55”, tuổi dữ liệu, trạng thái pipeline và cảnh báo nếu quá ngưỡng.

## 1. Phân biệt các mốc thời gian

### 1.1. Event time

Event time là thời điểm sự kiện nghiệp vụ xảy ra trong hệ thống nguồn, ví dụ thời điểm đơn hàng được tạo hoặc thanh toán hoàn tất. Event time hữu ích để phân tích nghiệp vụ, nhưng không cho biết warehouse đã nhận đủ dữ liệu đến thời điểm đó hay chưa.

Ví dụ: đơn hàng phát sinh lúc 07:50 nhưng đến warehouse lúc 08:20. Event time là 07:50; load time là 08:20.

### 1.2. Ingestion/load time

Load time là thời điểm bản ghi hoặc batch được nạp vào warehouse. Nó cho biết dữ liệu đã đến tầng lưu trữ phân tích lúc nào.

Load time không nhất thiết chứng minh toàn bộ dữ liệu của khoảng thời gian đó đã đầy đủ. Pipeline có thể nạp một phần rồi mới hoàn tất các bước cập nhật trạng thái, refund hoặc đối soát.

### 1.3. Data-as-of time / source watermark

Data-as-of time (mốc dữ liệu được bao phủ) thể hiện dữ liệu đã được xác nhận đầy đủ đến thời điểm nào theo hợp đồng của nguồn. Đây thường là timestamp quan trọng nhất để hiển thị cho người dùng.

Không mặc định dùng MAX(event_time) làm watermark. Nếu một giờ không có giao dịch, timestamp event lớn nhất vẫn cũ dù pipeline đã chạy thành công. Ngược lại, một sự kiện đến muộn có event_time mới hơn nhưng batch có thể chưa hoàn tất.

Watermark cần thể hiện **phạm vi dữ liệu đã hoàn tất**, không chỉ là timestamp lớn nhất tình cờ xuất hiện trong bảng.

### 1.4. Batch completion time

Batch completion time là thời điểm pipeline hoàn tất thành công một lần nạp. Nó phản ánh hoạt động ETL/ELT, không nhất thiết trùng với data-as-of time.

Ví dụ batch hoàn tất lúc 08:05 và xác nhận dữ liệu đầy đủ đến 07:55. Dashboard nên hiển thị cả hai mốc nếu người dùng cần biết độ trễ ingest.

### 1.5. Model refresh và dashboard query time

Model refresh time có thể là thời điểm semantic model, extract hoặc PDT được cập nhật. Dashboard query time là thời điểm truy vấn phục vụ lần hiển thị được thực thi.

Hai mốc này không chứng minh nguồn đã bao phủ đến thời gian nào. Dashboard vừa query lúc 09:10 vẫn có thể đọc dữ liệu có watermark 07:55.

### 1.6. Bảng phân biệt

| Mốc | Câu hỏi được trả lời | Có nên dùng làm “Dữ liệu đến”? |
|---|---|---|
| Event time | Giao dịch xảy ra lúc nào? | Không, trừ khi định nghĩa KPI dựa đúng vào event time |
| Load time | Bản ghi/batch được nạp lúc nào? | Chỉ khi nhãn nói rõ “Nạp lúc” |
| Data-as-of / watermark | Dữ liệu đã hoàn tất đến lúc nào? | Có, nếu watermark đáng tin cậy |
| Batch completion | Pipeline hoàn tất lúc nào? | Không thay thế watermark |
| Model refresh | Model/extract/PDT được làm mới lúc nào? | Chỉ hiển thị dưới nhãn riêng |
| Dashboard query time | Báo cáo truy vấn lúc nào? | Không, đây không phải freshness của nguồn |

## 2. Thiết kế metadata freshness

### 2.1. Vì sao cần bảng metadata riêng?

Nếu chỉ tính timestamp lớn nhất từ bảng giao dịch, dashboard có thể không biết pipeline có chạy thành công không, batch gần nhất có hoàn tất toàn bộ bước không, dữ liệu được xác nhận đến mốc nào, lần chạy mới nhất thất bại nhưng dữ liệu cũ còn sử dụng được không, hoặc dataset nào đang có SLA 30 phút, 1 giờ hay 1 ngày.

Bảng metadata freshness giúp dashboard hiển thị cùng một quy tắc cho nhiều nguồn.

### 2.2. Cấu trúc đề xuất

Mỗi dòng đại diện cho trạng thái freshness hiện tại của một dataset hoặc pipeline:

| Trường | Ý nghĩa |
|---|---|
| dataset_key | Mã định danh dataset |
| latest_run_id | ID lần chạy gần nhất |
| latest_run_status | SUCCESS, RUNNING, FAILED hoặc trạng thái được chuẩn hóa |
| latest_run_started_at_utc | Thời điểm lần chạy gần nhất bắt đầu |
| latest_run_completed_at_utc | Thời điểm lần chạy gần nhất kết thúc nếu có |
| last_successful_batch_id | Batch thành công gần nhất |
| last_successful_batch_completed_at_utc | Thời điểm batch thành công gần nhất hoàn tất |
| data_as_of_utc | Watermark dữ liệu đã được xác nhận đầy đủ |
| source_event_max_utc | Event time lớn nhất quan sát được, nếu cần đối chiếu |
| rows_loaded | Số dòng được nạp trong batch thành công |
| warn_after_minutes | Ngưỡng cảnh báo sớm |
| stale_after_minutes | Ngưỡng quá hạn |
| owner | Nhóm hoặc người xử lý |
| updated_at_utc | Thời điểm metadata được cập nhật |

Không nhất thiết phải lưu tất cả trường trong một bảng nếu hệ thống đã có run history và control table. Có thể tạo view freshness tổng hợp từ các bảng vận hành hiện có.

### 2.3. Tách trạng thái pipeline và freshness

Hai trạng thái này cần được theo dõi riêng:

- **Pipeline status:** lần chạy gần nhất đang chạy, thành công, thất bại hay chưa xác định.
- **Freshness status:** dữ liệu đang mới, sắp quá hạn, quá hạn hay không có watermark.

Ví dụ: lần chạy mới nhất thất bại lúc 09:00 nhưng batch thành công gần nhất có watermark 08:30. Lúc 09:10, dữ liệu có thể vẫn trong SLA 90 phút, nhưng pipeline cần hiển thị cảnh báo lần chạy mới thất bại.

Nếu gộp hai khái niệm thành một nhãn “Fresh”, người xem có thể bỏ qua sự cố pipeline. Nếu gộp thành “Stale” ngay khi một lần chạy thất bại, hệ thống có thể cảnh báo sai khi dữ liệu thành công gần nhất vẫn còn trong SLA.

### 2.4. Ví dụ metadata

| Dataset | Latest run | Last success | Data as of | Warn | Stale |
|---|---|---|---|---:|---:|
| sales | FAILED 09:00 | 08:05 | 07:55 | 60 phút | 90 phút |
| inventory | SUCCESS 09:00 | 09:00 | 08:58 | 30 phút | 60 phút |
| targets | SUCCESS 06:00 | 06:00 | 06:00 | 12 giờ | 24 giờ |

Các ngưỡng trong bảng chỉ là ví dụ. Mỗi dataset phải có SLA phù hợp với tần suất nguồn và quyết định kinh doanh.

## 3. Tính tuổi dữ liệu và trạng thái freshness

### 3.1. Freshness age

Tuổi dữ liệu được tính từ thời điểm hiện tại trừ data-as-of watermark:

[
AgeMinutes = CurrentTimeUTC - DataAsOfUTC
]

Ví dụ:

- Current time: 09:10 ICT.
- Data as of: 07:55 ICT.
- Age: 75 phút.

Nếu ngưỡng cảnh báo là 60 phút và ngưỡng quá hạn là 90 phút, dataset đang ở trạng thái Aging.

### 3.2. Quy tắc trạng thái

| Trạng thái | Điều kiện | Cách trình bày |
|---|---|---|
| FRESH | Age nhỏ hơn hoặc bằng warn threshold | Dữ liệu đang trong SLA |
| AGING | Age lớn hơn warn threshold nhưng chưa vượt stale threshold | Sắp quá hạn, cần theo dõi |
| STALE | Age lớn hơn stale threshold | Dữ liệu quá hạn |
| UNKNOWN | Không có watermark hợp lệ | Không xác định được độ mới |
| CHECK_CLOCK | Watermark nằm trong tương lai ngoài sai số cho phép | Kiểm tra timezone/clock |
| PARTIAL | Batch chỉ hoàn tất một phần theo hợp đồng dữ liệu | Không coi là dữ liệu hoàn chỉnh |
| CONFIG_ERROR | Ngưỡng cảnh báo thiếu, âm hoặc stale không lớn hơn warn | Sửa metadata SLA trước khi công bố trạng thái |

Pipeline status nên hiển thị riêng, ví dụ RUNNING, FAILED, SUCCESS. Như vậy dashboard có thể vừa nói “Dữ liệu vẫn trong SLA” vừa cảnh báo “Lần chạy gần nhất thất bại”.

### 3.3. Xử lý ranh giới ngưỡng

Nếu warn threshold = 60 và stale threshold = 90:

- Age = 60: FRESH.
- Age = 61: AGING.
- Age = 90: AGING.
- Age = 91: STALE.

Dùng cùng quy ước lớn hơn (>) hoặc lớn hơn/bằng (>=) trong warehouse, BI measure và tài liệu SLA. Không để mỗi dashboard tự diễn giải ngưỡng khác nhau.

### 3.4. Dữ liệu tương lai

Nếu data_as_of_utc lớn hơn thời điểm hiện tại, tuổi dữ liệu sẽ âm. Không hiển thị “-15 phút” như thể dữ liệu mới hơn bình thường.

Gắn trạng thái CHECK_CLOCK và kiểm tra múi giờ, đồng hồ máy chủ, timestamp bị gán nhầm event time thành UTC, giá trị watermark được tạo từ batch tương lai hoặc sai lệch đồng hồ giữa nguồn và warehouse.

## 4. Tạo freshness view bằng SQL

### 4.1. Ví dụ bảng trạng thái

Giả sử warehouse có bảng ops.dataset_freshness_state với một dòng hiện tại cho mỗi dataset. Bảng đã lưu data_as_of_utc, trạng thái lần chạy mới nhất và các ngưỡng.

Có thể tạo view để tính tuổi và trạng thái:

~~~sql
SELECT
  dataset_key,
  latest_run_id,
  latest_run_status,
  last_successful_batch_completed_at_utc,
  data_as_of_utc,
  warn_after_minutes,
  stale_after_minutes,
  owner,
  TIMESTAMP_DIFF(
    CURRENT_TIMESTAMP(),
    data_as_of_utc,
    MINUTE
  ) AS age_minutes,
  CASE
    WHEN data_as_of_utc IS NULL THEN 'UNKNOWN'
    WHEN warn_after_minutes IS NULL
      OR stale_after_minutes IS NULL
      OR warn_after_minutes < 0
      OR stale_after_minutes <= warn_after_minutes
      THEN 'CONFIG_ERROR'
    WHEN TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), data_as_of_utc, MINUTE) < 0
      THEN 'CHECK_CLOCK'
    WHEN TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), data_as_of_utc, MINUTE)
         > stale_after_minutes
      THEN 'STALE'
    WHEN TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), data_as_of_utc, MINUTE)
         > warn_after_minutes
      THEN 'AGING'
    ELSE 'FRESH'
  END AS freshness_status
FROM ops.dataset_freshness_state;
~~~

Ví dụ dùng cú pháp BigQuery Standard SQL. Với database khác, thay hàm timestamp difference theo dialect.

### 4.2. Kiểm tra tính duy nhất

Nếu bảng metadata có nhiều dòng lịch sử, không nối tất cả lịch sử trực tiếp vào fact. Hãy chọn một snapshot hiện tại hoặc lấy lần chạy mới nhất theo dataset bằng ROW_NUMBER.

Ví dụ:

~~~sql
SELECT *
FROM ops.dataset_freshness_history
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY dataset_key
  ORDER BY updated_at_utc DESC
) = 1;
~~~

Nếu dùng lịch sử run để tìm lần thành công gần nhất, phải giữ cả trạng thái lần chạy mới nhất và thời điểm thành công gần nhất. Không lọc status = 'SUCCESS' trước rồi coi đó là trạng thái pipeline hiện tại; cách đó sẽ che lần chạy FAILED mới nhất.

### 4.3. Kiểm tra metadata

Các test nên xác nhận:

- Mỗi dataset_key chỉ có một snapshot hiện tại.
- data_as_of_utc không NULL với dataset đã được công bố.
- stale_after_minutes lớn hơn warn_after_minutes.
- last_successful_batch_completed_at_utc không trước batch ID tương ứng.
- latest_run_status thuộc danh sách trạng thái hợp lệ.
- owner có giá trị để định tuyến cảnh báo.
- Metadata được cập nhật ngay cả khi batch thất bại.

### 4.4. Khi nguồn không có giao dịch mới

Nếu không có giao dịch mới trong một khoảng thời gian, timestamp lớn nhất của event không thay đổi. Điều đó không đồng nghĩa pipeline ngừng hoạt động.

Dùng watermark hoặc completed-through timestamp do pipeline xác nhận. Với nguồn sự kiện thưa, có thể dùng mốc cửa sổ đã kiểm tra hoàn tất, ví dụ “đã đối soát toàn bộ giao dịch đến 09:00”, kể cả khi không có event mới trong cửa sổ đó.

## 5. Hiển thị freshness trong dashboard

### 5.1. Thông tin tối thiểu

Một vùng freshness nên hiển thị:

1. Tên dataset hoặc phạm vi dữ liệu.
2. Nhãn “Dữ liệu đến”.
3. Timestamp và timezone.
4. Tuổi dữ liệu.
5. Trạng thái freshness.
6. Trạng thái pipeline gần nhất.
7. Owner hoặc hướng xử lý khi quá hạn.

Ví dụ:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Dataset | Sales |
| Dữ liệu đến | 07:55 ICT, 15/12/2026 |
| Batch thành công | 08:05 ICT |
| Tuổi dữ liệu | 75 phút |
| Freshness | AGING |
| Lần chạy gần nhất | FAILED lúc 09:00 ICT |
| Owner | Data Operations |

### 5.2. Viết nhãn rõ nghĩa

Nên dùng:

- “Dữ liệu bán hàng được xác nhận đến 07:55 ICT”.
- “Batch thành công gần nhất: 08:05 ICT”.
- “Tuổi dữ liệu: 75 phút”.
- “Cảnh báo: dữ liệu sắp quá hạn”.
- “Lần chạy gần nhất thất bại; đang dùng batch thành công gần nhất”.

Tránh nhãn chung chung như “Last Updated”, “Refresh: 09:10”, “Real-time” hoặc “Data current”. Nếu 09:10 chỉ là lúc dashboard được mở, không gọi đó là thời điểm dữ liệu mới nhất.

### 5.3. Màu sắc và khả năng tiếp cận

Có thể dùng màu để nhấn trạng thái nhưng không dựa vào màu duy nhất:

- FRESH: biểu tượng check và nhãn “Đúng hạn”.
- AGING: biểu tượng cảnh báo và nhãn “Sắp quá hạn”.
- STALE: biểu tượng lỗi và nhãn “Dữ liệu quá hạn”.
- UNKNOWN: nhãn “Chưa xác định”.
- CHECK_CLOCK: nhãn “Kiểm tra timestamp”.

Dùng thêm chữ, biểu tượng và mô tả để người dùng không phải phân biệt trạng thái chỉ bằng màu. Đảm bảo độ tương phản và không dùng màu xanh để che trạng thái pipeline FAILED.

### 5.4. Phạm vi freshness

Một dashboard có thể kết hợp nhiều dataset có chu kỳ khác nhau. Ví dụ Sales cập nhật mỗi 30 phút, Targets cập nhật mỗi ngày và FX rates cập nhật mỗi giờ.

Không gắn một timestamp chung cho cả dashboard nếu các nguồn có mốc dữ liệu khác nhau. Có thể hiển thị freshness theo từng nhóm KPI hoặc xác định một report-ready rule yêu cầu tất cả nguồn quan trọng đạt ngưỡng.

## 6. Hiển thị bằng Power BI

### 6.1. Nạp bảng metadata

Nạp bảng freshness snapshot vào model. Có thể giữ bảng này tách biệt với fact giao dịch để metadata không bị nhân dòng khi join.

Nếu model có nhiều dataset, dùng dataset_key làm bộ lọc cho thẻ freshness. Với một report chỉ dùng Sales, có thể tạo measure cố định theo key Sales.

### 6.2. Measure lấy data-as-of time

Ví dụ DAX:

~~~dax
Sales Data As Of UTC =
CALCULATE(
    MAX('Data Freshness'[data_as_of_utc]),
    REMOVEFILTERS('Data Freshness'),
    'Data Freshness'[dataset_key] = "sales"
)
~~~

Measure lấy watermark của dataset Sales. Nó không dùng thời điểm hiện tại làm thời điểm dữ liệu mới nhất.

### 6.3. Measure tính tuổi dữ liệu

~~~dax
Sales Data Age Minutes =
VAR AsOfUtc = [Sales Data As Of UTC]
RETURN
    IF(
        ISBLANK(AsOfUtc),
        BLANK(),
        DATEDIFF(AsOfUtc, UTCNOW(), MINUTE)
    )
~~~

UTCNOW được dùng để so sánh hai timestamp UTC. Nếu hiển thị cho người dùng tại ICT, chuyển đổi timezone ở lớp trình bày hoặc tạo thêm trường local time trong warehouse theo quy ước rõ ràng.

### 6.4. Measure trạng thái freshness

~~~dax
Sales Freshness Status =
VAR AgeMinutes = [Sales Data Age Minutes]
VAR WarnMinutes =
    CALCULATE(
        MAX('Data Freshness'[warn_after_minutes]),
        REMOVEFILTERS('Data Freshness'),
        'Data Freshness'[dataset_key] = "sales"
    )
VAR StaleMinutes =
    CALCULATE(
        MAX('Data Freshness'[stale_after_minutes]),
        REMOVEFILTERS('Data Freshness'),
        'Data Freshness'[dataset_key] = "sales"
    )
RETURN
    SWITCH(
        TRUE(),
        ISBLANK(AgeMinutes), "UNKNOWN",
        ISBLANK(WarnMinutes) || ISBLANK(StaleMinutes) ||
            WarnMinutes < 0 || StaleMinutes <= WarnMinutes, "CONFIG_ERROR",
        AgeMinutes < 0, "CHECK_CLOCK",
        AgeMinutes > StaleMinutes, "STALE",
        AgeMinutes > WarnMinutes, "AGING",
        "FRESH"
    )
~~~

Nếu cần trạng thái pipeline, tạo measure riêng cho latest_run_status. Đừng đổi một lần chạy FAILED thành FRESH chỉ vì watermark thành công trước đó vẫn còn trong ngưỡng.

### 6.5. Thẻ và cảnh báo

Có thể dùng Card để hiển thị:

- Sales Data As Of UTC.
- Sales Data Age Minutes.
- Sales Freshness Status.
- Latest Run Status.

Dùng conditional formatting hoặc visual indicator để làm nổi bật AGING và STALE. Khi status là STALE, hiển thị thời điểm dữ liệu đến và owner xử lý.

Lưu ý: UTCNOW trong measure phản ánh thời điểm đánh giá measure; calculated column có thể chỉ cập nhật khi model refresh. Không dùng calculated column để giả lập đồng hồ chạy liên tục.

## 7. Hiển thị trong Tableau, Looker và Looker Studio

### 7.1. Tableau

Đưa freshness metadata thành một nguồn hoặc logical table có một dòng hiện tại cho mỗi dataset. Tạo KPI text hoặc worksheet riêng để hiển thị Data As Of, Last Successful Batch, Age Minutes, Freshness Status và Latest Run Status.

Có thể dùng calculated field cho trạng thái trình bày nếu metadata đã có timestamp và ngưỡng. Ví dụ logic:

~~~text
IF ISNULL([Data As Of UTC]) THEN "UNKNOWN"
ELSEIF DATEDIFF('minute', [Data As Of UTC], NOW()) > [Stale After Minutes] THEN "STALE"
ELSEIF DATEDIFF('minute', [Data As Of UTC], NOW()) > [Warn After Minutes] THEN "AGING"
ELSE "FRESH"
END
~~~

Nếu timestamp được lưu UTC, phải xác định cách Tableau connection và workbook diễn giải timezone. Tránh so timestamp UTC với NOW ở timezone khác mà không quy đổi.

### 7.2. Looker

Đưa metadata freshness vào view riêng, giữ grain một dòng mỗi dataset. Tạo dimension cho data-as-of và pipeline status, cùng measure tuổi dữ liệu hoặc trạng thái nếu phù hợp với semantic model.

Có thể dùng một Explore riêng cho freshness hoặc join vào dashboard ở grain an toàn. Không join snapshot freshness nhiều dòng vào fact transaction vì có thể nhân bản measure.

### 7.3. Looker Studio

Kết nối một view freshness đã tính sẵn age_minutes, freshness_status và các timestamp hiển thị. Dùng scorecard hoặc table nhỏ để hiển thị trạng thái.

Với BigQuery, có thể tạo view tính tuổi theo CURRENT_TIMESTAMP tại thời điểm query. Tuy nhiên kết quả vẫn chịu data freshness/cache của connector. Nếu cache chưa hết hạn, số tuổi hiển thị có thể chưa tăng ngay theo đồng hồ thực.

Không gọi đây là real-time nếu connector hoặc cache không bảo đảm cập nhật liên tục.

### 7.4. Excel và Power Query

Nạp freshness metadata vào một bảng riêng trong workbook. Có thể dùng PivotTable hoặc công thức để hiển thị data-as-of và status.

Nếu dùng Power Query để đọc metadata, timestamp thường cập nhật theo lần refresh query. NOW trong ô Excel phản ánh thời điểm tính toán của workbook, không phải thời điểm dữ liệu nguồn được nạp.

Tách nhãn “Nguồn dữ liệu đến” khỏi “Workbook được refresh” để tránh hiểu nhầm.

## 8. Cảnh báo dữ liệu quá hạn

### 8.1. Ngưỡng theo SLA

Mỗi dataset cần có:

- Expected refresh interval.
- Warning threshold.
- Stale threshold.
- Owner.
- Business impact nếu quá hạn.

Ví dụ:

| Dataset | Chu kỳ dự kiến | Cảnh báo | Quá hạn |
|---|---:|---:|---:|
| Sales | 30 phút | 60 phút | 90 phút |
| Inventory | 15 phút | 30 phút | 60 phút |
| Targets | 24 giờ | 36 giờ | 48 giờ |
| Monthly Budget | 30 ngày | 32 ngày | 35 ngày |

Không dùng một ngưỡng 60 phút cho mọi nguồn. Ngưỡng cần dựa trên lịch cập nhật, độ trễ nguồn, thời gian ETL và quyết định mà dashboard hỗ trợ.

### 8.2. Cảnh báo trên dashboard

Cảnh báo trên trang nên nêu dataset bị ảnh hưởng, data-as-of timestamp, tuổi dữ liệu, ngưỡng đã vượt, trạng thái pipeline gần nhất và owner.

Ví dụ:

> **Dữ liệu bán hàng sắp quá hạn.** Dữ liệu hiện được xác nhận đến 07:55 ICT, tuổi dữ liệu 75 phút. Ngưỡng cảnh báo là 60 phút; ngưỡng quá hạn là 90 phút. Lần chạy gần nhất thất bại lúc 09:00. Owner: Data Operations.

Khi vượt stale threshold:

> **Dữ liệu bán hàng đã quá hạn.** Dashboard đang hiển thị batch thành công gần nhất, dữ liệu được xác nhận đến 07:55 ICT. Không dùng số liệu này cho quyết định cần dữ liệu mới nhất cho đến khi pipeline được xác nhận phục hồi.

Thông điệp phải phù hợp mức độ quan trọng của báo cáo; không làm người dùng hiểu rằng dữ liệu cũ chắc chắn sai nếu nó vẫn hợp lệ cho một số phân tích lịch sử.

### 8.3. Alert ngoài dashboard

Nếu cần thông báo chủ động, có thể dùng lịch kiểm tra hoặc monitoring của pipeline để gửi cảnh báo khi:

- Age vượt stale threshold.
- Pipeline thất bại liên tiếp.
- Không có snapshot freshness.
- Watermark không tiến triển trong nhiều chu kỳ.
- Rows loaded bằng 0 ngoài dự kiến.
- Freshness metadata không được cập nhật.

Dashboard warning giúp người đang xem hiểu trạng thái. Alert vận hành giúp owner biết sự cố ngay cả khi không ai mở dashboard. Hai cơ chế có mục đích khác nhau.

### 8.4. Tránh alert fatigue

- Chỉ cảnh báo dataset ảnh hưởng KPI hoặc quyết định quan trọng.
- Gộp các lần cảnh báo lặp thành một incident đang mở.
- Phân biệt warning với critical.
- Có owner và hướng xử lý.
- Đóng cảnh báo khi watermark phục hồi và kiểm tra thành công.
- Ghi lại thời gian bắt đầu, phục hồi và tổng thời gian ảnh hưởng.

## 9. Các trường hợp biên cần xử lý

### 9.1. Batch thất bại nhưng dữ liệu cũ còn trong SLA

Hiển thị riêng Freshness và Pipeline:

- Freshness: FRESH hoặc AGING theo watermark thành công gần nhất.
- Pipeline: FAILED.
- Last successful batch: thời gian cụ thể.

Không che lỗi pipeline; cũng không tuyên bố dữ liệu quá hạn nếu tuổi dữ liệu chưa vượt ngưỡng.

### 9.2. Batch thành công nhưng không có dòng mới

Nếu pipeline hoàn tất kiểm tra cửa sổ dữ liệu và xác nhận không có giao dịch mới, data-as-of watermark vẫn có thể tiến lên. Không yêu cầu timestamp event lớn nhất phải thay đổi.

Nếu pipeline chạy xong nhưng không thể chứng minh dữ liệu đầy đủ, không tăng watermark chỉ để dashboard trông mới.

### 9.3. Batch thành công một phần

Nếu Orders đã nạp nhưng Payments chưa nạp, không đánh dấu toàn bộ dashboard là fresh nếu KPI cần cả hai nguồn.

Có thể có trạng thái PARTIAL và hiển thị dataset nào đã hoàn tất. Chỉ công bố report-ready khi các nguồn bắt buộc đạt tiêu chí.

### 9.4. Timestamp NULL

Không thay NULL bằng thời điểm hiện tại. Hiển thị UNKNOWN và yêu cầu kiểm tra metadata hoặc lần chạy đầu tiên.

### 9.5. Timestamp tương lai

Đưa vào CHECK_CLOCK. Kiểm tra UTC/local conversion, đồng hồ và logic tạo watermark.

### 9.6. Dữ liệu đến muộn

Nếu một bản ghi có event_time cũ đến sau watermark, pipeline cần có quy tắc late-arriving data: backfill, reopen partition hoặc điều chỉnh watermark theo hợp đồng dữ liệu.

Nếu watermark được công bố là “đã hoàn tất đến 08:00”, cần có chính sách xử lý dữ liệu đến muộn sau mốc đó. Không tự động lùi watermark mà không ghi nhận ảnh hưởng tới dashboard và lịch sử.

### 9.7. Refresh model thành công nhưng nguồn cũ

Một semantic model có thể refresh thành công nhưng truy vấn nguồn trả dữ liệu cũ do upstream chưa nạp. Hiển thị model refresh time và source data-as-of riêng.

### 9.8. Cache chưa hết hạn

Dashboard có thể tiếp tục hiển thị metadata cache cũ. Cấu hình freshness/cache theo SLA và nêu rõ giới hạn cập nhật. Không cho rằng refresh visual luôn buộc connector truy vấn nguồn mới.

## 10. Kiểm thử freshness trước khi phát hành

### 10.1. Test case tối thiểu

| Test | Dữ kiện | Kết quả mong đợi |
|---|---|---|
| Fresh | Age = 20, warn = 60, stale = 90 | FRESH |
| Warning | Age = 75 | AGING |
| Stale | Age = 95 | STALE |
| Boundary warning | Age = 60 | FRESH theo quy ước > |
| Boundary stale | Age = 90 | AGING theo quy ước > |
| Missing watermark | data_as_of = NULL | UNKNOWN |
| Future watermark | Age âm | CHECK_CLOCK |
| Invalid thresholds | warn hoặc stale bị thiếu/âm, hoặc stale <= warn | CONFIG_ERROR |
| Latest run failed | Watermark còn trong SLA | Freshness theo age; pipeline hiển thị FAILED |
| Partial batch | Một nguồn bắt buộc chưa hoàn tất | PARTIAL / report not ready |
| Empty successful batch | Không có dòng mới nhưng cửa sổ đã đối soát | Watermark tiến theo xác nhận pipeline |

### 10.2. Kiểm tra timestamp

- Timestamp được lưu theo UTC.
- Nhãn hiển thị timezone rõ ràng.
- Không trộn DATETIME không timezone với TIMESTAMP mà không quy định chuyển đổi.
- Kiểm tra daylight saving nếu báo cáo phục vụ khu vực có thay đổi giờ mùa hè.
- So sánh các mốc từ cùng đồng hồ hoặc có quy tắc đồng bộ.
- Không làm tròn tuổi dữ liệu khiến trạng thái chuyển sai ở ranh giới.

### 10.3. Kiểm tra nhiều dataset

Nếu dashboard dùng Sales, Targets và FX:

- Mỗi nguồn có watermark riêng.
- Mỗi nguồn có threshold riêng.
- Report-ready rule phải nêu nguồn nào bắt buộc.
- Cảnh báo phải chỉ rõ nguồn gây chậm.
- Tổng quan không được dùng timestamp mới nhất của một nguồn để đại diện cho tất cả.

### 10.4. Kiểm tra sau refresh

Sau một batch thành công:

1. Xác nhận control table cập nhật.
2. Xác nhận data_as_of tiến đúng.
3. Xác nhận pipeline status.
4. Refresh semantic model/extract/PDT theo kiến trúc.
5. Xác nhận data source cache đã được cập nhật theo SLA.
6. Mở dashboard bằng tài khoản viewer.
7. Xác nhận timestamp và status hiển thị đúng.
8. Đối soát KPI với warehouse.

## 11. Quy trình vận hành và xử lý cảnh báo

1. **Phát hiện:** freshness status chuyển AGING hoặc STALE.
2. **Xác định phạm vi:** dataset nào, dashboard nào và KPI nào bị ảnh hưởng.
3. **Kiểm tra pipeline:** latest run status, log và batch ID.
4. **Kiểm tra watermark:** xác nhận data-as-of có hợp lệ và có tiến triển không.
5. **Kiểm tra warehouse:** đối soát dữ liệu đã nạp và số dòng.
6. **Kiểm tra model/cache:** semantic model, extract, PDT hoặc connector cache đã cập nhật chưa.
7. **Thông báo:** gửi đúng owner và người dùng chịu ảnh hưởng theo mức độ.
8. **Khôi phục:** chạy lại hoặc backfill theo quy trình được duyệt.
9. **Xác nhận:** watermark tiến, batch SUCCESS và dashboard hiển thị đúng.
10. **Đóng cảnh báo:** ghi thời gian phục hồi và nguyên nhân.
11. **Phòng ngừa:** điều chỉnh retry, SLA, capacity hoặc kiểm soát dữ liệu đến muộn.

Không đóng cảnh báo chỉ vì pipeline chuyển SUCCESS. Cần xác nhận data-as-of đã tiến và dashboard đã truy vấn được dữ liệu mới.

## 12. Ví dụ tính toán theo tình huống

### 12.1. Dữ kiện

Dashboard Sales Operations được mở lúc 09:10 ICT, ngày 15/12/2026.

- Data-as-of watermark: 07:55 ICT.
- Batch thành công gần nhất hoàn tất: 08:05 ICT.
- Lần chạy gần nhất: FAILED lúc 09:00 ICT.
- Warning threshold: 60 phút.
- Stale threshold: 90 phút.

### 12.2. Tính tuổi dữ liệu

[
Age = 09{:}10 - 07{:}55 = 75	ext{ phút}
]

75 lớn hơn 60 nhưng nhỏ hơn hoặc bằng 90, nên freshness là AGING.

### 12.3. Trạng thái pipeline

Latest run status là FAILED. Do đó thẻ dashboard nên hiển thị:

- Freshness: AGING.
- Pipeline: FAILED.
- Data as of: 07:55 ICT.
- Last successful batch: 08:05 ICT.

Không gộp thành một nhãn “Fresh” chỉ vì batch trước đã thành công. Cũng không đổi freshness thành STALE khi tuổi dữ liệu chưa vượt 90 phút.

### 12.4. Khi nào chuyển sang STALE?

Nếu dashboard được kiểm tra lúc 09:26:

[
09{:}26 - 07{:}55 = 91	ext{ phút}
]

Tuổi dữ liệu đã vượt 90 phút. Freshness chuyển STALE. Pipeline vẫn FAILED cho đến khi một lần chạy mới được xác nhận.

## 13. Bài tập thực hành

Dùng tình huống Sales Operations ở mục 12.

### Bài 1 — Phân biệt timestamp

Giải thích sự khác nhau giữa event time, load time, data-as-of watermark, batch completion time, model refresh time và dashboard query time. Chọn timestamp nên hiển thị dưới nhãn “Dữ liệu đến”.

### Bài 2 — Thiết kế metadata

Đề xuất các cột cho bảng freshness snapshot có thể phục vụ nhiều dataset. Phải có đủ trường để biết lần chạy gần nhất, lần thành công gần nhất, watermark, threshold và owner.

### Bài 3 — Tính tuổi và trạng thái

Với data-as-of 07:55, thời điểm kiểm tra 09:10, warning 60 phút và stale 90 phút, hãy tính age và xác định trạng thái.

### Bài 4 — Batch thất bại

Lần chạy mới nhất FAILED nhưng watermark thành công gần nhất vẫn 75 phút tuổi. Dashboard nên hiển thị freshness và pipeline status như thế nào?

### Bài 5 — Batch rỗng thành công

Pipeline chạy thành công nhưng không có giao dịch mới trong giờ vừa qua. Vì sao timestamp event lớn nhất không phải tín hiệu duy nhất để xác định pipeline đã cập nhật đầy đủ?

### Bài 6 — Timestamp tương lai

Data-as-of lớn hơn thời điểm hiện tại 20 phút. Nêu trạng thái và các nguyên nhân cần kiểm tra.

### Bài 7 — Dashboard nhiều nguồn

Sales cập nhật 30 phút, Targets cập nhật mỗi ngày, FX cập nhật mỗi giờ. Thiết kế cách hiển thị freshness và quy tắc report-ready để không dùng một timestamp đại diện sai cho cả dashboard.

### Bài 8 — Kiểm thử và vận hành

Lập checklist kiểm thử Fresh, Aging, Stale, Unknown, Failed, Partial và quy trình đóng cảnh báo sau khi dữ liệu phục hồi.

## 14. Gợi ý tự đối chiếu

### Bài 1

- Event time: thời điểm nghiệp vụ xảy ra.
- Load time: thời điểm dữ liệu được nạp.
- Data-as-of: mốc dữ liệu đã được xác nhận đầy đủ.
- Batch completion: thời điểm pipeline hoàn tất.
- Model refresh: thời điểm model/extract/PDT cập nhật.
- Dashboard query: thời điểm báo cáo chạy truy vấn.

Nên hiển thị data-as-of watermark dưới nhãn “Dữ liệu đến”; các mốc còn lại có thể hiển thị riêng.

### Bài 2

Tối thiểu cần dataset_key, latest_run_id/status, latest_run_started/completed_at, last_successful_batch_id/completed_at, data_as_of_utc, warn_after_minutes, stale_after_minutes, owner và updated_at_utc.

### Bài 3

Age = 75 phút. Vì 75 > 60 và 75 ≤ 90, trạng thái là AGING.

### Bài 4

Hiển thị Freshness = AGING, Pipeline = FAILED, Data as of = 07:55 và Last successful batch = 08:05. Nêu rõ dashboard đang dùng dữ liệu của batch thành công gần nhất.

### Bài 5

Một cửa sổ không có giao dịch mới vẫn có thể được pipeline đối soát hoàn tất. Timestamp event lớn nhất không thay đổi nhưng watermark coverage có thể tiến lên sau khi xác nhận toàn bộ cửa sổ. Chỉ tiến watermark khi hợp đồng dữ liệu bảo đảm phạm vi đã đầy đủ.

### Bài 6

Trạng thái CHECK_CLOCK. Kiểm tra UTC/local conversion, timezone nguồn, đồng hồ máy chủ, logic tạo watermark và sai lệch timestamp.

### Bài 7

Hiển thị freshness riêng cho Sales, Targets và FX, mỗi nguồn có watermark và threshold riêng. Report-ready chỉ đạt khi các nguồn bắt buộc nằm trong SLA tương ứng. Nếu Targets được phép chậm hơn, ghi rõ nguồn đó có chu kỳ cập nhật hàng ngày.

### Bài 8

Checklist:

- [ ] FRESH, AGING và STALE đúng theo ranh giới ngưỡng.
- [ ] UNKNOWN khi watermark NULL.
- [ ] CHECK_CLOCK khi watermark tương lai.
- [ ] CONFIG_ERROR khi ngưỡng thiếu hoặc không hợp lệ.
- [ ] Pipeline FAILED hiển thị riêng với freshness.
- [ ] PARTIAL khi một nguồn bắt buộc chưa hoàn tất.
- [ ] Timestamp có timezone và nhãn rõ.
- [ ] Nhiều dataset không dùng chung timestamp sai phạm vi.
- [ ] Alert có owner và hướng xử lý.
- [ ] Sau phục hồi, watermark tiến và dashboard query dữ liệu mới.
- [ ] Đóng cảnh báo sau khi đối soát KPI và ghi thời gian phục hồi.

## Ghi nhớ để áp dụng

Thời điểm dashboard được mở không phải thời điểm dữ liệu mới nhất. Hãy hiển thị data-as-of watermark đã được pipeline xác nhận, tách biệt với load time, batch completion, model refresh và query time. Lưu metadata freshness có trạng thái pipeline, watermark, threshold và owner để nhiều báo cáo dùng cùng một quy tắc.

Phân loại FRESH, AGING, STALE, UNKNOWN và CHECK_CLOCK theo ngưỡng rõ ràng; hiển thị pipeline FAILED hoặc PARTIAL riêng. Với dashboard nhiều nguồn, theo dõi từng nguồn và xác định report-ready rule. Chuẩn hóa UTC và timezone trình bày, kiểm thử ranh giới ngưỡng và chỉ đóng cảnh báo sau khi watermark tiến, dashboard đọc dữ liệu mới và KPI đã được đối soát.

Trước khi phát hành, hãy xác nhận: **timestamp “Dữ liệu đến” có phải watermark đáng tin cậy không? pipeline status có được hiển thị riêng không? ngưỡng cảnh báo có theo SLA từng nguồn không? timezone có rõ không? dữ liệu NULL, tương lai, đến muộn và batch một phần đã được kiểm thử chưa?**
