# Diễn giải hệ số, luật cây và quan hệ với scaling

Trong chương **Giải thích mô hình** của học phần **AI_MACHINE_LEARNING**, một mô hình dự đoán tốt vẫn cần được hiểu đúng trước khi sử dụng. Với mô hình tuyến tính, hệ số cho biết dự đoán thay đổi thế nào khi một đặc trưng thay đổi và các yếu tố khác được giữ cố định. Với logistic regression, hệ số tác động lên log-odds; với decision tree, đường đi qua các nút tạo thành một tập điều kiện có thể đọc như luật if–then. Cách diễn giải các đại lượng này phụ thuộc vào đơn vị đo, cách mã hóa biến và preprocessing.

**Scaling** (chuẩn hóa hoặc co giãn đặc trưng) thay đổi thang đo đầu vào. Điều này ảnh hưởng trực tiếp đến độ lớn và cách so sánh hệ số của mô hình tuyến tính, đồng thời có thể thay đổi tác động của regularization. Với decision tree phân chia theo ngưỡng của từng feature, scaling thường không làm thay đổi cấu trúc phân hoạch lý tưởng nếu phép biến đổi đơn điệu giữ nguyên thứ tự giá trị; ngưỡng chỉ chuyển sang đơn vị mới. Vì vậy, không thể dùng cùng một cách giải thích hệ số cho mọi mô hình.

Bài học này trình bày cách đọc hệ số linear regression và logistic regression, quy đổi hệ số sau standardization về đơn vị gốc, đọc luật decision tree, hiểu tác động của scaling lên từng họ mô hình và nhận diện những kết luận dễ gây hiểu nhầm. Ví dụ Python sử dụng scikit-learn để trích hệ số, chuyển đổi đơn vị và in các luật cây.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Diễn giải mô hình là một phần của phân tích: phải kết nối hệ số hoặc luật dự đoán với cách dữ liệu được biến đổi và giới hạn của mô hình.

Sau bài học, bạn có thể:

1. Diễn giải hệ số linear regression theo đơn vị của feature và target.
2. Diễn giải hệ số logistic regression trên log-odds và odds ratio.
3. Phân biệt hệ số thô, hệ số chuẩn hóa và tác động của regularization.
4. Quy đổi hệ số và intercept từ standardized space về đơn vị gốc.
5. Hiểu ảnh hưởng của dummy coding, tương tác và đa cộng tuyến.
6. Đọc đường đi và luật if–then trong decision tree.
7. Giải thích vì sao scaling thường ảnh hưởng đến mô hình tuyến tính nhưng ít ảnh hưởng đến phân hoạch của cây.
8. Tránh suy diễn nhân quả hoặc coi độ lớn hệ số là feature importance tuyệt đối.
9. Trích xuất hệ số và luật cây bằng Python/scikit-learn.

## 1. Mô hình có thể diễn giải được và câu hỏi cần trả lời

### 1.1. Diễn giải là gì?

Diễn giải mô hình là mô tả mối liên hệ giữa đầu vào và đầu ra dự đoán bằng các đại lượng hoặc cấu trúc mà con người có thể kiểm tra, ví dụ:

- Hệ số của linear/logistic regression.
- Ngưỡng chia và đường đi trong decision tree.
- Hệ số tương tác giữa hai feature.
- Dự đoán của một mẫu cụ thể và các điều kiện dẫn đến dự đoán đó.

Một lời giải thích tốt cần nêu rõ:

- Mô hình nào và phiên bản nào?
- Feature được đo bằng đơn vị gì?
- Các feature khác được giữ cố định theo nghĩa nào?
- Đầu ra đang diễn giải là giá trị, log-odds, xác suất hay lớp dự đoán?
- Kết luận áp dụng trong phạm vi dữ liệu nào?

### 1.2. Ba câu hỏi khác nhau

| Câu hỏi | Ví dụ | Công cụ diễn giải |
| --- | --- | --- |
| Quan hệ trung bình trong mô hình là gì? | Doanh thu dự đoán tăng bao nhiêu khi số lượt truy cập tăng một đơn vị? | Hệ số linear regression |
| Xác suất/lớp thay đổi thế nào? | Odds của khách rời bỏ thay đổi bao nhiêu khi số ngày không hoạt động tăng? | Hệ số logistic regression |
| Mô hình áp dụng quy tắc nào? | Nếu nhiệt độ lớn hơn ngưỡng và rung động vượt ngưỡng thì dự đoán lỗi? | Đường đi decision tree |

Không nên dùng câu trả lời của một câu hỏi để thay thế câu trả lời của câu hỏi khác. Hệ số không phải luật if–then; một luật cây không mô tả tác động tuyến tính toàn cục.

### 1.3. Diễn giải mô hình không đồng nghĩa giải thích nhân quả

Hệ số mô tả quan hệ mà mô hình học từ dữ liệu. Nó không tự chứng minh rằng thay đổi feature sẽ gây ra thay đổi target. Các yếu tố gây nhiễu, lựa chọn mẫu, reverse causality và sai số đo có thể tạo ra mối liên hệ không nhân quả.

Ví dụ, mô hình dự đoán chi phí y tế có thể gán hệ số dương cho số lần khám. Điều đó không chứng minh tăng số lần khám làm chi phí tăng theo quan hệ nhân quả đơn giản; mức độ bệnh có thể đồng thời làm tăng số lần khám và chi phí.

### 1.4. Global và local interpretation

- **Global:** mô tả hành vi tổng thể của mô hình, như hệ số, cấu trúc cây hoặc xu hướng trung bình.
- **Local:** giải thích dự đoán của một quan sát cụ thể, như đường đi từ root đến leaf.

Một hệ số global không giải thích đầy đủ từng dự đoán khi mô hình có tương tác, phi tuyến hoặc nhiều nhánh. Một đường đi local của cây cũng không cho biết toàn bộ hành vi trên dữ liệu.

## 2. Linear regression và ý nghĩa của hệ số

### 2.1. Công thức

Với $p$ đặc trưng:

$$
\hat y=\beta_0+\sum_{j=1}^{p}\beta_jx_j.
$$

Trong đó:

- $\hat y$: giá trị target dự đoán.
- $\beta_0$: intercept.
- $\beta_j$: hệ số của feature $x_j$.
- $x_j$: giá trị feature thứ $j$.

### 2.2. Diễn giải một hệ số

Trong mô hình tuyến tính cộng tính, khi tăng $x_j$ một đơn vị và giữ các feature khác không đổi, dự đoán thay đổi:

$$
\Delta\hat y=\beta_j\Delta x_j.
$$

Với $\Delta x_j=1$:

$$
\Delta\hat y=\beta_j.
$$

Ví dụ, nếu target là giá thuê nhà tính bằng triệu đồng/tháng và feature diện tích tính bằng mét vuông, $\beta_{\mathrm{area}}=0,12$ nghĩa là mô hình dự đoán giá thuê tăng 0,12 triệu đồng/tháng khi diện tích tăng 1 m², giữ các feature khác không đổi.

Đây là diễn giải trong mô hình và đơn vị đang dùng; nó không phải tác động nhân quả đã được xác nhận.

### 2.3. Intercept

$\beta_0$ là dự đoán khi tất cả feature bằng 0. Giá trị này có ý nghĩa thực tế nếu điểm 0 nằm trong miền có ý nghĩa.

Ví dụ, intercept dự đoán giá thuê khi diện tích, số phòng ngủ và khoảng cách trung tâm đều bằng 0 có thể không có ý nghĩa. Centering feature quanh giá trị trung bình có thể làm intercept dễ diễn giải hơn.

### 2.4. Đơn vị của hệ số

Đơn vị của $\beta_j$ là:

$$
\frac{\text{đơn vị target}}{\text{đơn vị feature }j}.
$$

Nếu đổi target từ triệu đồng sang nghìn đồng, hệ số và intercept nhân 1.000. Nếu đổi feature diện tích từ m² sang 100 m², hệ số tương ứng thay đổi theo hệ số quy đổi.

Vì vậy, không so sánh độ lớn tuyệt đối của hệ số khi feature có đơn vị hoặc thang đo khác nhau.

### 2.5. Giữ các feature khác cố định

Cụm từ "giữ các feature khác không đổi" là điều kiện của diễn giải hệ số trong mô hình đa biến. Nó mô tả thay đổi có điều kiện trong công thức, không có nghĩa ta đã tìm được các quan sát thực tế giống hệt nhau ở mọi yếu tố khác.

Nếu feature có tương quan mạnh, tổ hợp "tăng một feature và giữ các feature liên quan cố định" có thể hiếm gặp hoặc nằm ngoài miền dữ liệu. Khi đó hệ số vẫn được định nghĩa toán học nhưng diễn giải thực tế cần thận trọng.

## 3. Hệ số logistic regression

### 3.1. Mô hình nhị phân

Logistic regression mô hình hóa log-odds của lớp dương:

$$
\log\frac{p}{1-p}
=\beta_0+\sum_{j=1}^{p}\beta_jx_j,
$$

với $p=P(Y=1\mid X)$.

Hàm logistic chuyển log-odds thành xác suất:

$$
p=\frac{1}{1+\exp(-z)},
\qquad
z=\beta_0+\sum_j\beta_jx_j.
$$

### 3.2. Diễn giải hệ số trên log-odds

Khi tăng $x_j$ một đơn vị và giữ các feature khác không đổi, log-odds thay đổi $\beta_j$:

$$
\Delta\operatorname{logit}(p)=\beta_j.
$$

Hệ số dương làm odds tăng; hệ số âm làm odds giảm. Không diễn giải trực tiếp $\beta_j$ là mức tăng xác suất theo điểm phần trăm.

### 3.3. Odds ratio

Lấy hàm mũ của hệ số:

$$
OR_j=\exp(\beta_j).
$$

Odds ratio cho biết odds được nhân với bao nhiêu khi feature tăng một đơn vị, giữ các feature khác cố định.

Ví dụ:

- $\beta_j=0$: $OR=1$, odds không đổi.
- $\beta_j>0$: $OR>1$, odds tăng.
- $\beta_j<0$: $OR<1$, odds giảm.

Nếu $\beta_j=0,4$, $OR=\exp(0,4)\approx1,49$. Odds tăng khoảng 49% cho mỗi đơn vị feature. Đây không phải xác suất tăng 49 điểm phần trăm.

### 3.4. Xác suất thay đổi không cố định

Vì hàm logistic phi tuyến, cùng một thay đổi log-odds có thể tạo ra mức thay đổi xác suất khác nhau tùy điểm bắt đầu.

Ví dụ, cùng odds ratio 2:

- Xác suất ban đầu 0,10 thành khoảng 0,182.
- Xác suất ban đầu 0,50 thành khoảng 0,667.
- Xác suất ban đầu 0,90 thành khoảng 0,947.

Do đó, để giải thích xác suất của một trường hợp, cần nêu xác suất ban đầu hoặc tính dự đoán ở các giá trị feature cụ thể.

### 3.5. Logistic regression đa lớp

Với multinomial logistic regression, mô hình có một vector hệ số cho mỗi lớp và dùng softmax để tạo xác suất. Hệ số của một lớp ảnh hưởng logit tương đối của lớp đó so với các lớp còn lại, không đơn giản là odds ratio nhị phân độc lập cho mọi cặp lớp.

Khi diễn giải mô hình đa lớp, cần nêu lớp đang xét, quy ước coding và dạng solver/multi-class mà thư viện sử dụng.

## 4. Scaling thay đổi cách đọc hệ số như thế nào?

Scaling đưa feature về thang đo mới. Hai phép biến đổi phổ biến là standardization và min-max scaling.

### 4.1. Standardization

Với feature $x_j$, standardization:

$$
z_j=\frac{x_j-\mu_j}{s_j},
$$

trong đó $\mu_j$ là mean và $s_j$ là standard deviation được tính trên dữ liệu fit.

Sau biến đổi, feature có mean gần 0 và standard deviation gần 1 trên tập dùng để fit scaler.

### 4.2. Hệ số sau standardization

Nếu mô hình tuyến tính được fit trên $z_j$:

$$
\hat y=\beta_0^{(z)}+
\sum_j\beta_j^{(z)}z_j,
$$

thì $\beta_j^{(z)}$ cho biết dự đoán thay đổi bao nhiêu khi feature tăng một standard deviation, giữ các feature chuẩn hóa khác cố định.

Đây là hệ số theo một độ lệch chuẩn của feature, không phải theo một đơn vị gốc.

### 4.3. Quy đổi hệ số về đơn vị gốc

Thay $z_j=(x_j-\mu_j)/s_j$:

$$
\hat y=
\beta_0^{(z)}
+\sum_j\beta_j^{(z)}
\frac{x_j-\mu_j}{s_j}.
$$

Sắp xếp lại:

$$
\hat y=\beta_0^{(x)}+
\sum_j\beta_j^{(x)}x_j,
$$

với:

$$
\beta_j^{(x)}=\frac{\beta_j^{(z)}}{s_j},
$$

và:

$$
\beta_0^{(x)}
=\beta_0^{(z)}
-\sum_j\frac{\beta_j^{(z)}\mu_j}{s_j}.
$$

Sau quy đổi, hệ số có đơn vị target/đơn vị feature gốc. Công thức này áp dụng cho mô hình tuyến tính fit trên feature đã standardize mà không có các biến đổi khác làm thay đổi quan hệ.

### 4.4. So sánh hệ số chuẩn hóa

Hệ số chuẩn hóa có thể giúp so sánh mức thay đổi dự đoán khi mỗi feature tăng một standard deviation. Tuy nhiên:

- Một standard deviation có thể không phải thay đổi có ý nghĩa nghiệp vụ.
- Feature nhị phân có standard deviation phụ thuộc tỷ lệ xuất hiện.
- Các feature tương quan làm hệ số có điều kiện và có thể không ổn định.
- Regularization có thể làm thay đổi hệ số theo cách phụ thuộc scale.

Vì vậy, standardized coefficient là một cách nhìn, không phải thước đo importance phổ quát.

### 4.5. Min-max scaling

Min-max scaling thường biến đổi:

$$
x_j'=\frac{x_j-x_{j,\min}}
{x_{j,\max}-x_{j,\min}}.
$$

Hệ số trên thang mới biểu diễn thay đổi dự đoán khi feature thay đổi một đơn vị trong khoảng đã scale. Nếu khoảng gốc là [min, max] và độ rộng là $r=x_{\max}-x_{\min}$, hệ số đơn vị gốc bằng hệ số trên thang scaled chia cho $r$; intercept cần quy đổi tương ứng.

Min-max scaling nhạy với min/max và outlier. Khi dữ liệu mới vượt ngoài khoảng train, giá trị sau transform có thể nhỏ hơn 0 hoặc lớn hơn 1 nếu không clip.

### 4.6. Centering và intercept

Khi chỉ center feature mà không scale, slope không đổi trong mô hình tuyến tính không regularization, nhưng intercept thay đổi. Intercept sau centering tương ứng với dự đoán tại giá trị feature trung bình, thường dễ diễn giải hơn điểm tất cả feature bằng 0.

## 5. Scaling và regularization

Scaling không chỉ làm thay đổi cách đọc hệ số. Với mô hình có regularization, nó còn thay đổi bài toán tối ưu nếu giữ nguyên strength của penalty.

### 5.1. L1 và L2 penalty

Một objective điển hình:

$$
J(\beta)=
\mathcal L(\beta)
+\lambda\sum_j|\beta_j|
$$

cho L1, hoặc:

$$
J(\beta)=
\mathcal L(\beta)
+\lambda\sum_j\beta_j^2
$$

cho L2.

Penalty áp trực tiếp lên độ lớn hệ số. Nếu feature có đơn vị rất lớn, hệ số có thể nhỏ chỉ vì scale, và penalty có thể đối xử khác nhau giữa các feature.

### 5.2. Vì sao scaling quan trọng với regularization?

Giả sử một feature đo bằng đồng có giá trị hàng triệu, còn feature khác đo bằng tỷ lệ từ 0 đến 1. Để tạo tác động tương tự lên dự đoán, hệ số của feature tiền tệ có thể rất nhỏ. Penalty trên hệ số thô khi đó không tương đương mức regularization trên tác động của từng feature.

Standardization giúp đưa feature về scale gần nhau trước khi regularization, làm penalty bớt phụ thuộc đơn vị đo. Tuy nhiên, cách chuẩn hóa cũng là một lựa chọn mô hình hóa và cần được fit trong pipeline.

### 5.3. Scaling có thể làm thay đổi nghiệm

Trong mô hình tuyến tính không regularization, biến đổi affine có thể được bù bằng hệ số/intercept mới để giữ nguyên dự đoán nếu dữ liệu và phép biến đổi được xử lý nhất quán.

Với regularization, penalty trên hệ số mới có thể khác penalty trên hệ số cũ. Vì thế, fit trên feature thô và fit trên feature standardized với cùng lambda hoặc cùng C có thể cho dự đoán khác nhau.

### 5.4. L1 và lựa chọn feature

L1 có thể đẩy một số hệ số về 0. Khi feature chưa scale, feature có đơn vị lớn/nhỏ khác nhau có thể bị phạt không tương xứng. Cần scale trước L1 regularization và diễn giải feature được giữ lại trong bối cảnh tương quan giữa các feature.

### 5.5. Hệ số bằng 0 không chứng minh feature vô ích

Một feature có thể bị L1 loại vì thông tin trùng với feature khác. Nếu hai feature tương quan cao, mô hình có thể chọn một trong số chúng tùy split, seed hoặc strength penalty. Hệ số bằng 0 chỉ phản ánh nghiệm của mô hình và dữ liệu cụ thể.

## 6. Mã hóa biến phân loại và biến nhị phân

Hệ số chỉ có nghĩa khi biết cách feature được mã hóa.

### 6.1. One-hot encoding và nhóm tham chiếu

Giả sử feature region có ba giá trị Bắc, Trung, Nam. One-hot encoding với một nhóm tham chiếu có thể tạo:

- region_Trung
- region_Nam

Nếu Bắc là nhóm tham chiếu, hệ số của region_Trung mô tả chênh lệch dự đoán giữa Trung và Bắc, giữ các feature khác cố định. Hệ số của region_Nam là chênh lệch Nam so với Bắc.

Nếu giữ tất cả dummy và có intercept, các cột có thể phụ thuộc tuyến tính hoàn hảo (dummy variable trap). Dùng drop-first hoặc cách mã hóa tương đương để chọn nhóm tham chiếu.

### 6.2. Biến nhị phân

Với feature 0/1, hệ số trong mô hình tuyến tính là chênh lệch dự đoán giữa nhóm 1 và nhóm 0, khi các feature khác cố định.

Trong logistic regression, exp(beta) là odds ratio giữa nhóm 1 và nhóm 0, có điều kiện theo các feature khác.

Nếu standardize biến nhị phân, hệ số mới là tác động theo một standard deviation của biến 0/1; nó không còn trực tiếp là chênh lệch 0→1. Để diễn giải dễ hiểu, có thể quy đổi về coding gốc.

### 6.3. Thứ tự nhóm tham chiếu

Thay đổi nhóm tham chiếu làm thay đổi các hệ số dummy, dù dự đoán của mô hình tương đương nếu mã hóa nhất quán. Vì vậy, báo cáo phải nêu rõ nhóm tham chiếu.

### 6.4. Biến ordinal

Nếu mã hóa mức độ thấp/trung bình/cao thành 1/2/3, mô hình tuyến tính giả định khoảng cách từ thấp đến trung bình bằng khoảng cách từ trung bình đến cao. Nếu giả định này không hợp lý, cân nhắc one-hot hoặc encoding phù hợp.

## 7. Tương tác, phi tuyến và đa cộng tuyến

### 7.1. Tương tác giữa hai feature

Mô hình có interaction:

$$
\hat y=\beta_0+\beta_1x_1+\beta_2x_2
+\beta_3x_1x_2.
$$

Tác động biên của $x_1$:

$$
\frac{\partial\hat y}{\partial x_1}
=\beta_1+\beta_3x_2.
$$

Vì vậy, $\beta_1$ không còn là tác động cố định của $x_1$ trên mọi mức $x_2$; nó là slope khi $x_2=0$. Centering feature có thể làm điểm tham chiếu dễ hiểu hơn.

### 7.2. Phi tuyến

Nếu thêm $x^2$:

$$
\hat y=\beta_0+\beta_1x+\beta_2x^2,
$$

thì:

$$
\frac{d\hat y}{dx}=\beta_1+2\beta_2x.
$$

Không diễn giải $\beta_1$ là tác động toàn cục. Nó là slope tại $x=0$; tác động thay đổi theo giá trị x.

### 7.3. Đa cộng tuyến

Multicollinearity xảy ra khi các feature có quan hệ tuyến tính mạnh. Hệ quả:

- Hệ số có thể dao động lớn khi thay mẫu hoặc feature set.
- Dấu hệ số có thể đổi dù metric dự đoán gần như không đổi.
- Khoảng tin cậy của hệ số có thể rộng trong mô hình suy luận thống kê.
- Khó tách riêng phần đóng góp của các feature tương quan.

Các cách kiểm tra gồm correlation matrix, condition number và variance inflation factor (VIF) trong bối cảnh phù hợp.

### 7.4. Cách xử lý và diễn giải

- Xem xét feature nào đo cùng một khái niệm.
- Dùng kiến thức miền để chọn biến đại diện.
- Centering trước khi tạo interaction có thể giảm tương quan không cần thiết giữa main effect và interaction.
- Regularization có thể ổn định dự đoán nhưng không tự làm cho diễn giải nhân quả đáng tin.
- Báo rằng hệ số là quan hệ có điều kiện và nhạy với đặc tả mô hình.

Không xóa feature chỉ vì correlation cao mà chưa kiểm tra mục tiêu, chất lượng đo và ý nghĩa nghiệp vụ.

## 8. Đọc luật của decision tree

Decision tree chia không gian feature thành các vùng bằng các điều kiện tại từng node. Mỗi đường đi từ root đến leaf tương ứng một luật if–then.

### 8.1. Cấu trúc cây

- **Root node:** node bắt đầu, chứa toàn bộ mẫu train.
- **Internal node:** kiểm tra một feature so với ngưỡng hoặc điều kiện.
- **Branch:** nhánh đúng/sai của điều kiện.
- **Leaf:** vùng cuối cùng, đưa ra dự đoán hoặc phân phối lớp.

Ví dụ:

~~~text
IF temperature <= 80
    IF vibration <= 0.4
        THEN predict normal
    ELSE
        THEN predict warning
ELSE
    IF pressure <= 12
        THEN predict warning
    ELSE
        THEN predict failure
~~~

Mỗi nhánh bổ sung một điều kiện. Một mẫu đi theo đúng một đường từ root đến leaf.

### 8.2. Luật là phép hội các điều kiện

Một đường đi có thể viết:

$$
(x_1\le t_1)\land(x_3>t_3)
\land(x_2\le t_2)\Rightarrow \hat y=c.
$$

Tất cả điều kiện trên đường đi phải đúng để mẫu tới leaf đó. Nếu một điều kiện sai, mẫu đi sang nhánh còn lại.

### 8.3. Diễn giải ngưỡng

Giả sử cây có điều kiện monthly_usage <= 120. Nếu monthly_usage đo bằng kWh/tháng, ngưỡng 120 có đơn vị kWh/tháng. Không thể diễn giải ngưỡng mà bỏ qua đơn vị, cách tổng hợp và thời điểm đo feature.

Nếu feature được chuẩn hóa trước khi fit cây, threshold trong cây nằm trên thang chuẩn hóa. Cần quy đổi về đơn vị gốc trước khi trình bày với người dùng nghiệp vụ.

### 8.4. Leaf của classification

Leaf classification lưu phân phối lớp của các mẫu train đi tới leaf. Dự đoán lớp thường là lớp có tỷ lệ lớn nhất; predict_proba trả xác suất dựa trên phân phối lớp ở leaf theo cách triển khai của estimator.

Ví dụ một leaf có 80 mẫu lớp A và 20 mẫu lớp B thì tỷ lệ quan sát là 80% và 20%. Nếu cây dùng sample_weight hoặc class_weight, cách tính leaf distribution có thể dựa trên trọng số.

Không nên hiểu xác suất của leaf là xác suất đã calibrated trong production. Leaf ít mẫu thường có xác suất thô rất cực đoan; cần đánh giá calibration trên dữ liệu độc lập.

### 8.5. Leaf của regression

Với regression tree, dự đoán ở leaf thường là giá trị trung bình target của các mẫu train rơi vào leaf (hoặc giá trị tổng hợp theo trọng số tùy criterion/estimator). Mọi điểm trong cùng leaf nhận cùng dự đoán, tạo thành hàm dự đoán từng đoạn.

### 8.6. Độ sâu và độ dài luật

Cây sâu thường tạo luật dài và chi tiết hơn. Điều này có thể tăng độ phù hợp trên train nhưng làm khó giải thích và tăng overfit.

Các tham số ảnh hưởng:

- max_depth: giới hạn độ sâu.
- min_samples_split: số mẫu tối thiểu để tách node.
- min_samples_leaf: số mẫu tối thiểu tại leaf.
- max_leaf_nodes: giới hạn số leaf.
- ccp_alpha: pruning theo cost-complexity.

Một cây nông thường dễ trình bày hơn, nhưng vẫn cần kiểm tra hiệu năng và các nhóm lỗi.

## 9. Feature importance trong decision tree

### 9.1. Impurity-based importance

Decision tree có thể cộng mức giảm impurity do các split trên từng feature, có trọng số theo số mẫu đi qua node. Tổng các mức giảm được chuẩn hóa thành feature importance.

Giá trị này trả lời feature đã giúp cây giảm impurity bao nhiêu trong quá trình xây dựng cây, không phải mức thay đổi dự đoán khi can thiệp vào feature.

### 9.2. Giới hạn

Impurity-based importance có thể:

- Ưu tiên feature liên tục hoặc có nhiều giá trị phân biệt vì có nhiều cơ hội tạo split.
- Chia sẻ hoặc phân tán importance giữa các feature tương quan.
- Phụ thuộc dữ liệu train, độ sâu và hyperparameter của cây.
- Không thể hiện chiều tác động một cách trực tiếp.

Không dùng thứ hạng này như bằng chứng nhân quả hoặc kết luận rằng feature có importance thấp không cần thiết.

### 9.3. Permutation importance

Permutation importance đo mức giảm metric khi xáo trộn một feature trên tập đánh giá:

$$
I_j=M(X,y)-M(\operatorname{permute}(X_j),y)
$$

với metric càng cao càng tốt. Nếu metric là loss càng thấp càng tốt, quy ước dấu cần được điều chỉnh.

Permutation importance phụ thuộc metric, tập đánh giá và cách xáo trộn. Khi các feature tương quan, xáo trộn một feature có thể không làm giảm nhiều hiệu năng vì feature khác mang thông tin tương tự.

### 9.4. Importance và luật cây là hai góc nhìn khác nhau

Feature importance là tóm tắt toàn cây; luật root-to-leaf là điều kiện của một vùng cụ thể. Một feature có importance cao không nhất thiết xuất hiện trong đường đi của một mẫu cụ thể. Một feature có importance thấp vẫn có thể quyết định một số leaf quan trọng.

## 10. Scaling ảnh hưởng đến decision tree như thế nào?

### 10.1. Cây dựa trên thứ tự và ngưỡng

Decision tree phân chia feature số bằng điều kiện:

$$
x_j\le t.
$$

Nếu biến đổi feature bằng phép affine đơn điệu tăng:

$$
x_j'=a x_j+b,\qquad a>0,
$$

thì:

$$
x_j\le t
\iff
x_j'\le at+b.
$$

Thứ tự các giá trị được giữ nguyên, do đó tập mẫu ở hai phía của một split tương ứng không đổi trong điều kiện số học lý tưởng.

### 10.2. Standardization không thường cải thiện cây

Với decision tree axis-aligned, StandardScaler không cần thiết chỉ để đưa feature về cùng scale. Một feature đo bằng đồng và feature đo bằng mét vẫn có thể được chia theo ngưỡng riêng của chúng.

Scaling thường cần thiết hơn với thuật toán dựa trên khoảng cách, dot product hoặc gradient optimization, như KNN, SVM RBF và nhiều mô hình tuyến tính/neural network.

### 10.3. Ngưỡng cây sau scaling

Nếu cây được fit trên feature standardized:

$$
z_j=\frac{x_j-\mu_j}{s_j},
$$

và node dùng $z_j\le t_z$, ngưỡng trên đơn vị gốc là:

$$
x_j\le t_zs_j+\mu_j.
$$

Phải dùng đúng mean và scale của scaler đã fit. Không tính lại từ dữ liệu test hoặc dữ liệu production.

### 10.4. Khi nào scaling có thể tạo khác biệt nhỏ?

Trong tính toán thực tế, sai số số học, giá trị trùng nhau, tie giữa các split hoặc cách tiền xử lý dữ liệu có thể làm cấu trúc cây khác nhẹ. Phép biến đổi không đơn điệu, clipping, binning hoặc làm tròn có thể thay đổi thứ tự/nhóm giá trị và làm thay đổi phân hoạch.

Vì vậy, phát biểu chính xác là: scaling đơn điệu tăng thường không cần thiết cho cây và về lý thuyết giữ nguyên các phân hoạch khả thi; vẫn nên kiểm tra nếu pipeline có thêm phép biến đổi làm mất thông tin.

### 10.5. Scaling và các mô hình khác

| Họ mô hình | Mức nhạy với scale | Lý do |
| --- | --- | --- |
| Linear/logistic regression không regularization | Dự đoán có thể được quy đổi tương đương | Hệ số/intercept bù lại phép affine |
| Ridge/Lasso/Elastic Net | Thường nhạy | Penalty tác động lên hệ số |
| KNN | Nhạy mạnh | Khoảng cách bị feature scale lớn chi phối |
| SVM RBF | Nhạy mạnh | Kernel dùng khoảng cách |
| Neural network | Thường nhạy | Gradient và tối ưu phụ thuộc scale đầu vào |
| PCA | Nhạy | Variance lớn có thể chi phối principal components |
| Axis-aligned decision tree | Thường ít nhạy với scaling đơn điệu | Split dựa trên thứ tự và threshold |
| Random forest/gradient-boosted trees | Thường ít nhạy với scaling đơn điệu | Tập hợp các split dạng cây |

Không áp dụng kết luận này cho mọi biến đổi. One-hot encoding, feature engineering, clipping hoặc binning có thể làm thay đổi thông tin và cấu trúc mô hình.

## 11. Quy trình diễn giải mô hình có scaling

Để giải thích đúng hệ số hoặc luật cây, cần truy vết toàn bộ preprocessing đã fit.

### 11.1. Ghi lại pipeline

Lưu:

- Tên và phiên bản estimator.
- Danh sách feature và thứ tự cột.
- Đơn vị gốc của feature.
- Cách xử lý missing và categorical.
- Scaler cùng mean/scale hoặc min/max đã fit.
- Hệ số, intercept hoặc cấu trúc cây.
- Phiên bản dữ liệu và thời điểm fit.

Không dùng scaler được fit lại trên dữ liệu mới để quy đổi hệ số của mô hình cũ.

### 11.2. Diễn giải hệ số chuẩn hóa

Quy trình:

1. Xác định feature nào được scale.
2. Lấy đúng scale và mean từ scaler đã fit.
3. Báo hệ số chuẩn hóa nếu câu hỏi là thay đổi theo một standard deviation.
4. Quy đổi về đơn vị gốc nếu người đọc cần hiểu theo đơn vị nghiệp vụ.
5. Quy đổi intercept cùng hệ số.
6. Ghi rõ các feature khác được giữ cố định.

### 11.3. Diễn giải cây đã scale

Nếu cây nằm sau StandardScaler:

1. Xác định feature của node từ chỉ số trong tree.
2. Đọc threshold trên thang chuẩn hóa.
3. Dùng đúng mean/scale của feature đó để quy đổi threshold.
4. Giữ nguyên chiều điều kiện vì StandardScaler có scale dương.
5. Ghi đơn vị và định nghĩa feature gốc.

### 11.4. Diễn giải sau feature engineering

Một hệ số của feature ratio, log, polynomial hoặc interaction có ý nghĩa trên feature đã tạo. Muốn giải thích theo biến gốc, cần dùng đúng phép biến đổi và có thể phải tính tác động biên tại một giá trị cụ thể.

Ví dụ hệ số của log(income) không có nghĩa tăng một đồng thu nhập làm target tăng một lượng cố định. Với feature log, thay đổi tương đối của income thường phù hợp hơn thay đổi tuyệt đối.

### 11.5. Lưu ý với target scaling

Nếu cả target y cũng được standardize:

$$
y'=\frac{y-\mu_y}{s_y},
$$

thì hệ số chuẩn hóa của mô hình có đơn vị standard deviation của target trên standard deviation của feature. Để quy đổi về đơn vị gốc khi cả X và y đã scale:

$$
\beta_j^{(raw)}
=\frac{s_y}{s_j}\beta_j^{(scaled)}.
$$

Intercept cần quy đổi cả mean của target và các mean feature. Nếu chỉ scale X mà không scale y, dùng công thức ở phần 4.3.

## 12. Giới hạn khi diễn giải hệ số và luật cây

### 12.1. Hệ số không phải độ quan trọng tuyệt đối

Độ lớn hệ số phụ thuộc:

- Đơn vị và scale.
- Phân phối và độ biến thiên của feature.
- Các feature khác trong mô hình.
- Regularization và cách mã hóa.
- Tương quan và chất lượng đo.

Một feature có hệ số nhỏ không nhất thiết ít quan trọng; nó có thể dùng đơn vị rất lớn hoặc chia sẻ thông tin với feature khác.

### 12.2. Dấu hệ số không phải quan hệ đơn biến

Hệ số đa biến là quan hệ có điều kiện theo các feature còn lại. Dấu của nó có thể khác tương quan đơn biến do confounding, suppression hoặc multicollinearity.

Không kết luận "feature tăng thì target luôn tăng" nếu mô hình có interaction, nonlinear terms hoặc miền dữ liệu giới hạn.

### 12.3. Hệ số và luật không chứng minh nhân quả

Mô hình dự đoán có thể dùng proxy của nguyên nhân thực sự. Cần thiết kế nghiên cứu nhân quả, kiểm soát confounder và giả định nhận dạng riêng nếu muốn kết luận tác động can thiệp.

### 12.4. Luật cây có thể không ổn định

Một thay đổi nhỏ trong dữ liệu có thể làm cây chọn feature hoặc threshold khác, nhất là khi nhiều split có impurity gain gần nhau. Cây sâu còn có thể tạo leaf ít mẫu.

Nên kiểm tra:

- Số mẫu hỗ trợ mỗi leaf.
- Độ ổn định của feature/split qua bootstrap hoặc seed.
- Hiệu năng validation/test.
- Các mẫu gần threshold.
- Khả năng giải thích và tính hợp lệ nghiệp vụ của luật.

### 12.5. Luật ngắn không chắc đúng ngoài dữ liệu

Một luật if–then dễ đọc chỉ mô tả hành vi của mô hình trong vùng dữ liệu tương ứng. Nó không bảo đảm đúng trong miền chưa thấy hoặc khi quan hệ dữ liệu thay đổi.

### 12.6. Feature importance không nói chiều tác động

Impurity importance hoặc permutation importance thường là độ lớn tác động lên metric/impurity theo một quy ước. Chúng không tự cho biết feature tăng làm dự đoán tăng hay giảm. Muốn hiểu chiều, cần xem hệ số, luật, partial dependence hoặc các dự đoán cụ thể phù hợp.

## 13. Thực hành Python: quy đổi hệ số Linear Regression

Ví dụ tạo dữ liệu với feature có đơn vị và scale khác nhau. Ta fit StandardScaler cùng LinearRegression trong một Pipeline, sau đó quy đổi hệ số về đơn vị gốc.

~~~python
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression

rng = np.random.default_rng(42)
n = 1200

area_m2 = rng.uniform(35, 220, n)
distance_km = rng.uniform(0.5, 35, n)
rooms = rng.integers(1, 7, n)

X = np.column_stack([area_m2, distance_km, rooms])
feature_names = ["area_m2", "distance_km", "rooms"]

# Target tinh bang trieu dong/thang.
y = (
    0.12 * area_m2
    - 0.8 * distance_km
    + 3.0 * rooms
    + rng.normal(0, 4, n)
)

model = make_pipeline(
    StandardScaler(),
    LinearRegression(),
)
model.fit(X, y)

scaler = model.named_steps["standardscaler"]
regression = model.named_steps["linearregression"]

coef_scaled = regression.coef_
intercept_scaled = regression.intercept_

# Quy doi ve don vi feature goc.
coef_original = coef_scaled / scaler.scale_
intercept_original = (
    intercept_scaled
    - np.sum(coef_scaled * scaler.mean_ / scaler.scale_)
)

print("Coefficients per one standard deviation:")
for name, value in zip(feature_names, coef_scaled):
    print(name, value)

print("\nCoefficients in original units:")
for name, value in zip(feature_names, coef_original):
    print(name, value)
print("Original-unit intercept:", intercept_original)

# Kiem tra hai bieu dien cho cung du doan.
pred_scaled = model.predict(X)
pred_original = intercept_original + X @ coef_original
print(
    "Maximum prediction difference:",
    np.max(np.abs(pred_scaled - pred_original)),
)
~~~

### 13.1. Cách đọc kết quả

- coef_scaled cho biết thay đổi dự đoán theo một standard deviation của từng feature.
- coef_original có đơn vị triệu đồng/tháng trên m², km hoặc số phòng.
- intercept_original là dự đoán tại điểm mọi feature gốc bằng 0; điểm này có thể nằm ngoài miền dữ liệu và không nhất thiết có ý nghĩa nghiệp vụ.
- Sai khác dự đoán tối đa giữa hai cách biểu diễn nên gần sai số số học.

Ví dụ giả lập chỉ minh họa phép quy đổi. Dữ liệu thật có thể có tương quan, phi tuyến và biến bị bỏ sót.

## 14. Thực hành Python: diễn giải hệ số Logistic Regression

Ví dụ dưới đây fit logistic regression với StandardScaler, sau đó tính odds ratio cho một standard deviation và quy đổi hệ số về đơn vị feature gốc.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

X, y = make_classification(
    n_samples=3000,
    n_features=6,
    n_informative=4,
    n_redundant=1,
    weights=[0.8, 0.2],
    random_state=42,
)
feature_names = [
    "usage", "tenure", "complaints",
    "delay", "balance", "activity",
]

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)
model.fit(X, y)

scaler = model.named_steps["standardscaler"]
logistic = model.named_steps["logisticregression"]

coef_scaled = logistic.coef_[0]
coef_original = coef_scaled / scaler.scale_
intercept_original = (
    logistic.intercept_[0]
    - np.sum(coef_scaled * scaler.mean_ / scaler.scale_)
)
odds_ratio_per_sd = np.exp(coef_scaled)
odds_ratio_per_unit = np.exp(coef_original)

for i, name in enumerate(feature_names):
    print(
        name,
        "coef per SD=", coef_scaled[i],
        "OR per SD=", odds_ratio_per_sd[i],
        "coef per original unit=", coef_original[i],
        "OR per original unit=", odds_ratio_per_unit[i],
    )
print("Original-unit intercept:", intercept_original)
~~~

### 14.1. Diễn giải

- coef_scaled là thay đổi log-odds khi feature tăng một standard deviation.
- exp(coef_scaled) là odds ratio cho thay đổi một standard deviation.
- coef_original là thay đổi log-odds cho một đơn vị feature gốc.
- exp(coef_original) là odds ratio cho một đơn vị feature gốc.
- intercept_original là intercept sau khi quy đổi cả mean và scale về đơn vị feature gốc.

Vì dữ liệu ví dụ được tạo ngẫu nhiên và có feature tương quan, dấu/độ lớn hệ số chỉ minh họa. Với dữ liệu thật, phải ghi rõ class dương, coding, scale và các feature được giữ cố định.

## 15. Thực hành Python: trích xuất luật decision tree

Ví dụ dùng decision tree classification với ba feature. Ta in toàn bộ luật, lấy leaf của một mẫu và xem phân phối xác suất do leaf trả về.

~~~python
from sklearn.datasets import make_classification
from sklearn.tree import DecisionTreeClassifier, export_text
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=1500,
    n_features=3,
    n_informative=3,
    n_redundant=0,
    n_repeated=0,
    n_classes=2,
    random_state=42,
)
feature_names = ["temperature", "vibration", "pressure"]

# Cay duoc fit sau StandardScaler de minh hoa threshold tren scale moi.
pipeline = make_pipeline(
    StandardScaler(),
    DecisionTreeClassifier(
        max_depth=3,
        min_samples_leaf=20,
        random_state=42,
    ),
)
pipeline.fit(X, y)

scaler = pipeline.named_steps["standardscaler"]
tree = pipeline.named_steps["decisiontreeclassifier"]

print("Rules on standardized features:")
print(export_text(tree, feature_names=feature_names))

# Quy doi threshold cua root node ve don vi feature goc.
root_feature_index = tree.tree_.feature[0]
root_threshold_scaled = tree.tree_.threshold[0]
root_threshold_original = (
    root_threshold_scaled * scaler.scale_[root_feature_index]
    + scaler.mean_[root_feature_index]
)
root_feature_name = feature_names[root_feature_index]
print(
    "Root split in original units:",
    root_feature_name,
    "<=",
    root_threshold_original,
)

# Lay leaf va phan phoi lop cho mot quan sat.
sample_index = 0
X_sample_scaled = scaler.transform(X[[sample_index]])
leaf_id = tree.apply(X_sample_scaled)[0]
class_probability = pipeline.predict_proba(X[[sample_index]])[0]
print("Sample leaf:", leaf_id)
print("Class probabilities:", class_probability)
~~~

### 15.1. Cách đọc kết quả

- export_text hiển thị điều kiện trên feature đã chuẩn hóa.
- Root threshold được quy đổi về đơn vị gốc bằng đúng mean/scale đã fit.
- apply trả leaf ID mà mẫu đi tới.
- predict_proba trả phân phối lớp của leaf cho mẫu đó.
- Muốn giải thích một dự đoán, lần theo mọi điều kiện từ root đến leaf, không chỉ nêu root split.

Nếu cây fit trực tiếp trên feature gốc, threshold trong export_text đã ở đơn vị gốc. Với cây nhiều node, quy đổi từng threshold theo feature tương ứng.

## 16. Quy trình diễn giải một mô hình trong thực tế

### 16.1. Xác định đầu ra

Trước tiên, xác định:

- Regression: target dự đoán có đơn vị gì?
- Binary classification: lớp dương là gì, hệ số trên log-odds hay xác suất?
- Multiclass: hệ số đang thuộc lớp nào và so với quy ước nào?
- Decision tree: đang đọc luật của leaf nào và xác suất/lớp dự đoán là gì?

### 16.2. Kiểm tra preprocessing

Đọc pipeline để biết:

- Feature nào được standardize/min-max scale.
- Feature nào được log hoặc biến đổi phi tuyến.
- Dummy encoding và nhóm tham chiếu.
- Có interaction hoặc polynomial features không.
- Missing values được xử lý ra sao.

### 16.3. Chọn cách trình bày

Với linear regression:

- Hệ số theo đơn vị gốc.
- Hệ số chuẩn hóa nếu cần so sánh theo một standard deviation.
- Intercept và miền dữ liệu có ý nghĩa.

Với logistic regression:

- Hệ số log-odds.
- Odds ratio cho một đơn vị hoặc một standard deviation.
- Xác suất ở một số giá trị feature minh họa nếu người đọc cần hiểu probability.

Với decision tree:

- Đường đi root-to-leaf.
- Ngưỡng và đơn vị feature.
- Số mẫu hỗ trợ leaf và phân phối lớp.
- Giới hạn độ sâu và độ ổn định của luật.

### 16.4. Kiểm tra tính ổn định

Lặp fit trên các split/seed hợp lý hoặc bootstrap để xem:

- Hệ số có đổi dấu/đổi độ lớn mạnh không?
- Feature nào được giữ lại trong L1?
- Root split và các threshold có ổn định không?
- Leaf quan trọng có đủ mẫu không?
- Metric và lỗi theo nhóm có thay đổi không?

Nếu lời giải thích thay đổi nhiều giữa các lần fit, cần nói rõ sự không ổn định thay vì chọn một lần chạy thuận tiện.

### 16.5. Viết kết luận có điều kiện

Một kết luận tốt nên có dạng:

"Trong mô hình logistic regression đã fit, khi giữ các feature khác cố định, tăng thời gian không hoạt động thêm 7 ngày làm odds dự đoán rời bỏ nhân với exp(7 beta). Đây là quan hệ có điều kiện trong dữ liệu và mô hình hiện tại, không chứng minh tác động nhân quả."

Với cây:

"Trong cây phiên bản này, các quan sát có nhiệt độ trên ngưỡng A và rung động trên ngưỡng B đi tới leaf L, nơi tỷ lệ lớp lỗi trong train leaf là q. Luật mô tả vùng dự đoán của cây, không phải quy tắc vật lý đã được xác nhận."

## 17. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách diễn giải tốt hơn |
| --- | --- | --- |
| So sánh hệ số thô của feature khác đơn vị | Độ lớn phụ thuộc đơn vị đo | Dùng đơn vị gốc rõ ràng hoặc standardized coefficient có ngữ cảnh |
| Gọi hệ số logistic là phần trăm xác suất | Hệ số tác động log-odds | Dùng odds ratio hoặc tính xác suất tại điểm cụ thể |
| Bỏ qua intercept | Intercept phụ thuộc điểm zero của feature | Nêu miền giá trị và ý nghĩa của điểm tham chiếu |
| Xem standardized coefficient là importance tuyệt đối | SD và tương quan khác nhau giữa feature | Xem cùng phân phối, uncertainty và mục tiêu |
| Diễn giải hệ số như tác động nhân quả | Mô hình quan sát không tự nhận dạng nhân quả | Nêu quan hệ có điều kiện và giả định |
| Bỏ qua nhóm tham chiếu của dummy | Hệ số là chênh lệch so với nhóm gốc | Ghi rõ reference category |
| Diễn giải main effect khi có interaction như slope cố định | Slope phụ thuộc feature tương tác | Tính tác động biên tại giá trị cụ thể |
| Bỏ qua multicollinearity | Hệ số có thể không ổn định | Kiểm tra tương quan, VIF và độ nhạy |
| Nghĩ scaling luôn làm cây tốt hơn | Split cây dựa trên thứ tự feature | Scaling thường không cần thiết cho axis-aligned tree |
| Đọc threshold cây đã scale như đơn vị gốc | Threshold nằm trên transformed feature | Quy đổi bằng mean/scale của scaler đã fit |
| Xem leaf probability là calibration production | Leaf có thể ít mẫu và prior train khác production | Đánh giá calibration trên dữ liệu độc lập |
| Xem impurity importance là chiều tác động | Importance không mang dấu | Kết hợp hệ số, luật hoặc phân tích dự đoán |
| Coi một luật cây ngắn là đúng ngoài miền | Luật chỉ mô tả mô hình trong vùng dữ liệu | Kiểm tra support, test và domain |
| Bỏ qua feature engineering | Hệ số thuộc feature đã biến đổi | Quy đổi/diễn giải theo phép biến đổi |
| Dùng scaler fit trên test để quy đổi hệ số | Làm sai tham chiếu và rò rỉ thông tin | Dùng đúng scaler thuộc pipeline đã fit |

## 18. Bài tập tự luyện

### Bài 1 — Hệ số linear regression

Một mô hình dự đoán giá thuê nhà (triệu đồng/tháng) có hệ số diện tích là 0,15, với diện tích đo bằng m².

a. Diễn giải hệ số.

b. Dự đoán thay đổi bao nhiêu khi diện tích tăng 20 m², giữ feature khác cố định?

c. Vì sao không thể kết luận tăng diện tích gây tăng giá thuê đúng bằng con số này?

### Bài 2 — Hệ số logistic và odds ratio

Một logistic regression có hệ số số ngày trễ thanh toán là 0,2.

a. Tính odds ratio cho một ngày tăng thêm.

b. Tính odds ratio xấp xỉ cho 5 ngày tăng thêm.

c. Vì sao không thể nói xác suất vỡ nợ tăng 22%?

### Bài 3 — Quy đổi hệ số standardization

Một feature có mean 50, standard deviation 10. Hệ số sau standardization là 3, target không được scale.

a. Hệ số theo một đơn vị feature gốc là bao nhiêu?

b. Nếu intercept standardized là 20 và chỉ có feature này, intercept gốc bằng bao nhiêu?

c. Dự đoán có thay đổi sau quy đổi không?

### Bài 4 — Scaling và regularization

Hai feature đo bằng đồng và tỷ lệ 0–1 được đưa vào Lasso mà không scale.

a. Vì sao penalty có thể không công bằng theo đơn vị?

b. Standardization giúp gì?

c. Vì sao cùng alpha sau khi scale có thể tạo mô hình khác?

### Bài 5 — Dummy encoding

Một feature khu vực có ba nhóm Bắc, Trung, Nam; Bắc là nhóm tham chiếu. Hệ số Trung là 2,5 trong linear regression.

a. Diễn giải hệ số.

b. Nếu đổi nhóm tham chiếu sang Nam, hệ số dummy có thay đổi không?

c. Vì sao cần ghi rõ reference category?

### Bài 6 — Interaction

Mô hình có:

$$
\hat y=10+2x_1+3x_2+0,5x_1x_2.
$$

a. Tác động biên của x1 là gì?

b. Tại x2=4, slope theo x1 bằng bao nhiêu?

c. Vì sao hệ số 2 không phải tác động cố định của x1?

### Bài 7 — Đọc luật cây

Một cây có đường đi:

- temperature > 80.
- vibration <= 0,4.
- leaf dự đoán lớp warning.

a. Viết luật if–then.

b. Nếu vibration = 0,5 thì mẫu có tới leaf này không?

c. Cần biết thêm gì để đánh giá độ tin cậy của leaf?

### Bài 8 — Scaling threshold của cây

Một feature có mean 100, standard deviation 20. Cây dùng ngưỡng standardized z <= 1,5.

a. Quy đổi ngưỡng về đơn vị gốc.

b. Nếu feature gốc bằng 125, mẫu đi nhánh nào?

c. Vì sao scaling đơn điệu không thường làm thay đổi phân hoạch của cây?

### Bài 9 — Diễn giải hệ số không ổn định

Hai feature tương quan mạnh. Qua nhiều split, hệ số của feature A đổi dấu nhưng validation score gần như giữ nguyên.

a. Hiện tượng nào có thể giải thích?

b. Vì sao không nên diễn giải dấu hệ số như quan hệ đơn biến?

c. Đề xuất cách kiểm tra độ ổn định.

### Gợi ý tự đối chiếu

1. (a) Dự đoán tăng 0,15 triệu đồng/tháng cho mỗi m² tăng, giữ feature khác cố định. (b) Tăng 3 triệu đồng/tháng. (c) Hệ số mô tả mô hình quan sát; confounding và lựa chọn mẫu có thể tồn tại.
2. (a) exp(0,2) ≈ 1,22. (b) exp(1) ≈ 2,72. (c) Odds khác xác suất; mức thay đổi xác suất phụ thuộc xác suất ban đầu.
3. (a) 3/10 = 0,3. (b) 20 - 3×50/10 = 5. (c) Không; chỉ biểu diễn lại cùng hàm dự đoán.
4. (a) Penalty tác động lên độ lớn hệ số, vốn phụ thuộc đơn vị. (b) Đưa feature về scale gần nhau. (c) Regularization penalty trên hệ số mới khác penalty trong tọa độ cũ.
5. (a) Dự đoán của nhóm Trung cao hơn Bắc 2,5 đơn vị target khi giữ feature khác cố định. (b) Có. (c) Hệ số là contrast so với nhóm tham chiếu.
6. (a) 2 + 0,5x2. (b) 4. (c) Slope phụ thuộc x2.
7. (a) IF temperature > 80 AND vibration <= 0,4 THEN predict warning. (b) Không, đi nhánh vibration > 0,4. (c) Số mẫu leaf, class distribution, metric và độ ổn định.
8. (a) 1,5×20 + 100 = 130. (b) 125 <= 130 nên đi nhánh đúng. (c) Phép biến đổi đơn điệu giữ thứ tự các giá trị, chỉ đổi threshold.
9. (a) Multicollinearity. (b) Hệ số có điều kiện theo feature khác và hai feature chia sẻ thông tin. (c) Bootstrap/split stability, correlation/VIF, so sánh mô hình và kiểm tra khoảng bất định.

## 19. Checklist diễn giải hệ số, luật cây và scaling

- [ ] Đã xác định đúng loại mô hình và đầu ra cần diễn giải?
- [ ] Đã ghi đơn vị của target và từng feature?
- [ ] Đã phân biệt hệ số thô với hệ số standardized?
- [ ] Nếu scale, đã dùng đúng scaler đã fit để quy đổi?
- [ ] Đã quy đổi intercept cùng hệ số?
- [ ] Với logistic regression, đã phân biệt log-odds, odds ratio và xác suất?
- [ ] Đã nêu lớp dương và nhóm tham chiếu của categorical features?
- [ ] Đã kiểm tra interaction, polynomial terms và nonlinear transformations?
- [ ] Đã xem multicollinearity và độ ổn định của hệ số?
- [ ] Đã tránh diễn giải hệ số như tác động nhân quả?
- [ ] Với cây, đã lần theo đầy đủ điều kiện root-to-leaf?
- [ ] Threshold có đơn vị và được quy đổi nếu cây dùng scaled features?
- [ ] Đã báo support và phân phối lớp tại leaf?
- [ ] Đã phân biệt impurity importance với chiều tác động?
- [ ] Đã kiểm tra độ ổn định của luật/hệ số qua split hoặc seed?
- [ ] Đã kiểm tra validation/test và giới hạn miền áp dụng?
- [ ] Đã lưu preprocessing, scaler, feature order và phiên bản mô hình?

## 20. Tổng kết

Hệ số linear regression mô tả thay đổi dự đoán theo đơn vị feature, khi giữ các feature khác cố định. Hệ số logistic regression mô tả thay đổi log-odds; exp(coef) là odds ratio, không phải phần trăm thay đổi xác suất. Muốn so sánh hệ số giữa các feature, cần hiểu scale, đơn vị, phân phối, coding và regularization.

Standardization làm hệ số biểu diễn thay đổi theo một standard deviation. Có thể quy đổi hệ số và intercept về đơn vị gốc bằng mean/scale của scaler đã fit. Với regularization, scaling còn thay đổi penalty geometry và có thể thay đổi nghiệm. Dummy coding, interaction, nonlinear terms và multicollinearity làm cách đọc hệ số cần điều kiện rõ ràng.

Decision tree tạo luật if–then qua các ngưỡng; mỗi đường root-to-leaf mô tả một vùng dự đoán. Leaf có phân phối lớp hoặc giá trị regression, nhưng không tự bảo đảm calibration. Với cây axis-aligned, scaling đơn điệu thường không đổi phân hoạch lý tưởng, chỉ đổi giá trị threshold; nếu cây fit trên scaled features, cần quy đổi threshold bằng scaler đã fit.

**Diễn giải đúng luôn gắn hệ số hoặc luật với đơn vị, preprocessing, điều kiện của mô hình và phạm vi dữ liệu. Một con số dễ đọc không tự trở thành bằng chứng nhân quả hay bảo đảm mô hình đúng ngoài miền đã đánh giá.**
