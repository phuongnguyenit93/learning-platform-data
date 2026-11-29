# Phân biệt thao tác hình thức với yêu cầu hội tụ giải tích

Một biểu thức như \(A(x)=\sum_{n\ge0}a_nx^n\) có thể được nhìn theo hai cách: một cấu trúc đại số lưu dãy hệ số, hoặc một tổng vô hạn dùng để xác định giá trị số và hàm giải tích. Hai cách nhìn liên quan với nhau, nhưng có những điều kiện hợp lệ khác nhau.

Trong bài toán đếm, thường chỉ cần thao tác hình thức để tìm hệ số. Khi muốn thay \(x\) bằng một số, lấy giới hạn hay dùng tính chất của hàm giải tích để suy tăng trưởng, cần kiểm tra hội tụ và miền áp dụng của các định lý tương ứng.

## 1. Cùng ký hiệu, hai cách diễn giải

### 1.1. Chuỗi lũy thừa hình thức

Một chuỗi hình thức

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
\]

là một dãy hệ số được viết dưới dạng đại số. Có thể lấy hệ số trong một trường như \(\mathbb Q\), \(\mathbb R\) hoặc \(\mathbb C\). Ký hiệu tập các chuỗi là \(K[[x]]\), với \(K\) là trường hệ số đang dùng.

Ở đây:

- \(x\) là ký hiệu ghi chỉ số, chưa có giá trị số.
- Mỗi hệ số \(a_n\) được xác định riêng.
- Hai chuỗi bằng nhau khi mọi hệ số tương ứng bằng nhau.
- Không đặt yêu cầu tổng số \(\sum a_nx^n\) phải hội tụ tại một giá trị cụ thể của \(x\).

Ký hiệu \([x^n]A(x)=a_n\) chỉ là thao tác lấy hệ số.

### 1.2. Chuỗi lũy thừa như một tổng số

Nếu thay \(x\) bằng một số \(z\), biểu thức trở thành

\[
\sum_{n=0}^{\infty}a_nz^n.
\]

Tổng này có nghĩa theo cách thông thường nếu dãy tổng riêng

\[
S_N(z)=\sum_{n=0}^{N}a_nz^n
\]

có giới hạn hữu hạn khi \(N\to\infty\).

Trong cách nhìn giải tích, việc tồn tại hệ số cho mọi \(n\) chưa bảo đảm tổng riêng hội tụ. Ta phải xét kích thước các hệ số và giá trị \(z\).

## 2. Ví dụ nền tảng: chuỗi hình học

Xét

\[
G(x)=1+x+x^2+x^3+\cdots.
\]

Trong chuỗi hình thức:

\[
(1-x)G(x)=1.
\]

Hệ số tự do của tích là 1. Với mỗi bậc \(n\ge1\), hệ số là \(1-1=0\). Do đó:

\[
\boxed{G(x)=\frac1{1-x}}
\]

là một đẳng thức hình thức. Chứng minh không cần giả sử “\(x\) đủ nhỏ”; nó chỉ dùng từng hệ số của tích.

Nếu diễn giải bằng tổng số, ta có

\[
\sum_{n=0}^{\infty}z^n=\frac1{1-z}
\qquad\text{khi }\lvert z\rvert<1.
\]

Tại \(z=2\), các tổng riêng là

\[
1,3,7,15,31,\ldots
\]

và phân kỳ. Giá trị của biểu thức hữu tỉ \(1/(1-2)=-1\) không phải tổng thông thường của chuỗi \(1+2+4+\cdots\).

Biểu thức hữu tỉ có thể được xét ở những điểm ngoài đĩa hội tụ của khai triển ban đầu. Điều đó không làm cho chính khai triển ấy hội tụ tại các điểm đó.

## 3. Vì sao cộng và nhân hình thức không cần hội tụ?

Với

\[
A(x)=\sum_{n\ge0}a_nx^n,
\qquad
B(x)=\sum_{n\ge0}b_nx^n,
\]

phép cộng được định nghĩa theo từng hệ số:

\[
A(x)+B(x)=\sum_{n\ge0}(a_n+b_n)x^n.
\]

Tích được định nghĩa bằng tích Cauchy:

\[
A(x)B(x)=\sum_{n\ge0}c_nx^n,
\qquad
\boxed{c_n=\sum_{k=0}^{n}a_kb_{n-k}}.
\]

Với một \(n\) cố định, tổng tính \(c_n\) chỉ có \(n+1\) hạng. Đây là phép toán hữu hạn, dù hai chuỗi đầu vào có vô hạn hệ số.

Trong tổ hợp, \(a_kb_{n-k}\) có thể đếm cách ghép hai đối tượng có tổng kích thước \(n\). Chỉ có hữu hạn cách chia \(n\) thành hai số không âm, nên việc lấy hệ số không đòi hỏi hội tụ số.

### Khi xem là các hàm giải tích

Nếu \(A\) và \(B\) có bán kính hội tụ dương, tại điểm nằm bên trong cả hai đĩa hội tụ, các chuỗi hội tụ tuyệt đối. Khi đó phép nhân các tổng bằng tổng của tích Cauchy.

Ngoài miền ấy, không được lấy tính hợp lệ hình thức để tự kết luận tích các tổng số vẫn tồn tại. Muốn đổi thứ tự hoặc gom nhóm những tổng vô hạn số học, cần các điều kiện giải tích phù hợp.

## 4. Phép nghịch đảo: điều kiện đại số và điều kiện giải tích

Trong \(K[[x]]\), với \(K\) là một trường, chuỗi

\[
A(x)=a_0+a_1x+\cdots
\]

có nghịch đảo hình thức khi và chỉ khi \(a_0\ne0\).

Thật vậy, nếu \(A(x)B(x)=1\), hệ số tự do cho \(a_0b_0=1\), nên \(b_0=1/a_0\). Với \(n\ge1\):

\[
a_0b_n+\sum_{k=1}^{n}a_kb_{n-k}=0,
\]

nên

\[
\boxed{b_n=-\frac1{a_0}\sum_{k=1}^{n}a_kb_{n-k}}.
\]

Mỗi hệ số nghịch đảo được xác định bằng hữu hạn phép toán trên các hệ số trước. Không cần biết chuỗi \(A\) có hội tụ tại điểm nào khác 0 hay không.

Điều kiện “hệ số tự do khác 0” được phát biểu trên một trường. Với một vành hệ số tổng quát, cần hệ số tự do khả nghịch trong vành đó; chẳng hạn, một số nguyên khác 0 chưa chắc có nghịch đảo nguyên.

### Phân biệt với tính hội tụ của nghịch đảo

Nếu \(A\) thực sự xác định một hàm giải tích gần 0 và \(A(0)\ne0\), hàm \(1/A\) cũng giải tích trong một lân cận đủ nhỏ của 0. Khai triển Taylor của nó chính là nghịch đảo hình thức nói trên.

Tuy nhiên, miền hội tụ của nghịch đảo có thể nhỏ hơn. Ví dụ:

\[
A(x)=1-2x
\]

là đa thức, hội tụ tại mọi số, còn

\[
\frac1{1-2x}=\sum_{n\ge0}2^nx^n
\]

chỉ hội tụ khi \(\lvert x\rvert<1/2\). Điểm \(x=1/2\), nơi mẫu bằng 0, tạo giới hạn cho khai triển quanh 0.

## 5. Không phải mọi tổng vô hạn hình thức đều hợp lệ

Việc không yêu cầu hội tụ số không có nghĩa được phép cộng vô hạn biểu thức theo bất kỳ cách nào. Một điều kiện đủ thường dùng là: **ở mỗi bậc cố định, chỉ có hữu hạn hạng đóng góp**.

Ví dụ:

\[
\sum_{m=0}^{\infty}x^m
\]

hợp lệ hình thức vì mỗi hệ số nhận đúng một đóng góp. Ngược lại,

\[
\sum_{m=0}^{\infty}(1+x)
\]

không xác định một chuỗi trong \(\mathbb Q[[x]]\) theo cách cộng hệ số thông thường: hệ số tự do đòi hỏi tổng vô hạn \(1+1+1+\cdots\).

### Tích vô hạn trong bài toán phân hoạch

Biểu thức

\[
P(x)=\prod_{m=1}^{\infty}\frac1{1-x^m}
\]

có nghĩa hình thức. Muốn tìm hệ số bậc \(n\), những thừa số với \(m>n\) chỉ có thể đóng góp hạng tự do 1; mọi hạng không hằng của chúng đều có bậc vượt \(n\).

Vì vậy, hệ số bậc \(n\) được xác định từ hữu hạn thừa số đầu. Về tổ hợp, mỗi thừa số chọn số lần dùng phần có kích thước \(m\); hệ số đếm các phân hoạch của \(n\).

Đây là lý do đại số để tích vô hạn có nghĩa. Nếu muốn thay \(x\) bằng một số và tính giá trị của tích vô hạn, phải xét thêm hội tụ giải tích; tính hữu hạn của từng hệ số không tự cung cấp giá trị số đó.

## 6. Hợp thành chuỗi: một điều kiện hình thức quan trọng

Xét phép thế

\[
A(B(x))=\sum_{k\ge0}a_kB(x)^k.
\]

Nếu \(B(0)=0\), phép hợp thành được xác định hình thức. Bởi vì \(B(x)^k\) có bậc thấp nhất ít nhất \(k\), hệ số bậc \(n\) chỉ nhận đóng góp từ các \(k\le n\).

Ví dụ:

\[
A(t)=\sum_{k\ge0}t^k,
\qquad B(x)=2x,
\]

cho phép thế hình thức

\[
A(2x)=\sum_{k\ge0}2^kx^k=\frac1{1-2x}.
\]

Nếu \(B(0)\ne0\) và \(A\) có vô hạn hạng, không được tự động thực hiện phép thế theo quy tắc hữu hạn hệ số. Chẳng hạn, với \(B(x)=1+x\), hệ số tự do của \(\sum_{k\ge0}(1+x)^k\) đòi hỏi cộng vô hạn số 1.

Có những trường hợp đặc biệt vẫn định nghĩa được phép thế bằng thông tin bổ sung, hoặc khi \(A\) là đa thức. Điều cần tránh là coi phép hợp thành của hai chuỗi vô hạn bất kỳ luôn hợp lệ.

Về giải tích, cần \(B(x)\) nằm trong miền hội tụ của \(A\) tại những điểm đang xét. Nếu cả hai khai triển có miền hội tụ dương quanh 0, điều kiện phù hợp này cho phép xác định hợp hàm trong một lân cận đủ nhỏ.

## 7. Bán kính hội tụ nói điều gì?

Với một chuỗi lũy thừa số phức \(\sum a_nz^n\), tồn tại bán kính hội tụ \(R\in[0,\infty]\):

- Nếu \(\lvert z\rvert<R\), chuỗi hội tụ tuyệt đối.
- Nếu \(\lvert z\rvert>R\), chuỗi phân kỳ.
- Nếu \(\lvert z\rvert=R\), cần xét riêng từng điểm biên.

Công thức Cauchy–Hadamard là

\[
\frac1R=\limsup_{n\to\infty}\lvert a_n\rvert^{1/n}.
\]

Nếu giới hạn trên bằng 0 thì \(R=\infty\); nếu bằng \(\infty\) thì \(R=0\).

Một số ví dụ:

| Hệ số \(a_n\) | Bán kính hội tụ | Giải thích ngắn |
|---|---:|---|
| \(1\) | 1 | Chuỗi hình học |
| \(2^n\) | \(1/2\) | Căn bậc \(n\) của hệ số bằng 2 |
| \(1/n!\) | \(\infty\) | Tỉ số trị tuyệt đối hai hạng liên tiếp tiến về 0 với mọi \(z\) cố định |
| \(n!\) | 0 | Tỉ số trị tuyệt đối hai hạng liên tiếp tăng không giới hạn khi \(z\ne0\) |

Trong đĩa hội tụ mở, chuỗi xác định một hàm giải tích và là khai triển Taylor của hàm đó quanh 0. Chính miền mở này cho phép áp dụng nhiều định lý về đạo hàm, tích và tính duy nhất của khai triển.

### Không có một quy tắc chung cho mọi điểm biên

Xét

\[
L(z)=\sum_{n=1}^{\infty}\frac{z^n}{n}.
\]

Chuỗi có bán kính 1. Tại \(z=1\), nó là chuỗi điều hòa, phân kỳ. Tại \(z=-1\), nó là chuỗi điều hòa luân phiên, hội tụ.

Vì vậy, biết \(R=1\) không đủ để kết luận tất cả điểm có trị tuyệt đối 1 đều hội tụ hoặc đều phân kỳ.

## 8. Hàm sinh hợp lệ dù bán kính hội tụ bằng 0

Số hoán vị của \(n\) phần tử là \(n!\). Hàm sinh thông thường

\[
A(x)=\sum_{n=0}^{\infty}n!x^n
\]

là một chuỗi hình thức hoàn toàn hợp lệ.

Tại một số \(z\ne0\), tỉ số trị tuyệt đối giữa hai hạng liên tiếp là

\[
\frac{(n+1)!\lvert z\rvert^{n+1}}{n!\lvert z\rvert^n}
=(n+1)\lvert z\rvert.
\]

Tỉ số tăng vượt 1 và tiếp tục tăng, nên các hạng không tiến về 0; chuỗi phân kỳ. Bán kính hội tụ là 0. Tại \(z=0\), tổng có giá trị 1, nhưng không có đĩa mở quanh 0 trên đó chuỗi xác định một hàm bằng phép lấy tổng.

Điều đó không cản trở việc đếm hoặc thao tác hệ số. Từ \(a_n=na_{n-1}\), \(a_0=1\), ta có đẳng thức hình thức

\[
\boxed{A(x)=1+xA(x)+x^2A'(x)}.
\]

Kiểm tra hệ số bậc \(n\ge1\): vế phải đóng góp \(a_{n-1}+(n-1)a_{n-1}=na_{n-1}\). Tại bậc 1, hạng đạo hàm đóng góp 0 và công thức vẫn đúng.

Đẳng thức này có ý nghĩa theo hệ số, dù không thể diễn giải hai vế bằng các tổng hội tụ tại một \(z\ne0\).

## 9. Đạo hàm và tích phân: hợp lệ hình thức, nhưng cẩn thận ở biên

Đạo hàm hình thức được định nghĩa bởi

\[
A'(x)=\sum_{n=1}^{\infty}na_nx^{n-1}.
\]

Tích phân hình thức với hằng số tích phân đã chọn được định nghĩa bằng cách chia hệ số bậc \(n\) cho \(n+1\) và tăng bậc lên 1. Trên các trường \(\mathbb Q,\mathbb R,\mathbb C\), các phép chia này hợp lệ.

Những quy tắc đại số như tính tuyến tính và quy tắc đạo hàm tích đều đúng hình thức. Chúng được kiểm tra từ công thức hệ số, không cần hội tụ số.

Nếu chuỗi ban đầu có bán kính hội tụ dương \(R\), có thể đạo hàm và tích phân từng hạng trong đĩa mở \(\lvert z\rvert<R\); bán kính hội tụ được giữ nguyên. Tại biên, kết luận này không tự động cho phép làm tương tự.

Ví dụ, chuỗi \(L(z)=\sum_{n\ge1}z^n/n\) hội tụ tại \(z=-1\). Nhưng chuỗi đạo hàm là

\[
\sum_{n=1}^{\infty}z^{n-1},
\]

và tại \(z=-1\), các hạng luân phiên giữa 1 và \(-1\), không tiến về 0. Chuỗi đạo hàm phân kỳ tại đó.

Hội tụ của chuỗi gốc tại một điểm biên không bảo đảm có thể lấy đạo hàm bằng cách thế điểm đó vào chuỗi đạo hàm.

## 10. Cầu nối giữa hai cách nhìn

Nếu hai chuỗi hình thức bằng nhau và đều có bán kính hội tụ dương, chúng xác định cùng một hàm trên miền mở mà cả hai cùng hội tụ. Ngược lại, hai hàm giải tích bằng nhau gần tâm khai triển có cùng các hệ số Taylor tại tâm đó.

Nhờ vậy, một đẳng thức tổ hợp có thể được chứng minh hình thức rồi diễn giải giải tích trên miền phù hợp. Tuy nhiên, mỗi bước chuyển từ hệ số sang giá trị số vẫn phải có căn cứ về hội tụ.

Các phép toán cũng có thể làm thay đổi miền của biểu thức thu được. Chẳng hạn:

\[
(1-x)\sum_{n\ge0}x^n=1
\]

đúng hình thức. Về giải tích, chuỗi trong vế trái ban đầu chỉ hội tụ khi \(\lvert x\rvert<1\), còn kết quả rút gọn 1 có thể được xét tại mọi số. Việc rút gọn tạo ra một biểu thức có miền rộng hơn không mở rộng miền hội tụ của chuỗi hình học.

Tương tự, tổng hoặc tích có thể hội tụ trên miền rộng hơn sau triệt tiêu. Bán kính của kết quả không nhất thiết đúng bằng bán kính nhỏ nhất của các chuỗi đầu vào; đó là một miền an toàn để thực hiện phép toán, không phải luôn là miền tối đa.

## 11. Tính hữu hạn hệ số và tính toán cắt bậc

Nếu chỉ cần các hệ số từ bậc 0 đến bậc \(N\), phép cộng và nhân chuỗi hình thức có thể bỏ mọi hạng bậc lớn hơn \(N\). Các hạng ấy không thể đóng góp trở lại bậc thấp vì số mũ đều không âm.

Ví dụ, hệ số tích có thể tính bằng thuật toán hữu hạn:

```text
for n = 0, ..., N:
    c[n] = 0
    for k = 0, ..., n:
        c[n] += a[k] * b[n - k]
```

Đây là \(O(N^2)\) phép toán trên hệ số, không liên quan đến việc chọn một giá trị số cho \(x\).

Tuy nhiên, **cắt bậc hình thức không tự tạo một đánh giá sai số số học**. Để dùng đa thức cắt ngắn xấp xỉ \(A(z)\), phải biết tổng số hội tụ tại \(z\) và có cách chặn phần đuôi.

Với chuỗi hình học và \(\lvert z\rvert<1\), phần đuôi có công thức

\[
\sum_{n=N+1}^{\infty}z^n=\frac{z^{N+1}}{1-z}.
\]

Với chuỗi \(\sum n!z^n\) tại \(z\ne0\), không có tổng hội tụ theo nghĩa thông thường để gọi đa thức cắt ngắn là xấp xỉ tổng đó.

## 12. Chọn cách nhìn theo mục tiêu

| Mục tiêu | Điều cần kiểm tra |
|---|---|
| Tìm số cấu hình kích thước \(n\) | Phép toán hình thức và việc mỗi hệ số được xác định hợp lệ |
| Chuyển truy hồi thành phương trình hàm sinh | Cận chỉ số, điều kiện đầu, các phép dịch và phép chia hình thức |
| Thay \(x=z\) để tính giá trị | Hội tụ tại \(z\) và miền hợp lệ của đẳng thức dùng |
| Nhân hoặc đổi thứ tự tổng số vô hạn | Những điều kiện bảo đảm phép chuyển là hợp lệ, thường dùng hội tụ tuyệt đối |
| Đạo hàm từng hạng | Trong đĩa hội tụ mở; tại biên cần lập luận riêng |
| Xấp xỉ bằng hữu hạn hạng | Hội tụ và đánh giá phần dư tại điểm xét |
| Suy tăng trưởng bằng tính chất giải tích | Các giả thiết giải tích cụ thể, không chỉ một đẳng thức hình thức |

Ví dụ, nếu \(p_n\) là phân phối xác suất trên các số nguyên không âm, \(p_n\ge0\) và \(\sum p_n=1\), thì \(\sum p_nz^n\) hội tụ tuyệt đối khi \(\lvert z\rvert\le1\), vì \(\sum\lvert p_nz^n\rvert\le1\). Khi đó, thay \(z=1\) có cơ sở từ điều kiện chuẩn hóa. Không nên áp dụng cùng kết luận cho một hàm sinh đếm có vô hạn đối tượng mà không kiểm tra tổng hệ số.

## 13. Bài tập tự luyện có lời giải

### Bài 1. Đẳng thức hình thức và giá trị số

Đẳng thức \(\sum_{n\ge0}3^nx^n=1/(1-3x)\) đúng theo nghĩa nào? Có được thay \(x=1\) vào tổng không?

**Lời giải:** đẳng thức đúng hình thức vì vế phải là nghịch đảo của \(1-3x\). Theo nghĩa tổng số, nó đúng khi \(\lvert x\rvert<1/3\). Tại \(x=1\), các hạng \(3^n\) không tiến về 0, nên tổng phân kỳ. Giá trị hữu tỉ \(-1/2\) không phải tổng thông thường của chuỗi đó.

### Bài 2. Chuỗi không hội tụ vẫn có hệ số tích

Cho \(A(x)=\sum_{n\ge0}n!x^n\). Tìm hệ số bậc 2 của \(A(x)^2\) mà không thay giá trị cho \(x\).

**Lời giải:**

\[
[x^2]A(x)^2=0!2!+1!1!+2!0!=2+1+2=5.
\]

Tổng hệ số hữu hạn nên phép tính hợp lệ hình thức dù bán kính hội tụ của \(A\) bằng 0.

### Bài 3. Điều kiện nghịch đảo

Trong \(\mathbb Q[[x]]\), các chuỗi \(2+x\) và \(x+x^2\) có nghịch đảo không?

**Lời giải:** \(2+x\) có vì hệ số tự do là 2, khác 0 và có nghịch đảo trong \(\mathbb Q\). Chuỗi \(x+x^2\) không có nghịch đảo trong chuỗi lũy thừa thông thường vì hệ số tự do bằng 0.

### Bài 4. Tổng vô hạn nào có nghĩa hình thức?

So sánh \(\sum_{m\ge1}x^m\) và \(\sum_{m\ge1}(1+x^m)\).

**Lời giải:** tổng đầu hợp lệ vì mỗi bậc dương nhận một đóng góp. Tổng sau không được xác định theo phép cộng hệ số thông thường trong \(\mathbb Q[[x]]\), vì hệ số tự do đòi hỏi tổng vô hạn số 1.

### Bài 5. Tại sao phải xét riêng điểm biên?

Chuỗi \(\sum_{n\ge1}z^n/n\) có bán kính hội tụ 1. Từ thông tin đó có kết luận được hội tụ tại \(z=1\) không?

**Lời giải:** không. Định lý bán kính hội tụ không quyết định tại biên. Trong ví dụ này, \(z=1\) cho chuỗi điều hòa phân kỳ, còn \(z=-1\) cho chuỗi luân phiên hội tụ.

### Bài 6. Hợp thành và hệ số tự do

Với \(A(t)=\sum_{k\ge0}t^k\), vì sao \(A(x^2)\) hợp lệ hình thức nhưng không thể tự động định nghĩa \(A(1+x)\) bằng cùng quy tắc hữu hạn hệ số?

**Lời giải:** \((x^2)^k\) có bậc thấp nhất \(2k\), nên ở mỗi bậc chỉ hữu hạn \(k\) đóng góp. Trong \((1+x)^k\), hệ số tự do luôn là 1, nên tổng theo mọi \(k\) yêu cầu cộng vô hạn số 1 ngay tại bậc 0.

Sự phân biệt cốt lõi là mục tiêu đang xét: thao tác hình thức hỏi một hệ số được tạo ra bằng những phép toán nào; giải tích hỏi một tổng vô hạn có xác định giá trị và hàm trên miền nào. Giữ rõ hai câu hỏi giúp dùng hàm sinh chính xác trong cả lập luận đếm lẫn phân tích định lượng.
