# So sánh mô hình thống kê với hồi quy và gradient boosting

Dự báo chuỗi thời gian có thể được giải bằng nhiều họ mô hình. Mô hình thống kê như Exponential Smoothing và ARIMA mô tả trực tiếp xu hướng, mùa vụ và tự tương quan. Hồi quy tuyến tính xem mỗi thời điểm là một mẫu có các đặc trưng được tạo từ lịch sử và biến giải thích. Gradient boosting cũng dùng các đặc trưng đó nhưng kết hợp nhiều cây quyết định để học quan hệ phi tuyến và tương tác giữa biến.

Không có họ mô hình nào luôn tốt nhất. Kết quả phụ thuộc vào cấu trúc chuỗi, độ dài lịch sử, tần suất dữ liệu, chân trời dự báo, biến ngoại sinh có sẵn tại thời điểm dự báo và cách đánh giá. So sánh công bằng cần dùng cùng dữ liệu, cùng mốc dự báo, cùng chân trời và cùng thông tin mà hệ thống thực tế có thể biết.

Trong mô-đun **AI_MACHINE_LEARNING**, bài này đặt ba họ phương pháp cạnh nhau, hướng dẫn tạo đặc trưng từ chuỗi, thiết kế backtesting theo thời gian, triển khai một ví dụ dự báo một bước cuốn chiếu và phân tích sai số cũng như khả năng khái quát hóa.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt mô hình thống kê, hồi quy đặc trưng và gradient boosting cho chuỗi thời gian.
2. Chọn baseline phù hợp trước khi huấn luyện mô hình phức tạp.
3. Giải thích vai trò của lag, rolling statistics, biến lịch và biến ngoại sinh.
4. Phân biệt dự báo một bước cuốn chiếu với dự báo nhiều bước tại một mốc.
5. Thiết kế train/validation/test và rolling-origin backtesting không rò rỉ tương lai.
6. So sánh mô hình bằng MAE, RMSE, MASE và các metric phù hợp với nghiệp vụ.
7. Phân tích residual, mùa vụ, drift và khả năng ngoại suy.
8. Chọn mô hình theo độ chính xác, độ ổn định, khả năng giải thích và chi phí vận hành.

## 1. Đặt bài toán dự báo trước khi chọn mô hình

### 1.1. Chuỗi thời gian và mục tiêu

Một chuỗi thời gian gồm các quan sát được sắp theo thời gian:

\[
y_1,y_2,\ldots,y_t,\ldots,y_T.
\]

Ví dụ:

- Doanh số theo ngày hoặc theo tuần.
- Số lượt truy cập theo giờ.
- Nhu cầu điện theo 30 phút.
- Số đơn hàng theo tháng.
- Số lỗi hệ thống theo phút.

Mục tiêu là dự đoán giá trị tương lai dựa trên thông tin có sẵn tại thời điểm dự báo:

\[
\hat y_{t+h\mid t},
\]

trong đó \(h\) là chân trời dự báo (*forecast horizon*). Dự báo ngày mai và dự báo 12 tháng tới là hai nhiệm vụ khác nhau; mô hình phù hợp cho chân trời ngắn có thể không phù hợp cho chân trời dài.

### 1.2. Tần suất và khoảng thời gian

Trước khi huấn luyện, xác định:

- Tần suất dữ liệu: giờ, ngày, tuần, tháng hay quý.
- Múi giờ và cách xử lý thời điểm chuyển giờ nếu có.
- Khoảng thời gian lịch không có bản ghi: giá trị 0, thiếu dữ liệu hay hệ thống ngừng thu thập?
- Mốc bắt đầu và kết thúc của từng kỳ.
- Độ trễ ghi nhận: dữ liệu của ngày hiện tại có sẵn ngay lúc cần dự báo hay đến ngày hôm sau mới hoàn tất?

Không nên tự động điền 0 cho mọi khoảng trống. Ngày không có đơn hàng có thể là doanh số bằng 0; ngày hệ thống ngừng ghi log lại là thiếu quan sát. Hai tình huống cần cách xử lý khác nhau.

### 1.3. Chân trời dự báo và cách sử dụng kết quả

Hãy mô tả rõ hệ thống cần:

- Dự báo một bước tiếp theo mỗi khi có quan sát mới.
- Dự báo một tuần hoặc một tháng tại một thời điểm cố định.
- Dự báo đồng thời nhiều chuỗi hoặc nhiều sản phẩm.
- Dự báo giá trị trung bình, tổng lượng hay phân vị cao để lập kế hoạch tồn kho.

Nếu cần dự báo cả 12 tháng từ cuối tháng hiện tại, mô hình không được dùng doanh số thực tế của 11 tháng tương lai khi tạo đặc trưng. Nếu hệ thống cập nhật dự báo mỗi tháng sau khi nhận dữ liệu mới, những giá trị thực tế vừa quan sát có thể được dùng cho lần dự báo tiếp theo.

## 2. Baseline và quy trình đánh giá chung

### 2.1. Luôn có baseline

Mô hình phức tạp chỉ có ý nghĩa khi cải thiện được baseline đơn giản trên cùng phép đánh giá.

**Naive forecast:** dự báo kỳ tiếp theo bằng giá trị gần nhất:

\[
\hat y_{t+1}=y_t.
\]

**Seasonal naive:** dự báo bằng giá trị ở cùng mùa trước:

\[
\hat y_{t+h\mid t}=y_{t+h-s\lceil h/s\rceil},
\]

trong đó \(s\) là chu kỳ mùa vụ, chẳng hạn 7 cho chuỗi ngày có mùa vụ tuần hoặc 12 cho chuỗi tháng có mùa vụ năm. Công thức lặp lại chu kỳ cuối cùng đã quan sát, kể cả khi horizon dài hơn một chu kỳ, và chỉ dùng giá trị có sẵn tại thời điểm dự báo.

**Moving average:** dùng trung bình của một số kỳ gần nhất:

\[
\hat y_{t+1}=\frac{1}{w}\sum_{j=0}^{w-1}y_{t-j}.
\]

Moving average làm mượt nhiễu nhưng có thể phản ứng chậm khi chuỗi thay đổi nhanh.

### 2.2. Chia dữ liệu theo thời gian

Không xáo trộn ngẫu nhiên các dòng như bài toán phân loại thông thường. Một split cơ bản:

~~~text
Thời gian  ───────────────────────────────────────────────>
           |          TRAIN          | VALIDATION | TEST |
           |       quá khứ           |  gần hơn   | mới nhất
~~~

Train dùng để ước lượng tham số. Validation dùng để chọn mô hình và siêu tham số. Test chỉ dùng một lần để ước lượng hiệu quả cuối cùng sau khi đã chốt quy trình.

Nếu có mùa vụ năm, tập train nên chứa đủ nhiều chu kỳ để mô hình học mùa vụ. Với dữ liệu tháng, chỉ có 8 tháng train sẽ không đủ để học mùa vụ 12 tháng một cách đáng tin cậy.

### 2.3. Rolling-origin backtesting

Một lần chia train/test có thể phụ thuộc vào một giai đoạn đặc biệt. Rolling-origin backtesting lặp lại phép đánh giá tại nhiều mốc thời gian:

~~~mermaid
flowchart TD
    A["Fold 1: train đến t1"] --> B["Dự báo t1+1 đến t1+h"]
    B --> C["Fold 2: train đến t2"]
    C --> D["Dự báo t2+1 đến t2+h"]
    D --> E["Fold 3: train đến t3"]
    E --> F["Dự báo t3+1 đến t3+h"]
    F --> G["Tổng hợp metric qua các fold"]
~~~

Có thể dùng expanding window (tập train ngày càng dài) hoặc sliding window (chỉ giữ một khoảng lịch sử gần nhất). Expanding window phù hợp khi lịch sử cũ vẫn hữu ích; sliding window có thể phù hợp khi quá trình sinh dữ liệu thay đổi nhanh.

### 2.4. So sánh công bằng

Khi so sánh ba họ mô hình, cần giữ nhất quán:

1. Cùng tập thời gian train, validation và test.
2. Cùng forecast origin và cùng horizon.
3. Cùng cách xử lý missing values và outliers.
4. Cùng thông tin ngoại sinh có thể biết tại thời điểm dự báo.
5. Cùng các mốc dự báo và quy tắc cập nhật quan sát mới.
6. Cùng metric và cùng cách tổng hợp qua chuỗi/fold.

Nếu mô hình A dự báo 12 bước từ một mốc còn mô hình B được cập nhật bằng giá trị thực sau mỗi bước, kết quả không thể so trực tiếp. Mô hình B đã nhận thêm thông tin trong quá trình dự báo.

## 3. Mô hình thống kê

Mô hình thống kê mô tả trực tiếp các thành phần hoặc cấu trúc phụ thuộc thời gian. Chúng thường có dạng toán học rõ ràng, dễ diễn giải hơn về xu hướng, mùa vụ và tự tương quan.

### 3.1. Exponential Smoothing và ETS

Exponential Smoothing gán trọng số giảm dần cho các quan sát cũ. Phiên bản đơn giản chỉ mô hình hóa mức (*level*). Holt bổ sung xu hướng (*trend*). Holt–Winters bổ sung mùa vụ (*seasonality*).

Một dạng cập nhật level đơn giản:

\[
\ell_t=\alpha y_t+(1-\alpha)\ell_{t-1},
\]

với \(0\leq\alpha\leq1\). Giá trị \(\alpha\) lớn khiến mức ước lượng phản ứng nhanh với dữ liệu mới; nhỏ hơn làm chuỗi mượt hơn.

ETS biểu diễn ba thành phần bằng lựa chọn Error, Trend và Seasonality:

- Error: additive hoặc multiplicative.
- Trend: none, additive hoặc multiplicative; có thể dùng damped trend.
- Seasonality: none, additive hoặc multiplicative.

**Mùa vụ additive** phù hợp khi biên độ dao động mùa vụ tương đối ổn định theo mức chuỗi. **Mùa vụ multiplicative** phù hợp khi biên độ tăng giảm tỷ lệ với mức chuỗi và dữ liệu dương. Nếu có giá trị 0 hoặc âm, dạng multiplicative có thể không phù hợp.

Ưu điểm:

- Mô hình hóa level, trend và seasonality trực tiếp.
- Cần ít đặc trưng thủ công.
- Dự báo nhiều bước tự nhiên từ trạng thái đã ước lượng.
- Có thể cung cấp khoảng dự báo dựa trên giả định sai số của mô hình.

Hạn chế:

- Khó mô tả nhiều yếu tố phi tuyến hoặc tương tác phức tạp.
- Mùa vụ thay đổi theo thời gian có thể cần mô hình linh hoạt hơn.
- Dự báo dài hạn phụ thuộc mạnh vào giả định xu hướng và mùa vụ.

### 3.2. AR, MA và ARIMA

ARIMA kết hợp tự hồi quy (AR), sai phân (I) và trung bình trượt sai số (MA):

\[
ARIMA(p,d,q).
\]

- \(p\): số độ trễ của phần tự hồi quy.
- \(d\): số lần sai phân để xử lý xu hướng không dừng.
- \(q\): số độ trễ của thành phần sai số.

Một dạng AR(p) sau sai phân có thể viết:

\[
\Delta^d y_t=c+\sum_{j=1}^{p}\phi_j\Delta^d y_{t-j}+\varepsilon_t.
\]

ARIMA phù hợp khi cấu trúc tự tương quan là tín hiệu quan trọng và có thể mô tả bằng mô hình tuyến tính. SARIMA bổ sung thành phần mùa vụ:

\[
SARIMA(p,d,q)(P,D,Q)_s,
\]

trong đó \(s\) là chu kỳ mùa vụ, còn \(P,D,Q\) là các bậc AR, sai phân và MA theo mùa vụ.

Ưu điểm:

- Mô tả cấu trúc tự tương quan và sai phân rõ ràng.
- Có thể xử lý xu hướng và mùa vụ qua sai phân thường và sai phân mùa vụ.
- Phù hợp làm benchmark mạnh cho chuỗi đơn biến có cấu trúc ổn định.

Hạn chế:

- Chọn bậc mô hình và kiểm tra tính dừng cần chuyên môn.
- Quan hệ phi tuyến phức tạp không được mô tả tự nhiên.
- Nhiều chuỗi hoặc nhiều mùa vụ có thể khiến việc chọn cấu hình khó.

### 3.3. SARIMAX và biến ngoại sinh

SARIMAX mở rộng SARIMA bằng biến ngoại sinh \(x_t\), ví dụ giá bán, khuyến mãi, ngày lễ hoặc nhiệt độ:

\[
y_t=\beta^\mathsf{T}x_t+n_t,
\]

trong đó \(n_t\) tuân theo cấu trúc ARIMA/SARIMA.

Biến ngoại sinh chỉ hữu ích cho dự báo nếu giá trị tương lai của nó đã biết hoặc có dự báo riêng tại thời điểm dự báo. Lịch nghỉ lễ thường biết trước; thời tiết tương lai cần dự báo thời tiết; giá đối thủ có thể chưa biết. Dùng giá trị thực tế tương lai trong backtest sẽ gây leakage.

### 3.4. Khi nào nên bắt đầu bằng mô hình thống kê?

- Chuỗi có xu hướng và mùa vụ tương đối rõ.
- Lịch sử của một chuỗi đủ dài.
- Cần dự báo và giải thích thành phần level/trend/seasonality.
- Cần khoảng dự báo có cơ sở mô hình.
- Muốn có benchmark dễ kiểm tra trước khi thêm đặc trưng và thuật toán phức tạp.

## 4. Hồi quy cho chuỗi thời gian

Hồi quy tuyến tính không tự hiểu thứ tự thời gian. Ta chuyển chuỗi thành bài toán supervised learning bằng cách tạo đặc trưng từ quá khứ và thông tin lịch.

### 4.1. Mô hình hồi quy với lag features

Một mô hình hồi quy:

\[
\hat y_t=\beta_0+\sum_{j=1}^{k}\beta_jx_{tj}.
\]

Các đặc trưng có thể gồm:

- Lag 1: giá trị kỳ ngay trước.
- Lag 7 hoặc lag 12: cùng thứ trong tuần hoặc cùng tháng năm trước, tùy tần suất.
- Rolling mean/median: thống kê của các kỳ trước.
- Calendar: tháng, thứ trong tuần, ngày lễ, đầu/cuối tháng.
- Exogenous: giá, khuyến mãi, nhiệt độ, số ngày mở cửa nếu biết trước.

Ví dụ với chuỗi tháng:

\[
X_t=[y_{t-1},y_{t-2},y_{t-12},
\operatorname{mean}(y_{t-1},y_{t-2},y_{t-3}),
\operatorname{month}(t)].
\]

Mô hình không nhìn thấy tương lai nếu tất cả lag và rolling features đều được dịch để kết thúc tại \(t-1\).

### 4.2. Rolling statistics phải tránh leakage

Đúng:

\[
rolling\_mean_t=\operatorname{mean}(y_{t-1},\ldots,y_{t-w}).
\]

Sai nếu dùng để dự báo \(y_t\):

\[
\operatorname{mean}(y_t,y_{t-1},\ldots,y_{t-w+1}),
\]

vì giá trị mục tiêu \(y_t\) đã lọt vào đặc trưng.

Trong Pandas, có thể dùng shift trước rolling:

~~~python
lag_1 = y.shift(1)
rolling_mean_3 = y.shift(1).rolling(3).mean()
~~~

### 4.3. Linear Regression, Ridge và Lasso

Linear Regression tìm hệ số để giảm tổng bình phương sai số. Ridge thêm regularization L2:

\[
\mathcal{L}_{Ridge}=
\sum_t(y_t-\hat y_t)^2+\lambda\|\beta\|_2^2.
\]

Lasso dùng L1:

\[
\mathcal{L}_{Lasso}=
\sum_t(y_t-\hat y_t)^2+\lambda\|\beta\|_1.
\]

Ridge hữu ích khi các lag tương quan mạnh; Lasso có thể đưa một số hệ số về 0 và tạo lựa chọn đặc trưng thưa. Cả hai vẫn giả định quan hệ tuyến tính theo các đặc trưng đã tạo.

Ưu điểm của hồi quy:

- Đơn giản, dễ kiểm tra và giải thích hệ số.
- Kết hợp được lag, calendar và biến ngoại sinh.
- Huấn luyện nhanh, có thể làm baseline mạnh.
- Có thể ngoại suy xu hướng nếu đưa thời gian vào dạng tuyến tính hoặc dùng mô hình xu hướng riêng.

Hạn chế:

- Cần thiết kế đặc trưng thời gian đúng.
- Quan hệ phi tuyến và tương tác không tự xuất hiện trong Linear Regression.
- Lag và rolling features làm mất một số dòng đầu chuỗi.
- Hệ số có thể không ổn định khi các lag tương quan cao.

## 5. Gradient Boosting cho chuỗi thời gian

### 5.1. Ý tưởng

Gradient boosting xây một dãy mô hình yếu, thường là cây quyết định nông. Mỗi cây mới tập trung giảm phần sai số còn lại theo hàm mất mát đã chọn:

\[
F_M(x)=F_0(x)+\sum_{m=1}^{M}\eta h_m(x),
\]

trong đó \(h_m\) là cây ở vòng \(m\), còn \(\eta\) là learning rate.

Các thư viện thường gặp:

- HistGradientBoostingRegressor trong scikit-learn.
- XGBoost.
- LightGBM.
- CatBoost.

Các mô hình này không tự hiểu chuỗi thời gian chỉ vì dữ liệu có timestamp. Cần tạo lag, rolling, calendar và exogenous features tương tự hồi quy.

### 5.2. Vì sao boosting có thể tốt?

Boosting có thể học:

- Quan hệ phi tuyến giữa lag và mục tiêu.
- Tương tác giữa tháng, ngày lễ và mức bán.
- Ngưỡng thay đổi hành vi, ví dụ nhu cầu tăng mạnh khi nhiệt độ vượt một mức.
- Tác động khác nhau của cùng một biến ở các phân khúc hoặc thời điểm.

Với dữ liệu nhiều chuỗi, có thể huấn luyện một mô hình chung và thêm đặc trưng nhận diện sản phẩm, cửa hàng hoặc khu vực. Cách này chia sẻ thông tin giữa các chuỗi nhưng cần chia tập và đánh giá để tránh mô hình chỉ học thuộc các ID.

### 5.3. Hạn chế quan trọng

- Cần feature engineering và backtesting cẩn thận.
- Cây quyết định thường không ngoại suy xu hướng tuyến tính vượt xa miền giá trị đã thấy. Nếu thời gian là số tăng dần, cây có thể tạo các vùng hằng số thay vì tiếp tục tăng.
- Boosting có thể overfit khi quá nhiều cây, cây quá sâu hoặc dữ liệu ít.
- Điểm dự báo không tự động đi kèm khoảng dự báo được hiệu chỉnh.
- Mô hình lớn có thể khó giải thích hơn hồi quy tuyến tính.

Để mô hình hóa xu hướng dài hạn, có thể đưa trend index, mô hình xu hướng riêng, biến thời gian đã biến đổi hoặc kết hợp boosting với baseline thống kê. Cần kiểm tra trên các giai đoạn tương lai, vì cải thiện trong train không chứng minh khả năng ngoại suy.

### 5.4. Các siêu tham số cần kiểm tra

| Tham số | Tác động |
| --- | --- |
| n_estimators / max_iter | Số vòng boosting; quá nhiều vòng có thể overfit |
| learning_rate | Bước đóng góp của mỗi cây; nhỏ thường cần nhiều vòng hơn |
| max_depth / max_leaf_nodes | Độ phức tạp của từng cây |
| min_samples_leaf | Số mẫu tối thiểu trong lá, giúp làm mượt dự đoán |
| l2_regularization | Phạt độ lớn leaf values trong một số triển khai |
| loss | Hàm mất mát, ví dụ squared error hoặc absolute error tùy thư viện |

Chọn siêu tham số trên validation theo thời gian. Không dùng random cross-validation mặc định cho dữ liệu chuỗi.

## 6. So sánh ba họ mô hình

| Tiêu chí | Mô hình thống kê | Hồi quy đặc trưng | Gradient boosting |
| --- | --- | --- | --- |
| Cách biểu diễn thời gian | Trạng thái, tự tương quan, trend/seasonality | Lag, rolling, calendar và exogenous | Cùng bộ đặc trưng như hồi quy |
| Quan hệ học được | Thường tuyến tính hoặc cấu trúc tham số quy định | Tuyến tính theo đặc trưng | Phi tuyến và tương tác |
| Feature engineering | Thường ít hơn | Cần thiết kế có chủ đích | Cần thiết kế có chủ đích |
| Ngoại suy trend | ETS/ARIMA có cấu trúc trend phù hợp | Có thể ngoại suy nếu mô hình có trend tuyến tính | Cây đơn lẻ thường ngoại suy kém |
| Dữ liệu nhiều chuỗi | Có thể cần mô hình riêng hoặc mô hình phân cấp | Dễ tạo mô hình chung với ID/features | Có thể học chung từ nhiều chuỗi |
| Giải thích | Thành phần mô hình thường rõ | Hệ số dễ đọc hơn | Cần feature importance/SHAP và kiểm tra bổ sung |
| Khoảng dự báo | Có thể suy ra từ giả định mô hình | Cần phương pháp bổ sung | Cần quantile loss, conformal hoặc bootstrap |
| Điểm mạnh | Cấu trúc chuỗi rõ, benchmark tốt | Nhanh, đơn giản, linh hoạt | Học phi tuyến và tương tác mạnh |
| Rủi ro | Sai giả định, cấu trúc thay đổi | Leakage do feature sai | Overfit, ngoại suy kém, feature leakage |

Không chọn mô hình chỉ dựa vào độ phức tạp. Một seasonal naive có thể thắng boosting nếu chuỗi có mùa vụ ổn định và ít quan hệ phi tuyến.

## 7. Ví dụ thực hành: so sánh trên chuỗi doanh số tháng

Ví dụ dưới đây tạo chuỗi doanh số tổng hợp có xu hướng, mùa vụ năm và nhiễu. Mục tiêu là dự báo **một tháng tiếp theo theo kiểu cuốn chiếu**: sau khi quan sát được doanh số tháng hiện tại, hệ thống dự báo tháng kế tiếp. Khi đó, lag của tháng kế tiếp được phép dùng doanh số thực tế vừa nhận.

Nếu sản phẩm cần dự báo cả 12 tháng tại một mốc cố định, phải dùng giao thức nhiều bước riêng ở mục 8; không được dùng các giá trị thực tế của giai đoạn validation để tạo lag cho các tháng xa hơn.

### 7.1. Tạo dữ liệu minh họa

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
dates = pd.date_range("2016-01-01", periods=120, freq="MS")
t = np.arange(len(dates))

trend = 200 + 0.8 * t
seasonality = 25 * np.sin(2 * np.pi * t / 12)
noise = rng.normal(0, 8, size=len(dates))

y = pd.Series(
    trend + seasonality + noise,
    index=dates,
    name="sales",
)

print(y.head())
~~~

Đây là dữ liệu giả lập để minh họa quy trình. Không diễn giải các con số như kết quả kinh doanh thực.

### 7.2. Tạo đặc trưng chỉ từ quá khứ

~~~python
features = pd.DataFrame(index=dates)
features["lag_1"] = y.shift(1)
features["lag_2"] = y.shift(2)
features["lag_12"] = y.shift(12)
features["rolling_mean_3"] = y.shift(1).rolling(3).mean()
features["rolling_mean_12"] = y.shift(1).rolling(12).mean()
features["trend_idx"] = np.arange(len(y))

month = dates.month
features["month_sin"] = np.sin(2 * np.pi * month / 12)
features["month_cos"] = np.cos(2 * np.pi * month / 12)

dataset = features.join(y.rename("target")).dropna()

cutoff = dates[96]
train = dataset.loc[dataset.index < cutoff]
valid = dataset.loc[dataset.index >= cutoff]

feature_cols = features.columns.tolist()
X_train = train[feature_cols]
y_train = train["target"]
X_valid = valid[feature_cols]
y_valid = valid["target"]

print("Train:", X_train.shape, y_train.index.min(), y_train.index.max())
print("Validation:", X_valid.shape, y_valid.index.min(), y_valid.index.max())
~~~

Rolling mean được tính sau khi shift một kỳ, vì vậy không chứa mục tiêu tại chính thời điểm cần dự báo. Cutoff được chọn theo thứ tự thời gian, không shuffle.

### 7.3. Seasonal naive baseline

~~~python
seasonal_naive = y.shift(12).loc[y_valid.index]
~~~

Ở giao thức cuốn chiếu một bước, khi dự báo tháng \(t\), giá trị tháng \(t-12\) đã được quan sát. Nếu dự báo toàn bộ 12 tháng từ một mốc, cần bảo đảm các giá trị dùng làm seasonal lag đều thuộc lịch sử tại mốc đó hoặc là dự báo đã tạo ra, không phải actual tương lai.

### 7.4. Mô hình hồi quy Ridge

~~~python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge

ridge = make_pipeline(
    StandardScaler(),
    Ridge(alpha=10.0),
)
ridge.fit(X_train, y_train)
ridge_pred = pd.Series(
    ridge.predict(X_valid),
    index=y_valid.index,
    name="ridge",
)
~~~

Pipeline đảm bảo scaler chỉ được fit trên train. Ridge xử lý các lag có tương quan bằng regularization L2.

### 7.5. Gradient boosting

~~~python
from sklearn.ensemble import HistGradientBoostingRegressor

boosting = HistGradientBoostingRegressor(
    learning_rate=0.05,
    max_iter=300,
    max_leaf_nodes=15,
    min_samples_leaf=10,
    l2_regularization=1.0,
    random_state=42,
)

boosting.fit(X_train, y_train)
boost_pred = pd.Series(
    boosting.predict(X_valid),
    index=y_valid.index,
    name="gradient_boosting",
)
~~~

Boosting dùng cùng lag, rolling và calendar features với Ridge. Như vậy khác biệt chính trong ví dụ đến từ cách mô hình hóa quan hệ giữa đặc trưng và mục tiêu, không phải một mô hình được cung cấp thêm thông tin tương lai.

### 7.6. SARIMAX và cập nhật cuốn chiếu

SARIMAX có thể dự báo một bước rồi cập nhật trạng thái bằng quan sát thực tế mới. Ví dụ này giữ tham số đã fit trên train, sau mỗi dự báo mới đưa actual vừa quan sát vào bộ lọc trạng thái mà không fit lại tham số:

~~~python
from statsmodels.tsa.statespace.sarimax import SARIMAX

stat_model = SARIMAX(
    y_train,
    order=(1, 1, 1),
    seasonal_order=(1, 1, 1, 12),
    enforce_stationarity=False,
    enforce_invertibility=False,
)
stat_fit = stat_model.fit(disp=False)

sarimax_values = []
for timestamp, actual in y_valid.items():
    forecast = stat_fit.get_forecast(steps=1)
    prediction = float(forecast.predicted_mean.iloc[0])
    sarimax_values.append(prediction)

    new_observation = pd.Series(
        [actual],
        index=[timestamp],
        name="sales",
    )
    stat_fit = stat_fit.append(
        new_observation,
        refit=False,
    )

sarimax_pred = pd.Series(
    sarimax_values,
    index=y_valid.index,
    name="sarimax",
)
~~~

Trong backtest này, mô hình được cập nhật trạng thái sau mỗi tháng nhưng không ước lượng lại tham số. Ridge và boosting giữ tham số đã fit trên train, đồng thời nhận lag mới từ dữ liệu thực tế ở từng bước. Đây là một giao thức rolling one-step hợp lệ nếu hệ thống thật cũng nhận actual mới trước khi phát hành dự báo kế tiếp.

Nếu muốn đánh giá khả năng thích nghi bằng cách refit định kỳ, cần áp dụng lịch refit tương tự cho từng họ mô hình và ghi rõ chi phí tính toán.

### 7.7. Tính metric trên cùng validation

~~~python
from sklearn.metrics import mean_absolute_error, mean_squared_error

predictions = {
    "seasonal_naive": seasonal_naive,
    "sarimax": sarimax_pred,
    "ridge": ridge_pred,
    "gradient_boosting": boost_pred,
}

mase_scale = y_train.diff(12).abs().dropna().mean()

rows = []
for model_name, pred in predictions.items():
    aligned = pd.concat(
        [y_valid.rename("actual"), pred.rename("predicted")],
        axis=1,
    ).dropna()

    mae = mean_absolute_error(
        aligned["actual"],
        aligned["predicted"],
    )
    rmse = np.sqrt(
        mean_squared_error(
            aligned["actual"],
            aligned["predicted"],
        )
    )
    mase = mae / mase_scale

    rows.append({
        "model": model_name,
        "MAE": mae,
        "RMSE": rmse,
        "MASE": mase,
    })

results = pd.DataFrame(rows).sort_values("MAE")
print(results.to_string(index=False))
~~~

Đoạn mã tính kết quả khi chạy trong môi trường có các thư viện tương ứng; bài học không giả định trước mô hình nào thắng. Hãy đọc cả MAE, RMSE và MASE, rồi kiểm tra residual theo thời gian trước khi chọn mô hình.

## 8. Dự báo nhiều bước tại một mốc

Một hệ thống lập kế hoạch có thể cần dự báo 6 hoặc 12 kỳ cùng lúc. Đây là giao thức fixed-origin: tại thời điểm \(t\), chỉ dữ liệu đến \(t\) được biết; dự báo tạo ra:

\[
\hat y_{t+1\mid t},\hat y_{t+2\mid t},\ldots,\hat y_{t+H\mid t}.
\]

Ba cách phổ biến:

### 8.1. Recursive forecasting

Huấn luyện mô hình một bước. Dự báo kỳ \(t+1\), sau đó dùng dự báo này làm lag để tạo đặc trưng cho \(t+2\), tiếp tục đến \(t+H\).

Ưu điểm: một mô hình có thể dùng cho nhiều horizon. Nhược điểm: sai số dự báo sớm có thể truyền sang các bước sau.

### 8.2. Direct forecasting

Huấn luyện một mô hình riêng cho mỗi horizon \(h\), dự đoán trực tiếp \(y_{t+h}\) từ thông tin đến \(t\). Cách này tránh truyền dự báo qua từng bước nhưng cần nhiều mô hình và nhiều dữ liệu train.

### 8.3. Multi-output forecasting

Huấn luyện một mô hình tạo vector nhiều giá trị tương lai cùng lúc. Cách này học quan hệ giữa các horizon nhưng cần estimator hỗ trợ multi-output hoặc kiến trúc riêng.

Mô hình thống kê như SARIMA có thể tạo dự báo nhiều bước bằng forecast(H). Với hồi quy và boosting, cần triển khai recursive, direct hoặc multi-output rõ ràng. Không so kết quả fixed-origin của mô hình này với rolling one-step của mô hình khác.

## 9. Đo sai số và phân tích khả năng khái quát hóa

### 9.1. MAE và RMSE

\[
MAE=\frac{1}{N}\sum_{t=1}^{N}|y_t-\hat y_t|,
\]

\[
RMSE=\sqrt{\frac{1}{N}\sum_{t=1}^{N}(y_t-\hat y_t)^2}.
\]

MAE dễ diễn giải theo đơn vị gốc của target. RMSE phạt sai số lớn mạnh hơn và nhạy với outlier.

### 9.2. MAPE và sMAPE

MAPE:

\[
MAPE=\frac{100}{N}\sum_t
\left|\frac{y_t-\hat y_t}{y_t}\right|.
\]

MAPE không ổn định khi \(y_t=0\) hoặc rất gần 0. Với chuỗi có giá trị bằng 0, không nên dùng MAPE làm metric duy nhất.

sMAPE dùng mẫu số đối xứng:

\[
sMAPE=\frac{100}{N}\sum_t
\frac{2|y_t-\hat y_t|}{|y_t|+|\hat y_t|}.
\]

sMAPE vẫn cần quy ước cho trường hợp cả actual và forecast bằng 0, và cách định nghĩa sMAPE có thể khác giữa công cụ.

### 9.3. MASE

MASE so sánh MAE của mô hình với sai số naive hoặc seasonal naive trên train:

\[
MASE=
\frac{MAE_{\text{model}}}
{\frac{1}{T-s}\sum_{t=s+1}^{T}|y_t-y_{t-s}|}.
\]

Với mùa vụ chu kỳ \(s\), MASE nhỏ hơn 1 nghĩa là MAE của mô hình thấp hơn sai số seasonal-naive trung bình trên train theo cách chuẩn hóa này. MASE hữu ích khi so sánh nhiều chuỗi có thang đo khác nhau.

### 9.4. Phân tích residual

Residual:

\[
e_t=y_t-\hat y_t.
\]

Không chỉ xem một con số tổng hợp. Hãy kiểm tra:

- Residual có trung bình gần 0 không?
- Có xu hướng hoặc mùa vụ còn sót lại không?
- Có tự tương quan đáng kể không?
- Sai số có tăng theo mức dự báo không?
- Có một số giai đoạn hoặc nhóm sản phẩm sai nhiều hơn không?
- Mô hình thường dự báo thấp hay cao?

Residual có cấu trúc cho thấy mô hình chưa giải thích hết thông tin trong chuỗi. Ví dụ residual lặp lại theo tháng có thể chỉ ra mùa vụ chưa được mô hình hóa.

### 9.5. Tổng hợp theo horizon và phân khúc

Với dự báo nhiều bước, báo MAE/RMSE riêng cho horizon 1, 3, 6, 12 thay vì chỉ gộp. Một mô hình có thể tốt ở ngắn hạn nhưng kém ở dài hạn.

Với nhiều sản phẩm hoặc cửa hàng, nên báo:

- Metric trung bình theo chuỗi.
- Metric gộp theo tổng doanh số nếu mục tiêu là tổng thể.
- Phân vị hoặc phân phối sai số để thấy chuỗi khó.
- Hiệu quả theo nhóm volume, độ dài lịch sử và mức độ mùa vụ.

Trung bình đơn giản có thể che giấu việc một số chuỗi nhỏ hoặc hiếm có sai số rất lớn.

## 10. Chẩn đoán overfit, drift và độ ổn định

### 10.1. Overfit

Dấu hiệu:

- Train error giảm mạnh nhưng validation error cao.
- Boosting tăng số cây hoặc độ sâu làm train tốt hơn nhưng validation xấu đi.
- Hồi quy có quá nhiều lag hoặc tương tác so với lượng dữ liệu.
- Kết quả thay đổi mạnh theo cutoff hoặc seed.

Biện pháp:

- Giảm độ phức tạp mô hình.
- Tăng regularization hoặc min samples per leaf.
- Chọn đặc trưng dựa trên validation theo thời gian.
- Dùng nhiều rolling folds thay vì một split.
- So sánh với baseline để xác định mức cải thiện thực.

### 10.2. Concept drift

Quan hệ giữa lịch sử và tương lai có thể thay đổi do:

- Thay đổi giá hoặc chính sách khuyến mãi.
- Dịch chuyển hành vi khách hàng.
- Catalog, quy trình hoặc năng lực cung ứng thay đổi.
- Sự kiện bất thường hoặc thay đổi môi trường.

Khi đó, mô hình fit trên quá khứ xa có thể kém phù hợp. So sánh expanding window với sliding window, theo dõi residual và thiết kế lịch retrain dựa trên dữ liệu mới.

### 10.3. Stability

Một mô hình chỉ thắng ở một cutoff có thể không đáng tin. Hãy so sánh:

- Kết quả qua nhiều cutoff.
- Kết quả qua các mùa khác nhau.
- Kết quả qua nhóm sản phẩm hoặc khu vực.
- Độ nhạy khi thay đổi nhẹ siêu tham số.
- Chi phí huấn luyện và thời gian suy luận.

Chọn mô hình dựa trên hiệu quả trung bình và độ biến động, không chỉ fold tốt nhất.

## 11. Khoảng dự báo và thông tin ngoại sinh

### 11.1. Điểm dự báo không mô tả toàn bộ bất định

Một dự báo điểm cho biết giá trị trung tâm hoặc kỳ vọng theo mô hình. Lập kế hoạch tồn kho hoặc nhân sự thường cần biết mức bất định:

\[
[\hat y_{t+h}^{low},\hat y_{t+h}^{high}].
\]

ETS/ARIMA có thể tạo prediction intervals dựa trên giả định sai số và mô hình. Với hồi quy hoặc boosting, có thể dùng quantile regression, conformal prediction hoặc bootstrap residual; cần kiểm tra coverage thực tế trên dữ liệu giữ riêng.

Khoảng dự báo thường rộng hơn khi horizon tăng. Nếu khoảng quá hẹp so với tỷ lệ sai số thực tế, hệ thống đánh giá thấp rủi ro.

### 11.2. Biến ngoại sinh phải có sẵn

Các biến như giá, chương trình khuyến mãi, thời tiết, ngày lễ và tồn kho có thể cải thiện dự báo. Nhưng phải phân loại:

- Biết chắc trước: lịch lễ, kế hoạch giá đã chốt.
- Có dự báo riêng: thời tiết, nhu cầu thị trường.
- Chỉ biết sau: doanh số thực tế tương lai, số click tương lai.

Chỉ hai nhóm đầu có thể được dùng trực tiếp cho dự báo tương lai, và nhóm có dự báo riêng phải dùng đúng phiên bản dự báo được phát hành tại forecast origin trong backtest. Dùng dữ liệu đã được cập nhật sau thời điểm dự báo là leakage.

## 12. Quy trình chọn mô hình

~~~mermaid
flowchart TD
    A["Xác định horizon và tần suất"] --> B["Làm sạch, kiểm tra missing và outlier"]
    B --> C["Tạo naive và seasonal-naive baselines"]
    C --> D["Backtesting theo thời gian"]
    D --> E["Fit ETS/ARIMA/SARIMAX"]
    D --> F["Tạo lag/calendar/exogenous features"]
    F --> G["Fit regression"]
    F --> H["Fit gradient boosting"]
    E --> I["Đánh giá cùng forecast origins"]
    G --> I
    H --> I
    I --> J["Phân tích residual, horizon và stability"]
    J --> K["Chọn mô hình, theo dõi và retrain"]
~~~

Checklist trước khi chốt:

1. Mô hình có dự báo đúng horizon mà nghiệp vụ cần không?
2. Split có giữ đúng thứ tự thời gian không?
3. Feature rolling có shift để loại target hiện tại không?
4. Biến ngoại sinh có thật sự sẵn có tại forecast origin không?
5. Baseline seasonal-naive đã được tính chưa?
6. Mọi mô hình có dùng cùng forecast origin và candidate information không?
7. Đã kiểm tra residual và sai số theo từng horizon chưa?
8. Có giai đoạn nào mô hình thất bại rõ rệt không?
9. Chi phí huấn luyện, suy luận và cập nhật có chấp nhận được không?
10. Có quy trình theo dõi drift và retrain không?

## 13. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Chọn họ mô hình

Một chuỗi doanh số tháng có xu hướng tăng và mùa vụ năm ổn định trong 8 năm. Doanh nghiệp cần dự báo 3 tháng tới.

a. Nêu một mô hình thống kê nên thử trước.

b. Nêu một baseline cần có.

c. Khi nào nên thử hồi quy hoặc gradient boosting?

### Bài 2 — Phát hiện leakage

Để dự báo doanh số tháng \(t\), một nhóm tạo rolling mean bằng trung bình các giá trị từ \(y_{t-2}\) đến \(y_t\).

a. Sai ở đâu?

b. Viết biểu thức rolling mean hợp lệ với cửa sổ 3 kỳ.

c. Viết một dòng Pandas tạo đặc trưng đúng.

### Bài 3 — So sánh hai giao thức

Hệ thống A dự báo 6 tháng từ đầu năm và không nhận thêm actual trong 6 tháng. Hệ thống B dự báo từng tháng và cập nhật bằng doanh số thực tế sau mỗi tháng.

a. Hai kết quả có thể so trực tiếp không?

b. A tương ứng fixed-origin hay rolling one-step?

c. Muốn so công bằng cần làm gì?

### Bài 4 — Chọn metric

Một chuỗi nhu cầu có nhiều kỳ bằng 0 và một số đỉnh nhu cầu rất lớn.

a. Vì sao MAPE có thể gây vấn đề?

b. MAE và RMSE khác nhau thế nào?

c. Metric chuẩn hóa nào có thể giúp so sánh nhiều chuỗi?

### Bài 5 — Gradient boosting và trend

Một mô hình boosting có train error rất thấp nhưng dự báo 18 tháng tới gần như đi ngang dù chuỗi lịch sử tăng đều.

a. Vì sao cây boosting có thể khó ngoại suy trend?

b. Nêu hai cách cải thiện hoặc kiểm tra.

c. Vì sao cần backtest với horizon dài tương tự production?

### Bài 6 — Đánh giá residual

Sau khi fit SARIMA, residual có đỉnh lặp lại vào tháng 12 mỗi năm.

a. Điều này gợi ý điều gì?

b. Nêu một thay đổi mô hình có thể thử.

c. Vì sao không nên chỉ chọn mô hình theo RMSE tổng?

### Gợi ý tự đối chiếu

**Bài 1.** a. Holt–Winters/ETS có trend và mùa vụ năm hoặc SARIMA với chu kỳ 12. b. Seasonal naive dùng giá trị cùng tháng năm trước. c. Khi có biến ngoại sinh, tương tác phi tuyến hoặc nhiều chuỗi có thể chia sẻ thông tin; cần backtest để xác nhận cải thiện.

**Bài 2.** a. Đặc trưng chứa chính target \(y_t\), gây leakage. b. \(\operatorname{mean}(y_{t-1},y_{t-2},y_{t-3})\). c. Dùng phép tính Pandas: y.shift(1).rolling(3).mean().

**Bài 3.** a. Không, vì B nhận actual mới sau mỗi tháng còn A không có thông tin đó. b. A là fixed-origin multi-step. c. Cho cả hai dự báo cùng một horizon từ cùng forecast origin; hoặc đánh giá cả hai theo rolling one-step nếu đó là cách vận hành.

**Bài 4.** a. MAPE chia cho actual nên không xác định khi actual bằng 0 và rất lớn khi actual gần 0. b. MAE tính sai số tuyệt đối trung bình; RMSE bình phương sai số trước khi lấy căn nên nhạy với lỗi lớn hơn. c. MASE, với seasonal-naive scale phù hợp.

**Bài 5.** a. Cây chia miền đặc trưng thành các vùng và dự đoán hằng số ở mỗi lá, nên thường không tiếp tục xu hướng vượt miền train. b. Thêm trend model hoặc biến thời gian với cấu trúc ngoại suy, kết hợp baseline thống kê, hoặc thử mô hình hồi quy tuyến tính; đánh giá trên rolling origins dài hạn. c. Sai số có thể tích lũy theo horizon và hành vi dài hạn khác rõ dự báo ngắn hạn.

**Bài 6.** a. Mùa vụ tháng 12 chưa được mô hình giải thích hết hoặc cấu trúc mùa vụ sai. b. Kiểm tra seasonal order/chu kỳ 12, holiday regressors hoặc biến tháng. c. RMSE tổng có thể che giấu sai số lặp lại ở giai đoạn quan trọng; cần residual diagnostics và metric theo mùa/horizon.

## Tổng kết

Mô hình thống kê như ETS và SARIMA mô tả trực tiếp level, trend, seasonality và tự tương quan. Hồi quy chuyển chuỗi thành dữ liệu supervised bằng lag, rolling, calendar và biến ngoại sinh. Gradient boosting dùng cùng loại đặc trưng nhưng học quan hệ phi tuyến và tương tác, đồng thời thường khó ngoại suy trend xa. Muốn so sánh đáng tin cậy, cần baseline, split theo thời gian, rolling-origin backtesting và cùng forecast protocol. Chọn metric theo mục tiêu, kiểm tra residual và độ ổn định qua nhiều giai đoạn, rồi cân nhắc chi phí và khả năng cập nhật khi triển khai.
