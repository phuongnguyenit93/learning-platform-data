# Phương trình đặc trưng và nghiệm phân biệt

Nhiều dãy số trong khoa học máy tính được xác định bằng một quan hệ giữa giá trị hiện tại và vài giá trị trước đó. Chẳng hạn:

$$
a_n=5a_{n-1}-6a_{n-2}.
$$

Khai triển trực tiếp có thể giúp tính từng phần tử, nhưng chưa cho thấy rõ dạng của \(a_n\). Phương trình đặc trưng biến bài toán tìm dãy số thành bài toán tìm nghiệm của một đa thức. Khi các nghiệm đặc trưng phân biệt, nghiệm tổng quát của truy hồi là một tổ hợp tuyến tính của các dãy lũy thừa.

Phương pháp này kết nối truy hồi với đại số, tính tuyến tính, điều kiện đầu và chứng minh tính duy nhất. Nó cũng giúp phân tích tăng trưởng của các dãy xuất hiện trong đếm tổ hợp và mô hình hóa thuật toán.

Sau bài học này, bạn có thể:

- Nhận biết truy hồi tuyến tính thuần nhất có hệ số hằng.
- Lập đúng phương trình đặc trưng, đặc biệt là dấu của các hệ số.
- Viết nghiệm tổng quát khi các nghiệm đặc trưng phân biệt.
- Dùng điều kiện đầu để tìm các hệ số và kiểm tra nghiệm.
- Phân biệt nghiệm thực, nghiệm âm, cặp nghiệm phức liên hợp và trường hợp nghiệm lặp nằm ngoài công thức đang học.

## 1. Loại truy hồi mà phương pháp áp dụng trực tiếp

Xét truy hồi bậc \(k\):

$$
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k},
\qquad n\ge k,
$$

cùng các điều kiện đầu:

$$
a_0,a_1,\ldots,a_{k-1}.
$$

Trong bài này, các hệ số \(c_1,\ldots,c_k\) là hằng số thực và \(c_k\ne0\). Điều kiện cuối bảo đảm biểu thức có bậc truy hồi đang xét và đa thức đặc trưng không có nghiệm 0.

Ba từ mô tả dạng truy hồi này có ý nghĩa cụ thể:

- **Tuyến tính:** các giá trị trước xuất hiện ở bậc nhất, không nhân với nhau.
- **Thuần nhất:** không có số hạng độc lập bổ sung như \(+1\), \(+n\) hoặc \(+2^n\).
- **Hệ số hằng:** các hệ số không phụ thuộc \(n\).

| Truy hồi | Áp dụng trực tiếp công thức của bài? | Lý do |
| --- | --- | --- |
| \(a_n=5a_{n-1}-6a_{n-2}\) | Có, nếu nghiệm đặc trưng phân biệt | Tuyến tính, thuần nhất, hệ số hằng |
| \(a_n=a_{n-1}+a_{n-2}\) | Có | Cùng dạng chuẩn |
| \(a_n=2a_{n-1}+1\) | Chưa đủ chỉ dùng nghiệm thuần nhất | Có số hạng độc lập \(+1\) |
| \(a_n=na_{n-1}\) | Không trực tiếp | Hệ số phụ thuộc \(n\) |
| \(a_n=(a_{n-1})^2\) | Không | Không tuyến tính |
| \(T(n)=2T(n/2)+n\) | Không trực tiếp theo chỉ số \(n\) | Đối số giảm theo phép chia, không phải các độ lệch cố định |

Một số truy hồi ngoài dạng chuẩn có thể được biến đổi hoặc cần thêm phương pháp tìm nghiệm riêng. Trước khi lập đa thức, phải xác định đúng cấu trúc của bài toán.

## 2. Vì sao thử nghiệm có dạng rⁿ?

Bắt đầu với truy hồi bậc hai:

$$
a_n=pa_{n-1}+qa_{n-2},\qquad q\ne0.
$$

Ta thử một dãy dạng:

$$
a_n=r^n.
$$

Lý do là dịch chỉ số của một dãy lũy thừa chỉ thay đổi bởi hệ số nhân: \(r^{n-1}\), \(r^{n-2}\) vẫn liên hệ đơn giản với \(r^n\).

Thế vào truy hồi:

$$
r^n=pr^{n-1}+qr^{n-2}.
$$

Với \(r\ne0\), chia hai vế cho \(r^{n-2}\):

$$
r^2=pr+q.
$$

Chuyển tất cả sang một vế:

$$
\boxed{r^2-pr-q=0}.
$$

Đây là **phương trình đặc trưng**. Mỗi nghiệm \(r\) của phương trình tạo ra một nghiệm dãy \(r^n\) của truy hồi.

Điều kiện \(q\ne0\) khiến hằng số của đa thức là \(-q\ne0\), nên không có nghiệm \(r=0\). Phép chia ở trên vì vậy hợp lệ với các nghiệm đặc trưng của trường hợp đang xét.

### Ví dụ về dấu

Cho:

$$
a_n=5a_{n-1}-6a_{n-2}.
$$

Ở đây \(p=5\), \(q=-6\), nên:

$$
r^2-5r-(-6)=r^2-5r+6=0.
$$

Phân tích:

$$
(r-2)(r-3)=0.
$$

Hai nghiệm là 2 và 3. Dấu trước số 6 trong đa thức là dấu cộng, dù số hạng tương ứng trong truy hồi mang dấu trừ.

## 3. Tính tuyến tính tạo ra tổ hợp các nghiệm

Nếu hai dãy \(u_n\), \(v_n\) cùng thỏa:

$$
a_n=pa_{n-1}+qa_{n-2},
$$

thì với các hằng số \(A,B\), dãy:

$$
w_n=Au_n+Bv_n
$$

cũng thỏa truy hồi. Thật vậy:

$$
\begin{aligned}
pw_{n-1}+qw_{n-2}
&=A(pu_{n-1}+qu_{n-2})
+B(pv_{n-1}+qv_{n-2})\\
&=Au_n+Bv_n\\
&=w_n.
\end{aligned}
$$

Do đó, nếu phương trình đặc trưng có hai nghiệm phân biệt \(r_1,r_2\), ta có họ nghiệm:

$$
\boxed{a_n=Ar_1^n+Br_2^n}.
$$

Các hệ số \(A,B\) được xác định bởi điều kiện đầu, không phải là các giá trị tự chọn sau khi điều kiện đầu đã được cho.

### 3.1. Vì sao đây là nghiệm tổng quát?

Với \(a_0=u\), \(a_1=v\), thay \(n=0,1\) vào công thức:

$$
A+B=u,
$$

$$
r_1A+r_2B=v.
$$

Vì \(r_1\ne r_2\), hệ có nghiệm duy nhất:

$$
A=\frac{v-r_2u}{r_1-r_2},
\qquad
B=\frac{r_1u-v}{r_1-r_2}.
$$

Như vậy, với bất kỳ hai điều kiện đầu nào, ta đều tìm được một dãy trong họ trên thỏa chúng.

Mặt khác, hai giá trị đầu cùng truy hồi xác định toàn bộ dãy theo từng bước: biết \(a_0,a_1\) thì biết \(a_2\), rồi \(a_3\), và cứ tiếp tục. Hai dãy có cùng điều kiện đầu và cùng truy hồi phải bằng nhau tại mọi chỉ số, điều có thể chứng minh bằng quy nạp.

Vì vậy, họ \(Ar_1^n+Br_2^n\) bao phủ toàn bộ nghiệm, không chỉ tạo ra một số nghiệm riêng lẻ.

## 4. Ví dụ đầy đủ với hai nghiệm thực phân biệt

Giải:

$$
a_0=1,\qquad a_1=4,
$$

$$
a_n=5a_{n-1}-6a_{n-2}\qquad(n\ge2).
$$

### Bước 1 — Lập phương trình đặc trưng

$$
r^2-5r+6=0
\quad\Longleftrightarrow\quad
(r-3)(r-2)=0.
$$

Hai nghiệm phân biệt là \(r_1=3\), \(r_2=2\).

### Bước 2 — Viết nghiệm tổng quát

$$
a_n=A3^n+B2^n.
$$

### Bước 3 — Dùng điều kiện đầu

Từ \(a_0=1\), \(a_1=4\):

$$
\begin{cases}
A+B=1,\\
3A+2B=4.
\end{cases}
$$

Lấy phương trình thứ hai trừ hai lần phương trình thứ nhất, được \(A=2\). Khi đó \(B=-1\).

Vậy:

$$
\boxed{a_n=2\cdot3^n-2^n}.
$$

### Bước 4 — Kiểm tra điều kiện đầu

$$
a_0=2-1=1,
$$

$$
a_1=6-2=4.
$$

### Bước 5 — Kiểm tra truy hồi

Với \(n\ge2\):

$$
\begin{aligned}
5a_{n-1}-6a_{n-2}
&=5\bigl(2\cdot3^{n-1}-2^{n-1}\bigr)
-6\bigl(2\cdot3^{n-2}-2^{n-2}\bigr)\\
&=2\cdot3^{n-2}(15-6)
-2^{n-2}(10-6)\\
&=2\cdot3^n-2^n\\
&=a_n.
\end{aligned}
$$

Công thức thỏa cả hai phần của bài toán, nên tính duy nhất cho phép kết luận đây là dãy cần tìm.

## 5. Nghiệm âm: dao động dấu là một phần của nghiệm

Xét:

$$
a_0=0,\qquad a_1=3,
$$

$$
a_n=a_{n-1}+2a_{n-2}\qquad(n\ge2).
$$

Phương trình đặc trưng:

$$
r^2-r-2=(r-2)(r+1)=0.
$$

Hai nghiệm là 2 và \(-1\). Do đó:

$$
a_n=A2^n+B(-1)^n.
$$

Điều kiện đầu cho:

$$
A+B=0,\qquad2A-B=3.
$$

Suy ra \(A=1\), \(B=-1\), nên:

$$
a_n=2^n-(-1)^n.
$$

Một vài giá trị đầu là:

| \(n\) | 0 | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- | --- |
| \(a_n\) | 0 | 3 | 3 | 9 | 15 |

Thành phần \((-1)^n\) luân phiên dấu giữa các chỉ số chẵn và lẻ. Không được tự thay nghiệm âm bằng trị tuyệt đối của nó: \((-1)^n\) và \(1^n\) là hai dãy khác nhau.

Trong ví dụ này, thành phần \(2^n\) chi phối khi \(n\) lớn, còn dao động có độ lớn không quá 1. Vì thế \(a_n=\Theta(2^n)\) trên phần đuôi dương của dãy.

## 6. Fibonacci: nghiệm phân biệt không nhất thiết là số nguyên

Dãy Fibonacci được xác định bởi:

$$
F_0=0,\qquad F_1=1,
$$

$$
F_n=F_{n-1}+F_{n-2}\qquad(n\ge2).
$$

Phương trình đặc trưng:

$$
r^2-r-1=0.
$$

Hai nghiệm là:

$$
\varphi=\frac{1+\sqrt5}{2},
\qquad
\psi=\frac{1-\sqrt5}{2}.
$$

Chúng phân biệt, nên:

$$
F_n=A\varphi^n+B\psi^n.
$$

Từ \(F_0=0\), ta có \(B=-A\). Từ \(F_1=1\):

$$
A(\varphi-\psi)=1.
$$

Vì \(\varphi-\psi=\sqrt5\):

$$
\boxed{F_n=\frac{\varphi^n-\psi^n}{\sqrt5}}.
$$

Dù công thức chứa số vô tỉ, kết quả là số nguyên với mọi \(n\ge0\), vì nó thỏa đúng truy hồi và các điều kiện đầu nguyên đã xác định duy nhất dãy Fibonacci.

### 6.1. Tăng trưởng của dãy

Ta có \(\varphi>1\), \(|\psi|<1\). Do đó:

$$
\frac{F_n}{\varphi^n}
=\frac1{\sqrt5}
\left(1-\left(\frac\psi\varphi\right)^n\right)
\longrightarrow\frac1{\sqrt5}>0.
$$

Suy ra:

$$
F_n=\Theta(\varphi^n).
$$

Đây là tăng trưởng của **giá trị dãy**. Thời gian của một chương trình tính Fibonacci còn phụ thuộc thuật toán và mô hình số học: tính bằng truy hồi có lưu kết quả khác với gọi đệ quy lặp lại cùng bài toán con.

### 6.2. Công thức đúng về toán học không tự bảo đảm tính số chính xác

Nếu dùng số thực dấu phẩy động để tính các lũy thừa vô tỉ rồi làm tròn, sai số có thể ảnh hưởng kết quả ở chỉ số lớn. Khi cần kết quả nguyên chính xác, có thể tính bằng truy hồi hoặc phương pháp số nguyên phù hợp.

Công thức đóng đặc biệt hữu ích cho suy luận và phân tích tăng trưởng; cách triển khai vẫn cần xét kiểu dữ liệu và độ chính xác.

## 7. Tổng quát lên truy hồi bậc k

Với:

$$
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k},
$$

thử \(a_n=r^n\) rồi chia cho \(r^{n-k}\), ta được:

$$
\boxed{
P(r)=r^k-c_1r^{k-1}-c_2r^{k-2}-\cdots-c_k=0
}.
$$

Giả sử đa thức có \(k\) nghiệm đôi một phân biệt \(r_1,\ldots,r_k\), có thể xét trong tập số phức. Khi đó nghiệm tổng quát là:

$$
\boxed{
a_n=A_1r_1^n+A_2r_2^n+\cdots+A_kr_k^n
}.
$$

Các hệ số được xác định bằng \(k\) điều kiện đầu:

$$
\begin{cases}
A_1+A_2+\cdots+A_k=a_0,\\
A_1r_1+A_2r_2+\cdots+A_kr_k=a_1,\\
\cdots\\
A_1r_1^{k-1}+\cdots+A_kr_k^{k-1}=a_{k-1}.
\end{cases}
$$

Mỗi dãy \(r_i^n\) thỏa truy hồi; tính tuyến tính cho biết mọi tổ hợp trên cũng thỏa. Điểm còn lại là hệ điều kiện đầu có giải duy nhất hay không.

Ma trận hệ số của hệ này là ma trận Vandermonde. Định thức của nó bằng:

$$
\prod_{1\le i<j\le k}(r_j-r_i).
$$

Vì các nghiệm đôi một phân biệt, mọi thừa số đều khác 0, nên định thức khác 0 và hệ có nghiệm duy nhất. Kết hợp với tính duy nhất của dãy từ điều kiện đầu, ta thu được nghiệm tổng quát.

Nếu chưa học định thức, bạn vẫn có thể giải từng bài bằng hệ phương trình điều kiện đầu. Công thức định thức giải thích vì sao sự phân biệt của các nghiệm bảo đảm có đủ các thành phần độc lập để khớp mọi điều kiện đầu.

### Ví dụ bậc ba

Giải:

$$
a_n=6a_{n-1}-11a_{n-2}+6a_{n-3}\qquad(n\ge3),
$$

$$
a_0=3,\qquad a_1=6,\qquad a_2=14.
$$

Đa thức đặc trưng:

$$
r^3-6r^2+11r-6
=(r-1)(r-2)(r-3).
$$

Do đó:

$$
a_n=A+B2^n+C3^n.
$$

Hệ điều kiện đầu:

$$
\begin{cases}
A+B+C=3,\\
A+2B+3C=6,\\
A+4B+9C=14.
\end{cases}
$$

Lấy dòng hai trừ dòng một: \(B+2C=3\). Lấy dòng ba trừ dòng hai: \(2B+6C=8\). Suy ra \(C=1\), rồi \(B=1\), \(A=1\).

Nghiệm là:

$$
a_n=1+2^n+3^n.
$$

Kiểm tra thêm một giá trị: công thức cho \(a_3=36\); truy hồi cũng cho \(6\cdot14-11\cdot6+6\cdot3=36\).

## 8. Nghiệm phức phân biệt và dãy số thực

Với hệ số thực, các nghiệm phức không thực của đa thức xuất hiện thành cặp liên hợp. Một cặp có thể viết:

$$
r_1=\rho(\cos\theta+i\sin\theta),
\qquad
r_2=\rho(\cos\theta-i\sin\theta),
$$

với \(\rho>0\), \(0<\theta<\pi\).

Khi điều kiện đầu là số thực, tổ hợp của cặp nghiệm có thể được viết hoàn toàn bằng số thực:

$$
\rho^n\bigl(C\cos(n\theta)+D\sin(n\theta)\bigr),
$$

trong đó \(C,D\) là hằng số thực. Dạng này xuất phát từ công thức lũy thừa của số phức và việc ghép hai thành phần liên hợp.

### Ví dụ tuần hoàn

Xét:

$$
a_0=1,\qquad a_1=0,\qquad a_n=-a_{n-2}.
$$

Đa thức đặc trưng:

$$
r^2+1=0,
$$

có hai nghiệm phân biệt \(i\), \(-i\), tương ứng \(\rho=1\), \(\theta=\pi/2\).

Dạng thực là:

$$
a_n=C\cos\frac{n\pi}{2}+D\sin\frac{n\pi}{2}.
$$

Điều kiện đầu cho \(C=1\), \(D=0\), nên:

$$
a_n=\cos\frac{n\pi}{2}.
$$

Dãy thu được:

```text
1, 0, -1, 0, 1, 0, -1, 0, ...
```

Nếu chỉ làm việc trong tập số thực, có thể nói đa thức không có nghiệm thực. Nhưng không được từ đó kết luận truy hồi không có nghiệm dãy thực. Các cặp nghiệm phức vẫn tạo ra những dãy thực như ví dụ này.

## 9. Đọc tăng trưởng từ nghiệm đặc trưng

Sau khi tìm được:

$$
a_n=\sum_{i=1}^{k}A_ir_i^n,
$$

cần xét cả nghiệm \(r_i\) và hệ số \(A_i\).

### 9.1. Trường hợp một nghiệm trội dương thực sự xuất hiện

Giả sử có \(r_*>0\) sao cho:

- Hệ số tương ứng \(A_*>0\).
- Mọi thành phần còn lại có nghiệm với trị tuyệt đối nhỏ hơn \(r_*\).

Khi đó:

$$
\frac{a_n}{r_*^n}
=A_*+\sum_{i\ne *}A_i\left(\frac{r_i}{r_*}\right)^n
\longrightarrow A_*>0.
$$

Vì vậy dãy dương từ một ngưỡng trở đi và:

$$
a_n=\Theta(r_*^n).
$$

Đây là trường hợp của Fibonacci và dãy \(2\cdot3^n-2^n\).

### 9.2. Nghiệm có trị tuyệt đối lớn nhất có thể bị loại bởi điều kiện đầu

Xét lại:

$$
a_n=5a_{n-1}-6a_{n-2},
$$

nhưng cho \(a_0=1\), \(a_1=2\). Nghiệm tổng quát vẫn là \(A3^n+B2^n\), nhưng điều kiện đầu cho \(A=0\), \(B=1\).

Khi đó:

$$
a_n=2^n,
$$

không phải \(\Theta(3^n)\). Chỉ nhìn nghiệm lớn nhất của đa thức mà chưa giải điều kiện đầu có thể dẫn đến kết luận tăng trưởng sai.

### 9.3. Các nghiệm cùng trị tuyệt đối có thể triệt tiêu trên một dãy con

Xét:

$$
a_0=1,\qquad a_1=0,\qquad a_n=4a_{n-2}.
$$

Đa thức \(r^2-4=0\) có hai nghiệm 2 và \(-2\). Điều kiện đầu cho:

$$
a_n=\frac{2^n+(-2)^n}{2}.
$$

Vì vậy:

$$
a_n=
\begin{cases}
2^n, & n\text{ chẵn},\\
0, & n\text{ lẻ}.
\end{cases}
$$

Dãy có cận trên \(O(2^n)\), nhưng không có cận dưới \(\Omega(2^n)\) trên toàn bộ các số nguyên đủ lớn vì nó bằng 0 tại mọi chỉ số lẻ.

Với dãy đổi dấu, cũng cần nói rõ đang đánh giá giá trị có dấu hay độ lớn \(|a_n|\). Các cận dùng cho chi phí không âm không được áp dụng tùy ý lên một dãy âm dương luân phiên.

## 10. Ranh giới của công thức nghiệm phân biệt

Nếu đa thức có nghiệm lặp, công thức “mỗi nghiệm một thành phần \(Ar^n\)” chưa tạo đủ nghiệm độc lập.

Ví dụ:

$$
a_n=2a_{n-1}-a_{n-2}
$$

có đa thức:

$$
r^2-2r+1=(r-1)^2.
$$

Viết \(A1^n+B1^n\) chỉ tạo ra một dãy hằng \(A+B\). Nó không thể thỏa \(a_0=0\), \(a_1=1\).

Trong khi đó, dãy \(a_n=n\) thỏa cả hai điều kiện đầu và truy hồi:

$$
2(n-1)-(n-2)=n.
$$

Nghiệm lặp cần thêm các thành phần có hệ số đa thức theo \(n\), chẳng hạn \(nr^n\) trong trường hợp bội hai. Công thức tổng quát cho nghiệm lặp cần được xử lý riêng; không thể dùng trực tiếp các công thức chia cho \(r_1-r_2\) khi hai nghiệm bằng nhau.

## 11. Quy trình giải một bài cụ thể

1. Viết truy hồi về dạng tuyến tính thuần nhất hệ số hằng và ghi miền \(n\).
2. Xác định bậc, số điều kiện đầu và đa thức đặc trưng.
3. Giải đa thức, kiểm tra các nghiệm có phân biệt hay không.
4. Với các nghiệm phân biệt, viết tổng \(\sum A_ir_i^n\).
5. Thay đúng các chỉ số điều kiện đầu để lập hệ phương trình.
6. Giải các hệ số rồi kiểm tra điều kiện đầu và truy hồi.
7. Nếu cần phân tích tăng trưởng, xét các hệ số thực sự khác 0, trị tuyệt đối của nghiệm và khả năng dao động hoặc triệt tiêu.

| Lỗi thường gặp | Hậu quả | Cách tránh |
| --- | --- | --- |
| Giữ nguyên dấu hệ số khi chuyển sang đa thức | Sai nghiệm đặc trưng | Thế \(r^n\) và chuyển vế rõ ràng |
| Dùng điều kiện \(a_1,a_2\) như thể đó là \(a_0,a_1\) | Sai hệ số của nghiệm | Ghi chỉ số trước khi thế |
| Quên một thành phần nghiệm | Không đủ khả năng khớp điều kiện đầu | Đếm đủ \(k\) nghiệm phân biệt của đa thức bậc \(k\) |
| Bỏ dấu âm của nghiệm | Mất dao động theo chẵn lẻ | Giữ nguyên \(r_i^n\) |
| Dùng công thức nghiệm phân biệt cho nghiệm lặp | Chia cho 0 hoặc thiếu nghiệm | Kiểm tra bội của nghiệm trước |
| Chỉ kiểm tra vài số đầu rồi kết luận | Chưa bảo đảm toàn bộ dãy | Kiểm tra truy hồi và dùng tính duy nhất |
| Kết luận bậc từ nghiệm lớn nhất ngay lập tức | Bỏ qua hệ số 0 hoặc triệt tiêu | Giải điều kiện đầu trước khi xét tăng trưởng |

## 12. Bài tập tự kiểm tra

### Bài 1 — Hai nghiệm thực

Giải:

$$
a_n=4a_{n-1}-3a_{n-2},\qquad
 a_0=2,\ a_1=4.
$$

### Bài 2 — Nghiệm âm

Giải:

$$
a_n=3a_{n-1}+4a_{n-2},\qquad
 a_0=1,\ a_1=2.
$$

### Bài 3 — Cùng đa thức Fibonacci, khác điều kiện đầu

Cho:

$$
L_n=L_{n-1}+L_{n-2},\qquad L_0=2,\ L_1=1.
$$

Biểu diễn \(L_n\) theo hai nghiệm \(\varphi,\psi\) của \(r^2-r-1=0\).

### Bài 4 — Nghiệm trội có xuất hiện không?

Cho:

$$
a_n=6a_{n-1}-8a_{n-2},\qquad a_0=1,\ a_1=2.
$$

Tìm nghiệm chính xác và giải thích vì sao không thể kết luận ngay \(\Theta(4^n)\).

### Bài 5 — Dãy tuần hoàn

Giải:

$$
a_n=-a_{n-2},\qquad a_0=0,\ a_1=1.
$$

Viết nghiệm bằng hàm lượng giác thực.

### Bài 6 — Nhận biết nghiệm lặp

Với truy hồi \(a_n=6a_{n-1}-9a_{n-2}\), phương trình đặc trưng có hai nghiệm phân biệt không? Có thể dùng trực tiếp dạng \(A r_1^n+B r_2^n\) với hai thành phần độc lập như trong bài không?

### Bài 7 — Tính tuyến tính

Giả sử \(u_n\), \(v_n\) cùng thỏa \(a_n=2a_{n-1}+3a_{n-2}\). Hãy chứng minh \(w_n=7u_n-2v_n\) cũng thỏa truy hồi.

### Gợi ý và đáp án

**Bài 1.** Đa thức \(r^2-4r+3=(r-1)(r-3)\). Viết \(a_n=A+B3^n\). Điều kiện đầu cho \(A+B=2\), \(A+3B=4\), nên \(A=B=1\):

$$
a_n=1+3^n.
$$

**Bài 2.** Đa thức \(r^2-3r-4=(r-4)(r+1)\). Viết \(a_n=A4^n+B(-1)^n\). Từ \(A+B=1\), \(4A-B=2\), được \(A=3/5\), \(B=2/5\):

$$
a_n=\frac{3\cdot4^n+2(-1)^n}{5}.
$$

**Bài 3.** Đặt \(L_n=A\varphi^n+B\psi^n\). Ta có \(A+B=2\), \(A\varphi+B\psi=1\). Vì \(\varphi+\psi=1\), hệ có nghiệm \(A=B=1\), nên:

$$
L_n=\varphi^n+\psi^n.
$$

**Bài 4.** Đa thức \(r^2-6r+8=(r-4)(r-2)\). Viết \(a_n=A4^n+B2^n\). Điều kiện đầu cho \(A+B=1\), \(4A+2B=2\), nên \(A=0\), \(B=1\). Vậy \(a_n=2^n\). Nghiệm 4 của đa thức không đóng góp do hệ số tương ứng bằng 0.

**Bài 5.** Các nghiệm đặc trưng là \(\pm i\). Dạng thực là \(C\cos(n\pi/2)+D\sin(n\pi/2)\). Điều kiện đầu cho \(C=0\), \(D=1\), nên:

$$
a_n=\sin\frac{n\pi}{2}.
$$

**Bài 6.** Đa thức \(r^2-6r+9=(r-3)^2\) có nghiệm 3 bội hai. Hai thành phần \(A3^n\), \(B3^n\) không độc lập; cần công thức cho nghiệm lặp với thành phần bổ sung dạng \(n3^n\).

**Bài 7.** Thay \(w\) vào vế phải:

$$
\begin{aligned}
2w_{n-1}+3w_{n-2}
&=7(2u_{n-1}+3u_{n-2})
-2(2v_{n-1}+3v_{n-2})\\
&=7u_n-2v_n=w_n.
\end{aligned}
$$

## 13. Những ý chính cần nhớ

- Với truy hồi tuyến tính thuần nhất hệ số hằng, phép thử \(a_n=r^n\) tạo ra đa thức đặc trưng.
- Đa thức \(r^k-c_1r^{k-1}-\cdots-c_k\) có \(k\) nghiệm phân biệt thì nghiệm tổng quát là \(\sum_{i=1}^{k}A_ir_i^n\).
- Các hệ số được xác định bởi điều kiện đầu. Tính tuyến tính và tính duy nhất giải thích vì sao công thức bao phủ toàn bộ nghiệm.
- Nghiệm âm tạo dao động dấu; cặp nghiệm phức liên hợp có thể biểu diễn bằng các hàm sin và cos thực.
- Phân tích tăng trưởng phải xét hệ số khác 0 và khả năng triệt tiêu, thay vì chỉ nhìn nghiệm có trị tuyệt đối lớn nhất.
- Nghiệm lặp hoặc truy hồi ngoài dạng thuần nhất hệ số hằng cần công thức hay phương pháp bổ sung.