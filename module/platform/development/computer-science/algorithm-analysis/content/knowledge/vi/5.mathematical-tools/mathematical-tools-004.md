# Tổng cấp số cộng và tổng cấp số nhân

Khi phân tích một thuật toán, ta thường phải cộng chi phí của nhiều lần lặp hoặc nhiều lời gọi đệ quy. Nếu số lần thực hiện tăng đều, tổng chi phí thường tạo thành **cấp số cộng**. Nếu số lần thực hiện tăng hoặc giảm theo một tỷ lệ cố định, tổng chi phí thường tạo thành **cấp số nhân**. Nhận ra hai dạng tổng này giúp ta chuyển một đoạn mã hoặc một cây đệ quy thành hàm chi phí và xác định tốc độ tăng tiệm cận.

Bài học thuộc chương **Công cụ toán** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong phạm vi này, tổng cấp số cộng và cấp số nhân là công cụ cơ bản để đếm số thao tác, tính chi phí theo từng mức và giải thích vì sao một thuật toán có thời gian tuyến tính, logarit, \(n\log n\) hoặc hàm mũ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện một dãy số hạng tạo thành cấp số cộng hoặc cấp số nhân.
- Viết công thức tổng hữu hạn và xác định đúng số hạng đầu, công sai, công bội và số lượng số hạng.
- Dùng tổng cấp số cộng để phân tích vòng lặp có giới hạn tăng tuyến tính.
- Dùng tổng cấp số nhân để phân tích vòng lặp nhân, chia miền tìm kiếm và cây đệ quy.
- Chuyển các công thức tổng thành cận \(O\), \(\Omega\) hoặc \(\Theta\).
- Tránh các lỗi thường gặp về chỉ số, số lần lặp và điều kiện dừng.

## 1. Ký hiệu tổng

Ký hiệu tổng giúp viết gọn phép cộng nhiều số hạng. Ví dụ:

\[
\sum_{i=1}^{n} i = 1+2+\cdots+n
\]

Trong biểu thức:

- \(\sum\) là ký hiệu lấy tổng.
- \(i\) là chỉ số chạy qua các giá trị nguyên.
- \(1\) là cận dưới của chỉ số.
- \(n\) là cận trên.
- \(i\) là số hạng được cộng ở mỗi bước.

Tổng có \(n\) số hạng nếu chỉ số chạy từ 1 đến \(n\), bao gồm cả hai đầu mút. Nếu chỉ số chạy từ 0 đến \(n-1\), tổng cũng có \(n\) số hạng. Cần đếm số hạng trước khi áp dụng công thức, vì sai lệch một đơn vị có thể làm sai kết quả chính xác dù đôi khi không đổi lớp tiệm cận.

Một số quy tắc hữu ích:

### Tách tổng

\[
\sum_{i=1}^{n}(a_i+b_i)
=\sum_{i=1}^{n}a_i+\sum_{i=1}^{n}b_i
\]

### Đưa hằng số ra ngoài

\[
\sum_{i=1}^{n}c\,a_i
=c\sum_{i=1}^{n}a_i
\]

### Tổng của một hằng số

\[
\sum_{i=1}^{n}c=cn
\]

Quy tắc cuối rất thường gặp trong phân tích thuật toán: nếu mỗi lần lặp thực hiện \(c\) thao tác và vòng lặp chạy \(n\) lần, tổng số thao tác là \(cn=\Theta(n)\).

## 2. Cấp số cộng

Một dãy \(a_1,a_2,\ldots,a_n\) là cấp số cộng nếu hiệu giữa hai số hạng liên tiếp luôn bằng một hằng số \(d\), gọi là **công sai**:

\[
a_{i+1}-a_i=d
\]

Dạng tổng quát của số hạng thứ \(i\) là:

\[
a_i=a_1+(i-1)d
\]

Ví dụ, dãy \(3,7,11,15,19\) có số hạng đầu \(a_1=3\), công sai \(d=4\). Số hạng thứ năm là:

\[
a_5=3+(5-1)\cdot4=19
\]

### Công thức tổng cấp số cộng

Tổng \(n\) số hạng đầu:

\[
S_n=a_1+a_2+\cdots+a_n
\]

Ghép số hạng đầu với số hạng cuối, số hạng thứ hai với số hạng áp chót, ta thấy mỗi cặp có tổng \(a_1+a_n\). Có thể viết:

\[
2S_n=n(a_1+a_n)
\]

Do đó:

\[
\boxed{S_n=\frac{n(a_1+a_n)}{2}}
\]

Vì \(a_n=a_1+(n-1)d\), một dạng tương đương là:

\[
\boxed{S_n=\frac{n}{2}\left(2a_1+(n-1)d\right)}
\]

Hai công thức áp dụng cho cả công sai dương, bằng không và âm. Điều quan trọng là dãy có số hạng cách đều theo một công sai cố định.

### Các tổng quen thuộc

Cho \(n\) là số nguyên không âm:

\[
1+2+\cdots+n
=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\]

Nếu chỉ số bắt đầu từ 0:

\[
\sum_{i=0}^{n-1}i
=0+1+\cdots+(n-1)
=\frac{n(n-1)}{2}
\]

Tổng các số lẻ đầu tiên:

\[
1+3+5+\cdots+(2n-1)
=\sum_{i=1}^{n}(2i-1)
=n^2
\]

Tổng các số chẵn đầu tiên:

\[
2+4+\cdots+2n
=\sum_{i=1}^{n}2i
=n(n+1)
\]

Các công thức này thường xuất hiện khi số lần lặp ở vòng trong tăng hoặc giảm đều theo chỉ số vòng ngoài.

## 3. Dùng cấp số cộng để phân tích vòng lặp

### Vòng lặp lồng nhau có giới hạn tăng dần

~~~text
for i = 1 to n:
    for j = 1 to i:
        do_constant_work()
~~~

Với \(i=1\), vòng trong chạy một lần. Với \(i=2\), vòng trong chạy hai lần. Tiếp tục như vậy, tổng số lần gọi thao tác là:

\[
T(n)=1+2+\cdots+n
=\frac{n(n+1)}{2}
\]

Khai triển:

\[
T(n)=\frac{n^2+n}{2}
\]

Thành phần bậc cao nhất là \(n^2\), vì vậy:

\[
T(n)\in\Theta(n^2)
\]

Đây là ví dụ quan trọng cho thấy hai vòng lặp lồng nhau không nhất thiết chạy đúng \(n^2\) lần. Cần cộng số lần thực hiện của vòng trong theo từng giá trị của vòng ngoài.

### Vòng lặp lồng nhau có giới hạn tuyến tính khác

~~~text
for i = 1 to n:
    for j = 1 to 2 * i:
        do_constant_work()
~~~

Ở vòng ngoài thứ \(i\), vòng trong chạy \(2i\) lần. Tổng số lần thực hiện:

\[
T(n)=\sum_{i=1}^{n}2i
=2\cdot\frac{n(n+1)}{2}
=n(n+1)
\]

Do đó \(T(n)=\Theta(n^2)\).

Nếu vòng trong chạy từ \(i\) đến \(n\), số lần chạy ở vòng ngoài thứ \(i\) là \(n-i+1\):

\[
T(n)=\sum_{i=1}^{n}(n-i+1)
=n+(n-1)+\cdots+1
=\frac{n(n+1)}{2}
\]

Kết quả vẫn là \(\Theta(n^2)\).

### Tổng quát hóa

Nếu lần lặp thứ \(i\) thực hiện \(a+di\) thao tác, tổng chi phí có dạng:

\[
T(n)=\sum_{i=1}^{n}(a+di)
=an+d\frac{n(n+1)}{2}
\]

Nếu \(d>0\) là hằng số, thành phần bậc hai chi phối và tổng là \(\Theta(n^2)\). Nếu \(d=0\), tổng chỉ còn \(\Theta(n)\), giả sử \(a\) là hằng số dương.

## 4. Cấp số nhân

Một dãy \(a_1,a_2,\ldots,a_n\) là cấp số nhân nếu tỷ số giữa hai số hạng liên tiếp luôn bằng một hằng số \(r\), gọi là **công bội**:

\[
\frac{a_{i+1}}{a_i}=r
\]

Khi \(a_1\) khác 0, số hạng thứ \(i\) là:

\[
a_i=a_1r^{i-1}
\]

Ví dụ, dãy \(2,6,18,54\) có số hạng đầu \(a_1=2\) và công bội \(r=3\).

### Công thức tổng cấp số nhân hữu hạn

Đặt:

\[
S_n=a_1+a_1r+a_1r^2+\cdots+a_1r^{n-1}
\]

Nhân hai vế với \(r\):

\[
rS_n=a_1r+a_1r^2+\cdots+a_1r^n
\]

Lấy \(S_n-rS_n\), các số hạng ở giữa triệt tiêu:

\[
(1-r)S_n=a_1(1-r^n)
\]

Với \(r\ne1\):

\[
\boxed{S_n=a_1\frac{1-r^n}{1-r}}
\]

Một dạng tương đương thường dùng khi \(r>1\):

\[
S_n=a_1\frac{r^n-1}{r-1}
\]

Nếu \(r=1\), mọi số hạng đều bằng \(a_1\), nên:

\[
\boxed{S_n=na_1}
\]

### Ví dụ

Tổng năm số hạng đầu của dãy \(2,6,18,54,162\):

\[
S_5=2\frac{1-3^5}{1-3}
=2\frac{-242}{-2}
=242
\]

Kiểm tra trực tiếp: \(2+6+18+54+162=242\).

## 5. Tốc độ tăng của tổng cấp số nhân

Trong phân tích thuật toán, không chỉ cần tính tổng chính xác mà còn phải biết tổng tăng theo bậc nào. Giả sử \(a_1>0\) và công bội \(r>0\) là hằng số.

### Trường hợp \(r>1\)

Các số hạng tăng theo cấp số nhân. Tổng bị chi phối bởi số hạng cuối:

\[
S_n=a_1\frac{r^n-1}{r-1}
\]

Vì \(a_1\) và \(r\) là hằng số, ta có:

\[
S_n\in\Theta(r^n)
\]

Ví dụ:

\[
1+2+4+\cdots+2^k=2^{k+1}-1
\]

Tổng này thuộc \(\Theta(2^k)\). Số hạng cuối lớn hơn tổng các số hạng trước nó không quá một hệ số hằng số.

### Trường hợp \(r=1\)

Mọi số hạng bằng nhau:

\[
S_n=na_1\in\Theta(n)
\]

### Trường hợp \(0<r<1\)

Các số hạng giảm dần. Với mọi \(n\):

\[
S_n=a_1\frac{1-r^n}{1-r}
<\frac{a_1}{1-r}
\]

Tổng bị chặn trên bởi một hằng số không phụ thuộc vào \(n\). Vì thế, nếu \(a_1\) và \(r\) cố định, tổng là \(O(1)\). Nếu tổng có ít nhất số hạng đầu dương, nó cũng có cận dưới hằng số dương, nên là \(\Theta(1)\).

Khi phân tích một thuật toán, các trường hợp này giúp phân biệt tổng tăng nhanh, tăng tuyến tính hay bị chặn.

## 6. Dùng cấp số nhân để phân tích vòng lặp

### Vòng lặp nhân biến đếm

~~~text
i = 1
while i < n:
    do_constant_work()
    i = 2 * i
~~~

Sau mỗi lần lặp, \(i\) được nhân đôi. Sau \(k\) lần, \(i=2^k\). Vòng lặp dừng khi:

\[
2^k\geq n
\]

Lấy logarit cơ số 2:

\[
k\geq\log_2 n
\]

Số lần lặp là \(\lceil\log_2 n\rceil\) với cách khởi tạo và điều kiện trên khi \(n>1\). Do đó thời gian là:

\[
T(n)\in\Theta(\log n)
\]

Điểm cần chú ý: số lần lặp của vòng này là logarit vì giá trị biến tăng theo cấp số nhân. Không phải vì thân vòng lặp chỉ có một dòng lệnh.

### Vòng lặp giảm một nửa

~~~text
i = n
while i > 1:
    do_constant_work()
    i = floor(i / 2)
~~~

Sau \(k\) lần, giá trị \(i\) xấp xỉ \(n/2^k\). Vòng lặp dừng khi giá trị còn không lớn hơn 1, nên số lần lặp là \(\Theta(\log n)\).

### Vòng lặp có số lần thực hiện tăng theo lũy thừa

~~~text
for i = 1; i <= n; i = i * 2:
    for j = 1; j <= i; j = j + 1:
        do_constant_work()
~~~

Các giá trị của \(i\) là \(1,2,4,\ldots,2^k\), trong đó \(2^k\leq n<2^{k+1}\). Tổng số lần thực hiện thân vòng trong là:

\[
T(n)=1+2+4+\cdots+2^k
=2^{k+1}-1
\]

Vì \(2^k\leq n<2^{k+1}\), tổng này bị chặn trên bởi một hằng số nhân với \(n\), đồng thời có số hạng cuối lớn hơn \(n/2\). Do đó:

\[
T(n)\in\Theta(n)
\]

Đây là ví dụ cho thấy một vòng ngoài chỉ chạy \(\Theta(\log n)\) lần nhưng tổng số thao tác của vòng trong có thể là \(\Theta(n)\).

## 7. Tổng trong cây đệ quy

Tổng cấp số cộng và cấp số nhân cũng xuất hiện khi cộng chi phí ở các mức của cây đệ quy.

### Cây có số nút tăng gấp đôi mỗi mức

Giả sử mỗi nút tạo ra hai nút con và chi phí xử lý tại mỗi nút là hằng số. Ở độ sâu:

- Mức 0 có \(1\) nút.
- Mức 1 có \(2\) nút.
- Mức 2 có \(4\) nút.
- Mức \(i\) có \(2^i\) nút.

Nếu cây có \(h+1\) mức, tổng số nút là:

\[
1+2+4+\cdots+2^h
=2^{h+1}-1
\]

Do đó tổng chi phí theo số nút là \(\Theta(2^h)\). Nếu mỗi nút tốn \(c\) thao tác, tổng chi phí là \(c(2^{h+1}-1)\), vẫn thuộc \(\Theta(2^h)\).

### Merge sort: tổng chi phí tuyến tính trên mỗi mức

Merge sort chia mảng thành hai nửa, giải đệ quy hai nửa và trộn kết quả. Ở mỗi mức của cây đệ quy, tổng kích thước các đoạn cần trộn là \(n\), nên chi phí của một mức là \(\Theta(n)\).

Mỗi lần chia đôi kích thước, số mức trước khi đạt đoạn có một phần tử là \(\Theta(\log n)\). Vì vậy tổng chi phí là:

\[
T(n)=
\underbrace{\Theta(n)+\Theta(n)+\cdots+\Theta(n)}_
{\Theta(\log n)\text{ mức}}
=\Theta(n\log n)
\]

Ở đây ta đang cộng một cấp số cộng có các số hạng bằng nhau, tức tổng của \(\Theta(\log n)\) giá trị \(\Theta(n)\). Cách nhìn theo cây đệ quy giúp giải thích trực tiếp kết quả của hệ thức \(T(n)=2T(n/2)+\Theta(n)\).

### Khi chi phí mỗi mức giảm theo một nửa

Giả sử \(n=2^k\), một số thuật toán có chi phí ở các mức lần lượt là:

\[
n+\frac{n}{2}+\frac{n}{4}+\cdots+1
\]

Đây là tổng cấp số nhân với công bội \(1/2\), nên:

\[
S=n\frac{1-(1/2)^{k+1}}{1-1/2}<2n
\]

Tổng bị chặn bởi \(2n\), và có số hạng đầu bằng \(n\), nên \(S\in\Theta(n)\). Nếu \(n\) không phải lũy thừa của 2, số mức và số hạng cuối thay đổi theo cách làm tròn, nhưng tổng vẫn bị chặn trên bởi \(2n\) và có cận dưới \(n\), nên vẫn là \(\Theta(n)\). Nhiều thuật toán có chi phí giảm theo kích thước ở mỗi mức có tổng toàn bộ vẫn tuyến tính.

## 8. Cận trên và cận dưới khi dùng công thức tổng

Trong phân tích tiệm cận, đôi khi không cần công thức chính xác. Ta có thể chặn tổng bằng những biểu thức đơn giản hơn.

### Chặn tổng tăng tuyến tính

Với \(1\leq i\leq n\):

\[
1+2+\cdots+n=\frac{n(n+1)}{2}
\]

Vì:

\[
\frac{n^2}{2}\leq\frac{n(n+1)}{2}\leq n^2
\quad\text{với } n\geq1
\]

nên tổng là \(\Theta(n^2)\).

### Chặn tổng nhân đôi

Với \(k\geq0\):

\[
2^k\leq1+2+\cdots+2^k<2^{k+1}
\]

Do đó tổng là \(\Theta(2^k)\). Ta không cần cộng riêng từng số hạng.

### Chặn tổng giảm theo tỷ lệ

Với \(0<r<1\):

\[
a+ar+ar^2+\cdots+ar^k
<\frac{a}{1-r}
\]

Nếu \(a\) và \(r\) là hằng số, tổng không vượt quá một hằng số. Đây là cách chứng minh một chuỗi chi phí giảm theo cấp số nhân có tổng hữu hạn bị chặn.

## 9. Cách chọn công thức đúng

Khi gặp một tổng, hãy làm theo các bước:

1. Viết các số hạng đầu tiên để nhìn ra quy luật.
2. Xác định số hạng đầu và số lượng số hạng.
3. Tính hiệu hai số hạng liên tiếp. Nếu hiệu không đổi, đó là cấp số cộng.
4. Nếu số hạng trước khác 0, tính tỷ số giữa hai số hạng liên tiếp. Nếu tỷ số không đổi, đó là cấp số nhân.
5. Xác định công sai \(d\) hoặc công bội \(r\).
6. Áp dụng công thức tổng hữu hạn với đúng cận chỉ số.
7. Nếu cần Big-O hoặc Theta, xác định thành phần chi phối khi \(n\) lớn.
8. Kiểm tra bằng cách thay một kích thước nhỏ để xem công thức có khớp với phép cộng trực tiếp không.

Không phải tổng nào cũng là cấp số cộng hoặc cấp số nhân. Nếu hiệu và tỷ số đều thay đổi, có thể cần một công thức tổng khác, một phép chặn hoặc so sánh với tổng đã biết. Không nên ép một tổng vào công thức chỉ vì vài số hạng đầu trông giống nhau.

## 10. Những lỗi thường gặp

- **Nhầm số lượng số hạng:** tổng từ 0 đến \(n\) có \(n+1\) số hạng, còn từ 0 đến \(n-1\) có \(n\) số hạng.
- **Nhầm công sai với công bội:** cấp số cộng có hiệu không đổi; cấp số nhân có tỷ số không đổi.
- **Dùng công thức cấp số nhân khi \(r=1\):** công thức có mẫu \(1-r\), nên trường hợp \(r=1\) phải xử lý riêng.
- **Bỏ số hạng đầu:** công thức tổng phụ thuộc \(a_1\); không phải mọi cấp số nhân đều bắt đầu bằng 1.
- **Quên điều kiện của biến:** khi chuyển \(2^k\leq n<2^{k+1}\) sang tổng theo \(n\), cần dùng cả hai bất đẳng thức để lập cận.
- **Đếm số mức sai:** cây có mức 0 đến mức \(h\) là \(h+1\) mức.
- **Cộng chi phí mỗi mức không đúng:** merge sort có \(\Theta(n)\) việc ở mỗi mức và \(\Theta(\log n)\) mức; không phải chỉ có \(\Theta(\log n)\) thao tác.
- **Cho rằng vòng ngoài logarit thì toàn bộ thuật toán logarit:** phải cộng số lần thực hiện của vòng trong ở từng vòng ngoài.
- **Bỏ qua chi phí ngoài tổng:** sắp xếp, cấp phát hoặc xử lý đầu vào có thể thêm một thành phần vào hàm tổng.
- **Dùng công thức chính xác nhưng kết luận sai lớp:** sau khi có tổng, vẫn phải rút gọn và xác định bậc tăng trưởng chi phối.

## 11. Ví dụ tổng hợp: phân tích hai đoạn mã

Xét hai đoạn mã sau.

**Đoạn A:**

~~~text
for i = 1 to n:
    for j = 1 to i:
        work()
~~~

Số lần gọi thao tác:

\[
T_A(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\in\Theta(n^2)
\]

**Đoạn B:**

~~~text
i = 1
while i <= n:
    work()
    i = 2 * i
~~~

Giá trị \(i\) lần lượt là \(1,2,4,\ldots,2^k\), với \(2^k\leq n<2^{k+1}\). Số lần gọi thao tác là \(k+1=\lfloor\log_2 n\rfloor+1\), nên:

\[
T_B(n)\in\Theta(\log n)
\]

Đoạn A dùng tổng cấp số cộng vì số lần lặp bên trong tăng thêm một đơn vị. Đoạn B dùng lập luận logarit vì biến điều khiển được nhân đôi. Cả hai ví dụ đều cho thấy việc viết tổng hoặc xác định số mũ của biến điều khiển là bước quan trọng trước khi kết luận độ phức tạp.

## Kết luận

Tổng cấp số cộng mô tả tổng của các số hạng tăng hoặc giảm đều; công thức cơ bản là \(S_n=n(a_1+a_n)/2\). Tổng cấp số nhân mô tả các số hạng thay đổi theo một tỷ lệ cố định; với \(r\ne1\), công thức là \(S_n=a_1(1-r^n)/(1-r)\), còn \(r=1\) cho tổng \(na_1\).

Trong phân tích thuật toán, cấp số cộng thường xuất hiện ở vòng lặp có giới hạn tuyến tính và tạo ra tổng bậc hai. Cấp số nhân xuất hiện ở vòng lặp nhân hoặc chia biến điều khiển, cây đệ quy và chi phí giảm theo từng mức. Khi xác định đúng số hạng, chỉ số và công sai hoặc công bội, ta có thể tính tổng, lập cận và chuyển kết quả thành ký pháp tiệm cận một cách có hệ thống.
