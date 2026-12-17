# Chọn kỳ so sánh có lợi hoặc bỏ qua mùa vụ

Một báo cáo ghi nhận booking giảm 40% so với tháng trước. Một báo cáo khác cho thấy booking tăng 12,5% so với cùng kỳ năm trước. Cả hai con số có thể cùng đúng, vì chúng trả lời hai câu hỏi khác nhau. Nếu chỉ chọn con số phù hợp với câu chuyện muốn kể, người đọc có thể hiểu sai tình hình kinh doanh.

Sai lầm thường gặp trong phân tích là chọn kỳ so sánh sau khi đã nhìn thấy kết quả, dùng hai khoảng thời gian không tương đương hoặc bỏ qua mùa vụ. Một tháng cao điểm so với tháng thấp điểm có thể tạo mức tăng lớn dù xu hướng dài hạn không đổi. Ngược lại, so sánh tháng thấp điểm với tháng cao điểm ngay trước đó có thể làm hoạt động bình thường trông như suy giảm nghiêm trọng.

Trong DATA_ANALYTICS, người phân tích cần xác định kỳ so sánh theo câu hỏi kinh doanh, hiểu chu kỳ của chỉ số, kiểm tra độ tương đương về lịch và mức độ trưởng thành của dữ liệu, rồi trình bày cả bối cảnh lẫn giới hạn. So sánh mô tả giúp phát hiện biến động; tự nó không chứng minh nguyên nhân của biến động.

Bài **“Chọn kỳ so sánh có lợi hoặc bỏ qua mùa vụ”** thuộc chương **Sai lầm thường gặp**, module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Tên chỉ số, tháng, số liệu và tình huống trong bài là ví dụ giả định để học tập.** Không có dữ liệu doanh nghiệp hoặc khách hàng thật được sử dụng. Các đoạn Python, SQL và công thức bảng tính là mã minh họa, chưa được thực thi trong lượt soạn bài. Bài tập trung vào lựa chọn kỳ so sánh và mùa vụ; việc xác định tác động nhân quả cần thiết kế phân tích phù hợp riêng.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao một chỉ số có thể tăng theo năm nhưng giảm theo tháng mà không có mâu thuẫn.
2. Phân biệt so sánh tháng liền trước (MoM), cùng kỳ năm trước (YoY), tuần liền trước, cùng thứ trong tuần và cửa sổ sự kiện.
3. Nhận diện mùa vụ theo ngày trong tuần, tháng, quý, năm và lịch lễ.
4. Phân biệt xu hướng dài hạn, mùa vụ, chu kỳ và biến động bất thường.
5. Chọn kỳ so sánh phù hợp với câu hỏi kinh doanh và tần suất dữ liệu.
6. Kiểm tra hai kỳ có cùng độ dài, thành phần ngày, điều kiện vận hành và định nghĩa metric hay không.
7. Xử lý tháng có số ngày khác nhau, ngày lễ di động và thay đổi lịch khuyến mãi.
8. Chuẩn hóa chỉ số theo ngày hoạt động, số người dùng đủ điều kiện hoặc exposure khi phù hợp.
9. Tính tỷ lệ bằng tổng numerator chia tổng denominator, tránh lấy trung bình tỷ lệ không trọng số.
10. Sử dụng rolling average và seasonal decomposition để quan sát xu hướng và mùa vụ.
11. Kiểm tra dữ liệu chưa trưởng thành, độ trễ ghi nhận và ngày chốt dữ liệu.
12. Phân biệt so sánh mô tả với kết luận nhân quả.
13. Ghi trước kỳ so sánh chính và báo cáo phân tích độ nhạy minh bạch.
14. Tránh cherry-picking khi lựa chọn khoảng thời gian hoặc headline cho báo cáo.

## 2. Vì sao chọn kỳ so sánh làm thay đổi câu chuyện?

Một con số biến động luôn gắn với một mốc tham chiếu. Tỷ lệ tăng trưởng không có ý nghĩa nếu người đọc không biết đang so với thời điểm nào, mẫu số nào, khoảng thời gian nào và điều kiện dữ liệu ra sao.

Công thức thay đổi tương đối:

\[
Growth(\%)=\frac{Value_{current}-Value_{baseline}}
{Value_{baseline}}\times100
\]

Công thức có vẻ đơn giản nhưng kết quả phụ thuộc mạnh vào baseline. Nếu baseline rất thấp, một thay đổi nhỏ về số tuyệt đối có thể tạo phần trăm tăng lớn. Nếu baseline rơi vào mùa cao điểm, kỳ hiện tại có thể trông yếu dù cao hơn cùng kỳ năm trước.

### 2.1. Những kiểu so sánh thường dùng

| Kiểu so sánh | Câu hỏi phù hợp | Rủi ro cần kiểm tra |
| --- | --- | --- |
| **MoM** | Tháng này thay đổi thế nào so với tháng trước? | Mùa vụ tháng, số ngày, ngày lễ, số ngày cuối tuần |
| **YoY** | Tháng/quý này khác cùng kỳ năm trước ra sao? | Thay đổi cấu trúc sản phẩm, thị trường, giá và định nghĩa metric |
| **WoW** | Tuần này khác tuần trước thế nào? | Tuần chưa hoàn chỉnh, chiến dịch hoặc ngày lễ lệch tuần |
| **Cùng thứ trong tuần** | Thứ Hai này khác các thứ Hai trước ra sao? | Lưu lượng theo ngày, sự kiện đặc biệt và thay đổi lịch |
| **Rolling window** | Mức gần đây đang dịch chuyển theo thời gian thế nào? | Cửa sổ chồng lấn, làm mượt biến động và dữ liệu chưa đủ |
| **Event-relative** | Trước/sau một dịp lễ hoặc chiến dịch thay đổi ra sao? | Ngày sự kiện di động, độ dài chiến dịch, hiệu ứng trước/sau |
| **So với kế hoạch/forecast** | Thực tế lệch khỏi kỳ vọng bao nhiêu? | Forecast có thiên lệch hoặc giả định đã lỗi thời |

Không có kiểu so sánh tốt nhất cho mọi trường hợp. Chọn kỳ theo cơ chế phát sinh của metric, câu hỏi cần trả lời và nhịp vận hành của sản phẩm.

### 2.2. Ví dụ: tháng giảm so với tháng trước nhưng tăng so với năm trước

Bảng booking giả định:

| Tháng | 2025 | 2026 |
| --- | ---: | ---: |
| Tháng 1 | 800 | 900 |
| Tháng 2 | 760 | 820 |
| Tháng 3 | 900 | 990 |
| Tháng 4 | 920 | 1.010 |
| Tháng 5 | 980 | 1.070 |
| Tháng 6 | 1.000 | 1.090 |
| Tháng 7 | 1.100 | 1.200 |
| Tháng 8 | 1.150 | 1.260 |
| Tháng 9 | 1.050 | 1.150 |
| Tháng 10 | 1.000 | 1.100 |
| Tháng 11 | 1.200 | 1.320 |
| Tháng 12 | 1.500 | 1.650 |
| **Tổng năm** | **12.360** | **13.560** |

Từ bảng này:

- Tháng 1/2026 so với tháng 12/2025: \(900/1500-1=-40\%\) MoM.
- Tháng 1/2026 so với tháng 1/2025: \(900/800-1=+12,5\%\) YoY.
- Tháng 12/2026 so với tháng 11/2026: \(1650/1320-1=+25\%\) MoM.
- Tháng 12/2026 so với tháng 12/2025: \(1650/1500-1=+10\%\) YoY.
- Tổng năm 2026 so với 2025: \((13.560/12.360-1)\times100\approx9,71\%\).

Mức giảm 40% từ tháng 12 sang tháng 1 chủ yếu phản ánh việc so tháng cao điểm với tháng thấp điểm trong ví dụ. Nó không phủ định mức tăng YoY 12,5% của tháng 1. Tương tự, mức tăng 25% từ tháng 11 sang tháng 12 không tự chứng minh một chiến dịch tháng 12 thành công; tháng 12 vốn có thể là mùa cao điểm.

**Bài học:** trước khi diễn giải phần trăm thay đổi, hãy hỏi kỳ tham chiếu có đại diện cho một trạng thái hoạt động tương đương hay không.

## 3. Mùa vụ, xu hướng, chu kỳ và biến động bất thường

Một chuỗi thời gian thường chứa nhiều thành phần cùng lúc. Nếu gộp chúng thành một con số tăng/giảm duy nhất, người phân tích dễ nhầm mùa vụ với hiệu quả hoặc biến động ngắn hạn với xu hướng.

### 3.1. Bốn thành phần cần phân biệt

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Xu hướng (trend)** | Chuyển động nền kéo dài qua nhiều kỳ | Nhu cầu booking tăng dần qua nhiều quý |
| **Mùa vụ (seasonality)** | Mẫu hình lặp lại theo lịch với chu kỳ tương đối cố định | Cuối tuần cao hơn ngày thường; tháng 12 cao điểm |
| **Chu kỳ (cycle)** | Biến động kéo dài nhưng không có chu kỳ lịch cố định | Nhu cầu thay đổi theo điều kiện kinh tế |
| **Bất thường (irregular)** | Cú sốc hoặc nhiễu không lặp lại đều | Sự cố thanh toán, bão lớn, downtime |

Một mô hình cộng thường được viết:

\[
Y_t=T_t+S_t+R_t
\]

Trong đó \(T_t\) là trend, \(S_t\) là seasonal component và \(R_t\) là residual. Khi biên độ mùa vụ tăng theo mức độ của chuỗi, mô hình nhân hoặc phân tích trên log có thể phù hợp hơn:

\[
Y_t=T_t\times S_t\times R_t
\]

Không nên mặc định một mô hình decomposition phù hợp chỉ vì thư viện có thể chạy. Cần xem tần suất, độ dài chuỗi, dữ liệu thiếu, điểm gãy và bản chất metric.

### 3.2. Các chu kỳ mùa vụ thường gặp

- **Trong ngày:** giờ đi làm, giờ nghỉ trưa, buổi tối.
- **Trong tuần:** ngày làm việc và cuối tuần.
- **Trong tháng:** ngày nhận lương, đầu/cuối tháng, chu kỳ thanh toán.
- **Trong năm:** mùa du lịch, thời tiết, kỳ nghỉ, năm học.
- **Theo lịch sự kiện:** Tết âm lịch, lễ di động, ngày hội mua sắm, chiến dịch.
- **Theo chu kỳ sản phẩm:** ngày phát hành, gia hạn thuê bao, thời hạn hoàn tiền.

Một metric có thể có nhiều mùa vụ đồng thời. Ví dụ booking có thể cao hơn vào tối cuối tuần và tăng mạnh trong mùa du lịch. So sánh một ngày cuối tuần của tháng cao điểm với một ngày làm việc của tháng thấp điểm sẽ trộn hai hiệu ứng.

### 3.3. Mùa vụ khác với tác động chiến dịch

Nếu booking tăng vào tháng 12, có thể do:

- Mùa du lịch vốn có.
- Nhiều ngày nghỉ hơn.
- Nhu cầu dồn trước kỳ nghỉ.
- Chiến dịch marketing.
- Nguồn cung mới.
- Thay đổi giá hoặc sản phẩm.
- Thay đổi tracking hoặc định nghĩa booking.

Một quan sát tăng cùng lúc với chiến dịch chỉ cho thấy tương quan thời gian. Muốn đánh giá tác động chiến dịch, cần nhóm đối chứng, thiết kế thử nghiệm hoặc phương pháp nhân quả có giả định được kiểm tra.

## 4. Xác định câu hỏi trước khi chọn baseline

Kỳ so sánh nên được xác định từ câu hỏi, không chọn sau khi xem biểu đồ.

| Câu hỏi kinh doanh | Baseline gợi ý | Điều cần đối chiếu |
| --- | --- | --- |
| Tăng trưởng dài hạn của booking? | Cùng tháng/quý năm trước, tổng năm | Định nghĩa metric, thị trường và sản phẩm |
| Vận hành tuần này có bất thường? | Cùng thứ trong tuần hoặc tuần hoàn chỉnh trước | Ngày mở cửa, ngày lễ, downtime |
| Chiến dịch dịp lễ có hiệu quả? | Cùng giai đoạn sự kiện các năm hoặc nhóm holdout | Ngày sự kiện, thời lượng, exposure và đối chứng |
| Thay đổi sản phẩm có cải thiện conversion? | Randomized control hoặc thiết kế causal phù hợp | Assignment, eligibility, outcome window |
| Nhu cầu gần đây có đổi hướng? | Rolling average và trend | Cửa sổ chồng lấn, seasonality và điểm gãy |
| Thực tế có đạt kế hoạch? | Forecast/budget đã khóa | Phiên bản forecast và giả định |

### 4.1. Viết comparison contract

Trước khi tính toán, ghi rõ:

1. **Metric:** số lượng, tỷ lệ, doanh thu, thời gian phản hồi hay chỉ số khác.
2. **Grain:** request, booking, user, ngày, tuần hay tháng.
3. **Current window:** mốc bắt đầu/kết thúc và timezone.
4. **Baseline window:** mốc bắt đầu/kết thúc và lý do chọn.
5. **Calendar alignment:** cùng tháng, cùng thứ, ngày lễ hay ngày hoạt động.
6. **Denominator/exposure:** mẫu số và điều kiện đủ dữ liệu.
7. **Maturity:** độ trễ cần chờ để outcome được ghi nhận đầy đủ.
8. **Exclusions:** ngày downtime, test traffic hoặc dữ liệu lỗi theo quy tắc đã định.
9. **Primary comparison:** phép so sánh chính đã chọn trước.
10. **Sensitivity:** những phép so sánh bổ sung sẽ báo cáo và cách gắn nhãn.

Nếu câu hỏi thay đổi, có thể cập nhật comparison contract nhưng phải lưu phiên bản và giải thích lý do. Không thay baseline trong im lặng chỉ vì baseline cũ cho kết quả không thuận lợi.

## 5. Kiểm tra tính tương đương của hai kỳ

Hai kỳ có cùng tên “một tháng” chưa chắc tương đương. Trước khi so sánh, hãy kiểm tra các yếu tố sau.

### 5.1. Độ dài và ngày hoạt động

- Số ngày lịch có thể khác nhau: tháng 2, tháng 30 ngày và tháng 31 ngày.
- Số ngày hoạt động có thể khác do lịch vận hành hoặc downtime.
- Số giờ thu thập dữ liệu có thể thiếu nếu pipeline bị gián đoạn.
- Một kỳ có thể chứa thêm ngày cuối tuần hoặc ngày nghỉ.

Nếu volume phát sinh gần đều theo ngày và exposure tương đương, có thể bổ sung average per active day. Nhưng chia cho số ngày không tự sửa được mọi khác biệt về lịch; cần kiểm tra weekday mix và cường độ hoạt động.

### 5.2. Thành phần thứ trong tuần

Một tháng có thể có năm ngày thứ Bảy, trong khi tháng khác chỉ có bốn. Nếu booking cuối tuần cao hơn, tổng tháng thay đổi ngay cả khi hành vi theo từng thứ không đổi.

Có thể:

- So sánh các tuần hoàn chỉnh từ thứ Hai đến Chủ nhật.
- So cùng thứ trong tuần.
- Ước lượng hiệu ứng weekday trong mô hình.
- Chuẩn hóa theo số ngày hoạt động phù hợp.
- Báo cáo cả tổng volume và rate/active day.

Không chọn một vài ngày có cùng thứ sau khi xem kết quả rồi gọi đó là baseline chính. Nếu cần so theo thứ, xác định quy tắc trước và áp dụng cho toàn bộ kỳ.

### 5.3. Ngày lễ và sự kiện di động

Ngày Tết âm lịch, lễ tôn giáo hoặc một số sự kiện mua sắm không rơi vào cùng ngày dương lịch mỗi năm. So sánh “tháng 1 với tháng 1” có thể đặt một năm trước kỳ nghỉ và năm khác sau kỳ nghỉ.

Cách phù hợp hơn có thể là:

- So sánh cùng số ngày trước/sau ngày sự kiện.
- So sánh cùng giai đoạn chuẩn bị, cao điểm và hậu lễ.
- Ghi rõ ngày nghỉ, số ngày chiến dịch và thời gian đóng cửa.
- So sánh với nhóm/thị trường không chịu cùng sự kiện nếu có thiết kế hợp lý.

Không gộp các giai đoạn trước lễ, trong lễ và sau lễ nếu hành vi khác nhau rõ rệt mà không giải thích.

### 5.4. Thay đổi cấu trúc kinh doanh

YoY không tự loại bỏ mọi yếu tố gây nhiễu. Hai năm có thể khác nhau về:

- Số thị trường và thành phố đang hoạt động.
- Cơ cấu người dùng mới/quay lại.
- Nguồn cung, số listing hoặc số chủ nhà.
- Giá, phí, chính sách và sản phẩm.
- Kênh acquisition và ngân sách marketing.
- Định nghĩa event hoặc cách ghi nhận dữ liệu.

Khi cấu trúc thay đổi, báo cáo nên tách growth do volume, mix và rate; hoặc trình bày so sánh trên một tập thị trường/sản phẩm ổn định như sensitivity analysis. Đừng loại thị trường mới khỏi headline mà không nói rõ phạm vi.

## 6. Đừng trộn volume, rate và mẫu số

Một lỗi thường gặp là so sánh số booking tuyệt đối trong khi lượng người dùng đủ điều kiện đã thay đổi mạnh. Volume có thể tăng vì traffic tăng, dù conversion không đổi hoặc giảm.

Ví dụ:

| Kỳ | Eligible requests | Confirmed bookings | Conversion |
| --- | ---: | ---: | ---: |
| Kỳ A | 10.000 | 2.000 | 20,0% |
| Kỳ B | 12.000 | 2.160 | 18,0% |

Booking tăng 8%, nhưng conversion giảm 2 điểm phần trăm. Hai kết quả không mâu thuẫn: mẫu số tăng nhanh hơn numerator.

### 6.1. Tính rate từ tổng numerator và denominator

Khi gộp nhiều ngày hoặc nhiều nhóm, công thức đúng thường là:

\[
Rate_{overall}=\frac{\sum_i Numerator_i}{\sum_i Denominator_i}
\]

Không tự động lấy trung bình cộng các rate từng ngày. Ví dụ:

- Ngày A: 10 booking/100 requests = 10%.
- Ngày B: 9 booking/30 requests = 30%.
- Rate gộp = 19/130 = 14,62%.
- Trung bình không trọng số của hai rate = 20%.

Nếu mục tiêu là tỷ lệ trên toàn bộ requests, 14,62% mới là kết quả gộp đúng. Trung bình 20% trả lời câu hỏi khác: trung bình tỷ lệ của một ngày được chọn ngẫu nhiên, với mỗi ngày có trọng số như nhau.

### 6.2. Mẫu số phải giữ đúng ý nghĩa

Đối với mỗi rate, hãy xác định:

- Đơn vị đủ điều kiện: user, request, session hay exposure.
- Một đơn vị có thể xuất hiện nhiều lần không.
- Denominator có thay đổi theo ngày hoặc nhóm không.
- Có điều kiện maturity để outcome được quan sát đầy đủ không.
- Các kỳ có cùng định nghĩa và quy tắc loại trừ không.

Nếu metric là booking trên eligible request, không đổi sang booking trên active user chỉ vì tỷ lệ mới cao hơn. Đó là metric khác, cần tên và giải thích riêng.

## 7. Dữ liệu chưa trưởng thành và độ trễ ghi nhận

Một kỳ gần hiện tại thường thiếu outcome vì người dùng chưa có đủ thời gian chuyển đổi hoặc event chưa được ingest. Nếu conversion window là 7 ngày, các request mới tạo trong 1–2 ngày gần nhất chưa thể được so sánh công bằng với cohort đã đủ 7 ngày.

Ví dụ: báo cáo booking 7 ngày theo ngày tạo request. Cohort ngày 1 đã đủ cửa sổ quan sát; cohort ngày 7 có thể chỉ mới có một phần outcome. Nếu đưa tất cả vào denominator nhưng outcome chưa đến, conversion của ngày 7 bị thấp giả tạo.

Cần:

- Chốt as-of timestamp và timezone.
- Xác định outcome window và data latency.
- Chỉ so sánh các cohort đã đủ maturity, hoặc báo cáo riêng phần immature.
- Nếu dữ liệu đến muộn, xác định backfill policy và thời điểm snapshot.
- Không coi missing event là thất bại nếu chưa đủ thời gian quan sát.

Một kỳ lịch vừa kết thúc vẫn có thể chưa trưởng thành về mặt dữ liệu. “Đã hết tháng” không đồng nghĩa “đã ghi nhận đủ booking, hủy và hoàn tiền”.

## 8. Phân tích bằng Python: MoM, YoY và tổng năm

Ví dụ sau sử dụng bảng booking giả định ở mục 2. Mục tiêu là tính các phép so sánh khác nhau từ cùng một chuỗi dữ liệu, để thấy chúng trả lời những câu hỏi khác nhau.

### Ô 1 — Tạo chuỗi tháng tổng hợp

~~~python
import numpy as np
import pandas as pd

months = pd.date_range(
    "2025-01-01",
    periods=24,
    freq="MS",
)

bookings = [
    800, 760, 900, 920, 980, 1000,
    1100, 1150, 1050, 1000, 1200, 1500,
    900, 820, 990, 1010, 1070, 1090,
    1200, 1260, 1150, 1100, 1320, 1650,
]

monthly = pd.DataFrame({
    "month": months,
    "bookings": bookings,
}).set_index("month")

assert len(monthly) == 24
assert monthly["bookings"].sum() == 25920
annual_totals = monthly.groupby(monthly.index.year)["bookings"].sum()
assert annual_totals.loc[2025] == 12360
assert annual_totals.loc[2026] == 13560
~~~

### Ô 2 — Tính MoM và YoY riêng biệt

~~~python
monthly["mom_pct"] = (
    monthly["bookings"].pct_change() * 100
)
monthly["yoy_pct"] = (
    monthly["bookings"].pct_change(12) * 100
)

jan_2026 = monthly.loc["2026-01-01"]

assert np.isclose(
    jan_2026["mom_pct"],
    -40.0,
)
assert np.isclose(
    jan_2026["yoy_pct"],
    12.5,
)

print(
    monthly.loc[
        pd.to_datetime([
            "2025-12-01", "2026-01-01",
            "2026-11-01", "2026-12-01",
        ]),
        ["bookings", "mom_pct", "yoy_pct"],
    ]
)
~~~

### Ô 3 — Tính tăng trưởng cả năm

~~~python
annual = monthly["bookings"].resample("YS").sum()
annual_growth_pct = annual.pct_change() * 100

assert annual.loc["2025-01-01"] == 12360
assert annual.loc["2026-01-01"] == 13560
assert np.isclose(
    annual_growth_pct.loc["2026-01-01"],
    (13560 / 12360 - 1) * 100,
)

print(annual)
print(annual_growth_pct)
~~~

Không dùng MoM để trả lời câu hỏi tăng trưởng cả năm; không dùng tổng năm để kết luận biến động vận hành tuần gần nhất. Chọn tần suất và baseline theo quyết định cần hỗ trợ.

## 9. So sánh theo tuần, thứ trong tuần và cửa sổ lăn

### 9.1. Tuần phải hoàn chỉnh và cùng quy tắc

Nếu báo cáo tuần từ thứ Hai đến Chủ nhật, không so tuần hiện tại mới có ba ngày với tuần trước đủ bảy ngày. Có thể so cùng số ngày đã trôi qua, nhưng cần nêu rõ đó là partial-week comparison và kiểm tra weekday mix.

### Ô 4 — Tổng hợp ngày thành tuần hoàn chỉnh

~~~python
daily = pd.read_parquet("daily_booking_metrics.parquet")
daily["date"] = pd.to_datetime(
    daily["date"],
    errors="raise",
)
daily = daily.sort_values("date").set_index("date")
daily.index = daily.index.tz_localize("Asia/Ho_Chi_Minh")

weekly = daily.resample("W-SUN").agg({
    "bookings": "sum",
    "eligible_requests": "sum",
    "active_days": "sum",
})

weekly["conversion_rate"] = (
    weekly["bookings"]
    / weekly["eligible_requests"].replace(0, np.nan)
)
weekly["bookings_per_active_day"] = (
    weekly["bookings"]
    / weekly["active_days"].replace(0, np.nan)
)

assert (weekly.index.dayofweek == 6).all()
~~~

Đoạn mã giả định nguồn có một dòng cho mỗi ngày lịch địa phương tại Việt Nam, cột date là ngày không timezone và được gắn múi giờ Asia/Ho_Chi_Minh trước khi resample. Nếu nguồn đã có timezone, phải chuyển đổi theo schema thay vì localize lần nữa. Trong production cần kiểm tra missing dates, downtime và số ngày hoạt động trước khi so sánh.

### 9.2. Cùng thứ trong tuần

Nếu booking có pattern weekday/weekend, có thể nhóm theo weekday để xem cấu trúc:

### Ô 5 — Tính baseline theo thứ trong tuần

~~~python
daily["weekday"] = daily.index.dayofweek
weekday_profile = (
    daily.groupby("weekday")["bookings"]
    .agg(["mean", "median", "count"])
)

assert weekday_profile.index.min() == 0
assert weekday_profile.index.max() == 6
print(weekday_profile)
~~~

Đây là mô tả lịch sử. Khi có trend hoặc chiến dịch, trung bình lịch sử theo weekday có thể không phải baseline đủ tốt. Có thể cần cửa sổ gần đây, phân tách theo mùa hoặc mô hình có nhiều biến giải thích.

### 9.3. Rolling average giúp làm mượt, nhưng không xóa mùa vụ

### Ô 6 — Tính trung bình lăn 7 ngày

~~~python
daily["bookings_7d_avg"] = (
    daily["bookings"]
    .rolling(window=7, min_periods=7)
    .mean()
)

daily["bookings_28d_avg"] = (
    daily["bookings"]
    .rolling(window=28, min_periods=28)
    .mean()
)

assert daily["bookings_7d_avg"].iloc[:6].isna().all()
assert daily["bookings_28d_avg"].iloc[:27].isna().all()
~~~

Rolling window 7 ngày giảm ảnh hưởng của pattern từng ngày trong tuần nhưng các cửa sổ chồng lấn mạnh, nên các điểm liên tiếp không độc lập. Đường trung bình lăn có thể làm chậm tín hiệu đột ngột và không tự loại bỏ mùa vụ tháng/năm.

## 10. Điều chỉnh mùa vụ và decomposition

### 10.1. Khi nào nên dùng seasonal adjustment?

Seasonal adjustment hữu ích khi cần quan sát chuyển động nền sau khi loại phần lặp lại theo mùa. Ví dụ: muốn biết booking tháng 1 có cao hơn mức thường thấy của tháng 1 hay không, thay vì chỉ so với tháng 12.

Một phương pháp là decomposition thành trend, seasonal và residual. Với chuỗi tháng có mùa vụ năm, period thường là12; chuỗi tuần có mùa vụ năm có thể cần period xấp xỉ52, nhưng cần đủ nhiều năm và kiểm tra ngày lễ/tuần 53. Dữ liệu ngày có thể có mùa vụ tuần period7 và thêm mùa vụ năm dài hơn.

### Ô 7 — Kiểm tra tần suất và dữ liệu thiếu trước STL

~~~python
from statsmodels.tsa.seasonal import STL

series = monthly["bookings"].asfreq("MS")

if series.isna().any():
    raise ValueError(
        "Monthly series has missing periods; resolve before STL"
    )
if len(series) < 24:
    raise ValueError(
        "Need at least two annual seasonal cycles for this example"
    )

stl = STL(
    series,
    period=12,
    robust=True,
).fit()

seasonally_adjusted = series - stl.seasonal

assert len(seasonally_adjusted) == len(series)
assert seasonally_adjusted.notna().all()
~~~

Đây là decomposition cộng. Nếu seasonal amplitude tỷ lệ với mức của chuỗi, có thể phân tích log trước rồi chuyển đổi theo cách diễn giải phù hợp. Không cộng/trừ seasonal component một cách tùy tiện khi mô hình được chọn là multiplicative.

### Ô 8 — Xem thành phần seasonal và residual

~~~python
components = pd.DataFrame({
    "observed": series,
    "trend": stl.trend,
    "seasonal": stl.seasonal,
    "residual": stl.resid,
})

assert np.allclose(
    components["observed"],
    components["trend"]
    + components["seasonal"]
    + components["residual"],
    equal_nan=True,
)

print(components.tail(6))
~~~

Decomposition giúp mô tả cấu trúc chuỗi; nó không chứng minh mùa vụ ổn định trong tương lai hoặc giải thích nguyên nhân. Nếu có điểm gãy do thay đổi sản phẩm, tracking hoặc thị trường, seasonal component ước lượng trên toàn chuỗi có thể gây hiểu nhầm.

### 10.2. Seasonal index cần được ước lượng cẩn thận

Không nên lấy trung bình thô của mọi tháng 12 rồi chia trung bình mọi tháng 1 nếu chuỗi có xu hướng tăng mạnh; mức năm sau vốn cao hơn năm trước. Cần loại trend hoặc dùng decomposition/mô hình phù hợp trước khi ước lượng seasonal pattern.

Báo cáo nên nêu:

- Tần suất và period đã giả định.
- Số chu kỳ quan sát được.
- Hai chu kỳ năm chỉ là mức tối thiểu cho ví dụ; nhiều chu kỳ ổn định hơn thường cần thiết để đánh giá mùa vụ đáng tin cậy.
- Cách xử lý missing/outlier.
- Có dùng robust decomposition hay không.
- Khoảng thời gian dùng để ước lượng seasonal pattern.
- Điểm gãy và thay đổi cấu trúc có thể làm mô hình không ổn định.

## 11. Ngày lễ, khuyến mãi và sự kiện di động

So sánh hai tháng cùng tên có thể không phản ánh cùng giai đoạn nhu cầu. Khi ngày lễ di chuyển, hãy xây dựng event calendar với ngày bắt đầu, ngày kết thúc, giai đoạn trước lễ, cao điểm và hậu lễ.

### 11.1. Event-relative comparison

Ví dụ với một dịp lễ:

- D−14 đến D−1: giai đoạn trước lễ.
- D0 đến D+3: giai đoạn cao điểm.
- D+4 đến D+14: giai đoạn sau lễ.

Các cửa sổ trên chỉ là ví dụ. Độ dài phải phù hợp hành vi đặt chỗ, lead time và thời gian nghỉ thực tế. So sánh cùng giai đoạn event-relative giữa các năm, đồng thời báo khác biệt về ngày trong tuần và điều kiện vận hành.

### Ô 9 — Tạo ngày tương đối với sự kiện

~~~python
event_date = pd.Timestamp("2026-02-17", tz="Asia/Ho_Chi_Minh")

event_daily = daily.copy()
event_daily["local_date"] = event_daily.index.date

event_daily["days_from_event"] = (
    pd.to_datetime(event_daily["local_date"])
    - event_date.tz_localize(None).normalize()
).dt.days

event_daily["event_phase"] = np.select(
    [
        event_daily["days_from_event"].between(-14, -1),
        event_daily["days_from_event"].between(0, 3),
        event_daily["days_from_event"].between(4, 14),
    ],
    ["pre", "peak", "post"],
    default="outside",
)

assert set(event_daily["event_phase"].unique()).issubset(
    {"pre", "peak", "post", "outside"}
)
~~~

Đoạn mã tiếp nối giả định daily index đã được gắn Asia/Ho_Chi_Minh ở ô 4; do đó lấy trực tiếp ngày địa phương từ index. Nếu dữ liệu nguồn dùng timezone khác, chuyển về timezone thị trường trước khi lấy ngày. Ngày lễ minh họa phải được xác nhận theo lịch chính thức và thị trường đang phân tích.

### 11.2. Tách tác động ngày lễ và khuyến mãi

Nếu chiến dịch marketing chạy đúng dịp lễ, dữ liệu quan sát có thể không tách được hiệu ứng mùa vụ khỏi hiệu ứng chiến dịch. Hãy ghi rõ overlap; nếu có nhóm holdout hoặc thị trường đối chứng phù hợp, dùng thiết kế đó để đánh giá tác động gia tăng. Không gán toàn bộ mức tăng của giai đoạn lễ cho chiến dịch.

## 12. SQL và bảng tính: bảo đảm kỳ được định nghĩa nhất quán

### 12.1. SQL dùng khoảng thời gian nửa mở

Ví dụ truy vấn tổng booking theo tháng cho hai năm:

~~~sql
SELECT
    DATE_TRUNC('month', created_at_utc) AS month_start_utc,
    COUNT(DISTINCT booking_id) AS bookings
FROM canonical_bookings
WHERE created_at_utc >= :start_utc
  AND created_at_utc < :end_utc
  AND booking_status = 'confirmed'
GROUP BY 1
ORDER BY 1;
~~~

Dùng start inclusive và end exclusive để tránh đếm trùng event đúng đầu kỳ tiếp theo. Đảm bảo timezone của mốc lọc cùng quy ước với cột timestamp. Nếu booking_id không phải grain duy nhất hoặc có trạng thái thay đổi, cần canonicalize theo quy tắc trước khi đếm.

### 12.2. SQL tính rate theo tháng bằng tổng numerator/denominator

~~~sql
SELECT
    DATE_TRUNC('month', request_created_at_utc) AS month_start_utc,
    SUM(CASE WHEN confirmed_within_7d = 1 THEN 1 ELSE 0 END)
        AS converted_requests,
    COUNT(*) AS eligible_requests,
    SUM(CASE WHEN confirmed_within_7d = 1 THEN 1 ELSE 0 END)::numeric
        / NULLIF(COUNT(*), 0) AS conversion_rate
FROM canonical_eligible_requests
WHERE request_created_at_utc >= :start_utc
  AND request_created_at_utc < :end_utc
  AND outcome_matured = TRUE
GROUP BY 1
ORDER BY 1;
~~~

Mẫu số ở đây là eligible requests đã đủ maturity. Nếu muốn báo cả cohort chưa trưởng thành, hãy thêm cột matured count và báo riêng; không gộp chúng như thất bại.

### 12.3. Công thức bảng tính

Giả sử bảng tính có:

| Cột | Nội dung |
| --- | --- |
| A | Tháng |
| B | Booking hiện tại |
| C | Booking baseline |
| D | Growth % |
| E | Eligible requests |
| F | Converted requests |
| G | Conversion rate |

Công thức D2:

~~~excel
=IFERROR((B2-C2)/C2,NA())
~~~

Công thức G2:

~~~excel
=IFERROR(F2/E2,NA())
~~~

Nếu muốn so sánh cùng tháng năm trước, cần lấy đúng dòng tháng tương ứng của năm trước; không mặc định dòng ngay phía trên luôn là YoY nếu bảng đã lọc hoặc sắp xếp khác. Khi tổng hợp nhiều dòng, tính tổng converted chia tổng eligible thay vì trung bình cộng cột G nếu mỗi dòng có mẫu số khác nhau.

## 13. So sánh mô tả không phải bằng chứng nhân quả

Giả sử booking tăng 10% YoY sau khi triển khai một chiến dịch. Điều này chưa đủ để kết luận chiến dịch tạo ra mức tăng 10%. Cùng thời điểm có thể có mùa cao điểm, thay đổi giá, nguồn cung, đối thủ, thời tiết, chính sách hoặc thay đổi tracking.

Cần phân biệt:

- **Mô tả:** chỉ số thay đổi bao nhiêu giữa hai kỳ.
- **Dự báo:** mức thay đổi so với giá trị kỳ vọng từ mô hình.
- **Nhân quả:** phần thay đổi có thể quy cho can thiệp, dựa trên thiết kế và giả định nhận diện.

Nếu đánh giá thay đổi sản phẩm/marketing, ưu tiên randomized holdout khi khả thi. Khi không thể randomize, cân nhắc difference-in-differences, interrupted time series hoặc phương pháp phù hợp khác; phải kiểm tra giả định như parallel trends, cấu trúc can thiệp và sự kiện đồng thời.

Không dùng YoY hoặc seasonal adjustment để tuyên bố nhân quả. Chúng có thể giúp xây baseline mô tả tốt hơn, nhưng không tự tạo ra nhóm đối chứng.

## 14. Tránh cherry-picking kỳ so sánh

Các dấu hiệu cảnh báo:

- Chỉ báo cáo MoM khi tăng nhưng chuyển sang YoY khi MoM giảm.
- Chọn ngày bắt đầu/kết thúc sau khi xem biểu đồ.
- Loại các tuần xấu nhưng giữ tuần tốt mà không có quy tắc.
- So kỳ hiện tại đủ ngày với kỳ trước chưa đủ hoặc ngược lại.
- Chỉ chọn thị trường, thiết bị hoặc phân khúc có growth tốt.
- Đổi từ volume sang rate sau khi một metric không thuận lợi.
- Dùng rolling window chồng lấn nhưng diễn giải như các kỳ độc lập.
- Không báo ngày lễ, downtime hoặc data backfill.
- Gọi một thay đổi mùa vụ là tác động chiến dịch.

Cách giảm rủi ro:

1. Chốt primary comparison trong analysis plan.
2. Lưu lý do chọn baseline dựa trên cơ chế kinh doanh.
3. Báo các phép so sánh phụ đã định nghĩa.
4. Nếu phát sinh phép so sánh mới sau khi xem kết quả, gắn nhãn exploratory.
5. Báo cả số tuyệt đối, rate, denominator và mức độ bất định.
6. Giữ nguyên lịch sử phân tích và decision log.

## 15. Bài tập thực hành

**Bài 1 — Diễn giải hai tỷ lệ tăng trưởng.** Tháng 1/2026 có 900 booking, tháng 12/2025 có 1.500, tháng 1/2025 có 800. Tính MoM và YoY. Vì sao hai kết quả không mâu thuẫn?

**Bài 2 — Tăng trưởng năm.** Dùng tổng booking 2025 là12.360 và 2026 là13.560. Tính annual growth và giải thích câu hỏi mà con số này trả lời.

**Bài 3 — Chọn baseline.** Bạn cần đánh giá booking tuần hiện tại có bất thường không. Nêu baseline phù hợp và ít nhất ba điều kiện cần kiểm tra.

**Bài 4 — Ngày lễ di động.** Một dịp lễ rơi vào tháng 1 năm trước nhưng tháng 2 năm nay. Vì sao so tháng 1 với tháng 1 có thể sai? Đề xuất event-relative window.

**Bài 5 — Volume và rate.** Kỳ A có10.000 requests và2.000 bookings; kỳ B có12.000 requests và2.160 bookings. Tính growth booking và conversion ở mỗi kỳ. Kết luận khác nhau thế nào?

**Bài 6 — Trung bình rate.** Ngày A có10/100=10%, ngày B có9/30=30%. Tính rate gộp và trung bình không trọng số. Chỉ ra phép tính phù hợp khi muốn biết tỷ lệ trên toàn bộ requests.

**Bài 7 — Dữ liệu chưa trưởng thành.** Conversion window 7 ngày, cohort gần nhất mới có hai ngày quan sát. Cần xử lý thế nào trước khi so với cohort đã đủ bảy ngày?

**Bài 8 — Mùa vụ nhiều tầng.** Booking tăng cuối tuần và tăng vào mùa du lịch. Đề xuất cách so sánh để không trộn hai loại mùa vụ.

**Bài 9 — Decomposition.** Một chuỗi tháng có 30 tháng dữ liệu và một tháng bị thiếu. Có thể chạy STL period12 ngay không? Cần kiểm tra và xử lý gì?

**Bài 10 — Phân tích nhân quả.** Booking tăng10% YoY sau khi ra mắt chiến dịch. Vì sao chưa thể kết luận chiến dịch tạo ra mức tăng đó? Nêu một thiết kế phù hợp hơn.

**Bài 11 — Phát hiện cherry-picking.** Analyst báo MoM khi dương, YoY khi âm và không nêu baseline đã chọn sau khi xem kết quả. Xác định rủi ro và cách sửa báo cáo.

**Bài 12 — Viết comparison contract.** Chọn một metric kinh doanh và viết current window, baseline, timezone, grain, denominator, maturity, calendar alignment, exclusions và primary comparison.

## 16. Đáp án tự đối chiếu

1. **Bài 1:** MoM =900/1.500−1=−40%. YoY =900/800−1=+12,5%. MoM so tháng thấp điểm với tháng cao điểm; YoY so cùng tháng qua năm, nên cả hai có thể đúng.

2. **Bài 2:** Annual growth =(13.560/12.360−1)×100≈9,71%. Nó trả lời tổng volume năm 2026 thay đổi bao nhiêu so với tổng năm 2025, không mô tả biến động từng tháng hay tác động nhân quả.

3. **Bài 3:** Có thể so tuần hoàn chỉnh với cùng thứ trong tuần của các tuần trước hoặc cùng giai đoạn các năm nếu mùa vụ năm mạnh. Kiểm tra tuần đủ bảy ngày, weekday mix, ngày lễ/khuyến mãi, downtime, nguồn cung, định nghĩa metric và maturity.

4. **Bài 4:** Hai tháng dương lịch không chứa cùng giai đoạn trước/trong/sau lễ. So D−14 đến D−1, D0 đến D+3 và D+4 đến D+14 qua các năm, đồng thời kiểm tra weekday và thời lượng nghỉ.

5. **Bài 5:** Booking growth =2.160/2.000−1=8%. Conversion A=20%; B=18%, giảm2 điểm phần trăm. Volume tăng do denominator tăng, nhưng hiệu quả chuyển đổi trên mỗi request giảm.

6. **Bài 6:** Rate gộp =19/130≈14,62%. Trung bình không trọng số =(10%+30%)/2=20%. Nếu cần tỷ lệ trên toàn bộ requests, dùng 14,62% vì mỗi request có trọng số như nhau.

7. **Bài 7:** Không so cohort immature với cohort mature như cùng điều kiện. Chờ đủ 7 ngày cộng data latency, loại cohort chưa mature khỏi primary comparison hoặc báo riêng trạng thái immature; ghi as-of và policy.

8. **Bài 8:** Phân tầng theo weekday và season/event, hoặc dùng mô hình có biến weekday cùng seasonal calendar. So cùng thứ trong các giai đoạn mùa vụ tương đương; báo riêng cuối tuần và mùa cao điểm.

9. **Bài 9:** Không chạy ngay trên chuỗi thiếu kỳ. Xác định tháng bị thiếu là không có hoạt động hay dữ liệu mất; khôi phục hoặc xử lý missing theo phương pháp có lý do, giữ tần suất đều, kiểm tra đủ chu kỳ và điểm gãy. 30 tháng chỉ hơn hai chu kỳ nhưng ước lượng seasonal pattern còn hạn chế.

10. **Bài 10:** Có thể có mùa vụ, thay giá, nguồn cung, đối thủ hoặc thay đổi tracking đồng thời. Dùng randomized holdout khi khả thi; nếu không, cân nhắc DiD/ITS với nhóm đối chứng hoặc giả định được kiểm tra.

11. **Bài 11:** Đây là cherry-picking baseline và thiếu minh bạch. Chốt một primary comparison dựa trên câu hỏi, báo MoM và YoY như hai góc nhìn có nhãn, ghi rõ lý do, ngày lễ và thay đổi cấu trúc; đánh dấu lựa chọn phát sinh là exploratory.

12. **Bài 12:** Một contract tốt có đủ metric/grain, current và baseline window, timezone, start/end rule, denominator, maturity, calendar alignment, exclusions, primary comparison và sensitivity. Phải ghi version và thời điểm khóa trước khi xem kết quả.

## 17. Checklist trước khi công bố so sánh

### Định nghĩa và kỳ tham chiếu
- [ ] Câu hỏi kinh doanh và quyết định cần hỗ trợ đã rõ.
- [ ] Metric, grain, numerator và denominator nhất quán.
- [ ] Primary comparison và baseline được chọn trước khi xem kết quả.
- [ ] Current/baseline window có start, end, timezone và quy tắc biên rõ.
- [ ] Hai kỳ có độ dài và số ngày hoạt động phù hợp.

### Mùa vụ và lịch
- [ ] Đã kiểm tra weekday/weekend mix.
- [ ] Đã xem ngày lễ, mùa du lịch, khuyến mãi và event calendar.
- [ ] Đã xem trend, seasonal pattern, điểm gãy và downtime.
- [ ] Ngày lễ di động được so theo event-relative windows khi cần.
- [ ] Không nhầm seasonal decomposition với bằng chứng nhân quả.

### Chất lượng dữ liệu và diễn giải
- [ ] Kỳ dữ liệu đủ hoàn chỉnh và outcome đủ maturity.
- [ ] As-of, data latency và backfill được ghi nhận.
- [ ] Rate gộp được tính từ tổng numerator/tổng denominator.
- [ ] Volume và rate được phân biệt.
- [ ] Phân tích phụ và lựa chọn sau khi xem dữ liệu được gắn nhãn exploratory.
- [ ] Kết luận mô tả không bị trình bày thành tác động nhân quả.
- [ ] Giới hạn, bất định và các phép so sánh liên quan được báo cáo.

## 18. Ghi nhớ

- Phần trăm tăng/giảm luôn phụ thuộc baseline; không có một kỳ so sánh phù hợp cho mọi câu hỏi.
- MoM, YoY, WoW, rolling và event-relative trả lời những câu hỏi khác nhau.
- Mùa vụ lặp lại theo lịch; trend là chuyển động nền; chu kỳ và biến động bất thường cần được xem riêng.
- Cùng tháng năm trước thường giúp kiểm tra mùa vụ năm nhưng không tự loại bỏ thay đổi cấu trúc.
- Ngày hoạt động, weekday mix, ngày lễ di động và campaign calendar có thể làm hai kỳ không tương đương.
- Phân biệt volume với rate; rate gộp phải dùng tổng numerator chia tổng denominator.
- Không đưa cohort chưa đủ maturity vào cùng phép so sánh với cohort đã đủ outcome window.
- Rolling average làm mượt dữ liệu nhưng cửa sổ chồng lấn và không tự loại hết mùa vụ.
- Seasonal decomposition hỗ trợ mô tả chuỗi, không chứng minh nguyên nhân.
- So sánh trước/sau hoặc YoY không tự chứng minh chiến dịch gây ra thay đổi.
- Khóa primary comparison trước, ghi decision log và gắn nhãn exploratory cho lựa chọn phát sinh sau khi xem kết quả.

Quy trình **“xác định câu hỏi → chốt metric và baseline → kiểm tra lịch/mùa vụ → kiểm tra denominator và maturity → tính MoM/YoY hoặc event-relative → phân tích độ nhạy → diễn giải đúng giới hạn”** giúp DATA_ANALYTICS so sánh công bằng, tránh cherry-picking và đưa ra khuyến nghị có căn cứ.

