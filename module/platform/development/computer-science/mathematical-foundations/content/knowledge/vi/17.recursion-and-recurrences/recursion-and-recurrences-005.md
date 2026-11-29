# Truy hồi tuyến tính thuần nhất với hệ số hằng

## 1. Một họ truy hồi có phương pháp giải thống nhất

Xét dãy được xác định bởi:

\[
a_n=5a_{n-1}-6a_{n-2}\quad(n\ge2),
\qquad a_0=2,\quad a_1=5.
\]

Tính lần lượt cho ta \(2,5,13,35,97,\ldots\). Ta muốn tìm công thức trực tiếp cho \(a_n\), đồng thời giải thích vì sao công thức đó đúng với mọi chỉ số.

Quan hệ này thuộc một họ đặc biệt: **truy hồi tuyến tính thuần nhất với hệ số hằng**. Phương pháp chủ đạo là biến việc tìm dãy thành việc tìm nghiệm của một đa thức, gọi là **phương trình đặc trưng**. Từ các nghiệm đa thức, ta xây dựng dạng nghiệm của dãy rồi dùng điều kiện đầu để xác định các hệ số còn lại.

Trong bài, dãy bắt đầu tại \(n=0\), các chỉ số là số nguyên không âm và các điều kiện đầu được xem là một phần của bài toán. Hệ số truy hồi ban đầu có thể là số thực; khi cần, ta xét số phức để mô tả đầy đủ các nghiệm của đa thức.

## 2. Đọc đúng ba đặc điểm của tên gọi

### 2.1. Dạng tổng quát

Một truy hồi thuộc họ đang xét có dạng:

\[
\boxed{
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ra_{n-r}
\quad(n\ge r),
}
\]

với:

- \(r\ge1\) là số nguyên cố định, gọi là bậc của truy hồi.
- \(c_1,\ldots,c_r\) là các hằng số, không phụ thuộc \(n\).
- \(c_r\ne0\), để số hạng cách \(r\) bước thực sự có mặt.
- Các giá trị \(a_0,\ldots,a_{r-1}\) được cho để chọn ra một nghiệm cụ thể.

Nếu hệ số cuối bằng \(0\), cần bỏ các hạng không có tác dụng và xác định lại bậc. Điều kiện \(c_r\ne0\) cũng làm cho \(0\) không phải nghiệm của đa thức đặc trưng, giúp các công thức lũy thừa bên dưới tránh trường hợp đặc biệt tại cơ số \(0\).

### 2.2. Tuyến tính

Các số hạng của dãy chỉ xuất hiện ở lũy thừa \(1\) và được nhân với hệ số rồi cộng lại. Không có tích giữa các số hạng, bình phương hay các hàm phi tuyến áp lên chúng.

Ví dụ:

\[
a_n=2a_{n-1}+3a_{n-2}
\]

là tuyến tính, còn:

\[
a_n=(a_{n-1})^2+a_{n-2}
\]

không tuyến tính.

### 2.3. Thuần nhất

Sau khi chuyển các hạng của dãy sang cùng một phía, vế còn lại bằng \(0\):

\[
a_n-c_1a_{n-1}-\cdots-c_ra_{n-r}=0.
\]

Không có hạng độc lập như \(n\), \(2^n\) hoặc một hằng số khác \(0\) được cộng thêm bên ngoài các số hạng của dãy.

Do đó, \(a_n=2a_{n-1}+1\) là tuyến tính với hệ số hằng nhưng **không thuần nhất**. Chữ “thuần nhất” không có nghĩa điều kiện đầu phải bằng \(0\). Một truy hồi thuần nhất có thể có các giá trị đầu bất kỳ; nếu mọi giá trị đầu đều bằng \(0\), nghiệm duy nhất là dãy \(0\).

### 2.4. Hệ số hằng

Hệ số đứng trước các số hạng không thay đổi theo \(n\). Quan hệ \(a_n=na_{n-1}\) là tuyến tính thuần nhất nhưng không có hệ số hằng. Không được áp dụng trực tiếp phương pháp đa thức đặc trưng của bài này cho nó.

| Truy hồi | Tuyến tính? | Thuần nhất? | Hệ số hằng? |
|---|---|---|---|
| \(a_n=3a_{n-1}-2a_{n-2}\) | Có | Có | Có |
| \(a_n=3a_{n-1}+n\) | Có | Không | Có |
| \(a_n=na_{n-1}\) | Có | Có | Không |
| \(a_n=a_{n-1}a_{n-2}\) | Không | Không thuộc họ tuyến tính đang xét | Không áp dụng |

## 3. Vì sao tìm nghiệm dạng λⁿ?

### 3.1. Tính chất ổn định khi dịch chỉ số

Một dãy hình học \(a_n=\lambda^n\) có tính chất: khi giảm chỉ số đi một bước, hình dạng vẫn là lũy thừa cùng cơ số. Đó là lý do nó phù hợp với quan hệ có hệ số hằng.

Thử thay \(a_n=\lambda^n\), với \(\lambda\ne0\), vào truy hồi:

\[
\lambda^n=c_1\lambda^{n-1}+\cdots+c_r\lambda^{n-r}.
\]

Chia hai vế cho \(\lambda^{n-r}\):

\[
\lambda^r-c_1\lambda^{r-1}-c_2\lambda^{r-2}
-\cdots-c_r=0.
\]

Đây là **phương trình đặc trưng**:

\[
\boxed{P(\lambda)=\lambda^r-c_1\lambda^{r-1}-\cdots-c_r=0.}
\]

Mỗi nghiệm \(\lambda\) của phương trình cho một nghiệm dãy \(\lambda^n\).

### 3.2. Cẩn thận với dấu

Với:

\[
a_n=5a_{n-1}-6a_{n-2},
\]

ta có \(c_1=5\), \(c_2=-6\), nên:

\[
P(\lambda)=\lambda^2-5\lambda+6.
\]

Cách hạn chế sai dấu là chuyển toàn bộ truy hồi về một phía trước:

\[
a_n-5a_{n-1}+6a_{n-2}=0,
\]

rồi thay \(a_{n-j}\) bằng lũy thừa tương ứng của \(\lambda\).

### 3.3. Nguyên lý chồng chất

Nếu \((u_n)\) và \((v_n)\) đều thỏa cùng một truy hồi tuyến tính thuần nhất, thì với các hằng số \(A,B\), dãy:

\[
a_n=Au_n+Bv_n
\]

cũng thỏa truy hồi. Thật vậy:

\[
Au_n+Bv_n
=\sum_{j=1}^r c_j(Au_{n-j}+Bv_{n-j}).
\]

Tính chất này cho phép kết hợp các nghiệm cơ bản thành nghiệm tổng quát. Nó áp dụng cho quan hệ thuần nhất; với truy hồi không thuần nhất, cộng hai nghiệm thường sẽ làm hạng độc lập bị cộng hai lần.

## 4. Các nghiệm đặc trưng phân biệt

### 4.1. Dạng nghiệm

Nếu đa thức đặc trưng bậc \(r\) có \(r\) nghiệm phân biệt \(\lambda_1,\ldots,\lambda_r\), thì mọi nghiệm của truy hồi có dạng:

\[
\boxed{a_n=A_1\lambda_1^n+\cdots+A_r\lambda_r^n.}
\]

Các hằng số \(A_1,\ldots,A_r\) được xác định bằng \(r\) điều kiện đầu. Trong trường hợp nghiệm đặc trưng phân biệt, các dãy lũy thừa này độc lập tuyến tính; vì vậy, chúng cung cấp đủ \(r\) thành phần để biểu diễn mọi nghiệm.

Ta có thể thấy lý do cần đúng \(r\) tham số: một nghiệm được xác định duy nhất bởi \(r\) giá trị đầu, và các phương trình đầu tạo ra một hệ tuyến tính với \(r\) ẩn. Với các nghiệm đặc trưng phân biệt, hệ số của hệ có cấu trúc bảo đảm nghiệm duy nhất.

### 4.2. Ví dụ đầy đủ

Giải:

\[
a_n=5a_{n-1}-6a_{n-2}\quad(n\ge2),
\qquad a_0=2,\ a_1=5.
\]

**Bước 1 — Phương trình đặc trưng:**

\[
\lambda^2-5\lambda+6=0
\iff(\lambda-2)(\lambda-3)=0.
\]

Hai nghiệm là \(2\) và \(3\).

**Bước 2 — Dạng nghiệm:**

\[
a_n=A2^n+B3^n.
\]

**Bước 3 — Dùng điều kiện đầu:**

\[
\begin{cases}
A+B=2,\\
2A+3B=5.
\end{cases}
\]

Suy ra \(A=1\), \(B=1\).

**Kết quả:**

\[
\boxed{a_n=2^n+3^n.}
\]

**Kiểm tra:** công thức cho \(a_0=2\), \(a_1=5\). Với mỗi cơ số \(\lambda\in\{2,3\}\), đẳng thức \(\lambda^2=5\lambda-6\) bảo đảm \(\lambda^n=5\lambda^{n-1}-6\lambda^{n-2}\). Theo tính tuyến tính, tổng hai dãy cũng thỏa quan hệ. Do truy hồi và hai điều kiện đầu xác định duy nhất dãy, công thức trên là nghiệm cần tìm.

## 5. Nghiệm đặc trưng lặp: vì sao xuất hiện nλⁿ?

### 5.1. Không thể đếm một nghiệm hai lần

Giả sử đa thức đặc trưng là:

\[
(\lambda-3)^2=0.
\]

Nếu viết \(a_n=A3^n+B3^n\), ta chỉ được \((A+B)3^n\): thực chất vẫn chỉ có một tham số. Không thể dùng nó để khớp mọi cặp giá trị đầu của một truy hồi bậc hai.

Với nghiệm \(\lambda\) có bội số \(m\), các thành phần cần dùng là:

\[
\lambda^n,\quad n\lambda^n,\quad n^2\lambda^n,
\quad\ldots,\quad n^{m-1}\lambda^n.
\]

Đóng góp của nghiệm đó trong nghiệm tổng quát là:

\[
\boxed{(A_0+A_1n+\cdots+A_{m-1}n^{m-1})\lambda^n.}
\]

Bội số bằng \(m\) tương ứng với một đa thức theo \(n\) có bậc tối đa \(m-1\), chứ không phải \(m\).

### 5.2. Kiểm tra thành phần cho nghiệm kép

Truy hồi tương ứng với nghiệm kép \(\lambda\ne0\) là:

\[
a_n=2\lambda a_{n-1}-\lambda^2a_{n-2}.
\]

Thay \(a_n=n\lambda^n\) vào vế phải:

\[
2\lambda(n-1)\lambda^{n-1}
-\lambda^2(n-2)\lambda^{n-2}
=[2(n-1)-(n-2)]\lambda^n
=n\lambda^n.
\]

Vì vậy, \(n\lambda^n\) thực sự là một nghiệm bổ sung, độc lập với \(\lambda^n\). Công thức nghiệm lặp không chỉ là một mẹo khớp điều kiện đầu.

### 5.3. Ví dụ nghiệm kép

Giải:

\[
a_n=6a_{n-1}-9a_{n-2}\quad(n\ge2),
\qquad a_0=2,\ a_1=9.
\]

Phương trình đặc trưng:

\[
\lambda^2-6\lambda+9=(\lambda-3)^2=0.
\]

Do đó:

\[
a_n=(A+Bn)3^n.
\]

Từ \(a_0=2\), có \(A=2\). Từ \(a_1=9\):

\[
3(A+B)=9\quad\Longrightarrow\quad B=1.
\]

Vậy:

\[
\boxed{a_n=(n+2)3^n.}
\]

Nếu bỏ hạng \(n3^n\), ta sẽ không khớp được cả hai điều kiện đầu và cũng bỏ mất hệ số tăng trưởng theo \(n\).

### 5.4. Ví dụ nghiệm bội ba

Xét:

\[
a_n=3a_{n-1}-3a_{n-2}+a_{n-3}\quad(n\ge3).
\]

Đa thức đặc trưng:

\[
\lambda^3-3\lambda^2+3\lambda-1=(\lambda-1)^3.
\]

Nghiệm tổng quát là:

\[
a_n=A+Bn+Cn^2.
\]

Nếu \(a_0=1\), \(a_1=4\), \(a_2=9\), ta có \(A=1\), \(B=2\), \(C=1\), nên \(a_n=(n+1)^2\). Một truy hồi tuyến tính thuần nhất có thể cho nghiệm tăng theo đa thức, không chỉ theo hàm mũ cơ số lớn hơn \(1\).

## 6. Dạng nghiệm tổng quát khi có nhiều bội số

Giả sử đa thức đặc trưng phân tích trên số phức thành:

\[
P(\lambda)=\prod_{j=1}^{s}(\lambda-\lambda_j)^{m_j},
\qquad m_1+\cdots+m_s=r,
\]

với các \(\lambda_j\) phân biệt. Khi đó, mọi nghiệm có dạng:

\[
\boxed{
a_n=\sum_{j=1}^{s}
\left(\sum_{k=0}^{m_j-1}A_{j,k}n^k\right)\lambda_j^n.
}
\]

Tổng số hệ số chưa biết là \(m_1+\cdots+m_s=r\), đúng bằng số giá trị đầu cần cho truy hồi bậc \(r\).

Ví dụ, nếu:

\[
P(\lambda)=(\lambda-2)^2(\lambda+1),
\]

thì dạng nghiệm là:

\[
a_n=(A+Bn)2^n+C(-1)^n.
\]

Không cần nhân toàn bộ tổng với \(n\): chỉ thành phần ứng với nghiệm lặp \(2\) mới cần đa thức bậc \(1\). Nghiệm \(-1\) là nghiệm đơn nên chỉ đóng góp \(C(-1)^n\).

Định lý về dạng nghiệm đầy đủ dựa trên tính độc lập của các dãy \(n^k\lambda_j^n\) và tính duy nhất khi biết \(r\) giá trị đầu. Sau khi dùng định lý để tìm ứng viên, vẫn có thể xác minh nghiệm cụ thể bằng phép thế và quy nạp mà không phải chứng minh lại toàn bộ định lý.

## 7. Khi đa thức có nghiệm phức

### 7.1. Nghiệm thực vẫn có thể được mô tả qua nghiệm phức

Nếu các hệ số truy hồi là số thực, các nghiệm phức không thực xuất hiện thành cặp liên hợp. Viết một cặp là:

\[
\lambda=\rho(\cos\theta+i\sin\theta),
\qquad \overline\lambda=\rho(\cos\theta-i\sin\theta),
\]

với \(\rho>0\). Tổ hợp thực của hai dãy tương ứng có thể viết thành:

\[
\rho^n\bigl(A\cos(n\theta)+B\sin(n\theta)\bigr).
\]

Biểu thức này mô tả đồng thời độ lớn theo \(\rho^n\) và dao động theo góc \(n\theta\). Nếu cặp nghiệm có bội số lớn hơn \(1\), các hệ số của \(\cos\) và \(\sin\) trở thành các đa thức theo \(n\) với bậc tối đa bằng bội số trừ \(1\).

### 7.2. Ví dụ ngắn

Xét:

\[
a_n=2a_{n-1}-2a_{n-2},\qquad a_0=1,\ a_1=1.
\]

Phương trình đặc trưng có nghiệm \(1+i\) và \(1-i\), tương ứng \(\rho=\sqrt2\), \(\theta=\pi/4\). Nghiệm thực là:

\[
\boxed{a_n=(\sqrt2)^n\cos\left(\frac{n\pi}{4}\right).}
\]

Hai điều kiện đầu cho hệ số của phần cosin bằng \(1\), phần sin bằng \(0\). Dãy bắt đầu:

\[
1,1,0,-2,-4,-4,0,8,\ldots
\]

Dù công thức chứa căn và lượng giác, các số hạng vẫn là số nguyên vì điều kiện đầu và quan hệ truy hồi tạo ra số nguyên tại mọi bước.

Phần số phức mở rộng phạm vi của phương pháp; với nhiều bài toán cơ bản, chỉ cần giải các đa thức có nghiệm thực đơn hoặc lặp.

## 8. Ví dụ quan trọng: công thức tường minh của Fibonacci

Dãy Fibonacci được định nghĩa bởi:

\[
F_0=0,\quad F_1=1,
\qquad F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

Phương trình đặc trưng là:

\[
\lambda^2-\lambda-1=0.
\]

Hai nghiệm phân biệt:

\[
\varphi=\frac{1+\sqrt5}{2},
\qquad \psi=\frac{1-\sqrt5}{2}.
\]

Dạng nghiệm:

\[
F_n=A\varphi^n+B\psi^n.
\]

Điều kiện đầu cho:

\[
A+B=0,
\qquad A\varphi+B\psi=1.
\]

Vì \(\varphi-\psi=\sqrt5\), suy ra:

\[
A=\frac1{\sqrt5},\qquad B=-\frac1{\sqrt5}.
\]

Vậy:

\[
\boxed{F_n=\frac{\varphi^n-\psi^n}{\sqrt5}.}
\]

Đây là công thức chính xác trên số thực, không phải xấp xỉ. Do \(|\psi|<1<\varphi\), ta còn có:

\[
F_n\sim\frac{\varphi^n}{\sqrt5},
\qquad F_n=\Theta(\varphi^n).
\]

Cần phân biệt công thức toán học với phép tính số dấu phẩy động. Tính trực tiếp các lũy thừa và căn bằng `double` có thể tích lũy sai số khi \(n\) lớn. Nếu mục tiêu là tính chính xác một số Fibonacci lớn trong chương trình, có thể dùng các thuật toán số nguyên phù hợp thay vì mặc định đánh giá công thức này bằng số thực máy.

## 9. Suy luận tăng trưởng từ nghiệm: cần xét hệ số và dao động

### 9.1. Trường hợp một thành phần thực dương chi phối

Nếu nghiệm đã tìm được có dạng:

\[
a_n=A\rho^n+\text{các hạng nhỏ hơn tương đối},
\qquad A>0,\ \rho>0,
\]

thì thường có thể chứng minh \(a_n\sim A\rho^n\) bằng cách chia toàn bộ biểu thức cho \(A\rho^n\).

Ví dụ:

\[
a_n=2^n+3^n
\quad\Longrightarrow\quad
\frac{a_n}{3^n}=1+\left(\frac23\right)^n\to1.
\]

Vì vậy \(a_n\sim3^n\), và \(a_n=\Theta(3^n)\).

Với \(a_n=(n+2)3^n\), ta có \(a_n\sim n3^n\), nên hệ số đa thức do nghiệm lặp phải được giữ lại khi xác định lớp tăng trưởng chặt.

### 9.2. Nghiệm có môđun lớn nhất có thể bị loại bởi điều kiện đầu

Với truy hồi có nghiệm tổng quát:

\[
a_n=A2^n+B3^n,
\]

nếu điều kiện đầu cho \(B=0\), nghiệm thực tế chỉ còn \(A2^n\). Khi đó không thể kết luận tăng theo \(3^n\) chỉ vì \(3\) là nghiệm lớn nhất của đa thức.

Ví dụ, \(a_0=1\), \(a_1=2\) cho \(a_n=2^n\) trong cùng truy hồi \(a_n=5a_{n-1}-6a_{n-2}\).

### 9.3. Nhiều nghiệm cùng môđun có thể triệt tiêu theo chỉ số

Xét:

\[
a_n=4a_{n-2},\qquad a_0=2,\ a_1=0.
\]

Nghiệm đặc trưng là \(2\) và \(-2\), cho:

\[
a_n=2^n+(-2)^n.
\]

Khi \(n\) chẵn, \(a_n=2^{n+1}\); khi \(n\) lẻ, \(a_n=0\). Ta có chặn trên \(a_n=O(2^n)\), nhưng không có \(a_n=\Theta(2^n)\) trên toàn bộ các số nguyên không âm, vì không tồn tại chặn dưới dương ở các chỉ số lẻ.

Do đó, quy tắc “lấy môđun nghiệm lớn nhất là được Θ” cần thêm điều kiện. Sau khi có công thức nghiệm, phải kiểm tra thành phần nào thực sự tồn tại, dấu và khả năng dao động hoặc triệt tiêu.

## 10. Quy trình giải và xác minh

1. **Chuẩn hóa quan hệ.** Viết về dạng tổng các số hạng bằng \(0\); xác định bậc, hệ số và miền chỉ số.
2. **Kiểm tra điều kiện áp dụng.** Quan hệ phải tuyến tính, thuần nhất và có hệ số hằng.
3. **Lập đa thức đặc trưng.** Giữ đúng dấu của từng hệ số.
4. **Tìm nghiệm và bội số.** Tổng các bội số phải bằng bậc của đa thức khi xét trên số phức.
5. **Viết dạng nghiệm đầy đủ.** Nghiệm bội \(m\) đi cùng đa thức theo \(n\) bậc tối đa \(m-1\).
6. **Dùng điều kiện đầu.** Giải hệ tuyến tính để tìm các hệ số chưa biết.
7. **Xác minh.** Kiểm tra mọi điều kiện đầu và quan hệ; dùng tính duy nhất hoặc quy nạp để kết luận cho mọi chỉ số.
8. **Nếu cần phân tích tăng trưởng,** xét các hệ số thực tế và khả năng triệt tiêu trước khi đưa ra cận chặt.

Trong chương trình hoặc bài toán đếm, còn cần kiểm tra truy hồi đã mô tả đúng đại lượng mong muốn. Phương pháp giải đúng không sửa được một mô hình ban đầu bị thiếu chi phí hoặc đặt sai điều kiện đầu.

## 11. Những lỗi thường gặp

- **Dùng sai dấu của đa thức:** với \(a_n=5a_{n-1}-6a_{n-2}\), đa thức là \(\lambda^2-5\lambda+6\), không phải \(\lambda^2-5\lambda-6\).
- **Bỏ nghiệm lặp:** \((\lambda-2)^2\) cần dạng \((A+Bn)2^n\), không phải chỉ \(A2^n\).
- **Thêm sai số mũ của n:** nghiệm bội \(m\) cần các lũy thừa \(n^0\) đến \(n^{m-1}\).
- **Quên điều kiện đầu:** cùng một đa thức đặc trưng có thể cho nhiều dãy với hệ số kết hợp khác nhau.
- **Áp dụng cho hạng ngoài thuần nhất:** quan hệ có thêm \(+1\) hoặc \(+n\) cần xử lý phần không thuần nhất bằng phương pháp thích hợp.
- **Áp dụng cho hệ số thay đổi:** \(a_n=na_{n-1}\) không có đa thức đặc trưng với hệ số cố định theo cách đang dùng.
- **Chỉ so khớp vài số hạng:** dữ liệu hữu hạn có ích để kiểm tra lỗi, nhưng không thay thế xác minh quan hệ cho mọi chỉ số.
- **Đồng nhất nghiệm dãy và chi phí tính dãy:** công thức \(F_n\) tăng theo hàm mũ không có nghĩa mọi thuật toán tính \(F_n\) phải dùng số bước hàm mũ theo \(n\). Còn phải xét thuật toán và mô hình chi phí số học.

## 12. Bài tập tự kiểm tra có lời giải

### Bài 1: Phân loại

Trong các quan hệ sau, quan hệ nào thuộc họ của bài học?

1. \(a_n=4a_{n-1}-4a_{n-2}\).
2. \(a_n=2a_{n-1}+3\).
3. \(a_n=(n+1)a_{n-1}\).
4. \(a_n=a_{n-1}^2\).

**Lời giải:** Chỉ quan hệ 1 thuộc họ tuyến tính thuần nhất với hệ số hằng. Quan hệ 2 không thuần nhất; quan hệ 3 có hệ số thay đổi; quan hệ 4 không tuyến tính.

### Bài 2: Hai nghiệm phân biệt

Giải \(a_n=3a_{n-1}-2a_{n-2}\), với \(a_0=2\), \(a_1=3\).

**Lời giải:** Đa thức \(\lambda^2-3\lambda+2=(\lambda-1)(\lambda-2)\). Viết \(a_n=A+B2^n\). Điều kiện đầu cho \(A+B=2\), \(A+2B=3\), nên \(A=B=1\). Nghiệm là \(a_n=1+2^n\).

### Bài 3: Một nghiệm kép

Giải \(a_n=4a_{n-1}-4a_{n-2}\), với \(a_0=1\), \(a_1=4\).

**Lời giải:** Đa thức là \((\lambda-2)^2\). Viết \(a_n=(A+Bn)2^n\). Từ điều kiện đầu, \(A=1\), \(2(A+B)=4\), nên \(B=1\). Do đó \(a_n=(n+1)2^n\).

### Bài 4: Viết dạng nghiệm trước khi biết điều kiện đầu

Đa thức đặc trưng là \((\lambda-1)^2(\lambda+2)^3\). Viết dạng nghiệm tổng quát.

**Lời giải:**

\[
a_n=A+Bn+(C+Dn+En^2)(-2)^n.
\]

Có tổng cộng \(5\) hệ số, phù hợp bậc \(5\) của truy hồi. Cần các điều kiện đầu thích hợp để xác định chúng.

### Bài 5: Điều kiện đầu loại nghiệm lớn

Với \(a_n=3a_{n-1}-2a_{n-2}\), nếu \(a_0=a_1=5\), nghiệm và tăng trưởng là gì?

**Lời giải:** Dạng nghiệm là \(A+B2^n\). Hai điều kiện cho \(A+B=5\), \(A+2B=5\), nên \(B=0\), \(A=5\). Dãy là hằng \(a_n=5\), dù đa thức có nghiệm \(2\).

### Bài 6: Kiểm tra một công thức sai

Có phải \(a_n=3^n\) là nghiệm của \(a_n=6a_{n-1}-9a_{n-2}\), \(a_0=2\), \(a_1=9\) không?

**Lời giải:** Công thức thỏa quan hệ, nhưng không thỏa điều kiện đầu: nó cho \(a_0=1\), \(a_1=3\). Nghiệm của bài toán đầy đủ là \((n+2)3^n\).

### Bài 7: Chặn tăng trưởng và triệt tiêu

Với \(a_n=2^n+(-2)^n\), vì sao không thể kết luận \(a_n=\Theta(2^n)\)?

**Lời giải:** Ở mọi chỉ số lẻ, \(a_n=0\), nên không thể có \(a_n\ge c2^n\) với \(c>0\) cho mọi \(n\) đủ lớn. Chặn trên \(O(2^n)\) vẫn đúng.

## 13. Các điểm cần nắm chắc

Truy hồi tuyến tính thuần nhất với hệ số hằng cho phép chuyển bài toán dãy sang phương trình đa thức đặc trưng. Nghiệm phân biệt tạo ra các dãy \(\lambda^n\); nghiệm bội \(m\) tạo thêm các hạng \(n^k\lambda^n\) với \(0\le k<m\). Điều kiện đầu quyết định tổ hợp cụ thể, còn tính duy nhất và phép kiểm tra quan hệ bảo đảm công thức đúng trên toàn miền.

Khi dùng nghiệm để phân tích tăng trưởng, cần giữ các hệ số đa thức do nghiệm lặp và kiểm tra các thành phần thực sự có mặt. Môđun nghiệm lớn nhất là một chỉ dẫn quan trọng, nhưng kết luận cận chặt còn phụ thuộc điều kiện đầu và khả năng dao động của dãy.