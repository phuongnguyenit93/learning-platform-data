# Truy hồi tuyến tính hệ số hằng và phương trình đặc trưng

Một dãy số có thể được xác định bằng cách mô tả mỗi phần tử mới thông qua một số phần tử đứng trước nó. Chẳng hạn, dãy Fibonacci thỏa mãn:

\[
F_n=F_{n-1}+F_{n-2}.
\]

Đây là một **truy hồi tuyến tính hệ số hằng**: mỗi phần tử là tổ hợp tuyến tính của một số phần tử trước đó, với các hệ số không thay đổi theo chỉ số \(n\).

Phương trình đặc trưng biến một truy hồi loại này thành bài toán tìm nghiệm của một đa thức. Từ các nghiệm và bội của chúng, ta xây dựng được công thức tường minh cho dãy, rồi xác định tốc độ tăng trưởng khi \(n\) lớn. Phương pháp này hữu ích trong phân tích thuật toán, đặc biệt khi số phép toán, số lời gọi đệ quy hoặc một đại lượng chi phí tuân theo truy hồi tuyến tính.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ phân tích truy hồi thuần nhất và không thuần nhất, nghiệm phân biệt và nghiệm bội, nghiệm phức, cách dùng điều kiện đầu để xác định hằng số, và cách rút ra bậc tăng trưởng từ nghiệm trội.

Sau bài học, bạn có thể:

- Nhận diện truy hồi tuyến tính hệ số hằng và xác định bậc của nó.
- Lập đa thức đặc trưng từ một truy hồi thuần nhất.
- Giải truy hồi khi đa thức đặc trưng có nghiệm phân biệt hoặc nghiệm bội.
- Viết nghiệm thực khi đa thức có cặp nghiệm phức liên hợp.
- Dùng điều kiện đầu để xác định các hằng số trong nghiệm tổng quát.
- Tìm nghiệm riêng cho một số truy hồi không thuần nhất thường gặp.
- Suy ra tốc độ tăng trưởng tiệm cận từ nghiệm có mô-đun lớn nhất.
- Nhận biết khi phương pháp phương trình đặc trưng phù hợp và khi cần phương pháp khác.

## 1. Truy hồi tuyến tính hệ số hằng là gì?

Một truy hồi tuyến tính hệ số hằng bậc \(k\) có dạng:

\[
\boxed{
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}+f(n)
}
\]

với:

- \(a_n\) là phần tử thứ \(n\) của dãy.
- \(c_1,\ldots,c_k\) là các hệ số cố định, không phụ thuộc \(n\).
- \(f(n)\) là hàm forcing, hay số hạng không thuần nhất.
- \(k\) là số phần tử trước được dùng để xác định phần tử hiện tại.

Thông thường, ta giả sử \(c_k\neq0\), để truy hồi thật sự có bậc \(k\), và cung cấp \(k\) điều kiện đầu:

\[
a_0,a_1,\ldots,a_{k-1}.
\]

Nếu \(f(n)=0\), truy hồi được gọi là **thuần nhất**:

\[
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}.
\]

Nếu \(f(n)\neq0\), truy hồi là **không thuần nhất**.

### Ví dụ về truy hồi bậc một

\[
a_n=3a_{n-1},\qquad a_0=2.
\]

Mỗi phần tử bằng ba lần phần tử trước. Dãy là:

\[
2,\ 6,\ 18,\ 54,\ldots
\]

và có công thức:

\[
a_n=2\cdot3^n.
\]

### Ví dụ về truy hồi bậc hai

\[
a_n=5a_{n-1}-6a_{n-2},
\]

với hai điều kiện đầu \(a_0,a_1\). Muốn xác định duy nhất dãy, cần cả hai giá trị ban đầu vì mỗi bước phụ thuộc hai phần tử trước.

### Vì sao gọi là tuyến tính?

Các phần tử trước chỉ xuất hiện ở lũy thừa một và được nhân với hệ số cố định. Ví dụ:

\[
a_n=2a_{n-1}-a_{n-2}+1
\]

là tuyến tính, còn:

\[
a_n=a_{n-1}^2+a_{n-2}
\]

không tuyến tính vì có bình phương phần tử trước.

Truy hồi có hệ số phụ thuộc chỉ số, chẳng hạn \(a_n=na_{n-1}\), cũng không thuộc loại hệ số hằng.

## 2. Từ truy hồi thuần nhất đến phương trình đặc trưng

Xét truy hồi thuần nhất:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}.
\]

Ý tưởng là thử một nghiệm có dạng lũy thừa:

\[
a_n=r^n.
\]

Thay vào truy hồi:

\[
r^n=c_1r^{n-1}+c_2r^{n-2}+\cdots+c_kr^{n-k}.
\]

Nếu \(r\neq0\), chia hai vế cho \(r^{n-k}\):

\[
r^k=c_1r^{k-1}+c_2r^{k-2}+\cdots+c_k.
\]

Chuyển tất cả về một vế, ta nhận được **phương trình đặc trưng**:

\[
\boxed{
P(r)=r^k-c_1r^{k-1}-c_2r^{k-2}-\cdots-c_k=0.
}
\]

Mỗi nghiệm \(r\) của đa thức đặc trưng tạo ra một nghiệm dạng \(r^n\) của truy hồi thuần nhất.

Với truy hồi bậc \(k\), đa thức đặc trưng có bậc \(k\) và có \(k\) nghiệm tính cả bội trong trường số phức. Cấu trúc nghiệm phụ thuộc vào việc các nghiệm phân biệt hay lặp lại.

### Ví dụ: truy hồi bậc hai

Xét:

\[
a_n=5a_{n-1}-6a_{n-2}.
\]

Thay nghiệm thử \(a_n=r^n\):

\[
r^n=5r^{n-1}-6r^{n-2}.
\]

Chia cho \(r^{n-2}\):

\[
r^2-5r+6=0.
\]

Phân tích thành nhân tử:

\[
(r-2)(r-3)=0.
\]

Hai nghiệm đặc trưng là \(r_1=2\) và \(r_2=3\). Vì chúng phân biệt, nghiệm tổng quát có dạng:

\[
a_n=A2^n+B3^n.
\]

Các hằng số \(A,B\) sẽ được xác định từ điều kiện đầu.

## 3. Nghiệm đặc trưng phân biệt

Nếu đa thức đặc trưng bậc \(k\) có \(k\) nghiệm phân biệt \(r_1,\ldots,r_k\), nghiệm tổng quát của truy hồi thuần nhất là:

\[
\boxed{
a_n=A_1r_1^n+A_2r_2^n+\cdots+A_kr_k^n.
}
\]

Các hằng số \(A_i\) được xác định bằng \(k\) điều kiện đầu.

### Ví dụ đầy đủ

Cho:

\[
a_n=5a_{n-1}-6a_{n-2},
\]

với:

\[
a_0=2,\qquad a_1=5.
\]

**Bước 1 — Lập phương trình đặc trưng.**

\[
r^2-5r+6=0.
\]

**Bước 2 — Tìm nghiệm.**

\[
(r-2)(r-3)=0
\quad\Longrightarrow\quad r_1=2,\ r_2=3.
\]

**Bước 3 — Viết nghiệm tổng quát.**

\[
a_n=A2^n+B3^n.
\]

**Bước 4 — Dùng điều kiện đầu.**

Với \(n=0\):

\[
A+B=2.
\]

Với \(n=1\):

\[
2A+3B=5.
\]

Trừ hai lần phương trình đầu khỏi phương trình thứ hai:

\[
B=1.
\]

Suy ra \(A=1\). Do đó:

\[
\boxed{a_n=2^n+3^n.}
\]

Kiểm tra:

- \(a_0=1+1=2\).
- \(a_1=2+3=5\).
- \(a_2=4+9=13\), đúng với \(5\cdot5-6\cdot2=13\).

Ví dụ này minh họa toàn bộ quy trình: lập đa thức, tìm nghiệm, viết dạng tổng quát và giải hệ tuyến tính từ điều kiện đầu.

## 4. Nghiệm đặc trưng lặp

Nếu một nghiệm \(r\) xuất hiện nhiều lần trong đa thức đặc trưng, không thể chỉ viết nhiều bản sao giống hệt \(r^n\). Ta cần nhân với các lũy thừa của \(n\) để tạo đủ nghiệm độc lập tuyến tính.

Nếu \(r\) là nghiệm có bội \(m\), các thành phần tương ứng trong nghiệm tổng quát là:

\[
\boxed{
(A_0+A_1n+\cdots+A_{m-1}n^{m-1})r^n.
}
\]

Nói cách khác, nghiệm bội \(m\) đóng góp \(m\) hạng:

\[
r^n,\ nr^n,\ n^2r^n,\ldots,n^{m-1}r^n.
\]

### Ví dụ: nghiệm kép bằng một

Xét:

\[
a_n=2a_{n-1}-a_{n-2}.
\]

Phương trình đặc trưng:

\[
r^2-2r+1=0
\quad\Longleftrightarrow\quad
(r-1)^2=0.
\]

Nghiệm \(r=1\) có bội \(2\), nên nghiệm tổng quát là:

\[
a_n=(A+Bn)1^n=A+Bn.
\]

Nếu \(a_0=1\) và \(a_1=4\), ta có:

\[
A=1,\qquad A+B=4.
\]

Suy ra \(B=3\), vì thế:

\[
\boxed{a_n=1+3n.}
\]

### Ví dụ: nghiệm kép khác một

Xét:

\[
a_n=6a_{n-1}-9a_{n-2}.
\]

Đa thức đặc trưng:

\[
r^2-6r+9=(r-3)^2.
\]

Nghiệm tổng quát:

\[
a_n=(A+Bn)3^n.
\]

Nếu điều kiện đầu là \(a_0=1,a_1=6\), thì:

\[
A=1,\qquad 3(A+B)=6.
\]

Suy ra \(B=1\), nên:

\[
a_n=(n+1)3^n.
\]

Hệ số \(n\) xuất hiện do nghiệm đặc trưng có bội hai.

## 5. Nghiệm phức và dạng lượng giác thực

Một đa thức đặc trưng có hệ số thực có thể có nghiệm phức. Nếu \(r=\rho e^{i\theta}\) là nghiệm, nghiệm liên hợp \(\bar r=\rho e^{-i\theta}\) cũng là nghiệm.

Hai thành phần phức:

\[
Ar^n+B\bar r^n
\]

có thể được kết hợp thành một biểu thức thực:

\[
\boxed{
\rho^n(C\cos(n\theta)+D\sin(n\theta)).
}
\]

Với \(C,D\) là các hằng số thực được xác định từ điều kiện đầu.

Nếu nghiệm phức có bội \(m\), biểu thức tổng quát còn có các hệ số đa thức theo \(n\) bậc tối đa \(m-1\):

\[
\rho^n
\sum_{j=0}^{m-1}
n^j(C_j\cos(n\theta)+D_j\sin(n\theta)).
\]

### Ví dụ: cặp nghiệm trên đường tròn đơn vị

Xét:

\[
a_n=2\cos\theta\,a_{n-1}-a_{n-2}.
\]

Phương trình đặc trưng:

\[
r^2-2\cos\theta\,r+1=0.
\]

Hai nghiệm là:

\[
r_1=e^{i\theta},\qquad r_2=e^{-i\theta}.
\]

Nghiệm thực tổng quát:

\[
a_n=C\cos(n\theta)+D\sin(n\theta).
\]

Vì hai nghiệm có mô-đun bằng \(1\), dãy dao động nhưng bị chặn nếu \(C,D\) cố định. Dãy không nhất thiết hội tụ; tính bị chặn khác với tính hội tụ.

### Ví dụ cụ thể

Xét:

\[
a_n=-a_{n-2},\qquad a_0=1,\ a_1=0.
\]

Đa thức đặc trưng:

\[
r^2+1=0
\quad\Longrightarrow\quad r=\pm i.
\]

Dãy là:

\[
1,\ 0,\ -1,\ 0,\ 1,\ 0,\ldots
\]

Dãy tuần hoàn, bị chặn và không tăng theo hàm mũ. Đây là lý do không thể chỉ nhìn bậc của truy hồi để kết luận tốc độ tăng trưởng; phải xét mô-đun các nghiệm.

## 6. Dùng điều kiện đầu để xác định nghiệm duy nhất

Với truy hồi bậc \(k\), ta thường cần \(k\) điều kiện đầu để xác định dãy. Sau khi tìm dạng nghiệm tổng quát, thay \(n=0,1,\ldots,k-1\) vào để thu được hệ phương trình tuyến tính cho các hằng số.

Ví dụ, với nghiệm tổng quát:

\[
a_n=A_1r_1^n+\cdots+A_kr_k^n,
\]

các điều kiện đầu tạo hệ:

\[
\begin{cases}
A_1+\cdots+A_k=a_0,\\
A_1r_1+\cdots+A_kr_k=a_1,\\
\quad\vdots\\
A_1r_1^{k-1}+\cdots+A_kr_k^{k-1}=a_{k-1}.
\end{cases}
\]

Khi các nghiệm phân biệt, ma trận hệ số là ma trận Vandermonde và khả nghịch. Vì vậy, hệ có nghiệm duy nhất.

Với nghiệm lặp, các cột của hệ được thay bằng các hạng \(n^jr^n\) tương ứng. Vẫn có đủ số hằng số độc lập để khớp với \(k\) điều kiện đầu.

### Điều kiện đầu có thể làm mất nghiệm trội

Không phải nghiệm có mô-đun lớn nhất luôn xuất hiện với hệ số khác \(0\) trong dãy cụ thể. Điều kiện đầu có thể làm hệ số của nghiệm đó bằng \(0\).

Ví dụ, truy hồi có hai nghiệm đặc trưng \(2\) và \(3\) có dạng:

\[
a_n=A2^n+B3^n.
\]

Nếu điều kiện đầu dẫn đến \(B=0\), dãy chỉ còn \(A2^n\), dù \(3\) là nghiệm có mô-đun lớn nhất. Khi phân tích tốc độ tăng trưởng của một dãy cụ thể, cần xét hệ số thực tế sau khi giải điều kiện đầu.

## 7. Tốc độ tăng trưởng từ nghiệm trội

Nghiệm có mô-đun lớn nhất trong các nghiệm đặc trưng có hệ số khác \(0\) thường quyết định tốc độ tăng trưởng của dãy. Gọi:

\[
R=\max\{|r_i|: \text{thành phần ứng với }r_i\text{ có hệ số khác }0\}.
\]

Một nghiệm có mô-đun lớn hơn thường tăng nhanh hơn các nghiệm có mô-đun nhỏ hơn.

### 7.1. Nghiệm trội có mô-đun lớn hơn một

Nếu nghiệm trội là một nghiệm thực dương đơn \(R>1\), với hệ số khác \(0\), thì:

\[
a_n=\Theta(R^n)
\]

khi các thành phần còn lại nhỏ hơn về tiệm cận.

Nếu nghiệm trội dương có bội \(m\), thành phần chính có dạng:

\[
n^{m-1}R^n
\]

và thường cho:

\[
a_n=\Theta(n^{m-1}R^n)
\]

khi hệ số bậc cao nhất khác \(0\) và không có triệt tiêu với các thành phần cùng mô-đun.

### 7.2. Nghiệm trội có mô-đun bằng một

Nếu tất cả thành phần còn lại có mô-đun không vượt quá \(1\), dãy có thể bị chặn, dao động hoặc tăng theo một đa thức do nghiệm đơn vị lặp.

Ví dụ:

- \(a_n=1\): nghiệm \(1\) đơn, dãy hằng.
- \(a_n=n\): nghiệm \(1\) kép, dãy tăng tuyến tính.
- \(a_n=(-1)^n\): nghiệm \(-1\), dãy dao động và bị chặn.
- \(a_n=n(-1)^n\): nghiệm \(-1\) kép, độ lớn tăng tuyến tính và dấu luân phiên.

### 7.3. Tất cả nghiệm có mô-đun nhỏ hơn một

Nếu mọi nghiệm có hệ số khác \(0\) đều có mô-đun nhỏ hơn \(1\), các thành phần dạng \(n^j r^n\) tiến về \(0\). Dãy hội tụ về \(0\) trong trường hợp truy hồi thuần nhất này.

### 7.4. Nhiều nghiệm cùng mô-đun lớn nhất

Nếu có nhiều nghiệm cùng mô-đun \(R\), đặc biệt là cặp phức liên hợp, các thành phần có thể dao động và triệt tiêu tại một số chỉ số. Khi đó, cận trên thường có dạng:

\[
a_n=O(n^{m-1}R^n)
\]

với \(m\) là bội lớn nhất trong các nghiệm trội. Để kết luận cận \(\Theta\) cho mọi \(n\), cần kiểm tra khả năng triệt tiêu và dấu của dãy. Không nên tự động biến cận \(O\) thành \(\Theta\).

### Bảng nhận diện nhanh

| Nghiệm trội | Dạng tăng trưởng điển hình |
|---|---|
| \(R>1\), đơn và dương | \(\Theta(R^n)\) |
| \(R>1\), bội \(m\) | Thường \(\Theta(n^{m-1}R^n)\) nếu không triệt tiêu |
| \(R=1\), nghiệm lặp bội \(m\) | Thành phần đa thức bậc \(m-1\) |
| \(R<1\) cho mọi nghiệm | Các thành phần tiến về \(0\) |
| Cặp phức mô-đun \(R\) | Dao động với bao biên cỡ \(R^n\), nhân thêm đa thức nếu có nghiệm bội |

## 8. Ví dụ quan trọng: dãy Fibonacci

Dãy Fibonacci được xác định bởi:

\[
F_0=0,\qquad F_1=1,
\]

và:

\[
F_n=F_{n-1}+F_{n-2},\qquad n\geq2.
\]

Phương trình đặc trưng:

\[
r^2-r-1=0.
\]

Giải phương trình bậc hai:

\[
r_{1,2}=\frac{1\pm\sqrt5}{2}.
\]

Đặt:

\[
\varphi=\frac{1+\sqrt5}{2},
\qquad
\psi=\frac{1-\sqrt5}{2}.
\]

Hai nghiệm phân biệt, nên:

\[
F_n=A\varphi^n+B\psi^n.
\]

Dùng điều kiện đầu:

\[
A+B=0,
\]

\[
A\varphi+B\psi=1.
\]

Từ \(B=-A\):

\[
A(\varphi-\psi)=1.
\]

Vì \(\varphi-\psi=\sqrt5\), ta có:

\[
A=\frac1{\sqrt5},\qquad
B=-\frac1{\sqrt5}.
\]

Do đó:

\[
\boxed{
F_n=
\frac{\varphi^n-\psi^n}{\sqrt5}.
}
\]

Ta có \(\varphi\approx1.618\) và \(|\psi|<1\). Thành phần \(\psi^n\) tiến về \(0\), trong khi \(\varphi^n\) tăng theo hàm mũ. Vì vậy:

\[
\boxed{F_n=\Theta(\varphi^n).}
\]

Công thức này giải thích vì sao số Fibonacci tăng theo hàm mũ. Nó cũng giúp phân tích số lời gọi của thuật toán Fibonacci đệ quy ngây thơ, vốn có truy hồi gần với truy hồi của chính dãy Fibonacci.

## 9. Truy hồi không thuần nhất: nghiệm tổng quát và nghiệm riêng

Xét:

\[
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}+f(n).
\]

Ta giải theo hai phần:

\[
\boxed{a_n=a_n^{(h)}+a_n^{(p)}}
\]

trong đó:

- \(a_n^{(h)}\) là nghiệm tổng quát của truy hồi thuần nhất tương ứng, tức đặt \(f(n)=0\).
- \(a_n^{(p)}\) là một nghiệm riêng thỏa truy hồi không thuần nhất.

Sau đó dùng điều kiện đầu để xác định các hằng số còn lại trong nghiệm tổng quát.

### Ví dụ: forcing là lũy thừa khác nghiệm đặc trưng

Xét:

\[
a_n=2a_{n-1}+3^n.
\]

**Bước 1 — Giải phần thuần nhất.**

\[
a_n^{(h)}=2a_{n-1}^{(h)}.
\]

Nghiệm đặc trưng là \(r=2\), nên:

\[
a_n^{(h)}=C2^n.
\]

**Bước 2 — Đoán nghiệm riêng.**

Vì forcing là \(3^n\) và \(3\) không phải nghiệm đặc trưng, thử:

\[
a_n^{(p)}=K3^n.
\]

Thay vào truy hồi:

\[
K3^n=2K3^{n-1}+3^n.
\]

Chia cho \(3^{n-1}\):

\[
3K=2K+3.
\]

Suy ra \(K=3\), nên:

\[
a_n^{(p)}=3\cdot3^n.
\]

**Bước 3 — Kết hợp hai phần.**

\[
a_n=C2^n+3\cdot3^n.
\]

Nếu \(a_0=1\), ta có \(C+3=1\), do đó \(C=-2\). Vậy:

\[
\boxed{a_n=-2\cdot2^n+3\cdot3^n.}
\]

## 10. Hiện tượng cộng hưởng trong truy hồi không thuần nhất

Nếu dạng forcing trùng với một nghiệm của phương trình đặc trưng, phép đoán nghiệm riêng ban đầu sẽ trùng với nghiệm thuần nhất và không tạo ra nghiệm mới. Khi đó cần nhân dạng đoán với \(n\) đủ số lần.

Nếu forcing có dạng:

\[
f(n)=P_s(n)\lambda^n,
\]

trong đó \(P_s(n)\) là đa thức bậc \(s\), và \(\lambda\) là nghiệm đặc trưng có bội \(m\), dạng nghiệm riêng thường phải nhân thêm \(n^m\):

\[
a_n^{(p)}=n^mQ_s(n)\lambda^n,
\]

với \(Q_s\) là đa thức cần xác định.

### Ví dụ: forcing trùng nghiệm đặc trưng

Xét:

\[
a_n=2a_{n-1}+2^n.
\]

Phần thuần nhất có nghiệm đặc trưng \(r=2\). Nếu thử \(K2^n\), ta nhận được một dạng đã nằm trong nghiệm thuần nhất, nên không thể xác định \(K\).

Vì nghiệm \(2\) có bội một, thử:

\[
a_n^{(p)}=Kn2^n.
\]

Thay vào:

\[
Kn2^n
=
2K(n-1)2^{n-1}+2^n.
\]

Rút gọn:

\[
Kn2^n=K(n-1)2^n+2^n.
\]

Chia cho \(2^n\):

\[
Kn=K(n-1)+1.
\]

Suy ra \(K=1\). Do đó:

\[
a_n=C2^n+n2^n.
\]

Nếu \(a_0=0\), ta có \(C=0\), nên:

\[
\boxed{a_n=n2^n.}
\]

### Ví dụ: forcing hằng và nghiệm đặc trưng bằng một

Xét:

\[
a_n=a_{n-1}+1.
\]

Phần thuần nhất có nghiệm \(a_n^{(h)}=C\), tương ứng nghiệm đặc trưng \(r=1\). Vì forcing là hằng số và trùng với \(1^n\), thử nghiệm riêng \(Kn\):

\[
Kn=K(n-1)+1.
\]

Suy ra \(K=1\). Nghiệm tổng quát:

\[
a_n=C+n.
\]

Nếu \(a_0=5\), thì:

\[
a_n=n+5.
\]

## 11. Một số dạng forcing thường gặp

Phương pháp hệ số bất định (undetermined coefficients) dùng một dạng nghiệm riêng được đoán dựa trên dạng của \(f(n)\), sau đó thay vào truy hồi để giải các hệ số.

| Forcing \(f(n)\) | Dạng đoán nghiệm riêng khi không cộng hưởng |
|---|---|
| Hằng số \(c\) | Hằng số \(K\) |
| Đa thức bậc \(s\), \(P_s(n)\) | Đa thức \(Q_s(n)\) cùng bậc |
| \(\lambda^n\) | \(K\lambda^n\) |
| \(P_s(n)\lambda^n\) | \(Q_s(n)\lambda^n\) |
| Tổng nhiều dạng trên | Tổng các dạng đoán tương ứng |

Nếu \(\lambda\) trùng với nghiệm đặc trưng bội \(m\), nhân dạng đoán tương ứng với \(n^m\). Nếu forcing là tổng của nhiều thành phần, dùng nguyên tắc chồng chất: tìm một nghiệm riêng cho từng thành phần rồi cộng lại.

Phương pháp này đặc biệt thuận tiện với hệ số hằng và forcing thuộc các dạng đơn giản. Nếu forcing phức tạp hoặc không có dạng đoán hữu ích, có thể dùng hàm sinh, phương pháp biến thiên hằng số hoặc các kỹ thuật khác.

## 12. Liên hệ với phân tích thuật toán

Truy hồi tuyến tính hệ số hằng xuất hiện khi một đại lượng ở kích thước \(n\) phụ thuộc vào một số kích thước trước đó với hệ số cố định. Đại lượng này có thể là số cách, số phép toán, số lời gọi hoặc số trạng thái.

### 12.1. Đếm số lời gọi của Fibonacci đệ quy

Xét thuật toán:

~~~text
function fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Gọi \(C_n\) là tổng số lần gọi hàm khi tính fib(n), tính cả lời gọi hiện tại.

Với \(n=0\) hoặc \(n=1\), chỉ có một lời gọi:

\[
C_0=C_1=1.
\]

Với \(n\geq2\), lời gọi hiện tại tạo hai lời gọi con:

\[
C_n=1+C_{n-1}+C_{n-2}.
\]

Đây là truy hồi không thuần nhất. Phần thuần nhất có phương trình đặc trưng:

\[
r^2-r-1=0,
\]

với hai nghiệm \(\varphi,\psi\). Một nghiệm riêng hằng \(K\) thỏa:

\[
K=1+2K
\quad\Longrightarrow\quad K=-1.
\]

Vì vậy:

\[
C_n=A\varphi^n+B\psi^n-1.
\]

Dùng điều kiện đầu, có thể rút gọn thành:

\[
C_n=2F_{n+1}-1.
\]

Do \(F_{n+1}=\Theta(\varphi^n)\), suy ra:

\[
\boxed{C_n=\Theta(\varphi^n).}
\]

Đây là phân tích số lời gọi. Nếu mỗi lời gọi làm công việc hằng số, thời gian chạy cũng có bậc \(\Theta(\varphi^n)\).

### 12.2. Một vòng lặp tích lũy tuyến tính

Xét thuật toán:

~~~text
i = 1
while i <= n:
    do_constant_work()
    i = i + 1
~~~

Thời gian thỏa:

\[
T(n)=T(n-1)+\Theta(1)
\]

nếu viết theo kích thước còn lại. Đây là truy hồi bậc một với nghiệm đặc trưng \(r=1\), cộng với forcing hằng. Nghiệm tăng tuyến tính:

\[
T(n)=\Theta(n).
\]

Trong trường hợp này, có thể giải trực tiếp bằng tổng; phương pháp đặc trưng vẫn cho thấy vai trò của nghiệm \(1\) và số hạng \(n\) do cộng dồn hằng số.

### 12.3. Khi nào không nên dùng phương trình đặc trưng?

Các truy hồi chia để trị như:

\[
T(n)=2T(n/2)+n
\]

không phải truy hồi tuyến tính hệ số hằng theo các chỉ số \(n,n-1,\ldots,n-k\). Kích thước bài toán con là \(n/2\), không phải một số bước lùi cố định. Với dạng này, cây đệ quy hoặc định lý Master thường phù hợp hơn.

Phương trình đặc trưng đặc biệt hữu ích khi truy hồi liên hệ các phần tử liền trước hoặc cách nhau một số bước cố định, ví dụ \(a_n\) phụ thuộc \(a_{n-1},a_{n-2}\), hoặc khi đếm một quá trình có trạng thái theo chỉ số.

## 13. Quy trình giải truy hồi tuyến tính hệ số hằng

Khi gặp một truy hồi, hãy làm theo các bước sau:

1. **Xác định bậc:** tìm số phần tử trước được dùng; kiểm tra hệ số của phần tử lùi xa nhất có khác \(0\) không.
2. **Phân loại:** truy hồi thuần nhất hay không thuần nhất.
3. **Viết đa thức đặc trưng:** với truy hồi thuần nhất, chuyển về \(P(r)=0\).
4. **Tìm nghiệm và bội:** phân tích nhân tử hoặc dùng công thức nghiệm.
5. **Viết dạng nghiệm tổng quát:** dùng \(r^n\) cho nghiệm đơn, nhân đa thức theo \(n\) cho nghiệm bội.
6. **Xử lý nghiệm phức:** ghép cặp liên hợp thành dạng sin và cos nếu cần nghiệm thực.
7. **Nếu không thuần nhất:** tìm một nghiệm riêng; kiểm tra hiện tượng cộng hưởng và nhân thêm \(n^m\) khi cần.
8. **Dùng điều kiện đầu:** giải hệ tuyến tính để tìm các hằng số.
9. **Kiểm tra:** thay một vài chỉ số đầu và đối chiếu trực tiếp với truy hồi.
10. **Phân tích tiệm cận:** xét mô-đun nghiệm trội có hệ số khác \(0\), đồng thời kiểm tra bội và khả năng triệt tiêu.

### Mẫu giải ngắn

Với:

\[
a_n=4a_{n-1}-4a_{n-2},
\]

ta lập:

\[
r^2-4r+4=0
\quad\Longrightarrow\quad
(r-2)^2=0.
\]

Nghiệm kép \(r=2\) cho dạng:

\[
a_n=(A+Bn)2^n.
\]

Sau đó thay điều kiện đầu để xác định \(A,B\). Nếu \(B\neq0\), thành phần chính có bậc \(n2^n\), nên:

\[
a_n=\Theta(n2^n)
\]

khi hệ số và dấu của thành phần chính bảo đảm cận dưới tương ứng.

## 14. Những lỗi thường gặp

**Quên đổi dấu khi lập đa thức đặc trưng.** Với truy hồi \(a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}\), đa thức là \(r^k-c_1r^{k-1}-\cdots-c_k\). Hãy thay nghiệm thử \(r^n\) để kiểm tra.

**Dùng sai dạng cho nghiệm lặp.** Nghiệm kép \(r\) cần \((A+Bn)r^n\), không phải chỉ \(Ar^n+Br^n\), vì hai hạng sau phụ thuộc tuyến tính.

**Bỏ qua điều kiện đầu.** Đa thức đặc trưng cho dạng nghiệm tổng quát, chưa xác định duy nhất dãy cụ thể. Cần giải các hằng số từ đủ điều kiện đầu.

**Chỉ chọn nghiệm lớn nhất mà không kiểm tra hệ số.** Điều kiện đầu có thể làm hệ số của nghiệm trội bằng \(0\). Hãy giải nghiệm cụ thể trước khi kết luận.

**Bỏ qua nghiệm phức.** Nghiệm phức liên hợp tạo dao động sin và cos. Mô-đun quyết định bao biên tăng trưởng, còn góc quyết định dao động.

**Kết luận \(\Theta\) khi có triệt tiêu.** Nhiều nghiệm cùng mô-đun có thể tạo dao động hoặc triệt tiêu ở một số chỉ số. Cận \(O\) không tự động là cận \(\Theta\).

**Đoán nghiệm riêng trùng với nghiệm thuần nhất.** Khi forcing cộng hưởng với nghiệm đặc trưng, cần nhân dạng đoán với \(n\) theo bội của nghiệm.

**Áp dụng phương trình đặc trưng cho truy hồi chia để trị.** Truy hồi có \(T(n/2)\) không phải truy hồi tuyến tính hệ số hằng theo các chỉ số lùi cố định. Hãy chọn cây đệ quy hoặc định lý Master.

**Nhầm tốc độ tăng của dãy với chi phí của thuật toán.** Nếu \(a_n\) đếm số lời gọi và mỗi lời gọi có chi phí khác nhau, phải tính tổng chi phí thay vì chỉ lấy \(a_n\).

## 15. Bài tập tự kiểm tra

### Bài 1 — Truy hồi bậc hai có hai nghiệm phân biệt

Giải:

\[
a_n=4a_{n-1}-3a_{n-2},
\qquad a_0=2,\ a_1=5.
\]

**Gợi ý:** Đa thức đặc trưng là \(r^2-4r+3\).

**Đáp án:** Hai nghiệm là \(1,3\), nên \(a_n=A+B3^n\). Từ \(A+B=2\) và \(A+3B=5\), suy ra \(A=\frac12,B=\frac32\). Vì vậy:

\[
a_n=\frac12+\frac32\,3^n.
\]

### Bài 2 — Nghiệm kép

Giải:

\[
a_n=4a_{n-1}-4a_{n-2},
\qquad a_0=1,\ a_1=4.
\]

**Gợi ý:** Nghiệm đặc trưng \(r=2\) có bội hai.

**Đáp án:** \(a_n=(A+Bn)2^n\). Từ \(A=1\), \(2(A+B)=4\), suy ra \(B=1\). Do đó:

\[
a_n=(n+1)2^n.
\]

### Bài 3 — Fibonacci

Lập phương trình đặc trưng của Fibonacci và giải thích vì sao:

\[
F_n=\Theta(\varphi^n).
\]

**Đáp án:** \(r^2-r-1=0\), hai nghiệm là \(\varphi=(1+\sqrt5)/2\) và \(\psi=(1-\sqrt5)/2\). Vì \(|\psi|<1<\varphi\), thành phần \(\varphi^n/\sqrt5\) chi phối.

### Bài 4 — Nghiệm phức

Giải truy hồi:

\[
a_n=-a_{n-2},\qquad a_0=1,\ a_1=0.
\]

Dãy có bị chặn không?

**Đáp án:** \(r^2+1=0\), nghiệm là \(\pm i\). Dãy \(1,0,-1,0,\ldots\) tuần hoàn và bị chặn.

### Bài 5 — Truy hồi không thuần nhất

Giải:

\[
a_n=2a_{n-1}+3^n,\qquad a_0=1.
\]

**Đáp án:** Nghiệm thuần nhất \(C2^n\); nghiệm riêng \(3\cdot3^n\). Từ \(a_0=1\), \(C=-2\). Vậy:

\[
a_n=-2\cdot2^n+3\cdot3^n.
\]

### Bài 6 — Cộng hưởng

Giải:

\[
a_n=2a_{n-1}+2^n,\qquad a_0=0.
\]

**Gợi ý:** \(2\) là nghiệm đặc trưng, nên thử nghiệm riêng \(Kn2^n\).

**Đáp án:**

\[
a_n=n2^n.
\]

### Bài 7 — Đếm lời gọi đệ quy

Với Fibonacci đệ quy ngây thơ, gọi \(C_n\) là số lời gọi hàm, tính cả lời gọi hiện tại. Viết truy hồi và xác định bậc tăng trưởng.

**Đáp án:** \(C_0=C_1=1\), \(C_n=1+C_{n-1}+C_{n-2}\). Nghiệm có thành phần trội \(\varphi^n\), do đó \(C_n=\Theta(\varphi^n)\).

### Bài 8 — Nhận diện phương pháp phù hợp

Trong hai truy hồi sau, truy hồi nào phù hợp với phương trình đặc trưng tuyến tính hệ số hằng?

\[
T_1(n)=3T_1(n-1)-2T_1(n-2)+1
\]

\[
T_2(n)=2T_2(n/2)+n.
\]

**Đáp án:** \(T_1\) là truy hồi tuyến tính hệ số hằng theo các chỉ số lùi cố định. \(T_2\) là truy hồi chia để trị, thường giải bằng cây đệ quy hoặc định lý Master.

### Bài 9 — Xác định nghiệm trội

Một nghiệm tổng quát có dạng:

\[
a_n=5\cdot4^n-2\cdot2^n+7.
\]

Hãy xác định tốc độ tăng trưởng.

**Đáp án:** Thành phần \(5\cdot4^n\) trội vì \(4>2>1\), nên \(a_n=\Theta(4^n)\).

### Bài 10 — Nghiệm trội bị triệt tiêu

Một truy hồi có nghiệm tổng quát \(a_n=A3^n+B2^n\). Nếu điều kiện đầu làm \(A=0\) và \(B\neq0\), tốc độ tăng trưởng của dãy là gì?

**Đáp án:** Thành phần \(3^n\) không xuất hiện trong dãy cụ thể. Vì vậy \(a_n=\Theta(2^n)\), không phải \(\Theta(3^n)\).

## 16. Tiêu chí hoàn thành bài học

Bạn đã nắm được truy hồi tuyến tính hệ số hằng và phương trình đặc trưng khi có thể:

- Nhận diện truy hồi bậc \(k\) và xác định đủ điều kiện đầu.
- Phân biệt truy hồi thuần nhất với không thuần nhất.
- Lập đúng đa thức đặc trưng từ truy hồi.
- Viết nghiệm tổng quát cho các nghiệm phân biệt.
- Xử lý nghiệm lặp bằng các hạng \(n^jr^n\).
- Chuyển cặp nghiệm phức liên hợp thành biểu thức sin và cos thực.
- Dùng điều kiện đầu để tìm các hằng số.
- Tìm nghiệm riêng cho forcing hằng, đa thức hoặc hàm mũ.
- Xử lý cộng hưởng bằng cách nhân dạng đoán với lũy thừa thích hợp của \(n\).
- Xác định nghiệm trội và suy ra tốc độ tăng trưởng.
- Phân biệt truy hồi tuyến tính hệ số hằng với truy hồi chia để trị.
- Áp dụng phương pháp vào việc đếm lời gọi và phân tích chi phí thuật toán.

Phương trình đặc trưng cung cấp một cầu nối giữa cấu trúc đại số của truy hồi và tốc độ tăng trưởng của dãy. Nghiệm phân biệt tạo các thành phần lũy thừa; nghiệm lặp tạo thêm nhân tử đa thức theo \(n\); nghiệm phức tạo dao động. Sau khi dùng điều kiện đầu và xử lý số hạng không thuần nhất, ta có công thức của dãy và có thể xác định thành phần trội để phân tích tiệm cận một cách có căn cứ.
