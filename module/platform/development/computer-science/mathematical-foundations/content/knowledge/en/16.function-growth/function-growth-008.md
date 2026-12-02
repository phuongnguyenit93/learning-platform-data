# Quy tắc biến đổi các cận và ý nghĩa của hằng số

Khi một thuật toán gồm nhiều giai đoạn, các vòng lặp lồng nhau hoặc những đại lượng được tính bằng thương và lũy thừa, ta cần kết hợp nhiều cận tiệm cận. Việc này không chỉ là “bỏ hằng số và giữ số hạng lớn nhất”: mỗi phép biến đổi có điều kiện, và một hằng số chỉ được bỏ qua theo đúng vai trò của nó.

Bài học này trình bày cách biến đổi các cận \(O\), \(\Omega\), \(\Theta\) bằng bất đẳng thức. Mục tiêu là giúp bạn vừa rút gọn biểu thức tăng trưởng, vừa giải thích được vì sao phép rút gọn đúng trong mô hình đang xét.

Sau bài học này, bạn có thể:

- Kết hợp cận của tổng, tích, thương và lũy thừa dưới các giả thiết phù hợp.
- Nhận ra khi nào một số hạng có thể được loại khỏi biểu thức tiệm cận.
- Phân biệt hệ số hằng với hằng số nằm trong số mũ hoặc cơ số hàm mũ.
- Kiểm soát việc hằng số chứng minh phụ thuộc vào những tham số nào.
- Tránh các sai lầm khi trừ các cận, lấy logarit, lấy hàm mũ và cộng một số lượng hạng tăng theo đầu vào.

## 1. Cơ sở: cận tiệm cận là bất đẳng thức có ngưỡng

Trong bài này, \(n\) là kích thước đầu vào nguyên dương. Các hàm chi phí không âm khi \(n\) đủ lớn; các hàm dùng làm mẫu số hoặc hàm so sánh tỷ số sẽ được yêu cầu dương khi cần.

Ta dùng ba định nghĩa:

$$
f(n)=O(g(n))
\quad\Longleftrightarrow\quad
\exists C>0,\exists n_0:\ 
0\le f(n)\le Cg(n)\ \text{với mọi }n\ge n_0.
$$

$$
f(n)=\Omega(g(n))
\quad\Longleftrightarrow\quad
\exists c>0,\exists n_0:\ 
0\le cg(n)\le f(n)\ \text{với mọi }n\ge n_0.
$$

$$
f(n)=\Theta(g(n))
\quad\Longleftrightarrow\quad
\exists c_1,c_2>0,\exists n_0:\ 
c_1g(n)\le f(n)\le c_2g(n)\ \text{với mọi }n\ge n_0.
$$

Một cận \(\Theta\) kết hợp cả cận trên và cận dưới cùng bậc. Ký hiệu quen thuộc \(f(n)=O(g(n))\) biểu thị quan hệ thuộc một lớp hàm, không phải đẳng thức chính xác giữa hai hàm.

### 1.1. Có thể thống nhất các ngưỡng

Giả sử một cận đúng từ \(n_1\), cận khác đúng từ \(n_2\). Khi cần dùng cả hai, chọn:

$$
n_0=\max(n_1,n_2).
$$

Với \(n\ge n_0\), hai bất đẳng thức đều đúng. Đây là thao tác nền tảng khi chứng minh các quy tắc kết hợp cận.

### 1.2. Thứ tự quan hệ phải được giữ đúng

Từ định nghĩa:

$$
f=\Theta(g)\Longrightarrow f=O(g)\text{ và }f=\Omega(g).
$$

Ngoài ra:

$$
f=O(g)\Longleftrightarrow g=\Omega(f).
$$

Nếu \(f=O(g)\) và \(g=O(h)\), thì \(f=O(h)\). Thật vậy, từ \(f\le C_1g\), \(g\le C_2h\), ta có \(f\le C_1C_2h\) sau ngưỡng chung. Tính bắc cầu tương tự đúng cho \(\Omega\) và \(\Theta\).

## 2. Nhân với hằng số dương

Với \(k>0\) cố định:

$$
f(n)=O(g(n))\Longleftrightarrow kf(n)=O(g(n)),
$$

và kết quả tương tự đúng cho \(\Omega\), \(\Theta\).

Ví dụ, nếu \(f(n)\le Cg(n)\), thì:

$$
kf(n)\le kC g(n).
$$

Vì \(kC\) vẫn là một hằng số dương độc lập với \(n\), cận trên được giữ nguyên về bậc. Chiều ngược lại dùng hệ số \(1/k\).

Do đó:

$$
7n=\Theta(n),\qquad
\frac{n^2}{1000}=\Theta(n^2).
$$

Điều kiện \(k>0\) cần được giữ rõ ràng. Nhân với 0 có thể làm một hàm đang tăng trở thành hàm 0, làm mất cận dưới dương theo hàm so sánh. Nhân với hệ số âm đưa ta ra ngoài quy ước chi phí không âm đang dùng.

### Hằng số cộng cũng có thể bị hấp thụ, nhưng cần điều kiện

Nếu \(f(n)\ge1\) khi \(n\) đủ lớn và \(b\ge0\) là hằng số, thì:

$$
f(n)\le f(n)+b\le(1+b)f(n).
$$

Vì vậy:

$$
f(n)+b=\Theta(f(n)).
$$

Ví dụ, \(n+1000=\Theta(n)\). Tuy nhiên, không thể áp dụng vô điều kiện cho hàm tiến về 0: \(1/n+1=\Theta(1)\), trong khi \(1/n\) không cùng bậc với 1.

## 3. Quy tắc cộng: các giai đoạn nối tiếp

Giả sử các hàm liên quan không âm khi \(n\) đủ lớn. Nếu:

$$
f_1(n)=O(g_1(n)),\qquad f_2(n)=O(g_2(n)),
$$

thì:

$$
f_1(n)+f_2(n)=O(g_1(n)+g_2(n)).
$$

### 3.1. Chứng minh cận trên của tổng

Từ hai cận đã cho, sau một ngưỡng chung:

$$
f_1(n)\le C_1g_1(n),\qquad
f_2(n)\le C_2g_2(n).
$$

Chọn \(C=\max(C_1,C_2)\). Vì \(g_1,g_2\ge0\):

$$
f_1+f_2\le C_1g_1+C_2g_2\le C(g_1+g_2).
$$

Cũng với điều kiện không âm, ta có:

$$
f_1=\Omega(g_1),\ f_2=\Omega(g_2)
\Longrightarrow
f_1+f_2=\Omega(g_1+g_2).
$$

Chỉ cần chọn hệ số dưới bằng giá trị nhỏ hơn trong hai hệ số chứng minh. Kết hợp hai phía:

$$
f_1=\Theta(g_1),\ f_2=\Theta(g_2)
\Longrightarrow
f_1+f_2=\Theta(g_1+g_2).
$$

### 3.2. Tổng và số hạng lớn nhất

Với \(g_1,g_2\ge0\):

$$
\max(g_1,g_2)\le g_1+g_2\le2\max(g_1,g_2).
$$

Vì vậy:

$$
g_1(n)+g_2(n)=\Theta(\max(g_1(n),g_2(n))).
$$

Đối với một số lượng hạng cố định \(m\), ta có tổng quát:

$$
\max_{1\le i\le m}g_i(n)
\le\sum_{i=1}^{m}g_i(n)
\le m\max_{1\le i\le m}g_i(n).
$$

Việc \(m\) cố định khiến hệ số \(m\) có thể bị hấp thụ. Nếu số lượng hạng tăng theo \(n\), phải giữ lại ảnh hưởng của nó.

### 3.3. Ví dụ các giai đoạn nối tiếp

Một thuật toán có ba giai đoạn với thời gian lần lượt:

$$
T_1(n)=\Theta(n),\qquad
T_2(n)=\Theta(n\log n),\qquad
T_3(n)=\Theta(n).
$$

Nếu ba giai đoạn đều được thực hiện nối tiếp trên đầu vào kích thước \(n\), thì:

$$
T(n)=T_1(n)+T_2(n)+T_3(n)
=\Theta(n+n\log n+n)
=\Theta(n\log n).
$$

Nếu ban đầu chỉ biết các cận \(O\), kết luận tương ứng cũng chỉ là \(O(n\log n)\). Không được tự nâng một cận trên thành cận chặt.

## 4. Số hạng trội và việc loại bỏ phần nhỏ hơn

Nếu \(g(n)=O(f(n))\) và \(f,g\) không âm khi \(n\) đủ lớn, thì:

$$
f(n)+g(n)=\Theta(f(n)).
$$

Lý do là \(f+g\ge f\), còn \(g\le Cf\) kéo theo \(f+g\le(1+C)f\).

Ví dụ:

$$
6n^3+4n^2+9n+100=\Theta(n^3).
$$

Với \(n\ge1\), mỗi số hạng đều bị chặn trên bởi hệ số tương ứng nhân \(n^3\), nên:

$$
6n^3\le6n^3+4n^2+9n+100\le119n^3.
$$

Ta không chỉ “giữ số mũ cao nhất”; ta đang chứng minh phần còn lại không làm thay đổi cận hai phía.

### 4.1. Số hạng âm cần được kiểm soát

Xét:

$$
f(n)=5n^3-2n^2+7.
$$

Với \(n\ge1\), \(2n^2\le2n^3\), nên:

$$
f(n)\ge3n^3.
$$

Đồng thời:

$$
f(n)\le5n^3+7\le12n^3.
$$

Suy ra \(f(n)=\Theta(n^3)\).

Với biểu thức có số hạng âm, cần kiểm tra sự triệt tiêu trước khi loại bỏ số hạng. Ví dụ:

$$
(n^3+n)-n^3=n,
$$

nên kết quả là \(\Theta(n)\), dù từng biểu thức đem trừ đều có bậc \(n^3\).

### 4.2. Một tiêu chuẩn qua tỷ số

Nếu \(f(n)>0\) khi \(n\) đủ lớn và:

$$
\frac{h(n)}{f(n)}\longrightarrow0,
$$

thì:

$$
f(n)+h(n)=\Theta(f(n)).
$$

Ở đây \(h\) có thể mang dấu âm. Vì tỷ số tiến về 0, từ một ngưỡng trở đi:

$$
\left|\frac{h(n)}{f(n)}\right|\le\frac12.
$$

Suy ra:

$$
\frac12f(n)\le f(n)+h(n)\le\frac32f(n).
$$

Điều này giải thích vì sao một phần nhỏ hơn hẳn về tỷ lệ không làm thay đổi bậc tăng trưởng của tổng.

## 5. Quy tắc nhân: công việc được lặp nhiều lần

Nếu:

$$
f_1(n)=O(g_1(n)),\qquad f_2(n)=O(g_2(n)),
$$

và các hàm không âm khi \(n\) đủ lớn, thì:

$$
f_1(n)f_2(n)=O(g_1(n)g_2(n)).
$$

Bởi vì:

$$
f_1f_2\le C_1g_1\cdot C_2g_2
=C_1C_2g_1g_2.
$$

Cùng cách nhân các bất đẳng thức cho ta quy tắc tương ứng với \(\Omega\) và \(\Theta\).

Ví dụ:

$$
(3n^2+n)(5\log_2 n+7)
=\Theta(n^2\log n),
$$

vì hai thừa số lần lượt là \(\Theta(n^2)\) và \(\Theta(\log n)\) với \(n\ge2\).

### Khi nào được nhân cận của hai vòng lặp?

Xét:

```text
for i = 1 to n:
    for j = 1 to n:
        work()
```

Có \(n\) lượt ngoài, mỗi lượt gọi `work` đúng \(n\) lần. Nếu chi phí mỗi lần gọi là \(\Theta(1)\), tổng chi phí là \(\Theta(n^2)\).

Nhưng với:

```text
for i = 1 to n:
    for j = 1 to i:
        work()
```

số lượt bên trong thay đổi theo \(i\), nên cách mô hình hóa tự nhiên là:

$$
\sum_{i=1}^{n}i=\frac{n(n+1)}2=\Theta(n^2).
$$

Dùng \(n\cdot n\) vẫn cho một cận trên \(O(n^2)\), nhưng không tự cung cấp cận dưới. Muốn kết luận \(\Theta\), cần chứng minh thêm, chẳng hạn đếm tổng chính xác như trên.

## 6. Quy tắc chia và nghịch đảo

Giả sử các mẫu số dương khi \(n\) đủ lớn.

Nếu:

$$
f(n)=O(g(n)),\qquad h(n)=\Omega(k(n)),
$$

thì:

$$
\frac{f(n)}{h(n)}=O\left(\frac{g(n)}{k(n)}\right).
$$

Thật vậy, từ \(f\le Cg\), \(h\ge ck>0\):

$$
\frac fh\le\frac{Cg}{ck}=\frac Cc\frac gk.
$$

Chú ý: để tìm **cận trên của thương**, ta dùng **cận trên của tử** và **cận dưới của mẫu**.

Tương tự:

$$
f=\Omega(g),\ h=O(k)
\Longrightarrow
\frac fh=\Omega\left(\frac gk\right),
$$

khi các hàm cần chia đều dương từ một ngưỡng thích hợp. Kết hợp hai phía:

$$
f=\Theta(g),\ h=\Theta(k)
\Longrightarrow
\frac fh=\Theta\left(\frac gk\right).
$$

Ví dụ:

$$
\frac{6n^3+4n+9}{2n^2+7}=\Theta(n).
$$

Tử số có bậc \(n^3\), mẫu số có bậc \(n^2\), và mẫu dương trên miền xét.

### Chỉ biết hai cận trên chưa đủ để chia

Nếu chỉ có \(f=O(g)\), \(h=O(k)\), không được kết luận \(f/h=O(g/k)\).

Chọn:

$$
f(n)=n,\quad g(n)=n,\quad h(n)=1,\quad k(n)=n.
$$

Hai cận trên đều đúng, nhưng:

$$
\frac{f(n)}{h(n)}=n,
\qquad
\frac{g(n)}{k(n)}=1.
$$

Hàm \(n\) không thuộc \(O(1)\). Thiếu cận dưới của mẫu là nguyên nhân khiến phép chia cận thất bại.

Một hệ quả là lấy nghịch đảo sẽ đổi chiều cận: nếu \(f,g>0\) và \(f=O(g)\), thì \(1/f=\Omega(1/g)\).

## 7. Lũy thừa, logarit và hàm mũ

### 7.1. Lũy thừa cố định dương giữ loại cận

Với \(p>0\) cố định và các hàm không âm:

$$
f=O(g)\Longrightarrow f^p=O(g^p).
$$

Từ \(f\le Cg\), nâng hai vế lên \(p\) được:

$$
f^p\le C^p g^p.
$$

Các quy tắc tương tự đúng với \(\Omega\), \(\Theta\). Ví dụ:

$$
(n+5)^3=\Theta(n^3),
$$

$$
\sqrt{4n^2+3n}=\Theta(n).
$$

Số mũ \(p\) phải cố định. Từ \(2n=\Theta(n)\) không được nâng hai vế lên số mũ \(n\) rồi giữ nguyên kết luận, vì:

$$
\frac{(2n)^n}{n^n}=2^n
$$

không bị chặn bởi hằng số.

### 7.2. Đổi cơ số logarit

Với các cơ số cố định \(a,b>1\):

$$
\log_a n=\frac{\log_b n}{\log_b a}.
$$

Hệ số \(1/\log_b a\) dương và độc lập với \(n\), do đó:

$$
\log_a n=\Theta(\log_b n).
$$

Đây là lý do có thể bỏ cơ số trong nhiều phát biểu về bậc tăng trưởng logarit. Nếu cơ số thay đổi theo \(n\), lý do đó không còn đúng. Ví dụ \(\log_n n=1\) với \(n>1\).

### 7.3. Lấy logarit của hai hàm cùng bậc

Giả sử \(f(n)=\Theta(g(n))\), \(g(n)\to+\infty\), và dùng cơ số cố định \(a>1\). Khi \(n\) đủ lớn:

$$
c_1g(n)\le f(n)\le c_2g(n).
$$

Lấy logarit:

$$
\log_a g(n)+\log_a c_1
\le\log_a f(n)
\le\log_a g(n)+\log_a c_2.
$$

Hai số hạng \(\log_a c_1\), \(\log_a c_2\) là hằng số, còn \(\log_a g(n)\to+\infty\). Vì vậy:

$$
\log_a f(n)=\Theta(\log_a g(n)).
$$

Ví dụ:

$$
\log_2(7n^3+2n)=\Theta(\log n).
$$

Điều kiện tăng không giới hạn giúp tránh những tình huống logarit gần 0 hoặc đổi dấu. Không nên dùng quy tắc này mà bỏ qua miền xác định và hành vi của đối số.

Chiều ngược lại không đúng: \(\log(n^2)=2\log n=\Theta(\log n)\), nhưng \(n^2\) không thuộc \(\Theta(n)\).

### 7.4. Hàm mũ không giữ bậc khi thay số mũ bằng một hàm cùng Θ

Từ \(f=\Theta(g)\), nói chung không suy ra \(2^f=\Theta(2^g)\).

Ví dụ:

$$
f(n)=2n,\qquad g(n)=n.
$$

Dù \(f=\Theta(g)\), ta có:

$$
\frac{2^{f(n)}}{2^{g(n)}}=2^n\to+\infty.
$$

Một hệ số hằng trong số mũ có thể thay đổi bậc tăng trưởng của toàn bộ hàm.

Cũng vậy, không thể bỏ qua cơ số cố định của hàm mũ:

$$
\frac{3^n}{2^n}=\left(\frac32\right)^n\to+\infty.
$$

Vì thế \(3^n\) và \(2^n\) không cùng bậc \(\Theta\), dù cả hai đều là hàm mũ.

## 8. Phép trừ không có quy tắc “giữ số hạng lớn nhất” chung

Giả sử \(f=\Theta(g)\), \(h=\Theta(g)\). Hiệu \(f-h\) có thể có nhiều dạng:

| \(f(n)\) | \(h(n)\) | \(f(n)-h(n)\) |
| --- | --- | --- |
| \(2n^2\) | \(n^2\) | \(n^2\) |
| \(n^2+n\) | \(n^2\) | \(n\) |
| \(n^2+1\) | \(n^2\) | \(1\) |
| \(n^2\) | \(n^2\) | \(0\) |

Trong tất cả các dòng, hai hàm đem trừ đều có bậc \(n^2\), nhưng hiệu có thể giảm mạnh do triệt tiêu.

Nếu chỉ cần cận trên cho trị tuyệt đối, từ \(f=O(g)\), \(h=O(g)\) và \(f,h\ge0\) có thể suy ra:

$$
|f-h|\le f+h=O(g).
$$

Tuy nhiên, điều đó không cho một cận dưới tương ứng. Khi gặp phép trừ, nên rút gọn biểu thức chính xác trước, hoặc đánh giá mức chênh lệch bằng một lập luận riêng.

## 9. Hằng số có thể phụ thuộc vào đâu?

Trong định nghĩa \(O\), \(\Omega\), \(\Theta\), các hệ số chứng minh và ngưỡng phải độc lập với biến đang tiến tới vô hạn.

Chúng có thể phụ thuộc vào các yếu tố đã được giữ cố định, chẳng hạn một thuật toán cụ thể, một cấu hình cố định hoặc một tham số cố định. Nhưng nếu một yếu tố cũng là đầu vào có thể tăng, phải xem xét sự phụ thuộc ấy.

### 9.1. Một tham số cố định và một tham số đầu vào

Xét:

$$
T(n,k)=kn+k^2,\qquad n,k\ge1.
$$

Nếu giữ \(k\) là một số nguyên cố định và chỉ cho \(n\to\infty\), thì:

$$
T(n,k)=\Theta(n).
$$

Hệ số và ngưỡng chứng minh có thể phụ thuộc \(k\). Chẳng hạn:

$$
kn\le kn+k^2\le(k+k^2)n\qquad(n\ge1).
$$

Nếu \(k\) cũng là kích thước đầu vào, phát biểu \(\Theta(n)\) không còn đúng một cách đồng đều. Chọn \(k=n\), ta có \(T(n,n)=2n^2\).

Một biểu diễn giữ đủ hai tham số là:

$$
T(n,k)=\Theta(k(n+k)).
$$

Để viết cận nhiều biến, cần nói rõ miền các tham số và yêu cầu các hằng số độc lập với tất cả biến đầu vào được phép tăng.

### 9.2. Hệ số khác với số mũ

Một số cố định xuất hiện trong biểu thức không có nghĩa là có thể xóa nó ở mọi vị trí:

| Biểu thức | Vai trò của số cố định | Bậc tăng trưởng |
| --- | --- | --- |
| \(5n\) | Hệ số nhân | \(\Theta(n)\) |
| \(n+5\) | Số hạng cộng | \(\Theta(n)\) |
| \(n^5\) | Số mũ | \(\Theta(n^5)\) |
| \(5^n\) | Cơ số hàm mũ | Không thể đổi tùy ý thành \(2^n\) trong cận \(\Theta\) |
| \(\log_5 n\) | Cơ số logarit cố định lớn hơn 1 | \(\Theta(\log n)\) |

Quy tắc “bỏ hằng số” chỉ là cách nói ngắn cho những phép biến đổi đã có chứng minh, không phải quyền xóa mọi số không phụ thuộc \(n\).

### 9.3. Hằng số của mô hình tính toán

Khi tính một phép cộng hay nhân là \(O(1)\), ta đang dùng một giả thiết về kiểu dữ liệu hoặc mô hình tính toán. Với các số nguyên có số bit tăng không giới hạn, chi phí phép toán có thể phụ thuộc độ dài biểu diễn.

Do đó, trước khi coi một thao tác là hằng số, cần xác định những đối tượng mà nó xử lý có kích thước bị chặn hay có thể tăng theo đầu vào.

## 10. Cộng nhiều cận có số lượng hạng phụ thuộc n

Xét một họ hàm:

$$
f_i(n)=in.
$$

Với mỗi \(i\) cố định, ta có \(f_i(n)=O(n)\), nhưng hệ số chứng minh có thể là \(C_i=i\).

Nếu cộng từ \(i=1\) đến \(i=n\):

$$
\sum_{i=1}^{n}f_i(n)
=\sum_{i=1}^{n}in
=n\frac{n(n+1)}2
=\Theta(n^3).
$$

Không được lập luận “có \(n\) hạng, mỗi hạng \(O(n)\), nên tổng \(O(n^2)\)” trong tình huống này. Cận \(O(n)\) của từng hạng không dùng một hệ số chung độc lập với \(i\).

### Khi nào cách nhân số hạng với cận mỗi hạng là hợp lệ?

Nếu tồn tại cùng một \(C>0\), cùng một \(n_0\), sao cho:

$$
f_i(n)\le Cg(n)
\qquad\text{với mọi }n\ge n_0\text{ và mọi }1\le i\le n,
$$

thì:

$$
\sum_{i=1}^{n}f_i(n)\le nC g(n),
$$

nên tổng là \(O(ng(n))\).

Yêu cầu hệ số chung là điểm quan trọng. Đây cũng là lý do khi phân tích vòng lặp lồng nhau, cần kiểm tra cận chi phí bên trong có áp dụng đồng đều cho mọi lượt của vòng ngoài hay không.

## 11. Vì sao hằng số vẫn quan trọng trong thực tế?

Cận tiệm cận mô tả xu hướng khi kích thước tăng, còn thời gian hoặc số phép toán cụ thể vẫn phụ thuộc hệ số và số hạng phụ.

Giả sử hai cách giải có số phép toán theo mô hình:

$$
T_A(n)=100n,\qquad T_B(n)=n^2.
$$

| \(n\) | \(T_A(n)\) | \(T_B(n)\) |
| --- | --- | --- |
| 50 | 5000 | 2500 |
| 100 | 10000 | 10000 |
| 1000 | 100000 | 1000000 |

Cách \(A\) có bậc tăng trưởng tốt hơn, nhưng ở \(n=50\), cách \(B\) dùng ít phép toán hơn theo các công thức đã cho. Điểm giao ở đây là \(n=100\).

### 11.1. Hệ số c và ngưỡng n₀ có thể đổi cho nhau

Với:

$$
T(n)=10n+1000,
$$

ta có thể chứng minh \(T=O(n)\) bằng nhiều cặp hằng số:

- Chọn \(C=1010\), \(n_0=1\), vì \(1000\le1000n\) với \(n\ge1\).
- Chọn \(C=20\), \(n_0=100\), vì \(1000\le10n\) với \(n\ge100\).

Định nghĩa chỉ yêu cầu một cặp tồn tại. Nó không đưa ra duy nhất một hệ số hoặc một ngưỡng tối ưu.

### 11.2. Một cận trên không đủ để so sánh tốc độ thực tế

Nếu chỉ biết thuật toán \(A\) có cận \(O(n^2)\), thuật toán \(B\) có cận \(O(n)\), ta chưa biết hàm thực tế của \(A\) có thực sự bậc hai hay chỉ được mô tả bằng một cận trên lỏng.

Để so sánh xu hướng chính xác hơn, cần cận chặt hoặc thông tin chi tiết về chi phí. Để chọn cách triển khai cho một miền đầu vào hữu hạn, còn cần xem các hệ số, bộ nhớ và đặc điểm thực thi trong miền đó.

## 12. Ví dụ rút gọn tổng hợp

Xét biểu thức chi phí:

$$
T(n)=5n+12+
\frac{(3n^2+4n)(2\log_2 n+9)}{n+1},
\qquad n\ge2.
$$

Ta phân tích từng phần:

1. \(3n^2+4n=\Theta(n^2)\), vì số hạng tuyến tính bị chặn bởi một hằng số nhân \(n^2\).
2. \(2\log_2 n+9=\Theta(\log n)\), vì \(\log_2 n\ge1\) trên miền này.
3. \(n+1=\Theta(n)\), và mẫu dương.

Dùng quy tắc tích và thương:

$$
\frac{(3n^2+4n)(2\log_2 n+9)}{n+1}
=\Theta(n\log n).
$$

Phần còn lại \(5n+12=\Theta(n)\). Vì \(n=O(n\log n)\) với \(n\ge2\), quy tắc cộng cho:

$$
\boxed{T(n)=\Theta(n\log n)}.
$$

Nếu đây là mô hình thời gian thuật toán, kết luận còn dựa trên việc công thức đã đo đủ công việc cần tính và dùng nhất quán một mô hình chi phí.

## 13. Bài tập tự kiểm tra

### Bài 1 — Tổng và tích

Rút gọn về cận \(\Theta\), với \(n\ge2\):

$$
A(n)=(4n^2+7n+3)(6\log_2 n+8)+100n.
$$

### Bài 2 — Thương

Tìm cận chặt của:

$$
B(n)=\frac{5n^3+2n^2+1}{n^2+4n+10}.
$$

Nêu điều kiện giúp phép chia các cận hợp lệ.

### Bài 3 — Triệt tiêu

Rút gọn chính xác trước khi xác định bậc:

$$
C(n)=(7n^3+4n^2+n)-(7n^3+4n^2).
$$

### Bài 4 — Hằng số chứng minh

Với \(T(n)=20n+400\), hãy tìm một cặp \((C,n_0)\) chứng minh \(T=O(n)\), đồng thời nêu một cận dưới để kết luận \(\Theta(n)\).

### Bài 5 — Tham số

Cho \(T(n,k)=nk+k^2\). Vì sao có thể viết \(\Theta(n)\) khi \(k\ge1\) cố định, nhưng không thể dùng kết luận đó đồng đều khi \(k\) là một đầu vào tùy ý?

### Bài 6 — Hàm mũ

Đúng hay sai: từ \(f(n)=\Theta(n)\), luôn suy ra \(2^{f(n)}=\Theta(2^n)\)? Cho một ví dụ chứng minh câu trả lời.

### Bài 7 — Tổng nhiều hạng

Với \(f_i(n)=in\), tại sao từng \(f_i\) có cận \(O(n)\) khi \(i\) cố định, nhưng \(\sum_{i=1}^{n}f_i(n)\) không có cận \(O(n^2)\)?

### Bài 8 — Logarit và lũy thừa

Tìm cận chặt cho hai biểu thức:

$$
D(n)=\log_2(n^5+3n),
\qquad
E(n)=2^{\log_2(n^5+3n)}.
$$

### Gợi ý và đáp án

**Bài 1.** Hai thừa số lần lượt có bậc \(n^2\) và \(\log n\); tích có bậc \(n^2\log n\). Số hạng \(100n\) bị chi phối, nên:

$$
A(n)=\Theta(n^2\log n).
$$

**Bài 2.** Tử có bậc \(n^3\), mẫu có bậc \(n^2\), mẫu dương. Vì có cận hai phía cho cả tử lẫn mẫu:

$$
B(n)=\Theta(n).
$$

**Bài 3.** Các số hạng bậc ba và bậc hai triệt tiêu hoàn toàn:

$$
C(n)=n=\Theta(n).
$$

Không thể lấy bậc của hai biểu thức ban đầu rồi giữ nguyên cho hiệu.

**Bài 4.** Với \(n\ge20\), \(400\le20n\), nên:

$$
20n\le T(n)\le40n.
$$

Chọn cận trên \(C=40\), \(n_0=20\). Cận dưới có thể chọn \(c=20\), nên \(T=\Theta(n)\).

**Bài 5.** Khi \(k\) cố định, các hệ số trong \(kn+k^2\) không đổi theo \(n\), và \(kn\le T(n,k)\le(k+k^2)n\). Nếu cho \(k=n\), chi phí trở thành \(2n^2\), không còn bậc tuyến tính theo \(n\). Cận hai tham số phải giữ sự phụ thuộc vào \(k\).

**Bài 6.** Sai. Chọn \(f(n)=2n\). Khi đó \(f=\Theta(n)\), nhưng \(2^{f(n)}/2^n=2^n\to+\infty\).

**Bài 7.** Cận của từng hạng dùng hệ số \(i\), không có một hệ số chung cho mọi \(1\le i\le n\). Tính trực tiếp:

$$
\sum_{i=1}^{n}in=n\frac{n(n+1)}2=\Theta(n^3).
$$

**Bài 8.** Vì \(n^5+3n=\Theta(n^5)\) và tăng không giới hạn:

$$
D(n)=\Theta(\log n).
$$

Với biểu thức thứ hai, dùng đẳng thức ngược của logarit và lũy thừa:

$$
E(n)=n^5+3n=\Theta(n^5).
$$

Không nên chỉ thay \(D(n)\) bằng một ký hiệu \(\Theta(\log n)\) rồi tùy ý suy ra giá trị của hàm mũ; đẳng thức chính xác cho kết luận rõ ràng hơn.

## 14. Những ý chính cần nhớ

- Các quy tắc biến đổi cận xuất phát từ bất đẳng thức áp dụng sau một ngưỡng chung.
- Tổng các hàm không âm được chi phối bởi số hạng lớn nhất khi số lượng hạng cố định; tích kết hợp các cận cùng phía.
- Cận trên của một thương cần cận trên của tử và cận dưới của mẫu. Có cận \(\Theta\) cho cả hai thì có thể chia bậc khi mẫu dương.
- Phép trừ có thể làm triệt tiêu các số hạng trội. Hãy rút gọn hoặc đánh giá chênh lệch trước khi kết luận.
- Hệ số nhân cố định được hấp thụ, còn số mũ và cơ số hàm mũ có thể quyết định bậc tăng trưởng.
- Hằng số chứng minh phải độc lập với mọi biến đầu vào đang được xét. Khi số lượng hạng hoặc tham số tăng theo \(n\), cần kiểm tra cận có áp dụng đồng đều hay không.
- Bậc tăng trưởng và chi phí cụ thể trả lời hai câu hỏi khác nhau; hệ số và ngưỡng vẫn có ý nghĩa khi lựa chọn cách triển khai.