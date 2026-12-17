# Phát hiện bất thường bằng dự báo, tái tạo và biểu diễn chuỗi

Phát hiện bất thường trong chuỗi thời gian (time-series anomaly detection) nhằm xác định những thời điểm hoặc khoảng thời gian có hành vi khác đáng kể so với quy luật đã học. Ví dụ gồm nhiệt độ máy tăng bất thường, lưu lượng mạng đột biến, nhu cầu điện lệch khỏi chu kỳ ngày, giao dịch có mẫu hiếm hoặc cảm biến mất quan hệ đồng biến với các cảm biến khác.

Trong thực tế, bất thường thường hiếm, nhãn không đầy đủ và hành vi bình thường thay đổi theo thời gian. Vì vậy, hệ thống không chỉ cần một mô hình tốt mà còn cần cách tạo điểm bất thường (anomaly score), hiệu chỉnh ngưỡng, đánh giá theo thời gian và xử lý cảnh báo phù hợp.

Bài học tập trung vào ba họ phương pháp học sâu:

- **Dự báo (forecasting):** học dự đoán tương lai từ quá khứ; sai số dự báo lớn là dấu hiệu có thể bất thường.
- **Tái tạo (reconstruction):** học tái tạo cửa sổ dữ liệu; lỗi tái tạo lớn cho thấy mẫu khác với dữ liệu mô hình đã học.
- **Biểu diễn (representation learning):** học embedding cho cửa sổ/đoạn chuỗi; biểu diễn xa vùng dữ liệu bình thường có thể được xem là bất thường.

Ba cách tiếp cận có giả định và điểm yếu khác nhau. Chúng có thể dùng độc lập hoặc kết hợp, nhưng mọi score cần được hiệu chỉnh trên dữ liệu phù hợp trước khi tạo quyết định.

Bài học thuộc chương **Chuỗi thời gian** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Điểm bất thường cao chỉ có nghĩa là mẫu không phù hợp với mô hình hoặc phân phối tham chiếu. Nó không tự chứng minh lỗi hệ thống, gian lận hay nguyên nhân sự cố. Cần kết hợp ngữ cảnh nghiệp vụ, chất lượng cảm biến và quy trình xác minh.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt point, contextual và collective anomalies trong chuỗi thời gian.
2. Xác định đơn vị phát hiện: điểm, cửa sổ, chuỗi đa biến hay sự kiện.
3. Xây dựng anomaly score từ forecast residual và prediction interval.
4. Huấn luyện sequence autoencoder và tính reconstruction error.
5. Giải thích giới hạn của autoencoder và variational autoencoder khi dữ liệu có nhiễm bất thường.
6. Học embedding chuỗi và phát hiện điểm xa phân phối bình thường.
7. Kết hợp score theo biến, theo thời gian và theo nhiều phương pháp.
8. Hiệu chỉnh threshold để kiểm soát false alarm và độ trễ phát hiện.
9. Thiết kế temporal split để tránh leakage giữa các cửa sổ chồng lấn.
10. Đánh giá bằng precision, recall, F1, PR-AUC và event-based metrics.
11. Viết ví dụ PyTorch cho forecasting, reconstruction và embedding-based detection.
12. Theo dõi concept drift, cập nhật baseline và quản lý cảnh báo trong vận hành.

## 2. Bất thường trong chuỗi thời gian là gì?

Chuỗi thời gian là các quan sát có thứ tự theo thời điểm:

\[
X=(x_1,x_2,\ldots,x_T),\qquad x_t\in\mathbb R^F,
\]

trong đó T là số thời điểm và F là số biến. Với chuỗi đơn biến, F=1; với chuỗi đa biến, mỗi thời điểm có vector đo.

Một quan sát được xem là bất thường khi nó khác đáng kể so với hành vi kỳ vọng trong ngữ cảnh liên quan. Ngữ cảnh có thể bao gồm:

- Giá trị gần đây;
- Mùa vụ theo giờ/ngày/tuần;
- Xu hướng dài hạn;
- Các biến khác tại cùng thời điểm;
- Trạng thái vận hành hoặc lịch sản xuất;
- Sự kiện bên ngoài như ngày nghỉ hoặc thay đổi chính sách.

### 2.1. Point anomaly

Một điểm riêng lẻ lệch mạnh so với phần còn lại, ví dụ nhiệt độ cảm biến tăng đột ngột trong một phút. Điểm bất thường có thể được phát hiện bằng residual hoặc score tại thời điểm đó.

### 2.2. Contextual anomaly

Giá trị chỉ bất thường trong một ngữ cảnh. Ví dụ nhiệt độ 30°C có thể bình thường vào buổi trưa mùa hè nhưng bất thường trong một kho lạnh; tải CPU 80% có thể bình thường lúc batch job chạy nhưng bất thường vào ban đêm.

Do đó, ngưỡng cố định toàn cục thường không đủ. Mô hình cần học điều kiện theo thời gian, seasonality, metadata hoặc trạng thái.

### 2.3. Collective anomaly

Một đoạn gồm nhiều điểm có mẫu bất thường dù từng điểm riêng lẻ không quá khác thường. Ví dụ chuỗi dao động nhỏ nhưng liên tục trong thời gian dài, nhịp rung máy thay đổi, hoặc nhiều request nhỏ tạo thành một đợt tăng tải bất thường.

Collective anomaly cần cửa sổ hoặc mô hình hóa phụ thuộc theo chuỗi, không chỉ threshold từng điểm độc lập.

### 2.4. Bất thường đơn biến và đa biến

- **Univariate anomaly:** một biến lệch khỏi quy luật của chính nó.
- **Multivariate anomaly:** một hoặc nhiều biến bất thường xét trong quan hệ chung.

Một trường hợp quan trọng là mỗi biến đều nằm trong range bình thường nhưng tương quan giữa chúng bị phá vỡ. Ví dụ áp suất và lưu lượng vốn tăng/giảm cùng nhau, nhưng một ngày hai biến lệch quan hệ dù từng giá trị vẫn hợp lệ. Cần mô hình đa biến hoặc score nhạy với cấu trúc tương quan.

## 3. Định nghĩa bài toán và đơn vị dự đoán

Trước khi chọn kiến trúc, xác định đầu ra hệ thống cần:

| Đơn vị | Đầu ra | Ví dụ |
|---|---|---|
| Point-level | Score cho mỗi thời điểm | Cảnh báo sensor tại phút t |
| Window-level | Score cho một cửa sổ | Phân loại một đoạn rung máy |
| Event-level | Khoảng bắt đầu/kết thúc sự kiện | Một lần quá nhiệt kéo dài |
| Series-level | Score cho toàn chuỗi | Chấm điểm một phiên vận hành |
| Feature-level | Score theo biến | Biết cảm biến nào đóng góp nhiều |

Forecasting thường tạo score ở các điểm tương lai được dự đoán. Autoencoder có thể tạo score cho mỗi điểm trong cửa sổ hoặc một score tổng hợp cho cả cửa sổ. Representation model thường tạo embedding/score cho cửa sổ, sau đó cần ánh xạ về timeline nếu ứng dụng yêu cầu point-level alert.

Không so sánh trực tiếp các phương pháp nếu chúng trả score ở đơn vị khác nhau mà chưa định nghĩa quy tắc ánh xạ.

## 4. Pipeline phát hiện bất thường tổng quát

Một hệ thống thường gồm các bước:

1. Xác định timestamp, tần suất, biến đo và chất lượng dữ liệu.
2. Xử lý missing values, duplicate timestamps và dữ liệu lỗi.
3. Tách train/validation/test theo thời gian hoặc nhóm thiết bị.
4. Fit scaler và các thống kê chỉ trên train.
5. Tạo windows theo lookback và forecast horizon.
6. Huấn luyện mô hình chủ yếu trên dữ liệu bình thường hoặc dữ liệu có kiểm soát contamination.
7. Tính anomaly score trên validation/calibration data.
8. Chọn threshold theo mục tiêu false alarm, precision/recall hoặc chi phí.
9. Đánh giá trên test tương lai chưa dùng để tune.
10. Triển khai score, threshold, smoothing, alert grouping và logging.
11. Theo dõi drift và xác minh cảnh báo.

### 4.1. Dữ liệu huấn luyện có nhãn hay không?

Có ba tình huống phổ biến:

- **Normal-only training:** phần lớn train được xác nhận là bình thường; phù hợp one-class/anomaly detection.
- **Unlabeled training:** dữ liệu có thể lẫn bất thường nhưng không có nhãn; cần robust training hoặc contamination-aware strategy.
- **Labeled training:** có nhãn bình thường/bất thường; có thể huấn luyện supervised hoặc semi-supervised, nhưng vẫn phải xử lý class imbalance và temporal leakage.

Không mặc định dữ liệu train không nhãn là hoàn toàn bình thường. Nếu anomalies chiếm tỷ lệ đáng kể, mô hình có thể học chúng như một phần của phân phối bình thường.

## 5. Cách 1 — Phát hiện bằng sai số dự báo

### 5.1. Ý tưởng

Mô hình nhận một cửa sổ quá khứ và dự đoán giá trị tương lai:

\[
\hat x_t=f_\theta(x_{t-L},\ldots,x_{t-1}),
\]

trong đó L là lookback length. Khi giá trị thực \(x_t\) xuất hiện, tính residual:

\[
r_t=x_t-\hat x_t.
\]

Nếu mô hình dự báo tốt hành vi bình thường, sai số lớn có thể báo hiệu bất thường.

Một anomaly score cơ bản:

\[
s_t=|x_t-\hat x_t|.
\]

Với F biến:

\[
s_t=\frac1F\sum_{j=1}^{F}|x_{t,j}-\hat x_{t,j}|.
\]

Có thể dùng MAE, MSE, Huber hoặc score đã chuẩn hóa theo độ biến thiên dự báo.

### 5.2. Vì sao forecasting hữu ích?

Forecasting buộc mô hình học động lực theo thời gian: xu hướng, mùa vụ, độ trễ, tương tác biến và trạng thái. Một sự kiện đột ngột có thể làm residual tăng dù giá trị nằm trong range lịch sử.

Phương pháp đặc biệt hữu ích khi:

- Tương lai có thể dự đoán từ lịch sử;
- Bất thường tạo ra thay đổi so với expected dynamics;
- Có đủ dữ liệu bình thường theo mùa vụ;
- Ứng dụng cần cảnh báo ngay sau khi điểm mới xuất hiện.

### 5.3. Sai số có dấu và không dấu

Residual có dấu cho biết lệch theo hướng nào:

\[
r_t=x_t-\hat x_t.
\]

- \(r_t>0\): thực tế cao hơn dự báo;
- \(r_t<0\): thực tế thấp hơn dự báo.

Score tuyệt đối phát hiện cả hai hướng, nhưng mất thông tin hướng. Trong một số ứng dụng, tăng áp suất nguy hiểm còn giảm áp suất lại không nguy hiểm; khi đó dùng upper/lower thresholds hoặc score có điều kiện.

### 5.4. Multi-step forecasting

Mô hình có thể dự đoán H bước:

\[
\hat X_{t+1:t+H}=f_\theta(X_{t-L+1:t}).
\]

Có thể tạo score cho từng horizon hoặc tổng hợp:

\[
s_t=\frac1H\sum_{h=1}^{H}
\ell(x_{t+h},\hat x_{t+h}).
\]

Horizon xa thường khó dự báo hơn. Không cộng residual các horizon mà không chuẩn hóa độ khó/variance theo horizon. Nếu chỉ dùng forecast một bước, score phản ứng nhanh nhưng có thể nhạy với noise; nhiều bước có thể phát hiện collective patterns nhưng tăng độ trễ.

## 6. Chuẩn hóa forecast residual

Residual giữa các biến có đơn vị và phương sai khác nhau. Nếu cộng trực tiếp, biến có scale lớn sẽ chi phối.

### 6.1. Scale theo độ lệch chuẩn residual

Trên validation/calibration bình thường, ước lượng:

\[
\sigma_j=\operatorname{Std}(r_{\cdot,j}).
\]

Score chuẩn hóa:

\[
s_t=\frac1F\sum_j
\frac{|r_{t,j}|}{\sigma_j+\epsilon}.
\]

Có thể dùng robust scale từ MAD để giảm ảnh hưởng của outlier:

\[
MAD_j=\operatorname{median}
\left(|r_{t,j}-\operatorname{median}(r_{\cdot,j})|\right).
\]

Robust standard deviation xấp xỉ \(1.4826\,MAD\) nếu phân phối gần Gaussian.

### 6.2. Covariance-aware score

Với residual vector \(r_t\), nếu các biến có tương quan, dùng Mahalanobis distance:

\[
s_t=
\sqrt{(r_t-\mu_r)^\top
\Sigma_r^{-1}(r_t-\mu_r)}.
\]

Cần regularize covariance khi F lớn hoặc số mẫu calibration ít:

\[
\Sigma_\lambda=\Sigma+\lambda I.
\]

Ưu điểm là tính đến quan hệ giữa residual các biến. Hạn chế là covariance ước lượng kém có thể làm score bất ổn; cần kiểm tra conditioning và chọn regularization trên validation.

### 6.3. Heteroscedastic forecast

Một mô hình có thể dự đoán cả mean và variance:

\[
(\mu_t,\sigma_t^2)=f_\theta(X_{t-L:t-1}).
\]

Nếu giả định Gaussian, negative log-likelihood (bỏ hằng số) là:

\[
\ell_t=
\frac12\left[
\log \sigma_t^2+
\frac{(x_t-\mu_t)^2}{\sigma_t^2}
\right].
\]

Residual lớn trong vùng vốn khó dự báo sẽ được đánh giá khác residual lớn ở vùng dự báo chính xác. Tuy nhiên, mô hình có thể học variance quá lớn để giảm penalty; cần regularization, kiểm tra calibration và giới hạn variance hợp lý.

### 6.4. Prediction interval

Thay vì chỉ dự báo một giá trị, mô hình dự đoán khoảng dự báo:

\[
[\ell_t,u_t].
\]

Một điểm có thể bị đánh dấu khi \(x_t<\ell_t\) hoặc \(x_t>u_t\). Quantile regression dự đoán các quantiles như 0,05 và 0,95. Khoảng cần được calibration trên dữ liệu đại diện; coverage danh nghĩa không bảo đảm khi chuỗi có drift hoặc phụ thuộc thời gian.

## 7. Chọn forecasting model

| Mô hình | Đặc điểm | Phù hợp khi | Giới hạn |
|---|---|---|---|
| Seasonal naive/linear | Baseline đơn giản | Cần đối chứng dễ giải thích | Không học quan hệ phức tạp |
| GRU/LSTM | Mô hình hóa phụ thuộc tuần tự | Chuỗi vừa, dữ liệu theo cửa sổ | Khó song song hóa, phụ thuộc độ dài |
| TCN/1D CNN | Receptive field theo dilation | Pattern cục bộ và dài hạn có cấu trúc | Cần thiết kế receptive field |
| Transformer | Attention trên lịch sử | Nhiều biến và phụ thuộc xa | Compute, data và masking phức tạp |
| N-BEATS/MLP-based | Khối dự báo chuyên biệt | Baseline forecasting mạnh | Không phải lúc nào cũng có representation đa biến |

Một detector deep learning nên được so sánh với baseline đơn giản như seasonal naive, moving average hoặc forecast tuyến tính. Nếu baseline đã đạt chất lượng tương đương, mô hình phức tạp có thể không đáng chi phí.

## 8. Ví dụ PyTorch — GRU dự báo bước kế tiếp

Ví dụ minh họa dùng cửa sổ đầu vào có shape \((B,L,F)\) và dự đoán vector ở bước tiếp theo \((B,F)\). Dữ liệu đầu vào nên được scale bằng thống kê fit trên train.

~~~python
import torch
import torch.nn as nn

class GRUForecaster(nn.Module):
    def __init__(self, n_features, hidden_size=128, num_layers=2):
        super().__init__()
        self.gru = nn.GRU(
            input_size=n_features,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=0.1 if num_layers > 1 else 0.0,
        )
        self.head = nn.Linear(hidden_size, n_features)

    def forward(self, x):
        # x: (batch, lookback, features)
        states, _ = self.gru(x)
        return self.head(states[:, -1, :])


model = GRUForecaster(n_features=5)
x = torch.randn(32, 48, 5)
prediction = model(x)
print(prediction.shape)  # (32, 5)
~~~

### 8.1. Tạo supervised windows

Với dữ liệu đã scale có shape \((T,F)\), cửa sổ đầu vào là L điểm và target là điểm kế tiếp:

~~~python
def make_next_step_windows(values, lookback):
    xs, ys = [], []
    for end in range(lookback, len(values)):
        xs.append(values[end - lookback:end])
        ys.append(values[end])
    return torch.tensor(xs, dtype=torch.float32), torch.tensor(
        ys, dtype=torch.float32
    )

# values_train chỉ chứa phần train theo thời gian.
X_train, y_train = make_next_step_windows(values_train, lookback=48)
~~~

Chỉ tạo window sau khi xác định temporal split. Không tạo toàn bộ windows rồi random split vì các cửa sổ chồng lấn có thể đưa gần như cùng dữ liệu vào train và test.

### 8.2. Huấn luyện forecaster

~~~python
from torch.utils.data import TensorDataset, DataLoader

train_loader = DataLoader(
    TensorDataset(X_train, y_train),
    batch_size=128,
    shuffle=True,
)

optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
criterion = nn.SmoothL1Loss()

for epoch in range(20):
    model.train()
    total_loss = 0.0

    for xb, yb in train_loader:
        optimizer.zero_grad(set_to_none=True)
        pred = model(xb)
        loss = criterion(pred, yb)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        total_loss += loss.item() * xb.size(0)

    mean_loss = total_loss / len(train_loader.dataset)
    print(epoch, mean_loss)
~~~

Trong hệ thống thực, chọn checkpoint bằng validation forecasting loss trên giai đoạn sau train. Nếu train chứa anomalies, chúng có thể làm mô hình học dự báo cả hành vi bất thường; cân nhắc lọc/giảm trọng số các đoạn đã biết bất thường hoặc dùng loss robust.

## 9. Tạo anomaly score từ forecast

Sau khi huấn luyện, chạy mô hình trên các cửa sổ theo đúng chế độ inference và tính residual giữa giá trị thực với dự báo. Ví dụ sau dùng MAE theo feature:

~~~python
import numpy as np

@torch.no_grad()
def forecast_residual_scores(model, X, y, batch_size=256):
    model.eval()
    predictions = []
    device = next(model.parameters()).device

    for start in range(0, len(X), batch_size):
        xb = X[start:start + batch_size].to(device)
        predictions.append(model(xb).cpu())

    pred = torch.cat(predictions, dim=0)
    residual = y.cpu() - pred

    feature_scores = residual.abs()
    point_scores = feature_scores.mean(dim=-1)

    return (
        point_scores.numpy(),
        feature_scores.numpy(),
        residual.numpy(),
    )
~~~

Nếu X/y đã scale bằng StandardScaler, residual nằm trong scale chuẩn hóa. Có thể chuẩn hóa tiếp theo residual dispersion của validation normal data hoặc dùng per-feature threshold. Không fit residual scaler trên test.

### 9.1. Score theo từng biến

Giữ feature_scores thay vì chỉ lấy mean. Khi một biến có score cao, hệ thống có thể chỉ ra cảm biến đóng góp vào cảnh báo. Tuy nhiên, feature attribution dựa residual chỉ cho biết biến nào dự báo sai; nó chưa xác định nguyên nhân gốc.

### 9.2. Score theo cửa sổ

Nếu forecast horizon nhiều bước, có thể tính residual cho từng horizon rồi tổng hợp bằng mean, max hoặc weighted score. Max nhạy với spike đơn lẻ; mean ổn định hơn nhưng có thể pha loãng sự kiện ngắn. Chọn theo semantics cảnh báo.

## 10. Cách 2 — Phát hiện bằng sai số tái tạo

### 10.1. Ý tưởng autoencoder

Autoencoder gồm encoder và decoder:

\[
z=E_\theta(X),\qquad
\hat X=D_\phi(z).
\]

Encoder nén cửa sổ chuỗi thành latent representation z; decoder tái tạo chuỗi. Mô hình được huấn luyện để giảm reconstruction loss trên dữ liệu tham chiếu:

\[
\mathcal L_{\mathrm{rec}}=
\frac1{LF}\sum_{t=1}^{L}\sum_{j=1}^{F}
(x_{t,j}-\hat x_{t,j})^2.
\]

Khi cửa sổ bất thường khác với mẫu đã học, lỗi tái tạo có thể tăng.

### 10.2. Sequence autoencoder

Encoder có thể là:

- GRU/LSTM đọc cửa sổ;
- 1D CNN/TCN;
- Transformer encoder;
- Convolutional encoder trên ma trận time-feature.

Decoder có thể tái tạo toàn bộ cửa sổ hoặc dự đoán từng bước. Nếu decoder chỉ tái tạo từ latent cuối, cần bảo đảm latent đủ thông tin nhưng không quá lớn đến mức sao chép input dễ dàng.

### 10.3. Reconstruction score

Một score đơn giản cho cửa sổ:

\[
s_{\mathrm{rec}}(X)=
\frac1{LF}\sum_{t,j}
|x_{t,j}-\hat x_{t,j}|.
\]

MSE nhấn mạnh sai số lớn; MAE bền hơn với outlier. Có thể dùng Huber hoặc score theo feature được chuẩn hóa. Nếu anomaly chỉ xảy ra trong một đoạn ngắn, mean toàn cửa sổ có thể làm score nhỏ; max hoặc top-k mean có thể nhạy hơn.

### 10.4. Autoencoder không tự động chỉ học normal

Nếu train data có anomaly, autoencoder có thể học tái tạo cả anomaly. Nếu latent quá lớn hoặc decoder quá mạnh, nó có thể tái tạo tốt cả dữ liệu chưa từng gặp. Vì vậy:

- Ưu tiên train trên normal windows được xác minh nếu có;
- Kiểm soát latent capacity;
- Dùng regularization/denoising hoặc robust objective khi phù hợp;
- Đánh giá score distributions của normal và anomaly trên validation;
- Không giả định reconstruction error luôn tách hai nhóm hoàn hảo.

## 11. Variational autoencoder và likelihood

VAE học latent distribution:

\[
q_\phi(z\mid X),\qquad p_\theta(X\mid z),
\]

và prior \(p(z)\), thường là Gaussian chuẩn. Objective ELBO:

\[
\mathcal L_{\mathrm{ELBO}}
=
\mathbb E_{q_\phi(z\mid X)}
[\log p_\theta(X\mid z)]
-
D_{\mathrm{KL}}(q_\phi(z\mid X)\|p(z)).
\]

Có thể dùng negative ELBO hoặc reconstruction negative log-likelihood làm anomaly score.

Tuy nhiên, likelihood thấp không luôn tương đương anomaly theo nghĩa nghiệp vụ. Một số deep generative models có thể gán likelihood cao cho dữ liệu khác phân phối hoặc score bị chi phối bởi đặc trưng nền. Cần đánh giá likelihood/reconstruction score trên các loại anomaly mục tiêu, không dùng nó như thước đo bất thường tuyệt đối.

## 12. Ví dụ PyTorch — Window autoencoder

Ví dụ dùng MLP autoencoder cho cửa sổ có chiều dài cố định. Nó làm rõ quy trình reconstruction; với chuỗi phức tạp hơn, có thể thay encoder/decoder bằng GRU, TCN hoặc Transformer.

~~~python
import torch
import torch.nn as nn

class WindowAutoencoder(nn.Module):
    def __init__(self, window_size, n_features, latent_dim=32):
        super().__init__()
        input_dim = window_size * n_features
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, 256),
            nn.ReLU(),
            nn.Linear(256, latent_dim),
        )
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, 256),
            nn.ReLU(),
            nn.Linear(256, input_dim),
        )
        self.window_size = window_size
        self.n_features = n_features

    def forward(self, x):
        # x: (B, L, F)
        batch_size = x.size(0)
        flat = x.reshape(batch_size, -1)
        z = self.encoder(flat)
        reconstruction = self.decoder(z)
        return reconstruction.reshape(
            batch_size,
            self.window_size,
            self.n_features,
        ), z


window_size = 48
n_features = 5
autoencoder = WindowAutoencoder(window_size, n_features)
sample = torch.randn(16, window_size, n_features)
reconstruction, embedding = autoencoder(sample)
print(reconstruction.shape, embedding.shape)
~~~

### 12.1. Huấn luyện autoencoder

~~~python
from torch.utils.data import DataLoader, TensorDataset

normal_loader = DataLoader(
    TensorDataset(X_normal_windows),
    batch_size=128,
    shuffle=True,
)

optimizer = torch.optim.AdamW(autoencoder.parameters(), lr=1e-3)
criterion = nn.MSELoss()

for epoch in range(30):
    autoencoder.train()
    total_loss = 0.0

    for (xb,) in normal_loader:
        optimizer.zero_grad(set_to_none=True)
        reconstructed, z = autoencoder(xb)
        loss = criterion(reconstructed, xb)
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * xb.size(0)

    print(epoch, total_loss / len(normal_loader.dataset))
~~~

Tên X_normal_windows nhấn mạnh giả định train window chủ yếu bình thường. Nếu chỉ có dữ liệu không nhãn, phải đánh giá contamination và dùng robust training/selection phù hợp. Không đưa validation/test anomalies vào quá trình fit scaler hoặc huấn luyện encoder.

### 12.2. Reconstruction scores

~~~python
@torch.no_grad()
def reconstruction_scores(model, windows, batch_size=256):
    model.eval()
    scores = []
    feature_scores = []
    device = next(model.parameters()).device

    for start in range(0, len(windows), batch_size):
        xb = windows[start:start + batch_size].to(device)
        reconstructed, _ = model(xb)

        error = (xb - reconstructed).abs()
        feature_scores.append(error.mean(dim=1))
        scores.append(error.mean(dim=(1, 2)))

    return (
        torch.cat(scores).cpu().numpy(),
        torch.cat(feature_scores).cpu().numpy(),
    )
~~~

Score đầu tiên là mean absolute error toàn cửa sổ; feature score là MAE theo biến sau khi trung bình theo thời gian. Nếu muốn phát hiện spike ngắn, tính thêm top-k timestep error hoặc max window error. Khi so sánh với forecast scores, cần calibration riêng vì scale và phân phối score khác nhau.

## 13. Score ở mức điểm từ reconstruction

Autoencoder thường tái tạo toàn cửa sổ. Để tạo point-level score, giữ reconstruction error theo từng timestep:

\[
e_{t,j}=|x_{t,j}-\hat x_{t,j}|.
\]

Có thể tổng hợp theo biến:

\[
s_t=\frac1F\sum_j w_j e_{t,j},
\]

hoặc dùng max/top-k feature score. Nếu một thời điểm xuất hiện trong nhiều cửa sổ overlap, mỗi cửa sổ tạo một dự đoán cho cùng timestamp. Cần gộp các dự đoán theo một quy tắc nhất quán, chẳng hạn mean, median hoặc ưu tiên dự đoán khi điểm nằm gần tâm cửa sổ.

Không dùng score của các vị trí padding trong cửa sổ cuối. Với missing values, dùng mask trong reconstruction loss và tính score chỉ trên quan sát hợp lệ.

## 14. Cách 3 — Phát hiện bằng learned representations

### 14.1. Ý tưởng

Representation model ánh xạ một cửa sổ chuỗi thành vector:

\[
z_i=f_\theta(X_i)\in\mathbb R^D.
\]

Nếu mô hình học biểu diễn sao cho các mẫu bình thường gần nhau và các pattern khác biệt nằm xa vùng tham chiếu, có thể dùng khoảng cách hoặc mật độ trong latent space làm anomaly score.

Một số chiến lược:

- Denoising/self-supervised encoder;
- Contrastive learning trên hai augmentation của cùng một đoạn;
- Forecasting encoder dùng hidden state làm embedding;
- Autoencoder latent representation;
- One-class representation learning;
- Masked time-series modeling.

### 14.2. Nearest-neighbor score

Với embedding z và tập tham chiếu bình thường \(\mathcal Z_{\mathrm{normal}}\):

\[
s_{\mathrm{kNN}}(z)=
\frac1k\sum_{j\in\mathcal N_k(z)}
\|z-z_j\|_2.
\]

Nếu embedding nằm xa các điểm bình thường, score cao. Có thể dùng khoảng cách đến nearest neighbor, mean k-neighbor distance hoặc local density.

Cần chuẩn hóa embedding/feature theo cách phù hợp và chọn k trên validation. Tập tham chiếu quá lớn làm inference chậm; có thể dùng approximate nearest neighbors hoặc memory bank được chọn mẫu.

### 14.3. Density-based score

Một mô hình density ước lượng \(p(z)\) và dùng:

\[
s(z)=-\log p(z).
\]

Các lựa chọn gồm Gaussian/Mahalanobis, Gaussian mixture, normalizing flow hoặc kernel density. Density trong không gian embedding có thể khó ước lượng khi D lớn; dimensionality reduction và calibration cần được kiểm tra.

### 14.4. One-class objectives

One-class method cố gắng gom normal embeddings quanh một tâm hoặc vùng compact. Deep SVDD là một ví dụ: tối ưu khoảng cách embedding đến center c, có regularization để tránh collapse/trivial solution.

Không nên chỉ tối ưu để mọi embedding về một vector mà không có ràng buộc; mô hình có thể collapse và mất thông tin phân biệt. Cần thiết kế architecture/objective và kiểm tra representation variance.

## 15. Contrastive và self-supervised time-series representation

Contrastive learning tạo hai view từ cùng một chuỗi bằng augmentation và kéo embedding của chúng gần nhau, trong khi đẩy các mẫu khác ra xa theo objective.

Ví dụ augmentation:

- Jitter/noise nhỏ;
- Scaling biên độ;
- Cropping hoặc window slicing;
- Time masking;
- Frequency masking trên representation phổ;
- Permutation/warping có kiểm soát.

Không phải augmentation nào cũng bảo toàn semantics. Nếu thứ tự thời gian là tín hiệu quan trọng, permutation có thể biến một chuỗi bình thường thành bất thường về mặt ý nghĩa. Nếu amplitude chứa thông tin lỗi, scaling quá mạnh có thể khiến model bỏ qua chính tín hiệu đó.

Một pipeline self-supervised có thể:

1. Tạo positive pairs từ hai view của cùng đoạn;
2. Tạo negative pairs từ đoạn khác hoặc dùng objective không cần negative;
3. Huấn luyện encoder;
4. Tạo embeddings cho normal reference set;
5. Dùng kNN/density/one-class score;
6. Calibration threshold trên validation.

Representation tốt cho classification không nhất thiết tốt cho anomaly detection. Đánh giá theo loại anomaly, không chỉ downstream accuracy trên nhãn phổ biến.

### 15.1. Ví dụ kNN trên embedding bình thường

Giả sử encoder đã tạo embedding cho các cửa sổ train bình thường và các cửa sổ cần chấm điểm. Fit nearest-neighbor index chỉ trên embedding train; validation/test được truy vấn độc lập nên không tự khớp với chính nó.

~~~python
from sklearn.neighbors import NearestNeighbors

# normal_train_embeddings: (N_train, D)
# query_embeddings: (N_query, D)
neighbors = NearestNeighbors(
    n_neighbors=5,
    metric="euclidean",
)
neighbors.fit(normal_train_embeddings)

distances, indices = neighbors.kneighbors(query_embeddings)
embedding_anomaly_scores = distances.mean(axis=1)
~~~

Khoảng cách Euclidean chỉ phù hợp nếu geometry/scale của embedding có ý nghĩa. Có thể chuẩn hóa embedding, dùng cosine distance hoặc approximate nearest neighbors tùy dữ liệu. Nếu score chính là khoảng cách đến tập train normal, cần theo dõi kích thước memory bank và tránh đưa các anomaly chưa xác minh vào reference set.

## 16. Phát hiện bất thường đa biến

Với F biến, score có thể giữ vector residual/error:

\[
\mathbf s_t=(s_{t,1},\ldots,s_{t,F}).
\]

Các cách tổng hợp:

- Mean: phù hợp khi nhiều biến đóng góp tương đương;
- Max: nhạy với một biến bất thường mạnh;
- Weighted sum: dùng mức quan trọng nghiệp vụ;
- Mahalanobis: xét tương quan;
- Learned aggregator: học quan hệ score với nhãn validation.

### 16.1. Correlation anomaly

Nếu từng biến vẫn trong range bình thường nhưng quan hệ giữa biến thay đổi, univariate threshold có thể bỏ sót. Forecasting đa biến hoặc covariance score có thể phát hiện.

Ví dụ: hai cảm biến áp suất và lưu lượng thường có quan hệ tuyến tính. Khi van bị lỗi, áp suất vẫn trong range nhưng lưu lượng thấp bất thường so với áp suất. Residual đa biến có thể lớn dù từng biến đơn lẻ không vượt ngưỡng.

### 16.2. Missingness cũng có thể là tín hiệu

Cảm biến ngừng gửi dữ liệu, timestamp bị trễ hoặc giá trị lặp có thể là bất thường vận hành. Không tự nội suy mọi missing values rồi bỏ mất dấu hiệu này. Có thể tạo thêm feature:

- Missing indicator;
- Time since last observation;
- Sampling interval;
- Duplicate/stale-value indicator.

## 17. Từ window score sang point/event score

Forecasting, autoencoder và representation model có thể trả score theo các đơn vị khác nhau. Để tạo point-level timeline:

- Gán score forecast vào timestamp được dự báo;
- Với reconstruction window, gán lỗi theo từng vị trí trong window;
- Với embedding window, gán score cho tâm cửa sổ hoặc toàn interval;
- Nếu cửa sổ overlap, gộp các score cho cùng timestamp.

### 17.1. Aggregation trên overlap

Giả sử timestamp t xuất hiện trong nhiều cửa sổ, nhận các score \(s_t^{(1)},\ldots,s_t^{(m)}\). Có thể dùng:

\[
s_t=\operatorname{median}_i s_t^{(i)}
\]

để giảm ảnh hưởng một cửa sổ không ổn định; mean giữ thông tin liên tục; max nhạy với bất thường cục bộ nhưng dễ false alarm. Chọn quy tắc theo chi phí bỏ sót và báo động giả.

### 17.2. Event grouping

Một alert event có thể gồm nhiều điểm liên tiếp vượt threshold. Dùng gap tolerance để nối các đoạn gần nhau và minimum duration để loại spike không quan trọng. Lưu start/end, peak score, duration, contributing features và model version.

## 18. Kết hợp forecasting, reconstruction và representation

Ba phương pháp có thể bổ sung:

- Forecasting nhạy với sai khác so với dynamics dự kiến;
- Reconstruction nhạy với pattern không giống cửa sổ đã học;
- Representation score nhạy với khoảng cách tới normal manifold.

Một cách kết hợp:

\[
s_{\mathrm{combined}}=
w_f\tilde s_{\mathrm{forecast}}+
w_r\tilde s_{\mathrm{reconstruction}}+
w_z\tilde s_{\mathrm{representation}}.
\]

Không cộng trực tiếp raw scores vì scale khác nhau. Có thể chuẩn hóa theo median/MAD hoặc empirical CDF trên normal calibration set:

\[
\tilde s_m=F_m(s_m),
\]

trong đó \(F_m\) là empirical CDF của score method m trên calibration data. Sau khi kết hợp, hiệu chỉnh threshold cho combined score trên validation. Chọn weights bằng validation hoặc quy tắc nghiệp vụ, không dùng test.

### 18.1. Disagreement là tín hiệu chẩn đoán

Nếu forecast score cao nhưng reconstruction score thấp, mẫu có thể hợp cấu trúc cục bộ nhưng xảy ra sai thời điểm. Nếu reconstruction cao nhưng forecast thấp, mẫu có thể bất thường về shape nhưng điểm kế tiếp vẫn dự đoán được. Sự bất đồng giữa detector có thể giúp phân loại nguyên nhân, nhưng cần kiểm chứng bằng dữ liệu và domain knowledge.

## 19. Chọn threshold và kiểm soát false alarm

Mô hình thường trả continuous score. Quyết định nhị phân cần threshold \(\tau\):

\[
\hat y_t=
\begin{cases}
1,&s_t>\tau,\\
0,&s_t\le\tau.
\end{cases}
\]

### 19.1. Quantile threshold

Nếu có calibration set bình thường đại diện, chọn quantile q:

\[
\tau=Q_q(s_{\mathrm{normal}}).
\]

Ví dụ q=0,995 tương ứng threshold gần phân vị 99,5 của score normal trong calibration set. Nó là mục tiêu false positive rate thực nghiệm trên calibration distribution, không bảo đảm cùng tỷ lệ khi data drift.

### 19.2. Median + MAD

\[
\tau=\operatorname{median}(s)+
k\cdot1.4826\,MAD(s).
\]

k lớn hơn tạo threshold cao hơn và thường giảm false alarms, nhưng có thể tăng false negatives. Phương pháp này bền hơn mean/std khi calibration có một số outlier, song vẫn phụ thuộc phân phối score.

### 19.3. Threshold theo feature hoặc regime

Một threshold toàn cục có thể không phù hợp khi biến có noise khác nhau hoặc chuỗi có nhiều chế độ vận hành. Có thể dùng threshold theo feature, giờ/ngày, machine state hoặc context. Cần đủ dữ liệu normal cho từng regime và tránh tạo nhiều threshold quá khớp.

### 19.4. Supervised threshold tuning

Nếu validation có nhãn, chọn threshold theo:

- F1 hoặc F-beta;
- Precision tối thiểu;
- Recall tối thiểu;
- Chi phí false positive/false negative;
- Số alert tối đa mỗi ngày;
- Event detection delay.

Chọn metric theo hậu quả nghiệp vụ. Trong cảnh báo an toàn, bỏ sót có thể đắt hơn false alarm; trong quy trình điều tra tốn nhân lực, precision có thể quan trọng hơn.

### 19.5. Conformal calibration

Split conformal có thể dùng normal calibration scores để tạo threshold với mức false alarm mục tiêu dưới giả định exchangeability. Chuỗi thời gian thường có autocorrelation, seasonality và drift nên giả định độc lập/trao đổi không tự động đúng. Blocked calibration, rolling windows hoặc phương pháp conformal cho time series cần được lựa chọn và mô tả rõ; không tuyên bố bảo đảm coverage nếu giả định không được đáp ứng.

## 20. Alert smoothing, hysteresis và cooldown

Threshold từng điểm có thể tạo alert bật/tắt liên tục. Một số cơ chế:

- **Hysteresis:** threshold cao để bật alert, threshold thấp hơn để tắt;
- **Minimum duration:** yêu cầu score vượt ngưỡng trong số bước liên tiếp;
- **Cooldown:** sau alert, chờ một khoảng trước khi tạo alert mới;
- **Rolling aggregation:** median/max/mean score trên cửa sổ ngắn;
- **Event merge:** gộp alert gần nhau thành một sự kiện.

Các cơ chế này giảm alert fatigue nhưng tăng detection delay. Báo rõ latency sau smoothing, không chỉ latency của raw score.

## 21. Dữ liệu, scaling và temporal leakage

### 21.1. Temporal split

Không random split từng timestep/window nếu mục tiêu là phát hiện bất thường trong tương lai. Chia theo thời gian:

- Train: giai đoạn sớm;
- Validation/calibration: giai đoạn kế tiếp;
- Test: giai đoạn mới nhất hoặc một giai đoạn tương lai chưa dùng.

Nếu nhiều thiết bị hoặc thực thể độc lập, có thể cần group split theo thiết bị để đo khả năng tổng quát hóa sang thiết bị mới. Mục tiêu deployment quyết định temporal split, group split hay kết hợp.

### 21.2. Window overlap leakage

Nếu tạo windows trước rồi random split, hai windows gần nhau có thể chia sẻ hầu hết timestamp. Khi một window vào train và window kế tiếp vào test, metric bị thổi phồng.

Hãy chia timeline/document/device trước, sau đó tạo windows riêng trong mỗi split. Đảm bảo lookback và forecast target không vượt qua ranh giới split.

### 21.3. Scaling

StandardScaler, robust scaler hoặc min-max scaler chỉ fit trên train. Với chuỗi có drift, global train statistics có thể lỗi thời; nhưng fit scaler trên toàn bộ test tương lai cũng là leakage. Có thể thiết kế rolling normalization dùng chỉ quá khứ và ghi rõ quy tắc.

### 21.4. Missing values và irregular sampling

- Không forward-fill vô hạn qua khoảng trống dài;
- Ghi missing indicators và elapsed time;
- Resample theo tần suất rõ ràng;
- Phân biệt sensor dropout với giá trị thực bằng zero;
- Dùng mask trong loss/score;
- Với sampling không đều, đưa delta-time hoặc timestamp features vào model.

## 22. Huấn luyện khi train có contamination

Anomaly detection thường không có normal-only dataset hoàn hảo. Một số lựa chọn:

- Dùng quy tắc nghiệp vụ để loại các sự kiện đã biết;
- Robust loss như Huber hoặc trimmed loss;
- Iterative filtering: train baseline, loại/giảm trọng số score cực cao rồi fit lại một cách có kiểm soát;
- Semi-supervised training với nhãn bất thường đã xác minh;
- Contrastive learning và normal memory bank được lọc;
- Giới hạn số epoch/capacity để giảm memorization.

Iterative filtering có rủi ro tự củng cố sai: một chế độ bình thường hiếm bị loại rồi mô hình ngày càng xem nó là anomaly. Luôn audit các đoạn bị loại và giữ validation theo từng regime.

## 23. Ví dụ Python — hiệu chỉnh threshold trên normal validation scores

Ví dụ này chọn threshold theo quantile và robust MAD. Calibration scores phải đến từ giai đoạn validation/calibration được xác định trước; không dùng test để chọn threshold.

~~~python
import numpy as np

def quantile_threshold(normal_scores, quantile=0.995):
    scores = np.asarray(normal_scores, dtype=float)
    scores = scores[np.isfinite(scores)]
    if scores.size == 0:
        raise ValueError("No finite calibration scores")
    return float(np.quantile(scores, quantile))


def robust_threshold(normal_scores, k=5.0, eps=1e-12):
    scores = np.asarray(normal_scores, dtype=float)
    scores = scores[np.isfinite(scores)]
    if scores.size == 0:
        raise ValueError("No finite calibration scores")

    median = np.median(scores)
    mad = np.median(np.abs(scores - median))
    robust_sigma = 1.4826 * mad

    return float(median + k * max(robust_sigma, eps))


threshold = quantile_threshold(
    validation_normal_scores,
    quantile=0.995,
)
predicted_anomaly = test_scores > threshold
~~~

Quantile threshold kiểm soát tỷ lệ vượt ngưỡng trên calibration sample. Nếu calibration chứa anomalies hoặc không đại diện cho tương lai, false alarm thực tế có thể khác đáng kể.

## 24. Đánh giá chất lượng anomaly detection

### 24.1. Confusion matrix

Với nhãn point-level:

- TP: anomaly được phát hiện;
- FP: điểm bình thường bị báo động;
- FN: anomaly bị bỏ sót;
- TN: điểm bình thường không bị báo.

Precision và recall:

\[
Precision=\frac{TP}{TP+FP},
\qquad
Recall=\frac{TP}{TP+FN}.
\]

F1:

\[
F1=2\frac{Precision\cdot Recall}{Precision+Recall}.
\]

Anomaly thường hiếm nên accuracy có thể rất cao dù mô hình không phát hiện được anomaly nào. Cần báo precision/recall và PR-AUC.

### 24.2. PR-AUC và ROC-AUC

PR curve thường hữu ích hơn khi positive class hiếm vì thể hiện trade-off precision/recall. ROC-AUC vẫn cung cấp khả năng xếp hạng tổng thể, nhưng có thể trông tốt ngay cả khi false positive rate nhỏ vẫn tạo rất nhiều cảnh báo trên dữ liệu normal áp đảo.

### 24.3. Point adjustment

Một số benchmark xem cả một anomaly interval là phát hiện đúng nếu mô hình đánh dấu ít nhất một điểm trong interval. Quy tắc point adjustment có thể làm metric tăng đáng kể và che việc mô hình bỏ sót phần lớn sự kiện. Báo rõ có dùng point adjustment không; nên bổ sung event-level recall, delay và coverage của interval.

### 24.4. Event-based metrics

Với anomaly event có start/end, đánh giá:

- Event precision/recall;
- Tỷ lệ event được phát hiện;
- Detection delay từ thời điểm bắt đầu;
- Event duration coverage;
- Số alert trùng hoặc bị phân mảnh;
- False alerts trên mỗi giờ/ngày vận hành.

Một mô hình có point F1 tốt nhưng phát hàng chục alert cho một sự kiện có thể gây trải nghiệm vận hành kém.

### 24.5. Threshold-independent và thresholded metrics

PR-AUC/ROC-AUC đo khả năng xếp hạng trên nhiều threshold. Precision/recall/F1 và event metrics cần threshold cụ thể. Báo cả hai nhóm, cùng threshold selection protocol.

## 25. Phân tích score và lỗi theo nhóm

Một báo cáo tốt nên phân tích:

- Score distribution normal/anomaly;
- Precision-recall theo threshold;
- Hiệu năng theo thiết bị/biến/season/regime;
- Point anomaly so với collective anomaly;
- Anomaly ngắn so với anomaly kéo dài;
- Detection delay;
- False alarm rate trong thời gian bình thường;
- Tỷ lệ missing/stale sensor;
- Hiệu năng trước và sau drift.

Nếu model tốt ở anomaly lớn nhưng bỏ sót anomaly nhỏ, có thể cần score theo feature hoặc local top-k. Nếu false alarms tập trung vào thời điểm chuyển ca/khởi động máy, có thể thiếu context/regime feature.

## 26. Theo dõi concept drift và vận hành

Phân phối bình thường có thể thay đổi vì mùa vụ, bảo trì, thiết bị mới, firmware, quy trình hoặc hành vi người dùng. Một detector được calibration hôm nay có thể tạo quá nhiều false alarms sau vài tháng.

Theo dõi:

- Input feature distributions;
- Forecast residual/reconstruction score distributions;
- Alert rate theo ngày/thiết bị;
- Missingness và sampling interval;
- Precision sau khi cảnh báo được xác minh;
- Tỷ lệ cảnh báo bị dismiss;
- Latency và throughput.

Có thể dùng rolling calibration trên dữ liệu normal đã xác minh, retrain định kỳ hoặc theo drift trigger. Không tự động coi mọi score cao là normal khi cập nhật baseline; cách đó có thể hấp thụ bất thường kéo dài vào mô hình.

## 27. So sánh ba họ phương pháp

| Tiêu chí | Forecasting | Reconstruction | Representation |
|---|---|---|---|
| Tín hiệu bất thường | Sai lệch so với tương lai dự đoán | Không tái tạo tốt mẫu | Xa vùng embedding normal |
| Dữ liệu cần học | Cặp quá khứ → tương lai | Cửa sổ chuỗi | Cửa sổ/view và mục tiêu self-supervised/one-class |
| Point-level score | Tự nhiên qua forecast residual | Cần giữ error theo timestep | Thường cần ánh xạ từ window |
| Nhạy với dynamics | Cao | Tùy kiến trúc | Tùy objective |
| Điểm yếu | Forecast khó ở regime bình thường biến động | Có thể tái tạo cả anomaly | Metric/density latent khó calibration |
| Dễ giải thích | Residual theo biến/horizon | Error theo biến/timestep | Khoảng cách latent ít trực quan hơn |
| Streaming | Có thể one-step causal | Cần cửa sổ/online reconstruction | Có thể score mỗi window |

Không chọn phương pháp chỉ dựa vào benchmark tổng. Xem loại anomaly mục tiêu, nhãn có sẵn, latency, số biến, chi phí inference và yêu cầu giải thích.

## 28. Thiết kế thí nghiệm so sánh công bằng

Để so forecasting, autoencoder và representation detector:

1. Dùng cùng dữ liệu, timestamp policy và temporal splits.
2. Fit scaler riêng chỉ trên train; áp dụng cùng quy tắc cho validation/test.
3. Dùng cùng lookback/window definition nếu so trực tiếp.
4. Dùng cùng tập normal calibration để chọn threshold.
5. Giữ test chưa dùng để chọn architecture, score aggregation hoặc threshold.
6. Báo số seed, model capacity, training budget và inference compute.
7. Đánh giá theo point và event level nếu có event labels.
8. Báo PR-AUC, precision, recall, F1, false alarms/day và detection delay.
9. Phân tích theo anomaly type, feature và operating regime.
10. Ghi rõ anomaly contamination trong train/calibration.

Có thể so sánh theo equal compute (cùng GPU time/throughput) hoặc equal alert budget (cùng false alarms mỗi ngày). Hai cách trả lời các câu hỏi vận hành khác nhau.

## 29. Các lỗi thường gặp

1. **Random split theo window:** cửa sổ overlap làm rò rỉ timestamp giữa train/test.
2. **Fit scaler trên toàn chuỗi:** đưa thông tin tương lai vào train.
3. **Giả định train không nhãn là normal:** contamination làm lệch mô hình.
4. **Dùng forecast residual thô cho biến khác scale:** biến lớn chi phối score.
5. **Không phân biệt signed residual và absolute residual:** mất hướng anomaly.
6. **Dự báo nhiều horizon nhưng cộng raw errors:** horizon khó bị phạt không công bằng.
7. **Dùng reconstruction error trung bình cho anomaly rất ngắn:** tín hiệu bị pha loãng.
8. **Autoencoder quá mạnh:** tái tạo cả pattern bất thường.
9. **Tin likelihood cao/thấp là bằng chứng tuyệt đối:** generative likelihood có thể lệch semantics.
10. **Dùng embedding distance mà không scale/calibrate:** score phụ thuộc geometry latent.
11. **Dùng augmentation phá semantics thời gian:** representation học invariance sai.
12. **Mean score đa biến không xem tương quan:** bỏ sót correlation anomaly.
13. **Dùng max score mọi nơi:** một feature nhiễu tạo nhiều false alarms.
14. **Chọn threshold bằng test labels:** leakage vào đánh giá cuối.
15. **Chỉ báo accuracy:** che mất hiệu năng trên lớp hiếm.
16. **Point adjustment không công bố:** metric có thể bị thổi phồng.
17. **Bỏ qua event delay:** detector phát hiện quá muộn vẫn có thể có point recall cao.
18. **Không xử lý missing/stale sensor:** lỗi dữ liệu bị hiểu nhầm là anomaly hoặc bị lấp mất.
19. **Không kiểm tra regime/seasonality:** bình thường có điều kiện bị báo động.
20. **Tự động retrain trên score thấp/cao mà không audit:** baseline có thể hấp thụ anomaly.
21. **Không lưu model/threshold version:** cảnh báo không thể tái lập.
22. **Không đo alert rate:** hệ thống có thể đúng về metric nhưng không dùng được trong vận hành.

## 30. Bài tập thực hành

### Bài 1 — Phân loại anomaly

Phân loại từng tình huống là point, contextual, collective hoặc multivariate anomaly:

1. Một cảm biến có giá trị 500 trong khi các lần đo lân cận quanh 20.
2. Nhiệt độ 32°C vào mùa đông trong kho lạnh, dù 32°C thường gặp ở ngoài trời mùa hè.
3. Rung máy tăng nhẹ nhưng kéo dài liên tục 40 phút.
4. Áp suất và lưu lượng đều nằm trong range riêng, nhưng quan hệ giữa chúng bị đảo ngược.

### Bài 2 — Forecast residual

Mô hình dự báo ba biến tại thời điểm t:

\[
\hat x_t=[10,20,100],\qquad
x_t=[12,17,130].
\]

1. Tính residual có dấu.
2. Tính MAE tổng.
3. Nếu scale residual theo \([2,1,10]\), tính mean absolute standardized residual.
4. Vì sao không nên cộng raw residual khi biến có đơn vị khác nhau?

### Bài 3 — Reconstruction score

Một cửa sổ có 20 timestep và một biến. Reconstruction absolute errors bằng 0,1 ở 19 điểm và bằng 5 ở một điểm.

1. Tính mean absolute error.
2. Tính max error.
3. Vì sao mean có thể bỏ sót spike ngắn?
4. Chọn score nào nếu mọi spike đơn lẻ đều quan trọng?

### Bài 4 — Threshold calibration

Normal validation scores có median 0,2 và MAD 0,05.

1. Tính robust threshold với k=4 theo công thức median + k × 1,4826 × MAD.
2. Nếu k tăng, precision/recall thường thay đổi theo hướng nào?
3. Vì sao không nên tính threshold trên test?

### Bài 5 — Window leakage

Chuỗi có 10.000 điểm. Tạo windows lookback 100, stride 1, rồi random split windows thành train/test.

1. Vì sao có leakage?
2. Đề xuất temporal split đúng.
3. Cần xử lý vùng lookback/target ở ranh giới split thế nào?

### Bài 6 — Chọn phương pháp

Chọn phương pháp chính và giải thích:

1. Một thiết bị có chu kỳ ngày rõ, anomalies làm sai lệch giá trị kế tiếp.
2. Một chuỗi rung có pattern cục bộ lặp lại nhưng anomaly làm biến dạng hình dạng cửa sổ.
3. Một nhóm sensor có quan hệ tương quan mạnh; lỗi làm quan hệ thay đổi nhưng từng biến vẫn trong range.
4. Chỉ có dữ liệu không nhãn và cần tìm những cửa sổ xa vùng hành vi phổ biến.

### Bài 7 — Đánh giá event

Một anomaly chiếm interval thời gian [10, 20), tức 10 phút. Detector đánh dấu interval [18, 20), tức hai phút cuối.

1. Point recall trong interval là bao nhiêu nếu chỉ hai phút được đánh dấu?
2. Detection delay là bao nhiêu phút tính từ lúc bắt đầu?
3. Vì sao point adjustment có thể cho kết quả quá lạc quan?
4. Nêu hai metric event-level cần báo.

### Bài 8 — Kết hợp score

Một detector tạo forecast score, reconstruction score và embedding distance có scale rất khác nhau.

1. Vì sao không cộng trực tiếp ba score?
2. Nêu hai cách chuẩn hóa trên normal calibration data.
3. Threshold của combined score được chọn ở đâu?
4. Thiết kế ablation để xác định thành phần nào có ích.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.**
1. Point anomaly: một giá trị đơn lẻ lệch mạnh.
2. Contextual anomaly: giá trị phụ thuộc mùa/ngữ cảnh.
3. Collective anomaly: chuỗi biến động nhỏ nhưng kéo dài tạo pattern bất thường.
4. Multivariate/correlation anomaly: quan hệ giữa biến thay đổi dù từng giá trị riêng lẻ hợp lệ.

**Bài 2.** Residual \(x-\hat x=[2,-3,30]\). MAE \(=(2+3+30)/3=11,67\). Absolute standardized residuals là \([1,3,3]\), mean \(=7/3\approx2,33\). Raw residual có scale phụ thuộc đơn vị và biên độ biến; cần chuẩn hóa hoặc covariance-aware score.

**Bài 3.** Mean error \(=(19\cdot0,1+5)/20=6,9/20=0,345\). Max error = 5. Mean pha loãng spike đơn lẻ bởi 19 điểm sai số nhỏ. Nếu mọi spike đều quan trọng, max hoặc top-k mean có thể phù hợp hơn; cần kiểm tra false alarms.

**Bài 4.** Robust sigma \(=1,4826\cdot0,05=0,07413\). Threshold \(=0,2+4\cdot0,07413=0,49652\). Tăng k thường giảm false positives và tăng precision, nhưng có thể giảm recall. Test phải giữ độc lập; dùng test để chọn threshold làm metric cuối bị lạc quan.

**Bài 5.** Hai windows liền kề chia sẻ 99/100 điểm đầu vào và target gần nhau, nên train có thể chứa gần như cùng dữ liệu với test. Chia timeline thành train sớm, validation sau đó và test tương lai; chỉ tạo windows trong từng vùng. Loại các cửa sổ có lookback hoặc forecast target băng qua ranh giới split, hoặc chừa gap đủ dài theo window/horizon.

**Bài 6.**
1. Forecasting với seasonal features hoặc model có seasonality.
2. Sequence autoencoder/reconstruction score.
3. Multivariate forecast residual hoặc covariance-aware/Mahalanobis score.
4. Self-supervised representation + kNN/density/one-class score trên normal reference; cần kiểm tra contamination và calibration.

**Bài 7.** Hai phút trong mười phút của interval được đánh dấu nên point recall = 2/10 = 0,2 nếu đánh giá từng phút. Detection delay = 18 - 10 = 8 phút. Point adjustment có thể tính toàn interval là đúng chỉ vì phát hiện một điểm, dù bỏ sót 80% thời gian. Báo event recall, detection delay, event coverage và false alerts per unit time.

**Bài 8.** Raw scores có thang đo/phân phối khác nhau, thành phần lớn có thể chi phối tổng. Có thể chuẩn hóa bằng median/MAD robust z-score hoặc empirical CDF/percentile rank trên normal calibration. Threshold combined score được chọn trên validation/calibration theo mục tiêu alert/metric; không dùng test. Ablation gồm từng score riêng, từng cặp, full combination; giữ split, calibration protocol và compute tương đương.

</details>

## 31. Checklist triển khai anomaly detection

**Dữ liệu và split**

- [ ] Xác định point/contextual/collective và multivariate anomalies mục tiêu.
- [ ] Chọn đơn vị score: point, window, event hay series.
- [ ] Xử lý timestamp, missingness, duplicate và sampling irregularity.
- [ ] Chia train/validation/test theo thời gian hoặc nhóm thực thể trước khi tạo windows.
- [ ] Fit scaler và thống kê chỉ trên train.
- [ ] Kiểm tra contamination của train/calibration.

**Mô hình và score**

- [ ] Có baseline đơn giản để đối chiếu.
- [ ] Forecasting residual được chuẩn hóa theo feature/horizon khi cần.
- [ ] Reconstruction loss mask missing/padding và giữ score theo timestep.
- [ ] Representation distance dùng normal reference set và metric đã kiểm tra.
- [ ] Multivariate score xét quan hệ giữa biến khi cần.
- [ ] Overlap scores được gộp theo quy tắc rõ ràng.

**Threshold và cảnh báo**

- [ ] Threshold chỉ chọn trên validation/calibration.
- [ ] Ghi quantile, MAD factor hoặc objective threshold tuning.
- [ ] Có hysteresis/minimum duration/cooldown nếu cần.
- [ ] Đo false alarms và detection delay sau smoothing.
- [ ] Lưu contributing features, source window và model version.

**Đánh giá và vận hành**

- [ ] Báo PR-AUC và precision/recall/F1 ở threshold đã chọn.
- [ ] Báo event recall, detection delay và alert rate.
- [ ] Nêu rõ point adjustment nếu sử dụng.
- [ ] Phân tích theo anomaly type, device, feature và regime.
- [ ] Theo dõi drift, score distribution và alert volume.
- [ ] Không tự động hấp thụ score cao vào normal baseline khi chưa xác minh.

Phát hiện bất thường bằng dự báo, tái tạo và biểu diễn chuỗi là ba cách nhìn bổ sung về hành vi bình thường. Forecasting đo mức sai lệch so với động lực dự kiến; autoencoder đo khả năng tái tạo pattern; representation learning đo khoảng cách tới vùng biểu diễn tham chiếu. Chất lượng hệ thống phụ thuộc vào cách tạo score, calibration threshold, temporal evaluation và quy trình cảnh báo. Khi các yếu tố này được kiểm soát, mô hình mới có thể phát hiện sự kiện hữu ích và so sánh đáng tin cậy trong **AI_DEEP_LEARNING**.

