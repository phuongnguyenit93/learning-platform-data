# Xác định tần suất, lịch kinh doanh và tính đều của mốc thời gian

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **timestamp của sự kiện**, **ngày kinh doanh**, **tần suất ghi nhận dữ liệu**, **tần suất báo cáo** và **chu kỳ ra quyết định**; biết khi nào chuỗi thời gian là đều hay không đều.
2. Xác định **grain và cadence** của dữ liệu trước khi vẽ biểu đồ, tính trung bình trượt, phân rã mùa vụ hoặc dự báo.
3. Xây dựng lịch thời gian chuẩn theo **ngày dương lịch, ngày làm việc, tuần, tháng, kỳ tài chính hoặc ca vận hành**, có timezone, ngày nghỉ và giờ hoạt động.
4. Phân biệt **không có hoạt động theo lịch**, **zero thật**, **dữ liệu bị thiếu**, **chưa đủ thời gian ghi nhận**, **ngừng theo kế hoạch** và **lỗi hệ thống**; không tự điền số 0 vào dữ liệu chưa biết.
5. Kiểm tra chuỗi có mốc thời gian đều hay không bằng **tập expected timestamps, khoảng cách liên tiếp, missing slots, duplicates, ordering, coverage và dữ liệu đến muộn**.
6. Sử dụng **Python/pandas** hoặc **base R** để xây lịch chuẩn, nối với dữ liệu quan sát, đối soát completeness, cộng theo tuần, chuyển timezone và tạo dữ liệu cho phân tích sau này.
7. Chọn cách **resample/aggregate** phù hợp với metric: tổng số đơn, tỷ lệ chuyển đổi, giá trị bình quân, tồn kho, MRR, giá và các metric có **đơn vị thời gian hoặc mẫu số khác nhau**.
8. Trình bày báo cáo chất lượng dữ liệu và quyết định **có nên phân tích/dự báo ngay hay phải sửa dữ liệu trước**, kèm các caveats kinh doanh.

Bài thuộc chương **Phân tích chuỗi thời gian** của dịch vụ **DATA_ANALYTICS**. Trong dịch vụ này, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. **Xác định đúng trục thời gian là bước nền tảng**: nếu ngày, múi giờ và mức độ đầy đủ sai, mọi kết quả về xu hướng, seasonality hoặc forecast phía sau có thể bị lệch dù công thức thống kê chính xác.

> **Câu hỏi kinh doanh:** “Hai tuần gần đây số đơn hoàn tất giảm. Đó có phải là nhu cầu giảm, hay tuần sau có ít ngày mở cửa hơn và còn một ngày chưa được đồng bộ dữ liệu? Chúng ta nên chuẩn hóa theo lịch kinh doanh nào để so sánh?”

**Ghi chú dữ liệu:** Tất cả số liệu, ngày đóng cửa đặc biệt và mã cửa hàng trong bài là **giả định thực hành**, không phải lịch nghỉ lễ chính thức hoặc dữ liệu của một doanh nghiệp có thật. Ngày 10/6/2026 được dùng làm **ngày đóng cửa nội bộ giả định**, không khẳng định đây là ngày nghỉ lễ tại Việt Nam. Không có PRACTICE_CONTEXT riêng ngoài thông tin module do Prime cung cấp.

## 1. Tại sao “dữ liệu theo ngày” chưa chắc là chuỗi ngày đều?

### 1.1. Một bản ghi có timestamp không đồng nghĩa đã có lịch đầy đủ

Giả sử hệ thống lưu các giao dịch hoàn tất trong một bảng:

| order_id | completed_at_utc | amount_vnd |
| --- | --- | ---: |
| O-101 | 2026-06-01 04:15:00 UTC | 200.000 |
| O-102 | 2026-06-01 17:30:00 UTC | 350.000 |
| O-103 | 2026-06-02 10:40:00 UTC | 180.000 |

Ba mốc là **thời điểm sự kiện**, cách nhau không đều. Việc có dòng ngày 1 và ngày 2 không chứng minh mọi ngày trên lịch đã được ghi nhận.

Nếu tổng hợp các sự kiện theo **ngày kinh doanh Việt Nam (Asia/Ho_Chi_Minh)**, giao dịch O-102 tại **17:30 UTC ngày 1/6** thuộc **00:30 ngày 2/6 giờ Việt Nam**, không thuộc ngày 1/6. Phân nhóm bằng **UTC date** trong khi dashboard dùng **ngày địa phương** sẽ đưa đơn sang sai ngày.

### 1.2. Bốn lớp thời gian cần định nghĩa

| Khái niệm | Ví dụ | Câu hỏi phải chốt |
| --- | --- | --- |
| **Event time** | Order hoàn tất 2026-06-02 00:30 ICT | Sự kiện thực xảy ra khi nào? |
| **Ingestion/processing time** | Dòng đến kho dữ liệu 04:00 ICT | Dữ liệu đến lúc nào, có chậm không? |
| **Business calendar** | Cửa hàng mở thứ Hai–Sáu, trừ ngày đóng đặc biệt | Ngày nào **đáng lẽ có hoạt động**? |
| **Analysis/reporting time bucket** | Tổng đơn theo ngày ICT hoặc tuần kết thúc Chủ nhật | Kết quả được nhóm theo cửa sổ nào? |

Thêm một lớp thứ năm cho quản trị là **decision cadence**: kiểm tra hằng ngày, lập kế hoạch nhân sự theo tuần hoặc dự báo ngân sách theo tháng. **Decision cadence không bắt buộc bằng event frequency**; ví dụ cần thu dữ liệu từng phút để vận hành nhưng báo xu hướng ở cấp tuần.

### 1.3. Tần suất dữ liệu có nhiều ý nghĩa

Trong chuỗi thời gian, chữ **frequency** có thể chỉ:

- **Measurement frequency:** thiết bị chụp nhiệt độ mỗi 5 phút.
- **Event occurrence cadence:** giao dịch phát sinh không theo lịch đều.
- **Sampling frequency:** lấy một mẫu đánh giá chất lượng mỗi giờ.
- **Reporting frequency:** đóng sổ ngày, báo KPI tuần.
- **Calendar/business frequency:** chỉ tính các ngày mở cửa thực tế.
- **Seasonal period:** chu kỳ biến động có thể là 7 ngày, 12 tháng, nhiều giờ trong ngày; không nhất thiết trùng một “dòng dữ liệu”.

Ví dụ có dữ liệu **theo ngày** nhưng phân tích chu kỳ **theo tuần**. Ngược lại, có dòng **theo tháng** nhưng không thể tìm seasonality 7 ngày từ dữ liệu đã tổng hợp hàng tháng.

### 1.4. Các dạng chuỗi cơ bản

| Dạng | Mốc thời gian ví dụ | Đặc điểm | Cảnh báo |
| --- | --- | --- | --- |
| **Regular calendar daily** | Mỗi ngày lịch 00:00 | Khoảng cách 1 ngày lịch | DST có ngày 23/25 giờ ở vài timezone |
| **Regular hourly** | Mỗi giờ của thời gian UTC | Khoảng cách 1 giờ tuyệt đối | Local hour có thể bị lặp/bỏ khi DST |
| **Business-day series** | Thứ Hai–Sáu, trừ ngày đóng | Lịch đều theo **business calendar** nhưng không cách đều theo số giờ tuyệt đối | Khoảng cách thứ Sáu→thứ Hai là 3 ngày lịch |
| **Irregular events** | Mỗi lần phát sinh đơn | Khoảng cách thay đổi | Không được gọi là thiếu hàng loạt chỉ vì giờ không có order |
| **Mixed/changed cadence** | Trước ghi 15 phút, sau ghi mỗi giờ | Regime change trong nguồn đo | Mô hình có thể hiểu là giảm hoạt động |
| **Scheduled-with-gaps** | Kỳ vọng một dòng/giờ nhưng 3 giờ không có dữ liệu | Có thể thiếu slot | Cần đối chiếu lịch, watermark, outage |

**Một chuỗi ngày làm việc có thể hợp lệ dù có khoảng cách 3 ngày giữa thứ Sáu và thứ Hai.** Không đánh dấu cuối tuần là missing nếu đối tượng kinh doanh không hoạt động lúc đó. Ngược lại, một ngày thứ Năm đáng lẽ có số liệu nhưng thiếu record **phải được gắn trạng thái cần điều tra**, không âm thầm coi là ngày 0 đơn.

## 2. Chốt grain, metric và timezone trước khi kiểm tra tính đều

### 2.1. Grain của dữ liệu

**Grain** là ý nghĩa chính xác của một hàng dữ liệu:

- **Một order event:** mỗi dòng một order hoàn tất.
- **Một cửa hàng × một ngày địa phương:** tổng số order hoàn tất trong ngày.
- **Một account × một tháng:** trạng thái MRR snapshot.
- **Một sản phẩm × một tuần kinh doanh:** tổng doanh thu và số ngày mở cửa đã quan sát đủ.

Không thể ghép hai bảng có grain khác nhau trực tiếp rồi SUM mà không xử lý **JOIN fanout**. Một cửa hàng có 200 orders và 8 ca trực có thể tạo 1.600 dòng nếu JOIN raw orders với raw shifts theo cửa hàng/ngày.

### 2.2. Contract cho metric đếm đơn hoàn tất

Ví dụ chính dùng:

| Thuộc tính | Quy ước thực hành |
| --- | --- |
| **Metric** | Số **completed orders** hợp lệ mỗi ngày |
| **Đơn vị** | **Đơn** (count) |
| **Entity** | Một chi nhánh giả định, mã **STORE-01** |
| **Event timestamp** | Thời điểm đơn **hoàn tất** |
| **Timezone nghiệp vụ** | **Asia/Ho_Chi_Minh**, UTC+07:00 trong kỳ ví dụ |
| **Daily bucket** | Nửa mở **[00:00, 00:00 ngày sau)** theo local time |
| **Tuần báo cáo** | Thứ Hai 00:00 đến trước thứ Hai kế tiếp; nhãn bằng Chủ nhật cuối tuần |
| **Open schedule** | Thứ Hai–thứ Sáu, trừ đóng cửa nội bộ **10/6/2026** |
| **Giờ mở chuẩn** | 09:00–17:00 địa phương, giả định mỗi open day 8 giờ |
| **Nguồn dữ liệu** | Tổng hợp đã dedup theo order_id, canceled/refunded xử lý theo policy |
| **Ngày chưa có record** | Cần phân loại theo schedule/ingestion; **không mặc nhiên là zero** |
| **Kỳ ví dụ** | **01/06/2026–14/06/2026**, đủ 14 ngày lịch |

Trong ví dụ, **đơn hoàn tất chỉ có thể ghi nhận khi cửa hàng mở**. Nếu doanh nghiệp có website nhận booking 24/7 dù quầy đóng, lịch mở quầy **không được dùng** để điền 0 cho online orders; phải có lịch tương ứng từng loại event.

### 2.3. Quy ước nửa mở tránh double counting ở ranh giới

Với timestamp thật:

\[
\mathrm{OrdersDay}(d)
=\#\left\{
o:\ d\,00{:}00
\le t_{\mathrm{local}}(o)
< (d+1)\,00{:}00
\right\}.
\]

Ký hiệu \(\#\) là số order IDs hợp lệ, không phải COUNT số bản ghi retry. Quy tắc **[start, end)** giúp một order đúng 00:00 ngày kế tiếp chỉ xuất hiện trong bucket mới, không nằm ở cả hai ngày.

### 2.4. Timezone chuyển trước khi lấy ngày

**Đúng:** timestamp UTC → local timezone → local business date.

**Sai:** lấy ngày UTC → gán sang local timezone sau; việc đã cắt bỏ giờ khiến không thể biết order có thuộc ngày kế tiếp ở Việt Nam không.

Ví dụ:

\[
\mathrm{2026\!-\!06\!-\!01\ 17{:}30\ UTC}
\longrightarrow
\mathrm{2026\!-\!06\!-\!02\ 00{:}30\ ICT}.
\]

Do đó order này thuộc **business date 02/06/2026**. Nên lưu **timestamp đầy đủ kèm timezone/UTC offset**, không chỉ chuỗi ngày, và chú ý event **hợp lệ, ingestion delay, cancellation timestamp** khác completion timestamp.

## 3. Bộ số thực hành: 14 ngày nhưng chỉ có 8 ngày mở được quan sát

### 3.1. Lịch vận hành giả định

Từ **thứ Hai 01/06/2026 đến Chủ nhật 14/06/2026**:

- Có **14 ngày lịch**.
- Có **10 ngày thứ Hai–thứ Sáu**.
- Có **4 ngày cuối tuần đóng cửa theo lịch**.
- Có **1 ngày đóng cửa đặc biệt là thứ Tư 10/06/2026** (quy định nội bộ giả định, **không phải ngày lễ chính thức**).
- Có **9 ngày dự kiến mở cửa**.
- Trong 9 ngày này, **8 ngày đã có dữ liệu hợp lệ**, **1 ngày 11/06/2026 chưa xác minh được dữ liệu**.

### 3.2. Bảng chi tiết đầy đủ trạng thái

| Ngày (ICT) | Thứ | Lịch cửa hàng | Số đơn nguồn đã ghi nhận | Trạng thái dữ liệu |
| --- | --- | --- | ---: | --- |
| **01/06** | Hai | Mở | **10** | Observed |
| **02/06** | Ba | Mở | **12** | Observed |
| **03/06** | Tư | Mở | **14** | Observed |
| **04/06** | Năm | Mở | **13** | Observed |
| **05/06** | Sáu | Mở | **15** | Observed |
| **06/06** | Bảy | Đóng cuối tuần | **Không kỳ vọng bản ghi** | Scheduled closed |
| **07/06** | CN | Đóng cuối tuần | **Không kỳ vọng bản ghi** | Scheduled closed |
| **08/06** | Hai | Mở | **11** | Observed |
| **09/06** | Ba | Mở | **16** | Observed |
| **10/06** | Tư | **Đóng đặc biệt** | **Không kỳ vọng bản ghi** | Scheduled closed |
| **11/06** | Năm | **Mở** | **Chưa có dữ liệu** | **Missing/unverified** |
| **12/06** | Sáu | Mở | **18** | Observed |
| **13/06** | Bảy | Đóng cuối tuần | **Không kỳ vọng bản ghi** | Scheduled closed |
| **14/06** | CN | Đóng cuối tuần | **Không kỳ vọng bản ghi** | Scheduled closed |

**Ngày 11/06 không được nhập thành 0.** Chưa có record có thể do pipeline trễ, lỗi đồng bộ, hoặc không có đơn thật. Khi **chưa chứng minh** không có đơn và dữ liệu đã đủ, giữ trạng thái **unknown/missing**, không quy trách nhiệm cho hoạt động kinh doanh.

### 3.3. Bốn loại trạng thái phải tách

| State | Business schedule | Evidence | Metric khi báo |
| --- | --- | --- | --- |
| **observed_positive** | Mở | Nguồn hoàn chỉnh, count >0 | Số đếm >0 |
| **observed_zero** | Mở | Nguồn hoàn chỉnh, count =0 và đã xác nhận | **0 thật** |
| **scheduled_closed** | Đóng | Lịch đủ tin cậy, metric không thể xảy ra khi đóng | **0 cấu trúc**, hoặc **NA ngoài population** tùy câu hỏi |
| **missing_open** | Mở | Chưa có observation đầy đủ | **NA/unknown**, không phải 0 |

**Phân biệt 0 cấu trúc với “không áp dụng” (NA):** Nếu báo **orders per calendar day**, ngày đóng và không thể có đơn có thể được ghi là 0. Nếu báo **orders per open day**, ngày đóng không thuộc mẫu số, nên biểu diễn là **not eligible**, không phải một open day có 0 orders.

### 3.4. Số học fixture được phép công bố trước backfill

Tuần 1, từ 01–07/06, có **5 open days**, tất cả được quan sát:

\[
10+12+14+13+15=\boxed{64\text{ đơn}}.
\]

Tuần 2, từ 08–14/06, có **4 scheduled open days**, nhưng chỉ **3 ngày được quan sát**:

\[
11+16+18=\boxed{45\text{ đơn đã thấy}}.
\]

Tổng observed:

\[
64+45=\boxed{109\text{ đơn quan sát trên 8 open days}}.
\]

Coverage của scheduled open days:

\[
\mathrm{Coverage}
=\frac{8}{9}
\approx\boxed{88{,}89\%}.
\]

Theo tuần:

- **Tuần 1:** 5/5 = **100%** coverage, 64 đơn.
- **Tuần 2:** 3/4 = **75%** coverage, **45 đơn đã ghi nhận**, **chưa đủ tổng tuần**.

**Không được khẳng định “tuần 2 giảm \( (45-64)/64=-29{,}69\% \)” như kết quả kinh doanh**: đó là so tổng một tuần đã đủ với **tuần thiếu 1 ngày**. Con số −29,69% chỉ là **naive observed-data difference**, có thể bị thiên lệch.

### 3.5. Một tình huống backfill có kiểm chứng, dùng riêng

**Tình huống giả định bổ sung có điều kiện:** Nếu sau khi đối soát nguồn giao dịch, ngày **11/06 được xác nhận có 14 đơn hoàn tất** và nguồn ngày đó đã đủ, tuần 2 mới có:

\[
11+16+14+18=\boxed{59\text{ đơn}}.
\]

Khi đó:

- Tổng hai tuần đầy đủ = \(64+59=\boxed{123}\) đơn.
- Scheduled open days = 9; completed observed open days sau backfill = 9.
- Tuần 1 64 đơn trên 5 open days; tuần 2 59 đơn trên 4 open days.
- Chênh **tổng đơn theo tuần** = \((59-64)/64=\boxed{-7{,}8125\%}\).

**Đây là một giả định dữ liệu đã được backfill, không phải sự thật có thể suy ra từ dữ liệu thiếu.** Nếu không nhận được xác nhận, tổng 123 và mức giảm −7,81% **không được công bố như số đã quan sát**.

## 4. Chọn calendar phù hợp với câu hỏi kinh doanh

### 4.1. Ngày lịch và ngày hoạt động không đồng nhất

**Calendar day** là từng ngày dương lịch liên tục. **Business/open day** là ngày mà một đơn vị hoạt động theo quy ước đã được xác nhận. Một cửa hàng có thể hoạt động thứ Bảy, còn một cửa hàng khác chỉ mở thứ Hai–thứ Sáu; holiday calendar không áp dụng giống nhau cho mọi chi nhánh, thị trường hoặc channel.

Trong fixture:

| Cách đếm | Số ngày | Ý nghĩa |
| --- | ---: | --- |
| **Calendar days** | 14 | Mọi ngày 01–14/06 |
| **Weekdays Mon–Fri** | 10 | Chưa trừ ngày đóng cửa đặc biệt |
| **Scheduled open days** | 9 | Weekdays trừ 10/06 |
| **Observed open days** | 8 | Có dữ liệu đáng tin |
| **Unverified open days** | 1 | Ngày 11/06 |
| **Scheduled closed days** | 5 | Bốn weekend + 10/06 |

Nếu lấy tổng **109 observed orders** chia 14 ngày, được \(7{,}7857\) đơn/ngày lịch, nhưng đó **không phải** số đơn thật trung bình mỗi ngày lịch do còn một ngày mở chưa quan sát. Nếu chia 109 cho 9 scheduled open days sẽ là \(12{,}1111\), giả định ngầm ngày missing có 0 đơn — **không hợp lệ khi source chưa đầy đủ**.

Chỉ có thể nói: **trung bình 109/8 = 13,625 đơn trên mỗi ngày mở đã quan sát hợp lệ**. Con số này có **selection limitation**: ngày 11/06 bị thiếu có thể có nhiều/ít đơn khác ngày thường. Nó không tự là ước lượng không thiên lệch của cả 9 ngày nếu missingness liên quan tới lượng giao dịch.

### 4.2. Tùy câu hỏi, calendar day có thể là đơn vị đúng

Không nên luôn thay calendar days bằng business days. Ví dụ:

- **Người dùng truy cập ứng dụng 24/7:** dùng mọi ngày lịch có thể hợp lý.
- **Kho vận giao hàng chỉ thứ Hai–Sáu:** số shipment theo ngày vận hành và năng lực giao hàng cần lịch logistics.
- **Số đơn phát sinh online khi quầy đóng:** đo order placements theo lịch online, không gán zero theo cửa hàng vật lý.
- **Revenue được ghi nhận hàng ngày** trong dịch vụ liên tục: daily service revenue có thể có vào cả ngày nghỉ.
- **SLA hỗ trợ khách hàng:** giờ mở support phụ thuộc thị trường và tier dịch vụ.

**Business calendar phải đi theo metric và process**, không suy từ quốc gia của trụ sở. Một công ty có thể cần **sales calendar, fulfillment calendar, settlement calendar và accounting calendar khác nhau**.

### 4.3. Tuần ISO, tuần kinh doanh và week ending

Hai tuần fixture:

| Khoảng ngày địa phương | Nhãn tuần kết thúc | Quy ước |
| --- | --- | --- |
| 01/06 00:00 đến trước 08/06 00:00 | **07/06/2026** | Thứ Hai–Chủ nhật |
| 08/06 00:00 đến trước 15/06 00:00 | **14/06/2026** | Thứ Hai–Chủ nhật |

**Tuần ISO** thường bắt đầu thứ Hai, nhưng **nhãn ISO week-year có thể khác năm lịch** gần 1/1. Ví dụ các tổ chức có thể dùng **week ending Sunday**, hoặc tuần bắt đầu Chủ nhật (một số thị trường), hoặc tuần bán lẻ riêng. Phải lưu **week_start, week_end_exclusive, week_label, calendar_version** thay vì suy từ chuỗi “2026-Wxx” không rõ chuẩn.

Nếu dùng **week ending Sunday** trong pandas, W-SUN là mốc nhãn theo tuần kết thúc Chủ nhật; để phân tích logic kinh doanh rõ ràng hơn, có thể tính trực tiếp ngày Chủ nhật từ từng local day.

### 4.4. Tháng và quý có độ dài không bằng nhau

| Khoảng | Độ dài theo lịch thông thường | Hệ quả |
| --- | --- | --- |
| **Tháng 2** | 28 hoặc 29 ngày | Tổng đơn phụ thuộc exposure days |
| **Tháng 4, 6, 9, 11** | 30 ngày | Chênh tổng với tháng 31 ngày không chỉ do nhu cầu |
| **Tháng 1, 3, 5, 7, 8, 10, 12** | 31 ngày | Nhiều ngày hơn có thể tạo volume cao hơn |
| **Quý** | Tổng 3 tháng | Ngày làm việc và holidays khác nhau |

So 100 đơn trong tháng có 20 open days với 105 đơn trong tháng có 23 open days: tổng tăng 5% nhưng đơn/open day giảm từ **5 xuống khoảng 4,565** (≈−8,70%). Cần nêu **số ngày hoạt động và metric exposure** cạnh total, không tự áp tỷ lệ tăng tổng thành tăng demand.

### 4.5. Lịch tài chính, bán lẻ và fiscal 4-4-5

Một số tổ chức dùng:

- **Calendar month:** ngày 1 đến ngày cuối tháng.
- **Fiscal month:** kỳ đóng sổ theo quy định nội bộ, có thể lệch tháng lịch.
- **Retail 4-4-5:** quý chia 4 tuần + 4 tuần + 5 tuần; một số năm tài chính có tuần thứ 53.
- **Billing cycle:** 30 ngày từ ngày thuê bao bắt đầu, không phải toàn bộ khách cùng ngày 1.
- **Weekly market calendar:** mỗi thị trường có holidays và ngày nghỉ khác nhau.

Không gộp nhãn “tháng 6” của lịch 4-4-5 với tháng 6 dương lịch rồi so như cùng 30 ngày. Với 4-4-5, các “tháng” có 28/28/35 ngày theo tuần; nên cung cấp **fiscal_calendar dimension** với mã kỳ và start/end chính thức.

### 4.6. Ngày nghỉ, ngày bù và lịch thay đổi theo version

Trên một business calendar thực, **holiday lookup** cần lưu:

- **date**, **market**, **site_id**, **is_open**, **open_at/close_at**.
- **reason_code**: weekend, holiday, maintenance, weather, strike, emergency, special opening.
- **valid_from/valid_to** hoặc version lịch, nếu lịch được sửa hồi tố.
- **planned vs actual** để phân biệt đóng cửa dự kiến với outage bất thường.

Một thư viện chung chỉ biết thứ Hai–thứ Sáu không thể tự biết chi nhánh mở bù Chủ nhật hoặc có sự cố đóng cửa. **Không dùng danh sách nghỉ lễ của thị trường khác** chỉ vì timezone hoặc ngôn ngữ giống nhau.

## 5. Xác định tính đều của mốc thời gian theo đúng trục

### 5.1. Regularity phải xét trên expected schedule

Với một chuỗi có lịch chuẩn \(G=\{t_1,\ldots,t_K\}\):

- **Scheduled slots** là những mốc theo quy tắc công bố trước.
- **Observed slots** là những mốc có dữ liệu hợp lệ sau QA.
- **Missing slots** là phần của G chưa có observation hợp lệ.
- **Out-of-calendar records** là dữ liệu xuất hiện ngoài lịch kỳ vọng, cần phân loại (thay đổi lịch, timezone lỗi, event sai loại).

Tỷ lệ coverage:

\[
\mathrm{Coverage}
=\frac{\#(\mathrm{ObservedScheduledSlots})}
{\#(\mathrm{ExpectedScheduledSlots})}.
\]

**Không tính weekends đóng cửa vào denominator của open-day coverage.** Nếu dùng mọi calendar days để đo độ đầy đủ của daily open series, bạn sẽ báo thấp sai một cách có hệ thống.

Trong ví dụ: \(G\) gồm **9 scheduled open days**, observed 8, missing 1 → **88,89%**.

### 5.2. Khoảng cách giữa hai ngày liên tiếp không phải tiêu chí duy nhất

Kỳ vọng theo ngày lịch có khoảng cách 1 ngày, nhưng lịch Mon–Fri có khoảng:

- Thứ Hai→Ba: 1 ngày.
- Thứ Năm→Sáu: 1 ngày.
- Thứ Sáu→Hai: 3 ngày.
- Khi nghỉ 10/06, từ 09/06→11/06: 2 ngày.

Vì thế **median(diff(datetime)) = 1 ngày** không đủ để bảo đảm không thiếu ngày mở. Nếu quan sát thấy 09/06 rồi 12/06, không biết 10/06 là ngày đóng và 11/06 là ngày thiếu nếu không có **calendar dimension**.

### 5.3. Tần suất quan sát và tần suất kỳ vọng có thể lệch

Ví dụ thiết bị phải gửi dữ liệu **mỗi 15 phút** nhưng thực tế:

| UTC timestamp | Reading |
| --- | ---: |
| 09:00 | 20 |
| 09:15 | 22 |
| 09:45 | 25 |
| 10:00 | 24 |

Mốc 09:30 là **expected missing slot**. Nếu ghi nhận event giao dịch tự nhiên ở 09:00, 09:15, 09:45 và 10:00, **không thể** kết luận 09:30 thiếu dữ liệu chỉ vì không có giao dịch. **Sampling schedule** (đáng lẽ có sample mỗi 15 phút) khác **event process** (sự kiện có thể không xảy ra).

### 5.4. Tính đều tuyệt đối và theo lịch

Hai cách hỏi:

1. **Fixed elapsed-time grid:** mỗi 3600 giây UTC, mỗi 15 phút, mỗi 24 giờ trôi qua.
2. **Calendar-aware grid:** mỗi 9h sáng địa phương, mỗi ngày mở cửa, mỗi cuối tháng, mỗi ngày làm việc thứ Hai–Sáu.

**Một ngày địa phương không luôn dài 24 giờ** ở vùng có daylight saving time (DST). Nếu cần “mỗi 24 giờ” hãy dùng elapsed-time UTC; nếu cần “9h sáng mỗi ngày địa phương”, hãy dùng local calendar và xử lý DST.

### 5.5. Inferred frequency không phải hợp đồng chính thức

Các thư viện có thể suy frequency từ chuỗi timestamp đều:

- **Pandas DatetimeIndex.inferred_freq** hoặc **pd.infer_freq** từ ít nhất một số điểm liên tiếp.
- **pandas asfreq/resample** để áp đặt một grid.
- **R diff()/seq.Date** để so observed với expected dates.

Nhưng thuật toán không thể biết business policy từ vài dữ liệu:

- Dãy **thứ Hai, Ba, Tư** có thể là daily hoặc business-day.
- Dãy **thứ Hai, thứ Tư, thứ Sáu** có thể là lịch cố định hoặc do mất thứ Ba/Năm.
- Dãy đã thiếu một mốc có thể khiến infer_freq trả **None** dù lịch thực là daily.
- Một chuỗi đã được lấp số 0 trước đó có thể trông rất đều nhưng **đã che mất missingness**.

**Quy tắc khuyến nghị:** Hỏi hệ thống nguồn/owner **expected cadence**, sau đó kiểm định dữ liệu theo grid đó. Dùng inferred cadence như tín hiệu QA, không coi nó là đặc tả lịch kinh doanh.

### 5.6. Duplicate timestamps và thứ tự thời gian

Đối với aggregated store-day table, khóa đúng là **(store_id, local_date, metric_version)**. Nếu hai hàng cùng khóa:

- Có thể do retry ingestion hoặc job chạy lại.
- Có thể do dữ liệu hai versions được nối nhầm.
- Có thể là nhiều ca trong ngày nhưng grain thật là store-day-shift, chưa aggregate.

**Không giải quyết bằng drop_duplicates tùy tiện** nếu chưa kiểm tra phiên bản và reconciliation. Event table có thể có nhiều timestamps trùng nhau hợp lệ (hai orders hoàn tất đúng cùng giây); duplicate ở event grain phải xét **order_id/event_id**, không phải timestamp đơn độc.

## 6. Missing, zero, closed và partial: bốn trạng thái không thay thế được nhau

### 6.1. Ma trận QA cho từng local day

| is_scheduled_open | source_complete | valid metric | Trạng thái | Giá trị báo |
| --- | --- | --- | --- | --- |
| False | Đã xác nhận lịch | Không có giao dịch hợp lệ | **scheduled_closed** | 0 cho calendar total, **không tính trong open-day mean** |
| True | True | 0 | **observed_zero** | 0 và **tính là một open day quan sát đầy đủ** |
| True | True | >0 | **observed_positive** | Count và tính vào exposure |
| True | False hoặc chưa rõ | Không có record/không đủ | **missing_open** | **NA**, không tính là 0 |
| False | Có order events bất thường | Count >0 | **conflict** | Điều tra calendar/event timestamp |

Nếu có **zero thật**, phải có bằng chứng nguồn đã trưởng thành: ví dụ payment ledger đã sync và event count được audit, hoặc monitoring xác nhận event pipeline hoạt động. **Không có row** trong event source không thể tự là chứng cứ 0.

### 6.2. Trạng thái source lag và data watermark

Ví dụ dashboard chạy 08:00 sáng 12/06, trong khi hệ thống giao dịch có thể gửi events trễ 48 giờ. Khi đó 11/06 **chưa đủ data maturity** dù cửa hàng mở. Cần lưu:

- **event_time**: đơn thực hoàn tất.
- **ingested_at**: khi order record vào warehouse.
- **data_cutoff**: thời điểm chạy báo cáo.
- **watermark**: đến thời gian event nào có thể coi dữ liệu đủ.
- **source_complete_flag** theo store/day hoặc phân vùng.

Nếu watermark chỉ đến hết ngày 09/06, ngày 11/06 không thể bị gọi “0 đơn” hoặc “churn hoạt động”. Nên ẩn số kết luận hoặc gắn **preliminary/incomplete**.

### 6.3. Những cách lấp dữ liệu có ý nghĩa khác nhau

| Cách làm | Phù hợp khi | Sai trong trường hợp nào |
| --- | --- | --- |
| **Fill 0** | Confirmed zero; structurally impossible event in closed period | Missing open day chưa xác minh |
| **Giữ NA** | Chưa biết hoặc source chưa đủ | Nếu dùng thẳng vào mô hình không hỗ trợ NA |
| **Forward fill** | Một **state** giữ nguyên đến cập nhật mới, ví dụ mức giá/stock theo hợp đồng | **Orders/revenue flow** hoặc sự kiện đếm tự nhiên |
| **Linear interpolation** | Một số sensor đo đại lượng liên tục, có điều kiện vật lý hợp lý | Số đơn nguyên, KPI kinh doanh, ngày lễ |
| **Model-based imputation** | Có model, covariates, uncertainty, mục tiêu rõ | Báo giá trị ước đoán như actual |
| **Exclude incomplete intervals** | So sánh báo cáo chính thức với lịch tương đồng | Tự loại ngày xấu làm chọn mẫu thiên lệch |

Nếu cần forecast với điểm thiếu, nên tách **actual, estimated, missing flag**, đánh giá độ nhạy và chỉ dùng imputation theo kế hoạch phân tích. **Không âm thầm sửa data quality bằng thuật toán.**

### 6.4. Một chuỗi đều về index vẫn có thể thiếu thông tin

Việc bạn tạo đủ 14 ngày với pandas.date_range hoặc R seq.Date chỉ chứng minh **bảng calendar có 14 rows**, không chứng minh có **14 ngày giao dịch đầy đủ**.

Giữ ít nhất ba cột:

- **is_scheduled_open**
- **source_complete / data_status**
- **orders_count** (NA nếu chưa biết)

Nếu chỉ giữ một cột orders và fillna(0), bạn đã làm mất khả năng phân biệt **0 thật**, **đóng cửa** và **mất dữ liệu**.

## 7. Chọn cách tổng hợp theo bản chất metric

### 7.1. Flow, stock, rate và price không thể dùng chung một phép cộng

| Loại metric | Ví dụ | Tổng hợp lên tuần/tháng | Lỗi thường gặp |
| --- | --- | --- | --- |
| **Flow/count** | Số orders hoàn tất, số tickets | **SUM** các bucket hoàn chỉnh | Coi missing=0 |
| **Flow/value** | Net revenue của order events | **SUM**, cùng currency và accounting scope | Dùng invoices thay recognized revenue |
| **Rate** | Conversion = orders/sessions eligible | **SUM numerator / SUM denominator** theo grain thống nhất | Lấy mean của daily percentages không trọng số |
| **Stock/level** | Inventory cuối ngày, account MRR snapshot | **LAST valid as-of** hoặc snapshot cuối kỳ theo contract | Cộng 7 closing balances |
| **Average** | Average order value | **SUM revenue / COUNT orders** | Mean của daily AOV khi số đơn khác nhau |
| **Price/quote** | Giá niêm yết, tỷ giá | Giá as-of, last/average/time-weighted theo mục tiêu | Cộng giá qua ngày |
| **Sensor level** | Nhiệt độ hoặc CPU load | Có thể mean/time-weighted mean | Trung bình thô khi intervals không đều |
| **Cumulative counter** | Tổng lượt click từ lúc khởi động | Hiệu số/delta có xử lý reset | Cộng các readings tích lũy |

### 7.2. Vì sao tỷ lệ phải tổng hợp theo tử số và mẫu số?

**Tình huống độc lập:** Ngày A có 1/2 đơn chuyển đổi =50%, ngày B có 9/100 =9%.

Trung bình đơn giản hai daily conversion rates:

\[
(50\%+9\%)/2=\boxed{29{,}5\%}.
\]

Conversion rate đúng cho cả hai ngày theo tổng số eligible opportunities:

\[
\frac{1+9}{2+100}
=\frac{10}{102}
\approx\boxed{9{,}804\%}.
\]

Khác biệt lớn vì **denominator mỗi ngày khác nhau**. Có thể chọn macro-average của daily rates nếu câu hỏi thực sự là “một ngày bất kỳ có rate trung bình bao nhiêu?” và định nghĩa rõ; nhưng không gọi nó là aggregate conversion rate của **102 opportunities**.

### 7.3. Stock metrics dùng closing snapshot, không cộng

**Tình huống độc lập:** Một công ty có **MRR cuối các ngày** lần lượt 100, 105, 110 triệu VND/tháng.

- MRR cuối kỳ = **110 triệu VND/tháng** theo as-of snapshot.
- Tổng ba snapshot = 315 **triệu VND/tháng-cộng-qua-ngày**, **không phải** doanh thu ghi nhận 315 triệu.
- Nếu cần average MRR exposure trong kỳ, phải xác định **cách time-weight** và có thể tính ước lượng daily average, nhưng không thay recognized revenue hoặc cash collections.

### 7.4. Tần suất dự báo phải khớp mục tiêu

Nếu mục tiêu quản trị là nhân sự từng ngày làm việc, dùng chuỗi **daily open-day demand** hoặc hourly staffing load thích hợp. Nếu quyết định ngân sách theo tháng, monthly totals đủ nhưng phải biết:

- Số **scheduled open days/hours** của mỗi tháng.
- Độ đầy đủ của các periods được gộp.
- Seasonal effects theo holiday, day-of-week, payday hoặc business calendar.
- Vì sao tần suất đo có thay đổi qua thời gian.

Mô hình dự báo chỉ hoạt động trên dữ liệu **đã resample đúng và có cờ chất lượng**. Không ép chuỗi giao dịch 24/7 vào business-day schedule của chi nhánh vật lý nếu target khác.

## 8. So sánh tuần phải xét exposure và completeness

### 8.1. Ba số khác nhau, ba ý nghĩa khác nhau

Với dữ liệu ban đầu:

| Chỉ số | Tuần 1 | Tuần 2 | Có so trực tiếp? |
| --- | ---: | ---: | --- |
| Calendar days | 7 | 7 | Cùng lịch, nhưng vận hành khác |
| Scheduled open days | **5** | **4** | Khác exposure theo lịch |
| Open days đã có dữ liệu | **5** | **3** | **Không đủ dữ liệu tuần 2** |
| Observed completed orders | **64** | **45** | **Chưa so trend tổng** |
| Open-day coverage | **100%** | **75%** | Báo lỗi/độ trễ dữ liệu |
| Orders/observed open day | **12,8** | **15,0** | Chỉ là mô tả subset đã quan sát |

Con số **15,0** ở tuần 2 = \(45/3\) ngày đã quan sát; **không đại diện chắc chắn** cho 4 open days vì ngày 11/06 missing. Không dùng nó làm so sánh chuẩn hóa đáng tin cho kỳ.

### 8.2. Sau khi backfill ngày 11/06 là 14 đơn (tình huống giả định)

Khi source đã xác nhận:

| Chỉ số | Tuần 1 | Tuần 2 |
| --- | ---: | ---: |
| Completed orders | **64** | **59** |
| Scheduled/observed open days | **5/5** | **4/4** |
| Total orders WoW | — | **−7,8125%** |
| Orders/open day | **12,8** | **14,75** |
| Orders/open day WoW | — | **+15,2344%** |
| Scheduled open hours (8h/day) | **40** | **32** |
| Orders/open hour | **1,6** | **1,84375** |

\[
\mathrm{OrdersPerOpenDay}_{W1}=64/5
=\boxed{12{,}8},
\]

\[
\mathrm{OrdersPerOpenDay}_{W2}=59/4
=\boxed{14{,}75},
\]

\[
\mathrm{OpenDayRateGrowth}
=\frac{14{,}75}{12{,}8}-1
=\boxed{+15{,}234375\%}.
\]

Trong scenario này, **tổng đơn giảm ≈7,81%** nhưng **đơn mỗi ngày mở tăng ≈15,23%** vì tuần 2 có **ít ngày mở hơn**. Đây là ví dụ trực quan cho lý do phải đưa **operating exposure** vào phân tích.

### 8.3. Chuẩn hóa theo open hours cũng không giải quyết mọi thiên lệch

Đơn/open hour chỉ có ý nghĩa nếu:

- Cả hai tuần đều thật sự mở đủ 8 giờ/ngày theo lịch.
- Nguồn đo hoàn chỉnh trong các giờ đó.
- Không có **capacity constraints** hoặc staffing quality khác nhau.
- Phân bổ time-of-day/day-of-week khá tương đồng, hoặc mô hình điều chỉnh yếu tố này.

Trong fixture, tuần 2 không có thứ Tư do đóng cửa; **weekday mix đã khác**. Nếu thứ Tư thường có lượng đơn thấp, rate tuần 2 có thể tăng chỉ vì cơ cấu ngày mở. Không diễn giải mức tăng 15,23% như **tác động nhân quả** của một chiến dịch hay là demand trend chắc chắn.

### 8.4. Điều kiện so sánh tốt hơn

Khi cần đánh giá trend giữa các tuần/tháng:

1. Chỉ dùng **periods đã mature đủ data**, không mix preliminary và final.
2. So cùng **calendar definition**, cùng timezone, cùng eligibility và product/store scope.
3. Đưa vào **open days/hours** hoặc denominator exposure phù hợp.
4. Chú ý weekday composition, holiday/special closing, promotions, outages và capacity.
5. Kiểm tra **restatement/backfill** của số cũ.
6. Dùng nhiều kỳ để hiểu biến động tự nhiên; hai tuần là minh họa, chưa đủ kết luận về trend dài hạn.

## 9. Kiểm tra timezone, DST và những điểm ranh giới

### 9.1. UTC là lưu trữ; timezone địa phương để gắn business date

Một hệ thống đa thị trường nên lưu **event_time UTC** để đồng bộ, đồng thời có **market/site timezone ID** như Asia/Ho_Chi_Minh. **Không dùng UTC+07 fixed** cho mọi thị trường, vì nhiều nơi có DST và thay đổi quy tắc theo lịch sử.

Trong ví dụ:

- UTC: **2026-06-01 17:30:00+00:00**
- Asia/Ho_Chi_Minh: **2026-06-02 00:30:00+07:00**
- Local business date: **02/06/2026**

Nếu nguồn lưu timestamp naïve không ghi timezone, cần **xác minh ý nghĩa gốc trước khi gắn timezone**. Việc tự chọn UTC hoặc local có thể chuyển hàng nghìn giao dịch qua ngày sai.

### 9.2. Local daily bucket có độ dài biến thiên khi DST

**Tình huống riêng về DST (không thuộc fixture Việt Nam):** Một timezone có chuyển sang summer time:

- Ngày bắt đầu DST có thể có **23 giờ** địa phương.
- Ngày kết thúc DST có thể có **25 giờ** địa phương.
- Một số local times không tồn tại hoặc bị lặp hai lần.

Khi tính giao dịch theo local day, không được mặc định mỗi ngày có **24 giờ elapsed time**. Có thể so counts/day theo business calendar; nếu tính **count/hour** hoặc power load, denominator phải dựa trên **giờ thực trong khoảng local-day theo timezone rules**.

### 9.3. Các vấn đề đặc biệt

- **Midnight boundary:** event 00:00 thuộc ngày mới; dùng \([start,end)\).
- **Week boundary:** week start phải nhất quán (Mon/Sun/fiscal).
- **Year boundary:** ISO week-year có thể khác calendar year.
- **Monthly billing:** ngày 31 không tồn tại ở mọi tháng.
- **Leap day:** 29/02 chỉ có ở năm nhuận; holiday/lịch ca có thể đổi.
- **Server clock drift:** timestamps lệch hoặc đảo thứ tự; cần NTP/clock audit.
- **Late-arriving corrections:** order từ tháng trước được điều chỉnh ở kỳ mới; cần chính sách event time vs accounting period.
- **Multiple timezones per account:** xác định market timezone cho từng event/site, không suy từ vị trí người mở dashboard.

### 9.4. Timezone là phần của metric contract

Với cửa hàng đa quốc gia, cùng một UTC timestamp có thể thuộc **hai ngày địa phương khác nhau**. Nếu KPI là **global UTC-day orders**, định nghĩa UTC đủ. Nếu KPI là **store local-day orders**, từng order phải join đúng timezone của store tại thời điểm sự kiện trước khi cắt date.

Một dashboard nên ghi **“Orders by store-local business date, timezone from store calendar v3”** thay vì chỉ ghi “daily orders”.

## 10. Thực hành Python: dựng lịch 14 ngày và xác định khoảng trống

Phần Python dùng **Python 3, pandas và NumPy**. Các khối code được thiết kế chạy **theo thứ tự trong cùng một session/notebook**, sử dụng **dữ liệu giả định khai báo ngay trong bài**, không cần đọc file hoặc truy cập hệ thống thật.

### 10.1. Tập quan sát có 8 open days, không tự điền zero

~~~python
import numpy as np
import pandas as pd

STORE_ID = "STORE-01"
BUSINESS_TZ = "Asia/Ho_Chi_Minh"
START_DATE = pd.Timestamp("2026-06-01")
END_DATE = pd.Timestamp("2026-06-14")
PLANNED_CLOSURE = pd.Timestamp("2026-06-10")
OPEN_HOURS_PER_DAY = 8

# One row per source-verified store-local business day.
# No source record for 2026-06-11: this is not a verified zero.
observed = pd.DataFrame({
    "local_day": pd.to_datetime([
        "2026-06-01", "2026-06-02", "2026-06-03",
        "2026-06-04", "2026-06-05", "2026-06-08",
        "2026-06-09", "2026-06-12"
    ]),
    "completed_orders": [10, 12, 14, 13, 15, 11, 16, 18],
})
observed["store_id"] = STORE_ID
observed["source_complete"] = True

assert len(observed) == 8
assert observed["local_day"].is_unique
assert observed["local_day"].between(
    START_DATE, END_DATE
).all()
assert observed["completed_orders"].ge(0).all()
assert observed["source_complete"].all()
assert observed["completed_orders"].sum() == 109
~~~

**Tại sao không tạo một dòng ngày 11/06 bằng 0 ngay trong observed?** Vì chưa có bằng chứng source complete. Làm thế sẽ biến **unknown** thành **observed_zero**, hạ rate tuần 2 và có thể làm mô hình dự báo học một demand dip không có thật.

### 10.2. Tạo lịch gốc theo ngày địa phương

~~~python
calendar = pd.DataFrame({
    "local_day": pd.date_range(
        START_DATE, END_DATE, freq="D"
    )
})
calendar["store_id"] = STORE_ID
calendar["weekday_0_mon"] = (
    calendar["local_day"].dt.dayofweek
)
calendar["is_weekday"] = (
    calendar["weekday_0_mon"] < 5
)
calendar["is_special_closed"] = (
    calendar["local_day"] == PLANNED_CLOSURE
)
calendar["is_scheduled_open"] = (
    calendar["is_weekday"] &
    ~calendar["is_special_closed"]
)
calendar["scheduled_open_hours"] = np.where(
    calendar["is_scheduled_open"],
    OPEN_HOURS_PER_DAY,
    0
)

assert len(calendar) == 14
assert calendar["local_day"].is_unique
assert calendar["is_weekday"].sum() == 10
assert calendar["is_special_closed"].sum() == 1
assert calendar["is_scheduled_open"].sum() == 9
assert (~calendar["is_scheduled_open"]).sum() == 5
assert calendar["scheduled_open_hours"].sum() == 72
assert calendar.loc[
    calendar["local_day"] == PLANNED_CLOSURE,
    "is_scheduled_open"
].eq(False).all()
print(calendar.to_string(index=False))
~~~

Đây là **lịch nghiệp vụ**. Việc tạo đủ 14 hàng trong calendar **không có nghĩa** cửa hàng có 14 ngày order data. Lịch có 9 slots open hợp lệ được kỳ vọng, 5 slots đóng.

### 10.3. LEFT JOIN và phân loại trạng thái

~~~python
daily = calendar.merge(
    observed[[
        "store_id", "local_day",
        "completed_orders", "source_complete"
    ]],
    on=["store_id", "local_day"],
    how="left",
    validate="one_to_one",
    indicator=True
)

# Closed dates cannot have completed orders under THIS fixture.
assert daily.loc[
    ~daily["is_scheduled_open"],
    "completed_orders"
].isna().all()

daily["observed_open"] = (
    daily["is_scheduled_open"] &
    daily["source_complete"].eq(True) &
    daily["completed_orders"].notna()
)
daily["missing_open"] = (
    daily["is_scheduled_open"] &
    ~daily["observed_open"]
)
daily["data_state"] = np.select(
    [
        ~daily["is_scheduled_open"],
        daily["observed_open"],
        daily["missing_open"],
    ],
    ["scheduled_closed", "observed_open", "missing_open"],
    default="invalid"
)

# Structural zero only for closed dates.
# An open date without verified source remains NaN.
daily["orders_daily"] = daily["completed_orders"].where(
    daily["is_scheduled_open"], 0.0
)
daily["observed_open_hours"] = np.where(
    daily["observed_open"],
    OPEN_HOURS_PER_DAY,
    0
)

assert daily["data_state"].value_counts().to_dict() == {
    "observed_open": 8,
    "scheduled_closed": 5,
    "missing_open": 1,
}
assert daily["orders_daily"].isna().sum() == 1
assert daily.loc[
    daily["local_day"] == pd.Timestamp("2026-06-11"),
    "orders_daily"
].isna().all()
assert daily["observed_open_hours"].sum() == 64
assert np.isclose(daily["orders_daily"].sum(), 109)

print(daily[[
    "local_day", "is_scheduled_open",
    "completed_orders", "orders_daily",
    "data_state"
]].to_string(index=False))
~~~

**Giải thích NaN:** Pandas sum mặc định bỏ qua NaN; vì vậy tổng 109 là **tổng dữ liệu đã quan sát**, không chứng minh tổng thật của 14 ngày là 109. Cần giữ cờ completeness khi báo kết quả. **Số 0 các ngày đóng** chỉ đúng do metric “completed orders tại cửa hàng chỉ khi mở” trong fixture.

### 10.4. Tìm missing scheduled dates bằng set difference

~~~python
expected_open_dates = pd.DatetimeIndex(
    calendar.loc[
        calendar["is_scheduled_open"],
        "local_day"
    ]
)
observed_open_dates = pd.DatetimeIndex(
    observed["local_day"]
)
missing = expected_open_dates.difference(observed_open_dates)
unexpected = observed_open_dates.difference(expected_open_dates)

assert missing.tolist() == [pd.Timestamp("2026-06-11")]
assert len(unexpected) == 0
assert len(expected_open_dates) == 9
assert len(observed_open_dates) == 8
assert np.isclose(
    len(observed_open_dates) / len(expected_open_dates),
    8/9
)

print("Expected scheduled open days:", len(expected_open_dates))
print("Observed valid open days:", len(observed_open_dates))
print("Missing expected dates:", missing.tolist())
print("Unexpected event dates:", unexpected.tolist())
~~~

Đây là cách kiểm tra tốt hơn **chỉ tính median khoảng cách timestamp**: bạn có một expected schedule chính thức và kiểm tra chênh lệch tập hợp. Nếu có ngày đóng bù/mở bù, hãy **sửa calendar theo policy** trước, không tự coi out-of-calendar date là lỗi.

### 10.5. Phép kiểm tra inferred frequency chỉ mang tính gợi ý

~~~python
regular_calendar_frequency = pd.infer_freq(
    calendar["local_day"]
)
observed_cadence_guess = pd.infer_freq(
    observed["local_day"].sort_values()
)
print("Calendar inferred frequency:", regular_calendar_frequency)
print("Observed rows inferred frequency:", observed_cadence_guess)

assert regular_calendar_frequency == "D"
# Do not assert that raw source must have frequency D:
# weekends, planned closure and missing day break that spacing.
~~~

Một chuỗi nguồn có thể trả **None** ở inferred frequency dù **calendar hợp lệ**. Lịch kinh doanh là metadata do owner phê duyệt; inferred frequency chỉ để phát hiện bất thường.

## 11. Thực hành Python: tổng hợp theo tuần nhưng không che ngày thiếu

### 11.1. Tạo tuần kết thúc Chủ nhật một cách rõ ràng

~~~python
daily["week_end_sunday"] = (
    daily["local_day"] +
    pd.to_timedelta(
        6 - daily["local_day"].dt.dayofweek,
        unit="D"
    )
)

assert daily["week_end_sunday"].nunique() == 2
assert daily["week_end_sunday"].min() == (
    pd.Timestamp("2026-06-07")
)
assert daily["week_end_sunday"].max() == (
    pd.Timestamp("2026-06-14")
)

weekly = (
    daily.groupby("week_end_sunday", as_index=False)
    .agg(
        calendar_days=("local_day", "size"),
        scheduled_open_days=("is_scheduled_open", "sum"),
        observed_open_days=("observed_open", "sum"),
        missing_open_days=("missing_open", "sum"),
        observed_orders=("orders_daily", "sum"),
        scheduled_open_hours=("scheduled_open_hours", "sum"),
        observed_open_hours=("observed_open_hours", "sum"),
    )
)
weekly["coverage"] = (
    weekly["observed_open_days"] /
    weekly["scheduled_open_days"]
)

# A complete-week count is only published for fully observed weeks.
weekly["complete_week_orders"] = weekly[
    "observed_orders"
].where(weekly["missing_open_days"].eq(0))

assert weekly["calendar_days"].tolist() == [7, 7]
assert weekly["scheduled_open_days"].tolist() == [5, 4]
assert weekly["observed_open_days"].tolist() == [5, 3]
assert weekly["missing_open_days"].tolist() == [0, 1]
assert np.allclose(
    weekly["observed_orders"].to_numpy(), [64, 45]
)
assert np.allclose(
    weekly["coverage"].to_numpy(), [1.00, 0.75]
)
assert np.isclose(weekly.loc[0, "complete_week_orders"], 64)
assert pd.isna(weekly.loc[1, "complete_week_orders"])

print(weekly.to_string(index=False))
~~~

**Một lỗi tinh vi:** Nếu chỉ dùng **resample("W-SUN").sum()** cho orders_daily, pandas có thể cho kết quả **64 và 45** vì mặc định bỏ qua NaN. Điều đó **không tự đánh dấu tuần 2 bị thiếu**. Phải tổng hợp thêm **missing_open_days, coverage, expected exposure** để tránh công bố một tuần chưa đủ.

### 11.2. Phép so observed rates khi dữ liệu còn thiếu

~~~python
weekly["orders_per_observed_open_day"] = (
    weekly["observed_orders"] /
    weekly["observed_open_days"]
)
weekly["orders_per_observed_open_hour"] = (
    weekly["observed_orders"] /
    weekly["observed_open_hours"]
)

assert np.isclose(
    weekly.loc[0, "orders_per_observed_open_day"], 12.8
)
assert np.isclose(
    weekly.loc[1, "orders_per_observed_open_day"], 15.0
)
assert np.isclose(
    weekly.loc[0, "orders_per_observed_open_hour"], 1.6
)
assert np.isclose(
    weekly.loc[1, "orders_per_observed_open_hour"], 1.875
)
~~~

**15 đơn/observed open day** mô tả riêng **ba ngày được quan sát** trong tuần 2; nó **không chứng minh** rate của bốn ngày mở theo lịch là 15. Nếu day missing không phải missing completely at random (ví dụ hệ thống quá tải ngày nhiều giao dịch), rate này có thể bị thiên lệch.

### 11.3. Backfill giả định sau khi nguồn được xác minh

~~~python
# SEPARATE, HYPOTHETICAL VERIFIED-BACKFILL SCENARIO.
# Do not mutate the incomplete-source report.
verified = daily.copy()
target_date = verified["local_day"].eq(
    pd.Timestamp("2026-06-11")
)
assert int(target_date.sum()) == 1
assert bool(verified.loc[target_date, "missing_open"].iloc[0])

verified.loc[target_date, "completed_orders"] = 14
verified.loc[target_date, "orders_daily"] = 14
verified.loc[target_date, "observed_open"] = True
verified.loc[target_date, "missing_open"] = False
verified.loc[target_date, "data_state"] = "observed_open"
verified.loc[target_date, "source_complete"] = True
verified.loc[
    target_date, "observed_open_hours"
] = OPEN_HOURS_PER_DAY

verified_weekly = (
    verified.groupby("week_end_sunday", as_index=False)
    .agg(
        scheduled_open_days=("is_scheduled_open", "sum"),
        observed_open_days=("observed_open", "sum"),
        missing_open_days=("missing_open", "sum"),
        completed_orders=("orders_daily", "sum"),
    )
)
verified_weekly["orders_per_open_day"] = (
    verified_weekly["completed_orders"] /
    verified_weekly["scheduled_open_days"]
)

assert verified["missing_open"].sum() == 0
assert verified["observed_open"].sum() == 9
assert np.isclose(verified["orders_daily"].sum(), 123)
assert np.allclose(
    verified_weekly["completed_orders"].to_numpy(),
    [64, 59]
)
assert np.allclose(
    verified_weekly["orders_per_open_day"].to_numpy(),
    [12.8, 14.75]
)

naive_total_wow = 59/64 - 1
normalized_rate_wow = (59/4)/(64/5) - 1
assert np.isclose(naive_total_wow, -0.078125)
assert np.isclose(normalized_rate_wow, 0.15234375)
print({
    "total_orders_WoW_pct": 100*naive_total_wow,
    "orders_per_open_day_WoW_pct": 100*normalized_rate_wow,
})
~~~

**Kết quả có điều kiện:** Với 14 đơn đã backfill và chứng minh source đầy đủ, tổng đơn tuần 2 **−7,8125%**, rate đơn/open day **+15,234375%**. Hai kết quả không mâu thuẫn vì số ngày mở khác nhau. **Không** gọi đây là tác động causal của đóng cửa thứ Tư; cần lịch sử nhiều kỳ và điều chỉnh weekday/capacity/promotions.

### 11.4. Rolling windows phải theo đúng đơn vị thời gian

~~~python
open_day_series = (
    daily.loc[
        daily["is_scheduled_open"],
        ["local_day", "orders_daily"]
    ]
    .sort_values("local_day")
    .reset_index(drop=True)
)

# 5 scheduled OPEN DAYS, not 5 calendar days.
# A window containing missing-open day yields NaN.
open_day_series["mean_last_5_open_days"] = (
    open_day_series["orders_daily"]
    .rolling(window=5, min_periods=5)
    .mean()
)

assert len(open_day_series) == 9
assert np.isclose(
    open_day_series.loc[4, "mean_last_5_open_days"],
    64/5
)
assert pd.isna(
    open_day_series.loc[8, "mean_last_5_open_days"]
)

print(open_day_series.to_string(index=False))
~~~

**5 scheduled open days** không đồng nghĩa 5 ngày lịch: cửa hàng không mở cuối tuần/10/06, nên cửa sổ trượt đếm các phiên hoạt động đã xác định. Nếu một ngày open thiếu data, không nên để rolling mean bỏ qua rồi ghi đó là 5 open-day average hoàn chỉnh. Khi muốn **7-calendar-day rolling**, dùng một grid khác và phải xử lý missing đúng.

## 12. Thực hành Python: timezone và metric aggregation

### 12.1. Chuyển UTC sang ngày kinh doanh trước khi nhóm

~~~python
event_example = pd.DataFrame({
    "order_id": ["O-102", "O-103"],
    "completed_at_utc": [
        "2026-06-01T17:30:00Z",
        "2026-06-02T10:40:00Z",
    ],
})
event_example["event_time_utc"] = pd.to_datetime(
    event_example["completed_at_utc"],
    utc=True
)
event_example["event_time_local"] = (
    event_example["event_time_utc"]
    .dt.tz_convert(BUSINESS_TZ)
)
event_example["business_date"] = (
    event_example["event_time_local"]
    .dt.strftime("%Y-%m-%d")
)

assert event_example.loc[0, "business_date"] == (
    "2026-06-02"
)
assert event_example.loc[0, "event_time_local"].hour == 0
assert event_example.loc[0, "event_time_local"].minute == 30
print(event_example[[
    "order_id", "event_time_utc",
    "event_time_local", "business_date"
]].to_string(index=False))
~~~

Nếu có hàng triệu orders, nên làm conversion trên timestamp timezone-aware, **không parse từng dòng như timezone naïve**. Với hệ thống lưu nhiều timezones, join đúng timezone ID của **store/market** trước khi convert.

### 12.2. Không lấy trung bình các daily conversion rates để có overall rate

~~~python
conversion_example = pd.DataFrame({
    "local_day": ["2026-06-01", "2026-06-02"],
    "conversions": [1, 9],
    "eligible_sessions": [2, 100],
})
conversion_example["daily_rate"] = (
    conversion_example["conversions"] /
    conversion_example["eligible_sessions"]
)

unweighted_daily_mean = float(
    conversion_example["daily_rate"].mean()
)
aggregate_rate = (
    conversion_example["conversions"].sum() /
    conversion_example["eligible_sessions"].sum()
)
assert np.isclose(unweighted_daily_mean, 0.295)
assert np.isclose(aggregate_rate, 10/102)
print({
    "unweighted_mean_of_daily_rates": unweighted_daily_mean,
    "total_conversion_rate": aggregate_rate,
})
~~~

Một con số **29,5%** và một con số **9,804%** không mâu thuẫn: chúng sử dụng **trọng số và estimand khác nhau**. Với câu hỏi “10/102 opportunities đã chuyển đổi”, dùng **aggregate rate ≈9,804%**.

### 12.3. Tạo daily regular grid nhưng giữ cờ NA

~~~python
# daily was created from the complete business calendar.
daily_index = (
    daily.sort_values("local_day")
    .set_index("local_day")["orders_daily"]
)
assert len(daily_index) == 14
assert daily_index.isna().sum() == 1

# This DOES NOT repair missingness; it only declares daily buckets.
calendar_grid = daily_index.asfreq("D")
assert len(calendar_grid) == 14
assert calendar_grid.isna().sum() == 1

# Resampling can hide the missing day if only SUM is inspected.
naive_week_sum = calendar_grid.resample("W-SUN").sum()
assert np.allclose(naive_week_sum.to_numpy(), [64, 45])
print(naive_week_sum)
~~~

**Báo cáo chính phải đi kèm weekly coverage và completeness** ở mục 11. Dù .asfreq("D") hiển thị đủ mốc, source chưa hoàn chỉnh; dù .resample("W-SUN").sum() trả hai số, tuần 2 chưa thể gọi là tổng cuối cùng.

### 12.4. Cần kiểm tra timestamp order events, không chỉ date aggregate

Ở event grain, nên xác minh:

- **order_id** duy nhất trong phạm vi valid completed orders hoặc có dedup policy.
- **completed_at_utc** timezone-aware và không vượt giờ tương lai vô lý.
- **ingested_at_utc ≥ source emitted time** theo pipeline policy (không đồng nghĩa ≥ completed_at cho mọi hệ thống).
- **local business date** đúng timezone của store.
- **valid order status**, refund/cancellation policy.
- Event ngoài giờ mở có giải thích (kênh online, nhập liệu trễ, sau đóng cửa).

**Không lấy COUNT(*) của order event retries làm completed orders**. Nếu ghi đè dữ liệu theo event-time, phải đảm bảo cùng order không xuất hiện ở cả hai ngày chỉ vì correction timestamp.

## 13. Thực hành R: xây lịch hoạt động và phát hiện ngày thiếu

Phần R sau **độc lập với Python**, sử dụng **base R**. Đầu vào là đúng fixture 14 ngày với 8 open days có dữ liệu. Chạy các đoạn theo thứ tự trong cùng R session.

### 13.1. Khai báo raw observed days và lịch chuẩn

~~~r
STORE_ID <- "STORE-01"
START_DATE <- as.Date("2026-06-01")
END_DATE <- as.Date("2026-06-14")
PLANNED_CLOSURE <- as.Date("2026-06-10")
OPEN_HOURS_PER_DAY <- 8

observed <- data.frame(
  local_day = as.Date(c(
    "2026-06-01", "2026-06-02", "2026-06-03",
    "2026-06-04", "2026-06-05", "2026-06-08",
    "2026-06-09", "2026-06-12"
  )),
  completed_orders = c(10, 12, 14, 13, 15, 11, 16, 18),
  store_id = rep(STORE_ID, 8),
  source_complete = rep(TRUE, 8),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(observed) == 8L,
  !anyDuplicated(observed$local_day),
  all(observed$completed_orders >= 0),
  all(observed$source_complete),
  sum(observed$completed_orders) == 109
)

calendar <- data.frame(
  local_day = seq.Date(
    from = START_DATE, to = END_DATE, by = "day"
  ),
  store_id = rep(STORE_ID, 14),
  stringsAsFactors = FALSE
)

# In base R: Sunday = 0, Monday = 1, ..., Saturday = 6.
calendar$weekday_sun0 <- as.POSIXlt(
  calendar$local_day
)$wday
calendar$is_weekday <- calendar$weekday_sun0 %in% 1:5
calendar$is_special_closed <- (
  calendar$local_day == PLANNED_CLOSURE
)
calendar$is_scheduled_open <- (
  calendar$is_weekday & !calendar$is_special_closed
)
calendar$scheduled_open_hours <- ifelse(
  calendar$is_scheduled_open, OPEN_HOURS_PER_DAY, 0
)

stopifnot(
  nrow(calendar) == 14L,
  sum(calendar$is_weekday) == 10L,
  sum(calendar$is_special_closed) == 1L,
  sum(calendar$is_scheduled_open) == 9L,
  sum(!calendar$is_scheduled_open) == 5L,
  sum(calendar$scheduled_open_hours) == 72
)
print(calendar)
~~~

### 13.2. LEFT JOIN, không dùng merge làm nhân dòng

~~~r
daily <- merge(
  calendar, observed,
  by = c("store_id", "local_day"),
  all.x = TRUE, sort = TRUE
)

stopifnot(
  nrow(daily) == 14L,
  !anyDuplicated(daily[, c("store_id", "local_day")]),
  all(is.na(
    daily$completed_orders[!daily$is_scheduled_open]
  ))
)

# Missing source_complete is not TRUE.
source_confirmed <- (
  daily$source_complete %in% TRUE
)
daily$observed_open <- (
  daily$is_scheduled_open &
  source_confirmed &
  !is.na(daily$completed_orders)
)
daily$missing_open <- (
  daily$is_scheduled_open & !daily$observed_open
)

# Structural zero for scheduled closed dates ONLY.
daily$orders_daily <- ifelse(
  daily$is_scheduled_open,
  daily$completed_orders,
  0
)
daily$data_state <- ifelse(
  !daily$is_scheduled_open,
  "scheduled_closed",
  ifelse(
    daily$observed_open,
    "observed_open",
    "missing_open"
  )
)
daily$observed_open_hours <- ifelse(
  daily$observed_open, OPEN_HOURS_PER_DAY, 0
)

stopifnot(
  sum(daily$observed_open) == 8L,
  sum(daily$missing_open) == 1L,
  sum(daily$data_state == "scheduled_closed") == 5L,
  sum(is.na(daily$orders_daily)) == 1L,
  sum(daily$orders_daily, na.rm = TRUE) == 109,
  sum(daily$observed_open_hours) == 64,
  is.na(
    daily$orders_daily[
      daily$local_day == as.Date("2026-06-11")
    ]
  )
)
print(daily[, c(
  "local_day", "is_scheduled_open",
  "orders_daily", "data_state"
)])
~~~

**Số dòng giữ nguyên 14** là một kiểm tra chống JOIN fanout. Nếu merge tạo 15 hoặc 20 dòng, phải điều tra khóa dữ liệu quan sát/schedule; không sửa bằng cách cộng rồi bỏ duplicates tùy ý.

### 13.3. Set difference theo lịch

~~~r
expected_dates <- as.character(
  calendar$local_day[calendar$is_scheduled_open]
)
observed_dates <- as.character(observed$local_day)

missing_dates <- setdiff(
  expected_dates, observed_dates
)
unexpected_dates <- setdiff(
  observed_dates, expected_dates
)
stopifnot(
  length(expected_dates) == 9L,
  length(observed_dates) == 8L,
  identical(missing_dates, "2026-06-11"),
  length(unexpected_dates) == 0L,
  abs(length(observed_dates)/length(expected_dates) -
      8/9) < 1e-12
)
print(list(
  missing_scheduled_open_dates = missing_dates,
  unexpected_dates = unexpected_dates,
  open_day_coverage = 8/9
))
~~~

Không nên chỉ xem **diff(observed dates)** rồi kết luận ngày 10/06 và 11/06 đều mất dữ liệu. 10/06 là **đóng theo business calendar**, 11/06 là **missing open day**; khác nhau về mẫu số, quy trách nhiệm và cách xử lý.

## 14. Thực hành R: tuần hoàn chỉnh, backfill và timezone

### 14.1. Định nghĩa tuần kết thúc Chủ nhật

Trong **base R**, **wday=0** là Chủ nhật. Khoảng ngày cần cộng để đến Chủ nhật gần nhất không trước ngày hiện tại:

\[
\mathrm{offset}=(7-\mathrm{weekday}_{Sun0})\bmod7.
\]

Với thứ Hai weekday=1, offset=6; với Chủ nhật weekday=0, offset=0.

~~~r
daily$week_end_sunday <- (
  daily$local_day +
  ((7L - daily$weekday_sun0) %% 7L)
)
stopifnot(
  length(unique(daily$week_end_sunday)) == 2L,
  all(sort(unique(daily$week_end_sunday)) ==
        as.Date(c("2026-06-07", "2026-06-14")))
)

make_weekly <- function(x) {
  wk_inputs <- data.frame(
    week_end_sunday = x$week_end_sunday,
    calendar_days = rep(1L, nrow(x)),
    scheduled_open_days = as.integer(x$is_scheduled_open),
    observed_open_days = as.integer(x$observed_open),
    missing_open_days = as.integer(x$missing_open),
    observed_orders = ifelse(
      is.na(x$orders_daily), 0, x$orders_daily
    ),
    scheduled_open_hours = x$scheduled_open_hours,
    observed_open_hours = x$observed_open_hours
  )

  w <- aggregate(
    wk_inputs[, -1],
    by = list(
      week_end_sunday = wk_inputs$week_end_sunday
    ),
    FUN = sum
  )
  w <- w[order(w$week_end_sunday), ]
  rownames(w) <- NULL

  w$coverage <- (
    w$observed_open_days / w$scheduled_open_days
  )
  w$complete_week_orders <- ifelse(
    w$missing_open_days == 0,
    w$observed_orders,
    NA_real_
  )
  w$orders_per_observed_open_day <- (
    w$observed_orders / w$observed_open_days
  )
  w
}

weekly <- make_weekly(daily)
stopifnot(
  nrow(weekly) == 2L,
  all(weekly$calendar_days == c(7, 7)),
  all(weekly$scheduled_open_days == c(5, 4)),
  all(weekly$observed_open_days == c(5, 3)),
  all(weekly$missing_open_days == c(0, 1)),
  all(weekly$observed_orders == c(64, 45)),
  all(abs(weekly$coverage - c(1, .75)) < 1e-12),
  weekly$complete_week_orders[1] == 64,
  is.na(weekly$complete_week_orders[2])
)
print(weekly)
~~~

**Không dùng observed_orders=45 ở tuần 2 như final 7-day weekly total**. Đây chỉ là số **đã biết trong một tuần có 1 scheduled open day thiếu dữ liệu**.

### 14.2. Kiểm tra exposure của số đã quan sát

~~~r
stopifnot(
  abs(weekly$orders_per_observed_open_day[1] -
      12.8) < 1e-12,
  abs(weekly$orders_per_observed_open_day[2] -
      15.0) < 1e-12,
  all(weekly$observed_open_hours == c(40, 24))
)

print(data.frame(
  week_end_sunday = weekly$week_end_sunday,
  observed_orders = weekly$observed_orders,
  coverage = weekly$coverage,
  orders_per_observed_open_day =
    weekly$orders_per_observed_open_day
))
~~~

Tỷ lệ đơn/ngày từ **các ngày đủ dữ liệu** không tự đại diện cho ngày missing. Trong một báo cáo chính thức, hãy gắn nhãn **incomplete** hoặc đợi source watermark trưởng thành trước khi so tuần.

### 14.3. Tình huống backfill được xác minh: 11/06 có 14 đơn

~~~r
# SEPARATE HYPOTHETICAL VERIFIED-BACKFILL SCENARIO.
verified <- daily
target <- verified$local_day == as.Date("2026-06-11")
stopifnot(sum(target) == 1L, verified$missing_open[target])

verified$completed_orders[target] <- 14
verified$orders_daily[target] <- 14
verified$source_complete[target] <- TRUE
verified$observed_open[target] <- TRUE
verified$missing_open[target] <- FALSE
verified$data_state[target] <- "observed_open"
verified$observed_open_hours[target] <- OPEN_HOURS_PER_DAY

after_backfill <- make_weekly(verified)

stopifnot(
  sum(verified$missing_open) == 0L,
  sum(verified$observed_open) == 9L,
  sum(verified$orders_daily) == 123,
  all(after_backfill$observed_orders == c(64, 59)),
  all(after_backfill$scheduled_open_days == c(5, 4)),
  all(after_backfill$observed_open_days == c(5, 4)),
  all(after_backfill$missing_open_days == c(0, 0)),
  all(abs(after_backfill$coverage-c(1,1)) < 1e-12),
  all(abs(
    after_backfill$orders_per_observed_open_day -
    c(12.8, 14.75)
  ) < 1e-12)
)

total_wow <- 59/64 - 1
open_day_rate_wow <- (59/4)/(64/5) - 1
stopifnot(
  abs(total_wow - (-.078125)) < 1e-12,
  abs(open_day_rate_wow - .15234375) < 1e-12
)
print(c(
  total_orders_wow_pct = 100*total_wow,
  orders_per_open_day_wow_pct = 100*open_day_rate_wow
))
~~~

**Không thay đổi bảng raw dữ liệu thiếu từ đầu bài bằng phép gán 14 không có chứng cứ.** Mã dùng bản sao và chú thích rõ đây là **scenario after verified backfill**. Trong phân tích thật, log thời gian backfill, source transaction IDs và version báo cáo phải được lưu.

### 14.4. Timezone conversion trong base R

~~~r
event_utc <- as.POSIXct(
  "2026-06-01 17:30:00",
  format = "%Y-%m-%d %H:%M:%S",
  tz = "UTC"
)
event_local_str <- format(
  event_utc,
  format = "%Y-%m-%d %H:%M:%S",
  tz = "Asia/Ho_Chi_Minh"
)
business_date_str <- format(
  event_utc,
  format = "%Y-%m-%d",
  tz = "Asia/Ho_Chi_Minh"
)

stopifnot(
  identical(event_local_str, "2026-06-02 00:30:00"),
  identical(business_date_str, "2026-06-02")
)
print(c(
  event_utc = format(event_utc, tz = "UTC"),
  event_local = event_local_str,
  business_date = business_date_str
))
~~~

**Không định dạng về ngày UTC trước rồi đổi timezone**. Thứ tự đúng là giữ instant UTC, convert sang timezone business, rồi lấy local date.

### 14.5. Kiểm tra trung bình tỷ lệ có trọng số trong R

~~~r
day_rates <- data.frame(
  conversions = c(1, 9),
  eligible_sessions = c(2, 100)
)
day_rates$rate <- (
  day_rates$conversions/day_rates$eligible_sessions
)

macro_daily_avg <- mean(day_rates$rate)
overall_rate <- (
  sum(day_rates$conversions) /
  sum(day_rates$eligible_sessions)
)
stopifnot(
  abs(macro_daily_avg-.295) < 1e-12,
  abs(overall_rate-(10/102)) < 1e-12
)
print(c(
  unweighted_daily_mean = macro_daily_avg,
  aggregate_conversion_rate = overall_rate
))
~~~

Giống Python, conversion rate của toàn bộ 102 sessions là **≈9,804%**, không phải trung bình đơn giản 29,5% của hai daily rates có denominators khác nhau.

## 15. Kiểm tra chất lượng dữ liệu trước khi mô hình hóa thời gian

### 15.1. Danh mục kiểm tra theo mức độ nghiêm trọng

| Lỗi | Mẫu kiểm tra | Hành động |
| --- | --- | --- |
| **Duplicate timestamp/entity key** | Đếm store×day có >1 dòng sau aggregate | Quarantine, sửa grain/joins |
| **Out-of-calendar events** | Event thuộc ngày scheduled closed | Kiểm tra cửa hàng mở đột xuất, kênh online, timezone, status |
| **Missing expected slots** | Expected calendar trừ observed | Sửa source/backfill hoặc flag incomplete |
| **Unexpected negative count** | Orders <0 không theo reversal policy | Kiểm tra sign/reversal/grain |
| **Data freshness** | Watermark chưa qua period end | Không công bố kỳ complete |
| **Mixed timezones** | UTC vs local bị lẫn | Chuẩn hóa timestamp+site TZ |
| **Frequency regime change** | Logger chuyển 15 phút→1 giờ | Version measurement frequency, đánh dấu structural break |
| **Partial week/month** | Đầu/cuối extract nằm giữa period | Không so raw total với full period |
| **Inconsistent business calendar** | Weekend/holiday khác sites | Join đúng site/market calendar version |
| **Status confusion** | Closed=missing=zero | Định nghĩa 3–4 trạng thái riêng |
| **Wrong aggregation** | Mean rates, sum stocks | Chọn sum/last/weighted mean theo metric |
| **Late corrections** | Orders tháng trước đến muộn | Restatement/as-reported policy |
| **Currency/accounting mismatch** | USD+VND, recognition khác | FX/currency/metric contract |
| **Identity fanout** | JOIN orders×shifts/tickets | Aggregate đúng grain trước JOIN |

### 15.2. Tỷ lệ coverage cần nhiều tầng

Đối với store-day:

1. **Calendar coverage:** có đủ ngày lịch trong calendar dimension?
2. **Scheduled-slot coverage:** có đủ 9 open days theo lịch?
3. **Observed-source coverage:** 8/9 open days có data verified.
4. **Event completeness:** trên 8 ngày đã quan sát, có đủ mọi completed orders không?
5. **Metric-definition coverage:** cancellations, delayed completions, refunds, order statuses đã chuẩn hóa?

**8/9 open days observed không bảo đảm 109 orders đã bao gồm 100% giao dịch trong 8 ngày.** Một ngày có record count nhưng pipeline chỉ gửi 70% events vẫn bị thiếu. Ngược lại, một ngày có số 0 thật chỉ đáng tin khi **source complete**.

### 15.3. Lịch vận hành có thể thay đổi ngoài kế hoạch

Giả sử đóng cửa đột xuất 11/06 do outage. Trạng thái không nên đơn giản chuyển từ **missing_open** sang **scheduled_closed** sau khi thấy không có đơn:

- **Planned calendar:** 11/06 đáng lẽ mở.
- **Actual operation:** có thể đóng bất thường.
- **Data collection:** source có đầy đủ không?
- **Business outcome:** số đơn bằng 0 do đóng cửa hay chưa biết?

Nếu chứng minh outage, nên giữ **planned_open=true**, **actual_open=false**, **closure_reason=outage** trong data model, giúp phân tích **lost capacity** và không che sự cố như lịch nghỉ bình thường.

### 15.4. Một sự cố thời gian có thể tạo structural break giả

Nếu trước tháng 6, hệ thống ghi completed orders theo **UTC date**, sau tháng 6 chuyển sang **ICT date**, biểu đồ daily có thể có bước nhảy hoặc dịch phase dù nhu cầu không đổi. Nếu source đổi từ **order created_at** sang **completed_at**, series cũng không còn cùng định nghĩa.

**Trước khi kiểm tra stationarity, ACF/PACF, seasonality hoặc forecast**, cần audit **metric/timezone/cadence change log**. Mô hình không tự biết một structural break đến từ thay đổi instrumentation.

## 16. Thiết kế dữ liệu production: calendar là một bảng có phiên bản

### 16.1. Các bảng và grain phù hợp

| Bảng | Grain | Khóa / field tối thiểu | Vai trò |
| --- | --- | --- | --- |
| **order_events** | Một sự kiện trạng thái đơn | event_id, order_id, event_time_utc, ingested_at_utc | Lưu thông tin nguồn, cần dedup và policy trạng thái |
| **order_facts** | Một order đã chuẩn hóa | order_id, store_id, completed_at_utc, valid_flag | Đếm unique completed orders |
| **store_timezone_history** | Một store × khoảng hiệu lực | store_id, timezone_id, valid_from, valid_to | Chuyển đúng timezone theo lịch sử |
| **business_calendar_day** | **Một store × một local date** | store_id, local_date, planned_open, planned_hours, calendar_version | Expected operating slots |
| **store_actual_operations** | Một store × ngày/ca | store_id, local_date, actual_open, outage_reason | Phân biệt kế hoạch và vận hành thực |
| **source_day_completeness** | Một store × local date × source | store_id, local_date, watermark, complete_flag, cutoff | Biết khi nào không có record nghĩa là zero |
| **orders_store_day** | **Một store × một local date** | store_id, local_date, completed_orders | Daily count đã dedup |
| **report_week** | Một calendar definition × một week | calendar_id, week_start, week_end_exclusive, label | Kiểm soát weekly boundaries |
| **analytics_store_day** | **Một store × local date × metric version** | planned_open, source_complete, count_or_NA, data_status | Bảng chính để quality và aggregations |

Một ngày kinh doanh có thể có nhiều **shifts** nhưng nếu metric là store-day total thì phải aggregate đến **store×day** trước khi JOIN. Một store có nhiều zones/products cũng cần khóa product/channel tương ứng; không lấy dữ liệu kênh online 24/7 rồi áp lịch đóng quầy.

### 16.2. Vì sao không JOIN raw order và raw shift trực tiếp?

**Tình huống độc lập:** STORE-01 có 4 orders trong một ngày và 3 staff-shift records. JOIN orders × shifts theo store_id+day tạo **4×3=12 rows**. Nếu SUM tiền từ bảng đó, revenue bị **nhân 3**, nếu COUNT shifts bị **nhân 4**.

Giải pháp:

1. Aggregate order facts về **một store×day**.
2. Aggregate shifts thành **open hours hoặc labor hours ở store×day**.
3. JOIN hai bảng **đã aggregate**, validate uniqueness.
4. So count/revenue với nguồn độc lập sau join.

### 16.3. Khóa ngày local riêng với timestamp event

Gợi ý schema ngày:

| Column | Kiểu / mô tả |
| --- | --- |
| **store_id** | Stable business key |
| **local_date** | DATE, không tự suy từ UTC bằng CAST nếu timezone site khác UTC |
| **timezone_id** | IANA timezone ID có hiệu lực cho store |
| **planned_open** | Boolean |
| **planned_open_hours** | Số giờ lịch đã duyệt |
| **actual_open_hours** | Giờ thực sau sự cố hoặc mở bù |
| **calendar_version** | Version lịch kế hoạch |
| **source_complete** | Boolean/unknown từ nguồn giám sát ingestion |
| **source_watermark_utc** | Event-time watermark |
| **completed_orders** | Integer count hoặc NULL nếu chưa xác minh |
| **data_status** | observed_positive, observed_zero, closed, missing, conflict |
| **metric_version** | Rule order eligible và thời điểm hoàn tất |
| **published_at, restated_at** | Audit báo cáo |

**Không gán local_date cùng timezone của người xem dashboard**: đơn ở chi nhánh Hà Nội phải theo lịch kinh doanh được duyệt của chi nhánh, dù người mở dashboard đang ở London.

### 16.4. SQL mẫu: kết hợp calendar và số liệu đầy đủ

**Điều kiện đầu vào:** Bảng **orders_store_day** đã có **một hàng/store×local_day** nếu có completed orders hợp lệ; bảng **source_day_completeness** có một hàng/store×day và complete_flag=1 chỉ khi source thật sự đầy đủ. **Business calendar** cũng unique store×day. SQL sau là **pseudocode gần chuẩn**, có thể cần sửa hàm ngày theo warehouse.

~~~sql
WITH calendar_scope AS (
    SELECT
        store_id,
        local_date,
        week_end_sunday,
        planned_open,
        planned_open_hours,
        calendar_version
    FROM business_calendar_day
    WHERE store_id = 'STORE-01'
      AND local_date >= DATE '2026-06-01'
      AND local_date < DATE '2026-06-15'
),
joined AS (
    SELECT
        c.store_id,
        c.local_date,
        c.week_end_sunday,
        c.planned_open,
        c.planned_open_hours,
        c.calendar_version,
        s.complete_flag AS source_complete,
        o.completed_orders
    FROM calendar_scope AS c
    LEFT JOIN source_day_completeness AS s
      ON c.store_id = s.store_id
     AND c.local_date = s.local_date
    LEFT JOIN orders_store_day AS o
      ON c.store_id = o.store_id
     AND c.local_date = o.local_date
),
daily_quality AS (
    SELECT
        *,
        CASE
            WHEN planned_open = 0
                 AND COALESCE(completed_orders, 0) > 0
                THEN 'conflict'
            WHEN planned_open = 0
                THEN 'scheduled_closed'
            WHEN source_complete = 1
                 AND COALESCE(completed_orders, 0) = 0
                THEN 'observed_zero'
            WHEN source_complete = 1
                 AND completed_orders > 0
                THEN 'observed_positive'
            ELSE 'missing_open'
        END AS data_status,
        CASE
            WHEN planned_open = 0
                 AND COALESCE(completed_orders, 0) > 0
                THEN NULL
            WHEN planned_open = 0
                THEN 0
            WHEN source_complete = 1
                THEN COALESCE(completed_orders, 0)
            ELSE NULL
        END AS verified_orders
    FROM joined
)
SELECT
    store_id,
    week_end_sunday,
    COUNT(*) AS calendar_days,
    SUM(CASE WHEN planned_open = 1
             THEN 1 ELSE 0 END) AS expected_open_days,
    SUM(CASE WHEN planned_open = 1
              AND data_status IN (
                  'observed_zero', 'observed_positive'
              )
             THEN 1 ELSE 0 END) AS verified_open_days,
    SUM(CASE WHEN data_status IN (
                 'missing_open', 'conflict'
             ) THEN 1 ELSE 0 END) AS unresolved_days,
    SUM(verified_orders) AS observed_orders_so_far
FROM daily_quality
GROUP BY store_id, week_end_sunday
ORDER BY week_end_sunday;
~~~

**Lưu ý quan trọng:** SQL dùng **SUM(verified_orders)** để đưa ra **observed orders so far**, không phải weekly total được phép công bố. Khi **unresolved_days >0**, dashboard phải gắn **incomplete** và để **final_weekly_orders = NULL**. Có thể thêm cột final bằng CASE theo trạng thái sau khi tổng hợp.

Nếu source calendar có **NULL planned_open**, không được tự coi bằng 0 (đóng) hoặc 1 (mở). Cần QA calendar missing riêng.

### 16.5. Đối soát kỳ đầy đủ không chỉ dựa trên SUM

Một chuỗi kiểm tra:

1. **Calendar row count**: đúng 14 store-days, không trùng.
2. **Calendar business rule**: 9 scheduled open days, 5 planned closed.
3. **Completeness**: verified 8/9, một missing 11/06.
4. **Orders source**: 8 verified days tổng 109, đối chiếu order facts đã dedup.
5. **Out-of-calendar events**: không có orders hợp lệ khi business thực sự đóng trong fixture.
6. **Week report**: 01–07/06 known 64/5 complete; 08–14/06 known 45/3 nhưng thiếu 1/4 open days.
7. **Restatement**: nếu có backfill xác thực 14 orders ở 11/06, cập nhật kỳ với version và date; final 123 orders, tuần 2 59.

**Không bỏ bước 3 rồi nhảy từ tổng source 109 sang mô hình dự báo.**

### 16.6. Các kênh có lịch khác nhau

Một thương hiệu có thể có:

- **Website:** nhận orders mọi ngày.
- **Cửa hàng vật lý:** có business calendar theo địa điểm.
- **Warehouse:** xuất hàng thứ Hai–thứ Bảy.
- **Customer service:** 8:00–22:00 cả tuần, khác market.
- **Finance settlement:** ngày ngân hàng, nghỉ lễ riêng.

Nếu phân tích conversion từ online visit sang completed delivery, cần định nghĩa **event date vs fulfillment date** và các **lag/censoring windows**. Một đơn tạo Chủ nhật nhưng giao thứ Hai không phải một lỗi dữ liệu.

## 17. Lập báo cáo chất lượng và quyết định sử dụng chuỗi

### 17.1. Scorecard dữ liệu fixture

| Kiểm tra | Kết quả hiện tại | Đánh giá |
| --- | --- | --- |
| Daily calendar có đủ ngày? | **14/14** | Đạt về cấu trúc |
| Scheduled open days | **9** | Đúng lịch giả định |
| Observed open days | **8/9** | **Chưa đầy đủ** |
| Missing scheduled open | **11/06/2026** | Cần điều tra |
| Planned special closure | **10/06/2026** | Không tính là missing |
| Scheduled closed weekends | **4 ngày** | Không tính là missing |
| Verified observed orders | **109** | Chỉ là subtotal đã biết |
| Tuần 1 status | **5/5 open days complete** | Có thể báo total 64 |
| Tuần 2 status | **3/4 open days complete** | **Không được báo final total** |
| Business timezone | **Asia/Ho_Chi_Minh** | Cần giữ thống nhất |
| Data freshness/watermark | **Chưa có dữ liệu thực để xác minh** | Không tự tuyên bố complete |

**Thông điệp cho lãnh đạo trước backfill:** “Tuần 2 đang thiếu dữ liệu thứ Năm 11/06; tổng đơn đã ghi nhận 45 không thể so trực tiếp với 64 của tuần 1. Cần đối soát trước khi kết luận xu hướng.”

### 17.2. Quyết định trên ba cấp độ

| Data status | Có thể làm gì? | Chưa nên làm gì? |
| --- | --- | --- |
| **Complete và calendar đúng** | So trend, aggregate, xây features, cân nhắc model | Coi correlation là causality |
| **Incomplete nhưng biết missing slots** | Báo coverage, đối soát, scenario có nhãn, kiểm thử pipeline | Báo final decline/growth không caveat |
| **Unknown calendar/timezone** | Xây data contract, kiểm tra nguồn, quarantine dữ liệu | Forecast chính thức hoặc KPI performance |

Trong bài này, trước backfill chỉ có thể nói **tổng đã ghi nhận 109** trên 8 ngày đủ dữ liệu, **calendar coverage 8/9**, và **tuần 2 incomplete**. Chỉ sau một backfill được xác minh có thể công bố **123 và so sánh tuần 1/tuần 2** ở mức số học.

### 17.3. Các bên cần xác nhận

| Vai trò | Câu hỏi |
| --- | --- |
| **Operations/Store manager** | Cửa hàng thực sự mở ngày nào, có thay đổi giờ hoặc đóng bất thường? |
| **Data Engineering** | Dữ liệu 11/06 có mất, trễ, hay watermark chưa qua? |
| **Analytics** | Grain, timezone, expected slots, coverage, normalization? |
| **Finance/Revenue Ops** | Đơn hoàn tất và refunds có chốt theo event date hay accounting date? |
| **Product** | Online orders có phát sinh khi cửa hàng đóng không? |
| **Leadership** | Cần quyết định theo day, week hay month; acceptable lateness và risk? |

### 17.4. Một mẫu kết luận không vượt quá chứng cứ

> “Trong khoảng 1–14/6/2026, STORE-01 có 14 ngày lịch, 9 ngày dự kiến mở theo lịch nội bộ và 5 ngày đóng theo kế hoạch. Dữ liệu nguồn hiện chỉ xác nhận 8/9 ngày mở, còn thiếu ngày 11/6. Vì vậy **109 orders là tổng đã ghi nhận**, không phải tổng chắc chắn của cả hai tuần; **45 orders ở tuần thứ hai là số chưa hoàn chỉnh**. Không nên kết luận doanh số tuần 2 giảm gần 30% trước khi xử lý dữ liệu thiếu. Nếu đối soát độc lập xác nhận ngày 11/6 có 14 đơn, tổng hai tuần là 123, tuần 2 có 59 so với 64 ở tuần 1 (−7,81% về tổng), nhưng bình quân trên mỗi ngày mở tăng từ 12,8 lên 14,75 (+15,23%); các tỷ lệ này vẫn cần xem weekday mix, promotions và capacity trước khi đưa ra giải thích nhân quả.”

Mẫu báo cáo nêu rõ **đâu là actual observed**, **đâu là scenario có điều kiện** và **đâu là giả định chưa được kiểm chứng**.

## 18. Sai lầm thường gặp và cách phát hiện

| Sai lầm | Tác hại | Cách làm đúng |
| --- | --- | --- |
| **Dùng ngày UTC cho KPI ngày địa phương** | Đưa orders qua sai ngày/week | Convert UTC timestamp→store timezone→local date |
| **Gọi mọi timestamp cách nhau khác 1 ngày là lỗi** | Business days có weekend/holiday gaps | So observed với business calendar đã duyệt |
| **Gọi mọi gap là zero sales** | Giấu ingestion outage và giảm KPI giả | Missing open giữ NA, kiểm tra source completeness |
| **Gọi scheduled closed là missing** | Coverage thấp sai, false alarms | Exclude ngày đóng khỏi expected open slots |
| **Gọi scheduled closed là observed zero open day** | Hạ orders/open day sai | Đánh dấu outside exposure population |
| **Coi một record có mặt là cả ngày đầy đủ** | Partial ingestion vẫn bị thiếu | Dùng watermark/source completeness |
| **Fill 0 trước khi tính coverage** | Mất cờ missing không thể phục hồi | Tạo data_state và kiểm tra trước imputation |
| **Bỏ toàn bộ ngày 0 thật khỏi bảng** | Tăng average/order rate giả | Giữ 0 thật trong expected open days |
| **Lấy business days Mon–Fri làm lịch cho mọi store** | Bỏ ngày mở bù hoặc tính ngày nghỉ sai | Site/market calendar versioned |
| **Coi 10/06 trong fixture là lễ chính thức** | Bịa ra business context | Đây là closure nội bộ giả định, không phải lịch nhà nước |
| **Không kiểm tra store timezone lịch sử** | DST/relocation gây lệch ngày | IANA zone ID + valid-from/to |
| **Dùng epoch milliseconds như seconds** | Timestamp ra năm sai, misbucket | Xác minh đơn vị thời gian nguồn |
| **Dùng timestamp naïve như UTC vô điều kiện** | Sai offset | Xác nhận source timezone và localization policy |
| **Nhầm timezone offset cố định với timezone có DST** | Sai các ngày 23/25 giờ | Convert theo IANA timezone |
| **Coi tuần kết thúc Chủ nhật giống ISO week ID** | Sai nhãn gần năm mới | Lưu week_start/end và calendar_version |
| **Cộng MRR snapshots qua 7 ngày** | Tạo doanh thu giả | Closing stock snapshot hoặc time-weight theo mục tiêu |
| **Tính mean của daily conversion rates** | Sai aggregate rate khi n khác nhau | Tổng conversions/tổng opportunities |
| **Cộng cumulative sensor counters** | Nhân sai lượng sử dụng | Dùng counter differences, kiểm tra reset |
| **Resample rồi coi weekly sum là complete** | Pandas/R thường bỏ NA khi sum | Aggregate cả missing_open_days và coverage |
| **So tuần bị thiếu với tuần đủ để báo −30%** | Kết luận giảm giả | Đợi backfill hoặc gắn incomplete |
| **So total tuần 5 ngày với tuần 4 ngày và bỏ qua exposure** | Calendar-effect confounding | Báo orders/open day/hours và weekday mix |
| **Dùng weekly average từ 3/4 ngày để suy toàn tuần** | Selection bias do missingness | Phân biệt observed subset với scheduled full period |
| **Interpolate orders count như sensor** | Tạo đơn không có chứng cứ | Chỉ báo estimate có uncertainty nếu thật sự cần |
| **Forward-fill daily orders** | Sao chép đơn ngày trước sang ngày sau | Flow count không phải stock |
| **JOIN raw orders×shifts theo ngày** | Nhân số đơn và giờ mở | Aggregate từng bảng về store×day trước |
| **Đếm duplicate order events là orders riêng** | Overcount KPI | Unique order_id, event status/effective policy |
| **Dùng ngày ingestion thay completed date** | Mã hóa lag là seasonality | Chọn event time theo metric contract |
| **Không ghi watermark hoặc data cutoff** | Số đã công bố thay đổi bất ngờ | Version snapshot, preliminary/final/restated |
| **Không phân biệt planned vs actual closure** | Che outage như nghỉ bình thường | Hai biến riêng và reason code |
| **Gọi tăng orders/open day là tác động chiến dịch** | Calendar/rate change không suy causal effect | Kiểm tra confounders, thiết kế causal nếu cần |
| **Dùng p-value để kiểm tra 8/9 là 88,89%** | Chỉ là identity số học | Data QA; inference cho estimand khác |
| **Bỏ privacy của order/customer raw data** | Lộ dữ liệu nhạy cảm | Aggregate, role-based access, data minimization |

## 19. Checklist thực hành theo quy trình

### 19.1. Trước khi phân tích

- [ ] Chốt **câu hỏi kinh doanh**: tổng đơn ngày, orders/open day, load/hour, doanh thu hay MRR snapshot?
- [ ] Chốt **grain**: event/order, store×day, store×week hoặc subscription×month.
- [ ] Chốt **event timestamp** nào: created/paid/completed/canceled và timezone nguồn.
- [ ] Chốt **IANA timezone** theo store/market và timezone history.
- [ ] Chốt **calendar type**: calendar days, business days, holiday, shift, ISO/fiscal week, 4-4-5.
- [ ] Chốt **expected cadence**, nguồn lịch, version, planned vs actual operation.
- [ ] Chốt **nửa mở [start,end)** và cách gắn tuần/tháng.
- [ ] Xác nhận **source completeness, ingestion watermark và độ trễ nhận dữ liệu**.
- [ ] Định nghĩa missing, observed zero, closed, preliminary, conflict.
- [ ] Biết rõ **đơn vị metric, eligibility và denominator exposure**.

### 19.2. Khi dựng chuỗi

- [ ] Tạo **calendar spine đầy đủ 14 ngày**, không bắt đầu từ ngày có event đầu tiên rồi coi đó là lịch đầy đủ.
- [ ] Xác nhận **10 weekdays, 1 special closure, 4 weekends, 9 scheduled open days** trong fixture.
- [ ] Aggregate raw orders về **store×local day**, dedup order_id trước khi JOIN.
- [ ] Kiểm tra **unique store×day** ở daily table.
- [ ] LEFT JOIN lên calendar theo store+local_date, không INNER JOIN làm biến mất expected missing dates.
- [ ] Giữ **11/06/2026 = missing_open**, không tự fill0.
- [ ] Giữ **10/06/2026 và bốn ngày cuối tuần = scheduled_closed**, không đếm là missing open.
- [ ] Flag event ngoài planned schedule để điều tra trước khi gán 0/loại bỏ.
- [ ] Chuyển timezone **trước khi lấy local date**.
- [ ] Kiểm tra event time vs ingested_at và source data maturity.

### 19.3. Khi tổng hợp và so sánh

- [ ] Tính coverage = **8/9≈88,89%** theo scheduled open dates.
- [ ] Tuần 1 **5/5 observed, 64 orders**.
- [ ] Tuần 2 **3/4 observed, 45 known orders**, phải flag incomplete.
- [ ] **Không báo observed 45 là final total**.
- [ ] Dùng đúng phép SUM/weighted rate/last snapshot cho từng metric.
- [ ] Có số **scheduled open days/hours**, observed open days/hours và weekday mix.
- [ ] Chỉ sau backfill verified 14 orders ở 11/06, công bố tuần 2 = **59**, cả hai tuần = **123**.
- [ ] Đặt label rõ: **−7,8125% total weekly orders**, **+15,234375% orders/open day** trong scenario đầy đủ.
- [ ] Không coi sự khác biệt rate do calendar là causal impact của bất kỳ hành động nào.
- [ ] Đối chiếu total orders với order facts/transaction ledger độc lập.

### 19.4. Khi công bố và đưa vào mô hình

- [ ] Hiển thị **completeness badge/status**, không chỉ KPI.
- [ ] Thể hiện **preliminary vs final** và restatement khi có backfill.
- [ ] Không đưa missing-open imputed zero vào training như actual.
- [ ] Feature calendar có **weekday, holiday/closure, open hours, fiscal period** với version.
- [ ] Train/test split theo thời gian, tránh dùng thông tin tương lai để fill dữ liệu quá khứ.
- [ ] Kiểm tra thay đổi cadence/timezone/metric definition theo lịch sử.
- [ ] Khi đưa vào forecast, đánh giá lượng dữ liệu còn thiếu và scenario sensitivity.
- [ ] Nếu dữ liệu nhạy cảm, chỉ chia sẻ aggregate theo quyền và chính sách retention.
- [ ] Ghi rõ **ngày/giờ cutoff, currency/units, metric_version và calendar_version**.
- [ ] Có owner để xác nhận ngày đóng, nguồn completeness và chính sách công bố.

## 20. Khi nào đủ điều kiện chuyển sang mô hình chuỗi thời gian?

### 20.1. Điều kiện tối thiểu, không phải ngưỡng cứng chung cho mọi sản phẩm

Một chuỗi có thể sẵn sàng hơn khi:

- **Tần suất quan sát và lịch kỳ vọng** được mô tả chính xác.
- Khoảng thời gian train/test đủ dài để bao quát seasonality cần nghiên cứu.
- Số missing slots và chất lượng missing được biết; có policy xử lý trong mô hình.
- Có **calendar features** (weekday, holidays, special openings, open hours).
- Outcome được định nghĩa nhất quán theo event time, metric_version và timezone.
- Các period cuối được **mature**, tránh right-censoring dữ liệu mới.
- Không có step change trong tracking chưa được ghi chú.
- Có baseline và backtesting phù hợp với **forecast horizon**.

Trong fixture chỉ có **hai tuần**, lại một ngày missing; **chưa đủ để khẳng định seasonality hàng năm** hoặc triển khai forecast tin cậy. Đây là bài về **đặt nền trục thời gian**, chưa phải bài chọn ARIMA/ETS/Prophet hay mô hình dự báo.

### 20.2. Tránh data leakage khi impute

Nếu bạn dùng số liệu tương lai để nội suy ngày missing trong tập train rồi đánh giá dự báo trên kỳ đó, mô hình có thể **biết trước thông tin tương lai** và score bị lạc quan giả.

Thực hành:

1. Lập **time-based train/validation/test split** trước.
2. Ước lượng imputation parameters chỉ từ **dữ liệu có sẵn tại thời điểm dự báo**.
3. Lưu **missing mask, imputed flag** và so sánh sensitivity.
4. Đánh giá model trên **khoảng có ground truth đã kiểm chứng**, không trên giá trị bịa ra.
5. Khi forecast service vận hành theo ngày/giờ mở, dự đoán trên **calendar future** đúng chuẩn.

### 20.3. Một lịch được sinh đều không làm dữ liệu gốc đều

Nếu bạn dùng R/Python tạo đủ 365 dates:

- Bạn đã tạo **365 expected calendar slots**.
- Bạn **chưa chứng minh** có 365 ngày được quan sát đủ.
- Bạn **chưa biết** ngày nào đáng lẽ mở nếu thiếu business calendar.
- Bạn **chưa biết** số 0 nào thật.

Do đó, công đoạn calendar construction và source-quality reconciliation luôn đi trước modeling. **Không dùng API resample/asfreq như “bộ lọc làm sạch” tự động.**

## 21. Bài tập thực hành

**Bài A–C** sử dụng fixture STORE-01, tháng 6/2026 với đúng các ngày và số đơn ở mục 3. **Bài D–H** là tình huống độc lập hoặc câu hỏi khái niệm có dữ liệu riêng; **không cộng các số liệu tình huống riêng vào fixture chính**.

### Bài A — Nhận diện expected slots và missing

Cửa hàng dự kiến mở thứ Hai–thứ Sáu trong 01–14/06/2026, riêng thứ Tư 10/06 đóng theo lịch nội bộ. Raw observed orders:

| Local date | Orders |
| --- | ---: |
| 01/06 | 10 |
| 02/06 | 12 |
| 03/06 | 14 |
| 04/06 | 13 |
| 05/06 | 15 |
| 08/06 | 11 |
| 09/06 | 16 |
| 12/06 | 18 |

1. Có bao nhiêu ngày lịch, weekdays Mon–Fri, scheduled closed days và scheduled open days?
2. Liệt kê scheduled closed days và cho biết ngày 10/06 có phải nghỉ lễ quốc gia chính thức không theo giả định bài.
3. Ngày nào **missing scheduled open**?
4. Tính tỷ lệ **open-day coverage**.
5. Có bao nhiêu orders đã ghi nhận hợp lệ?
6. Nếu đã tạo calendar có 14 hàng thì có đủ chứng cứ rằng daily orders đã hoàn chỉnh chưa?
7. Tại sao **ngày 06/06 thiếu order event** khác **ngày 11/06 thiếu source data**?

### Bài B — Tuần chưa đủ dữ liệu và nguy cơ giảm giả

Giữ nguyên fixture thô chưa backfill:

1. Tính tổng orders đã ghi nhận của tuần 01–07/06 và tuần 08–14/06.
2. Tính scheduled open days và observed open days mỗi tuần.
3. Tính coverage mỗi tuần.
4. Tính naive percentage change từ 64 xuống 45, đồng thời nêu rõ vì sao **chưa được gọi là giảm doanh thu/nhu cầu thật**.
5. Tính orders/observed open day của mỗi tuần.
6. Có nên dùng \(45/4\) để gọi là orders/scheduled open day khi 11/06 chưa được quan sát không?
7. Trong trường hợp source completeness không thể khôi phục, báo cáo nên trình bày những gì thay vì tự đưa ra kết luận xu hướng?

### Bài C — Backfill giả định và tác động của exposure

**Tình huống riêng đã được xác minh:** Billing/order source xác nhận **ngày thứ Năm 11/06 có 14 completed orders**. Tất cả ngày mở trong hai tuần đều có data complete.

1. Tính tổng đơn tuần 2 và tổng hai tuần.
2. Tính total-orders WoW percentage change.
3. Tính orders/open day của hai tuần.
4. Tính orders/open day WoW percentage change.
5. Nếu mỗi ngày mở 8 giờ, tính orders/open hour của cả hai tuần.
6. Tại sao total orders WoW âm nhưng orders/open day WoW dương?
7. Chúng ta đã chứng minh chiến dịch nào làm demand tăng chưa?
8. Nếu thứ Tư vốn thường bán ít hơn ngày khác, weekday mix có thể ảnh hưởng kết luận thế nào?

### Bài D — Zero thật thay cho missing (tình huống độc lập)

Giữ nguyên dữ liệu đầu vào, nhưng **không dùng backfill 14 ở bài C**. Thay vào đó, giả sử hệ thống nguồn được đối soát đầy đủ và **xác nhận ngày 11/06 có 0 completed orders thật**.

1. Ngày 11/06 phải có trạng thái gì?
2. Tính coverage của scheduled open days.
3. Tính final total orders của tuần 2 và tổng hai tuần.
4. Tính orders/open day của tuần 2.
5. Tính total WoW và normalized open-day-rate WoW.
6. Vì sao khi **0 đã được xác minh**, cùng phép tính 45 có thể được báo final, còn khi **missing**, 45 chưa được báo final?
7. Có nên loại ngày observed_zero khỏi mẫu số open days để không làm bình quân giảm không?

### Bài E — UTC và ngày kinh doanh địa phương (tình huống độc lập)

Cho hai completed-order events, đều có UTC timestamp:

- Event X: **2026-06-01 17:30:00 UTC**.
- Event Y: **2026-06-02 10:40:00 UTC**.

Timezone của cửa hàng là **Asia/Ho_Chi_Minh** (UTC+07 vào kỳ ví dụ).

1. Ngày và giờ địa phương của X/Y là gì?
2. X nằm trong daily bucket 01/06 hay 02/06 địa phương?
3. Nếu dùng CAST UTC timestamp AS DATE trực tiếp để nhóm store-local daily KPI, X sẽ bị ghi ngày nào và sai ra sao?
4. Viết đúng thứ tự thao tác từ event timestamp đến local date.
5. Tại sao **UTC+07:00 fixed offset** không phải thay thế tổng quát cho IANA timezone ở thị trường có DST?
6. Một local day ở thị trường DST có luôn đúng 24 elapsed hours không?

### Bài F — Event frequency, sampling frequency và aggregation (tình huống độc lập)

Thiết bị đo công suất được cấu hình **sample mỗi 15 phút**. Quan sát có timestamps 09:00, 09:15, 09:45, 10:00, và giả định source đáng lẽ phải có mỗi mốc.

1. Mốc nào expected nhưng chưa có reading?
2. Nếu đây là timestamps của **order events phát sinh tự nhiên**, có được kết luận 09:30 mất dữ liệu chỉ từ gap đó không?
3. Một dashboard có một đơn vị store×day đã được aggregate nhưng hai rows cùng ngày. Bạn cần kiểm tra khóa/grain gì trước khi cộng?
4. Cho daily conversion ngày A =1/2, ngày B=9/100. Tính macro mean daily rates và aggregate conversion rate.
5. Cho ba end-of-day inventory snapshots 100, 105, 110 đơn vị. Inventory cuối kỳ là bao nhiêu? Có được cộng thành 315 và gọi là tồn kho cuối kỳ không?
6. Khi resample một flow count daily có NA sang weekly SUM, vì sao cần thêm count of missing slots?

### Bài G — Tần suất và lịch kinh doanh trong báo cáo (tình huống độc lập)

Một doanh nghiệp có:

- Kênh online nhận orders 24/7.
- Kho giao hàng chỉ mở thứ Hai–thứ Bảy.
- Hệ thống hỗ trợ hoạt động 08:00–22:00 hằng ngày.
- Finance đóng sổ theo lịch tài chính 4-4-5.

1. Có nên dùng duy nhất một Mon–Fri calendar cho cả bốn bộ metric không?
2. Nên đặt những field nào trong calendar dimension theo site/market/channel?
3. Vì sao so tổng đơn giữa hai tháng có **20** và **23** open days có thể gây hiểu nhầm, ngay cả khi mỗi tháng đủ dữ liệu?
4. Nếu tháng A có 100 orders/20 open days, tháng B có 105 orders/23 open days, tính thay đổi total orders và orders/open day.
5. Fiscal 4-4-5 có khiến “tháng” luôn đúng số ngày như calendar month không?
6. Nếu muốn dự báo nhân sự tuần sau, nên dự báo trên calendar day, order event timestamps hay các operating shifts phù hợp?

### Bài H — Phản biện báo cáo vội vàng

Nhóm Growth trình bày:

> “Tuần 1 có 64 đơn, tuần 2 có 45 đơn nên demand giảm gần 30%. Chúng tôi đã fill mọi ngày không có record bằng 0 để chuỗi đều, kể cả cuối tuần, ngày nghỉ đặc biệt và ngày thứ Năm 11/06. Sau khi resample theo tuần, bảng đẹp và không còn NA. Các timestamp được nhóm theo UTC vì server ở UTC. Chúng tôi sẽ dùng chuỗi hai tuần này để mô hình hóa seasonality theo năm và đề nghị cắt 30% nhân sự.”

1. Chỉ ra ít nhất **tám lỗi hoặc giả định chưa đủ chứng cứ**.
2. Nếu tuần 2 chưa được backfill, kết luận chính xác nhất về **45 orders** là gì?
3. Liệt kê sáu **data-quality checks** hoặc metadata cần được kiểm tra.
4. Giải thích tại sao zero imputation có thể làm **chính dữ liệu dùng train model sai lệch**.
5. Nếu có đủ backfill hợp lệ 14 đơn và cả hai tuần hoàn chỉnh, viết lại **hai phép so sánh khác nhau** (total và per-open-day).
6. Nêu một kế hoạch phân tích/ra quyết định an toàn trước khi thay đổi staffing.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Có **14 calendar days**, **10 weekdays Mon–Fri**, **5 scheduled closed days** và **9 scheduled open days**. Closed days là **06/06, 07/06, 10/06, 13/06, 14/06**. Ngày 10/06 là **đóng cửa đặc biệt theo quy định nội bộ giả định**, **không khẳng định là ngày lễ chính thức**. Missing open day là **11/06**. Coverage \(8/9=\boxed{88{,}89\%}\). Observed orders \(10+12+14+13+15+11+16+18=\boxed{109}\). Lịch 14 rows không chứng minh 14 ngày dữ liệu order complete. Ngày 06/06 không có order là **scheduled closed** theo metric fixture, trong khi 11/06 là **scheduled open** mà nguồn thiếu. Một ngày không phát sinh event thật và một ngày chưa được đo đủ cần cơ chế phân biệt từ source.

**Bài B.** Tuần 1 tổng **64 orders**, scheduled/observed open days **5/5**, coverage **100%**. Tuần 2 observed **45**, scheduled/observed **4/3**, coverage **75%**. Naive difference \((45-64)/64=\boxed{-29{,}6875\%}\), nhưng **không phải kết luận business decline** vì tuần 2 thiếu 11/06. Orders/observed open day tuần 1 \(64/5=\boxed{12{,}8}\), tuần 2 \(45/3=\boxed{15}\) (chỉ ba ngày đã quan sát). \(45/4=11{,}25\) ngầm coi missing day bằng 0, không hợp lệ. Nếu không sửa được nguồn, báo **đã biết 45**, **thiếu 1/4 open days**, status incomplete, không công bố final week total/trend; có thể báo scenario có giả định và uncertainty riêng, không gọi là actual.

**Bài C.** Sau verified backfill 11/06=14: tuần 2 \(11+16+14+18=\boxed{59}\), tổng hai tuần \(64+59=\boxed{123}\). Total WoW \((59-64)/64=\boxed{-7{,}8125\%}\). Orders/open day W1 \(64/5=\boxed{12{,}8}\); W2 \(59/4=\boxed{14{,}75}\). Rate WoW \((14{,}75/12{,}8)-1=\boxed{+15{,}234375\%}\). Với 8h/open day, W1 \(64/40=\boxed{1{,}6}\) orders/open hour; W2 \(59/32=\boxed{1{,}84375}\). Tổng đơn giảm vì tuần 2 có ít một ngày mở hơn; rate trên open day tăng trong scenario. **Chưa chứng minh tác động nhân quả**: chỉ có hai tuần, weekday mix và promotions/capacity khác có thể ảnh hưởng. Tuần 2 không có thứ Tư, nên thay đổi weekday composition có thể làm rate cao hơn/thấp hơn không do demand trend.

**Bài D.** Khi ngày 11/06 được nguồn xác nhận **zero thật** và cửa hàng mở, trạng thái **observed_zero**, không phải missing_open. Coverage trở thành \(9/9=\boxed{100\%}\). Tuần 2 **45 orders final** trên 4 open days; toàn kỳ \(64+45=\boxed{109}\). Rate W2 \(45/4=\boxed{11{,}25}\) orders/open day. Total WoW \((45-64)/64=\boxed{-29{,}6875\%}\), nhưng normalized rate WoW \((11{,}25/12{,}8)-1=\boxed{-12{,}109375\%}\). Trước khi xác minh zero, 45 chỉ là subtotal chưa đủ; sau khi xác minh zero, 45 mới có thể là final count. **Không bỏ observed_zero khỏi denominator**, vì cửa hàng đã hoạt động theo lịch và zero là outcome hợp lệ.

**Bài E.** X tại **2026-06-02 00:30:00 ICT**, Y tại **2026-06-02 17:40:00 ICT**. X thuộc business date **02/06**, không phải 01/06. Nếu CAST timestamp UTC thành DATE trước, X bị phân vào **01/06**, sai local-day KPI. Thứ tự: **parse timestamp source + timezone → convert UTC instant sang store IANA timezone → lấy local business date → group/aggregate**. UTC+07 fixed offset chỉ đúng cho nơi/kỳ thật sự có offset đó; thị trường DST cần IANA timezone rules. Local days có thể dài **23 hoặc 25 elapsed hours** ở ngày chuyển DST.

**Bài F.** Nếu thiết bị có fixed 15-minute sampling, mốc expected missing là **09:30**. Nếu đó chỉ là order events irregular, gap 09:30 không chứng minh thiếu nguồn. Store×day aggregated duplicates cần kiểm tra **unique (store_id, local_date, metric_version)**, raw order_ids, event grain và JOIN fanout. Macro daily mean \((50\%+9\%)/2=\boxed{29{,}5\%}\), aggregate conversion rate \((1+9)/(2+100)=10/102\approx\boxed{9{,}804\%}\). Inventory cuối kỳ **110**, không phải 315; 315 là tổng snapshots, không có ý nghĩa closing inventory. Weekly SUM với NA có thể bỏ qua missing nên cần **expected/observed slot count, coverage, completeness flag**.

**Bài G.** Không thể dùng một Mon–Fri calendar cho online 24/7, kho Mon–Sat, support theo giờ và Finance 4-4-5. Các field cần: **site/channel, market, timezone_id, local_date, planned_open, opening_hours, holiday_reason, actual_open, planned/actual shifts, fiscal period, week_start/week_end, calendar_version, valid_from/to**. So total giữa tháng 20 và 23 open days bị ảnh hưởng exposure. Total orders \(105/100-1=\boxed{+5\%}\); orders/open day A \(100/20=\boxed{5}\), B \(105/23\approx4{,}5652\), thay đổi \((105/23)/5-1\approx\boxed{-8{,}6957\%}\). Fiscal 4-4-5 có kỳ 4, 4 hoặc 5 tuần, không trùng số ngày calendar month. Dự báo staffing cần calendar **operating shifts/open hours** và nhu cầu liên quan, có thể lấy dữ liệu event timestamp để học phân phối trong ngày; không chỉ có một số tổng ngày.

**Bài H.** Các vấn đề: (1) tuần 2 missing 11/06; (2) kết luận −30% dựa trên kỳ incomplete; (3) fill0 missing-open tạo false zero; (4) gộp scheduled closed với open day sai exposure; (5) timezone store là ICT không phải UTC; (6) không có watermark/source completeness; (7) không dedup order events và kiểm tra grain; (8) không phân biệt metric flow với rates/stocks; (9) chỉ hai tuần không đủ seasonal-year inference; (10) so total có 5 vs 4 open days không normalize; (11) thiếu weekday/promotions/capacity; (12) thay nhân sự theo số liệu chưa kiểm tra, rủi ro vận hành. 45 là **subtotal các ngày đã được ghi nhận, không phải final tuần 2**. QA tối thiểu: **business calendar version, local timezone, unique order_id/grain, expected vs observed slots, source watermark/ingestion delay, actual opening hours, data status, event status policy, report cutoff**. Fill0 sẽ làm model học demand dip giả tại missing date và đánh giá sai weekday seasonality. Nếu verified 14, total WoW **−7,8125%**, orders/open day WoW **+15,234375%**. Trước thay staffing: đối soát source với Operations/Engineering, so nhiều tuần đồng lịch, xem actual open hours/capacity và holidays, giữ buffer/guardrails, thử điều chỉnh có giám sát thay vì cắt 30% dựa vào observed subtotal.

</details>

## 22. Ghi nhớ

- **Trục thời gian phải có grain, timezone, expected frequency, business calendar và data-completeness rule**; một cột timestamp đơn lẻ chưa đủ.
- **Regularity là tương quan giữa observed slots và expected slots**, không chỉ là khoảng cách đều nhau giữa hai timestamps.
- **Ngày kinh doanh không luôn là ngày lịch:** thứ Sáu→thứ Hai có thể là gap đúng; holiday đặc biệt cần được versioned.
- **Trong fixture 14 ngày:** 10 weekdays, 4 weekends và 1 special closure nội bộ 10/06 ⇒ **9 scheduled open days**, chỉ **8 observed open days**, coverage **88,89%**.
- **11/06 scheduled open nhưng chưa có record hợp lệ là missing**, không phải zero; 10/06 và weekends là scheduled closed, không tính vào mẫu số open-day coverage.
- **Tuần 1 64 đơn, đủ 5/5 open days; tuần 2 mới ghi nhận 45, chỉ 3/4 open days**: chưa thể kết luận cầu giảm gần 30%.
- **Nếu verified backfill ngày 11/06 =14 đơn**, tuần 2 =59, toàn kỳ =123; total WoW **−7,8125%** nhưng orders/open day WoW **+15,234375%**.
- **Nếu verified zero thay vì 14** (tình huống khác), coverage vẫn 100%, tuần 2 final45; normalized open-day-rate WoW **−12,109375%**. Zero thật và missing tạo kết luận khác nhau.
- **Đổi UTC→timezone địa phương trước khi lấy ngày**; ví dụ 01/06 17:30 UTC là 02/06 00:30 ICT.
- **Không dùng một aggregation cho mọi metric:** flow counts SUM, aggregate rates = total numerator/total denominator, stocks dùng as-of snapshot, averages dùng trọng số phù hợp.
- **Resample/asfreq chỉ định nghĩa lại grid**, không sửa missingness hoặc chứng minh source hoàn chỉnh. Luôn giữ cờ **missing, scheduled closed, observed zero, incomplete**.
- **Không suy nguyên nhân hay dùng mô hình forecast dài hạn từ hai tuần**, đặc biệt khi calendar mix khác và còn thiếu dữ liệu.

Trước khi xem biểu đồ chuỗi thời gian và kết luận “tăng hay giảm”, hãy hỏi: **“Mốc thời gian thuộc timezone nào, đáng lẽ có bao nhiêu khoảng đo hoặc ngày hoạt động, bao nhiêu khoảng thực sự đầy đủ, và phép so đã được chuẩn hóa theo cùng một lịch kinh doanh chưa?”**








