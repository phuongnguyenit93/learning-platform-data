# Chọn hàm kích hoạt theo kiến trúc và nhiệm vụ

Một mạng nơ-ron nhiều lớp chỉ trở thành mô hình phi tuyến khi giữa các phép biến đổi có những **hàm kích hoạt** (*activation functions*) phù hợp. Lựa chọn hàm kích hoạt ảnh hưởng đến khả năng biểu diễn, dòng gradient, tốc độ hội tụ, độ ổn định số học, chi phí tính toán và ý nghĩa của dự đoán. Không có một hàm kích hoạt tối ưu cho mọi bài toán.

Bài thuộc chương **Kích hoạt và khởi tạo** của mô-đun **AI_DEEP_LEARNING**, có mục tiêu thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, phương pháp học biểu diễn và tối ưu thông qua thực nghiệm. Bài tập trung vào cách **chọn activation cho lớp ẩn và lớp đầu ra dựa trên kiến trúc, mục đích và đặc tính dữ liệu**, cùng các điều kiện khởi tạo và kiểm chứng đi kèm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của phi tuyến và lý do gradient có thể biến mất, bùng nổ hoặc bằng 0 trong một số vùng của hàm kích hoạt.
2. So sánh ReLU, Leaky ReLU, PReLU, ELU, SELU, tanh, sigmoid, GELU, SiLU và Softplus theo công thức, đạo hàm, chi phí và giới hạn.
3. Đề xuất activation phù hợp với **MLP, CNN/ResNet, Transformer, RNN/LSTM/GRU, mô hình chuỗi thời gian và GNN**.
4. Phân biệt **activation lớp ẩn** với **ràng buộc đầu ra** trong phân loại, hồi quy, dự báo và mô hình sinh.
5. Kết hợp activation với khởi tạo trọng số, normalization và thiết kế residual; đánh giá lựa chọn qua thí nghiệm kiểm soát được.

## 2. Vì sao cần hàm kích hoạt?

Một lớp tuyến tính/affine tính:

$$
z^{(\ell)}=W^{(\ell)}h^{(\ell-1)}+b^{(\ell)},\qquad
h^{(\ell)}=\phi\!\left(z^{(\ell)}\right).
$$

Trong đó $h^{(0)}=x$ là đầu vào và $\phi$ thường tác động theo từng phần tử tensor. Nếu mọi $\phi$ đều là hàm đồng nhất $\phi(z)=z$, hợp thành nhiều lớp affine vẫn chỉ là **một phép biến đổi affine**:

$$
W_2(W_1x+b_1)+b_2=(W_2W_1)x+(W_2b_1+b_2).
$$

Vì thế, việc chồng nhiều lớp tuyến tính không tự tạo được ranh giới quyết định phi tuyến. Activation đưa vào khả năng biểu diễn quan hệ phức tạp hơn, chẳng hạn ranh giới nhận diện hình ảnh, mô hình hóa sự kiện âm thanh, tương tác giữa token hay nút trên đồ thị.

Tuy nhiên, phi tuyến cũng ảnh hưởng trực tiếp đến lan truyền ngược. Với lớp dùng activation theo từng phần tử, Jacobian từ $h^{(\ell-1)}$ đến $h^{(\ell)}$ có dạng:

$$
\frac{\partial h^{(\ell)}}{\partial h^{(\ell-1)}}
=\operatorname{diag}\!\big(\phi'(z^{(\ell)})\big)\,W^{(\ell)}.
$$

Gradient của mạng sâu liên quan đến tích nhiều Jacobian. Nếu các đạo hàm, cùng với ma trận trọng số, liên tục làm giảm độ lớn vector gradient, xuất hiện **vanishing gradients**; nếu liên tục khuếch đại, xuất hiện **exploding gradients**. Không thể quy tất cả hiện tượng này riêng cho activation: trọng số, normalization, residual, kiến trúc và độ dài chuỗi cũng ảnh hưởng.

### Hai câu hỏi khác nhau trước khi chọn hàm

- **Lớp ẩn:** hàm nào giúp truyền tín hiệu/gradient và học biểu diễn hiệu quả trên kiến trúc đang dùng?
- **Lớp đầu ra:** miền giá trị và ý nghĩa dự đoán là gì — logit, xác suất, số thực không giới hạn, giá trị dương, giá trị trong một khoảng hay phân phối?

Một mạng hoàn toàn có thể dùng **GELU ở lớp ẩn** nhưng **không đặt activation ở lớp cuối** khi đầu cuối là logits cho cross-entropy. Việc dùng cùng một activation cho toàn bộ mạng không phải yêu cầu thiết kế.

## 3. Các hàm kích hoạt chính và cách đọc đạo hàm

Các công thức dưới đây áp dụng cho một giá trị vô hướng $z$. Với tensor, những hàm này thường được tính theo từng phần tử. Ký hiệu $\sigma(z)=1/(1+e^{-z})$, $\Phi(z)$ là hàm phân phối tích lũy của chuẩn tắc.

| Hàm | Công thức | Miền giá trị | Đặc điểm cần nhớ |
| --- | --- | --- | --- |
| **ReLU** | $\max(0,z)$ | $[0,\infty)$ | Đơn giản, nhanh; gradient bằng 0 ở nhánh âm. |
| **Leaky ReLU** | $\max(z,az)$ với $0<a<1$ | $\mathbb R$ | Có độ dốc nhỏ $a$ ở nhánh âm. |
| **PReLU** | $z$ nếu $z\ge0$, $az$ nếu $z<0$; $a$ được học | Thường $\mathbb R$ | Học độ dốc nhánh âm; thêm tham số. |
| **ELU** | $z$ nếu $z>0$, $a(e^z-1)$ nếu $z\le0$ | $(-a,\infty)$ nếu $a>0$ | Âm trơn và bão hòa về $-a$. |
| **SELU** | $\lambda\,\operatorname{ELU}_{\alpha}(z)$ với hằng số đặc biệt | Xấp xỉ $(-1.758,\infty)$ | Hướng tới tự chuẩn hóa khi đáp ứng điều kiện kiến trúc/khởi tạo. |
| **tanh** | $\tanh(z)$ | $(-1,1)$ | Đầu ra quanh 0; bão hòa ở hai đầu. |
| **sigmoid** | $1/(1+e^{-z})$ | $(0,1)$ | Hữu ích cho cổng và xác suất nhị phân; dễ bão hòa. |
| **GELU** | $z\,\Phi(z)$ | Không bị chặn; có giá trị âm | Mượt, thường gặp trong Transformer. |
| **SiLU/Swish** | $z\,\sigma(z)$ | Không bị chặn trên; có giá trị âm | Mượt, được dùng trong một số CNN và mạng dùng cổng. |
| **Softplus** | $\log(1+e^z)$ | $(0,\infty)$ | Trơn, phù hợp khi cần giá trị đầu ra dương. |

**Lưu ý về PReLU:** vì độ dốc $a$ là tham số học được và không bị giới hạn bắt buộc trong $(0,1)$, miền giá trị và dáng hàm thực tế phụ thuộc tham số sau huấn luyện; hàng trên mô tả trường hợp thường gặp khi khởi tạo với $a$ nhỏ dương.

### ReLU: baseline đơn giản cho nhiều mạng truyền thẳng và CNN

$$
\operatorname{ReLU}(z)=
\begin{cases}
0,&z<0,\\
z,&z\ge0.
\end{cases}
\qquad
\operatorname{ReLU}'(z)=
\begin{cases}
0,&z<0,\\
1,&z>0.
\end{cases}
$$

Tại $z=0$, đạo hàm cổ điển không tồn tại; nhiều thư viện, trong đó có PyTorch, chọn đạo hàm bằng $0$ cho điểm này trong cơ chế autodiff.

**Ưu điểm:** tính nhanh, không bão hòa ở nhánh dương, thường kết hợp tốt với khởi tạo He/Kaiming và thiết kế CNN/MLP phổ biến. **Giới hạn:** một neuron có tiền kích hoạt luôn âm trên dữ liệu có thể không nhận được gradient qua ReLU và không phục hồi bằng cập nhật thông thường; hiện tượng này thường gọi là *dying ReLU*. Tốc độ học quá cao, bias không phù hợp và dữ liệu lệch thang đo có thể làm tăng nguy cơ.

**Ví dụ tính tay:** $h=\operatorname{ReLU}(wx+b)$ với $x=1,w=-2,b=1$ cho $z=-1,h=0$. Đạo hàm $\partial h/\partial w=0$. Thay ReLU bằng Leaky ReLU với $a=0.1$ cho $h=-0.1$ và $\partial h/\partial w=0.1$. Điều này minh họa nhánh âm còn truyền gradient, **không bảo đảm** Leaky ReLU luôn tốt hơn trên mọi bài toán.

### Leaky ReLU và PReLU: khi cần gradient ở nhánh âm

Với Leaky ReLU:

$$
\phi(z)=
\begin{cases}
z,&z\ge0,\\
az,&z<0,
\end{cases}
\qquad
\phi'(z)=
\begin{cases}
1,&z>0,\\
a,&z<0.
\end{cases}
$$

Thường dùng một $a$ nhỏ dương như $0.01$ hoặc $0.1$ và xem đó là **siêu tham số**. PReLU học $a$ từ dữ liệu, có thể dùng chung theo lớp hoặc học theo kênh, nhưng tạo thêm bậc tự do và cần theo dõi biến thiên tham số. Với cả hai, phải cân nhắc hệ số khởi tạo theo độ dốc nhánh âm.

### tanh và sigmoid: hữu ích cho trạng thái có biên và cổng điều khiển

$$
\frac{d}{dz}\tanh(z)=1-\tanh^2(z),
\qquad
\frac{d}{dz}\sigma(z)=\sigma(z)\big(1-\sigma(z)\big).
$$

tanh tạo giá trị trong $(-1,1)$ và đối xứng qua 0; sigmoid trong $(0,1)$. Khi $|z|$ lớn, cả hai có đạo hàm rất nhỏ, gây khó khăn cho lan truyền gradient qua nhiều lớp liên tiếp nếu không có cơ chế bảo vệ.

Điều đó **không** có nghĩa phải loại bỏ tanh/sigmoid khỏi mạng hiện đại. Trong LSTM/GRU, sigmoid được dùng cho **cổng** quyết định tỷ lệ thông tin giữ/bỏ; tanh dùng để tạo **trạng thái ứng viên hoặc tín hiệu có biên**. Ở đây tính chất nằm trong $(0,1)$ hoặc $(-1,1)$ là một phần của ngữ nghĩa kiến trúc, nên thay tùy tiện bằng ReLU có thể phá hỏng hành vi cổng.

### GELU và SiLU: phi tuyến mượt

$$
\operatorname{GELU}(z)=z\Phi(z),\qquad
\operatorname{SiLU}(z)=z\sigma(z).
$$

Cả hai đều cho giá trị âm ở một vùng đầu vào âm và tăng gần tuyến tính ở phía dương lớn. Không giống ReLU, chúng có đạo hàm liên tục; **GELU/SiLU không đơn điệu trên toàn trục số** và có thể có đạo hàm âm ở một số điểm. Tính mượt có thể hữu ích cho tối ưu nhưng không phải bằng chứng tự động cho kết quả tốt hơn.

Đạo hàm SiLU có thể viết:

$$
\operatorname{SiLU}'(z)
=\sigma(z)\left[1+z\big(1-\sigma(z)\big)\right].
$$

GELU thường xuất hiện trong các khối feed-forward của Transformer; SiLU được dùng trong một số CNN hiện đại và cấu trúc gated như SwiGLU. So với ReLU, chúng có thể tốn phép tính hơn và hiệu quả thực tế tùy kernel, phần cứng, độ chính xác số và khả năng hợp nhất toán tử.

### ELU, SELU và Softplus: chọn khi có mục tiêu rõ

ELU cho giá trị âm trơn, có thể giúp tín hiệu có trung bình gần 0 hơn trong một số trường hợp, nhưng nhánh âm vẫn bão hòa. SELU sử dụng các hằng số xấp xỉ $\alpha=1.6733$ và $\lambda=1.0507$; tính **self-normalizing** chỉ được kỳ vọng khi đáp ứng điều kiện về cấu trúc, khởi tạo, phân bố đầu vào và dropout tương thích, chứ không phải cam kết áp dụng cho mọi mạng.

Softplus là phiên bản mượt của chức năng tạo giá trị dương:

$$
\operatorname{Softplus}(z)=\log(1+e^z),\qquad
\operatorname{Softplus}'(z)=\sigma(z).
$$

Softplus thích hợp khi **đầu ra buộc phải dương**, chẳng hạn tham số scale hoặc phương sai (thường cộng thêm $\varepsilon$ để tránh giá trị quá sát 0). Ở miền rất âm, gradient Softplus vẫn nhỏ; điều đó cần được tính đến khi thiết kế ràng buộc đầu ra và khởi tạo bias.

## 4. Quy trình chọn activation theo kiến trúc

Không nên chỉ chọn activation từ tên tác vụ. Cần xét **nơi activation xuất hiện** trong đường tính toán: lớp ẩn thường, nhánh residual, cổng trạng thái, attention, hay lớp đầu ra.

| Kiến trúc/bộ phận | Lựa chọn khởi đầu thường gặp | Điều kiện và lưu ý |
| --- | --- | --- |
| **MLP trên vector/tabular** | ReLU; thử GELU, SiLU, Leaky ReLU | Dùng ReLU như baseline đơn giản; kiểm tra neuron chết, normalization, scale feature và chi phí. |
| **CNN, ResNet xử lý ảnh** | ReLU; thử Leaky ReLU, GELU, SiLU | Tôn trọng vị trí activation quanh residual/norm trong kiến trúc gốc; không tự thêm activation sau skip connection. |
| **CNN âm thanh/spectrogram** | ReLU/GELU/SiLU trong khối trích đặc trưng | Đánh giá theo sự kiện âm thanh, nhiễu và độ trễ suy luận; lớp đầu ra theo nhãn. |
| **Transformer feed-forward/MLP block** | GELU; các biến thể gated như SwiGLU | GELU là điểm bắt đầu thường gặp, nhưng SwiGLU thay **cấu trúc khối** chứ không chỉ thay một hàm từng phần tử. |
| **Attention trong Transformer** | Softmax trên logits attention | Chuẩn hóa trọng số trên chiều khóa; khác vai trò activation ở FFN và đầu ra cuối. |
| **RNN đơn giản** | tanh thường gặp; đôi khi ReLU theo thiết kế | Quan sát bão hòa/gradient theo chiều thời gian; lựa chọn gắn với động lực trạng thái. |
| **LSTM/GRU** | Sigmoid cho cổng, tanh cho trạng thái/ứng viên trong biến thể chuẩn | Đây là cơ chế xác định cập nhật trạng thái; không thay thế độc lập mà không thiết kế lại mô hình. |
| **GNN sau message aggregation** | ReLU, GELU, Leaky ReLU | Activation không tự xử lý *oversmoothing* do nhiều bước truyền thông tin; xem depth, residual và normalization. |
| **Mạng trên chuỗi thời gian** | CNN/MLP: ReLU/SiLU; RNN: theo cơ chế cổng | Phụ thuộc kiến trúc xử lý chuỗi. Dự báo giá trị thực ở cuối thường dùng đầu ra tuyến tính. |

Đây là các **điểm khởi đầu để thử nghiệm**, không phải bảng bảo đảm hiệu năng. Hai mô hình cùng dùng GELU nhưng khác quy mô, normalization, learning rate hoặc dữ liệu vẫn có thể hội tụ rất khác nhau.

### 4.1. MLP và CNN: ưu tiên đơn giản và ổn định trước

Với MLP hoặc CNN cơ bản, có thể bắt đầu bằng:

$$
h_{\ell+1}=\operatorname{ReLU}(W_\ell h_\ell+b_\ell),
$$

kết hợp khởi tạo He cho lớp tuyến tính/convolution, chuẩn hóa dữ liệu đầu vào và optimizer thích hợp. Nếu quan sát nhiều activation bằng 0, sự suy giảm hiệu năng hoặc gradient mất ở nhánh âm, hãy so sánh Leaky ReLU và các phương án mượt như GELU/SiLU **trên cùng split và ngân sách huấn luyện**.

Trong residual block:

$$
h_{\ell+1}=h_\ell+F(h_\ell),
$$

đường cộng tắt (*skip connection*) hỗ trợ truyền tín hiệu/gradient. Các kiến trúc cụ thể có thể đặt normalization và activation **trước hoặc sau phép cộng** theo cách khác nhau. Thay activation trong residual block phải giữ đúng ý nghĩa bản thiết kế, vì một activation đặt sai vị trí có thể làm biến đổi luôn cả đường đi tắt.

### 4.2. Transformer: GELU và các khối có cổng

Transformer có nhiều phép biến đổi với chức năng khác nhau:

- **Attention:** softmax biến điểm tương đồng (sau scaling và masking) thành trọng số trên các vị trí được phép chú ý. Đây là bước chuẩn hóa attention, không thay thế cho activation của MLP.
- **Feed-forward block (FFN):** có thể dùng $W_2\operatorname{GELU}(W_1h+b_1)+b_2$ cùng residual/norm của kiến trúc.
- **Gated FFN:** ví dụ SwiGLU:

$$
\operatorname{SwiGLU}(h)
=\operatorname{SiLU}(hW_g+b_g)\odot(hW_u+b_u),
$$

rồi chiếu qua ma trận đầu ra. Dấu $\odot$ biểu thị nhân từng phần tử. Cơ chế này có **hai phép chiếu đầu vào** thay vì một phép chiếu + GELU thông thường; phải so sánh kích thước trung gian và số tham số/công suất tính toán để công bằng.

Đầu ra dự đoán token trong language model thường là **logits trên từ vựng**. Hàm cross-entropy tiêu chuẩn nhận logits và xử lý log-softmax nội bộ; khi suy luận, có thể dùng softmax (và temperature/sampling nếu phù hợp) để lấy phân phối token.

### 4.3. RNN/LSTM/GRU: activation gắn với ý nghĩa cổng

Với LSTM dạng chuẩn, một thành phần cập nhật ô nhớ có thể viết:

$$
\begin{aligned}
f_t&=\sigma(W_f[h_{t-1};x_t]+b_f),\\
i_t&=\sigma(W_i[h_{t-1};x_t]+b_i),\\
\tilde c_t&=\tanh(W_c[h_{t-1};x_t]+b_c),\\
c_t&=f_t\odot c_{t-1}+i_t\odot\tilde c_t.
\end{aligned}
$$

$f_t$ là cổng quên, $i_t$ là cổng ghi, $\tilde c_t$ là ứng viên cập nhật. Tín hiệu cổng nằm trong $(0,1)$ là điều kiện thiết kế, không chỉ là lựa chọn “hàm nào train nhanh”. GRU cũng dùng các cổng sigmoid và hàm tạo ứng viên thường là tanh trong thiết kế chuẩn.

RNN đơn giản có thể dùng tanh hoặc ReLU tùy biến thể, nhưng cần theo dõi đạo hàm qua nhiều thời điểm, gradient clipping và khởi tạo ma trận hồi quy. Khi so sánh, giữ nguyên chiều dài chuỗi, teacher forcing nếu có và lịch learning rate.

### 4.4. GNN: nonlinear sau truyền thông điệp

Một lớp GNN tổng quát có thể viết:

$$
h_v^{(\ell+1)}
=\phi\!\left(
W_{\mathrm{self}}h_v^{(\ell)}
+\operatorname{AGG}_{u\in\mathcal N(v)}
M\!\left(h_u^{(\ell)},e_{uv}\right)
\right).
$$

ReLU/GELU/Leaky ReLU có thể dùng sau aggregation tùy kiến trúc. Một hàm kích hoạt áp dụng **theo từng nút với cùng tham số** không tự phá tính hoán vị của thứ tự nút. Tuy nhiên, độ sâu message passing, normalization, residual và cấu trúc đồ thị mới là các yếu tố lớn trong oversmoothing/oversquashing; thay ReLU bằng GELU **không tự giải quyết** các hiện tượng đó.

## 5. Activation lớp ẩn và lớp đầu ra cần được quyết định riêng

Ở đầu ra, câu hỏi chính là **miền giá trị hợp lệ và cách định nghĩa loss**. Nếu loss của framework nhận logits, không thêm sigmoid/softmax vào `forward()` trước khi tính loss. Các hàm biến đổi xác suất có thể áp dụng **khi suy luận**.

| Nhiệm vụ | Đầu ra mô hình | Biến đổi khi suy luận hoặc biểu diễn | Loss thường dùng |
| --- | --- | --- | --- |
| Phân loại **nhị phân** | 1 logit/mẫu | Sigmoid, rồi chọn ngưỡng | `BCEWithLogitsLoss` (nhận logit thô) |
| Phân loại **đa lớp loại trừ nhau** | $K$ logits/mẫu | Softmax theo chiều lớp, hoặc argmax logits | `CrossEntropyLoss` (nhận logits thô) |
| Phân loại **đa nhãn** | $K$ logits/mẫu | Sigmoid từng nhãn và ngưỡng riêng | `BCEWithLogitsLoss` theo từng nhãn |
| Hồi quy số thực bất kỳ | 1 hoặc nhiều số thực | **Identity/linear** | MSE, MAE, Huber theo mục tiêu |
| Hồi quy tham số **dương** | 1 hoặc nhiều số thực | Softplus (thường kèm $\varepsilon$); hoặc liên kết dương có chủ ý | Loss phù hợp với ý nghĩa tham số và phân phối |
| Hồi quy được giới hạn trong $[a,b]$ | 1 logit/giá trị | $a+(b-a)\sigma(z)$ nếu miền bị chặn là ràng buộc thật | Loss phù hợp, xét bão hòa ở gần biên |
| Phân phối trên $K$ loại/token | $K$ logits | Softmax để lấy phân phối khi cần | Cross-entropy/negative log-likelihood phù hợp |
| Segmentation đa lớp mỗi pixel | Logits dạng `[B,K,H,W]` | Softmax theo chiều lớp $K$ khi suy luận | Cross-entropy theo pixel |
| Segmentation nhị phân/đa nhãn | Logits theo mask `[B,K,H,W]` | Sigmoid theo từng mask | BCE với logits hoặc loss kết hợp phù hợp |

**Không dùng ReLU ở đầu ra chỉ vì nhãn không âm** mà chưa cân nhắc gradient và loss. Nếu mục tiêu là hồi quy một giá trị dương, ReLU có gradient bằng 0 khi logit âm và có thể làm việc học ở vùng đó khó khăn; Softplus cho đầu ra dương và trơn hơn, nhưng vẫn có vùng gradient nhỏ.

### Ví dụ chuyển logits thành quyết định

Giả sử ba nhãn “người”, “xe”, “chó” **có thể cùng xuất hiện**, logits là:

$$
z=[2,\,0,\,-1].
$$

Áp sigmoid từng phần tử được xác suất xấp xỉ:

$$
\sigma(z)\approx[0.8808,\,0.5,\,0.2689].
$$

Với ngưỡng từng nhãn $[0.7,0.4,0.3]$, dự đoán là $[1,1,0]$. Dùng softmax + argmax sẽ chỉ chọn một nhãn, làm mất khả năng biểu diễn nhiều nhãn đúng đồng thời.

Với bài toán **đa lớp**, softmax của cùng logits xấp xỉ $[0.8438,0.1142,0.0420]$ và chọn lớp đầu tiên. Đây là lựa chọn đúng **chỉ khi mỗi mẫu có một lớp loại trừ**. Cùng một vector logits có thể có ý nghĩa rất khác tùy cấu trúc nhãn.

### Hồi quy có biên: thận trọng với bão hòa

Nếu đầu ra vật lý phải nằm trong một khoảng thật sự, chẳng hạn hệ số chuẩn hóa thuộc $[0,1]$, sigmoid có thể giúp mô hình giữ ràng buộc. Nhưng sigmoid chỉ tạo giá trị trong **khoảng mở $(0,1)$**, không chạm chính xác hai đầu bằng số học thực, và gradient nhỏ khi logit rất dương/âm. Khi nhãn có thể bằng đúng $0$ hoặc $1$, hoặc yêu cầu độ chính xác lớn ở biên, cần xem xét ràng buộc, loss và hiệu chuẩn phù hợp.

Với dự báo nhiệt độ hay lợi nhuận có thể âm/dương, lớp cuối tuyến tính thường phù hợp hơn tanh hoặc sigmoid vì hai hàm đó đặt giới hạn nhân tạo lên miền dự đoán. Với các đại lượng không âm như đếm sự kiện, cần phân biệt *dự đoán giá trị kỳ vọng dương* và *mô hình hóa phân phối số đếm*; chọn loss/phân phối (ví dụ Poisson khi giả định phù hợp) quan trọng không kém activation.

## 6. Kết hợp activation với khởi tạo trọng số

Chọn đúng activation nhưng khởi tạo trọng số không phù hợp vẫn có thể làm phương sai tín hiệu hoặc gradient thay đổi mạnh giữa các lớp. Một cách nhìn gần đúng là:

$$
z_i=\sum_{j=1}^{n_{\mathrm{in}}}W_{ij}x_j+b_i.
$$

Nếu các biến đầu vào và trọng số có trung bình 0, tương đối độc lập và thỏa những giả định đơn giản, phương sai của $z_i$ phụ thuộc vào $n_{\mathrm{in}}\operatorname{Var}(W)\operatorname{Var}(x)$. Khởi tạo trọng số dùng số lượng kết nối vào (*fan-in*) và đôi khi số kết nối ra (*fan-out*) để hạn chế phương sai tăng hoặc giảm khi đi qua nhiều lớp. Đây là **lý giải xấp xỉ**; thực tế còn phụ thuộc dữ liệu, normalization, residual và phân bố activation.

| Activation/kiến trúc | Khởi tạo nên cân nhắc | Giải thích và giới hạn |
| --- | --- | --- |
| ReLU trong MLP/CNN | He/Kaiming với fan-in | Bù gần đúng phần tín hiệu bị loại ở nhánh âm dưới những giả định về phân bố. |
| Leaky ReLU với hệ số âm $a$ | Kaiming với `nonlinearity="leaky_relu"` và đúng `a` | Tính đến độ dốc khác 0 ở nhánh âm; không dùng bừa gain của ReLU nếu $a$ lớn. |
| tanh | Xavier/Glorot; gain của tanh khi phù hợp | Cân nhắc phương sai hai phía và khả năng bão hòa khi tiền kích hoạt quá lớn. |
| Sigmoid | Xavier có thể là điểm thử; kiểm soát bias/độ lớn logit | Đạo hàm có thể nhỏ do bão hòa; sigmoid thường có mục đích cổng/đầu ra. |
| GELU, SiLU | Xavier, Kaiming hoặc công thức của kiến trúc gốc | Không có một quy tắc He/Xavier duy nhất bảo đảm tối ưu cho mọi GELU/SiLU. |
| SELU | LeCun normal, $\operatorname{Var}(W)\approx1/n_{\mathrm{in}}$ | Cần giữ các điều kiện self-normalizing; cân nhắc AlphaDropout, cấu trúc tương thích. |
| LSTM/GRU | Khởi tạo theo thiết kế cell, cân nhắc orthogonal cho trọng số hồi quy và bias cổng | Không ghi đè mọi ma trận bằng một quy tắc duy nhất; kiểm tra cách framework khởi tạo sẵn. |
| Transformer/ResNet | Dùng recipe khởi tạo, normalization và residual của kiến trúc cụ thể | Dòng gradient phụ thuộc toàn bộ block, không riêng gain activation. |

### He/Kaiming và Xavier khác nhau như thế nào?

**He normal** cho ReLU thường dùng:

$$
W_{ij}\sim\mathcal N\!\left(0,\frac{2}{n_{\mathrm{in}}}\right).
$$

Với Leaky ReLU có độ dốc âm $a$, một lựa chọn biến thể gần đúng là:

$$
W_{ij}\sim\mathcal N\!\left(
0,\frac{2}{(1+a^2)n_{\mathrm{in}}}
\right).
$$

**Xavier normal** với gain $g$ có phương sai:

$$
\operatorname{Var}(W_{ij})
=g^2\frac{2}{n_{\mathrm{in}}+n_{\mathrm{out}}}.
$$

Lưu ý: các công thức trên thuộc họ khởi tạo **normal**; bản **uniform** sẽ dùng khoảng lấy mẫu tương ứng. Khởi tạo Kaiming có thể chọn `fan_in` để ưu tiên ổn định phương sai khi forward, hoặc `fan_out` khi quan tâm đặc biệt tới chiều backward. Cần đọc đúng tham số và cách lưu weight tensor trong framework.

### Chuẩn hóa và residual có làm activation không còn quan trọng?

Không. BatchNorm/LayerNorm/RMSNorm và residual giúp điều chỉnh tín hiệu, nhưng activation vẫn quyết định phi tuyến và đáp ứng gradient ở từng vùng.

- **BatchNorm** phụ thuộc thống kê batch khi train và thống kê running khi eval; đánh giá batch nhỏ hoặc phân phối dữ liệu thay đổi cần thận trọng.
- **LayerNorm/RMSNorm** thường gặp trong mô hình chuỗi và Transformer, không dùng thống kê trên batch theo cùng cách BatchNorm.
- **Residual** tạo đường đi tắt cho tín hiệu nhưng không bảo đảm loại bỏ tất cả vấn đề gradient hoặc tối ưu.
- **Dropout** đặt giữa các lớp tác động tới phân bố activation; với mạng muốn dùng cơ chế tự chuẩn hóa SELU, thường cân nhắc **AlphaDropout** và giữ các giả định của kiến trúc.

Khi so sánh hai activation, phải ghi rõ **khởi tạo, normalization, residual và dropout**. Thay nhiều thành phần cùng lúc làm khó kết luận nguyên nhân cải thiện.

## 7. Triển khai và quan sát activation bằng PyTorch

PyTorch cung cấp nhiều activation sẵn có trong `torch.nn`, chẳng hạn `nn.ReLU`, `nn.LeakyReLU`, `nn.PReLU`, `nn.ELU`, `nn.SELU`, `nn.Tanh`, `nn.Sigmoid`, `nn.GELU`, `nn.SiLU` và `nn.Softplus`. Lớp `nn.GLU` xử lý gating theo một chiều tensor, khác với một activation tác động từng phần tử.

### 7.1. Xây MLP có thể đổi activation ở lớp ẩn

```python
import torch
from torch import nn


def make_activation(name: str) -> nn.Module:
    if name == "relu":
        return nn.ReLU()
    if name == "leaky_relu":
        return nn.LeakyReLU(negative_slope=0.05)
    if name == "tanh":
        return nn.Tanh()
    if name == "gelu":
        return nn.GELU()
    if name == "silu":
        return nn.SiLU()
    raise ValueError(f"Activation không hỗ trợ: {name}")


class MLPClassifier(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int,
                 num_classes: int, activation: str):
        super().__init__()
        self.fc1 = nn.Linear(input_dim, hidden_dim)
        self.act1 = make_activation(activation)
        self.fc2 = nn.Linear(hidden_dim, hidden_dim)
        self.act2 = make_activation(activation)
        self.output = nn.Linear(hidden_dim, num_classes)

    def forward(self, x):
        h = self.act1(self.fc1(x))
        h = self.act2(self.fc2(h))
        return self.output(h)  # raw logits, không softmax


model = MLPClassifier(
    input_dim=20, hidden_dim=64, num_classes=3,
    activation="gelu"
)
x = torch.randn(8, 20)
target = torch.tensor([0, 2, 1, 0, 1, 2, 0, 1],
                      dtype=torch.long)

logits = model(x)
assert logits.shape == (8, 3)
loss = nn.CrossEntropyLoss()(logits, target)
loss.backward()

print("loss:", loss.item())
print("gradient norm:", model.fc1.weight.grad.norm().item())

with torch.no_grad():
    probabilities = logits.softmax(dim=-1)
    prediction = logits.argmax(dim=-1)
```

Ở ví dụ này **GELU chỉ xuất hiện trong các lớp ẩn**. Đầu cuối để nguyên logits vì `CrossEntropyLoss` tự tính log-softmax ổn định. Đổi tác vụ thành **binary** hoặc **multilabel** thì phải đổi **số logit, target và loss** cho phù hợp, không chỉ thay activation lớp ẩn.

### 7.2. Kiểm tra giá trị và gradient tại một số điểm

Đoạn sau so sánh đạo hàm của ReLU, Leaky ReLU, tanh, sigmoid, GELU và SiLU. Mỗi phép thử tạo tensor mới để gradient không bị cộng dồn từ phép thử trước.

```python
import torch
from torch import nn

activations = {
    "relu": nn.ReLU(),
    "leaky_relu": nn.LeakyReLU(negative_slope=0.1),
    "tanh": nn.Tanh(),
    "sigmoid": nn.Sigmoid(),
    "gelu": nn.GELU(),
    "silu": nn.SiLU(),
}

for name, activation in activations.items():
    z = torch.tensor([-2.0, -1.0, 0.0, 1.0, 2.0],
                     dtype=torch.float64, requires_grad=True)
    y = activation(z)
    y.sum().backward()
    print(name)
    print("  output:", y.detach().tolist())
    print("  deriv: ", z.grad.tolist())
```

Cần đọc kết quả theo **vùng đầu vào**, không chỉ so một giá trị:

- ReLU có đạo hàm $0$ tại đầu vào âm và $1$ tại đầu vào dương.
- Leaky ReLU vẫn có đạo hàm $0.1$ ở nhánh âm trong ví dụ.
- tanh/sigmoid có gradient nhỏ dần khi đi sâu vào hai vùng bão hòa.
- SiLU/GELU có thể cho gradient âm ở một số điểm phía âm; đây là hệ quả của dạng hàm mượt, không phải lỗi đạo hàm.

### 7.3. Thay FFN truyền thống bằng khối SwiGLU

Một ví dụ khối gated dùng SiLU ở cổng:

```python
import torch
from torch import nn


class SwiGLUFFN(nn.Module):
    def __init__(self, model_dim: int, inner_dim: int):
        super().__init__()
        self.gate = nn.Linear(model_dim, inner_dim)
        self.value = nn.Linear(model_dim, inner_dim)
        self.proj = nn.Linear(inner_dim, model_dim)

    def forward(self, x):
        gated = nn.functional.silu(self.gate(x)) * self.value(x)
        return self.proj(gated)


ffn = SwiGLUFFN(model_dim=64, inner_dim=128)
x = torch.randn(2, 10, 64)          # batch, time, feature
y = ffn(x)
assert y.shape == x.shape          # phần FFN giữ model_dim
```

Ví dụ chưa bao gồm dropout, residual và normalization; các thành phần này phải lắp đúng theo Transformer cụ thể. Vì SwiGLU có **hai** phép chiếu vào chiều trung gian, không nên so sánh `inner_dim` bằng nhau với FFN GELU rồi kết luận cái nào hiệu quả hơn nếu số tham số/FLOPs khác đáng kể.

## 8. Thiết kế thí nghiệm so sánh activation công bằng

Không nên chỉ đổi activation, chạy một seed rồi xếp hạng. Với mô hình Deep Learning, chênh lệch có thể đến từ khởi tạo, lịch learning rate, batch, thời gian train, dữ liệu và nhiễu thống kê.

### Quy trình đề xuất

1. **Xác định mục tiêu:** accuracy/F1 của phân loại, MAE cho dự báo, mAP cho phát hiện, perplexity cho ngôn ngữ, hoặc chất lượng theo từng lớp/nhãn.
2. **Giữ cố định dữ liệu:** cùng snapshot, tiền xử lý, split train/validation/test và chính sách xử lý nhãn.
3. **Thay một thành phần có chủ ý:** ReLU, Leaky ReLU, tanh, GELU, SiLU trong các vị trí tương đương; không thay đầu ra/logits và loss.
4. **Công bố khởi tạo:** có thể dùng cùng một khởi tạo để cô lập activation, hoặc dùng recipe khởi tạo tương thích cho từng hàm để so sánh cấu hình thực tế. Hai thí nghiệm trả lời **hai câu hỏi khác nhau**; không trộn chúng vào một bảng không ghi chú.
5. **Giữ lịch huấn luyện:** cùng optimizer, batch size, số bước, scheduler và ngân sách tuning; nếu tune riêng cho mỗi activation, cần ngân sách tìm kiếm tương đương.
6. **Chạy nhiều seed:** theo dõi trung bình, độ phân tán, đường loss/metric và các trường hợp lỗi.
7. **Đo tài nguyên:** thời gian bước train/suy luận, bộ nhớ đỉnh, độ ổn định FP16/BF16 nếu dùng, tốc độ hội tụ theo **bước hoặc thời gian**.
8. **Đánh giá cuối:** chỉ dùng tập test sau khi đã chốt các lựa chọn qua validation; ghi rõ hạn chế nếu chênh lệch nằm trong biến động giữa các seed.

### Những quan sát cần ghi vào log

| Quan sát | Câu hỏi cần trả lời |
| --- | --- |
| Train/validation loss theo bước | Có hội tụ ổn định hay dao động? Có overfit không? |
| Norm của gradient theo lớp | Gradient có biến mất, bùng nổ hoặc mất ở những lớp cụ thể không? |
| Tỷ lệ output ReLU bằng 0 | Có quá nhiều neuron hoàn toàn không hoạt động qua các batch không? |
| Phân bố pre-activation | Giá trị có dồn vào vùng bão hòa của tanh/sigmoid không? |
| Trung bình/phương sai activation | Scale tín hiệu có thay đổi lớn qua độ sâu không? |
| Tốc độ bước train và VRAM/RAM | Activation mượt/gated có tăng chi phí đáng kể không? |
| Metric theo nhóm dữ liệu và seed | Cải thiện có lặp lại và có ý nghĩa với mục tiêu sử dụng không? |

Tỷ lệ giá trị bằng 0 của ReLU **không đồng nghĩa** tỷ lệ neuron “chết” vĩnh viễn. Một neuron có thể tắt ở batch này nhưng hoạt động ở batch khác; để chẩn đoán cần theo dõi trên nhiều batch/thời điểm và xem gradient.

### Ví dụ PyTorch: ablation trên bài toán phi tuyến nhỏ

Ví dụ sau tạo dữ liệu **XOR giả định** trên hai trục và thử bốn activation. Mỗi biến thể có cùng dữ liệu, mạng cùng kích thước, cùng optimizer và số bước. Khởi tạo lớp ẩn thay đổi theo activation, được ghi rõ để so sánh **các cấu hình khả thi**, không phải đánh giá chỉ riêng hàm kích hoạt trong điều kiện weight cố định.

```python
import statistics
import torch
from torch import nn


def activation_for(name):
    return {
        "relu": nn.ReLU,
        "tanh": nn.Tanh,
        "gelu": nn.GELU,
        "silu": nn.SiLU,
    }[name]()


class ToyMLP(nn.Module):
    def __init__(self, activation_name):
        super().__init__()
        self.hidden1 = nn.Linear(2, 32)
        self.act1 = activation_for(activation_name)
        self.hidden2 = nn.Linear(32, 32)
        self.act2 = activation_for(activation_name)
        self.out = nn.Linear(32, 2)

    def forward(self, x):
        x = self.act1(self.hidden1(x))
        x = self.act2(self.hidden2(x))
        return self.out(x)


def initialize(model, name):
    with torch.no_grad():
        for layer in (model.hidden1, model.hidden2):
            if name == "relu":
                nn.init.kaiming_normal_(
                    layer.weight, mode="fan_in", nonlinearity="relu"
                )
            elif name == "tanh":
                nn.init.xavier_normal_(
                    layer.weight, gain=nn.init.calculate_gain("tanh")
                )
            else:
                # Baseline minh họa cho GELU/SiLU; không phải tối ưu chung.
                nn.init.xavier_normal_(layer.weight)
            nn.init.zeros_(layer.bias)
        nn.init.xavier_uniform_(model.out.weight)
        nn.init.zeros_(model.out.bias)


g = torch.Generator().manual_seed(2026)
x_train = torch.randn(600, 2, generator=g)
x_val = torch.randn(200, 2, generator=g)
y_train = ((x_train[:, 0] > 0) ^ (x_train[:, 1] > 0)).long()
y_val = ((x_val[:, 0] > 0) ^ (x_val[:, 1] > 0)).long()


def fit_once(name, seed):
    torch.manual_seed(seed)
    model = ToyMLP(name)
    initialize(model, name)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.02)

    for _ in range(120):
        model.train()
        optimizer.zero_grad()
        logits = model(x_train)
        loss = nn.functional.cross_entropy(logits, y_train)
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        pred = model(x_val).argmax(dim=-1)
        return (pred == y_val).float().mean().item()


for name in ("relu", "tanh", "gelu", "silu"):
    scores = [fit_once(name, seed) for seed in (0, 1, 2)]
    print(
        name,
        "validation accuracy mean =", round(statistics.mean(scores), 4),
        "std =", round(statistics.stdev(scores), 4),
    )
```

**Diễn giải đúng:** đoạn mã là một thí nghiệm minh họa có thể chạy; **không có số liệu thực nghiệm được khẳng định trước**. Kết quả trên XOR nhỏ không đủ để xếp hạng activation cho ảnh độ phân giải cao, Transformer, audio hay GNN. Để so sánh nghiêm túc, cần thêm đường cong học, nhiều seed, ngân sách tuning tương đương và kiểm tra tài nguyên trên hạ tầng mục tiêu.

## 9. Các sai lầm thường gặp

1. **Dùng sigmoid hoặc softmax trước loss nhận logits.** Trong PyTorch, `BCEWithLogitsLoss` và `CrossEntropyLoss` nhận logits thô, xử lý biến đổi log/xác suất ổn định ở bên trong.
2. **Dùng softmax cho bài toán đa nhãn.** Softmax buộc xác suất cộng 1 giữa các lớp; khi nhiều nhãn có thể cùng đúng, thường dùng sigmoid độc lập từng nhãn.
3. **Dùng ReLU làm ràng buộc mọi đầu ra không âm.** Nhánh âm có gradient bằng 0, có thể khó học; cân nhắc Softplus, hàm liên kết phân phối hoặc cách biểu diễn khác.
4. **Gán “dead ReLU” chỉ từ nhiều số 0.** ReLU tạo số 0 hợp lệ; phải kiểm tra neuron có bị tắt lâu dài trên nhiều batch không và gradient tương ứng.
5. **Thay sigmoid/tanh trong LSTM/GRU tùy tiện.** Các cổng có ý nghĩa tỷ lệ giữ/xóa, trạng thái ứng viên có biên; thay đổi activation là thay đổi kiến trúc.
6. **Kỳ vọng GELU/SiLU luôn tốt hơn ReLU.** Chúng mượt hơn nhưng có chi phí khác; kết quả phụ thuộc dữ liệu, kích thước và kernel.
7. **Gọi SELU là tự chuẩn hóa trong mọi mạng.** Tính chất này phụ thuộc giả định về LeCun initialization, dropout tương thích và kiến trúc.
8. **So sánh ReLU với SwiGLU như thay một toán tử.** SwiGLU có thêm phép chiếu, thay số tham số và FLOPs; phải kiểm soát cấu hình.
9. **Quên thay initializer khi thay activation hoặc quên ghi cấu hình.** Kết quả có thể bị chi phối bởi phương sai tiền kích hoạt và gradient.
10. **Chỉ theo dõi accuracy cuối.** Mất gradient, saturation, thời gian train, chất lượng xác suất và hiệu năng trên lớp hiếm đều có thể quan trọng hơn.
11. **Coi việc activation có đầu ra bị chặn là luôn an toàn.** tanh/sigmoid có thể bão hòa mạnh, dẫn đến gradient rất nhỏ.
12. **Thêm một activation vào mọi đường đi residual.** Vị trí normalization/activation trong các block gốc có thể được thiết kế để bảo toàn đường tắt.

## 10. Bài tập tự luyện

### Bài A — Phân biệt lớp ẩn và đầu ra

Một MLP nhận đặc trưng ảnh đã trích xuất, gồm hai lớp ẩn và một head phân loại **5 lớp loại trừ nhau**. Bạn muốn thử GELU thay ReLU ở các lớp ẩn. Hãy chọn activation ở các lớp ẩn, số logits ở đầu ra, loss PyTorch và cách suy luận xác suất.

### Bài B — Đạo hàm và gradient ở nhánh âm

Cho $f(w)=\phi(wx+b)$ với $x=2$, $w=-1$, $b=0$; đặt $\phi$ lần lượt là ReLU và Leaky ReLU với $a=0.1$. Tính $z$, $f(w)$ và đạo hàm $\partial f/\partial w$ tại điểm đó. Giải thích tại sao gradient của hai phương án khác nhau.

### Bài C — Đầu ra hồi quy

Hệ thống dự báo mức tăng/giảm nhiệt độ $\Delta T$ có thể âm hoặc dương, trong khi một head khác dự đoán độ lệch chuẩn $\sigma_{\mathrm{noise}}$ phải **dương**. Hãy đề xuất activation cho hai đầu ra và nêu giới hạn cần cân nhắc.

### Bài D — Gating trong mạng chuỗi

Nhóm muốn thay toàn bộ sigmoid của cổng quên trong LSTM bằng ReLU vì thấy ReLU ít bão hòa hơn. Hãy giải thích hệ quả đối với miền giá trị và ý nghĩa của hệ số nhân $c_{t-1}$, và vì sao đề xuất cần được xem là thay đổi kiến trúc.

### Bài E — Tổ chức thí nghiệm

Bạn so sánh hai CNN dùng ReLU và SiLU. Phiên bản SiLU có thêm residual block và train nhiều epoch hơn; điểm validation cao hơn. Có thể kết luận SiLU tốt hơn ReLU không? Hãy nêu những thay đổi bắt buộc để kiểm chứng kết luận.

### Bài F — Chọn khởi tạo

Với lớp tuyến tính có $n_{\mathrm{in}}=128$ và ReLU, hãy tính phương sai He normal lý tưởng theo công thức của bài. Nếu dùng Leaky ReLU với $a=0.1$ thì phương sai gần đúng thay đổi ra sao?

### Đáp án để tự đối chiếu

**A.** Dùng GELU ở hai lớp ẩn, head cuối **5 logits thô**, loss `nn.CrossEntropyLoss` với target là chỉ số lớp kiểu long. Khi suy luận dùng `softmax(logits, dim=-1)` nếu cần xác suất, hoặc `argmax` để lấy lớp. Không đặt softmax trước loss.

**B.** $z=wx+b=-2$. Với ReLU: $f=0$, $\partial f/\partial w=0$. Với Leaky ReLU $a=0.1$: $f=-0.2$, đạo hàm $\partial f/\partial w=a x=0.2$. Leaky ReLU còn đường truyền gradient ở nhánh âm.

**C.** $\Delta T$ nên có **đầu ra tuyến tính/identity** vì có thể âm/dương. Với $\sigma_{\mathrm{noise}}$, có thể dùng `Softplus(z)+\varepsilon` với $\varepsilon>0$ nhỏ để giữ giá trị dương và tránh quá gần 0. Softplus có gradient nhỏ khi logit quá âm; cần xem khởi tạo và loss của mô hình bất định.

**D.** Sigmoid tạo $f_t\in(0,1)$ để điều khiển tỷ lệ giữ bộ nhớ. ReLU có giá trị từ 0 đến vô hạn; $f_t>1$ sẽ có thể khuếch đại $c_{t-1}$, không còn ngữ nghĩa cổng giữ/xóa chuẩn. Thay thế phải đi kèm thiết kế và kiểm chứng động lực cell mới.

**E.** Chưa thể kết luận do thay cả kiến trúc và ngân sách train. Cần cố định dữ liệu/split, backbone và số block, optimizer, batch, lịch huấn luyện, ngân sách tuning; chỉ thay activation ở vị trí tương ứng hoặc ghi rõ cấu hình kết hợp với khởi tạo. Chạy nhiều seed, đo metric/độ lệch chuẩn và chi phí tính toán.

**F.** He normal cho ReLU: $\operatorname{Var}(W)=2/128=0.015625$. Với Leaky ReLU $a=0.1$: $\operatorname{Var}(W)=2/[(1+0.1^2)128]\approx0.01547$. Đây là công thức xấp xỉ dưới các giả định phương sai thông thường, không phải kết quả đo được.

## 11. Checklist khi chọn activation cho mô hình thật

- [ ] Đã xác định **đâu là lớp ẩn, đâu là lớp đầu ra, đâu là cổng hoặc attention**.
- [ ] Đã xác định miền giá trị đầu ra cần có: logits, xác suất, số thực, dương hay bị chặn.
- [ ] Loss nhận **logits hay xác suất** đã được đối chiếu đúng với API framework.
- [ ] Activation mới không làm thay đổi ngoài ý muốn đường residual, normalization hoặc ý nghĩa cổng.
- [ ] Khởi tạo trọng số và bias phù hợp hoặc được thử nghiệm/ghi nhận rõ.
- [ ] Có theo dõi phân bố pre-activation, gradient, bão hòa và các neuron không hoạt động khi cần.
- [ ] Cùng dataset/split, metric, ngân sách và đủ seed khi so sánh các phương án.
- [ ] Có kiểm tra tài nguyên train/suy luận và độ ổn định số trong điều kiện triển khai thực tế.
- [ ] Có kiểm tra sai lệch lớp/nhóm và lựa chọn ngưỡng/hiệu chuẩn ở validation nếu dùng xác suất.
- [ ] Ghi lại tên activation, tham số (chẳng hạn `negative_slope`), phiên bản thư viện và recipe khởi tạo trong cấu hình thí nghiệm.

Hàm kích hoạt là một quyết định **phụ thuộc vị trí trong kiến trúc và ý nghĩa nhiệm vụ**. ReLU thường là điểm khởi đầu mạnh cho MLP/CNN; GELU và các biến thể gated như SwiGLU phổ biến trong Transformer; sigmoid và tanh có vai trò cấu trúc trong LSTM/GRU; các activation như Softplus giải quyết ràng buộc đầu ra cụ thể. Để đánh giá đúng trong **AI_DEEP_LEARNING**, cần thử nghiệm cùng dữ liệu, theo dõi gradient và chi phí, giữ đúng khởi tạo/normalization, rồi quyết định dựa trên metric phù hợp với mục tiêu ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị.
