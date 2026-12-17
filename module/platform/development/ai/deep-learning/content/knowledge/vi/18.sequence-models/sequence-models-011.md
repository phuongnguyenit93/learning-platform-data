# So sánh RNN với convolution theo thời gian và Transformer

RNN, convolution theo thời gian và Transformer đều có thể học từ dữ liệu tuần tự, nhưng chúng xử lý quan hệ giữa các thời điểm theo những cách khác nhau. **RNN truyền trạng thái tuần tự qua từng bước; temporal convolution áp dụng các kernel trên cửa sổ thời gian; Transformer dùng attention để kết nối các vị trí trong ngữ cảnh.** Sự khác biệt này ảnh hưởng đến khả năng ghi nhớ dài hạn, mức song song hóa, độ trễ, bộ nhớ và cách mô hình hoạt động khi dự báo trực tuyến.

Bài học thuộc chương **Mạng tuần tự** của mô-đun **AI_DEEP_LEARNING**. Mô-đun hướng tới thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Các kiến trúc trong bài có thể áp dụng cho nhận dạng tiếng nói, phân loại chuỗi cảm biến, dự báo nhu cầu, gán nhãn token, phát hiện sự kiện và sinh văn bản.

Không có kiến trúc tốt nhất cho mọi chuỗi. Việc lựa chọn cần dựa trên **độ dài ngữ cảnh, cấu trúc phụ thuộc, yêu cầu causal, khả năng song song hóa, giới hạn tài nguyên và giao thức đánh giá**. Cũng cần phân biệt khả năng của một họ kiến trúc với chất lượng của một cấu hình cụ thể sau khi được huấn luyện và tuning.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả cơ chế cập nhật trạng thái của RNN và vai trò của hidden state.
2. Giải thích cách temporal convolution sử dụng kernel, stride và dilation để học mẫu theo thời gian.
3. Trình bày self-attention, positional information và causal mask trong Transformer.
4. So sánh ba họ kiến trúc về receptive field, độ phức tạp, bộ nhớ, song song hóa và streaming inference.
5. Chọn kiến trúc phù hợp với sequence classification, sequence labeling, forecasting hoặc autoregressive generation.
6. Thiết kế phép so sánh công bằng bằng cùng dữ liệu, split, context length, preprocessing, ngân sách huấn luyện và metric.
7. Nhận diện lỗi leakage, masking, padding và đánh giá có thể làm sai kết luận.

## 2. Biểu diễn dữ liệu tuần tự

Một chuỗi thường được biểu diễn thành tensor:

$$
X\in\mathbb R^{B\times T\times F},
$$

trong đó:

- $B$: batch size.
- $T$: số bước thời gian hoặc độ dài chuỗi.
- $F$: số đặc trưng tại mỗi bước.

Ví dụ:

- Chuỗi cảm biến: $F$ là số kênh đo tại mỗi thời điểm.
- Âm thanh: mỗi bước có thể là waveform sample, frame hoặc vector đặc trưng phổ.
- Văn bản: mỗi bước là token embedding.
- Video: mỗi bước có thể là embedding của một frame.

Một mô hình có thể trả về:

- **Sequence-to-one:** một dự đoán cho toàn chuỗi, như phân loại một đoạn âm thanh.
- **Sequence-to-sequence:** một vector đầu ra cho từng bước, như gán nhãn token hoặc dự báo nhiều bước.
- **Autoregressive generation:** sinh bước tiếp theo dựa trên ngữ cảnh trước đó.

Ba họ kiến trúc cần nhận cùng một định nghĩa đầu vào, đầu ra và mục tiêu dự đoán khi được so sánh. Ví dụ, nếu dự báo $H$ bước tương lai từ $T$ bước quá khứ, tất cả mô hình phải nhận cùng cửa sổ quá khứ và được đánh giá trên cùng các horizon.

### Padding và độ dài chuỗi

Trong một batch, các chuỗi có thể dài khác nhau. Một cách phổ biến là padding chuỗi ngắn tới độ dài tối đa $T_{\max}$ và lưu vector `lengths`. Các vị trí padding không phải dữ liệu thật; mô hình và loss phải xử lý chúng đúng cách.

Với batch có padding:

- RNN có thể dùng packed sequence hoặc chỉ lấy hidden state ở vị trí cuối hợp lệ.
- Temporal convolution cần cẩn thận vì kernel ở vùng biên có thể đọc giá trị padding; cần mask loss và thiết kế padding phù hợp.
- Transformer cần key-padding mask để attention không đọc token padding; các vị trí query padding cũng không nên tham gia pooling/loss.

Nếu không xử lý padding, mô hình có thể học độ dài hoặc mẫu padding thay vì cấu trúc chuỗi.

## 3. RNN: truyền trạng thái qua từng bước

Recurrent Neural Network (RNN) xử lý chuỗi theo thứ tự. Ở mỗi bước $t$, mô hình kết hợp input hiện tại $x_t$ với hidden state trước đó $h_{t-1}$ để tạo hidden state mới:

$$
h_t=\phi(W_xx_t+W_hh_{t-1}+b_h).
$$

Đầu ra tại bước đó có thể được tính:

$$
y_t=W_yh_t+b_y.
$$

Trong đó $\phi$ thường là `tanh` hoặc một hàm kích hoạt phù hợp. Cùng ma trận trọng số được dùng ở mọi bước thời gian; hidden state mang thông tin từ các bước trước sang bước hiện tại.

### Trực giác về hidden state

Có thể xem $h_t$ là một bộ nhớ có kích thước cố định, được cập nhật sau mỗi input. Khi xử lý một câu, trạng thái ở cuối câu có thể tóm tắt thông tin đã đọc. Khi xử lý chuỗi cảm biến, trạng thái hiện tại có thể chứa dấu hiệu về xu hướng hoặc sự kiện đã xuất hiện.

Hidden state không phải bản sao đầy đủ của toàn bộ quá khứ. Mô hình phải học cách nén thông tin hữu ích vào một vector có kích thước cố định. Nếu chuỗi dài và phụ thuộc xa, việc giữ thông tin quan trọng có thể khó.

### LSTM và GRU

RNN đơn giản có thể gặp vấn đề gradient biến mất hoặc bùng nổ khi lan truyền ngược qua nhiều bước. LSTM và GRU bổ sung cổng điều khiển dòng thông tin để cải thiện khả năng giữ hoặc cập nhật trạng thái.

LSTM duy trì hidden state $h_t$ và cell state $c_t$. Một dạng công thức phổ biến:

$$
i_t=\sigma(W_i[x_t,h_{t-1}]+b_i),
$$

$$
f_t=\sigma(W_f[x_t,h_{t-1}]+b_f),
$$

$$
o_t=\sigma(W_o[x_t,h_{t-1}]+b_o),
$$

$$
\tilde c_t=\tanh(W_c[x_t,h_{t-1}]+b_c),
$$

$$
c_t=f_t\odot c_{t-1}+i_t\odot\tilde c_t,
\qquad
h_t=o_t\odot\tanh(c_t).
$$

Các cổng input, forget và output điều khiển nội dung được ghi, giữ và đưa ra khỏi cell state.

GRU kết hợp một số cổng và trạng thái theo cách gọn hơn. GRU thường có ít trạng thái hơn LSTM, nhưng không thể kết luận luôn nhanh hơn hoặc chính xác hơn trong mọi cấu hình; cần đo trên tác vụ và phần cứng thực tế.

### Ưu điểm và giới hạn của RNN

**Ưu điểm**

- Xử lý tự nhiên theo luồng, chỉ cần giữ hidden state giữa các bước.
- Bộ nhớ trạng thái khi suy luận trực tuyến không tăng theo toàn bộ chiều dài chuỗi.
- Có thể phù hợp với chuỗi vừa/ngắn, dữ liệu streaming và hệ thống cần dự đoán ngay khi có mẫu mới.
- Trọng số được chia sẻ theo thời gian, nên số tham số không tăng theo độ dài chuỗi.

**Giới hạn**

- Các bước thời gian phụ thuộc tuần tự; không thể tính toàn bộ hidden states cùng lúc như các vị trí độc lập.
- Thông tin quá khứ phải đi qua nhiều lần cập nhật trạng thái để tới bước hiện tại.
- Gradient qua chuỗi dài có thể biến mất hoặc bùng nổ; LSTM/GRU giảm bớt nhưng không loại bỏ mọi khó khăn.
- Hidden state có dung lượng hữu hạn, nên các phụ thuộc xa hoặc nhiều sự kiện cần nhớ có thể bị nén mất.

### Backpropagation Through Time

Huấn luyện RNN thường dùng Backpropagation Through Time (BPTT): mở rộng phép tính qua các bước thời gian và lan truyền gradient ngược qua chuỗi.

Với chuỗi dài, lưu activation cho mọi bước có thể tốn bộ nhớ. **Truncated BPTT** chia chuỗi thành đoạn và ngắt gradient giữa các đoạn; hidden state có thể được chuyển tiếp nhưng gradient không đi ngược vô hạn qua toàn bộ quá khứ. Cách này giảm bộ nhớ/tính toán nhưng giới hạn độ dài phụ thuộc được học trực tiếp qua gradient.

Gradient clipping thường được dùng để hạn chế gradient bùng nổ:

```python
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
```

Ngưỡng 1.0 chỉ là ví dụ; cần chọn và ghi trong protocol.

## 4. Temporal convolution: học mẫu trên cửa sổ thời gian

Temporal convolution áp dụng kernel trên trục thời gian. Với một chuỗi đầu vào một chiều, convolution causal có thể viết:

$$
y_t=b+\sum_{k=0}^{K-1}W_kx_{t-kd},
$$

trong đó:

- $K$: số vị trí kernel.
- $d$: dilation, khoảng cách giữa các vị trí kernel được lấy mẫu.
- $W_k$: trọng số kernel.

Ở convolution nhiều kênh, mỗi vị trí output kết hợp các kênh đầu vào qua các trọng số tương ứng. Cùng kernel được áp dụng tại mọi thời điểm, tương tự weight sharing trong CNN.

### Causal và non-causal convolution

- **Causal convolution:** output tại thời điểm $t$ chỉ phụ thuộc input ở thời điểm $t$ và quá khứ. Phù hợp dự báo tương lai, streaming và autoregressive modeling.
- **Non-causal convolution:** có thể nhìn cả hai phía quanh vị trí đang xét. Phù hợp khi toàn bộ chuỗi đã có sẵn, ví dụ phân loại đoạn âm thanh hoặc gán nhãn offline.

Không được dùng convolution non-causal để báo cáo kết quả dự báo online nếu nó đọc các giá trị tương lai.

### Dilation và receptive field

Dilation mở rộng khoảng thời gian mà kernel nhìn thấy mà không tăng số trọng số kernel. Với một chuỗi $L$ lớp temporal convolution, mỗi lớp stride 1, kernel size $K$ và dilation lần lượt $d_1,\ldots,d_L$, receptive field lý thuyết:

$$
R=1+(K-1)\sum_{l=1}^{L}d_l.
$$

Nếu chọn dilation theo cấp số nhân $1,2,4,\ldots,2^{L-1}$:

$$
R=1+(K-1)(2^L-1).
$$

Đây là công thức cho **một convolution ở mỗi lớp** và stride 1. Nếu mỗi residual block chứa hai convolution, phải tính đóng góp của cả hai lớp trong từng block. Nếu có stride, dùng công thức đệ quy:

$$
j_l=j_{l-1}s_l,\qquad
R_l=R_{l-1}+(K_l-1)d_lj_{l-1},
$$

với $R_0=j_0=1$.

Ví dụ $K=3$, ba lớp có dilation 1, 2, 4:

$$
R=1+2(1+2+4)=15.
$$

Mỗi output có thể phụ thuộc vào vùng 15 bước đầu vào. Dilation lớn giúp bao phủ ngữ cảnh dài với ít lớp hơn, nhưng các vị trí lấy mẫu thưa có thể bỏ qua mẫu cục bộ hoặc gây hiệu ứng gridding nếu thiết kế không hợp lý.

### Temporal Convolutional Network

Temporal Convolutional Network (TCN) thường kết hợp:

- Causal convolution để tránh nhìn tương lai.
- Dilation tăng dần để mở rộng receptive field.
- Residual connections để truyền thông tin và hỗ trợ tối ưu.
- Chuẩn hóa và dropout tùy cấu hình.

TCN có thể tính các vị trí thời gian song song trong một lớp vì đầu ra tại mỗi vị trí chỉ cần vùng input tương ứng. Tuy nhiên, receptive field là hữu hạn và được quyết định bởi chiều sâu, kernel, dilation và stride. Nếu chuỗi cần ngữ cảnh dài hơn receptive field, mô hình không thể truy cập trực tiếp phần quá khứ ngoài vùng đó.

### Ưu điểm và giới hạn của temporal convolution

**Ưu điểm**

- Có thể song song hóa theo trục thời gian trong huấn luyện.
- Học tốt các mẫu cục bộ và cấu trúc đa tỉ lệ.
- Dilation mở rộng receptive field mà không cần tăng số trọng số kernel.
- Causal TCN hỗ trợ dự báo/streaming với vùng ngữ cảnh hữu hạn.
- Tính toán thường có dạng tuyến tính theo độ dài chuỗi khi kernel, số kênh và số lớp cố định.

**Giới hạn**

- Receptive field hữu hạn; cần thiết kế đủ lớn cho phụ thuộc xa.
- Dilation quá thưa có thể bỏ lỡ tương tác cục bộ.
- Tăng receptive field bằng nhiều lớp có thể tăng chiều sâu và chi phí.
- Với streaming, cần giữ buffer các bước trước trong vùng receptive field; bộ nhớ này tăng theo receptive field và số kênh.

## 5. Transformer: kết nối các vị trí bằng self-attention

Transformer dùng self-attention để mỗi vị trí có thể tổng hợp thông tin từ các vị trí khác trong ngữ cảnh được phép truy cập. Từ biểu diễn đầu vào $X$, mô hình tạo Query, Key và Value:

$$
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
$$

Scaled dot-product attention:

$$
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}+M\right)V,
$$

trong đó $d_k$ là chiều của key và $M$ là mask (có thể chặn các vị trí không được phép nhìn thấy).

Multi-head attention chạy nhiều phép attention với các projection khác nhau, sau đó ghép các head và chiếu về không gian đặc trưng. Transformer thường kết hợp attention với feed-forward network, residual connection và normalization.

### Positional information

Attention tự thân không biết thứ tự thời gian. Nếu hoán vị các token đầu vào và không có positional information, self-attention không thể phân biệt thứ tự chỉ từ phép attention.

Vì vậy, Transformer cần cách mã hóa vị trí, chẳng hạn:

- Positional embedding học được.
- Sinusoidal positional encoding.
- Relative position bias hoặc relative position embedding.
- Rotary positional embedding (RoPE).

Lựa chọn positional method ảnh hưởng khả năng xử lý chuỗi dài và khái quát hóa tới độ dài chưa thấy. Khi so sánh, cần ghi rõ cách mã hóa vị trí và giới hạn context length.

### Encoder, decoder và causal mask

- **Encoder bidirectional:** một token có thể attention tới token trước và sau trong chuỗi đã biết. Phù hợp biểu diễn toàn chuỗi, phân loại hoặc gán nhãn offline.
- **Decoder causal:** token tại vị trí $t$ chỉ được attention tới vị trí không vượt quá $t$. Phù hợp sinh tự hồi quy và dự báo tương lai.
- **Encoder-decoder:** decoder có thể attention tới trạng thái encoder của đầu vào và dùng causal self-attention cho phần sinh.

Với dự báo chuỗi thời gian, nếu mô hình dự đoán tương lai tại thời điểm $t$, cần bảo đảm input và attention mask không chứa thông tin sau thời điểm dự báo. Một mask causal thường chặn các cột tương lai trong attention matrix.

### Ưu điểm và giới hạn của Transformer

**Ưu điểm**

- Các vị trí có thể tương tác trực tiếp trong một lớp self-attention, giúp mô hình hóa quan hệ xa.
- Các token trong một chuỗi có thể được xử lý song song trong huấn luyện khi mask và mục tiêu cho phép.
- Có thể tận dụng pretraining quy mô lớn và transfer learning.
- Linh hoạt với văn bản, âm thanh, chuỗi thời gian, video và dữ liệu đa phương thức.

**Giới hạn**

- Attention đầy đủ có chi phí bộ nhớ attention matrix tăng theo bình phương độ dài chuỗi.
- Cần positional information để mô hình biết thứ tự.
- Streaming autoregressive cần lưu KV cache; cache tăng theo số token và số layer.
- Với dữ liệu ít hoặc chuỗi ngắn, inductive bias cục bộ của CNN/TCN hoặc cấu trúc trạng thái của RNN đôi khi hiệu quả hơn, tùy tác vụ và recipe.
- Context window giới hạn phần chuỗi có thể truy cập trực tiếp; mở rộng context thường tăng chi phí.

## 6. So sánh cơ chế và độ phức tạp

Đặt $T$ là độ dài chuỗi, $d$ là chiều biểu diễn, $K$ là kernel size, số layer và số kênh giữ cố định để so sánh bậc tăng trưởng.

| Tiêu chí | RNN / LSTM / GRU | Temporal convolution / TCN | Transformer attention đầy đủ |
| --- | --- | --- | --- |
| Cơ chế | Cập nhật hidden state từng bước | Kernel trượt trên cửa sổ thời gian | Attention giữa các vị trí |
| Phụ thuộc xa | Qua chuỗi cập nhật trạng thái; dung lượng hidden hữu hạn | Qua receptive field của các lớp | Tương tác trực tiếp trong context |
| Receptive field | Có thể truyền trạng thái từ đầu chuỗi | Hữu hạn, tính được từ kernel/dilation/stride | Toàn context được mask cho phép |
| Song song theo thời gian khi train | Hạn chế do recurrence | Cao trong từng lớp | Cao trong từng lớp |
| Chi phí theo $T$ | Tuyến tính, nhưng có $T$ bước tuần tự | Tuyến tính khi kernel cố định | Attention đầy đủ có phần tính toán/bộ nhớ bậc hai |
| Streaming | Tự nhiên, giữ hidden state | Cần buffer vùng receptive field | Cần KV cache cho autoregressive decoding |
| Inductive bias | Trình tự và trạng thái động | Mẫu cục bộ, cấu trúc đa tỉ lệ | Quan hệ linh hoạt giữa token |
| Rủi ro chính | Vanishing/exploding gradients, nén lịch sử | Receptive field không đủ, gridding | Chi phí context dài, mask/position sai |

### Độ phức tạp tính toán

Với một RNN có hidden size $d_h$ và input size $d_x$, một bước có chi phí xấp xỉ:

$$
O(d_xd_h+d_h^2).
$$

Qua $T$ bước:

$$
O\left(T(d_xd_h+d_h^2)\right).
$$

Tổng phép tính tăng tuyến tính theo $T$, nhưng các bước phụ thuộc tuần tự nên thời gian thực thi không thể giảm bằng cách tính tất cả bước đồng thời trên cùng một layer.

Với temporal convolution có $C_{\mathrm{in}}$ kênh vào, $C_{\mathrm{out}}$ kênh ra và kernel $K$:

$$
O(TKC_{\mathrm{in}}C_{\mathrm{out}})
$$

cho một lớp convolution chuẩn, bỏ qua bias và hệ số batch. Dilation thay đổi vị trí lấy mẫu nhưng không tăng số trọng số kernel. Các vị trí output trong cùng lớp có thể được tính song song.

Với Transformer, projection Q/K/V và feed-forward thường có thành phần tuyến tính theo $T$ khi chiều $d$ cố định; attention đầy đủ có:

$$
O(T^2d)
$$

cho phép tính tương tác cặp vị trí, và bộ nhớ attention matrix có thành phần $O(T^2)$ trên mỗi head/batch. Đây là lý do context dài có thể tốn kém. Các biến thể sparse, local hoặc linear attention thay đổi đặc tính này, nhưng không phải cùng một phép attention đầy đủ.

### Bộ nhớ trong huấn luyện và suy luận

- RNN cần giữ trạng thái/activation cho BPTT; khi streaming chỉ cần hidden state hiện tại, nhưng huấn luyện chuỗi dài cần lưu hoặc tái tính activation.
- TCN cần activation của các lớp trong backprop và buffer lịch sử có độ dài liên quan receptive field khi streaming.
- Transformer chuẩn cần activation và attention intermediates trong huấn luyện; autoregressive inference có thể lưu Key/Value cache để không tính lại key/value cũ ở mỗi bước. KV cache tăng theo context length, số layer, số head và head dimension.

Không nên chỉ dùng số tham số để suy ra tốc độ hoặc VRAM. Batch size, precision, kernel implementation, sequence length và phần cứng có thể làm thay đổi kết quả đáng kể.

## 7. Chọn kiến trúc theo loại tác vụ

### Sequence classification

Ví dụ: phân loại đoạn âm thanh, nhận diện trạng thái máy từ chuỗi cảm biến hoặc phân loại một câu.

- RNN có thể lấy hidden state cuối hoặc pooling trên các hidden states.
- TCN có thể dùng global pooling trên feature map hoặc lấy biểu diễn tại vị trí hợp lệ.
- Transformer có thể dùng special token, masked mean pooling hoặc pooling theo quy tắc đã định.

Với chuỗi có độ dài thay đổi, phải đảm bảo pooling bỏ qua padding. Nếu nhãn phụ thuộc sự kiện cục bộ, temporal convolution có thể là baseline mạnh và gọn. Nếu nhãn phụ thuộc nhiều vùng xa hoặc dữ liệu có pretrained encoder, Transformer đáng thử. RNN vẫn có ích khi cần streaming hoặc dữ liệu không lớn.

### Sequence labeling

Ví dụ: gán nhãn từng token, phát hiện hoạt động theo từng frame hoặc xác định trạng thái theo từng thời điểm.

Cả ba họ kiến trúc đều có thể trả về một vector cho mỗi bước. Cần:

- Căn chỉnh output với đúng input timestep.
- Mask loss ở vị trí padding.
- Không dùng bidirectional context nếu tác vụ cần dự đoán online.
- Đánh giá theo đúng đơn vị (token, frame, event hoặc segment).

### Forecasting

Với dự báo, input là quá khứ và target là tương lai:

$$
X_{t-T+1:t}\longrightarrow
\hat Y_{t+1:t+H}.
$$

RNN có thể cập nhật trạng thái khi dữ liệu mới đến. TCN causal có thể nắm mẫu cục bộ và xu hướng trên receptive field đã thiết kế. Transformer có thể tổng hợp tương tác xa trong context và hỗ trợ nhiều biến đầu vào, nhưng attention dài có thể tốn bộ nhớ.

Đối với chuỗi có mùa vụ, xu hướng hoặc chu kỳ, cần so sánh với baseline đơn giản (naive, seasonal naive, linear model) để biết kiến trúc phức tạp có thực sự đem lại giá trị.

### Autoregressive generation

Khi sinh token/giá trị tiếp theo:

$$
p(x_{1:T})=\prod_{t=1}^{T}p(x_t\mid x_{<t}).
$$

RNN và causal TCN có thể sinh từng bước; Transformer decoder dùng causal attention và thường tận dụng KV cache. RNN có trạng thái gọn cho mỗi luồng; TCN cần giữ lịch sử trong receptive field; Transformer cache có thể lớn khi context dài.

## 8. Streaming, causal và độ trễ

Khi dữ liệu đến liên tục, cần phân biệt **độ trễ thuật toán** và **độ trễ triển khai**:

- RNN có thể tạo output sau mỗi bước khi cập nhật hidden state. Độ trễ phụ thuộc số phép tính mỗi bước và triển khai.
- Causal TCN có thể xử lý một chunk hoặc từng bước nếu giữ buffer input đủ cho receptive field. Nếu chờ đủ một cửa sổ lớn mới xuất kết quả, latency đầu ra tăng.
- Transformer causal có thể sinh từng token với KV cache; mỗi token mới attention tới các key trước đó trong context. Cache giúp tránh tính lại key/value cũ nhưng không loại bỏ chi phí tăng theo context.

Một phép đo latency phải ghi:

- Độ trễ từ khi nhận mẫu/chunk tới khi có dự đoán.
- Chunk size và số bước look-ahead (nếu có).
- Context length hoặc receptive field.
- Có warmup, batching và KV cache hay không.
- Latency trung vị và tail latency trên phần cứng mục tiêu.

Nếu mô hình dùng frame tương lai, chunk look-ahead hoặc centered window, nó không phải causal hoàn toàn. Đây có thể là lựa chọn hợp lý cho hệ thống gần thời gian thực, nhưng cần công khai độ trễ look-ahead.

## 9. Triển khai ba họ mô hình bằng PyTorch

Các ví dụ sau dùng cùng quy ước input `[B, T, F]`. Đây là các khung minh họa cho forward pass; cần thêm embedding/head, loss, optimizer và dữ liệu thực tế theo tác vụ.

### GRU cho chuỗi tuần tự

```python
import torch
from torch import nn

batch_size = 8
time_steps = 120
num_features = 12

x = torch.randn(batch_size, time_steps, num_features)
gru = nn.GRU(
    input_size=num_features,
    hidden_size=64,
    num_layers=2,
    batch_first=True,
    dropout=0.1,
)

sequence_output, final_hidden = gru(x)
print(sequence_output.shape)  # [8, 120, 64]
print(final_hidden.shape)     # [2, 8, 64]
```

`sequence_output` chứa hidden state ở mọi thời điểm; `final_hidden` có shape `[num_layers, batch, hidden_size]`. Với sequence classification có độ dài cố định, có thể dùng `final_hidden[-1]` làm biểu diễn cuối. Với độ dài thay đổi và padding, nên pack sequence hoặc lấy đúng hidden state cuối hợp lệ.

### GRU với chuỗi có độ dài khác nhau

```python
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence

x = torch.randn(3, 10, 5)
lengths = torch.tensor([10, 7, 4])

gru = nn.GRU(input_size=5, hidden_size=16, batch_first=True)
packed = pack_padded_sequence(
    x,
    lengths.cpu(),
    batch_first=True,
    enforce_sorted=False,
)
packed_output, hidden = gru(packed)
output, _ = pad_packed_sequence(
    packed_output,
    batch_first=True,
    total_length=x.size(1),
)

assert output.shape == (3, 10, 16)
assert hidden.shape == (1, 3, 16)
```

`lengths` phải chứa độ dài thật của từng chuỗi, không tính vị trí padding. Packed sequence giúp RNN bỏ qua các bước padding ở cuối chuỗi.

### Causal temporal convolution

PyTorch `Conv1d` nhận tensor `[B, C, T]`, vì vậy cần chuyển trục từ `[B, T, F]`. Với kernel $K$ và dilation $d$, padding trái bằng $d(K-1)$ giữ độ dài output ở stride 1:

```python
import torch
import torch.nn.functional as F
from torch import nn

x = torch.randn(8, 120, 12)  # B, T, F
x = x.transpose(1, 2)        # B, F, T

kernel_size = 5
dilation = 2
left_padding = dilation * (kernel_size - 1)

conv = nn.Conv1d(
    in_channels=12,
    out_channels=64,
    kernel_size=kernel_size,
    stride=1,
    padding=0,
    dilation=dilation,
)

y = conv(F.pad(x, (left_padding, 0)))
print(y.shape)  # [8, 64, 120]
```

Padding chỉ ở bên trái để output tại thời điểm $t$ không đọc input tương lai. Nếu xếp chồng nhiều lớp, mỗi lớp causal phải giữ đúng quy tắc này. Receptive field tổng cần đủ dài cho context mà tác vụ yêu cầu.

### Transformer encoder với causal mask

```python
import torch
from torch import nn

batch_size = 8
time_steps = 120
num_features = 12
d_model = 64

x = torch.randn(batch_size, time_steps, num_features)
input_projection = nn.Linear(num_features, d_model)

layer = nn.TransformerEncoderLayer(
    d_model=d_model,
    nhead=4,
    dim_feedforward=128,
    batch_first=True,
)
encoder = nn.TransformerEncoder(layer, num_layers=3)

z = input_projection(x)

# Với bool mask, True biểu thị vị trí attention bị chặn.
causal_mask = torch.triu(
    torch.ones(time_steps, time_steps, dtype=torch.bool),
    diagonal=1,
).to(x.device)

encoded = encoder(z, mask=causal_mask)
assert encoded.shape == (batch_size, time_steps, d_model)
```

Ví dụ trên minh họa mask causal. Trong mô hình hoàn chỉnh, cần cộng positional information vào `z`. Nếu dữ liệu có padding, truyền `src_key_padding_mask` có shape `[B, T]`, trong đó `True` đánh dấu vị trí key padding bị bỏ qua. Khi pooling, cũng phải bỏ các output ở vị trí padding. Với phân loại toàn chuỗi offline, có thể bỏ causal mask nếu cho phép nhìn cả quá khứ và tương lai.

## 10. Thiết kế so sánh công bằng

Một phép so sánh RNN, TCN và Transformer cần kiểm soát nhiều yếu tố hơn tên kiến trúc.

### Cố định dữ liệu và cách tạo chuỗi

- Cùng dataset version và manifest.
- Cùng train/validation/test split; với chuỗi thời gian dự báo, split theo thời gian.
- Cùng group ID nếu nhiều chuỗi thuộc một bệnh nhân, người nói, thiết bị hoặc phiên ghi.
- Cùng cách tạo sliding windows, context length, forecast horizon và target alignment.
- Fit normalization/imputation trên train; không dùng thống kê tương lai hoặc validation/test.
- Cùng quy tắc xử lý missing values, padding và chuỗi ngắn.

Với chuỗi thời gian, random split theo cửa sổ có thể tạo leakage vì các cửa sổ chồng lấn hoặc rất gần nhau xuất hiện ở cả train và test. Cần tách theo thời gian hoặc group theo đúng mục tiêu triển khai.

### Cùng thông tin quá khứ và tương lai

- Nếu đánh giá forecasting online, cả ba mô hình chỉ được nhận quá khứ.
- Nếu đánh giá sequence labeling offline, có thể cho phép mô hình bidirectional/non-causal nhưng phải áp dụng protocol tương ứng.
- Nếu một mô hình dùng context 512 bước còn mô hình khác chỉ dùng 64 bước, kết quả không cô lập riêng kiến trúc.
- Nếu dùng look-ahead hoặc centered window, phải ghi số bước tương lai được phép sử dụng.

### Cùng ngân sách huấn luyện và tuning

Nên ghi và kiểm soát số optimizer steps, số token/time steps hoặc số mẫu đã thấy; batch size hiệu dụng, gradient accumulation và số epoch; optimizer, learning rate, warmup, scheduler và weight decay; số trial tuning hoặc GPU-hours dành cho mỗi kiến trúc; precision, phần cứng và điều kiện dừng; số seed và quy tắc chọn checkpoint.

Không nhất thiết mọi kiến trúc phải dùng cùng một learning rate nếu mục tiêu là so sánh hiệu năng sau tuning. Nhưng cần cấp ngân sách tuning tương đương và không dùng test để chọn siêu tham số.

### Metric theo tác vụ

| Tác vụ | Metric có thể dùng | Điều cần thống nhất |
| --- | --- | --- |
| Sequence classification | Accuracy, macro-F1, AUROC | Class mapping, threshold, averaging |
| Sequence labeling | Token/frame F1, precision, recall | Mask padding, đơn vị đánh giá, boundary rule |
| Forecasting | MAE, RMSE, MASE, sMAPE | Horizon, scaling, aggregation theo chuỗi |
| Event detection | Event F1, precision/recall, detection delay | Event matching window và minimum duration |
| Generation | Perplexity, task metric, human evaluation | Tokenization, context, decoding settings |

Với forecasting nhiều horizon, báo metric riêng từng horizon và aggregate theo quy tắc định trước. Với generation, dùng cùng decoding parameters (temperature, top-k/top-p, beam size) và cùng giới hạn token nếu so sánh đầu ra.

### Báo cáo chất lượng và chi phí

Nên báo cáo:

- Mean và sample standard deviation qua nhiều seed.
- Metric theo nhóm/horizon hoặc độ dài chuỗi.
- Số tham số, MACs/FLOPs nếu đo được.
- Peak memory, training time và inference latency.
- Throughput theo batch size.
- Context length/receptive field và khả năng streaming.

Một mô hình đạt metric cao hơn nhưng không đáp ứng latency hoặc memory limit có thể không phù hợp triển khai. Ngược lại, một mô hình nhỏ hơn với metric thấp hơn một chút có thể là lựa chọn tốt nếu đáp ứng SLA.

## 11. Ví dụ quyết định kiến trúc

| Điều kiện bài toán | Hướng kiến trúc đáng thử trước | Lý do và điều cần kiểm tra |
| --- | --- | --- |
| Chuỗi streaming, cần state nhỏ và output từng bước | GRU/LSTM | Hidden state cố định; đo latency mỗi bước và khả năng giữ phụ thuộc dài |
| Mẫu cục bộ lặp lại, độ dài lớn, cần train song song | TCN | Kernel/dilation học pattern theo thời gian; thiết kế receptive field đủ dài |
| Phụ thuộc xa, nhiều tương tác giữa vị trí, có dữ liệu/pretraining | Transformer | Attention truy cập trực tiếp các vị trí trong context; kiểm soát chi phí $T^2$ |
| Thiết bị giới hạn bộ nhớ, chuỗi vừa và dữ liệu ít | GRU hoặc TCN nhỏ | Baseline gọn; vẫn cần benchmark trên phần cứng thật |
| Gán nhãn offline, được phép nhìn hai phía | Bidirectional RNN, non-causal TCN hoặc encoder Transformer | Dùng toàn chuỗi; không dùng kết quả này để đại diện cho online forecasting |
| Sinh chuỗi tự hồi quy dài | Causal Transformer, RNN hoặc causal TCN | So chất lượng, tốc độ token, cache/buffer và context length |

Đây là hướng thử nghiệm, không phải quy tắc chọn cứng. Cần so sánh với baseline đơn giản và kiểm tra xem dữ liệu thực sự có phụ thuộc xa hay không.

## 12. Các lỗi thường gặp

1. **Dùng bidirectional RNN cho dự báo online:** hidden state có thể dùng thông tin ở tương lai.
2. **Dùng temporal convolution non-causal cho forecasting:** kernel đọc các bước sau thời điểm dự báo.
3. **Quên causal mask trong Transformer decoder:** token có thể attention tới target tương lai trong huấn luyện.
4. **Quên positional information:** attention không tự biểu diễn thứ tự chuỗi.
5. **Không mask padding:** mô hình có thể học từ token/bước padding.
6. **Lấy output ở timestep cuối sau padding:** vị trí cuối batch có thể không phải timestep cuối hợp lệ của từng chuỗi.
7. **So sánh context length khác nhau:** một mô hình được cung cấp nhiều thông tin quá khứ hơn.
8. **Thiết kế TCN có receptive field quá ngắn:** mô hình không thể nhìn đủ chu kỳ hoặc phụ thuộc cần thiết.
9. **Tăng dilation mà không kiểm tra gridding:** các mẫu cục bộ có thể bị bỏ qua.
10. **Cho rằng RNN không thể học phụ thuộc dài hạn:** LSTM/GRU có cơ chế cổng nhưng vẫn có giới hạn và cần đo thực nghiệm.
11. **Cho rằng Transformer luôn tốt hơn:** chi phí, dữ liệu, context và recipe có thể khiến kiến trúc khác phù hợp hơn.
12. **Đếm epoch nhưng bỏ qua optimizer steps:** ngân sách cập nhật giữa các mô hình không tương đương.
13. **Random split chuỗi thời gian:** các cửa sổ chồng lấn có thể rò rỉ thông tin giữa train/test.
14. **Chuẩn hóa bằng toàn bộ chuỗi trước khi split:** thống kê tương lai rò rỉ vào train.
15. **So generation với decoding khác nhau:** temperature, beam hoặc max length làm kết quả không còn tương đương.
16. **Chỉ báo cáo metric tổng:** hiệu năng có thể suy giảm mạnh ở horizon dài hoặc chuỗi dài.
17. **Chỉ so số tham số:** bỏ qua latency, memory, throughput và chi phí theo context.

## 13. Bài tập tự luyện

### Bài A — Chọn kiến trúc cho streaming

Một hệ thống giám sát máy nhận 20 đặc trưng cảm biến mỗi giây, cần dự đoán trạng thái ngay khi có mẫu mới và bộ nhớ trạng thái phải ổn định theo thời gian. Hãy so sánh RNN, TCN và Transformer causal. Kiến trúc nào đáng thử trước và cần đo những đại lượng nào?

### Bài B — Tính receptive field của TCN

Một TCN có ba lớp causal convolution, kernel size 3, stride 1 và dilation lần lượt 1, 2, 4. Tính receptive field lý thuyết. Nếu dữ liệu có chu kỳ quan trọng dài 20 bước, cấu hình hiện tại đã bao phủ đủ chưa?

### Bài C — Attention cost

Một Transformer xử lý chuỗi dài 256 bước. Một cấu hình khác xử lý 512 bước với cùng chiều biểu diễn và số head. Phần chi phí attention theo số cặp vị trí tăng theo hệ số bao nhiêu? Giải thích tác động lên memory.

### Bài D — Padding trong GRU

Một batch có ba chuỗi dài lần lượt 10, 7 và 4 bước, được padding tới 10. Vì sao không nên lấy `output[:, -1, :]` làm biểu diễn cuối của cả ba chuỗi? Nêu cách xử lý phù hợp.

### Bài E — Causal mask

Một mô hình dự báo bước tiếp theo dùng Transformer encoder nhưng không có attention mask. Trong lúc huấn luyện, input gồm cả chuỗi mục tiêu đã dịch. Vì sao có nguy cơ leakage? Cần mask hoặc dịch input/target như thế nào?

### Bài F — So sánh công bằng

Nhóm so sánh GRU với Transformer trên cùng dataset nhưng GRU chỉ nhận 64 bước quá khứ, Transformer nhận 256 bước. Transformer tốt hơn. Có thể kết luận do kiến trúc không? Hãy đề xuất protocol bổ sung.

### Bài G — Metric forecasting

Một mô hình có MAE thấp ở horizon 1 nhưng sai số tăng mạnh ở horizon 24. Nhóm chỉ báo cáo MAE trung bình trên mọi horizon. Vì sao báo cáo này chưa đủ? Cần bổ sung cách phân tích nào?

### Đáp án tự đối chiếu

**A.** GRU/LSTM là lựa chọn đầu tiên đáng thử vì có thể cập nhật hidden state theo từng mẫu và bộ nhớ trạng thái cố định theo số hidden units. TCN causal cũng đáng thử nếu giữ buffer receptive field chấp nhận được; Transformer causal cần KV cache tăng theo context. Cần đo latency mỗi mẫu, peak memory, throughput, metric theo thời gian, mức trễ phát hiện sự kiện và hiệu năng khi chuỗi chạy dài.

**B.** $R=1+(3-1)(1+2+4)=15$ bước. Receptive field 15 ngắn hơn chu kỳ 20 bước nên không bao phủ trọn chu kỳ trong một output. Có thể tăng số lớp, kernel hoặc thiết kế dilation khác; sau đó kiểm tra hiệu năng thực tế và gridding.

**C.** Số cặp vị trí tăng theo $T^2$. Tăng độ dài từ 256 lên 512 làm phần attention tăng khoảng $(512/256)^2=4$ lần, với chiều biểu diễn và số head không đổi. Attention matrix cũng có số phần tử tăng khoảng 4 lần.

**D.** Với chuỗi dài 7 và 4, vị trí index 9 là padding; output tại đó không phải hidden state cuối hợp lệ. Có thể dùng `pack_padded_sequence` và lấy hidden state cuối từ GRU, hoặc gather output tại `lengths - 1` nếu forward đã xử lý padding đúng theo kiến trúc.

**E.** Nếu token ở vị trí $t$ có thể attention tới vị trí tương lai, mô hình nhìn thấy target cần dự đoán trong lúc train và loss không phản ánh dự báo thật. Cần causal mask chặn các cột tương lai; với next-token prediction, input phải được dịch một bước so với target và mask bảo đảm mỗi vị trí chỉ dùng prefix hợp lệ.

**F.** Không. Transformer được cung cấp context dài gấp bốn lần nên có thêm thông tin quá khứ. Chạy lại cả hai với context 64 và 256, cùng split, horizon, preprocessing, ngân sách tuning/updates và nhiều seed; có thể báo thêm thí nghiệm context sweep để đo độ nhạy theo chiều dài ngữ cảnh.

**G.** MAE trung bình có thể che khuất sai số tăng mạnh ở horizon xa. Cần báo MAE/RMSE từng horizon hoặc nhóm horizon, metric tổng hợp theo quy tắc rõ ràng, so với seasonal naive và kiểm tra sai số theo chu kỳ/nhóm chuỗi.

## 14. Checklist khi so sánh RNN, temporal convolution và Transformer

- [ ] Xác định tác vụ là sequence classification, labeling, forecasting hay generation.
- [ ] Quy định rõ input shape, target alignment, context length và forecast horizon.
- [ ] Chọn split theo thời gian hoặc group phù hợp; tránh cửa sổ chồng lấn giữa train/test.
- [ ] Fit normalization và imputation trên train only; không dùng thống kê tương lai.
- [ ] Xử lý độ dài chuỗi và padding đúng với từng kiến trúc.
- [ ] Với dự báo online, dùng RNN một chiều, causal TCN và causal attention mask.
- [ ] Tính receptive field của TCN và kiểm tra có đủ context hay không.
- [ ] Cung cấp positional information cho Transformer.
- [ ] Ghi batch hiệu dụng, optimizer steps, số mẫu/token đã thấy và lịch learning rate.
- [ ] Cấp ngân sách tuning và số seed tương đương.
- [ ] Dùng cùng metric, evaluator, threshold và quy tắc aggregation.
- [ ] Báo kết quả theo horizon/độ dài/nhóm quan trọng, không chỉ metric trung bình.
- [ ] Đo latency streaming, throughput, peak memory và chi phí context.
- [ ] Ghi rõ KV cache, TCN buffer hoặc hidden state trong benchmark suy luận.
- [ ] Chọn checkpoint bằng validation và chỉ dùng test sau khi khóa protocol.

**Kết luận:** RNN dùng hidden state tuần tự và phù hợp với xử lý streaming có trạng thái gọn; temporal convolution học mẫu cục bộ/đa tỉ lệ với khả năng song song hóa và receptive field hữu hạn; Transformer dùng self-attention để mô hình hóa tương tác giữa các vị trí trong context, đổi lại chi phí attention và cache có thể tăng mạnh với chuỗi dài. Trong **AI_DEEP_LEARNING**, hãy chọn và so sánh các họ kiến trúc theo đúng cấu trúc dữ liệu, yêu cầu causal, context, ngân sách tài nguyên và protocol đánh giá; không suy ra kiến trúc thắng chỉ từ một metric hoặc một cấu hình.
