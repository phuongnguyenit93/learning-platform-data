# Xây dựng baseline bằng luật nghiệp vụ hoặc phương pháp đơn giản

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **baseline** là gì, vì sao phải thiết lập baseline trước khi chọn mô hình phức tạp và thế nào là một phép so sánh công bằng.
2. Chuyển yêu cầu nghiệp vụ thành đầu vào, đầu ra, thời điểm dự đoán, phạm vi dữ liệu và thước đo để baseline có thể đánh giá được.
3. Tạo ba loại baseline phổ biến: **dự đoán hằng số**, **luật nghiệp vụ (heuristic)** và **mô hình thống kê/học máy đơn giản**.
4. Tính và diễn giải các chỉ số đánh giá, phân tích lỗi, chi phí và ràng buộc vận hành; phát hiện lỗi **rò rỉ dữ liệu (data leakage)**.
5. Xác định khi nào nên giữ giải pháp đơn giản, khi nào có đủ bằng chứng để chuyển sang mô hình khác.

Trong module **AI_MACHINE_LEARNING**, việc chọn hướng **tìm kiếm, suy luận hay học máy** phải bắt đầu từ cách mô hình hóa bài toán thực tế. Sau đó mới đến chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và đánh giá khả năng khái quát hóa. Baseline là điểm tựa để thực hiện các bước ấy có căn cứ.

## 1. Baseline là gì và giải quyết vấn đề nào?

**Baseline (mốc so sánh ban đầu)** là một cách giải tương đối đơn giản, có thể tái lập, được đánh giá bằng **cùng dữ liệu và tiêu chí** với các giải pháp tiếp theo. Baseline trả lời câu hỏi:

> Nếu chưa dùng một mô hình phức tạp, chúng ta đã giải quyết bài toán tốt đến mức nào?

Baseline **không nhất thiết** phải dùng máy học. Nó có thể là một quy định nghiệp vụ, một công thức, dự đoán theo số đông, trung bình/ trung vị, một thuật toán tìm kiếm đơn giản hoặc một mô hình học máy dễ giải thích.

Ví dụ, khi cần dự đoán ai có nguy cơ không tiếp tục học, đội sản phẩm có thể bắt đầu bằng luật **“cảnh báo khi đã không học ít nhất 3 ngày”**, trước khi xây dựng hồi quy logistic hay mạng nơ-ron. Nếu một mô hình phức tạp chỉ đạt kết quả tương tự luật này nhưng tốn thêm nhiều chi phí, chưa có lý do chắc chắn để triển khai nó.

Baseline có bốn vai trò:

- **Kiểm tra phát biểu bài toán:** muốn tính độ chính xác phải xác định được dự đoán điều gì, tại thời điểm nào và biết đáp án đúng từ đâu.
- **Đặt mức chất lượng tối thiểu:** một mô hình mới phải được so sánh với giải pháp đơn giản và khả thi nhất hiện có.
- **Phát hiện lỗi đánh giá:** nếu mô hình phức tạp đạt điểm phi lý hoặc chỉ giỏi trên dữ liệu huấn luyện, phải kiểm tra tách tập, nhãn và đặc trưng.
- **Thấy rõ chi phí – lợi ích:** nâng chất lượng dự đoán có thể không đáng nếu phải đánh đổi bằng độ trễ, khó giải thích, bảo trì hoặc rủi ro vận hành.

Đừng nhầm **baseline** với **mục tiêu cần đạt**. Baseline là mốc hiện tại hoặc phương án khởi đầu; mục tiêu kinh doanh là ngưỡng yêu cầu độc lập, chẳng hạn “phát hiện ít nhất 80% học viên cần hỗ trợ trong giới hạn 20 cuộc gọi/ngày”. Baseline chưa đạt mục tiêu vẫn hữu ích vì cho biết phải cải thiện ở đâu.

## 2. Mô hình hóa đúng trước khi viết một dòng luật

Xét tình huống xuyên suốt: một nền tảng học trực tuyến muốn **phát hiện học viên có khả năng không phát sinh hoạt động học tập trong 7 ngày tiếp theo**, để đội chăm sóc cân nhắc hỗ trợ sớm.

### 2.1. Định nghĩa một dự đoán có thể kiểm tra

Giả sử tại cuối mỗi ngày \(t\), hệ thống cần chấm điểm những người học còn đăng ký khóa học và chưa hoàn thành khóa. Một quan sát tương ứng với cặp **(học viên, ngày chốt \(t\))**.

| Thành phần | Định nghĩa cho ví dụ |
|---|---|
| Đối tượng | Học viên còn tham gia khóa, chưa hoàn thành tại ngày \(t\) |
| Thời điểm dự đoán | Cuối ngày \(t\), trước khi biết hoạt động các ngày tiếp theo |
| Đầu vào khả dụng | Số ngày kể từ lần học gần nhất; bài nộp quá hạn; tỷ lệ hoàn thành, hoạt động và thay đổi tiến độ **tính đến \(t\)** |
| Đầu ra | Nhãn \(y \in \{0,1\}\) hoặc điểm nguy cơ, với 1 là có nguy cơ ngừng hoạt động |
| Nhãn thực tế | \(y=1\) nếu **không có hoạt động học tập có ý nghĩa** từ \(t+1\) đến hết \(t+7\); \(y=0\) nếu có ít nhất một hoạt động trong khoảng đó |
| Hành động dự kiến | Đưa người học cần xem xét vào danh sách hỗ trợ, có tính đến năng lực nhân sự |

“Hoạt động học tập có ý nghĩa” phải được quy định trước: ví dụ mở nội dung học trong thời gian tối thiểu hoặc hoàn thành một bài tập; một lần tải trang do bot hay làm mới trình duyệt không nhất thiết được tính. Định nghĩa này là **quy ước nghiệp vụ của ví dụ**, không phải tiêu chuẩn chung cho mọi nền tảng.

**Phân biệt tên gọi:** nhãn trên đo **không hoạt động trong 7 ngày tới**, không chứng minh một người đã “bỏ học vĩnh viễn”. Nếu nghiệp vụ thực sự quan tâm việc hủy khóa hay bỏ học chính thức, cần định nghĩa lại nhãn, thời gian quan sát và tập người học phù hợp.

### 2.2. Khóa ranh giới thời gian và dữ liệu

Không dùng dữ liệu phát sinh sau ngày \(t\) làm đặc trưng, kể cả khi bảng dữ liệu lịch sử có sẵn tất cả các cột. Ví dụ:

- **Hợp lệ:** số buổi học trong 14 ngày tính đến \(t\), số bài chưa nộp tính đến \(t\), số ngày không hoạt động tính đến \(t\).
- **Không hợp lệ:** số lần truy cập từ \(t+1\) đến \(t+7\), ngày người học bỏ học chính thức được ghi nhận trong tương lai, nhãn do nhân viên gắn sau can thiệp nếu nhãn ấy chưa tồn tại tại \(t\).

Nếu đoán cho ngày \(t\) thì phải có **đủ 7 ngày tương lai** mới biết nhãn; quan sát chưa kết thúc cửa sổ này không được tùy tiện coi là \(y=0\). Người học vừa hoàn thành khóa nên được loại khỏi tập tại ngày chốt theo quy tắc đã nêu; thay đổi quy tắc chọn mẫu sau khi xem kết quả có thể làm sai lệch đánh giá.

### 2.3. Xác định lỗi nào tốn kém hơn

Với nhãn “không hoạt động trong 7 ngày tới”:

- **Dương tính thật (TP):** dự đoán có nguy cơ, thực tế không hoạt động.
- **Dương tính giả (FP):** dự đoán có nguy cơ, thực tế vẫn hoạt động; có thể làm đội hỗ trợ liên hệ không cần thiết.
- **Âm tính giả (FN):** dự đoán không có nguy cơ nhưng thực tế ngừng hoạt động; bỏ lỡ cơ hội hỗ trợ.
- **Âm tính thật (TN):** dự đoán không có nguy cơ và thực tế vẫn hoạt động.

Hãy hỏi người phụ trách nghiệp vụ: chi phí của một FP/FN là gì? Danh sách mỗi ngày có thể chứa bao nhiêu học viên? Chỉ số **accuracy** liệu có phản ánh mục tiêu? Những câu trả lời này ảnh hưởng đến baseline và cách so sánh các mô hình sau đó.

## 3. Ba tầng baseline nên cân nhắc

### 3.1. Tầng 0 — Dự đoán hằng số hoặc thống kê rất đơn giản

Với bài toán phân loại, baseline tối thiểu thường là dự đoán **lớp chiếm đa số trong dữ liệu huấn luyện**. Nếu 75% quan sát của tập huấn luyện có nhãn 0, baseline này luôn trả 0.

Ví dụ:

~~~python
from collections import Counter

def fit_majority_baseline(train_labels):
    if not train_labels:
        raise ValueError("Cần có dữ liệu huấn luyện")
    counts = Counter(train_labels)
    # Nếu đồng hạng, ưu tiên lớp 0 để có kết quả xác định.
    return max(sorted(counts), key=lambda label: counts[label])

majority_label = fit_majority_baseline([0, 1, 0, 0, 1, 0])
predictions = [majority_label] * 3
print(predictions)  # [0, 0, 0]
~~~

Baseline này không chứng tỏ hệ thống có khả năng tìm ra người cần hỗ trợ. Nó chỉ kiểm tra xem mô hình khác có thực sự học được thông tin tốt hơn việc lặp lại lớp phổ biến hay không. Với lớp nguy cơ hiếm, accuracy của phương án “luôn 0” có thể rất cao trong khi **recall cho lớp 1 bằng 0**.

Trong các bài toán khác, baseline thống kê có thể là:

| Dạng bài toán | Baseline đơn giản | Đo lường ví dụ |
|---|---|---|
Phân loại nhị phân/đa lớp | Lớp đa số; luật nếu–thì đơn giản | Precision, recall, F1, ma trận nhầm lẫn |
Hồi quy: dự đoán thời gian hoàn thành bài | Trung vị nhãn huấn luyện nếu dùng MAE; trung bình nếu dùng MSE | MAE, RMSE |
Chuỗi thời gian: dự báo số lượt học ngày mai | Giá trị gần nhất; cùng thứ của tuần trước nếu có tính mùa vụ | MAE, RMSE theo thời gian |
Xếp hạng học viên cần hỗ trợ | Sắp theo số ngày không học, giảm dần | Precision@K, Recall@K hoặc lợi ích tại hạn mức K |
Tìm đường học theo ràng buộc | Thuật toán tìm kiếm cơ bản hợp lệ như BFS cho đồ thị không trọng số | Tính hợp lệ, chi phí đường đi, số trạng thái duyệt, thời gian |
Suy luận nghiệp vụ | Bộ luật điều kiện tiên quyết đang áp dụng | Độ bao phủ, tỷ lệ vi phạm quy tắc, chi phí xử lý ngoại lệ |

Một baseline có thể rất đơn giản nhưng vẫn phải **phù hợp bài toán**. Ví dụ, BFS chỉ tìm đường ít cạnh nhất trong đồ thị không trọng số; khi mỗi bài học có chi phí thời gian khác nhau và muốn tối thiểu hóa tổng thời gian, cần một thuật toán phù hợp với trọng số không âm như Dijkstra.

### 3.2. Tầng 1 — Luật nghiệp vụ hoặc heuristic

**Luật nghiệp vụ** là điều kiện được đặt ra vì có cơ sở vận hành rõ ràng: “học viên có từ 2 bài quá hạn thì chuyển danh sách hỗ trợ”; **heuristic** là mẹo gần đúng dễ triển khai và kiểm chứng: “ưu tiên người không học từ 3 ngày trở lên”. Cả hai có thể viết bằng điều kiện tường minh, nhưng heuristic không nên bị hiểu nhầm là một quy định bắt buộc.

Ví dụ, định nghĩa baseline:

\[
\hat y_{\text{rule}} =
\begin{cases}
1, & \text{nếu days\_inactive} \ge 3\\
1, & \text{hoặc overdue\_assignments} \ge 2\\
0, & \text{còn lại}
\end{cases}
\]

~~~python
def predict_risk_by_rule(days_inactive: int,
                         overdue_assignments: int) -> int:
    if days_inactive < 0 or overdue_assignments < 0:
        raise ValueError("Các số đếm không được âm")
    return int(days_inactive >= 3 or overdue_assignments >= 2)

print(predict_risk_by_rule(4, 0))  # 1: đã không học 4 ngày
print(predict_risk_by_rule(1, 2))  # 1: có 2 bài quá hạn
print(predict_risk_by_rule(1, 0))  # 0
~~~

Hai ngưỡng **3 ngày** và **2 bài** là **giả định để minh họa**, không phải sự thật rút ra từ dữ liệu. Để xây dựng baseline cho sản phẩm thật, hãy ghi lý do chọn ngưỡng, người xác nhận quy định, phiên bản và ngày bắt đầu áp dụng.

Với dữ liệu thiếu, cần thống nhất chính sách ngay trong đặc tả. Nếu không biết số ngày kể từ lần học gần nhất do lỗi thu thập sự kiện, đừng mặc định nó bằng 0 để kết luận “vừa học”; có thể gắn cờ **cần kiểm tra**. Giá trị 0 thật và giá trị không quan sát được là hai trạng thái khác nhau.

**Điểm mạnh của luật:** dễ tái lập, có thể giải thích bằng lý do cụ thể, nhanh, chi phí thấp, làm rõ ngoại lệ. **Điểm yếu:** ngưỡng cố định có thể bỏ sót học viên vừa giảm đột ngột mức độ học; ngoại lệ tăng dần dẫn đến khó bảo trì; luật không tự điều chỉnh khi hành vi thay đổi.

### 3.3. Tầng 2 — Mô hình học máy cổ điển đơn giản

Sau baseline hằng số và luật, có thể thử **hồi quy logistic** hoặc **cây quyết định có giới hạn độ sâu** để xem dữ liệu có mang thêm thông tin hữu ích hay không.

Với hồi quy logistic:

\[
p(y=1 \mid x)=\sigma(w^\top x+b)
=\frac{1}{1+e^{-(w^\top x+b)}}
\]

Trong đó \(x\) là vector đặc trưng có tại thời điểm chấm điểm, còn \(w,b\) được **học từ tập huấn luyện**. Xác suất dự đoán được chuyển thành quyết định thông qua ngưỡng \(\tau\), ví dụ \(\hat y=1\) nếu \(p\ge\tau\). Ngưỡng 0,5 không phải lúc nào cũng tối ưu; cần cân nhắc chi phí FP/FN và số người đội hỗ trợ có thể xử lý.

Một ví dụ API, giả sử đã tách các bảng theo đúng thời gian và có ba cột đặc trưng hợp lệ:

~~~python
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

features = [
    "days_inactive",
    "overdue_assignments",
    "completed_lessons_last_7d",
]

# train_df, validation_df, test_df đã được tách theo thời gian.
# Mỗi bảng có các cột features và cột nhãn "inactive_next_7d".
model = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LogisticRegression(max_iter=1000),
)
model.fit(train_df[features], train_df["inactive_next_7d"])

# Tính điểm validation để chọn ngưỡng. Chỉ đánh giá test sau khi chốt.
val_scores = model.predict_proba(validation_df[features])[:, 1]
~~~

Các bước điền giá trị thiếu, chuẩn hóa và học tham số nằm trong pipeline nên chỉ **fit trên tập train** khi gọi \`fit\`. Đây là phép so sánh học máy đơn giản; không có lý do mặc định chuyển thẳng sang học sâu khi dữ liệu chỉ là các trường đếm dạng bảng.

**Điều kiện công bằng:** các baseline cần dự đoán cùng nhãn và đánh giá trên cùng quan sát. Mô hình ML không được sử dụng các đặc trưng phát sinh sau ngày \(t\), trong khi luật chỉ được phép xem dữ liệu cũ. Nếu hai phương án dùng lượng thông tin khác nhau, cần mô tả rõ để giải thích chênh lệch kết quả.

## 4. Thiết kế phép đo để so sánh công bằng

### 4.1. Train, validation, test và tránh chọn theo test

~~~mermaid
flowchart TD
    A["Chốt nhãn, thời điểm dự đoán và chỉ số"] --> B["Tách dữ liệu theo thiết kế triển khai"]
    B --> C["Train: thống kê nền, học tham số"]
    C --> D["Validation: kiểm tra ngưỡng và chọn phương án"]
    D --> E["Khóa luật, mô hình và tiêu chí"]
    E --> F["Test chưa dùng: đánh giá cuối"]
    F --> G["Phân tích lỗi và quyết định triển khai"]
~~~

Một cách chia khả thi khi dự đoán tương lai là dùng **các khoảng thời gian chốt mẫu liên tiếp** cho train, validation và test. Cần chú ý:

1. **Cửa sổ nhãn dài 7 ngày:** bảo đảm nhãn của mẫu train đã quan sát đủ trước khi hệ thống ra quyết định huấn luyện ở thời điểm tiếp theo. Nếu cần, tạo khoảng cách giữa các tập để tránh giao thoa cửa sổ nhãn và dữ liệu đầu vào.
2. **Nhiều mẫu trên cùng học viên:** các mẫu có thể phụ thuộc nhau. Nếu triển khai cho học viên hoàn toàn mới, nên đánh giá thêm cách chia theo học viên. Nếu triển khai cho học viên hiện hữu trong tương lai, chia theo thời gian thường thiết thực hơn; phải mô tả điều kiện của mình.
3. **Không fit trên test:** chọn từ vựng, trung vị để điền thiếu, chuẩn hóa, chọn đặc trưng hay chọn ngưỡng đều không được học từ test.
4. **Không đổi bài toán giữa chừng:** nếu chuyển từ dự đoán “không hoạt động” sang dự đoán “bỏ học chính thức”, cần định nghĩa lại nhãn và làm lại đánh giá.
5. **Dữ liệu chịu tác động của can thiệp:** khi một học viên nhận hỗ trợ, hành vi tương lai có thể thay đổi. Dữ liệu sau triển khai có thể không phản ánh kết quả nếu không can thiệp; cần chú ý điều này khi đánh giá giá trị nghiệp vụ.

Đối với **luật cố định do nghiệp vụ xác nhận**, không có tham số học từ train, nhưng vẫn phải **đo trên validation/test**. Nếu thử đi thử lại ngưỡng 2, 3, 4 ngày trên validation rồi chọn kết quả tốt nhất, ngưỡng ấy đã trở thành **siêu tham số được tinh chỉnh**; tuyệt đối không tiếp tục chỉnh theo test.

### 4.2. Các chỉ số cơ bản từ một ví dụ

Giả sử **tập kiểm thử minh họa gồm 100 quan sát độc lập để tính toán**, có 30 người thực tế không hoạt động và 70 người vẫn có hoạt động. Một baseline luật cho kết quả:

| Thực tế / Dự đoán | Dự đoán 1: cần xem xét | Dự đoán 0: không cảnh báo | Tổng |
|---|---:|---:|---:|
| Thực tế 1: không hoạt động | TP = 18 | FN = 12 | 30 |
| Thực tế 0: có hoạt động | FP = 14 | TN = 56 | 70 |
| **Tổng** | **32** | **68** | **100** |

Các con số chỉ để học cách tính, **không phải kết quả thực nghiệm của sản phẩm**.

Từ bảng trên:

\[
\begin{aligned}
\text{Accuracy} &= \frac{TP+TN}{TP+TN+FP+FN}
=\frac{18+56}{100}=74\%,\\
\text{Precision} &= \frac{TP}{TP+FP}
=\frac{18}{32}=56{,}25\%,\\
\text{Recall} &= \frac{TP}{TP+FN}
=\frac{18}{30}=60\%,\\
F_1 &= \frac{2TP}{2TP+FP+FN}
=\frac{36}{62}\approx58{,}06\%.
\end{aligned}
\]

Nếu luôn dự đoán lớp 0 (dự báo “vẫn hoạt động”) trên **chính bộ kiểm thử này**, ta được accuracy **70%** nhưng recall lớp nguy cơ là **0%**. Trong tình huống không có bất kỳ dự đoán dương tính nào, precision không xác định theo công thức TP/(TP+FP); khi báo cáo kỹ thuật có thể dùng quy ước \`zero_division=0\` và ghi rõ quy ước. Không thể đánh giá giải pháp chỉ bằng accuracy khi lớp cần phát hiện tương đối hiếm.

Mã kiểm tra các phép tính:

~~~python
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score
)

# Minh họa bằng đúng các đếm TP=18, FN=12, FP=14, TN=56.
y_true = [1] * 18 + [1] * 12 + [0] * 14 + [0] * 56
y_pred = [1] * 18 + [0] * 12 + [1] * 14 + [0] * 56

print(accuracy_score(y_true, y_pred))             # 0.74
print(precision_score(y_true, y_pred))            # 0.5625
print(recall_score(y_true, y_pred))               # 0.6
print(f1_score(y_true, y_pred))                   # ~0.580645
~~~

### 4.3. Đo chi phí sai sót và ràng buộc vận hành

Đôi khi **cùng một điểm F1** không nói hết giá trị kinh doanh. Có thể định nghĩa chi phí minh họa:

\[
C= c_{\mathrm{FN}}\cdot FN+c_{\mathrm{FP}}\cdot FP
\]

Với **chi phí giả định** \(c_{\mathrm{FN}}=3\) đơn vị cho một bỏ sót và \(c_{\mathrm{FP}}=1\) đơn vị cho một cảnh báo nhầm:

| Phương án trên cùng 100 mẫu | FN | FP | Chi phí giả định |
|---|---:|---:|---:|
| Luật ở trên | 12 | 14 | \(12\times3+14=50\) |
| Luôn dự đoán 0 | 30 | 0 | \(30\times3=90\) |
| Luôn dự đoán 1 | 0 | 70 | \(70\times1=70\) |

Theo **giả định cụ thể này**, luật có chi phí thấp hơn hai phương án hằng số. Nếu thay đổi tương quan chi phí FP/FN, thứ tự có thể thay đổi. Các con số chi phí cần do nghiệp vụ xác nhận và bổ sung chi phí triển khai, hạ tầng, vận hành, tác động của việc liên hệ học viên.

Nếu đội hỗ trợ chỉ có thể xử lý tối đa \(K=20\) trường hợp trong một ngày, cần đánh giá **Precision@20**, **Recall@20** hoặc số trường hợp phát hiện được khi chỉ giữ 20 điểm ưu tiên cao nhất **theo ngày**. Luật nhị phân ở trên tạo ra 32 dự đoán dương tính trong 100 trường hợp, nhưng chưa xác định cách xếp hạng những người cùng được cảnh báo. Đừng suy ra Precision@20 từ ma trận nhầm lẫn nếu chưa biết thứ tự ưu tiên và phân bố theo ngày.

### 4.4. Những chỉ số thường bị dùng sai

- **Accuracy:** dễ làm người xem tưởng mô hình tốt khi lớp cần phát hiện hiếm.
- **Precision và recall:** cần chọn lớp dương và quy ước xử lý mẫu không dự đoán dương tính; ngưỡng dự đoán làm hai chỉ số thay đổi.
- **ROC-AUC / PR-AUC:** dùng khi mô hình có điểm số liên tục; không thể suy ra đường cong đầy đủ từ duy nhất một nhãn nhị phân của luật.
- **Độ hiệu chuẩn xác suất:** điểm số 0,8 không mặc nhiên nghĩa là 80% trường hợp tương tự sẽ xảy ra; phải kiểm tra nếu dùng như xác suất.
- **Chỉ số offline:** có thể tốt nhưng không cải thiện được hành động thực tế, nhất là khi khả năng can thiệp, nguồn lực hoặc quy trình đã thay đổi.

## 5. Quy trình xây dựng baseline có thể lặp lại

Không cần bắt đầu bằng một nền tảng ML phức tạp. Một hồ sơ baseline tối thiểu có thể được thực hiện theo các bước sau.

### Bước 1 — Chốt mục tiêu và nhãn

Viết một câu đầy đủ: “Tại cuối ngày \(t\), dự đoán người học chưa hoàn thành khóa có phát sinh **0 hoạt động học tập có ý nghĩa** trong 7 ngày tiếp theo hay không, để hỗ trợ đội chăm sóc.”

Ghi rõ trường hợp ngoại lệ: nghỉ học có báo trước, khóa hoàn thành, sự cố không ghi nhận log, nhiều tài khoản đại diện cho một người. Xác định đối tượng nào nên được đánh giá, đối tượng nào cần loại trừ hợp lý.

### Bước 2 — Đặt một mốc rất đơn giản

Đo baseline dự đoán lớp đa số hoặc dự đoán điểm cố định. Ghi tỷ lệ từng lớp, không chỉ accuracy. Nếu nhãn dương chỉ xuất hiện ở 5% dữ liệu, phương án luôn đoán 0 đạt 95% accuracy nhưng không mang lại khả năng phát hiện nào.

### Bước 3 — Chuyển tri thức nghiệp vụ thành luật có phiên bản

Ví dụ:

~~~yaml
baseline_id: learner_inactivity_rule_v1
prediction_time: end_of_day_t
target: no_meaningful_activity_in_t_plus_1_to_t_plus_7
eligible_population: enrolled_and_not_completed_at_t
rule:
  any:
    - days_inactive_at_t_gte: 3
    - overdue_assignments_at_t_gte: 2
missing_data_action: manual_review
output:
  "1": prioritize_for_review
  "0": no_rule_alert
~~~

Đây là **mẫu cấu hình minh họa**, không nhất thiết là định dạng cấu hình có sẵn của hệ thống. Điểm chính là người khác phải có thể biết **quy tắc nào đã chạy, dùng dữ liệu nào, xử lý thiếu dữ liệu ra sao và quyết định có ý nghĩa gì**.

### Bước 4 — Chọn số liệu trên validation, báo cáo cuối trên test

Nên tạo một bảng theo cùng một khuôn:

| Mục báo cáo | Baseline lớp đa số | Luật nghiệp vụ | Mô hình đơn giản |
|---|---|---|---|
| Phiên bản | majority_v1 | learner_inactivity_rule_v1 | logistic_v1 |
| Đặc trưng được dùng | Không cần đặc trưng | Ngày không học, bài quá hạn | Các đặc trưng đã chốt, có tại \(t\) |
| Cách chọn tham số/ngưỡng | Thống kê từ train | Chuyên gia đặt hoặc chọn trên validation | Fit train, chọn ngưỡng trên validation |
| Tập đánh giá cuối | Cùng test | Cùng test | Cùng test |
| Precision / Recall / F1 | Báo cáo từ test | Báo cáo từ test | Báo cáo từ test |
| Số cảnh báo / năng lực xử lý | Báo cáo thực tế | Báo cáo thực tế | Báo cáo thực tế |
| Chi phí, độ trễ, giải thích | Báo cáo thực tế | Báo cáo thực tế | Báo cáo thực tế |

**Không điền số đo từ những thử nghiệm chưa chạy.** Bảng là khung báo cáo, các ô “Báo cáo từ test” chỉ được thay bằng số sau khi chạy trên tập đã khóa.

### Bước 5 — Phân tích trường hợp baseline sai

Với các mẫu **FN**, hãy hỏi:

- Người học nào mới giảm tần suất học dù chưa vắng đến 3 ngày?
- Người học hoạt động chủ yếu vào cuối tuần có bị nhận định sai vì cửa sổ đo ngắn?
- Có hệ thống ghi log nào ngừng hoạt động khiến dự đoán và nhãn bị lệch?

Với các mẫu **FP**, hãy hỏi:

- Học viên học theo đợt hoặc nghỉ có kế hoạch nên vẫn có thể học lại vào tuần tới?
- Trường “bài quá hạn” có cách tính khác nhau giữa khóa học?
- Các nhóm người học hoặc chương trình có lịch học khác nhau khiến ngưỡng không phù hợp?

Nên xem xét lỗi theo nhóm khóa học, thời điểm, thiết bị, điều kiện mạng hoặc các phân nhóm phù hợp và được phép sử dụng. Khi số mẫu trong nhóm ít, cần ghi rõ độ không chắc chắn thay vì khẳng định một kết luận rộng.

### Bước 6 — Đặt điều kiện để thay baseline

Chỉ thay baseline khi phương án mới chứng minh được **lợi ích phù hợp mục tiêu**:

- Cải thiện chỉ số quan trọng trên tập chưa dùng để tinh chỉnh, hoặc giảm chi phí quyết định tại cùng năng lực xử lý.
- Giữ được chất lượng khi thay đổi thời gian, nhóm học viên, khóa học và các điều kiện triển khai quan trọng.
- Đáp ứng yêu cầu độ trễ, giải thích, bảo mật dữ liệu, khả năng theo dõi và bảo trì.
- Có phương án xử lý lỗi, quay về baseline khi hệ thống phức tạp không khả dụng, và đo lường sau triển khai.

Nếu mô hình mới tăng vài điểm accuracy nhưng không cải thiện khả năng tìm đúng người cần hỗ trợ, chưa đủ căn cứ kết luận nó tốt hơn luật cũ.

## 6. Các bẫy thường gặp khi xây baseline

| Sai lầm | Tác động | Cách khắc phục |
|---|---|---|
Viết luật từ những mẫu đã xem trong **test** | Kết quả test bị tối ưu ngầm, không còn độc lập | Chốt hoặc tinh chỉnh luật trên train/validation; giữ test đến cuối |
Thay đổi nhãn giữa các phương án | So sánh hai bài toán khác nhau | Chốt định nghĩa nhãn, thời điểm dự đoán, mẫu hợp lệ trước |
Dùng thông tin từ tương lai | Điểm offline cao bất thường, triển khai không tái lập | Kiểm tra thời điểm sinh và thời điểm biết của từng cột |
Chọn accuracy khi lớp nguy cơ hiếm | Mô hình luôn đoán lớp phổ biến trông có vẻ tốt | Báo cáo confusion matrix, precision, recall, F1 và chi phí |
Đánh giá dự đoán ngày mai bằng cách trộn ngẫu nhiên tất cả ngày | Dữ liệu tương lai hoặc mẫu chồng lấn có thể lọt sang tập train | Ưu tiên chia theo thời gian, kiểm tra cửa sổ và học viên trùng |
Để thiếu dữ liệu tự động bằng 0 | Có thể tạo dự đoán sai và che lỗi ghi nhận | Tách trạng thái thiếu; có chính sách kiểm tra hoặc điền thiếu phù hợp |
Luật có quá nhiều ngoại lệ không quản lý phiên bản | Không biết kết quả xuất phát từ luật nào | Gắn ID, chủ sở hữu, ngày hiệu lực, lý do cập nhật, kiểm thử trường hợp biên |
So sánh điểm mô hình nhưng bỏ qua chi phí vận hành | Giải pháp tốt offline có thể không khả thi | Đưa latency, chi phí, khả năng giải thích, tải xử lý vào báo cáo |
Thử đi thử lại trên test | Đánh giá cuối không còn đáng tin | Chỉ dùng validation để lặp; test cuối cùng sau khi chốt phương án |

Một trường hợp cần đặc biệt lưu ý là **mất cân bằng lớp**. Khi chỉ vài phần trăm học viên thuộc nhóm cần hỗ trợ, baseline luôn đoán bình thường sẽ đạt accuracy cao, nhưng **không thực hiện mục tiêu phát hiện**. Hãy báo cáo **mức phổ biến của lớp dương (base rate)** và thước đo thích hợp ngay từ lúc mô hình hóa bài toán.

## 7. Vận dụng sang tìm kiếm và suy luận

Trong AI_MACHINE_LEARNING, không phải vấn đề nào cũng là dự đoán nhãn. Baseline cần đi theo bản chất bài toán:

**Tìm lộ trình học:** với đồ thị môn tiên quyết, baseline có thể là tìm một lộ trình hợp lệ đầu tiên theo thứ tự xác định. Sau đó so sánh thuật toán tối ưu hơn về **tính hợp lệ, tổng thời gian học, số trạng thái đã duyệt và độ trễ**. Nếu mọi cạnh có cùng chi phí, BFS là mốc phù hợp cho đường ít cạnh. Nếu chi phí khác nhau, cần dùng thuật toán đúng điều kiện của đồ thị.

**Suy luận điều kiện đăng ký môn:** baseline có thể là bộ luật hiện hành của nhà trường. So sánh giải pháp mới về **mức tuân thủ quy định, tính nhất quán, khả năng giải thích và số tình huống ngoại lệ**. Không vì có thể huấn luyện ML mà thay thế một điều kiện pháp lý hay quy định cứng.

**Dự báo lượng bài tập cần chấm:** với dữ liệu theo ngày, baseline “giữ nguyên giá trị hôm qua” hoặc “giá trị cùng thứ tuần trước” giúp kiểm tra liệu mô hình dự báo phức tạp có học được xu hướng và chu kỳ thực sự hay không. Chia tập theo thời gian, không để dữ liệu tương lai tham gia xử lý trước đánh giá.

**Xếp hạng phiếu hỗ trợ:** baseline có thể sắp các phiếu theo độ trễ hoặc số lần nhắc. Nếu nhân viên chỉ đọc được 50 phiếu đầu, hãy đo hiệu quả **trong 50 phiếu đó**, đồng thời kiểm soát các quy tắc ưu tiên bắt buộc.

## 8. Bài tập thực hành

### Bài tập A — Thiết kế baseline có thể đo

Một đội đào tạo có nhật ký học tập theo ngày và muốn gọi điện cho học viên có nguy cơ **không học trong 7 ngày tới**. Nhân viên chỉ có thể xử lý **20 cuộc gọi mỗi ngày**. Tại cuối ngày \(t\), dữ liệu có các trường:

- \`days_inactive\`: số ngày chưa ghi nhận hoạt động học tính đến \(t\).
- \`overdue_assignments\`: số bài quá hạn tính đến \(t\).
- \`completed_lessons_last_7d\`: số bài hoàn thành trong 7 ngày vừa qua, tính đến \(t\).
- \`activity_next_7d\`: số hoạt động từ \(t+1\) đến \(t+7\), **chỉ có trong dữ liệu dùng gán nhãn sau khi đủ thời gian**.

Yêu cầu:

1. Chọn nhãn \(y\), chỉ rõ trường nào không được dùng làm đặc trưng.
2. Viết baseline dự đoán lớp đa số, luật cảnh báo và một mô hình đơn giản để so sánh.
3. Đề xuất cách đánh giá khi giới hạn 20 cuộc gọi/ngày. Nêu cách phá hòa khi nhiều học viên cùng thỏa luật.
4. Nêu hai kiểu dữ liệu thiếu hoặc sai có thể khiến luật kết luận sai và cách xử lý.
5. Nêu tiêu chí thực tế để quyết định có thay luật bằng mô hình logistic hay không.

### Bài tập B — Tự tính và lựa chọn

Một tập kiểm thử có **200** phiếu hỗ trợ, gồm **40** phiếu thực sự cần ưu tiên. Luật đơn giản phát hiện đúng **28** phiếu cần ưu tiên nhưng đồng thời báo nhầm **24** phiếu thường. Giả sử chi phí bỏ sót là **4** đơn vị mỗi phiếu, chi phí báo nhầm là **1** đơn vị.

Hãy tự tính TP, FP, FN, TN; accuracy, precision, recall, F1; tổng chi phí của luật và baseline luôn dự đoán “phiếu thường”. Bạn có kết luận luật tốt hơn baseline hằng số theo mọi chỉ số không?

### Đáp án gợi ý để tự đối chiếu

**Bài tập A:**

- Nhãn \(y=1\) khi \`activity_next_7d == 0\` với các quan sát có đủ 7 ngày tương lai và đối tượng hợp lệ; không đưa \`activity_next_7d\` vào đặc trưng.
- Baseline hằng số dùng nhãn đa số của train; luật minh họa là \`days_inactive >= 3 or overdue_assignments >= 2\`; mô hình đơn giản có thể là hồi quy logistic với ba đặc trưng hợp lệ. Tinh chỉnh trên validation rồi đánh giá trên test.
- Nếu có điểm số, sắp theo điểm nguy cơ và lấy 20 người/ngày; nếu chỉ có luật nhị phân, cần quy định phá hòa cố định (ví dụ nhiều ngày không hoạt động hơn trước), đo **Precision@20** và **số học viên thực sự cần hỗ trợ trong top 20**, theo từng ngày.
- Nhật ký thiếu do lỗi đồng bộ hoặc bài quá hạn chưa cập nhật là hai nguồn sai phổ biến. Ghi nhận trạng thái thiếu, kiểm tra tính hợp lệ và tránh đồng nhất “thiếu” với “0”.
- Giữ nguyên điều kiện dữ liệu và chỉ số; chỉ thay khi logistic cải thiện hiệu quả quan trọng trong giới hạn 20 cuộc gọi, đồng thời chi phí và khả năng giải thích chấp nhận được.

**Bài tập B:**

\[
\begin{aligned}
TP &= 28,\quad FP=24,\\
FN &= 40-28=12,\quad TN=160-24=136.
\end{aligned}
\]

- Accuracy \(=(28+136)/200=82\%\).
- Precision \(=28/(28+24)\approx53{,}85\%\).
- Recall \(=28/40=70\%\).
- F1 \(=2\times28/(2\times28+24+12)=56/92\approx60{,}87\%\).
- Chi phí luật \(=4\times12+1\times24=72\) đơn vị.
- Baseline luôn đoán “phiếu thường” có accuracy \(=160/200=80\%\), recall lớp ưu tiên bằng 0, chi phí \(=4\times40=160\) đơn vị. **Luật tốt hơn theo accuracy và chi phí giả định này**, nhưng không có nghĩa luôn tốt hơn trên mọi tập dữ liệu, hay tốt hơn khi đổi đơn giá lỗi và năng lực xử lý.

## 9. Checklist trước khi công bố một baseline

1. **Bài toán rõ:** có đối tượng, đầu vào, nhãn/đầu ra, thời điểm và hành động sau dự đoán.
2. **Nguồn dữ liệu đúng:** mọi đặc trưng tồn tại tại thời điểm dự đoán, nhãn có thời gian quan sát hợp lệ.
3. **Cách tính tái lập:** luật hoặc thuật toán có phiên bản, ngưỡng rõ, xử lý dữ liệu thiếu và trường hợp biên.
4. **Mốc tối thiểu có ý nghĩa:** có phương án hằng số hoặc thống kê đơn giản, cùng với luật nghiệp vụ nếu phù hợp.
5. **So sánh công bằng:** dùng cùng tập kiểm thử độc lập, cùng định nghĩa nhãn và cùng giới hạn thông tin.
6. **Báo cáo đủ:** ma trận nhầm lẫn, thước đo theo mục tiêu, chi phí và năng lực xử lý.
7. **Phân tích lỗi:** biết baseline sai ở đâu và nhóm trường hợp nào cần được cải thiện.
8. **Có quyết định tiếp theo:** giữ luật, điều chỉnh quy trình hoặc thử mô hình học máy cổ điển dựa trên bằng chứng.

Baseline là một **giải pháp đơn giản nhưng kiểm chứng được**. Khi xây nó đúng cách, nhóm phát triển có thể trả lời cụ thể mô hình mới hơn được bao nhiêu, sai ở đâu, có khái quát hóa tới dữ liệu mới không và liệu lợi ích có xứng đáng với chi phí triển khai. Đó là nền tảng của việc mô hình hóa bài toán AI/ML có trách nhiệm.
