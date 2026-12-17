# Thiết lập baseline naive, seasonal naive và moving average

Một đội vận hành muốn dự báo số đơn hoàn tất theo ngày cho tuần tới để bố trí ca trực. Mô hình phức tạp vừa được đề xuất cho kết quả nghe có vẻ tốt, nhưng chưa ai kiểm tra liệu nó có dự báo tốt hơn cách **giữ nguyên giá trị ngày gần nhất**, **lặp lại cùng thứ của tuần trước**, hay **lấy trung bình các ngày gần đây** hay không. Thiếu ba mốc so sánh này, lời khẳng định “mô hình đã đạt MAE 4 đơn” gần như không có ngữ cảnh: 4 đơn có thể rất tốt, cũng có thể thua một baseline đơn giản.

Trong chương **Dự báo** của dịch vụ **DATA_ANALYTICS**, bài này xây dựng và đánh giá ba nhóm **baseline forecasting**: **naive**, **seasonal naive** và **moving average**. Mục tiêu không phải chọn thuật toán trông hiện đại nhất mà là chuyển câu hỏi kinh doanh thành **forecast contract**, tạo dự báo hợp lệ tại thời điểm ra quyết định, so kết quả trên những ngày tương lai giống nhau, rồi đưa khuyến nghị có căn cứ.

Toàn bộ chuỗi thời gian, sản lượng và ngày trong bài là **dữ liệu giả định để học tập**, không phải dữ liệu của doanh nghiệp thực. Các mã Python, base R và PostgreSQL tự chứa minh họa cách tái tạo kết quả; kết luận về baseline tốt nhất **chỉ đúng với bộ số liệu và phép đánh giá trong bài**, không tự áp dụng cho mùa vụ hoặc thị trường khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **actual**, **forecast**, **forecast origin**, **horizon** và **data as-of**.
2. Định nghĩa rõ forecast target theo **một ngày, một vùng/nhóm sản phẩm và một trạng thái nghiệp vụ**.
3. Thiết lập baseline **naive** (lặp giá trị quan sát mới nhất).
4. Thiết lập baseline **seasonal naive** (lặp kỳ cùng vị trí trong mùa vụ, ví dụ cùng thứ tuần trước).
5. Thiết lập baseline **moving average** (trung bình k giá trị quan sát gần nhất).
6. Tách **fixed-origin multi-step forecast** khỏi **walk-forward one-step forecast**.
7. Tạo forecast không sử dụng bất kỳ actual nào phát sinh **sau forecast origin**.
8. Chia dữ liệu **theo thời gian**, giữ validation và test đúng vai trò.
9. Đánh giá các baseline trên **cùng target dates và cùng data coverage**.
10. Tính **MAE, RMSE, signed bias** và **WAPE** từ sai số từng ngày.
11. Hiểu tại sao model tốt nhất để dự báo **tổng tuần** có thể không tốt nhất để phân bổ **nhân sự theo ngày**.
12. Chọn độ dài moving average k và chu kỳ mùa vụ s **trước khi xem test outcome**.
13. Xử lý dữ liệu thiếu, ngày có 0 thực, đơn hủy, backfill và timezone.
14. Dựng quy trình **rolling-origin backtest** phù hợp với quyết định kinh doanh.
15. Trình bày baseline như **điểm chuẩn tối thiểu**, không đồng nhất với ước lượng nhân quả hay interval dự báo.
16. Tái lập ví dụ bằng Python/pandas, base R và SQL, rồi tự đối chiếu bằng bài tập.

## 2. Câu hỏi kinh doanh và forecast contract

Ví dụ xuyên suốt:

> “Tại cuối Chủ nhật, khi bảy ngày gần nhất đã chốt, dự báo **số đơn hoàn tất của từng ngày từ thứ Hai đến Chủ nhật tuần sau** để lập ca nhân sự. Một dự báo được tạo một lần, trước khi tuần tới bắt đầu.”

**Forecast contract:**

| Thành phần | Quy tắc của bài | Lưu ý |
| --- | --- | --- |
| **Target** | Số **đơn hoàn tất** trên mỗi ngày lịch | Đếm distinct order ID đủ điều kiện, không đếm attempts |
| **Grain** | **Một dòng / ngày** | Một vùng và một dịch vụ giả định duy nhất |
| **Reporting timezone** | `Asia/Ho_Chi_Minh` | Cắt ngày theo giờ Việt Nam |
| **Frequency** | Một ngày lịch | Không phải giờ hoặc một ca làm việc |
| **Forecast origin** | Cuối Chủ nhật sau khi ngày đó đã đủ dữ liệu | Không có actual của thứ Hai tuần sau |
| **Horizon** | `H=7` ngày tương lai | Dự báo cả tuần cùng lúc |
| **Seasonal period giả định** | `s=7` ngày | Cùng thứ trong tuần trước |
| **Moving average** | `k=3` hoặc `k=7` ngày gần nhất | Dùng trung bình **chỉ trên history tại origin** |
| **Dữ liệu đủ** | Không missing trong cửa sổ được dùng | Missing không tự là 0 |
| **Evaluation** | So trên bảy actual của đúng tuần sau, khi actual đã chốt | Không cherry-pick ngày dễ |
| **Error convention** | `e_t=y_t-\widehat y_t` | Dương nghĩa là **dự báo thấp** |

**Không thay target giữa chừng:** đếm “đơn đã đặt” thay cho “đơn hoàn tất” hoặc thay đổi timezone có thể cho một chuỗi khác. Nếu quyết định điều phối dựa trên số lượt phục vụ theo giờ, việc forecast đơn theo ngày là một baseline **cho mục tiêu ngày**, chưa đáp ứng đầy đủ phân bổ theo giờ.

### 2.1. Actual và forecast khác nhau ở thời điểm biết thông tin

- `y_t`: actual của ngày t, chỉ được xem là **đã biết** khi nguồn hoàn tất và có watermark phù hợp.
- `\widehat y_{T+h\mid T}`: dự báo cho ngày `T+h` được tạo với thông tin có thể biết tới **origin T**.
- `h`: khoảng cách dự báo, như `h=1` cho ngày kế, `h=7` cho Chủ nhật tiếp theo.

Ký hiệu sau dấu `\mid T` không phải trang trí. Nó khẳng định thuật toán **không được nhìn actual của ngày sau T** khi tạo dự báo. Một bài test chỉ đúng nếu điều kiện này được giữ.

### 2.2. “Baseline” không phải là mô hình kém chất lượng

Baseline là một **mốc tham chiếu được xác định trước**, minh bạch, rẻ và dễ kiểm toán. Nếu mô hình phức tạp không cải thiện được baseline ngoài mẫu theo KPI thật sự quan trọng, không có đủ lý do chỉ vì nó có nhiều tham số mà đưa vào vận hành. Baseline còn giúp phát hiện lỗi pipeline: nếu thuật toán mới đạt kết quả **quá hoàn hảo** so với lịch sử, phải kiểm tra leakage và trùng nhãn trước khi tin.

## 3. Bộ dữ liệu 28 ngày: bốn tuần đủ chu kỳ

Giả sử một dịch vụ ghi nhận số đơn hoàn tất hàng ngày từ **02/11/2026 đến 29/11/2026**, đều đã được xác minh đủ nguồn sau khi kỳ tương ứng kết thúc. Mỗi hàng là một ngày lịch theo `Asia/Ho_Chi_Minh`.

| Thứ | W1 02–08/11 | W2 09–15/11 | W3 16–22/11 | W4 23–29/11 |
| --- | ---: | ---: | ---: | ---: |
| **Thứ Hai** | 10 | 11 | 12 | 13 |
| **Thứ Ba** | 12 | 13 | 14 | 15 |
| **Thứ Tư** | 14 | 15 | 16 | 17 |
| **Thứ Năm** | 16 | 17 | 18 | 19 |
| **Thứ Sáu** | 18 | 19 | 20 | 21 |
| **Thứ Bảy** | 24 | 25 | 26 | 27 |
| **Chủ nhật** | 22 | 23 | 24 | 25 |
| **Tổng đơn tuần** | **116** | **123** | **130** | **137** |

Chuỗi được cố ý xây để có:

- **Mẫu thứ trong tuần rõ:** thứ Bảy cao hơn các ngày thường.
- **Tăng nhẹ từng tuần:** mỗi thứ của tuần sau cao hơn **đúng một đơn** so cùng thứ tuần trước.
- **Không thiếu dữ liệu trong ví dụ chính:** tất cả **28/28 ngày complete**; bài sẽ thảo luận trường hợp missing riêng, không âm thầm ghép vào bảng này.
- **Số đơn không âm và nguyên:** dự báo trung bình có thể là số thập phân, nhưng actual vẫn đếm từng đơn.

Đây là một chuỗi **rất ngắn và có quy luật xây dựng bằng tay**. Nó giúp kiểm tra công thức, **không** đủ để chứng minh một mùa vụ thực tế ổn định hay lựa chọn cấu hình cuối cùng cho doanh nghiệp.

### 3.1. Đối soát tổng số đơn trong bốn tuần

\[
\begin{aligned}
W1 &=10+12+14+16+18+24+22=\boxed{116},\\
W2 &=11+13+15+17+19+25+23=\boxed{123},\\
W3 &=12+14+16+18+20+26+24=\boxed{130},\\
W4 &=13+15+17+19+21+27+25=\boxed{137}.
\end{aligned}
\]

Tổng cả 28 ngày:

\[
116+123+130+137=\boxed{506\text{ đơn}}.
\]

Không có biến doanh thu hoặc sessions trong bộ dữ liệu chính. Một ví dụ về dự báo giá trị tiền hoặc tỷ lệ chuyển đổi cần định nghĩa riêng, không được tự biến các số đơn thành doanh thu hay conversion.

## 4. Chia train, validation và test theo thời gian

Để tránh lựa chọn cấu hình bằng chính dữ liệu dùng báo cáo thành tích, chia:

| Tập | Ngày | Số ngày | Vai trò |
| --- | --- | ---: | --- |
| **Initial train** | **02–15/11** (W1–W2) | **14** | Dữ liệu có thể dùng tại origin **15/11** |
| **Validation** | **16–22/11** (W3) | **7** | Chọn baseline/`k` dựa trên dự báo được tạo cuối **15/11** |
| **Final test** | **23–29/11** (W4) | **7** | Đánh giá cuối cùng từ dự báo tạo cuối **22/11** |

Quy trình vận hành giả định:

1. **15/11 23:59:59 +07**, lịch sử W1–W2 đã hoàn tất ⇒ dự báo **toàn bộ W3**.
2. Khi W3 đã kết thúc và actual đủ, tính lỗi trên W3 để **chọn phương pháp**.
3. **22/11 23:59:59 +07**, sử dụng lịch sử **W1–W3** để tạo dự báo **toàn bộ W4** bằng phương pháp đã chọn.
4. Khi W4 kết thúc, dùng W4 **duy nhất để đánh giá ngoài mẫu**. Không chỉnh lại `k` dựa trên W4 rồi gọi chính W4 là “test untouched”.

Trong bài, chúng ta vẫn hiển thị điểm của **cả các baseline trên W4 để so sánh minh họa**, nhưng lựa chọn baseline tốt nhất phải được **khóa từ validation W3** trước. Đừng coi bảng so sánh hậu nghiệm W4 là một lần tuning bổ sung.

### 4.1. Forecast origin phải khớp dữ liệu thật sự đã có

“Cuối ngày 22/11” chỉ hợp lệ nếu đơn 22/11 đã **đủ nguồn và được chốt**. Nếu pipeline nạp dữ liệu trễ tới sáng 23/11 nhưng ca trực phải chốt vào 20:00 ngày 22/11, origin thực tế chỉ có thể sử dụng các ngày đã hoàn tất **tới thời điểm 20:00**. Kịch bản trong bài giả định cuối ngày Chủ nhật đã chốt nguồn để tập trung vào logic baseline; thực tế phải kiểm tra độ trễ ingest.

## 5. Khái niệm naive forecast

**Naive** đơn giản nhất dự báo tương lai bằng **quan sát mới nhất tại origin**:

\[
\boxed{
\widehat y_{T+h\mid T}^{\mathrm{naive}}=y_T,\quad h=1,2,\ldots,H.
}
\]

Đây là baseline **last-value persistence**, không dùng trung bình, không xem xét thứ trong tuần và không có tham số được học theo dữ liệu. Nó giả định ở mức đơn giản rằng giá trị gần nhất có ích để hình dung ngày kế.

### 5.1. Naive cho W4 từ cuối ngày 22/11

Giá trị cuối W3 là **24 đơn ngày Chủ nhật 22/11**. Tại origin đó:

\[
\widehat y_{23/11\mid22/11}
=\cdots=
\widehat y_{29/11\mid22/11}
=\boxed{24\text{ đơn/ngày}}.
\]

Tổng dự báo W4:

\[
7\times24=\boxed{168\text{ đơn}}.
\]

Nếu thứ Hai thường thấp hơn Chủ nhật, naive có thể **dự báo quá cao cho đầu tuần**; nếu thứ Bảy cao hơn Chủ nhật, có thể dự báo thấp cho ngày cao điểm. Đây không phải lỗi code: baseline naive không biểu diễn weekly seasonality.

### 5.2. Đừng nhầm với “naive tăng trưởng”

Naive trong bài là **giữ y cuối**. Một mô hình `\widehat y_{T+h}=y_T+h(y_T-y_{T-1})` là **naive with drift**, một phương pháp khác; không lặng lẽ thêm drift rồi ghi kết quả dưới nhãn “naive” để được MAE thấp hơn.

## 6. Khái niệm seasonal naive forecast

Nếu số đơn có chu kỳ theo **thứ trong tuần**, cách tham chiếu tự nhiên là **lặp lại giá trị của cùng thứ tuần trước**. Với chuỗi theo ngày và seasonal period `s=7`:

\[
\boxed{
\widehat y_{T+h\mid T}^{\mathrm{seasonal\ naive}}
=y_{T+h-7},\quad 1\le h\le7.
}
\]

Ở horizon xa hơn một mùa, tiếp tục **lặp lại tuần lịch sử cuối cùng**, không truy cập actual của kỳ chưa xảy ra. Có thể viết với `k=\lceil h/7\rceil`:

\[
\widehat y_{T+h\mid T}
=y_{T+h-7k},\qquad h=1,2,\ldots.
\]

Ví dụ `h=8`, `k=2`, dự báo lặp đúng thứ Hai cuối đã biết thay vì lấy actual thứ Hai của tuần vừa forecast.

### 6.1. Seasonal naive cho W4 từ W3

| Ngày cần dự báo | Tham chiếu W3 | Seasonal naive |
| --- | --- | ---: |
| 23/11 (T2) | 16/11 (T2) | **12** |
| 24/11 (T3) | 17/11 (T3) | **14** |
| 25/11 (T4) | 18/11 (T4) | **16** |
| 26/11 (T5) | 19/11 (T5) | **18** |
| 27/11 (T6) | 20/11 (T6) | **20** |
| 28/11 (T7) | 21/11 (T7) | **26** |
| 29/11 (CN) | 22/11 (CN) | **24** |

Tổng dự báo W4:

\[
12+14+16+18+20+26+24
=\boxed{130\text{ đơn}}.
\]

Seasonal naive **khớp hình dạng thứ trong tuần** nhưng **không tự dự đoán xu hướng tăng**. Trong chuỗi synthetic, mỗi thứ tuần W4 cao hơn W3 đúng một đơn, nên baseline này sẽ dự báo thấp **một đơn ở mọi ngày**.

### 6.2. Seasonal period khác nhau theo frequency

`s=7` hợp lý khi chuỗi **ngày** có cấu trúc tuần. Nhưng các lựa chọn khác có thể là:

- Dữ liệu theo **giờ** và lặp theo giờ trong ngày: `s=24` nếu ngày luôn 24 giờ theo giả định phù hợp.
- Dữ liệu theo **tháng** có chu kỳ năm: `s=12`.
- Dữ liệu theo **quý** có chu kỳ năm: `s=4`.
- Dữ liệu theo **tuần** có chu kỳ năm: có thể xem xấp xỉ `s=52` nhưng phải xử lý năm có **53 tuần**, lịch lễ và lịch kinh doanh.

Không chọn `s=7` chỉ vì nhìn thấy bảy ngày dữ liệu; phải có **lý do nghiệp vụ**, lịch sử đủ dài, autocorrelation/seasonal plots hoặc validation chứng minh chu kỳ có ích.

## 7. Khái niệm moving average forecast

Một **simple moving average** độ dài `k` tại origin T lấy trung bình **k ngày quan sát cuối cùng**:

\[
\boxed{
\mathrm{MA}_k(T)=\frac1k\sum_{j=0}^{k-1}y_{T-j}.
}
\]

Trong bài, khi phải dự báo **cùng lúc cả H=7 ngày**, một baseline đơn giản là **flat-level moving-average forecast**:

\[
\boxed{
\widehat y_{T+h\mid T}^{\mathrm{MA}_k}
=\mathrm{MA}_k(T),\quad h=1,\ldots,7.
}
\]

Tức tính **một con số tại origin**, áp cho cả bảy ngày tương lai. Đây là một định nghĩa baseline cố ý đơn giản, khác với chiến lược **recursive moving average** đưa các dự báo vừa tạo vào cửa sổ cho bước xa hơn. Nếu đổi sang recursive, phải đặt tên và đánh giá **cùng điều kiện** vì kết quả sẽ khác.

### 7.1. Moving average 3 ngày tại 22/11

Ba actual cuối W3: thứ Sáu **20**, thứ Bảy **26**, Chủ nhật **24**.

\[
\mathrm{MA}_3(22/11)
=\frac{20+26+24}{3}
=\frac{70}{3}
\approx\boxed{23{,}3333\text{ đơn/ngày}}.
\]

Dự báo mỗi ngày W4 = **70/3** đơn. Tổng bảy ngày dự báo:

\[
7\times\frac{70}{3}
=\frac{490}{3}
\approx\boxed{163{,}3333\text{ đơn}}.
\]

Dự báo có số thập phân là **kỳ vọng/ước lượng mức**; không làm tròn trước khi tính MAE vì sẽ làm đổi kết quả đánh giá. Nếu vận hành phải phân ca theo số nguyên, cần thêm **quy tắc phân bổ/làm tròn và chi phí sai lệch** ở lớp quyết định, không sửa ngầm forecast gốc.

### 7.2. Moving average 7 ngày tại 22/11

Bảy ngày W3 chứa **130 đơn**:

\[
\mathrm{MA}_7(22/11)
=\frac{130}{7}
\approx\boxed{18{,}5714\text{ đơn/ngày}}.
\]

Dự báo cả bảy ngày W4 bằng cùng một mức **130/7** đơn/ngày, tổng dự báo tuần:

\[
7\times\frac{130}{7}
=\boxed{130\text{ đơn}}.
\]

**Điểm đáng chú ý:** seasonal naive và MA7 có **cùng tổng forecast tuần 130**, vì cả hai sử dụng cùng W3 có 130 đơn; nhưng chúng **phân bố theo ngày hoàn toàn khác nhau**. Vì thế không đủ chỉ đánh giá sai số tổng tuần khi mục đích là bố trí nhân sự **từng ngày**.

### 7.3. Moving average là cửa sổ trung bình, không phải ARIMA MA(q)

Tên “moving average” đôi khi còn chỉ thành phần **MA(q)** trong các mô hình ARMA/ARIMA, là cấu trúc từ **nhiễu dự báo trễ**, không đơn giản là trung bình số học k điểm quan sát cuối. Trong bài, `MA_k` luôn là **simple moving average forecast** theo các y quan sát, không phải ước lượng MA(q) của mô hình thống kê.

## 8. Fixed-origin multi-step khác rolling one-step

Điểm dễ sai nhất khi so ba baseline là **không bắt các phương pháp dự báo cùng thời điểm**.

**Fixed-origin seven-day forecast:** cuối 22/11, tạo đủ dự báo 23–29/11; sau đó đóng băng, **không cập nhật** khi bước sang 24/11, 25/11...

**Walk-forward one-step forecast:** mỗi tối sau khi actual hôm đó đã chốt, cập nhật history để dự báo **chỉ ngày mai**. Baseline naive ngày 24/11 khi đó có thể dùng actual **23/11 =13**, khác dự báo ngày 24/11 bằng **24** tạo trước cuối 22/11.

Hai thiết kế phục vụ quyết định khác nhau:

| Thiết kế | Tại thời điểm phát forecast | Mỗi ngày trong W4 dùng actual W4 trước đó? | Phù hợp |
| --- | --- | --- | --- |
| **Fixed-origin H=7** | Một lần cuối 22/11 | **Không** | Lập lịch cả tuần trước |
| **Walk-forward H=1** | Hàng ngày sau khi actual mới chốt | **Có, nhưng chỉ actual đã biết** | Điều chỉnh ca ngày kế tiếp |

**Không công bằng** nếu đánh giá naive dưới walk-forward H=1 mà seasonal naive và MA7 phải dự báo fixed-origin H=7, hoặc ngược lại. Trong bài toàn bộ bảng điểm chính dùng **fixed-origin H=7**.

### 8.1. Teacher forcing và actual tương lai

Trong một notebook offline, actual 23–29/11 đã nằm trong DataFrame. Việc viết code lấy actual 23/11 để dự báo 24/11 có thể hợp lệ **nếu câu hỏi là một-step forecast được phát sau ngày 23/11**; nhưng không hợp lệ nếu báo cáo là **dự báo cả tuần được chốt tối 22/11**. Tính hợp lệ phụ thuộc **forecast contract**, không chỉ vào việc DataFrame có dữ liệu.

## 9. Validation W3: tất cả dự báo tạo cuối 15/11

Khi kết thúc W2 ngày **15/11**, history có W1 và W2. Quan sát cuối cùng là **23 đơn**; W2 có tổng **123 đơn**, MA7=**123/7≈17,5714**. Ba ngày cuối W2 là **19,25,23**, MA3=**67/3≈22,3333**.

| Ngày W3 | Actual W3 | Naive từ 15/11 | Seasonal naive (W2) | Flat MA3 | Flat MA7 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **16/11 T2** | 12 | 23 | 11 | 22,3333 | 17,5714 |
| **17/11 T3** | 14 | 23 | 13 | 22,3333 | 17,5714 |
| **18/11 T4** | 16 | 23 | 15 | 22,3333 | 17,5714 |
| **19/11 T5** | 18 | 23 | 17 | 22,3333 | 17,5714 |
| **20/11 T6** | 20 | 23 | 19 | 22,3333 | 17,5714 |
| **21/11 T7** | 26 | 23 | 25 | 22,3333 | 17,5714 |
| **22/11 CN** | 24 | 23 | 23 | 22,3333 | 17,5714 |

**Đây là validation**, không phải test. Nó được dùng để so chiến lược và quyết định có nên chọn `k=3` hay `k=7` trong baseline MA. Tại origin 15/11, **không** được dùng W3 để tính MA của chính W3.

### 9.1. Vì sao seasonal naive chỉ lệch một đơn mỗi ngày?

Trong dữ liệu giả định, `y_{\text{W3, thứ}}=y_{\text{W2, cùng thứ}}+1`. Seasonal naive dùng W2 làm dự báo W3, nên:

\[
e_t=y_t-\widehat y_t=\boxed{+1\text{ đơn}}
\]

ở cả bảy ngày. Đây là kết quả do **quy luật synthetic**, không chứng minh mọi doanh nghiệp có weekly pattern tăng đều một đơn.

## 10. Final test W4: tất cả dự báo tạo cuối 22/11

Để đối chiếu phương pháp, trình bày bảng forecast W4 phát từ cùng origin, sau đó mới mở actual W4 để chấm:

| Ngày W4 | Actual W4 (đánh giá sau kỳ) | Naive | Seasonal naive | Flat MA3 | Flat MA7 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **23/11 T2** | **13** | **24** | **12** | **23,3333** | **18,5714** |
| **24/11 T3** | **15** | **24** | **14** | **23,3333** | **18,5714** |
| **25/11 T4** | **17** | **24** | **16** | **23,3333** | **18,5714** |
| **26/11 T5** | **19** | **24** | **18** | **23,3333** | **18,5714** |
| **27/11 T6** | **21** | **24** | **20** | **23,3333** | **18,5714** |
| **28/11 T7** | **27** | **24** | **26** | **23,3333** | **18,5714** |
| **29/11 CN** | **25** | **24** | **24** | **23,3333** | **18,5714** |

Các cột MA chỉ được **làm tròn bốn chữ số ở phần nhìn**. Khi chấm MAE/RMSE, dùng chính xác `70/3` hoặc `130/7`, không lấy 23,3333 hay 18,5714 như số đã làm tròn.

### 10.1. Lỗi nhìn trước kết quả cuối kỳ

Nếu thấy W4 có 27 đơn thứ Bảy rồi “điều chỉnh” MA window cho hợp với W4, kết quả không còn là **out-of-sample test**. Có thể báo một thử nghiệm mô tả sau kỳ, nhưng phải có **validation mới** và **test mới** cho việc chọn window đó. Nên khóa baseline/hyperparameter trước khi tạo bảng test hoặc giữ mã và timestamp của forecast phát thực sự.

## 11. Sai số dự báo: thống nhất dấu và đơn vị

Đặt:

\[
e_t=y_t-\widehat y_t.
\]

- **`e_t>0`:** thực tế cao hơn dự báo ⇒ **underforecast**, có nguy cơ thiếu nhân sự nếu dùng dự báo trực tiếp.
- **`e_t<0`:** thực tế thấp hơn dự báo ⇒ **overforecast**, có nguy cơ dư năng lực nếu chuẩn bị quá nhiều.
- **`e_t=0`:** đúng chính xác ở một ngày, **không** bảo đảm tổng kỳ hay các ngày khác đúng.

Trên W4, naive luôn dự báo 24 đơn, nên sai số lần lượt:

\[
[-11,-9,-7,-5,-3,3,1].
\]

Seasonal naive sai số:

\[
[1,1,1,1,1,1,1].
\]

MA7 cố định dự báo `130/7` mỗi ngày:

\[
\left[
-\frac{39}{7},-\frac{25}{7},-\frac{11}{7},
\frac{3}{7},\frac{17}{7},\frac{59}{7},\frac{45}{7}
\right].
\]

Chú ý tổng signed errors MA7 = `(-39-25-11+3+17+59+45)/7=49/7=7` đơn, nhưng tổng absolute errors lớn hơn đáng kể do các ngày **dự báo thiếu và thừa bù trừ**.

## 12. MAE, RMSE, bias và WAPE

Với `n` ngày đánh giá cùng phạm vi, dùng:

**Mean absolute error (MAE):**

\[
\boxed{\mathrm{MAE}
=\frac1n\sum_{t=1}^{n}|y_t-\widehat y_t|.}
\]

Đơn vị **đơn/ngày được đánh giá** trong bài; thước đo trực quan cho độ lệch tuyệt đối.

**Root mean squared error (RMSE):**

\[
\boxed{\mathrm{RMSE}
=\sqrt{\frac1n\sum_{t=1}^{n}(y_t-\widehat y_t)^2}.}
\]

Cùng đơn vị **đơn**, nhưng phạt các sai số lớn mạnh hơn do bình phương; hữu ích khi ngày thiếu lớn gây chi phí đáng kể.

**Signed mean error/bias:**

\[
\boxed{\mathrm{Bias}
=\frac1n\sum_{t=1}^{n}(y_t-\widehat y_t).}
\]

Bias dương = dự báo thiếu trung bình; bias âm = dự báo dư trung bình. **Bias gần 0 không có nghĩa MAE thấp** vì sai số trái dấu triệt tiêu.

**Weighted absolute percentage error (WAPE):**

\[
\boxed{\mathrm{WAPE}
=\frac{\sum_{t=1}^{n}|y_t-\widehat y_t|}
{\sum_{t=1}^{n}|y_t|}\times100\%.}
\]

Với target `y_t\ge0` (số đơn) có tổng actual dương, WAPE là sai số tuyệt đối tổng chia tổng đơn actual. Nó không phải trung bình `|\mathrm{error}/y_t|` từng ngày. Nếu toàn bộ actual đều 0, mẫu số WAPE bằng 0 ⇒ **không xác định**, phải dùng metric khác.

### 12.1. Vì sao không mặc định dùng MAPE?

MAPE lấy trung bình `|e_t/y_t|` nên **không xác định tại `y_t=0`** và có thể rất lớn khi actual gần 0. Với các gói dịch vụ hiếm giao dịch, số đơn nhiều ngày bằng 0, MAPE không phải baseline metric tốt. WAPE tránh chia từng ngày cho 0 nhưng vẫn không hợp lệ nếu **tổng actual trong mẫu số bằng 0**. Có thể cân nhắc MAE, RMSE, MAE scale theo lịch sử (MASE) hoặc metric riêng cho intermittent demand, cùng điều kiện rõ.

## 13. Chấm điểm bốn baseline trên W4

Tổng actual W4 là **137 đơn**. Từ bảng forecast ở mục 10:

| Phương pháp | Tổng absolute errors trong 7 ngày | MAE (đơn) | RMSE (đơn) | Bias (đơn) | WAPE |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Naive** | **39** | **5,5714** | **6,4918** | **−4,4286** | **28,47%** |
| **Seasonal naive** | **7** | **1,0000** | **1,0000** | **+1,0000** | **5,11%** |
| **Flat MA3** | **37** | **5,2857** | **6,0566** | **−3,7619** | **27,01%** |
| **Flat MA7** | **199/7≈28,4286** | **4,0612** | **4,8508** | **+1,0000** | **20,75%** |

Đây là các điểm của **một tuần test synthetic gồm bảy ngày**, không phải kết quả production, CI hoặc bằng chứng thắng ổn định qua mùa vụ.

### 13.1. Tái tính MAE naive

Sai số tuyệt đối naive:

\[
11+9+7+5+3+3+1=\boxed{39}.
\]

\[
\mathrm{MAE}_{naive}=39/7
\approx\boxed{5{,}5714\text{ đơn}}.
\]

Squared errors:

\[
11^2+9^2+7^2+5^2+3^2+3^2+1^2
=\boxed{295}.
\]

\[
\mathrm{RMSE}_{naive}
=\sqrt{295/7}\approx\boxed{6{,}4918}.
\]

### 13.2. Tái tính MAE seasonal naive

Mỗi ngày thực tế cao hơn dự báo một đơn:

\[
\mathrm{MAE}_{SNaive}
=7(1)/7=\boxed{1}.
\]

\[
\mathrm{RMSE}_{SNaive}
=\sqrt{7(1^2)/7}=\boxed{1}.
\]

\[
\mathrm{Bias}_{SNaive}=\boxed{+1},
\quad
\mathrm{WAPE}_{SNaive}=7/137
\approx\boxed{5{,}11\%}.
\]

### 13.3. Tái tính MAE MA3

Vì dự báo MA3 là `70/3`, absolute errors theo đơn vị `1/3` là:

\[
[31,25,19,13,7,11,5]/3.
\]

Do đó tổng absolute errors:

\[
\frac{31+25+19+13+7+11+5}{3}
=\frac{111}{3}
=\boxed{37}.
\]

\[
\mathrm{MAE}_{MA3}
=37/7\approx\boxed{5{,}2857},
\]

\[
\mathrm{RMSE}_{MA3}
=\sqrt{2311/63}
\approx\boxed{6{,}0566}.
\]

### 13.4. Tái tính MAE MA7

Vì forecast mỗi ngày bằng `130/7`, tổng absolute errors:

\[
\frac{39+25+11+3+17+59+45}{7}
=\frac{199}{7}\approx\boxed{28{,}4286}.
\]

\[
\mathrm{MAE}_{MA7}
=\frac{199}{49}
\approx\boxed{4{,}0612}.
\]

\[
\mathrm{RMSE}_{MA7}
=\sqrt{8071/343}
\approx\boxed{4{,}8508}.
\]

\[
\mathrm{WAPE}_{MA7}
=\frac{199/7}{137}\times100\%
=\frac{199}{959}\times100\%
\approx\boxed{20{,}75\%}.
\]

**Kết luận có điều kiện:** trên bộ synthetic và forecast contract cố định **H=7**, seasonal naive có **MAE thấp nhất (1 đơn)**, thấp hơn MA7 (≈4,06), MA3 (≈5,29) và naive (≈5,57). Điều này chỉ chứng minh nó là **điểm chuẩn mạnh trên đoạn lịch sử giả định này**.

## 14. Chọn baseline trên validation, không chọn từ test

Ở origin **15/11**, validation W3 có quy luật tăng một đơn so W2, giống W4 so W3. Do đó các sai số absolute và MAE của bốn baseline trên W3 **trùng giá trị** của W4 trong bộ dữ liệu:

| Phương pháp | MAE trên validation W3 | Vị trí theo MAE |
| --- | ---: | --- |
| **Seasonal naive** | **1,0000** | **1** |
| **MA7** | **4,0612** | **2** |
| **MA3** | **5,2857** | **3** |
| **Naive** | **5,5714** | **4** |

Vì mục tiêu là **số đơn theo từng ngày cho ca trực** và chi phí sai lệch ban đầu được giả định đối xứng, chọn **seasonal naive** dựa trên **validation MAE**, sau đó **khóa lựa chọn** trước khi đánh giá W4.

Điều này không có nghĩa nên chọn `s=7` bằng cách chạy thử 1.000 chu kỳ trên cùng một validation week rồi tuyên bố chắc chắn. Với chỉ bảy ngày validation, ranking có thể nhạy với một ngày nghỉ hay chiến dịch; trong thực tế cần **nhiều origins, đủ mùa vụ và cả data regimes**.

### 14.1. Nếu business objective khác, thứ hạng cũng có thể khác

MAE gán trọng số **mỗi ngày bằng nhau**. Nếu thiếu nhân sự vào **thứ Bảy** đắt gấp bốn lần một ngày thường, có thể cần **weighted MAE theo ngày và directional cost**. Nếu một model dự báo tổng tuần đúng nhưng phân bố sai theo thứ, nó có thể chấp nhận được cho **ngân sách tuần**, nhưng kém cho **điều phối ca hàng ngày**.

Định nghĩa primary loss **trước khi xem test**, rồi mới chọn baseline. Không nên báo một mô hình thắng theo MAE, mô hình khác thắng theo RMSE rồi tùy ý chọn metric hợp với câu chuyện.

## 15. Tổng tuần đúng không có nghĩa dự báo đúng từng ngày

Từ origin 22/11:

| Phương pháp | Tổng dự báo W4 | Actual W4 | Sai số tổng `actual−forecast` |
| --- | ---: | ---: | ---: |
| Naive | **168** | 137 | **−31** |
| Seasonal naive | **130** | 137 | **+7** |
| MA3 | **490/3≈163,3333** | 137 | **−79/3≈−26,3333** |
| MA7 | **130** | 137 | **+7** |

**Seasonal naive và MA7 có cùng sai số tổng tuần +7** vì chúng có cùng forecast total 130. Nhưng:

\[
\mathrm{MAE}_{SNaive}=1,
\qquad
\mathrm{MAE}_{MA7}\approx4{,}0612.
\]

Nếu chỉ đánh giá metric **|tổng tuần thực−tổng tuần dự báo|**, hai mô hình hòa nhau, mặc dù MA7 dự báo thứ Bảy W4 **18,57** trong khi thực tế là **27**, còn seasonal naive dự báo **26**.

**Quy tắc:** lựa chọn mức đánh giá phải phản ánh quyết định:

- **Ca trực theo ngày** ⇒ chấm lỗi mỗi ngày (có thể trọng số cuối tuần).
- **Tổng lượng nguyên liệu cho cả tuần** ⇒ chấm tổng kỳ, thêm kiểm tra service level.
- **Cả ngày và tuần** ⇒ báo cả hai hoặc dùng loss đa mục tiêu đã chốt.

Khi so forecast ở nhiều mức, có thể cần **forecast reconciliation**, không được đơn giản cộng những dự báo độc lập từ các mô hình không nhất quán.

## 16. Điều gì làm seasonal naive mạnh trong bộ dữ liệu này?

Chuỗi synthetic có hai đặc điểm:

1. **Mức mùa vụ theo thứ rất rõ:** thứ Hai thấp, thứ Bảy cao.
2. **Thay đổi mức theo tuần chậm và đều:** mỗi thứ tăng một đơn từ tuần trước.

Naive **không nhận ra thứ**, nên cố dùng 24 đơn Chủ nhật để dự báo cả thứ Hai; MA7 gạt bỏ thứ trong tuần, chỉ còn mức trung bình **130/7**. Seasonal naive giữ lại hình dạng tuần và chỉ chậm một đơn theo mức tăng.

Nếu gặp chuỗi **không có mùa vụ** nhưng mức biến đổi từ từ, MA hoặc naive có thể thắng. Nếu thứ trong tuần thay đổi vì lịch lễ, sự cố sản phẩm hay thay đổi kênh bán, lặp nguyên tuần trước có thể thất bại. **Không có baseline nào tốt nhất cho mọi chuỗi**; chính việc kiểm chứng ngoài mẫu quyết định.

### 16.1. Hiệu ứng drift chưa được mô hình hóa

Trong bảng W1–W4, seasonal naive dự báo thấp **đều một đơn**, nghĩa là có **bias dương** +1. Một baseline có thêm thành phần drift theo cùng thứ có thể cải thiện trên chuỗi được xây sẵn như vậy. Tuy nhiên đó là **phương pháp mở rộng**, không còn seasonal naive thuần; cần đưa vào danh sách candidate từ trước và đánh giá validation/test một cách đúng quy trình. Không thêm drift dựa trên việc đã nhìn thấy W4.

## 17. Độ dài MA: k ngắn và k dài đánh đổi điều gì?

Với MA3, trung bình phản ứng nhanh với một vài ngày mới nhất, nhưng dễ bị ảnh hưởng bởi điểm cao bất thường và phụ thuộc vào **thứ trong tuần ngay trước origin**. Tại origin Chủ nhật, MA3 lấy **thứ Sáu–Bảy–Chủ nhật** có mức cao nên cho forecast **23,33** cho cả đầu tuần.

MA7 làm mượt đủ một chu kỳ thứ trong tuần; trung bình **18,57** thấp hơn, nên giảm lỗi dự báo vào đầu tuần, nhưng vẫn dự báo thấp cho **thứ Bảy**. Khi mùa vụ là yếu tố cốt lõi, **không thể kỳ vọng chọn k đúng sẽ tự tái tạo hình dạng thứ trong tuần** nếu flat MA không có weekday terms.

Độ dài window cần cân bằng:

- **k nhỏ:** phản ứng nhanh với level shift, nhiều nhiễu, dễ nhạy outlier.
- **k lớn:** ổn định hơn, nhưng phản ứng chậm với thay đổi xu hướng hoặc chính sách.
- **k khớp mùa vụ:** có thể làm mức trung bình ít bị lệch do tổ hợp thứ, nhưng bản thân forecast vẫn **phẳng**.

### 17.1. Chọn k bằng validation chứ không đoán sau test

Trong bài, so k=3 và k=7 đã **được định nghĩa trước**. Validation W3 cho MA7 MAE≈4,06 thấp hơn MA3≈5,29, nhưng cả hai thua seasonal naive. Trong triển khai thật, chỉ xem k=3 và k=7 là **một baseline grid nhỏ**, không cần thử hàng trăm k trên một tuần dữ liệu.

### 17.2. Cửa sổ theo hàng và cửa sổ theo thời gian

`rolling(7)` trên bảng **một hàng/ngày đầy đủ** có nghĩa bảy ngày. Nếu bảng thiếu ngày 17/11 và không được reindex, bảy hàng cuối có thể trải qua tám ngày; đó là lỗi. Cần tạo calendar spine, đánh dấu ngày thiếu, rồi mới tính MA strict. Với chuỗi event-level bất quy tắc, `rolling("7D")` đo khoảng 7 ngày theo timestamp, **không tương đương** lấy bảy event cuối.

## 18. Chọn chu kỳ mùa vụ s không được dựa trên một tuần duy nhất

Các dấu hiệu chọn s có thể đến từ:

- **Lịch nghiệp vụ:** dịch vụ hoạt động bảy ngày, khách đặt lịch vào cuối tuần, giao hàng theo đợt.
- **Biểu đồ theo thứ/tháng:** một số thứ có đặc tính lặp nhiều tuần.
- **Autocorrelation theo lag:** tương quan cao ở lag 7/14 ngày có thể gợi ý tuần, nhưng không tự chứng minh causal seasonality.
- **Validation qua nhiều origins:** seasonal naive s=7 có cải thiện ổn định so naive/MA hay không?
- **Regime change:** mùa mưa, kỳ nghỉ, sản phẩm mới có thể làm chu kỳ thay đổi.

Một chuỗi có thể có **nhiều mùa vụ** (giờ trong ngày, thứ trong tuần, tháng trong năm). Một seasonal naive chỉ xử lý **một chu kỳ lặp** tại một thời điểm; muốn dự báo nhiều chu kỳ, có thể cần baseline đặc thù, mô hình phức tạp hơn hoặc feature lịch có thiết kế.

### 18.1. Lịch lễ và ngày nghỉ

“Cùng thứ tuần trước” chưa chắc là ngày tương đương khi thứ Hai tuần này là **ngày lễ**, tuần trước không phải. Có thể xây **holiday-adjusted baseline** hoặc chọn ngày đối chiếu tương đồng, nhưng cần định nghĩa **trước khi nhìn test** và đủ lịch sử. Không diễn giải mọi sai số seasonal naive quanh lễ như bằng chứng chu kỳ tuần vô ích.

### 18.2. Số ngày trong tháng và mùa vụ năm

Monthly seasonal naive `s=12` lấy cùng tháng năm trước, nhưng số ngày mỗi tháng khác nhau. Nếu đo **tổng đơn tháng**, biến động 28/30/31 ngày có thể gây khác biệt ngay cả khi đơn/ngày không đổi. Có thể so **rate trên ngày hoạt động** rồi nhân số ngày mục tiêu, hoặc mô hình hóa exposure calendar rõ ràng. Đừng âm thầm quy tháng nào cũng 30 ngày.

## 19. Rolling-origin backtest: tốt hơn một origin duy nhất

Một **rolling-origin evaluation** mô phỏng việc dự báo liên tiếp trong lịch sử:

1. Chọn một tập origin `T_1,T_2,\ldots` theo lịch quyết định thực, ví dụ mỗi Chủ nhật đã chốt.
2. Tại mỗi origin, chỉ cung cấp actual **tới thời điểm đó** cho cả ba baseline.
3. Phát dự báo cho cùng horizon `H=7` và cùng target grain.
4. Đợi actual của bảy ngày tương lai hoàn tất, rồi mới tính lỗi.
5. Tổng hợp metric qua origins và theo **weekday/horizon**, tránh để một tuần may mắn quyết định toàn bộ.
6. Chọn baseline/hyperparameter bằng **rolling validation origins**, giữ một giai đoạn test cuối **không tham gia chọn**.

Trong dataset 28 ngày, mới có hai origins dùng để minh họa rõ `T=15/11` (validation W3) và `T=22/11` (final test W4). Hai điểm **không đủ** để chứng minh seasonal naive sẽ thắng lâu dài.

### 19.1. Expanding vs sliding history

- **Expanding window:** origin mới dùng toàn bộ lịch sử từ điểm bắt đầu; naive và seasonal naive thực tế vẫn chỉ cần phần gần nhất, nhưng mô hình phức tạp có thể huấn luyện lại trên toàn lịch sử.
- **Sliding window:** chỉ dùng một số ngày gần nhất để phản ánh regime mới, bỏ thông tin quá cũ.

Các baseline trong bài đều dùng **trailing observations tại origin**; việc cắt toàn lịch sử thành sliding hay expanding không đổi forecast miễn là vẫn còn đủ `s=7` và `k=7` ngày. Với mô hình cần ước lượng tham số từ lịch sử dài, lựa chọn này có thể ảnh hưởng mạnh.

### 19.2. Overlap của các forecast targets

Nếu origin **hằng ngày** và mỗi origin dự báo H=7, cùng actual ngày 29/11 có thể xuất hiện trong **bảy forecast khác nhau**, mỗi forecast ở horizon h khác nhau. Không coi các dòng forecast/actual này là các quan sát độc lập để lập CI thông thường. Có thể báo lỗi theo origin/horizon và sử dụng time-series-aware uncertainty (block bootstrap, HAC khi phù hợp) nếu cần suy luận.

## 20. So sánh công bằng: cùng mẫu đánh giá và thông tin có sẵn

Điều kiện tối thiểu khi so các baseline:

| Yếu tố | Cần giống nhau hoặc được giải thích |
| --- | --- |
| **Target** | Đều là số đơn hoàn tất theo ngày |
| **Forecast origin** | Cùng cuối ngày 15/11 hoặc 22/11 |
| **Horizon** | Cùng 7 ngày tiếp theo, không trộn H=1 với H=7 |
| **Test dates** | Cùng một tập ngày actual đã complete |
| **History policy** | Không dùng thực tế tương lai hoặc backfill ngoài as-of |
| **Missing policy** | Naive/seasonal/MA đều được kiểm tra chất lượng dữ liệu phù hợp |
| **Units** | Đơn, không tự đổi thành tiền hoặc đơn/giờ |
| **Loss definition** | MAE, RMSE, WAPE, bias trên cùng sample |
| **Rounding** | Không làm tròn forecast một model trước khi chấm, model khác không |
| **Segments** | So cùng vùng/plan hoặc chuẩn hóa trọng số khi aggregate |

### 20.1. Tránh survivorship bias trong ngày đánh giá

Nếu baseline X không phát được forecast vào ngày khó vì dữ liệu tuần trước thiếu, còn baseline Y vẫn có forecast, không được chỉ chấm X trên các ngày dễ còn Y trên toàn bộ ngày. Có thể:

- Báo **forecast coverage** của từng baseline.
- Chấm trên **giao của các ngày có target và prediction hợp lệ** khi so trực tiếp.
- Báo riêng rủi ro model không phát forecast và một **fallback rule** đã chốt.

Hệ thống thật cần quyết định xem **khả năng có forecast** là một phần của chất lượng vận hành hay không; đừng loại trừ nó khỏi đánh giá mà không nói.

## 21. Ngày thiếu, số 0 thật và coverage trong forecasting

Bộ W1–W4 có đủ **28/28 ngày**, nên ba baseline đều được tính dễ dàng. Trong dữ liệu sản xuất, tối thiểu phải tách:

| Tình huống | Ý nghĩa | Xử lý |
| --- | --- | --- |
| `orders=0`, ngày đã được kiểm toán đầy đủ | Không có đơn hoàn tất thật | Giữ **0**; naive có thể dự báo 0 |
| Ngày không có record nhưng nguồn chưa chốt | Không biết có bao nhiêu đơn | Giữ **NA/UNKNOWN**, không tự gán 0 |
| Có record partial, nguồn cập nhật muộn | Chỉ nhìn thấy một phần đơn | `source_complete=FALSE`, chưa dùng làm actual final |
| Đơn bị hủy/hoàn tiền sau kỳ | Có chính sách restatement | Dùng đúng version của target |
| Timestamp bị lệch timezone | Đơn có thể vào sai ngày | Chuẩn hóa event time trước khi bucket |

### 21.1. Thiếu đúng một ngày trong cửa sổ MA7

**Tình huống độc lập:** nếu dữ liệu ngày **20/11** không đủ, MA7 tại cuối **22/11** dùng cửa sổ 16–22/11 sẽ thiếu một điểm:

\[
[12,14,16,18,\mathrm{NA},26,24].
\]

Với chính sách **MA7 strict** (đủ 7/7 ngày), forecast MA7 tại origin 22/11 phải là **NA**, không lấy tổng sáu ngày chia bảy, và cũng không tự điền 20/11=0. Tương tự, seasonal naive cho **thứ Sáu 27/11** cần actual **thứ Sáu 20/11**, nên forecast riêng ngày đó **không phát được** nếu chưa có fallback hợp lệ.

Baseline naive ở origin 22/11 vẫn có thể dự báo nếu ngày 22/11 **đã hoàn chỉnh**, nhưng đó là **khả năng phát dự báo khác nhau**. Để đánh giá so sánh, phải công bố **forecast coverage** và fallback policy, không chỉ chấm ngày mà mô hình còn forecast.

### 21.2. Ghi rõ fallback trước khi chạy production

Ví dụ một chính sách đã công bố:

1. Nếu seasonal naive đủ lịch sử đúng chu kỳ, dùng seasonal naive.
2. Nếu ngày mùa vụ tương ứng thiếu nhưng MA7 đủ 7/7 ngày, dùng MA7.
3. Nếu cả hai thiếu mà actual cuối còn hợp lệ, dùng naive.
4. Nếu không có nguồn đáng tin, trả **NO_FORECAST** và cảnh báo vận hành.

Đây chỉ là **policy minh họa**, không khẳng định tối ưu; cần validation theo cả **chất lượng sai số và tỷ lệ phát forecast**. Fallback có thể tạo pattern bias riêng vào các ngày pipeline lỗi, vì missingness không chắc ngẫu nhiên.

## 22. Hướng dự báo: một-step, nhiều-step và cập nhật

Ba trường hợp cần phân biệt:

**(A) One-step actual-updated:**

\[
\widehat y_{t\mid t-1}^{naive}=y_{t-1}.
\]

Sau mỗi ngày thực đã chốt, hệ thống phát dự báo hôm sau. Trên W4, dự báo naive cho ngày 24/11 bằng **actual 23/11 =13** nếu biết đúng lúc, chứ không phải 24 như forecast W4 fixed-origin.

**(B) Multi-step fixed-origin:**

\[
\widehat y_{T+h\mid T}^{naive}=y_T
\quad \forall h=1,\ldots,7.
\]

Đây là chế độ **chính** của bài: phát cả tuần một lần, không cập nhật.

**(C) Recursive MA:**

MA ngày h có thể dùng **các forecast trước đó** khi actual tương lai chưa biết. Ví dụ với MA3 và origin T, dự báo `T+1` bằng trung bình `(y_T+y_{T-1}+y_{T-2})/3`, dự báo `T+2` có thể bằng `(\widehat y_{T+1\mid T}+y_T+y_{T-1})/3`. Đây là quy tắc hợp lệ nhưng **khác flat MA3** và cần tên/phép đánh giá riêng.

Không được **lén dùng actual tương lai trong recursive forecast** rồi gọi phương pháp đó “multi-step direct”. Để tái lập một dự báo vận hành, cần lưu origin, method, model version, horizon, features và forecast output của đúng thời điểm phát.

### 22.1. Horizon-specific error

Một baseline có thể rất tốt ở `h=1` nhưng sai lớn ở `h=7`. Cần lưu:

\[
\mathrm{MAE}(h)
=\frac1{N_h}\sum_{o}|y_{o+h}-\widehat y_{o+h\mid o}|
\]

qua nhiều origin o có actual đầy đủ ở h. Không báo duy nhất MAE gộp nhiều h rồi bỏ qua rằng phần thiếu nhân sự ngày cuối tuần chịu lỗi cao hơn.

## 23. Point forecast không tự tạo được prediction interval

Naive, seasonal naive và flat MA trong bài trả về **point forecast**. Chúng **không tự cho khoảng dự báo 80% hoặc 95% đáng tin**. Một đường ±10% tùy ý quanh forecast không phải khoảng dự báo đã hiệu chuẩn.

Một quy trình interval cơ bản có thể là:

1. Thu thập **nhiều rolling-origin residuals** trên các giai đoạn validation quá khứ.
2. Xem phân phối sai số theo **horizon**, ngày trong tuần, mức cầu và chế độ mùa vụ.
3. Tính empirical quantiles hoặc dùng phương pháp dự báo khoảng/conformal **phù hợp chuỗi thời gian và sự phụ thuộc**.
4. Đánh giá **coverage thực** và độ rộng khoảng trên giai đoạn chưa dùng điều chỉnh.
5. Nêu điều kiện thay đổi phân phối/seasonality có thể khiến interval mất hiệu chuẩn.

Với **chỉ bảy ngày validation** trong ví dụ, không đủ bằng chứng để hiệu chuẩn interval bền vững. Không lấy việc residual seasonal naive đều +1 trong chuỗi giả định rồi tuyên bố xác suất 95% số đơn tương lai chỉ sai ±1.

### 23.1. Forecast theo count có thể cần mô hình chuyên biệt

Số đơn thực tế phải không âm và nguyên, còn point forecast MA có thể là **18,5714**. Điều này không sai về ý nghĩa **mức kỳ vọng**, nhưng một interval Gaussian không ràng buộc có thể cho cận âm với sản lượng nhỏ. Nếu nhu cầu gián đoạn/nhiều 0, có thể cần mô hình count/intermittent demand, quantile forecasts hoặc khoảng được giới hạn về nonnegative. Phải chấm chúng **trên baseline cùng kỳ/horizon**, không chỉ giới thiệu thuật toán.

## 24. Chuyển sai số thành chi phí kinh doanh

MAE giúp đọc mức lỗi đơn, nhưng **chi phí thiếu** và **chi phí dư năng lực** có thể khác nhau. Một thước đo minh họa:

\[
\boxed{
L(y,\widehat y)
=c_{\mathrm{under}}\max(y-\widehat y,0)
+c_{\mathrm{over}}\max(\widehat y-y,0).
}
\]

Trong đó:

- `c_{\mathrm{under}}`: chi phí giả định trên mỗi **đơn thực tế vượt dự báo**.
- `c_{\mathrm{over}}`: chi phí giả định trên mỗi **đơn dự báo vượt thực tế**.

**Ví dụ độc lập:** chi phí thiếu 1 đơn tương đương **100.000 VND**, dư 1 đơn tương đương **30.000 VND**. Với actual **27**, forecast **18,5714** đơn:

\[
\mathrm{Under}=27-18{,}5714
\approx8{,}4286\text{ đơn kỳ vọng},
\]
\[
L\approx8{,}4286\times100.000
\approx\boxed{842.860\text{ VND}}.
\]

Đây là **chi phí tuyến tính giả định của sai số dự báo**, không phải bảng lương/chi phí phục vụ đã được đo. Nếu nhân sự cần được xếp theo **ca nguyên** và có giới hạn công suất, quyết định tối ưu có thể cần mô hình staffing/inventory riêng. Đừng làm tròn forecast tùy tiện trước khi phân biệt **forecast accuracy** với **decision cost**.

### 24.1. Chọn loss trước khi chọn model

Nếu mục tiêu là giảm **thiếu hàng ngày cao điểm**, nên xác định cost ratio, service-level target và ràng buộc công suất trước, rồi so cùng test horizon. MAE thấp hơn **không bảo đảm** tổng chi phí kinh doanh thấp hơn nếu các sai số tập trung vào thứ Bảy hoặc mang thiên lệch thiếu dự báo.

## 25. Tổng hợp theo nhóm, tuần và yêu cầu nhất quán

Doanh nghiệp thực thường có nhiều **vùng, nhóm khách, phân loại dịch vụ**. Có thể:

- Dự báo **mỗi nhóm theo ngày**, rồi **cộng** để ra tổng.
- Dự báo trực tiếp **tổng theo ngày**, không bắt buộc bằng tổng forecasts nhóm.
- Dự báo trực tiếp **tổng tuần**, có thể khác tổng bảy point forecasts ngày.

Với metric additive như số đơn, dự báo được gọi là **coherent** khi:

\[
\widehat y_{\mathrm{total},t}
=\sum_g\widehat y_{g,t}
\]

và nếu cần theo tuần:

\[
\widehat Y_{W}
=\sum_{t\in W}\widehat y_t.
\]

**Nếu mỗi mức được ước lượng riêng**, hai đẳng thức có thể không đúng. Khi business yêu cầu một forecast tổng nhất quán cho ngân sách và lịch ca, cần **forecast reconciliation** hoặc chính sách chọn mức nền; không sửa bằng cách tùy ý cộng số liệu sau làm tròn mà không kiểm tra ràng buộc.

### 25.1. Ngày lễ, timezone và lịch tài chính

Tuần của bài chạy **thứ Hai–Chủ nhật tại Việt Nam**, mọi ngày có đủ nguồn. Với hệ thống đa vùng, một thời điểm **23:30 UTC** có thể thuộc ngày hôm sau ở Việt Nam, làm lệch ngày của target nếu nhóm theo UTC trước rồi chỉ gán nhãn giờ HCM sau. Với lịch bán lẻ **4-4-5** hoặc vùng có DST, một seasonal lag “7 ngày” và một tuần tài chính cần được định nghĩa bằng **calendar mapping** phù hợp. Tần suất timestamp không tự quyết định kỳ kinh doanh.

## 26. Python/pandas: dựng chuỗi ngày tự chứa và kiểm tra lịch

Đoạn Python dưới đây **không đọc dữ liệu thực**, tạo đúng bốn tuần ở mục 3 và kiểm tra tổng từng tuần. Những assertions dùng để người học tự đối chiếu; trong lượt soạn tài liệu, các đoạn mã chỉ được cung cấp, **không thực thi**.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
WEEKS = [
    [10, 12, 14, 16, 18, 24, 22],   # 02-08/11/2026
    [11, 13, 15, 17, 19, 25, 23],   # 09-15/11/2026
    [12, 14, 16, 18, 20, 26, 24],   # 16-22/11/2026
    [13, 15, 17, 19, 21, 27, 25],   # 23-29/11/2026
]

dates = pd.date_range(
    "2026-11-02", periods=28, freq="D", tz=TZ
)
values = np.array(
    [v for week in WEEKS for v in week],
    dtype=np.int64
)
daily = pd.DataFrame(
    {
        "orders": values,
        "source_complete": True,
    },
    index=dates
)
daily.index.name = "event_date"

assert len(daily) == 28
assert daily.index.is_unique
assert daily.index.is_monotonic_increasing
assert daily.index[0].weekday() == 0   # Monday
assert daily.index[-1].weekday() == 6  # Sunday
assert daily["source_complete"].all()
assert daily["orders"].notna().all()
assert (daily["orders"] >= 0).all()
assert int(daily["orders"].sum()) == 506

weekly = daily["orders"].resample(
    "W-SUN", label="right", closed="right"
).sum()
assert weekly.astype(int).tolist() == [
    116, 123, 130, 137
]

print("Daily synthetic orders:")
print(daily.to_string())
print("Weekly sums:", weekly.to_dict())
~~~

### 26.1. Vì sao cần index ngày đủ trước khi rolling?

Với bảng event thực, cần **dedup completed orders**, nhóm về một dòng/ngày đúng timezone và **reindex calendar dates**. Trong bài 28/28 ngày complete nên không cần imputation; nếu bỏ sót một ngày, rolling theo bảy hàng có thể vượt bảy ngày lịch. Trong production, kết hợp `source_complete` và watermark để không coi một ngày có bản ghi tạm là hoàn chỉnh.

### 26.2. Không để actual test lọt vào bước chọn phương pháp

`daily` chứa cả W4 vì notebook đang đánh giá offline. Khi forecast, chỉ truyền `history=daily.loc[:origin,"orders"]` vào hàm. **Không** để hàm forecast nhận cả DataFrame tương lai rồi vô ý dùng `tail(7)` trên toàn bộ 28 ngày: điều đó sẽ lấy chính W4 khi muốn dự báo W4.

## 27. Python: ba baseline và hai độ dài MA tại fixed origin

Một hàm forecast chỉ nhận **lịch sử đã được cắt theo origin**. Nó luôn tạo một vector cùng độ dài H; không cần actual tương lai để tính forecast.

~~~python
def make_fixed_origin_forecasts(history, horizon=7, season=7):
    """Forecast values for the next horizon days using history only.

    Here flat MA3/MA7 keep their levels fixed for all future steps.
    Seasonal naive repeats the last season of observed daily values.
    """
    h = pd.Series(history).astype(float)
    if horizon < 1 or season < 1:
        raise ValueError("horizon/season phải là số nguyên dương.")
    if len(h) < max(season, 7):
        raise ValueError("Không đủ lịch sử cho MA7/seasonal naive.")
    if h.iloc[-max(season, 7):].isna().any():
        raise ValueError("Có ngày thiếu trong history window.")

    last_value = float(h.iloc[-1])
    last_season = h.iloc[-season:].to_numpy(dtype=float)
    ma3 = float(h.iloc[-3:].mean())
    ma7 = float(h.iloc[-7:].mean())

    # h.index is a daily timezone-aware DatetimeIndex.
    forecast_dates = pd.date_range(
        start=h.index[-1] + pd.Timedelta(days=1),
        periods=horizon, freq="D"
    )
    f = pd.DataFrame(
        {
            "naive": np.repeat(last_value, horizon),
            "seasonal_naive": np.resize(last_season, horizon),
            "ma3_flat": np.repeat(ma3, horizon),
            "ma7_flat": np.repeat(ma7, horizon),
        },
        index=forecast_dates
    )
    f.index.name = "target_date"
    assert len(f) == horizon
    assert f.notna().all().all()
    return f

origin_val = pd.Timestamp("2026-11-15", tz=TZ)
origin_test = pd.Timestamp("2026-11-22", tz=TZ)

history_val = daily.loc[:origin_val, "orders"]
history_test = daily.loc[:origin_test, "orders"]
assert len(history_val) == 14
assert len(history_test) == 21

val_forecast = make_fixed_origin_forecasts(history_val, horizon=7)
test_forecast = make_fixed_origin_forecasts(history_test, horizon=7)

assert val_forecast["naive"].tolist() == [23.0]*7
assert val_forecast["seasonal_naive"].tolist() == [
    11, 13, 15, 17, 19, 25, 23
]
assert np.allclose(val_forecast["ma3_flat"], 67/3)
assert np.allclose(val_forecast["ma7_flat"], 123/7)

assert test_forecast["naive"].tolist() == [24.0]*7
assert test_forecast["seasonal_naive"].tolist() == [
    12, 14, 16, 18, 20, 26, 24
]
assert np.allclose(test_forecast["ma3_flat"], 70/3)
assert np.allclose(test_forecast["ma7_flat"], 130/7)
assert test_forecast.index[0] == pd.Timestamp(
    "2026-11-23", tz=TZ
)
assert test_forecast.index[-1] == pd.Timestamp(
    "2026-11-29", tz=TZ
)
print("Forecasts locked at 15/11 for W3:")
print(val_forecast.round(4))
print("Forecasts locked at 22/11 for W4:")
print(test_forecast.round(4))
~~~

### 27.1. Vì sao `np.resize` được dùng cho seasonal naive?

`last_season` chứa **bảy actual gần nhất theo thứ tự ngày**. Vì origin là Chủ nhật, dãy bắt đầu thứ Hai và kết thúc Chủ nhật; `np.resize(last_season, horizon)` lặp dãy cũ khi horizon dài hơn bảy ngày. Đây là **lặp seasonal pattern đã quan sát**, không dùng W4 actual làm dự báo cho W5.

Nếu muốn horizon lớn và historical season có ngày lễ/thiếu coverage, phải xác định seasonal calendar và điều kiện completeness cụ thể. `np.resize` chỉ là triển khai đúng cho **một chu kỳ ngày đều với số bước mỗi mùa không đổi** trong bộ giả định.

### 27.2. Không tính MA7 bằng dữ liệu test

`history_test.iloc[-7:]` là ngày **16–22/11**, tổng 130. `daily["orders"].iloc[-7:]` trên toàn dataset là ngày **23–29/11**, tổng **137** — tức đã dùng target test để forecast và có lỗi **leakage**. Luôn cắt theo origin **trước khi** gọi moving average.

## 28. Python: hàm chấm điểm cùng actual và cùng dates

Sử dụng `y-\widehat y` làm signed error. WAPE chỉ tính khi tổng `|actual|` dương; nếu 0, trả `NaN` thay vì giá trị tùy chọn. Dự báo point được giữ số thực để chấm công bằng.

~~~python
import math

def score_one_method(actual, forecast):
    y = np.asarray(actual, dtype=float)
    f = np.asarray(forecast, dtype=float)
    if y.shape != f.shape:
        raise ValueError("Actual/forecast phải cùng số ngày.")
    if len(y) == 0 or not (
        np.isfinite(y).all() and np.isfinite(f).all()
    ):
        raise ValueError("Không chấm khi có NA hoặc giá trị không hữu hạn.")

    error = y - f
    abs_error = np.abs(error)
    denom = float(np.abs(y).sum())
    return {
        "mae": float(abs_error.mean()),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "bias": float(error.mean()),
        "wape": (
            float(abs_error.sum()/denom)
            if denom > 0 else math.nan
        ),
        "sum_actual": float(y.sum()),
        "sum_forecast": float(f.sum()),
        "sum_absolute_error": float(abs_error.sum()),
    }

def score_forecast_frame(actual_series, forecast_frame, split):
    # Reindex actual against exactly the forecast target dates.
    actual = actual_series.reindex(forecast_frame.index)
    if actual.isna().any():
        raise ValueError("Actual chưa chốt hoặc thiếu target date.")
    rows = []
    for name in forecast_frame.columns:
        result = score_one_method(
            actual.to_numpy(),
            forecast_frame[name].to_numpy()
        )
        rows.append({
            "split": split,
            "method": name,
            **result,
        })
    return pd.DataFrame(rows)

val_scores = score_forecast_frame(
    daily["orders"], val_forecast, "validation_W3"
)
t = val_scores.set_index("method")
assert np.isclose(t.loc["naive", "mae"], 39/7)
assert np.isclose(t.loc["seasonal_naive", "mae"], 1)
assert np.isclose(t.loc["ma3_flat", "mae"], 37/7)
assert np.isclose(t.loc["ma7_flat", "mae"], 199/49)
assert np.isclose(t.loc["naive", "rmse"], np.sqrt(295/7))
assert np.isclose(t.loc["ma3_flat", "rmse"], np.sqrt(2311/63))
assert np.isclose(t.loc["ma7_flat", "rmse"], np.sqrt(8071/343))
assert np.isclose(t.loc["naive", "bias"], -31/7)
assert np.isclose(t.loc["seasonal_naive", "bias"], 1)
assert np.isclose(t.loc["ma3_flat", "bias"], -79/21)
assert np.isclose(t.loc["ma7_flat", "bias"], 1)

print("Validation scores:")
print(val_scores.round(4).to_string(index=False))
~~~

### 28.1. Định nghĩa WAPE trong code

`wape` trong code là **tỷ số 0–1**; ví dụ `0,0511` tương ứng **5,11%**, không phải 0,0511%. Khi xuất dashboard, chỉ nhân 100 **một lần** trong định dạng hiển thị. `bias` có dấu với quy ước actual − forecast, khác một số thư viện dùng forecast − actual; tránh so hai con số bias nếu dấu không giống nhau.

### 28.2. Trong production có thể cần join nhiều origins

Forecast table tối thiểu có các khóa: `forecast_origin`, `target_date`, `target_grain`, `model_name/version`, `horizon` và `forecast_value`. Actual table có `target_date`, `target_grain`, `actual_value` và `data_as_of`. Chấm bằng **JOIN theo target keys**, không so hai vector chỉ vì chúng cùng bảy phần tử nhưng ngày đã bị lệch.

## 29. Python: chọn baseline trên validation rồi khóa trước test

Quy tắc chọn mẫu minh họa: **MAE nhỏ nhất trên W3**; nếu hòa, dùng thứ tự cố định được công bố trước. Với dữ liệu này không hòa.

~~~python
candidate_order = [
    "naive", "seasonal_naive", "ma3_flat", "ma7_flat"
]
val_table = (
    val_scores.set_index("method")
    .reindex(candidate_order)
)
best_val_mae = val_table["mae"].min()
selected_model = next(
    name for name in candidate_order
    if np.isclose(val_table.loc[name, "mae"], best_val_mae)
)
assert selected_model == "seasonal_naive"
assert np.isclose(best_val_mae, 1.0)

# Chỉ sau khi chọn trên W3 mới mở W4 để chấm model đã chọn.
locked_forecast_w4 = test_forecast[selected_model]
actual_w4 = daily["orders"].reindex(
    locked_forecast_w4.index
)
locked_result = score_one_method(
    actual_w4.to_numpy(),
    locked_forecast_w4.to_numpy()
)

assert np.isclose(locked_result["mae"], 1.0)
assert np.isclose(locked_result["rmse"], 1.0)
assert np.isclose(locked_result["bias"], 1.0)
assert np.isclose(locked_result["wape"], 7/137)
assert locked_result["sum_actual"] == 137
assert locked_result["sum_forecast"] == 130

print("Selected on validation only:", selected_model)
print("Final held-out W4 metrics:", locked_result)

# Chỉ sau khi khóa selected_model: so các candidate test để học.
# Không dùng bảng này để đổi selected_model hay chỉnh MA window.
test_scores = score_forecast_frame(
    daily["orders"], test_forecast, "test_W4"
)
t_test = test_scores.set_index("method")
assert np.isclose(t_test.loc["naive", "mae"], 39/7)
assert np.isclose(t_test.loc["seasonal_naive", "mae"], 1)
assert np.isclose(t_test.loc["ma3_flat", "mae"], 37/7)
assert np.isclose(t_test.loc["ma7_flat", "mae"], 199/49)
assert np.isclose(t_test.loc["naive", "rmse"], np.sqrt(295/7))
assert np.isclose(t_test.loc["ma3_flat", "rmse"], np.sqrt(2311/63))
assert np.isclose(t_test.loc["ma7_flat", "rmse"], np.sqrt(8071/343))
assert np.isclose(t_test.loc["naive", "bias"], -31/7)
assert np.isclose(t_test.loc["seasonal_naive", "bias"], 1)
assert np.isclose(t_test.loc["ma3_flat", "bias"], -79/21)
assert np.isclose(t_test.loc["ma7_flat", "bias"], 1)
print("Test scores for descriptive comparison:")
print(test_scores.round(4).to_string(index=False))
~~~

### 29.1. Bảng của các model chưa chọn trên test dùng để làm gì?

Trong bài có thể báo performance W4 của cả naive, MA3, MA7 như **phân tích minh họa** về các phương pháp đã định nghĩa trước. Tuy nhiên **quyết định triển khai chính** không được thay đổi từ `selected_model` chỉ vì một model chưa chọn có chỉ số W4 đẹp hơn bất ngờ. Nếu muốn dùng W4 để xây phương pháp mới, W4 đã thành dữ liệu phát triển; cần giai đoạn test mới độc lập.

### 29.2. Một tuần validation quá ít

Dữ liệu W3 có bảy ngày, đủ tính các ví dụ số học nhưng **không đủ** ước lượng độ biến thiên ổn định. Khi triển khai thật, chuẩn bị nhiều origin qua **ngày lễ, mùa cao điểm, tuần bình thường, giai đoạn chiến dịch và thay đổi nguồn**. Báo cả sai số trung bình, phân phối sai số và khả năng phát forecast. Đặc biệt, chỉ có bốn tuần trong bài nên không thể dùng để khẳng định seasonal period theo năm hoặc forecasting interval đã hiệu chuẩn.

## 30. Python: khung rolling-origin backtest

Đoạn dưới là cách mở rộng khi có nhiều tuần đầy đủ: tại mỗi origin Chủ nhật, tạo forecast **từ lịch sử kết thúc ở origin** rồi nối vào actual của **bảy ngày tương lai** chỉ để chấm offline. Tập candidate/horizon/metric được xác định cố định trong quá trình backtest.

~~~python
def backtest_weekly_origins(daily_series, origins):
    all_forecasts = []
    all_scores = []
    for origin in origins:
        hist = daily_series.loc[:origin]
        predicted = make_fixed_origin_forecasts(
            hist, horizon=7, season=7
        )
        actual = daily_series.reindex(predicted.index)
        if actual.isna().any():
            # Không chấm target chưa được quan sát đủ.
            raise ValueError(
                f"Missing future actuals for origin {origin}"
            )
        for method in predicted.columns:
            for target_date, yhat in predicted[method].items():
                all_forecasts.append({
                    "origin": origin,
                    "target_date": target_date,
                    "horizon_day": (target_date - origin).days,
                    "method": method,
                    "forecast": float(yhat),
                    "actual": float(actual.loc[target_date]),
                })
        scored = score_forecast_frame(
            daily_series, predicted, str(origin.date())
        )
        scored["origin"] = origin
        all_scores.append(scored)
    return pd.DataFrame(all_forecasts), pd.concat(
        all_scores, ignore_index=True
    )

origin_list = [
    pd.Timestamp("2026-11-15", tz=TZ),
    pd.Timestamp("2026-11-22", tz=TZ),
]
forecast_log, origin_scores = backtest_weekly_origins(
    daily["orders"], origin_list
)
assert len(forecast_log) == 2*7*4
assert len(origin_scores) == 2*4
assert forecast_log[
    ["origin", "target_date", "method"]
].drop_duplicates().shape[0] == len(forecast_log)
assert (
    forecast_log["horizon_day"]
    .value_counts().sort_index().tolist()
    == [8]*7
)
assert np.allclose(
    origin_scores.loc[
        origin_scores["method"] == "seasonal_naive",
        "mae"
    ],
    1.0
)
print(forecast_log.head(12))
print(origin_scores.round(4))
~~~

### 30.1. Tránh rò rỉ test khi tính backtest nhiều origin

Trong code minh họa, chúng ta có thể chấm cả W3 và W4 vì bài học **giải thích quy trình**. Trong pipeline chọn mô hình thật, không nên dùng performance W4 để thay đổi candidate set hoặc tuning. Chỉ **origin thuộc giai đoạn validation** được tham gia chọn, còn origins cuối kỳ là **holdout** để công bố.

### 30.2. Kết quả theo horizon giúp tìm điểm yếu

`forecast_log` lưu `horizon_day` (1–7), nên có thể nhóm:

~~~python
by_horizon = (
    forecast_log.assign(
        absolute_error=lambda x: (
            x["actual"] - x["forecast"]
        ).abs()
    )
    .groupby(["method", "horizon_day"], as_index=False)
    .agg(
        n_forecasts=("absolute_error", "size"),
        mae=("absolute_error", "mean"),
    )
)
print(by_horizon.round(4).to_string(index=False))
~~~

Một baseline có MAE gộp thấp nhưng lỗi thứ Bảy/horizon 6 cao có thể không phù hợp cho mục tiêu staffing. Với hai origin chỉ có **hai quan sát mỗi method/horizon**, chưa nên suy CI như từ mẫu lớn độc lập.

## 31. Python: một-step rolling để nhìn rõ sự khác biệt

Đây là **bài toán phụ**, không cộng các MAE ở đây vào bảng fixed-origin H=7. Với **forecast đầu ngày t**, chỉ dùng actual tới **t−1**:

~~~python
one_step = pd.DataFrame(index=daily.index)
one_step["naive_h1"] = daily["orders"].shift(1)
one_step["seasonal_naive_h1"] = daily["orders"].shift(7)
one_step["ma7_h1"] = (
    daily["orders"].shift(1)
    .rolling(7, min_periods=7).mean()
)

nov23 = pd.Timestamp("2026-11-23", tz=TZ)
nov24 = pd.Timestamp("2026-11-24", tz=TZ)

assert one_step.loc[nov23, "naive_h1"] == 24
assert one_step.loc[nov24, "naive_h1"] == 13
assert one_step.loc[nov24, "seasonal_naive_h1"] == 14
assert np.isclose(
    one_step.loc[nov23, "ma7_h1"], 130/7
)
assert np.isclose(
    one_step.loc[nov24, "ma7_h1"], 131/7
)

walkforward_actual = daily.loc[
    nov23:pd.Timestamp("2026-11-29", tz=TZ), "orders"
]
walkforward_naive = one_step.loc[
    walkforward_actual.index, "naive_h1"
]
naive_h1_mae = np.mean(
    np.abs(walkforward_actual - walkforward_naive)
)
assert np.isclose(naive_h1_mae, 27/7)
print("Walk-forward naive H=1 MAE:", naive_h1_mae)
~~~

Giải thích ngày 24/11:

- **Fixed-origin H=7 từ 22/11:** naive forecast 24/11 = **24**.
- **One-step H=1 phát sau 23/11:** naive forecast 24/11 = **13** vì biết actual 23/11.

Với bài toán one-step, naive W4 có MAE `27/7≈3,8571` thay vì **39/7≈5,5714** ở fixed-origin H=7. Sự khác biệt **không chứng minh naive được cải thiện chỉ bằng thay code**; người lập ca đã được cho phép cập nhật forecast mỗi ngày, tức **quy trình ra quyết định khác**.

## 32. Python/Matplotlib: biểu đồ actual và forecast W4

Biểu đồ cần giữ **cùng trục số đơn/ngày**, chỉ vẽ dự báo được tạo từ origin **22/11** và actual W4 đã biết sau kỳ. Tránh nối đường forecast không rõ origin khiến người xem tưởng mô hình đã cập nhật mỗi ngày.

~~~python
import matplotlib.pyplot as plt

plot_actual = daily["orders"].reindex(
    test_forecast.index
)
fig, ax = plt.subplots(figsize=(11, 6))
ax.plot(
    test_forecast.index, plot_actual.to_numpy(),
    marker="o", linewidth=2, label="Actual W4"
)
for name in [
    "naive", "seasonal_naive", "ma3_flat", "ma7_flat"
]:
    ax.plot(
        test_forecast.index,
        test_forecast[name].to_numpy(),
        marker=".", label=f"Fixed-origin {name}"
    )
ax.set_title(
    "Dự báo W4 (23–29/11/2026), phát từ cuối 22/11"
)
ax.set_xlabel("Target date — Asia/Ho_Chi_Minh")
ax.set_ylabel("Số đơn hoàn tất/ngày")
ax.legend()
ax.grid(alpha=0.2)
fig.autofmt_xdate()
fig.tight_layout()
plt.show()
~~~

**Diễn giải:** seasonal naive nhấp nhô theo thứ như actual; naive và flat MA là các đường ngang. Không tô “vùng tin cậy 95%” nếu chưa xây và kiểm chứng interval; không cắt trục Y cố ý để khiến một chênh một đơn trông quá lớn.

### 32.1. Vẽ sai số cũng quan trọng như vẽ forecast

Một đồ thị residual `y_t-\widehat y_t` theo thứ trong tuần giúp phát hiện seasonal pattern chưa mô hình hóa, bias và ngày cao điểm. Ví dụ naive dự báo quá nhiều từ thứ Hai–thứ Sáu và dự báo thiếu thứ Bảy. Nếu chỉ trình bày MAE gộp, pattern này bị che. Khi có nhiều tháng, cần phân tích residual theo holiday, origin/horizon, vùng và thay đổi chiến dịch.

## 33. Base R: dựng dữ liệu 28 ngày và các baseline cố định

Đoạn **base R** này không dùng thư viện ngoài. Dữ liệu `Date` đã là ngày lịch theo định nghĩa trong bài; các nguồn timestamp UTC thật phải chuyển timezone **trước** khi cắt ngày.

~~~r
weeks <- list(
  c(10,12,14,16,18,24,22),
  c(11,13,15,17,19,25,23),
  c(12,14,16,18,20,26,24),
  c(13,15,17,19,21,27,25)
)
days <- as.Date("2026-11-02") + 0:27
orders <- unlist(weeks, use.names=FALSE)
daily <- data.frame(
  event_date=days,
  orders=as.numeric(orders),
  source_complete=TRUE
)

stopifnot(
  nrow(daily)==28L,
  !anyDuplicated(daily$event_date),
  all(daily$source_complete),
  all(daily$orders>=0),
  sum(daily$orders)==506,
  identical(
    vapply(weeks, sum, numeric(1)),
    c(116,123,130,137)
  )
)

forecast_fixed <- function(history, horizon=7L, season=7L) {
  if (length(history) < max(season,7L)) {
    stop("Không đủ lịch sử cho chu kỳ và MA7.")
  }
  if (anyNA(tail(history,max(season,7L)))) {
    stop("Cửa sổ lịch sử có ngày thiếu.")
  }
  last_value <- tail(history,1L)
  last_season <- tail(history,season)
  ma3 <- mean(tail(history,3L))
  ma7 <- mean(tail(history,7L))
  data.frame(
    horizon_day=seq_len(horizon),
    naive=rep(last_value,horizon),
    seasonal_naive=rep(
      last_season, length.out=horizon
    ),
    ma3_flat=rep(ma3,horizon),
    ma7_flat=rep(ma7,horizon)
  )
}

val_forecast <- forecast_fixed(daily$orders[1:14])
test_forecast <- forecast_fixed(daily$orders[1:21])
val_actual <- daily$orders[15:21]
test_actual <- daily$orders[22:28]

stopifnot(
  nrow(val_forecast)==7L,
  nrow(test_forecast)==7L,
  all(val_forecast$naive==23),
  all(test_forecast$naive==24),
  identical(
    val_forecast$seasonal_naive,
    c(11,13,15,17,19,25,23)
  ),
  identical(
    test_forecast$seasonal_naive,
    c(12,14,16,18,20,26,24)
  ),
  all(abs(val_forecast$ma3_flat-67/3)<1e-12),
  all(abs(val_forecast$ma7_flat-123/7)<1e-12),
  all(abs(test_forecast$ma3_flat-70/3)<1e-12),
  all(abs(test_forecast$ma7_flat-130/7)<1e-12)
)
print(test_forecast)
~~~

### 33.1. Vấn đề số nguyên và kiểm tra bằng `identical`

R có thể giữ vector ở kiểu **double** hoặc **integer** tùy cách tạo. `identical` phân biệt kiểu nên trong thực hành với dữ liệu từ CSV/database có thể dùng `all.equal` hoặc `isTRUE(all.equal(...))` để đối chiếu giá trị số, nhất là MA có phân số. Trong bộ này `orders` được chuyển numeric, các vector `c(...)` trong assertions cũng là numeric nên `identical` kiểm tra đúng cả giá trị và thứ tự.

## 34. Base R: MAE, RMSE, WAPE, bias và chọn từ validation

~~~r
score_one <- function(actual, predicted) {
  if (length(actual)!=length(predicted) ||
      anyNA(actual) || anyNA(predicted)) {
    stop("Actual và forecast phải cùng số ngày, không NA.")
  }
  e <- actual-predicted
  denom <- sum(abs(actual))
  c(
    mae=mean(abs(e)),
    rmse=sqrt(mean(e^2)),
    bias=mean(e),
    wape=if (denom>0) sum(abs(e))/denom else NA_real_,
    sum_actual=sum(actual),
    sum_forecast=sum(predicted)
  )
}

methods <- c(
  "naive","seasonal_naive","ma3_flat","ma7_flat"
)
score_frame <- function(actual, f) {
  t(vapply(
    methods, function(m) score_one(actual, f[[m]]),
    numeric(6)
  ))
}
validation_scores <- score_frame(val_actual, val_forecast)
test_scores <- score_frame(test_actual, test_forecast)

for (sc in list(validation_scores, test_scores)) {
  stopifnot(
    abs(sc["naive","mae"]-39/7)<1e-12,
    abs(sc["seasonal_naive","mae"]-1)<1e-12,
    abs(sc["ma3_flat","mae"]-37/7)<1e-12,
    abs(sc["ma7_flat","mae"]-199/49)<1e-12,
    abs(sc["naive","rmse"]-sqrt(295/7))<1e-12,
    abs(sc["ma3_flat","rmse"]-sqrt(2311/63))<1e-12,
    abs(sc["ma7_flat","rmse"]-sqrt(8071/343))<1e-12,
    abs(sc["naive","bias"]+31/7)<1e-12,
    abs(sc["seasonal_naive","bias"]-1)<1e-12
  )
}

selected <- rownames(validation_scores)[
  which.min(validation_scores[,"mae"])
]
stopifnot(
  identical(selected,"seasonal_naive"),
  abs(test_scores[selected,"mae"]-1)<1e-12,
  abs(test_scores[selected,"wape"]-7/137)<1e-12
)
print(round(validation_scores,4))
print(round(test_scores,4))
cat("Selected using validation only:",selected,"\n")
~~~

### 34.1. Tính metric bằng R không làm thay đổi thiết kế kiểm chứng

`val_actual` và `test_actual` có thể được nhìn thấy trong notebook vì ta đang **chấm điểm quá khứ**. Điều cấm là để chúng đi vào `forecast_fixed(history)` tại thời điểm forecast origin tương ứng. Việc chọn phương pháp phải từ `validation_scores`, không từ `test_scores`. Khi áp dụng thật, xuất log forecast lúc phát và chỉ join actual sau khi kỳ hoàn tất.

## 35. PostgreSQL: xây cùng bốn baseline trên hai forecast origins

Truy vấn này dùng **CTE `VALUES` tự chứa**, không yêu cầu các bảng nghiệp vụ có thật. Nó mô phỏng hai lần phát dự báo `15/11` và `22/11`, mỗi lần **H=7**, đồng thời tách rõ:

- `past_7_days`: phần **lịch sử tại origin** để tính level naive, MA3, MA7.
- `prior`: đúng ngày **lùi 7 ngày** để tính seasonal naive.
- `actual_future`: chỉ được JOIN **sau khi** các forecast đã định nghĩa, dùng để chấm offline.

~~~sql
WITH daily_orders(event_date, orders, source_complete) AS (
  VALUES
    (DATE '2026-11-02',10::numeric,TRUE),
    (DATE '2026-11-03',12::numeric,TRUE),
    (DATE '2026-11-04',14::numeric,TRUE),
    (DATE '2026-11-05',16::numeric,TRUE),
    (DATE '2026-11-06',18::numeric,TRUE),
    (DATE '2026-11-07',24::numeric,TRUE),
    (DATE '2026-11-08',22::numeric,TRUE),
    (DATE '2026-11-09',11::numeric,TRUE),
    (DATE '2026-11-10',13::numeric,TRUE),
    (DATE '2026-11-11',15::numeric,TRUE),
    (DATE '2026-11-12',17::numeric,TRUE),
    (DATE '2026-11-13',19::numeric,TRUE),
    (DATE '2026-11-14',25::numeric,TRUE),
    (DATE '2026-11-15',23::numeric,TRUE),
    (DATE '2026-11-16',12::numeric,TRUE),
    (DATE '2026-11-17',14::numeric,TRUE),
    (DATE '2026-11-18',16::numeric,TRUE),
    (DATE '2026-11-19',18::numeric,TRUE),
    (DATE '2026-11-20',20::numeric,TRUE),
    (DATE '2026-11-21',26::numeric,TRUE),
    (DATE '2026-11-22',24::numeric,TRUE),
    (DATE '2026-11-23',13::numeric,TRUE),
    (DATE '2026-11-24',15::numeric,TRUE),
    (DATE '2026-11-25',17::numeric,TRUE),
    (DATE '2026-11-26',19::numeric,TRUE),
    (DATE '2026-11-27',21::numeric,TRUE),
    (DATE '2026-11-28',27::numeric,TRUE),
    (DATE '2026-11-29',25::numeric,TRUE)
),
origins(split_name, origin_date) AS (
  VALUES
    ('validation_W3', DATE '2026-11-15'),
    ('test_W4', DATE '2026-11-22')
),
past_7_days AS (
  -- One calendar row per lag 0..6 at each origin.
  SELECT
    o.split_name, o.origin_date,
    h.lag_day,
    o.origin_date-h.lag_day AS historical_date,
    CASE WHEN d.source_complete = TRUE
      THEN d.orders ELSE NULL END AS orders
  FROM origins AS o
  CROSS JOIN LATERAL
    GENERATE_SERIES(0,6) AS h(lag_day)
  LEFT JOIN daily_orders AS d
    ON d.event_date = o.origin_date-h.lag_day
),
origin_levels AS (
  SELECT
    split_name, origin_date,
    MAX(orders) FILTER (
      WHERE lag_day=0
    ) AS naive_level,
    AVG(orders) FILTER (
      WHERE lag_day<=2
    ) AS ma3_level,
    AVG(orders) AS ma7_level,
    COUNT(orders) FILTER (
      WHERE lag_day<=2
    ) AS n_ma3,
    COUNT(orders) AS n_ma7
  FROM past_7_days
  GROUP BY split_name, origin_date
),
future_days AS (
  SELECT
    o.split_name,
    o.origin_date,
    h.step AS horizon_day,
    o.origin_date+h.step AS target_date
  FROM origins AS o
  CROSS JOIN LATERAL GENERATE_SERIES(1,7) AS h(step)
),
forecast_rows AS (
  SELECT
    f.split_name, f.origin_date,
    f.horizon_day, f.target_date,
    m.method_name, m.forecast
  FROM future_days AS f
  JOIN origin_levels AS levels
    ON levels.split_name = f.split_name
   AND levels.origin_date = f.origin_date
  LEFT JOIN daily_orders AS prior
    ON prior.event_date = f.target_date-7
   AND prior.source_complete = TRUE
   AND prior.event_date <= f.origin_date
  CROSS JOIN LATERAL (
    VALUES
      ('naive'::text, levels.naive_level),
      ('seasonal_naive'::text, prior.orders),
      ('ma3_flat'::text,
        CASE WHEN levels.n_ma3=3
          THEN levels.ma3_level ELSE NULL END),
      ('ma7_flat'::text,
        CASE WHEN levels.n_ma7=7
          THEN levels.ma7_level ELSE NULL END)
  ) AS m(method_name, forecast)
),
scored_rows AS (
  SELECT
    f.split_name, f.method_name,
    f.origin_date, f.horizon_day,
    f.target_date, f.forecast,
    CASE WHEN actual.source_complete = TRUE
      THEN actual.orders ELSE NULL END AS actual
  FROM forecast_rows AS f
  LEFT JOIN daily_orders AS actual
    ON actual.event_date = f.target_date
)
SELECT
  split_name,
  method_name,
  COUNT(*) FILTER (
    WHERE actual IS NOT NULL AND forecast IS NOT NULL
  ) AS scored_days,
  CASE WHEN COUNT(*) FILTER (
    WHERE actual IS NOT NULL AND forecast IS NOT NULL
  )=7
    THEN ROUND(AVG(ABS(actual-forecast)),4)
    ELSE NULL END AS mae,
  CASE WHEN COUNT(*) FILTER (
    WHERE actual IS NOT NULL AND forecast IS NOT NULL
  )=7
    THEN ROUND(SQRT(AVG(POWER(actual-forecast,2))),4)
    ELSE NULL END AS rmse,
  CASE WHEN COUNT(*) FILTER (
    WHERE actual IS NOT NULL AND forecast IS NOT NULL
  )=7
    THEN ROUND(AVG(actual-forecast),4)
    ELSE NULL END AS bias,
  CASE WHEN COUNT(*) FILTER (
    WHERE actual IS NOT NULL AND forecast IS NOT NULL
  )=7
    THEN ROUND(
      SUM(ABS(actual-forecast))
      / NULLIF(SUM(ABS(actual)),0),6
    )
    ELSE NULL END AS wape_fraction
FROM scored_rows
GROUP BY split_name, method_name
ORDER BY split_name, method_name;
~~~

### 35.1. Kết quả SQL kỳ vọng

Cho cả **`validation_W3`** và **`test_W4`**, mỗi method được chấm **7 ngày**; nếu không, query để MAE/RMSE/Bias/WAPE **NULL** thay vì coi ít ngày là đủ. Những giá trị kỳ vọng:

| Method | `scored_days` | MAE | RMSE | Bias | WAPE (fraction) |
| --- | ---: | ---: | ---: | ---: | ---: |
| naive | 7 | 5,5714 | 6,4918 | −4,4286 | W3: 39/130; W4: 39/137 |
| seasonal_naive | 7 | 1,0000 | 1,0000 | +1,0000 | W3: 7/130; W4: 7/137 |
| ma3_flat | 7 | 5,2857 | 6,0566 | −3,7619 | W3: 37/130; W4: 37/137 |
| ma7_flat | 7 | 4,0612 | 4,8508 | +1,0000 | W3: (199/7)/130; W4: (199/7)/137 |

**Không** ghi WAPE của validation giống test: tuy absolute errors trong bộ giả định trùng nhau, tổng actual W3 là **130**, W4 là **137**, nên **mẫu số WAPE khác**.

### 35.2. Tại sao tạo calendar lag 0–6 thay vì lấy 7 record gần nhất?

`GENERATE_SERIES(0,6)` tạo đúng bảy vị trí ngày calendar tại origin. `LEFT JOIN daily_orders` giữ lại vị trí ngày thiếu dưới dạng **NULL**, cho phép `COUNT(orders)` cho biết **có đúng 7/7 ngày dữ liệu** hay không. Nếu dùng:

~~~sql
-- KHÔNG đủ để chứng minh bảy ngày lịch:
SELECT orders
FROM daily_orders
WHERE event_date <= DATE '2026-11-22'
ORDER BY event_date DESC
LIMIT 7;
~~~

một ngày lịch bị mất có thể khiến kết quả lấy **bảy dòng trên tám ngày**, MA7 không còn đúng định nghĩa. Trong sản xuất, dùng calendar table, unique date/grain và coverage watermark từ nguồn.

### 35.3. Cần bảo đảm actual test không xuất hiện ở CTE dự báo

`forecast_rows` chỉ sử dụng `past_7_days` có ngày ≤ origin, và `prior.event_date=target_date−7` ≤ origin. CTE `scored_rows` mới nối `actual` của future target. Nếu sửa query để `AVG(orders)` trên tất cả `daily_orders` mà bỏ filter origin, mô hình sẽ nhìn thấy test trước khi forecast, dù query cuối cho ra MAE “rất đẹp”.

## 36. Khi dữ liệu sản xuất nằm ở event-level

Các bảng giả định thường có:

| Bảng | Grain | Các trường quan trọng |
| --- | --- | --- |
| `order_status_events` | Một status event/order | `event_id, order_id, status, event_at, ingested_at` |
| `orders_final` | Một order đã xử lý final tại snapshot | `order_id, completed_at, counted_flag, valid_as_of` |
| `calendar_days` | Một ngày × timezone/business calendar | `event_date, week_end, is_business_day, holiday_code` |
| `source_watermarks` | Một nguồn × kỳ | `source_name, covered_through, is_complete` |
| `forecast_log` | Một origin × target_date × grain × model | `model_name, version, horizon, forecast_value, created_at` |
| `daily_actuals` | Một ngày × grain tại as-of | `orders, actual_complete, data_as_of` |

Để xây target ngày:

1. Xác nhận **một order** đạt trạng thái completed theo policy; không đếm mọi sự kiện `status='completed'` khi hệ thống phát retry/duplicate.
2. Xác định **event time** và timezone; không dùng `ingested_at` làm ngày hoàn tất nếu metric yêu cầu `completed_at`.
3. Tổng hợp một lần về **ngày × vùng/dịch vụ**. Có thể dùng `COUNT(DISTINCT order_id)` sau khi xác nhận source hoàn chỉnh.
4. Dựng calendar spine, giữ verified zero và missing khác nhau.
5. Gắn `actual_complete` tại cutoff, lưu history có thể tái lập theo `as_of`.
6. Chỉ phát forecasts khi history cần cho model đã qua completeness; chốt rõ fallback nếu thiếu.
7. Lưu forecast **ngay lúc phát** trước khi actual target xuất hiện.
8. Khi actual target mature, JOIN theo **origin, horizon, grain, target date**, tính điểm.

### 36.1. Đừng JOIN raw order events với raw staffing events để đếm đơn

Nếu một ngày có 20 orders và ba bản ghi phân ca của mỗi nhân sự, JOIN theo ngày có thể **nhân đơn lên nhiều lần**. Aggregate orders thành một dòng/ngày trước, staffing thành một dòng/ngày hoặc theo grain khác rồi mới JOIN. Một baseline forecast không cứu được **nhãn huấn luyện bị nhân** từ nguồn.

### 36.2. Backfill làm thay đổi lịch sử đánh giá

Một ngày từng được ghi 18 đơn vào tối Chủ nhật, nhưng sau đối soát được sửa thành 20 đơn. Nếu thực tế forecast được phát từ dữ liệu **18**, thì offline backtest dùng lịch sử restated **20** có thể tạo ra forecast mà hệ thống lúc ấy **không thể phát**. Với quyết định nhạy cảm, lưu **as-of snapshots**, metric version và cơ chế restatement để phân biệt “dự báo thực tế đã phát” với “dự báo giả định trên dữ liệu lịch sử được sửa”.

## 37. Bảng QA và đối soát trước khi trình bày kết quả

Mọi người học có thể sử dụng bảng sau để đối chiếu phép tính tay, Python, R và SQL:

| Kiểm tra | Kết quả kỳ vọng | Nếu sai, kiểm tra |
| --- | --- | --- |
| Calendar dataset | **28 ngày** liên tục, 02–29/11/2026 | Timezone, duplicate/missing day |
| Weekly sums W1–W4 | **116, 123, 130, 137** | Dữ liệu nhập/tổng hợp |
| Tổng bốn tuần | **506 đơn** | Đếm trùng hoặc thiếu ngày |
| Train trước validation | **14 ngày**, đến 15/11 | Chặn leakage W3 |
| History trước final test | **21 ngày**, đến 22/11 | Chặn leakage W4 |
| Val origin last actual | **23 đơn** | Ngày 15/11 |
| Test origin last actual | **24 đơn** | Ngày 22/11 |
| Val MA3 | **67/3≈22,3333** | 13–15/11: 19+25+23 |
| Val MA7 | **123/7≈17,5714** | 09–15/11 đủ 7 ngày |
| Test MA3 | **70/3≈23,3333** | 20–22/11: 20+26+24 |
| Test MA7 | **130/7≈18,5714** | 16–22/11 đủ 7 ngày |
| Val seasonal forecast | **11,13,15,17,19,25,23** | W2 đúng thứ |
| Test seasonal forecast | **12,14,16,18,20,26,24** | W3 đúng thứ |
| Val actual | **12,14,16,18,20,26,24** | W3 16–22/11 |
| Test actual | **13,15,17,19,21,27,25** | W4 23–29/11 |
| Test total actual | **137** | Đủ bảy ngày |
| Test total naive forecast | **168** | 24×7 |
| Test total seasonal forecast | **130** | Sum W3 |
| Test total MA3 forecast | **490/3≈163,3333** | 7×70/3 |
| Test total MA7 forecast | **130** | 7×130/7 |
| Naive MAE validation/test | **39/7≈5,5714** | Fixed-origin H=7 |
| Seasonal MAE validation/test | **1,0000** | Mỗi ngày thấp hơn actual 1 |
| MA3 MAE validation/test | **37/7≈5,2857** | Không làm tròn trước |
| MA7 MAE validation/test | **199/49≈4,0612** | Không đổi sang daily-updated MA |
| Naive RMSE | **√(295/7)≈6,4918** | Squared residuals |
| MA3 RMSE | **√(2311/63)≈6,0566** | MA3=70/3 (test) |
| MA7 RMSE | **√(8071/343)≈4,8508** | MA7=130/7 (test) |
| Seasonal W4 WAPE | **7/137≈5,11%** | Tổng absolute error /137 |
| Test bias naive | **−31/7≈−4,4286** | Quy ước actual−forecast |
| Test bias MA3 | **−79/21≈−3,7619** | Sai số tổng −79/3 |
| Test bias seasonal/MA7 | **+1** | Tổng actual vượt forecast 7 |
| Model chọn trên W3 | **seasonal_naive** | Validation MAE |
| Final W4 MAE model chọn | **1** | Không dùng test tuning |
| Naive walk-forward H=1 MAE W4 | **27/7≈3,8571** | Chế độ quyết định khác |

### 37.1. Đừng tự tin chỉ vì một bảng QA PASS

Các con số đúng **về đại số trong dữ liệu giả định** chưa chứng minh mô hình có thể áp dụng cho dữ liệu thật. Cần dữ liệu đủ dài, cập nhật nguồn đáng tin, cùng metric contract, mùa vụ/phân khúc phù hợp và **rolling-origin evaluation ngoài mẫu**. Không tuyên bố “MAE một đơn chắc chắn trong tuần sau” chỉ vì W3/W4 đều có quy luật tăng một đơn được xây sẵn.

### 37.2. Khi score nhiều nhóm, đừng so trung bình sai

Giả sử nhóm A có 1.000 đơn/ngày, nhóm B có 2 đơn/ngày. **MAE tổng không trọng số theo nhóm** cho mỗi nhóm ảnh hưởng bằng nhau, còn **WAPE gộp** theo số actual bị nhóm lớn chi phối. Cần chọn objective: tối ưu tổng nguồn lực, bảo vệ nhóm nhỏ nhạy cảm hay công bằng chất lượng theo từng địa bàn. Báo cả size của nhóm và metric tổng hợp phù hợp, tránh giấu lỗi lớn ở nhóm nhỏ bằng weighted average.

## 38. Những lỗi thường gặp khi dựng forecasting baseline

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Không định nghĩa forecast origin | Không biết lúc nào dữ liệu được phép sử dụng | Lưu origin/as-of |
| Forecast W4 bằng MA của W4 actual | Future leakage | Cắt history tới 22/11 trước `tail()` |
| Chọn k sau khi xem lỗi W4 | Test bị dùng tuning | Chọn trên validation W3 |
| Dùng naive W4 cập nhật actual 23/11 | Đang chấm H=1 thay H=7 | Fixed origin hoặc walk-forward, không trộn |
| Gọi recursive MA là flat MA | Forecast khác công thức | Ghi rõ multi-step strategy |
| Lặp y Chủ nhật và gọi là seasonal naive | Không giữ cùng thứ | SNaive ngày t = ngày t−7 |
| Chọn `s=7` cho chuỗi tháng | Lệch kỳ mùa vụ | Chọn s theo frequency/lịch |
| Lấy MA3 ngày thứ Sáu–Chủ nhật cho tất cả ngày mà không cảnh báo | Overforecast đầu tuần | Kiểm chứng weekday pattern |
| Làm tròn MA3 23,333 thành 23 trước chấm | Thay sai số | Giữ forecast point số thực |
| Đếm order status events thành đơn | Target phình vì duplicate | Dedup business order ID |
| Chia random train/test trên time series | Rò rỉ xu hướng/tương lai | Time-based split |
| Tính rolling trên bảng bị thiếu ngày | Bảy hàng ≠ bảy ngày | Calendar spine |
| Missing data bị gán 0 | Naive/MA/SNaive sai | Source coverage và NA |
| Ngày zero thật bị xóa như missing | Mất tín hiệu demand thấp | Verified zero giữ 0 |
| Tính MA7 bằng `min_periods=5` rồi vẫn gọi MA7 strict | Cửa sổ không đủ | Chốt missing policy |
| Dùng `center=True` cho forecast tại t | Dùng actual tương lai | Trailing lag |
| Dùng late-backfill lịch sử như đã biết ở origin | Hindsight bias | As-of feature history |
| Gộp tất cả các origins, không lưu horizon | Không biết model sai ở bước nào | Metric theo origin/horizon |
| So các model trên ngày khác nhau | Không công bằng | Same-target evaluation mask + coverage |
| Chọn mô hình theo MAE nhưng báo thắng nhờ RMSE | Metric shopping | Chốt primary loss |
| Gọi WAPE là `mean(abs(error/actual))` | Sai công thức | Sum absolute error / sum absolute actual |
| MAPE chia actual=0 | Vô nghĩa/vô hạn | MAE/metric phù hợp |
| Bias gần 0 ⇒ mô hình tốt | Sai số bù trừ | Báo MAE/RMSE và residual pattern |
| Chỉ chấm tổng tuần cho kế hoạch từng ngày | Che ngày thiếu/thừa | Daily error và weekday scores |
| Thấy SNaive tốt trên một tuần rồi khẳng định chắc thắng | Overgeneralization | Nhiều validation origins/test regimes |
| Một-step forecast tốt hơn được gọi “model tốt hơn” dù lịch cập nhật khác | Thay bài toán | Same forecast issuance/horizon |
| Chia đôi WAPE 1 lần nữa vì đã % | Sai đơn vị hiển thị | Fraction trong code, % trên dashboard |
| Forecast count 18,57 bị coi là dữ liệu lỗi | Nhầm point mean với integer actual | Tách forecast khỏi staffing rounding |
| Point forecast ±10% được gọi CI 95% | Uncalibrated uncertainty | Interval study trên residuals |
| Dùng data vùng A để forecast vùng B không có scope | Population shift | Forecast theo grain/region |
| SUM DAU thành unique weekly customers rồi forecast | Target sai semantics | Distinct union trước forecast |
| Dùng month length cố định 30 ngày | Exposure bias | Calendar-aware target/feature |
| Coi tăng score là effect của campaign | Forecasting ≠ causal inference | Thiết kế causal study riêng |

## 39. Bài tập thực hành

**Dữ liệu:** sử dụng **bốn tuần W1–W4 tháng 11/2026** ở mục 3, timezone Việt Nam, forecast **H=7**, origin cố định cuối **15/11** cho validation W3 và cuối **22/11** cho test W4. Trừ khi bài ghi rõ **ví dụ độc lập**, không cộng dữ liệu ngoài vào chuỗi chính.

### Bài 1 — Grain của target

Một đơn hoàn tất tạo hai bản ghi trạng thái `completed` do retry. Target theo ngày nên đếm mấy đơn? Nêu khóa và điều kiện dùng để dedup.

### Bài 2 — Tổng các tuần

Tính tổng W1, W2, W3, W4 và tổng cả 28 ngày. Các tổng này thuộc mục tiêu nào: daily, weekly hay monthly?

### Bài 3 — Forecast origin

Nếu lập ca tuần 23–29/11 vào cuối Chủ nhật 22/11, phương pháp có được dùng actual ngày 23/11 không? Nếu không, thời điểm nào mới được dùng nó?

### Bài 4 — Naive W4

Tính vector naive forecast H=7 từ actual Chủ nhật 22/11 và tổng đơn dự báo cả tuần.

### Bài 5 — Seasonal naive W4

Tính bảy giá trị seasonal naive W4 với `s=7`. Mỗi giá trị đến từ actual ngày nào?

### Bài 6 — MA3 cuối W3

Tính MA3 tại cuối 22/11 từ ba ngày cuối, dự báo một ngày và tổng forecast bảy ngày của flat MA3.

### Bài 7 — MA7 cuối W3

Tính MA7 tại cuối 22/11 và tổng forecast W4. Tại sao tổng bằng seasonal naive?

### Bài 8 — Validation origin

Cuối 15/11, tìm last-value, MA3 và MA7; nêu vector seasonal naive cho W3.

### Bài 9 — Phân biệt H=1 và H=7

Tại **đầu 24/11**, nếu actual 23/11 đã chốt, one-step naive dự báo bao nhiêu? Tại origin 22/11, fixed-origin naive đã dự báo cho 24/11 bao nhiêu?

### Bài 10 — Signed errors naive W4

Viết vector `actual−forecast` từng ngày W4 theo naive, tính tổng signed error và bias.

### Bài 11 — MAE naive

Tính tổng absolute errors, MAE và WAPE của naive trên W4.

### Bài 12 — RMSE naive

Tính tổng squared errors naive W4 và RMSE.

### Bài 13 — Seasonal naive error

Tính vector signed errors W4, MAE, RMSE, bias và WAPE seasonal naive.

### Bài 14 — MA3 absolute errors

Tính tổng absolute errors và MAE của MA3 trên W4. Vì sao không làm tròn forecast 70/3 thành 23 trước khi tính?

### Bài 15 — RMSE và bias MA3

Tính RMSE và bias của MA3 tại W4 từ forecast 70/3 mỗi ngày.

### Bài 16 — MA7 absolute errors

Tính tổng absolute errors, MAE và WAPE của MA7 tại W4. Đối chiếu với MA3.

### Bài 17 — RMSE MA7

Tính RMSE và bias của flat MA7 trên W4. Vì sao bias +1 không có nghĩa MAE chỉ bằng 1?

### Bài 18 — Baseline tốt nhất theo MAE

Xếp hạng bốn baseline trên W3 validation và chọn một phương pháp. Có được đổi lựa chọn theo W4 rồi vẫn gọi W4 là holdout không?

### Bài 19 — Weekly total và daily MAE

Chứng minh seasonal naive và flat MA7 cùng forecast total W4, nhưng có daily MAE khác nhau. Nếu lập ca theo ngày, metric nào quan trọng hơn?

### Bài 20 — Tỷ lệ cải thiện MAE

Tính tương đối `1-\mathrm{MAE}_{SNaive}/\mathrm{MAE}_{Naive}` trên W4, biểu diễn dưới dạng phần trăm. Diễn giải đúng phạm vi.

### Bài 21 — WAPE validation vs test

Vì sao seasonal naive MAE ở W3 và W4 đều là 1, nhưng WAPE khác nhau? Tính cả hai tỷ lệ.

### Bài 22 — Moving average k khác nhau

Giải thích tại sao MA3 cuối Chủ nhật W3 cao hơn MA7 và vì sao cả hai không tái hiện được pattern thứ Bảy cao.

### Bài 23 — Missing một ngày lịch sử

**Tình huống độc lập:** actual ngày 20/11 bị thiếu nguồn tại origin 22/11. MA7 strict có được phát dự báo? Seasonal naive cho thứ Sáu 27/11 có tính được không? Nếu không, cần báo gì?

### Bài 24 — Ngày có zero

**Tình huống độc lập:** một vùng nhỏ có 0 đơn thực vào ngày cuối train. Naive dự báo gì cho ngày kế? `MAPE` có xác định khi actual target bằng 0 không?

### Bài 25 — Mùa vụ s theo frequency

Nếu chuỗi là số đơn **theo tháng** và biểu hiện mùa vụ năm, seasonal period tham khảo là 7 hay 12? Nếu chuỗi theo ngày với pattern thứ trong tuần, s thường là bao nhiêu?

### Bài 26 — Forecast interval

Có thể tuyên bố “seasonal naive 95% chắc chắn sai không quá một đơn” vì trong W3/W4 synthetic nó chỉ sai +1 không? Giải thích cần thêm những gì.

### Bài 27 — Two-step recursive moving average

**Ví dụ độc lập:** actual ba ngày cuối tại origin T là `[10,12,14]` theo thứ tự cũ→mới. Tính flat MA3 forecast cho hai ngày tới. Nếu dùng recursive MA3 lấy forecast bước 1 thay actual mới, forecast bước 2 là bao nhiêu?

### Bài 28 — Forecast count và staffing

Flat MA7 forecast 18,5714 đơn/ngày. Tại sao đây không phải “18,5714 đơn thực” hoặc “phải phân chính xác 19 nhân viên”? Cần thêm thông tin nào để quyết định nhân sự?

### Bài 29 — Time leakage ở backtest

Trong dữ liệu production, số đơn ngày 22/11 chỉ được đối soát hoàn chỉnh sáng 23/11, trong khi lịch ca phải chốt 20:00 22/11. Có được lấy 24 đơn ngày 22/11 làm naive baseline cho lịch phát 20:00 không? Cách sửa?

### Bài 30 — Đoạn báo cáo quản lý

Viết **5–8 câu** nêu forecast contract H=7, validation/test, naive/SNaive/MA3/MA7, baseline được chọn theo MAE, sai số W4, điểm cần nhớ về forecast tổng tuần và khuyến nghị trước khi triển khai.

## 40. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở đáp án chi tiết của 30 bài tập</summary>

**Bài 1:** Target là **một đơn hoàn tất hợp lệ**, nên hai bản ghi sự kiện trùng do retry chỉ được tính **một lần**, không phải hai. Dùng `order_id` và trạng thái final/`completed_at` theo policy, loại duplicate event ID, reversal/void không hợp lệ, sau đó bucket ngày bằng event time đúng timezone. Nếu một order phát nhiều trạng thái trong cùng ngày, `COUNT(*)` event log không bằng số đơn hoàn tất.

**Bài 2:** W1 `10+12+14+16+18+24+22=\boxed{116}`; W2 `11+13+15+17+19+25+23=\boxed{123}`; W3 `12+14+16+18+20+26+24=\boxed{130}`; W4 `13+15+17+19+21+27+25=\boxed{137}`. Tổng `116+123+130+137=\boxed{506}` đơn. Bảng gốc là **daily counts**, bốn tổng là **weekly aggregates**, tổng 506 là **28-day total** từ 02–29/11; không tự gọi là tháng November đầy đủ vì còn **30/11** ngoài extract.

**Bài 3:** **Không.** Dự báo phát cuối **22/11** chỉ dùng actual đã biết tới 22/11 và thông tin lịch có thể biết trước (nếu được định nghĩa). Actual **23/11** chỉ có thể dùng để cập nhật forecast phát **sau khi ngày 23/11 đã hoàn tất**, hoặc chấm dự báo cũ khi đủ dữ liệu. Không sử dụng nó trong fixed-origin seven-day forecast tạo tối 22/11.

**Bài 4:** Last actual Chủ nhật 22/11 là **24**. Vector naive W4: `[24,24,24,24,24,24,24]`, tổng `24\times7=\boxed{168}` đơn. Mô hình không đổi giá trị theo thứ trong tuần.

**Bài 5:** Seasonal naive `s=7` dùng cùng thứ ở W3: `[12,14,16,18,20,26,24]` cho 23–29/11, lấy tương ứng từ **16–22/11**. Tổng `\boxed{130}` đơn. Nó có cấu trúc cuối tuần cao nhưng không thêm xu hướng tăng một đơn/tuần.

**Bài 6:** Ba ngày cuối W3 là **20,26,24**, tổng **70**, MA3 `70/3\approx\boxed{23{,}3333}` đơn/ngày. Flat MA3 dùng mức này cho cả H=7 ngày, tổng `7\times70/3=490/3\approx\boxed{163{,}3333}` đơn.

**Bài 7:** MA7 `130/7\approx\boxed{18{,}5714}` đơn/ngày, tổng `7(130/7)=\boxed{130}` đơn. Seasonal naive cũng lấy nguyên từng ngày của W3, nên tổng của nó bằng **tổng W3 =130**. Hai forecast total bằng nhau nhưng profile theo từng ngày rất khác; điều này đúng do **H=s=k=7 và cùng history** trong ví dụ, không phải tính chất của mọi moving average.

**Bài 8:** 15/11 là cuối W2: last-value = **23**; MA3 từ 13–15/11 `(19+25+23)/3=67/3\approx\boxed{22{,}3333}`; MA7 `123/7\approx\boxed{17{,}5714}`. Seasonal naive W3 lặp W2 `[11,13,15,17,19,25,23]`. Không lấy actual W3 để tính các forecast này.

**Bài 9:** One-step naive **đầu 24/11 sau khi actual 23/11=13 đã chốt** dự báo `\boxed{13}` cho 24/11. Fixed-origin naive phát cuối **22/11** vẫn dự báo `\boxed{24}` cho 24/11. Hai con số khác do **lịch phát forecast khác**, không vì một cái sai công thức.

**Bài 10:** Với actual W4 `[13,15,17,19,21,27,25]` trừ vector naive 24, signed errors `[-11,-9,-7,-5,-3,+3,+1]`; tổng `-11-9-7-5-3+3+1=\boxed{-31}`; bias `-31/7\approx\boxed{-4{,}4286}` đơn. Theo quy ước `actual−forecast`, âm nghĩa là **dự báo dư trung bình**.

**Bài 11:** Tổng absolute errors naive `11+9+7+5+3+3+1=\boxed{39}`; MAE `39/7\approx\boxed{5{,}5714}` đơn; WAPE `39/137\approx\boxed{28{,}47\%}`. WAPE sử dụng tổng 137 actual của W4, **không** chia từng ngày cho actual rồi trung bình.

**Bài 12:** Tổng squared errors `121+81+49+25+9+9+1=\boxed{295}`; RMSE `\sqrt{295/7}\approx\boxed{6{,}4918}` đơn. RMSE lớn hơn MAE vì các lỗi −11 và −9 bị phạt nặng theo bình phương.

**Bài 13:** Seasonal naive `[12,14,16,18,20,26,24]`, actual W4 cao hơn 1 đơn từng ngày. Sai số `[1,1,1,1,1,1,1]` ⇒ MAE **1**, RMSE **1**, bias **+1**, WAPE `7/137≈\boxed{5{,}11\%}`. Dương nghĩa là **dự báo thấp**, không phải thừa một đơn.

**Bài 14:** Forecast MA3 `70/3` mỗi ngày. Absolute errors `[31,25,19,13,7,11,5]/3`, tổng `111/3=\boxed{37}`; MAE `37/7\approx\boxed{5{,}2857}`. Làm tròn `70/3` thành 23 trước scoring sẽ thay các lỗi, **không còn đánh giá đúng point forecast đã định nghĩa**. Chỉ làm tròn khi trình bày hoặc ở lớp ra quyết định với rule riêng.

**Bài 15:** Với numerator signed errors khi viết cùng mẫu số 3: `[-31,-25,-19,-13,-7,11,5]/3`. Tổng signed `(-31-25-19-13-7+11+5)/3=-79/3`; bias `(-79/3)/7=\boxed{-79/21\approx-3{,}7619}`. Tổng squared errors numerator là **2311**, nên RMSE `\sqrt{2311/(9\times7)}=\sqrt{2311/63}\approx\boxed{6{,}0566}`.

**Bài 16:** MA7 dự báo `130/7`, absolute errors `[39,25,11,3,17,59,45]/7`; tổng `199/7\approx28{,}4286`; MAE `(199/7)/7=199/49\approx\boxed{4{,}0612}`, WAPE `199/(7\times137)=199/959\approx\boxed{20{,}75\%}`. MA7 tốt hơn MA3 trong bài theo MAE (4,06 so 5,29) nhưng còn thua seasonal naive (1,00).

**Bài 17:** MA7 signed errors `[-39,-25,-11,3,17,59,45]/7`, tổng `49/7=7`, bias `7/7=\boxed{+1}`. RMSE `\sqrt{(39^2+25^2+11^2+3^2+17^2+59^2+45^2)/(49\times7)}=\sqrt{8071/343}\approx\boxed{4{,}8508}`. Bias +1 là **trung bình có dấu**, trong khi lỗi tuyệt đối hai phía không triệt tiêu, nên MAE≈4,06 chứ không phải 1.

**Bài 18:** Trên W3 validation, MAE lần lượt: **seasonal naive 1,00**, **MA7≈4,06**, **MA3≈5,29**, **naive≈5,57**. Chọn **seasonal naive** theo primary validation MAE và khóa trước W4. Nếu xem W4 rồi sửa phương pháp/k cho đẹp hơn, W4 **không còn là test untouched**; cần holdout khác.

**Bài 19:** W4 seasonal naive forecast total `12+14+16+18+20+26+24=\boxed{130}`; flat MA7 total `7\times(130/7)=\boxed{130}`. Cả hai có weekly signed error `137-130=+7`. Nhưng MAE từng ngày **1** so **199/49≈4,0612**. Nếu lập ca theo ngày, **daily errors/weighted staffing loss** quan trọng hơn một con số weekly total trùng nhau.

**Bài 20:** Mức cải thiện MAE so naive:

\[
1-\frac{\mathrm{MAE}_{SNaive}}{\mathrm{MAE}_{Naive}}
=1-\frac{1}{39/7}
=1-\frac7{39}
=\frac{32}{39}
\approx\boxed{82{,}05\%}.
\]

Điều này có nghĩa **MAE seasonal naive nhỏ hơn khoảng 82,05% so với MAE naive trên W4 fixed-origin** theo dữ liệu synthetic. Nó **không** có nghĩa conversion/tăng doanh thu 82%, không là causal effect và chưa chứng minh mức cải thiện đó ổn định ngoài mẫu lớn.

**Bài 21:** W3 actual total **130**, W4 actual total **137**, trong khi seasonal naive có total absolute error **7** ở cả hai tuần. Validation WAPE `7/130\approx\boxed{5{,}3846\%}`; test WAPE `7/137\approx\boxed{5{,}1095\%}`. WAPE khác vì **denominator khác** mặc dù MAE đều 1.

**Bài 22:** MA3 cuối W3 chỉ lấy **20,26,24** là ba ngày cuối tuần tương đối cao, cho **23,3333**; MA7 trung bình đủ bảy thứ có **130/7=18,5714**. Cả hai flat MA cho **cùng một mức mỗi ngày**, không tái hiện đỉnh thứ Bảy 27 và đáy thứ Hai 13 như seasonal naive.

**Bài 23:** Nếu 20/11 thiếu, MA7 strict ở 22/11 có cửa sổ 16–22/11 chỉ **6/7 giá trị**, nên trả **NO_FORECAST/NA**. Seasonal naive ngày **27/11** cần `y_{20/11}` nên cũng **NA** cho riêng ngày đó; các ngày khác có thể tính nếu history của chúng đủ. Báo **forecast coverage**, trạng thái missing/nguồn và fallback policy đã định nghĩa trước; không tự điền 20/11=0.

**Bài 24:** Nếu actual cuối train đã kiểm chứng là **0**, naive dự báo **0** cho ngày kế (trong baseline last-value). Nếu actual target =0, **MAPE chia cho 0** nên không xác định; dùng MAE hoặc metric phù hợp, WAPE chỉ khi **tổng actual của tập đánh giá >0**.

**Bài 25:** Chuỗi **tháng** với mùa vụ theo năm tham khảo `s=\boxed{12}`; chuỗi **ngày** với pattern thứ trong tuần tham khảo `s=\boxed{7}`. Cần lịch nghiệp vụ/validation, không chỉ thay con số 7 thành 12 mà bỏ qua month length/holidays.

**Bài 26:** **Không.** Bảy ngày validation và bảy ngày test trong một chuỗi xây tay chưa đủ để hiệu chuẩn interval 95%; residual đều +1 có thể là **cấu trúc giả định**, không là phân phối lỗi tương lai. Cần nhiều forecast origins, xem lỗi theo horizon/seasonality/regime, phương pháp định khoảng phù hợp, đánh giá **coverage thực** và điều kiện thay đổi phân phối.

**Bài 27:** History ba ngày `[10,12,14]`, flat MA3 bước 1 và bước 2 cùng `(10+12+14)/3=\boxed{12}`. Recursive MA3 bước 1 cũng **12**, nhưng bước 2 dùng `[12,14,\widehat y_{T+1}]=[12,14,12]` ⇒ `(12+14+12)/3=38/3\approx\boxed{12{,}6667}`. Không dùng actual ngày T+1 khi nó chưa xảy ra.

**Bài 28:** Forecast **18,5714** là **mức dự kiến**, không là một quan sát và không chỉ số nguyên đơn. Số nhân viên phải dựa vào **số đơn/giờ/ca, thời lượng phục vụ mỗi đơn, biến động nhu cầu, mức dịch vụ, năng lực, điều kiện làm việc, chi phí thiếu/dư và ràng buộc ca nguyên**. Có thể sử dụng forecast để làm đầu vào, sau đó tối ưu quyết định staffing riêng.

**Bài 29:** **Không.** Nếu tới 20:00 ngày 22/11 actual 24 của ngày 22 chưa được chốt, không được dùng nó như dữ liệu đã biết tại origin. Có thể dùng history **đầy đủ tới cuối ngày 21/11** (last known = **26**) và đưa target 23–29/11 vào đúng horizon tương ứng, hoặc xây nowcast/phần ngày đã xảy ra theo một **forecast contract khác**. Phải lưu watermark/as-of và chỉ backtest bằng dữ liệu có thể biết tại thời điểm 20:00.

**Bài 30:** Ví dụ: “Chúng tôi dự báo **số đơn hoàn tất theo từng ngày** trong bảy ngày **23–29/11/2026**, phát cố định một lần sau khi dữ liệu Chủ nhật 22/11 đã chốt, theo timezone Việt Nam. Bốn baseline được so trên cùng origin/horizon gồm **naive**, **seasonal naive s=7**, **flat MA3** và **flat MA7**, không dùng actual của tuần cần dự báo. Validation **16–22/11** chọn **seasonal naive** theo MAE thấp nhất **1 đơn/ngày**, trước khi đánh giá trên test **23–29/11**. Trên W4, seasonal naive giữ MAE **1,00** và WAPE **5,11%**, so với naive **5,57**, MA3 **5,29** và MA7 **4,06** đơn MAE. Seasonal naive và MA7 đều dự báo tổng tuần **130** so với actual **137**, nhưng seasonal naive phân bố theo thứ chính xác hơn, nên tốt hơn cho mục tiêu bố trí ca theo ngày. Đây mới là kết quả của bộ dữ liệu synthetic ngắn, chưa đủ bằng chứng khẳng định hiệu suất mùa vụ thật. Trước khi áp dụng, chúng tôi sẽ kiểm chứng dữ liệu as-of/coverage, backtest trên nhiều tuần và ngày lễ, thêm đánh giá thiếu/dư nhân sự theo chi phí thật và giám sát drift sau triển khai.”

</details>

## 41. Checklist trước khi công bố forecasting baseline

- [ ] Câu hỏi kinh doanh đã chốt **dự báo cái gì, cho ai và ra quyết định khi nào**.
- [ ] Target metric có grain, eligibility/status, timezone, đơn vị và chính sách hoàn/hủy rõ.
- [ ] Mỗi `target_date × target_grain` có một actual đã chốt, không nhân số liệu từ raw event JOIN.
- [ ] Có `forecast_origin` thực tế và `data_as_of/watermark`, không chỉ ngày chạy notebook.
- [ ] Forecast horizon có tên và số bước; không trộn H=1 với H=7.
- [ ] Forecast issuance schedule phản ánh lịch chốt ca/inventory thật.
- [ ] Series có calendar spine đầy đủ; zero thực được giữ 0, missing không biến thành zero.
- [ ] Đã kiểm tra source completeness cho **từng ngày** mà model cần.
- [ ] Naive được định nghĩa `\hat y_{T+h|T}=y_T`, không lén thêm drift.
- [ ] Seasonal naive chọn s dựa trên frequency/lịch/nghiệp vụ và validation.
- [ ] Seasonal naive dùng **cùng vị trí mùa** của lịch sử; không nhìn target actual.
- [ ] Moving average có `k` công bố và dùng đúng k ngày cuối **trước/cùng origin** theo policy.
- [ ] Flat MA, recursive MA và one-step-updated MA không bị gọi chung thiếu định nghĩa.
- [ ] MA dùng số thực khi chấm; rounding nhân sự thuộc tầng quyết định riêng.
- [ ] History được cắt **trước khi `tail()/rolling()`**, tránh dùng dữ liệu W4 khi dự báo W4.
- [ ] Có train/validation/test theo thời gian với **mốc ngày rõ**.
- [ ] Hyperparameter/method chọn bằng **validation**, không dùng final test.
- [ ] Test giữ đúng target dates, horizon, population và actual completeness.
- [ ] Forecast log lưu `origin, target_date, h, method/version, forecast_value`.
- [ ] Khi so baseline, mọi model được chấm trên cùng các ngày hợp lệ và báo **forecast coverage**.
- [ ] Loss chính được chọn trước: MAE, RMSE, WAPE, staffing cost hoặc metric có lý do.
- [ ] Quy ước bias `actual−forecast` được ghi; dương nghĩa là underforecast.
- [ ] MAE/RMSE tính trên lỗi từng ngày, không từ lỗi tổng tuần nếu dùng để lập ca ngày.
- [ ] WAPE dùng `SUM(abs(error))/SUM(abs(actual))`, không nhầm với MAPE.
- [ ] MAPE với zero actual và WAPE với tổng actual=0 được xử lý đúng.
- [ ] Không chỉ báo bias và bỏ qua sai số hai phía có thể triệt tiêu.
- [ ] Có bảng residual theo weekday/horizon và những ngày cao điểm.
- [ ] Nhiều origin/season/regime được backtest trước khi kết luận baseline mạnh.
- [ ] Các origins có forecast target overlap được xử lý thận trọng khi suy luận uncertainty.
- [ ] Không gán prediction interval giả định cho point forecast chưa hiệu chuẩn.
- [ ] Cần calendar/holiday/fiscal policy khi chu kỳ mùa vụ không đồng nhất.
- [ ] Các vùng/sản phẩm có đủ data và metric đồng nhất; không dùng một forecast total phân bổ bừa.
- [ ] Forecast theo ngày và tổng tuần có chính sách **coherence/reconciliation** khi cần.
- [ ] Lớp quyết định staffing biết chi phí thiếu/dư, công suất và số ca nguyên.
- [ ] Baseline phức tạp hơn chỉ được chọn khi cải thiện ngoài mẫu và có lợi về vận hành.
- [ ] Báo cáo nêu rõ sample synthetic/actual, giới hạn lịch sử, version và kế hoạch giám sát.

## 42. Ghi nhớ

Ba baseline dự báo căn bản:

\[
\boxed{
\widehat y^{\mathrm{naive}}_{T+h\mid T}=y_T.
}
\]

\[
\boxed{
\widehat y^{\mathrm{seasonal\ naive}}_{T+h\mid T}
=y_{T+h-s\lceil h/s\rceil}.
}
\]

\[
\boxed{
\widehat y^{\mathrm{flat\ MA}_k}_{T+h\mid T}
=\frac1k\sum_{j=0}^{k-1}y_{T-j}.
}
\]

Trong đó `h≥1`; seasonal naive lặp mẫu **mùa vụ gần nhất có thể biết tại origin**, và flat MA giữ nguyên mức trung bình hiện tại cho các bước tương lai trong horizon được định nghĩa.

Với bộ dữ liệu **28 ngày giả định** từ 02–29/11/2026, origin cuối **22/11** và horizon bảy ngày 23–29/11:

| Baseline | Quy tắc W4 | MAE theo ngày | WAPE W4 |
| --- | --- | ---: | ---: |
| **Naive** | Lặp Chủ nhật 22/11 = **24** | **5,5714** | **28,47%** |
| **Seasonal naive** | Lặp theo thứ của W3 | **1,0000** | **5,11%** |
| **Flat MA3** | Lặp mức **70/3≈23,3333** | **5,2857** | **27,01%** |
| **Flat MA7** | Lặp mức **130/7≈18,5714** | **4,0612** | **20,75%** |

**Seasonal naive** được chọn dựa trên **validation W3**, rồi giữ MAE **1 đơn/ngày** trên test W4 trong bộ synthetic. Tuy nhiên **seasonal naive và MA7 đều dự báo tổng W4 bằng 130**, cho thấy **tổng tuần tốt không bảo đảm phân bổ theo ngày tốt**. Một point forecast không tự có prediction interval hoặc chứng cứ hiệu quả kinh doanh; cần đánh giá với **mùa vụ, coverage và mục tiêu vận hành thực**.

Quy trình **DATA_ANALYTICS** có căn cứ là **chốt target/grain và thời điểm phát → dựng chuỗi lịch sạch và snapshot as-of → chia train/validation/test theo thời gian → tạo naive/seasonal naive/MA bằng history tại origin → chấm cùng target dates/horizon → chọn trên validation → đánh giá test untouched → xem bias/weekday/uncertainty/business cost → giám sát và cập nhật có kiểm soát**. Khi một phương pháp dự báo mới không vượt được baseline phù hợp trong thử nghiệm ngoài mẫu, kết quả đó vẫn rất hữu ích: nó giúp tránh triển khai một hệ thống phức tạp mà chưa chứng minh được giá trị bổ sung.
