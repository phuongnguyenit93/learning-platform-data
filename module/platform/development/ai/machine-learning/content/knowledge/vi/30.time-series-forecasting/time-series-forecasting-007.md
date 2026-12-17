# Đánh giá MAE, RMSE, MASE và hạn chế của phần trăm sai số

Một mô hình dự báo chuỗi thời gian không chỉ cần tạo ra giá trị dự báo hợp lý; ta còn phải đo được sai số của nó trên những thời điểm chưa dùng để huấn luyện. Một dự báo lệch 10 đơn vị có thể chấp nhận được với nhu cầu 10.000 sản phẩm, nhưng rất nghiêm trọng với nhu cầu chỉ 12 sản phẩm. Một sai số lớn ở một ngày cao điểm cũng có thể quan trọng hơn nhiều sai số nhỏ trong ngày bình thường.

Vì vậy, đánh giá dự báo cần chọn metric phù hợp với đơn vị đo, quy mô chuỗi, mục tiêu vận hành và cách dữ liệu được tạo ra. **MAE** đo sai số tuyệt đối trung bình theo đơn vị gốc; **RMSE** phạt mạnh các sai số lớn; **MASE** chuẩn hóa MAE bằng sai số của một mô hình naïve trên tập huấn luyện. Các metric phần trăm như **MAPE** dễ hiểu nhưng có thể mất xác định khi giá trị thực bằng 0 và mất ổn định khi giá trị thực gần 0.

Trong module AI_MACHINE_LEARNING, bài học này đặt các metric trong quy trình dự báo thực tế: xác định forecast horizon, tạo dự báo ngoài mẫu theo thời gian, so sánh với baseline, phân tích sai số theo từng horizon và từng chuỗi, rồi diễn giải giới hạn của từng con số. Một metric tốt phải hỗ trợ quyết định và được tính từ dữ liệu đúng thời điểm, không chỉ tạo ra một điểm số đẹp.

Sau bài học, người học có thể:

1. Phân biệt forecast error, residual trong tập huấn luyện và sai số dự báo ngoài mẫu.
2. Tính và diễn giải MAE, RMSE và MASE.
3. Giải thích mẫu số của MASE và cách chọn seasonal period.
4. Nhận diện vấn đề của MAPE khi actual bằng 0 hoặc gần 0.
5. So sánh sMAPE, WAPE và các metric bias theo đúng quy ước.
6. Chọn metric theo mục tiêu kinh doanh, đơn vị đo và đặc điểm chuỗi.
7. Xây baseline naïve và seasonal naïve để làm mốc so sánh.
8. Đánh giá bằng temporal holdout hoặc rolling-origin validation mà không leakage.
9. Tổng hợp metric qua nhiều chuỗi và nhiều forecast horizon một cách minh bạch.
10. Viết code Python để tính metric, kiểm tra dữ liệu và phân tích sai số.

## 1. Vì sao cần đánh giá dự báo?

Giả sử một cửa hàng dự báo nhu cầu ngày mai là 120 sản phẩm. Nhu cầu thực tế là 105, nên dự báo cao hơn thực tế 15 sản phẩm. Nếu cửa hàng chuẩn bị hàng theo dự báo, sai số có thể dẫn đến tồn kho dư. Với một dịch vụ khác, dự báo thấp hơn thực tế có thể gây thiếu năng lực phục vụ.

Đánh giá dự báo giúp trả lời:

- Mô hình thường lệch bao nhiêu đơn vị?
- Mô hình có mắc một số sai số rất lớn không?
- Mô hình có tốt hơn baseline đơn giản không?
- Sai số thay đổi theo horizon, mùa vụ, ngày trong tuần hoặc nhóm sản phẩm ra sao?
- Mô hình có xu hướng dự báo cao hoặc thấp liên tục không?
- Một metric có đang che khuất những chuỗi nhỏ hoặc những giai đoạn quan trọng không?

### 1.1. Forecast error và residual

Với thời điểm t, định nghĩa forecast error:

\[
e_t=y_t-\hat{y}_t,
\]

trong đó:

- \(y_t\): giá trị thực tế.
- \(\hat{y}_t\): giá trị dự báo được tạo trước khi quan sát \(y_t\).
- \(e_t\): sai số dự báo.

Theo quy ước này:

- \(e_t>0\): dự báo thấp hơn thực tế (under-forecast).
- \(e_t<0\): dự báo cao hơn thực tế (over-forecast).
- \(e_t=0\): dự báo khớp thực tế.

Trong mô hình hồi quy, residual thường nói đến sai số trên dữ liệu dùng để fit. Khi đánh giá forecasting, điều quan trọng là forecast error ngoài mẫu: dự báo được tạo tại một thời điểm trong quá khứ và so sánh với quan sát xảy ra sau đó.

### 1.2. Phải gắn dự báo với thời điểm tạo ra

Một dự báo cho ngày 10/06 phải được tạo bằng thông tin có sẵn trước hoặc tại thời điểm phát hành dự báo, theo đúng quy trình vận hành. Không dùng dữ liệu cập nhật sau ngày 10/06 để tạo đặc trưng lịch sử rồi gọi kết quả là dự báo ngoài mẫu.

Nếu dữ liệu được cập nhật theo độ trễ, cần lưu forecast origin, thời điểm phát hành, horizon và phiên bản dữ liệu. Một dự báo không có forecast origin rõ ràng rất khó đánh giá đúng.

## 2. Ký hiệu và tập dự báo

Giả sử ta có n cặp giá trị thực và dự báo:

\[
\{(y_1,\hat y_1),(y_2,\hat y_2),\ldots,(y_n,\hat y_n)\}.
\]

Mỗi cặp phải tương ứng cùng một chuỗi, cùng timestamp và cùng forecast horizon. Nếu dự báo trước 7 ngày thì phải so với giá trị thực ở đúng thời điểm sau 7 ngày, không ghép nhầm với dự báo trước 1 ngày.

### 2.1. Một bước và nhiều bước

- **One-step-ahead:** dự báo bước kế tiếp từ thông tin hiện tại.
- **Multi-step-ahead:** dự báo nhiều bước tương lai, ví dụ 7 ngày hoặc 12 tháng.
- **Direct forecast:** mô hình dự báo trực tiếp từng horizon.
- **Recursive forecast:** dùng dự báo bước trước làm đầu vào cho bước tiếp theo.

Sai số thường tăng theo horizon. Vì vậy, nên báo cáo metric theo từng horizon thay vì chỉ gộp tất cả bước tương lai thành một con số.

### 2.2. Kiểm tra cặp actual–forecast

Trước khi tính metric:

1. Xác nhận actual và forecast cùng tần suất.
2. Căn chỉnh timestamp và định danh chuỗi.
3. Kiểm tra forecast origin và horizon.
4. Xác định cách xử lý missing actual hoặc missing forecast.
5. Không tự động thay missing bằng 0 nếu 0 là một giá trị có ý nghĩa.
6. Ghi rõ đơn vị, chẳng hạn sản phẩm/ngày, kWh/giờ hoặc doanh thu/tuần.

Metric tính đúng trên các cặp ghép sai vẫn tạo ra một kết quả sai.

## 3. Mean Absolute Error (MAE)

**Mean Absolute Error** là trung bình của trị tuyệt đối sai số:

\[
MAE=\frac{1}{n}\sum_{t=1}^{n}|y_t-\hat y_t|.
\]

MAE trả lời: trung bình mỗi dự báo lệch bao nhiêu đơn vị so với thực tế?

### 3.1. Ví dụ

Actual: 100, 120, 80, 90.

Forecast: 110, 100, 70, 100.

Sai số theo quy ước actual trừ forecast:

\[
e=(-10,20,10,-10).
\]

Sai số tuyệt đối:

\[
|e|=(10,20,10,10).
\]

Do đó:

\[
MAE=\frac{10+20+10+10}{4}=12{,}5.
\]

Mô hình lệch trung bình 12,5 đơn vị trên bốn dự báo này.

### 3.2. Ưu điểm

- Có cùng đơn vị với biến mục tiêu, dễ trao đổi với nghiệp vụ.
- Mỗi sai số tăng thêm một đơn vị làm tổng absolute error tăng tuyến tính.
- Ít nhạy với một sai số cực lớn hơn RMSE.
- Dễ tính và dễ so sánh giữa các mô hình trên cùng chuỗi, cùng tập kiểm tra.

### 3.3. Giới hạn

- MAE không cho biết mô hình dự báo cao hay thấp; cần xem thêm mean error hoặc bias.
- MAE trên hai chuỗi có quy mô khác nhau không thể so sánh trực tiếp một cách công bằng.
- MAE không phản ánh riêng mức độ nghiêm trọng của một số sai số rất lớn.
- MAE tổng hợp có thể che khuất các horizon hoặc phân khúc có sai số cao.

### 3.4. MAE và dự báo trung vị

Nếu cần chọn một giá trị dự báo duy nhất để tối thiểu hóa kỳ vọng absolute loss, nghiệm tối ưu là trung vị có điều kiện của phân phối mục tiêu. Điều này giải thích vì sao mô hình được huấn luyện với loss tuyệt đối thường nhắm tới conditional median, còn mô hình tối thiểu hóa squared error thường nhắm tới conditional mean.

MAE phù hợp khi chi phí sai lệch tăng gần tuyến tính theo độ lớn lỗi, hoặc khi muốn một thước đo dễ hiểu, ít bị chi phối bởi vài lỗi cực lớn.

## 4. Root Mean Squared Error (RMSE)

**Root Mean Squared Error** lấy căn bậc hai của trung bình bình phương sai số:

\[
RMSE=\sqrt{\frac{1}{n}\sum_{t=1}^{n}(y_t-\hat y_t)^2}.
\]

RMSE cũng có cùng đơn vị với biến mục tiêu vì phép bình phương được triệt tiêu bởi căn bậc hai.

### 4.1. Ví dụ

Với sai số \((-10,20,10,-10)\):

\[
RMSE=\sqrt{\frac{100+400+100+100}{4}}
=\sqrt{175}\approx13{,}23.
\]

Trong ví dụ này RMSE lớn hơn MAE vì sai số 20 được bình phương và có trọng số lớn hơn các sai số 10.

### 4.2. RMSE nhấn mạnh sai số lớn

Do bình phương, một lỗi có độ lớn 20 đóng góp 400 vào tổng bình phương, trong khi lỗi 10 chỉ đóng góp 100. Vì vậy, RMSE tăng mạnh khi mô hình có một số dự báo rất lệch.

Điều này hữu ích nếu sai số lớn gây chi phí cao, chẳng hạn thiếu hàng nghiêm trọng, quá tải điện hoặc thiếu năng lực phục vụ. Nhưng nếu một số ngoại lệ do lỗi đo lường, RMSE có thể bị chi phối bởi các điểm đó; cần điều tra trước khi loại bỏ.

### 4.3. Ưu điểm và giới hạn

Ưu điểm:

- Phạt mạnh các dự báo sai nhiều.
- Có cùng đơn vị với biến mục tiêu.
- Phù hợp với mục tiêu tối thiểu hóa squared error và conditional mean.

Giới hạn:

- Nhạy với outlier và lỗi dữ liệu.
- Khó diễn giải hơn MAE khi có một vài lỗi rất lớn.
- Không scale-free; không so sánh trực tiếp các chuỗi khác đơn vị hoặc khác quy mô.
- Không cho biết chiều bias.

### 4.4. Khi nào chọn MAE, khi nào chọn RMSE?

Chọn MAE nếu chi phí sai số tăng tương đối tuyến tính và muốn metric ổn định hơn trước một số lỗi lớn. Chọn RMSE nếu sai số lớn cần bị phạt mạnh hơn hoặc mục tiêu tối ưu của mô hình là squared loss.

Trong nhiều bài toán, báo cáo cả hai giúp thấy hình dạng phân bố lỗi: nếu RMSE lớn hơn MAE nhiều, có thể tồn tại một số lỗi lớn hoặc đuôi lỗi nặng. Đây là tín hiệu để phân tích thêm, không phải kết luận nguyên nhân.

## 5. So sánh MAE và RMSE bằng một ví dụ

Xét hai mô hình trên cùng bốn quan sát:

| Quan sát | Actual | Forecast A | Absolute error A | Forecast B | Absolute error B |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 100 | 95 | 5 | 100 | 0 |
| 2 | 100 | 105 | 5 | 100 | 0 |
| 3 | 100 | 95 | 5 | 100 | 0 |
| 4 | 100 | 105 | 5 | 140 | 40 |

Mô hình A có:

\[
MAE_A=5,\qquad RMSE_A=5.
\]

Mô hình B có:

\[
MAE_B=10,\qquad RMSE_B=20.
\]

Mô hình B dự báo chính xác ba quan sát nhưng mắc một lỗi lớn. MAE của B gấp đôi A; RMSE của B lớn gấp bốn A. Nếu lỗi lớn gây hậu quả nghiêm trọng, RMSE làm rõ rủi ro này. Nếu cần đánh giá mức lệch điển hình, MAE cho một góc nhìn khác.

Không nên chọn metric chỉ vì nó làm mô hình mình thích trông tốt hơn. Hãy xác định chi phí lỗi và metric chính trước khi so sánh mô hình.

## 6. Mean Absolute Scaled Error (MASE)

MAE và RMSE vẫn phụ thuộc thang đo. Một chuỗi doanh thu có thể có MAE 500.000 đồng, trong khi một chuỗi số lượt truy cập có MAE 20 lượt. Không thể kết luận chuỗi thứ hai được dự báo tốt hơn chỉ vì con số nhỏ hơn.

**Mean Absolute Scaled Error (MASE)** chuẩn hóa MAE dự báo bằng MAE của một phương pháp naïve tính trên tập huấn luyện. Với chuỗi không mùa vụ, mẫu số là sai số tuyệt đối trung bình của dự báo naïve một bước:

\[
MASE=
\frac{
\frac{1}{n}\sum_{t=1}^{n}|y_t-\hat y_t|
}{
\frac{1}{T-1}\sum_{t=2}^{T}|y_t-y_{t-1}|
}.
\]

Trong đó:

- n: số dự báo được đánh giá.
- T: số quan sát trong tập huấn luyện.
- Tử số: MAE trên tập đánh giá.
- Mẫu số: MAE của naïve one-step trên tập huấn luyện.

### 6.1. Mô hình naïve là gì?

Với naïve forecast một bước:

\[
\hat y_t^{naive}=y_{t-1}.
\]

Giá trị dự báo ở bước tiếp theo bằng giá trị vừa quan sát. Sai số của baseline trên train là:

\[
|y_t-y_{t-1}|,\quad t=2,\ldots,T.
\]

MASE chia MAE của mô hình cho mức sai số tham chiếu này.

### 6.2. Diễn giải MASE

- MASE < 1: MAE ngoài mẫu của mô hình nhỏ hơn MAE tham chiếu naïve tính trên train.
- MASE = 1: hai đại lượng bằng nhau.
- MASE > 1: MAE ngoài mẫu của mô hình lớn hơn MAE tham chiếu.

MASE không phải xác suất và không có đơn vị. Nó giúp so sánh sai số đã scale giữa các chuỗi có đơn vị hoặc quy mô khác nhau, miễn là cách tính mẫu số phù hợp và được ghi rõ.

Lưu ý: MASE < 1 không tự động chứng minh mô hình thắng naïve trên cùng tập test. Mẫu số MASE là sai số naïve trên train; muốn so sánh trực tiếp hai mô hình trên test, hãy tính MAE test của mô hình và MAE test của naïve forecast được tạo tại cùng forecast origins.

### 6.3. Seasonal MASE

Với chuỗi có mùa vụ chu kỳ m, có thể dùng seasonal naïve làm mẫu số:

\[
MASE_{seasonal}=
\frac{
\frac{1}{n}\sum |y_t-\hat y_t|
}{
\frac{1}{T-m}\sum_{t=m+1}^{T}|y_t-y_{t-m}|
}.
\]

Ví dụ:

- Dữ liệu theo ngày có mùa vụ tuần: m=7.
- Dữ liệu theo tháng có mùa vụ năm: m=12.
- Dữ liệu theo giờ có chu kỳ ngày: m=24, nếu chu kỳ đó phù hợp.

Seasonal naïve dự báo giá trị bằng quan sát ở cùng vị trí của chu kỳ trước. Mẫu số cần dùng đúng m đã chọn từ hiểu biết về tần suất và mùa vụ, không chọn tùy tiện để làm metric nhỏ đi.

### 6.4. MASE và nhiều chuỗi

MASE hữu ích trong bài toán có nhiều chuỗi khác quy mô. Mỗi chuỗi có mẫu số riêng tính từ train của chính chuỗi đó, sau đó có thể tổng hợp MASE qua các chuỗi.

Tuy nhiên, nếu một chuỗi gần như hằng số, mẫu số có thể rất nhỏ; MASE của chuỗi đó sẽ nhạy với sai số nhỏ. Nếu chuỗi hoàn toàn không đổi trong train, mẫu số bằng 0 và MASE không xác định. Không được âm thầm thêm epsilon rồi trình bày kết quả như MASE chuẩn; cần nêu rõ chuỗi không có scale tham chiếu và chọn cách đánh giá khác hoặc quy tắc riêng.

### 6.5. MASE không thay thế metric nghiệp vụ

MASE scale-free hơn MAE, nhưng không tự thể hiện chi phí tồn kho, thiếu hàng, công suất dư hoặc mức độ quan trọng của từng thời điểm. Một dự báo có MASE thấp vẫn có thể bỏ lỡ các đỉnh nhu cầu có ý nghĩa vận hành.

## 7. Ví dụ tính MASE

Giả sử tập train có:

\[
y_{train}=(80,100,90,120,110).
\]

Sai số naïve một bước:

\[
|100-80|=20,\quad
|90-100|=10,\quad
|120-90|=30,\quad
|110-120|=10.
\]

Mẫu số MASE:

\[
scale=\frac{20+10+30+10}{4}=17{,}5.
\]

Trên tập test, MAE của mô hình là 12,5 như ví dụ trước. Khi đó:

\[
MASE=\frac{12{,}5}{17{,}5}\approx0{,}714.
\]

MASE nhỏ hơn 1 vì MAE test của mô hình thấp hơn MAE naïve một bước trên train.

### 7.1. Ví dụ seasonal MASE

Vẫn dùng chuỗi train trên, nếu chọn chu kỳ m=2, các sai số seasonal naïve trong train là:

\[
|90-80|=10,\quad
|120-100|=20,\quad
|110-90|=20.
\]

Mẫu số seasonal:

\[
scale_{seasonal}=\frac{10+20+20}{3}=16{,}667.
\]

Với cùng MAE test 12,5:

\[
MASE_{seasonal}=\frac{12{,}5}{16{,}667}\approx0{,}75.
\]

Hai kết quả khác nhau vì baseline tham chiếu khác nhau. Khi báo cáo, phải ghi rõ MASE dùng naïve một bước hay seasonal naïve với chu kỳ m nào.

## 8. Các metric phần trăm và MAPE

Metric phần trăm hấp dẫn vì dễ trao đổi như "sai số trung bình 8%". Nhưng mẫu số thường là actual, nên các giá trị actual bằng 0 hoặc gần 0 tạo vấn đề.

### 8.1. Mean Absolute Percentage Error (MAPE)

MAPE được định nghĩa:

\[
MAPE=\frac{100\%}{n}
\sum_{t=1}^{n}
\left|\frac{y_t-\hat y_t}{y_t}\right|.
\]

MAPE lấy phần trăm sai số tuyệt đối theo từng quan sát rồi tính trung bình.

### 8.2. Khi actual bằng 0

Nếu \(y_t=0\), phép chia cho actual không xác định. MAPE không có giá trị chuẩn cho quan sát này. Một số thư viện bỏ qua, thay bằng epsilon hoặc trả vô cực; các lựa chọn đó tạo ra metric khác nhau và phải được ghi rõ.

Ví dụ nhu cầu của một sản phẩm trong ngày bằng 0 nhưng mô hình dự báo 5 đơn vị. Sai số tuyệt đối là 5, nhưng MAPE không xác định vì mẫu số bằng 0.

### 8.3. Khi actual gần 0

Nếu actual rất nhỏ, sai số tuyệt đối nhỏ vẫn tạo phần trăm rất lớn:

- Actual = 1, forecast = 2: absolute error = 1, percentage error = 100%.
- Actual = 100, forecast = 101: absolute error = 1, percentage error = 1%.

Hai trường hợp có cùng sai số tuyệt đối nhưng MAPE khác nhau 100 lần. MAPE có thể bị chi phối bởi những thời điểm có actual nhỏ, dù các thời điểm đó không quan trọng nhất về nghiệp vụ.

### 8.4. MAPE không đối xứng theo hướng dự báo

Với actual dương, forecast cao gấp đôi actual tạo phần trăm sai số 100%; forecast bằng một nửa actual tạo sai số 50%. Vì vậy, MAPE không phạt đối xứng việc dự báo gấp đôi và dự báo bằng một nửa.

### 8.5. MAPE có thể khó tổng hợp

MAPE trung bình từng quan sát cho trọng số tương đối lớn hơn đối với các actual nhỏ. Khi tổng hợp nhiều chuỗi, một chuỗi có giá trị nhỏ có thể ảnh hưởng tương đương một chuỗi lớn nếu mỗi điểm được cho trọng số như nhau. Cần cân nhắc mục tiêu macro hay weighted aggregation.

### 8.6. Khi nào MAPE có thể dùng?

MAPE có thể hữu ích nếu:

- Actual luôn dương và không gần 0.
- Các giá trị có ý nghĩa tỷ lệ.
- Người dùng hiểu cách metric cho trọng số tương đối.
- Quy tắc xử lý missing và phạm vi đánh giá được ghi rõ.

Nếu có nhiều giá trị 0 hoặc gần 0, hãy cân nhắc MAE, RMSE, MASE, WAPE hoặc metric theo mục tiêu khác thay vì cố sửa MAPE bằng một epsilon tùy ý.

## 9. sMAPE và WAPE

### 9.1. Symmetric Mean Absolute Percentage Error (sMAPE)

Một định nghĩa phổ biến:

\[
sMAPE=
\frac{100\%}{n}\sum_{t=1}^{n}
\frac{2|y_t-\hat y_t|}
{|y_t|+|\hat y_t|}.
\]

Với quy ước này, mỗi thành phần nằm trong khoảng 0 đến 2, nên sMAPE nằm trong khoảng 0% đến 200%. Một số tài liệu dùng hệ số hoặc mẫu số khác; vì vậy, luôn ghi công thức cụ thể khi báo cáo.

### 9.2. sMAPE có giải quyết hoàn toàn vấn đề của MAPE không?

Không. sMAPE giảm sự phụ thuộc một chiều vào actual bằng cách dùng tổng độ lớn actual và forecast ở mẫu số, nhưng vẫn có vấn đề:

- Nếu cả actual và forecast đều bằng 0, mẫu số bằng 0; cần quy ước giá trị cho trường hợp này.
- Nếu cả hai gần 0, tỷ số vẫn có thể nhạy với biến động nhỏ.
- Metric có thể khó diễn giải hơn MAPE.
- Các biến thể sMAPE không thống nhất giữa nguồn và thư viện.
- Nó vẫn là metric phần trăm, không trực tiếp phản ánh chi phí tuyệt đối.

Nếu dùng quy ước cả actual và forecast cùng bằng 0 đóng góp 0, cần nêu rõ. Không nên gọi mọi biến thể là một định nghĩa duy nhất.

### 9.3. Weighted Absolute Percentage Error (WAPE)

WAPE thường được định nghĩa:

\[
WAPE=
\frac{\sum_{t=1}^{n}|y_t-\hat y_t|}
{\sum_{t=1}^{n}|y_t|}\times100\%.
\]

WAPE cộng sai số tuyệt đối trước rồi chia cho tổng độ lớn actual. Với dữ liệu không âm, mẫu số là tổng actual.

Ưu điểm:

- Không chia từng sai số cho từng actual, nên tránh việc một actual nhỏ đơn lẻ tạo phần trăm cực lớn như MAPE.
- Dễ diễn giải trên tổng khối lượng.
- Có thể hữu ích khi mục tiêu là tỷ lệ tổng sai số tuyệt đối so với tổng nhu cầu.

Giới hạn:

- Nếu tổng độ lớn actual bằng 0, WAPE không xác định.
- Chuỗi hoặc thời điểm có khối lượng lớn chi phối kết quả.
- Không tương đương trung bình MAPE; hai metric có thể xếp hạng mô hình khác nhau.
- Không phản ánh bias vì dùng trị tuyệt đối.

### 9.4. WAPE không phải MAPE có trọng số tùy ý

Với actual không âm:

\[
WAPE=\sum_t
\left(\frac{y_t}{\sum_j y_j}\right)
\left|\frac{y_t-\hat y_t}{y_t}\right|\times100\%,
\]

cho các \(y_t>0\), nếu các điểm actual bằng 0 được xử lý riêng. Như vậy WAPE có thể được hiểu là tỷ lệ phần trăm lỗi theo từng điểm được trọng số bởi actual. Các điểm có quy mô lớn có ảnh hưởng lớn hơn.

## 10. Đo bias và chiều sai số

MAE, RMSE, MASE và các metric absolute đều bỏ dấu sai số. Một mô hình dự báo thấp liên tục và một mô hình dự báo cao liên tục có thể có MAE giống nhau.

### 10.1. Mean Error (ME)

Với quy ước \(e_t=y_t-\hat y_t\):

\[
ME=\frac{1}{n}\sum_{t=1}^{n}(y_t-\hat y_t).
\]

- ME dương: mô hình có xu hướng dự báo thấp.
- ME âm: mô hình có xu hướng dự báo cao.
- ME gần 0: tổng sai lệch có dấu gần cân bằng.

ME gần 0 không bảo đảm dự báo chính xác: under-forecast và over-forecast có thể triệt tiêu nhau.

### 10.2. Mean Percentage Error

Một định nghĩa MPE:

\[
MPE=\frac{100\%}{n}\sum_{t=1}^{n}
\frac{y_t-\hat y_t}{y_t}.
\]

MPE kế thừa vấn đề actual bằng 0/gần 0 của MAPE và còn cho phép các sai số trái dấu triệt tiêu nhau. Nếu cần theo dõi bias, ME hoặc bias chuẩn hóa phù hợp thường dễ kiểm soát hơn.

### 10.3. Forecast bias theo tổng

Có thể báo cáo:

\[
Bias=\sum_t(\hat y_t-y_t)
\]

hoặc tỷ lệ bias theo tổng actual khi mẫu số có ý nghĩa:

\[
Bias\%=
\frac{\sum_t(\hat y_t-y_t)}
{\sum_t y_t}\times100\%.
\]

Ở quy ước này, Bias% dương nghĩa tổng dự báo cao hơn tổng thực tế. Hãy ghi rõ chiều dấu vì một số tổ chức định nghĩa forecast error theo hướng ngược lại.

## 11. Chọn metric theo bài toán

Không có metric tốt nhất cho mọi chuỗi. Hãy bắt đầu từ câu hỏi nghiệp vụ và cấu trúc dữ liệu.

| Tình huống | Metric nên xem | Lý do |
| --- | --- | --- |
| Cần biết lệch trung bình bao nhiêu đơn vị | MAE | Dễ diễn giải theo đơn vị gốc |
| Sai số rất lớn gây chi phí đặc biệt cao | RMSE cùng MAE | RMSE phạt mạnh lỗi lớn |
| So sánh nhiều chuỗi khác quy mô | MASE hoặc RMSSE | Chuẩn hóa theo baseline train |
| Actual luôn dương và không gần 0 | MAPE có thể bổ sung | Diễn giải theo phần trăm |
| Có nhiều actual bằng 0 hoặc gần 0 | MAE, MASE, WAPE tùy mục tiêu | Tránh chia cho từng actual nhỏ |
| Quan tâm tỷ lệ tổng sai số so với tổng nhu cầu | WAPE | Các điểm lớn có trọng số theo khối lượng |
| Cần biết mô hình dự báo cao hay thấp | ME hoặc Bias% | Giữ dấu sai số |
| Nhu cầu có mùa vụ rõ | Seasonal MASE/RMSSE và seasonal naïve test baseline | Dùng chu kỳ mùa vụ làm tham chiếu |
| Nhiều horizon | Metric riêng theo horizon | Sai số thay đổi theo khoảng dự báo |

### 11.1. Metric phải khớp hàm mất mát và chi phí

Nếu chi phí thiếu hàng cao hơn chi phí tồn kho dư, loss đối xứng như MAE có thể chưa phản ánh mục tiêu vận hành. Có thể cần:

- Pinball loss cho quantile forecast.
- Weighted error hoặc asymmetric loss cho under-forecast và over-forecast.
- Service-level hoặc inventory cost metric trong bài toán tồn kho.
- Metric theo ngưỡng hoặc theo sự kiện cho cảnh báo đỉnh nhu cầu.

Không nên ép mọi mục tiêu vào một metric duy nhất. Có thể chọn một metric chính để tối ưu và một số metric phụ để kiểm soát tác dụng phụ.

### 11.2. Chọn metric trước khi xem kết quả

Nếu xem kết quả rồi mới chọn metric thuận lợi nhất, việc đánh giá dễ bị thiên lệch. Hãy xác định:

1. Metric chính.
2. Metric phụ và cách diễn giải.
3. Baseline cần vượt qua.
4. Cách tổng hợp qua series/horizon.
5. Quy tắc xử lý zero, missing và chuỗi hằng.
6. Khoảng thời gian đánh giá.

Ghi lại các lựa chọn này trước khi so sánh mô hình.

## 12. Baseline cho dự báo chuỗi thời gian

Một metric chỉ có ý nghĩa tương đối khi biết mô hình có tốt hơn một baseline hợp lý hay không.

### 12.1. Naïve forecast

Với chuỗi không có mùa vụ rõ:

\[
\hat y_{T+h|T}=y_T.
\]

Mọi horizon tương lai đều dùng giá trị quan sát gần nhất.

### 12.2. Seasonal naïve

Với chu kỳ mùa vụ m:

\[
\hat y_{T+h|T}=y_{T+h-m\lceil h/m\rceil}
\]

nghĩa là lặp lại chu kỳ quan sát gần nhất cho các horizon xa hơn. Với horizon từ 1 đến m, công thức rút gọn thành \(\hat y_{T+h|T}=y_{T+h-m}\); khi horizon vượt m, chỉ số được lùi thêm nguyên chu kỳ để luôn trỏ về một quan sát đã biết tại forecast origin.

### 12.3. Mean hoặc drift baseline

- Mean forecast dự báo trung bình train cho mọi horizon.
- Drift forecast ngoại suy xu hướng trung bình từ đầu đến cuối train.

Baseline nào phù hợp phụ thuộc chuỗi. Một mô hình phức tạp nên được so sánh với baseline ngây thơ, baseline mùa vụ và baseline nghiệp vụ đang dùng.

### 12.4. Baseline phải được tạo tại cùng forecast origin

Khi so sánh mô hình với naïve trên test, cả hai phải dùng cùng thời điểm phát hành và cùng thông tin lịch sử. Không được tạo baseline bằng actual tương lai đã biết sau forecast origin.

## 13. Thiết kế đánh giá ngoài mẫu

### 13.1. Holdout theo thời gian

Một quy trình đơn giản:

1. Chọn cutoff thời gian.
2. Dùng dữ liệu trước cutoff để fit mô hình.
3. Dự báo khoảng thời gian sau cutoff.
4. Chỉ sau khi actual xuất hiện mới tính metric.

Không xáo trộn ngẫu nhiên các quan sát thời gian như một bài toán IID thông thường nếu mục tiêu là dự báo tương lai.

### 13.2. Rolling-origin evaluation

Rolling-origin evaluation lặp lại quá trình fit hoặc cập nhật tại nhiều forecast origins:

```text
Fold 1: [------ train ------] [test]
Fold 2: [--------- train ---------] [test]
Fold 3: [-------------- train --------------] [test]
        thời gian tăng dần ---------------------------------------->
```

Có hai cách thường gặp:

- **Expanding window:** tập train mở rộng khi thời gian tiến lên.
- **Sliding window:** tập train giữ độ dài cố định và bỏ dữ liệu quá cũ.

Mỗi fold cần tạo dự báo thật sự ngoài mẫu. Không dùng actual trong test của fold trước làm đặc trưng cho dự báo trước thời điểm nó xảy ra.

### 13.3. Nhiều forecast origins và nhiều horizon

Nếu hệ thống phát hành dự báo mỗi ngày cho 1, 7 và 14 ngày tới, hãy đánh giá từng horizon trên nhiều origins. Có thể báo cáo:

| Horizon | Các dự báo được so sánh | Metric báo cáo |
| --- | --- | --- |
| 1 ngày | Nhiều forecast origins, mỗi lần dự báo 1 ngày tới | MAE, RMSE, MASE tại horizon 1 |
| 7 ngày | Nhiều forecast origins, mỗi lần dự báo 7 ngày tới | MAE, RMSE, MASE tại horizon 7 |
| 14 ngày | Nhiều forecast origins, mỗi lần dự báo 14 ngày tới | MAE, RMSE, MASE tại horizon 14 |

Mỗi dòng được tính trên các cặp actual–forecast tương ứng đúng horizon. Không lấy trung bình dự báo ở các horizon khác nhau rồi so với một actual duy nhất.

### 13.4. Tránh leakage

- Scaling, imputation và feature selection chỉ fit trên train của từng fold.
- Rolling statistics phải kết thúc trước forecast origin.
- Không dùng target hoặc lag được tính từ tương lai.
- Mẫu số MASE/RMSSE phải được tính từ train tương ứng của từng fold.
- Nếu dùng dữ liệu ngoại sinh như thời tiết hoặc giá, phải dùng phiên bản forecast/plan có sẵn tại forecast origin, không dùng actual tương lai.
- Điều chỉnh hyperparameter bằng validation, giữ test cuối độc lập.

## 14. Tổng hợp metric qua nhiều chuỗi

Trong bài toán dự báo nhiều sản phẩm, cửa hàng hoặc cảm biến, cách tổng hợp có thể làm thay đổi kết luận.

### 14.1. Pooled MAE

Gộp mọi cặp actual–forecast:

\[
MAE_{pooled}=
\frac{\sum_{i=1}^{S}\sum_{t=1}^{n_i}
|y_{i,t}-\hat y_{i,t}|}
{\sum_{i=1}^{S}n_i}.
\]

Chuỗi có nhiều quan sát hơn đóng góp nhiều trọng số hơn.

### 14.2. Macro average MAE

Tính MAE riêng từng chuỗi rồi lấy trung bình:

\[
MAE_{macro}=
\frac{1}{S}\sum_{i=1}^{S}MAE_i.
\]

Mỗi chuỗi có trọng số bằng nhau, bất kể quy mô hoặc số quan sát. Cách này giúp chuỗi nhỏ không bị chìm trong tổng sai số của chuỗi lớn, nhưng có thể khiến một chuỗi rất ít quan sát ảnh hưởng ngang một chuỗi dài.

### 14.3. Tổng hợp MASE

Tính mẫu số scale từ train riêng cho từng chuỗi, sau đó tính MASE_i. Có thể báo cáo trung bình macro MASE và phân vị của MASE_i. Cần nêu cách xử lý chuỗi có mẫu số bằng 0 hoặc không đủ độ dài.

Không nên gộp tất cả chuỗi thành một chuỗi dài rồi tính một mẫu số MASE duy nhất; cách đó có thể tạo chênh lệch giả giữa ranh giới các series.

### 14.4. Báo cáo phân phối thay vì chỉ trung bình

Ngoài mean, nên xem median, percentile 90/95, tỷ lệ chuỗi có MASE < 1 và số chuỗi không tính được metric. Một mô hình có trung bình tốt nhưng rất tệ ở một nhóm chuỗi quan trọng cần được phát hiện.

## 15. Thực hành Python: tính MAE, RMSE, MASE và metric phần trăm

Ví dụ dùng NumPy để tính metric trên một chuỗi. Các hàm dưới đây kiểm tra độ dài và giá trị hữu hạn để tránh âm thầm tính trên dữ liệu lỗi.

### 15.1. Tạo dữ liệu ví dụ

```python
import numpy as np

y_train = np.array([80, 100, 90, 120, 110], dtype=float)
y_true = np.array([100, 120, 80, 90], dtype=float)
y_pred = np.array([110, 100, 70, 100], dtype=float)
```

### 15.2. Hàm kiểm tra và MAE/RMSE

```python
def validate_pair(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    if y_true.shape != y_pred.shape:
        raise ValueError("Actual and forecast shapes must match.")
    if y_true.size == 0:
        raise ValueError("At least one forecast is required.")
    if not np.isfinite(y_true).all():
        raise ValueError("Actual values must be finite.")
    if not np.isfinite(y_pred).all():
        raise ValueError("Forecast values must be finite.")

    return y_true, y_pred


def mae(y_true, y_pred):
    y_true, y_pred = validate_pair(y_true, y_pred)
    return np.mean(np.abs(y_true - y_pred))


def rmse(y_true, y_pred):
    y_true, y_pred = validate_pair(y_true, y_pred)
    return np.sqrt(np.mean((y_true - y_pred) ** 2))


print("MAE:", mae(y_true, y_pred))
print("RMSE:", rmse(y_true, y_pred))
```

Kết quả tương ứng MAE = 12,5 và RMSE xấp xỉ 13,23.

### 15.3. Hàm MASE

```python
def mase(y_train, y_true, y_pred, seasonality=1):
    y_true, y_pred = validate_pair(y_true, y_pred)
    y_train = np.asarray(y_train, dtype=float)

    if not np.isfinite(y_train).all():
        raise ValueError("Training values must be finite.")
    if seasonality < 1 or len(y_train) <= seasonality:
        raise ValueError("Training series is too short for this seasonality.")

    scale = np.mean(
        np.abs(y_train[seasonality:] - y_train[:-seasonality])
    )
    if scale == 0:
        raise ValueError(
            "MASE is undefined because the training scale is zero."
        )

    return mae(y_true, y_pred) / scale


print("Non-seasonal MASE:", mase(y_train, y_true, y_pred))
print("Seasonal MASE (m=2):", mase(
    y_train, y_true, y_pred, seasonality=2
))
```

Hàm dùng seasonality=1 cho naïve một bước. Với dữ liệu mùa vụ, truyền đúng chu kỳ m. Trong rolling-origin evaluation, gọi hàm với phần train riêng của từng fold.

### 15.4. MAPE với quy tắc zero rõ ràng

Hàm sau chỉ tính trên các actual khác 0 và trả thêm tỷ lệ quan sát được giữ lại. Đây là MAPE trên tập con actual khác 0, không phải giải pháp phổ quát cho chuỗi có zero:

```python
def mape_nonzero(y_true, y_pred):
    y_true, y_pred = validate_pair(y_true, y_pred)
    mask = y_true != 0

    if not mask.any():
        raise ValueError("MAPE is undefined: all actual values are zero.")

    value = np.mean(
        np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])
    ) * 100
    coverage = mask.mean()
    return value, coverage


mape_value, mape_coverage = mape_nonzero(y_true, y_pred)
print("MAPE on non-zero actuals:", mape_value)
print("Fraction included:", mape_coverage)
```

Khi báo cáo MAPE này, phải công bố số lượng/tỷ lệ actual bằng 0 bị loại và đánh giá liệu các điểm bị loại có phải nhóm quan trọng hay không.

### 15.5. sMAPE và WAPE

```python
def smape(y_true, y_pred):
    y_true, y_pred = validate_pair(y_true, y_pred)
    denominator = np.abs(y_true) + np.abs(y_pred)
    numerator = 2 * np.abs(y_true - y_pred)

    # Convention: actual=forecast=0 contributes zero.
    terms = np.divide(
        numerator,
        denominator,
        out=np.zeros_like(numerator, dtype=float),
        where=denominator != 0,
    )
    return np.mean(terms) * 100


def wape(y_true, y_pred):
    y_true, y_pred = validate_pair(y_true, y_pred)
    denominator = np.sum(np.abs(y_true))
    if denominator == 0:
        raise ValueError("WAPE is undefined when all actuals are zero.")
    return np.sum(np.abs(y_true - y_pred)) / denominator * 100


print("sMAPE:", smape(y_true, y_pred))
print("WAPE:", wape(y_true, y_pred))
```

Hàm sMAPE sử dụng biến thể hệ số 2 ở tử số và quy ước cả actual lẫn forecast bằng 0 đóng góp 0. WAPE dùng tổng trị tuyệt đối actual ở mẫu số. Khi dùng thư viện khác, hãy kiểm tra công thức vì tên metric có thể giống nhưng quy ước triển khai khác nhau.

### 15.6. Mean Error để kiểm tra bias

```python
def mean_error(y_true, y_pred):
    y_true, y_pred = validate_pair(y_true, y_pred)
    return np.mean(y_true - y_pred)


print("Mean error (positive means under-forecast):",
      mean_error(y_true, y_pred))
```

### 15.7. Đánh giá theo horizon

Nếu ma trận dự báo có shape (n_origins, n_horizons), có thể tính metric riêng theo cột:

```python
def metrics_by_horizon(actual, forecast):
    actual = np.asarray(actual, dtype=float)
    forecast = np.asarray(forecast, dtype=float)

    if actual.shape != forecast.shape or actual.ndim != 2:
        raise ValueError("Expected matching 2D arrays.")

    rows = []
    for h in range(actual.shape[1]):
        rows.append({
            "horizon": h + 1,
            "MAE": mae(actual[:, h], forecast[:, h]),
            "RMSE": rmse(actual[:, h], forecast[:, h]),
        })
    return rows
```

Hàm này giả định mỗi cột là cùng một horizon qua nhiều forecast origins và không có missing. Với dữ liệu thiếu, cần căn chỉnh hoặc lọc theo quy tắc đã công bố trước khi gọi metric.

## 16. Phân tích sai số sau khi tính metric

Metric tổng hợp chỉ là điểm bắt đầu. Sau khi tính, cần xem lỗi xuất hiện ở đâu và vì sao.

### 16.1. Sai số theo thời gian

Vẽ actual, forecast và error theo thời gian để tìm:

- Bias kéo dài.
- Sai số tăng sau một thay đổi quy trình.
- Mô hình bỏ lỡ đỉnh hoặc đáy.
- Mùa vụ không được mô hình hóa.
- Sai số lớn tập trung vào ngày lễ hoặc chiến dịch.

### 16.2. Sai số theo horizon

Một mô hình có thể rất tốt ở horizon 1 nhưng kém ở horizon 14. Báo cáo theo horizon giúp quyết định mô hình phù hợp cho tác vụ nào.

### 16.3. Sai số theo phân khúc

Phân tích theo:

- Sản phẩm hoặc nhóm sản phẩm.
- Cửa hàng hoặc khu vực.
- Ngày thường/cuối tuần.
- Mùa vụ và chiến dịch.
- Nhóm chuỗi có quy mô nhỏ/lớn.

Không nên chỉ báo cáo metric tổng nếu một nhóm quan trọng bị dự báo kém.

### 16.4. Phân phối absolute error

Ngoài MAE, hãy xem median absolute error và percentile 90/95. Nếu percentile 95 rất cao so với median, mô hình có thể có một nhóm nhỏ dự báo cực kém. Cần xác định đó là outlier, dữ liệu lỗi hay một chế độ vận hành đặc biệt.

### 16.5. Kiểm tra residual pattern

Nếu sai số có tự tương quan, mô hình có thể chưa khai thác hết cấu trúc thời gian. Nếu sai số thay đổi theo mức actual, phương sai lỗi có thể không đồng nhất. Nếu sai số có bias theo giờ/ngày, đặc trưng mùa vụ hoặc lịch vận hành có thể chưa đầy đủ.

Không nên kết luận mô hình tốt chỉ từ MAE/RMSE thấp; cần kiểm tra cấu trúc sai số và sự ổn định theo thời gian.

## 17. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| So sánh MAE giữa hai chuỗi khác đơn vị | Kết luận sai về chất lượng tương đối | Dùng MASE/RMSSE hoặc metric theo mục tiêu |
| Chỉ báo cáo RMSE | Bỏ qua mức lệch điển hình và bias | Báo cáo thêm MAE và mean error |
| Coi MASE < 1 là chắc chắn thắng naïve trên test | Diễn giải sai mẫu số train | Tính thêm naïve test error tại cùng forecast origins |
| Tính mẫu số MASE từ cả train và test | Leakage và scale sai | Tính mẫu số chỉ từ train của từng fold |
| Dùng seasonal period không phù hợp | Baseline scale không phản ánh mùa vụ | Chọn m theo tần suất và chu kỳ đã biết |
| Mẫu số MASE bằng 0 nhưng vẫn chia | Metric vô hạn hoặc không xác định | Báo riêng chuỗi hằng, không che bằng epsilon |
| Dùng MAPE khi actual bằng 0 | Chia cho 0 | Chọn metric khác hoặc công bố quy tắc loại zero |
| Dùng MAPE khi actual gần 0 | Một vài điểm chi phối metric | Kiểm tra phân phối actual và dùng MAE/MASE/WAPE |
| Cho rằng sMAPE không có vấn đề với zero | Có thể gặp 0/0 và near-zero instability | Ghi biến thể và quy ước zero |
| Coi WAPE và MAPE giống nhau | Trọng số tổng hợp khác nhau | Ghi công thức và mục tiêu của metric |
| Bỏ qua bias vì MAE thấp | Dự báo có thể liên tục cao/thấp | Xem ME hoặc Bias% |
| Gộp mọi horizon | Che giấu horizon yếu | Báo cáo metric theo từng horizon |
| Random split cho forecast tương lai | Đánh giá có thể dùng thông tin tương lai | Dùng temporal holdout/rolling origin |
| So sánh baseline và mô hình ở forecast origins khác nhau | So sánh không công bằng | Dùng cùng origin, horizon và actual |
| Bỏ qua missing hoặc ghép sai timestamp | Metric tính trên cặp không tương ứng | Kiểm tra index, frequency và quy tắc missing |
| Chỉ xem trung bình qua nhiều series | Chuỗi nhỏ hoặc nhóm yếu bị che khuất | Báo macro, pooled và phân phối metric |

## 18. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Tính MAE và RMSE

Actual:

\[
(40,50,60,80).
\]

Forecast:

\[
(45,45,70,70).
\]

1. Tính sai số có dấu theo quy ước actual trừ forecast.
2. Tính MAE.
3. Tính RMSE.
4. Giải thích vì sao hai metric khác nhau.

### Bài tập 2 — Tính MASE

Training series:

\[
(10,13,12,16,15).
\]

Test MAE của mô hình là 2.

1. Tính mẫu số naïve một bước từ train.
2. Tính MASE.
3. Diễn giải kết quả.
4. Vì sao không được dùng test để tính mẫu số?

### Bài tập 3 — MAPE và actual bằng 0

Actual:

\[
(0,2,100).
\]

Forecast:

\[
(5,3,90).
\]

1. MAPE chuẩn có xác định trên cả ba điểm không?
2. Nếu chỉ tính trên actual khác 0, MAPE là bao nhiêu?
3. Tỷ lệ quan sát được giữ lại là bao nhiêu?
4. Vì sao phải công bố tỷ lệ bị loại?

### Bài tập 4 — Chọn metric

Một hệ thống dự báo nhu cầu nhiều sản phẩm. Nhiều sản phẩm có ngày không bán được hàng, tức actual bằng 0; một số sản phẩm có quy mô lớn hơn các sản phẩm khác hàng nghìn lần.

1. Vì sao MAPE có thể không phù hợp?
2. MAE và WAPE nhấn mạnh khía cạnh nào?
3. MASE giúp ích gì khi so sánh các chuỗi khác quy mô?
4. Nên báo cáo thêm metric nào để kiểm tra bias?

### Bài tập 5 — Rolling-origin evaluation

Một mô hình được đánh giá bằng ba forecast origins theo tháng. Mỗi origin dự báo 1, 7 và 30 ngày tiếp theo.

1. Vì sao cần tính metric riêng cho từng horizon?
2. Mẫu số MASE ở mỗi fold nên được tính từ dữ liệu nào?
3. Nếu dữ liệu thời tiết được dùng làm feature, cần lấy phiên bản nào?

### Bài tập 6 — Tổng hợp nhiều chuỗi

Chuỗi A có 10.000 quan sát và MAE 20. Chuỗi B có 100 quan sát và MAE 100.

1. Pooled MAE có xu hướng bị chuỗi nào chi phối?
2. Macro average MAE bằng bao nhiêu?
3. Vì sao nên báo cáo cả hai?

### Gợi ý tự đối chiếu

**Bài 1:** Sai số actual trừ forecast là (-5, 5, -10, 10). MAE = (5+5+10+10)/4 = 7,5. RMSE = \(\sqrt{(25+25+100+100)/4}=\sqrt{62,5}\approx7,91\). RMSE lớn hơn vì bình phương làm lỗi 10 có trọng số lớn hơn lỗi 5.

**Bài 2:** Sai số naïve là 3, 1, 4, 1; mẫu số bằng 9/4 = 2,25. MASE = 2/2,25 ≈ 0,889. MAE test nhỏ hơn scale naïve trên train. Không dùng test để tính scale vì mẫu số phải là tham chiếu chỉ dựa trên thông tin huấn luyện.

**Bài 3:** MAPE chuẩn không xác định trên điểm actual=0. Trên hai điểm còn lại, phần trăm lỗi là 50% và 10%, nên MAPE trên tập con bằng 30%. Coverage = 2/3 ≈ 66,7%. Phải công bố coverage vì điểm zero bị loại có thể là một phần quan trọng của bài toán.

**Bài 4:** MAPE chia cho từng actual nên zero không xác định và actual nhỏ tạo phần trăm lớn. MAE đo sai số tuyệt đối theo đơn vị; WAPE đo tổng sai số tuyệt đối so với tổng actual nên chuỗi lớn có trọng số cao. MASE chuẩn hóa theo baseline train riêng của chuỗi. Có thể xem ME hoặc Bias% để kiểm tra chiều dự báo cao/thấp.

**Bài 5:** Sai số thường tăng theo horizon nên cần tách metric 1, 7 và 30 ngày. Mỗi fold tính scale MASE từ phần train của fold đó. Dùng dự báo thời tiết đã có tại forecast origin, không dùng actual thời tiết tương lai được quan sát sau đó.

**Bài 6:** Pooled MAE bị chuỗi A chi phối do có nhiều quan sát hơn. Macro average MAE = (20+100)/2 = 60. Báo cả hai giúp thấy hiệu quả theo tổng khối lượng và hiệu quả bình quân giữa các chuỗi.

## 19. Ghi nhớ

Đánh giá dự báo cần kết hợp metric, baseline và thiết kế kiểm tra ngoài mẫu:

1. **MAE:** sai số tuyệt đối trung bình, cùng đơn vị với biến mục tiêu.
2. **RMSE:** phạt mạnh sai số lớn và cũng cùng đơn vị với biến mục tiêu.
3. **MASE:** chia MAE dự báo cho sai số naïve trên train; seasonal MASE dùng seasonal naïve với chu kỳ m.
4. **MAPE:** dễ diễn giải nhưng không xác định khi actual bằng 0 và mất ổn định khi actual gần 0.
5. **sMAPE:** có nhiều biến thể, vẫn cần quy ước rõ khi cả actual và forecast gần hoặc bằng 0.
6. **WAPE:** tổng absolute error chia tổng độ lớn actual; nhấn mạnh các điểm có khối lượng lớn và không xác định nếu mẫu số bằng 0.
7. **Bias:** dùng ME hoặc Bias% để biết mô hình thường dự báo cao hay thấp.
8. **Baseline:** so sánh với naïve, seasonal naïve hoặc baseline nghiệp vụ tại cùng forecast origins.
9. **Temporal evaluation:** dùng holdout hoặc rolling origin, fit preprocessing và mẫu số scale chỉ trên train.
10. **Tổng hợp:** báo cáo theo horizon, series và phân khúc; không để một con số trung bình che khuất các trường hợp yếu.

Không có metric nào mô tả đầy đủ chất lượng dự báo trong mọi bối cảnh. Hãy chọn metric theo chi phí sai số, kiểm tra baseline, xác nhận dữ liệu được căn chỉnh đúng thời gian và phân tích các nhóm lỗi trước khi quyết định mô hình có đủ tốt để triển khai hay không.
