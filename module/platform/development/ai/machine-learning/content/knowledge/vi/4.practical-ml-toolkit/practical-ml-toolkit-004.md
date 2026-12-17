# Trực quan hóa phân phối, quan hệ và kết quả mô hình

Một bảng dữ liệu có hàng nghìn dòng rất khó đọc bằng mắt. Biểu đồ giúp nhìn thấy tỷ lệ lớp, giá trị bất thường, xu hướng giữa các đặc trưng và những trường hợp mô hình dự đoán sai. Tuy nhiên, **biểu đồ đẹp không tự đồng nghĩa với kết luận đúng**: phải biết mỗi trục đại diện cho điều gì, dữ liệu đã được lấy từ đâu, so sánh có cùng mẫu số hay không và hình vẽ có phản ánh được sự không chắc chắn.

Đây là bài thuộc chương **Công cụ thực hành** của module **AI_MACHINE_LEARNING**. Trong quy trình chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, trực quan hóa hỗ trợ ba giai đoạn liên tiếp: **hiểu và chuẩn bị dữ liệu**, **xây dựng đặc trưng**, **huấn luyện, so sánh mô hình và phân tích khả năng khái quát hóa**. Bài tập trung vào dữ liệu bảng và mô hình học máy cổ điển; ví dụ sử dụng Python, pandas, Matplotlib, Seaborn và scikit-learn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn biểu đồ phù hợp để xem phân phối của một biến số, tỷ lệ lớp, dữ liệu thiếu và giá trị ngoại lệ.
2. Dùng biểu đồ phân tán, biểu đồ theo nhóm và ma trận tương quan để khám phá quan hệ giữa các biến mà không nhầm tương quan với nhân quả.
3. Đọc ma trận nhầm lẫn, đường precision–recall, ROC, biểu đồ hiệu chuẩn; phân biệt đánh giá **xếp hạng**, **phân loại theo ngưỡng** và **chất lượng xác suất**.
4. Dùng biểu đồ giá trị thực–dự đoán và phần dư để chẩn đoán mô hình hồi quy.
5. Trực quan hóa sai số theo nhóm hoặc theo thời gian, nhận biết rò rỉ dữ liệu và tránh chọn mô hình bằng cách nhìn lặp lại vào tập test.
6. Tạo và diễn giải các biểu đồ bằng mã chạy được, ghi rõ dữ liệu, đơn vị, mẫu số và giới hạn của kết luận.

## 1. Chọn hình vẽ từ câu hỏi cần trả lời

Biểu đồ là công cụ trả lời **một câu hỏi cụ thể**, không phải phần trang trí của báo cáo.

| Câu hỏi phân tích | Loại biểu đồ khởi đầu | Khi đọc cần chú ý |
| --- | --- | --- |
| Một đặc trưng số phân bố ra sao? | Histogram, đường phân phối tích lũy thực nghiệm (ECDF) | Thang đo, độ lệch, đuôi dài, độ rộng các khoảng (bin). |
| Có các giá trị cực đoan không? | Boxplot kết hợp histogram hoặc bảng phân vị | Điểm nằm ngoài râu hộp chưa chắc là dữ liệu sai. |
| Bao nhiêu quan sát thuộc mỗi nhóm? | Biểu đồ cột số đếm hoặc tỷ lệ | Số lượng tuyệt đối và mẫu số của tỷ lệ. |
| Hai biến số cùng biến thiên thế nào? | Scatterplot, hexbin khi nhiều điểm trùng | Xu hướng, nhóm con, phi tuyến, ngoại lệ và mật độ. |
| Một đặc trưng số khác nhau giữa các nhóm ra sao? | Boxplot, violin, histogram/ECDF phân lớp | Chênh lệch trung tâm, độ phân tán và cỡ mẫu. |
| Các đặc trưng số tương quan thế nào? | Heatmap ma trận tương quan | Quan hệ tuyến tính/đơn điệu tùy hệ số; không suy ra nhân quả. |
| Phân loại dự đoán nhầm loại nào? | Confusion matrix, bản chuẩn hóa theo hàng | False positive/false negative và tỷ lệ theo từng lớp thực tế. |
| Mô hình xếp hạng lớp hiếm tốt không? | Precision–recall, Precision@K | Tỷ lệ lớp dương, năng lực xử lý K và phương pháp đánh giá. |
| Xác suất mô hình có đáng tin không? | Reliability/calibration plot | Xác suất dự đoán so với tần suất thực nghiệm; số mẫu trong từng khoảng. |
| Hồi quy sai lệch ra sao? | Actual–predicted, residual–predicted, histogram phần dư | Xu hướng hệ thống, độ phân tán theo mức dự đoán, sai số cực lớn. |
| Hiệu năng có thay đổi theo nhóm/thời gian? | Biểu đồ đường, cột kèm số mẫu hoặc khoảng tin cậy | Tập đánh giá, độ lớn nhóm và thay đổi phân bố dữ liệu. |

Đối với dữ liệu có nhiều biến, nên bắt đầu bằng **một vài biểu đồ đơn giản có mục tiêu rõ ràng**. Một heatmap với hàng trăm cột hoặc scatterplot quá dày có thể che thông tin hơn là làm rõ nó.

## 2. Tạo ví dụ có thể chạy lại: dự đoán khách hàng rời dịch vụ

Để tránh phụ thuộc dữ liệu riêng tư, ta tạo **dữ liệu giả lập** gồm 1.200 khách hàng. Mỗi hàng là một khách, các cột sau được quy ước là thông tin có sẵn **trước thời điểm dự đoán**:

| Tên cột | Ý nghĩa | Đơn vị |
| --- | --- | --- |
| `tenure_months` | Thời gian đã dùng dịch vụ | tháng |
| `visits_7d` | Lượt truy cập trong bảy ngày trước dự đoán | lượt |
| `tickets_30d` | Yêu cầu hỗ trợ trong ba mươi ngày trước dự đoán | yêu cầu |
| `monthly_fee_kvnd` | Phí đăng ký theo tháng | nghìn đồng |
| `churn_30d` | Có ngừng sử dụng trong 30 ngày tiếp theo hay không | nhãn 0/1 |

Các quan hệ giữa biến được **thiết kế nhân tạo để minh họa**, không thể suy ra rằng chúng phản ánh hành vi khách hàng thật. Mã sử dụng hạt giống ngẫu nhiên cố định; cài thư viện cần thiết bằng `pip install numpy pandas matplotlib seaborn scikit-learn` trong môi trường thực hành phù hợp.

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

rng = np.random.default_rng(42)
n = 1200

tenure = rng.integers(1, 49, size=n)
visits = rng.poisson(lam=np.maximum(1.0, 12 - 0.14 * tenure))
tickets = rng.poisson(lam=0.4 + 0.023 * (48 - tenure))
fee = rng.choice([99, 149, 199, 299], size=n,
                 p=[0.20, 0.35, 0.30, 0.15])

# Quy luật tạo nhãn phục vụ mô phỏng, không phải công thức kinh doanh thật.
z = (-0.55 - 0.025 * tenure - 0.07 * visits
     + 0.75 * tickets + 0.0015 * (fee - 149))
probability = 1 / (1 + np.exp(-z))
churn = rng.binomial(1, probability)

df = pd.DataFrame({
    "tenure_months": tenure,
    "visits_7d": visits,
    "tickets_30d": tickets,
    "monthly_fee_kvnd": fee,
    "churn_30d": churn,
})
features = [
    "tenure_months", "visits_7d", "tickets_30d", "monthly_fee_kvnd"
]

# Giữ tập test độc lập trước khi phân tích và chọn mô hình.
train_df, test_df = train_test_split(
    df, test_size=0.25, stratify=df["churn_30d"], random_state=42
)
train_df = train_df.copy()
test_df = test_df.copy()

print("Train:", train_df.shape, "Test:", test_df.shape)
print("Tỷ lệ rời dịch vụ trên train:",
      train_df["churn_30d"].mean().round(3))
print("Giá trị thiếu trong train:",
      train_df.isna().sum().to_dict())

# Chỉ huấn luyện bằng dữ liệu train; StandardScaler ở trong pipeline.
model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=1000, random_state=42)
)
model.fit(train_df[features], train_df["churn_30d"])

y_test = test_df["churn_30d"].to_numpy()
p_test = model.predict_proba(test_df[features])[:, 1]
pred_test = (p_test >= 0.5).astype(int)  # ngưỡng minh họa cố định từ trước
```

**Quy tắc dữ liệu:** dùng `train_df` khi khám phá để quyết định cách xử lý dữ liệu hoặc xây dựng đặc trưng. Tập `test_df` chỉ được dùng để đánh giá cuối cùng sau khi chốt mô hình, tham số và ngưỡng. Ví dụ tách ngẫu nhiên này minh họa quan sát độc lập; nếu dữ liệu thực có thứ tự thời gian hoặc nhiều bản ghi của cùng khách, cần thiết kế phép chia theo **thời gian** hoặc **nhóm** đúng với cách mô hình sẽ được sử dụng.

## 3. Trực quan hóa phân phối: nhìn từng biến trước khi tìm mô hình

### 3.1. Histogram và ECDF

**Histogram** gom giá trị số vào các khoảng và vẽ độ cao cho mỗi khoảng. Dùng trục tung là **số đếm** khi cần biết có bao nhiêu quan sát, hoặc là **mật độ/tỷ lệ** khi muốn so sánh hình dạng phân phối giữa các nhóm có số mẫu khác nhau. Với histogram mật độ, **diện tích** dưới các cột mới là 1 (khi xét toàn bộ khoảng), không nhất thiết tổng chiều cao các cột bằng 1.

**ECDF** (*empirical cumulative distribution function*) cho biết tỷ lệ quan sát có giá trị **nhỏ hơn hoặc bằng** một mốc: ở giá trị \(x\), trục tung biểu thị tỷ lệ mẫu \(\le x\). ECDF không cần chọn bin và phù hợp để so sánh phân vị giữa hai nhóm.

```python
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

sns.histplot(
    data=train_df, x="visits_7d", hue="churn_30d",
    stat="density", common_norm=False, discrete=True,
    element="step", ax=axes[0]
)
axes[0].set(
    title="Phân phối lượt truy cập theo nhãn (train)",
    xlabel="Lượt truy cập / 7 ngày",
    ylabel="Mật độ trong mỗi nhóm"
)

sns.ecdfplot(
    data=train_df, x="tenure_months", hue="churn_30d", ax=axes[1]
)
axes[1].set(
    title="ECDF thời gian sử dụng (train)",
    xlabel="Thời gian sử dụng (tháng)",
    ylabel="Tỷ lệ tích lũy"
)

plt.tight_layout()
plt.show()
```

**Cách đọc:** ở histogram, hai nhóm được chuẩn hóa riêng bằng `common_norm=False`, do đó hình cho biết **dạng phân phối bên trong mỗi nhóm**. Không được kết luận nhóm nào đông hơn từ chiều cao khi mỗi nhóm đã được chuẩn hóa. Còn ở ECDF, đường tích lũy tăng nhanh hơn tại đoạn nào thì nhiều quan sát tập trung ở đoạn đó.

Nếu dữ liệu quá lệch phải (ví dụ chi tiêu có một vài giá trị rất lớn), trục log hoặc hình vẽ thêm các phân vị có thể giúp quan sát tốt hơn. Luôn ghi rõ khi đổi thang log; giá trị 0 hoặc âm cần xử lý thích hợp, không thể tự đưa vào \(\log(x)\) thông thường.

### 3.2. Boxplot: xem trung vị, tứ phân vị và điểm xa

Trong boxplot thông dụng, cạnh dưới và trên của hộp biểu diễn phân vị 25% (Q1) và 75% (Q3); đường nằm trong hộp là trung vị. Khoảng tứ phân vị là `IQR = Q3 - Q1`. Với quy tắc mặc định thường gặp, râu hộp vươn tới các quan sát xa nhất còn nằm trong `[Q1 - 1.5 * IQR, Q3 + 1.5 * IQR]`; điểm ngoài râu được đánh dấu riêng.

```python
plt.figure(figsize=(7, 4.5))
sns.boxplot(data=train_df, x="churn_30d", y="tickets_30d")
plt.title("Số yêu cầu hỗ trợ theo nhãn (train)")
plt.xlabel("Rời dịch vụ trong 30 ngày tới? (0: không, 1: có)")
plt.ylabel("Số yêu cầu hỗ trợ / 30 ngày")
plt.tight_layout()
plt.show()
```

Một điểm ngoài râu chỉ là **ứng viên cần kiểm tra**. Nó có thể là một khách hàng hoạt động bất thường nhưng hợp lệ. Xóa toàn bộ điểm ngoài râu không có căn cứ có thể làm mô hình học thiếu các tình huống quan trọng.

### 3.3. Cột số lượng và tỷ lệ lớp

Với dữ liệu phân loại, số lượng lớp là bước kiểm tra trước khi chọn accuracy, F1, precision–recall hoặc lấy mẫu. Mã sau hiển thị cả số đếm và phần trăm trên tập train:

```python
counts = train_df["churn_30d"].value_counts().reindex([0, 1], fill_value=0)
labels = ["Không rời", "Rời"]
fig, ax = plt.subplots(figsize=(6, 4))
bars = ax.bar(labels, counts.to_numpy())

for bar, count in zip(bars, counts):
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height(),
        f"{count} ({count / len(train_df):.1%})",
        ha="center", va="bottom"
    )
ax.set_ylim(0, max(counts) * 1.18)
ax.set(title="Tỷ lệ lớp trên train", ylabel="Số khách hàng")
plt.tight_layout()
plt.show()
```

Hai nhóm có cỡ mẫu khác nhau đòi hỏi diễn giải cẩn trọng. Ví dụ 20 trường hợp sai trên 100 người và 20 trường hợp sai trên 1.000 người là **20%** so với **2%**; chỉ vẽ số lượng sai sẽ che mất khác biệt.

### 3.4. Kiểm tra dữ liệu thiếu trước khi vẽ phân phối

Nhiều thư viện mặc định bỏ qua giá trị `NaN` trong biểu đồ. Nếu một cột thiếu đến 40% quan sát nhưng hình không báo gì, người xem dễ tưởng biểu đồ đại diện cho toàn bộ tập dữ liệu. Cần xem `train_df.isna().mean().mul(100)` và ghi tỷ lệ thiếu, số mẫu hợp lệ nếu dữ liệu thực có missing values.

**Lưu ý:** dữ liệu giả lập ở đây không có ô thiếu, nên biểu đồ missingness của nó sẽ chỉ toàn số 0. Không nên tạo ra câu chuyện về cơ chế thiếu dữ liệu từ ví dụ này. Với dữ liệu thật, cần kiểm tra thiếu ngẫu nhiên hay gắn với phân khúc/thời kỳ và thực hiện imputation bằng tham số học **chỉ từ train**.

## 4. Trực quan hóa quan hệ: tìm tín hiệu và các giả thuyết

### 4.1. Hai biến số: scatterplot

```python
fig, ax = plt.subplots(figsize=(7, 5))
sns.scatterplot(
    data=train_df, x="tenure_months", y="visits_7d",
    hue="churn_30d", alpha=0.45, s=35, ax=ax
)
ax.set(
    title="Quan hệ giữa thời gian sử dụng và lượt truy cập (train)",
    xlabel="Thời gian sử dụng (tháng)",
    ylabel="Lượt truy cập / 7 ngày"
)
plt.tight_layout()
plt.show()
```

Mỗi chấm là một khách; những chấm trùng nhau có thể bị đè lên, nhất là với hai biến đếm nguyên. Độ trong suốt giúp nhìn vùng đông nhưng không thay thế phương pháp đếm mật độ. Với hàng trăm nghìn mẫu, `plt.hexbin(x, y, gridsize=40)` hoặc histogram hai chiều thường rõ hơn scatterplot chồng chấm.

Khi quan sát một quan hệ, thử đặt bốn câu hỏi: có xu hướng chung không; xu hướng có phi tuyến không; có nhóm con nào khác hẳn không; có vài điểm ngoại lệ quyết định hình dạng chung không? **Tương quan hoặc một đám mây điểm không chứng minh quan hệ nhân quả**; các biến thứ ba hoặc cách lấy mẫu có thể tạo ra xu hướng quan sát được.

### 4.2. Ma trận tương quan giữa các đặc trưng số

```python
corr = train_df[features].corr(method="pearson")
fig, ax = plt.subplots(figsize=(7, 5))
sns.heatmap(
    corr, annot=True, fmt=".2f", vmin=-1, vmax=1, center=0,
    cmap="coolwarm", square=True, ax=ax
)
ax.set_title("Tương quan Pearson giữa đặc trưng trên train")
plt.tight_layout()
plt.show()
```

Hệ số Pearson nằm trong `[-1, 1]`, đo mức độ **liên hệ tuyến tính** giữa hai biến (khi phương sai khác 0). Số gần 0 không đồng nghĩa không có quan hệ: hai biến có thể liên hệ mạnh nhưng theo dạng chữ U. Spearman đo tương quan theo **thứ hạng**, thường hữu ích hơn khi quan hệ đơn điệu nhưng không tuyến tính hoặc nhạy với thang đo. Cả hai hệ số đều không đủ để xác lập nhân quả, và các giá trị ngoại lệ có thể ảnh hưởng đến chúng.

Heatmap chỉ bao gồm **đặc trưng đầu vào** vì mục tiêu ở đây là xem tính trùng lặp thông tin giữa biến. Nếu vẽ tương quan với `churn_30d`, đó chỉ là một bước khám phá nhãn trên train; không được biến nhãn hoặc đặc trưng phát sinh **sau sự kiện rời dịch vụ** thành đầu vào của mô hình.

### 4.3. Biến số theo nhóm và biến phân loại theo nhóm

Boxplot ở phần 3 so sánh phân phối số yêu cầu hỗ trợ giữa nhóm nhãn 0 và 1. Với biến phân loại, có thể so sánh **tỷ lệ trong từng nhóm** thay vì số đếm. Ví dụ minh họa chia khách thành ba nhóm theo thời gian sử dụng:

```python
tmp = train_df.copy()
tmp["tenure_group"] = pd.cut(
    tmp["tenure_months"], bins=[0, 12, 24, 48],
    labels=["1–12 tháng", "13–24 tháng", "25–48 tháng"]
)
table = pd.crosstab(
    tmp["tenure_group"], tmp["churn_30d"], normalize="index"
)
ax = table.rename(columns={0: "Không rời", 1: "Rời"}).plot(
    kind="bar", stacked=True, figsize=(8, 4.5)
)
ax.set(
    title="Tỷ lệ hai lớp trong từng nhóm thời gian sử dụng (train)",
    xlabel="Nhóm thời gian sử dụng", ylabel="Tỷ lệ trong nhóm"
)
ax.legend(title="Nhãn")
plt.xticks(rotation=0)
plt.tight_layout()
plt.show()
print("Số khách mỗi nhóm:", tmp["tenure_group"].value_counts(sort=False))
```

Khi `normalize="index"`, mỗi hàng/nhóm được chuẩn hóa để tổng tỷ lệ bằng 100%. Vì vậy, biểu đồ cho biết **cơ cấu nhãn trong từng nhóm**, không cho biết nhóm nào có tổng số khách nhiều hơn. Hãy luôn kèm số lượng quan sát; tỷ lệ của nhóm rất nhỏ dao động mạnh.

**Gợi ý thực hành:** khi dùng màu để mã hóa nhãn, giữ ánh xạ màu nhất quán ở nhiều biểu đồ và thêm chú giải trực tiếp. Với đối tượng cần chia sẻ biểu đồ, ưu tiên bảng màu thân thiện với người khó phân biệt màu và tránh chỉ dựa vào màu để truyền tải thông tin.

## 5. Trực quan hóa kết quả mô hình phân loại

Mô hình trong ví dụ trả về `p_test`: xác suất ước lượng cho lớp rời dịch vụ. Ta có thể quan sát **ba câu hỏi khác nhau**: nhãn dự đoán đúng/sai ra sao sau khi chọn ngưỡng; mô hình sắp xếp các trường hợp dương tốt đến đâu; xác suất được dự đoán có khớp tần suất thực tế hay không.

### 5.1. Ma trận nhầm lẫn: sai loại nào?

Với phân loại nhị phân:

| | Dự đoán 0 | Dự đoán 1 |
| --- | --- | --- |
| **Thực tế 0** | True Negative (TN) | False Positive (FP) |
| **Thực tế 1** | False Negative (FN) | True Positive (TP) |

- **Precision = TP / (TP + FP)**: trong những ca được dự đoán dương, bao nhiêu ca thật sự dương?
- **Recall = TP / (TP + FN)**: trong những ca thật sự dương, mô hình tìm được bao nhiêu?
- **Specificity = TN / (TN + FP)**: trong những ca thật sự âm, mô hình nhận diện đúng bao nhiêu?

Khi mẫu số bằng 0, một tỷ lệ tương ứng không xác định nếu chưa có quy ước xử lý riêng. Với bài toán chăm sóc khách hàng, FP là liên hệ với khách vốn không rời, FN là bỏ sót khách sắp rời; chi phí hai loại sai lầm có thể khác nhau.

```python
from sklearn.metrics import (
    ConfusionMatrixDisplay, PrecisionRecallDisplay,
    average_precision_score, precision_score, recall_score
)
from sklearn.calibration import CalibrationDisplay

fig, axes = plt.subplots(1, 3, figsize=(16, 4.5))
ConfusionMatrixDisplay.from_predictions(
    y_test, pred_test, display_labels=["Ở lại", "Rời"],
    colorbar=False, cmap="Blues", ax=axes[0]
)
axes[0].set_title("Ma trận nhầm lẫn (test, ngưỡng 0.5)")

PrecisionRecallDisplay.from_predictions(
    y_test, p_test, name="Logistic regression", ax=axes[1]
)
axes[1].axhline(
    y_test.mean(), color="gray", linestyle="--",
    label="Tỷ lệ dương của tập test"
)
axes[1].set_title("Đường Precision–Recall (test)")
axes[1].legend()

CalibrationDisplay.from_predictions(
    y_test, p_test, n_bins=8, strategy="quantile",
    name="Logistic regression", ax=axes[2]
)
axes[2].set_title("Hiệu chuẩn xác suất (test)")

plt.tight_layout()
plt.show()
print("Precision (ngưỡng 0.5):",
      precision_score(y_test, pred_test, zero_division=0))
print("Recall (ngưỡng 0.5):",
      recall_score(y_test, pred_test, zero_division=0))
print("Average precision:", average_precision_score(y_test, p_test))
```

Ở đây, ngưỡng **0,5 được ấn định trước** nhằm minh họa, không được tìm để tối ưu hóa trên tập test. Trong dự án thật, ngưỡng phải được chọn dựa trên chi phí sai lầm hoặc năng lực xử lý, sử dụng train/validation (hoặc dự đoán out-of-fold phù hợp), rồi mới chốt và đánh giá trên test.

### 5.2. Precision–Recall, ROC và thứ tự ưu tiên

Đường **precision–recall (PR)** cho thấy sự đánh đổi khi thay đổi ngưỡng trên điểm số mô hình. `average_precision_score` là một cách tóm tắt diện tích theo quy ước *average precision* của scikit-learn; không đồng nhất hoàn toàn với mọi cách lấy diện tích hình thang dưới đường PR. Khi tỷ lệ lớp dương nhỏ, PR thường biểu diễn rõ hơn số ca dự đoán dương sai trong danh sách ưu tiên.

Đường **ROC** đặt tỷ lệ dương tính thật (TPR = recall) lên trục tung và tỷ lệ dương tính giả (FPR = FP / (FP + TN)) lên trục hoành. ROC-AUC giúp đánh giá khả năng xếp hạng qua nhiều ngưỡng, nhưng với dữ liệu rất lệch lớp, một FPR nhỏ vẫn có thể tương ứng **nhiều FP** vì số ca âm lớn. Do đó, nên đọc PR cùng bối cảnh tỷ lệ lớp và chi phí xử lý ca dương.

Nếu nhóm chăm sóc chỉ có thể liên hệ **50 khách**, `Precision@50` có thể gần với mục tiêu hơn precision ở ngưỡng 0,5. Mã sau minh họa đánh giá danh sách 50 khách có điểm dự đoán cao nhất:

```python
k = min(50, len(test_df))  # K minh họa, cố định trước khi xem nhãn test
chosen = np.argsort(p_test)[-k:]
hits = int(y_test[chosen].sum())
precision_at_k = hits / k
positives = int(y_test.sum())
recall_at_k = hits / positives if positives > 0 else float("nan")
print(f"Top {k}: {hits} khách rời dịch vụ")
print(f"Precision@{k} = {precision_at_k:.3f}")
print(f"Recall@{k} = {recall_at_k:.3f}")
```

Kết quả là **hiệu quả xếp hạng trên tập test giả lập**, không phải số người chắc chắn được giữ lại khi liên hệ. Muốn đo tác động của can thiệp, cần thiết kế đánh giá nhân quả hoặc thử nghiệm can thiệp phù hợp; nhận diện đúng người có nguy cơ không đồng nghĩa hành động sẽ thay đổi kết quả.

### 5.3. Hiệu chuẩn xác suất

Một mô hình có thể xếp hạng tốt nhưng đưa xác suất quá tự tin. Biểu đồ hiệu chuẩn chia dự đoán thành các khoảng, so **xác suất trung bình được dự đoán** (trục ngang) với **tỷ lệ dương thực tế** (trục dọc) trong mỗi khoảng. Đường chéo \(y=x\) là mốc lý tưởng: dự đoán gần 0,7 nên tương ứng với khoảng 70% ca dương trong các trường hợp tương tự.

**Giới hạn:** đường có thể rung mạnh nếu mỗi khoảng chỉ có vài mẫu. Biểu đồ dùng `n_bins=8` để minh họa; khi đánh giá thật, cần xem kích thước từng khoảng và có thể đối chiếu bằng Brier score hoặc log loss. Không dùng test để nhiều lần chọn kỹ thuật hiệu chuẩn, số lượng bin hoặc tham số nếu muốn giữ test độc lập.

## 6. Phân tích sai số theo nhóm, theo thời gian và sự thay đổi dữ liệu

Một điểm số trung bình có thể che việc mô hình hoạt động kém trên nhóm khách cụ thể. Ví dụ, cùng recall tổng thể nhưng nhóm khách mới có thể bị bỏ sót nhiều hơn nhóm khách lâu năm. Chia theo nhóm cần có **câu hỏi nghiệp vụ rõ ràng** và số mẫu đủ để kết luận.

```python
evaluation = test_df[["tenure_months", "churn_30d"]].copy()
evaluation["predicted"] = pred_test
evaluation["probability"] = p_test
evaluation["tenure_group"] = pd.cut(
    evaluation["tenure_months"],
    bins=[0, 12, 24, 48],
    labels=["1–12", "13–24", "25–48"]
)
evaluation["tp"] = (
    (evaluation["churn_30d"] == 1) &
    (evaluation["predicted"] == 1)
).astype(int)
evaluation["fn"] = (
    (evaluation["churn_30d"] == 1) &
    (evaluation["predicted"] == 0)
).astype(int)

report = evaluation.groupby("tenure_group", observed=True).agg(
    n=("churn_30d", "size"),
    actual_positives=("churn_30d", "sum"),
    tp=("tp", "sum"),
    fn=("fn", "sum")
)
report["recall"] = (
    report["tp"] / report["actual_positives"].replace(0, np.nan)
)
print(report)

fig, ax = plt.subplots(figsize=(7, 4))
report["recall"].plot(kind="bar", ax=ax, ylim=(0, 1))
ax.set(title="Recall theo nhóm thời gian sử dụng (test)",
       xlabel="Số tháng", ylabel="Recall")
for i, row in enumerate(report.itertuples()):
    ax.text(i, 0.03, f"n={row.n}", ha="center")
plt.xticks(rotation=0)
plt.tight_layout()
plt.show()
```

Ở nhóm không có mẫu dương, recall **không xác định** và được để `NaN`, không tự hiểu là 0%. Khi một nhóm có hai ca dương và mô hình nhận diện đúng một ca, recall 50% không đủ để kết luận mô hình đáng tin trên nhóm đó. Hãy xem số mẫu, khoảng tin cậy và sự ổn định qua thời gian trước khi thay đổi mô hình.

Với dự đoán chạy hằng tháng, có thể vẽ biểu đồ đường của số mẫu, tỷ lệ nhãn dương, precision/recall hoặc sai số theo từng tháng **khi đã có nhãn thật**. Đồng thời theo dõi phân phối đặc trưng đầu vào (ví dụ histogram các kỳ) để phát hiện *data drift*. Cần phân biệt **drift của dữ liệu đầu vào** với **suy giảm chất lượng dự đoán**: phân phối thay đổi chưa chắc điểm số giảm, và ngược lại. Với dữ liệu có nhãn đến muộn, không được tính các chỉ số hiệu năng trên tháng chưa đủ kết quả quan sát.

## 7. Trực quan hóa kết quả mô hình hồi quy

Với bài toán dự đoán một giá trị liên tục như doanh số, hai biểu đồ có ích là:

- **Giá trị thực–dự đoán**: vẽ `y_true` theo `y_pred`; điểm gần đường chéo \(y=x\) thể hiện sai số nhỏ. Đặt hai trục cùng đơn vị và tỷ lệ khi muốn so độ lệch.
- **Phần dư–giá trị dự đoán**: phần dư \(e_i=y_i-\widehat y_i\). Nếu phần dư có xu hướng, hình cong, hình phễu hoặc cụm riêng, mô hình có thể thiếu đặc trưng, không nắm được quan hệ phi tuyến hoặc phương sai sai số thay đổi theo mức dự đoán.

Để hai đoạn thực hành không phụ thuộc lẫn nhau, ví dụ dưới đây tạo **bộ dữ liệu hồi quy giả lập độc lập**. Mục tiêu là doanh số theo tuần (triệu đồng); các biến đầu vào là ngân sách quảng cáo (triệu đồng) và tỷ lệ giảm giá (%). Dữ liệu được tạo với quan hệ tuyến tính cộng nhiễu, nên biểu đồ sẽ chủ yếu minh họa cách đọc sai số chứ không thử thách nhiều mô hình.

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split

rng_reg = np.random.default_rng(7)
n_reg = 800
X_reg = pd.DataFrame({
    "ad_budget_million": rng_reg.uniform(1, 50, n_reg),
    "discount_pct": rng_reg.uniform(0, 30, n_reg),
})
y_reg = (
    40 + 3.0 * X_reg["ad_budget_million"]
    + 1.2 * X_reg["discount_pct"]
    + rng_reg.normal(0, 15, n_reg)
)

X_train_r, X_test_r, y_train_r, y_test_r = train_test_split(
    X_reg, y_reg, test_size=0.25, random_state=7
)
reg = LinearRegression().fit(X_train_r, y_train_r)
y_pred_r = reg.predict(X_test_r)
residuals = y_test_r.to_numpy() - y_pred_r

print("MAE (triệu đồng):", mean_absolute_error(y_test_r, y_pred_r))
# Công thức RMSE tương đương, tương thích cả các bản sklearn cũ.
rmse = np.sqrt(np.mean((y_test_r.to_numpy() - y_pred_r) ** 2))
print("RMSE (triệu đồng):", rmse)

fig, axes = plt.subplots(1, 3, figsize=(16, 4.5))
sns.scatterplot(x=y_test_r, y=y_pred_r, alpha=0.6, ax=axes[0])
limit_lo = min(y_test_r.min(), y_pred_r.min())
limit_hi = max(y_test_r.max(), y_pred_r.max())
axes[0].plot([limit_lo, limit_hi], [limit_lo, limit_hi],
             linestyle="--", color="black")
axes[0].set(
    title="Giá trị thực – dự đoán (test)",
    xlabel="Doanh số thực (triệu đồng)",
    ylabel="Doanh số dự đoán (triệu đồng)"
)

sns.scatterplot(x=y_pred_r, y=residuals, alpha=0.6, ax=axes[1])
axes[1].axhline(0, linestyle="--", color="black")
axes[1].set(
    title="Phần dư theo giá trị dự đoán (test)",
    xlabel="Doanh số dự đoán (triệu đồng)",
    ylabel="Thực - dự đoán (triệu đồng)"
)

sns.histplot(residuals, bins=25, ax=axes[2])
axes[2].axvline(0, linestyle="--", color="black")
axes[2].set(
    title="Phân phối phần dư (test)",
    xlabel="Phần dư (triệu đồng)",
    ylabel="Số tuần"
)
plt.tight_layout()
plt.show()
```

**MAE** là trung bình trị tuyệt đối của sai số, **RMSE** là căn bậc hai trung bình bình phương sai số nên nhạy hơn với các sai số lớn. Cả hai có **cùng đơn vị với mục tiêu**. Một histogram phần dư trông đối xứng không đảm bảo mô hình tổng quát tốt; nên kiểm tra sai số theo phân khúc, theo thời điểm và trên dữ liệu chưa được dùng để tinh chỉnh mô hình.

## 8. Đọc và trình bày biểu đồ một cách có trách nhiệm

### 8.1. Phân biệt quan sát và kết luận

| Điều nhìn thấy | Có thể phát biểu | Chưa thể kết luận chỉ từ biểu đồ |
| --- | --- | --- |
| Nhóm rời dịch vụ có trung vị `tickets_30d` cao hơn | Trong mẫu đang xét, phân phối yêu cầu hỗ trợ giữa hai nhóm khác nhau. | Gửi yêu cầu hỗ trợ **gây ra** việc rời dịch vụ. |
| Hai đặc trưng có Pearson lớn | Chúng đồng biến tuyến tính tương đối mạnh trong mẫu đang xét. | Một biến có thể thay thế biến kia trong mọi mô hình hoặc có quan hệ nhân quả. |
| Đường PR của mô hình A cao hơn B ở phần recall cần quan tâm | A có thể ưu tiên ca dương tốt hơn B trên dữ liệu đánh giá đó. | A luôn tốt hơn trên tương lai hoặc tạo giá trị kinh doanh cao hơn. |
| Một nhóm có recall thấp | Mô hình bỏ sót nhiều ca dương trong nhóm đó của tập đánh giá. | Mô hình chắc chắn thiên lệch có hệ thống, nếu nhóm quá ít mẫu hoặc nhãn không tin cậy. |
| Phần dư tăng khi dự đoán cao | Sai số dường như phụ thuộc mức dự đoán. | Chỉ tăng độ phức tạp mô hình chắc chắn sửa được lỗi. |

### 8.2. Những lỗi trình bày dễ làm sai nhận thức

1. **Trục tung thiếu mốc hoặc bị cắt:** cột chênh lệch nhỏ có thể trông cực lớn nếu không bắt đầu từ 0; đặc biệt với biểu đồ cột so sánh độ lớn.
2. **So số đếm giữa hai nhóm có quy mô khác nhau:** bổ sung tỷ lệ, số mẫu hoặc chuẩn hóa theo mẫu số thích hợp.
3. **Không ghi đơn vị và giai đoạn:** "doanh số 120" không rõ 120 đồng, nghìn đồng, triệu đồng hoặc ngày/tuần.
4. **Chọn bin, thang log hoặc giới hạn trục chỉ để tạo hình mong muốn:** cần kiểm tra kết luận có ổn định khi đổi các lựa chọn hợp lý không.
5. **Trộn train với test khi khám phá đặc trưng:** nếu điều chỉnh theo các mẫu test, điểm số đánh giá cuối có thể lạc quan.
6. **Chọn mô hình hoặc ngưỡng sau khi nhìn liên tục kết quả test:** sử dụng validation/cross-validation trong phát triển, khóa quyết định trước khi đánh giá test.
7. **Không báo cỡ mẫu của các nhóm:** một tỷ lệ trên năm mẫu không đủ cơ sở để so sánh chắc chắn với tỷ lệ trên năm nghìn mẫu.
8. **Dùng cùng màu/nhãn cho ý nghĩa khác nhau giữa nhiều hình:** người xem dễ đọc nhầm lớp dương và âm, hoặc nhầm phần trăm với số đếm.

### 8.3. Tiêu chuẩn tối thiểu trước khi đưa biểu đồ vào báo cáo

Mỗi hình nên có tiêu đề trả lời đúng một câu hỏi, nhãn trục và đơn vị rõ ràng, chú giải cho màu/nhóm, nguồn dữ liệu và kỳ quan sát, mô tả tập train/validation/test, cỡ mẫu khi so nhóm, định nghĩa lớp dương và ngưỡng nếu là phân loại. Với hệ thống đang vận hành, nêu cả thời điểm mô hình đã đưa ra dự đoán và thời điểm có được nhãn thật.

Một cấu trúc báo cáo ngắn gọn thường đủ:

> **Quan sát:** Trong tập validation tháng X, phân phối số yêu cầu hỗ trợ của nhóm rời dịch vụ lệch về phía giá trị cao hơn. **Giới hạn:** Hai nhóm có cỡ mẫu khác nhau; đây là liên hệ quan sát. **Hành động:** Kiểm tra chất lượng cột yêu cầu hỗ trợ và thử mô hình có sử dụng cột này, so sánh trên validation trước khi đánh giá test.

Không cần vẽ tất cả biểu đồ trong bảng lựa chọn ở phần 1. Chỉ giữ các hình giúp đi từ **câu hỏi → bằng chứng → quyết định tiếp theo**, cùng những thông tin cần thiết để người khác kiểm tra kết luận.

## 9. Bài tập thực hành và tự kiểm tra

**Bài 1 — Nhận diện lệch lớp.** Trên tập train, vẽ số khách rời và không rời dịch vụ. Nếu một mô hình luôn dự đoán "không rời" đạt accuracy 85%, hãy giải thích vì sao kết quả chưa chứng minh mô hình dùng được cho đội chăm sóc khách hàng.

**Bài 2 — So sánh phân phối.** Vẽ phân phối `tenure_months` của nhãn 0 và 1 bằng ECDF. Chỉ ra cách đọc tỷ lệ khách đã sử dụng dịch vụ **không quá 12 tháng** ở mỗi nhóm. Nếu hai nhóm có số mẫu khác nhau, điều đó có làm ECDF không dùng được không?

**Bài 3 — Kiểm tra quan hệ.** Vẽ scatterplot `tickets_30d` với `visits_7d`. Thử ghi lại một giả thuyết về quan hệ có thể kiểm chứng; nêu ít nhất một lý do khiến hình không đủ chứng minh nhân quả.

**Bài 4 — Chọn biểu đồ đánh giá.** Một mô hình phân loại nhận diện ca hiếm. Nhóm nghiệp vụ có thể xử lý tối đa 50 ca mỗi ngày. Bạn sẽ ưu tiên confusion matrix ở một ngưỡng, ROC-AUC, PR hay Precision@50? Giải thích cách kết hợp các thước đo và cách chọn ngưỡng/khối lượng xử lý mà không dùng test để tối ưu.

**Bài 5 — Chẩn đoán hồi quy.** Trên biểu đồ phần dư–dự đoán, bạn thấy phần dư thường dương khi doanh số cao và âm khi doanh số thấp. Điều đó gợi ý mô hình đang sai theo kiểu nào? Bạn sẽ kiểm tra dữ liệu hoặc đặc trưng gì trước khi thử mô hình phức tạp hơn?

### Gợi ý tự đối chiếu

1. Baseline luôn đoán lớp âm có thể đạt accuracy bằng tỷ lệ lớp âm, nhưng recall của lớp rời dịch vụ bằng 0. Cần xem confusion matrix và thước đo gắn với hành động cần làm.
2. Trên ECDF, tại trục hoành 12, giá trị trục tung tương ứng tỷ lệ quan sát \(\le12\) tháng **trong từng nhóm**. ECDF tính tỷ lệ theo từng nhóm nên vẫn dùng được khi hai nhóm có số mẫu khác nhau; cần nêu cỡ mẫu để hiểu độ ổn định.
3. Có thể giả thuyết khách gửi nhiều yêu cầu hỗ trợ có số lượt truy cập thấp hơn, nếu biểu đồ thực sự có xu hướng này. Quan hệ có thể do thời gian sử dụng, phân khúc dịch vụ hoặc yếu tố không được đo; cần kiểm nghiệm trên dữ liệu khác và không gọi đó là nhân quả chỉ từ scatterplot.
4. Dùng **Precision@50/Recall@50** theo năng lực xử lý cùng PR để xem đánh đổi ở các ngưỡng; confusion matrix hữu ích cho ngưỡng đã chọn, ROC-AUC giúp đối chiếu khả năng xếp hạng chung. Chọn K, ngưỡng và mô hình trên train/validation; chỉ báo cáo hiệu năng cuối trên test.
5. Phần dư \(y-\widehat y\) dương ở mức cao nghĩa là mô hình có xu hướng **dự đoán thấp** khi doanh số cao; phần dư âm ở mức thấp nghĩa là **dự đoán cao** ở đoạn đó. Kiểm tra quan hệ phi tuyến, dải dữ liệu huấn luyện, ngoại lệ, đơn vị đặc trưng và thay đổi theo thời gian trước khi tăng độ phức tạp.

## Ghi nhớ

- **Phân phối:** histogram, ECDF và boxplot giúp thấy lệch, độ phân tán, ngoại lệ và khác biệt giữa nhóm; luôn đọc cỡ mẫu và đơn vị.
- **Quan hệ:** scatterplot, bảng theo nhóm và heatmap gợi ý đặc trưng hữu ích nhưng không chứng minh nhân quả.
- **Phân loại:** confusion matrix trả lời sai loại nào ở một ngưỡng; PR và Precision@K trả lời mức ưu tiên ca dương; calibration trả lời xác suất có đáng tin hay không.
- **Hồi quy:** actual–predicted và biểu đồ phần dư giúp tìm sai lệch theo mức dự đoán, nhóm hoặc thời gian.
- **Khái quát hóa:** khám phá trên train, chọn mô hình/đặc trưng/ngưỡng bằng validation, đánh giá cuối trên test. Biểu đồ tốt phải giúp quyết định có cơ sở, không chỉ làm báo cáo dễ nhìn.
