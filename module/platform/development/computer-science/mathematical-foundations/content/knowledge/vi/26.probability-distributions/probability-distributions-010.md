# Phân phối đa thức và nhiều loại kết quả

Trong nhiều thí nghiệm, mỗi lần thực hiện có thể cho ra một trong nhiều loại kết quả. Một yêu cầu có thể được xử lý thành công, thất bại hoặc bị từ chối; một sản phẩm có thể thuộc một trong nhiều nhóm chất lượng; một gói tin có thể được phân loại theo nhiều trạng thái. Khi lặp lại thí nghiệm nhiều lần và quan tâm số lần xuất hiện của từng loại, **phân phối đa thức** (multinomial distribution) là mô hình xác suất phù hợp.

Phân phối đa thức mở rộng phân phối nhị thức từ hai loại kết quả sang \(r\) loại. Nó kết hợp hai ý tưởng: mỗi phép thử độc lập có cùng xác suất cho từng loại, và hệ số đa thức đếm số thứ tự khác nhau tạo ra cùng một bộ số lượng.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Phân phối đa thức hỗ trợ mô hình hóa nhiều trạng thái loại trừ nhau, phân tích tần suất sự kiện, kiểm thử phần mềm và các bài toán phân loại.

## 1. Mô hình nhiều loại kết quả

Xét một thí nghiệm được lặp lại \(n\) lần. Mỗi lần thử:

1. Chỉ cho ra đúng một trong \(r\) loại kết quả.
2. Có cùng xác suất \(p_i\) để cho ra loại \(i\), với \(i=1,\ldots,r\).
3. Độc lập với các lần thử khác.

Các xác suất thỏa:

\[
p_i\geq0,\qquad \sum_{i=1}^{r}p_i=1.
\]

Gọi \(X_i\) là số lần loại \(i\) xuất hiện trong \(n\) lần thử. Khi đó:

\[
X_1+X_2+\cdots+X_r=n.
\]

Vector:

\[
\mathbf X=(X_1,X_2,\ldots,X_r)
\]

là vector đếm số lần xuất hiện của từng loại.

Ta viết:

\[
\boxed{\mathbf X\sim\operatorname{Multinomial}(n;p_1,\ldots,p_r).}
\]

### Ví dụ về các loại kết quả

Một hệ thống xử lý 100 yêu cầu. Mỗi yêu cầu được phân vào đúng một trong ba trạng thái:

- Thành công: xác suất \(p_1=0,90\).
- Lỗi phía máy khách: xác suất \(p_2=0,06\).
- Lỗi phía máy chủ: xác suất \(p_3=0,04\).

Gọi \(X_1,X_2,X_3\) lần lượt là số yêu cầu thuộc ba trạng thái. Ta có:

\[
X_1+X_2+X_3=100.
\]

Phân phối đa thức mô tả xác suất của mọi bộ số lượng có tổng bằng 100, chẳng hạn \((90,6,4)\) hoặc \((92,5,3)\).

Mô hình chỉ phù hợp nếu mỗi yêu cầu có cùng xác suất trạng thái và các kết quả giữa các yêu cầu độc lập. Nếu tải hệ thống làm xác suất lỗi thay đổi theo thời gian hoặc các yêu cầu ảnh hưởng lẫn nhau, cần mô hình khác hoặc bổ sung giả định.

## 2. Công thức xác suất đa thức

Cho các số nguyên không âm \(x_1,\ldots,x_r\) thỏa:

\[
x_1+x_2+\cdots+x_r=n.
\]

Xác suất để loại thứ nhất xuất hiện đúng \(x_1\) lần, loại thứ hai đúng \(x_2\) lần, ..., loại thứ \(r\) đúng \(x_r\) lần là:

\[
\boxed{
P(X_1=x_1,\ldots,X_r=x_r)
=
\frac{n!}{x_1!x_2!\cdots x_r!}
\prod_{i=1}^{r}p_i^{x_i}.
}
\]

Viết đầy đủ:

\[
P(\mathbf X=\mathbf x)
=
\frac{n!}{x_1!\cdots x_r!}
p_1^{x_1}\cdots p_r^{x_r}.
\]

Hệ số:

\[
\binom{n}{x_1,\ldots,x_r}
=\frac{n!}{x_1!\cdots x_r!}
\]

được gọi là **hệ số đa thức** (multinomial coefficient). Nó đếm số cách sắp xếp \(n\) vị trí thành \(r\) loại với số lượng đã cố định.

Nếu các \(x_i\) không phải số nguyên không âm hoặc tổng của chúng khác \(n\), xác suất của bộ đó bằng 0. Nếu \(p_i=0\), loại \(i\) không thể xuất hiện; bộ có \(x_i>0\) cũng có xác suất 0. Khi \(p_i=0\) và \(x_i=0\), thừa số \(p_i^{x_i}\) được hiểu là 1 trong công thức này.

## 3. Vì sao công thức có hệ số đa thức?

Trước tiên, xét một chuỗi kết quả cụ thể có đúng \(x_i\) lần xuất hiện loại \(i\). Vì các lần thử độc lập và xác suất của mỗi loại không đổi, xác suất của chuỗi đó là:

\[
p_1^{x_1}p_2^{x_2}\cdots p_r^{x_r}.
\]

Tuy nhiên, có nhiều chuỗi thứ tự khác nhau tạo ra cùng bộ số lượng \((x_1,\ldots,x_r)\). Số chuỗi đó là:

\[
\binom{n}{x_1,\ldots,x_r}
=\frac{n!}{x_1!\cdots x_r!}.
\]

Ta có thể đếm bằng cách chọn vị trí cho từng loại:

1. Chọn \(x_1\) trong \(n\) vị trí cho loại 1.
2. Chọn \(x_2\) trong \(n-x_1\) vị trí còn lại cho loại 2.
3. Tiếp tục cho đến loại cuối.

Số cách là:

\[
\binom{n}{x_1}
\cdot\binom{n-x_1}{x_2}
\cdots
=\frac{n!}{x_1!\cdots x_r!}.
\]

Các chuỗi khác thứ tự là những kết quả rời nhau, nên cộng xác suất của chúng:

\[
P(\mathbf X=\mathbf x)
=
\frac{n!}{x_1!\cdots x_r!}
\prod_{i=1}^{r}p_i^{x_i}.
\]

Như vậy, công thức gồm xác suất của một chuỗi cụ thể nhân với số chuỗi có cùng tần suất.

## 4. Ví dụ tính xác suất

Một phép thử độc lập có ba loại kết quả A, B, C với xác suất:

\[
p_A=0,5,\qquad p_B=0,3,\qquad p_C=0,2.
\]

Thực hiện 10 lần. Tính xác suất A xuất hiện 5 lần, B xuất hiện 3 lần và C xuất hiện 2 lần.

Ta có:

\[
(X_A,X_B,X_C)=(5,3,2).
\]

Hệ số đa thức:

\[
\frac{10!}{5!\,3!\,2!}=2520.
\]

Xác suất của một chuỗi cụ thể có các số lượng này:

\[
0,5^5\cdot0,3^3\cdot0,2^2.
\]

Do đó:

\[
\begin{aligned}
P(X_A=5,X_B=3,X_C=2)
&=2520(0,5)^5(0,3)^3(0,2)^2\\
&=0,08505.
\end{aligned}
\]

Xác suất xấp xỉ \(8,505\%\).

### Ví dụ thứ hai

Thực hiện 4 lần thử với ba loại kết quả có xác suất \(0,5\), \(0,3\), \(0,2\). Xác suất bộ số lượng \((2,1,1)\) là:

\[
\begin{aligned}
P(2,1,1)
&=\frac{4!}{2!\,1!\,1!}
(0,5)^2(0,3)(0,2)\\
&=12\cdot0,25\cdot0,3\cdot0,2\\
&=0,18.
\end{aligned}
\]

Có 12 chuỗi khác nhau tạo ra hai lần A, một lần B và một lần C.

## 5. Tổng xác suất bằng 1

Phân phối đa thức là một phân phối xác suất hợp lệ. Ta có thể kiểm tra bằng định lý đa thức:

\[
\begin{aligned}
&\sum_{\substack{x_1+\cdots+x_r=n\\x_i\geq0}}
\frac{n!}{x_1!\cdots x_r!}
\prod_{i=1}^{r}p_i^{x_i}\\
&=(p_1+\cdots+p_r)^n\\
&=1^n=1.
\end{aligned}
\]

Tổng được lấy trên mọi bộ số nguyên không âm có tổng bằng \(n\). Mỗi bộ mô tả một cách phân bổ tần suất giữa các loại; tất cả các bộ đó bao phủ mọi kết quả có thể.

## 6. Liên hệ với phân phối nhị thức

Phân phối nhị thức là trường hợp đặc biệt của phân phối đa thức khi chỉ có hai loại kết quả.

Nếu mỗi lần thử có:

- Thành công với xác suất \(p\).
- Thất bại với xác suất \(1-p\).

và \(X\) là số lần thành công trong \(n\) lần thử, thì:

\[
P(X=k)=\binom{n}{k}p^k(1-p)^{n-k}.
\]

Đây chính là phân phối đa thức với \(r=2\):

\[
(X_1,X_2)\sim
\operatorname{Multinomial}(n;p,1-p),
\]

trong đó \(X_1=X\) và \(X_2=n-X\).

### Gộp nhiều loại thành hai nhóm

Giả sử có \(r\) loại kết quả. Gộp một tập loại \(S\) thành nhóm thứ nhất và các loại còn lại thành nhóm thứ hai. Tổng số lần xuất hiện trong nhóm \(S\):

\[
X_S=\sum_{i\in S}X_i
\]

có phân phối nhị thức:

\[
\boxed{
X_S\sim\operatorname{Binomial}
\left(n,\sum_{i\in S}p_i\right).
}
\]

Ví dụ, với ba trạng thái thành công, lỗi máy khách, lỗi máy chủ có xác suất \(0,90\), \(0,06\), \(0,04\), tổng số lỗi \(X_2+X_3\) có phân phối:

\[
X_2+X_3\sim\operatorname{Binomial}(100,0,10).
\]

Ta không cần phân biệt hai loại lỗi nếu câu hỏi chỉ quan tâm tổng số yêu cầu thất bại.

## 7. Phân phối biên của từng số đếm

Với:

\[
\mathbf X\sim\operatorname{Multinomial}(n;p_1,\ldots,p_r),
\]

mỗi số đếm riêng lẻ có phân phối nhị thức:

\[
\boxed{X_i\sim\operatorname{Binomial}(n,p_i).}
\]

Lý do: ở mỗi lần thử, chỉ cần hỏi kết quả có thuộc loại \(i\) hay không. Đây là một phép thử thành công/thất bại với xác suất thành công \(p_i\), lặp độc lập \(n\) lần.

Do đó:

\[
P(X_i=k)=\binom{n}{k}p_i^k(1-p_i)^{n-k}.
\]

Điều này cho phép tính xác suất của một loại riêng lẻ mà không cần xét chi tiết số lượng của tất cả loại còn lại.

Tuy nhiên, các biến đếm \(X_1,\ldots,X_r\) nói chung không độc lập, vì tổng của chúng luôn bằng \(n\). Nếu một loại xuất hiện nhiều hơn, số vị trí dành cho các loại khác sẽ ít đi.

## 8. Phân phối có điều kiện của các số đếm

Giả sử:

\[
\mathbf X\sim\operatorname{Multinomial}(n;p_1,\ldots,p_r)
\]

và biết \(X_1=k\). Khi đó còn \(n-k\) lần thử thuộc các loại \(2,\ldots,r\). Xác suất đã chuẩn hóa của mỗi loại còn lại là:

\[
\frac{p_i}{1-p_1},\qquad i=2,\ldots,r,
\]

với điều kiện \(p_1<1\).

Vì vậy:

\[
\boxed{
(X_2,\ldots,X_r)\mid X_1=k
\sim
\operatorname{Multinomial}
\left(n-k;
\frac{p_2}{1-p_1},\ldots,\frac{p_r}{1-p_1}\right).
}
\]

### Ví dụ

Một hệ thống có ba trạng thái A, B, C với xác suất \(0,5\), \(0,3\), \(0,2\). Trong 10 lần thử, biết A xuất hiện đúng 4 lần. Khi đó còn 6 lần thuộc B hoặc C.

Trong 6 lần còn lại, xác suất có điều kiện của B là:

\[
P(B\mid B\text{ hoặc }C)=\frac{0,3}{0,3+0,2}=0,6.
\]

Xác suất có điều kiện của C là \(0,4\). Vì vậy:

\[
(X_B,X_C)\mid X_A=4
\sim\operatorname{Multinomial}(6;0,6,0,4).
\]

## 9. Kỳ vọng của số lần xuất hiện

Với mỗi loại \(i\), số lần xuất hiện có kỳ vọng:

\[
\boxed{E[X_i]=np_i.}
\]

Có thể chứng minh bằng biến chỉ báo. Đặt \(I_{t,i}=1\) nếu lần thử \(t\) cho kết quả loại \(i\), và bằng 0 trong trường hợp còn lại. Khi đó:

\[
X_i=\sum_{t=1}^{n}I_{t,i}.
\]

Vì \(E[I_{t,i}]=p_i\), tính tuyến tính của kỳ vọng cho:

\[
E[X_i]=\sum_{t=1}^{n}E[I_{t,i}]=np_i.
\]

### Ví dụ

Một hệ thống nhận 200 yêu cầu. Xác suất một yêu cầu thành công là \(0,95\). Số yêu cầu thành công kỳ vọng:

\[
E[X_{\text{success}}]=200\cdot0,95=190.
\]

Đây là giá trị trung bình qua nhiều đợt gồm 200 yêu cầu, không phải lời khẳng định rằng mỗi đợt đều có đúng 190 yêu cầu thành công.

## 10. Phương sai và hiệp phương sai

Vì mỗi \(X_i\) có phân phối biên nhị thức:

\[
\boxed{\operatorname{Var}(X_i)=np_i(1-p_i).}
\]

Với hai loại khác nhau \(i\neq j\):

\[
\boxed{\operatorname{Cov}(X_i,X_j)=-np_ip_j.}
\]

Hiệp phương sai âm phản ánh ràng buộc tổng số lần thử cố định. Một lần thử đã thuộc loại \(i\) thì không thể đồng thời thuộc loại \(j\).

### Giải thích công thức hiệp phương sai

Với một lần thử \(t\), hai biến chỉ báo \(I_{t,i}\) và \(I_{t,j}\) không thể cùng bằng 1 khi \(i\neq j\). Vì thế:

\[
E[I_{t,i}I_{t,j}]=0
\]

và:

\[
\operatorname{Cov}(I_{t,i},I_{t,j})
=0-p_ip_j=-p_ip_j.
\]

Các lần thử độc lập nên hiệp phương sai giữa chỉ báo ở hai lần thử khác nhau bằng 0. Cộng đóng góp của \(n\) lần thử:

\[
\operatorname{Cov}(X_i,X_j)=-np_ip_j.
\]

### Ví dụ

Với \(n=100\), \(p_A=0,5\), \(p_B=0,3\):

\[
\operatorname{Var}(X_A)=100\cdot0,5\cdot0,5=25,
\]

\[
\operatorname{Cov}(X_A,X_B)
=-100\cdot0,5\cdot0,3=-15.
\]

Hai số đếm có xu hướng biến thiên ngược chiều do tổng số lần thử không đổi.

## 11. Hàm sinh xác suất

Hàm sinh xác suất (probability generating function, PGF) của vector số đếm đa thức là:

\[
\boxed{
G(z_1,\ldots,z_r)
=E\left[\prod_{i=1}^{r}z_i^{X_i}\right]
=\left(\sum_{i=1}^{r}p_i z_i\right)^n.
}
\]

Mỗi lần thử đóng góp một thừa số:

\[
p_1z_1+\cdots+p_rz_r.
\]

Vì \(n\) lần thử độc lập, hàm sinh của toàn bộ thí nghiệm là lũy thừa bậc \(n\) của biểu thức đó.

Hệ số của đơn thức \(z_1^{x_1}\cdots z_r^{x_r}\) trong khai triển chính là:

\[
\frac{n!}{x_1!\cdots x_r!}\prod_{i=1}^{r}p_i^{x_i}.
\]

Do đó PGF mã hóa toàn bộ phân phối đa thức. Nó cũng hữu ích để suy ra kỳ vọng và các moment bằng cách lấy đạo hàm rồi thay \(z_i=1\).

## 12. Ước lượng xác suất từ dữ liệu quan sát

Giả sử thực hiện \(n\) phép thử độc lập và quan sát được số lượng \(x_1,\ldots,x_r\). Với mô hình đa thức, hàm hợp lý theo các xác suất \(p_i\) tỷ lệ với:

\[
L(p_1,\ldots,p_r)
\propto\prod_{i=1}^{r}p_i^{x_i},
\qquad \sum_i p_i=1.
\]

Ước lượng hợp lý cực đại (maximum likelihood estimate, MLE) của xác suất loại \(i\) là tần suất tương đối:

\[
\boxed{\widehat p_i=\frac{x_i}{n}.}
\]

Ví dụ, quan sát 500 yêu cầu gồm 470 thành công, 20 lỗi máy khách và 10 lỗi máy chủ. Ước lượng:

\[
\widehat p_{\text{success}}=470/500=0,94,
\]

\[
\widehat p_{\text{client}}=20/500=0,04,
\qquad
\widehat p_{\text{server}}=10/500=0,02.
\]

Các ước lượng cộng lại bằng 1. Chúng mô tả tần suất quan sát và là ước lượng cho xác suất dài hạn theo mô hình; dữ liệu hữu hạn vẫn có sai số lấy mẫu.

## 13. Ứng dụng trong khoa học máy tính

### Phân loại trạng thái yêu cầu

Một dịch vụ có thể phân loại mỗi yêu cầu thành thành công, lỗi xác thực, lỗi giới hạn tốc độ hoặc lỗi máy chủ. Nếu các yêu cầu được mô hình hóa độc lập với xác suất trạng thái cố định, vector số lượng trong một khoảng thời gian có phân phối đa thức.

Ta có thể tính xác suất quan sát đúng số lỗi ở từng nhóm hoặc đánh giá liệu tần suất thực tế có khác đáng kể so với mô hình kỳ vọng.

### Kiểm thử nhiều nhãn

Một bộ phân loại gán mỗi mẫu vào đúng một trong \(r\) lớp. Nếu xác suất dự đoán từng lớp được xem là cố định qua các mẫu độc lập, số mẫu rơi vào mỗi lớp có thể được mô hình hóa bằng phân phối đa thức.

Điều này giúp kiểm tra tần suất lớp, đánh giá mất cân bằng và tạo dữ liệu mô phỏng.

### Phân tích lưu lượng mạng

Các gói tin có thể được chia thành nhiều loại giao thức hoặc trạng thái. Vector đếm số gói từng loại trong một lô cố định có thể dùng mô hình đa thức khi giả định độc lập và xác suất loại không đổi là hợp lý.

Nếu các gói đến theo cụm hoặc xác suất loại thay đổi theo thời gian, mô hình đa thức cơ bản có thể đánh giá thấp sự phụ thuộc hoặc biến động.

### Lấy mẫu và mô phỏng

Mô phỏng Monte Carlo có thể tạo \(n\) kết quả phân loại độc lập theo các xác suất \(p_i\), rồi đếm số lần từng loại xuất hiện. Phân phối đa thức mô tả chính xác vector số đếm trong mỗi lần mô phỏng.

## 14. Phân biệt hệ số đa thức và phân phối đa thức

Hai khái niệm có liên quan nhưng không giống nhau:

| Khái niệm | Biểu thức | Vai trò |
|---|---|---|
| Hệ số đa thức | \(\frac{n!}{x_1!\cdots x_r!}\) | Đếm số thứ tự tạo ra cùng bộ số lượng |
| Phân phối đa thức | \(\frac{n!}{x_1!\cdots x_r!}\prod_i p_i^{x_i}\) | Gán xác suất cho bộ số lượng |

Hệ số đa thức chỉ phụ thuộc vào số lượng \(n,x_1,\ldots,x_r\). Phân phối đa thức còn phụ thuộc vào xác suất \(p_1,\ldots,p_r\).

Nếu mọi \(p_i\) bằng nhau, các bộ số lượng khác nhau vẫn không nhất thiết có cùng xác suất, vì hệ số đa thức và lũy thừa xác suất thay đổi theo bộ đó.

## 15. Giả định và giới hạn của mô hình

Để dùng phân phối đa thức, cần kiểm tra:

1. Có số lần thử cố định \(n\).
2. Mỗi lần thử cho đúng một loại trong \(r\) loại loại trừ nhau và bao phủ mọi kết quả.
3. Xác suất của loại \(i\) là \(p_i\), không đổi giữa các lần thử.
4. Các lần thử độc lập.

### Khi xác suất thay đổi giữa các lần thử

Nếu lần thử thứ \(t\) có xác suất loại \(i\) là \(p_{t,i}\), thay đổi theo \(t\), vector số đếm nói chung không còn có phân phối đa thức chuẩn. Một mô hình liên quan là **phân phối đa thức Poisson** (Poisson multinomial distribution), dùng cho các phép thử phân loại độc lập nhưng có vector xác suất khác nhau.

### Khi các lần thử phụ thuộc

Nếu một kết quả làm thay đổi xác suất của lần thử tiếp theo, giả định độc lập bị vi phạm. Có thể cần mô hình Markov, mô hình chuỗi hoặc mô hình phụ thuộc khác.

### Khi số lần thử không cố định

Nếu số lần sự kiện xảy ra trong một khoảng thời gian là ngẫu nhiên thay vì cố định, mô hình Poisson hoặc các mô hình đếm khác có thể phù hợp hơn. Không nên chọn phân phối chỉ dựa trên việc dữ liệu có nhiều loại kết quả.

## 16. Quy trình giải bài toán phân phối đa thức

Khi gặp bài toán nhiều loại kết quả, hãy thực hiện:

1. Xác định số lần thử \(n\).
2. Liệt kê \(r\) loại kết quả loại trừ nhau và bao phủ mọi khả năng.
3. Xác định xác suất \(p_i\) của từng loại, kiểm tra \(\sum_i p_i=1\).
4. Kiểm tra các lần thử có độc lập và có cùng xác suất loại hay không.
5. Chuyển câu hỏi thành bộ số lượng \((x_1,\ldots,x_r)\).
6. Kiểm tra \(x_i\) là số nguyên không âm và tổng bằng \(n\).
7. Dùng hệ số đa thức nhân với tích xác suất theo số mũ tương ứng.
8. Nếu chỉ quan tâm một loại hoặc một nhóm loại, dùng phân phối biên nhị thức.
9. Nếu biết số lượng của một loại, chuẩn hóa xác suất các loại còn lại để tìm phân phối có điều kiện.
10. Kiểm tra kết quả nằm trong đoạn \([0,1]\) và tổng xác suất của các trường hợp loại trừ nhau phù hợp.

## 17. Những lỗi thường gặp

- **Quên tổng số lần thử:** các số đếm phải có tổng bằng \(n\).
- **Nhầm thứ tự với số lượng:** phân phối đa thức mô tả số lượng từng loại; hệ số đa thức đã đếm mọi thứ tự.
- **Bỏ hệ số đa thức:** chỉ nhân \(\prod_i p_i^{x_i}\) là xác suất của một chuỗi cụ thể, chưa phải xác suất của bộ số lượng.
- **Dùng xác suất không cộng thành 1:** các loại phải bao phủ mọi kết quả và \(\sum_i p_i=1\).
- **Coi các số đếm độc lập:** tổng của chúng cố định bằng \(n\), nên chúng phụ thuộc nhau.
- **Dùng phân phối nhị thức cho cả vector nhiều loại:** phân phối nhị thức chỉ mô tả một loại hoặc một nhóm được gộp với phần còn lại.
- **Giả định xác suất cố định khi dữ liệu thay đổi theo thời gian:** nếu \(p_i\) thay đổi giữa các lần thử, cần mô hình khác.
- **Bỏ qua phụ thuộc giữa các lần thử:** sự kiện có thể ảnh hưởng nhau, khiến công thức đa thức không còn đúng.
- **Nhầm hệ số đa thức với xác suất đa thức:** hệ số chỉ đếm cách sắp xếp; phân phối còn nhân với xác suất của các loại.

## 18. Bài tập tự kiểm tra

**Bài 1.** Một phép thử có ba loại kết quả A, B, C với xác suất \(0,2\), \(0,5\), \(0,3\). Thực hiện 5 lần độc lập. Tính xác suất bộ số lượng \((1,2,2)\).

**Bài 2.** Có 4 lần thử với xác suất ba loại là \(0,5\), \(0,3\), \(0,2\). Tính xác suất bộ số lượng \((2,1,1)\).

**Bài 3.** Nếu \(X_1\) là số lần loại thứ nhất xuất hiện trong \(n=8\) lần thử và \(p_1=0,25\), phân phối biên của \(X_1\) là gì? Viết xác suất \(P(X_1=2)\).

**Bài 4.** Với \(n=100\), \(p_1=0,4\), \(p_2=0,35\), \(p_3=0,25\), tính \(E[X_1]\), \(\operatorname{Var}(X_1)\) và \(\operatorname{Cov}(X_1,X_2)\).

**Bài 5.** Một thí nghiệm có bốn loại kết quả với xác suất \(0,1\), \(0,2\), \(0,3\), \(0,4\). Gộp hai loại đầu thành một nhóm. Xác suất của nhóm mới là bao nhiêu?

**Bài 6.** Với ba loại A, B, C có xác suất \(0,5\), \(0,3\), \(0,2\), biết trong 10 lần thử A xuất hiện 4 lần. Xác suất có điều kiện của B trong 6 lần còn lại là bao nhiêu?

**Bài 7.** Một bộ số lượng \((x_1,x_2,x_3)=(3,2,2)\) có thể thuộc phân phối đa thức với \(n=8\) không? Giải thích.

**Bài 8.** Nêu hai giả định cốt lõi của phân phối đa thức về các lần thử.

### Đáp án gợi ý

1. Hệ số là \(5!/(1!2!2!)=30\). Xác suất \(30(0,2)(0,5)^2(0,3)^2=0,135\).
2. Hệ số là \(4!/(2!1!1!)=12\). Xác suất \(12(0,5)^2(0,3)(0,2)=0,18\).
3. \(X_1\sim\operatorname{Binomial}(8,0,25)\); \(P(X_1=2)=\binom82(0,25)^2(0,75)^6\).
4. \(E[X_1]=100(0,4)=40\); \(\operatorname{Var}(X_1)=100(0,4)(0,6)=24\); \(\operatorname{Cov}(X_1,X_2)=-100(0,4)(0,35)=-14\).
5. Xác suất nhóm mới là \(0,1+0,2=0,3\).
6. \(P(B\mid B\text{ hoặc }C)=0,3/(0,3+0,2)=0,6\).
7. Không. Tổng \(3+2+2=7\), khác \(n=8\), nên bộ số lượng đó không phải kết quả có thể có.
8. Mỗi lần thử cho đúng một loại trong các loại loại trừ nhau và bao phủ mọi khả năng; các lần thử độc lập với cùng xác suất \(p_i\) cho từng loại.

## Kết luận

Phân phối đa thức mô tả vector số lần xuất hiện của nhiều loại kết quả trong \(n\) phép thử độc lập, có cùng xác suất loại qua từng lần thử. Xác suất của một bộ số lượng bằng hệ số đa thức nhân với tích các xác suất thành phần theo số lần xuất hiện. Mỗi số đếm riêng có phân phối nhị thức; các số đếm phụ thuộc nhau vì tổng của chúng bằng \(n\). Kỳ vọng, phương sai, hiệp phương sai và phân phối có điều kiện cung cấp thêm thông tin về biến động của từng loại. Trước khi áp dụng công thức, cần kiểm tra số lần thử cố định, tính loại trừ và đầy đủ của các nhóm, tính ổn định xác suất và giả định độc lập.
