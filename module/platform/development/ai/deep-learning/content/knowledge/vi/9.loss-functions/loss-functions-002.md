# Binary cross-entropy, multiclass cross-entropy và xử lý logits

Trong học sâu, **hàm mất mát** (loss function) chuyển dự đoán của mạng nơ-ron thành tín hiệu để tối ưu tham số. Với các bài toán phân loại ảnh, âm thanh, văn bản, chuỗi thời gian hoặc nút đồ thị, hai họ hàm được dùng rất nhiều là **binary cross-entropy (BCE)** và **multiclass cross-entropy (CE)**. Cả hai đều liên quan đến xác suất, nhưng cần phân biệt dạng đầu ra, cách chuẩn hóa, định nghĩa nhãn và cách tính gradient.

Một lỗi phổ biến là cho rằng mạng phải xuất ra xác suất trước khi đưa vào hàm loss. Trong thực hành, các hàm loss được triển khai ổn định thường nhận **logits** — điểm số thô, chưa sigmoid hoặc softmax. Bài này giải thích rõ tại sao, kèm công thức, ví dụ tính tay và mã PyTorch.

Đây là một bài của chương **Hàm mất mát** trong module **AI_DEEP_LEARNING**, phục vụ việc thiết kế, huấn luyện và đánh giá mô hình trên nhiều loại dữ liệu, đồng thời so sánh các phương pháp học biểu diễn và tối ưu dựa trên kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **logit**, **xác suất**, **nhãn nhị phân**, **nhãn chỉ số lớp**, **one-hot** và **nhãn đa nhãn**.
2. Giải thích công thức và tính được giá trị BCE, multiclass CE cho những ví dụ nhỏ.
3. Suy ra gradient cơ bản của BCE và softmax CE theo logits; hiểu ảnh hưởng của phép trung bình batch.
4. Dùng đúng **BCEWithLogitsLoss** và **CrossEntropyLoss** của PyTorch, không áp dụng sigmoid/softmax thừa.
5. Chọn đúng shape, dtype, trục lớp, reduction, weight, pos_weight và cách mask nhãn không hợp lệ.
6. Hiểu các rủi ro số học khi lấy log của xác suất, cùng phương pháp log-sum-exp ổn định.
7. Thiết kế đối chiếu thí nghiệm giữa loss, độ chính xác và metric phù hợp cho các kiểu bài toán.

## 1. Xác định kiểu bài toán trước khi chọn loss

Ba kiểu phân loại thường bị nhầm lẫn là:

| Kiểu bài toán | Đầu ra cho một mẫu | Ví dụ | Hàm loss khởi đầu hợp lý |
|---|---|---|---|
| **Nhị phân (binary)** | Một quyết định giữa hai trạng thái | Ảnh có lỗi hay không; một đoạn ghi âm có tiếng nói hay không | BCE với **một logit** |
| **Đa lớp loại trừ nhau (multiclass, single-label)** | Chọn đúng một trong \(C\) lớp | Chọn một trong 10 chữ số; phân loại chủ đề duy nhất cho câu | Softmax cross-entropy với **\(C\) logits** |
| **Đa nhãn (multilabel)** | Mỗi trong \(C\) nhãn có thể xuất hiện độc lập theo mục tiêu | Ảnh chứa cả người và xe; văn bản có nhiều chủ đề | BCE theo **\(C\) logits**, một logit mỗi nhãn |

Giả sử một ảnh có thể có đồng thời **mèo** và **chó**. Nếu dùng softmax CE với ba lớp “mèo”, “chó”, “khác”, mô hình phải phân phối tổng xác suất bằng 1 giữa ba lựa chọn, không diễn tả trực tiếp trường hợp hai nhãn cùng đúng. Nếu bài toán yêu cầu dự đoán từng đối tượng độc lập, ta dùng hai đầu ra sigmoid và BCE cho hai nhãn.

Ngược lại, nếu một mẫu được gán **đúng một** nhãn trong \(C\) lớp, multiclass CE thể hiện sự cạnh tranh giữa các lớp và thường là lựa chọn tự nhiên hơn \(C\) bài toán BCE tách rời.

> **Quy tắc chọn nhanh:** Một nhãn “có/không” → BCE một logit; đúng một lớp trong nhiều lớp → CE nhiều logits; nhiều nhãn có thể cùng đúng → BCE nhiều logits.

## 2. Logits là gì, và chuyển thành xác suất như thế nào?

**Logit** trong ngữ cảnh đầu ra mạng nơ-ron là một điểm số thực *trước khi chuẩn hóa thành xác suất*. Nó có thể âm, bằng 0 hoặc dương, và không bị giới hạn ở khoảng \([0,1]\).

### 2.1. Một logit và hàm sigmoid

Với \(z\in\mathbb{R}\), xác suất dự đoán cho lớp dương là:

\[
\boxed{p=\sigma(z)=\frac{1}{1+e^{-z}}.}
\]

Nếu \(0<p<1\), log-odds là:

\[
\log\frac{p}{1-p}=z.
\]

Vì vậy, trong phân loại nhị phân với một logit, \(z=0\) tương ứng \(p=0.5\); logit dương cho \(p>0.5\), logit âm cho \(p<0.5\).

| Logit \(z\) | \(\sigma(z)\) (xấp xỉ) | Cách đọc |
|---:|---:|---|
| \(-3\) | \(0.0474\) | Mô hình nghiêng mạnh về lớp âm |
| \(-1\) | \(0.2689\) | Nghiêng về lớp âm |
| \(0\) | \(0.5\) | Xác suất lớp dương bằng 0.5 |
| \(1\) | \(0.7311\) | Nghiêng về lớp dương |
| \(3\) | \(0.9526\) | Nghiêng mạnh về lớp dương |

Những giá trị này là **đầu ra của mô hình**; chúng chưa chắc được **hiệu chuẩn xác suất** tốt trên dữ liệu thực tế.

### 2.2. Nhiều logits và hàm softmax

Cho vector logits \(\mathbf z=(z_1,\ldots,z_C)\in\mathbb{R}^C\). Xác suất softmax của lớp \(c\) là:

\[
\boxed{
p_c=\operatorname{softmax}(\mathbf z)_c
=\frac{e^{z_c}}{\sum_{k=1}^{C}e^{z_k}}.
}
\]

Ta có \(p_c>0\) và \(\sum_{c=1}^{C}p_c=1\) trong toán học chính xác. Softmax diễn tả **phân phối trên các lớp loại trừ nhau**.

Ví dụ \(\mathbf z=(2,1,0)\) cho:

\[
\mathbf p\approx(0.665241,\ 0.244728,\ 0.090031).
\]

Nếu cộng cùng một hằng số \(a\) vào tất cả logits:

\[
\operatorname{softmax}(\mathbf z+a\mathbf1)
=\operatorname{softmax}(\mathbf z).
\]

Tính chất này cho phép dịch logits để tính ổn định hơn. Sigmoid cho từng logit độc lập **không có** tính bất biến chung như softmax.

### 2.3. Có cần tính xác suất khi huấn luyện không?

Với PyTorch, câu trả lời thông thường là **không cần tạo xác suất trước loss**:

- **BCEWithLogitsLoss** nhận logits nhị phân/đa nhãn và thực hiện phép toán tương đương sigmoid kết hợp BCE một cách ổn định.
- **CrossEntropyLoss** nhận logits đa lớp và thực hiện phép toán tương đương log-softmax kết hợp negative log-likelihood một cách ổn định.

Sau khi huấn luyện, ta vẫn có thể dùng sigmoid/softmax để **hiển thị xác suất** hoặc dùng ngưỡng/argmax để **suy luận nhãn**. Hãy tách rõ phần huấn luyện và phần diễn giải dự đoán.

## 3. Binary cross-entropy: công thức và trực giác

Cho nhãn mục tiêu \(y\in\{0,1\}\), xác suất lớp dương \(p=\sigma(z)\). Binary cross-entropy là:

\[
\boxed{
\ell_{\mathrm{BCE}}(p,y)
=-\bigl[y\log p+(1-y)\log(1-p)\bigr].
}
\]

Nếu \(y=1\), biểu thức rút gọn thành:

\[
\ell_{\mathrm{BCE}}(p,1)=-\log p.
\]

Nếu \(y=0\), biểu thức thành:

\[
\ell_{\mathrm{BCE}}(p,0)=-\log(1-p).
\]

Loss nhỏ nếu xác suất gán cho nhãn đúng cao, và tăng mạnh nếu mô hình tự tin chọn nhãn sai.

| Mục tiêu \(y\) | Xác suất \(p\) của lớp dương | BCE xấp xỉ |
|---:|---:|---:|
| 1 | 0.9 | \(0.1054\) |
| 1 | 0.1 | \(2.3026\) |
| 0 | 0.1 | \(0.1054\) |
| 0 | 0.9 | \(2.3026\) |

BCE không chỉ áp dụng cho nhãn cứng \(0/1\). Trong một số thiết lập, **soft targets** \(y\in[0,1]\) đại diện một xác suất mục tiêu hoặc giá trị giám sát mềm cũng có thể được dùng nếu ý nghĩa và nguồn nhãn được xác định rõ.

### 3.1. BCE dưới dạng logits, không cần sigmoid tường minh

Thay \(p=\sigma(z)\) vào công thức BCE, ta có:

\[
\ell_{\mathrm{BCE-logits}}(z,y)
=\log(1+e^z)-yz.
\]

Hàm \(\operatorname{softplus}(z)=\log(1+e^z)\) có thể được viết ổn định hơn:

\[
\boxed{
\ell_{\mathrm{BCE-logits}}(z,y)
=\max(z,0)-yz+\log\left(1+e^{-|z|}\right).
}
\]

Công thức này tránh tính trực tiếp \(\log 0\) khi sigmoid của logit rất lớn hoặc rất âm bị làm tròn về 1 hoặc 0.

**Ví dụ tính tay.** Với logit \(z=2\):

\[
\sigma(2)\approx0.880797.
\]

Nếu \(y=1\):

\[
\ell=\log(1+e^{-2})\approx\boxed{0.126928}.
\]

Nếu \(y=0\):

\[
\ell=\log(1+e^2)\approx\boxed{2.126928}.
\]

Một logit duy nhất, nhưng nhãn khác nhau làm loss khác hẳn.

### 3.2. Gradient BCE theo logit

Dùng quy tắc dây chuyền:

\[
\frac{d\ell}{dp}=-\frac yp+\frac{1-y}{1-p},
\qquad
\frac{dp}{dz}=p(1-p).
\]

Nhân hai biểu thức:

\[
\boxed{
\frac{\partial\ell_{\mathrm{BCE-logits}}}{\partial z}
=\sigma(z)-y.
}
\]

Đây là biểu thức quan trọng khi lan truyền ngược: nếu mô hình dự đoán \(p\) cao hơn mục tiêu \(y\), gradient theo \(z\) dương; nếu thấp hơn, gradient âm.

Với \(N\) phần tử hợp lệ và loss trung bình:

\[
L=\frac1N\sum_{i=1}^{N}\ell(z_i,y_i),
\qquad
\boxed{
\frac{\partial L}{\partial z_i}=\frac{\sigma(z_i)-y_i}{N}.
}
\]

Ở đây \(N\) là **số phần tử thực sự được dùng trong phép trung bình**, có thể là số mẫu của nhị phân một logit hoặc số mẫu nhân số nhãn trong BCE đa nhãn.

**Lưu ý:** \(N\) phụ thuộc định nghĩa reduction và mask. Trong PyTorch, BCEWithLogitsLoss với `reduction="mean"` mặc định lấy trung bình trên **tất cả phần tử của tensor loss**, không nhất thiết chỉ trên chiều batch.

## 4. Multiclass cross-entropy: một nhãn trong \(C\) lớp

Xét \(C\ge 2\) lớp loại trừ nhau. Mô hình xuất vector logits \(\mathbf z\in\mathbb R^C\), softmax cho \(\mathbf p\). Nếu nhãn đúng là chỉ số \(t\in\{0,\ldots,C-1\}\), multiclass cross-entropy là:

\[
\boxed{
\ell_{\mathrm{CE}}(\mathbf z,t)
=-\log p_t
=-z_t+\log\left(\sum_{k=0}^{C-1}e^{z_k}\right).
}
\]

Viết nhãn dưới dạng one-hot \(\mathbf y\), với \(y_c=1\) khi \(c=t\), ta được:

\[
\ell_{\mathrm{CE}}=-\sum_{c=0}^{C-1}y_c\log p_c.
\]

Nếu mục tiêu là phân phối mềm \(\mathbf q\) có \(q_c\ge0\) và \(\sum_c q_c=1\), công thức tổng quát là:

\[
\ell_{\mathrm{softCE}}(\mathbf z,\mathbf q)
=-\sum_{c=0}^{C-1}q_c\log p_c.
\]

Khi sử dụng soft targets, cần bảo đảm target thực sự là phân phối hợp lệ; một số API chỉ tính số học mà không tự xác nhận toàn bộ giới hạn trên.

### 4.1. Ví dụ ba lớp

Với \(\mathbf z=(2,1,0)\), nhãn đúng là lớp đầu tiên \(t=0\):

\[
\begin{aligned}
p_0&=\frac{e^2}{e^2+e^1+e^0}\approx0.665241,\\
\ell_{\mathrm{CE}}
&=-\log(0.665241)
\approx\boxed{0.407606}.
\end{aligned}
\]

Nếu giữ logits nhưng đổi nhãn đúng thành lớp cuối cùng \(t=2\):

\[
\ell=-\log(0.090031)\approx\boxed{2.407606}.
\]

Loss phạt mạnh hơn khi mô hình đặt xác suất thấp cho nhãn đúng.

### 4.2. Gradient softmax CE theo logits

Với \(p_c=\operatorname{softmax}(\mathbf z)_c\), ta có:

\[
\boxed{
\frac{\partial\ell_{\mathrm{CE}}}{\partial z_c}
=p_c-y_c,
}
\]

trong đó \(\mathbf y\) là one-hot hoặc phân phối mềm hợp lệ có tổng bằng 1.

Với batch \(B\) mẫu, loss không trọng số và giảm bằng trung bình theo mẫu:

\[
L=\frac1B\sum_{i=1}^{B}\ell_i,\qquad
\boxed{
\frac{\partial L}{\partial Z}
=\frac{P-Y}{B}.
}
\]

\(Z,P,Y\in\mathbb R^{B\times C}\). Đạo hàm này là đầu vào thuận tiện của backward lớp tuyến tính:

\[
Z=HW^\top+\mathbf b,
\]

\[
\nabla_W L=\left(\frac{P-Y}{B}\right)^\top H,
\qquad
\nabla_{\mathbf b}L=\sum_i\frac{P_i-Y_i}{B}.
\]

**Không chia thêm \(B\) lần nữa** sau khi đã nhận gradient từ loss trung bình. Nếu có class weights, label smoothing, ignored labels, soft targets khác hoặc reduction khác, phải suy ra hệ số theo đúng loss đang dùng.

### 4.3. Nhãn chỉ số khác với nhãn one-hot

Cho \(B=2\), \(C=3\), nhãn chỉ số có thể là:

~~~python
targets = torch.tensor([0, 2], dtype=torch.long)  # shape [2]
~~~

Nếu dùng one-hot, target sẽ có shape \([2,3]\):

~~~text
[[1, 0, 0],
 [0, 0, 1]]
~~~

PyTorch CrossEntropyLoss thường hiệu quả và dễ dùng nhất với **chỉ số lớp dạng int64**. Nó cũng có thể nhận phân phối mục tiêu dạng số thực cùng shape với logits trong các phiên bản hỗ trợ soft targets, nhưng phải phân biệt rõ hai trường hợp vì quy tắc `ignore_index` chỉ áp dụng cho target dạng chỉ số lớp.

## 5. Tính loss ổn định trên logits: softplus và log-sum-exp

### 5.1. Vấn đề overflow và underflow

Nếu tính softmax trực tiếp bằng \(\exp(z_c)\), một logit lớn có thể gây tràn số. Ví dụ trong số học dấu phẩy động hữu hạn, \(e^{1000}\) không thể biểu diễn bằng nhiều kiểu dữ liệu thông dụng.

Cách ổn định cho log-sum-exp là chọn \(m=\max_k z_k\):

\[
\boxed{
\operatorname{LSE}(\mathbf z)
=m+\log\left(\sum_{k=0}^{C-1}e^{z_k-m}\right).
}
\]

Các số mũ \(z_k-m\le0\), giúp tránh overflow do số mũ lớn. Với các logits hữu hạn thông thường, biểu thức tương đương toán học với \(\log\sum_k e^{z_k}\).

Từ đó:

\[
\boxed{
\ell_{\mathrm{CE}}(\mathbf z,t)
=\operatorname{LSE}(\mathbf z)-z_t.
}
\]

Tính CE qua log-sum-exp hoặc log-softmax giúp hạn chế các phép \(\log(0)\) do xác suất bị làm tròn.

### 5.2. Các tổ hợp API đúng và sai

| Dự đoán của mô hình | Loss PyTorch | Quy tắc |
|---|---|---|
| Logits nhị phân \([B]\) hoặc \([B,1]\) | `BCEWithLogitsLoss` | **Đưa logits trực tiếp** vào loss. |
| Xác suất nhị phân \([0,1]\) | `BCELoss` | Chỉ dùng khi đầu vào đúng là xác suất và có lý do cụ thể; thường ưu tiên phiên bản với logits. |
| Logits đa lớp \([B,C]\) | `CrossEntropyLoss` | **Đưa logits trực tiếp** vào loss, không softmax trước. |
| Log-probability đa lớp \([B,C]\) | `NLLLoss` | Đầu vào phải là **log-probability**, thường từ `log_softmax`. |
| Logits nhiều nhãn \([B,C]\) | `BCEWithLogitsLoss` | Sigmoid và BCE độc lập theo nhãn trong một lời gọi. |

Hai lỗi nghiêm trọng:

~~~python
# SAI về mặt giao diện loss: sigmoid trước BCEWithLogitsLoss.
loss = F.binary_cross_entropy_with_logits(torch.sigmoid(logits), targets)

# SAI về mặt giao diện loss: softmax trước CrossEntropyLoss.
loss = F.cross_entropy(torch.softmax(logits, dim=1), labels)
~~~

Hai biểu thức trên có thể vẫn chạy vì đầu vào có shape hợp lệ, nhưng loss sẽ **diễn giải xác suất như logits**, dẫn đến hàm mục tiêu và gradient khác dự kiến.

Cách đúng:

~~~python
loss_binary = F.binary_cross_entropy_with_logits(binary_logits, binary_targets)
loss_multi = F.cross_entropy(multiclass_logits, class_indices)
~~~

Đôi khi cần xác suất để tính metric/hiển thị:

~~~python
with torch.no_grad():
    p_binary = torch.sigmoid(binary_logits)
    p_multiclass = torch.softmax(multiclass_logits, dim=1)
~~~

Đoạn mã ở trên là minh họa giả định các tensor đã tồn tại và có shape phù hợp; xác suất chỉ phục vụ đánh giá/hiển thị ở đây.

## 6. PyTorch: shape, dtype và reduction

### 6.1. Binary và multilabel: BCEWithLogitsLoss

Khi có một logit mỗi mẫu:

~~~python
import torch
import torch.nn.functional as F

logits = torch.tensor([2.0, -1.0, 0.0], requires_grad=True)
targets = torch.tensor([1.0, 0.0, 1.0])   # float, cùng shape [3]

loss = F.binary_cross_entropy_with_logits(
    logits, targets, reduction="mean"
)
loss.backward()

print(f"loss={loss.item():.6f}")  # khoảng 0.377779
print(logits.grad)               # khoảng [-0.039734, 0.089647, -0.166667]
~~~

Giải thích:

\[
L=\frac{\log(1+e^{-2})+\log(1+e^{-1})+\log2}{3}
\approx0.377779.
\]

Với BCEWithLogitsLoss, **logits và targets phải có cùng shape**. Khi mô hình trả \([B,1]\), đừng vô tình đưa target \([B]\) làm đầu vào; hãy tổ chức hai tensor cùng shape, ví dụ `targets.float().unsqueeze(1)`.

Đối với **multilabel** \(C\) nhãn trên mỗi mẫu:

~~~python
import torch
import torch.nn.functional as F

# Hai mẫu, ba nhãn. Mẫu 1 có đồng thời nhãn 0 và 2.
logits = torch.tensor([
    [2.0, -1.0, 0.8],
    [-0.5, 1.3, 0.2],
], requires_grad=True)                  # [B=2, C=3]

targets = torch.tensor([
    [1.0, 0.0, 1.0],
    [0.0, 1.0, 0.0],
])                                       # [2, 3] float

loss = F.binary_cross_entropy_with_logits(logits, targets)
loss.backward()

print(loss.item())
print(logits.grad.shape)                 # torch.Size([2, 3])
~~~

**Mặc định:** BCE đa nhãn trung bình trên \(B\times C\) phần tử. Nếu muốn mỗi mẫu có trọng số giống nhau sau khi một số nhãn bị mask, phải định nghĩa lại reduction theo quy tắc nhiệm vụ.

### 6.2. Multiclass: CrossEntropyLoss

~~~python
import torch
import torch.nn.functional as F

# B=2 mẫu, C=3 lớp. Không cần softmax.
logits = torch.tensor([
    [2.0, 1.0, 0.0],
    [0.0, 0.0, 0.0],
], requires_grad=True)

labels = torch.tensor([0, 2], dtype=torch.long)

loss = F.cross_entropy(logits, labels, reduction="mean")
loss.backward()

print(f"loss={loss.item():.6f}")  # khoảng 0.753109
print(logits.grad.shape)         # torch.Size([2, 3])
~~~

Vì mẫu thứ nhất có CE khoảng \(0.407606\), mẫu thứ hai có ba logits bằng nhau nên CE bằng \(\log3\approx1.098612\). Trung bình:

\[
L=\frac{0.407606+1.098612}{2}
\approx\boxed{0.753109}.
\]

Trong bài toán chọn **một trong \(C\) lớp**, nhãn là vector chỉ số \([B]\), không cần ép sang dạng one-hot; với soft-target CE, target phải là một phân phối số thực \([B,C]\).

### 6.3. Shape theo tác vụ

| Tác vụ | Shape logits | Shape target | Loss điển hình |
|---|---|---|---|
| Binary classification | \([B]\) hoặc \([B,1]\) | **Cùng shape** dạng float, giá trị 0/1 | BCEWithLogitsLoss |
| Multiclass classification | \([B,C]\) | \([B]\), kiểu long, chỉ số \([0,C-1]\) | CrossEntropyLoss |
| Multilabel classification | \([B,C]\) | \([B,C]\), kiểu float 0/1 | BCEWithLogitsLoss |
| Binary segmentation | \([B,1,H,W]\) | \([B,1,H,W]\), kiểu float | BCEWithLogitsLoss |
| Multiclass segmentation | \([B,C,H,W]\) | \([B,H,W]\), kiểu long | CrossEntropyLoss |
| Phân loại token | \([B,T,C]\) | \([B,T]\), kiểu long | CrossEntropyLoss sau khi chuyển chiều lớp hoặc reshape |

Với `CrossEntropyLoss`, **chiều lớp phải là chiều 1** theo quy ước tensor \([N,C,\ldots]\). Nếu logits từ Transformer có \([B,T,C]\), có thể chuyển thành \([B,C,T]\), hoặc gộp hai chiều đầu thành \([B\times T,C]\) và target tương ứng thành \([B\times T]\).

Đoạn mã minh họa:

~~~python
# logits: [B, T, C] và target_ids: [B, T]
# Các tensor được tạo ở trước đó trong mô hình Transformer.
B, T, C = logits.shape

loss = F.cross_entropy(
    logits.reshape(B * T, C),
    target_ids.reshape(B * T),
    ignore_index=-100,
)
~~~

Giả định `target_ids` dùng **-100** để đánh dấu token padding/không tính loss và có ít nhất một token hợp lệ.

### 6.4. Reduction và mẫu số

PyTorch dùng một số quy tắc phổ biến:

- `reduction="none"`: trả loss từng phần tử hoặc từng vị trí, chưa gộp.
- `reduction="sum"`: cộng các loss thành một vô hướng.
- `reduction="mean"`: lấy trung bình theo quy tắc của hàm loss.

**Không giả định hai hàm có cùng mẫu số** trong mọi cấu hình. Với BCE không có mask/weight, `mean` chia số phần tử đầu ra. Với multiclass CE không trọng số, target chỉ số và `ignore_index`, `mean` tính trên các vị trí mục tiêu hợp lệ. Khi dùng **class weights** trên target dạng chỉ số, mẫu số của CE `mean` trong PyTorch phụ thuộc **tổng trọng số của các mục tiêu hợp lệ**, không chỉ số mẫu.

Khi ghi loss theo epoch hoặc tích lũy gradient qua các microbatch khác số mẫu, nên dùng `sum` và chia theo mẫu số đã xác định của toàn batch/epoch để tránh gộp sai.

## 7. Hệ số mất cân bằng lớp: weight và pos_weight

Trong dữ liệu thực tế, tỷ lệ lớp có thể rất chênh lệch: chỉ một phần nhỏ ảnh có lỗi, một số nhãn âm thanh hiếm, hay một số chủ đề văn bản rất ít xuất hiện. **Class imbalance** có thể khiến mô hình ưu tiên lớp phổ biến nếu chỉ tối ưu loss trung bình thông thường.

Có thể xử lý bằng lấy mẫu, trọng số loss, điều chỉnh ngưỡng, tăng dữ liệu hoặc thay đổi đánh giá. Mỗi cách thay đổi mục tiêu tối ưu hoặc cách dùng mô hình theo cách riêng.

### 7.1. pos_weight của BCEWithLogitsLoss

Với nhãn cứng \(y\in\{0,1\}\), \(\alpha>0\), BCE có trọng số lớp dương dạng:

\[
\boxed{
\ell_\alpha(z,y)=
-\alpha y\log\sigma(z)
-(1-y)\log(1-\sigma(z)).
}
\]

Hệ số \(\alpha\) được PyTorch biểu diễn bằng **pos_weight**. Nó nhân vào **thành phần loss của nhãn dương**, không đơn thuần nhân cả loss cho mọi mẫu.

Ví dụ \(z=0\Rightarrow p=0.5\):

- Với \(y=1\), \(\alpha=3\): loss bằng \(3\log2\approx2.0794\).
- Với \(y=0\), \(\alpha=3\): loss vẫn bằng \(\log2\approx0.6931\).

Với bài toán nhiều nhãn, có thể dùng một \(\alpha_c\) cho mỗi nhãn \(c\):

~~~python
import torch
import torch.nn.functional as F

# logits, targets đều có shape [B, 3].
pos_weight = torch.tensor([1.0, 4.0, 2.0])

loss = F.binary_cross_entropy_with_logits(
    logits, targets,
    pos_weight=pos_weight,
    reduction="mean",
)
~~~

Trong đoạn này `logits` và `targets` là các tensor có sẵn và đúng shape. Đối với segmentation và nhiều chiều không gian, cần kiểm tra quy tắc **broadcasting của pos_weight**; vector \([C]\) không tự động tương ứng chiều lớp trong mọi layout \([B,C,H,W]\). Khi cần một trọng số cho mỗi kênh trong \([B,C,H,W]\), có thể dùng shape \([1,C,1,1]\).

Một giá trị khởi đầu thường gặp cho \(\alpha\) là tỷ lệ **số âm / số dương trong dữ liệu train**, nhưng đó chỉ là heuristic: cần xét metric mục tiêu, độ ổn định huấn luyện và cách lấy mẫu. Tăng `pos_weight` không bảo đảm recall tăng trong mọi thiết lập, cũng không tự hiệu chuẩn xác suất đầu ra.

### 7.2. weight của CrossEntropyLoss

Với nhãn chỉ số \(t\) và trọng số lớp \(w_t>0\):

\[
\ell_{\mathrm{weightedCE}}(\mathbf z,t)
=-w_t\log p_t.
\]

Ví dụ với ba lớp, có thể dùng:

~~~python
import torch
import torch.nn.functional as F

class_weights = torch.tensor([1.0, 2.0, 4.0])

loss = F.cross_entropy(
    logits, labels,
    weight=class_weights,
    reduction="mean",
)
~~~

Đoạn mã giả định logits có shape \([B,3]\) và labels là chỉ số long \([B]\). Trong trường hợp target dạng **chỉ số lớp**, `mean` chia theo **tổng trọng số của các mẫu hợp lệ**, không phải mặc định \(B\). Vì vậy, nếu hai batch có cơ cấu lớp khác nhau, trung bình loss qua batch có thể không cùng ý nghĩa; khi cần tổng hợp đúng toàn epoch phải lưu tử số và mẫu số theo quy ước.

### 7.3. Chọn metric khi lớp hiếm

Accuracy có thể cao ngay cả khi mô hình không nhận ra lớp hiếm. Ngoài loss, hãy đo các metric phù hợp như:

- **Precision/recall, F1 theo lớp**, macro-F1 nếu muốn quan tâm đến các lớp.
- **Confusion matrix** với multiclass.
- **PR-AUC** cho bài toán nhị phân hiếm, khi cách định nghĩa đường precision-recall phù hợp.
- **IoU/Dice** với segmentation, cùng quy tắc xử lý lớp nền và vùng bỏ qua.
- **Recall@k** cho retrieval hoặc ranking, nếu bài toán thực sự là xếp hạng.

Đánh giá trên tập validation phù hợp và giữ test set cho kết luận cuối; mọi thay đổi weight, ngưỡng hoặc sampler phải được so sánh dưới cùng định nghĩa metric.

## 8. Masking, nhãn thiếu và padding

Các tác vụ ảnh phân đoạn, văn bản hoặc chuỗi thời gian có thể chứa vị trí không được gán nhãn, vùng không hợp lệ hay token padding. Nếu xem chúng như nhãn thật, gradient sẽ bị sai lệch.

### 8.1. Multiclass CE với ignore_index

PyTorch cho phép bỏ qua một chỉ số nhãn đặc biệt đối với target dạng chỉ số:

~~~python
import torch
import torch.nn.functional as F

# 2 chuỗi, 4 vị trí, 3 lớp. Dùng -100 cho padding.
logits = torch.randn(2, 4, 3, requires_grad=True)
target_ids = torch.tensor([
    [0, 2, 1, -100],
    [1, 0, -100, -100],
])

flat_logits = logits.reshape(-1, 3)
flat_targets = target_ids.reshape(-1)

valid_count = (flat_targets != -100).sum()
if valid_count.item() == 0:
    raise ValueError("Batch không có nhãn hợp lệ")

loss_sum = F.cross_entropy(
    flat_logits, flat_targets,
    ignore_index=-100,
    reduction="sum",
)
loss = loss_sum / valid_count
loss.backward()

print(valid_count.item())   # 5
~~~

Đây là CE **không trọng số**, trung bình theo số token hợp lệ. Nếu có class weights và muốn khớp chính xác `reduction="mean"` của CrossEntropyLoss với target chỉ số, cần dùng **tổng trọng số mục tiêu hợp lệ** làm mẫu số, thay vì `valid_count`.

### 8.2. BCE đa nhãn với mask thủ công

BCEWithLogitsLoss không cung cấp một `ignore_index` tương tự CE target chỉ số. Với BCE, có thể tính loss từng vị trí rồi nhân mask:

~~~python
import torch
import torch.nn.functional as F

# B=2, C=3. Mask True nghĩa là nhãn ở vị trí đó hợp lệ.
logits = torch.tensor([
    [2.0, -1.0, 0.4],
    [0.8,  0.1, -0.2],
], requires_grad=True)

targets = torch.tensor([
    [1.0, 0.0, 0.0],
    [1.0, 0.0, 1.0],
])

valid = torch.tensor([
    [True, True, False],
    [True, False, True],
])

element_loss = F.binary_cross_entropy_with_logits(
    logits, targets, reduction="none"
)

denom = valid.sum()
if denom.item() == 0:
    raise ValueError("Không có nhãn hợp lệ")

loss = (element_loss * valid.to(element_loss.dtype)).sum() / denom
loss.backward()
~~~

Ở đây mẫu số là **số phần tử nhãn hợp lệ**, nên mỗi vị trí hợp lệ có trọng số bằng nhau. Nếu muốn mỗi mẫu có trọng số ngang nhau dù số nhãn quan sát khác nhau, hãy giảm loss theo từng mẫu trước, rồi lấy trung bình các mẫu hợp lệ.

**Quan trọng:** mask phải đúng shape và rõ nghĩa, không để broadcasting ngoài ý muốn làm mất vị trí hoặc lặp trọng số.

## 9. Một logit BCE và hai logits CE có liên hệ gì?

Với hai lớp loại trừ nhau, có thể mô hình hóa bằng:

- **Một logit** \(a\), xác suất lớp 1 là \(\sigma(a)\), tối ưu bằng BCEWithLogitsLoss.
- **Hai logits** \(z_0,z_1\), xác suất lớp 1 là softmax:
  
  \[
  p_1=\frac{e^{z_1}}{e^{z_0}+e^{z_1}}
  =\sigma(z_1-z_0).
  \]

Vì thế, nếu đặt \(a=z_1-z_0\), BCE một logit và CE hai logits cho **cùng xác suất** và **cùng giá trị negative log-likelihood** cho nhãn nhị phân trong trường hợp không trọng số và cùng reduction.

Điều này **không có nghĩa hai mạng có cùng tham số hoặc đường tối ưu**. Mô hình hai logits có hai vector tham số đầu ra và tính bất biến khi cộng chung một hằng số vào hai logits; mô hình một logit dùng một vector tham số. Regularization, cách khởi tạo, trọng số lớp và chi phí tính toán có thể khác nhau.

Ví dụ:

\[
(z_0,z_1)=(1,3)\quad\Rightarrow\quad
p_1=\sigma(3-1)=\sigma(2)\approx0.880797.
\]

Nếu nhãn đúng là lớp 1, loss CE hai logits bằng BCE một logit \(a=2\), khoảng \(0.126928\).

Trong thực hành phân loại nhị phân thông thường, một logit có thể giúp giao diện đơn giản hơn, nhưng hai logits cũng có thể hợp lệ nếu thiết kế theo bài toán đa lớp thống nhất.

## 10. Suy luận, ngưỡng quyết định và hiệu chuẩn

Loss chỉ xác định cách học điểm số. **Quy tắc quyết định nhãn** là một lựa chọn bổ sung.

### 10.1. Binary: threshold trên xác suất hoặc logits

Với xác suất \(p=\sigma(z)\), quyết định lớp 1 ở ngưỡng \(\tau\in(0,1)\):

\[
\widehat y=\mathbb1[p\ge\tau].
\]

Tương đương so sánh trên logit:

\[
\boxed{
\widehat y=\mathbb1\left[z\ge\log\frac{\tau}{1-\tau}\right].
}
\]

Đặc biệt, \(\tau=0.5\) tương đương ngưỡng **logit = 0**. Nếu độ nhạy và độ chính xác dương có chi phí khác nhau, có thể chọn \(\tau\) qua tập validation. Không nên lấy \(\tau=0.5\) làm lựa chọn tối ưu trong mọi ứng dụng.

### 10.2. Multiclass: argmax

Với \(C\) lớp loại trừ nhau:

\[
\widehat y=\arg\max_c z_c=\arg\max_c p_c.
\]

Bởi vì softmax bảo toàn thứ tự logits, khi chỉ cần nhãn dự đoán ta có thể lấy **argmax trực tiếp trên logits** mà không cần tính softmax.

### 10.3. Multilabel: ngưỡng cho từng nhãn

Với \(C\) logit độc lập \(z_c\), có thể áp dụng \(C\) ngưỡng \(\tau_c\), mỗi nhãn được dự đoán dương khi \(\sigma(z_c)\ge\tau_c\). Ngưỡng có thể khác nhau giữa các lớp do tần suất, chi phí lỗi hoặc yêu cầu nghiệp vụ.

Đừng mặc định tổng xác suất sigmoid đa nhãn phải bằng 1. Các nhãn có thể cùng đúng, nên mỗi xác suất biểu thị một câu hỏi riêng.

### 10.4. Loss thấp không bảo đảm xác suất đã được hiệu chuẩn

Cross entropy khuyến khích phân phối dự đoán phù hợp nhãn trong kỳ vọng khi các giả định phù hợp, nhưng mạng học sâu vẫn có thể tự tin quá mức hoặc chưa tự tin đủ trong thực tế. Nên theo dõi thêm **reliability diagram**, **Brier score** hoặc **expected calibration error (ECE)** khi đầu ra xác suất được dùng cho quyết định.

Những biện pháp như temperature scaling được xác định trên tập validation thích hợp. Với mô hình multiclass, chia logits cho \(T>0\) trước softmax thay đổi độ sắc của xác suất mà không đổi thứ tự lớp. Điều chỉnh ngưỡng, class weights hoặc pos_weight đều có thể làm thay đổi ý nghĩa đầu ra và cần đánh giá lại.

## 11. So sánh BCE và CE qua thí nghiệm

Một quy trình so sánh có thể bắt đầu từ bộ phân loại ảnh có hai nhãn “có lỗi/không lỗi” và mở rộng sang “nhiều loại lỗi” hoặc “một ảnh chứa nhiều lỗi cùng lúc”. Việc chọn loss phải dựa vào **cấu trúc nhãn**, không chỉ số lượng lớp.

| Câu hỏi thí nghiệm | Quan sát nên ghi | Rủi ro cần kiểm soát |
|---|---|---|
| Một logit BCE hay hai logits CE cho phân loại nhị phân? | Validation loss, precision/recall, PR-AUC, độ hiệu chuẩn, tốc độ huấn luyện | Giữ dữ liệu, split, kiến trúc nền và ngân sách tối ưu tương đương. |
| BCE có `pos_weight` có cải thiện lớp hiếm? | Recall và precision theo ngưỡng, PR-AUC, confusion matrix | Trọng số thay đổi mục tiêu tối ưu; cần chọn ngưỡng trên validation. |
| CE có class weights có cải thiện macro-F1? | Per-class F1, macro-F1, accuracy, loss | Class weights, sampler và cách reduction tương tác; không dùng test để chỉnh. |
| Label smoothing cải thiện tổng quát hóa? | NLL validation, accuracy, calibration, lỗi lớp hiếm | Gradient và độ tin cậy đầu ra thay đổi; kiểm soát cùng seed/split. |
| Dữ liệu có nhiều nhãn nhưng bị ép thành một lớp? | Recall theo nhãn, mẫu bị bỏ sót, chất lượng nhãn | Dạng target và loss không phản ánh đúng sự thật. |

Khi huấn luyện trên âm thanh, văn bản, chuỗi thời gian và đồ thị, có thể thay bộ mã hóa đặc trưng phía trước đầu ra, nhưng các quy tắc BCE/CE về logits, shape và reduction vẫn tương tự. Với segmentation, token classification hoặc sequence modeling, phải bổ sung masking và quy tắc gộp vị trí.

### 11.1. Một vòng lặp huấn luyện đúng giao diện

~~~python
import torch
import torch.nn.functional as F

# Ví dụ phân loại 4 lớp. Train loader và model đã được khởi tạo.
for features, labels in train_loader:
    model.train()
    optimizer.zero_grad(set_to_none=True)

    logits = model(features)             # [B, 4]
    loss = F.cross_entropy(logits, labels.long())

    loss.backward()
    optimizer.step()

    # Metric để theo dõi: không cần softmax cho argmax.
    correct = (logits.detach().argmax(dim=1) == labels).sum().item()
    batch_size = labels.numel()
    # Gộp correct và batch_size qua các batch để tính accuracy.
~~~

Đoạn mã trên là **mẫu tích hợp**: các biến `train_loader`, `model`, `optimizer` đã được tạo ở chương trình thực tế và tensor nằm cùng device. Trong triển khai thật, gọi `model.train()` một lần trước vòng lặp cũng được; với validation cần `model.eval()` và ngữ cảnh không cần gradient. Để báo loss trung bình epoch đúng, phải gộp theo mẫu số của loss đã chọn.

### 11.2. Theo dõi các biến động số

Nên ghi:

- Train/validation loss theo epoch và bước tối ưu, cùng định nghĩa reduction.
- Learning rate, gradient norm và tỷ lệ xuất hiện NaN/Inf.
- Metric theo lớp/nhóm và số mẫu hợp lệ.
- Phân phối logits hoặc độ tự tin trên tập đánh giá, đặc biệt khi cân bằng lớp thay đổi.
- Tên kiến trúc, phiên bản dữ liệu/nhãn, seed, bộ tiền xử lý, cấu hình class weights và checkpoint.

Nếu loss tăng đột ngột trong khi các xác suất bị bão hòa, cần kiểm tra logits, learning rate, dữ liệu lỗi, mask và phép tính số trước khi kết luận mô hình quá kém.

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Đầu ra đã sigmoid rồi đưa vào BCEWithLogitsLoss | Loss diễn giải xác suất thành logits | Bỏ sigmoid trước loss. |
| Đầu ra đã softmax rồi đưa vào CrossEntropyLoss | CE nhận xác suất như logits và làm thay đổi objective | Dùng logits trực tiếp. |
| CE báo lỗi shape target | Dùng one-hot khi API mong chỉ số lớp hoặc chiều lớp sai | Với target chỉ số: logits \([B,C]\), target long \([B]\). |
| BCE báo shape khác nhau | Logits \([B,1]\), target \([B]\) | Chuẩn hóa target thành \([B,1]\), giữ float. |
| Loss có NaN hoặc Inf | Log xác suất 0 trong phép tự viết; giá trị dữ liệu lỗi; overflow | Dùng loss nhận logits, kiểm tra dữ liệu và tính hữu hạn. |
| CE nhiều lớp nhưng nhãn có nhiều số 1 | Bài toán thực ra là multilabel | Dùng BCE nhiều logits nếu mỗi nhãn có thể cùng xuất hiện. |
| Accuracy cao nhưng bỏ sót lớp hiếm | Mất cân bằng lớp và ngưỡng quyết định | Đo precision/recall/F1/PR-AUC, thử weight, sampler hoặc điều chỉnh ngưỡng. |
| Loss bị nhỏ/nhân sai hệ số | Mean theo số phần tử, số token, tổng weights bị hiểu sai | Xác định reduction và mẫu số trước khi viết code tổng hợp. |
| Padding làm gradient sai | Các vị trí vô nghĩa bị tính loss | Dùng ignore_index cho CE hoặc mask thủ công cho BCE. |
| Kết quả giữa các microbatch khác batch lớn | Mẫu số khác, BatchNorm hoặc loss liên kết giữa mẫu | Chuẩn hóa đúng tổng mục tiêu và xem các phụ thuộc liên mẫu. |
| Sigmoid với \(\tau=0.5\) dự đoán quá nhiều hoặc quá ít | Chi phí lỗi và phân phối lớp thực tế khác | Chọn ngưỡng trên validation và kiểm tra calibration. |
| Gradient rất nhỏ dù chưa học tốt | Logits bão hòa, trọng số sai, mất cân bằng, lỗi mask hoặc phần trước model | Kiểm tra mô hình, phân phối logits, nhãn và luồng gradient. |

## 13. Bài tập thực hành

**Bài 1 — Phân loại kiểu nhiệm vụ.** Xét ba dữ liệu: (a) mỗi ảnh thuộc đúng một trong 8 loại động vật; (b) mỗi ảnh có thể chứa nhiều trong 5 nhãn vật thể; (c) một sensor cảnh báo “bất thường/không”. Hãy chọn số logits đầu ra và hàm loss cho từng bài toán.

**Bài 2 — BCE và gradient.** Với một logit \(z=0\), nhãn \(y=1\), tính \(p\), BCE và \(d\ell/dz\). Nếu batch gồm hai mẫu có logits \(z=(0,0)\), nhãn \(y=(1,0)\), gradient của **mean BCE** theo từng logit là gì?

**Bài 3 — Multiclass CE.** Với logits \((2,1,0)\) và nhãn đúng là lớp 0, tính softmax (xấp xỉ), CE và gradient theo ba logits. Nếu có 4 mẫu được tính loss trung bình, gradient riêng của mẫu này cần nhân hệ số nào?

**Bài 4 — Nhận diện lỗi API.** Đánh giá đoạn mã sau cho phân loại 3 lớp; nêu ít nhất hai vấn đề:

~~~python
prob = torch.softmax(model(x), dim=1)
target = torch.tensor([[1, 0, 0], [0, 1, 0]])
loss = F.cross_entropy(prob, target)
~~~

Hãy viết lại với logits \([2,3]\) và nhãn chỉ số hai mẫu.

**Bài 5 — Nhãn thiếu.** Một batch gồm 2 câu, mỗi câu 5 token, tổng cộng 7 token hợp lệ. Nếu CE có `reduction="sum"` trên vị trí hợp lệ là \(14\), giá trị CE trung bình theo token hợp lệ là bao nhiêu? Nếu có class weights, tại sao phép chia 7 có thể khác với `CrossEntropyLoss(weight=..., reduction="mean")`?

**Bài 6 — Class imbalance.** Một bài toán nhị phân có 100 mẫu dương và 900 mẫu âm trong tập train. Hãy tính một giá trị khởi đầu cho `pos_weight`; giải thích tại sao điều đó không quyết định luôn ngưỡng phân loại tốt nhất và cần xem metric nào.

**Bài 7 — Hai logits và một logit.** Với \((z_0,z_1)=(1,3)\), hãy tính xác suất lớp 1 từ softmax hai logits. Một logit đơn \(a\) bằng bao nhiêu để sigmoid cho cùng xác suất? Giá trị BCE một logit và CE hai logits có quan hệ gì khi nhãn đúng là 1?

**Bài 8 — Loss trên ảnh phân đoạn.** Với output \([B,1,H,W]\) và target cùng shape có giá trị 0/1, dùng loss nào? Nếu output là \([B,5,H,W]\) và target là \([B,H,W]\) dạng chỉ số 0–4, dùng loss nào? Khi có vùng pixel không gán nhãn, cần xử lý ra sao?

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. (a) \(8\) logits, CrossEntropyLoss; (b) \(5\) logits, BCEWithLogitsLoss nhiều nhãn; (c) một logit, BCEWithLogitsLoss.
2. \(p=\sigma(0)=0.5\), \(\ell=-\log(0.5)=\log2\approx0.693147\), đạo hàm \(0.5-1=-0.5\). Hai mẫu mean BCE: \(\partial L/\partial z=(-0.5/2,\ 0.5/2)=(-0.25,0.25)\).
3. \(p\approx(0.665241,0.244728,0.090031)\), CE \(\approx0.407606\); gradient theo logits một mẫu \(\approx(-0.334759,0.244728,0.090031)\). Với bốn mẫu trung bình không trọng số, đóng góp gradient của mẫu cần chia \(4\).
4. Softmax trước CrossEntropyLoss là sai giao diện; target một-hot dạng integer \([B,C]\) không phải dạng chỉ số lớp hay soft targets float hợp lệ. Dùng:
   
   ~~~python
   logits = model(x)                         # [2, 3]
   labels = torch.tensor([0, 1], dtype=torch.long)
   loss = F.cross_entropy(logits, labels)
   ~~~

5. CE trung bình theo token hợp lệ \(=14/7=2\). Với class weights và nhãn chỉ số, mẫu số của weighted mean CE phụ thuộc **tổng trọng số lớp của nhãn hợp lệ**, không chỉ số token.
6. Heuristic \(\alpha=N_{\mathrm{negative}}/N_{\mathrm{positive}}=900/100=9\). Cần đánh giá precision/recall, F1, PR-AUC theo tập validation và kiểm tra calibration/chi phí sai; ngưỡng phù hợp có thể khác 0.5.
7. \(p_1=\sigma(z_1-z_0)=\sigma(2)\approx0.880797\); một logit \(a=2\). Với nhãn đúng là 1, cả hai loss không trọng số bằng \(-\log p_1\approx0.126928\) khi quy tắc reduction tương ứng giống nhau.
8. Binary segmentation: BCEWithLogitsLoss, target float cùng shape. Multiclass segmentation: CrossEntropyLoss với logits \([B,5,H,W]\) và target long \([B,H,W]\). Với vùng bỏ qua, dùng mask hoặc `ignore_index` phù hợp và tính loss trên pixel hợp lệ.

</details>

## Ghi nhớ khi áp dụng

- **BCE** phù hợp với mỗi quyết định nhị phân hoặc mỗi nhãn độc lập; **multiclass CE** phù hợp với đúng một lớp trong tập lớp loại trừ nhau.
- **Logits là điểm số chưa chuẩn hóa**. Dùng **BCEWithLogitsLoss** và **CrossEntropyLoss** trực tiếp trên logits để có độ ổn định số và gradient đúng với mục tiêu.
- Với loss cơ bản, gradient BCE theo logit là \(\sigma(z)-y\); gradient CE theo logits là \(\operatorname{softmax}(\mathbf z)-\mathbf y\). Loss trung bình thêm hệ số theo mẫu số đã chọn.
- **Shape, dtype, class dimension, reduction, class weights và mask** quyết định ý nghĩa của loss; hãy kiểm tra chúng trước khi điều chỉnh optimizer.
- Loss huấn luyện, ngưỡng dự đoán, hiệu chuẩn xác suất và metric đánh giá giải quyết **những câu hỏi khác nhau**. Cần so sánh thực nghiệm trên dữ liệu phù hợp để chọn cấu hình có ích.
