# Thiết lập baseline naive và seasonal naive

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của baseline trong bài toán dự báo chuỗi thời gian.
2. Thiết lập naive forecast bằng cách dùng giá trị quan sát gần nhất làm dự báo cho các bước tương lai.
3. Thiết lập seasonal naive bằng cách lặp lại giá trị ở cùng vị trí của chu kỳ gần nhất.
4. Chọn độ dài mùa vụ phù hợp với tần suất lấy mẫu và chu kỳ của dữ liệu.
5. Tạo forecast theo nhiều horizon và đánh giá riêng từng horizon.
6. Dùng temporal split và rolling-origin backtesting để so sánh baseline công bằng.
7. Diễn giải MAE, RMSE, MASE, sMAPE và các giới hạn của MAPE.
8. Nhận biết trường hợp baseline không phù hợp như dữ liệu có trend mạnh, mùa vụ thay đổi, dữ liệu gián đoạn hoặc nhiều mùa vụ.

Bài thuộc chương **Chuỗi thời gian** của module **AI_MACHINE_LEARNING**. Trước khi xây dựng mô hình dự báo phức tạp, cần có một baseline đơn giản để trả lời câu hỏi: mô hình mới có thực sự dự báo tốt hơn những gì có thể suy ra từ lịch sử gần nhất hay không? Hai baseline cơ bản là **naive** và **seasonal naive**. Chúng ít tham số, dễ tái lập, nhưng là mốc so sánh quan trọng cho nhu cầu, doanh thu, lưu lượng truy cập, số lượt đăng ký và nhiều chuỗi thời gian khác.

## 1. Vì sao cần baseline dự báo?

Baseline là phương pháp đơn giản dùng làm mốc tham chiếu. Nếu một mô hình phức tạp không vượt được baseline trên cùng dữ liệu và cùng cách đánh giá, chi phí vận hành của mô hình phức tạp có thể chưa được biện minh.

Baseline giúp:

- Kiểm tra dữ liệu và quy trình tạo forecast.
- Phát hiện lỗi chia tập hoặc rò rỉ dữ liệu tương lai.
- Đặt mức chất lượng tối thiểu cho mô hình mới.
- So sánh các horizon dự báo.
- Tạo phương án dự phòng khi mô hình chính lỗi hoặc chưa có đủ dữ liệu.
- Cung cấp dự báo dễ giải thích cho các nhóm vận hành.

Ví dụ, một cửa hàng cần dự báo số đơn hàng mỗi ngày. Một mô hình machine learning có thể dùng khuyến mãi, giá, thời tiết và lịch nghỉ. Trước tiên, cần so sánh mô hình đó với dự báo đơn giản: ngày mai bằng hôm nay, hoặc thứ Hai tuần tới bằng thứ Hai tuần này.

## 2. Ký hiệu và thời điểm dự báo

Gọi chuỗi thời gian là:

\[
y_1,y_2,\ldots,y_T,
\]

trong đó \(y_t\) là giá trị quan sát tại thời điểm \(t\).

Tại thời điểm dự báo \(T\):

- **Forecast origin:** thời điểm cuối cùng đã có dữ liệu quan sát, ký hiệu \(T\).
- **Horizon \(h\):** số bước thời gian cần dự báo sau origin.
- **Forecast:** giá trị dự báo cho thời điểm \(T+h\), ký hiệu \(\hat y_{T+h\mid T}\).
- **Season length \(m\):** số bước trong một chu kỳ mùa vụ.

Ví dụ:

- Dữ liệu theo ngày, dự báo 7 ngày tiếp theo: horizon \(h=7\).
- Dữ liệu theo giờ, dự báo 24 giờ tiếp theo: horizon \(h=24\).
- Dữ liệu theo tháng, dự báo 12 tháng tiếp theo: horizon \(h=12\).

Mọi dự báo tại origin \(T\) chỉ được dùng dữ liệu có timestamp không vượt quá \(T\). Đây là nguyên tắc quan trọng nhất để tránh leakage.

## 3. Naive forecast — dự báo bằng giá trị cuối cùng

Naive forecast giả định giá trị gần nhất tiếp tục được giữ nguyên trong tương lai:

\[
\boxed{\hat y_{T+h\mid T}=y_T,\quad h=1,2,\ldots,H.}
\]

Trong đó \(H\) là horizon tối đa cần dự báo.

Ví dụ, số lượt truy cập trong 5 ngày gần nhất là:

\[
120,\ 135,\ 128,\ 140,\ 132.
\]

Tại cuối ngày thứ 5, naive forecast cho 3 ngày tiếp theo là:

\[
\hat y_6=132,\quad \hat y_7=132,\quad \hat y_8=132.
\]

### Khi nào naive hoạt động tốt?

- Chuỗi có tính liên tục cao và thay đổi chậm.
- Giá trị hiện tại là tín hiệu mạnh nhất cho tương lai gần.
- Chuỗi gần giống random walk.
- Không có mùa vụ rõ ràng hoặc mục tiêu là dự báo rất ngắn hạn.

Ví dụ: dự báo giá trị cảm biến trong thời gian ngắn, số dư tài khoản hoặc một đại lượng có mức thay đổi nhỏ giữa các bước.

### Hạn chế

- Không mô hình hóa trend.
- Không nhận biết ngày trong tuần, tháng trong năm hoặc chu kỳ lặp.
- Nếu giá trị cuối cùng là ngoại lệ, forecast có thể bị kéo lệch.
- Sai số thường tăng khi horizon dài.

Naive rất đơn giản nhưng không phải lúc nào cũng yếu. Với chuỗi gần random walk, đây có thể là baseline khó vượt.

## 4. Seasonal naive — lặp lại chu kỳ gần nhất

Seasonal naive giả định mẫu mùa vụ gần nhất sẽ lặp lại. Thay vì luôn dùng \(y_T\), ta dùng giá trị đã quan sát ở cùng vị trí mùa vụ.

Với chu kỳ dài \(m\), công thức cho horizon bất kỳ là:

\[
\boxed{
\hat y_{T+h\mid T}
=y_{T+h-m\lceil h/m\rceil}.
}
\]

Ý nghĩa:

- Với \(1\le h\le m\), dùng giá trị ở cùng vị trí của chu kỳ vừa kết thúc.
- Nếu \(h>m\), tiếp tục lặp lại chu kỳ gần nhất theo vị trí tương ứng.

### Ví dụ dữ liệu theo ngày có mùa vụ tuần

Giả sử số đơn hàng của 7 ngày gần nhất là:

| Thứ | Số đơn |
|---|---:|
| Thứ Hai | 80 |
| Thứ Ba | 95 |
| Thứ Tư | 100 |
| Thứ Năm | 110 |
| Thứ Sáu | 130 |
| Thứ Bảy | 160 |
| Chủ Nhật | 120 |

Nếu dự báo 7 ngày tiếp theo và chu kỳ tuần là \(m=7\), seasonal naive lặp lại đúng các giá trị này theo thứ tự. Dự báo cho Thứ Hai tiếp theo là 80, Thứ Ba là 95, và tiếp tục như vậy.

### Ví dụ dữ liệu theo tháng có mùa vụ năm

Nếu dữ liệu là doanh thu theo tháng và có chu kỳ 12 tháng, seasonal naive dùng doanh thu của cùng tháng năm trước:

\[
\hat y_{T+1\mid T}=y_{T-11},
\qquad
\hat y_{T+12\mid T}=y_T.
\]

Khi dự báo nhiều hơn một năm, mẫu 12 tháng gần nhất tiếp tục được lặp lại.

## 5. Chọn season length

Season length \(m\) là số quan sát trong một chu kỳ, không phải số ngày lịch của chu kỳ.

| Tần suất dữ liệu | Chu kỳ thường gặp | \(m\) |
|---|---|---:|
| Theo giờ | Một ngày | 24 |
| Theo giờ | Một tuần | 168 |
| Theo ngày | Một tuần | 7 |
| Theo tuần | Một năm xấp xỉ | 52 |
| Theo tháng | Một năm | 12 |
| Theo quý | Một năm | 4 |

Các giá trị trên là ví dụ phổ biến, không phải quy tắc cho mọi chuỗi. Cần dựa vào lịch hoạt động thực tế:

- Cửa hàng có thể đóng cửa một ngày trong tuần.
- Dữ liệu theo giờ có thể có cả chu kỳ ngày và tuần.
- Dữ liệu theo tháng có thể chịu ảnh hưởng ngày lễ thay đổi theo năm.
- Dữ liệu theo tuần không chia hết chính xác cho năm dương lịch.

### Không nhầm chu kỳ với tần suất lấy mẫu

Nếu có một quan sát mỗi ngày, chu kỳ tuần có \(m=7\). Nếu có một quan sát mỗi giờ, chu kỳ ngày có \(m=24\), còn chu kỳ tuần có \(m=168\).

Nếu dữ liệu thiếu timestamp hoặc lấy mẫu không đều, chỉ số hàng trong bảng có thể không còn đại diện cho khoảng thời gian cố định. Cần chuẩn hóa tần suất trước khi áp dụng seasonal naive.

## 6. Chọn giữa naive và seasonal naive

| Đặc điểm chuỗi | Baseline nên thử đầu tiên | Lý do |
|---|---|---|
| Không có mùa vụ rõ, giá trị hiện tại bám sát tương lai | Naive | Giá trị cuối là mốc hợp lý |
| Mẫu theo tuần lặp ổn định | Seasonal naive với \(m=7\) nếu dữ liệu ngày | Giữ cấu trúc thứ trong tuần |
| Mẫu theo năm lặp ổn định | Seasonal naive với chu kỳ năm | Giữ hiệu ứng tháng/quý |
| Có trend mạnh | Cả hai làm mốc; cần thêm baseline có trend | Hai phương pháp không ngoại suy trend |
| Mùa vụ thay đổi nhanh | So sánh nhiều cửa sổ/chu kỳ | Chu kỳ gần nhất có thể không đại diện |
| Dữ liệu gián đoạn hoặc nhiều số 0 | Cần phân tích riêng | Một chu kỳ gần nhất có thể không phản ánh nhu cầu |

Không nên chọn seasonal naive chỉ vì dữ liệu có tần suất theo ngày hoặc tháng. Cần có bằng chứng về mẫu lặp lại ở đúng chu kỳ.

## 7. Trend và giới hạn của hai baseline

Naive giữ nguyên mức cuối cùng. Seasonal naive giữ nguyên mẫu của mùa vụ gần nhất. Cả hai không ngoại suy xu hướng tăng hoặc giảm.

Ví dụ, doanh thu tăng đều qua nhiều tháng:

| Tháng | Doanh thu |
|---|---:|
| 1 | 100 |
| 2 | 110 |
| 3 | 120 |
| 4 | 130 |

Naive dự báo tháng 5 là 130. Seasonal naive với \(m=12\) cần đủ lịch sử một chu kỳ; nếu chưa có, không thể áp dụng đúng cách.

Nếu trend rõ, có thể bổ sung một baseline drift ở bước nghiên cứu tiếp theo. Drift ngoại suy mức thay đổi trung bình trong quá khứ, nhưng đó là một baseline khác và cũng cần được đánh giá bằng temporal backtesting. Không nên sửa công thức naive để âm thầm đưa trend vào.

## 8. Dự báo nhiều bước (multi-step forecast)

Naive và seasonal naive đều có thể tạo dự báo cho nhiều bước tương lai trong một lần:

- Naive lặp giá trị cuối cùng cho mọi horizon.
- Seasonal naive lặp chu kỳ gần nhất.

Với horizon dài, sai số có thể tăng do:

- Mức chuỗi thay đổi.
- Trend hoặc mùa vụ biến động.
- Có sự kiện đặc biệt không xuất hiện trong chu kỳ trước.
- Các yếu tố bên ngoài như khuyến mãi, thời tiết hoặc ngày nghỉ.

Nên báo metric theo từng horizon, ví dụ \(h=1\), \(h=7\), \(h=14\), thay vì chỉ lấy trung bình toàn bộ bước dự báo. Một baseline có thể tốt ở ngày kế tiếp nhưng kém khi dự báo 4 tuần.

## 9. Chuẩn bị chuỗi thời gian trước khi tạo baseline

Trước khi forecast, cần:

1. Sắp xếp dữ liệu theo timestamp tăng dần.
2. Xử lý timestamp trùng lặp theo quy tắc nghiệp vụ.
3. Xác định timezone và lịch làm việc.
4. Đưa dữ liệu về tần suất đều nếu phương pháp yêu cầu.
5. Xác định cách xử lý timestamp bị thiếu.
6. Kiểm tra giá trị thiếu, ngoại lệ và thay đổi định nghĩa metric.

### Timestamp trùng lặp

Nếu có nhiều giao dịch trong cùng ngày nhưng mục tiêu là số đơn/ngày, cần aggregate theo ngày trước khi dự báo. Nếu mục tiêu là tổng doanh thu/ngày, dùng phép cộng; nếu mục tiêu là giá trung bình, dùng trung bình có trọng số phù hợp.

### Timestamp bị thiếu

Không tự động forward-fill mọi khoảng trống. Một ngày không có giao dịch có thể là giá trị 0 hợp lệ; một ngày thiếu do lỗi thu thập lại là missing data. Hai trường hợp cần xử lý khác nhau.

### Ngày nghỉ và lịch hoạt động

Nếu cửa hàng đóng cửa Chủ Nhật, giá trị 0 có thể là cấu trúc lịch. Seasonal naive với \(m=7\) có thể giữ được mẫu đó nếu lịch không thay đổi. Nếu ngày nghỉ lễ thay đổi theo lịch, chu kỳ cố định không đủ để mô tả mọi hiệu ứng.

## 10. Chia train, validation và test theo thời gian

Không dùng random split thông thường cho chuỗi thời gian nếu mục tiêu là dự báo tương lai. Random split có thể để quan sát tương lai nằm trong train và quan sát quá khứ nằm trong test.

Một cách chia:

| Tập | Khoảng thời gian | Vai trò |
|---|---|---|
| Train | Giai đoạn cũ nhất | Tạo baseline và ước lượng tham số cần thiết |
| Validation | Giai đoạn tiếp theo | Chọn season length, horizon và chính sách |
| Test | Giai đoạn mới nhất | Đánh giá cuối sau khi đã khóa lựa chọn |

Tại mỗi forecast origin, chỉ dùng dữ liệu đã có đến thời điểm đó. Nếu đánh giá lịch sử tại nhiều origin, phải tính lại forecast từ đúng prefix dữ liệu ở từng origin.

## 11. Rolling-origin backtesting

Rolling-origin backtesting mô phỏng việc hệ thống phát hành dự báo nhiều lần trong quá khứ:

1. Chọn một origin đầu tiên đủ dữ liệu train.
2. Fit hoặc thiết lập baseline trên dữ liệu đến origin.
3. Dự báo \(H\) bước tiếp theo.
4. So sánh với giá trị thực.
5. Dời origin về phía trước theo step đã chọn.
6. Lặp lại và tổng hợp sai số.

~~~text
Origin 1: [ Train -------- ] [ Forecast ]
Origin 2: [ Train ------------ ] [ Forecast ]
Origin 3: [ Train ---------------- ] [ Forecast ]
Origin 4: [ Train -------------------- ] [ Forecast ]
                         thời gian ---->
~~~

Với expanding window, tập train tăng dần. Với sliding window, chỉ giữ một cửa sổ lịch sử cố định. Naive/seasonal naive không cần huấn luyện tham số như mô hình học máy, nhưng vẫn cần được tính lại tại từng origin để bảo đảm không dùng dữ liệu tương lai.

### Chọn step

- Step = 1: mô phỏng cập nhật dự báo ở mọi thời điểm, nhiều origin nhưng các cửa sổ test chồng lấp.
- Step = horizon: các cửa sổ test ít chồng lấp hơn, số lần đánh giá ít hơn.
- Step theo lịch vận hành: ví dụ cập nhật forecast mỗi tuần hoặc mỗi tháng.

Chọn step theo cách mô hình sẽ được sử dụng thật và ghi rõ trong báo cáo.

## 12. Metric đánh giá dự báo

Gọi \(y_t\) là thực tế, \(\hat y_t\) là dự báo và \(N\) là số điểm được đánh giá.

### MAE

\[
MAE=\frac{1}{N}\sum_{t=1}^{N}|y_t-\hat y_t|.
\]

MAE dễ diễn giải theo đơn vị gốc và ít nhạy với sai số cực lớn hơn RMSE.

### RMSE

\[
RMSE=\sqrt{\frac{1}{N}\sum_{t=1}^{N}(y_t-\hat y_t)^2}.
\]

RMSE phạt mạnh các sai số lớn. Nếu một số dự báo lệch rất nhiều gây chi phí cao, RMSE có thể hữu ích.

### MAPE

\[
MAPE=\frac{100\%}{N}
\sum_{t=1}^{N}
\left|\frac{y_t-\hat y_t}{y_t}\right|.
\]

MAPE không xác định khi \(y_t=0\) và có thể rất lớn khi thực tế gần 0. Không nên dùng MAPE một cách máy móc cho chuỗi có số 0 hoặc giá trị nhỏ.

### sMAPE

Một dạng thường dùng:

\[
sMAPE=\frac{100\%}{N}
\sum_{t=1}^{N}
\frac{2|y_t-\hat y_t|}
{|y_t|+|\hat y_t|}.
\]

Nếu cả thực tế và dự báo đều bằng 0, cần quy ước đóng góp của điểm đó là 0. sMAPE giảm một số vấn đề của MAPE nhưng vẫn có thể khó diễn giải và có nhiều biến thể công thức.

## 13. MASE — so sánh với sai số naive trong train

Mean Absolute Scaled Error (MASE) chuẩn hóa MAE của forecast bằng MAE của baseline naive tính trên train.

Với chuỗi không mùa vụ:

\[
MASE=
\frac{
\frac{1}{N}\sum |y_t-\hat y_t|
}{
\frac{1}{T-1}\sum_{t=2}^{T}|y_t-y_{t-1}|
}.
\]

Với chuỗi mùa vụ có chu kỳ \(m\):

\[
\boxed{
MASE_m=
\frac{
\frac{1}{N}\sum |y_t-\hat y_t|
}{
\frac{1}{T-m}\sum_{t=m+1}^{T}|y_t-y_{t-m}|
}.
}
\]

Diễn giải:

- MASE < 1: MAE test nhỏ hơn sai số naive một bước trên train theo mẫu số đã chọn.
- MASE = 1: bằng mức tham chiếu đó.
- MASE > 1: kém hơn mức tham chiếu.

Mẫu số phải được tính chỉ từ train của từng origin, không dùng test. Với chuỗi hằng số, mẫu số có thể bằng 0; cần báo MASE không xác định hoặc chọn metric khác, không tự thêm hằng số tùy tiện.

Khi so sánh seasonal naive, có thể dùng seasonal scaling với lag \(m\). Cần ghi rõ cách scale để người đọc hiểu baseline tham chiếu là naive một bước hay seasonal naive.

## 14. Đánh giá theo horizon

Không nên gộp tất cả horizon vào một metric nếu chất lượng thay đổi theo thời gian dự báo.

Ví dụ bảng:

| Horizon | Naive MAE | Seasonal naive MAE | Mô hình mới MAE |
|---:|---:|---:|---:|
| 1 | Đo | Đo | Đo |
| 7 | Đo | Đo | Đo |
| 14 | Đo | Đo | Đo |
| 28 | Đo | Đo | Đo |

Bảng là mẫu ghi số đo, không phải kết quả giả định. Nó giúp xác định:

- Baseline nào tốt cho dự báo ngắn hạn.
- Seasonal naive có lợi thế ở horizon trùng chu kỳ không.
- Mô hình mới có cải thiện ổn định hay chỉ tốt ở một vài bước.
- Horizon nào cần ưu tiên theo quyết định nghiệp vụ.

## 15. Nhiều chuỗi thời gian

Trong thực tế, có thể cần dự báo cho hàng trăm cửa hàng, sản phẩm hoặc thiết bị.

Các cách tổng hợp:

- **Micro average:** gộp mọi điểm dự báo rồi tính metric; chuỗi dài hoặc có nhiều quan sát có trọng số lớn hơn.
- **Macro average:** tính metric riêng cho từng chuỗi rồi lấy trung bình; mỗi chuỗi có trọng số ngang nhau.
- **Weighted average:** gán trọng số theo doanh thu, số lượng, mức độ quan trọng hoặc chi phí nghiệp vụ.

Không chỉ báo một metric tổng nếu các chuỗi khác nhau lớn về quy mô. Nên xem phân phối lỗi theo nhóm, số chuỗi mà baseline mới tốt hơn và các chuỗi có lỗi nghiêm trọng.

### Chuỗi ngắn hơn season length

Nếu chuỗi chưa có đủ \(m\) quan sát, seasonal naive không có đủ một mùa vụ gần nhất. Có thể:

- Dùng naive làm fallback.
- Dùng baseline theo nhóm hoặc mùa vụ chung nếu có căn cứ.
- Chờ thêm dữ liệu trước khi dùng seasonal naive.

Không tự lặp một phần mùa vụ thiếu rồi coi như chu kỳ đầy đủ.

## 16. Khoảng dự báo và bất định

Naive và seasonal naive thường được dùng như dự báo điểm, nhưng hệ thống thực tế cũng cần hiểu bất định.

### Naive

Với giả định chuỗi là random walk có sai phân độc lập, phương sai sai số dự báo có thể tăng theo horizon. Nếu sai phân có độ lệch chuẩn \(\sigma\), một xấp xỉ cho độ lệch chuẩn sai số ở horizon \(h\) là:

\[
\sigma_h\approx\sigma\sqrt h.
\]

Đây là kết quả dựa trên giả định cụ thể; không phải bảo đảm cho chuỗi có tự tương quan, phương sai thay đổi hoặc drift.

### Seasonal naive

Có thể ước lượng phân phối sai số từ các sai khác mùa vụ trong train:

\[
e_t=y_t-y_{t-m}.
\]

Hoặc dùng residuals từ rolling-origin backtesting để xây dựng khoảng dự báo thực nghiệm. Cần tránh dùng residual của test để tạo khoảng dự báo rồi lại báo chất lượng trên chính test đó.

### Không nhầm khoảng dự báo với khoảng tin cậy trung bình

Forecast interval mô tả phạm vi có thể của giá trị tương lai, không chỉ độ bất định của ước lượng trung bình. Khoảng dự báo cần rộng hơn khi bất định của quan sát tương lai lớn.

## 17. Các tình huống cần thận trọng

### Mùa vụ thay đổi

Nếu hành vi thứ trong tuần hoặc mùa vụ năm thay đổi, seasonal naive từ chu kỳ gần nhất có thể không đại diện. Cần so sánh nhiều chu kỳ lịch sử và đánh giá theo thời gian.

### Nhiều mùa vụ

Dữ liệu theo giờ có thể có chu kỳ ngày (24) và tuần (168). Seasonal naive với một \(m\) chỉ lặp một chu kỳ. Có thể đánh giá riêng các chu kỳ hoặc dùng mô hình hỗ trợ multiple seasonality ở bước tiếp theo.

### Sự kiện đặc biệt

Ngày lễ, chiến dịch, khuyến mãi hoặc sự cố có thể khiến chu kỳ gần nhất không lặp lại. Baseline không có thông tin sự kiện tương lai nếu không được bổ sung quy tắc hoặc biến ngoại sinh.

### Intermittent demand

Nhu cầu có nhiều số 0 và chỉ phát sinh lẻ tẻ. Naive có thể dự báo 0 liên tục sau một khoảng không bán; seasonal naive có thể lặp một đợt bán hàng bất thường. Cần đánh giá theo mục tiêu tồn kho và cân nhắc baseline chuyên biệt.

### Thay đổi định nghĩa dữ liệu

Nếu cách ghi nhận đơn hàng, người dùng hoạt động hoặc doanh thu thay đổi, baseline có thể dự báo sai dù công thức được triển khai đúng. Cần kiểm tra data quality và các điểm gãy cấu trúc.

## 18. Ví dụ Python: tạo naive và seasonal naive

Ví dụ sau giả định dữ liệu đã được sắp xếp theo thời gian, có tần suất đều và không còn giá trị thiếu. Hàm trả về mảng dự báo theo đúng thứ tự horizon.

~~~python
import numpy as np
import pandas as pd

def naive_forecast(y_train, horizon):
    values = np.asarray(y_train, dtype=float)
    if values.ndim != 1 or len(values) == 0:
        raise ValueError("y_train must be a non-empty 1D series.")
    if not np.isfinite(values).all():
        raise ValueError("Resolve missing/non-finite values first.")
    if horizon <= 0:
        raise ValueError("horizon must be positive.")

    return np.repeat(values[-1], horizon)


def seasonal_naive_forecast(y_train, horizon, season_length):
    values = np.asarray(y_train, dtype=float)
    if values.ndim != 1 or len(values) == 0:
        raise ValueError("y_train must be a non-empty 1D series.")
    if not np.isfinite(values).all():
        raise ValueError("Resolve missing/non-finite values first.")
    if horizon <= 0:
        raise ValueError("horizon must be positive.")
    if season_length <= 0 or len(values) < season_length:
        raise ValueError("Need at least one complete season.")

    last_season = values[-season_length:]
    return np.resize(last_season, horizon)


# Ví dụ: dữ liệu ngày, chu kỳ tuần.
y = pd.Series(
    [80, 95, 100, 110, 130, 160, 120,
     84, 98, 105, 115, 135, 165, 125,
     82, 96, 103, 112, 132, 162, 122],
    index=pd.date_range("2026-09-01", periods=21, freq="D"),
    name="orders",
)

horizon = 7
train = y.iloc[:-horizon]
actual = y.iloc[-horizon:]

naive_pred = naive_forecast(train, horizon)
seasonal_pred = seasonal_naive_forecast(
    train,
    horizon,
    season_length=7,
)

forecast_table = pd.DataFrame(
    {
        "actual": actual.to_numpy(),
        "naive": naive_pred,
        "seasonal_naive": seasonal_pred,
    },
    index=actual.index,
)
print(forecast_table)
~~~

Trong ví dụ, tập train kết thúc trước 7 ngày test. Seasonal naive lấy 7 quan sát cuối của train và lặp chúng cho 7 ngày cần dự báo. Không dùng 7 giá trị test để tạo forecast.

## 19. Ví dụ Python: rolling-origin backtesting

Đoạn mã sau đánh giá hai baseline qua nhiều forecast origin với expanding window. Dữ liệu đầu vào phải là chuỗi đã làm sạch và có index thời gian tăng dần.

~~~python
import numpy as np
import pandas as pd

def rolling_origin_backtest(
    y,
    min_train_size,
    horizon,
    step,
    season_length,
):
    if y.isna().any():
        raise ValueError("Handle missing observations before backtesting.")
    if not y.index.is_monotonic_increasing:
        raise ValueError("Time index must be sorted.")
    if min_train_size < season_length:
        raise ValueError("Initial train must contain one full season.")
    if horizon <= 0 or step <= 0:
        raise ValueError("horizon and step must be positive.")

    rows = []
    for origin in range(
        min_train_size,
        len(y) - horizon + 1,
        step,
    ):
        train = y.iloc[:origin].to_numpy(dtype=float)
        actual = y.iloc[origin:origin + horizon].to_numpy(dtype=float)

        pred_naive = naive_forecast(train, horizon)
        pred_seasonal = seasonal_naive_forecast(
            train,
            horizon,
            season_length,
        )

        for h in range(horizon):
            rows.append({
                "origin": y.index[origin - 1],
                "target_time": y.index[origin + h],
                "horizon": h + 1,
                "actual": actual[h],
                "naive": pred_naive[h],
                "seasonal_naive": pred_seasonal[h],
            })

    return pd.DataFrame(rows)


backtest = rolling_origin_backtest(
    y=y,
    min_train_size=14,
    horizon=3,
    step=3,
    season_length=7,
)

backtest["naive_abs_error"] = (
    backtest["actual"] - backtest["naive"]
).abs()
backtest["seasonal_abs_error"] = (
    backtest["actual"] - backtest["seasonal_naive"]
).abs()

summary = backtest.groupby("horizon").agg(
    naive_mae=("naive_abs_error", "mean"),
    seasonal_naive_mae=("seasonal_abs_error", "mean"),
)
print(summary)
~~~

Trong ví dụ, mỗi origin dùng prefix dữ liệu đến thời điểm đó. Với dữ liệu lớn hoặc nhiều chuỗi, cần lưu kết quả theo origin và series_id để có thể phân tích lỗi theo nhóm.

## 20. Ví dụ Python: MAE, RMSE, sMAPE và MASE

~~~python
import numpy as np

def forecast_metrics(y_true, y_pred, y_train, season_length=1):
    actual = np.asarray(y_true, dtype=float)
    predicted = np.asarray(y_pred, dtype=float)
    train = np.asarray(y_train, dtype=float)

    if actual.shape != predicted.shape or actual.ndim != 1:
        raise ValueError("y_true and y_pred must be equal-length 1D arrays.")
    if len(train) <= season_length:
        raise ValueError("Train is too short for the MASE scale.")

    error = actual - predicted
    mae = np.mean(np.abs(error))
    rmse = np.sqrt(np.mean(error ** 2))

    denominator = np.abs(actual) + np.abs(predicted)
    smape_terms = np.divide(
        2.0 * np.abs(error),
        denominator,
        out=np.zeros_like(denominator),
        where=denominator > 0,
    )
    smape = 100.0 * np.mean(smape_terms)

    scale = np.mean(
        np.abs(train[season_length:] - train[:-season_length])
    )
    mase = mae / scale if scale > 0 else np.nan

    return {
        "MAE": mae,
        "RMSE": rmse,
        "sMAPE_percent": smape,
        "MASE": mase,
    }

metrics_naive = forecast_metrics(
    actual.to_numpy(),
    naive_pred,
    train.to_numpy(),
    season_length=1,
)
metrics_seasonal = forecast_metrics(
    actual.to_numpy(),
    seasonal_pred,
    train.to_numpy(),
    season_length=7,
)

print("Naive:", metrics_naive)
print("Seasonal naive:", metrics_seasonal)
~~~

MASE trong ví dụ dùng seasonal scale tương ứng với lag được truyền vào. Khi báo cáo, cần ghi rõ lag tham chiếu và tính scale riêng trên train tại từng origin nếu đánh giá rolling-origin. Nếu mẫu số bằng 0, MASE không xác định; không nên thay bằng một hằng số tùy tiện.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Dùng random split cho chuỗi thời gian | Tương lai có thể lọt vào train | Dùng temporal split/rolling origin |
| Tính baseline bằng giá trị cuối của toàn chuỗi | Forecast lịch sử vô tình dùng tương lai | Tính lại theo từng forecast origin |
| Chọn season length chỉ theo tần suất | Tần suất không chứng minh có mùa vụ | Kiểm tra chu kỳ theo miền và validation |
| Dùng seasonal naive khi chưa đủ một chu kỳ | Không có mẫu mùa vụ đầy đủ để lặp | Fallback naive hoặc chờ thêm dữ liệu |
| Không xử lý timestamp thiếu | Vị trí mùa vụ bị lệch | Chuẩn hóa tần suất và quy tắc missing |
| Forward-fill mọi khoảng trống | Có thể biến missing thành quan sát giả | Phân biệt zero thật với dữ liệu thiếu |
| Dùng MAPE khi có số 0 | Chia cho 0 hoặc metric mất ổn định | Dùng MAE, RMSE, MASE hoặc metric phù hợp |
| Chỉ báo metric tổng | Che giấu horizon kém | Báo lỗi theo từng horizon |
| Gộp nhiều chuỗi không cùng quy mô | Chuỗi lớn có thể chi phối metric | Báo macro/micro/weighted metrics |
| Coi seasonal naive là mô hình trend | Phương pháp chỉ lặp chu kỳ | Bổ sung baseline trend riêng khi cần |
| Không kiểm tra ngày nghỉ/sự kiện | Chu kỳ cũ có thể không lặp | Dùng calendar features hoặc quy tắc sự kiện ở mô hình tiếp theo |
| Tính MASE scale từ test | Dùng thông tin ngoài train | Tính mẫu số chỉ từ train |

## 22. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Naive forecast

Giá trị cuối của chuỗi là 245. Hãy dự báo 4 bước tiếp theo bằng naive. Nêu giả định ẩn sau dự báo này.

### Bài 2 — Seasonal naive

Số lượt truy cập 7 ngày gần nhất là:

\[
[100,120,130,140,180,200,150].
\]

1. Dự báo 7 ngày tiếp theo với \(m=7\).
2. Dự báo 10 ngày tiếp theo.
3. Vì sao dự báo ngày thứ 8 bằng 100?

### Bài 3 — Chọn chu kỳ

Bạn có dữ liệu theo giờ và muốn giữ mẫu lặp theo ngày. Chọn \(m\) bao nhiêu? Nếu muốn giữ chu kỳ tuần thì sao?

### Bài 4 — So sánh metric

Hai mô hình có:

| Mô hình | MAE | RMSE |
|---|---:|---:|
| Naive | 12 | 18 |
| Seasonal naive | 10 | 25 |

Mô hình nào tốt hơn? Giải thích vì sao cần xem phân phối lỗi và mục tiêu nghiệp vụ.

### Bài 5 — MASE

Sai số tuyệt đối trung bình trên test là 8. Sai số naive một bước trung bình trên train là 10. Tính MASE và diễn giải.

### Bài 6 — Backtesting

Một nhóm dự báo 14 ngày tiếp theo mỗi tuần. Hãy đề xuất horizon, step và cách tạo rolling-origin backtest sao cho giống quy trình triển khai.

### Gợi ý tự đối chiếu

1. Bốn dự báo đều bằng 245. Giả định mức cuối cùng tiếp tục giữ nguyên trong toàn bộ horizon.
2. Bảy ngày đầu lặp đúng vector đã cho. Mười ngày đầu là vector đó rồi ba giá trị đầu (100, 120, 130); ngày thứ 8 cùng vị trí thứ Hai của chu kỳ gần nhất.
3. Chu kỳ ngày có 24 quan sát; chu kỳ tuần có 168 quan sát.
4. Seasonal naive có MAE thấp hơn nhưng RMSE cao hơn, gợi ý có thể có một số sai số lớn. Chọn theo chi phí sai số, phân phối lỗi và horizon, không chỉ một metric.
5. \(MASE=8/10=0,8\). MAE test thấp hơn 20% so với sai số naive một bước trung bình trên train theo mẫu số đã dùng.
6. Horizon = 14 bước; step = 7 bước nếu hệ thống phát hành forecast mỗi tuần. Tại mỗi origin, chỉ dùng dữ liệu đã có đến tuần đó, dự báo 14 ngày, ghi lỗi theo horizon và lặp qua nhiều origin trong giai đoạn validation/test.

## 23. Checklist trước khi chốt baseline

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Tần suất | Dữ liệu có khoảng thời gian đều và timezone rõ ràng không? |
| Aggregation | Timestamp trùng đã được tổng hợp theo đúng ý nghĩa chưa? |
| Missing | Giá trị 0 thật đã được phân biệt với dữ liệu thiếu chưa? |
| Forecast origin | Mỗi forecast chỉ dùng dữ liệu có trước origin chưa? |
| Horizon | Horizon đánh giá có khớp nhu cầu vận hành không? |
| Naive | Đã tạo dự báo lặp giá trị cuối chưa? |
| Season length | Có căn cứ miền dữ liệu cho chu kỳ \(m\) không? |
| Seasonal naive | Train có ít nhất một chu kỳ đầy đủ không? |
| Backtesting | Đã đánh giá qua nhiều rolling origin chưa? |
| Metrics | Có MAE/RMSE và metric scale phù hợp không? |
| MAPE | Có số 0 hoặc giá trị gần 0 khiến MAPE mất ổn định không? |
| MASE | Mẫu số chỉ được tính từ train và đã ghi rõ lag chưa? |
| Horizon errors | Có báo lỗi riêng theo từng bước dự báo không? |
| Multiple series | Có phân tích macro/micro và lỗi theo nhóm không? |
| Tái lập | Có lưu cutoff, horizon, season length, step và phiên bản dữ liệu không? |

**Ghi nhớ:** Naive dùng giá trị cuối cùng cho mọi bước tương lai; seasonal naive lặp lại mẫu ở cùng vị trí của chu kỳ gần nhất. Hai baseline là mốc đơn giản nhưng mạnh, đặc biệt khi chuỗi có tính liên tục hoặc mùa vụ ổn định. Hãy chọn season length theo dữ liệu, đánh giá bằng rolling-origin temporal backtesting, báo metric theo horizon và bảo đảm mọi dự báo chỉ dùng thông tin có sẵn tại forecast origin.
