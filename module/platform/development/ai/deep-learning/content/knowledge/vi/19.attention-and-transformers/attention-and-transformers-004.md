# Positional encoding, positional embedding và biểu diễn vị trí tương đối

Self-attention cho phép mỗi token trao đổi thông tin với các token khác, nhưng phép attention thuần túy không tự biết token nào đứng trước, token nào đứng sau hoặc hai token cách nhau bao xa. Nếu không đưa thông tin vị trí vào mô hình, một Transformer encoder dùng self-attention không mask có thể xử lý cùng một tập token theo cách không phân biệt thứ tự của chúng.

**Positional encoding** và **positional embedding** bổ sung thông tin về vị trí vào biểu diễn token hoặc vào phép tính attention. Có ba hướng thiết kế lớn:

- **Vị trí tuyệt đối (absolute position):** biểu diễn vị trí cụ thể của token, chẳng hạn vị trí 0, 1, 2, ...
- **Vị trí tương đối (relative position):** biểu diễn khoảng cách hoặc quan hệ thứ tự giữa hai vị trí.
- **Biến đổi phụ thuộc vị trí trong attention:** đưa vị trí vào query/key, attention logits hoặc value, thay vì chỉ cộng một vector vị trí vào embedding token.

Bài học thuộc chương **Attention và Transformer** trong module **AI_DEEP_LEARNING**. Nội dung giúp thiết kế, huấn luyện và đánh giá mạng nơ-ron cho văn bản, ảnh, âm thanh, chuỗi thời gian và đồ thị; đồng thời tạo cơ sở để so sánh cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm.

> **Điểm cần nhớ:** Self-attention cần một cơ chế biểu diễn thứ tự. Positional encoding tuyệt đối nói token đang ở vị trí nào; biểu diễn tương đối nói hai token liên hệ vị trí với nhau ra sao. Không có một phương pháp tốt nhất cho mọi độ dài chuỗi, kiến trúc và kiểu dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao self-attention thuần túy không tự mã hóa thứ tự chuỗi.
2. Phân biệt positional encoding, positional embedding, absolute position và relative position.
3. Viết công thức sinusoidal positional encoding và hiểu vai trò của các tần số.
4. Phân tích learned absolute positional embedding và giới hạn khi suy rộng sang chuỗi dài hơn lúc huấn luyện.
5. Mô tả relative position bias, relative key/value, RoPE và ALiBi.
6. Phân biệt cách đưa thông tin vị trí vào embedding, query/key, attention logits và value.
7. Thiết kế vị trí cho văn bản, chuỗi thời gian, ảnh 2D và dữ liệu nhiều chiều.
8. Xử lý padding, causal mask, cross-attention và vị trí khi dùng cache.
9. Viết ví dụ PyTorch cho sinusoidal encoding, learned embedding và relative bias.
10. Chọn phương pháp theo độ dài chuỗi, khả năng extrapolation, chi phí và mục tiêu ứng dụng.

## 2. Vì sao Transformer cần thông tin vị trí?

### 2.1. Self-attention thuần túy không phân biệt thứ tự theo cách ta mong muốn

Scaled dot-product attention:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(\frac{QK^\top}{\sqrt{d_k}}\right)V.
\]

Nếu đầu vào là một tập embedding token và ta hoán vị thứ tự token, các hàng tương ứng trong Q, K và V cũng bị hoán vị. Self-attention không mask sẽ hoán vị đầu ra theo cùng cách. Nói cách khác, phép toán này **permutation equivariant** theo các token: nó không tự biết một token là từ đầu câu hay cuối câu.

Điều đó gây vấn đề vì ý nghĩa phụ thuộc thứ tự:

- “chó đuổi mèo” và “mèo đuổi chó” có cùng token nhưng nghĩa khác;
- “không tốt” khác “tốt không” trong nhiều ngữ cảnh;
- một tín hiệu ở thời điểm trước có thể là nguyên nhân, còn tín hiệu ở thời điểm sau là kết quả.

Thông tin vị trí giúp mô hình học những quan hệ này.

### 2.2. Positional information được đưa vào ở đâu?

Có thể đưa thông tin vị trí vào nhiều nơi:

1. **Input representation:** cộng hoặc nối vector vị trí vào token embedding.
2. **Attention score:** cộng bias phụ thuộc khoảng cách vào logits \(QK^\top\).
3. **Query/key representation:** biến đổi Q và K theo vị trí, ví dụ Rotary Position Embedding.
4. **Value representation:** thêm vector tương đối vào phép tổng hợp value.
5. **Attention pattern/structure:** thiết kế mask hoặc cửa sổ attention theo quan hệ vị trí.

Các phương pháp này không tương đương hoàn toàn. Chúng tạo inductive bias khác nhau và có hành vi extrapolation khác nhau.

## 3. Thuật ngữ: encoding, embedding và position

Các tài liệu đôi khi dùng positional encoding và positional embedding thay thế nhau. Để diễn giải rõ trong bài này:

- **Positional encoding:** vector hoặc phép biến đổi mã hóa vị trí; có thể cố định bằng công thức.
- **Positional embedding:** vector vị trí được biểu diễn bằng tham số học được hoặc lookup table.
- **Absolute position:** mã hóa chỉ số vị trí cụ thể \(i\).
- **Relative position:** mã hóa hiệu vị trí \(i-j\), bucket khoảng cách hoặc quan hệ trước/sau.
- **Position bias:** một số hạng cộng vào attention score, phụ thuộc vị trí query và key.
- **Rotary position:** quay các cặp chiều của query/key theo góc phụ thuộc vị trí.

Trong thực tế, tên gọi không phải lúc nào cũng nhất quán. Khi đọc paper hoặc API, hãy kiểm tra công thức thực tế thay vì chỉ dựa vào từ “encoding” hay “embedding”.

## 4. Absolute positional encoding bằng sin và cos

Transformer ban đầu sử dụng positional encoding cố định gồm các hàm sin và cos ở nhiều tần số.

Với vị trí \(pos\) và chiều embedding \(i\):

\[
PE(pos,2i)=
\sin\left(
\frac{pos}{10000^{2i/d_{\mathrm{model}}}}
\right),
\]

\[
PE(pos,2i+1)=
\cos\left(
\frac{pos}{10000^{2i/d_{\mathrm{model}}}}
\right).
\]

Mỗi cặp chiều dùng một tần số khác nhau. Các chiều thấp thay đổi nhanh theo vị trí; các chiều cao thay đổi chậm hơn.

### 4.1. Cách kết hợp với token embedding

Nếu token embedding là \(E(x_{pos})\), input Transformer thường là:

\[
Z_{pos}=E(x_{pos})+PE(pos).
\]

Hai vector có cùng chiều \(d_{\mathrm{model}}\). Mô hình học cách sử dụng cả nội dung token và tín hiệu vị trí.

Có thể nhân embedding với \(\sqrt{d_{\mathrm{model}}}\) trước khi cộng PE, như một quy ước trong kiến trúc Transformer ban đầu. Các implementation hiện đại có thể dùng scale và normalization khác; cần kiểm tra config cụ thể.

### 4.2. Vì sao dùng nhiều tần số?

Một tần số đơn lẻ có thể lặp lại sau một chu kỳ, khiến nhiều vị trí xa nhau có cùng giá trị. Kết hợp nhiều tần số giúp tạo mã vị trí giàu thông tin hơn. Các cặp sin/cos còn có quan hệ biến đổi tuyến tính theo độ dịch, nên một mạng có thể học một số quan hệ khoảng cách từ biểu diễn tuyệt đối này.

Tuy vậy, sin/cos không tự bảo đảm mô hình hiểu mọi quan hệ tương đối. Mạng vẫn phải học cách khai thác các vector vị trí trong quá trình huấn luyện.

### 4.3. Ví dụ trực giác

Giả sử \(d_{\mathrm{model}}=4\). Ta có hai cặp tần số:

- chiều 0/1: tần số cao hơn;
- chiều 2/3: tần số thấp hơn.

Vị trí 0 có:

\[
PE(0)=[0,1,0,1].
\]

Ở vị trí khác, các giá trị sin/cos thay đổi. Vector vị trí được cộng vào embedding token nên cùng một từ ở vị trí khác nhau nhận biểu diễn đầu vào khác nhau.

## 5. Learned absolute positional embedding

Thay vì dùng công thức cố định, mô hình có thể học một bảng vector vị trí:

\[
P\in\mathbb R^{L_{\max}\times d_{\mathrm{model}}}.
\]

Với token ở vị trí \(pos\):

\[
Z_{pos}=E(x_{pos})+P_{pos}.
\]

Bảng P được tối ưu cùng các tham số khác bằng gradient descent.

### 5.1. Ưu điểm

- Dễ triển khai bằng embedding lookup.
- Mô hình có thể học biểu diễn vị trí phù hợp dữ liệu.
- Thường hiệu quả trong phạm vi độ dài đã huấn luyện.
- Không cần tính sin/cos ở runtime.

### 5.2. Hạn chế

- Bảng thường có giới hạn \(L_{\max}\).
- Vị trí vượt quá giới hạn không có embedding đã học.
- Nếu test dài hơn nhiều so với train, không có bảo đảm mô hình suy rộng tốt.
- Số tham số tăng theo \(L_{\max}d_{\mathrm{model}}\).

Có thể nội suy bảng vị trí trong một số kiến trúc, nhưng nội suy không bảo đảm giữ nguyên chất lượng và phải được đánh giá lại.

### 5.3. Khi nào phù hợp?

Learned absolute embedding phù hợp khi:

- Độ dài chuỗi tương đối ổn định;
- Phạm vi train và inference gần nhau;
- Muốn mô hình học trực tiếp vị trí quan trọng;
- Kiến trúc hoặc pretrained checkpoint đã dùng loại embedding này.

Không nên thay positional scheme của một pretrained Transformer tùy tiện mà không fine-tune hoặc kiểm tra tương thích.

## 6. Absolute và relative position khác nhau thế nào?

| Khía cạnh | Absolute position | Relative position |
|---|---|---|
| Mã hóa | Vị trí \(i\) | Khoảng cách/quan hệ \(i-j\) |
| Câu hỏi trả lời | Token đang ở đâu? | Hai token cách nhau thế nào? |
| Ví dụ | Vector cho vị trí 17 | Bias cho khoảng cách -3 |
| Thường dùng | Cộng vào embedding hoặc biến đổi Q/K | Bias attention, vector tương đối, RoPE |
| Suy rộng độ dài | Phụ thuộc cách thiết kế và train length | Một số phương pháp hỗ trợ tốt hơn, nhưng không tự bảo đảm |
| Phù hợp | Vị trí tuyệt đối có ý nghĩa | Quan hệ lân cận/thứ tự quan trọng |

Relative position thường hữu ích khi quan hệ giữa các token phụ thuộc khoảng cách hơn là chỉ số tuyệt đối. Ví dụ, một từ thường liên hệ mạnh với từ cách nó hai vị trí dù câu xuất hiện ở đầu hay cuối tài liệu.

## 7. Relative position bias trong attention

Một cách đơn giản là cộng bias theo khoảng cách vào attention logits:

\[
A_{ij}
=
\frac{q_i^\top k_j}{\sqrt{d_k}}
+b_{i-j}.
\]

Sau đó:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}(A)V.
\]

Ở đây \(b_{i-j}\) có thể là scalar dùng chung hoặc bias riêng theo từng attention head.

### 7.1. Bảng bias theo khoảng cách

Một bảng có thể lưu:

\[
B\in\mathbb R^{H\times(2K+1)}
\]

với \(H\) attention heads và khoảng cách được clip vào \([-K,K]\). Với khoảng cách lớn hơn K, mô hình dùng bucket biên.

Ví dụ:

- \(i-j=0\): query và key cùng vị trí;
- \(i-j=1\): key ở trước query một bước;
- \(i-j=-1\): key ở sau query một bước.

Cần thống nhất dấu của \(i-j\) hay \(j-i\) trong implementation. Hai quy ước có thể dùng được nhưng phải khớp khi huấn luyện và inference.

### 7.2. Bucket khoảng cách

Với chuỗi dài, có thể chia khoảng cách thành các bucket:

- Khoảng cách gần được chia chi tiết;
- Khoảng cách xa được gom vào bucket rộng hơn;
- Có thể dùng bucket riêng cho hướng trước/sau.

Cách này giảm số tham số và cho phép xử lý khoảng cách lớn hơn số bucket trực tiếp. T5 là một ví dụ nổi tiếng dùng relative position bias với bucket khoảng cách trong attention.

### 7.3. Relative bias trong ảnh

Với patch grid 2D, bias có thể phụ thuộc độ lệch theo chiều cao và chiều rộng:

\[
b_{\Delta h,\Delta w}.
\]

Hai patch cách nhau một ô theo chiều ngang có quan hệ khác hai patch cách nhau một ô theo chiều dọc nếu kiến trúc hoặc dữ liệu có cấu trúc hướng. Relative bias 2D được dùng trong nhiều Vision Transformer và mô hình attention trên lưới.

## 8. Relative position representations: thêm thông tin vào key và value

Một hướng khác là không chỉ cộng scalar bias vào score, mà thêm vector biểu diễn quan hệ vị trí vào phép tính attention.

Một dạng khái quát:

\[
e_{ij}
=
\frac{q_i^\top(k_j+a^K_{i-j})}{\sqrt{d_k}},
\]

\[
z_i
=
\sum_j \operatorname{softmax}(e_{ij})
(v_j+a^V_{i-j}).
\]

Trong đó:

- \(a^K_{i-j}\): vector vị trí tương đối ảnh hưởng đến score;
- \(a^V_{i-j}\): vector vị trí tương đối ảnh hưởng đến thông tin được tổng hợp.

Điểm khác với relative bias scalar là quan hệ vị trí có thể tương tác với query thông qua tích vô hướng và có thể đóng góp trực tiếp vào output value.

### 8.1. Khi nào dùng relative key/value?

Cách này hữu ích khi mô hình cần biểu diễn phong phú hơn về quan hệ vị trí, chẳng hạn cấu trúc cú pháp hoặc quan hệ cục bộ. Đổi lại, nó có thể làm implementation và memory phức tạp hơn, đặc biệt khi chuỗi dài.

Không phải mọi Transformer relative-position đều dùng cả key và value. Một số chỉ dùng bias scalar, một số dùng bucket, một số dùng rotary transformation.

## 9. Rotary Position Embedding (RoPE)

RoPE đưa vị trí vào query và key bằng cách quay các cặp chiều theo góc phụ thuộc vị trí.

Với mỗi cặp chiều, ở vị trí \(pos\), ta áp dụng ma trận quay:

\[
R(\theta_{pos})=
\begin{bmatrix}
\cos\theta_{pos}&-\sin\theta_{pos}\\
\sin\theta_{pos}&\cos\theta_{pos}
\end{bmatrix}.
\]

Query và key được biến đổi:

\[
q'_i=R_iq_i,\qquad k'_j=R_jk_j.
\]

Khi tính tích vô hướng:

\[
(q'_i)^\top k'_j
=q_i^\top R_i^\top R_jk_j.
\]

Vì phép quay có tính chất \(R_i^\top R_j=R_{j-i}\), score phụ thuộc vào chênh lệch vị trí tương đối \(j-i\), ngoài nội dung query/key.

### 9.1. Trực giác

RoPE không cộng một vector vị trí vào embedding token. Nó quay query và key theo vị trí, khiến quan hệ giữa hai vị trí xuất hiện trong phép dot product. Vì vậy, RoPE vừa dùng tọa độ vị trí tuyệt đối để tạo góc, vừa làm attention score mang cấu trúc phụ thuộc tương đối.

### 9.2. Ưu điểm và giới hạn

- Tích hợp tự nhiên vào attention Q/K.
- Không cần bảng embedding vị trí riêng theo từng vị trí.
- Thường thuận tiện cho autoregressive decoding và KV cache.
- Có thể hỗ trợ suy rộng độ dài tốt hơn một số learned absolute table trong một số thiết lập.

Tuy nhiên, RoPE không bảo đảm extrapolation vô hạn. Khi suy luận vượt xa độ dài huấn luyện, góc quay và phân bố attention có thể khác đáng kể. Một số mô hình dùng scaling/interpolation cho RoPE; phải giữ đúng cấu hình của checkpoint.

### 9.3. RoPE và KV cache

Trong autoregressive inference, key thường được cache sau khi áp RoPE theo vị trí tương ứng. Nếu nối thêm token, vị trí mới phải tiếp tục từ offset chính xác. Nếu reset position index hoặc áp RoPE hai lần cho key đã quay, kết quả sẽ sai.

## 10. ALiBi: Attention with Linear Biases

ALiBi thêm một bias tuyến tính theo khoảng cách vào attention logits. Với causal attention, một dạng thường gặp:

\[
A_{h,i,j}
=
\frac{q_{h,i}^{\top}k_{h,j}}{\sqrt{d_k}}
-m_h(i-j),\qquad j\le i.
\]

Trong đó \(m_h\) là slope dương riêng cho head h. Các key càng xa trong quá khứ bị trừ bias lớn hơn. Mỗi head có slope khác nhau để học các thang khoảng cách khác nhau.

### 10.1. Đặc điểm

- Không cần bảng vector vị trí tuyệt đối cho mọi token.
- Bias được tính trực tiếp từ khoảng cách.
- Cấu trúc đơn giản, có thể hỗ trợ inference với chuỗi dài hơn train trong một số thiết lập.
- Causal mask vẫn cần để cấm nhìn tương lai.

ALiBi được thiết kế đặc biệt cho attention nhân quả trong các mô hình ngôn ngữ; khi dùng cho encoder hai chiều hoặc dữ liệu 2D, cần một thiết kế bias phù hợp thay vì áp nguyên công thức causal.

## 11. So sánh các phương pháp vị trí phổ biến

| Phương pháp | Cách đưa vị trí vào | Tham số học được? | Điểm mạnh | Điểm cần lưu ý |
|---|---|---:|---|---|
| Sinusoidal absolute | Cộng vector sin/cos vào input | Không | Đơn giản, không cần bảng vị trí | Suy rộng không đồng nghĩa mô hình hiểu vị trí xa |
| Learned absolute | Cộng lookup embedding | Có | Linh hoạt trong train range | Giới hạn chiều dài/bảng |
| Relative scalar bias | Cộng bias theo \(i-j\) vào logits | Có thể có | Mã hóa khoảng cách trực tiếp | Cần bucket/clip và đúng mask |
| Relative key/value | Thêm vector tương đối vào K/V | Có | Quan hệ vị trí phong phú | Tốn bộ nhớ/implementation hơn |
| RoPE | Quay Q/K theo vị trí | Thường không có bảng position | Tạo tương tác phụ thuộc độ lệch | Cần xử lý scaling và cache nhất quán |
| ALiBi | Bias tuyến tính theo khoảng cách | Slope có thể cố định | Gọn, phù hợp causal LM | Bias tuyến tính có inductive bias riêng |

## 12. Vị trí trong Transformer encoder, decoder và cross-attention

### 12.1. Encoder self-attention

Encoder thường nhìn toàn bộ token nguồn. Positional information cho phép biểu diễn thứ tự trong câu/chuỗi. Nếu dùng padding, attention mask phải ngăn vị trí PAD được dùng làm key/value hợp lệ.

### 12.2. Decoder causal self-attention

Decoder autoregressive chỉ được nhìn token hiện tại và quá khứ. Với vị trí i, các key ở vị trí \(j>i\) bị mask:

\[
M_{ij}=
\begin{cases}
0,&j\le i,\\
-\infty,&j>i.
\end{cases}
\]

Bias vị trí được cộng vào logits, sau đó cộng mask. Causal mask và positional encoding giải quyết hai vấn đề khác nhau: mask giới hạn thông tin được nhìn thấy; positional method biểu diễn thứ tự/khoảng cách.

### 12.3. Cross-attention

Trong encoder-decoder Transformer:

- Query đến từ decoder;
- Key/value đến từ encoder.

Vị trí nguồn và vị trí đích thuộc hai hệ tọa độ khác nhau. Không được mặc định \(i-j\) giữa query và key là khoảng cách thời gian có ý nghĩa như self-attention trong cùng chuỗi. Nhiều kiến trúc mã hóa vị trí nguồn/đích riêng; cross-attention học căn chỉnh thông qua nội dung và vị trí đã mã hóa.

### 12.4. KV cache

Trong inference tự hồi quy, cache giữ key/value của token trước. Positional method phải sử dụng position index liên tục:

- Token đầu tiên có vị trí bắt đầu theo quy ước của model;
- Token mới dùng offset bằng số token đã cache;
- Khi dùng batch có prompt length khác nhau, offset phải đúng với từng chuỗi hoặc theo cách runtime quản lý padding;
- Không áp dụng positional transform lặp lại lên cache đã biến đổi.

## 13. Positional encoding cho ảnh 2D và video

### 13.1. 2D absolute position

Vision Transformer chia ảnh thành patch, flatten thành chuỗi token rồi đưa qua Transformer. Nếu chỉ flatten patch mà không mã hóa vị trí, mô hình mất thông tin patch nằm ở hàng/cột nào.

Một cách là dùng hai vector vị trí:

\[
PE(h,w)=PE_h(h)+PE_w(w).
\]

Hoặc học embedding 2D riêng cho từng vị trí patch:

\[
P\in\mathbb R^{H_p\times W_p\times d}.
\]

Có thể flatten bảng này cùng thứ tự flatten patch.

### 13.2. 2D relative position

Bias attention có thể phụ thuộc độ lệch:

\[
\Delta h=h_i-h_j,\qquad
\Delta w=w_i-w_j.
\]

Cách này giữ thông tin khoảng cách tương đối giữa các patch. Khi resize ảnh hoặc thay patch grid, learned absolute table có thể cần nội suy; relative bias cũng cần kiểm tra bucket/offset mới.

### 13.3. Video và dữ liệu không gian-thời gian

Video có ít nhất ba trục: thời gian, chiều cao và chiều rộng. Có thể tách vị trí thành:

\[
PE(t,h,w)=PE_t(t)+PE_h(h)+PE_w(w),
\]

hoặc học biểu diễn 3D/relative bias đa chiều. Nếu thời gian là nhân quả, attention mask phải ngăn frame tương lai trong tác vụ streaming. Spatial position không thay thế temporal position.

## 14. Positional representation cho chuỗi thời gian và dữ liệu không đều

### 14.1. Index position và timestamp

Với chuỗi cảm biến lấy mẫu đều, index \(t=0,1,2,\ldots\) có thể đại diện cho thời gian tương đối. Nhưng với dữ liệu lấy mẫu không đều, hai bước liên tiếp có thể cách nhau 1 giây hoặc 10 phút.

Khi đó, chỉ dùng index position có thể làm mất khoảng cách thời gian thực. Có thể bổ sung:

- Timestamp tuyệt đối;
- Time delta giữa hai quan sát;
- Calendar features như giờ, ngày, mùa;
- Relative time bias theo chênh lệch timestamp;
- Embedding của thời lượng kể từ sự kiện trước.

### 14.2. Thời gian tuần hoàn

Giờ trong ngày và ngày trong tuần có tính chu kỳ. Có thể mã hóa:

\[
\sin(2\pi t/P),\qquad
\cos(2\pi t/P)
\]

với chu kỳ P phù hợp. Ví dụ giờ trong ngày dùng P=24 nếu t tính theo giờ. Cặp sin/cos tránh điểm gián đoạn giữa cuối và đầu chu kỳ.

### 14.3. Không trộn vị trí với feature thời gian

Positional embedding mô tả vị trí/quan hệ thứ tự. Feature thời gian như nhiệt độ, timestamp, ngày lễ hoặc thời lượng là thông tin đầu vào khác. Một mô hình có thể dùng cả hai, nhưng cần phân biệt rõ để tránh vô tình làm rò rỉ target tương lai.

## 15. PyTorch: sinusoidal positional encoding

Ví dụ dưới đây tạo positional encoding cố định cho tensor batch-first có shape \((B,T,D)\). Buffer không được cập nhật bằng optimizer nhưng sẽ đi cùng model khi lưu state_dict.

~~~python
import math
import torch
import torch.nn as nn

class SinusoidalPositionalEncoding(nn.Module):
    def __init__(self, d_model, max_len=4096):
        super().__init__()
        position = torch.arange(max_len, dtype=torch.float32).unsqueeze(1)
        div_term = torch.exp(
            torch.arange(0, d_model, 2, dtype=torch.float32)
            * (-math.log(10000.0) / d_model)
        )

        pe = torch.zeros(max_len, d_model)
        pe[:, 0::2] = torch.sin(position * div_term)

        # Xử lý cả d_model chẵn và lẻ.
        odd_width = pe[:, 1::2].shape[1]
        pe[:, 1::2] = torch.cos(
            position * div_term[:odd_width]
        )

        self.register_buffer("pe", pe.unsqueeze(0))

    def forward(self, x, offset=0):
        # x: (batch, sequence_length, d_model)
        length = x.size(1)
        end = offset + length
        if end > self.pe.size(1):
            raise ValueError("Sequence exceeds configured max_len")
        return x + self.pe[:, offset:end].to(dtype=x.dtype)

x = torch.randn(2, 100, 64)
position = SinusoidalPositionalEncoding(d_model=64, max_len=512)
z = position(x)
print(z.shape)  # (2, 100, 64)
~~~

Tham số offset hữu ích khi xử lý đoạn tiếp nối hoặc cache. Với model lớn, có thể tạo PE theo chiều dài cần dùng thay vì lưu bảng quá lớn; cần giữ đúng công thức và dtype.

## 16. PyTorch: learned absolute positional embedding

~~~python
import torch
import torch.nn as nn

class LearnedPositionEmbedding(nn.Module):
    def __init__(self, max_len, d_model):
        super().__init__()
        self.position = nn.Embedding(max_len, d_model)

    def forward(self, token_embeddings, position_ids=None):
        batch_size, seq_len, _ = token_embeddings.shape

        if position_ids is None:
            position_ids = torch.arange(
                seq_len, device=token_embeddings.device
            ).unsqueeze(0).expand(batch_size, -1)

        position_vectors = self.position(position_ids)
        return token_embeddings + position_vectors

tokens = torch.randn(4, 128, 256)
position = LearnedPositionEmbedding(max_len=512, d_model=256)
hidden = position(tokens)
print(hidden.shape)  # (4, 128, 256)
~~~

Trong code thực tế, position_ids phải phản ánh offset đúng khi dùng cache hoặc packed segments. Nếu position index vượt max_len, embedding lookup sẽ lỗi; không tự clamp về vị trí cuối vì điều đó làm nhiều token xa nhau dùng chung một vector mà không có chủ đích.

## 17. PyTorch: relative position bias theo khoảng cách

Ví dụ sau dùng bảng bias theo khoảng cách tương đối đã clip vào một phạm vi hữu hạn. Output có shape \((1,H,T,T)\), có thể cộng vào attention logits.

~~~python
import torch
import torch.nn as nn

class RelativePositionBias(nn.Module):
    def __init__(self, num_heads, max_distance=32):
        super().__init__()
        self.max_distance = max_distance
        self.bias = nn.Embedding(2 * max_distance + 1, num_heads)

    def forward(self, seq_len, device=None):
        positions = torch.arange(seq_len, device=device)
        # relative[i,j] = i - j
        relative = positions[:, None] - positions[None, :]
        relative = relative.clamp(
            -self.max_distance,
            self.max_distance,
        )
        indices = relative + self.max_distance

        # (T,T,H) -> (1,H,T,T)
        values = self.bias(indices)
        return values.permute(2, 0, 1).unsqueeze(0)

bias_layer = RelativePositionBias(num_heads=8, max_distance=16)
bias = bias_layer(seq_len=20)
print(bias.shape)  # (1, 8, 20, 20)
~~~

Đây là relative bias đơn giản với khoảng cách nguyên và clipping. Các mô hình thực tế có thể dùng logarithmic buckets, tách hướng trước/sau, hoặc bias 2D. Với causal decoder, causal mask vẫn phải được cộng riêng để cấm nhìn tương lai.

## 18. PyTorch: minh họa Rotary Position Embedding

Đoạn code sau áp RoPE cho query/key có shape \((B,H,T,D)\), với D chẵn. Đây là minh họa cho cách quay các cặp chiều theo vị trí; các model production có thể dùng layout, scaling và cache policy khác.

~~~python
import torch

def rotate_half(x):
    half = x.size(-1) // 2
    x1, x2 = x[..., :half], x[..., half:]
    return torch.cat((-x2, x1), dim=-1)

def apply_rope(q, k, position_ids=None, base=10000.0):
    # q, k: (B, heads, T, head_dim), head_dim phải chẵn.
    batch, heads, seq_len, head_dim = q.shape
    if head_dim % 2 != 0:
        raise ValueError("RoPE requires an even head_dim")

    device = q.device
    if position_ids is None:
        position_ids = torch.arange(seq_len, device=device)
    position_ids = position_ids.to(device=device, dtype=torch.float32)

    inv_freq = 1.0 / (
        base ** (
            torch.arange(0, head_dim, 2, device=device).float()
            / head_dim
        )
    )
    freqs = torch.outer(position_ids, inv_freq)
    angles = torch.cat((freqs, freqs), dim=-1)

    cos = angles.cos()[None, None, :, :].to(dtype=q.dtype)
    sin = angles.sin()[None, None, :, :].to(dtype=q.dtype)

    q_rot = q * cos + rotate_half(q) * sin
    k_rot = k * cos + rotate_half(k) * sin
    return q_rot, k_rot

q = torch.randn(2, 4, 16, 32)
k = torch.randn(2, 4, 16, 32)
q_rot, k_rot = apply_rope(q, k)
print(q_rot.shape, k_rot.shape)
~~~

Code dùng biến thể split-half của rotate_half. Không trộn code này với implementation interleaved-pair mà không chuyển đổi quy ước. Với KV cache, position_ids của token mới phải bắt đầu từ vị trí tiếp theo, và key đã quay không được quay lần nữa.

## 19. TensorFlow/Keras: cộng positional embedding

Một lớp Keras đơn giản có thể học bảng vị trí và cộng vào token embeddings:

~~~python
import tensorflow as tf

class LearnedPositionEmbedding(tf.keras.layers.Layer):
    def __init__(self, max_len, d_model, **kwargs):
        super().__init__(**kwargs)
        self.max_len = max_len
        self.position_embedding = tf.keras.layers.Embedding(
            input_dim=max_len,
            output_dim=d_model,
        )

    def call(self, token_embeddings):
        seq_len = tf.shape(token_embeddings)[1]
        positions = tf.range(start=0, limit=seq_len, delta=1)
        position_vectors = self.position_embedding(positions)
        return token_embeddings + position_vectors[tf.newaxis, :, :]

batch_size, seq_len, d_model = 2, 40, 128
x = tf.random.normal((batch_size, seq_len, d_model))
position_layer = LearnedPositionEmbedding(256, d_model)
y = position_layer(x)
print(y.shape)  # (2, 40, 128)
~~~

Lớp minh họa này giả định mọi chuỗi dùng cùng position index bắt đầu từ 0. Với padding, packed sequences hoặc cache offset khác nhau trong batch, cần truyền position_ids tường minh và broadcast đúng shape.

## 20. Padding, causal mask và vị trí là ba việc riêng

Một lỗi phổ biến là coi positional encoding có thể thay thế attention mask. Thực tế:

- Positional encoding cho biết thứ tự hoặc quan hệ vị trí.
- Padding mask ngăn mô hình dùng token PAD như nội dung hợp lệ.
- Causal mask ngăn decoder truy cập vị trí tương lai.

Trong scaled dot-product attention, có thể viết:

\[
A=\frac{QK^\top}{\sqrt{d_k}}+B_{\mathrm{pos}}+M,
\]

trong đó \(B_{\mathrm{pos}}\) là positional bias nếu phương pháp dùng, còn \(M\) là attention mask với giá trị 0 cho vị trí được phép và \(-\infty\) cho vị trí bị cấm (theo quy ước additive mask).

Không phải API nào cũng dùng cùng quy ước boolean mask. Một số API dùng True để chỉ vị trí bị mask; một số API dùng True để chỉ vị trí được giữ. Luôn kiểm tra tài liệu và thử một tensor nhỏ.

## 21. Chọn positional method theo bài toán

| Điều kiện | Phương pháp có thể cân nhắc | Lý do |
|---|---|---|
| Chuỗi ngắn, độ dài cố định | Learned absolute | Đơn giản, linh hoạt trong phạm vi train |
| Cần baseline cố định, không thêm tham số | Sinusoidal | Dễ tái tạo và không cần bảng học |
| Quan hệ khoảng cách quan trọng | Relative bias/key-value | Mã hóa quan hệ giữa cặp vị trí |
| Autoregressive language model | RoPE hoặc ALiBi tùy model | Tích hợp với causal attention và cache |
| Vision patch grid 2D | 2D absolute hoặc relative bias | Bảo toàn quan hệ hàng/cột |
| Chuỗi thời gian không đều | Timestamp/time-delta encoding và relative time bias | Index đơn thuần không biểu diễn khoảng cách thực |
| Inference dài hơn train | Relative/RoPE/ALiBi có thể là ứng viên | Vẫn cần đánh giá extrapolation thực tế |

Đây là gợi ý lựa chọn, không phải quy tắc cứng. Một checkpoint pretrained phải giữ positional scheme và preprocessing tương thích; thay đổi vị trí có thể yêu cầu fine-tune đáng kể.

## 22. Đánh giá khả năng suy rộng độ dài

Một positional method có công thức xác định cho mọi vị trí không đồng nghĩa model đã học tốt ở mọi độ dài. Cần tách:

- **Encoding range:** phương pháp có tạo được vector/bias cho vị trí mới hay không.
- **Training range:** độ dài mô hình đã thấy trong huấn luyện.
- **Context limit:** giới hạn kỹ thuật của model/runtime.
- **Generalization:** chất lượng thực tế khi test dài hơn train.

### 22.1. Thiết kế kiểm tra extrapolation

Có thể tạo các nhóm test theo độ dài:

- Trong phạm vi train;
- Gần giới hạn train;
- Dài hơn train một mức;
- Dài hơn đáng kể (nếu ứng dụng yêu cầu).

Báo metric theo từng nhóm độ dài, latency, memory và tỷ lệ lỗi. Không chỉ báo metric gộp vì nhóm chuỗi ngắn có thể che sự suy giảm trên chuỗi dài.

### 22.2. Nội suy hoặc scaling

Một số cách mở rộng:

- Nội suy learned absolute position table;
- Scaling vị trí hoặc tần số RoPE;
- Điều chỉnh base/frequency;
- Thay đổi attention window hoặc blockwise attention.

Mỗi cách thay đổi phân phối attention mà model gặp. Phải dùng đúng phương pháp tương ứng với checkpoint và benchmark lại, không coi đây là phép biến đổi vô hại.

## 23. Các lỗi thường gặp

1. **Dùng self-attention mà không có positional signal:** mô hình thiếu thông tin thứ tự trong tác vụ cần thứ tự.
2. **Nhầm absolute với relative position:** một vector chỉ số vị trí khác một bias theo khoảng cách giữa cặp token.
3. **Cộng positional embedding sai chiều:** token embedding và position vector phải có chiều tương thích.
4. **Dùng learned position table vượt max_len:** gây lỗi lookup hoặc clamp vị trí không có chủ đích.
5. **Coi sinusoidal encoding bảo đảm extrapolation:** model vẫn có thể không tổng quát hóa tốt.
6. **Đảo dấu relative distance:** bias có thể ưu tiên nhầm token trước và token sau.
7. **Cộng position bias sau softmax:** bias attention thông thường phải được cộng vào logits trước softmax.
8. **Dùng position encoding thay causal mask:** positional signal không cấm truy cập tương lai.
9. **Mask PAD sai quy ước API:** mô hình có thể nhìn token padding hoặc che mất token hợp lệ.
10. **Reset position index khi nối KV cache:** token mới nhận vị trí sai.
11. **Áp RoPE hai lần lên key đã cache:** làm sai query-key phase relationship.
12. **Trộn hai layout RoPE:** split-half và interleaved-pair không thể dùng lẫn tùy tiện.
13. **Dùng index thay timestamp cho chuỗi lấy mẫu không đều:** khoảng cách thời gian thực bị mất.
14. **Flatten patch ảnh nhưng bỏ 2D structure:** mô hình không biết quan hệ hàng/cột nếu không có positional mechanism phù hợp.
15. **So sánh positional methods với context length khác nhau:** benchmark không còn cùng điều kiện.
16. **Thay positional scheme của pretrained model mà không fine-tune:** biểu diễn đầu vào thay đổi và chất lượng có thể giảm.

## 24. Bài tập thực hành

### Bài 1 — Permutation equivariance

Giải thích vì sao self-attention không mask, khi hoán vị thứ tự token đầu vào, đầu ra cũng bị hoán vị tương ứng. Điều đó khác với việc mô hình hiểu quan hệ “trước/sau” như thế nào? Positional encoding giải quyết phần thiếu nào?

### Bài 2 — Sinusoidal encoding

Với \(d_{\mathrm{model}}=4\), hãy viết công thức cho bốn thành phần positional encoding tại vị trí \(pos\). Tính vector tại \(pos=0\). Vì sao các chiều dùng tần số khác nhau?

### Bài 3 — Learned absolute position

Một model học positional embedding với max_len=512 nhưng production có thể nhận chuỗi dài 700 token.

1. Vấn đề gì xảy ra nếu không xử lý?
2. Nêu hai cách mở rộng có thể khảo sát.
3. Vì sao cần đánh giá lại thay vì mặc định chất lượng không đổi?

### Bài 4 — Relative bias

Cho attention score nội dung \(q_i^\top k_j/\sqrt{d_k}=1{,}2\). Bias theo khoảng cách cho key gần là 0,3 và key xa là -0,4.

1. Logit trước softmax của hai key là bao nhiêu?
2. Bias ảnh hưởng xác suất attention theo hướng nào?
3. Vì sao bias phải cộng trước softmax?

### Bài 5 — RoPE

Mô tả vì sao khi quay query ở vị trí i và key ở vị trí j, tích vô hướng phụ thuộc vào độ lệch giữa i và j. Trong KV cache, vì sao phải giữ position offset chính xác?

### Bài 6 — Chọn positional method

Đề xuất positional scheme cho:
1. Phân loại câu có độ dài tối đa 128 token.
2. Causal language model cần cache và có thể mở rộng context.
3. Vision Transformer với patch grid 14×14.
4. Chuỗi cảm biến lấy mẫu không đều theo timestamp.

Nêu trade-off và phép thử cần thực hiện.

### Bài 7 — Phân biệt ba loại mask

Một batch decoder có token thật, PAD ở cuối và phải sinh autoregressive. Hãy giải thích padding mask, causal mask và loss mask loại bỏ phần nào. Nếu chỉ dùng positional encoding thì điều gì vẫn chưa được bảo đảm?

### Bài 8 — Thiết kế benchmark extrapolation

Model được train với chuỗi dài tối đa 1.024 token. Ứng dụng yêu cầu 2.048 token. Thiết kế các nhóm độ dài validation/test và metric cần báo để đánh giá khả năng mở rộng. Nêu cách tránh dùng test để điều chỉnh positional scaling.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Khi hoán vị token, Q/K/V cũng hoán vị theo; attention score và weighted sum đổi hàng/cột tương ứng nên output hoán vị theo. Phép toán không tự gắn ý nghĩa “vị trí 1 đứng trước vị trí 2”. Positional signal cung cấp chỉ số hoặc quan hệ vị trí để mô hình phân biệt thứ tự.

**Bài 2.** Với \(d=4\), hai cặp chiều có mẫu số tần số tương ứng \(10000^0\) và \(10000^{2/4}=100\). Do đó:
\[
PE(pos)=
[\sin(pos),\cos(pos),\sin(pos/100),\cos(pos/100)].
\]
Tại \(pos=0\), vector là \([0,1,0,1]\). Nhiều tần số giúp mã hóa thay đổi vị trí ở các thang khác nhau.

**Bài 3.** Position index 512–699 không có hàng trong bảng nên lookup vượt giới hạn. Có thể nội suy bảng vị trí hoặc thay bằng/điều chỉnh một positional method hỗ trợ độ dài mới, nhưng việc thay đổi cần fine-tune/validation. Chất lượng có thể giảm vì model chưa học attention patterns ở độ dài đó.

**Bài 4.** Logit key gần \(=1,2+0,3=1,5\); key xa \(=1,2-0,4=0,8\). Sau softmax, key gần nhận xác suất tương đối cao hơn. Cộng trước softmax vì bias điều chỉnh logits trước khi chuẩn hóa phân phối; cộng sau softmax không còn là cùng phép toán và có thể phá chuẩn hóa.

**Bài 5.** Tính chất của phép quay cho \(R_i^\top R_j=R_{j-i}\), vì vậy dot product sau quay chứa phép biến đổi theo độ lệch tương đối. KV cache giữ key đã gắn vị trí; nếu token mới dùng offset sai hoặc key bị quay lần hai, tương quan pha giữa query và key không còn đúng.

**Bài 6.**
- Câu tối đa 128 token: learned absolute hoặc sinusoidal đều là ứng viên; so sánh validation, số tham số và độ ổn định.
- Causal LM: dùng scheme theo checkpoint như RoPE/ALiBi, giữ causal mask và kiểm tra KV cache/long-context.
- Vision 14×14: 2D absolute hoặc relative bias theo \(\Delta h,\Delta w\); đánh giá khi đổi resolution/patch grid.
- Sensor không đều: timestamp/time-delta embedding hoặc relative time bias; split theo thời gian và đo theo khoảng cách lấy mẫu.

**Bài 7.** Padding mask chặn PAD khỏi attention; causal mask chặn token tương lai; loss mask bỏ PAD/ignore positions khỏi loss. Positional encoding chỉ biểu diễn vị trí, không tự cấm nhìn tương lai hay loại PAD khỏi attention/loss.

**Bài 8.** Có thể báo các nhóm ≤512, 513–1.024, 1.025–1.536 và 1.537–2.048 token; đo task metric theo độ dài, latency, peak memory và tỷ lệ truncation/OOM. Chọn scaling trên train/validation, khóa cấu hình trước khi chạy test; nếu test đã dùng để điều chỉnh thì cần test độc lập mới để báo kết quả cuối.

</details>

## 25. Checklist triển khai positional information

**Thiết kế biểu diễn**

- [ ] Xác định tác vụ có cần thứ tự tuyệt đối, khoảng cách tương đối hay cả hai.
- [ ] Chọn absolute, relative bias/key-value, RoPE hoặc ALiBi theo kiến trúc.
- [ ] Với ảnh/video, xác định position 1D, 2D hay 3D.
- [ ] Với chuỗi không đều, phân biệt index với timestamp/time delta.

**Tích hợp attention**

- [ ] Position dimension và token embedding dimension tương thích.
- [ ] Relative distance sign convention nhất quán.
- [ ] Position bias được cộng trước softmax.
- [ ] Padding mask và causal mask được áp dụng riêng.
- [ ] Cross-attention dùng đúng hệ tọa độ nguồn/đích.
- [ ] KV cache giữ position offset và không áp positional transform hai lần.

**Đánh giá**

- [ ] Ghi training max length và inference context limit.
- [ ] Đánh giá theo nhóm độ dài, không chỉ metric gộp.
- [ ] Kiểm tra extrapolation với độ dài production.
- [ ] Benchmark latency/memory của positional scheme.
- [ ] Giữ test độc lập khi điều chỉnh scaling/interpolation.
- [ ] Lưu config, tokenizer/patch size, positional scheme và model revision.

Positional encoding, positional embedding và biểu diễn vị trí tương đối giúp Transformer xử lý thứ tự và khoảng cách giữa các phần tử. Sinusoidal và learned embedding bổ sung vị trí tuyệt đối; relative bias, relative key/value, RoPE và ALiBi đưa quan hệ vị trí vào phép attention theo những cách khác nhau. Lựa chọn đúng cần dựa trên cấu trúc dữ liệu, độ dài chuỗi, cách suy luận và kết quả đo trên bài toán mục tiêu trong **AI_DEEP_LEARNING**.

