# Connectionist Temporal Classification cho chuỗi không có căn chỉnh

Trong nhận dạng tiếng nói tự động (Automatic Speech Recognition — ASR), dữ liệu huấn luyện thường gồm âm thanh và bản chép lời, nhưng không có mốc thời gian cho biết từng ký tự, âm vị hoặc từ bắt đầu và kết thúc ở frame nào. **Connectionist Temporal Classification (CTC)** giải quyết bài toán này bằng cách tối ưu xác suất của toàn bộ các chuỗi căn chỉnh có thể tạo ra bản chép lời mục tiêu. Nhờ đó, mô hình học từ cặp âm thanh–văn bản mà không cần căn chỉnh frame-level thủ công.

CTC bổ sung một ký hiệu đặc biệt gọi là **blank**, cho phép mô hình phát ra chuỗi frame dài hơn chuỗi ký tự/từ cuối cùng. Một phép biến đổi gộp các nhãn lặp liên tiếp và bỏ blank sẽ chuyển chuỗi frame thành văn bản. Hàm mất mát CTC cộng xác suất của mọi đường đi tương thích với văn bản đích, thay vì buộc mỗi frame khớp một nhãn duy nhất.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm. Bài thuộc chương **Mạng cho giọng nói**, tập trung vào nguyên lý CTC, thuật toán forward–backward, cách triển khai với PyTorch, giải mã và đánh giá ASR.

Sau bài học, người học có thể:

- Giải thích vì sao CTC phù hợp với chuỗi đầu vào dài và chuỗi đích ngắn khi không có căn chỉnh.
- Định nghĩa blank, CTC path và phép collapse.
- Viết xác suất chuỗi đích bằng tổng xác suất các path tương thích.
- Hiểu quy hoạch động forward–backward trên chuỗi đích mở rộng.
- Kiểm tra điều kiện độ dài tối thiểu, đặc biệt với nhãn lặp liên tiếp.
- Tính output lengths sau convolution/subsampling và dùng `torch.nn.CTCLoss`.
- Phân biệt greedy decoding, prefix beam search và language-model fusion.
- Đánh giá ASR bằng WER/CER, phân tích substitution, deletion và insertion.
- Thiết kế split, batching và thí nghiệm tránh leakage, đồng thời kiểm soát lỗi căn chỉnh.

## 1. Bài toán chuỗi không có căn chỉnh

### 1.1. Âm thanh và bản chép lời có độ dài khác nhau

Một utterance âm thanh được chuyển thành chuỗi đặc trưng theo thời gian:

\[
X=(\boldsymbol{x}_1,\boldsymbol{x}_2,\ldots,\boldsymbol{x}_T),
\]

trong đó mỗi \(\boldsymbol{x}_t\) có thể là log-Mel filterbank, MFCC hoặc feature do frontend học được. Bản chép lời là chuỗi nhãn:

\[
Y=(y_1,y_2,\ldots,y_U),\qquad y_u\in\mathcal V,
\]

với \(\mathcal V\) là vocabulary ký tự, subword hoặc token. Thông thường \(T\gg U\), vì một từ/ký tự kéo dài qua nhiều frame âm thanh.

Ví dụ, một utterance có 400 frame acoustic features nhưng bản chép lời chỉ có 28 ký tự. Dataset thường cung cấp cặp \((X,Y)\), không cung cấp nhãn cho từng frame:

~~~text
Audio frames:   x1  x2  x3  x4  x5  x6  x7  x8  ...
Transcript:                "xin chao"
Frame labels:   chưa biết chính xác
~~~

Nếu dùng cross-entropy thông thường ở từng frame, ta cần biết frame nào ứng với ký tự nào. Việc căn chỉnh thủ công rất tốn công và không ổn định vì tốc độ nói, âm kéo dài, khoảng nghỉ và đồng phát âm khác nhau.

### 1.2. Alignment là gì?

Alignment là ánh xạ giữa các vị trí thời gian trong acoustic sequence và các nhãn đầu ra. Một alignment cụ thể có thể lặp một ký tự qua nhiều frame và chèn blank giữa các ký tự. Nhiều alignment khác nhau vẫn có thể tạo ra cùng một transcript.

CTC xem alignment là biến ẩn. Mô hình không cần biết alignment đúng duy nhất; nó tối ưu tổng xác suất của mọi alignment hợp lệ. Điều này đặc biệt hữu ích khi chỉ có transcript ở cấp utterance.

### 1.3. Kiến trúc CTC điển hình

Một hệ thống CTC thường gồm:

1. **Acoustic frontend:** biến waveform thành frame features hoặc học trực tiếp từ waveform.
2. **Encoder:** CNN, RNN/BiLSTM, Conformer hoặc Transformer tạo biểu diễn theo thời gian.
3. **Projection:** linear layer ánh xạ mỗi frame sang logits trên vocabulary mở rộng có blank.
4. **CTC loss:** tổng hợp xác suất các path tạo ra transcript.
5. **Decoder:** biến posterior frame-level thành chuỗi ký tự/subword/từ.

~~~mermaid
flowchart LR
    A["Waveform"] --> B["Feature extraction"]
    B --> C["Acoustic encoder"]
    C --> D["Frame-level logits"]
    D --> E["Softmax over labels + blank"]
    E --> F["CTC forward-backward loss"]
    E --> G["Greedy / beam decoder"]
    G --> H["Transcript"]
~~~

Encoder có thể giảm số frame bằng convolutional subsampling để giảm compute. Nhưng output length sau subsampling phải được tính chính xác, vì CTC dùng nó để xác định những frame nào là dữ liệu thật, không phải padding.

## 2. Blank, path và phép collapse

### 2.1. Blank token

CTC mở rộng vocabulary bằng một ký hiệu đặc biệt `blank`, ký hiệu \(\varnothing\):

\[
\mathcal V'=\mathcal V\cup\{\varnothing\}.
\]

Blank có nghĩa là tại frame đó không phát ra nhãn đầu ra mới. Nó **không đồng nghĩa hoàn toàn với im lặng** trong waveform; blank có thể xuất hiện ở giữa âm tiết hoặc khi mô hình chưa quyết định phát ra ký tự nào.

Ví dụ vocabulary ký tự:

~~~text
V  = {a, b, c, ...}
V' = {a, b, c, ..., blank}
~~~

Blank phải có một `blank_id` cố định và nhất quán giữa model, loss và decoder. Không đưa blank vào transcript target.

### 2.2. CTC path

Một path là chuỗi nhãn theo từng frame:

\[
\pi=(\pi_1,\pi_2,\ldots,\pi_T),\qquad
\pi_t\in\mathcal V'.
\]

Path có cùng độ dài với chuỗi output của encoder. Path có thể chứa blank và các nhãn lặp liên tiếp.

Ví dụ với transcript đích `cat`, một số path có thể là:

~~~text
c a t blank
blank c c a t t
c blank a a t
~~~

Sau collapse, các path này đều có thể cho ra `cat`.

### 2.3. Phép collapse \(B\)

CTC dùng phép biến đổi \(B\) theo hai bước:

1. Gộp các nhãn giống nhau đứng liên tiếp thành một nhãn.
2. Xóa tất cả blank.

Ví dụ:

| Path \(\pi\) | Sau gộp lặp | Sau bỏ blank \(B(\pi)\) |
| --- | --- | --- |
| `c c a t` | `c a t` | `cat` |
| `blank c a a t` | `blank c a t` | `cat` |
| `c blank a t` | `c blank a t` | `cat` |
| `c a blank t t` | `c a blank t` | `cat` |
| `c a t blank` | `c a t blank` | `cat` |

Thứ tự hai bước rất quan trọng. Path `a blank a` collapse thành `aa`, vì hai ký tự `a` không đứng liền nhau; path `a a` collapse thành `a`.

### 2.4. Vì sao cần blank giữa hai nhãn giống nhau?

Transcript `book` có hai ký tự `o` liền nhau. Path:

~~~text
b o o k
~~~

sẽ gộp hai `o` liên tiếp thành một, tạo `bok`. Để tạo đúng `book`, cần một blank ngăn cách:

~~~text
b o blank o k
~~~

Do đó nhãn lặp liên tiếp làm tăng số frame tối thiểu cần có. Đây là nguyên nhân phổ biến khiến CTC loss không khả thi sau khi encoder subsampling quá mạnh.

### 2.5. Một ví dụ collapse khác

Với transcript `hello`, path có thể là:

~~~text
h h e l blank l o o
~~~

Gộp nhãn lặp liên tiếp tạo:

~~~text
h e l blank l o
~~~

Xóa blank thu được `hello`. Hai chữ `l` vẫn được giữ vì blank nằm giữa chúng.

## 3. Xác suất CTC

### 3.1. Xác suất của một path

Encoder tạo logits cho từng frame và vocabulary mở rộng. Softmax cho xác suất:

\[
p_t(k)=P(\pi_t=k\mid X),\qquad k\in\mathcal V'.
\]

CTC giả định các nhãn đầu ra tại các frame độc lập có điều kiện theo input \(X\) và biểu diễn encoder. Xác suất một path:

\[
\boxed{
P(\pi\mid X)=\prod_{t=1}^{T}p_t(\pi_t)
}.
\]

Đây là giả định conditional independence ở output layer; encoder vẫn có thể sử dụng ngữ cảnh hai chiều/toàn chuỗi để tính \(p_t\). Tuy vậy, CTC không trực tiếp mô hình hóa phụ thuộc ngôn ngữ giữa các nhãn đầu ra như một autoregressive decoder.

### 3.2. Xác suất transcript là tổng của các path

Với transcript đích \(Y\), tập path tương thích:

\[
B^{-1}(Y)=\{\pi\in(\mathcal V')^T:B(\pi)=Y\}.
\]

Xác suất transcript:

\[
\boxed{
P(Y\mid X)=\sum_{\pi\in B^{-1}(Y)}P(\pi\mid X)
}.
\]

Hàm mất mát CTC:

\[
\boxed{
\mathcal L_{\mathrm{CTC}}(X,Y)
=-\log P(Y\mid X)
}.
\]

Mô hình được khuyến khích tăng tổng xác suất của tất cả path có thể collapse thành transcript đúng. Không cần chọn trước một alignment duy nhất.

### 3.3. Ví dụ trực giác với hai frame

Giả sử vocabulary là \(\{a,\varnothing\}\), có hai frame:

| Frame | \(P(a)\) | \(P(\varnothing)\) |
| --- | ---: | ---: |
| 1 | 0.6 | 0.4 |
| 2 | 0.7 | 0.3 |

Các path có thể:

- `a a` có xác suất \(0.6\cdot0.7=0.42\), collapse thành `a`.
- `a blank` có xác suất \(0.6\cdot0.3=0.18\), collapse thành `a`.
- `blank a` có xác suất \(0.4\cdot0.7=0.28\), collapse thành `a`.
- `blank blank` có xác suất \(0.4\cdot0.3=0.12\), collapse thành chuỗi rỗng.

Vì vậy:

\[
P(Y=\texttt{a}\mid X)=0.42+0.18+0.28=0.88.
\]

Loss cho transcript `a`:

\[
\mathcal L_{\mathrm{CTC}}=-\log(0.88)\approx0.1278.
\]

Ví dụ nhỏ cho thấy CTC cộng xác suất nhiều alignment khác nhau. Trong thực tế, số path tăng theo \(T\), không thể liệt kê trực tiếp.

### 3.4. Tại sao không tính tổng bằng brute force?

Số path tiềm năng là \(|\mathcal V'|^T\), tăng theo hàm mũ của số frame. Chỉ một phần nhỏ path collapse về transcript đích, nhưng vẫn quá nhiều để liệt kê. CTC sử dụng quy hoạch động forward–backward để tính tổng xác suất trong thời gian đa thức theo độ dài input và target.

## 4. Forward algorithm bằng quy hoạch động

### 4.1. Mở rộng transcript bằng blank

Để biểu diễn cả việc giữ nguyên nhãn, đi tiếp nhãn mới hoặc bỏ qua blank, chèn blank vào đầu, cuối và giữa mọi nhãn của target:

\[
Y'=(\varnothing,y_1,\varnothing,y_2,\ldots,
\varnothing,y_U,\varnothing).
\]

Độ dài chuỗi mở rộng:

\[
S=2U+1.
\]

Ví dụ target `cat`:

~~~text
Y  = [c, a, t]
Y' = [blank, c, blank, a, blank, t, blank]
~~~

### 4.2. Trạng thái forward

Gọi \(\alpha_t(s)\) là tổng xác suất của mọi path prefix kết thúc tại frame \(t\) và trạng thái \(s\) trong chuỗi mở rộng \(Y'\), đã nhân xác suất phát ra nhãn ở trạng thái đó.

Ta có thể đến trạng thái \(s\) từ:

- \(s\): ở lại cùng nhãn.
- \(s-1\): tiến một vị trí.
- \(s-2\): bỏ qua blank ở giữa, nhưng chỉ khi nhãn hiện tại không phải blank và khác nhãn ở \(s-2\).

Điều kiện skip hai trạng thái ngăn mô hình bỏ qua blank giữa hai ký tự giống nhau.

### 4.3. Công thức forward

Trong miền xác suất:

\[
\alpha_t(s)=p_t(Y'_s)
\left[
\alpha_{t-1}(s)+
\alpha_{t-1}(s-1)+
\mathbb{1}_{\mathrm{skip}(s)}
\alpha_{t-1}(s-2)
\right].
\]

Điều kiện skip:

\[
\operatorname{skip}(s)=
\begin{cases}
1,&Y'_s\ne\varnothing
\ \land\ Y'_s\ne Y'_{s-2},\\
0,&\text{ngược lại}.
\end{cases}
\]

Các trạng thái ngoài phạm vi được xem là xác suất 0. Trong triển khai số học, không cộng trực tiếp xác suất rất nhỏ; dùng log-space.

### 4.4. Khởi tạo và kết thúc

Ở frame đầu tiên, chỉ có hai trạng thái có thể bắt đầu:

\[
\alpha_0(0)=p_0(\varnothing),
\qquad
\alpha_0(1)=p_0(y_1).
\]

Các trạng thái còn lại bằng 0. Sau frame cuối, path hợp lệ có thể kết thúc ở blank cuối cùng hoặc nhãn cuối cùng:

\[
P(Y\mid X)=\alpha_{T-1}(S-1)+\alpha_{T-1}(S-2).
\]

Nếu target rỗng, chuỗi mở rộng chỉ có blank và mọi frame phải phát blank; trường hợp này cần được xử lý theo đúng quy ước của implementation.

### 4.5. Log-space và log-sum-exp

Đặt \(\ell_t(k)=\log p_t(k)\). Khi đó phép cộng xác suất được thay bằng log-sum-exp:

\[
\operatorname{LSE}(a_1,\ldots,a_n)
=\log\sum_i e^{a_i}.
\]

Recurrence:

\[
\log\alpha_t(s)=\ell_t(Y'_s)+
\operatorname{LSE}\left(
\log\alpha_{t-1}(s),
\log\alpha_{t-1}(s-1),
\log\alpha_{t-1}(s-2)
\right),
\]

trong đó nhánh \(s-2\) chỉ được đưa vào nếu điều kiện skip đúng. Log-space tránh underflow khi nhân xác suất của hàng trăm hoặc hàng nghìn frame.

### 4.6. Forward–backward và gradient

Forward tính xác suất prefix đi tới trạng thái; backward tính xác suất suffix còn lại khi bắt đầu từ trạng thái. Kết hợp hai đại lượng cho posterior xác suất một frame được căn chỉnh với nhãn:

\[
\gamma_t(k)=P(\pi_t=k\mid X,Y).
\]

Posterior này tổng hợp trên mọi alignment hợp lệ, không chọn một alignment duy nhất. Gradient của CTC loss theo logits/softmax được hình thành từ chênh lệch giữa posterior mô hình và posterior căn chỉnh có điều kiện transcript. Autograd trong PyTorch xử lý gradient khi gọi `CTCLoss`; người dùng không cần tự triển khai forward–backward trong huấn luyện thông thường.

## 5. Điều kiện khả thi về độ dài

### 5.1. Độ dài target không thể lớn hơn input

Điều kiện cần cơ bản:

\[
T\geq U.
\]

Mỗi nhãn đích cần ít nhất một frame. Nhưng điều kiện này chưa đủ khi target có các nhãn giống nhau đứng liền nhau.

### 5.2. Nhãn lặp liên tiếp cần frame blank ở giữa

Gọi \(R(Y)\) là số cặp nhãn lặp liền kề trong target:

\[
R(Y)=\sum_{u=2}^{U}\mathbb{1}[y_u=y_{u-1}].
\]

Độ dài input tối thiểu để có ít nhất một path hợp lệ:

\[
\boxed{T_{\min}=U+R(Y)}.
\]

Ví dụ:

| Target | \(U\) | \(R(Y)\) | \(T_{\min}\) |
| --- | ---: | ---: | ---: |
| `cat` | 3 | 0 | 3 |
| `book` | 4 | 1 | 5 |
| `hello` | 5 | 1 | 6 |
| `aaa` | 3 | 2 | 5 |
| `miss` | 4 | 1 | 5 |

Với target `aaa`, cần ít nhất 5 frame, ví dụ path `a blank a blank a`. Với `hello`, hai chữ `l` liên tiếp cần một blank ngăn cách, ngoài một frame cho mỗi ký tự.

### 5.3. Subsampling có thể làm CTC không khả thi

Encoder thường giảm độ dài chuỗi để tiết kiệm tính toán. Ví dụ, hai tầng convolution stride 2 có thể giảm xấp xỉ 4 lần số frame. Nếu input có 100 frame, encoder có thể chỉ còn khoảng 25 time steps; target dài 28 nhãn sẽ không có path hợp lệ.

Phải kiểm tra điều kiện trên **output length thực tế của encoder**, không dùng độ dài waveform hoặc feature frames ban đầu:

\[
T_{\mathrm{encoder}}\geq U+R(Y).
\]

### 5.4. Công thức chiều dài convolution

Với một convolution 1D có input length \(L_{\mathrm{in}}\), kernel \(k\), stride \(s\), padding \(p\), dilation \(d\), output length:

\[
L_{\mathrm{out}}=
\left\lfloor
\frac{L_{\mathrm{in}}+2p-d(k-1)-1}{s}+1
\right\rfloor.
\]

Với nhiều tầng, áp dụng công thức tuần tự từng tầng. Không chỉ lấy \(L_{\mathrm{in}}/\prod s\) rồi làm tròn tùy ý, vì padding, kernel và floor có thể làm lệch một vài frame. Một vài frame sai cũng có thể làm mẫu chuyển từ khả thi sang không khả thi.

### 5.5. Kiểm tra dữ liệu trước huấn luyện

Với mỗi utterance, tính:

- Số frame feature đầu vào.
- Output length sau toàn bộ frontend/encoder.
- Target length sau tokenizer.
- Số cặp nhãn lặp liên tiếp \(R(Y)\).
- Slack \(T_{\mathrm{encoder}}-T_{\min}\).

Slack nhỏ có nghĩa mô hình có rất ít lựa chọn căn chỉnh; slack âm là không khả thi. Nên xem histogram slack theo độ dài câu, người nói và domain.

### 5.6. Xử lý mẫu không khả thi

Nếu \(T_{\mathrm{encoder}}<T_{\min}\):

- Kiểm tra lỗi tính output lengths hoặc target tokenizer.
- Giảm mức subsampling hoặc tăng độ phân giải thời gian.
- Điều chỉnh frontend/stride để giữ đủ time steps.
- Xem lại transcript có bị tokenize quá dài hoặc sai nhãn không.
- Loại mẫu lỗi khỏi training chỉ khi có quy tắc rõ ràng và ghi tỷ lệ.

`zero_infinity=True` trong PyTorch có thể đặt loss vô hạn thành zero, giúp tránh NaN/Inf lan vào optimizer. Nhưng đây là biện pháp bảo vệ số học, **không sửa được** nguyên nhân dữ liệu không khả thi. Nếu nhiều mẫu bị zero loss, mô hình đang mất supervision.

## 6. Kiến trúc mạng dùng với CTC

### 6.1. Acoustic frontend

Waveform thường được chia thành các frame chồng lấp, rồi chuyển thành log-Mel filterbank hoặc đặc trưng khác. Ví dụ:

- Sampling rate 16 kHz.
- Window 25 ms, hop 10 ms.
- 80 Mel bins.

Đây chỉ là một cấu hình thường gặp, không phải chuẩn bắt buộc. Cần thống nhất sampling rate, pre-emphasis (nếu dùng), window/hop, normalization và channel handling giữa train và inference.

### 6.2. RNN/BiLSTM + CTC

BiLSTM đọc chuỗi acoustic theo hai chiều và tạo hidden representation tại mỗi frame. Linear projection ánh xạ hidden state sang \(C=|\mathcal V|+1\) logits:

\[
\boldsymbol z_t=W\boldsymbol h_t+\boldsymbol b.
\]

Softmax trên \(C\) lớp tạo phân phối CTC. BiLSTM dùng thông tin tương lai nên phù hợp offline recognition; streaming recognition cần kiến trúc causal hoặc chunked với look-ahead giới hạn.

### 6.3. CNN/Conformer/Transformer + CTC

CNN có thể học local acoustic patterns và giảm temporal resolution. Transformer/Conformer bổ sung self-attention để nắm quan hệ dài hạn; Conformer kết hợp attention và convolution để mô hình hóa cả ngữ cảnh dài lẫn đặc trưng cục bộ.

CTC là objective ở đầu ra, không yêu cầu encoder phải là RNN. Có thể dùng nhiều encoder khác nhau miễn output vẫn là chuỗi frame-level logits theo thời gian.

### 6.4. CTC projection và vocabulary

Nếu vocabulary có \(V\) nhãn, linear projection phải tạo \(V+1\) logits nếu dùng một blank riêng:

\[
\text{logits shape}=[T,B,V+1].
\]

Các nhãn có thể là:

- Ký tự (character CTC).
- Grapheme hoặc phoneme.
- Subword units.
- Word-level units (vocabulary lớn, thường khó hơn).

Character CTC có vocabulary nhỏ nhưng chuỗi dài; subword CTC giảm độ dài target nhưng tokenizer phức tạp hơn và cần xử lý unknown/normalization.

### 6.5. CTC và các mô hình chuỗi khác

| Mô hình | Alignment | Cách tạo output | Đặc điểm |
| --- | --- | --- | --- |
| CTC | Marginalize nhiều monotonic paths | Framewise posterior + collapse | Huấn luyện song song theo frame, giả định conditional independence ở output |
| Attention encoder–decoder | Attention học alignment mềm | Autoregressive | Mô hình hóa phụ thuộc nhãn, có thể khó streaming |
| RNN-T / Transducer | Joint network trên thời gian và output history | Autoregressive theo symbol | Hỗ trợ streaming, objective phức tạp hơn |

CTC đơn giản và hiệu quả cho alignment đơn điệu. Tuy nhiên, vì output distribution factorized theo frame, language modeling mạnh thường cần được bổ sung ở decoder hoặc qua hybrid objective.

## 7. Huấn luyện CTC bằng PyTorch

### 7.1. Quy ước tensor của CTCLoss

`torch.nn.CTCLoss` nhận:

- `log_probs`: shape \([T,B,C]\), là log-softmax, không phải raw logits.
- `targets`: tensor nhãn đích, không chứa blank; có thể là concatenated 1D hoặc padded 2D theo batch.
- `input_lengths`: số time steps hợp lệ của mỗi mẫu sau encoder.
- `target_lengths`: số nhãn đích của mỗi mẫu.

`C` bao gồm cả blank. `blank` mặc định là index 0, nhưng có thể cấu hình. Cần bảo đảm target IDs nằm trong \([0,C-1]\) và không trùng blank ID.

### 7.2. Reduction semantics

PyTorch hỗ trợ các reduction:

- `none`: loss riêng từng mẫu.
- `sum`: cộng loss của batch.
- `mean`: chuẩn hóa loss từng mẫu theo target length rồi lấy trung bình batch theo quy ước của PyTorch.

Vì `mean` có chuẩn hóa theo target length, giá trị loss không giống `sum / batch_size`. Khi so sánh framework hoặc tự tính metric, phải ghi reduction cụ thể.

### 7.3. Ví dụ CTCLoss với logits đã có

~~~python
import torch
import torch.nn.functional as F

blank_id = 0
num_classes = 30  # 29 nhãn + blank
time_steps = 80
batch_size = 2

# logits: [T, B, C], giả lập output của encoder + linear projection.
logits = torch.randn(
    time_steps, batch_size, num_classes,
    dtype=torch.float32,
    requires_grad=True,
)
log_probs = F.log_softmax(logits, dim=-1)

# Targets dạng concatenated 1D; blank_id=0 không xuất hiện trong targets.
targets = torch.tensor(
    [2, 5, 7, 3, 4, 6],
    dtype=torch.long,
)
input_lengths = torch.tensor([80, 72], dtype=torch.long)
target_lengths = torch.tensor([3, 3], dtype=torch.long)

ctc_loss = torch.nn.CTCLoss(
    blank=blank_id,
    reduction="mean",
    zero_infinity=True,
)
loss = ctc_loss(
    log_probs,
    targets,
    input_lengths,
    target_lengths,
)
loss.backward()
print("CTC loss:", float(loss.detach()))
~~~

Trong ví dụ, cả hai target đều dài 3 và không có nhãn lặp liên tiếp, nên \(T_{\min}=3\); input lengths 80 và 72 đều khả thi. Trong dữ liệu thật, phải tính \(R(Y)\) và output lengths cho từng mẫu.

### 7.4. Hàm tính \(T_{\min}\) cho target

~~~python
def ctc_minimum_time(target):
    # target: sequence of integer labels, không chứa blank.
    repeats = sum(
        target[index] == target[index - 1]
        for index in range(1, len(target))
    )
    return len(target) + repeats


examples = {
    "cat": [3, 4, 5],
    "book": [2, 6, 6, 8],
    "aaa": [4, 4, 4],
}
for name, labels in examples.items():
    print(name, ctc_minimum_time(labels))
~~~

Kết quả lần lượt là 3, 5 và 5. Hàm chỉ kiểm tra điều kiện tối thiểu về lặp nhãn; vẫn cần xác minh target IDs hợp lệ, không chứa blank và mapping tokenizer nhất quán.

### 7.5. Tính output length qua Conv1d

~~~python
def conv1d_output_length(length, kernel_size, stride=1,
                         padding=0, dilation=1):
    return (
        (length + 2 * padding - dilation * (kernel_size - 1) - 1)
        // stride
        + 1
    )


def encoder_output_length(length):
    # Ví dụ hai convolution stride=2, kernel=3, padding=1.
    length = conv1d_output_length(
        length, kernel_size=3, stride=2, padding=1
    )
    length = conv1d_output_length(
        length, kernel_size=3, stride=2, padding=1
    )
    return length


for feature_length in [100, 101, 200]:
    print(feature_length, encoder_output_length(feature_length))
~~~

Đối với hai conv kernel 3, stride 2, padding 1, output length là ceil(ceil(L/2)/2) theo công thức tầng. Với frontend khác (Conv2d, pooling, chunking), cần tính theo đúng tensor shape thực tế.

### 7.6. Tạo target concatenated từ batch padded

~~~python
def concatenate_targets(padded_targets, target_lengths):
    # padded_targets: [B, Umax], padding ID tùy quy ước dataset.
    pieces = [
        padded_targets[i, :int(length)]
        for i, length in enumerate(target_lengths)
    ]
    if not pieces:
        return torch.empty(
            0, dtype=padded_targets.dtype,
            device=padded_targets.device,
        )
    return torch.cat(pieces, dim=0)
~~~

Đoạn code giả định target lengths là metadata hợp lệ và padded target được sắp đúng thứ tự. Không dùng padding ID như một target token; chỉ lấy phần tử đến target length. Có thể truyền padded 2D targets trực tiếp cho CTCLoss, nhưng cần đúng shape và lengths.

### 7.7. Kiểm tra tính khả thi trước loss

~~~python
def validate_ctc_batch(targets_list, input_lengths, blank_id=0):
    problems = []
    for index, (target, input_length) in enumerate(
        zip(targets_list, input_lengths)
    ):
        target_ids = [int(token) for token in target]
        if blank_id in target_ids:
            problems.append((index, "target_contains_blank"))
            continue
        minimum = ctc_minimum_time(target_ids)
        if int(input_length) < minimum:
            problems.append((
                index,
                f"input_length={int(input_length)} < minimum={minimum}",
            ))
    return problems
~~~

Chạy kiểm tra này trong data validation hoặc debug mode. Nếu danh sách lỗi không rỗng, kiểm tra frontend length, tokenizer, padding mask và transcript trước khi huấn luyện. Không âm thầm bỏ qua các mẫu lỗi mà không ghi tỷ lệ.

## 8. Greedy decoding

### 8.1. Quy trình

Greedy decoding chọn nhãn có xác suất lớn nhất tại từng frame:

\[
\hat\pi_t=\arg\max_{k\in\mathcal V'}p_t(k),
\]

sau đó áp dụng collapse:

\[
\hat Y=B(\hat\pi).
\]

Greedy decoding không cần beam search và có chi phí thấp. Nó thường là baseline inference đầu tiên cho CTC.

### 8.2. Ví dụ

Giả sử argmax theo frame là:

~~~text
blank h h e l blank l o o blank
~~~

Gộp nhãn lặp liên tiếp:

~~~text
blank h e l blank l o blank
~~~

Xóa blank:

~~~text
hello
~~~

### 8.3. Code greedy decoder

~~~python
def ctc_greedy_decode(log_probs, input_lengths, blank_id=0):
    # log_probs: [T, B, C]
    best_ids = log_probs.argmax(dim=-1)  # [T, B]
    batch_size = best_ids.shape[1]
    decoded = []

    for batch_index in range(batch_size):
        valid_time = int(input_lengths[batch_index])
        frame_ids = best_ids[:valid_time, batch_index].tolist()
        output = []
        previous = None

        for token_id in frame_ids:
            if token_id != previous and token_id != blank_id:
                output.append(token_id)
            previous = token_id

        decoded.append(output)
    return decoded
~~~

Phải cập nhật biến `previous` kể cả khi token hiện tại là blank. Nhờ vậy hai nhãn giống nhau ngăn bởi blank được giữ thành hai nhãn đầu ra. Hàm trả về token IDs; cần tokenizer decoder để chuyển IDs thành chuỗi hiển thị.

### 8.4. Greedy không luôn cho transcript có xác suất lớn nhất

Greedy chọn path có xác suất cao nhất tại từng frame, rồi collapse. Nhưng:

\[
B\left(\arg\max_\pi P(\pi\mid X)\right)
\ne
\arg\max_Y\sum_{\pi:B(\pi)=Y}P(\pi\mid X)
\]

trong trường hợp tổng xác suất của nhiều path cùng transcript làm transcript đó có xác suất cao hơn một path đơn lẻ khác. Vì thế greedy decoding không bảo đảm tìm transcript MAP theo CTC sequence probability.

## 9. Prefix beam search và language model

### 9.1. Vì sao dùng beam search?

Beam search giữ nhiều prefix có triển vọng thay vì chỉ một path tốt nhất tại mỗi frame. Nó cộng xác suất của các path cùng prefix, nhờ đó gần với tối ưu transcript-level hơn greedy.

Beam width \(K\) là số prefix được giữ sau mỗi time step. Beam width lớn có thể cải thiện kết quả nhưng tăng compute và memory; beam width 1 gần với greedy nhưng implementation prefix beam vẫn có thể khác cách gộp xác suất.

### 9.2. Tách xác suất prefix kết thúc bằng blank và non-blank

Với prefix \(l\), prefix beam search lưu:

- \(p_b(l)\): tổng xác suất các path collapse thành \(l\) và kết thúc bằng blank.
- \(p_{nb}(l)\): tổng xác suất các path collapse thành \(l\) và kết thúc bằng nhãn không blank.

Tổng xác suất prefix:

\[
p(l)=p_b(l)+p_{nb}(l).
\]

Tách hai trạng thái này cần thiết để xử lý nhãn lặp. Khi nhãn tiếp theo bằng ký tự cuối của prefix, việc mở rộng từ path kết thúc bằng non-blank có thể chỉ lặp lại ký tự frame-level và không tạo nhãn mới; muốn tạo thêm ký tự giống nhau phải có blank ngăn cách.

### 9.3. Ý tưởng cập nhật prefix

Ở mỗi frame:

1. Với mỗi prefix đang có trong beam, cập nhật xác suất giữ nguyên prefix khi frame phát blank.
2. Với token không blank, cập nhật prefix mở rộng.
3. Nếu token giống ký tự cuối, phân biệt path kết thúc blank và non-blank để không gộp nhầm ký tự lặp.
4. Gộp xác suất của các path dẫn tới cùng prefix bằng log-sum-exp.
5. Giữ top-K prefix theo tổng xác suất.

Chi tiết recurrence cần theo đúng định nghĩa prefix beam search; không thể thay bằng cách lấy top-K framewise labels độc lập.

### 9.4. Language-model fusion

CTC acoustic model có thể kết hợp với language model (LM) trong beam scoring:

\[
\operatorname{Score}(Y)
=\log P_{\mathrm{CTC}}(Y\mid X)
+\alpha\log P_{\mathrm{LM}}(Y)
+\beta |Y|.
\]

Trong đó:

- \(\alpha\): trọng số language model.
- \(\beta\): insertion/length bonus hoặc penalty theo quy ước decoder.
- \(|Y|\): độ dài chuỗi theo đơn vị được chọn (token, từ hoặc ký tự).

Một số decoder còn dùng lexicon, word boundary token, hotword biasing hoặc score normalization. Dấu của \(\beta\) và cách áp dụng length bonus tùy implementation; phải ghi đúng convention.

### 9.5. Chọn LM weight và beam width

Tune \(\alpha,\beta,K\) trên validation. Nếu LM weight quá lớn, decoder có thể ưu tiên câu phổ biến nhưng bỏ qua âm thanh, tạo câu trôi chảy nhưng không đúng nội dung. Nếu quá nhỏ, lỗi chính tả/ngữ pháp do acoustic ambiguity có thể tăng.

Khi đánh giá, báo:

- Greedy baseline.
- Beam search không LM.
- Beam search có LM.
- Beam width, LM weight, insertion bonus.
- Latency và memory của từng decoder.

Không tune decoder trên test.

### 9.6. Lexicon và tokenization

Character CTC thường ghép ký tự thành từ bằng dấu cách/word delimiter. Subword CTC cần decoder ghép token theo quy tắc tokenizer. Word-level CTC có thể cần lexicon để giới hạn từ hợp lệ.

Đối với tiếng Việt, phải xác định rõ đơn vị token hóa. Khoảng trắng thường phân tách âm tiết, trong khi một từ có thể gồm nhiều âm tiết; WER theo khoảng trắng và WER theo word segmentation có thể cho kết quả khác nhau. Nên báo rõ normalization và tokenizer được dùng.

## 10. Forced alignment và timestamp

### 10.1. CTC có thể hỗ trợ alignment sau huấn luyện

CTC được huấn luyện mà không cần frame alignment, nhưng sau khi có transcript, forward–backward có thể ước lượng posterior alignment theo từng frame. Một cách đơn giản hơn là tìm best path tương thích transcript (Viterbi alignment).

Các posterior/frame alignment có thể hỗ trợ:

- Ước lượng thời điểm ký tự/subword xuất hiện.
- Phát hiện vùng âm thanh bị transcript bỏ sót.
- Tạo timestamp thô cho subtitle.
- Kiểm tra transcript và audio có khớp nhau không.

### 10.2. Forced alignment khác recognition

Recognition nhận audio và dự đoán transcript. Forced alignment nhận cả audio **và transcript đã biết**, rồi tìm cách căn chỉnh transcript đó vào audio. Nó không chứng minh transcript là đúng; transcript sai vẫn có thể được căn chỉnh với score thấp hoặc alignment bất thường.

### 10.3. Timestamp từ frame

Nếu encoder output có frame step tương ứng \(\Delta t\) giây, frame index \(t\) có thể ánh xạ gần đúng sang thời gian:

\[
\text{time}(t)\approx t\Delta t+\text{offset}.
\]

Offset phụ thuộc frontend windowing, center padding và cách gán timestamp cho frame. Với convolutional subsampling, cần tính receptive field/stride và offset chính xác thay vì chỉ nhân index với tổng stride.

### 10.4. Giới hạn alignment CTC

CTC alignment có tính đơn điệu và thường không cho biết ranh giới âm học chính xác như forced aligner chuyên dụng. Một ký tự có thể có posterior trải trên nhiều frame; timestamp lấy từ argmax có thể dao động. Cần đánh giá bằng dữ liệu có mốc thời gian hoặc kiểm tra thủ công trên mẫu đại diện.

## 11. Đánh giá ASR bằng WER và CER

### 11.1. Word Error Rate (WER)

WER đo số lỗi chỉnh sửa cần để biến hypothesis thành reference:

\[
\boxed{
\operatorname{WER}=\frac{S+D+I}{N}
}
\]

Trong đó:

- \(S\): số substitution (thay một từ bằng từ khác).
- \(D\): số deletion (bỏ sót từ reference).
- \(I\): số insertion (thêm từ không có trong reference).
- \(N\): số từ trong reference.

WER thường được báo dưới dạng phần trăm. WER có thể lớn hơn 100% nếu có nhiều insertion; không được clip về 100%.

### 11.2. Ví dụ WER

Reference:

~~~text
toi muon dat ve tau
~~~

Hypothesis:

~~~text
toi muon mua ve tau hom nay
~~~

Một căn chỉnh edit distance có thể có 1 substitution (`dat` → `mua`) và 2 insertions (`hom nay`), không có deletion. Với \(N=5\):

\[
\operatorname{WER}=\frac{1+0+2}{5}=0.6=60\%.
\]

WER dựa trên edit distance tối thiểu; nếu có nhiều cách căn chỉnh cùng chi phí, số substitution/deletion/insertion có thể được phân bổ khác nhau nhưng tổng \(S+D+I\) giữ nguyên.

### 11.3. Character Error Rate (CER)

CER áp dụng cùng công thức trên ký tự:

\[
\operatorname{CER}=\frac{S_c+D_c+I_c}{N_c},
\]

trong đó các đại lượng được đếm ở cấp ký tự. CER ít phụ thuộc word segmentation hơn WER và thường hữu ích cho ngôn ngữ không có ranh giới từ rõ ràng hoặc cho character-level CTC.

CER vẫn phụ thuộc quy tắc chuẩn hóa: có tính dấu câu, khoảng trắng, chữ hoa/thường và dấu tiếng Việt hay không.

### 11.4. Tokenization và normalization tiếng Việt

Tiếng Việt có khoảng trắng giữa âm tiết, nhưng một từ có thể gồm nhiều âm tiết (ví dụ một cụm từ ghép). Vì vậy:

- WER theo whitespace token có thể đếm âm tiết như từ.
- WER theo word segmentation phụ thuộc bộ tách từ và phiên bản.
- CER có thể phù hợp hơn để so lỗi ký tự, nhưng không đo trực tiếp lỗi từ/ngữ nghĩa.

Quy trình evaluation phải công bố text normalization: lowercase, xử lý dấu câu, số, viết tắt, ký hiệu và dấu tiếng Việt. Không tự bỏ dấu nếu sản phẩm cần phân biệt chính tả và ý nghĩa. Reference và hypothesis phải đi qua cùng một normalization.

### 11.5. Các metric bổ sung

WER/CER không cho biết loại lỗi hoặc chất lượng ngữ nghĩa. Có thể bổ sung:

- Sentence error rate (SER): tỷ lệ utterance có ít nhất một lỗi.
- Substitution/deletion/insertion rates riêng.
- WER theo người nói, accent, noise condition, độ dài utterance.
- Latency/real-time factor (RTF) cho streaming hoặc inference.
- Semantic error analysis khi lỗi từ không đồng nghĩa với lỗi nội dung.

### 11.6. Ví dụ tính WER bằng jiwer

~~~python
from jiwer import wer, cer

references = [
    "toi muon dat ve tau",
    "hom nay troi dep",
]
hypotheses = [
    "toi muon mua ve tau hom nay",
    "hom nay troi rat dep",
]

print("WER:", wer(references, hypotheses))
print("CER:", cer(references, hypotheses))
~~~

Code giả định reference/hypothesis đã được chuẩn hóa thống nhất và `jiwer` đã cài đặt. Cần ghi phiên bản thư viện và normalization transform, vì các phiên bản/cấu hình khác nhau có thể tokenize và xử lý khoảng trắng khác nhau.

## 12. Pipeline huấn luyện CTC

### 12.1. Chuẩn bị audio và transcript

Với mỗi utterance, lưu:

- Audio waveform hoặc đường dẫn file.
- Sampling rate và số channel.
- Transcript đã kiểm tra.
- Speaker/session/source metadata cho split.
- Feature length trước encoder.
- Target token IDs và target length.

Audio nhiều sampling rates cần resample về cấu hình thống nhất. Stereo có thể chuyển mono theo quy tắc cố định hoặc giữ channel nếu model hỗ trợ. Transcript cần normalization nhất quán và tokenizer không phát sinh blank ID trong target.

### 12.2. Data split chống leakage

Không nên chia ngẫu nhiên các segment cùng một recording sang train và test. Với ASR, các nhóm có thể gây leakage:

- Speaker: giọng, accent và đặc điểm phát âm.
- Session/recording: nền âm, micro và điều kiện thu.
- Prompt/script: cùng câu đọc được lặp ở nhiều speaker.
- Source/device: cùng thiết bị hoặc môi trường.
- Time: dữ liệu triển khai tương lai.

Nếu mục tiêu là nhận dạng speaker mới, cần group split theo speaker. Nếu mục tiêu là robustness theo thiết bị, hold out device/source. Nếu mục tiêu là triển khai theo thời gian, dùng time split.

### 12.3. Batching theo độ dài

Audio có độ dài rất khác nhau. Padding mọi mẫu theo utterance dài nhất có thể làm lãng phí compute và làm sai input lengths nếu mask không được truyền đúng. Các cách:

- Bucketing theo duration/feature length.
- Dynamic batching theo tổng số frames.
- Padding trong collate function và giữ `input_lengths`.
- Mask padding ở encoder khi kiến trúc cần.

Nếu encoder attention không mask padding, hidden states ở vùng padding có thể ảnh hưởng các frame hợp lệ. Dù CTCLoss bỏ qua phần sau `input_lengths`, encoder vẫn cần xử lý padding đúng.

### 12.4. Data augmentation cho speech

Một số augmentation thường dùng:

- Speed perturbation (ví dụ thay đổi tốc độ nhẹ).
- Additive noise và room impulse response.
- Volume/gain perturbation.
- SpecAugment: time masking và frequency masking trên spectrogram.
- Bandwidth/channel perturbation nếu phản ánh môi trường triển khai.

Augmentation phải giữ transcript. Không biến đổi tốc độ quá mạnh làm thay đổi khả năng hiểu hoặc làm target không còn phù hợp; kiểm tra sampling rate, duration và output length sau biến đổi.

### 12.5. Training loop khái quát

~~~python
import torch
import torch.nn.functional as F


def ctc_training_step(
    model, features, targets, feature_lengths,
    target_lengths, optimizer, ctc_loss_fn,
):
    model.train()
    optimizer.zero_grad(set_to_none=True)

    # Model trả logits [B, T_out, C] và lengths sau encoder.
    logits, output_lengths = model(features, feature_lengths)
    log_probs = F.log_softmax(
        logits.float(), dim=-1
    ).transpose(0, 1).contiguous()  # [T_out, B, C]

    # Kiểm tra feasibility trước khi loss.
    # targets là concatenated 1D; target_lengths mô tả từng phần.
    offset = 0
    target_list = []
    for length in target_lengths.tolist():
        target_list.append(targets[offset:offset + length].tolist())
        offset += length

    problems = validate_ctc_batch(
        target_list, output_lengths, blank_id=ctc_loss_fn.blank
    )
    if problems:
        raise ValueError(f"CTC batch không khả thi: {problems}")

    loss = ctc_loss_fn(
        log_probs,
        targets,
        output_lengths,
        target_lengths,
    )
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
    optimizer.step()
    return float(loss.detach())
~~~

Đây là skeleton minh họa, giả định model nhận `features` và `feature_lengths`, trả logits cùng output lengths chính xác; `targets` là tensor 1D đã nối. Tùy phiên bản PyTorch/backend, `input_lengths` và `target_lengths` có thể cần nằm trên CPU; cần theo API của phiên bản đang dùng. Với mixed precision, thường giữ log-softmax/CTC loss ở float32 để ổn định.

### 12.6. Gradient clipping và optimizer

CTC loss có thể tạo gradient lớn, đặc biệt ở giai đoạn đầu hoặc với chuỗi dài. Gradient clipping theo norm giúp hạn chế bước cập nhật quá lớn. Cần log gradient norm trước clipping, loss và tỷ lệ mẫu zero/infinite.

Optimizer (Adam/AdamW/SGD), learning rate schedule, warm-up và weight decay phụ thuộc encoder. Không có một cấu hình tối ưu chung cho mọi CTC model; so sánh phải giữ ngân sách update và validation protocol rõ ràng.

### 12.7. Chọn checkpoint

Training loss giảm không bảo đảm WER validation giảm. Nên:

- Decode validation định kỳ bằng decoder nhất quán.
- Theo dõi WER/CER cùng CTC loss.
- Chọn checkpoint theo metric sản phẩm đã xác định.
- Theo dõi train–validation gap.
- Lưu tokenizer, blank ID, frontend config và decoder config cùng checkpoint.

Nếu tune beam width hoặc LM weight, tách model checkpoint selection khỏi decoder tuning hoặc ghi rõ search procedure trên validation.

### 12.8. Collate batch có độ dài biến thiên

~~~python
from torch.nn.utils.rnn import pad_sequence


def collate_ctc(batch):
    # Mỗi phần tử: (features [T_i, F], target_ids [U_i]).
    feature_sequences, target_sequences = zip(*batch)
    input_lengths = torch.tensor(
        [sequence.size(0) for sequence in feature_sequences],
        dtype=torch.long,
    )
    target_lengths = torch.tensor(
        [sequence.numel() for sequence in target_sequences],
        dtype=torch.long,
    )
    padded_features = pad_sequence(
        feature_sequences,
        batch_first=True,
        padding_value=0.0,
    )
    concatenated_targets = torch.cat(target_sequences, dim=0)
    return (
        padded_features,
        concatenated_targets,
        input_lengths,
        target_lengths,
    )
~~~

Collate function này chỉ pad acoustic features và nối target labels. Model phải nhận `input_lengths` để mask/pool đúng và trả về `output_lengths` sau encoder. Nếu target có thể rỗng, cần kiểm tra quy tắc xử lý target length bằng 0 trong framework và dataset; không tự thêm blank vào target để tránh lỗi.

## 13. Lỗi thường gặp khi triển khai CTC

| Lỗi | Hệ quả | Cách kiểm tra |
| --- | --- | --- |
| Đưa blank vào target | Sai định nghĩa target và loss | Assert blank ID không xuất hiện trong target IDs |
| Dùng raw logits thay `log_softmax` | Loss không nhận log probabilities đúng | Kiểm tra `log_probs.exp().sum(-1)` gần 1 |
| Nhầm shape \([B,T,C]\) với \([T,B,C]\) | CTC đọc sai batch/time | Chuyển `transpose(0, 1)` đúng chỗ |
| Input lengths lấy trước subsampling | Loss tính trên frame padding/length sai | Tính length qua từng tầng encoder |
| Target lengths không khớp concatenated targets | Cắt nhầm nhãn giữa utterances | Kiểm tra tổng target lengths bằng số phần tử target |
| Bỏ qua nhãn lặp khi tính \(T_{\min}\) | Mẫu tưởng hợp lệ nhưng không có path | Tính \(U+R(Y)\) |
| Subsampling quá mạnh | CTC path không tồn tại | Thống kê slack theo utterance |
| Không mask padding trong encoder | Padding ảnh hưởng hidden states | Kiểm tra attention/padding masks |
| Coi blank là silence | Diễn giải sai alignment | Nhớ blank là nhãn no-output, không phải nhãn âm học |
| Collapse bỏ blank trước khi gộp lặp | Mất phân biệt nhãn lặp có blank ngăn cách | Gộp lặp liền kề rồi mới bỏ blank |
| Greedy được coi là MAP transcript | Đánh giá thấp khả năng beam search | So greedy và prefix beam |
| LM weight tune trên test | Test leakage | Chọn trên validation |
| `zero_infinity=True` che mẫu lỗi | Mất supervision mà không biết | Log số loss zero và mẫu không khả thi |
| WER normalization không nhất quán | So sánh metric không công bằng | Dùng cùng normalization cho reference/hypothesis |
| Chia ngẫu nhiên segment cùng speaker/session | Leakage, WER lạc quan | Group split theo kịch bản triển khai |

### 13.1. Chẩn đoán khi CTC loss không giảm

Nếu CTC loss rất lớn, NaN hoặc không giảm:

1. Kiểm tra vocabulary size, blank ID và target IDs.
2. Xác minh logits shape và `log_softmax`.
3. Kiểm tra input lengths sau encoder và target lengths.
4. Tính \(T_{\min}=U+R(Y)\) cho từng mẫu.
5. Kiểm tra transcript normalization, audio duration và sample rate.
6. Xem posterior blank có chiếm gần như toàn bộ frames không.
7. Kiểm tra gradient norm, learning rate và mixed precision.
8. Overfit một batch nhỏ để xác nhận pipeline có thể học.

Nếu train loss giảm nhưng WER không giảm, xem greedy/beam decoding, tokenizer decode, text normalization, domain mismatch và quality của transcript.

### 13.2. Blank dominance

Ở giai đoạn đầu, mô hình có thể phát blank ở phần lớn frames. Điều này không nhất thiết là lỗi vì target ngắn hơn nhiều so với input. Nhưng nếu posterior blank gần 1 ở mọi frame trong thời gian dài và decoded transcript rỗng, cần kiểm tra:

- Blank ID có bị nhầm với ký tự thường không.
- Target IDs có vô tình chứa padding/blank không.
- Input lengths có quá ngắn hoặc sai không.
- Learning rate/initialization có phù hợp không.
- Batch có nhiều mẫu bị zero loss không.

Không ép blank probability thấp bằng cách thay đổi target mapping; cần sửa nguyên nhân dữ liệu/optimization.

## 14. Thiết kế thí nghiệm CTC

### 14.1. Baseline có thể tái lập

Ghi đầy đủ:

- Sampling rate, frontend features, window/hop, normalization.
- Vocabulary/tokenizer, blank ID và text normalization.
- Encoder architecture, hidden size, layers và subsampling.
- Optimizer, learning rate, schedule, batch token/frame budget.
- CTC reduction, zero-infinity policy, gradient clipping.
- Decoder type, beam width, LM, lexicon và scoring weights.
- Dataset split theo speaker/session/source/time.

### 14.2. Ablation theo giả thuyết

| Run | Thay đổi | Câu hỏi |
| --- | --- | --- |
| A — Encoder | BiLSTM so với Conformer | Encoder nào cho WER tốt hơn dưới cùng budget? |
| B — Subsampling | Stride thấp so với cao | Tốc độ tăng có làm mất alignment capacity không? |
| C — Units | Character so với subword | Target length và OOV/error pattern thay đổi thế nào? |
| D — Augmentation | Không SpecAugment so với có | Robustness với noise/channel có cải thiện không? |
| E — Decoder | Greedy so với beam | Lợi ích recognition và latency là bao nhiêu? |
| F — Language model | Không LM so với LM fusion | LM giúp bao nhiêu và có tạo hallucination không? |
| G — Input features | MFCC/log-Mel/learned frontend | Feature representation ảnh hưởng thế nào? |

Chỉ thay một nhóm yếu tố trong mỗi ablation. Giữ split, tokenizer (trừ run units), số update, compute budget và evaluation normalization cố định. Khi thay subsampling, phải kiểm tra target feasibility và số output frames.

### 14.3. Báo cáo metric và tài nguyên

**Recognition quality**

- WER, CER, SER.
- Substitution/deletion/insertion.
- WER/CER theo speaker, accent, noise, duration và domain.
- Greedy và beam-decoded WER.

**Training/runtime**

- CTC train/validation loss.
- Epoch time, utterances/second hoặc frames/second.
- Real-time factor, p50/p95 latency.
- Peak GPU memory, model size.
- Decoder beam width và LM memory/latency.

### 14.4. Lặp seed và khoảng bất định

Kết quả ASR có thể biến động theo initialization, batch order và decoder. Nếu có ngân sách, chạy nhiều seed và báo mean/std. Có thể bootstrap theo utterance hoặc speaker/session group để ước lượng confidence interval. Nếu nhiều utterances của cùng speaker tương quan, bootstrap từng utterance độc lập có thể đánh giá thấp độ bất định; chọn group unit phù hợp.

### 14.5. Error analysis

Lấy mẫu lỗi theo:

- Substitution: nhầm âm gần nhau, từ đồng âm hoặc thực thể.
- Deletion: bỏ từ ngắn, âm cuối, từ chức năng hoặc đoạn nói nhỏ.
- Insertion: hallucination trong noise, lặp từ hoặc LM bias.
- Long utterances: lỗi tích lũy theo thời gian.
- Accent/noise/device: lỗi tập trung ở nhóm nào.
- Code-switching/English terms: lỗi tokenizer và vocabulary.

Mỗi nhóm lỗi cần ví dụ có audio, reference, hypothesis và điều kiện ghi âm nếu được phép sử dụng. Không chỉ đọc những ví dụ mô hình nhận đúng.

### 14.6. Streaming và latency

CTC với BiLSTM hai chiều hoặc Transformer non-causal có thể cần toàn bộ utterance, nên không mặc định là streaming. Muốn streaming, encoder phải causal hoặc chunked, có state/look-ahead giới hạn; decoder phải cập nhật hypothesis theo thời gian.

Đo latency từ audio arrival tới partial/final transcript, không chỉ thời gian forward trên một waveform đã có sẵn. Real-time factor:

\[
\operatorname{RTF}=
\frac{\text{thời gian xử lý audio}}
{\text{thời lượng audio}}.
\]

RTF nhỏ hơn 1 thường có nghĩa xử lý nhanh hơn thời lượng audio trên phần cứng/điều kiện đo đó, nhưng không phản ánh đầy đủ latency đầu-cuối, queueing và thời gian chờ look-ahead.

## 15. Bài tập thực hành và tự đối chiếu

Hãy giải từng bài độc lập trước khi xem đáp án. Các xác suất và số liệu được tạo để luyện tính toán, không phải kết quả benchmark.

### Bài 1 — Collapse path

Với blank ID ký hiệu là \(\varnothing\), áp dụng CTC collapse cho các path:

1. `a a blank b b`
2. `a blank a`
3. `blank c c a blank t`
4. `m m i s blank s`

Giải thích vì sao path thứ hai tạo ra hai ký tự `a`, còn hai `a` liền nhau chỉ tạo một.

### Bài 2 — Xác suất transcript

Vocabulary chỉ gồm `a` và blank. Hai frame có:

| Frame | \(P(a)\) | \(P(blank)\) |
| --- | ---: | ---: |
| 1 | 0.6 | 0.4 |
| 2 | 0.7 | 0.3 |

Tính xác suất transcript `a` và CTC loss. Xác suất của path `blank blank` đóng góp cho transcript nào?

### Bài 3 — Độ dài tối thiểu

Tính \(T_{\min}\) cho các target:

1. `cat`
2. `book`
3. `committee`
4. `aaa`

Giải thích tại sao số ký tự chưa đủ để kiểm tra feasibility.

### Bài 4 — Subsampling

Một frontend có hai Conv1d liên tiếp, mỗi tầng kernel 3, stride 2, padding 1, dilation 1. Input có 101 feature frames. Tính output length sau mỗi tầng. Nếu target có 26 nhãn và không có nhãn lặp liên tiếp, mẫu có khả thi không?

### Bài 5 — Kiểm tra target

CTC dùng blank ID 0. Một target được mã hóa thành `[3, 0, 5, 5, 7]`, input length sau encoder là 6.

1. Vì sao target này không hợp lệ?
2. Nếu bỏ blank khỏi target, chuỗi còn lại là gì?
3. Tính \(T_{\min}\) và kết luận input length 6 có khả thi không?

### Bài 6 — Shape CTCLoss

Encoder trả logits shape \([B,T,C]=[4,120,35]\). Hãy nêu shape cần truyền cho `CTCLoss`, ý nghĩa `input_lengths`, và vì sao phải dùng log-softmax. Blank ID là 0.

### Bài 7 — Greedy collapse

Argmax frame-level là:

`blank, h, h, e, l, blank, l, o, o`

Hãy decode bằng greedy. Điều gì xảy ra nếu decoder xóa blank trước khi gộp nhãn lặp?

### Bài 8 — Greedy và transcript MAP

Giải thích bằng lời vì sao path có xác suất cao nhất không nhất thiết collapse thành transcript có xác suất cao nhất. Nêu vai trò của prefix beam search.

### Bài 9 — WER

Reference: `toi muon dat ve tau`.

Hypothesis: `toi muon mua ve tau hom nay`.

Giả sử căn chỉnh tối thiểu có một substitution và hai insertions. Tính WER. Nếu reference có 5 từ, WER có thể lớn hơn 100% trong trường hợp nào?

### Bài 10 — Chọn split

Dataset có 50.000 utterances từ 200 speaker, mỗi speaker có nhiều session và có một phần script được đọc lặp lại. Mục tiêu là đánh giá khả năng nhận dạng speaker mới. Đề xuất split và nêu hai nguồn leakage cần tránh.

### Bài 11 — Chẩn đoán loss

CTC loss là NaN ở một số batch; `zero_infinity=True` làm loss batch giảm bất thường. Nêu ít nhất năm kiểm tra cần thực hiện trước khi thay optimizer.

### Bài 12 — Decoder và language model

Beam search có LM làm WER validation giảm, nhưng trên một nhóm utterances có tên riêng mới, hypothesis thường bị thay bằng cụm từ phổ biến. Giải thích nguyên nhân và đề xuất cách tune/đánh giá.

### Bài 13 — Tokenization tiếng Việt

Một nhóm đánh giá báo WER theo whitespace token, nhóm khác dùng word segmentation. Vì sao kết quả có thể khác nhau? Đề xuất cách báo cáo để so sánh model công bằng.

### Bài 14 — Thiết kế ablation

Bạn muốn xác định WER giảm đến từ Conformer, SpecAugment hay beam search. Thiết kế tối thiểu bốn run có đối chứng; nêu yếu tố cần giữ cố định và metric/runtime cần ghi.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.**

1. `a a blank b b` → gộp lặp `a blank b` → `ab`.
2. `a blank a` → không có nhãn giống nhau đứng liền nhau → `aa`.
3. `blank c c a blank t` → `blank c a blank t` → `cat`.
4. `m m i s blank s` → `m i s blank s` → `miss`.

Blank ngăn cách hai ký tự giống nhau nên sau khi gộp lặp, hai ký tự vẫn còn. Nếu chúng đứng liền nhau, CTC coi đó là cùng một nhãn kéo dài.

**Bài 2.** Các path collapse thành `a`: `a a` có xác suất 0.42, `a blank` 0.18, `blank a` 0.28. Tổng \(P(a\mid X)=0.88\), loss \(=-\log(0.88)\approx\boxed{0.1278}\). Path `blank blank` collapse thành chuỗi rỗng.

**Bài 3.** `cat`: \(U=3,R=0,T_{\min}=3\). `book`: \(U=4,R=1,T_{\min}=5\). `committee`: chuỗi ký tự c-o-m-m-i-t-t-e-e có 3 cặp lặp liền kề (mm, tt, ee), nên \(U=9,R=3,T_{\min}=12\). `aaa`: \(U=3,R=2,T_{\min}=5\). Cần tính nhãn lặp vì mỗi cặp giống nhau liên tiếp cần blank ngăn cách.

**Bài 4.** Tầng 1: \(\lfloor(101+2-2-1)/2+1\rfloor=51\). Tầng 2: \(\lfloor(51+2-2-1)/2+1\rfloor=26\). Target dài 26 và không lặp liên tiếp nên \(T_{\min}=26\); mẫu vừa đủ khả thi, không có slack.

**Bài 5.** Target không được chứa blank; blank chỉ thuộc output path. Sau khi bỏ phần tử sai theo mapping đã xác minh, target dự kiến là `[3,5,5,7]`. Có một cặp nhãn lặp, \(U=4,R=1,T_{\min}=5\). Input length 6 khả thi nếu target IDs và transcript thực sự đúng. Không nên tự xóa blank trong dữ liệu nếu blank ID thực ra là một nhãn thường do mapping bị cấu hình sai; cần kiểm tra tokenizer trước.

**Bài 6.** `CTCLoss` nhận `log_probs` shape \([T,B,C]=[120,4,35]\). `input_lengths` là số frame output hợp lệ của từng utterance sau encoder, không phải độ dài padded. Dùng `log_softmax` để mỗi timestep là log probability trên 35 classes, gồm blank ID 0.

**Bài 7.** Greedy collapse: `blank h h e l blank l o o` → `blank h e l blank l o` → `hello`. Nếu xóa blank trước khi gộp lặp, hai `l` ngăn bởi blank sẽ trở thành liền nhau rồi bị gộp thành một, làm sai thành `helo`.

**Bài 8.** Greedy chỉ chọn một nhãn tốt nhất ở mỗi frame, tạo một path duy nhất. Nhiều path xác suất thấp hơn có thể cùng collapse về một transcript; tổng xác suất của chúng có thể lớn hơn xác suất transcript từ path greedy. Prefix beam giữ nhiều prefix và cộng xác suất các path tương ứng để ước lượng transcript có tổng xác suất cao hơn.

**Bài 9.** \(S=1,D=0,I=2,N=5\), nên WER \(=(1+0+2)/5=\boxed{0.6=60\%}\). WER có thể vượt 100% khi số insertion và substitution cộng lại lớn hơn số từ reference, ví dụ hypothesis rất dài trong khi reference ngắn.

**Bài 10.** Group split theo speaker: tất cả session/utterances của một speaker chỉ thuộc một split. Có thể dùng speaker-disjoint train/validation/test, stratify theo accent/domain nếu phù hợp. Tránh cùng speaker xuất hiện ở nhiều split và cùng recording/segment gần trùng xuất hiện giữa train/test. Nếu mục tiêu còn yêu cầu câu chưa thấy, hãy hold out script; nếu chỉ kiểm tra speaker mới thì prompt overlap có thể là một phần hợp lệ của thiết kế.

**Bài 11.** Kiểm tra: blank ID và target mapping; target có blank/padding không; `log_softmax` và tensor shape; input lengths sau subsampling; target lengths/concatenation; \(T_{\min}=U+R(Y)\); mẫu có audio rỗng/sai sample rate; mixed precision/overflow; số mẫu bị zero loss. `zero_infinity` không sửa feasibility.

**Bài 12.** LM quá mạnh có thể ưu tiên cụm phổ biến thay vì acoustic evidence, gây insertion/substitution ở tên riêng. Tune LM weight và insertion bonus trên validation có tên riêng; bổ sung vocabulary/hotword hoặc lexicon nếu phù hợp; báo WER theo nhóm named entities và kiểm tra false insertions. Giữ test độc lập.

**Bài 13.** Whitespace tách âm tiết, còn word segmentation có thể ghép nhiều âm tiết thành một từ. Cùng một lỗi transcript có thể tạo số lỗi token khác nhau. Cần công bố tokenizer/normalization, phiên bản, và có thể báo cả CER lẫn WER theo một chuẩn segmentation cố định.

**Bài 14.** Ví dụ R0 BiLSTM + không SpecAugment + greedy; R1 chỉ thay encoder thành Conformer; R2 giữ Conformer và bật SpecAugment; R3 giữ model/augmentation như R2 nhưng dùng beam search. Giữ split, tokenizer, frontend, optimizer budget và normalization. Ghi WER/CER, S/D/I, RTF, p95 latency, peak memory; tách WER acoustic/greedy khỏi WER sau LM/beam.

</details>

## 16. Checklist triển khai CTC

- [ ] Transcript được chuẩn hóa và tokenize nhất quán; target không chứa blank.
- [ ] Blank ID thống nhất giữa projection, CTCLoss và decoder.
- [ ] Logits có shape đúng và chuyển sang log-softmax.
- [ ] Input lengths là output lengths thực sau toàn bộ encoder.
- [ ] Target lengths khớp số nhãn của từng utterance.
- [ ] Đã kiểm tra \(T_{\min}=U+R(Y)\) cho từng mẫu.
- [ ] Padding được mask đúng trong encoder và bỏ khỏi CTC bằng input lengths.
- [ ] Collate function nối target đúng thứ tự batch.
- [ ] `zero_infinity` chỉ là guard; số mẫu không khả thi được log.
- [ ] Greedy decoder gộp lặp trước khi xóa blank.
- [ ] Beam search/LM được tune bằng validation.
- [ ] WER/CER normalization và tiếng Việt tokenization được công bố.
- [ ] Dataset split theo speaker/session/source/time phù hợp mục tiêu.
- [ ] Đã phân tích substitution, deletion, insertion và nhóm domain.
- [ ] Đã đo latency/RTF và tài nguyên nếu có yêu cầu triển khai.
- [ ] Lưu checkpoint, tokenizer, frontend, blank ID và decoder config để tái lập.

**Kết luận:** CTC học từ cặp audio–transcript mà không cần frame alignment bằng cách cộng xác suất của mọi path có thể collapse thành target. Blank và quy tắc gộp nhãn lặp là nền tảng để hiểu loss; forward–backward giúp tính tổng xác suất hiệu quả. Khi triển khai, điều kiện \(T_{\min}=U+R(Y)\), output lengths sau subsampling, blank mapping và tensor shapes cần được kiểm tra chặt chẽ. Greedy decoding nhanh, prefix beam search có thể cải thiện transcript-level score và language model bổ sung ngữ cảnh nhưng cần tune để không lấn át acoustic evidence. Đánh giá đáng tin cậy phải dùng WER/CER với normalization rõ ràng, split chống leakage và phân tích lỗi theo speaker, noise, accent và domain.

