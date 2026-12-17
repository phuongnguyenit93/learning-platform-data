# Biểu diễn chuỗi quan sát và sự phụ thuộc theo thời gian

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với dữ liệu chuỗi, thứ tự quan sát là một phần của thông tin. Hai tập dữ liệu có cùng các giá trị nhưng khác thứ tự thời gian có thể mô tả hai quá trình hoàn toàn khác nhau.

Bài học này giới thiệu cách biểu diễn chuỗi quan sát và nhận diện sự phụ thuộc theo thời gian trước khi chọn mô hình. Ta sẽ phân biệt chuỗi thời gian với dữ liệu sự kiện, xác định đơn vị và nhịp lấy mẫu, tạo đặc trưng từ quá khứ, mô tả các dạng phụ thuộc và chia dữ liệu đúng thứ tự để đánh giá mô hình.

Sau bài học, bạn có thể:

1. Xác định một quan sát chuỗi gồm giá trị, thời điểm, thực thể và thứ tự.
2. Phân biệt chuỗi đều nhịp, chuỗi không đều nhịp, chuỗi đơn biến, đa biến và chuỗi sự kiện.
3. Mô tả phụ thuộc trễ, xu hướng, mùa vụ, thay đổi chế độ và phụ thuộc giữa nhiều biến.
4. Biểu diễn lịch sử bằng lag features, rolling windows, sai phân và đặc trưng lịch.
5. Tạo mẫu học có lookback window và forecast horizon rõ ràng.
6. Tránh rò rỉ tương lai khi tiền xử lý, tạo đặc trưng và chia train/validation/test.
7. Chọn baseline và cách đánh giá phù hợp với dự báo hoặc phân loại chuỗi.

## 1. Chuỗi quan sát là gì?

### 1.1. Quan sát có thứ tự

Một chuỗi quan sát có thể được viết:

\[
\mathbf{x}_{1:T}=(\mathbf{x}_1,\mathbf{x}_2,\ldots,\mathbf{x}_T),
\]

trong đó \(\mathbf{x}_t\) là vector giá trị quan sát tại thời điểm t và T là số bước quan sát. Với chuỗi đơn biến, \(\mathbf{x}_t\) chỉ có một giá trị; với chuỗi đa biến, nó có nhiều đặc trưng đo cùng thời điểm.

Ví dụ:

- Nhiệt độ đo mỗi giờ tại một trạm.
- Số lượt truy cập website theo phút.
- Số lượng hàng bán theo ngày tại một cửa hàng.
- Các giao dịch phát sinh nối tiếp của một tài khoản.
- Chuỗi trạng thái máy móc trong quá trình vận hành.

Khác với bảng dữ liệu độc lập thông thường, thứ tự t có ý nghĩa. Một mô hình dự báo tại thời điểm t chỉ được dùng thông tin đã có trước hoặc tại t, tùy định nghĩa thời điểm ra quyết định.

### 1.2. Thành phần của một bản ghi chuỗi

Một bản ghi thường cần xác định:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Entity ID | Đối tượng có chuỗi riêng | sensor_17, store_05, account_123 |
| Timestamp/index | Thời điểm hoặc thứ tự | 2026-10-03 09:00 |
| Value/features | Giá trị quan sát | temperature=28.4 |
| Event/type | Loại sự kiện nếu có | login, purchase, alert |
| Context | Điều kiện nền tại thời điểm đó | ngày lễ, khu vực, thiết bị |

Entity ID quan trọng khi có nhiều thiết bị, cửa hàng hoặc người dùng. Nếu trộn mọi thực thể thành một chuỗi mà không giữ ID, mô hình có thể học thứ tự giả giữa quan sát của hai đối tượng khác nhau.

### 1.3. Thời gian thực và chỉ số bước

Không phải mọi chuỗi đều có timestamp theo lịch. Một chuỗi có thể được đánh chỉ số theo số bước:

\[
x_1,x_2,\ldots,x_T.
\]

Ví dụ, các bước của một quy trình sản xuất có thứ tự nhưng thời lượng giữa hai bước có thể khác nhau. Khi khoảng thời gian có ý nghĩa, cần giữ timestamp hoặc thời lượng thay vì chỉ dùng chỉ số bước.

Không nên xem khoảng cách giữa hai hàng liên tiếp là một giờ nếu dữ liệu thực tế có lúc cách nhau vài phút, lúc cách nhau nhiều ngày.

## 2. Các dạng dữ liệu chuỗi

### 2.1. Chuỗi thời gian đều nhịp

Chuỗi đều nhịp có khoảng cách thời gian giữa các quan sát gần như cố định:

\[
t_{i+1}-t_i=\Delta t.
\]

Ví dụ cảm biến ghi nhận mỗi 5 phút hoặc doanh thu tổng hợp theo ngày. Với chuỗi đều nhịp, lag 1 có ý nghĩa rõ: giá trị ở bước ngay trước đó.

### 2.2. Chuỗi thời gian không đều nhịp

Chuỗi không đều nhịp có khoảng cách giữa các timestamp thay đổi. Ví dụ giao dịch của một tài khoản có thể xảy ra liên tục trong vài phút rồi ngắt quãng nhiều giờ.

Trong trường hợp này, lag 1 chỉ có nghĩa là sự kiện trước đó; nó không nói khoảng cách thời gian là bao lâu. Nên tạo thêm đặc trưng thời lượng:

\[
\Delta t_i=t_i-t_{i-1}.
\]

Có thể biểu diễn thời gian kể từ sự kiện trước, số sự kiện trong một cửa sổ thời gian hoặc tốc độ phát sinh sự kiện.

### 2.3. Chuỗi đơn biến và đa biến

- **Đơn biến (univariate):** mỗi thời điểm có một biến mục tiêu, chẳng hạn nhiệt độ.
- **Đa biến (multivariate):** mỗi thời điểm có nhiều biến, chẳng hạn nhiệt độ, độ ẩm, áp suất và mức tiêu thụ điện.

Trong chuỗi đa biến, có thể có phụ thuộc theo thời gian của từng biến và phụ thuộc chéo giữa các biến. Ví dụ, độ ẩm ở thời điểm trước có thể giúp dự báo mức tiêu thụ điện ở thời điểm sau.

### 2.4. Chuỗi sự kiện

Chuỗi sự kiện là danh sách sự kiện có thứ tự, thường gồm loại sự kiện, timestamp và thuộc tính:

\[
e_i=(type_i,time_i,attributes_i).
\]

Ví dụ hành trình người dùng:

`open_app → search → view_product → add_to_cart → purchase`

Hai người dùng có thể có cùng tập loại sự kiện nhưng thứ tự và thời gian khác nhau. Chuỗi sự kiện giữ lại thứ tự, thời lượng giữa các sự kiện và thông tin ngữ cảnh.

### 2.5. Dữ liệu panel

Dữ liệu panel chứa nhiều thực thể được quan sát qua nhiều thời điểm, ví dụ doanh thu của 100 cửa hàng trong 365 ngày. Có thể xem mỗi cửa hàng là một chuỗi, nhưng các chuỗi có thể cùng chịu tác động của ngày lễ, thời tiết hoặc chính sách chung.

Khi tạo tập train/test, phải xác định mục tiêu khái quát hóa:

- Dự báo tương lai cho chính các cửa hàng đã biết.
- Dự báo cho cửa hàng mới chưa xuất hiện trong train.
- Dự báo đồng thời cho cả thực thể mới và thời điểm tương lai.

Ba mục tiêu này cần cách chia dữ liệu khác nhau.

## 3. Sự phụ thuộc theo thời gian

### 3.1. Phụ thuộc trễ (lag dependence)

Giá trị hiện tại có thể liên hệ với giá trị ở các bước trước:

\[
X_t=f(X_{t-1},X_{t-2},\ldots)+\varepsilon_t.
\]

Ví dụ, nhu cầu điện ở giờ hiện tại thường liên quan đến nhu cầu ở giờ trước. Đặc trưng lag giúp mô hình học máy dạng bảng sử dụng thông tin lịch sử.

### 3.2. Tự tương quan

Tự tương quan đo mức liên hệ tuyến tính giữa chuỗi và phiên bản dịch trễ của chính nó. Với chuỗi đã được xử lý phù hợp, tự tương quan ở lag k có thể viết:

\[
\rho(k)=Corr(X_t,X_{t-k}).
\]

Nếu \(\rho(1)\) lớn, các quan sát liên tiếp thường có quan hệ tuyến tính. Nếu có đỉnh ở lag 24 trên dữ liệu theo giờ, có thể tồn tại chu kỳ ngày; nếu có đỉnh ở lag 7 trên dữ liệu ngày, có thể có chu kỳ tuần.

Tự tương quan là công cụ mô tả, không tự chứng minh quan hệ nhân quả. Một xu hướng chung hoặc mùa vụ có thể làm hai biến cùng tăng mà không có biến nào gây ra biến kia.

### 3.3. Xu hướng (trend)

Xu hướng là thay đổi dài hạn của mức trung bình hoặc mức nền theo thời gian. Ví dụ số người dùng hoạt động tăng dần theo tháng do sản phẩm mở rộng.

Nếu không biểu diễn xu hướng, mô hình có thể dự báo quanh một mức cố định và sai lệch có hệ thống. Có thể dùng chỉ số thời gian, sai phân, trung bình trượt hoặc đặc trưng xu hướng tùy mục tiêu.

### 3.4. Mùa vụ (seasonality)

Mùa vụ là mẫu lặp lại theo chu kỳ lịch hoặc vận hành:

- Chu kỳ 24 giờ của dữ liệu theo giờ.
- Chu kỳ 7 ngày của dữ liệu theo ngày.
- Chu kỳ 12 tháng của dữ liệu theo tháng.

Đặc trưng lịch như giờ, thứ trong tuần, tháng và ngày lễ có thể giúp mô hình nhận diện chu kỳ. Với dữ liệu tuần hoàn, mã hóa sin/cos thường giữ quan hệ gần nhau giữa hai đầu chu kỳ:

\[
hour_{sin}=\sin(2\pi hour/24),
\qquad
hour_{cos}=\cos(2\pi hour/24).
\]

Nhờ đó, 23:00 và 00:00 được biểu diễn gần nhau hơn so với mã hóa số nguyên 23 và 0.

### 3.5. Thay đổi chế độ (regime change)

Quá trình sinh dữ liệu có thể thay đổi theo thời gian: cửa hàng đổi chính sách giá, cảm biến được hiệu chuẩn lại, sản phẩm bước vào giai đoạn tăng trưởng hoặc thị trường xảy ra biến động.

Khi đó, quan hệ học từ quá khứ có thể không còn đúng. Cần theo dõi sai số theo thời gian, phân phối đặc trưng và các mốc thay đổi nghiệp vụ; không giả định mọi chuỗi luôn ổn định.

### 3.6. Phụ thuộc giữa nhiều biến

Trong chuỗi đa biến, biến A ở thời điểm t có thể liên hệ với biến B ở thời điểm t+1. Ví dụ nhiệt độ môi trường có thể đi trước mức tiêu thụ điện của hệ thống làm mát.

Có thể tạo đặc trưng trễ chéo như \(A_{t-1}\) để dự báo \(B_t\). Tuy nhiên, việc một biến đi trước về thời gian không đủ để kết luận nó gây ra biến kia; các yếu tố chung có thể giải thích cả hai.

## 4. Biểu diễn lịch sử bằng cửa sổ và lag features

### 4.1. Lookback window

Để dự báo tại thời điểm t, ta có thể dùng L bước gần nhất:

\[
\mathbf{X}_t=
[x_{t-L+1},x_{t-L+2},\ldots,x_t].
\]

L được gọi là lookback length hoặc window size. Nếu dữ liệu theo giờ và L=24, mô hình nhìn lại 24 giờ gần nhất.

Lookback quá ngắn có thể bỏ lỡ chu kỳ; quá dài làm tăng số đặc trưng, yêu cầu dữ liệu và nguy cơ học nhiễu. Có thể chọn L dựa trên chu kỳ nghiệp vụ, phân tích tự tương quan, validation theo thời gian và năng lực mô hình.

### 4.2. Forecast horizon

Forecast horizon H là khoảng cách từ thời điểm dự báo đến thời điểm cần dự đoán:

\[
y_{t+H}.
\]

Ví dụ:

- H=1: dự báo bước kế tiếp.
- H=24 trên dữ liệu theo giờ: dự báo sau 24 giờ.
- H=7 trên dữ liệu ngày: dự báo sau một tuần.

Phải xác định rõ thời điểm dự báo và thời điểm kết quả cần có. Dự báo một bước và dự báo 24 bước là hai bài toán khác nhau, ngay cả khi dùng cùng lookback.

### 4.3. Lag features

Với chuỗi đơn biến, một hàng dữ liệu có thể chứa:

| Đặc trưng | Ý nghĩa |
|---|---|
| lag_1 | Giá trị ở bước trước |
| lag_2 | Giá trị cách hai bước |
| lag_24 | Giá trị cùng giờ ngày trước (nếu dữ liệu theo giờ) |
| lag_168 | Giá trị cùng giờ tuần trước |

Lag phải được định nghĩa theo tần suất thực tế. Nếu dữ liệu bị thiếu một giờ, `shift(24)` theo số hàng có thể không còn tương ứng đúng 24 giờ lịch.

### 4.4. Rolling statistics

Các thống kê trên cửa sổ quá khứ giúp tóm tắt xu hướng ngắn hạn:

- Rolling mean: mức trung bình.
- Rolling standard deviation: độ biến động.
- Rolling min/max: biên độ.
- Rolling sum: tổng trong khoảng.
- Rolling quantile: phân vị của lịch sử gần đây.

Khi dự báo tại t từ thông tin đã biết đến t, cửa sổ phải kết thúc ở t. Nếu mục tiêu tại t và mô hình chỉ được dùng dữ liệu trước t, cần dịch cửa sổ ít nhất một bước:

\[
rollingMean_t=mean(x_{t-L},\ldots,x_{t-1}).
\]

Quy tắc dịch hay không dịch phụ thuộc thời điểm ra quyết định. Quan trọng là không dùng giá trị chưa thể biết tại thời điểm dự báo.

### 4.5. Sai phân và tốc độ thay đổi

Sai phân bậc một:

\[
\Delta x_t=x_t-x_{t-1}.
\]

Sai phân giúp mô tả thay đổi giữa hai bước, có thể làm giảm xu hướng tuyến tính. Có thể dùng phần trăm thay đổi:

\[
r_t=\frac{x_t-x_{t-1}}{|x_{t-1}|+\epsilon},
\]

với \(\epsilon\) nhỏ để tránh chia cho 0. Cần cân nhắc ý nghĩa khi giá trị nền bằng 0 hoặc gần 0.

### 4.6. Đặc trưng lịch và thời lượng

Từ timestamp, có thể tạo:

- Giờ, thứ trong tuần, ngày trong tháng, tháng, quý.
- Cờ cuối tuần, ngày lễ, giờ làm việc.
- Sin/cos của giờ hoặc ngày trong năm.
- Thời gian kể từ lần sự kiện trước.
- Số sự kiện trong 1 giờ, 1 ngày hoặc 7 ngày gần nhất.

Đặc trưng lịch phải được tạo từ lịch đã biết tại thời điểm dự báo. Lịch ngày lễ tương lai có thể dùng nếu đã được công bố; thông tin chỉ được xác nhận sau thời điểm dự báo thì không được dùng.

## 5. Biểu diễn chuỗi sự kiện và chuỗi không đều nhịp

### 5.1. Chuỗi loại sự kiện

Với hành vi người dùng, một chuỗi có thể là:

\[
[login,search,view,add\_cart,purchase].
\]

Có thể biểu diễn từng loại sự kiện bằng one-hot, embedding hoặc mã token; đồng thời giữ timestamp, thời lượng và thuộc tính đi kèm. Với mô hình học máy cổ điển, có thể tạo đặc trưng tổng hợp từ cửa sổ:

- Số lần xuất hiện mỗi loại sự kiện.
- Thứ tự các cặp sự kiện thường gặp.
- Thời gian từ login đến purchase.
- Số lần quay lại một màn hình.
- Số sự kiện trong 10 phút gần nhất.

Các đặc trưng tổng hợp mất một phần thứ tự chi tiết. Nếu thứ tự chính là tín hiệu, cần giữ n-gram sự kiện hoặc dùng mô hình chuỗi phù hợp.

### 5.2. Thời gian giữa sự kiện

Với timestamp \(t_i\), khoảng thời gian giữa hai sự kiện:

\[
\delta_i=t_i-t_{i-1}.
\]

Chuỗi loại sự kiện giống nhau nhưng thời lượng khác nhau có thể mang ý nghĩa khác. Ví dụ một người thực hiện 5 thao tác trong 30 giây khác với 5 thao tác trong 3 giờ.

Có thể dùng \(\delta_i\), log(1+\(\delta_i\)), hoặc tổng số sự kiện trong một cửa sổ thời gian. Đơn vị thời gian cần được cố định và ghi rõ.

### 5.3. Resampling và tổng hợp

Với chuỗi không đều nhịp, đôi khi cần tổng hợp về lưới thời gian đều:

- Tổng số giao dịch mỗi giờ.
- Trung bình nhiệt độ mỗi 10 phút.
- Giá trị cuối cùng trong mỗi ngày.
- Số sự kiện theo từng loại trong mỗi cửa sổ.

Chọn phép tổng hợp theo ý nghĩa biến. Tổng phù hợp với số lượng; trung bình hoặc trung vị phù hợp với phép đo liên tục; giá trị cuối có thể phù hợp với trạng thái hiện hành. Không áp dụng một phép tổng hợp chung cho mọi cột.

### 5.4. Missing time steps

Khoảng trống trong chuỗi có thể do:

- Cảm biến mất kết nối.
- Không có sự kiện thực sự xảy ra.
- Lỗi thu thập hoặc lưu trữ.
- Đối tượng không hoạt động trong khoảng đó.

Các trường hợp này có ý nghĩa khác nhau. Với chuỗi giao dịch, không có giao dịch trong một giờ có thể là số 0 hợp lệ; với cảm biến, không có bản ghi có thể là thiếu đo. Cần phân biệt zero thật, missing và thời điểm không thuộc lịch hoạt động.

## 6. Tạo mẫu học từ chuỗi

### 6.1. Cửa sổ trượt cho dự báo một bước

Giả sử có chuỗi \(x_1,\ldots,x_T\), lookback L. Mỗi mẫu học dùng L giá trị trước đó để dự báo bước tiếp theo:

\[
\mathbf{X}_t=[x_{t-L+1},\ldots,x_t],
\qquad
y_t=x_{t+1}.
\]

Số mẫu tối đa là T-L nếu không có thiếu dữ liệu. Các cửa sổ liên tiếp chồng lấp nhau; điều đó bình thường nhưng có nghĩa các hàng không độc lập.

### 6.2. Dự báo nhiều bước

Với horizon H:

\[
\mathbf{X}_t=[x_{t-L+1},\ldots,x_t],
\qquad
y_t=x_{t+H}.
\]

Có hai cách thường gặp:

- Direct forecasting: huấn luyện mô hình riêng cho từng horizon hoặc dự đoán vector nhiều bước.
- Recursive forecasting: dự báo bước kế tiếp, đưa dự đoán đó vào đầu vào để tiếp tục dự báo.

Recursive forecasting có thể tích lũy sai số qua nhiều bước. Direct forecasting cần nhiều mô hình hoặc đầu ra nhiều chiều nhưng tránh một số sai số lan truyền. Chọn theo horizon và dữ liệu.

### 6.3. Chọn đơn vị tạo mẫu

Với dữ liệu panel, cửa sổ phải được tạo riêng trong từng entity. Không được để lag cuối của cửa hàng A trở thành lag đầu của cửa hàng B.

Với chuỗi sự kiện, mỗi người dùng hoặc phiên có thể là một chuỗi. Khi chia train/test, cân nhắc tách theo entity nếu mục tiêu là dự báo cho người dùng mới; nếu dự báo tương lai cho người dùng đã biết, cần chia theo thời gian trong từng entity.

### 6.4. Chuẩn hóa và tạo đặc trưng trong pipeline

Các tham số như mean, standard deviation, min/max hoặc vocabulary phải được học từ train. Sau đó áp dụng nguyên trạng lên validation/test. Nếu chuẩn hóa toàn bộ chuỗi trước khi chia, thông tin phân phối tương lai có thể lọt vào train.

Với rolling feature, phải kiểm tra hướng cửa sổ và điểm kết thúc. Với interpolation, không dùng giá trị tương lai để điền khoảng trống quá khứ nếu tại thời điểm dự báo giá trị đó chưa thể biết.

## 7. Mô tả phụ thuộc bằng mô hình đơn giản

### 7.1. Persistence baseline

Với chuỗi có tính liên tục, baseline đơn giản là dự báo giá trị tiếp theo bằng giá trị hiện tại:

\[
\hat x_{t+1}=x_t.
\]

Baseline này giúp kiểm tra mô hình phức tạp có thực sự cải thiện. Với chuỗi có mùa vụ, có thể dùng seasonal naive:

\[
\hat x_t=x_{t-s},
\]

trong đó s là chu kỳ, ví dụ 24 cho dữ liệu theo giờ có mùa vụ ngày.

### 7.2. Mô hình tự hồi quy (AR)

Mô hình AR(p) biểu diễn giá trị hiện tại bằng tổ hợp tuyến tính p giá trị trễ:

\[
x_t=c+\phi_1x_{t-1}+\cdots+\phi_px_{t-p}+\varepsilon_t.
\]

AR là ví dụ trực tiếp cho thấy chuỗi có thể được biểu diễn bằng các lag. Mô hình hồi quy tuyến tính hoặc Random Forest cũng có thể học từ lag features, dù cách chúng mô tả quan hệ khác nhau.

### 7.3. Giả định Markov

Một chuỗi có tính Markov bậc một nếu trạng thái kế tiếp chỉ phụ thuộc trạng thái hiện tại khi đã biết trạng thái hiện tại:

\[
P(X_t\mid X_{t-1},X_{t-2},\ldots)
=P(X_t\mid X_{t-1}).
\]

Trong thực tế, giả định này có thể không đúng. Có thể cần nhiều lag, trạng thái ẩn hoặc đặc trưng lịch để mô tả quá trình. Markov là giả định mô hình hóa, không phải thuộc tính mặc định của mọi chuỗi.

### 7.4. Trạng thái ẩn

Một số quá trình có trạng thái không quan sát trực tiếp, chẳng hạn máy đang ở chế độ bình thường, quá tải hoặc bảo trì. Ta chỉ quan sát các tín hiệu như nhiệt độ, độ rung và dòng điện.

Mô hình trạng thái ẩn (ví dụ Hidden Markov Model) mô tả một chuỗi trạng thái tiềm ẩn và quan sát phát sinh từ trạng thái đó. Ý tưởng này hữu ích khi dữ liệu có các giai đoạn hoặc chế độ vận hành khác nhau.

### 7.5. Từ chuỗi sang mô hình học máy cổ điển

Một cách thực tế là biến mỗi cửa sổ lịch sử thành một hàng đặc trưng:

| Nhóm đặc trưng | Ví dụ |
|---|---|
| Lag | x(t-1), x(t-2), x(t-24) |
| Rolling | mean_6, std_24, max_7d |
| Calendar | hour_sin, weekday, is_holiday |
| Change | diff_1, pct_change |
| Event | count_login_1h, time_since_purchase |
| Context | promotion_active, temperature_forecast |

Sau đó dùng Linear Regression, Random Forest, Gradient Boosting hoặc mô hình khác. Cách biểu diễn này thuận tiện nhưng mô hình chỉ nhìn thấy phần lịch sử đã mã hóa; nó không tự hiểu thứ tự ngoài các đặc trưng được cung cấp.

## 8. Ví dụ Python: tạo lag và rolling features

### 8.1. Chuẩn bị chuỗi đều nhịp

Ví dụ minh họa chuỗi đo cảm biến theo giờ. Mục tiêu là dự báo giá trị giờ kế tiếp bằng dữ liệu đã có đến giờ hiện tại.

```python
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
n_hours = 24 * 90
timestamps = pd.date_range(
    "2026-01-01",
    periods=n_hours,
    freq="h",
)

hour = np.arange(n_hours)
daily_cycle = 4 * np.sin(2 * np.pi * hour / 24)
weekly_cycle = 1.5 * np.sin(2 * np.pi * hour / (24 * 7))
trend = 0.002 * hour
noise = rng.normal(0, 0.8, size=n_hours)

df = pd.DataFrame({
    "timestamp": timestamps,
    "value": 20 + daily_cycle + weekly_cycle + trend + noise,
})
```

Dữ liệu được mô phỏng để có chu kỳ ngày, chu kỳ tuần, xu hướng nhẹ và nhiễu. Trong dữ liệu thực, cần kiểm tra tần suất timestamp, múi giờ, bản ghi trùng và khoảng trống trước khi tạo lag.

### 8.2. Tạo đặc trưng quá khứ và mục tiêu tương lai

Ở mỗi hàng thời điểm t, ta dùng giá trị hiện tại và lịch sử để dự báo giá trị ở t+1. Rolling mean 6 bước và rolling standard deviation 24 bước đều kết thúc tại t, vì vậy không dùng dữ liệu sau thời điểm dự báo.

```python
features = pd.DataFrame(index=df.index)
features["value_t"] = df["value"]
features["lag_1"] = df["value"].shift(1)
features["lag_2"] = df["value"].shift(2)
features["lag_24"] = df["value"].shift(24)
features["rolling_mean_6"] = (
    df["value"].rolling(window=6, min_periods=6).mean()
)
features["rolling_std_24"] = (
    df["value"].rolling(window=24, min_periods=24).std()
)
features["hour_sin"] = np.sin(
    2 * np.pi * df["timestamp"].dt.hour / 24
)
features["hour_cos"] = np.cos(
    2 * np.pi * df["timestamp"].dt.hour / 24
)
features["weekday"] = df["timestamp"].dt.dayofweek

# Dự báo giá trị ở bước kế tiếp.
target = df["value"].shift(-1).rename("target_next_hour")

model_data = features.join(target).dropna()
```

Nếu bài toán yêu cầu dự báo trước khi quan sát giá trị tại t, phải bỏ `value_t` và tính rolling features chỉ đến t-1. Luôn xác định thời điểm chốt dữ liệu đầu vào trước khi tạo cột.

### 8.3. Chia theo thời gian và huấn luyện baseline

Không xáo trộn ngẫu nhiên các hàng trong bài toán dự báo tương lai. Dùng phần đầu chuỗi để huấn luyện, phần sau để kiểm tra:

```python
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

split_at = int(len(model_data) * 0.8)
train = model_data.iloc[:split_at]
test = model_data.iloc[split_at:]

feature_columns = [
    column for column in model_data.columns
    if column != "target_next_hour"
]

X_train = train[feature_columns]
y_train = train["target_next_hour"]
X_test = test[feature_columns]
y_test = test["target_next_hour"]

model = RandomForestRegressor(
    n_estimators=200,
    min_samples_leaf=3,
    random_state=42,
    n_jobs=-1,
)
model.fit(X_train, y_train)
prediction = model.predict(X_test)

mae = mean_absolute_error(y_test, prediction)
rmse = mean_squared_error(y_test, prediction) ** 0.5

# Persistence baseline: giá trị tại t dự báo giá trị tại t+1.
baseline_prediction = X_test["value_t"].to_numpy()
baseline_mae = mean_absolute_error(y_test, baseline_prediction)

print("Random Forest MAE:", round(mae, 3))
print("Random Forest RMSE:", round(rmse, 3))
print("Persistence MAE:", round(baseline_mae, 3))
```

Ví dụ không dùng scaler vì Random Forest không cần chuẩn hóa thang đo theo cách Linear Regression hoặc k-NN thường cần. Với mô hình nhạy với scale, hãy fit scaler trên X_train rồi transform X_test; không fit scaler trên toàn bộ model_data.

Đoạn đánh giá này mô phỏng dự báo cuốn chiếu một bước: khi dự báo giờ t+1, giá trị thực tế ở giờ t đã được quan sát. Nếu tại một mốc duy nhất phải dự báo cả 24 giờ kế tiếp, không thể dùng giá trị thực tế của các giờ test trước đó để tạo đặc trưng cho giờ sau; cần dùng dự báo đệ quy hoặc mô hình dự báo trực tiếp nhiều horizon.

### 8.4. Đọc kết quả đúng cách

MAE là sai số tuyệt đối trung bình, dễ đọc theo đơn vị của biến mục tiêu. RMSE phạt mạnh hơn các sai số lớn. Nếu mô hình phức tạp không tốt hơn persistence baseline, cần xem lại đặc trưng, horizon, chất lượng dữ liệu hoặc lựa chọn mô hình.

Một lần chia train/test chưa đủ để kết luận hiệu năng ổn định. Có thể dùng rolling-origin evaluation: huấn luyện trên quá khứ, đánh giá trên giai đoạn kế tiếp, sau đó mở rộng cửa sổ train và lặp lại.

## 9. Chia dữ liệu và tránh rò rỉ thời gian

### 9.1. Vì sao random split thường sai?

Nếu xáo trộn các hàng, mẫu ở tháng sau có thể vào train trong khi mẫu ở tháng trước nằm trong test. Mô hình khi đó được huấn luyện bằng thông tin tương lai so với thời điểm dự báo, làm metric lạc quan.

Với chuỗi thời gian, cách chia mặc định nên theo thứ tự:

\[
Train \prec Validation \prec Test.
\]

Train là giai đoạn sớm nhất, validation theo sau, test là giai đoạn muộn nhất.

### 9.2. Rolling-origin validation

Có thể đánh giá theo nhiều mốc:

1. Fit trên giai đoạn 1, dự báo giai đoạn 2.
2. Mở rộng train đến hết giai đoạn 2, dự báo giai đoạn 3.
3. Lặp lại với các mốc tiếp theo.

Cách này phản ánh quy trình triển khai khi dữ liệu mới đến dần. Với chuỗi có mùa vụ, nên đảm bảo các fold bao phủ những chu kỳ liên quan.

### 9.3. Leakage từ rolling và preprocessing

Các lỗi thường gặp:

- Dùng `rolling(center=True)` khiến cửa sổ chứa giá trị tương lai.
- Tính mean/std toàn bộ chuỗi rồi chuẩn hóa train.
- Dùng interpolation hai chiều để điền missing trong quá khứ bằng điểm tương lai.
- Dùng target ở t+1 để tạo đặc trưng cho dự báo t+1.
- Tạo lag sau khi trộn nhiều entity.

Mỗi đặc trưng cần có câu trả lời rõ: tại thời điểm dự báo, giá trị này đã sẵn sàng chưa?

### 9.4. Chồng lấp giữa các cửa sổ

Các cửa sổ liên tiếp có thể chia sẻ nhiều giá trị lịch sử. Điều đó không phải tự thân là leakage nếu train chỉ nằm trước test và thông tin trong cửa sổ đã có tại thời điểm dự báo. Tuy nhiên, các mẫu không độc lập; không nên diễn giải số lượng cửa sổ như số quan sát độc lập khi tính độ bất định.

Nếu mục tiêu là khái quát hóa sang entity mới, phải giữ toàn bộ entity trong một split; nếu cùng một entity xuất hiện ở cả train và test, mô hình có thể tận dụng đặc điểm riêng của entity.

## 10. Đánh giá và phân tích sai số theo thời gian

### 10.1. Chọn metric theo bài toán

Với dự báo giá trị liên tục:

- MAE: dễ diễn giải, ít nhạy với ngoại lệ lớn hơn RMSE.
- RMSE: nhấn mạnh sai số lớn.
- MAPE: phần trăm sai số, không phù hợp khi target bằng hoặc gần 0.
- sMAPE hoặc MASE: có thể hữu ích trong một số bài toán so sánh chuỗi, nhưng cần hiểu định nghĩa và baseline.

Với phân loại sự kiện theo thời gian, có thể dùng precision, recall, F1, PR-AUC và độ trễ phát hiện. Khi sự kiện hiếm, accuracy thường không đủ.

### 10.2. Sai số theo horizon

Sai số thường tăng khi dự báo xa hơn. Hãy báo cáo metric riêng cho H=1, H=6, H=24 thay vì gộp tất cả bước vào một con số.

### 10.3. Sai số theo thời điểm và phân khúc

Kiểm tra sai số theo:

- Giờ trong ngày, ngày trong tuần, tháng hoặc mùa.
- Entity, khu vực, cửa hàng hoặc thiết bị.
- Mức cao/thấp của target.
- Giai đoạn trước và sau thay đổi quy trình.

Sai số tăng vào cuối tuần có thể cho thấy mô hình thiếu đặc trưng lịch; sai số tăng sau khi thiết bị thay đổi có thể là drift hoặc lỗi hiệu chuẩn.

### 10.4. Dự báo khoảng và bất định

Một dự báo điểm không thể hiện toàn bộ rủi ro. Nếu quyết định cần biết phạm vi có thể xảy ra, cân nhắc prediction intervals, quantile regression hoặc mô hình xác suất. Đánh giá cả độ bao phủ (coverage) và độ rộng khoảng; khoảng rất rộng có thể bao phủ tốt nhưng ít hữu ích.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Bỏ timestamp và entity ID | Trộn lẫn các chuỗi khác nhau | Giữ định danh và thứ tự rõ ràng |
| Coi lag 1 luôn là một giờ | Sai ý nghĩa ở chuỗi không đều nhịp | Giữ thời lượng giữa sự kiện |
| Tạo lag trước khi sort theo thời gian | Lịch sử bị đảo hoặc sai | Sort theo entity và timestamp trước |
| Trộn entity khi tạo rolling | Cửa sổ chứa dữ liệu của đối tượng khác | Tính rolling theo từng entity |
| Dùng rolling centered cho dự báo tương lai | Rò rỉ giá trị tương lai | Dùng cửa sổ chỉ nhìn về quá khứ |
| Random split cho dự báo thời gian | Metric lạc quan do nhìn thấy tương lai | Chia theo thời gian |
| Fit scaler trên toàn bộ chuỗi | Thống kê tương lai lọt vào train | Fit preprocessing trên train |
| Coi missing là zero | Thay đổi ý nghĩa quan sát | Phân biệt zero thật và thiếu dữ liệu |
| Chọn horizon không rõ | Mục tiêu dự báo mơ hồ | Ghi rõ thời điểm dự báo và thời điểm target |
| Chỉ báo cáo một metric tổng | Che giấu lỗi theo mùa hoặc entity | Phân tích sai số theo horizon và phân khúc |
| Diễn giải tương quan trễ là nhân quả | Kết luận vượt quá dữ liệu | Dùng thiết kế/phương pháp nhân quả riêng |

## 12. Bài tập tự luyện

**Bài 1 — Thành phần chuỗi.** Một bản ghi cảm biến có sensor_id, timestamp, temperature và humidity. Vì sao cần giữ sensor_id khi tạo lag?

**Bài 2 — Chuỗi không đều nhịp.** Một tài khoản có hai giao dịch cách nhau 3 phút, sau đó giao dịch kế tiếp cách 8 giờ. Vì sao lag 1 chưa mô tả đủ lịch sử?

**Bài 3 — Tự tương quan.** Dữ liệu theo giờ có đỉnh tự tương quan ở lag 24. Nêu một cách giải thích hợp lý và một điều không thể kết luận chỉ từ kết quả này.

**Bài 4 — Lookback và horizon.** Với dữ liệu theo ngày, lookback L=30 và horizon H=7 có nghĩa gì?

**Bài 5 — Rolling window.** Khi dự báo giá trị tại t+1 bằng thông tin đến t, rolling mean 24 bước nên kết thúc ở thời điểm nào? Vì sao?

**Bài 6 — Đặc trưng lịch.** Vì sao mã hóa giờ bằng sin/cos có thể tốt hơn dùng số nguyên 0–23 trong một mô hình dựa trên khoảng cách?

**Bài 7 — Panel data.** Có 20 cửa hàng và doanh thu mỗi ngày. Nêu cách tránh lag của cửa hàng này nối sang cửa hàng khác.

**Bài 8 — Leakage.** Một nhóm fit StandardScaler trên toàn bộ dữ liệu trước khi chia train/test theo thời gian. Vấn đề là gì?

**Bài 9 — Baseline.** Khi nào persistence baseline là điểm so sánh hợp lý? Với chuỗi có mùa vụ ngày, hãy đề xuất baseline khác.

**Bài 10 — Đánh giá.** Mô hình có MAE tốt trên toàn bộ test nhưng sai số rất lớn vào cuối tuần. Bạn sẽ điều tra và cải thiện như thế nào?

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Sensor ID xác định chuỗi riêng. Nếu không nhóm theo sensor, lag có thể lấy giá trị của cảm biến khác làm lịch sử.
2. Lag 1 chỉ cho biết sự kiện trước đó, không thể hiện khoảng cách thời gian. Cần thêm delta time hoặc đặc trưng thời gian kể từ sự kiện trước.
3. Có thể có chu kỳ ngày. Không thể kết luận một biến gây ra biến kia hoặc chu kỳ chắc chắn tồn tại nếu chưa kiểm tra thêm.
4. Mỗi mẫu dùng 30 ngày gần nhất để dự báo giá trị ở ngày thứ 7 sau thời điểm cuối cửa sổ, theo định nghĩa horizon đã chọn.
5. Cửa sổ kết thúc tại t nếu thông tin ở t đã có khi ra dự báo. Nếu quyết định được đưa ra trước khi quan sát t, cửa sổ phải kết thúc ở t-1.
6. Sin/cos biểu diễn tính tuần hoàn, làm 23 giờ gần 0 giờ trên vòng tròn thay vì cách xa theo số học tuyến tính.
7. Sort theo store_id và timestamp, sau đó groupby store_id trước khi shift/rolling; split theo mục tiêu khái quát hóa.
8. Mean và standard deviation của giai đoạn tương lai ảnh hưởng vào phép biến đổi train. Fit scaler trên train rồi transform validation/test.
9. Persistence hợp lý khi chuỗi thay đổi chậm và giá trị hiện tại là dự báo đơn giản cho bước kế. Với mùa vụ ngày, dùng seasonal naive dự báo bằng giá trị cùng giờ ngày trước (lag 24 cho dữ liệu theo giờ).
10. Kiểm tra đặc trưng weekday, ngày lễ, phân phối cuối tuần và thay đổi hành vi. Có thể thêm đặc trưng lịch, huấn luyện/đánh giá theo phân khúc và kiểm tra đủ dữ liệu cuối tuần trong train.

</details>

## 13. Tổng kết

Biểu diễn chuỗi bắt đầu từ việc xác định đúng thực thể, timestamp, giá trị và thứ tự quan sát. Chuỗi có thể đều hoặc không đều nhịp, đơn biến hoặc đa biến, là chuỗi thời gian liên tục hoặc chuỗi sự kiện. Các dạng phụ thuộc thường gặp gồm lag, tự tương quan, xu hướng, mùa vụ, thay đổi chế độ và phụ thuộc chéo giữa biến.

Lookback window, forecast horizon, lag features, rolling statistics, sai phân và đặc trưng lịch giúp chuyển lịch sử thành đầu vào cho mô hình. Với chuỗi sự kiện, cần giữ loại sự kiện, thứ tự và thời lượng giữa sự kiện nếu chúng có ý nghĩa. Với dữ liệu panel, mọi phép shift và rolling phải thực hiện trong từng entity.

Đánh giá chuỗi phải mô phỏng đúng thời điểm triển khai: chia theo thời gian, fit preprocessing trên train, chỉ dùng thông tin sẵn có tại thời điểm dự báo và so sánh với baseline đơn giản. Phân tích sai số theo horizon, thời điểm và entity giúp phát hiện mùa vụ, drift và các giới hạn mà một metric tổng có thể che giấu.
