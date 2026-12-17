# Cấu trúc cây, phép chia, nút lá và dự đoán

Decision Tree (cây quyết định) là mô hình học máy biểu diễn quy tắc dự đoán dưới dạng một cấu trúc cây. Mỗi nút trong cây đặt ra một câu hỏi về đặc trưng, mỗi nhánh biểu diễn kết quả của câu hỏi, và mỗi nút lá lưu dự đoán cuối cùng. Khi nhận một mẫu mới, mô hình đi từ nút gốc, lần lượt kiểm tra điều kiện ở từng nút và đi theo nhánh tương ứng cho đến khi đến lá.

Ví dụ, một nền tảng học tập muốn dự đoán học viên có hoàn thành khóa học hay không. Cây có thể hỏi trước số bài tập đã hoàn thành, sau đó hỏi số ngày hoạt động trong tuần. Những câu hỏi này chia dữ liệu thành các nhóm ngày càng đồng nhất về nhãn. Khi mẫu mới đi đến một nút lá, cây dự đoán theo các mẫu huấn luyện thuộc lá đó.

Trong module AI_MACHINE_LEARNING, Decision Tree là một mô hình học máy cổ điển giúp chuyển dữ liệu đã chuẩn bị thành các quy tắc có thể kiểm tra. Để sử dụng đúng, cần hiểu cấu trúc nút, cách chọn phép chia, cách nút lá tạo dự đoán và cách giới hạn độ phức tạp để mô hình khái quát hóa trên dữ liệu mới.

Sau bài học, người học có thể:

1. Phân biệt root node, internal node, branch, leaf node và path.
2. Mô tả cách cây chia dữ liệu đệ quy theo các điều kiện trên đặc trưng.
3. Tính Gini impurity, entropy và information gain cho một phép chia phân loại.
4. Giải thích tiêu chí giảm sai số trong Decision Tree Regression.
5. Xác định cách cây phân loại và hồi quy tạo dự đoán tại nút lá.
6. Đọc một cây quyết định và truy vết đường đi của một mẫu mới.
7. Dùng scikit-learn để huấn luyện, trực quan hóa và đánh giá cây.
8. Nhận diện overfitting và điều chỉnh độ sâu, số mẫu tối thiểu và pruning.

## 1. Cấu trúc cơ bản của một cây quyết định

Một cây quyết định gồm các thành phần:

- **Root node (nút gốc):** điểm bắt đầu của cây, chứa toàn bộ mẫu huấn luyện trước lần chia đầu tiên.
- **Internal node (nút trong):** nút đặt câu hỏi về một đặc trưng để chia các mẫu thành các nhóm con.
- **Decision rule (điều kiện chia):** điều kiện như study_minutes <= 45 hoặc course_type = online.
- **Branch (nhánh):** kết quả của điều kiện, dẫn đến một nút con.
- **Leaf node (nút lá):** nút cuối không chia tiếp; lưu nhãn dự đoán hoặc giá trị dự đoán.
- **Path (đường đi):** chuỗi điều kiện từ root đến một leaf; có thể đọc như một quy tắc IF–THEN.

Một cây nhỏ minh họa:

```mermaid
flowchart TD
    R["Root: số bài tập hoàn thành <= 5?"]
    R -->|Có| A["Internal: số ngày hoạt động <= 2?"]
    R -->|Không| L1["Leaf: Hoàn thành"]
    A -->|Có| L2["Leaf: Có nguy cơ bỏ học"]
    A -->|Không| L3["Leaf: Chưa hoàn thành"]
```

Đây là cây minh họa quy tắc, không phải cây được học từ một bộ dữ liệu thực. Câu hỏi ở root chia toàn bộ dữ liệu thành hai nhóm; một nhóm được dự đoán ngay tại lá, nhóm còn lại cần thêm câu hỏi.

### 1.1. Cây là một tập quy tắc có thứ tự

Đường đi từ root đến leaf tạo thành một quy tắc kết hợp nhiều điều kiện. Ví dụ:

**Nếu** số bài tập hoàn thành <= 5 **và** số ngày hoạt động <= 2, **thì** dự đoán học viên có nguy cơ bỏ học.

Các điều kiện trên cùng một đường đi được kết hợp bằng AND. Các đường đi khác nhau dẫn đến cùng một lớp có thể tạo thành các trường hợp OR khi diễn giải toàn bộ cây.

### 1.2. Cấu trúc cây không đồng nghĩa với quan hệ nhân quả

Nếu cây chia theo số phút học và dự đoán kết quả khóa học, điều đó chỉ cho biết đặc trưng này hữu ích để phân tách nhãn trong dữ liệu huấn luyện. Nó không chứng minh tăng số phút học gây ra kết quả tốt hơn. Cây là mô hình dự đoán; muốn kết luận nhân quả cần thiết kế nghiên cứu và giả định riêng.

## 2. Cây chia không gian đặc trưng như thế nào?

Decision Tree tạo các vùng bằng cách chia dữ liệu lặp đi lặp lại. Với đặc trưng số, một nút thường chọn một ngưỡng:

\[
x_j \le t
\]

Mẫu thỏa điều kiện đi sang nhánh trái; mẫu còn lại đi sang nhánh phải. Với nhiều đặc trưng, cây chọn cột và ngưỡng tại mỗi nút.

### 2.1. Phép chia nhị phân

Trong thuật toán CART (Classification and Regression Trees), các phép chia thường là **nhị phân**: mỗi nút tạo hai nút con. Ví dụ:

- study_minutes <= 45?
- quiz_score <= 7.5?
- age <= 20?

Một cây có thể hỏi lại cùng một đặc trưng ở các nút khác nhau với ngưỡng khác nhau. Các vùng dự đoán cuối cùng thường có ranh giới song song với trục đặc trưng trong không gian số.

### 2.2. Chọn ngưỡng cho đặc trưng liên tục

Giả sử giá trị study_minutes đã sắp xếp là:

\[
20,\ 30,\ 35,\ 40,\ 50,\ 60,\ 70,\ 80.
\]

Các ngưỡng ứng viên thường được đặt giữa những giá trị khác nhau liền kề, chẳng hạn:

\[
t=\frac{40+50}{2}=45.
\]

Điều kiện study_minutes <= 45 chia dữ liệu thành nhóm có giá trị từ 20 đến 40 và nhóm từ 50 đến 80. Thuật toán đánh giá mức độ tốt của từng phép chia theo tiêu chí đã chọn rồi lấy phép chia tốt nhất tại nút hiện tại.

### 2.3. Đặc trưng phân loại

Đặc trưng phân loại như course_type có thể được chia theo category hoặc nhóm category, tùy thuật toán. Trong nhiều quy trình scikit-learn cơ bản, cần mã hóa category trước khi đưa vào DecisionTreeClassifier, ví dụ OneHotEncoder. Một cột one-hot tạo các điều kiện nhị phân như course_type_online <= 0.5.

Không nên mã hóa category bằng các số tùy ý như online=1, classroom=2, hybrid=3 rồi coi khoảng cách giữa các số có ý nghĩa thứ tự nếu không có thứ tự thực. Cây có thể chia theo ngưỡng số và tạo ra quy tắc không phù hợp với bản chất category. Dùng one-hot hoặc cách mã hóa có chủ đích, đồng thời đặt encoder trong pipeline.

### 2.4. Cây có cần chuẩn hóa đặc trưng không?

Thông thường, Decision Tree không cần StandardScaler hoặc MinMaxScaler. Cây chọn ngưỡng dựa trên thứ tự giá trị của một cột, không tính khoảng cách Euclidean giữa các mẫu. Một phép biến đổi đơn điệu tăng như đổi phút sang giờ vẫn giữ thứ tự và có thể biểu diễn cùng cách chia bằng ngưỡng tương ứng. Tuy nhiên, mã hóa category, xử lý giá trị thiếu và loại bỏ cột không hợp lệ vẫn cần được thiết kế đúng.

### 2.5. Chia đệ quy

Sau khi chọn một phép chia ở root, cây áp dụng lại quy trình cho từng nút con:

1. Lấy tập mẫu đang nằm tại nút.
2. Xét các đặc trưng và phép chia ứng viên.
3. Tính độ không thuần nhất trước và sau chia.
4. Chọn phép chia cải thiện tiêu chí nhiều nhất.
5. Tạo hai nút con và lặp lại nếu chưa thỏa điều kiện dừng.

Quy trình này gọi là **recursive partitioning**. Mỗi phép chia chỉ tối ưu tại nút hiện tại, không tìm kiếm toàn bộ mọi cấu trúc cây có thể có; đây là chiến lược tham lam (greedy).

## 3. Nút thuần nhất và Gini impurity

Với bài toán phân loại, một nút được xem là thuần khi mọi mẫu trong nút thuộc cùng một lớp. Nếu nút có nhiều lớp, độ không thuần nhất có thể đo bằng Gini impurity.

Với \(K\) lớp và tỷ lệ lớp thứ \(k\) trong nút là \(p_k\):

\[
Gini=1-\sum_{k=1}^{K}p_k^2.
\]

- Gini bằng 0 khi nút chỉ chứa một lớp.
- Gini tăng khi các lớp phân bố cân bằng hơn.
- Với hai lớp, Gini đạt cực đại 0,5 khi mỗi lớp chiếm 50%.

Gini không phải xác suất dự đoán sai của một mẫu cụ thể. Nó là thước đo độ không thuần nhất của phân phối nhãn trong nút.

### 3.1. Ví dụ tính Gini

Một nút có 10 học viên: 6 hoàn thành và 4 không hoàn thành. Khi đó:

\[
Gini=1-\left(\frac{6}{10}\right)^2
-\left(\frac{4}{10}\right)^2
=1-0{,}36-0{,}16=0{,}48.
\]

Nếu một nút con có 8 học viên đều hoàn thành, Gini bằng:

\[
Gini=1-1^2-0^2=0.
\]

Nút con này thuần hơn nút ban đầu.

## 4. Entropy và Information Gain

Entropy là một thước đo khác cho độ không chắc chắn của phân phối nhãn:

\[
H=-\sum_{k=1}^{K}p_k\log_2 p_k.
\]

Quy ước \(0\log_2 0=0\). Entropy bằng 0 khi nút chỉ có một lớp. Với hai lớp cân bằng, entropy bằng 1 bit.

### 4.1. Information gain

Một phép chia tạo các nút con \(C_1,\ldots,C_m\). Entropy sau chia là trung bình có trọng số:

\[
H_{\mathrm{after}}=
\sum_{r=1}^{m}\frac{N_r}{N}H(C_r),
\]

trong đó \(N_r\) là số mẫu trong nút con thứ \(r\), \(N\) là số mẫu ở nút cha.

Information Gain (IG) là mức giảm entropy:

\[
IG=H(\mathrm{parent})-H_{\mathrm{after}}.
\]

Phép chia có IG lớn hơn làm các nút con thuần hơn theo entropy. Cần dùng trọng số theo số mẫu; không lấy trung bình đơn giản giữa các nút con khi chúng có kích thước khác nhau.

### 4.2. Gini hay Entropy?

Cả hai đều đo độ không thuần nhất của nhãn. Gini thường tính nhanh và là tiêu chí mặc định phổ biến trong DecisionTreeClassifier của scikit-learn; entropy dựa trên log và có diễn giải theo thông tin. Hai tiêu chí có thể chọn các phép chia khác nhau, nhưng không có quy tắc rằng một tiêu chí luôn tốt hơn.

## 5. Ví dụ tính tay: chọn phép chia ở root

Xét 8 học viên với nhãn mục tiêu là hoàn thành khóa học:

| Học viên | study_minutes | homework_done | Hoàn thành |
| --- | ---: | ---: | --- |
| A | 20 | 1 | Không |
| B | 30 | 1 | Không |
| C | 35 | 3 | Không |
| D | 40 | 2 | Có |
| E | 50 | 2 | Có |
| F | 60 | 3 | Có |
| G | 70 | 4 | Có |
| H | 80 | 4 | Có |

Nút cha có 5 mẫu Có và 3 mẫu Không. Gini ban đầu:

\[
Gini_{\mathrm{parent}}
=1-\left(\frac58\right)^2-\left(\frac38\right)^2
=0{,}46875.
\]

Ta so sánh hai phép chia ứng viên.

### 5.1. Phép chia theo study_minutes <= 40

- Nhánh trái: A, B, C, D gồm 1 Có và 3 Không. Gini trái:

\[
Gini_L=1-\left(\frac14\right)^2-\left(\frac34\right)^2=0{,}375.
\]

- Nhánh phải: E, F, G, H đều Có. Gini phải bằng 0.

Gini sau chia:

\[
Gini_{\mathrm{after}}
=\frac48(0{,}375)+\frac48(0)=0{,}1875.
\]

Mức giảm Gini:

\[
\Delta Gini=0{,}46875-0{,}1875=0{,}28125.
\]

### 5.2. Phép chia theo homework_done <= 2

- Nhánh trái: A, B, D, E gồm 2 Có và 2 Không. Gini trái bằng 0,5.
- Nhánh phải: C, F, G, H gồm 3 Có và 1 Không. Gini phải bằng 0,375.

Gini sau chia:

\[
Gini_{\mathrm{after}}
=\frac48(0{,}5)+\frac48(0{,}375)=0{,}4375.
\]

Mức giảm Gini:

\[
\Delta Gini=0{,}46875-0{,}4375=0{,}03125.
\]

### 5.3. Chọn phép chia

Phép chia theo study_minutes <= 40 làm Gini giảm 0,28125, lớn hơn mức giảm 0,03125 của homework_done <= 2. Vì vậy, nếu chỉ xét hai ứng viên này theo Gini, cây chọn study_minutes <= 40 tại nút hiện tại.

Điều đó không có nghĩa study_minutes luôn là đặc trưng quan trọng nhất trên mọi tập dữ liệu. Đây chỉ là quyết định cục bộ tại root của ví dụ; các phép chia tiếp theo được đánh giá riêng trong từng nút con.

## 6. Nút lá tạo dự đoán như thế nào?

Nút lá là nơi cây dừng và đưa ra dự đoán. Cách tạo dự đoán phụ thuộc loại bài toán.

### 6.1. Classification tree

Với phân loại, dự đoán lớp tại lá thường là lớp chiếm đa số trong các mẫu train đi đến lá:

\[
\hat y_{\mathrm{leaf}}=
\arg\max_k N_{k,\mathrm{leaf}}.
\]

Nếu lá chứa 7 mẫu Hoàn thành và 2 mẫu Không hoàn thành, dự đoán lớp là Hoàn thành. Tỷ lệ lớp trong lá cũng có thể được dùng làm ước lượng xác suất:

\[
\hat P(y=k\mid \mathrm{leaf})
=\frac{N_{k,\mathrm{leaf}}}{N_{\mathrm{leaf}}}.
\]

Ví dụ, tỷ lệ Hoàn thành là \(7/9\approx0{,}778\). Đây là tỷ lệ thực nghiệm trong lá, không mặc nhiên là xác suất đã hiệu chuẩn tốt. Nếu cần xác suất đáng tin cậy, hãy kiểm tra calibration trên dữ liệu validation.

### 6.2. Regression tree

Với hồi quy, nút lá thường dự đoán bằng trung bình nhãn của các mẫu train trong lá khi dùng squared-error criterion:

\[
\hat y_{\mathrm{leaf}}=
\frac{1}{N_{\mathrm{leaf}}}
\sum_{i\in\mathrm{leaf}}y_i.
\]

Ví dụ, một lá có thời gian hoàn thành khóa học là 5, 6, 7 và 10 ngày. Dự đoán trung bình:

\[
\hat y=\frac{5+6+7+10}{4}=7\text{ ngày}.
\]

Với tiêu chí absolute error, dự đoán tại lá thường là median thay vì mean. Vì vậy, loại criterion quyết định cả cách đánh giá phép chia lẫn giá trị đại diện ở lá.

### 6.3. Nút lá càng nhỏ càng dễ không ổn định

Nếu một lá chỉ chứa một mẫu, dự đoán phân loại có thể có xác suất thực nghiệm 100% cho một lớp; dự đoán hồi quy là đúng giá trị của mẫu đó. Điều này có thể phản ánh ghi nhớ dữ liệu hơn là quy luật ổn định. Giới hạn min_samples_leaf giúp mỗi dự đoán dựa trên đủ mẫu hơn.

## 7. Truy vết một mẫu mới qua cây

Khi dự đoán, cây không so sánh mẫu mới với toàn bộ mẫu train theo khoảng cách. Nó chỉ kiểm tra các điều kiện trên đường từ root đến leaf.

Giả sử cây đã học:

1. Nếu study_minutes <= 40, đi trái.
2. Nếu study_minutes > 40, đi phải và dự đoán Hoàn thành.

Một học viên mới có study_minutes = 55 sẽ đi theo nhánh phải và nhận dự đoán Hoàn thành. Nếu root còn có nút con, cây tiếp tục kiểm tra điều kiện tại nút đó cho đến khi gặp leaf.

### 7.1. Độ sâu của đường đi

Số phép kiểm tra từ root đến leaf là độ dài đường đi của mẫu. Đường đi ngắn thường dễ giải thích và ít phép tính; cây sâu có thể tạo nhiều quy tắc chi tiết hơn. Độ sâu lớn không tự động đồng nghĩa dự đoán tốt hơn.

### 7.2. Dự đoán xác suất

Trong scikit-learn, DecisionTreeClassifier có thể trả về predict_proba. Xác suất lớp được tính từ phân phối nhãn của các mẫu train trong lá mà mẫu mới đi đến. predict trả lớp theo quy tắc chọn lớp có xác suất lớn nhất.

Với dữ liệu nhỏ hoặc lá ít mẫu, xác suất có thể rất cực đoan. Không nên diễn giải predict_proba như độ tin cậy tuyệt đối nếu chưa đánh giá calibration.

## 8. Cây hồi quy: chọn phép chia bằng giảm sai số

DecisionTreeRegressor dùng cùng cấu trúc cây, nhưng nhãn là số liên tục. Thay vì Gini/entropy, thuật toán tìm phép chia làm giảm độ phân tán hoặc sai số trong các nút con.

Với squared error, dự đoán tốt nhất trong một nút là mean của nhãn tại nút. Tổng bình phương sai số trong nút:

\[
SSE=\sum_{i=1}^{N}(y_i-\bar y)^2.
\]

Một phép chia được đánh giá bằng tổng SSE có trọng số theo các nút con. Phép chia tốt làm tổng sai số trong các nhóm con giảm nhiều.

### 8.1. Ví dụ đơn giản

Giả sử nút cha có các giá trị mục tiêu:

\[
[2,\ 3,\ 4,\ 8,\ 9,\ 10].
\]

Mean của nút cha là 6, SSE:

\[
(2-6)^2+(3-6)^2+(4-6)^2
+(8-6)^2+(9-6)^2+(10-6)^2=58.
\]

Nếu một phép chia tạo hai nút con [2, 3, 4] và [8, 9, 10], mean của hai nút lần lượt là 3 và 9. SSE mỗi nút là:

\[
SSE_L=(2-3)^2+(3-3)^2+(4-3)^2=2,
\]

\[
SSE_R=(8-9)^2+(9-9)^2+(10-9)^2=2.
\]

Tổng SSE sau chia bằng 4, giảm 54 so với nút cha. Đây là phép chia có khả năng tạo hai nhóm mục tiêu đồng nhất hơn theo squared error.

### 8.2. Hồi quy cây tạo dự đoán dạng bậc thang

Mỗi lá trả một giá trị hằng, vì vậy DecisionTreeRegressor thường tạo hàm dự đoán dạng bậc thang. Cây sâu hơn có thể tạo nhiều vùng nhỏ hơn, nhưng nếu quá sâu, nó có thể khớp nhiễu.

## 9. Điều kiện dừng và kiểm soát độ phức tạp

Nếu tiếp tục chia cho đến khi mỗi lá chỉ chứa một mẫu, cây có thể ghi nhớ gần như toàn bộ train. Để kiểm soát, ta dùng các điều kiện dừng:

- **max_depth:** độ sâu tối đa của cây.
- **min_samples_split:** số mẫu tối thiểu tại một nút để được phép chia.
- **min_samples_leaf:** số mẫu tối thiểu phải có ở mỗi lá sau chia.
- **max_leaf_nodes:** giới hạn tổng số lá.
- **min_impurity_decrease:** chỉ chia khi mức giảm impurity đủ lớn.
- **max_features:** giới hạn số đặc trưng được xét tại mỗi lần chia.

### 9.1. Tác động của các tham số

| Tham số | Tăng/giảm theo hướng nào? | Tác động thường gặp |
| --- | --- | --- |
| max_depth tăng | Cho cây sâu hơn | Có thể giảm bias nhưng tăng variance/overfit |
| min_samples_split tăng | Cần nhiều mẫu hơn để chia | Cây ít nút hơn |
| min_samples_leaf tăng | Mỗi lá phải chứa nhiều mẫu hơn | Dự đoán mượt/ổn định hơn, có thể underfit |
| max_leaf_nodes giảm | Giới hạn số lá chặt hơn | Cây gọn hơn |
| min_impurity_decrease tăng | Đòi hỏi phép chia cải thiện nhiều hơn | Bỏ qua các phép chia nhỏ |
| max_features giảm | Xét ít cột hơn mỗi nút | Có thể tăng ngẫu nhiên và giảm độ ổn định của một cây đơn |

Các tham số tương tác với nhau. Không có một giá trị tối ưu chung; cần chọn bằng validation hoặc cross-validation phù hợp.

### 9.2. Pre-pruning

**Pre-pruning** dừng cây sớm bằng các giới hạn như max_depth, min_samples_leaf hoặc min_impurity_decrease. Cách này dễ triển khai và giảm kích thước cây trong lúc huấn luyện.

### 9.3. Cost-complexity pruning

**Post-pruning** bắt đầu từ cây lớn hơn rồi cắt các nhánh ít đóng góp. Một dạng mục tiêu cost-complexity:

\[
R_\alpha(T)=R(T)+\alpha|\widetilde T|,
\]

trong đó \(R(T)\) là lỗi của cây, \(|\widetilde T|\) là số lá, còn \(\alpha\) điều chỉnh mức phạt độ phức tạp. Alpha lớn hơn khuyến khích cây nhỏ hơn.

Trong scikit-learn, tham số ccp_alpha điều khiển cost-complexity pruning. Có thể lấy các giá trị alpha ứng viên từ cost_complexity_pruning_path rồi chọn bằng cross-validation. Không chọn alpha bằng cách xem test.

## 10. Ưu điểm, giới hạn và diễn giải cây

**Ưu điểm:**

- Có thể mô tả bằng các quy tắc IF–THEN dễ đọc.
- Học được quan hệ phi tuyến và tương tác giữa các đặc trưng mà không cần chuẩn hóa đầu vào như KNN hoặc RBF SVM.
- Hỗ trợ cả phân loại và hồi quy.
- Có thể xử lý đặc trưng số; với category cần mã hóa hoặc dùng triển khai hỗ trợ category phù hợp.
- Dự đoán bằng cách đi qua một đường trong cây nên thường nhanh.

**Giới hạn:**

- Một cây đơn có thể thay đổi mạnh khi dữ liệu huấn luyện thay đổi.
- Cây sâu dễ overfit.
- Phép chia tham lam tại từng nút không đảm bảo tìm cây tối ưu toàn cục.
- Ranh giới dự đoán dạng vùng chữ nhật song song trục có thể cần nhiều nút để mô tả cấu trúc chéo hoặc trơn.
- Xác suất tại lá có thể chưa được calibration.
- Feature importance dựa trên impurity có thể thiên lệch về đặc trưng có nhiều ngưỡng hoặc nhiều category.

### 10.1. Đọc cây mà không diễn giải quá mức

Một đường đi trong cây cho biết mô hình sử dụng điều kiện nào để tạo dự đoán. Nó không chứng minh đặc trưng đầu tiên là nguyên nhân quan trọng nhất ngoài mẫu, cũng không chứng minh quy tắc đó đúng cho mọi nhóm.

Hãy kiểm tra:

- Số mẫu đi qua từng nút và lá.
- Tỷ lệ lớp hoặc phân phối mục tiêu tại lá.
- Hiệu năng trên validation/test.
- Độ ổn định của cấu trúc cây qua các lần chia dữ liệu.
- Các đặc trưng có nguy cơ leakage hoặc chỉ có sau thời điểm dự đoán.

## 11. Thực hành Python với scikit-learn

Ví dụ đầu tiên dùng bộ dữ liệu Iris để xây dựng cây phân loại. Đây là dữ liệu học tập nhỏ, phù hợp minh họa cấu trúc cây và trực quan hóa.

Cài thư viện nếu môi trường chưa có:

```bash
python -m pip install scikit-learn matplotlib pandas
```

### 11.1. Huấn luyện DecisionTreeClassifier

```python
import matplotlib.pyplot as plt
import pandas as pd

from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier, plot_tree
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
)

dataset = load_iris(as_frame=True)
X = dataset.data
y = dataset.target

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

tree = DecisionTreeClassifier(
    criterion="gini",
    max_depth=3,
    min_samples_leaf=3,
    random_state=42,
)

tree.fit(X_train, y_train)
predictions = tree.predict(X_test)

print("Accuracy:", accuracy_score(y_test, predictions))
print(classification_report(
    y_test,
    predictions,
    target_names=dataset.target_names,
))
print("Confusion matrix:")
print(confusion_matrix(y_test, predictions))
```

### 11.2. Trực quan hóa cây

```python
plt.figure(figsize=(16, 9))
plot_tree(
    tree,
    feature_names=X.columns,
    class_names=dataset.target_names,
    filled=True,
    rounded=True,
    impurity=True,
    proportion=False,
)
plt.tight_layout()
plt.show()
```

Trong biểu đồ:

- **gini** cho biết impurity của nút.
- **samples** là số mẫu train đi đến nút.
- **value** là số mẫu của từng lớp tại nút.
- **class** là lớp được dự đoán tại nút.
- Điều kiện chia nằm ở nhãn của nút trong.

Nếu một nút có gini bằng 0, nút đó thuần theo nhãn train. Không nên kết luận mô hình hoàn hảo chỉ vì có lá thuần; cần đánh giá test.

### 11.3. Truy vết đường đi của một mẫu

scikit-learn cung cấp decision_path và apply để xem mẫu đi qua các nút nào và kết thúc ở lá nào:

```python
sample = X_test.iloc[[0]]

node_indicator = tree.decision_path(sample)
leaf_id = tree.apply(sample)[0]

visited_nodes = node_indicator.indices[
    node_indicator.indptr[0]:node_indicator.indptr[1]
]

print("Sample:")
print(sample)
print("Visited node IDs:", visited_nodes)
print("Leaf ID:", leaf_id)
print("Predicted class:", dataset.target_names[
    tree.predict(sample)[0]
])
print("Predicted probabilities:", tree.predict_proba(sample))
```

Đường đi có thể được đọc từ node ID và các điều kiện trong biểu đồ cây. apply trả ID của lá mà mẫu kết thúc; predict trả nhãn dự đoán; predict_proba trả tỷ lệ lớp trong lá.

### 11.4. Xem số mẫu và phân phối lớp ở lá

```python
leaf_ids = tree.apply(X_train)
leaf_summary = pd.DataFrame({
    "leaf_id": leaf_ids,
    "target": y_train.to_numpy(),
})

summary = (
    leaf_summary
    .groupby(["leaf_id", "target"])
    .size()
    .unstack(fill_value=0)
)

print(summary)
```

Bảng giúp kiểm tra các lá có ít mẫu hay không và phân phối lớp tại từng lá. Nếu một số lá quá nhỏ, cân nhắc tăng min_samples_leaf hoặc pruning.

## 12. Ví dụ DecisionTreeRegressor

DecisionTreeRegressor dùng cấu trúc tương tự nhưng dự đoán giá trị số. Ví dụ dưới tạo dữ liệu hồi quy phi tuyến và giới hạn độ sâu để minh họa các vùng dự đoán dạng bậc thang.

```python
import matplotlib.pyplot as plt
import numpy as np

from sklearn.tree import DecisionTreeRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error

rng = np.random.RandomState(42)
X_reg = np.sort(rng.uniform(-3, 3, size=(240, 1)), axis=0)
y_reg = np.sin(X_reg[:, 0]) + rng.normal(0, 0.15, size=240)

X_reg_train, X_reg_test, y_reg_train, y_reg_test = train_test_split(
    X_reg,
    y_reg,
    test_size=0.25,
    random_state=42,
)

regressor = DecisionTreeRegressor(
    max_depth=3,
    min_samples_leaf=5,
    random_state=42,
)
regressor.fit(X_reg_train, y_reg_train)

predictions = regressor.predict(X_reg_test)
print("MAE:", mean_absolute_error(y_reg_test, predictions))
print("RMSE:", np.sqrt(mean_squared_error(y_reg_test, predictions)))

grid = np.linspace(X_reg.min(), X_reg.max(), 500).reshape(-1, 1)
grid_predictions = regressor.predict(grid)

plt.scatter(X_reg_train[:, 0], y_reg_train, s=18, label="Train")
plt.plot(grid[:, 0], grid_predictions, label="Tree prediction")
plt.xlabel("x")
plt.ylabel("y")
plt.legend()
plt.show()
```

Đường dự đoán gồm các đoạn nằm ngang vì mỗi lá trả một giá trị cố định. Tăng max_depth tạo nhiều vùng nhỏ hơn; min_samples_leaf giúp hạn chế các vùng chỉ có rất ít mẫu.

## 13. Đánh giá và cải thiện cây

Không chọn cây chỉ dựa trên accuracy train hoặc hình vẽ. Cần so sánh cấu hình bằng validation/CV và đánh giá cuối trên test độc lập.

### 13.1. Chọn độ sâu bằng cross-validation

```python
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.tree import DecisionTreeClassifier

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=DecisionTreeClassifier(random_state=42),
    param_grid={
        "max_depth": [2, 3, 4, 5, None],
        "min_samples_leaf": [1, 2, 4, 8],
        "criterion": ["gini", "entropy"],
    },
    scoring="accuracy",
    cv=cv,
    n_jobs=-1,
    return_train_score=True,
)

search.fit(X_train, y_train)
print("Best parameters:", search.best_params_)
print("Best CV score:", search.best_score_)
best_classifier = search.best_estimator_
test_predictions = best_classifier.predict(X_test)
print("Test accuracy:", accuracy_score(y_test, test_predictions))
```

Grid search chỉ sử dụng phần train trong ví dụ; tập test đã tách ở bước trước phải được giữ lại cho lần đánh giá cuối. Nếu thử nhiều cấu hình rồi tiếp tục chọn dựa trên test, test sẽ không còn độc lập.

### 13.2. Cost-complexity pruning

Có thể lấy dãy alpha ứng viên từ cây đã fit:

```python
from sklearn.tree import DecisionTreeClassifier

base_tree = DecisionTreeClassifier(random_state=42)
path = base_tree.cost_complexity_pruning_path(X_train, y_train)
alpha_values = path.ccp_alphas

print("Candidate ccp_alpha values:", alpha_values)
```

Sau đó đưa ccp_alpha vào GridSearchCV hoặc một quy trình CV để chọn. Không chọn alpha dựa trên điểm test. Alpha càng lớn thường cắt cây mạnh hơn; cần kiểm tra trade-off giữa độ phức tạp và hiệu năng.

### 13.3. Metric cho dữ liệu mất cân bằng

Nếu lớp hiếm, accuracy có thể cao dù cây gần như bỏ qua lớp đó. Hãy xem balanced accuracy, precision, recall, macro F1 và confusion matrix. Có thể dùng class_weight="balanced" để điều chỉnh trọng số lớp trong quá trình học; lựa chọn này cũng cần được đánh giá trên validation.

### 13.4. Chia dữ liệu theo nhóm hoặc thời gian

Nếu nhiều bản ghi thuộc cùng học viên, người dùng hoặc thiết bị, random split theo dòng có thể làm các bản ghi liên quan xuất hiện ở cả train và test. Nếu mục tiêu là dự đoán cho nhóm mới, cần GroupKFold hoặc GroupShuffleSplit theo group key. Nếu dự đoán tương lai, cần time-based split. Cách chia phải mô phỏng đúng môi trường triển khai.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm internal node với leaf | Đọc sai quy tắc dự đoán | Nút trong có điều kiện chia; lá lưu dự đoán |
| Chọn phép chia chỉ theo tỷ lệ lớp ở một nhánh | Bỏ qua kích thước các nút con | Dùng impurity có trọng số theo số mẫu |
| Dùng mean thay vì median cho mọi regression criterion | Sai với mục tiêu absolute error | Kiểm tra criterion và quy tắc dự đoán tại lá |
| Để cây phát triển quá sâu | Ghi nhớ nhiễu, validation kém | Giới hạn depth/leaf hoặc pruning |
| Chỉ xem accuracy train | Không đo khả năng khái quát hóa | Dùng CV và test độc lập |
| Mã hóa category bằng số tùy ý | Tạo thứ tự/ngưỡng không có ý nghĩa | One-hot hoặc encoder phù hợp |
| Dùng feature importance như quan hệ nhân quả | Kết luận sai về tác động | Phân biệt dự đoán và nhân quả |
| Bỏ qua số mẫu trong lá | Xác suất lá thiếu ổn định | Kiểm tra samples/value, tăng min_samples_leaf |
| Dùng test để chọn depth/alpha | Test bị rò rỉ vào lựa chọn | Chọn bằng CV, test một lần |
| Chia ngẫu nhiên dữ liệu có nhóm | Đánh giá lạc quan | Group-aware hoặc time-aware split |
| Diễn giải xác suất lá là xác suất đã hiệu chuẩn | Mức tin cậy bị hiểu quá mức | Đánh giá calibration trên validation |

## 15. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Nhận diện cấu trúc cây

Một cây có root hỏi study_minutes <= 40. Nhánh trái đi đến nút hỏi homework_done <= 2; nhánh phải đi thẳng đến lá Hoàn thành.

1. Root node là nút nào?
2. Nút nào là internal node?
3. Có bao nhiêu leaf node nếu nút homework_done tạo hai lá?
4. Viết điều kiện đường đi dẫn đến lá bên trái của homework_done.

### Bài tập 2 — Tính Gini và chọn phép chia

Nút cha có 5 mẫu Có và 3 mẫu Không. Hai phép chia:

- Chia A: nhánh trái có 1 Có, 3 Không; nhánh phải có 4 Có, 0 Không.
- Chia B: nhánh trái có 2 Có, 2 Không; nhánh phải có 3 Có, 1 Không.

1. Tính Gini của nút cha.
2. Tính Gini có trọng số sau chia A và mức giảm Gini.
3. Tính Gini có trọng số sau chia B và mức giảm Gini.
4. Nếu chỉ so sánh Gini, cây chọn phép chia nào?

### Bài tập 3 — Dự đoán tại nút lá

Một lá phân loại chứa 9 mẫu: 7 Hoàn thành và 2 Không hoàn thành.

1. Lớp dự đoán là gì?
2. Xác suất thực nghiệm của lớp Hoàn thành là bao nhiêu?
3. Vì sao không nên mặc định đây là xác suất đã hiệu chuẩn?

Một lá hồi quy chứa các giá trị 5, 6, 7, 10 ngày. Tính dự đoán mean của lá.

### Bài tập 4 — Kiểm soát độ phức tạp

Một cây đạt accuracy train 1,00 nhưng accuracy validation 0,74. Nêu ít nhất ba cách điều chỉnh cây và giải thích trade-off.

### Bài tập 5 — Thiết kế đánh giá

Một bộ dữ liệu có nhiều bản ghi của cùng học viên qua các tuần. Mục tiêu là dự đoán cho học viên mới ở cohort tiếp theo. Hãy chọn cách chia dữ liệu và nêu hai loại leakage có thể xảy ra.

### Gợi ý tự đối chiếu

**Bài 1:** Root là nút hỏi study_minutes <= 40. Nút hỏi homework_done <= 2 là internal node. Nút này tạo hai lá; cộng với lá ở nhánh phải của root thì tổng cộng có ba leaf node. Đường đến lá bên trái của homework_done là study_minutes <= 40 AND homework_done <= 2.

**Bài 2:** Gini cha là \(1-(5/8)^2-(3/8)^2=0{,}46875\). Chia A: Gini trái \(0{,}375\), phải 0; weighted Gini \(0{,}1875\), gain \(0{,}28125\). Chia B: Gini trái \(0{,}5\), phải \(0{,}375\); weighted Gini \(0{,}4375\), gain \(0{,}03125\). Chọn A vì giảm Gini nhiều hơn.

**Bài 3:** Dự đoán Hoàn thành; tỷ lệ thực nghiệm là \(7/9\approx0{,}778\). Lá có thể ít mẫu hoặc lệch do cách chia; calibration cần được đánh giá trên dữ liệu chưa dùng để fit. Mean hồi quy là \((5+6+7+10)/4=7\) ngày.

**Bài 4:** Giảm max_depth; tăng min_samples_leaf hoặc min_samples_split; giới hạn max_leaf_nodes; tăng min_impurity_decrease; dùng cost-complexity pruning qua ccp_alpha. Các biện pháp làm cây gọn và có thể cải thiện validation, nhưng quá mạnh có thể gây underfitting.

**Bài 5:** Chia theo student_id để học viên không xuất hiện ở cả hai partition; train ở cohort/kỳ trước và test ở cohort tương lai. Leakage có thể đến từ cùng học viên xuất hiện ở train/test, hoặc đặc trưng chỉ được ghi nhận sau thời điểm dự đoán như final_score hay trạng thái hoàn thành cuối khóa.

## 16. Ghi nhớ

Decision Tree xây dựng dự đoán bằng cách chia dữ liệu thành các nhóm nhỏ hơn:

1. **Root** bắt đầu với toàn bộ mẫu.
2. **Internal nodes** đặt điều kiện trên đặc trưng.
3. **Branches** đưa mẫu sang các nhóm con theo kết quả điều kiện.
4. **Leaf nodes** lưu lớp/độ phân bố lớp hoặc giá trị hồi quy để tạo dự đoán.
5. **Split criterion** đánh giá chất lượng phép chia bằng Gini, entropy/information gain hoặc mức giảm sai số.
6. **Stopping/pruning** giới hạn độ sâu và số lá để tránh học cả nhiễu.
7. **Validation/test** kiểm tra liệu các quy tắc đã học có hoạt động trên dữ liệu mới hay không.

Một cây dễ đọc chưa chắc khái quát hóa tốt, và một cây có train score cao chưa chắc hữu ích. Hãy đọc đường đi đến lá, kiểm tra số mẫu và phân phối nhãn tại lá, giới hạn độ phức tạp bằng validation, rồi đánh giá cuối trên dữ liệu độc lập phù hợp với bài toán thực tế.
