# Đối chiếu biểu đồ và diễn giải của AI với mẫu số, thang đo và khoảng bất định

Một công cụ AI có thể tạo biểu đồ đẹp chỉ trong vài giây và viết một câu diễn giải nghe rất thuyết phục: “Tỷ lệ chuyển đổi tăng mạnh ở nhóm B, chứng minh chiến dịch mới hiệu quả”. Nhưng biểu đồ có thể đang chia số booking confirmed cho số user active, trong khi biểu đồ trước dùng số booking starts; trục tung có thể bắt đầu ở 80%; nhóm B có thể nhỏ hơn nhiều; và khoảng bất định có thể rộng đến mức chưa đủ cơ sở cho kết luận chắc chắn. **Biểu đồ dễ đọc không tự động là biểu đồ đúng. Câu diễn giải trôi chảy không tự động là bằng chứng.**

Khi dùng AI trong phân tích dữ liệu, analyst phải kiểm tra độc lập **mẫu số, grain, population, thang đo, cách vẽ và khoảng bất định** trước khi dùng chart hoặc narrative để ra quyết định. Việc kiểm tra này bắt đầu từ định nghĩa metric và dữ liệu nguồn, đi qua phép tính, rồi mới tới cách trực quan hóa và câu chữ. Nếu một thành phần không khớp, phải sửa chart hoặc hạ mức kết luận.

Bài **“Đối chiếu biểu đồ và diễn giải của AI với mẫu số, thang đo và khoảng bất định”** thuộc chương **Phân tích có AI hỗ trợ** của học phần **DATA_ANALYTICS**. Học phần hướng dẫn chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này tập trung vào cách review đầu ra trực quan và lời diễn giải do AI hỗ trợ, kiểm tra mẫu số và đơn vị phân tích, đọc thang đo, hiểu khoảng bất định, phát hiện cách trình bày gây hiểu nhầm và lưu lại bằng chứng kiểm chứng.

**Tất cả tên bảng, số liệu, biểu đồ, kết quả AI và tình huống trong bài là ví dụ hư cấu phục vụ học tập.** Chúng không phải số liệu hay kết luận thực tế của Rental App. Những ví dụ độc lập được ghi rõ; không cộng dồn chúng với nhau.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao cần review biểu đồ và diễn giải AI trước khi sử dụng.
2. Phân biệt entity, event, observation, row grain và population.
3. Xác định đúng tử số, mẫu số, đơn vị phân tích và cửa sổ thời gian.
4. Phân biệt count, rate, percentage point và relative change.
5. Nhận diện các trường hợp mẫu số khác nhau nhưng cùng nhãn metric.
6. Kiểm tra denominator zero, missing denominator, duplicates và cohort maturity.
7. Đọc trục tuyến tính, trục bị cắt, trục log và dual axis.
8. Đánh giá bin width, histogram, bucket, color scale và normalization.
9. Kiểm tra việc so sánh các khoảng thời gian và nhóm không tương đương.
10. Phân biệt confidence interval, credible interval và prediction interval.
11. Diễn giải đúng khoảng bất định và tránh nhầm với độ phân tán dữ liệu.
12. Phân biệt statistical uncertainty với data quality và measurement error.
13. Phát hiện overclaim về significance, causality và ROI.
14. Nhận diện Simpson's paradox và thay đổi thành phần nhóm.
15. Dùng code độc lập để tính lại số liệu AI trình bày.
16. Đưa yêu cầu cho AI về metric contract, nguồn, đơn vị và khoảng bất định.
17. Lưu prompt, input snapshot, code và kết quả review để tái lập.
18. Viết lại chart title, caption và executive interpretation có căn cứ.
19. Áp dụng checklist trước khi chia sẻ chart hoặc khuyến nghị.
20. Hoàn thành bài tập và tự đối chiếu đáp án.

## 2. Vì sao đầu ra AI cần được kiểm chứng?

AI có thể hỗ trợ viết SQL, tạo chart code, gợi ý chart type, tóm tắt xu hướng và đề xuất cách kể chuyện. Tuy nhiên, đầu ra AI có thể sai ở nhiều tầng:

- **Sai nguồn:** dùng bảng hoặc snapshot không đúng.
- **Sai grain:** đếm event trong khi câu hỏi yêu cầu unique users hoặc bookings.
- **Sai mẫu số:** lấy tổng users thay eligible users, hoặc chia numerator và denominator từ hai population khác nhau.
- **Sai thời gian:** so các cohort chưa trưởng thành với cohort đã đủ cửa sổ outcome.
- **Sai phép tính:** nhầm tỷ lệ, đổi đơn vị sai hoặc dùng trung bình không trọng số.
- **Sai hình ảnh:** trục bị cắt, binning tùy ý, màu sắc làm phóng đại khác biệt.
- **Sai thống kê:** diễn giải khoảng tin cậy như xác suất hậu nghiệm, bỏ qua uncertainty hoặc chọn sai interval.
- **Sai suy luận:** biến tương quan thành nhân quả, biến điểm ước lượng thành bảo đảm.
- **Sai ngữ cảnh:** bỏ qua thay đổi định nghĩa metric, tracking, seasonality hoặc composition.

### 2.1. Tách ba câu hỏi khi review

| Câu hỏi | Cần kiểm tra |
|---|---|
| **Con số có đúng không?** | Source, filters, numerator, denominator, grain, code |
| **Biểu đồ có thể hiện đúng không?** | Scale, axes, binning, units, labels, uncertainty |
| **Diễn giải có vượt quá bằng chứng không?** | Design, uncertainty, confounders, causal assumptions, scope |

Một chart có thể tính đúng nhưng trình bày gây hiểu nhầm. Một chart trình bày trung thực vẫn có thể được AI diễn giải quá mức. Cần review cả ba lớp.

### 2.2. AI không phải nguồn xác nhận độc lập

Nếu AI tự viết SQL, chạy SQL đó, vẽ chart và tự kết luận, bốn bước có thể cùng chia sẻ một giả định sai. Việc AI lặp lại kết quả của chính nó không phải independent verification. Hãy đối chiếu với **metric contract, source query đã được review, phép tính độc lập hoặc dữ liệu tổng hợp chuẩn**.

### 2.3. Giữ ranh giới giữa hỗ trợ và phê duyệt

AI có thể đề xuất câu chữ, nhưng analyst chịu trách nhiệm xác minh số liệu và giới hạn diễn giải. Người sở hữu metric hoặc người ra quyết định có thẩm quyền xác nhận định nghĩa, ngưỡng và hành động phù hợp. Không ghi “đã được xác minh” chỉ vì AI trả lời “looks correct”.

## 3. Bắt đầu từ câu hỏi và metric contract

Trước khi xem chart, viết lại câu hỏi kinh doanh thành một phép đo cụ thể. Ví dụ:

> Trong tháng 11, tỷ lệ booking start hợp lệ được xác nhận trong vòng24 giờ là bao nhiêu, theo region tại thời điểm booking start?

Câu hỏi này cần xác định population, unit, event time, outcome window, numerator, denominator và timezone.

### 3.1. Metric contract tối thiểu

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Metric ID/version | Chỉ số nào, phiên bản định nghĩa nào? |
| Population | Ai/cái gì đủ điều kiện? |
| Grain | Một hàng đại diện cho user, booking, event hay session? |
| Numerator | Điều kiện nào được tính là thành công? |
| Denominator | Đơn vị đủ điều kiện nào được đưa vào mẫu số? |
| Time window | Kỳ cohort và cửa sổ outcome nào? |
| Timezone | Mốc ngày/tuần theo timezone nào? |
| Exclusions | Test, duplicate, cancelled hoặc invalid records xử lý ra sao? |
| Missingness | Missing khác zero như thế nào? |
| Source/as-of | Bảng, snapshot và watermark nào? |
| Owner | Ai phê duyệt semantics? |

### 3.2. Công thức rate phải nói rõ đơn vị

\[
Rate =
\frac{\text{eligible booking starts confirmed within 24h}}
{\text{all eligible booking starts}}
\times 100\%
\]

Nếu câu hỏi là conversion theo user, công thức phải dùng **eligible users** ở mẫu số và định nghĩa user có convert trong kỳ. Hai metric có thể cùng được gọi là “conversion rate” trong một slide, nhưng không thể thay thế nhau.

### 3.3. Không ghép tử số và mẫu số khác population

Ví dụ sai:

- Tử số: số booking confirmed từ user mới và cũ.
- Mẫu số: chỉ số user mới có ít nhất một session.
- Nhãn: “new-user booking conversion”.

Tử và mẫu không cùng population/grain nên tỷ lệ không có ý nghĩa như nhãn. Một phép chia ra số hợp lệ về toán học chưa chắc là metric hợp lệ.

## 4. Grain và denominator: nơi nhiều biểu đồ sai bắt đầu

**Grain** mô tả một hàng trong bảng đại diện cho đơn vị nào. Trước khi tính rate, phải xác định đơn vị đếm và kiểm tra uniqueness.

| Grain | Một hàng đại diện cho | Ví dụ metric |
|---|---|---|
| User | Một người dùng | % eligible users có ít nhất một booking |
| Booking | Một booking | % booking starts được confirmed |
| Event | Một event phát sinh | Số event theo loại |
| Session | Một phiên truy cập | % sessions có hành động |
| User-day | Một người dùng trong một ngày | Active user-days |
| Order-line | Một dòng sản phẩm | Units/order-line |

### 4.1. Cùng tên gọi nhưng khác grain và numerator

Giả sử một tập dữ liệu hư cấu có:

- 120/1.000 eligible booking starts được confirmed trong24h.
- 96/800 eligible users có ít nhất một booking được confirmed trong24h.
- 90/600 eligible sessions có ít nhất một booking được confirmed trong24h.

Ba phép chia:

| Metric minh họa | Tính toán | Kết quả |
|---|---:|---:|
| Booking-start confirmation rate | 120/1.000 | 12% |
| User-level conversion | 96/800 | 12% |
| Session-level conversion | 90/600 | 15% |

Các numerator 120,96 và90 được tính độc lập ở đúng grain; chúng không thể suy ra từ nhau. Một user có thể có nhiều booking, một session có thể liên quan tới nhiều booking, và một booking có thể tạo nhiều events. Trước khi so sánh, phải kiểm tra population, eligibility, attribution và time window của từng metric.

### 4.2. Duplicate rows làm phồng numerator

Nếu một booking có ba confirmation events, đếm event sẽ tạo ba conversions dù chỉ có một booking được xác nhận. Cần deduplicate theo event ID và canonical booking ID, đồng thời xác định first valid confirmation theo business rule.

### 4.3. Đếm distinct không tự sửa được grain sai

`COUNT(DISTINCT user_id)` có thể đúng cho số user, nhưng nếu denominator là eligible booking starts thì việc dùng distinct users sẽ đổi unit. Chọn đúng COUNT hay COUNT DISTINCT chỉ có ý nghĩa sau khi xác định câu hỏi và grain.

### 4.4. Mẫu số bằng zero và missing

- **Denominator = 0:** rate không xác định; hiển thị N/A hoặc không có observation.
- **Denominator missing:** chưa có dữ liệu/không tính được; không thay bằng0%.
- **Numerator = 0 với denominator >0:** rate thực sự bằng0%.
- **Population chưa trưởng thành:** outcome window chưa đủ; không coi các booking chưa có confirmation là failure nếu chưa qua24h.

Không để AI tự điền missing denominator bằng zero hoặc vẽ một thanh 0% mà không ghi trạng thái dữ liệu.

## 5. Count, rate, percentage point và relative change

Một lỗi phổ biến là dùng phần trăm cho mọi thay đổi.

Giả sử một rate tăng từ **10% lên12%**:

- Thay đổi tuyệt đối: \(12\%-10\%=\mathbf{2}\) **percentage points (pp)**.
- Thay đổi tương đối: \((12\%-10\%)/10\%=\mathbf{20\%}\).
- Số conversions tăng bao nhiêu còn phụ thuộc denominator của hai kỳ.

### 5.1. Ví dụ rate giống nhau nhưng volume khác nhau

| Kỳ | Conversions | Eligible units | Rate |
|---|---:|---:|---:|
| A | 100 | 1.000 | 10% |
| B | 120 | 2.000 | 6% |

Count tăng20%, nhưng rate giảm4pp. Không được dùng “conversions tăng” để kết luận hiệu quả conversion tốt hơn.

### 5.2. Luôn ghi cả numerator và denominator

Thay vì chỉ ghi “conversion 12%”, ghi:

> 120/1.000 eligible booking starts =12%, trong cửa sổ24h.

Cách viết này giúp người đọc kiểm tra cả metric và quy mô mẫu. Khi chart nhiều nhóm, có thể để numerator/denominator trong tooltip hoặc bảng kèm theo.

### 5.3. Không cộng các rate

Nếu nhóm A có100/1.000=10% và nhóm B có50/200=25%, tổng rate là:

\[
\frac{100+50}{1000+200}=12.5\%
\]

Không phải trung bình đơn giản \((10\%+25\%)/2=17.5\%\). Pooled rate phải cộng đúng numerator và denominator của cùng metric, cùng population rule.

## 6. Cohort, maturity và cửa sổ thời gian

Một biểu đồ theo tuần có thể sai nếu tuần gần nhất chưa đủ thời gian để outcome xuất hiện.

Ví dụ metric `confirmed_within_24h`:

- Booking start lúc23:50 ngày30/11.
- Cửa sổ outcome kết thúc lúc23:50 ngày01/12.
- Nếu snapshot chốt lúc23:59 ngày30/11, booking này mới đi qua9 phút của cửa sổ.

Nếu chart xếp booking vào cohort tháng11 rồi đánh dấu chưa confirmed là failure, rate sẽ bị kéo thấp do **right censoring/immature cohort**.

### 6.1. Những mốc cần phân biệt

- Cohort time: lúc booking start.
- Outcome window: 24 giờ kể từ booking start.
- Data as-of: mốc snapshot có dữ liệu.
- Extracted-at: thời điểm trích xuất.
- Maturity cutoff: mốc mà cohort đã đủ thời gian quan sát outcome.

### 6.2. Các cách xử lý

- Chỉ so sánh cohorts đã trưởng thành.
- Dùng cutoff maturity nhất quán.
- Gắn nhãn “provisional” cho kỳ chưa đủ dữ liệu.
- Dùng survival/time-to-event methods nếu câu hỏi yêu cầu phân tích trước khi toàn bộ cửa sổ hoàn tất.
- Không biến trạng thái chưa quan sát thành failure.

### 6.3. Cùng kỳ lịch nhưng khác thời gian quan sát

Một cohort có28 ngày theo dõi và cohort khác mới có3 ngày không thể so tỷ lệ cumulative outcomes một cách trực tiếp. AI có thể tự chọn ngày cuối dataset và vẽ chart mà không nhận ra maturity; analyst phải kiểm tra.

## 7. Thang đo trục tung: biểu đồ cột có cần bắt đầu từ zero?

Trục tung thay đổi cách mắt cảm nhận độ lớn. Vì vậy phải đọc **scale, range, tick spacing, unit và baseline** trước khi đọc câu chuyện AI viết.

### 7.1. Trục cột bị cắt

Giả sử hai tỷ lệ là12% và13%. Nếu biểu đồ cột bắt đầu ở11%, chiều cao phần cột nhìn thấy lần lượt là1 và2 điểm phần trăm. Cột thứ hai trông cao gấp đôi, dù giá trị chỉ tăng từ12 lên13%, tức tăng1pp hoặc8,33% tương đối so với12%.

Với bar/column chart biểu diễn magnitude, baseline thông thường phải là **zero** vì độ dài cột mã hóa giá trị. Nếu dùng axis break hoặc baseline khác zero, phải đánh dấu rõ, nêu lý do và tránh để người đọc so độ dài như thể bắt đầu từ zero.

### 7.2. Trục bị cắt không phải lúc nào cũng sai

Line chart biểu diễn xu hướng theo thời gian đôi khi dùng range hẹp để làm rõ biến động nhỏ. Điều kiện:

- Ghi rõ tick labels và axis range.
- Không dùng diện tích/độ dài cột để phóng đại.
- Có thể cung cấp view full-scale hoặc bảng số đi kèm.
- Tiêu đề/caption không nói “tăng gấp đôi” chỉ dựa vào hình dạng.
- Không giấu baseline trong hình hoặc tooltip.

### 7.3. Đọc tick spacing

Một trục có tick cách nhau1pp khác với trục tick cách nhau10pp. AI có thể bỏ tick labels hoặc tự chọn range khiến chênh lệch trông lớn/nhỏ hơn. Kiểm tra:

- Ticks có đều và đúng unit không?
- Có bắt đầu ở giá trị hợp lý không?
- Có axis break không?
- Scale có thay đổi giữa các panel không?
- Các chart đặt cạnh nhau có cùng range hay không?

### 7.4. Biểu đồ cột và line chart phục vụ câu hỏi khác nhau

- **Bar chart:** so sánh magnitude giữa nhóm; baseline zero thường cần thiết.
- **Line chart:** xem biến động liên tục theo thời gian; trục không-zero có thể dùng nếu ghi rõ.
- **Dot/interval plot:** so sánh estimates cùng uncertainty; thường hiệu quả hơn cột đặc khi cần xem CI.
- **Small multiples:** tách panel theo segment; phải giữ scale tương thích nếu muốn so độ lớn trực tiếp.

## 8. Trục log, dual axis và scale không tuyến tính

### 8.1. Logarithmic scale

Trục log biểu diễn tỷ lệ nhân (multiplicative changes) rõ hơn khi dữ liệu trải trên nhiều bậc độ lớn. Nhưng:

- Giá trị zero và số âm không thể biểu diễn trực tiếp trên log scale thông thường.
- Khoảng cách bằng nhau trên trục tương ứng với tỷ lệ, không phải chênh lệch tuyệt đối.
- Phải ghi rõ log scale và base nếu có ý nghĩa.
- Không so độ dài trên log chart như chênh lệch tuyến tính.
- Nếu người đọc cần so absolute differences, cung cấp thêm bảng hoặc chart tuyến tính.

AI không được tự đổi scale mà không nói trong caption.

### 8.2. Dual y-axis

Hai trục tung riêng có thể khiến hai chuỗi khác đơn vị trông như đồng biến hoặc giao nhau ở điểm tùy ý. Nếu không có lý do mạnh, tránh dual-axis chart. Hãy dùng hai panel riêng, chuẩn hóa có giải thích hoặc trình bày một chuỗi trong bảng.

Nếu vẫn dùng hai trục, phải:

- Ghi đơn vị và range của cả hai trục.
- Giải thích tại sao cần hai thang đo.
- Không gợi ý một chuỗi gây ra chuỗi kia.
- Kiểm tra chart có đổi ý nghĩa chỉ vì đổi axis limits không.

### 8.3. Standardized index

Một chart index hóa hai chuỗi về100 tại kỳ gốc giúp so relative movement, nhưng **không so absolute levels**. Ví dụ doanh thu từ10 lên11 tỷ và chi phí từ1 lên1,2 tỷ có thể cùng index100→110/120; không có nghĩa hai đại lượng có cùng quy mô.

Caption phải nói base period, formula và mục đích index.

## 9. Binning, histogram và color scales

Không chỉ axes mới ảnh hưởng cách nhìn. AI có thể chọn bins, buckets, màu hoặc normalization làm thay đổi câu chuyện.

### 9.1. Histogram phụ thuộc bin width

Bin quá rộng có thể che nhiều đỉnh/phân phối con; bin quá hẹp tạo nhiễu và làm người đọc nghĩ có nhiều cấu trúc hơn thực tế. Khi review histogram, kiểm:

- Bin width và bin origin.
- Số observations bị loại/missing.
- Density hay count đang được vẽ.
- Các nhóm có cùng bin edges không.
- Có clipping/outliers hay không.
- Mẫu số normalization là gì.

Khi so sánh distributions giữa nhóm, nên dùng cùng bins và cùng scale để tránh chart tạo khác biệt giả.

### 9.2. Count, density và percent trong histogram

- **Count:** số quan sát trong bin.
- **Relative frequency:** tỷ lệ quan sát trong bin.
- **Density:** chiều cao được chuẩn hóa sao cho tổng diện tích xấp xỉ1.

Không so chiều cao count của hai nhóm có sample size khác nhau như thể phân phối của chúng khác nhau. Nếu mục tiêu là so shape, dùng density/relative frequency phù hợp; nếu mục tiêu là volume, hiển thị count và n.

### 9.3. Bucket không được thay đổi âm thầm

Nếu AI nhóm tuổi thành18–24,25–34 và35+, phải kiểm boundary, missing age và timezone/locale nếu có ngày sinh. Các bucket không được chồng lấn hoặc bỏ sót giá trị. Tên bucket phải phản ánh đúng điều kiện filter.

### 9.4. Color scale

- Sequential palette phù hợp giá trị tăng từ thấp đến cao.
- Diverging palette phù hợp giá trị quanh một midpoint có ý nghĩa, như0 hoặc target.
- Categorical palette dùng cho nhóm không có thứ tự.
- Không dùng màu đỏ/xanh như phán xét tốt/xấu nếu chưa có threshold được định nghĩa.
- Kiểm tra colorbar, min/max, midpoint và missing-value color.
- Tránh đổi range giữa các panel nếu người đọc cần so màu trực tiếp.

### 9.5. Heatmap có thể gây hiểu nhầm qua normalization

Nếu mỗi hàng heatmap tự chuẩn hóa về100%, chart cho thấy composition trong từng hàng, không cho thấy absolute volume. Một ô màu đậm ở nhóm nhỏ không có nghĩa có nhiều events hơn một ô nhạt ở nhóm lớn. Ghi rõ normalization là row-wise, column-wise hay global.

## 10. So sánh thời gian và nhóm một cách công bằng

Một biểu đồ before/after có thể phản ánh nhiều thứ ngoài thay đổi sản phẩm: seasonality, holiday, traffic mix, campaign, source lag hoặc thay đổi tracking.

### 10.1. Cùng định nghĩa, cùng cửa sổ

Khi so hai kỳ, kiểm tra:

- Metric ID/version có giống nhau không?
- Population và eligibility có giữ nguyên không?
- Numerator/denominator cùng grain không?
- Timezone, start/end boundary có giống không?
- Outcome window có maturity như nhau không?
- Source completeness và watermark có tương đương không?
- Exclusions và dedup rules có đổi không?

Nếu metric definition đổi, cần tạo bridge/recalculation hoặc đánh dấu discontinuity. Không nối chuỗi thành một trend liên tục mà không ghi thay đổi.

### 10.2. Composition thay đổi có thể làm rate tổng thay đổi

Tỷ lệ tổng phụ thuộc cả rate từng segment và trọng số segment. Nếu traffic chuyển từ nhóm conversion cao sang nhóm conversion thấp, overall rate có thể giảm dù rate trong từng segment không giảm.

Đừng kết luận performance của mỗi segment thay đổi chỉ từ overall chart. Kiểm segment rates và segment shares song song.

### 10.3. Simpson's paradox

Ví dụ hư cấu có hai nhóm trải nghiệm, với rate của phương án A cao hơn B trong từng segment nhưng tỷ trọng segment khác nhau:

| Segment | A | B |
|---|---:|---:|
| Low-friction | 9/10 =90% | 801/900 =89% |
| High-friction | 72/90 =80% | 79/100 =79% |
| Overall mix | 81/100 =81% | 880/1.000 =88% |

A cao hơn B ở cả hai segment (90>89 và80>79), nhưng overall A81% thấp hơn B88% do A có tỷ trọng lớn ở segment high-friction (90/100 observations), còn B có tỷ trọng lớn ở low-friction (900/1.000 observations). Đây là cảnh báo về composition, không phải lý do tự động chọn một subgroup làm kết luận.

### 10.4. Chuẩn hóa không thay thế câu hỏi nhân quả

Có thể standardize rates về cùng distribution segment để so sánh có kiểm soát composition. Nhưng điều đó không tự tạo causal effect; cần thiết kế/assumptions phù hợp và phải nêu population chuẩn hóa.

## 11. Khoảng bất định: chart phải thể hiện phần chưa biết

Một point estimate như12% là ước lượng từ dữ liệu. Nó không nói đầy đủ độ chính xác. Khoảng bất định giúp người đọc thấy phạm vi giá trị tương thích với dữ liệu và phương pháp.

### 11.1. Phân biệt ba loại interval

| Loại | Diễn giải | Ví dụ |
|---|---|---|
| **Confidence interval (CI)** | Quy trình tạo interval có coverage dài hạn theo mức đã chọn dưới assumptions | CI95% cho conversion rate |
| **Credible interval** | Khoảng chứa xác suất hậu nghiệm đã nêu cho parameter theo Bayesian model/prior | 95% posterior credible interval |
| **Prediction interval** | Khoảng dự báo cho một observation/tổng tương lai, gồm variation của outcome | Số booking tuần tới |

Không đổi tên các loại interval cho tiện. CI không phải prediction interval; credible interval cần mô hình/prior.

### 11.2. CI95% không có nghĩa 95% xác suất parameter nằm trong khoảng đã tính

Trong diễn giải frequentist, parameter được coi cố định; nếu lặp lại quy trình lấy mẫu và dựng interval nhiều lần, khoảng95% trong số đó sẽ bao phủ parameter thật theo assumptions. Với một interval cụ thể, không nên nói “có95% xác suất true rate nằm trong khoảng này” theo nghĩa Bayesian.

### 11.3. Credible interval có điều kiện theo model và prior

Bayesian credible interval cho phép diễn giải posterior probability về parameter, nhưng kết quả phụ thuộc likelihood, prior và mô hình. Cần nêu model/prior khi chúng có ảnh hưởng đáng kể.

### 11.4. Prediction interval rộng hơn câu hỏi về mean/parameter

Dự báo tuần tới cần tính cả bất định của estimate và biến động ngẫu nhiên của outcome tương lai. Khoảng cho expected mean thường hẹp hơn prediction interval cho một tuần cụ thể. AI phải ghi rõ interval đang mô tả **mean, parameter hay future observation**.

### 11.5. Khoảng bất định không sửa được dữ liệu sai

CI có thể được tính rất chính xác trên một denominator sai. Nó không tự phản ánh tracking events bị mất, duplicates/bot traffic, selection bias, metric definition changes, source snapshot không đầy đủ, confounding hoặc design không nhận diện causal effect. Đó là measurement/data uncertainty và design uncertainty; phải kiểm riêng, không giả vờ rằng một CI hẹp đã bao phủ tất cả.

## 12. Ví dụ đọc confidence interval cho tỷ lệ

Xét một ví dụ độc lập, hoàn toàn hư cấu:

| Nhóm | Confirmed trong24h | Eligible booking starts | Rate |
|---|---:|---:|---:|
| A | 120 | 1.000 | 12% |
| B | 36 | 200 | 18% |

Chênh lệch point estimate B−A là **+6pp**. Nhưng nhóm B có denominator nhỏ hơn nhiều, vì vậy estimate thường kém chính xác hơn.

Dùng Wilson interval gần đúng cho từng tỷ lệ:

| Nhóm | Estimate | CI95% Wilson xấp xỉ |
|---|---:|---:|
| A | 12% | 10,1%–14,2% |
| B | 18% | 13,3%–23,9% |

Khoảng của B rộng hơn, phản ánh sample size nhỏ hơn. Các khoảng riêng này mô tả từng rate. **Không được dùng việc hai CI riêng chồng lấn hay không chồng lấn như phép kiểm chính thức cho chênh lệch B−A.** Hãy tính CI cho difference/ratio trực tiếp bằng phương pháp phù hợp, có xét thiết kế lấy mẫu và clustering nếu có.

### 12.1. Công thức Wilson cho một proportion

Với \(x\) successes trên \(n\) trials, \(\hat p=x/n\), và \(z\) là quantile chuẩn:

\[
Center =
\frac{\hat p+\frac{z^2}{2n}}
{1+\frac{z^2}{n}}
\]

\[
HalfWidth =
\frac{z}
{1+\frac{z^2}{n}}
\sqrt{
\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}
}
\]

Interval là \(Center\pm HalfWidth\). Công thức này là một lựa chọn cho binomial proportion; không phải lúc nào cũng phù hợp nếu observations phụ thuộc, có weights, cluster sampling hoặc denominator phức tạp.

### 12.2. Cỡ mẫu và interval width

Với cùng tỷ lệ quan sát, sample size lớn hơn thường làm sampling interval hẹp hơn. Nhưng nếu observations tương quan theo user/store/region, effective sample size có thể thấp hơn row count. Một triệu event rows từ100 users không tương đương một triệu independent users.

### 12.3. Zero events không có nghĩa rủi ro bằng zero

Nếu không quan sát event trong sample nhỏ, upper confidence bound vẫn có thể đáng kể. Không kết luận “không có rủi ro” chỉ vì numerator bằng0. Cần nêu denominator, interval/method và mức độ phát hiện có thể đạt.

### 12.4. Error bars phải ghi rõ loại interval

Một thanh error bar có thể là standard deviation, standard error, CI, credible interval hoặc prediction interval. Nếu không ghi loại, mức coverage và unit, người đọc không biết nó biểu diễn điều gì. Legend/caption phải nói rõ.

## 13. Kiểm tra chart type và visual encoding

Chart type nên phục vụ câu hỏi, không phải sở thích mặc định của AI.

| Câu hỏi | Chart thường phù hợp | Điều cần ghi |
|---|---|---|
| So sánh count/rate giữa nhóm | Bar/dot plot | n, denominator, baseline |
| Xu hướng theo thời gian | Line chart | Period, timezone, maturity |
| Estimate kèm uncertainty | Point + interval plot | Interval type/level |
| Phân phối một biến | Histogram/density/box plot | Bins, n, missing, units |
| Quan hệ hai biến | Scatter plot | Grain, overplotting, fit assumptions |
| Composition | Stacked bar/area | Absolute vs normalized share |
| Ma trận segment | Heatmap | Color scale, normalization, n |
| Funnel | Ordered stage chart | Entry population and stage denominators |

### 13.1. Funnel không được dùng một denominator cho mọi stage nếu semantics khác

Funnel có thể biểu diễn:
- Tỷ lệ mỗi stage so với stage đầu.
- Tỷ lệ chuyển từ stage trước sang stage tiếp.
- Count người/booking còn lại ở từng stage.

Ba kiểu này khác nhau. Nhãn “conversion” phải nói rõ denominator là initial eligible population hay previous-stage population. Nếu user có thể vào lại funnel hoặc tạo nhiều bookings, grain và dedup rule cần được ghi.

### 13.2. Stacked chart và normalized chart

100% stacked chart thể hiện composition; không cho biết absolute volume. Một segment có share tăng từ20% lên30% có thể do segment đó tăng, hoặc các segment khác giảm. Luôn kiểm cả total count khi câu hỏi liên quan volume.

### 13.3. Scatter plot và overplotting

Khi hàng nghìn điểm chồng lên nhau, vùng dày có thể trông như một điểm. Dùng alpha, jitter, hexbin hoặc density khi phù hợp; nhưng phải nêu binning/smoothing và không làm mất outliers quan trọng.

### 13.4. Color và shape không thay thế labels

Không chỉ dựa vào màu để phân biệt treatment/control hoặc tốt/xấu. Dùng legend, labels, marker shapes và accessibility phù hợp. Màu phải có ý nghĩa nhất quán giữa các chart.

## 14. Đánh giá diễn giải AI: từ quan sát đến kết luận

Một câu diễn giải tốt cần nói đúng **điều quan sát được**, **mức bất định**, và **phạm vi kết luận**.

### 14.1. Bốn tầng phát biểu

1. **Mô tả:** “Rate trong sample là18%.”
2. **Ước lượng:** “Ước lượng rate của population là18%, CI95% Wilson xấp xỉ13,3–23,9% dưới giả định binomial.”
3. **Liên hệ:** “Nhóm B có estimate cao hơn nhóm A trong dữ liệu quan sát.”
4. **Nhân quả:** “Can thiệp làm tăng rate” chỉ khi thiết kế và assumptions nhận diện causal effect phù hợp.

AI không được nhảy từ tầng1 hoặc3 lên tầng4 nếu không có causal design.

### 14.2. Tránh từ ngữ chắc chắn quá mức

Thay vì:
> “Biểu đồ chứng minh AI campaign làm conversion tăng6pp.”

Có thể viết:
> “Trong sample minh họa, nhóm B có booking-start confirmation rate18% (36/200), cao hơn nhóm A12% (120/1.000), chênh lệch point estimate+6pp. Cần interval trực tiếp cho difference và kiểm tra comparability/design trước khi diễn giải như tác động.”

### 14.3. Statistical significance không bằng business significance

Một chênh lệch rất nhỏ có thể statistically significant khi sample rất lớn nhưng không đủ giá trị kinh tế. Một chênh lệch có ý nghĩa thực tế có thể chưa precise khi sample nhỏ. Nêu effect size, interval và decision threshold; không chỉ p-value hoặc màu đỏ/xanh.

### 14.4. Không dùng CI riêng để kết luận difference

Hai nhóm có CI riêng chồng lấn không tự động chứng minh “không khác nhau”; CI riêng không chồng lấn cũng không thay thế test/interval trực tiếp. Hãy estimate \(p_B-p_A\) hoặc effect ratio và CI tương ứng theo thiết kế.

### 14.5. Causal language cần bằng chứng thiết kế

Nếu dữ liệu là observational, có thể cần confounder adjustment, matching/weighting, interrupted time series, difference-in-differences hoặc phương pháp khác. Mỗi phương pháp có assumptions. Không để AI dùng “caused”, “impact” hoặc “lift” chỉ vì đường chart đi lên sau một ngày ra mắt.

## 15. Tính lại độc lập bằng Python

Một cách review tốt là lấy **aggregate counts đã được xác minh** và tính lại rate/interval bằng code ngắn, độc lập với code AI đã tạo. Không cần tái viết toàn bộ pipeline nếu mục tiêu là kiểm chart; nhưng phải biết counts đến từ query, snapshot và contract nào.

### 15.1. Kiểm tra numerator, denominator và rate

~~~python
import pandas as pd

summary = pd.DataFrame(
    {
        "group": ["A", "B"],
        "successes": [120, 36],
        "eligible": [1000, 200],
    }
)

if (summary["eligible"] <= 0).any():
    raise ValueError("Denominator must be positive")

if (summary["successes"] < 0).any():
    raise ValueError("Numerator cannot be negative")

if (summary["successes"] > summary["eligible"]).any():
    raise ValueError("Successes exceed eligible units")

summary["rate"] = (
    summary["successes"] / summary["eligible"]
)

print(summary)
~~~

Expected values trong ví dụ: A=0,12; B=0,18. Đây là bước kiểm toán học tập; trước khi tin aggregate counts, vẫn phải kiểm source, dedup, population và metric contract.

### 15.2. Tính Wilson interval

~~~python
import math

def wilson_interval(
    successes: int,
    total: int,
    z: float = 1.96,
):
    if total <= 0:
        raise ValueError("total must be positive")

    if not 0 <= successes <= total:
        raise ValueError("invalid binomial counts")

    p_hat = successes / total
    z2 = z * z
    denominator = 1 + z2 / total

    center = (
        p_hat + z2 / (2 * total)
    ) / denominator

    half_width = (
        z
        * math.sqrt(
            p_hat * (1 - p_hat) / total
            + z2 / (4 * total * total)
        )
        / denominator
    )

    return (
        max(0.0, center - half_width),
        min(1.0, center + half_width),
    )

summary[["ci_low", "ci_high"]] = summary.apply(
    lambda row: pd.Series(
        wilson_interval(
            int(row["successes"]),
            int(row["eligible"]),
        )
    ),
    axis=1,
)

summary["rate_pct"] = summary["rate"] * 100
summary["ci_low_pct"] = summary["ci_low"] * 100
summary["ci_high_pct"] = summary["ci_high"] * 100

print(summary)
~~~

Hàm trên giả định mỗi eligible unit là một Bernoulli trial độc lập với cùng cách định nghĩa outcome. Nếu nhiều bookings nằm trong cùng user/household/store hoặc có cluster assignment, cần interval/method phù hợp với dependency và design; không dùng Wilson một cách máy móc.

### 15.3. Kiểm tra invariants trước khi vẽ

~~~python
assert summary["eligible"].gt(0).all()
assert summary["successes"].ge(0).all()
assert (
    summary["successes"] <= summary["eligible"]
).all()
assert summary["rate"].between(0, 1).all()
assert (
    summary["ci_low"] <= summary["rate"]
).all()
assert (
    summary["rate"] <= summary["ci_high"]
).all()
~~~

Assertions kiểm logic aggregate, không chứng minh số liệu gốc chính xác. Hãy lưu row counts, source IDs và validation report cùng kết quả.

### 15.4. Vẽ point estimate và interval

~~~python
import matplotlib.pyplot as plt
import numpy as np

x = np.arange(len(summary))
rate = summary["rate_pct"].to_numpy()
low = summary["ci_low_pct"].to_numpy()
high = summary["ci_high_pct"].to_numpy()

lower_error = rate - low
upper_error = high - rate

fig, ax = plt.subplots(figsize=(7, 4))

ax.errorbar(
    x,
    rate,
    yerr=np.vstack([lower_error, upper_error]),
    fmt="o",
    capsize=5,
)

ax.set_xticks(x, summary["group"])
ax.set_ylim(0, 100)
ax.set_ylabel("Confirmed within 24h (%)")
ax.set_xlabel("Group")
ax.set_title(
    "Booking-start confirmation rate with Wilson 95% CI"
)

for i, row in summary.iterrows():
    ax.annotate(
        f'{int(row["successes"])}/{int(row["eligible"])}',
        (i, row["rate_pct"]),
        xytext=(0, 9),
        textcoords="offset points",
        ha="center",
    )

fig.tight_layout()
~~~

Chart này dùng trục từ0 đến100% để hiển thị toàn dải tỷ lệ, ghi numerator/denominator và chú thích Wilson95% CI. Trong báo cáo thực, cần nêu sample/population, source/as-of, metric version và lưu file chart cùng bảng đã vẽ.

### 15.5. Khoảng cho chênh lệch phải tính trực tiếp

Đối với chênh lệch hai proportion độc lập, có thể dùng Newcombe/Wilson, score-based interval hoặc phương pháp phù hợp với thiết kế. Nếu randomization theo user nhưng outcome đo theo booking, hoặc một user có nhiều bookings, phải tính clustering/estimand tương ứng. **Không lấy hai CI riêng rồi trừ hai đầu mút để giả làm CI của difference.**

## 16. Quy trình review một biểu đồ AI tạo ra

Một quy trình có thể dùng trước khi đưa chart vào memo/dashboard:

1. **Khôi phục câu hỏi:** chart đang trả lời câu hỏi kinh doanh nào?
2. **Xác định metric:** đọc metric ID/version và contract.
3. **Kiểm nguồn:** dataset, snapshot, as-of, query và filters.
4. **Kiểm grain:** unique unit, duplicates, join cardinality.
5. **Kiểm denominator:** eligible population, numerator, missing/zero và maturity.
6. **Tính lại:** independently reproduce count, rate và interval.
7. **Kiểm scale:** axes, baseline, range, tick spacing, log/dual axis.
8. **Kiểm encoding:** chart type, bins, color, normalization, labels.
9. **Kiểm uncertainty:** interval type, level, method, sample size, clustering.
10. **Kiểm diễn giải:** observation/association/causal claim có đúng scope?
11. **Kiểm hành động:** effect size và uncertainty có liên quan threshold/decision?
12. **Lưu bằng chứng:** query/code/version, AI output, reviewer và corrections.

~~~mermaid
flowchart TD
    A[AI chart and narrative] --> B[Check metric contract]
    B --> C[Verify source and denominator]
    C --> D[Recompute rate and interval]
    D --> E[Inspect axes and visual encoding]
    E --> F[Review uncertainty and claim scope]
    F --> G{Evidence sufficient?}
    G -->|Yes| H[Record review and approve]
    G -->|No, fixable| I[Revise chart and caption]
    G -->|No, unresolved| J[Reject or escalate]
    I --> B
~~~

### 16.1. Review có thể dẫn tới ba kết quả

- **Accept:** metric, chart và interpretation đều đạt.
- **Revise:** số liệu đúng nhưng chart/labels/caption cần sửa; hoặc narrative phải hạ mức khẳng định.
- **Reject/escalate:** denominator/source/design không xác minh được, interval sai hoặc dữ liệu nhạy cảm bị lộ. Không dùng output cho quyết định cho tới khi vấn đề được giải quyết.

### 16.2. Không sửa chart bằng cách chỉ sửa câu chữ

Nếu bar chart bị cắt trục, viết “lưu ý trục bắt đầu từ11%” có thể chưa đủ để tránh gây hiểu nhầm. Sửa chart, thêm full-scale view hoặc đổi sang dot/interval plot. Nếu mẫu số sai, phải tính lại dữ liệu; caption không thể chữa một phép chia sai.

## 17. Prompt AI để hỗ trợ tạo chart có thể kiểm chứng

Prompt tốt đưa contract và giới hạn rõ ràng. Không gửi dữ liệu nhạy cảm nếu chưa có quyền và môi trường phù hợp.

~~~text
Bạn hỗ trợ tạo biểu đồ và bản nháp diễn giải cho metric dưới đây.

Business question:
Tỷ lệ booking starts hợp lệ được confirmed trong 24h theo region.

Metric contract:
- Grain: one row per eligible booking start.
- Numerator: eligible booking starts with first valid confirmation
  timestamp within 24 hours from start.
- Denominator: all eligible booking starts whose 24h window is mature.
- Unit: booking starts.
- Cohort time: booking_started_at.
- Timezone: Asia/Ho_Chi_Minh.
- Missing denominator: N/A, never replace with zero.
- Source snapshot and as-of: supplied in the attached approved metadata.

Required output:
1. Show numerator, denominator, rate and sample size for each group.
2. State chart type, axis range, baseline and units.
3. If using bins, disclose bin edges and normalization.
4. State interval type, level, method and assumptions.
5. Do not invent missing counts or intervals.
6. Do not call an association a causal effect.
7. Flag immature cohorts, denominator changes and schema differences.
8. Provide the exact data table used to draw the chart.
9. List assumptions and unresolved checks separately.
10. Draft a neutral caption that can be reviewed by an analyst.

If a required field is absent, stop and list what is missing.
Do not infer it from the chart image.
~~~

### 17.1. Prompt không thay việc kiểm chứng

AI có thể tuân thủ prompt nhưng vẫn tính sai hoặc hiểu sai data. Prompt chỉ làm rõ input/expectations; reviewer vẫn phải đối chiếu aggregate counts, code, chart scale và interval bằng nguồn độc lập.

### 17.2. Yêu cầu AI xuất dữ liệu phía sau chart

Một chart cần có data table được dùng để vẽ. Nếu AI chỉ trả ảnh, khó kiểm denominator, bins và rounding. Hãy yêu cầu bảng gồm group, numerator, denominator, rate, interval lower/upper, n và source/version.

### 17.3. Giữ prompt và output trong audit trail

Lưu prompt version, model/tool version nếu biết, timestamp, input references, generated code/chart, reviewer, corrections và approval. Không lưu raw sensitive data trong prompt log; dùng controlled references hoặc synthetic aggregates.

## 18. Viết caption và narrative trung thực

Caption không nên chỉ lặp lại tiêu đề. Nó phải giúp người đọc biết metric là gì, population nào, thời gian nào, đơn vị nào và mức bất định nào.

### 18.1. Mẫu caption cho rate

> **Booking-start confirmation within24h — November cohort.** 120/1.000 eligible booking starts (12%) ở nhóm A; 36/200 (18%) ở nhóm B. Error bars là Wilson95% CI cho từng group proportion. Cohorts chỉ gồm booking starts đã đủ24h quan sát; source snapshot/as-of và metric version được ghi trong bảng đi kèm. Chênh lệch +6pp là point estimate; chưa diễn giải thành causal effect.

Đây là caption cho ví dụ giả định ở mục12, không phải kết quả thực. Khi sử dụng thực tế cần bổ sung source, as-of, filters, owner và CI trực tiếp cho difference nếu so sánh chênh lệch.

### 18.2. Một narrative ngắn nên có năm thành phần

1. **Finding:** số nào đã quan sát/ước lượng?
2. **Scale:** chênh lệch bao nhiêu pp hoặc đơn vị?
3. **Uncertainty:** interval nào, rộng ra sao?
4. **Scope:** population, time window và design nào?
5. **Action/limit:** cần kiểm gì trước khi quyết định?

### 18.3. Tránh caption không kiểm chứng được

Không dùng:
- “Conversion tăng mạnh” khi không nêu baseline hoặc unit.
- “Tất cả nhóm đều cải thiện” khi chart chỉ hiển thị average.
- “Significant lift” khi không có test/interval phù hợp.
- “AI campaign hiệu quả” khi chỉ có before/after.
- “Không có rủi ro” khi zero events ở sample nhỏ.
- “Tăng20%” khi thực tế chỉ tăng2pp mà không nêu relative baseline.

## 19. Review log và provenance cho chart AI hỗ trợ

Một chart nên có đủ metadata để người khác tái dựng:

| Metadata | Nội dung |
|---|---|
| Business question | Câu hỏi chart trả lời |
| Metric ID/version | Định nghĩa chỉ số |
| Dataset/source | Bảng và snapshot |
| Query/code revision | Mã tạo aggregate |
| AI assistance | Công cụ/model/version nếu biết |
| Prompt reference | Prompt version hoặc ID |
| Input table | Bảng numerator/denominator/interval |
| Chart spec | Type, axes, scale, bins, color map |
| Uncertainty | Type, level, method, assumptions |
| Review | Reviewer, date, findings, corrections |
| Approval | Owner/decision authority nếu cần |

### 19.1. Ghi lại chart spec

Ví dụ metadata hư cấu:

~~~yaml
chart_id: booking_confirmation_rate_by_group_v001
metric_id: booking_start_confirmed_24h
metric_version: 3
grain: eligible_booking_start
numerator: confirmed_within_24h
denominator: mature_eligible_booking_starts
unit: percent
axis:
  y_min: 0
  y_max: 100
  scale: linear
interval:
  type: Wilson confidence interval
  level: 0.95
source_snapshot: synthetic_training_data_v001
review_status: reviewed_with_limitations
notes: "Synthetic example; not production metadata"
~~~

### 19.2. AI-generated code cũng phải review

Kiểm query joins, filters, denominator, distinct logic, date boundaries, interval function, axis range và rounding. Code chạy không đồng nghĩa code đúng. Nếu chart library tự động scale hoặc tự aggregate, phải biết default behavior.

### 19.3. Đừng chỉ lưu ảnh

Lưu chart source table, chart specification/code và review record. Ảnh chỉ là rendering cuối; không đủ để kiểm numerator, denominator hoặc uncertainty.

## 20. Những lỗi review thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Cùng tên conversion nhưng khác denominator | Không cùng metric | Metric ID/version và unit rõ |
| Dùng event count làm booking count | Grain khác | Canonicalize và deduplicate |
| Missing denominator thành0 | Biến thiếu dữ liệu thành zero | N/A và status |
| Cohort chưa mature bị coi là fail | Right censoring | Maturity cutoff |
| Bar chart bắt đầu ở80% | Phóng đại chênh lệch | Zero baseline hoặc dot plot |
| Đổi scale giữa panel | So màu/độ dài không công bằng | Shared scale hoặc ghi rõ |
| 100% stacked chart đọc như volume | Share khác count | Hiển thị total counts |
| CI riêng được dùng để test difference | Sai inference | CI/test trực tiếp cho effect |
| CI95% gọi là 95% probability của parameter | Sai frequentist interpretation | Diễn giải coverage đúng |
| Prediction interval gọi là CI của mean | Nhầm target | Ghi rõ quantity |
| P-value nhỏ được gọi là ROI chắc chắn | Không cùng khái niệm | Effect, economics và assumptions |
| Before/after gọi là causal lift | Không loại confounding | Hạ claim hoặc causal design |
| Không có source/as-of | Không truy xuất được | Manifest/lineage |
| AI tự xác nhận output của chính nó | Không độc lập | Independent recomputation/review |

### 20.1. Khi nào phải dừng review?

Dừng và yêu cầu sửa hoặc làm rõ nếu:

- Không xác định được denominator hoặc grain.
- Không truy ra source snapshot/query.
- Tử số lớn hơn mẫu số mà không có semantics đặc biệt.
- Cohort chưa mature nhưng bị coi là failure.
- Interval type/method không rõ hoặc sai target.
- Axis/normalization che giấu so sánh.
- Có PII/secrets trong chart, prompt hoặc logs.
- Narrative đưa ra causal/financial claim không có bằng chứng.

Không “chấp nhận có điều kiện” một phép đo không xác định được population chỉ vì deadline gấp.

## 21. Case review tổng hợp: chart do AI đề xuất (hư cấu)

### 21.1. Đầu vào đã được xác nhận trong case

Giả sử data owner đã xác nhận một bảng aggregate có grain là **một hàng trên mỗi eligible booking start** và các booking đã trưởng thành qua cửa sổ24h:

| Group | Confirmed within24h | Mature eligible booking starts |
|---|---:|---:|
| A | 120 | 1.000 |
| B | 36 | 200 |

Tính lại:

- A: \(120/1000=12\%\).
- B: \(36/200=18\%\).
- Chênh lệch point estimate B−A: **+6pp**.
- Wilson95% CI riêng: A xấp xỉ10,1–14,2%; B xấp xỉ13,3–23,9%.

Khoảng riêng của B rộng hơn do n nhỏ hơn. Cần interval trực tiếp cho chênh lệch và xác nhận thiết kế so sánh trước khi dùng ngôn ngữ “effect”.

### 21.2. Chart AI đầu tiên có lỗi

AI tạo bar chart:
- A=12%, B=18%.
- Trục y bắt đầu ở10%.
- Không hiển thị n hoặc numerator/denominator.
- Không có interval.
- Title: “AI intervention increases booking conversion by50%”.

Review phát hiện:

1. Với baseline10%, chiều cao phần cột A2pp, B8pp; chart làm chênh lệch nhìn như gấp bốn lần theo chiều dài hiển thị.
2. Không có n nên người đọc không thấy denominator nhóm B nhỏ hơn.
3. Không có interval nên uncertainty bị giấu.
4. Title dùng “intervention increases” nhưng case chưa cung cấp randomization/causal design.
5. “50%” là relative change so với12%? \(6/12=50\%\), nhưng không phải tăng50pp. Cần nêu rõ đây là relative point-estimate difference, không phải causal lift.

### 21.3. Chart được sửa

Một phiên bản trung thực hơn:
- Dùng dot plot với trục0–100%.
- Ghi point estimate và Wilson95% CI riêng cho từng group.
- Hiển thị 120/1.000 và36/200.
- Caption nêu metric grain, mature cohort, source snapshot và method.
- Title: “Booking-start confirmation within24h: group estimates”.
- Narrative: “B có estimate18% so với A12% (+6pp); nhóm B có n nhỏ hơn và interval rộng hơn. Chưa kết luận causal effect; cần interval trực tiếp cho difference và xác nhận design.”

### 21.4. Quyết định review

**Kết quả review: REVISE.** Chart đầu tiên không nên dùng. Phiên bản sửa có thể được chấp nhận cho mục đích mô tả nếu source/metric contract đã xác minh; mọi causal claim vẫn bị giữ lại cho tới khi design evidence được review.

## 22. Bài tập thực hành

### Quy ước dữ liệu cho câu hỏi 1–40

Dùng case A/B **hư cấu** ở mục12 và21: A có120 confirmed trong1.000 mature eligible booking starts; B có36 trong200. Rate tương ứng12% và18%, point difference B−A là+6pp, relative change so với A là+50%. Wilson95% CI riêng xấp xỉ A10,1–14,2%, B13,3–23,9%. Không có dữ kiện về randomization hoặc causal design. Mọi số liệu chỉ phục vụ học tập. Câu41–50 là tình huống độc lập.

1. Nêu ba lớp cần kiểm tra khi review một biểu đồ và diễn giải AI.
2. Phân biệt grain, population và observation.
3. Metric contract cần tối thiểu những trường nào?
4. Vì sao không thể dùng cùng nhãn “conversion rate” cho hai metric có denominator khác nhau mà không ghi định nghĩa?
5. Phân biệt booking-level rate và user-level conversion.
6. Nếu một booking tạo ba confirmation events, đếm event thay booking có thể gây sai lệch gì?
7. Khi nào denominator bằng0, khi nào denominator missing? Cả hai nên hiển thị thế nào?
8. Vì sao outcome window chưa trưởng thành không được coi là failure?
9. Tính rate của A và B trong case.
10. Tính absolute difference theo percentage points.
11. Tính relative change của B so với A.
12. Vì sao count tăng không nhất thiết có nghĩa conversion rate tăng?
13. Tính pooled rate nếu một nhóm có100/1.000 và nhóm kia50/200.
14. Vì sao không lấy trung bình không trọng số của hai group rates để có overall rate?
15. Một booking start 23:50 có outcome window24h. Snapshot chốt lúc23:59 cùng ngày. Đã đủ maturity chưa?
16. Trục bar chart thể hiện12% và13% nhưng bắt đầu ở11%. Phần chiều cao hiển thị là bao nhiêu và gây hiểu nhầm gì?
17. Vì sao bar chart magnitude thường cần baseline zero?
18. Khi nào line chart có thể dùng trục không bắt đầu từ zero?
19. Trục log biểu diễn khoảng cách theo additive difference hay multiplicative ratio?
20. Vì sao dual y-axis có thể gây hiểu nhầm về mối quan hệ hai chuỗi?
21. Histogram count khác density như thế nào?
22. Vì sao so sánh histogram giữa hai nhóm nên dùng chung bin edges?
23. Sequential palette và diverging palette phù hợp với loại dữ liệu nào?
24. 100% stacked bar cho biết composition hay absolute volume?
25. Giải thích Simpson's paradox bằng bảng A/B ở mục10.3.
26. Vì sao standardization theo segment không tự chứng minh causal effect?
27. Phân biệt confidence interval, credible interval và prediction interval.
28. CI95% frequentist không có nghĩa gì?
29. Vì sao CI riêng của A và B không phải CI trực tiếp cho difference?
30. Với case A/B, point estimate difference là bao nhiêu và cần interval nào để so sánh?
31. Wilson interval rộng hơn ở B nói lên điều gì trong case?
32. Vì sao zero observed events không chứng minh risk bằng zero?
33. Error bar không ghi loại interval gây ra vấn đề gì?
34. Phân biệt statistical significance và business significance.
35. Vì sao một before/after chart không đủ để kết luận can thiệp gây ra thay đổi?
36. AI tạo chart chỉ có ảnh, không có underlying data table. Cần yêu cầu thêm gì?
37. Nêu ít nhất sáu metadata nên lưu cho chart AI hỗ trợ.
38. Vì sao prompt tốt vẫn không thay thế independent verification?
39. Nêu ba điều kiện khiến reviewer phải reject/escalate chart.
40. Viết một caption trung lập cho case A/B, không overclaim causal effect.
41. **Tình huống độc lập:** dashboard dùng số booking starts làm denominator ở tháng này, nhưng unique users ở tháng trước. Phát hiện và xử lý ra sao?
42. **Tình huống độc lập:** AI vẽ bar chart với y-axis từ95% đến100% và nói metric “tăng gấp đôi”. Viết phản hồi review.
43. **Tình huống độc lập:** một cohort mới có24 giờ theo dõi, cohort cũ có30 ngày. Vì sao không so cumulative conversion trực tiếp?
44. **Tình huống độc lập:** heatmap từng hàng normalize về100%. Stakeholder kết luận ô đậm nhất có volume lớn nhất. Giải thích lỗi.
45. **Tình huống độc lập:** hai CI95% riêng chồng lấn. Có thể kết luận hai nhóm không khác nhau không? Cần phân tích gì?
46. **Tình huống độc lập:** AI nói “no risk” vì không có incident trong mẫu20 units. Cần yêu cầu thêm bằng chứng nào?
47. **Tình huống độc lập:** một chart có p-value nhỏ nhưng effect chỉ+0,1pp. Nêu các thông tin cần có trước quyết định.
48. **Tình huống độc lập:** AI tạo chart từ data aggregate nhưng không lưu source snapshot/as-of. Nêu rủi ro tái lập.
49. Thiết kế một checklist ngắn để review denominator, scale và uncertainty.
50. Viết một quy trình 8–10 bước để kiểm chứng chart AI trước khi đưa vào executive memo.

## 23. Gợi ý tự đối chiếu và đáp án

Các đáp án dùng đúng case A/B **hư cấu** đã quy định. Với câu thiết kế, có thể có nhiều cách diễn đạt đúng nếu giữ semantics, nêu giới hạn và không biến quan sát thành causal claim.

1. Kiểm **con số** (source, numerator, denominator, grain); **biểu đồ** (scale, axes, bins, labels, intervals); **diễn giải** (uncertainty, design, causal scope).
2. **Grain** là đơn vị một row/observation đại diện; **population** là tập đơn vị đủ điều kiện mà câu hỏi hướng tới; **observation** là bản ghi/đơn vị được quan sát trong phân tích.
3. Metric ID/version, population, grain, numerator, denominator, unit, time window/timezone, exclusions, missingness, source/as-of, owner.
4. Cùng tên nhưng mẫu số khác nghĩa là metric khác nhau; so trend có thể sai do thay đổi unit/population.
5. Booking-level tính trên eligible booking starts; user-level tính trên eligible users có hành vi theo định nghĩa. Một user có thể tạo nhiều bookings.
6. Numerator bị đếm ba lần, làm phồng conversion nếu ba events thuộc cùng một booking.
7. Denominator0 nghĩa không có eligible units để tính rate nên N/A; missing nghĩa chưa có/không đọc được denominator, cũng không thay bằng0%.
8. Vì outcome chưa có đủ thời gian xuất hiện; chưa quan sát không có nghĩa không xảy ra. Cần maturity cutoff hoặc phương pháp time-to-event phù hợp.
9. A=\(120/1000=12\%\); B=\(36/200=18\%\).
10. \(18\%-12\%=\boxed{+6pp}\).
11. \((18\%-12\%)/12\%=\boxed{+50\%}\) relative so với A. Đây không phải+50pp.
12. Count có thể tăng do population/denominator tăng nhanh hơn; rate phụ thuộc cả numerator và denominator.
13. \((100+50)/(1000+200)=150/1200=\boxed{12,5\%}\).
14. Vì mỗi rate có trọng số denominator khác nhau. Overall phải cộng numerator và denominator cùng metric rồi mới chia.
15. Chưa. Tới23:59 mới qua9 phút; cần chờ tới23:50 ngày hôm sau mới đủ24h.
16. Chiều cao hiển thị là1pp và2pp. Cột 13% trông cao gấp đôi cột12%, dù rate chỉ tăng1pp, tương đương8,33% relative.
17. Vì chiều dài cột mã hóa magnitude; zero baseline giúp độ dài tỷ lệ với giá trị.
18. Line chart có thể dùng range hẹp để soi biến động nhỏ nếu ghi rõ axis range/ticks, không dùng area/bar encoding gây phóng đại và cung cấp context phù hợp.
19. Log scale mã hóa multiplicative ratio; khoảng cách bằng nhau tương ứng cùng tỷ lệ nhân, không phải cùng additive difference.
20. Mỗi trục có thể chọn range khác nhau, khiến hai đường trông đồng biến/giao nhau tùy ý. Hai chuỗi khác unit không thể suy quan hệ từ độ gần nhau.
21. Count là số observation trong bin; density chuẩn hóa diện tích tổng về xấp xỉ1. Density giúp so shape khi sample sizes khác nhau.
22. Cùng bin edges giúp so sánh cùng khoảng giá trị; nếu mỗi nhóm có bins khác nhau, hình dạng khác có thể chỉ do cách chia.
23. Sequential dùng cho magnitude tăng theo một chiều; diverging dùng khi có midpoint/zero/target có ý nghĩa và hai hướng lệch.
24. Composition/share theo từng cột hoặc hàng đã normalize về100%; không cho absolute volume. Cần total count đi kèm.
25. A có rate cao hơn B ở low-friction (90>89) và high-friction (80>79), nhưng A có nhiều observations ở high-friction (90/100) trong khi B chủ yếu low-friction (900/1.000). Vì vậy overall A81% thấp hơn B88%; composition đảo chiều kết luận tổng.
26. Standardization chỉ điều chỉnh weighting theo distribution đã chọn; causal effect vẫn cần identification assumptions/design và population mục tiêu rõ.
27. **CI** có coverage dài hạn theo quy trình frequentist; **credible interval** là posterior probability range theo Bayesian model/prior; **prediction interval** mô tả observation/tổng tương lai.
28. Không có nghĩa “với xác suất95%, parameter cố định nằm trong interval cụ thể này” theo frequentist. Nó là coverage của quy trình qua repeated samples.
29. CI riêng mô tả mỗi rate; difference có variance/covariance và method riêng. Cần tính interval cho \(p_B-p_A\) trực tiếp.
30. Point difference là+6pp. Cần CI/test trực tiếp cho difference hoặc ratio phù hợp với sampling/assignment design và clustering.
31. Estimate B kém precise hơn vì n=200 nhỏ hơn n=1.000 của A; interval riêng rộng hơn. Không tự suy kết luận significance từ overlap.
32. Sample nhỏ có thể không quan sát event dù risk dương; cần upper bound, denominator và method.
33. Không biết error bar biểu diễn SD, SE, CI, credible hay prediction interval; người đọc có thể hiểu sai độ bất định.
34. Statistical significance liên quan evidence dưới null/model; business significance liên quan effect size, threshold, cost, benefit và decision context.
35. Before/after có thể chịu seasonality, mix shift, campaign, tracking, external events và regression to mean; không có counterfactual phù hợp.
36. Yêu cầu underlying table: group, numerator, denominator, rate, n, interval bounds/type/method, source/snapshot, filters, bins và chart spec.
37. Ví dụ: business question, metric ID/version, source snapshot/as-of, query/code revision, AI tool/model, prompt ID, input table, chart spec, interval method, reviewer/corrections.
38. AI có thể cùng mắc một lỗi ở SQL, chart và narrative; cần independent recomputation từ source/aggregate đã xác minh.
39. Ví dụ: denominator/grain không xác định; source snapshot không truy ra; interval sai/không rõ; cohort immature bị coi là failure; PII/secrets bị lộ; causal claim thiếu design.
40. Ví dụ: “A đạt120/1.000=12%, B đạt36/200=18% booking starts được confirmed trong24h ở các cohort đã trưởng thành. Point estimate B−A là+6pp; Wilson95% CI riêng lần lượt xấp xỉ10,1–14,2% và13,3–23,9%. Chưa có thông tin về randomization nên chưa diễn giải đây là causal effect; cần interval trực tiếp cho difference và xác nhận design.”
41. Đây là metric definition break. Xác định grain và population từng tháng; tính lại cả hai kỳ theo cùng contract nếu có dữ liệu, hoặc đánh dấu discontinuity/không so sánh trực tiếp. Không nối trend dưới cùng nhãn.
42. Nêu axis95–100%, yêu cầu giá trị gốc/numerator/denominator, dựng lại full-scale/dot plot, tính pp/relative change đúng; “gấp đôi” không được suy từ chiều cao cột bị cắt.
43. Hai cohort có exposure time khác nhau; cohort mới chưa đủ cơ hội outcome. So cohorts đã mature với cùng window/cutoff hoặc dùng time-to-event method.
44. Màu chỉ thể hiện share trong từng hàng; ô đậm không đồng nghĩa count lớn. Cần xem totals/absolute counts và normalization.
45. Không. CI riêng overlap không chứng minh equivalence/no difference. Tính interval/test trực tiếp cho contrast, nêu design và precision; nếu muốn kết luận tương đương cần equivalence margin/test.
46. Cần denominator, confidence upper bound, observation window, event definition và completeness. Với0/20 independent trials, “rule of three” cho upper95% bound xấp xỉ3/20=15%; không chứng minh risk0%.
47. Nêu effect estimate+0,1pp, CI/precision, baseline, sample/population, multiplicity, design, practical threshold, economics/cost và guardrails. P-value nhỏ không tự tạo ROI.
48. Không thể biết đúng data version/as-of, tái tạo count/chart hoặc giải thích late-arriving data; cần manifest, snapshot ID, query/config và code version.
49. Checklist: metric ID/grain; numerator/denominator và n; cohort/maturity; axis range/baseline/unit; chart type/bin/color normalization; interval type/level/method; source/as-of; narrative claim scope; privacy; reviewer sign-off.
50. Một quy trình: (1) viết business question; (2) xác nhận metric contract; (3) kiểm source/snapshot/query; (4) kiểm grain, numerator, denominator và maturity; (5) tính lại aggregate độc lập; (6) xác minh interval/method; (7) kiểm chart type, axis, bins, colors; (8) sửa caption/narrative và giới hạn causal claims; (9) lưu chart spec, data table, prompt/code và review record; (10) chỉ chia sẻ sau owner/reviewer approval.

## 24. Checklist trước khi sử dụng chart và diễn giải AI

### 24.1. Metric và mẫu số

- [ ] Business question và population được viết rõ.
- [ ] Metric ID/version và owner đã xác định.
- [ ] Grain/unique unit phù hợp với câu hỏi.
- [ ] Numerator và denominator cùng population, unit và time window.
- [ ] Eligible population và exclusions được ghi.
- [ ] Duplicates, join cardinality và distinct logic đã kiểm.
- [ ] Denominator0 được hiển thị N/A; missing không bị đổi thành zero.
- [ ] Cohort đã mature hoặc được đánh dấu provisional.
- [ ] Count, rate, pp và relative change được gọi đúng.
- [ ] Pooled rate dùng tổng numerator/tổng denominator.

### 24.2. Nguồn và thời gian

- [ ] Source table/query, snapshot ID và as-of được lưu.
- [ ] Timezone, event time, cohort time và outcome window rõ.
- [ ] Source watermark/completeness được kiểm.
- [ ] Metric definition không đổi âm thầm giữa các kỳ.
- [ ] AI không tự suy ra missing metadata từ ảnh chart.
- [ ] Aggregate table có thể tái tạo từ source và query/code.

### 24.3. Thang đo và biểu diễn

- [ ] Chart type phù hợp câu hỏi.
- [ ] Bar chart magnitude dùng zero baseline hoặc axis break được giải thích rõ.
- [ ] Line chart non-zero axis được ghi rõ và không phóng đại narrative.
- [ ] Log scale/dual axis được nêu và giải thích.
- [ ] Unit, tick labels, range và baseline hiện diện.
- [ ] Histogram có bin edges/width và normalization.
- [ ] Heatmap ghi color scale, midpoint và normalization.
- [ ] 100% stacked chart đi kèm total count khi cần.
- [ ] Các panel cần so sánh trực tiếp dùng scale tương thích.
- [ ] Chart có labels/legend, không dựa riêng vào màu.

### 24.4. Khoảng bất định và diễn giải

- [ ] Interval type là CI, credible hay prediction interval.
- [ ] Level, method, assumptions và target quantity được ghi.
- [ ] Sample size/denominator hiển thị.
- [ ] Cluster/dependence/weights được xem xét.
- [ ] CI cho difference được tính trực tiếp khi so sánh effect.
- [ ] Không suy “no difference” chỉ từ overlap của CI riêng.
- [ ] Statistical significance tách khỏi business significance.
- [ ] Observation/association/causal claim không bị trộn.
- [ ] Effect size, decision threshold và guardrails được đặt cạnh uncertainty.
- [ ] Không gọi zero observed events là zero risk.

### 24.5. AI governance và review record

- [ ] Prompt có metric contract và không yêu cầu AI tự bịa dữ liệu thiếu.
- [ ] AI output có underlying data table.
- [ ] Generated code/query đã được review.
- [ ] Số liệu và interval được tính lại độc lập.
- [ ] Không có PII/secrets trong prompt/chart/log.
- [ ] Prompt/model/tool version được lưu nếu biết.
- [ ] Chart spec, input references và output version được lưu.
- [ ] Reviewer, correction và approval được ghi.
- [ ] Kết quả review là Accept, Revise hoặc Reject/escalate.
- [ ] Chỉ dùng chart sau khi các vấn đề trọng yếu đã được giải quyết.

## 25. Tổng kết

Biểu đồ AI tạo ra chỉ đáng tin khi **phép đo, cách biểu diễn và lời diễn giải cùng khớp với dữ liệu và câu hỏi**. Mẫu số phải cùng grain/population với tử số; cohort phải đủ maturity; count, rate, pp và relative change phải được phân biệt. Thang đo, baseline, bins, normalization và màu sắc có thể làm thay đổi cảm nhận của người đọc dù số gốc không đổi. Vì vậy reviewer phải kiểm chart spec và underlying data table, không chỉ nhìn ảnh.

Khoảng bất định là một phần của kết quả, không phải phần trang trí. Cần ghi rõ CI/credible/prediction interval, level, method, assumptions và quantity mà khoảng mô tả. CI riêng không phải CI của difference; một khoảng hẹp không sửa được denominator sai hoặc selection bias; một p-value nhỏ không chứng minh giá trị kinh doanh hay quan hệ nhân quả. Diễn giải phải dừng ở mức bằng chứng cho phép.

Trong case A/B **hư cấu**, A là120/1.000=12%, B là36/200=18%, point difference+6pp và relative change+50%. Wilson95% CI riêng xấp xỉ10,1–14,2% và13,3–23,9%. Chart bị cắt trục, không có n/interval và dùng từ “intervention increases” cần được **REVISE**: hiển thị denominator, interval, scale đầy đủ và hạ causal claim khi chưa có design evidence. Con số+6pp là point estimate, không phải bằng chứng tự thân rằng can thiệp gây ra mức tăng.

**Ghi nhớ cuối bài:** xác minh denominator trước khi đọc rate; đọc trục trước khi tin hình dạng; đọc interval trước khi kết luận; đọc thiết kế trước khi nói về nguyên nhân. AI có thể tăng tốc tạo chart và narrative, nhưng trách nhiệm kiểm chứng số liệu, mức bất định và giới hạn kết luận vẫn thuộc analyst và người phê duyệt.






