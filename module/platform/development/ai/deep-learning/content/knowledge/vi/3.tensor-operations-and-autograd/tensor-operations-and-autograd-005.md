# Biểu diễn đồ thị tính toán và tự động vi phân

Trong học sâu, một mạng nơ-ron liên tục biến đổi tensor: nhận ảnh, âm thanh, văn bản, chuỗi thời gian hoặc dữ liệu đồ thị; áp dụng các phép nhân ma trận, tích chập, hàm kích hoạt, attention và phép tổng hợp; cuối cùng tính **hàm mất mát** để điều chỉnh tham số. Muốn huấn luyện bằng gradient, ta phải biết mỗi phép biến đổi ảnh hưởng đến hàm mất mát như thế nào.

**Đồ thị tính toán** (computational graph) mô tả quan hệ phụ thuộc giữa các phép tính. **Tự động vi phân** (automatic differentiation, AD) vận dụng quy tắc dây chuyền ngay trên những quan hệ đó để tính đạo hàm một cách có hệ thống. **Lan truyền ngược** (backpropagation) là cách thực hiện AD theo chế độ ngược, đặc biệt hiệu quả khi hàm mất mát là một vô hướng nhưng mô hình có rất nhiều tham số.

Bài này thuộc chương **Tensor và autograd** của module **AI_DEEP_LEARNING**. Các nguyên tắc sẽ được áp dụng vào việc thiết kế, huấn luyện và đánh giá mạng nơ-ron trên nhiều kiểu dữ liệu; ví dụ thực hành sử dụng PyTorch.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Đọc và tự xây dựng một đồ thị tính toán từ các phép toán tensor.
2. Áp dụng quy tắc dây chuyền trên từng cạnh của đồ thị; cộng gradient đúng khi một giá trị được sử dụng ở nhiều nhánh.
3. Phân biệt vi phân tự động chế độ tiến và chế độ ngược, đạo hàm của hàm vô hướng và đạo hàm của hàm vector.
4. Tự tính đạo hàm của ví dụ đơn giản và đối chiếu với kết quả PyTorch autograd.
5. Giải thích các khái niệm **requires_grad**, **leaf tensor**, **grad_fn**, **backward**, **grad**, **detach**, **no_grad** và tích lũy gradient.
6. Nhận biết các lỗi thường gặp khi huấn luyện mô hình và khi kiểm tra gradient.

## 1. Đồ thị tính toán biểu diễn điều gì?

Xét một biểu thức:

\[
m=xw,\qquad a=m+b,\qquad L=a^2+a.
\]

Ta có thể thực hiện biểu thức trong một dòng, nhưng đồ thị tính toán tách nó thành từng bước:

- **Đầu vào và tham số:** \(x,w,b\).
- **Phép toán:** nhân \(xw\), cộng \(m+b\), bình phương \(a^2\), cộng lần cuối.
- **Giá trị trung gian:** \(m,a,s=a^2\).
- **Đầu ra:** \(L=s+a\).

~~~mermaid
flowchart LR
    x["x"] --> mul["m = x × w"]
    w["w"] --> mul
    mul --> add["a = m + b"]
    b["b"] --> add
    add --> square["s = a²"]
    square --> loss["L = s + a"]
    add --> loss
~~~

Mỗi mũi tên cho biết giá trị đầu ra của một nút là đầu vào của phép toán khác. Vì các giá trị trung gian có thể được sử dụng nhiều lần, đồ thị có các **nhánh**: \(a\) đi vào cả nút bình phương và nút cộng cuối. Sự chia nhánh này sẽ quan trọng khi tính gradient.

Trong một lượt thực thi thông thường, đồ thị của các phép toán đã chạy là **đồ thị có hướng không chu trình** (directed acyclic graph, DAG). Mô hình có vòng lặp trong mã nguồn, ví dụ mạng hồi quy theo thời gian, vẫn có thể được xem như chuỗi các phép tính được **trải theo từng bước thời gian** (unroll) cho một lần chạy hữu hạn. Đồ thị phụ thuộc vào các phép toán thực sự đã được thực hiện.

> Cần phân biệt **đồ thị tính toán** với **đồ thị dữ liệu** trong graph neural network (GNN). Đồ thị dữ liệu mô tả các nút/cạnh của đối tượng cần học; đồ thị tính toán mô tả các bước mà chương trình thực hiện trên dữ liệu, kể cả khi chương trình đang xử lý một GNN.

### 1.1. Hai lượt đi trên đồ thị

| Lượt đi | Hướng | Mục đích | Thông tin sử dụng |
|---|---|---|---|
| **Forward pass** | Từ đầu vào đến đầu ra | Tính dự đoán, giá trị trung gian và hàm mất mát | Giá trị của tensor và các phép toán. |
| **Backward pass** | Từ hàm mất mát về các tensor cần đạo hàm | Tính gradient để tối ưu tham số | Quy tắc đạo hàm cục bộ và gradient nhận từ phía sau. |

Ở lượt forward, với \(x=2,w=3,b=1\), ta có:

\[
m=2\cdot3=6,\qquad
a=6+1=7,\qquad
s=7^2=49,\qquad
L=49+7=56.
\]

Các giá trị trung gian giúp làm phép tính rõ ràng, đồng thời một số giá trị phải được lưu hoặc tái tạo khi chạy backward.

## 2. Quy tắc dây chuyền: nền tảng của autograd

Giả sử \(u=g(x)\) và \(L=f(u)\). Quy tắc dây chuyền cho hàm một biến là:

\[
\boxed{\frac{dL}{dx}
=\frac{dL}{du}\frac{du}{dx}.}
\]

Ý nghĩa: nếu thay đổi \(x\) một lượng nhỏ, giá trị \(u\) thay đổi; sự thay đổi đó lại tác động đến \(L\). Đạo hàm toàn phần được tạo từ các **đạo hàm cục bộ** của từng phép toán.

Ví dụ với \(u=3x+1\), \(L=u^2\):

\[
\frac{dL}{du}=2u,\qquad
\frac{du}{dx}=3,\qquad
\frac{dL}{dx}=6(3x+1).
\]

Khi có nhiều nhánh cùng đi vào \(L\), phải cộng đóng góp của mọi đường đi phụ thuộc vào giá trị cần lấy đạo hàm.

### 2.1. Quy tắc cộng gradient tại điểm phân nhánh

Nếu \(L=f(u,v)\) và \(u=u(x),\,v=v(x)\), thì:

\[
\boxed{\frac{dL}{dx}
=\frac{\partial L}{\partial u}\frac{du}{dx}
+\frac{\partial L}{\partial v}\frac{dv}{dx}.}
\]

Ví dụ \(L=x^2+x\) có hai đường phụ thuộc vào \(x\):

\[
\frac{dL}{dx}=\underbrace{2x}_{\text{nhánh bình phương}}
+\underbrace{1}_{\text{nhánh trực tiếp}}.
\]

**Không được chỉ giữ gradient của một nhánh.** Trong mạng nơ-ron có residual connection, shared weight hoặc một tensor được dùng nhiều lần, quy tắc cộng đóng góp này xuất hiện thường xuyên.

## 3. Tính lan truyền ngược bằng tay trên một đồ thị

Quay lại ví dụ:

\[
m=xw,\qquad a=m+b,\qquad s=a^2,\qquad L=s+a.
\]

Tại \(x=2,w=3,b=1\), lượt forward cho \(m=6,a=7,s=49,L=56\).

Bắt đầu backward bằng đạo hàm của \(L\) theo chính nó:

\[
\frac{\partial L}{\partial L}=1.
\]

Từ \(L=s+a\), ta có \(\partial L/\partial s=1\), và nhánh trực tiếp đóng góp \(1\) vào gradient theo \(a\). Từ \(s=a^2\), ta có \(ds/da=2a=14\). Tổng gradient nhận tại \(a\) là:

\[
\frac{\partial L}{\partial a}
=\underbrace{\frac{\partial L}{\partial s}\frac{ds}{da}}_{\text{qua nhánh }s}
+\underbrace{1}_{\text{nhánh }a\text{ trực tiếp}}
=1\cdot14+1=\boxed{15}.
\]

Với \(a=m+b\):

\[
\frac{\partial L}{\partial m}=15,\qquad
\frac{\partial L}{\partial b}=15.
\]

Với \(m=xw\), dùng đạo hàm cục bộ \(\partial m/\partial x=w\) và \(\partial m/\partial w=x\):

\[
\boxed{\frac{\partial L}{\partial x}=15w=45},
\qquad
\boxed{\frac{\partial L}{\partial w}=15x=30},
\qquad
\boxed{\frac{\partial L}{\partial b}=15}.
\]

| Nút | Giá trị forward | Gradient nhận được khi backward |
|---|---:|---:|
| \(L=s+a\) | 56 | \(\partial L/\partial L=1\) |
| \(s=a^2\) | 49 | \(\partial L/\partial s=1\) |
| \(a=m+b\) | 7 | \(\partial L/\partial a=15\) |
| \(m=xw\) | 6 | \(\partial L/\partial m=15\) |
| \(x\) | 2 | \(\partial L/\partial x=45\) |
| \(w\) | 3 | \(\partial L/\partial w=30\) |
| \(b\) | 1 | \(\partial L/\partial b=15\) |

Để tự kiểm tra, rút gọn \(L=(xw+b)^2+(xw+b)\), rồi lấy đạo hàm trực tiếp:

\[
\frac{\partial L}{\partial w}
=\left[2(xw+b)+1\right]x
=(2\cdot7+1)\cdot2=30.
\]

Hai cách phải cho cùng kết quả. Đồ thị trở nên đặc biệt hữu ích khi biểu thức có hàng nghìn phép toán, nhiều nhánh và tensor nhiều chiều.

## 4. Từ vô hướng đến tensor: gradient và Jacobian

Một tensor có thể chứa nhiều phần tử. Với hàm mất mát vô hướng \(L\) và vector \(\mathbf{x}\in\mathbb{R}^n\), **gradient** là vector các đạo hàm riêng:

\[
\nabla_{\mathbf{x}}L
=
\begin{bmatrix}
\frac{\partial L}{\partial x_1}\\
\vdots\\
\frac{\partial L}{\partial x_n}
\end{bmatrix}
\in\mathbb{R}^n.
\]

Trong PyTorch, đối với tensor đầu vào cần gradient, tensor gradient trả về có cùng kích thước với đầu vào.

Nếu đầu ra là vector \(\mathbf{y}=f(\mathbf{x})\in\mathbb{R}^m\), đạo hàm đầy đủ là **ma trận Jacobian**:

\[
J_f(\mathbf{x})
=
\begin{bmatrix}
\frac{\partial y_1}{\partial x_1} & \cdots & \frac{\partial y_1}{\partial x_n}\\
\vdots & & \vdots\\
\frac{\partial y_m}{\partial x_1} & \cdots & \frac{\partial y_m}{\partial x_n}
\end{bmatrix}
\in\mathbb{R}^{m\times n}.
\]

Khi một phép biến đổi xuất hiện trong chuỗi \(\mathbf{z}=g(f(\mathbf{x}))\), quy tắc dây chuyền ở dạng ma trận là:

\[
J_{g\circ f}(\mathbf{x})
=J_g(f(\mathbf{x}))J_f(\mathbf{x}).
\]

Tuy nhiên, autograd thường **không tạo toàn bộ Jacobian** của mọi phép toán. Thay vào đó, nó tính tích giữa Jacobian với một vector để tiết kiệm bộ nhớ và phép tính.

### 4.1. Vector–Jacobian product và chế độ ngược

Cho \(\mathbf{y}=f(\mathbf{x})\) và một vector \(\mathbf{v}\in\mathbb{R}^m\), chế độ ngược tính:

\[
\boxed{\mathrm{VJP}=J_f(\mathbf{x})^\top\mathbf{v}\in\mathbb{R}^n.}
\]

Nếu đặt \(L=\mathbf{v}^\top f(\mathbf{x})\), thì:

\[
\nabla_{\mathbf{x}}L
=J_f(\mathbf{x})^\top\mathbf{v}.
\]

Với hàm mất mát vô hướng \(L=f(\mathbf{x})\), Jacobian chỉ có một hàng và ta lấy \(\mathbf{v}=1\). Một lần truyền ngược tính gradient theo tất cả các đầu vào hoặc tham số có liên quan, nên chế độ này rất phù hợp với huấn luyện mạng lớn.

### 4.2. Jacobian–vector product và chế độ tiến

Với hướng \(\mathbf{u}\in\mathbb{R}^n\), chế độ tiến tính:

\[
\boxed{\mathrm{JVP}=J_f(\mathbf{x})\mathbf{u}\in\mathbb{R}^m.}
\]

Đây là đạo hàm theo hướng: đầu ra thay đổi như thế nào khi ta xê dịch đầu vào theo \(\mathbf{u}\).

| Tiêu chí | Chế độ tiến (forward-mode AD) | Chế độ ngược (reverse-mode AD) |
|---|---|---|
| Đại lượng chính | \(J\mathbf{u}\) | \(J^\top\mathbf{v}\) |
| Hướng lan truyền đạo hàm | Theo lượt tiến của phép tính | Ngược quan hệ phụ thuộc |
| Đặc biệt hữu ích khi | Cần vài hướng biến thiên ở đầu vào; số chiều đầu vào nhỏ tương đối | Cần gradient của ít đầu ra, nhất là một loss, đối với nhiều tham số |
| Trong deep learning | Đạo hàm theo hướng, một số phương pháp bậc cao | Huấn luyện bằng backpropagation phổ biến |

Chi phí cụ thể phụ thuộc cấu trúc phép toán và cách triển khai. “Tiến” và “ngược” ở đây nói về **cách lan truyền đạo hàm**, không phải hai cách tạo dự đoán khác nhau.

### 4.3. Ví dụ Jacobian và VJP

Xét hàm:

\[
f(x_1,x_2)=
\begin{bmatrix}
x_1^2\\x_1x_2
\end{bmatrix}.
\]

Jacobian là:

\[
J_f(x_1,x_2)=
\begin{bmatrix}
2x_1&0\\x_2&x_1
\end{bmatrix}.
\]

Tại \((x_1,x_2)=(1,2)\) và \(\mathbf{v}=(3,4)\):

\[
J_f=
\begin{bmatrix}2&0\\2&1\end{bmatrix},
\quad
J_f^\top\mathbf{v}
=
\begin{bmatrix}2&2\\0&1\end{bmatrix}
\begin{bmatrix}3\\4\end{bmatrix}
=
\boxed{\begin{bmatrix}14\\4\end{bmatrix}}.
\]

Ví dụ này giải thích vì sao khi gọi backward trên **đầu ra không phải vô hướng**, cần cung cấp gradient từ đầu ra (vector \(\mathbf{v}\)), hoặc tự biến đầu ra thành một vô hướng bằng phép tổng/trung bình phù hợp.

## 5. Các quy tắc đạo hàm cục bộ thường gặp

Công cụ tự động vi phân không “đoán” đạo hàm của cả mạng. Nó áp dụng đạo hàm của những phép toán có quy tắc đã biết, rồi ghép chúng theo đồ thị.

| Phép toán | Forward | Đạo hàm hoặc lan truyền gradient |
|---|---|---|
| Cộng | \(z=x+y\) | \(\partial z/\partial x=1,\ \partial z/\partial y=1\) |
| Nhân từng phần tử | \(z=xy\) | \(\partial z/\partial x=y,\ \partial z/\partial y=x\) |
| Bình phương | \(z=x^2\) | \(dz/dx=2x\) |
| Sigmoid | \(s=\sigma(x)\) | \(ds/dx=s(1-s)\) |
| ReLU | \(z=\max(0,x)\) | Đạo hàm bằng 1 khi \(x>0\), bằng 0 khi \(x<0\); tại \(x=0\) dùng quy ước dưới đạo hàm của thư viện. |
| Tổng | \(z=\sum_i x_i\) | Mỗi \(x_i\) nhận gradient \(1\) từ \(z\) |
| Trung bình | \(z=\frac1n\sum_i x_i\) | Mỗi \(x_i\) nhận gradient \(1/n\) từ \(z\) |

Với phép toán trên tensor, gradient của những nhánh hoặc phần tử được **cộng** vào cùng biến khi cần. Các phép như tích chập, attention, chuẩn hóa hoặc phép nhân ma trận có các quy tắc backward tương ứng, được ghép theo đúng nguyên lý đó.

### 5.1. Ví dụ nhân ma trận trong một lớp tuyến tính

Giả sử một minibatch có \(B\) mẫu, mỗi mẫu gồm \(D\) chiều đầu vào. Lớp tuyến tính tạo \(H\) chiều đầu ra:

\[
X\in\mathbb{R}^{B\times D},\qquad
W\in\mathbb{R}^{H\times D},\qquad
\mathbf{b}\in\mathbb{R}^{H},
\]

\[
Y=XW^\top+\mathbf{1}_B\mathbf{b}^\top
\in\mathbb{R}^{B\times H}.
\]

Gọi \(G=\frac{\partial L}{\partial Y}\in\mathbb{R}^{B\times H}\), tức ma trận gradient nhận từ những lớp phía sau. Khi đó:

\[
\boxed{
\frac{\partial L}{\partial X}=GW
\in\mathbb{R}^{B\times D},\qquad
\frac{\partial L}{\partial W}=G^\top X
\in\mathbb{R}^{H\times D},\qquad
\frac{\partial L}{\partial\mathbf{b}}
=\sum_{i=1}^{B}G_{i,:}
\in\mathbb{R}^{H}.
}
\]

Đặc biệt, bias \(\mathbf{b}\) được **broadcast** qua \(B\) mẫu ở forward, nên backward phải **cộng** gradient qua chiều batch. Đây là ví dụ cụ thể về quy tắc cộng đóng góp trên đồ thị.

Nếu shape không khớp, phép tính forward đã sai hoặc công thức backward đang dùng nhầm quy ước hàng/cột. Luôn ghi kích thước các tensor trong phép suy luận.

### 5.2. Broadcasting và reduction

Cho \(X\in\mathbb{R}^{B\times D}\) và \(\mathbf{b}\in\mathbb{R}^D\). Với \(Y=X+\mathbf{b}\), phần tử bias \(b_j\) được dùng cho mọi \(i\). Vì vậy:

\[
\frac{\partial L}{\partial b_j}
=\sum_{i=1}^{B}\frac{\partial L}{\partial Y_{ij}}.
\]

Cách nhìn đồ thị: một phần tử được “chia sẻ” qua nhiều vị trí sẽ nhận **tổng gradient** từ các vị trí đó. Nếu trong backward nhận được tensor có nhiều chiều hơn đầu vào đã broadcast, phép quy về kích thước đầu vào thường bao gồm tổng theo các chiều đã broadcast.

## 6. AD khác gì với đạo hàm số và biến đổi ký hiệu?

Có ba cách tiếp cận phổ biến:

| Cách | Ý tưởng | Ưu điểm | Giới hạn |
|---|---|---|---|
| **Đạo hàm ký hiệu** | Biến đổi biểu thức để suy ra công thức giải tích | Có thể cho biểu thức đạo hàm tổng quát | Biểu thức dễ phình to; khó bám sát nhánh thực thi và mô hình lớn |
| **Sai phân hữu hạn** | Xấp xỉ từ các giá trị hàm gần nhau | Đơn giản, hữu ích để kiểm tra | Sai số làm tròn và sai số xấp xỉ; tốn nhiều lượt chạy khi nhiều biến |
| **Tự động vi phân** | Áp dụng quy tắc dây chuyền cho các phép toán trong chương trình | Tính đạo hàm theo quy tắc vi phân cục bộ ở độ chính xác số học của các phép toán | Phụ thuộc khả năng hỗ trợ gradient của phép toán và có chi phí lưu/tái tính dữ liệu |

Sai phân hữu hạn trung tâm với hàm vô hướng \(L\), chiều thứ \(i\) của \(\mathbf{x}\) và bước \(h>0\) là:

\[
\frac{\partial L}{\partial x_i}
\approx
\frac{L(\mathbf{x}+h\mathbf{e}_i)-L(\mathbf{x}-h\mathbf{e}_i)}{2h}.
\]

Giá trị \(h\) quá lớn dẫn đến sai số xấp xỉ, quá nhỏ có thể gây sai số làm tròn hoặc triệt tiêu số. Dùng sai phân hữu hạn để **kiểm tra** gradient của một mô hình nhỏ là hợp lý; dùng nó thay backpropagation để huấn luyện hàng triệu tham số thường không khả thi.

AD tính đạo hàm của **hàm được chương trình thực sự biểu diễn** và các nhánh đã thực thi. Nếu mã chứa thao tác không khả vi, so sánh rời rạc hoặc chủ động ngắt đồ thị, không thể mặc định gradient vẫn đi qua như một hàm trơn thông thường.

## 7. PyTorch ghi nhận đồ thị autograd như thế nào?

PyTorch thường xây dựng đồ thị cho **những phép toán đang được thực thi** trên tensor có bật theo dõi đạo hàm, thay vì yêu cầu khai báo sẵn một đồ thị tĩnh. Khi có điều kiện hoặc vòng lặp Python, các phép toán ở nhánh đã chạy được ghi nhận cho lượt đó.

Các khái niệm cần phân biệt:

| Thành phần | Ý nghĩa |
|---|---|
| **Tensor** | Mảng số nhiều chiều, kèm thông tin dtype, device, shape và tùy chọn theo dõi đạo hàm. |
| **requires_grad=True** | Yêu cầu theo dõi các phép toán thích hợp để có thể lấy gradient theo tensor này. Chỉ các tensor thuộc kiểu số thực hoặc số phức mới hỗ trợ cờ này. |
| **Leaf tensor** | Tensor đầu mút của đồ thị autograd, thường là tensor người dùng khởi tạo trực tiếp với requires_grad=True hoặc tham số mô hình. |
| **grad_fn** | Thông tin hàm backward sinh ra tensor qua một phép toán được theo dõi; thường có trên tensor trung gian không phải leaf. |
| **.grad** | Nơi tích lũy gradient sau backward, mặc định dành cho leaf tensor có requires_grad=True. |
| **.backward()** | Khởi chạy lan truyền ngược, thường từ loss vô hướng. |
| **torch.autograd.grad(...)** | Tính và **trả về** gradient được chỉ định, không tự cộng vào thuộc tính .grad của các tensor đầu vào. |

Các thuộc tính trên nói về **một đồ thị thực thi**. Không nên đồng nhất sự tồn tại của thuộc tính grad_fn với việc toàn bộ chương trình đều được theo dõi.

### 7.1. Mã minh họa chính xác ví dụ tính tay

~~~python
import torch

x = torch.tensor(2.0, requires_grad=True)
w = torch.tensor(3.0, requires_grad=True)
b = torch.tensor(1.0, requires_grad=True)

m = x * w
a = m + b
s = a.square()
loss = s + a

print(loss.item())        # 56.0
print(x.is_leaf)          # True
print(a.is_leaf)          # False
print(a.grad_fn is None)  # False

# Mặc định gradient của tensor trung gian không được lưu vào .grad.
a.retain_grad()
loss.backward()

print(x.grad.item())      # 45.0
print(w.grad.item())      # 30.0
print(b.grad.item())      # 15.0
print(a.grad.item())      # 15.0
~~~

**Diễn giải:** x, w, b là leaf tensor cần gradient. m, a, s và loss được tạo từ phép toán nên chứa thông tin kết nối tới đồ thị. Lệnh retain_grad() yêu cầu lưu gradient cho tensor trung gian a; nếu không có lệnh này, thuộc tính a.grad thông thường sẽ không được điền sau backward.

Lệnh .item() biến tensor vô hướng thành một giá trị Python để in kết quả. Giá trị Python trả về không còn mang đồ thị autograd; không được đưa giá trị đã tách này quay lại phép tính loss nếu cần tiếp tục lấy đạo hàm qua nó.

### 7.2. Tách biệt gradient cần tính và gradient đã lưu

Có thể lấy gradient mà không điền vào thuộc tính .grad của leaf tensor:

~~~python
import torch

x = torch.tensor(2.0, requires_grad=True)
w = torch.tensor(3.0, requires_grad=True)
b = torch.tensor(1.0, requires_grad=True)

a = x * w + b
loss = a.square() + a

gx, gw, gb = torch.autograd.grad(loss, (x, w, b))

print(gx.item(), gw.item(), gb.item())  # 45.0 30.0 15.0
print(x.grad)                           # None
~~~

Cách này phù hợp khi chỉ muốn truy vấn gradient hoặc xây dựng thuật toán lấy đạo hàm riêng, trong khi backward() thường dùng trong vòng lặp huấn luyện với optimizer.

## 8. Khi đầu ra không phải vô hướng

Trong PyTorch, gọi .backward() không truyền đối số trên một tensor có nhiều phần tử sẽ không chỉ ra được tổ hợp tuyến tính của các đầu ra cần đạo hàm. Hãy đưa tensor về một vô hướng nếu cần gradient của tổng/trung bình, hoặc truyền **gradient khởi tạo** tương ứng với vector \(\mathbf{v}\) trong VJP.

~~~python
import torch

x = torch.tensor([1.0, 2.0], requires_grad=True)
y = x.square()  # [1.0, 4.0]

# Tính J^T v, với v = [1, 3].
v = torch.tensor([1.0, 3.0])
grad_x = torch.autograd.grad(
    outputs=y,
    inputs=x,
    grad_outputs=v,
)[0]

print(grad_x)  # tensor([2., 12.])
print(x.grad)  # None
~~~

Vì Jacobian của \(y=(x_1^2,x_2^2)\) là \(\operatorname{diag}(2x_1,2x_2)\), nhân với \((1,3)\) tại \(x=(1,2)\) cho \((2,12)\).

Nếu thay bằng **y.sum().backward()** trên một đồ thị mới, ta tương đương chọn \(\mathbf{v}=(1,1)\), gradient sẽ là \((2,4)\). Với **y.mean()**, gradient sẽ là \((1,2)\) vì có thêm hệ số \(1/2\).

## 9. Vòng lặp huấn luyện: forward, backward, cập nhật

Tự động vi phân tính gradient, còn **optimizer** dùng gradient đó để cập nhật tham số. Một vòng lặp cơ bản của mạng tuyến tính:

~~~python
import torch
from torch import nn
from torch.nn import functional as F

torch.manual_seed(7)

# Hai mẫu, mỗi mẫu có ba đặc trưng; mục tiêu là một giá trị.
features = torch.tensor([
    [1.0, 0.0,  2.0],
    [0.0, 1.0, -1.0],
])
targets = torch.tensor([[1.0], [0.0]])

model = nn.Linear(in_features=3, out_features=1)
optimizer = torch.optim.SGD(model.parameters(), lr=0.05)

for epoch in range(3):
    optimizer.zero_grad(set_to_none=True)

    predictions = model(features)         # Forward: shape [2, 1]
    loss = F.mse_loss(predictions, targets)

    loss.backward()                      # Backward: tính gradient
    optimizer.step()                     # Cập nhật tham số

    print(epoch, loss.detach().item())   # Giá trị dùng để theo dõi
~~~

Dòng lệnh cần nhớ là:

1. **Xóa gradient cũ** trước khi tính gradient của lần cập nhật mới.
2. **Forward** tạo đầu ra dự đoán và loss.
3. **Backward** tích lũy gradient theo các tham số.
4. **Optimizer step** cập nhật tham số theo thuật toán đã chọn.

### 9.1. Vì sao cần xóa gradient?

PyTorch **tích lũy** các gradient vào thuộc tính .grad, thay vì tự đặt lại về 0 sau mỗi backward. Ví dụ:

~~~python
import torch

w = torch.tensor(2.0, requires_grad=True)

(w.square()).backward()
print(w.grad.item())         # 4.0

(w.square()).backward()
print(w.grad.item())         # 8.0: cộng dồn 4.0 + 4.0

w.grad = None
(w.square()).backward()
print(w.grad.item())         # 4.0: gradient mới
~~~

Tích lũy là hành vi có chủ đích và được sử dụng khi muốn gộp gradient của nhiều microbatch trước một lần optimizer.step(). Nếu chỉ cần gradient của minibatch hiện tại, hãy dùng optimizer.zero_grad(...) hoặc cơ chế đặt gradient về 0 tương đương.

Khi tích lũy qua \(K\) microbatch để mô phỏng trung bình trên toàn batch, cần để ý hệ số chuẩn hóa loss; nếu mỗi microbatch có cùng số mẫu, cách thường gặp là chia mỗi loss cho \(K\) trước khi backward. Với kích thước microbatch khác nhau, phải cân theo số mẫu hoặc số phần tử được tính loss để khớp mục tiêu trung bình mong muốn.

### 9.2. Gradient bằng 0, bằng None và không được lưu

Ba trường hợp khác nhau:

- **Gradient bằng 0:** có đường tính toán và kết quả đạo hàm tại giá trị hiện tại bằng 0 (chẳng hạn ReLU ở vùng âm).
- **Gradient là None:** thuộc tính .grad chưa được điền; có thể chưa backward, đã zero_grad(set_to_none=True), là non-leaf không retain_grad, hoặc tensor không tham gia đường tới loss.
- **Không theo dõi gradient:** tensor hoặc phép toán nằm ngoài vùng cần autograd, ví dụ dưới no_grad hoặc sau khi detach.

Khi chẩn đoán, trước hết hãy kiểm tra **requires_grad**, **is_leaf**, **grad_fn**, đường phụ thuộc đến loss và thời điểm gọi backward.

## 10. Kiểm soát và ngắt đồ thị

### 10.1. Dùng no_grad khi suy luận hoặc cập nhật thủ công

Khi đánh giá mô hình mà không cần đạo hàm, có thể tắt ghi nhận đồ thị để tiết kiệm tài nguyên:

~~~python
import torch

x = torch.tensor(2.0, requires_grad=True)

with torch.no_grad():
    prediction = x.square() + 1

print(prediction.item())         # 5.0
print(prediction.requires_grad)  # False
~~~

Các phép tính trong ngữ cảnh no_grad không được ghi vào đồ thị reverse-mode autograd như khi huấn luyện. Lưu ý **model.eval()** có vai trò khác: chuyển một số lớp như Dropout và BatchNorm sang hành vi đánh giá. Bản thân **model.eval() không tắt theo dõi gradient**; thường dùng cả hai khi suy luận.

### 10.2. Dùng detach để tách một nhánh

~~~python
import torch

x = torch.tensor(2.0, requires_grad=True)

a = x.square()         # Có quan hệ autograd tới x
b = a.detach()         # Ngắt quan hệ autograd của nhánh b
loss = a + 3 * b

loss.backward()
print(x.grad.item())    # 4.0, chỉ nhánh a đóng góp
~~~

Về giá trị số, \(loss=4+3\cdot4=16\). Nếu cả hai nhánh đều được vi phân thì đạo hàm theo \(x\) là \(2x+6x=16\) tại \(x=2\). Vì b đã detach, autograd chỉ theo nhánh \(a\), cho \(2x=4\).

**Chú ý:** detach() thường chia sẻ vùng lưu trữ dữ liệu với tensor gốc. Không nên chỉnh sửa in-place dữ liệu của một tensor đã detach nếu nó còn được dùng cho backward hoặc những phép tính khác; cách này có thể làm sai giả định hoặc gây lỗi kiểm tra phiên bản tensor.

### 10.3. Phép toán in-place và thay đổi giá trị đã lưu

Một số phép tính backward cần giá trị của tensor từ lượt forward. Nếu ghi đè in-place trước backward, PyTorch có thể báo lỗi vì dữ liệu cần cho đạo hàm đã bị thay đổi.

~~~python
# Cách rõ ràng và dễ kiểm tra:
new_hidden = torch.relu(hidden)

# Không tùy tiện thay hidden khi đồ thị còn cần giá trị cũ:
# hidden.relu_()
~~~

In-place không phải lúc nào cũng bị cấm, nhưng cần hiểu tensor nào đã được lưu cho backward. Đối với code học thuật và lúc gỡ lỗi, ưu tiên phép toán không in-place để giảm sự phụ thuộc vào chi tiết nội bộ.

## 11. Một đồ thị có thể được backward bao nhiêu lần?

Theo mặc định, sau khi backward trên một đồ thị, PyTorch có thể giải phóng các giá trị trung gian đã lưu cho lượt backward đó. Vì vậy, thực hiện backward lần thứ hai trên **cùng đồ thị** có thể gây lỗi.

Khi cần tính một gradient mới sau khi cập nhật tham số hoặc xử lý minibatch khác, thông thường hãy **chạy forward mới** để tạo đồ thị mới. Nếu thực sự phải backward nhiều lần trên cùng đồ thị, tham số retain_graph=True giữ lại thông tin cần thiết nhưng tăng sử dụng bộ nhớ; không nên bật nó thường trực để che giấu cấu trúc vòng lặp chưa đúng.

Một ví dụ về đạo hàm cấp hai (đạo hàm của gradient) dùng create_graph=True:

~~~python
import torch

x = torch.tensor(2.0, requires_grad=True)
y = x.pow(3)                              # y = x^3

first = torch.autograd.grad(
    y, x, create_graph=True
)[0]
second = torch.autograd.grad(first, x)[0]

print(first.item())    # 12.0 = 3 * 2^2
print(second.item())   # 12.0 = 6 * 2
~~~

Ở đây create_graph=True yêu cầu xây dựng đồ thị cho phép tính gradient bậc nhất để tiếp tục vi phân. Khi bài toán không cần gradient bậc cao, không nên bật tùy chọn này vì tốn thêm bộ nhớ và phép tính.

## 12. Ứng dụng vào các kiến trúc học sâu

Các nguyên lý đồ thị và autograd là chung cho nhiều kiến trúc, nhưng đồ thị thực thi có thể khác nhau đáng kể.

| Kiến trúc / dữ liệu | Ví dụ phép toán trong đồ thị | Ý nghĩa khi backward |
|---|---|---|
| **CNN – ảnh** | Tích chập, cộng bias, hàm kích hoạt, pooling, hàm mất mát | Gradient truyền qua từng lớp, cộng đóng góp khi feature map đi vào nhiều nhánh. |
| **Mạng âm thanh** | Biểu diễn phổ hoặc bộ mã hóa, phép biến đổi theo thời gian/tần số | Có thể tính gradient qua những phép biến đổi có hỗ trợ đạo hàm, nhưng bước tiền xử lý rời rạc có thể chặn hoặc thay đổi đường gradient. |
| **Transformer – văn bản** | Phép chiếu tuyến tính, tích \(QK^\top\), softmax, tổng có trọng số | Backward theo các phép toán ma trận và attention; các nhánh residual đóng góp gradient cộng dồn. |
| **RNN – chuỗi thời gian** | Cập nhật trạng thái lặp qua các bước thời gian | Backpropagation through time (BPTT) lan truyền qua đồ thị đã trải theo thời gian; chuỗi dài có thể gây vấn đề gradient tiêu biến/bùng nổ và bộ nhớ. |
| **GNN – đồ thị dữ liệu** | Truyền thông điệp, tổng hợp láng giềng, biến đổi đặc trưng nút | Gradient đi qua các phép biến đổi/tổng hợp hỗ trợ đạo hàm; một tham số dùng ở nhiều nút nhận tổng đóng góp. |

Không phải thao tác nào trên dữ liệu cũng khả vi. Ví dụ, chọn nhãn bằng argmax hoặc lấy chỉ số láng giềng rời rạc không tự tạo đường gradient trơn qua quyết định chỉ số. Việc lấy gradient của mô hình còn tùy các phép toán **trước và sau** quyết định rời rạc.

Một số kỹ thuật như *surrogate gradient* hoặc tái tham số hóa được dùng trong các bài toán riêng, nhưng phải xác định rõ phép đạo hàm nào đang được tính thay vì mặc định autograd cung cấp gradient cho mọi thao tác.

### 12.1. Vanishing gradient và exploding gradient

Khi một đường đi chứa nhiều phép nhân đạo hàm cục bộ, độ lớn gradient có thể nhỏ dần hoặc tăng rất nhanh. Trong một biểu thức đơn giản \(h_t=a h_{t-1}\), đạo hàm qua \(T\) bước là:

\[
\frac{\partial h_T}{\partial h_0}=a^T.
\]

Nếu \(|a|<1\), độ lớn tiến về 0 khi \(T\) lớn; nếu \(|a|>1\), độ lớn tăng rất nhanh. Mạng thực tế có ma trận và phi tuyến nên hiện tượng phức tạp hơn, nhưng cơ chế nhân qua nhiều bước vẫn là trực giác quan trọng.

Những biện pháp thường được xem xét tùy mô hình gồm khởi tạo phù hợp, residual connection, chuẩn hóa, cơ chế gating, lựa chọn hàm kích hoạt và **gradient clipping**. Đây là các công cụ cần đánh giá thực nghiệm, không phải phương pháp bảo đảm mọi mô hình sẽ ổn định.

### 12.2. Bộ nhớ khi giữ đồ thị

Reverse-mode AD cần một số dữ liệu từ forward. Với mô hình lớn, activations trung gian có thể chiếm đáng kể bộ nhớ. Một kỹ thuật là **activation checkpointing**: chỉ giữ một phần kết quả trung gian và tính lại một số phép toán forward trong backward. Đổi lại, chi phí tính toán tăng.

Khi báo cáo hiệu năng huấn luyện, ngoài loss và độ chính xác nên kiểm tra cả bộ nhớ đỉnh, thời gian mỗi bước, kích thước batch và các lựa chọn giữ/tái tạo activation.

## 13. Kiểm tra gradient và gỡ lỗi

### 13.1. Tự đối chiếu bằng công thức

Với \(\mathbf{x}\in\mathbb{R}^n\) và \(\mathbf{t}\) cố định, đặt:

\[
L(\mathbf{x})=\frac12\|\mathbf{x}-\mathbf{t}\|_2^2.
\]

Khai triển hoặc dùng quy tắc dây chuyền:

\[
\boxed{\nabla_{\mathbf{x}}L=\mathbf{x}-\mathbf{t}.}
\]

~~~python
import torch

x = torch.tensor([3.0, -1.0], requires_grad=True)
target = torch.tensor([1.0, 2.0])

loss = 0.5 * (x - target).square().sum()
loss.backward()

print(loss.item())  # 6.5
print(x.grad)       # tensor([ 2., -3.])
~~~

Kiểm tra tay: \(\mathbf{x}-\mathbf{t}=(2,-3)\), bình phương chuẩn là \(4+9=13\), nên loss bằng \(6.5\). Kết quả autograd trùng với công thức.

### 13.2. Những lỗi cần tìm trước

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| Tham số có .grad là None | Không tham gia đường đến loss, không bật gradient, hoặc chưa backward | Kiểm tra requires_grad, các phép toán trung gian và thời điểm gọi backward. |
| Gradient của tensor trung gian là None | Tensor không phải leaf nên không giữ .grad mặc định | Dùng retain_grad() trước backward nếu cần xem gradient trung gian. |
| Thấy gradient tăng qua từng batch | Quên xóa gradient hoặc chủ động tích lũy | Xem vị trí zero_grad() và thiết kế gradient accumulation. |
| Lỗi backward lần hai trên cùng đồ thị | Dữ liệu cho backward trước đã được giải phóng | Chạy forward mới; chỉ dùng retain_graph khi có lý do cụ thể. |
| Lỗi do in-place | Tensor đã lưu cho backward bị sửa | Ưu tiên phép toán không in-place; kiểm tra các lệnh có hậu tố dấu gạch dưới. |
| Gradient không đi qua nhánh xử lý | Đã dùng detach, no_grad, chuyển giá trị ra ngoài graph hoặc phép toán không khả vi | Kiểm tra từng phép biến đổi và kiểu đầu ra. |
| Giá trị gradient thành NaN/Inf | Phép toán không ổn định số, chia cho 0, overflow hoặc loss không phù hợp | Kiểm tra giá trị trung gian, thang đo dữ liệu, learning rate và từng phép tính. |
| Gradient có shape bất ngờ | Broadcast, giảm chiều hoặc thứ tự chiều bị hiểu sai | Ghi shape input/output và các chiều đã được cộng khi backward. |

PyTorch hỗ trợ kiểm tra hữu hạn để phát hiện gradient lỗi:

~~~python
import torch

# Sau loss.backward() và trước optimizer.step():
for name, parameter in model.named_parameters():
    if parameter.grad is not None:
        if not torch.isfinite(parameter.grad).all():
            raise RuntimeError(f"Non-finite gradient at {name}")
~~~

Đoạn mã trên giả định đã tồn tại biến model từ một mô hình PyTorch. Trong quá trình tìm lỗi khó, cơ chế phát hiện bất thường của autograd cũng có thể cung cấp dấu vết phép toán tạo gradient không hữu hạn; sử dụng trong lúc gỡ lỗi vì có chi phí thực thi.

## 14. Bài tập thực hành

Hãy giải trước khi mở phần gợi ý đáp án. Có thể kiểm chứng bằng một chương trình PyTorch ngắn, nhưng nên tính tay để hiểu cấu trúc đồ thị.

**Bài 1 — Vẽ đồ thị và tính gradient.** Xét \(z=ax+b\), \(L=z^2\), với \(x=2,a=3,b=-1\). Vẽ các nút cho phép nhân, cộng, bình phương; tính \(z,L,\partial L/\partial x,\partial L/\partial a,\partial L/\partial b\).

**Bài 2 — Một biến đi vào hai nhánh.** Cho \(u=x^2\), \(v=3x\), \(L=u+v\). Tính \(L\) và \(dL/dx\) tại \(x=4\). Giải thích vì sao phải cộng hai đóng góp.

**Bài 3 — Gradient của phép tuyến tính.** Với \(X\in\mathbb{R}^{2\times3}\), \(W\in\mathbb{R}^{4\times3}\), \(\mathbf{b}\in\mathbb{R}^{4}\), \(Y=XW^\top+\mathbf{b}\), hãy ghi shape của \(Y\), \(G=\partial L/\partial Y\), \(\partial L/\partial X\), \(\partial L/\partial W\), \(\partial L/\partial\mathbf{b}\). Vì sao gradient của bias cần phép tổng theo chiều batch?

**Bài 4 — Gradient khởi tạo trên vector.** Xét \(f(x_1,x_2)=(x_1^2,x_1x_2)\) tại \((1,2)\). Nếu \(\mathbf{v}=(3,4)\), hãy tự tính \(J_f^\top\mathbf{v}\). Đoạn mã dưới đây sẽ trả về gradient nào?

~~~python
import torch

x = torch.tensor([1.0, 2.0], requires_grad=True)
y = torch.stack((x[0].square(), x[0] * x[1]))
v = torch.tensor([3.0, 4.0])
y.backward(v)
print(x.grad)
~~~

**Bài 5 — Kiểm soát đồ thị.** Nếu tensor trung gian \(h\) cần dùng để tính loss nhưng h.grad vẫn None, có nhất thiết là autograd không hoạt động? Muốn xem gradient tại \(h\), phải làm gì trước backward? Khi nào nên dùng detach và no_grad?

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(z=3\cdot2-1=5\), \(L=25\). Vì \(\partial L/\partial z=2z=10\), ta có \(\partial L/\partial x=10a=30\), \(\partial L/\partial a=10x=20\), \(\partial L/\partial b=10\).
2. \(u=16,v=12,L=28\), \(dL/dx=2x+3=11\). Hai nhánh \(x\to u\to L\) và \(x\to v\to L\) đều phụ thuộc vào \(x\), nên gradient cộng lại.
3. \(Y,G\in\mathbb{R}^{2\times4}\); \(\partial L/\partial X\in\mathbb{R}^{2\times3}\); \(\partial L/\partial W\in\mathbb{R}^{4\times3}\); \(\partial L/\partial\mathbf{b}\in\mathbb{R}^{4}\). Mỗi phần tử bias dùng chung cho hai mẫu, nên gradient từ cả hai mẫu phải cộng.
4. \(J_f=\left[\begin{smallmatrix}2&0\\2&1\end{smallmatrix}\right]\), \(J_f^\top(3,4)^\top=(14,4)^\top\); đoạn mã in ra tensor có hai phần tử 14 và 4.
5. Không nhất thiết; tensor không phải leaf thường không giữ .grad mặc định. Gọi h.retain_grad() **trước** backward nếu h yêu cầu gradient. Dùng detach khi chủ động ngắt gradient trên một nhánh; dùng no_grad khi thực thi những phép tính không cần theo dõi gradient, thường trong suy luận.

</details>

## Ghi nhớ

- **Đồ thị tính toán** tổ chức phép biến đổi theo quan hệ phụ thuộc; forward tính giá trị, backward tính đạo hàm theo chiều ngược.
- **Quy tắc dây chuyền** kết hợp các đạo hàm cục bộ; một giá trị có nhiều nhánh sử dụng sẽ nhận **tổng gradient** từ các nhánh.
- **Reverse-mode AD** tính các vector–Jacobian product; với loss vô hướng, nó cho gradient theo nhiều tham số trong một lượt truyền ngược.
- **PyTorch autograd** ghi nhận các phép toán khả vi đã chạy; cần phân biệt tensor leaf, tensor trung gian, .grad và kết quả của torch.autograd.grad.
- **Gradient được tích lũy**, do đó phải kiểm soát zero_grad, backward và optimizer.step trong vòng lặp huấn luyện.
- **detach, no_grad, broadcasting, in-place, non-scalar backward** và việc giải phóng đồ thị là những điểm dễ sai khi triển khai mạng nơ-ron thực tế.
