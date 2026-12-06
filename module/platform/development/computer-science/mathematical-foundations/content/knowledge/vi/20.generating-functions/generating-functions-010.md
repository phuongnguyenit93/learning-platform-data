# Phân biệt thao tác hình thức với yêu cầu hội tụ giải tích

## 1. Hai cách hiểu của một hàm sinh

Trong toán rời rạc, hàm sinh là công cụ biểu diễn một dãy số bằng các hệ số của một chuỗi lũy thừa. Với dãy \((a_n)_{n\ge0}\), ta viết

\[
A(x)=\sum_{n\ge0}a_nx^n.
\]

Biểu thức này có thể được hiểu theo hai cách khác nhau:

- **Hàm sinh hình thức:** \(A(x)\) là một dãy hệ số được viết dưới dạng chuỗi. Ta thao tác trên hệ số theo các quy tắc đại số, không cần gán giá trị số cho \(x\) và không yêu cầu chuỗi hội tụ.
- **Chuỗi lũy thừa giải tích:** \(A(x)\) được xem là một tổng vô hạn tại các giá trị cụ thể của \(x\). Khi đó phải xác định miền hội tụ và kiểm tra điều kiện để các phép biến đổi giữ nguyên giá trị của tổng.

Hai cách hiểu này thường dùng cùng ký hiệu, nhưng câu hỏi mà chúng trả lời khác nhau. Hàm sinh hình thức giúp mã hóa và giải các quan hệ rời rạc bằng đại số hệ số. Cách hiểu giải tích cho phép đánh giá chuỗi, nghiên cứu hàm số, tốc độ tăng trưởng và ước lượng hệ số.

Trong nền tảng toán học cho khoa học máy tính, việc phân biệt hai cách hiểu giúp ta biến dãy số và truy hồi thành biểu thức đại số mà không đưa ra kết luận sai về giá trị của một chuỗi vô hạn.

## 2. Hàm sinh hình thức

Cho \(R\) là một vành hệ số, chẳng hạn \(\mathbb Z\), \(\mathbb Q\), \(\mathbb R\) hoặc \(\mathbb C\). Một chuỗi lũy thừa hình thức là biểu thức

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
=\sum_{n\ge0}a_nx^n,\qquad a_n\in R.
\]

Tập hợp các chuỗi như vậy được ký hiệu \(R[[x]]\). Trong cách hiểu hình thức, \(x\) là ký hiệu đại số. Ta không cần hỏi \(x\) bằng bao nhiêu, cũng không cần cộng vô hạn số thực hoặc số phức.

Hai chuỗi hình thức bằng nhau khi và chỉ khi các hệ số cùng bậc bằng nhau:

\[
A(x)=B(x)
\quad\Longleftrightarrow\quad
a_n=b_n\ \text{với mọi }n\ge0.
\]

Đây là tiêu chuẩn quan trọng nhất để chứng minh một đẳng thức hình thức: so sánh hệ số, hoặc biến đổi đại số bằng những phép toán đã được định nghĩa trên chuỗi.

### 2.1. Cộng và nhân hình thức

Với

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n,
\]

tổng được xác định theo từng hệ số:

\[
A(x)+B(x)=\sum_{n\ge0}(a_n+b_n)x^n.
\]

Tích được xác định bằng tích Cauchy:

\[
A(x)B(x)=\sum_{n\ge0}c_nx^n,
\qquad
c_n=\sum_{k=0}^{n}a_kb_{n-k}.
\]

Điểm đáng chú ý là với mỗi bậc \(n\), tổng tính \(c_n\) chỉ có \(n+1\) số hạng. Vì vậy, mỗi hệ số của tích được xác định bằng một phép cộng hữu hạn; không cần giả định hội tụ của một tổng vô hạn tại một giá trị \(x\) nào đó.

**Ví dụ.** Xét

\[
A(x)=1+x+x^2+\cdots,\qquad B(x)=1-x.
\]

Hệ số bậc 0 của tích bằng 1. Với mọi bậc \(n\ge1\), hệ số là \(1-1=0\). Do đó, trong \(R[[x]]\),

\[
\boxed{(1-x)(1+x+x^2+\cdots)=1}.
\]

Đây là đẳng thức hình thức, được chứng minh bằng hệ số.

### 2.2. Đạo hàm và tích phân hình thức

Đạo hàm hình thức được định nghĩa bởi

\[
A'(x)=\sum_{n\ge1}na_nx^{n-1}.
\]

Nếu hệ số thuộc \(\mathbb Q\), \(\mathbb R\) hoặc \(\mathbb C\), tích phân hình thức với hằng số tích phân bằng 0 được định nghĩa bởi

\[
\int A(x)\,dx
=\sum_{n\ge0}\frac{a_n}{n+1}x^{n+1}.
\]

Các phép toán này chỉ thay đổi hệ số và số mũ. Chúng không yêu cầu chuỗi ban đầu hội tụ. Khi làm việc trên một vành có đặc số dương, cần chú ý phép chia cho \(n+1\) có thể không tồn tại; vì thế định nghĩa tích phân như trên cần một trường hệ số phù hợp hoặc điều kiện khả nghịch tương ứng.

### 2.3. Nghịch đảo hình thức

Một chuỗi \(A(x)\) có nghịch đảo nhân hình thức khi hệ số tự do \(a_0\) khả nghịch trong vành hệ số. Nếu

\[
A(x)B(x)=1,\qquad B(x)=\sum_{n\ge0}b_nx^n,
\]

thì so sánh hệ số cho ta

\[
b_0=a_0^{-1}
\]

và với \(n\ge1\),

\[
b_n=-a_0^{-1}\sum_{k=1}^{n}a_kb_{n-k}.
\]

Như vậy, các hệ số của nghịch đảo được xác định lần lượt bằng một truy hồi hữu hạn.

**Ví dụ.** Vì hệ số tự do của \(1-x\) bằng 1, chuỗi này có nghịch đảo hình thức:

\[
\frac{1}{1-x}=1+x+x^2+\cdots
\]

Dấu phân số ở đây biểu thị nghịch đảo trong vành chuỗi hình thức. Nó chưa khẳng định rằng tổng vô hạn có giá trị tại mọi số \(x\).

### 2.4. Hợp thành hình thức

Cho

\[
F(x)=\sum_{n\ge0}a_nx^n,\qquad
G(x)=\sum_{n\ge0}b_nx^n.
\]

Hợp thành \(F(G(x))\) được xác định một cách hình thức nếu \(G(0)=0\), tức là \(b_0=0\). Khi đó, lũy thừa \(G(x)^k\) có bậc thấp nhất ít nhất là \(k\). Vì vậy, hệ số của \(x^n\) trong

\[
F(G(x))=\sum_{k\ge0}a_kG(x)^k
\]

chỉ nhận đóng góp từ \(k\le n\), nên được tính bằng một tổng hữu hạn.

Nếu \(G(0)\ne0\), một hệ số thấp của biểu thức trên có thể nhận đóng góp từ vô hạn giá trị \(k\). Tổng đó không tự động có nghĩa trong \(R[[x]]\). Trường hợp \(F\) là đa thức thì phép hợp thành vẫn được xác định vì chỉ có hữu hạn số hạng.

## 3. Hội tụ của chuỗi lũy thừa

Khi xem chuỗi

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

là một chuỗi số tại \(x\in\mathbb C\), ta cần xét tổng riêng

\[
S_N(x)=\sum_{n=0}^{N}a_nx^n.
\]

Chuỗi hội tụ tại \(x\) nếu dãy tổng riêng \(S_N(x)\) có giới hạn hữu hạn khi \(N\to\infty\). Nếu không có giới hạn đó, chuỗi phân kỳ tại \(x\).

### 3.1. Bán kính hội tụ

Mọi chuỗi lũy thừa phức đều có một bán kính hội tụ \(R\), với \(0\le R\le\infty\). Công thức Cauchy–Hadamard cho biết

\[
\boxed{
\frac{1}{R}=\limsup_{n\to\infty}|a_n|^{1/n}
}.
\]

Quy ước \(1/0=\infty\) và \(1/\infty=0\).

- Nếu \(|x|<R\), chuỗi hội tụ tuyệt đối.
- Nếu \(|x|>R\), chuỗi phân kỳ.
- Nếu \(|x|=R\), công thức bán kính không kết luận được; phải xét từng điểm biên riêng.

Vì thế, bán kính hội tụ xác định một đĩa mở quanh gốc tọa độ, nhưng không tự quyết định điều gì xảy ra trên đường tròn biên.

### 3.2. Ví dụ về các miền hội tụ khác nhau

**Chuỗi hình học.** Với

\[
A(x)=1+x+x^2+\cdots,
\]

ta có \(a_n=1\), nên bán kính hội tụ bằng 1. Chuỗi hội tụ tuyệt đối khi \(|x|<1\), và khi đó

\[
\sum_{n\ge0}x^n=\frac{1}{1-x}.
\]

Nếu \(|x|\ge1\), số hạng \(x^n\) không tiến về 0 (trên đường tròn đơn vị có môđun bằng 1), nên chuỗi phân kỳ. Công thức phân số vẫn có thể được xem như một hàm hữu tỉ ở nhiều điểm khác, nhưng tại các điểm ngoài đĩa hội tụ, nó không phải là tổng của chuỗi hình học ban đầu.

**Chuỗi có bán kính bằng 0.** Xét

\[
B(x)=\sum_{n\ge0}n!x^n.
\]

Ta có \(\limsup (n!)^{1/n}=\infty\), nên bán kính hội tụ bằng 0. Chuỗi này vẫn là một phần tử hợp lệ của \(\mathbb R[[x]]\) hoặc \(\mathbb C[[x]]\), nhưng không hội tụ tại bất kỳ \(x\ne0\) nào. Đây là ví dụ trực tiếp cho thấy một chuỗi hình thức không nhất thiết xác định một hàm giải tích trong lân cận gốc.

**Điểm biên cần xét riêng.** Chuỗi

\[
\sum_{n\ge1}\frac{(-1)^{n+1}}{n}x^n
\]

có bán kính hội tụ 1. Tại \(x=1\), chuỗi hội tụ có điều kiện; tại \(x=-1\), chuỗi trở thành chuỗi điều hòa âm và phân kỳ. Hai điểm có cùng môđun nhưng hành vi khác nhau.

## 4. Khi nào các phép biến đổi giải tích hợp lệ?

Trong đĩa \(|x|<R\), chuỗi lũy thừa hội tụ tuyệt đối và hội tụ đều trên mọi đĩa đóng nhỏ hơn. Các tính chất này cho phép thực hiện nhiều phép biến đổi quen thuộc của giải tích.

### 4.1. Cộng và nhân

Nếu hai chuỗi lũy thừa có bán kính hội tụ lần lượt là \(R_A\) và \(R_B\), tổng của chúng hội tụ trong miền giao của hai đĩa hội tụ. Tích có thể được tính bằng tích Cauchy trong miền đó:

\[
A(x)B(x)
=\sum_{n\ge0}
\left(\sum_{k=0}^{n}a_kb_{n-k}\right)x^n.
\]

Ở đây, tính hội tụ tuyệt đối bảo đảm việc nhóm và sắp xếp lại các số hạng là hợp lệ. Trong đại số hình thức, tích Cauchy hợp lệ vì mỗi hệ số chỉ là tổng hữu hạn; trong giải tích, ta còn cần bảo đảm tổng chuỗi có nghĩa và việc đổi thứ tự không làm thay đổi giá trị.

### 4.2. Đạo hàm và tích phân từng số hạng

Trong đĩa hội tụ, chuỗi lũy thừa có thể được đạo hàm từng số hạng:

\[
A'(x)=\sum_{n\ge1}na_nx^{n-1}.
\]

Chuỗi đạo hàm có cùng bán kính hội tụ với chuỗi ban đầu. Tương tự, tích phân từng số hạng trên một miền nằm trong đĩa hội tụ cho

\[
\int_0^x A(t)\,dt
=\sum_{n\ge0}\frac{a_n}{n+1}x^{n+1}.
\]

Đây là các định lý giải tích về chuỗi lũy thừa. Chúng giải thích vì sao kết quả đạo hàm và tích phân hình thức cũng là biểu diễn Taylor của các hàm tương ứng trong miền hội tụ.

### 4.3. Nghịch đảo và phép chia

Nếu \(A(x)\) hội tụ gần 0 và \(a_0\ne0\), hàm \(A(x)\) liên tục tại 0 nên khác 0 trong một lân cận đủ nhỏ của 0. Vì vậy, hàm \(1/A(x)\) giải tích trong lân cận đó và có khai triển Taylor.

Các hệ số Taylor của nghịch đảo giải tích trùng với các hệ số được tìm bằng truy hồi nghịch đảo hình thức. Kết luận này cần điều kiện \(a_0\ne0\) và miền lân cận mà mẫu số không bằng 0.

### 4.4. Hợp thành

Trong đại số hình thức, điều kiện \(G(0)=0\) bảo đảm mỗi hệ số của \(F(G(x))\) chỉ phụ thuộc hữu hạn hệ số của \(F\) và \(G\).

Trong giải tích, ta còn phải bảo đảm \(F\) hội tụ tại các giá trị \(G(x)\) đang xét. Một điều kiện đủ thường dùng là \(F\) hội tụ trong \(|z|<R_F\), \(G\) giải tích gần 0, \(G(0)=0\), và chọn một lân cận đủ nhỏ sao cho \(|G(x)|<R_F\). Khi đó phép hợp thành xác định một hàm giải tích gần 0.

## 5. Một đẳng thức hình thức không cho phép tùy ý thay giá trị

Đẳng thức

\[
(1-x)(1+x+x^2+\cdots)=1
\]

đúng trong vành chuỗi hình thức. Khi xét chuỗi như tổng giải tích, ta chỉ có

\[
1+x+x^2+\cdots=\frac{1}{1-x}
\qquad\text{khi }|x|<1.
\]

Nếu thay \(x=2\), vế phải của biểu thức hữu tỉ bằng \(-1\), nhưng chuỗi

\[
1+2+4+8+\cdots
\]

phân kỳ vì các số hạng không tiến về 0. Do đó, không thể nói chuỗi này có tổng bằng \(-1\) tại \(x=2\).

Hàm hữu tỉ \(1/(1-x)\) có thể được xác định tại \(x=2\). Việc mở rộng biểu thức hàm sang điểm đó là một thao tác giải tích riêng; nó không biến chuỗi hình học ban đầu thành chuỗi hội tụ tại điểm ấy.

Đây là một phân biệt quan trọng:

- **Đẳng thức hình thức** so sánh hệ số của hai chuỗi.
- **Đẳng thức hàm giải tích** so sánh giá trị của hai hàm trong một miền mà các chuỗi liên quan hội tụ.
- **Tiếp tục giải tích** có thể mở rộng một hàm ra ngoài đĩa hội tụ ban đầu, nhưng không khẳng định chuỗi Taylor gốc hội tụ tại mọi điểm được mở rộng tới.

## 6. Ví dụ: hàm sinh hình thức của dãy Fibonacci

Cho dãy Fibonacci được định nghĩa bởi

\[
F_0=0,\qquad F_1=1,\qquad
F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

Đặt hàm sinh hình thức

\[
F(x)=\sum_{n\ge0}F_nx^n.
\]

Từ truy hồi, ta có

\[
\begin{aligned}
F(x)
&=x+\sum_{n\ge2}(F_{n-1}+F_{n-2})x^n\\
&=x+xF(x)+x^2F(x).
\end{aligned}
\]

Các phép dịch chỉ số và nhân với \(x\) đều hợp lệ trong vành chuỗi hình thức. Chuyển vế:

\[
(1-x-x^2)F(x)=x.
\]

Vì hệ số tự do của \(1-x-x^2\) bằng 1, nó có nghịch đảo hình thức. Do đó,

\[
\boxed{F(x)=\frac{x}{1-x-x^2}}
\]

là một đẳng thức hình thức. Khai triển vế phải tại 0 có các hệ số lần lượt là \(0,1,1,2,3,5,8,\ldots\), đúng với dãy Fibonacci.

Nếu xét giải tích phức, mẫu số bằng 0 tại hai nghiệm

\[
x=\frac{-1+\sqrt5}{2},\qquad
x=\frac{-1-\sqrt5}{2}.
\]

Điểm kỳ dị gần gốc nhất có môđun \((\sqrt5-1)/2\), nên chuỗi Taylor của hàm sinh có bán kính hội tụ

\[
R=\frac{\sqrt5-1}{2}.
\]

Vì vậy, biểu thức hữu tỉ và chuỗi Fibonacci có cùng giá trị trong đĩa \(|x|<R\). Ngoài đĩa này, không thể mặc nhiên xem chuỗi Fibonacci là một tổng hội tụ chỉ vì biểu thức hữu tỉ vẫn có thể tính được tại một điểm. Chẳng hạn, tại \(x=1\), chuỗi \(\sum F_n\) phân kỳ, dù biểu thức hữu tỉ \(x/(1-x-x^2)\) có giá trị \(-1\).

Ví dụ này cho thấy cách làm thường gặp trong tổ hợp: trước tiên giải bài toán ở mức hệ số bằng đại số hình thức; sau đó, nếu cần đánh giá chuỗi hoặc tốc độ tăng trưởng, mới phân tích bán kính hội tụ và các điểm kỳ dị.

## 7. Từ bán kính hội tụ đến tốc độ tăng trưởng hệ số

Hội tụ giải tích còn cung cấp thông tin về độ lớn của hệ số. Nếu chuỗi có bán kính hội tụ \(R>0\), công thức Cauchy–Hadamard cho

\[
\limsup_{n\to\infty}|a_n|^{1/n}=\frac1R.
\]

Do đó, bán kính hội tụ cho biết tốc độ tăng trưởng theo căn bậc \(n\) của hệ số. Nếu một hàm sinh có điểm kỳ dị gần gốc, điểm đó thường chi phối tốc độ tăng trưởng tiệm cận của các hệ số.

Tuy nhiên, chỉ biết bán kính hội tụ thường chưa đủ để suy ra một công thức tiệm cận chính xác. Muốn có thêm thừa số đa thức hoặc hằng số chính xác, ta cần phân tích dạng điểm kỳ dị và hành vi của hàm gần điểm đó. Đây là lý do phương pháp hàm sinh giải tích thường kết hợp đại số hình thức với các định lý của giải tích phức.

## 8. Quy trình kiểm tra một phép biến đổi hàm sinh

Khi biến đổi một hàm sinh, hãy xác định rõ mục tiêu của phép tính:

1. **Chỉ cần tìm hệ số hoặc giải truy hồi:** làm việc trong \(R[[x]]\). Kiểm tra từng phép toán có được định nghĩa hình thức hay không, đặc biệt là nghịch đảo và hợp thành.
2. **Muốn thay \(x\) bằng một giá trị cụ thể:** xác định bán kính hội tụ và kiểm tra điểm đó nằm trong miền hội tụ.
3. **Muốn nhân hai chuỗi như các tổng vô hạn:** kiểm tra hội tụ tuyệt đối hoặc điều kiện phù hợp để áp dụng tích Cauchy.
4. **Muốn đạo hàm hoặc tích phân chuỗi:** xác định miền hội tụ và dùng định lý đạo hàm, tích phân từng số hạng.
5. **Muốn hợp thành hai hàm:** kiểm tra điều kiện hình thức \(G(0)=0\) nếu thao tác trong \(R[[x]]\), đồng thời kiểm tra miền giá trị của \(G\) nằm trong miền hội tụ của \(F\) khi làm giải tích.
6. **Muốn dùng biểu thức hữu tỉ ngoài đĩa hội tụ:** phân biệt giá trị của hàm hữu tỉ hoặc phần tiếp tục giải tích với tổng của chuỗi Taylor ban đầu.

Một cách trình bày chặt chẽ là ghi rõ “đẳng thức trong \(R[[x]]\)” cho lập luận hệ số, hoặc ghi rõ miền \(|x|<R\) cho đẳng thức giữa các hàm được biểu diễn bằng chuỗi hội tụ.

## 9. Bài tập tự kiểm tra

**Bài 1.** Giải thích vì sao tích của hai chuỗi hình thức được xác định mà không cần điều kiện hội tụ. Hãy viết công thức hệ số bậc \(n\) của tích.

**Bài 2.** Tìm bán kính hội tụ của chuỗi

\[
\sum_{n\ge0}3^nx^n.
\]

Chuỗi có hội tụ tại \(x=1/3\) không?

**Bài 3.** Xét chuỗi \(\sum_{n\ge0}n!x^n\). Chuỗi có phải là một hàm sinh hình thức hợp lệ không? Bán kính hội tụ của nó bằng bao nhiêu?

**Bài 4.** Từ truy hồi Fibonacci, giải thích vì sao phép biến đổi thành

\[
(1-x-x^2)F(x)=x
\]

hợp lệ trong vành chuỗi hình thức. Vì sao kết quả không cho phép kết luận chuỗi \(\sum F_n\) hội tụ tại \(x=1\)?

**Đáp án kiểm tra:**

- Bài 1: Hệ số bậc \(n\) là \(\sum_{k=0}^{n}a_kb_{n-k}\), một tổng hữu hạn.
- Bài 2: \(R=1/3\). Tại \(x=1/3\), chuỗi trở thành \(\sum 1\), nên phân kỳ.
- Bài 3: Có. Mọi dãy hệ số đều xác định một chuỗi hình thức; bán kính hội tụ bằng 0.
- Bài 4: Nhân với \(x\) chỉ dịch chỉ số hệ số và mỗi hệ số trong phép cộng được xác định bằng hữu hạn số hạng. Tại \(x=1\), số hạng \(F_n\) không tiến về 0 nên chuỗi phân kỳ.

Phân biệt hình thức và giải tích giúp sử dụng hàm sinh đúng mục đích: đại số hệ số xử lý cấu trúc rời rạc và truy hồi; lý thuyết hội tụ xác định khi nào chuỗi biểu diễn một hàm và khi nào các phép biến đổi có ý nghĩa về giá trị.
