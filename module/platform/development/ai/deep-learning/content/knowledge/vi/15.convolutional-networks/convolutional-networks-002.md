# Phân biệt convolution toán học với phép toán thường dùng trong framework

Trong xử lý tín hiệu, **convolution (phép chập)** có định nghĩa toán học bao gồm việc đảo kernel theo các trục không gian trước khi trượt qua tín hiệu. Tuy nhiên, các lớp mang tên Conv1d, Conv2d hoặc Conv3D trong framework deep learning phổ biến thường thực hiện **cross-correlation (tương quan chéo)**: trượt kernel qua input mà không đảo kernel.

Sự khác biệt này dễ bị bỏ qua vì các lớp vẫn được gọi là convolution. Với kernel được học bằng gradient descent, quy ước không đảo kernel vẫn tạo ra một lớp mô hình rất hữu ích và thường tương đương về khả năng biểu diễn với cách tham số hóa kernel đã đảo. Nhưng khi tính tay, tái tạo một bộ lọc cố định, chuyển trọng số giữa thư viện hoặc kiểm tra kết quả số học, việc phân biệt hai phép toán là bắt buộc.

Bài học thuộc chương **Mạng tích chập** trong module **AI_DEEP_LEARNING**. Nội dung liên hệ với thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời giúp so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua thực nghiệm.

> **Ý chính:** Convolution toán học đảo kernel; các lớp Conv trong PyTorch, TensorFlow và Keras thường dùng cross-correlation, tức không đảo kernel không gian. Khi kernel được học tự do, framework vẫn có thể học bộ lọc phù hợp; khác biệt quy ước quan trọng nhất khi diễn giải kernel, khởi tạo bằng bộ lọc cố định và chuyển đổi trọng số.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết định nghĩa convolution và cross-correlation trong miền rời rạc, giải thích vị trí đảo kernel.
2. Tính tay output của hai phép toán trên cùng input và kernel.
3. Nhận biết rằng Conv1d, Conv2d và Conv3d trong framework deep learning phổ biến thường thực hiện cross-correlation.
4. Viết công thức phép tính cho tensor nhiều channel, nhiều output channel và bias.
5. Tính kích thước output theo kernel, stride, padding và dilation.
6. Phân biệt padding valid, same, zero padding, reflection và circular padding.
7. Đọc đúng shape trọng số của PyTorch và Keras, tránh nhầm thứ tự channel.
8. Hiểu gradient theo kernel và input, cũng như vai trò của autograd.
9. Giải thích quan hệ giữa convolution, cross-correlation, grouped convolution, depthwise convolution và transposed convolution.
10. Thiết kế kiểm thử nhỏ để xác minh framework đang thực hiện phép toán nào.

## 2. Convolution trong toán học

### 2.1. Convolution liên tục

Với hai tín hiệu một chiều \(f(t)\) và \(g(t)\), convolution được định nghĩa:

\[
(f*g)(t)=\int_{-\infty}^{+\infty} f(\tau)g(t-\tau)\,d\tau.
\]

Ta có thể hiểu \(g\) được **đảo theo thời gian** qua biểu thức \(g(t-\tau)\), rồi dịch theo \(t\) và tính tích phân có trọng số với \(f\).

Trong hai chiều:

\[
(f*g)(x,y)=
\int_{-\infty}^{+\infty}
\int_{-\infty}^{+\infty}
f(u,v)g(x-u,y-v)\,du\,dv.
\]

Tại mỗi vị trí đầu ra, kernel được đảo theo cả hai trục không gian rồi mới trượt trên ảnh.

### 2.2. Convolution rời rạc một chiều

Với hai dãy \(x[n]\) và \(h[n]\), convolution rời rạc:

\[
\boxed{
y[n]=(x*h)[n]
=\sum_{k=-\infty}^{+\infty}x[k]h[n-k]
}
\]

Trong bài toán hữu hạn, ta thường giả định tín hiệu ngoài miền quan sát bằng 0 hoặc quy định một kiểu mở rộng biên khác. Với kernel hữu hạn có chỉ số \(k=0,\ldots,K-1\), một cách viết tương đương là:

\[
y[n]=\sum_{k=0}^{K-1}x[n-k]h[k].
\]

Ở đây input được lấy theo thứ tự ngược tương đối với chỉ số kernel. Đó là thao tác **kernel flip** trong biểu diễn trượt thông dụng.

### 2.3. Cross-correlation rời rạc

Một quy ước cross-correlation một chiều thường dùng:

\[
\boxed{
r[n]=\sum_{k=0}^{K-1}x[n+k]w[k]
}
\]

Ở mỗi vị trí \(n\), lấy một cửa sổ input theo chiều tiến và nhân trực tiếp với các hệ số kernel \(w[0],\ldots,w[K-1]\). **Không đảo thứ tự kernel**.

Trong xử lý tín hiệu, cross-correlation có thể được định nghĩa với quy ước chỉ số hoặc liên hợp phức khác nhau tùy tài liệu. Trong bài này, ta dùng dạng thực, không liên hợp phức, phù hợp với cách diễn giải cửa sổ trượt của các phép tính Conv trong framework.

### 2.4. Hai phép toán khác nhau ở đâu?

- Convolution: đảo kernel rồi mới tính tích với cửa sổ input.
- Cross-correlation: giữ nguyên thứ tự kernel khi nhân với cửa sổ input.

Với kernel đối xứng, hai kết quả có thể giống nhau. Với kernel bất đối xứng, kết quả nói chung khác.

## 3. Ví dụ tính tay: cùng input nhưng output khác

Cho tín hiệu:

\[
x=[1,\ 2,\ 3]
\]

và kernel:

\[
w=[4,\ 5].
\]

Xét cửa sổ hợp lệ, stride bằng 1, không padding.

### 3.1. Cross-correlation

Không đảo kernel:

- Vị trí 0: \(1\cdot4+2\cdot5=14\).
- Vị trí 1: \(2\cdot4+3\cdot5=23\).

Do đó:

\[
\boxed{x\star w=[14,\ 23]}
\]

với ký hiệu \(\star\) dùng cho cross-correlation trong ví dụ này.

### 3.2. Convolution

Đảo kernel:

\[
w_{\mathrm{flip}}=[5,\ 4].
\]

Tính:

- Vị trí 0: \(1\cdot5+2\cdot4=13\).
- Vị trí 1: \(2\cdot5+3\cdot4=22\).

Do đó:

\[
\boxed{x*w=[13,\ 22]}
\]

### 3.3. Bảng đối chiếu

| Cửa sổ input | Kernel giữ nguyên [4,5] | Kernel đảo [5,4] |
|---|---:|---:|
| [1,2] | 14 | 13 |
| [2,3] | 23 | 22 |

Ví dụ này cho thấy tên phép toán không chỉ là cách gọi. Nếu dùng một bộ lọc cố định để phát hiện cạnh theo hướng nhất định, đảo kernel có thể đảo chiều đáp ứng. Khi kernel là tham số học được, optimizer có thể học các hệ số theo quy ước mà framework đang sử dụng.

## 4. Framework deep learning gọi là convolution nhưng thường tính cross-correlation

Trong các API phổ biến:

- PyTorch torch.nn.Conv1d, Conv2d và Conv3d dùng cross-correlation theo không gian.
- TensorFlow tf.nn.conv1d, tf.nn.conv2d, tf.nn.conv3d và các lớp tf.keras.layers.Conv1D/2D/3D cũng dùng quy ước không đảo kernel không gian.
- Các phép tính thường được gọi chung là convolution trong tài liệu deep learning, dù định nghĩa toán học chính xác theo quy ước signal processing là cross-correlation.

Lý do thực dụng là kernel trong mạng được **học từ dữ liệu**, nên không cần đảo trước mỗi lần tính. Tên “convolutional neural network” đã trở thành thuật ngữ phổ biến của lĩnh vực.

### 4.1. Điều này có làm mạng kém biểu diễn hơn không?

Với kernel học tự do, một phép cross-correlation có thể mô phỏng convolution bằng cách lưu kernel đã đảo, và ngược lại. Nếu đảo từng kernel theo các trục không gian, tập hàm có thể biểu diễn về cơ bản không đổi trong một lớp tiêu chuẩn với cùng stride/padding và không có ràng buộc đặc biệt trên kernel.

Tuy vậy, **tham số cụ thể không còn cùng ý nghĩa**:

- Kernel được khởi tạo từ một bộ lọc Sobel/blur cố định phải đảo nếu muốn dùng đúng quy ước đối diện.
- Trọng số pretrained giữa hai hệ quy ước cần chuyển đổi.
- Kernel bị ràng buộc đối xứng, causal hoặc có cấu trúc đặc biệt có thể không giữ tương đương nếu không biến đổi cả ràng buộc.
- Gradient descent với cùng initialization và cùng quy ước tham số có thể đi theo quỹ đạo khác.

Vì thế, không nên kết luận “không khác gì trong mọi tình huống”. Cách nói chính xác là: **với kernel học tự do, đảo kernel tạo một phép đổi tham số một-một; nhưng output từ cùng một mảng trọng số nói chung khác nhau.**

## 5. Công thức cross-correlation hai chiều trong Conv2d

Giả sử input một mẫu có \(C_{\mathrm{in}}\) channel:

\[
X\in\mathbb R^{C_{\mathrm{in}}\times H\times W}.
\]

Kernel cho output channel \(o\), input channel \(c\):

\[
K_{o,c}\in\mathbb R^{K_H\times K_W}.
\]

Với stride \((S_H,S_W)\), padding zero \((P_H,P_W)\), dilation \((D_H,D_W)\), output cross-correlation:

\[
\boxed{
Y_{o,i,j}
=b_o+
\sum_{c=0}^{C_{\mathrm{in}}-1}
\sum_{u=0}^{K_H-1}
\sum_{v=0}^{K_W-1}
K_{o,c,u,v}\,
X_{c,\ iS_H-P_H+uD_H,\ jS_W-P_W+vD_W}
}
\]

Nếu chỉ số input nằm ngoài miền hợp lệ, zero padding quy định giá trị tương ứng bằng 0.

Điểm quan trọng: hệ số kernel ở vị trí \((u,v)\) được nhân trực tiếp với input ở offset \((u,v)\). Công thức **không thay \((u,v)\) bằng \((K_H-1-u,K_W-1-v)\)**, do đó không đảo kernel.

Với convolution toán học hai chiều, biểu thức tương ứng sẽ đảo cả hai trục kernel không gian trước khi áp dụng. Việc tổng hợp trên các channel vẫn là phép cộng các đóng góp của từng channel; không đảo thứ tự channel.

### 5.1. Batch và output channels

Với batch input:

\[
X\in\mathbb R^{N\times C_{\mathrm{in}}\times H\times W},
\]

và \(C_{\mathrm{out}}\) kernel output:

\[
W\in\mathbb R^{C_{\mathrm{out}}\times C_{\mathrm{in}}\times K_H\times K_W},
\]

output:

\[
Y\in\mathbb R^{N\times C_{\mathrm{out}}\times H_{\mathrm{out}}\times W_{\mathrm{out}}}.
\]

Mỗi output channel có một bộ kernel kết hợp các input channel. Bias thường là một số cho mỗi output channel và được cộng tại mọi vị trí không gian.

## 6. Ví dụ tính tay Conv2d với nhiều input channel

Xét một input có hai channel, mỗi channel là ma trận \(2\times2\):

\[
X_1=
\begin{bmatrix}
1&2\\
3&4
\end{bmatrix},
\qquad
X_2=
\begin{bmatrix}
5&6\\
7&8
\end{bmatrix}.
\]

Một output channel có hai kernel \(2\times2\):

\[
K_1=
\begin{bmatrix}
1&0\\
0&-1
\end{bmatrix},
\qquad
K_2=
\begin{bmatrix}
0&1\\
1&0
\end{bmatrix}.
\]

Với kernel size 2, valid padding và stride 1, output chỉ có một phần tử:

\[
Y_{0,0,0}
=\sum_{u,v}K_{1,u,v}X_{1,u,v}
+\sum_{u,v}K_{2,u,v}X_{2,u,v}.
\]

Đóng góp channel 1:

\[
1\cdot1+0\cdot2+0\cdot3+(-1)\cdot4=-3.
\]

Đóng góp channel 2:

\[
0\cdot5+1\cdot6+1\cdot7+0\cdot8=13.
\]

Vì vậy:

\[
\boxed{Y_{0,0,0}=-3+13=10}
\]

Nếu bias output channel là \(b=2\), kết quả là \(12\).

Ví dụ này minh họa ba điều:

1. Mỗi output channel kết hợp **tất cả input channel thuộc nhóm kết nối**.
2. Tích từng phần tử được cộng trên cả channel và không gian.
3. Framework không tự đảo kernel trước khi nhân.

## 7. Kích thước output: kernel, stride, padding và dilation

### 7.1. Effective kernel size

Dilation tạo khoảng cách giữa các phần tử kernel. Với kernel dài \(K\) và dilation \(D\), kích thước hiệu dụng:

\[
\boxed{K_{\mathrm{eff}}=D(K-1)+1}.
\]

Ví dụ \(K=3,D=2\) cho:

\[
K_{\mathrm{eff}}=2(3-1)+1=5.
\]

Kernel có 3 hệ số nhưng phủ một vùng input rộng 5 vị trí.

### 7.2. Công thức một chiều

Với input length \(L\), padding mỗi bên \(P\), kernel size \(K\), stride \(S\), dilation \(D\):

\[
\boxed{
L_{\mathrm{out}}
=
\left\lfloor
\frac{L+2P-D(K-1)-1}{S}+1
\right\rfloor
}
\]

Công thức áp dụng cho padding đối xứng số nguyên \(P\) ở hai bên. Nếu padding trái/phải khác nhau, thay \(2P\) bằng tổng padding thực tế.

### 7.3. Công thức hai chiều

Theo từng trục:

\[
H_{\mathrm{out}}
=
\left\lfloor
\frac{H+2P_H-D_H(K_H-1)-1}{S_H}+1
\right\rfloor,
\]

\[
W_{\mathrm{out}}
=
\left\lfloor
\frac{W+2P_W-D_W(K_W-1)-1}{S_W}+1
\right\rfloor.
\]

Phải tính riêng chiều cao và chiều rộng khi kernel, stride, padding hoặc dilation không đối xứng.

### 7.4. Ví dụ số

Input \(H=W=32\), kernel \(K_H=K_W=3\), stride 2, padding 1, dilation 1:

\[
H_{\mathrm{out}}
=\left\lfloor\frac{32+2-2-1}{2}+1\right\rfloor
=\lfloor16{,}5\rfloor=16.
\]

Tương tự \(W_{\mathrm{out}}=16\). Output không gian là \(16\times16\).

Nếu giữ stride 1 và padding 1:

\[
H_{\mathrm{out}}
=\left\lfloor\frac{32+2-2-1}{1}+1\right\rfloor=32.
\]

Đây là cấu hình thường gọi là giữ nguyên kích thước không gian (same trong trường hợp stride 1, kernel lẻ và padding đối xứng).

## 8. Padding: valid, same và các quy tắc biên

### 8.1. Valid

valid nghĩa là không thêm padding. Chỉ các cửa sổ kernel nằm hoàn toàn trong miền input mới được tính.

Với \(L=5,K=3,S=1,D=1,P=0\):

\[
L_{\mathrm{out}}=\lfloor(5-3)/1+1\rfloor=3.
\]

### 8.2. Same

same thường nhằm tạo output có kích thước:

\[
L_{\mathrm{out}}=\left\lceil\frac LS\right\rceil.
\]

Tổng padding cần thiết được xác định từ kích thước mong muốn:

\[
P_{\mathrm{total}}
=
\max\left(
(L_{\mathrm{out}}-1)S+K_{\mathrm{eff}}-L,\ 0
\right).
\]

Padding trái và phải có thể khác nhau khi tổng padding lẻ. Vì vậy, với stride lớn hơn 1, same không nhất thiết tương đương padding đối xứng.

### 8.3. Zero, reflection, replication và circular

| Kiểu biên | Cách mở rộng | Khi có thể dùng |
|---|---|---|
| Zero padding | Thêm giá trị 0 | Mặc định phổ biến trong Conv2d |
| Reflection | Phản chiếu giá trị gần biên | Ảnh, giảm discontinuity do vùng zero |
| Replication | Lặp giá trị ở pixel biên | Một số bài toán ảnh |
| Circular | Quấn phần tử cuối sang đầu | Dữ liệu tuần hoàn hoặc mô phỏng biên tuần hoàn |

Padding không chỉ thay đổi shape; nó còn thay đổi giả định về tín hiệu ngoài miền quan sát. Với ảnh, zero padding có thể tạo biên nhân tạo. Với chuỗi thời gian, circular padding thường không phù hợp nếu đầu và cuối chuỗi không thực sự liên tục.

### 8.4. Khác biệt giữa framework

- PyTorch Conv2d mặc định padding=0, có thể chỉ định số nguyên, tuple hoặc các chế độ string được phiên bản hỗ trợ.
- PyTorch padding="same" trong Conv2d thông dụng hỗ trợ stride 1; kiểm tra giới hạn phiên bản/API khi dùng stride khác.
- TensorFlow/Keras thường cung cấp padding="valid" và padding="same"; với same, cách chia padding được framework xác định theo shape và stride.
- Muốn dùng reflection/replication, có thể padding tường minh rồi gọi convolution với padding 0, hoặc dùng API tương ứng.

Không suy ra hai output giống nhau chỉ từ chữ same: hãy so sánh quy tắc chia padding, stride, dilation và alignment.

## 9. Stride và dilation thay đổi vùng lấy mẫu

### 9.1. Stride

Stride \(S>1\) làm kernel dịch nhiều hơn một phần tử ở mỗi bước. Output giảm kích thước không gian và phép tính thường có ít vị trí hơn.

Ví dụ input length 7, kernel size 3, padding 0:

- \(S=1\): output length \(7-3+1=5\).
- \(S=2\): output length \(\lfloor(7-3)/2+1\rfloor=3\).

Stride không phải phép đảo kernel; nó chỉ thay đổi vị trí cửa sổ được lấy mẫu.

### 9.2. Dilation

Dilation \(D>1\) chèn khoảng trống giữa các vị trí kernel khi áp lên input. Ví dụ kernel ba phần tử \(w=[a,b,c]\), dilation 2 tương tác với các vị trí cách nhau hai bước:

\[
a\,x[n]+b\,x[n+2]+c\,x[n+4].
\]

Dilation mở rộng receptive field mà không tăng số hệ số kernel. Nó thường được dùng trong segmentation, audio và sequence modeling.

### 9.3. Receptive field

Với một lớp đơn, receptive field của một output là vùng input được kernel chạm tới. Trong mạng nhiều lớp, receptive field tăng theo kernel, stride và dilation của từng lớp. Khi phân tích kiến trúc, cần xét **receptive field hiệu dụng**, không chỉ kernel size của một lớp.

## 10. Multi-channel, groups và depthwise convolution

### 10.1. Convolution chuẩn

Với groups=1, mỗi output channel kết nối với toàn bộ input channel. Số tham số kernel:

\[
C_{\mathrm{out}}C_{\mathrm{in}}K_HK_W
\]

và nếu có bias thì cộng thêm \(C_{\mathrm{out}}\).

### 10.2. Grouped convolution

Với số nhóm \(G\), cần:

\[
C_{\mathrm{in}}\bmod G=0,\qquad
C_{\mathrm{out}}\bmod G=0.
\]

Mỗi nhóm output chỉ kết nối với nhóm input tương ứng. Số tham số kernel:

\[
\boxed{
C_{\mathrm{out}}\frac{C_{\mathrm{in}}}{G}K_HK_W
}.
\]

Grouped convolution vẫn dùng cross-correlation không đảo kernel trong các framework phổ biến. Tham số groups thay đổi kết nối channel, không thay đổi quy ước đảo kernel.

### 10.3. Depthwise convolution

Depthwise convolution là trường hợp mỗi nhóm thường chứa một input channel; trong PyTorch thường cấu hình groups=C_in. Nếu dùng multiplier M, mỗi input channel tạo M output channel.

Depthwise convolution giảm số phép kết hợp channel so với convolution chuẩn; thường ghép với pointwise convolution 1×1 để trộn channel, như trong các kiến trúc separable convolution.

### 10.4. Ví dụ số tham số

Với \(C_{\mathrm{in}}=32\), \(C_{\mathrm{out}}=64\), kernel \(3\times3\):

- Standard: \(64\cdot32\cdot9=18.432\) trọng số.
- Groups=8: \(64\cdot4\cdot9=2.304\) trọng số.
- Depthwise multiplier 1 với 32 channel: \(32\cdot1\cdot9=288\) trọng số ở bước depthwise; thường cần pointwise để tạo/trộn 64 channel.

Số tham số không trực tiếp quyết định accuracy; cần đo chất lượng, tốc độ và bộ nhớ trên phần cứng mục tiêu.

## 11. Kernel học được và gradient

Giả sử một output vô hướng từ cửa sổ input:

\[
y=\sum_{k=0}^{K-1}x_k w_k+b.
\]

Với loss \(L\), gradient theo trọng số:

\[
\boxed{
\frac{\partial L}{\partial w_k}
=
\frac{\partial L}{\partial y}x_k
}
\]

và:

\[
\frac{\partial L}{\partial x_k}
=
\frac{\partial L}{\partial y}w_k.
\]

Với nhiều vị trí output, đóng góp gradient theo mỗi hệ số kernel được cộng qua tất cả cửa sổ mà hệ số đó tham gia. Trong Conv2d, gradient theo kernel cộng qua batch, output positions và các input channel được kết nối.

Autograd của framework tự tính các gradient này theo đúng forward convention của layer. Nếu tự viết một phép toán convolution toán học có đảo kernel, backward phải tương ứng với phép forward đã viết; không thể dùng một forward convention và tự giả định backward của convention khác.

### 11.1. Vì sao kernel học được vẫn dùng cross-correlation?

Nếu bài toán chỉ yêu cầu học một bộ lọc không bị ràng buộc, framework có thể học hệ số theo thứ tự cửa sổ trực tiếp. Nếu ta muốn diễn giải kernel theo định nghĩa convolution signal processing, có thể đảo trọng số đã học khi trình bày hoặc khi chuyển sang một hệ thống dùng convolution toán học.

Tuy nhiên, khi kernel có ràng buộc (ví dụ tính đối xứng, tính nhân quả hoặc một bộ lọc vật lý cố định), phải chuyển đổi cả cách áp dụng và ràng buộc. Chỉ đảo mảng weights mà quên padding/alignment có thể vẫn cho output sai.

## 12. PyTorch: kiểm tra Conv1d là cross-correlation

Ví dụ sau dùng một kênh, một kernel, không bias, valid padding, stride 1:

~~~python
import torch
from torch import nn

x = torch.tensor([[[1.0, 2.0, 3.0]]])  # (N=1, C=1, L=3)

layer = nn.Conv1d(
    in_channels=1,
    out_channels=1,
    kernel_size=2,
    stride=1,
    padding=0,
    bias=False,
)

with torch.no_grad():
    layer.weight.copy_(torch.tensor([[[4.0, 5.0]]]))

y = layer(x)
print(y)  # tensor([[[14., 23.]]])
~~~

Kết quả là [14, 23], khớp cross-correlation ở phần 3. Nếu dùng convolution toán học với kernel [4,5], output tương ứng sẽ là [13,22].

### 12.1. Tự đảo kernel để kiểm chứng phép convolution toán học

~~~python
with torch.no_grad():
    layer.weight.copy_(torch.tensor([[[5.0, 4.0]]]))

y_math_convention = layer(x)
print(y_math_convention)  # tensor([[[13., 22.]]])
~~~

Ở đây ta đảo kernel **trước khi** đưa vào Conv1d. Framework vẫn thực hiện cross-correlation, nhưng với weights đã đảo, output khớp phép convolution toán học theo ví dụ.

### 12.2. PyTorch Conv2d và shape trọng số

~~~python
import torch
from torch import nn

conv = nn.Conv2d(
    in_channels=3,
    out_channels=16,
    kernel_size=(3, 5),
    stride=(2, 1),
    padding=(1, 2),
    dilation=(1, 1),
    groups=1,
    bias=True,
)

print(conv.weight.shape)  # (16, 3, 3, 5)
print(conv.bias.shape)    # (16,)
~~~

Shape trọng số PyTorch:

\[
(C_{\mathrm{out}},C_{\mathrm{in}}/G,K_H,K_W).
\]

Input thường có shape (N, C_in, H, W) khi dùng định dạng NCHW. Output có shape (N, C_out, H_out, W_out).

### 12.3. Ví dụ grouped convolution

~~~python
conv_grouped = nn.Conv2d(
    in_channels=32,
    out_channels=64,
    kernel_size=3,
    padding=1,
    groups=8,
)
print(conv_grouped.weight.shape)  # (64, 4, 3, 3)
~~~

Mỗi output channel chỉ có kernel cho \(32/8=4\) input channel thuộc nhóm tương ứng.

## 13. TensorFlow/Keras: Conv2D cũng dùng cross-correlation

Với Keras, ảnh thường ở dạng NHWC:

\[
X\in\mathbb R^{N\times H\times W\times C}.
\]

Ví dụ:

~~~python
import tensorflow as tf

x = tf.constant([[[[1.0], [2.0], [3.0]]]])  # (1,1,3,1)

layer = tf.keras.layers.Conv2D(
    filters=1,
    kernel_size=(1, 2),
    strides=(1, 1),
    padding="valid",
    use_bias=False,
    kernel_initializer="zeros",
)

_ = layer(x)  # build layer
layer.set_weights([
    tf.constant([[[[4.0]], [[5.0]]]], dtype=tf.float32).numpy()
])

y = layer(x)
print(y.numpy().reshape(-1))  # [14., 23.]
~~~

Kết quả cũng là cross-correlation, không đảo kernel. Keras kernel shape thường là:

\[
(K_H,K_W,C_{\mathrm{in}},C_{\mathrm{out}})
\]

với groups=1. Khi dùng groups, trục input channel của kernel là \(C_{\mathrm{in}}/G\).

### 13.1. Khác biệt layout giữa PyTorch và Keras

| Thành phần | PyTorch Conv2d | TensorFlow/Keras Conv2D mặc định |
|---|---|---|
| Input phổ biến | NCHW | NHWC |
| Weight kernel | OIHW | HWIO |
| Bias | (C_out,) | (C_out,) |
| Phép toán không gian | Cross-correlation | Cross-correlation |
| Padding thường dùng | số/tuple hoặc string theo API | valid/same |
| Stride | tuple (S_H,S_W) | tuple (S_H,S_W) |

Khi chuyển weights từ PyTorch sang Keras, ngoài việc chuyển trục OIHW sang HWIO, cần kiểm tra groups, bias, dilation, padding và thứ tự channel. Chỉ transpose weights mà không xác minh output là chưa đủ.

## 14. Chuyển đổi kernel giữa convolution và cross-correlation

Giả sử hệ thống A áp dụng convolution toán học, hệ thống B áp dụng cross-correlation. Để cùng tạo output, cần đảo kernel theo các trục không gian trước khi đưa vào hệ thống B:

- Kernel 1D: đảo trục chiều dài.
- Kernel 2D: đảo cả chiều cao và chiều rộng (quay 180 độ).
- Kernel 3D: đảo cả ba trục không gian.
- Không đảo trục input-channel hoặc output-channel.

Với weight tensor PyTorch dạng (out_channels, in_channels, kH, kW), thao tác đảo không gian tương đương:

~~~python
flipped_weight = weight.flip(dims=(-2, -1))
~~~

Với kernel Keras dạng (kH, kW, in_channels, out_channels):

~~~python
flipped_kernel = tf.reverse(kernel, axis=[0, 1])
~~~

Phép đổi này chỉ giải quyết quy ước đảo kernel. Để output khớp hoàn toàn, còn phải thống nhất:

1. Padding và quy tắc biên;
2. Stride và dilation;
3. Vị trí căn chỉnh cửa sổ;
4. Channel layout và groups;
5. Bias và dtype;
6. Quy ước correlation/convolution của toán tử đích.

Nếu kernel có kích thước chẵn hoặc padding bất đối xứng, alignment đặc biệt quan trọng. Không được giả định đảo kernel là đủ khi hai framework đang dùng quy tắc same khác nhau.

## 15. Transposed convolution không phải phép convolution đảo ngược

Transposed convolution (ConvTranspose1d/2d/3d) thường được dùng để tăng kích thước không gian trong decoder, segmentation và generative models.

Về tuyến tính, nó liên quan tới **toán tử chuyển vị (adjoint)** của phép convolution/correlation tương ứng, với cấu hình stride/padding phù hợp. Nó không phải phép nghịch đảo tổng quát của Conv2d:

- Nhiều input khác nhau có thể tạo cùng output.
- Downsampling làm mất thông tin.
- Output padding và stride quyết định shape.
- Không có bảo đảm khôi phục input ban đầu.

Tên “transpose” nói về quan hệ đại số của toán tử tuyến tính, không có nghĩa chỉ cần đảo kernel là thu lại ảnh gốc.

## 16. Các trường hợp dễ gây nhầm

### 16.1. Kernel đối xứng

Nếu kernel đối xứng theo các trục được đảo, convolution và cross-correlation có thể cho cùng output. Ví dụ kernel 1D [1,2,1] khi đảo vẫn giữ nguyên. Một phép kiểm thử chỉ dùng kernel đối xứng **không đủ** để xác định framework có đảo kernel hay không.

### 16.2. Kernel học được

Trong CNN tiêu chuẩn, trọng số không bị ràng buộc và được học qua dữ liệu; việc framework dùng cross-correlation không làm mạng mất khả năng học bộ lọc theo hướng mong muốn. Nhưng nếu diễn giải một kernel đã học như bộ lọc toán học, cần nói rõ quy ước.

### 16.3. Bộ lọc cố định

Khi cài đặt Sobel, Laplacian, blur hoặc một bộ lọc tín hiệu đã định nghĩa theo convolution toán học, phải kiểm tra quy ước của API. Nếu API dùng cross-correlation, đảo kernel trước khi gán weights để khớp đáp ứng mong muốn.

### 16.4. Causal convolution cho chuỗi thời gian

Trong causal convolution, output tại thời điểm \(t\) chỉ được phụ thuộc input tại \(t\) và quá khứ. Có thể dùng cross-correlation với padding trái phù hợp và các offset không truy cập tương lai. Không nhầm causal alignment với thao tác đảo kernel: hai vấn đề độc lập.

### 16.5. Complex-valued signal

Với tín hiệu phức, một số định nghĩa cross-correlation trong xử lý tín hiệu dùng liên hợp phức của một đối số, trong khi convolution có quy tắc khác. Các ví dụ framework deep learning ở đây tập trung vào tensor thực; nếu làm việc với complex-valued convolution, phải đọc đúng định nghĩa toán tử và API cụ thể, không áp dụng máy móc công thức thực.

## 17. Thiết kế kiểm thử để xác minh phép toán

Một kiểm thử tốt nên dùng kernel bất đối xứng và input nhỏ để tính tay được.

### 17.1. Kiểm thử tối thiểu

1. Chọn input có giá trị khác nhau ở từng vị trí.
2. Chọn kernel bất đối xứng, ví dụ [4,5] hoặc ma trận không đối xứng.
3. Tắt bias.
4. Dùng stride 1, dilation 1, padding valid.
5. Tính cross-correlation và convolution bằng tay.
6. Chạy framework và so sánh output.

Nếu chọn kernel đối xứng, hai phép toán có thể trùng nên kiểm thử không có sức phân biệt.

### 17.2. Kiểm tra kích thước output

Với Conv2d, xác minh shape theo công thức ở phần 7 cho từng trục. Kiểm tra thêm:

- Kernel size chẵn/lẻ;
- Stride lớn hơn 1;
- Dilation lớn hơn 1;
- Padding bất đối xứng;
- Grouped/depthwise convolution;
- Input có nhiều channel.

### 17.3. Kiểm tra gradient

Với kernel và input nhỏ, có thể so sánh gradient autograd với sai phân hữu hạn:

\[
\frac{\partial L}{\partial w_i}
\approx
\frac{L(w_i+\epsilon)-L(w_i-\epsilon)}{2\epsilon}.
\]

Đây là kiểm tra implementation/backward, không phải cách huấn luyện thông thường. Dùng dtype độ chính xác cao và \(\epsilon\) hợp lý; sai số hữu hạn có thể đến từ phép tính số.

## 18. Ứng dụng trong các loại dữ liệu

| Dữ liệu | Dạng input thường gặp | Lớp tương ứng | Điều cần chú ý |
|---|---|---|---|
| Ảnh | (N,C,H,W) hoặc (N,H,W,C) | Conv2d | Channel layout, padding biên, stride/dilation |
| Âm thanh waveform | (N,C,L) | Conv1d | Causal alignment, sampling rate, receptive field |
| Âm thanh spectrogram | (N,C,T,F) hoặc NHWC | Conv2d | Trục thời gian/tần số, padding theo từng trục |
| Văn bản/token embedding | (N,C,L) hoặc (N,L,D) | Conv1d | Padding token, causal convolution nếu cần |
| Chuỗi thời gian | (N,C,T) | Conv1d | Không nhìn tương lai, split theo thời gian |
| Đồ thị | Feature nút và cạnh | Graph convolution/message passing | Không mặc định là phép chập lưới đều như Conv2d |

Graph convolution và message passing thường tổng hợp thông tin từ láng giềng theo cấu trúc đồ thị. Chúng được gọi là convolution trong một số nhánh nghiên cứu, nhưng không phải cứ thấy chữ convolution là có cùng công thức kernel trượt trên lưới đều.

## 19. Bài tập thực hành

### Bài 1 — Phân biệt hai phép toán

Cho \(x=[2,1,3]\), \(w=[1,4]\), stride 1, valid padding.

1. Tính cross-correlation.
2. Đảo kernel rồi tính convolution.
3. Vì sao hai kết quả khác nhau?

### Bài 2 — Kernel đối xứng

Cho \(w=[1,2,1]\). Giải thích vì sao với cùng input, convolution và cross-correlation cho cùng output trong trường hợp này. Điều này có đủ để chứng minh framework đảo kernel không?

### Bài 3 — Kích thước output

Input ảnh \(64\times64\), kernel \(5\times5\), stride \(2\times2\), padding 2, dilation 1.

1. Tính \(H_{\mathrm{out}},W_{\mathrm{out}}\).
2. Nếu đổi dilation thành 2 mà giữ các tham số khác, output size là bao nhiêu?

### Bài 4 — Multi-channel

Một input có 3 channel. Một output channel dùng kernel \(3\times3\) riêng cho từng input channel. Nếu không bias, cần bao nhiêu hệ số kernel? Mô tả cách cộng đóng góp của ba channel tại một vị trí output.

### Bài 5 — Groups

Conv2d có \(C_{\mathrm{in}}=24\), \(C_{\mathrm{out}}=48\), kernel \(3\times3\), groups=6.

1. Mỗi nhóm nhận bao nhiêu input channel?
2. Mỗi nhóm tạo bao nhiêu output channel?
3. Weight tensor PyTorch có shape gì?
4. Có bao nhiêu tham số kernel, không tính bias?

### Bài 6 — Chuyển đổi weights

Một kernel 2D đã được định nghĩa theo convolution toán học có ma trận:

\[
K=\begin{bmatrix}1&2\\3&4\end{bmatrix}.
\]

Viết kernel cần đưa vào Conv2d của framework dùng cross-correlation để tạo cùng đáp ứng. Giải thích vì sao không đảo trục channel.

### Bài 7 — Causal convolution

Một chuỗi thời gian được đưa vào Conv1d để dự báo giá trị kế tiếp. Vì sao chỉ đặt padding same hoặc padding đối xứng chưa đủ bảo đảm tính causal? Đề xuất quy tắc padding/alignment phù hợp.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Cross-correlation:
- [2,1]: \(2\cdot1+1\cdot4=6\).
- [1,3]: \(1\cdot1+3\cdot4=13\).
Kết quả [6,13]. Kernel đảo thành [4,1], convolution theo cửa sổ trượt:
- \(2\cdot4+1\cdot1=9\).
- \(1\cdot4+3\cdot1=7\).
Kết quả [9,7]. Hai phép toán khác vì kernel bất đối xứng và một phép đảo thứ tự hệ số.

**Bài 2.** Đảo [1,2,1] vẫn là [1,2,1], nên hai phép toán trùng. Không đủ để xác định framework có đảo kernel hay không; phải dùng kernel bất đối xứng.

**Bài 3.** Effective kernel 5, nên:
\[
H_{\mathrm{out}}=\lfloor(64+4-5)/2+1\rfloor=32.
\]
Cả hai chiều bằng 32. Với dilation 2, effective kernel \(=2(5-1)+1=9\), output:
\[
\lfloor(64+4-9)/2+1\rfloor=30.
\]

**Bài 4.** Cần \(3\cdot3\cdot3=27\) hệ số. Tại một vị trí output, tính tổng tích từng phần tử của kernel channel 1 với patch input channel 1, cộng tương tự cho channel 2 và 3, rồi cộng bias nếu có.

**Bài 5.** Mỗi nhóm nhận \(24/6=4\) input channel; mỗi nhóm tạo \(48/6=8\) output channel. PyTorch weight shape là \((48,4,3,3)\). Số tham số kernel \(=48\cdot4\cdot9=1.728\).

**Bài 6.** Đảo cả hai trục không gian:
\[
K_{\mathrm{flip}}=\begin{bmatrix}4&3\\2&1\end{bmatrix}.
\]
Framework cross-correlation với kernel đã đảo sẽ tạo cùng đáp ứng với convolution toán học dùng K. Không đảo channel vì thao tác convolution định nghĩa đảo theo trục không gian; channel chỉ được tổng hợp theo phép cộng các kết nối.

**Bài 7.** Padding same thường căn cửa sổ ở cả hai phía và có thể cho output tại thời điểm \(t\) phụ thuộc input tương lai. Causal convolution phải pad bên trái đủ \(D(K-1)\) vị trí (hoặc dùng cách cắt/alignment tương đương), không pad bên phải để tạo output tương ứng từng thời điểm. Cần kiểm tra chỉ số input của mọi output để bảo đảm không truy cập \(t+1,t+2,\ldots\).

</details>

## 20. Bảng tra cứu và quy trình áp dụng

| Câu hỏi | Quy tắc cần nhớ |
|---|---|
| Convolution toán học có đảo kernel không? | Có, đảo trên các trục tín hiệu/không gian |
| Conv2d PyTorch thường thực hiện gì? | Cross-correlation, không đảo kernel |
| Conv2D TensorFlow/Keras thường thực hiện gì? | Cross-correlation, không đảo kernel |
| Muốn tái tạo convolution toán học bằng Conv2d? | Đảo kernel không gian trước khi gán weights |
| Có đảo thứ tự channel không? | Không |
| Kernel đối xứng có phân biệt được không? | Không, vì đảo vẫn giữ nguyên |
| Stride làm gì? | Thay khoảng dịch cửa sổ, thường giảm output size |
| Dilation làm gì? | Tăng khoảng cách giữa phần tử kernel, mở rộng receptive field |
| Padding same có luôn giống mọi framework? | Không; kiểm tra quy tắc chia padding/alignment |
| Transposed convolution có đảo ngược Conv2d không? | Không; liên quan toán tử chuyển vị/adjoint, không phải inverse tổng quát |

Quy trình kiểm tra một phép chập trong dự án:

1. Ghi rõ input layout và shape theo batch/channel/không gian.
2. Xác định framework đang dùng và quy ước convolution/cross-correlation.
3. Ghi kernel size, stride, padding, dilation, groups và bias.
4. Tính output shape bằng công thức trước khi chạy.
5. Dùng input nhỏ và kernel bất đối xứng để kiểm chứng output.
6. Nếu chuyển weights giữa framework, chuyển cả layout, kernel orientation và quy tắc padding.
7. Kiểm tra gradient và metric trên dữ liệu thật sau khi xác nhận forward.
8. Với chuỗi thời gian/ngôn ngữ tự hồi quy, kiểm tra causal alignment để không dùng thông tin tương lai.

Phân biệt convolution toán học với cross-correlation của framework giúp tránh lỗi khi tính tay, thiết kế bộ lọc, chuyển trọng số và tái lập mô hình. Trong CNN hiện đại, kernel thường được học tự do nên cross-correlation là quy ước triển khai phổ biến; điều quan trọng là hiểu đúng **phép toán đang chạy**, các trục được kết hợp và cách biên được xử lý trước khi đánh giá kiến trúc hoặc chiến lược tối ưu trong **AI_DEEP_LEARNING**.

