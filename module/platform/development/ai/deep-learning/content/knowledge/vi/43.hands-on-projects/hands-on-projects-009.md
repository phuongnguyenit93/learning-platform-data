# Dự báo chuỗi thời gian bằng nhiều kiến trúc với rolling backtest

> **Chương:** Dự án thực hành  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu dự án

Trong dự án này, người học xây dựng một pipeline dự báo chuỗi thời gian đa bước, so sánh nhiều nhóm kiến trúc và đánh giá bằng rolling-origin backtest. Sau khi hoàn thành, người học có thể:

1. Xác định target, forecast horizon, lookback window, tần suất và thời điểm dự báo.
2. Chuẩn hóa dữ liệu theo thời gian và xử lý missing values mà không rò rỉ tương lai.
3. Xây dựng naive, seasonal-naive và linear baselines trước khi thử deep learning.
4. Huấn luyện MLP, GRU, TCN và Transformer encoder với cùng input/output contract.
5. Thiết kế expanding-window hoặc rolling-window backtest với nhiều forecast origins.
6. Tính MAE, RMSE, sMAPE, MASE và metric riêng cho từng horizon.
7. So sánh chất lượng, độ ổn định qua folds/seeds và chi phí inference.
8. Phân tích lỗi theo horizon, series, seasonality và chế độ vận hành.
9. Lưu cấu hình, checkpoint, dự báo và kết quả để tái lập thí nghiệm.
10. Viết kết luận có căn cứ về kiến trúc phù hợp với workload đã kiểm tra.

## 1. Bài toán và kịch bản

Giả sử một đơn vị vận hành có dữ liệu đo theo thời gian, chẳng hạn nhu cầu sản phẩm, lưu lượng truy cập, mức tiêu thụ điện, số lượng giao dịch hoặc cảm biến công nghiệp. Hệ thống cần dự báo giá trị mục tiêu trong H bước tiếp theo dựa trên L bước lịch sử.

Đây là bài toán **multi-step forecasting**. Tại forecast origin t, mô hình quan sát lịch sử kết thúc ở t và dự đoán:

\[
\hat{\mathbf y}_{t+1:t+H}
=
f_\theta(\mathbf X_{t-L+1:t}).
\]

Trong đó:
- L là lookback length.
- H là forecast horizon.
- X chứa target lịch sử và các covariates có sẵn tại thời điểm t.
- y là target cần dự báo.
- fθ là mô hình dự báo.

Trong dự án cơ sở, dùng direct multi-horizon forecasting: một lần forward tạo H giá trị. Cách này giúp các kiến trúc dùng cùng target contract và tránh phải triển khai vòng lặp autoregressive riêng cho từng model.

### 1.1. Câu hỏi thực nghiệm

Dự án cần trả lời:

- Seasonal-naive hoặc linear baseline đã đạt chất lượng đến đâu?
- MLP có học được quan hệ phi tuyến từ cửa sổ lịch sử không?
- GRU có lợi thế khi phụ thuộc theo thời gian quan trọng không?
- TCN có học được mẫu cục bộ và receptive field dài với inference song song không?
- Transformer encoder có cải thiện khi chuỗi có quan hệ xa hoặc nhiều covariates không?
- Lợi ích chất lượng có ổn định qua các forecast origins và seeds không?
- Kiến trúc tốt nhất có đáp ứng latency và memory budget không?

Không giả định Transformer hoặc mạng sâu luôn tốt hơn. Mô hình đơn giản có thể thắng khi dữ liệu ít, seasonality ổn định hoặc nhiễu cao.

### 1.2. Phạm vi cơ sở

Để các kết quả có thể đối chiếu:
- Chọn một target liên tục.
- Chọn một tần suất cố định.
- Dùng một lookback L và horizon H được công bố trước.
- Dùng cùng forecast origins cho tất cả mô hình.
- Dùng cùng tập covariates hợp lệ.
- Dùng cùng quy tắc metric và inverse transform.
- Thực hiện nhiều rolling folds.
- Lưu kết quả theo từng horizon, không chỉ một điểm tổng hợp.

Có thể mở rộng sang nhiều series hoặc nhiều target sau khi pipeline đơn series đã chạy đúng.

## 2. Hợp đồng dữ liệu

Một bảng dữ liệu dạng long format có thể có các cột:

| Cột | Ý nghĩa | Ví dụ |
|---|---|---|
| timestamp | Thời điểm quan sát | 2026-01-01 10:00 |
| series_id | Mã chuỗi nếu có nhiều chuỗi | sensor_07 |
| target | Giá trị cần dự báo | demand |
| observed_temp | Covariate chỉ biết sau khi đo | temperature |
| known_hour | Covariate lịch đã biết trước | hour of day |
| known_holiday | Lịch nghỉ đã biết trước | 0/1 |
| quality_flag | Cờ chất lượng dữ liệu | valid/missing |

Cần phân biệt hai loại covariates:

- **Observed covariates:** chỉ biết khi thời điểm đó xảy ra, ví dụ nhiệt độ thực đo hoặc số giao dịch thực tế.
- **Known-future covariates:** biết trước cho các thời điểm cần dự báo, ví dụ giờ trong ngày, ngày trong tuần hoặc lịch nghỉ đã công bố.

Không đưa giá trị tương lai của observed covariates vào input dự báo. Nếu mô hình dùng future covariates, chỉ truyền các biến đã thực sự biết tại forecast origin và áp dụng cùng điều kiện đó cho mọi kiến trúc.

### 2.1. Kiểm tra dữ liệu trước khi tạo cửa sổ

- Parse timestamp về một timezone thống nhất.
- Sắp xếp tăng dần theo timestamp trong từng series.
- Phát hiện timestamp trùng.
- Kiểm tra khoảng thời gian bị thiếu.
- Kiểm tra đơn vị và thay đổi định nghĩa target.
- Xác định quy tắc xử lý outliers.
- Kiểm tra target âm/zero có hợp lệ không.
- Ghi lại nguồn, phiên bản và thời gian trích xuất dữ liệu.

Không tự động forward-fill mọi cột. Với target, điền giá trị thiếu có thể tạo nhãn giả. Với covariates, chọn imputation theo semantics và chỉ fit tham số imputation từ phần dữ liệu train của fold.

### 2.2. Dữ liệu không đều thời gian

Nếu chuỗi có timestamp không đều, hãy quyết định:
- Resample về lưới thời gian cố định.
- Giữ khoảng cách thời gian như một feature.
- Dùng model hỗ trợ time deltas.
- Loại các khoảng không đủ điều kiện dự báo.

Khi resample, phân biệt aggregation phù hợp: sum cho lượng phát sinh, mean cho mức đo trung bình, last cho trạng thái cuối kỳ. Quy tắc này phải phù hợp với ý nghĩa target.

### 2.3. Nhiều series

Với panel data:
- Không tạo cửa sổ vượt qua ranh giới series_id.
- Xác định scaler theo từng series hoặc scaler chung từ training data.
- Giữ series identity nếu deployment cũng biết series_id.
- Tách series theo group nếu mục tiêu là generalize sang series hoàn toàn mới.
- Báo metric macro theo series bên cạnh metric gộp theo observations.

Nếu các series có thang đo rất khác nhau, pooled MAE có thể bị chi phối bởi series lớn. Có thể báo cả micro average và macro average.

## 3. Xác định lookback và forecast horizon

Lookback L là số bước lịch sử đưa vào model. Horizon H là số bước tương lai cần dự báo.

Ví dụ với dữ liệu theo giờ:
- L=168 có thể bao phủ một tuần lịch sử.
- H=24 dự báo một ngày tiếp theo.

Đây chỉ là cấu hình minh họa. Chọn L/H theo chu kỳ, nhu cầu sản phẩm và độ trễ chấp nhận được.

### 3.1. Cửa sổ đầu vào và target

Với origin t:

\[
X_t=[x_{t-L+1},\ldots,x_t]
\]

\[
Y_t=[y_{t+1},\ldots,y_{t+H}].
\]

Shape chung:
- X: [num_windows, L, num_features].
- Y: [num_windows, H].

Tất cả neural models trong project nhận X có shape [batch, L, F] và trả dự báo [batch, H].

### 3.2. Chọn L

L quá ngắn có thể bỏ lỡ:
- Seasonality.
- Trend.
- Lag dài.
- Sự kiện lặp theo tuần/tháng.
- Context trước một regime change.

L quá dài có thể:
- Tăng memory và compute.
- Thêm nhiễu hoặc regime cũ không còn liên quan.
- Làm batch nhỏ hơn do giới hạn memory.
- Tăng nguy cơ học shortcut từ lịch sử xa.

Thử một tập lookback nhỏ đã xác định trước và dùng cùng tuning budget cho các kiến trúc.

### 3.3. Chọn H

H phải phản ánh thời gian hệ thống cần quyết định. Một model có thể tốt ở bước đầu nhưng kém ở bước xa.

Luôn giữ metric theo từng horizon step:

\[
MAE(h)=\frac1N\sum_{i=1}^{N}
|y_{i,h}-\hat y_{i,h}|.
\]

Không chỉ dùng trung bình tất cả horizon vì nó có thể che việc model suy giảm mạnh ở bước xa.

## 4. Baselines bắt buộc

Trước khi huấn luyện mạng sâu, xây các baseline đơn giản. Baseline giúp kiểm tra pipeline và xác định độ khó thực tế của bài toán.

### 4.1. Last-value naive

Dự báo mọi bước tương lai bằng quan sát cuối:

\[
\hat y_{t+h}=y_t,\quad h=1,\ldots,H.
\]

Baseline này phù hợp khi chuỗi có persistence cao. Nếu model sâu không vượt được baseline, cần kiểm tra feature, split, loss và target construction.

### 4.2. Seasonal naive

Với season length m, dự báo bằng giá trị tương ứng của chu kỳ gần nhất:

\[
\hat y_{t+h}=y_{t-m+1+((h-1)\bmod m)}.
\]

Ví dụ m=24 với chuỗi theo giờ có thể lặp lại profile theo giờ của ngày trước. Với seasonality tuần, m có thể là 168 nếu dữ liệu hourly và chu kỳ tuần thực sự phù hợp.

Seasonal-naive thường là baseline mạnh cho dữ liệu có mùa vụ ổn định.

### 4.3. Linear/Ridge regression

Flatten cửa sổ lịch sử thành vector:

\[
z_t=\operatorname{vec}(X_t).
\]

Sau đó fit một mô hình linear multi-output:

\[
\hat Y_t=Wz_t+b.
\]

Ridge thêm regularization L2:

\[
\mathcal L=
\frac1N\sum_i\|Y_i-\hat Y_i\|_2^2+
\lambda\|W\|_2^2.
\]

Linear baseline cho biết quan hệ tuyến tính trên lag features đã giải thích được bao nhiêu tín hiệu.

### 4.4. Vì sao không bỏ qua baselines?

Nếu MLP/GRU chỉ tốt hơn last-value nhưng thua seasonal-naive, kết luận về deep learning sẽ sai lệch. So sánh phải dùng baseline phù hợp với seasonality và deployment scenario.

## 5. Các kiến trúc cần so sánh

Dùng chung input/output contract nhưng khác cách trích xuất biểu diễn.

| Model | Cách xử lý lịch sử | Điểm mạnh có thể có | Rủi ro/hạn chế |
|---|---|---|---|
| Ridge | Linear trên lag features | Đơn giản, dễ kiểm tra | Không biểu diễn phi tuyến phức tạp |
| MLP | Flatten window rồi dense layers | Dễ train, song song | Không có inductive bias chuỗi rõ |
| GRU | Recurrent state theo thời gian | Mô hình hóa thứ tự và state | Training tuần tự, nhạy sequence length |
| TCN | Causal dilated convolutions | Receptive field rộng, song song theo time | Cần thiết kế receptive field |
| Transformer encoder | Self-attention trong cửa sổ lịch sử | Kết nối trực tiếp các vị trí xa | Tốn memory/compute theo L |

Các kiến trúc phải được tuning trong ngân sách hợp lý. Không cần ép mọi model có cùng số tham số, nhưng phải báo capacity và compute.

## 6. MLP cho forecasting

MLP nhận toàn bộ cửa sổ lịch sử đã flatten:

\[
\hat Y_t=f_\theta(\operatorname{vec}(X_t)).
\]

Ưu điểm:
- Implementation đơn giản.
- Dễ batch.
- Dễ làm baseline neural.
- Có thể học tương tác giữa nhiều lag và covariates.

Hạn chế:
- Không có cấu trúc chia sẻ theo thời gian như recurrent/convolutional models.
- Số input tăng theo L×F.
- Khó extrapolate khi pattern thay đổi ngoài dữ liệu train.

MLP có thể là một baseline rất mạnh nếu lookback và feature engineering phù hợp.

## 7. GRU cho forecasting

GRU cập nhật hidden state qua từng time step:

\[
h_t=\operatorname{GRUCell}(x_t,h_{t-1}).
\]

Sau khi đọc cửa sổ lịch sử, lấy hidden state cuối để dự báo H bước:

\[
\hat Y_t=g_\theta(h_t).
\]

GRU có thể học temporal dependencies và nén lịch sử vào hidden state. Tuy nhiên, chuỗi rất dài hoặc nhiều biến có thể cần hidden dimension lớn; training theo thời gian kém song song hơn MLP/TCN.

### 7.1. GRU và trạng thái cuối

Với batch-first GRU, input có shape [B,L,F]. Output tại mỗi time step có shape [B,L,D]. Có thể dùng output[:, -1, :] hoặc final hidden state để dự báo.

Nếu dùng padding cho chuỗi độ dài khác nhau, cần packed sequences hoặc masking phù hợp; ví dụ cơ sở dùng cửa sổ cố định để tránh khác biệt này.

## 8. TCN cho forecasting

Temporal Convolutional Network dùng causal convolution để output tại thời điểm t không nhìn thấy input tương lai.

Dilated convolution với dilation d có thể bao phủ khoảng thời gian xa hơn mà không tăng kernel size:

\[
y_t=\sum_{i=0}^{K-1}w_i x_{t-di}.
\]

Nếu stacking nhiều block với dilation tăng dần, receptive field mở rộng nhanh.

TCN thường có ưu thế:
- Có thể tính song song các vị trí trong cửa sổ.
- Causal structure rõ.
- Có thể mở rộng receptive field bằng dilation.
- Không cần recurrent hidden state khi xử lý từng window độc lập.

Cần thiết kế receptive field đủ dài so với L. Nếu receptive field ngắn hơn phần lịch sử quan trọng, model không khai thác được toàn bộ window.

## 9. Transformer encoder cho forecasting

Transformer encoder dùng self-attention để kết hợp thông tin giữa các vị trí trong cửa sổ lịch sử.

Scaled dot-product attention:

\[
\operatorname{Attention}(Q,K,V)=
\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}\right)V.
\]

Với forecasting trực tiếp từ cửa sổ lịch sử, encoder có thể attention hai chiều bên trong phần lịch sử vì tất cả vị trí trong X đã biết tại forecast origin. Không được đưa target tương lai vào encoder input.

Các yếu tố cần ghi:
- Positional encoding.
- Số layers và attention heads.
- Hidden dimension.
- Dropout.
- Maximum lookback.
- Batch size và memory.
- Cách xử lý covariates.

Attention cost theo sequence length thường tăng xấp xỉ bậc hai trong dạng self-attention dense cơ bản. Transformer không mặc định tốt hơn GRU/TCN trên dataset nhỏ.

## 10. Thiết kế rolling-origin backtest

Random split không phù hợp cho đánh giá forecasting thông thường vì nó có thể cho train samples chứa thời điểm sau test samples. Thay vào đó, dùng rolling-origin evaluation.

Tại mỗi cutoff c_k:
1. Chỉ dùng dữ liệu có timestamp không muộn hơn cutoff để fit model.
2. Fit imputer/scaler/feature transforms trong phạm vi training fold.
3. Tạo training windows có target kết thúc không muộn hơn cutoff.
4. Chọn forecast origins ở giai đoạn tiếp theo.
5. Dự báo H bước tại từng origin.
6. So sánh với actual values khi chúng đã quan sát được.
7. Chuyển cutoff về phía trước và lặp lại.

### 10.1. Sơ đồ rolling origin

~~~mermaid
flowchart LR
    A["Fold 1: train history"] --> B["Forecast origins 1"]
    B --> C["Evaluate future block 1"]
    C --> D["Fold 2: expand or roll train"]
    D --> E["Forecast origins 2"]
    E --> F["Evaluate future block 2"]
    F --> G["Fold 3: refit with newer history"]
    G --> H["Forecast origins 3"]
~~~

### 10.2. Expanding window

Training set mở rộng qua các folds:

- Fold 1: [start, c1].
- Fold 2: [start, c2].
- Fold 3: [start, c3].

Phù hợp khi dữ liệu lịch sử cũ vẫn có giá trị và deployment giữ lại toàn bộ history.

### 10.3. Rolling/fixed window

Training set luôn giữ W bước gần nhất:

- Fold 1: [c1-W+1, c1].
- Fold 2: [c2-W+1, c2].
- Fold 3: [c3-W+1, c3].

Phù hợp khi regime cũ ít liên quan hoặc hệ thống chỉ dùng một cửa sổ lịch sử hữu hạn. Cần so sánh với expanding window nếu drift đáng kể.

### 10.4. Forecast origins và stride

Nếu stride bằng 1, mỗi timestamp có thể là một forecast origin. Khi H lớn, target windows từ các origins liền nhau chồng lấp. Điều này hợp lệ nếu deployment thực sự cập nhật dự báo mỗi bước, nhưng các forecast errors không độc lập.

Nếu muốn đánh giá các forecast blocks không chồng lấp, có thể chọn stride bằng H. Hãy ghi stride và cách aggregate; không coi hàng nghìn forecast instances chồng lấp là hàng nghìn quan sát độc lập khi tính confidence intervals.

### 10.5. Outer folds và inner validation

Dùng outer rolling folds để đánh giá tổng quát. Hyperparameters nên được chọn bằng:
- Inner temporal validation nằm hoàn toàn trước outer test block; hoặc
- Một development period riêng trước các outer evaluation folds.

Không dùng outer test metrics để điều chỉnh model rồi tiếp tục báo chúng như kết quả test độc lập.

## 11. Tránh temporal leakage

Các nguồn leakage thường gặp:
- Randomly split windows khiến train target nằm sau test origin.
- Fit scaler trên toàn bộ timeline.
- Impute bằng thống kê có chứa dữ liệu tương lai.
- Dùng future observed covariates.
- Tạo rolling statistics có center window hoặc shift sai.
- Dùng target tại t+1 để tạo feature cho origin t.
- Chọn hyperparameters dựa trên outer test folds.
- Điều chỉnh threshold hoặc postprocessing bằng test labels.

### 11.1. Quy tắc feature availability

Với mỗi feature, ghi:
- Timestamp mà feature đại diện.
- Thời điểm feature thực sự có sẵn.
- Có được biết trước forecast origin không.
- Có thể bị sửa lại sau này không.

Một feature mang timestamp t nhưng chỉ được công bố ở t+2 không thể được dùng để mô phỏng forecast origin t.

### 11.2. Fit preprocessing trong từng fold

Scaler, imputer, feature selector và encoder phải fit bằng training data của fold. Sau đó transform validation/evaluation data bằng các tham số đã fit.

Không fit một scaler trên toàn bộ timeline trước khi chia folds.

### 11.3. Gap/embargo khi cần

Nếu label horizon dài hoặc feature windows chia sẻ thông tin mạnh, có thể cần gap giữa train target interval và evaluation period. Gap length phải dựa trên cách label được tạo, reporting delay và nguy cơ leakage, không chọn tùy tiện.

## 12. Chuẩn hóa và xử lý missing values

### 12.1. Standardization

Với feature j:

\[
x'_j=\frac{x_j-\mu_j}{\sigma_j+\epsilon}.
\]

Trong mỗi fold, fit μ và σ trên training interval được phép. Nếu target scale rất khác nhau giữa series, cân nhắc scaler theo series hoặc normalized target.

### 12.2. Target scaling

Có thể scale target để optimization ổn định. Dự báo phải được inverse-transform trước khi tính MAE/RMSE theo đơn vị gốc.

Không tính MAE trên normalized target rồi báo như đơn vị nghiệp vụ.

### 12.3. Missing values

Chọn policy theo semantics:
- Interpolation chỉ khi phù hợp và không dùng điểm tương lai trong setting online.
- Forward fill chỉ khi trạng thái gần nhất có thể đại diện.
- Missing indicator để model biết giá trị đã được impute.
- Mask-aware model nếu missingness có ý nghĩa.
- Loại cửa sổ nếu thiếu target labels vượt giới hạn.

Imputation phải được thực hiện theo fold. Với causal forecasting, không dùng backward fill từ tương lai.

### 12.4. Outliers và regime changes

Không xóa mọi outlier. Spike có thể là sự kiện thật cần dự báo. Kiểm tra nguồn dữ liệu và dùng:
- Robust scaling.
- Clipping theo ngưỡng học từ train.
- Event flags.
- Robust loss.
- Separate evaluation slices.

Ghi rõ mọi biến đổi để có thể tái lập.

## 13. Tạo sliding windows

Hàm dưới đây tạo windows cho một series đã được sắp xếp. Origin là index của quan sát cuối cùng trong input; target bắt đầu ở origin+1.

~~~python
import numpy as np


def make_windows(
    features,
    target,
    lookback,
    horizon,
    origin_start,
    origin_end,
    stride=1,
):
    xs, ys = [], []
    n = len(target)

    first_origin = max(lookback - 1, origin_start)
    last_origin = min(origin_end, n - horizon - 1)

    for origin in range(first_origin, last_origin + 1, stride):
        x_window = features[origin - lookback + 1 : origin + 1]
        y_window = target[origin + 1 : origin + horizon + 1]

        if len(x_window) != lookback or len(y_window) != horizon:
            continue

        xs.append(x_window)
        ys.append(y_window)

    if not xs:
        raise ValueError("No windows: check lookback, horizon and origin range")

    return np.asarray(xs, dtype=np.float32), np.asarray(ys, dtype=np.float32)
~~~

### 13.1. Kiểm tra bằng tay

Với L=4, H=2 và origin t=5:
- Input indices: 2, 3, 4, 5.
- Target indices: 6, 7.

Không được để target bắt đầu tại t hoặc dùng input index 6 khi dự báo từ origin 5.

### 13.2. Tạo fold-safe scalers

Ví dụ với một ma trận raw_features đã được sắp xếp theo thời gian:

~~~python
from sklearn.preprocessing import StandardScaler


def fit_fold_scalers(raw_features, target_index, train_end):
    x_scaler = StandardScaler()
    y_scaler = StandardScaler()

    train_rows = raw_features[: train_end + 1]

    x_scaler.fit(train_rows)
    y_scaler.fit(train_rows[:, [target_index]])

    scaled_features = x_scaler.transform(raw_features)
    scaled_target = y_scaler.transform(
        raw_features[:, [target_index]]
    ).reshape(-1)

    return scaled_features, scaled_target, x_scaler, y_scaler
~~~

Hàm trên giả định các cột trong raw_features đều là biến numeric hợp lệ và có thể dùng chung scaler. Trong thực tế, tách categorical, calendar và known-future covariates theo đúng semantics; chỉ fit transform học được trên train rows của fold.

## 14. Dataset và DataLoader

~~~python
import torch
from torch.utils.data import TensorDataset, DataLoader


def make_loader(x, y, batch_size, shuffle):
    dataset = TensorDataset(
        torch.as_tensor(x, dtype=torch.float32),
        torch.as_tensor(y, dtype=torch.float32),
    )

    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=shuffle,
        drop_last=False,
    )
~~~

Train loader có thể shuffle các training windows vì mỗi window là một sample được tạo từ lịch sử hợp lệ. Validation/evaluation loader nên giữ thứ tự nếu cần ghép dự báo với forecast origin.

Với recurrent stateful training, shuffle có thể không phù hợp nếu state được truyền liên tục giữa batches. Ví dụ project này dùng independent fixed windows nên không giữ hidden state giữa windows.

## 15. Implement MLP và GRU

~~~python
import torch
from torch import nn


class MLPForecaster(nn.Module):
    def __init__(self, lookback, n_features, horizon, hidden=256, dropout=0.1):
        super().__init__()
        self.net = nn.Sequential(
            nn.Flatten(),
            nn.Linear(lookback * n_features, hidden),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden, hidden),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden, horizon),
        )

    def forward(self, x):
        return self.net(x)


class GRUForecaster(nn.Module):
    def __init__(
        self,
        n_features,
        horizon,
        hidden=128,
        num_layers=2,
        dropout=0.1,
    ):
        super().__init__()
        self.gru = nn.GRU(
            input_size=n_features,
            hidden_size=hidden,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.head = nn.Linear(hidden, horizon)

    def forward(self, x):
        sequence_output, _ = self.gru(x)
        last_state = sequence_output[:, -1, :]
        return self.head(last_state)
~~~

Cả hai model trả shape [B,H]. MLP flatten cả chiều thời gian và feature; GRU đọc lần lượt L time steps rồi dùng hidden representation cuối.

## 16. Implement TCN causal

Trong causal convolution, output tại vị trí t chỉ phụ thuộc input ở t và quá khứ. Có thể pad ở bên trái thay vì dùng padding đối xứng.

~~~python
import torch.nn.functional as F


class CausalBlock(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size, dilation, dropout):
        super().__init__()
        self.left_padding = (kernel_size - 1) * dilation

        self.conv1 = nn.Conv1d(
            in_channels,
            out_channels,
            kernel_size,
            dilation=dilation,
        )
        self.conv2 = nn.Conv1d(
            out_channels,
            out_channels,
            kernel_size,
            dilation=dilation,
        )

        self.skip = (
            nn.Conv1d(in_channels, out_channels, kernel_size=1)
            if in_channels != out_channels
            else nn.Identity()
        )
        self.dropout = nn.Dropout(dropout)

    def forward(self, x):
        residual = self.skip(x)

        y = F.pad(x, (self.left_padding, 0))
        y = F.gelu(self.conv1(y))
        y = self.dropout(y)

        y = F.pad(y, (self.left_padding, 0))
        y = F.gelu(self.conv2(y))
        y = self.dropout(y)

        return F.gelu(y + residual)


class TCNForecaster(nn.Module):
    def __init__(
        self,
        n_features,
        horizon,
        channels=(64, 64, 64),
        kernel_size=3,
        dropout=0.1,
    ):
        super().__init__()
        blocks = []
        in_channels = n_features

        for level, out_channels in enumerate(channels):
            dilation = 2 ** level
            blocks.append(
                CausalBlock(
                    in_channels,
                    out_channels,
                    kernel_size,
                    dilation,
                    dropout,
                )
            )
            in_channels = out_channels

        self.network = nn.Sequential(*blocks)
        self.head = nn.Linear(channels[-1], horizon)

    def forward(self, x):
        # [batch, time, features] -> [batch, features, time]
        z = x.transpose(1, 2)
        z = self.network(z)
        last_time = z[:, :, -1]
        return self.head(last_time)
~~~

Receptive field của TCN phụ thuộc kernel size, dilation và số convolution layers. Với hai convolutions mỗi block, cần tính receptive field thực tế theo đúng cấu hình; không chỉ nhìn số block. Kiểm tra model có thể sử dụng đủ phần lookback quan trọng.

## 17. Implement Transformer encoder

~~~python
class TransformerForecaster(nn.Module):
    def __init__(
        self,
        n_features,
        horizon,
        lookback,
        d_model=128,
        nhead=4,
        num_layers=2,
        dropout=0.1,
    ):
        super().__init__()
        if d_model % nhead != 0:
            raise ValueError("d_model must be divisible by nhead")

        self.input_projection = nn.Linear(n_features, d_model)
        self.position = nn.Parameter(torch.zeros(1, lookback, d_model))

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=4 * d_model,
            dropout=dropout,
            batch_first=True,
            norm_first=True,
            activation="gelu",
        )

        self.encoder = nn.TransformerEncoder(
            encoder_layer,
            num_layers=num_layers,
        )
        self.head = nn.Linear(d_model, horizon)

    def forward(self, x):
        if x.size(1) > self.position.size(1):
            raise ValueError("Input length exceeds configured lookback")

        z = self.input_projection(x)
        z = z + self.position[:, : z.size(1), :]
        z = self.encoder(z)

        return self.head(z[:, -1, :])
~~~

Encoder chỉ nhận cửa sổ lịch sử. Không cần causal mask giữa các vị trí lịch sử trong direct forecasting này vì mọi vị trí đã được quan sát tại origin. Nếu thay đổi bài toán sang autoregressive decoding hoặc đưa token tương lai vào decoder, masking phải được thiết kế lại để ngăn nhìn thấy target tương lai.

## 18. Huấn luyện với validation và early stopping

Dùng cùng loss, optimizer family và quy tắc checkpoint cho các kiến trúc ban đầu. Có thể tuning riêng nhưng phải giữ search budget minh bạch.

~~~python
import copy
import torch
from torch import nn


def evaluate_loss(model, loader, device):
    model.eval()
    total_loss = 0.0
    total_items = 0
    loss_fn = nn.MSELoss(reduction="sum")

    with torch.inference_mode():
        for xb, yb in loader:
            xb = xb.to(device)
            yb = yb.to(device)

            prediction = model(xb)
            loss = loss_fn(prediction, yb)

            total_loss += float(loss)
            total_items += yb.numel()

    return total_loss / max(total_items, 1)


def train_model(
    model,
    train_loader,
    validation_loader,
    device,
    epochs=100,
    learning_rate=1e-3,
    patience=12,
):
    model = model.to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=learning_rate,
        weight_decay=1e-4,
    )
    loss_fn = nn.MSELoss()

    best_loss = float("inf")
    best_state = None
    bad_epochs = 0
    history = []

    for epoch in range(epochs):
        model.train()
        running_loss = 0.0
        batches = 0

        for xb, yb in train_loader:
            xb = xb.to(device)
            yb = yb.to(device)

            optimizer.zero_grad(set_to_none=True)
            prediction = model(xb)
            loss = loss_fn(prediction, yb)
            loss.backward()

            torch.nn.utils.clip_grad_norm_(
                model.parameters(),
                max_norm=1.0,
            )

            optimizer.step()
            running_loss += float(loss.detach())
            batches += 1

        validation_loss = evaluate_loss(
            model,
            validation_loader,
            device,
        )

        history.append({
            "epoch": epoch + 1,
            "train_loss": running_loss / max(batches, 1),
            "validation_loss": validation_loss,
        })

        if validation_loss < best_loss:
            best_loss = validation_loss
            best_state = copy.deepcopy(model.state_dict())
            bad_epochs = 0
        else:
            bad_epochs += 1

        if bad_epochs >= patience:
            break

    if best_state is None:
        raise RuntimeError("Training did not produce a valid checkpoint")

    model.load_state_dict(best_state)
    return model, history
~~~

Đoạn code dùng validation loader để early stop. Trong rolling backtest, loader này phải là inner validation nằm trước outer evaluation period. Không dùng outer test block để chọn epoch.

### 18.1. Reproducibility

Thiết lập seed cho Python, NumPy và PyTorch. Nếu cần kết quả deterministic, cấu hình deterministic algorithms và ghi rõ các kernel có thể không hỗ trợ hoặc làm chậm. Không khẳng định reproducibility tuyệt đối nếu hardware/runtime vẫn có nondeterminism.

## 19. Tạo rolling folds

Một fold có cutoff c. Training windows phải có target end không vượt c. Evaluation origins bắt đầu tại c hoặc theo lịch dự báo đã định.

Ví dụ logic cho một series:

~~~python
def fold_origin_ranges(
    n_rows,
    lookback,
    horizon,
    cutoff,
    evaluation_end,
    evaluation_stride=1,
):
    train_start = lookback - 1
    train_end = cutoff - horizon

    eval_start = cutoff
    eval_end = min(evaluation_end - horizon, n_rows - horizon - 1)

    if train_end < train_start:
        raise ValueError("Not enough history for training windows")
    if eval_end < eval_start:
        raise ValueError("Not enough data for evaluation windows")

    return {
        "train_origins": (train_start, train_end, 1),
        "evaluation_origins": (
            eval_start,
            eval_end,
            evaluation_stride,
        ),
    }
~~~

Đây là cách mô tả origin ranges cho một series có index đều. Trong triển khai thật, cần xây inner validation range trước cutoff hoặc chọn hyperparameters từ development folds riêng. Sau khi tuning xong, có thể refit model trên toàn bộ dữ liệu hợp lệ đến outer cutoff trước khi tạo outer predictions.

### 19.1. Expanding và rolling training windows

Với expanding window, train_start luôn là đầu dữ liệu. Với fixed rolling window, đặt train_start = max(lookback-1, cutoff-window_size-horizon+1) để chỉ dùng vùng lịch sử gần nhất; điều chỉnh origin range để mọi training targets nằm trong window được định nghĩa.

Ghi rõ windowing policy cho từng fold. Không so một model dùng toàn bộ lịch sử với model khác chỉ dùng đoạn ngắn mà không nêu lý do.

### 19.2. Số folds

Chọn nhiều cutoffs bao phủ các giai đoạn khác nhau:
- Mùa cao điểm và thấp điểm.
- Trước/sau thay đổi vận hành.
- Các regime có trend khác nhau.
- Giai đoạn gần hiện tại.

Cần đủ dữ liệu để mỗi fold có train history, inner validation và evaluation horizon. Không tạo quá nhiều folds chồng lấp rồi diễn giải chúng như các mẫu độc lập.

## 20. Dự báo baseline và metric

### 20.1. Naive forecasts

~~~python
def last_value_forecast(history, horizon):
    last_value = float(history[-1])
    return np.full(horizon, last_value, dtype=float)


def seasonal_naive_forecast(history, horizon, season_length):
    if len(history) < season_length:
        raise ValueError("History is shorter than season_length")

    return np.asarray([
        history[-season_length + (step % season_length)]
        for step in range(horizon)
    ], dtype=float)
~~~

Seasonal-naive yêu cầu season_length phù hợp với chu kỳ. Nếu dữ liệu có nhiều chu kỳ, có thể tạo baseline theo ngày/tuần hoặc mô hình hóa seasonality bằng calendar features.

### 20.2. MAE và RMSE theo horizon

~~~python
def horizon_metrics(y_true, y_pred, epsilon=1e-8):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    error = y_pred - y_true

    mae = np.mean(np.abs(error), axis=0)
    rmse = np.sqrt(np.mean(error ** 2, axis=0))

    smape = np.mean(
        2.0 * np.abs(error)
        / (np.abs(y_true) + np.abs(y_pred) + epsilon),
        axis=0,
    ) * 100.0

    return {
        "mae_by_horizon": mae,
        "rmse_by_horizon": rmse,
        "smape_by_horizon": smape,
        "mae_mean_horizon": float(np.mean(mae)),
        "rmse_mean_horizon": float(np.mean(rmse)),
    }
~~~

sMAPE có thể không ổn định hoặc khó diễn giải khi cả actual và prediction gần zero. Không có một metric phần trăm nào phù hợp cho mọi target.

### 20.3. MASE

Mean Absolute Scaled Error chuẩn hóa MAE bằng sai số của một naive baseline trên training data:

\[
MASE=
\frac{\operatorname{mean}|y-\hat y|}
{\frac{1}{T-m}\sum_{t=m+1}^{T}|y_t-y_{t-m}|}.
\]

Với m=1 là naive non-seasonal; với m là seasonal period. MASE nhỏ hơn 1 nghĩa là model tốt hơn naive scale reference theo cách tính đã chọn. Nếu denominator bằng zero, metric không xác định; phải báo riêng thay vì chia cho số rất nhỏ.

### 20.4. Tổng hợp folds

Báo:
- Metric mỗi fold.
- Mean/median qua folds.
- Dispersion hoặc confidence interval phù hợp.
- Metric theo từng horizon.
- Metric theo series nếu panel.
- Baseline-relative improvement.

Forecast windows chồng lấp làm errors phụ thuộc nhau. Bootstrap hoặc confidence interval nên resample theo time blocks, series hoặc fold phù hợp, không mặc định mọi horizon-instance độc lập.

## 21. So sánh công bằng giữa các kiến trúc

Giữ nhất quán:
- Forecast origins và target windows.
- Lookback và horizon.
- Feature availability.
- Preprocessing policy.
- Train/inner-validation/outer-evaluation splits.
- Metric và inverse scaling.
- Seeds và số lần chạy.
- Model selection rule.

Có thể cho từng model hyperparameters khác nhau, nhưng cần:
- Ngân sách trial tương đương hoặc công bố khác biệt.
- Cùng giới hạn compute/tuning.
- Cùng early-stopping rule.
- Báo parameter count và training time.
- Lưu best validation checkpoint theo cùng policy.

Không nên chỉ so best score của một seed cho model A với mean của nhiều seeds cho model B.

### 21.1. Capacity-controlled và best-feasible comparisons

Có thể làm hai bảng:
- Capacity-controlled: số tham số gần nhau để quan sát khác biệt inductive bias.
- Best-feasible: cấu hình tốt nhất của từng kiến trúc trong cùng deployment budget.

Hai cách trả lời câu hỏi khác nhau và bổ sung cho nhau.

### 21.2. Ablations

Một số ablation hữu ích:
- Lookback ngắn vs dài.
- Chỉ target history vs target + covariates.
- Không calendar features vs có calendar features.
- Expanding vs rolling training window.
- Direct multi-horizon vs recursive forecast.
- GRU hidden size/depth.
- TCN receptive field/dilation.
- Transformer context length/heads.
- MLP width/depth.
- Loss MSE vs MAE/Huber nếu phù hợp.

Chỉ thay một nhóm yếu tố mỗi lần nếu mục tiêu là xác định nguyên nhân.

## 22. Phân tích lỗi

Không chỉ xếp hạng model bằng một scalar score.

Phân tích:
- Error theo forecast horizon.
- Error theo giờ/ngày/tuần hoặc mùa.
- Error khi target tăng/giảm nhanh.
- Error trong peak periods.
- Error trên missing/noisy data.
- Error theo series.
- Error sau regime changes.

### 22.1. Residual patterns

Residual:

\[
e_{t,h}=y_{t+h}-\hat y_{t,h}.
\]

Nếu residual còn seasonality rõ, model có thể chưa học được chu kỳ. Nếu residual có bias dương/âm, model có thể systematically underforecast/overforecast.

### 22.2. Forecast plots

Vẽ:
- Actual và forecast cho từng fold.
- Nhiều horizons trên cùng timeline.
- Residual theo thời gian.
- Error theo horizon.
- Prediction intervals nếu model có uncertainty output.

Chọn các đoạn đại diện và cả failure cases; không chỉ chọn ví dụ model dự báo đẹp.

### 22.3. Prediction intervals

Nếu ứng dụng cần uncertainty, có thể mở rộng sang quantile regression hoặc conformal prediction. Đánh giá:
- Coverage.
- Interval width.
- Coverage theo horizon.
- Calibration theo regime.

Một point forecast tốt không tự bảo đảm prediction interval được calibration.

## 23. Hiệu quả triển khai

Đo cả chất lượng và chi phí:
- Training wall-clock và accelerator-hours.
- Parameter count và checkpoint size.
- Inference latency p50/p95.
- Throughput windows/s.
- Peak memory.
- Preprocessing/window creation time.

MLP thường có forward dense đơn giản. GRU có tuần tự theo time dimension. TCN có convolutional kernels. Transformer có attention memory/compute tăng theo lookback trong encoder dense. Nhưng kết quả thực tế phụ thuộc hardware, batch size, compiler và implementation.

Benchmark model-only và end-to-end riêng. Với pipeline online, tính cả feature retrieval, resampling, scaling và postprocessing.

## 24. Ví dụ benchmark inference

~~~python
import time
import numpy as np
import torch


def benchmark_model(model, sample_x, device, warmup=20, repeats=100):
    model = model.to(device).eval()
    sample_x = sample_x.to(device)

    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(sample_x)

        if device.type == "cuda":
            torch.cuda.synchronize()

        timings_ms = []
        for _ in range(repeats):
            start = time.perf_counter()
            _ = model(sample_x)

            if device.type == "cuda":
                torch.cuda.synchronize()

            timings_ms.append((time.perf_counter() - start) * 1000.0)

    return {
        "p50_ms": float(np.percentile(timings_ms, 50)),
        "p95_ms": float(np.percentile(timings_ms, 95)),
        "mean_ms": float(np.mean(timings_ms)),
    }
~~~

Benchmark này đo model forward với một batch cố định. Để đo production cost, phải thêm queueing, preprocessing, data transfer và workload concurrency tương ứng. CUDA synchronization làm timing rõ hơn nhưng cũng có overhead; giữ cùng protocol giữa các models.

## 25. Tổ chức thí nghiệm và lưu kết quả

Một cấu trúc output gợi ý:

- experiment_config.yaml
- data_manifest.json
- fold_metrics.csv
- horizon_metrics.csv
- predictions/
- checkpoints/
- learning_curves/
- latency_benchmarks.csv
- plots/
- report.md

Mỗi prediction record nên gắn:
- Model name/version.
- Fold/cutoff.
- Series ID.
- Forecast origin.
- Horizon index.
- Actual và predicted value.
- Target timestamp.
- Seed/checkpoint.

Không ghi đè kết quả giữa các seeds hoặc folds. Dùng experiment ID và config hash để truy vết.

### 25.1. Bảng kết quả cuối

| Model | Mean MAE | Mean RMSE | MASE | p95 latency | Peak memory | Params |
|---|---:|---:|---:|---:|---:|---:|
| Last-value | ... | ... | ... | ... | ... | — |
| Seasonal-naive | ... | ... | ... | ... | ... | — |
| Ridge | ... | ... | ... | ... | ... | ... |
| MLP | ... | ... | ... | ... | ... | ... |
| GRU | ... | ... | ... | ... | ... | ... |
| TCN | ... | ... | ... | ... | ... | ... |
| Transformer | ... | ... | ... | ... | ... | ... |

Thêm bảng metric theo horizon và fold. Không điền số minh họa như thể là kết quả chạy thực nghiệm; bảng chỉ được hoàn thiện sau khi pipeline chạy trên dataset thực.

## 26. Kế hoạch thực hiện dự án

### Giai đoạn 1 — Khám phá và xác định dữ liệu

- Chọn dataset và xác minh quyền sử dụng.
- Xác định timestamp, target, covariates và series IDs.
- Chọn tần suất, lookback và horizon.
- Vẽ chuỗi, seasonality và missingness.
- Ghi workload contract.

### Giai đoạn 2 — Xây dựng protocol

- Chọn outer cutoffs.
- Xác định expanding/rolling window.
- Tạo inner validation.
- Xác định forecast origins và stride.
- Khóa metrics và leakage controls.

### Giai đoạn 3 — Baselines

- Last-value.
- Seasonal-naive.
- Ridge/linear.
- Kiểm tra window alignment và inverse transform.

### Giai đoạn 4 — Neural models

- MLP.
- GRU.
- TCN.
- Transformer encoder.
- Dùng cùng data loaders và output contract.

### Giai đoạn 5 — Rolling backtest

- Fit preprocessing trong từng fold.
- Train từng model với seeds đã định.
- Tạo forecasts ở cùng origins.
- Lưu predictions và fold metrics.
- Không dùng outer evaluation để tune.

### Giai đoạn 6 — Phân tích

- Metric theo horizon/fold/series.
- Residual and failure slices.
- Learning curves.
- Latency/memory.
- Pareto quality-cost view.

### Giai đoạn 7 — Báo cáo

- Ghi data/protocol/model configs.
- Báo kết quả và uncertainty.
- Nêu hạn chế và failure cases.
- Chọn operating point theo constraints.
- Lưu code, manifests và artifacts.

## 27. Tiêu chí hoàn thành và rubric

Dự án được xem là hoàn thành khi:

| Hạng mục | Bằng chứng cần nộp |
|---|---|
| Data audit | Data dictionary, missingness, frequency và plots |
| Forecast contract | Target, L, H, origins và output shape |
| Leakage control | Temporal split và fold-safe preprocessing |
| Baselines | Naive, seasonal-naive và Ridge |
| Neural models | Ít nhất MLP, GRU và một trong TCN/Transformer; khuyến nghị chạy cả hai |
| Rolling backtest | Nhiều cutoffs, cùng origins và fold metrics |
| Metrics | MAE/RMSE cùng horizon-specific results |
| Reproducibility | Seeds, configs, versions và saved predictions |
| Cost analysis | Latency, memory và training cost |
| Interpretation | Failure analysis, trade-offs và limitations |

Rubric gợi ý:
- 20%: dữ liệu và leakage controls.
- 20%: rolling backtest đúng.
- 20%: baseline và kiến trúc được triển khai.
- 20%: metrics, thống kê và cost analysis.
- 20%: báo cáo, tái lập và diễn giải.

## 28. Bài tập tự kiểm tra

### Bài 1 — Window construction

Cho L=5, H=3 và forecast origin t=10.

1. Input indices là những index nào?
2. Target indices là những index nào?
3. Vì sao không được đưa y tại t+1 vào input?

### Bài 2 — Rolling-origin split

Cutoff c=100, lookback L=24, horizon H=6.

1. Training origin lớn nhất là bao nhiêu nếu target window phải kết thúc không muộn hơn c?
2. Forecast origin đầu tiên sau cutoff là gì?
3. Vì sao random split trên các windows có thể gây leakage?

### Bài 3 — Seasonal naive

Chuỗi hourly có season length m=24. Lịch sử cuối là các giá trị từ index 0 đến 99.

1. Forecast cho h=1 lấy giá trị lịch sử ở index nào?
2. Forecast cho h=25 lấy giá trị nào?
3. Vì sao cần xác nhận seasonality trước khi chọn m=24?

### Bài 4 — Fit scaler

Bạn fit StandardScaler trên toàn bộ timeline trước khi tạo folds.

1. Vấn đề gì xảy ra?
2. Scaler cần fit trên phần nào của mỗi fold?
3. Vì sao validation/test chỉ được transform bằng scaler đã fit?

### Bài 5 — Chọn kiến trúc

Dữ liệu chỉ có 600 điểm, seasonality tuần mạnh và seasonal-naive đã tốt.

1. Có nên bắt đầu bằng Transformer lớn không?
2. Đề xuất baseline/model progression.
3. Bằng chứng nào cho thấy model phức tạp đáng dùng?

### Bài 6 — Horizon metrics

Model A tốt hơn model B ở h=1..3 nhưng kém hơn ở h=18..24.

1. Vì sao mean MAE toàn horizon có thể che khuất khác biệt?
2. Cần báo những bảng/plot nào?
3. Model nào phù hợp phụ thuộc yêu cầu nào?

### Bài 7 — Overlapping forecasts

Bạn dự báo horizon 24 mỗi giờ, stride=1.

1. Các target windows có chồng lấp không?
2. Điều này ảnh hưởng thế nào đến uncertainty estimates?
3. Khi nào chọn stride=24?

### Bài 8 — Expanding hay rolling window

Dữ liệu có regime change rõ rệt sau một sự kiện vận hành.

1. Expanding window có ưu/nhược điểm gì?
2. Rolling window có thể giúp gì?
3. Thiết kế ablation nào để so sánh?

### Bài 9 — So sánh cost

Transformer giảm MAE 3% so với GRU nhưng p95 latency tăng gấp đôi và memory tăng 2,5 lần.

1. Có thể kết luận Transformer tốt hơn không?
2. Cần biết thêm constraints nào?
3. Cách trình bày trade-off phù hợp là gì?

### Bài 10 — Thiết kế dự án

Hãy viết protocol cho một dataset chuỗi thời gian thực tế gồm:
- Target, frequency, L, H.
- Feature availability.
- Baselines và neural architectures.
- Outer rolling cutoffs và inner validation.
- Fold-safe scaling/imputation.
- Metrics theo horizon.
- Multi-seed plan.
- Cost benchmark.
- Leakage checks.
- Model selection rule.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Input là indices 6, 7, 8, 9, 10. Target là 11, 12, 13. Giá trị y tại t+1 chưa biết ở forecast origin t; đưa vào input là dùng dữ liệu tương lai.

**Bài 2.** Training origin lớn nhất là c-H=94 vì target cuối tại origin+6 phải không vượt 100. Forecast origin đầu tiên là 100, với input lịch sử kết thúc tại 100 và target bắt đầu 101. Random split có thể đưa windows có target tương lai vào train trong khi windows thời gian trước đó nằm ở test.

**Bài 3.** h=1 lấy history index 100-24=76. h=25 lặp chu kỳ nên lấy index 100-24+0=76. Cần xác nhận chu kỳ thực tế, timezone, ngày làm việc/nghỉ và thay đổi seasonality; chu kỳ 24 không phù hợp mọi chuỗi hourly.

**Bài 4.** Scaler nhìn thấy phân phối tương lai, gây leakage qua mean/variance. Fit trên training interval của fold. Validation/test chỉ transform bằng tham số đó để mô phỏng việc dự báo với thống kê đã học từ quá khứ.

**Bài 5.** Không nên mặc định bắt đầu bằng Transformer lớn. Bắt đầu bằng last-value, seasonal-naive, Ridge rồi MLP/GRU nhỏ. Chỉ dùng model phức tạp nếu rolling folds cho thấy cải thiện ổn định đủ lớn so với cost và không chỉ thắng ở một fold.

**Bài 6.** Mean MAE có thể che trade-off theo horizon. Báo MAE/RMSE từng horizon, plot error-vs-horizon và metric theo fold. Chọn theo forecast horizon mà ứng dụng cần và chi phí sai số ở mỗi bước.

**Bài 7.** Có, target windows chồng lấp mạnh. Errors tương quan nên không xem mọi forecast instance là độc lập khi tính confidence intervals. Stride=24 phù hợp khi muốn các forecast blocks không chồng lấp hoặc deployment chỉ phát forecast mỗi ngày.

**Bài 8.** Expanding window tận dụng nhiều dữ liệu nhưng có thể giữ regime cũ không còn đại diện. Rolling window tập trung dữ liệu gần đây nhưng giảm sample size và có thể bỏ mất chu kỳ dài. So sánh hai policy trên cùng cutoffs, cùng kiến trúc/tuning budget và metrics theo regime.

**Bài 9.** Chưa thể kết luận chỉ từ MAE. Cần biết quality threshold, latency SLO, memory budget, concurrency, hardware và request volume. Dùng Pareto plot hoặc bảng quality-latency-memory và chọn operating point theo constraints.

**Bài 10.** Protocol cần định nghĩa forecast origin và feature availability trước; outer folds mô phỏng tương lai, inner validation chọn hyperparameters; fit transforms theo từng fold; dùng naive/seasonal/Ridge/MLP/GRU/TCN/Transformer; báo metrics theo horizon, folds và seeds; đo p95 latency/memory/training cost; kiểm tra future covariates, target alignment và preprocessing leakage; khóa selection rule trước test.

## 29. Checklist trước khi kết luận mô hình forecasting tốt nhất

- [ ] Target, frequency, timezone, lookback và horizon được ghi.
- [ ] Input/output window alignment được kiểm tra bằng ví dụ index.
- [ ] Observed và known-future covariates được phân biệt.
- [ ] Không có feature nào dùng dữ liệu chưa sẵn có tại forecast origin.
- [ ] Naive, seasonal-naive và linear baselines đã chạy.
- [ ] Mọi kiến trúc dùng cùng forecast origins và target windows.
- [ ] Rolling-origin folds mô phỏng deployment.
- [ ] Outer evaluation không được dùng để tune hyperparameters.
- [ ] Scaler/imputer/encoder fit riêng trong training portion mỗi fold.
- [ ] Không có random split gây temporal leakage.
- [ ] Overlapping forecast origins được ghi rõ.
- [ ] Metric được inverse-transform về đơn vị gốc.
- [ ] MAE/RMSE và metric phù hợp được báo theo horizon.
- [ ] MASE denominator và seasonal period được định nghĩa.
- [ ] Nhiều folds/seeds được dùng và uncertainty diễn giải đúng.
- [ ] Error slices theo series, regime và seasonality được kiểm tra.
- [ ] Residual plots và failure cases được lưu.
- [ ] Parameter count, training time, latency và memory được báo.
- [ ] Benchmark dùng cùng hardware, batch và precision.
- [ ] Predictions gắn origin, target timestamp, fold và model version.
- [ ] Dataset source, license, manifest và preprocessing version được lưu.
- [ ] Kết luận nêu giới hạn, deployment assumptions và fallback.

## Kết luận

Dự báo chuỗi thời gian bằng nhiều kiến trúc chỉ có ý nghĩa khi mọi mô hình được đánh giá trên cùng forecast origins, target horizons và thông tin thực sự có sẵn tại thời điểm dự báo. Last-value, seasonal-naive và Ridge tạo mốc tham chiếu cần thiết trước khi so MLP, GRU, TCN và Transformer. Mỗi kiến trúc có inductive bias và chi phí khác nhau; không có lý do để mặc định mô hình phức tạp hơn sẽ tốt hơn.

Rolling-origin backtest mô phỏng việc huấn luyện trên quá khứ rồi dự báo tương lai qua nhiều cutoffs. Expanding window phù hợp khi lịch sử cũ vẫn hữu ích; rolling window có thể thích nghi tốt hơn với regime change. Trong từng fold, preprocessing phải chỉ fit trên dữ liệu train, outer evaluation không được dùng để chọn hyperparameters và future observed covariates không được lọt vào input.

Báo cáo cần giữ metric theo từng horizon, fold và series, đồng thời đo latency, memory và training cost. Khi forecast origins chồng lấp, phải xem xét sự phụ thuộc giữa errors trong phân tích uncertainty. Chọn mô hình cuối cùng theo yêu cầu ứng dụng và constraints triển khai, có lưu predictions, configs và data manifests để tái lập. Kết quả tốt là kết quả ổn định trên các giai đoạn tương lai đã kiểm tra và đáp ứng chi phí vận hành, không chỉ là một điểm số thấp nhất trên một split.
