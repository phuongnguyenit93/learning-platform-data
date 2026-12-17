# Tiêu chí Gini, entropy và giảm sai số cho hồi quy

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với cây quyết định, chất lượng của mỗi lần chia nút ảnh hưởng trực tiếp đến cấu trúc cây và dự đoán ở các lá.

Ở bài toán **phân loại**, cây cần tạo ra các nhóm con có nhãn càng thuần khiết càng tốt. Gini và entropy là hai thước đo độ hỗn tạp thường dùng. Ở bài toán **hồi quy**, nhãn là một giá trị số; cây thường chọn phép chia làm giảm độ phân tán hoặc sai số của các giá trị mục tiêu trong các nút con.

Sau bài học, bạn có thể:

1. Giải thích độ hỗn tạp của một nút và cách tính Gini, entropy.
2. Tính mức giảm impurity bằng trung bình có trọng số của các nút con.
3. Phân biệt Gini, entropy và các criterion giảm sai số cho hồi quy.
4. Hiểu cách cây quyết định chọn ngưỡng chia cho đặc trưng số.
5. Dùng scikit-learn để huấn luyện, so sánh criterion và kiểm soát độ phức tạp của cây.
6. Tránh nhầm lẫn giữa mức giảm impurity trên train và chất lượng tổng quát hóa trên dữ liệu mới.

## 1. Nút cây và phép chia

### 1.1. Cây quyết định hoạt động như thế nào?

Cây quyết định phân hoạch không gian đặc trưng thành các vùng bằng một chuỗi câu hỏi. Mỗi nút trong kiểm tra một điều kiện, chẳng hạn `age <= 30`; mỗi nhánh biểu diễn kết quả của điều kiện; nút lá đưa ra dự đoán.

Trong phân loại, lá thường dự đoán lớp phổ biến nhất hoặc phân phối lớp tại lá. Trong hồi quy, lá thường dự đoán trung bình hoặc trung vị của các giá trị mục tiêu trong lá, tùy criterion.

Một phép chia tại nút t tạo ra hai hoặc nhiều nút con. Với phép chia nhị phân:

\[
D_t \longrightarrow D_L \cup D_R,\qquad
D_L\cap D_R=\varnothing.
\]

Ở đây \(D_t\) là tập mẫu tại nút cha, \(D_L\) và \(D_R\) là hai tập con trái và phải. Ta muốn các nút con hữu ích hơn nút cha theo mục tiêu học:

- Phân loại: nhãn trong mỗi nút con ít hỗn tạp hơn.
- Hồi quy: giá trị mục tiêu trong mỗi nút con ít phân tán hơn.

### 1.2. Độ không thuần khiết và mức giảm impurity

Gọi \(I(t)\) là độ không thuần khiết của nút t. Với một phép chia tạo các nút con \(t_1,\ldots,t_m\), impurity trung bình có trọng số sau chia là:

\[
I_{\text{children}}
=\sum_{j=1}^{m}\frac{N_j}{N_t}I(t_j),
\]

trong đó \(N_t\) là số mẫu ở nút cha và \(N_j\) là số mẫu ở nút con j. Trọng số phản ánh quy mô của từng nút con: nút chứa nhiều mẫu hơn đóng góp nhiều hơn vào impurity tổng.

Mức giảm impurity:

\[
\Delta I
=I(t)-\sum_{j=1}^{m}\frac{N_j}{N_t}I(t_j).
\]

Thuật toán tìm phép chia có \(\Delta I\) lớn nhất trong các ứng viên hợp lệ. Nếu mọi phép chia đều không làm giảm impurity, hoặc mức giảm không đạt ngưỡng tối thiểu, cây có thể dừng tại nút đó.

Đây là nguyên tắc chung. Công thức impurity cụ thể khác nhau giữa phân loại và hồi quy, và một số implementation có điều chỉnh cách tính theo sample weight.

## 2. Gini impurity cho phân loại

### 2.1. Công thức

Giả sử một nút có K lớp. Gọi \(p_k\) là tỷ lệ mẫu thuộc lớp k trong nút. Gini impurity được định nghĩa:

\[
G(t)=1-\sum_{k=1}^{K}p_k^2.
\]

Gini bằng 0 khi nút hoàn toàn thuần khiết, tức mọi mẫu cùng một lớp. Với K lớp có tỷ lệ bằng nhau, Gini đạt giá trị lớn nhất \(1-1/K\).

Một cách diễn giải trực quan: nếu chọn ngẫu nhiên hai mẫu theo phân phối lớp trong nút, Gini đo xác suất hai mẫu thuộc hai lớp khác nhau. Gini càng nhỏ thì nút càng thuần khiết.

### 2.2. Ví dụ tính Gini

Một nút có 10 mẫu: 6 mẫu lớp A và 4 mẫu lớp B. Khi đó:

\[
p_A=0{,}6,\qquad p_B=0{,}4.
\]

\[
G(t)=1-(0{,}6^2+0{,}4^2)
=1-(0{,}36+0{,}16)=0{,}48.
\]

Nếu nút có 10 mẫu lớp A và 0 mẫu lớp B:

\[
G(t)=1-(1^2+0^2)=0.
\]

Nút thứ hai thuần khiết hơn nút thứ nhất.

### 2.3. Gini gain khi chia nút

Giả sử nút cha có 20 mẫu, gồm 10 mẫu A và 10 mẫu B. Gini cha:

\[
G(t)=1-(0{,}5^2+0{,}5^2)=0{,}5.
\]

Một phép chia tạo hai nút con:

- Nút trái: 8 A, 2 B.
- Nút phải: 2 A, 8 B.

Mỗi nút con có Gini:

\[
G(t_L)=G(t_R)=1-(0{,}8^2+0{,}2^2)=0{,}32.
\]

Hai nút có cùng 10 mẫu, nên Gini sau chia có trọng số:

\[
G_{\text{children}}
=\frac{10}{20}(0{,}32)+\frac{10}{20}(0{,}32)=0{,}32.
\]

Gini gain:

\[
\Delta G=0{,}5-0{,}32=0{,}18.
\]

Phép chia làm giảm độ hỗn tạp 0,18. Một phép chia khác chỉ tạo ra nút con có phân phối lớp gần nút cha sẽ có Gini gain nhỏ hơn.

### 2.4. Ưu điểm và giới hạn

Gini thường có chi phí tính toán thấp vì chỉ cần bình phương và cộng các tỷ lệ lớp. Nó hoạt động tốt như criterion mặc định trong nhiều bài toán phân loại.

Gini không trực tiếp đo chi phí nghiệp vụ của từng loại sai lầm. Nếu bỏ sót lớp hiếm nguy hiểm hơn báo nhầm, cần xem thêm class weight, sample weight, metric theo lớp hoặc điều chỉnh ngưỡng quyết định. Chọn Gini không tự động giải quyết mất cân bằng lớp.

## 3. Entropy và information gain

### 3.1. Công thức entropy

Entropy đo mức bất định của phân phối lớp:

\[
H(t)=-\sum_{k=1}^{K}p_k\log_2(p_k).
\]

Quy ước \(0\log_2 0=0\), vì giới hạn của biểu thức khi p tiến về 0 bằng 0. Entropy bằng 0 khi nút chỉ chứa một lớp. Với K lớp cân bằng, entropy đạt tối đa \(\log_2 K\) bit.

Với hai lớp cân bằng:

\[
H(t)=-(0{,}5\log_2 0{,}5+0{,}5\log_2 0{,}5)=1.
\]

Với phân phối 90% và 10%:

\[
H(t)=-(0{,}9\log_2 0{,}9+0{,}1\log_2 0{,}1)
\approx0{,}469.
\]

Nút 90/10 có độ bất định thấp hơn nút 50/50.

### 3.2. Information gain

Entropy sau chia được tính bằng trung bình có trọng số:

\[
H_{\text{children}}
=\sum_{j=1}^{m}\frac{N_j}{N_t}H(t_j).
\]

Information gain là:

\[
IG=H(t)-H_{\text{children}}.
\]

Phép chia có information gain cao làm giảm nhiều bất định về nhãn. Với ví dụ 20 mẫu chia thành hai nút con 8/2 và 2/8, entropy mỗi nút con:

\[
H(0{,}8,0{,}2)\approx0{,}7219.
\]

Entropy cha là 1, nên:

\[
IG=1-\left(\frac{10}{20}0{,}7219+
\frac{10}{20}0{,}7219\right)
\approx0{,}2781.
\]

### 3.3. Entropy khác Gini như thế nào?

Hai tiêu chí đều đo độ hỗn tạp và thường chọn các phép chia tương tự nhau, nhưng công thức khác:

| Tiêu chí | Công thức | Đặc điểm |
|---|---|---|
| Gini | \(1-\sum p_k^2\) | Không dùng log; tính toán đơn giản |
| Entropy | \(-\sum p_k\log_2 p_k\) | Đo bất định theo lý thuyết thông tin |

Entropy nhạy hơn với những thay đổi ở các xác suất nhỏ trong một số vùng phân phối; Gini có thể ưu tiên cách chia khác ở một số tình huống. Không có quy tắc rằng entropy luôn tốt hơn Gini hoặc ngược lại. Chênh lệch thực tế thường phụ thuộc dữ liệu và cấu hình cây.

Vì log cơ số 2 và log tự nhiên chỉ khác nhau một hằng số dương, thứ tự các phép chia theo information gain không đổi nếu dùng nhất quán một cơ số. Giá trị số của entropy/gain sẽ được scale khác.

### 3.4. Information gain không phải accuracy gain

Information gain là mức giảm entropy trên tập tại nút đang xét, không phải mức tăng accuracy trên validation/test. Một phép chia có thể làm các nút con thuần khiết hơn trên train nhưng tạo ra nhánh rất nhỏ hoặc học theo nhiễu.

Vì vậy, tiêu chí chia nút là cơ chế xây cây; đánh giá tổng quát hóa vẫn cần dữ liệu validation/test và metric phù hợp.

## 4. Tiêu chí giảm sai số cho hồi quy

Trong hồi quy, mục tiêu \(y\) là số thực. Một nút có thể chứa các giá trị mục tiêu rất khác nhau; cây tìm phép chia làm các nhóm con đồng nhất hơn về giá trị y.

### 4.1. Squared error và phương sai

Với các giá trị mục tiêu \(y_1,\ldots,y_n\) trong một nút, dự đoán tối ưu theo bình phương sai số là trung bình:

\[
\bar y=\frac{1}{n}\sum_{i=1}^{n}y_i.
\]

Mean squared error (MSE) tại nút:

\[
MSE(t)=\frac{1}{n}\sum_{i=1}^{n}(y_i-\bar y)^2.
\]

Đây chính là phương sai thực nghiệm với cách chia cho n. Khi dùng squared error, cây chọn phép chia làm giảm trung bình có trọng số MSE của các nút con:

\[
\Delta MSE=MSE(t)-
\sum_{j=1}^{m}\frac{N_j}{N_t}MSE(t_j).
\]

Tương đương, có thể dùng tổng bình phương sai số:

\[
SSE(t)=\sum_{i\in t}(y_i-\bar y_t)^2,
\qquad
\Delta SSE=SSE(t)-\sum_j SSE(t_j).
\]

Vì \(MSE=SSE/N_t\), mức giảm MSE bằng mức giảm SSE chia cho số mẫu ở nút cha. Khi so sánh các candidate split tại cùng một nút, hai cách cho cùng thứ tự nếu dùng nhất quán.

### 4.2. Ví dụ tính mức giảm MSE

Nút cha có bốn giá trị mục tiêu:

\[
y=[2,4,6,8].
\]

Trung bình là:

\[
\bar y=(2+4+6+8)/4=5.
\]

MSE cha:

\[
MSE(t)=\frac{(2-5)^2+(4-5)^2+(6-5)^2+(8-5)^2}{4}
=\frac{20}{4}=5.
\]

Xét phép chia thành hai nút:

- Nút trái: [2, 4], trung bình 3, MSE = 1.
- Nút phải: [6, 8], trung bình 7, MSE = 1.

MSE sau chia:

\[
MSE_{\text{children}}=
\frac{2}{4}(1)+\frac{2}{4}(1)=1.
\]

Mức giảm:

\[
\Delta MSE=5-1=4.
\]

Theo SSE, cha có SSE = 20; mỗi nút con có SSE = 2; tổng SSE con = 4; giảm SSE = 16. Chia cho 4 mẫu, ta được mức giảm MSE = 4.

Phép chia gom các giá trị gần nhau vào cùng nút nên giảm độ phân tán đáng kể.

### 4.3. Absolute error và median

Nếu dùng mean absolute error (MAE), dự đoán tối ưu trong một nút là trung vị (median), vì trung vị tối thiểu hóa tổng độ lệch tuyệt đối:

\[
MAE(t)=\frac{1}{n}\sum_{i=1}^{n}|y_i-\tilde y|,
\]

trong đó \(\tilde y\) là trung vị của các giá trị mục tiêu trong nút.

Criterion absolute error có thể ít nhạy với ngoại lệ lớn hơn squared error. Đổi lại, việc tìm trung vị và tối ưu có thể tốn kém hơn; trong scikit-learn, criterion này có chi phí tính toán cao hơn squared_error ở nhiều tình huống.

### 4.4. Poisson deviance cho mục tiêu đếm

Với mục tiêu đếm không âm, chẳng hạn số sự cố hoặc số lượt xảy ra trong một khoảng thời gian, Poisson deviance có thể phù hợp nếu giả định phân phối và cách đo dữ liệu hợp lý.

Poisson criterion không đơn giản là MSE; nó dựa trên deviance của mô hình Poisson và yêu cầu mục tiêu không âm. Trong scikit-learn, `criterion="poisson"` của DecisionTreeRegressor yêu cầu y không âm và dự đoán ở lá dựa trên trung bình. Chỉ chọn criterion này khi mục tiêu có ý nghĩa đếm/tỷ lệ phù hợp, không chỉ vì y là số nguyên.

### 4.5. Chọn criterion hồi quy theo mục tiêu

| Criterion | Đặc trưng | Khi nên cân nhắc |
|---|---|---|
| squared_error | Giảm phương sai/MSE; lá dự đoán mean | Baseline phổ biến, phạt mạnh sai số lớn |
| friedman_mse | Biến thể đánh giá split liên quan tới Friedman | Thường dùng trong gradient boosting; có thể thử nếu estimator hỗ trợ |
| absolute_error | Giảm sai số tuyệt đối; lá dự đoán median | Khi muốn giảm ảnh hưởng của ngoại lệ |
| poisson | Giảm Poisson deviance | Mục tiêu đếm không âm, có cơ sở mô hình hóa phù hợp |

Không so sánh trực tiếp giá trị impurity của các criterion khác loại như thể cùng thang đo. Hãy so sánh hiệu năng dự đoán trên validation/test bằng MAE, RMSE, R² hoặc metric theo yêu cầu nghiệp vụ.

## 5. Tìm ngưỡng chia cho đặc trưng số

### 5.1. Các ngưỡng ứng viên

Với một đặc trưng số x, cây thường sắp xếp các giá trị khác nhau và xét ngưỡng nằm giữa hai giá trị liên tiếp. Nếu các giá trị phân biệt là:

\[
1,\ 3,\ 7,\ 10,
\]

các ngưỡng ứng viên có thể là 2, 5, 8,5. Mỗi ngưỡng chia mẫu thành hai nhóm, ví dụ x <= 5 và x > 5. Cây tính impurity hoặc sai số sau chia cho từng ngưỡng rồi chọn ngưỡng có mức giảm tốt nhất.

Trong dữ liệu lớn, xét mọi ngưỡng có thể tốn kém. Các implementation tối ưu bằng sắp xếp, cấu trúc dữ liệu và chiến lược tìm split; chi tiết phụ thuộc thư viện.

### 5.2. Ví dụ phân loại

Giả sử đặc trưng `age` có các mẫu:

| age | Nhãn |
|---:|---|
| 18 | Không mua |
| 21 | Không mua |
| 25 | Mua |
| 31 | Mua |
| 40 | Mua |
| 45 | Không mua |

Một số ngưỡng giữa các tuổi liên tiếp sẽ tạo các nhóm có phân phối nhãn khác nhau. Cây tính Gini gain hoặc information gain cho từng ngưỡng và chọn ngưỡng tốt nhất tại nút hiện tại. Không thể kết luận ngưỡng 30 luôn tốt nhất chỉ từ trực giác; phải tính impurity có trọng số.

### 5.3. Đặc trưng phân loại

Với biến phân loại, phép chia có thể nhóm các mức thành các tập con. Cách hỗ trợ trực tiếp category phụ thuộc thư viện và phiên bản. Trong nhiều pipeline scikit-learn thông dụng, cần mã hóa category (ví dụ OneHotEncoder) trước khi dùng DecisionTreeClassifier/Regressor.

One-hot có thể tạo nhiều cột nhị phân; cây có thể chia theo từng cột. Với biến có rất nhiều mức, cách mã hóa và số nhánh tiềm năng có thể ảnh hưởng độ phức tạp và nguy cơ overfit.

## 6. Trọng số mẫu và mất cân bằng lớp

### 6.1. Weighted impurity

Nếu mỗi mẫu có trọng số \(s_i\), tỷ lệ lớp trong nút không nhất thiết tính từ số dòng thô. Tỷ lệ có trọng số của lớp k là:

\[
p_k=\frac{\sum_{i\in t,\,y_i=k}s_i}
{\sum_{i\in t}s_i}.
\]

Tương tự, trọng số của nút con trong impurity sau chia dựa trên tổng sample weight của nút con so với nút cha, thay vì chỉ dựa vào số hàng.

Trong scikit-learn, có thể truyền `class_weight` ở classifier hoặc `sample_weight` vào `fit` nếu estimator hỗ trợ. Class weight hữu ích khi lớp hiếm quan trọng hơn; tuy nhiên, cần đánh giá precision, recall, macro F1 hoặc chi phí sai lầm trên validation. Trọng số không tạo thêm dữ liệu và không sửa nhãn sai.

### 6.2. Gini/entropy không tự giải quyết mất cân bằng

Gini và entropy chỉ đo độ hỗn tạp theo phân phối lớp tại nút. Một lớp hiếm có thể ít ảnh hưởng trong quá trình chọn split nếu không có trọng số hoặc cấu hình phù hợp. Khi đó:

- Kiểm tra số mẫu và chất lượng nhãn của lớp hiếm.
- Dùng class_weight/sample_weight nếu có căn cứ.
- Chọn metric đánh giá theo mục tiêu, không chỉ accuracy.
- Kiểm tra độ sâu, số lá và hiệu năng theo từng lớp.

Không tăng class weight vô hạn. Trọng số quá lớn có thể làm cây ưu tiên một số ít mẫu nhiễu và tạo cấu trúc không ổn định.

## 7. Điều khiển độ phức tạp của cây

### 7.1. Mức giảm impurity tối thiểu

Tham số `min_impurity_decrease` yêu cầu một split phải tạo mức giảm impurity đủ lớn mới được chấp nhận. Trong scikit-learn, mức giảm có trọng số toàn cục được tính theo tỷ lệ số mẫu tại nút so với toàn bộ tập:

\[
\frac{N_t}{N}
\left(
I(t)-\frac{N_{t_L}}{N_t}I(t_L)
-\frac{N_{t_R}}{N_t}I(t_R)
\right).
\]

Nếu dùng sample weight, các số lượng trong biểu thức được hiểu theo tổng trọng số tương ứng. Ngưỡng lớn hơn sẽ hạn chế các split chỉ cải thiện rất ít, có thể giúp cây gọn hơn.

### 7.2. Các tham số kiểm soát khác

- `max_depth`: giới hạn độ sâu tối đa.
- `min_samples_split`: số mẫu tối thiểu để một nút được xét chia.
- `min_samples_leaf`: số mẫu tối thiểu ở mỗi lá.
- `max_leaf_nodes`: giới hạn số lá.
- `ccp_alpha`: tham số pruning theo độ phức tạp chi phí.

Các tham số này tác động khác nhau. Ví dụ, min_samples_leaf ngăn tạo lá chứa quá ít mẫu; ccp_alpha cắt tỉa cây sau khi xây dựa trên trade-off giữa impurity và số lá.

### 7.3. Impurity giảm trên train không bảo đảm tổng quát hóa

Nếu cho cây phát triển sâu, nó có thể tiếp tục giảm impurity trên train, thậm chí tạo lá gần như thuần khiết. Nhưng các split sâu có thể học nhiễu và không lặp lại trên dữ liệu mới.

Hãy chọn độ sâu, min_samples_leaf, min_impurity_decrease và ccp_alpha bằng validation hoặc cross-validation. Sau đó đánh giá một lần trên test độc lập. Với phân loại, theo dõi metric theo lớp; với hồi quy, xem MAE/RMSE và sai số theo phân khúc.

## 8. Thực hành scikit-learn: phân loại với Gini và entropy

### 8.1. Chuẩn bị dữ liệu

Ví dụ dùng bộ dữ liệu phân loại tổng hợp. Ta chia train/test có stratification để giữ tỷ lệ lớp gần nhau:

```python
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=3000,
    n_features=12,
    n_informative=7,
    n_redundant=2,
    weights=[0.75, 0.25],
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)
```

### 8.2. Huấn luyện và so sánh

```python
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

models = {
    criterion: DecisionTreeClassifier(
        criterion=criterion,
        max_depth=5,
        min_samples_leaf=10,
        random_state=42,
    )
    for criterion in ("gini", "entropy")
}

for name, model in models.items():
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)
    print(name)
    print("Accuracy:", accuracy_score(y_test, predictions))
    print("Macro F1:", f1_score(
        y_test, predictions, average="macro"
    ))
    print(confusion_matrix(y_test, predictions))
    print(classification_report(
        y_test, predictions, zero_division=0
    ))
```

Đây là ví dụ minh họa, không có kết quả nào được giả định trước. Hai criterion có thể tạo cây khác nhau hoặc rất giống nhau. So sánh trên test chỉ phù hợp sau khi đã chốt cấu hình; khi điều chỉnh max_depth/min_samples_leaf, dùng validation hoặc cross-validation trên train.

## 9. Thực hành scikit-learn: hồi quy với squared error và absolute error

### 9.1. Tạo dữ liệu và chia tập

```python
from sklearn.datasets import make_regression
from sklearn.model_selection import train_test_split

X, y = make_regression(
    n_samples=2500,
    n_features=10,
    n_informative=7,
    noise=18.0,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
)
```

### 9.2. So sánh criterion

```python
from sklearn.tree import DecisionTreeRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

regressors = {
    criterion: DecisionTreeRegressor(
        criterion=criterion,
        max_depth=5,
        min_samples_leaf=8,
        random_state=42,
    )
    for criterion in ("squared_error", "absolute_error")
}

for name, model in regressors.items():
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)
    print(name)
    print("MAE:", mean_absolute_error(y_test, predictions))
    print("RMSE:", mean_squared_error(
        y_test, predictions
    ) ** 0.5)
    print("R2:", r2_score(y_test, predictions))
```

Squared error phạt mạnh sai số lớn, còn absolute error giảm tổng độ lệch tuyệt đối. Một criterion có thể cho MAE thấp hơn nhưng RMSE cao hơn hoặc ngược lại; chọn theo loại sai số quan trọng trong nghiệp vụ. Nếu mục tiêu có ngoại lệ rất lớn, hãy kiểm tra phân phối và nguyên nhân ngoại lệ trước khi quyết định criterion.

## 10. Bài tập tự luyện

**Bài 1 — Gini.** Một nút có 7 mẫu lớp A và 3 mẫu lớp B. Tính Gini impurity. Nếu nút chỉ còn các mẫu lớp A thì Gini bằng bao nhiêu?

**Bài 2 — Entropy.** Một nút có tỷ lệ lớp A = 0,75 và lớp B = 0,25. Tính entropy theo log cơ số 2, làm tròn ba chữ số thập phân.

**Bài 3 — Gini gain.** Nút cha có 20 mẫu, 10 A và 10 B. Một split tạo hai nút con (8 A, 2 B) và (2 A, 8 B). Tính Gini cha, Gini sau chia và mức giảm Gini.

**Bài 4 — Information gain.** Với dữ liệu ở bài 3, entropy cha bằng 1 bit. Biết entropy mỗi nút con xấp xỉ 0,722 bit. Tính information gain.

**Bài 5 — MSE regression.** Một nút có y = [2, 4, 6, 8]. Tính mean và MSE. Nếu chia thành [2, 4] và [6, 8], tính MSE sau chia có trọng số và mức giảm.

**Bài 6 — Chọn criterion hồi quy.** Một bài toán dự đoán thời gian giao hàng có một số giá trị ngoại lệ rất lớn do sự cố hiếm. Khi nào absolute_error có thể đáng thử hơn squared_error? Cần kiểm tra thêm điều gì?

**Bài 7 — Sample weight.** Một nút có 8 mẫu lớp 0 và 2 mẫu lớp 1. Nếu mỗi mẫu lớp 1 có trọng số 4, mỗi mẫu lớp 0 có trọng số 1, hãy tính tỷ lệ lớp có trọng số và Gini có trọng số.

**Bài 8 — Tổng quát hóa.** Một cây có Gini train gần 0 nhưng macro F1 trên validation thấp. Nêu ít nhất ba nguyên nhân có thể và hai cách kiểm soát độ phức tạp.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. \(G=1-(0,7^2+0,3^2)=0,42\). Nút chỉ có A thì Gini = 0.
2. \(H=-(0,75\log_2 0,75+0,25\log_2 0,25)\approx0,811\) bit.
3. Gini cha = 0,5; mỗi nút con = 0,32; Gini sau chia = 0,32; gain = 0,18.
4. \(IG=1-0,722\approx0,278\) bit.
5. Mean = 5; MSE cha = 5. Mỗi nút con có mean 3 và 7, MSE = 1; MSE sau chia = 1; mức giảm = 4.
6. Absolute error ít nhạy với độ lớn của ngoại lệ vì tối thiểu hóa độ lệch tuyệt đối và dự đoán tại lá là median. Cần kiểm tra ngoại lệ là lỗi dữ liệu hay tình huống thật, và so sánh MAE/RMSE trên validation.
7. Tổng trọng số lớp 0 = 8; lớp 1 = 8; tổng = 16. Tỷ lệ có trọng số mỗi lớp = 0,5; Gini = \(1-(0,5^2+0,5^2)=0,5\).
8. Cây có thể quá sâu, học nhiễu/ngoại lệ, có leakage hoặc validation khác phân phối; lớp hiếm có thể không được học tốt. Giới hạn max_depth, tăng min_samples_leaf, dùng min_impurity_decrease hoặc ccp_alpha; đánh giá bằng cross-validation phù hợp.

</details>

## 11. Tổng kết

Gini và entropy đo độ hỗn tạp của nhãn trong cây phân loại. Với một phép chia, ta tính impurity của từng nút con, lấy trung bình có trọng số theo số mẫu (hoặc tổng sample weight), rồi trừ khỏi impurity của nút cha. Gini đơn giản và thường nhanh; entropy đo bất định theo lý thuyết thông tin. Hai tiêu chí thường cho kết quả gần nhau nhưng không có tiêu chí luôn thắng.

Trong hồi quy, squared error chọn phép chia làm giảm phương sai/MSE và dự đoán trung bình tại lá; absolute error giảm sai số tuyệt đối và dự đoán trung vị; Poisson deviance phù hợp với mục tiêu đếm không âm khi giả định dữ liệu cho phép. Criterion phải được chọn theo ý nghĩa mục tiêu và loại sai số cần kiểm soát.

Cuối cùng, mức giảm impurity trên train chỉ là cơ chế chọn split, không bảo đảm mô hình tổng quát hóa tốt. Hãy điều khiển độ sâu và kích thước lá, dùng validation/cross-validation để chọn cấu hình, và đánh giá trên test độc lập bằng metric phù hợp với bài toán thực tế.
