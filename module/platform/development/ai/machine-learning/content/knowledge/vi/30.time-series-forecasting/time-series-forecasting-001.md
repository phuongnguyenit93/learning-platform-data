# Phân tích xu hướng, mùa vụ, nhiễu và tính dừng

## Mục tiêu học tập

Chuỗi thời gian là tập hợp các quan sát được ghi nhận theo thứ tự thời gian, chẳng hạn doanh thu theo ngày, số lượt truy cập theo giờ, nhu cầu theo tháng hoặc nhiệt độ theo mùa. Trước khi xây dựng mô hình dự báo, cần hiểu chuỗi biến động như thế nào: có xu hướng dài hạn không, có mẫu lặp theo lịch không, phần nào là nhiễu và liệu các đặc tính thống kê có ổn định theo thời gian hay không.

Sau bài học, bạn có thể:

1. Nhận diện xu hướng (trend), mùa vụ (seasonality), chu kỳ (cycle) và nhiễu (noise/irregular component).
2. Phân biệt mô hình phân rã cộng và nhân, đồng thời chọn cách biến đổi phù hợp.
3. Dùng rolling statistics, moving average và STL để khám phá cấu trúc chuỗi.
4. Giải thích tính dừng theo trung bình, phương sai và hiệp phương sai theo độ trễ.
5. Đọc đúng giả thuyết của kiểm định Augmented Dickey–Fuller (ADF) và KPSS.
6. Sử dụng biến đổi log, detrending, differencing và seasonal differencing khi có căn cứ.
7. Nhận biết over-differencing, structural break, outlier và các nguyên nhân làm kiểm định dễ gây hiểu nhầm.
8. Xây dựng quy trình phân tích chuỗi thời gian bằng Python trước khi chọn mô hình dự báo.

Bài thuộc chương **Chuỗi thời gian** trong module **AI_MACHINE_LEARNING**. Mục tiêu của chương là chuyển dữ liệu có thứ tự thời gian thành bài toán dự báo, phân tích hoặc phát hiện bất thường. Hiểu cấu trúc và tính dừng giúp chọn phép biến đổi, mô hình và cách đánh giá phù hợp; không phải mọi chuỗi đều cần được biến thành chuỗi dừng trước khi dự báo.

## 1. Chuỗi thời gian và trục thời gian

Một chuỗi thời gian đơn biến có thể viết:

\[
\{y_t\}_{t=1}^{T}
\]

Trong đó y_t là giá trị quan sát tại thời điểm t và T là số quan sát. Chỉ số t biểu diễn thứ tự thời gian; trong dữ liệu thực tế, mỗi t thường gắn với một timestamp.

Ví dụ:

| Thời điểm | Doanh thu (triệu đồng) |
| --- | ---: |
| 2025-01 | 120 |
| 2025-02 | 126 |
| 2025-03 | 135 |
| 2025-04 | 132 |

Trước khi phân tích, cần xác định:

- **Tần suất (frequency):** theo giờ, ngày, tuần, tháng, quý hay năm.
- **Khoảng thời gian:** ngày bắt đầu/kết thúc và các giai đoạn bị thiếu.
- **Quy ước timestamp:** múi giờ, thời điểm bắt đầu hay kết thúc kỳ, ngày làm việc hay ngày lịch.
- **Đơn vị quan sát:** doanh thu mỗi ngày, tổng đơn mỗi tuần, giá trị trung bình mỗi tháng...
- **Cách tổng hợp:** sum, mean, median, last observation hoặc một phép tổng hợp khác có ý nghĩa nghiệp vụ.

Một chuỗi có thể nhìn như dữ liệu đều đặn nhưng thực ra thiếu các kỳ không có giao dịch. Cần phân biệt “không có sự kiện” với “không thu thập được dữ liệu”. Điền số 0 cho cả hai trường hợp sẽ làm sai phân phối và kết luận.

### 1.1. Tần suất và tính đều đặn

Nhiều thuật toán giả định các quan sát cách đều nhau. Nếu dữ liệu có timestamp không đều, cần quyết định có nên resample về một lịch chuẩn hay dùng phương pháp xử lý thời gian không đều.

Ví dụ:

- Lượt truy cập theo phút: có thể tổng hợp thành giờ nếu mục tiêu là dự báo tải theo giờ.
- Doanh thu theo ngày: cần quyết định ngày nghỉ có doanh thu bằng 0 hay không có dữ liệu.
- Giao dịch tài chính: không nên tự động coi khoảng nghỉ cuối tuần là các giá trị bằng 0.

Khi resample, phép tổng hợp phải phản ánh ý nghĩa của biến. Tổng lượng bán trong tháng thường dùng sum; nhiệt độ trung bình tháng có thể dùng mean; giá đóng cửa thường dùng last. Không có phép tổng hợp đúng cho mọi loại dữ liệu.

### 1.2. Quan sát bằng đồ thị

Đồ thị theo thời gian là bước đầu tiên:

- Trục ngang phải thể hiện thời gian đúng thứ tự.
- Dùng đơn vị và nhãn rõ ràng.
- Không nối qua khoảng thiếu nếu việc nối tạo ấn tượng có dữ liệu liên tục.
- Đánh dấu ngày lễ, sự kiện, chiến dịch hoặc thay đổi quy trình nếu biết trước.
- Quan sát cả toàn bộ chuỗi và các cửa sổ ngắn hơn.

Đồ thị giúp đặt giả thuyết về xu hướng, mùa vụ, thay đổi phương sai và điểm bất thường. Nó chưa đủ để xác nhận tính dừng hoặc chọn mô hình.

## 2. Các thành phần thường gặp

Một chuỗi quan sát có thể được xem là kết quả kết hợp của một số thành phần:

\[
y_t = T_t + S_t + C_t + R_t
\]

Trong đó:

- T_t: xu hướng dài hạn (trend).
- S_t: mùa vụ (seasonality), mẫu lặp theo chu kỳ lịch có độ dài tương đối cố định.
- C_t: chu kỳ (cycle), dao động dài hạn không nhất thiết có chu kỳ cố định.
- R_t: thành phần còn lại (remainder/irregular), gồm nhiễu và biến động chưa giải thích.

Đây là cách phân rã khái niệm. Trong mô hình thực tế, không phải lúc nào cũng tách được riêng C_t khỏi T_t hoặc R_t; nhiều phương pháp gộp chu kỳ vào xu hướng hoặc phần dư.

### 2.1. Xu hướng (trend)

Xu hướng mô tả chiều biến động dài hạn của mức chuỗi. Một số dạng thường gặp:

- **Tăng:** mức chuỗi tăng dần theo thời gian.
- **Giảm:** mức chuỗi giảm dần.
- **Ổn định:** không có xu hướng rõ ràng trong giai đoạn quan sát.
- **Phi tuyến:** tăng nhanh rồi chậm lại, bão hòa, hoặc thay đổi độ dốc.
- **Đổi chế độ:** xu hướng thay đổi sau một sự kiện, chính sách hoặc thay đổi hệ thống.

Ví dụ, số người đăng ký dịch vụ có thể tăng theo thời gian khi sản phẩm mở rộng. Doanh thu có thể tăng nhanh trong giai đoạn đầu rồi chậm lại khi thị trường bão hòa.

Xu hướng không nhất thiết là đường thẳng. Một đường trung bình trượt có thể làm lộ xu hướng, nhưng cửa sổ làm mượt quá rộng sẽ che mất những thay đổi gần đây.

### 2.2. Mùa vụ (seasonality)

Mùa vụ là mẫu biến động lặp lại theo một lịch tương đối ổn định:

- Nhu cầu bán lẻ tăng vào dịp lễ.
- Lượt truy cập tăng vào giờ làm việc.
- Số đơn hàng tăng vào cuối tuần.
- Nhu cầu điện thay đổi theo mùa nóng/lạnh.

Chu kỳ mùa vụ thường có thể xác định từ lịch:

| Tần suất dữ liệu | Chu kỳ mùa vụ có thể xem xét |
| --- | --- |
| Theo giờ | 24 giờ trong ngày; 168 giờ trong tuần |
| Theo ngày | 7 ngày trong tuần; khoảng 365 ngày trong năm |
| Theo tuần | Khoảng 52 tuần trong năm |
| Theo tháng | 12 tháng trong năm |
| Theo quý | 4 quý trong năm |

Đây là các chu kỳ lịch phổ biến, không phải quy luật bắt buộc. Số ngày trong năm thay đổi do năm nhuận; số tuần trong năm có thể là 52 hoặc 53; ngày lễ dịch chuyển giữa các năm. Với dữ liệu ngày có lịch làm việc, mùa vụ theo ngày trong tuần có thể quan trọng hơn mùa vụ năm.

Mùa vụ khác chu kỳ dài hạn ở chỗ mùa vụ thường gắn với một độ dài lịch tương đối cố định. Chu kỳ kinh tế có thể kéo dài nhiều năm và không lặp chính xác theo một số kỳ cố định.

### 2.3. Chu kỳ (cycle)

Chu kỳ là các pha tăng/giảm kéo dài, thường không có độ dài cố định như mùa vụ. Ví dụ, nhu cầu một ngành có thể tăng trong giai đoạn mở rộng kinh tế rồi giảm trong giai đoạn suy thoái.

Một chu kỳ có thể dài hơn nhiều chu kỳ mùa vụ và chỉ quan sát được một vài lần trong dữ liệu. Vì vậy, khó ước lượng chu kỳ nếu chuỗi ngắn.

### 2.4. Nhiễu và thành phần bất quy tắc

Nhiễu là phần biến động không được giải thích bởi cấu trúc đã mô hình hóa. Nó có thể gồm:

- Dao động ngẫu nhiên ngắn hạn.
- Sai số đo lường.
- Sự kiện đột xuất không có biến giải thích.
- Biến động do yếu tố bị bỏ sót.
- Sai số mô hình.

Không phải mọi quan sát khác thường đều là nhiễu. Một đợt tăng đột biến do chiến dịch quảng cáo là sự kiện có nguyên nhân; một thay đổi kéo dài do chính sách giá có thể tạo structural break. Nếu có thông tin, nên giữ lại biến sự kiện hoặc mô hình hóa riêng thay vì xóa điểm đó.

### 2.5. Phân biệt mùa vụ và chu kỳ

| Tiêu chí | Mùa vụ | Chu kỳ |
| --- | --- | --- |
| Độ dài | Thường cố định theo lịch | Có thể thay đổi |
| Nguồn thường gặp | Ngày, tuần, tháng, mùa, ngày lễ | Kinh tế, thị trường, hành vi dài hạn |
| Số lần lặp | Thường lặp nhiều lần trong dữ liệu | Có thể chỉ quan sát vài chu kỳ |
| Cách phân tích | Seasonal plot, seasonal decomposition, seasonal differencing | Trend/cycle analysis, biến kinh tế và kiến thức miền |

Không nên gán mọi dao động lặp lại là mùa vụ. Cần xem chu kỳ có gắn với lịch và có ổn định về độ dài qua nhiều năm hay không.

## 3. Mô hình phân rã cộng và nhân

### 3.1. Phân rã cộng (additive)

Mô hình cộng giả định các thành phần được cộng:

\[
\boxed{y_t=T_t+S_t+R_t.}
\]

Mô hình phù hợp khi biên độ mùa vụ tương đối ổn định theo mức chuỗi.

Ví dụ, doanh thu thường cao hơn khoảng 20 triệu đồng vào tháng 12 so với tháng thông thường, bất kể mức doanh thu nền là 100 hay 200 triệu đồng.

### 3.2. Phân rã nhân (multiplicative)

Mô hình nhân giả định các thành phần tác động theo tỷ lệ:

\[
\boxed{y_t=T_t\times S_t\times R_t.}
\]

Mô hình phù hợp khi biên độ mùa vụ tăng/giảm theo mức chuỗi. Ví dụ, tháng cao điểm có doanh thu gấp khoảng 1,2 lần tháng thông thường; khi mức nền tăng, chênh lệch tuyệt đối cũng tăng.

Mô hình nhân thường yêu cầu giá trị dương. Nếu chuỗi có số 0 hoặc giá trị âm, cần cân nhắc biến đổi khác hoặc mô hình cộng thay vì tùy tiện cộng một hằng số.

### 3.3. Dùng log để chuyển quan hệ nhân thành cộng

Với chuỗi dương:

\[
y_t=T_tS_tR_t
\]

lấy log hai vế:

\[
\log y_t=\log T_t+\log S_t+\log R_t.
\]

Vì vậy, log có thể biến dao động theo tỷ lệ thành dao động cộng trên thang log. Tuy nhiên, log thay đổi cách diễn giải: chênh lệch trên log gần với thay đổi tương đối khi biến động nhỏ.

### 3.4. Chọn mô hình phân rã

Hãy xem:

- Biên độ mùa vụ có gần như cố định theo thời gian không?
- Khi mức chuỗi tăng, dao động mùa vụ có tăng theo không?
- Residual sau phân rã có còn phương sai thay đổi rõ rệt không?
- Có giá trị 0/âm khiến mô hình nhân hoặc log không phù hợp không?

Có thể so sánh đồ thị và residual của cả hai cách. Không nên chọn mô hình chỉ vì một đường seasonal component trông đẹp hơn.

## 4. Làm mượt và ước lượng xu hướng

### 4.1. Moving average

Trung bình trượt đơn giản với cửa sổ m:

\[
\operatorname{MA}_t=
\frac{1}{m}\sum_{j=0}^{m-1}y_{t-j}.
\]

Đây là trailing moving average: chỉ dùng giá trị hiện tại và quá khứ. Nó hữu ích để làm mượt chuỗi khi triển khai dự báo vì không dùng tương lai.

Centered moving average đặt cửa sổ cân quanh thời điểm t, thường dùng trong trực quan hóa hoặc phân rã lịch sử. Vì nó sử dụng cả quan sát tương lai quanh t, không được dùng trực tiếp làm đặc trưng dự báo tại thời điểm t.

### 4.2. Exponential moving average

Exponential moving average (EMA) gán trọng số giảm dần cho các quan sát cũ:

\[
\boxed{
m_t=\alpha y_t+(1-\alpha)m_{t-1},
\qquad 0<\alpha\le 1.
}
\]

- α lớn: phản ứng nhanh với thay đổi mới, nhưng đường làm mượt dễ dao động hơn.
- α nhỏ: đường mượt hơn, nhưng phản ứng chậm với thay đổi gần đây.

EMA có thể dùng để tạo baseline hoặc đặc trưng chỉ dựa trên quá khứ. Khi khởi tạo m_0, cần ghi rõ cách chọn.

### 4.3. Rolling mean và rolling standard deviation

Rolling mean giúp quan sát mức trung bình cục bộ; rolling standard deviation giúp quan sát độ biến động cục bộ:

\[
\bar y_t^{(w)}=
\frac{1}{w}\sum_{j=0}^{w-1}y_{t-j}.
\]

\[
s_t^{(w)}=
\sqrt{
\frac{1}{w-1}
\sum_{j=0}^{w-1}(y_{t-j}-\bar y_t^{(w)})^2
}.
\]

Nếu rolling mean thay đổi theo thời gian, chuỗi có thể có xu hướng hoặc thay đổi mức. Nếu rolling standard deviation thay đổi, phương sai có thể không ổn định.

Đây là dấu hiệu khám phá, không phải kiểm định chính thức. Kết quả phụ thuộc kích thước cửa sổ và các điểm đầu/cuối.

### 4.4. Cảnh báo về cửa sổ

- Cửa sổ ngắn phản ánh biến động cục bộ nhưng nhạy với nhiễu.
- Cửa sổ dài làm mượt mạnh nhưng có thể che structural break.
- Cửa sổ centered dùng dữ liệu tương lai, chỉ phù hợp cho phân tích quá khứ.
- Rolling feature trong dự báo phải được tính từ các quan sát đã có tại thời điểm dự đoán.

## 5. Phân rã chuỗi bằng classical decomposition và STL

### 5.1. Classical seasonal decomposition

Classical decomposition ước lượng xu hướng bằng moving average, sau đó ước lượng thành phần mùa vụ từ các vị trí trong chu kỳ và tính residual.

Ưu điểm:

- Dễ hiểu và dễ trình bày.
- Phù hợp để minh họa mô hình cộng/nhân với chu kỳ ổn định.

Hạn chế:

- Nhạy với outlier.
- Mẫu mùa vụ được giả định khá ổn định.
- Moving average ở hai đầu chuỗi có thể không ước lượng được đầy đủ trend.
- Không linh hoạt bằng STL khi mùa vụ thay đổi từ từ.

Nhiều triển khai classical decomposition yêu cầu ít nhất hai chu kỳ mùa vụ hoàn chỉnh và dữ liệu không thiếu trong chuỗi đầu vào.

### 5.2. STL (Seasonal-Trend decomposition using LOESS)

STL dùng local regression (LOESS) để tách chuỗi thành trend, seasonal và remainder:

\[
y_t=T_t+S_t+R_t.
\]

Ưu điểm:

- Linh hoạt hơn khi trend thay đổi từ từ.
- Có thể cho phép seasonal component thay đổi dần theo thời gian.
- Tùy chọn robust giúp giảm ảnh hưởng của một số outlier lên phép làm mượt.

Hạn chế:

- STL chuẩn là phân rã cộng.
- Cần chọn chu kỳ mùa vụ và các cửa sổ làm mượt.
- Không tự xử lý mọi dạng thiếu dữ liệu hoặc structural break.
- Kết quả ở hai đầu chuỗi có thể kém ổn định do ít quan sát lân cận.

STL cơ bản xử lý một chu kỳ mùa vụ trong một lần phân rã. Với dữ liệu có nhiều chu kỳ, chẳng hạn chuỗi theo giờ vừa có mẫu lặp 24 giờ vừa có mẫu lặp 168 giờ, có thể xem xét MSTL hoặc mô hình hóa từng mùa vụ bằng đặc trưng lịch/Fourier. Không nên ép một period duy nhất đại diện cho mọi mẫu lặp.

### 5.3. Đọc residual sau phân rã

Residual R_t là phần còn lại sau khi loại trend và seasonal:

- Residual quanh 0, không có mẫu rõ: mô hình phân rã có thể đã nắm được cấu trúc chính.
- Residual còn trend: trend component chưa đủ linh hoạt hoặc có thay đổi chế độ.
- Residual còn mùa vụ: period hoặc cách ước lượng seasonal chưa phù hợp.
- Residual có phương sai thay đổi: cân nhắc biến đổi thang đo hoặc mô hình phương sai.
- Residual có outlier: điều tra sự kiện, lỗi đo lường hoặc sự kiện hiếm.

Residual không nhất thiết là white noise chỉ vì đồ thị trông ngẫu nhiên. Có thể kiểm tra ACF hoặc Ljung–Box để xem còn tự tương quan hay không.

## 6. Tính dừng (stationarity)

Tính dừng mô tả việc các đặc tính thống kê của chuỗi không thay đổi theo thời gian theo một định nghĩa nhất định.

### 6.1. Strict stationarity

Chuỗi strictly stationary nếu phân phối chung của mọi tập quan sát không thay đổi khi dịch thời gian. Với mọi k, các thời điểm t_1,...,t_k và độ dịch h, phân phối của:

\[
(y_{t_1},\ldots,y_{t_k})
\]

giống phân phối của:

\[
(y_{t_1+h},\ldots,y_{t_k+h}).
\]

Đây là định nghĩa mạnh và khó kiểm tra trực tiếp trong dữ liệu hữu hạn.

### 6.2. Weak stationarity (covariance stationarity)

Trong thực hành chuỗi thời gian, thường quan tâm weak stationarity. Một chuỗi có weak stationarity nếu:

1. Kỳ vọng không đổi theo thời gian:

\[
E[y_t]=\mu.
\]

2. Phương sai hữu hạn và không đổi:

\[
\operatorname{Var}(y_t)=\sigma^2.
\]

3. Hiệp phương sai chỉ phụ thuộc độ trễ h, không phụ thuộc thời điểm tuyệt đối:

\[
\operatorname{Cov}(y_t,y_{t-h})=\gamma(h).
\]

Ví dụ, covariance giữa hai quan sát cách nhau một tháng phải giống nhau về mặt lý thuyết dù cặp đó nằm ở đầu hay cuối chuỗi.

Weak stationarity không đòi hỏi chuỗi phải độc lập hoặc không có tự tương quan. Một chuỗi AR(1) dừng vẫn có thể có tương quan giữa các thời điểm gần nhau.

### 6.3. Vì sao tính dừng quan trọng?

Một số mô hình cổ điển như ARMA được xây dựng trên giả định chuỗi dừng hoặc phần nhiễu dừng. Khi mean, variance hoặc autocovariance thay đổi theo thời gian:

- Ước lượng tham số có thể không ổn định.
- Mối quan hệ học từ quá khứ có thể không còn đúng ở tương lai.
- ACF/PACF khó diễn giải theo giả định dừng.
- Dự báo dài hạn có thể sai nếu trend hoặc mùa vụ chưa được mô hình hóa.

Tuy nhiên, không phải mọi mô hình dự báo đều yêu cầu chuỗi gốc dừng. Exponential smoothing, state-space models, mô hình có trend/seasonality và nhiều mô hình học máy có thể mô hình hóa trực tiếp thành phần biến động. Điều quan trọng là hiểu cấu trúc và kiểm tra residual hoặc sai số dự báo.

### 6.4. Dấu hiệu chuỗi không dừng

- Mean thay đổi rõ theo thời gian do trend hoặc thay đổi mức.
- Phương sai tăng theo mức chuỗi.
- Mùa vụ tạo mẫu lặp làm mean phụ thuộc vị trí trong chu kỳ.
- Có structural break sau một sự kiện.
- Tự tương quan giảm rất chậm theo lag, có thể gợi ý unit root hoặc trend.

Các dấu hiệu này cần được xác minh bằng kiến thức miền, đồ thị và kiểm định; không nên chỉ dựa vào một dấu hiệu.

## 7. ACF, PACF và nhiễu trắng

### 7.1. Autocorrelation

Autocorrelation ở lag h đo tương quan giữa y_t và y_(t-h):

\[
\rho(h)=
\frac{\operatorname{Cov}(y_t,y_{t-h})}
{\sqrt{\operatorname{Var}(y_t)\operatorname{Var}(y_{t-h})}}.
\]

Với chuỗi dừng, autocorrelation là hàm của độ trễ. ACF giúp nhận biết:

- Tự tương quan giảm chậm: có thể có trend hoặc thành phần dai dẳng.
- Đỉnh tại lag mùa vụ: gợi ý cấu trúc mùa vụ.
- Tự tương quan còn lại sau khi fit mô hình: mô hình có thể chưa giải thích hết cấu trúc.

### 7.2. Partial autocorrelation

PACF ở lag h đo quan hệ giữa y_t và y_(t-h) sau khi loại ảnh hưởng tuyến tính của các lag trung gian. ACF và PACF thường được dùng để hỗ trợ nhận diện bậc AR/MA, nhưng không nên dùng một mẫu hình duy nhất để chọn mô hình khi chuỗi chưa được xử lý trend/mùa vụ.

### 7.3. White noise

Một chuỗi white noise thường có:

\[
E[\epsilon_t]=0,\quad
\operatorname{Var}(\epsilon_t)=\sigma^2,\quad
\operatorname{Cov}(\epsilon_t,\epsilon_{t-h})=0
\quad (h\ne 0).
\]

White noise không nhất thiết phải có phân phối chuẩn. Nó chỉ không có tự tương quan tuyến tính ở các lag khác 0 theo định nghĩa covariance.

Residual của mô hình dự báo lý tưởng nên không còn cấu trúc có thể khai thác, nhưng residual không nhất thiết phải hoàn toàn độc lập hoặc chuẩn trong mọi ứng dụng.

### 7.4. Kiểm tra ACF và Ljung–Box

ACF/PACF giúp quan sát các lag còn tương quan. Kiểm định Ljung–Box kiểm tra đồng thời giả thuyết không có tự tương quan đến một lag được chỉ định:

\[
H_0:\rho(1)=\rho(2)=\cdots=\rho(h)=0.
\]

Nếu p-value nhỏ, có bằng chứng rằng ít nhất một autocorrelation trong các lag được kiểm tra khác 0. Điều này không cho biết chính xác lag nào gây ra kết quả; hãy xem thêm đồ thị ACF. Khi áp dụng cho residual mô hình, cần điều chỉnh số bậc tự do theo số tham số đã ước lượng nếu cách dùng và thư viện yêu cầu.

Ví dụ sau dùng remainder từ STL ở phần thực hành:

```python
import matplotlib.pyplot as plt
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.stats.diagnostic import acorr_ljungbox

# Chạy sau khi đã fit STL ở ví dụ thực hành và có decomposition.
residual = decomposition.resid.dropna()

fig, axes = plt.subplots(2, 1, figsize=(10, 6))
plot_acf(residual, lags=24, ax=axes[0])
plot_pacf(residual, lags=24, method="ywm", ax=axes[1])
plt.tight_layout()
plt.show()

ljung_box = acorr_ljungbox(
    residual,
    lags=[12, 24],
    return_df=True,
)
print(ljung_box)
```

Ljung–Box trên remainder của STL chỉ là kiểm tra minh họa cho phần còn lại sau phân rã. Khi đánh giá mô hình dự báo, hãy dùng residual ngoài mẫu hoặc residual phù hợp với quy trình fit; p-value lớn không chứng minh residual hoàn toàn ngẫu nhiên.

## 8. Kiểm định tính dừng: ADF và KPSS

Đồ thị và rolling statistics giúp đặt giả thuyết. ADF và KPSS là hai kiểm định bổ sung với giả thuyết gốc khác nhau.

### 8.1. Augmented Dickey–Fuller (ADF)

ADF kiểm tra giả thuyết gốc có unit root, thường được dùng như bằng chứng chuỗi không dừng theo dạng kiểm định:

\[
H_0:\text{chuỗi có unit root}.
\]

\[
H_1:\text{chuỗi không có unit root}
\]

trong đặc tả kiểm định đã chọn, có thể gồm hằng số hoặc xu hướng xác định.

Diễn giải p-value:

- p-value nhỏ hơn mức ý nghĩa α: bác bỏ H0, có bằng chứng chống lại unit root theo đặc tả kiểm định.
- p-value lớn: chưa đủ bằng chứng bác bỏ H0; không có nghĩa đã chứng minh chuỗi chắc chắn không dừng.

ADF thêm các sai phân trễ của chuỗi vào hồi quy để xử lý tự tương quan của phần sai số.

### 8.2. KPSS

KPSS dùng giả thuyết gốc ngược với ADF trong các cấu hình phổ biến:

\[
H_0:\text{chuỗi dừng quanh mức hoặc quanh xu hướng xác định}.
\]

\[
H_1:\text{chuỗi không dừng}.
\]

Diễn giải:

- p-value nhỏ: bác bỏ giả thuyết dừng theo dạng kiểm định đã chọn.
- p-value lớn: chưa đủ bằng chứng bác bỏ giả thuyết dừng.

KPSS có hai dạng thường gặp:

- regression="c": kiểm tra dừng quanh hằng số (level stationary).
- regression="ct": kiểm tra dừng quanh hằng số và xu hướng tuyến tính (trend stationary).

### 8.3. Đọc ADF và KPSS cùng nhau

| ADF | KPSS | Diễn giải thận trọng |
| --- | --- | --- |
| Bác bỏ unit root | Không bác bỏ stationarity | Có bằng chứng ủng hộ chuỗi dừng theo các đặc tả đã chọn |
| Không bác bỏ unit root | Bác bỏ stationarity | Có bằng chứng ủng hộ không dừng |
| Bác bỏ unit root | Bác bỏ stationarity | Kết quả mâu thuẫn; có thể do trend, break, đặc tả hoặc kiểm định |
| Không bác bỏ unit root | Không bác bỏ stationarity | Chưa đủ bằng chứng rõ ràng; chuỗi ngắn hoặc kiểm định thiếu lực có thể là nguyên nhân |

Không nên xem bảng này như một bộ phân loại tuyệt đối. Kết quả phụ thuộc số quan sát, lag, deterministic terms, structural breaks và chất lượng dữ liệu.

### 8.4. Chọn deterministic terms và lag

ADF có thể kiểm tra với:

- Không có hằng số/xu hướng.
- Có hằng số.
- Có hằng số và xu hướng tuyến tính.

Chọn sai thành phần xác định có thể làm thay đổi kết quả. Ví dụ, chuỗi dừng quanh một xu hướng tuyến tính có thể bị diễn giải sai nếu chỉ kiểm tra dạng không trend.

Số lag trong ADF và cách ước lượng long-run variance trong KPSS cũng ảnh hưởng p-value. Có thể dùng lựa chọn tự động như AIC hoặc quy tắc của thư viện, nhưng vẫn cần kiểm tra tính hợp lý và số quan sát.

### 8.5. Hạn chế của kiểm định

- Chuỗi ngắn có thể không đủ lực để phát hiện unit root hoặc trend.
- Structural break có thể khiến kiểm định tiêu chuẩn kết luận sai.
- Outlier lớn có thể ảnh hưởng thống kê kiểm định.
- Mùa vụ chưa được xử lý có thể làm kết quả khó diễn giải.
- Kết quả phụ thuộc đặc tả hằng số/xu hướng và số lag.

Nếu nghi ngờ structural break, có thể dùng kiểm định chuyên biệt hoặc mô hình hóa điểm thay đổi. Không nên sai phân tự động chỉ vì ADF p-value lớn.

## 9. Biến đổi để xử lý trend, mùa vụ và phương sai

Mục tiêu của biến đổi là làm cấu trúc dễ mô hình hóa hơn. Chỉ thực hiện khi có lý do và luôn kiểm tra lại sau biến đổi.

### 9.1. Log transformation

Với y_t dương:

\[
z_t=\log(y_t).
\]

Log thường giúp:

- Nén giá trị lớn và giảm độ lệch phải.
- Biến thay đổi theo tỷ lệ thành thay đổi cộng gần đúng.
- Làm biên độ mùa vụ tương đối ổn định hơn trong một số chuỗi.

Không dùng log trực tiếp với số 0 hoặc số âm. Log1p có thể áp dụng khi số 0 có ý nghĩa:

\[
z_t=\log(1+y_t).
\]

Nhưng log1p vẫn thay đổi ý nghĩa thang đo; không nên dùng chỉ để tránh lỗi số học.

### 9.2. Box–Cox transformation

Box–Cox là họ biến đổi cho dữ liệu dương:

\[
z_t=
\begin{cases}
\dfrac{y_t^\lambda-1}{\lambda}, & \lambda\ne 0,\\
\log(y_t), & \lambda=0.
\end{cases}
\]

Tham số λ điều chỉnh mức biến đổi. Cần fit λ trên dữ liệu train trong từng fold nếu dùng pipeline dự báo; không ước lượng từ toàn bộ dữ liệu gồm cả tương lai.

### 9.3. Detrending

Detrending loại bỏ xu hướng ước lượng:

\[
z_t=y_t-\hat T_t.
\]

Trend có thể được ước lượng bằng hồi quy thời gian, moving average, LOESS hoặc phương pháp khác. Nếu dùng detrending để phân tích lịch sử, có thể fit trên toàn bộ giai đoạn quan sát. Nếu dùng để dự báo ngoài mẫu, trend estimator phải chỉ được fit trên dữ liệu quá khứ của từng fold và có cách ngoại suy sang tương lai.

### 9.4. First differencing

Sai phân bậc một:

\[
\boxed{\Delta y_t=y_t-y_{t-1}.}
\]

Sai phân loại bỏ một phần trend theo mức, đặc biệt khi chuỗi có unit root bậc một. Nếu y_t tăng gần tuyến tính, Δy_t có thể dao động quanh một mức ổn định hơn.

Sai phân không bảo đảm tính dừng. Nếu trend phi tuyến, có mùa vụ hoặc structural break, cần xử lý phù hợp.

### 9.5. Seasonal differencing

Với chu kỳ mùa vụ s:

\[
\boxed{\Delta_s y_t=y_t-y_{t-s}.}
\]

Ví dụ dữ liệu tháng có s=12:

\[
\Delta_{12}y_t=y_t-y_{t-12}.
\]

Sai phân mùa vụ so sánh cùng tháng của hai năm liên tiếp, giúp loại một phần mẫu lặp theo năm. Với dữ liệu ngày, s có thể là 7 nếu chuỗi chỉ có ngày làm việc hoặc 365/366 nếu dùng ngày lịch; cần chọn theo lịch thực tế.

### 9.6. Sai phân kết hợp

Có thể kết hợp sai phân thường và sai phân mùa vụ:

\[
\Delta\Delta_s y_t
=(1-B)(1-B^s)y_t,
\]

trong đó B là toán tử trễ, B y_t = y_(t−1).

Không nên sai phân nhiều lần nếu không cần thiết. Over-differencing có thể:

- Khuếch đại nhiễu.
- Tạo tự tương quan âm ở lag thấp.
- Làm mất thông tin dài hạn.
- Khiến dự báo biến động hơn và khó diễn giải.

Hãy dùng số lần sai phân nhỏ nhất đủ làm chuỗi phù hợp với mô hình đang cân nhắc.

### 9.7. Seasonal adjustment

Nếu mục tiêu là so sánh mức nền giữa các tháng hoặc phát hiện thay đổi xu hướng, có thể loại thành phần mùa vụ:

\[
\tilde y_t=y_t-\hat S_t
\]

cho mô hình cộng, hoặc chia cho seasonal factor trong mô hình nhân.

Seasonal adjustment hữu ích cho phân tích, nhưng khi dự báo phải có cách ước lượng mùa vụ chỉ từ quá khứ và tái áp dụng mùa vụ khi chuyển dự báo về thang gốc.

## 10. Structural break, outlier và thay đổi phương sai

### 10.1. Structural break

Structural break là thay đổi đáng kể trong cơ chế sinh dữ liệu, ví dụ:

- Thay đổi giá hoặc chính sách.
- Thay nền tảng đo lường.
- Mở/đóng cửa thị trường.
- Đại dịch hoặc sự kiện kinh tế lớn.
- Thay đổi cách ghi nhận giao dịch.

Một structural break có thể làm mean, variance, trend hoặc quan hệ tự tương quan thay đổi. Kiểm định dừng tiêu chuẩn có thể bị ảnh hưởng vì chúng giả định một dạng quá trình ổn định trong giai đoạn xét.

Không nên coi structural break là một outlier đơn lẻ. Nếu chế độ mới tiếp tục tồn tại, cần mô hình hóa thay đổi hoặc ưu tiên dữ liệu gần đây theo mục tiêu dự báo.

### 10.2. Outlier

Outlier có thể là:

- Lỗi nhập liệu hoặc cảm biến.
- Sự kiện thật nhưng hiếm.
- Sai lệch do thay đổi quy trình.
- Điểm hợp lệ ở đuôi phân phối.

Trước khi thay thế/xóa, hãy xác minh nguồn dữ liệu và bối cảnh. Nếu là sự kiện thật, có thể giữ lại và thêm biến sự kiện, hoặc dùng mô hình robust.

### 10.3. Heteroskedasticity

Heteroskedasticity là phương sai thay đổi theo thời gian hoặc mức chuỗi. Ví dụ doanh thu tăng thì dao động tuyệt đối cũng lớn hơn. Log hoặc Box–Cox có thể giúp ổn định phương sai trong một số trường hợp; mô hình hóa phương sai riêng có thể cần thiết với chuỗi tài chính.

Ổn định variance không đồng nghĩa với loại bỏ trend hoặc mùa vụ. Cần kiểm tra từng đặc tính riêng.

## 11. Quy trình phân tích trước khi dự báo

Một quy trình có thể áp dụng:

1. **Xác định mục tiêu:** dự báo mức, thay đổi, tốc độ tăng, hay chỉ phân tích cấu trúc?
2. **Kiểm tra timestamp:** sắp xếp thời gian, timezone, duplicate, tần suất và khoảng thiếu.
3. **Vẽ chuỗi gốc:** xem trend, mùa vụ, thay đổi mức, variance và outlier.
4. **Xem lịch nghiệp vụ:** ngày lễ, cuối tuần, sự kiện, thay đổi chính sách.
5. **Ước lượng rolling statistics:** thử nhiều cửa sổ để quan sát mean/variance cục bộ.
6. **Phân rã:** chọn period và thử additive/STL hoặc multiplicative khi phù hợp.
7. **Kiểm tra ACF/PACF:** tìm tự tương quan và dấu hiệu mùa vụ còn lại.
8. **Kiểm định ADF/KPSS:** chọn deterministic terms phù hợp và đọc hai kiểm định cùng nhau.
9. **Biến đổi nếu cần:** log/Box–Cox, detrend, first/seasonal differencing.
10. **Kiểm tra lại:** vẽ và kiểm định chuỗi sau biến đổi; tránh over-differencing.
11. **Chia dữ liệu theo thời gian:** đánh giá bằng rolling/expanding origin, không xáo trộn ngẫu nhiên.
12. **Chọn mô hình và baseline:** naïve, seasonal naïve, exponential smoothing, ARIMA hoặc mô hình học máy theo đặc điểm chuỗi.

Phân tích chuỗi là quy trình lặp. Nếu residual còn trend hoặc mùa vụ, quay lại xem mô hình phân rã hoặc đặc trưng đã bỏ sót gì.

## 12. Thực hành Python: phân tích chuỗi doanh thu tháng

Ví dụ dưới đây tạo một chuỗi doanh thu giả lập có trend tăng, mùa vụ 12 tháng và nhiễu. Mục tiêu là minh họa cách khám phá; dữ liệu tổng hợp không đại diện cho mọi chuỗi thực tế.

### 12.1. Tạo và vẽ chuỗi

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

rng = np.random.default_rng(42)
dates = pd.date_range("2021-01-01", periods=60, freq="MS")

trend = np.linspace(100, 180, len(dates))
seasonal_pattern = np.array(
    [0, -8, -5, 2, 5, 8, 4, 1, 3, 7, 12, 20],
    dtype=float,
)
seasonal = np.tile(seasonal_pattern, 5)
noise = rng.normal(loc=0, scale=5, size=len(dates))

revenue = trend + seasonal + noise
series = pd.Series(revenue, index=dates, name="revenue")

fig, ax = plt.subplots(figsize=(11, 4))
series.plot(ax=ax)
ax.set_title("Doanh thu tháng giả lập")
ax.set_xlabel("Thời gian")
ax.set_ylabel("Doanh thu (đơn vị giả lập)")
plt.tight_layout()
plt.show()
```

Quan sát đồ thị sẽ thấy mức doanh thu tăng dần, đồng thời có mẫu biến động lặp theo tháng trong năm. Nhiễu khiến từng điểm không nằm đúng trên đường trend + seasonal.

### 12.2. Rolling mean và rolling standard deviation

```python
rolling_window = 12

rolling_mean = series.rolling(
    window=rolling_window,
    min_periods=rolling_window,
).mean()

rolling_std = series.rolling(
    window=rolling_window,
    min_periods=rolling_window,
).std()

fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
series.plot(ax=axes[0], alpha=0.5, label="Observed")
rolling_mean.plot(ax=axes[0], label="12-month rolling mean")
axes[0].legend()
axes[0].set_title("Mức trung bình cục bộ")

rolling_std.plot(ax=axes[1], label="12-month rolling std")
axes[1].legend()
axes[1].set_title("Độ biến động cục bộ")
plt.tight_layout()
plt.show()
```

Rolling mean thay đổi theo thời gian là dấu hiệu mean chưa ổn định. Rolling standard deviation cần được diễn giải cùng mức chuỗi: nếu dao động tuyệt đối tăng theo mức doanh thu, có thể cần xem biến đổi log hoặc mô hình variance.

### 12.3. Phân rã bằng STL

```python
from statsmodels.tsa.seasonal import STL

stl = STL(
    series,
    period=12,
    robust=True,
)
decomposition = stl.fit()

fig = decomposition.plot()
fig.set_size_inches(11, 8)
plt.tight_layout()
plt.show()

trend_component = decomposition.trend
seasonal_component = decomposition.seasonal
remainder = decomposition.resid
```

Trong ví dụ, period=12 vì dữ liệu theo tháng và giả định mùa vụ lặp mỗi năm. Nếu chuỗi theo ngày hoặc giờ, cần chọn period theo lịch và mục tiêu. STL là phân rã cộng; với biên độ mùa vụ tỷ lệ theo mức, cân nhắc log trước khi phân rã hoặc phương pháp multiplicative phù hợp.

### 12.4. ADF và KPSS

```python
import warnings
from statsmodels.tsa.stattools import adfuller, kpss

clean_series = series.dropna()

# Có hằng số và xu hướng xác định trong đặc tả kiểm định.
adf_result = adfuller(
    clean_series,
    regression="ct",
    autolag="AIC",
)

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    kpss_result = kpss(
        clean_series,
        regression="ct",
        nlags="auto",
    )

print("ADF statistic:", adf_result[0])
print("ADF p-value:", adf_result[1])
print("ADF lags:", adf_result[2])
print("ADF observations:", adf_result[3])

print("KPSS statistic:", kpss_result[0])
print("KPSS p-value:", kpss_result[1])
print("KPSS lags:", kpss_result[2])
```

Ở đây dùng regression="ct" để kiểm tra unit root hoặc stationarity quanh xu hướng tuyến tính. Nếu chuỗi không có trend xác định, cần cân nhắc đặc tả chỉ có hằng số. ADF và KPSS trên chuỗi còn mùa vụ chưa xử lý có thể khó diễn giải; hãy xem đồ thị, STL và cấu trúc lịch trước khi kết luận.

KPSS có thể phát cảnh báo p-value nằm ngoài bảng giá trị tới hạn của thư viện; điều đó không có nghĩa hàm thất bại. Hãy đọc cảnh báo và báo cáo giới hạn của p-value nếu gặp.

### 12.5. First differencing và seasonal differencing

```python
first_difference = series.diff()
seasonal_difference = series.diff(12)

fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
series.plot(ax=axes[0], title="Original series")
first_difference.plot(ax=axes[1], title="First difference")
seasonal_difference.plot(ax=axes[2], title="12-month seasonal difference")
plt.tight_layout()
plt.show()
```

First difference làm nổi bật thay đổi giữa hai tháng liên tiếp. Seasonal difference so sánh cùng tháng giữa hai năm. Trong chuỗi có cả trend và mùa vụ, có thể cần kết hợp hai phép sai phân; nhưng hãy kiểm tra ACF, rolling statistics và kiểm định sau biến đổi trước khi tăng bậc sai phân.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Xem mọi dao động là mùa vụ | Nhầm nhiễu hoặc chu kỳ dài hạn với mẫu lặp lịch | Kiểm tra độ dài và sự lặp lại qua nhiều chu kỳ |
| Coi mọi điểm bất thường là lỗi | Xóa sự kiện thật hoặc structural break | Điều tra nguồn và bối cảnh trước khi xử lý |
| Dùng centered moving average làm feature dự báo | Rò rỉ giá trị tương lai | Dùng trailing window hoặc tính feature theo từng forecast origin |
| Chọn additive/multiplicative theo cảm tính | Seasonal component và residual khó diễn giải | So biên độ theo mức chuỗi, xem thang log và residual |
| Dùng STL mà không xác định đúng period | Tách sai mùa vụ | Chọn period theo tần suất và lịch thực tế |
| Cho rằng STL xử lý mọi missing/outlier | Phân rã sai hoặc lỗi khi fit | Xử lý missing có căn cứ, dùng robust và kiểm tra dữ liệu |
| Xem ADF p-value lớn là bằng chứng chắc chắn không dừng | Nhầm “không bác bỏ” với “chấp nhận H0” | Đọc giả thuyết gốc và kết hợp KPSS/đồ thị |
| Xem KPSS p-value lớn là chứng minh dừng | Bỏ qua thiếu lực kiểm định | Diễn giải là chưa đủ bằng chứng bác bỏ stationarity |
| Không chọn đúng deterministic terms | Kiểm định sai dạng trend/constant | Chọn regression theo cấu trúc chuỗi |
| Sai phân nhiều lần | Khuếch đại nhiễu, mất thông tin | Dùng bậc sai phân nhỏ nhất cần thiết |
| Bỏ qua seasonal differencing | Tự tương quan mùa vụ còn lại | Kiểm tra ACF ở các lag mùa vụ |
| Fit biến đổi trên toàn bộ chuỗi trước khi backtest | Leakage từ tương lai | Fit tham số biến đổi trong từng train fold |
| Xáo trộn ngẫu nhiên dữ liệu thời gian | Train chứa thông tin tương lai | Dùng temporal split và rolling-origin evaluation |

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Nhận diện thành phần

Một cửa hàng ghi nhận doanh thu theo tháng trong sáu năm:

- Doanh thu nền tăng dần qua các năm.
- Tháng 12 thường cao hơn các tháng khác.
- Có một lần tăng đột biến do chiến dịch quảng cáo.
- Một số tháng có biến động ngẫu nhiên quanh mức thông thường.

Hãy phân loại các hiện tượng thành trend, seasonality, event/outlier và noise. Giải thích vì sao không nên xóa ngay điểm tăng do quảng cáo.

### Bài 2 — Chọn additive hay multiplicative

Chuỗi A có mức nền tăng từ 100 lên 300, nhưng mùa cao điểm luôn cao hơn khoảng 20 đơn vị. Chuỗi B có mức nền tăng từ 100 lên 300, và mùa cao điểm thường cao hơn khoảng 20% so với mức thông thường.

1. Đề xuất mô hình phân rã cho mỗi chuỗi.
2. Chuỗi nào có thể cân nhắc log transformation?
3. Nêu điều kiện cần chú ý trước khi dùng mô hình nhân.

### Bài 3 — Đọc ADF và KPSS

Một chuỗi có kết quả:

- ADF p-value = 0,21.
- KPSS p-value = 0,01.

1. Giả thuyết gốc của mỗi kiểm định là gì?
2. Kết quả này gợi ý điều gì?
3. Nêu ít nhất ba kiểm tra tiếp theo trước khi sai phân.

### Bài 4 — Chọn phép sai phân

Bạn có dữ liệu doanh số theo tháng, có trend tăng và mùa vụ 12 tháng.

1. Viết công thức first difference.
2. Viết công thức seasonal difference.
3. Viết công thức kết hợp.
4. Vì sao cần tránh sai phân quá mức?

### Bài 5 — Kiểm tra residual

Sau khi phân rã STL, residual vẫn có đỉnh ACF rõ ở lag 12 và có một số outlier lớn.

Hãy nêu các giả thuyết có thể xảy ra và cách điều tra. Có nên kết luận residual là white noise không?

### Bài 6 — Thiết kế quy trình dự báo

Một nền tảng có dữ liệu lượt truy cập theo giờ trong hai năm. Mục tiêu là dự báo tải cho 24 giờ tiếp theo.

Đề xuất:

1. Cách xác định tần suất, khoảng thiếu và timezone.
2. Cách kiểm tra trend, mùa vụ theo giờ/ngày/tuần và outlier.
3. Period hoặc nhiều chu kỳ cần xem xét.
4. Cách chia train/validation/test theo thời gian.
5. Những rolling feature nào có thể dùng mà không leakage.
6. Cách kiểm tra residual sau khi fit baseline.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Xu hướng tăng nền là trend; tháng 12 cao lặp lại qua các năm là seasonality; đợt tăng do chiến dịch là event/outlier có nguyên nhân; dao động nhỏ không giải thích được là noise. Không xóa sự kiện quảng cáo vì nó có thể là tín hiệu thật và có thể được mô hình hóa bằng biến sự kiện nếu biết lịch chiến dịch.

**Bài 2.** Chuỗi A phù hợp mô hình additive vì biên độ mùa vụ tuyệt đối gần cố định. Chuỗi B phù hợp mô hình multiplicative hoặc log-additive vì biên độ tăng theo tỷ lệ. Có thể dùng log cho chuỗi dương. Mô hình nhân yêu cầu các giá trị phù hợp, thường dương; cần xử lý 0/âm có căn cứ.

**Bài 3.** ADF có H0 là unit root; p=0,21 nên chưa bác bỏ H0. KPSS có H0 là dừng quanh mức/xu hướng theo regression đã chọn; p=0,01 nên bác bỏ H0. Hai kết quả cùng gợi ý không dừng theo đặc tả. Cần kiểm tra đồ thị, trend/mùa vụ, structural break, outlier, deterministic terms và số lag trước khi chọn phép biến đổi.

**Bài 4.** First difference: Δy_t=y_t−y_(t−1). Seasonal difference: Δ_12 y_t=y_t−y_(t−12). Kết hợp: (1−B)(1−B^12)y_t. Sai phân quá mức khuếch đại nhiễu, gây tự tương quan âm và làm mất thông tin dài hạn.

**Bài 5.** Đỉnh lag 12 gợi ý seasonal pattern chưa được STL loại hết, period hoặc seasonal window chưa phù hợp, hoặc có mùa vụ thứ hai. Outlier có thể là sự kiện thật, lỗi đo lường hoặc residual đuôi phân phối. Kiểm tra lịch, đồ thị residual, ACF theo mùa vụ và nguồn sự kiện. Không thể kết luận white noise khi còn tự tương quan rõ.

**Bài 6.** Chuẩn hóa timezone và tạo lưới giờ; phân biệt giờ không có truy cập với giờ thiếu logging. Kiểm tra trend, chu kỳ 24 giờ và 168 giờ, ngày trong tuần, ngày lễ và thay đổi mùa. Dùng temporal split hoặc rolling origin, giữ test cuối độc lập. Rolling mean/lag chỉ dùng timestamp trước thời điểm dự báo; khi dự báo 24 bước, không dùng giá trị thực tế tương lai trong feature. Fit baseline seasonal naïve hoặc mô hình phù hợp, sau đó xem residual theo thời gian, ACF và metric trên từng horizon.

</details>

## Tổng kết

- Chuỗi thời gian có thể gồm trend, seasonality, cycle và residual/noise; cần phân biệt mẫu lặp theo lịch với chu kỳ dài hạn không cố định.
- Additive decomposition phù hợp khi biên độ mùa vụ tuyệt đối gần ổn định; multiplicative phù hợp khi biên độ thay đổi theo mức chuỗi và thường yêu cầu dữ liệu dương.
- Moving average, EMA, rolling statistics và STL giúp khám phá cấu trúc, nhưng centered windows không được dùng làm feature dự báo tại cùng thời điểm vì chứa thông tin tương lai.
- Weak stationarity yêu cầu mean và variance không đổi, autocovariance chỉ phụ thuộc lag. Không phải mọi mô hình dự báo đều yêu cầu chuỗi gốc dừng.
- ADF có H0 unit root; KPSS có H0 stationarity. Đọc hai kiểm định cùng đồ thị, deterministic terms, lag và khả năng structural break.
- Log/Box–Cox, detrending, first differencing và seasonal differencing là các phép biến đổi khác nhau; dùng mức tối thiểu cần thiết và kiểm tra lại sau biến đổi.
- Residual còn trend, mùa vụ hoặc autocorrelation cho thấy cấu trúc có thể chưa được mô hình hóa hết.
- Phân tích chuỗi phải tôn trọng thứ tự thời gian. Chia dữ liệu, fit preprocessing và tạo rolling features theo thời điểm để tránh leakage.

Phân tích xu hướng, mùa vụ, nhiễu và tính dừng giúp hiểu dữ liệu trước khi dự báo. Mục tiêu không phải làm cho mọi chuỗi trở nên dừng bằng mọi giá, mà là nhận diện đúng cấu trúc, chọn phép biến đổi có căn cứ và xây dựng mô hình phù hợp với cách dữ liệu được tạo ra.
