# Mô hình neuron, trọng số, bias và phép biến đổi phi tuyến

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả cách một **neuron nhân tạo** biến đầu vào thành đầu ra qua trọng số, bias và hàm kích hoạt.
2. Thực hiện phép tính **tổ hợp affine** \(z=w^\top x+b\), phân biệt \(z\) với đầu ra đã kích hoạt \(a=\phi(z)\), xác định đúng kích thước tensor của một lớp dense.
3. Giải thích vì sao chỉ ghép các lớp affine không tạo ra khả năng biểu diễn phi tuyến và vì sao hàm kích hoạt là thành phần thiết yếu của nhiều mạng truyền thẳng.
4. So sánh ReLU, sigmoid, tanh, Leaky ReLU và GELU; biết cách chọn hàm kích hoạt ở lớp ẩn và lớp đầu ra tùy bài toán.
5. Theo dõi gradient của trọng số và bias trong một ví dụ đơn giản, nhận biết các tình huống **saturation**, **vanishing gradient** và **dead ReLU**.
6. Xây dựng và huấn luyện một mạng truyền thẳng nhỏ bằng PyTorch, quan sát sự khác nhau giữa mô hình chỉ có biến đổi affine và mạng có phi tuyến.

Đây là bài mở đầu chương **Mạng truyền thẳng** trong module **AI_DEEP_LEARNING**. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, so sánh kiến trúc, biểu diễn và cách tối ưu thông qua thực nghiệm. Neuron, trọng số, bias và phép biến đổi phi tuyến là những khối xây dựng xuất hiện bên trong hầu hết các kiến trúc đó, dù cách tổ chức khối ở CNN, Transformer hay GNN không hoàn toàn giống lớp dense.

## 1. Một neuron nhân tạo tính toán như thế nào?

Neuron là một đơn vị tính toán nhận các số đầu vào \(x_1,\ldots,x_d\), nhân mỗi số với một **trọng số** \(w_i\), cộng **bias** \(b\), rồi đưa kết quả qua **hàm kích hoạt** \(\phi\):

\[
\boxed{
z=\sum_{i=1}^{d} w_i x_i+b=w^\top x+b,
\qquad a=\phi(z).
}
\]

Trong công thức:

| Ký hiệu | Ý nghĩa | Được học khi huấn luyện? |
|---|---|---|
| \(x_i\) | Đặc trưng đầu vào thứ \(i\), ví dụ giá trị pixel hay thành phần embedding. | Thường là dữ liệu; nếu sinh từ encoder trước đó, encoder có thể được học. |
| \(w_i\) | Mức đóng góp và dấu tác động của đặc trưng \(x_i\) trong neuron này. | **Có**, nếu trọng số không bị đóng băng. |
| \(b\) | Hệ số dịch chuyển cho tổ hợp có trọng số; tương tự intercept. | **Có**, nếu lớp sử dụng và cho phép học bias. |
| \(z\) | Giá trị **trước kích hoạt** (*pre-activation*), còn gọi affine output. | Tính từ \(x,w,b\). |
| \(\phi\) | Hàm kích hoạt, có thể phi tuyến như ReLU, sigmoid hay tanh. | Thường cố định; một số biến thể có tham số học được. |
| \(a\) | Giá trị neuron xuất ra sau kích hoạt. | Tính từ \(z\) và \(\phi\). |

~~~mermaid
flowchart LR
    X1["x₁"] --> S["Tổng có trọng số z = Σ wᵢxᵢ + b"]
    X2["x₂"] --> S
    XD["x_d"] --> S
    B["bias b"] --> S
    S --> A["Kích hoạt a = φ(z)"]
    A --> O["Đầu ra của neuron"]
~~~

Trong mạng nơ-ron hiện đại, một neuron chỉ là **mô hình toán học** lấy cảm hứng rất khái quát từ sinh học; không nên hiểu như mô phỏng chi tiết một tế bào thần kinh thực.

### 1.1. Ví dụ tính tay

Cho đầu vào \(x=(2,-1)^\top\), trọng số \(w=(0{,}5,-0{,}25)^\top\), bias \(b=0{,}1\). Khi đó:

\[
\begin{aligned}
z &=0{,}5\times2+(-0{,}25)\times(-1)+0{,}1\\
  &=1+0{,}25+0{,}1=1{,}35.
\end{aligned}
\]

Nếu kích hoạt là ReLU, \(a=\max(0,z)=1{,}35\). Nếu kích hoạt là sigmoid:

\[
a=\sigma(1{,}35)=\frac{1}{1+e^{-1{,}35}}\approx0{,}7941.
\]

**Cùng đầu vào, trọng số và bias** nhưng hàm kích hoạt khác nhau dẫn đến đầu ra khác nhau. Sau khi huấn luyện, các giá trị \(w,b\) cũng thay đổi; đó là cách mô hình học từ dữ liệu.

### 1.2. Trọng số: dấu, độ lớn và giới hạn khi diễn giải

Với neuron tuyến tính hoặc cùng một nhánh hoạt động của hàm kích hoạt, nếu giữ các biến khác cố định thì tăng \(x_i\) làm \(z\) thay đổi theo hệ số \(w_i\). Trọng số dương có xu hướng làm \(z\) tăng khi đặc trưng tăng, còn trọng số âm có xu hướng làm \(z\) giảm.

Tuy nhiên, **không nên so sánh trực tiếp độ lớn các trọng số trên đặc trưng khác đơn vị**. Trọng số của một biến đo bằng mét và một biến đo bằng milimét không có ý nghĩa so sánh nếu không chuẩn hóa. Trong mạng sâu, các đặc trưng được tái biểu diễn qua nhiều lớp; trọng số lớn cũng không tự động có nghĩa đặc trưng đó "quan trọng nhất" với đầu ra cuối.

### 1.3. Bias: vì sao không nên bỏ qua?

Bias cho phép tổ hợp có trọng số **dịch chuyển khỏi gốc tọa độ**:

\[
z=w^\top x+b.
\]

Khi \(x=0\), neuron có \(z=b\); nếu không có bias, \(z=0\) bắt buộc. Với bộ phân loại nhị phân có quyết định theo dấu \(z\), ranh giới quyết định thỏa:

\[
w^\top x+b=0.
\]

Bias quyết định vị trí ranh giới so với gốc, trong khi vector \(w\) quyết định hướng của siêu phẳng. Ví dụ một đặc trưng \(x\), neuron \(z=2x-3\) đổi dấu tại \(x=1{,}5\). Nếu buộc \(b=0\), ngưỡng đổi dấu bị cố định ở \(x=0\) với mô hình một neuron này.

Không phải mọi lớp đều phải có bias. Khi kiến trúc dùng một phép chuẩn hóa hay cấu trúc khác, bias của một số lớp có thể không cần thiết; việc dùng hay bỏ là quyết định kiến trúc, cần kiểm chứng trong bối cảnh cụ thể.

## 2. Phép biến đổi affine và lớp kết nối đầy đủ

Một neuron tạo **một đầu ra**; một lớp dense (*fully connected layer*) thực hiện nhiều neuron cùng lúc. Với đầu vào \(x\in\mathbb{R}^{d_{\mathrm{in}}}\), lớp gồm \(d_{\mathrm{out}}\) neuron có:

\[
\boxed{
z=Wx+b,\qquad
W\in\mathbb{R}^{d_{\mathrm{out}}\times d_{\mathrm{in}}},
\quad b,z\in\mathbb{R}^{d_{\mathrm{out}}}.
}
\]

Nếu áp dụng cùng hàm kích hoạt theo từng phần tử, đầu ra lớp là \(h=\phi(z)\). Mỗi **hàng** của \(W\) là vector trọng số của một neuron đầu ra.

Trong PyTorch, `nn.Linear(d_in, d_out)` lưu trọng số có shape `[d_out, d_in]` và bias `[d_out]`. Với một batch `X` kích thước `[B,d_in]`, PyTorch tính tương đương:

\[
Z=XW^\top+\mathbf{1}b^\top,\qquad Z\in\mathbb{R}^{B\times d_{\mathrm{out}}}.
\]

Ở đây \(B\) là batch size; bias được **broadcast** theo mọi mẫu. Ký hiệu này sử dụng quy ước từng hàng là một mẫu, nên có chuyển vị \(W^\top\) so với công thức cho một vector cột \(x\).

### 2.1. Ví dụ ma trận và đếm tham số

Cho \(d_{\mathrm{in}}=3\), \(d_{\mathrm{out}}=2\):

\[
W=
\begin{bmatrix}
1 & -1 & 2\\
0{,}5 & 0 & -0{,}5
\end{bmatrix},
\quad
b=\begin{bmatrix}0{,}1\\-0{,}2\end{bmatrix},
\quad
x=\begin{bmatrix}2\\1\\-1\end{bmatrix}.
\]

Kết quả:

\[
z=Wx+b
=\begin{bmatrix}
1(2)-1(1)+2(-1)+0{,}1\\
0{,}5(2)+0(1)-0{,}5(-1)-0{,}2
\end{bmatrix}
=\begin{bmatrix}-0{,}9\\1{,}3\end{bmatrix}.
\]

Nếu dùng ReLU, \(h=(0,1{,}3)^\top\). Lớp có \(2\times3=6\) trọng số và \(2\) bias, tức **8 tham số có thể học** nếu `bias=True`.

Tổng quát, số tham số của lớp dense có bias là:

\[
\boxed{N_{\mathrm{params}}=d_{\mathrm{out}}d_{\mathrm{in}}+d_{\mathrm{out}}.}
\]

Với batch 32 mẫu, mỗi mẫu có 3 đặc trưng, đầu vào có shape `[32,3]` và đầu ra sau lớp trên có shape `[32,2]`. **Batch size không làm thay đổi số tham số**; nó ảnh hưởng lượng dữ liệu được xử lý trong mỗi bước và bộ nhớ cho activation.

### 2.2. "Tuyến tính" hay "affine"?

Trong toán học, phép biến đổi \(x\mapsto Wx\) là **tuyến tính** vì bảo toàn phép cộng và nhân vô hướng. \(x\mapsto Wx+b\) là **affine**; khi \(b\ne0\), nó không tuyến tính theo định nghĩa chặt. Tên `Linear` của các thư viện học sâu thường chỉ cả phép biến đổi affine có bias. Phân biệt này đặc biệt quan trọng khi giải thích vì sao một chuỗi lớp `Linear` không có hàm kích hoạt vẫn chỉ tương đương **một phép affine**.

## 3. Tại sao phải có phép biến đổi phi tuyến?

Giả sử ghép hai lớp affine:

\[
h=W_1x+b_1,\qquad y=W_2h+b_2.
\]

Thay \(h\) vào:

\[
y=W_2(W_1x+b_1)+b_2
=(W_2W_1)x+(W_2b_1+b_2).
\]

Đặt \(W'=W_2W_1\), \(b'=W_2b_1+b_2\), ta lại có \(y=W'x+b'\): **vẫn chỉ là một phép affine**. Kết luận tương tự với bất kỳ số lượng hữu hạn lớp affine liên tiếp nếu giữa chúng không có phép toán phi tuyến. Nhiều lớp như vậy có thể tạo một cách tham số hóa khác, nhưng không tự làm tăng loại quan hệ đầu vào–đầu ra có thể biểu diễn.

Đặt hàm kích hoạt phi tuyến ở giữa:

\[
\boxed{
h=\phi(W_1x+b_1),\qquad
\hat y=W_2h+b_2,
}
\]

khi đó trong trường hợp tổng quát **không thể rút gọn thành một phép affine**. Mạng có thể học các đoạn tuyến tính khác nhau, ngưỡng, sự tương tác giữa đặc trưng và ranh giới quyết định phức tạp.

### 3.1. Phân biệt đầu ra của neuron và ngưỡng phân loại

Hàm kích hoạt \(\phi\) biến đổi giá trị **bên trong mạng**. Một ngưỡng ra quyết định, chẳng hạn \(p\ge0{,}5\) thì dự đoán lớp 1, thường được áp dụng **sau khi tính xác suất** và không nhất thiết nằm trong hàm được tối ưu bằng gradient. Phép ngưỡng cứng \(\mathbb{1}[z\ge0]\) không có gradient hữu ích ở hầu hết điểm; vì vậy mạng huấn luyện bằng backpropagation thường dùng hàm kích hoạt có đạo hàm hoặc đạo hàm dưới phù hợp.

### 3.2. Ví dụ XOR: một lớp affine chưa đủ

Bài toán XOR có hai đầu vào nhị phân:

| \(x_1\) | \(x_2\) | Nhãn \(y=x_1\oplus x_2\) |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

Giả sử bộ phân loại một neuron dùng \(\hat y=\mathbb{1}[w_1x_1+w_2x_2+b>0]\) và muốn phân loại **đúng cả bốn điểm**. Từ \((0,0)\mapsto0\), suy ra \(b\le0\). Từ \((1,0)\mapsto1\) và \((0,1)\mapsto1\), cần \(w_1+b>0\) và \(w_2+b>0\), suy ra:

\[
w_1+w_2+b>-b\ge0.
\]

Vậy đầu vào \((1,1)\) buộc được phân loại 1, trái với nhãn đúng 0. Điều đó chứng minh **XOR không phân tách tuyến tính** bằng một siêu phẳng.

Một mạng ẩn dùng **ReLU** biểu diễn XOR chính xác trên bốn điểm:

\[
\begin{aligned}
h_1&=\operatorname{ReLU}(x_1-x_2),\\
h_2&=\operatorname{ReLU}(x_2-x_1),\\
o&=h_1+h_2.
\end{aligned}
\]

Với \(x_i\in\{0,1\}\), \(o=1\) nếu hai bit khác nhau và \(o=0\) nếu chúng bằng nhau. Các trọng số lớp ẩn là \((1,-1)\) và \((-1,1)\), bias đều bằng 0; lớp đầu ra cộng hai giá trị ẩn. Đây là một **biểu diễn xác định**, không phải kết quả tự động có được từ mọi lần tối ưu ngẫu nhiên.

Ví dụ này cho thấy chính **sự kết hợp giữa neuron và hàm phi tuyến** tạo thêm khả năng biểu diễn. Bias vẫn rất quan trọng khi cần dịch chuyển các vùng kích hoạt, dù ví dụ XOR cụ thể ở trên tình cờ dùng bias bằng 0.

## 4. Các hàm kích hoạt thường gặp

Không có một hàm kích hoạt tốt nhất cho mọi kiến trúc và mục tiêu. Cần xét **miền giá trị**, **đạo hàm**, **chi phí tính toán** và vai trò của lớp.

| Hàm kích hoạt | Công thức | Miền giá trị | Điểm mạnh / lưu ý |
|---|---|---|---|
| **Identity** | \(\phi(z)=z\) | \(\mathbb R\) | Hợp lý cho đầu ra hồi quy không bị chặn; không tạo phi tuyến. |
| **Sigmoid** | \(\sigma(z)=1/(1+e^{-z})\) | \((0,1)\) | Phù hợp diễn giải xác suất nhị phân ở bước suy luận; dễ bão hòa với \(|z|\) lớn. |
| **Tanh** | \(\tanh(z)\) | \((-1,1)\) | Đầu ra quanh 0, vẫn bão hòa tại hai đầu. |
| **ReLU** | \(\max(0,z)\) | \([0,\infty)\) | Đơn giản, thường hiệu quả ở lớp ẩn; gradient bằng 0 phía âm. |
| **Leaky ReLU** | \(\max(z,\alpha z)\), \(0<\alpha<1\) | \(\mathbb R\) | Giữ nhánh gradient khác 0 khi \(z<0\); \(\alpha\) là siêu tham số. |
| **GELU** | \(z\,\Phi(z)\), \(\Phi\) là CDF chuẩn tắc | Không bị chặn trên và có thể âm | Kích hoạt trơn, phổ biến trong Transformer; chi phí khác ReLU. |
| **SiLU / Swish** | \(z\,\sigma(z)\) | Có thể âm, không bị chặn trên | Trơn, dùng trong một số kiến trúc hiện đại. |

### 4.1. Sigmoid

\[
\sigma(z)=\frac{1}{1+e^{-z}},\qquad
\sigma'(z)=\sigma(z)(1-\sigma(z)).
\]

Khi \(z\) tiến về \(+\infty\) hoặc \(-\infty\), đầu ra tiến sát 1 hoặc 0 và đạo hàm tiến về 0. Vì thế, trong một mạng sâu dùng sigmoid ở nhiều lớp ẩn, gradient có thể giảm mạnh khi lan truyền ngược qua nhiều tầng. **Sigmoid vẫn có ý nghĩa với dự đoán xác suất**, nhất là khi lấy xác suất từ một logit nhị phân ở thời điểm suy luận.

### 4.2. Tanh

\[
\frac{d}{dz}\tanh(z)=1-\tanh^2(z).
\]

Tanh đưa đầu ra về khoảng \((-1,1)\), giúp biểu diễn có tâm gần 0 trong nhiều trường hợp. Tuy nhiên, khi \(|z|\) lớn, gradient cũng gần 0. Tanh vẫn hữu ích trong một số cấu trúc trạng thái, cổng và bài toán có miền giá trị được ràng buộc.

### 4.3. ReLU

\[
\operatorname{ReLU}(z)=
\begin{cases}
0,&z\le0,\\
z,&z>0.
\end{cases}
\]

Với \(z<0\), đạo hàm bằng 0; với \(z>0\), đạo hàm bằng 1. Ở \(z=0\), ReLU không khả vi theo nghĩa thông thường và framework sử dụng một quy ước đạo hàm dưới để backpropagate. ReLU tránh bão hòa ở **nhánh dương** và tính toán đơn giản, nhưng một neuron luôn nhận \(z<0\) trên dữ liệu train có thể không được cập nhật hữu ích qua nhánh đó (**dead ReLU**).

Nguy cơ dead ReLU có thể tăng khi learning rate quá lớn làm các trọng số dịch chuyển mạnh, hoặc phân phối đầu vào khiến neuron luôn nằm ở miền âm. Leaky ReLU và một số hàm trơn có thể giảm vấn đề này, nhưng không bảo đảm mọi mô hình sẽ học tốt hơn.

### 4.4. Softmax có vai trò khác hàm kích hoạt lớp ẩn

Với logits \(z_1,\ldots,z_K\) của một mẫu, softmax tạo phân phối qua \(K\) lớp:

\[
p_k=\frac{e^{z_k}}{\sum_{j=1}^{K} e^{z_j}},
\qquad \sum_k p_k=1.
\]

**Softmax hoạt động trên cả vector logits**, không độc lập từng phần tử theo kiểu ReLU. Nó thường được dùng ở **đầu ra bài toán phân loại nhiều lớp loại trừ nhau** để diễn giải xác suất. Trong quá trình huấn luyện với `CrossEntropyLoss` của PyTorch, **truyền logits thô**; hàm loss đã thực hiện phép tính log-softmax phù hợp và ổn định số.

Nếu là bài toán **đa nhãn**, nhiều nhãn có thể cùng xuất hiện, mỗi nhãn thường dùng một logit và sigmoid riêng khi suy luận; không dùng softmax bắt các nhãn phải cộng thành 1. Với `BCEWithLogitsLoss`, cũng truyền logits thô.

## 5. Từ neuron đến mạng truyền thẳng nhiều lớp

Một mạng truyền thẳng (*feedforward neural network*) đưa thông tin đi qua các tầng theo hướng từ đầu vào đến đầu ra. Mạng nhiều lớp perceptron (**MLP**) thường tổ chức các tầng dense nối tiếp và đặt phi tuyến giữa các tầng.

Với đầu vào \(h^{(0)}=x\), lớp thứ \(\ell\) thực hiện:

\[
\boxed{
z^{(\ell)}=W^{(\ell)}h^{(\ell-1)}+b^{(\ell)},
\qquad
h^{(\ell)}=\phi_\ell(z^{(\ell)}).
}
\]

Lớp cuối có thể giữ nguyên logits thay vì áp dụng phi tuyến, tùy loss. Ví dụ:

~~~mermaid
flowchart LR
    X["Input: 4 đặc trưng"] --> L1["Dense 4 → 8"]
    L1 --> R1["ReLU"]
    R1 --> L2["Dense 8 → 4"]
    L2 --> R2["ReLU"]
    R2 --> L3["Dense 4 → 1"]
    L3 --> Y["Logit đầu ra"]
~~~

Mạng trên có hai lớp ẩn với 8 và 4 neuron, lớp cuối một logit. Số tham số:

\[
\underbrace{(4\cdot8+8)}_{\text{lớp 1}=40}
+\underbrace{(8\cdot4+4)}_{\text{lớp 2}=36}
+\underbrace{(4\cdot1+1)}_{\text{lớp 3}=5}
=\boxed{81}.
\]

Các lớp ReLU trong ví dụ không có tham số học được. Nếu đưa batch 16 mẫu vào, dữ liệu có lần lượt các shape `[16,4]`, `[16,8]`, `[16,4]`, `[16,1]`.

### 5.1. Chiều rộng và chiều sâu

- **Chiều rộng (width)** là số neuron/đặc trưng tại một tầng; tăng chiều rộng có thể cho nhiều hướng biểu diễn hơn, đồng thời tăng số tham số và tính toán.
- **Chiều sâu (depth)** là số tầng có tham số/biến đổi được xếp theo chuỗi; nhiều tầng có thể kết hợp đặc trưng từ đơn giản thành phức tạp.
- Số tham số lớn hơn không đồng nghĩa độ chính xác test cao hơn. Khả năng học còn phụ thuộc dữ liệu, hàm mất mát, optimizer, điều chuẩn, chuẩn hóa và cách đánh giá.

Với một số lớp và hàm kích hoạt phi tuyến, mạng đủ rộng có thể xấp xỉ nhiều hàm liên tục trên miền compact theo các định lý xấp xỉ phổ quát với điều kiện phù hợp. Tuy nhiên, **khả năng biểu diễn về mặt lý thuyết không bảo đảm** gradient descent tìm được nghiệm tốt, lượng dữ liệu đủ, khả năng tổng quát hóa hay hiệu quả tính toán.

### 5.2. Hidden representation là gì?

Mỗi tầng ẩn tạo một vector \(h^{(\ell)}\), tức **biểu diễn trung gian** của đầu vào. Một mạng phân loại ảnh có thể học các đặc trưng như biên, hình dạng và mẫu phức tạp; mạng văn bản có thể học một biểu diễn câu. Đó là kết quả của các phép biến đổi có trọng số và phi tuyến được học từ mục tiêu huấn luyện, không phải thuộc tính được gán sẵn cho từng neuron.

Tầng dense cũng xuất hiện ở đầu ra của CNN (classification head), trong các khối feedforward của Transformer và trong các phép biến đổi thông điệp của nhiều GNN. Chúng có cùng nguyên tắc neuron nhưng **kiến trúc lớn hơn còn bao gồm tích chập, attention hoặc trao đổi theo cạnh**.

## 6. Trọng số và bias được học qua gradient như thế nào?

Để học, ta chọn **hàm mất mát** \(L\) đo sai khác giữa dự đoán và mục tiêu, tính đạo hàm của \(L\) theo trọng số/bias, rồi dùng optimizer cập nhật tham số.

Với SGD và learning rate \(\eta>0\):

\[
w\leftarrow w-\eta\,\frac{\partial L}{\partial w},
\qquad
b\leftarrow b-\eta\,\frac{\partial L}{\partial b}.
\]

### 6.1. Đạo hàm của một neuron

Giả sử \(z=w^\top x+b\), \(a=\phi(z)\), loss \(L(a,y)\). Theo **quy tắc dây chuyền**:

\[
\frac{\partial L}{\partial w_i}
=\frac{\partial L}{\partial a}
\frac{da}{dz}\frac{\partial z}{\partial w_i}
=\frac{\partial L}{\partial a}\phi'(z)x_i,
\]

\[
\frac{\partial L}{\partial b}
=\frac{\partial L}{\partial a}\phi'(z).
\]

Đây là lý do đạo hàm của hàm kích hoạt có ảnh hưởng trực tiếp đến khả năng học. Với nhiều lớp, gradient của tầng trước còn đi qua các ma trận trọng số và đạo hàm của các hàm kích hoạt ở các tầng phía sau.

### 6.2. Ví dụ cập nhật SGD với sigmoid + binary cross-entropy

Cho một neuron nhị phân với \(z=w^\top x+b\), \(p=\sigma(z)\), nhãn \(y\in\{0,1\}\) và binary cross-entropy:

\[
L=-\big[y\log p+(1-y)\log(1-p)\big].
\]

Khi kết hợp **sigmoid với BCE**, gradient theo logit rút gọn thành:

\[
\frac{\partial L}{\partial z}=p-y,
\qquad
\frac{\partial L}{\partial w}=(p-y)x,
\qquad
\frac{\partial L}{\partial b}=p-y.
\]

Dùng lại \(x=(2,-1)\), \(w=(0{,}5,-0{,}25)\), \(b=0{,}1\), ta có \(z=1{,}35\) và \(p\approx0{,}7941\). Nếu nhãn đúng là \(y=1\):

\[
\begin{aligned}
\delta &=p-y\approx-0{,}2059,\\
\nabla_w L&=\delta(2,-1)\approx(-0{,}4118,0{,}2059),\\
\frac{\partial L}{\partial b}&\approx-0{,}2059.
\end{aligned}
\]

Một bước SGD với \(\eta=0{,}1\) cho:

\[
\begin{aligned}
w_{\mathrm{mới}}&\approx
(0{,}5,-0{,}25)-0{,}1(-0{,}4118,0{,}2059)
=(0{,}5412,-0{,}2706),\\
b_{\mathrm{mới}}&\approx0{,}1-0{,}1(-0{,}2059)=0{,}1206.
\end{aligned}
\]

Logit mới trên đúng mẫu đó xấp xỉ \(1{,}4736\), lớn hơn \(1{,}35\); do nhãn là 1, mô hình đã tăng xác suất lớp đúng và giảm BCE trên mẫu này. Đây là ví dụ **một bước, một mẫu**, không bảo đảm mọi bước SGD đều làm loss giảm khi dùng mini-batch, learning rate lớn hoặc mô hình phi tuyến phức tạp.

### 6.3. Backpropagation qua hai lớp

Xét \(z_1=W_1x+b_1\), \(h=\phi(z_1)\), \(z_2=W_2h+b_2\), loss \(L(z_2,y)\). Đặt \(\delta_2=\partial L/\partial z_2\), dùng ký hiệu \(\odot\) cho nhân từng phần tử:

\[
\begin{aligned}
\frac{\partial L}{\partial W_2}&=\delta_2 h^\top,
&\frac{\partial L}{\partial b_2}&=\delta_2,\\
\delta_1&=(W_2^\top\delta_2)\odot\phi'(z_1),\\
\frac{\partial L}{\partial W_1}&=\delta_1 x^\top,
&\frac{\partial L}{\partial b_1}&=\delta_1.
\end{aligned}
\]

Đây là dạng vector của việc lan truyền gradient ngược từ lớp cuối về lớp đầu. Với batch, framework cộng hoặc lấy trung bình các đóng góp theo cách loss được khai báo. **Autograd** tự thực hiện các phép đạo hàm này, nhưng hiểu công thức giúp tìm lỗi khi tensor không có gradient, activation bão hòa hoặc nhánh mạng bị ngắt.

## 7. Chọn kích hoạt và thiết kế lớp đầu ra theo tác vụ

Lớp ẩn và lớp đầu ra phục vụ mục đích khác nhau. **Lớp ẩn** học biểu diễn; **lớp đầu ra** phải tương thích với biến đích, loss và cách diễn giải dự đoán.

| Tác vụ | Đầu ra mô hình khi train | Hàm loss điển hình | Khi suy luận |
|---|---|---|---|
| Hồi quy giá trị thực không bị chặn | Một hoặc nhiều giá trị thực, **identity** ở đầu ra. | MSE, MAE, Huber hoặc NLL phù hợp. | Dùng trực tiếp giá trị dự đoán; kiểm tra đơn vị. |
| Phân loại nhị phân | **Một logit** \(z\in\mathbb R\). | `BCEWithLogitsLoss` nhận logit thô. | Dùng \(\sigma(z)\) để ra xác suất; chọn ngưỡng bằng validation. |
| Phân loại một trong \(K\) lớp | **\(K\) logits**. | `CrossEntropyLoss` nhận logits thô và chỉ số lớp. | Softmax để xem xác suất, argmax để chọn lớp. |
| Phân loại đa nhãn | **\(K\) logits**, từng nhãn có thể cùng đúng. | `BCEWithLogitsLoss` theo từng nhãn. | Sigmoid theo từng logit, ngưỡng phù hợp từng nhãn. |
| Hồi quy phải dương | Đầu ra qua hàm dương, ví dụ softplus, nếu mô hình yêu cầu. | Loss trên giá trị/likelihood tương ứng. | Kiểm tra ảnh hưởng của ràng buộc và đơn vị. |

**Lưu ý:** Không nên đưa sigmoid vào cuối mô hình rồi tiếp tục truyền kết quả vào `BCEWithLogitsLoss`; làm vậy biến xác suất thành "logit đầu vào" của loss và sai về ý nghĩa. Tương tự, `CrossEntropyLoss` nhận logits, không cần softmax trước. Đầu ra có sigmoid hoặc softmax có thể được tạo **riêng trong bước dự đoán**.

### 7.1. Các yếu tố liên quan ngoài hàm kích hoạt

Nếu mạng sâu học kém, nguyên nhân có thể nằm ở nhiều nơi:

- **Khởi tạo trọng số:** Trọng số quá lớn có thể đẩy sigmoid/tanh vào vùng bão hòa; quá nhỏ có thể khiến tín hiệu hoặc gradient yếu. Khởi tạo Xavier/Glorot thường được cân nhắc với tanh; He/Kaiming thường được cân nhắc với ReLU và các biến thể phù hợp, theo giả định của từng phép khởi tạo.
- **Dịch chuyển phân phối activation:** Đặc trưng chưa chuẩn hóa hoặc nhiều lớp liên tiếp có thể làm quá trình tối ưu khó ổn định; chuẩn hóa đầu vào và một số kỹ thuật normalization có thể giúp.
- **Độ sâu và gradient:** Tích nhiều ma trận/đạo hàm có thể dẫn đến **vanishing** hoặc **exploding gradients**. Skip/residual connections và các thiết kế hiện đại hỗ trợ dòng gradient.
- **Learning rate và optimizer:** Tham số cập nhật quá mạnh có thể làm neuron ReLU chuyển hẳn sang miền âm; learning rate quá nhỏ làm việc học chậm.
- **Dữ liệu/nhãn:** Mạng đúng về toán học vẫn học sai nếu nhãn, cách chia tập hoặc các đặc trưng đầu vào sai.

Không có quy tắc rằng mọi lớp đều phải dùng cùng một kích hoạt hoặc luôn thêm normalization. Các lựa chọn cần được kiểm chứng với dữ liệu và ngân sách huấn luyện của từng tác vụ.

## 8. Ví dụ thực hành PyTorch: mô hình affine và MLP trên XOR

Đây là ví dụ tự chứa trên bốn điểm XOR, dùng CPU để có thể chạy cả ở môi trường không có GPU. Ví dụ so sánh **một lớp affine** với **mạng có ReLU** khi giữ cùng kiểu đầu ra một logit và cùng BCE loss.

~~~python
import torch
from torch import nn

torch.manual_seed(42)

# 4 điểm XOR. Dữ liệu rất nhỏ: dùng để minh họa khả năng biểu diễn.
x = torch.tensor(
    [[0.0, 0.0],
     [0.0, 1.0],
     [1.0, 0.0],
     [1.0, 1.0]],
    dtype=torch.float32,
)
y = torch.tensor([0.0, 1.0, 1.0, 0.0], dtype=torch.float32)

linear_model = nn.Linear(2, 1)
nonlinear_model = nn.Sequential(
    nn.Linear(2, 8),  # [4, 2] -> [4, 8]
    nn.ReLU(),
    nn.Linear(8, 1),  # [4, 8] -> [4, 1]
)

loss_fn = nn.BCEWithLogitsLoss()  # Nhận logits, không cần sigmoid trước.


def fit(model, epochs=1200, lr=0.05):
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    for _ in range(epochs):
        optimizer.zero_grad(set_to_none=True)
        logits = model(x).squeeze(-1)  # [4]
        loss = loss_fn(logits, y)
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        logits = model(x).squeeze(-1)
        final_loss = loss_fn(logits, y)
        probabilities = torch.sigmoid(logits)
        predictions = (probabilities >= 0.5).to(dtype=torch.int64)
        accuracy = (predictions == y.to(torch.int64)).float().mean()

    return final_loss.item(), probabilities.tolist(), predictions.tolist(), accuracy.item()


for name, model in [
    ("Affine only", linear_model),
    ("MLP with ReLU", nonlinear_model),
]:
    loss, probabilities, predictions, accuracy = fit(model)
    print(name)
    print("  params:", sum(p.numel() for p in model.parameters()))
    print("  loss:", round(loss, 4))
    print("  probabilities:", [round(v, 3) for v in probabilities])
    print("  predictions:", predictions)
    print("  accuracy:", round(accuracy, 3))
~~~

**Điều cần quan sát:**

1. Mô hình affine `nn.Linear(2,1)` có \(2+1=3\) tham số và **không thể** phân tách hoàn hảo bốn điểm XOR bằng một ngưỡng logit, bất kể huấn luyện bao lâu.
2. MLP `Linear(2,8) → ReLU → Linear(8,1)` có \((2\cdot8+8)+(8\cdot1+1)=33\) tham số; biểu diễn phi tuyến có khả năng phân loại đúng cả bốn điểm.
3. Kết quả huấn luyện của MLP phụ thuộc khởi tạo, learning rate và quá trình tối ưu. Đoạn code dùng seed để thuận tiện chạy lại, **không cam kết** đạt một giá trị loss hoặc accuracy cố định ở mọi phiên bản/hệ thống.
4. Với bài toán XOR cực nhỏ, đo accuracy trên chính bốn điểm train chỉ chứng minh khả năng khớp ví dụ. **Không dùng con số đó để suy luận khả năng tổng quát hóa trên dữ liệu thực**.
5. Mạng trả **logits**, `BCEWithLogitsLoss` tính loss và `torch.sigmoid` chỉ được áp dụng khi muốn đọc xác suất cuối cùng. Nếu thay bằng `nn.Sigmoid` ở đầu ra, cần thay cách tính loss cho phù hợp.

Để kiểm tra neuron bằng tay trong PyTorch mà không huấn luyện, có thể đặt trọng số xác định:

~~~python
with torch.no_grad():
    neuron = nn.Linear(2, 1)
    neuron.weight.copy_(torch.tensor([[0.5, -0.25]]))
    neuron.bias.fill_(0.1)

    sample = torch.tensor([[2.0, -1.0]])
    z = neuron(sample)
    a_relu = torch.relu(z)
    a_sigmoid = torch.sigmoid(z)

    print("z =", z.item())                  # 1.35 (xấp xỉ)
    print("ReLU(z) =", a_relu.item())        # 1.35 (xấp xỉ)
    print("sigmoid(z) =", a_sigmoid.item())  # ~0.7941
~~~

Trong notebook thực hành, người học nên thay đổi một biến tại một thời điểm: giữ \(w,x\) rồi thay \(b\); giữ \(w,b\) rồi đổi ReLU thành tanh; hoặc bỏ ReLU ở lớp ẩn và xem kết quả so sánh thay đổi ra sao. **Thay đổi có kiểm soát** giúp quy nguyên nhân cải thiện hoặc suy giảm cho đúng thành phần.

## 9. Phân tích kết quả và chẩn đoán lỗi thường gặp

| Quan sát | Giải thích có thể xảy ra | Kiểm tra / xử lý |
|---|---|---|
| Nhiều lớp `Linear` nhưng mô hình không giải được XOR. | Không có kích hoạt phi tuyến nên toàn mạng vẫn affine. | Chèn kích hoạt phù hợp giữa các lớp và kiểm tra forward. |
| Lớp có `[B,d_in]` đầu vào nhưng phép nhân ma trận báo sai chiều. | Khai báo `in_features` sai hoặc reshape nhầm. | In shape của tensor và weight; thống nhất chiều batch và đặc trưng. |
| Đầu ra toàn số 0 sau ReLU. | Pre-activation phần lớn âm; có thể có dead ReLU. | Quan sát phân phối \(z\), gradient, khởi tạo và learning rate. |
| Sigmoid/tanh gần như luôn ở giá trị biên. | Bão hòa do logit có độ lớn lớn. | Kiểm tra scale dữ liệu, trọng số, khởi tạo và normalization. |
| Loss phân loại sai hoặc đứng yên. | Sai cặp output–loss; dùng sigmoid trước BCEWithLogitsLoss, nhãn sai shape hoặc dtype. | So đầu ra với yêu cầu của loss; in min/max logits và nhãn. |
| Bias không nhận gradient. | Đặt `bias=False`, đóng băng tham số, hoặc nhánh computation graph bị ngắt. | Kiểm tra `requires_grad`, graph, `parameter.grad` sau backward. |
| Tăng số neuron nhưng validation kém hơn. | Quá khớp, dữ liệu ít hoặc cấu hình tối ưu chưa hợp lý. | So train/validation, điều chuẩn và ngân sách thí nghiệm; không kết luận chỉ từ loss train. |
| Hai lần chạy cùng seed vẫn hơi khác trên GPU. | Phép toán song song hoặc backend có thể không hoàn toàn xác định. | Ghi môi trường, thuật toán và thiết lập deterministic; đánh giá nhiều seed khi cần. |

### 9.1. Hình dạng tensor và việc tự tạo tensor trong `forward`

Trong PyTorch, một tensor được tạo mặc định trên CPU. Nếu mô hình đã chuyển sang GPU nhưng tensor phụ trợ trong `forward` vẫn nằm CPU, phép toán giữa hai thiết bị có thể lỗi. Cách an toàn là tạo tensor mới theo thiết bị và dtype của tensor hiện có, chẳng hạn `torch.zeros_like(x)`, hoặc chuyển thiết bị một cách chủ động. Cần bảo đảm **mô hình, đầu vào và nhãn phù hợp với cùng thiết bị** cho các phép tính liên quan.

### 9.2. Không nhầm tham số, activation và gradient

- **Tham số (\(W,b\))** được lưu và tối ưu; số lượng thường độc lập batch size.
- **Activation (\(z,h\))** là kết quả forward, thay đổi theo từng mẫu và thường phải giữ một phần để backpropagate.
- **Gradient** là đạo hàm của loss theo từng tham số hoặc tensor trung gian; nó cho biết hướng thay đổi loss tại giá trị hiện tại, không phải "điểm quan trọng tuyệt đối" của đặc trưng.
- **Loss** được tính từ dự đoán và nhãn; **optimizer** dùng gradient để cập nhật tham số, còn kiến trúc định nghĩa phép biến đổi có thể thực hiện.

Vì vậy, thêm tầng hoặc tăng batch size có thể làm bộ nhớ activation tăng đáng kể dù số tham số của mô hình được giữ nguyên, đặc biệt với đầu vào ảnh/chuỗi lớn.

## 10. Neuron và lớp phi tuyến trong các miền deep learning

| Loại dữ liệu | Neuron, trọng số, bias và phi tuyến xuất hiện ở đâu? | Điều cần nhớ |
|---|---|---|
| **Ảnh** | CNN dùng kernel tích chập (trọng số chia sẻ) và kích hoạt phi tuyến; lớp dense ở classification head. | Tích chập tận dụng cấu trúc không gian, không giống một lớp dense nối mọi pixel với mọi neuron. |
| **Âm thanh** | Các tầng dense hoặc tích chập xử lý spectrogram/embedding; activation giúp mô hình học mẫu thời gian–tần số phức tạp. | Sample rate, thời lượng và cách trích đặc trưng cũng quyết định hiệu quả. |
| **Văn bản** | Transformer có các phép chiếu tuyến tính và khối feedforward thường dùng GELU hoặc biến thể gated. | Attention tạo tương tác giữa token; MLP xử lý biểu diễn sau các phép chiếu. |
| **Chuỗi thời gian** | MLP dự báo từ vector lag, các mạng chuỗi dùng phép biến đổi affine và phi tuyến/cổng theo thời điểm. | Không đưa biến tương lai vào đầu vào; cần chia dữ liệu theo thời gian. |
| **Đồ thị** | GNN kết hợp thông điệp từ nút lân cận với phép biến đổi trọng số và kích hoạt. | Quan hệ cạnh và quá trình tổng hợp hàng xóm là phần riêng của mô hình đồ thị. |

Trọng số trong mọi trường hợp đều được học theo tín hiệu từ mục tiêu; bias dịch chuyển phản ứng của một số phép biến đổi; kích hoạt phi tuyến cho phép kết hợp đặc trưng phức tạp. Tuy nhiên, thiết kế tổng thể còn cần xét **tính cục bộ, thứ tự, attention hoặc cấu trúc đồ thị**, chứ không thể chỉ thay kích thước lớp dense để giải quyết mọi bài toán.

## 11. Một quy trình thí nghiệm có kiểm soát

Giả sử cần phân loại một bộ dữ liệu có \(d\) đặc trưng đầu vào và hai lớp. Có thể so các phương án dưới đây với **cùng cách chia train/validation/test, chuẩn hóa theo train, loss và tiêu chí đánh giá**:

| Thí nghiệm | Kiến trúc | Câu hỏi cần trả lời |
|---|---|---|
| **E0** | `Linear(d,1)` | Một ranh giới affine có đủ không? |
| **E1** | `Linear(d,16) → ReLU → Linear(16,1)` | Thêm một lớp ẩn phi tuyến cải thiện validation thế nào? |
| **E2** | `Linear(d,16) → Tanh → Linear(16,1)` | Chỉ thay kích hoạt so với E1 có ích không? |
| **E3** | `Linear(d,64) → ReLU → Linear(64,1)` | Tăng chiều rộng so với E1 ảnh hưởng chất lượng và chi phí ra sao? |
| **E4** | `Linear(d,16,bias=False) → ReLU → Linear(16,1,bias=False)` | Bỏ bias làm thay đổi khả năng khớp dữ liệu thế nào? |

Nên cố định hoặc ghi rõ các yếu tố có thể gây nhiễu: seed, số epoch hoặc ngân sách tính toán, optimizer, learning rate, batch size, preprocessing và ngưỡng phân loại. Vì mô hình E4 thay đổi bias ở **cả hai lớp**, kết quả chỉ trả lời câu hỏi "bỏ bias trên toàn mạng"; nếu muốn biết vai trò bias ở từng lớp, cần thêm thí nghiệm riêng.

Khi diễn giải:

- **Train và validation đều kém:** Kiểm tra dữ liệu, khả năng biểu diễn, loss, khởi tạo và tốc độ học.
- **Train tốt nhưng validation kém:** Có thể quá khớp hoặc phân phối dữ liệu khác nhau; tăng chiều rộng chưa chắc có lợi.
- **Loss gần như không giảm:** Kiểm tra gradient, tính đúng cặp output–loss, activation bão hòa, learning rate hoặc nhãn.
- **Validation tăng nhưng thời gian/VRAM quá lớn:** Cân nhắc đánh đổi giữa chất lượng và tài nguyên, không chỉ metric tốt nhất.

Sau khi chọn cấu hình qua validation, sử dụng test độc lập để báo cáo cuối cùng. Khi kết quả giữa hai cấu hình rất sát nhau, nên chạy thêm seed/đánh giá biến động trước khi kết luận hơn kém.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tính neuron

Cho \(x=(1,3,-2)\), \(w=(2,-1,0{,}5)\), \(b=-0{,}5\).

1. Tính \(z=w^\top x+b\).
2. Tính đầu ra qua ReLU.
3. Nếu thay bias bằng \(b=2\), đầu ra ReLU thay đổi thành bao nhiêu?

### Bài 2 — Shape và số tham số

Một MLP có đầu vào \(d=12\), lớp ẩn 20 neuron với ReLU, lớp đầu ra 3 logits phân loại nhiều lớp. Các lớp dense đều có bias.

1. Viết kích thước ma trận trọng số và vector bias của từng lớp.
2. Tính tổng số tham số.
3. Với batch size 64, tensor sau mỗi lớp có shape gì?

### Bài 3 — Vai trò phi tuyến

Xét \(h=W_1x+b_1\), \(z=W_2h+b_2\) với hai lớp dense nhưng **không có kích hoạt**.

1. Rút gọn thành \(z=W'x+b'\).
2. Vì sao tăng thêm nhiều lớp cùng kiểu không giúp phân loại XOR bằng một ngưỡng trên đầu ra đơn?
3. Nêu một mô hình có phi tuyến có thể biểu diễn XOR.

### Bài 4 — Kích hoạt và loss

Một mạng nhị phân dùng `nn.Linear(16,1)` làm lớp cuối và `nn.BCEWithLogitsLoss()` khi train.

1. Có nên thêm `nn.Sigmoid()` vào mô hình trước khi gọi loss không?
2. Làm sao thu được xác suất từ logits khi suy luận?
3. Nếu bài toán chuyển thành phân loại đúng một trong năm lớp, cần điều chỉnh kích thước đầu ra và loss thế nào?

### Bài 5 — Một bước cập nhật

Neuron tuyến tính \(z=wx+b\) có \(x=2\), \(w=1\), \(b=0\), nhãn hồi quy \(y=4\) và loss \(L=\frac12(z-y)^2\). Với SGD learning rate \(\eta=0{,}1\):

1. Tính loss và \(\partial L/\partial z\).
2. Tính gradient theo \(w,b\).
3. Tính \(w_{\mathrm{mới}},b_{\mathrm{mới}}\) và loss mới trên chính mẫu đó.

### Bài 6 — Thiết kế thí nghiệm

Một mạng nhiều lớp ReLU có train loss không giảm, log gradient phần lớn là 0. Hãy đề xuất **ba giả thuyết** và **mỗi giả thuyết một phép kiểm tra cụ thể**. Giải thích vì sao chỉ tăng số neuron chưa phải cách sửa có căn cứ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** \(z=2\cdot1-1\cdot3+0{,}5(-2)-0{,}5=-2{,}5\); ReLU trả 0. Với \(b=2\), \(z=2-3-1+2=0\), ReLU vẫn là 0. Ví dụ cho thấy **thay bias không bảo đảm đầu ra thay đổi** khi ReLU vẫn ở nhánh bằng 0; muốn thấy đổi khác, thử \(b=3\) thì ReLU trả 1.

**Bài 2.** Lớp 1 có \(W_1\) shape \(20\times12\), bias 20: \(20\cdot12+20=260\) tham số. Lớp 2 có \(W_2\) shape \(3\times20\), bias 3: \(3\cdot20+3=63\). Tổng **323**. Batch lần lượt `[64,12]` → `[64,20]` → `[64,3]`.

**Bài 3.** \(W'=W_2W_1\), \(b'=W_2b_1+b_2\). Một chuỗi affine vẫn có ranh giới theo một siêu phẳng cho đầu ra đơn. Mạng với \(h_1=\operatorname{ReLU}(x_1-x_2)\), \(h_2=\operatorname{ReLU}(x_2-x_1)\), \(o=h_1+h_2\) cho đúng XOR trên đầu vào nhị phân.

**Bài 4.** Không: `BCEWithLogitsLoss` nhận logit thô. Dùng `torch.sigmoid(logits)` tại suy luận để thu xác suất. Với 5 lớp loại trừ nhau, lớp cuối có **5 logits**, sử dụng `CrossEntropyLoss` với nhãn chỉ số lớp, softmax khi cần đọc xác suất.

**Bài 5.** \(z=2\), \(L=\frac12(2-4)^2=2\), \(\partial L/\partial z=z-y=-2\), \(\partial L/\partial w=-2\cdot2=-4\), \(\partial L/\partial b=-2\). Suy ra \(w_{\mathrm{mới}}=1-0{,}1(-4)=1{,}4\), \(b_{\mathrm{mới}}=0-0{,}1(-2)=0{,}2\), \(z_{\mathrm{mới}}=1{,}4\cdot2+0{,}2=3\), loss mới \(=\frac12(3-4)^2=0{,}5\).

**Bài 6.** Ví dụ: (i) **dead ReLU** do \(z<0\) gần như toàn bộ → đo histogram pre-activation và tỷ lệ activation bằng 0; (ii) **learning rate quá cao** → ghi norm gradient, tham số và thử giảm learning rate có kiểm soát; (iii) **sai luồng gradient** do đóng băng tham số hoặc `detach()` ngoài ý muốn → kiểm tra `requires_grad`, `grad_fn` và `.grad` sau backward. Có thể còn vấn đề scale dữ liệu/khởi tạo, nhãn hoặc loss.

</details>

## 13. Ghi nhớ và tự kiểm chứng

- Một neuron tính **\(z=w^\top x+b\)** rồi tạo đầu ra **\(a=\phi(z)\)**. Trọng số quyết định cách phối hợp đặc trưng; bias dịch chuyển điểm kích hoạt hoặc ranh giới.
- Lớp dense trên batch tính **\(Z=XW^\top+b\)** theo quy ước mỗi hàng là một mẫu. Số tham số có bias là **\(d_{\mathrm{in}}d_{\mathrm{out}}+d_{\mathrm{out}}\)**.
- Ghép nhiều lớp affine mà **không có phi tuyến** vẫn chỉ tương đương một phép affine. ReLU, tanh, GELU và các kích hoạt khác tạo khả năng học quan hệ phức tạp hơn.
- **Sigmoid và softmax thường dùng để diễn giải xác suất đầu ra**, nhưng các loss tích hợp như `BCEWithLogitsLoss` và `CrossEntropyLoss` nhận **logits thô**.
- Đạo hàm của kích hoạt nằm trên đường truyền gradient; hiện tượng bão hòa, dead ReLU, khởi tạo sai hoặc learning rate không phù hợp có thể cản trở việc học.
- Độ sâu, chiều rộng, kích hoạt và bias cần được đánh giá bằng **thí nghiệm có đối chứng** trên dữ liệu phù hợp; kết quả trên train không đủ để kết luận về khả năng tổng quát hóa.

Khi chuyển sang các bài học CNN, Transformer, mạng chuỗi hoặc GNN, hãy tiếp tục nhận diện **đầu vào của phép biến đổi, trọng số được học, bias, phi tuyến, kích thước tensor và đường truyền gradient**. Đó là cách đọc được mô hình, giải thích kết quả thực nghiệm và tìm nguyên nhân khi mạng học không như mong đợi.
