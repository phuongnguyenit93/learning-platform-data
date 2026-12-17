# Kiến trúc encoder-only, decoder-only và encoder-decoder

Transformer là một họ kiến trúc dùng attention để trao đổi thông tin giữa các vị trí trong chuỗi hoặc tập token. Tuy cùng dựa trên self-attention, các Transformer phổ biến được tổ chức theo ba kiểu: **encoder-only**, **decoder-only** và **encoder-decoder**. Ba kiểu này khác nhau ở hướng thông tin được phép đi qua attention, mục tiêu huấn luyện và cách tạo đầu ra.

Encoder-only thường xây dựng biểu diễn ngữ cảnh cho toàn bộ đầu vào; decoder-only dự đoán token tiếp theo theo thứ tự nhân quả; encoder-decoder mã hóa một chuỗi nguồn rồi sinh chuỗi đích có điều kiện trên biểu diễn nguồn. Chọn đúng kiểu kiến trúc giúp mô hình khớp với bài toán: hiểu/phân loại, sinh tự hồi quy, hay chuyển đổi một chuỗi thành chuỗi khác.

Bài học thuộc chương **Attention và Transformer** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua thực nghiệm. Bài này giải thích ba kiểu Transformer, cơ chế self-attention và cross-attention, attention mask, mục tiêu huấn luyện, suy luận và cách triển khai các khối cơ bản bằng PyTorch.

Sau bài học, người học có thể:

1. Mô tả cấu trúc và luồng thông tin của encoder-only, decoder-only và encoder-decoder.
2. Phân biệt bidirectional self-attention, causal self-attention và cross-attention.
3. Giải thích padding mask, causal mask và vai trò của positional information.
4. Ghép mục tiêu huấn luyện với từng kiến trúc: masked language modeling, causal language modeling và sequence-to-sequence.
5. Chọn kiến trúc cho phân loại, retrieval, generation, translation, summarization và các tác vụ đa phương thức.
6. Đọc shape tensor và viết ví dụ PyTorch cho cả ba kiểu.
7. So sánh chất lượng, độ trễ, bộ nhớ và chi phí huấn luyện/suy luận theo yêu cầu triển khai.

## 1. Transformer gồm những thành phần nào?

Một Transformer xử lý chuỗi token thường bắt đầu từ:

1. **Tokenization:** biến văn bản thành token ID (hoặc chia ảnh/audio thành patch/frame tokens).
2. **Embedding:** ánh xạ mỗi token ID thành vector kích thước \(d_{\text{model}}\).
3. **Positional information:** bổ sung thông tin vị trí để mô hình phân biệt thứ tự token.
4. **Attention blocks:** trao đổi thông tin giữa các vị trí.
5. **Feed-forward network (FFN):** biến đổi từng vị trí sau attention.
6. **Output head:** chuyển biểu diễn thành logits, nhãn, embedding hoặc token tiếp theo.

Ở mỗi block, attention và FFN thường có residual connection và normalization. Một kiến trúc cụ thể có thể dùng Pre-LayerNorm hoặc Post-LayerNorm, vị trí normalization và các biến thể FFN khác nhau.

~~~mermaid
flowchart TD
    A["Token IDs / patches"] --> B["Embedding"]
    P["Positional information"] --> C["Cộng / kết hợp vị trí"]
    B --> C
    C --> D["Transformer blocks"]
    D --> E["Task-specific head"]
    E --> F["Logits / embeddings / outputs"]
~~~

Điểm phân biệt ba kiểu kiến trúc không nằm ở việc có embedding hay FFN hay không. Khác biệt quan trọng nhất là **các attention block được phép nhìn thấy những vị trí nào** và mô hình được huấn luyện để dự đoán điều gì.

## 2. Self-attention: một vị trí lấy thông tin từ các vị trí khác

Với đầu vào \(X\in\mathbb R^{B\times T\times d_{\text{model}}}\), mỗi vị trí tạo ba vector:

- Query \(Q\): vị trí đang tìm thông tin gì.
- Key \(K\): vị trí có thể cung cấp thông tin gì.
- Value \(V\): nội dung được truyền đi.

Các phép chiếu tuyến tính:

\[
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
\]

Scaled dot-product attention:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}+M\right)V,
\]

trong đó \(M\) là attention mask (nếu không cần mask thì có thể bỏ). Phép chia \(\sqrt{d_k}\) giúp kiểm soát độ lớn dot product trước softmax.

Ở self-attention, Q/K/V được chiếu từ cùng một chuỗi biểu diễn. Vì vậy, một token có thể lấy thông tin từ các token khác trong chuỗi, tùy theo mask.

## 3. Multi-head attention

Thay vì chỉ có một phép attention, Transformer thường dùng nhiều head song song. Mỗi head có bộ chiếu Q/K/V riêng:

\[
\operatorname{head}_i=
\operatorname{Attention}(QW_i^Q,KW_i^K,VW_i^V).
\]

Sau đó nối các head và chiếu về kích thước mô hình:

\[
\operatorname{MHA}(X)=
\operatorname{Concat}(\operatorname{head}_1,\ldots,\operatorname{head}_h)W^O.
\]

Nếu \(d_{\text{model}}\) chia hết cho số head \(h\), mỗi head thường có:

\[
d_k=d_v=\frac{d_{\text{model}}}{h}.
\]

Multi-head attention cho phép mô hình học nhiều phép tương tác khác nhau giữa token. Không nên diễn giải cứng nhắc rằng mỗi head luôn học một loại quan hệ ngữ nghĩa riêng; vai trò thực tế có thể chồng lấn và thay đổi theo layer/task.

## 4. Attention mask quyết định hướng thông tin

Mask xác định vị trí nào được tham gia attention:

- **Bidirectional/unmasked self-attention:** token có thể nhìn cả vị trí trước và sau trong chuỗi hợp lệ.
- **Causal self-attention:** token tại vị trí \(t\) chỉ nhìn token ở vị trí \(1,\ldots,t\), không nhìn tương lai.
- **Padding mask:** loại các vị trí PAD khỏi attention để chúng không được xem như nội dung thật.
- **Cross-attention:** query từ một chuỗi (thường là decoder) đọc key/value của chuỗi khác (thường là encoder output).

~~~mermaid
flowchart LR
    A["Encoder self-attention"] --> B["Nhìn trái + phải"]
    C["Decoder causal self-attention"] --> D["Chỉ nhìn vị trí hiện tại và bên trái"]
    E["Decoder cross-attention"] --> F["Query đích đọc toàn bộ nguồn hợp lệ"]
~~~

Mask là yếu tố tạo ra hành vi thông tin của kiến trúc. Một stack Transformer với self-attention không mask có thể dùng ngữ cảnh hai chiều; cùng stack đó nếu thêm causal mask sẽ chỉ dùng quá khứ và trở thành một khối self-attention nhân quả.

## 5. Encoder block

Một encoder block điển hình gồm:

1. Multi-head self-attention không causal mask (nhưng vẫn có padding mask).
2. Residual connection và LayerNorm.
3. Feed-forward network áp dụng độc lập theo từng vị trí.
4. Residual connection và LayerNorm.

Dạng khái niệm:

\[
U=\operatorname{Norm}(X+\operatorname{MHA}(X)),
\]

\[
Y=\operatorname{Norm}(U+\operatorname{FFN}(U)).
\]

Ở kiến trúc Pre-LN, LayerNorm được đặt trước các sublayer; công thức cụ thể thay đổi nhưng ý tưởng residual vẫn được giữ. Encoder output tại mỗi vị trí là biểu diễn đã kết hợp ngữ cảnh từ các vị trí được phép nhìn thấy.

**Encoder-only** thường xếp chồng nhiều encoder blocks và dùng output để tạo embedding hoặc dự đoán nhãn. Nó không có decoder tự hồi quy chuyên sinh token tiếp theo.

## 6. Decoder block

Decoder trong Transformer encoder-decoder thường có ba phần:

1. **Masked self-attention:** token đích chỉ nhìn token đích hiện tại và trước đó.
2. **Cross-attention:** decoder query đọc key/value từ encoder output.
3. **FFN:** biến đổi từng vị trí.

Các phần thường có residual connection và normalization. Cross-attention là cầu nối để decoder dùng thông tin từ chuỗi nguồn.

Ở **decoder-only**, block thường chỉ có causal self-attention và FFN; không có encoder output và do đó không có cross-attention tới một chuỗi nguồn riêng. Đây là khác biệt cấu trúc quan trọng giữa decoder-only và decoder trong encoder-decoder.

## 7. Ba kiến trúc nhìn tổng thể

~~~mermaid
flowchart TB
    subgraph EO["Encoder-only"]
      E0["Input tokens"] --> E1["Bidirectional encoder blocks"] --> E2["Task head / embedding"]
    end
    subgraph DO["Decoder-only"]
      D0["Prefix tokens"] --> D1["Causal decoder blocks"] --> D2["Next-token logits"]
      D2 -. "token được chọn nối vào prefix" .-> D0
    end
    subgraph ED["Encoder-decoder"]
      S0["Source tokens"] --> S1["Encoder blocks"] --> S2["Source representations"]
      T0["Previous target tokens"] --> T1["Masked decoder blocks"]
      S2 --> T1
      T1 --> T2["Next-target-token logits"]
      T2 -. "token được chọn nối vào target" .-> T0
    end
~~~

| Kiến trúc | Self-attention chính | Cross-attention | Đầu ra điển hình |
|---|---|---|---|
| **Encoder-only** | Hai chiều trên input hợp lệ | Không | Biểu diễn token/sequence, logits phân loại |
| **Decoder-only** | Causal trên prefix | Không | Phân phối token tiếp theo |
| **Encoder-decoder** | Encoder hai chiều; decoder causal | Có, decoder đọc encoder output | Chuỗi đích có điều kiện trên chuỗi nguồn |

Ba kiến trúc có thể dùng chung embedding, attention, FFN và residual/normalization, nhưng khác về mask, luồng thông tin và objective.

## 8. Encoder-only: học biểu diễn ngữ cảnh cho toàn đầu vào

Encoder-only nhận chuỗi đầu vào hoàn chỉnh và cập nhật biểu diễn từng token bằng thông tin từ cả hai phía. Với câu:

`Mô hình học sâu xử lý dữ liệu tuần tự`

biểu diễn token `tuần` có thể chú ý tới `dữ liệu`, `xử lý` và cả `tự` ở phía sau. Điều này hữu ích khi mục tiêu là **hiểu nội dung đã có**.

Một encoder-only thường có:

- Token embedding và positional embedding/encoding.
- Nhiều encoder blocks với bidirectional self-attention.
- Một head theo tác vụ: token classification, sequence classification, span prediction, retrieval embedding.

Ví dụ kiến trúc tiêu biểu là BERT và các biến thể encoder được huấn luyện bằng masked language modeling hoặc mục tiêu biểu diễn khác. Không phải mọi encoder-only đều dùng đúng một objective hay một loại pooling.

### 8.1. Lấy biểu diễn cho từng token

Encoder output:

\[
H=[h_1,h_2,\ldots,h_T]\in\mathbb R^{B\times T\times d}.
\]

Với token classification, áp một classifier lên từng \(h_t\):

\[
\ell_t=W h_t+b.
\]

Ứng dụng: POS tagging, NER, phân loại từng token, gán nhãn chuỗi.

### 8.2. Lấy biểu diễn toàn chuỗi

Một số cách phổ biến:

- **CLS pooling:** dùng hidden state của token đặc biệt `[CLS]` (nếu mô hình được thiết kế/huấn luyện với token này).
- **Mean pooling:** lấy trung bình các hidden states hợp lệ, bỏ padding.
- **Max pooling:** lấy max theo từng chiều trên các token hợp lệ.
- **Task-specific pooling:** attention pooling hoặc head học được.

Không nên mặc định `[CLS]` luôn là embedding tốt nhất cho mọi encoder; với embedding retrieval/similarity, cần dùng pooling và checkpoint được huấn luyện phù hợp mục tiêu đó.

## 9. Decoder-only: dự đoán token tiếp theo

Decoder-only nhận một prefix và dự đoán token kế tiếp. Với chuỗi token \(x_1,\ldots,x_T\), mô hình học phân phối:

\[
P(x_1,\ldots,x_T)
=\prod_{t=1}^{T}P(x_t\mid x_1,\ldots,x_{t-1}).
\]

Trong thực tế, token đầu tiên thường được xử lý bằng BOS hoặc quy ước prompt; loss được tính trên các vị trí target hợp lệ. Causal mask bảo đảm vị trí \(t\) không thể nhìn \(x_{t+1:T}\) trong lúc huấn luyện.

Decoder-only thường có:

- Token embedding và positional information.
- Nhiều causal self-attention blocks.
- FFN và residual/normalization.
- Language-model head chiếu hidden state về vocabulary logits.

Các mô hình kiểu GPT là ví dụ quen thuộc của decoder-only autoregressive language model.

### 9.1. Causal mask

Với chuỗi dài \(T\), causal mask cho phép attention ở hàng \(t\) tới cột \(j\) khi \(j\le t\):

\[
M_{t,j}=
\begin{cases}
0,&j\le t,\\
-\infty,&j>t.
\end{cases}
\]

Sau khi cộng mask vào attention score, softmax tại các vị trí tương lai bằng 0. Ma trận cho \(T=4\):

| Query \ Key | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|
| 1 | Cho phép | Chặn | Chặn | Chặn |
| 2 | Cho phép | Cho phép | Chặn | Chặn |
| 3 | Cho phép | Cho phép | Cho phép | Chặn |
| 4 | Cho phép | Cho phép | Cho phép | Cho phép |

Token ở vị trí 1 chỉ dùng chính nó; token ở vị trí 4 có thể dùng cả bốn vị trí. Đây là quy tắc tạo tính nhân quả theo thứ tự token.

### 9.2. Huấn luyện next-token prediction

Input và target được dịch một vị trí:

~~~text
Input:  [BOS]  Tôi   học   sâu
Target: Tôi    học   sâu   [EOS]
~~~

Ở mỗi vị trí, mô hình dự đoán token tiếp theo. Loss thường là cross-entropy trên vocabulary:

\[
\mathcal L_{\mathrm{LM}}
=-\sum_{t=1}^{T}
\log P_\theta(x_t\mid x_{<t}),
\]

chỉ cộng trên các vị trí target hợp lệ, không tính PAD hoặc vị trí bị mask khỏi loss.

Đây là **teacher forcing**: trong train, mô hình nhận prefix đúng từ dữ liệu để dự đoán token tiếp theo. Khi inference, prefix bao gồm token đã sinh ở các bước trước. Khác biệt này liên quan tới exposure bias và lỗi có thể tích lũy khi sinh dài.

### 9.3. Suy luận autoregressive

Quy trình sinh:

1. Nhận prompt/prefix.
2. Tính logits cho token tiếp theo.
3. Chọn token bằng greedy, sampling hoặc chiến lược giải mã khác.
4. Nối token được chọn vào prefix.
5. Lặp đến EOS, stop condition hoặc giới hạn độ dài.

Greedy chọn token có xác suất cao nhất mỗi bước; sampling lấy mẫu theo phân phối đã điều chỉnh. Beam search giữ nhiều giả thuyết cùng lúc. Chiến lược giải mã ảnh hưởng chất lượng, độ đa dạng và latency, không chỉ riêng kiến trúc.

## 10. Encoder-decoder: biến đổi chuỗi nguồn thành chuỗi đích

Encoder-decoder có hai phần:

- **Encoder:** đọc toàn bộ chuỗi nguồn và tạo memory \(H_{\mathrm{src}}\).
- **Decoder:** sinh chuỗi đích từng bước, dùng causal self-attention trên prefix đích và cross-attention tới encoder memory.

Ví dụ dịch máy:

`Source: The model reads an image`

`Target: Mô hình đọc một hình ảnh`

Encoder mã hóa source; decoder sinh target có điều kiện trên source representation.

### 10.1. Encoder

Encoder thường dùng bidirectional self-attention trên các token nguồn hợp lệ:

\[
H_{\mathrm{src}}=\operatorname{Encoder}(X_{\mathrm{src}}).
\]

Mỗi vị trí nguồn có thể kết hợp ngữ cảnh từ trước và sau trong chuỗi nguồn. Điều này phù hợp khi source đã có đầy đủ trước khi sinh target.

### 10.2. Decoder với masked self-attention

Decoder nhận các token đích trước đó (dịch phải trong train):

\[
H_{\mathrm{tgt}}=
\operatorname{MaskedSelfAttention}(X_{\mathrm{tgt}}).
\]

Mask causal ngăn token đích tại \(t\) nhìn token đích ở \(t+1\) trở đi. Nhờ vậy, huấn luyện song song trên các vị trí vẫn khớp với quy trình sinh autoregressive.

### 10.3. Cross-attention

Trong cross-attention:

- Query đến từ hidden states decoder.
- Key và Value đến từ encoder output.

\[
Q=H_{\mathrm{tgt}}W_Q,\quad
K=H_{\mathrm{src}}W_K,\quad
V=H_{\mathrm{src}}W_V.
\]

\[
\operatorname{CrossAttention}
=\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}+M_{\mathrm{src}}\right)V.
\]

Nhờ cross-attention, decoder có thể tập trung vào các vị trí nguồn phù hợp khi tạo mỗi token đích. `M_src` thường che các vị trí padding của source; decoder không cần causal mask trên source vì source đã được cung cấp đầy đủ.

## 11. Huấn luyện encoder-decoder bằng teacher forcing

Với cặp chuỗi nguồn \(X\) và chuỗi đích \(Y=(y_1,\ldots,y_T)\), mục tiêu là:

\[
P(Y\mid X)=
\prod_{t=1}^{T}P(y_t\mid y_{<t},X).
\]

Trong train:

~~~text
Decoder input: [BOS]  y1  y2  y3
Target:         y1     y2  y3  [EOS]
~~~

Decoder nhìn target prefix đúng và encoder memory. Loss:

\[
\mathcal L_{\mathrm{seq2seq}}
=-\sum_{t=1}^{T}
\log P_\theta(y_t\mid y_{<t},X),
\]

với PAD/ignore positions bị loại khỏi loss.

Khi inference, decoder bắt đầu từ BOS và dùng token đã sinh trước đó. Encoder thường chỉ cần chạy một lần cho source; encoder output được tái sử dụng trong từng bước decoder. Điều này khác decoder-only, nơi prefix ngày càng dài và self-attention phải xử lý các token đã sinh.

### 11.1. Các tác vụ phù hợp

- Dịch máy.
- Tóm tắt có đầu vào là tài liệu.
- Chuyển đổi văn bản theo hướng dẫn hoặc cấu trúc.
- Speech-to-text khi encoder mã hóa audio và decoder sinh token văn bản.
- Image-to-text khi encoder mã hóa patch/image features và decoder sinh mô tả.
- Dự báo chuỗi nhiều bước khi encoder mã hóa lịch sử và decoder tạo horizon, nếu cách biểu diễn/đầu ra được thiết kế phù hợp.

Các ví dụ đa phương thức vẫn cần frontend chuyên biệt (CNN, patch embedding, audio feature extractor, temporal encoder). Encoder-decoder mô tả cách kết nối source representation và target generation, không thay thế mọi bước tiền xử lý modality.

## 12. Ba mục tiêu huấn luyện thường gặp

| Kiến trúc | Objective điển hình | Input cho mô hình | Target |
|---|---|---|---|
| **Encoder-only** | Masked Language Modeling (MLM), denoising hoặc supervised task | Chuỗi có token bị mask/biến đổi hoặc input đầy đủ | Token bị che, nhãn token/sequence hoặc mục tiêu khác |
| **Decoder-only** | Causal Language Modeling (CLM) | Prefix token | Token kế tiếp |
| **Encoder-decoder** | Conditional sequence-to-sequence / denoising | Source sequence | Target sequence |

### 12.1. Masked Language Modeling

MLM chọn một phần token đầu vào để che hoặc thay đổi rồi yêu cầu encoder dự đoán token gốc. Vì các token ở cả hai phía vẫn có thể được nhìn thấy, encoder học biểu diễn hai chiều.

MLM phù hợp cho representation learning và các tác vụ hiểu ngôn ngữ. Nó không trực tiếp tối ưu quy trình sinh trái-sang-phải giống causal LM; có thể tạo văn bản bằng các quy trình iterative/masked generation riêng nhưng đó không phải cách giải mã autoregressive mặc định.

### 12.2. Causal Language Modeling

CLM dự đoán token tiếp theo theo thứ tự. Causal mask làm cho mỗi vị trí chỉ phụ thuộc prefix. Đây là objective tự nhiên cho sinh văn bản autoregressive và mô hình có thể dùng cùng cơ chế để tiếp tục prompt.

### 12.3. Denoising sequence-to-sequence

Một encoder-decoder có thể nhận source bị làm hỏng (token bị mask, span bị xóa/hoán đổi) và sinh lại chuỗi mục tiêu. Mục tiêu denoising học cách khôi phục chuỗi từ đầu vào nhiễu. Các biến thể như T5/BART dùng những dạng mục tiêu denoising/seq2seq khác nhau.

Không phải encoder-decoder nào cũng nhất thiết dùng denoising; cũng không phải mọi encoder-only chỉ dùng MLM. Objective cần được xác định theo kiến trúc và mục tiêu dữ liệu cụ thể.

## 13. Positional information: vì sao Transformer cần biết thứ tự?

Self-attention không tự mang một thứ tự tuần tự như RNN. Nếu chỉ hoán vị token embeddings và không cung cấp thông tin vị trí, phép self-attention về cơ bản không biết token nào đứng trước/sau theo nghĩa vị trí tuyệt đối. Vì vậy, Transformer thường bổ sung positional information.

Các cách phổ biến:

- **Sinusoidal positional encoding:** cộng vector sin/cos có tần số khác nhau vào token embedding.
- **Learned absolute position embedding:** học một vector cho từng vị trí trong giới hạn hỗ trợ.
- **Relative position bias/embedding:** biểu diễn khoảng cách hoặc quan hệ vị trí giữa query và key.
- **Rotary Position Embedding (RoPE):** xoay query/key theo vị trí để đưa quan hệ vị trí vào attention score.

Không phải mọi kiến trúc đều dùng cùng một cách. Với decoder-only, positional scheme và causal mask phối hợp để mô hình học thứ tự sinh. Với encoder-only, vị trí giúp phân biệt ngữ cảnh hai phía. Với encoder-decoder, source và target có thể có hệ positional information riêng.

### 13.1. Padding mask khác causal mask

Padding mask loại bỏ token PAD khỏi attention; causal mask chặn tương lai. Hai loại có mục tiêu khác nhau và có thể cần dùng đồng thời:

| Mask | Chặn vị trí nào? | Thường dùng ở đâu? |
|---|---|---|
| Padding/key-padding mask | Các key/value thuộc vị trí PAD | Encoder, decoder, cross-attention |
| Causal mask | Key ở vị trí tương lai so với query | Decoder-only, decoder self-attention |
| Source padding mask trong cross-attention | Source positions là PAD | Decoder đọc encoder memory |

Một chuỗi có padding có thể cần cả causal mask và padding mask. Nếu chỉ dùng causal mask, token PAD ở prefix vẫn có thể được nhìn thấy; nếu chỉ dùng padding mask, token hiện tại có thể nhìn token tương lai.

## 14. Encoder-only trong PyTorch: sequence classification

Ví dụ dưới đây xây một encoder-only classifier đơn giản. Mô hình nhận token IDs, thêm token `[CLS]` và positional embeddings, chạy bidirectional self-attention rồi phân loại hidden state của `[CLS]`.

~~~python
import torch
from torch import nn

class EncoderOnlyClassifier(nn.Module):
    def __init__(
        self, vocab_size, num_classes, pad_id,
        d_model=128, nhead=4, num_layers=2, max_len=256,
    ):
        super().__init__()
        self.pad_id = pad_id
        self.cls_id = vocab_size  # ID dành riêng cho CLS
        self.token_embedding = nn.Embedding(
            vocab_size + 1, d_model, padding_idx=pad_id
        )
        self.position_embedding = nn.Embedding(max_len + 1, d_model)
        layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=4 * d_model,
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(layer, num_layers)
        self.head = nn.Linear(d_model, num_classes)

    def forward(self, input_ids):
        # input_ids: [B, S], không chứa CLS.
        batch_size, seq_len = input_ids.shape
        cls = torch.full(
            (batch_size, 1), self.cls_id,
            dtype=input_ids.dtype, device=input_ids.device,
        )
        ids = torch.cat([cls, input_ids], dim=1)  # [B, S+1]
        positions = torch.arange(ids.size(1), device=ids.device)
        x = self.token_embedding(ids) + self.position_embedding(positions)[None]

        # True nghĩa là vị trí key bị bỏ qua; CLS luôn hợp lệ.
        padding_mask = torch.cat([
            torch.zeros((batch_size, 1), dtype=torch.bool, device=ids.device),
            input_ids.eq(self.pad_id),
        ], dim=1)
        hidden = self.encoder(
            x, src_key_padding_mask=padding_mask
        )  # Không truyền causal mask: encoder nhìn hai phía.
        return self.head(hidden[:, 0, :])  # [B, num_classes]

model = EncoderOnlyClassifier(
    vocab_size=10000, num_classes=3, pad_id=0
)
input_ids = torch.randint(1, 10000, (8, 40))
logits = model(input_ids)
print(logits.shape)  # [8, 3]
~~~

Đây là ví dụ kiến trúc tối giản. Tokenizer thật phải dành `pad_id`, `cls_id` và các special IDs không trùng nhau; ví dụ dùng ID `vocab_size` làm CLS ngoài vocabulary ban đầu. Khi inference, cần giữ đúng tokenizer, maximum length và preprocessing đã dùng lúc train.

`nn.TransformerEncoder` không tự tạo token embedding, positional embedding hay classification head; ví dụ tự cung cấp các thành phần đó. Không có causal mask nên mỗi token hợp lệ có thể nhìn các token hợp lệ ở cả hai phía.

## 15. Decoder-only trong PyTorch: causal language model

`nn.TransformerEncoderLayer` có thể dùng để minh họa một stack self-attention causal nếu truyền causal mask và **không thêm cross-attention**. Cách đặt tên module API là encoder layer, nhưng khi áp causal mask, luồng thông tin tương ứng với decoder-only self-attention stack về mặt cơ chế. Các decoder-only production models có thể dùng nhiều chi tiết tối ưu/normalization khác.

~~~python
import torch
from torch import nn

class DecoderOnlyLM(nn.Module):
    def __init__(
        self, vocab_size, pad_id,
        d_model=128, nhead=4, num_layers=2, max_len=256,
    ):
        super().__init__()
        self.pad_id = pad_id
        self.token_embedding = nn.Embedding(
            vocab_size, d_model, padding_idx=pad_id
        )
        self.position_embedding = nn.Embedding(max_len, d_model)
        layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=4 * d_model,
            batch_first=True,
            norm_first=True,
        )
        self.blocks = nn.TransformerEncoder(layer, num_layers)
        self.lm_head = nn.Linear(d_model, vocab_size, bias=False)

    def forward(self, input_ids):
        # input_ids: [B, T]
        batch_size, seq_len = input_ids.shape
        positions = torch.arange(seq_len, device=input_ids.device)
        x = self.token_embedding(input_ids) + self.position_embedding(positions)[None]

        # Với bool mask của nn.Transformer*, True là vị trí bị chặn.
        causal_mask = torch.triu(
            torch.ones(
                seq_len, seq_len, dtype=torch.bool,
                device=input_ids.device,
            ),
            diagonal=1,
        )
        padding_mask = input_ids.eq(self.pad_id)
        hidden = self.blocks(
            x,
            mask=causal_mask,
            src_key_padding_mask=padding_mask,
        )
        return self.lm_head(hidden)  # [B, T, vocab_size]

model = DecoderOnlyLM(vocab_size=5000, pad_id=0)
token_ids = torch.randint(1, 5000, (8, 33))
input_ids = token_ids[:, :-1]
targets = token_ids[:, 1:]
logits = model(input_ids)
loss = nn.CrossEntropyLoss(ignore_index=0)(
    logits.reshape(-1, logits.size(-1)),
    targets.reshape(-1),
)
print(logits.shape, float(loss))  # [8, 32, 5000], scalar loss
~~~

Ở ví dụ này, input và target đã dịch một token. `causal_mask` ngăn vị trí hiện tại nhìn token tương lai trong input; `padding_mask` bỏ qua PAD ở key positions. `ignore_index=0` bỏ target PAD khỏi loss. Dataset thật cần bảo đảm special tokens, EOS và padding được xử lý đúng.

Để triển khai decoder-only hiệu quả, inference thường dùng **KV cache**: lưu key/value của các token prefix đã tính, chỉ tính phần token mới. Đây là tối ưu suy luận; nó không thay đổi objective next-token hoặc nguyên tắc causal.

## 16. Encoder-decoder trong PyTorch: conditional generation

`nn.Transformer` cung cấp encoder và decoder kết hợp. Ví dụ dưới đây nhận source token IDs và target token IDs, tạo source memory, rồi dùng decoder causal self-attention cùng cross-attention.

~~~python
import torch
from torch import nn

class Seq2SeqTransformer(nn.Module):
    def __init__(
        self, vocab_size, pad_id,
        d_model=128, nhead=4,
        num_encoder_layers=2, num_decoder_layers=2,
        max_len=256,
    ):
        super().__init__()
        self.pad_id = pad_id
        self.embedding = nn.Embedding(
            vocab_size, d_model, padding_idx=pad_id
        )
        self.position = nn.Embedding(max_len, d_model)
        self.transformer = nn.Transformer(
            d_model=d_model,
            nhead=nhead,
            num_encoder_layers=num_encoder_layers,
            num_decoder_layers=num_decoder_layers,
            dim_feedforward=4 * d_model,
            batch_first=True,
            norm_first=True,
        )
        self.lm_head = nn.Linear(d_model, vocab_size)

    def embed(self, ids):
        positions = torch.arange(ids.size(1), device=ids.device)
        return self.embedding(ids) + self.position(positions)[None]

    def forward(self, src_ids, tgt_input_ids):
        # src_ids: [B, S], tgt_input_ids: [B, T]
        src_padding = src_ids.eq(self.pad_id)
        tgt_padding = tgt_input_ids.eq(self.pad_id)
        tgt_len = tgt_input_ids.size(1)
        tgt_causal = torch.triu(
            torch.ones(
                tgt_len, tgt_len, dtype=torch.bool,
                device=tgt_input_ids.device,
            ),
            diagonal=1,
        )

        hidden = self.transformer(
            self.embed(src_ids),
            self.embed(tgt_input_ids),
            tgt_mask=tgt_causal,
            src_key_padding_mask=src_padding,
            tgt_key_padding_mask=tgt_padding,
            memory_key_padding_mask=src_padding,
        )
        return self.lm_head(hidden)  # [B, T, vocab_size]

model = Seq2SeqTransformer(vocab_size=8000, pad_id=0)
src_ids = torch.randint(1, 8000, (4, 20))
# Trong dữ liệu thật, target_ids bắt đầu bằng BOS và kết thúc bằng EOS.
# Các ID bên dưới chỉ minh họa shape và phép dịch phải.
target_ids = torch.randint(1, 8000, (4, 13))
tgt_input = target_ids[:, :-1]
tgt_output = target_ids[:, 1:]
logits = model(src_ids, tgt_input)
loss = nn.CrossEntropyLoss(ignore_index=0)(
    logits.reshape(-1, logits.size(-1)),
    tgt_output.reshape(-1),
)
print(logits.shape, float(loss))  # [4, 12, 8000], scalar loss
~~~

Trong ví dụ, source self-attention không bị causal mask; target self-attention dùng causal mask; cross-attention dùng `memory_key_padding_mask` để không đọc source PAD. `nn.Transformer` không tự cung cấp tokenizer, BOS/EOS, positional scheme chuyên biệt hay generation loop. Ví dụ dùng learned absolute position embeddings để làm rõ luồng dữ liệu.

Ví dụ dùng chung một embedding/vocabulary cho source và target để ngắn gọn. Với hai ngôn ngữ có tokenizer/vocabulary tách biệt, có thể cần embedding riêng và mapping token ID riêng; chỉ chia sẻ embedding khi thiết kế vocabulary và mục tiêu huấn luyện cho phép.

### 16.1. Ý nghĩa các mask trong ví dụ

| Tham số PyTorch | Shape | Vai trò |
|---|---|---|
| `tgt_mask` | `[T,T]` | Chặn target token tương lai |
| `src_key_padding_mask` | `[B,S]` | Bỏ source PAD trong encoder self-attention |
| `tgt_key_padding_mask` | `[B,T]` | Bỏ target PAD trong decoder self-attention |
| `memory_key_padding_mask` | `[B,S]` | Bỏ source PAD trong decoder cross-attention |

Với bool masks của `nn.Transformer`/`nn.MultiheadAttention`, `True` biểu thị vị trí bị chặn/bỏ qua theo tham số tương ứng. Một số API attention khác dùng quy ước mask khác; luôn đọc tài liệu đúng module và phiên bản đang chạy.

## 17. Suy luận với encoder-decoder và decoder-only

### 17.1. Decoder-only sinh tiếp từ prefix

Decoder-only nhận prompt, rồi lặp:

~~~text
prefix → causal Transformer → logits vị trí cuối
      → chọn token → nối vào prefix
      → lặp đến EOS/stop/maximum length
~~~

Khi không dùng cache, mỗi bước có thể tính lại toàn bộ prefix. Với chuỗi dài, cách này lãng phí compute. **KV cache** giữ key/value của các token đã xử lý để bước mới chỉ tính Q/K/V cho token mới và attention tới cache. Cache làm giảm phần tính toán lặp nhưng tiêu thụ bộ nhớ tăng theo số layer, số token cache, số head và head dimension.

### 17.2. Encoder-decoder sinh chuỗi đích

Quy trình:

1. Tokenize và encode source một lần.
2. Khởi tạo target bằng BOS.
3. Chạy decoder với target prefix, masked self-attention và cross-attention tới source memory.
4. Chọn token tiếp theo, nối vào target.
5. Lặp tới EOS/stop/maximum length.

Trong triển khai tối ưu, decoder có thể cache self-attention K/V của target prefix và các projection K/V của encoder memory để không tính lại. Ví dụ `nn.Transformer` ở mục trước minh họa forward training; nó không tự cung cấp generation cache API.

### 17.3. Greedy decoding minh họa cho decoder-only

~~~python
import torch

@torch.inference_mode()
def greedy_generate(model, prompt_ids, eos_id, max_new_tokens):
    model.eval()
    generated = prompt_ids

    for _ in range(max_new_tokens):
        # Ví dụ đơn giản không dùng KV cache.
        logits = model(generated)
        next_token = logits[:, -1, :].argmax(dim=-1, keepdim=True)
        generated = torch.cat([generated, next_token], dim=1)

        if (next_token == eos_id).all():
            break

    return generated
~~~

Đoạn mã giả định `model` nhận token IDs và trả logits `[B,T,V]`, prompt không vượt maximum position length, không cần xử lý padding khác nhau trong batch và mọi mẫu có thể dừng cùng lúc. Đây là greedy decoding minh họa; production generation cần xử lý EOS theo từng mẫu, stop criteria, sampling/beam search nếu cần và KV cache.

Với model dùng learned position embedding như ví dụ, cần bảo đảm `prompt_length + max_new_tokens` không vượt `max_len`; nếu không, phải tăng giới hạn vị trí hoặc dùng positional scheme hỗ trợ độ dài mong muốn.

### 17.4. Teacher forcing không phải quy trình inference

Trong train, target đúng được dịch phải và đưa vào decoder. Trong inference, token target đúng chưa biết; decoder phải dùng token vừa sinh. Không được đưa target ground truth đầy đủ vào decoder khi báo kết quả generation vì như vậy mô hình đã nhìn thấy câu trả lời.

## 18. Chọn kiến trúc theo loại tác vụ

| Tác vụ | Kiến trúc khởi đầu thường hợp lý | Lý do |
|---|---|---|
| Phân loại văn bản | Encoder-only | Cần biểu diễn toàn câu/tài liệu và dự đoán nhãn |
| NER/POS/token tagging | Encoder-only | Mỗi token cần ngữ cảnh trái và phải |
| Semantic search / embedding | Encoder-only hoặc dual-encoder | Cần vector biểu diễn để so khớp/retrieval |
| Tiếp tục viết/generate từ prompt | Decoder-only | Objective next-token khớp quy trình sinh |
| Chat autoregressive | Decoder-only | Sinh phản hồi theo từng token từ context |
| Dịch máy | Encoder-decoder | Target phụ thuộc source đã có |
| Tóm tắt tài liệu | Encoder-decoder hoặc decoder-only | Encoder-decoder tách source/target; decoder-only có thể nhận source trong prompt |
| Speech-to-text offline | Encoder-decoder hoặc kiến trúc ASR phù hợp | Encoder mã hóa audio; decoder sinh token văn bản |
| Image captioning | Encoder-decoder hoặc decoder-only multimodal | Image encoder/patches cung cấp context để sinh caption |
| Phân loại chuỗi thời gian | Encoder-only hoặc encoder chuyên biệt | Cần biểu diễn cửa sổ quan sát rồi dự đoán |
| Dự báo nhiều bước | Encoder-decoder hoặc decoder-only/temporal model | Cần mô hình hóa horizon và thứ tự đầu ra |

Đây là điểm xuất phát, không phải quy tắc tuyệt đối. Dữ liệu, độ dài context, latency, chi phí inference, khả năng fine-tune và chất lượng pretrained checkpoint có thể làm lựa chọn thay đổi.

### 18.1. Encoder-only có thể sinh văn bản không?

Encoder-only không được thiết kế mặc định để sinh autoregressive token từng bước. MLM dự đoán token bị che dựa trên cả hai phía; để sinh toàn câu cần một thuật toán iterative/masked generation hoặc objective/decoder bổ sung. Nếu yêu cầu chính là tiếp tục prompt theo thứ tự trái-sang-phải, decoder-only thường khớp trực tiếp hơn.

### 18.2. Decoder-only có thể phân loại không?

Có. Có thể dùng logit của token đặc biệt, pooling hidden states, hoặc yêu cầu mô hình sinh nhãn ngắn. Tuy nhiên, đây không phải lúc nào cũng hiệu quả nhất về chi phí hay độ ổn định. Encoder-only được pretrain cho representation/understanding có thể là baseline tốt cho supervised classification.

### 18.3. Encoder-decoder có thể làm classification không?

Có thể thiết kế decoder sinh nhãn hoặc thêm classification head trên encoder output. Nhưng nếu chỉ cần một nhãn từ một input, một encoder-only classifier thường đơn giản hơn. Encoder-decoder hữu ích khi đầu ra là chuỗi hoặc cần điều kiện hóa generation trên source.

## 19. Áp dụng cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị

Attention không chỉ dành cho token văn bản. Cần xác định cách chuyển dữ liệu modality thành tokens và nhiệm vụ đầu ra.

| Miền dữ liệu | Token/đơn vị đầu vào | Encoder-only | Decoder-only | Encoder-decoder |
|---|---|---|---|---|
| **Ảnh** | Patch, region hoặc visual tokens | Phân loại/embedding ảnh | Sinh chuỗi visual token trong mô hình autoregressive | Image encoder + text decoder cho caption/QA |
| **Âm thanh** | Frame, spectrogram patch, codec token | Phân loại/embedding/nhận dạng theo frame | Sinh audio token hoặc tiếp tục chuỗi audio | Audio encoder + text/audio decoder |
| **Văn bản** | Subword/byte/character token | Phân loại, NER, retrieval | Sinh tiếp, hội thoại, code generation | Dịch, tóm tắt, chuyển đổi |
| **Chuỗi thời gian** | Timestep, patch/window, variable token | Phân loại/regression cửa sổ | Sinh/forecast autoregressive | Encode lịch sử, decode horizon hoặc chuỗi mục tiêu |
| **Đồ thị** | Node/edge/graph tokens hoặc cấu trúc attention | Node/graph representation | Sinh graph/token tuần tự | Encode graph, decode chuỗi hành động/graph output |

Với ảnh/audio/graph, tokenizer hoặc embedding frontend có thể quyết định phần lớn chất lượng. Ví dụ, patching ảnh làm giảm độ phân giải không gian; audio tokenization có thể tạo chuỗi rất dài; graph serialization có thể làm mất một phần cấu trúc nếu thứ tự hóa không phù hợp.

Không nên chọn encoder-only/decoder-only/encoder-decoder chỉ dựa trên modality. Hãy xem **đầu vào có hoàn chỉnh hay streaming, đầu ra là nhãn hay chuỗi, và thông tin nào được phép nhìn tại mỗi vị trí**.

## 20. Chi phí tính toán và bộ nhớ

Attention dense trên chuỗi độ dài \(T\) thường có chi phí tính toán và bộ nhớ attention score tăng theo bậc hai \(O(T^2)\) theo chiều dài chuỗi (bỏ qua các hằng số và chi phí chiếu/FFN). Với \(d_{\text{model}}\), phép tính QKᵀ và attention-weighted V còn phụ thuộc kích thước biểu diễn.

### 20.1. Encoder-only

- Self-attention hai chiều trên \(S\) source tokens: chi phí attention dense xấp xỉ \(O(S^2)\).
- Có thể xử lý toàn bộ chuỗi song song trong train/inference.
- Không cần vòng lặp autoregressive nếu chỉ tạo embedding/nhãn.
- Tài liệu dài vẫn có thể tốn bộ nhớ lớn; cần chunking, sparse/linear attention hoặc kiến trúc long-context nếu phù hợp.

### 20.2. Decoder-only

- Causal self-attention trong train vẫn có ma trận score theo chiều dài \(T\), dù nửa tương lai bị mask.
- Generation có tính tuần tự theo số token đầu ra; token sau phụ thuộc token trước.
- KV cache tránh tính lại K/V của prefix, đổi lại bộ nhớ cache tăng theo độ dài context và số layer.
- Latency phụ thuộc số token sinh, batch/concurrency, sampling và phần cứng.

### 20.3. Encoder-decoder

Gọi source length là \(S\), target length là \(T\):

- Encoder self-attention: xấp xỉ \(O(S^2)\).
- Decoder self-attention: xấp xỉ \(O(T^2)\) trong train.
- Cross-attention: xấp xỉ \(O(ST)\).
- Khi inference, encoder thường chạy một lần; decoder sinh tuần tự, dùng source memory và có thể cache K/V.

Encoder-decoder có thêm chi phí cross-attention và hai stack, nhưng source representation có thể tái sử dụng trong toàn bộ quá trình sinh. Không thể kết luận nó luôn đắt hơn decoder-only: chi phí phụ thuộc độ dài source/target, số layer, hidden size và cách triển khai.

## 21. Huấn luyện, fine-tuning và dữ liệu

Kiến trúc cần đi cùng objective và dữ liệu tương thích:

| Thành phần | Encoder-only | Decoder-only | Encoder-decoder |
|---|---|---|---|
| Pretraining phổ biến | MLM, denoising hoặc contrastive/supervised objectives | Causal next-token | Denoising/conditional seq2seq |
| Fine-tuning thường gặp | Classification, token labeling, retrieval | Instruction tuning, domain adaptation, continued pretraining | Supervised source-target pairs |
| Dữ liệu cần thiết | Input và nhãn/mask objective | Chuỗi token có thứ tự | Cặp source-target hoặc dữ liệu denoising |
| Label masking | Bỏ PAD/ignore labels | Bỏ PAD, prompt positions tùy objective | Bỏ PAD target; source PAD bị mask trong attention |
| Validation | Metric task/embedding | Perplexity, generation quality, safety/task metrics | Sequence metrics, task quality, generation metrics |

### 21.1. Fine-tuning encoder-only

Với phân loại, có thể đóng băng encoder và huấn luyện head mới, sau đó fine-tune toàn bộ hoặc một phần layer. Learning rate của backbone thường cần cân nhắc riêng với head. Với retrieval, objective contrastive/triplet và cách tạo positive/negative pairs rất quan trọng; accuracy phân loại không đủ để đánh giá embedding.

### 21.2. Fine-tuning decoder-only

Có thể continued pretraining trên dữ liệu miền đích, supervised fine-tuning trên prompt-response pairs hoặc instruction data. Cần định nghĩa rõ phần token nào tham gia loss: prompt thường chỉ làm context, response mới là phần target; một số format có thể dùng loss mask để không tối ưu trên prompt.

### 21.3. Fine-tuning encoder-decoder

Dùng cặp source-target phù hợp tác vụ. Với dịch máy, source và target có thể khác ngôn ngữ; với summarization, target là bản tóm tắt; với speech-to-text, source là audio representation và target là transcript. Độ dài target, padding và EOS ảnh hưởng loss và decoding.

## 22. Đánh giá đúng kiến trúc và đúng giao thức

Không chỉ so một metric tổng. Cần đánh giá theo nhiệm vụ và chi phí:

- **Encoder-only:** accuracy/macro-F1, per-class recall, token-level F1, retrieval Recall@K/MRR/NDCG, embedding quality.
- **Decoder-only:** validation negative log-likelihood/perplexity, task success, exact match, BLEU/ROUGE hoặc metric phù hợp, latency/token, throughput và tỷ lệ dừng đúng.
- **Encoder-decoder:** sequence loss, BLEU/chrF cho dịch, ROUGE cho tóm tắt (khi phù hợp), WER/CER cho nhận dạng tiếng nói, latency end-to-end.

Metric generation tự động có giới hạn và không thay thế đánh giá chất lượng nội dung, factuality hoặc human evaluation khi tác vụ yêu cầu. Với dữ liệu thời gian, cần time split; với ảnh/video/audio có nhiều đoạn cùng nguồn, cần group split để tránh rò rỉ.

### 22.1. So sánh công bằng

Khi so ba kiến trúc, cần kiểm soát hoặc báo:

1. Dữ liệu train/validation/test và preprocessing.
2. Tokenizer/vocabulary và maximum context length.
3. Số layer, \(d_{\text{model}}\), số head, FFN dimension và tổng tham số.
4. Pretraining checkpoint và nguồn dữ liệu pretraining (nếu có).
5. Optimizer, learning-rate schedule, batch tokens, số steps và compute budget.
6. Decoding strategy, max output length, beam/sampling parameters.
7. Latency, throughput, peak memory và chi phí serving.
8. Nhiều seed hoặc khoảng bất định khi chênh lệch nhỏ.

So sánh một encoder pretrained lớn với decoder nhỏ huấn luyện từ đầu không cô lập được tác động của kiến trúc. Phải tách lợi ích từ architecture, pretraining data, parameter count và compute.

## 23. Những lỗi thường gặp khi chọn và triển khai Transformer

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng encoder-only để sinh trái-sang-phải như decoder | Token có thể nhìn ngữ cảnh tương lai hoặc objective không khớp generation | Dùng causal mask/objective hoặc kiến trúc sinh phù hợp |
| Quên causal mask ở decoder | Vị trí train nhìn target tương lai, tạo leakage | Kiểm tra mask bằng ma trận nhỏ và test prefix |
| Dùng causal mask cho encoder phân loại mà không chủ ý | Encoder mất ngữ cảnh bên phải | Xác định rõ task cần hai chiều hay nhân quả |
| Nhầm padding mask với causal mask | PAD có thể tham gia attention hoặc tương lai vẫn bị nhìn thấy | Dùng đúng cả hai mask khi cần |
| Quên positional information | Mô hình thiếu tín hiệu thứ tự | Thêm positional encoding/embedding hoặc cơ chế vị trí tương ứng |
| Dùng CLS pooling cho mọi encoder | Embedding có thể không phù hợp objective/checkpoint | So CLS, mean pooling và pooling được khuyến nghị |
| Tính loss trên PAD | PAD chi phối loss và gradient | Dùng ignore index hoặc loss mask |
| Đưa target đầy đủ vào decoder khi inference | Mô hình đã nhìn câu trả lời | Sinh autoregressive từ BOS/prefix |
| Nhầm decoder-only với decoder encoder-decoder | Bỏ qua khác biệt cross-attention và source memory | Kiểm tra block có cross-attention hay không |
| Huấn luyện seq2seq nhưng target không dịch phải | Vị trí có thể dự đoán chính token đang nhìn | Dùng BOS + target shifted input và labels đúng |
| Không mask source PAD trong cross-attention | Decoder có thể đọc memory padding | Truyền memory/source key-padding mask |
| Quên KV cache hoặc không tính generation loop | Serving lặp lại compute, latency tăng | Dùng cache khi framework hỗ trợ và benchmark end-to-end |
| So mô hình với tokenizer/context khác nhau | Kết quả không cô lập kiến trúc | Kiểm soát tokenizer, độ dài và preprocessing |
| Chỉ báo perplexity cho mọi tác vụ | Không phản ánh chất lượng task cuối | Báo metric theo nhiệm vụ và đánh giá định tính khi cần |
| So sánh compute không cùng ngân sách | Kết luận thiên lệch | Báo tokens, steps, FLOPs/GPU-hours và số tham số |

### 23.1. Kiểm tra mask bằng ví dụ nhỏ

Trước khi train mô hình lớn, hãy in mask cho chuỗi ngắn \(T=4\). Với causal mask bool trong `nn.Transformer`, các vị trí tương lai phải là `True` (bị chặn):

~~~python
import torch

t = 4
causal_mask = torch.triu(
    torch.ones(t, t, dtype=torch.bool),
    diagonal=1,
)
print(causal_mask.int())
~~~

Kết quả mong đợi:

~~~text
tensor([[0, 1, 1, 1],
        [0, 0, 1, 1],
        [0, 0, 0, 1],
        [0, 0, 0, 0]], dtype=torch.int32)
~~~

Đây là ma trận **chặn tương lai**, không phải ma trận cho phép. Một số hàm SDPA/attention tùy chọn có thể dùng quy ước boolean khác; không sao chép mask giữa API mà chưa kiểm tra semantics.

## 24. Quy trình lựa chọn kiến trúc

Có thể đi theo các câu hỏi:

1. **Đầu ra là nhãn/embedding hay chuỗi mới?** Nếu là nhãn/embedding, bắt đầu bằng encoder-only; nếu sinh chuỗi, xét decoder-only hoặc encoder-decoder.
2. **Có một chuỗi nguồn riêng cần điều kiện hóa?** Nếu có source và target tách biệt, encoder-decoder là baseline tự nhiên.
3. **Có cần sinh tiếp từ prefix theo thứ tự?** Nếu có, decoder-only khớp trực tiếp với next-token objective.
4. **Đầu vào có hoàn chỉnh trước khi dự đoán?** Nếu streaming, causal mask/kiến trúc nhân quả và latency cần được thiết kế rõ.
5. **Độ dài input/output ra sao?** Ước lượng attention memory, cross-attention và generation cost.
6. **Có pretrained checkpoint phù hợp không?** Chất lượng, giấy phép, tokenizer, modality và domain có thể ảnh hưởng lựa chọn.
7. **Metric cuối là gì?** Chọn validation protocol và metric theo task, không chỉ theo loss pretraining.
8. **Serving cần đáp ứng gì?** Đo latency p50/p95, throughput, peak memory, context length và cost/request.

### Ví dụ quyết định

- Phân loại email spam: encoder-only classifier là baseline gọn; decoder-only có thể làm theo prompt nhưng cần so chi phí và độ ổn định.
- Dịch Việt–Anh: encoder-decoder phù hợp vì source và target là hai chuỗi có quan hệ điều kiện.
- Sinh tiếp code từ prefix: decoder-only phù hợp với causal next-token training.
- Gán nhãn từng token trong tài liệu hoàn chỉnh: encoder-only khai thác context hai phía.
- Nhận dạng tiếng nói streaming: cần mô hình causal hoặc chunk/lookahead được huấn luyện theo latency budget; encoder-decoder offline đầy đủ không tự động đáp ứng streaming.

## 25. Bài tập thực hành

### Bài A — Phân biệt ba kiến trúc

Với mỗi tình huống, chọn encoder-only, decoder-only hoặc encoder-decoder và giải thích:

1. Phân loại đánh giá cảm xúc của một đoạn review đã hoàn chỉnh.
2. Sinh tiếp một đoạn văn từ prompt.
3. Dịch một câu tiếng Việt sang tiếng Anh.
4. Gán nhãn thực thể cho tất cả token trong một tài liệu đã tải đầy đủ.
5. Tạo mô tả văn bản từ một ảnh đã có.

### Bài B — Đọc attention mask

Một decoder có chuỗi dài \(T=4\).

1. Viết ma trận causal mask theo quy ước 0 là cho phép, 1 là chặn.
2. Token ở vị trí 2 được phép nhìn những vị trí nào?
3. Nếu không dùng causal mask trong lúc train next-token, lỗi gì có thể xảy ra?

### Bài C — Dịch phải target trong teacher forcing

Target hoàn chỉnh là:

`[BOS] Tôi học Transformer [EOS]`

Hãy viết decoder input và target labels sau khi dịch phải một vị trí. Giải thích vì sao target token tại vị trí \(t\) phải được dự đoán từ prefix trước nó.

### Bài D — Shape của multi-head attention

Input có shape `[B=8, T=20, d_model=128]`, số head \(h=4\).

1. Head dimension \(d_k\) là bao nhiêu nếu chia đều?
2. Shape Q/K/V trước khi gộp head có thể được tổ chức như thế nào?
3. Output sau khi nối các head và projection có shape gì?

### Bài E — Mask trong encoder-decoder

Source có shape `[B, S]`, target decoder input có shape `[B, T]`.

1. `tgt_mask` có shape gì và chặn điều gì?
2. `src_key_padding_mask` có shape gì?
3. Vì sao `memory_key_padding_mask` cần che source PAD trong cross-attention?
4. Encoder source có cần causal mask trong dịch máy offline không?

### Bài F — So sánh chi phí attention

Một bài toán có source length \(S=100\), target length \(T=40\).

1. Thành phần độ phức tạp attention chính của encoder-decoder theo \(S,T\) là gì?
2. Nếu source tăng gấp đôi nhưng target giữ nguyên, encoder self-attention và cross-attention thay đổi theo hệ số nào xấp xỉ?
3. Vì sao generation decoder-only có độ trễ tăng theo số token sinh dù KV cache được dùng?

### Bài G — Thiết kế ablation công bằng

Nhóm muốn so encoder-only, decoder-only và encoder-decoder cho tác vụ tóm tắt tài liệu. Hãy nêu:

1. Cần kiểm soát những yếu tố dữ liệu/model/training nào?
2. Nên báo những metric chất lượng nào?
3. Cần đo những chỉ số serving nào?
4. Vì sao không thể kết luận kiến trúc tốt nhất chỉ từ validation loss pretraining?

## 26. Tự đối chiếu

**Bài A:**

1. **Encoder-only:** cần biểu diễn toàn review và dự đoán nhãn.
2. **Decoder-only:** prompt là prefix, mô hình sinh token tiếp theo.
3. **Encoder-decoder:** câu nguồn và câu đích tách biệt, target phụ thuộc source.
4. **Encoder-only:** mỗi token cần context trái/phải để gán nhãn.
5. **Encoder-decoder** là lựa chọn tự nhiên khi image encoder tạo source representation và text decoder sinh caption; decoder-only multimodal cũng có thể làm được nếu kiến trúc nhận visual tokens.

**Bài B:** Causal mask:

\[
\begin{bmatrix}
0&1&1&1\\
0&0&1&1\\
0&0&0&1\\
0&0&0&0
\end{bmatrix}.
\]

Token ở vị trí 2 được nhìn vị trí 1 và 2. Nếu không mask, vị trí train có thể nhìn token target tương lai, tạo leakage và loss không phản ánh next-token prediction khi inference.

**Bài C:** Decoder input là `[BOS, Tôi, học, Transformer]`; labels là `[Tôi, học, Transformer, EOS]`. Mỗi output tại vị trí \(t\) phải dự đoán token kế tiếp dựa trên prefix đã biết, không được nhìn chính target tương lai.

**Bài D:** \(d_k=128/4=32\). Q/K/V sau tách head có thể là `[B, h, T, d_k]` = `[8,4,20,32]` (nếu key/value cùng dimension). Sau concat và output projection, shape trở lại `[8,20,128]`.

**Bài E:** `tgt_mask` `[T,T]` chặn token đích tương lai; `src_key_padding_mask` `[B,S]` đánh dấu source PAD; `memory_key_padding_mask` `[B,S]` ngăn cross-attention đọc source PAD. Encoder source offline không cần causal mask vì toàn bộ source đã có trước khi sinh target.

**Bài F:** Các thành phần chính là encoder self-attention \(O(S^2)\), decoder self-attention \(O(T^2)\) và cross-attention \(O(ST)\), ngoài chi phí chiếu/FFN. Khi \(S\) tăng gấp đôi, encoder self-attention tăng xấp xỉ 4 lần; cross-attention tăng xấp xỉ 2 lần nếu \(T\) cố định. Decoder-only vẫn sinh tuần tự từng token; KV cache giảm tính toán lặp prefix nhưng mỗi token mới vẫn phải tính và attend tới cache ngày càng dài.

**Bài G:** Cần kiểm soát split/dữ liệu, tokenizer, source/target lengths, preprocessing, model scale, pretrained checkpoint, compute/tokens/steps, optimizer/scheduler và decoding. Báo ROUGE hoặc metric tóm tắt phù hợp, factuality/human evaluation nếu cần, và task success. Serving cần latency p50/p95, throughput, peak memory, tokens/second và cost/request. Validation loss pretraining phản ánh objective khác nhau giữa kiến trúc, không trực tiếp cho biết chất lượng tóm tắt cuối.

## 27. Ghi nhớ

- **Encoder-only** thường dùng bidirectional self-attention để xây biểu diễn cho toàn bộ input; phù hợp phân loại, token labeling và embedding.
- **Decoder-only** dùng causal self-attention để dự đoán token tiếp theo; phù hợp continuation, autoregressive generation và chat.
- **Encoder-decoder** kết hợp encoder đọc source, decoder causal đọc target prefix và cross-attention tới source memory; phù hợp dịch, tóm tắt và chuyển đổi chuỗi.
- **Causal mask** chặn token tương lai; **padding mask** bỏ PAD; **cross-attention** cho decoder đọc biểu diễn nguồn.
- Mục tiêu huấn luyện cần khớp kiến trúc: MLM/representation, causal next-token hoặc conditional sequence-to-sequence.
- Teacher forcing dịch phải target trong train; inference phải sinh từ token đã có, không đưa ground-truth target tương lai vào decoder.
- Positional information giúp Transformer biểu diễn thứ tự; pooling và task head phải phù hợp với tác vụ.
- Chi phí attention dense tăng theo bình phương độ dài chuỗi; decoder generation có tính tuần tự và KV cache giúp tránh tính lại prefix.
- So sánh công bằng cần kiểm soát dữ liệu, tokenizer, model scale, pretraining, compute, decoding và latency.

Ba kiểu kiến trúc Transformer khác nhau chủ yếu ở **luồng thông tin và cách tạo đầu ra**. Encoder-only xây biểu diễn để hiểu đầu vào; decoder-only dự đoán tiếp từ prefix; encoder-decoder dùng một chuỗi nguồn để điều kiện hóa chuỗi đích. Khi xác định đúng dữ liệu có sẵn, mục tiêu dự đoán và ràng buộc triển khai, việc chọn kiến trúc và thiết kế thí nghiệm sẽ rõ ràng hơn.
