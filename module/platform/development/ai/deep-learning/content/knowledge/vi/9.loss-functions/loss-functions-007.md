# Contrastive loss, triplet loss và học khoảng cách

## 1. Học khoảng cách giải quyết bài toán gì?

Trong phân loại thông thường, mạng nơ-ron học ánh xạ đầu vào thành điểm số cho một số lớp đã biết. Với **học khoảng cách** (*metric learning*), mạng học một **biểu diễn dạng vector** (*embedding*) sao cho những đối tượng có quan hệ mong muốn nằm gần nhau và những đối tượng khác biệt nằm xa nhau theo một phép đo đã chọn.

Ví dụ, nếu một hệ thống cần tìm ảnh sản phẩm giống ảnh truy vấn, xác minh hai đoạn âm thanh có thuộc cùng người nói, tìm văn bản cùng ý nghĩa hoặc phát hiện thiết bị có chuỗi tín hiệu tương tự, mô hình có thể tạo embedding rồi so sánh **khoảng cách** hoặc **độ tương đồng**. Cách tiếp cận này cũng xuất hiện trong phân tích đồ thị, nơi các đỉnh hoặc đồ thị có quan hệ được học thành biểu diễn gần nhau.

Trong module **AI_DEEP_LEARNING**, mục tiêu là **thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời **so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm**. Contrastive loss và triplet loss là những công cụ quan trọng để học biểu diễn có ý nghĩa cho nhiệm vụ truy xuất, xác minh, phân cụm hoặc chuyển giao. Tuy nhiên, **loss thấp trên tập train chưa chứng minh embedding tốt**: cần đánh giá trên truy vấn, nhóm và phân phối dữ liệu độc lập.

### 1.1. Các thành phần của một hệ thống metric learning

Ký hiệu một **encoder** có tham số \(\theta\):

\[
z=f_\theta(x)\in\mathbb{R}^{d},
\]

trong đó \(x\) là ảnh, đoạn âm thanh, văn bản, cửa sổ tín hiệu hoặc đối tượng đồ thị; \(z\) là embedding chiều \(d\). Trong nhiều thiết kế, sau encoder có một **projection head** \(g_\psi\):

\[
h=f_\theta(x),\qquad z=g_\psi(h).
\]

Loss metric có thể tính trên \(z\), trong khi \(h\) được dùng để truy xuất hoặc phân loại khi triển khai. Việc sử dụng \(h\) hay \(z\) phải được chọn và kiểm chứng trên validation; không có quy tắc bắt buộc rằng một trong hai luôn tốt hơn.

Các mẫu có thể mang quan hệ:

- **Positive pair:** hai đối tượng được coi là tương tự theo nhiệm vụ, ví dụ hai ảnh cùng một sản phẩm, hai góc nhìn tăng cường của cùng ảnh, hoặc hai câu diễn đạt cùng một nội dung.
- **Negative pair:** hai đối tượng không thỏa quan hệ positive được định nghĩa, ví dụ hai người nói khác nhau trong tác vụ xác minh người nói.
- **Triplet \((a,p,n)\):** một mẫu **anchor** \(a\), một **positive** \(p\) và một **negative** \(n\).

Nhãn positive/negative phụ thuộc bài toán, **không phải thuộc tính tuyệt đối của dữ liệu**. Hai ảnh cùng lớp “ô tô” có thể là positive khi học nhóm phương tiện, nhưng là negative khi cần nhận diện **chiếc xe cụ thể**. Nếu định nghĩa sai quan hệ, mô hình có thể học khoảng cách rất nhất quán nhưng phục vụ sai mục tiêu.

```mermaid
flowchart LR
    A["Anchor x_a"] --> EA["Encoder dùng chung f"]
    P["Positive x_p"] --> EP["Encoder dùng chung f"]
    N["Negative x_n"] --> EN["Encoder dùng chung f"]
    EA --> ZA["Embedding z_a"]
    EP --> ZP["Embedding z_p"]
    EN --> ZN["Embedding z_n"]
    ZA --> L["Loss học khoảng cách"]
    ZP --> L
    ZN --> L
    L --> U["Cập nhật tham số encoder dùng chung"]
```

Ba nhánh encoder trong sơ đồ **dùng chung một bộ tham số**. Nếu triển khai ba mạng có trọng số riêng mà không thiết kế rõ mục đích, chúng có thể tạo những không gian embedding không tương thích.

## 2. Định nghĩa khoảng cách và độ tương đồng

### 2.1. Euclidean distance và khoảng cách bình phương

Với hai vector \(u,v\in\mathbb{R}^{d}\), khoảng cách Euclid:

\[
\boxed{d_2(u,v)=\|u-v\|_2
=\sqrt{\sum_{k=1}^{d}(u_k-v_k)^2}.}
\]

Khoảng cách Euclid **bình phương**:

\[
\boxed{d_2^2(u,v)=\sum_{k=1}^{d}(u_k-v_k)^2.}
\]

Hai đại lượng có cùng thứ tự xếp hạng theo khoảng cách đối với một tập vector cố định, nhưng **khác độ lớn, đơn vị, đạo hàm và cách đặt margin**. Ví dụ \(d_2=0{,}5\) thì \(d_2^2=0{,}25\). Không được lấy margin thiết kế cho \(d_2\) rồi đưa nguyên vào công thức dùng \(d_2^2\) mà không kiểm chứng.

### 2.2. Cosine similarity và chuẩn hóa L2

**Cosine similarity**:

\[
\boxed{s_{\cos}(u,v)=
\frac{u^\top v}{\|u\|_2\|v\|_2}},
\]

với điều kiện hai vector khác 0. Nếu \(u,v\) đều được chuẩn hóa L2 thành \(\hat u=u/\|u\|_2\), \(\hat v=v/\|v\|_2\):

\[
s_{\cos}(u,v)=\hat u^\top\hat v,\qquad
\boxed{\|\hat u-\hat v\|_2^2=2-2s_{\cos}(u,v).}
\]

Với embedding đơn vị, cosine similarity nằm trong \([-1,1]\); khoảng cách Euclid bình phương nằm trong \([0,4]\). Hai phép đo có quan hệ đơn điệu trong trường hợp này, nên cho cùng thứ tự hàng xóm gần nhất nếu không có các yếu tố khác.

| Vector chuẩn hóa | So với \(a=(1,0)\) | Cosine similarity | Euclid bình phương |
| --- | --- | ---: | ---: |
| \(p=(1,0)\) | Trùng hướng | 1 | 0 |
| \(n=(0,1)\) | Vuông góc | 0 | 2 |
| \(r=(-1,0)\) | Ngược hướng | -1 | 4 |

**Vì sao thường chuẩn hóa embedding?** Nếu không chuẩn hóa, mô hình có thể tăng độ lớn vector để làm lớn khoảng cách giữa các lớp mà không cải thiện tương ứng cấu trúc góc. Chuẩn hóa L2 cố định độ dài, giúp margin và cosine dễ diễn giải hơn. Tuy nhiên, trong những bài toán mà **độ lớn** embedding mang thông tin cần thiết, chuẩn hóa cũng có thể làm mất thông tin; phải thử nghiệm trên validation.

Để tránh chia cho 0, `torch.nn.functional.normalize` dùng tham số `eps`. Chuẩn hóa một vector 0 không tạo ra phương hướng có ý nghĩa; cần quan sát chuẩn embedding trong quá trình huấn luyện.

### 2.3. “Học khoảng cách” có nhất thiết học một metric toán học không?

Thường ta học **biểu diễn** \(f_\theta(x)\), rồi áp dụng khoảng cách cố định trong không gian embedding. Một lựa chọn khác là học phép biến đổi khoảng cách:

\[
d_M(x,y)=\sqrt{(x-y)^\top M(x-y)},
\]

với ma trận \(M\) nửa xác định dương (*positive semidefinite*), ví dụ \(M=A^\top A\). Khi đó \(d_M(x,y)=\|A(x-y)\|_2\). Nếu \(M\) chỉ nửa xác định dương chứ không xác định dương, những điểm khác nhau vẫn có thể có khoảng cách 0, nên đây có thể chỉ là **pseudometric**.

Trong học sâu, tên gọi “metric learning” được dùng khá rộng cho cả mục tiêu dựa trên similarity. Không phải mọi hàm điểm do mạng học được đều thỏa các tiên đề metric như đối xứng hoặc bất đẳng thức tam giác. Khi đánh giá, cần ghi chính xác **score nào được dùng để tìm hàng xóm, score nào được dùng để đặt ngưỡng**.

## 3. Contrastive loss theo cặp (pairwise contrastive loss)

### 3.1. Công thức và ý nghĩa

Với hai embedding \(z_i,z_j\), đặt \(d_{ij}=\|z_i-z_j\|_2\) và nhãn cặp:

\[
y_{ij}=
\begin{cases}
1,&\text{positive (tương tự)},\\
0,&\text{negative (không tương tự)}.
\end{cases}
\]

Một dạng **pairwise contrastive loss** phổ biến là:

\[
\boxed{
\mathcal L_{\mathrm{pair}}(i,j)
=y_{ij}d_{ij}^{2}
+(1-y_{ij})[\max(0,m-d_{ij})]^2,
}
\]

trong đó \(m>0\) là **margin** trên khoảng cách Euclid \(d_{ij}\).

- Nếu cặp là **positive**, loss bằng \(d_{ij}^{2}\): mô hình được khuyến khích kéo hai vector về gần nhau.
- Nếu cặp là **negative** và \(d_{ij}<m\), loss bằng \((m-d_{ij})^2\): mô hình được khuyến khích đẩy hai vector ra ít nhất đến margin.
- Nếu cặp là **negative** và \(d_{ij}\geq m\), loss bằng 0: cặp đó không còn tạo lực đẩy theo công thức này.

Một số tài liệu dùng hệ số \(1/2\), dùng quy ước **\(y=0\) là positive**, hoặc đặt margin trên **khoảng cách bình phương**. Đây là các phiên bản khác nhau. Khi đọc mã nguồn phải kiểm tra quy ước nhãn, định nghĩa distance và phép reduction trước khi so sánh giá trị loss.

### 3.2. Ví dụ tính tay

Giả sử margin \(m=1\):

| Loại cặp | Khoảng cách \(d\) | Loss | Diễn giải |
| --- | ---: | ---: | --- |
| Positive | 0,4 | \(0{,}4^2=0{,}16\) | Kéo gần |
| Positive | 0,9 | \(0{,}9^2=0{,}81\) | Phạt mạnh hơn vì xa |
| Negative | 0,6 | \((1-0{,}6)^2=0{,}16\) | Đẩy xa |
| Negative | 1,2 | \(0\) | Đã ngoài margin |

Với loss trung bình trên batch \(N_p\) cặp:

\[
\mathcal L_{\mathrm{batch}}
=\frac{1}{N_p}\sum_{(i,j)\in\mathcal B}\mathcal L_{\mathrm{pair}}(i,j).
\]

Nếu batch có rất nhiều negative dễ dàng ở ngoài margin, loss trung bình có thể nhỏ dù mô hình chưa học cách phân biệt những negative khó. **Cách lấy cặp là một phần của phương pháp tối ưu**, không chỉ là khâu chuẩn bị dữ liệu.

### 3.3. Hướng gradient

Với cặp positive, lấy đạo hàm theo \(u=z_i\):

\[
\frac{\partial \mathcal L_{+}}{\partial u}=2(u-v).
\]

Gradient descent cập nhật \(u\) theo hướng gần \(v\) hơn (khi các nhánh và tham số khác được giữ cố định để hình dung).

Với cặp negative có \(0<d=\|u-v\|_2<m\):

\[
\frac{\partial \mathcal L_{-}}{\partial u}
=-2(m-d)\frac{u-v}{d}.
\]

Gradient descent đẩy \(u\) ra xa \(v\). Tại \(d=0\), công thức đạo hàm theo hướng trên **không xác định**; việc dùng chuẩn vector, số \(\varepsilon\), hoặc cách cài đặt đặc biệt quyết định gradient số. Cặp negative trùng embedding hoàn toàn có thể khó tách nếu gradient được chọn bằng 0; điều này là một lý do cần xem xét khởi tạo, mining và lựa chọn loss.

### 3.4. PyTorch: tự cài đặt loss theo cặp

Ví dụ dưới đây dùng **quy ước \(1=\) positive**, margin đặt trên **khoảng cách Euclid không bình phương**. Mã chạy trên CPU và cho phép autograd tính đạo hàm:

```python
import torch
import torch.nn.functional as F


def pair_contrastive_loss(
    z_left: torch.Tensor,
    z_right: torch.Tensor,
    is_positive: torch.Tensor,
    margin: float = 1.0,
) -> torch.Tensor:
    if z_left.shape != z_right.shape:
        raise ValueError("Hai tensor embedding phải cùng shape")
    if margin <= 0:
        raise ValueError("margin phải dương")

    d = torch.linalg.vector_norm(z_left - z_right, dim=-1)
    y = is_positive.to(device=d.device, dtype=d.dtype)
    if y.shape != d.shape:
        raise ValueError("Nhãn cặp phải có shape [batch]")

    positive_term = y * d.square()
    negative_term = (1.0 - y) * F.relu(margin - d).square()
    return (positive_term + negative_term).mean()


z_a = torch.tensor([[0.0, 0.0], [0.0, 0.0]],
                   requires_grad=True)
z_b = torch.tensor([[0.4, 0.0], [0.6, 0.0]])
pair_labels = torch.tensor([1, 0])  # positive; negative

loss = pair_contrastive_loss(z_a, z_b, pair_labels, margin=1.0)
assert torch.allclose(loss.detach(), torch.tensor(0.16))
loss.backward()
print("Loss:", loss.item())
print("Gradient shape:", z_a.grad.shape)
```

Đối với mô hình thực, `z_a` và `z_b` được tạo bằng **cùng encoder có tham số học được**. Nhãn `is_positive` phải được suy ra từ quan hệ đúng trong **tập train**. Nếu muốn embedding đơn vị, chuẩn hóa trước khi gọi loss và hiệu chỉnh margin tương ứng với miền khoảng cách sau chuẩn hóa.

## 4. Triplet loss: học thứ tự tương đối

### 4.1. Công thức

Một bộ ba có anchor \(a\), positive \(p\), negative \(n\). Mục tiêu không nhất thiết kéo \(a\) trùng \(p\), mà yêu cầu:

\[
d(a,p)+m\leq d(a,n)
\]

với margin \(m>0\). Dạng dùng **khoảng cách Euclid**:

\[
\boxed{
\mathcal L_{\mathrm{triplet}}
=\max\bigl(0,d(a,p)-d(a,n)+m\bigr).
}
\]

Một dạng khác sử dụng **khoảng cách bình phương**:

\[
\boxed{
\mathcal L_{\mathrm{triplet,sq}}
=\max\bigl(0,d^2(a,p)-d^2(a,n)+m\bigr).
}
\]

Hai công thức **không tương đương** khi giữ nguyên margin: đạo hàm, thang đo và tập triplet thỏa ràng buộc có thể khác. Trong PyTorch, `torch.nn.TripletMarginLoss` mặc định sử dụng khoảng cách \(p\)-norm (thường \(p=2\)), **không phải khoảng cách bình phương**. Phải phân biệt khi so sánh với mã tự viết.

### 4.2. Ví dụ tính tay với triplet

Giả sử \(a=(0,0)\), \(p=(1,0)\), \(n=(0,0{,}6)\) và \(m=1\).

Khoảng cách Euclid:

\[
d(a,p)=1,\qquad d(a,n)=0{,}6.
\]

Triplet loss không bình phương:

\[
\mathcal L=\max(0,1-0{,}6+1)=1{,}4.
\]

Nếu dùng khoảng cách bình phương:

\[
\mathcal L_{\mathrm{sq}}
=\max(0,1^2-0{,}6^2+1)
=\boxed{1{,}64}.
\]

Với một negative khác \(n'=(0,3)\), công thức không bình phương cho \(\max(0,1-3+1)=0\), tức triplet đã đáp ứng margin. Cách học này nhấn mạnh **thứ tự khoảng cách của hai quan hệ**, thường phù hợp cho retrieval hoặc ranking.

### 4.3. Ba mức độ khó của triplet

Xét công thức không bình phương với \(d_{ap}=d(a,p)\), \(d_{an}=d(a,n)\):

| Loại | Điều kiện thường dùng | Ý nghĩa |
| --- | --- | --- |
| **Easy** | \(d_{an}\geq d_{ap}+m\) | Loss bằng 0, ít tín hiệu huấn luyện |
| **Semi-hard** | \(d_{ap}<d_{an}<d_{ap}+m\) | Negative xa hơn positive nhưng chưa đủ margin |
| **Hard** | \(d_{an}\leq d_{ap}\) | Negative gần bằng hoặc gần hơn positive |

Với **triplet dùng khoảng cách bình phương**, điều kiện so sánh margin phải đặt lên \(d^2\). Việc lấy negative khó quá sớm có thể làm huấn luyện bất ổn hoặc đẩy xa những mẫu bị gán nhãn sai; chiến lược *semi-hard mining* thường giúp cung cấp tín hiệu có ý nghĩa mà ít bị chi phối bởi những cực trị.

### 4.4. PyTorch: triplet dùng khoảng cách và phiên bản bình phương

```python
import torch
import torch.nn.functional as F

anchor = torch.tensor([[0.0, 0.0], [0.0, 0.0]],
                      requires_grad=True)
positive = torch.tensor([[1.0, 0.0], [0.5, 0.0]])
negative = torch.tensor([[0.0, 0.6], [0.0, 2.0]])

# Công thức dùng khoảng cách Euclid, giống ý nghĩa TripletMarginLoss.
euclidean_loss = F.triplet_margin_loss(
    anchor, positive, negative, margin=1.0, p=2,
    reduction="none",
)
print("Triplet Euclidean per sample:", euclidean_loss)

# Công thức khác: hiệu hai khoảng cách bình phương.
dist_ap_sq = (anchor - positive).square().sum(dim=-1)
dist_an_sq = (anchor - negative).square().sum(dim=-1)
squared_loss = F.relu(dist_ap_sq - dist_an_sq + 1.0)
print("Triplet squared per sample:", squared_loss)

assert torch.allclose(
    squared_loss.detach(), torch.tensor([1.64, 0.0])
)
squared_loss.mean().backward()
assert anchor.grad is not None
```

`F.triplet_margin_loss` dùng khoảng cách có cách xử lý ổn định số bên trong; các giá trị có thể chênh rất nhỏ so với tính tay do tham số `eps`. Với dữ liệu có nhiều lớp, triplet cần được xây từ các mẫu **thuộc đúng lớp/đúng thực thể** trong train và có số lượng positive/negative đủ lớn.

## 5. Contrastive learning theo batch: InfoNCE và NT-Xent

### 5.1. Vì sao có nhiều loại “contrastive loss”?

Trong tài liệu học sâu, “contrastive loss” có thể chỉ:

1. **Pairwise contrastive loss** ở mục 3, tính từng cặp bằng khoảng cách và margin.
2. **InfoNCE/NT-Xent**, sử dụng *softmax* trên một positive và nhiều negative cho mỗi anchor.
3. **Supervised contrastive loss**, cho phép **nhiều positive** của một anchor dựa trên nhãn lớp hoặc quan hệ xác định.

Các phương pháp cùng học biểu diễn bằng đối chiếu nhưng **không dùng cùng công thức**, nên không thể so loss số học trực tiếp mà bỏ qua định nghĩa mục tiêu, batch và nhiệt độ.

### 5.2. InfoNCE

Cho anchor \(z_i\), một positive \(z_i^+\) và tập ứng viên \(C_i\) chứa positive cùng các negative. Với hàm độ tương đồng \(s(\cdot,\cdot)\) và **temperature** \(\tau>0\):

\[
\boxed{
\ell_i=-\ln
\frac{\exp\left(s(z_i,z_i^+)/\tau\right)}
{\sum_{z_k\in C_i}
\exp\left(s(z_i,z_k)/\tau\right)}.
}
\]

Với embedding chuẩn hóa L2, thường chọn \(s(u,v)=u^\top v\), tức cosine similarity. Loss có dạng cross-entropy: mô hình phải gán điểm tương đồng lớn hơn cho **positive thật** so với các ứng viên còn lại.

Ví dụ có chỉ **một positive và một negative**, với \(s_+=0{,}8\), \(s_-=0{,}5\), \(\tau=0{,}1\):

\[
\begin{aligned}
\ell
&=-\ln\frac{e^{8}}{e^{8}+e^{5}}\\
&=\ln(1+e^{-3})
\approx\boxed{0{,}0486\text{ nat}}.
\end{aligned}
\]

Nếu giữ nguyên similarity nhưng tăng \(\tau\) lên \(0{,}5\):

\[
\ell=\ln(1+e^{-0{,}6})\approx0{,}4375\text{ nat}.
\]

Temperature thay đổi độ sắc của softmax và độ lớn/phân bố gradient. **Không thể so sánh trực tiếp giá trị loss giữa hai nhiệt độ để kết luận cấu hình nào học embedding tốt hơn**; cần đánh giá trên tập validation bằng metric của nhiệm vụ.

### 5.3. NT-Xent với hai góc nhìn trên mỗi mẫu

Một thiết lập phổ biến tạo hai góc nhìn tăng cường của mỗi mẫu gốc. Với \(B\) mẫu gốc, ta có **\(2B\) embedding**. Mỗi embedding là anchor có **một positive** (góc nhìn còn lại của cùng mẫu) và \(2B-2\) negative nếu các mẫu gốc khác được coi là khác nhau.

Trong mẫu số, anchor **không so với chính nó**; positive **có** nằm trong mẫu số. Loss thường tính cho cả \(2B\) anchor rồi lấy trung bình. Dạng *normalized temperature-scaled cross-entropy* (NT-Xent) dùng cosine similarity giữa embedding chuẩn hóa.

Ví dụ với \(B=3\), có 6 embedding. Mỗi anchor so với 5 ứng viên khác chính nó: **1 positive và 4 negative**. Không được đưa self-similarity vào mẫu số vì nó thường đạt điểm rất cao và làm sai định nghĩa loss.

### 5.4. PyTorch: NT-Xent dạng ổn định số

Ví dụ sau đặt hai tập góc nhìn theo thứ tự `[view_1_0,...,view_1_(B-1),view_2_0,...,view_2_(B-1)]`:

```python
import torch
import torch.nn.functional as F


def nt_xent_loss(
    view_1: torch.Tensor,
    view_2: torch.Tensor,
    temperature: float = 0.2,
) -> torch.Tensor:
    if view_1.shape != view_2.shape or view_1.ndim != 2:
        raise ValueError("Hai góc nhìn phải có cùng shape [B, D]")
    batch_size = view_1.shape[0]
    if batch_size < 2:
        raise ValueError("Cần ít nhất 2 mẫu gốc để có negative")
    if temperature <= 0:
        raise ValueError("temperature phải dương")

    z = torch.cat([view_1, view_2], dim=0)
    z = F.normalize(z.float(), p=2, dim=1)
    logits = (z @ z.T) / temperature       # [2B, 2B]

    # Bỏ self-similarity; positive vẫn là ứng viên hợp lệ.
    self_mask = torch.eye(
        2 * batch_size, dtype=torch.bool, device=z.device
    )
    logits = logits.masked_fill(self_mask, float("-inf"))

    index = torch.arange(2 * batch_size, device=z.device)
    target = (index + batch_size) % (2 * batch_size)
    return F.cross_entropy(logits, target)


z1 = torch.tensor(
    [[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0]],
    requires_grad=True,
)
z2 = torch.tensor(
    [[0.9, 0.1], [-0.1, 0.9], [-0.8, -0.2]]
)
loss = nt_xent_loss(z1, z2, temperature=0.2)
loss.backward()
print("NT-Xent:", loss.item())
assert torch.isfinite(loss)
assert z1.grad is not None
```

`F.cross_entropy` dùng kỹ thuật log-sum-exp ổn định số; không cần tự tính `torch.exp` rồi chia các số rất lớn. `z.float()` giúp tính similarity với float32 nếu encoder trả half precision; trong huấn luyện mixed precision cần kiểm tra toàn bộ đường tính để bảo đảm ổn định.

Chi phí ma trận similarity \([2B,2B]\) tăng theo \(\mathcal{O}(B^2)\) phần tử. Với batch rất lớn hoặc dữ liệu phân tán nhiều GPU, việc gom embedding giữa thiết bị cần thiết kế rõ cách trao đổi, giữ gradient, mask và loại trừ self; không thể chỉ tăng batch size mà bỏ qua VRAM và truyền dữ liệu.

### 5.5. Supervised contrastive loss

Khi có nhãn lớp đáng tin cậy, một anchor có thể có **nhiều positive** khác nhau trong batch. Với \(P(i)\) là tập positive của anchor \(i\), một công thức thường gặp:

\[
\boxed{
\ell_i=
-\frac{1}{|P(i)|}
\sum_{p\in P(i)}
\ln
\frac{\exp(s(z_i,z_p)/\tau)}
{\sum_{a\neq i}\exp(s(z_i,z_a)/\tau)}.
}
\]

Chỉ tính cho những anchor có ít nhất một positive. Nếu một lớp chỉ xuất hiện một mẫu trong batch, anchor lớp đó không có positive và phải có chính sách rõ (bỏ qua, thay sampler hoặc dùng nguồn positive khác).

Đây là một mục tiêu có giám sát; **chỉ dùng nhãn train** để xác định positive/negative. Nhãn lớp có thể quá thô cho tác vụ nhận diện cá thể: hai đối tượng cùng lớp lớn chưa chắc nên nằm sát nhau nếu nhiệm vụ là phân biệt hai cá thể.

## 6. Lấy mẫu và mining: chọn cặp/bộ ba quyết định tín hiệu học

### 6.1. Vì sao mọi cặp không có giá trị như nhau?

Với \(N\) mẫu, số cặp không thứ tự có thể lên tới \(N(N-1)/2\), còn số bộ ba hợp lệ có thể tăng rất nhanh theo số mẫu và quan hệ positive/negative. Liệt kê mọi cặp/triplet thường quá tốn bộ nhớ, thời gian, đồng thời nhiều cặp **dễ** có loss bằng 0.

Mục tiêu của **pair/triplet mining** là chọn ví dụ tạo tín hiệu học hữu ích. Cách lấy mẫu có thể quan trọng không kém công thức loss.

| Cách chọn | Nguyên tắc | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Random | Lấy ngẫu nhiên positive/negative hợp lệ | Dễ cài, baseline tốt | Nhiều negative dễ, loss về 0 sớm |
| Hard negative | Chọn negative gần anchor nhất | Tín hiệu phân biệt mạnh | Dễ chọn nhầm nhãn, ngoại lai; tối ưu bất ổn |
| Semi-hard negative | Negative xa hơn positive nhưng chưa đủ margin | Tập trung vào ví dụ chưa đạt yêu cầu | Có thể thiếu ví dụ phù hợp trong batch |
| Batch-hard | Chọn positive xa nhất và negative gần nhất trong mỗi batch | Khai thác thông tin của batch | Nhạy với một mẫu nhiễu hoặc nhãn sai |
| Distance-weighted / curriculum | Điều chỉnh độ khó theo phân bố khoảng cách hoặc tiến trình | Giảm phụ thuộc vào các cực trị | Thêm siêu tham số, cần kiểm chứng |

**False negative** là mẫu được coi là negative nhưng thực ra có quan hệ tương đồng theo nhiệm vụ. Ví dụ, trong NT-Xent tự giám sát, hai ảnh khác nhau có thể cùng một sản phẩm; nếu coi chúng là negative, mô hình bị đẩy xa khỏi nhau. Cần cân nhắc nhãn có giám sát, nhiều positive, kiểm tra near-duplicate hoặc phương pháp giảm ảnh hưởng false negative.

**False positive** cũng gây hại: nếu augmentation làm thay đổi nhãn thật (chẳng hạn biến đổi âm thanh làm đổi thông tin cần nhận diện, hoặc crop mất hoàn toàn vật thể), ta đang buộc hai embedding không còn thực sự tương đương phải nằm gần nhau.

### 6.2. Batch cần đủ ví dụ của các lớp

Nếu dùng triplet theo nhãn lớp, batch gồm toàn bộ mẫu của **một lớp** sẽ không có negative; batch có **một mẫu mỗi lớp** lại không có positive khác anchor. Một cách lấy batch phổ biến là chọn \(P\) lớp, mỗi lớp \(K\geq2\) mẫu, sao cho \(B=P\times K\). Số lớp và mẫu mỗi lớp là siêu tham số cần phù hợp với độ đa dạng dữ liệu và giới hạn bộ nhớ.

Khi dữ liệu mất cân bằng, việc lấy mẫu quá nhiều từ lớp hiếm có thể tạo nhiều bản sao gần trùng; cần theo dõi ảnh hưởng đến khả năng khái quát. Trong retrieval theo danh tính, những ảnh cùng cá thể nhưng cùng phiên chụp có thể quá dễ, trong khi những phiên/thiết bị khác đem lại bài kiểm tra có ý nghĩa hơn.

### 6.3. Batch-hard triplet trên khoảng cách bình phương

Đây là một **minh họa** cách chọn positive xa nhất và negative gần nhất trong batch. Để mọi anchor có positive và negative, batch phải có ít nhất hai nhãn khác nhau và mỗi nhãn xuất hiện ít nhất hai lần:

```python
import torch
import torch.nn.functional as F


def batch_hard_triplet_sq(
    embeddings: torch.Tensor,
    labels: torch.Tensor,
    margin: float = 0.2,
) -> torch.Tensor:
    z = F.normalize(embeddings, p=2, dim=1)
    b = z.shape[0]
    if labels.shape != (b,) or b < 4:
        raise ValueError("labels cần shape [B], B >= 4")

    # Tính khoảng cách bình phương, giữ đường autograd.
    dist_sq = torch.cdist(z, z, p=2).square()
    same_class = labels[:, None] == labels[None, :]
    self_mask = torch.eye(b, dtype=torch.bool, device=z.device)
    positive_mask = same_class & (~self_mask)
    negative_mask = ~same_class

    if not positive_mask.any(dim=1).all().item():
        raise ValueError("Mỗi anchor phải có positive khác chính nó")
    if not negative_mask.any(dim=1).all().item():
        raise ValueError("Mỗi anchor phải có negative")

    hardest_positive = dist_sq.masked_fill(
        ~positive_mask, float("-inf")
    ).max(dim=1).values
    hardest_negative = dist_sq.masked_fill(
        ~negative_mask, float("inf")
    ).min(dim=1).values
    return F.relu(hardest_positive - hardest_negative + margin).mean()


z = torch.tensor(
    [[1.0, 0.0], [0.9, 0.1],
     [0.0, 1.0], [0.1, 0.9]],
    requires_grad=True,
)
labels = torch.tensor([0, 0, 1, 1])
loss = batch_hard_triplet_sq(z, labels)
loss.backward()
print("Batch-hard squared triplet:", loss.item())
```

Ở đây margin áp dụng cho **khoảng cách bình phương**, khác với `TripletMarginLoss` mặc định. Việc tạo ma trận khoảng cách tốn \(\mathcal O(B^2)\) bộ nhớ và tính toán. Phương pháp chọn “hardest” dễ bị ngoại lai hoặc gán nhãn sai chi phối; nên so với random hoặc semi-hard mining trên cùng điều kiện.

### 6.4. Augmentation phải bảo toàn quan hệ positive

Với học tự giám sát, ta thường tạo các góc nhìn khác nhau của một mẫu gốc:

- Ảnh: crop, color jitter, blur hoặc thay đổi góc nhìn; cần tránh cắt mất đối tượng/hủy dấu hiệu quan trọng.
- Âm thanh: thêm tiếng ồn hoặc biến đổi thời gian/tần số; phải bảo toàn thông tin liên quan đến nhiệm vụ như từ phát âm hoặc danh tính người nói.
- Văn bản: paraphrase hoặc biến đổi token có kiểm soát; xóa từ phủ định hoặc tên riêng có thể đảo nghĩa.
- Chuỗi thời gian: jitter, crop, scaling; không phá vỡ tín hiệu bất thường hoặc sử dụng mẫu tương lai ở thời điểm dự báo.
- Đồ thị: che thuộc tính, dropout cạnh hoặc tạo subgraph; không được xóa những quan hệ định nghĩa nhãn và không dùng cạnh/nhãn test để tạo positive train.

Những biến đổi này chỉ là **ứng viên thí nghiệm**, không phải augmentation mặc định an toàn cho mọi bộ dữ liệu.

## 7. Thí nghiệm PyTorch: học embedding từ hai góc nhìn

Ví dụ sau tạo dữ liệu số giả lập và hai góc nhìn nhiễu nhỏ cho mỗi mẫu. Nó cho thấy cách kết nối **encoder dùng chung + NT-Xent + optimizer**, nhưng **không phải** bằng chứng rằng phương pháp học tốt một bài toán thị giác, âm thanh hoặc văn bản thực tế.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

torch.manual_seed(123)

# Dữ liệu giả lập độc lập; mỗi hàng tượng trưng một "instance".
train_vectors = torch.randn(128, 8)

encoder = nn.Sequential(
    nn.Linear(8, 32),
    nn.ReLU(),
    nn.Linear(32, 16),
)
optimizer = torch.optim.AdamW(encoder.parameters(), lr=1e-3)

for step in range(25):
    indices = torch.randperm(len(train_vectors))[:32]
    originals = train_vectors[indices]

    # Hai view phải duy trì danh tính instance gốc.
    view1 = originals + 0.05 * torch.randn_like(originals)
    view2 = originals + 0.05 * torch.randn_like(originals)

    emb1 = encoder(view1)
    emb2 = encoder(view2)
    loss = nt_xent_loss(emb1, emb2, temperature=0.2)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()

print("Last training loss:", loss.item())

# Suy luận embedding trên một số mẫu, không cập nhật tham số.
encoder.eval()
with torch.inference_mode():
    embedding = F.normalize(encoder(train_vectors[:5]), dim=1)
    cosine_scores = embedding @ embedding.T
print("Embedding shape:", embedding.shape)  # [5, 16]
print("Similarity shape:", cosine_scores.shape)  # [5, 5]
```

Đoạn mã gọi lại `nt_xent_loss` được định nghĩa ở **mục 5.4**; khi chạy riêng cần đưa hàm đó vào cùng chương trình. Ma trận similarity trên năm mẫu train chỉ giúp kiểm tra kích thước và đường dữ liệu; các phần tử đường chéo thường gần 1 do so mỗi mẫu với chính nó. Khi đánh giá truy xuất thật, **không được tính self-match thành kết quả đúng**.

Một pipeline thực tế cần chia train/validation/test trước khi tạo view hoặc pair/triplet, không để những bản sao/góc nhìn của cùng thực thể xuất hiện ở cả train và test. Nếu dùng thiết bị CUDA, chuyển **encoder, view và các tensor liên quan** lên cùng thiết bị; đánh giá latency, batch size và bộ nhớ tương ứng.

## 8. Đánh giá embedding: không chỉ nhìn loss

### 8.1. Retrieval và nearest-neighbor search

Giả sử tập **query** gồm các truy vấn \(q\), tập **gallery** gồm những đối tượng có thể được tìm. Encoder tạo embedding và hệ thống xếp hạng gallery theo cosine similarity giảm dần hoặc khoảng cách Euclid tăng dần.

Các metric thường dùng:

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Recall@\(k\) | Tỷ lệ đối tượng đúng được thu hồi trong top-\(k\), hoặc tỷ lệ query có ít nhất một match tùy định nghĩa | Phải ghi rõ định nghĩa; hai phiên bản không tương đương |
| Precision@\(k\) | Tỷ lệ kết quả liên quan trong top-\(k\) | Phụ thuộc số đáp án đúng và \(k\) |
| MRR | Trung bình nghịch đảo thứ hạng của đáp án đúng đầu tiên | Phù hợp khi quan tâm vị trí match đầu |
| mAP | Trung bình average precision theo từng query | Cần quy tắc query không có positive trong gallery |
| nDCG@\(k\) | Đánh giá xếp hạng có mức độ liên quan nhiều cấp | Cần định nghĩa relevance grade |
| Latency / bộ nhớ index | Chi phí tìm kiếm và lưu embedding | Cần đo cả encoder và công cụ tìm kiếm |

Một định nghĩa thường gặp của **Recall@k ở mức truy vấn** là:

\[
\operatorname{Hit@k}=
\frac{1}{|Q|}
\sum_{q\in Q}\mathbf{1}
\bigl[\text{top-}k(q)\text{ chứa ít nhất một đối tượng liên quan}\bigr].
\]

Một số báo cáo gọi đại lượng này là Recall@k; trong thông tin truy xuất, recall chuẩn cho một query có thể là **số đối tượng liên quan xuất hiện trong top-\(k\) chia cho tổng số đối tượng liên quan**. Vì vậy luôn công bố công thức được dùng, nhất là khi mỗi query có nhiều positive.

Ví dụ: một query có **3** sản phẩm phù hợp trong gallery, top-3 trả về **2** sản phẩm phù hợp. Khi đó Precision@3 = \(2/3\); Recall@3 theo định nghĩa tỷ lệ kết quả liên quan thu hồi được = \(2/3\); Hit@3 = 1.

**Quan trọng với split:** Trong bài toán nhận diện danh tính mới, có thể tách **danh tính train và danh tính test**. Bên trong test, query và gallery được thiết kế để có các mẫu **cùng danh tính test** để truy xuất. Đó không phải rò rỉ nếu không dùng danh tính test để học encoder; cần bảo đảm query không tự truy xuất chính tệp gốc của nó hoặc bản sao không hợp lệ.

### 8.2. Verification và chọn ngưỡng

Một bài toán xác minh trả lời “hai đối tượng có cùng danh tính/quan hệ hay không?” bằng khoảng cách hoặc similarity rồi so với ngưỡng \(t\):

\[
\hat y=
\mathbf{1}\bigl[s(z_i,z_j)\geq t\bigr]
\]

cho similarity càng lớn càng tốt. Nếu dùng khoảng cách thì điều kiện đổi thành \(d(z_i,z_j)\leq t\).

Đánh giá nên bao gồm ROC-AUC, PR-AUC khi mất cân bằng, true accept rate (TAR) tại một mức false accept rate (FAR) nhất định, hoặc EER (*equal error rate*) nếu phù hợp với tác vụ. **Ngưỡng phải được chọn từ validation** theo chi phí nhầm lẫn thực tế rồi cố định để đo test. Không lựa chọn ngưỡng sau khi nhìn toàn bộ nhãn test.

Với nhận dạng người nói, một false accept có thể nghiêm trọng hơn một false reject; tỷ lệ chấp nhận và từ chối phải được xem trong bối cảnh thực tế, thay vì chỉ báo accuracy trên tập cặp cân bằng nhân tạo.

### 8.3. Theo dõi hình học embedding

Ngoài metric cuối, nên xem:

- Phân phối khoảng cách của **positive** và **negative** trên validation.
- Tỷ lệ triplet còn vi phạm margin, tỷ lệ pair loss bằng 0.
- Phân phối chuẩn \(\|z\|_2\), phương sai theo chiều và mức độ trải rộng của embedding.
- Tỷ lệ mẫu bị nhầm do **same-class hard negative**, nhãn thiếu, near-duplicate hoặc dữ liệu ngoài phân phối.
- Kết quả theo **nhóm**: thiết bị, người nói, camera, chủ đề, thời điểm và loại nút/cạnh.
- Throughput, latency truy xuất, kích thước index, bộ nhớ và độ nhạy với \(k\), margin hoặc temperature.

Biểu đồ t-SNE/UMAP có thể giúp khám phá cụm nhưng **không đủ** để kết luận embedding tốt: hình dạng cụm bị ảnh hưởng bởi thuật toán giảm chiều, siêu tham số và cách lấy mẫu.

### 8.4. Mô hình phân loại và metric learning bổ trợ nhau

Cross-entropy nhiều lớp tối ưu khả năng phân biệt những nhãn train đã định; metric learning tối ưu quan hệ giữa embedding và có thể hữu ích khi cần xử lý danh tính mới hoặc tìm mẫu tương tự. Có thể kết hợp hai mục tiêu:

\[
\mathcal L_{\mathrm{total}}
=\lambda_{\mathrm{cls}}\mathcal L_{\mathrm{CE}}
+\lambda_{\mathrm{metric}}\mathcal L_{\mathrm{metric}},
\]

với trọng số không âm được chọn trên validation. Cần ghi rõ cách lấy mẫu, kiểu normalize và scale của từng loss vì độ lớn số của CE và contrastive/triplet khác nhau; không có hệ số \(\lambda\) tối ưu chung cho mọi bài toán.

Một baseline phân loại truyền thống hoặc encoder tiền huấn luyện có thể đánh bại một pipeline metric learning tự xây nếu dữ liệu gán nhãn ít hoặc positive/negative bị định nghĩa sai. **So sánh thực nghiệm trên cùng giao thức** quan trọng hơn tên loss.

## 9. Ứng dụng trong ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị

| Miền | Anchor / positive / negative điển hình | Bài toán | Nguy cơ đánh giá sai |
| --- | --- | --- | --- |
| **Ảnh** | Ảnh sản phẩm / ảnh cùng sản phẩm / ảnh sản phẩm khác | Truy xuất ảnh, nhận diện cá thể, tìm ảnh lỗi tương tự | Ảnh cùng sản phẩm hoặc phiên chụp bị chia vào cả train và test |
| **Âm thanh** | Một phát ngôn / phát ngôn cùng người nói / người nói khác | Speaker verification, truy xuất sự kiện âm thanh | Cùng bản thu, micro hoặc tiếng nền xuất hiện ở nhiều tập |
| **Văn bản** | Truy vấn / đoạn tài liệu phù hợp / tài liệu không phù hợp | Semantic search, tìm câu hỏi tương tự | False negative là đoạn khác nhưng cũng trả lời đúng |
| **Chuỗi thời gian** | Một cửa sổ cảm biến / cửa sổ cùng chế độ / chế độ khác | Tìm mẫu vận hành, phân loại trạng thái, anomaly retrieval | Cửa sổ chồng nhau, thông tin tương lai hoặc dùng nhãn chưa có tại thời điểm dự đoán |
| **Đồ thị** | Một nút / nút cùng kiểu quan hệ / nút không liên quan | Học embedding nút, dự đoán liên kết, truy xuất đồ thị | Dùng cạnh/nhãn tương lai hoặc tập negative không phản ánh thực tế |

### 9.1. Ví dụ ảnh sản phẩm

Mỗi sản phẩm có nhiều ảnh ở các góc, ánh sáng và phiên chụp khác nhau. Để truy xuất đúng **mã sản phẩm**, positive là hai ảnh cùng mã, negative là hai ảnh khác mã. Một encoder CNN hoặc Vision Transformer tạo embedding, tiếp theo dùng triplet loss hoặc supervised contrastive loss.

Khi đánh giá khả năng nhận diện mã mới, tách **mã sản phẩm train và test**. Trong tập test, dùng một số ảnh làm query và những ảnh khác cùng mã trong gallery. Nếu chia ngẫu nhiên từng ảnh rồi để cùng một sản phẩm xuất hiện ở cả train và test, kết quả có thể rất lạc quan so với bài toán mã mới.

### 9.2. Ví dụ văn bản hỏi đáp

Trong semantic search, positive của truy vấn có thể là **nhiều** đoạn tài liệu đúng, negative là những đoạn không trả lời truy vấn. Có thể dùng dual encoder học embedding truy vấn và tài liệu, với objective InfoNCE. Tuy nhiên, in-batch negatives có thể chứa **tài liệu cũng đúng** cho truy vấn khác; nếu coi mọi tài liệu không ghép cặp là negative, loss sẽ đẩy xa các đáp án hợp lệ.

Một phương án là sử dụng nhãn nhiều positive, loại những tài liệu đã biết là đáp án đúng khỏi tập negative, hoặc dùng một cách học có khả năng xử lý positive chưa được gán nhãn. Đánh giá bằng Recall@k, MRR và độ chính xác nội dung tài liệu truy xuất trên **truy vấn độc lập**.

### 9.3. Ví dụ chuỗi thời gian

Trong giám sát thiết bị, positive có thể là hai cửa sổ của cùng chế độ vận hành, negative là hai chế độ khác. Nhưng nếu hai cửa sổ sát nhau trùng phần lớn các quan sát, chúng tạo positive quá dễ; tệ hơn, nếu những cửa sổ chồng lặp đi qua train/test, mô hình đã thấy gần như toàn bộ mẫu kiểm thử.

Với dự báo hoặc phát hiện bất thường theo thời gian, phải xác định chính xác dữ liệu nào có sẵn tại mốc dự đoán, rồi tạo và chia cửa sổ tương ứng. Negative từ “chế độ khác” cũng cần nhãn có ý nghĩa: một sự cố hiếm có thể gần về tín hiệu với chế độ bình thường trong một phần ngắn.

### 9.4. Ví dụ đồ thị

Trong dự đoán liên kết, một negative thường là cặp nút **chưa có cạnh được quan sát**. Điều đó không chứng minh cặp nút chắc chắn **không có quan hệ**, chỉ là dữ liệu chưa ghi nhận. Cần định nghĩa rõ cách lấy negative và mốc thời gian quan sát.

Trong học biểu diễn đồ thị có nhiều loại nút/cạnh, positive có thể xác định theo cạnh cùng loại, hành trình ngẫu nhiên hoặc đặc trưng được chú giải. Phải bảo đảm cách tạo positive không dùng thông tin thuộc giai đoạn kiểm thử hoặc nguồn nhãn chỉ xuất hiện sau thời điểm dự đoán.

## 10. Quy trình thí nghiệm và kiểm soát rò rỉ

```mermaid
flowchart TD
    A["Định nghĩa mục tiêu tương đồng và đơn vị độc lập"] --> B["Chia TRAIN / VALIDATION / TEST"]
    B --> C["Chỉ trên TRAIN: fit preprocessing, sinh positive/negative"]
    C --> D["Encoder + projection head"]
    D --> E["Pair loss / Triplet loss / InfoNCE"]
    E --> F["Huấn luyện, theo dõi embedding và gradient"]
    F --> G["Chọn margin, tau, mining, mô hình qua VALIDATION"]
    G --> H["Cố định encoder, normalize, index và ngưỡng"]
    H --> I["Đánh giá retrieval / verification trên TEST"]
    I --> K["Báo cáo chất lượng, độ trễ và chi phí"]
```

### 10.1. Các bước được khuyến nghị

1. **Xác định định nghĩa positive.** Tương tự về lớp, cá thể, ngữ nghĩa, tình trạng hay quan hệ đồ thị? Định nghĩa này phải phù hợp nhu cầu sản phẩm.
2. **Chọn ranh giới chia tập trước khi tạo pair/triplet.** Theo danh tính, người nói, sản phẩm, văn bản gốc, thiết bị hoặc thời gian. Không trộn bản sao/góc nhìn liên quan qua ranh giới đánh giá.
3. **Chuẩn hóa có kiểm soát.** Những thống kê học từ dữ liệu (mean/std, vocabulary, feature selection) chỉ được fit từ train. Với encoder tiền huấn luyện, ghi rõ phiên bản và dữ liệu đã dùng khi tiền huấn luyện nếu được biết.
4. **Xây baseline.** Ví dụ encoder tiền huấn luyện + cosine; embedding từ classifier; pairwise loss đơn giản trước khi thêm mining phức tạp.
5. **Định nghĩa ngân sách huấn luyện.** Giữ cùng encoder, số bước, batch size phù hợp, phương pháp chọn positive/negative, optimizer và tài nguyên khi muốn so sánh hiệu quả của loss.
6. **Thử siêu tham số trên validation.** Margin, temperature, normalized hay không, chiến lược mining, kích thước embedding và ngưỡng xác minh.
7. **Đánh giá cuối độc lập.** Dùng query/gallery hoặc cặp xác minh của test; không biến test thành nơi chọn mô hình.
8. **Báo cáo cả chất lượng và chi phí.** Retrieval@k, mAP/ROC-AUC tùy tác vụ, latency encoder, thời gian truy vấn, kích thước index, VRAM và độ ổn định qua seed.

### 10.2. Mẫu bảng so sánh loss

| Thuộc tính | Pairwise contrastive | Triplet | InfoNCE / NT-Xent |
| --- | --- | --- | --- |
| Đơn vị huấn luyện | Cặp \((i,j)\) | Bộ ba \((a,p,n)\) | Anchor và nhiều ứng viên trong batch |
| Quan hệ mong muốn | Positive gần; negative ngoài margin | Positive gần hơn negative theo margin | Positive có điểm cao hơn các ứng viên khác |
| Siêu tham số chính | Margin, số cặp, tỷ lệ positive | Margin, mining | Temperature, batch, quy tắc positive/negative |
| Điểm mạnh | Trực quan, dễ theo dõi khoảng cách | Tập trung thứ tự tương đối | Tận dụng nhiều negative qua softmax |
| Rủi ro | Negative dễ không tạo gradient; collapse/nhãn sai | Nhiều triplet vô ích; hard mining nhiễu | False negatives trong batch; bộ nhớ ma trận similarity |
| Metric kiểm tra | Retrieval/verification + phân phối khoảng cách | Retrieval/verification + vi phạm margin | Retrieval/verification + chất lượng biểu diễn |

**Không xếp hạng các loss trước khi thử nghiệm.** Một loss hiệu quả trên truy xuất ảnh sản phẩm chưa chắc phù hợp với audio verification, semantic search hoặc link prediction; lựa chọn phụ thuộc quan hệ positive/negative, kích thước dữ liệu, kiến trúc encoder và cách dùng embedding sau huấn luyện.

## 11. Những lỗi thường gặp

1. **Đảo quy ước nhãn cặp:** một implementation dùng `1=positive`, implementation khác dùng `0=positive`; có thể khiến mô hình học ngược hoàn toàn.
2. **Nhầm khoảng cách và khoảng cách bình phương:** margin \(m=1\) trong \(\|u-v\|\) không giống margin trong \(\|u-v\|^2\).
3. **Không chuẩn hóa nhưng dùng khoảng cách và margin như khi embedding đơn vị:** độ lớn vector có thể chi phối kết quả.
4. **Tạo cặp trước khi chia train/test:** hai góc nhìn hoặc những bản sao cùng đối tượng lọt vào nhiều tập.
5. **Không bảo đảm mỗi anchor có positive/negative:** batch-hard có thể gặp giá trị \(+\infty\)/\(-\infty\) nếu mask rỗng.
6. **Chỉ dùng hard negative:** mẫu nhiễu hoặc false negative bị đẩy quá mạnh, gây học lệch hoặc bất ổn.
7. **Nhầm tất cả in-batch negatives là thật sự không liên quan:** thường sai trong semantic search, sản phẩm nhiều ảnh và đồ thị quan hệ thiếu.
8. **Đánh giá self-match:** query tự xuất hiện trong gallery ở vị trí đầu, đẩy metric lên rất cao nhưng không phản ánh retrieval.
9. **Chọn threshold dựa trên test:** làm mất tính độc lập của kết quả verification.
10. **Đánh giá chỉ bằng training loss:** loss thấp có thể đi cùng embedding collapse, mất cân bằng hoặc generalization kém.
11. **Dùng batch size khác nhau rồi so loss InfoNCE như cùng mục tiêu:** số negative và phân phối softmax thay đổi, loss không còn trực tiếp so sánh được.
12. **Bỏ qua chi phí retrieval:** embedding có độ chính xác tốt nhưng index quá lớn, latency cao hoặc chi phí tạo embedding không phù hợp triển khai.

## 12. Bài tập tự kiểm tra

Hãy tự giải rồi đối chiếu với đáp án.

### Bài 1 — Cosine và khoảng cách

Cho ba embedding đều có chuẩn L2 bằng 1: \(a=(1,0)\), \(p=(1,0)\), \(n=(0,1)\). Tính cosine similarity và Euclid distance bình phương của cặp \((a,p)\) và \((a,n)\). Kiểm tra công thức \(\|\hat u-\hat v\|^2=2-2s_{\cos}\).

### Bài 2 — Pairwise contrastive loss

Dùng \(y=1\) cho positive và margin \(m=1\). Hãy tính loss của ba cặp: positive có \(d=0{,}4\); negative có \(d=0{,}6\); negative có \(d=1{,}2\). Nếu lấy trung bình ba cặp thì loss bằng bao nhiêu?

### Bài 3 — Triplet loss

Một triplet có \(d(a,p)=0{,}5\), \(d(a,n)=0{,}8\), margin \(m=0{,}4\). Hãy tính cả triplet loss dùng khoảng cách **không bình phương** và dùng **bình phương**. Giải thích vì sao kết quả khác nhau.

### Bài 4 — NT-Xent theo batch

Cho \(B=3\) mẫu gốc, mỗi mẫu có hai view và thứ tự embedding như mục 5.4. Với anchor ở chỉ số 1 (đếm từ 0), chỉ số positive là gì? Có bao nhiêu ứng viên trong mẫu số, trong đó bao nhiêu negative? Có được tính self-similarity không?

### Bài 5 — Temperature của InfoNCE

Cho một anchor với \(s_+=0{,}8\), một negative \(s_-=0{,}5\). Tính InfoNCE với \(\tau=0{,}1\) và \(\tau=0{,}5\). Kết quả loss thấp hơn khi \(\tau=0{,}1\) có đủ chứng minh encoder tốt hơn không?

### Bài 6 — Nhận diện false negative

Trong học truy xuất văn bản, hai đoạn trả lời đều đúng cho cùng một câu hỏi nhưng xuất hiện ở hai vị trí khác nhau trong batch. Một mô hình InfoNCE chỉ có một positive có thể coi đoạn còn lại là negative. Hãy chỉ ra hậu quả và một phương án sửa.

### Bài 7 — Kiểm tra chia tập retrieval

Một nhóm có 500 ảnh của 50 sản phẩm, sinh nhiều crop rồi chia ngẫu nhiên crop thành train và test. Họ đo Recall@1 rất cao. Hãy chỉ ra rủi ro và đề xuất giao thức đánh giá phù hợp khi mục tiêu là nhận diện **sản phẩm chưa từng có trong train**.

### Đáp án và hướng giải

**Bài 1.** \(s(a,p)=1\), \(d^2(a,p)=0\). \(s(a,n)=0\), \(d^2(a,n)=2\). Cả hai cặp thỏa \(d^2=2-2s\).

**Bài 2.** Positive: \(0{,}4^2=0{,}16\). Negative gần: \((1-0{,}6)^2=0{,}16\). Negative xa hơn margin: 0. Trung bình bằng \((0{,}16+0{,}16+0)/3\approx0{,}1067\).

**Bài 3.** Không bình phương: \(\max(0,0{,}5-0{,}8+0{,}4)=0{,}1\). Bình phương: \(\max(0,0{,}25-0{,}64+0{,}4)=0{,}01\). Margin có cùng giá trị số nhưng áp dụng cho đại lượng khác đơn vị; vì vậy hai mục tiêu không giống nhau.

**Bài 4.** Với \(B=3\), hai view của cùng mẫu cách nhau đúng \(B\) vị trí; positive của anchor chỉ số 1 là chỉ số \(1+3=4\). Có \(2B-1=5\) ứng viên khác anchor: 1 positive và 4 negative. Không tính self-similarity.

**Bài 5.** Với \(\tau=0{,}1\), loss \(\ln(1+e^{-3})\approx0{,}0486\) nat. Với \(\tau=0{,}5\), loss \(\ln(1+e^{-0{,}6})\approx0{,}4375\) nat. Hai giá trị khác vì temperature đổi cách chuẩn hóa điểm số; không đủ kết luận chất lượng embedding, cần validation retrieval/verification.

**Bài 6.** Đoạn trả lời hợp lệ bị đẩy xa anchor như một false negative, có thể giảm recall hoặc làm không gian embedding méo theo nhãn thiếu. Có thể cho phép **nhiều positive** theo truy vấn, mask những đáp án đã biết là đúng khỏi negative hoặc thiết kế cách khai thác nhãn phù hợp.

**Bài 7.** Crop từ cùng ảnh và nhiều ảnh cùng sản phẩm có thể xuất hiện cả ở train/test, khiến mô hình ghi nhớ texture/ánh sáng/phiên chụp. Cần chia theo **mã sản phẩm gốc trước khi augmentation**, giữ các mã test không xuất hiện trong train; trong test tạo query và gallery từ **những ảnh khác nhau** của mã test và bỏ self-match. Báo cáo thêm Recall@k/mAP và sai số theo điều kiện chụp.

## 13. Checklist trước khi công bố kết quả

1. **Quan hệ positive/negative:** định nghĩa đã gắn với đúng tác vụ và đã kiểm tra nhãn sai, near-duplicate, false negatives?
2. **Khoảng cách:** dùng Euclid, Euclid bình phương hay cosine? Embedding có chuẩn hóa L2 không?
3. **Loss:** pairwise, triplet, InfoNCE hay supervised contrastive? Quy ước nhãn, margin, temperature, reduction là gì?
4. **Sampling:** batch có đủ positive/negative? Mining random, semi-hard hay batch-hard? Có tính chi phí và rủi ro mẫu nhiễu?
5. **Chia dữ liệu:** train/validation/test có độc lập theo người, sản phẩm, phiên ghi, tài liệu, thiết bị hoặc thời điểm?
6. **Đánh giá:** truy vấn và gallery được thiết kế đúng, loại self-match, metric được định nghĩa chính xác, threshold chỉ chọn trên validation?
7. **So sánh công bằng:** cùng encoder, seed/những lần lặp, ngân sách huấn luyện, dữ liệu và chỉ số; báo cáo chi phí thời gian và bộ nhớ?
8. **Triển khai:** encoder, bước chuẩn hóa, distance/similarity, index, ngưỡng và phiên bản dữ liệu đã được lưu nhất quán?

**Điểm cần ghi nhớ:** *Pairwise contrastive loss* học kéo gần positive và đẩy negative ra ngoài margin; *triplet loss* học thứ tự tương đối giữa positive và negative quanh anchor; *InfoNCE* học phân biệt positive trong tập nhiều ứng viên bằng softmax có temperature. Hiệu quả của cả ba phụ thuộc **định nghĩa quan hệ, cách lấy mẫu, biểu diễn khoảng cách và giao thức đánh giá**. Muốn chứng minh học khoảng cách thực sự hữu ích, phải kết hợp kết quả định lượng trên dữ liệu độc lập với phân tích lỗi, độ bền và chi phí triển khai.
