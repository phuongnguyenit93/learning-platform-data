# Sequence autoencoder cho dữ liệu chuỗi

Nhiều dữ liệu được quan sát theo thứ tự thời gian hoặc thứ tự sự kiện: tín hiệu cảm biến, giá cổ phiếu, nhịp tim, chuỗi click, log hệ thống, văn bản và âm thanh. Giá trị của một thời điểm thường phụ thuộc vào các thời điểm trước đó. Nếu chỉ xem từng hàng dữ liệu độc lập, ta có thể bỏ mất nhịp điệu, xu hướng, trạng thái và quan hệ dài hạn.

**Sequence autoencoder** là mạng nơ-ron học cách nén một chuỗi đầu vào thành biểu diễn tiềm ẩn (latent representation), rồi giải mã biểu diễn đó để tái tạo chuỗi. Encoder phải giữ lại thông tin quan trọng của toàn chuỗi trong latent code; decoder dùng code này để khôi phục diễn tiến theo thứ tự. Mục tiêu huấn luyện thường là giảm sai số giữa chuỗi gốc và chuỗi tái tạo.

Sequence autoencoder có thể dùng RNN, LSTM, GRU, temporal convolution hoặc Transformer. Nó được ứng dụng cho học biểu diễn không giám sát, nén chuỗi, phát hiện bất thường, khử nhiễu và tiền huấn luyện mô hình chuỗi. Tuy nhiên, tái tạo tốt không đồng nghĩa dự đoán tương lai tốt, và latent code không tự động có ý nghĩa diễn giải được. Thiết kế dữ liệu, masking, cách chia thời gian và loss function quyết định chất lượng thực tế.

Bài học thuộc chương **Autoencoder** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này trình bày sequence autoencoder từ nguyên lý đến triển khai PyTorch, tập trung vào chuỗi thời gian nhiều biến nhưng mở rộng được sang các loại chuỗi khác.

Sau bài học, người học có thể:

1. Phân biệt sequence autoencoder với autoencoder cho dữ liệu không có thứ tự.
2. Mô tả encoder, latent bottleneck và decoder theo trục thời gian.
3. Chọn kiến trúc LSTM/GRU, temporal convolution hoặc Transformer phù hợp.
4. Xử lý chuỗi có độ dài khác nhau bằng padding, lengths và masks.
5. Chọn reconstruction loss cho dữ liệu liên tục, rời rạc và đa biến.
6. Huấn luyện, đánh giá và dùng reconstruction error cho anomaly detection.
7. Phân biệt tái tạo chuỗi với forecasting và tránh leakage trong time-series split.

## 1. Dữ liệu chuỗi và thứ tự thời gian

Một chuỗi có thể biểu diễn:

\[
X=(x_1,x_2,\ldots,x_T),
\]

trong đó \(T\) là số bước thời gian và \(x_t\) là quan sát tại bước \(t\). Với dữ liệu nhiều biến:

\[
x_t\in\mathbb R^F,\qquad
X\in\mathbb R^{T\times F},
\]

với \(F\) feature ở mỗi bước.

Ví dụ một chuỗi cảm biến có ba kênh nhiệt độ, áp suất và độ rung:

\[
x_t=[\text{temperature}_t,\text{pressure}_t,
\text{vibration}_t].
\]

Giá trị tại thời điểm hiện tại có thể phụ thuộc:

- Giá trị gần nhất và tốc độ thay đổi.
- Chu kỳ ngày/tuần hoặc nhịp hoạt động.
- Trạng thái trước đó của hệ thống.
- Tương quan giữa nhiều kênh.
- Sự kiện hiếm xảy ra trước đó.

### 1.1. Chuỗi đều và chuỗi không đều

Trong chuỗi lấy mẫu đều, khoảng cách giữa hai bước liên tiếp là cố định:

\[
t_{i+1}-t_i=\Delta t.
\]

Trong chuỗi không đều, timestamp có khoảng cách khác nhau. Nếu bỏ timestamp và coi mọi bước cách đều, mô hình có thể hiểu sai tốc độ biến thiên. Có thể đưa \(\Delta t\), timestamp encoding hoặc time embedding vào model; một lựa chọn khác là resample/interpolate khi việc đó phù hợp với miền dữ liệu.

### 1.2. Chuỗi rời rạc và liên tục

- Chuỗi liên tục: cảm biến, giá, âm thanh đã trích feature, tín hiệu sinh học.
- Chuỗi rời rạc: token văn bản, event IDs, trạng thái giao dịch.
- Chuỗi hỗn hợp: event type cùng timestamp, numerical attributes và categorical attributes.

Output decoder và reconstruction loss phải phù hợp kiểu dữ liệu. Không dùng MSE trực tiếp trên token ID như thể token là đại lượng số liên tục.

## 2. Autoencoder cơ bản và mở rộng sang chuỗi

Autoencoder thông thường có hai thành phần:

\[
z=f_\theta(x),\qquad
\hat x=g_\phi(z),
\]

trong đó \(f_\theta\) là encoder, \(g_\phi\) là decoder và \(z\) là latent code. Mô hình học bằng cách làm cho \(\hat x\) gần \(x\).

Với sequence autoencoder:

\[
Z=f_\theta(X),\qquad
\hat X=g_\phi(Z),
\]

latent \(Z\) phải tóm tắt thông tin liên quan của cả chuỗi hoặc một đoạn chuỗi. Decoder khôi phục thứ tự các bước:

\[
\hat X=(\hat x_1,\hat x_2,\ldots,\hat x_T).
\]

Điểm khác biệt là encoder/decoder cần xử lý thứ tự và phụ thuộc giữa các bước, không chỉ mã hóa một vector feature tĩnh.

## 3. Kiến trúc tổng quát

~~~mermaid
flowchart LR
    A["Sequence X: x1 ... xT"] --> B["Sequence encoder"]
    B --> C["Latent code z"]
    C --> D["Sequence decoder"]
    D --> E["Reconstructed sequence X-hat"]
    A --> F["Reconstruction loss"]
    E --> F
    F --> G["Backpropagation"]
~~~

Các thành phần:

1. **Input representation:** chuẩn hóa và mã hóa từng bước.
2. **Encoder:** đọc chuỗi theo thứ tự, tạo hidden states.
3. **Latent bottleneck:** nén thông tin chuỗi thành vector hoặc latent sequence.
4. **Decoder:** tạo lại chuỗi theo đúng thứ tự.
5. **Reconstruction objective:** đo khác biệt giữa input và output.

Latent bottleneck càng nhỏ thì mô hình càng phải nén mạnh; nhưng nếu quá nhỏ, thông tin quan trọng có thể bị mất. Nếu latent quá lớn, mô hình có thể học copy/identity mapping và không hình thành biểu diễn hữu ích.

## 4. Sequence-to-vector và sequence-to-sequence

### 4.1. Sequence-to-vector encoder

Encoder biến chuỗi thành một vector cố định:

\[
z\in\mathbb R^D.
\]

Với RNN/LSTM/GRU, có thể dùng hidden state cuối cùng hoặc pooling các hidden states. Với Transformer, có thể dùng một token tổng hợp (CLS), attention pooling hoặc mean pooling có mask.

Ưu điểm là latent code có kích thước cố định, thuận tiện cho clustering, retrieval hoặc downstream classification. Nhược điểm là chuỗi dài có thể khó nén vào một vector nhỏ.

### 4.2. Sequence-to-sequence decoder

Decoder biến latent code hoặc latent sequence thành output có \(T\) bước:

\[
\hat X\in\mathbb R^{T\times F}.
\]

Có thể dùng:

- Lặp vector latent ở mọi bước và dùng decoder RNN.
- Dùng latent code khởi tạo hidden/cell states của decoder.
- Dùng latent sequence làm memory cho cross-attention decoder.
- Dùng temporal convolution/upsampling để sinh lại chuỗi.

Với chuỗi biến độ dài, decoder cần biết output length hoặc dùng EOS/stop token trong chuỗi rời rạc.

## 5. Latent bottleneck và thông tin được giữ lại

Latent code là biểu diễn nén của chuỗi. Nó không nhất thiết giữ mọi chi tiết; mô hình ưu tiên thông tin giúp giảm reconstruction loss.

Các lựa chọn:

- **Single vector latent:** một vector tóm tắt toàn bộ chuỗi.
- **Temporal latent sequence:** một chuỗi latent ngắn hơn đầu vào.
- **Hierarchical latent:** latent ở nhiều mức thời gian/độ phân giải.
- **Per-window latent:** mỗi cửa sổ có code riêng, sau đó ghép hoặc pooling.

Single vector tiện cho anomaly score cấp chuỗi và clustering. Temporal latent giữ nhiều thông tin vị trí hơn, nhưng ít nén mạnh. Hierarchical representation hữu ích khi chuỗi có cả pattern ngắn hạn và dài hạn.

### 5.1. Nút thắt quá hẹp và quá rộng

Nếu \(D\) quá nhỏ:

- Mất thông tin về các biến ít phổ biến.
- Tái tạo đỉnh/đáy và transient kém.
- Mô hình chỉ giữ xu hướng trung bình.

Nếu \(D\) quá lớn:

- Mô hình có thể tái tạo gần như identity.
- Latent có thể ít hữu ích cho downstream tasks.
- Số tham số và nguy cơ overfit tăng.

Chọn latent dimension bằng validation, learning curves và chất lượng downstream; không có một tỷ lệ \(D/F/T\) phù hợp mọi dữ liệu.

## 6. Sequence autoencoder dùng RNN

Recurrent Neural Network cập nhật hidden state theo từng bước:

\[
h_t=\phi(W_xx_t+W_hh_{t-1}+b).
\]

Hidden state \(h_t\) mang thông tin từ các bước trước. RNN cơ bản có thể gặp vanishing/exploding gradients khi chuỗi dài.

### 6.1. LSTM

Long Short-Term Memory dùng các gate để điều tiết luồng thông tin:

\[
i_t=\sigma(W_i[x_t,h_{t-1}]+b_i),
\]
\[
f_t=\sigma(W_f[x_t,h_{t-1}]+b_f),
\]
\[
o_t=\sigma(W_o[x_t,h_{t-1}]+b_o),
\]
\[
\tilde c_t=\tanh(W_c[x_t,h_{t-1}]+b_c),
\]
\[
c_t=f_t\odot c_{t-1}+i_t\odot\tilde c_t,
\]
\[
h_t=o_t\odot\tanh(c_t).
\]

Trong đó \(i_t,f_t,o_t\) là input, forget và output gates. Cell state \(c_t\) giúp truyền thông tin dài hạn qua chuỗi.

### 6.2. GRU

Gated Recurrent Unit dùng update gate và reset gate, thường ít tham số hơn LSTM. GRU có thể là lựa chọn gọn khi cần mô hình chuỗi vừa phải hoặc compute hạn chế.

### 6.3. Encoder-decoder LSTM

Encoder đọc chuỗi và tạo hidden/cell state cuối; decoder dùng latent hoặc state đó để sinh lại chuỗi. Có thể:

- Chuyển trực tiếp hidden/cell state encoder sang decoder.
- Chiếu hidden state thành latent vector rồi chiếu ngược về decoder state.
- Dùng attention để decoder truy cập nhiều encoder states thay vì chỉ state cuối.

Attention có thể giảm nút thắt của một vector cố định, đặc biệt với chuỗi dài, nhưng làm latent representation khác với autoencoder vector cổ điển.

## 7. Sequence autoencoder dùng temporal convolution

Temporal Convolutional Network (TCN) dùng convolution một chiều theo trục thời gian. Với causal convolution, output tại thời điểm \(t\) chỉ phụ thuộc input ở \(t\) và quá khứ. Với non-causal convolution, có thể dùng cả ngữ cảnh hai phía cho tác vụ offline.

Dilated convolution mở rộng receptive field:

\[
y_t=\sum_{k=0}^{K-1}w_k x_{t-dk},
\]

trong đó \(d\) là dilation. Tăng dilation giúp nhìn xa hơn mà không cần tăng kernel size quá lớn.

TCN có thể chạy song song theo time dimension, nhưng receptive field bị giới hạn bởi depth/kernel/dilation. Nếu cần output cùng độ dài, decoder convolution có thể dùng upsampling hoặc temporal blocks.

## 8. Sequence autoencoder dùng Transformer

Transformer encoder tạo contextual representation bằng self-attention:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}+M
\right)V,
\]

trong đó \(M\) là attention mask, có thể chứa padding mask hoặc causal mask.

Transformer không tự biết thứ tự thời gian chỉ từ self-attention; cần positional encoding, relative position bias hoặc time embeddings. Decoder có thể dùng self-attention và cross-attention tới latent sequence.

### 8.1. Ưu và nhược điểm

- Attention nắm bắt phụ thuộc xa mà không phải truyền tuần tự qua từng bước.
- Có thể xử lý song song trên sequence trong training.
- Self-attention chuẩn có chi phí bộ nhớ/thời gian bậc \(O(T^2)\) theo độ dài chuỗi.
- Cần padding/attention masks chính xác cho chuỗi biến độ dài.
- Với streaming/causal tasks, phải ngăn attention nhìn vào tương lai.

## 9. Chọn kiến trúc theo dữ liệu

| Đặc điểm | Kiến trúc khởi đầu | Lý do |
|---|---|---|
| Chuỗi ngắn/vừa, dữ liệu không quá lớn | GRU/LSTM | Gọn, phù hợp phụ thuộc tuần tự |
| Chuỗi dài, cần song song hóa | Transformer hoặc TCN | Khả năng mở rộng theo kiến trúc |
| Tín hiệu có pattern cục bộ và cần causal inference | Causal TCN | Receptive field có thể kiểm soát |
| Chuỗi có biến đổi dài hạn/phụ thuộc xa | Transformer, LSTM có attention | Truy cập ngữ cảnh xa |
| Dữ liệu nhiều biến với quan hệ giữa kênh | RNN/Transformer đa biến | Học tương tác giữa feature channels |
| Chuỗi rất dài | Chunked/hierarchical encoder | Giảm memory và nén theo mức |

Không chọn kiến trúc chỉ theo độ dài. Tần suất lấy mẫu, số biến, số chuỗi độc lập, missingness, latency và ngân sách dữ liệu cũng quan trọng.

## 10. Chuẩn bị dữ liệu chuỗi

Trước khi huấn luyện, xác định:

- Đơn vị chuỗi: một người, một thiết bị, một phiên hoặc một tài liệu.
- Thứ tự: timestamp, event order hay token order.
- Sampling interval và timezone nếu có.
- Feature schema và đơn vị đo.
- Cách xử lý missing values, outliers và duplicate timestamps.
- Quy tắc cắt cửa sổ và độ dài tối thiểu/tối đa.

Một dataset batch thường được biểu diễn:

\[
X\in\mathbb R^{B\times T\times F},
\]

với \(B\) là batch size, \(T\) là padded sequence length và \(F\) là số feature. Chuỗi có độ dài khác nhau cần `lengths` hoặc `mask` để phân biệt dữ liệu thật với padding.

### 10.1. Windowing

Với chuỗi dài, thường tạo các cửa sổ trượt:

\[
X^{(i)}=X[i:i+W],
\]

trong đó \(W\) là window length. Nếu stride \(S<W\), các cửa sổ chồng lấn. Windowing tạo nhiều ví dụ nhưng các cửa sổ lân cận có thể rất tương quan; không được chia ngẫu nhiên chúng sang train và test nếu chúng đến từ cùng chuỗi gốc và mục tiêu là đánh giá trên giai đoạn mới.

### 10.2. Chuẩn hóa feature

Với feature liên tục, thường chuẩn hóa theo mean/std của train set:

\[
\tilde x_{t,f}=
\frac{x_{t,f}-\mu_f^{\mathrm{train}}}
{\sigma_f^{\mathrm{train}}+\epsilon}.
\]

Lưu \(\mu_f,\sigma_f\) và dùng lại khi validation/inference. Không tính thống kê trên toàn bộ dữ liệu trước khi split vì có thể đưa thông tin phân phối của tương lai/test vào preprocessing.

Với feature có scale rất khác nhau, không chuẩn hóa có thể khiến loss bị chi phối bởi kênh có trị số lớn. Với categorical features, dùng embedding/one-hot phù hợp thay vì z-score mã số category.

## 11. Chuỗi biến độ dài: padding và masking

Để tạo batch, các chuỗi ngắn thường được pad đến độ dài lớn nhất trong batch. Padding chỉ là giá trị lấp chỗ trống, không phải quan sát thật. Nếu loss tính trên padding, mô hình bị tối ưu theo các giá trị nhân tạo.

Cho lengths:

\[
\ell_b\in\{1,\ldots,T\},
\]

mask:

\[
m_{b,t}=
\begin{cases}
1,&t<\ell_b,\\
0,&t\ge\ell_b.
\end{cases}
\]

Masked reconstruction loss:

\[
\mathcal L=
\frac{
\sum_{b,t,f}m_{b,t}
\left(x_{b,t,f}-\hat x_{b,t,f}\right)^2
}{
F\sum_{b,t}m_{b,t}
}.
\]

Mẫu số là số phần tử feature hợp lệ, không phải tổng số phần tử sau padding.

### 11.1. Padding cho RNN

PyTorch có `pack_padded_sequence` để LSTM/GRU bỏ qua phần padding khi encoder đọc chuỗi. `lengths` cần là số nguyên dương; thường truyền lengths trên CPU. Khi dùng `enforce_sorted=False`, batch không cần sắp xếp trước theo độ dài.

### 11.2. Padding cho Transformer

Transformer cần attention padding mask. Nếu không mask, token padding có thể tham gia self-attention và ảnh hưởng representation. Cần kiểm tra quy ước mask của framework: một số API dùng `True` để đánh dấu vị trí cần che, API khác dùng `1` cho vị trí hợp lệ.

### 11.3. Decoder output

Decoder có thể tạo output đến độ dài \(T_{\max}\) trong batch; masked loss chỉ tính đến từng `length`. Khi inference, cắt output về length thật của từng chuỗi. Với chuỗi rời rạc autoregressive, decoder có thể dừng theo EOS token thay vì biết trước length.

## 12. Reconstruction loss

Mục tiêu cơ bản:

\[
\mathcal L_{\mathrm{rec}}=
\frac{1}{N_{\mathrm{valid}}}
\sum_{(b,t,f)\in\Omega}
\ell(x_{b,t,f},\hat x_{b,t,f}),
\]

trong đó \(\Omega\) là tập vị trí hợp lệ, không gồm padding/missing positions.

### 12.1. Mean Squared Error (MSE)

\[
\operatorname{MSE}=
\frac1N\sum_i(x_i-\hat x_i)^2.
\]

MSE phạt mạnh sai số lớn, phù hợp dữ liệu liên tục có noise gần Gaussian và thang đo đã chuẩn hóa. Outlier có thể chi phối loss.

### 12.2. Mean Absolute Error (MAE)

\[
\operatorname{MAE}=
\frac1N\sum_i|x_i-\hat x_i|.
\]

MAE ít nhạy với outlier hơn MSE, nhưng gradient có độ lớn gần hằng số ngoài điểm 0. Nó có thể phù hợp khi sai số lớn không nên bị phạt bình phương.

### 12.3. Huber/Smooth L1

Huber loss kết hợp bình phương gần 0 và tuyến tính ở sai số lớn:

\[
\ell_\delta(e)=
\begin{cases}
\frac12e^2,&|e|\le\delta,\\
\delta(|e|-\frac12\delta),&|e|>\delta.
\end{cases}
\]

Đây là lựa chọn trung gian khi dữ liệu có outliers nhưng vẫn muốn loss trơn quanh 0.

### 12.4. Probabilistic reconstruction

Thay vì dự đoán một giá trị duy nhất, decoder có thể dự đoán phân phối:

\[
p_\theta(x_t\mid z).
\]

Ví dụ Gaussian decoder dự đoán mean \(\mu_t\) và variance \(\sigma_t^2\), rồi tối ưu negative log-likelihood. Cách này mô tả uncertainty và cho phép noise khác nhau theo feature/time. Cần ràng buộc variance dương (ví dụ softplus trên log-scale hoặc variance parameterization phù hợp).

### 12.5. Loss cho chuỗi rời rạc

Với token sequence, decoder dự đoán logits trên vocabulary và dùng cross-entropy tại các vị trí hợp lệ:

\[
\mathcal L_{\mathrm{CE}}=
-\frac1{N_{\mathrm{tokens}}}
\sum_{b,t:m_{b,t}=1}
\log p_\theta(x_{b,t}\mid z).
\]

Token PAD phải bị bỏ qua trong loss. Nếu dùng EOS, cần thống nhất quy tắc có tính EOS vào loss hay không.

### 12.6. Loss có trọng số theo feature/time

Nếu một số feature quan trọng hơn hoặc có đơn vị/độ nhiễu khác nhau, có thể dùng trọng số:

\[
\mathcal L=
\frac{\sum_{b,t,f}m_{b,t}w_f
\ell(x_{b,t,f},\hat x_{b,t,f})}
{\sum_{b,t,f}m_{b,t}w_f}.
\]

Trọng số phải được chọn theo mục tiêu/validation, không điều chỉnh bằng test. Chuẩn hóa feature trước khi dùng weighted loss để một kênh không chi phối chỉ vì đơn vị lớn.

## 13. Tái tạo điểm hay tái tạo cấu trúc?

MSE theo từng bước đánh giá sai khác tại cùng timestamp. Tuy nhiên, trong một số tác vụ, hình dạng và cấu trúc chuỗi quan trọng hơn việc khớp từng điểm:

- Xu hướng (trend) và mùa vụ.
- Đỉnh/đáy và thời điểm xuất hiện.
- Tương quan giữa các kênh.
- Tần số/chu kỳ.
- Đạo hàm hoặc tốc độ thay đổi.

Có thể kết hợp nhiều loss:

\[
\mathcal L=
\lambda_{\mathrm{point}}\mathcal L_{\mathrm{point}}
+\lambda_{\mathrm{diff}}\mathcal L_{\mathrm{diff}}
+\lambda_{\mathrm{freq}}\mathcal L_{\mathrm{freq}}.
\]

Ví dụ difference loss:

\[
\mathcal L_{\mathrm{diff}}=
\frac1{T-1}\sum_{t=2}^{T}
\left|
(x_t-x_{t-1})-(\hat x_t-\hat x_{t-1})
\right|.
\]

Loss phụ giúp giữ thay đổi theo thời gian, nhưng có thể làm mô hình nhạy với noise. Dynamic Time Warping (DTW) thường hữu ích như metric so sánh chuỗi lệch thời gian, nhưng DTW chuẩn không phải loss differentiable đơn giản; các biến thể soft-DTW có thể dùng trong training với chi phí tính toán riêng.

## 14. Decoder: lặp latent hay autoregressive?

### 14.1. Repeated-latent decoder

Lặp latent vector \(z\) ở mọi bước:

\[
u_t=z,\quad t=1,\ldots,T,
\]

sau đó decoder RNN xử lý chuỗi \(u_1,\ldots,u_T\). Cách này đơn giản và không cần target trước đó làm input. Hidden state decoder tạo biến thiên theo thời gian.

Hạn chế: nếu decoder quá mạnh hoặc nhận thêm skip connections từ input, nó có thể tái tạo mà không cần dùng latent code nhiều; cần kiểm tra latent có thực sự mang thông tin hay không.

### 14.2. Autoregressive decoder

Decoder dự đoán từng bước dựa trên latent và output trước đó:

\[
p_\theta(x_t\mid x_{<t},z).
\]

Trong training, có thể dùng **teacher forcing**: input tại bước \(t\) là ground-truth \(x_{t-1}\). Khi inference, dùng output dự đoán ở bước trước. Teacher forcing giúp tối ưu dễ hơn nhưng tạo exposure bias: mô hình train trên tiền tố đúng, inference lại phải xử lý tiền tố có lỗi.

### 14.3. Attention decoder

Decoder có thể attention lên các encoder hidden states:

\[
c_t=\sum_{s=1}^{T}\alpha_{t,s}h_s,
\]

trong đó \(\alpha_{t,s}\) là attention weights. Context \(c_t\) cho phép decoder truy cập thông tin ở từng thời điểm thay vì chỉ dùng một vector cuối.

## 15. Denoising sequence autoencoder

Denoising autoencoder nhận chuỗi bị biến đổi/nhiễu \(X'\), nhưng mục tiêu tái tạo chuỗi sạch \(X\):

\[
X'=q(\tilde X\mid X),\qquad
\hat X=g_\phi(f_\theta(X')).
\]

Các corruption có thể gồm:

- Thêm Gaussian noise vào feature liên tục.
- Mask ngẫu nhiên một số bước thời gian.
- Che một số kênh feature.
- Dropout event/token.
- Jitter timestamp hoặc time warping nhẹ nếu vẫn giữ semantics.

Mô hình phải học cấu trúc ổn định thay vì sao chép input. Tuy nhiên, corruption quá mạnh có thể làm mất thông tin cần tái tạo; cần kiểm tra mức noise trên validation.

## 16. Regularization và ngăn mô hình copy input

Một autoencoder có năng lực quá lớn có thể học identity mapping. Các cách kiểm soát:

- Latent dimension nhỏ hơn input representation.
- Weight decay và dropout.
- Denoising/masking corruption.
- Contractive penalty hoặc sparsity penalty trên latent.
- Giới hạn decoder capacity.
- Dùng latent sequence downsampled thay vì truyền toàn bộ input.

Regularization cần gắn với mục tiêu. Nếu mô hình phải tái tạo tín hiệu chính xác trong ứng dụng, bottleneck quá mạnh hoặc corruption quá lớn sẽ làm mất chi tiết cần thiết.

### 16.1. Sparse latent

Có thể khuyến khích latent activation thưa:

\[
\mathcal L_{\mathrm{total}}=
\mathcal L_{\mathrm{rec}}+
\lambda\|z\|_1.
\]

Penalty L1 có thể tạo latent gọn, nhưng scale latent cần được kiểm soát để \(\lambda\) có ý nghĩa. Không phải mọi sequence autoencoder đều cần sparse code.

## 17. Ví dụ PyTorch: LSTM sequence autoencoder

Ví dụ này xây một sequence autoencoder cho chuỗi nhiều biến liên tục:

- Input có shape `[B, T, F]`.
- Chuỗi có thể có độ dài khác nhau, được pad theo batch.
- Encoder LSTM dùng packed sequence để bỏ qua padding.
- Hidden state cuối được chiếu thành latent vector `z`.
- Decoder LSTM nhận `z` lặp tại từng timestep và được khởi tạo từ `z`.
- Output có shape `[B, T, F]`; loss chỉ tính trên timestep hợp lệ.

### 17.1. Model

~~~python
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence

class LSTMSequenceAutoencoder(nn.Module):
    def __init__(
        self,
        input_dim,
        hidden_dim=64,
        latent_dim=32,
    ):
        super().__init__()
        self.encoder = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            batch_first=True,
        )
        self.to_latent = nn.Linear(hidden_dim, latent_dim)

        self.init_decoder_h = nn.Linear(latent_dim, hidden_dim)
        self.init_decoder_c = nn.Linear(latent_dim, hidden_dim)
        self.decoder = nn.LSTM(
            input_size=latent_dim,
            hidden_size=hidden_dim,
            batch_first=True,
        )
        self.output_layer = nn.Linear(hidden_dim, input_dim)

    def forward(self, x, lengths):
        # x: [B, T, F], lengths: [B] (số bước hợp lệ)
        packed = pack_padded_sequence(
            x,
            lengths.detach().cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        _, (h_n, _) = self.encoder(packed)

        z = self.to_latent(h_n[-1])  # [B, latent_dim]
        decoder_input = z.unsqueeze(1).expand(
            -1, x.size(1), -1
        )  # [B, T, latent_dim]

        h0 = torch.tanh(self.init_decoder_h(z)).unsqueeze(0)
        c0 = torch.tanh(self.init_decoder_c(z)).unsqueeze(0)
        decoded, _ = self.decoder(decoder_input, (h0, c0))
        reconstruction = self.output_layer(decoded)
        return reconstruction, z
~~~

Đây là decoder lặp latent, không phải autoregressive decoder. `lengths` phải là số nguyên dương không vượt quá `T`; batch được pad theo chiều time. Ví dụ dùng một layer và một hướng cho encoder/decoder nên `h_n[-1]` có shape `[B, hidden_dim]`. Nếu dùng nhiều layer hoặc bidirectional encoder, cần ghép/chọn đúng hidden states trước khi chiếu latent.

### 17.2. Collate chuỗi có độ dài khác nhau

~~~python
import torch
from torch.nn.utils.rnn import pad_sequence

def collate_sequences(sequences):
    # Mỗi phần tử: Tensor [T_i, F], T_i >= 1
    lengths = torch.tensor(
        [sequence.size(0) for sequence in sequences],
        dtype=torch.long,
    )
    padded = pad_sequence(
        sequences,
        batch_first=True,
        padding_value=0.0,
    )
    return padded, lengths
~~~

`pad_sequence` pad ở cuối mỗi chuỗi. Nếu dùng left padding, cách xử lý lengths/position sẽ khác. Không trộn chuỗi có số feature khác nhau trong cùng batch nếu chưa có quy tắc schema/feature mapping.

### 17.3. Masked reconstruction loss

~~~python
import torch

def masked_mse(reconstruction, target, lengths):
    # reconstruction, target: [B, T, F]
    batch_size, max_length, num_features = target.shape
    time_index = torch.arange(
        max_length, device=target.device
    ).unsqueeze(0)
    valid_steps = time_index < lengths.to(target.device).unsqueeze(1)
    mask = valid_steps.unsqueeze(-1).to(target.dtype)

    squared_error = (reconstruction - target).square() * mask
    denominator = (
        valid_steps.sum() * num_features
    ).clamp_min(1)
    return squared_error.sum() / denominator
~~~

Loss chia cho số phần tử feature thực sự hợp lệ. Nếu chỉ chia cho `B*T*F`, batch có nhiều padding sẽ có loss thấp giả tạo.

### 17.4. Train loop tối giản

~~~python
import torch

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
model = LSTMSequenceAutoencoder(
    input_dim=feature_dim,
    hidden_dim=64,
    latent_dim=32,
).to(device)
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-5,
)

for padded_sequences, lengths in train_loader:
    padded_sequences = padded_sequences.to(device)

    model.train()
    optimizer.zero_grad(set_to_none=True)
    reconstruction, latent = model(
        padded_sequences, lengths
    )
    loss = masked_mse(
        reconstruction, padded_sequences, lengths
    )
    loss.backward()
    torch.nn.utils.clip_grad_norm_(
        model.parameters(), max_norm=1.0
    )
    optimizer.step()
~~~

`feature_dim` là số kênh đầu vào và `train_loader` trả `(padded_sequences, lengths)` từ `collate_sequences`. `lengths` có thể giữ trên CPU cho `pack_padded_sequence`; loss tự chuyển lengths sang device của target. Trong ví dụ này, dữ liệu padding bằng 0 và loss mask theo lengths.

### 17.5. Dữ liệu có missing values

Nếu một timestep có một số feature bị thiếu, `lengths` không đủ để mask từng phần tử. Tạo thêm `observed_mask` có shape `[B,T,F]`, trong đó 1 biểu thị giá trị quan sát được:

~~~python
def masked_mse_with_missing(
    reconstruction, target, lengths, observed_mask
):
    batch_size, max_length, num_features = target.shape
    time_index = torch.arange(
        max_length, device=target.device
    ).unsqueeze(0)
    valid_steps = (
        time_index < lengths.to(target.device).unsqueeze(1)
    )
    valid = (
        valid_steps.unsqueeze(-1)
        & observed_mask.to(target.device).bool()
    )
    valid = valid & torch.isfinite(target)

    safe_target = torch.nan_to_num(
        target, nan=0.0, posinf=0.0, neginf=0.0
    )
    squared_error = (
        reconstruction - safe_target
    ).square() * valid.to(target.dtype)
    return squared_error.sum() / valid.sum().clamp_min(1)
~~~

Ví dụ thay NaN và giá trị vô hạn bằng 0 chỉ để phép tính số học không tạo NaN/Inf; mask bảo đảm các vị trí không hợp lệ không tham gia loss. Cần cân nhắc thêm missingness indicators làm input vì bản thân việc thiếu dữ liệu có thể mang thông tin. Không thay mọi missing value bằng 0 rồi xem đó là quan sát thật.

## 18. Teacher forcing cho autoregressive decoder

Với decoder autoregressive, target sequence được dịch một bước để tạo decoder inputs. Ví dụ với chuỗi liên tục:

\[
\text{decoder input}=[\text{BOS},x_1,\ldots,x_{T-1}],
\]

\[
\text{decoder target}=[x_1,x_2,\ldots,x_T].
\]

BOS là start vector/token đã quy ước. Với chuỗi liên tục, BOS có thể là vector học được hoặc vector zero; cần giữ nhất quán.

Pseudo-code:

~~~python
# x: [B, T, F], bos: [B, 1, F]
decoder_input = torch.cat([bos, x[:, :-1]], dim=1)
decoder_output, _ = decoder(
    decoder_input,
    initial_state_from_latent(z),
)
prediction = output_layer(decoder_output)
loss = masked_loss(prediction, x, lengths)
~~~

Trong inference, không có ground-truth \(x_{t-1}\); decoder phải nhận dự đoán ở bước trước. Nếu dùng teacher forcing 100% khi train, cần đánh giá lỗi tích lũy khi inference. Scheduled sampling hoặc sequence-level training là các lựa chọn nâng cao, nhưng có trade-off và không thay thế validation theo cách triển khai thật.

## 19. Đánh giá sequence reconstruction

Không chỉ xem training loss. Nên đo:

- Reconstruction MAE/MSE trên validation và test.
- Metric theo từng feature/channel.
- Sai số theo độ dài chuỗi.
- Sai số ở đoạn chuyển trạng thái, transient, peak và trough.
- Tương quan giữa chuỗi gốc/tái tạo.
- Khả năng giữ chu kỳ, trend và cross-channel relationships.

### 19.1. Visual inspection

Vẽ chuỗi gốc và tái tạo trên cùng trục thời gian. Với nhiều feature, xem từng kênh và các đoạn quan trọng. Một mô hình có MSE thấp vẫn có thể làm mượt mất spike ngắn hoặc lệch pha một chu kỳ.

### 19.2. Đánh giá latent representation

Có thể dùng latent vectors cho:

- Clustering chuỗi tương tự.
- Retrieval các chuỗi gần nhau.
- Classification/regression downstream.
- Visualization bằng PCA/UMAP.

Không diễn giải cụm latent là trạng thái có ý nghĩa nếu chưa xác minh bằng nhãn/metadata độc lập. Latent có thể chủ yếu mã hóa thiết bị, người dùng, độ dài hoặc scale thay vì hiện tượng cần nghiên cứu.

## 20. Ứng dụng: phát hiện bất thường bằng reconstruction error

Ý tưởng phổ biến là huấn luyện autoencoder trên dữ liệu được xem là bình thường. Mô hình học các pattern thường gặp; chuỗi bất thường có thể được tái tạo kém hơn và có reconstruction error cao.

Với chuỗi \(X\), anomaly score:

\[
s(X)=\frac{1}{N_{\mathrm{valid}}}
\sum_{t,f}m_{t,f}\,
\ell(x_{t,f},\hat x_{t,f}).
\]

Có thể tạo score cấp timestep:

\[
s_t=\frac{1}{F_t}
\sum_f m_{t,f}\ell(x_{t,f},\hat x_{t,f}),
\]

để định vị đoạn bất thường. Cách tính cần xử lý scale từng feature; một kênh có variance lớn có thể chi phối score.

### 20.1. Chọn threshold

Threshold \(\tau\) biến score thành quyết định:

\[
\hat y=\mathbb 1[s(X)>\tau].
\]

Một cách khởi đầu là lấy percentile cao của reconstruction scores trên validation set bình thường. Ví dụ threshold ở percentile 99 sẽ gắn cờ khoảng 1% điểm validation bình thường trong điều kiện phân phối tương tự; nó không bảo đảm false-positive rate production đúng 1%.

Nếu có validation labels, chọn threshold theo precision/recall hoặc chi phí false alarm/miss. Không chọn threshold bằng test labels.

### 20.2. Giới hạn của reconstruction anomaly detection

- Một bất thường có thể được tái tạo tốt nếu gần pattern bình thường trong feature space.
- Một thay đổi bình thường nhưng hiếm có thể tạo error cao.
- Nếu train set nhiễm anomaly, mô hình có thể học tái tạo chúng.
- Concept drift làm phân phối bình thường thay đổi theo thời gian.
- Window score và point score có thể khác nhau; overlap windows làm các score tương quan.

Do đó, reconstruction error là tín hiệu phát hiện, không phải bằng chứng tự đủ về bất thường. Cần audit false positives/negatives và so sánh với baseline như forecasting residual hoặc density-based methods.

## 21. Ứng dụng: denoising và imputation

### 21.1. Denoising

Input là chuỗi nhiễu, target là chuỗi sạch hoặc một phiên bản được xem là tham chiếu. Có thể huấn luyện với noise được mô phỏng hoặc cặp noisy/clean:

\[
\hat X=g_\phi(f_\theta(X_{\mathrm{noisy}})),
\qquad
\mathcal L=\ell(\hat X,X_{\mathrm{clean}}).
\]

Nếu noise trong production khác noise augmentation, chất lượng có thể giảm. Cần đánh giá theo từng loại noise và SNR.

### 21.2. Imputation

Có thể che một số vị trí quan sát trong input rồi yêu cầu decoder khôi phục chúng. Loss chỉ tính trên các vị trí bị che (hoặc kết hợp với observed positions tùy mục tiêu):

\[
\mathcal L_{\mathrm{mask}}=
\frac{\sum_{b,t,f}r_{b,t,f}
\ell(x_{b,t,f},\hat x_{b,t,f})}
{\sum_{b,t,f}r_{b,t,f}},
\]

trong đó \(r=1\) tại các vị trí được chọn làm target imputation.

Phải phân biệt giá trị bị che có ground truth (được dùng làm target) với giá trị vốn không được quan sát. Không thể tính reconstruction loss trên vị trí không có target thật.

## 22. Sequence autoencoder và forecasting

Tái tạo và dự báo là hai mục tiêu khác nhau:

- **Reconstruction:** nhận chuỗi \(x_{1:T}\), tái tạo lại \(x_{1:T}\).
- **Forecasting:** nhận lịch sử \(x_{1:T}\), dự đoán tương lai \(x_{T+1:T+H}\).

Một sequence autoencoder có thể học representation dùng cho forecasting downstream, nhưng việc tái tạo input không tự động huấn luyện mô hình dự báo tương lai.

### 22.1. Forecasting autoencoder

Có thể dùng encoder nén context:

\[
z=f_\theta(x_{1:T}),
\]

sau đó decoder dự báo horizon:

\[
\hat x_{T+1:T+H}=g_\phi(z,H).
\]

Loss tính trên future target:

\[
\mathcal L_{\mathrm{forecast}}=
\frac1{HF}\sum_{h=1}^{H}\sum_f
\ell(x_{T+h,f},\hat x_{T+h,f}).
\]

Trong training, encoder chỉ nhận context đến \(T\). Không đưa future values vào encoder, normalization, imputation hoặc feature construction. Với autoregressive forecasting, decoder có thể dùng previous targets trong teacher forcing nhưng inference phải tự sinh.

### 22.2. Causal và non-causal encoder

Bidirectional LSTM/Transformer encoder có thể dùng cả quá khứ và tương lai trong cửa sổ input; phù hợp offline reconstruction khi toàn chuỗi đã có. Với online anomaly detection hoặc real-time forecasting, nếu output tại \(t\) được dùng ngay tại \(t\), không được để encoder nhìn thấy dữ liệu sau \(t\).

Có thể dùng causal TCN, unidirectional RNN hoặc causal attention mask. Cần đánh giá latency và lookahead thật của pipeline.

## 23. Chia train/validation/test cho time series

Đây là bước quan trọng để kết quả không bị lạc quan giả.

### 23.1. Temporal split

Với dữ liệu một nguồn theo thời gian, thường chia theo thứ tự:

- Train: giai đoạn sớm.
- Validation: giai đoạn tiếp theo.
- Test: giai đoạn muộn nhất.

Nếu triển khai trên thiết bị/người dùng mới, cần group split theo entity ngoài temporal split. Nếu mục tiêu là dự báo tương lai, không random split các timestep/cửa sổ.

### 23.2. Split trước khi tạo sliding windows

Giả sử chuỗi dài 10.000 bước, tạo cửa sổ dài 100 với stride 1. Hai cửa sổ liên tiếp chia sẻ 99/100 quan sát. Nếu tạo windows rồi random split, train/test gần như chứa cùng dữ liệu.

Quy trình an toàn:

1. Chia chuỗi gốc theo thời gian hoặc group.
2. Tạo windows riêng trong từng split.
3. Loại windows cắt qua ranh giới split hoặc áp dụng embargo/gap phù hợp.
4. Fit scaler trên train, sau đó transform validation/test.

Các tham số preprocessing như scaler, imputer và feature selection chỉ được fit bằng phần train; sau đó áp dụng nguyên trạng cho validation/test.

### 23.3. Lookback, horizon và embargo

Với forecasting, mỗi sample có lookback \(W\) và horizon \(H\). Cần đảm bảo target của train không trùng/nhìn thấy target của validation/test. Nếu các sample chồng lấn ở ranh giới, có thể cần gap ít nhất bằng horizon hoặc theo dependency/labeling window của bài toán.

## 24. Đánh giá mô hình

### 24.1. Reconstruction metrics

| Metric | Ý nghĩa | Lưu ý |
|---|---|---|
| MAE | Sai số tuyệt đối trung bình | Dễ diễn giải theo đơn vị feature |
| MSE/RMSE | Phạt mạnh sai số lớn | Nhạy với outliers |
| Huber | Trung gian giữa MAE và MSE | Cần chọn delta |
| DTW distance | So khớp chuỗi có lệch thời gian | Tốn tính toán, không thay thế pointwise metrics |
| Correlation | Mức đồng biến của chuỗi | Tương quan cao không bảo đảm sai số nhỏ |

Với nhiều feature, báo metric từng feature và macro average; metric tổng hợp có thể che khuất kênh bị tái tạo kém.

### 24.2. Anomaly detection metrics

- Precision, recall, F1 theo threshold.
- ROC-AUC và PR-AUC/AUPRC.
- False positives trên một đơn vị thời gian.
- Event-level detection rate và detection delay.
- Metric theo thiết bị, nguồn, mức độ anomaly.

Nếu anomaly hiếm, PR-AUC và false alarm rate thường hữu ích hơn accuracy. Cần nêu rõ đánh giá point-adjusted hay event-based vì các quy tắc điều chỉnh theo đoạn có thể làm điểm số thay đổi lớn.

### 24.3. Forecasting metrics

MAE, RMSE, MASE hoặc sMAPE có thể phù hợp tùy dữ liệu. MAPE không ổn định khi target bằng/gần 0. Báo metric theo horizon vì sai số thường tăng khi dự báo xa.

### 24.4. Downstream representation

Nếu mục tiêu là học representation, đánh giá thêm linear probe hoặc fine-tune trên task có nhãn. Reconstruction loss thấp chỉ cho thấy mô hình tái tạo tốt theo loss đã chọn; nó không chứng minh latent hữu ích cho mọi tác vụ.

## 25. Regularization và lựa chọn hyperparameters

Các tham số quan trọng:

- Latent dimension.
- Encoder/decoder depth và hidden size.
- Window length, stride và sampling interval.
- Dropout, weight decay và corruption strength.
- Reconstruction loss và feature weights.
- Learning rate, batch size và gradient clipping.
- Teacher forcing ratio nếu decoder autoregressive.

Nên thay đổi từng nhóm tham số có kiểm soát. Dùng validation theo thời gian/group phù hợp, early stopping và nhiều seed nếu dữ liệu đủ. Không tối ưu hyperparameters dựa trên test.

## 26. Các biến thể autoencoder cho chuỗi

| Biến thể | Ý tưởng | Khi hữu ích |
|---|---|---|
| Denoising sequence AE | Tái tạo chuỗi sạch từ input bị nhiễu | Học đặc trưng ổn định, khử nhiễu |
| Variational sequence AE | Latent là phân phối \(q(z\mid X)\) | Sinh chuỗi, regularize latent space |
| Convolutional sequence AE | Temporal conv encoder/decoder | Pattern cục bộ, tính toán song song |
| Transformer sequence AE | Attention encoder/decoder | Phụ thuộc dài, chuỗi dài vừa |
| Masked sequence model | Dự đoán phần bị che | Pretraining khi có nhiều dữ liệu chưa nhãn |
| Hierarchical sequence AE | Nén theo nhiều thang thời gian | Chuỗi dài, pattern đa độ phân giải |

VAE thêm KL divergence vào objective:

\[
\mathcal L_{\mathrm{VAE}}=
\mathbb E_{q_\phi(z\mid X)}
[-\log p_\theta(X\mid z)]
+\beta D_{\mathrm{KL}}
(q_\phi(z\mid X)\|p(z)).
\]

Đây là biến thể xác suất; không nên nhầm loss reconstruction thuần của autoencoder xác định với ELBO của VAE.

## 27. Chuỗi không đều và timestamp

Nếu các bước không cách đều, index \(t\) không đại diện cho cùng một khoảng thời gian. Một thay đổi 10 đơn vị trong 1 giây khác với thay đổi 10 đơn vị trong 1 ngày.

Các lựa chọn:

- Resample về lưới thời gian đều nếu có thể nội suy hợp lý.
- Thêm \(\Delta t_t=t_t-t_{t-1}\) làm feature.
- Thêm timestamp/calendar embeddings như giờ, ngày, mùa vụ.
- Dùng time-aware recurrent/attention layers.
- Giữ event sequence và đưa elapsed time vào encoder.

Không nội suy qua khoảng trống quá dài hoặc qua ranh giới trạng thái nếu điều đó tạo tín hiệu giả. Với categorical events, giữ event order và elapsed time có thể tốt hơn resampling.

## 28. Nhiều chuỗi và nhiều kênh

Một batch có thể gồm chuỗi từ nhiều thiết bị/người dùng. Cần xác định mô hình học:

- Pattern chung giữa các chuỗi.
- Khác biệt cố hữu theo entity.
- Quan hệ giữa các feature channels.
- Context metadata như loại thiết bị, địa điểm hoặc điều kiện hoạt động.

Nếu mỗi entity có scale riêng, có thể chuẩn hóa theo train statistics toàn cục hoặc per-entity statistics tùy deployment. Per-entity normalization cần có đủ lịch sử và không dùng dữ liệu tương lai để tính thống kê.

### 28.1. Channel independence và channel mixing

Một số kiến trúc xử lý từng kênh độc lập theo thời gian rồi kết hợp sau; cách khác trộn feature channels ở mỗi layer. Channel mixing hữu ích khi quan hệ giữa biến mang thông tin, nhưng có thể overfit nếu số chuỗi độc lập ít.

### 28.2. Missingness pattern

Trong dữ liệu y tế/IoT, việc một sensor ngừng gửi có thể mang thông tin. Ngoài imputation, có thể thêm:

- Observed/missing indicator.
- Thời gian từ lần quan sát gần nhất.
- Số lần missing trong cửa sổ.
- Sensor/device status.

Chỉ dùng các tín hiệu này nếu chúng có sẵn tại thời điểm inference và phù hợp với chính sách dữ liệu.

## 29. Sequence autoencoder cho văn bản và event tokens

Với chuỗi token rời rạc, pipeline thường là:

1. Tokenize chuỗi và thêm BOS/EOS/PAD theo quy ước.
2. Tra embedding cho token IDs.
3. Encoder RNN/Transformer tạo latent code.
4. Decoder sinh logits trên vocabulary.
5. Tính cross-entropy trên token positions hợp lệ.

Không dùng MSE giữa token IDs. Token ID chỉ là chỉ số trong vocabulary; khoảng cách số giữa hai ID không biểu diễn độ giống ngữ nghĩa.

### 29.1. Latent vector và giải mã token

Encoder có thể tạo vector \(z\); decoder khởi tạo từ \(z\) và dự đoán từng token. Nếu dùng EOS, inference dừng khi sinh EOS hoặc đạt maximum length.

### 29.2. Teacher forcing và exposure bias

Trong training, decoder nhận token đúng trước đó; khi inference, nó nhận token do chính nó sinh. Một lỗi nhỏ ở đầu chuỗi có thể ảnh hưởng các bước sau. Vì vậy, đánh giá bằng free-running generation, không chỉ teacher-forced loss.

### 29.3. Chuỗi sự kiện

Với event IDs (ví dụ click, purchase, login), có thể dùng embedding cho event type và kết hợp time-gap, numeric attributes. Decoder dự đoán event type bằng cross-entropy và time gap bằng regression hoặc likelihood riêng. Cần thiết kế loss riêng cho từng trường đầu ra.

## 30. Giải thích và kiểm tra latent code

Latent \(z\) thường không có trục ý nghĩa cố định. Có thể khảo sát:

- Correlation giữa latent dimensions và các thống kê chuỗi.
- Latent interpolation giữa hai chuỗi.
- Nearest-neighbor retrieval trong latent space.
- Clustering và kiểm tra phân bố nhãn/metadata.
- Linear probe cho downstream targets.
- Sensitivity khi thay đổi một feature hoặc một đoạn thời gian.

Một latent dimension tương quan với độ dài chuỗi không nhất thiết là lỗi; nhưng nếu mục tiêu là trạng thái thiết bị, latent có thể đang mã hóa ID thiết bị hoặc scale riêng. Cần kiểm tra confounders.

### 30.1. Latent interpolation

Với hai latent vectors \(z_a,z_b\):

\[
z(\alpha)=(1-\alpha)z_a+\alpha z_b,
\qquad 0\le\alpha\le1.
\]

Giải mã \(z(\alpha)\) để quan sát chuyển tiếp giữa hai chuỗi. Interpolation mượt không chứng minh latent disentangled hoặc có ý nghĩa nhân quả; đây chỉ là một phép kiểm tra hình học biểu diễn.

## 31. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Bỏ qua thứ tự/time gap | Mô hình học sai dynamics | Dùng timestamp hoặc elapsed-time features |
| Tính scaler trên toàn bộ chuỗi trước split | Leakage từ validation/test/future | Fit scaler trên train |
| Random split các sliding windows chồng lấn | Train/test gần trùng nhau | Split chuỗi gốc trước windowing |
| Tính loss trên padding | Mô hình học giá trị PAD | Length mask/attention mask |
| Dùng token ID với MSE | Loss không phản ánh similarity token | Embedding + cross-entropy |
| Dùng mean pooling cả padding | Latent phụ thuộc padding length | Masked pooling hoặc packed RNN |
| Quên mask ở Transformer | Padding tham gia attention | Truyền padding mask đúng quy ước |
| Dùng bidirectional model cho online prediction | Nhìn thấy dữ liệu tương lai | Causal/unidirectional architecture |
| Decoder quá mạnh bỏ qua latent | Latent không chứa thông tin hữu ích | Bottleneck, dropout, denoising, kiểm tra ablation |
| Latent quá nhỏ | Mất peak/transient và feature quan trọng | Tăng dimension hoặc dùng temporal latent |
| MSE bị chi phối bởi kênh scale lớn | Một vài feature áp đảo loss | Normalize theo train, weighted loss |
| Missing values thay bằng 0 mà không mask | Giá trị giả được xem là thật | Observed mask và missingness features |
| Reconstruction error được xem là anomaly certainty | False alarms/misses | Validation threshold và audit lỗi |
| Dùng reconstruction để kết luận forecasting | Mục tiêu train khác mục tiêu dự báo | Huấn luyện future-horizon objective |
| Dùng test để chọn threshold/epoch | Test leakage | Chọn trên validation/calibration |
| Chỉ báo một metric tổng hợp | Bỏ qua kênh/độ dài/subgroup yếu | Per-feature, per-length, per-domain metrics |

## 32. Quy trình xây dựng sequence autoencoder

1. **Định nghĩa tác vụ:** reconstruction, denoising, imputation, anomaly detection hay representation learning.
2. **Xác định đơn vị chuỗi:** entity/session/document và quy tắc timestamp/order.
3. **Audit dữ liệu:** độ dài, sampling interval, feature schema, missingness, outliers và duplicate sequences.
4. **Chia dữ liệu:** temporal/group split trên chuỗi gốc trước windowing.
5. **Fit preprocessing:** scaler, vocabulary và imputation parameters chỉ trên train.
6. **Chọn encoder:** LSTM/GRU, TCN hoặc Transformer theo độ dài, dependency và latency.
7. **Chọn latent:** vector, temporal latent hoặc hierarchical bottleneck.
8. **Chọn decoder:** repeated-latent, autoregressive hoặc cross-attention.
9. **Chọn loss:** MSE/MAE/Huber, likelihood, cross-entropy hoặc combination theo task.
10. **Mask đúng:** padding, missing values và target positions.
11. **Huấn luyện:** AdamW/optimizer phù hợp, clipping, dropout, early stopping.
12. **Đánh giá:** reconstruction, downstream task, subgroup, length và temporal drift.
13. **Kiểm tra latent:** probe, retrieval, clustering và sensitivity.
14. **Đóng gói:** model, scaler, feature schema, length policy, masks và threshold.

## 33. Bài tập thực hành

### Bài A — Shape của sequence autoencoder

Một batch có 32 chuỗi, mỗi chuỗi được pad đến 100 timestep và có 6 feature. Encoder LSTM có hidden size 64; latent dimension là 16.

1. Shape của input batch?
2. Shape của latent vector \(z\)?
3. Nếu decoder tạo lại 6 feature cho 100 timestep, shape output là gì?
4. Vì sao cần lengths/mask dù mọi chuỗi trong tensor đều có chiều dài 100?

### Bài B — Masked reconstruction loss

Một batch có 2 chuỗi được pad đến 4 timestep, mỗi timestep có 2 feature. Lengths lần lượt là 4 và 2. Tổng squared error trên các phần tử hợp lệ là 12.

1. Có bao nhiêu timestep hợp lệ?
2. Có bao nhiêu phần tử feature hợp lệ?
3. Masked MSE bằng bao nhiêu?
4. Nếu chia cho toàn bộ `B*T*F`, loss sai lệch thế nào?

### Bài C — Chọn loss

Một hệ thống giám sát độ rung có một số spike rất lớn do sự cố thực, nhưng các spike này cần được tái tạo chính xác.

1. MSE và MAE có đánh giá spike khác nhau thế nào?
2. Khi nào Huber phù hợp?
3. Vì sao cần xem metric theo feature thay vì chỉ loss tổng?

### Bài D — Variable-length batching

Ba chuỗi có lengths 5, 3 và 7; batch được pad đến 7.

1. Viết mask hợp lệ theo từng chuỗi.
2. RNN có thể dùng `pack_padded_sequence` để làm gì?
3. Transformer cần loại thông tin nào khỏi attention?

### Bài E — Anomaly detection

Autoencoder được train trên chuỗi bình thường. Validation bình thường có reconstruction score: 0.08, 0.10, 0.11, 0.12, 0.15, 0.20, 0.22, 0.25, 0.30, 0.45.

1. Nếu chọn percentile 90 làm threshold, hãy ước lượng threshold theo quy ước percentile của thư viện được dùng.
2. Vì sao threshold này không bảo đảm false positive rate production chính xác 10%?
3. Nêu hai nguyên nhân anomaly có thể bị bỏ sót.

### Bài F — Reconstruction hay forecasting?

Một model nhận 60 phút dữ liệu cảm biến và được train tái tạo lại chính 60 phút đó. Nhóm muốn dùng model để dự báo 15 phút tiếp theo.

1. Vì sao reconstruction loss không trực tiếp đánh giá forecasting?
2. Đề xuất input, target và loss cho horizon 15 phút.
3. Cần ngăn leakage ở những bước nào?

### Bài G — Time-series split

Một thiết bị ghi 100.000 timestep. Nhóm tạo windows dài 200, stride 1, sau đó random split 80/10/10.

1. Vì sao split này có thể gây leakage?
2. Đề xuất cách chia đúng hơn.
3. Vì sao cần fit scaler sau khi split?

### Bài H — Thiết kế kiến trúc

Một chuỗi có 20.000 timestep, 12 sensor channels; ứng dụng cần phát hiện bất thường online với latency thấp.

1. Vì sao Transformer full attention có thể tốn kém?
2. So sánh causal TCN với unidirectional GRU.
3. Vì sao bidirectional LSTM có thể không phù hợp?
4. Đề xuất một baseline thực nghiệm.

## 34. Tự đối chiếu

**Bài A:** Input `[32, 100, 6]`; latent `[32, 16]`; reconstruction `[32, 100, 6]`. Lengths/mask cần thiết vì các chuỗi thật có thể ngắn hơn 100; phần đệm không phải quan sát.

**Bài B:** Timestep hợp lệ \(4+2=6\). Phần tử hợp lệ \(6\times2=12\). Masked MSE \(=12/12=1\). Nếu chia cho \(2\times4\times2=16\), loss là \(0.75\), thấp giả tạo do có padding.

**Bài C:** MSE bình phương sai số nên spike lớn đóng góp mạnh; MAE tuyến tính hơn và ít bị spike chi phối. Huber phù hợp khi muốn bớt nhạy với outlier nhưng vẫn phạt sai số nhỏ theo bình phương. Metric từng feature giúp phát hiện một kênh bị tái tạo kém dù loss tổng bị các kênh khác che khuất.

**Bài D:** Mask theo timestep: `[1,1,1,1,1,0,0]`, `[1,1,1,0,0,0,0]`, `[1,1,1,1,1,1,1]`. `pack_padded_sequence` cho RNN bỏ qua phần padding khi đọc encoder sequence. Transformer cần padding attention mask để vị trí PAD không tham gia attention như token thật.

**Bài E:** Percentile 90 phụ thuộc nội suy percentile của thư viện và quy tắc quantile; với 10 điểm đã sắp, quantile nội suy thường nằm giữa 0.30 và 0.45 (xấp xỉ 0.315 theo linear interpolation phổ biến). Mẫu validation nhỏ, phân phối production có thể drift và score theo cửa sổ tương quan nên tỷ lệ thực tế khác. Anomaly có thể bị bỏ sót nếu model đã học pattern đó trong train hoặc bất thường không làm reconstruction error tăng.

**Bài F:** Reconstruction dự đoán lại quá khứ đã thấy; forecasting phải dự đoán giá trị tương lai chưa đưa vào encoder. Input là 60 phút lịch sử, target là 15 phút tiếp theo, loss tính trên horizon. Chỉ fit scaler/imputer trên train, tạo windows theo thời gian, không đưa future features vào encoder và chọn checkpoint/threshold trên validation.

**Bài G:** Windows liền kề chia sẻ 199/200 timestep nên train/test gần trùng nhau. Chia chuỗi gốc theo thời gian trước, tạo windows riêng trong từng split và có thể dùng gap/embargo ở ranh giới. Fit scaler sau split để chỉ dùng thống kê train.

**Bài H:** Full attention có memory/compute tăng theo bình phương chiều dài. Causal TCN có receptive field được thiết kế bằng kernel/dilation và tính song song trong chunk; unidirectional GRU xử lý tuần tự, có hidden state gọn nhưng latency phụ thuộc từng bước. Bidirectional LSTM cần dữ liệu tương lai trong cửa sổ nên không phù hợp phát hiện online tức thời. Baseline có thể là causal TCN hoặc GRU một chiều, windowed input cố định, masked reconstruction loss, đo false alarms/hour và p95 latency.

## 35. Ghi nhớ

- Sequence autoencoder nén chuỗi thành latent representation rồi giải mã để tái tạo theo thứ tự.
- Encoder có thể dùng LSTM/GRU, temporal convolution hoặc Transformer; decoder có thể lặp latent, autoregressive hoặc dùng attention.
- Latent bottleneck quyết định mức nén; quá nhỏ làm mất chi tiết, quá rộng có thể tạo identity mapping.
- Chuỗi biến độ dài cần padding cùng lengths/masks; padding không được tham gia reconstruction loss.
- Loss phải phù hợp dữ liệu: MSE/MAE/Huber cho giá trị liên tục, likelihood cho phân phối, cross-entropy cho token.
- Missing values cần observed masks và có thể thêm missingness/time-since-observation features.
- Reconstruction, denoising, imputation và forecasting là các mục tiêu khác nhau; muốn forecast cần target tương lai và causal protocol.
- Với time series, split theo thời gian/entity trên chuỗi gốc trước windowing và fit preprocessing chỉ trên train.
- Reconstruction error có thể hỗ trợ anomaly detection nhưng cần threshold validation, phân tích false alarms và giám sát drift.
- Đánh giá latent bằng downstream tasks, retrieval/probing và subgroup metrics; reconstruction loss thấp không bảo đảm representation hữu ích.

Sequence autoencoder là công cụ học biểu diễn cho dữ liệu có thứ tự. Thiết kế tốt đòi hỏi phối hợp kiến trúc encoder/decoder, latent bottleneck, loss và cách xử lý chuỗi biến độ dài. Khi split dữ liệu đúng theo thời gian, mask padding/missingness chính xác và đánh giá theo mục tiêu triển khai, mô hình mới cung cấp biểu diễn đáng tin cậy cho reconstruction, anomaly detection hoặc các tác vụ downstream.
