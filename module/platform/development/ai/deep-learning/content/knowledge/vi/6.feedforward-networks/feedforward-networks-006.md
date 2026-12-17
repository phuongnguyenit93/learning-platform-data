# Lựa chọn đầu ra cho phân loại nhị phân, đa lớp và đa nhãn

Trong mạng truyền thẳng (*feedforward network*), các lớp ẩn có thể giống nhau nhưng **lớp đầu ra, biểu diễn nhãn, hàm mất mát và cách chuyển điểm số thành dự đoán** phải phù hợp với bản chất của bài toán. Chọn sai một trong bốn thành phần này có thể khiến mô hình vẫn chạy và loss vẫn giảm nhưng dự đoán sai ý nghĩa nghiệp vụ.

Ví dụ, một ảnh được gán **chó hoặc mèo** là bài toán phân loại loại trừ nhau; một ảnh có thể chứa **chó, mèo và xe đạp cùng lúc** là bài toán đa nhãn. Với một đầu ra “ảnh có chứa chó hay không”, bài toán trở thành phân loại nhị phân. Ba câu hỏi nghe tương tự nhưng cần cách thiết kế khác nhau.

Bài thuộc chương **Mạng truyền thẳng** của mô-đun **AI_DEEP_LEARNING**. Những lựa chọn đầu ra dưới đây xuất hiện trong mạng nơ-ron dùng cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, và quyết định cách huấn luyện, đánh giá, cũng như so sánh kiến trúc và phương pháp tối ưu qua kết quả thực nghiệm.

## 1. Mục tiêu và quyết định đầu tiên

Sau bài này, người học có thể:

1. Phân biệt **nhị phân** (*binary*), **đa lớp loại trừ nhau** (*multiclass/single-label*) và **đa nhãn** (*multilabel*) dựa trên cấu trúc nhãn thực tế.
2. Chọn số neuron cuối, hàm kích hoạt dùng cho xác suất, hàm loss và định dạng target chính xác.
3. Triển khai ba trường hợp bằng PyTorch, kiểm tra kích thước tensor và tránh áp dụng sigmoid/softmax hai lần trong loss.
4. Chuyển logits thành dự đoán phù hợp, chọn ngưỡng và chỉ số đánh giá theo tác vụ và mức mất cân bằng lớp.
5. Nhận biết trường hợp biên như **không có nhãn nào**, **nhiều lớp đồng thời**, dữ liệu thiếu nhãn và lớp “khác/không xác định”.

**Câu hỏi cần trả lời trước khi viết mô hình:** Với **một mẫu**, chính xác bao nhiêu nhãn được xem là đúng?

| Loại bài toán | Số nhãn đúng trên một mẫu | Ví dụ | Đầu ra gợi ý |
| --- | --- | --- | --- |
| **Nhị phân** | Một trong hai trạng thái đối lập | Email spam / không spam; tín hiệu bất thường / bình thường | 1 logit, xác suất bằng sigmoid |
| **Đa lớp loại trừ nhau** | Đúng một trong $K$ lớp | Loại linh kiện A/B/C; chữ số 0–9 | $K$ logits, xác suất bằng softmax |
| **Đa nhãn** | Có thể từ 0 đến $K$ nhãn đồng thời | Ảnh có người, xe và chó; văn bản thuộc nhiều chủ đề | $K$ logits, sigmoid độc lập từng nhãn |

Một nguồn dữ liệu có ba nhãn khác nhau **chưa chắc** là bài toán đa lớp. Nếu một mẫu có thể mang nhiều nhãn cùng lúc thì phải xem xét mô hình đa nhãn, bất kể tên nhãn là gì.

## 2. Logit, xác suất, lớp dự đoán và loss

Giả sử mạng trích xuất vector đặc trưng $h\in\mathbb R^d$ rồi dùng lớp tuyến tính cuối:

$$
z=Wh+b,\qquad W\in\mathbb R^{K\times d},\quad b,z\in\mathbb R^K.
$$

Các phần tử của $z$ là **logits**: điểm số thực chưa ràng buộc trong $[0,1]$ và cũng không bắt buộc cộng lại thành 1. Với phân loại nhị phân kiểu một neuron, lấy $K=1$ để có một logit $z\in\mathbb R$.

Cần phân biệt ba bước:

- **Mô hình sinh logits:** $z$. Đây thường là giá trị đưa trực tiếp vào hàm loss ổn định số học của thư viện.
- **Tính điểm xác suất diễn giải được:** dùng sigmoid hoặc softmax khi cần báo cáo, đặt ngưỡng, hiệu chuẩn hoặc phân tích.
- **Đưa ra quyết định:** so sánh xác suất với ngưỡng hoặc lấy lớp có điểm lớn nhất, có thể thêm trạng thái từ chối/không chắc chắn.

Lựa chọn cách chuyển thành xác suất và quyết định **không** thay thế việc xác định đúng cấu trúc nhãn từ đầu.

### Sigmoid

Hàm sigmoid biến một logit thành số trong $(0,1)$:

$$
\sigma(z)=\frac{1}{1+e^{-z}},\qquad
\sigma(0)=0.5.
$$

Sigmoid tăng đơn điệu: $\sigma(z)\geq0.5$ khi và chỉ khi $z\geq0$. Nó phù hợp để biểu diễn một xác suất sự kiện nhị phân hoặc nhiều xác suất nhãn **độc lập về chuẩn hóa**. “Độc lập về chuẩn hóa” **không có nghĩa** các nhãn trong thực tế độc lập về xác suất: mô hình vẫn có thể học quan hệ giữa các nhãn thông qua đặc trưng chung.

### Softmax

Với $K$ logits và các lớp loại trừ nhau, softmax trả về phân phối:

$$
p_k=\operatorname{softmax}(z)_k
=\frac{e^{z_k}}{\sum_{j=1}^{K}e^{z_j}},
\qquad \sum_{k=1}^{K}p_k=1.
$$

Tăng logit của một lớp có thể làm giảm xác suất **tương đối** của lớp khác do cùng chia mẫu số. Softmax vì thế thể hiện một lựa chọn giữa các khả năng cạnh tranh.

> Xác suất mà mạng xuất ra chưa chắc đã **được hiệu chuẩn** (*calibrated*). Một mô hình báo 0.9 không bảo đảm dự đoán ấy đúng trong 90% trường hợp nếu chưa được đánh giá hiệu chuẩn trên dữ liệu đại diện.

## 3. Phân loại nhị phân: một logit và binary cross-entropy

### Đầu ra và target

Với bài toán phát hiện bất thường, đặt $y\in\{0,1\}$: $1$ = có bất thường, $0$ = bình thường. Mạng xuất **một logit**:

$$
z=f_\theta(x),\qquad p=P(y=1\mid x)\approx\sigma(z).
$$

Loss nhị phân thông thường là:

$$
\operatorname{BCE}(p,y)
=-\left[y\log p+(1-y)\log(1-p)\right].
$$

Trong thực tế nên dùng phiên bản **BCE tính trực tiếp từ logits**: phần mềm kết hợp sigmoid với BCE theo biểu thức ổn định số học hơn khi $|z|$ lớn.

Trong PyTorch, lựa chọn thường dùng là `nn.BCEWithLogitsLoss`:

| Thành phần | Quy ước PyTorch |
| --- | --- |
| Lớp cuối | `nn.Linear(hidden_dim, 1)` |
| Logits | `[batch_size, 1]` hoặc `[batch_size]` |
| Target | Cùng shape với logits, giá trị float 0 hoặc 1 |
| Loss | `nn.BCEWithLogitsLoss()` |
| Suy luận | `torch.sigmoid(logits)`, sau đó so với ngưỡng |

Ví dụ, với logit $z=\ln3\approx1.0986$, $p=0.75$. Nếu nhãn thật $y=1$, BCE $=-\ln0.75\approx0.2877$; nếu $y=0$, BCE $=-\ln0.25\approx1.3863$. Mô hình bị phạt nhiều hơn khi tự tin dự đoán sai.

### Ví dụ PyTorch

```python
import torch
from torch import nn


class BinaryMLP(nn.Module):
    def __init__(self, input_dim: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1),  # một logit, KHÔNG sigmoid ở đây
        )

    def forward(self, x):
        return self.net(x)


model = BinaryMLP(input_dim=10)
x = torch.randn(8, 10)
y = torch.tensor([[0], [1], [0], [1], [1], [0], [0], [1]],
                 dtype=torch.float32)

logits = model(x)                 # shape [8, 1]
loss = nn.BCEWithLogitsLoss()(logits, y)
loss.backward()

with torch.no_grad():
    probabilities = torch.sigmoid(logits)  # shape [8, 1]
    predicted = (probabilities >= 0.5).long()

print(logits.shape, y.shape)     # torch.Size([8, 1]) ở cả hai
print(predicted.shape)           # torch.Size([8, 1])
```

**Lỗi phổ biến:** đặt `nn.Sigmoid()` vào lớp cuối **rồi** truyền kết quả sang `BCEWithLogitsLoss`. Loss này đã xử lý sigmoid bên trong; truyền xác suất thay logit khiến mô hình được tối ưu theo biểu thức sai và làm giới hạn vùng đầu vào của loss. Nếu chủ động đưa xác suất vào `nn.BCELoss` thì phải đảm bảo đó là xác suất hợp lệ, nhưng thường nên ưu tiên `BCEWithLogitsLoss` vì ổn định số học.

### Một logit hay hai logits cho nhị phân?

Nhị phân cũng có thể biểu diễn bằng **hai logits** cho hai lớp rồi dùng softmax và cross-entropy:

$$
p(y=1)=\frac{e^{z_1}}{e^{z_0}+e^{z_1}}
=\sigma(z_1-z_0).
$$

Với đúng hai lớp loại trừ nhau, hai cách có thể biểu diễn cùng xác suất, nhưng khác cách tham số hóa và API loss. Một logit + BCEWithLogitsLoss gọn hơn và thường là mặc định hợp lý; hai logits + CrossEntropyLoss có thể tiện khi toàn bộ hệ thống dùng chung interface phân loại đa lớp. **Không dùng hai logits với BCE độc lập** nếu mong muốn mô hình học đúng một nhãn duy nhất, trừ khi đó là một thiết kế khác được chủ ý và giải thích rõ.

## 4. Phân loại đa lớp: $K$ logits và cross-entropy

### Một nhãn trong $K$ lớp loại trừ nhau

Ví dụ, ảnh linh kiện chỉ được gán **một** trong bốn loại: `A`, `B`, `C`, `D`. Với $K=4$, mạng sinh $z\in\mathbb R^4$ và xác suất softmax $p\in\mathbb R^4$. Nhãn là **chỉ số lớp** $y\in\{0,1,2,3\}$.

Cross-entropy cho nhãn chỉ số là:

$$
L(z,y)=-\log\operatorname{softmax}(z)_y
=-z_y+\log\left(\sum_{j=1}^{K}e^{z_j}\right).
$$

Hàm `nn.CrossEntropyLoss` của PyTorch xử lý phép log-softmax theo cách ổn định số học, nên **nhận raw logits**. Trong trường hợp target là chỉ số lớp, tensor target phải có dtype `torch.long` và shape `[B]` nếu logits shape `[B, K]`.

| Thành phần | Quy ước |
| --- | --- |
| Lớp cuối | `nn.Linear(hidden_dim, K)` |
| Logits | `[B, K]` |
| Target lớp | `[B]` kiểu `torch.long`, mỗi phần tử trong $[0,K-1]$ |
| Loss | `nn.CrossEntropyLoss()` |
| Xác suất | `torch.softmax(logits, dim=1)` |
| Dự đoán lớp | `torch.argmax(logits, dim=1)` |

Ví dụ $z=[2,1,0]$ có softmax xấp xỉ $[0.6652,0.2447,0.0900]$. Nếu nhãn đúng là lớp $0$, cross-entropy $-\ln(0.6652)\approx0.4076$. Tăng logit của lớp đúng so với các lớp còn lại sẽ làm loss giảm.

### Ví dụ PyTorch

```python
import torch
from torch import nn


class MulticlassMLP(nn.Module):
    def __init__(self, input_dim: int, num_classes: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Linear(64, num_classes),  # K logits, KHÔNG softmax
        )

    def forward(self, x):
        return self.net(x)


model = MulticlassMLP(input_dim=10, num_classes=4)
x = torch.randn(8, 10)
y = torch.tensor([0, 2, 1, 3, 0, 1, 2, 1], dtype=torch.long)

logits = model(x)                  # [8, 4]
loss = nn.CrossEntropyLoss()(logits, y)
loss.backward()

with torch.no_grad():
    predicted_class = logits.argmax(dim=1)         # [8]
    probabilities = logits.softmax(dim=1)          # [8, 4]
    row_sums = probabilities.sum(dim=1)             # gần bằng 1

print(logits.shape, y.shape)      # [8, 4] và [8]
print(row_sums)
```

Không thêm `nn.Softmax` ngay trước `CrossEntropyLoss`. Với bộ phân loại dự đoán nhãn chỉ số, cũng **không ép target thành one-hot float** rồi vô tình truyền sai shape hoặc dtype. PyTorch hỗ trợ thêm chế độ cross-entropy với **target xác suất** dạng `[B,K]` và dtype float nếu chủ đích dùng soft labels/label smoothing, nhưng đó là trường hợp khác và cần target có phân phối hợp lệ.

### Lớp “khác”, “không biết”, “không có đối tượng”

Nếu yêu cầu nghiệp vụ có khả năng **không thuộc lớp nào** trong $K$ lớp đã biết, một softmax thuần trên $K$ lớp vẫn bắt buộc tổng xác suất bằng 1 và `argmax` luôn chọn một lớp. Có thể:

- Bổ sung lớp `other`/`background` khi có định nghĩa rõ và dữ liệu gán nhãn đủ đại diện.
- Thêm quy tắc **từ chối/đưa đi rà soát** khi độ tin cậy thấp, nhưng phải đo ngưỡng trên validation và kiểm tra khả năng hiệu chuẩn.
- Dùng hướng tiếp cận phát hiện dữ liệu ngoài phân phối (*out-of-distribution*) khi yêu cầu vượt quá tập lớp huấn luyện.

Không được nhầm “không thuộc lớp nào đã biết” với “không có nhãn do chưa gán”. Hai tình huống cần xử lý dữ liệu khác nhau.

## 5. Phân loại đa nhãn: sigmoid cho từng nhãn

### Nhiều sự kiện có thể đúng cùng lúc

Giả sử ảnh có thể chứa **người**, **xe đạp** và **chó**. Cả ba nhãn có thể xuất hiện đồng thời, hoặc không nhãn nào xuất hiện. Với $K=3$, target là vector đa nóng (*multi-hot*) $y=[y_1,y_2,y_3]$, mỗi $y_k\in\{0,1\}$.

Mạng trả về $K$ logits $z_1,\ldots,z_K$ và xác suất biên cho từng nhãn:

$$
p_k=\sigma(z_k).
$$

**Không áp softmax giữa các nhãn**, vì softmax áp điều kiện tổng bằng 1, trong khi một ảnh có thể chứa nhiều đối tượng. Với $K$ nhãn, loss phổ biến là trung bình BCE theo từng nhãn:

$$
L(z,y)=\frac1K\sum_{k=1}^{K}
\left[-y_k\log\sigma(z_k)
-(1-y_k)\log(1-\sigma(z_k))\right].
$$

Đây là **cách phân rã hàm mục tiêu** thành các BCE theo nhãn; không khẳng định rằng các nhãn độc lập về mặt ngữ nghĩa hay dữ liệu. Các đặc trưng chung của mạng vẫn có thể học sự đồng xuất hiện, nhưng loss trên không mô hình hóa trực tiếp toàn bộ phân phối chung của các tổ hợp nhãn.

| Thành phần | Quy ước |
| --- | --- |
| Lớp cuối | `nn.Linear(hidden_dim, K)` |
| Logits | `[B, K]` |
| Target | `[B, K]` kiểu float, mỗi nhãn 0 hoặc 1 |
| Loss | `nn.BCEWithLogitsLoss()` |
| Xác suất | `torch.sigmoid(logits)` |
| Dự đoán nhãn | So từng cột xác suất với ngưỡng của nhãn đó |

Một ví dụ: $z=[2,-1,0]$ cho xác suất khoảng $[0.8808,0.2689,0.5]$. Với target $[1,0,1]$, BCE theo từng nhãn lần lượt xấp xỉ $[0.1269,0.3133,0.6931]$; giá trị trung bình khoảng $0.3778$. Nhãn thứ nhất và thứ ba cùng đúng, nên không thể coi đây là bài toán “chọn một trong ba”.

### Ví dụ PyTorch

```python
import torch
from torch import nn


class MultilabelMLP(nn.Module):
    def __init__(self, input_dim: int, num_labels: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 32),
            nn.ReLU(),
            nn.Linear(32, num_labels),  # K logits, KHÔNG sigmoid
        )

    def forward(self, x):
        return self.net(x)


model = MultilabelMLP(input_dim=10, num_labels=3)
x = torch.randn(4, 10)
y = torch.tensor([
    [1., 0., 1.],
    [0., 0., 0.],  # không có nhãn nào
    [1., 1., 0.],  # có hai nhãn
    [0., 1., 0.],
], dtype=torch.float32)

logits = model(x)                       # [4, 3]
loss = nn.BCEWithLogitsLoss()(logits, y)
loss.backward()

with torch.no_grad():
    probs = torch.sigmoid(logits)        # [4, 3]
    thresholds = torch.tensor([0.5, 0.4, 0.6])  # ví dụ; cần chọn trên validation
    predictions = probs >= thresholds   # [4, 3] kiểu bool

print(logits.shape, y.shape)            # đều [4, 3]
print(predictions.int())
```

Nếu một mẫu có **không nhãn nào** (vector toàn 0), đây là giá trị hợp lệ khi quá trình gán nhãn đã xác định chắc chắn rằng không có nhãn nào trong danh mục. Nếu nhãn chưa được kiểm tra hoặc chỉ gán một phần, **không** tự động thay các nhãn chưa biết thành 0: làm vậy tạo nhãn âm giả và làm lệch loss.

### Đa nhãn không có nghĩa mọi nhãn độc lập

Một văn bản có thể đồng thời thuộc “thể thao” và “tin địa phương”; một đoạn ghi âm có thể chứa “tiếng nói” và “tiếng nhạc”. Các nhãn có thể tương quan hoặc có ràng buộc phân cấp. BCE đa nhãn là baseline tốt, nhưng nếu hệ thống bắt buộc quan hệ như “có chó” kéo theo “có động vật”, nên xem xét cách nhất quán ontology, xử lý nhãn phân cấp hoặc ràng buộc ở bước hậu xử lý và đánh giá.

## 6. Bảng đối chiếu chọn đúng đầu ra và loss

| Thuộc tính | Nhị phân | Đa lớp loại trừ | Đa nhãn |
| --- | --- | --- | --- |
| Số nhãn đúng/mẫu | Một trong hai trạng thái | Chính xác một trong $K$ lớp | Từ 0 tới $K$ |
| Số logit thường dùng | 1 | $K$ | $K$ |
| Xác suất cho suy luận | Sigmoid | Softmax theo trục lớp | Sigmoid từng nhãn |
| Target PyTorch | Float 0/1, cùng shape logits | Long index `[B]` | Float 0/1 `[B,K]` |
| Hàm loss điển hình | `BCEWithLogitsLoss` | `CrossEntropyLoss` | `BCEWithLogitsLoss` |
| Cách quyết định | So một xác suất với ngưỡng | `argmax` hoặc từ chối | So từng xác suất với từng ngưỡng |
| Có thể dự đoán nhiều lớp cùng lúc? | Không, một quyết định có/không | Không trong thiết kế chuẩn | Có |
| Xác suất có bắt buộc tổng bằng 1? | Hai xác suất đối lập $p$ và $1-p$ cộng 1 | Có, trên $K$ lớp | Không |
| Chỉ số thường dùng | Precision/recall/F1 của lớp dương, PR-AUC, ROC-AUC | Accuracy, macro-F1, ma trận nhầm lẫn | Micro/macro-F1, mAP/PR-AUC từng nhãn, hamming loss |

**Quy tắc nhớ nhanh:** *nhị phân = một sự kiện có/không; đa lớp = chọn một trong nhiều khả năng; đa nhãn = nhiều câu hỏi có/không trên cùng một mẫu.*

## 7. Kích thước tensor và những lỗi im lặng

Một số code vẫn chạy dù học sai vì shape bị thay đổi không chủ đích hoặc vì target được hiểu khác với dữ liệu thật.

### Kiểm tra shape trước khi tính loss

```python
import torch
from torch import nn

B, K = 5, 4

# Binary: logits và y cùng shape, dùng float
binary_logits = torch.randn(B, 1)
binary_y = torch.randint(0, 2, (B, 1)).float()
assert binary_logits.shape == binary_y.shape
binary_loss = nn.BCEWithLogitsLoss()(binary_logits, binary_y)

# Multiclass: logits [B, K], chỉ số lớp [B], dùng long
multiclass_logits = torch.randn(B, K)
multiclass_y = torch.randint(0, K, (B,), dtype=torch.long)
assert multiclass_logits.shape == (B, K)
assert multiclass_y.shape == (B,)
multiclass_loss = nn.CrossEntropyLoss()(multiclass_logits, multiclass_y)

# Multilabel: logits và target đều [B, K], target float
multilabel_logits = torch.randn(B, K)
multilabel_y = torch.randint(0, 2, (B, K)).float()
assert multilabel_logits.shape == multilabel_y.shape
multilabel_loss = nn.BCEWithLogitsLoss()(multilabel_logits, multilabel_y)
```

Chú ý các lỗi:

1. **`squeeze()` không chỉ định trục:** khi batch size bằng 1, `squeeze()` có thể xóa cả chiều batch. Dùng `squeeze(-1)` nếu chỉ định bỏ chiều logit cuối, rồi kiểm tra shape target tương ứng.
2. **`softmax(dim=0)` nhầm trục:** với logits `[B,K]`, chiều lớp là `dim=1` hoặc `dim=-1`; chọn trục batch làm các mẫu cạnh tranh nhau.
3. **Đưa xác suất vào loss nhận logits:** `BCEWithLogitsLoss` và `CrossEntropyLoss` nhận logits, không yêu cầu `sigmoid`/`softmax` trước đó.
4. **Sử dụng `argmax` cho đa nhãn:** phép này loại bỏ nhãn đúng thứ hai, thứ ba và không thể đưa ra trường hợp “không nhãn nào”.
5. **Dùng cross-entropy cho target đa nhãn:** nhãn multi-hot như `[1,0,1]` không biểu diễn “một lớp duy nhất”, nên không phù hợp với cross-entropy nhãn chỉ số.
6. **Dùng BCE độc lập cho $K$ lớp loại trừ khi không chủ ý:** mô hình không được ép phân phối xác suất cộng 1 và có thể dự đoán cả nhiều lớp hoặc không lớp nào. Nếu bài toán yêu cầu đúng một lớp, nên dùng softmax + cross-entropy.
7. **Nhầm nhãn âm với nhãn thiếu:** chưa gán nhãn không đồng nghĩa với nhãn $0$. Nếu có missing labels, cần mask loss ở vị trí chưa biết theo thiết kế phù hợp.

## 8. Cách chuyển logits thành quyết định

### Với nhị phân và đa nhãn: chọn ngưỡng

Ngưỡng $0.5$ là điểm khởi đầu phổ biến, **không phải tối ưu mặc định**. Nếu mô hình ưu tiên giảm bỏ sót sự kiện quan trọng, có thể hạ ngưỡng để tăng recall, thường đi kèm nhiều false positive hơn. Nếu chi phí báo động giả rất cao, có thể tăng ngưỡng để tăng precision; tác động cụ thể phải đo trên dữ liệu validation.

Với đa nhãn, mỗi lớp có thể có ngưỡng $t_k$ khác nhau:

$$
\hat y_k=\mathbf 1[\sigma(z_k)\geq t_k].
$$

Chọn $t_k$ dựa trên metric hoặc chi phí của từng lớp, đủ số mẫu dương/âm ở validation và mục tiêu triển khai. Không tinh chỉnh ngưỡng bằng tập test rồi dùng chính tập test báo cáo hiệu năng cuối cùng.

### Với đa lớp: argmax và từ chối

Với thiết kế $K$ lớp loại trừ, lựa chọn mặc định:

$$
\hat y=\arg\max_k z_k=\arg\max_k\operatorname{softmax}(z)_k.
$$

Đẳng thức đúng vì softmax giữ nguyên thứ tự logits. Để tạo hệ thống có thể từ chối, có thể đặt ngưỡng trên xác suất cực đại hoặc dùng phương pháp phát hiện mẫu ngoài phân phối. Tuy nhiên, **max-softmax cao vẫn có thể sai trên dữ liệu lạ**, nên cần kiểm định riêng khả năng phát hiện trường hợp từ chối.

### Hiệu chuẩn xác suất

Mô hình có thể có accuracy/F1 tốt nhưng xác suất chưa tương ứng tần suất đúng quan sát được. Khi quyết định cần ngưỡng hoặc chi phí, nên đo **calibration** (ví dụ reliability diagram, Brier score, expected calibration error với quy ước bin rõ ràng) và cân nhắc hiệu chuẩn trên tập được tách riêng, chẳng hạn temperature scaling cho phân loại đa lớp. Không hiệu chuẩn bằng tập test cuối.

## 9. Mất cân bằng nhãn và chọn loss có trọng số

Trong thực nghiệm, lớp dương nhị phân, một số lớp đa lớp hoặc một số nhãn đa nhãn có thể xuất hiện rất hiếm. Nếu 99% mẫu đều âm, dự đoán luôn âm có thể đạt accuracy $99\%$ nhưng không phát hiện sự kiện cần tìm.

### Nhị phân và đa nhãn

PyTorch cho phép `BCEWithLogitsLoss(pos_weight=...)` để tăng hệ số của **thành phần dương** trong BCE:

$$
\ell_k=-\left[w_k^{(+)}y_k\log\sigma(z_k)
+(1-y_k)\log(1-\sigma(z_k))\right].
$$

Một heuristic có thể thử là:

$$
w_k^{(+)}=\frac{N_{\mathrm{neg},k}}{N_{\mathrm{pos},k}},
$$

với $N_{\mathrm{pos},k},N_{\mathrm{neg},k}$ **chỉ tính trên tập train** và đủ dữ liệu hợp lệ. Không thể dùng công thức này nếu $N_{\mathrm{pos},k}=0$; cần xử lý lớp thiếu dương riêng. Khi áp trọng số, mô hình có thể thay đổi thang xác suất và điểm cân bằng precision/recall, nên phải đánh giá và chọn ngưỡng lại.

```python
import torch
from torch import nn

# Ba nhãn; đây chỉ là ví dụ pos_weight đã được tính từ TRAIN.
pos_weight = torch.tensor([1.0, 4.0, 8.0], dtype=torch.float32)
criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

logits = torch.tensor([[1.5, -0.2, 0.7], [-0.1, 0.3, -1.2]])
target = torch.tensor([[1., 0., 1.], [0., 1., 0.]])
loss = criterion(logits, target)
```

Với nhị phân một logit, `pos_weight` thường là một tensor có một phần tử. Với đa nhãn, vector có $K$ phần tử sẽ được broadcast theo trục nhãn khi logits có shape `[B,K]`.

### Đa lớp

`nn.CrossEntropyLoss(weight=class_weights)` hỗ trợ trọng số **theo lớp đúng**; vector `class_weights` có $K$ phần tử. Có thể so sánh với sampler cân bằng, focal loss hoặc chiến lược thu thập thêm mẫu, nhưng không mặc định kết hợp nhiều cơ chế mà chưa theo dõi tác động. Khi train đổi phân phối lớp hoặc dùng trọng số mạnh, **xác suất raw của mô hình có thể không phản ánh xác suất thực tế**; cần đánh giá hiệu chuẩn.

## 10. Chỉ số đánh giá theo loại bài toán

**Accuracy không đủ** cho mọi bài toán. Phải xác định trước đơn vị đánh giá và điều kiện nghiệm đúng.

| Bài toán | Chỉ số hữu ích | Lưu ý khi diễn giải |
| --- | --- | --- |
| Nhị phân | Precision, recall, F1, sensitivity, specificity, ROC-AUC, PR-AUC | Báo rõ lớp dương, ngưỡng, tỷ lệ lớp và confusion matrix. PR-AUC hữu ích khi lớp dương hiếm. |
| Đa lớp | Accuracy, macro/micro/weighted F1, recall từng lớp, confusion matrix, log loss | Macro-F1 cho mỗi lớp trọng số gần như ngang nhau, giúp nhận diện lớp hiếm bị bỏ quên. |
| Đa nhãn | Precision/recall/F1 micro và macro, PR-AUC/mAP theo nhãn, Hamming loss, subset accuracy | `subset accuracy` rất nghiêm ngặt: chỉ đúng khi **tất cả** nhãn của mẫu được dự đoán đúng. |

### Vi mô, vĩ mô và trọng số hỗ trợ

- **Micro averaging:** cộng TP/FP/FN trên các lớp/nhãn trước khi tính precision, recall, F1. Nhãn phổ biến thường ảnh hưởng nhiều hơn vì có nhiều trường hợp quan sát.
- **Macro averaging:** tính metric từng lớp/nhãn rồi lấy trung bình không trọng số, làm rõ chất lượng trên lớp hiếm.
- **Weighted averaging:** lấy trung bình theo trọng số support (số mẫu thật của mỗi lớp/nhãn); có thể che khuất lớp hiếm nếu chỉ nhìn một số tổng hợp.

Với phân loại đa lớp một nhãn, micro-F1 bằng accuracy trong trường hợp thông thường khi đánh giá toàn bộ các lớp. Với phân loại đa nhãn, hai metric đó nói chung khác nhau.

Đối với đa nhãn, cần phân biệt **F1 trên tập nhãn**, **mAP (trung bình AP theo nhãn)** và **exact match accuracy**. Một ảnh có target `[1,1,0]` nhưng dự đoán `[1,0,0]` nhận được một nhãn đúng và một nhãn bị bỏ sót: exact match bằng 0 cho mẫu đó dù có dự đoán đúng một phần.

### Đánh giá xác suất và quyết định là hai việc khác nhau

ROC-AUC/PR-AUC đánh giá điểm số trên nhiều ngưỡng; F1/precision/recall theo dự đoán rời rạc phụ thuộc ngưỡng được chọn. Cross-entropy/BCE đo chất lượng dự đoán xác suất theo một hàm mất mát. Nên báo cáo **ít nhất metric quyết định theo mục tiêu và một biểu đồ/metric phù hợp để kiểm tra ngưỡng**, thay vì chỉ nêu accuracy.

## 11. Khi dữ liệu không khớp hoàn toàn ba loại cơ bản

### Một mẫu có nhiều thuộc tính, mỗi thuộc tính có nhiều lựa chọn

Ví dụ phân tích một cuộc gọi: **mức ưu tiên** có 3 cấp loại trừ nhau, **kênh liên hệ** có 4 lựa chọn loại trừ nhau, và **chủ đề** có thể có nhiều nhãn cùng lúc. Đây là bài toán *nhiều đầu ra hỗn hợp* (*multi-task/multi-output*): nên dùng các **head riêng**, mỗi head có logits, target và loss phù hợp, rồi tổng hợp loss theo hệ số được chọn trên validation.

```python
import torch
from torch import nn


class MultiTaskMLP(nn.Module):
    def __init__(self, input_dim):
        super().__init__()
        self.backbone = nn.Sequential(
            nn.Linear(input_dim, 32), nn.ReLU()
        )
        self.priority_head = nn.Linear(32, 3)  # một trong ba mức
        self.topic_head = nn.Linear(32, 5)     # năm nhãn có thể đồng thời

    def forward(self, x):
        h = self.backbone(x)
        return self.priority_head(h), self.topic_head(h)


model = MultiTaskMLP(input_dim=12)
priority_logits, topic_logits = model(torch.randn(6, 12))
priority_y = torch.tensor([0, 1, 2, 0, 1, 2], dtype=torch.long)
topic_y = torch.randint(0, 2, (6, 5)).float()

loss_priority = nn.CrossEntropyLoss()(priority_logits, priority_y)
loss_topic = nn.BCEWithLogitsLoss()(topic_logits, topic_y)
loss = loss_priority + loss_topic  # hệ số 1:1 chỉ để minh họa
loss.backward()
```

Sự kết hợp head là quyết định dựa trên **cấu trúc nhãn**, không nhất thiết dựa trên loại mô hình trích đặc trưng. Cùng một MLP backbone có thể hỗ trợ nhiều loại đầu ra.

### Phân loại theo thứ bậc và nhãn có quan hệ ràng buộc

Ví dụ nhãn “động vật” bao hàm “chó” và “mèo”; hoặc mức độ bệnh là `nhẹ < vừa < nặng`. Nếu nhãn có cấu trúc thứ bậc/ordinal, mô hình softmax hay BCE cơ bản vẫn có thể là baseline nhưng không khai thác trực tiếp quan hệ thứ bậc. Có thể cân nhắc ordinal regression, hierarchical classification hoặc ràng buộc đầu ra; cần ghi rõ nhãn hợp lệ và cách đánh giá nhất quán.

### Dữ liệu thiếu nhãn và nhãn không chắc chắn

Một hàng đa nhãn `[1,0,0]` có nghĩa lớp thứ nhất **có**, hai lớp còn lại **đã xác nhận không có**. Nếu hai lớp còn lại chỉ “chưa được gán”, nên dùng mask để không phạt các vị trí ấy. Không tự thay missing bằng 0 khi không có chứng cứ.

Một cách minh họa là tính BCE không giảm chiều rồi chỉ gộp những vị trí quan sát được:

```python
import torch
from torch.nn import functional as F

logits = torch.tensor([[0.2, -1.0, 0.5],
                       [0.3,  0.1, 1.2]], requires_grad=True)
target = torch.tensor([[1., 0., 0.],
                       [0., 1., 0.]])
known = torch.tensor([[True, False, True],
                      [True,  True, False]])

per_label = F.binary_cross_entropy_with_logits(
    logits, target, reduction="none"
)
mask = known.to(per_label.dtype)
loss = (per_label * mask).sum() / mask.sum().clamp_min(1)
loss.backward()
```

Trong ví dụ, các target ở vị trí `known=False` chỉ là **giá trị đệm** và không đóng góp gradient. Với bài toán thật, cần đảm bảo việc thiếu nhãn không làm dữ liệu lệch có hệ thống; chỉ che loss chưa chắc xử lý hết thiên lệch do cơ chế gán nhãn.

### Phân loại ở cấp pixel, token, bước thời gian hoặc nút đồ thị

Ba loại quyết định vẫn áp dụng nếu đơn vị dự đoán **không phải cả mẫu**:

- **Segmentation đa lớp:** một pixel thuộc đúng một lớp; logits thường `[B,K,H,W]`, target `[B,H,W]` là chỉ số lớp; cross-entropy theo pixel.
- **Segmentation nhị phân hoặc đa nhãn:** một hay nhiều mask cho pixel; logits và target tương thích `[B,K,H,W]`, dùng BCE với logits nếu nhãn cho phép xuất hiện đồng thời.
- **Gán nhãn token:** logits `[B,T,K]`; target `[B,T]` cho mỗi token một lớp, xử lý padding/mask theo API framework.
- **Phân loại nút đồ thị:** logits `[N,K]` cho $N$ nút; chọn CE hoặc BCE tùy nút có một hay nhiều nhãn.
- **Phân loại sự kiện chuỗi thời gian:** mỗi bước có thể có một trong nhiều trạng thái hoặc nhiều sự kiện cùng lúc; quyết định loss dựa trên quan hệ nhãn tại **mỗi bước**.

Với các trường hợp này, kiểm tra **trục lớp**, hình dạng target và quy tắc bỏ qua vị trí không có nhãn. Không ép mọi tác vụ tensor thành shape `[B,K]` nếu dự đoán ở nhiều vị trí.

## 12. Quy trình thực hành cho một dự án mới

1. **Viết định nghĩa một mẫu và một nhãn:** nhãn nào loại trừ nhau, nhãn nào có thể cùng đúng, có trường hợp không nhãn nào và “chưa biết” không?
2. **Kiểm tra nhãn hiện có:** tần suất lớp, đồng xuất hiện, nhãn thiếu, mâu thuẫn ontology và cách gán nhãn.
3. **Chọn thiết kế đầu ra:** một logit/binary; $K$ logits/softmax multiclass; $K$ logits/sigmoid multilabel; hoặc nhiều head nếu cần.
4. **Khóa schema target và loss:** lưu ví dụ shape, dtype, mã lớp, trục lớp; thêm assert trước training.
5. **Đặt baseline và tách tập:** cố định train/validation/test theo đối tượng và thời gian phù hợp; chỉ fit xử lý trên train.
6. **Chọn metric/chi phí trước:** đặc biệt khi có lớp hiếm, nhiều nhãn hoặc mất cân bằng giữa false positive và false negative.
7. **Điều chỉnh ngưỡng/hiệu chuẩn trên validation:** không “luyện” ngưỡng bằng tập test cuối.
8. **Đánh giá theo lát cắt:** báo riêng các lớp/nhãn hiếm, điều kiện dữ liệu, miền khác nhau; lưu ma trận nhầm lẫn và lỗi tiêu biểu.
9. **Ghi nhận cấu hình thí nghiệm:** dataset version, label schema, kiến trúc, loss/reduction, trọng số lớp, seed, ngưỡng, metric và thời điểm đánh giá để so sánh công bằng.

### Ví dụ lựa chọn cho các loại dữ liệu trong AI_DEEP_LEARNING

| Dữ liệu / mục tiêu | Cấu trúc nhãn | Thiết kế |
| --- | --- | --- |
| Ảnh: có khuyết tật hay không | Nhị phân | 1 logit + BCEWithLogitsLoss |
| Ảnh: một trong 10 chữ số | Đa lớp | 10 logits + CrossEntropyLoss |
| Ảnh: chứa người, xe, cây cùng lúc | Đa nhãn | 3 logits + BCEWithLogitsLoss |
| Âm thanh: loại nhạc cụ chính duy nhất | Đa lớp nếu quy tắc chỉ cho một nhạc cụ chính | $K$ logits + CrossEntropyLoss |
| Âm thanh: có tiếng nói, nhạc, giao thông | Đa nhãn | 3 logits + BCEWithLogitsLoss |
| Văn bản: spam / không spam | Nhị phân | 1 logit + BCEWithLogitsLoss |
| Văn bản: nhiều chủ đề trong một bài | Đa nhãn | $K$ logits + BCEWithLogitsLoss |
| Chuỗi thời gian: loại lỗi máy loại trừ nhau | Đa lớp | $K$ logits + CrossEntropyLoss |
| Đồ thị: một nút thuộc nhiều nhóm chức năng | Đa nhãn | $K$ logits + BCEWithLogitsLoss |

Số lượng lớp, lựa chọn nhãn độc quyền hay đồng thời phải lấy từ **định nghĩa tác vụ**, không suy ra chỉ từ hình thức đầu vào (ảnh, văn bản hay đồ thị).

## 13. Bài tập tự luyện

### Bài A — Phân biệt loại bài toán

Cho bốn yêu cầu:

1. Phát hiện một email có lừa đảo hay không.
2. Chọn **một** loại côn trùng trong 12 loài được định nghĩa.
3. Gắn các chủ đề “kinh tế”, “thể thao”, “giáo dục” cho một bài báo; có thể cùng xuất hiện.
4. Mô hình nhận biết âm thanh “có tiếng chó sủa”, “có tiếng xe” trên cùng một đoạn.

Hãy nêu loại phân loại, số logits (nếu chọn thiết kế chuẩn), loss và định dạng target cho từng bài.

### Bài B — Đọc logits

Một mô hình đa lớp xuất logits $z=[2,1,0]$. Hãy tính xấp xỉ softmax, dự đoán bằng argmax và cross-entropy nếu nhãn đúng là $0$. Nếu đây là mô hình **đa nhãn** với cùng ba logits, điều gì thay đổi ở việc tạo xác suất và chọn nhãn?

### Bài C — Phát hiện lỗi cấu hình

Đoạn code sau dự định giải bài toán phân loại đa lớp một nhãn:

```python
model = torch.nn.Sequential(
    torch.nn.Linear(20, 3),
    torch.nn.Softmax(dim=1)
)
criterion = torch.nn.CrossEntropyLoss()
target = torch.tensor([[1., 0., 0.], [0., 1., 0.]])
```

Xác định các điểm cần sửa khi dùng cross-entropy với **target chỉ số lớp**, cho batch hai mẫu.

### Bài D — Chọn ngưỡng

Một hệ thống đa nhãn phát hiện 3 sự kiện có xác suất dự đoán $[0.8,0.45,0.25]$, ngưỡng từng nhãn $[0.7,0.4,0.3]$. Kết quả dự đoán multi-hot là gì? Vì sao chọn một nhãn bằng argmax sẽ không phù hợp?

### Bài E — Dữ liệu chưa được gán đủ

Một ảnh đã xác nhận có “xe”, còn “người” và “cây” **chưa được người gán nhãn kiểm tra**. Có nên mã hóa target là $[1,0,0]$ và áp BCE trên cả ba vị trí không? Hãy đề xuất cấu trúc target và mask thích hợp.

### Đáp án tự đối chiếu

**A.** (1) Nhị phân: 1 logit, BCEWithLogitsLoss, target float 0/1 cùng shape logits. (2) Đa lớp: 12 logits, CrossEntropyLoss, target long là chỉ số từ 0 đến 11. (3) Đa nhãn: 3 logits, BCEWithLogitsLoss, target float dạng vector 3 phần tử multi-hot. (4) Đa nhãn: 2 logits, BCEWithLogitsLoss, target multi-hot hai phần tử, có thể cùng là 1.

**B.** Softmax $[2,1,0]\approx[0.6652,0.2447,0.0900]$; argmax là lớp $0$, cross-entropy $-\ln(0.6652)\approx0.4076$. Nếu là **đa nhãn**, dùng sigmoid cho mỗi logit: khoảng $[0.8808,0.7311,0.5]$; so từng nhãn với ngưỡng của chính nhãn đó, không ép tổng xác suất bằng 1.

**C.** Lớp cuối trả **3 logits thô**, nên bỏ `Softmax(dim=1)` trước loss. Nếu dùng chế độ target index, đổi target thành `torch.tensor([0, 1], dtype=torch.long)` shape `[2]`. Với logits từ model shape `[2,3]`, `CrossEntropyLoss` sẽ áp log-softmax ổn định và lấy loss theo chỉ số lớp đúng.

**D.** So sánh theo từng ngưỡng: $0.8\geq0.7$, $0.45\geq0.4$, $0.25<0.3$, nên dự đoán $[1,1,0]$. Argmax chỉ chọn nhãn thứ nhất và làm mất nhãn thứ hai vốn cũng đạt ngưỡng.

**E.** Không nên coi thiếu nhãn là âm tính. Có thể lưu target đệm $[1,0,0]$ và mask quan sát $[1,0,0]$ (hoặc biểu diễn tường minh trạng thái chưa biết) rồi chỉ tính BCE ở các vị trí có nhãn đáng tin cậy. Đồng thời đánh giá xem các mẫu thiếu nhãn có gây sai lệch phân phối không.

## 14. Ghi nhớ

Ở **phân loại nhị phân**, một logit cùng `BCEWithLogitsLoss` thường là lựa chọn đơn giản và ổn định. Ở **phân loại đa lớp loại trừ**, dùng $K$ logits và `CrossEntropyLoss` để biểu diễn lựa chọn giữa $K$ khả năng. Ở **phân loại đa nhãn**, dùng $K$ logits và `BCEWithLogitsLoss` để đánh giá từng nhãn có thể cùng xuất hiện.

Khi huấn luyện và so sánh mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, luôn kiểm tra **định nghĩa nhãn → kích thước đầu ra → dtype và shape target → loss nhận logits → ngưỡng quyết định → metric đánh giá**. Sự nhất quán của chuỗi này quan trọng hơn việc chọn một activation theo thói quen; nó quyết định mô hình thực sự học đúng tác vụ và kết quả thực nghiệm có thể giải thích được.
