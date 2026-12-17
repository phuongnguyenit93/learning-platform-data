# Resampling, rolling statistic và tổng hợp theo kỳ phù hợp

Một quản lý nhìn dashboard thấy **số đơn tuần này tăng mạnh**. Nhưng tuần trước thiếu dữ liệu một ngày. Một người khác tính “tỷ lệ chuyển đổi tuần” bằng cách lấy trung bình tỷ lệ chuyển đổi của bảy ngày, dù số phiên truy cập mỗi ngày khác nhau. Người thứ ba sử dụng đường trung bình trượt bảy ngày để dự báo, nhưng vô tình đưa cả số liệu **sau ngày dự báo** vào cửa sổ. Cả ba đều có thể tạo ra những kết luận đẹp mắt mà không đáng tin.

Trong chương **Phân tích chuỗi thời gian** của **DATA_ANALYTICS**, bài này giải quyết ba thao tác dễ bị nhầm:

1. **Resampling:** chuyển dữ liệu được quan sát theo thời gian sang một lưới thời gian có tần suất khác, chẳng hạn sự kiện → ngày hoặc ngày → tuần.
2. **Rolling statistic:** tính một thống kê trên cửa sổ **dịch chuyển theo thời gian**, như tổng, trung bình hay tỷ lệ của bảy ngày gần nhất.
3. **Tổng hợp theo kỳ phù hợp:** chọn phép cộng, trung bình, snapshot cuối kỳ, tỷ lệ từ tử số/mẫu số hoặc đếm distinct dựa trên **ý nghĩa kinh doanh** của metric, đồng thời xử lý ngày thiếu, kỳ chưa đủ và timezone.

Tất cả số liệu, mã nguồn và tình huống bán hàng là **giả định để học tập**, không phản ánh kết quả của một doanh nghiệp thực. Đích cuối cùng không chỉ là chạy `resample()` hoặc `rolling()` thành công mà là báo cáo **đúng đơn vị đo, đúng kỳ, đúng phạm vi dữ liệu và đúng thời điểm biết thông tin**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **timestamp sự kiện**, **ngày báo cáo**, **kỳ lịch**, **chu kỳ kinh doanh** và **thời điểm dữ liệu được ingest**.
- Xác định grain một dòng của dữ liệu nguồn trước khi resample.
- Chọn tần suất **giờ/ngày/tuần/tháng/quý** phù hợp với câu hỏi và biến động dữ liệu.
- Tạo **calendar index** hoàn chỉnh để nhận ra ngày thiếu, không tự suy diễn thiếu là 0.
- Giải thích `sum`, `mean`, `last`, `first`, `count`, `nunique`, `weighted ratio` và ý nghĩa khi tổng hợp thời gian.
- Tính tỷ lệ chuyển đổi tuần từ **tổng số đơn / tổng số phiên**, không từ trung bình tùy tiện các tỷ lệ ngày.
- Sử dụng tuần kết thúc Chủ nhật, tháng lịch và khoảng ngày **left-closed, right-open** rõ ràng.
- Tách **complete period** khỏi **partial period** và đánh dấu coverage.
- Tính rolling sum, rolling mean và rolling rate trên cửa sổ 3/7 ngày.
- Phân biệt cửa sổ **3 quan sát** với **3 ngày lịch**, trailing với centered và window bao gồm hay loại ngày hiện tại.
- Tránh leakage khi dựng đặc trưng cho dự báo và đánh giá trên chuỗi thời gian.
- Nhận diện ảnh hưởng của ngoại lệ, mùa vụ, missingness, timezone và DST.
- Tái tạo kết quả bằng **Python/pandas**, **base R** và **PostgreSQL**.
- Lập dashboard có logic kiểm toán và đưa khuyến nghị dựa trên thông tin đầy đủ.

## 2. Câu hỏi kinh doanh dẫn tới chọn tần suất

Giả sử một nền tảng dịch vụ đặt lịch đang phân tích:

> “Tổng đơn và doanh thu thuần tuần kết thúc Chủ nhật biến động thế nào, và tín hiệu trung bình trượt bảy ngày có tăng khi so các ngày gần nhất không?”

Một yêu cầu phụ:

> “Nếu nhìn tỷ lệ đơn trên phiên truy cập, nên gộp tỷ lệ ngày bằng trung bình đơn giản hay theo số phiên?”

Đầu ra cần có:

1. Bảng **theo ngày** chứa số đơn, doanh thu thuần, số phiên truy cập và tình trạng đủ dữ liệu.
2. Bảng **theo tuần** có mốc tuần và số ngày đã đủ dữ liệu.
3. Rolling 3 ngày và 7 ngày theo **ngày lịch**.
4. Tỷ lệ chuyển đổi trên kỳ/cửa sổ tính từ **tử số/mẫu số**.
5. Cảnh báo các tuần/kỳ **chưa đủ** và điều kiện để kết luận tăng trưởng.

**Đơn vị:** `orders` là số đơn hoàn tất; `net_revenue_vnd` là VND doanh thu thuần của các đơn hoàn tất; `sessions` là số phiên truy cập trong cùng ngày báo cáo. Trong bộ giả định, mỗi đơn được quy về đúng một ngày, mỗi phiên về đúng một ngày và các nguồn được giả định khớp phạm vi theo metric contract. Điều này **không** có nghĩa trong thực tế mọi đơn đều có thể gắn trực tiếp với phiên cùng ngày; conversion theo ngày có thể chịu độ trễ, và phải xác minh attribution policy nếu dùng cho quyết định.

## 3. Time series, grain và frequency là ba khái niệm khác nhau

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Grain** | Một dòng đại diện cho gì? | Một giao dịch, một ngày × dịch vụ, một snapshot tồn kho |
| **Timestamp** | Sự kiện/trạng thái gắn với mốc thời gian nào? | `completed_at`, `event_at`, `snapshot_at` |
| **Frequency** | Cần một giá trị cách nhau bao lâu? | Hàng giờ, ngày, tuần, tháng |
| **Aggregation rule** | Nhiều dòng trong một kỳ hợp thành con số gì? | SUM tiền, MAX nhiệt độ, cuối kỳ số dư |
| **Window** | Thống kê dùng những kỳ nào? | 7 ngày gần nhất, 4 tuần trước |
| **Anchor** | Kỳ bắt đầu/kết thúc và gắn nhãn ở đâu? | Tuần thứ Hai–Chủ nhật, nhãn Chủ nhật |
| **Coverage** | Dữ liệu trong cửa sổ đủ hay chưa? | 7/7 ngày, 6/7 ngày, 0 ngày |

Hai chuỗi đều có index ngày chưa chắc có cùng ý nghĩa. **Doanh thu mỗi ngày** là một *flow* có thể cộng theo kỳ; **số dư tài khoản mỗi ngày** là *stock* không được cộng qua thời gian; **tỷ lệ chuyển đổi** là một tỷ số cần tử số và mẫu số.

### 3.1. Event time khác ingestion time

Một giao dịch hoàn tất lúc `2026-01-10 23:50+07` nhưng vào kho dữ liệu lúc `2026-01-11 00:30+07`:

- Theo **event time**, giao dịch thuộc ngày **10/01**.
- Theo **ingestion time**, hệ thống nhìn thấy dòng vào ngày **11/01**.

Nếu dashboard đo “đơn hoàn tất theo ngày”, nên dùng event time được định nghĩa đúng. Nếu hệ thống đang chậm ingest, kỳ 10/01 có thể **tạm thiếu** dù đến ngày 11/01 đã có dữ liệu. Cần lưu `data_as_of` hoặc watermark để giải thích thay đổi khi backfill.

### 3.2. Tần suất không chỉ là cách hiển thị

Đổi từ **ngày sang tuần** làm giảm nhiễu ngày, nhưng che khuất các điểm đột biến giữa tuần. Đổi sang **tháng** giúp báo cáo ngân sách nhưng có thể làm mất tín hiệu chiến dịch trong vài ngày. Lựa chọn tần suất cần phù hợp **chu kỳ hoạt động và quyết định**: điều phối vận hành theo giờ/ngày, theo dõi tuần, lập ngân sách theo tháng, không chỉ vì biểu đồ “mượt” hơn.

## 4. Metric contract của ví dụ xuyên suốt

| Trường | Định nghĩa |
| --- | --- |
| `event_date` | Ngày lịch của giao dịch/phiên theo **Asia/Ho_Chi_Minh** |
| `orders` | Tổng số **đơn hoàn tất** trong ngày |
| `net_revenue_vnd` | Tổng doanh thu thuần VND của các đơn hoàn tất trong ngày |
| `sessions` | Số phiên truy cập hợp lệ gắn vào ngày đó |
| `source_complete` | `TRUE` chỉ khi cả ba nguồn của ngày đã đạt watermark/chốt |
| `data_as_of` | Snapshot giả định kết thúc **18/01/2026 23:59:59 +07** |
| Tuần báo cáo | **Thứ Hai đến hết Chủ nhật**, gắn nhãn bằng ngày Chủ nhật |
| Rolling ngắn | **3 ngày lịch** gồm ngày hiện tại và hai ngày trước |
| Rolling dài | **7 ngày lịch** gồm ngày hiện tại và sáu ngày trước |
| Rolling strict | Cần **đủ mọi ngày** trong cửa sổ; thiếu ngày ⇒ `NA` |

Trong dữ liệu thật, không chỉ kiểm tra có một dòng ở mỗi ngày. Một ngày đã ingest **một phần đơn** vẫn có thể có dòng tồn tại nhưng `source_complete=FALSE`. Cờ completeness phải đến từ hợp đồng dữ liệu/kiểm soát chất lượng, không suy “có dòng nghĩa là đủ”.

## 5. Bộ dữ liệu giả định gồm 14 ngày liên tiếp

Khoảng học tập: **05/01/2026 đến 18/01/2026**, đúng hai tuần thứ Hai–Chủ nhật.

| Ngày (thứ) | Đơn hoàn tất | Doanh thu thuần (VND) | Phiên truy cập | Coverage |
| --- | ---: | ---: | ---: | --- |
| 05/01 (T2) | **10** | **1.000.000** | **100** | Đủ |
| 06/01 (T3) | **12** | **1.440.000** | **120** | Đủ |
| 07/01 (T4) | **8** | **880.000** | **80** | Đủ |
| 08/01 (T5) | **0** | **0** | **90** | **Đủ: thật sự 0 đơn** |
| 09/01 (T6) | **NA** | **NA** | **NA** | **Thiếu nguồn** |
| 10/01 (T7) | **20** | **2.600.000** | **200** | Đủ |
| 11/01 (CN) | **10** | **1.300.000** | **100** | Đủ |
| 12/01 (T2) | **14** | **1.820.000** | **140** | Đủ |
| 13/01 (T3) | **16** | **2.240.000** | **160** | Đủ |
| 14/01 (T4) | **18** | **2.700.000** | **180** | Đủ |
| 15/01 (T5) | **10** | **1.200.000** | **125** | Đủ |
| 16/01 (T6) | **12** | **1.680.000** | **150** | Đủ |
| 17/01 (T7) | **22** | **3.300.000** | **220** | Đủ |
| 18/01 (CN) | **18** | **2.880.000** | **180** | Đủ |

Đây là **một tình huống duy nhất**. Chỉ số “doanh thu” trong bảng là **doanh thu thuần**, không phải GMV, MRR, ARR hoặc cash collected.

### 5.1. Ngày 08/01 và 09/01 cố ý khác nhau

- **08/01:** có đầy đủ sessions=90 và chứng minh 0 đơn; conversion ngày = `0/90=0\%`.
- **09/01:** không biết số đơn, doanh thu và sessions; conversion **không xác định**. Không điền 0, không nội suy và không khẳng định “không có khách”.

Khi xuất data mart, nên có cả `calendar_date` trên một calendar table và `source_complete` từ pipeline. Điều đó giúp phân biệt **dòng không xuất hiện**, **dòng có chỉ số 0**, và **dòng ghi nhận nhưng không đủ điều kiện chốt**.

### 5.2. Hai tuần được quan sát không có nghĩa cả tháng đủ

Từ 05/01 đến 18/01, mẫu có **14 ngày lịch**, **13 ngày đầy đủ** và **một ngày thiếu**. Không thể coi tổng từ ngày 05 đến 18 là **tổng cả tháng 01/2026**: tháng có 31 ngày và snapshot giả định dừng 18/01. Một phép resample theo tháng có thể tạo ra một giá trị January, nhưng đó là **giá trị trong dữ liệu đã được quan sát**, không phải số liệu tháng đã chốt.

## 6. Khái niệm resampling

**Resampling** là chuyển từ lưới thời gian này sang lưới khác:

- **Downsampling:** từ ngày → tuần/tháng; nhiều điểm quan sát thành một điểm báo cáo.
- **Upsampling:** từ tuần → ngày; phát sinh những thời điểm chưa có giá trị quan sát mới.

Downsampling thường cần **tổng hợp**; upsampling cần giải thích rõ **điền giá trị** hay **để thiếu**. Upsampling một số dư tồn kho có thể sử dụng carry-forward theo giới hạn thời gian hợp lệ; upsampling doanh thu tuần thành bảy ngày **không tự cho biết** doanh thu từng ngày đã xảy ra.

### 6.1. Lưới thời gian khác chuỗi sự kiện bất quy tắc

Một nguồn gồm các timestamp event:

~~~text
2026-01-05 09:15, 2026-01-05 11:30,
2026-01-06 07:00, ...
~~~

có tần suất bất quy tắc theo giao dịch. `resample("D")` tạo bucket ngày; tuy vậy phải **đúng timezone** và **đúng khóa unique event**. Nếu hệ thống lưu mỗi sự kiện hai bản do retry, COUNT(*) trước khi dedup event sẽ tăng giả. Nếu có order status events nhiều lần cho cùng order, đếm đơn hoàn tất cần dedup theo `order_id`/finalized business event, không đếm mọi event.

### 6.2. Resample không bắt buộc là SUM

Giá đóng cửa cổ phiếu cuối ngày, số dư tồn cuối tháng, nhiệt độ trung bình và doanh thu thuần đều cần quy tắc khác. Một câu `df.resample("M").sum()` chạy thành công không có nghĩa mọi cột đều nên cộng.

## 7. Chọn phép tổng hợp theo tính chất metric

| Metric gốc | Thuộc loại | Tổng hợp từ ngày → tuần | Sai lầm cần tránh |
| --- | --- | --- | --- |
| Số đơn hoàn tất | **Flow, additive** | `SUM(orders)` nếu ngày đầy đủ | Trung bình ngày rồi gọi “số đơn tuần” |
| Doanh thu thuần | **Flow, additive** | `SUM(net_revenue_vnd)` | Cộng trùng đơn vì JOIN nhiều dòng |
| Số phiên truy cập | Flow, additive nếu phiên thuộc đúng một ngày | `SUM(sessions)` | Cộng trùng session ID qua nguồn |
| Tỷ lệ đơn/phiên | **Non-additive ratio** | `SUM(orders)/SUM(sessions)` | `MEAN(daily_rate)` tùy tiện |
| Giá trị đơn bình quân (AOV) | Non-additive ratio | `SUM(net_revenue)/SUM(orders)` | `MEAN(daily_AOV)` |
| Số dư tồn kho | **Stock / semi-additive** | **Snapshot cuối kỳ** còn hợp lệ | `SUM(daily_balance)` |
| Số người dùng duy nhất | **Non-additive distinct** | `COUNT(DISTINCT user_id)` trên event-level tuần | SUM DAU thành WAU |
| Tồn kho cao nhất | Extreme statistic | `MAX(stock)` nếu mục tiêu đo đỉnh | Lấy trung bình thay max |
| Giá/chi phí bình quân | Weighted average tùy grain | `SUM(value×weight)/SUM(weight)` | Trung bình các nhóm có n khác nhau |
| Trạng thái thiết bị | Categorical state | Trạng thái hợp lệ **as-of cuối kỳ** | Cộng mã trạng thái |

Các metric này có thể cần **cửa sổ khác nhau**. Không nhất thiết dùng cùng `mean()` cho tất cả cột trong một DataFrame.

### 7.1. Count, sum và distinct khác nhau

`COUNT(*)` trên event log là số **dòng sự kiện**; `COUNT(DISTINCT order_id)` là số đơn khác nhau; `SUM(order_total)` trên bảng đã JOIN line có thể **nhân giá trị header**. Chốt grain và sự kiện hợp lệ trước khi resample; phép tổng hợp thời gian không sửa lỗi dữ liệu nền.

### 7.2. Stock phải có quy tắc cuối kỳ

Nếu số dư cuối ngày thứ Hai là 100 và cuối ngày thứ Ba là 120, **tổng 220** không đại diện cho số dư “trong hai ngày”; **last valid snapshot** là 120 nếu đã xác nhận snapshot cuối ngày thứ Ba. Nếu cần **bình quân tồn kho**, trung bình 110 có nghĩa khác và còn phụ thuộc khoảng thời gian mẫu có đều không.

## 8. Tuần lịch: cố định anchor trước khi nhóm

Trong bài, tuần được định nghĩa:

\[
\text{Week }W_1=[\text{05/01/2026 00:00},\ \text{12/01/2026 00:00}),
\]
\[
\text{Week }W_2=[\text{12/01/2026 00:00},\ \text{19/01/2026 00:00}),
\]

theo **Asia/Ho_Chi_Minh**. Ký hiệu khoảng `[a,b)` nghĩa là **gồm a, không gồm b**, tránh đếm trùng dữ liệu ở ranh giới nửa đêm.

Những khoảng này đều gồm đúng **thứ Hai tới hết Chủ nhật**. Trong pandas, `resample("W-SUN")` dùng tuần kết thúc Chủ nhật; chúng ta sẽ chỉ định rõ `label="right", closed="right"` cho bảng ngày đã chuẩn hóa. Với cơ sở dữ liệu dùng timestamp, xây `week_start` từ time-zone-localized event time và nhóm khoảng nửa mở là lựa chọn dễ kiểm toán.

### 8.1. Vì sao `W-MON` không luôn có nghĩa tuần bắt đầu thứ Hai?

Trong pandas, `W-MON` là nhãn **tuần kết thúc thứ Hai** nếu dùng cơ chế weekly anchored end mặc định. Người muốn báo tuần **thứ Hai–Chủ nhật** có thể dùng `W-SUN` cho nhãn cuối kỳ, hoặc thiết lập riêng start/label/closed để không lệch một ngày. Hãy kiểm tra ba timestamp giáp ranh **Chủ nhật 23:59**, **thứ Hai 00:00** và **thứ Hai 00:01** trên timezone mục tiêu.

### 8.2. ISO week và calendar month không cùng phân hoạch

Tuần đầu của năm ISO có thể chứa những ngày thuộc tháng 12 năm trước, và tuần cuối tháng có thể nằm vắt hai tháng. Không cộng “các tuần được gắn nhãn trong tháng” rồi coi đó là **tổng tháng lịch**, trừ khi có chính sách phân bổ cắt theo ngày đúng kỳ. Nếu ngân sách tháng, resample trực tiếp theo **ngày→tháng** hoặc chia các ngày vào tháng tương ứng.

## 9. Tổng hợp W1, W2 và trạng thái completeness

Từ bảng ngày:

**W1 (05–11/01)** có sáu ngày đầy đủ và **09/01 thiếu**.

\[
\text{Orders observed}_{W1}
=10+12+8+0+20+10=\boxed{60}.
\]
\[
\text{Net revenue observed}_{W1}
=1{,}00+1{,}44+0{,}88+0+2{,}60+1{,}30
=\boxed{7{,}22\text{ triệu VND}}.
\]
\[
\text{Sessions observed}_{W1}
=100+120+80+90+200+100=\boxed{690}.
\]

**W2 (12–18/01)** đủ cả bảy ngày:

\[
\text{Orders}_{W2}
=14+16+18+10+12+22+18=\boxed{110}.
\]
\[
\text{Net revenue}_{W2}
=1{,}82+2{,}24+2{,}70+1{,}20+1{,}68+3{,}30+2{,}88
=\boxed{15{,}82\text{ triệu VND}}.
\]
\[
\text{Sessions}_{W2}
=140+160+180+125+150+220+180
=\boxed{1.155}.
\]

| Tuần (nhãn CN) | Ngày đủ / kỳ vọng | Đơn được quan sát | Doanh thu được quan sát | Phiên được quan sát | Trạng thái **tổng tuần cuối kỳ** |
| --- | ---: | ---: | ---: | ---: | --- |
| **11/01/2026** | **6/7** | **60** | **7,22m** | **690** | **INCOMPLETE** |
| **18/01/2026** | **7/7** | **110** | **15,82m** | **1.155** | **COMPLETE** |

Mặc dù có tổng quan sát W1 bằng 60, đây **không** phải tổng tuần đầy đủ: số của 09/01 chưa biết. Vì vậy dashboard có thể giữ `observed_orders=60` và `coverage=6/7`, nhưng cột **`weekly_orders_final=NA`** để ngăn lấy 60 làm số tuần đã chốt.

### 9.1. Không công bố mức tăng trưởng tuần 83,33% như kết luận

Nếu lấy `(110-60)/60≈83{,}33\%` thì so W2 đủ 7 ngày với W1 thiếu một ngày. Đây chỉ là phép tính **trên các con số đã nhìn thấy**, không phải WoW growth đáng tin. Cần backfill 09/01, chọn một so sánh **cùng coverage có ý nghĩa** (có thể loại cùng thứ Sáu ở cả hai tuần nhưng phải ghi chỉ đo 6 ngày), hoặc để WoW **NA**.

Ví dụ, nếu chỉ để minh họa **cặp thứ trong tuần giống nhau**, W2 loại thứ Sáu 16/01 có tổng `110-12=98` đơn trên sáu ngày tương ứng, W1 observed sáu ngày có 60 đơn. Con số `(98-60)/60≈63{,}33\%` là **so sánh sáu ngày matched-by-weekday của dữ liệu còn lại**, không là tăng trưởng tuần trọn vẹn và chưa kiểm chứng việc thiếu thứ Sáu W1 có tính ngẫu nhiên.

## 10. Tỷ lệ chuyển đổi tuần: ratio of sums

Giả sử `orders/sessions` là một proxy chuyển đổi hợp lệ theo phạm vi metric contract. Tỷ lệ tuần là:

\[
\boxed{
\mathrm{ConversionRate}_{W}
=\frac{\sum_{d\in W}\mathrm{orders}_d}
{\sum_{d\in W}\mathrm{sessions}_d}
}
\]

chỉ được công bố **final** khi cả nguồn đơn và nguồn phiên đầy đủ.

W2:

\[
\mathrm{CR}_{W2}
=110/1.155\approx\boxed{9{,}5238\%}.
\]

W1 trên **chỉ ngày đã quan sát**:

\[
\mathrm{CR}_{W1,\mathrm{observed}}
=60/690\approx\boxed{8{,}6957\%}.
\]

Con số thứ hai **không phải rate final của W1** do một ngày thiếu. Nếu W1 Friday có tỷ lệ khác các ngày khác, việc loại nó có thể làm rate observed cao hoặc thấp hơn tỷ lệ thực.

### 10.1. Vì sao không trung bình trực tiếp tỷ lệ ngày?

Tỷ lệ ngày `r_d=orders_d/sessions_d`. Trung bình không trọng số `\frac1n\sum_d r_d` trả lời “tỷ lệ trung bình của **một ngày**, mỗi ngày trọng số bằng nhau”, còn tỷ lệ gộp trả lời “số đơn trên **tổng phiên**”.

Ví dụ **độc lập**, hai ngày:

| Ngày | Orders | Sessions | Daily rate |
| --- | ---: | ---: | ---: |
| A | 1 | 10 | 10% |
| B | 1 | 100 | 1% |

\[
\mathrm{SimpleMeanRate}
=(10\%+1\%)/2=\boxed{5{,}5\%},
\]
\[
\mathrm{PooledRate}
=(1+1)/(10+100)
=2/110\approx\boxed{1{,}8182\%}.
\]

Hai metric khác nhau; nếu người quản lý muốn **conversion trên tổng phiên**, phải dùng 1,8182%, không 5,5%. Khi sessions bằng 0 trong một ngày, daily rate **không xác định**, không nên gán 0 để trung bình.

## 11. Rolling statistic là gì?

Thay vì chia chuỗi thành các **khối tuần rời nhau**, rolling sử dụng những cửa sổ **chồng lấn** và dịch đi một ngày:

| Ngày gắn kết quả | Cửa sổ trailing 3 ngày | Ghi chú |
| --- | --- | --- |
| 12/01 | **10/01, 11/01, 12/01** | Tính trên ba ngày |
| 13/01 | **11/01, 12/01, 13/01** | Bỏ 10/01, thêm 13/01 |
| 14/01 | **12/01, 13/01, 14/01** | Bỏ 11/01, thêm 14/01 |
| 15/01 | **13/01, 14/01, 15/01** | Tiếp tục trượt |

**Rolling statistic** có thể là tổng, trung bình, median, min/max, standard deviation, tỷ lệ hoặc một thống kê khác. Các kết quả liên tiếp dùng nhiều quan sát giống nhau, do đó **có tương quan cơ học**; không coi mỗi rolling point là một mẫu quan sát độc lập khi kiểm định.

### 11.1. Trailing, centered, forward windows

- **Trailing** (cửa sổ phía sau và có thể gồm hiện tại): dùng quá khứ đến thời điểm t. Phù hợp mô tả trạng thái tại t và có thể làm feature cho dự báo **t+1** nếu dữ liệu tại t đã sẵn.
- **Centered**: chứa cả trước và sau t, phù hợp một số bài **làm mượt mô tả lịch sử**, nhưng gây **future leakage** nếu dùng làm predictor tại t.
- **Forward-looking**: chứa t+1, t+2…; có thể được dùng để định nghĩa **label tương lai**, không phải feature có sẵn lúc dự báo.

Nếu muốn dự báo ngay **đầu ngày t** mà chưa có dữ liệu ngày t, rolling feature phải chỉ dùng **t−1 về trước**.

## 12. Rolling 3 ngày trên đơn hoàn tất

Định nghĩa rolling sum và mean trên **đúng ba ngày lịch hoàn chỉnh**, gồm ngày t:

\[
\mathrm{RollSum}_{3}(t)
=\sum_{j=0}^{2}x_{t-j},
\]
\[
\mathrm{RollMean}_{3}(t)
=\frac13\sum_{j=0}^{2}x_{t-j}.
\]

Nếu một ngày trong cửa sổ thiếu, cả hai giá trị là **NA** theo chính sách strict của bài.

### 12.1. Tính từ 12/01 tới 18/01

| Ngày t | Ba ngày dùng | Orders 3d sum | Orders 3d mean |
| --- | --- | ---: | ---: |
| **12/01** | 20 + 10 + 14 | **44** | **14,6667** |
| **13/01** | 10 + 14 + 16 | **40** | **13,3333** |
| **14/01** | 14 + 16 + 18 | **48** | **16,0000** |
| **15/01** | 16 + 18 + 10 | **44** | **14,6667** |
| **16/01** | 18 + 10 + 12 | **40** | **13,3333** |
| **17/01** | 10 + 12 + 22 | **44** | **14,6667** |
| **18/01** | 12 + 22 + 18 | **52** | **17,3333** |

Ví dụ ngày 18/01:

\[
\mathrm{RollSum}_{3}(18/01)
=12+22+18=\boxed{52\text{ đơn}},
\]
\[
\mathrm{RollMean}_{3}(18/01)
=52/3\approx\boxed{17{,}3333\text{ đơn/ngày}}.
\]

Hai metric **khác đơn vị**: tổng rolling là **đơn trong ba ngày**; trung bình rolling là **đơn/ngày trong cửa sổ ba ngày**. Không gắn nhãn “52 đơn/ngày” hoặc “17,3 đơn trong ba ngày”.

### 12.2. Rolling 3 ngày đi qua ngày 09/01

Ví dụ ngày 10/01 dùng 08/01, 09/01, 10/01. Vì **09/01 thiếu**, rolling strict 3 ngày tại 10/01 là **NA**, dù ngày 08 có 0 đơn thật và ngày 10 có 20 đơn. Nếu tự điền 09/01=0, trung bình tính ra `(0+0+20)/3=6{,}6667`, nhưng đó là số **do tự bịa dữ liệu missing**. Nếu chỉ tính trên hai ngày quan sát, mean thành `(0+20)/2=10` — một **observed-day mean** có nghĩa khác, không là rolling 3 ngày đầy đủ.

## 13. Rolling 7 ngày và sự trùng khớp có điều kiện với tổng tuần

Ở 16/01, bảy ngày lịch gần nhất là **10–16/01**, đều đủ:

\[
\mathrm{OrdersRoll7}(16/01)
=20+10+14+16+18+10+12
=\boxed{100},
\]
\[
\mathrm{MeanRoll7}(16/01)
=100/7\approx\boxed{14{,}2857\text{ đơn/ngày}}.
\]

Phiên truy cập trong bảy ngày đó:

\[
200+100+140+160+180+125+150
=\boxed{1.055}.
\]

Conversion rolling 7 ngày:

\[
\mathrm{CRRoll7}(16/01)
=100/1.055\approx\boxed{9{,}4787\%}.
\]

Ở **18/01**, bảy ngày gần nhất đúng bằng tuần W2 12–18/01:

\[
\mathrm{OrdersRoll7}(18/01)=\boxed{110},
\]
\[
\mathrm{MeanRoll7}(18/01)
=110/7\approx\boxed{15{,}7143},
\]
\[
\mathrm{CRRoll7}(18/01)
=110/1.155\approx\boxed{9{,}5238\%}.
\]

**Rolling 7d tại 18/01 bằng tổng tuần W2** vì cả hai cửa sổ **tình cờ cùng chứa 12–18/01**. Tại ngày 16/01, rolling 7d chứa 10–16/01, vắt qua hai tuần; nó không phải báo cáo “tuần kết thúc Chủ nhật”.

### 13.1. Một ngày thiếu khiến những rolling windows nào không được tính?

Với ngày 09/01 thiếu và rolling strict 7d:

- Cửa sổ kết thúc **09/01 tới 15/01** đều chứa ngày 09/01 hoặc chưa có đủ bảy ngày trong phạm vi mẫu, nên là **NA**.
- Cửa sổ kết thúc **16/01** chứa 10–16/01, đã loại được ngày thiếu, cho kết quả **100**.
- 17/01 và 18/01 tiếp tục có đủ bảy ngày, lần lượt tổng đơn **102** và **110**.

Khi dùng code, `rolling(7, min_periods=7)` chỉ bảo đảm đủ **bảy giá trị không-NA trong bảy hàng liên tiếp**. Nếu bảng không có các ngày calendar rỗng, bảy hàng có thể là bảy ngày **không liên tiếp**. Vì thế cần **`reindex` lên lịch ngày** trước khi rolling theo số hàng.

## 14. Rolling rate: tỷ số của tổng, không trung bình tỷ lệ

Tỷ lệ chuyển đổi của cửa sổ 7 ngày:

\[
\boxed{
\mathrm{RollingCR}_{7}(t)
=\frac{\sum_{j=0}^{6}\mathrm{orders}_{t-j}}
{\sum_{j=0}^{6}\mathrm{sessions}_{t-j}}.
}
\]

Trên ngày 16/01, bảy tỷ lệ ngày có **5 ngày 10% và 2 ngày 8%**:

\[
\mathrm{SimpleMeanOfDailyRates}
=\frac{5(10\%)+2(8\%)}7
=\boxed{9{,}4286\%}.
\]

Nhưng tổng phiên không đều, vì vậy:

\[
\mathrm{PooledRollingRate}
=100/1.055
\approx\boxed{9{,}4787\%}.
\]

Khác biệt không lớn trong bộ giả định nhưng **có thể rất lớn** khi một ngày có tỷ lệ cao trên 10 phiên và ngày khác có tỷ lệ thấp trên hàng chục nghìn phiên.

### 14.1. Khi mẫu số bằng 0

Nếu `\sum sessions=0`, tỷ lệ không xác định. Không cho trả 0% hoặc 100% mặc định. Trường hợp ngày riêng lẻ 0 sessions nhưng orders dương còn cho thấy **khác phạm vi/timing** giữa hai nguồn, cần QA metric contract trước khi tổng hợp.

### 14.2. Rolling AOV

Tương tự, AOV 7d phải là:

\[
\mathrm{RollingAOV}_{7}(t)
=\frac{\sum_{j=0}^{6}\mathrm{net\_revenue}_{t-j}}
{\sum_{j=0}^{6}\mathrm{orders}_{t-j}}.
\]

Ở 18/01:

\[
\mathrm{AOVRoll7}
=15.820.000/110
\approx\boxed{143.818{,}18\text{ VND/đơn}}.
\]

Không trung bình đơn giản AOV các ngày nếu số đơn mỗi ngày khác nhau; ngày có **0 đơn** không có AOV hợp lệ, dù doanh thu ngày có thể là 0.

## 15. Missing value, zero, gap và coverage

| Tình huống | Ý nghĩa | Xử lý trong bài |
| --- | --- | --- |
| Đơn=0, sessions=90, complete=True | **0 đơn thực** | Giữ 0, daily conversion 0% |
| Orders=NA, sessions=NA, complete=False | Chưa biết kết quả ngày đó | Giữ NA, không tính final rolling/weekly |
| Không có dòng ngày 09 trong bảng nguồn | Có **gap lịch** | Reindex theo ngày, tạo NA/coverage flag |
| Có dòng ngày nhưng chỉ một nguồn hoàn chỉnh | **Partial coverage** | Mark incomplete; không final |
| Lần ingest sau backfill số ngày 09 | Dữ liệu lịch sử **restated** | Ghi `data_as_of` và version |
| Kỳ chưa kết thúc ở as-of | **Partial period** | Không gọi kết quả là final kỳ |
| Sessions=0 và orders=0 | Không có denominator | Conversion **NA**, không phải 0% |

### 15.1. Tác hại của `fillna(0)` trên các flow

Nếu biến ngày 09/01 thành 0 đơn, tổng W1 thành 60 như tổng quan sát, nhưng **không còn nhận ra ngày bị thiếu**. So với tuần W2 110 đơn, dashboard sẽ báo WoW +83,33% một cách **quá tự tin**. Thực tế số đơn 09/01 có thể là 5, 25 hoặc giá trị khác; không có cơ sở xem 0 là đúng.

Chỉ điền 0 khi:

1. Mô hình nguồn xác nhận **không phát sinh sự kiện** trong ngày.
2. Pipeline đã **hoàn tất đến hết kỳ** và coverage nguồn đầy đủ.
3. Quy tắc metric cho phép giá trị 0 thật sự.

### 15.2. Không nên tự động forward-fill mọi loại chỉ số

`ffill` có thể phù hợp cho **trạng thái còn hiệu lực** hoặc **stock snapshot** nếu quy tắc định nghĩa rõ và thời gian gap đủ ngắn, nhưng không tự phù hợp cho **doanh thu, đơn hoàn tất hoặc lượt truy cập**. Forward-fill 20 đơn của 10/01 sang ngày 11/01 sẽ tạo **đơn không tồn tại** nếu chưa có bằng chứng.

### 15.3. “Observed mean” có thể hữu ích, nhưng khác final mean

W1 có sáu ngày đủ và tổng đơn quan sát 60, nên **trung bình số đơn trên ngày đã quan sát** = `60/6=10`. Nếu lấy 60/7=8,5714, đó là một **tỷ số tổng quan sát/7 ngày lịch**, không đồng nghĩa mean thật vì ngày thiếu chưa biết. Cả hai đều cần nhãn rõ và không được dùng làm “trung bình tuần” final.

## 16. `min_periods` và thống kê cửa sổ chưa đủ

Trong pandas:

~~~python
# Minh họa cú pháp, cần daily có đủ một dòng cho mỗi ngày.
strict_roll = daily["orders"].rolling(
    window=7, min_periods=7
).mean()

# Có thể xem observed-only mean (KHÔNG là mean 7 ngày final).
partial_roll = daily["orders"].rolling(
    window=7, min_periods=5
).mean()
~~~

- `min_periods=7`: chỉ tính khi có bảy giá trị không-NA trong **bảy hàng**.
- `min_periods=5`: có thể tính khi chỉ có năm hoặc sáu ngày quan sát, vì mẫu số là số quan sát **không-NA**, không luôn bằng 7.

Nếu nhà phân tích dùng `partial_roll`, dashboard phải hiển thị **coverage count** như `6/7` và gắn tên `mean_on_observed_days` thay vì gọi đó là “7-day moving average of calendar days”.

### 16.1. Khoảng thời gian `"7D"` với cửa sổ theo số hàng `7`

- `rolling(window=7)`: lấy bảy **hàng** gần nhất.
- `rolling(window="7D")` trên DatetimeIndex: lấy quan sát trong **khoảng 7×24 giờ** gần nhất theo quy tắc boundary, có thể có nhiều hoặc ít hơn bảy dòng nếu tần suất bất quy tắc.

Với bảng ngày đã **reindex** đầy đủ một hàng/ngày và timezone trong ví dụ không có DST, chúng có thể trùng về mặt lựa chọn ngày. Với event timestamps dày hoặc vùng có **DST**, hai cách không tương đương. Hãy xác định muốn **7 ngày lịch** hay **168 giờ** và kiểm tra trường hợp ranh giới.

## 17. Resampling lên tháng: không tự coi tháng chưa đủ là kết quả cuối

Nếu `daily` chỉ có dữ liệu từ **05/01 tới 18/01**, resample tháng cho **January**:

\[
\mathrm{OrdersObserved}_{05..18}
=60+110=\boxed{170},
\]
\[
\mathrm{RevenueObserved}_{05..18}
=7{,}22+15{,}82
=\boxed{23{,}04\text{ triệu VND}},
\]
\[
\mathrm{SessionsObserved}_{05..18}
=690+1.155=\boxed{1.845}.
\]

Đây là **13 ngày đầy đủ trong 14 ngày của đoạn trích**, chưa kể 01–04/01 không có trong extract, và những ngày **19–31/01 nằm sau `data_as_of` giả định**. Không gọi 170 là tổng đơn January, 23,04m là net revenue January đã chốt, hoặc `170/1.845≈9{,}21\%` là conversion cả tháng.

### 17.1. Kỳ tháng dùng calendar month, không dùng “30 ngày gần nhất”

**January 2026** là 01/01 00:00 tới 01/02 00:00 theo timezone báo cáo, có 31 ngày. Rolling **30D** tại 18/01 là một cửa sổ ngược về December, hoàn toàn không đồng nghĩa calendar January.

### 17.2. Partial month có thể có giá trị vận hành

Có thể báo **month-to-date (MTD)** từ ngày 01 tới `data_as_of`, nhưng cần coverage đầy đủ từ **đầu tháng**, nêu số ngày đã trôi qua và so với cùng khoảng ngày của tháng trước/năm trước nếu muốn growth. Ví dụ này **không có 01–04/01**, nên cả MTD 01–18 cũng chưa đáng tin. Không sử dụng 05–18 thay cho 01–18 mà giấu việc thiếu bốn ngày đầu.

## 18. Resampling lên giờ: timezone quyết định ngày và tuần

**Ví dụ độc lập, không cộng vào bảng 14 ngày:** bốn giao dịch được ghi UTC, nhưng dashboard báo theo `Asia/Ho_Chi_Minh` (UTC+07):

| Event UTC | Ngày/giờ HCM | Net revenue |
| --- | --- | ---: |
| **05/01 16:30 UTC** | **05/01 23:30 +07** | **100.000 VND** |
| **05/01 17:30 UTC** | **06/01 00:30 +07** | **200.000 VND** |
| **06/01 02:00 UTC** | **06/01 09:00 +07** | **150.000 VND** |
| **06/01 12:00 UTC** | **06/01 19:00 +07** | **50.000 VND** |

Nếu bucket ngày theo **UTC**:

- 05/01: `100k+200k=\boxed{300k}`.
- 06/01: `150k+50k=\boxed{200k}`.

Nếu chuyển timezone **trước khi resample theo ngày HCM**:

- 05/01: **100k**.
- 06/01: `200k+150k+50k=\boxed{400k}`.

Tổng toàn bộ bốn sự kiện vẫn **500k**, nhưng phân bổ theo ngày khác nhau. Nếu lấy ngày UTC rồi chỉ đổi nhãn múi giờ sau khi đã aggregate, bạn **không chuyển** các sự kiện vượt nửa đêm đúng cách.

### 18.1. DST và ngày không có đúng 24 giờ

Việt Nam hiện không sử dụng DST trong tình huống minh họa. Nhưng nếu báo cáo cho vùng có đổi giờ, có ngày lịch chỉ **23** hoặc **25 giờ**. `resample("D")` theo **local timezone** tạo bucket ngày lịch, trong khi `rolling("24h")` sử dụng thời lượng thực khác; đây là hai câu hỏi. Trước khi tính mean theo giờ hoặc so ngày, cần xử lý **ambiguous/nonexistent local times**, timezone của nguồn và dạng timestamp-aware.

### 18.2. Phải chuẩn hóa sự kiện trước aggregation

Kiểm tra event ID unique, completion status, amounts ròng, negative reversals/refunds, nguồn cập nhật trễ và event timestamp có timezone. Chỉ sau đó mới `resample("H"/"D"/"W")`. Resampling từ dữ liệu chưa sạch có thể **nén sai lệch** khiến lỗi khó phát hiện.

## 19. Python/pandas: dựng bảng dữ liệu ngày có ngày thiếu

Đoạn dưới đây **tự chứa**, dùng số VND nguyên ở các ngày hoàn chỉnh. Một ngày missing được ghi `None` thay vì 0. Lưới ngày được tạo với timezone HCM và **reindex** để mọi rolling window số hàng khớp ngày lịch.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
DATA_AS_OF = pd.Timestamp(
    "2026-01-18 23:59:59",
    tz=TZ
)

source_rows = [
    # day          orders  revenue_vnd  sessions   source_complete
    ("2026-01-05",   10,    1_000_000,  100,       True),
    ("2026-01-06",   12,    1_440_000,  120,       True),
    ("2026-01-07",    8,      880_000,   80,       True),
    ("2026-01-08",    0,            0,   90,       True),
    ("2026-01-09", None,         None, None,      False),
    ("2026-01-10",   20,    2_600_000,  200,       True),
    ("2026-01-11",   10,    1_300_000,  100,       True),
    ("2026-01-12",   14,    1_820_000,  140,       True),
    ("2026-01-13",   16,    2_240_000,  160,       True),
    ("2026-01-14",   18,    2_700_000,  180,       True),
    ("2026-01-15",   10,    1_200_000,  125,       True),
    ("2026-01-16",   12,    1_680_000,  150,       True),
    ("2026-01-17",   22,    3_300_000,  220,       True),
    ("2026-01-18",   18,    2_880_000,  180,       True),
]

source = pd.DataFrame(
    source_rows,
    columns=[
        "day", "orders", "net_revenue_vnd",
        "sessions", "source_complete"
    ],
)
source["day"] = (
    pd.to_datetime(source["day"])
    .dt.tz_localize(TZ)
)

calendar_days = pd.date_range(
    "2026-01-05", "2026-01-18",
    freq="D", tz=TZ, name="event_date"
)
daily = (
    source.set_index("day")
    .reindex(calendar_days)
)
daily["source_complete"] = (
    daily["source_complete"].fillna(False).astype(bool)
)

# Không impute 0 trên ngày incomplete.
metric_cols = ["orders", "net_revenue_vnd", "sessions"]
daily.loc[~daily["source_complete"], metric_cols] = np.nan

assert len(daily) == 14
assert daily.index.is_unique
assert daily.index.is_monotonic_increasing
assert daily.index.tz is not None
assert daily["source_complete"].sum() == 13
assert pd.isna(
    daily.loc[pd.Timestamp("2026-01-09", tz=TZ), "orders"]
)
assert daily.loc[
    pd.Timestamp("2026-01-08", tz=TZ), "orders"
] == 0
assert daily.loc[
    pd.Timestamp("2026-01-08", tz=TZ), "sessions"
] == 90

# Mỗi ngày hoàn chỉnh có cả ba metric được ghi nhận.
assert daily.loc[
    daily["source_complete"], metric_cols
].notna().all().all()
assert not (
    daily.loc[
        ~daily["source_complete"], metric_cols
    ].notna().any().any()
)

print("Calendar-aligned daily observations:")
print(daily.to_string())
~~~

### 19.1. Vì sao `source_complete` không suy từ `orders.notna()`?

Trong một dataset thật, có thể đã thấy số đơn của ngày hôm qua nhưng doanh thu ròng chưa hoàn tất đối soát chargeback hoặc sessions source đang trễ. Nếu chỉ `orders.notna()`, báo cáo nhiều KPI cùng kỳ sẽ bị **maturity/coverage không đồng đều**. Hãy có watermark cho từng nguồn hoặc một cờ kết hợp **đủ cả các nguồn cần thiết cho metric**.

### 19.2. Chưa được xem dữ liệu hôm sau trong feature hôm nay

`DATA_AS_OF` trong bảng là thời điểm chốt dữ liệu học tập, không phải thời điểm chạy thuật toán hiện tại. Nếu dựng backtest dự báo ngày 10/01 tại đầu ngày, chỉ được dùng các bản ghi **đã biết tới đầu ngày 10/01**, không dùng hậu nghiệm Jan10 hoặc ngày 09 được backfill sau đó.

## 20. Pandas: resample tuần có cờ completeness

Mục đích là giữ cả **observed sums** để kiểm toán và **final-week metrics** chỉ khi 7/7 ngày đủ dữ liệu. `sum(min_count=1)` ngăn trường hợp tất cả giá trị missing trở thành một số 0 giả.

~~~python
def sum_observed(s):
    # All-missing group -> NaN, không -> 0.
    return s.sum(min_count=1)

weekly = (
    daily.resample(
        "W-SUN", label="right", closed="right"
    )
    .agg(
        expected_days=("source_complete", "size"),
        covered_days=("source_complete", "sum"),
        observed_orders=("orders", sum_observed),
        observed_revenue=("net_revenue_vnd", sum_observed),
        observed_sessions=("sessions", sum_observed),
    )
)
weekly["is_complete_week"] = (
    (weekly["expected_days"] == 7)
    & (weekly["covered_days"] == weekly["expected_days"])
)
weekly["final_orders"] = weekly["observed_orders"].where(
    weekly["is_complete_week"]
)
weekly["final_revenue"] = weekly["observed_revenue"].where(
    weekly["is_complete_week"]
)
weekly["final_sessions"] = weekly["observed_sessions"].where(
    weekly["is_complete_week"]
)
weekly["final_conversion"] = (
    weekly["final_orders"]
    / weekly["final_sessions"].replace(0, np.nan)
)
weekly["observed_day_mean_orders"] = (
    weekly["observed_orders"]
    / weekly["covered_days"].replace(0, np.nan)
)

w1 = pd.Timestamp("2026-01-11", tz=TZ)
w2 = pd.Timestamp("2026-01-18", tz=TZ)
assert len(weekly) == 2
assert int(weekly.loc[w1, "covered_days"]) == 6
assert int(weekly.loc[w2, "covered_days"]) == 7
assert weekly.loc[w1, "expected_days"] == 7
assert weekly.loc[w2, "expected_days"] == 7
assert weekly.loc[w1, "observed_orders"] == 60
assert weekly.loc[w1, "observed_revenue"] == 7_220_000
assert weekly.loc[w1, "observed_sessions"] == 690
assert not weekly.loc[w1, "is_complete_week"]
assert pd.isna(weekly.loc[w1, "final_orders"])
assert pd.isna(weekly.loc[w1, "final_conversion"])

assert weekly.loc[w2, "is_complete_week"]
assert weekly.loc[w2, "final_orders"] == 110
assert weekly.loc[w2, "final_revenue"] == 15_820_000
assert weekly.loc[w2, "final_sessions"] == 1155
assert np.isclose(
    weekly.loc[w2, "final_conversion"], 110 / 1155
)

print(weekly.round(4).to_string())
~~~

### 20.1. Bảng tuần được gắn nhãn ngày Chủ nhật

Một dòng có index **2026-01-18** đại diện cho tuần **12–18/01**, không phải chỉ riêng Chủ nhật. Khi xuất vào BI tool, nên thêm `period_start` và `period_end_exclusive` thay vì để người đọc tưởng timestamp nhãn là ngày giao dịch.

### 20.2. Cờ đủ tuần phải kiểm tra cả ngoài extract

Code giả định bảng daily đã được xây đúng từ **thứ Hai tới Chủ nhật** của cả hai tuần. Nếu extract bắt đầu **thứ Tư**, `resample` sẽ tạo nhóm có 5 ngày và cờ `expected_days==7` giúp nhận ra. Trong hệ thống thật, còn phải kiểm tra **trung tâm dữ liệu hoàn tất đến hết tuần** và late arrivals, không chỉ đủ bảy dòng.

## 21. Pandas: rolling 3d, rolling 7d và tỷ số rolling

Tính trên calendar-aligned `daily`. `min_periods` được đặt bằng độ dài window nên **bất kỳ ngày thiếu nào** trong cửa sổ khiến statistic NA.

~~~python
roll = pd.DataFrame(index=daily.index)

roll["orders_3d_sum"] = daily["orders"].rolling(
    window=3, min_periods=3
).sum()
roll["orders_3d_mean"] = daily["orders"].rolling(
    window=3, min_periods=3
).mean()

roll["orders_7d_sum"] = daily["orders"].rolling(
    window=7, min_periods=7
).sum()
roll["orders_7d_mean"] = daily["orders"].rolling(
    window=7, min_periods=7
).mean()
roll["revenue_7d_sum"] = daily["net_revenue_vnd"].rolling(
    window=7, min_periods=7
).sum()
roll["sessions_7d_sum"] = daily["sessions"].rolling(
    window=7, min_periods=7
).sum()

roll["conversion_7d"] = (
    roll["orders_7d_sum"]
    / roll["sessions_7d_sum"].replace(0, np.nan)
)
roll["aov_7d"] = (
    roll["revenue_7d_sum"]
    / roll["orders_7d_sum"].replace(0, np.nan)
)

d10 = pd.Timestamp("2026-01-10", tz=TZ)
d12 = pd.Timestamp("2026-01-12", tz=TZ)
d15 = pd.Timestamp("2026-01-15", tz=TZ)
d16 = pd.Timestamp("2026-01-16", tz=TZ)
d17 = pd.Timestamp("2026-01-17", tz=TZ)
d18 = pd.Timestamp("2026-01-18", tz=TZ)

assert pd.isna(roll.loc[d10, "orders_3d_mean"])
assert roll.loc[d12, "orders_3d_sum"] == 44
assert np.isclose(
    roll.loc[d12, "orders_3d_mean"], 44/3
)
assert roll.loc[d18, "orders_3d_sum"] == 52
assert np.isclose(
    roll.loc[d18, "orders_3d_mean"], 52/3
)
assert pd.isna(roll.loc[d15, "orders_7d_sum"])
assert roll.loc[d16, "orders_7d_sum"] == 100
assert roll.loc[d17, "orders_7d_sum"] == 102
assert roll.loc[d18, "orders_7d_sum"] == 110
assert np.isclose(
    roll.loc[d16, "orders_7d_mean"], 100/7
)
assert np.isclose(
    roll.loc[d18, "orders_7d_mean"], 110/7
)
assert roll.loc[d16, "sessions_7d_sum"] == 1055
assert roll.loc[d18, "sessions_7d_sum"] == 1155
assert np.isclose(
    roll.loc[d16, "conversion_7d"], 100/1055
)
assert np.isclose(
    roll.loc[d18, "conversion_7d"], 110/1155
)
assert roll.loc[d18, "revenue_7d_sum"] == 15_820_000
assert np.isclose(
    roll.loc[d18, "aov_7d"], 15_820_000/110
)

print(roll.round(4).to_string())
~~~

### 21.1. Không dùng `rolling.mean()` trực tiếp trên `conversion_daily`

Nếu mục tiêu là conversion của tất cả phiên trong 7 ngày, dùng:

~~~python
correct_7d_conversion = (
    daily["orders"].rolling(7, min_periods=7).sum()
    /
    daily["sessions"].rolling(7, min_periods=7)
    .sum().replace(0, np.nan)
)
~~~

**Không** thay bằng `daily["conversion_daily"].rolling(7).mean()` trừ khi business question thật sự là “mean of daily conversion percentages”. Nếu có 0 sessions, một tỷ lệ daily có thể NA dù tỷ lệ tổng vẫn xác định khi mẫu số 7d dương; phép mean trên daily rates vì thế còn khác về missingness.

### 21.2. Khi dữ liệu có nhiều nhóm sản phẩm/vùng

Nếu có hai vùng A và B, mỗi vùng một chuỗi ngày, phải tạo calendar grid **trên từng vùng**, rồi `groupby("region").rolling(...)`. Không dùng một rolling xuyên qua dòng cuối vùng A sang đầu vùng B. Khi so total toàn quốc, trước tiên tổng hợp **các vùng đúng cùng kỳ** với completeness phù hợp, rồi rolling trên total; khi muốn rolling từng vùng, làm riêng từng nhóm.

## 22. Pandas: quan sát theo event UTC rồi resample theo ngày HCM

Đây là **ví dụ độc lập** của mục 18; không thêm bốn event vào bảng ngày 14 dòng.

~~~python
events = pd.DataFrame({
    "event_id": ["E1", "E2", "E3", "E4"],
    "occurred_at_utc": [
        "2026-01-05T16:30:00Z",
        "2026-01-05T17:30:00Z",
        "2026-01-06T02:00:00Z",
        "2026-01-06T12:00:00Z",
    ],
    "net_revenue_vnd": [100_000, 200_000, 150_000, 50_000],
})
assert events["event_id"].is_unique
events["utc_ts"] = pd.to_datetime(
    events["occurred_at_utc"], utc=True
)
events["hcm_ts"] = events["utc_ts"].dt.tz_convert(TZ)

by_utc_date = (
    events.set_index("utc_ts")["net_revenue_vnd"]
    .resample("D").sum()
)
by_hcm_date = (
    events.set_index("hcm_ts")["net_revenue_vnd"]
    .resample("D").sum()
)
assert by_utc_date.tolist() == [300_000, 200_000]
assert by_hcm_date.tolist() == [100_000, 400_000]
assert by_utc_date.sum() == by_hcm_date.sum() == 500_000

print("UTC calendar days:\n", by_utc_date)
print("HCM calendar days:\n", by_hcm_date)
~~~

**Khác biệt then chốt:** `tz_localize` gắn timezone cho timestamp **chưa có timezone** theo ngữ cảnh đúng; `tz_convert` chuyển một **instant đã timezone-aware** sang múi giờ khác. Dùng `tz_localize("Asia/Ho_Chi_Minh")` cho một timestamp đã là UTC mà không chuyển nghĩa sẽ gán sai thời điểm.

## 23. Pandas: tháng lịch và MTD có điều kiện

Từ đoạn dữ liệu 05–18/01:

~~~python
# Trên date-index đã chuẩn hóa, 'MS' gắn nhãn đầu tháng.
monthly_observed = (
    daily.resample("MS")
    .agg(
        observed_days=("source_complete", "sum"),
        observed_orders=("orders", sum_observed),
        observed_revenue=("net_revenue_vnd", sum_observed),
        observed_sessions=("sessions", sum_observed),
    )
)

jan = pd.Timestamp("2026-01-01", tz=TZ)
assert monthly_observed.loc[jan, "observed_days"] == 13
assert monthly_observed.loc[jan, "observed_orders"] == 170
assert monthly_observed.loc[jan, "observed_revenue"] == 23_040_000
assert monthly_observed.loc[jan, "observed_sessions"] == 1845

# January có 31 ngày; extract chỉ có Jan05..Jan18.
jan_calendar_days = 31
complete_january_final = (
    monthly_observed.loc[jan, "observed_days"]
    == jan_calendar_days
) and (DATA_AS_OF >= pd.Timestamp(
    "2026-01-31 23:59:59", tz=TZ
))
assert not complete_january_final
print(monthly_observed)
print("January month-end metrics FINAL:", complete_january_final)
~~~

**Đọc đúng kết quả:** “Đã quan sát **170 đơn** trong 13 ngày có dữ liệu giữa 05–18/01; tháng January chưa hoàn chỉnh.” Đây không phải total January sau khi đã chốt 31 ngày. Khi xây dashboard MTD thực, cần calendar đầy đủ **01..as_of**, so với cutoff tương ứng ở các kỳ khác và có coverage flags của từng ngày.

## 24. Trailing rolling, forecast features và tránh future leakage

Giả sử mô hình dự báo **số đơn ngày 19/01** vào cuối ngày **18/01**, khi số 18/01 đã hoàn tất:

\[
\widehat y_{19/01}^{\mathrm{MA7}}
=\frac{14+16+18+10+12+22+18}{7}
=110/7\approx\boxed{15{,}7143\text{ đơn}}.
\]

Đây là một **naive moving-average forecast** được tính bằng dữ liệu **12–18/01**, không bảo đảm dự báo đúng hay đã điều chỉnh thứ trong tuần/mùa vụ. Vì chưa có actual 19/01 trong bộ học tập, không thể công bố forecast error.

Nếu muốn dự báo **ngày 18/01 lúc bắt đầu ngày**, phải dùng các ngày **11–17/01**:

\[
\widehat y_{18/01}^{\mathrm{MA7}}
=\frac{10+14+16+18+10+12+22}{7}
=102/7\approx\boxed{14{,}5714}.
\]

Không được dùng số đơn 18/01 là 18 để tính feature dự báo 18/01 **trước khi 18/01 xảy ra**.

### 24.1. Pandas: `shift(1)` khi feature dùng cho dự báo của chính ngày t

~~~python
features = pd.DataFrame(index=daily.index)
features["ma7_for_forecast_at_day_start"] = (
    daily["orders"]
    .shift(1)
    .rolling(window=7, min_periods=7)
    .mean()
)

d18 = pd.Timestamp("2026-01-18", tz=TZ)
assert np.isclose(
    features.loc[d18, "ma7_for_forecast_at_day_start"],
    102/7
)

# Forecast Jan19 tại cuối Jan18 được lấy từ trailing MA7 ngày Jan18.
forecast_jan19 = roll.loc[d18, "orders_7d_mean"]
assert np.isclose(forecast_jan19, 110/7)
print("Forecast 18/01 from info through 17/01:",
      features.loc[d18, "ma7_for_forecast_at_day_start"])
print("Forecast 19/01 from info through 18/01:",
      forecast_jan19)
~~~

### 24.2. `center=True` có thể rò rỉ tương lai

Rolling centered 7 ngày tại 15/01 sẽ dùng **12–18/01**, gồm các ngày **16, 17, 18/01 chưa xảy ra** tại thời điểm cần dự báo 15/01. Đường centered có thể mượt và trông như “đoán được đỉnh” nhưng **không hợp lệ làm tín hiệu dự báo thời gian thực**. Trong mô tả lịch sử, centered smoothing có thể chấp nhận nếu ghi nhãn rõ chỉ phục vụ quan sát sau khi đã có dữ liệu tương lai.

### 24.3. Backtest theo thời gian

Để đánh giá một moving-average forecast:

1. Chọn thời điểm forecast origin `t`, xác định data watermark đã sẵn khi đó.
2. Tạo features chỉ từ **t trở về trước** (hoặc tới t−1 nếu dự báo đầu ngày t).
3. Dự báo horizon `h` như ngày t+1 hoặc bảy ngày tới.
4. Chờ đủ actual cho horizon, tính MAE/RMSE hoặc metric phù hợp.
5. Lặp qua các forecast origins kiểu **rolling-origin/expanding-window**; không shuffle train/test ngẫu nhiên.
6. Đối chiếu với baseline như **seasonal naive same weekday**, không chỉ moving average.

Nếu doanh thu hoặc đơn của ngày t được **backfill sau ngày t**, một backtest dùng bản dữ liệu hiện nay có thể “biết trước” actual mà hệ thống không hề biết ở forecast origin. Cần **as-of feature store** hoặc snapshot history khi đánh giá mô hình vận hành thật.

## 25. Rolling mean, rolling median và phản ứng với ngoại lệ

Trên bảy ngày 12–18/01, số đơn là:

\[
[14,\ 16,\ 18,\ 10,\ 12,\ 22,\ 18].
\]

Rolling mean tại 18/01:

\[
(14+16+18+10+12+22+18)/7
=110/7\approx15{,}7143.
\]

Nếu sắp xếp:

\[
[10,12,14,16,18,18,22],
\]

rolling median là **16 đơn/ngày**.

Median ít nhạy hơn mean trước một giá trị cực đoan, nhưng không luôn tốt hơn: nếu ngày tăng vọt do **khuyến mại thực sự**, median có thể bỏ qua một tín hiệu quan trọng cho công suất. Nếu đột biến do **duplicate ingestion**, cả mean/median đều phải đi sau **data quality investigation**. Nên song song nhìn rolling mean, raw values, median khi phù hợp, và business event annotations.

### 25.1. Rolling standard deviation

Độ lệch chuẩn trượt đo mức phân tán, không phải xu hướng. Trong pandas:

~~~python
roll["orders_7d_median"] = daily["orders"].rolling(
    7, min_periods=7
).median()
roll["orders_7d_std_sample"] = daily["orders"].rolling(
    7, min_periods=7
).std(ddof=1)

assert roll.loc[d18, "orders_7d_median"] == 16
assert roll.loc[d18, "orders_7d_std_sample"] > 0
~~~

`std(ddof=1)` dùng sample standard deviation, còn `ddof=0` dùng population standard deviation cho bảy điểm. Cần ghi quy ước nếu so với ngưỡng anomaly detection. Mọi rolling statistic vẫn phải kiểm tra missing data và dữ liệu có **mùa vụ**.

## 26. Làm mượt không thay thế điều chỉnh mùa vụ

Đơn có thể có pattern theo **thứ trong tuần**: cuối tuần cao hơn ngày thường. Rolling 7 ngày thường giảm nhiễu thứ trong tuần vì mỗi cửa sổ đầy đủ có một lần mỗi thứ, nhưng không loại mọi mùa vụ; tác động lễ, lương tháng, chiến dịch hoặc thay đổi cơ cấu dịch vụ vẫn tồn tại.

Những câu hỏi khác nhau:

- **Rolling mean 7d:** mức trung bình gần đây là bao nhiêu?
- **Week-over-week sau khi đủ coverage:** tuần này so tuần trước như thế nào?
- **Year-over-year same calendar/holiday period:** biến động theo chu kỳ năm?
- **Seasonal decomposition:** xu hướng, thành phần mùa vụ và phần dư, với đủ lịch sử và giả định phù hợp?

Với **chỉ 14 ngày** trong bộ giả định, không đủ căn cứ để ước lượng ổn định **mùa vụ theo năm** hoặc dự báo dài hạn. Không vẽ đường 7d rồi tuyên bố đã tìm được **trend dài hạn** từ một đoạn cực ngắn.

### 26.1. Rolling 7d ≠ rolling 7 “business days”

Nếu doanh nghiệp chỉ hoạt động từ thứ Hai đến thứ Sáu, `rolling(7)` trên lưới mọi **ngày lịch** chứa hai ngày cuối tuần; `rolling(7)` trên **chỉ business-day rows** chứa bảy ngày làm việc và kéo dài qua hơn một tuần lịch. Hai mô hình trả lời câu hỏi khác nhau. Chọn **calendar/business days** trước khi phân tích, không ngầm đổi do filter cuối tuần.

### 26.2. 4-4-5 fiscal calendar

Một số đơn vị báo tháng theo lịch **4 tuần–4 tuần–5 tuần**, không phải tháng lịch January/February. Khi đó `resample("MS")` không tự tạo đúng fiscal period; cần bảng **fiscal calendar mapping** có `fiscal_year/period/week` và xử lý tuần thứ 53 nếu có. Một tuần có thể bị cắt sai nếu dùng month label Gregorian rồi so kỳ tài chính.

## 27. Nhận diện một phép đo sai qua ví dụ distinct users

**Ví dụ độc lập, không cộng vào bảng đơn hàng:** 

| Ngày | Tập user active | DAU |
| --- | --- | ---: |
| 05/01 | `{U1,U2,U3}` | 3 |
| 06/01 | `{U2,U3,U4}` | 3 |

Tổng DAU hai ngày là **6 user-days**, nhưng **người dùng duy nhất trong cả hai ngày** chỉ:

\[
|\{U1,U2,U3,U4\}|=\boxed{4}.
\]

Nếu tính WAU bằng cách `SUM(DAU)`, cùng một người đăng nhập nhiều ngày bị đếm nhiều lần. Muốn `COUNT(DISTINCT user_id)` tuần, cần nguồn **event-level user IDs** hoặc một cấu trúc mergeable distinct sketch được kiểm soát sai số; không thể khôi phục chính xác union của users chỉ từ chuỗi các DAU counts.

### 27.1. Rolling distinct users phải tính union trên window

Rolling 7d active users không bằng tổng DAU 7d, cũng không bằng trung bình DAU. Nó là:

\[
\mathrm{ActiveUsers}_{7d}(t)
=\left|\bigcup_{j=0}^{6}
\mathrm{UsersActive}(t-j)\right|.
\]

Khi dùng SQL có event table, cần DISTINCT user ID trên **khung 7 ngày** và kiểm tra consent/privacy scope. Các hệ thống lớn có thể dùng HLL sketches, nhưng **ước lượng distinct** có sai số và chỉ dùng được nếu sketch có hỗ trợ merge đúng.

## 28. Base R: tái tạo chuỗi 14 ngày và tuần kết thúc Chủ nhật

Mã **base R** dưới đây tự chứa, chỉ dùng `Date` và các phép tính của base R. Trong tình huống này các ngày đã được quy về **lịch Asia/Ho_Chi_Minh** trước khi dựng bảng; dữ liệu event timestamp thô cần chuyển timezone trước khi cắt ngày.

~~~r
days <- as.Date("2026-01-05") + 0:13
orders <- c(
  10, 12, 8, 0, NA, 20, 10,
  14, 16, 18, 10, 12, 22, 18
)
net_revenue_vnd <- c(
  1000000,1440000,880000,0,NA,2600000,1300000,
  1820000,2240000,2700000,1200000,1680000,3300000,2880000
)
sessions <- c(
  100,120,80,90,NA,200,100,
  140,160,180,125,150,220,180
)

daily <- data.frame(
  event_date = days,
  orders = orders,
  net_revenue_vnd = net_revenue_vnd,
  sessions = sessions,
  stringsAsFactors = FALSE
)
daily$source_complete <- with(
  daily,
  !is.na(orders) &
  !is.na(net_revenue_vnd) &
  !is.na(sessions)
)

stopifnot(
  nrow(daily) == 14L,
  !anyDuplicated(daily$event_date),
  sum(daily$source_complete) == 13L,
  is.na(daily$orders[5]),
  daily$orders[4] == 0,
  daily$sessions[4] == 90
)

# POSIXlt$wday: CN=0, T2=1, ... T7=6.
# Số ngày kể từ thứ Hai: (wday+6) %% 7.
weekday_from_sunday <- as.POSIXlt(daily$event_date)$wday
days_since_monday <- (weekday_from_sunday + 6) %% 7
daily$week_start <- daily$event_date - days_since_monday
daily$week_end <- daily$week_start + 6

summarize_week <- function(g) {
  n_expected <- nrow(g)
  n_covered <- sum(g$source_complete)
  final <- n_expected == 7L && n_covered == 7L
  data.frame(
    week_end = g$week_end[1],
    expected_days = n_expected,
    covered_days = n_covered,
    observed_orders = sum(g$orders, na.rm=TRUE),
    observed_revenue = sum(g$net_revenue_vnd, na.rm=TRUE),
    observed_sessions = sum(g$sessions, na.rm=TRUE),
    is_complete_week = final,
    final_orders = if (final) sum(g$orders) else NA_real_,
    final_conversion = if (final && sum(g$sessions)>0) {
      sum(g$orders)/sum(g$sessions)
    } else NA_real_
  )
}

weeks <- do.call(
  rbind,
  lapply(split(daily, daily$week_end), summarize_week)
)
rownames(weeks) <- NULL
weeks <- weeks[order(weeks$week_end), ]

stopifnot(
  nrow(weeks) == 2L,
  all(weeks$expected_days == 7),
  all(weeks$covered_days == c(6,7)),
  all(weeks$observed_orders == c(60,110)),
  all(weeks$observed_revenue == c(7220000,15820000)),
  all(weeks$observed_sessions == c(690,1155)),
  is.na(weeks$final_orders[1]),
  weeks$final_orders[2] == 110,
  abs(weeks$final_conversion[2]-110/1155)<1e-12
)
print(weeks)
~~~

### 28.1. Vì sao tổng có `na.rm=TRUE` vẫn cần coverage flag?

Base R `sum(c(10,NA,20),na.rm=TRUE)=30` cho **tổng quan sát**, nhưng không có nghĩa tổng của cả ba ngày là 30. Vì thế `summarize_week` giữ cả `observed_orders` và `final_orders`: cái thứ hai **NA** nếu ngày thiếu.

Nếu một group **toàn NA**, `sum(x, na.rm=TRUE)` trả 0, không phải bằng chứng có **0 giao dịch**. Trong production nên trả **NA khi không có quan sát hợp lệ** và có flag coverage riêng; bộ ví dụ có ít nhất sáu ngày quan sát mỗi tuần.

## 29. Base R: rolling 3/7 ngày strict và rolling tỷ lệ

Hàm này làm việc trên một vector đã **calendar-aligned**. Nó chỉ trả kết quả khi có đủ **k quan sát không-NA trong đúng k ngày liên tiếp**.

~~~r
rolling_complete <- function(x, k, fun=sum) {
  if (!is.numeric(x) || k <= 0L) {
    stop("x phải numeric, k phải dương.")
  }
  vapply(
    seq_along(x),
    function(i) {
      if (i < k) return(NA_real_)
      w <- x[(i-k+1L):i]
      if (anyNA(w)) return(NA_real_)
      as.numeric(fun(w))
    },
    numeric(1)
  )
}

daily$orders_3d_sum <- rolling_complete(
  daily$orders, 3L, sum
)
daily$orders_3d_mean <- rolling_complete(
  daily$orders, 3L, mean
)
daily$orders_7d_sum <- rolling_complete(
  daily$orders, 7L, sum
)
daily$orders_7d_mean <- rolling_complete(
  daily$orders, 7L, mean
)
daily$sessions_7d_sum <- rolling_complete(
  daily$sessions, 7L, sum
)
daily$revenue_7d_sum <- rolling_complete(
  daily$net_revenue_vnd, 7L, sum
)
daily$conversion_7d <- with(
  daily, ifelse(
    !is.na(sessions_7d_sum) & sessions_7d_sum>0,
    orders_7d_sum/sessions_7d_sum,
    NA_real_
  )
)
daily$aov_7d <- with(
  daily, ifelse(
    !is.na(orders_7d_sum) & orders_7d_sum>0,
    revenue_7d_sum/orders_7d_sum,
    NA_real_
  )
)

# Vị trí 1=05/01, 8=12/01, 12=16/01, 14=18/01.
stopifnot(
  is.na(daily$orders_3d_mean[6]),
  daily$orders_3d_sum[8] == 44,
  daily$orders_3d_sum[14] == 52,
  abs(daily$orders_3d_mean[14]-52/3)<1e-12,
  is.na(daily$orders_7d_sum[11]),
  daily$orders_7d_sum[12] == 100,
  daily$orders_7d_sum[13] == 102,
  daily$orders_7d_sum[14] == 110,
  daily$sessions_7d_sum[12] == 1055,
  daily$sessions_7d_sum[14] == 1155,
  abs(daily$conversion_7d[12]-100/1055)<1e-12,
  abs(daily$conversion_7d[14]-110/1155)<1e-12,
  daily$revenue_7d_sum[14] == 15820000
)
print(daily[, c(
  "event_date", "orders", "orders_3d_mean",
  "orders_7d_sum", "orders_7d_mean",
  "conversion_7d", "aov_7d"
)])
~~~

### 29.1. Dự báo đầu ngày 18/01 trong base R

~~~r
# Lag một ngày để loại kết quả 18/01 khỏi feature 18/01.
prior_day_orders <- c(NA_real_, head(daily$orders, -1))
daily$ma7_prior_to_today <- rolling_complete(
  prior_day_orders, 7L, mean
)
stopifnot(
  abs(daily$ma7_prior_to_today[14]-102/7)<1e-12
)
print(daily$ma7_prior_to_today[14])
~~~

Không đưa cột `orders_7d_mean` của chính ngày 18/01 làm feature dự báo **đầu ngày 18/01**, vì nó đã chứa actual ngày 18/01. Nhưng có thể dùng trailing mean tại 18/01 để dự báo **19/01** nếu dữ liệu ngày 18/01 đã đầy đủ khi dự báo.

## 30. Base R: resample theo calendar ngày HCM từ timestamp UTC

Ví dụ này **độc lập** với dữ liệu hai tuần.

~~~r
utc_events <- as.POSIXct(
  c(
    "2026-01-05 16:30:00",
    "2026-01-05 17:30:00",
    "2026-01-06 02:00:00",
    "2026-01-06 12:00:00"
  ),
  tz="UTC"
)
amounts <- c(100000,200000,150000,50000)
utc_dates <- as.Date(utc_events, tz="UTC")
hcm_dates <- as.Date(
  utc_events, tz="Asia/Ho_Chi_Minh"
)
by_utc <- tapply(amounts, utc_dates, sum)
by_hcm <- tapply(amounts, hcm_dates, sum)

stopifnot(
  identical(as.numeric(by_utc), c(300000,200000)),
  identical(as.numeric(by_hcm), c(100000,400000)),
  sum(by_utc) == sum(by_hcm),
  sum(by_hcm) == 500000
)
print(by_utc)
print(by_hcm)
~~~

**Lưu ý:** phải đảm bảo máy/môi trường R có cơ sở timezone hỗ trợ `Asia/Ho_Chi_Minh`. Với dữ liệu từ nhiều khu vực, dùng UTC cho storage/instant, sau đó chuyển sang **reporting timezone** một cách có chủ đích trước khi xác định ngày địa phương.

## 31. PostgreSQL: tạo calendar spine và tính tuần

Giả định các trường flow là **giá trị trên một ngày** đã đối soát. Dùng `VALUES` để có thể đọc logic mà không cần cơ sở dữ liệu nguồn; truy vấn này không đọc bảng thật.

~~~sql
WITH source_data(
  event_date, orders, net_revenue_vnd, sessions, source_complete
) AS (
  VALUES
    (DATE '2026-01-05',10::numeric,1000000::numeric,100::numeric,TRUE),
    (DATE '2026-01-06',12::numeric,1440000::numeric,120::numeric,TRUE),
    (DATE '2026-01-07', 8::numeric, 880000::numeric, 80::numeric,TRUE),
    (DATE '2026-01-08', 0::numeric,      0::numeric, 90::numeric,TRUE),
    (DATE '2026-01-09', NULL::numeric,NULL::numeric,NULL::numeric,FALSE),
    (DATE '2026-01-10',20::numeric,2600000::numeric,200::numeric,TRUE),
    (DATE '2026-01-11',10::numeric,1300000::numeric,100::numeric,TRUE),
    (DATE '2026-01-12',14::numeric,1820000::numeric,140::numeric,TRUE),
    (DATE '2026-01-13',16::numeric,2240000::numeric,160::numeric,TRUE),
    (DATE '2026-01-14',18::numeric,2700000::numeric,180::numeric,TRUE),
    (DATE '2026-01-15',10::numeric,1200000::numeric,125::numeric,TRUE),
    (DATE '2026-01-16',12::numeric,1680000::numeric,150::numeric,TRUE),
    (DATE '2026-01-17',22::numeric,3300000::numeric,220::numeric,TRUE),
    (DATE '2026-01-18',18::numeric,2880000::numeric,180::numeric,TRUE)
),
calendar_spine AS (
  SELECT gs::date AS event_date
  FROM GENERATE_SERIES(
    TIMESTAMP '2026-01-05 00:00:00',
    TIMESTAMP '2026-01-18 00:00:00',
    INTERVAL '1 day'
  ) AS gs
),
daily AS (
  SELECT
    c.event_date,
    COALESCE(s.source_complete, FALSE) AS complete,
    CASE WHEN s.source_complete = TRUE
      THEN s.orders ELSE NULL END AS orders,
    CASE WHEN s.source_complete = TRUE
      THEN s.net_revenue_vnd ELSE NULL END AS net_revenue_vnd,
    CASE WHEN s.source_complete = TRUE
      THEN s.sessions ELSE NULL END AS sessions,
    DATE_TRUNC('week', c.event_date::timestamp)::date AS week_start
  FROM calendar_spine AS c
  LEFT JOIN source_data AS s
    ON s.event_date = c.event_date
),
weekly AS (
  SELECT
    week_start,
    (week_start + 6) AS week_end_sunday,
    COUNT(*) AS calendar_days,
    COUNT(*) FILTER (WHERE complete) AS covered_days,
    SUM(orders) AS observed_orders,
    SUM(net_revenue_vnd) AS observed_revenue_vnd,
    SUM(sessions) AS observed_sessions
  FROM daily
  GROUP BY week_start
)
SELECT
  week_start,
  week_end_sunday,
  calendar_days,
  covered_days,
  observed_orders,
  observed_revenue_vnd,
  observed_sessions,
  CASE WHEN calendar_days=7 AND covered_days=7
    THEN observed_orders ELSE NULL END AS final_orders,
  CASE WHEN calendar_days=7 AND covered_days=7
    THEN observed_revenue_vnd ELSE NULL END AS final_revenue_vnd,
  CASE WHEN calendar_days=7 AND covered_days=7
    THEN observed_orders/NULLIF(observed_sessions,0)
    ELSE NULL END AS final_conversion
FROM weekly
ORDER BY week_start;
~~~

**Kết quả kỳ vọng:** 05–11/01 có `6/7, observed_orders=60, final_orders=NULL`; 12–18/01 có `7/7, final_orders=110, revenue=15.820.000, conversion=110/1155`. `DATE_TRUNC('week', timestamp)` của PostgreSQL bám tuần ISO bắt đầu **thứ Hai** cho kiểu timestamp dùng ở đây; `week_end_sunday=week_start+6`.

### 31.1. Tại sao SQL `SUM` có thể trả NULL?

SQL `SUM` bỏ qua các giá trị NULL, nhưng nếu **tất cả hàng** trong nhóm là NULL thì kết quả là NULL, không tự trả 0. Điều này hữu ích để phân biệt “không có dữ liệu” với “tất cả dữ liệu đã xác minh và bằng 0”. Dù vậy, một nhóm có 6 ngày quan sát và một ngày NULL vẫn cho SUM observed, nên **bắt buộc có covered_days** để ngăn gọi đó là final.

### 31.2. Một bảng event thô cần bước khác trước

Khi nguồn là `orders(order_id, completed_at, net_revenue_vnd, status)` và `sessions(session_id, started_at)`, cần:

- Dedup order theo quy tắc business ID/status.
- Chuyển event time sang reporting timezone.
- Aggregate **orders** và **sessions** **riêng** về **một dòng/ngày**.
- JOIN hai bảng daily aggregates trên calendar spine.
- Kiểm tra completed watermark của cả hai nguồn.

**Không JOIN thẳng từng order với từng session theo ngày** rồi `COUNT(*)/SUM(revenue)`; ngày có m orders và n sessions có thể tạo **m×n** hàng.

## 32. PostgreSQL: rolling trên một calendar spine đầy đủ

Ví dụ truy vấn production bên dưới giả định đã có `daily_metrics(event_date, orders, net_revenue_vnd, sessions, source_complete)` với **một dòng/ngày** và dữ liệu đã quy về timezone báo cáo. Nó tạo spine từ 05–18/01 và tính cửa sổ theo **số ngày lịch**, không theo số dòng sự kiện bất quy tắc.

~~~sql
WITH calendar_spine AS (
  SELECT gs::date AS event_date
  FROM GENERATE_SERIES(
    TIMESTAMP '2026-01-05 00:00:00',
    TIMESTAMP '2026-01-18 00:00:00',
    INTERVAL '1 day'
  ) AS gs
),
daily AS (
  SELECT
    c.event_date,
    CASE WHEN d.source_complete = TRUE
      THEN d.orders::numeric ELSE NULL END AS orders,
    CASE WHEN d.source_complete = TRUE
      THEN d.net_revenue_vnd::numeric ELSE NULL END
      AS net_revenue_vnd,
    CASE WHEN d.source_complete = TRUE
      THEN d.sessions::numeric ELSE NULL END AS sessions
  FROM calendar_spine AS c
  LEFT JOIN daily_metrics AS d
    ON d.event_date = c.event_date
),
rolling_raw AS (
  SELECT
    event_date,
    orders,
    COUNT(orders) OVER w3 AS n_orders_3d,
    SUM(orders) OVER w3 AS orders_3d_observed,
    COUNT(orders) OVER w7 AS n_orders_7d,
    COUNT(sessions) OVER w7 AS n_sessions_7d,
    COUNT(net_revenue_vnd) OVER w7 AS n_revenue_7d,
    SUM(orders) OVER w7 AS orders_7d_observed,
    SUM(sessions) OVER w7 AS sessions_7d_observed,
    SUM(net_revenue_vnd) OVER w7 AS revenue_7d_observed
  FROM daily
  WINDOW
    w3 AS (
      ORDER BY event_date
      ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ),
    w7 AS (
      ORDER BY event_date
      ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    )
)
SELECT
  event_date,
  CASE WHEN n_orders_3d = 3
    THEN orders_3d_observed ELSE NULL END AS orders_3d_sum,
  CASE WHEN n_orders_3d = 3
    THEN orders_3d_observed/3 ELSE NULL END AS orders_3d_mean,
  CASE WHEN n_orders_7d = 7
    THEN orders_7d_observed ELSE NULL END AS orders_7d_sum,
  CASE WHEN n_orders_7d = 7
    THEN orders_7d_observed/7 ELSE NULL END AS orders_7d_mean,
  CASE
    WHEN n_orders_7d=7 AND n_sessions_7d=7
    THEN orders_7d_observed/NULLIF(sessions_7d_observed,0)
    ELSE NULL
  END AS conversion_7d,
  CASE
    WHEN n_revenue_7d=7 AND n_orders_7d=7
    THEN revenue_7d_observed/NULLIF(orders_7d_observed,0)
    ELSE NULL
  END AS aov_7d
FROM rolling_raw
ORDER BY event_date;
~~~

### 32.1. Vì sao SQL `ROWS` không đủ nếu bảng thiếu ngày?

`ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` đúng nghĩa **bảy hàng**, không nhất thiết bảy ngày. `calendar_spine` bảo đảm có một hàng cho mỗi ngày kể cả missing, nên bảy hàng bằng bảy ngày lịch. Nếu chạy trực tiếp window function trên `orders_events`, bảy hàng có thể thuộc một buổi sáng; nếu chạy trên `daily_metrics` nhưng bỏ ngày thiếu, cửa sổ có thể kéo qua hơn một tuần.

### 32.2. Đừng làm tròn số tiền trước khi chia

Trong SQL, dùng kiểu `numeric`/`decimal` cho tiền và tỷ số quan trọng; tránh ép về integer trong phép chia làm mất phần thập phân, rồi mới định dạng `ROUND(rate*100,2)` cho báo cáo. Thứ tự **lọc status → aggregate đúng grain → chia → định dạng** quan trọng hơn số chữ số hiển thị.

## 33. Tóm tắt logic bằng sơ đồ xử lý

~~~mermaid
flowchart TD
    A["Raw events / daily source"] --> B["Xác định event-time và reporting timezone"]
    B --> C["Dedup ID, scope, status, tiền, metric grain"]
    C --> D["Calendar spine + coverage/watermark"]
    D --> E{"Câu hỏi cần gì?"}
    E -->|"Theo kỳ lịch"| F["Resample: ngày / tuần / tháng"]
    E -->|"Cửa sổ dịch chuyển"| G["Rolling 3/7 ngày strict"]
    E -->|"Dự báo"| H["Trailing/lagged features theo forecast origin"]
    F --> I["Quy tắc theo metric: SUM/LAST/RATIO/DISTINCT"]
    G --> I
    H --> I
    I --> J{"Dữ liệu kỳ/cửa sổ đủ?"}
    J -->|Không| K["Giữ observed + coverage; final = NA"]
    J -->|Có| L["Final metric + QA đối soát"]
    K --> M["Báo cáo điều kiện và giới hạn"]
    L --> M
~~~

Điểm cần nhớ: **coverage và metric semantics đứng trước phép tổng hợp**. Tăng tần suất, tính trung bình hay tạo một biểu đồ mượt không chữa được dữ liệu thiếu hoặc sai mẫu số.

## 34. Kiểm toán kết quả: kiểm tra khóa, thời gian, coverage và đơn vị

Một bài phân tích đúng phải chứng minh con số được sinh từ **các ngày nào**, **các hàng nào** và **những nguồn nào đã đủ**.

| Kiểm tra | Kết quả đúng trong bài | Ý nghĩa |
| --- | --- | --- |
| Lưới ngày | **14 ngày** từ 05–18/01, không trùng | Một hàng/ngày |
| Ngày đủ | **13/14** | 09/01 thiếu |
| Ngày 08/01 | Orders=**0**, sessions=**90**, complete=TRUE | Zero thật |
| Ngày 09/01 | Orders, revenue, sessions = **NA** | Unknown |
| W1 | **6/7** ngày, observed orders **60** | Final tuần = **NA** |
| W1 observed revenue | **7,22m VND** | Không gọi doanh thu tuần hoàn chỉnh |
| W1 observed sessions | **690** | Observed conversion **60/690** |
| W2 | **7/7** ngày | Final tuần hợp lệ |
| W2 final orders | **110** | SUM đúng bảy ngày |
| W2 final net revenue | **15,82m VND** | SUM flow |
| W2 final sessions | **1.155** | SUM sessions cùng scope |
| W2 final conversion | **9,5238%** | 110/1155 |
| Jan16 rolling 7d orders | **100** | Cửa sổ 10–16/01 |
| Jan16 rolling 7d sessions | **1.055** | Cửa sổ tương ứng |
| Jan16 rolling conversion | **9,4787%** | 100/1055 |
| Jan18 rolling 7d orders | **110** | 12–18/01 |
| Jan18 rolling 7d mean | **15,7143 đơn/ngày** | 110/7 |
| Jan18 rolling 3d orders | **52** | 16–18/01 |
| Jan18 rolling 3d mean | **17,3333 đơn/ngày** | 52/3 |
| Jan18 rolling AOV 7d | **143.818,18 VND/đơn** | 15.820.000/110 |
| Jan18 forecast feature at day start | **102/7=14,5714** | Chỉ dữ liệu tới 17/01 |
| January extract observed orders | **170** | Không phải total January final |
| January extract observed revenue | **23,04m VND** | 05–18/01, thiếu ngày |
| Thời điểm as-of | **18/01/2026 23:59:59 +07** | Không có dữ liệu tương lai |
| UTC→HCM example total | **500k VND** | Tổng không đổi, ngày có thể đổi |

### 34.1. Những kiểm tra không chỉ là số học

**Khóa và nguồn:** dedup `order_id`/`session_id`/event IDs; bảo đảm một completed order chỉ được tính một lần. Nếu bảng daily có **một dòng/ngày×vùng**, trước khi rolling tổng toàn quốc phải tổng hợp vùng đúng scope và QA đủ vùng/ngày.

**Thời gian:** xác định event time, timezone, calendar week anchor, interval start/end, cutoff as-of và late data. Kiểm tra sự kiện sát nửa đêm, tháng chuyển năm, tuần ISO và DST đối với vùng có đổi giờ.

**Định nghĩa tiền:** net revenue VND đã loại khoản không thuộc doanh thu, refund xử lý theo thời điểm và policy; không tự lấy GMV/amount invoice làm net realized revenue.

**Coverage:** pipeline watermark từng nguồn; một ngày đủ đơn nhưng thiếu sessions **không đủ** cho conversion final. Một tháng chưa hết không thể thành final chỉ vì resample có trả ra hàng tháng.

**Window:** minimum observations, vị trí nhãn kết quả, current-day inclusion, lag khi forecast, sự khác nhau giữa 7 hàng và 7 ngày.

**Đối soát:** tổng các ngày trong W2 phải bằng tổng W2; rolling ngày 18/01 phải khớp W2 **chỉ vì hai cửa sổ trùng nhau**; không nhân đôi tiền qua JOIN.

## 35. Những lỗi thường gặp và cách phát hiện

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `sum()` mọi cột khi resample | Cộng stock/rate sai | Phân loại flow, stock, ratio, distinct |
| Gộp tuần không chốt Chủ nhật | Lệch lịch so với vận hành | Chọn anchor, start/end và label rõ |
| Nhầm `W-MON` là tuần thứ Hai–Chủ nhật mặc định | Dịch tuần một ngày | Kiểm tra bin theo nhãn/closed |
| Dùng `event_ingested_at` làm ngày kinh doanh | Late arrivals bị đẩy sang ngày khác | Event time đúng policy |
| Group UTC nhưng báo ngày HCM | Lệch qua nửa đêm | Chuyển timezone trước bucket |
| Bỏ ngày không có dòng rồi rolling 7 rows | Cửa sổ có thể dài hơn 7 ngày | Calendar spine |
| Tự `fillna(0)` một ngày thiếu pipeline | Tạo zero giả, tăng trưởng sai | Cờ coverage, final NA |
| Coi ngày 0 đơn là missing | Loại bằng chứng zero thật | Distinguish verified zero vs unknown |
| W1 observed=60 được coi full-week | So WoW phóng đại | Final NA khi 6/7 |
| `mean(daily_conversion)` | Sai trọng số phiên | `sum(orders)/sum(sessions)` |
| `mean(daily_AOV)` | Sai trọng số số đơn | `sum(revenue)/sum(orders)` |
| Tính tỷ lệ khi sessions=0 | Chia 0/vô nghĩa | Gán NA và QA scope |
| `SUM(DAU)` thành WAU | Một người bị đếm nhiều lần | COUNT DISTINCT trên union users |
| Cộng số dư cuối mỗi ngày | Stock bị nhân theo ngày | Last valid snapshot theo kỳ |
| Bỏ `min_periods` khi cần strict | Partial rolling bị coi full window | `min_periods=k` và coverage |
| `rolling(7)` trên event rows | Bảy event ≠ bảy ngày | Aggregate ngày trước rolling |
| Dùng centered MA làm feature tại ngày t | Chứa dữ liệu tương lai | Trailing/shift và as-of |
| Dùng trailing MA có current-day để dự báo đầu ngày | Leakage từ ngày chưa xong | `shift(1)` hoặc lag features |
| Lấy ma7 tại 18/01 và gọi forecast actual 18/01 | Metric dùng chính label | Forecast ngày 19/01, hoặc shift cho 18/01 |
| Gọi rolling 7d tại mọi t là “tuần này” | Cửa sổ vắt ranh giới tuần | Phân biệt fixed weekly vs rolling |
| Gọi 05–18/01 là January full | Partial month | Month completeness/MTD policy |
| So MTD 18 ngày với tháng trước 31 ngày | Khác exposure time | Compare elapsed day/coverage alignment |
| So cuối tuần với đầu tuần không xét thứ | Seasonality | Weekday matching/seasonal baselines |
| Dùng bảy ngày calendar cho hệ chỉ hoạt động ngày làm việc | Window mismatch | Business calendar nếu mục tiêu là ngày làm việc |
| Rolling mean làm mượt một outlier ingestion | Che lỗi dữ liệu | QA outlier gốc trước smoothing |
| Không tính uncertainty khi rolling overlap | Các điểm phụ thuộc lẫn nhau | Time-series robust validation |
| Random split các ngày để test forecasting | Rò rỉ tương lai/mùa vụ | Rolling-origin/forward validation |
| Backtest bằng dữ liệu đã backfill sau forecast | Hindsight bias | As-of history/watermark |
| SQL `ROWS 6 PRECEDING` trên sparse daily | Không đúng bảy ngày lịch | Generate calendar spine |
| COUNT(*) sau JOIN order–sessions raw | m×n fanout | Aggregate riêng theo ngày trước JOIN |
| Đặt tất cả metric chung một ylabel không đơn vị | Người xem nhầm tiền/đơn/rate | Tên metric + unit + frequency rõ |
| Chỉ hiện đường mượt không hiện coverage | Missing bị giấu | Raw series, coverage, annotations |

## 36. Thiết kế dashboard hỗ trợ quyết định

Một dashboard đáng tin nên bố trí:

1. **Dải thông tin dữ liệu**: timezone `Asia/Ho_Chi_Minh`, as-of `18/01/2026 23:59:59 +07`, tuần bắt đầu thứ Hai, kỳ nào **COMPLETE/INCOMPLETE**.
2. **Raw daily chart**: orders theo ngày; đánh dấu 08/01 = **0 thật** và 09/01 = **missing**, không vẽ line nối qua missing như đã biết.
3. **Weekly scorecard**: W1 observed 60 **6/7** và final **NA**; W2 final 110 **7/7**; không hiện WoW % như một kết luận.
4. **Trailing rolling chart**: orders 3d mean, 7d mean, với trục đơn/ngày; chỉ hiện điểm đủ cửa sổ.
5. **Conversion chart**: `sum(orders)/sum(sessions)` cho cùng kỳ; hiện số phiên mẫu số; không dùng trung bình các tỷ lệ ngày.
6. **Revenue/AOV**: net revenue theo tuần và AOV trên số đơn; gắn đơn vị VND và coverage.
7. **Khu vực caveat**: thiếu ngày 09/01, cần backfill trước khi báo cáo tăng trưởng giữa W1 và W2; tháng January chưa được chốt.

### 36.1. Một đoạn báo cáo quản lý đúng phạm vi

> “Theo tuần thứ Hai–Chủ nhật ở timezone Việt Nam, tuần 12–18/01/2026 đã đủ dữ liệu bảy ngày với **110 đơn hoàn tất**, **15,82 triệu VND doanh thu thuần** và **1.155 phiên**, tỷ lệ đơn/phiên **9,52%** theo định nghĩa báo cáo. Tuần 05–11/01 quan sát được **60 đơn, 7,22 triệu VND và 690 phiên** nhưng thiếu nguồn ngày **09/01**, nên chúng tôi **chưa công bố** tổng tuần cuối kỳ hoặc tốc độ tăng trưởng WoW. Tại 18/01, trailing mean 7 ngày đạt **15,71 đơn/ngày** và trailing mean 3 ngày **17,33 đơn/ngày**, đều chỉ là thống kê mô tả gần đây. Cần backfill và xác nhận coverage tuần đầu trước khi kết luận về tăng trưởng, sau đó kiểm tra thứ trong tuần, chiến dịch và khả năng dự báo ngoài mẫu.”

Không nói “tỷ lệ chuyển đổi chắc chắn tăng” hoặc “MA3 cao hơn MA7 nên thị trường đang tăng trưởng dài hạn” khi chỉ có đoạn dữ liệu ngắn, coverage không đồng đều và chưa có mô hình cầu.

## 37. Bài tập thực hành

**Dữ liệu sử dụng:** bảng 14 ngày 05–18/01/2026 trong mục 5, với **09/01 thiếu dữ liệu** và **08/01 thật sự 0 đơn**. Trừ khi ghi rõ **“ví dụ độc lập”**, mọi bài tập dùng cùng một bộ dữ liệu; không cộng các ví dụ độc lập vào bảng 14 ngày. Tháng/ngày báo cáo theo `Asia/Ho_Chi_Minh`, tuần thứ Hai–Chủ nhật, cửa sổ rolling trailing gồm **ngày hiện tại** trừ khi ghi dự báo đầu ngày.

### Bài 1 — Grain và event time

Nếu mỗi đơn có nhiều dòng mặt hàng và nhiều status events, tại sao không thể lấy `COUNT(*)` trên toàn event log rồi resample theo ngày để báo “số đơn hoàn tất”? Cần chọn grain, ID và timestamp thế nào?

### Bài 2 — Tổng quan sát W1

Tính **observed orders**, **observed net revenue** và **observed sessions** từ 05–11/01, bỏ qua ngày 09/01 **chỉ với nhãn thiếu**. Có được gọi đó là **full weekly total** không?

### Bài 3 — Tổng hoàn chỉnh W2

Tính đơn, doanh thu thuần và sessions của tuần 12–18/01. Đây là giá trị **flow** hay **snapshot cuối kỳ**?

### Bài 4 — Ngày 0 và ngày thiếu

Ngày 08/01 có orders=0, sessions=90; ngày 09/01 không đủ cả ba nguồn. Tỷ lệ chuyển đổi ngày 08 và ngày 09 khác nhau thế nào?

### Bài 5 — Coverage tuần

Tính coverage W1 và W2. Nếu dashboard yêu cầu full-week final, điền `weekly_orders_final` cho mỗi tuần như thế nào?

### Bài 6 — Growth naïve

Tính số học `(110-60)/60` trên observed orders W2 và W1. Vì sao không trình bày con số này là tăng trưởng WoW đã được xác nhận?

### Bài 7 — So cùng sáu ngày trong tuần

Nếu muốn đối chiếu cùng thứ trong tuần bằng cách **loại thứ Sáu** khỏi cả hai tuần, tuần W2 còn bao nhiêu đơn? So với sáu ngày đã quan sát của W1, tỷ lệ thay đổi là bao nhiêu? Có thể coi đó là tăng trưởng cả tuần không?

### Bài 8 — Conversion W2

Tính `orders/sessions` của W2 đến bốn chữ số thập phân ở đơn vị **%**. Vì sao không chia cho số ngày?

### Bài 9 — Conversion quan sát W1

Tính observed-only conversion của W1, giải thích **mẫu số** và vì sao không gọi đây là final conversion rate cả tuần.

### Bài 10 — Trung bình hai tỷ lệ ngày

**Ví dụ độc lập:** ngày A có 1 đơn/10 sessions, ngày B có 1 đơn/100 sessions. Tính mean of daily rates và pooled rate; metric nào đo conversion trên tổng sessions?

### Bài 11 — AOV W2

Tính AOV W2 từ doanh thu thuần 15.820.000 VND và 110 đơn. Có nên lấy trung bình đơn giản AOV của bảy ngày không?

### Bài 12 — Trailing 3d ngày 12/01

Ngày 10, 11, 12/01 lần lượt có 20, 10, 14 đơn. Tính rolling sum và rolling mean 3d tại 12/01, cùng đơn vị cho từng giá trị.

### Bài 13 — Trailing 3d ngày 18/01

Ngày 16, 17, 18/01 có 12, 22, 18 đơn. Tính rolling sum và rolling mean tại 18/01; so mean này với rolling 7d cùng ngày.

### Bài 14 — Rolling strict qua ngày thiếu

Tại 10/01, rolling 3d dùng 08, 09, 10/01. Với `min_periods=3` và calendar grid đầy đủ, rolling mean trả gì? Nếu gán 09/01=0 sẽ trả gì và tại sao phép gán ấy không hợp lệ?

### Bài 15 — Rolling 7d tại 16/01

Viết đủ bảy ngày trong cửa sổ 16/01 và tính sum, mean orders cùng sessions 7d. Vì sao thống kê này **không** là tổng tuần W2?

### Bài 16 — Rolling 7d tại 18/01

Tính rolling sum và mean orders 7d tại 18/01. Vì sao sum trùng W2 trong bài nhưng không phải một tính chất chung của mọi ngày?

### Bài 17 — Conversion rolling 7d tại 16/01

Tính pooled rolling conversion tại 16/01 từ 100 đơn/1.055 sessions. So với **trung bình không trọng số** của năm ngày 10% và hai ngày 8%.

### Bài 18 — Những rolling windows 7d có NA

Với nguồn thiếu ngày 09/01 và mẫu bắt đầu 05/01, cho biết vì sao rolling 7d tới 15/01 là NA và **ngày đầu tiên** có thể có rolling 7d strict hợp lệ.

### Bài 19 — `min_periods=6` thay vì 7

Ở 11/01, một cửa sổ bảy ngày gồm sáu ngày quan sát và một ngày thiếu. Nếu `rolling(7,min_periods=6).mean()` dùng các ngày quan sát, kết quả bao nhiêu? Vì sao phải gắn nhãn “observed-day mean” thay vì MA7 final?

### Bài 20 — Dự báo đầu ngày 18/01

Tính naive MA7 để dự báo **đầu ngày 18/01** từ các ngày 11–17/01. Nếu dùng MA7 tính **sau khi kết thúc 18/01**, có lỗi gì?

### Bài 21 — Dự báo ngày 19/01 sau khi chốt ngày 18

Tính forecast naïve `\hat y_{19/01}=MA7(18/01)`. Có đủ dữ liệu trong bộ học tập để tính MAE của dự báo này không?

### Bài 22 — Month-end vs phần dữ liệu đã thấy

Tính observed orders/revenue/sessions trên 05–18/01. Có thể gọi đó là **January 2026 final** hoặc **January MTD từ 01/01** không? Giải thích.

### Bài 23 — Tuần lịch và rolling 7d

Ở 16/01, rolling 7d bao gồm ngày nào, và tuần báo cáo thứ Hai–Chủ nhật chứa 16/01 bao gồm ngày nào? Vì sao không đặt cùng nhãn “this week”?

### Bài 24 — UTC sang HCM

**Ví dụ độc lập:** bốn event UTC có doanh thu lần lượt 100k tại 05/01 16:30, 200k tại 05/01 17:30, 150k tại 06/01 02:00 và 50k tại 06/01 12:00. Tính revenue theo ngày UTC và ngày HCM, rồi đối soát tổng.

### Bài 25 — Stock khác flow

**Ví dụ độc lập:** tồn kho cuối thứ Hai =100 sản phẩm, cuối thứ Ba =120. Nếu muốn “tồn kho cuối ngày thứ Ba”, dùng SUM, MEAN hay LAST? Nếu muốn **số đơn hoàn tất hai ngày**, quy tắc có giống vậy không?

### Bài 26 — Distinct users không cộng theo ngày

**Ví dụ độc lập:** ngày A có users `{U1,U2,U3}`, ngày B có `{U2,U3,U4}`. Tính tổng DAU và distinct active users trong cả hai ngày. Phải lưu gì để tính đúng union?

### Bài 27 — Các hàng bất quy tắc

Một nguồn sự kiện có bảy giao dịch trong hai giờ, nhưng code dùng `rolling(window=7)` trên bảy event rows. Kết quả có thể gọi là số giao dịch trong bảy ngày không? Muốn rolling 7 ngày lịch nên biến đổi nguồn thế nào?

### Bài 28 — JOIN raw gây fanout

**Ví dụ độc lập:** một ngày có hai orders và ba sessions, mỗi nguồn chứa một dòng/event. Nếu JOIN thẳng theo `date` rồi `COUNT(*)`, có bao nhiêu hàng? Đếm orders/sessions và doanh thu bằng cách nào?

### Bài 29 — Business calendar và DST

Một đội chỉ làm việc thứ Hai–thứ Sáu. “Rolling 7 ngày lịch” có đồng nghĩa “rolling 7 ngày làm việc” không? Ở vùng có DST, rolling 168 giờ có nhất thiết bằng bảy ngày lịch không?

### Bài 30 — Viết đoạn báo cáo quyết định

Viết **5–8 câu** nêu week definition/timezone, W1 incomplete và W2 complete với các con số, conversion W2, rolling 7d/3d tại 18/01, tác động của missingness đối với WoW và bước xử lý tiếp theo trước khi quyết định vận hành.

## 38. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở đáp án của 30 bài tập</summary>

**Bài 1:** Nếu một order có ba order lines và hai trạng thái, `COUNT(*)` sau JOIN/status log có thể đếm sáu dòng hoặc nhiều hơn chứ không đếm một đơn. Chọn grain **một order completed hợp lệ**, dedup `order_id` theo trạng thái/kỳ ghi nhận, lấy `completed_at` đã chuẩn hóa về timezone báo cáo rồi mới group ngày. Nếu source dùng event sourcing, cần giải quyết cập nhật/reversal/idempotency để xác nhận final completed count tại as-of.

**Bài 2:** W1 observed orders `10+12+8+0+20+10=\boxed{60}`; net revenue `1{,}00+1{,}44+0{,}88+0+2{,}60+1{,}30=\boxed{7{,}22}` triệu VND; sessions `100+120+80+90+200+100=\boxed{690}`. Coverage **6/7** do 09/01 thiếu, nên đây là **observed totals**, không phải full weekly final.

**Bài 3:** W2 orders `14+16+18+10+12+22+18=\boxed{110}`; revenue `1{,}82+2{,}24+2{,}70+1{,}20+1{,}68+3{,}30+2{,}88=\boxed{15{,}82}` triệu VND; sessions `140+160+180+125+150+220+180=\boxed{1.155}`. Cả ba là **flows đếm/cộng qua kỳ** sau khi được chốt đúng grain, không phải số dư snapshot cuối kỳ.

**Bài 4:** Ngày 08/01 conversion `0/90=\boxed{0\%}` do 0 đơn có thật, sessions dương và nguồn đầy đủ. Ngày 09/01 conversion **NA/UNKNOWN** vì cả hai thành phần chưa biết, không được suy `0\%`. Nếu sessions bằng 0 thì tỷ lệ cũng **không xác định** dù số đơn là 0.

**Bài 5:** W1 coverage `6/7\approx\boxed{85{,}71\%}` và `weekly_orders_final=NA`. W2 `7/7=\boxed{100\%}` và `weekly_orders_final=\boxed{110}`. Tỷ lệ coverage không phải tỷ lệ đơn hoàn tất; nó là mức đủ **ngày/nguồn dữ liệu**.

**Bài 6:** Phép tính trên observed totals `(110-60)/60=50/60\approx\boxed{83{,}33\%}`. Nhưng W1 thiếu ngày 09/01, nên **không có total W1 final**. Không thể kết luận WoW growth thực là 83,33%; phải backfill hoặc phân tích cùng coverage có nhãn phù hợp.

**Bài 7:** W2 loại thứ Sáu 16/01 có 12 đơn ⇒ `110-12=\boxed{98}` đơn; W1 giữ sáu ngày tương ứng, 60 đơn. Chênh matched-six-days `(98-60)/60=38/60\approx\boxed{63{,}33\%}`. Đó là **tỷ lệ trên sáu thứ giống nhau**, không là kết quả hai tuần đủ, và chưa bảo đảm ngày 09/01 missing không mang đặc tính quan trọng khác.

**Bài 8:** W2 conversion `110/1.155\approx0{,}0952381=\boxed{9{,}5238\%}`. Chia cho 7 sẽ tạo đơn/ngày, **không** tạo tỷ lệ trên phiên truy cập. Đây là tỷ lệ đếm đơn trên tổng phiên theo metric contract của bài.

**Bài 9:** W1 observed conversion `60/690\approx\boxed{8{,}6957\%}`. Mẫu số là **690 phiên trên sáu ngày có dữ liệu**, không phải tất cả phiên trong bảy ngày. Do 09/01 missing, đây không là final week conversion.

**Bài 10:** Daily rates **10%** và **1%**; mean of daily rates `(10+1)/2=\boxed{5{,}5\%}`, pooled rate `(1+1)/(10+100)=2/110\approx\boxed{1{,}8182\%}`. Pooled rate trả lời “đơn trên tổng sessions”. Hai ngày có trọng số sessions khác nhau nên không dùng mean 5,5% nếu mục tiêu là conversion qua tất cả phiên.

**Bài 11:** AOV W2 `15.820.000/110\approx\boxed{143.818{,}18\text{ VND/đơn}}`. Nếu trung bình AOV theo ngày, mỗi ngày có trọng số bằng nhau, còn số đơn từng ngày khác; muốn giá trị **trên một đơn bất kỳ trong tuần**, dùng tổng doanh thu/tổng đơn. Ngày 0 đơn không có daily AOV hợp lệ.

**Bài 12:** `20+10+14=\boxed{44\text{ đơn trong 3 ngày}}`, rolling mean `44/3\approx\boxed{14{,}6667\text{ đơn/ngày}}`. Cả ba ngày 10–12/01 đều complete.

**Bài 13:** `12+22+18=\boxed{52\text{ đơn trong 3 ngày}}`, rolling mean `52/3\approx\boxed{17{,}3333\text{ đơn/ngày}}`. Rolling 7d tại 18/01 là `110/7\approx15{,}7143` đơn/ngày; MA3 cao hơn MA7 là tín hiệu ngắn hạn của các ngày cuối, **không tự là chứng minh xu hướng dài hạn**.

**Bài 14:** Cửa sổ 08–10/01 có giá trị `[0,NA,20]`, nên rolling strict `min_periods=3` trả **NA**. Nếu tùy tiện gán 09/01=0, mean `(0+0+20)/3=\boxed{6{,}6667}` đơn/ngày là một con số **dựa trên dữ liệu được bịa**, không có cơ sở làm final. Nếu chỉ dùng hai ngày thấy được, mean 10 là observed-day mean, không là MA3 trên ba ngày hoàn chỉnh.

**Bài 15:** Rolling 7d tại 16/01 dùng **10,11,12,13,14,15,16/01**; sum orders `20+10+14+16+18+10+12=\boxed{100}`; mean `100/7\approx\boxed{14{,}2857}` đơn/ngày; sessions `200+100+140+160+180+125+150=\boxed{1.055}`. Nó chứa hai ngày 10–11/01 của W1 và năm ngày 12–16/01 của W2, nên **không** là tổng W2.

**Bài 16:** Rolling 7d ngày 18/01 dùng 12–18/01, sum `\boxed{110}`, mean `110/7\approx\boxed{15{,}7143}` đơn/ngày. Nó bằng W2 weekly orders vì **ngày 18 là Chủ nhật cuối tuần W2** và cả hai cùng chứa 12–18/01. Ở 16/01, rolling 7d khác W2 vì window vắt ranh giới tuần.

**Bài 17:** Pooled rolling conversion `100/1.055\approx\boxed{9{,}4787\%}`. Trung bình không trọng số của năm ngày 10% và hai ngày 8% là `[5(10)+2(8)]/7=66/7\approx\boxed{9{,}4286\%}`. Kết quả khác vì **số phiên mỗi ngày khác**. Nếu câu hỏi là conversion trên mọi phiên trong window thì dùng 9,4787%.

**Bài 18:** Cửa sổ đầu tới 11/01 chỉ có một tuần trong extract nhưng chứa **09/01 NA**. Mọi cửa sổ bảy ngày tới 15/01 vẫn chứa ngày 09/01; các ngày 05–10/01 còn chưa đủ chiều dài lịch kể từ 05/01. **16/01** là điểm đầu tiên có bảy ngày liên tiếp 10–16/01 không thiếu, nên rolling strict sum = **100**.

**Bài 19:** Ở 11/01 có sáu giá trị `[10,12,8,0,20,10]`, tổng `60`. `rolling(7,min_periods=6).mean()` chia **6 quan sát**, cho `60/6=\boxed{10\text{ đơn/ngày quan sát}}`. Nó **không** chứng minh mean của bảy ngày lịch là 10 vì 09/01 chưa biết.

**Bài 20:** Dùng bảy ngày **11–17/01**: `10+14+16+18+10+12+22=102`, MA7 `102/7\approx\boxed{14{,}5714}` đơn. Nếu dùng MA7 ngày 18/01 gồm cả **18 đơn actual của 18/01**, feature chứa thông tin **tương lai so với đầu ngày 18**, gây leakage và làm backtest quá lạc quan.

**Bài 21:** Dự báo naïve ngày 19/01 sau khi dữ liệu 18/01 đã chốt: `\widehat y=MA7(18/01)=110/7\approx\boxed{15{,}7143}` đơn. Chưa có actual 19/01 nên **không tính được MAE/forecast error của dự báo này** từ bộ dữ liệu; cần outcome tương lai và kiểm chứng forecast origin/watermark.

**Bài 22:** Observed extract 05–18/01: orders `60+110=\boxed{170}`, revenue `7{,}22+15{,}82=\boxed{23{,}04}` triệu VND, sessions `690+1.155=\boxed{1.845}`. Không là **January final** vì tháng 31 ngày chưa hết tại `data_as_of` giả định. Cũng không là **January MTD 01–18** đáng tin vì extract thiếu **01–04/01** và nguồn ngày 09/01.

**Bài 23:** Rolling 7d tại 16/01 = **10–16/01**. Tuần lịch thứ Hai–Chủ nhật chứa 16/01 = **12–18/01**. Một khoảng trailing đi qua hai tuần, trong khi tuần lịch có anchor cố định; chỉ trùng vào một số ngày như Chủ nhật 18/01.

**Bài 24:** UTC bucket: 05/01 `100k+200k=\boxed{300k}`, 06/01 `150k+50k=\boxed{200k}`. HCM bucket: 05/01 **100k** và 06/01 `200k+150k+50k=\boxed{400k}`. Cả hai cùng tổng `\boxed{500k}` nhưng phân bổ ngày khác, nên phải chuyển timezone **trước** khi nhóm vào calendar days.

**Bài 25:** Muốn “tồn cuối thứ Ba”, dùng **LAST valid snapshot =120 sản phẩm**, không SUM `100+120=220`. Nếu muốn số **đơn hoàn tất hai ngày**, đó là flow, cần `SUM(day1_orders+day2_orders)` nếu nguồn đầy đủ. Cùng tần suất không có nghĩa cùng aggregation rule.

**Bài 26:** Tổng hai DAU `3+3=\boxed{6\text{ user-days}}`, distinct active users trên hai ngày `|\{U1,U2,U3,U4\}|=\boxed{4\text{ users}}`. Muốn tính union chính xác cần event-level `user_id` hoặc cấu trúc mergeable set/sketch được thiết kế phù hợp, không chỉ lưu hai daily counts 3 và 3.

**Bài 27:** **Không.** Bảy event rows trong hai giờ cho `rolling(window=7)` là bảy event, **không là bảy ngày**. Muốn rolling bảy ngày lịch, dedup event/order, aggregate về một hàng/ngày, reindex toàn bộ calendar days, gắn completeness, rồi rolling bảy hàng với `min_periods=7` (hoặc dùng cửa sổ thời gian với semantics rõ).

**Bài 28:** JOIN hai orders với ba sessions cùng date có thể tạo `2\times3=\boxed{6\text{ hàng}}`. Đếm orders riêng theo `order_id`, sessions theo `session_id` ở từng nguồn, aggregate về **một dòng/ngày** rồi JOIN các daily aggregates; SUM doanh thu trên orders **trước** JOIN raw sessions để tránh nhân tiền.

**Bài 29:** Không. Bảy **ngày lịch** gồm cả cuối tuần, còn bảy **business days** có thể trải qua chín hoặc mười một ngày lịch tùy ngày nghỉ; cần business calendar. Ở vùng có DST, bảy ngày lịch có thể không đúng **168 giờ liên tục** quanh thời điểm đổi giờ; cần phân biệt local calendar windows với elapsed-time windows.

**Bài 30:** Ví dụ: “Báo cáo dùng tuần **thứ Hai–Chủ nhật** theo múi giờ **Asia/Ho_Chi_Minh**, dữ liệu chốt giả định tới **18/01/2026 23:59:59 +07**. Tuần **05–11/01** chỉ có **6/7 ngày đủ nguồn**, quan sát được **60 đơn, 7,22 triệu VND** và **690 phiên**, nên tổng tuần final vẫn **NA**. Tuần **12–18/01** đầy đủ **7/7 ngày**, có **110 đơn**, **15,82 triệu VND doanh thu thuần** và **1.155 phiên**, conversion theo tổng phiên **9,52%**. Tại 18/01, trailing rolling mean **7 ngày là 15,71 đơn/ngày** và **3 ngày là 17,33 đơn/ngày**, chỉ phản ánh mức gần đây. Chúng tôi chưa công bố WoW growth vì ngày **09/01 bị thiếu**, và không tự điền 0 để xử lý. Bước tiếp theo là backfill/đối soát nguồn ngày thiếu, kiểm tra watermark, sau đó so tuần ở cùng coverage và kiểm chứng biến động với lịch mùa vụ/campaign trước khi điều chỉnh kế hoạch vận hành.”

</details>

## 39. Checklist trước khi resample, rolling hoặc công bố theo kỳ

- [ ] Đã chuyển câu hỏi kinh doanh thành một **metric contract** có đơn vị và mẫu số rõ.
- [ ] Hiểu grain nguồn: event, order, order line, customer/day, balance snapshot hay day aggregate.
- [ ] Sự kiện được dedup bằng **business key/event ID** trước khi đếm.
- [ ] Đã chốt event time hay ingestion time; có `data_as_of`/watermark.
- [ ] Timestamps có timezone hoặc được localize theo policy; không nhầm `tz_localize` với `tz_convert`.
- [ ] Đã chọn timezone báo cáo và xử lý các sự kiện gần ranh giới nửa đêm.
- [ ] Biết một ngày lịch có thể khác 24h trong vùng có DST.
- [ ] Tuần có anchor rõ: **thứ Hai–Chủ nhật**, nhãn ngày cuối, khoảng nửa mở.
- [ ] Kiểm tra quy ước ISO week, Gregorian month và fiscal 4-4-5 nếu áp dụng.
- [ ] Calendar spine có một hàng cho từng ngày trong phạm vi cần phân tích.
- [ ] Có phân biệt **verified zero**, **missing row**, **partial source**, và **future period**.
- [ ] Không dùng `fillna(0)` hoặc `ffill` cho flow nếu chưa có căn cứ.
- [ ] Mỗi kỳ/cửa sổ có count ngày kỳ vọng, count ngày đủ, source completeness flag.
- [ ] Với weekly final, tất cả **7/7 ngày** và các nguồn phải đủ trong dữ liệu bài.
- [ ] Với tháng, đã kiểm tra **ngày đầu tới cuối tháng** và as-of sau kỳ.
- [ ] MTD chỉ được so với MTD cùng số ngày lịch/coverage phù hợp.
- [ ] Flow (orders/revenue/sessions) được **SUM** trên grain hợp lệ, không JOIN fanout.
- [ ] Stock/balance được lấy **snapshot cuối kỳ** hoặc quy tắc time-weighted cụ thể, không SUM bừa.
- [ ] Tỷ lệ chuyển đổi gộp bằng **SUM numerator / SUM denominator**, không mean ngày.
- [ ] AOV bằng **SUM net revenue / SUM orders** sau khi chốt phạm vi.
- [ ] Tỷ lệ với denominator bằng 0 trả **NA**, không tự gán 0%.
- [ ] Distinct users trên tuần/window tính **union user IDs**, không SUM DAU.
- [ ] Rolling window là **calendar days**, business days hay thời gian `"7D"`/168h?
- [ ] Nếu dùng `rolling(7)`, dữ liệu đã có một hàng cho mỗi ngày lịch.
- [ ] `min_periods` và chính sách thiếu dữ liệu được công bố, không để default mơ hồ.
- [ ] Trailing/centered/forward window và việc bao gồm ngày hiện tại được chỉ định rõ.
- [ ] Nếu dự báo đầu ngày t, feature không chứa bất kỳ dữ liệu phát sinh trong t hoặc sau t.
- [ ] Backtest theo **forecast origins có thứ tự**, không random shuffle time series.
- [ ] Các bản ghi backfilled sau forecast origin không vô tình xuất hiện trong features lịch sử.
- [ ] Có kiểm tra outliers, chiến dịch, ngày nghỉ và mùa vụ phù hợp với tần suất.
- [ ] Không coi các điểm rolling chồng lấn là các quan sát độc lập khi kiểm định.
- [ ] Resampling theo vùng/kênh được kiểm tra coverage từng vùng trước khi cộng aggregate.
- [ ] Đã đối soát tổng tuần W2 với SUM bảy ngày và rolling 7d tại Chủ nhật.
- [ ] Cột observed partial và final được tách riêng; các giá trị NA có nhãn **INCOMPLETE**.
- [ ] Biểu đồ hiển thị raw series, window statistics, n/coverage và đơn vị tiền/số đơn/rate.
- [ ] Không khẳng định tăng trưởng/nhân quả chỉ từ rolling mean hoặc hai tuần dữ liệu.
- [ ] Có version cho metric, nguồn và chính sách calendar, người sở hữu dữ liệu và quyền sử dụng phù hợp.

## 40. Ghi nhớ

**Resampling trả lời câu hỏi dữ liệu nên được nhóm thành những kỳ nào; rolling trả lời câu hỏi các quan sát gần nhất được thống kê ra sao; còn aggregation rule trả lời câu hỏi lấy phép tính nào để con số có nghĩa kinh doanh.** Ba quyết định phải được đưa ra **cùng** với grain, event-time, timezone, nguồn và coverage.

Những công thức đáng nhớ:

\[
\boxed{
\mathrm{WeeklyOrders}(W)=\sum_{d\in W}\mathrm{Orders}_d
\quad\text{chỉ chốt nếu đủ kỳ}.
}
\]

\[
\boxed{
\mathrm{CR}(W)=
\frac{\sum_{d\in W}\mathrm{Orders}_d}
{\sum_{d\in W}\mathrm{Sessions}_d},
\qquad
\mathrm{AOV}(W)=
\frac{\sum_{d\in W}\mathrm{NetRevenue}_d}
{\sum_{d\in W}\mathrm{Orders}_d}.
}
\]

\[
\boxed{
\mathrm{TrailingMean}_k(t)=
\frac1k\sum_{j=0}^{k-1}x_{t-j}
\quad\text{khi đủ k ngày liên tục}.
}
\]

Với **bộ dữ liệu giả định 05–18/01/2026**:

- **08/01** là ngày **0 đơn thực**; **09/01** là ngày **thiếu dữ liệu**, không được thay bằng 0.
- **W1 05–11/01** mới có **6/7 ngày**; observed 60 đơn, 7,22 triệu VND và 690 phiên, **chưa có tổng tuần final**.
- **W2 12–18/01** đủ **7/7 ngày**; 110 đơn, 15,82 triệu VND, 1.155 phiên; conversion **110/1155≈9,5238%**.
- **Rolling 7d tại 18/01** là 110 đơn, mean **15,7143 đơn/ngày**; **rolling 3d** là 52 đơn, mean **17,3333 đơn/ngày**.
- **Forecast đầu ngày 18/01** cần dùng số liệu tới 17/01; MA7 = **102/7≈14,5714**, không dùng actual 18/01.
- **January observed extract** có 170 đơn, 23,04 triệu VND doanh thu thuần trên phạm vi đã ghi, nhưng **không là January final** hoặc MTD đầy đủ.

Quy trình **DATA_ANALYTICS** là **chốt câu hỏi và metric → xác định grain/event time/timezone → dựng calendar spine và coverage → chọn resampling frequency/period anchor → áp quy tắc SUM, LAST, DISTINCT hoặc ratio of sums → tính rolling strict và lag khi dự báo → kiểm toán missing/partial/late events → đánh giá với bối cảnh mùa vụ và đưa khuyến nghị có điều kiện**. Một biểu đồ chuỗi thời gian có giá trị khi người xem biết rõ **mỗi điểm đo thuộc thời kỳ nào, được tính từ những gì và liệu dữ liệu đã đủ để kết luận hay chưa**.
