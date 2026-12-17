# Phép nhân ma trận theo batch và ký hiệu einsum

> **Học phần:** **AI_DEEP_LEARNING** — chương **Tensor và autograd**. Khi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị, nhiều phép tính được thực hiện trên cả batch mẫu cùng lúc. Bài học trình bày phép nhân ma trận theo batch, ký hiệu Einstein summation (**einsum**) và cách các phép toán này tham gia đồ thị tính gradient.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả phép nhân ma trận theo batch bằng ký hiệu chỉ số, xác định kích thước tensor và trục lấy tổng.
2. Phân biệt **torch.bmm**, **torch.matmul** (toán tử **@**) và **torch.einsum** trong PyTorch, kể cả quy tắc broadcast.
3. Viết einsum cho nhân ma trận, chiếu đặc trưng, tích vô hướng, tích ngoài, tổng theo trục, đường chéo và attention nhiều head.
4. Giải thích cách autograd tính gradient qua phép nhân và cộng dồn gradient khi nhiều mẫu dùng chung tham số.
5. Tìm và khắc phục lỗi sai shape, chuyển vị, softmax sai trục, nhầm nhân từng phần tử với nhân ma trận và nhầm tổng với trung bình.

**Ký hiệu:** \(B\) là số mẫu trong batch, \(N\) là số hàng hoặc token, \(K\) là chiều cần co (lấy tổng), \(M\) là chiều đặc trưng đầu ra, \(H\) là số attention head. Chữ thường \(b,n,k,m\) là chỉ số phần tử; chữ hoa là kích thước chiều tương ứng.

## 2. Từ nhân ma trận đến nhân ma trận theo batch

### 2.1. Một phép nhân ma trận

Với \(A\in\mathbb R^{N\times K}\) và \(W\in\mathbb R^{K\times M}\), tích \(C=AW\in\mathbb R^{N\times M}\) được định nghĩa:

\[
C_{nm}=\sum_{k=1}^{K} A_{nk}W_{km}.
\]

Chiều trong \(K\) phải khớp. Chiều ngoài \(N\) và \(M\) được giữ lại trong kết quả. Ví dụ ma trận có shape [3,4] nhân [4,2] sẽ ra [3,2].

Đây là **tổng của các tích** theo chiều \(k\). Nó khác phép nhân từng phần tử: với PyTorch, **A * W** có quy tắc broadcast từng phần tử, còn **A @ W** thực hiện phép nhân ma trận.

### 2.2. Thêm batch

Giả sử mỗi mẫu có riêng hai ma trận:

\[
A\in\mathbb R^{B\times N\times K},\quad
W\in\mathbb R^{B\times K\times M}.
\]

Khi đó:

\[
\boxed{C_{bnm}=\sum_{k=1}^{K}A_{bnk}W_{bkm}},
\qquad C\in\mathbb R^{B\times N\times M}.
\]

Với mỗi chỉ số \(b\), ta tính \(C_b=A_bW_b\). **Không lấy tổng theo batch**: \(b\) vẫn xuất hiện ở đầu ra. Cách tính vector hóa này tránh việc tự viết vòng lặp Python cho từng mẫu.

~~~python
import torch

A = torch.tensor([
    [[1., 2.], [3., 4.]],
    [[2., 0.], [1., 2.]],
])
W = torch.tensor([
    [[5., 6.], [7., 8.]],
    [[1., 3.], [2., 4.]],
])

C = torch.bmm(A, W)
print(C.shape)  # torch.Size([2, 2, 2])
print(C)
# tensor([[[19., 22.],
#          [43., 50.]],
#         [[ 2.,  6.],
#          [ 5., 11.]]])
~~~

Tính tay ô đầu tiên của mẫu 0: \(1\cdot5+2\cdot7=19\). Ô cuối cùng của mẫu 1: \(1\cdot3+2\cdot4=11\).

## 3. Chọn phép nhân đúng trong PyTorch

### 3.1. torch.bmm: hai tensor ba chiều, cùng batch

~~~python
A = torch.randn(4, 6, 8)
W = torch.randn(4, 8, 10)

out = torch.bmm(A, W)
assert out.shape == (4, 6, 10)
~~~

**torch.bmm** chỉ nhận hai tensor **3D** có dạng [B,N,K] và [B,K,M]. Kích thước batch phải bằng nhau; hàm này **không broadcast batch**. Một ma trận trọng số chung [K,M] không thể truyền trực tiếp vào **bmm**.

### 3.2. torch.matmul và toán tử @: nhiều chiều, có broadcast

| Toán hạng trái | Toán hạng phải | Kết quả | Ý nghĩa |
| --- | --- | --- | --- |
| [K] | [K] | [] | Tích vô hướng thành scalar |
| [N,K] | [K,M] | [N,M] | Nhân ma trận |
| [B,N,K] | [K,M] | [B,N,M] | Dùng chung một trọng số |
| [B,N,K] | [B,K,M] | [B,N,M] | Nhân từng cặp trong batch |
| [B,H,N,K] | [B,H,K,M] | [B,H,N,M] | Nhân cho từng attention head |
| [2,1,N,K] | [1,3,K,M] | [2,3,N,M] | Broadcast hai chiều batch |

Với mỗi toán hạng có từ hai chiều trở lên, **matmul** dùng **hai trục cuối** làm trục ma trận; các trục trước đó là chiều batch. Trên từng chiều batch tương ứng từ phải sang trái, hai kích thước phải giống nhau hoặc ít nhất một kích thước bằng 1.

~~~python
left = torch.randn(2, 1, 4, 8)
right = torch.randn(1, 3, 8, 5)

result = left @ right
assert result.shape == (2, 3, 4, 5)

shared_weight = torch.randn(8, 5)
projected = left @ shared_weight
assert projected.shape == (2, 1, 4, 5)
~~~

Ví dụ [2,4,8] @ [3,8,5] **không** hợp lệ, vì hai chiều batch 2 và 3 không thể broadcast cho nhau. PyTorch không gắn tên ngữ nghĩa cho các trục; các chiều khớp về số vẫn có thể sai ý tưởng thuật toán nếu đã hoán vị nhầm trục.

**Chuyển vị trong tensor nhiều chiều:** dùng **x.transpose(-2, -1)** hoặc **x.mT** để đổi hai trục ma trận cuối. Thuộc tính **x.T** trên tensor nhiều hơn hai chiều có quy tắc đảo toàn bộ các trục, nên không được dùng thay thế một cách máy móc.

### 3.3. torch.einsum: công thức có nhãn cho từng trục

**einsum** viết trực tiếp phép tính bằng nhãn trục:

~~~python
A = torch.randn(4, 6, 8)     # b n k
W = torch.randn(4, 8, 10)    # b k m

out_einsum = torch.einsum("bnk,bkm->bnm", A, W)
out_bmm = torch.bmm(A, W)

assert out_einsum.shape == (4, 6, 10)
assert torch.allclose(out_einsum, out_bmm, atol=1e-5, rtol=1e-5)
~~~

Giải mã biểu thức **bnk,bkm->bnm**:

- **bnk** mô tả các trục của toán hạng thứ nhất; **bkm** là các trục của toán hạng thứ hai.
- Dấu phẩy tách các toán hạng; mũi tên **->** xác định nhãn và thứ tự trục ở đầu ra.
- Chữ **k** có mặt ở đầu vào nhưng vắng mặt trong đầu ra, nên được **lấy tổng**.
- Chữ **b** nằm ở cả hai toán hạng và ở đầu ra, nên từng mẫu batch được tính riêng; không cộng theo **b**.
- Hai nhãn **n,m** chỉ xuất hiện ở một toán hạng tương ứng và được giữ trong đầu ra.

**Quy tắc chính:** một nhãn có mặt trong đầu ra sẽ được giữ; nhãn xuất hiện ở đầu vào nhưng không còn ở đầu ra sẽ bị cộng tổng. Khi một nhãn xuất hiện trong nhiều toán hạng, kích thước liên quan phải tương thích theo quy tắc của einsum. Trường hợp nhãn lặp **bên trong cùng một toán hạng** có ý nghĩa đặc biệt là lấy đường chéo (mục 4).

Có thể bỏ phần **->**, nhưng khi ấy thư viện quyết định thứ tự trục đầu ra theo quy ước mặc định. Trong mã học máy dễ nhầm shape, nên viết **->** tường minh.

## 4. Từ điển ký hiệu einsum

| Phép toán | Công thức einsum | Shape |
| --- | --- | --- |
| Nhân hai ma trận | **nk,km->nm** | [N,K], [K,M] → [N,M] |
| Nhân ma trận theo batch | **bnk,bkm->bnm** | [B,N,K], [B,K,M] → [B,N,M] |
| Chiếu mỗi token qua trọng số chung | **bnd,df->bnf** | [B,N,D], [D,F] → [B,N,F] |
| Nhân từng phần tử | **bn,bn->bn** | [B,N], [B,N] → [B,N] |
| Tích vô hướng theo từng mẫu | **bd,bd->b** | [B,D], [B,D] → [B] |
| Tích ngoài theo từng mẫu | **bi,bj->bij** | [B,I], [B,J] → [B,I,J] |
| Tổng theo trục token | **bnd->bd** | [B,N,D] → [B,D] |
| Lấy đường chéo | **bii->bi** | [B,N,N] → [B,N] |
| Trace từng ma trận | **bii->b** | [B,N,N] → [B] |
| Nhân ma trận với batch tổng quát | **...nk,...km->...nm** | Các chiều batch broadcast |

### 4.1. Giữ trục, lấy tổng, lấy trung bình

So sánh:

- **bd,bd->bd**: tạo tích từng phần tử của hai vector theo từng batch.
- **bd,bd->b**: tạo tích vô hướng vì chiều **d** bị cộng tổng.
- **bnd->bd**: cộng tổng toàn bộ token theo **n**, không tự chia cho số token.
- **bnd->bn**: cộng tổng các đặc trưng theo **d**.

~~~python
X = torch.arange(12., dtype=torch.float32).reshape(2, 3, 2)
token_sum = torch.einsum("bnd->bd", X)
token_mean = token_sum / X.shape[1]

assert torch.allclose(token_mean, X.mean(dim=1))

vectors = torch.tensor([[1., 2.], [3., 4.]])
outer = torch.einsum("bi,bj->bij", vectors, vectors)
assert outer.shape == (2, 2, 2)
~~~

Nếu chuỗi có padding, lấy trung bình bằng phép chia cố định cho chiều dài tối đa có thể tạo sai lệch: cần mask vị trí không hợp lệ và chia cho **số token thực sự hợp lệ ở từng mẫu**.

### 4.2. Chỉ số lặp trong cùng toán hạng: đường chéo

Trong biểu thức **bii->bi**, hai chữ **i** nằm trong cùng toán hạng. Chúng yêu cầu kích thước của hai trục tương ứng bằng nhau và chọn các phần tử có chỉ số hàng bằng chỉ số cột. Biểu thức **bii->b** lấy tổng đường chéo, còn **bij->b** cộng tổng toàn bộ phần tử của ma trận.

~~~python
square = torch.arange(18., dtype=torch.float32).reshape(2, 3, 3)

diag = torch.einsum("bii->bi", square)
trace = torch.einsum("bii->b", square)
total = torch.einsum("bij->b", square)

assert diag.shape == (2, 3)
assert torch.allclose(trace, diag.sum(dim=-1))
assert torch.allclose(total, square.sum(dim=(-2, -1)))
~~~

### 4.3. Dấu ba chấm và broadcast

Ký hiệu **...** đại diện cho các trục còn lại; khi có nhiều toán hạng, những chiều tương ứng cần broadcast được:

~~~python
A = torch.randn(2, 1, 4, 8)
W = torch.randn(1, 3, 8, 5)

out = torch.einsum("...nk,...km->...nm", A, W)
assert out.shape == (2, 3, 4, 5)
assert torch.allclose(out, A @ W, atol=1e-5, rtol=1e-5)
~~~

Biểu thức này hữu ích khi một phép tính áp dụng như nhau cho [N,K], [B,N,K] hoặc [B,H,N,K]. Khi cần kiểm tra luồng dữ liệu dễ dàng, viết nhãn rõ ràng như **bhnk,bhkm->bhnm** giúp xác định từng chiều trực tiếp hơn.

## 5. Ứng dụng: attention nhiều head

Attention dùng hai phép nhân theo batch liên tiếp. Giả sử:

\[
Q\in\mathbb R^{B\times H\times T_q\times D_k},\quad
K\in\mathbb R^{B\times H\times T_k\times D_k},\quad
V\in\mathbb R^{B\times H\times T_k\times D_v}.
\]

Ở đây \(T_q\) và \(T_k\) là số query và key token; \(D_k\) là chiều đặc trưng của query/key; \(D_v\) là chiều value. Với mỗi batch \(b\), head \(h\):

\[
S_{bhqk}=\frac{1}{\sqrt{D_k}}\sum_{d=1}^{D_k}Q_{bhqd}K_{bhkd},
\]

\[
P_{bhqk}=\operatorname{softmax}_{k}(S_{bhqk}),\qquad
O_{bhqv}=\sum_{k=1}^{T_k}P_{bhqk}V_{bhkv}.
\]

Ở phép đầu tiên, chiều đặc trưng **d** biến mất vì được cộng tổng. Ở phép thứ hai, trục key **k** biến mất; trục query **q** vẫn tồn tại, nên ta thu được một vector đầu ra cho mỗi query.

~~~mermaid
flowchart TD
    Q["Q: [B, H, Tq, Dk]"] --> S["Q × Kᵀ / √Dk"]
    K["K: [B, H, Tk, Dk]"] --> S
    S --> P["softmax theo trục Tk"]
    P --> O["Tổng có trọng số P × V"]
    V["V: [B, H, Tk, Dv]"] --> O
    O --> R["O: [B, H, Tq, Dv]"]
~~~

~~~python
import math
import torch

B, H, Tq, Tk, Dk, Dv = 2, 3, 5, 7, 8, 6
Q = torch.randn(B, H, Tq, Dk)
K = torch.randn(B, H, Tk, Dk)
V = torch.randn(B, H, Tk, Dv)

scores_matmul = (Q @ K.transpose(-2, -1)) / math.sqrt(Dk)
scores_einsum = (
    torch.einsum("bhqd,bhkd->bhqk", Q, K) / math.sqrt(Dk)
)

assert scores_einsum.shape == (B, H, Tq, Tk)
assert torch.allclose(scores_matmul, scores_einsum, atol=1e-5, rtol=1e-5)

weights = torch.softmax(scores_einsum, dim=-1)
out_einsum = torch.einsum("bhqk,bhkv->bhqv", weights, V)
out_matmul = weights @ V

assert out_einsum.shape == (B, H, Tq, Dv)
assert torch.allclose(out_einsum, out_matmul, atol=1e-5, rtol=1e-5)
~~~

**Các điểm phải kiểm tra:**

1. **Q @ K.transpose(-2,-1)** là [B,H,Tq,Dk] @ [B,H,Dk,Tk], kết quả [B,H,Tq,Tk].
2. Softmax phải thực hiện theo trục key **Tk** (trục cuối của scores), không phải trục query.
3. **weights @ V** là [B,H,Tq,Tk] @ [B,H,Tk,Dv], kết quả [B,H,Tq,Dv].
4. Ví dụ trên không có mask, padding hoặc dropout. Với causal attention, mask phải chặn các vị trí key tương lai trước khi áp dụng softmax.

Trong self-attention có \(T_q=T_k=T\), ma trận điểm attention chứa \(BHT^2\) phần tử. Với \(B=2,H=4,T=512\), đó là 2.097.152 giá trị, tương đương **8 MiB** nếu lưu bằng float32 (chỉ riêng một tensor scores). Các kernel attention tối ưu có thể tránh lưu toàn bộ tensor đó; bộ nhớ thực tế còn phụ thuộc hiện thực và các tensor giữ lại cho backward.

## 6. Batch matmul trong đồ thị autograd

### 6.1. Gradient của tích hai ma trận

Xét một mẫu \(C_b=A_bW_b\). Đặt \(G_b=\partial L/\partial C_b\) là gradient đi từ loss \(L\) về tensor đầu ra. Khi đó:

\[
\boxed{
\frac{\partial L}{\partial A_b}=G_bW_b^\top,\qquad
\frac{\partial L}{\partial W_b}=A_b^\top G_b
}
\]

Kiểm tra chiều là cách kiểm chứng nhanh: nếu \(A_b\) có shape [N,K], \(W_b\) có shape [K,M], \(G_b\) có shape [N,M], thì hai biểu thức bên phải lần lượt có shape [N,K] và [K,M].

~~~python
import torch

A = torch.tensor([[[1., 2.],
                   [3., 4.]]], requires_grad=True)
W = torch.tensor([[[5., 6.],
                   [7., 8.]]], requires_grad=True)

C = torch.bmm(A, W)
loss = C.sum()
loss.backward()

print(C.detach())   # [[[19., 22.], [43., 50.]]]
print(A.grad)       # [[[11., 15.], [11., 15.]]]
print(W.grad)       # [[[ 4.,  4.], [ 6.,  6.]]]

assert torch.allclose(A.grad, torch.tensor(
    [[[11., 15.], [11., 15.]]]
))
assert torch.allclose(W.grad, torch.tensor(
    [[[4., 4.], [6., 6.]]]
))
~~~

Vì loss là tổng mọi phần tử của \(C\), gradient theo mỗi phần tử của \(C\) bằng 1. Gradient của \(A\) là tổng mỗi hàng của \(W\); gradient của \(W\) phụ thuộc tổng mỗi cột của \(A\). Phép nhân và phép lấy tổng đều hỗ trợ autograd khi tensor dùng kiểu số hỗ trợ gradient.

### 6.2. Gradient của trọng số dùng chung cho batch

Trong mạng nơ-ron, ma trận trọng số thường **dùng chung cho mọi mẫu**, tức \(W\in\mathbb R^{K\times M}\), còn đầu vào \(A\in\mathbb R^{B\times N\times K}\):

\[
C_{bnm}=\sum_k A_{bnk}W_{km}.
\]

Lúc này:

\[
\frac{\partial L}{\partial W}
=\sum_{b=1}^{B} A_b^\top G_b.
\]

Mỗi phép nhân \(A_b^\top G_b\) đã tính tổng theo vị trí \(n\); kết quả tiếp tục được **cộng theo các mẫu \(b\)** vì tất cả dùng chung tham số \(W\). Nếu loss được lấy trung bình, hệ số chuẩn hóa của loss cũng tác động tới gradient.

~~~python
A = torch.randn(3, 4, 5, requires_grad=True)
W = torch.randn(5, 2, requires_grad=True)

out_matmul = A @ W
out_einsum = torch.einsum("bnk,km->bnm", A, W)

assert torch.allclose(out_matmul, out_einsum, atol=1e-5, rtol=1e-5)
out_matmul.sum().backward()
assert A.grad.shape == (3, 4, 5)
assert W.grad.shape == (5, 2)
~~~

Với broadcast trên một hoặc nhiều chiều batch, autograd cũng **cộng ngược gradient** trên các chiều mà toán hạng đã được mở rộng. Không thể hiểu một trọng số [K,M] là có các bản sao tham số học độc lập chỉ vì nó đã broadcast qua batch.

### 6.3. Cẩn thận với đồ thị gradient

- **requires_grad=True** chỉ áp dụng cho tensor có kiểu hỗ trợ gradient; tensor số nguyên biểu diễn index thường không nhận gradient theo giá trị index.
- **loss.backward()** cộng dồn vào thuộc tính **.grad** của leaf tensors. Trong vòng lặp huấn luyện, thường xóa hoặc đặt gradient về **None** bằng **optimizer.zero_grad()** trước backward tiếp theo.
- **detach()**, **item()** hoặc tính toán trong **torch.no_grad()** có thể cắt nhánh cần truyền gradient. Chỉ sử dụng ở các vị trí cố ý không đạo hàm.
- Các thao tác in-place trên tensor cần giữ cho backward có thể gây lỗi. Khi chưa chắc chắn, ưu tiên tạo tensor kết quả mới.
- Để kiểm tra đạo hàm của hàm nhỏ, có thể dùng **torch.autograd.gradcheck** với tensor kiểu double và phép tính tất định; không cần thiết cho mọi phép nhân thông thường.

## 7. Các tình huống học sâu theo loại dữ liệu

| Miền | Tensor và einsum | Diễn giải |
| --- | --- | --- |
| Ảnh chia patch | patches [B,N,D], W [D,F]; **bnd,df->bnf** | Chiếu từng patch sang không gian biểu diễn mới |
| Âm thanh dạng spectrogram | X [B,F,T], W [F,D]; **bft,fd->btd** | Kết hợp đặc trưng tần số ở từng khung thời gian |
| Văn bản | tokens [B,T,D], W [D,F]; **btd,df->btf** | Chiếu biểu diễn của từng token |
| Chuỗi thời gian | windows [B,T,F], W [F,D]; **btf,fd->btd** | Biến đổi đặc trưng của từng bước thời gian |
| Đồ thị | adjacency [N,N], features [N,F]; **ij,jf->if** | Tổng hợp đặc trưng các nút theo ma trận kề |

Ở ví dụ đồ thị, nếu \(A_{ij}\) là trọng số cạnh từ nút \(j\) đến nút \(i\), thì \(Y_i=\sum_j A_{ij}X_j\). Đây chỉ là cách tổng hợp tuyến tính theo ma trận kề dạng dày; một mạng GNN thực tế có thể dùng ma trận thưa, thêm self-loop, chuẩn hóa bậc hoặc attention theo cạnh.

Với mô hình dự đoán chuỗi thời gian hoặc ngôn ngữ tự hồi quy, **shape đúng chưa đồng nghĩa xử lý đúng về thời gian**. Còn phải kiểm tra mask, thứ tự token và quy trình tách dữ liệu để tránh sử dụng thông tin tương lai.

## 8. Lỗi thường gặp và cách kiểm tra

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Hai ma trận không nhân được | Trục cuối của A khác trục áp cuối của W | Ghi rõ [N,K] @ [K,M] trước khi chạy |
| bmm báo sai số chiều/batch | Một toán hạng khác 3D hoặc batch không bằng nhau | Kiểm tra **ndim**, **shape**; dùng **matmul** nếu muốn broadcast |
| Chạy không lỗi nhưng kết quả sai | Broadcast ngoài ý muốn hoặc lẫn thứ tự trục | Ghi tên cho từng trục và so shape từng bước |
| Dùng phép **\*** thay **@** | Nhầm nhân từng phần tử với phép co chỉ số | Viết công thức tổng theo \(k\) |
| einsum báo nhãn có kích thước khác nhau | Nhãn bị dùng cho các trục không tương thích | Đối chiếu từng chữ với từng chiều input |
| Nhận tổng thay vì trung bình | Nhãn bị loại bỏ chỉ có nghĩa cộng tổng | Chia cho số phần tử hợp lệ hoặc áp dụng mask |
| Attention ra phân phối sai | Đổi trục K sai hoặc softmax sai chiều | Scores phải là [B,H,Tq,Tk], softmax theo Tk |
| Không nhận được gradient | Không phải leaf, thiếu requires_grad hoặc đã cắt đồ thị | Kiểm tra **requires_grad** và **grad_fn** |
| Dùng quá nhiều bộ nhớ | Ma trận attention bậc hai hoặc broadcast lớn | Đo tensor trung gian, bộ nhớ và profiler |

**Khi chọn API:** dùng **@/matmul** cho phép nhân ma trận thông thường; **bmm** khi cần nhấn mạnh hai tensor 3D có cùng batch; **einsum** khi phép co chỉ số nhiều trục khó hiểu nếu viết bằng nhiều lần chuyển vị, nhân, lấy tổng. Einsum không mặc nhiên nhanh hơn mọi phép nhân khác: hiệu năng phụ thuộc kích thước, kernel, thiết bị và chi phí tạo tensor trung gian.

## 9. Bài tập tự luyện

Hãy giải bằng tay trước khi chạy code. Tất cả các shape được liệt kê theo đúng thứ tự trục.

**Đề bài**

1. A có shape [4,6,8], W có shape [4,8,10]. Viết shape đầu ra của phép nhân theo batch và công thức einsum.
2. X có shape [5,12,64], ma trận trọng số chung W có shape [64,32]. Vì sao không thể gọi **torch.bmm(X,W)**? Hãy nêu hai cách hợp lệ và shape kết quả.
3. A có shape [2,1,3,4], W có shape [1,5,4,6]. Shape của A @ W là gì? Hai chiều batch [2] và [3] ở cùng vị trí có broadcast được không?
4. Q có shape [2,3,7,16], K [2,3,9,16], V [2,3,9,32]. Viết biểu thức einsum cho scores và output của attention, cùng shape của từng tensor.
5. Phân biệt phép **bii->bi**, **bii->b** và **bij->b** đối với tensor [B,N,N].
6. Với X [B,N,K] và trọng số chung W [K,M], gradient của W có shape nào? Tại sao gradient này cộng đóng góp của nhiều mẫu?
7. Một mô hình gộp chuỗi bằng **btd->bd**. Phép tính ấy có phải trung bình token không? Điều gì thay đổi khi chuỗi có padding?

### Tự đối chiếu

1. Kết quả [4,6,10]. Biểu thức **bnk,bkm->bnm**; lấy tổng theo chỉ số k, giữ batch b.
2. **bmm** yêu cầu hai tensor 3D cùng batch. Dùng **X @ W** hoặc **torch.einsum("bnd,df->bnf", X, W)**, cùng ra [5,12,32].
3. Batch [2,1] và [1,5] broadcast thành [2,5]; output [2,5,3,6]. Kích thước 2 và 3 tại cùng chiều không broadcast được vì không bằng nhau và không có chiều bằng 1.
4. Scores: **bhqd,bhkd->bhqk** có shape [2,3,7,9]. Sau softmax trên trục cuối, output: **bhqk,bhkv->bhqv** có shape [2,3,7,32].
5. **bii->bi** lấy đường chéo, ra [B,N]; **bii->b** lấy tổng đường chéo (trace), ra [B]; **bij->b** lấy tổng mọi phần tử trong ma trận, ra [B].
6. Gradient W có shape [K,M], bằng \(\sum_b X_b^\top G_b\); \(W\) là một tham số chung được dùng trong nhiều phép nhân nên các đóng góp phải cộng lại.
7. **btd->bd** là tổng theo trục t. Muốn trung bình, chia cho số token. Nếu có padding, nhân mask trước khi cộng và chia cho **số token hợp lệ của từng mẫu**; cần quy ước riêng với chuỗi rỗng.

## 10. Checklist trước khi đưa phép tính vào mô hình

1. Xác định **ý nghĩa từng trục**, không chỉ con số shape.
2. Kiểm tra hai chiều nhân trong của các ma trận đã khớp.
3. Xác minh batch nào được giữ, batch nào được broadcast và có vô tình trộn các mẫu với nhau hay không.
4. Với einsum, chỉ rõ trục nào ở đầu ra và trục nào sẽ bị cộng tổng.
5. Phân biệt phép nhân ma trận, nhân từng phần tử, lấy tổng, lấy trung bình và lấy đường chéo.
6. Kiểm tra gradient của tham số chung có tổng hợp đóng góp từ các mẫu và vị trí hay không.
7. Đối chiếu phép tính mới với **@** hoặc **bmm** trên một ví dụ nhỏ khi thích hợp.
8. Đo bộ nhớ và thời gian với dữ liệu thực, đặc biệt khi chiều chuỗi, batch hoặc số attention head tăng.

Nắm vững phép nhân theo batch và einsum giúp chuyển đổi chính xác giữa **công thức toán học**, **shape tensor** và **mã triển khai**, từ đó đọc đúng cơ chế attention, phép chiếu và tổng hợp đặc trưng, đồng thời phát hiện lỗi gradient và kích thước trong huấn luyện mạng nơ-ron.
