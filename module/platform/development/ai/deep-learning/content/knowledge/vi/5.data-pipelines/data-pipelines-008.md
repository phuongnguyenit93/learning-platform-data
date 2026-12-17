# Xử lý mất cân bằng lớp bằng lấy mẫu, trọng số và hàm mất mát

Trong module **AI_DEEP_LEARNING**, ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Một trở ngại phổ biến trong toàn bộ các lĩnh vực này là **mất cân bằng lớp (class imbalance)**: số mẫu của một lớp nhiều hơn đáng kể số mẫu của lớp khác. Ví dụ, bộ dữ liệu nhận diện sự cố có 950 mẫu bình thường và 50 mẫu bất thường. Mô hình luôn dự đoán “bình thường” vẫn đạt **95% accuracy**, dù không phát hiện được một sự cố nào.

Bài học trình bày ba nhóm giải pháp trọng tâm: **điều chỉnh cách lấy mẫu**, **gán trọng số cho lớp/mẫu** và **lựa chọn hàm mất mát phù hợp**. Mỗi nhóm làm thay đổi quá trình học theo cách khác nhau. Người học cũng sẽ thực hiện một thí nghiệm PyTorch, đo precision, recall, F1 và balanced accuracy trên tập validation/test giữ nguyên tỷ lệ lớp ban đầu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phát hiện mất cân bằng bằng số lượng/tỷ lệ lớp và xác định đơn vị thống kê phù hợp, nhất là với dữ liệu có nhóm hoặc tương quan theo thời gian.
2. Đọc confusion matrix và giải thích vì sao accuracy có thể che giấu chất lượng dự đoán lớp hiếm.
3. Phân biệt **oversampling**, **undersampling**, **class weighting**, **sample weighting** và **focal loss**.
4. Sử dụng `WeightedRandomSampler`, `CrossEntropyLoss(weight=...)` hoặc `BCEWithLogitsLoss(pos_weight=...)` đúng với định dạng nhãn và logits trong PyTorch.
5. Giải thích cách chọn threshold từ validation, ý nghĩa của precision–recall và ảnh hưởng của việc thay đổi phân phối lấy mẫu tới xác suất dự đoán.
6. Thiết kế thực nghiệm so sánh các phương pháp mà không làm rò rỉ thông tin từ validation/test.
7. Điều chỉnh pipeline cho phân loại nhiều lớp, đa nhãn, phân đoạn ảnh, âm thanh, chuỗi thời gian và đồ thị.

## 2. Khi nào dữ liệu được xem là mất cân bằng?

Cho bài toán phân loại với tập nhãn `\mathcal{C}=\{0,\ldots,C-1\}`. Gọi `n_c` là số **mẫu huấn luyện** mang nhãn `c`, tổng `N=\sum_c n_c`. Tỷ lệ mẫu của lớp `c` là:

\[
p_c=\frac{n_c}{N}.
\]

Một cách mô tả mức chênh lệch là tỷ số `\mathrm{IR}=\max_c n_c/\min_{c:n_c>0}n_c`, với các lớp có `n_c=0` phải được báo cáo riêng vì mô hình không thể học chúng bằng giám sát thông thường từ tập train đó.

Ví dụ:

| Lớp | Số mẫu train | Tỷ lệ |
|---|---:|---:|
| 0 — Bình thường | 900 | 90% |
| 1 — Bất thường | 100 | 10% |
| **Tổng** | **1.000** | **100%** |

Ở đây `\mathrm{IR}=900/100=9`; ta có thể gọi tỷ lệ lớp là **9:1**. Không có một ngưỡng cố định như 80:20 luôn đồng nghĩa với “phải cân bằng”. Mức đáng lo còn phụ thuộc bài toán, độ chồng lấn giữa lớp, chi phí sai lầm, dữ liệu sẵn có, kiến trúc và metric cần tối ưu.

**Cần xác định đúng đơn vị đếm.** Nếu 1 người bệnh tạo ra 100 ảnh gần giống nhau, đếm 100 ảnh như 100 trường hợp độc lập sẽ đánh giá sai mức phong phú dữ liệu. Với chuỗi thời gian, hàng nghìn cửa sổ trượt có thể đến từ một thiết bị; với văn bản, nhiều bản sao gần trùng lặp có thể đến từ một nguồn; với đồ thị, các nút có quan hệ thường không độc lập. Khi đánh giá, nên thống kê cả số mẫu, số thực thể/nhóm và sự phân bố giữa train, validation, test.

### 2.1. Các kiểu mất cân bằng

- **Nhị phân:** số mẫu positive nhỏ hơn negative đáng kể (hoặc ngược lại).
- **Đa lớp, một nhãn mỗi mẫu:** có lớp chiếm đa số và nhiều lớp đuôi dài (long tail).
- **Đa nhãn:** mỗi mẫu có thể mang đồng thời nhiều nhãn; một nhãn hiếm có thể xuất hiện cùng nhãn phổ biến.
- **Phân đoạn ảnh:** mất cân bằng xảy ra ở số **pixel/voxel** theo lớp, dù số ảnh theo loại có thể cân bằng.
- **Phát hiện đối tượng hoặc sự kiện:** các lớp hiếm, số đối tượng/sự kiện trên một mẫu, và tỷ lệ nền/đối tượng đều có thể mất cân bằng.

Không nên dùng công thức trọng số cho bài toán **một nhãn** rồi áp dụng nguyên xi vào đa nhãn hoặc phân đoạn nếu chưa xét đơn vị tính loss và cấu trúc nhãn.

## 3. Đánh giá đúng trước khi chọn giải pháp

### 3.1. Confusion matrix và bẫy accuracy

Với bài toán nhị phân và quy ước lớp 1 là positive:

| Nhãn thật / Dự đoán | Dự đoán 1 | Dự đoán 0 |
|---|---:|---:|
| **Thật 1** | TP — đúng positive | FN — bỏ sót positive |
| **Thật 0** | FP — báo nhầm positive | TN — đúng negative |

Các metric cơ bản:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\quad
\mathrm{Recall}=\frac{TP}{TP+FN},
\]

\[
\mathrm{Specificity}=\frac{TN}{TN+FP},
\quad
\mathrm{Accuracy}=\frac{TP+TN}{TP+TN+FP+FN},
\]

\[
F_1=\frac{2PR}{P+R}
=\frac{2TP}{2TP+FP+FN},
\quad
\mathrm{BalancedAccuracy}=\frac{\mathrm{Recall}+\mathrm{Specificity}}2.
\]

Trong đó `P` là precision và `R` là recall. Với mẫu số bằng 0, cần công bố quy ước xử lý (ví dụ gán precision/F1 bằng 0 khi không có dự đoán dương) thay vì coi phép chia không xác định là một kết quả hợp lệ.

Xét **1.000 mẫu đánh giá**, gồm 950 negative và 50 positive:

| Mô hình | TP | FN | FP | TN | Accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A: luôn đoán negative | 0 | 50 | 0 | 950 | 95% | 0* | 0% | 0 |
| B: phát hiện được một phần lớp hiếm | 30 | 20 | 30 | 920 | 95% | 50% | 60% | 54,5% |

\* Precision của A có mẫu số 0; bảng áp dụng quy ước báo cáo bằng 0.

Cả hai mô hình có **cùng accuracy = 95%**, nhưng B thu hồi được 60% positive, trong khi A bỏ sót toàn bộ. Balanced accuracy của A là 50%; của B là:

\[
\frac{0.60+920/950}{2}\approx0.7842=78.42\%.
\]

Ví dụ này cho thấy việc báo một metric tổng hợp có thể làm che mất hành vi trên lớp cần quan tâm.

### 3.2. Macro, weighted và per-class metrics

Với `C` lớp, ta có thể tính precision, recall, F1 **riêng từng lớp** theo cách one-vs-rest, rồi tổng hợp:

- **Macro-F1:** trung bình F1 của các lớp, mỗi lớp có trọng lượng ngang nhau. Hữu ích để nhìn chất lượng trên lớp hiếm, nhưng biến thiên lớn khi lớp quá ít mẫu.
- **Weighted-F1:** trung bình F1 theo số mẫu thật của từng lớp (support). Có thể vẫn chịu ảnh hưởng lớn từ lớp phổ biến.
- **Micro-F1:** gộp TP/FP/FN của các lớp rồi tính F1; trong phân loại đa lớp một nhãn, micro-F1 bằng accuracy.
- **Per-class recall/precision:** cần báo riêng cho các lớp quan trọng, không chỉ báo giá trị trung bình.

Với bài toán hiếm positive, đường **precision–recall (PR)** và **average precision (AP)** thường cho thông tin hữu ích hơn chỉ dựa vào ROC-AUC. AP là cách tổng hợp theo thứ hạng dự đoán trên các mức recall; không đồng nhất hoàn toàn với mọi cách tính diện tích hình thang dưới PR curve. Tỷ lệ positive trong tập đánh giá ảnh hưởng mạnh tới độ khó và mức baseline của precision/AP, nên phải ghi rõ **prevalence** của tập dùng để đánh giá.

### 3.3. Metric gắn với chi phí thực tế

Nếu bỏ sót lỗi máy có chi phí cao, có thể ưu tiên recall lớp lỗi với một giới hạn FP/hour. Nếu cảnh báo sai gây gián đoạn vận hành, precision và false positive rate có thể quan trọng hơn. Với tập nhãn phân loại nhiều lớp, yêu cầu có thể là “recall mỗi lớp phải trên một ngưỡng” hoặc “macro-F1 cao, đồng thời precision lớp nguy hiểm không dưới mức quy định”.

**Metric đánh giá** và **hàm loss huấn luyện** có thể khác nhau. Cross-entropy thường được dùng làm loss khả vi; còn F1, PR-AUC hoặc số cảnh báo sai là những metric được tính ngoài vòng backpropagation.

## 4. Ba hướng xử lý mất cân bằng và cách chúng tác động

| Phương pháp | Thay đổi trực tiếp | Ưu điểm | Giới hạn/rủi ro |
|---|---|---|---|
| Oversampling lớp hiếm | Phân phối mẫu đưa vào các mini-batch | Lớp hiếm được nhìn thấy nhiều hơn trong số bước cố định | Mẫu có thể bị lặp, dễ học thuộc, ảnh hưởng hiệu chỉnh xác suất |
| Undersampling lớp phổ biến | Giảm hoặc chọn bớt mẫu lớp phổ biến | Giảm lượng dữ liệu và thời gian mỗi epoch | Mất thông tin của lớp phổ biến nếu loại bỏ quá nhiều |
| Trọng số theo lớp/mẫu | Mức đóng góp vào loss và gradient | Không phải nhân bản hay loại dữ liệu | Trọng số quá lớn làm gradient nhiễu, dễ giảm precision |
| Focal loss | Giảm ảnh hưởng tương đối của mẫu dễ, tập trung mẫu khó | Hữu ích trong một số bài toán lệch nền/đối tượng | Cần chọn tham số `\gamma`, `\alpha`; “khó” có thể là nhãn nhiễu |
| Chọn threshold | Quy tắc biến xác suất/logit thành nhãn | Dễ kiểm soát trade-off precision–recall | Không thay đổi năng lực xếp hạng; phải chọn trên validation |

Ba hướng chính của tiêu đề bài học là **lấy mẫu, trọng số và hàm mất mát**. Điều chỉnh threshold là bước bổ sung ở giai đoạn ra quyết định; nó không thay thế việc học một biểu diễn tốt.

## 5. Lấy mẫu: oversampling, undersampling và batch

### 5.1. Oversampling

Nếu train có 900 mẫu lớp 0 và 100 mẫu lớp 1, muốn các lớp có xác suất được rút ngang nhau, có thể chọn **trọng số lấy mẫu nghịch tần suất**:

\[
s_i=\frac{1}{n_{y_i}}.
\]

Tổng trọng số của mỗi lớp lúc đó bằng 1:

\[
\sum_{i:y_i=c}s_i=n_c\cdot\frac1{n_c}=1.
\]

Vì vậy khi lấy mẫu **có hoàn lại** theo xác suất tỷ lệ với `s_i`, xác suất rút lớp 0 và lớp 1 đều là 50%. Điều này áp dụng khi mỗi mẫu thuộc đúng một lớp và lớp có mặt trong train.

Trong PyTorch, `torch.utils.data.WeightedRandomSampler` nhận **một trọng số cho mỗi mẫu**, không phải một vector gồm đúng `C` trọng số lớp:

```python
import torch
from torch.utils.data import DataLoader, WeightedRandomSampler

# train_dataset là Dataset map-style, nhãn theo từng mẫu đã nằm trong y_train.
# Ví dụ: y_train.dtype == torch.long và các giá trị là 0 hoặc 1.
class_counts = torch.bincount(y_train, minlength=2)
if (class_counts == 0).any():
    raise ValueError("Train thiếu ít nhất một lớp")

per_class_weight = 1.0 / class_counts.double()
per_sample_weight = per_class_weight[y_train]

sampler = WeightedRandomSampler(
    weights=per_sample_weight,
    num_samples=len(y_train),
    replacement=True,
    generator=torch.Generator().manual_seed(17),
)

train_loader = DataLoader(
    train_dataset,
    batch_size=64,
    sampler=sampler,
    num_workers=0,
)
```

**Phân biệt ba khái niệm:**

1. `per_class_weight` gồm một giá trị mỗi lớp, dùng để tra theo nhãn.
2. `per_sample_weight` có đúng `len(train_dataset)` phần tử theo đúng thứ tự mẫu trong Dataset.
3. `WeightedRandomSampler` tạo **chỉ số mẫu** theo trọng số; `DataLoader` dùng chỉ số đó lấy dữ liệu và ghép batch.

Không dùng `shuffle=True` đồng thời với `sampler`, vì hai tùy chọn cùng quyết định thứ tự lấy mẫu. Trong ví dụ, `replacement=True` cho phép một mẫu hiếm được lấy nhiều lần. `num_samples=len(y_train)` giữ **số lượt lấy mẫu mỗi epoch** bằng độ dài tập train gốc; nó **không** làm số mẫu duy nhất tăng lên. Mỗi batch và cả epoch có thể không cân bằng đúng tuyệt đối do lấy mẫu ngẫu nhiên.

Nếu oversampling chỉ bằng cách nhân bản y hệt mẫu, không thêm thông tin mới. Có thể kết hợp biến đổi dữ liệu **chỉ trên train** khi hợp lý, nhưng augmentation cần giữ nguyên nhãn và không tạo mẫu bất khả thi. Ví dụ lật ngang ảnh có thể an toàn cho một số phân loại ảnh nhưng không phù hợp khi hướng trái/phải chứa thông tin nhãn.

### 5.2. Undersampling

Có thể giữ 100 mẫu của lớp hiếm và chọn ngẫu nhiên 100/900 mẫu của lớp phổ biến để tạo train 1:1. Cách này làm giảm mạnh số lượt xử lý mỗi epoch, nhưng **loại bỏ 800 mẫu lớp phổ biến trong một lần chọn** và có thể mất các ví dụ khó.

Các cách giảm tác động:

- Chọn lại tập negative theo từng epoch hoặc nhiều lượt, thay vì cố định một tập con rất nhỏ.
- Kết hợp lựa chọn nhóm/độ khó có kiểm soát nếu bài toán đòi hỏi, nhưng tránh chọn dựa vào thông tin từ validation/test.
- Giữ nguyên validation/test để biết hiệu quả thật trên phân phối ngoài đời.

Việc tăng/giảm tỷ lệ mẫu làm thay đổi **phân phối train mà thuật toán quan sát**. Không được tự động diễn giải điểm softmax/sigmoid của mô hình huấn luyện trên phân phối 50:50 là xác suất đúng trong môi trường 95:5.

### 5.3. Trộn batch cân bằng và sampling theo thời gian

Trong dữ liệu chuỗi thời gian, chọn từng cửa sổ theo trọng số có thể khiến mô hình thấy nhiều cửa sổ liền kề gần như trùng nhau của cùng một sự kiện. Với ảnh cùng người/bệnh nhân hoặc âm thanh cùng người nói, tình trạng tương tự xảy ra khi nhân bản các quan sát có tương quan.

Khi đó, cân nhắc lấy mẫu **theo phiên/nhóm/sự kiện**, rồi chọn các cửa sổ trong nhóm, hoặc giới hạn số mẫu trùng lặp cho một thực thể. Quy trình chính xác phụ thuộc tính độc lập và mục tiêu suy luận. Với bài toán sequence labeling, việc xé nhỏ/chọn cửa sổ tùy ý cũng có thể phá vỡ ngữ cảnh thời gian cần thiết.

## 6. Trọng số theo lớp và theo mẫu

Thay vì thay phân phối lấy mẫu, ta có thể giữ mỗi mẫu xuất hiện theo quy trình gốc và điều chỉnh đóng góp của chúng vào loss.

Với cross-entropy mẫu `i` và trọng số dương `w_{y_i}`:

\[
L_{\mathrm{weighted}}
=\frac{\sum_i w_{y_i}\,\ell_i}{\sum_i w_{y_i}}
\]

là một cách lấy trung bình có trọng số phổ biến. Tuy nhiên, **quy tắc chuẩn hóa cụ thể phụ thuộc API loss và `reduction`**. Không thể mặc định mọi loss đều chia cho tổng trọng số: `CrossEntropyLoss` với class indices và `reduction="mean"` thường chuẩn hóa theo tổng các trọng số của target trong batch; `BCEWithLogitsLoss` với `reduction="mean"` chia tổng phần tử, kể cả khi dùng `pos_weight`.

### 6.1. CrossEntropyLoss cho phân loại đa lớp một nhãn

Công thức trọng số cân bằng thường dùng:

\[
w_c=\frac{N}{C\,n_c},
\]

với `C` là số lớp, `N` số mẫu train và `n_c>0`. Khi dữ liệu có 900 mẫu lớp 0 và 100 mẫu lớp 1:

\[
w_0=\frac{1000}{2\cdot900}\approx0.556,
\quad
w_1=\frac{1000}{2\cdot100}=5.
\]

Tỷ số trọng số là `w_1/w_0=9`. Trong PyTorch:

```python
import torch
from torch import nn

# y_train: tensor Long gồm nhãn 0/1, chỉ lấy từ tập train.
counts = torch.bincount(y_train, minlength=2).float()
if torch.any(counts == 0):
    raise ValueError("Không ước lượng trọng số cho lớp không có mẫu")

weights = counts.sum() / (len(counts) * counts)
weights = weights.to(device)

criterion = nn.CrossEntropyLoss(weight=weights)

# Ví dụ cho B mẫu:
# logits: (B, 2), float; labels: (B,), long; cả hai cùng device
loss = criterion(logits, labels)
```

Trong ví dụ `CrossEntropyLoss`, mô hình phải xuất **hai logits** `(B,2)` và label là class index `(B,)` kiểu `torch.long`. Không gọi softmax trước loss.

Nếu lớp 1 cực hiếm, trọng số nghịch tần suất có thể rất lớn; đây là điểm khởi đầu để thử nghiệm, không phải giá trị tối ưu mặc định. Có thể thử giới hạn trọng số, dùng trọng số mềm hơn hoặc lựa chọn focal loss, dựa trên validation.

### 6.2. BCEWithLogitsLoss cho phân loại nhị phân một logit

Với logit `z`, nhãn `y\in\{0,1\}` và xác suất `p=\sigma(z)`, binary cross-entropy không trọng số là:

\[
\ell(z,y)=-y\log p-(1-y)\log(1-p).
\]

`nn.BCEWithLogitsLoss` kết hợp sigmoid và BCE theo cách ổn định số. Tham số `pos_weight=q` **chỉ nhân phần loss khi nhãn là 1**:

\[
\ell_q(z,y)
=-q\,y\log p-(1-y)\log(1-p).
\]

Giá trị khởi đầu thường thử là:

\[
q=\frac{n_{\mathrm{negative}}}{n_{\mathrm{positive}}}
=\frac{900}{100}=9.
\]

Ví dụ:

```python
from torch import nn

n_negative, n_positive = 900, 100
pos_weight = torch.tensor(
    [n_negative / n_positive],
    dtype=torch.float32, device=device
)

criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

# Binary logits một chiều:
# logits: (B,), float; labels: (B,), float chứa 0 hoặc 1.
# pos_weight có shape (1,), broadcast được với (B,).
loss = criterion(logits, labels)
```

**Phân biệt `weight` với `pos_weight` của BCE:**

- `pos_weight` nhân riêng thành phần **positive**.
- `weight` của `BCEWithLogitsLoss` nhân **toàn bộ loss phần tử**, hữu ích khi cần trọng số cho từng vị trí hoặc mẫu và phải chọn shape broadcast cẩn thận.
- Với `reduction="mean"`, loss BCE được chia theo **số phần tử**, không chia cho tổng trọng số hiệu dụng. Vì vậy thay `pos_weight` có thể thay cả độ lớn gradient; learning rate có thể cần kiểm tra lại.

Cũng có thể dùng `CrossEntropyLoss` cho nhị phân nếu mô hình xuất hai logits; khi đó label phải là chỉ số nguyên. Không tráo đổi hai kiểu đầu ra/nhãn tùy ý.

### 6.3. Trọng số theo mẫu

Nếu mức quan trọng phụ thuộc từng quan sát (ví dụ lỗi máy phát sinh trên nhiều loại thiết bị), cần trọng số `v_i` theo từng mẫu. Với `reduction="none"`:

```python
import torch.nn.functional as F

# logits: (B, C), labels: (B,), sample_weights: (B,)
per_sample_loss = F.cross_entropy(
    logits, labels, reduction="none"
)

weighted_loss = (
    per_sample_loss * sample_weights
).sum() / sample_weights.sum().clamp_min(1e-12)
```

Công thức trên giả định `sample_weights` **dương hoặc không âm** và có tổng dương để trung bình có ý nghĩa. Nếu tất cả trọng số đều bằng 0, việc chỉ chặn mẫu số bằng epsilon không tạo ra một batch huấn luyện có thông tin; tốt hơn bỏ qua batch hoặc xử lý quy tắc gán trọng số.

Không nên nhầm `sample_weights` dùng tính loss với `per_sample_weight` dùng chọn index cho `WeightedRandomSampler`: cùng một mảng số nhưng hoạt động ở **hai giai đoạn khác nhau**.

## 7. Hàm mất mát chuyên biệt: focal loss và các biến thể

### 7.1. Focal loss: giảm trọng số của mẫu dễ

Trong một số bài toán, lớp phổ biến có rất nhiều mẫu **dễ phân loại** khiến tổng gradient từ chúng áp đảo phần đóng góp của mẫu khó. Focal loss điều chỉnh binary cross-entropy theo độ tin cậy cho nhãn đúng:

\[
p_t=
\begin{cases}
p,&y=1,\\
1-p,&y=0,
\end{cases}
\qquad
\mathrm{FL}(p_t)
=-\alpha_t(1-p_t)^\gamma \log(p_t),
\]

với `\gamma\ge0`. Ở đây `\alpha_t` là hệ số trọng số có thể tùy chọn; với thiết lập nhị phân thường dùng `\alpha_t=\alpha` khi `y=1` và `1-\alpha` khi `y=0`. Khi `\gamma=0`, focal loss trở về BCE có hệ số `\alpha_t` (nếu `\alpha_t=1` cho mọi mẫu thì đúng BCE chuẩn).

Hệ số `(1-p_t)^\gamma` giảm về 0 khi mô hình đã rất tự tin và đúng. Ví dụ `\gamma=2`:

- Với mẫu dễ, `p_t=0.9`, hệ số `(1-0.9)^2=0.01`.
- Với mẫu khó, `p_t=0.2`, hệ số `(1-0.2)^2=0.64`.

Mẫu khó có đóng góp tương đối lớn hơn; tuy nhiên **mẫu khó cũng có thể là mẫu bị gán nhãn sai hoặc nhiễu**. Focal loss không tự động chữa dữ liệu nhãn nhiễu.

### 7.2. Cài đặt focal loss nhị phân ổn định số

Thay vì lấy sigmoid rồi log thủ công, dùng `binary_cross_entropy_with_logits` để tránh tràn/thiếu chính xác khi logit có độ lớn cao:

```python
import torch
import torch.nn.functional as F

def binary_focal_loss(logits, targets, gamma=2.0, alpha=0.75):
    # logits và targets có cùng shape; targets float, chứa 0 hoặc 1.
    if logits.shape != targets.shape:
        raise ValueError("logits và targets phải cùng shape")
    if gamma < 0 or not 0 <= alpha <= 1:
        raise ValueError("gamma >= 0 và 0 <= alpha <= 1")

    bce = F.binary_cross_entropy_with_logits(
        logits, targets, reduction="none"
    )
    pt = torch.exp(-bce)  # Xác suất nhãn đúng, tính qua BCE ổn định số.
    alpha_t = torch.where(
        targets == 1,
        torch.as_tensor(alpha, device=targets.device, dtype=targets.dtype),
        torch.as_tensor(1.0 - alpha, device=targets.device, dtype=targets.dtype),
    )
    return (alpha_t * (1 - pt).pow(gamma) * bce).mean()
```

Đoạn mã phù hợp với **nhãn nhị phân cứng 0/1**. Với soft labels, label smoothing, multi-label hay loss mask cho dữ liệu padded, cách định nghĩa và reduction cần được xem xét riêng.

### 7.3. Loss dựa trên overlap trong phân đoạn ảnh

Với semantic segmentation, số pixel nền thường áp đảo số pixel đối tượng. Ngoài weighted cross-entropy hoặc BCE, các biến thể **Dice loss**, **Tversky loss** hoặc focal loss có thể được sử dụng để nhấn mạnh vùng hiếm hay lỗi false negative.

Một dạng soft Dice cho xác suất `p_i\in[0,1]` và nhãn nhị phân `y_i\in\{0,1\}` là:

\[
\mathrm{Dice}_{\text{soft}}
=\frac{2\sum_i p_i y_i+\epsilon}
{\sum_i p_i+\sum_i y_i+\epsilon},
\qquad
L_{\mathrm{Dice}}=1-\mathrm{Dice}_{\text{soft}}.
\]

Phải nêu rõ cách gộp theo **ảnh, batch hay lớp**, quy ước xử lý lớp không có pixel dương và mask vùng không hợp lệ. Không phải mọi cách tính Dice loss đều tương đương nhau. Nếu tính riêng từng ảnh rồi lấy trung bình, ảnh không chứa đối tượng có thể được xử lý rất khác so với cách gộp pixel cả batch.

### 7.4. Nên bắt đầu từ loss nào?

Với bài toán mới, thường nên có **baseline loss đơn giản** (`CrossEntropyLoss` hoặc `BCEWithLogitsLoss`) trước, sau đó thay đổi **một yếu tố mỗi lần**: sampling, class weighting, focal, threshold. Loss phức tạp hơn không mặc nhiên đạt kết quả tốt hơn; hiệu quả phụ thuộc quy mô, mức nhiễu nhãn, dữ liệu đầu vào và metric mục tiêu.

## 8. Vì sao không nên kết hợp mọi kỹ thuật ngay từ đầu?

Một câu hỏi thường gặp: “Có thể vừa oversample lớp hiếm 9 lần vừa đặt `pos_weight=9` không?” Về mặt mã, có thể; nhưng trong nhiều tình huống điều đó làm **tăng ảnh hưởng của lớp hiếm hai lần**.

Trên tập gốc 900 negative và 100 positive, oversampling có hoàn lại đưa kỳ vọng tỷ lệ train quan sát từ 9:1 thành khoảng 1:1. Nếu tiếp tục đặt `pos_weight=9` như trước, trong loss trung bình positive lại chịu trọng số tương đối cao hơn negative. Cách này có thể tăng recall nhưng cũng tăng false positive hoặc làm mô hình không ổn định. Không có quy tắc rằng kết hợp luôn sai; điểm quan trọng là **đo và giải thích ảnh hưởng tổng hợp**, thay vì mặc định nhiều kỹ thuật sẽ tốt hơn.

Về mặt kỳ vọng, lấy mẫu không đều hoặc gán trọng số loss đều có thể làm thay đổi ảnh hưởng tương đối của từng lớp lên gradient, nhưng **hai thủ thuật không hoàn toàn tương đương**: thứ tự batch, việc lặp mẫu, đặc tính BatchNorm/Dropout, quy tắc chuẩn hóa loss và mức nhiễu gradient đều ảnh hưởng đường huấn luyện. Vì vậy, khi so sánh, nên kiểm soát budget theo số bước cập nhật, learning rate, kích thước batch hiệu dụng và seed.

## 9. Thực hành PyTorch: so sánh baseline, weighted loss và oversampling

Ta xây dựng bài toán phân loại hai chiều với đúng **900 negative và 100 positive** (tỷ lệ 9:1). Hai lớp được sinh từ các phân phối Gaussian có phần chồng lấn. Sau khi **chia theo lớp** thành train 60%, validation 20% và test 20%, ta chạy ba cấu hình độc lập:

- **Baseline:** lấy mẫu ngẫu nhiên bình thường, `BCEWithLogitsLoss` không trọng số.
- **Weighted loss:** giữ phân phối mẫu train, đặt `pos_weight=n_0/n_1` chỉ từ train.
- **Oversampling:** `WeightedRandomSampler` cân bằng xác suất chọn lớp, giữ loss không trọng số.

Ta không cân bằng tập validation/test. Sau khi huấn luyện, mỗi mô hình được chọn **threshold** trên validation để tối đa F1 của lớp positive; tiếp đó chọn **phương pháp có F1 validation cao nhất** và chỉ đánh giá phương pháp đã chọn trên test.

### 9.1. Mã đầy đủ

Mã sau là một chương trình độc lập sử dụng **PyTorch thuần**, không cần tải dữ liệu ngoài. Mỗi mô hình có cùng kiến trúc, seed khởi tạo, số epoch và batch size. Kết quả cụ thể có thể dao động theo môi trường thực thi; trọng tâm là quan sát sự thay đổi metric giữa các cấu hình.

```python
import torch
from torch import nn
from torch.utils.data import TensorDataset, DataLoader, WeightedRandomSampler


def build_data():
    # Hai lớp có phân phối chồng lấn.
    rng = torch.Generator().manual_seed(42)
    x_neg = torch.randn((900, 2), generator=rng)
    x_pos = torch.randn((100, 2), generator=rng) + 1.25
    x_all = torch.cat([x_neg, x_pos], dim=0).float()
    y_all = torch.cat([torch.zeros(900), torch.ones(100)]).float()

    # Chia theo từng lớp: train 60%, valid 20%, test 20%.
    split_rng = torch.Generator().manual_seed(123)
    parts = [[], [], []]
    for cls in (0, 1):
        idx = torch.where(y_all.long() == cls)[0]
        idx = idx[torch.randperm(idx.numel(), generator=split_rng)]
        n = idx.numel()
        a, b = int(0.6 * n), int(0.8 * n)
        for part, indices in zip(parts, (idx[:a], idx[a:b], idx[b:])):
            part.append(indices)

    train_idx, valid_idx, test_idx = [torch.cat(group) for group in parts]
    return (
        (x_all[train_idx], y_all[train_idx]),
        (x_all[valid_idx], y_all[valid_idx]),
        (x_all[test_idx], y_all[test_idx]),
    )


class BinaryMLP(nn.Module):
    def __init__(self):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(2, 16),
            nn.ReLU(),
            nn.Linear(16, 1),
        )

    def forward(self, x):
        return self.network(x).squeeze(-1)  # logits (B,)


def make_train_loader(x_train, y_train, strategy):
    dataset = TensorDataset(x_train, y_train)
    if strategy == "oversample":
        counts = torch.bincount(y_train.long(), minlength=2)
        if (counts == 0).any():
            raise ValueError("Tập train thiếu lớp")
        sample_weights = (1.0 / counts[y_train.long()].double())
        sampler = WeightedRandomSampler(
            weights=sample_weights,
            num_samples=len(y_train),
            replacement=True,
            generator=torch.Generator().manual_seed(7),
        )
        return DataLoader(dataset, batch_size=64, sampler=sampler,
                          num_workers=0)

    return DataLoader(
        dataset, batch_size=64, shuffle=True, num_workers=0,
        generator=torch.Generator().manual_seed(7),
    )


def predict_probabilities(model, data_loader, device):
    model.eval()
    ys, probabilities = [], []
    with torch.inference_mode():
        for x, y in data_loader:
            logits = model(x.to(device))
            probabilities.append(torch.sigmoid(logits).cpu())
            ys.append(y.cpu())
    return torch.cat(ys), torch.cat(probabilities)


def metrics(y_true, probability, threshold=0.5):
    target = y_true.bool()
    prediction = probability >= threshold

    tp = int((prediction & target).sum().item())
    fp = int((prediction & ~target).sum().item())
    tn = int((~prediction & ~target).sum().item())
    fn = int((~prediction & target).sum().item())

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    specificity = tn / (tn + fp) if (tn + fp) else 0.0
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0
    accuracy = (tp + tn) / len(y_true)
    balanced_accuracy = 0.5 * (recall + specificity)

    return {
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "balanced_accuracy": balanced_accuracy,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
    }


def run_strategy(strategy, train, valid, device, epochs=25):
    x_train, y_train = train
    x_valid, y_valid = valid

    train_loader = make_train_loader(x_train, y_train, strategy)
    valid_loader = DataLoader(
        TensorDataset(x_valid, y_valid), batch_size=128, shuffle=False
    )

    # Đặt lại seed cho khởi tạo tham số trước mỗi chiến lược.
    torch.manual_seed(2026)
    model = BinaryMLP().to(device)

    if strategy == "weighted_loss":
        count = torch.bincount(y_train.long(), minlength=2)
        pos_weight = torch.tensor(
            [float(count[0]) / float(count[1])], device=device
        )
        criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    else:
        criterion = nn.BCEWithLogitsLoss()

    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

    for epoch in range(epochs):
        model.train()
        for x, y in train_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(x)
            loss = criterion(logits, y)
            loss.backward()
            optimizer.step()

    # Chọn threshold chỉ bằng validation.
    y_valid_true, valid_prob = predict_probabilities(
        model, valid_loader, device
    )
    candidate_thresholds = [
        float(t) for t in (torch.arange(10, 91, 5) / 100.0)
    ]
    best_threshold = max(
        candidate_thresholds,
        key=lambda t: metrics(y_valid_true, valid_prob, t)["f1"],
    )
    valid_scores = metrics(y_valid_true, valid_prob, best_threshold)

    return model, best_threshold, valid_scores


def main():
    train, valid, test = build_data()
    print("Train class counts:", torch.bincount(train[1].long()).tolist())
    print("Valid class counts:", torch.bincount(valid[1].long()).tolist())
    print("Test  class counts:", torch.bincount(test[1].long()).tolist())

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    candidates = []
    for strategy in ("baseline", "weighted_loss", "oversample"):
        model, threshold, validation = run_strategy(
            strategy, train, valid, device
        )
        print(f"\nStrategy: {strategy}, threshold={threshold:.2f}")
        print(
            f"Validation: F1={validation['f1']:.3f}, "
            f"precision={validation['precision']:.3f}, "
            f"recall={validation['recall']:.3f}"
        )
        candidates.append((strategy, model, threshold, validation))

    # Chọn cả chiến lược lẫn threshold bằng validation.
    best_name, best_model, best_threshold, _ = max(
        candidates, key=lambda item: item[3]["f1"]
    )

    # Test chỉ được dùng sau khi đã chốt phương pháp và threshold.
    x_test, y_test = test
    test_loader = DataLoader(
        TensorDataset(x_test, y_test), batch_size=128, shuffle=False
    )
    y_test_true, test_prob = predict_probabilities(
        best_model, test_loader, device
    )
    testing = metrics(y_test_true, test_prob, best_threshold)
    print(f"\nSelected: {best_name}, threshold={best_threshold:.2f}")
    print(
        f"Test: F1={testing['f1']:.3f}, "
        f"precision={testing['precision']:.3f}, "
        f"recall={testing['recall']:.3f}, "
        f"balanced_acc={testing['balanced_accuracy']:.3f}, "
        f"confusion=TP:{testing['tp']} FP:{testing['fp']} "
        f"FN:{testing['fn']} TN:{testing['tn']}"
    )


if __name__ == "__main__":
    main()
```

Kỳ vọng về số lượng ban đầu là **train: [540, 60], validation: [180, 20], test: [180, 20]** theo thứ tự `[negative, positive]`. Do đó `pos_weight` cho nhánh weighted loss bằng `540/60=9`. Trong nhánh oversampling, số lượt lấy mẫu mỗi epoch là 600, nhưng xác suất chọn negative/positive xấp xỉ ngang nhau; số mẫu **phân biệt** được rút sẽ nhỏ hơn hoặc bằng 600.

**Điều cần quan sát:**

- Mức tăng recall lớp positive thường đi kèm khả năng tăng false positive; không mặc định F1 của phương án cân bằng luôn tốt hơn baseline.
- Threshold tốt nhất **có thể khác 0.5** cho từng chiến lược. So sánh ở threshold 0.5 trước và sau khi chọn trên validation có thể giúp thấy tác động riêng của loss/sampling với tác động của quy tắc ra quyết định.
- Để đánh giá nghiêm túc, lặp thí nghiệm qua **nhiều seed**, tách kết quả train/validation/test, báo độ phân tán và bổ sung confidence interval khi tập positive rất nhỏ.
- Với bộ dữ liệu giả lập chỉ có 20 positive trong test, mỗi sai lầm làm recall đổi 5 điểm phần trăm. Do đó không nên đưa ra kết luận tổng quát từ một lần chạy nhỏ.

### 9.2. Một biến thể đa lớp

Với nhãn `y\in\{0,1,2\}` và tần suất train `[800,150,50]`, có thể thử:

\[
w_c=\frac{1000}{3n_c}
\quad\Longrightarrow\quad
[w_0,w_1,w_2]\approx[0.417,2.222,6.667].
\]

Dùng `nn.CrossEntropyLoss(weight=...)` với logits `(B,3)` và nhãn kiểu `long` `(B,)`; hoặc sampler có trọng số mỗi mẫu được tra từ `y_i`. Khi báo cáo, cần **macro-F1 và recall từng lớp**, đặc biệt lớp 2. Nếu một lớp không có mẫu trong train, không nên tính `1/n_c`; phải giải quyết sự thiếu dữ liệu và thiết kế chia tập trước.

## 10. Cân bằng train không có nghĩa cân bằng validation/test

Validation/test nên phản ánh phân phối của tình huống sử dụng thực tế hoặc một phân phối đánh giá được công bố rõ ràng. Nếu tập đánh giá bị cân bằng nhân tạo, precision và các metric nhạy với tỷ lệ lớp có thể không phản ánh hoạt động trong môi trường thật.

Ví dụ một mô hình có `\mathrm{TPR}=0.90` và `\mathrm{FPR}=0.05`. Với prevalence positive là `\pi`, precision dự kiến (dưới giả định các tỷ lệ lỗi giữ nguyên) là:

\[
\mathrm{Precision}
=\frac{\pi\,\mathrm{TPR}}
{\pi\,\mathrm{TPR}+(1-\pi)\,\mathrm{FPR}}.
\]

- Nếu `\pi=0.50`, precision `=0.90/(0.90+0.05)\approx94.7\%`.
- Nếu `\pi=0.01`, precision `=0.009/(0.009+0.0495)\approx15.4\%`.

Cùng TPR/FPR nhưng thay prevalence từ 50% xuống 1% khiến precision giảm mạnh. Điều này đặc biệt quan trọng với phát hiện lỗi hiếm, bất thường tài chính, sự cố thiết bị hoặc cảnh báo y tế.

### 10.1. Chọn threshold đúng quy trình

Từ sigmoid `p=\sigma(z)`, quy tắc `\hat y=\mathbf{1}[p\ge t]` phụ thuộc threshold `t`. Giảm `t` thường tăng recall nhưng có thể làm tăng FP và giảm precision. Tăng `t` thường làm ngược lại; mức thay đổi thực tế phụ thuộc phân bố điểm mô hình.

Quy trình nên là:

1. Huấn luyện mô hình trên train; lựa chọn kiến trúc, loss và hyperparameter theo validation.
2. Lấy xác suất/điểm dự đoán trên **validation**; thử tập threshold hoặc tối ưu một mục tiêu rõ ràng như F1, precision tối thiểu hay chi phí kỳ vọng.
3. Chốt **một threshold**, không sửa theo kết quả test.
4. Đánh giá một lần trên test và báo confusion matrix cùng metric phù hợp.
5. Khi phân phối triển khai thay đổi, kiểm tra lại hiệu chỉnh xác suất, threshold và hiệu quả thực tế qua dữ liệu được phép sử dụng.

Nếu cần xác suất mang ý nghĩa xác suất sự kiện thật, nên đánh giá **calibration** bằng reliability diagram, Brier score hoặc log loss trên tập phù hợp. Oversampling và class weighting làm thay đổi quá trình tối ưu và có thể khiến sigmoid/softmax sau huấn luyện **không được hiệu chỉnh theo prevalence triển khai**. Không nên mặc nhiên coi `0.8` có nghĩa sự kiện sẽ xảy ra trong 80% tình huống tương tự mà chưa kiểm tra.

### 10.2. Ưu tiên metric nào?

| Mục tiêu | Metric/điều kiện gợi ý | Ghi chú |
|---|---|---|
| Hiếm sự cố, chi phí bỏ sót lớn | Recall lớp sự cố; FN; recall tại precision/FP budget | Không tối ưu recall tuyệt đối nếu FP không thể chấp nhận |
| Cảnh báo ít, độ tin cậy cao | Precision; FP trên 1.000 mẫu/giờ/thiết bị | Nêu rõ prevalence và đơn vị thời gian |
| Cân bằng hai loại lỗi khi cần phát hiện positive | F1, PR curve/AP, confusion matrix | F1 không xét trực tiếp TN |
| Công bằng giữa nhiều lớp | Macro-F1, per-class recall, balanced accuracy | Báo support và độ bất định |
| Dự đoán xác suất | Log loss, Brier, calibration, PR/ROC | Calibration và ranking là hai tính chất khác nhau |

## 11. Trường hợp đặc biệt theo loại dữ liệu

### 11.1. Phân loại đa nhãn

Trong đa nhãn, target thường là ma trận float `Y\in\{0,1\}^{B\times C}`; một mẫu có thể có nhiều nhãn 1 cùng lúc. `BCEWithLogitsLoss` xử lý từng nhãn như bài toán nhị phân. Có thể đặt `pos_weight` theo từng lớp:

\[
q_c=\frac{n_{\mathrm{negative},c}}{n_{\mathrm{positive},c}}.
\]

Với logits `(B,C)`, vector `pos_weight` shape `(C,)` broadcast theo trục lớp. Nhưng `WeightedRandomSampler` chỉ nhận **một trọng số mỗi mẫu**: không thể gán đơn giản trọng số `1/n_c` cho “lớp duy nhất” vì một mẫu mang nhiều nhãn. Nếu cộng trọng số nhãn hiếm, các mẫu có nhiều nhãn positive sẽ thường được lấy nhiều hơn; cần xem tác động lên sự xuất hiện đồng thời của các nhãn và metric per-label.

### 11.2. Semantic segmentation

Nếu logits `(B,C,H,W)`, target dạng class index thường có shape `(B,H,W)` và dtype `long`. `CrossEntropyLoss(weight=...)` có thể dùng vector trọng số theo lớp shape `(C,)`, đồng thời dùng `ignore_index` khi có pixel không được gán nhãn.

Trong segmentation nhị phân với `BCEWithLogitsLoss`, logits/target thường cùng shape `(B,1,H,W)`. `pos_weight` cần broadcast đúng **trục kênh**, ví dụ tensor shape `(1,1,1)` cho một kênh (hoặc `(C,1,1)` cho `C` kênh trong logits `(B,C,H,W)`). Một vector `(C,)` có thể broadcast sai trục khi `H,W` không bằng `C`; luôn kiểm tra shape thật.

Đếm pixel là hữu ích nhưng một ảnh có hàng triệu pixel nền không đồng nghĩa với hàng triệu quan sát độc lập. Ngoài pixel-level metrics, nên đánh giá **Dice/IoU theo ảnh hoặc đối tượng** để tránh bỏ qua vùng hiếm. Cần quyết định rõ cách xử lý ảnh không chứa đối tượng.

### 11.3. Âm thanh, văn bản và chuỗi thời gian

- **Âm thanh:** lớp sự kiện hiếm có thể chỉ xuất hiện trong vài đoạn rất ngắn. Lấy mẫu theo đoạn âm thanh có thể che mất tỷ lệ **khung thời gian** dương; phải phù hợp với cách tính nhãn và metric event-based.
- **Văn bản:** nhãn hiếm đôi khi gắn với nguồn/tác giả/chủ đề đặc biệt. Oversampling cùng một văn bản nhiều lần có thể làm mô hình ghi nhớ mẫu; kiểm tra trùng văn bản gần giống giữa các tập.
- **Chuỗi thời gian:** một sự kiện kéo dài có thể tạo nhiều cửa sổ gần giống nhau. Chia train/test theo cửa sổ ngẫu nhiên sẽ gây rò rỉ; nên chia theo thực thể hoặc khung thời gian phù hợp và cân nhắc thứ tự thời gian.
- **Đồ thị:** khi nhãn nút lệch, lấy mẫu nút hoặc trọng số loss có thể dùng cho node classification. Nhưng các nút có cạnh chung và phép message passing làm phân phối train/val/test phụ thuộc cấu trúc đồ thị; không tách cạnh/nút tùy tiện mà không xác định giao thức transductive/inductive.

### 11.4. Dữ liệu rất hiếm hoặc nhãn chưa đáng tin

Khi chỉ có vài mẫu lớp hiếm, việc nhân bản hoặc đặt trọng số lớn không tạo thêm bằng chứng về đa dạng tình huống. Khi dữ liệu bị lệch do quy trình thu thập hoặc có sai lệch nhãn, cần xem xét:

- Thu thập thêm mẫu đúng phạm vi, hoặc cải thiện cách xác minh/ghi nhãn.
- Phân tích mẫu mà mô hình dự đoán sai để phân biệt lỗi mô hình với lỗi nhãn.
- Dùng augmentation hợp lệ, pretrained representation hoặc thiết kế học biểu diễn phù hợp.
- Khi tập dương gần như không có hoặc không được ghi nhãn đầy đủ, xem xét bài toán detection/anomaly/positive-unlabeled riêng; các công thức giám sát đã trình bày có thể không còn phù hợp.

Không nên tự động tăng `pos_weight` lên mức cực lớn để “sửa” một lớp hầu như không có dữ liệu huấn luyện.

## 12. Các lỗi thường gặp và cách chẩn đoán

| Biểu hiện | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Accuracy cao nhưng không tìm được lớp hiếm | Mô hình đoán lớp phổ biến | In confusion matrix, per-class recall, F1 và support |
| `WeightedRandomSampler` báo lỗi chiều dài | Truyền trọng số theo **lớp** thay vì theo **mẫu** | `len(weights) == len(train_dataset)` |
| Oversampling nhưng tỉ lệ batch vẫn dao động | Lấy mẫu có hoàn lại là ngẫu nhiên | Kiểm tra thống kê nhiều batch/epoch; không mặc định mỗi batch 1:1 |
| Loss bị lỗi shape/dtype | Nhầm CE và BCE, logits/target không tương thích | CE: `(B,C)` + `(B,) long`; BCE: logits/target float cùng shape |
| Weighted CE/weighted BCE làm learning rate khó kiểm soát | Trọng số làm thay đổi quy mô gradient hoặc độ lệch gradient | Theo dõi gradient, loss từng lớp và thử điều chỉnh learning rate |
| Recall tăng nhưng precision giảm mạnh | Thay đổi tầm quan trọng lớp hiếm hoặc threshold thấp | Xem PR curve, FP budget và chọn threshold trên validation |
| Test metric tốt bất thường | Dữ liệu bị nhân bản giữa các tập, oversampling trước khi chia | Chia theo nhóm/thời gian trước; chỉ resample train |
| AUC/F1 dao động mạnh | Test có rất ít positive | Báo support, kết quả qua nhiều seed, khoảng bất định |
| Focal loss học kém | `\alpha,\gamma` không phù hợp, nhãn nhiễu | So sánh baseline và ablation, kiểm tra nhãn mẫu có loss lớn |
| Xác suất quá tự tin khi triển khai | Train prevalence thay đổi, class weighting, domain shift | Kiểm tra calibration trên validation đại diện, đo lại sau triển khai |

Thói quen debug tốt là lấy **một batch thật**, in `x.shape`, `y.shape`, số lượng từng lớp, phân phối logits, loss của từng nhóm rồi kiểm tra gradient. Nếu loss tổng giảm nhưng recall lớp hiếm bằng 0, cần kiểm tra riêng logits/probabilities của lớp đó và threshold thay vì chỉ tăng số epoch.

## 13. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Baseline và metric

Bộ test có 950 negative và 50 positive. Mô hình A luôn dự đoán negative. Mô hình B có `TP=30, FN=20, FP=30, TN=920`.

a. Tính accuracy của A và B.  
b. Tính precision, recall, F1 của B.  
c. Giải thích vì sao chỉ dùng accuracy để chọn mô hình sẽ thiếu thông tin.

<details>
<summary>Đáp án bài 1</summary>

a. Cả hai đều đạt `950/1000=95\%` accuracy.  
b. `P=30/(30+30)=0.5`, `R=30/(30+20)=0.6`, `F_1=60/(60+30+20)=60/110\approx0.545`.  
c. A không phát hiện positive nào, B phát hiện được 60% positive. Accuracy chịu ảnh hưởng mạnh từ 950 negative.

</details>

### Bài 2 — Trọng số từ số mẫu

Tập train có số lượng ba lớp `[800,150,50]`. Hãy tính trọng số cân bằng `w_c=N/(C n_c)` và xác định shape của `weight` để dùng `nn.CrossEntropyLoss`.

<details>
<summary>Đáp án bài 2</summary>

`N=1000`, `C=3`. `w=[1000/2400,1000/450,1000/150]\approx[0.417,2.222,6.667]`. `weight` là tensor float shape `(3,)` trên cùng device mà loss yêu cầu. Logits có shape `(B,3)`, nhãn class index có shape `(B,)` kiểu `long`.

</details>

### Bài 3 — Trọng số lấy mẫu

Tập train có 900 mẫu lớp 0 và 100 mẫu lớp 1, các mẫu được rút độc lập có hoàn lại, xác suất rút tỷ lệ nghịch tần suất lớp.

a. Mỗi mẫu lớp 0 và lớp 1 có trọng số chưa chuẩn hóa bao nhiêu?  
b. Tổng trọng số của mỗi lớp là bao nhiêu?  
c. Trong 1.000 lượt rút, số lượt rút lớp 1 kỳ vọng là bao nhiêu? Có bảo đảm đúng số đó không?

<details>
<summary>Đáp án bài 3</summary>

a. `s_0=1/900`, `s_1=1/100`.  
b. Tổng theo mỗi lớp đều bằng 1.  
c. Xác suất rút lớp 1 là 1/2 nên kỳ vọng 500 lượt; số thực tế dao động ngẫu nhiên, không có bảo đảm đúng 500. Một số mẫu cụ thể có thể được lặp nhiều lần.

</details>

### Bài 4 — Dùng BCE hay CE?

Bài toán phân loại nhị phân có nhãn 0/1. Người học dùng `nn.Linear(32,1)` và nhãn `torch.long` shape `(B,)` với `CrossEntropyLoss`.

a. Chỉ ra điều chưa khớp.  
b. Đưa ra **hai** thiết kế đầu ra/loss/target hợp lệ.

<details>
<summary>Đáp án bài 4</summary>

a. Logits của tầng một đầu ra sau `squeeze(-1)` có shape `(B,)`, không khớp hợp đồng CE phân loại hai lớp với logits `(B,2)`.  
b. Cách 1: `nn.Linear(32,2)` → logits `(B,2)`, target `long` `(B,)`, `CrossEntropyLoss`. Cách 2: `nn.Linear(32,1)` → logits `(B,1)`, target float `(B,1)`, `BCEWithLogitsLoss` (có thể thêm `pos_weight`).

</details>

### Bài 5 — Chọn threshold và prevalence

Một mô hình có `TPR=90\%`, `FPR=5\%`. Hãy tính precision kỳ vọng khi positive chiếm (a) 50% và (b) 1% trong môi trường đánh giá; nêu hệ quả khi lấy mẫu cân bằng train.

<details>
<summary>Đáp án bài 5</summary>

Dùng `P=\pi\cdot0.9/[\pi\cdot0.9+(1-\pi)\cdot0.05]`. Với `\pi=0.5`, `P=0.45/(0.45+0.025)\approx94.7\%`; với `\pi=0.01`, `P=0.009/(0.009+0.0495)\approx15.4\%`. Cân bằng train không làm tỷ lệ positive trong thực tế tăng theo; cần đánh giá trên tập đại diện và kiểm tra threshold/calibration.

</details>

### Bài 6 — So sánh thực nghiệm có kiểm soát

Hãy đề xuất quy trình so sánh: baseline, oversampling và weighted BCE trên một tập dữ liệu văn bản có nhãn hiếm. Bộ dữ liệu gồm nhiều tài liệu gần trùng từ cùng khách hàng.

<details>
<summary>Gợi ý đối chiếu bài 6</summary>

Chia theo khách hàng hoặc nhóm tài liệu để tránh gần trùng lặp xuyên tập; giữ nguyên validation/test không cân bằng nhân tạo. Fit tokenizer/vocab và mọi thống kê dựa trên train theo yêu cầu pipeline. Tính `n_{\text{positive}}` và `n_{\text{negative}}` chỉ từ train; áp dụng sampler/`pos_weight` cho train tương ứng. Giữ kiến trúc, ngân sách cập nhật, batch size và cách đánh giá tương đương; lặp seed, ghi precision, recall, F1, PR/AP cùng support. Chọn hyperparameter/threshold trên validation, chỉ đánh giá test sau khi chốt. Không dùng test để chọn kỹ thuật.

</details>

### Bài 7 — Phản biện việc “cân bằng kép”

Một pipeline gốc có 90% negative, 10% positive. Người học oversample để mỗi class được rút khoảng 50% rồi vẫn đặt `BCEWithLogitsLoss(pos_weight=9)`. Cách làm có chắc chắn sai không? Cần theo dõi điều gì?

<details>
<summary>Gợi ý đối chiếu bài 7</summary>

Không thể khẳng định luôn sai, nhưng hai cơ chế cùng tăng ảnh hưởng của lớp positive và có thể quá mức. Theo dõi FP, precision, recall, PR curve, gradient và loss theo lớp trên validation đúng prevalence. So sánh riêng baseline, chỉ oversampling, chỉ weighted loss và kết hợp bằng cùng ngân sách và seed; chỉ giữ kết hợp nếu metric/chi phí thực tế xác nhận lợi ích.

</details>

## 14. Checklist áp dụng vào một dự án AI_DEEP_LEARNING

- [ ] Thống kê số mẫu và số nhóm độc lập mỗi lớp **trong train**; báo tỷ lệ lớp riêng ở validation/test.
- [ ] Chia dữ liệu trước khi oversample/augment; dùng group/time split khi các quan sát có quan hệ.
- [ ] Định nghĩa lớp positive và chi phí FN/FP trước khi chọn metric.
- [ ] Huấn luyện baseline với loss thông thường, ghi confusion matrix và per-class metrics.
- [ ] Khi thử sampling, truyền trọng số **mỗi mẫu** cho `WeightedRandomSampler` và không dùng `shuffle=True` đồng thời.
- [ ] Khi thử weighted CE/BCE, bảo đảm shape, dtype, device và quy tắc chuẩn hóa loss đều đúng.
- [ ] Khi thử focal/Dice, ghi tham số, cách reduction và mask; phân tích tác động của mẫu khó/nhãn nhiễu.
- [ ] Kiểm soát số bước, seed, ngân sách, tiền xử lý và cùng một bộ đánh giá cho mọi cấu hình.
- [ ] Chọn threshold trên validation; báo metric test sau khi đã chốt phương án.
- [ ] Nếu cần xác suất đáng tin cậy, kiểm tra calibration và thay đổi prevalence khi triển khai.
- [ ] Ghi rõ những gì chưa chắc chắn khi số positive quá nhỏ hoặc dữ liệu có phụ thuộc mạnh.

**Điểm cần ghi nhớ:** Lấy mẫu tác động đến **mẫu nào được đưa vào gradient**; trọng số tác động đến **mức đóng góp của từng mẫu/lớp trong loss**; còn focal và các loss chuyên biệt tác động đến **dạng ưu tiên lỗi**. Cả ba đều có thể giúp mạng nơ-ron chú ý hơn tới lớp hiếm, nhưng giải pháp tốt nhất phải được chọn bằng metric phù hợp, dữ liệu đánh giá đại diện và thí nghiệm có kiểm soát. Khi chuyển từ ảnh sang âm thanh, văn bản, chuỗi thời gian hoặc đồ thị, hãy giữ nguyên nguyên tắc này và điều chỉnh đơn vị lấy mẫu, phép tính loss và giao thức chia tập theo cấu trúc dữ liệu.
