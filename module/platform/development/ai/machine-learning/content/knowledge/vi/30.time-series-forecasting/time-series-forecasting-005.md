# Phân biệt dự báo trực tiếp với dự báo đệ quy nhiều bước

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao dự báo nhiều bước cần một chiến lược riêng thay vì chỉ gọi mô hình một bước một lần mà không xem xét hệ quả.
2. Phân biệt direct forecasting, recursive forecasting và multi-output direct forecasting.
3. Xây dựng dữ liệu huấn luyện theo forecast origin, lag và horizon mà không rò rỉ giá trị tương lai.
4. Phân tích trade-off giữa tích lũy sai số, số lượng mô hình, độ phức tạp và lượng dữ liệu huấn luyện.
5. Chọn chiến lược phù hợp với horizon, tần suất cập nhật, đặc điểm chuỗi và biến ngoại sinh.
6. Thiết kế rolling-origin backtesting để so sánh các chiến lược trên cùng forecast origins.
7. Đánh giá sai số riêng theo horizon và kiểm tra độ ổn định của dự báo.
8. Triển khai ví dụ direct và recursive bằng Python/scikit-learn.

Bài thuộc chương **Chuỗi thời gian** của module **AI_MACHINE_LEARNING**. Trong nhiều bài toán, hệ thống phải dự báo cả một đoạn tương lai: nhu cầu 14 ngày, tải máy chủ 24 giờ hoặc doanh thu 12 tháng. Có hai chiến lược phổ biến: dự báo trực tiếp từng horizon (direct) và dự báo từng bước rồi dùng dự báo trước làm đầu vào cho bước sau (recursive). Hai chiến lược tạo ra cách huấn luyện, cách sử dụng dữ liệu và kiểu sai số khác nhau. Không có chiến lược luôn tốt hơn; lựa chọn cần dựa trên horizon, lượng dữ liệu, độ ổn định và cách hệ thống vận hành.

## 1. Forecast origin, horizon và cửa sổ đầu vào

Gọi chuỗi quan sát là:

\[
y_1,y_2,\ldots,y_T.
\]

Tại forecast origin \(t\), hệ thống chỉ biết dữ liệu đến \(y_t\). Ta muốn dự báo:

\[
\hat y_{t+1\mid t},\hat y_{t+2\mid t},\ldots,
\hat y_{t+H\mid t},
\]

trong đó \(H\) là số bước dự báo tối đa.

Một cách tạo feature phổ biến là dùng \(L\) giá trị gần nhất:

\[
X_t=[y_t,y_{t-1},\ldots,y_{t-L+1}].
\]

Với dữ liệu theo giờ, \(L=24\) có thể biểu diễn một ngày gần nhất; với dữ liệu theo ngày, \(L=7\) có thể biểu diễn một tuần gần nhất. Cửa sổ đầu vào cần đủ dài để chứa thông tin có ích, nhưng quá dài có thể tăng số feature và làm mô hình khó học.

Điểm quan trọng: feature tại origin \(t\) chỉ được tạo từ thông tin có sẵn đến \(t\). Không được dùng \(y_{t+1}\) hoặc bất kỳ giá trị nào sau origin để tạo lag, rolling statistic hay biến đầu vào.

## 2. Bài toán dự báo nhiều bước

Nếu chỉ cần dự báo một bước, ta có thể học:

\[
\hat y_{t+1\mid t}=f(X_t).
\]

Nếu cần \(H\) bước, cần tạo cả vector dự báo:

\[
\hat{\mathbf y}_{t+1:t+H\mid t}
=
[\hat y_{t+1\mid t},\ldots,\hat y_{t+H\mid t}].
\]

Có nhiều cách để tạo vector này:

- **Direct:** học một mô hình riêng cho từng horizon.
- **Recursive:** học một mô hình một bước rồi lặp mô hình đó.
- **Multi-output direct:** học một mô hình dự đoán đồng thời cả vector tương lai.
- **Hybrid/DirRec/rectification:** kết hợp các dự báo hoặc dùng dự báo trước để hỗ trợ bước sau.

Trong bài này, direct và recursive là hai chiến lược chính cần hiểu rõ trước khi chọn phương án kết hợp.

## 3. Direct forecasting — dự báo trực tiếp

Direct forecasting huấn luyện một hàm riêng cho từng horizon:

\[
\boxed{\hat y_{t+h\mid t}=f_h(X_t),\quad h=1,\ldots,H.}
\]

Mô hình cho horizon 1 học dự báo \(y_{t+1}\); mô hình cho horizon 2 học dự báo \(y_{t+2}\); và tiếp tục như vậy.

### Cách tạo dữ liệu huấn luyện

Giả sử chuỗi là:

\[
y_1,y_2,\ldots,y_{100}.
\]

Với cửa sổ đầu vào \(L=5\), một hàng feature tại origin \(t=20\) là:

\[
X_{20}=[y_{20},y_{19},y_{18},y_{17},y_{16}].
\]

Các target tương ứng:

- Horizon 1: \(y_{21}\).
- Horizon 2: \(y_{22}\).
- Horizon 3: \(y_{23}\).

Ba mô hình direct sẽ học ba ánh xạ khác nhau từ cùng kiểu feature sang target ở các horizon tương ứng.

### Ưu điểm

- Dự báo horizon \(h\) không phụ thuộc vào dự báo ở horizon trước.
- Sai số dự báo của một bước không bị đưa trực tiếp làm đầu vào cho bước kế tiếp.
- Mỗi mô hình có thể học quan hệ phù hợp với horizon riêng.
- Dễ đưa biến ngoại sinh đã biết trước cho đúng thời điểm cần dự báo.
- Có thể tối ưu metric hoặc trọng số riêng theo từng horizon.

### Hạn chế

- Cần huấn luyện tới \(H\) mô hình nếu mỗi horizon dùng một estimator riêng.
- Mỗi horizon xa có ít hàng huấn luyện hợp lệ hơn vì target phải nằm trong dữ liệu.
- Các mô hình độc lập có thể tạo đường forecast thiếu nhất quán giữa các horizon.
- Chi phí lưu trữ, tuning và vận hành tăng theo số horizon.
- Nếu dữ liệu ít, các mô hình horizon xa có thể có phương sai lớn.

Direct không loại bỏ mọi sai số. Nó loại bỏ vòng lặp dùng dự báo trước làm feature cho bước sau; mô hình ở horizon xa vẫn có thể dự báo khó hơn do quan hệ tương lai yếu hoặc dữ liệu huấn luyện ít.

## 4. Recursive forecasting — dự báo đệ quy

Recursive forecasting chỉ huấn luyện một mô hình một bước:

\[
\hat y_{t+1\mid t}=f(X_t).
\]

Sau đó dùng giá trị dự báo làm đầu vào cho bước tiếp theo:

\[
\hat y_{t+2\mid t}
=f([\hat y_{t+1\mid t},y_t,\ldots,y_{t-L+2}]).
\]

Lặp lại cho đến horizon \(H\). Sau bước đầu tiên, cửa sổ đầu vào chứa cả giá trị thực đã biết và giá trị dự báo do mô hình tạo ra.

### Ví dụ trực giác

Giả sử mô hình một bước học rằng giá trị kế tiếp gần bằng trung bình có trọng số của hai giá trị gần nhất:

\[
\hat y_{t+1}=0,7y_t+0,3y_{t-1}.
\]

Để dự báo bước 2, mô hình nhận \(\hat y_{t+1}\) thay cho \(y_{t+1}\):

\[
\hat y_{t+2}=0,7\hat y_{t+1}+0,3y_t.
\]

Đến bước 3, đầu vào lại chứa \(\hat y_{t+2}\) và \(\hat y_{t+1}\). Vì vậy, sai số dự báo có thể ảnh hưởng đến các bước sau.

### Ưu điểm

- Chỉ cần một mô hình một bước.
- Có thể tận dụng nhiều cửa sổ huấn luyện hơn so với mô hình direct ở horizon xa.
- Dễ cập nhật khi có quan sát mới: dịch cửa sổ và dự báo tiếp.
- Phù hợp khi quan hệ động lực một bước ổn định và horizon không quá dài.
- Chi phí lưu trữ và quản lý mô hình thường thấp hơn direct nhiều mô hình.

### Hạn chế

- Dự báo trước trở thành feature cho dự báo sau.
- Sai số có thể lan truyền hoặc tích lũy qua nhiều bước.
- Phân phối đầu vào khi suy luận khác phân phối train: train dùng giá trị thực, forecast xa dùng một phần giá trị dự đoán.
- Mô hình một bước có thể tốt nhưng đường dự báo dài hạn vẫn kém.
- Nếu có biến ngoại sinh chưa biết trong tương lai, phải dự báo chúng hoặc dùng kịch bản riêng.

Sai số recursive không nhất thiết tăng đơn điệu ở mọi chuỗi. Một số hệ động lực có thể tự ổn định, nhưng với mô hình nhạy hoặc sai lệch hệ thống, sai số có thể khuếch đại. Cần đo theo horizon thay vì giả định trước kết quả.

## 5. So sánh direct và recursive

| Tiêu chí | Direct | Recursive |
|---|---|---|
| Số mô hình | Thường một mô hình mỗi horizon | Một mô hình một bước |
| Target khi huấn luyện | \(y_{t+h}\) riêng cho từng \(h\) | \(y_{t+1}\) |
| Đầu vào khi dự báo xa | Quan sát đến origin | Có cả dự báo trước |
| Lan truyền sai số qua bước | Không qua chuỗi dự báo trước | Có thể xảy ra |
| Dữ liệu ở horizon xa | Ít hàng hợp lệ hơn | Dùng tập huấn luyện một bước |
| Khả năng học quan hệ riêng theo horizon | Cao | Gián tiếp qua lặp một mô hình |
| Chi phí vận hành | Nhiều mô hình | Ít mô hình |
| Tính nhất quán giữa horizon | Có thể thiếu mượt | Theo cùng quy tắc chuyển trạng thái |

### Cách chọn sơ bộ

- Horizon ngắn, dữ liệu ít, quan hệ một bước ổn định: thử recursive trước.
- Horizon dài, lỗi theo horizon khác nhau rõ rệt: thử direct.
- Có nhiều dữ liệu và cần dự báo cả vector: thử multi-output direct.
- Cần cân bằng độ chính xác và chi phí: benchmark cả hai bằng cùng rolling origins.

Đây là hướng bắt đầu, không phải quy tắc cứng. Kết quả phụ thuộc thuật toán, feature, chất lượng dữ liệu và cách cập nhật forecast.

## 6. Multi-output direct forecasting

Một lựa chọn khác là học một mô hình nhận \(X_t\) và trả về toàn bộ vector:

\[
\boxed{
f(X_t)=
[\hat y_{t+1\mid t},\ldots,\hat y_{t+H\mid t}].
}
\]

Target huấn luyện cho mỗi origin là:

\[
Y_t=[y_{t+1},y_{t+2},\ldots,y_{t+H}].
\]

### Ưu điểm

- Một lần dự báo trả về cả horizon.
- Có thể chia sẻ biểu diễn giữa các horizon.
- Có thể học tương quan giữa các bước tương lai nếu kiến trúc hỗ trợ.
- Dễ triển khai khi estimator hỗ trợ multi-output regression.

### Hạn chế

- Cần đủ dữ liệu để tạo vector target đầy đủ.
- Các horizon có thể có độ khó và thang đo khác nhau.
- Một loss tổng có thể bị horizon có biên độ lớn chi phối.
- Không phải mọi estimator đều hỗ trợ multi-output.

Multi-output direct khác với direct độc lập: direct độc lập có một mô hình cho từng \(h\); multi-output dùng một mô hình dự đoán nhiều target cùng lúc. Nếu dùng wrapper như MultiOutputRegressor, bên trong có thể vẫn là nhiều estimator riêng, không nhất thiết học quan hệ chung giữa các horizon.

## 7. Hybrid và chiến lược kết hợp

Một số chiến lược kết hợp hai cách:

- **DirRec:** mô hình ở horizon sau có thể dùng feature gốc và dự báo từ horizon trước.
- **Rectify:** bắt đầu từ dự báo recursive, sau đó học mô hình hiệu chỉnh residual theo horizon.
- **Direct-recursive ensemble:** kết hợp dự báo direct và recursive bằng trọng số được chọn trên validation.

Ví dụ kết hợp:

\[
\hat y_{t+h}^{hybrid}
=w_h\hat y_{t+h}^{direct}
+(1-w_h)\hat y_{t+h}^{recursive}.
\]

Trọng số \(w_h\) có thể khác theo horizon. Nếu direct tốt ở horizon xa nhưng recursive tốt ở horizon gần, ensemble có thể tận dụng ưu điểm của cả hai.

Không nên chọn trọng số trên test. Cần kiểm tra ensemble có cải thiện ổn định qua nhiều forecast origins hay chỉ tốt trên một giai đoạn.

## 8. Tạo supervised windows đúng cách

Với \(L\) lag và horizon \(H\), một origin \(t\) có feature:

\[
X_t=[y_t,y_{t-1},\ldots,y_{t-L+1}].
\]

Direct target:

\[
Y_{t,h}=y_{t+h}.
\]

Recursive target một bước:

\[
Y_t=y_{t+1}.
\]

Số hàng hợp lệ tối đa trong chuỗi dài \(N\):

- Direct horizon \(h\): \(N-L-h+1\) hàng nếu index bắt đầu từ 0 và target còn nằm trong chuỗi.
- Multi-output tới \(H\): \(N-L-H+1\) hàng.
- Recursive một bước: \(N-L\) hàng.

Horizon càng xa, direct càng mất các hàng gần cuối chuỗi do chưa có target tương lai. Với dữ liệu ít, đây là yếu tố cần cân nhắc.

### Ví dụ bảng cửa sổ

Với \(L=3\), \(H=2\):

| Origin | Feature | Target h=1 | Target h=2 |
|---:|---|---:|---:|
| 3 | [y3, y2, y1] | y4 | y5 |
| 4 | [y4, y3, y2] | y5 | y6 |
| 5 | [y5, y4, y3] | y6 | y7 |

Feature chỉ chứa dữ liệu tại hoặc trước origin. Target nằm ở tương lai so với origin.

## 9. Biến ngoại sinh và thông tin tương lai

Một số feature tương lai có thể biết trước:

- Ngày trong tuần, tháng, quý.
- Lịch nghỉ đã công bố.
- Lịch khuyến mãi đã lên kế hoạch.
- Giá bán hoặc lịch vận hành đã được chốt.

Một số feature không biết trước:

- Thời tiết thực tế chưa xảy ra.
- Giá thị trường tương lai.
- Số lượt truy cập tương lai.
- Trạng thái tồn kho chưa được quyết định.

Với direct, mô hình horizon \(h\) có thể dùng biến ngoại sinh tại \(t+h\) nếu biến đó thực sự đã biết tại origin \(t\). Với recursive, mỗi vòng lặp cũng cần giá trị ngoại sinh của bước tương lai tương ứng.

Nếu biến ngoại sinh chưa biết, cần:

1. Dự báo riêng biến đó và truyền forecast vào mô hình chính.
2. Dùng kịch bản giả định (scenario).
3. Loại biến khỏi feature nếu không thể biết tại thời điểm dự báo.

Không dùng giá trị thực tương lai của biến ngoại sinh trong backtest nếu tại thời điểm dự báo hệ thống không thể biết nó. Đây là một dạng data leakage thường gặp.

## 10. Teacher forcing và distribution shift

Khi huấn luyện mô hình một bước, feature lag thường là giá trị thực:

\[
[y_t,y_{t-1},\ldots].
\]

Nhưng khi recursive forecast, sau bước đầu, feature có thể chứa:

\[
[\hat y_{t+1},y_t,\ldots].
\]

Sự khác nhau này tạo ra distribution shift giữa train và inference. Mô hình được học trên lag thực nhưng phải hoạt động trên lag dự báo có sai số.

Một số phương pháp huấn luyện có thể giảm chênh lệch này bằng cách tạo feature dựa trên dự báo out-of-fold hoặc mô phỏng rollout. Tuy nhiên, phải bảo đảm dự báo dùng để tạo feature không được huấn luyện trên chính target của hàng đó; nếu không, leakage có thể xuất hiện.

## 11. Chọn chiến lược theo horizon

Horizon là yếu tố quan trọng:

- \(h=1\): recursive và direct thường có cùng cấu trúc dự báo một bước.
- Horizon nhỏ: recursive thường ít tốn mô hình; direct có thể không đem lại lợi ích đủ lớn.
- Horizon trung bình: cần so sánh vì sai số recursive có thể bắt đầu ảnh hưởng rõ.
- Horizon dài: direct có thể học quan hệ riêng, nhưng dữ liệu cho từng horizon ít hơn.

Một mô hình direct có thể được huấn luyện riêng cho các mốc \(h=1,7,14,28\) nếu sản phẩm chỉ cần các mốc đó. Không nhất thiết phải tạo mô hình cho mọi bước nếu hệ thống không sử dụng các bước trung gian.

### Horizon không đồng nghĩa chu kỳ mùa vụ

Horizon là số bước tương lai cần dự báo. Season length là số bước trong chu kỳ lặp. Ví dụ dữ liệu theo ngày có season length 7 nhưng horizon có thể là 14 hoặc 30. Hai khái niệm cần được cấu hình và đánh giá riêng.

## 12. Backtesting công bằng giữa các chiến lược

Để so sánh direct và recursive:

1. Dùng cùng tập dữ liệu và cùng thời điểm forecast origin.
2. Tại mỗi origin, chỉ dùng dữ liệu đã có đến origin để huấn luyện.
3. Dùng cùng cửa sổ lag hoặc feature set tương đương.
4. Dự báo cùng horizon \(H\).
5. Đánh giá cùng các target timestamp.
6. Tính metric riêng cho từng horizon.
7. Lặp qua nhiều origin trong validation và test.

Với direct, tại origin \(t\), mô hình cho từng horizon được huấn luyện bằng các hàng có target không vượt quá thời điểm cắt train. Với recursive, mô hình một bước cũng chỉ được huấn luyện bằng target đã quan sát tại thời điểm đó.

### Expanding và sliding window

- **Expanding window:** mỗi origin mới có thêm dữ liệu lịch sử.
- **Sliding window:** chỉ dùng một khoảng lịch sử gần nhất có độ dài cố định.

Chọn cách nào theo vận hành thật. Nếu phân phối dữ liệu thay đổi nhanh, sliding window có thể thích nghi hơn; nếu dữ liệu ổn định và lịch sử dài hữu ích, expanding window có thể tận dụng nhiều dữ liệu.

## 13. Metric theo từng horizon

Với actual \(y_{t+h}\) và forecast \(\hat y_{t+h\mid t}\):

\[
e_{t,h}=y_{t+h}-\hat y_{t+h\mid t}.
\]

MAE tại horizon \(h\):

\[
MAE(h)=\frac{1}{N_h}\sum_t |e_{t,h}|.
\]

RMSE tại horizon \(h\):

\[
RMSE(h)=
\sqrt{\frac{1}{N_h}\sum_t e_{t,h}^2}.
\]

Nên báo:

- MAE/RMSE theo từng horizon.
- Metric trung bình hoặc có trọng số theo horizon nếu nghiệp vụ cần một số tổng hợp.
- Sai số theo từng series hoặc segment.
- Độ biến thiên giữa các forecast origins.

Nếu chỉ báo một MAE gộp, horizon gần có nhiều dự báo hơn hoặc biên độ nhỏ hơn có thể che lấp chất lượng horizon xa.

## 14. Đánh giá đường forecast và tính nhất quán

Ngoài metric từng bước, cần xem hình dạng của toàn bộ đường forecast:

- Có tạo dao động bất thường không?
- Có giữ được trend hoặc mùa vụ hợp lý không?
- Direct có tạo bước nhảy giữa các horizon do các mô hình riêng biệt không?
- Recursive có nhanh chóng hội tụ về hằng số hoặc tăng/giảm không thực tế không?
- Các ràng buộc miền giá trị như không âm có được giữ không?

Một mô hình có MAE tốt nhưng tạo đường dự báo không thể sử dụng có thể không phù hợp cho lập kế hoạch. Có thể cần constraint, post-processing hoặc mô hình có cấu trúc phù hợp hơn.

## 15. Khoảng dự báo và bất định

Direct và recursive có cách hình thành bất định khác nhau:

- Direct: có thể ước lượng phân phối sai số riêng cho từng horizon.
- Recursive: bất định ở bước trước ảnh hưởng đến phân phối đầu vào của bước sau; mô phỏng nhiều đường rollout có thể phản ánh phần lan truyền này.
- Multi-output: có thể học hoặc ước lượng phụ thuộc giữa các horizon nếu phương pháp hỗ trợ.

Một cách thực nghiệm là lấy residuals từ rolling-origin validation theo horizon. Không dùng residual test để hiệu chỉnh khoảng dự báo rồi lại đánh giá coverage trên cùng test.

Khi đánh giá prediction intervals, cần kiểm tra:

- Coverage: tỷ lệ actual nằm trong khoảng.
- Width: độ rộng trung bình của khoảng.
- Coverage theo horizon và theo segment.

Khoảng quá rộng có thể đạt coverage cao nhưng ít hữu ích; cần xem cả coverage và width.

## 16. Ví dụ Python: tạo cửa sổ lag và huấn luyện direct models

Ví dụ dưới dùng RandomForestRegressor và một mô hình cho mỗi horizon. Dữ liệu được chia theo thời gian. Với mỗi horizon, chỉ những hàng có target nằm trước cutoff mới được dùng để huấn luyện.

~~~python
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

def make_horizon_dataset(values, n_lags, horizon):
    values = np.asarray(values, dtype=float)
    X, target, origins = [], [], []

    for origin in range(n_lags - 1, len(values) - horizon):
        lag_window = values[
            origin - n_lags + 1: origin + 1
        ][::-1]
        X.append(lag_window)
        target.append(values[origin + horizon])
        origins.append(origin)

    return (
        np.asarray(X),
        np.asarray(target),
        np.asarray(origins),
    )


# y là chuỗi một chiều, đã sắp xếp theo thời gian.
y = np.asarray(y, dtype=float)
n_lags = 14
horizon_max = 7
cutoff = int(len(y) * 0.8)

origin = cutoff - 1
X_origin = y[origin - n_lags + 1: origin + 1][::-1].reshape(1, -1)
actual_future = y[cutoff:cutoff + horizon_max]

direct_predictions = []
for horizon in range(1, horizon_max + 1):
    X_h, target_h, origins_h = make_horizon_dataset(
        y,
        n_lags,
        horizon,
    )

    # Target phải nằm trước cutoff: origin + horizon < cutoff.
    train_mask = origins_h + horizon < cutoff
    X_train_h = X_h[train_mask]
    y_train_h = target_h[train_mask]

    model_h = RandomForestRegressor(
        n_estimators=200,
        min_samples_leaf=3,
        random_state=42,
        n_jobs=-1,
    )
    model_h.fit(X_train_h, y_train_h)
    direct_predictions.append(
        float(model_h.predict(X_origin)[0])
    )

direct_predictions = np.asarray(direct_predictions)
print("Direct forecast:", direct_predictions)
print("Direct MAE:", mean_absolute_error(
    actual_future,
    direct_predictions,
))
~~~

Trong ví dụ, origin là điểm cuối của train; actual_future chỉ dùng sau khi tạo forecast để đánh giá. Nếu cần đánh giá nhiều origins, lặp quy trình với cutoff thay đổi và huấn luyện lại bằng prefix tương ứng.

## 17. Ví dụ Python: recursive forecasting

Mô hình recursive chỉ học target một bước. Khi dự báo, giá trị dự đoán được nối vào lịch sử để tạo feature cho bước kế tiếp.

~~~python
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

def make_one_step_dataset(values, n_lags):
    values = np.asarray(values, dtype=float)
    X, target, origins = [], [], []

    for origin in range(n_lags - 1, len(values) - 1):
        X.append(
            values[origin - n_lags + 1: origin + 1][::-1]
        )
        target.append(values[origin + 1])
        origins.append(origin)

    return (
        np.asarray(X),
        np.asarray(target),
        np.asarray(origins),
    )


def recursive_forecast(model, history, n_lags, horizon):
    rolling_values = list(np.asarray(history, dtype=float))
    forecasts = []

    for _ in range(horizon):
        features = np.asarray(
            rolling_values[-n_lags:][::-1],
            dtype=float,
        ).reshape(1, -1)
        next_value = float(model.predict(features)[0])
        forecasts.append(next_value)
        rolling_values.append(next_value)

    return np.asarray(forecasts)


y = np.asarray(y, dtype=float)
n_lags = 14
horizon = 7
cutoff = int(len(y) * 0.8)

X, target, origins = make_one_step_dataset(y, n_lags)
train_mask = origins + 1 < cutoff

recursive_model = RandomForestRegressor(
    n_estimators=200,
    min_samples_leaf=3,
    random_state=42,
    n_jobs=-1,
)
recursive_model.fit(X[train_mask], target[train_mask])

recursive_predictions = recursive_forecast(
    recursive_model,
    history=y[:cutoff],
    n_lags=n_lags,
    horizon=horizon,
)

actual_future = y[cutoff:cutoff + horizon]
print("Recursive forecast:", recursive_predictions)
print("Recursive MAE:", mean_absolute_error(
    actual_future,
    recursive_predictions,
))
~~~

Hàm recursive_forecast không cập nhật bằng actual tương lai giữa các bước. Đó là điều kiện để mô phỏng dự báo nhiều bước tại cùng một origin. Nếu dùng actual ở mỗi bước, ta đang đánh giá one-step-ahead với cập nhật quan sát mới, không phải multi-step forecast từ một origin cố định.

## 18. Ví dụ Python: so sánh lỗi theo horizon

Khi đã có forecast từ nhiều origins, nên lưu kết quả ở dạng bảng dài với các cột origin, horizon, actual, direct_prediction và recursive_prediction.

~~~python
import pandas as pd
import numpy as np

# forecasts là DataFrame đã thu thập từ nhiều forecast origins.
forecasts["direct_abs_error"] = (
    forecasts["actual"] - forecasts["direct_prediction"]
).abs()
forecasts["recursive_abs_error"] = (
    forecasts["actual"] - forecasts["recursive_prediction"]
).abs()

summary = forecasts.groupby("horizon").agg(
    direct_mae=("direct_abs_error", "mean"),
    recursive_mae=("recursive_abs_error", "mean"),
    n_forecasts=("actual", "size"),
)

summary["direct_minus_recursive"] = (
    summary["direct_mae"] - summary["recursive_mae"]
)
print(summary)
~~~

Giá trị direct_minus_recursive âm nghĩa là direct có MAE thấp hơn ở horizon đó. Cần xem thêm số origins, độ biến thiên theo thời gian và các segment quan trọng trước khi kết luận.

## 19. Các lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Dùng recursive nhưng chèn actual tương lai giữa các bước | Đánh giá one-step cập nhật liên tục thay vì multi-step tại một origin | Chỉ nối dự báo vào lịch sử trong rollout |
| Huấn luyện direct với target vượt cutoff | Dùng nhãn tương lai để fit mô hình | Điều kiện target index phải nằm trong train |
| Chia ngẫu nhiên các cửa sổ | Cửa sổ chồng lấp có thể rò rỉ thông tin giữa train/test | Chia theo thời gian và origin |
| Dùng cùng metric gộp cho mọi horizon | Che giấu lỗi tăng ở horizon xa | Báo MAE/RMSE theo horizon |
| Cho rằng recursive luôn tích lũy sai số đơn điệu | Hệ động lực có thể khuếch đại hoặc suy giảm sai số | Đo thực nghiệm qua nhiều origins |
| Cho rằng direct luôn chính xác hơn | Horizon xa có ít dữ liệu và mô hình riêng dễ nhiễu | So sánh với cùng ngân sách và validation |
| Dùng quá nhiều mô hình direct với dữ liệu ít | Mỗi horizon có ít target hợp lệ | Giảm số horizon, dùng multi-output hoặc recursive |
| Dùng biến ngoại sinh tương lai chưa biết | Leakage hoặc giả định không khả thi khi triển khai | Dự báo biến ngoại sinh, dùng scenario hoặc loại bỏ |
| Không xét distribution shift | Train dùng lag thực, recursive inference dùng lag dự báo | Kiểm tra rollout và mô phỏng lỗi đầu vào |
| So sánh khác forecast origins | Các chiến lược không dự báo cùng tình huống | Dùng cùng origins, horizon và cutoff |
| Chọn chiến lược trên test | Test mất tính độc lập | Chọn trên validation, khóa quyết định rồi test |
| Không kiểm tra đường forecast | Metric tổng có thể che dao động hoặc giá trị phi thực tế | Vẽ và kiểm tra toàn bộ trajectory |

## 20. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Phân biệt hai chiến lược

Một nhóm huấn luyện mô hình dự báo doanh thu ngày kế tiếp. Khi cần dự báo 14 ngày, nhóm dùng dự báo ngày 1 làm lag cho ngày 2 và tiếp tục.

1. Đây là chiến lược nào?
2. Feature ở bước thứ 10 chứa loại giá trị nào?
3. Vì sao sai số có thể lan truyền?

### Bài 2 — Direct target

Cho chuỗi \(y_1,\ldots,y_{100}\), cửa sổ \(L=10\), horizon \(h=5\).

1. Feature ở origin \(t=30\) gồm những giá trị nào?
2. Target là giá trị nào?
3. Nếu cutoff train là index 80 (đánh số từ 1), hàng này có được dùng train không?

### Bài 3 — Số hàng huấn luyện

Chuỗi có \(N=1.000\) quan sát, cửa sổ \(L=20\), horizon \(h=30\). Có tối đa bao nhiêu hàng direct hợp lệ trước khi chia train/test?

### Bài 4 — Chọn chiến lược

Bạn có 18 tháng dữ liệu theo ngày và cần dự báo 90 ngày. Hãy nêu ưu/nhược điểm của direct và recursive trong bối cảnh này, đồng thời đề xuất cách benchmark.

### Bài 5 — Biến ngoại sinh

Mô hình dùng nhiệt độ thực tế trong tương lai để dự báo nhu cầu. Khi backtest, metric rất tốt. Vì sao kết quả có thể không triển khai được? Đề xuất hai cách xử lý.

### Bài 6 — Đọc bảng lỗi

| Horizon | Direct MAE | Recursive MAE |
|---:|---:|---:|
| 1 | 4,2 | 4,0 |
| 7 | 5,1 | 6,8 |
| 14 | 6,0 | 9,5 |
| 28 | 8,2 | 15,0 |

Chiến lược nào có lợi thế ở horizon xa? Có thể kết luận direct luôn tốt hơn không? Cần kiểm tra thêm điều gì?

### Gợi ý tự đối chiếu

1. Đây là recursive. Từ bước sau bước đầu, feature chứa các giá trị dự báo thay cho quan sát thật. Sai số ở bước trước có thể làm thay đổi đầu vào và ảnh hưởng bước tiếp theo.
2. Feature là \([y_{30},y_{29},\ldots,y_{21}]\); target là \(y_{35}\). Nếu target phải nằm trước cutoff index 80, hàng này được dùng train.
3. Công thức \(N-L-h+1=1.000-20-30+1=951\) hàng.
4. Direct có thể học quan hệ riêng theo horizon nhưng 90 mô hình (nếu mỗi ngày một mô hình) và dữ liệu chỉ 18 tháng có thể khiến horizon xa thiếu mẫu. Recursive tiết kiệm mô hình nhưng có thể lan truyền sai số. Thử direct ở các horizon cần thiết, recursive và có thể multi-output; dùng rolling-origin cùng origins, 90-step horizon và metric theo bước.
5. Nhiệt độ thực tế tương lai không có sẵn tại forecast origin nên backtest bị leakage. Có thể dự báo nhiệt độ riêng rồi dùng forecast đó, hoặc dùng các kịch bản thời tiết/feature lịch đã biết trước.
6. Direct có lợi thế MAE ở horizon 7, 14 và 28; recursive nhỉnh hơn ở horizon 1. Không thể kết luận direct luôn tốt hơn: cần thêm nhiều origins, khoảng bất định, các segment, chi phí huấn luyện/vận hành, và xác nhận trên test độc lập.

## 21. Checklist trước khi chọn direct hay recursive

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Forecast use case | Cần dự báo một bước, toàn vector hay một số horizon cụ thể? |
| Horizon | Horizon tối đa và tần suất cập nhật là bao nhiêu? |
| Input window | Lag window có đủ thông tin và chỉ dùng dữ liệu quá khứ không? |
| Direct targets | Target của từng horizon có nằm hoàn toàn trong train không? |
| Recursive rollout | Có dùng dự báo thay actual ở các bước sau không? |
| Data volume | Có đủ mẫu cho các direct models ở horizon xa không? |
| Exogenous variables | Biến tương lai có thực sự biết tại forecast origin không? |
| Distribution shift | Đầu vào rollout có khác dữ liệu train đáng kể không? |
| Backtesting | Các chiến lược có cùng origins, cutoff và horizon không? |
| Metrics | Có báo MAE/RMSE riêng theo từng horizon không? |
| Trajectory | Đường forecast có hợp lý và tuân thủ ràng buộc miền không? |
| Uncertainty | Có đánh giá interval coverage và width theo horizon không? |
| Operations | Chi phí huấn luyện, lưu mô hình và latency có đáp ứng không? |
| Reproducibility | Có lưu window, horizon, split, seed và phiên bản dữ liệu không? |

**Ghi nhớ:** Direct học một mô hình cho từng horizon nên tránh việc dùng dự báo trước làm đầu vào, nhưng cần nhiều mô hình và có ít hàng huấn luyện hơn ở horizon xa. Recursive dùng một mô hình một bước rồi lặp lại, tiết kiệm mô hình nhưng có thể chịu distribution shift và lan truyền sai số. Multi-output và hybrid là các lựa chọn bổ sung. Hãy so sánh trên cùng forecast origins bằng rolling-origin backtesting, đánh giá riêng từng horizon và chỉ chọn chiến lược sau khi cân nhắc chất lượng, độ ổn định và chi phí vận hành.
