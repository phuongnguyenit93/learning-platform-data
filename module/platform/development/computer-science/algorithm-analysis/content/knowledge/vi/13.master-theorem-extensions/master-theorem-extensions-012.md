# Điều kiện áp dụng, số mũ cân bằng và thành phần tích phân của Akra–Bazzi

Định lý Master cổ điển giải được nhiều truy hồi chia để trị có các bài toán con cùng kích thước, chẳng hạn \(T(n)=2T(n/2)+n\). Nhưng nhiều thuật toán chia dữ liệu thành các phần không bằng nhau: một nhánh xử lý một nửa, nhánh khác xử lý một phần ba; hoặc các kích thước bài toán con lệch đi một lượng nhỏ do cách chia nguyên. Với các truy hồi như vậy, **định lý Akra–Bazzi** cung cấp một công cụ tổng quát hơn.

Akra–Bazzi xác định một **số mũ cân bằng** \(p\) từ số lượng và tỉ lệ kích thước của các bài toán con, sau đó kết hợp \(p\) với một tích phân mô tả chi phí tại mỗi lời gọi. Điều kiện áp dụng của định lý rất quan trọng: không phải mọi truy hồi đệ quy đều có thể đưa thẳng vào công thức.

## 1. Dạng truy hồi Akra–Bazzi

Một dạng thường dùng của truy hồi Akra–Bazzi là:

\[
T(x)=\sum_{i=1}^{k}a_iT(b_ix+h_i(x))+g(x),
\qquad x\ge x_0.
\]

Trong đó:

- \(k\) là số nhánh đệ quy, cố định.
- \(a_i>0\) là hệ số của nhánh thứ \(i\), thường biểu diễn số lần xuất hiện hoặc trọng số của bài toán con.
- \(0<b_i<1\) là tỉ lệ kích thước của bài toán con thứ \(i\).
- \(h_i(x)\) là độ lệch của kích thước nhánh so với \(b_ix\).
- \(g(x)\) là chi phí không đệ quy tại lời gọi hiện tại, còn gọi là chi phí ngoài đệ quy (*toll function*).

Các giá trị nhỏ hơn \(x_0\) được xử lý bằng điều kiện cơ sở. Trong mô hình thông dụng, \(T(x)\) bị chặn trên và dưới bởi các hằng số dương trên miền cơ sở. Hàm \(g(x)\) được giả sử không âm, liên tục hoặc liên tục từng khúc và có mức tăng không vượt quá một hàm đa thức. Độ lệch thường phải thỏa:

\[
h_i(x)=O\left(\frac{x}{\log^2 x}\right).
\]

Điều kiện này cho phép kích thước bài toán con lệch khỏi \(b_ix\), nhưng độ lệch phải đủ nhỏ so với \(x\) khi \(x\) lớn. Các phiên bản phát biểu định lý có thể dùng giả thiết kỹ thuật tương đương hoặc chi tiết hơn; khi áp dụng, cần kiểm tra đúng phiên bản đang sử dụng.

Với các giả thiết trên, định lý cho kết quả:

\[
\boxed{
T(x)=\Theta\left(
x^p\left(1+\int_1^x\frac{g(u)}{u^{p+1}}\,du\right)
\right)
}
\]

Trong đó \(p\) là nghiệm thực duy nhất của phương trình:

\[
\boxed{\sum_{i=1}^{k}a_ib_i^p=1.}
\]

Phương trình xác định \(p\) được gọi là phương trình số mũ cân bằng. Tích phân trong công thức là thành phần mô tả ảnh hưởng tích lũy của chi phí \(g(x)\) qua các mức kích thước.

Nếu miền truy hồi bắt đầu tại một ngưỡng cố định \(x_0>1\), cận dưới của tích phân có thể chọn là một hằng số dương cố định trong miền thích hợp. Thay đổi cận dưới cố định chỉ làm thay đổi một lượng hằng số trong tích phân; số hạng \(1+I(x)\) hấp thụ thay đổi đó trong kết quả tiệm cận.

## 2. Điều kiện để tìm số mũ cân bằng

Xét hàm:

\[
F(p)=\sum_{i=1}^{k}a_ib_i^p.
\]

Vì \(a_i>0\) và \(0<b_i<1\), mỗi hàm \(b_i^p\) liên tục và giảm nghiêm ngặt theo \(p\). Do đó \(F(p)\) cũng liên tục và giảm nghiêm ngặt. Đồng thời:

\[
\lim_{p\to+\infty}F(p)=0,
\qquad
\lim_{p\to-\infty}F(p)=+\infty.
\]

Vì \(F\) giảm liên tục từ \(+\infty\) xuống 0, phương trình \(F(p)=1\) có đúng một nghiệm thực. Nếu \(\sum_i a_i>1\), nghiệm \(p\) dương; nếu \(\sum_i a_i=1\), nghiệm là \(p=0\); nếu \(\sum_i a_i<1\), nghiệm âm.

Trong các truy hồi phân tích thuật toán thường gặp, số lượng nhánh có trọng số đủ lớn để \(p\ge0\). Tuy nhiên, định nghĩa toán học của Akra–Bazzi không yêu cầu phải luôn có \(p>0\).

### Ý nghĩa của số mũ cân bằng

Ở nhánh thứ \(i\), kích thước giảm từ \(x\) xuống khoảng \(b_ix\), đồng thời có hệ số \(a_i\) trước chi phí của nhánh. Phương trình:

\[
\sum_i a_ib_i^p=1
\]

chọn số mũ \(p\) sao cho tổng trọng số của các kích thước con, sau khi chuẩn hóa theo lũy thừa \(p\), cân bằng với kích thước cha.

Có thể hiểu \(p\) là số mũ đặc trưng của phần chi phí phát sinh do cấu trúc phân nhánh. Khi chi phí ngoài đệ quy nhỏ hơn mức này, cấu trúc các nhánh quyết định bậc chính. Khi chi phí ngoài đệ quy lớn hơn, phần chi phí tại mỗi nút có thể chi phối kết quả.

## 3. Thành phần tích phân có vai trò gì?

Sau khi tìm được \(p\), ta tính:

\[
I(x)=\int_1^x\frac{g(u)}{u^{p+1}}\,du.
\]

Kết quả của định lý là:

\[
T(x)=\Theta\bigl(x^p(1+I(x))\bigr).
\]

Hệ số \(x^p\) phản ánh cấu trúc phân nhánh. Tích phân cộng dồn đóng góp của chi phí \(g(u)\) trên các thang kích thước từ hằng số đến \(x\). Số hạng \(1\) giữ lại phần đóng góp của cấu trúc đệ quy ngay cả khi tích phân bị chặn.

Không nên chỉ nhìn vào \(g(x)\) tại kích thước ban đầu rồi kết luận. Chi phí ngoài đệ quy xuất hiện ở nhiều mức có kích thước khác nhau; tích phân là cách tổng hợp ảnh hưởng của nó trên toàn bộ quá trình chia nhỏ.

## 4. Ba trường hợp khi chi phí ngoài đệ quy có dạng đa thức

Giả sử:

\[
g(x)=\Theta(x^q\log^r x)
\]

với \(q\) là hằng số và \(r\ge0\) là hằng số. Khi đó:

\[
I(x)=\Theta\left(
\int_1^x u^{q-p-1}\log^r u\,du
\right)
\]

Ba trường hợp chính phụ thuộc vào quan hệ giữa \(q\) và \(p\).

### Trường hợp 1: \(q>p\)

Khi \(q-p>0\), tích phân tăng theo bậc:

\[
I(x)=\Theta(x^{q-p}\log^r x).
\]

Nhân với \(x^p\):

\[
T(x)=\Theta(x^q\log^r x).
\]

Chi phí ngoài đệ quy tăng nhanh hơn thành phần cân bằng của các nhánh và chi phối kết quả.

### Trường hợp 2: \(q=p\)

Khi \(q=p\), phần lũy thừa triệt tiêu:

\[
I(x)=\Theta\left(
\int_1^x\frac{\log^r u}{u}\,du
\right).
\]

Với \(r\ge0\):

\[
I(x)=\Theta(\log^{r+1}x).
\]

Do đó:

\[
\boxed{T(x)=\Theta(x^p\log^{r+1}x).}
\]

Đây là trường hợp tạo thêm một thừa số logarit. Nếu \(g(x)=\Theta(x^p)\), kết quả là \(\Theta(x^p\log x)\).

### Trường hợp 3: \(q<p\)

Khi \(q-p<0\), tích phân hội tụ đến một hằng số hữu hạn khi \(x\) tăng:

\[
I(x)=\Theta(1).
\]

Vì vậy:

\[
\boxed{T(x)=\Theta(x^p).}
\]

Chi phí ngoài đệ quy nhỏ hơn phần đóng góp từ cấu trúc phân nhánh; số mũ cân bằng quyết định bậc chính.

### Bảng tổng hợp

| Quan hệ | Tích phân \(I(x)\) | Kết quả |
|---|---|---|
| \(q>p\) | \(\Theta(x^{q-p}\log^r x)\) | \(\Theta(x^q\log^r x)\) |
| \(q=p\) | \(\Theta(\log^{r+1}x)\) | \(\Theta(x^p\log^{r+1}x)\) |
| \(q<p\) | \(\Theta(1)\) | \(\Theta(x^p)\) |

Với các hàm \(g(x)\) không thuộc dạng đa thức nhân lũy thừa logarit, nên tính hoặc ước lượng tích phân trực tiếp thay vì ép vào ba trường hợp trên.

## 5. Ví dụ 1: các bài toán con có kích thước không bằng nhau

Xét:

\[
T(n)=T(n/2)+T(n/4)+n,
\qquad T(n)=\Theta(1)\text{ trên miền cơ sở.}
\]

Truy hồi có hai nhánh:

\[
a_1=a_2=1,\qquad b_1=\frac12,\qquad b_2=\frac14.
\]

Số mũ cân bằng \(p\) thỏa:

\[
\left(\frac12\right)^p+\left(\frac14\right)^p=1.
\]

Đặt \(y=2^{-p}\), ta có:

\[
y+y^2=1.
\]

Nghiệm dương là:

\[
y=\frac{\sqrt5-1}{2}=\frac1\varphi,
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Do đó:

\[
p=\log_2\varphi\approx0.694.
\]

Ở đây \(g(n)=n\), nên \(q=1>p\). Theo trường hợp 1:

\[
T(n)=\Theta(n).
\]

Kết quả cho thấy dù có hai nhánh đệ quy không bằng nhau, chi phí tuyến tính tại mỗi lời gọi đủ lớn để chi phối tổng thời gian.

## 6. Ví dụ 2: thành phần tích phân tạo thêm logarit

Xét truy hồi chia đôi quen thuộc:

\[
T(n)=2T(n/2)+n,
\qquad T(1)=\Theta(1).
\]

Ta có:

\[
2\left(\frac12\right)^p=1
\quad\Rightarrow\quad
p=1.
\]

Chi phí ngoài đệ quy là \(g(n)=n\), cũng có \(q=1\). Vì \(q=p\), áp dụng trường hợp 2:

\[
\begin{aligned}
I(n)
&=\int_1^n\frac{u}{u^{1+1}}\,du\\
&=\int_1^n\frac1u\,du\\
&=\log n.
\end{aligned}
\]

Do đó:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Đây là kết quả quen thuộc của định lý Master ở trường hợp cân bằng. Akra–Bazzi cho cùng kết quả, đồng thời cung cấp cách xử lý các tỉ lệ chia khác nhau.

## 7. Ví dụ 3: cấu trúc nhánh chi phối

Xét:

\[
T(n)=T(n/2)+T(n/4)+1.
\]

Phương trình số mũ cân bằng vẫn là:

\[
\left(\frac12\right)^p+\left(\frac14\right)^p=1,
\]

nên \(p=\log_2\varphi\approx0.694\). Lần này \(g(n)=1\), tức \(q=0<p\). Tích phân:

\[
I(n)=\int_1^n\frac1{u^{p+1}}\,du
=\Theta(1).
\]

Vì thế:

\[
\boxed{T(n)=\Theta(n^{\log_2\varphi}).}
\]

Chi phí hằng số ở mỗi lời gọi không đủ lớn để vượt qua phần công việc tích lũy do cấu trúc hai nhánh tạo ra.

## 8. Quan hệ với định lý Master cổ điển

Định lý Master cổ điển xét truy hồi có dạng:

\[
T(n)=aT(n/b)+g(n).
\]

Trong trường hợp này, Akra–Bazzi có một nhóm nhánh với \(a_1=a\) và \(b_1=1/b\). Phương trình số mũ cân bằng trở thành:

\[
a(1/b)^p=1
\quad\Rightarrow\quad
p=\log_b a.
\]

Do đó, công thức Akra–Bazzi là:

\[
T(n)=\Theta\left(
n^{\log_b a}
\left[1+\int_1^n\frac{g(u)}{u^{\log_b a+1}}\,du\right]
\right).
\]

Khi \(g(n)=\Theta(n^q)\), ba trường hợp \(q<p\), \(q=p\), \(q>p\) lần lượt tương ứng với:

- \(T(n)=\Theta(n^p)\).
- \(T(n)=\Theta(n^p\log n)\).
- \(T(n)=\Theta(n^q)\).

Đây chính là ba trường hợp quen thuộc của định lý Master trong dạng cơ bản, với các điều kiện chính quy phù hợp. Điểm mở rộng của Akra–Bazzi là cho phép nhiều nhánh có tỉ lệ kích thước khác nhau và độ lệch nhỏ trong kích thước bài toán con.

## 9. Độ lệch \(h_i(x)\) và lý do cần giới hạn

Trong thuật toán thực tế, kích thước bài toán con có thể là:

\[
\lfloor x/2\rfloor,\qquad
\lceil x/3\rceil,\qquad
\lfloor 2x/5\rfloor+7.
\]

Các biểu thức này không luôn bằng chính xác \(b_ix\). Ta có thể viết chúng thành:

\[
b_ix+h_i(x).
\]

Định lý Akra–Bazzi cho phép một độ lệch \(h_i(x)\) đủ nhỏ, thường được giới hạn bởi:

\[
|h_i(x)|=O\left(\frac{x}{\log^2 x}\right).
\]

Điều kiện này kiểm soát mức sai khác tích lũy qua nhiều tầng đệ quy. Nếu độ lệch có bậc lớn hơn đáng kể, công thức chuẩn có thể không còn áp dụng trực tiếp; cần phân tích lại truy hồi hoặc dùng một biến thể có giả thiết phù hợp.

Ví dụ, với \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+n\), hai kích thước con lệch khỏi \(n/2\) nhiều nhất một hằng số. Độ lệch hằng số thỏa điều kiện trên khi \(n\) đủ lớn. Khi đó có thể áp dụng Akra–Bazzi với hai nhánh có \(a_i=1\), \(b_i=1/2\), và \(p=1\), suy ra \(T(n)=\Theta(n\log n)\).

## 10. Khi nào không nên áp dụng trực tiếp?

Trước khi dùng công thức Akra–Bazzi, cần kiểm tra:

1. Số nhánh \(k\) có cố định không?
2. Các hệ số \(a_i\) có dương và các tỉ lệ \(b_i\) có nằm nghiêm ngặt giữa 0 và 1 không?
3. Độ lệch \(h_i(x)\) có thỏa điều kiện tăng trưởng yêu cầu không?
4. Chi phí ngoài đệ quy \(g(x)\) có không âm, đủ chính quy và có thể tích phân theo phiên bản định lý đang dùng không?
5. Truy hồi có được xác định trên miền đủ lớn, với điều kiện cơ sở bị chặn phù hợp không?
6. Các lời gọi con có thật sự tuân theo dạng \(b_ix+h_i(x)\), hay kích thước phụ thuộc vào trạng thái khác?

Nếu một nhánh có kích thước không giảm, chẳng hạn \(T(n)\) xuất hiện trực tiếp ở vế phải với hệ số dương, giả thiết \(b_i<1\) bị vi phạm. Nếu số nhánh tăng theo \(n\), mô hình \(k\) cố định cũng không còn phù hợp. Với truy hồi phụ thuộc nhiều tham số, cần kiểm tra xem có thể quy về một biến kích thước hay cần một công cụ khác.

Định lý cũng không tự động giải quyết chi phí số học trên số nguyên lớn. Nếu \(g(x)\) đếm số phép toán nhưng mỗi phép toán có chi phí phụ thuộc độ dài bit, cần đưa chi phí thực tế đó vào hàm ngoài đệ quy hoặc mô hình hóa riêng.

## 11. Quy trình áp dụng Akra–Bazzi

Khi gặp một truy hồi chia để trị không cân bằng, có thể thực hiện theo các bước:

1. Viết truy hồi dưới dạng \(T(x)=\sum_i a_iT(b_ix+h_i(x))+g(x)\).
2. Xác định miền cơ sở và kiểm tra các điều kiện chính quy của \(a_i\), \(b_i\), \(h_i\), \(g\).
3. Lập phương trình \(\sum_i a_ib_i^p=1\).
4. Tìm nghiệm duy nhất \(p\), bằng biến đổi đại số nếu có thể hoặc bằng phương pháp số khi cần.
5. Lập tích phân \(\int_1^x g(u)/u^{p+1}\,du\).
6. Tính hoặc ước lượng bậc của tích phân; kiểm tra xem nó hội tụ, tăng logarit hay tăng theo lũy thừa.
7. Nhân kết quả với \(x^p\), giữ số hạng 1 trong công thức, rồi rút gọn về \(\Theta\).
8. Nêu rõ giả thiết đã dùng và lý do truy hồi thuộc phạm vi áp dụng của định lý.

Nếu phương trình xác định \(p\) không có nghiệm dạng đóng, có thể dùng phương pháp chia đôi hoặc Newton để ước lượng nghiệm. Vì \(F(p)=\sum_i a_ib_i^p\) liên tục và giảm nghiêm ngặt, chia đôi trên một khoảng có hai đầu cho dấu trái ngược sẽ hội tụ đến nghiệm duy nhất. Trong chứng minh tiệm cận, giá trị gần đúng thường đủ để nhận diện quan hệ \(q<p\), \(q=p\) hay \(q>p\), nhưng cần tránh làm tròn khiến phân loại sai khi hai giá trị rất gần nhau.

## 12. Những lỗi thường gặp

- **Dùng định lý khi các nhánh không giảm theo tỉ lệ cố định:** cần xác định đúng \(b_i\) và độ lệch \(h_i(x)\).
- **Quên hệ số \(a_i\) trong phương trình cân bằng:** nghiệm \(p\) phụ thuộc cả số nhánh/trọng số lẫn tỉ lệ kích thước.
- **Nhầm \(p\) với số mũ của \(g(x)\):** \(p\) được tìm từ phương trình cân bằng; \(q\) mô tả mức tăng của chi phí ngoài đệ quy.
- **Bỏ thành phần tích phân:** chỉ dùng \(x^p\) sẽ sai khi \(g(x)\) bằng hoặc lớn hơn mức cân bằng.
- **Xử lý sai trường hợp \(q=p\):** đây là trường hợp tích phân tạo thêm logarit.
- **Bỏ số hạng 1 trong công thức:** khi tích phân bị chặn, \(x^p\) vẫn là thành phần quyết định.
- **Bỏ qua điều kiện độ lệch:** floor, ceiling và hằng số cộng có thể xử lý được nếu độ lệch thỏa giả thiết, nhưng không phải mọi sai khác đều được phép.
- **Không nói rõ miền cơ sở và tính chính quy của \(g\):** công thức cần các giả thiết này để có kết luận tiệm cận.

Akra–Bazzi mở rộng khả năng giải truy hồi cho các thuật toán chia để trị có kích thước bài toán con không bằng nhau. Phương trình số mũ cân bằng xác định ảnh hưởng của cấu trúc nhánh; tích phân xác định cách chi phí ngoài đệ quy tích lũy qua các mức. Khi kiểm tra đúng điều kiện và tính đủ cả hai thành phần, ta có thể suy ra cận tiệm cận chặt cho nhiều truy hồi mà định lý Master cơ bản không mô tả trực tiếp.
