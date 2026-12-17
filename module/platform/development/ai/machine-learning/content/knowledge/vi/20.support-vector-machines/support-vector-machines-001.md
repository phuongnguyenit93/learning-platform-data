# Maximum margin và trực giác ranh giới phân loại của SVM

## Mục tiêu học tập

Trong chương **Máy vector hỗ trợ** của module **AI_MACHINE_LEARNING**, Support Vector Machine (SVM) là phương pháp học có giám sát xây dựng ranh giới phân loại bằng cách tìm một siêu phẳng có **biên (margin) lớn** giữa các lớp. Thay vì chỉ cố gắng phân loại đúng các điểm huấn luyện, SVM tìm ranh giới có khoảng cách hình học tốt tới những điểm gần ranh giới nhất.

Sau bài học, bạn có thể:

1. Biểu diễn ranh giới phân loại tuyến tính bằng siêu phẳng và hàm quyết định.
2. Giải thích **margin**, khoảng cách hình học và vì sao SVM tối đa hóa margin.
3. Nhận diện **support vectors** và hiểu vì sao một số điểm gần ranh giới quyết định hình dạng mô hình.
4. Phân biệt hard-margin SVM với soft-margin SVM và hiểu vai trò của slack variables.
5. Diễn giải hàm hinge loss và tham số điều chuẩn $C$.
6. Phân tích tác động của scale, outlier, lớp chồng lấn và dữ liệu không phân tách tuyến tính.
7. Hiểu quan hệ giữa vector pháp tuyến, intercept, ranh giới và hai đường biên margin.
8. Huấn luyện, trực quan hóa và đánh giá SVM tuyến tính bằng scikit-learn.

**Trực giác chính:** Trong phân loại nhị phân, SVM tìm một ranh giới sao cho khoảng cách từ ranh giới tới những điểm gần nhất ở hai phía là lớn nhất, đồng thời kiểm soát các điểm vi phạm biên khi dữ liệu không thể tách hoàn hảo.

## 1. Bài toán phân loại và ranh giới quyết định

### 1.1. Từ đặc trưng đến nhãn

Giả sử mỗi quan sát được biểu diễn bởi vector đặc trưng:

\[
\mathbf x=(x_1,x_2,\ldots,x_p)\in\mathbb R^p.
\]

Trong phân loại nhị phân, nhãn được mã hóa:

\[
y_i\in\{-1,+1\}.
\]

Ví dụ, hệ thống phát hiện giao dịch bất thường có thể dùng $y=-1$ cho giao dịch bình thường và $y=+1$ cho giao dịch cần rà soát.

Mô hình nhận $\mathbf x$ và dự đoán một trong hai nhãn. SVM tuyến tính tạo một hàm quyết định:

\[
f(\mathbf x)=\mathbf w^\top\mathbf x+b.
\]

Trong đó:

- $\mathbf w$ là vector trọng số.
- $b$ là intercept (hệ số chặn).
- $f(\mathbf x)$ là score có dấu của quan sát.

Quy tắc phân loại cơ bản:

\[
\hat y=
\begin{cases}
+1 & \text{nếu }f(\mathbf x)\ge0,\\
-1 & \text{nếu }f(\mathbf x)<0.
\end{cases}
\]

Score càng dương thì mô hình càng nghiêng về lớp $+1$; score càng âm thì càng nghiêng về lớp $-1$. Score không phải xác suất.

### 1.2. Ranh giới quyết định là một siêu phẳng

Ranh giới nơi mô hình không ưu tiên bên nào là:

\[
f(\mathbf x)=0
\quad\Longleftrightarrow\quad
\mathbf w^\top\mathbf x+b=0.
\]

- Với một đặc trưng, ranh giới là một điểm trên trục số.
- Với hai đặc trưng, ranh giới là một đường thẳng.
- Với ba đặc trưng, ranh giới là một mặt phẳng.
- Với nhiều chiều, ranh giới được gọi là siêu phẳng (*hyperplane*).

Vector $\mathbf w$ vuông góc với ranh giới, nên nó là **vector pháp tuyến**. Thay đổi $b$ dịch chuyển ranh giới; thay đổi hướng của $\mathbf w$ làm thay đổi hướng ranh giới.

### 1.3. Ví dụ ranh giới trong hai chiều

Giả sử:

\[
f(x_1,x_2)=x_1+x_2-3.
\]

Ranh giới quyết định là:

\[
x_1+x_2-3=0
\quad\Longleftrightarrow\quad
x_1+x_2=3.
\]

| Điểm $(x_1,x_2)$ | Score $f(\mathbf x)$ | Phía dự đoán |
| --- | ---: | --- |
| (1, 1) | -1 | Lớp -1 |
| (1, 2) | 0 | Trên ranh giới |
| (2, 2) | 1 | Lớp +1 |
| (3, 2) | 2 | Lớp +1 |

Tất cả điểm nằm cùng một phía của đường thẳng nhận cùng nhãn theo quy tắc này. Trong thực tế, dữ liệu có thể chồng lấn nên không có đường thẳng nào phân loại đúng mọi quan sát.

## 2. Khoảng cách từ điểm đến ranh giới

### 2.1. Khoảng cách hình học

Với siêu phẳng:

\[
\mathbf w^\top\mathbf x+b=0,
\]

khoảng cách vuông góc từ điểm $\mathbf x$ tới siêu phẳng là:

\[
d(\mathbf x,\mathcal H)
=\frac{|\mathbf w^\top\mathbf x+b|}
{\|\mathbf w\|_2}.
\]

Dấu giá trị tuyệt đối cho biết khoảng cách luôn không âm. Nếu bỏ dấu giá trị tuyệt đối, ta có **khoảng cách có dấu**:

\[
d_s(\mathbf x,\mathcal H)
=\frac{\mathbf w^\top\mathbf x+b}{\|\mathbf w\|_2}.
\]

Điểm có score dương ở một phía; điểm có score âm ở phía còn lại.

Trong ví dụ $f(x_1,x_2)=x_1+x_2-3$, ta có $\mathbf w=(1,1)$ và $\|\mathbf w\|_2=\sqrt2$. Điểm $(1,1)$ có khoảng cách tới đường biên:

\[
d=\frac{|1+1-3|}{\sqrt2}
=\frac1{\sqrt2}\approx0{,}707.
\]

Điểm $(2,2)$ cũng cách đường biên khoảng $1/\sqrt2$, nhưng nằm ở phía đối diện.

### 2.2. Score không phải khoảng cách hình học

Score $f(\mathbf x)$ có độ lớn phụ thuộc vào scale của $\mathbf w$ và $b$. Nếu nhân cả $\mathbf w$ và $b$ với một số dương, ranh giới không đổi nhưng score thay đổi.

Khoảng cách hình học chia score cho $\|\mathbf w\|_2$, nên không bị ảnh hưởng bởi phép nhân đồng tỷ lệ đó. Đây là lý do khi nói đến margin, cần phân biệt:

- **Functional margin:** $y_i(\mathbf w^\top\mathbf x_i+b)$.
- **Geometric margin:** $y_i(\mathbf w^\top\mathbf x_i+b)/\|\mathbf w\|_2$.

Geometric margin có đơn vị khoảng cách trong không gian đặc trưng; functional margin phụ thuộc cách scale tham số.

## 3. Margin: khoảng trống quanh ranh giới

### 3.1. Định nghĩa trực quan

Một ranh giới có thể phân loại đúng mọi điểm nhưng vẫn đặt sát một số điểm huấn luyện. Một ranh giới khác cũng phân loại đúng nhưng có khoảng trống rộng hơn giữa hai lớp.

SVM ưu tiên ranh giới có **margin lớn**: khoảng cách nhỏ nhất từ các điểm huấn luyện gần nhất tới ranh giới được tối đa hóa.

Trong hình học hai chiều, margin là vùng nằm giữa hai đường thẳng song song với ranh giới quyết định, mỗi đường đi qua các điểm huấn luyện gần ranh giới nhất ở một phía.

### 3.2. Chuẩn hóa phương trình margin

Do có thể nhân phương trình siêu phẳng với một hằng số dương mà không đổi ranh giới, SVM chọn cách chuẩn hóa sao cho các điểm gần nhất thỏa:

\[
y_i(\mathbf w^\top\mathbf x_i+b)\ge1.
\]

Hai đường biên margin tương ứng là:

\[
\mathbf w^\top\mathbf x+b=+1
\]

và

\[
\mathbf w^\top\mathbf x+b=-1.
\]

Ranh giới phân loại nằm chính giữa:

\[
\mathbf w^\top\mathbf x+b=0.
\]

Khoảng cách từ ranh giới tới mỗi đường margin là:

\[
\frac1{\|\mathbf w\|_2}.
\]

Vì thế, **độ rộng toàn phần của margin** giữa hai đường biên là:

\[
M=\frac2{\|\mathbf w\|_2}.
\]

Tối đa hóa margin tương đương với tối thiểu hóa $\|\mathbf w\|_2$, hoặc thường viết mục tiêu:

\[
\frac12\|\mathbf w\|_2^2.
\]

### 3.3. Trực giác hình học

~~~text
Lớp -1                  Margin                  Lớp +1

  ●   ●       | x1+x2+b=-1 |   | x1+x2+b=0 |   | x1+x2+b=+1 |     ○  ○
       ●      |             |   |           |   |             |   ○
  ●           |             |   |           |   |             |        ○

               <--- 1/||w|| ---> <--- 1/||w|| --->
                    margin trái       margin phải

      ● / ○ gần hai đường biên nhất là các support vectors.
~~~

Sơ đồ chỉ minh họa khái niệm, không phải tỷ lệ hình học. Trong không gian nhiều chiều, hai đường biên trở thành hai siêu phẳng song song.

### 3.4. Vì sao margin lớn có ích?

Margin lớn thường giúp ranh giới ít nhạy hơn với những dao động nhỏ của điểm dữ liệu gần biên. Nếu hai lớp được tách rõ, một ranh giới đặt cách xa các điểm gần nhất có thể khái quát tốt hơn ranh giới đặt sát chúng.

Tuy nhiên, margin lớn **không bảo đảm** mô hình luôn dự đoán tốt. Kết quả còn phụ thuộc dữ liệu huấn luyện có đại diện cho dữ liệu tương lai không, đặc trưng có mang thông tin và được scale hợp lý không, quan hệ giữa lớp có thực sự gần tuyến tính không, có outlier/nhãn sai không và mức cho phép vi phạm margin có phù hợp không.

Margin là một nguyên tắc tối ưu hóa, không phải bằng chứng thay thế cho đánh giá trên dữ liệu chưa dùng để huấn luyện.

## 4. Support vectors: những điểm quyết định ranh giới

### 4.1. Support vector là gì?

**Support vectors** (vector hỗ trợ) là những quan sát huấn luyện nằm trên margin, nằm trong margin hoặc vi phạm margin trong mô hình soft-margin. Chúng là những điểm có vai trò trực tiếp trong việc xác định nghiệm SVM.

Trong hard-margin SVM, các support vectors nằm đúng trên hai đường margin. Trong soft-margin SVM, chúng có thể nằm đúng trên margin, giữa margin và ranh giới, hoặc sai phía ranh giới nếu bị phân loại sai.

### 4.2. Vì sao điểm gần biên quan trọng?

Nếu dịch chuyển một điểm nằm xa margin một chút, ranh giới tối ưu có thể không đổi. Nhưng thay đổi một support vector có thể làm đổi hướng hoặc vị trí siêu phẳng.

Điều này giải thích tên gọi «vector hỗ trợ»: nghiệm mô hình được hỗ trợ bởi một tập con quan sát quan trọng ở vùng biên.

### 4.3. Support vector không có nghĩa là điểm bất thường

Một support vector có thể là một quan sát bình thường nhưng nằm gần ranh giới giữa hai lớp. Không nên xóa support vectors chỉ vì chúng ảnh hưởng lớn đến mô hình.

Cần phân biệt support vector hợp lệ phản ánh dữ liệu thật, outlier khác biệt mạnh có thể do đặc điểm hiếm hoặc lỗi dữ liệu, và label noise là quan sát có nhãn sai hoặc không nhất quán.

Một điểm bất thường có thể trở thành support vector và ảnh hưởng lớn tới ranh giới; cần điều tra nguồn dữ liệu trước khi quyết định xử lý.

## 5. Hard-margin SVM: khi dữ liệu phân tách tuyến tính hoàn hảo

### 5.1. Điều kiện

Hard-margin SVM giả định có thể tìm được siêu phẳng phân tách mọi điểm huấn luyện mà không có điểm nào nằm trong margin hoặc bị phân loại sai.

Với nhãn $y_i\in\{-1,+1\}$, điều kiện là:

\[
y_i(\mathbf w^\top\mathbf x_i+b)\ge1
\quad\text{với mọi }i.
\]

Mô hình giải bài toán tối ưu:

\[
\begin{aligned}
\min_{\mathbf w,b}\quad&
\frac12\|\mathbf w\|_2^2\\
\text{subject to}\quad&
y_i(\mathbf w^\top\mathbf x_i+b)\ge1,
\quad i=1,\ldots,n.
\end{aligned}
\]

Tối thiểu hóa norm của $\mathbf w$ tương đương tối đa hóa độ rộng margin theo chuẩn hóa trên.

### 5.2. Khi nào hard margin phù hợp?

Hard margin chỉ phù hợp khi dữ liệu thực sự phân tách tuyến tính và không có nhiễu nhãn hoặc ngoại lệ khiến ràng buộc không thể thỏa mãn.

Trong dữ liệu thực tế, hai lớp thường chồng lấn. Một vài quan sát sai nhãn hoặc outlier cũng có thể khiến hard-margin không tồn tại hoặc tạo ranh giới không ổn định.

Do đó, hard-margin chủ yếu hữu ích để hiểu nguyên lý hình học và trường hợp lý tưởng. Trong thực hành, soft-margin thường thực tế hơn.

## 6. Soft-margin SVM: cho phép vi phạm có kiểm soát

### 6.1. Slack variables

Để xử lý dữ liệu không phân tách hoàn hảo, SVM thêm biến chùng (*slack variables*) $\xi_i\ge0$ cho từng quan sát:

\[
y_i(\mathbf w^\top\mathbf x_i+b)\ge1-\xi_i.
\]

Ý nghĩa:

- $\xi_i=0$: quan sát nằm trên hoặc ngoài margin ở phía đúng.
- $0<\xi_i<1$: quan sát nằm trong margin nhưng vẫn ở phía phân loại đúng.
- $\xi_i=1$: score bằng 0, nằm trên ranh giới.
- $\xi_i>1$: quan sát nằm sai phía ranh giới, bị phân loại sai.

Mục tiêu soft-margin:

\[
\begin{aligned}
\min_{\mathbf w,b,\boldsymbol\xi}\quad&
\frac12\|\mathbf w\|_2^2
+C\sum_{i=1}^{n}\xi_i\\
\text{subject to}\quad&
y_i(\mathbf w^\top\mathbf x_i+b)\ge1-\xi_i,\\
&\xi_i\ge0.
\end{aligned}
\]

Mô hình cân bằng hai mục tiêu: margin rộng thông qua việc giữ norm của $\mathbf w$ nhỏ; và ít vi phạm margin thông qua penalty cho tổng slack.

### 6.2. Hinge loss

Soft-margin có thể được viết bằng hàm mất mát hinge:

\[
\ell_{\mathrm{hinge}}(y,f(\mathbf x))
=\max(0,1-yf(\mathbf x)).
\]

Nếu $yf(\mathbf x)\ge1$, hinge loss bằng 0. Nếu điểm nằm trong margin hoặc bị phân loại sai, loss dương và tăng theo mức vi phạm.

Một dạng mục tiêu tương đương về trực giác là:

\[
\frac12\|\mathbf w\|_2^2
+C\sum_i\max(0,1-y_if(\mathbf x_i)).
\]

Quy ước chuẩn hóa tổng hay trung bình loss có thể khác giữa các thư viện và solver. Khi đọc tài liệu hoặc so sánh triển khai, cần xem chính xác cách tham số hóa mục tiêu.

### 6.3. Vai trò của C

$C$ điều khiển mức phạt cho vi phạm margin:

- **C lớn:** phạt vi phạm mạnh, mô hình ưu tiên phân loại đúng các điểm train và tránh vi phạm margin. Ranh giới có thể nhạy hơn với outlier.
- **C nhỏ:** cho phép vi phạm nhiều hơn để đổi lấy margin rộng và regularization mạnh hơn. Ranh giới có thể mượt hơn nhưng có nguy cơ underfit nếu quá nhỏ.

Không có giá trị C tốt cho mọi dữ liệu. Cần chọn bằng validation hoặc cross-validation phù hợp.

### 6.4. So sánh hard margin và soft margin

| Đặc điểm | Hard margin | Soft margin |
| --- | --- | --- |
| Vi phạm margin | Không cho phép | Cho phép có penalty |
| Điều kiện | Phân tách tuyến tính hoàn hảo | Chịu được lớp chồng lấn/nhiễu |
| Tối ưu hóa | Chỉ tối thiểu hóa norm dưới ràng buộc cứng | Cân bằng norm và slack |
| Outlier/nhãn sai | Có thể làm bài toán vô nghiệm hoặc ranh giới rất nhạy | Có thể kiểm soát ảnh hưởng qua C, nhưng vẫn nhạy nếu C quá lớn |
| Thực hành | Trường hợp lý tưởng/giải thích | Thường được dùng trong dữ liệu thực |

## 7. Trực giác về C và margin

Giả sử có một nhóm điểm nằm gần ranh giới hoặc nằm lẫn vào lớp kia.

- Khi C rất lớn, mô hình có xu hướng cố giảm lỗi/vi phạm trên train, có thể điều chỉnh ranh giới để xử lý cả điểm khó.
- Khi C nhỏ hơn, mô hình chấp nhận một số vi phạm để duy trì margin rộng hơn.
- Khi C quá nhỏ, ranh giới có thể bỏ qua cấu trúc quan trọng và dự đoán kém.
- Khi C quá lớn, mô hình có thể bị một số quan sát nhiễu chi phối.

Không nên diễn giải «C lớn luôn tạo margin nhỏ» như một định luật cho mọi bộ dữ liệu. C làm thay đổi trade-off tối ưu; vị trí và độ rộng ranh giới thực tế còn phụ thuộc hình học dữ liệu, scale và số điểm vi phạm.

### 7.1. Đánh đổi bias-variance

SVM với regularization mạnh hơn thường có ranh giới ít linh hoạt hơn và có thể có bias cao hơn. Regularization yếu hơn cho phép mô hình bám sát dữ liệu train hơn, nhưng có thể làm variance tăng.

Đánh đổi này nên được đánh giá bằng hiệu năng validation, độ ổn định qua các fold và phân tích lỗi theo nhóm, thay vì nhìn duy nhất vào số support vectors hoặc train accuracy.

## 8. Scale đặc trưng và hình học margin

### 8.1. Vì sao SVM nhạy với đơn vị?

SVM tối ưu margin dựa trên hình học trong không gian đặc trưng. Nếu một feature đo bằng đồng có giá trị hàng triệu, còn feature khác là số lần giao dịch từ 0 đến 10, khoảng cách và hướng vector có thể bị chi phối bởi thang đo.

Ví dụ thu nhập từ 5.000.000–100.000.000 đồng, tuổi từ 18–80 và số lần giao dịch từ 0–50. Nếu không scale, thay đổi thu nhập có thể chi phối vị trí siêu phẳng và margin. Đây không nhất thiết là ý nghĩa nghiệp vụ mong muốn.

### 8.2. Standardization

Một lựa chọn phổ biến:

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}.
\]

Trong đó $\mu_j$ và $\sigma_j$ phải được fit trên tập train. Sau đó áp dụng đúng tham số đó cho validation, test và dữ liệu mới.

Với SVM tuyến tính có regularization, scaling cũng ảnh hưởng cách penalty phân bổ giữa các hệ số. Vì vậy, scale là một phần của định nghĩa mô hình.

### 8.3. Đặc trưng nhị phân và danh mục

Không phải mọi cột đều nên được coi là biến số liên tục:

- ID khách hàng không phải đại lượng để tính khoảng cách.
- Danh mục không thứ bậc thường cần one-hot encoding.
- Biến thứ bậc chỉ nên mã hóa số nếu khoảng cách giữa mức có ý nghĩa.
- Cột nhị phân có thể giữ 0/1 nếu định nghĩa metric và trọng số phù hợp.

Khi one-hot một danh mục có nhiều mức, số cột có thể tăng đáng kể. Cần cân nhắc trọng số nhóm biến, dữ liệu thưa và cách xử lý danh mục mới.

### 8.4. Tiền xử lý phải nằm trong pipeline

Scaler, imputer và encoder phải được fit trên train trong từng fold. Nếu fit trên toàn bộ dữ liệu rồi mới chia, thống kê của validation/test đã ảnh hưởng đến quá trình huấn luyện.

Với dữ liệu nhóm hoặc thời gian, split cũng phải phản ánh kịch bản sử dụng. Pipeline không tự sửa được một chiến lược chia tập sai.

## 9. Khi ranh giới tuyến tính không đủ

### 9.1. Lớp chồng lấn hoặc hình dạng phức tạp

Nếu hai lớp không thể tách bằng một siêu phẳng trong không gian đặc trưng hiện tại, linear SVM không thể tạo ranh giới cong tùy ý.

Có thể cải thiện bằng cách tạo đặc trưng có ý nghĩa, thêm biến đổi phi tuyến hoặc tương tác, dùng kernel SVM để tính độ tương tự trong không gian đặc trưng biến đổi, hoặc dùng mô hình phi tuyến khác nếu phù hợp.

### 9.2. Ý tưởng kernel ở mức trực giác

Kernel cho phép mô hình xây dựng ranh giới phi tuyến trong không gian đầu vào bằng cách dùng tích vô hướng trong một không gian đặc trưng khác:

\[
K(\mathbf x,\mathbf z)
=\langle\phi(\mathbf x),\phi(\mathbf z)\rangle.
\]

Thay vì phải tạo tường minh vector $\phi(\mathbf x)$ có thể rất nhiều chiều, thuật toán dùng hàm kernel $K$ để tính tương tự trong không gian đó.

Một số kernel thường gặp:

- Linear: tích vô hướng tuyến tính.
- Polynomial: mô tả tương tác/bậc đa thức.
- RBF (Gaussian): tạo ranh giới linh hoạt theo khoảng cách.

Kernel SVM vẫn dựa trên nguyên lý margin, nhưng hình học tối ưu được diễn giải trong không gian đặc trưng do kernel xác định. Các tham số kernel như gamma cần được chọn bằng validation. Nội dung bài này tập trung vào trực giác maximum margin và ranh giới tuyến tính; kernel là phần mở rộng.

## 10. Support vectors, outlier và dữ liệu khó

### 10.1. Outlier có thể kéo ranh giới

Một điểm rất xa nhóm còn lại có thể có leverage lớn trong không gian đặc trưng. Nếu điểm đó trở thành support vector, nó có thể ảnh hưởng mạnh tới hướng hoặc vị trí ranh giới.

Soft-margin giảm yêu cầu phải phân loại đúng mọi điểm, nhưng không tự động làm SVM miễn nhiễm với outlier. C lớn vẫn có thể khiến mô hình cố gắng khớp điểm nhiễu.

### 10.2. Kiểm tra trước khi loại điểm

Khi một quan sát trở thành support vector hoặc có slack lớn, hãy kiểm tra đơn vị và lỗi nhập dữ liệu, nhãn có được gán đúng không, quan sát thuộc nhóm hiếm nhưng hợp lệ hay không, có thay đổi quy trình tạo dữ liệu không và dự đoán có quan trọng với nhóm đó trong triển khai không.

Không xóa support vector chỉ để tăng margin hoặc làm accuracy đẹp hơn. Nếu cần xử lý outlier, hãy xác định quy tắc từ train và báo cáo ảnh hưởng.

### 10.3. Mất cân bằng lớp

SVM có thể thiên về lớp phổ biến nếu loss tổng hợp không phản ánh chi phí lỗi mong muốn. Có thể dùng class weights để tăng penalty cho lỗi ở lớp quan trọng.

Trong scikit-learn, `class_weight="balanced"` tính trọng số nghịch với tần suất lớp trong tập huấn luyện. Đây là điểm bắt đầu, không phải cách thay thế cho phân tích chi phí nghiệp vụ. Cần đánh giá recall/precision theo lớp và hiệu năng trên validation.

## 11. SVM đa lớp

Nguyên lý margin thường được giới thiệu trước hết cho phân loại nhị phân. Với nhiều lớp, một số chiến lược mở rộng phổ biến là:

- **One-vs-one (OvO):** huấn luyện bộ phân loại cho từng cặp lớp; với K lớp có $K(K-1)/2$ bộ.
- **One-vs-rest (OvR):** huấn luyện một bộ phân loại cho mỗi lớp so với phần còn lại.

Một số estimator và thư viện chọn chiến lược khác nhau. Ví dụ `SVC` trong scikit-learn dùng OvO ở lớp đa lớp, còn `LinearSVC` mặc định sử dụng OvR. Cần kiểm tra tài liệu phiên bản đang dùng thay vì giả định mọi SVM đa lớp đều có cùng cách huấn luyện.

Các chiến lược đa lớp kết hợp nhiều ranh giới nhị phân; không nên diễn giải một score của bộ phân loại thành xác suất đa lớp nếu chưa có bước xác suất/calibration phù hợp.

## 12. Ví dụ Python: huấn luyện SVM tuyến tính

### 12.1. Tạo dữ liệu và fit

Ví dụ dưới đây tạo dữ liệu hai chiều cho hai lớp, chia train/test có phân tầng, chuẩn hóa đặc trưng và fit SVM tuyến tính.

~~~python
from sklearn.datasets import make_blobs
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
)

X, y = make_blobs(
    n_samples=240,
    centers=2,
    n_features=2,
    cluster_std=1.5,
    random_state=17,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)

model = make_pipeline(
    StandardScaler(),
    SVC(
        kernel="linear",
        C=1.0,
    ),
)

model.fit(X_train, y_train)
y_pred = model.predict(X_test)

print("Accuracy:", accuracy_score(y_test, y_pred))
print(confusion_matrix(y_test, y_pred))
print(classification_report(y_test, y_pred))
~~~

Pipeline đảm bảo StandardScaler chỉ học mean/std từ train. SVC dùng kernel tuyến tính; tham số C điều khiển trade-off giữa độ rộng margin và mức phạt vi phạm.

### 12.2. Xem hệ số và support vectors

~~~python
scaler = model.named_steps["standardscaler"]
svm = model.named_steps["svc"]

print("Classes:", svm.classes_)
print("Weights:", svm.coef_)
print("Intercept:", svm.intercept_)
print("Number of support vectors by class:", svm.n_support_)
print("Support vectors in scaled feature space:")
print(svm.support_vectors_)
~~~

Vì mô hình được fit trên dữ liệu đã scale, coef_ và intercept_ thuộc không gian đặc trưng chuẩn hóa. support_vectors_ cũng ở không gian đó. Nếu muốn đối chiếu với giá trị gốc, cần dùng đúng scaler đã fit để transform dữ liệu.

### 12.3. Vẽ ranh giới và margin trong không gian đã scale

Với hai đặc trưng, có thể vẽ đường score bằng 0 và hai đường margin bằng -1, +1:

~~~python
import numpy as np
import matplotlib.pyplot as plt

X_train_scaled = scaler.transform(X_train)
w = svm.coef_[0]
b = svm.intercept_[0]

x_min, x_max = (
    X_train_scaled[:, 0].min() - 1,
    X_train_scaled[:, 0].max() + 1,
)
y_min, y_max = (
    X_train_scaled[:, 1].min() - 1,
    X_train_scaled[:, 1].max() + 1,
)

xx, yy = np.meshgrid(
    np.linspace(x_min, x_max, 300),
    np.linspace(y_min, y_max, 300),
)

grid = np.c_[xx.ravel(), yy.ravel()]
scores = svm.decision_function(grid).reshape(xx.shape)

plt.figure(figsize=(8, 6))
plt.contour(
    xx,
    yy,
    scores,
    levels=[-1, 0, 1],
    linestyles=["--", "-", "--"],
)
plt.scatter(
    X_train_scaled[:, 0],
    X_train_scaled[:, 1],
    c=y_train,
    edgecolors="black",
    alpha=0.75,
)
plt.scatter(
    svm.support_vectors_[:, 0],
    svm.support_vectors_[:, 1],
    s=140,
    facecolors="none",
    edgecolors="black",
    linewidths=1.5,
    label="Support vectors",
)
plt.xlabel("Feature 1 (standardized)")
plt.ylabel("Feature 2 (standardized)")
plt.title("Linear SVM: decision boundary and margins")
plt.legend()
plt.show()
~~~

Đường liền là $f(\mathbf x)=0$; hai đường nét đứt là $f(\mathbf x)=-1$ và $f(\mathbf x)=+1$. Các vòng tròn lớn đánh dấu support vectors. Hình chỉ trực quan hóa tập train; chất lượng mô hình vẫn cần đánh giá trên test.

### 12.4. Thử nhiều giá trị C

~~~python
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("svm", SVC(kernel="linear")),
])

param_grid = {
    "svm__C": [0.001, 0.01, 0.1, 1, 10, 100],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    pipeline,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
)

search.fit(X_train, y_train)

print("Best C:", search.best_params_["svm__C"])
print("Best CV macro F1:", search.best_score_)

best_model = search.best_estimator_
test_pred = best_model.predict(X_test)
print(classification_report(y_test, test_pred))
~~~

GridSearchCV fit lại scaler trong từng fold. Cấu hình được chọn dựa trên cross-validation của train; test chỉ dùng sau khi đã chọn cấu hình. Với dữ liệu có thời gian hoặc nhóm, cần thay StratifiedKFold bằng chiến lược split phù hợp.

### 12.5. LinearSVC và SVC khác nhau thế nào?

`SVC(kernel="linear")` dùng giao diện SVC và có thể truy xuất support vectors. `LinearSVC` là triển khai tuyến tính khác, thường dùng solver tối ưu hóa phù hợp với dữ liệu lớn hơn; nó không cung cấp cùng thuộc tính support_vectors_ như SVC.

Hai estimator có thể khác nhau về solver, hàm mất mát, regularization và chi tiết đa lớp. Không nên kỳ vọng hệ số hoặc kết quả giống hệt chỉ vì cả hai đều có tên linear SVM.

## 13. Đánh giá và giới hạn của SVM

### 13.1. Phân loại đúng chưa đủ

Các metric phổ biến:

- Accuracy: tỷ lệ dự đoán đúng tổng thể.
- Precision: trong số dự đoán thuộc lớp dương, tỷ lệ đúng.
- Recall: trong số mẫu dương thật, tỷ lệ được tìm thấy.
- F1: trung bình điều hòa precision và recall.
- Confusion matrix: chỉ ra cặp lớp bị nhầm.

Với mất cân bằng lớp, cần xem macro F1, balanced accuracy và recall từng lớp thay vì chỉ accuracy.

### 13.2. Score không phải xác suất

decision_function của SVM trả score có dấu liên quan đến ranh giới. Giá trị 2 không có nghĩa xác suất đúng 200%, và score 0,5 không có nghĩa xác suất 50%.

Nếu cần xác suất, có thể dùng calibration trên một tập dữ liệu riêng hoặc quy trình cross-validation thích hợp. Sau hiệu chỉnh, vẫn cần kiểm tra calibration và đánh giá theo nhóm/giai đoạn.

### 13.3. Ngoại suy và vùng ít dữ liệu

SVM tuyến tính luôn có thể trả score cho một điểm mới, kể cả khi điểm đó rất xa vùng train. Nhưng quyết định ở vùng ít dữ liệu có thể không đáng tin.

Có thể theo dõi khoảng cách tới vùng dữ liệu train, phân phối đặc trưng và drift, mức score gần ranh giới, nhóm có recall thấp hoặc lỗi tập trung, và tỷ lệ dữ liệu mới nằm ngoài miền huấn luyện.

Không dùng khoảng cách tới ranh giới như một xác suất đã calibration. Một điểm xa ranh giới có thể vẫn là out-of-distribution.

### 13.4. Khi SVM có thể không phù hợp

Cần cân nhắc phương pháp khác hoặc thiết kế lại đặc trưng khi dữ liệu quá lớn và kernel SVM gây chi phí huấn luyện/bộ nhớ cao; số chiều hoặc đặc trưng không được scale/biểu diễn hợp lý; các lớp chồng lấn mạnh và ranh giới tuyến tính không đủ; cần xác suất được calibration tự nhiên hoặc suy luận hệ số theo cách khác; hoặc split hiện tại không phản ánh triển khai.

SVM vẫn là baseline mạnh trong nhiều bài toán, nhưng cần so sánh với logistic regression, cây quyết định, random forest hoặc mô hình khác trên cùng giao thức đánh giá.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm score với xác suất | Diễn giải sai độ tin cậy | Dùng score đúng nghĩa; calibration nếu cần xác suất. |
| Không scale đặc trưng | Margin bị chi phối bởi đơn vị lớn | Đặt scaler trong pipeline fit trên train. |
| Cho rằng hard margin luôn dùng được | Dữ liệu chồng lấn có thể không phân tách hoàn hảo | Dùng soft margin và chọn C. |
| Chọn C theo accuracy train | Có thể overfit hoặc underfit | Chọn trên validation/CV phù hợp. |
| C quá lớn khi có nhãn sai/outlier | Một số điểm nhiễu kéo ranh giới | Kiểm tra dữ liệu, thử C hợp lý và đánh giá độ nhạy. |
| Xóa mọi support vector | Loại bỏ các quan sát có thông tin biên quan trọng | Điều tra từng điểm và chỉ sửa khi có căn cứ. |
| So hệ số khi feature scale khác nhau | So sánh không cùng đơn vị | Ghi scale, quy đổi hệ số hoặc so trên cùng biểu diễn. |
| Dùng random split cho dữ liệu thời gian/nhóm | Leakage và điểm đánh giá lạc quan | Chia theo thời gian/nhóm đúng mục tiêu. |
| Nghĩ margin lớn bảo đảm tổng quát hóa | Bỏ qua drift, nhãn sai và dạng hàm | Đánh giá ngoài mẫu và theo nhóm. |
| Dùng SVM tuyến tính cho ranh giới cong mà không tạo feature | Underfit cấu trúc | Thử feature transform hoặc kernel trên validation. |

## 15. Bài tập tự kiểm tra

### Bài 1. Xác định ranh giới

Mô hình có:

\[
f(x_1,x_2)=2x_1-x_2-4.
\]

**Câu hỏi:** Viết phương trình ranh giới quyết định và vector pháp tuyến.

**Tự đối chiếu:**

\[
2x_1-x_2-4=0,\qquad \mathbf w=(2,-1).
\]

Vector pháp tuyến là $(2,-1)$.

### Bài 2. Phân loại theo score

Với hàm ở Bài 1, điểm A là $(1,1)$ và điểm B là $(3,1)$.

**Câu hỏi:** Mỗi điểm thuộc phía lớp nào theo quy tắc sign?

**Tự đối chiếu:**

- A: $f=2(1)-1-4=-3$, dự đoán -1.
- B: $f=2(3)-1-4=1$, dự đoán +1.

### Bài 3. Khoảng cách tới ranh giới

Siêu phẳng có $\mathbf w=(3,4)$ và $b=-10$. Điểm $\mathbf x=(2,2)$.

**Câu hỏi:** Tính khoảng cách hình học tới ranh giới.

**Tự đối chiếu:**

\[
f(\mathbf x)=3(2)+4(2)-10=4,\qquad
\|\mathbf w\|_2=5.
\]

\[
d=\frac{|4|}{5}=0{,}8.
\]

### Bài 4. Độ rộng margin

Một SVM có $\|\mathbf w\|_2=4$.

**Câu hỏi:** Khoảng cách từ ranh giới đến mỗi đường margin và độ rộng toàn phần là bao nhiêu?

**Tự đối chiếu:**

\[
d_{\text{một phía}}=1/4=0{,}25,
\qquad
M=2/4=0{,}5.
\]

### Bài 5. Diễn giải support vector

Một điểm huấn luyện nằm rất xa margin và được phân loại đúng.

**Câu hỏi:** Điểm này có nhất thiết là support vector không?

**Tự đối chiếu:** Không. Điểm nằm xa margin thường không trực tiếp quyết định nghiệm; support vectors là các điểm có ràng buộc margin hoạt động hoặc vi phạm theo nghiệm soft-margin.

### Bài 6. Hard margin hay soft margin?

Một tập dữ liệu có hai điểm bị gán nhãn sai khiến không thể tồn tại siêu phẳng phân tách tất cả điểm.

**Câu hỏi:** Nên dùng hard margin hay soft margin? Vì sao?

**Tự đối chiếu:** Soft margin cho phép slack và penalty cho vi phạm. Hard margin không có nghiệm khả thi nếu các ràng buộc không thể đồng thời thỏa.

### Bài 7. Slack variable

Một điểm có functional margin $y_if(\mathbf x_i)=0{,}4$.

**Câu hỏi:** Slack tối thiểu cần có là bao nhiêu?

**Tự đối chiếu:** Ràng buộc là $0{,}4\ge1-\xi_i$, nên $\xi_i\ge0{,}6$. Slack tối thiểu là 0,6; điểm nằm trong margin nhưng vẫn ở phía phân loại đúng.

### Bài 8. Hinge loss

Một điểm có $y_if(\mathbf x_i)=1{,}3$; điểm khác có giá trị 0,2.

**Câu hỏi:** Hinge loss của mỗi điểm là bao nhiêu?

**Tự đối chiếu:**

\[
\ell_1=\max(0,1-1{,}3)=0,
\qquad
\ell_2=\max(0,1-0{,}2)=0{,}8.
\]

Điểm thứ nhất ở ngoài margin; điểm thứ hai vi phạm margin.

### Bài 9. Tác động của C

Nhóm tăng C từ 0,1 lên 100 nhưng không thay đổi dữ liệu.

**Câu hỏi:** Mô hình đang ưu tiên điều gì hơn?

**Tự đối chiếu:** C lớn phạt vi phạm margin mạnh hơn, nên ưu tiên giảm slack/lỗi trên train hơn so với việc duy trì margin rộng. Điều này có thể cải thiện train fit nhưng cũng có thể nhạy với outlier; cần đánh giá validation.

### Bài 10. Scale đặc trưng

Một feature có giá trị từ 0 đến 10; feature khác từ 0 đến 1.000.000.

**Câu hỏi:** Vì sao cần cân nhắc scaling trước SVM?

**Tự đối chiếu:** Scale lớn có thể chi phối hình học và penalty, khiến ranh giới bị ảnh hưởng chủ yếu bởi một đơn vị đo. Fit scaler trên train rồi áp dụng cho các tập khác.

### Bài 11. Score và xác suất

Một SVM trả decision score là 2,4 cho một quan sát.

**Câu hỏi:** Có thể diễn giải là xác suất lớp dương 240% không?

**Tự đối chiếu:** Không. Đây là score có dấu, không phải xác suất. Nếu cần xác suất, phải dùng calibration và đánh giá calibration.

## 16. Checklist trước khi sử dụng SVM

- [ ] Xác định bài toán phân loại nhị phân hay chiến lược mở rộng đa lớp.
- [ ] Hiểu score $f(\mathbf x)$ và ranh giới $f(\mathbf x)=0$.
- [ ] Phân biệt functional margin với geometric margin.
- [ ] Hiểu hai đường margin $f(\mathbf x)=\pm1$ và độ rộng $2/\|\mathbf w\|_2$ theo chuẩn hóa SVM.
- [ ] Xác định support vectors và kiểm tra các điểm ảnh hưởng lớn.
- [ ] Chọn soft-margin khi dữ liệu có chồng lấn/nhiễu; điều chỉnh C trên validation.
- [ ] Scale feature trong pipeline fit trên train.
- [ ] Xử lý ID, danh mục, missing và outlier đúng ý nghĩa.
- [ ] Chọn split theo nhóm/thời gian nếu dữ liệu có phụ thuộc.
- [ ] Đánh giá confusion matrix, precision, recall, F1 và metric phù hợp chi phí lỗi.
- [ ] Không gọi decision score là xác suất; calibration nếu xác suất là yêu cầu.
- [ ] Kiểm tra dữ liệu ngoài miền và drift sau triển khai.
- [ ] Ghi lại feature schema, scaler, kernel, C, split, metric và phiên bản mô hình.

## Ghi nhớ

SVM tuyến tính phân loại bằng hàm quyết định $f(\mathbf x)=\mathbf w^\top\mathbf x+b$. Ranh giới là siêu phẳng $f(\mathbf x)=0$, vector $\mathbf w$ vuông góc với ranh giới. **Margin** đo khoảng cách từ ranh giới tới các điểm gần nhất; khi chuẩn hóa hai đường biên ở mức $\pm1$, độ rộng toàn phần là $2/\|\mathbf w\|_2$.

Hard-margin yêu cầu mọi điểm nằm đúng phía và ngoài margin; soft-margin thêm slack để cho phép vi phạm có kiểm soát. Tham số C điều khiển mức phạt cho các vi phạm. Support vectors là các quan sát quan trọng xác định nghiệm. Để có mô hình đáng tin, cần scale đặc trưng, chọn C bằng validation, kiểm tra outlier và đánh giá trên dữ liệu chưa dùng để huấn luyện. Margin lớn là nguyên tắc xây dựng ranh giới; khả năng khái quát hóa vẫn phải được xác minh bằng dữ liệu thực tế.

