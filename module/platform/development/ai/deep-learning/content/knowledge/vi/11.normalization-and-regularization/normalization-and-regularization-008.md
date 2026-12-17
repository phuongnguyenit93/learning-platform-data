# Stochastic depth và điều chuẩn mạng có residual connection

Mạng nơ-ron ngày càng sâu có thể học biểu diễn mạnh hơn, nhưng việc tăng số lớp cũng làm bài toán tối ưu và khả năng tổng quát hóa trở nên khó khăn. **Residual connection** (kết nối tắt) giúp tín hiệu và gradient đi qua nhiều lớp; tuy vậy, một mạng rất sâu vẫn có thể học quá khớp trên tập train, đặc biệt khi dữ liệu ít hoặc các nhánh biến đổi có năng lực biểu diễn lớn.

**Stochastic depth** (độ sâu ngẫu nhiên), thường được triển khai dưới tên **DropPath** hoặc **drop path**, là một phương pháp điều chuẩn (regularization) nhằm **bỏ ngẫu nhiên toàn bộ nhánh residual trong lúc huấn luyện**. Thay vì tắt từng phần tử như Dropout thông thường, nó cho mô hình thực hành trên nhiều cấu hình mạng có số **nhánh residual đang hoạt động** khác nhau. Khi suy luận, mô hình thường sử dụng đầy đủ các nhánh và một quy tắc định cỡ phù hợp với cách huấn luyện.

Bài này thuộc chương **Chuẩn hóa và điều chuẩn** của module **AI_DEEP_LEARNING**, tập trung vào thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, cùng cách kiểm chứng ảnh hưởng của điều chuẩn qua thí nghiệm. Ví dụ sử dụng PyTorch, nhưng nguyên lý có thể áp dụng cho các framework hỗ trợ tính toán tensor và tự động vi phân.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cấu trúc residual và vì sao có thể bỏ một nhánh biến đổi mà vẫn duy trì đường truyền thông tin.
2. Viết công thức stochastic depth với xác suất bỏ nhánh \(p\), xác suất giữ nhánh \(s=1-p\), và hệ số bù \(1/s\).
3. Tính kỳ vọng, phương sai đơn giản và gradient qua một residual block có DropPath.
4. Phân biệt **stochastic depth**, **Dropout**, **SpatialDropout/Dropout2d**, **weight decay** và **data augmentation**.
5. Xây dựng lịch tăng drop probability theo chiều sâu, phân biệt mask theo mẫu và mask chung cho cả minibatch.
6. Tích hợp DropPath đúng vị trí trong một khối residual PyTorch; phân biệt hành vi train/eval và các dạng chuẩn hóa.
7. Nhận biết các vấn đề liên quan đến BatchNorm, LayerNorm, padding, mixed precision, mạng có thay đổi kích thước và GNN.
8. Thiết kế thí nghiệm có đối chứng để đánh giá tác động đến loss, metric validation, độ ổn định và chi phí tính toán.

## 1. Residual connection là nền tảng

Một lớp hoặc một khối biến đổi thông thường có dạng:

\[
\mathbf y=F(\mathbf x;\boldsymbol\theta),
\]

với \(\mathbf x\) là tensor đầu vào, \(F\) là chuỗi phép biến đổi có tham số \(\boldsymbol\theta\).

**Residual block** có nhánh tắt:

\[
\boxed{\mathbf y=\mathbf x+F(\mathbf x;\boldsymbol\theta).}
\]

Ở đây, \(\mathbf x\) và \(F(\mathbf x)\) phải có shape tương thích để cộng. Nhánh **skip/shortcut** truyền tín hiệu gốc, còn nhánh **residual** học phần điều chỉnh.

~~~mermaid
flowchart LR
    X["Đầu vào x"] --> S["Nhánh skip"]
    X --> F["Nhánh residual F(x)"]
    S --> A["Cộng"]
    F --> A
    A --> Y["Đầu ra y"]
~~~

### 1.1. Vì sao residual connection giúp truyền gradient?

Cho loss \(L(\mathbf y)\). Viết \(J_F\) là Jacobian của \(F\) theo \(\mathbf x\). Khi skip thật sự là ánh xạ đồng nhất và không có phép chuẩn hóa sau phép cộng:

\[
\frac{\partial \mathbf y}{\partial \mathbf x}
=I+J_F.
\]

Theo quy tắc dây chuyền:

\[
\boxed{
\nabla_{\mathbf x}L
=(I+J_F)^\top\nabla_{\mathbf y}L.
}
\]

Thành phần \(I\) cung cấp một đường truyền gradient trực tiếp qua shortcut, bên cạnh đóng góp từ nhánh residual. Điều này giúp việc tối ưu nhiều lớp thuận lợi hơn, nhưng **không bảo đảm** gradient sẽ luôn ổn định hay mọi mạng rất sâu sẽ huấn luyện dễ dàng.

Nếu shortcut là phép chiếu \(S(\mathbf x)\), ví dụ để đổi số kênh hoặc kích thước:

\[
\mathbf y=S(\mathbf x)+F(\mathbf x),
\]

thì đạo hàm shortcut là \(J_S\), không nhất thiết bằng \(I\). Khi học về stochastic depth, cần luôn xác định **nhánh nào là shortcut** và **nhánh nào được phép bỏ ngẫu nhiên**.

### 1.2. Khi bỏ nhánh residual, điều gì còn lại?

Với block \(\mathbf y=\mathbf x+F(\mathbf x)\), nếu làm cho đóng góp \(F(\mathbf x)\) bằng 0, đầu ra là:

\[
\mathbf y=\mathbf x.
\]

Nhờ shortcut, tín hiệu vẫn đi qua block. Đây là khác biệt cốt lõi giữa stochastic depth cho mạng residual và việc tùy tiện xóa một lớp trong mạng không có shortcut: xóa lớp ở mạng thường có thể làm đứt luồng dữ liệu hoặc làm thay đổi shape.

## 2. Stochastic depth: bật hoặc tắt một nhánh residual

Tại một block thứ \(\ell\), đặt \(p_\ell\) là xác suất **bỏ nhánh** và \(s_\ell=1-p_\ell\) là xác suất **giữ nhánh**.

Lấy biến ngẫu nhiên Bernoulli:

\[
m_\ell\sim\operatorname{Bernoulli}(s_\ell),
\]

nên \(m_\ell=1\) với xác suất \(s_\ell\), \(m_\ell=0\) với xác suất \(p_\ell\).

Một dạng stochastic depth hiện đại, thường gọi **inverted DropPath**, áp dụng:

\[
\boxed{
\mathbf y
=\mathbf x+\frac{m_\ell}{s_\ell}F_\ell(\mathbf x),
\qquad 0\le p_\ell<1.
}
\]

Nếu nhánh bị bỏ (\(m_\ell=0\)), ta nhận \(\mathbf y=\mathbf x\). Nếu nhánh được giữ (\(m_\ell=1\)), ta nhận:

\[
\mathbf y=\mathbf x+\frac{1}{1-p_\ell}F_\ell(\mathbf x).
\]

Hệ số \(1/s_\ell\) giữ **kỳ vọng đóng góp nhánh** tại một đầu vào cố định không đổi, dưới giả định mask Bernoulli độc lập với tensor đang được nhân.

~~~mermaid
flowchart TD
    X["x"] --> Skip["Shortcut: x"]
    X --> Branch["Tính nhánh F(x)"]
    Branch --> Mask["Nhân mask m / (1-p)"]
    Mask --> Sum["Cộng nhánh và shortcut"]
    Skip --> Sum
    Sum --> Out["y"]
~~~

**Quy tắc an toàn:** DropPath phải được áp dụng cho **đầu ra nhánh residual**, không áp dụng trực tiếp cho tensor đã cộng cả shortcut. Viết \(\operatorname{DropPath}(\mathbf x+F(\mathbf x))\) có thể tắt cả đường skip và làm mất lợi ích của residual connection.

### 2.1. Ví dụ một chiều có thể tính tay

Cho:

\[
x=2,\qquad F(x)=3,\qquad p=0.25,\qquad s=0.75.
\]

Trong huấn luyện với inverted DropPath:

- Xác suất \(0.25\): bỏ nhánh, nhận \(y=2\).
- Xác suất \(0.75\): giữ nhánh, nhận \(y=2+3/0.75=6\).

Kỳ vọng:

\[
\mathbb E[y]
=0.25\cdot2+0.75\cdot6
=0.5+4.5
=\boxed{5}.
\]

Khi không áp dụng DropPath, đầu ra residual thường là:

\[
y_{\mathrm{eval}}=x+F(x)=2+3=\boxed{5}.
\]

Như vậy, **kỳ vọng của đầu ra một block** trong tình huống cố định này khớp với đầu ra ở chế độ đánh giá. Không được suy rộng thành “kỳ vọng đầu ra toàn mạng sâu luôn bằng đầu ra suy luận”, bởi những phép phi tuyến, trạng thái chuẩn hóa và tương tác giữa nhiều mask có thể phá vỡ sự tương đương đó.

### 2.2. Kỳ vọng và phương sai có điều kiện

Giả sử \(\mathbf x\) và \(\mathbf r=F(\mathbf x)\) đã cố định, mask không phụ thuộc vào \(\mathbf r\). Ta có:

\[
\mathbb E[m]=s,\qquad
\operatorname{Var}(m)=s(1-s)=sp.
\]

Do đó:

\[
\boxed{
\mathbb E\!\left[\frac{m}{s}\mathbf r\right]=\mathbf r.
}
\]

Với từng thành phần \(r_j\), phương sai do mask gây ra là:

\[
\boxed{
\operatorname{Var}\!\left(\frac{m}{s}r_j\right)
=\frac{p}{s}\,r_j^2.
}
\]

Ví dụ \(p=0.25\), \(s=0.75\), \(r=3\), phương sai là:

\[
\operatorname{Var}(y)
=\frac{0.25}{0.75}\cdot3^2
=\boxed{3}.
\]

**Trực giác:** khi \(p\) tăng gần 1, hệ số \(1/(1-p)\) và phương sai của nhánh được giữ có thể rất lớn. Vì vậy, xác suất bỏ nhánh quá cao có thể khiến việc tối ưu kém ổn định dù kỳ vọng toán học vẫn đúng.

### 2.3. Cách triển khai nguyên thủy và cách triển khai hiện đại

Có hai quy ước cần phân biệt:

| Quy ước | Khi train | Khi eval | Giữ khớp kỳ vọng bằng cách nào? |
|---|---|---|---|
| **Không bù trong train** (một cách trình bày stochastic depth nguyên thủy) | \(\mathbf y=\mathbf x+mF(\mathbf x)\) | \(\mathbf y=\mathbf x+sF(\mathbf x)\) | Nhân hệ số sống \(s\) trong eval. |
| **Inverted DropPath** (rất phổ biến trong các mô hình hiện đại) | \(\mathbf y=\mathbf x+(m/s)F(\mathbf x)\) | \(\mathbf y=\mathbf x+F(\mathbf x)\) | Chia \(s\) trong train, eval không chia nữa. |

Cả hai đều có logic rõ ràng nếu dùng **nhất quán từ train đến eval**. Trong bài này và mã PyTorch phía dưới, mặc định dùng **inverted DropPath**. Không trộn hai quy ước, ví dụ vừa chia \(s\) trong train vừa nhân \(s\) trong eval mà không có lý do đã được chứng minh.

## 3. Tác động lên backward và gradient

Xét một residual block đơn giản với inverted DropPath:

\[
\mathbf y=\mathbf x+\frac{m}{s}F(\mathbf x;\boldsymbol\theta).
\]

Với mask \(m\) đã lấy cho một lượt forward, xem \(m\) như hằng số trong backward. Đặt \(\mathbf u=\nabla_{\mathbf y}L\).

Gradient theo đầu vào là:

\[
\boxed{
\nabla_{\mathbf x}L
=\left(I+\frac{m}{s}J_F\right)^\top\mathbf u.
}
\]

Gradient theo tham số trên nhánh \(F\) là:

\[
\boxed{
\nabla_{\boldsymbol\theta}L
=\frac{m}{s}
\left(\frac{\partial F}{\partial\boldsymbol\theta}\right)^\top
\mathbf u.
}
\]

### 3.1. Khi mask bằng 0

Nếu \(m=0\):

\[
\mathbf y=\mathbf x,\qquad
\nabla_{\mathbf x}L=\mathbf u,
\]

và **đóng góp gradient của mẫu đó vào tham số của nhánh residual bằng 0**. Gradient vẫn đi xuyên qua shortcut.

Điều này không có nghĩa mọi tham số nhánh đều đứng yên trong cả bước tối ưu:

- Với **mask theo từng mẫu**, những mẫu khác trong minibatch có thể vẫn giữ nhánh và tạo gradient.
- Nhánh có thể được dùng ở vị trí khác trong đồ thị tính toán.
- Optimizer có momentum hoặc weight decay có thể còn tác động lên tham số dù gradient tức thời bằng 0, tùy cách tham số được đưa vào optimizer.

Vì vậy, diễn đạt đúng là **“không có đóng góp gradient từ nhánh đã bị bỏ của mẫu đó”**, không phải “trọng số của nhánh chắc chắn không bao giờ được cập nhật”.

### 3.2. Khi mask bằng 1

Nếu \(m=1\), gradient qua nhánh residual được nhân \(1/s\). Điều này phù hợp với quy tắc forward. Giá trị \(1/s>1\) làm gradient từ các lần nhánh được giữ lớn hơn so với khi không dùng DropPath, trong khi các lần bị bỏ cho đóng góp 0.

Một số bước huấn luyện nhận gradient nhánh bằng 0, những bước khác nhận gradient lớn hơn; đây là nguồn nhiễu có cấu trúc, đóng góp vào cơ chế điều chuẩn.

### 3.3. Chỉ có shortcut đồng nhất mới cho đường truyền gradient đồng nhất

Với phép chiếu shortcut \(S(\mathbf x)\):

\[
\mathbf y=S(\mathbf x)+\frac{m}{s}F(\mathbf x).
\]

Khi bỏ \(F\), ta vẫn có \(\mathbf y=S(\mathbf x)\), **không nhất thiết bằng \(\mathbf x\)**. Gradient theo \(\mathbf x\) đi qua \(J_S\); do đó điều kiện “gradient đi thẳng qua identity” chỉ đúng cho shortcut thật sự là identity.

## 4. Khác gì so với Dropout và các kỹ thuật điều chuẩn khác?

Tên gọi tương tự nhau nhưng **đơn vị bị bỏ** có thể hoàn toàn khác.

| Kỹ thuật | Đơn vị được làm ngẫu nhiên / tác động | Ứng dụng thường gặp | Điều cần nhớ |
|---|---|---|---|
| **Dropout** | Phần tử activation (hoặc vị trí được định nghĩa theo mask) | MLP, đầu ra nhiều lớp | Thường giữ theo từng phần tử; không mặc định bỏ toàn bộ nhánh. |
| **Dropout2d / SpatialDropout** | Kênh hoặc bản đồ đặc trưng theo cách triển khai | CNN | Giúp hạn chế phụ thuộc một kênh, nhưng residual block vẫn có thể hoạt động. |
| **Stochastic depth / DropPath** | Cả nhánh residual theo mẫu hoặc theo minibatch | ResNet sâu, ViT, Transformer, nhiều mạng residual | Giữ shortcut; có thể thay đổi số nhánh đang hoạt động mỗi lượt. |
| **DropBlock** | Vùng không gian liên tiếp của feature map | CNN | Bỏ cụm vị trí gần nhau, không đồng nhất với việc bỏ block residual. |
| **Weight decay** | Tác động lên giá trị tham số trong tối ưu | Nhiều kiến trúc | Không tạo mask ngẫu nhiên trên activation. |
| **Data augmentation** | Biến đổi dữ liệu đầu vào | Ảnh, âm thanh, văn bản, thời gian | Đổi phân phối mẫu huấn luyện, không trực tiếp bỏ nhánh. |
| **Early stopping** | Chọn điểm dừng trên validation | Nhiều mô hình | Kiểm soát thời gian huấn luyện thay vì random hóa cấu trúc theo lượt. |

Dropout và stochastic depth đều có thể làm mạng bớt phụ thuộc vào một số thành phần trong từng lượt train. Tuy nhiên, **không nên xem chúng thay thế trực tiếp cho nhau theo cùng một xác suất**: xác suất 0.2 ở Dropout phần tử và 0.2 ở DropPath cả nhánh có ý nghĩa rất khác.

### 4.1. Stochastic depth không phải “xóa kiến trúc vĩnh viễn”

Khi một nhánh bị bỏ trong một lượt forward, nhánh đó vẫn tồn tại trong mô hình và có thể hoạt động ở lượt khác. Stochastic depth không tương đương pruning, cắt mô hình hoặc giảm số lớp vĩnh viễn.

Lúc suy luận theo cấu hình inverted DropPath, các nhánh được **bật đầy đủ**. Không cần rút thăm mask mới để chọn kiến trúc cho từng dự đoán, trừ khi đang thực hiện một phương pháp suy luận ngẫu nhiên riêng và đã thiết kế/đánh giá rõ ràng.

## 5. Mức mask: theo mẫu, theo batch hay theo cấu trúc khác?

Một tensor ảnh thường có shape \([B,C,H,W]\), tensor chuỗi có shape \([B,T,D]\). Nếu muốn bỏ **toàn bộ nhánh cho từng mẫu**, mask có dạng:

\[
M\in\mathbb R^{B\times1\times1\times1}
\quad\text{hoặc}\quad
M\in\mathbb R^{B\times1\times1}.
\]

Sau broadcasting, một mẫu sẽ được giữ hoặc bỏ **toàn bộ activation của nhánh**, chứ không phải từng pixel/token riêng lẻ.

### 5.1. Hai chế độ thông dụng

- **Theo mẫu (row / per-sample):** mỗi mẫu trong batch có một Bernoulli mask. Một mẫu giữ nhánh, mẫu khác có thể bỏ nhánh. Với \([B,C,H,W]\), mask có shape \([B,1,1,1]\).
- **Theo minibatch (batch-wise):** mọi mẫu trong cùng lượt forward dùng **một mask chung**. Với \([B,C,H,W]\), mask có shape \([1,1,1,1]\).

Cả hai là stochastic depth hợp lệ nếu được mô tả đúng, nhưng **phương sai gradient theo batch và khả năng tiết kiệm tính toán** có thể khác nhau.

### 5.2. Ví dụ bốn mẫu

Với \(B=4\), \(p=0.25\), một lần rút mask theo mẫu có thể là:

\[
\mathbf m=(1,0,1,1).
\]

Vì \(s=0.75\), hệ số nhân nhánh là:

\[
\frac{\mathbf m}{s}
=\left(\frac43,\,0,\,\frac43,\,\frac43\right).
\]

Mẫu thứ hai đi qua shortcut, còn ba mẫu kia nhận nhánh residual đã định cỡ. Trong một lượt rút khác, hoàn toàn có thể **không mẫu nào** bị bỏ hoặc **nhiều mẫu** bị bỏ: kỳ vọng số mẫu giữ nhánh là \(Bs=3\), không phải quy tắc bắt buộc giữ đúng ba mẫu.

Nếu dùng một mask chung, hệ số cho cả batch là **0** hoặc **\(4/3\)**. Do đó nhiễu gradient có thể tương quan mạnh hơn giữa các mẫu trong một bước.

### 5.3. Tại sao “drop path” vẫn có thể tính toàn bộ nhánh?

Trong một triển khai vector hóa phổ biến:

~~~python
residual = branch(x)               # Tính cho toàn bộ batch
output = x + drop_path(residual)   # Sau đó mới nhân mask
~~~

Phép toán trong nhánh vẫn được thực thi cho mọi mẫu, kể cả những mẫu có hệ số mask bằng 0. Nhờ vậy mã đơn giản và chạy tốt trên GPU, nhưng **không chắc tiết kiệm FLOPs forward** tương ứng với số nhánh bị bỏ.

Muốn thật sự bỏ tính toán cho cả nhánh, cần cách tổ chức điều kiện thực thi phù hợp (thường thuận lợi hơn với mask chung cả minibatch) hoặc kernel chuyên dụng. Đổi lại, việc bỏ cả nhánh trước khi chạy có thể ảnh hưởng hoạt động của các lớp cập nhật thống kê như BatchNorm. Vì vậy, khi nói stochastic depth “huấn luyện nhanh hơn”, hãy phân biệt **số nhánh logic đang hoạt động** với **chi phí tính toán thực sự** của implementation.

## 6. Chọn xác suất bỏ nhánh theo chiều sâu

Nhiều kiến trúc rất sâu dùng xác suất bỏ nhánh **tăng dần từ lớp nông đến lớp sâu**, vì những lớp đầu có vai trò trích xuất tín hiệu cơ bản và thường không nên bị ngắt quá mạnh.

Với \(L\ge2\) residual block, đánh số \(\ell=1,\ldots,L\), một lịch tuyến tính phổ biến là:

\[
\boxed{
p_\ell=p_{\max}\frac{\ell-1}{L-1},
\qquad 0\le p_{\max}<1.
}
\]

Theo đó:

\[
p_1=0,\qquad p_L=p_{\max}.
\]

Đây là **một lựa chọn thiết kế**, không phải luật bắt buộc. Những lịch khác như xác suất cố định theo block, điều chỉnh theo stage hoặc theo nhánh attention/MLP cũng có thể phù hợp.

### 6.1. Ví dụ bốn residual block

Cho \(L=4\), \(p_{\max}=0.3\). Khi đó:

| Block \(\ell\) | \(p_\ell\) bỏ nhánh | \(s_\ell=1-p_\ell\) | Hệ số khi nhánh được giữ \(1/s_\ell\) |
|---|---:|---:|---:|
| 1 | 0.0 | 1.0 | 1.0000 |
| 2 | 0.1 | 0.9 | 1.1111 |
| 3 | 0.2 | 0.8 | 1.2500 |
| 4 | 0.3 | 0.7 | 1.4286 |

Tổng số nhánh residual **đang hoạt động** là biến ngẫu nhiên. Nếu các mask có xác suất như bảng, kỳ vọng là:

\[
\mathbb E[K]
=\sum_{\ell=1}^{4}s_\ell
=1.0+0.9+0.8+0.7
=\boxed{3.4}.
\]

Với lịch tuyến tính từ 0 đến \(p_{\max}\) trên \(L\) block:

\[
\boxed{
\mathbb E[K]=L\left(1-\frac{p_{\max}}2\right).
}
\]

Công thức kỳ vọng không cần các mask độc lập giữa các block, chỉ cần từng block có xác suất sống đã nêu. **Số block trong kiến trúc vẫn là \(L\)**; \(\mathbb E[K]\) chỉ là kỳ vọng số **nhánh residual góp mặt** trong một lượt.

### 6.2. Chọn drop rate bao nhiêu?

Không có xác suất tốt nhất cho mọi mô hình. Có thể thử dải tương đối nhẹ như \(p_{\max}=0\) (đối chứng), \(0.05\), \(0.1\), \(0.2\) rồi điều chỉnh theo chiều sâu, kích thước dữ liệu và độ ổn định; đây chỉ là **các giá trị thí nghiệm minh họa**, không phải khuyến nghị cố định.

Cần chú ý:

- Mạng rất nông có thể không cần stochastic depth và dễ bị underfitting khi bỏ nhánh.
- Mạng rất sâu, có nhiều residual block, thường là nơi kỹ thuật này đáng thử hơn.
- Drop rate lớn làm những nhánh hiếm khi được giữ nhận hệ số \(1/(1-p)\) cao, có thể gây nhiễu lớn.
- Trong Transformer có **hai residual sublayer** mỗi block (attention và MLP), có thể đặt cùng drop rate cho hai nhánh hoặc thiết kế lịch riêng; cần ghi rõ khi so sánh.
- Nếu có nhiều stage CNN với chiều rộng/độ phân giải thay đổi, lịch có thể tính trên toàn bộ block hoặc từng stage; hai lựa chọn không tương đương.

## 7. Cài đặt DropPath bằng PyTorch

Mẫu sau là một triển khai **inverted DropPath** đơn giản, dùng mask theo mẫu hoặc theo batch. Code không phụ thuộc thư viện mở rộng và giữ được gradient của tensor được nhân mask.

~~~python
import torch
from torch import nn

class DropPath(nn.Module):
    """Bỏ toàn bộ nhánh residual với inverted scaling.

    mode="row": một mask cho mỗi mẫu ở chiều 0.
    mode="batch": một mask chung cho toàn bộ tensor/batch.
    """

    def __init__(self, drop_prob: float = 0.0, mode: str = "row"):
        super().__init__()
        if not (0.0 <= drop_prob < 1.0):
            raise ValueError("drop_prob phải nằm trong [0, 1)")
        if mode not in ("row", "batch"):
            raise ValueError("mode phải là 'row' hoặc 'batch'")
        self.drop_prob = float(drop_prob)
        self.mode = mode

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if not self.training or self.drop_prob == 0.0:
            return x

        if x.ndim < 1:
            raise ValueError("Cần tensor có chiều mẫu ở vị trí 0")

        keep_prob = 1.0 - self.drop_prob
        if self.mode == "row":
            mask_shape = (x.shape[0],) + (1,) * (x.ndim - 1)
        else:
            mask_shape = (1,) * x.ndim

        # Bernoulli mask không cần gradient riêng.
        keep_mask = (
            torch.rand(mask_shape, device=x.device) < keep_prob
        ).to(dtype=x.dtype)

        # Mỗi nhánh được giữ nhân 1 / keep_prob.
        return x * keep_mask / keep_prob
~~~

### 7.1. Shape mask với từng loại tensor

| Tensor đầu ra của nhánh | Shape đầu ra | Mask row | Mask batch |
|---|---|---|---|
| Feature vector | \([B,D]\) | \([B,1]\) | \([1,1]\) |
| Chuỗi token/âm thanh | \([B,T,D]\) | \([B,1,1]\) | \([1,1,1]\) |
| Feature map ảnh | \([B,C,H,W]\) | \([B,1,1,1]\) | \([1,1,1,1]\) |
| Chuỗi ảnh/video | \([B,T,C,H,W]\) | \([B,1,1,1,1]\) | \([1,1,1,1,1]\) |

Dùng `torch.rand(mask_shape, device=x.device)` tạo mask ở đúng thiết bị của tensor. Sau khi chuyển kiểu mask sang `x.dtype`, phép nhân và chia được broadcast theo những chiều có kích thước 1. Mask không cần `requires_grad=True`: gradient vẫn truyền qua phép nhân với `x` đối với các nhánh được giữ.

### 7.2. Kiểm chứng tính chất cơ bản

~~~python
import torch

torch.manual_seed(7)

drop_path = DropPath(drop_prob=0.5, mode="row")
drop_path.train()

x = torch.ones(8, 3, 4, 4, requires_grad=True)
y = drop_path(x)

assert y.shape == x.shape

# Với x toàn số 1 và keep_prob=0.5:
# một mẫu có toàn số 0 hoặc toàn số 2.
factors = y.detach()[:, 0, 0, 0]
assert torch.all((factors == 0) | (factors == 2))
assert torch.all(y.detach() == factors[:, None, None, None])

y.sum().backward()
# Gradient theo x bằng hệ số mask vì x = 1 và loss = sum(y).
torch.testing.assert_close(x.grad, y.detach())

drop_path.eval()
with torch.inference_mode():
    y_eval = drop_path(x)
torch.testing.assert_close(y_eval, x)
~~~

Bài kiểm chứng này **không** yêu cầu luôn có đúng bốn mẫu bị bỏ khi xác suất bỏ là 0.5. Số mẫu bị bỏ thay đổi ngẫu nhiên; điều cần kiểm tra là mỗi mẫu được nhân **một hệ số chung** và eval trả tensor không thay đổi.

### 7.3. Tại sao không cho p = 1?

Với inverted scaling, \(s=1-p\). Nếu \(p=1\), \(s=0\), phép chia \(1/s\) không xác định. Do đó lớp trên giới hạn \(0\le p<1\).

Nếu thiết kế muốn bỏ vĩnh viễn một nhánh, hãy xem đó là một kiến trúc khác hoặc dùng cơ chế bỏ nhánh xác định, thay vì đặt xác suất 1 cho công thức này.

## 8. Tích hợp vào residual MLP/Transformer block

Trong một Transformer hoặc mạng xử lý chuỗi, residual block dạng **pre-normalization** thường có cấu trúc:

\[
\boxed{
\mathbf y
=\mathbf x+\operatorname{DropPath}
\left(F(\operatorname{LayerNorm}(\mathbf x))\right).
}
\]

Ví dụ một nhánh MLP cho dữ liệu \([B,T,D]\):

~~~python
import torch
from torch import nn

class ResidualMLPBlock(nn.Module):
    def __init__(self, dim: int, hidden_dim: int, drop_prob: float):
        super().__init__()
        self.norm = nn.LayerNorm(dim)
        self.branch = nn.Sequential(
            nn.Linear(dim, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, dim),
        )
        self.drop_path = DropPath(drop_prob, mode="row")

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        residual = self.branch(self.norm(x))
        return x + self.drop_path(residual)


class TinyResidualClassifier(nn.Module):
    def __init__(
        self,
        dim: int = 16,
        hidden_dim: int = 32,
        num_classes: int = 3,
        depth: int = 4,
        max_drop_prob: float = 0.3,
    ):
        super().__init__()
        if depth < 1:
            raise ValueError("depth phải >= 1")
        if not (0 <= max_drop_prob < 1):
            raise ValueError("max_drop_prob phải trong [0, 1)")

        rates = torch.linspace(
            0.0, max_drop_prob, steps=depth
        ).tolist()

        self.blocks = nn.ModuleList([
            ResidualMLPBlock(dim, hidden_dim, p)
            for p in rates
        ])
        self.head = nn.Linear(dim, num_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x shape [B, T, D]; demo dùng chuỗi cùng độ dài.
        for block in self.blocks:
            x = block(x)
        pooled = x.mean(dim=1)
        return self.head(pooled)


torch.manual_seed(42)
model = TinyResidualClassifier(depth=4, max_drop_prob=0.3)

x = torch.randn(8, 12, 16)
labels = torch.randint(0, 3, (8,))

model.train()
logits = model(x)                       # [8, 3]
loss = nn.functional.cross_entropy(logits, labels)
loss.backward()

print("train logits:", tuple(logits.shape))   # (8, 3)
print("drop rates:", [
    round(block.drop_path.drop_prob, 3)
    for block in model.blocks
])
# [0.0, 0.1, 0.2, 0.3]

model.eval()
with torch.inference_mode():
    eval_logits = model(x)
print("eval logits:", tuple(eval_logits.shape))
~~~

**Diễn giải:**

- `nn.LayerNorm(dim)` chuẩn hóa theo chiều đặc trưng cuối, không dùng thống kê batch trong cách LayerNorm thông thường.
- Mỗi block dùng một drop rate theo lịch tuyến tính.
- Nhánh MLP có hai lớp tuyến tính, GELU và được đưa về cùng \([B,T,D]\) để cộng với shortcut.
- Cờ `model.train()`/ `model.eval()` tự truyền tới các module con, do đó điều khiển cả DropPath.
- `loss.backward()` tính gradient qua các nhánh đã được giữ trong lượt chạy; eval tắt việc rút mask nhánh.

Đây là **mô hình minh họa**; input là chuỗi có cùng độ dài và phép `mean(dim=1)` chưa xử lý padding. Với dữ liệu văn bản/âm thanh có độ dài khác nhau, cần dùng masked pooling và mask attention phù hợp; DropPath không thay thế các mask dữ liệu.

### 8.1. Vị trí trong Transformer có attention và MLP

Một block Transformer pre-norm có thể dùng:

\[
\begin{aligned}
\mathbf h&=\mathbf x+
\operatorname{DropPath}_a\!\left(
\operatorname{Attention}(\operatorname{LN}_1(\mathbf x))
\right),\\
\mathbf y&=\mathbf h+
\operatorname{DropPath}_m\!\left(
\operatorname{MLP}(\operatorname{LN}_2(\mathbf h))
\right).
\end{aligned}
\]

Hai nhánh attention và MLP có thể có **mask riêng** theo mẫu, thậm chí cùng \(p_\ell\) nhưng rút Bernoulli độc lập. Không nên vô tình dùng chung một mask cho cả hai nếu thiết kế đòi hỏi chúng độc lập.

Trong Vision Transformer, đây là một cách dùng DropPath phổ biến. Với mô hình văn bản hoặc âm thanh, cùng nguyên lý áp dụng cho những residual sublayer có tensor shape tương thích.

## 9. Kết hợp với BatchNorm, LayerNorm và residual scaling

Stochastic depth thường xuất hiện bên cạnh kỹ thuật **normalization**, nhưng mỗi kỹ thuật có mục tiêu và trạng thái khác nhau.

### 9.1. BatchNorm cần đặc biệt chú ý

BatchNorm trong **train mode** tính thống kê trên batch/không gian theo định nghĩa của lớp và thường cập nhật running statistics. Điều này tạo ra hai tình huống:

1. **DropPath sau toàn bộ nhánh residual:** chạy `F(x)` trên cả batch, các BatchNorm bên trong nhánh vẫn nhìn thấy dữ liệu và cập nhật thống kê; mask chỉ nhân vào đầu ra nhánh. Đây là cách dễ hiểu trong một triển khai vector hóa, nhưng không bỏ được chi phí tính toán bên trong.
2. **Không chạy nhánh khi mask bằng 0:** BatchNorm bên trong nhánh có thể ít được thực thi hoặc thấy phân phối dữ liệu khác giữa các bước. Running statistics, đặc biệt với những nhánh sâu có tỷ lệ sống thấp, có thể không được ước lượng giống các block luôn hoạt động.

Khi chuyển sang **eval**, BatchNorm dùng trạng thái đã học trong train, còn DropPath không rút mask. Vì vậy, nếu có chênh lệch train/eval bất thường, không nên mặc định lỗi là do stochastic depth; hãy kiểm tra cách đặt mask, thống kê BatchNorm, batch size, momentum BatchNorm và chế độ train/eval.

### 9.2. Pre-norm và post-norm khác nhau

**Pre-norm residual block:**

\[
\mathbf y=\mathbf x+\operatorname{DropPath}
\left(F(\operatorname{LN}(\mathbf x))\right).
\]

Khi bỏ nhánh, \(\mathbf y=\mathbf x\), đúng đường identity.

**Post-norm residual block:**

\[
\mathbf y=\operatorname{LN}\left(
\mathbf x+\operatorname{DropPath}(F(\mathbf x))
\right).
\]

Khi bỏ nhánh, \(\mathbf y=\operatorname{LN}(\mathbf x)\), **không nhất thiết bằng \(\mathbf x\)**. Do đó lời giải thích “block hoàn toàn biến thành identity” chỉ đúng khi không còn phép biến đổi sau phép cộng (hoặc biến đổi đó là identity trong trường hợp đang xét).

Chọn pre-norm/post-norm ảnh hưởng cấu trúc gradient và không thể quy mọi khác biệt thí nghiệm về drop rate.

### 9.3. LayerScale hoặc residual scaling

Một số kiến trúc thêm hệ số học được \(\boldsymbol\gamma\) trên nhánh:

\[
\mathbf y=\mathbf x+
\operatorname{DropPath}\left(
\boldsymbol\gamma\odot F(\mathbf x)
\right).
\]

**LayerScale** là một tên thường gặp cho kỹ thuật nhân hệ số theo kênh của nhánh residual. Cần chú ý thứ tự và cách triển khai: đặt DropPath trước hoặc sau hệ số cố định theo kênh có thể cho cùng kết quả nhân tại một lượt, nhưng nếu có thêm những phép toán hoặc mask phức tạp, phải phân tích lại.

Residual scaling và stochastic depth có thể kết hợp, song cả hai đều tác động đến độ lớn đóng góp của nhánh, nên lịch khởi tạo \(\boldsymbol\gamma\), drop rate và learning rate cần được kiểm tra đồng thời.

## 10. Residual block thay đổi số kênh hoặc độ phân giải

Trong ResNet CNN, một block có thể thay số kênh hoặc stride. Khi đó shortcut thường là phép chiếu:

\[
\mathbf y=P(\mathbf x)+\operatorname{DropPath}(F(\mathbf x)),
\]

với \(P\) là phép chiếu tương thích, chẳng hạn convolution \(1\times1\) có stride phù hợp.

**Không bỏ nhánh \(P\)** nếu nó cần thiết để duy trì shape của tensor. Nếu bỏ nhánh residual, đầu ra vẫn là \(P(\mathbf x)\). Nếu thay vì bỏ \(F\), bạn làm \(\operatorname{DropPath}(P(\mathbf x)+F(\mathbf x))\), cả đường chiếu có thể bị tắt, làm mất đường thông tin dự phòng.

### 10.1. Pseudocode đúng vị trí

~~~python
def forward(self, x):
    shortcut = self.projection(x) if self.projection else x
    residual = self.residual_branch(x)
    return shortcut + self.drop_path(residual)
~~~

Đoạn trên là **pseudocode của một block**, giả định các module đã được khởi tạo và shape hai nhánh tương thích. Nó thể hiện đúng vị trí DropPath, không phải một lớp hoàn chỉnh có thể chạy riêng.

### 10.2. Lưu ý về downsampling

Một downsampling block có thể quan trọng để kết nối các stage. Nếu nhánh residual bị bỏ thường xuyên, shortcut projection vẫn phải cung cấp biểu diễn có ích ở độ phân giải mới. Do đó nên thử nghiệm drop rate riêng cho các block chuyển stage, hoặc loại trừ chúng khỏi stochastic depth nếu kiến trúc đòi hỏi.

## 11. Áp dụng theo dữ liệu và kiến trúc

Stochastic depth là kỹ thuật điều chuẩn ở **cấp kiến trúc**, nên logic tổng quát có thể dùng trong nhiều mạng residual, nhưng **đơn vị mẫu, mask và loss** khác nhau.

| Dữ liệu / kiến trúc | Nhánh residual có thể áp dụng | Điểm cần kiểm tra |
|---|---|---|
| **Ảnh / ResNet** | Nhánh conv-BN-activation trong block residual | Mask \([B,1,1,1]\), shortcut projection, thống kê BatchNorm, số block theo stage. |
| **Ảnh / Vision Transformer** | Nhánh attention và MLP trong block transformer | Mask \([B,1,1]\), lịch tăng rate, LayerNorm và vị trí residual scaling. |
| **Âm thanh** | Nhánh convolution hoặc attention trên spectrogram/chuỗi frame | Padding theo thời gian, pooling đúng mask, độ dài bản ghi và thống kê BatchNorm. |
| **Văn bản** | Nhánh self-attention và feedforward của Transformer | Không dùng mask DropPath thay attention mask hoặc causal mask; loss chỉ tính token hợp lệ. |
| **Chuỗi thời gian** | Residual TCN, attention hoặc block dự báo nhiều tầng | Phân biệt mask theo chuỗi với mask theo bước thời gian; bảo toàn tính nhân quả của dự báo. |
| **Đồ thị / GNN** | Nhánh message passing hoặc biến đổi đặc trưng nút/cạnh | Phân biệt mask theo **nút** và theo **đồ thị**; kích thước đồ thị không đều. |

### 11.1. Đối với chuỗi thời gian

Nếu đầu vào có shape \([B,T,D]\), mask row \([B,1,1]\) giữ/bỏ một nhánh cho **toàn bộ chuỗi của mỗi mẫu**. Nếu dùng mask \([B,T,1]\), mỗi bước thời gian có thể nhận quyết định khác nhau; đó là một cơ chế ngẫu nhiên khác, không còn tương đương với bỏ nhánh cho cả mẫu.

Trong mạng dự báo tự hồi quy, cần kiểm tra việc DropPath có ảnh hưởng đến trạng thái được chia sẻ giữa các bước hay không. Không được làm lộ thông tin tương lai chỉ vì dùng một lớp điều chuẩn.

### 11.2. Đối với graph neural network (GNN)

Dữ liệu GNN thường được lưu dưới dạng **một tensor nút**:

\[
H\in\mathbb R^{N_{\mathrm{nodes}}\times D},
\]

với một vector \(\text{graph\_id}\in\{0,\ldots,G-1\}^{N_{\mathrm{nodes}}}\) chỉ định nút thuộc đồ thị nào. Nếu áp dụng `DropPath(mode="row")` trực tiếp lên \(H\), mỗi **nút** nhận mask riêng, không phải mỗi đồ thị.

Muốn bỏ một nhánh message-passing **theo đồ thị**, cần một mask cho mỗi đồ thị và mở rộng mask tới các nút tương ứng:

~~~python
import torch

# h, residual_h: [N_nodes, D]
# graph_id: [N_nodes], các giá trị nguyên trong [0, num_graphs).
# Những tensor này do pipeline GNN cung cấp; đây là đoạn tích hợp.
keep_prob = 0.8
mask_per_graph = (
    torch.rand(num_graphs, 1, device=h.device) < keep_prob
).to(h.dtype) / keep_prob

mask_per_node = mask_per_graph[graph_id]  # [N_nodes, 1]
out = h + residual_h * mask_per_node
~~~

Đoạn minh họa này chỉ dùng khi huấn luyện; ở eval theo inverted DropPath, đầu ra là `h + residual_h`. Nếu đang dự đoán nút trong **một đồ thị duy nhất**, việc chọn đơn vị stochastic depth cần gắn với định nghĩa mẫu và mục tiêu học, thay vì áp dụng máy móc quy tắc của ảnh.

### 11.3. Ở dữ liệu có số lượng mẫu ít

Stochastic depth làm đường gradient của nhánh thay đổi theo các lượt huấn luyện. Trên tập nhỏ, điều đó có thể giúp tổng quát hóa; nhưng nếu mô hình vốn chưa đủ khả năng khớp train hoặc dữ liệu quá ít để ước lượng BN ổn định, việc bỏ nhiều nhánh có thể làm cả train và validation tệ đi.

Không nên bật stochastic depth chỉ vì mô hình có residual connection. Cần có đối chứng \(p_{\max}=0\) và theo dõi cả **khả năng học train** lẫn **kết quả validation**.

## 12. Thiết kế thí nghiệm so sánh stochastic depth

Một thí nghiệm có giá trị cần trả lời câu hỏi rõ ràng: **bỏ ngẫu nhiên nhánh residual có cải thiện chất lượng tổng quát hóa hoặc độ ổn định trong điều kiện cụ thể hay không?**

### 12.1. Thiết kế ablation tối thiểu

Giả sử có một CNN sâu phân loại ảnh. Có thể thử:

| Run | Cấu hình DropPath | Những yếu tố nên giữ cố định |
|---|---|---|
| A | Không dùng, \(p_{\max}=0\) | Kiến trúc, dữ liệu, preprocessing, split, optimizer và training budget. |
| B | Lịch tuyến tính, \(p_{\max}=0.1\) | Như A; chỉ thay drop rate. |
| C | Lịch tuyến tính, \(p_{\max}=0.2\) | Như A; chỉ thay drop rate. |
| D (tùy chọn) | Dropout phần tử với tỉ lệ đã hiệu chỉnh | Cần ghi rõ đây là kỹ thuật khác, không phải “cùng lượng dropout”. |

Nên chạy nhiều seed và dùng cùng quy tắc chọn checkpoint. Nếu thay learning rate hoặc augmentation để tối ưu từng cấu hình, đó là một **thí nghiệm tuning có nhiều yếu tố thay đổi**, cần báo rõ ngân sách tìm kiếm, không gộp như một ablation chỉ thay DropPath.

### 12.2. Các metric nên ghi

- **Train loss và validation loss** theo bước/epoch, cùng định nghĩa loss.
- **Metric nhiệm vụ:** accuracy, macro-F1, IoU/Dice, WER, MAE hoặc metric GNN phù hợp.
- **Khoảng cách train–validation** để xem dấu hiệu overfitting hay underfitting.
- **Gradient norm** hoặc thống kê theo lớp, tỷ lệ NaN/Inf và thời gian hội tụ.
- **Thời gian mỗi bước, throughput, bộ nhớ đỉnh** để phân biệt regularization với tối ưu chi phí.
- **Tần suất nhánh được giữ** trong train, nếu cần xác nhận cấu hình mask (kỳ vọng gần \(1-p_\ell\) trên nhiều lượt).
- **Seed, phiên bản dữ liệu, batch size, lịch drop rate và checkpoint** để tái lập thí nghiệm.

Đừng kết luận từ một run có seed duy nhất, đặc biệt vì DropPath làm phát sinh thêm ngẫu nhiên trong quá trình huấn luyện.

### 12.3. Diễn giải một vài đường cong

**Trường hợp A — train loss cao hơn, validation metric tốt hơn.** Đây có thể là dấu hiệu regularization hữu ích: mô hình ít khớp dữ liệu train hơn nhưng tổng quát hóa tốt hơn. Cần kiểm chứng qua nhiều seed và tập đánh giá phù hợp.

**Trường hợp B — cả train và validation đều xấu hơn.** Drop rate có thể quá lớn, mô hình quá nông, hoặc lịch huấn luyện chưa phù hợp. Nên thử giảm \(p_{\max}\), xem mức gradient và so cấu hình đối chứng.

**Trường hợp C — train dao động mạnh hoặc có NaN/Inf.** Cần kiểm tra giá trị \(1/(1-p_\ell)\), độ lớn residual, learning rate, mixed precision, chuẩn hóa và các phép toán không ổn định. Không mặc định chỉ cần giảm/drop thêm nhánh để khắc phục.

**Trường hợp D — train và eval khác nhau nhiều.** Cần xác nhận `model.train()`/`model.eval()`, quy ước inverted scaling, BatchNorm running statistics và tính đúng đắn của loss/metric.

### 12.4. Một mẫu báo cáo kết quả

~~~text
Task: image classification (ví dụ minh họa)
Architecture: residual CNN depth = ...
Dataset version / split: ...
Optimizer / schedule: ...
Effective batch size / epochs / seeds: ...
Stochastic depth: row-wise inverted DropPath
Schedule: linear across eligible residual blocks
p_max: 0.0 | 0.1 | 0.2
Normalization: BatchNorm or LayerNorm; placement recorded
Best checkpoint selection: by validation metric
Results: train/val curves, mean ± std across seeds
Cost: samples/s, seconds/epoch, peak memory
Decision: selected configuration, observed tradeoffs, limitations
~~~

Các dấu ba chấm là trường thông tin phải điền từ thí nghiệm thật, không phải kết quả đo đã được thực hiện.

## 13. Các lỗi triển khai thường gặp

| Lỗi / triệu chứng | Hệ quả | Cách kiểm tra |
|---|---|---|
| Áp DropPath lên toàn bộ \(\mathbf x+F(\mathbf x)\) | Có thể tắt luôn shortcut. | Đặt DropPath chỉ trên đầu ra residual, rồi cộng shortcut. |
| Quên `/ keep_prob` trong inverted DropPath | Kỳ vọng đóng góp nhánh khi train thấp hơn eval. | Chọn và ghi rõ quy ước scaling; kiểm tra ví dụ một chiều. |
| Chia khi eval thêm một lần | Eval bị tăng độ lớn nhánh so với thiết kế. | Inverted DropPath phải trả `x` nguyên dạng trong eval. |
| Đặt \(p=1\) khi dùng \((m/s)\) | Mẫu số bằng 0. | Bắt buộc \(0\le p<1\) hoặc định nghĩa kiến trúc riêng. |
| Mask được lấy cho từng phần tử thay vì từng nhánh | Hành vi giống Dropout phần tử, không phải stochastic depth row. | Kiểm tra mask \([B,1,\ldots,1]\) theo mẫu. |
| Muốn bỏ theo đồ thị nhưng dùng row trên nút GNN | Mỗi nút bị bỏ độc lập. | Tạo mask theo graph ID rồi broadcast tới nút. |
| Xem số nhánh bị bỏ là số FLOPs chắc chắn đã tiết kiệm | Ước lượng tốc độ sai vì `F(x)` vẫn được tính. | Benchmark runtime và kiểm tra vị trí lấy mask. |
| BatchNorm hoạt động khác khi bỏ nhánh | Running statistics không tương thích với eval. | Theo dõi trạng thái BN và cách nhánh được thực thi. |
| Chỉ thử \(p_{\max}\) lớn trên mạng nông | Dễ underfitting. | Thử đối chứng \(p=0\), các mức thấp và theo dõi train loss. |
| Nhầm mask DropPath với attention/padding mask | Mô hình có thể tính sai token hoặc thông tin tương lai. | Giữ attention/padding/causal mask theo nhiệm vụ, tách khỏi DropPath. |
| Dùng cùng mask cho attention và MLP ngoài ý định | Hai nhánh bị tương quan không mong muốn. | Xác nhận mỗi phép gọi rút mask độc lập nếu yêu cầu. |
| Không cố định seed/version khi so các run | Khó quy khác biệt metric về DropPath. | Dùng cùng split/khởi tạo và nhiều seed; lưu cấu hình. |
| Tăng drop rate nhưng không kiểm tra gradient | Có thể gặp gradient quá nhiễu hoặc thiếu đóng góp ở nhánh sâu. | Theo dõi gradient, loss, thời gian hội tụ và kiểm thử số học. |

## 14. Bài tập thực hành

**Bài 1 — Kỳ vọng một residual block.** Cho \(x=2\), \(F(x)=3\), \(p=0.25\) trong inverted DropPath. Tính đầu ra khi bỏ nhánh, khi giữ nhánh, kỳ vọng của đầu ra và đầu ra eval. Giải thích điều kiện khiến kỳ vọng khớp.

**Bài 2 — Gradient khi bỏ nhánh.** Với \(y=x+(m/s)F(x;\theta)\), hãy viết công thức đạo hàm theo \(x\) và \(\theta\) với một mask cố định. Nếu \(m=0\) và shortcut là identity, gradient theo đầu vào còn những thành phần nào?

**Bài 3 — Lịch theo độ sâu.** Một mạng có 4 block và \(p_{\max}=0.3\), dùng \(p_\ell=p_{\max}(\ell-1)/(L-1)\). Tính bốn giá trị \(p_\ell\), xác suất sống và kỳ vọng số nhánh đang hoạt động.

**Bài 4 — Shape mask.** Cho output residual từ CNN có shape \([16,64,32,32]\), output Transformer có shape \([8,128,256]\). Nếu muốn một mask theo mẫu, hãy nêu shape mask cho từng tensor. Nếu dùng mask chung toàn batch, shape là gì?

**Bài 5 — Pre-norm và post-norm.** So sánh \(y=x+\operatorname{DropPath}(F(\operatorname{LN}(x)))\) và \(y=\operatorname{LN}(x+\operatorname{DropPath}(F(x)))\). Khi nhánh residual bị bỏ, đầu ra của mỗi biểu thức là gì? Biểu thức nào trở thành identity với giả định shortcut đúng là \(x\)?

**Bài 6 — Thí nghiệm và kết luận.** Bạn so sánh ResNet không DropPath với ResNet dùng \(p_{\max}=0.2\). Run có DropPath đạt validation accuracy cao hơn ở một seed nhưng train accuracy thấp hơn. Có thể kết luận kỹ thuật luôn giúp tổng quát hóa tốt hơn không? Cần thêm kiểm chứng nào?

**Bài 7 — BatchNorm và hiệu năng.** Nếu implementation tính `residual = branch(x)` rồi mới nhân DropPath, việc mask một nửa nhánh theo mẫu có chắc giảm một nửa FLOPs của nhánh không? Vì sao? Running statistics của BatchNorm trong `branch` có còn được cập nhật không khi model ở train mode?

**Bài 8 — Stochastic depth trên GNN.** Tensor đặc trưng nút có shape \([N,D]\), một minibatch chứa 3 đồ thị được ghép chung. Vì sao mask row \([N,1]\) chưa phải mask theo từng đồ thị? Hãy nêu cách tạo mask đúng nếu cần bỏ nhánh message-passing theo graph ID.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(s=0.75\). Bỏ nhánh: \(y=2\). Giữ nhánh: \(y=2+3/0.75=6\). Kỳ vọng \(0.25\cdot2+0.75\cdot6=5\). Eval \(y=2+3=5\). Sự khớp này là kỳ vọng có điều kiện của **một nhánh cố định** và mask độc lập, không bảo đảm toàn mạng phi tuyến có cùng kỳ vọng.
2. \(\nabla_xL=(I+(m/s)J_F)^\top\nabla_yL\); \(\nabla_\theta L=(m/s)(\partial F/\partial\theta)^\top\nabla_yL\). Khi \(m=0\), nhánh \(F\) không đóng góp gradient cho mẫu; \(\nabla_xL=\nabla_yL\) qua identity shortcut.
3. \(p=(0,0.1,0.2,0.3)\), \(s=(1,0.9,0.8,0.7)\); kỳ vọng số nhánh hoạt động \(=1+0.9+0.8+0.7=3.4\).
4. CNN row mask \([16,1,1,1]\), Transformer row mask \([8,1,1]\). Batch-wise mask tương ứng \([1,1,1,1]\) và \([1,1,1]\).
5. Pre-norm cho \(y=x\) khi bỏ nhánh, đúng identity. Post-norm cho \(y=\operatorname{LN}(x)\), thường khác \(x\).
6. Chưa đủ. Cần cùng dữ liệu, split, kiến trúc, optimizer, ngân sách, checkpoint selection và nhiều seed; kiểm tra độ phân tán metric, validation loss, train loss và chất lượng trên tập test khi đã chốt cấu hình.
7. Không chắc, vì `branch(x)` vẫn được tính cho mọi mẫu trước khi mask. Nếu BatchNorm trong branch đang train, forward của nó vẫn chạy và running statistics vẫn được cập nhật.
8. Row mask \([N,1]\) cho từng nút một quyết định, còn mục tiêu là một quyết định cho mỗi trong 3 đồ thị. Tạo mask \([3,1]\), chia theo \(s\), rồi lập `mask_per_graph[graph_id]` thành \([N,1]\) để tất cả nút cùng đồ thị dùng chung mask.

</details>

## Tổng kết kiến thức cần nhớ

- **Residual connection** giữ shortcut \(\mathbf x\), cho phép bỏ nhánh residual mà không cắt toàn bộ đường truyền dữ liệu trong block có shortcut identity.
- **Stochastic depth** bỏ ngẫu nhiên **cả nhánh residual** khi train; inverted DropPath dùng \(\mathbf y=\mathbf x+(m/(1-p))F(\mathbf x)\) với \(p<1\), eval giữ đầy đủ nhánh mà không nhân/chia thêm.
- **Kỳ vọng một block** được giữ nếu mask Bernoulli độc lập và scaling đúng; **phương sai tăng** khi drop rate tăng, nên lựa chọn quá cao có thể gây mất ổn định.
- **Mask theo mẫu** có shape \([B,1,\ldots,1]\); mask chung minibatch hoặc mask theo graph ID là những thiết kế khác cần ghi rõ.
- **LayerNorm, BatchNorm, pre/post-norm, projection shortcut và residual scaling** có thể làm thay đổi cách hiểu “nhánh bị bỏ”; cần đặt DropPath đúng chỗ trong đồ thị tính toán.
- **Stochastic depth không chắc tiết kiệm tính toán** trong implementation tính nhánh trước rồi nhân mask. Muốn kết luận về tốc độ phải đo FLOPs/runtime và cách nhánh được thực thi.
- Hiệu quả điều chuẩn phải được **đánh giá thực nghiệm** với đối chứng không dùng DropPath, lịch drop rate rõ ràng, metric phù hợp và nhiều seed.
