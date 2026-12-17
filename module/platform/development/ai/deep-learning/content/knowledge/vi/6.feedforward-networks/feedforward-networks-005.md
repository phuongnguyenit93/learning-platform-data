# Biểu diễn đặc trưng phân cấp và năng lực xấp xỉ hàm

> **Chương:** Mạng truyền thẳng  
> **Module:** `AI_DEEP_LEARNING` — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả cách mạng truyền thẳng (feedforward network/MLP) biến đổi dữ liệu đầu vào thành các **biểu diễn đặc trưng liên tiếp**.
2. Giải thích vì sao nhiều lớp tuyến tính liên tiếp vẫn chỉ tương đương một phép biến đổi affine, và vì sao hàm kích hoạt phi tuyến làm tăng năng lực biểu diễn.
3. Dùng một mạng ReLU nhỏ để xây dựng hàm XOR, một ví dụ mà bộ phân loại tuyến tính đơn thuần không thể giải quyết hoàn hảo.
4. Phát biểu đúng ý nghĩa và giới hạn của **định lý xấp xỉ phổ quát** (universal approximation theorem).
5. Phân biệt **năng lực biểu diễn**, **khả năng tối ưu khi huấn luyện** và **khả năng khái quát trên dữ liệu chưa thấy**.
6. Thiết kế thí nghiệm so sánh độ sâu, độ rộng và cấu trúc mạng với các chỉ số chất lượng và chi phí có thể kiểm chứng.

## 1. Từ đặc trưng thủ công đến biểu diễn được học

Trong học máy truyền thống, người thiết kế thường xây dựng tập đặc trưng dựa trên kiến thức miền. Ví dụ, dự báo nguy cơ thiết bị gặp sự cố có thể dùng nhiệt độ trung bình, độ lệch chuẩn rung động và số lần bảo trì gần đây.

Trong học sâu, mạng nơ-ron có thể học cách **biến đổi biểu diễn** của dữ liệu qua nhiều tầng. Các tầng đầu tạo ra những tổ hợp tương đối đơn giản; những tầng sau có thể kết hợp chúng thành các đặc trưng phục vụ mục tiêu dự đoán. Các tầng được huấn luyện **cùng nhau**, dựa trên hàm mất mát của bài toán.

Điểm khác biệt không chỉ nằm ở số tầng. Một hàm số được tạo bởi nhiều phép biến đổi phi tuyến có thể biểu diễn các quan hệ mà một mô hình tuyến tính trên đầu vào ban đầu không biểu diễn được.

### 1.1. Thế nào là một đặc trưng được học?

Cho vector đầu vào \(x\in\mathbb{R}^{d_0}\). Một tầng mạng truyền thẳng tạo:

\[
z^{(l)}=W^{(l)}h^{(l-1)}+b^{(l)},\qquad
h^{(l)}=\phi^{(l)}\left(z^{(l)}\right),
\]

với \(h^{(0)}=x\). Trong đó:

- \(W^{(l)}\in\mathbb{R}^{d_l\times d_{l-1}}\): ma trận trọng số học được.
- \(b^{(l)}\in\mathbb{R}^{d_l}\): vector bias học được.
- \(\phi^{(l)}\): hàm kích hoạt, thường áp dụng theo phần tử.
- \(h^{(l)}\in\mathbb{R}^{d_l}\): **biểu diễn ẩn** ở tầng \(l\).

Mỗi thành phần của \(h^{(l)}\) có thể được xem là một đặc trưng trong không gian biểu diễn. Chúng không nhất thiết tương ứng với một khái niệm con người đặt tên được. Nhiều neuron có thể cùng mã hóa một yếu tố, và cùng một neuron có thể phản ứng với nhiều yếu tố khác nhau.

Một mạng gồm \(L\) tầng biến đổi có dạng:

\[
f_\theta(x)
=\phi^{(L)}\Bigl(W^{(L)}
  \phi^{(L-1)}\bigl(\cdots
    \phi^{(1)}(W^{(1)}x+b^{(1)})
  \cdots\bigr)+b^{(L)}\Bigr).
\]

Tập \(\theta=\{W^{(l)},b^{(l)}\}_{l=1}^{L}\) là các tham số cần học; đầu ra có thể là một logit, nhiều logits, vector embedding hoặc giá trị dự báo, tùy bài toán.

### 1.2. Một ví dụ nhận biết cách biến đổi

Xét đầu vào hai chiều \(x=(x_1,x_2)\), và hai đặc trưng phi tuyến:

\[
h_1(x)=\operatorname{ReLU}(x_1-x_2),\qquad
h_2(x)=\operatorname{ReLU}(x_2-x_1),
\]

với \(\operatorname{ReLU}(t)=\max(0,t)\).

- \(h_1\) chỉ dương khi \(x_1>x_2\).
- \(h_2\) chỉ dương khi \(x_2>x_1\).
- \(h_1+h_2=|x_1-x_2|\), cho biết **mức độ khác biệt** giữa hai tọa độ.

Như vậy mạng có thể tạo đặc trưng “chênh lệch tuyệt đối” từ các phép biến đổi đơn giản. Trong bài toán thực tế, trọng số không được gán sẵn như ví dụ mà được điều chỉnh bằng dữ liệu và thuật toán tối ưu.

### 1.3. Biểu diễn phân cấp là thành phần của hàm hợp

Một sơ đồ khái niệm:

~~~mermaid
flowchart LR
    A["Đầu vào x"] --> B["Tầng 1: tổ hợp tín hiệu cơ bản"]
    B --> C["Tầng 2: đặc trưng trung gian"]
    C --> D["Tầng 3: tương tác phức tạp hơn"]
    D --> E["Đầu ra: điểm số/dự báo"]
~~~

Toán học của sự phân cấp là **hợp thành nhiều hàm**:

\[
f=f_L\circ f_{L-1}\circ\cdots\circ f_1.
\]

Một phép biến đổi sớm thay đổi không gian biểu diễn mà tầng sau nhận được. Do đó, các tầng có thể “phân công” việc biểu diễn để đơn giản hóa nhiệm vụ cuối cùng.

Tuy nhiên, **không phải mạng nào cũng tự động học thứ bậc ngữ nghĩa đẹp**. Biểu diễn phụ thuộc vào dữ liệu, hàm mất mát, kiến trúc, cách huấn luyện và độ lệch của tập dữ liệu. Một MLP có thể học cả nhiễu hoặc những dấu hiệu không liên quan đến mục tiêu triển khai.

## 2. MLP biến đổi đặc trưng như thế nào?

MLP (multilayer perceptron) là mạng truyền thẳng gồm nhiều tầng fully connected. Mỗi neuron của một tầng thường nhận toàn bộ các giá trị đầu ra từ tầng trước.

Ví dụ mạng:

\[
\mathbb{R}^3
\xrightarrow{\text{Linear+ReLU}}
\mathbb{R}^4
\xrightarrow{\text{Linear+ReLU}}
\mathbb{R}^2
\xrightarrow{\text{Linear}}
\mathbb{R}.
\]

Đầu ra \(\mathbb{R}\) có thể là điểm hồi quy hoặc **logit** phân loại nhị phân. Nếu là logit, áp dụng sigmoid ở bước chuyển sang xác suất hoặc sử dụng loss nhận logits trực tiếp; không nhất thiết thêm sigmoid vào chính mô hình khi huấn luyện với `BCEWithLogitsLoss`.

### 2.1. Đếm tham số

Một tầng fully connected từ \(d_{\text{in}}\) sang \(d_{\text{out}}\) có:

\[
P_{\text{layer}}
=d_{\text{in}}d_{\text{out}}+d_{\text{out}}
=(d_{\text{in}}+1)d_{\text{out}}
\]

tham số khi có bias. Với kiến trúc \(3\rightarrow4\rightarrow2\rightarrow1\):

| Tầng | Trọng số | Bias | Số tham số |
|---|---:|---:|---:|
| \(3\to4\) | \(3\times4=12\) | 4 | 16 |
| \(4\to2\) | \(4\times2=8\) | 2 | 10 |
| \(2\to1\) | \(2\times1=2\) | 1 | 3 |
| **Tổng** | **22** | **7** | **29** |

Tăng độ rộng có thể làm số tham số tăng nhanh. Tăng độ sâu có thể tạo nhiều cấp biến đổi nhưng cũng tăng số phép toán, nhu cầu lưu activation và độ khó tối ưu.

### 2.2. Vì sao cần phi tuyến?

Giả sử hai tầng không có hàm kích hoạt:

\[
h=W_1x+b_1,\qquad y=W_2h+b_2.
\]

Khi thay \(h\) vào phương trình thứ hai:

\[
\begin{aligned}
y &= W_2(W_1x+b_1)+b_2\\
  &= (W_2W_1)x+(W_2b_1+b_2)\\
  &= W_{\mathrm{eff}}x+b_{\mathrm{eff}}.
\end{aligned}
\]

Như vậy **một chuỗi các tầng affine vẫn tương đương một ánh xạ affine**. Tăng số tầng mà không có phi tuyến sẽ không tạo ra ranh giới quyết định phi tuyến mới.

Điều này không có nghĩa mọi cách phân rã tuyến tính là vô dụng: tích ma trận có thể giới hạn rank, tạo cấu trúc tham số khác và ảnh hưởng cách tối ưu. Nhưng xét về **họ hàm đầu vào–đầu ra**, chuỗi này vẫn là affine.

Hàm kích hoạt \(\phi\) phá vỡ tính chất đó:

\[
y=W_2\,\phi(W_1x+b_1)+b_2.
\]

Các lựa chọn phổ biến:

| Kích hoạt | Công thức/đặc điểm | Điểm cần xem xét |
|---|---|---|
| ReLU | \(\max(0,z)\) | Đơn giản, tạo các miền tuyến tính từng phần; neuron có thể ngừng hoạt động khi luôn nhận giá trị âm |
| Leaky ReLU | \(\max(\alpha z,z)\), \(0<\alpha<1\) | Giữ gradient khác 0 ở nửa trục âm |
| Tanh | \(\tanh(z)\), giá trị trong \((-1,1)\) | Tâm tại 0 nhưng bão hòa ở độ lớn lớn |
| Sigmoid | \(1/(1+e^{-z})\) | Hữu ích cho xác suất nhị phân; dễ bão hòa ở vùng cực trị |
| GELU | Làm mượt phép kích hoạt dựa trên hàm phân phối chuẩn | Phổ biến trong nhiều mạng hiện đại, chi phí/độ ổn định tùy kernel |

Không có hàm kích hoạt duy nhất tốt nhất cho mọi mạng. Lựa chọn nên gắn với dữ liệu, chiều sâu, chuẩn hóa, initialization và kết quả thực nghiệm.

## 3. Biểu diễn phân cấp giúp xây dựng quyết định phức tạp

Một tầng có thể tạo nhiều “bộ phát hiện” đơn giản. Tầng kế tiếp kết hợp các phát hiện đó thành các điều kiện phức tạp hơn; tầng cuối kết hợp tiếp để dự báo đầu ra.

Hình dung trong một bài nhận dạng trạng thái thiết bị từ các đặc trưng cảm biến:

1. **Đầu vào:** độ rung, nhiệt độ, cường độ âm thanh và tốc độ quay.
2. **Tầng ẩn sớm:** học các tổ hợp như “rung cao so với tốc độ quay” hoặc “nhiệt độ tăng cùng tiếng ồn”.
3. **Tầng ẩn muộn:** học những tương tác giữa các tín hiệu có thể đi cùng một dạng hỏng hóc.
4. **Đầu ra:** logit hoặc xác suất sự cố trong một khoảng thời gian được quy định.

Đây là **minh họa trực giác**, không phải cam kết rằng từng neuron thật sự mã hóa chính xác các khái niệm vừa nêu. Muốn gắn ngữ nghĩa cho biểu diễn, cần kiểm tra bằng phân tích hoạt hóa, ablation, so sánh theo nhóm dữ liệu hoặc thí nghiệm can thiệp phù hợp.

### 3.1. Tái sử dụng đặc trưng trung gian

Các tầng sau có thể dùng lại nhiều biểu diễn từ các tầng trước. Chẳng hạn, đặc trưng “vượt ngưỡng nhiệt độ” có thể kết hợp với các dấu hiệu rung động khác nhau để phát hiện nhiều chế độ hỏng.

Nếu một bài toán có cấu trúc hợp thành (compositional), mạng nhiều tầng có thể mô tả cấu trúc đó một cách gọn hơn so với việc liệt kê mọi tổ hợp riêng lẻ. Đây là một lý do quan trọng để nghiên cứu độ sâu, nhưng không phải chứng minh rằng **mọi** hàm đều cần mạng sâu.

### 3.2. Ranh giới quyết định trong không gian biểu diễn

Với phân loại nhị phân, mô hình có thể cho logit:

\[
s(x)=w^\top h(x)+b,\qquad
\hat y=\mathbf{1}[s(x)\geq0].
\]

Ranh giới \(w^\top h+b=0\) là **siêu phẳng trong không gian đặc trưng** \(h\). Nhưng vì \(h(x)\) phi tuyến theo \(x\), tập điểm \(x\) thỏa \(s(x)=0\) có thể là một ranh giới phi tuyến phức tạp trong không gian đầu vào.

Cách hiểu thực dụng: một mạng ẩn hữu ích sẽ chuyển đổi dữ liệu sao cho bước phân lớp cuối trở nên đơn giản hơn. Đây cũng là lý do nhiều hệ thống dùng một backbone tạo embedding, rồi gắn một đầu phân loại tuyến tính hoặc MLP nhỏ.

### 3.3. Đặc trưng sâu không đồng nghĩa đặc trưng bất biến

Một biểu diễn có thể ít nhạy với nhiễu hoặc thay đổi nhỏ, nhưng tính bất biến không tự nhiên xuất hiện chỉ vì mô hình có nhiều tầng. Ví dụ:

- MLP xử lý ảnh đã trải phẳng không có sẵn bất biến theo dịch chuyển.
- MLP xử lý chuỗi theo từng vị trí không tự động hiểu thứ tự thời gian một cách hiệu quả.
- MLP trên danh sách nút của đồ thị không tự động bất biến với cách đánh số nút.

Để học tính bất biến hoặc tính tương đương (equivariance) mong muốn, cần thiết kế kiến trúc, phép augmentation, ràng buộc hoặc dữ liệu phù hợp.

## 4. Ví dụ kinh điển: biểu diễn XOR bằng mạng ReLU

XOR nhận hai đầu vào nhị phân và trả 1 khi chúng khác nhau:

| \(x_1\) | \(x_2\) | \(y=x_1\oplus x_2\) |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

### 4.1. Vì sao một bộ phân loại tuyến tính không tách được XOR?

Giả sử tồn tại bộ phân loại ngưỡng với điểm:

\[
s(x_1,x_2)=w_1x_1+w_2x_2+b
\]

sao cho điểm của lớp 1 **dương** và điểm của lớp 0 **âm**. Các điều kiện cần là:

\[
\begin{aligned}
s(0,0)=b&<0,\\
s(1,1)=w_1+w_2+b&<0,\\
s(1,0)=w_1+b&>0,\\
s(0,1)=w_2+b&>0.
\end{aligned}
\]

Cộng hai bất đẳng thức của lớp 1:

\[
w_1+w_2+2b>0.
\]

Cộng hai bất đẳng thức của lớp 0:

\[
w_1+w_2+2b<0.
\]

Mâu thuẫn. Không tồn tại đường thẳng nào phân tách hoàn hảo bốn điểm theo nhãn XOR. Lập luận tương tự vẫn đúng với quy tắc gán lớp nhất quán tại biên.

### 4.2. Tạo đặc trưng ẩn rồi kết hợp

Dùng tầng ẩn có hai neuron:

\[
\begin{aligned}
h_1 &= \operatorname{ReLU}(x_1-x_2),\\
h_2 &= \operatorname{ReLU}(x_2-x_1),\\
\hat y&=h_1+h_2.
\end{aligned}
\]

Đối với đầu vào nhị phân, \(\hat y=|x_1-x_2|\) đúng bằng XOR.

| Đầu vào | \(h_1\) | \(h_2\) | \(\hat y\) |
|---|---:|---:|---:|
| (0,0) | 0 | 0 | 0 |
| (0,1) | 0 | 1 | 1 |
| (1,0) | 1 | 0 | 1 |
| (1,1) | 0 | 0 | 0 |

Chỉ cần biến đổi đầu vào thành hai đặc trưng phi tuyến, phép tổng tuyến tính ở tầng cuối đã biểu diễn được một hàm mà một mô hình affine trên đầu vào thô không thể tách.

### 4.3. Mã PyTorch xác minh bằng trọng số tường minh

Ví dụ dưới đây gán trọng số bằng tay để chứng minh **năng lực biểu diễn**; nó chưa phải một thí nghiệm về việc mô hình có học được trọng số từ dữ liệu hay không.

~~~python
import torch
from torch import nn

x = torch.tensor([
    [0.0, 0.0],
    [0.0, 1.0],
    [1.0, 0.0],
    [1.0, 1.0],
])

# Đầu ra dạng giá trị 0/1 trên bốn đầu vào nhị phân.
model = nn.Sequential(
    nn.Linear(2, 2, bias=True),
    nn.ReLU(),
    nn.Linear(2, 1, bias=True),
)

with torch.no_grad():
    # h1 = ReLU(x1 - x2)
    # h2 = ReLU(x2 - x1)
    model[0].weight.copy_(
        torch.tensor([[1.0, -1.0], [-1.0, 1.0]])
    )
    model[0].bias.zero_()

    # y = h1 + h2
    model[2].weight.copy_(torch.tensor([[1.0, 1.0]]))
    model[2].bias.zero_()

expected = torch.tensor([[0.0], [1.0], [1.0], [0.0]])
prediction = model(x)

print(prediction.squeeze().tolist())
assert torch.allclose(prediction, expected)
~~~

**Phân biệt giá trị đầu ra và xác suất:** ở đây \(\hat y\) là giá trị khớp nhãn tại bốn điểm, không phải logit đã huấn luyện theo `BCEWithLogitsLoss`. Nếu xây một bài toán phân loại nhị phân bằng gradient descent, nên thiết kế logit đầu ra và loss tương ứng; đánh giá trên dữ liệu kiểm tra riêng.

### 4.4. Bài học từ XOR

XOR chứng minh một điểm rất cụ thể: phi tuyến giúp tăng lớp hàm có thể biểu diễn. Nó **không** chứng minh rằng mạng sâu sẽ luôn học nhanh hơn, tốt hơn hoặc cần ít dữ liệu hơn mô hình truyền thống. Nếu bổ sung đặc trưng thủ công \(|x_1-x_2|\), một mô hình tuyến tính trên **đặc trưng mới** cũng xử lý được ví dụ này.

Điểm quan trọng của học biểu diễn là mạng có thể **học phép biến đổi đó từ dữ liệu** thay vì người xây dựng mô hình phải nghĩ ra mọi đặc trưng phù hợp từ trước.

## 5. Định lý xấp xỉ phổ quát thực sự nói gì?

Một phát biểu thường gặp của **định lý xấp xỉ phổ quát** là:

> Với một miền compact \(K\subset\mathbb{R}^d\), một hàm liên tục \(f:K\rightarrow\mathbb{R}\), một độ chính xác \(\varepsilon>0\) và một hàm kích hoạt phù hợp như ReLU hoặc sigmoid, tồn tại mạng truyền thẳng **một tầng ẩn đủ rộng**, với các trọng số thích hợp, sao cho sai số xấp xỉ đều nhỏ hơn \(\varepsilon\) trên \(K\).

Có thể biểu diễn họ mạng một tầng ẩn:

\[
g(x)=\sum_{j=1}^{m}a_j\,
\phi(w_j^\top x+b_j)+c
\]

và, với những giả thiết phù hợp,

\[
\forall\varepsilon>0,\quad
\exists\,m,\{a_j,w_j,b_j\},c:
\sup_{x\in K}|f(x)-g(x)|<\varepsilon.
\]

“Compact” có thể hiểu trực giác là miền **đóng và bị chặn** trong không gian Euclid. Đối với đầu ra nhiều chiều, có thể xét từng thành phần của vector đầu ra.

Có nhiều phiên bản của định lý với các điều kiện khác nhau về activation, hàm mục tiêu, topology và dạng hội tụ. Phát biểu trên là một trường hợp hữu ích cho việc học, không thay thế việc kiểm tra chính xác giả thiết trong từng định lý.

### 5.1. Tại sao định lý này quan trọng?

Nó cho biết họ mạng truyền thẳng có thể có năng lực biểu diễn rất lớn: với đủ độ rộng và trọng số phù hợp, mạng có thể xấp xỉ tùy ý tốt nhiều hàm phi tuyến liên tục trên miền quan tâm.

Ví dụ, trong một miền hữu hạn của tín hiệu cảm biến, một MLP có thể xấp xỉ một hàm liên tục phi tuyến ánh xạ các đại lượng đo được sang giá trị dự báo. Trong bài toán ảnh, các đầu vào sau khi chuẩn hóa cũng có thể xem như vector trong không gian hữu hạn chiều, nên về mặt lý thuyết có thể xét khả năng xấp xỉ.

### 5.2. Định lý **không** bảo đảm điều gì?

| Ngộ nhận | Diễn giải đúng |
|---|---|
| “Mạng có thể xấp xỉ mọi hàm nên sẽ học được mọi bài toán.” | Định lý nói về **sự tồn tại của trọng số**, không cho thuật toán tìm ra chúng. |
| “Chỉ cần một tầng ẩn là tối ưu.” | Một tầng ẩn đủ rộng có thể xấp xỉ, nhưng độ rộng cần thiết có thể rất lớn; độ sâu có thể hiệu quả hơn với một số họ hàm. |
| “Có càng nhiều neuron càng tốt.” | Mô hình lớn có thể tăng chi phí, khó tối ưu và dễ khớp cả nhiễu; cần đo khả năng khái quát. |
| “Xấp xỉ trong miền huấn luyện đồng nghĩa dự đoán tốt ở mọi nơi.” | Định lý nói về miền compact đã xét; **ngoại suy** ngoài miền không được bảo đảm. |
| “Mô hình tự động biết hàm đúng từ số mẫu hữu hạn.” | Quan sát hữu hạn có thể phù hợp với vô số hàm; cần giả định, dữ liệu đại diện và đánh giá độc lập. |
| “Mạng sẽ học được chính xác bằng 0 sai số với mọi kích thước cố định.” | Với mỗi \(\varepsilon\), mạng có thể cần độ rộng/trọng số khác. Một kiến trúc cố định hữu hạn không nhất thiết xấp xỉ được mọi hàm đến mọi độ chính xác. |

Ba khái niệm cần tách:

\[
\boxed{
\begin{array}{c}
\text{Khả năng biểu diễn}\\
\neq\\
\text{Khả năng tìm ra trọng số bằng tối ưu}\\
\neq\\
\text{Khả năng khái quát sang dữ liệu mới}
\end{array}
}
\]

### 5.3. Một ví dụ về giới hạn của định lý

Giả sử chỉ quan sát hàm \(f(x)\) ở 20 điểm trong khoảng \([-1,1]\). Một MLP có thể khớp chính xác 20 điểm nhưng dao động mạnh giữa các điểm. Cũng có thể có hai hàm liên tục cùng đi qua 20 điểm nhưng khác nhau nhiều ở nơi chưa quan sát.

Vì vậy, **khớp tốt dữ liệu huấn luyện không xác định duy nhất hàm đúng**. Cần tập validation/test độc lập, hiểu miền ứng dụng và có cơ chế ràng buộc hoặc giả định hợp lý về sự trơn, nhiễu và cách lấy mẫu.

## 6. Độ sâu, độ rộng và hiệu quả biểu diễn

### 6.1. Độ rộng tăng khả năng tạo đặc trưng song song

Tăng số neuron trong một tầng cho phép mạng tạo nhiều đáp ứng khác nhau đối với đầu vào. Ví dụ, một mạng ReLU nông có thể tạo nhiều điểm gãy của hàm tuyến tính từng phần, nhờ đó xấp xỉ đường cong phức tạp hơn trên một đoạn hữu hạn.

Với đầu vào một chiều và một tầng ẩn ReLU:

\[
g(x)=c+\sum_{j=1}^{m}a_j\,\operatorname{ReLU}(w_jx+b_j),
\]

\(g\) là một hàm liên tục **tuyến tính từng phần**. Những điểm mà \(w_jx+b_j=0\) có thể trở thành các điểm gãy trong đồ thị hàm. Tăng số neuron cung cấp thêm các vị trí thay đổi độ dốc.

Với dữ liệu nhiều chiều, các neuron ReLU chia không gian thành những miền được xác định bởi các siêu phẳng. Trên từng miền hoạt hóa cố định, toàn bộ mạng ReLU biểu diễn một hàm affine; khi đi qua ranh giới miền, hệ số affine có thể thay đổi.

### 6.2. Độ sâu tăng khả năng tái sử dụng và hợp thành

Mạng nhiều tầng có thể kết hợp các phép biến đổi phi tuyến đã học ở tầng trước để tạo các cấu trúc lồng nhau. Với **một số họ hàm có cấu trúc hợp thành**, độ sâu cho phép biểu diễn cùng mức chính xác bằng ít đơn vị hoặc tham số hơn so với mạng nông.

Trong các kết quả lý thuyết cụ thể, số miền tuyến tính hoặc độ phức tạp biểu diễn của mạng ReLU có thể tăng rất nhanh khi tăng độ sâu trong những điều kiện nhất định. Tuy nhiên, **số miền tuyến tính lớn không đồng nghĩa với chất lượng dự báo tốt**, và các cận lý thuyết phụ thuộc vào số chiều đầu vào, chiều rộng, kiến trúc và giả thiết.

Không nên rút ra kết luận chung rằng “mạng sâu luôn mạnh hơn mạng rộng” chỉ dựa vào số tầng.

### 6.3. Hai kiến trúc có cùng số tham số

Xét hàm hồi quy có một đầu vào \(x\) và một đầu ra \(\hat y\):

| Mạng | Kiến trúc (các tầng ẩn dùng Tanh) | Số tham số |
|---|---|---:|
| Tuyến tính | \(1\to1\) | \(1\times1+1=\mathbf2\) |
| Nông, rộng | \(1\to64\to1\) | \(64+64+64+1=\mathbf{193}\) |
| Sâu hơn, hẹp | \(1\to12\to12\to1\) | \((12+12)+(144+12)+(12+1)=\mathbf{193}\) |

Hai mạng phi tuyến có **cùng 193 tham số**, nhưng cấu trúc phép hợp thành khác nhau. Điều này tạo một so sánh thú vị hơn việc đơn giản tăng đồng thời số tầng và số tham số.

Dù vậy, bằng số tham số **không bảo đảm bằng chi phí tính toán**, số bước có ích, độ khó tối ưu hoặc kết quả trên dữ liệu. Cần đo cả thời gian, bộ nhớ và khả năng khái quát.

### 6.4. Năng lực lớn cũng có thể khớp nhiễu

Một mạng có nhiều tham số có thể học các mẫu rất phức tạp, kể cả nhiễu gán nhãn hoặc sự khác biệt tình cờ của tập train. Khi đó:

\[
\mathcal{L}_{\text{train}}\downarrow
\]

nhưng sai số validation/test có thể không giảm hoặc tăng. Đây là dấu hiệu cần phân tích khả năng khái quát, không phải chỉ tăng độ sâu cho đến khi loss huấn luyện gần 0.

Các biện pháp thường cần xem xét:

- Thu thập dữ liệu đại diện và kiểm tra nhãn.
- Chọn kích thước mạng phù hợp.
- Dùng regularization, weight decay, early stopping và augmentation khi hợp lý.
- Kiểm soát số bước tối ưu, learning rate, initialization, normalization.
- Đánh giá nhiều seed và đo độ dao động giữa các lần chạy.

## 7. Thực hành: xấp xỉ một hàm phi tuyến và so sánh kiến trúc

Giả sử cần học một hàm một biến trên khoảng \([-2,2]\):

\[
f(x)=\sin(3x)+0{,}25x^2.
\]

Trong ví dụ này, đầu ra quan sát có thêm nhiễu:

\[
y=f(x)+\epsilon,\qquad \epsilon\sim\mathcal N(0,0{,}08^2).
\]

Đây là **bài toán tổng hợp minh họa**, không phải bộ số liệu nghiên cứu công bố. Ta tạo 420 mẫu độc lập cùng phân phối, dùng 240 mẫu train, 90 mẫu validation và 90 mẫu test. Tập validation phục vụ chọn checkpoint và kiến trúc; tập test chỉ được xem **một lần sau khi đã chọn**.

### 7.1. Điều cần so sánh

- **Baseline tuyến tính:** không có tầng ẩn; dự báo affine.
- **MLP nông:** một tầng ẩn 64 neuron Tanh.
- **MLP sâu hơn:** hai tầng ẩn, mỗi tầng 12 neuron Tanh.
- Hai MLP có cùng **193 tham số**.
- Cả ba dùng cùng tập dữ liệu, cùng loss MSE, cùng optimizer và ngân sách tối đa 800 bước cập nhật full-batch.

Mục tiêu là **quan sát** khác biệt biểu diễn và tối ưu trên một ví dụ, không đặt trước kết luận mạng sâu hơn sẽ thắng.

### 7.2. Mã PyTorch độc lập

Đoạn mã dưới đây yêu cầu `torch` đã được cài trong môi trường Python của người học. Mỗi mô hình được khởi tạo rồi huấn luyện riêng. Ta ghi checkpoint có MSE validation thấp nhất, sau đó chọn kiến trúc dựa trên validation.

~~~python
import copy

import torch
from torch import nn

# Ví dụ tổng hợp: số ngẫu nhiên chỉ phục vụ minh họa có thể chạy lại.
seed = 2026
rng = torch.Generator().manual_seed(seed)

n = 420
x = -2 + 4 * torch.rand(n, 1, generator=rng)
noise = 0.08 * torch.randn(n, 1, generator=rng)
y = torch.sin(3 * x) + 0.25 * x.square() + noise

# Với mẫu độc lập cùng phân phối, chia ngẫu nhiên là phù hợp.
order = torch.randperm(n, generator=rng)
x, y = x[order], y[order]

x_train, y_train = x[:240], y[:240]
x_val, y_val = x[240:330], y[240:330]
x_test, y_test = x[330:], y[330:]

architectures = {
    "linear": lambda: nn.Linear(1, 1),
    "wide_1_hidden": lambda: nn.Sequential(
        nn.Linear(1, 64),
        nn.Tanh(),
        nn.Linear(64, 1),
    ),
    "deep_2_hidden": lambda: nn.Sequential(
        nn.Linear(1, 12),
        nn.Tanh(),
        nn.Linear(12, 12),
        nn.Tanh(),
        nn.Linear(12, 1),
    ),
}

def count_parameters(model):
    return sum(p.numel() for p in model.parameters())

def fit_and_select_checkpoint(model):
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
    criterion = nn.MSELoss()
    best_val = float("inf")
    best_state = None

    for _ in range(800):
        model.train()
        optimizer.zero_grad()

        predictions = model(x_train)
        loss = criterion(predictions, y_train)
        loss.backward()
        optimizer.step()

        # Validation chỉ để chọn checkpoint, không cập nhật gradient.
        model.eval()
        with torch.no_grad():
            val_mse = criterion(model(x_val), y_val).item()

        if val_mse < best_val:
            best_val = val_mse
            best_state = copy.deepcopy(model.state_dict())

    model.load_state_dict(best_state)
    model.eval()
    return model, best_val

trained = {}
validation_mse = {}

for name, make_model in architectures.items():
    torch.manual_seed(seed)  # seed khởi tạo có thể được thay đổi giữa các lần chạy
    model = make_model()

    print(name, "parameters:", count_parameters(model))
    model, val_mse = fit_and_select_checkpoint(model)
    trained[name] = model
    validation_mse[name] = val_mse
    print(name, "validation MSE:", round(val_mse, 6))

assert count_parameters(trained["wide_1_hidden"]) == 193
assert count_parameters(trained["deep_2_hidden"]) == 193

# Chỉ chọn kiến trúc dựa trên validation.
winner = min(validation_mse, key=validation_mse.get)

# Mở tập test một lần cho mô hình đã được chọn.
with torch.no_grad():
    test_mse = nn.MSELoss()(trained[winner](x_test), y_test).item()

print("Selected architecture:", winner)
print("Selected model test MSE:", round(test_mse, 6))
~~~

**Cách đọc kết quả:**

1. **So số tham số:** kiểm tra hai MLP đều có 193 tham số. Baseline tuyến tính chỉ có 2 tham số, nên đây là một đường cơ sở về dạng hàm, không phải so sánh ngân sách bằng nhau với MLP.
2. **Quan sát validation MSE:** mô hình nào học đường cong có sai số thấp hơn trên dữ liệu chưa dùng để cập nhật gradient?
3. **Không chọn theo test:** trong mã, kiến trúc được quyết định bằng validation trước khi tính test MSE.
4. **Chạy nhiều seed khi so sánh nghiêm túc:** một lần chạy chưa đủ để kết luận hơn kém có tính hệ thống.
5. **Đo thời gian và bộ nhớ nếu đưa ra quyết định triển khai:** bằng số tham số không đồng nghĩa chi phí giống nhau.

Bộ dữ liệu được lấy mẫu độc lập; cách chia ngẫu nhiên trên phù hợp với **ví dụ này**. Với chuỗi thời gian, mẫu cùng thực thể, ảnh gần trùng hoặc đồ thị liên kết, cách chia ngẫu nhiên theo hàng có thể gây rò rỉ và cần thay bằng chia theo thời gian/nhóm thích hợp.

### 7.3. Thí nghiệm mở rộng có đối chứng

Có thể thực hiện một biến thể của thí nghiệm:

- **Bỏ Tanh** ở cả hai MLP; kiểm tra xem chồng nhiều tầng Linear có còn xấp xỉ được đường cong phi tuyến tốt như mạng có activation không.
- **Đổi sang ReLU:** theo dõi sự thay đổi của validation MSE và đường cong dự đoán.
- **Tăng độ rộng** của MLP một tầng; ghi thay đổi số tham số và thời gian.
- **Tăng độ sâu nhưng giữ ngân sách tham số gần bằng:** so sánh tốc độ học và độ ổn định giữa các seed.
- **Đưa \(x\) ra ngoài \([-2,2]\):** xem mô hình dự báo thế nào trong vùng ngoại suy; không gọi đó là đánh giá cùng phân phối.

Muốn khảo sát các hình dạng hàm, có thể tạo biểu đồ \(\hat y\) và \(f(x)\) trên lưới dày. Khi vẽ, cần tách màu/nhãn đường dự đoán và đường mục tiêu; không nối các mẫu chưa sắp thứ tự theo \(x\) vì đường đồ thị sẽ thành các đoạn chéo khó hiểu.

### 7.4. Một giới hạn của thí nghiệm minh họa

Hàm \(\sin(3x)+0{,}25x^2\) có cấu trúc đơn giản và đầu vào một chiều. Hai MLP cùng 193 tham số không bảo đảm có sự khác biệt lớn, cũng không đủ chứng minh lợi thế của độ sâu trên dữ liệu ảnh hoặc đồ thị thực. Để đánh giá lợi ích của biểu diễn phân cấp, nên dùng thêm dữ liệu có cấu trúc hợp thành rõ ràng hoặc bài toán thực tế, kiểm soát dữ liệu và báo cáo cả độ bất định.

## 8. Phân biệt biểu diễn, tối ưu và khái quát

### 8.1. Khả năng biểu diễn: mạng *có thể* tạo hàm nào?

Đây là câu hỏi về **lớp hàm** của kiến trúc. Ví dụ:

- Không có activation: chỉ affine.
- Có ReLU: các hàm tuyến tính từng phần có thể trở nên phức tạp theo độ sâu/độ rộng.
- Có Tanh hoặc activation phù hợp: mạng đủ rộng có thể xấp xỉ nhiều hàm liên tục trên miền compact.

Một hàm thuộc lớp mô hình chưa chắc trọng số phù hợp sẽ được tìm ra bằng thuật toán huấn luyện đang dùng.

### 8.2. Khả năng tối ưu: thuật toán có *tìm được* trọng số tốt?

Huấn luyện thường là tối ưu một hàm mất mát:

\[
\theta^\star
\approx
\arg\min_\theta
\frac{1}{N}
\sum_{i=1}^N\ell(f_\theta(x_i),y_i).
\]

Với mạng nhiều tầng, bài toán tối ưu thường không lồi. Kết quả phụ thuộc vào:

- Khởi tạo trọng số và bias.
- Loại activation và đạo hàm.
- Learning rate, optimizer, batch size và lịch thay đổi learning rate.
- Chuẩn hóa dữ liệu và hoạt hóa.
- Độ sâu, độ rộng và đường lan truyền gradient.
- Chất lượng nhãn, thang đo đầu ra và thiết kế loss.

Trong backpropagation, gradient qua các tầng liên tục dùng quy tắc dây chuyền. Ví dụ, viết gọn:

\[
\frac{\partial \mathcal{L}}{\partial h^{(l-1)}}
=
\left(W^{(l)}\right)^\top
\left(
\frac{\partial \mathcal{L}}{\partial h^{(l)}}
\odot \phi'(z^{(l)})
\right)
\]

khi ký hiệu các tensor được sắp xếp nhất quán cho phép biến đổi tầng. Tích nhiều Jacobian theo chiều sâu có thể gây **vanishing gradient** hoặc **exploding gradient** trong một số điều kiện. Cần đo gradient và quá trình tối ưu thực tế; không suy luận chỉ từ định lý xấp xỉ.

### 8.3. Khả năng khái quát: mạng có dự đoán tốt trên dữ liệu mới?

Giả sử \(D_{\text{train}}\) và \(D_{\text{test}}\) được lấy mẫu phù hợp với câu hỏi triển khai. Khi đó, cần phân biệt:

\[
\widehat{R}_{\text{train}}(\theta)
=\frac{1}{N_{\text{train}}}\sum_{i\in D_{\text{train}}}
\ell(f_\theta(x_i),y_i)
\]

và rủi ro kỳ vọng trên phân phối mục tiêu:

\[
R(\theta)=
\mathbb{E}_{(x,y)\sim\mathcal D_{\text{deploy}}}
[\ell(f_\theta(x),y)].
\]

Đánh giá trên test độc lập là cách **ước lượng** hiệu năng tổng quát; không đo được chính xác kỳ vọng thật nếu tập test nhỏ hoặc không đại diện.

Mô hình có năng lực biểu diễn lớn nhưng được huấn luyện trên nhãn sai, dữ liệu không đại diện hoặc tập bị rò rỉ vẫn có thể hoạt động kém ở môi trường thật.

### 8.4. Biểu diễn có thể học “đặc trưng tắt” (shortcut)

Ví dụ mô hình phân loại lỗi từ ảnh sản phẩm. Trong dữ liệu train, ảnh lỗi có nền đỏ, ảnh bình thường có nền xanh. MLP hoặc CNN có thể học màu nền vì đó là tín hiệu dự đoán nhãn dễ nhất, thay vì học bề mặt lỗi.

Nếu đổi nền trong môi trường sản xuất, metric có thể giảm mạnh. Cần đánh giá theo nguồn ảnh, điều kiện ánh sáng, thiết bị, thời gian và thực hiện kiểm tra phản thực tế/ablation phù hợp. “Đặc trưng sâu” không tự bảo đảm phản ánh cơ chế nguyên nhân.

## 9. Liên hệ với ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị

Trong `AI_DEEP_LEARNING`, mạng truyền thẳng thường đóng vai trò **khối biến đổi biểu diễn** hoặc **đầu ra dự đoán** trong các kiến trúc lớn hơn. Ý tưởng xấp xỉ hàm và đặc trưng phân cấp tiếp tục áp dụng, nhưng mỗi loại dữ liệu có cấu trúc cần được xem xét riêng.

| Dữ liệu | MLP có thể làm gì? | Khi nào cần kiến trúc có thiên kiến quy nạp phù hợp hơn? |
|---|---|---|
| **Ảnh** | Xử lý đặc trưng ảnh đã trích xuất, phân loại từ embedding | CNN tận dụng tính cục bộ/chia sẻ trọng số; ViT học tương tác patch |
| **Âm thanh** | Kết hợp đặc trưng phổ hoặc embedding để phân loại | CNN/Transformer phù hợp mẫu theo thời gian–tần số và ngữ cảnh dài |
| **Văn bản** | Phân loại từ embedding câu, biến đổi từng vị trí trong Transformer | Attention/encoder xử lý phụ thuộc ngữ cảnh và thứ tự token |
| **Chuỗi thời gian** | Hồi quy từ cửa sổ và các đặc trưng trễ | CNN 1D, RNN hoặc Transformer có thể khai thác cấu trúc thời gian |
| **Đồ thị** | Phân loại từ embedding nút/đồ thị đã có | GNN đưa thông tin cạnh và láng giềng vào biểu diễn |

Một MLP vẫn có thể học từ đầu vào trải phẳng, nhưng cách làm đó thường không tận dụng hiệu quả tính chất cấu trúc như **vị trí trong ảnh**, **thứ tự chuỗi** hoặc **quan hệ cạnh trong đồ thị**. Những kiến trúc chuyên dụng tạo thêm thiên kiến quy nạp, thường hỗ trợ học tốt hơn từ lượng dữ liệu hữu hạn ở các bài toán phù hợp.

### 9.1. Học biểu diễn từ đầu và chuyển giao

Có hai chiến lược thường gặp:

1. **Huấn luyện từ đầu:** tất cả các tầng học từ dữ liệu mục tiêu. Cần chú ý lượng dữ liệu, nhãn, regularization và năng lực mô hình.
2. **Dùng biểu diễn tiền huấn luyện:** backbone tạo embedding, sau đó huấn luyện một đầu Linear hoặc MLP nhỏ. Có thể cố định backbone hoặc fine-tune một phần/toàn bộ.

Ưu thế của biểu diễn tiền huấn luyện phụ thuộc vào độ phù hợp giữa dữ liệu nguồn và dữ liệu mục tiêu. Một embedding tốt cho ảnh tự nhiên chưa chắc phù hợp ảnh y tế hoặc tín hiệu công nghiệp nếu phân phối và đặc trưng cần nhận biết rất khác nhau.

### 9.2. Linear probe và MLP probe

Một cách kiểm tra biểu diễn đã học là cố định bộ trích xuất đặc trưng \(h(x)\), rồi huấn luyện:

- **Linear probe:** \(y\approx Wh(x)+b\).
- **MLP probe:** \(y\approx g_\phi(h(x))\) với \(g_\phi\) có phi tuyến.

Nếu linear probe đạt hiệu năng cao, thông tin phục vụ nhiệm vụ có thể **truy cập tương đối tuyến tính** từ embedding. Nếu MLP probe tốt hơn nhiều, nhiệm vụ có thể cần biến đổi phi tuyến thêm; tuy nhiên chênh lệch cũng có thể do số tham số, regularization hoặc cách tối ưu.

Không nên nói embedding “không chứa thông tin” chỉ vì một linear probe yếu; một probe có giới hạn năng lực có thể không khai thác được mọi thông tin trong embedding.

## 10. Tiêu chí thiết kế thí nghiệm so sánh biểu diễn

Khi so sánh kiến trúc hoặc cách học biểu diễn, nên viết rõ giả thuyết trước khi chạy. Ví dụ: “Hai tầng ẩn có cùng ngân sách tham số sẽ cải thiện MSE validation trên hàm hợp thành, nhờ tái sử dụng đặc trưng trung gian”.

### 10.1. Các yếu tố cần kiểm soát

| Thành phần | Yêu cầu |
|---|---|
| **Dữ liệu** | Cùng nguồn, cùng chia train/validation/test; tránh trùng thực thể và leakage |
| **Tiền xử lý** | Fit thống kê chuẩn hóa trên train; áp dụng nguyên trạng cho validation/test |
| **Loss và metric** | Phù hợp mục tiêu: MSE/MAE, accuracy, F1, AUROC, calibration... |
| **Ngân sách huấn luyện** | Công bố số bước, epochs, optimizer, learning rate, scheduler |
| **Quy mô mô hình** | Số tham số, FLOPs/latency/bộ nhớ nếu có mục tiêu hiệu năng |
| **Khởi tạo và ngẫu nhiên** | Seed, số lần chạy, độ dao động |
| **Chọn mô hình** | Dựa trên validation, không tối ưu theo test |
| **Đánh giá cuối** | Test độc lập và phân tích lỗi theo nhóm dữ liệu |
| **Tái lập** | Mã, phiên bản thư viện, checkpoint, cấu hình, thiết bị |

Độ sâu và độ rộng là những biến đáng nghiên cứu, nhưng hai mô hình có số tham số bằng nhau có thể có số phép toán, bề mặt tối ưu và độ trễ khác nhau. Báo cáo nhiều chiều chất lượng/chi phí để đưa ra kết luận hợp lý.

### 10.2. Cách đọc đường học

Ba kiểu quan sát phổ biến:

- **Train và validation đều có sai số cao:** có thể mô hình chưa đủ biểu diễn, feature chưa phù hợp, tối ưu chưa tốt hoặc dữ liệu quá nhiễu.
- **Train thấp nhưng validation cao:** cần kiểm tra overfitting, leakage hoặc khác biệt phân phối và regularization.
- **Train giảm rất chậm/không giảm:** cần kiểm tra learning rate, gradient, kích hoạt bão hòa hoặc scale dữ liệu.

Những biểu hiện trên là **gợi ý điều tra**, không phải chẩn đoán chắc chắn. Trước khi đổi kiến trúc, xác minh loss được tính đúng, nhãn khớp dữ liệu và batch có hình dạng hợp lệ.

### 10.3. Báo cáo tính bất định

Một thử nghiệm đơn lẻ có thể cho kết quả tốt nhờ khởi tạo thuận lợi. Khi so sánh hai kiến trúc gần nhau, nên:

- Lặp lại với nhiều seed theo kế hoạch.
- Giữ cùng tập dữ liệu và cách chia phù hợp.
- Báo cáo trung bình, độ phân tán hoặc khoảng tin cậy của metric.
- Phân tích lỗi theo nhóm và chi phí vận hành.
- Tránh khẳng định lợi thế phổ quát từ một benchmark nhỏ.

## 11. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài 1 — Chứng minh giới hạn của nhiều tầng tuyến tính

Cho mạng:

\[
h_1=W_1x+b_1,\quad h_2=W_2h_1+b_2,\quad y=W_3h_2+b_3.
\]

Hãy chỉ ra \(W_{\text{eff}}\) và \(b_{\text{eff}}\) sao cho \(y=W_{\text{eff}}x+b_{\text{eff}}\). Nêu một giới hạn biểu diễn của mạng khi dùng để phân loại XOR.

### Bài 2 — Tự tính XOR bằng ReLU

Dùng:

\[
h_1=\operatorname{ReLU}(x_1-x_2),\qquad
h_2=\operatorname{ReLU}(x_2-x_1).
\]

Tính \(h_1,h_2,h_1+h_2\) tại \((0,1)\) và \((1,1)\). Giải thích vì sao tầng ẩn đã làm thay đổi tính tuyến tính của biểu diễn.

### Bài 3 — Đếm tham số và dự báo chi phí

Cho hai MLP:

- A: \(1\to64\to1\).
- B: \(1\to12\to12\to1\).

Mỗi tầng Linear có bias. Tính số tham số của từng mạng, sau đó giải thích vì sao cùng số tham số chưa đủ để kết luận cùng thời gian suy luận.

### Bài 4 — Hiểu đúng định lý xấp xỉ

Một người khẳng định: “Định lý xấp xỉ phổ quát nói rằng MLP đủ lớn chắc chắn học được mọi hàm từ 50 điểm dữ liệu và dự đoán chính xác ngoài khoảng huấn luyện”.

Hãy chỉ ra ít nhất **ba vấn đề** trong phát biểu trên.

### Bài 5 — Chọn kiến trúc từ thực nghiệm

Một thí nghiệm giả định trên cùng tập validation có kết quả:

| Mô hình | Validation MSE | Thời gian train | Số tham số |
|---|---:|---:|---:|
| A — MLP nông | 0,018 | 9 giây | 193 |
| B — MLP sâu hơn | 0,017 | 17 giây | 193 |
| C — MLP rộng hơn | 0,016 | 40 giây | 2.001 |

Dữ liệu chỉ là **minh họa**. Có thể kết luận C tốt nhất cho mọi bối cảnh không? Cần thu thập thêm những thông tin nào trước khi chọn mô hình?

### Gợi ý đối chiếu

**Bài 1.**

\[
W_{\text{eff}}=W_3W_2W_1,\qquad
b_{\text{eff}}=W_3W_2b_1+W_3b_2+b_3.
\]

Đây là ánh xạ affine; nếu dùng ngưỡng quyết định tuyến tính ở đầu ra, nó không phân tách hoàn hảo bốn điểm XOR.

**Bài 2.** Tại \((0,1)\): \(h_1=0,h_2=1\), tổng bằng 1. Tại \((1,1)\): cả hai bằng 0, tổng bằng 0. Các hàm ReLU tạo những miền hoạt hóa khác nhau nên ánh xạ đầu vào–đầu ra không còn là một phép affine duy nhất.

**Bài 3.** A có \((1\cdot64+64)+(64\cdot1+1)=193\) tham số. B có \((1\cdot12+12)+(12\cdot12+12)+(12\cdot1+1)=24+156+13=193\) tham số. B có thêm một bước biến đổi và activation; chi phí kernel, truy cập bộ nhớ, triển khai song song và batch size có thể khác A.

**Bài 4.** Định lý chủ yếu nói về **sự tồn tại** của mạng và trọng số dưới các giả thiết xác định; không bảo đảm SGD tìm được trọng số; không bảo đảm đủ nhãn để khái quát; không bảo đảm ngoại suy ngoài miền; không khẳng định một kích thước cố định là đủ cho mọi hàm và mọi sai số.

**Bài 5.** Chưa thể kết luận. C có MSE validation thấp hơn nhưng tốn thời gian và tham số hơn. Cần xem độ biến thiên theo seed, độ lớn và tính đại diện của validation/test, độ trễ suy luận, bộ nhớ, ngân sách triển khai và mức giá trị thực tế của chênh lệch MSE. Sau khi chọn bằng validation, đánh giá độc lập trên test.

## 12. Checklist ghi nhớ

- [ ] Xác định đầu vào, đầu ra, chiều tensor và các tầng của mạng.
- [ ] Biết rằng chồng nhiều tầng affine **không** tạo phi tuyến mới.
- [ ] Hiểu hàm kích hoạt và các đặc trưng ẩn cho phép tạo ranh giới quyết định phi tuyến.
- [ ] Phân biệt biểu diễn phân cấp được **học** với các đặc trưng mang ngữ nghĩa do con người gán.
- [ ] Dùng XOR như ví dụ minh họa năng lực biểu diễn, không coi nó là bằng chứng mọi mạng sâu ưu việt hơn.
- [ ] Phát biểu định lý xấp xỉ phổ quát kèm giả thiết và giới hạn.
- [ ] Tách khả năng biểu diễn, tối ưu và khái quát thành ba câu hỏi kiểm chứng khác nhau.
- [ ] Khi so sánh độ rộng/độ sâu, đo tham số, chất lượng, chi phí và độ biến thiên.
- [ ] Chọn mô hình theo validation; giữ test độc lập và kiểm tra dữ liệu rò rỉ.
- [ ] Gắn kiến trúc với đặc tính dữ liệu ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị.

## Kết luận

Mạng truyền thẳng có khả năng học **biểu diễn đặc trưng phân cấp** nhờ hợp thành nhiều phép biến đổi affine và phi tuyến. Các tầng ẩn biến đổi không gian đầu vào, cho phép tầng dự đoán cuối xử lý những quan hệ không thể tách bằng một mô hình tuyến tính trên đặc trưng thô. Ví dụ XOR cho thấy cơ chế này trên một trường hợp có thể tính toán chính xác bằng tay.

Định lý xấp xỉ phổ quát giải thích vì sao lớp hàm của MLP có thể rất phong phú, nhưng không bảo đảm mô hình tìm được trọng số tốt, dùng ít dữ liệu hay khái quát ngoài miền đã quan sát. Khi thiết kế và huấn luyện mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, cần kiểm chứng bằng **thí nghiệm công bằng, dữ liệu độc lập và metric gắn với mục tiêu**, thay vì suy luận chất lượng chỉ từ độ sâu hoặc số tham số.
