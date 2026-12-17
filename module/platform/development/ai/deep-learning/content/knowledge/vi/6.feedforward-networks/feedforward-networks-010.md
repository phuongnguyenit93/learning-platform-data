# So sánh MLP với mô hình tuyến tính và mô hình cây trên cùng dữ liệu

> **Học phần:** **AI_DEEP_LEARNING** — chương **Mạng truyền thẳng**. Học phần hướng đến việc thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng bằng chứng thực nghiệm. Bài này đặt **mạng nhiều lớp truyền thẳng (multilayer perceptron, MLP)** cạnh **mô hình tuyến tính** và **mô hình cây** trong **cùng một bài toán, cùng dữ liệu, cùng cách chia và cùng metric**, để nhận ra khi nào độ phức tạp của MLP thật sự có ích.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Trình bày giả định mô hình hóa, hình dạng biên quyết định và khả năng biểu diễn của Logistic Regression, cây quyết định và MLP.
2. Giải thích vai trò của **hàm kích hoạt phi tuyến**: vì sao chồng nhiều lớp tuyến tính vẫn chỉ tương đương một phép biến đổi affine.
3. Xây dựng phép so sánh công bằng: **cùng mẫu, cùng nhãn, cùng train/validation/test**, tiền xử lý được fit đúng chỗ và tiêu chí chọn mô hình nhất quán.
4. Thực hiện một thí nghiệm phân loại hai lớp bằng **scikit-learn** (tuyến tính, cây) và **PyTorch** (MLP), có thể chạy lại mà không phải tải dữ liệu bên ngoài.
5. Đọc bảng metric cùng độ phức tạp, sai lệch train–validation, chi phí huấn luyện và độ biến thiên giữa các seed.
6. Phân tích kết quả theo đặc trưng dữ liệu: tuyến tính, tương tác phi tuyến, dữ liệu dạng bảng, ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## 2. Ba họ mô hình học gì từ cùng một bảng đặc trưng?

Giả sử mỗi mẫu là một vector đặc trưng \(x\in\mathbb R^d\), nhãn \(y\in\{0,1\}\). Các mô hình cùng nhận thông tin đầu vào nhưng có **thiên kiến quy nạp** khác nhau: mỗi họ mô hình ưu tiên một lớp quy tắc dự đoán khác nhau.

### 2.1. Mô hình tuyến tính: một mặt phân cách trong không gian đặc trưng

Trong phân loại nhị phân, Logistic Regression tính:

\[
z=w^\top x+b,\qquad
p(y=1\mid x)=\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Với ngưỡng xác suất 0,5, biên quyết định là:

\[
w^\top x+b=0.
\]

Trong hai chiều, đó là **đường thẳng**; trong \(d\) chiều, đó là **siêu phẳng**. Mô hình có \(d+1\) tham số (không tính các chi tiết cài đặt phụ). Khi dữ liệu gần phân tách tuyến tính hoặc kích thước dữ liệu nhỏ, mô hình này thường là **baseline dễ hiểu và hiệu quả**.

**Giới hạn:** nếu hai lớp xen kẽ nhau theo cấu trúc cong, chỉ dùng tuyến tính trên **đặc trưng gốc** có thể không biểu diễn được biên cần thiết. Tuy nhiên, Logistic Regression trên **đặc trưng phi tuyến được thiết kế trước** như \(x_1^2\), \(x_1x_2\) hoặc embedding học từ mô hình khác có thể giải bài toán phi tuyến trong không gian đầu vào gốc. Vì thế, “mô hình tuyến tính” phải được hiểu **theo không gian đặc trưng đang được sử dụng**.

### 2.2. Cây quyết định: chia không gian bằng các điều kiện

Một cây quyết định (decision tree) phân nhánh theo quy tắc dạng:

\[
x_j\le t,
\]

trong đó \(j\) là chỉ số đặc trưng và \(t\) là ngưỡng. Với cây phân chia theo từng trục (axis-aligned tree) thường gặp trong scikit-learn, mỗi lá biểu thị một vùng được tạo từ chuỗi điều kiện. Ở bài toán phân loại, lá dự đoán dựa trên phân bố nhãn các mẫu train rơi vào vùng đó.

Ví dụ một cây có thể học:

~~~text
Có x1 <= 0,5?
├── Có:   Có x2 <= 0,3?  -> dự đoán lớp 0 / lớp 1
└── Không: Có x2 <= 1,1? -> dự đoán lớp 1 / lớp 0
~~~

Cây biểu diễn được **tương tác phi tuyến** mà không cần gradient, nhưng thường tạo ranh giới dạng bậc thang khi nhìn trong mặt phẳng 2D. Cây quá sâu có thể ghi nhớ những trường hợp hiếm hoặc nhiễu train. Các tham số như **max_depth**, **min_samples_leaf** và phương pháp tỉa cây ảnh hưởng trực tiếp đến khả năng tổng quát hóa.

Trong nhóm mô hình cây còn có **Random Forest** và **Gradient Boosted Trees**. Các ensemble này thường mạnh hơn một cây đơn trên dữ liệu dạng bảng; bài thực hành trước hết dùng **một DecisionTreeClassifier** để thấy rõ cơ chế và thêm gợi ý mở rộng đến ensemble.

### 2.3. MLP: học phép biến đổi đặc trưng qua nhiều tầng

MLP có các tầng kết nối đầy đủ (fully connected) và hàm kích hoạt phi tuyến:

\[
h^{(0)}=x,\qquad
h^{(\ell)}=\phi\!\left(W^{(\ell)}h^{(\ell-1)}+b^{(\ell)}\right),
\]

\[
z=W^{(L)}h^{(L-1)}+b^{(L)}.
\]

Với phân loại hai lớp bằng cross-entropy, đầu ra có thể là hai **logit** \((z_0,z_1)\); softmax biến chúng thành phân phối xác suất. MLP học đồng thời cả **biểu diễn trung gian** lẫn bộ phân loại.

Nếu \(\phi\) là hàm đồng nhất và không có phép toán phi tuyến khác, nhiều phép biến đổi affine nối tiếp vẫn gộp được thành một phép affine:

\[
W_2(W_1x+b_1)+b_2
=(W_2W_1)x+(W_2b_1+b_2).
\]

Vì vậy, **khả năng học quan hệ phi tuyến** đến từ hàm kích hoạt như ReLU, GELU, tanh hoặc các thành phần phi tuyến khác, không phải chỉ từ số tầng. Với ReLU, hàm mà MLP biểu diễn có cấu trúc tuyến tính từng phần (piecewise linear) ở cấp logits; đủ nhiều vùng có thể tạo biên quyết định phức tạp.

MLP cần chọn learning rate, batch size, optimizer, kiến trúc tầng ẩn và cách regularize; kết quả còn phụ thuộc khởi tạo và thứ tự minibatch. Việc mô hình linh hoạt hơn **không bảo đảm** metric cao hơn khi ít dữ liệu hoặc cấu trúc dữ liệu vốn đã gần tuyến tính.

### 2.4. Bảng so sánh giả định và ưu/nhược điểm

| Tiêu chí | Logistic Regression | Decision Tree | MLP |
| --- | --- | --- | --- |
| Quy tắc biểu diễn | Biên tuyến tính trên đặc trưng đầu vào | Các điều kiện chia theo trục | Biến đổi đặc trưng qua tầng phi tuyến |
| Học tương tác đặc trưng | Cần đặc trưng tương tác được cung cấp trước | Có, qua các nhánh | Có, qua các tầng ẩn |
| Tối ưu | Thường bằng bộ tối ưu cho hàm mục tiêu lồi có regularization | Chọn phép tách theo tiêu chí cục bộ, không tối ưu bằng backprop thông thường | Backprop và tối ưu hóa không lồi |
| Chuẩn hóa đầu vào | Thường có ích cho tối ưu và regularization | Thường không cần với phép chia theo ngưỡng | Thường rất quan trọng cho ổn định tối ưu |
| Khả năng diễn giải | Hệ số tương đối dễ phân tích (lưu ý tương quan đặc trưng) | Các nhánh/đường đi có thể kiểm tra | Khó giải thích trực tiếp hơn |
| Nguy cơ | Underfitting khi biên quá đơn giản | Overfitting khi cây sâu | Overfitting, nhạy cấu hình/seed |
| Chi phí | Thường thấp với số đặc trưng vừa phải | Phụ thuộc số nút, độ sâu và dữ liệu | Phụ thuộc kích thước mạng và số bước huấn luyện |
| Tình huống nên thử | Baseline đầu tiên, đặc trưng đã tốt | Dữ liệu dạng bảng, quy tắc ngưỡng, tương tác | Quan hệ phi tuyến, đặc trưng cần học, biểu diễn sâu |

“Đơn giản hơn” không đồng nghĩa “luôn yếu hơn”; một baseline mạnh còn giúp phát hiện lỗi pipeline hoặc việc MLP chưa được huấn luyện tốt.

## 3. Tại sao cần thử trên cùng dữ liệu?

Giả sử một báo cáo viết “MLP đạt F1 cao hơn cây 5 điểm”. Nếu MLP học trên 10.000 mẫu nhưng cây chỉ học trên 5.000 mẫu, hoặc MLP đã thấy các đặc trưng được chuẩn hóa bằng toàn bộ train+test, thì chênh lệch có thể do **giao thức** thay vì **kiến trúc**.

Muốn so sánh tác động của họ mô hình, cần kiểm soát các yếu tố:

1. **Cùng nhiệm vụ, cùng nhãn và cùng tập mẫu:** tập train, validation, test của từng mô hình phải dùng cùng ID mẫu và cùng nhãn.
2. **Cùng giao thức đánh giá:** cách tính accuracy, macro-F1, ngưỡng dự đoán và cách xử lý lớp hiếm phải nhất quán.
3. **Tiền xử lý hợp lệ theo mô hình:** có thể chuẩn hóa Logistic Regression/MLP mà không chuẩn hóa cây, nhưng bộ chuẩn hóa phải fit **chỉ trên train**. Đây là khác biệt kỹ thuật phù hợp với từng họ mô hình, cần công bố rõ.
4. **Chọn siêu tham số từ validation:** cả độ sâu cây, mức regularization tuyến tính, kiến trúc MLP và số epoch đều không được chọn theo test.
5. **Ngân sách thử nghiệm công bằng:** nếu một mô hình được tuning 100 cấu hình còn mô hình khác chỉ chạy mặc định, kết luận về khả năng của **họ mô hình** sẽ yếu. Khi điều kiện không thể ngang nhau, ghi rõ ngân sách mỗi mô hình.
6. **Đo biến thiên và chi phí:** chạy nhiều seed khi thích hợp; ghi thời gian fit, tốc độ suy luận, bộ nhớ và kích thước mô hình.

Quy trình tiêu chuẩn:

~~~mermaid
flowchart TD
    D["Dữ liệu gốc, nhãn và ID"] --> S["Chia train / validation / test cố định"]
    S --> TR["Train"]
    S --> VA["Validation"]
    S --> TE["Test giữ độc lập"]
    TR --> P["Fit scaler chỉ trên train"]
    P --> LM["Logistic Regression trên dữ liệu chuẩn hóa"]
    P --> MM["MLP trên dữ liệu chuẩn hóa"]
    TR --> TM["Decision Tree trên dữ liệu gốc"]
    LM --> V["Đo validation với metric chung"]
    MM --> V
    TM --> V
    VA --> V
    V --> C["Chọn cấu hình từng mô hình"]
    C --> F["Chốt giao thức và mô hình"]
    F --> E["Đánh giá test một lần"]
    TE --> E
    E --> R["Báo cáo metric, biến thiên và chi phí"]
~~~

**Train** để fit tham số; **validation** để chọn cấu hình và checkpoint; **test** để đánh giá cuối sau khi quyết định đã hoàn tất. Nếu test được dùng thử nhiều vòng rồi chọn cấu hình, test đã bị “học” gián tiếp; cần tập đánh giá độc lập mới khi muốn đưa ra kết luận khách quan.

## 4. Chọn tập dữ liệu minh họa: hai hình trăng khuyết

Để nhìn rõ khác biệt giữa biên tuyến tính và phi tuyến mà không tải dữ liệu bên ngoài, dùng bộ dữ liệu tổng hợp **two moons**: hai dải điểm cong lồng nhau với nhãn 0/1.

### 4.1. Đặc điểm thực nghiệm

- **Đầu vào:** 2 đặc trưng thực \((x_1,x_2)\); nhãn nhị phân.
- **Nguồn:** hàm tạo dữ liệu tổng hợp **make_moons** của scikit-learn với tham số cố định.
- **Tổng số mẫu:** 2.000; chia **1.200 train, 400 validation, 400 test**.
- **Nhiễu:** độ mạnh nhiễu Gaussian **noise=0.25** trong bộ sinh dữ liệu.
- **Mục đích:** kiểm tra khả năng học đường phân chia cong; **không đại diện cho mọi dữ liệu trong thực tế**.

Đây là ví dụ **chủ động chọn cấu trúc phi tuyến**, nên kết quả không được dùng để kết luận “MLP luôn tốt hơn mô hình tuyến tính/cây” ở các nhiệm vụ khác. Có thể thử bổ sung một dataset tuyến tính, nhiễu rất nhỏ hoặc dữ liệu bảng thật để kiểm tra tính khái quát.

### 4.2. Chia dữ liệu theo tỷ lệ 60/20/20

Ta tách test 20% trước, rồi tách validation 25% trên 80% còn lại. Vì \(0,8\times0,25=0,2\), tập cuối là 60% train, 20% validation, 20% test. Dùng **stratify** để giữ tỷ lệ nhãn gần nhau giữa các tập.

~~~python
from sklearn.datasets import make_moons
from sklearn.model_selection import train_test_split

X, y = make_moons(
    n_samples=2000, noise=0.25, random_state=2026
)

X_dev, X_test, y_dev, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)
X_train, X_val, y_train, y_val = train_test_split(
    X_dev, y_dev, test_size=0.25, random_state=43, stratify=y_dev
)

assert X_train.shape == (1200, 2)
assert X_val.shape == (400, 2)
assert X_test.shape == (400, 2)
~~~

Với dữ liệu thực có nhiều mẫu từ cùng bệnh nhân/người nói/thiết bị hoặc cùng chuỗi thời gian, chia ngẫu nhiên như trên có thể gây **rò rỉ giữa các mẫu liên quan**. Khi đó phải chia theo nhóm hoặc theo thời gian trước, dùng các phương pháp như GroupShuffleSplit hoặc time-based split đúng nhiệm vụ. Bộ two moons ở đây không có cấu trúc nhóm/thời gian như vậy.

## 5. Thí nghiệm có thể chạy lại: Logistic Regression, cây và MLP

Ví dụ dưới đây sử dụng **Python, NumPy, scikit-learn và PyTorch**. Có thể lưu làm một script hoặc chuyển các hàm vào notebook rồi chạy tất cả ô theo thứ tự. Mục tiêu là minh họa **đối chiếu cùng tập dữ liệu và chọn cấu hình bằng validation**; giá trị metric cuối cùng chỉ biết sau khi chạy trong môi trường cụ thể.

### 5.1. Sinh dữ liệu và hai cách tiền xử lý

**Logistic Regression** và **MLP** sẽ dùng đặc trưng đã qua StandardScaler; **Decision Tree** dùng tọa độ gốc. Bất kể đường đi nào, chỉ số mẫu và nhãn đều giống nhau giữa mô hình.

~~~python
import copy
import random
import time

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.datasets import make_moons
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

SEED = 7
random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

# Dataset được sinh và chia độc lập với seed huấn luyện.
X, y = make_moons(n_samples=2000, noise=0.25, random_state=2026)
X_dev, X_test, y_dev, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)
X_train, X_val, y_train, y_val = train_test_split(
    X_dev, y_dev, test_size=0.25, random_state=43, stratify=y_dev
)

scaler = StandardScaler().fit(X_train)  # Chỉ fit trên train.
Xtr_s = scaler.transform(X_train)
Xva_s = scaler.transform(X_val)
Xte_s = scaler.transform(X_test)

assert Xtr_s.shape == (1200, 2)
assert Xva_s.shape == (400, 2)
assert Xte_s.shape == (400, 2)


def macro_f1(y_true, y_pred):
    return f1_score(y_true, y_pred, average="macro", zero_division=0)
~~~

Không được **fit_transform** từng split bằng một StandardScaler khác nhau: validation/test phải sử dụng đúng các tham số mean/std đã fit từ train. Khi benchmark dữ liệu dạng bảng, có thể dùng **Pipeline** của scikit-learn để gắn scaler và Logistic Regression thành một estimator; mục đích ở đây là làm rõ đường xử lý của từng mô hình.

### 5.2. Chọn regularization của Logistic Regression

Tham số **C** trong LogisticRegression điều khiển cường độ regularization theo hướng nghịch đảo: **C nhỏ hơn thường tương ứng regularization mạnh hơn**, với các thiết lập solver/penalty tương ứng. Chọn giá trị bằng macro-F1 trên validation:

~~~python
linear_candidates = []
for C in (0.1, 1.0, 10.0):
    model = LogisticRegression(
        C=C, max_iter=1000, random_state=SEED
    )
    model.fit(Xtr_s, y_train)
    score = macro_f1(y_val, model.predict(Xva_s))
    linear_candidates.append((score, C, model))

best_linear_f1, best_C, linear_model = max(
    linear_candidates, key=lambda item: item[0]
)
print("Linear:", {"C": best_C, "val_macro_f1": best_linear_f1})
~~~

Với mô hình tuyến tính, tăng **C** không tạo thêm biên phi tuyến; nó chỉ thay đổi nghiệm tối ưu trong lớp mô hình tuyến tính hiện có. Nếu kết quả thấp do cấu trúc two moons, điều này có thể phản ánh **giới hạn về dạng hàm**, thay vì chưa tuning đủ C.

### 5.3. Chọn độ sâu Decision Tree

Giữ một giá trị **min_samples_leaf=5** để tránh những lá chỉ có một mẫu; thử các mức độ sâu:

~~~python
tree_candidates = []
for depth in (2, 4, 6, None):
    model = DecisionTreeClassifier(
        max_depth=depth,
        min_samples_leaf=5,
        random_state=SEED,
    )
    model.fit(X_train, y_train)
    score = macro_f1(y_val, model.predict(X_val))
    tree_candidates.append((score, depth, model))

best_tree_f1, best_depth, tree_model = max(
    tree_candidates, key=lambda item: item[0]
)
print("Tree:", {
    "max_depth": best_depth,
    "val_macro_f1": best_tree_f1
})
~~~

Giá trị **None** cho phép cây phát triển sâu theo các điều kiện dừng khác. Nếu train score cao nhưng validation kém, đó có thể là dấu hiệu **overfitting**; nên xem max_depth, số lá và min_samples_leaf. Dữ liệu với hai đường cong có thể được mô tả bằng nhiều phép chia theo trục, nhưng cần xem một cây có quá phức tạp để tổng quát hóa tốt hay không.

### 5.4. Huấn luyện MLP và giữ checkpoint tốt nhất

Dùng MLP hai tầng ẩn với ReLU, 2 logit đầu ra. Chọn **hidden width** trên validation; với mỗi cấu hình, chọn epoch đạt validation macro-F1 tốt nhất bằng early stopping. Huấn luyện trên **CPU** giúp ví dụ ít phụ thuộc phần cứng.

~~~python
def train_mlp(hidden, seed=SEED, epochs=80, patience=12):
    torch.manual_seed(seed)

    net = nn.Sequential(
        nn.Linear(2, hidden),
        nn.ReLU(),
        nn.Linear(hidden, hidden),
        nn.ReLU(),
        nn.Linear(hidden, 2),
    )
    optimizer = torch.optim.AdamW(
        net.parameters(), lr=0.005, weight_decay=1e-3
    )
    loss_fn = nn.CrossEntropyLoss()  # Nhận logits, không cần softmax trước.

    train_set = TensorDataset(
        torch.tensor(Xtr_s, dtype=torch.float32),
        torch.tensor(y_train, dtype=torch.long),
    )
    train_loader = DataLoader(
        train_set,
        batch_size=64,
        shuffle=True,
        num_workers=0,
        generator=torch.Generator().manual_seed(seed),
    )
    x_val = torch.tensor(Xva_s, dtype=torch.float32)

    best_f1 = -1.0
    best_epoch = 0
    best_weights = None
    epochs_without_improvement = 0

    for epoch in range(1, epochs + 1):
        net.train()
        for batch_x, batch_y in train_loader:
            optimizer.zero_grad(set_to_none=True)
            logits = net(batch_x)
            loss = loss_fn(logits, batch_y)
            loss.backward()
            optimizer.step()

        net.eval()
        with torch.no_grad():
            val_pred = net(x_val).argmax(dim=1).numpy()
        val_f1 = macro_f1(y_val, val_pred)

        if val_f1 > best_f1:
            best_f1 = val_f1
            best_epoch = epoch
            best_weights = copy.deepcopy(net.state_dict())
            epochs_without_improvement = 0
        else:
            epochs_without_improvement += 1

        if epochs_without_improvement >= patience:
            break

    assert best_weights is not None
    net.load_state_dict(best_weights)
    net.eval()
    return net, best_f1, best_epoch


mlp_candidates = []
for hidden in (16, 32, 64):
    net, val_f1, epoch = train_mlp(hidden, seed=SEED)
    mlp_candidates.append((val_f1, hidden, epoch, net))

best_mlp_f1, best_hidden, best_epoch, mlp_model = max(
    mlp_candidates, key=lambda item: item[0]
)
print("MLP:", {
    "hidden": best_hidden,
    "best_epoch": best_epoch,
    "val_macro_f1": best_mlp_f1,
})
~~~

Điểm đáng chú ý:

- PyTorch **nn.CrossEntropyLoss** nhận **logits** và nhãn nguyên từ 0 đến \(C-1\). Không thêm softmax ở đầu mô hình trước loss.
- **net.train()** được gọi trước cập nhật và **net.eval() + torch.no_grad()** trước validation. Với mạng có Dropout/BatchNorm, hai mode càng quan trọng.
- **deepcopy(state_dict())** giữ riêng trọng số tại epoch validation tốt nhất. Nếu chỉ gán tham chiếu, các cập nhật sau có thể làm mất checkpoint mong muốn.
- Mỗi hidden width bắt đầu lại từ cùng seed để giảm một nguồn khác biệt ngẫu nhiên; không bảo đảm MLP có hiệu quả tối ưu, vì còn rất nhiều siêu tham số chưa thử.
- Script không cần xem test trong quá trình chọn C, depth, hidden width hay epoch.

### 5.5. Đánh giá test sau khi chốt tất cả mô hình

Chỉ sau khi **đã chọn xong** cấu hình bằng validation, đánh giá các mô hình trên tập test giống nhau:

~~~python
def predict_mlp(net, features):
    net.eval()
    with torch.no_grad():
        tensor = torch.tensor(features, dtype=torch.float32)
        return net(tensor).argmax(dim=1).numpy()


test_predictions = {
    "Logistic Regression": linear_model.predict(Xte_s),
    "Decision Tree": tree_model.predict(X_test),
    "MLP": predict_mlp(mlp_model, Xte_s),
}

for name, pred in test_predictions.items():
    print(name)
    print("  Accuracy:", round(accuracy_score(y_test, pred), 4))
    print("  Macro-F1:", round(macro_f1(y_test, pred), 4))
    print("  Confusion matrix:\n", confusion_matrix(y_test, pred))
~~~

Mỗi mô hình dự đoán **cùng 400 nhãn test**. Accuracy và macro-F1 đều được tính từ **cùng hàm**. Đoạn code có thể chạy trong một phiên sạch với các thư viện đã cài, không phụ thuộc kết quả từ notebook cũ. Để trở thành báo cáo đầy đủ, cần lưu thêm phiên bản scikit-learn, PyTorch, NumPy, mã, seed, cấu hình được chọn, thời gian huấn luyện và metric từng run.

**Giới hạn của ví dụ:** chỉ có một split và một seed huấn luyện; phạm vi tìm siêu tham số khác nhau giữa các họ mô hình và chưa được cân bằng theo ngân sách tuning. Đây là minh họa phương pháp, **không phải một benchmark kết luận họ mô hình nào tốt nhất**. Trên dữ liệu thực, cần bổ sung tập cấu hình cạnh tranh và số lần lặp phù hợp.

## 6. Đọc kết quả như một nhà thực nghiệm

### 6.1. Bảng số liệu giả định để luyện diễn giải

Bảng dưới đây **hoàn toàn giả định**, chỉ minh họa cách phân tích kết quả; **không phải output đã được đo từ code** ở mục 5.

| Mô hình (cấu hình giả định) | Train macro-F1 ↑ (%) | Validation macro-F1 ↑ (%) | Test macro-F1 ↑ (%) | Thời gian fit ↓ |
| --- | ---: | ---: | ---: | ---: |
| Logistic Regression | 82,0 | 81,5 | 81,0 | 0,02 giây |
| Decision Tree, sâu tối đa 6 | 96,0 | 87,0 | 85,5 | 0,03 giây |
| MLP, 2 tầng ẩn 32 chiều | 93,0 | **89,5** | **88,0** | 3,5 giây |

**Diễn giải đúng mức:**

1. Trên **một thí nghiệm giả định** này, MLP có test macro-F1 cao hơn Logistic Regression \(88,0-81,0=7,0\) **điểm phần trăm** và cao hơn cây \(88,0-85,5=2,5\) điểm phần trăm.
2. Cây có train macro-F1 96,0% nhưng validation chỉ 87,0%: khoảng chênh **9,0 điểm phần trăm** gợi ý mô hình có thể đang khớp dữ liệu train quá mức. Cần xác minh trên split/seed khác và xem cấu hình cây.
3. MLP có kết quả cao hơn trong bảng nhưng cần thời gian fit lâu hơn rất nhiều. Khi triển khai, còn phải đo **latency suy luận**, bộ nhớ, độ phức tạp lưu trữ và khả năng bảo trì.
4. Chênh lệch test 2,5 điểm không tự chứng minh ý nghĩa thống kê. Chỉ một split/seed chưa cung cấp độ biến thiên và khoảng bất định cần thiết.
5. Không thể dùng kết quả two moons để khẳng định MLP tốt nhất cho mọi dữ liệu bảng, mọi kích thước tập hay mọi nhiệm vụ đa phương thức.

Nếu số liệu thực tế khác bảng giả định, phải diễn giải **số đo thực tế**, không cố tạo ra thứ tự MLP > cây > tuyến tính. Một kết quả cây tốt hơn MLP cũng có giá trị, nếu giao thức đo đáng tin.

### 6.2. Phân biệt overfitting, underfitting và độ ổn định

| Dấu hiệu | Cách hiểu thận trọng | Kiểm tra tiếp |
| --- | --- | --- |
| Train và validation đều thấp | Mô hình có thể thiếu khả năng biểu diễn hoặc chưa tối ưu đủ | Dùng baseline phi tuyến, kiểm tra đặc trưng/loss/learning rate |
| Train cao, validation thấp | Có thể overfit hoặc train/validation phân phối khác | Regularization, giới hạn độ sâu, thêm dữ liệu, kiểm tra split |
| Các seed cho kết quả chênh nhau mạnh | Huấn luyện không ổn định hoặc dữ liệu nhỏ | Nhiều seed, phân bố metric, kiểm tra initialization và optimizer |
| Validation tốt, test kém | Có thể đã overfit validation hoặc có distribution shift | Rà soát chọn mô hình, tính độc lập của split, nhóm dữ liệu |
| Metric bằng nhau, chi phí rất khác | Có thể chọn mô hình gọn hơn theo ràng buộc ứng dụng | Benchmark latency, memory, throughput trên thiết bị đích |

**Macro-F1** là trung bình F1 của từng lớp. Nếu dữ liệu mất cân bằng hoặc chi phí bỏ sót lớp dương cao, cần xem thêm precision, recall, confusion matrix, balanced accuracy, AUPRC hoặc metric theo nhóm. Không thay đổi metric chính sau khi xem test để chọn con số đẹp nhất.

### 6.3. Nhiều seed và nhiều split: kết luận phải có độ bất định

Trên cùng split, có thể chạy MLP với \(R\) seed khởi tạo và minibatch; cây thường có thể thay đổi do quy tắc tie-breaking hoặc random state; Logistic Regression thường ổn định hơn trong cấu hình đơn giản nhưng cũng cần ghi solver, regularization và hội tụ.

Với kết quả \(m_r\) theo từng run:

\[
\bar m=\frac{1}{R}\sum_{r=1}^R m_r,\qquad
s=\sqrt{\frac{1}{R-1}\sum_{r=1}^{R}(m_r-\bar m)^2}.
\]

\(s\) là **độ lệch chuẩn mẫu**, cần \(R\ge 2\). **Mean ± SD không phải khoảng tin cậy 95%**. Khi các mô hình cùng được đánh giá trên một test set, dự đoán của chúng là **dữ liệu ghép cặp**; nếu muốn kiểm tra chênh lệch, dùng phương pháp thống kê phù hợp với metric và cấu trúc ghép cặp (ví dụ bootstrap theo mẫu/nhóm trong các điều kiện hợp lệ), không coi mọi quan sát là độc lập tùy tiện.

Nếu muốn so độ ổn định trước thay đổi train/test, cần dùng nhiều split có kiểm soát hoặc cross-validation; với một tập test cuối độc lập, quy trình chọn siêu tham số nên nằm bên trong train/validation hoặc inner CV (nested evaluation khi phù hợp). Trên dữ liệu có nhóm hoặc thời gian, phải bảo toàn quy tắc nhóm/thời gian trong mọi lượt chia.

## 7. Chỉ “cùng dữ liệu” vẫn chưa đủ: so sánh cần đo chi phí

Một kết luận có ích cho dự án phải trả lời **tăng hiệu năng đổi lấy điều gì**:

| Đại lượng | Cách đo và lưu ý |
| --- | --- |
| Thời gian huấn luyện | Tính từ fit tới kết thúc, nêu CPU/GPU, số luồng, batch size, số epoch; tách thời gian tuning nếu có |
| Thời gian dự đoán | Cùng thiết bị, cùng số mẫu, warm-up phù hợp, báo latency hoặc throughput; xem batch 1 và batch lớn khi cần |
| Kích thước mô hình | Số hệ số/số nút/số tham số; dung lượng lưu trữ sau serialization |
| Bộ nhớ | Bộ nhớ đỉnh khi train và khi suy luận, không nhầm kích thước checkpoint với RAM/VRAM |
| Công sức tuning | Số cấu hình, seed, ngân sách tính toán; ghi rõ tiêu chí dừng |
| Độ tin cậy | Độ biến thiên metric, hiệu quả theo lớp/nhóm, hiệu chuẩn xác suất nếu quyết định dựa vào ngưỡng |

Ở MLP, số tham số của mạng ví dụ với 2 đầu vào, hai tầng ẩn kích thước \(h\), hai logit là:

\[
(2h+h)+(h^2+h)+(2h+2)=h^2+6h+2.
\]

Với \(h=32\), đó là \(1024+192+2=\mathbf{1.218}\) tham số. Logistic Regression nhị phân trên 2 đặc trưng có 2 hệ số và một bias ở cách biểu diễn một logit; cây có số nút phụ thuộc dữ liệu và mức độ tách. Tuy số tham số MLP ở ví dụ nhỏ vẫn thấp, thời gian tối ưu qua nhiều epoch có thể cao hơn fit Logistic Regression trên cùng dữ liệu.

**Đừng đánh đồng số tham số với tốc độ:** phần cứng, thư viện, kích thước batch, việc vector hóa, loại phép toán và chi phí truy cập bộ nhớ đều ảnh hưởng thời gian. Nếu chi phí là mục tiêu, hãy đo trực tiếp trên điều kiện triển khai.

## 8. Khi đổi loại dữ liệu, kỳ vọng kết quả cũng đổi

MLP, tuyến tính và mô hình cây đều có thể nhận vector đặc trưng, nhưng **biểu diễn trước khi đưa vào mô hình** quyết định phần lớn khả năng học.

| Miền dữ liệu | Đầu vào cho ba baseline | Khác biệt cần cân nhắc |
| --- | --- | --- |
| Ảnh | Flatten pixel hoặc embedding đã trích xuất | Flatten mất thiên kiến không gian; CNN/ViT thường phù hợp hơn, cây trên ảnh thô dễ kém |
| Âm thanh | MFCC/statistics hoặc embedding từ encoder âm thanh | Chuỗi thời gian và phổ bị mất khi chỉ lấy trung bình; mô hình tuần tự/convolution có thể học cấu trúc tốt hơn |
| Văn bản | TF-IDF, bag-of-words hoặc embedding câu | Logistic Regression trên TF-IDF có thể là baseline mạnh; MLP không tự tạo ngữ nghĩa nếu đầu vào không chứa thông tin cần thiết |
| Chuỗi thời gian | Các lag, thống kê cửa sổ, embedding | Phải chia theo thời gian, tránh dữ liệu tương lai; MLP đầu vào cố định không tự hiểu mọi quan hệ dài hạn |
| Đồ thị | Đặc trưng nút/đồ thị hoặc graph embedding | Các mô hình trên vector sẵn có không trực tiếp khai thác cạnh như GNN; chú ý transductive/inductive split |

Ví dụ, nếu mô hình tuyến tính được dùng với embedding từ một encoder mạnh đã huấn luyện sẵn, còn MLP học từ pixel hoặc token thô, hai phương pháp thực chất **không nhận cùng thông tin/chi phí biểu diễn**. Khi so kiến trúc, cần ghi rõ feature extractor, pretraining và cách tạo đặc trưng. “Cùng dataset” không đồng nghĩa “so sánh công bằng” nếu một nhánh có nguồn tri thức bổ sung mà nhánh còn lại không có.

Trên dữ liệu bảng dạng hỗn hợp (số, danh mục, giá trị thiếu), mô hình cây tổ hợp như Gradient Boosted Trees có thể là đối thủ rất mạnh. Nên mở rộng benchmark khi mục tiêu là lựa chọn mô hình tốt nhất để triển khai, thay vì chỉ giải thích cơ chế của một cây đơn.

## 9. Những sai lầm phổ biến khi so sánh

| Sai lầm | Vì sao làm kết luận yếu đi | Cách khắc phục |
| --- | --- | --- |
| Fit scaler trên toàn bộ dữ liệu rồi mới chia train/test | Thống kê test rò rỉ vào pipeline train | Chia trước; fit scaler chỉ trên train |
| MLP được tuning 50 lần, cây dùng mặc định | Phân bổ công sức không cân bằng | Ghi ngân sách và dùng các cấu hình cạnh tranh |
| Chọn epoch theo test F1 | Đã tối ưu gián tiếp trên test | Chọn epoch/siêu tham số bằng validation |
| Báo train accuracy như kết quả cuối | Không đo khả năng tổng quát hóa | Báo validation/test và độ biến thiên |
| Coi mô hình tuyến tính là không học được phi tuyến trong mọi trường hợp | Bỏ qua biến đổi đặc trưng | Nêu rõ không gian đặc trưng, thử polynomial/RBF features khi cần |
| Kết luận MLP “thắng tuyệt đối” từ two moons | Dữ liệu chủ động có biên cong | Thử các phân phối dữ liệu khác và đối thủ mạnh |
| So các metric tính bằng quy ước khác nhau | Điểm số không cùng ý nghĩa | Cố định cách tính, ngưỡng, định nghĩa averaging |
| Không ghi môi trường/seed | Khó lặp lại số đo | Lưu dataset split, phiên bản thư viện, phần cứng và seed |
| Bỏ qua độ trễ và tài nguyên | Metric tốt hơn có thể không triển khai được | Báo hiệu năng và chi phí trên thiết bị đích |

## 10. Bài thực hành tự đánh giá

Hãy dựa vào bộ dữ liệu, ba mô hình, quy trình chọn cấu hình và bảng **giả định** ở các mục trên. Thử tính bằng tay trước khi đối chiếu đáp án.

### 10.1. Đề bài

1. Một tập gồm 2.000 mẫu được chia 20% test, sau đó 25% số mẫu còn lại làm validation. Ba split có bao nhiêu mẫu và tỷ lệ tương ứng bao nhiêu?
2. Vì sao Logistic Regression trên \((x_1,x_2)\) khó học hai dải trăng khuyết, nhưng cây và MLP có thể? Viết một lý do cho mỗi mô hình.
3. Giả sử MLP không có bất kỳ hàm kích hoạt phi tuyến nào. Viết lại tích hợp hai tầng affine và giải thích vì sao số tầng không giải quyết được bài toán XOR tổng quát.
4. Một sinh viên chuẩn hóa **X_train**, **X_val** và **X_test** bằng ba lời gọi fit_transform độc lập. Phép so sánh có vấn đề gì?
5. Trong bảng số liệu giả định, MLP hơn cây bao nhiêu **điểm phần trăm** trên test macro-F1? Có thể khẳng định chênh lệch là có ý nghĩa thống kê không?
6. Cây đạt train macro-F1 96,0% và validation 87,0%, trong khi tuyến tính đạt 82,0% và 81,5%. Điều này gợi ý gì về độ phù hợp và tổng quát hóa?
7. Nếu một bộ dữ liệu có nhiều bản ghi theo từng bệnh nhân, có nên chia train/test ngẫu nhiên theo hàng? Nếu là chuỗi thời gian thì sao?
8. Tại sao một Logistic Regression trên embedding được huấn luyện trước có thể tốt hơn MLP trên pixel thô nhưng chưa đủ để kết luận “mô hình tuyến tính biểu diễn mạnh hơn MLP”?
9. Với MLP có hai đầu vào, hai tầng ẩn mỗi tầng \(h=32\) nơ-ron và hai logit đầu ra, tính số tham số có bias.
10. Muốn thay Decision Tree bằng Random Forest làm baseline mạnh hơn, phải giữ lại những thành phần nào của giao thức? Cần thêm những siêu tham số và chi phí nào?

### 10.2. Tự đối chiếu

1. Train **1.200** mẫu (60%); validation **400** mẫu (20%); test **400** mẫu (20%).
2. Logistic Regression dùng một biên tuyến tính trên đặc trưng gốc; cây dùng nhiều ngưỡng tách để tạo các vùng theo bậc thang; MLP dùng các lớp có hàm kích hoạt để tạo ranh giới phi tuyến.
3. Với \(h=W_1x+b_1\), \(z=W_2h+b_2=(W_2W_1)x+(W_2b_1+b_2)\), vẫn là affine. XOR không phân tách tuyến tính trên hai đặc trưng gốc.
4. Mỗi tập được biến đổi theo một hệ tọa độ thống kê khác nhau, và validation/test vô tình được dùng để **fit** chính chúng. Đúng là fit một scaler trên train và chỉ transform val/test.
5. \(88,0-85,5=2,5\) **điểm phần trăm**. Không; một bảng giả định một split/seed chưa có đủ bằng chứng về độ bất định thống kê.
6. Cây có khoảng cách train–validation lớn, gợi ý **overfit** hoặc khác biệt phân phối; tuyến tính có hai điểm đều tương đối thấp và gần nhau, gợi ý **underfit** nếu đã tối ưu tốt. Cần xác minh bằng thử nghiệm bổ sung.
7. Cần chia theo **bệnh nhân** để cùng người không xuất hiện ở hai tập. Với chuỗi thời gian, chia theo **mốc thời gian** và kiểm tra cửa sổ giao nhau/đặc trưng tương lai để tránh leakage.
8. Biểu diễn pretrained đã tích hợp tri thức từ huấn luyện ngoài; hai nhánh không có cùng đặc trưng/nguồn dữ liệu và chi phí. Phải đối chiếu đầy đủ pipeline, pretraining và nguồn thông tin.
9. \((2\cdot32+32)+(32\cdot32+32)+(32\cdot2+2)=96+1056+66=\mathbf{1.218}\) tham số.
10. Giữ cố định split, nhãn, metric, validation để chọn hyperparameter, test độc lập và điều kiện phần cứng đo. Cần cân nhắc **n_estimators**, **max_depth**, **max_features**, **min_samples_leaf**, random_state, thời gian fit/dự đoán và kích thước ensemble.

## 11. Phiếu tổng hợp kết quả để báo cáo

Sau khi chạy thí nghiệm thật, ghi lại những mục sau thay vì chỉ chọn số lớn nhất:

| Nhóm | Thông tin tối thiểu |
| --- | --- |
| Bài toán | Nhãn dự đoán, kích thước dữ liệu, nguồn dữ liệu và mục tiêu sử dụng |
| Split | ID/cách chia train–validation–test; nhóm/thời gian nếu cần |
| Tiền xử lý | Đặc trưng đầu vào, scaler và phần nào được fit trên train |
| Mô hình | Tuyến tính: regularization; cây: depth/leaf; MLP: tầng ẩn/activation |
| Huấn luyện | Solver/optimizer, learning rate, batch, epoch, early stopping, seed |
| Tuning | Danh sách cấu hình đã thử, metric chọn, ngân sách thử |
| Đánh giá | Accuracy, macro-F1, confusion matrix và các metric cần cho bài toán |
| Bất định | Nhiều seed/split, mean ± SD hoặc CI được tính đúng quy trình |
| Chi phí | Thời gian fit, latency inference, bộ nhớ, thiết bị, dung lượng mô hình |
| Hạn chế | Lệch phân phối, thiếu dữ liệu, phụ thuộc đặc trưng, điểm chưa kiểm chứng |

**Tiêu chuẩn hoàn thành:** người học có thể giải thích vì sao ba mô hình tạo biên quyết định khác nhau; chạy ba nhánh trên **chính cùng dữ liệu**; trình bày quy trình chống rò rỉ và chọn mô hình đúng vai trò validation/test; đồng thời báo cáo chênh lệch metric, biến thiên và chi phí mà **không suy rộng vượt bằng chứng của thí nghiệm**. Đó là nền tảng để so sánh các kiến trúc và phương pháp học biểu diễn phức tạp hơn trong học sâu.
