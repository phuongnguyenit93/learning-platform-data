# So sánh RNN, TCN và Transformer cho dự báo chuỗi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định bài toán dự báo một bước, nhiều bước, đơn biến và đa biến.
2. Giải thích cách RNN/GRU/LSTM, Temporal Convolutional Network (TCN) và Transformer khai thác ngữ cảnh thời gian.
3. Tính receptive field của TCN theo kernel size và dilation.
4. Phân tích độ phức tạp tính toán, bộ nhớ và khả năng song song của ba kiến trúc.
5. Phân biệt direct multi-horizon forecasting với autoregressive forecasting và chọn cách tạo dự báo phù hợp.
6. Nhận biết leakage trong chia dữ liệu theo thời gian, chuẩn hóa, tạo cửa sổ và dùng biến ngoại sinh.
7. Xây dựng baseline PyTorch cho RNN, TCN và Transformer trên cùng định dạng dữ liệu.
8. Thiết kế backtesting và so sánh mô hình bằng MAE, RMSE, sMAPE, MASE cùng latency.

Bài thuộc chương **Chuỗi thời gian** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Dự báo chuỗi thời gian dùng các quan sát quá khứ và những biến ngoại sinh có sẵn tại thời điểm dự báo để ước lượng giá trị tương lai. RNN, TCN và Transformer có cách xử lý phụ thuộc thời gian khác nhau, vì vậy cần so sánh chúng trên cùng dữ liệu, cùng horizon và cùng quy trình đánh giá.

> **Ý chính:** RNN cập nhật trạng thái tuần tự; TCN dùng tích chập nhân quả và dilation để mở rộng receptive field; Transformer dùng attention để kết nối trực tiếp các vị trí trong cửa sổ lịch sử. Không có kiến trúc thắng trong mọi dữ liệu. Chất lượng còn phụ thuộc horizon, kích thước dữ liệu, seasonality, covariates, preprocessing và cách backtest.

## 1. Định nghĩa bài toán dự báo

Cho chuỗi quan sát theo thời gian:

\[
\mathbf{x}_1,\mathbf{x}_2,\ldots,\mathbf{x}_t,
\]

trong đó mỗi \(\mathbf{x}_t\in\mathbb{R}^{C}\) có thể chứa nhiều biến đo tại thời điểm \(t\). Mục tiêu là dự báo \(H\) bước tiếp theo:

\[
\boxed{
\hat{\mathbf{y}}_{t+1:t+H}
=f_\theta(\mathbf{x}_{t-L+1:t},\mathbf{u}_{t-L+1:t+H})
}
\]

Trong đó:

- \(L\): lookback/context length, số bước lịch sử được dùng làm đầu vào.
- \(H\): forecast horizon, số bước tương lai cần dự báo.
- \(C\): số biến đầu vào.
- \(\mathbf{u}\): biến ngoại sinh/covariates, nếu có.
- \(f_\theta\): mô hình có tham số \(\theta\).

Chỉ đưa vào mô hình những biến thực sự có thể biết tại thời điểm phát dự báo. Ví dụ, ngày trong tuần và lịch nghỉ tương lai thường đã biết; nhiệt độ thực tế ngày mai hoặc doanh số thực tế ngày mai thì chưa biết. Nếu dùng giá trị tương lai chưa tồn tại khi dự báo, kết quả đánh giá sẽ bị leakage.

### 1.1. Một bước và nhiều bước

- **One-step forecasting:** dự báo \(y_{t+1}\) từ lịch sử đến \(t\).
- **Multi-step forecasting:** dự báo cả vector \([y_{t+1},\ldots,y_{t+H}]\).
- **Direct forecasting:** một lần gọi mô hình tạo trực tiếp H giá trị.
- **Autoregressive forecasting:** dự báo bước kế tiếp, sau đó đưa dự báo đó vào đầu vào để tiếp tục sinh bước sau.

Direct forecasting tránh đưa lỗi dự báo trước vào đầu vào của bước tiếp theo, nhưng cần học ánh xạ tới nhiều horizon. Autoregressive forecasting linh hoạt về độ dài nhưng sai số có thể tích lũy qua các bước.

### 1.2. Đơn biến và đa biến

| Loại | Đầu vào | Đầu ra |
|---|---|---|
| Đơn biến | Một chuỗi mục tiêu | Một chuỗi tương lai |
| Đa biến | Nhiều chuỗi/covariates | Một hoặc nhiều biến mục tiêu |

Ví dụ dự báo nhu cầu điện có thể dùng lịch sử phụ tải, nhiệt độ, giờ trong ngày và ngày trong tuần. Nếu dự báo nhiều khu vực, mỗi khu vực có thể là một biến hoặc một chuỗi riêng.

## 2. Chuẩn bị dữ liệu và cửa sổ trượt

Một ví dụ dữ liệu supervised với lookback \(L=4\), horizon \(H=2\):

\[
X_i=[x_i,x_{i+1},x_{i+2},x_{i+3}],
\quad
Y_i=[y_{i+4},y_{i+5}].
\]

Các cửa sổ tiếp theo dịch một hoặc nhiều bước theo stride đã chọn.

~~~text
Thời gian:  t0  t1  t2  t3  t4  t5  t6  t7
Input 1:   [-----------]
Target 1:                  [---]
Input 2:       [-----------]
Target 2:                      [---]
~~~

### 2.1. Cấu trúc tensor

Với batch \(B\), lookback \(L\), số feature \(C\), horizon \(H\), số target \(D\):

\[
\boxed{X\in\mathbb{R}^{B\times L\times C},\quad
Y\in\mathbb{R}^{B\times H\times D}.}
\]

RNN và Transformer thường nhận tensor theo thứ tự batch, time, feature. Conv1d của PyTorch thường dùng batch, channel, time; TCN cần transpose đầu vào từ \([B,L,C]\) sang \([B,C,L]\).

### 2.2. Chia tập theo thứ tự thời gian

Không xáo trộn ngẫu nhiên toàn bộ timestamp rồi chia train/test như dữ liệu IID. Cách chia cơ bản:

1. Train: giai đoạn sớm nhất.
2. Validation: giai đoạn tiếp theo.
3. Test: giai đoạn muộn nhất.

Tạo tập cửa sổ theo **forecast origin**: target của cửa sổ train phải nằm hoàn toàn trong train; target validation phải nằm trong validation; target test phải nằm trong test. Input của validation/test được phép dùng lịch sử trước split boundary vì đó là dữ liệu đã quan sát tại forecast origin. Cửa sổ train không được dùng target thuộc validation/test.

### 2.3. Chuẩn hóa không gây leakage

Mean, standard deviation, min/max hoặc các tham số biến đổi phải được fit trên train. Sau đó dùng nguyên các tham số này để transform validation, test và dữ liệu triển khai.

Với chuỗi có xu hướng hoặc mùa vụ, cân nhắc:

- Scaling theo train toàn cục.
- Scaling theo từng series nếu deployment có đủ lịch sử để tính.
- Log/Box-Cox cho biến dương và phương sai tăng theo mức.
- Difference hoặc seasonal difference nếu phù hợp.

Không fit scaler riêng trên toàn bộ chuỗi trước khi chia thời gian, vì thống kê đó chứa thông tin từ tương lai.

## 3. RNN cho dự báo chuỗi

Recurrent Neural Network cập nhật hidden state theo từng bước:

\[
\boxed{
h_t=\phi(W_xx_t+W_hh_{t-1}+b).
}
\]

Hidden state \(h_t\) mang thông tin từ các bước trước. Mô hình có thể dùng hidden state cuối để dự báo horizon:

\[
\hat Y=g_\theta(h_t).
\]

### 3.1. Vanishing và exploding gradients

Khi backpropagation đi qua nhiều bước thời gian, gradient được nhân lặp qua các ma trận chuyển trạng thái. Gradient có thể giảm rất nhỏ (vanishing) hoặc tăng quá lớn (exploding), khiến việc học phụ thuộc dài hạn khó khăn.

Các biến thể phổ biến:

- **GRU:** dùng update/reset gates để điều tiết thông tin.
- **LSTM:** dùng cell state và input/forget/output gates.

GRU thường có ít cổng hơn LSTM; LSTM có trạng thái cell tách biệt. Không thể kết luận một loại luôn tốt hơn, cần thử trên dữ liệu cụ thể.

### 3.2. Ưu điểm

- Tự nhiên với chuỗi có thứ tự và trạng thái thay đổi theo thời gian.
- Có thể xử lý tuần tự hoặc streaming khi có trạng thái được giữ giữa các bước.
- GRU/LSTM có thể học phụ thuộc dài hơn vanilla RNN.
- Là baseline mạnh và thường dễ triển khai cho dữ liệu vừa/nhỏ.

### 3.3. Hạn chế

- Các bước thời gian phụ thuộc tuần tự, khó song song hóa theo chiều thời gian.
- Phụ thuộc dài có thể khó học dù dùng GRU/LSTM.
- Khi horizon dài, autoregressive rollout có thể tích lũy sai số.
- Hidden state nén lịch sử vào vector cố định trong nhiều kiến trúc đơn giản.

## 4. TCN: Temporal Convolutional Network

TCN xử lý chuỗi bằng các convolution theo thời gian. Để dự báo không nhìn thấy tương lai, convolution phải **causal**: đầu ra tại thời điểm \(t\) chỉ phụ thuộc đầu vào tại \(t\) và trước đó.

Với kernel size \(k\), dilation \(d\):

\[
\boxed{
z_t=\sum_{i=0}^{k-1}W_i x_{t-di}.
}
\]

Chỉ số \(t-di\) không vượt quá \(t\), nên phép tích chập nhân quả không dùng dữ liệu tương lai.

### 4.1. Causal convolution

Convolution thông thường có thể dùng padding hai phía và trộn thông tin từ vị trí tương lai vào đầu ra tại vị trí hiện tại. Causal convolution chỉ pad bên trái:

\[
\text{left padding}=d(k-1).
\]

Đầu ra giữ cùng độ dài nếu dùng đúng padding bên trái. Trong PyTorch có thể pad tường minh bằng F.pad trước Conv1d không padding.

### 4.2. Dilated convolution và receptive field

Dilation tạo khoảng cách giữa các kernel taps, giúp mở rộng vùng lịch sử mà không tăng số trọng số kernel. Với một convolution ở mỗi layer, kernel size \(k\), dilation lần lượt \(d_1,\ldots,d_M\):

\[
\boxed{
R=1+(k-1)\sum_{m=1}^{M}d_m.
}
\]

Nếu dilation tăng theo lũy thừa hai, ví dụ \(1,2,4,8\), receptive field tăng nhanh.

Với \(k=3\), bốn layer có dilation \(1,2,4,8\):

\[
R=1+2(1+2+4+8)=31\text{ bước}.
\]

Nếu mỗi residual block có hai convolution cùng dilation, receptive field của cấu trúc đó là:

\[
R=1+2(k-1)\sum_{m=1}^{M}d_m.
\]

Phải dùng công thức phù hợp số convolution thực tế trong mỗi block; không áp công thức một-convolution cho block hai-convolution.

### 4.3. Residual blocks

TCN thường dùng residual connection:

\[
y=F(x)+x,
\]

giúp gradient truyền qua nhiều block và hỗ trợ học mạng sâu. Nếu số channel đầu vào/đầu ra khác nhau, nhánh residual có thể cần projection 1x1 để khớp shape.

### 4.4. Ưu điểm và hạn chế

**Ưu điểm**

- Convolution song song trên nhiều vị trí thời gian trong một layer.
- Dilation mở rộng receptive field hiệu quả.
- Causal structure phù hợp streaming và dự báo nhân quả.
- Có thể huấn luyện ổn định với residual blocks.

**Hạn chế**

- Receptive field hữu hạn; phải thiết kế đủ lớn cho chu kỳ/horizon cần học.
- Quan hệ xa hơn receptive field không được kết nối trực tiếp.
- Cần chọn kernel, dilation, số block và channel.
- Padding, stride và alignment phải được xử lý cẩn thận.

## 5. Transformer cho dự báo chuỗi thời gian

Transformer dùng self-attention để mỗi vị trí có thể kết hợp thông tin từ các vị trí khác trong context:

\[
Q=XW_Q,\quad K=XW_K,\quad V=XW_V,
\]

\[
\boxed{
\operatorname{Attention}(Q,K,V)=
\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}+M
\right)V.
}
\]

\(M\) là attention mask nếu cần chặn các vị trí không được phép nhìn thấy.

### 5.1. Positional information

Attention tự thân không biết thứ tự thời gian. Cần đưa thông tin vị trí vào biểu diễn, ví dụ:

- Sinusoidal positional encoding.
- Learned positional embedding.
- Relative position bias hoặc rotary positional embedding.
- Temporal features như giờ, ngày trong tuần, tháng, ngày lễ.

Với dữ liệu có lịch, calendar features thường bổ sung tín hiệu mùa vụ hữu ích bên cạnh positional encoding.

### 5.2. Causal mask có phải lúc nào cũng cần?

Không. Nếu mô hình nhận **chỉ cửa sổ lịch sử đã quan sát** \([t-L+1,\ldots,t]\) rồi dự báo tương lai bằng một prediction head, encoder self-attention có thể nhìn mọi vị trí trong cửa sổ đó vì tất cả đều đã biết tại forecast origin.

Nếu mô hình dự đoán token/giá trị tại từng vị trí và đầu ra vị trí \(i\) không được nhìn đầu vào ở vị trí tương lai \(j>i\), cần causal mask. Nếu decoder nhận future query tokens, phải bảo đảm query chỉ truy cập thông tin hợp lệ, chẳng hạn known future covariates.

Điểm quan trọng là **không đưa target tương lai vào phần input có thể được attention đọc**. Mask không sửa được một pipeline đã vô tình đưa dữ liệu tương lai vào feature.

### 5.3. Ưu điểm

- Attention kết nối trực tiếp các vị trí trong context.
- Có thể song song hóa việc tính biểu diễn các vị trí trong cửa sổ.
- Hỗ trợ kết hợp nhiều loại covariates và positional/time features.
- Linh hoạt với encoder, decoder hoặc encoder-decoder.

### 5.4. Hạn chế

- Self-attention chuẩn có chi phí theo bình phương độ dài context.
- Cần positional/time encoding phù hợp.
- Có thể cần nhiều dữ liệu và regularization để tránh overfit.
- Context dài làm tăng memory và latency; attention không tự đảm bảo extrapolate xu hướng/mùa vụ.

## 6. So sánh RNN, TCN và Transformer

| Tiêu chí | RNN/GRU/LSTM | TCN | Transformer |
|---|---|---|---|
| Cơ chế | Trạng thái tuần tự | Causal convolution | Self-attention |
| Phụ thuộc thời gian | Qua hidden state | Trong receptive field | Kết nối vị trí trong context |
| Song song theo time | Hạn chế | Tốt trong từng layer | Tốt trong từng layer |
| Phạm vi lịch sử | Tóm tắt qua state | Receptive field hữu hạn | Context được attention truy cập |
| Chi phí attention | Không có | Không có | Thường O(L²d) cho self-attention |
| Streaming | Tự nhiên với state | Có thể dùng causal conv/cache | Có thể dùng causal attention/KV cache |
| Thiết kế quan trọng | Hidden size, gates | Kernel, dilation, channels | d_model, heads, layers, context |
| Rủi ro | Gradient dài hạn, rollout | Receptive field thiếu | O(L²), overfit, position design |

Không nên chọn mô hình chỉ theo độ mới của kiến trúc. Với chuỗi ngắn và dữ liệu ít, GRU hoặc TCN nhỏ có thể cạnh tranh tốt. Với nhiều biến và quan hệ dài trong context đủ dữ liệu, Transformer có thể hữu ích. TCN phù hợp khi muốn convolution nhân quả, receptive field có thể kiểm soát và khả năng song song tốt.

## 7. Độ phức tạp tính toán và bộ nhớ

Gọi:

- \(L\): context length.
- \(d\): hidden/model dimension.
- \(k\): kernel size.
- \(M\): số convolution layers.
- \(d_{\mathrm{ff}}\): feed-forward dimension.

### 7.1. RNN

RNN xử lý \(L\) bước tuần tự. Với hidden size \(d\), các phép nhân ma trận trong một layer thường có chi phí xấp xỉ theo \(L d^2\) (bỏ qua input dimension và số gate). Thời gian thực tế còn phụ thuộc kernel fused, batch size và phần cứng.

### 7.2. TCN

Một convolution 1D có chi phí xấp xỉ:

\[
O(L\,k\,d_{\mathrm{in}}d_{\mathrm{out}}).
\]

Với số layer cố định, chi phí tăng gần tuyến tính theo context length \(L\). Dilation mở rộng receptive field mà không làm tăng số kernel taps.

### 7.3. Transformer

Self-attention chuẩn có chi phí tính attention scores và weighted values xấp xỉ:

\[
O(L^2d),
\]

và attention matrix có kích thước theo \(L^2\) cho mỗi head/batch. Projection và feed-forward còn có chi phí theo \(L d^2\) và \(L d d_{\mathrm{ff}}\).

FlashAttention và các kernel tối ưu có thể giảm memory traffic/lưu trữ trung gian, nhưng không biến self-attention dense thành phép tính tuyến tính theo L về mặt số phép toán.

### 7.4. Bảng chọn nhanh

| Điều kiện | Kiến trúc nên đưa vào thử nghiệm sớm |
|---|---|
| Dataset nhỏ, chuỗi ngắn/vừa, baseline gọn | GRU/LSTM |
| Cần causal receptive field và convolution song song | TCN |
| Nhiều covariates, context dài, đủ dữ liệu/compute | Transformer |
| Streaming với trạng thái cập nhật liên tục | RNN hoặc TCN causal; Transformer có cache nếu hệ thống hỗ trợ |
| Context rất dài và memory hạn chế | TCN hoặc biến thể attention hiệu quả, kèm baseline đơn giản |

Đây là gợi ý chọn ứng viên, không phải kết luận thay cho backtesting.

## 8. Direct và autoregressive multi-step forecasting

### 8.1. Direct multi-horizon

Mô hình nhận context và xuất cùng lúc \(H\times D\) giá trị:

\[
\hat Y=f_\theta(X)\in\mathbb R^{H\times D}.
\]

Ưu điểm:

- Không phải đưa dự báo của bước trước trở lại input.
- Không tích lũy sai số rollout theo cách autoregressive.
- Dễ vector hóa và tính loss trên toàn horizon.

Hạn chế:

- Output head phải dự đoán toàn bộ horizon.
- Các horizon có thể được học chưa đồng đều.
- Cần chọn loss/weighting phù hợp theo bước dự báo.

### 8.2. Autoregressive

Mô hình dự báo từng bước:

\[
\hat y_{t+1}=f_\theta(X_t),\quad
\hat y_{t+2}=f_\theta(X_t,\hat y_{t+1}),\ldots
\]

Ưu điểm là dùng một bộ dự báo one-step và có thể sinh horizon linh hoạt. Nhược điểm là sai số ở bước trước trở thành input cho bước sau; khi train bằng ground truth nhưng inference bằng dự báo, có thể xuất hiện exposure mismatch.

### 8.3. Teacher forcing và rollout

Trong autoregressive training, teacher forcing dùng giá trị thật của bước trước làm input cho bước tiếp theo. Khi inference, mô hình chỉ có dự báo của chính nó. Sai khác này có thể khiến lỗi tích lũy. Đánh giá phải mô phỏng đúng cách rollout khi triển khai, không chỉ đo one-step validation.

## 9. Biến ngoại sinh và thông tin lịch

Dự báo chuỗi thường được cải thiện nhờ covariates:

- Known future: giờ trong ngày, thứ trong tuần, lịch nghỉ đã công bố.
- Observed past: nhiệt độ đo được, traffic đã ghi nhận, tồn kho quá khứ.
- Forecast covariates: dự báo thời tiết do hệ thống khác cung cấp, kèm thời điểm phát hành và lead time.

Phải dùng đúng phiên bản thông tin có sẵn tại forecast origin. Ví dụ, nếu dự báo doanh số ngày mai bằng dự báo thời tiết, dùng bản dự báo thời tiết được phát hành trước thời điểm dự báo; không dùng nhiệt độ thực đo ngày mai.

### 9.1. Missing values và irregular timestamps

- Điền thiếu phải dựa trên thông tin có sẵn tại thời điểm dự báo.
- Không forward-fill ngược từ tương lai.
- Nếu timestamp không đều, cân nhắc resample hoặc đưa delta-time vào feature.
- Cần ghi timezone, daylight saving (nếu có) và quy ước thời gian.

RNN/TCN/Transformer chuẩn thường giả định bước thời gian có ý nghĩa tương đối đều. Dữ liệu không đều có thể cần tiền xử lý hoặc kiến trúc chuyên biệt.

## 10. PyTorch: tạo cửa sổ train

Ví dụ dưới đây giả định dữ liệu đã được sắp xếp theo thời gian, không có missing values và có shape [N, C]. Việc chia train/validation/test và fit scaler phải được thực hiện trước khi tạo cửa sổ thuộc từng split theo forecast origin.

~~~python
import torch
from torch.utils.data import Dataset


class WindowDataset(Dataset):
    def __init__(
        self, values, forecast_origins, lookback, horizon, target_columns
    ):
        # values: [N, C], theo thứ tự thời gian và đã transform bằng
        # scaler fit trên train. Origin là index bắt đầu của target.
        self.values = torch.as_tensor(values, dtype=torch.float32)
        self.origins = [int(origin) for origin in forecast_origins]
        self.lookback = lookback
        self.horizon = horizon
        self.target_columns = target_columns

        if self.values.ndim != 2:
            raise ValueError("values phải có shape [N, C]")
        if lookback < 1 or horizon < 1:
            raise ValueError("lookback và horizon phải >= 1")
        if not self.origins:
            raise ValueError("forecast_origins không được rỗng")
        for origin in self.origins:
            if origin < lookback or origin + horizon > len(self.values):
                raise ValueError("forecast origin không đủ input/target")

    def __len__(self):
        return len(self.origins)

    def __getitem__(self, index):
        origin = self.origins[index]
        x = self.values[origin - self.lookback:origin]
        y = self.values[
            origin:origin + self.horizon
        ][:, self.target_columns]
        return x, y
~~~

Với mỗi batch, x có shape [B, L, C] và y có shape [B, H, D]. values có thể chứa phần lịch sử trước split boundary để tạo context; forecast_origins phải được chọn sao cho toàn bộ target window thuộc split cần đánh giá. Không đưa target của validation/test vào danh sách origin dùng để train.

## 11. PyTorch: GRU forecaster

Mô hình GRU sau dùng hidden state cuối để dự báo trực tiếp toàn horizon. Đầu vào x có shape [B, L, C], đầu ra [B, H, D].

~~~python
import torch
from torch import nn


class GRUForecaster(nn.Module):
    def __init__(
        self,
        input_size,
        hidden_size,
        horizon,
        target_size,
        num_layers=2,
        dropout=0.1,
    ):
        super().__init__()
        self.horizon = horizon
        self.target_size = target_size
        self.gru = nn.GRU(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.head = nn.Linear(hidden_size, horizon * target_size)

    def forward(self, x):
        _, hidden = self.gru(x)
        last_hidden = hidden[-1]
        forecast = self.head(last_hidden)
        return forecast.view(
            x.size(0), self.horizon, self.target_size
        )
~~~

Đây là direct multi-horizon baseline. Một lựa chọn khác là dùng output ở mọi bước, attention trên hidden states hoặc autoregressive decoder. Nếu dữ liệu có covariates tương lai, có thể đưa chúng vào prediction head/decoder nhưng phải bảo đảm chúng thật sự đã biết.

## 12. PyTorch: TCN causal forecaster

Block dưới đây có một causal convolution với dilation, GELU, dropout và residual projection. Padding chỉ thêm ở bên trái nên output tại thời điểm t không nhìn thấy input tương lai.

~~~python
import torch
import torch.nn.functional as F
from torch import nn


class CausalConvBlock(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size, dilation):
        super().__init__()
        self.left_padding = dilation * (kernel_size - 1)
        self.conv = nn.Conv1d(
            in_channels,
            out_channels,
            kernel_size=kernel_size,
            dilation=dilation,
            padding=0,
        )
        self.activation = nn.GELU()
        self.dropout = nn.Dropout(0.1)
        self.residual = (
            nn.Identity()
            if in_channels == out_channels
            else nn.Conv1d(in_channels, out_channels, kernel_size=1)
        )

    def forward(self, x):
        # x: [B, C, L]
        z = F.pad(x, (self.left_padding, 0))
        z = self.conv(z)
        z = self.dropout(self.activation(z))
        return self.activation(z + self.residual(x))


class TCNForecaster(nn.Module):
    def __init__(
        self,
        input_size,
        channels,
        kernel_size,
        horizon,
        target_size,
    ):
        super().__init__()
        blocks = []
        in_channels = input_size
        for layer_index, out_channels in enumerate(channels):
            dilation = 2 ** layer_index
            blocks.append(CausalConvBlock(
                in_channels, out_channels, kernel_size, dilation
            ))
            in_channels = out_channels
        self.network = nn.Sequential(*blocks)
        self.head = nn.Linear(in_channels, horizon * target_size)
        self.horizon = horizon
        self.target_size = target_size

    def forward(self, x):
        # [B, L, C] -> [B, C, L]
        z = self.network(x.transpose(1, 2))
        last = z[:, :, -1]
        forecast = self.head(last)
        return forecast.view(
            x.size(0), self.horizon, self.target_size
        )
~~~

Với channels có M phần tử, dilation là \(1,2,4,\ldots,2^{M-1}\). Do mỗi block trong code chỉ có một convolution:

\[
R=1+(k-1)\sum_{m=0}^{M-1}2^m.
\]

Nếu tăng số convolution trong mỗi block, receptive field phải tính lại theo tổng dilation của từng convolution. Lookback thực tế cũng phải đủ dài để cung cấp R bước lịch sử nếu muốn tận dụng toàn bộ receptive field.

## 13. PyTorch: Transformer encoder forecaster

Mô hình sau dùng Transformer encoder trên cửa sổ lịch sử và lấy biểu diễn tại vị trí cuối để dự báo trực tiếp H bước. Vì input chỉ gồm dữ liệu quá khứ đã biết, encoder self-attention không cần causal mask theo thời gian trong ví dụ này.

~~~python
import torch
from torch import nn


class TransformerForecaster(nn.Module):
    def __init__(
        self,
        input_size,
        d_model,
        nhead,
        num_layers,
        dim_feedforward,
        max_context,
        horizon,
        target_size,
        dropout=0.1,
    ):
        super().__init__()
        if d_model % nhead != 0:
            raise ValueError("d_model phải chia hết cho nhead")

        self.input_projection = nn.Linear(input_size, d_model)
        self.position = nn.Parameter(
            torch.zeros(1, max_context, d_model)
        )
        nn.init.normal_(self.position, mean=0.0, std=0.02)
        layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=dim_feedforward,
            dropout=dropout,
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(layer, num_layers)
        self.head = nn.Linear(d_model, horizon * target_size)
        self.max_context = max_context
        self.horizon = horizon
        self.target_size = target_size

    def forward(self, x):
        # x: [B, L, C], chỉ chứa lịch sử đã quan sát
        length = x.size(1)
        if length > self.max_context:
            raise ValueError("context dài hơn max_context")

        z = self.input_projection(x)
        z = z + self.position[:, :length]
        z = self.encoder(z)
        forecast = self.head(z[:, -1])
        return forecast.view(
            x.size(0), self.horizon, self.target_size
        )
~~~

Nếu padding các chuỗi lịch sử có độ dài khác nhau trong cùng batch, cần truyền src_key_padding_mask để attention bỏ qua vị trí padding. Nếu đưa future target tokens vào decoder, phải thiết kế mask và input theo forecast origin để không cho phép nhìn target chưa biết.

## 14. Huấn luyện ba kiến trúc trên cùng protocol

Với direct forecasting, có thể dùng MAE:

\[
\mathcal L_{\mathrm{MAE}}=
\frac{1}{BHD}\sum_{b=1}^{B}\sum_{h=1}^{H}\sum_{d=1}^{D}
|y_{b,h,d}-\hat y_{b,h,d}|.
\]

Hoặc MSE:

\[
\mathcal L_{\mathrm{MSE}}=
\frac{1}{BHD}\sum_{b,h,d}
(y_{b,h,d}-\hat y_{b,h,d})^2.
\]

MAE ít nhạy với outlier hơn MSE; MSE phạt lỗi lớn mạnh hơn. Chọn loss theo mục tiêu và phân phối sai số.

~~~python
import torch
from torch import nn


def train_one_epoch(model, loader, optimizer, device):
    model.train()
    criterion = nn.MSELoss()
    total_loss = 0.0
    total_items = 0

    for x, y in loader:
        x = x.to(device)
        y = y.to(device)

        optimizer.zero_grad(set_to_none=True)
        prediction = model(x)
        loss = criterion(prediction, y)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()

        batch_size = x.size(0)
        total_loss += loss.detach().item() * batch_size
        total_items += batch_size

    return total_loss / max(total_items, 1)
~~~

Để so sánh công bằng:

- Dùng cùng input features, target variables, lookback và horizon.
- Dùng cùng temporal split và scaler fit trên train.
- Chọn learning rate, dropout, hidden size và số layer bằng validation với ngân sách tuning tương đương.
- Lưu seed, số tham số, thời gian train, peak memory và latency inference.
- Dùng cùng tiêu chí early stopping/checkpoint selection.

Không bắt buộc ba kiến trúc dùng số tham số bằng nhau, nhưng cần báo số tham số và compute để người đọc hiểu trade-off.

## 15. Metric đánh giá dự báo

### 15.1. MAE

\[
\boxed{
\mathrm{MAE}=\frac{1}{N}\sum_{i=1}^{N}|y_i-\hat y_i|.
}
\]

MAE cùng đơn vị với target và dễ diễn giải.

### 15.2. RMSE

\[
\boxed{
\mathrm{RMSE}=
\sqrt{\frac{1}{N}\sum_{i=1}^{N}(y_i-\hat y_i)^2}.
}
\]

RMSE nhạy hơn với sai số lớn.

### 15.3. sMAPE

Một dạng sMAPE thường dùng:

\[
\boxed{
\mathrm{sMAPE}=
\frac{100\%}{N}\sum_{i=1}^{N}
\frac{2|y_i-\hat y_i|}
{|y_i|+|\hat y_i|+\epsilon}.
}
\]

\(\epsilon\) tránh chia cho 0. Các thư viện có thể dùng biến thể khác nhau, nên phải ghi rõ công thức.

### 15.4. MASE

MASE chuẩn hóa MAE theo sai số của seasonal-naive hoặc naive baseline trên train. Với chu kỳ mùa vụ \(m\):

\[
\boxed{
\mathrm{MASE}=
\frac{
\frac{1}{N}\sum_i|y_i-\hat y_i|
}{
\frac{1}{T-m}\sum_{t=m+1}^{T}|y_t-y_{t-m}|
}.
}
\]

Mẫu số được tính trên train. MASE nhỏ hơn 1 nghĩa là MAE của mô hình thấp hơn sai số seasonal-naive tham chiếu trên train theo định nghĩa này. Nếu mẫu số bằng 0, cần báo không xác định hoặc dùng quy tắc xử lý được công bố.

### 15.5. Đánh giá theo horizon

Không chỉ báo một metric trung bình cho toàn bộ H bước. Nên báo:

- MAE/RMSE tại từng lead time.
- Trung bình trên toàn horizon.
- Theo từng series hoặc nhóm series.
- Theo mùa, ngày thường/cuối tuần hoặc chế độ vận hành.

Một mô hình có thể tốt ở horizon ngắn nhưng kém ở horizon xa. Phân tích theo lead time giúp nhận ra sai số tăng theo thời gian.

## 16. Backtesting và baseline

Một lần chia train/validation/test có thể không đại diện khi chuỗi có mùa vụ hoặc chế độ thay đổi. **Rolling-origin evaluation** lặp lại dự báo tại nhiều mốc thời gian:

1. Chọn forecast origin \(t_1\), train chỉ dùng dữ liệu trước \(t_1\), dự báo \(t_1+1:t_1+H\).
2. Dịch origin tới \(t_2\), cập nhật train theo quy tắc đã định và dự báo horizon tiếp theo.
3. Lặp trên nhiều origin và tổng hợp metric.

### 16.1. Baseline bắt buộc

So sánh RNN/TCN/Transformer với baseline đơn giản:

- Persistence/naive: giá trị tương lai bằng giá trị gần nhất.
- Seasonal naive: dùng giá trị cùng giờ/ngày/tuần ở chu kỳ trước.
- Moving average.
- Linear regression hoặc autoregressive model.

Nếu mô hình deep learning không vượt baseline đơn giản ổn định qua các origin, cần xem lại dữ liệu, feature, horizon và độ phức tạp mô hình.

### 16.2. Không trộn lẫn forecast origins

Các dự báo tại nhiều origin có thể chồng lấn target windows. Điều này không nhất thiết sai, nhưng phải xác định cách tổng hợp:

- Mỗi origin-horizon được tính như một forecast instance; hoặc
- Chọn một dự báo cho mỗi timestamp theo lead time/quy tắc vận hành.

Không đếm lặp cùng timestamp như các quan sát độc lập khi tính khoảng tin cậy mà không xét phụ thuộc.

## 17. Khi nào chọn RNN, TCN hay Transformer?

### RNN/GRU/LSTM

Đưa vào thử nghiệm khi dữ liệu vừa/nhỏ, chuỗi có cấu trúc tuần tự rõ, context vừa phải hoặc cần trạng thái streaming. GRU là baseline gọn; LSTM đáng thử khi cần bộ nhớ cổng riêng và dữ liệu hỗ trợ.

### TCN

Đưa vào thử nghiệm khi cần causal processing, convolution song song và receptive field kiểm soát được. TCN phù hợp khi các mẫu cục bộ và phụ thuộc nhiều thang thời gian quan trọng. Phải bảo đảm receptive field đủ lớn cho chu kỳ/horizon.

### Transformer

Đưa vào thử nghiệm khi có đủ dữ liệu, nhiều biến/covariates và cần tương tác trực tiếp giữa nhiều vị trí trong context. Cần kiểm soát context length, positional encoding, regularization và memory. Với context rất dài, cân nhắc attention hiệu quả hoặc patching.

### Bảng quyết định

| Câu hỏi | Hướng ưu tiên thử |
|---|---|
| Cần baseline nhỏ, dễ huấn luyện? | GRU |
| Cần receptive field rõ và causal conv? | TCN |
| Cần attention giữa nhiều biến/thời điểm? | Transformer |
| Dữ liệu ít và nhiều nhiễu? | Thử naive/linear/GRU/TCN nhỏ trước |
| Horizon dài, sai số rollout lớn? | So sánh direct multi-horizon với autoregressive |

## 18. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chia train/test ngẫu nhiên theo window | Các thời điểm gần nhau lọt vào nhiều split | Chia theo thời gian/forecast origin |
| Fit scaler trên toàn bộ chuỗi | Thống kê chứa thông tin tương lai | Fit trên train, transform các split sau |
| Dùng covariate tương lai chưa biết | Leakage, metric quá lạc quan | Chỉ dùng known future hoặc forecast vintage có sẵn |
| TCN dùng padding hai phía | Đầu ra nhìn thấy tương lai | Causal left padding |
| Receptive field quá ngắn | Không thấy đủ chu kỳ/lịch sử | Tăng layers/dilation/kernel hoặc lookback |
| Transformer không có positional/time features | Khó phân biệt thứ tự thời gian | Thêm positional/calendar encoding |
| Thêm causal mask không đúng chỗ | Chặn thông tin lịch sử hợp lệ hoặc vẫn leak qua feature | Thiết kế theo forecast origin |
| So sánh horizon khác nhau | Metric không cùng nhiệm vụ | Khóa H và lead times |
| Chỉ báo một metric trung bình | Che khuất lỗi ở horizon/series cụ thể | Báo theo horizon và subgroup |
| Chỉ so mô hình deep learning | Không biết có vượt baseline đơn giản không | Thêm naive/seasonal naive/linear |
| Autoregressive đánh giá bằng teacher forcing | Không phản ánh rollout inference | Đánh giá bằng free-running rollout |

## 19. Bài tập tự kiểm tra

### Bài 1 — Xác định bài toán và tensor shape

Bạn có 5 biến đầu vào, dùng 48 bước lịch sử để dự báo 12 bước của 2 biến mục tiêu.

1. Lookback L và horizon H bằng bao nhiêu?
2. Shape X và Y cho batch size 32 là gì?
3. Nêu hai covariates tương lai có thể biết trước và hai biến không thể biết chắc tại forecast origin.

### Bài 2 — Receptive field TCN

TCN có kernel size k=3 và bốn convolution layers với dilation 1, 2, 4, 8.

1. Tính receptive field.
2. Nếu mỗi block có hai convolution cùng dilation, receptive field là bao nhiêu?
3. Vì sao dilation mở rộng receptive field mà không tăng số taps của kernel?

### Bài 3 — Causal convolution

Một mô hình TCN dự báo giá trị tại thời điểm t. Một convolution dùng padding đối xứng và kernel có tap nhìn sang vị trí t+1.

1. Đây có phải causal convolution không?
2. Vì sao gây leakage trong dự báo?
3. Cần pad ở phía nào để giữ tính nhân quả?

### Bài 4 — So sánh song song

Một chuỗi có context length 2.000 bước.

1. Kiến trúc nào xử lý tuần tự theo time?
2. TCN và Transformer có thể song song hóa phần nào?
3. Vì sao Transformer attention chuẩn có thể tốn memory khi context dài?

### Bài 5 — Direct và autoregressive

Bạn cần dự báo 24 giờ tiếp theo.

1. Direct multi-horizon tạo đầu ra thế nào?
2. Autoregressive rollout tạo đầu ra thế nào?
3. Nêu một ưu điểm và một hạn chế của mỗi cách.

### Bài 6 — Data leakage

Một nhóm fit StandardScaler trên toàn bộ dữ liệu 3 năm rồi chia 2 năm đầu train, 6 tháng validation và 6 tháng test.

1. Có leakage không? Vì sao?
2. Cần fit scaler trên phần nào?
3. Nếu dùng dự báo thời tiết ngày mai, cần lưu ý thông tin nào?

### Bài 7 — Chọn metric

Dự báo nhu cầu điện có một số đỉnh phụ tải lớn.

1. MAE và RMSE khác nhau thế nào về độ nhạy với lỗi lớn?
2. Khi so sánh nhiều series có scale khác nhau, metric nào có thể chuẩn hóa theo baseline?
3. Vì sao nên báo lỗi theo từng horizon?

### Bài 8 — Thiết kế benchmark

Thiết kế benchmark RNN, TCN và Transformer cho dữ liệu tiêu thụ điện theo giờ.

1. Nêu temporal split, lookback, horizon và known future covariates.
2. Nêu baseline đơn giản cần có.
3. Chọn ít nhất ba metric và hai chỉ số hiệu năng hệ thống.
4. Những hyperparameters nào cần tune trên validation?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** L=48, H=12. X có shape [32, 48, 5], Y có shape [32, 12, 2]. Known future: giờ trong ngày, thứ trong tuần, lịch nghỉ đã công bố. Chưa biết chắc: phụ tải thực tế ngày mai, nhiệt độ thực đo ngày mai.

**Bài 2.** Một convolution mỗi layer: \(R=1+(3-1)(1+2+4+8)=31\). Hai convolution mỗi block: \(R=1+2(3-1)(1+2+4+8)=61\). Dilation chỉ thay khoảng cách giữa taps; số taps vẫn bằng kernel size.

**Bài 3.** Không causal vì dùng t+1. Đây là thông tin tương lai chưa có tại thời điểm dự báo. Pad bên trái với lượng \(d(k-1)\), không pad bên phải để tạo ngữ cảnh tương lai.

**Bài 4.** RNN xử lý tuần tự theo time. TCN convolution và Transformer attention có thể tính song song các vị trí trong layer. Attention scores có kích thước theo L x L cho mỗi head nên memory tăng theo bình phương context trong cách triển khai chuẩn.

**Bài 5.** Direct xuất một tensor 24 bước trong một lần gọi. Autoregressive lặp 24 lần, mỗi lần dùng dự báo trước làm input. Direct tránh rollout error nhưng cần học mọi horizon; autoregressive linh hoạt nhưng lỗi có thể tích lũy.

**Bài 6.** Có leakage vì mean/std chứa thống kê từ validation/test. Fit scaler trên train rồi dùng cùng tham số transform các phần sau. Dự báo thời tiết phải đúng forecast vintage được phát hành trước forecast origin, không dùng thời tiết thực đo tương lai.

**Bài 7.** RMSE bình phương sai số nên phạt đỉnh sai lớn mạnh hơn MAE. MASE chuẩn hóa theo sai số naive/seasonal-naive trên train. Báo theo horizon để thấy chất lượng suy giảm khi dự báo xa.

**Bài 8.** Chia train sớm, validation tiếp theo, test muộn; ví dụ lookback 168 giờ và horizon 24 giờ cần được chọn theo chu kỳ/tác vụ. Known future: giờ, thứ, ngày lễ. Baseline: persistence, seasonal naive 24h/168h và linear. Metric: MAE, RMSE, MASE; hệ thống: latency inference, peak memory hoặc throughput. Tune hidden size/layers/dropout/learning rate của RNN; kernel/dilation/channels của TCN; d_model/heads/layers/context/dropout của Transformer trên validation.

</details>

## 20. Checklist trước khi kết luận mô hình tốt hơn

- [ ] Đã xác định rõ forecast origin, lookback, horizon và target variables.
- [ ] Chỉ dùng covariates có sẵn tại forecast origin hoặc forecast vintage phù hợp.
- [ ] Train/validation/test được chia theo thời gian, không rò rỉ qua cửa sổ.
- [ ] Scaler và preprocessing chỉ fit trên train.
- [ ] Có baseline naive, seasonal naive hoặc linear.
- [ ] RNN/TCN/Transformer dùng cùng input, target, horizon và protocol.
- [ ] TCN dùng causal padding và receptive field đủ lớn.
- [ ] Transformer có positional/time information và mask phù hợp với input.
- [ ] Direct/autoregressive được đánh giá theo đúng cách inference.
- [ ] Báo MAE/RMSE và metric scale-aware như MASE khi phù hợp.
- [ ] Báo kết quả theo horizon, series và chế độ dữ liệu.
- [ ] Đo latency, throughput, số tham số và peak memory.
- [ ] Backtesting qua nhiều forecast origins nếu dữ liệu có biến động theo thời gian.

**Kết luận:** RNN học chuỗi qua hidden state tuần tự; TCN khai thác causal convolution với receptive field được điều khiển bằng kernel và dilation; Transformer dùng attention để kết nối các vị trí trong context. Để chọn kiến trúc cho dự báo, cần xem xét độ dài lịch sử, horizon, quy mô dữ liệu, covariates, khả năng song song và chi phí inference. Chỉ kết luận sau khi so sánh với baseline trên temporal backtesting không leakage, dùng cùng protocol và báo cả chất lượng lẫn hiệu năng hệ thống.
