# Chỉ số tăng theo cộng, nhân hoặc lũy thừa

Số vòng lặp của một thuật toán phụ thuộc trực tiếp vào cách chỉ số thay đổi sau mỗi lượt. Nếu chỉ số tăng thêm một lượng cố định, số lượt thường tăng tuyến tính theo giới hạn. Nếu chỉ số được nhân với một hệ số cố định lớn hơn \(1\), số lượt thường chỉ tăng theo logarit. Nếu mỗi lượt nâng chỉ số lên một lũy thừa, số lượt có thể giảm xuống mức \(\log\log n\) hoặc thậm chí chậm hơn.

Để phân tích đúng, ta cần phân biệt **số lần lặp** với **tổng công việc trong thân vòng lặp**. Một vòng lặp chỉ chạy \(\Theta(\log n)\) lượt vẫn có thể thực hiện \(\Theta(n)\) thao tác nếu mỗi lượt xử lý một lượng dữ liệu tăng theo cấp số nhân.

Bài học thuộc môn **Computer Science Algorithm Analysis**, tập trung phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ mô hình hóa các dãy chỉ số theo phép cộng, phép nhân và phép nâng lũy thừa; suy ra số vòng lặp bằng công thức hoặc truy hồi; kết hợp chi phí thân vòng lặp; và nhận diện các điều kiện để vòng lặp thật sự kết thúc.

Sau bài học, bạn có thể:

- Lập dãy giá trị của chỉ số từ câu lệnh cập nhật.
- Tính số lượt của vòng lặp có bước tăng cộng hoặc nhân cố định.
- Phân tích vòng lặp có chỉ số được bình phương hoặc nâng lên lũy thừa.
- Phân biệt \(i\leftarrow i^p\) với \(i\leftarrow 2^i\).
- Tính tổng chi phí khi thân vòng lặp không có chi phí hằng số.
- Phân tích vòng lặp lồng nhau và nêu điều kiện về miền giá trị, kiểu số và tính kết thúc.

## 1. Bắt đầu từ dãy giá trị của chỉ số

Một vòng lặp có thể được mô tả bằng ba thành phần:

1. **Khởi tạo:** giá trị đầu tiên của chỉ số.
2. **Điều kiện tiếp tục:** kiểm tra xem vòng lặp có được thực hiện tiếp hay không.
3. **Cập nhật:** quy tắc tạo giá trị chỉ số cho lượt kế tiếp.

Ví dụ:

~~~text
i = 1
while i <= n:
    process(i)
    i = i + 3
~~~

Chỉ số lần lượt nhận các giá trị:

\[
1,\ 4,\ 7,\ 10,\ 13,\ldots
\]

Nếu \(n=10\), thân vòng lặp chạy tại các giá trị \(1,4,7,10\), tức bốn lượt. Mỗi lần cập nhật cộng thêm \(3\).

Một ví dụ khác:

~~~text
i = 1
while i <= n:
    process(i)
    i = 2 * i
~~~

Dãy chỉ số là:

\[
1,\ 2,\ 4,\ 8,\ 16,\ 32,\ldots
\]

Chỉ số tăng nhanh hơn vì mỗi lượt được nhân đôi.

Với vòng lặp tăng theo lũy thừa:

~~~text
i = 2
while i <= n:
    process(i)
    i = i * i
~~~

Dãy chỉ số là:

\[
2,\ 4,\ 16,\ 256,\ 65536,\ldots
\]

Mỗi giá trị mới là bình phương của giá trị trước. Đây là kiểu tăng rất nhanh; số lượt chỉ tăng theo \(\log\log n\).

Hãy viết vài giá trị đầu tiên trước khi đoán độ phức tạp. Dãy số thường làm rõ ngay quy tắc cập nhật và giúp tránh nhầm giữa phép cộng, phép nhân và phép nâng lũy thừa.

## 2. Chỉ số tăng theo phép cộng

Xét vòng lặp:

~~~text
i = i0
while i <= n:
    process(i)
    i = i + d
~~~

Trong đó \(i_0\) là giá trị ban đầu và \(d>0\) là bước tăng cố định.

Sau \(k\) lần cập nhật, chỉ số có giá trị:

\[
i_k=i_0+kd.
\]

Thân vòng lặp chạy khi:

\[
i_0+kd\leq n.
\]

Suy ra:

\[
k\leq\frac{n-i_0}{d}.
\]

Vì \(k\) là số nguyên không âm, số lượt thực hiện thân vòng lặp là:

\[
\boxed{
N(n)=
\left\lfloor\frac{n-i_0}{d}\right\rfloor+1
}
\]

khi \(i_0\leq n\). Nếu \(i_0>n\), vòng lặp không chạy và số lượt bằng \(0\).

Nếu \(i_0\) và \(d\) là các hằng số dương, ta có:

\[
N(n)=\Theta(n).
\]

### Ví dụ 1: Tăng từng đơn vị

~~~text
for i = 1 to n:
    process(i)
~~~

Chỉ số nhận các giá trị \(1,2,\ldots,n\), nên có đúng \(n\) lượt:

\[
N(n)=n=\Theta(n).
\]

### Ví dụ 2: Tăng theo bước cố định lớn hơn một

~~~text
for i = 1 to n step 4:
    process(i)
~~~

Số lượt là:

\[
N(n)=\left\lfloor\frac{n-1}{4}\right\rfloor+1
\]

với \(n\geq 1\). Vì bước \(4\) là hằng số:

\[
N(n)=\Theta(n).
\]

Bước tăng làm thay đổi số lượt và hệ số, nhưng không thay đổi bậc tuyến tính.

### Ví dụ 3: Bước tăng phụ thuộc kích thước đầu vào

~~~text
for i = 0 to n step d:
    process(i)
~~~

Nếu \(d\) cũng thay đổi theo \(n\), không được xem \(d\) là hằng số. Số lượt có dạng:

\[
N(n)=\left\lfloor\frac{n}{d}\right\rfloor+1.
\]

Chẳng hạn, nếu \(d=\sqrt n\), số lượt là \(\Theta(\sqrt n)\); nếu \(d=n/10\), số lượt là \(\Theta(1)\) với các giá trị phù hợp. Luôn giữ tham số bước trong biểu thức cho đến khi biết quan hệ của nó với \(n\).

### Khi nào vòng lặp tăng cộng không kết thúc?

Nếu \(d=0\), chỉ số không đổi. Nếu điều kiện tiếp tục vẫn đúng, vòng lặp sẽ lặp vô hạn. Nếu \(d<0\) trong khi điều kiện là \(i\leq n\) và chỉ số bắt đầu thỏa điều kiện, chỉ số càng giảm và có thể không bao giờ vượt qua giới hạn trên.

Vì vậy, khi phân tích một vòng lặp tăng cộng với điều kiện \(i\leq n\), giả thiết thông dụng là \(d>0\).

## 3. Chỉ số tăng theo phép nhân

Xét:

~~~text
i = i0
while i <= n:
    process(i)
    i = r * i
~~~

Giả sử:

\[
i_0>0,\qquad r>1
\]

và \(r\) là hằng số.

Sau \(k\) lần cập nhật:

\[
i_k=i_0r^k.
\]

Điều kiện để thân vòng lặp chạy là:

\[
i_0r^k\leq n.
\]

Chia hai vế cho \(i_0\), rồi lấy logarit cơ số \(r\):

\[
k\leq\log_r\frac{n}{i_0}.
\]

Do đó, nếu \(i_0\leq n\), số lượt là:

\[
\boxed{
N(n)=
\left\lfloor\log_r\frac{n}{i_0}\right\rfloor+1
}
\]

Với \(i_0\) và \(r>1\) cố định:

\[
\boxed{N(n)=\Theta(\log n).}
\]

### Ví dụ 1: Nhân đôi chỉ số

~~~text
i = 1
while i <= n:
    process(i)
    i = 2 * i
~~~

Dãy chỉ số là \(1,2,4,8,\ldots\). Sau \(k\) lần cập nhật, chỉ số là \(2^k\). Điều kiện tiếp tục:

\[
2^k\leq n.
\]

Số lượt:

\[
N(n)=\lfloor\log_2 n\rfloor+1
\]

với \(n\geq 1\). Vì vậy, số lượt là \(\Theta(\log n)\).

### Ví dụ 2: Nhân với hệ số khác hai

~~~text
i = 3
while i <= n:
    process(i)
    i = 5 * i
~~~

Chỉ số lần lượt là \(3,15,75,375,\ldots\). Số lượt:

\[
N(n)=
\left\lfloor\log_5\frac{n}{3}\right\rfloor+1
\]

khi \(n\geq 3\). Vì cơ số \(5\) là hằng số lớn hơn \(1\), kết quả vẫn là \(\Theta(\log n)\).

Đổi cơ số logarit chỉ nhân số lượt với một hệ số cố định:

\[
\log_r n=\frac{\log_2 n}{\log_2 r}.
\]

### Ví dụ 3: Hệ số nhân phụ thuộc \(n\)

Nếu hệ số nhân là \(r(n)>1\), số lượt không nhất thiết là \(\Theta(\log n)\). Với hệ số cố định theo từng kích thước, biểu thức gần đúng là:

\[
N(n)=\Theta\left(
1+\frac{\log(n/i_0)}{\log r(n)}
\right)
\]

khi \(i_0\) cố định và \(n\geq i_0\). Ví dụ, nếu hệ số nhân là \(n^{1/2}\), chỉ số có thể vượt giới hạn trong một số rất ít lượt. Không được bỏ qua sự phụ thuộc này.

### Điều kiện để vòng lặp tăng nhân kết thúc

Với điều kiện \(i\leq n\), cần \(i_0>0\) và \(r>1\). Nếu \(r=1\), chỉ số không đổi. Nếu \(0<r<1\), chỉ số giảm dần nên điều kiện \(i\leq n\) thường vẫn đúng và vòng lặp không kết thúc.

Nếu chỉ số là số nguyên có độ rộng cố định, phép nhân có thể tràn số. Các công thức trên giả định phép toán số học không bị tràn hoặc miền đầu vào bảo đảm mọi giá trị trung gian được biểu diễn chính xác.

## 4. Chỉ số được nâng lên lũy thừa

Một kiểu cập nhật khác là lấy chính chỉ số hiện tại làm cơ số rồi nâng lên một lũy thừa cố định:

~~~text
i = a
while i <= n:
    process(i)
    i = i * i
~~~

Ở đây, \(a>1\). Sau mỗi lượt, chỉ số được bình phương.

### 4.1. Suy ra công thức dãy

Với cập nhật:

\[
i_{k+1}=i_k^2,\qquad i_0=a,
\]

ta có:

\[
i_0=a,
\]

\[
i_1=a^2,
\]

\[
i_2=(a^2)^2=a^4,
\]

\[
i_3=(a^4)^2=a^8.
\]

Do đó:

\[
\boxed{i_k=a^{2^k}.}
\]

Vòng lặp tiếp tục khi:

\[
a^{2^k}\leq n.
\]

Lấy logarit cơ số \(a\):

\[
2^k\leq\log_a n.
\]

Lấy logarit cơ số \(2\):

\[
k\leq\log_2(\log_a n).
\]

Số lượt là:

\[
N(n)=
\left\lfloor\log_2(\log_a n)\right\rfloor+1
\]

khi \(n\geq a>1\). Vì \(a\) là hằng số:

\[
\boxed{N(n)=\Theta(\log\log n).}
\]

### 4.2. Ví dụ với chỉ số bắt đầu từ hai

~~~text
i = 2
while i <= n:
    process(i)
    i = i * i
~~~

Dãy giá trị:

\[
2,\ 4,\ 16,\ 256,\ 65536,\ldots
\]

Nếu \(n=1000\), thân vòng lặp chạy tại \(2,4,16,256\), tức bốn lượt. Giá trị tiếp theo là \(65536\), vượt giới hạn.

Số lượt chính xác theo công thức:

\[
N(n)=
\left\lfloor\log_2(\log_2 n)\right\rfloor+1
\]

với \(n\geq2\). Khi \(n\) tăng rất lớn, số lượt chỉ tăng theo \(\Theta(\log\log n)\).

### 4.3. Tổng quát hóa thành lũy thừa \(p\)

Xét:

\[
i_{k+1}=i_k^p,\qquad p>1,\quad i_0=a>1.
\]

Ta có:

\[
i_k=a^{p^k}.
\]

Điều kiện \(i_k\leq n\) tương đương:

\[
p^k\leq\log_a n.
\]

Số lượt:

\[
N(n)=
\left\lfloor\log_p(\log_a n)\right\rfloor+1.
\]

Với \(a,p\) cố định và lớn hơn \(1\):

\[
N(n)=\Theta(\log\log n).
\]

Giá trị \(p\) ảnh hưởng đến số lượt cụ thể nhưng không làm thay đổi bậc tiệm cận khi \(p\) cố định.

### 4.4. Điều kiện khởi tạo rất quan trọng

Nếu bắt đầu từ \(i_0=1\), cập nhật \(i\leftarrow i^p\) vẫn cho \(i=1\). Vòng lặp không tiến triển. Nếu \(0<i_0<1\), với \(p>1\), các giá trị tiến gần về \(0\) thay vì tăng. Vì vậy, để phân tích vòng lặp tăng theo lũy thừa trên số nguyên dương, cần bắt đầu từ một giá trị ít nhất là \(2\).

## 5. Phân biệt \(i\leftarrow i^p\) với \(i\leftarrow 2^i\)

Hai phép cập nhật này trông giống nhau vì đều dùng lũy thừa, nhưng dãy giá trị và số lượt khác nhau.

**Nâng chỉ số hiện tại lên lũy thừa cố định:**

\[
i_{k+1}=i_k^p.
\]

Với \(i_0>1\), dãy có dạng:

\[
a,\ a^p,\ a^{p^2},\ a^{p^3},\ldots
\]

Số lượt đến ngưỡng \(n\) là \(\Theta(\log\log n)\).

**Đưa chỉ số hiện tại vào số mũ:**

\[
i_{k+1}=2^{i_k}.
\]

Nếu bắt đầu từ \(i_0=1\), dãy là:

\[
1,\ 2,\ 4,\ 16,\ 65536,\ 2^{65536},\ldots
\]

Đây là tốc độ tăng kiểu tháp lũy thừa. Số lần lặp cần thiết để vượt \(n\) liên quan đến hàm logarit lặp \(\log^* n\).

Hàm \(\log^* n\) là số lần phải áp dụng logarit cơ số \(2\) liên tiếp để giá trị giảm xuống không lớn hơn \(1\). Ví dụ:

- Với \(n=16\): \(16\to4\to2\to1\), nên \(\log^*16=3\).
- Với \(n=65536=2^{16}\): \(65536\to16\to4\to2\to1\), nên \(\log^*65536=4\).

Do đó, vòng lặp dùng cập nhật \(i\leftarrow2^i\) có số lượt \(\Theta(\log^* n)\) theo quy ước ngưỡng và giá trị khởi tạo cố định thích hợp.

Đây là một mức tăng nhanh hơn rất nhiều so với \(i\leftarrow i^p\). Khi đọc mã, hãy chú ý biến nằm ở cơ số hay số mũ.

## 6. Bảng tổng hợp số lượt

Giả sử các hằng số khởi tạo và bước cập nhật thỏa điều kiện kết thúc:

| Cách cập nhật | Dãy điển hình | Số lượt đến ngưỡng \(n\) |
|---|---|---:|
| \(i\leftarrow i+d\), \(d>0\) cố định | \(i_0,i_0+d,i_0+2d,\ldots\) | \(\Theta(n)\) |
| \(i\leftarrow r i\), \(r>1\) cố định | \(i_0,i_0r,i_0r^2,\ldots\) | \(\Theta(\log n)\) |
| \(i\leftarrow i^p\), \(p>1\), \(i_0>1\) | \(a,a^p,a^{p^2},\ldots\) | \(\Theta(\log\log n)\) |
| \(i\leftarrow 2^i\), khởi tạo thích hợp | \(1,2,4,16,\ldots\) | \(\Theta(\log^* n)\) |

Bảng chỉ mô tả số lượt khi mỗi lượt cập nhật đúng theo quy tắc đã nêu. Nó chưa tính tổng chi phí trong thân vòng lặp.

## 7. Số lượt không phải lúc nào cũng là tổng thời gian

Giả sử vòng lặp nhân đôi chỉ thực hiện một thao tác hằng số:

~~~text
i = 1
while i <= n:
    do_constant_work()
    i = 2 * i
~~~

Có \(\Theta(\log n)\) lượt và mỗi lượt tốn \(\Theta(1)\), nên tổng thời gian là:

\[
T(n)=\Theta(\log n).
\]

Nhưng nếu thân vòng lặp xử lý \(i\) phần tử:

~~~text
i = 1
while i <= n:
    for j = 1 to i:
        process(j)
    i = 2 * i
~~~

thì tổng công việc là:

\[
T(n)=1+2+4+\cdots+2^k
\]

với \(2^k\leq n<2^{k+1}\). Tổng hình học thỏa:

\[
1+2+\cdots+2^k
=2^{k+1}-1
=\Theta(2^k)
=\Theta(n).
\]

Vì vậy, vòng lặp ngoài có \(\Theta(\log n)\) lượt nhưng toàn bộ chương trình có thời gian \(\Theta(n)\).

### Ví dụ: mỗi lượt quét từ đầu đến \(n\)

~~~text
i = 1
while i <= n:
    for j = 1 to n:
        process(j)
    i = 2 * i
~~~

Mỗi lượt ngoài thực hiện \(\Theta(n)\) thao tác. Số lượt ngoài là \(\Theta(\log n)\). Tổng thời gian:

\[
T(n)=\Theta(n\log n).
\]

Quy tắc tổng quát là:

\[
T(n)=\sum_{k=0}^{N(n)-1}C(i_k,n),
\]

trong đó \(i_k\) là giá trị chỉ số ở lượt \(k\), \(N(n)\) là số lượt và \(C(i_k,n)\) là chi phí thân vòng lặp tại lượt đó.

Chỉ khi \(C(i_k,n)=\Theta(1)\) ở mọi lượt, ta mới có thể lấy thời gian bằng số lượt nhân với chi phí hằng số.

## 8. Phân tích vòng lặp lồng nhau

Với vòng lặp lồng nhau, hãy xác định số lượt của vòng ngoài và chi phí bên trong mỗi lượt. Không phải lúc nào cũng có thể nhân trực tiếp số lượt của hai vòng; cần kiểm tra giới hạn vòng trong có phụ thuộc vào chỉ số ngoài hay không.

### 8.1. Vòng ngoài cộng, vòng trong cộng

~~~text
for i = 1 to n:
    for j = 1 to n:
        process(i, j)
~~~

Vòng ngoài có \(n\) lượt. Mỗi lượt ngoài, vòng trong có \(n\) lượt. Tổng:

\[
T(n)=n\cdot n=\Theta(n^2).
\]

### 8.2. Vòng ngoài nhân, vòng trong cộng

~~~text
i = 1
while i <= n:
    for j = 1 to n:
        process(i, j)
    i = 2 * i
~~~

Vòng ngoài có \(\Theta(\log n)\) lượt. Mỗi lượt có \(\Theta(n)\) thao tác bên trong:

\[
T(n)=\Theta(n\log n).
\]

### 8.3. Vòng ngoài lũy thừa, vòng trong cộng

~~~text
i = 2
while i <= n:
    for j = 1 to n:
        process(i, j)
    i = i * i
~~~

Vòng ngoài có \(\Theta(\log\log n)\) lượt. Mỗi lượt thực hiện \(n\) thao tác bên trong:

\[
T(n)=\Theta(n\log\log n).
\]

### 8.4. Hai vòng lặp nhân độc lập

~~~text
i = 1
while i <= n:
    j = 1
    while j <= n:
        process(i, j)
        j = 2 * j
    i = 2 * i
~~~

Mỗi vòng có \(\Theta(\log n)\) lượt. Vì vòng trong được chạy lại cho mỗi lượt ngoài:

\[
T(n)=\Theta((\log n)^2).
\]

### 8.5. Giới hạn phụ thuộc chỉ số ngoài

~~~text
for i = 1 to n:
    j = 1
    while j <= i:
        process(i, j)
        j = 2 * j
~~~

Với mỗi \(i\), vòng trong có \(\Theta(\log i)\) lượt. Tổng là:

\[
T(n)=\sum_{i=1}^{n}\Theta(\log i)
=\Theta(n\log n).
\]

Ở đây, không có một số lượt cố định giống hệt nhau cho mọi vòng trong. Ta phải cộng chi phí theo từng \(i\).

## 9. Cách lập công thức tổng quát

Một quy trình đáng tin cậy khi phân tích vòng lặp là:

**Bước 1 — Ghi giá trị khởi tạo.** Xác định \(i_0\), không bỏ qua điều kiện ban đầu.

**Bước 2 — Viết quy tắc cập nhật.** Ví dụ \(i_{k+1}=i_k+d\), \(i_{k+1}=ri_k\), hoặc \(i_{k+1}=i_k^p\).

**Bước 3 — Tìm dạng tường minh của dãy.** Tính vài số hạng đầu rồi suy ra công thức theo \(k\).

**Bước 4 — Giải điều kiện dừng.** Thay \(i_k\) vào điều kiện vòng lặp, giải bất đẳng thức để tìm \(k\) lớn nhất còn được thực hiện.

**Bước 5 — Suy ra số lượt.** Đếm số chỉ số nguyên \(k\) thỏa điều kiện. Chú ý dấu \(<\) và \(\leq\), vì chúng có thể làm thay đổi số lượt chính xác một đơn vị.

**Bước 6 — Tính chi phí thân vòng lặp.** Nếu mỗi lượt không phải chi phí hằng số, lập tổng \(T(n)=\sum C(i_k,n)\).

**Bước 7 — Rút gọn tiệm cận.** Dùng tổng số học, tổng hình học hoặc tổng logarit phù hợp.

**Bước 8 — Kiểm tra điều kiện kết thúc.** Xác nhận chỉ số thực sự tiến về phía làm sai điều kiện, và không bị kẹt do cập nhật hoặc tràn số.

### Ví dụ đầy đủ: cập nhật nhân đôi và thân vòng lặp tuyến tính theo chỉ số

~~~text
i = 1
count = 0
while i <= n:
    count = count + i
    i = 2 * i
~~~

Dãy chỉ số là \(1,2,4,\ldots,2^k\), trong đó \(2^k\leq n<2^{k+1}\). Số lượt là \(\lfloor\log_2n\rfloor+1\).

Tổng giá trị được cộng vào count:

\[
\begin{aligned}
T(n)
&=1+2+4+\cdots+2^k\\
&=2^{k+1}-1.
\end{aligned}
\]

Vì \(2^k\leq n<2^{k+1}\), ta có:

\[
2^k>\frac n2.
\]

Do đó:

\[
\frac n2<T(n)<2n.
\]

Suy ra:

\[
\boxed{T(n)=\Theta(n).}
\]

Nếu chỉ đếm số lượt, ta sẽ kết luận \(\Theta(\log n)\), nhưng đó không phải tổng chi phí của chương trình vì mỗi lượt cộng một giá trị khác nhau. Đây là lý do cần phân tích cả dãy chỉ số lẫn công việc trong thân vòng lặp.

## 10. Điều kiện kết thúc và các lỗi triển khai

Phân tích tiệm cận thường giả định phép toán số học diễn ra chính xác và miền số đủ lớn. Khi cài đặt thật, một số vấn đề có thể làm vòng lặp không hoạt động như mô hình toán học.

### 10.1. Cập nhật không làm thay đổi chỉ số

Nếu dùng:

~~~text
i = 1
while i <= n:
    process(i)
    i = i * 1
~~~

thì \(i\) luôn bằng \(1\). Nếu điều kiện đúng ban đầu, vòng lặp không kết thúc.

Tương tự, tăng cộng với bước \(0\) không làm tiến triển. Luôn kiểm tra rằng phép cập nhật thay đổi chỉ số theo hướng thoát khỏi miền điều kiện.

### 10.2. Hệ số nhân không phù hợp

Với điều kiện \(i\leq n\), cập nhật \(i\leftarrow ri\) cần \(r>1\) và \(i_0>0\) để chỉ số tăng vượt giới hạn. Hệ số \(r=1\) giữ nguyên chỉ số; \(0<r<1\) làm chỉ số giảm.

Nếu điều kiện là \(i\geq n\), chiều tăng/giảm và điều kiện kết thúc phải được phân tích lại. Không thể áp dụng máy móc công thức logarit của vòng lặp nhân đôi.

### 10.3. Khởi tạo bằng một trong vòng lặp lũy thừa

Với cập nhật \(i\leftarrow i^p\), giá trị \(i=1\) là điểm bất động:

\[
1^p=1.
\]

Vòng lặp không tiến triển nếu điều kiện vẫn đúng. Hãy kiểm tra giá trị khởi tạo lớn hơn \(1\) trong bài toán số nguyên dương.

### 10.4. Tràn số nguyên

Với kiểu số nguyên có độ rộng cố định, phép nhân hoặc nâng lũy thừa có thể tràn trước khi chỉ số vượt \(n\). Giá trị bị tràn có thể trở thành số âm hoặc quay về một giá trị nhỏ, làm điều kiện tiếp tục đúng trở lại.

Trong cài đặt, có thể kiểm tra trước phép cập nhật hoặc dùng kiểu số đủ rộng. Trong phân tích lý thuyết, phải nêu giả thiết rằng các giá trị cần thiết được biểu diễn chính xác.

### 10.5. Phép toán dấu phẩy động

Nếu chỉ số dùng số thực, phép nhân lặp có thể chịu sai số làm tròn. Một giá trị lý thuyết đúng ngưỡng có thể bị biểu diễn hơi lớn hơn hoặc nhỏ hơn. Với vòng lặp đếm lượt, nên dùng số nguyên khi có thể và thiết kế điều kiện dừng phù hợp.

### 10.6. Chỉ số tăng nhưng điều kiện không bao giờ sai

Một chỉ số tăng không đồng nghĩa vòng lặp chắc chắn kết thúc. Ví dụ, nếu cập nhật đúng nhưng điều kiện chỉ kiểm tra một biểu thức không phụ thuộc vào chỉ số, hoặc ngưỡng được thay đổi trong thân vòng lặp, cần phân tích toàn bộ trạng thái chương trình. Điều kiện kết thúc phụ thuộc vào quan hệ giữa cập nhật và biểu thức kiểm tra.

## 11. Những lỗi thường gặp khi xác định độ phức tạp

**Đếm số dòng thay cho số lượt.** Một dòng cập nhật nhân đôi có thể tạo ra \(\Theta(\log n)\) lượt, còn một dòng tăng đơn vị có thể tạo ra \(\Theta(n)\) lượt. Cần giải dãy chỉ số.

**Nhầm phép nhân với phép cộng.** Dãy \(1,2,3,\ldots,n\) có \(n\) phần tử; dãy \(1,2,4,\ldots,2^k\) chỉ có khoảng \(\log_2 n\) phần tử đến ngưỡng \(n\).

**Nhầm \(i\leftarrow i^2\) với \(i\leftarrow 2^i\).** Cập nhật thứ nhất tạo số lượt \(\Theta(\log\log n)\); cập nhật thứ hai có số lượt \(\Theta(\log^* n)\) dưới điều kiện khởi tạo thích hợp.

**Chỉ nhân số lượt của các vòng lặp lồng nhau.** Nếu giới hạn vòng trong phụ thuộc vào chỉ số ngoài, hoặc chi phí thân vòng thay đổi theo chỉ số, cần lập tổng thay vì nhân hai con số cố định.

**Bỏ qua chi phí thân vòng lặp.** Vòng lặp nhân đôi có \(\Theta(\log n)\) lượt nhưng có thể có tổng công việc \(\Theta(n)\) hoặc \(\Theta(n\log n)\), tùy thân vòng.

**Quên bước tăng phụ thuộc \(n\).** Bước cộng hoặc hệ số nhân không phải lúc nào cũng là hằng số. Nếu nó thay đổi theo đầu vào, phải giữ tham số đó trong công thức.

**Bỏ qua điều kiện kết thúc.** Bước tăng bằng \(0\), hệ số nhân không phù hợp hoặc khởi tạo tại điểm bất động có thể làm vòng lặp vô hạn. Độ phức tạp hữu hạn chỉ có ý nghĩa khi thuật toán kết thúc trên miền đầu vào được xét.

**Không phân biệt mô hình toán học và cài đặt.** Tràn số, độ chính xác số thực và chi phí số học trên số lớn có thể làm thay đổi hành vi hoặc chi phí thực tế.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tăng cộng

~~~text
for i = 2 to n step 5:
    process(i)
~~~

Hãy viết số lượt chính xác theo \(n\) và xác định bậc tiệm cận.

**Gợi ý:** Chỉ số có dạng \(2+5k\). Giải \(2+5k\leq n\).

### Bài 2 — Nhân đôi

~~~text
i = 3
while i <= n:
    process(i)
    i = 2 * i
~~~

Hãy xác định số lượt và bậc tiệm cận.

**Gợi ý:** Sau \(k\) lần cập nhật, \(i=3\cdot2^k\). Dùng logarit cơ số \(2\).

### Bài 3 — Bình phương chỉ số

~~~text
i = 2
while i <= n:
    process(i)
    i = i * i
~~~

Hãy viết công thức \(i_k\) và chứng minh số lượt là \(\Theta(\log\log n)\).

**Gợi ý:** Dãy có dạng \(2,2^2,2^4,2^8,\ldots\), tức \(i_k=2^{2^k}\).

### Bài 4 — Phân biệt hai cập nhật

So sánh số lượt của hai vòng lặp:

~~~text
A:
i = 2
while i <= n:
    process(i)
    i = i * i

B:
i = 1
while i <= n:
    process(i)
    i = 2^i
~~~

**Gợi ý:** Vòng A có số lượt \(\Theta(\log\log n)\); vòng B có số lượt \(\Theta(\log^* n)\) với quy ước logarit lặp đã nêu.

### Bài 5 — Số lượt và tổng công việc

~~~text
i = 1
while i <= n:
    for j = 1 to i:
        process(j)
    i = 2 * i
~~~

Hãy xác định số lượt vòng ngoài và tổng số lần gọi process.

**Gợi ý:** Vòng ngoài có \(\Theta(\log n)\) lượt. Tổng công việc là tổng hình học \(1+2+4+\cdots+2^k=\Theta(n)\).

### Bài 6 — Vòng lặp lồng nhau

~~~text
i = 1
while i <= n:
    j = 1
    while j <= n:
        process(i, j)
        j = 2 * j
    i = 2 * i
~~~

Hãy xác định tổng số thao tác.

**Đáp án:** Mỗi vòng có \(\Theta(\log n)\) lượt và hai vòng lồng nhau độc lập về giới hạn, nên tổng là \(\Theta((\log n)^2)\).

### Bài 7 — Kiểm tra tính kết thúc

Xét vòng lặp:

~~~text
i = 1
while i <= n:
    process(i)
    i = i * 1
~~~

Với \(n\geq1\), vòng lặp có kết thúc không? Giải thích.

**Đáp án:** Không. Chỉ số luôn bằng \(1\), nên điều kiện \(i\leq n\) luôn đúng.

## 13. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách phân tích chỉ số tăng theo cộng, nhân hoặc lũy thừa khi có thể:

- Xác định giá trị khởi tạo, điều kiện tiếp tục và quy tắc cập nhật.
- Viết dãy chỉ số theo số lượt \(k\).
- Suy ra số lượt \(\Theta(n)\) cho bước cộng dương cố định.
- Suy ra số lượt \(\Theta(\log n)\) cho phép nhân với hệ số cố định lớn hơn \(1\).
- Suy ra số lượt \(\Theta(\log\log n)\) cho cập nhật \(i\leftarrow i^p\) với \(p>1\) và \(i_0>1\).
- Phân biệt cập nhật \(i\leftarrow i^p\) với \(i\leftarrow2^i\).
- Tính tổng chi phí khi thân vòng lặp phụ thuộc vào chỉ số.
- Phân tích vòng lặp lồng nhau bằng phép nhân số lượt hoặc tổng lồng nhau khi phù hợp.
- Kiểm tra điều kiện kết thúc, điểm bất động, tràn số và giả thiết về kiểu dữ liệu.

Khi phân tích vòng lặp, quy tắc cập nhật quyết định dãy chỉ số, còn điều kiện dừng quyết định có bao nhiêu phần tử của dãy được thực hiện. Phép cộng cố định tạo số lượt tuyến tính; phép nhân cố định tạo số lượt logarit; nâng chỉ số hiện tại lên lũy thừa tạo số lượt logarit lặp. Sau khi xác định số lượt, hãy tính riêng công việc trong thân vòng lặp để thu được độ phức tạp thời gian đầy đủ.
