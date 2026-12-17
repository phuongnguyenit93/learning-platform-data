# Hiện tượng bão hòa, dying ReLU và ảnh hưởng đến học tham số

## 1. Vì sao mạng có thể ngừng học dù phép tính forward vẫn chạy?

Mạng nơ-ron có thể tạo dự đoán, tính loss và gọi `backward()` bình thường nhưng một phần tham số gần như không được cập nhật. Hai nguyên nhân thường gặp nằm ở **đạo hàm của hàm kích hoạt**:

- **Bão hòa (*saturation*):** đầu vào của một số hàm kích hoạt rơi vào vùng mà đầu ra thay đổi rất ít khi đầu vào thay đổi. Đạo hàm tiến sát 0, khiến tín hiệu gradient đi qua vùng đó rất nhỏ.
- **Dying ReLU:** một hoặc nhiều nơ-ron ReLU có đầu vào trước kích hoạt không dương đối với hầu hết hoặc toàn bộ mẫu huấn luyện. Những nơ-ron này thường xuất ra 0 và không nhận được gradient hữu ích qua nhánh ReLU.

Trong chương **Kích hoạt và khởi tạo**, mục tiêu là giải thích cơ chế toán học, nhận biết dấu hiệu trên dữ liệu thực, rồi chọn cách khởi tạo, hàm kích hoạt và cấu hình tối ưu phù hợp. Những kỹ năng này phục vụ module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, biểu diễn và thuật toán tối ưu bằng kết quả thực nghiệm.

Một mô hình học được hay không còn phụ thuộc nhiều yếu tố khác: dữ liệu, nhãn, hàm mất mát, learning rate, chuẩn hóa, kiến trúc, optimizer và độ chính xác số. Bão hòa và dying ReLU là hai cơ chế cần **kiểm chứng bằng quan sát**, không nên quy mọi trường hợp loss giảm chậm cho chúng.

### 1.1. Các khái niệm cần phân biệt

| Hiện tượng | Dấu hiệu toán học | Tác động thường gặp | Ví dụ |
| --- | --- | --- | --- |
| Bão hòa sigmoid/tanh | \(|\phi'(z)|\) rất nhỏ ở \(|z|\) lớn | Gradient truyền qua tầng bị thu nhỏ | Sigmoid gần 0 hoặc gần 1 |
| ReLU không hoạt động trên một mẫu | \(z\leq0\Rightarrow\phi'(z)=0\) theo quy ước PyTorch | Mẫu đó không cập nhật nhánh ReLU tương ứng | ReLU nhận \(z=-2\) |
| Dying ReLU của một nơ-ron | Gần như mọi \(z\) của nơ-ron trên dữ liệu liên quan đều không dương | Nơ-ron khó học trở lại qua nhánh gradient của chính nó | Bias quá âm, đầu vào luôn cùng phía |
| Vanishing gradient | Chuẩn gradient ở các tầng trước tiến về mức rất nhỏ | Tầng đầu cập nhật chậm hoặc không hiệu quả | Tích nhiều Jacobian có chuẩn nhỏ |
| Exploding gradient | Chuẩn gradient tăng bất thường qua nhiều tầng | Cập nhật bất ổn, loss tăng vọt, NaN/Inf | Tích Jacobian có chuẩn lớn |

**Lưu ý:** bão hòa có thể góp phần gây vanishing gradient, nhưng vanishing gradient không chỉ do hàm kích hoạt; trọng số, độ sâu, phép chuẩn hóa và cấu trúc đường truyền gradient cũng quyết định. Một phần ReLU có đầu ra bằng 0 là chuyện bình thường, chưa đủ kết luận nơ-ron “chết”.

## 2. Từ forward đến gradient: cơ chế bị chặn ở đâu?

### 2.1. Một nơ-ron đơn

Giả sử:

\[
z=w^\top x+b,\qquad a=\phi(z),\qquad L=\mathcal{L}(a,y).
\]

Theo quy tắc dây chuyền:

\[
\boxed{\frac{\partial L}{\partial w}
=\frac{\partial L}{\partial a}\,\phi'(z)\,x},
\qquad
\boxed{\frac{\partial L}{\partial b}
=\frac{\partial L}{\partial a}\,\phi'(z).}
\]

Hệ số \(\phi'(z)\) nằm **ngay trên đường truyền gradient** từ loss về trọng số và bias. Nếu \(\phi'(z)\) xấp xỉ 0, gradient của tham số tương ứng cũng thường rất nhỏ, ngay cả khi loss còn cao. Nếu đạo hàm bằng 0, gradient qua nhánh đó bằng 0.

Với gradient descent:

\[
w_{\mathrm{new}}=w-\eta\frac{\partial L}{\partial w},
\]

trong đó \(\eta>0\) là learning rate. Khi \(\partial L/\partial w=0\), riêng cập nhật do gradient loss của nơ-ron đó bằng 0. Một optimizer có momentum hoặc weight decay vẫn có thể thay đổi tham số trong một số điều kiện; do đó “không có gradient từ dữ liệu” và “không có bất kỳ thay đổi tham số nào” không hoàn toàn tương đương.

### 2.2. Nhiều tầng làm hiệu ứng tích lũy

Xét mạng truyền thẳng có:

\[
z^{(l)}=W^{(l)}a^{(l-1)}+b^{(l)},
\qquad
a^{(l)}=\phi_l(z^{(l)}).
\]

Đặt:

\[
\delta^{(l)}=\frac{\partial L}{\partial z^{(l)}}.
\]

Khi lan truyền ngược qua một tầng ẩn:

\[
\boxed{
\delta^{(l)}
=\left((W^{(l+1)})^\top\delta^{(l+1)}\right)
\odot\phi'_l(z^{(l)}).
}
\]

Với một mẫu, gradient trọng số tầng \(l\) là:

\[
\frac{\partial L}{\partial W^{(l)}}
=\delta^{(l)}(a^{(l-1)})^\top.
\]

Khi lan truyền qua nhiều tầng, gradient liên tục chịu ảnh hưởng của **trọng số** và **đạo hàm kích hoạt**. Một cách hình dung bằng Jacobian:

\[
\frac{\partial a^{(L)}}{\partial a^{(0)}}
=J_LJ_{L-1}\cdots J_1,\qquad
J_l=\operatorname{diag}\!\left(\phi_l'(z^{(l)})\right)W^{(l)}.
\]

Nếu nhiều nhân tử làm co tín hiệu, gradient về các tầng đầu có thể trở nên rất nhỏ. Nếu nhiều nhân tử khuếch đại, gradient có thể bùng nổ. Không thể kết luận chỉ từ độ sâu: phổ trị riêng, hướng gradient, chuẩn hóa và đường tắt (*skip connection*) cũng ảnh hưởng.

## 3. Bão hòa của sigmoid và tanh

### 3.1. Sigmoid

Sigmoid biến một giá trị thực thành số nằm trong khoảng \((0,1)\):

\[
\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Đạo hàm:

\[
\boxed{\sigma'(z)=\sigma(z)(1-\sigma(z)).}
\]

Đạo hàm đạt cực đại \(1/4\) khi \(z=0\) và tiến về 0 khi \(z\rightarrow+\infty\) hoặc \(z\rightarrow-\infty\).

| \(z\) | \(\sigma(z)\), xấp xỉ | \(\sigma'(z)\), xấp xỉ | Diễn giải |
| ---: | ---: | ---: | --- |
| -8 | 0,000335 | 0,000335 | Gần bão hòa phía 0 |
| -2 | 0,119203 | 0,104994 | Gradient có nhưng nhỏ hơn ở trung tâm |
| 0 | 0,500000 | 0,250000 | Đạo hàm lớn nhất |
| 2 | 0,880797 | 0,104994 | Gradient giảm |
| 8 | 0,999665 | 0,000335 | Gần bão hòa phía 1 |

Ví dụ, nếu \(\frac{\partial L}{\partial a}=1\) và \(x=1\), một nơ-ron sigmoid nhận \(z=8\) chỉ có \(\partial L/\partial w\approx0{,}000335\), nhỏ hơn khoảng **746 lần** so với trường hợp \(z=0\) trong cùng các điều kiện. Đây là một minh họa về ảnh hưởng của vùng bão hòa, không phải tỷ lệ giảm bắt buộc của mọi mạng.

Trong mạng rất sâu, việc nhân nhiều đạo hàm sigmoid có thể góp phần làm tín hiệu gradient nhỏ. Tuy nhiên, không nên giả định các đạo hàm đều bằng \(1/4\) hoặc độc lập; trọng số và đường truyền thực tế có thể làm thay đổi kết quả.

### 3.2. Tanh

Hàm \(\tanh\) đưa đầu vào về khoảng \((-1,1)\):

\[
\tanh(z)=\frac{e^z-e^{-z}}{e^z+e^{-z}},
\qquad
\boxed{\frac{d}{dz}\tanh(z)=1-\tanh^2(z).}
\]

Tanh có đầu ra đối xứng quanh 0 nên thường thuận lợi hơn sigmoid khi biểu diễn giá trị âm/dương trong một số thiết lập. Nhưng tanh cũng **bão hòa ở hai đầu**: \(\tanh(z)\rightarrow\pm1\) khi \(|z|\) lớn, còn đạo hàm tiến về 0.

| \(z\) | \(\tanh(z)\), xấp xỉ | \(\tanh'(z)\), xấp xỉ |
| ---: | ---: | ---: |
| -4 | -0,999329 | 0,001341 |
| -1 | -0,761594 | 0,419974 |
| 0 | 0 | 1 |
| 1 | 0,761594 | 0,419974 |
| 4 | 0,999329 | 0,001341 |

Tanh có đạo hàm lớn nhất bằng 1 ở 0, nhưng điều đó **không bảo đảm** gradient ổn định trong mạng sâu: trọng số và nhiều tầng vẫn có thể làm gradient co hoặc nở.

### 3.3. Bão hòa xảy ra khi nào?

Các nguyên nhân phổ biến làm \(|z|\) lớn:

1. **Khởi tạo trọng số có độ lớn quá cao:** tổng \(w^\top x\) có phương sai lớn, nhiều nơ-ron rơi ngay vào hai phía bão hòa.
2. **Đặc trưng đầu vào chưa được kiểm soát thang đo:** một biến có giá trị hàng nghìn có thể chi phối các biến có giá trị nhỏ.
3. **Bias hoặc phân phối dữ liệu lệch:** cả tầng nhận tín hiệu bị dịch sang một phía.
4. **Learning rate quá lớn:** cập nhật tham số đẩy các logit của tầng ẩn rất xa vùng có gradient hữu ích.
5. **Nhiều tầng nối tiếp không có cơ chế giữ dòng gradient:** các tác động nhỏ tích lũy và làm tầng đầu học chậm.

Bão hòa không nhất thiết xuất hiện đồng đều ở mọi nơ-ron và mọi batch. Một đơn vị có thể bão hòa trên một nhóm dữ liệu nhưng hoạt động bình thường trên nhóm khác. Do đó nên đo **phân phối tiền kích hoạt** \(z\), tỷ lệ mẫu vào vùng biên và chuẩn gradient theo từng tầng, thay vì chỉ quan sát loss.

### 3.4. Sigmoid ở đầu ra không giống sigmoid trong tầng ẩn

Sigmoid vẫn rất hữu ích để biểu diễn xác suất nhị phân \(p(y=1\mid x)\) tại **đầu ra**. Với logit \(z\), \(p=\sigma(z)\), và hàm mất mát binary cross-entropy:

\[
L=-y\ln p-(1-y)\ln(1-p),\qquad y\in\{0,1\}.
\]

Nếu lấy đạo hàm chính xác theo **logit**:

\[
\boxed{\frac{\partial L}{\partial z}=p-y.}
\]

Kết quả này cho thấy gradient của BCE đối với logit **không đơn giản bằng** một hằng số nhân với \(\sigma'(z)\) như khi dùng MSE trên đầu ra sigmoid. Khi mô hình dự đoán rất sai và tự tin, \(|p-y|\) vẫn có thể lớn. Trong thực tế dùng `torch.nn.BCEWithLogitsLoss` với **logits**, không tự sigmoid rồi dùng log bằng các phép toán dễ mất ổn định số.

Tương tự, với softmax và cross-entropy nhiều lớp, đạo hàm theo logit lớp \(k\) là \(p_k-y_k\) nếu \(y\) là phân phối mục tiêu. Điều này giúp huấn luyện đầu ra xác suất ổn định hơn. Tuy nhiên, **nó không loại bỏ bão hòa tại các tầng ẩn** nằm phía trước đầu ra.

## 4. ReLU: tránh bão hòa phía dương nhưng có thể “chết”

### 4.1. Định nghĩa và đạo hàm

Rectified Linear Unit:

\[
\boxed{\operatorname{ReLU}(z)=\max(0,z).}
\]

Đạo hàm theo quy ước thường dùng trong PyTorch:

\[
\operatorname{ReLU}'(z)=
\begin{cases}
0,&z\leq0,\\
1,&z>0.
\end{cases}
\]

Hàm ReLU **không khả vi tại \(z=0\)** theo nghĩa đạo hàm hai phía; thư viện autograd cần chọn một giá trị gradient quy ước, PyTorch dùng 0 ở điểm này.

Khi \(z>0\), ReLU có đạo hàm 1, nên không bị bão hòa phía dương như sigmoid/tanh. Điều này thường giúp mạng sâu lan truyền gradient thuận lợi hơn. Khi \(z\leq0\), đầu ra bằng 0 và gradient qua nơ-ron đó bằng 0.

### 4.2. ReLU thưa là bình thường; dying ReLU là vấn đề kéo dài

Giả sử một nơ-ron ReLU nhận \(z\) âm cho **30% mẫu** và dương cho **70% mẫu**. Đầu ra bằng 0 ở 30% mẫu là một kiểu **kích hoạt thưa** (*sparsity*) thông thường; nơ-ron vẫn có thể học qua các mẫu dương.

Ngược lại, nếu nơ-ron nhận \(z\leq0\) trên toàn bộ dữ liệu huấn luyện đang xét, gradient qua ReLU đối với trọng số và bias của chính nơ-ron đó có thể bằng 0 ở mọi batch. Nơ-ron khó thoát khỏi trạng thái này bằng gradient của loss từ chính nhánh ấy. Đây là **dying ReLU**.

Không có một ngưỡng tỷ lệ 0 phổ quát để tuyên bố nơ-ron chết. Đánh giá hợp lý cần xét **nhiều batch, toàn tập train, điều kiện đầu vào và xu hướng qua các epoch**. Nơ-ron có thể không hoạt động trên train hiện tại nhưng kích hoạt lại nếu phân phối dữ liệu hoặc các tầng trước thay đổi.

### 4.3. Ví dụ tính tay: một nơ-ron không thể cập nhật qua ReLU

Cho một nơ-ron:

\[
z=wx+b,\quad a=\operatorname{ReLU}(z),
\quad L=\tfrac12(a-y)^2.
\]

Giả sử \(x=2\), \(w=-1\), \(b=-1\), \(y=1\):

\[
z=(-1)\cdot2-1=-3,\quad a=0,\quad L=\tfrac12.
\]

Đạo hàm theo trọng số:

\[
\frac{\partial L}{\partial w}
=(a-y)\operatorname{ReLU}'(z)x
=(-1)\cdot0\cdot2=0.
\]

Tương tự, \(\partial L/\partial b=0\). **Loss vẫn dương nhưng gradient từ nhánh ReLU về \(w,b\) bằng 0.**

Nếu thay ReLU bằng **Leaky ReLU** với hệ số dốc âm \(\alpha=0{,}01\):

\[
\phi(z)=\begin{cases}z,&z>0,\\ \alpha z,&z\leq0,\end{cases}
\]

thì \(a=-0{,}03\), \(\phi'(z)=0{,}01\) và:

\[
\frac{\partial L}{\partial w}
=(a-1)\cdot0{,}01\cdot2
=-0{,}0206.
\]

Gradient không bằng 0, nhưng vẫn nhỏ. Leaky ReLU **giảm nguy cơ gradient bằng 0 trên phía âm**, không bảo đảm mọi nơ-ron học tốt hoặc luôn khắc phục được các nguyên nhân khác.

### 4.4. Vì sao ReLU có thể chết?

| Nguyên nhân | Cơ chế | Dấu hiệu cần kiểm tra |
| --- | --- | --- |
| Trọng số/bias khởi tạo lệch | Phần lớn \(z\) âm ngay từ đầu | Histogram của \(z\) ở bước 0 |
| Learning rate quá lớn | Một lần cập nhật đẩy \(z\) sang phía âm trên nhiều mẫu | Tỷ lệ nơ-ron không hoạt động tăng đột ngột sau một bước |
| Đầu vào lệch phân phối/thang đo | Nơ-ron thường nhận tổng có dấu âm | Thống kê đầu vào, mean/std theo feature |
| Kiến trúc quá sâu hoặc thiếu chuẩn hóa | Phân phối activation dịch chuyển qua tầng | Phân phối \(z\) thay đổi mạnh giữa các tầng |
| Dữ liệu bị lệch hoặc quá ít | Nơ-ron không gặp các tình huống khiến nó hoạt động | Tỷ lệ hoạt động trên nhiều nhóm dữ liệu |

**Sự hồi phục có điều kiện:** một nơ-ron đã không nhận gradient qua ReLU có thể được kích hoạt trở lại nếu **đầu vào của nó đổi** do tầng trước được cập nhật, hoặc tham số/bias của nó thay đổi vì cơ chế ngoài gradient trực tiếp, hoặc phân phối dữ liệu đổi. Vì vậy, dying ReLU nên hiểu là nguy cơ **mất khả năng học hữu ích trong điều kiện đang huấn luyện**, không phải định lý rằng một khi bằng 0 thì vĩnh viễn không thể hoạt động.

## 5. So sánh các hàm kích hoạt để lựa chọn

| Hàm | Định nghĩa cốt lõi | Vùng gradient nhỏ/0 | Đặc điểm cần lưu ý |
| --- | --- | --- | --- |
| Sigmoid | \(1/(1+e^{-z})\) | Hai phía khi \(|z|\) lớn | Đầu ra \((0,1)\); phù hợp xác suất/điều khiển gate |
| Tanh | \(\tanh z\) | Hai phía khi \(|z|\) lớn | Đầu ra quanh 0; có thể bão hòa ở \(\pm1\) |
| ReLU | \(\max(0,z)\) | Bằng 0 khi \(z\leq0\) | Rẻ, không bão hòa phía dương; nguy cơ dying ReLU |
| Leaky ReLU | \(z\) hoặc \(\alpha z\) phía âm | Phía âm có slope \(\alpha>0\) | Giảm nhánh gradient bằng 0, thêm siêu tham số |
| PReLU | Như Leaky ReLU, \(\alpha\) được học | Phụ thuộc giá trị slope học được | Thêm tham số, cần theo dõi slope |
| ELU | \(z\) phía dương, \(\alpha(e^z-1)\) phía âm | Phía âm bão hòa khi \(z\to-\infty\) | Gradient không bằng 0 với \(z\) âm hữu hạn nhưng có thể rất nhỏ |
| GELU | \(z\Phi(z)\), \(\Phi\) là CDF chuẩn | Đạo hàm thay đổi trơn, đuôi âm nhỏ | Phổ biến trong Transformer; chi phí cao hơn ReLU |
| SiLU/Swish | \(z\sigma(z)\) | Đuôi âm rất nhỏ | Trơn, phổ biến trong một số mạng hiện đại |

**Không có hàm kích hoạt tốt nhất trong mọi trường hợp.** Ví dụ:

- Với MLP/CNN đơn giản, ReLU là baseline đáng thử; Leaky ReLU có thể hữu ích nếu nhiều nơ-ron chết.
- Với mạng Transformer, GELU hoặc SiLU thường được lựa chọn theo thiết kế cụ thể của kiến trúc.
- Trong LSTM/GRU, sigmoid ở *gate* và tanh ở *candidate/state* có ý nghĩa điều khiển luồng thông tin; không thể tùy tiện thay toàn bộ bằng ReLU mà không thay đổi hành vi của mô hình.
- Ở đầu ra phân loại nhị phân, sigmoid có thể dùng để **diễn giải xác suất**, nhưng loss khi huấn luyện nên được tính ổn định từ logit khi dùng BCE.

Những hàm trơn như GELU/SiLU không xóa bỏ mọi vấn đề gradient. Ở các đuôi phân phối, độ lớn đạo hàm vẫn có thể rất nhỏ và kết quả còn phụ thuộc khởi tạo, normalization, scale và optimizer.

## 6. Khởi tạo trọng số và bảo toàn tín hiệu

### 6.1. Vì sao khởi tạo quan trọng?

Nếu mọi trọng số đều bằng 0, các nơ-ron đối xứng trong cùng tầng thường nhận gradient giống nhau, làm cản trở việc học đặc trưng đa dạng. Nếu trọng số quá lớn, các nơ-ron sigmoid/tanh có thể bão hòa hoặc mô hình sinh activation quá lớn. Nếu trọng số quá nhỏ, tín hiệu và gradient có thể teo dần qua mạng sâu.

Mục tiêu của các chiến lược khởi tạo là đưa phương sai activation và gradient vào vùng phù hợp **ngay từ đầu**, dựa trên fan-in/fan-out và hàm kích hoạt.

Cho tầng tuyến tính:

\[
z_j=\sum_{i=1}^{n_{\mathrm{in}}}w_{ji}x_i.
\]

Nếu \(x_i\) và \(w_{ji}\) đủ gần các giả định độc lập, trung bình bằng 0, cùng phương sai và bias bằng 0, ta có gần đúng:

\[
\operatorname{Var}(z_j)
\approx n_{\mathrm{in}}\operatorname{Var}(w_{ji})
\operatorname{Var}(x_i).
\]

Công thức giúp giải thích vì sao trọng số nên nhỏ hơn khi **số đầu vào \(n_{\mathrm{in}}\)** lớn. Đây là xấp xỉ, không phải bảo đảm cho dữ liệu có tương quan, kiến trúc đặc biệt hay nhiều tầng phi tuyến.

### 6.2. Xavier/Glorot

Khởi tạo Xavier dạng normal thường lấy:

\[
\boxed{\operatorname{Var}(W)=\frac{2}{n_{\mathrm{in}}+n_{\mathrm{out}}}.}
\]

Dạng uniform lấy \(W\sim U(-a,a)\), với:

\[
a=\sqrt{\frac{6}{n_{\mathrm{in}}+n_{\mathrm{out}}}}.
\]

Đây là lựa chọn phổ biến cho lớp linear và nhiều mạng dùng tanh (với gain được cân nhắc theo hàm kích hoạt). Xavier cố gắng cân bằng thang tín hiệu theo cả forward và backward trong một số giả định gần đúng. Nó **không đảm bảo** sigmoid/tanh sẽ không bão hòa khi dữ liệu hoặc tham số tiếp tục biến đổi trong huấn luyện.

### 6.3. He/Kaiming cho ReLU

Với ReLU, khoảng một nửa phía đầu vào đối xứng bị đưa về 0. Trong các giả định thường dùng, để duy trì quy mô moment bậc hai của activation, He normal chọn:

\[
\boxed{\operatorname{Var}(W)\approx\frac{2}{n_{\mathrm{in}}}.}
\]

Với Leaky ReLU có hệ số \(\alpha\) ở phía âm, một biến thể là:

\[
\boxed{
\operatorname{Var}(W)\approx
\frac{2}{(1+\alpha^2)n_{\mathrm{in}}}.}
\]

Các công thức này có giả định thống kê; không phải bảo đảm gradient không mất hoặc mọi ReLU đều hoạt động. Với các mạng sâu, residual connections, normalization, quy mô batch và mô hình hóa sự phân phối activation đều quan trọng.

### 6.4. Áp dụng bằng PyTorch

```python
import torch
from torch import nn

torch.manual_seed(42)

class MLP(nn.Module):
    def __init__(self, activation: str = "relu"):
        super().__init__()
        self.fc1 = nn.Linear(20, 64)
        self.fc2 = nn.Linear(64, 32)
        self.out = nn.Linear(32, 3)
        if activation == "relu":
            self.act = nn.ReLU()
        elif activation == "leaky_relu":
            self.act = nn.LeakyReLU(negative_slope=0.01)
        elif activation == "tanh":
            self.act = nn.Tanh()
        else:
            raise ValueError("Unknown activation")

        for layer in (self.fc1, self.fc2):
            if activation == "relu":
                nn.init.kaiming_normal_(
                    layer.weight, mode="fan_in", nonlinearity="relu"
                )
            elif activation == "leaky_relu":
                nn.init.kaiming_normal_(
                    layer.weight, a=0.01,
                    mode="fan_in", nonlinearity="leaky_relu"
                )
            else:
                nn.init.xavier_uniform_(
                    layer.weight,
                    gain=nn.init.calculate_gain("tanh"),
                )
            nn.init.zeros_(layer.bias)

        nn.init.xavier_uniform_(self.out.weight)
        nn.init.zeros_(self.out.bias)

    def forward(self, x):
        x = self.act(self.fc1(x))
        x = self.act(self.fc2(x))
        return self.out(x)  # logits: chưa softmax

model = MLP("relu")
logits = model(torch.randn(8, 20))
assert logits.shape == (8, 3)
```

Khởi tạo đầu ra được lựa chọn riêng vì lớp cuối là **linear tạo logits**. Khi thay hàm kích hoạt, chiều sâu hoặc cách dùng chuẩn hóa, hãy kiểm tra cách khởi tạo trong đúng kiến trúc đang thử; không mặc định một khởi tạo luôn tốt hơn mọi cách còn lại.

### 6.5. Bảo toàn chuẩn dữ liệu đầu vào

Trước khi xem xét khởi tạo, kiểm tra quy mô đầu vào:

- Ảnh: xử lý `uint8`, tỉ lệ \([0,255]\) so với \([0,1]\), chuẩn hóa từng kênh theo thống kê phù hợp.
- Âm thanh: chuẩn hóa mức tín hiệu, cấu hình log-mel, cách tính năng lượng và sự khác nhau giữa thiết bị ghi âm.
- Văn bản: embedding/tokenizer tương thích với mô hình tiền huấn luyện; không tùy tiện scale token ID.
- Chuỗi thời gian: chuẩn hóa theo biến, xử lý ngoại lai và giá trị thiếu, chỉ ước lượng thống kê từ train và lịch sử có sẵn.
- Đồ thị: thuộc tính nút/cạnh có cùng đơn vị và thang số hợp lý, tách ranh giới dữ liệu theo giao thức inductive/transductive.

**Mọi mean/std hoặc tham số tiền xử lý ước lượng từ dữ liệu phải được fit trên train**, sau đó dùng lại cho validation/test. Tính từ toàn bộ dữ liệu trước khi chia sẽ gây rò rỉ và làm sai lệch so sánh giữa các kiến trúc.

## 7. Các biện pháp khắc phục theo nguyên nhân

| Vấn đề quan sát | Can thiệp nên thử | Điều phải kiểm chứng |
| --- | --- | --- |
| Sigmoid/tanh ở tầng ẩn thường nhận \(|z|\) lớn | Scale dữ liệu, Xavier phù hợp, giảm learning rate hoặc thêm normalization | Phân phối \(z\), \(|\phi'(z)|\), gradient theo tầng |
| ReLU có tỷ lệ nơ-ron không hoạt động rất cao ngay từ đầu | Kiểm tra preprocessing và He initialization; tránh bias quá âm | Tỷ lệ active theo nơ-ron trên nhiều batch |
| Số nơ-ron ReLU chết tăng mạnh sau optimizer step | Giảm learning rate, cân nhắc warm-up, gradient clipping khi có gradient lớn | Theo dõi activation trước/sau bước cập nhật |
| ReLU chết kéo dài | Thử Leaky ReLU/PReLU/GELU/SiLU, hoặc thay đổi kiến trúc | So sánh chất lượng, latency và tỷ lệ active |
| Gradient ở tầng đầu quá nhỏ trong mạng sâu | Residual connections, normalization, khởi tạo phù hợp | Chuẩn gradient từng tầng, tốc độ hội tụ |
| Loss lớn, output tự tin sai | Kiểm tra loss dùng logits đúng cách (BCEWithLogits/CrossEntropy), label và dữ liệu | Gradient đầu ra, chất lượng xác suất và nhãn |
| Gradient đột biến, NaN/Inf | Giảm learning rate, kiểm tra scale/loss, clipping và mixed precision | Log gradient, phát hiện giá trị không hữu hạn |

### 7.1. Normalization giúp gì?

BatchNorm, LayerNorm hoặc các chuẩn hóa khác có thể ổn định thang activation ở một số kiến trúc, khiến ít đầu vào rơi vào vùng cực đoan. Tuy nhiên:

- **BatchNorm** dùng thống kê minibatch trong train và thường dùng running statistics trong eval; phải gọi `model.train()`/`model.eval()` đúng chế độ.
- **LayerNorm** chuẩn hóa theo những chiều đã chỉ định trong từng mẫu, không giống BatchNorm về chiều và nguồn thống kê.
- Chuẩn hóa không thể cứu mọi nơ-ron ReLU chết, vì còn phụ thuộc vị trí layer và các tham số scale/shift.
- Các kiến trúc có normalizer và residual thường đi kèm quy ước khởi tạo riêng; thay từng thành phần có thể làm thay đổi hành vi toàn mạng.

### 7.2. Residual connection và dòng gradient

Với block:

\[
y=x+F_\theta(x),
\]

đạo hàm theo \(x\):

\[
\frac{\partial y}{\partial x}
=I+\frac{\partial F_\theta(x)}{\partial x}.
\]

Thành phần đường tắt \(I\) giúp gradient có thêm con đường truyền qua block, giảm sự phụ thuộc hoàn toàn vào đạo hàm các tầng trong \(F\). Tuy nhiên, các gradient từ hai đường có thể tương tác, nên residual **không phải đảm bảo tuyệt đối** không vanishing hoặc exploding.

### 7.3. Không “chữa” mất gradient chỉ bằng tăng learning rate

Khi gradient đã gần bằng 0 vì bão hòa, tăng learning rate có thể **không cải thiện đáng kể** bước cập nhật; tăng quá mạnh thậm chí đẩy nhiều nơ-ron vào vùng bão hòa hoặc làm ReLU chết. Cần xác định **vì sao** gradient nhỏ: đạo hàm kích hoạt, scale đầu vào, đường truyền sâu, loss, dtype hay optimizer.

Gradient clipping hữu ích hơn với **gradient quá lớn**; nó không tự làm gradient nhỏ trở nên lớn. Thử thay kích hoạt, khởi tạo và normalization nên dựa vào cùng giao thức đánh giá.

## 8. Thí nghiệm PyTorch: nhìn trực tiếp bão hòa và dying ReLU

### 8.1. Đo đạo hàm ở vùng bão hòa

Ví dụ chạy trên CPU để dễ tái lập, dùng `float64` nhằm hạn chế làm tròn ở những vùng gần bão hòa:

```python
import torch

torch.set_printoptions(precision=8, sci_mode=False)

z = torch.tensor([-8.0, 0.0, 8.0],
                 dtype=torch.float64, requires_grad=True)
sigmoid_sum = torch.sigmoid(z).sum()
sigmoid_sum.backward()
print("sigmoid(z):", torch.sigmoid(z.detach()))
print("sigmoid'(z):", z.grad)

t = torch.tensor([-4.0, 0.0, 4.0],
                 dtype=torch.float64, requires_grad=True)
tanh_sum = torch.tanh(t).sum()
tanh_sum.backward()
print("tanh(z):", torch.tanh(t.detach()))
print("tanh'(z):", t.grad)

assert z.grad[1] > z.grad[0]
assert z.grad[1] > z.grad[2]
assert t.grad[1] > t.grad[0]
assert t.grad[1] > t.grad[2]
```

Chạy đoạn mã sẽ thấy đạo hàm của sigmoid/tanh nhỏ ở hai phía và lớn hơn ở trung tâm. Khi thay các điểm \(\pm8\) hoặc \(\pm4\) bằng giá trị biên lớn hơn, cần chú ý **độ chính xác số**: một số giá trị có thể bị làm tròn về 0 hoặc 1, đặc biệt với float16/float32.

### 8.2. Dying ReLU tạo gradient bằng 0 dù loss khác 0

Đặt trọng số và bias âm, đầu vào toàn dương, và nhãn đích khác 0:

```python
import torch
import torch.nn.functional as F

torch.manual_seed(7)
x = torch.tensor([[1.0], [2.0], [3.0]])
target = torch.ones_like(x)

weight_relu = torch.tensor([[-1.0]], requires_grad=True)
bias_relu = torch.tensor([-1.0], requires_grad=True)
z_relu = F.linear(x, weight_relu, bias_relu)
pred_relu = F.relu(z_relu)
loss_relu = F.mse_loss(pred_relu, target)
loss_relu.backward()

print("ReLU pred:", pred_relu.detach().flatten().tolist())
print("ReLU loss:", loss_relu.item())
print("ReLU weight grad:", weight_relu.grad.item())
print("ReLU bias grad:", bias_relu.grad.item())

assert loss_relu.item() > 0
assert weight_relu.grad.item() == 0.0
assert bias_relu.grad.item() == 0.0

# Lặp cùng điều kiện đầu vào và loss, chỉ thay kích hoạt.
weight_leaky = torch.tensor([[-1.0]], requires_grad=True)
bias_leaky = torch.tensor([-1.0], requires_grad=True)
z_leaky = F.linear(x, weight_leaky, bias_leaky)
pred_leaky = F.leaky_relu(z_leaky, negative_slope=0.01)
loss_leaky = F.mse_loss(pred_leaky, target)
loss_leaky.backward()

print("Leaky weight grad:", weight_leaky.grad.item())
print("Leaky bias grad:", bias_leaky.grad.item())
assert abs(weight_leaky.grad.item()) > 0
assert abs(bias_leaky.grad.item()) > 0
```

Đây là thí nghiệm kiểm tra **cơ chế gradient trong một cấu hình cụ thể**. Nó chưa chứng minh Leaky ReLU sẽ đạt chất lượng tốt hơn ReLU trên tập dữ liệu thực. Trong một mạng nhiều tầng, việc thay hàm kích hoạt còn thay đổi phân phối activation, điều kiện tối ưu, tốc độ và đôi khi kết quả cuối cùng.

### 8.3. Theo dõi tỷ lệ nơ-ron hoạt động

Một cách kiểm tra dying ReLU của lớp ẩn là đo tỷ lệ mẫu có tiền kích hoạt \(z>0\) cho **từng nơ-ron**, rồi quan sát qua nhiều batch:

```python
import torch
from torch import nn

torch.manual_seed(42)
model = nn.Sequential(
    nn.Linear(10, 32),
    nn.ReLU(),
    nn.Linear(32, 2),
)

# Chỉ minh họa với một tensor dữ liệu đã có sẵn.
x_train = torch.randn(500, 10)

model.eval()
with torch.inference_mode():
    z = model[0](x_train)                 # [500, 32], trước ReLU
    active_fraction = (z > 0).float().mean(dim=0)
    inactive_fraction = 1.0 - active_fraction
    no_active_sample = (active_fraction == 0).sum().item()

print("Active ratio of first 5 units:",
      active_fraction[:5].tolist())
print("Number of never-active units:", no_active_sample)
print("Mean inactive fraction:", inactive_fraction.mean().item())
```

Để áp dụng vào huấn luyện thật, nên tích lũy số lần \(z>0\) cho từng nơ-ron trên **nhiều batch train**, ghi thống kê trước/sau các epoch và phân nhóm dữ liệu (nếu phù hợp). Nếu `active_fraction == 0` trên một lô nhỏ, đó chỉ là tín hiệu cần theo dõi thêm; không đủ kết luận nơ-ron không hoạt động trên toàn bộ phân phối.

Có thể kiểm tra thêm:

- Histogram \(z\) **trước kích hoạt** theo từng tầng, không chỉ đầu ra sau ReLU.
- Phần trăm \(|z|>4\) với tanh hoặc \(|z|>8\) với sigmoid như **ngưỡng chẩn đoán tùy chọn**, không phải định nghĩa toán học cố định.
- Giá trị trung bình, trung vị và phân vị của \(|\phi'(z)|\).
- Chuẩn gradient \(\|\nabla_{W_l}L\|_2\) theo tầng, tỷ lệ cập nhật tương đối \(\|\Delta W_l\|/\|W_l\|\), kiểm tra NaN/Inf.
- Loss/metric của train **và** validation để xem vấn đề có tác động đến khả năng khái quát hay không.

### 8.4. Theo dõi gradient theo từng tầng

```python
import torch
import torch.nn.functional as F

torch.manual_seed(123)
model = nn.Sequential(
    nn.Linear(10, 32),
    nn.ReLU(),
    nn.Linear(32, 2),
)

inputs = torch.randn(64, 10)
labels = torch.randint(0, 2, (64,))
optimizer = torch.optim.SGD(model.parameters(), lr=0.05)

optimizer.zero_grad(set_to_none=True)
logits = model(inputs)
loss = F.cross_entropy(logits, labels)
loss.backward()

for name, param in model.named_parameters():
    grad = param.grad
    norm = grad.norm().item() if grad is not None else None
    print(name, "gradient norm:", norm)

optimizer.step()
```

Một gradient norm nhỏ chưa tự chứng minh bão hòa: tham số có thể gần điểm tối ưu, loss phù hợp, hoặc gradient bị ảnh hưởng bởi cách lấy trung bình batch. Nên kết hợp **gradient norm + histogram tiền kích hoạt + xu hướng loss + metric**.

## 9. Thiết kế thí nghiệm so sánh kích hoạt và khởi tạo

Muốn kết luận một phương án hạn chế bão hòa hoặc dying ReLU tốt hơn, hãy dùng cùng dữ liệu và giao thức đo:

### 9.1. Câu hỏi thực nghiệm

Ví dụ: “Trên MLP 6 tầng cho dữ liệu phân loại, kết hợp **ReLU + He** có giúp duy trì gradient tốt hơn **sigmoid + Xavier** không? Nếu thay bằng **Leaky ReLU + He phù hợp**, số nơ-ron không hoạt động có giảm và F1 có cải thiện không?”

**Các cấu hình minh họa cần so sánh:**

| Cấu hình | Kích hoạt tầng ẩn | Khởi tạo | Điều muốn kiểm tra |
| --- | --- | --- | --- |
| A | Sigmoid | Xavier | Tỷ lệ bão hòa hai phía, tốc độ học |
| B | Tanh | Xavier với gain phù hợp | Phân phối \(z\), gradient tầng đầu |
| C | ReLU | He/Kaiming | Tỷ lệ active, dead-unit, loss |
| D | Leaky ReLU (\(\alpha=0{,}01\)) | He/Kaiming cho Leaky ReLU | Gradient phía âm và chất lượng |

Không nên tuyên bố cấu hình nào thắng trước khi có số liệu. Cũng không nên dùng kết quả ở một dataset để khẳng định luôn đúng cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

### 9.2. Quy trình tối thiểu

1. **Cố định dữ liệu:** chia train/validation/test theo mẫu độc lập, người dùng, thiết bị hoặc thời gian tùy bài toán. Fit mọi scaler/encoder chỉ trên train.
2. **Giữ phạm vi so sánh nhất quán:** cùng độ rộng, số tầng, loss, optimizer, lịch learning rate, batch size, số epoch và ngân sách tính toán, trừ biến đang kiểm tra.
3. **Đặt seed và chạy lặp:** một seed chưa đủ để đánh giá tính ổn định; báo cáo trung bình và độ biến thiên trên nhiều lần chạy độc lập nếu nguồn lực cho phép.
4. **Ghi thống kê gradient:** chuẩn gradient theo tầng; tỷ lệ activation gần bão hòa (sigmoid/tanh) hoặc không hoạt động (ReLU); histogram \(z\) ở đầu/một số epoch/cuối.
5. **Đo hiệu năng nhiệm vụ:** train/val loss, macro-F1 hoặc metric phù hợp, số epoch hội tụ, latency, throughput và peak memory khi cần.
6. **Chọn bằng validation; đánh giá test cuối:** nếu dùng test để chọn activation, khởi tạo hoặc learning rate, kết quả test mất vai trò đánh giá độc lập.

Khi so sánh activation với kiến trúc hoặc init, **khác biệt về khởi tạo là một phần của điều kiện thí nghiệm**. Có thể thiết kế thêm thí nghiệm tách riêng ảnh hưởng của activation và initialization (ví dụ factorial design), nhưng phải bảo đảm từng cặp tương thích và công bố các yếu tố được thay đổi.

### 9.3. Một biểu mẫu báo cáo

| Metric | Cấu hình A | Cấu hình B | Cấu hình C | Cấu hình D |
| --- | --- | --- | --- | --- |
| Train loss cuối | Điền kết quả | Điền kết quả | Điền kết quả | Điền kết quả |
| Validation metric tốt nhất | Điền kết quả | Điền kết quả | Điền kết quả | Điền kết quả |
| Tỷ lệ nơ-ron không hoạt động | Điền kết quả | Điền kết quả | Điền kết quả | Điền kết quả |
| Tỷ lệ \(|z|\) vượt ngưỡng chẩn đoán | Điền kết quả | Điền kết quả | Điền kết quả | Điền kết quả |
| Gradient norm tầng đầu | Điền kết quả | Điền kết quả | Điền kết quả | Điền kết quả |
| Thời gian/epoch | Điền kết quả | Điền kết quả | Điền kết quả | Điền kết quả |
| Peak memory | Điền kết quả | Điền kết quả | Điền kết quả | Điền kết quả |

Không ghi các số giả định như số đo thực nghiệm. Nếu không đo một chỉ số, hãy ghi “chưa đo”. Khi tỷ lệ chết/bão hòa khác định nghĩa giữa các hàm, phải ghi rõ **cách tính**; không so sánh trực tiếp tỷ lệ “zero activation” của ReLU với đầu ra của sigmoid, vì sigmoid trong số thực về lý thuyết luôn dương.

## 10. Ý nghĩa trong năm miền dữ liệu học sâu

| Miền | Tình huống dễ gặp | Hậu quả khi gradient kém | Điều nên kiểm tra |
| --- | --- | --- | --- |
| **Ảnh** | CNN sâu với ReLU, ảnh lệch cường độ hoặc khởi tạo không phù hợp | Một số bộ lọc hiếm hoạt động, đặc trưng kém đa dạng | Phân phối kênh ảnh, activation/gradient theo block, He init |
| **Âm thanh** | Mạng xử lý log-mel có giá trị rất âm hoặc thay đổi mức tín hiệu | Nhiều đơn vị ReLU không hoạt động với một nhóm âm thanh | Chuẩn hóa log-mel, tỷ lệ active theo môi trường/micro |
| **Văn bản** | MLP trong Transformer dùng GELU/SiLU, gate sigmoid trong một số kiến trúc | Khó cập nhật phần biểu diễn hoặc gate ở vùng cực đoan | LayerNorm, histogram đầu vào FFN/gate, gradient theo tầng |
| **Chuỗi thời gian** | RNN/LSTM/GRU dài, đặc trưng cảm biến khác thang đo | Tín hiệu từ mốc xa suy yếu; gate có thể bão hòa | Chuẩn hóa theo biến, gradient theo thời gian, clipping và gate |
| **Đồ thị** | GNN nhiều tầng, thuộc tính nút/cạnh phân bố lệch | Một số đặc trưng kém hoạt động hoặc gradient khó truyền | Tỷ lệ active theo nút/loại cạnh, normalization, độ sâu và sampling |

Ví dụ **dự báo lỗi thiết bị bằng chuỗi thời gian**: nếu nhiệt độ đo theo hàng trăm độ, rung động theo giá trị nhỏ dưới 1 và cùng đưa vào MLP chưa chuẩn hóa, một số nơ-ron có thể nhận \(z\) rất lớn hoặc rất âm. Khi thay `tanh` bằng ReLU, hiện tượng bão hòa hai phía của tanh có thể giảm, nhưng những nơ-ron nhận \(z<0\) thường xuyên lại có nguy cơ không hoạt động. Phương án thử nghiệm hợp lý là so sánh **tiền xử lý train-only, khởi tạo và kích hoạt** trên các khoảng thời gian validation độc lập, đồng thời theo dõi gradient và độ chính xác dự báo sự cố.

Ví dụ **phân loại ảnh lỗi bề mặt**: nếu một lớp ReLU chỉ hoạt động với ảnh sáng trong train nhưng không hoạt động với ảnh tối ở validation, đó có thể là sự thay đổi phân phối dữ liệu, không hẳn dying ReLU toàn cục. Thay hàm kích hoạt không thay thế cho việc kiểm soát ánh sáng, cân bằng dữ liệu và đánh giá theo camera/lô sản phẩm.

Ví dụ **mô hình ngôn ngữ**: sigmoid/tanh trong những gate có thể chủ động giới hạn tín hiệu để điều khiển trạng thái, nên “đạo hàm nhỏ ở một số gate” không tự động là lỗi. Cần hiểu vai trò của gate trong kiến trúc, mục tiêu loss và luồng gradient đầy đủ.

## 11. Bài tập thực hành

Hãy tự giải trước khi xem phần đáp án.

### Bài 1 — Đạo hàm sigmoid

Một nơ-ron có đầu vào trước kích hoạt \(z=0\) hoặc \(z=8\). Tính đạo hàm sigmoid trong hai trường hợp. Nếu \(\partial L/\partial a=1\) và \(x=1\), gradient theo trọng số khác nhau ra sao? Giả sử không có nhánh tính toán khác.

### Bài 2 — Bão hòa của tanh

Với \(z=0\), \(z=4\) và \(z=-4\), tính \(\tanh'(z)\). Giải thích vì sao tanh có đầu ra đối xứng quanh 0 vẫn có thể gây vanishing gradient.

### Bài 3 — Dying ReLU

Một nơ-ron có \(x\in\{1,2,3\}\), \(w=-1\), \(b=-1\), kích hoạt ReLU. Hãy tính đầu ra trên ba mẫu, cho biết gradient từ loss qua ReLU về \(w,b\), và đề xuất hai hướng khắc phục. Có thể khẳng định nơ-ron sẽ không bao giờ hoạt động trên mọi dữ liệu tương lai không?

### Bài 4 — Chọn khởi tạo

Một tầng Linear có \(\mathrm{fan\_in}=128\), \(\mathrm{fan\_out}=256\). Tính phương sai trọng số theo Xavier normal và He normal cho ReLU. Giải thích vì sao hai giá trị khác nhau và tại sao không nên thay thế phương pháp khởi tạo mà bỏ qua hàm kích hoạt.

### Bài 5 — Đầu ra sigmoid và BCE

Cho nhãn thật \(y=1\), logit \(z=-8\) và \(p=\sigma(z)\). Tính xấp xỉ \(p\) và đạo hàm của BCE theo \(z\). Vì sao không thể suy ra rằng gradient theo logit của BCE bắt buộc rất nhỏ chỉ vì sigmoid đang ở vùng bão hòa?

### Bài 6 — Thiết kế thực nghiệm

Một nhóm thấy 80% đầu ra của ReLU bằng 0 trên **một minibatch**, kết luận mô hình có 80% nơ-ron chết, rồi đổi sang GELU và đo accuracy trên test nhiều lần để chọn learning rate. Hãy chỉ ra ít nhất ba lỗi phương pháp và nêu cách làm đúng.

### Đáp án tự đối chiếu

**Bài 1.** \(\sigma'(0)=0{,}25\). Với \(z=8\):

\[
\sigma'(8)=\sigma(8)(1-\sigma(8))
\approx0{,}000335.
\]

Khi hai nhân tử còn lại đều bằng 1, gradient theo \(w\) lần lượt khoảng \(0{,}25\) và \(0{,}000335\). Tỷ lệ xấp xỉ 746, minh họa gradient bị thu nhỏ khi bão hòa.

**Bài 2.** \(\tanh'(0)=1\); \(\tanh'(4)=\tanh'(-4)\approx0{,}001341\). Tanh đối xứng quanh 0 nhưng đạo hàm nhỏ ở cả đuôi âm lẫn đuôi dương. Khi nhiều tầng có đầu vào ở vùng biên, tích các đạo hàm có thể làm gradient nhỏ đi.

**Bài 3.** Các giá trị \(z=-2,-3,-4\), nên cả ba đầu ra ReLU đều bằng 0; gradient qua ReLU về \(w,b\) bằng 0 từ những mẫu này. Có thể thử chuẩn hóa dữ liệu/đổi cách khởi tạo, giảm learning rate hoặc Leaky ReLU. Không thể kết luận nơ-ron sẽ không bao giờ hoạt động trên dữ liệu khác hay khi các tầng trước thay đổi.

**Bài 4.**

\[
\begin{aligned}
\operatorname{Var}_{\mathrm{Xavier}}(W)
&=\frac{2}{128+256}=\frac{1}{192}
\approx0{,}005208,\\
\operatorname{Var}_{\mathrm{He}}(W)
&=\frac{2}{128}=\frac{1}{64}
=0{,}015625.
\end{aligned}
\]

Xavier dùng cả fan-in và fan-out trong công thức, còn He cho ReLU bù đắp việc một phần tín hiệu phía âm bị đưa về 0 dưới giả định thống kê gần đúng.

**Bài 5.** \(\sigma(-8)\approx0{,}000335\). Đạo hàm BCE theo logit là \(p-y\approx-0{,}999665\), tức độ lớn gần 1, không gần 0. Đây là một lợi thế của việc ghép sigmoid với BCE phù hợp để huấn luyện đầu ra xác suất. Các tầng ẩn phía trước vẫn có thể bị vanishing gradient.

**Bài 6.** (1) Tỷ lệ phần tử đầu ra bằng 0 trên một batch không phải tỷ lệ **nơ-ron** không bao giờ hoạt động; cần tính theo nơ-ron trên nhiều batch/epoch. (2) Không chứng minh nguyên nhân chính của lỗi là dying ReLU; cần kiểm tra phân phối \(z\), norm gradient, loss và dữ liệu. (3) Dùng test nhiều lần để chọn learning rate làm rò rỉ thông tin đánh giá; phải dùng validation. (4) Khi so sánh GELU với ReLU cần kiểm soát cách khởi tạo, ngân sách và seed. (5) Nên báo cáo metric chất lượng, tốc độ và bộ nhớ nếu những yếu tố này ảnh hưởng triển khai.

## 12. Checklist chẩn đoán khi mô hình học chậm

1. **Loss và nhãn:** loss có đúng với logits/nhãn không? Nhãn có hợp lệ, cân bằng và không bị đảo không?
2. **Đầu vào:** dữ liệu đã được chuẩn hóa đúng miền và chỉ fit thống kê từ train chưa?
3. **Khởi tạo:** hàm kích hoạt có đi cùng Xavier/He hoặc quy tắc init phù hợp? Bias có quá lệch không?
4. **Tiền kích hoạt:** histogram \(z\) tại từng tầng có nhiều giá trị lớn về độ lớn không?
5. **Gradient:** có tầng nào gradient norm gần 0 lâu dài hoặc trở nên không hữu hạn không?
6. **ReLU:** tỷ lệ **từng nơ-ron** hoạt động trên nhiều batch là bao nhiêu? Tỷ lệ này có giảm mạnh sau một bước optimizer không?
7. **Optimizer:** learning rate có quá lớn, lịch học không phù hợp hay gradient clipping được dùng sai mục tiêu không?
8. **Kiến trúc:** normalization, residual, gate, mixed precision và độ sâu có ảnh hưởng đến luồng gradient không?
9. **Thực nghiệm:** có so sánh trên cùng dữ liệu, split, số epoch và nhiều seed? Test có được giữ độc lập?

**Điểm cần ghi nhớ:** bão hòa sigmoid/tanh làm đạo hàm gần 0 ở các vùng đầu ra cực trị; ReLU tránh bão hòa phía dương nhưng có đạo hàm bằng 0 phía không dương, tạo nguy cơ dying ReLU nếu nơ-ron liên tục không hoạt động. Khởi tạo phù hợp, chuẩn hóa dữ liệu, learning rate, lựa chọn hàm kích hoạt và kiến trúc có thể cải thiện dòng gradient. Quyết định cuối cùng nên dựa trên **quan sát activation, gradient và chất lượng mô hình trên dữ liệu đánh giá độc lập**, thay vì chỉ dựa vào tên hàm kích hoạt.
