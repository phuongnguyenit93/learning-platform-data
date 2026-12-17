# Kiểm tra mất cân bằng lớp và mức độ đại diện của từng nhóm

Một mô hình phân loại có thể đạt **90% accuracy** nhưng vẫn bỏ sót toàn bộ trường hợp mà doanh nghiệp cần phát hiện. Điều đó xảy ra khi 90% dữ liệu thuộc lớp “đúng giờ”, còn lớp “giao trễ” chỉ chiếm 10%: mô hình luôn dự đoán “đúng giờ” đã đạt 90% accuracy mà không nhận diện được đơn trễ nào. Một vấn đề khác cũng dễ bị bỏ qua là dữ liệu có đủ hai lớp nhưng **một số khu vực, nhóm khách hàng hoặc loại thiết bị xuất hiện quá ít** so với môi trường triển khai.

Khám phá dữ liệu (*Exploratory Data Analysis — EDA*) cần kiểm tra đồng thời **mất cân bằng lớp** và **mức độ đại diện của từng nhóm**. Hai khái niệm có liên quan nhưng không giống nhau: mất cân bằng lớp nói về phân bố nhãn mục tiêu; mức độ đại diện nói về việc mẫu quan sát có phản ánh các nhóm và điều kiện trong quần thể mà hệ thống sẽ phục vụ hay không. Trong mô-đun **AI_MACHINE_LEARNING**, đây là bước quan trọng trước khi chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và đánh giá khả năng khái quát hóa.

Bài học dùng ví dụ giả định về dự đoán đơn giao trễ, kèm số liệu, mã Python và cách diễn giải. Các số liệu chỉ phục vụ học tập, không phải kết quả của một hệ thống giao hàng thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa rõ đơn vị quan sát, nhãn mục tiêu và thời điểm xác định nhãn trước khi đếm lớp.
2. Tính số lượng, tỷ lệ, tỷ lệ mất cân bằng và phân bố nhãn theo nhóm.
3. Phân biệt phân bố lớp với mức độ đại diện của khu vực, nhóm khách hàng, thời gian và các nhóm giao nhau.
4. Nhận diện giới hạn của accuracy; đọc confusion matrix và các chỉ số precision, recall, F1, balanced accuracy, ROC-AUC và PR-AUC.
5. Chọn cách chia train/validation/test phù hợp, tránh rò rỉ giữa các nhóm và giữa quá khứ với tương lai.
6. Đánh giá có điều kiện việc dùng class weight, lấy mẫu lại và điều chỉnh ngưỡng dự đoán.
7. Trình bày rõ nhóm nào thiếu dữ liệu, kết luận nào còn bất định và cần thu thập thêm dữ liệu gì.

## 1. Xác định đúng bài toán trước khi đếm lớp

### 1.1. Một dòng dữ liệu đại diện cho điều gì?

Giả sử nhóm phát triển chức năng dự đoán **đơn hàng có giao trễ hay không** tại thời điểm đơn được chấp nhận. Trước khi dùng `value_counts()`, cần xác định:

- **Đơn vị quan sát:** một đơn hàng, một kiện hàng, một chuyến giao hay một lần giao thử?
- **Nhãn mục tiêu:** `late = 1` nếu thời điểm giao hoàn tất muộn hơn thời hạn đã hứa; `late = 0` nếu đúng hạn.
- **Thời điểm chốt nhãn:** chỉ xác định sau khi đơn có kết quả giao hàng đủ tin cậy.
- **Phạm vi dữ liệu:** thời gian, khu vực, dịch vụ, loại khách hàng nào được đưa vào?
- **Thời điểm dự đoán:** hệ thống cần dự đoán ngay khi nhận đơn, khi xuất kho hay khi tài xế bắt đầu giao?

Nếu một đơn có ba kiện và dữ liệu được lưu thành ba dòng, đếm ba dòng như ba đơn có thể làm sai tỷ lệ lớp. Nếu một đơn giao nhiều lần, phải xác định nhãn gắn với **đơn cuối cùng**, từng lần giao hay từng kiện. Không có định nghĩa đơn vị và nhãn ổn định thì các tỷ lệ thống kê chưa có ý nghĩa.

### 1.2. Định nghĩa nhãn phải nhất quán

Ví dụ này giả định thời hạn giao được ghi nhận khi chấp nhận đơn, và `late = 1` nếu thời điểm giao hoàn tất vượt thời hạn đó. Cần xử lý riêng:

- Đơn bị hủy trước khi giao: có thuộc phạm vi dự đoán giao trễ không?
- Đơn chưa hoàn tất: nhãn đang **chưa biết**, không được mặc định là đúng giờ.
- Thời hạn giao thay đổi: dùng thời hạn ban đầu hay thời hạn đã điều chỉnh, và thay đổi xảy ra trước hay sau thời điểm dự đoán?
- Dữ liệu giờ: dùng múi giờ nào, có sai lệch đồng hồ hay không?
- Giao một phần: nhãn theo kiện, theo đơn hay theo cam kết với khách?

**Nhãn thiếu không phải một lớp âm.** Nếu loại các đơn chưa hoàn tất khỏi dữ liệu, hãy ghi rõ số lượng và lý do; nếu việc chưa hoàn tất liên quan đến nguy cơ trễ, loại bỏ tùy tiện có thể làm sai phân bố.

### 1.3. Mất cân bằng lớp và đại diện nhóm là hai câu hỏi riêng

| Câu hỏi | Điều cần kiểm tra | Ví dụ |
| --- | --- | --- |
| Lớp mục tiêu có mất cân bằng không? | Tỷ lệ giữa các giá trị của nhãn | 900 đơn đúng giờ, 100 đơn trễ |
| Nhóm có đại diện không? | Cơ cấu nhóm trong mẫu so với quần thể triển khai | Mẫu có 10% đơn ở miền Trung nhưng hệ thống phục vụ 15% |
| Lớp có phân bố khác nhau giữa nhóm không? | Tỷ lệ nhãn trong từng nhóm | Tỷ lệ trễ ở miền Trung cao hơn miền Bắc |
| Có đủ dữ liệu cho từng giao điểm không? | Số mẫu trong các nhóm kết hợp | Khu vực × loại dịch vụ × nhóm khách |

Một tập dữ liệu có thể **cân bằng nhãn nhưng thiếu đại diện nhóm**, hoặc có đủ nhóm nhưng lớp hiếm quá ít để đánh giá. Cần kiểm tra cả hai.

## 2. Ví dụ dữ liệu: 1.000 đơn hàng ở ba khu vực

Giả sử một tập dữ liệu lịch sử có 1.000 đơn đã hoàn tất và nhãn đã được xác minh:

| Khu vực | Đúng giờ (`late=0`) | Giao trễ (`late=1`) | Tổng đơn | Tỷ lệ trễ trong khu vực |
| --- | ---: | ---: | ---: | ---: |
| Miền Bắc | 665 | 35 | 700 | 5% |
| Miền Nam | 170 | 30 | 200 | 15% |
| Miền Trung | 65 | 35 | 100 | 35% |
| **Tổng** | **900** | **100** | **1.000** | **10%** |

### 2.1. Tỷ lệ lớp toàn bộ dữ liệu

Tỷ lệ lớp được tính bằng số mẫu của lớp chia tổng số mẫu:

\[
P(\text{đúng giờ})=\frac{900}{1000}=90\%,
\qquad
P(\text{giao trễ})=\frac{100}{1000}=10\%.
\]

Lớp giao trễ là lớp thiểu số. Tỷ lệ mất cân bằng (*imbalance ratio*) giữa lớp đa số và thiểu số:

\[
IR=\frac{n_{\text{majority}}}{n_{\text{minority}}}
=\frac{900}{100}=9.
\]

Có thể mô tả tập này là **mất cân bằng 9:1**. Tỷ lệ 9:1 không tự động có nghĩa mô hình không thể học được; mức độ nghiêm trọng còn phụ thuộc số mẫu tuyệt đối, độ khó phân biệt, chi phí sai và dữ liệu có đại diện hay không.

### 2.2. Tỷ lệ lớp trong từng khu vực

| Khu vực | Tỷ lệ đúng giờ | Tỷ lệ giao trễ | Số đơn trễ |
| --- | ---: | ---: | ---: |
| Miền Bắc | 95% | 5% | 35 |
| Miền Nam | 85% | 15% | 30 |
| Miền Trung | 65% | 35% | 35 |

Tỷ lệ trễ chung là 10%, nhưng **không đại diện cho tỷ lệ trễ của mọi khu vực**. Nếu chỉ xem tỷ lệ toàn tập, nhóm phát triển có thể bỏ qua sự khác biệt quan trọng giữa các khu vực.

### 2.3. Thành phần của mỗi lớp theo khu vực

Một cách đọc khác là hỏi: “Trong toàn bộ đơn trễ, mỗi khu vực đóng góp bao nhiêu phần trăm?”

| Khu vực | Tỷ trọng trong 900 đơn đúng giờ | Tỷ trọng trong 100 đơn trễ |
| --- | ---: | ---: |
| Miền Bắc | \(665/900 \approx 73,89\%\) | \(35/100=35\%\) |
| Miền Nam | \(170/900 \approx 18,89\%\) | \(30/100=30\%\) |
| Miền Trung | \(65/900 \approx 7,22\%\) | \(35/100=35\%\) |

Đừng nhầm hai mẫu số:

- **Tỷ lệ trễ trong miền Trung** là \(35/100=35\%\).
- **Tỷ trọng miền Trung trong toàn bộ đơn trễ** cũng là \(35/100=35\%\), tình cờ bằng nhau trong ví dụ này.
- **Tỷ trọng miền Trung trong toàn bộ đơn** là \(100/1000=10\%\).

Ba con số trả lời ba câu hỏi khác nhau. Khi báo cáo EDA, luôn ghi rõ mẫu số của phần trăm.

## 3. Kiểm tra mất cân bằng lớp bằng pandas

### 3.1. Đọc dữ liệu và kiểm tra nhãn

Ví dụ dưới đây giả định tệp `orders.csv` có một dòng cho mỗi đơn đã đủ điều kiện gán nhãn và chứa các cột `order_id`, `late`, `region`. Chạy bằng Python với pandas (`pip install pandas` nếu môi trường chưa có).

~~~python
import pandas as pd

df = pd.read_csv("orders.csv")
target = "late"

required = {"order_id", "late", "region"}
missing_columns = required - set(df.columns)
if missing_columns:
    raise ValueError(f"Thiếu cột: {sorted(missing_columns)}")

print("Kích thước:", df.shape)
print("Mã đơn trùng:", df["order_id"].duplicated().sum())
print("Nhãn thiếu:", df[target].isna().sum())
print("Giá trị nhãn:", df[target].value_counts(dropna=False).to_dict())
~~~

Nếu `order_id` phải duy nhất, cần xử lý bản ghi trùng theo quy tắc nghiệp vụ trước khi đếm. Không tự động giữ dòng đầu tiên nếu các dòng có thể là cập nhật hoặc các kiện khác nhau. Nếu nhãn thiếu, báo cáo riêng số lượng và lý do; không đổi `NaN` thành 0 chỉ để làm cho bảng đếm đủ.

### 3.2. Đếm số lượng và tỷ lệ lớp

~~~python
class_count = df[target].value_counts(dropna=False).rename("count")
class_share = (
    df[target].value_counts(normalize=True, dropna=False)
    .rename("share")
)
class_summary = pd.concat([class_count, class_share], axis=1)
class_summary["percent"] = 100 * class_summary["share"]
print(class_summary)
~~~

`value_counts()` mặc định sắp theo số lượng giảm dần; `normalize=True` trả tỷ lệ. Nếu nhãn được mã hóa 0/1, hãy gắn nhãn dễ hiểu trong báo cáo (ví dụ 0 = đúng giờ, 1 = giao trễ), tránh để người đọc phải đoán lớp nào là lớp cần quan tâm.

Tỷ lệ mất cân bằng:

~~~python
counts = df[target].value_counts()
if len(counts) < 2:
    raise ValueError("Cần ít nhất hai lớp để tính tỷ lệ mất cân bằng")

imbalance_ratio = counts.max() / counts.min()
print("Imbalance ratio:", imbalance_ratio)
~~~

Đoạn mã trên giả định chỉ có các lớp hợp lệ và không còn nhãn thiếu. Với bài toán nhiều lớp, có thể tính tỷ lệ lớn nhất/nhỏ nhất, nhưng vẫn cần xem **từng lớp**, không chỉ một con số tổng hợp.

### 3.3. Lập bảng chéo giữa khu vực và lớp

~~~python
cross = pd.crosstab(df["region"], df[target], dropna=False)

# Tỷ lệ lớp bên trong từng khu vực: mỗi hàng cộng thành 100%.
within_region = cross.div(cross.sum(axis=1), axis=0)

# Thành phần khu vực bên trong từng lớp: mỗi cột cộng thành 100%.
within_class = cross.div(cross.sum(axis=0), axis=1)

print("Số lượng theo khu vực và lớp:")
print(cross)
print("Tỷ lệ lớp trong mỗi khu vực:")
print((100 * within_region).round(1))
print("Tỷ trọng khu vực trong mỗi lớp:")
print((100 * within_class).round(1))
~~~

Hai bảng tỷ lệ rất hữu ích nhưng không thể thay thế bảng số lượng. Một nhóm có tỷ lệ giao trễ 50% từ **2 đơn** không có độ chắc chắn tương đương nhóm có cùng tỷ lệ từ **2.000 đơn**.

## 4. Kiểm tra mức độ đại diện của từng nhóm

### 4.1. Đại diện so với quần thể nào?

Không thể kết luận một tập dữ liệu “đại diện” chỉ từ phân bố nội bộ của nó. Cần biết **quần thể mục tiêu** mà mô hình sẽ phục vụ:

- Tất cả đơn trong một quốc gia, một vùng hay một mạng lưới kho?
- Khách mới, khách cũ hay tất cả khách?
- Một tháng cao điểm, một năm hay các điều kiện vận hành tương lai?
- Mọi loại dịch vụ hay chỉ dịch vụ giao tiêu chuẩn?

Trong ví dụ, giả sử báo cáo vận hành độc lập cho biết cơ cấu khu vực của **quần thể triển khai dự kiến** là:

| Khu vực | Tỷ trọng trong mẫu lịch sử | Tỷ trọng trong quần thể triển khai giả định |
| --- | ---: | ---: |
| Miền Bắc | 70% | 60% |
| Miền Nam | 20% | 25% |
| Miền Trung | 10% | 15% |

So sánh cho thấy mẫu lịch sử **lấy nhiều đơn miền Bắc hơn tỷ trọng dự kiến**, đồng thời miền Nam và miền Trung ít hơn. Đây là dấu hiệu cần xem xét khi đánh giá khả năng khái quát hóa.

### 4.2. Tính chênh lệch cơ cấu bằng pandas

~~~python
sample_share = df["region"].value_counts(normalize=True, dropna=False)

# Tỷ trọng quần thể triển khai giả định, phải thay bằng số liệu đã xác minh.
population_share = pd.Series({
    "Miền Bắc": 0.60,
    "Miền Nam": 0.25,
    "Miền Trung": 0.15,
})

representativeness = pd.concat(
    [
        sample_share.rename("sample_share"),
        population_share.rename("population_share"),
    ],
    axis=1,
).fillna(0)

representativeness["gap_percentage_points"] = (
    100
    * (
        representativeness["sample_share"]
        - representativeness["population_share"]
    )
)
print((100 * representativeness[["sample_share", "population_share"]]).round(1))
print(representativeness["gap_percentage_points"].round(1))
~~~

Kết quả dự kiến:

| Khu vực | Mẫu | Quần thể | Chênh lệch |
| --- | ---: | ---: | ---: |
| Miền Bắc | 70% | 60% | +10 điểm phần trăm |
| Miền Nam | 20% | 25% | −5 điểm phần trăm |
| Miền Trung | 10% | 15% | −5 điểm phần trăm |

**Điểm phần trăm** khác với phần trăm thay đổi tương đối. Chênh lệch 70% − 60% là **10 điểm phần trăm**; không phải “mẫu nhiều hơn 10%” theo mọi cách tính.

Nếu tỷ trọng quần thể không có nguồn đáng tin, chỉ nên báo cáo phân bố mẫu và nói rõ **chưa có cơ sở kết luận tính đại diện**. Không được tự lấy chính tỷ trọng mẫu làm “chuẩn quần thể”.

Nếu mẫu được lấy theo thiết kế phân tầng và các mẫu **bên trong từng nhóm** vẫn đại diện cho nhóm đó, có thể cân nhắc trọng số hậu phân tầng:

\[
w_g=\frac{P_{\text{quần thể}}(g)}{P_{\text{mẫu}}(g)}.
\]

Trong ví dụ, tỷ trọng miền Trung của quần thể là 15% và trong mẫu là 10%, nên trọng số tương đối là \(0{,}15/0{,}10=1{,}5\). Trọng số này chỉ hiệu chỉnh cơ cấu nhóm theo giả định đã nêu; nó **không sửa được** sai lệch bên trong nhóm, nhãn sai hoặc nhóm hoàn toàn vắng mặt. Phải dùng đúng trọng số cho mục tiêu ước lượng/đánh giá và nêu rõ thiết kế lấy mẫu.

### 4.3. Kiểm tra nhiều chiều, không chỉ khu vực

Một tập dữ liệu có thể đủ đại diện khi xem từng biến riêng nhưng thiếu ở các tổ hợp:

- Khu vực × loại dịch vụ.
- Khu vực × mùa/tháng.
- Nhóm khách hàng × kênh đặt hàng.
- Loại thiết bị × phiên bản ứng dụng.
- Khu vực × loại dịch vụ × nhóm khách hàng.

Ví dụ, mẫu có 100 đơn miền Trung nhưng chỉ 2 đơn giao nhanh. Nếu mô hình cần dự đoán cho đơn giao nhanh ở miền Trung, tổng 100 đơn không chứng minh có đủ dữ liệu cho nhóm đó.

~~~python
intersection = pd.crosstab(
    [df["region"], df["service_type"]],
    df[target],
    dropna=False,
)
print(intersection)

# Đếm số mẫu ở từng giao điểm để phát hiện ô quá ít.
group_size = df.groupby(
    ["region", "service_type"],
    dropna=False,
).size().rename("sample_count")
print(group_size.sort_values())
~~~

Khi có nhiều chiều, số ô giao nhau tăng nhanh và nhiều ô có thể rất nhỏ. Không nên tự động gộp nhóm chỉ để làm bảng đẹp hơn: cần xác định việc gộp có ý nghĩa nghiệp vụ, có làm mất khác biệt quan trọng và có được phép hay không.

### 4.4. Đại diện còn liên quan tới đặc trưng và thời gian

Tỷ lệ khu vực giống nhau chưa đủ chứng minh hai tập có cùng phân bố:

- Quãng đường dự kiến có thể dài hơn trong mẫu so với quần thể triển khai.
- Đơn vào mùa mưa có thể ít xuất hiện trong dữ liệu lịch sử.
- Một số kho mới hoặc nhóm khách mới có thể hoàn toàn vắng mặt.
- Quy trình vận hành thay đổi có thể làm mối quan hệ giữa đặc trưng và nhãn khác đi.

Vì vậy, kiểm tra thêm phân bố của **đặc trưng đầu vào** theo nhóm và theo thời gian: histogram/quantile cho biến số, tỷ lệ cho biến phân loại, giá trị thiếu, ngoại lệ và các nhóm chưa từng thấy. Với biến số, có thể so sánh trung vị, khoảng tứ phân vị và biểu đồ phân bố; với biến phân loại, so tỷ lệ từng giá trị. Không có một chỉ số đơn lẻ chứng minh được mọi mặt của tính đại diện.

## 5. Vì sao accuracy có thể gây hiểu lầm?

Giả sử một mô hình baseline dự đoán **mọi đơn đều đúng giờ** trên tập có 900 đơn đúng giờ và 100 đơn trễ.

Confusion matrix, với hàng là nhãn thật và cột là dự đoán:

| Nhãn thật \ Dự đoán | Đúng giờ | Giao trễ |
| --- | ---: | ---: |
| Đúng giờ | 900 (TN) | 0 (FP) |
| Giao trễ | 100 (FN) | 0 (TP) |

Accuracy:

\[
\operatorname{Accuracy}
=\frac{TP+TN}{TP+TN+FP+FN}
=\frac{0+900}{1000}=90\%.
\]

Mô hình đạt 90% nhưng **recall của lớp giao trễ bằng 0%**. Nó bỏ sót tất cả đơn trễ.

### 5.1. Các chỉ số cần xem cùng nhau

Với lớp dương là **giao trễ**:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

\[
F1=2\cdot
\frac{\operatorname{Precision}\cdot\operatorname{Recall}}
{\operatorname{Precision}+\operatorname{Recall}}.
\]

- **Precision:** trong các đơn bị cảnh báo trễ, bao nhiêu đơn thực sự trễ?
- **Recall:** trong các đơn thực sự trễ, mô hình phát hiện được bao nhiêu?
- **F1:** trung bình điều hòa precision và recall; thấp nếu một trong hai thấp.
- **Balanced accuracy:** trung bình recall của từng lớp; hữu ích khi kích thước lớp khác nhau.
- **Macro F1:** tính F1 từng lớp rồi lấy trung bình không trọng số, để lớp nhỏ có tiếng nói ngang lớp lớn.
- **Weighted F1:** trung bình F1 theo tỷ trọng số mẫu; lớp lớn có ảnh hưởng nhiều hơn.

Trong baseline luôn dự đoán đúng giờ, precision và recall của lớp trễ đều bằng 0 theo quy ước `zero_division=0`; F1 lớp trễ bằng 0. Recall lớp đúng giờ là 1, nên balanced accuracy:

\[
\operatorname{BalancedAccuracy}=\frac{1+0}{2}=0{,}5.
\]

F1 lớp đúng giờ:

\[
F1_{\text{đúng giờ}}
=\frac{2(0{,}9)(1)}{0{,}9+1}
\approx0{,}9474.
\]

Macro F1 xấp xỉ \((0{,}9474+0)/2=0{,}4737\). Các chỉ số này cho thấy rõ hạn chế mà accuracy 90% che giấu.

### 5.2. ROC-AUC và PR-AUC

- **ROC-AUC** đo khả năng xếp hạng một mẫu dương cao hơn một mẫu âm qua nhiều ngưỡng và không trực tiếp phụ thuộc vào tỷ lệ lớp như precision. Tuy vậy, khi số mẫu âm rất lớn, một tỷ lệ dương tính giả nhỏ vẫn có thể tạo ra nhiều cảnh báo sai; ROC-AUC không trực tiếp cho biết precision ở prevalence triển khai.
- **Precision–Recall curve** tập trung vào chất lượng phát hiện lớp dương. **Average Precision (AP)** thường được dùng như một tóm tắt của đường PR; trong bài toán lớp dương hiếm, nó thường phản ánh rõ hơn trade-off giữa precision và recall.
- Với bộ phân loại không có khả năng phân biệt và dự đoán điểm số ngẫu nhiên, mức AP tham chiếu thường gần **tỷ lệ lớp dương**. Trong ví dụ, prevalence của lớp trễ là 10%; hãy dùng baseline phù hợp khi diễn giải AP.
- **Không tính ROC-AUC hoặc AP chỉ từ nhãn dự đoán cứng** nếu mục tiêu là đánh giá đường cong theo ngưỡng; cần điểm số liên tục hoặc xác suất dự đoán.

Không có chỉ số nào tự quyết định mô hình tốt. Nếu bỏ sót một đơn trễ gây tổn thất lớn hơn nhiều so với cảnh báo nhầm, nhóm có thể ưu tiên recall; nếu cảnh báo sai làm gián đoạn vận hành, precision cũng quan trọng.

### 5.3. Ví dụ mã đánh giá bằng scikit-learn

Đoạn mã sau giả định đã có `y_test`, `y_pred` và `y_score`, trong đó `y_score` là xác suất/điểm liên tục của lớp `late=1`:

~~~python
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    roc_auc_score,
)

print(confusion_matrix(y_test, y_pred, labels=[0, 1]))
print(classification_report(
    y_test,
    y_pred,
    labels=[0, 1],
    target_names=["Đúng giờ", "Giao trễ"],
    zero_division=0,
))

print("Accuracy:", accuracy_score(y_test, y_pred))
print("Balanced accuracy:", balanced_accuracy_score(y_test, y_pred))

if len(set(y_test)) == 2:
    print("ROC-AUC:", roc_auc_score(y_test, y_score))
    print("Average precision:", average_precision_score(y_test, y_score))
else:
    print("Không tính ROC-AUC/AP: tập đánh giá chỉ có một lớp.")
~~~

Khi đánh giá nhiều lớp, cần dùng phiên bản metric phù hợp (ví dụ `average="macro"` hoặc `average="weighted"` cho F1; ROC-AUC đa lớp cần cấu hình chiến lược và xác suất theo lớp). Luôn ghi rõ **positive label**, thứ tự lớp và cách tính trung bình.

## 6. Đánh giá mô hình theo từng nhóm

Một chỉ số chung có thể che khuất việc mô hình hoạt động tốt ở nhóm lớn nhưng yếu ở nhóm nhỏ. Cần báo cáo cả:

1. **Số mẫu mỗi nhóm** và số mẫu mỗi lớp trong nhóm.
2. Precision, recall, F1, balanced accuracy hoặc chỉ số phù hợp cho từng nhóm.
3. Tỷ lệ dương tính giả (*false positive rate*) và âm tính giả (*false negative rate*) khi phù hợp.
4. Khoảng bất định hoặc ít nhất cảnh báo về cỡ mẫu nhỏ.
5. Các nhóm không có mẫu hoặc chỉ có một lớp: đánh dấu **không đủ dữ liệu để tính/chưa thể kết luận**, không điền 0 như thể đã đo được.

### 6.1. Mã đánh giá theo khu vực

~~~python
from sklearn.metrics import (
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
)

# eval_df phải chứa nhãn thật, dự đoán và nhóm của cùng một tập test.
eval_df = pd.DataFrame({
    "region": region_test,
    "y_true": y_test,
    "y_pred": y_pred,
})

rows = []
for region, part in eval_df.groupby("region", dropna=False):
    rows.append({
        "region": region,
        "n": len(part),
        "late_true": int((part["y_true"] == 1).sum()),
        "late_recall": recall_score(
            part["y_true"], part["y_pred"],
            pos_label=1, zero_division=0,
        ),
        "late_precision": precision_score(
            part["y_true"], part["y_pred"],
            pos_label=1, zero_division=0,
        ),
        "macro_f1": f1_score(
            part["y_true"], part["y_pred"],
            labels=[0, 1], average="macro", zero_division=0,
        ),
        "balanced_accuracy": balanced_accuracy_score(
            part["y_true"], part["y_pred"],
        ) if part["y_true"].nunique() == 2 else float("nan"),
    })

group_metrics = pd.DataFrame(rows)
print(group_metrics.sort_values("n"))
~~~

Đoạn mã minh họa cách nhóm; trong báo cáo thực, cần bổ sung khoảng tin cậy và quy tắc xử lý nhóm thiếu một lớp. `zero_division=0` làm cho precision/recall không xác định trả về 0 để chương trình chạy được, **không có nghĩa hiệu năng thật ở nhóm đó bằng 0**. Nếu nhóm không có ca dương thật, recall không xác định; phải đánh dấu rõ thay vì diễn giải số 0 như một phép đo.

### 6.2. Mất cân bằng trong từng nhóm

Từ bảng ví dụ:

- Miền Bắc có 35 ca trễ trong 700 đơn.
- Miền Nam có 30 ca trễ trong 200 đơn.
- Miền Trung có 35 ca trễ trong 100 đơn.

Nếu chỉ báo cáo số ca trễ, miền Bắc và miền Trung đều có 35 ca; nếu chỉ báo cáo tỷ lệ trễ, miền Trung cao nhất. Cả **số lượng** và **tỷ lệ** đều cần thiết.

Một nhóm có số mẫu nhỏ làm chỉ số dao động mạnh. Ví dụ, nếu tập test miền Trung có 7 ca trễ và mô hình bỏ sót 2 ca, recall là \(5/7\approx71{,}4\%\). Chỉ một ca được phát hiện thêm đã làm recall thành \(6/7\approx85{,}7\%\), tăng hơn 14 điểm phần trăm. Vì vậy, đừng xếp hạng nhóm dựa trên chênh lệch nhỏ mà bỏ qua cỡ mẫu.

### 6.3. Khoảng tin cậy và độ bất định

Với tỷ lệ nhị thức \(\hat p=x/n\), sai số chuẩn xấp xỉ:

\[
SE(\hat p)=\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Đây là công thức gần đúng; khi \(n\) nhỏ hoặc tỷ lệ gần 0/1, khoảng Wald đơn giản có thể hoạt động kém. **Khoảng Wilson** hoặc bootstrap thường phù hợp hơn trong các trường hợp cần báo cáo độ bất định. Với recall/precision theo nhóm, bootstrap nên tôn trọng cấu trúc lấy mẫu (ví dụ lấy mẫu theo khách hàng/chuyến nếu các dòng phụ thuộc).

Không nên đưa ra kết luận chắc chắn cho nhóm chỉ có vài ca dương. Nếu dữ liệu không đủ, hãy ghi **chưa đủ bằng chứng**, bổ sung dữ liệu hoặc thiết kế đánh giá phù hợp.

### 6.4. Chênh lệch chỉ số không tự giải thích nguyên nhân

Nếu recall miền Trung thấp hơn miền Bắc, điều đó chưa chứng minh mô hình phân biệt đối xử hoặc khu vực là nguyên nhân. Có thể do:

- Ít mẫu ở một loại dịch vụ hoặc một mùa.
- Nhãn giao trễ được ghi nhận không đồng nhất giữa kho.
- Quãng đường, thời tiết hoặc quy trình giao khác nhau.
- Ngưỡng cảnh báo chưa phù hợp với chi phí nghiệp vụ.
- Một nhóm có cỡ mẫu nhỏ nên ước lượng rất bất định.

Cần phân tích theo nhóm giao nhau, kiểm tra chất lượng nhãn, phân bố đặc trưng và quy trình vận hành trước khi giải thích. Đánh giá công bằng còn phụ thuộc mục tiêu, bối cảnh, quy định và các chỉ số phù hợp; không thể kết luận chỉ từ một bảng tỷ lệ.

## 7. Chia dữ liệu để giữ được thông tin cần đánh giá

### 7.1. Stratified split không phải giải pháp cho mọi vấn đề

Với dữ liệu độc lập và phân phối tương đối ổn định, chia phân tầng theo nhãn (*stratified split*) giúp giữ tỷ lệ lớp gần nhau giữa train và test:

~~~python
from sklearn.model_selection import train_test_split

train_df, test_df = train_test_split(
    df,
    test_size=0.2,
    random_state=42,
    stratify=df["late"],
)
~~~

Trong ví dụ 1.000 đơn, test 20% có kỳ vọng khoảng **180 đơn đúng giờ và 20 đơn trễ** nếu phân tầng hoạt động đúng. Đây là kỳ vọng tỷ lệ theo mẫu; nó không bảo đảm mọi nhóm khu vực hoặc mọi tổ hợp khu vực × dịch vụ cũng có đủ số ca.

Nếu một nhóm có rất ít ca trễ, chia phân tầng toàn cục vẫn có thể tạo tập test mà nhóm đó chỉ có một hoặc không có ca trễ. Cần kiểm tra bảng chéo **sau khi chia**, không chỉ tin vào tham số `stratify`.

### 7.2. Khi cần tách theo thời gian

Nếu mô hình được dùng để dự đoán đơn tương lai, tách ngẫu nhiên có thể đưa đơn tháng sau vào train và đơn tháng trước vào test. Điều này tạo đánh giá lạc quan hoặc không phản ánh triển khai.

Một cách chia theo thời gian:

~~~python
df = df.sort_values("ordered_at")
cutoff = int(len(df) * 0.8)
train_df = df.iloc[:cutoff].copy()
test_df = df.iloc[cutoff:].copy()

assert train_df["ordered_at"].max() <= test_df["ordered_at"].min()
~~~

Đây là minh họa chia theo thứ tự; thực tế cần dùng **mốc thời gian nghiệp vụ**, khoảng trễ gán nhãn và khoảng cách giữa train/test nếu nhãn của các đơn gần nhau có phụ thuộc. Tập test cần đủ nhãn đã hoàn tất để đánh giá.

### 7.3. Khi các dòng thuộc cùng khách hàng hoặc chuyến giao

Nếu nhiều đơn của cùng một khách hàng, tài xế hoặc chuyến giao xuất hiện ở cả train và test, mô hình có thể học dấu hiệu riêng của thực thể thay vì quy luật tổng quát. Khi mục tiêu là đánh giá trên **khách hàng/tài xế mới**, cần tách theo nhóm thực thể; không để một nhóm xuất hiện ở cả hai tập.

| Mục tiêu đánh giá | Cách chia nên cân nhắc |
| --- | --- |
| Dự đoán mẫu mới cùng phân phối, độc lập | Stratified random split |
| Dự đoán giai đoạn tương lai | Temporal split |
| Dự đoán khách hàng/tài xế mới | Group split |
| Dự đoán tương lai cho thực thể mới | Kết hợp điều kiện thời gian và nhóm |

Không có cách chia duy nhất phù hợp mọi bài toán. Cách chia phải mô phỏng đúng **đối tượng và thời điểm mà mô hình sẽ gặp khi triển khai**.

## 8. Xử lý mất cân bằng: lựa chọn và giới hạn

Trước khi lấy mẫu lại, hãy xác nhận rằng mất cân bằng thực sự làm giảm hiệu quả theo mục tiêu. Nếu lớp hiếm có mẫu đủ đa dạng và mô hình vẫn phát hiện tốt, không nhất thiết phải cân bằng tỷ lệ thành 50:50.

### 8.1. Class weight hoặc cost-sensitive learning

Với phân loại nhị phân, có thể gán trọng số lớn hơn cho lớp thiểu số trong hàm mất mát. Một quy tắc phổ biến cho `class_weight="balanced"` là:

\[
w_k=\frac{N}{K\,n_k},
\]

trong đó \(N\) là tổng mẫu, \(K\) là số lớp, \(n_k\) là số mẫu lớp \(k\).

Với 1.000 đơn, hai lớp:

\[
w_{\text{đúng giờ}}=\frac{1000}{2\times900}\approx0{,}556,
\qquad
w_{\text{giao trễ}}=\frac{1000}{2\times100}=5.
\]

Trọng số lớp trễ lớn hơn nhằm làm sai sót ở lớp này có ảnh hưởng đáng kể hơn tới hàm mất mát. **Class weight không tạo thêm thông tin mới** và không khắc phục việc một khu vực hoặc một loại tình huống hoàn toàn vắng mặt trong dữ liệu.

### 8.2. Oversampling và undersampling

| Phương pháp | Cách làm | Rủi ro/cần kiểm tra |
| --- | --- | --- |
| Random oversampling | Lấy lặp mẫu lớp thiểu số trong train | Dễ quá khớp vào các bản ghi bị lặp |
| Random undersampling | Bỏ bớt mẫu lớp đa số trong train | Mất thông tin về sự đa dạng lớp đa số |
| SMOTE | Nội suy mẫu mới từ các láng giềng của lớp thiểu số | Mẫu tổng hợp có thể không hợp lệ về nghiệp vụ, đặc biệt với biến phân loại hoặc dữ liệu có cấu trúc |
| Class weighting | Thay trọng số lỗi của lớp | Cần kiểm tra hiệu chuẩn xác suất và ngưỡng sau huấn luyện |

**Nguyên tắc quan trọng:** mọi thao tác lấy mẫu lại chỉ thực hiện trên **tập train** và bên trong pipeline của từng fold khi cross-validation. Không oversample/SMOTE trước khi chia train/test; nếu làm vậy, bản sao hoặc điểm tổng hợp gần nhau có thể rò rỉ sang test.

Giữ nguyên phân bố tự nhiên của **validation/test** nếu muốn đo hiệu năng trong quần thể triển khai. Nếu test được lấy mẫu theo thiết kế khác, phải ghi rõ và cân nhắc trọng số đánh giá để phản ánh quần thể mục tiêu.

### 8.3. Điều chỉnh ngưỡng dự đoán

Mô hình thường trả xác suất \(P(late=1\mid x)\). Ngưỡng 0,5 chỉ là lựa chọn mặc định, không phải quy tắc bắt buộc. Nếu chi phí bỏ sót đơn trễ cao, có thể giảm ngưỡng để tăng recall, nhưng precision thường giảm và số cảnh báo tăng.

Chọn ngưỡng bằng **validation** theo chi phí nghiệp vụ đã xác định; không chọn ngưỡng dựa trên test cuối. Sau khi thay đổi tỷ lệ lớp trong train bằng oversampling hoặc undersampling, xác suất dự đoán có thể không còn được hiệu chuẩn theo prevalence triển khai; cần kiểm tra calibration trên dữ liệu có phân bố phù hợp.

### 8.4. Không phải cứ cân bằng là tốt hơn

- Tỷ lệ lớp tự nhiên có thể phản ánh đúng rủi ro thực tế; thay đổi nó làm thay đổi bài toán học.
- Dữ liệu tổng hợp không thể thay thế việc thu thập các tình huống thật đang thiếu.
- Nếu nhãn sai, tăng trọng số lớp hiếm có thể khuếch đại lỗi gán nhãn.
- Nếu một nhóm không xuất hiện trong train, class weight không giúp mô hình học đặc trưng của nhóm đó.
- Nếu mô hình đạt recall cao nhưng phát ra quá nhiều cảnh báo, cần đánh giá chi phí vận hành chứ không chỉ nhìn một chỉ số.

## 9. Quy trình EDA có thể tái sử dụng

~~~mermaid
flowchart TD
    A["Xác định đơn vị quan sát, nhãn và thời điểm dự đoán"] --> B["Kiểm tra thiếu nhãn, trùng lặp và chất lượng dữ liệu"]
    B --> C["Đếm số lượng và tỷ lệ từng lớp"]
    C --> D["Lập bảng chéo lớp theo nhóm và nhóm giao nhau"]
    D --> E["So sánh cơ cấu mẫu với quần thể triển khai"]
    E --> F["Kiểm tra phân bố đặc trưng và thời gian"]
    F --> G["Chọn cách chia train/validation/test phù hợp"]
    G --> H["Đánh giá metric chung và theo từng nhóm"]
    H --> I["Quyết định thu thập thêm, class weight, sampling hoặc đổi ngưỡng"]
~~~

### 9.1. Checklist trước khi kết luận

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng nên lưu |
| --- | --- | --- |
| Đơn vị quan sát | Một dòng có đúng là một mẫu độc lập theo mục tiêu không? | Định nghĩa grain và khóa |
| Nhãn | Nhãn có định nghĩa rõ, đủ trưởng thành và nhất quán không? | Quy tắc gán nhãn, số nhãn thiếu |
| Mất cân bằng | Số lượng, tỷ lệ và IR của từng lớp là bao nhiêu? | Bảng đếm và tỷ lệ |
| Đại diện nhóm | Cơ cấu nhóm có gần quần thể triển khai không? | Nguồn và mốc thời gian của tỷ trọng quần thể |
| Giao điểm nhóm | Có nhóm kết hợp nào thiếu hoặc quá ít mẫu không? | Bảng chéo và số mẫu từng ô |
| Đặc trưng | Phân bố đầu vào có thay đổi theo nhóm/khoảng thời gian không? | Thống kê, biểu đồ, kiểm tra drift |
| Chia tập | Có rò rỉ theo thời gian hoặc thực thể không? | Quy tắc split, mã định danh nhóm |
| Metric | Có recall/precision/F1 theo lớp và nhóm không? | Confusion matrix, báo cáo metric |
| Bất định | Nhóm nhỏ có đủ mẫu để kết luận không? | Cỡ mẫu, khoảng tin cậy |
| Xử lý | Sampling/weight/threshold có chỉ fit trên train/validation không? | Cấu hình pipeline và ngưỡng được chọn |

### 9.2. Mẫu báo cáo EDA

Một kết luận ngắn nhưng có thể kiểm tra nên nêu:

1. **Phạm vi:** số đơn, khoảng thời gian, định nghĩa nhãn và tỷ lệ nhãn thiếu.
2. **Mất cân bằng:** số lượng từng lớp, prevalence, imbalance ratio.
3. **Nhóm:** phân bố khu vực/loại dịch vụ/nhóm khách và so sánh với nguồn quần thể.
4. **Khác biệt:** tỷ lệ nhãn và đặc trưng trong từng nhóm, kèm cỡ mẫu.
5. **Giới hạn:** nhóm nào ít mẫu, nhãn nào chưa chắc, dữ liệu nào không đại diện.
6. **Hành động:** thu thập bổ sung, điều chỉnh cách chia, dùng class weight/sampling, hoặc thay đổi phạm vi triển khai.

Ví dụ kết luận từ dữ liệu giả định:

> Tập lịch sử có 1.000 đơn, trong đó 100 đơn trễ (10%), tỷ lệ mất cân bằng 9:1. Miền Bắc chiếm 70% mẫu, cao hơn tỷ trọng 60% trong quần thể triển khai giả định; miền Nam và miền Trung mỗi nhóm thấp hơn 5 điểm phần trăm. Tỷ lệ trễ lần lượt là 5%, 15% và 35%, nhưng số đơn miền Trung chỉ có 100 nên cần xem bất định khi đánh giá theo nhóm. Trước khi chọn cách lấy mẫu lại, cần xác minh nhãn, kiểm tra nhóm giao nhau và đánh giá trên tập test có phân bố phù hợp với mục tiêu triển khai.

Kết luận này **không khẳng định** chênh lệch tỷ lệ trễ do khu vực gây ra, cũng không tuyên bố dữ liệu chắc chắn đại diện. Nó nêu đúng bằng chứng, giả định và bước cần xác minh.

## 10. Bài tập tự luyện

Hãy dùng bảng dữ liệu giả định ở mục 2. Phần gợi ý bên dưới tách riêng để người học tự tính trước.

### Bài 1 — Tính mất cân bằng lớp

a. Tính tỷ lệ đúng giờ và giao trễ trên toàn tập.

b. Tính imbalance ratio.

c. Nếu mô hình luôn dự đoán đúng giờ, accuracy bằng bao nhiêu và recall của lớp giao trễ bằng bao nhiêu?

### Bài 2 — Đọc phân bố theo nhóm

a. Tính tỷ lệ trễ ở từng khu vực.

b. Tính tỷ trọng miền Trung trong toàn bộ mẫu và trong lớp giao trễ.

c. Vì sao chỉ báo cáo số ca trễ theo khu vực có thể dẫn tới nhận định sai?

### Bài 3 — Kiểm tra tính đại diện

Quần thể triển khai giả định có cơ cấu miền Bắc 60%, miền Nam 25%, miền Trung 15%.

a. Tính chênh lệch điểm phần trăm giữa mẫu và quần thể cho từng khu vực.

b. Nhóm nào đang được lấy mẫu nhiều hơn tỷ trọng quần thể? Nhóm nào bị thiếu?

c. Nếu không có số liệu quần thể đáng tin cậy, có thể kết luận mẫu đại diện không? Giải thích.

### Bài 4 — Chọn metric và cách chia

Một mô hình có accuracy 92%, nhưng recall lớp trễ chỉ 30%. Dữ liệu có nhiều đơn của cùng một khách hàng và được ghi theo thời gian.

a. Vì sao accuracy chưa đủ?

b. Nêu cách chia train/test phù hợp nếu mục tiêu là dự đoán đơn tương lai của khách hàng mới.

c. Vì sao stratify theo nhãn vẫn chưa giải quyết hết rủi ro?

### Bài 5 — Chọn biện pháp xử lý

Nhóm phát triển đề xuất SMOTE trên toàn bộ dữ liệu rồi mới chia train/test để “giữ cân bằng ở mọi tập”.

a. Chỉ ra rủi ro của cách làm này.

b. Đề xuất thứ tự thao tác an toàn hơn.

c. Nêu một tình huống mà class weight có thể hữu ích và một vấn đề mà class weight không giải quyết được.

### Gợi ý tự đối chiếu

**Bài 1.** a. Đúng giờ \(900/1000=90\%\); giao trễ \(100/1000=10\%\). b. \(IR=900/100=9\), tức 9:1. c. Accuracy 90%; recall giao trễ 0% vì không phát hiện ca trễ nào.

**Bài 2.** a. Miền Bắc \(35/700=5\%\); miền Nam \(30/200=15\%\); miền Trung \(35/100=35\%\). b. Miền Trung chiếm \(100/1000=10\%\) toàn mẫu và \(35/100=35\%\) trong lớp trễ. c. Miền Bắc và miền Trung cùng có 35 ca trễ nhưng quy mô mẫu khác nhau; phải xem cả số lượng và tỷ lệ trong nhóm.

**Bài 3.** a. Miền Bắc \(70\%-60\%=+10\) điểm phần trăm; miền Nam \(20\%-25\%=-5\); miền Trung \(10\%-15\%=-5\). b. Miền Bắc nhiều hơn tỷ trọng quần thể; hai miền Nam và Trung thấp hơn. c. Không; cần có phân bố quần thể từ nguồn độc lập và đáng tin để so sánh.

**Bài 4.** a. Accuracy có thể cao do lớp đúng giờ chiếm đa số, trong khi recall 30% cho thấy bỏ sót nhiều đơn trễ. b. Cân nhắc tách theo thời gian và đồng thời giữ khách hàng không giao nhau giữa train/test nếu mục tiêu là khách hàng mới; phải xác định rõ mốc thời gian và nhóm. c. Stratify chỉ giữ tỷ lệ nhãn gần nhau, không ngăn cùng khách hàng hoặc các quan sát tương quan xuất hiện ở cả hai tập, cũng không mô phỏng tương lai.

**Bài 5.** a. SMOTE trước khi chia có thể tạo các điểm tổng hợp gần hoặc phụ thuộc vào mẫu sau này nằm trong test, gây rò rỉ và đánh giá lạc quan; test cũng không còn prevalence tự nhiên. b. Chia dữ liệu theo mục tiêu đánh giá trước; đặt SMOTE trong pipeline chỉ fit trên train/fold train; giữ validation/test nguyên trạng hoặc dùng trọng số đánh giá đã giải thích. c. Class weight hữu ích khi mô hình bỏ sót lớp hiếm và chi phí lỗi lớp này cao; nó không tạo dữ liệu cho một nhóm hoàn toàn vắng mặt hoặc sửa nhãn sai.

## Tổng kết

Kiểm tra mất cân bằng lớp cần bắt đầu từ **định nghĩa đơn vị quan sát, nhãn và thời điểm chốt nhãn**. Hãy đếm cả số lượng và tỷ lệ, tính mức mất cân bằng, rồi phân tích phân bố lớp theo khu vực, thời gian và nhóm giao nhau. Mức độ đại diện chỉ có thể được đánh giá khi biết **quần thể triển khai mục tiêu** và có nguồn dữ liệu đáng tin để so sánh. Khi huấn luyện, không dựa riêng vào accuracy; hãy xem precision, recall, F1, balanced accuracy, PR-AUC và hiệu năng theo nhóm cùng cỡ mẫu. Cuối cùng, chia dữ liệu đúng với tình huống triển khai, giữ test tự nhiên và chỉ xử lý mất cân bằng trong train. Một báo cáo EDA tốt phải nói rõ cả điều dữ liệu cho thấy lẫn điều **chưa đủ bằng chứng để kết luận**.
