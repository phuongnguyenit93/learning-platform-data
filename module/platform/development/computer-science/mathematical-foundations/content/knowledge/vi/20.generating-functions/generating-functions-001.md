# Chuỗi lũy thừa hình thức và cách đọc hệ số

Một dãy số có thể được đóng gói thành một biểu thức đại số bằng cách dùng số mũ để ghi chỉ số và dùng hệ số để ghi giá trị. Chẳng hạn, dãy \(1,2,3,4,\ldots\) được biểu diễn bởi:

\[
1+2x+3x^2+4x^3+\cdots.
\]

Trong chương **Hàm sinh**, công cụ nền tảng là **chuỗi lũy thừa hình thức**. Ta thao tác trên các hệ số mà không cần gán giá trị số cho \(x\), không cần cộng một tổng số thực vô hạn và không cần đặt điều kiện hội tụ để thực hiện các phép toán hình thức hợp lệ.

Bài này xây dựng cách hiểu đó từ đầu, đặc biệt là ký hiệu lấy hệ số, phép nhân chuỗi và giới hạn của các phép thay thế. Các ý tưởng giúp chuyển bài toán đếm hoặc hệ thức truy hồi thành phép toán đại số có thể kiểm chứng và triển khai trong chương trình.

## 1. Chuỗi lũy thừa hình thức là một dãy hệ số

Trong bài này, xét các hệ số thuộc \(\mathbb Q\), tức các số hữu tỉ. Một chuỗi lũy thừa hình thức có dạng:

\[
A(x)=\sum_{n\ge0}a_nx^n
=a_0+a_1x+a_2x^2+\cdots.
\]

Về bản chất, đây là cách viết của dãy:

\[
(a_0,a_1,a_2,\ldots).
\]

Tập tất cả các chuỗi như vậy được ký hiệu là:

\[
\mathbb Q[[x]].
\]

Trong ứng dụng đếm, các hệ số thường là số nguyên không âm, nhưng dùng \(\mathbb Q\) cho phép thực hiện thêm các phép chia hữu ích. Các phép toán cộng và nhân với hệ số nguyên vẫn giữ nguyên ý nghĩa đếm khi phù hợp.

### 1.1. Từ “hình thức” có nghĩa gì?

\(x\) là một ký hiệu đánh dấu vị trí, không phải một số đang được chọn. Ta không hỏi chuỗi có hội tụ tại \(x=1\) hay không để quyết định có được cộng hoặc nhân chuỗi theo định nghĩa hình thức hay không.

Ví dụ:

\[
A(x)=1+x+x^2+x^3+\cdots
\]

là một chuỗi hình thức hợp lệ. Nó đơn giản là dãy mọi hệ số đều bằng 1.

Một chuỗi cũng có thể chỉ có hữu hạn hệ số khác 0. Khi đó nó là một đa thức. Vì vậy:

\[
\mathbb Q[x]\subseteq\mathbb Q[[x]].
\]

### 1.2. Khi nào hai chuỗi bằng nhau?

Theo định nghĩa:

\[
\sum_{n\ge0}a_nx^n=\sum_{n\ge0}b_nx^n
\quad\Longleftrightarrow\quad
 a_n=b_n\text{ với mọi }n\ge0.
\]

Hai chuỗi có thể trùng rất nhiều hệ số đầu mà vẫn không bằng nhau.

Ví dụ:

\[
1+x+x^2
\ne
1+x+x^2+x^3+\cdots.
\]

Chúng khác nhau ở hệ số của \(x^3\).

## 2. Ký hiệu lấy hệ số

Ký hiệu:

\[
\boxed{[x^n]A(x)=a_n}
\]

có nghĩa là **hệ số của \(x^n\) trong \(A(x)\)**.

Ví dụ, nếu:

\[
A(x)=3-2x+7x^3,
\]

thì:

\[
[x^0]A(x)=3,
\quad
[x^1]A(x)=-2,
\quad
[x^2]A(x)=0,
\quad
[x^3]A(x)=7.
\]

Các số mũ không được viết ra có hệ số bằng 0. Hệ số hằng chính là hệ số của \(x^0\).

Với chuỗi chỉ có số mũ không âm, ta quy ước:

\[
[x^n]A(x)=0\quad\text{nếu }n<0.
\]

Quy ước này giúp viết gọn công thức dịch chỉ số.

### 2.1. Lấy hệ số không phải lấy giá trị

Hai thao tác sau khác nhau:

\[
[x^2](1+3x+5x^2)=5,
\]

\[
(1+3x+5x^2)\big|_{x=2}=1+6+20=27.
\]

Thao tác thứ nhất đọc một vị trí trong dãy hệ số. Thao tác thứ hai thay \(x\) bằng một số rồi tính giá trị đa thức.

Với chuỗi vô hạn, thao tác lấy hệ số luôn có nghĩa theo định nghĩa. Thao tác thay giá trị số cần một cách diễn giải bổ sung và không tự động hợp lệ.

### 2.2. Không bỏ quên hệ số của hạng

Trong biểu thức:

\[
6x^4,
\]

hệ số của \(x^4\) là 6, không phải \(6x^4\), cũng không phải số mũ 4.

Nếu một hàm sinh mã hóa số cấu hình theo kích thước, hạng \(6x^4\) thường có nghĩa là có 6 cấu hình kích thước 4. Số mũ mô tả kích thước; hệ số mô tả số lượng.

## 3. Cộng chuỗi và nhân với một số

Với:

\[
A(x)=\sum_{n\ge0}a_nx^n,
\qquad
B(x)=\sum_{n\ge0}b_nx^n,
\]

định nghĩa:

\[
A(x)+B(x)=\sum_{n\ge0}(a_n+b_n)x^n.
\]

Với \(c\in\mathbb Q\):

\[
cA(x)=\sum_{n\ge0}(ca_n)x^n.
\]

Do đó phép lấy hệ số là tuyến tính:

\[
\boxed{[x^n](cA(x)+dB(x))=c[x^n]A(x)+d[x^n]B(x).}
\]

Ví dụ:

\[
(1+2x+3x^2+\cdots)+(4-x+5x^2+\cdots)
=5+x+8x^2+\cdots.
\]

Trong bài toán đếm, phép cộng thường tương ứng với hợp của các loại cấu hình không giao nhau. Nếu hai loại có chung cấu hình, phép cộng hệ số vẫn đúng về đại số nhưng có thể không đếm đúng hợp cần xét vì đã tính trùng.

Đại số thực hiện điều được mô hình hóa; nó không tự sửa một mô hình tổ hợp bị chồng lấn.

## 4. Nhân chuỗi: tích chập hữu hạn ở mỗi hệ số

### 4.1. Định nghĩa tích Cauchy

Tích hai chuỗi được định nghĩa bởi:

\[
A(x)B(x)=\sum_{n\ge0}c_nx^n,
\]

trong đó:

\[
\boxed{c_n=\sum_{i=0}^{n}a_i b_{n-i}.}
\]

Tương đương:

\[
\boxed{[x^n](A(x)B(x))=\sum_{i=0}^{n}([x^i]A(x))([x^{n-i}]B(x)).}
\]

Điểm quyết định là tổng xác định \(c_n\) chỉ có \(n+1\) hạng. Mặc dù hai chuỗi có thể vô hạn, để tính một hệ số cố định ta chỉ cần hữu hạn phép cộng và nhân hệ số.

Đó là lý do phép nhân có nghĩa hình thức mà không cần xét hội tụ giải tích.

### 4.2. Ví dụ tính hệ số bằng tích chập

Cho:

\[
A(x)=1+2x+3x^2+\cdots,
\qquad
B(x)=4+5x+6x^2+\cdots.
\]

Khi đó:

\[
[x^2](A(x)B(x))
=1\cdot6+2\cdot5+3\cdot4=28.
\]

Chỉ ba cặp số mũ có tổng bằng 2 đóng góp:

\[
(0,2),\quad(1,1),\quad(2,0).
\]

Các hạng bậc 3 trở lên của \(A\) hoặc \(B\) không ảnh hưởng đến kết quả.

### 4.3. Ý nghĩa tổ hợp của tích

Giả sử \(a_i\) đếm cấu hình loại A có kích thước \(i\), còn \(b_j\) đếm cấu hình loại B có kích thước \(j\).

Nếu một kết quả là một cặp có thứ tự gồm một cấu hình A và một cấu hình B, kích thước tổng bằng tổng hai kích thước, thì:

\[
[x^n](A(x)B(x))
\]

đếm các cặp có tổng kích thước \(n\).

Phải kiểm tra kết quả thực sự được xác định duy nhất bởi cặp thành phần. Nếu nhiều cặp được xem là cùng một kết quả cuối, cần xử lý việc đồng nhất đó trước khi kết luận về số lượng.

### 4.4. Ví dụ hữu hạn

Xét:

\[
(1+x+x^2)(1+x^2)
=1+x+2x^2+x^3+x^4.
\]

Thừa số thứ nhất cho phép chọn kích thước 0, 1 hoặc 2. Thừa số thứ hai cho phép chọn kích thước 0 hoặc 2.

Hệ số của \(x^2\) bằng 2 vì có hai cặp kích thước:

\[
(0,2),\qquad(2,0).
\]

Nếu hai thành phần có vai trò riêng, đây là hai lựa chọn khác nhau.

## 5. Dịch chỉ số và đổi thang số mũ

### 5.1. Nhân với một lũy thừa của x

Với \(r\ge0\):

\[
x^rA(x)=\sum_{n\ge0}a_nx^{n+r}.
\]

Do đó:

\[
\boxed{[x^n](x^rA(x))=[x^{n-r}]A(x).}
\]

Nếu \(n<r\), kết quả bằng 0.

Ví dụ:

\[
A(x)=2+5x+7x^2+\cdots
\]

thì:

\[
x^2A(x)=2x^2+5x^3+7x^4+\cdots.
\]

Nhân với \(x^2\) dịch dãy hệ số sang phải hai vị trí, không thay đổi các giá trị hệ số đã có.

### 5.2. Bỏ hệ số đầu rồi dịch về trái

Nếu:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots,
\]

thì:

\[
\frac{A(x)-a_0}{x}=a_1+a_2x+a_3x^2+\cdots.
\]

Ký hiệu chia cho \(x\) ở đây hợp lệ vì tử số có hệ số hằng bằng 0 và mọi hạng đều chứa \(x\). Kết quả vẫn chỉ có các số mũ không âm.

Ngược lại, \(1/x\) không thuộc \(\mathbb Q[[x]]\). Muốn cho phép số mũ âm, cần chuyển sang một không gian khác, chẳng hạn chuỗi Laurent hình thức.

### 5.3. Thay x bằng x^r

Với \(r\ge1\):

\[
A(x^r)=\sum_{n\ge0}a_nx^{rn}.
\]

Vì vậy:

\[
[x^m]A(x^r)=
\begin{cases}
a_{m/r},&r\mid m,\\
0,&r\nmid m.
\end{cases}
\]

Ví dụ:

\[
A(x^2)=a_0+a_1x^2+a_2x^4+\cdots
\]

chỉ có thể có hệ số khác 0 ở các số mũ chẵn.

## 6. Chuỗi hình học và phép nghịch đảo

### 6.1. Đẳng thức hình học trong nghĩa hình thức

Đặt:

\[
G(x)=1+x+x^2+x^3+\cdots.
\]

Nhân hình thức:

\[
(1-x)G(x)=1.
\]

Hệ số hằng bằng 1; ở mỗi bậc dương, hai đóng góp 1 và \(-1\) triệt tiêu nhau. Vì vậy:

\[
\boxed{\frac{1}{1-x}=\sum_{n\ge0}x^n.}
\]

Đây là đẳng thức trong \(\mathbb Q[[x]]\). Nó không cần giả thiết \(|x|<1\), vì ta chưa thay \(x\) bằng một số.

Tổng quát, với \(c\in\mathbb Q\):

\[
\boxed{\frac{1}{1-cx}=\sum_{n\ge0}c^nx^n.}
\]

Do đó:

\[
[x^n]\frac{1}{1-3x}=3^n.
\]

### 6.2. Khi nào một chuỗi có nghịch đảo?

Trong \(\mathbb Q[[x]]\), chuỗi:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
\]

có nghịch đảo nhân khi và chỉ khi:

\[
a_0\ne0.
\]

Nếu \(A(x)B(x)=1\), hệ số hằng đòi hỏi \(a_0b_0=1\), nên \(a_0\) phải khác 0.

Ngược lại, nếu \(a_0\ne0\), có thể xác định duy nhất các hệ số của \(B\):

\[
b_0=\frac{1}{a_0},
\]

\[
\boxed{b_n=-\frac{1}{a_0}\sum_{i=1}^{n}a_i b_{n-i}\quad(n\ge1).}
\]

Mỗi bước chỉ dùng những hệ số đã biết, nên tạo được nghịch đảo hình thức duy nhất.

Điều kiện phụ thuộc miền hệ số. Nếu buộc mọi hệ số ở trong \(\mathbb Z\), hệ số hằng phải là một phần tử khả nghịch của \(\mathbb Z\), tức bằng 1 hoặc \(-1\). Chẳng hạn, \(2+x\) có nghịch đảo trong \(\mathbb Q[[x]]\), nhưng không có nghịch đảo với toàn bộ hệ số nguyên.

### 6.3. Một cách đọc hệ số của nghịch đảo

Từ tích của hai chuỗi hình học:

\[
\frac{1}{(1-x)^2}
=\left(\sum_{i\ge0}x^i\right)
\left(\sum_{j\ge0}x^j\right),
\]

ta có:

\[
[x^n]\frac{1}{(1-x)^2}=n+1.
\]

Đó là số cặp số nguyên không âm \((i,j)\) thỏa \(i+j=n\):

\[
(0,n),(1,n-1),\ldots,(n,0).
\]

Vì vậy:

\[
\frac{1}{(1-x)^2}=1+2x+3x^2+4x^3+\cdots.
\]

## 7. Tổng vô hạn, tích vô hạn và phép hợp

Không phải biểu thức vô hạn nào cũng tự động có nghĩa hình thức. Điều cần kiểm tra là mỗi hệ số có được xác định bằng các thao tác hữu hạn hay không, theo cách diễn giải đang dùng.

### 7.1. Tổng các chuỗi

Tổng:

\[
\sum_{j\ge0}x^j
\]

hợp lệ vì với một bậc \(n\) cố định, chỉ hạng \(j=n\) đóng góp.

Ngược lại, biểu thức:

\[
1+1+1+\cdots
\]

không xác định một hệ số hằng hữu tỉ bằng quy tắc cộng hình thức này. Có vô hạn đóng góp không triệt tiêu vào cùng bậc 0.

Một điều kiện đủ quen thuộc là: ở mỗi bậc cố định, chỉ có hữu hạn chuỗi thành phần đóng góp hệ số khác 0. Khi đó cộng hệ số không cần một khái niệm hội tụ số học bổ sung.

### 7.2. Tích vô hạn được cắt hữu hạn theo bậc

Tích:

\[
\prod_{j\ge1}\frac{1}{1-x^j}
\]

có nghĩa hình thức. Muốn lấy hệ số đến bậc \(N\), chỉ cần các thừa số \(j\le N\), vì những thừa số còn lại có dạng:

\[
1+\text{các hạng bậc lớn hơn }N.
\]

Mỗi thừa số cho phép dùng kích thước \(j\) không giới hạn lần, nên hệ số của \(x^n\) đếm các phân hoạch số nguyên của \(n\).

Chẳng hạn:

\[
[x^4]\prod_{j\ge1}\frac{1}{1-x^j}=5.
\]

Năm phân hoạch là \(4\), \(3+1\), \(2+2\), \(2+1+1\), \(1+1+1+1\).

Việc mỗi thừa số có hệ số hằng bằng 1 chưa đủ bảo đảm mọi tích vô hạn đều hợp lệ. Ví dụ, tích vô hạn của cùng thừa số \((1+x)\) không ổn định hệ số của \(x\): sau \(m\) thừa số, hệ số đó bằng \(m\).

### 7.3. Hợp hai chuỗi

Nếu:

\[
A(x)=\sum_{m\ge0}a_mx^m,
\]

ta muốn định nghĩa:

\[
A(B(x))=\sum_{m\ge0}a_mB(x)^m.
\]

Một điều kiện đủ quan trọng là:

\[
B(0)=0.
\]

Khi đó \(B(x)^m\) không có hạng bậc nhỏ hơn \(m\), nên để lấy hệ số \(x^n\), chỉ cần xét \(m\le n\).

Ví dụ:

\[
\frac{1}{1-(x+x^2)}
=\sum_{m\ge0}(x+x^2)^m
\]

là phép hợp hợp lệ theo nghĩa hình thức.

Nếu \(B(0)\ne0\), phép hợp của một chuỗi vô hạn tùy ý thường không được xác định bằng quy tắc này, vì một hệ số có thể nhận vô hạn đóng góp. Trường hợp \(A\) là đa thức vẫn hợp được với mọi \(B\), do chỉ có hữu hạn lũy thừa cần xét.

## 8. Đạo hàm hình thức và hệ số có trọng số

Định nghĩa đạo hàm hình thức:

\[
A'(x)=\sum_{n\ge1}na_nx^{n-1}.
\]

Đây là một phép biến đổi dãy hệ số; không cần dựa vào giới hạn của hàm số.

Ta có:

\[
\boxed{[x^n]A'(x)=(n+1)a_{n+1},}
\]

và:

\[
\boxed{[x^n](xA'(x))=na_n.}
\]

Ví dụ:

\[
A(x)=2+3x+5x^2+7x^3+\cdots
\]

thì:

\[
A'(x)=3+10x+21x^2+\cdots.
\]

Phép nhân với \(x\) sau khi lấy đạo hàm gắn trọng số bằng chỉ số vào từng hệ số. Đây là cách đại số tự nhiên để xử lý những tổng có dạng \(\sum n a_n\) trong các bài toán hàm sinh, khi biểu thức được diễn giải phù hợp.

Các quy tắc tuyến tính và đạo hàm tích vẫn đúng hình thức, vì ở mỗi hệ số chỉ có hữu hạn hạng cần kiểm tra.

## 9. Ví dụ chuyển hệ thức truy hồi thành đẳng thức chuỗi

Xét dãy Fibonacci:

\[
F_0=0,\qquad F_1=1,
\qquad F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

Đặt:

\[
F(x)=\sum_{n\ge0}F_nx^n.
\]

Nhân truy hồi với \(x^n\), cộng với \(n\ge2\):

\[
\sum_{n\ge2}F_nx^n
=
\sum_{n\ge2}F_{n-1}x^n
+
\sum_{n\ge2}F_{n-2}x^n.
\]

Dịch chỉ số cẩn thận:

\[
F(x)-x=xF(x)+x^2F(x).
\]

Do đó:

\[
(1-x-x^2)F(x)=x,
\]

suy ra:

\[
\boxed{F(x)=\frac{x}{1-x-x^2}.}
\]

Mẫu số có hệ số hằng bằng 1 nên khả nghịch trong \(\mathbb Q[[x]]\). Vì vậy, phép chia này hợp lệ hình thức.

Các hệ số đầu là:

\[
F(x)=x+x^2+2x^3+3x^4+5x^5+\cdots.
\]

Đẳng thức trên không đòi hỏi phải tìm miền giá trị số của \(x\) nơi chuỗi hội tụ. Nó đã xác định dãy hệ số qua một quan hệ đại số.

## 10. Cắt chuỗi và tính hữu hạn

### 10.1. Chỉ giữ các hệ số cần thiết

Nếu chỉ cần hệ số đến bậc \(N\), viết:

\[
A(x)\equiv a_0+a_1x+\cdots+a_Nx^N
\pmod{x^{N+1}}.
\]

Ký hiệu này nghĩa là hai chuỗi trùng nhau ở mọi hệ số từ bậc 0 đến bậc \(N\). Hiệu của chúng chỉ có các hạng bậc từ \(N+1\) trở lên.

Ví dụ:

\[
\frac{1}{1-x}\equiv1+x+x^2+x^3\pmod{x^4}.
\]

Đây không phải một đẳng thức của toàn bộ chuỗi; nó là đẳng thức của các phần đầu đang quan tâm.

### 10.2. Vì sao cắt sớm vẫn đúng khi cộng và nhân?

Hệ số bậc \(n\le N\) của một tích chỉ dùng các hệ số có chỉ số không vượt quá \(n\). Những hạng bậc lớn hơn \(N\) không thể kết hợp với số mũ không âm để quay về bậc nhỏ hơn hoặc bằng \(N\).

Vì vậy, có thể cắt các toán hạng và kết quả trung gian sau bậc \(N\) khi thực hiện cộng và nhân mà không làm thay đổi các hệ số cần lấy.

Đây là cơ sở cho việc biểu diễn một phần đầu của chuỗi bằng mảng trong chương trình.

### 10.3. Java: nhân hai đa thức và chỉ giữ phần đầu

```java
import java.math.BigInteger;
import java.util.Arrays;

public final class FormalProduct {
    // a[i], b[i] là hệ số của x^i; các phần tử mảng đều khác null.
    public static BigInteger[] multiplyPrefix(
            BigInteger[] a, BigInteger[] b, int maxDegree) {
        if (maxDegree < 0) {
            throw new IllegalArgumentException("Bac phai khong am");
        }

        BigInteger[] result = new BigInteger[maxDegree + 1];
        Arrays.fill(result, BigInteger.ZERO);

        for (int i = 0; i < a.length && i <= maxDegree; i++) {
            for (int j = 0; j < b.length && j <= maxDegree - i; j++) {
                result[i + j] = result[i + j].add(a[i].multiply(b[j]));
            }
        }
        return result;
    }
}
```

Với đầu vào là các đa thức, những hệ số ngoài mảng được hiểu là 0. Nếu dùng mảng để biểu diễn các chuỗi vô hạn chưa biết hết, cần cung cấp đủ hệ số đầu vào đến bậc muốn tính; không được coi một hệ số chưa biết là 0.

Cách nhân trực tiếp có tối đa \(O(N^2)\) phép nhân–cộng hệ số và dùng \(O(N)\) ô nhớ kết quả, với \(N\) là bậc cắt. Dùng `BigInteger` cho phép giữ các hệ số nguyên chính xác; chi phí từng phép toán còn phụ thuộc độ dài số.

## 11. Phân biệt nghĩa hình thức với nghĩa giải tích

| Vấn đề | Chuỗi hình thức | Chuỗi được xét như hàm số |
|---|---|---|
| \(x\) là gì? | Ký hiệu ghi bậc | Biến nhận giá trị số |
| Bằng nhau nghĩa là gì? | Mọi hệ số tương ứng bằng nhau | Các giá trị hàm bằng nhau trên miền được xét |
| Cộng, nhân dựa vào đâu? | Quy tắc hệ số, hữu hạn đóng góp ở mỗi bậc | Cần các giả thiết giải tích thích hợp |
| Có tự động thay \(x=1\) không? | Không | Phải kiểm tra biểu thức và hội tụ |
| Mục tiêu thường gặp | Đọc hệ số, đếm cấu hình, giải truy hồi | Tính giá trị, giới hạn, tính chất hàm |

Ví dụ:

\[
\frac{1}{1-x}=1+x+x^2+\cdots
\]

đúng hình thức. Nếu sau đó muốn hiểu nó như một đẳng thức số thực, chuỗi bên phải hội tụ và bằng bên trái khi \(|x|<1\). Tại \(x=1\), cả phép thay vào phân thức và tổng chuỗi đều không tạo ra một giá trị hữu hạn hợp lệ.

Hai cách nhìn có thể bổ sung cho nhau, nhưng phải nói rõ lúc nào đang chuyển từ đẳng thức hệ số sang phát biểu về giá trị số.

## 12. Những lỗi thường gặp

- Đọc \([x^n]A(x)\) thành giá trị \(A(n)\).
- Quên rằng các bậc không xuất hiện có hệ số bằng 0.
- Nhân hai chuỗi bằng cách nhân riêng các hệ số cùng chỉ số, thay vì dùng tích chập.
- Thay \(x=1\) trong một chuỗi hình thức vô hạn mà chưa có cách diễn giải hội tụ phù hợp.
- Chia cho một chuỗi có hệ số hằng bằng 0 như thể nó luôn có nghịch đảo trong \(\mathbb Q[[x]]\).
- Hợp một chuỗi vô hạn với chuỗi có hệ số hằng khác 0 mà không kiểm tra định nghĩa.
- Coi mọi tổng hoặc tích vô hạn đều hợp lệ chỉ vì từng thành phần là chuỗi hợp lệ.
- Cắt chuỗi rồi viết dấu bằng tuyệt đối, trong khi chỉ biết các hệ số đầu trùng nhau.
- Dùng một phép nhân hàm sinh để đếm cấu hình mà chưa chứng minh các thành phần có cách phân rã duy nhất.

## 13. Bài tập tự luyện có lời giải

### Bài 1. Đọc hệ số thiếu

Với \(A(x)=2-4x^2+9x^5\), tính \([x^0]A\), \([x^1]A\), \([x^2]A\) và \([x^5]A\).

**Lời giải:** lần lượt là \(2,0,-4,9\). Hạng bậc 1 không được viết ra nên hệ số bằng 0.

### Bài 2. Dịch chỉ số

Biết \([x^4]A(x)=7\). Tính \([x^7](x^3A(x))\).

**Lời giải:**

\[
[x^7](x^3A(x))=[x^4]A(x)=7.
\]

### Bài 3. Nhân chuỗi

Tính hệ số của \(x^3\) trong \((1+2x+x^2)(1+x+x^2+x^3)\).

**Lời giải:** các đóng góp là:

\[
1\cdot1+2\cdot1+1\cdot1=4.
\]

Cụ thể, các cặp bậc là \((0,3),(1,2),(2,1)\).

### Bài 4. Đọc một phân thức hình thức

Tính \([x^6]1/(1-x^2)\) và \([x^7]1/(1-x^2)\).

**Lời giải:**

\[
\frac{1}{1-x^2}=1+x^2+x^4+x^6+\cdots.
\]

Hai hệ số lần lượt là 1 và 0.

### Bài 5. Kiểm tra nghịch đảo

Các chuỗi \(3+x\) và \(x+x^2\) có nghịch đảo trong \(\mathbb Q[[x]]\) không?

**Lời giải:** \(3+x\) có nghịch đảo vì hệ số hằng bằng 3 khác 0. Chuỗi \(x+x^2\) không có nghịch đảo trong không gian này vì hệ số hằng bằng 0; tích của nó với bất kỳ chuỗi số mũ không âm nào cũng có hệ số hằng bằng 0, không thể bằng 1.

### Bài 6. Hệ số có trọng số

Nếu \(A(x)=\sum_{n\ge0}a_nx^n\) và \(a_5=12\), tính \([x^5](xA'(x))\).

**Lời giải:**

\[
[x^5](xA'(x))=5a_5=60.
\]

### Bài 7. Khi nào chỉ cần hữu hạn thông tin?

Muốn tính \([x^{10}](A(x)B(x))\), có cần biết hệ số bậc 100 của \(A\) không?

**Lời giải:** không. Hệ số cần tìm chỉ dùng:

\[
\sum_{i=0}^{10}a_i b_{10-i}.
\]

Các hệ số bậc lớn hơn 10 của cả hai chuỗi không đóng góp, vì không có số mũ âm để đưa tổng bậc trở về 10.

## 14. Các ý cần ghi nhớ

- Chuỗi lũy thừa hình thức là một dãy hệ số được ghi bằng các lũy thừa của \(x\).
- \([x^n]A(x)\) đọc hệ số, không phải thay giá trị số.
- Phép nhân chuỗi là tích chập; mỗi hệ số chỉ có hữu hạn đóng góp.
- Trong \(\mathbb Q[[x]]\), một chuỗi khả nghịch khi và chỉ khi hệ số hằng khác 0.
- Phép hợp với chuỗi có hệ số hằng bằng 0 là một phép hợp hình thức được xác định tốt.
- Tính các hệ số đến bậc \(N\) có thể thực hiện bằng các phần đầu hữu hạn, với ký hiệu đồng dư modulo \(x^{N+1}\).
- Trước khi thay \(x\) bằng một số, phải phân biệt rõ đẳng thức hệ số với đẳng thức giá trị có điều kiện hội tụ.