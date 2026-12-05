# Tính ổn định của phương pháp và lan truyền sai số

Máy tính thực hiện phép tính trên một tập hữu hạn các số biểu diễn được. Nhiều số thực, chẳng hạn \(1/10\), không có biểu diễn nhị phân hữu hạn nên phải được làm tròn. Sai số nhỏ ở một bước có thể được khuếch đại qua các phép tính tiếp theo; một công thức toán học đúng vì thế chưa chắc tạo ra thuật toán số đáng tin cậy.

Để đánh giá một phương pháp tính toán, cần phân biệt **độ nhạy của bài toán** với **độ ổn định của thuật toán**. Độ nhạy mô tả nghiệm thay đổi thế nào khi dữ liệu đầu vào bị nhiễu. Độ ổn định mô tả thuật toán xử lý các phép tính gần đúng và sai số làm tròn ra sao. Một bài toán vốn nhạy không thể được làm hoàn toàn ít nhạy chỉ bằng cách đổi thuật toán, nhưng một thuật toán ổn định có thể tránh khuếch đại sai số không cần thiết.

Trong chương Tính toán số của COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này kết nối giới hạn sai số, hàm số, đại số tuyến tính và phân tích thuật toán. Người học sẽ biết ước lượng sai số đầu ra, nhận diện triệt tiêu số, chọn công thức ổn định và đánh giá kết quả bằng phần dư cùng số điều kiện.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt sai số tuyệt đối, sai số tương đối, sai số tiến và sai số lùi.
- Giải thích mô hình làm tròn của số học dấu phẩy động.
- Phân biệt độ điều kiện của bài toán với độ ổn định của thuật toán.
- Ước lượng sai số lan truyền qua hàm một biến và nhiều biến.
- Nhận diện hiện tượng triệt tiêu số và mất chữ số có nghĩa.
- Giải thích vì sao thứ tự cộng có thể làm thay đổi kết quả.
- So sánh công thức tính toán ổn định và kém ổn định.
- Đánh giá sai số trong thuật toán lặp và phép giải hệ tuyến tính.
- Dùng phần dư, số điều kiện và kiểm tra độ nhạy để đánh giá kết quả.
- Đề xuất cách giảm sai số làm tròn trong một quy trình tính toán.

## 1. Số gần đúng và sai số

### 1.1. Giá trị chính xác và giá trị tính được

Giả sử đại lượng thực cần tính là x, nhưng máy tính chỉ lưu được giá trị gần đúng \(\hat x\). Sai số có dấu là:

\[
e=\hat x-x
\]

Nếu \(\hat x>x\), sai số dương; nếu \(\hat x<x\), sai số âm.

Trong thực tế, giá trị chính xác có thể không biết. Ta vẫn có thể xây dựng cận sai số, so sánh hai phương pháp, hoặc dùng một nghiệm tham chiếu có độ chính xác cao hơn để đánh giá.

### 1.2. Sai số tuyệt đối

Sai số tuyệt đối:

\[
\boxed{E_{\mathrm{abs}}=|\hat x-x|}
\]

Nó đo độ chênh lệch theo đơn vị của đại lượng.

Ví dụ, giá trị chính xác là 2,5 giây và kết quả tính được là 2,48 giây:

\[
E_{\mathrm{abs}}=|2,48-2,5|=0,02\text{ giây}
\]

### 1.3. Sai số tương đối

Khi \(x\ne0\), sai số tương đối:

\[
\boxed{E_{\mathrm{rel}}=\frac{|\hat x-x|}{|x|}}
\]

Sai số tương đối không có đơn vị. Nó cho biết sai số tuyệt đối lớn hay nhỏ so với quy mô của giá trị thật.

Với ví dụ trên:

\[
E_{\mathrm{rel}}=\frac{0,02}{2,5}=0,008=0,8\%
\]

Nếu giá trị thật bằng 0, sai số tương đối theo công thức này không xác định; khi đó dùng sai số tuyệt đối hoặc một thang chuẩn khác.

### 1.4. Cận sai số

Nếu biết:

\[
|\hat x-x|\leq\varepsilon
\]

thì \(\varepsilon\) là cận trên của sai số tuyệt đối.

Nếu biết \(x\ne0\) và:

\[
\frac{|\hat x-x|}{|x|}\leq\eta
\]

thì \(\eta\) là cận trên của sai số tương đối.

Một cận sai số có ích khi nó được suy ra từ giả thiết rõ ràng. Không nên báo số chữ số thập phân của kết quả như thể đó là độ chính xác đã được chứng minh.

## 2. Sai số tiến và sai số lùi

Hai khái niệm này giúp đánh giá chất lượng thuật toán, đặc biệt khi nghiệm chính xác khó tính trực tiếp.

### 2.1. Sai số tiến

Giả sử bài toán cần tính \(y=F(x)\), còn thuật toán trả về \(\hat y\). **Sai số tiến** (forward error) đo độ khác nhau giữa kết quả tính được và kết quả đúng:

\[
\boxed{E_{\mathrm{forward}}=\|\hat y-y\|}
\]

Với bài toán vô hướng, có thể dùng sai số tuyệt đối hoặc tương đối.

Sai số tiến trả lời câu hỏi: kết quả cuối cùng lệch khỏi đáp án đúng bao nhiêu?

### 2.2. Sai số lùi

**Sai số lùi** (backward error) đo mức thay đổi nhỏ nhất cần áp dụng cho dữ liệu đầu vào để kết quả thuật toán tạo ra trở thành nghiệm chính xác của bài toán đã bị nhiễu.

Nếu thuật toán trả về \(\hat y\), ta tìm một nhiễu \(\Delta x\) sao cho:

\[
\hat y=F(x+\Delta x)
\]

Mức nhỏ nhất có thể của \(\|\Delta x\|\), theo một chuẩn hoặc thước đo đã chọn, là sai số lùi.

Trực giác: thay vì hỏi kết quả có gần nghiệm của dữ liệu gốc không, ta hỏi kết quả đó có phải nghiệm chính xác của một bài toán rất gần bài toán ban đầu không.

### 2.3. Thuật toán ổn định lùi

Một thuật toán được gọi là **ổn định lùi** (backward stable) nếu với mỗi đầu vào, kết quả tính được có thể được xem là nghiệm chính xác của một bài toán bị nhiễu rất nhỏ. Mức nhiễu thường được chặn bởi một đại lượng cùng bậc với sai số làm tròn của máy, có thể phụ thuộc kích thước bài toán.

Ổn định lùi là tiêu chuẩn mạnh và hữu ích, nhưng không đồng nghĩa sai số tiến luôn nhỏ. Nếu bài toán rất nhạy, một nhiễu đầu vào cực nhỏ vẫn có thể làm nghiệm thay đổi nhiều.

### 2.4. Quan hệ giữa sai số tiến, sai số lùi và điều kiện

Trong mô hình vi phân và với nhiễu đủ nhỏ, ta thường có quan hệ định tính:

\[
\boxed{
\text{sai số tiến}
\ \lesssim\
\text{số điều kiện}\times\text{sai số lùi}
}
\]

Vì vậy, một thuật toán ổn định lùi thường cho sai số tiến nhỏ khi bài toán có điều kiện tốt. Nếu bài toán kém điều kiện, sai số tiến vẫn có thể lớn dù sai số lùi nhỏ.

## 3. Số học dấu phẩy động

### 3.1. Vì sao phải làm tròn?

Máy tính biểu diễn số bằng một số hữu hạn bit. Trong hệ nhị phân, một số có dạng chuẩn hóa:

\[
x=(-1)^s(1.b_1b_2\ldots b_{p-1})_2\,2^e
\]

trong đó s là bit dấu, các bit \(b_i\) là phần định trị và e là số mũ.

Chỉ hữu hạn số có thể biểu diễn chính xác. Các số như \(1/10\) có khai triển nhị phân vô hạn tuần hoàn, nên khi lưu phải làm tròn.

### 3.2. Mô hình sai số làm tròn

Với phép toán cơ bản \(\circ\), mô hình thường dùng là:

\[
\boxed{
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),
\qquad |\delta|\leq u
}
\]

Trong đó:

- \(\operatorname{fl}\) là kết quả được làm tròn về định dạng máy.
- u là **unit roundoff** (đơn vị làm tròn).
- \(\delta\) là sai số tương đối của phép toán cụ thể.

Mô hình này áp dụng khi kết quả chính xác nằm trong vùng số chuẩn hóa có thể biểu diễn, không xảy ra tràn số và phép toán được làm tròn theo quy tắc giả định. Nó không mô tả đầy đủ trường hợp kết quả bằng 0, số dưới chuẩn, NaN hoặc vô cực.

### 3.3. Unit roundoff và machine epsilon

Với định dạng nhị phân có p bit chính xác trong phần định trị và làm tròn gần nhất:

\[
u=2^{-p}
\]

Trong IEEE 754 binary64, p = 53 nên:

\[
u=2^{-53}\approx1,11\times10^{-16}
\]

Khoảng cách từ 1 đến số dấu phẩy động kế tiếp lớn hơn 1 là:

\[
\varepsilon_{\mathrm{machine}}=2^{-52}
\approx2,22\times10^{-16}
\]

Một số tài liệu dùng từ “machine epsilon” theo quy ước khác; khi tính cận sai số, cần xác định rõ đang dùng u hay khoảng cách giữa 1 và số máy kế tiếp.

### 3.4. Sai số làm tròn qua nhiều phép toán

Nếu mỗi phép nhân hoặc cộng tạo một hệ số làm tròn \(1+\delta_i\), kết quả cuối có thể chứa tích của nhiều hệ số:

\[
\prod_{i=1}^{k}(1+\delta_i)
\]

Khi \(ku<1\), một cận thường dùng là:

\[
\boxed{
\left|\prod_{i=1}^{k}(1+\delta_i)-1\right|
\leq
\gamma_k,\qquad
\gamma_k=\frac{ku}{1-ku}
}
\]

Cận này giúp định lượng sai số tích lũy qua k bước trong các phân tích chuẩn. Nó cần giả thiết mô hình làm tròn phù hợp và không có tràn số; các phép cộng có triệt tiêu còn cần xét độ điều kiện của chính phép cộng.

### 3.5. Tràn số và hụt số

- **Tràn số (overflow):** kết quả có độ lớn vượt miền biểu diễn, có thể trở thành vô cực hoặc gây ngoại lệ tùy môi trường.
- **Hụt số (underflow):** kết quả khác 0 quá nhỏ, có thể được biểu diễn dưới dạng số dưới chuẩn với độ chính xác tương đối giảm, hoặc làm tròn về 0.
- **NaN:** giá trị không phải số, xuất hiện từ một số phép toán không hợp lệ như \(0/0\).
- **Vô cực:** có thể xuất hiện khi chia số hữu hạn cho 0 theo quy tắc IEEE hoặc do tràn số.

Một thuật toán ổn định về mặt đại số vẫn có thể thất bại nếu không xét miền biểu diễn và các ngoại lệ số học.

## 4. Độ điều kiện của bài toán

### 4.1. Độ nhạy với dữ liệu đầu vào

Một bài toán có thể được mô tả bởi ánh xạ:

\[
y=F(x)
\]

Nếu đầu vào thay đổi từ x thành \(x+\Delta x\), đầu ra thay đổi thành:

\[
\Delta y=F(x+\Delta x)-F(x)
\]

**Độ điều kiện** (conditioning) mô tả mức độ đầu ra nhạy với nhiễu đầu vào. Bài toán có điều kiện tốt nếu nhiễu tương đối nhỏ của dữ liệu thường chỉ gây thay đổi tương đối nhỏ của kết quả. Bài toán kém điều kiện nếu nhiễu rất nhỏ có thể gây thay đổi lớn.

Độ điều kiện là tính chất của bài toán và dữ liệu tại điểm đang xét, không phải tính chất riêng của một thuật toán.

### 4.2. Số điều kiện tuyệt đối

Với hàm khả vi một biến \(y=F(x)\), khi nhiễu nhỏ:

\[
\Delta y\approx F'(x)\Delta x
\]

Do đó:

\[
\boxed{\kappa_{\mathrm{abs}}(x)=|F'(x)|}
\]

đo độ nhạy tuyệt đối cục bộ của đầu ra theo đầu vào.

### 4.3. Số điều kiện tương đối

Khi x và F(x) khác 0, ta định nghĩa số điều kiện tương đối cục bộ:

\[
\boxed{
\kappa_{\mathrm{rel}}(x)
=\left|\frac{xF'(x)}{F(x)}\right|
}
\]

Từ xấp xỉ vi phân:

\[
\frac{|\Delta y|}{|y|}
\approx
\kappa_{\mathrm{rel}}(x)
\frac{|\Delta x|}{|x|}
\]

Số điều kiện cho biết hệ số khuếch đại gần đúng của sai số tương đối đầu vào thành sai số tương đối đầu ra.

Nếu \(F(x)=x^2\) với x khác 0:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x(2x)}{x^2}\right|=2
\]

Vì vậy sai số tương đối nhỏ của x gây sai số tương đối của \(x^2\) xấp xỉ gấp đôi.

### 4.4. Ví dụ bài toán kém điều kiện

Xét:

\[
F(x)=\frac1{1-x}
\]

Với \(x\ne1\):

\[
F'(x)=\frac1{(1-x)^2}
\]

Số điều kiện tương đối:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x}{1-x}\right|
\]

Tại \(x=0,99\):

\[
\kappa_{\mathrm{rel}}(0,99)=99
\]

Nhiễu tương đối khoảng 0,01% ở đầu vào có thể gây thay đổi tương đối cỡ 0,99% ở đầu ra theo xấp xỉ tuyến tính. Khi x tiến gần 1, số điều kiện tăng rất lớn; bài toán ngày càng nhạy.

### 4.5. Số điều kiện không phải sai số của thuật toán

Số điều kiện lớn không có nghĩa mọi thuật toán đều cho kết quả sai. Nó nói rằng bài toán nhạy với dữ liệu. Một thuật toán ổn định vẫn có thể trả về nghiệm chính xác của một đầu vào bị nhiễu rất nhỏ, nhưng nghiệm đó có thể khác đáng kể so với nghiệm của dữ liệu gốc.

Ngược lại, một bài toán có điều kiện tốt vẫn có thể được giải bằng thuật toán kém ổn định, làm sai số tính toán tăng lên không cần thiết.

## 5. Độ ổn định của thuật toán

### 5.1. Thuật toán ổn định và kém ổn định

Một thuật toán số được xem là ổn định nếu các sai số phát sinh trong quá trình tính toán được kiểm soát và không bị khuếch đại quá mức so với độ nhạy vốn có của bài toán.

Thuật toán kém ổn định có thể làm mất nhiều chữ số có nghĩa, khuếch đại sai số làm tròn hoặc tạo kết quả rất khác nhau khi thay đổi thứ tự phép tính dù biểu thức toán học tương đương.

### 5.2. Phân biệt ba khái niệm

| Khái niệm | Câu hỏi được trả lời | Phụ thuộc chủ yếu |
|---|---|---|
| Độ điều kiện | Dữ liệu nhiễu làm nghiệm đổi bao nhiêu? | Bản thân bài toán và đầu vào |
| Độ ổn định | Thuật toán có khuếch đại sai số tính toán không? | Cách tính và số học được dùng |
| Độ chính xác | Kết quả thực tế gần giá trị đúng bao nhiêu? | Cả bài toán, thuật toán và dữ liệu |

Một kết quả tốt thường cần bài toán đủ điều kiện, thuật toán ổn định và dữ liệu đầu vào đủ tin cậy.

### 5.3. Ổn định lùi và độ chính xác tiến

Một thuật toán ổn định lùi trả về kết quả chính xác cho một bài toán chỉ khác đầu vào ban đầu một lượng nhỏ. Nếu số điều kiện của bài toán vừa phải, kết quả thường có sai số tiến nhỏ.

Mối liên hệ định tính:

\[
\text{Sai số tiến}
\lesssim
\kappa_{\mathrm{rel}}\times
\text{Sai số lùi tương đối}
\]

Đây là cách nhìn quan trọng trong phân tích số: thay vì chỉ hỏi thuật toán có sai số làm tròn hay không, ta hỏi nó tương đương với việc giải chính xác bài toán nào gần bài toán ban đầu.

### 5.4. Ổn định không đồng nghĩa chính xác tuyệt đối

Không có thuật toán dấu phẩy động hữu hạn nào loại bỏ mọi sai số cho mọi đầu vào. Một thuật toán ổn định có thể vẫn có sai số ở mức cho phép của mô hình số học. Mục tiêu thực tế là giữ sai số có thể dự đoán, phù hợp với độ nhạy của bài toán và yêu cầu ứng dụng.

## 6. Lan truyền sai số qua một hàm

### 6.1. Xấp xỉ vi phân

Giả sử đầu vào x có sai số nhỏ \(\Delta x\), và đầu ra là:

\[
y=f(x)
\]

Nếu f khả vi tại x:

\[
f(x+\Delta x)
=f(x)+f'(x)\Delta x+O((\Delta x)^2)
\]

Do đó sai số đầu ra gần đúng:

\[
\boxed{\Delta y\approx f'(x)\Delta x}
\]

Lấy trị tuyệt đối:

\[
|\Delta y|\approx|f'(x)|\,|\Delta x|
\]

Đây là công thức cơ bản để ước lượng sai số lan truyền bậc nhất.

### 6.2. Ví dụ căn bậc hai

Giả sử x = 4 có sai số tuyệt đối không quá 0,01. Ta tính:

\[
y=\sqrt{x}
\]

Đạo hàm:

\[
f'(x)=\frac1{2\sqrt{x}}
\]

Tại x = 4:

\[
f'(4)=\frac14
\]

Vì vậy sai số đầu ra xấp xỉ:

\[
|\Delta y|\approx\frac14(0,01)=0,0025
\]

Giá trị đầu ra gần 2, nên sai số tương đối xấp xỉ 0,125%. Kết quả là ước lượng bậc nhất; nếu cần cận chặt, phải dùng định lý giá trị trung bình hoặc tính trực tiếp trên khoảng đầu vào.

### 6.3. Sai số tương đối của lũy thừa

Với \(y=x^p\), x khác 0:

\[
\frac{\Delta y}{y}
\approx p\frac{\Delta x}{x}
\]

Do đó số điều kiện tương đối có độ lớn \(|p|\). Với căn bậc hai, p = 1/2 nên sai số tương đối của kết quả xấp xỉ một nửa sai số tương đối của đầu vào.

## 7. Lan truyền sai số qua nhiều biến

### 7.1. Ma trận Jacobian

Với hàm:

\[
\mathbf y=F(\mathbf x)
\]

trong đó \(\mathbf x\in\mathbb R^n\) và \(\mathbf y\in\mathbb R^m\), khi nhiễu đầu vào nhỏ:

\[
\boxed{
\Delta\mathbf y
\approx
J_F(\mathbf x)\Delta\mathbf x
}
\]

Ma trận Jacobian:

\[
J_F(\mathbf x)=
\begin{bmatrix}
\frac{\partial F_1}{\partial x_1}&\cdots&
\frac{\partial F_1}{\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial F_m}{\partial x_1}&\cdots&
\frac{\partial F_m}{\partial x_n}
\end{bmatrix}
\]

cho biết mỗi đầu ra nhạy với từng đầu vào như thế nào.

### 7.2. Cận sai số theo chuẩn

Với một chuẩn vector và chuẩn ma trận tương thích:

\[
\|\Delta\mathbf y\|
\lesssim
\|J_F(\mathbf x)\|\,\|\Delta\mathbf x\|
\]

Đây là cận bậc nhất. Nó hữu ích để đánh giá trường hợp xấu nhất khi chỉ biết độ lớn nhiễu đầu vào.

### 7.3. Ví dụ tổng có trọng số

Cho:

\[
y=3x_1-2x_2+5x_3
\]

Nếu mỗi đầu vào có sai số tuyệt đối không quá \(\varepsilon\), thì:

\[
\begin{aligned}
|\Delta y|
&\leq3|\Delta x_1|
+2|\Delta x_2|+5|\Delta x_3|\\
&\leq10\varepsilon
\end{aligned}
\]

Cận này không giả định các sai số triệt tiêu nhau; nó là cận trường hợp xấu nhất.

### 7.4. Sai số ngẫu nhiên và hiệp phương sai

Nếu nhiễu đầu vào là biến ngẫu nhiên có vector kỳ vọng 0 và ma trận hiệp phương sai \(\Sigma_x\), xấp xỉ tuyến tính cho ma trận hiệp phương sai đầu ra:

\[
\boxed{
\Sigma_y\approx
J_F(\mathbf x)\Sigma_xJ_F(\mathbf x)^T
}
\]

Với đầu ra vô hướng \(y=f(\mathbf x)\):

\[
\operatorname{Var}(y)
\approx
\nabla f(\mathbf x)^T
\Sigma_x
\nabla f(\mathbf x)
\]

Nếu các sai số đầu vào độc lập, \(\Sigma_x\) là ma trận đường chéo. Nếu chúng tương quan, các phần tử ngoài đường chéo cũng đóng góp vào phương sai đầu ra.

## 8. Lan truyền sai số qua các phép toán cơ bản

Giả sử a và b có sai số nhỏ \(\Delta a,\Delta b\). Các công thức dưới đây là xấp xỉ bậc nhất.

### 8.1. Phép cộng

Với:

\[
y=a+b
\]

ta có:

\[
\Delta y\approx\Delta a+\Delta b
\]

Do đó:

\[
|\Delta y|\leq|\Delta a|+|\Delta b|
\]

Sai số tuyệt đối có thể cộng dồn. Sai số tương đối của tổng còn phụ thuộc độ lớn của tổng so với từng số hạng.

### 8.2. Phép trừ

Với:

\[
y=a-b
\]

ta có:

\[
\Delta y\approx\Delta a-\Delta b
\]

và:

\[
|\Delta y|\leq|\Delta a|+|\Delta b|
\]

Nếu a và b gần nhau, hiệu \(a-b\) nhỏ. Khi đó sai số tương đối của hiệu có thể rất lớn dù sai số tương đối của từng đầu vào nhỏ.

### 8.3. Phép nhân

Với:

\[
y=ab
\]

vi phân:

\[
\Delta y\approx b\Delta a+a\Delta b
\]

Nếu a và b khác 0:

\[
\boxed{
\frac{\Delta y}{y}
\approx
\frac{\Delta a}{a}+\frac{\Delta b}{b}
}
\]

Sai số tương đối của tích gần bằng tổng sai số tương đối có dấu của hai thừa số; cận trường hợp xấu nhất dùng tổng trị tuyệt đối.

### 8.4. Phép chia

Với \(y=a/b\), \(a\ne0\) và \(b\ne0\):

\[
\frac{\Delta y}{y}
\approx
\frac{\Delta a}{a}-\frac{\Delta b}{b}
\]

Khi b gần 0, bài toán chia có thể rất nhạy. Nếu b bằng 0, biểu thức không xác định.

### 8.5. Lũy thừa và hàm mũ

Với \(y=a^p\), \(a>0\):

\[
\frac{\Delta y}{y}
\approx p\frac{\Delta a}{a}
\]

Với \(y=e^a\):

\[
\Delta y\approx e^a\Delta a
\quad\Longrightarrow\quad
\frac{\Delta y}{y}\approx\Delta a
\]

Với \(y=\ln a\), \(a>0\):

\[
\Delta y\approx\frac{\Delta a}{a}
\]

Các công thức vi phân chỉ đáng tin khi nhiễu đủ nhỏ để các số hạng bậc cao bỏ qua được.

## 9. Triệt tiêu số và mất chữ số có nghĩa

### 9.1. Hiện tượng triệt tiêu

**Triệt tiêu số** (cancellation) xảy ra khi cộng hoặc trừ các giá trị gần bằng nhau, khiến kết quả nhỏ hơn nhiều so với các số tham gia. Các chữ số đầu của hai số gần nhau bị loại bỏ; sai số đã có trong đầu vào trở nên lớn so với hiệu.

Ví dụ, hai số:

\[
a=1,234567,\qquad b=1,234566
\]

có hiệu:

\[
a-b=0,000001
\]

Nếu mỗi đầu vào đã có sai số ở cỡ \(10^{-6}\), sai số đó có thể bằng hoặc lớn hơn chính hiệu cần tính.

### 9.2. Số điều kiện của phép trừ

Xét \(y=a-b\), với a và b gần nhau. Một thước đo độ nhạy tương đối theo các nhiễu tương đối độc lập của đầu vào là:

\[
\boxed{
\kappa_{\mathrm{sub}}
=\frac{|a|+|b|}{|a-b|}
}
\]

Khi a và b gần nhau, mẫu số rất nhỏ nên số điều kiện lớn. Điều này cho biết phép trừ nhạy với sai số đầu vào.

Một phép trừ được làm tròn đúng vẫn có thể cho kết quả kém chính xác tương đối nếu các đầu vào đã bị nhiễu. Vì vậy không nên chỉ quy lỗi cho phép trừ cuối cùng; nguồn gốc có thể là độ nhạy của biểu thức.

### 9.3. Ví dụ \(1-\cos x\)

Với x nhỏ, khai triển Taylor cho:

\[
1-\cos x
=\frac{x^2}{2}-\frac{x^4}{24}+O(x^6)
\]

Nếu tính trực tiếp \(1-\cos x\), giá trị \(\cos x\) rất gần 1. Khi làm tròn, \(\cos x\) có thể được lưu thành đúng 1, khiến hiệu tính được bằng 0 dù giá trị thật khác 0.

Dùng đồng nhất thức lượng giác:

\[
\boxed{
1-\cos x=2\sin^2\left(\frac x2\right)
}
\]

ta tránh phép trừ hai số gần bằng nhau. Với x nhỏ, biểu thức bên phải thường giữ được nhiều chữ số có nghĩa hơn.

### 9.4. Quy tắc thực hành

Khi thấy hiệu của hai đại lượng gần bằng nhau:

- Tìm một đồng nhất thức đại số hoặc lượng giác tương đương.
- Dùng khai triển chuỗi ở miền mà chuỗi hội tụ và có cận phần dư phù hợp.
- Tránh tính hai số lớn rồi trừ nếu có cách tính trực tiếp đại lượng nhỏ.
- Kiểm tra số điều kiện của biểu thức, không chỉ số phép toán.

## 10. Ví dụ thuật toán: nghiệm phương trình bậc hai

Xét phương trình:

\[
ax^2+bx+c=0,\qquad a\ne0
\]

Biệt thức:

\[
D=b^2-4ac
\]

Khi \(D\geq0\), công thức nghiệm thông thường là:

\[
x_{1,2}=\frac{-b\pm\sqrt D}{2a}
\]

### 10.1. Vì sao một nghiệm có thể kém chính xác?

Nếu b và \(\sqrt D\) gần bằng nhau, một trong hai tử số \(-b+\sqrt D\) hoặc \(-b-\sqrt D\) là hiệu của hai số gần bằng nhau. Phép trừ có thể làm mất nhiều chữ số có nghĩa của nghiệm nhỏ.

Ví dụ:

\[
x^2-10^8x+1=0
\]

Hai nghiệm có tích bằng 1 và một nghiệm xấp xỉ \(10^8\), nghiệm còn lại xấp xỉ \(10^{-8}\). Công thức thông thường tính nghiệm nhỏ bằng hiệu giữa hai số cỡ \(10^8\); các chữ số có nghĩa của nghiệm nhỏ rất dễ bị mất.

### 10.2. Công thức ổn định hơn

Đặt:

\[
q=-\frac12\left(b+\operatorname{sign}(b)\sqrt D\right)
\]

với \(b\ne0\) và \(D\geq0\). Sau đó tính:

\[
\boxed{
x_1=\frac qa,\qquad x_2=\frac cq
}
\]

Ta chọn dấu để phép cộng bên trong q ghép hai số cùng dấu, tránh triệt tiêu. Nghiệm còn lại được tính từ tích hai nghiệm \(x_1x_2=c/a\), thay vì dùng phép trừ nguy hiểm.

Với ví dụ \(a=1,b=-10^8,c=1\), ta có:

\[
q=-\frac12(-10^8-\sqrt D)
\]

q có độ lớn xấp xỉ \(10^8\). Hai nghiệm được tính lần lượt bằng q/a và c/q, cho các giá trị xấp xỉ \(10^8\) và \(10^{-8}\).

Nếu b = 0 hoặc q = 0, cần xử lý riêng để tránh chia cho 0; khi b = 0 và D > 0, có thể tính trực tiếp hai nghiệm \(\pm\sqrt D/(2a)\). Nếu D = 0, phương trình có nghiệm kép \(x=-b/(2a)\). Trong cài đặt tổng quát, cũng cần tính D theo cách giảm nguy cơ tràn hoặc hụt số khi các hệ số có độ lớn rất khác nhau.

Khi D rất gần 0, hai nghiệm gần nhau và bản thân bài toán tìm từng nghiệm có thể nhạy với nhiễu của các hệ số. Công thức ổn định hơn giúp tránh triệt tiêu không cần thiết, nhưng không thể loại bỏ độ nhạy vốn có của bài toán.

### 10.3. Bài học

Hai công thức đại số tương đương có thể có độ ổn định số khác nhau. Khi thiết kế thuật toán, cần xem xét phép toán trung gian và cách các số gần nhau được kết hợp, chứ không chỉ kiểm tra biểu thức có đúng về mặt ký hiệu hay không.

## 11. Sai số khi cộng nhiều số

### 11.1. Thứ tự cộng ảnh hưởng kết quả

Phép cộng số thực là kết hợp:

\[
(a+b)+c=a+(b+c)
\]

Nhưng phép cộng dấu phẩy động không luôn kết hợp chính xác vì mỗi bước có thể làm tròn.

Ví dụ trên định dạng dấu phẩy động có độ chính xác hữu hạn:

\[
(10^{16}+1)-10^{16}
\]

có thể cho kết quả 0, vì \(10^{16}+1\) được làm tròn thành \(10^{16}\) trước khi trừ. Trong khi đó:

\[
(10^{16}-10^{16})+1=1
\]

Thứ tự tính khác nhau cho kết quả khác nhau dù biểu thức toán học có cùng tổng chính xác.

### 11.2. Cận sai số cộng dồn

Với phép cộng tuần tự n số thực trong mô hình làm tròn chuẩn, một cận thường dùng cho sai số tuyệt đối là:

\[
|\operatorname{fl}(\sum_{i=1}^{n}x_i)-\sum_{i=1}^{n}x_i|
\leq
\gamma_{n-1}\sum_{i=1}^{n}|x_i|
\]

trong đó:

\[
\gamma_k=\frac{ku}{1-ku},\qquad ku<1
\]

Cận này cho thấy sai số tăng theo số phép cộng và tổng độ lớn các số hạng. Sai số tương đối còn phụ thuộc:

\[
\frac{\sum_i|x_i|}{|\sum_i x_i|}
\]

Nếu tổng thật gần 0 do các số hạng triệt tiêu nhau, sai số tương đối có thể rất lớn.

### 11.3. Cộng theo cặp

Thay vì cộng lần lượt từ trái sang phải, có thể cộng các cặp gần nhau rồi cộng kết quả từng tầng. Với dữ liệu có độ lớn tương đương, cách cộng theo cặp thường giảm số tầng làm tròn từ bậc n xuống bậc \(\log_2 n\).

Phương pháp này thường cải thiện sai số tích lũy, nhưng hiệu quả phụ thuộc phân bố độ lớn và dấu của các số hạng.

### 11.4. Cộng bù Neumaier

Một kỹ thuật cộng bù lưu lại phần bị mất trong mỗi phép cộng. Biến correction tích lũy phần hiệu chỉnh để cộng vào kết quả cuối.

~~~text
neumaierSum(values):
    sum = 0
    correction = 0

    for x in values:
        t = sum + x

        if abs(sum) >= abs(x):
            correction += (sum - t) + x
        else:
            correction += (x - t) + sum

        sum = t

    return sum + correction
~~~

Phương pháp cộng bù thường cải thiện độ chính xác khi các số hạng có độ lớn rất khác nhau. Nó không khôi phục thông tin đã mất trước khi dữ liệu được đưa vào, không tránh được mọi dạng tràn số và không bảo đảm kết quả chính xác tuyệt đối trong mọi trường hợp.

## 12. Sai số trong thuật toán lặp

### 12.1. Mô hình lặp điểm cố định

Một thuật toán lặp có thể có dạng:

\[
x_{k+1}=\Phi(x_k)
\]

Nghiệm cố định \(x^*\) thỏa:

\[
x^*=\Phi(x^*)
\]

Gọi \(e_k=x_k-x^*\) là sai số tại bước k. Nếu \(\Phi\) khả vi và sai số đủ nhỏ:

\[
e_{k+1}\approx\Phi'(x^*)e_k
\]

### 12.2. Khuếch đại hoặc suy giảm sai số

Đặt \(q=|\Phi'(x^*)|\):

- Nếu \(q<1\), sai số nhỏ thường suy giảm qua các bước lặp gần nghiệm.
- Nếu \(q>1\), sai số nhỏ có thể bị khuếch đại.
- Nếu \(q\) gần 1, hội tụ có thể chậm và sai số giảm ít qua mỗi bước.

Trong nhiều chiều, vai trò tương tự được thể hiện bởi chuẩn của Jacobian hoặc bán kính phổ của ma trận đạo hàm gần điểm cố định.

### 12.3. Sai số làm tròn được thêm ở mỗi bước

Giả sử mỗi bước còn có nhiễu tính toán \(\eta_k\):

\[
|e_{k+1}|\leq q|e_k|+|\eta_k|
\]

Nếu \(q<1\) và \(|\eta_k|\leq\eta\), ta suy ra:

\[
|e_k|
\leq q^k|e_0|
+\eta\sum_{j=0}^{k-1}q^j
\]

Do tổng hình học:

\[
\boxed{
|e_k|
\leq q^k|e_0|
+\eta\frac{1-q^k}{1-q}
}
\]

Khi k tăng, phần sai số ban đầu suy giảm nhưng sai số làm tròn có thể tạo một mức sàn xấp xỉ \(\eta/(1-q)\). Vì vậy lặp thêm mãi không nhất thiết làm kết quả tốt hơn.

### 12.4. Tiêu chuẩn dừng

Một thuật toán lặp thường dừng khi đạt một trong các điều kiện:

- Sai khác giữa hai bước liên tiếp nhỏ hơn dung sai.
- Phần dư của phương trình nhỏ hơn dung sai.
- Cận sai số đã chứng minh nhỏ hơn ngưỡng yêu cầu.
- Đạt số vòng lặp tối đa.

Chỉ dùng \(|x_{k+1}-x_k|\) nhỏ chưa đủ để bảo đảm nghiệm gần đúng nếu phương pháp không có cận hội tụ phù hợp. Một thuật toán có thể dừng vì bước cập nhật rất nhỏ nhưng vẫn ở xa nghiệm.

## 13. Độ ổn định khi giải hệ tuyến tính

### 13.1. Số điều kiện của ma trận

Xét hệ:

\[
A\mathbf x=\mathbf b
\]

với A khả nghịch. Số điều kiện theo chuẩn ma trận được định nghĩa:

\[
\boxed{\kappa(A)=\|A\|\,\|A^{-1}\|}
\]

Số điều kiện luôn không nhỏ hơn 1 với chuẩn ma trận cảm sinh. Giá trị lớn cho biết hệ nhạy với nhiễu trong A hoặc b.

### 13.2. Phần dư

Nếu thuật toán trả về \(\hat{\mathbf x}\), **phần dư** (residual) là:

\[
\boxed{\mathbf r=\mathbf b-A\hat{\mathbf x}}
\]

Phần dư đo mức độ nghiệm gần đúng không thỏa hệ gốc. Nếu r nhỏ, \(\hat{\mathbf x}\) gần thỏa các phương trình theo thang đo đã chọn.

Tuy nhiên, phần dư nhỏ không tự động bảo đảm sai số nghiệm nhỏ. Khi A kém điều kiện, một phần dư nhỏ vẫn có thể tương ứng với sai số lớn của nghiệm.

### 13.3. Liên hệ giữa phần dư và sai số nghiệm

Gọi \(\mathbf x\) là nghiệm chính xác và:

\[
\mathbf e=\hat{\mathbf x}-\mathbf x
\]

Vì \(A\mathbf x=\mathbf b\):

\[
A\mathbf e=A\hat{\mathbf x}-\mathbf b=-\mathbf r
\]

Do A khả nghịch:

\[
\mathbf e=-A^{-1}\mathbf r
\]

Suy ra:

\[
\|\mathbf e\|
\leq\|A^{-1}\|\,\|\mathbf r\|
\]

Chia cho \(\|\mathbf x\|\) và dùng \(\|\mathbf b\|\leq\|A\|\|\mathbf x\|\), ta có cận:

\[
\boxed{
\frac{\|\hat{\mathbf x}-\mathbf x\|}{\|\mathbf x\|}
\leq
\kappa(A)\frac{\|\mathbf r\|}{\|\mathbf b\|}
}
\]

với \(\mathbf b\ne\mathbf0\). Cận này giải thích vì sao cần xem cả phần dư lẫn số điều kiện của ma trận.

### 13.4. Ví dụ trực giác

Nếu \(\kappa(A)\) xấp xỉ \(10^8\) và phần dư tương đối xấp xỉ \(10^{-12}\), cận trên thô cho sai số tương đối của nghiệm có thể ở cỡ:

\[
10^8\cdot10^{-12}=10^{-4}
\]

Phần dư rất nhỏ vẫn có thể đi cùng sai số nghiệm đáng kể vì hệ nhạy.

### 13.5. Khử Gauss và chọn pivot

Trong khử Gauss, nếu chia cho một pivot rất nhỏ, sai số làm tròn có thể bị khuếch đại. **Chọn pivot từng phần** (partial pivoting) đổi hàng để chọn phần tử có trị tuyệt đối lớn nhất trong cột hiện tại ở các hàng còn lại trước khi khử.

Chiến lược này thường cải thiện độ ổn định thực tế bằng cách tránh chia cho pivot quá nhỏ. Nó không làm ma trận gốc bớt kém điều kiện và cũng không phải bảo đảm tuyệt đối cho mọi ma trận.

Khi giải hệ số học dấu phẩy động, cần phân biệt:

- Ma trận A kém điều kiện: bản thân nghiệm nhạy với dữ liệu.
- Phép khử kém ổn định: thuật toán tạo thêm sai số lớn.
- Phần dư nhỏ: nghiệm tính được thỏa hệ gần đúng.

Ba nhận xét này bổ sung cho nhau, không thay thế nhau.

## 14. Đánh giá độ ổn định của một công thức

Khi so sánh hai công thức tương đương, có thể thực hiện các bước:

1. Xác định đầu vào có thể bị nhiễu ở mức nào.
2. Tìm các phép trừ giữa những số gần nhau.
3. Kiểm tra phép chia cho số rất nhỏ và các lũy thừa dễ gây tràn/hụt số.
4. Ước lượng số điều kiện của bài toán và của các biểu thức trung gian.
5. Tìm công thức tương đương tránh triệt tiêu hoặc tránh tạo số trung gian quá lớn/nhỏ.
6. Phân tích sai số làm tròn tích lũy theo số phép toán.
7. So sánh kết quả với một cách tính độc lập hoặc độ chính xác cao hơn.
8. Kiểm tra phần dư, cận sai số và các trường hợp biên.

### 14.1. Tính ổn định không chỉ là đếm phép toán

Một công thức có ít phép toán hơn không nhất thiết ổn định hơn. Một công thức dài hơn có thể tránh phép trừ nguy hiểm hoặc duy trì các đại lượng ở thang đo phù hợp. Ngược lại, nhiều phép toán hơn cũng có thể tích lũy thêm sai số nếu không được tổ chức tốt.

Tiêu chí quan trọng là cách sai số được truyền qua các bước và cách biểu thức phản ứng với nhiễu đầu vào.

## 15. Vi phân số và sự cân bằng sai số

### 15.1. Sai phân tiến

Đạo hàm có thể được xấp xỉ bằng:

\[
f'(x)\approx\frac{f(x+h)-f(x)}{h}
\]

Với f đủ trơn, sai số cắt cụt của sai phân tiến có bậc \(O(h)\). Khi h quá nhỏ, hai giá trị \(f(x+h)\) và f(x) gần nhau, phép trừ dễ bị triệt tiêu; sai số làm tròn sau khi chia cho h có thể tăng.

### 15.2. Mô hình cân bằng sai số

Một mô hình đơn giản cho tổng sai số là:

\[
E(h)\approx C_1h+C_2\frac{u}{h}
\]

Trong đó:

- \(C_1h\) biểu diễn sai số cắt cụt.
- \(C_2u/h\) biểu diễn sai số làm tròn được khuếch đại khi chia cho h.

Nếu các hằng số có quy mô phù hợp, cân bằng hai thành phần cho h tối ưu có bậc:

\[
h\sim\sqrt u
\]

Vì vậy giảm h mãi không làm xấp xỉ đạo hàm tốt hơn.

### 15.3. Sai phân trung tâm

Nếu f có đủ đạo hàm, sai phân trung tâm:

\[
f'(x)\approx
\frac{f(x+h)-f(x-h)}{2h}
\]

có sai số cắt cụt bậc \(O(h^2)\). Sai số làm tròn vẫn tăng khi h quá nhỏ, thường có mô hình:

\[
E(h)\approx C_1h^2+C_2\frac{u}{h}
\]

Từ đó bước h cân bằng có bậc:

\[
h\sim u^{1/3}
\]

Đây là quy tắc bậc, không phải giá trị h tối ưu phổ quát; thang đo của x, độ lớn f và các đạo hàm cũng ảnh hưởng lựa chọn thực tế.

## 16. Đánh giá và kiểm thử kết quả số

### 16.1. Kiểm tra bằng đồng nhất thức hoặc bất biến

Nếu một kết quả phải thỏa quan hệ toán học, hãy tính phần dư của quan hệ đó. Ví dụ:

- Nghiệm phương trình phải làm giá trị vế trái gần 0.
- Vector riêng phải làm \(\|A\mathbf v-\lambda\mathbf v\|\) nhỏ.
- Nghiệm hệ tuyến tính phải có phần dư \(\|\mathbf b-A\hat{\mathbf x}\|\) nhỏ.
- Xác suất phải nằm trong [0,1] và tổng xác suất của một phân phối phải bằng 1 trong sai số cho phép.

### 16.2. Kiểm tra bằng nhiều cách tính

Tính cùng một đại lượng bằng hai công thức có cấu trúc số học khác nhau. Nếu kết quả chênh lệch đáng kể, cần điều tra độ nhạy, triệt tiêu, tràn/hụt số và thứ tự phép tính.

Hai cách tính cho kết quả giống nhau không phải chứng minh tuyệt đối rằng kết quả đúng, vì chúng có thể cùng mắc một sai lệch.

### 16.3. Thử với đầu vào khó

Không chỉ thử các giá trị thông thường. Nên thử:

- Hai số gần bằng nhau.
- Giá trị rất lớn hoặc rất nhỏ.
- Đầu vào gần điểm làm mẫu số bằng 0.
- Đầu vào khiến hai số hạng lớn triệt tiêu.
- Trường hợp nghiệm kép hoặc nhiều nghiệm gần nhau.
- Dữ liệu có thang đo rất khác nhau.

### 16.4. Dùng độ chính xác cao hơn làm tham chiếu

Có thể tính một số trường hợp bằng kiểu số có độ chính xác cao hơn, số học đa chính xác hoặc một phương pháp độc lập để làm giá trị tham chiếu. Khi so sánh, cần nhớ rằng tham chiếu cũng có sai số và cần đủ chính xác so với kết quả đang đánh giá.

## 17. Những lỗi thường gặp

**Nhầm sai số tuyệt đối với sai số tương đối.** Sai số tuyệt đối có đơn vị; sai số tương đối được chuẩn hóa theo độ lớn giá trị thật và không xác định khi giá trị thật bằng 0.

**Nhầm độ điều kiện với độ ổn định.** Độ điều kiện là độ nhạy vốn có của bài toán; độ ổn định là cách thuật toán xử lý sai số.

**Cho rằng sai số làm tròn luôn nhỏ hơn sai số dữ liệu.** Sai số có thể được khuếch đại bởi biểu thức nhạy hoặc chuỗi phép tính.

**Cho rằng phép tính đúng theo đại số sẽ ổn định trên máy tính.** Các công thức tương đương có thể có hành vi số học rất khác nhau.

**Trừ hai số gần bằng nhau mà không phân tích.** Kết quả nhỏ có thể làm sai số đầu vào chiếm tỷ lệ lớn; nên tìm công thức thay thế.

**Cộng số thực theo thứ tự tùy ý.** Phép cộng dấu phẩy động không kết hợp chính xác; thứ tự và kỹ thuật cộng có thể ảnh hưởng kết quả.

**Tăng số vòng lặp vô hạn để mong chính xác hơn.** Sai số làm tròn được thêm ở mỗi bước có thể tạo mức sàn hoặc khiến thuật toán mất ổn định.

**Chỉ nhìn phần dư mà bỏ qua số điều kiện.** Phần dư nhỏ không bảo đảm sai số nghiệm nhỏ khi ma trận kém điều kiện.

**Dùng pivot nhỏ trong khử Gauss mà không kiểm soát.** Chia cho số rất nhỏ có thể khuếch đại sai số; chọn pivot từng phần thường giúp cải thiện.

**Giảm bước sai phân h mãi.** h quá nhỏ làm sai số làm tròn tăng; cần cân bằng sai số cắt cụt và sai số làm tròn.

**Xem kết quả từ một cách tính là bằng chứng duy nhất.** Nên kết hợp cận sai số, phần dư, kiểm thử trường hợp khó và phương pháp độc lập.

## 18. Quy trình phân tích ổn định và sai số

Khi thiết kế hoặc đánh giá một phương pháp tính toán, hãy thực hiện:

1. **Mô tả đại lượng cần tính.** Xác định đầu vào, đầu ra và đơn vị.
2. **Xác định nguồn sai số.** Phân biệt sai số đo, sai số mô hình, sai số cắt cụt và sai số làm tròn.
3. **Đánh giá độ điều kiện.** Ước lượng độ nhạy của đầu ra đối với nhiễu dữ liệu.
4. **Phân tích biểu thức.** Tìm triệt tiêu, chia cho số nhỏ, lũy thừa nguy hiểm và thay đổi thang đo.
5. **Chọn thuật toán.** Ưu tiên cách tính có sai số lùi nhỏ và tránh khuếch đại không cần thiết.
6. **Lan truyền cận sai số.** Dùng đạo hàm, Jacobian, chuẩn hoặc mô hình xác suất phù hợp.
7. **Kiểm tra số học máy.** Xem xét độ chính xác, overflow, underflow và quy tắc làm tròn.
8. **Đánh giá kết quả.** Tính phần dư, kiểm tra bất biến và thử đầu vào khó.
9. **Báo cáo độ tin cậy.** Nêu số chữ số đáng tin, cận sai số hoặc giới hạn của phương pháp.

## 19. Bài tập tự kiểm tra

### Bài 1: Sai số tuyệt đối và tương đối

Giá trị đúng là 50, kết quả tính được là 49,9. Tính sai số tuyệt đối và sai số tương đối.

**Đáp án:**

\[
E_{\mathrm{abs}}=0,1,\qquad
E_{\mathrm{rel}}=\frac{0,1}{50}=0,002=0,2\%
\]

### Bài 2: Số điều kiện của bình phương

Với \(f(x)=x^2\), \(x\ne0\), số điều kiện tương đối cục bộ bằng bao nhiêu?

**Đáp án:**

\[
\kappa_{\mathrm{rel}}
=\left|\frac{x(2x)}{x^2}\right|=2
\]

### Bài 3: Lan truyền sai số qua căn

Đầu vào x = 9 có sai số tuyệt đối nhỏ không quá 0,03. Ước lượng sai số tuyệt đối của \(\sqrt{x}\) bằng vi phân.

**Đáp án:** \(f'(x)=1/(2\sqrt{x})\), nên \(f'(9)=1/6\). Sai số đầu ra xấp xỉ không quá \(0,03/6=0,005\).

### Bài 4: Độ nhạy gần điểm kỳ dị

Với \(F(x)=1/(1-x)\), tính số điều kiện tương đối tại x = 0,9.

**Đáp án:**

\[
\kappa_{\mathrm{rel}}(0,9)
=\left|\frac{0,9}{1-0,9}\right|=9
\]

### Bài 5: Triệt tiêu

Vì sao phép tính \(1-\cos(10^{-8})\) có thể cho kết quả kém chính xác?

**Đáp án:** \(\cos(10^{-8})\) rất gần 1. Phép trừ hai số gần bằng nhau có thể làm mất các chữ số có nghĩa. Dùng \(2\sin^2(5\times10^{-9})\) thường ổn định hơn.

### Bài 6: Cộng số theo thứ tự

Giải thích vì sao \((10^{16}+1)-10^{16}\) có thể khác \((10^{16}-10^{16})+1\) trong số học dấu phẩy động.

**Đáp án:** Phép cộng \(10^{16}+1\) có thể làm tròn thành \(10^{16}\), làm mất số 1 trước khi trừ. Ở thứ tự còn lại, hai số lớn triệt tiêu trước và số 1 được giữ lại.

### Bài 7: Sai số lặp

Một phép lặp có hệ số co q = 0,5 và mỗi bước thêm sai số không quá \(\eta=10^{-6}\). Mức sàn sai số do nhiễu lặp được chặn xấp xỉ bởi bao nhiêu?

**Đáp án:**

\[
\frac{\eta}{1-q}
=\frac{10^{-6}}{0,5}=2\times10^{-6}
\]

### Bài 8: Phần dư hệ tuyến tính

Với nghiệm gần đúng \(\hat{\mathbf x}\), phần dư của hệ \(A\mathbf x=\mathbf b\) được định nghĩa thế nào?

**Đáp án:**

\[
\mathbf r=\mathbf b-A\hat{\mathbf x}
\]

### Bài 9: Độ điều kiện ma trận

Một ma trận A có số điều kiện rất lớn. Điều đó nói gì về nghiệm hệ \(A\mathbf x=\mathbf b\)?

**Đáp án:** Nghiệm nhạy với nhiễu trong A hoặc b. Một phần dư nhỏ vẫn có thể đi cùng sai số nghiệm lớn.

### Bài 10: Ổn định lùi

Một thuật toán ổn định lùi có bảo đảm sai số tiến nhỏ trong mọi bài toán không?

**Đáp án:** Không. Nếu bài toán kém điều kiện, nhiễu đầu vào rất nhỏ tương đương với sai số lùi nhỏ vẫn có thể gây sai số tiến lớn.

### Bài 11: Chọn pivot

Vì sao khử Gauss thường dùng chọn pivot từng phần?

**Đáp án:** Đổi hàng để chọn phần tử có trị tuyệt đối lớn nhất trong cột hiện tại giúp tránh chia cho pivot quá nhỏ và thường giảm khuếch đại sai số làm tròn.

### Bài 12: Bước sai phân

Vì sao giảm h mãi trong công thức sai phân tiến không làm xấp xỉ đạo hàm tốt hơn?

**Đáp án:** Sai số cắt cụt giảm theo h, nhưng sai số làm tròn bị khuếch đại theo khoảng \(u/h\). Khi h quá nhỏ, thành phần làm tròn chiếm ưu thế.

## Kết luận

Sai số trong tính toán số đến từ dữ liệu, mô hình, phép xấp xỉ và số học hữu hạn. Độ điều kiện mô tả độ nhạy vốn có của bài toán; độ ổn định mô tả cách thuật toán kiểm soát sai số phát sinh. Công thức vi phân và Jacobian giúp ước lượng sai số lan truyền, còn phân tích sai số lùi giải thích vì sao một thuật toán ổn định có thể cho kết quả đáng tin khi bài toán đủ điều kiện. Triệt tiêu số, thứ tự cộng, phép chia cho số nhỏ và sai số tích lũy trong vòng lặp đều có thể làm giảm độ chính xác. Khi đánh giá một kết quả, cần xem đồng thời độ nhạy, phần dư, cận sai số, cách triển khai số học và các trường hợp đầu vào khó.
