# Xử lý thiếu dữ liệu, ngoại lệ và chuẩn hóa theo từng chuỗi

Dữ liệu chuỗi thời gian thường không hoàn hảo. Cảm biến có thể mất kết nối, hệ thống ghi log bỏ lỡ một khoảng thời gian, người dùng không nhập số đo, hoặc một sự kiện hiếm tạo ra giá trị tăng đột biến. Trước khi huấn luyện mô hình, cần phân biệt **giá trị bị thiếu**, **ngoại lệ có ý nghĩa**, **lỗi đo lường** và **khác biệt thang đo giữa các chuỗi**.

Ba quyết định tiền xử lý này liên hệ chặt chẽ:

- **Xử lý thiếu dữ liệu:** xác định vì sao quan sát vắng mặt, chọn cách điền hoặc giữ mask để mô hình biết đâu là dữ liệu không quan sát được.
- **Xử lý ngoại lệ:** phân biệt lỗi cảm biến với biến động thật; không xóa đỉnh hoặc đáy chỉ vì chúng hiếm.
- **Chuẩn hóa theo từng chuỗi:** đưa các chuỗi có mức và đơn vị khác nhau về thang phù hợp, đồng thời tránh rò rỉ thông tin từ tương lai.

Bài thuộc chương **Chuỗi thời gian** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Phân biệt missing value với missing timestamp và dữ liệu bằng 0.
- Giải thích MCAR, MAR và MNAR trong bối cảnh chuỗi thời gian.
- Chọn phương pháp imputation phù hợp với tính nhân quả và mục tiêu dự báo.
- Phát hiện ngoại lệ bằng IQR, MAD, rolling statistics và residual.
- Quyết định khi nào giữ, đánh dấu, sửa, winsorize hoặc loại một ngoại lệ.
- So sánh standardization, min-max scaling và robust scaling theo từng chuỗi.
- Fit imputer/scaler trên train history và áp dụng an toàn cho validation/test.
- Đánh giá chất lượng tiền xử lý bằng masking experiment và downstream forecasting metrics.

## 1. Đọc đúng cấu trúc dữ liệu chuỗi thời gian

Một quan sát thường có dạng:

| series_id | timestamp | value | feature_2 |
|---|---|---:|---:|
| sensor_A | 08:00 | 21.4 | 0.12 |
| sensor_A | 08:05 | 21.6 | 0.14 |
| sensor_A | 08:10 | NA | 0.13 |
| sensor_B | 08:00 | 105.0 | 3.2 |
| sensor_B | 08:05 | 106.5 | 3.4 |

Trong đó:

- series_id xác định thực thể hoặc chuỗi: cảm biến, cửa hàng, sản phẩm, tài khoản...
- timestamp xác định thời điểm quan sát.
- value là biến mục tiêu hoặc biến đo.
- feature khác có thể là biến ngoại sinh, trạng thái hoặc đặc trưng theo thời gian.

### 1.1. Giá trị thiếu khác với thời điểm bị thiếu

Hai tình huống thường bị gộp:

1. Có một hàng cho thời điểm 08:10 nhưng value là NA: timestamp tồn tại, phép đo không có.
2. Không có hàng nào cho thời điểm 08:10: bản ghi thời điểm có thể đã bị mất hoàn toàn.

Nếu chuỗi được kỳ vọng lấy mẫu mỗi 5 phút, cần tạo time grid đều bằng cách reindex theo timestamp rồi đánh dấu các điểm không có bản ghi. Nếu chỉ xử lý các ô NA hiện hữu, những khoảng thời gian vắng mặt hoàn toàn sẽ không được phát hiện.

Ngược lại, không phải chuỗi nào cũng có tần suất đều. Dữ liệu giao dịch, clickstream hoặc sự kiện có thể chỉ xuất hiện khi có hoạt động. Chèn các hàng trống theo một grid tùy tiện có thể tạo ra missingness giả. Trước tiên phải hiểu quy tắc lấy mẫu của nguồn dữ liệu.

### 1.2. Giá trị 0 không đồng nghĩa với thiếu

Giá trị 0 có thể mang ý nghĩa thực:

- Nhiệt độ chênh lệch bằng 0.
- Không có đơn hàng trong một giờ.
- Lưu lượng bằng 0 khi thiết bị dừng.
- Số lỗi trong một khoảng bằng 0.

Chỉ thay 0 thành NA khi đặc tả dữ liệu xác nhận 0 là mã đại diện cho missing. Nếu nhầm lẫn, mô hình sẽ mất các giai đoạn không hoạt động hoặc học sai phân phối.

### 1.3. Kiểm tra timestamp và thứ tự

Trước khi impute:

- Parse timestamp với timezone rõ ràng.
- Sắp xếp theo series_id và timestamp.
- Phát hiện timestamp trùng và xác định quy tắc aggregate.
- Kiểm tra tần suất dự kiến, khoảng cách thời gian bất thường và daylight saving time nếu có.
- Kiểm tra đơn vị đo và thay đổi schema.

Không nên âm thầm lấy hàng đầu tiên khi có timestamp trùng. Có thể cần mean, sum, last observation hoặc quy tắc nghiệp vụ khác tùy loại tín hiệu.

## 2. Cơ chế thiếu dữ liệu

Mẫu thiếu dữ liệu ảnh hưởng trực tiếp đến việc chọn phương pháp điền. Ba khái niệm thống kê thường dùng là MCAR, MAR và MNAR.

### 2.1. MCAR — Missing Completely At Random

Giá trị thiếu hoàn toàn ngẫu nhiên, không phụ thuộc giá trị quan sát được hay giá trị bị thiếu.

Ví dụ gần đúng: một số gói dữ liệu bị mất do lỗi truyền mạng ngẫu nhiên, không liên quan đến tải hoặc nhiệt độ.

Trong MCAR, các quan sát còn lại có thể vẫn đại diện cho phân phối ban đầu nếu cơ chế mất thực sự độc lập. Tuy vậy, xóa mẫu vẫn làm giảm số quan sát và có thể phá vỡ cấu trúc thời gian.

### 2.2. MAR — Missing At Random

Xác suất thiếu phụ thuộc vào các biến đã quan sát được.

Ví dụ: thiết bị thường mất kết nối khi mức pin thấp; trạng thái pin vẫn được ghi lại. Nếu biết trạng thái pin, có thể mô hình hóa một phần cơ chế thiếu.

Khi đó, mask thiếu dữ liệu có thể chứa thông tin hữu ích. Nên giữ biến giải thích việc thiếu và cân nhắc đưa missingness indicator vào mô hình.

### 2.3. MNAR — Missing Not At Random

Xác suất thiếu phụ thuộc vào chính giá trị không quan sát hoặc một yếu tố chưa được quan sát.

Ví dụ: người dùng có xu hướng bỏ qua việc nhập cân nặng khi giá trị thay đổi bất thường; cảm biến ngừng ghi khi vượt ngưỡng an toàn.

MNAR khó xử lý vì giá trị bị thiếu không thể suy ra chỉ từ các quan sát còn lại mà không có giả định bổ sung. Imputation đơn giản có thể tạo thiên lệch. Cần hiểu quy trình sinh dữ liệu, dùng biến phụ trợ hoặc thực hiện phân tích độ nhạy theo nhiều giả định.

### 2.4. Missingness theo thời gian

Trong chuỗi thời gian, cần xem thêm:

- **Gap ngắn:** một vài timestamp liên tiếp bị thiếu.
- **Gap dài:** cả một phiên hoặc nhiều ngày không có dữ liệu.
- **Missing theo mùa:** cuối tuần, ban đêm hoặc ngày nghỉ không ghi nhận.
- **Missing theo trạng thái:** thiết bị tắt, cảm biến lỗi hoặc hệ thống quá tải.
- **Missing theo nhóm:** một số series có tỷ lệ thiếu cao hơn hẳn các series khác.

Tỷ lệ thiếu tổng thể có thể che giấu một chuỗi gần như không có dữ liệu. Nên tính missing rate theo series, theo feature, theo thời gian và theo trạng thái vận hành.

### 2.5. Mask và thời gian từ lần quan sát gần nhất

Định nghĩa mask:

$$
m_t=
\begin{cases}
1,&x_t\text{ được quan sát},\\
0,&x_t\text{ bị thiếu}.
\end{cases}
$$

Ngoài mask, có thể tạo \(\Delta_t\), khoảng thời gian kể từ lần quan sát gần nhất. Hai chuỗi có cùng giá trị điền nhưng thời gian gián đoạn khác nhau có thể mang mức độ bất định khác nhau.

Mô hình có thể nhận đồng thời:

$$
\tilde{x}_t,\quad m_t,\quad \Delta_t,
$$

trong đó \(\tilde{x}_t\) là giá trị đã được điền hoặc biểu diễn đầu vào thay thế. Mask giúp mô hình phân biệt giá trị đo thật với giá trị impute.

## 3. Phát hiện và biểu diễn missingness

### 3.1. Missing rate

Với T thời điểm:

$$
r_{\mathrm{missing}}=
\frac{\sum_{t=1}^{T}(1-m_t)}{T}.
$$

Với nhiều series và nhiều feature, tính tỷ lệ riêng cho từng cặp series-feature, sau đó tổng hợp bằng mean, median và percentile. Không chỉ báo một tỷ lệ chung.

### 3.2. Missingness map

Có thể trực quan hóa mask theo thời gian:

~~~text
Thời gian  ->  t1 t2 t3 t4 t5 t6 t7 t8
sensor_A       1  1  0  0  1  1  1  0
sensor_B       1  0  1  1  1  0  1  1
sensor_C       0  0  0  0  1  1  1  1

1 = quan sát được, 0 = thiếu
~~~

Missingness map cho thấy khoảng trống theo thời gian, series và nhóm feature. Đây là cách nhanh để phát hiện gap dài, cảm biến hỏng hoặc lịch thiếu lặp lại.

### 3.3. Kiểm tra liên hệ giữa mask và biến quan sát

So sánh missing rate theo:

- Giờ trong ngày, ngày trong tuần và mùa.
- Trạng thái thiết bị, tải hệ thống hoặc điều kiện môi trường.
- Giá trị của các biến quan sát khác.
- Series, địa điểm hoặc nhóm người dùng.

Nếu missingness có cấu trúc, việc bỏ qua mask có thể làm mất thông tin. Tuy nhiên, tương quan không tự chứng minh cơ chế MAR; cần dựa trên quy trình thu thập dữ liệu.

## 4. Các phương pháp xử lý giá trị thiếu

Không có phương pháp imputation tốt nhất cho mọi loại chuỗi. Lựa chọn phụ thuộc độ dài gap, tần suất, tính mùa vụ, tính nhân quả và vai trò của biến.

### 4.1. Xóa quan sát hoặc đoạn

Có thể loại bỏ một số hàng nếu:

- Tỷ lệ thiếu rất nhỏ.
- Cơ chế thiếu gần MCAR.
- Mất hàng không phá vỡ cấu trúc hoặc tính đại diện.
- Không làm mất các sự kiện hiếm hoặc khoảng thời gian quan trọng.

Không nên xóa tùy tiện các đoạn gap dài rồi nối hai đầu chuỗi như thể chúng liền nhau. Điều đó có thể tạo bước nhảy thời gian giả.

### 4.2. Forward fill

Forward fill dùng giá trị quan sát gần nhất trong quá khứ:

$$
\hat{x}_t=x_{t^-},
$$

với \(t^-\) là thời điểm gần nhất trước t có quan sát.

Phù hợp hơn với biến trạng thái giữ nguyên cho tới khi có cập nhật, ví dụ trạng thái bật/tắt hoặc cấu hình. Với cảm biến biến đổi liên tục, forward fill kéo dài giá trị cũ có thể tạo plateau giả.

Nên giới hạn gap tối đa được phép fill. Nếu gap dài hơn giới hạn, giữ missing mask hoặc dùng phương pháp khác.

### 4.3. Backward fill

Backward fill dùng quan sát kế tiếp trong tương lai. Nó có thể hữu ích trong xử lý offline khi toàn bộ chuỗi đã có sẵn và mục tiêu không phải dự báo thời gian thực.

Trong forecasting hoặc hệ thống online, backward fill gây leakage vì sử dụng thông tin chưa tồn tại tại thời điểm dự báo. Không dùng giá trị tương lai để lấp input lịch sử trong benchmark dự báo nếu hệ thống triển khai không có quyền truy cập dữ liệu đó.

### 4.4. Interpolation tuyến tính

Với hai điểm quan sát \((t_0,x_0)\) và \((t_1,x_1)\), nội suy tuyến tính:

$$
\hat{x}(t)=x_0+
\frac{t-t_0}{t_1-t_0}(x_1-x_0).
$$

Ưu điểm:

- Đơn giản và dễ kiểm tra.
- Phù hợp với gap ngắn và tín hiệu thay đổi tương đối trơn.
- Có xét khoảng cách timestamp nếu nội suy theo thời gian thực.

Hạn chế:

- Có thể làm phẳng đỉnh/đáy.
- Không phù hợp với biến categorical hoặc trạng thái rời rạc.
- Nội suy giữa hai đầu gap cần điểm tương lai, nên không causal.
- Gap dài làm giả định đường thẳng kém hợp lý.

### 4.5. Spline và phương pháp làm trơn

Spline tạo đường cong mượt qua các điểm quan sát. Có thể phù hợp với tín hiệu liên tục, nhưng spline có nguy cơ overshoot, đặc biệt gần biên hoặc khi dữ liệu có đỉnh nhọn. Cần giới hạn độ dài gap và kiểm tra miền giá trị hợp lệ.

Moving average hoặc smoothing không hẳn là imputation. Nếu dùng để điền missing, phải xác định cửa sổ chỉ dùng quá khứ hay dùng cả hai phía.

### 4.6. Seasonal imputation

Nếu chuỗi có chu kỳ ổn định, có thể dùng quan sát ở cùng pha mùa vụ trước đó:

$$
\hat{x}_t=x_{t-s},
$$

trong đó s là seasonal period, ví dụ 24 cho dữ liệu giờ có chu kỳ ngày hoặc 7 cho dữ liệu ngày có chu kỳ tuần.

Seasonal naive phù hợp làm baseline khi tính mùa vụ rõ. Nhưng nếu xu hướng hoặc chế độ vận hành thay đổi, giá trị chu kỳ trước có thể không còn đại diện.

### 4.7. Imputation dựa trên mô hình

Một số lựa chọn:

- Kalman filter/state-space model.
- AR/ARIMA hoặc mô hình dự báo từ lịch sử.
- KNN imputation từ các series tương tự.
- Matrix factorization cho dữ liệu panel.
- Mạng neural nhận mask và elapsed time.
- Mô hình đa biến dùng tương quan giữa các sensor.

Kalman filtering dùng thông tin quá khứ và có thể phù hợp online; Kalman smoothing dùng cả quan sát trước và sau nên chỉ phù hợp offline nếu mục tiêu yêu cầu causal. Mô hình neural có thể học quan hệ phức tạp nhưng cần dữ liệu đủ và phải đánh giá trên missingness pattern gần thực tế.

### 4.8. Giữ missing và đưa mask vào mô hình

Đôi khi không cần điền một giá trị được cho là đúng. Có thể:

- Điền một giá trị trung tính để tạo tensor có shape cố định.
- Truyền mask để mô hình bỏ qua vị trí thiếu.
- Truyền elapsed time để biểu diễn khoảng cách từ lần quan sát trước.
- Dùng attention mask hoặc loss mask phù hợp.

Giá trị điền chỉ là placeholder; mô hình phải nhận được thông tin rằng vị trí đó không phải quan sát thật. Nếu không, mô hình có thể học nhầm placeholder thành một giá trị có ý nghĩa.

### 4.9. Missing target khác missing input

Missing input có thể được impute hoặc mask để mô hình vẫn tạo dự báo. Missing target/label không nên tự động được điền bằng giá trị dự đoán rồi dùng làm ground truth.

Khi target tại t bị thiếu, bỏ vị trí đó khỏi loss:

$$
\mathcal{L}=
\frac{\sum_t m_t^{(y)}\ell(\hat{y}_t,y_t)}
{\sum_t m_t^{(y)}+\epsilon},
$$

trong đó \(m_t^{(y)}=1\) nếu target được quan sát. Cần bảo đảm mẫu có target hợp lệ; nếu không, batch có thể không cung cấp tín hiệu học.

## 5. Ngoại lệ trong chuỗi thời gian

Ngoại lệ là quan sát khác biệt đáng kể so với mô hình hoặc quy luật nền. Nhưng khác thường không đồng nghĩa sai.

### 5.1. Point outlier

Một điểm riêng lẻ lệch xa các quan sát lân cận, ví dụ cảm biến nhiệt độ nhảy từ 25 lên 120 rồi trở lại 25 ở bước kế tiếp.

### 5.2. Contextual outlier

Giá trị chỉ bất thường trong một ngữ cảnh nhất định. Nhiệt độ 30°C có thể bình thường vào mùa hè nhưng bất thường trong môi trường lạnh hoặc thời điểm khác.

### 5.3. Collective outlier

Một đoạn liên tiếp bất thường dù từng điểm riêng lẻ không quá cực đoan. Ví dụ lưu lượng tăng từ từ trong 30 phút do một sự cố vận hành.

### 5.4. Lỗi đo hay sự kiện thật?

Trước khi xử lý, kiểm tra:

- Giới hạn vật lý hoặc miền giá trị hợp lệ.
- Log thiết bị, trạng thái vận hành và nguồn dữ liệu.
- Các sensor liên quan có cùng thay đổi không.
- Giá trị có kéo dài hay chỉ xuất hiện một mẫu.
- Sự kiện đó có ý nghĩa với tác vụ dự báo/anomaly detection không.

Nếu một đợt tăng đột biến là chiến dịch bán hàng, bão, sự cố hoặc nhu cầu cao thật, xóa nó có thể khiến mô hình không học được tình huống quan trọng.

## 6. Phát hiện ngoại lệ

Không có detector nào phù hợp với mọi chuỗi. Nên bắt đầu bằng biểu đồ theo thời gian, domain limits và baseline đơn giản, sau đó mới dùng mô hình phức tạp.

### 6.1. Z-score

Z-score:

$$
z_t=\frac{x_t-\mu}{\sigma}.
$$

Có thể gắn cờ nếu \(|z_t|>k\), thường thử k bằng 3 như một quy tắc khám phá ban đầu. Z-score nhạy với outlier vì mean và standard deviation cũng bị kéo lệch; nó phù hợp hơn khi phân phối gần đối xứng và không có đuôi quá nặng.

Không dùng một ngưỡng z cố định cho mọi series có mức độ biến động khác nhau.

### 6.2. IQR

Tính:

$$
\operatorname{IQR}=Q_3-Q_1.
$$

Quy tắc hộp thường gắn cờ điểm ngoài:

$$
x<Q_1-1.5\operatorname{IQR}
\quad\text{hoặc}\quad
x>Q_3+1.5\operatorname{IQR}.
$$

Ngưỡng 1.5 IQR là heuristic để phát hiện điểm cần xem xét, không phải bằng chứng một phép đo sai. Với phân phối lệch hoặc có mùa vụ, IQR toàn chuỗi có thể đánh dấu quá nhiều điểm hợp lệ.

### 6.3. Median Absolute Deviation (MAD)

MAD:

$$
\operatorname{MAD}=\operatorname{median}_t|x_t-\operatorname{median}(x)|.
$$

Robust z-score:

$$
z_t^{\mathrm{robust}}=
\frac{0.6745(x_t-\operatorname{median}(x))}
{\operatorname{MAD}+\epsilon}.
$$

MAD ít nhạy với các giá trị cực đoan hơn standard deviation. Tuy nhiên, nếu MAD bằng 0 hoặc gần 0 do chuỗi hằng/ít giá trị phân biệt, cần dùng fallback như IQR, scale tối thiểu hoặc quy tắc nghiệp vụ; không chia trực tiếp cho 0.

### 6.4. Rolling statistics

Với chuỗi có mức và biến động thay đổi theo thời gian, dùng cửa sổ trượt:

$$
z_t^{\mathrm{rolling}}=
\frac{x_t-\operatorname{median}(x_{t-w:t-1})}
{\operatorname{scale}(x_{t-w:t-1})+\epsilon}.
$$

Trong online detection, cửa sổ chỉ được dùng các quan sát trước t. Nếu dùng cửa sổ centered gồm cả điểm tương lai, đó là detector offline và không thể dùng nguyên trạng trong dự báo thời gian thực.

Rolling median/MAD có thể phát hiện đỉnh cục bộ tốt hơn thống kê toàn cục, nhưng cửa sổ quá ngắn nhạy với nhiễu; cửa sổ quá dài phản ứng chậm khi chế độ chuỗi thay đổi.

### 6.5. Seasonal decomposition

Với chuỗi có xu hướng và mùa vụ:

$$
x_t=T_t+S_t+R_t
$$

trong decomposition cộng, T là trend, S là seasonal component và R là residual. Ngoại lệ có thể được tìm trong residual:

$$
|R_t|>\tau\cdot\operatorname{scale}(R).
$$

Với decomposition nhân, dạng tổng quát là \(x_t=T_tS_tR_t\) khi các thành phần dương và phù hợp giả định. Phân tích residual giúp tránh đánh dấu một đỉnh mùa vụ lặp lại là bất thường.

Decomposition cần đủ lịch sử để ước lượng chu kỳ; nếu xu hướng hoặc mùa vụ thay đổi mạnh, residual có thể vẫn chứa cấu trúc chưa mô hình hóa.

### 6.6. Forecast residual

Huấn luyện một mô hình dự báo baseline và tính residual:

$$
e_t=x_t-\hat{x}_{t|t-1}.
$$

Nếu residual vượt prediction interval hoặc ngưỡng robust đã học từ train, điểm đó có thể là bất thường. Đây là cách phát hiện contextual anomaly: giá trị được xem là bất thường so với điều mô hình dự đoán trong bối cảnh hiện tại.

Không nên dùng mô hình được huấn luyện trên toàn bộ chuỗi rồi đánh giá residual trên chính dữ liệu đó; residual train có thể quá lạc quan. Dùng out-of-fold hoặc rolling-origin predictions để đánh giá thực tế hơn.

### 6.7. Ngoại lệ đa biến

Một giá trị riêng lẻ có thể nằm trong miền bình thường nhưng tổ hợp nhiều feature lại bất thường. Ví dụ nhiệt độ và áp suất đều hợp lệ riêng lẻ nhưng quan hệ giữa chúng vi phạm trạng thái vận hành.

Có thể dùng:

- Mahalanobis distance với covariance được ước lượng robust.
- Isolation Forest hoặc Local Outlier Factor.
- Autoencoder/reconstruction error.
- Forecast residual đa biến.
- Quy tắc domain dựa trên quan hệ giữa sensor.

Các phương pháp đa biến cần chú ý scale feature, tương quan, số chiều và dữ liệu train sạch. Detector học từ dữ liệu đã có nhiều lỗi có thể xem trạng thái lỗi là bình thường.

## 7. Xử lý ngoại lệ sau khi phát hiện

Phát hiện và xử lý là hai bước riêng. Một điểm được gắn cờ không đồng nghĩa phải xóa.

### 7.1. Giữ nguyên và thêm cờ

Nếu ngoại lệ là sự kiện thật hoặc có giá trị cho nhiệm vụ, giữ giá trị gốc và thêm feature:

$$
a_t=
\begin{cases}
1,&x_t\text{ bị gắn cờ ngoại lệ},\\
0,&\text{ngược lại}.
\end{cases}
$$

Mô hình có thể học rằng một số dự báo cần điều kiện theo trạng thái bất thường. Với anomaly detection, chính điểm ngoại lệ có thể là mục tiêu cần phát hiện nên tuyệt đối không loại bỏ khỏi tập đánh giá.

### 7.2. Sửa lỗi theo giới hạn vật lý

Nếu biết rõ cảm biến chỉ có thể đo trong miền [L,U], giá trị ngoài miền có thể được coi là lỗi. Tuy nhiên, cần xác minh giới hạn áp dụng cho thiết bị, đơn vị và thời điểm cụ thể.

Không dùng giới hạn vật lý của một thiết bị cho mọi series nếu các cảm biến có dải đo khác nhau.

### 7.3. Winsorization hoặc clipping

Winsorization giới hạn giá trị ở ngưỡng:

$$
x_t^{\mathrm{clip}}=\min(U,\max(L,x_t)).
$$

Ưu điểm là giảm ảnh hưởng của giá trị cực đoan mà vẫn giữ số hàng. Nhược điểm là làm mất độ lớn thực của sự kiện và tạo nhiều giá trị trùng ở ngưỡng.

Ngưỡng L/U phải được ước lượng từ train hoặc từ giới hạn nghiệp vụ đã biết, sau đó áp dụng nhất quán. Giữ thêm cờ outlier và giá trị raw để có thể kiểm tra.

### 7.4. Thay bằng imputation

Chỉ thay ngoại lệ bằng giá trị imputed khi có bằng chứng đó là lỗi đo, không phải sự kiện thật. Có thể dùng interpolation, median cục bộ, mô hình trạng thái hoặc dữ liệu sensor dự phòng.

Nếu không chắc, giữ giá trị raw, cờ ngoại lệ và cho mô hình/đánh giá xử lý riêng thường an toàn hơn thay thế âm thầm.

### 7.5. Robust loss và robust scaling

Thay vì xóa dữ liệu, có thể dùng Huber loss:

$$
L_\delta(e)=
\begin{cases}
\frac{1}{2}e^2,&|e|\le\delta,\\
\delta(|e|-\frac{1}{2}\delta),&|e|>\delta.
\end{cases}
$$

Huber loss chuyển từ bình phương sang tuyến tính khi lỗi lớn, giảm ảnh hưởng của residual cực đoan. Nó không giải quyết lỗi nhãn hoặc lỗi dữ liệu; vẫn cần phân tích nguyên nhân ngoại lệ.

### 7.6. Không fit ngưỡng trên test

Ngưỡng IQR/MAD, clipping bounds và detector được học từ train. Validation có thể dùng để chọn hyperparameter; test giữ độc lập để đánh giá cuối. Nếu cập nhật ngưỡng bằng toàn bộ test, quy trình đánh giá đã dùng thông tin test.

## 8. Chuẩn hóa theo từng chuỗi

Các series có thể có đơn vị và biên độ rất khác nhau. Một chuỗi doanh thu ở hàng triệu và một chuỗi nhiệt độ quanh vài chục không nên bị gộp vào cùng một thang đo mà không cân nhắc.

### 8.1. Standardization theo từng series

Với series i, tính mean và standard deviation từ phần train:

$$
\mu_i=\frac{1}{T_i}\sum_{t\in\mathrm{train}}x_{i,t},
\qquad
\sigma_i=
\sqrt{\frac{1}{T_i}\sum_{t\in\mathrm{train}}
(x_{i,t}-\mu_i)^2}.
$$

Ở đây \(T_i\) là số giá trị được quan sát hợp lệ của series i trong phần train; các vị trí missing không được tính vào tổng hoặc mẫu số.

Chuẩn hóa:

$$
z_{i,t}=\frac{x_{i,t}-\mu_i}{\sigma_i+\epsilon}.
$$

Ưu điểm:

- Đưa các chuỗi khác mức về thang tương đương.
- Hữu ích khi mô hình học pattern tương đối hơn là độ lớn tuyệt đối.
- Có thể cải thiện tối ưu khi feature scale khác nhau.

Hạn chế:

- Mean/std nhạy với outlier.
- Mất thông tin mức tuyệt đối nếu không lưu statistics.
- Series ngắn hoặc hằng có thể có std rất nhỏ.

Khi dự báo giá trị gốc, inverse transform:

$$
\hat{x}_{i,t}=\hat{z}_{i,t}\sigma_i+\mu_i.
$$

Phải lưu đúng \(\mu_i,\sigma_i\) theo series và phiên bản scaler để chuyển dự báo về đơn vị ban đầu.

### 8.2. Min-max scaling theo từng series

$$
x'_{i,t}=
\frac{x_{i,t}-x_{i,\min}}
{(x_{i,\max}-x_{i,\min})+\epsilon}.
$$

Min-max scaling thường đưa train values về gần [0,1]. Nó nhạy với cực trị: một outlier lớn có thể nén phần lớn dữ liệu vào khoảng hẹp. Giá trị test vượt min/max train có thể nằm ngoài [0,1]; không tự động clip nếu muốn giữ thông tin về việc vượt ngưỡng.

### 8.3. Robust scaling theo median và IQR

$$
x'_{i,t}=
\frac{x_{i,t}-\operatorname{median}_i}
{\operatorname{IQR}_i+\epsilon}.
$$

Median và IQR ít nhạy với outlier hơn mean/std. Đây là baseline tốt khi chuỗi có đuôi nặng hoặc còn một số điểm cực trị hợp lệ.

Nếu IQR bằng 0, cần fallback như scale toàn cục, scale tối thiểu hoặc không scale feature đó. Không chia trực tiếp cho 0.

### 8.4. Log transform và biến đổi lũy thừa

Với dữ liệu không âm và lệch phải, có thể dùng:

$$
x'=\log(1+x).
$$

Log transform nén giá trị lớn, hữu ích cho doanh số hoặc lưu lượng có phân phối lệch. Với dữ liệu dương, Box-Cox có thể học tham số biến đổi; Yeo-Johnson hỗ trợ cả giá trị âm.

Biến đổi phải có inverse transform tương ứng khi cần báo dự báo ở đơn vị gốc. Với log, \(\exp(\hat{y})-1\) không nhất thiết là ước lượng không chệch của mean trên thang gốc do tính phi tuyến; nếu cần kỳ vọng trên thang gốc, phải cân nhắc hiệu chỉnh retransformation.

### 8.5. Differencing không phải normalization

Sai phân bậc một:

$$
\Delta x_t=x_t-x_{t-1}.
$$

Sai phân mùa vụ:

$$
\Delta_s x_t=x_t-x_{t-s}.
$$

Các phép biến đổi này loại một phần trend hoặc seasonal level để hỗ trợ tính dừng; chúng thay đổi bài toán và cần khôi phục level khi dự báo. Không nên gọi differencing là một scaler đơn thuần.

### 8.6. Chuẩn hóa từng feature trong chuỗi đa biến

Nếu một series có nhiều biến với đơn vị khác nhau, chuẩn hóa từng feature/channel bằng statistics của train:

$$
z_{i,t,j}=
\frac{x_{i,t,j}-\mu_{i,j}}
{\sigma_{i,j}+\epsilon}.
$$

Không gộp nhiệt độ, áp suất và doanh thu vào cùng một mean/std. Với feature categorical hoặc binary, không áp dụng standardization như biến liên tục nếu điều đó làm mất ý nghĩa.

## 9. Global scaling, per-series scaling và instance normalization

### 9.1. Global scaling

Một scaler chung được fit trên các series trong train. Cách này giữ được phần nào so sánh mức tuyệt đối giữa các series và phù hợp khi các series có cùng đơn vị, cùng ý nghĩa và cùng phân phối.

Hạn chế: series có scale rất khác nhau có thể chi phối statistics toàn cục; chuỗi nhỏ có thể bị nén.

### 9.2. Per-series scaling

Mỗi series có statistics riêng. Cách này hữu ích cho panel forecasting khi mỗi cửa hàng/sensor có mức cơ sở khác nhau.

Hạn chế:

- Cần đủ lịch sử train cho từng series.
- Series mới không có statistics riêng.
- Mức tuyệt đối bị loại bỏ nếu không đưa statistics vào mô hình hoặc inverse transform.
- Khi có drift, statistics cố định có thể lỗi thời.

### 9.3. Group scaling

Nếu nhiều series cùng loại, có thể fit scaler theo nhóm như vùng, loại thiết bị hoặc ngành hàng. Cách này là thỏa hiệp giữa global và per-series. Nhóm phải được xác định bằng thông tin có sẵn khi inference; không dùng nhãn tương lai hoặc phân nhóm dựa trên toàn bộ test.

### 9.4. Instance normalization và RevIN

Reversible Instance Normalization (RevIN) chuẩn hóa từng input window bằng statistics của chính window đó rồi đảo phép biến đổi ở đầu ra:

$$
\mu_i=\frac{1}{L}\sum_{t=1}^{L}x_{i,t},
\qquad
\sigma_i=
\sqrt{\frac{1}{L}\sum_{t=1}^{L}(x_{i,t}-\mu_i)^2+\epsilon}.
$$

Chuẩn hóa input:

$$
z_{i,t}=\frac{x_{i,t}-\mu_i}{\sigma_i}.
$$

Sau khi mô hình dự báo \(\hat{z}\), inverse:

$$
\hat{x}_{i,t}=\hat{z}_{i,t}\sigma_i+\mu_i.
$$

RevIN có thể có thêm affine parameters học được. Điểm quan trọng là statistics được tính từ context window đầu vào mà hệ thống thực sự quan sát tại thời điểm dự báo; không dùng target horizon tương lai để tính mean/std.

Instance normalization có thể giảm tác động của distribution shift giữa các cửa sổ, nhưng cũng có thể loại bỏ tín hiệu về mức/trend mà nhiệm vụ cần. Nên ablation với và không có RevIN, đồng thời kiểm tra inverse transform.

### 9.5. Chọn loại scaling theo mục tiêu

| Tình huống | Phương pháp khởi đầu | Lưu ý |
|---|---|---|
| Nhiều series cùng đơn vị, mức tương tự | Global standardization | Fit trên train |
| Nhiều cửa hàng có mức cơ sở khác nhau | Per-series standardization hoặc robust scaling | Lưu statistics theo series |
| Có outlier/đuôi nặng | Robust scaling | Không thay thế bước phân tích ngoại lệ |
| Dữ liệu dương lệch phải mạnh | Log transform rồi scale | Kiểm tra inverse transform |
| Forecasting có distribution shift theo window | Thử RevIN/instance normalization | Chỉ dùng context quan sát được |
| Series mới, ít lịch sử | Global/group fallback | Đánh giá cold-start riêng |

## 10. Tránh data leakage trong preprocessing

Đây là nguyên tắc quan trọng nhất khi làm forecasting: mọi thống kê hoặc quyết định được học từ dữ liệu phải chỉ dùng thông tin có sẵn trong train hoặc quá khứ tại thời điểm dự báo.

### 10.1. Chia thời gian trước khi fit

Quy trình sai:

1. Tính mean/std, median/IQR hoặc imputation statistics trên toàn bộ chuỗi.
2. Chuẩn hóa toàn bộ dữ liệu.
3. Chia train/test theo thời gian.

Statistics đã sử dụng phân phối tương lai trong test. Dù không dùng trực tiếp target label, đây vẫn là leakage.

Quy trình đúng:

1. Chia train/validation/test theo thời gian hoặc rolling-origin.
2. Fit imputer, outlier thresholds và scaler trên train.
3. Transform validation/test bằng statistics đã fit.
4. Nếu cập nhật statistics online, chỉ dùng dữ liệu đã quan sát trước thời điểm dự báo.

### 10.2. Imputation có thể gây leakage

Linear interpolation giữa hai điểm ở hai phía gap dùng điểm tương lai. Backfill cũng dùng tương lai. Những phương pháp này có thể hợp lệ cho xử lý offline, nhưng không được dùng cho input của mô hình dự báo tại thời điểm chưa có điểm tương lai.

Nếu test được dùng để mô phỏng dự báo một đoạn tương lai, mọi imputation ở input phải tuân theo thông tin có sẵn tại forecast origin.

### 10.3. Outlier thresholds và clipping

Fit ngưỡng IQR/MAD hoặc quantile clipping trên train. Áp dụng ngưỡng đó cho validation/test. Nếu test có giá trị vượt ngưỡng, không cập nhật ngưỡng bằng test trừ khi quy trình production có cơ chế online update được định nghĩa trước.

### 10.4. Per-series statistics

Per-series scaling có thể dùng toàn bộ lịch sử đã quan sát của một series tại thời điểm dự báo. Nhưng nếu benchmark cắt train/test theo thời gian, không được tính scaler từ cả phần test target.

Với rolling forecast, statistics có thể được cập nhật tại mỗi forecast origin bằng dữ liệu đã đến trước origin. Cần mô phỏng đúng quy trình cập nhật đó trong validation.

## 11. Ví dụ Python: fit robust scaler theo series trên train

Ví dụ dưới đây minh họa:

- Chia dữ liệu theo thời gian trước khi fit statistics.
- Tính median và quartile theo từng series chỉ trên train.
- Dùng global statistics làm fallback cho series mới hoặc series có IQR bằng 0.
- Tạo missing indicator và outlier flag.
- Impute missing bằng median train như một baseline đơn giản.
- Robust-scale dữ liệu mà không âm thầm xóa outlier.

~~~python
import numpy as np
import pandas as pd

# df có các cột: series_id, timestamp, value
df = df.copy()
df["timestamp"] = pd.to_datetime(df["timestamp"])
df = df.sort_values(["series_id", "timestamp"])

# Chia theo thời gian trước khi fit preprocessing.
cutoff = pd.Timestamp("2024-01-01")
train = df[df["timestamp"] < cutoff].copy()
valid = df[df["timestamp"] >= cutoff].copy()

def fit_robust_stats(train_frame):
    observed = train_frame["value"].dropna()
    if observed.empty:
        raise ValueError("Train không có giá trị quan sát để fit scaler")

    stats = train_frame.groupby("series_id")["value"].agg(
        median="median",
        q1=lambda s: s.quantile(0.25),
        q3=lambda s: s.quantile(0.75),
    )

    global_stats = {
        "median": observed.median(),
        "q1": observed.quantile(0.25),
        "q3": observed.quantile(0.75),
    }
    global_iqr = global_stats["q3"] - global_stats["q1"]
    if not np.isfinite(global_iqr) or global_iqr <= 1e-8:
        global_iqr = 1.0

    return stats, global_stats, global_iqr

def transform_frame(frame, stats, global_stats, global_iqr):
    out = frame.merge(
        stats.reset_index(),
        on="series_id",
        how="left",
    )

    # Series mới dùng fallback được fit từ train.
    for column in ["median", "q1", "q3"]:
        out[column] = out[column].fillna(global_stats[column])

    out["is_missing"] = out["value"].isna().astype("int8")
    iqr = out["q3"] - out["q1"]
    out["scale"] = iqr.where(iqr > 1e-8, global_iqr)

    lower = out["q1"] - 1.5 * out["scale"]
    upper = out["q3"] + 1.5 * out["scale"]
    out["is_outlier"] = (
        (out["value"] < lower) | (out["value"] > upper)
    ).fillna(False).astype("int8")

    # Baseline imputation; mô hình nên nhận thêm is_missing.
    out["value_filled"] = out["value"].fillna(out["median"])
    out["value_scaled"] = (
        out["value_filled"] - out["median"]
    ) / out["scale"]
    return out

stats, global_stats, global_iqr = fit_robust_stats(train)
train_ready = transform_frame(
    train, stats, global_stats, global_iqr
)
valid_ready = transform_frame(
    valid, stats, global_stats, global_iqr
)
~~~

Đây là baseline minh họa, không phải cách imputation tối ưu cho mọi chuỗi. Median train không tận dụng thứ tự thời gian; với sensor liên tục, có thể dùng causal forward fill có giới hạn, state-space model hoặc mô hình nhận mask. Nếu một series mới xuất hiện ở validation, code dùng global fallback; cần báo riêng chất lượng cold-start.

### 11.1. Inverse transform dự báo

Với robust scaling theo median và IQR:

$$
\hat{x}_{i,t}=
\hat{z}_{i,t}\operatorname{IQR}_i+
\operatorname{median}_i.
$$

Phải giữ đúng median và IQR đã dùng cho series đó. Không tính lại từ test target để inverse transform.

## 12. Đánh giá chất lượng imputation và xử lý ngoại lệ

Không thể đánh giá imputation chỉ bằng việc nhìn chuỗi đã được lấp đầy. Một đường cong mượt chưa chắc phản ánh dữ liệu thật.

### 12.1. Artificial masking

Trên các vị trí đang quan sát được:

1. Chọn ngẫu nhiên hoặc theo pattern gap giống missingness thực tế.
2. Ẩn giá trị gốc.
3. Chạy phương pháp imputation.
4. So giá trị dự đoán với giá trị đã ẩn.
5. Lặp lại trên nhiều chuỗi, gap length và thời điểm.

RMSE:

$$
\operatorname{RMSE}=
\sqrt{\frac{1}{N}\sum_{i=1}^{N}
(\hat{x}_i-x_i)^2}.
$$

MAE:

$$
\operatorname{MAE}=
\frac{1}{N}\sum_{i=1}^{N}|\hat{x}_i-x_i|.
$$

MAE dễ diễn giải và ít nhạy với sai số cực lớn hơn RMSE. Có thể báo thêm bias trung bình, lỗi theo gap length và lỗi theo mùa vụ.

### 12.2. Masking pattern phải giống thực tế

Nếu dữ liệu thực thiếu theo block dài nhưng thí nghiệm chỉ che ngẫu nhiên từng điểm, kết quả sẽ quá lạc quan. Nên thử:

- Random point masking.
- Contiguous block masking.
- Missing theo mùa/khung giờ.
- Missing theo series hoặc sensor.
- Missing phụ thuộc trạng thái/giá trị nếu có giả thuyết MNAR.

Không thể tính trực tiếp sai số imputation trên giá trị vốn không bao giờ được quan sát nếu không có ground truth hoặc nguồn đối chiếu độc lập.

### 12.3. Đánh giá downstream forecasting

Một imputer có RMSE thấp chưa chắc giúp forecast tốt hơn. So sánh mô hình downstream với:

- Không impute, dùng mask.
- Forward fill.
- Interpolation offline (chỉ khi phù hợp protocol).
- Seasonal imputation.
- Model-based imputation.

Giữ nguyên forecast split và model budget. Đánh giá MAE/RMSE/MASE hoặc metric nghiệp vụ trên target gốc sau inverse transform.

### 12.4. Đánh giá detector ngoại lệ

Nếu có nhãn anomaly:

- Precision, recall, F1.
- PR-AUC khi anomaly hiếm.
- Detection delay cho sự kiện kéo dài.
- False alarms trên mỗi giờ/ngày/series.

Nếu không có nhãn, dùng expert review, synthetic anomaly có kiểm soát và downstream impact. Không xem mọi điểm bị detector đánh dấu là lỗi đã xác nhận.

### 12.5. Đánh giá theo đơn vị gốc

Khi model train trên dữ liệu đã scale, metric chỉ trên thang normalized có thể làm các series được cân bằng trọng số khác với mục tiêu nghiệp vụ. Báo metric trên đơn vị gốc và nêu cách aggregate:

- Micro/pooled: gộp tất cả điểm rồi tính lỗi.
- Macro: tính lỗi từng series rồi lấy trung bình.
- Weighted: trọng số theo volume hoặc mức quan trọng.

Macro đánh giá công bằng hơn giữa các series; pooled phản ánh tổng sai số theo số quan sát/scale. Nên báo cả hai nếu các series có quy mô khác nhau đáng kể.

## 13. Các vấn đề đặc thù với nhiều series

### 13.1. Series mới hoặc lịch sử ngắn

Per-series scaler cần đủ lịch sử để ước lượng median/IQR hoặc mean/std. Với series mới:

- Dùng global scaler.
- Dùng group scaler theo loại thực thể.
- Dùng prior statistics từ metadata hợp lệ.
- Dùng context window hiện có nếu phương pháp instance normalization phù hợp.

Không tự tạo statistics từ tương lai của series mới. Cần đánh giá cold-start như một nhóm riêng.

### 13.2. Series có mức bằng 0 hoặc gần hằng

Nếu std/IQR bằng 0, chuẩn hóa có thể chia cho 0 hoặc phóng đại nhiễu. Dùng epsilon/fallback có ý nghĩa, đồng thời xem xét feature có thực sự cần scaling hay không.

Với series toàn 0, có thể giữ nguyên, dùng scale 1 hoặc dùng global scale tùy quy ước. Phải đảm bảo inverse transform nhất quán.

### 13.3. Thay đổi chế độ và concept drift

Statistics per-series fit từ train có thể không còn phù hợp sau khi thiết bị thay đổi, cửa hàng mở rộng hoặc quy trình vận hành đổi.

Có thể dùng rolling scaler hoặc cập nhật theo lịch, nhưng chỉ dựa trên dữ liệu đã quan sát. Cần:

- Giới hạn tốc độ cập nhật.
- Theo dõi drift và tỷ lệ missing/outlier.
- Lưu phiên bản scaler.
- Đánh giá tác động lên inverse transform.
- Có cơ chế rollback khi chất lượng giảm.

### 13.4. Biến ngoại sinh và lịch

Một số feature như ngày trong tuần, ngày lễ hoặc lịch vận hành không phải giá trị liên tục cần impute như sensor. Có thể tạo trực tiếp từ timestamp nếu quy tắc đã biết tại forecast time. Với dữ liệu thời tiết dự báo, chỉ dùng forecast weather đã có tại thời điểm phát dự báo, không dùng thời tiết thực tế tương lai.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Thay mọi số 0 bằng NA | Mất trạng thái không hoạt động hợp lệ | Kiểm tra semantics của từng feature |
| Chỉ tìm ô NA mà không tạo lại timestamp grid | Bỏ sót khoảng thời gian mất bản ghi | Reindex theo tần suất đúng khi chuỗi cần grid đều |
| Backfill/interpolate hai chiều trong forecasting | Dùng dữ liệu tương lai | Dùng causal imputation hoặc mô phỏng offline đúng mục tiêu |
| Forward fill gap dài không giới hạn | Tạo plateau giả | Đặt max gap và giữ mask |
| Điền missing target bằng dự đoán rồi tính loss | Tạo nhãn giả | Mask vị trí target thiếu khỏi loss |
| Xóa mọi điểm ngoài 1.5 IQR | Mất sự kiện hiếm có ý nghĩa | Gắn cờ, xác minh nguồn và phân tích theo ngữ cảnh |
| Dùng mean/std khi có outlier nặng | Scale bị kéo lệch | Thử median/IQR và robust diagnostics |
| Fit scaler trên toàn bộ chuỗi trước khi split | Leakage từ tương lai | Split theo thời gian rồi fit trên train |
| Tính scaler riêng từ toàn bộ test series | Dùng target horizon để chuẩn hóa | Dùng train stats hoặc context chỉ quan sát được |
| Không lưu scaler theo series | Inverse transform sai đơn vị | Lưu statistics và phiên bản cùng model |
| Per-series scaling nhưng bỏ mất level quan trọng | Dự báo pattern đúng nhưng mức sai | Đưa scale/level vào feature hoặc dùng global/hybrid scaling |
| Không có fallback cho series mới | NaN hoặc scale không ổn định | Dùng group/global fallback và đánh giá cold-start |
| Dùng centered rolling window trong online detection | Detector nhìn thấy tương lai | Dùng trailing window |
| Đánh giá imputation bằng random point masking duy nhất | Không phản ánh gap dài có cấu trúc | Thử nhiều missingness patterns |
| Chỉ đo lỗi trên normalized scale | Che sai số ở đơn vị nghiệp vụ | Inverse transform và báo metric gốc |

## 15. Quy trình tiền xử lý khuyến nghị

1. **Hiểu nguồn dữ liệu:** đơn vị, tần suất, timezone, ý nghĩa 0, giới hạn vật lý và quy trình thu thập.
2. **Chuẩn hóa cấu trúc:** parse timestamp, sort, xử lý duplicate và xác định regular/irregular sampling.
3. **Lập bản đồ missingness:** tính tỷ lệ theo series/feature/thời gian, gap length và missingness indicators.
4. **Phân tích cơ chế thiếu:** xem MCAR/MAR/MNAR như giả thuyết dựa trên nguồn dữ liệu.
5. **Phát hiện ngoại lệ:** kết hợp domain limits, IQR/MAD, rolling/seasonal residual và kiểm tra sự kiện.
6. **Quyết định xử lý:** giữ, gắn cờ, sửa lỗi, impute hoặc clipping có lý do; lưu raw value.
7. **Chia train/validation/test theo thời gian:** trước khi fit bất kỳ statistics nào.
8. **Fit preprocessing trên train:** imputer, outlier thresholds và scaler theo global/group/per-series.
9. **Transform validation/test:** dùng đúng statistics đã fit và chỉ thông tin có sẵn tại forecast origin.
10. **Đánh giá preprocessing:** artificial masking, lỗi theo gap length, anomaly detection và downstream forecasting.
11. **Inverse transform:** chuyển dự báo về đơn vị gốc trước khi báo metric nghiệp vụ.
12. **Lưu metadata:** phiên bản data, quy tắc missing/outlier, scaler statistics, timezone và code preprocessing.

## 16. Bài tập tự kiểm tra

1. Phân biệt missing value và missing timestamp. Vì sao cần xử lý khác nhau?
2. Một cảm biến ghi giá trị 0 khi máy tắt. Có nên đổi 0 thành NA không? Giải thích.
3. Phân biệt MCAR, MAR và MNAR bằng một ví dụ chuỗi thời gian cho mỗi loại.
4. Khi nào forward fill hợp lý hơn interpolation? Khi nào forward fill có thể gây sai lệch?
5. Vì sao backward fill có thể gây leakage trong forecasting?
6. Một gap dài 12 giờ trong chuỗi có chu kỳ ngày. Seasonal imputation có thể dùng giá trị nào và cần kiểm tra giả định gì?
7. Phân biệt point, contextual và collective outlier.
8. Tính IQR fences khi Q1=10 và Q3=18. Những giá trị nào cần được gắn cờ theo quy tắc 1.5 IQR?
9. Vì sao MAD robust hơn standard deviation khi chuỗi có một số điểm cực lớn?
10. Một đỉnh doanh số xuất hiện đúng ngày khuyến mãi. Vì sao không nên tự động winsorize?
11. So sánh standardization và robust scaling theo từng series.
12. Nếu IQR của một series bằng 0, cần xử lý thế nào trước khi scale?
13. Vì sao phải chia train/test trước khi fit scaler và outlier thresholds?
14. RevIN lấy statistics từ phần nào của chuỗi trong bài toán dự báo?
15. Thiết kế một thí nghiệm artificial masking để so sánh forward fill, interpolation và model-based imputation.
16. Vì sao cần báo MAE/RMSE trên đơn vị gốc sau inverse transform?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Missing value là ô có timestamp nhưng không có giá trị; missing timestamp là bản ghi thời điểm bị vắng. Với chuỗi đều, cần tái tạo time grid để phát hiện gap.
2. Không, nếu 0 có nghĩa máy tắt và là trạng thái hợp lệ. Có thể thêm trạng thái vận hành làm feature.
3. MCAR: gói mạng mất ngẫu nhiên; MAR: thiết bị mất dữ liệu khi pin thấp và pin vẫn quan sát được; MNAR: cảm biến ngừng ghi chính khi giá trị vượt ngưỡng không được ghi lại.
4. Forward fill dùng quá khứ nên phù hợp biến trạng thái và online; nó gây plateau nếu tín hiệu thay đổi nhanh hoặc gap dài.
5. Nó dùng quan sát sau thời điểm dự báo, tức thông tin chưa có trong thực tế.
6. Có thể dùng giá trị cùng giờ ngày hôm trước (t-24 với hourly data); cần chu kỳ ngày ổn định và kiểm tra trend/holiday/regime shift.
7. Point là một điểm lệch; contextual lệch so với ngữ cảnh; collective là một đoạn bất thường có cấu trúc.
8. IQR=8; lower fence=10-12=-2; upper fence=18+12=30. Giá trị nhỏ hơn -2 hoặc lớn hơn 30 bị gắn cờ theo heuristic.
9. MAD dựa trên median và median absolute deviation nên ít bị kéo lệch bởi một số cực trị.
10. Đỉnh là tín hiệu nhu cầu thật; clipping làm mất cường độ sự kiện và khiến mô hình kém ở các đợt khuyến mãi sau.
11. Standardization dùng mean/std và nhạy outlier; robust scaling dùng median/IQR và bền hơn với đuôi nặng.
12. Dùng fallback global/group scale hoặc scale tối thiểu, giữ quy tắc inverse transform và không chia cho 0.
13. Fit trên toàn chuỗi đưa phân phối tương lai vào preprocessing, gây leakage và đánh giá lạc quan.
14. Từ input/context window đã quan sát trước forecast origin, không dùng target horizon.
15. Ẩn cả điểm ngẫu nhiên và block gap trên phần train/validation có ground truth; chạy từng imputer; báo MAE/RMSE theo gap length và pattern, sau đó so downstream forecast.
16. Metric trên scale chuẩn hóa có thể che sai số theo đơn vị thực tế và trọng số giữa các series; metric gốc giúp đánh giá ý nghĩa nghiệp vụ.

</details>

**Ghi nhớ:** Xử lý missingness cần dựa trên cơ chế thiếu và thời điểm thông tin sẵn có; ngoại lệ cần được xác minh theo ngữ cảnh trước khi sửa hoặc loại; normalization theo từng series cần fit trên lịch sử train, lưu statistics và inverse transform đúng cách. Một pipeline tốt không chỉ làm dữ liệu “đẹp” hơn mà phải cải thiện hoặc giữ nguyên chất lượng dự báo trên dữ liệu chưa thấy, không rò rỉ tương lai và vẫn bảo toàn các sự kiện có ý nghĩa.
