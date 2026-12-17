# Mô hình tuyến tính, hệ số, intercept và giả định cơ bản

## Mục tiêu học tập

Trong chương **Hồi quy tuyến tính** của module **AI_MACHINE_LEARNING**, hồi quy tuyến tính là mô hình nền tảng để dự đoán một đại lượng số và mô tả mối liên hệ giữa đầu vào với kết quả. Mô hình biểu diễn giá trị dự đoán bằng một tổ hợp tuyến tính của các đặc trưng. Mỗi **hệ số** cho biết mức thay đổi dự đoán khi một đặc trưng thay đổi, còn **intercept** (hệ số chặn) xác định mức dự đoán tại điểm gốc của hệ tọa độ đặc trưng.

Sau bài học, bạn có thể:

1. Viết mô hình hồi quy tuyến tính đơn và đa biến, phân biệt giá trị thực, giá trị dự đoán, sai số và phần dư.
2. Giải thích ý nghĩa của **hệ số** và **intercept** theo đơn vị đo, đồng thời nhận diện khi diễn giải tại giá trị 0 không có ý nghĩa thực tế.
3. Hiểu cách Ordinary Least Squares (OLS) chọn hệ số bằng cách tối thiểu hóa tổng bình phương phần dư.
4. Diễn giải hệ số trong mô hình nhiều biến theo điều kiện **giữ các biến khác không đổi**; nhận diện tác động của tương quan và đa cộng tuyến.
5. Hiểu rằng mô hình tuyến tính theo tham số không nhất thiết là đường thẳng theo biến gốc; biết vai trò của biến đổi, biến giả và tương tác.
6. Trình bày các giả định quan trọng của OLS, phân biệt điều kiện cho ước lượng không chệch với điều kiện cho sai số chuẩn và kiểm định cổ điển.
7. Kiểm tra phần dư, điểm ảnh hưởng lớn, độ phù hợp và khả năng khái quát hóa trên dữ liệu chưa dùng để huấn luyện.
8. Xây dựng baseline hồi quy tuyến tính bằng Python và diễn giải kết quả trong đúng phạm vi dữ liệu.

**Điểm cần nhớ:** Một mô hình có thể dự đoán khá tốt mà hệ số không thể được diễn giải như tác động nhân quả. Hệ số mô tả mối liên hệ có điều kiện theo mô hình và dữ liệu; để kết luận nguyên nhân cần thiết kế nghiên cứu và các giả định nhân quả bổ sung.

## 1. Hồi quy tuyến tính giải quyết bài toán nào?

Hồi quy tuyến tính thường dùng khi biến mục tiêu $y$ là một đại lượng số, chẳng hạn:

- Dự báo giá nhà theo diện tích, số phòng và vị trí.
- Ước lượng mức tiêu thụ điện theo nhiệt độ và quy mô sử dụng.
- Dự báo doanh thu theo chi phí quảng cáo và thời gian.
- Ước lượng thời gian xử lý theo số lượng yêu cầu và mức tải.
- Phân tích mối liên hệ giữa đặc trưng đầu vào với kết quả quan sát.

Đầu ra của mô hình là **giá trị số**. Nếu mục tiêu là phân loại nhị phân như có/không, hồi quy tuyến tính có thể tạo điểm số nhưng không phải mô hình xác suất phân loại chuẩn; logistic regression thường phù hợp hơn khi cần mô hình hóa xác suất nhị phân.

### 1.1. Ví dụ đơn giản

Giả sử ta muốn dự đoán điểm bài kiểm tra $y$ theo số giờ luyện tập $x$. Một mô hình tuyến tính đơn có dạng:

\[
\hat y=\beta_0+\beta_1x.
\]

Trong đó:

- $x$: số giờ luyện tập.
- $\hat y$: điểm mô hình dự đoán.
- $\beta_0$: intercept.
- $\beta_1$: hệ số của số giờ luyện tập.

Nếu mô hình học được:

\[
\hat y=47+5x,
\]

thì theo mô hình, thêm một giờ luyện tập gắn với mức tăng **5 điểm dự đoán trung bình**. Intercept 47 là điểm dự đoán tại $x=0$ giờ.

Đây là ví dụ số học minh họa, không phải kết luận thực nghiệm rằng mỗi giờ học luôn làm điểm tăng 5 điểm. Kết quả thực tế còn phụ thuộc năng lực ban đầu, chất lượng luyện tập, thời gian ngủ, độ khó bài kiểm tra và các yếu tố khác.

### 1.2. Giá trị thực, dự đoán, sai số và phần dư

Với quan sát $i$:

- $y_i$: giá trị thực được ghi nhận.
- $\hat y_i$: giá trị mô hình dự đoán.
- $\varepsilon_i$: sai số ngẫu nhiên trong mô hình thống kê, không quan sát trực tiếp.
- $e_i=y_i-\hat y_i$: **phần dư** (*residual*) sau khi đã ước lượng mô hình.

Phần dư là đại lượng tính được từ dữ liệu huấn luyện; sai số $\varepsilon_i$ là phần chênh lệch lý thuyết giữa kết quả quan sát và kỳ vọng có điều kiện. Hai khái niệm liên quan nhưng không đồng nhất.

Ví dụ, một người có 3 giờ luyện tập và điểm thực tế là 64. Mô hình trên dự đoán:

\[
\hat y=47+5\times3=62.
\]

Phần dư là:

\[
e=64-62=2.
\]

Mô hình đã dự đoán thấp hơn thực tế 2 điểm ở quan sát này.

## 2. Phương trình hồi quy tuyến tính

### 2.1. Hồi quy tuyến tính đơn

Mô hình tổng thể có thể được viết:

\[
Y_i=\beta_0+\beta_1X_i+\varepsilon_i.
\]

Khi đã ước lượng tham số từ dữ liệu, phương trình dự đoán là:

\[
\hat y_i=\hat\beta_0+\hat\beta_1x_i.
\]

- $\beta_0,\beta_1$ là tham số của mô hình tổng thể.
- $\hat\beta_0,\hat\beta_1$ là các ước lượng từ mẫu.
- $X_i,Y_i$ thường viết hoa khi nói về biến ngẫu nhiên; $x_i,y_i$ là giá trị quan sát.

Đường thẳng được xác định bởi **độ dốc** và **giao điểm với trục tung**. Độ dốc $\hat\beta_1$ thể hiện mức thay đổi dự đoán của $Y$ khi $X$ tăng một đơn vị.

### 2.2. Hồi quy tuyến tính đa biến

Trong thực tế, kết quả thường phụ thuộc nhiều đặc trưng:

\[
Y_i=\beta_0+\beta_1X_{i1}+\beta_2X_{i2}
+\cdots+\beta_pX_{ip}+\varepsilon_i.
\]

Giá trị dự đoán:

\[
\hat y_i=\hat\beta_0+\sum_{j=1}^{p}\hat\beta_jx_{ij}.
\]

Ví dụ dự báo giá thuê tháng:

\[
\widehat{\text{rent}}
=2{,}0+0{,}012\,\text{area}
+0{,}8\,\text{bedrooms}
+1{,}5\,\text{near\_metro}.
\]

Giả sử đơn vị giá thuê là **triệu đồng/tháng**, diện tích là m², số phòng ngủ là số đếm và near_metro nhận 1 nếu gần ga metro, 0 nếu không. Các hệ số là số giả định để minh họa:

- Tăng 1 m² diện tích gắn với mức tăng 0,012 triệu đồng/tháng trong dự đoán, **giữ số phòng ngủ và trạng thái gần metro không đổi**.
- Thêm một phòng ngủ gắn với mức tăng 0,8 triệu đồng/tháng, giữ diện tích và vị trí không đổi.
- Nhóm gần metro có mức dự đoán cao hơn 1,5 triệu đồng/tháng so với nhóm tham chiếu, giữ các biến còn lại không đổi.

Đây là cách đọc **mối liên hệ có điều kiện trong mô hình**, không phải khẳng định việc xây thêm phòng hoặc xây ga metro sẽ gây ra chính xác mức thay đổi đó.

### 2.3. Dạng ma trận

Với $n$ quan sát và $p$ đặc trưng, có thể viết:

\[
\mathbf y=\mathbf X\boldsymbol\beta+\boldsymbol\varepsilon.
\]

Trong đó:

- $\mathbf y$ có kích thước $n\times1$.
- $\mathbf X$ có kích thước $n\times(p+1)$ nếu cột đầu tiên là cột 1 cho intercept.
- $\boldsymbol\beta$ có kích thước $(p+1)\times1$.
- $\boldsymbol\varepsilon$ có kích thước $n\times1$.

Ví dụ với hai đặc trưng, ma trận thiết kế là:

\[
\mathbf X=
\begin{bmatrix}
1 & x_{11} & x_{12}\\
1 & x_{21} & x_{22}\\
\vdots & \vdots & \vdots\\
1 & x_{n1} & x_{n2}
\end{bmatrix}.
\]

Cột toàn số 1 giúp mô hình ước lượng intercept. Nếu không có cột này hoặc đặt fit_intercept=False, mô hình bị buộc đi qua gốc tọa độ (trừ khi dữ liệu đã được biến đổi theo cách khác).

## 3. Hệ số (coefficient) có ý nghĩa gì?

### 3.1. Hệ số trong hồi quy đơn

Với:

\[
\hat y=\hat\beta_0+\hat\beta_1x,
\]

hệ số $\hat\beta_1$ là độ dốc. Khi $x$ tăng $\Delta x$ đơn vị:

\[
\Delta\hat y=\hat\beta_1\Delta x.
\]

Nếu $\hat\beta_1=5$ điểm/giờ, tăng 2 giờ làm giá trị dự đoán tăng $5\times2=10$ điểm theo đường hồi quy.

Dấu của hệ số:

- **Dương:** dự đoán tăng khi đặc trưng tăng, các điều kiện khác giữ nguyên.
- **Âm:** dự đoán giảm khi đặc trưng tăng.
- **Gần 0:** quan hệ tuyến tính ước lượng yếu theo đơn vị đang dùng; chưa chứng minh đặc trưng hoàn toàn không liên quan.

Độ lớn hệ số phụ thuộc **đơn vị đo**. Hệ số của diện tích tính bằng m² khác hệ số của diện tích tính bằng cm² dù mô hình biểu diễn cùng một quan hệ vật lý.

### 3.2. Hệ số trong hồi quy đa biến

Với hai biến:

\[
\hat y=\hat\beta_0+\hat\beta_1x_1+\hat\beta_2x_2,
\]

$\hat\beta_1$ diễn giải là mức thay đổi dự đoán khi $x_1$ tăng một đơn vị **và giữ $x_2$ cố định**. Đây là hệ số riêng phần (*partial coefficient*).

Cách diễn giải này quan trọng vì các đặc trưng thường tương quan. Ví dụ diện tích nhà và số phòng ngủ có thể tăng cùng nhau. Hệ số diện tích trong mô hình nhiều biến phản ánh quan hệ của diện tích khi so sánh các trường hợp có cùng số phòng ngủ theo cấu trúc mô hình, không phải mức tăng giá quan sát thô giữa hai căn nhà bất kỳ.

Nếu các biến tương quan mạnh, dữ liệu có thể chứa ít trường hợp đủ khác biệt để tách riêng đóng góp của từng biến. Khi đó hệ số có thể không ổn định và sai số chuẩn lớn.

### 3.3. Hệ số không chuẩn hóa và chuẩn hóa

**Hệ số không chuẩn hóa** giữ đơn vị gốc:

- $Y$: triệu đồng.
- $X$: m².
- Hệ số: triệu đồng/m².

**Hệ số chuẩn hóa** thường được tính khi biến đầu vào và đầu ra được chuyển thành z-score:

\[
z_X=\frac{X-\mu_X}{\sigma_X},
\qquad
z_Y=\frac{Y-\mu_Y}{\sigma_Y}.
\]

Hệ số chuẩn hóa cho biết $Y$ thay đổi bao nhiêu độ lệch chuẩn khi $X$ tăng một độ lệch chuẩn trong mô hình tuyến tính. Nó có thể giúp so sánh thang đo trong một số bối cảnh, nhưng không phải thước đo tầm quan trọng phổ quát: tương quan, độ tin cậy đo lường, mã hóa và biến thiên của mẫu đều ảnh hưởng.

Nếu dùng StandardScaler trong pipeline, hệ số của mô hình nằm trên thang đã chuẩn hóa. Khi cần diễn giải theo đơn vị gốc, phải quy đổi hệ số và intercept trở lại, hoặc fit một mô hình có tiền xử lý giữ nguyên đơn vị.

### 3.4. Ví dụ đổi đơn vị và hệ số

Giả sử:

\[
\hat y=50+2x_{\mathrm{m}},
\]

trong đó $x_{\mathrm{m}}$ là chiều dài tính bằng mét. Vì $x_{\mathrm{cm}}=100x_{\mathrm{m}}$, phương trình tương đương là:

\[
\hat y=50+0{,}02x_{\mathrm{cm}}.
\]

Hệ số đổi từ 2 điểm/m sang 0,02 điểm/cm, nhưng dự đoán không đổi. Không thể so độ lớn 2 và 0,02 rồi kết luận mô hình thứ nhất có tác động lớn gấp 100 lần.

## 4. Intercept (hệ số chặn) là gì?

### 4.1. Ý nghĩa toán học

Trong hồi quy:

\[
\hat y=\hat\beta_0+\sum_{j=1}^{p}\hat\beta_jx_j,
\]

intercept $\hat\beta_0$ là giá trị dự đoán khi **mọi đặc trưng số bằng 0** và mọi biến danh mục ở trạng thái tham chiếu theo cách mã hóa.

Với mô hình một biến, đó là giao điểm của đường hồi quy với trục $y$. Với nhiều biến, đó là điểm cắt của siêu phẳng hồi quy với trục tung trong không gian đặc trưng.

### 4.2. Intercept không phải lúc nào cũng có ý nghĩa thực tế

Giả sử mô hình giá nhà được huấn luyện trên diện tích từ 30 đến 200 m². Intercept là giá dự đoán cho căn nhà diện tích 0 m², một trường hợp nằm ngoài phạm vi dữ liệu và không có ý nghĩa nghiệp vụ.

Trong trường hợp này, intercept vẫn là thành phần cần thiết để đặt vị trí đường hồi quy; không nên diễn giải nó thành «giá nền của căn nhà» nếu không có cơ sở.

### 4.3. Centering làm intercept dễ hiểu hơn

Có thể trừ trung bình của đặc trưng:

\[
x_c=x-\bar x.
\]

Mô hình:

\[
\hat y=\beta_{0,c}+\beta_1x_c.
\]

Khi $x_c=0$, tức $x=\bar x$, intercept mới là giá trị dự đoán tại **mức trung bình của $x$**. Với hồi quy đơn có intercept, hệ số góc giữ nguyên; intercept mới bằng $\hat\beta_0+\hat\beta_1\bar x$.

Ví dụ mô hình:

\[
\hat y=47+5x
\]

với trung bình số giờ luyện tập $\bar x=3$ sẽ viết lại:

\[
\hat y=62+5(x-3).
\]

Intercept 62 có nghĩa dự đoán tại mức luyện tập trung bình 3 giờ. Hai phương trình cho cùng dự đoán ở mọi $x$.

Với hồi quy đa biến, centering các biến số làm intercept trở thành dự đoán tại các giá trị trung bình của những biến đó (và mức tham chiếu của biến phân loại), miễn là không có tương tác làm thay đổi cách diễn giải theo các giá trị còn lại.

## 5. OLS: mô hình học hệ số như thế nào?

### 5.1. Tối thiểu hóa tổng bình phương phần dư

Ordinary Least Squares (OLS) chọn hệ số để tổng bình phương phần dư nhỏ nhất:

\[
\hat{\boldsymbol\beta}
=\underset{\boldsymbol\beta}{\arg\min}
\sum_{i=1}^{n}(y_i-\hat y_i)^2.
\]

Vì:

\[
\hat y_i=\beta_0+\sum_{j=1}^{p}\beta_jx_{ij},
\]

OLS tìm đường thẳng hoặc siêu phẳng có tổng bình phương khoảng cách theo phương $y$ nhỏ nhất trong lớp mô hình tuyến tính đang xét.

Bình phương phần dư phạt mạnh sai số lớn, cho phép có nghiệm giải tích khi ma trận thiết kế đủ hạng và khiến OLS nhạy với outlier theo trục $y$. OLS **không** tối thiểu hóa tổng trị tuyệt đối, cũng không tối thiểu hóa sai số lớn nhất.

### 5.2. Ví dụ tính tay

Dữ liệu giả định:

| Số giờ luyện tập $x$ | Điểm thực tế $y$ |
| ---: | ---: |
| 1 | 52 |
| 2 | 57 |
| 3 | 62 |
| 4 | 67 |

Trung bình:

\[
\bar x=2{,}5,\qquad \bar y=59{,}5.
\]

Hệ số góc OLS trong hồi quy đơn:

\[
\hat\beta_1=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2}.
\]

Tử số:

\[
(-1{,}5)(-7{,}5)+(-0{,}5)(-2{,}5)
+(0{,}5)(2{,}5)+(1{,}5)(7{,}5)=25.
\]

Mẫu số:

\[
(-1{,}5)^2+(-0{,}5)^2+(0{,}5)^2+(1{,}5)^2=5.
\]

Do đó:

\[
\hat\beta_1=25/5=5,
\qquad
\hat\beta_0=\bar y-\hat\beta_1\bar x
=59{,}5-5(2{,}5)=47.
\]

Phương trình fitted là:

\[
\boxed{\hat y=47+5x}.
\]

Bốn điểm ví dụ nằm đúng trên đường thẳng, nên phần dư bằng 0. Dữ liệu thật thường có nhiễu; khi đó OLS tìm đường phù hợp theo tiêu chí tổng bình phương, không nhất thiết đi qua mọi điểm.

### 5.3. Nghiệm ma trận

Khi $\mathbf X$ có đủ hạng cột, nghiệm OLS có dạng:

\[
\hat{\boldsymbol\beta}
=(\mathbf X^\top\mathbf X)^{-1}
\mathbf X^\top\mathbf y.
\]

Trong thực hành số, không nên tự tính ma trận nghịch đảo trực tiếp nếu có thể dùng solver ổn định hơn như QR hoặc SVD. Nếu các cột phụ thuộc tuyến tính hoàn hảo, $\mathbf X^\top\mathbf X$ không khả nghịch và hệ số không xác định duy nhất theo công thức trên.

Thư viện học máy thường giải bài toán bằng các thuật toán số phù hợp và có thể dùng nghiệm giả nghịch đảo. Dù mô hình vẫn đưa ra dự đoán, điều đó không có nghĩa mọi hệ số riêng lẻ đều được xác định duy nhất.

### 5.4. OLS và các mục tiêu khác

| Phương pháp | Mục tiêu | Đặc điểm |
| --- | --- | --- |
| OLS | Tổng bình phương phần dư | Baseline phổ biến, nhạy với sai lệch lớn. |
| LAD / median regression | Tổng trị tuyệt đối hoặc mất mát phân vị | Có thể bền hơn với một số outlier; giải một bài toán khác. |
| Ridge | SSE cộng phạt bình phương hệ số | Co hệ số, hữu ích khi đa cộng tuyến hoặc nhiều đặc trưng. |
| Lasso | SSE cộng phạt trị tuyệt đối hệ số | Có thể đưa một số hệ số về 0; cần chọn mức phạt. |

Ridge và Lasso là mô hình tuyến tính có regularization, không phải nghiệm OLS thuần. Khi so sánh, cần điều chỉnh mức phạt trên validation và chuẩn hóa đặc trưng trong pipeline nếu phù hợp.

## 6. Mô hình tuyến tính không bắt buộc đường thẳng theo biến gốc

Tên «tuyến tính» nói đến tính **tuyến tính theo tham số**. Ta có thể tạo biến đổi đặc trưng rồi vẫn ước lượng tuyến tính theo hệ số.

### 6.1. Biến đổi phi tuyến của đầu vào

Ví dụ:

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2.
\]

Quan hệ theo $x$ là một đường cong bậc hai, nhưng mô hình vẫn tuyến tính theo các tham số $\beta_0,\beta_1,\beta_2$.

Có thể thêm $x^2$ để mô tả độ cong, $\log(x)$ khi đại lượng dương và mối liên hệ phù hợp, hoặc spline/basis functions để mô tả hình dạng linh hoạt hơn. Mỗi biến đổi phải có ý nghĩa, miền xác định và được chọn bằng đánh giá ngoài mẫu. Không thêm đa thức bậc cao chỉ vì có thể làm SSE trên train giảm.

### 6.2. Biến giả cho biến phân loại

Giả sử biến near_metro có hai giá trị:

- 0: không gần ga.
- 1: gần ga.

Mô hình:

\[
\hat y=\beta_0+\beta_1x+\beta_2D,
\]

trong đó $D=1$ nếu gần ga và $D=0$ nếu không. Khi giữ $x$ không đổi, chênh lệch dự đoán giữa hai nhóm là $\beta_2$.

Với biến phân loại có $K$ nhóm, thường tạo $K-1$ biến giả và chọn một nhóm làm **mốc tham chiếu** nếu mô hình có intercept. Nếu tạo đủ $K$ cột one-hot đồng thời giữ intercept, tổng các cột giả bằng 1 và gây đa cộng tuyến hoàn hảo (*dummy variable trap*).

Hệ số của mỗi nhóm là chênh lệch so với nhóm tham chiếu, không phải chênh lệch so với tất cả nhóm còn lại.

### 6.3. Tương tác giữa các đặc trưng

Có thể có quan hệ mà độ dốc của $x_1$ thay đổi theo $x_2$:

\[
\hat y=\beta_0+\beta_1x_1+\beta_2x_2+\beta_3x_1x_2.
\]

Tác động dự đoán theo $x_1$ là:

\[
\frac{\partial\hat y}{\partial x_1}
=\beta_1+\beta_3x_2.
\]

Do có tương tác, không thể đọc $\beta_1$ như một độ dốc chung cho mọi giá trị $x_2$; nó là độ dốc khi $x_2=0$ theo cách mã hóa hiện tại. Centering $x_2$ có thể làm mốc diễn giải dễ hiểu hơn.

## 7. Các giả định cơ bản của hồi quy tuyến tính

Cần phân biệt **mô hình tuyến tính như một hàm dự đoán** với **các giả định thống kê** dùng để suy luận về hệ số, sai số chuẩn và kiểm định.

### 7.1. Tuyến tính theo tham số và dạng kỳ vọng có điều kiện

Một giả định thường dùng là:

\[
E[Y\mid X]=\beta_0+\beta_1X_1+\cdots+\beta_pX_p.
\]

Điều này nói rằng trung bình có điều kiện được biểu diễn đúng bằng tổ hợp tuyến tính của các đặc trưng đã đưa vào. Nó không đòi hỏi từng quan sát nằm trên một đường thẳng; phần dư vẫn có thể khác 0.

Nếu quan hệ thật có độ cong mà mô hình bỏ qua, phần dư có thể có cấu trúc. Có thể cân nhắc biến đổi, polynomial, spline hoặc mô hình khác dựa trên kiến thức và validation.

### 7.2. Trung bình sai số có điều kiện bằng 0 (exogeneity)

Một điều kiện cốt lõi cho diễn giải không chệch của OLS là:

\[
E[\varepsilon\mid X]=0.
\]

Nói đơn giản, sau khi đã điều kiện trên các đặc trưng trong mô hình, sai số không còn có xu hướng hệ thống liên quan đến các đặc trưng đó.

Điều kiện này có thể bị vi phạm khi bỏ sót biến quan trọng có liên hệ với cả $X$ và $Y$, đo lường đầu vào sai theo cách có hệ thống, đặc trưng được quyết định đồng thời với kết quả hoặc chọn mẫu phụ thuộc vào sai số/kết quả theo cách không được mô hình hóa.

Khi exogeneity sai, hệ số OLS có thể bị chệch; chỉ tăng số mẫu hoặc kiểm tra residual plot không tự khắc phục được.

### 7.3. Không có đa cộng tuyến hoàn hảo

Các cột của ma trận thiết kế phải độc lập tuyến tính để xác định duy nhất tất cả hệ số theo mô hình thông thường.

Ví dụ, nếu:

\[
x_3=x_1+x_2
\]

trong mọi hàng, không thể tách duy nhất đóng góp riêng của cả ba biến cùng với intercept nếu có phụ thuộc tuyến tính tương ứng.

Đa cộng tuyến **không hoàn hảo** không nhất thiết làm dự đoán kém, nhưng có thể khiến hệ số dao động mạnh khi dữ liệu thay đổi và sai số chuẩn tăng.

### 7.4. Phương sai sai số không đổi (homoscedasticity)

Một giả định cổ điển là:

\[
\operatorname{Var}(\varepsilon\mid X)=\sigma^2.
\]

Nghĩa là phương sai của sai số có điều kiện không đổi theo các giá trị đặc trưng. Nếu phương sai thay đổi (*heteroscedasticity*), hệ số OLS vẫn có thể không chệch khi exogeneity đúng, nhưng sai số chuẩn OLS cổ điển và các kiểm định có thể không đáng tin; OLS cũng mất tính hiệu quả trong lớp ước lượng tuyến tính không chệch dưới điều kiện Gauss–Markov.

Có thể dùng sai số chuẩn robust hoặc mô hình hóa cấu trúc phương sai phù hợp khi mục tiêu là suy luận. Robust standard errors không sửa được dạng hàm sai hoặc biến bị bỏ sót.

### 7.5. Độc lập của sai số/quan sát

Với dữ liệu cắt ngang, các quan sát độc lập thường là giả định thuận tiện nhưng có thể sai nếu nhiều hàng đến từ cùng khách hàng, cửa hàng hoặc nhóm.

Với dữ liệu chuỗi thời gian, sai số có thể tự tương quan:

\[
\operatorname{Cov}(\varepsilon_t,\varepsilon_{t-k})\ne0.
\]

Khi đó, cần xem xét cấu trúc thời gian, sai số chuẩn phù hợp hoặc mô hình có thành phần động. Chia ngẫu nhiên các hàng cùng chuỗi sang train và test còn có thể làm đánh giá quá lạc quan.

### 7.6. Phân phối chuẩn của sai số

Giả định sai số chuẩn thường được dùng để có các kiểm định và khoảng tin cậy **chính xác trong mẫu nhỏ** dưới các điều kiện cổ điển. Nó không bắt buộc để tính hệ số OLS, và không phải điều kiện cần cho tính không chệch nếu exogeneity đúng. Với mẫu lớn, suy luận tiệm cận có thể vẫn phù hợp dưới các điều kiện khác.

Không nên kết luận «mô hình sai» chỉ vì histogram residual không hoàn toàn chuẩn. Cần xét mục tiêu: dự đoán, ước lượng hệ số, khoảng tin cậy hay kiểm định.

### 7.7. Tóm tắt giả định và hệ quả

| Giả định/điều kiện | Ý nghĩa | Nếu vi phạm |
| --- | --- | --- |
| Dạng kỳ vọng có điều kiện phù hợp | Mô hình mô tả đúng cấu trúc trung bình cần thiết | Residual có mẫu hình, dự đoán lệch theo vùng. |
| $E[\varepsilon\mid X]=0$ | Đặc trưng không liên hệ có hệ thống với phần sai số | Hệ số OLS có thể chệch; diễn giải liên hệ bị ảnh hưởng. |
| Không đa cộng tuyến hoàn hảo | Hệ số có thể xác định duy nhất | Không thể ước lượng duy nhất một số hệ số. |
| Phương sai không đổi | Phù hợp công thức sai số chuẩn cổ điển | Sai số chuẩn/kiểm định cổ điển có thể sai; hiệu quả giảm. |
| Độc lập hoặc cấu trúc phụ thuộc được xử lý | Sai số không có phụ thuộc chưa mô hình hóa | Sai số chuẩn và đánh giá ngoài mẫu có thể sai. |
| Chuẩn của sai số (cho suy luận cổ điển mẫu nhỏ) | Hỗ trợ phân phối t/F chính xác trong điều kiện chuẩn | Kiểm định mẫu nhỏ cổ điển không còn chính xác. |

**Không phải mọi giả định đều cần thiết cho mọi mục tiêu.** Dự đoán ngoài mẫu và suy luận nhân quả là hai mục tiêu khác nhau; phải chọn cách kiểm tra và kết luận theo mục tiêu thực tế.

## 8. Chẩn đoán mô hình bằng phần dư

Phần dư là công cụ để phát hiện cấu trúc mà mô hình chưa giải thích. Với mô hình có intercept và OLS trên cùng tập train, tổng phần dư thường bằng 0 trong điều kiện tính toán thông thường. Điều này không chứng minh mô hình phù hợp.

### 8.1. Residual vs fitted

Vẽ phần dư $e_i$ theo giá trị dự đoán $\hat y_i$.

Dấu hiệu cần chú ý:

- Đám mây ngẫu nhiên quanh 0: không thấy mẫu hình rõ ràng ở biểu đồ này.
- Hình cong: dạng tuyến tính có thể chưa mô tả quan hệ trung bình.
- Hình phễu: phương sai sai số có thể thay đổi theo mức dự đoán.
- Cụm riêng biệt: có thể có nhóm/biến quan trọng chưa được mô hình hóa.
- Một vài điểm rất xa: cần kiểm tra outlier hoặc lỗi đo.

### 8.2. Residual theo thời gian hoặc thứ tự

Nếu dữ liệu có thứ tự, vẽ residual theo thời gian để phát hiện xu hướng, mùa vụ hoặc chuỗi sai số dương/âm liên tiếp. Một mô hình có residual tự tương quan có thể thiếu lag hoặc cấu trúc động.

Không trộn thứ tự hàng khi kiểm tra chuỗi thời gian; nếu đã shuffle, biểu đồ theo index không còn ý nghĩa thời gian.

### 8.3. Q-Q plot và phân phối phần dư

Q-Q plot so sánh quantile residual với quantile chuẩn lý thuyết. Độ lệch mạnh ở đuôi có thể cho thấy residual lệch hoặc đuôi nặng. Đây là thông tin quan trọng hơn khi làm suy luận mẫu nhỏ; với mục tiêu dự đoán, cần kết hợp với lỗi trên test và các nhóm.

### 8.4. Điểm ảnh hưởng lớn và leverage

Một quan sát có thể có residual lớn (dự đoán sai nhiều), leverage cao (vị trí đặc trưng xa vùng trung tâm dữ liệu) hoặc influence lớn (loại quan sát đó có thể làm thay đổi hệ số đáng kể).

Cook's distance là một chỉ số thường dùng để sàng lọc ảnh hưởng. Không tự động xóa quan sát vượt một ngưỡng kinh nghiệm. Trước hết cần kiểm tra lỗi nhập, đơn vị, nhóm hiếm nhưng hợp lệ và mục tiêu triển khai.

### 8.5. Đa cộng tuyến và VIF

Variance Inflation Factor (VIF) thường được dùng để đánh giá mức một biến được giải thích tuyến tính bởi các biến còn lại. VIF cao có thể báo hệ số kém ổn định, nhưng không phải quy tắc xóa biến tự động. Hãy xem kiến thức miền, mục tiêu dự đoán/giải thích và mức ổn định của hệ số qua các mẫu.

## 9. Đánh giá khả năng dự đoán

### 9.1. Chia dữ liệu

Không đánh giá mô hình chỉ trên dữ liệu dùng để fit. Với dữ liệu độc lập và không có cấu trúc nhóm/thời gian đặc biệt, có thể chia train/test; validation dùng để chọn đặc trưng và siêu tham số.

Với dữ liệu thời gian, chia theo mốc thời gian. Với nhiều hàng của cùng khách hàng/thiết bị, cân nhắc chia theo nhóm nếu mục tiêu là khái quát tới thực thể mới. Mọi phép biến đổi học tham số từ dữ liệu như imputation hoặc scaling phải fit trên train trong từng fold.

### 9.2. Các chỉ số phổ biến

**Mean Absolute Error (MAE):**

\[
MAE=\frac1n\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

Dễ diễn giải theo đơn vị của $y$, ít bị sai số rất lớn chi phối hơn RMSE.

**Root Mean Squared Error (RMSE):**

\[
RMSE=\sqrt{\frac1n\sum_{i=1}^{n}(y_i-\hat y_i)^2}.
\]

Phạt mạnh sai số lớn, cùng đơn vị với biến mục tiêu.

**Coefficient of determination ($R^2$):**

\[
R^2=1-\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y)^2}.
\]

Trên tập đánh giá, $R^2$ có thể âm nếu mô hình kém hơn baseline dự đoán bằng trung bình của tập đánh giá. $R^2$ cao không chứng minh giả định OLS đúng, hệ số có ý nghĩa nhân quả hay sai số nhỏ ở mọi nhóm.

### 9.3. Baseline và phân tích theo nhóm

So sánh với baseline đơn giản, chẳng hạn dự đoán bằng trung bình train hoặc một quy tắc nghiệp vụ. Báo cáo nên gồm MAE, RMSE, $R^2$ trên test; phân phối residual và sai số theo nhóm quan trọng; sai số theo mức của target; kết quả qua nhiều fold hoặc nhiều giai đoạn khi phù hợp; so sánh với mô hình khác trên cùng split và ngân sách.

Nếu một mô hình có MAE thấp hơn tổng thể nhưng sai số tăng mạnh ở nhóm quan trọng, cần nêu rõ thay vì chỉ báo một con số trung bình.

## 10. Ví dụ Python: fit và diễn giải hồi quy tuyến tính

### 10.1. Ví dụ tối giản để kiểm tra hệ số

```python
import numpy as np
from sklearn.linear_model import LinearRegression

# So gio luyen tap va diem thi (du lieu minh hoa).
X = np.array([[1], [2], [3], [4]], dtype=float)
y = np.array([52, 57, 62, 67], dtype=float)

model = LinearRegression()
model.fit(X, y)

print("Intercept:", model.intercept_)
print("Coefficient:", model.coef_[0])
print("Predicted at 3 hours:", model.predict([[3]])[0])
```

Kết quả kỳ vọng:

```text
Intercept: 47.0
Coefficient: 5.0
Predicted at 3 hours: 62.0
```

Dữ liệu được tạo đúng trên một đường thẳng để kiểm tra cách đọc hệ số. Không dùng ví dụ này làm bằng chứng thực nghiệm về quan hệ giữa giờ luyện tập và điểm thi.

### 10.2. Hồi quy đa biến với tiền xử lý trong pipeline

Giả sử DataFrame df có các cột area_m2, bedrooms, district và mục tiêu rent_million. Ta dùng median cho giá trị số thiếu, mode cho danh mục thiếu, one-hot encoding cho khu vực và hồi quy tuyến tính.

```python
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

numeric_features = ["area_m2", "bedrooms"]
categorical_features = ["district"]
target = "rent_million"

X = df[numeric_features + categorical_features]
y = df[target]

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
)

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(
        drop="first",
        handle_unknown="ignore",
    )),
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

model = Pipeline([
    ("preprocess", preprocessor),
    ("regression", LinearRegression()),
])

model.fit(X_train, y_train)
prediction = model.predict(X_test)

mae = mean_absolute_error(y_test, prediction)
rmse = mean_squared_error(y_test, prediction) ** 0.5
r2 = r2_score(y_test, prediction)

print({"MAE": mae, "RMSE": rmse, "R2": r2})
```

**Lưu ý khi dùng mã:**

- Ví dụ dùng random split để minh họa. Nếu mục tiêu là dự báo tương lai, phải thay bằng chia theo thời gian; nếu nhiều hàng của cùng đối tượng, cân nhắc group split.
- Imputer và encoder nằm trong pipeline nên được fit trên train, sau đó áp dụng lên test.
- drop="first" chọn nhóm danh mục đầu tiên làm mốc trong mỗi biến one-hot; hệ số của nhóm khác được so với nhóm đó.
- handle_unknown="ignore" giúp pipeline không dừng khi gặp danh mục mới, nhưng nhóm mới có thể được mã hóa thành vector toàn 0 giống nhóm tham chiếu trong cách mã hóa này. Cần có chính sách unknown và theo dõi category drift.
- Không dùng test để lựa chọn biến hoặc cấu hình sau khi đã xem kết quả.

### 10.3. Lấy tên đặc trưng và hệ số đã học

Sau khi fit, hệ số của mô hình trong pipeline có thể lấy từ bước hồi quy; tên cột sau biến đổi lấy từ transformer:

```python
feature_names = (
    model.named_steps["preprocess"].get_feature_names_out()
)
coefficients = model.named_steps["regression"].coef_

coefficient_table = pd.DataFrame({
    "feature": feature_names,
    "coefficient": coefficients,
}).sort_values(
    "coefficient",
    key=lambda values: values.abs(),
    ascending=False,
)

print("Intercept:", model.named_steps["regression"].intercept_)
print(coefficient_table)
```

Vì pipeline ví dụ không scale biến số, hệ số diện tích có đơn vị triệu đồng/m² và hệ số số phòng có đơn vị triệu đồng/phòng, còn hệ số one-hot là chênh lệch so với nhóm tham chiếu theo đơn vị triệu đồng/tháng. Intercept tương ứng với giá trị số bằng 0 và nhóm danh mục tham chiếu; có thể nằm ngoài vùng dữ liệu thực tế nên cần thận trọng khi diễn giải.

## 11. Diễn giải hệ số một cách có trách nhiệm

### 11.1. Hệ số không phải tầm quan trọng phổ quát

Không nên xếp hạng tầm quan trọng chỉ bằng trị tuyệt đối hệ số nếu các đặc trưng có đơn vị và thang đo khác nhau. Hệ số 100 cho một biến đo theo đơn vị rất nhỏ có thể tương đương hệ số 0,1 của biến khác.

Các cách hỗ trợ diễn giải:

- Quy đổi về đơn vị nghiệp vụ dễ hiểu.
- Center/scale có chủ đích và ghi rõ thang đo.
- Xem khoảng tin cậy hoặc độ ổn định hệ số nếu đang suy luận.
- So sánh dự đoán khi thay đổi một đặc trưng trong phạm vi quan sát, giữ các biến khác cố định.
- Kiểm tra tương quan, tương tác và miền dữ liệu thực tế.

### 11.2. Hệ số thay đổi khi thêm biến

Trong hồi quy đơn, hệ số thể hiện quan hệ tuyến tính chưa điều chỉnh theo các biến khác. Khi thêm biến có liên hệ với cả đầu vào và kết quả, hệ số có thể thay đổi.

Điều này không nhất thiết là lỗi. Nó cho thấy mô hình đang trả lời câu hỏi có điều kiện khác. Tuy nhiên, thêm biến không tự động loại bỏ confounding; nếu biến được thêm là hậu quả của đầu vào hoặc collider trong cấu trúc nhân quả, điều kiện hóa còn có thể tạo sai lệch mới.

### 11.3. Dự đoán ngoài phạm vi (extrapolation)

Nếu dữ liệu huấn luyện có diện tích nhà từ 30 đến 200 m², dự đoán cho 1.000 m² là ngoại suy. Đường hồi quy vẫn trả về số, nhưng quan hệ tuyến tính có thể không còn đúng ở vùng đó.

Nên ghi miền đặc trưng đã quan sát, kiểm tra khoảng cách của dữ liệu mới với miền train, đánh dấu dự đoán ngoài miền hoặc yêu cầu rà soát, và thu thập dữ liệu bổ sung trước khi mở rộng phạm vi sử dụng.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Diễn giải intercept là giá trị thực tế chắc chắn tại 0 | Điểm 0 có thể nằm ngoài dữ liệu hoặc không có nghĩa | Center biến hoặc nói rõ intercept là thành phần toán học. |
| Đọc hệ số như tác động nhân quả | Có thể có biến bỏ sót, lựa chọn mẫu, nhân quả ngược | Nêu đây là liên hệ có điều kiện; cần thiết kế nhân quả để kết luận tác động. |
| So hệ số thô giữa các đơn vị khác nhau | Hệ số phụ thuộc đơn vị đo | Quy đổi đơn vị hoặc chuẩn hóa có chủ đích. |
| Bỏ qua đa cộng tuyến | Hệ số có thể không ổn định, sai số chuẩn lớn | Xem tương quan, VIF, độ ổn định và mục tiêu. |
| Nghĩ mọi quan hệ phải là đường thẳng theo biến gốc | Có thể bỏ lỡ độ cong hoặc tương tác | Thử biến đổi/basis/interactions và kiểm tra trên validation. |
| Dùng OLS khi sai số lớn cần được xử lý khác | Bình phương phạt mạnh outlier | Kiểm tra nguồn, so với MAE/robust regression khi phù hợp. |
| Đánh giá chỉ trên train | Điểm train không đo khả năng khái quát hóa | Dùng validation/test đúng thiết kế. |
| Dùng random split cho chuỗi thời gian | Có thể đưa tương lai vào train và quá khứ vào test | Chia theo thời gian và mô phỏng cutoff thực. |
| Fit imputer/scaler trên toàn bộ dữ liệu | Rò rỉ thống kê test | Đặt transformer trong pipeline, fit trên train. |
| Xóa mọi điểm residual lớn | Có thể loại nhóm hiếm nhưng hợp lệ | Điều tra dữ liệu và đánh giá độ nhạy trước khi quyết định. |
| Coi $R^2$ cao là mô hình đúng | Không kiểm tra giả định, leakage hay sai số theo nhóm | Kết hợp residual diagnostics, baseline và metrics theo nhóm. |

## 13. Bài tập tự kiểm tra

### Bài 1. Diễn giải hệ số đơn

Mô hình dự đoán thời gian giao hàng (giờ) theo khoảng cách (km):

\[
\widehat{\text{time}}=1{,}5+0{,}2\times\text{distance}.
\]

**Câu hỏi:** Diễn giải hệ số 0,2 và intercept 1,5.

**Tự đối chiếu:** Mỗi km tăng thêm gắn với mức tăng 0,2 giờ trong dự đoán của mô hình. Intercept 1,5 là thời gian dự đoán khi khoảng cách bằng 0 km; nó có thể biểu diễn thời gian xử lý cố định, nhưng chỉ có ý nghĩa nghiệp vụ nếu trường hợp 0 km nằm trong phạm vi và định nghĩa bài toán.

### Bài 2. Tính dự đoán và phần dư

Với mô hình $\hat y=47+5x$, một quan sát có $x=3$ và $y=64$.

**Câu hỏi:** Tính dự đoán và residual.

**Tự đối chiếu:**

\[
\hat y=47+5(3)=62,\qquad e=y-\hat y=64-62=2.
\]

Mô hình dự đoán thấp hơn thực tế 2 điểm.

### Bài 3. Hệ số trong mô hình đa biến

\[
\hat y=10+2x_1-3x_2.
\]

Giữ $x_2$ cố định, $x_1$ tăng 4 đơn vị.

**Câu hỏi:** Dự đoán thay đổi bao nhiêu?

**Tự đối chiếu:** $\Delta\hat y=2\times4=8$. Dự đoán tăng 8 đơn vị, giữ $x_2$ không đổi.

### Bài 4. Đổi đơn vị

Một mô hình là $\hat y=50+2x_m$, với $x_m$ đo bằng mét. Viết lại nếu $x_{cm}=100x_m$.

**Tự đối chiếu:**

\[
\hat y=50+2\frac{x_{cm}}{100}
=50+0{,}02x_{cm}.
\]

Hệ số thay đổi theo đơn vị; dự đoán không thay đổi.

### Bài 5. Centering intercept

Mô hình $\hat y=47+5x$ và trung bình của $x$ là 3.

**Câu hỏi:** Viết phương trình theo $x_c=x-3$ và giải thích intercept mới.

**Tự đối chiếu:**

\[
\hat y=62+5x_c.
\]

Intercept 62 là dự đoán tại $x=3$, tức mức trung bình của dữ liệu trong ví dụ.

### Bài 6. Nhận diện đa cộng tuyến hoàn hảo

Mô hình có total_cost, material_cost và labor_cost, trong đó mọi hàng đều thỏa total_cost = material_cost + labor_cost.

**Câu hỏi:** Có thể ước lượng duy nhất cả ba hệ số cùng intercept bằng OLS thông thường không?

**Tự đối chiếu:** Không. Có quan hệ tuyến tính chính xác giữa các cột, nên ma trận thiết kế thiếu hạng; một số hệ số không xác định duy nhất. Cần chọn cách biểu diễn phù hợp với câu hỏi.

### Bài 7. Phân biệt giả định

Phương sai residual tăng dần theo giá trị dự đoán, nhưng giả định $E[\varepsilon\mid X]=0$ vẫn đúng.

**Câu hỏi:** Hệ số OLS có nhất thiết bị chệch không? Điều gì có thể gặp vấn đề?

**Tự đối chiếu:** Không nhất thiết bị chệch chỉ vì heteroscedasticity nếu exogeneity vẫn đúng. Tuy nhiên, sai số chuẩn cổ điển và kiểm định có thể không đáng tin; ước lượng không còn hiệu quả theo kết quả Gauss–Markov cổ điển. Có thể cân nhắc robust standard errors hoặc mô hình hóa phương sai.

### Bài 8. Normality có bắt buộc để fit OLS?

**Câu hỏi:** Nếu residual không phân phối chuẩn, có thể tính hệ số OLS không?

**Tự đối chiếu:** Có. Normality không cần để tính hệ số OLS và không phải điều kiện cốt lõi cho tính không chệch dưới exogeneity. Nó hỗ trợ suy luận t/F chính xác trong mẫu nhỏ theo các giả định cổ điển.

### Bài 9. Dummy variable

Một biến region có ba nhóm Bắc, Trung, Nam. Mô hình có intercept.

**Câu hỏi:** Vì sao thường mã hóa bằng hai biến giả thay vì ba?

**Tự đối chiếu:** Dùng một nhóm làm tham chiếu, chẳng hạn Bắc, và tạo dummy cho Trung/Nam. Nếu thêm cả ba dummy cùng intercept, tổng ba dummy bằng 1, gây đa cộng tuyến hoàn hảo.

### Bài 10. Diễn giải nhân quả

Mô hình cho thấy hệ số quảng cáo dương trong dự báo doanh thu.

**Câu hỏi:** Có thể kết luận tăng chi quảng cáo sẽ làm doanh thu tăng đúng bằng hệ số không?

**Tự đối chiếu:** Không. Hệ số là mối liên hệ có điều kiện trong dữ liệu/mô hình. Ngân sách quảng cáo có thể được quyết định theo kỳ vọng doanh thu, mùa vụ hoặc các yếu tố khác. Cần thiết kế nhận diện nhân quả thích hợp trước khi kết luận tác động.

### Bài 11. Extrapolation

Dữ liệu huấn luyện có diện tích từ 30 đến 200 m²; hệ thống dự đoán cho căn hộ 500 m².

**Câu hỏi:** Vì sao phải cảnh báo dù mô hình vẫn trả về số?

**Tự đối chiếu:** 500 m² nằm ngoài miền đã quan sát. Quan hệ tuyến tính có thể không tiếp tục đúng ở vùng đó; cần đánh dấu ngoại suy và thu thập bằng chứng trước khi tin cậy dự đoán.

## 14. Checklist trước khi diễn giải và sử dụng mô hình

- [ ] Biến mục tiêu là đại lượng số phù hợp với hồi quy.
- [ ] Mỗi đặc trưng có đơn vị, ý nghĩa và thời điểm sẵn có rõ ràng.
- [ ] Phân biệt hệ số tổng thể và hệ số ước lượng; phân biệt residual với error.
- [ ] Diễn giải hệ số theo đơn vị và giữ các biến khác không đổi.
- [ ] Intercept được giải thích tại điểm gốc hoặc sau centering; không suy diễn ngoài miền.
- [ ] Biến phân loại có nhóm tham chiếu rõ; tương tác được diễn giải đúng.
- [ ] Kiểm tra dạng quan hệ, biến bị bỏ sót có thể quan trọng và đa cộng tuyến.
- [ ] Xem residual vs fitted, residual theo thời gian và điểm ảnh hưởng lớn.
- [ ] Phân biệt điều kiện cho không chệch, sai số chuẩn cổ điển và suy luận mẫu nhỏ.
- [ ] Đánh giá trên validation/test phù hợp; pipeline fit tiền xử lý chỉ trên train.
- [ ] So với baseline bằng MAE/RMSE/$R^2$ và xem sai số theo nhóm.
- [ ] Ghi rõ hệ số chỉ mô tả liên hệ, trừ khi có thiết kế và giả định nhân quả phù hợp.
- [ ] Đánh dấu dự đoán ngoài miền dữ liệu huấn luyện.

## Ghi nhớ

Mô hình hồi quy tuyến tính biểu diễn giá trị dự đoán bằng intercept và tổng có trọng số của các đặc trưng. **Hệ số** cho biết mức thay đổi dự đoán khi một đặc trưng thay đổi một đơn vị, giữ các biến còn lại không đổi; **intercept** là dự đoán khi các đặc trưng ở điểm gốc theo cách mã hóa. Cả hai phụ thuộc vào đơn vị, cách mã hóa và phạm vi dữ liệu.

OLS chọn hệ số bằng cách tối thiểu hóa tổng bình phương phần dư. Để diễn giải và suy luận đáng tin, cần xem xét dạng kỳ vọng có điều kiện, exogeneity, đa cộng tuyến, cấu trúc phương sai, tính phụ thuộc và mục tiêu phân tích. Residual diagnostics và đánh giá ngoài mẫu giúp phát hiện giới hạn, nhưng không tự chứng minh quan hệ nhân quả. Một mô hình tốt cần vừa dự đoán có ích, vừa được diễn giải trong đúng phạm vi mà dữ liệu và giả định hỗ trợ.

