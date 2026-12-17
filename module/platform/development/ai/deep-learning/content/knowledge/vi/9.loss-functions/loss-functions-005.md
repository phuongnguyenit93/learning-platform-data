# Weighted loss, focal loss và bài toán mất cân bằng lớp

Trong nhiều bài toán học sâu, số ví dụ thuộc các lớp chênh lệch rất lớn. Một hệ thống phát hiện lỗi trên ảnh có thể thấy hàng chục nghìn sản phẩm bình thường mới có vài trăm sản phẩm lỗi; một mô hình âm thanh có thể gặp rất ít tiếng còi bất thường; dữ liệu văn bản có thể chứa rất ít yêu cầu khẩn cấp; chuỗi cảm biến hiếm khi ghi nhận sự cố; hoặc mạng giao dịch chỉ có một tỷ lệ nhỏ liên kết gian lận. Khi đó, mô hình dự đoán **lớp phổ biến cho hầu hết ví dụ** có thể đạt accuracy cao nhưng không giúp giải quyết vấn đề.

Bài học thuộc chương **Hàm mất mát** của module **AI_DEEP_LEARNING**, tập trung vào cách thiết kế và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị thông qua thực nghiệm. Hai công cụ được nghiên cứu là **weighted loss** (tăng/giảm đóng góp của từng lớp hoặc ví dụ vào hàm mất mát) và **focal loss** (giảm đóng góp tương đối của các ví dụ mà mô hình đã dự đoán dễ dàng). Cả hai là lựa chọn thiết kế cần được so sánh với baseline, chứ không phải cách chữa mọi nguyên nhân khiến một lớp hiếm khó học.

Sau bài này, người học cần có thể:

1. Phân biệt **mất cân bằng tần suất lớp**, **chi phí sai lầm bất đối xứng**, **thiếu đại diện của nhóm dữ liệu** và **thay đổi tỷ lệ lớp giữa train và triển khai**.
2. Viết và giải thích công thức weighted binary cross-entropy, weighted cross-entropy đa lớp và focal loss.
3. Sử dụng đúng các tham số **pos_weight**, **weight**, **alpha** và **gamma** trong PyTorch.
4. Phân biệt điều chỉnh loss với **thay đổi ngưỡng quyết định**, **lấy mẫu lại** và **hiệu chuẩn xác suất**.
5. Thiết kế phép so sánh công bằng bằng PR-AUC/AP, precision, recall, chi phí hoặc chất lượng tại năng lực can thiệp thực tế.

## 1. Vì sao mất cân bằng lớp khó hơn một tỷ lệ phần trăm?

Xét bài toán nhị phân, nhãn \(y=1\) là sự kiện hiếm và \(y=0\) là bình thường. Nếu tập kiểm thử có **10.000 ví dụ**, trong đó chỉ **100 ví dụ dương** và **9.900 ví dụ âm**, mô hình luôn dự đoán âm sẽ có:

\[
\operatorname{Accuracy}=\frac{9\,900}{10\,000}=99\%.
\]

Nhưng **recall của lớp dương bằng 0**. Mô hình không tìm được trường hợp rủi ro nào. Vì vậy, tỷ lệ lớp phải được xem cùng **mục tiêu hành động và các loại sai lầm**.

### Bốn vấn đề dễ bị gộp làm một

| Vấn đề | Mô tả | Cách xử lý cần cân nhắc |
|---|---|---|
| **Class imbalance** | Lớp 1 ít ví dụ hơn lớp 0 | Weighted loss, focal loss, lấy mẫu, cải thiện thu thập dữ liệu |
| **Cost asymmetry** | Bỏ sót một ca nguy hiểm tốn kém hơn cảnh báo nhầm | Ngưỡng theo chi phí, loss/trọng số, quyết định có giới hạn |
| **Subgroup underrepresentation** | Một phân nhóm/thiết bị/khu vực có rất ít mẫu dù lớp tổng thể cân bằng | Thu thập có chủ đích, đánh giá theo nhóm, chia tập phù hợp |
| **Distribution / prior shift** | Tỷ lệ lớp hoặc dữ liệu thay đổi giữa train, validation và triển khai | Đánh giá theo thời gian, hiệu chuẩn, giám sát và cập nhật |

Một bộ dữ liệu cân bằng nhân tạo có thể hữu ích cho huấn luyện, nhưng **test phải mô phỏng tỷ lệ sự kiện tại môi trường sử dụng dự kiến** nếu muốn dự báo precision và số lượng cảnh báo ngoài thực tế. Không cân bằng test bằng cách thêm các ca dương rồi công bố precision như một ước lượng vận hành.

### Mất cân bằng không tự đồng nghĩa cần weighted loss

Nếu các trường hợp dương tuy hiếm nhưng **dễ phân biệt** bằng các đặc trưng sẵn có, BCE thông thường có thể đã đủ. Ngược lại, nếu tín hiệu phân biệt yếu, nhãn nhiễu hoặc bộ dữ liệu chứa quá ít ví dụ dương độc lập, tăng trọng số không tạo thêm thông tin. Trước khi đổi loss, cần kiểm tra:

- Số lượng **ví dụ dương độc lập**, không chỉ số hàng do lặp ảnh/cửa sổ/cùng thiết bị.
- Chất lượng và quy tắc gán nhãn của lớp hiếm.
- Đường dữ liệu và thời điểm dự đoán, để tránh đặc trưng lộ thông tin tương lai.
- Baseline đơn giản và **đường precision–recall** theo nhiều ngưỡng, không chỉ accuracy.

## 2. BCE cơ bản: mỗi ví dụ đóng góp gì?

Cho nhãn \(y_i\in\{0,1\}\), logit \(z_i\) và xác suất \(p_i=\sigma(z_i)\) với \(\sigma\) là sigmoid. **Binary cross-entropy (BCE)** trên một ví dụ:

\[
\ell_{\mathrm{BCE}}(p,y)
=-\left[y\log p+(1-y)\log(1-p)\right].
\]

Với \(N\) ví dụ, thường lấy trung bình:

\[
\mathcal L_{\mathrm{BCE}}=\frac1N\sum_{i=1}^{N}
\ell_{\mathrm{BCE}}(p_i,y_i).
\]

Nếu mô hình cho xác suất \(p=0.1\):

- Với **\(y=1\)**, loss là \(-\log(0.1)\approx2.303\): dự đoán rất sai.
- Với **\(y=0\)**, loss là \(-\log(0.9)\approx0.105\): dự đoán tương đối đúng.

Nếu 99% dữ liệu là âm, tổng gradient có thể chịu ảnh hưởng mạnh của nhiều ví dụ âm, dù mỗi ví dụ âm chỉ có loss nhỏ. Nhưng quan trọng là **độ lớn và hướng gradient**, không chỉ đếm số phần tử trong tổng loss.

Với logit \(z\), đạo hàm BCE tiêu chuẩn là:

\[
\frac{\partial\ell_{\mathrm{BCE}}}{\partial z}
=\sigma(z)-y.
\]

Trong PyTorch, nên truyền **logit thô** trực tiếp vào `torch.nn.BCEWithLogitsLoss`; phép tính nội bộ kết hợp sigmoid và BCE theo cách ổn định số hơn so với tự tính `sigmoid` rồi `log`.

~~~python
import torch
from torch import nn

logits = torch.tensor([[-2.0], [1.0], [0.4]])
targets = torch.tensor([[1.0], [0.0], [0.0]])

loss = nn.BCEWithLogitsLoss()(logits, targets)
print("BCE trung bình:", loss.item())

# Chỉ chuyển logits sang xác suất khi cần diễn giải.
probabilities = torch.sigmoid(logits)
print("Xác suất:", probabilities.flatten())
~~~

**Yêu cầu hình dạng:** `logits` và `targets` phải có cùng shape, chẳng hạn `[batch, 1]`. Tránh trường hợp một bên là `[B]` và một bên `[B, 1]`, gây lỗi hoặc phép tính không đúng mong muốn. Mỗi nhãn cần nằm trong khoảng [0,1] với cách sử dụng BCE thông thường; ở đây nhãn cứng chỉ nhận 0 hoặc 1.

## 3. Weighted BCE: nhấn mạnh lớp dương

**Weighted loss** không đổi đầu ra mà thay đổi mức đóng góp của một số ví dụ vào mục tiêu tối ưu. Với một trọng số dương \(w_+>0\), công thức thường dùng là:

\[
\ell_{\mathrm{WBCE}}(p,y)
=-\left[w_+y\log p+(1-y)\log(1-p)\right].
\]

Như vậy **chỉ vế dương** được nhân \(w_+\). Với \(w_+=1\), ta trở về BCE thông thường. Với \(w_+>1\), bỏ sót một ví dụ dương thường chịu tín hiệu cập nhật lớn hơn.

Đạo hàm theo logit:

\[
\frac{\partial\ell_{\mathrm{WBCE}}}{\partial z}
=\begin{cases}
w_+\bigl(\sigma(z)-1\bigr),& y=1,\\
\sigma(z),& y=0.
\end{cases}
\]

Ví dụ tại \(z=0\), xác suất \(p=0.5\):

- Ví dụ âm: đạo hàm bằng \(+0.5\).
- Ví dụ dương với \(w_+=1\): đạo hàm bằng \(-0.5\).
- Ví dụ dương với \(w_+=10\): đạo hàm bằng \(-5\).

Đây là **đạo hàm của loss một ví dụ trước khi lấy trung bình batch**. Weighted BCE nhấn mạnh lực cập nhật từ nhãn dương, nhưng không bảo đảm ngay một ngưỡng cố định sẽ cho recall tốt nhất.

### Chọn trọng số từ tần suất train

Một điểm khởi đầu đơn giản:

\[
w_+=\frac{N_{\mathrm{negative,train}}}
{N_{\mathrm{positive,train}}}.
\]

Ví dụ, trong train có 9.000 ví dụ âm và 1.000 ví dụ dương, ta có \(w_+=9\). Công thức này nhằm cân bằng tổng đóng góp **tiềm năng** giữa hai lớp theo số lượng, **không** phải định lý rằng 9 là trọng số tối ưu.

Khi lớp dương cực hiếm, tỷ lệ này có thể rất lớn, dẫn đến cập nhật kém ổn định, độ nhạy với nhãn nhiễu và xác suất bị lệch. Có thể cân nhắc trọng số nhẹ hơn, giới hạn trên, quy mô batch và thử trên validation. Nếu train **không có một ví dụ dương nào**, không thể dùng tỷ lệ trên; cần xem lại thu thập dữ liệu hoặc cách định nghĩa bài toán.

### Dùng pos_weight trong PyTorch

~~~python
import torch
import torch.nn as nn

train_labels = torch.tensor([[0.], [0.], [0.], [1.]])
n_pos = train_labels.sum()
n_neg = train_labels.numel() - n_pos
pos_weight = (n_neg / n_pos).reshape(1)  # tensor([3.])

criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
logits = torch.tensor([[0.2], [-1.0], [1.1], [-0.4]])
loss = criterion(logits, train_labels)
print(loss.item())
~~~

`pos_weight` **không phải số mẫu** và không nhất thiết là tỷ lệ class trong batch hiện tại. Nên tính từ **tập train** hoặc một nguyên tắc chi phí được xác nhận, rồi giữ nhất quán khi huấn luyện. Đối với nhãn đa nhãn, có thể dùng **một pos_weight cho từng nhãn**, với hình dạng broadcast đúng vào chiều lớp.

### Phân biệt pos_weight và weight

Trong `BCEWithLogitsLoss`:

- `pos_weight` nhân **thành phần loss của nhãn dương**; trên nhãn nhị phân cứng, lớp âm không bị nhân bởi tham số này.
- `weight` dùng để nhân **loss của từng phần tử** sau khi kết hợp vế dương/âm (có thể được broadcast theo hình dạng tương thích).
- Có thể kết hợp hai cơ chế, nhưng phải hiểu chính xác đóng góp cuối cùng; dùng đồng thời lấy mẫu lại và trọng số cũng có thể khiến lớp hiếm được tăng ảnh hưởng quá mức.

Quan trọng: với `reduction="mean"`, `BCEWithLogitsLoss` lấy **trung bình của những phần tử loss đã được nhân trọng số** theo số phần tử, **không tự chia cho tổng trọng số hoạt động**. Do đó, khi tăng `pos_weight`, **thang độ lớn loss/gradient** có thể thay đổi. Hãy cân nhắc learning rate và cách so sánh đường loss giữa các cấu hình.

## 4. Weighted cross-entropy cho phân loại đa lớp

Với \(C\) lớp loại trừ nhau, logit \(z_c\) và xác suất softmax:

\[
p_c=\frac{e^{z_c}}{\sum_{k=1}^{C}e^{z_k}},
\]

cross-entropy một mẫu có lớp thật \(y\):

\[
\ell_{\mathrm{CE}}=-\log p_y.
\]

Weighted CE nhân theo **trọng số của lớp đúng**:

\[
\ell_{\mathrm{WCE}}=-w_y\log p_y.
\]

Ví dụ ba lớp: “bình thường”, “cảnh báo”, “nguy cấp”, với số mẫu train lần lượt 7.000, 2.000 và 1.000. Một lựa chọn minh họa là lấy trọng số tỷ lệ nghịch tần suất, sau đó **chuẩn hóa hoặc giảm độ chênh lệch** để tránh quá nhấn lớp hiếm.

~~~python
import torch
import torch.nn as nn

class_counts = torch.tensor([7000., 2000., 1000.])
raw = 1.0 / class_counts
class_weights = raw / raw.mean()  # Chỉ thay đổi thang, giữ tỷ lệ.

logits = torch.tensor([
    [2.0, 0.4, -1.0],
    [-1.2, 0.2, 1.5],
])                                    # [batch, C]
labels = torch.tensor([0, 2])        # [batch], kiểu integer

criterion = nn.CrossEntropyLoss(weight=class_weights)
loss = criterion(logits, labels)
print("Trọng số lớp:", class_weights)
print("Loss:", loss.item())
~~~

**Khác biệt với BCE đa nhãn:**

- **Đa lớp loại trừ nhau:** một mẫu đúng **một lớp**, dùng `CrossEntropyLoss` trên logits `[B,C]` và nhãn số nguyên `[B]`.
- **Đa nhãn:** một mẫu có thể đồng thời chứa nhiều nhãn, dùng `BCEWithLogitsLoss` trên `[B,C]` với nhãn đa nóng `[B,C]`; tính `pos_weight` riêng từng nhãn nếu cần.

Trong `CrossEntropyLoss(weight=..., reduction="mean")` với **class-index targets**, PyTorch chuẩn hóa loss của các mẫu không bị ignore theo **tổng trọng số lớp của những mẫu được dùng**, thay vì luôn chia cho số mẫu. Hệ quả là nhân mọi class weight với cùng một hằng số không nhất thiết đổi giá trị loss trung bình theo cách trực tiếp; đừng suy diễn quy tắc giảm chiều cho `BCEWithLogitsLoss` sang `CrossEntropyLoss`.

## 5. Khi lớp vừa hiếm vừa khó: ý tưởng focal loss

Weighted loss phân biệt **lớp/đối tượng**, nhưng không biết một mẫu cụ thể đang **dễ** hay **khó** đối với mô hình. Trong nhiều tập dữ liệu, phần lớn ví dụ âm đã được dự đoán rất chắc chắn; cộng nhiều loss âm nhỏ vẫn có thể chi phối tổng cập nhật.

**Focal loss** làm giảm đóng góp của các ví dụ mà mô hình dự đoán đúng với xác suất cao, đồng thời tương đối tập trung hơn vào ví dụ khó.

Với bài toán nhị phân, đặt:

\[
p_t=
\begin{cases}
p,&y=1,\\
1-p,&y=0,
\end{cases}
\qquad
\alpha_t=
\begin{cases}
\alpha,&y=1,\\
1-\alpha,&y=0.
\end{cases}
\]

Focal loss:

\[
\operatorname{FL}(p_t)=-\alpha_t(1-p_t)^\gamma\log p_t,
\qquad\gamma\ge0.
\]

Trong đó:

- **\(\gamma\)** điều chỉnh mức giảm đóng góp của những ví dụ dễ; \(\gamma=0\) bỏ phần điều tiết theo độ khó.
- **\(\alpha\)** cân bằng vai trò hai lớp, thường chọn trong \([0,1]\) với quy ước ở trên. Không đồng nhất \(\alpha\) với `pos_weight`: một bên đồng thời định nghĩa hệ số lớp âm là \(1-\alpha\), còn bên kia chỉ nhân thành phần dương.
- **\(p_t\)** là xác suất mô hình gán cho **nhãn đúng**. \(p_t\) cao nghĩa là dự đoán đúng một cách tự tin; \(p_t\) thấp nghĩa là ví dụ khó hoặc mô hình đang đoán sai.

Khi không dùng hệ số alpha và \(\gamma=0\), focal loss trở lại BCE tiêu chuẩn. Nếu vẫn nhân \(\alpha_t\), tại \(\gamma=0\) ta được một dạng **weighted BCE**. Ví dụ \(\alpha=0.5\) làm cả hai lớp bị nhân 0.5, là cùng hướng gradient với BCE nhưng thang loss khác.

### Ví dụ về hệ số điều tiết

Với \(\gamma=2\):

| Xác suất lớp đúng \(p_t\) | \((1-p_t)^2\) | Ý nghĩa |
|---:|---:|---|
| 0.99 | 0.0001 | Dự đoán rất dễ bị giảm đóng góp mạnh |
| 0.90 | 0.01 | Ví dụ dễ bị giảm đáng kể |
| 0.50 | 0.25 | Ví dụ chưa chắc chắn giữ đóng góp tương đối lớn hơn |
| 0.20 | 0.64 | Ví dụ sai rõ rệt giữ phần lớn hệ số |

Các hệ số trên chỉ là **thành phần nhân của loss**, không phải tỷ lệ gradient bị nhân đúng bằng cùng một số: khi lấy đạo hàm của focal loss, đạo hàm của chính \((1-p_t)^\gamma\) cũng tham gia.

**Lưu ý:** một mẫu nhãn bị gán sai nhưng mô hình dự đoán đúng hiện tượng thực có thể xuất hiện như **ví dụ khó**. Focal loss có thể dành nhiều ảnh hưởng cho các ví dụ nhiễu nhãn này. Vì vậy, focal không thay thế kiểm tra chất lượng nhãn và không chắc hơn weighted BCE trong mọi tập dữ liệu.

## 6. Focal loss trong PyTorch theo cách ổn định số

Một cách triển khai dễ kiểm chứng là bắt đầu từ **BCE with logits** chưa reduce; dùng

\[
\operatorname{BCE}(z,y)=-\log p_t
\quad\Rightarrow\quad
p_t=\exp(-\operatorname{BCE}(z,y)).
\]

Sau đó nhân hệ số focal và alpha.

~~~python
import torch
import torch.nn.functional as F

def binary_focal_loss(
    logits: torch.Tensor,
    targets: torch.Tensor,
    gamma: float = 2.0,
    alpha: float | None = 0.75,
    reduction: str = "mean",
) -> torch.Tensor:
    """
    Focal loss nhị phân cho target cứng 0/1.
    logits, targets: cùng shape, ví dụ [B,1] hoặc [B,C].
    alpha là trọng số dương; âm nhận 1-alpha.
    alpha=None nghĩa là không cân bằng theo lớp.
    """
    if logits.shape != targets.shape:
        raise ValueError("Logits và targets phải cùng shape")
    if gamma < 0:
        raise ValueError("gamma phải không âm")
    if alpha is not None and not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha phải thuộc [0,1]")
    if reduction not in ("none", "mean", "sum"):
        raise ValueError("reduction không hợp lệ")

    targets = targets.to(dtype=logits.dtype)
    bce = F.binary_cross_entropy_with_logits(
        logits, targets, reduction="none"
    )
    pt = torch.exp(-bce)
    loss = (1.0 - pt).pow(gamma) * bce

    if alpha is not None:
        alpha_t = alpha * targets + (1.0 - alpha) * (1.0 - targets)
        loss = alpha_t * loss

    if reduction == "sum":
        return loss.sum()
    if reduction == "mean":
        return loss.mean()
    return loss


logits = torch.tensor([[1.5], [-0.4], [0.1]])
labels = torch.tensor([[1.0], [0.0], [1.0]])
print("BCE:", F.binary_cross_entropy_with_logits(logits, labels))
print("Focal:", binary_focal_loss(logits, labels, gamma=2, alpha=0.75))
~~~

Đoạn mã dùng ký hiệu kiểu **`float | None`**, yêu cầu **Python 3.10 trở lên**. Nếu môi trường cũ hơn, có thể bỏ annotation này hoặc dùng `Optional[float]` từ `typing`.

Một số điểm thực hành:

- Dùng **logits**, không tự sigmoid rồi lấy `log` có thể mất ổn định số.
- `alpha=0.75`, `gamma=2` chỉ là **cấu hình minh họa**, không phải thiết lập tối ưu chung. Trọng số dương phù hợp còn phụ thuộc tỷ lệ lớp, chiến lược sampling, ngưỡng ra quyết định và mục tiêu chi phí.
- `mean` chia cho **số phần tử**; nó **không tự chia cho tổng alpha/weight**. Vì vậy mức độ loss giữa BCE và focal không trực tiếp tương đương.
- Với batch không có mẫu dương, hàm vẫn tính loss từ mẫu âm, nhưng nhóm dương không tạo gradient trong batch đó.
- Khi nhãn **được làm mềm** hoặc dùng soft targets, cách diễn giải \(p_t\) và alpha cần thiết kế lại; công thức trên được giải thích cho nhãn cứng nhị phân.

### Focal loss đa lớp

Với các lớp loại trừ nhau, một cách mở rộng phổ biến:

\[
\mathcal L_{\mathrm{focal,multi}}
=-\alpha_y(1-p_y)^\gamma\log p_y,
\]

trong đó \(p_y\) là softmax probability của **lớp đúng**. Không dùng công thức nhị phân `sigmoid` độc lập cho các lớp loại trừ nhau rồi kỳ vọng nó tương đương softmax CE.

~~~python
import torch
import torch.nn.functional as F

def multiclass_focal_loss(logits, labels, gamma=2.0, class_alpha=None):
    # logits [B,C], labels [B] là chỉ số lớp 0..C-1.
    assert logits.ndim == 2 and labels.shape == (logits.shape[0],)
    log_probs = F.log_softmax(logits, dim=1)
    log_pt = log_probs.gather(1, labels.long()[:, None]).squeeze(1)
    pt = log_pt.exp()
    loss = -(1.0 - pt).pow(gamma) * log_pt
    if class_alpha is not None:
        # class_alpha: tensor chiều C, cùng device với logits.
        loss = loss * class_alpha[labels.long()]
    return loss.mean()
~~~

Hàm đa lớp minh họa giả định **mọi mẫu đều có nhãn hợp lệ**; khi có nhãn bỏ qua (`ignore_index`), padding, phân vùng ảnh hoặc pixel không được gán nhãn, phải **mask các mẫu hợp lệ trước khi gather và reduce**. Với bài toán segmentation, cần kiểm soát độ hạt reduction: số pixel không đồng nghĩa số ảnh độc lập.

## 7. Weighted loss hay focal loss: chúng khác nhau ở đâu?

Hai kỹ thuật giải quyết hai khía cạnh khác nhau của phân bố tín hiệu huấn luyện.

| Khía cạnh | Weighted loss | Focal loss |
|---|---|---|
| Trục điều chỉnh | Lớp, nhãn hoặc từng mẫu | **Độ dễ/khó theo dự đoán hiện tại**, có thể kết hợp trọng số lớp |
| Tham số điển hình | `pos_weight`, vector `class_weights`, sample weight | \(\gamma\), \(\alpha\) |
| Tác động tới mẫu dương khó | Tăng ảnh hưởng nếu lớp dương có trọng số lớn | Ít giảm ảnh hưởng nếu xác suất nhãn đúng thấp |
| Tác động tới mẫu âm dễ | Có thể giữ nguyên ảnh hưởng nếu chỉ tăng trọng số dương | Giảm ảnh hưởng mạnh khi \(p_t\) gần 1 và \(\gamma>0\) |
| Trường hợp cần thận trọng | Trọng số dương rất lớn, nhãn dương nhiễu | Nhãn sai, ngoại lệ, nhóm quá khó có thể chiếm ưu thế |
| Ảnh hưởng lên calibration | Có thể làm xác suất thô lệch khỏi tỷ lệ tự nhiên | Cũng có thể làm xác suất thô kém hiệu chuẩn |
| Cách kiểm chứng | Recall/precision, AP, sai lệch theo phân khúc, độ ổn định | Tương tự, thêm phân tích mẫu khó và lỗi nhãn |

**Weighted loss không phải chỉ dành cho phân loại nhị phân.** Có thể có trọng số từng lớp trong đa lớp, trọng số từng nhãn trong đa nhãn, hoặc trọng số từng vùng ảnh. Trọng số có thể phản ánh **tần suất**, **độ tin cậy nhãn** hoặc **chi phí**, nhưng cần ghi rõ tại sao chọn như vậy.

**Focal loss không đồng nghĩa với tăng trọng số lớp dương.** Nếu đặt \(\gamma>0\) nhưng không có alpha, cả mẫu dương dễ và mẫu âm dễ đều bị giảm ảnh hưởng. Trường hợp class imbalance nặng có thể thử kết hợp gamma và alpha, nhưng phải đo tác động thực tế.

### Không nhân chồng nhiều cơ chế một cách vô thức

Ví dụ, nhóm dữ liệu lấy mẫu dương gấp 10 lần, lại dùng `pos_weight=10`, rồi dùng thêm một focal alpha đặc biệt ưu tiên lớp dương. Tất cả đều góp phần tăng ảnh hưởng tương đối của lớp hiếm và có thể dẫn đến **nhiều cảnh báo nhầm**, gradient không ổn định hoặc kém tổng quát.

Không có công thức nhân đơn giản luôn dự đoán đúng tác động cuối cùng vì trọng số, sampling và focal còn phụ thuộc loss, trạng thái mô hình, normalization và optimizer. Nên thêm từng phương pháp bằng **thí nghiệm tách biệt**, rồi mới thử kết hợp nếu có bằng chứng.

## 8. Điều chỉnh loss khác với đổi ngưỡng và lấy mẫu lại

Một hệ thống phân loại thường có hai bước:

1. **Học điểm rủi ro** \(s(x)\) hoặc ước lượng xác suất \(p(x)\).
2. **Ra quyết định** bằng một ngưỡng \(\tau\) hoặc theo năng lực xử lý, ví dụ chọn top \(K\) trường hợp.

Weighted/focal loss thay đổi **quá trình học mô hình**. Đổi \(\tau\) thay đổi **quyết định sau khi có điểm**, không đổi trọng số mô hình đã học.

### Chọn ngưỡng theo chi phí

Trong một tình huống đơn giản mà dự đoán là **xác suất đã được hiệu chuẩn**, chi phí bỏ sót một dương tính là \(C_{\mathrm{FN}}\) và chi phí báo nhầm một âm tính là \(C_{\mathrm{FP}}\), nếu hai hành động và các chi phí được mô hình hóa như vậy, ngưỡng Bayes có dạng:

\[
\text{Dự đoán dương nếu }\;
p(x)\ge
\frac{C_{\mathrm{FP}}}{C_{\mathrm{FP}}+C_{\mathrm{FN}}}.
\]

Khi bỏ sót rất đắt, ngưỡng có thể thấp hơn 0.5. Tuy nhiên, đây là kết quả cho **xác suất đúng** cùng mô hình chi phí đơn giản; khi chỉ được xử lý 50 trường hợp/ngày, chính sách **top 50** có thể phù hợp hơn một ngưỡng cố định.

**Không mặc định dùng ngưỡng 0.5** sau khi huấn luyện với weighted hoặc focal loss. Hãy chọn ngưỡng/công suất bằng tập validation, sau đó đánh giá độc lập trên test với tỷ lệ lớp phù hợp thực tế.

### Sampling là một đòn bẩy khác

Các chiến lược lấy mẫu:

- **Oversampling:** lấy lại nhiều lần ví dụ lớp hiếm, để lớp hiếm xuất hiện thường xuyên hơn trong các mini-batch.
- **Undersampling:** dùng bớt ví dụ lớp phổ biến, giảm thời gian huấn luyện nhưng có thể bỏ thông tin có ích.
- **Class-aware / balanced batch:** tổ chức batch có nhiều nhóm/lớp xuất hiện với tần suất kiểm soát.
- **Thu thập thêm ví dụ hiếm:** cải thiện độ đa dạng của tín hiệu, thường hữu ích hơn nhân bản cùng một số ít mẫu.

PyTorch có `WeightedRandomSampler`:

~~~python
import torch
from torch.utils.data import WeightedRandomSampler

train_y = torch.tensor([0, 0, 0, 0, 1, 0, 1], dtype=torch.long)
counts = torch.bincount(train_y, minlength=2).float()
assert torch.all(counts > 0), "Cả hai lớp phải có mẫu"

# Mỗi MẪU nhận trọng số dựa trên lớp của chính nó.
sample_weights = (1.0 / counts)[train_y]
sampler = WeightedRandomSampler(
    weights=sample_weights,
    num_samples=len(train_y),
    replacement=True,
)
print("Một lượt chỉ số được lấy:", list(sampler))
~~~

Lấy mẫu lại có thể làm thay đổi **tỷ lệ lớp mà mô hình nhìn thấy khi huấn luyện**. Không áp dụng lấy mẫu cân bằng ngẫu nhiên để “đẹp dữ liệu” cho test; test cần phản ánh tình huống triển khai. Nếu oversampling các đoạn của cùng cuộc gọi hoặc nhiều khung ảnh của cùng đối tượng, vẫn phải chia **theo nhóm nguồn** để chống rò rỉ.

## 9. Weighted/focal loss có làm xác suất còn chính xác không?

Một mô hình có thể xếp hạng đúng các trường hợp rủi ro nhưng xác suất dự đoán **không tương ứng với xác suất xảy ra thực tế**. Đó là khác biệt giữa:

- **Discrimination / ranking:** ví dụ dương thường có điểm cao hơn âm hay không?
- **Calibration:** trong các ví dụ được dự đoán 0.8, khoảng 80% có thực sự dương không?

Weighted BCE và focal loss **thay đổi mục tiêu tối ưu**, nên điểm đầu ra sau sigmoid không mặc nhiên là xác suất đã hiệu chuẩn theo tỷ lệ lớp tự nhiên. Đặc biệt, một mô hình được huấn luyện với `pos_weight` lớn có thể cho nhiều ví dụ âm điểm cao hơn.

### Trực giác qua nghiệm tối ưu lý tưởng của weighted BCE

Giả sử tại một đầu vào \(x\), xác suất dương thật là \(\pi=P(y=1\mid x)\). Với weighted BCE dùng trọng số dương \(w_+\) và mô hình đủ khả năng biểu diễn, nghiệm tối ưu có điều kiện (trong những giả định lý tưởng) là:

\[
q^*=\frac{w_+\pi}{w_+\pi+1-\pi}.
\]

Nếu \(w_+>1\), \(q^*\) lớn hơn \(\pi\) khi \(0<\pi<1\). Nghĩa là **đầu ra sigmoid thô của mô hình weighted BCE không tự bằng posterior gốc**.

Có thể đảo quan hệ lý tưởng:

\[
\pi=\frac{q^*}{w_+-(w_+-1)q^*},
\]

nhưng **không nên coi biểu thức này là công thức hiệu chuẩn đúng chắc chắn cho mô hình thực**, vì huấn luyện hữu hạn, regularization, kiến trúc không đủ biểu diễn, sampling, data drift và cách reduction có thể phá vỡ các giả định.

Nếu quyết định nghiệp vụ cần xác suất đáng tin, hãy kiểm tra **reliability diagram**, Brier score hoặc log loss trên **validation có phân bố phù hợp tình huống triển khai**, sau đó cân nhắc một bước hiệu chuẩn như temperature scaling hoặc phương pháp khác. Bước hiệu chuẩn phải được fit trên dữ liệu phù hợp và không dùng test để chọn.

**Kết luận thực hành:** weighted/focal có thể cải thiện recall hoặc AP nhưng đồng thời làm calibration kém hơn. Cần theo dõi **cả ranking, quyết định và xác suất** nếu sản phẩm sử dụng cả ba.

## 10. Đánh giá: vì sao accuracy không đủ?

Xét lại tập test **10.000 ví dụ**, có **100 dương** và **9.900 âm**. Một mô hình ở một ngưỡng nhất định cho kết quả giả định:

| Dự đoán \ Thực tế | Dương \(y=1\) | Âm \(y=0\) |
|---|---:|---:|
| **Dương** | TP = 60 | FP = 180 |
| **Âm** | FN = 40 | TN = 9.720 |

Ta tính:

\[
\operatorname{Precision}
=\frac{TP}{TP+FP}
=\frac{60}{60+180}=25\%,
\]

\[
\operatorname{Recall}
=\frac{TP}{TP+FN}
=\frac{60}{60+40}=60\%,
\]

\[
\operatorname{F1}
=\frac{2\cdot\mathrm{Precision}\cdot\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}}
\approx 0.353.
\]

Mô hình tìm được 60% trường hợp dương nhưng **3 trong 4 cảnh báo là nhầm**. Tính khả thi phụ thuộc nguồn lực xử lý và chi phí bỏ sót.

### Các metric nên sử dụng

| Metric | Ý nghĩa | Khi cần |
|---|---|---|
| **Precision** | Trong cảnh báo, bao nhiêu là dương thật? | Chi phí xác minh cảnh báo cao |
| **Recall / TPR** | Trong dương thật, phát hiện bao nhiêu? | Chi phí bỏ sót cao |
| **F1 / \(F_\beta\)** | Trung bình điều hòa của precision và recall; \(F_\beta\) điều chỉnh ưu tiên | Cần cân bằng hai mục tiêu theo định nghĩa |
| **PR curve / Average Precision (AP)** | Chất lượng ranking theo các mức recall/precision | Dương tính hiếm; quan tâm khả năng tìm dương |
| **ROC-AUC** | Xếp hạng dương trên âm trên toàn dải ngưỡng | Vẫn hữu ích, nhưng cần xem thêm PR khi lớp hiếm |
| **Balanced accuracy** | Trung bình recall của lớp dương và âm (trong nhị phân) | Quan sát hai loại lớp |
| **Precision@K / Recall@K** | Chất lượng khi chỉ hành động với \(K\) mẫu | Có giới hạn xử lý hàng ngày/giờ |
| **Brier score, log loss, reliability** | Chất lượng xác suất dự báo | Cần xác suất được hiệu chuẩn |

**PR-AUC** có nhiều cách tính; **Average Precision** kiểu lấy trung bình precision tại các vị trí dương không luôn trùng với diện tích PR tính bằng nội suy hình thang. Khi báo cáo, ghi rõ cách tính từ thư viện hoặc quy ước thí nghiệm.

Một precision 25% có thể rất hữu ích khi tỷ lệ dương nền chỉ 1% (tăng đáng kể so với chọn ngẫu nhiên), nhưng cũng có thể không chấp nhận được nếu mỗi cảnh báo nhầm đòi hỏi hàng giờ xử lý. Metric phải được gắn với **mức độ hiếm, năng lực hành động và chi phí**.

### Kiểm tra theo từng lát cắt dữ liệu

Ngoài metric tổng, hãy xem theo:

- Khu vực, thiết bị, phiên làm việc, mùa vụ hoặc nguồn dữ liệu.
- Lớp hiếm có **đủ số lượng mẫu** để ước lượng metric tin cậy không?
- Độ khó của ví dụ, chất lượng nhãn và mức nhiễu.
- Khoảng thời gian tương lai khác nhau, đặc biệt khi tỷ lệ lớp thay đổi.
- Các nhóm có chi phí bỏ sót rất khác nhau.

Không suy ra hiệu quả trên phân nhóm chỉ từ chỉ số toàn tập. Nếu test chỉ có vài dương tính của một nhóm, ước lượng recall rất nhiễu; cần báo cáo cả **số mẫu và độ bất định**.

## 11. Ví dụ thực nghiệm PyTorch: BCE, weighted BCE và focal

Ví dụ sau tạo bộ dữ liệu **tổng hợp** với khoảng 3% mẫu dương. Đầu vào có 6 đặc trưng; các ví dụ dương được tạo với một độ dịch chuyển trong phân bố, vì vậy có tín hiệu có thể học. Đây là bài toán minh họa, **không phải số liệu hay hiệu quả được xác nhận trên hệ thống thật**.

Chúng ta sẽ giữ nguyên train/validation/test và kiến trúc MLP để so sánh **ba cách định nghĩa loss**. Chọn checkpoint theo **AP của validation** rồi báo **AP, Precision@50 và Recall@50 của test** với tỷ lệ dương tự nhiên. Lưu ý: AP của mô hình được tính từ **thứ tự điểm số**, không từ ngưỡng 0.5.

### 11.1. Sinh và chuẩn hóa dữ liệu, chia tập trước khi tính trọng số

~~~python
import copy
import torch
import torch.nn as nn
import torch.nn.functional as F

torch.manual_seed(2026)
generator = torch.Generator().manual_seed(2026)
n = 10_000

# Nhãn dương khoảng 3%, lấy mẫu độc lập.
Y = (torch.rand(n, generator=generator) < 0.03).float().unsqueeze(1)

# Các lớp có phân bố X khác nhau, nhưng các vùng vẫn chồng lấn.
X = torch.randn(n, 6, generator=generator)
positive_shift = torch.tensor([1.3, -1.1, 0.8, 0.0, 0.0, 0.0])
X = X + Y * positive_shift

# Tập mẫu được sinh độc lập, chia theo ba vùng chỉ số cố định.
X_train, X_val, X_test = X[:6000], X[6000:8000], X[8000:]
Y_train, Y_val, Y_test = Y[:6000], Y[6000:8000], Y[8000:]

# Chỉ fit thống kê từ train.
mu = X_train.mean(dim=0, keepdim=True)
scale = X_train.std(dim=0, correction=0, keepdim=True).clamp_min(1e-6)
X_train = (X_train - mu) / scale
X_val = (X_val - mu) / scale
X_test = (X_test - mu) / scale

pos_count = Y_train.sum()
neg_count = Y_train.numel() - pos_count
assert pos_count.item() > 0 and neg_count.item() > 0

# Ratio trên train; giới hạn 20 là lựa chọn minh họa để tránh quá lớn.
pos_weight = (neg_count / pos_count).clamp(max=20.0).reshape(1)
print("Tỷ lệ dương train:", (pos_count / Y_train.numel()).item())
print("pos_weight:", pos_weight.item())
~~~

Vì ví dụ được sinh độc lập, chia theo chỉ số không đưa ra vấn đề thời gian trong bài này. Với giao dịch thật, chuỗi thời gian, camera hoặc dữ liệu đồ thị, phép chia phải theo **thời gian/thực thể/quan hệ** phù hợp để không đưa cùng đối tượng hoặc thông tin tương lai vào cả train và test.

### 11.2. Định nghĩa MLP và focal loss

~~~python
def make_model():
    return nn.Sequential(
        nn.Linear(6, 32), nn.ReLU(),
        nn.Linear(32, 16), nn.ReLU(),
        nn.Linear(16, 1),             # Logit, KHÔNG sigmoid cuối.
    )

def focal_with_logits(logits, targets, gamma=2.0, alpha=0.75):
    # Các nhãn trong ví dụ là 0/1.
    bce = F.binary_cross_entropy_with_logits(
        logits, targets, reduction="none"
    )
    pt = torch.exp(-bce)
    alpha_t = alpha * targets + (1.0 - alpha) * (1.0 - targets)
    return (alpha_t * (1.0 - pt).pow(gamma) * bce).mean()

def training_loss(name, logits, targets):
    if name == "bce":
        return F.binary_cross_entropy_with_logits(logits, targets)
    if name == "weighted_bce":
        return F.binary_cross_entropy_with_logits(
            logits, targets, pos_weight=pos_weight
        )
    if name == "focal":
        return focal_with_logits(logits, targets, gamma=2.0, alpha=0.75)
    raise ValueError(f"Loss chưa định nghĩa: {name}")
~~~

Ba loss trả về **những giá trị số học ở các thang khác nhau**. Không dùng trị số của training loss để tuyên bố một phương án tốt hơn; so sánh bằng **metric validation/test nhất quán**.

### 11.3. AP và chất lượng top-K

Ta tính AP không nội suy bằng precision tại từng vị trí dương trong danh sách sắp theo điểm số. Ví dụ dữ liệu ngẫu nhiên liên tục thường ít đồng điểm, nhưng nếu điểm số trùng nhau nhiều, một triển khai thư viện có quy tắc xử lý ties cụ thể có thể cho giá trị hơi khác.

~~~python
@torch.no_grad()
def ranking_metrics(logits, targets, k=50):
    scores = torch.sigmoid(logits.flatten())
    labels = targets.flatten()
    assert scores.shape == labels.shape
    assert labels.sum().item() > 0, "Cần ít nhất một dương trong tập"
    assert 1 <= k <= len(labels)

    order = torch.argsort(scores, descending=True)
    sorted_labels = labels[order]
    tp_so_far = sorted_labels.cumsum(dim=0)
    positions = torch.arange(
        1, len(labels) + 1, device=labels.device, dtype=torch.float32
    )
    precision_at_rank = tp_so_far / positions
    ap = (precision_at_rank * sorted_labels).sum() / labels.sum()

    top_k_tp = sorted_labels[:k].sum()
    p_at_k = top_k_tp / k
    r_at_k = top_k_tp / labels.sum()
    return {
        "AP": ap.item(),
        "P@K": p_at_k.item(),
        "R@K": r_at_k.item(),
    }
~~~

Ở đây \(K=50\) được coi như công suất xử lý của đội vận hành trong một tập gồm 2.000 quan sát. Trong tình huống thực, chọn \(K\) theo **số quyết định mỗi ngày/giờ** tương ứng chứ không tùy ý so top 50 trên hai giai đoạn có quy mô rất khác nhau.

### 11.4. Huấn luyện công bằng và chọn checkpoint từ validation

~~~python
def fit_variant(name, seed=123):
    torch.manual_seed(seed)     # Cùng khởi tạo cho từng biến thể.
    model = make_model()
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-3)
    shuffle_rng = torch.Generator().manual_seed(321)

    best_ap = -1.0
    best_state = None

    for epoch in range(25):
        model.train()
        for indices in torch.randperm(
            len(X_train), generator=shuffle_rng
        ).split(128):
            logits = model(X_train[indices])
            loss = training_loss(name, logits, Y_train[indices])

            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            val_logits = model(X_val)
            val_ap = ranking_metrics(val_logits, Y_val, k=50)["AP"]
        if val_ap > best_ap:
            best_ap = val_ap
            best_state = copy.deepcopy(model.state_dict())

    assert best_state is not None
    model.load_state_dict(best_state)
    return model, best_ap


variants = ("bce", "weighted_bce", "focal")
trained = {}
for name in variants:
    model, val_ap = fit_variant(name)
    trained[name] = model
    print(name, "validation AP:", round(val_ap, 4))

# Chỉ sau khi chốt từng cấu hình, đánh giá test.
# Trong báo cáo chọn một mô hình cuối cùng, quyết định chọn
# mô hình phải dựa trên validation, không dựa trên test.
for name, model in trained.items():
    model.eval()
    with torch.no_grad():
        result = ranking_metrics(model(X_test), Y_test, k=50)
    print(name, result)
~~~

Đây là một **quy trình so sánh minh họa**. Đoạn mã sẽ in kết quả sau khi thực sự chạy; không có cam kết weighted BCE hoặc focal luôn vượt BCE. Để công bố **một mô hình được chọn**, cần chọn theo validation trước rồi báo **test của đúng mô hình đã chọn**. Nếu xem test của mọi biến thể và chọn biến thể tốt nhất theo test, phép đánh giá không còn hoàn toàn độc lập.

Nếu mục tiêu vận hành quan trọng là P@50 thay vì AP, nên chọn checkpoint và siêu tham số theo **P@50 trên validation** (hoặc một mục tiêu nghiệp vụ đã được định nghĩa), không chọn theo AP rồi suy ra P@50 chắc chắn tốt nhất. Kết quả cuối cũng nên được kiểm tra qua **nhiều seed**, ít nhất một baseline đơn giản và các lát cắt dữ liệu quan trọng.

## 12. Mất cân bằng lớp trong từng kiến trúc học sâu

| Miền dữ liệu | Ví dụ lớp hiếm | Đơn vị tính loss và rủi ro cần chú ý |
|---|---|---|
| **Ảnh / phân loại** | Ảnh chứa lỗi sản phẩm | Một ảnh/một vật; nhiều ảnh cùng sản phẩm không phải nhiều nhãn độc lập |
| **Ảnh / segmentation** | Pixel lỗi chỉ chiếm vùng rất nhỏ | Pixel có thể cực mất cân bằng; focal/weighted CE hữu ích nhưng cần so Dice/IoU và mask |
| **Âm thanh** | Tiếng cảnh báo hiếm trong bản ghi dài | Mẫu clip hoặc frame; khung thời gian liên tiếp có tương quan |
| **Văn bản** | Ticket nguy cấp chỉ chiếm tỷ lệ nhỏ | Một ticket; class weighting theo train, tránh bản ghi trùng nội dung |
| **Chuỗi thời gian** | Sự cố thiết bị hiếm trong mỗi tuần | Một máy tại mốc dự đoán; cửa sổ chồng lấn có thể làm tăng số ca dương biểu kiến |
| **Đồ thị** | Liên kết gian lận hoặc cạnh mới hiếm | Một nút/cạnh/cặp ứng viên; cách lấy **negative samples** ảnh hưởng phân bố lớp |

### Segmentation: ảnh và pixel không phải cùng một độ hạt

Một ảnh có thể chứa hàng triệu pixel bình thường và vài nghìn pixel lỗi. Đặt trọng số pixel hiếm có thể hợp lý, nhưng loss pixel trung bình khiến ảnh lớn hoặc vùng lớn được ưu tiên khác với việc **trung bình mỗi ảnh**. Cần quyết định đây là bài toán tối ưu **trên từng pixel**, **trên từng đối tượng lỗi** hay **trên từng ảnh**.

Trong segmentation, focal có thể được so với Dice loss hoặc một tổ hợp có kiểm soát, nhưng cần chú ý **lớp vắng mặt trong một ảnh/batch**, ignore masks và tiêu chí IoU/Dice cho từng lớp. Đừng lấy trực tiếp công thức cho [B,1] rồi dùng trên mọi tensor phân đoạn mà chưa xác định chiều reduction.

### Đồ thị: tỷ lệ âm/dương phụ thuộc cách tạo ví dụ

Trong link prediction, tập ứng viên có thể bao gồm rất nhiều cặp nút không có cạnh. Thực tế huấn luyện thường **lấy mẫu một phần các cặp âm**, khiến tỷ lệ lớp trong batch khác mạnh so với tỷ lệ lớp trên toàn bộ cặp ứng viên được triển khai. Khi đó, xác suất từ mô hình có thể phản ánh **chính sách lấy mẫu** chứ không phải xác suất hình thành cạnh trên toàn mạng. Đánh giá cần theo đúng quần thể cặp ứng viên và thời điểm dự đoán.

### Chuỗi thời gian: trọng số không chữa được nhãn chồng lấn

Nếu một máy gặp một sự cố vào ngày 10, các mốc chấm điểm ngày 3–9 có thể đều mang nhãn “hỏng trong 7 ngày”, dù cùng nói về **một sự cố thực**. Số lượng hàng dương khi đó không bằng số lượng sự cố độc lập. Phải đánh giá cả theo **cảnh báo**, **sự cố** và **thời gian báo trước**, không chỉ theo accuracy/recall trên từng cửa sổ. Weighted loss không tự giải quyết vấn đề độ hạt và sự phụ thuộc này.

## 13. Quy trình chọn loss có thể tái lập

Để tránh tối ưu theo trực giác thiếu cơ sở, một thí nghiệm nên đi theo các bước:

1. **Định nghĩa bài toán:** lớp dương có nghĩa gì, ai sử dụng dự đoán, bỏ sót/báo nhầm gây chi phí gì?
2. **Kiểm tra dữ liệu:** đếm mẫu dương/âm độc lập theo train, validation, test; xem tỷ lệ lớp theo thời gian, nhóm và chất lượng nhãn.
3. **Giữ test phản ánh triển khai:** chia trước khi tính class weight, tạo dữ liệu tổng hợp hoặc oversampling; tránh rò rỉ từ cùng đối tượng.
4. **Huấn luyện baseline:** BCE hoặc CE không trọng số, cùng kiến trúc và thiết lập tối ưu hợp lý.
5. **Thử weighted loss:** bắt đầu với tỷ lệ lớp train hoặc trọng số dựa trên chi phí; tune mức ảnh hưởng trên validation.
6. **Thử focal loss:** thay đổi \(\gamma\), \(\alpha\) có kiểm soát; quan sát cả ví dụ khó và nhóm nhiễu nhãn.
7. **Nếu cần, thử sampling:** tách rõ tác dụng của sampling so với weighting; tránh nhân chồng không chủ đích.
8. **Chọn metric và chính sách:** AP, precision/recall tại công suất hành động hoặc chi phí có trọng số; chọn ngưỡng/top-K trên validation.
9. **Kiểm tra calibration:** nếu điểm rủi ro được dùng như xác suất, đo và hiệu chuẩn trên tập phù hợp.
10. **Chốt và kiểm định:** chỉ báo cáo test sau khi phương án được xác định; chạy lại nhiều seed và phân tích sai số theo nhóm.

Một bảng kết quả thực nghiệm nên tách rõ:

| Cấu hình | Loss | Sampling | Metric chọn trên validation | Test AP | Test P@K | Test R@K | Calibration |
|---|---|---|---|---|---|---|---|
| Baseline | BCE/CE | Tự nhiên | Đã chốt trước | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| W1 | Weighted BCE/CE | Tự nhiên | Cùng quy tắc | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| F1 | Focal, \(\gamma>0\) | Tự nhiên | Cùng quy tắc | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| S1 | BCE/CE | Oversampling có kiểm soát | Cùng quy tắc | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |

Không điền số kết quả vào bảng nếu chưa chạy. So sánh cần ghi **mức độ biến động giữa các lần huấn luyện**, ngân sách tính toán và cấu hình siêu tham số đã tune. Một cải thiện nhỏ trên tập hiếm có thể không đáng tin nếu test chỉ chứa vài chục dương tính.

## 14. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / hướng xử lý |
|---|---|---|
| Accuracy rất cao nhưng không có cảnh báo dương | Tỷ lệ dương hiếm, ngưỡng chưa phù hợp | Xem recall, PR curve và top-K |
| Recall tăng mạnh nhưng precision giảm | Trọng số lớp dương lớn hoặc ngưỡng quá thấp | Chọn chính sách trên validation theo chi phí/năng lực |
| Loss weighted tăng khi đổi pos_weight | Thang reduction của BCE thay đổi | So metric nhất quán, không so độ lớn loss trực tiếp |
| Focal học kém khi nhãn nhiễu | Ví dụ bị gán sai được coi là rất khó | Kiểm tra nhãn, phân tích mẫu loss cao, thử gamma nhỏ hơn |
| Đã cân bằng train nhưng điểm xác suất bị lệch | Sampling/weighting đổi phân bố hoặc mục tiêu tối ưu | Đo calibration trên validation có tỷ lệ tự nhiên |
| Lớp hiếm không học được | Có rất ít dương độc lập, dữ liệu thiếu thông tin, lỗi nhãn | Xem phân bố dữ liệu, bổ sung mẫu và baseline |
| Focal kết quả khác giữa hai triển khai | Khác công thức alpha, reduction, sigmoid/softmax | Ghi rõ công thức, kiểm tra trên các trường hợp giới hạn |
| Model đa nhãn quá nhiều FP ở một nhãn | `pos_weight` từng nhãn/threshold chưa phù hợp | Báo metric và ngưỡng **theo từng nhãn** |
| Validation tốt nhưng triển khai thất bại | Prior shift, drift, leakage, chọn split sai | Kiểm tra time/group split và tỷ lệ thực tế |
| Segmentation bị nhóm pixel nền lấn át | Tỷ lệ pixel lớp mục tiêu thấp, reduction theo pixel | So weighted/focal/Dice, đo IoU/Dice từng lớp |

**Nguyên tắc kiểm soát lỗi:** trước khi thay loss, hãy bảo đảm mô hình có thể **overfit một tập rất nhỏ có nhãn đúng** trong điều kiện debug. Nếu không thể, có thể có lỗi kiến trúc, gradient, định dạng nhãn, loss hoặc pipeline. Đây là một phép chẩn đoán, không phải lý do đưa kết quả overfit vào báo cáo test.

## 15. Bài tập thực hành và tự đối chiếu

### Bài A — Accuracy gây hiểu lầm

Một tập test gồm **5.000 ví dụ**, có **50 dương**, **4.950 âm**. Mô hình luôn dự đoán âm.

1. Tính accuracy và recall lớp dương.
2. Giải thích vì sao accuracy này không đủ để kết luận mô hình có giá trị.
3. Đề xuất hai metric bổ sung khi đội vận hành chỉ xử lý được 25 cảnh báo/ngày.

### Bài B — Tính pos_weight và gradient

Tập train có **2.400 âm** và **600 dương**. Ta dùng weighted BCE có trọng số dương bằng tỷ lệ âm/dương.

1. Tính \(w_+\).
2. Tại \(z=0\), tính đạo hàm loss một mẫu dương và một mẫu âm theo logit.
3. Nếu tăng \(w_+\) lên gấp đôi, có được bảo đảm precision trên test sẽ tăng không? Vì sao?

### Bài C — Hệ số focal

Với \(\gamma=2\), hãy tính \((1-p_t)^\gamma\) tại \(p_t=0.9\) và \(p_t=0.2\). Nếu \(\alpha=0.75\), ví dụ dương và âm có hệ số lớp lần lượt là bao nhiêu? Tại sao một ví dụ nhãn sai có thể bị focal loss chú ý quá mức?

### Bài D — Đầu ra và cách dùng loss

Một bài toán nhận dạng 5 loại tiếng động **loại trừ nhau** có một nhãn số nguyên mỗi clip. Một bài toán khác nhận dạng **đồng thời** tiếng còi và tiếng động cơ trên cùng clip.

1. Bài toán nào dùng weighted `CrossEntropyLoss` và bài nào dùng `BCEWithLogitsLoss`?
2. Dạng `logits` và `labels` phù hợp nếu batch có 32 clip?
3. Nếu một clip được tách thành 20 đoạn có tính tương quan mạnh, tại sao không nên chia ngẫu nhiên các đoạn vào train và test?

### Bài E — So sánh kết quả thực nghiệm

Trên test có tỷ lệ dương 1%, mô hình A có **AP tốt hơn** mô hình B, nhưng mô hình B có **Precision@20 tốt hơn** khi mỗi giờ chỉ xử lý được 20 cảnh báo. Giả sử cả hai đều được chọn đúng quy trình, bạn sẽ chọn mô hình nào nếu quyết định chỉ dùng top 20? Cần bổ sung những kiểm tra nào trước khi triển khai?

### Tự đối chiếu

**Bài A:** \(\mathrm{Accuracy}=4950/5000=99\%\); recall dương bằng \(0/50=0\). Có thể báo **Precision@25**, **Recall@25** hoặc AP, cùng số lượng dương và chi phí xử lý. Với mô hình luôn dự đoán âm, cần định nghĩa cách xử lý ties nếu vẫn ép chọn top 25.

**Bài B:** \(w_+=2400/600=4\). Tại \(z=0\), ví dụ dương có đạo hàm \(4(0.5-1)=-2\); ví dụ âm có đạo hàm \(0.5\), **trước reduction**. Tăng trọng số không bảo đảm precision tăng; thường làm mô hình chú ý hơn tới dương, có thể tăng recall nhưng gây nhiều FP và thay đổi calibration. Chỉ metric validation/test mới cho biết kết quả thật.

**Bài C:** tại \(p_t=0.9\), hệ số là \(0.1^2=0.01\); tại \(p_t=0.2\), hệ số là \(0.8^2=0.64\). Hệ số alpha là **0.75 cho dương**, **0.25 cho âm**. Ví dụ gán sai có \(p_t\) thấp nên khó và có thể bị giữ ảnh hưởng cao.

**Bài D:** với 5 lớp loại trừ nhau, logits `[32,5]`, nhãn chỉ số `[32]`, dùng weighted CE nếu cần. Với 2 nhãn có thể cùng xuất hiện, logits `[32,2]`, nhãn đa nóng `[32,2]`, dùng BCE with logits và có thể một `pos_weight` cho mỗi nhãn. Các đoạn từ cùng một clip có liên hệ mạnh; chia ngẫu nhiên theo đoạn gây rò rỉ/đánh giá lạc quan. Nên chia theo clip hoặc thực thể nguồn phù hợp.

**Bài E:** nếu **top 20** là mục tiêu chính đã chốt, ưu tiên mô hình đạt **Precision@20 trên validation** và báo kết quả test độc lập; chưa thể chọn dứt khoát chỉ từ một so sánh test sau khi đã xem kết quả. Cần kiểm tra biến động qua seed/thời gian, recall@20, chi phí bỏ sót, chất lượng từng nhóm, calibration nếu cần xác suất, độ trễ và đánh giá tác động của việc can thiệp.

## 16. Tóm tắt quyết định thiết kế

- **Mất cân bằng lớp không phải một lỗi có thể xóa bằng một hệ số.** Nó ảnh hưởng từ thu thập và gán nhãn đến chia tập, metric và quyết định vận hành.
- **Weighted loss** làm tăng/giảm đóng góp theo lớp hoặc ví dụ. Trong BCE của PyTorch, `pos_weight` nhân phần dương; trong CE đa lớp, `weight` là vector theo lớp thật và quy tắc reduction khác.
- **Focal loss** dùng \((1-p_t)^\gamma\) để giảm ảnh hưởng tương đối của ví dụ dễ; \(\alpha_t\) có thể bổ sung cơ chế cân bằng lớp. Cần thận trọng với nhãn nhiễu.
- **Ngưỡng quyết định, top-K và lấy mẫu lại** là những công cụ khác với điều chỉnh loss. Chọn ngưỡng hoặc công suất trên validation, không mặc định sigmoid 0.5 là chính sách phù hợp.
- **AP/PR, precision/recall tại năng lực xử lý và calibration** thường có ý nghĩa hơn accuracy khi dương tính hiếm; phải báo cả số lượng dương và phân bố lớp của test.
- **So sánh thực nghiệm công bằng** cần cùng pipeline dữ liệu, kiến trúc, ngân sách và quy tắc đánh giá; đừng kết luận focal luôn hơn weighted BCE hoặc ngược lại.

Điểm cốt lõi là **tối ưu mô hình theo tín hiệu sai lầm thực sự quan trọng và kiểm tra bằng phép đo phù hợp môi trường triển khai**. Weighted loss và focal loss là hai công cụ mạnh, nhưng giá trị của chúng chỉ được xác định khi chất lượng dữ liệu, mục tiêu kinh doanh, chính sách hành động và kết quả thực nghiệm được xem xét cùng nhau.
