# So sánh RNN, TCN và Transformer trên dữ liệu chuỗi

RNN, Temporal Convolutional Network (TCN) và Transformer đều có thể học quan hệ theo thời gian, nhưng chúng xử lý ngữ cảnh, mức độ song song và chi phí tính toán theo những cách khác nhau. Không có kiến trúc luôn tốt nhất: RNN có trạng thái tuần tự gọn, TCN khai thác convolution nhân quả với receptive field hữu hạn, còn Transformer dùng attention để kết nối trực tiếp các vị trí trong cửa sổ quan sát.

Một so sánh có ý nghĩa phải giữ cùng dữ liệu, cách chia theo thời gian, lookback window, forecast horizon, feature set và quy trình đánh giá. Nếu một mô hình được xem nhiều dữ liệu tương lai hơn, dùng preprocessing khác hoặc được tune ngân sách lớn hơn, kết quả không còn phản ánh riêng ảnh hưởng của kiến trúc.

Bài học thuộc chương **So sánh thực nghiệm** của mô-đun **AI_DEEP_LEARNING**, tập trung vào so sánh RNN, TCN và Transformer trên dữ liệu chuỗi. Ví dụ xuyên suốt là dự báo chuỗi thời gian đa biến, nhưng nguyên tắc thiết kế thí nghiệm cũng áp dụng cho phân loại chuỗi, nhận diện sự kiện và các tác vụ tuần tự khác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả cơ chế xử lý chuỗi của RNN, TCN và Transformer.
2. So sánh cách mỗi kiến trúc khai thác thông tin quá khứ và phụ thuộc dài hạn.
3. Phân tích khả năng song song hóa, receptive field, bộ nhớ và độ phức tạp.
4. Thiết kế cùng một bài toán dự báo để so sánh ba kiến trúc công bằng.
5. Chia train/validation/test theo thời gian và tránh leakage từ cửa sổ chồng lấp.
6. Xây dựng RNN, TCN và Transformer có cùng giao diện input/output bằng PyTorch.
7. Chọn loss và metric phù hợp cho dự báo nhiều bước.
8. So sánh chất lượng theo forecast horizon, series và subgroup.
9. Đo số tham số, chi phí huấn luyện, latency, throughput và memory.
10. Sử dụng nhiều random seeds và phương pháp thống kê phù hợp với dữ liệu phụ thuộc thời gian.
11. Diễn giải kết quả và xác định giới hạn của từng kiến trúc.
12. Viết báo cáo thực nghiệm có thể tái lập mà không suy diễn từ một metric đơn lẻ.

## 2. Bài toán so sánh chung

### 2.1. Dự báo chuỗi thời gian đa biến

Giả sử có chuỗi quan sát:

\[
X=(x_1,x_2,\ldots,x_T),\qquad x_t\in\mathbb{R}^{F},
\]

trong đó F là số feature tại mỗi thời điểm.

Với lookback length L và forecast horizon H, mô hình nhận:

\[
X_{t-L:t}\in\mathbb{R}^{L\times F}
\]

và dự đoán:

\[
\hat{Y}_{t:t+H}\in\mathbb{R}^{H\times F_y}.
\]

Ở ví dụ này, để đơn giản, \(F_y=F\): mô hình dự báo tất cả feature đầu vào. Trong ứng dụng thực tế, có thể chỉ dự báo một hoặc một số target.

### 2.2. Cùng giao diện cho mọi kiến trúc

Dùng chung tensor convention:

- Input: shape [batch, lookback, num_features].
- Output: shape [batch, horizon, num_targets].
- Mỗi mô hình nhận cùng cửa sổ lịch sử.
- Mỗi mô hình dự đoán cùng forecast horizon.
- Cùng preprocessing, loss và metric.

Thiết kế này cho phép thay kiến trúc mà không thay đổi cách tạo batch hoặc đánh giá.

### 2.3. Direct multi-step forecasting

Trong direct forecasting, mô hình nhận toàn bộ cửa sổ lịch sử và tạo H bước dự báo cùng lúc:

\[
\hat{Y}=f_\theta(X_{t-L:t}).
\]

Cách này tránh phải đưa prediction của bước trước làm input cho bước sau. RNN vẫn có thể xử lý lịch sử tuần tự bên trong encoder, còn head cuối tạo toàn bộ H bước.

Một lựa chọn khác là autoregressive forecasting: mô hình dự báo bước kế tiếp, sau đó dùng prediction làm input cho bước tiếp theo. Hai cách có đặc tính sai số và chi phí khác nhau; không nên trộn lẫn trong một thí nghiệm so sánh kiến trúc nếu mục tiêu là cô lập tác động của RNN, TCN và Transformer.

### 2.4. Baseline cần có

Trước khi so sánh neural architectures, hãy xây dựng ít nhất một baseline đơn giản:

- Last-value/naive forecast: dự báo bằng giá trị gần nhất.
- Seasonal naive: lặp lại giá trị của chu kỳ trước.
- Linear regression hoặc linear forecasting head.

Nếu mạng sâu không vượt baseline đơn giản, cần xem lại feature, split, horizon, loss và tính cần thiết của kiến trúc phức tạp.

## 3. RNN: xử lý chuỗi bằng trạng thái tuần tự

### 3.1. Ý tưởng recurrent

RNN cập nhật hidden state qua từng time step:

\[
h_t=\phi(W_xx_t+W_hh_{t-1}+b),
\]

\[
\hat{y}=g(h_1,\ldots,h_T).
\]

Hidden state \(h_t\) mang thông tin tóm tắt từ các bước trước. Mô hình có thể dùng output tại mỗi time step hoặc hidden state cuối để dự báo.

### 3.2. Vanilla RNN, GRU và LSTM

Vanilla RNN đơn giản nhưng khó học phụ thuộc dài do vanishing/exploding gradients. GRU và LSTM bổ sung gates để điều tiết luồng thông tin.

| Biến thể | Cơ chế | Đặc điểm |
|---|---|---|
| Vanilla RNN | Recurrent hidden state cơ bản | Ít tham số, khó học phụ thuộc dài |
| GRU | Update/reset gates | Gọn hơn LSTM trong nhiều cấu hình |
| LSTM | Input/forget/output gates và cell state | Có cơ chế lưu thông tin dài hạn rõ hơn |

Khi báo cáo “RNN”, phải nêu rõ dùng vanilla RNN, GRU hay LSTM. So sánh GRU với Transformer rồi kết luận cho mọi RNN là khái quát quá mức.

### 3.3. Ưu điểm

- Có inductive bias tự nhiên cho dữ liệu tuần tự.
- Có thể xử lý stream từng bước với hidden state được duy trì.
- Bộ nhớ inference có thể gọn khi chỉ giữ state hiện tại.
- Thường phù hợp khi dữ liệu không quá lớn hoặc latency theo từng bước quan trọng.
- Có thể xử lý chuỗi có độ dài thay đổi bằng padding/packing hoặc loop theo từng bước.

### 3.4. Hạn chế

- Các time step phụ thuộc tuần tự trong forward, hạn chế song song hóa theo chiều thời gian.
- Thông tin quá khứ được nén vào hidden state hữu hạn.
- Huấn luyện chuỗi dài có thể khó tối ưu dù dùng gates.
- Truncated Backpropagation Through Time (TBPTT) giảm bộ nhớ nhưng cắt gradient qua các đoạn.
- Với batch sequence có padding, cần mask/packing để hidden state không bị cập nhật sai bởi padding.

### 3.5. Khi nào RNN là lựa chọn hợp lý?

RNN đáng thử khi dữ liệu có tính tuần tự rõ, cần streaming inference, tài nguyên hạn chế hoặc có baseline recurrent mạnh. GRU/LSTM cũng phù hợp làm điểm so sánh quan trọng vì chúng có inductive bias khác convolution và attention.

## 4. TCN: convolution nhân quả theo thời gian

### 4.1. Causal convolution

TCN thường áp dụng 1D convolution trên trục thời gian. Với causal convolution, output tại thời điểm t chỉ phụ thuộc input tại t và quá khứ:

\[
y_t=\sum_{i=0}^{K-1}w_i x_{t-di},
\]

trong đó K là kernel size và d là dilation.

Cần padding về bên trái để giữ độ dài và tránh nhìn thấy tương lai. Padding đối xứng mặc định của một số convolution layer có thể làm rò rỉ thông tin tương lai nếu không xử lý đúng.

### 4.2. Dilated convolution

Dilation tạo khoảng cách giữa các phần tử kernel. Khi tăng dilation theo tầng, receptive field mở rộng nhanh mà không cần kernel quá lớn.

Ví dụ dãy dilation:

\[
1,2,4,8,\ldots
\]

Với nhiều block, mô hình có thể nhìn một cửa sổ lịch sử rộng hơn.

### 4.3. Receptive field

Nếu mỗi block có hai causal convolution cùng kernel size K và dilation d, với dãy dilation \(d_1,\ldots,d_B\), receptive field lý thuyết là:

\[
R=1+2(K-1)\sum_{b=1}^{B}d_b.
\]

Công thức giả định mỗi block có đúng hai convolution, stride bằng 1 và không có downsampling. Nếu kiến trúc thay đổi số convolution hoặc stride, phải tính lại receptive field.

Receptive field cần đủ lớn để bao phủ dependencies liên quan đến forecast. Nếu quá ngắn, mô hình không thể nhìn thấy chu kỳ hoặc sự kiện xa; nếu quá lớn, chi phí và số tham số có thể tăng mà không cải thiện chất lượng.

### 4.4. Ưu điểm

- Các vị trí thời gian trong convolution có thể được tính song song.
- Causal convolution tránh leakage tương lai.
- Dilations mở rộng receptive field mà không cần recurrence.
- Residual blocks hỗ trợ huấn luyện mạng sâu.
- Chi phí thường tăng gần tuyến tính theo độ dài chuỗi với kernel và channel cố định.

### 4.5. Hạn chế

- Receptive field hữu hạn do cấu trúc và số tầng.
- Phụ thuộc cách thiết kế kernel, dilation, channel và residual blocks.
- Không có cơ chế attention trực tiếp để truy xuất tùy ý một vị trí bất kỳ.
- Streaming inference có thể cần cache các activation gần nhất cho từng layer; nếu chạy lại toàn cửa sổ mỗi request, compute bị lặp.
- Padding, stride và dilation cần được kiểm tra cẩn thận để không làm lệch alignment.

### 4.6. Khi nào TCN là lựa chọn hợp lý?

TCN phù hợp khi cần xử lý song song trên chuỗi, muốn inductive bias cục bộ và có thể xác định receptive field đủ lớn. Đây là lựa chọn đáng thử cho sensor streams, dự báo chuỗi nhiều biến và tác vụ temporal pattern recognition.

## 5. Transformer: attention trên chuỗi

### 5.1. Self-attention

Transformer ánh xạ chuỗi thành query, key và value rồi tính attention:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}+M
\right)V,
\]

trong đó M là mask tùy tác vụ.

Self-attention cho phép một vị trí kết hợp thông tin từ nhiều vị trí khác trong context. Multi-head attention học nhiều phép tương tác song song.

### 5.2. Positional information

Self-attention không tự biết thứ tự thời gian. Cần đưa positional encoding/embedding hoặc time features vào representation.

Với time series, có thể dùng:
- Learned positional embeddings.
- Sinusoidal positional encoding.
- Time-of-day/day-of-week embeddings.
- Relative position bias.
- Timestamp/calendar covariates.

Positional representation phải phù hợp độ dài và tần suất chuỗi. Learned embeddings có giới hạn max length nếu không có chiến lược mở rộng.

### 5.3. Causal mask và direct forecasting

Nếu Transformer dự báo một vector tương lai từ toàn bộ cửa sổ lịch sử đã biết tại forecast origin, self-attention không mask giữa các vị trí lịch sử không tự tạo future leakage: tất cả các vị trí đó đều thuộc quá khứ so với thời điểm dự báo.

Causal mask cần thiết khi:
- Mô hình tạo output cho từng vị trí và output tại t chỉ được dùng input đến t.
- Autoregressive decoder dự đoán token/time step tiếp theo.
- Có target tokens được đưa vào decoder theo teacher forcing.

Mask phải được thiết kế theo cách tạo input/target cụ thể; không áp dụng một mask máy móc cho mọi forecasting architecture.

### 5.4. Ưu điểm

- Tương tác trực tiếp giữa các vị trí trong context.
- Có thể song song hóa các vị trí trong training khi input sequence đã có.
- Multi-head attention học các kiểu quan hệ khác nhau.
- Dễ kết hợp covariates, categorical embeddings và nhiều modality.
- Linh hoạt với encoder, decoder hoặc encoder-decoder.

### 5.5. Hạn chế

- Attention chuẩn có compute và memory tăng bậc hai theo sequence length L, thường xấp xỉ \(O(L^2d)\) cho attention scores/operations theo chiều chuỗi.
- Có thể cần nhiều dữ liệu và regularization để đạt hiệu quả tốt.
- Positional encoding và context length cần thiết kế cẩn thận.
- Với dữ liệu nhỏ, mô hình đơn giản hơn có thể tổng quát hóa tốt hơn.
- Inference latency phụ thuộc context length, batch size, cache strategy và backend.

### 5.6. Khi nào Transformer là lựa chọn hợp lý?

Transformer đáng thử khi dependencies dài hoặc quan hệ giữa nhiều vị trí quan trọng, dữ liệu và compute đủ lớn, hoặc bài toán cần kết hợp nhiều covariates. Cần đo rõ lợi ích so với chi phí context và attention.

## 6. So sánh cơ chế và độ phức tạp

### 6.1. Bảng so sánh kiến trúc

| Tiêu chí | RNN (GRU/LSTM) | TCN | Transformer |
|---|---|---|---|
| Cơ chế chính | Recurrent state | Causal/dilated convolution | Self-attention |
| Trật tự thời gian | Tự nhiên qua recurrence | Cấu trúc convolution và dilation | Cần positional information |
| Nhìn quá khứ | Tóm tắt qua hidden state | Receptive field hữu hạn | Attention trên context |
| Song song theo time | Hạn chế | Tốt | Tốt trong training |
| Streaming | Có thể cập nhật state từng bước | Có thể cache layer history | Có thể dùng KV cache ở decoder; encoder cần context |
| Chi phí theo độ dài | Recurrent steps tuyến tính nhưng tuần tự | Gần tuyến tính với K/channel cố định | Attention chuẩn thường bậc hai theo L |
| Phụ thuộc dài | Khó hơn, gates giúp | Cần mở rộng receptive field | Có thể kết nối trực tiếp trong context |
| Bộ nhớ training | Activation qua steps; phụ thuộc sequence length | Activation theo layers và sequence | Attention activations có thể lớn |
| Dữ liệu nhỏ | Có thể là baseline mạnh | Có thể tổng quát hóa tốt với inductive bias | Có thể cần regularization nhiều |
| Hyperparameters nổi bật | Hidden size, layers, GRU/LSTM | Channels, kernel, dilation, blocks | d_model, heads, layers, context, FFN |

Bảng mô tả xu hướng phổ biến, không phải bảo đảm hiệu năng. Backend, implementation, batch size và kích thước mô hình có thể thay đổi thứ hạng.

### 6.2. Khả năng song song

RNN cần tính \(h_t\) trước khi tính \(h_{t+1}\), nên không thể tính mọi time step độc lập trong một layer recurrent. TCN có thể áp dụng convolution trên nhiều vị trí cùng lúc. Transformer cũng xử lý các vị trí cùng lúc trong self-attention của encoder khi input context đã có.

Tuy nhiên, autoregressive Transformer decoder vẫn sinh từng token/time step tuần tự ở inference. Không nên kết luận Transformer luôn song song hoàn toàn trong mọi tác vụ.

### 6.3. Context và phụ thuộc dài

- RNN truyền thông tin qua hidden state; mô hình cần học cách giữ tín hiệu cần thiết.
- TCN chỉ nhìn được phạm vi receptive field do kernel/dilation/layer tạo ra.
- Transformer có thể kết nối các vị trí bất kỳ trong cửa sổ attention, nhưng vẫn bị giới hạn bởi context length và positional representation.

Khả năng truy cập context rộng không đảm bảo mô hình học được dependency đúng. Cần đánh giá theo horizon và loại pattern.

### 6.4. Chi phí không chỉ là FLOPs

Một mô hình có FLOPs thấp hơn vẫn có thể chậm hơn nếu có kernel kém tối ưu, memory access không thuận lợi hoặc nhiều thao tác tuần tự. Đo trên target hardware quan trọng hơn chỉ so sánh công thức độ phức tạp.

## 7. Thiết kế thí nghiệm công bằng

### 7.1. Định nghĩa câu hỏi nghiên cứu

Ví dụ câu hỏi:

> Với cùng dữ liệu đa biến, cùng lookback window và forecast horizon, RNN, TCN và Transformer đạt trade-off nào giữa sai số dự báo, thời gian huấn luyện và latency inference?

Câu hỏi phải xác định:
- Task: forecasting, classification hay event detection.
- Target variables.
- Forecast horizons.
- Đơn vị so sánh: model, series, entity hay request.
- Ràng buộc triển khai: batch size, hardware và latency budget.

### 7.2. Cùng dataset và split

Mọi kiến trúc dùng:
- Cùng training interval.
- Cùng validation interval.
- Cùng test interval.
- Cùng sample filtering.
- Cùng feature set và target definition.
- Cùng missing-value policy.
- Cùng forecast origins.

Không chia ngẫu nhiên các cửa sổ thời gian chồng lấp vào train và test. Nếu cửa sổ train chứa target ở thời điểm gần như trùng với input/target của test, kết quả có thể bị leakage.

### 7.3. Time-based split

Một ví dụ chia theo thời gian:

~~~text
Time -------------------------------------------------------->

|---------------- Train ----------------|--- Validation ---|--- Test ---|
                                         ^                   ^
                                  model selection       final report
~~~

Với chuỗi đơn, train dùng giai đoạn đầu, validation dùng giai đoạn kế tiếp và test dùng giai đoạn cuối.

Nếu có nhiều entity/series:
- Chọn temporal split nếu dự báo tương lai cho các entity đã biết.
- Chọn group/entity split nếu mục tiêu là tổng quát hóa sang entity chưa từng thấy.
- Có thể kết hợp hai chiều nếu production sẽ gặp cả entity mới và thời điểm mới.

### 7.4. Purge và embargo

Nếu target horizon dài hoặc các window chồng lấp, cần xác định vùng tách để target của train không chồng với vùng đánh giá. Có thể purge các origin có target interval vượt qua ranh giới split.

Embargo là khoảng cách bổ sung giữa các split khi cần giảm phụ thuộc do dữ liệu gần nhau hoặc do feature được tạo từ rolling windows. Khoảng này phải dựa trên task, horizon và quy trình tạo feature, không đặt tùy ý.

### 7.5. Rolling-origin evaluation

Một test block duy nhất có thể không đại diện mọi giai đoạn. Rolling-origin evaluation lặp dự báo tại nhiều thời điểm:

1. Fit trên dữ liệu đến thời điểm t.
2. Dự báo H bước tiếp theo.
3. Dịch forecast origin về phía trước.
4. Lặp lại theo lịch đánh giá.

Có thể dùng expanding window (train tăng dần) hoặc sliding window (train giữ độ dài cố định). Chọn cách tương ứng với cách production retrain.

### 7.6. Tránh preprocessing leakage

- Fit mean/std hoặc scaler chỉ trên training data.
- Không tính imputation statistics từ test.
- Không dùng target tương lai để tạo feature tại forecast origin.
- Không chọn feature dựa trên toàn bộ dữ liệu trước khi split.
- Không dùng test metric để chọn hyperparameters.
- Version hóa preprocessing cùng model.

Nếu validation dùng để chọn kiến trúc hoặc threshold, test cuối phải được giữ độc lập đến khi quyết định đã khóa.

## 8. Kiểm soát các yếu tố gây nhiễu

### 8.1. Lookback và horizon

Cả ba mô hình phải nhận cùng lookback L và dự đoán cùng horizon H. Nếu một kiến trúc được dùng cửa sổ dài hơn, lợi thế có thể đến từ nhiều thông tin hơn chứ không phải kiến trúc.

Có thể thực hiện một thí nghiệm phụ riêng để khảo sát độ nhạy theo lookback, nhưng không trộn kết quả đó vào so sánh chính.

### 8.2. Feature và covariates

Dùng cùng:
- Past observed features.
- Known future covariates (nếu có).
- Calendar/time features.
- Static features.
- Target variables.

Known future covariates chỉ được dùng nếu tại forecast origin chúng thực sự đã biết, ví dụ lịch ngày lễ đã công bố. Không đưa giá trị tương lai chỉ có thể quan sát sau đó vào input.

### 8.3. Parameter budget và capacity

Có hai kiểu so sánh:

**Matched parameter budget:** chọn cấu hình có số tham số gần nhau để so sánh hiệu quả trong cùng dung lượng mô hình.

**Best validated configuration:** mỗi kiến trúc được tune trong cùng ngân sách tìm kiếm, sau đó so sánh candidate tốt nhất theo validation.

Hai câu hỏi khác nhau. Không nên chỉ so sánh một cặp cấu hình có số tham số khác xa rồi quy toàn bộ chênh lệch cho kiến trúc.

### 8.4. Training budget

Cần ghi rõ:
- Số epoch tối đa.
- Early stopping rule và patience.
- Optimizer và learning-rate schedule.
- Batch size.
- Gradient clipping.
- Số hyperparameter trials.
- Wall-clock training budget.
- Hardware và precision mode.

Có thể báo cả so sánh cùng epoch và so sánh cùng compute/time budget. Mô hình hội tụ nhanh hơn có thể có lợi vận hành dù metric cuối gần nhau.

### 8.5. Random seeds

Dùng nhiều seed cho:
- Khởi tạo trọng số.
- Data loader/shuffle.
- Dropout và augmentation nếu có.
- Hyperparameter search khi ngẫu nhiên.

So sánh cùng các split và, nếu phù hợp, cùng danh sách seed. Báo mean, standard deviation hoặc confidence interval. Không chọn seed tốt nhất rồi báo như kết quả đại diện.

### 8.6. Early stopping

Dùng cùng validation metric và quy tắc dừng. Ghi lại best epoch, validation score và số bước train thực tế. Không dừng một mô hình sớm hơn vì nhìn test hoặc chỉnh patience riêng sau khi biết kết quả test.

## 9. Xây dựng dataset cửa sổ bằng PyTorch

Ví dụ dưới đây dùng tensor values có shape [time, features]. first_origin là thời điểm bắt đầu dự báo đầu tiên; input lấy L điểm ngay trước origin và target lấy H điểm từ origin.

~~~python
import torch
from torch.utils.data import Dataset


class WindowDataset(Dataset):
    def __init__(
        self,
        values,
        lookback,
        horizon,
        first_origin,
        last_origin_exclusive,
    ):
        if values.ndim != 2:
            raise ValueError("values cần có shape [time, features]")

        if lookback <= 0 or horizon <= 0:
            raise ValueError("lookback và horizon phải dương")

        if first_origin < lookback:
            raise ValueError("Không đủ lịch sử cho first_origin")

        if last_origin_exclusive <= first_origin:
            raise ValueError("Khoảng forecast origins rỗng")

        if last_origin_exclusive - 1 + horizon > len(values):
            raise ValueError("Target window vượt quá dữ liệu")

        self.values = values
        self.lookback = lookback
        self.horizon = horizon
        self.origins = range(first_origin, last_origin_exclusive)

    def __len__(self):
        return len(self.origins)

    def __getitem__(self, index):
        origin = self.origins[index]
        x = self.values[origin - self.lookback:origin]
        y = self.values[origin:origin + self.horizon]
        return x, y
~~~

### 9.1. Chọn forecast origins theo split

Giả sử:
- train_end: chỉ số đầu tiên thuộc validation.
- val_end: chỉ số đầu tiên thuộc test.
- Tất cả khoảng thời gian dùng index tăng dần và endpoint là exclusive.

Có thể chọn:
- Train origins: từ lookback đến train_end - horizon.
- Validation origins: từ train_end đến val_end - horizon.
- Test origins: từ val_end đến hết vùng dữ liệu hợp lệ.

Input của forecast đầu tiên trong validation có thể lấy lịch sử ở cuối train vì đó là dữ liệu đã quan sát tại forecast origin. Target của train phải kết thúc trước train_end; target validation phải nằm trong validation interval. Nếu bài toán yêu cầu dự báo một lần nhiều bước không cập nhật quan sát mới, hãy thiết kế origins và context tương ứng.

### 9.2. Chuẩn hóa chỉ fit trên train

~~~python
train_values = values[:train_end]

mean = train_values.mean(dim=0, keepdim=True)
std = train_values.std(dim=0, keepdim=True).clamp_min(1e-6)

normalized_values = (values - mean) / std
~~~

Dùng cùng mean/std đã fit từ train để biến đổi validation và test. Nếu values có missing values, phải xử lý bằng policy chỉ fit từ train và giữ lại missing indicators khi chúng có ý nghĩa.

### 9.3. Shuffle training windows

Với window-based stateless training, có thể shuffle training windows vì mỗi mẫu đã chứa lịch sử và target riêng. Điều này không cho phép shuffle raw timeline trước khi tạo windows hoặc chia ngẫu nhiên windows sang train/test. Nếu dùng stateful RNN carry hidden state giữa batches, thứ tự batch có ý nghĩa và không thể tùy tiện shuffle.

## 10. Ba kiến trúc có cùng giao diện

Các ví dụ dùng direct multi-step forecasting. Mỗi model nhận [B, L, F] và trả [B, H, F].

### 10.1. GRU forecaster

~~~python
import torch
import torch.nn as nn


class GRUForecaster(nn.Module):
    def __init__(
        self,
        num_features,
        hidden_size,
        horizon,
        num_layers=2,
        dropout=0.1,
    ):
        super().__init__()

        self.horizon = horizon
        self.num_features = num_features

        self.gru = nn.GRU(
            input_size=num_features,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

        self.head = nn.Linear(
            hidden_size,
            horizon * num_features,
        )

    def forward(self, x):
        _, hidden = self.gru(x)
        context = hidden[-1]
        forecast = self.head(context)

        return forecast.view(
            x.shape[0],
            self.horizon,
            self.num_features,
        )
~~~

Hidden state cuối của GRU làm representation cho cửa sổ lịch sử. Head ánh xạ representation thành H bước dự báo. Đây là encoder-style direct forecasting; nó không autoregressively cập nhật hidden state trong H bước tương lai.

### 10.2. TCN forecaster

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F


class CausalConv1d(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size, dilation):
        super().__init__()
        self.left_padding = (kernel_size - 1) * dilation
        self.conv = nn.Conv1d(
            in_channels,
            out_channels,
            kernel_size=kernel_size,
            dilation=dilation,
        )

    def forward(self, x):
        x = F.pad(x, (self.left_padding, 0))
        return self.conv(x)


class TCNBlock(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size, dilation, dropout):
        super().__init__()

        self.conv1 = CausalConv1d(
            in_channels, out_channels, kernel_size, dilation
        )
        self.conv2 = CausalConv1d(
            out_channels, out_channels, kernel_size, dilation
        )

        self.dropout = nn.Dropout(dropout)
        self.residual = (
            nn.Identity()
            if in_channels == out_channels
            else nn.Conv1d(in_channels, out_channels, kernel_size=1)
        )

    def forward(self, x):
        y = self.dropout(F.gelu(self.conv1(x)))
        y = self.dropout(F.gelu(self.conv2(y)))
        return F.gelu(y + self.residual(x))


class TCNForecaster(nn.Module):
    def __init__(
        self,
        num_features,
        channels,
        horizon,
        kernel_size=3,
        dropout=0.1,
    ):
        super().__init__()

        blocks = []
        in_channels = num_features

        for level, out_channels in enumerate(channels):
            dilation = 2 ** level
            blocks.append(
                TCNBlock(
                    in_channels,
                    out_channels,
                    kernel_size,
                    dilation,
                    dropout,
                )
            )
            in_channels = out_channels

        self.network = nn.Sequential(*blocks)
        self.head = nn.Linear(
            channels[-1],
            horizon * num_features,
        )

        self.horizon = horizon
        self.num_features = num_features

    def forward(self, x):
        # [B, L, F] -> [B, F, L]
        x = x.transpose(1, 2)
        features = self.network(x)

        # Dùng representation ở vị trí thời gian cuối.
        context = features[:, :, -1]
        forecast = self.head(context)

        return forecast.view(
            x.shape[0],
            self.horizon,
            self.num_features,
        )
~~~

Mỗi block có hai causal convolutions cùng dilation. Với channels=[32, 32, 32, 32] và kernel_size=3, dilation là 1, 2, 4, 8. Receptive field lý thuyết là:

\[
R=1+2(3-1)(1+2+4+8)=61.
\]

Nếu lookback lớn hơn receptive field, một phần xa nhất của input không ảnh hưởng output cuối theo đường convolution này. Có thể tăng số block/dilation hoặc thay kiến trúc để đáp ứng context cần thiết.

### 10.3. Transformer encoder forecaster

~~~python
import torch
import torch.nn as nn


class TransformerForecaster(nn.Module):
    def __init__(
        self,
        num_features,
        d_model,
        nhead,
        num_layers,
        horizon,
        max_length,
        dropout=0.1,
    ):
        super().__init__()

        if d_model % nhead != 0:
            raise ValueError("d_model phải chia hết cho nhead")

        self.input_projection = nn.Linear(num_features, d_model)
        self.position = nn.Parameter(
            torch.zeros(1, max_length, d_model)
        )

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=4 * d_model,
            dropout=dropout,
            batch_first=True,
            norm_first=True,
        )

        self.encoder = nn.TransformerEncoder(
            encoder_layer,
            num_layers=num_layers,
        )

        self.head = nn.Linear(
            d_model,
            horizon * num_features,
        )

        self.max_length = max_length
        self.horizon = horizon
        self.num_features = num_features

    def forward(self, x):
        length = x.shape[1]
        if length > self.max_length:
            raise ValueError("Input dài hơn max_length")

        x = self.input_projection(x)
        x = x + self.position[:, :length]

        # Toàn bộ input là lịch sử đã quan sát tại forecast origin.
        encoded = self.encoder(x)

        context = encoded[:, -1]
        forecast = self.head(context)

        return forecast.view(
            x.shape[0],
            self.horizon,
            self.num_features,
        )
~~~

Ví dụ dùng encoder self-attention không causal mask vì tất cả input positions đều thuộc quá khứ tại forecast origin và chỉ một output cuối được dùng để dự báo tương lai. Nếu chuyển sang dự đoán output cho từng vị trí hoặc autoregressive decoding, phải thiết kế causal mask và target shift phù hợp.

### 10.4. Những gì phải giữ nhất quán

Ba model có thể có số tham số khác nhau. Để so sánh:
- Cùng num_features, lookback và horizon.
- Cùng train/validation/test origins.
- Cùng output shape.
- Cùng target normalization.
- Cùng loss.
- Cùng early stopping protocol.
- Cùng số seed và ngân sách tuning.
- Ghi rõ parameter count và compute.

Không nên ép hidden size, channel count và d_model có cùng con số rồi cho rằng capacity bằng nhau. Cần tính số tham số thực tế.

## 11. Training protocol

### 11.1. Loss function

Với point forecasting, hai loss cơ bản:

Mean Absolute Error:

\[
MAE=\frac{1}{N}\sum_{i=1}^{N}|y_i-\hat{y}_i|.
\]

Mean Squared Error:

\[
MSE=\frac{1}{N}\sum_{i=1}^{N}(y_i-\hat{y}_i)^2.
\]

MSE phạt mạnh lỗi lớn; MAE ít nhạy hơn với outliers. Có thể dùng Huber loss khi muốn cân bằng hai tính chất.

Cùng loss giúp so sánh công bằng, nhưng loss tối ưu không nhất thiết là metric cuối cùng. Nếu ứng dụng quan tâm sai số ở horizon xa, có thể định nghĩa horizon-weighted loss trước khi chạy thí nghiệm.

### 11.2. Training loop chung

~~~python
import torch
import torch.nn as nn


def train_one_epoch(model, loader, optimizer, device):
    model.train()
    criterion = nn.MSELoss()
    total_loss = 0.0
    total_items = 0

    for inputs, targets in loader:
        inputs = inputs.to(device)
        targets = targets.to(device)

        optimizer.zero_grad(set_to_none=True)
        predictions = model(inputs)
        loss = criterion(predictions, targets)

        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()

        batch_size = inputs.shape[0]
        total_loss += loss.item() * batch_size
        total_items += batch_size

    return total_loss / max(total_items, 1)


@torch.inference_mode()
def evaluate_loss(model, loader, device):
    model.eval()
    criterion = nn.MSELoss()
    total_loss = 0.0
    total_items = 0

    for inputs, targets in loader:
        inputs = inputs.to(device)
        targets = targets.to(device)

        predictions = model(inputs)
        loss = criterion(predictions, targets)

        batch_size = inputs.shape[0]
        total_loss += loss.item() * batch_size
        total_items += batch_size

    return total_loss / max(total_items, 1)
~~~

Ví dụ dùng MSE loss và gradient clipping. Trong thực nghiệm, tạo optimizer riêng cho từng model nhưng giữ cùng optimizer family và quy tắc tuning. Nếu một kiến trúc cần learning rate khác để hội tụ, có thể tune trong ngân sách validation tương đương và ghi lại cấu hình.

### 11.3. Validation và early stopping

Mỗi epoch:
1. Train trên training windows.
2. Tính validation loss.
3. Lưu checkpoint có validation score tốt nhất.
4. Tăng patience counter nếu không cải thiện.
5. Dừng khi patience hết hoặc đạt epoch tối đa.

Không dùng test set để chọn epoch. Tất cả model phải dùng cùng stopping metric và patience policy.

### 11.4. Gradient và numerical stability

RNN có thể gặp exploding gradients; gradient clipping là biện pháp phổ biến. TCN/Transformer cũng có thể cần clipping tùy optimizer, normalization và depth. Ghi lại gradient norm hoặc NaN/Inf để chẩn đoán hội tụ.

### 11.5. Mixed precision

Nếu dùng AMP:
- Bật cùng chính sách precision cho các mô hình nếu backend hỗ trợ.
- Ghi dtype và scaler settings.
- Đảm bảo metric cuối tính trên cùng precision/output handling.
- Benchmark cùng hardware và runtime.

Một model có thể hưởng lợi từ kernel mixed precision nhiều hơn model khác; đây là kết quả hợp lệ của hệ thống triển khai nhưng cần tách khỏi so sánh kiến trúc thuần.

## 12. Metric đánh giá dự báo

### 12.1. MAE và RMSE

Với output có shape [N, H, F], nên báo metric theo horizon:

\[
MAE_h=\frac{1}{NF}\sum_{n=1}^{N}\sum_{f=1}^{F}
|y_{n,h,f}-\hat{y}_{n,h,f}|,
\]

\[
RMSE_h=
\sqrt{\frac{1}{NF}\sum_{n=1}^{N}\sum_{f=1}^{F}
(y_{n,h,f}-\hat{y}_{n,h,f})^2}.
\]

Báo thêm aggregate across all horizons, nhưng không chỉ báo aggregate vì sai số có thể tăng nhanh theo bước dự báo.

### 12.2. sMAPE và MAPE

MAPE không ổn định khi target bằng hoặc gần 0. sMAPE dùng mẫu số đối xứng hơn:

\[
sMAPE=
\frac{100\%}{N}\sum_i
\frac{2|y_i-\hat y_i|}
{|y_i|+|\hat y_i|+\epsilon}.
\]

sMAPE vẫn cần diễn giải cẩn thận với giá trị nhỏ và không thay thế MAE/RMSE. Nêu rõ định nghĩa được dùng vì một số thư viện có biến thể công thức.

### 12.3. MASE

Mean Absolute Scaled Error chuẩn hóa MAE bằng sai số của một naive forecast trên training data. Với seasonal period m:

\[
MASE=
\frac{\operatorname{mean}(|y_t-\hat y_t|)}
{\operatorname{mean}(|y_t-y_{t-m}|)_{\mathrm{train}}}.
\]

MASE nhỏ hơn 1 có nghĩa sai số thấp hơn seasonal-naive scale theo định nghĩa này. Cần tính denominator từ training split, không dùng test.

### 12.4. Metric theo horizon và series

Nên báo:
- MAE/RMSE ở từng horizon.
- Aggregate metric.
- Macro-average giữa các series.
- Micro-average theo toàn bộ observations.
- Metric theo nhóm series quan trọng.

Micro-average có thể bị series dài hoặc có biên độ lớn chi phối. Macro-average cho mỗi series trọng số tương đương nhưng có thể nhạy với series ít dữ liệu. Nêu rõ cách aggregate.

### 12.5. Probabilistic forecasting

Nếu model tạo quantiles hoặc phân phối dự báo, point metrics chưa đủ. Có thể dùng:
- Pinball loss cho quantile forecasts.
- CRPS cho predictive distributions.
- Prediction interval coverage.
- Interval width.
- Calibration theo horizon.

Không so sánh probabilistic metrics giữa model dự báo điểm và model dự báo phân phối nếu không định nghĩa protocol tương thích.

### 12.6. Ví dụ tính metric theo horizon

~~~python
import torch


@torch.inference_mode()
def forecast_metrics_by_horizon(predictions, targets, epsilon=1e-8):
    if predictions.shape != targets.shape or predictions.ndim != 3:
        raise ValueError("Cần hai tensor cùng shape [N, H, F]")

    error = predictions - targets

    mae = error.abs().mean(dim=(0, 2))
    rmse = error.square().mean(dim=(0, 2)).sqrt()

    smape = (
        2.0 * error.abs()
        / (predictions.abs() + targets.abs() + epsilon)
    ).mean(dim=(0, 2)) * 100.0

    return {
        "mae_by_horizon": mae.cpu().tolist(),
        "rmse_by_horizon": rmse.cpu().tolist(),
        "smape_by_horizon": smape.cpu().tolist(),
    }
~~~

Metric trên gộp batch và feature, giữ riêng trục horizon. Nếu feature có đơn vị hoặc scale khác nhau, hãy inverse-transform trước khi báo metric theo đơn vị gốc hoặc báo metric riêng theo feature.

## 13. Đo chi phí tính toán và triển khai

### 13.1. Parameter count

Đếm tham số trainable:

~~~python
def count_parameters(model):
    return sum(
        parameter.numel()
        for parameter in model.parameters()
        if parameter.requires_grad
    )
~~~

Parameter count là chỉ báo dung lượng trọng số, không phải phép đo latency hoặc FLOPs. Với quantization, checkpoint size còn phụ thuộc dtype, packing và metadata.

### 13.2. Training time

Ghi:
- Wall-clock time mỗi epoch.
- Tổng thời gian đến best validation checkpoint.
- Throughput samples/windows per second.
- GPU/CPU utilization.
- Peak memory.
- Số epoch và optimizer steps thực tế.

Không chỉ so sánh epoch time nếu số bước hoặc batch shape khác nhau.

### 13.3. Inference latency

Đo trên target hardware với batch size và sequence length tương ứng production. Warm-up trước, lặp đủ nhiều lần và báo p50/p95/p99 nếu phù hợp.

~~~python
import time
import numpy as np
import torch


@torch.inference_mode()
def benchmark_latency(model, example_batch, device, warmup=20, repeats=100):
    model.eval()
    example_batch = example_batch.to(device)

    for _ in range(warmup):
        model(example_batch)

    if device.type == "cuda":
        torch.cuda.synchronize(device)

    durations_ms = []

    for _ in range(repeats):
        if device.type == "cuda":
            torch.cuda.synchronize(device)

        start = time.perf_counter()
        model(example_batch)

        if device.type == "cuda":
            torch.cuda.synchronize(device)

        durations_ms.append((time.perf_counter() - start) * 1000.0)

    return {
        "p50_ms": float(np.percentile(durations_ms, 50)),
        "p95_ms": float(np.percentile(durations_ms, 95)),
        "p99_ms": float(np.percentile(durations_ms, 99)),
        "mean_ms": float(np.mean(durations_ms)),
    }
~~~

Đây là latency forward cho batch trong process, không phải end-to-end request latency. Đo riêng queueing, serialization, network, preprocessing và postprocessing nếu các thành phần đó thuộc SLO.

### 13.4. Throughput

Throughput là số mẫu hoặc forecast windows xử lý trong một đơn vị thời gian. Latency và throughput không thể thay thế nhau: batch lớn có thể tăng throughput nhưng làm latency từng request tăng.

Đo nhiều batch sizes để tìm operating point phù hợp với serving workload.

### 13.5. Memory

Theo dõi:
- Peak GPU memory trong training.
- Peak memory inference.
- Model resident size.
- Activation memory theo lookback.
- Attention memory khi tăng sequence length.
- Memory khi batching nhiều series.

Transformer chuẩn có thể tăng attention memory nhanh theo L. RNN có hidden state tuần tự nhưng training vẫn cần lưu activation cho backpropagation. TCN giữ activation theo layer và sequence positions.

## 14. Phân tích thống kê và độ tin cậy

### 14.1. Nhiều random seeds

Huấn luyện mỗi kiến trúc với nhiều seed độc lập. Báo:
- Mean.
- Standard deviation.
- Median nếu phân phối lệch.
- Confidence interval.
- Số lần chạy thành công/thất bại.

Nếu kết quả chênh lệch nhỏ hơn biến thiên giữa seed, không nên tuyên bố một kiến trúc vượt trội rõ ràng.

### 14.2. Paired comparison

Vì các model dự báo cùng forecast origins, có thể so sánh sai số theo từng origin. Tính chênh lệch:

\[
\Delta_i=E_i^{(A)}-E_i^{(B)}.
\]

Dùng cùng các origins giúp giảm nhiễu do hai model được đánh giá trên các giai đoạn khác nhau.

### 14.3. Block bootstrap

Forecast errors theo thời gian thường có tự tương quan. Bootstrap độc lập từng timestamp có thể đánh giá thấp độ bất định.

Có thể resample contiguous blocks hoặc resample theo series/entity phù hợp với cách dữ liệu được tạo. Block length cần đủ để giữ cấu trúc phụ thuộc có ý nghĩa và phải được ghi trong protocol.

### 14.4. Multiple comparisons

Nếu so sánh nhiều model, nhiều horizon, nhiều dataset và nhiều slice, xác suất tìm được một kết quả tốt do ngẫu nhiên tăng lên. Xác định metric chính trước, báo toàn bộ kết quả liên quan và cân nhắc điều chỉnh multiple comparisons khi thực hiện nhiều hypothesis tests.

### 14.5. Practical significance

Một cải thiện MAE rất nhỏ có thể không đáng đổi lấy latency gấp nhiều lần. Nêu:
- Mức cải thiện tuyệt đối.
- Mức cải thiện tương đối.
- Confidence interval.
- Chi phí compute/serving.
- Tác động nghiệp vụ của sai số.

Không chỉ báo phần trăm improvement nếu metric baseline gần 0 hoặc đơn vị chưa rõ.

## 15. Ablation và phân tích lỗi

### 15.1. Ablation cho RNN

Có thể khảo sát:
- GRU so với LSTM.
- Hidden size.
- Số recurrent layers.
- Bidirectional hay unidirectional (chỉ dùng bidirectional nếu task cho phép và không rò rỉ tương lai).
- Stateful hay stateless windows.
- TBPTT length nếu streaming training.

### 15.2. Ablation cho TCN

Có thể khảo sát:
- Kernel size.
- Dilation schedule.
- Number of blocks.
- Channels.
- Receptive field.
- Residual connection.
- Dropout và normalization.

Đảm bảo receptive field bao phủ khoảng thời gian có ý nghĩa. Nếu thay dilation, tính lại receptive field thay vì chỉ đổi hyperparameter mà không biết model nhìn được bao xa.

### 15.3. Ablation cho Transformer

Có thể khảo sát:
- d_model.
- Number of heads/layers.
- Context length.
- Positional encoding.
- Feed-forward dimension.
- Dropout.
- Attention mask.
- Covariate embeddings.

Khi tăng context length, đồng thời theo dõi compute và memory. Không nên chỉ chọn cấu hình có validation score tốt nhất mà bỏ qua chi phí.

### 15.4. Phân tích lỗi theo thời gian

Vẽ forecast và residual theo thời gian để phát hiện:
- Seasonal peaks bị dự báo thấp.
- Sudden changes.
- Regime shifts.
- Forecast horizon xa suy giảm.
- Missing bursts.
- Outliers.
- Error tập trung ở một series hoặc một source.

### 15.5. Phân tích theo horizon

Một mô hình có thể tốt ở horizon ngắn nhưng kém ở horizon dài. Báo metric theo H và xác định nơi thứ hạng đổi.

Nếu forecast horizon dài quan trọng nhất với ứng dụng, metric chính cần phản ánh trọng số đó thay vì chỉ average đồng đều.

## 16. Ví dụ báo cáo kết quả so sánh

Không có kết quả benchmark nào được giả định trong bài học này. Bảng sau là mẫu cần điền sau khi chạy thí nghiệm trên dữ liệu và phần cứng đã xác định.

### 16.1. Bảng chất lượng dự báo

| Model | Params | MAE (overall) | RMSE (overall) | MAE H=1 | MAE H=Hmax |
|---|---:|---:|---:|---:|---:|
| Naive/seasonal naive | — | — | — | — | — |
| GRU | — | — | — | — | — |
| TCN | — | — | — | — | — |
| Transformer | — | — | — | — | — |

### 16.2. Bảng hiệu năng hệ thống

| Model | Train time | Inference p50 | Inference p95 | Throughput | Peak memory |
|---|---:|---:|---:|---:|---:|
| GRU | — | — | — | — | — |
| TCN | — | — | — | — | — |
| Transformer | — | — | — | — | — |

### 16.3. Bảng độ ổn định

| Model | Seeds | Mean MAE | Std MAE | 95% CI | Failed runs |
|---|---:|---:|---:|---:|---:|
| GRU | — | — | — | — | — |
| TCN | — | — | — | — | — |
| Transformer | — | — | — | — | — |

Không điền số liệu từ paper khác vào bảng như thể đó là kết quả của dataset hiện tại. Nếu tham khảo kết quả công bố, phải ghi dataset, split, metric, lookback, horizon, model size và hardware của nguồn đó; kết quả giữa protocol khác nhau không thể so sánh trực tiếp.

## 17. Diễn giải kết quả và chọn kiến trúc

### 17.1. Khi GRU/LSTM tốt hơn

Có thể xảy ra khi:
- Dataset không lớn.
- Quan hệ tuần tự cục bộ rõ.
- Cần streaming state.
- Context vừa phải.
- Transformer cần nhiều dữ liệu hoặc regularization hơn.
- Serving workload ưu tiên state nhỏ.

Cần kiểm tra liệu RNN thắng ổn định qua nhiều seeds và horizons hay chỉ một cấu hình.

### 17.2. Khi TCN tốt hơn

Có thể xảy ra khi:
- Temporal patterns được biểu diễn tốt bằng local filters.
- Receptive field được chọn phù hợp.
- Cần parallel training.
- Attention overhead không đem lại lợi ích tương ứng.
- Dữ liệu có tính chu kỳ hoặc motifs cục bộ.

Nếu TCN kém ở horizon dài, hãy kiểm tra receptive field trước khi kết luận convolution không phù hợp.

### 17.3. Khi Transformer tốt hơn

Có thể xảy ra khi:
- Quan hệ xa giữa các thời điểm quan trọng.
- Có đủ dữ liệu để học attention patterns.
- Nhiều covariates hoặc interactions cần kết hợp.
- Context dài đem lại thông tin hữu ích.
- Hardware/backend hỗ trợ attention hiệu quả.

Nếu Transformer thắng trên metric nhưng vượt latency/memory budget, nó có thể không phù hợp với serving constraints.

### 17.4. Pareto trade-off

Một model là Pareto-dominated nếu tồn tại model khác có chất lượng không kém và chi phí không cao hơn, với ít nhất một tiêu chí tốt hơn. Có thể biểu diễn:
- Trục x: inference latency hoặc memory.
- Trục y: task quality.
- Kích thước điểm: parameter count hoặc training cost.

Không nhất thiết chọn model có MAE thấp nhất. Chọn một điểm trên Pareto frontier phù hợp SLO và mức sai số chấp nhận.

### 17.5. Không khái quát ngoài phạm vi thí nghiệm

Kết luận nên gắn với:
- Dataset/domain.
- Forecast horizon.
- Lookback.
- Feature set.
- Model capacity.
- Training budget.
- Hardware/runtime.
- Metric và seeds.

Không kết luận “Transformer luôn tốt hơn RNN” từ một dataset hoặc “TCN luôn nhanh nhất” từ một GPU cụ thể.

## 18. Các lỗi thường gặp khi so sánh

**Random split cửa sổ thời gian.** Các cửa sổ gần nhau có thể rò rỉ target và tạo test score lạc quan. Dùng time-based split và purge theo horizon.

**Scaler fit trên toàn bộ dữ liệu.** Thống kê tương lai đi vào preprocessing. Fit scaler chỉ trên training interval.

**Lookback hoặc horizon khác nhau.** Model có nhiều thông tin hơn sẽ có lợi thế. Giữ cùng input context và target horizon.

**Dùng future covariates không có sẵn.** Mô hình nhận dữ liệu chỉ biết sau forecast origin. Xác định known-future features trước khi tạo dataset.

**So sánh một seed.** Kết quả có thể phụ thuộc initialization. Chạy nhiều seeds và báo uncertainty.

**Chỉ báo MAE trung bình.** Sai số horizon xa hoặc subgroup có thể bị che. Báo theo horizon và slice.

**Bỏ qua naive baseline.** Neural models có thể không vượt seasonal patterns đơn giản. Luôn có baseline.

**Chỉ so parameter count.** FLOPs, memory access, sequential dependencies và kernel support cũng ảnh hưởng latency.

**Benchmark không warm-up hoặc khác batch size.** Số đo không phản ánh serving workload. Chuẩn hóa protocol đo.

**Causal leakage trong TCN/Transformer.** Padding hoặc mask sai làm model nhìn thấy tương lai. Kiểm tra bằng test thay đổi future inputs.

**Dùng bidirectional RNN cho forecast origin.** Nếu đầu vào có sequence chứa cả tương lai của từng output position, bidirectional có thể leak. Chỉ dùng khi input window thực sự toàn bộ đã biết tại thời điểm dự báo và output semantics phù hợp.

**Tune trên test set.** Làm mất tính độc lập của kết quả cuối. Dùng validation cho model selection.

**Báo kết quả tốt nhất nhưng giấu failed runs.** Làm sai lệch đánh giá ổn định. Báo số lần chạy và quy tắc xử lý failure.

## 19. Bài tập thực hành

### Bài 1. Chọn kiến trúc theo yêu cầu

Một hệ thống cảm biến cần dự báo 24 bước tiếp theo từ 96 bước lịch sử. Hệ thống có hàng nghìn series, inference chạy theo batch trên CPU và cần giới hạn latency.

1. RNN, TCN và Transformer có ưu/nhược điểm gì trong bối cảnh này?
2. Thông tin nào còn thiếu trước khi chọn model?
3. Nêu một baseline và hai metric cần báo.

### Bài 2. Tính receptive field của TCN

TCN có 5 residual blocks. Mỗi block gồm 2 causal convolutions, kernel size K=3 và dilation theo thứ tự 1, 2, 4, 8, 16.

1. Tính receptive field lý thuyết.
2. Lookback bằng 80 có bao nhiêu bước đầu không ảnh hưởng output cuối theo kiến trúc này?
3. Đề xuất một thay đổi để tăng receptive field mà không tăng kernel size.

### Bài 3. Phát hiện leakage

Một nhóm tạo windows dài 48 bước, target horizon 12 bước. Họ shuffle toàn bộ windows rồi chia 80% train và 20% test.

1. Vì sao split này có nguy cơ leakage?
2. Mô tả time-based split phù hợp.
3. Vai trò của purge/gap là gì?

### Bài 4. Diễn giải kết quả

Một thí nghiệm cho kết quả: GRU có MAE thấp nhất ở horizon 1; TCN thấp nhất ở horizon 6; Transformer thấp nhất ở horizon 24 nhưng latency p95 cao nhất.

1. Vì sao không thể chọn model chỉ từ overall MAE?
2. Cần báo thêm metric nào?
3. Làm thế nào chọn model nếu production có latency budget?

### Bài 5. Đánh giá thống kê

Ba kiến trúc được chạy với 5 seeds trên cùng forecast origins. Sai số theo thời gian có tự tương quan.

1. Vì sao cần paired comparison?
2. Vì sao bootstrap từng timestamp độc lập có thể sai?
3. Đề xuất phương pháp tạo confidence interval.

### Bài 6. Thiết kế thí nghiệm hoàn chỉnh

Viết protocol so sánh RNN, TCN và Transformer cho một dataset chuỗi thời gian thực tế. Nêu task, split, lookback/horizon, preprocessing, model configurations, training budget, seeds, metrics, latency benchmark, statistical analysis và tiêu chí chọn model.

### Gợi ý tự đối chiếu

**Bài 1.**

TCN có thể song song hóa cửa sổ và thiết kế receptive field; GRU có thể gọn cho streaming nhưng recurrent steps tuần tự; Transformer có attention nhưng chi phí context và latency cần đo. Còn thiếu số feature, tần suất, hardware cụ thể, mức biến động, memory budget, known-future covariates và SLO. Baseline nên có seasonal naive; metric có thể là MAE/RMSE theo horizon và p95 latency.

**Bài 2.**

\[
R=1+2(K-1)(1+2+4+8+16)
=1+4(31)=125.
\]

Receptive field lớn hơn lookback 80 nên toàn bộ 80 bước đầu vào có thể nằm trong phạm vi ảnh hưởng lý thuyết. Có thể thêm block với dilation lớn hơn, hoặc tăng số block theo lịch dilation; sau thay đổi phải tính lại receptive field và kiểm tra padding.

**Bài 3.**

Các windows liền kề chia ngẫu nhiên có phần lớn input/target trùng thời gian, nên test không độc lập với train và có thể đưa thông tin tương lai vào quá trình học. Chia theo timeline: train trước, validation sau, test cuối; đảm bảo target intervals của train không vượt ranh giới. Purge/gap loại các origins có input/target windows chồng lấn theo cách có thể gây leakage.

**Bài 4.**

Thứ hạng đổi theo horizon nên overall average che mất trade-off. Báo MAE/RMSE theo từng horizon, per-series metrics, uncertainty và latency/memory. Nếu horizon 24 là mục tiêu chính nhưng Transformer vượt latency budget, cân nhắc TCN/GRU, tối ưu serving hoặc mô hình riêng cho horizon dài; quyết định phải theo SLO.

**Bài 5.**

Paired comparison dùng cùng origins để giảm nhiễu từ giai đoạn dữ liệu khác nhau. Timestamp có tự tương quan nên resampling độc lập phá cấu trúc temporal dependence và làm CI quá hẹp. Dùng block bootstrap trên contiguous time blocks hoặc resampling theo series/entity, nêu rõ block length và unit.

**Bài 6.**

Một protocol tốt khóa dataset version, split theo thời gian, fit scaler trên train, dùng cùng origins/lookback/horizon, tune từng kiến trúc trong cùng budget, chạy nhiều seeds, early stop theo validation, báo naive baseline, MAE/RMSE theo horizon, parameter count, train time, inference p50/p95, throughput, memory và block-bootstrap confidence intervals. Chọn model theo metric chính cùng latency/memory constraints và xác nhận trên test chỉ một lần sau khi khóa cấu hình.

## 20. Checklist so sánh RNN, TCN và Transformer

- **Task:** xác định forecast/classification target, horizon và forecast origins.
- **Data:** khóa dataset version, entity scope và filtering.
- **Split:** train/validation/test theo thời gian; purge overlap khi cần.
- **Preprocessing:** fit scaler/imputer trên train; giữ serving parity.
- **Inputs:** cùng lookback, feature set và known-future covariates.
- **Outputs:** cùng target dimensions và horizon.
- **Baselines:** naive, seasonal naive hoặc linear model.
- **RNN:** ghi GRU/LSTM, hidden size, layers và state policy.
- **TCN:** ghi kernel, dilation, blocks, channels và receptive field.
- **Transformer:** ghi context, positional encoding, d_model, heads, layers và mask.
- **Capacity:** báo parameter count và ngân sách tuning.
- **Training:** cùng optimizer policy, loss, early stopping và compute budget.
- **Seeds:** chạy nhiều lần, báo mean và uncertainty.
- **Quality:** MAE/RMSE theo horizon, series và subgroup.
- **Statistics:** paired comparison và block bootstrap khi phù hợp.
- **Efficiency:** train time, latency p50/p95, throughput và peak memory.
- **Reproducibility:** lưu config, seed, code version, checkpoint và hardware.
- **Decision:** chọn theo Pareto trade-off và production SLO.
- **Reporting:** không bịa benchmark; nêu giới hạn và phạm vi khái quát.

**Ghi nhớ:** RNN xử lý chuỗi bằng hidden state tuần tự; TCN dùng causal/dilated convolutions với receptive field xác định; Transformer dùng attention để kết nối các vị trí trong context và cần positional information. So sánh công bằng phải giữ cùng dữ liệu, temporal split, lookback, horizon, preprocessing, training budget và forecast origins. Đánh giá cả chất lượng theo horizon, độ ổn định qua seeds, latency, throughput và memory. Không có kiến trúc thắng trong mọi bối cảnh; lựa chọn cuối phải dựa trên bằng chứng của thí nghiệm và ràng buộc triển khai.

