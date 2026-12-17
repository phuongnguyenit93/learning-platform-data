# Mục tiêu masked language modeling và autoregressive language modeling

Mô hình ngôn ngữ học cách biểu diễn và dự đoán chuỗi token. Hai mục tiêu huấn luyện phổ biến là **masked language modeling (MLM)** và **autoregressive language modeling (AR LM)**. Cả hai đều tối ưu dự đoán token, nhưng khác nhau ở cách tạo ngữ cảnh đầu vào, vị trí được tính loss và thông tin mà mô hình được phép sử dụng.

- **MLM:** che hoặc làm hỏng một số token trong chuỗi rồi dự đoán lại token gốc từ ngữ cảnh còn lại. Với encoder hai chiều điển hình, token được dự đoán có thể sử dụng cả ngữ cảnh bên trái và bên phải.
- **AR LM:** phân rã xác suất chuỗi thành tích các xác suất token tiếp theo có điều kiện trên prefix trước đó. Mô hình chỉ dùng token đã có khi dự đoán bước kế tiếp.

MLM thường phù hợp để học biểu diễn ngôn ngữ có ngữ cảnh hai chiều, trong khi AR LM tạo ra một quy tắc sinh chuỗi tự nhiên theo thứ tự trái sang phải. Tuy vậy, không nên biến khác biệt này thành kết luận rằng một mục tiêu luôn tốt hơn mục tiêu còn lại. Việc lựa chọn phụ thuộc nhiệm vụ, cách đánh giá, dữ liệu và yêu cầu triển khai.

Bài học thuộc chương **Mô hình ngôn ngữ** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào hai objective nền tảng của mô hình ngôn ngữ và hệ quả của chúng đối với huấn luyện, suy luận, sinh văn bản và đánh giá.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết mục tiêu xác suất và hàm loss của MLM và AR LM.
2. Giải thích cách chọn vị trí mask, corruption và target trong MLM.
3. Giải thích causal factorization, target shifting và causal attention trong AR LM.
4. Phân biệt ngữ cảnh hai chiều của MLM với prefix context của AR LM.
5. Nhận diện kiến trúc thường gắn với từng objective và các biến thể lai.
6. Hiểu teacher forcing, autoregressive decoding và exposure bias.
7. Chọn metric đánh giá phù hợp, đặc biệt phân biệt perplexity AR với pseudo-perplexity MLM.
8. Viết ví dụ PyTorch minh họa cách tạo labels và tính loss cho hai mục tiêu.
9. Thiết kế so sánh thực nghiệm công bằng và tránh data leakage.

## 1. Mô hình ngôn ngữ và bài toán dự đoán token

Văn bản thường được chuyển thành chuỗi token bằng tokenizer:

\[
\mathbf x=(x_1,x_2,\ldots,x_T),
\]

trong đó \(x_t\) là token ID ở vị trí \(t\), còn \(T\) là chiều dài chuỗi sau tokenization.

Mô hình nhận token IDs, tạo logits trên vocabulary tại một hoặc nhiều vị trí:

\[
\mathbf z_t\in\mathbb R^{|\mathcal V|},
\]

với \(\mathcal V\) là vocabulary. Softmax biến logits thành phân phối:

\[
p_\theta(x_t=v\mid \text{context})
=
\frac{\exp(z_{t,v})}
{\sum_{u\in\mathcal V}\exp(z_{t,u})}.
\]

Cross-entropy tại vị trí có target \(x_t\):

\[
\ell_t
=
-\log p_\theta(x_t\mid\text{context}).
\]

Điểm khác nhau giữa MLM và AR LM nằm ở **context** nào được phép dùng, **vị trí nào có target loss**, và **cách các vị trí target được tổ chức**.

### 1.1. Ví dụ ngắn

Câu gốc:

~~~text
Mô hình học biểu diễn từ dữ liệu.
~~~

MLM có thể tạo input:

~~~text
Mô hình [MASK] biểu diễn từ dữ liệu.
~~~

và target ở vị trí bị che là:

~~~text
học
~~~

AR LM tạo các cặp prefix-target:

~~~text
Prefix:  Mô hình
Target:  học

Prefix:  Mô hình học
Target:  biểu diễn

Prefix:  Mô hình học biểu diễn
Target:  từ
~~~

Trong MLM, token cần dự đoán có thể nhìn thấy từ ngữ cảnh sau nó. Trong AR LM trái sang phải, token tại vị trí \(t\) chỉ được dự đoán từ các token trước đó.

## 2. Masked language modeling (MLM)

MLM tạo một phiên bản bị làm hỏng (corrupted input) từ chuỗi ban đầu. Mô hình dự đoán lại các token gốc tại những vị trí được chọn.

Gọi \(M\subseteq\{1,\ldots,T\}\) là tập vị trí được chọn để dự đoán. Input sau corruption là \(\tilde{\mathbf x}\). Objective:

\[
\boxed{
L_{\mathrm{MLM}}(\theta)
=
-\sum_{t\in M}
\log p_\theta(x_t\mid\tilde{\mathbf x}).
}
\]

Mô hình nhận chuỗi đã bị thay đổi và chỉ tính loss tại các vị trí thuộc \(M\). Các token không được chọn vẫn cung cấp ngữ cảnh, nhưng không trực tiếp là target trong bước MLM đó.

### 2.1. Vì sao gọi là masked?

Trong cấu hình BERT kinh điển, khoảng 15% vị trí token được chọn làm prediction targets. Với các vị trí đã chọn, cách thay thế thường theo recipe:

- 80% thay bằng token đặc biệt [MASK].
- 10% thay bằng một token ngẫu nhiên trong vocabulary.
- 10% giữ nguyên token gốc.

Tỷ lệ này là một recipe cụ thể thường được nhắc đến, không phải định nghĩa bắt buộc của mọi MLM. Các phương pháp khác có thể dùng dynamic masking, span corruption, whole-word masking hoặc cách làm hỏng dữ liệu khác.

Mục tiêu của việc không thay tất cả target bằng [MASK] là giảm sự phụ thuộc quá mức vào token đặc biệt vốn không xuất hiện theo cùng cách ở dữ liệu downstream hoặc inference.

### 2.2. Ví dụ 80/10/10

Giả sử một batch có 100 vị trí được chọn làm MLM targets. Theo recipe 80/10/10 kỳ vọng:

| Cách xử lý | Tỷ lệ | Số vị trí kỳ vọng |
|---|---:|---:|
| Thay bằng [MASK] | 80% | 80 |
| Thay bằng token ngẫu nhiên | 10% | 10 |
| Giữ nguyên token | 10% | 10 |

Đây là tỷ lệ kỳ vọng trên nhiều vị trí; với batch nhỏ, số lượng thực tế có thể không đúng chính xác 80/10/10 do lấy mẫu ngẫu nhiên.

Dù một target được thay bằng token ngẫu nhiên hoặc giữ nguyên, label vẫn là token gốc. Mô hình phải dự đoán token ban đầu tại vị trí đã chọn.

### 2.3. Tập target và nhãn bỏ qua

Trong thực tế, tensor labels có cùng shape với input IDs. Vị trí không được chọn thường nhận ignore index (ví dụ -100) để cross-entropy bỏ qua:

~~~python
labels = input_ids.clone()
labels[~selected_positions] = -100

# Chỉ vị trí được chọn làm target mới đóng góp loss.
loss = torch.nn.functional.cross_entropy(
    logits.reshape(-1, logits.size(-1)),
    labels.reshape(-1),
    ignore_index=-100,
)
~~~

Không nên đặt label bằng PAD cho mọi vị trí không chọn nếu PAD là một lớp hợp lệ trong vocabulary và loss không được mask. Cần dùng ignore index phù hợp với framework/loss.

### 2.4. Dynamic masking và static masking

- **Static masking:** tạo các vị trí mask một lần rồi tái sử dụng ở các epoch hoặc lần đọc dữ liệu.
- **Dynamic masking:** lấy vị trí mask mới khi tạo sample/batch, nên cùng một câu có thể xuất hiện với các corruption pattern khác nhau.

Dynamic masking tăng độ đa dạng của prediction targets mà không cần lưu nhiều bản sao bị che của toàn bộ corpus. Static masking có thể đơn giản và tái lập hơn nếu cần cố định corruption.

Masking phải được thực hiện sau khi tokenization theo đúng đơn vị mục tiêu. Nếu muốn mask whole word, cần biết nhóm subword thuộc cùng một từ; chọn ngẫu nhiên từng subword có thể tạo corruption khác với mục tiêu ban đầu.

### 2.5. Whole-word masking và span corruption

**Whole-word masking** chọn toàn bộ các subword của một từ thay vì một subword riêng lẻ. Điều này hữu ích khi tokenizer tách từ thành nhiều mảnh.

**Span corruption** che một đoạn liên tục thay vì các vị trí độc lập. Một số encoder-decoder dùng sentinel tokens để đánh dấu vị trí đoạn bị loại và học khôi phục nội dung. T5-style span corruption là ví dụ của denoising objective có liên hệ với MLM nhưng không đồng nhất với recipe BERT 80/10/10.

Vì vậy, “MLM” có thể chỉ một họ mục tiêu denoising token; khi so sánh mô hình, cần ghi rõ corruption strategy và tỷ lệ token bị hỏng.

### 2.6. Ngữ cảnh hai chiều

Trong encoder MLM kiểu BERT, self-attention thường không dùng causal mask. Token ở vị trí \(t\) có thể attention đến token trước và sau, miễn các key không bị padding.

Điều này giúp mô hình tạo biểu diễn theo ngữ cảnh đầy đủ của câu. Ví dụ từ đa nghĩa có thể được hiểu nhờ từ xuất hiện ở bên phải.

Nhưng context hai chiều cũng có nghĩa MLM không trực tiếp định nghĩa một phân phối sinh trái-sang-phải chuẩn:

\[
p(x_t\mid x_{<t})
\]

cho mọi token theo thứ tự. Nó học các conditional distributions tại vị trí bị chọn dựa trên corrupted sequence.

## 3. Autoregressive language modeling (AR LM)

AR LM phân rã xác suất chuỗi theo quy tắc dây chuyền:

\[
\boxed{
p_\theta(\mathbf x)
=
\prod_{t=1}^{T}
p_\theta(x_t\mid x_{<t}),
}
\]

với \(x_{<t}=(x_1,\ldots,x_{t-1})\). Log-likelihood:

\[
\log p_\theta(\mathbf x)
=
\sum_{t=1}^{T}
\log p_\theta(x_t\mid x_{<t}).
\]

Negative log-likelihood objective:

\[
\boxed{
L_{\mathrm{AR}}(\theta)
=
-\sum_{t=1}^{T}
\log p_\theta(x_t\mid x_{<t}).
}
\]

Trong decoder Transformer, causal attention mask bảo đảm vị trí \(t\) không nhìn token ở các vị trí lớn hơn \(t\). Khi huấn luyện next-token prediction, input được shift so với labels để logits tại vị trí \(t\) dự đoán token kế tiếp.

### 3.1. Ví dụ next-token prediction

Chuỗi:

~~~text
Học sâu cần dữ liệu.
~~~

Một mô hình AR học các điều kiện:

\[
p(\text{Học}),
\]

\[
p(\text{sâu}\mid\text{Học}),
\]

\[
p(\text{cần}\mid\text{Học sâu}),
\]

\[
p(\text{dữ liệu}\mid\text{Học sâu cần}),
\]

và xác suất token kết thúc nếu sequence có EOS.

Ở inference, mô hình nhận prefix đã có, dự đoán phân phối token tiếp theo, chọn hoặc lấy mẫu một token rồi nối token đó vào prefix để lặp lại.

### 3.2. Target shifting

Giả sử chuỗi có BOS và EOS:

~~~text
Input:  [BOS, Tôi, thích, học]
Label:  [Tôi, thích, học, EOS]
~~~

Logits ở vị trí BOS dự đoán Tôi; logits ở vị trí Tôi dự đoán thích, v.v. Cần căn đúng target với output. Nếu input và label trùng cùng vị trí mà causal mask chỉ chặn tương lai, mô hình có thể nhìn thấy chính token target và học cách copy.

Một ví dụ tạo shift:

~~~python
# token_ids: [B, T], có BOS/EOS theo quy ước dữ liệu
decoder_input_ids = token_ids[:, :-1]
labels = token_ids[:, 1:]

logits = model(decoder_input_ids)
loss = torch.nn.functional.cross_entropy(
    logits.reshape(-1, logits.size(-1)),
    labels.reshape(-1),
    ignore_index=pad_id,
)
~~~

Trong ví dụ này, output tại vị trí \(t\) dự đoán token ở vị trí \(t+1\) của chuỗi gốc. Một số pipeline tạo input/labels theo cách tương đương nhưng đặt BOS/EOS hoặc padding khác; cần kiểm tra alignment bằng một chuỗi ngắn cụ thể.

### 3.3. Teacher forcing

Trong huấn luyện AR LM, teacher forcing cung cấp prefix đúng từ dữ liệu cho mỗi vị trí. Ví dụ khi dự đoán token thứ 4, input context là các token thật ở vị trí 1–3, không phải các token mô hình vừa tự sinh trong training pass.

Cách này cho phép tính song song logits cho toàn chuỗi nhờ causal mask, thay vì phải sinh tuần tự từng token trong lúc train. Causal mask đảm bảo mỗi vị trí chỉ nhìn prefix đúng của nó.

Teacher forcing là hợp lệ với next-token objective. Nó không phải leakage nếu input/label được shift đúng và causal mask được áp dụng chính xác.

### 3.4. Sinh chuỗi ở inference

Một quy trình sinh autoregressive:

1. Khởi tạo prefix, ví dụ BOS hoặc prompt.
2. Chạy mô hình trên prefix.
3. Lấy logits ở vị trí cuối hợp lệ.
4. Chuyển thành phân phối xác suất.
5. Chọn token theo greedy, sampling hoặc beam search.
6. Nối token mới vào prefix/cache.
7. Lặp cho đến EOS hoặc giới hạn độ dài.

Khác với training teacher forcing, inference không biết token đúng tiếp theo. Nó phải dùng token do chính mô hình sinh ra.
## 4. So sánh factorization và ngữ cảnh

| Đặc điểm | Masked language modeling | Autoregressive language modeling |
|---|---|---|
| Mục tiêu | Khôi phục token bị che/hỏng | Dự đoán token tiếp theo |
| Factorization | Conditional theo các vị trí được chọn và corrupted context | \(p(x)=\prod_t p(x_t\mid x_{<t})\) |
| Ngữ cảnh điển hình | Hai chiều trong encoder MLM | Prefix trái-sang-phải |
| Vị trí tính loss | Chủ yếu vị trí được chọn | Các token target hợp lệ theo thứ tự |
| Attention mask | Padding mask; thường không causal | Padding mask và causal mask |
| Kiến trúc thường gặp | Encoder-only | Decoder-only; cũng có thể là decoder trong encoder-decoder |
| Inference tự nhiên | Encoding/representation | Sinh token tuần tự |
| Sinh văn bản | Không trực tiếp là left-to-right factorization chuẩn | Trực tiếp theo next-token distribution |
| Target corruption | Mask/random/unchanged hoặc span corruption | Không cần corrupt token; shift input/target |
| Ví dụ tiêu biểu | BERT-style MLM | GPT-style next-token LM |

Bảng mô tả các cấu hình điển hình, không phải quy tắc rằng mỗi kiến trúc chỉ có thể dùng một objective. Encoder-decoder như T5 có thể dùng span corruption để khôi phục text bằng decoder autoregressive. Một decoder AR có thể được fine-tune cho nhiều task ngoài sinh văn bản.

### 4.1. Conditional khác nhau

MLM ước lượng dạng:

\[
p_\theta(x_t\mid \tilde{\mathbf x})
\quad\text{với }t\in M.
\]

Trong khi AR LM ước lượng:

\[
p_\theta(x_t\mid x_1,\ldots,x_{t-1}).
\]

Vì điều kiện khác nhau, loss không phải cùng một thước đo chỉ thay đổi cách mask. MLM có thể dùng token tương lai để dự đoán token bị che; AR LM không được dùng các token đó.

### 4.2. Một câu hỏi, hai mục tiêu

Với câu:

~~~text
Hôm nay thời tiết rất đẹp.
~~~

MLM có thể che “đẹp” và sử dụng “Hôm nay thời tiết rất” cùng các token ở hai phía (nếu có) để dự đoán từ bị che.

AR LM khi dự đoán “đẹp” chỉ dùng prefix “Hôm nay thời tiết rất”. Token sau vị trí này không được cung cấp.

Do đó, MLM có thể hữu ích cho biểu diễn ngữ nghĩa của toàn câu; AR LM trực tiếp học cách tiếp tục chuỗi từ prefix.

## 5. Kiến trúc thường gắn với từng objective

### 5.1. Encoder-only MLM

Một encoder Transformer thường gồm:

- Token embeddings.
- Positional embeddings/encoding.
- Nhiều encoder blocks với bidirectional self-attention.
- Feed-forward layers và residual/normalization.
- MLM prediction head trên hidden state ở các vị trí target.

Mỗi token representation có thể kết hợp ngữ cảnh trước và sau. Sau pretraining, encoder có thể được dùng cho classification, token classification, retrieval hoặc fine-tuning downstream.

BERT là ví dụ kinh điển của encoder được pretrain bằng MLM kết hợp các objective phụ trong cấu hình gốc. Không nên mặc định mọi encoder-only model đều được huấn luyện bằng đúng recipe MLM của BERT.

### 5.2. Decoder-only AR LM

Decoder Transformer thường gồm:

- Token embeddings.
- Positional embeddings/encoding hoặc positional mechanism khác.
- Causal self-attention.
- Feed-forward layers và residual/normalization.
- Language modeling head dự đoán vocabulary ở mỗi vị trí.

Causal mask làm cho mô hình có thể xử lý song song các vị trí trong training nhưng vẫn giữ điều kiện prefix. Khi inference, có thể cache key/value của các token trước để tránh tính lại toàn bộ attention cho mỗi token mới.

GPT-style language models là ví dụ phổ biến của decoder-only AR objective.

### 5.3. Encoder-decoder và denoising

Một encoder-decoder có thể dùng encoder để đọc input bị corruption, rồi decoder autoregressive để tạo target khôi phục. Ví dụ, span corruption thay một số đoạn bằng sentinel tokens; decoder sinh các span bị thiếu theo thứ tự.

Đây là objective kết hợp hai ý tưởng:

- Corrupt input để tạo bài toán denoising.
- Autoregressive decoder để sinh phần cần khôi phục.

Vì thế, phân biệt objective theo cách tạo target và factorization hữu ích hơn chỉ nhìn tên kiến trúc.

## 6. Hàm loss và cách tính trung bình

### 6.1. MLM loss

Với batch \(B\), sequence length \(T\), mask chọn \(M_b\) cho từng sample:

\[
L_{\mathrm{MLM}}
=
-\frac{1}{\sum_b|M_b|}
\sum_{b=1}^{B}
\sum_{t\in M_b}
\log p_\theta(x_{b,t}\mid\tilde{\mathbf x}_b).
\]

Mẫu số thường là số target token được chọn hợp lệ. Nếu mỗi sample có số mask khác nhau, cách chuẩn hóa theo tổng token và cách lấy mean theo sample có thể tạo weighting khác nhau; phải nêu rõ khi so sánh.

### 6.2. AR loss

Với tập vị trí target hợp lệ \(V_b\), ví dụ bỏ BOS và PAD:

\[
L_{\mathrm{AR}}
=
-\frac{1}{\sum_b|V_b|}
\sum_{b=1}^{B}
\sum_{t\in V_b}
\log p_\theta(x_{b,t}\mid x_{b,<t}).
\]

Mọi token mục tiêu hợp lệ thường đóng góp vào loss. EOS có thể là target để mô hình học kết thúc sequence; PAD không nên đóng góp.

### 6.3. Token weighting và batch reduction

Khi sequence có độ dài khác nhau, nếu lấy mean loss theo từng sample rồi trung bình batch, mỗi sequence có thể có trọng số ngang nhau dù số token khác nhau. Nếu cộng loss toàn bộ token rồi chia số token hợp lệ, sequence dài đóng góp nhiều hơn theo số token.

Hai lựa chọn trả lời hai mục tiêu tối ưu khác nhau. Cần giữ reduction nhất quán khi so sánh mô hình và báo rõ cách tính.

### 6.4. MLM prediction rate

Nếu chỉ mask tỷ lệ \(r\) token, mỗi batch chỉ tính loss trên khoảng \(r\) số token. AR LM thường tính loss trên phần lớn token target hợp lệ. Do đó, cùng số sequence/tokens đọc qua không có nghĩa số prediction targets hoặc compute cho head/loss hoàn toàn giống nhau.

Khi so sánh pretraining budget, cần báo số input tokens, số target tokens, số optimizer steps, batch size, sequence length và FLOPs/compute nếu có.

## 7. Đánh giá MLM và AR LM

Không phải metric nào dùng cho AR LM cũng áp dụng trực tiếp cho MLM.

### 7.1. Perplexity của autoregressive LM

Với chuỗi có \(N\) token mục tiêu:

\[
\boxed{
\operatorname{PPL}
=
\exp\left(
-\frac{1}{N}
\sum_{t=1}^{N}
\log p_\theta(x_t\mid x_{<t})
\right).
}
\]

PPL là hàm mũ của negative log-likelihood trung bình trên token. Với cùng tokenizer, dataset, cách tính EOS/PAD và protocol, PPL thấp hơn thường biểu thị mô hình gán xác suất cao hơn cho chuỗi test theo factorization AR.

PPL phụ thuộc tokenizer/vocabulary và cách xử lý dữ liệu. Không nên so PPL giữa hai tokenizer khác nhau như thể cùng đơn vị nếu không có protocol quy đổi phù hợp.

### 7.2. Vì sao MLM không có PPL AR trực tiếp?

MLM không trực tiếp ước lượng các conditional probabilities:

\[
p(x_t\mid x_{<t})
\]

theo factorization trái-sang-phải. Nó dự đoán token bị che dựa trên corrupted sequence, có thể bao gồm ngữ cảnh bên phải.

Vì vậy, lấy cross-entropy MLM trên masked positions rồi exponentiate không tạo ra perplexity AR chuẩn. Giá trị đó là loss theo corruption objective đã chọn, phụ thuộc tỷ lệ mask và chiến lược corruption.

### 7.3. Pseudo-perplexity

Có thể ước lượng một thước đo kiểu pseudo-likelihood bằng cách lần lượt che từng token và tính xác suất token gốc khi các token còn lại được giữ làm context:

\[
\operatorname{PLL}(\mathbf x)
=
\sum_{t=1}^{T}
\log p_\theta(x_t\mid\mathbf x_{\setminus t}).
\]

Một dạng pseudo-perplexity:

\[
\operatorname{PPPL}
=
\exp\left(
-\frac{1}{T}\operatorname{PLL}(\mathbf x)
\right).
\]

Đây không phải likelihood chuỗi AR chuẩn. Nó yêu cầu nhiều lần forward (thường một lần cho mỗi vị trí hoặc batch các phiên bản mask), và phụ thuộc cách xây dựng input/mask. Cần gọi đúng tên pseudo-perplexity/pseudo-likelihood, không ghi nhãn đơn giản là AR perplexity.

### 7.4. Đánh giá downstream

MLM encoder thường được đánh giá qua:

- Sequence classification.
- Token classification/NER.
- Extractive question answering.
- Semantic similarity hoặc retrieval.
- Fine-tuning trên các task có nhãn.

AR LM thường được đánh giá qua:

- Next-token NLL/PPL.
- Sinh văn bản và continuation.
- Instruction following hoặc task generation.
- Code/math reasoning theo benchmark phù hợp.
- Calibration/accuracy theo vị trí hoặc độ dài context.

Cả hai có thể được fine-tune cho task downstream; lựa chọn metric phải theo mục tiêu cuối, không chỉ theo pretraining loss.

## 8. Teacher forcing, generation và exposure bias

AR LM huấn luyện trên prefix thật nhưng inference phải tiếp tục từ token do chính mô hình sinh. Nếu mô hình sinh một token sai, các bước sau nhận prefix đã có lỗi. Đây là một nguồn của **exposure bias**: phân phối prefix ở inference khác phân phối prefix chuẩn trong teacher-forced training.

MLM encoder không có cùng quy trình sinh trái-sang-phải chuẩn. Có thể dùng iterative masking hoặc phương pháp sinh không tự hồi quy, nhưng chúng là decoding strategies riêng và không biến objective MLM thành AR factorization.

### 8.1. Greedy decoding

Chọn token có xác suất cao nhất ở mỗi bước:

\[
x_t=\arg\max_{v\in\mathcal V}
p_\theta(v\mid x_{<t}).
\]

Greedy đơn giản và nhanh nhưng có thể tạo câu lặp hoặc chọn một quyết định cục bộ làm giảm chất lượng toàn chuỗi.

### 8.2. Sampling và temperature

Sampling lấy token theo phân phối đã điều chỉnh. Với temperature \(\tau\):

\[
p_\tau(v)
=
\operatorname{softmax}\left(\frac{z_v}{\tau}\right).
\]

- \(\tau<1\): phân phối sắc hơn, ưu tiên token có score cao.
- \(\tau>1\): phân phối phẳng hơn, tăng đa dạng.
- \(\tau=1\): phân phối softmax gốc.

Top-k hoặc nucleus/top-p sampling có thể giới hạn tập token trước khi lấy mẫu. Đây là lựa chọn decoding, không thay đổi objective pretraining.

### 8.3. Beam search

Beam search giữ một số prefix có tổng log probability cao, mở rộng và xếp hạng chúng qua từng bước. Nó thường hữu ích trong một số tác vụ có đầu ra tương đối xác định như dịch máy, nhưng không mặc định tạo văn bản tự nhiên tốt hơn sampling.

Khi so sánh chất lượng generation, cần cố định decoding parameters và giới hạn token; nếu thay đổi temperature/top-p giữa các mô hình, kết quả không còn chỉ phản ánh khác biệt objective/model.
## 9. Code PyTorch: tạo MLM inputs và labels

Ví dụ sau minh họa cách chọn vị trí MLM, thay thế theo recipe 80/10/10 và đặt ignore index ở vị trí không được chọn. Mã giả định PAD và special tokens được cung cấp qua mask tương ứng.

~~~python
import torch

def make_mlm_batch(
    input_ids,
    special_tokens_mask,
    pad_id,
    mask_id,
    vocab_size,
    probability=0.15,
):
    labels = input_ids.clone()

    # Không chọn PAD hoặc các special tokens làm target.
    eligible = ~special_tokens_mask.bool()
    eligible &= input_ids.ne(pad_id)

    selected = (
        torch.rand(input_ids.shape, device=input_ids.device)
        < probability
    ) & eligible

    labels[~selected] = -100
    corrupted = input_ids.clone()

    # Trong các vị trí được chọn: 80% thay [MASK].
    replace_with_mask = (
        torch.rand(input_ids.shape, device=input_ids.device) < 0.8
    ) & selected
    corrupted[replace_with_mask] = mask_id

    # Trong phần còn lại: 10% thay token ngẫu nhiên,
    # 10% giữ nguyên token gốc.
    remaining = selected & ~replace_with_mask
    replace_with_random = (
        torch.rand(input_ids.shape, device=input_ids.device) < 0.5
    ) & remaining

    random_tokens = torch.randint(
        low=0,
        high=vocab_size,
        size=input_ids.shape,
        device=input_ids.device,
    )
    corrupted[replace_with_random] = random_tokens[replace_with_random]

    return corrupted, labels, selected
~~~

Mã trên mô tả tỷ lệ 80% mask, 10% random và 10% unchanged theo kỳ vọng. Để triển khai production, cần bảo đảm random token không vô tình sinh PAD hoặc special token nếu recipe yêu cầu loại trừ chúng; có thể lấy mẫu từ danh sách token hợp lệ thay vì toàn vocabulary.

Tính loss:

~~~python
import torch.nn.functional as F

corrupted_ids, mlm_labels, selected = make_mlm_batch(
    input_ids,
    special_tokens_mask,
    pad_id=pad_id,
    mask_id=mask_id,
    vocab_size=vocab_size,
)

logits = mlm_model(corrupted_ids)
mlm_loss = F.cross_entropy(
    logits.reshape(-1, logits.size(-1)),
    mlm_labels.reshape(-1),
    ignore_index=-100,
)
~~~

Trong ví dụ, model trả logits ở mọi vị trí; loss chỉ tính nơi labels khác -100. Một số model có MLM head riêng và có thể yêu cầu attention mask hoặc token type IDs; cần theo đúng interface kiến trúc.

## 10. Code PyTorch: causal LM và target shifting

~~~python
import torch.nn.functional as F

# token_ids: [B, T], các sequence đã padding cùng chiều dài.
# Ví dụ token_ids chứa BOS, nội dung và EOS.
decoder_input_ids = token_ids[:, :-1]
labels = token_ids[:, 1:]

# attention_mask/key_padding_mask được tạo theo decoder_input_ids.
# Model áp dụng causal attention bên trong.
logits = causal_lm(
    decoder_input_ids,
    attention_mask=decoder_input_ids.ne(pad_id),
)

loss = F.cross_entropy(
    logits.reshape(-1, logits.size(-1)),
    labels.reshape(-1),
    ignore_index=pad_id,
)
~~~

Ở nhiều thư viện, tham số attention_mask dùng 1/True cho token hợp lệ, nhưng một số API nhận key padding mask với True nghĩa bị chặn. Không được suy ra polarity từ tên; cần kiểm tra đúng interface.

Với kiến trúc tự viết, có thể tạo causal mask tam giác trên và kết hợp key padding mask. Nếu dùng API đã tự áp causal mask nội bộ, không tạo thêm một mask trái quy ước.

### 10.1. Kiểm tra alignment bằng ví dụ nhỏ

~~~python
tokens = ["<BOS>", "Mô", "hình", "<EOS>"]

decoder_input = tokens[:-1]
target = tokens[1:]

print("input:", decoder_input)
print("target:", target)
~~~

Kết quả:

~~~text
input:  [<BOS>, Mô, hình]
target: [Mô, hình, <EOS>]
~~~

Nếu vị trí đầu ra đầu tiên dự đoán BOS thay vì token đầu tiên sau BOS, hoặc output cuối không dự đoán EOS khi task cần học kết thúc, hãy kiểm tra shift và masking.

## 11. Các lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách kiểm tra/sửa |
|---|---|---|
| Tính MLM loss trên mọi token | Mục tiêu không còn là masked prediction như thiết kế | Dùng labels với ignore index ở vị trí không chọn. |
| Chọn PAD làm MLM target | Mô hình học dự đoán padding thay vì nội dung | Loại PAD/special tokens khỏi eligible positions. |
| Thay token bằng [MASK] nhưng label cũng thành [MASK] | Mất target gốc | Giữ labels là token ban đầu. |
| Dùng MLM encoder mà áp causal mask ngoài ý muốn | Mất ngữ cảnh hai chiều | Kiểm tra attention mask của encoder. |
| AR input và labels không shift | Mô hình có thể nhìn target cùng vị trí | Kiểm tra BOS/input/target bằng chuỗi ngắn. |
| Quên causal mask | AR model có thể nhìn token tương lai khi train | Kiểm tra mask và future perturbation. |
| Đảo polarity boolean mask | Chặn quá khứ thay vì tương lai hoặc ngược lại | Viết allowed/blocked matrix và test API. |
| Tính loss trên PAD ở AR LM | PAD ảnh hưởng objective và PPL | Dùng ignore index/mask token hợp lệ. |
| Tính PPL AR từ MLM masked loss | So sánh sai đại lượng | Dùng AR NLL/PPL hoặc ghi rõ pseudo-perplexity. |
| Chỉ báo tỷ lệ mask mà không nêu corruption strategy | Khó tái lập MLM | Ghi dynamic/static, token/span, 80/10/10 và special-token policy. |
| Dùng tokenizer khác khi so PPL | Token count và độ khó dự đoán khác | Giữ tokenizer hoặc dùng protocol đánh giá phù hợp. |
| Chọn decoding khác nhau giữa các mô hình | Chất lượng generation không so sánh trực tiếp | Cố định decoding settings và budget. |
| Random split các đoạn chồng lấn | Train/test có thể gần trùng dữ liệu | Split theo document/user/time theo mục tiêu generalization. |

## 12. Thiết kế thí nghiệm so sánh MLM và AR LM

Một so sánh có ý nghĩa cần xác định rõ câu hỏi. Ví dụ: “Objective nào học biểu diễn tốt hơn cho phân loại văn bản trong ngân sách pretraining cố định?” khác với “Objective nào sinh continuation tốt hơn?”

### 12.1. Xác định task và metric trước

- Nếu mục tiêu là classification: dùng accuracy, macro-F1, calibration và metric theo lớp.
- Nếu mục tiêu là token tagging: token/span F1 và metric theo thực thể.
- Nếu mục tiêu là generation: NLL/PPL cho AR, cùng các metric/task-specific human or automatic evaluation cho output.
- Nếu mục tiêu là retrieval: Recall@k, MRR, nDCG.
- Nếu mục tiêu là comprehension: exact match/F1 hoặc benchmark task phù hợp.

Không ép MLM và AR dùng cùng một metric nếu objective không định nghĩa cùng xác suất.

### 12.2. Kiểm soát dữ liệu và compute

Cần ghi:

- Corpus version, language/domain và deduplication.
- Train/validation/test split theo document hoặc thực thể phù hợp.
- Tokenizer/vocabulary và special tokens.
- Số input tokens đã xử lý.
- Số prediction targets và số optimizer updates.
- Model size, hidden size, depth và parameter count.
- Batch size, sequence length và optimizer/scheduler.
- Pretraining steps, hardware, precision và FLOPs/compute.
- Corruption rate/policy của MLM.
- Causal masking, target shift và context length của AR.
- Downstream fine-tuning protocol và tuning budget.

Cùng số input tokens không đồng nghĩa cùng số target positions hoặc cùng FLOPs. MLM chỉ tính loss trên subset vị trí; AR LM thường tính trên hầu hết token target hợp lệ. Cần báo cả compute và số target token để giải thích trade-off.

### 12.3. Tránh leakage

- Deduplicate trước khi split để near-duplicate không xuất hiện ở nhiều tập.
- Fit tokenizer hoặc mọi thống kê học được theo protocol đã định; không dùng test labels để chọn.
- Với dữ liệu thời gian, split theo thời gian nếu mục tiêu là dự báo tương lai.
- Không để target span gốc xuất hiện không bị corruption ở vị trí tương ứng trong MLM input nếu điều đó tạo đường copy ngoài thiết kế.
- Với AR LM, bảo đảm future tokens không lọt vào input qua shift, attention mask hoặc preprocessing.
- Khóa test set và không dùng để chọn checkpoint/threshold liên tục.

### 12.4. Ablation cho MLM

Có thể thử:

- Masking rate thấp/vừa/cao.
- Static vs dynamic masking.
- Token-level vs whole-word vs span corruption.
- 80/10/10 vs chỉ [MASK] hoặc corruption policy khác.
- Số lượng training tokens/steps.
- Encoder depth và context length.

Thay đổi một yếu tố mỗi lần hoặc thiết kế factorial hợp lý để biết nguồn cải thiện.

### 12.5. Ablation cho AR LM

Có thể thử:

- Context length.
- Model size và depth.
- Tokenizer/vocabulary.
- Training tokens/steps.
- Learning rate/scheduler.
- Decoding strategy và generation length khi đánh giá.
- KV cache và serving configuration cho inference.

Cần tách chất lượng mô hình khỏi chất lượng decoding: cùng model có thể cho kết quả khác nhau với greedy, beam hoặc sampling.

## 13. Khi nào chọn MLM, khi nào chọn AR LM?

| Nhu cầu | Objective thường phù hợp để thử | Lý do |
|---|---|---|
| Biểu diễn toàn câu/văn bản cho classification | MLM encoder | Có thể dùng ngữ cảnh hai chiều. |
| Token representation cho tagging | MLM encoder hoặc objective phù hợp task | Biểu diễn token nhìn được ngữ cảnh xung quanh. |
| Sinh tiếp văn bản từ prompt | AR LM | Factorization trực tiếp theo next-token prediction. |
| Chat/generation theo prefix | AR LM | Sinh tuần tự và điều kiện trên lịch sử hội thoại. |
| Khôi phục đoạn văn bản bị hỏng | MLM/span denoising hoặc encoder-decoder denoising | Objective trực tiếp học khôi phục nội dung thiếu. |
| Retrieval/semantic matching | MLM encoder hoặc embedding model được huấn luyện riêng | Cần đánh giá embedding/contrastive objective, không chỉ dựa vào MLM loss. |
| Dịch máy/seq2seq | Encoder-decoder với autoregressive decoder hoặc objective khác | Source được encode; target được sinh tuần tự. |

Đây là gợi ý shortlist, không phải quy tắc cứng. AR LM cũng có thể được fine-tune cho classification; encoder MLM có thể được dùng trong pipeline generation chuyên biệt. Hãy chọn theo mục tiêu sản phẩm và benchmark đại diện.

## 14. Bài tập tự luyện

**Bài 1 — Factorization.** Viết phân rã xác suất AR cho chuỗi ba token \(x_1,x_2,x_3\). Giải thích vì sao MLM không trực tiếp tối ưu cùng factorization này.

**Bài 2 — MLM labels.** Input gốc là [Tôi, thích, học, AI]. Sau corruption thành [Tôi, [MASK], học, AI], label tensor nên chứa gì ở vị trí thứ hai và các vị trí còn lại? Giả sử ignore index là -100.

**Bài 3 — Recipe 80/10/10.** Có 200 vị trí được chọn làm MLM targets. Theo kỳ vọng, bao nhiêu vị trí bị thay [MASK], bao nhiêu bị thay token ngẫu nhiên, bao nhiêu giữ nguyên? Label của nhóm random replacement là token nào?

**Bài 4 — Causal shift.** Chuỗi token là [BOS, A, B, EOS]. Viết decoder input và labels cho next-token training. Logit tại vị trí A dự đoán token nào?

**Bài 5 — Attention context.** Trong encoder MLM bidirectional, token ở vị trí 3 có thể nhìn token ở vị trí 4 không? Trong causal AR decoder, điều này có được phép khi dự đoán vị trí 3 không? Giải thích.

**Bài 6 — PPL.** Vì sao không thể lấy masked-token cross-entropy của BERT rồi gọi exponentiate của nó là autoregressive perplexity? Pseudo-perplexity khác gì?

**Bài 7 — Exposure bias.** Giải thích vì sao training teacher forcing và inference autoregressive tạo phân phối prefix khác nhau. Nêu một tình huống lỗi đầu tiên làm ảnh hưởng các token sau.

**Bài 8 — Thiết kế so sánh.** Bạn muốn so sánh MLM encoder và AR decoder cho tác vụ phân loại văn bản và sinh continuation. Hãy xác định metric riêng cho mỗi task và các yếu tố dữ liệu/compute cần kiểm soát.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(p(x_1,x_2,x_3)=p(x_1)p(x_2\mid x_1)p(x_3\mid x_1,x_2)\). MLM dự đoán các vị trí bị che từ corrupted context có thể gồm token hai phía, không phải phân rã trái-sang-phải của toàn chuỗi.
2. Label ở vị trí mask là token gốc “thích”; các vị trí còn lại là -100. Nếu dùng token IDs, thay bằng ID của “thích”.
3. Kỳ vọng 160 [MASK], 20 random, 20 unchanged. Label của cả ba nhóm là token gốc tại vị trí đã chọn.
4. Input [BOS, A, B], labels [A, B, EOS]. Logit tại vị trí A dự đoán B.
5. Encoder MLM thường được phép nhìn token 4 nếu token đó hợp lệ và không phải padding. Causal AR ở vị trí 3 không được nhìn token 4 vì đó là tương lai.
6. MLM conditional dùng corrupted sequence và chỉ masked positions, không phải \(p(x_t\mid x_{<t})\). Pseudo-perplexity cộng log-prob từng token khi lần lượt mask token đó và dùng phần còn lại làm context; đây là pseudo-likelihood, không phải AR likelihood.
7. Teacher forcing dùng prefix đúng từ corpus; inference dùng token mô hình đã sinh. Nếu một token bị chọn sai, các bước sau điều kiện trên prefix đã sai nên lỗi có thể lan truyền.
8. Classification: accuracy/macro-F1/calibration trên cùng downstream split, fine-tuning và tuning budget. Generation: AR NLL/PPL cho AR model; đánh giá task-specific/human hoặc metric phù hợp cho output, không gán AR PPL trực tiếp cho MLM. Kiểm soát corpus, deduplication, split, tokenizer, model size, input tokens, target tokens, compute, steps, context length và protocol.

</details>

## Ghi nhớ khi áp dụng

- **MLM** làm hỏng một phần input và dự đoán token gốc ở các vị trí được chọn; encoder MLM điển hình dùng ngữ cảnh hai chiều.
- **AR LM** phân rã xác suất chuỗi thành các conditional next-token theo prefix và dùng causal attention.
- Trong recipe BERT phổ biến, 15% vị trí được chọn; các vị trí đó được xử lý theo tỷ lệ 80% [MASK], 10% random token, 10% unchanged. Đây là recipe cụ thể, không phải định nghĩa bắt buộc của mọi MLM.
- **MLM labels** giữ token gốc ở vị trí target và ignore các vị trí khác; **AR labels** được shift so với decoder input và bỏ PAD khỏi loss.
- Teacher forcing là cách huấn luyện next-token chuẩn khi shift/mask đúng; exposure bias xuất hiện vì inference dùng prefix do mô hình tự sinh.
- **AR perplexity** dựa trên autoregressive likelihood. MLM masked loss hoặc pseudo-perplexity không phải cùng đại lượng.
- Encoder MLM thường phù hợp để học biểu diễn hai chiều; AR LM trực tiếp hỗ trợ sinh chuỗi từ prompt. Cần đánh giá theo task cuối.
- So sánh công bằng phải ghi tokenizer, corpus/split, model size, input/target tokens, compute, corruption policy, context length và downstream protocol.
