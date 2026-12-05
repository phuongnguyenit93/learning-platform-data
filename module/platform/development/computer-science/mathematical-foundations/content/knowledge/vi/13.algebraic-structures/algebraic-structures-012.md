# Ứng dụng cấu trúc đại số trong mã hóa và tính toán

Cấu trúc đại số giúp mô tả những phép toán có quy luật ổn định trên một tập hợp. Thay vì xem từng phép cộng, phép nhân hay phép hợp thành như thao tác riêng lẻ, ta nghiên cứu các tiên đề mà chúng thỏa mãn. Nhờ đó, cùng một lý thuyết có thể được áp dụng cho số nguyên modulo, ma trận, đa thức, phép biến đổi và các trạng thái tính toán.

Trong mật mã, nhóm, vành và trường cung cấp nền tảng cho phép tính modulo, lũy thừa trong nhóm, nghịch đảo và phép toán trên trường hữu hạn. Trong tính toán, nhóm và monoid mô tả phép biến đổi có thể hợp thành; trường hữu hạn hỗ trợ đại số tuyến tính và mã sửa lỗi; semiring giúp xây dựng thuật toán đường đi ngắn nhất và khả năng đạt tới trong đồ thị.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, nơi người học xây dựng nền tảng toán học để lập luận về tính đúng đắn, cấu trúc dữ liệu và thuật toán. Ta sẽ ôn các cấu trúc cần thiết, giải thích cách chúng được dùng trong mật mã và tính toán, rồi làm rõ điều kiện để áp dụng đúng các phép toán.

## 1. Vì sao cấu trúc đại số hữu ích?

Một cấu trúc đại số gồm một tập hợp cùng các phép toán được xác định trên tập đó và những quy tắc mà chúng phải thỏa mãn. Cấu trúc cho biết ta có thể biến đổi biểu thức như thế nào, phần tử nào có nghịch đảo, phép toán nào có tính kết hợp và kết quả có luôn nằm trong tập hay không.

Ví dụ, phép cộng số nguyên có tính kết hợp và phần tử đơn vị 0. Vì vậy ta có thể nhóm lại các phép cộng mà không đổi kết quả:

\[
(a+b)+c=a+(b+c)
\]

Tính kết hợp cho phép chia một phép tính lớn thành các phần nhỏ, thực hiện trên nhiều máy hoặc nhiều luồng, rồi kết hợp kết quả. Nếu có thêm phần tử nghịch đảo, ta có thể giải các phương trình dạng tương ứng. Nếu phép toán có tính phân phối, ta có thể biến đổi biểu thức và triển khai thuật toán đại số.

Một số cấu trúc thường gặp:

| Cấu trúc | Thành phần chính | Ứng dụng tiêu biểu |
|---|---|---|
| Nhóm (group) | Một phép toán, đơn vị, nghịch đảo | Diffie–Hellman, phép biến đổi, đối xứng |
| Vành (ring) | Cộng và nhân, có phân phối | Số học modulo, đa thức, RSA |
| Trường (field) | Vành giao hoán, mọi phần tử khác 0 có nghịch đảo nhân | Đại số tuyến tính, mã sửa lỗi, mật mã |
| Monoid | Phép toán kết hợp và phần tử đơn vị | Hợp thành, xử lý chuỗi, giảm song song |
| Semiring | Hai phép toán kết hợp, phân phối và có đơn vị thích hợp | Đường đi ngắn nhất, truy vấn đồ thị |

Các cấu trúc này có quan hệ bao hàm và điều kiện khác nhau. Chẳng hạn, mọi trường đều là vành giao hoán có đơn vị, nhưng không phải mọi vành đều là trường; mọi nhóm đều là monoid nếu bỏ qua yêu cầu nghịch đảo, nhưng một monoid bất kỳ chưa chắc là nhóm.

## 2. Nhóm và phép toán có nghịch đảo

Một **nhóm** là cặp \((G,\circ)\), trong đó \(G\) không rỗng và \(\circ\) là phép toán hai ngôi thỏa mãn:

1. **Đóng:** \(a\circ b\in G\) với mọi \(a,b\in G\).
2. **Kết hợp:** \((a\circ b)\circ c=a\circ(b\circ c)\).
3. **Đơn vị:** tồn tại \(e\in G\) sao cho \(e\circ a=a\circ e=a\).
4. **Nghịch đảo:** với mỗi \(a\in G\), tồn tại \(a^{-1}\in G\) sao cho \(a\circ a^{-1}=a^{-1}\circ a=e\).

Nếu phép toán còn giao hoán, nhóm được gọi là nhóm Abel.

Nhóm phù hợp để mô hình hóa các phép biến đổi có thể đảo ngược. Ví dụ, các phép quay của một hình vuông có thể hợp thành; phép quay ngược chiều là nghịch đảo của phép quay ban đầu; phép quay không làm thay đổi hình là đơn vị.

### 2.1. Nhóm cộng modulo

Với số nguyên dương \(m\), các lớp dư modulo \(m\) tạo thành nhóm Abel dưới phép cộng modulo:

\[
(\mathbb{Z}_m,+)
\]

Ví dụ trong \(\mathbb{Z}_7\):

\[
[5]+[4]=[9]=[2]
\]

vì \(9\equiv2\pmod7\).

Đơn vị là \([0]\), và nghịch đảo cộng của \([a]\) là \([-a]\). Chẳng hạn:

\[
[3]+[4]=[0]\pmod7
\]

nên \([4]\) là nghịch đảo cộng của \([3]\).

Cấu trúc này được dùng trong bộ đếm vòng, chỉ số tuần hoàn, số học modulo và nhiều thuật toán làm việc với dữ liệu có kích thước cố định.

### 2.2. Nhóm nhân các phần tử khả nghịch modulo

Không phải mọi lớp dư đều có nghịch đảo nhân. Xét:

\[
\mathbb{Z}_m^\times
=\{[a]\in\mathbb{Z}_m\mid\gcd(a,m)=1\}
\]

với phép nhân modulo \(m\). Một lớp dư \([a]\) có nghịch đảo nhân khi và chỉ khi:

\[
\gcd(a,m)=1
\]

Theo định lý Bézout, điều kiện này tương đương tồn tại \(u,v\in\mathbb{Z}\) sao cho:

\[
au+mv=1
\]

Lấy modulo \(m\), ta được:

\[
au\equiv1\pmod m
\]

nên \([u]\) là nghịch đảo của \([a]\).

Ví dụ:

\[
\mathbb{Z}_8^\times=\{[1],[3],[5],[7]\}
\]

và:

\[
[3]\cdot[3]=[9]=[1]\pmod8
\]

Vì vậy \([3]^{-1}=[3]\).

Tập các phần tử khả nghịch tạo thành một nhóm dưới phép nhân modulo. Nhóm này là nền tảng để định nghĩa nghịch đảo modulo và một số phép toán trong mật mã.

## 3. Vành và trường

### 3.1. Vành

Một **vành** \(R\) có hai phép toán thường ký hiệu \(+\) và \(\cdot\). Theo quy ước dùng trong bài, vành có:

- \((R,+)\) là nhóm Abel với phần tử không \(0\).
- Phép nhân đóng và có tính kết hợp.
- Phép nhân phân phối đối với phép cộng:

\[
a(b+c)=ab+ac,\qquad
(a+b)c=ac+bc
\]

Vành có đơn vị nếu tồn tại \(1_R\) sao cho \(1_Ra=a1_R=a\). Vành giao hoán nếu \(ab=ba\) với mọi \(a,b\).

Ví dụ:

- \((\mathbb{Z},+,\cdot)\) là vành giao hoán có đơn vị.
- \((\mathbb{Z}_m,+,\cdot)\) là vành giao hoán có đơn vị với các phép toán modulo \(m\).
- Tập đa thức \(F[x]\) trên một trường \(F\) là vành giao hoán có đơn vị.

Trong một vành, không phải mọi phần tử khác 0 đều có nghịch đảo nhân. Chẳng hạn 2 không có nghịch đảo trong \(\mathbb{Z}\), vì không có số nguyên \(b\) sao cho \(2b=1\).

### 3.2. Trường

Một **trường** \(F\) là vành giao hoán có đơn vị \(1\ne0\), trong đó mọi phần tử khác 0 đều có nghịch đảo nhân.

Ví dụ:

\[
\mathbb{Q},\quad\mathbb{R},\quad\mathbb{C}
\]

đều là trường. Các số hữu tỉ, thực và phức có thể cộng, trừ, nhân và chia cho phần tử khác 0 mà kết quả vẫn thuộc trường.

Trường cho phép thực hiện đại số tuyến tính một cách thuận tiện: giải hệ phương trình tuyến tính, tính ma trận nghịch đảo, xây dựng không gian vector và nội suy đa thức.

### 3.3. Vì sao \(\mathbb{Z}_m\) không phải lúc nào cũng là trường?

Nếu \(m\) là số nguyên tố \(p\), thì mọi lớp dư khác 0 modulo \(p\) đều nguyên tố cùng nhau với \(p\). Do đó chúng có nghịch đảo nhân. Vì vậy:

\[
\mathbb{Z}_p
\]

là trường hữu hạn khi \(p\) nguyên tố.

Nếu \(m\) là hợp số, có thể xuất hiện ước của 0. Ví dụ trong \(\mathbb{Z}_8\):

\[
[2]\ne[0],\qquad[4]\ne[0]
\]

nhưng:

\[
[2]\cdot[4]=[8]=[0]
\]

Hai phần tử khác 0 nhân với nhau cho 0, nên chúng không thể đều có nghịch đảo. Vì vậy \(\mathbb{Z}_8\) là vành nhưng không phải trường.

Đây là lý do khi cần chia trong số học modulo, ta phải kiểm tra tính khả nghịch thay vì giả định mọi phần tử khác 0 đều chia được.

## 4. Nhóm, vành và trường được dùng ở đâu?

Có thể nhìn sự khác nhau qua các thao tác mà mỗi cấu trúc hỗ trợ:

- Nhóm cung cấp một phép toán có đơn vị và nghịch đảo. Nó thích hợp cho phép biến đổi có thể đảo ngược và lũy thừa phần tử.
- Vành cung cấp phép cộng và nhân có phân phối. Nó thích hợp cho đa thức, ma trận và số học modulo.
- Trường cho phép chia cho mọi phần tử khác 0. Nó thích hợp cho phép tính tuyến tính, nội suy và mã hóa trên trường hữu hạn.

Một thuật toán chỉ cần cộng và nhân có thể làm việc trên vành. Một thuật toán cần chia tùy ý cho phần tử khác 0 thường cần trường. Một thuật toán cần đảo ngược phép biến đổi có thể cần cấu trúc nhóm.

Chọn đúng cấu trúc giúp xác định phép toán nào hợp lệ và định lý nào có thể sử dụng.

## 5. Ứng dụng trong Diffie–Hellman

Diffie–Hellman là phương pháp thỏa thuận khóa dựa trên phép lũy thừa trong một nhóm cyclic hữu hạn.

Một nhóm \(G\) là **cyclic** nếu tồn tại phần tử \(g\) sao cho mọi phần tử của nhóm đều có dạng \(g^k\) với một số nguyên \(k\). Phần tử \(g\) được gọi là phần tử sinh.

Giả sử nhóm có cấp \(q\), tức có \(q\) phần tử, và \(g\) là phần tử sinh. Hai bên chọn bí mật:

- Alice chọn số nguyên \(a\).
- Bob chọn số nguyên \(b\).

Họ công khai:

\[
A=g^a,\qquad B=g^b
\]

Các phép lũy thừa được thực hiện trong nhóm. Alice tính:

\[
K_A=B^a=(g^b)^a=g^{ab}
\]

Bob tính:

\[
K_B=A^b=(g^a)^b=g^{ab}
\]

Do tính chất lũy thừa trong nhóm, hai bên thu được cùng một phần tử:

\[
\boxed{K_A=K_B=g^{ab}}
\]

Người quan sát biết \(G,g,A,B\), nhưng không biết \(a,b\). Tính an toàn dựa trên giả thiết rằng việc suy ra số mũ bí mật hoặc tính \(g^{ab}\) từ \(g,g^a,g^b\) là khó trong nhóm được chọn.

### 5.1. Ví dụ số học nhỏ để minh họa

Xét nhóm con sinh bởi 2 trong nhóm nhân modulo 23:

\[
G=\langle2\rangle\subseteq\mathbb{Z}_{23}^{\times}
\]

Ta có:

\[
2^{11}\equiv1\pmod{23}
\]

và 2 khác 1, nên cấp của 2 là 11 vì 11 là số nguyên tố. Đây là nhóm cyclic có 11 phần tử.

Giả sử:

\[
a=3,\qquad b=7
\]

Alice công khai:

\[
A=2^3\equiv8\pmod{23}
\]

Bob công khai:

\[
B=2^7\equiv13\pmod{23}
\]

Alice tính:

\[
K_A=13^3\equiv12\pmod{23}
\]

Bob tính:

\[
K_B=8^7\equiv12\pmod{23}
\]

Hai kết quả bằng nhau.

Ví dụ này chỉ minh họa đại số nhóm với số rất nhỏ; nó không có độ an toàn mật mã. Trong hệ thống thật, nhóm, tham số và cách xác thực khóa phải được lựa chọn theo tiêu chuẩn mật mã phù hợp.

### 5.2. Vấn đề logarit rời rạc

Cho nhóm cyclic \(G=\langle g\rangle\) và phần tử \(h\in G\), bài toán logarit rời rạc là tìm \(x\) sao cho:

\[
g^x=h
\]

Khi biết \(x\), việc tính \(g^x\) bằng lũy thừa nhanh thường hiệu quả. Nhưng từ \(g\) và \(g^x\) để tìm lại \(x\) có thể rất khó trong nhóm và tham số phù hợp.

Diffie–Hellman thường được phân tích qua các giả thiết khó liên quan:

- **Bài toán logarit rời rạc (DLP):** tìm số mũ từ \(g\) và \(g^x\).
- **Bài toán Diffie–Hellman tính toán (CDH):** từ \(g,g^a,g^b\), tính \(g^{ab}\).
- **Bài toán Diffie–Hellman quyết định (DDH):** phân biệt \(g^{ab}\) với một phần tử ngẫu nhiên trong những bộ dữ liệu thích hợp.

Đây là các giả thiết liên quan nhưng không được xem là cùng một bài toán trong mọi nhóm. Việc chọn nhóm cần dựa trên giả thiết phù hợp và các kết quả phân tích an toàn tương ứng.

### 5.3. Nhóm điểm trên đường cong elliptic

Một ứng dụng quan trọng khác là mật mã đường cong elliptic. Với một đường cong elliptic không suy biến trên trường hữu hạn, các điểm của đường cong cùng điểm vô cực tạo thành một nhóm Abel.

Phép toán nhóm thường được gọi là phép cộng điểm. Nhân một điểm \(P\) với số nguyên \(k\), ký hiệu \(kP\), có nghĩa là cộng \(P\) với chính nó \(k\) lần.

Bài toán logarit rời rạc trên đường cong elliptic là: cho \(P\) và \(Q=kP\), tìm \(k\). Các hệ thống trao đổi khóa và chữ ký dựa trên đường cong elliptic khai thác độ khó của bài toán này trong nhóm đã chọn.

Cấu trúc nhóm giải thích phép cộng điểm và phép nhân vô hướng; trường hữu hạn cung cấp miền tính tọa độ. Vì vậy ứng dụng này kết hợp cả nhóm lẫn trường.

## 6. Ứng dụng trong RSA và số học modulo

RSA sử dụng phép lũy thừa modulo trên vành \(\mathbb{Z}_N\), đồng thời dựa vào nhóm các lớp dư khả nghịch \(\mathbb{Z}_N^\times\).

Trong mô hình RSA cơ bản:

1. Chọn hai số nguyên tố phân biệt \(p,q\).
2. Đặt \(N=pq\).
3. Tính:

\[
\varphi(N)=(p-1)(q-1)
\]

4. Chọn số nguyên \(e\) sao cho:

\[
\gcd(e,\varphi(N))=1
\]

5. Tìm \(d\) là nghịch đảo modulo của \(e\):

\[
ed\equiv1\pmod{\varphi(N)}
\]

Khóa công khai chứa \(N,e\); số \(d\) là thành phần bí mật trong mô hình cơ bản.

Với bản tin biểu diễn bằng số nguyên \(m\) trong khoảng \(0\le m<N\), phép mã hóa toán học là:

\[
c\equiv m^e\pmod N
\]

Phép giải mã là:

\[
m'\equiv c^d\equiv m^{ed}\pmod N
\]

### 6.1. Vì sao phép giải mã khôi phục bản tin?

Do \(ed\equiv1\pmod{\varphi(N)}\), tồn tại số nguyên \(k\) sao cho:

\[
ed=1+k(p-1)(q-1)
\]

Ta chứng minh hai số \(m^{ed}\) và \(m\) đồng dư modulo \(p\) và modulo \(q\).

- Nếu \(p\mid m\), thì \(m^{ed}\equiv0\equiv m\pmod p\).
- Nếu \(p\nmid m\), theo định lý Fermat nhỏ:

\[
m^{p-1}\equiv1\pmod p
\]

Do \(ed=1+k(p-1)(q-1)\), suy ra \(m^{ed}\equiv m\pmod p\).

Lập luận tương tự cho modulo \(q\). Vì \(p,q\) nguyên tố khác nhau, định lý số dư Trung Hoa cho:

\[
m^{ed}\equiv m\pmod{pq}
\]

Do \(N=pq\), ta có \(m'=m\) trong \(\mathbb{Z}_N\).

Chứng minh này cho thấy vai trò của định lý Fermat nhỏ, nhóm các phần tử khả nghịch và cấu trúc tích modulo. Nó cũng xử lý được cả trường hợp \(m\) không nguyên tố cùng nhau với \(N\), nhờ xét riêng theo từng thừa số nguyên tố và ghép bằng định lý số dư Trung Hoa.

### 6.2. Ví dụ RSA đồ chơi

Chọn:

\[
p=5,\qquad q=11
\]

Khi đó:

\[
N=55,\qquad\varphi(N)=40
\]

Chọn \(e=3\), vì \(\gcd(3,40)=1\). Nghịch đảo của 3 modulo 40 là \(d=27\), vì:

\[
3\cdot27=81\equiv1\pmod{40}
\]

Với bản tin \(m=7\):

\[
c=7^3\bmod55=13
\]

Giải mã:

\[
m'=13^{27}\bmod55=7
\]

Bản tin được khôi phục.

Các số ở ví dụ này quá nhỏ để bảo đảm an toàn. RSA thực tế cần khóa đủ lớn, quy tắc đệm an toàn và triển khai chống rò rỉ thông tin; phép lũy thừa modulo đơn thuần không phải một hệ thống mã hóa an toàn hoàn chỉnh.

## 7. Trường hữu hạn trong tính toán

Một trường hữu hạn là trường có số phần tử hữu hạn. Trường có \(q\) phần tử thường được ký hiệu \(GF(q)\), với \(q\) là lũy thừa của một số nguyên tố.

Trường đơn giản nhất là:

\[
GF(2)=\{0,1\}
\]

Các phép toán là modulo 2:

| \(a\) | \(b\) | \(a+b\pmod2\) | \(a\cdot b\pmod2\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

Phép cộng trong \(GF(2)\) tương đương XOR; phép nhân tương đương AND trên bit đơn. Vì \(1+1=0\), cộng hai bit giống nhau cho 0.

Trường \(GF(2)\) là nền tảng của mạch số, phép toán bit, kiểm tra chẵn lẻ và nhiều mã phát hiện lỗi.

### 7.1. Trường \(GF(2^m)\) từ đa thức

Để xây dựng trường có \(2^m\) phần tử, ta dùng đa thức bất khả quy \(f(x)\) bậc \(m\) trên \(GF(2)\), rồi tạo vành thương:

\[
GF(2^m)=GF(2)[x]/(f(x))
\]

Mỗi phần tử có thể biểu diễn bằng một đa thức bậc nhỏ hơn \(m\), với các hệ số 0 hoặc 1. Phép cộng là cộng hệ số modulo 2; phép nhân là nhân đa thức rồi lấy phần dư khi chia cho \(f(x)\).

Ví dụ, với:

\[
f(x)=x^3+x+1
\]

ta làm việc trong trường có \(2^3=8\) phần tử. Gọi \(\alpha\) là lớp dư của \(x\). Do \(f(\alpha)=0\):

\[
\alpha^3+\alpha+1=0
\]

Trong \(GF(2)\), dấu cộng và trừ trùng nhau, nên:

\[
\alpha^3=\alpha+1
\]

Mọi phần tử có dạng:

\[
a_0+a_1\alpha+a_2\alpha^2,
\qquad a_i\in GF(2)
\]

Có đúng 8 cách chọn ba hệ số, tương ứng 8 phần tử.

Tính bất khả quy của \(f(x)\) là điều kiện quan trọng: nếu đa thức phân tích được thành các nhân tử bậc thấp hơn, vành thương có thể chứa ước của 0 và không phải trường.

## 8. Trường hữu hạn trong mã sửa lỗi

Mã sửa lỗi thêm thông tin dư vào dữ liệu để phát hiện hoặc khôi phục một số lỗi xảy ra khi lưu trữ và truyền tải.

Một họ mã quan trọng là **mã Reed–Solomon**, được xây dựng bằng đa thức trên trường hữu hạn.

Giả sử ta làm việc trên \(GF(q)\), chọn \(n\) điểm phân biệt với \(1\le k\le n\le q\):

\[
x_1,x_2,\ldots,x_n
\]

và một đa thức \(P(x)\) có bậc nhỏ hơn \(k\). Từ các hệ số của \(P\), ta tạo từ mã:

\[
(P(x_1),P(x_2),\ldots,P(x_n))
\]

Mã Reed–Solomon có tham số \([n,k,n-k+1]\) khi chọn đủ \(n\) điểm phân biệt trong trường. Vì một đa thức bậc nhỏ hơn \(k\) được xác định duy nhất bởi giá trị tại \(k\) điểm phân biệt, nên nếu biết đủ \(k\) ký hiệu không lỗi, ta có thể nội suy lại đa thức ban đầu.

Khoảng cách Hamming tối thiểu là \(d_{\min}=n-k+1\). Vì vậy mã có thể:

- Phát hiện tối đa \(d_{\min}-1=n-k\) lỗi ký hiệu.
- Sửa tối đa:

\[
t=\left\lfloor\frac{d_{\min}-1}{2}\right\rfloor
=\left\lfloor\frac{n-k}{2}\right\rfloor
\]

lỗi ký hiệu, khi không có thông tin vị trí lỗi.

Cấu trúc trường bảo đảm phép cộng, nhân và chia cho phần tử khác 0 đều hợp lệ, nhờ đó các thuật toán nội suy và giải mã có thể dùng đại số tuyến tính.

Ứng dụng thực tế của mã Reed–Solomon gồm lưu trữ dữ liệu, mã vạch hai chiều, truyền thông và hệ thống chịu lỗi. Trong các hệ thống này, mã được cấu hình theo số ký hiệu dữ liệu, số ký hiệu dư và mô hình lỗi cần xử lý.

## 9. Vành đa thức và phép tính trên đa thức

Với một trường \(F\), tập đa thức \(F[x]\) tạo thành vành. Một đa thức có dạng:

\[
P(x)=a_0+a_1x+\cdots+a_dx^d
\]

với các hệ số \(a_i\in F\).

Ta có thể cộng đa thức theo từng hệ số và nhân đa thức bằng cách phân phối. Ví dụ trên \(GF(2)\):

\[
P(x)=x^2+x+1,\qquad Q(x)=x+1
\]

Khi nhân:

\[
\begin{aligned}
P(x)Q(x)
&=(x^2+x+1)(x+1)\\
&=x^3+2x^2+2x+1
\end{aligned}
\]

Vì \(2=0\) trong \(GF(2)\), kết quả là:

\[
P(x)Q(x)=x^3+1
\]

Vành đa thức được dùng trong:

- Mã vòng (cyclic codes).
- CRC và phép chia đa thức nhị phân.
- Xây dựng trường hữu hạn mở rộng.
- Thuật toán nhân đa thức và biến đổi đại số.

### 9.1. Ý tưởng CRC qua đa thức nhị phân

Một chuỗi bit có thể được biểu diễn thành đa thức trên \(GF(2)\). Ví dụ chuỗi 1101 tương ứng:

\[
x^3+x^2+1
\]

Vì phép cộng hệ số là XOR, phép trừ đa thức cũng chính là phép cộng đa thức trong \(GF(2)\). CRC dùng phép chia đa thức để tạo phần dư kiểm tra. Khi dữ liệu bị thay đổi, phần dư tính lại thường khác phần dư được gửi, giúp phát hiện nhiều dạng lỗi.

CRC là cơ chế phát hiện lỗi, không phải mã hóa bí mật và không cung cấp xác thực chống giả mạo. Sự khác biệt này đến từ mục tiêu toán học của phép toán: kiểm tra tính toàn vẹn do lỗi ngẫu nhiên khác với bảo vệ trước đối thủ chủ động.

## 10. Đại số tuyến tính và nhóm ma trận

Một trường \(F\) cho phép xây dựng không gian vector. Vector có thể được cộng với nhau và nhân với vô hướng trong \(F\). Ma trận trên trường đó biểu diễn các phép biến đổi tuyến tính.

Tập các ma trận vuông khả nghịch kích thước \(n\) trên \(F\):

\[
GL_n(F)=\{A\in F^{n\times n}\mid\det(A)\ne0\}
\]

tạo thành nhóm dưới phép nhân ma trận:

- Ma trận đơn vị \(I\) là phần tử đơn vị.
- Ma trận nghịch đảo \(A^{-1}\) thỏa \(AA^{-1}=A^{-1}A=I\).
- Tích hai ma trận khả nghịch vẫn khả nghịch.
- Phép nhân ma trận có tính kết hợp.

Nhóm này mô tả các phép biến đổi tuyến tính khả nghịch. Nó được dùng trong đồ họa máy tính, hình học, xử lý tín hiệu, thay đổi hệ tọa độ và nhiều thuật toán số.

Trong mật mã, các phép biến đổi tuyến tính trên vector hoặc ma trận có thể là thành phần của một thiết kế. Tuy nhiên, tính khả nghịch đại số chỉ bảo đảm có thể đảo phép biến đổi; tự nó không bảo đảm tính an toàn mật mã.

## 11. Monoid trong xử lý chuỗi và hợp thành

Một **monoid** là tập \(M\) cùng phép toán \(\circ\) thỏa mãn:

1. Đóng.
2. Kết hợp.
3. Có phần tử đơn vị.

Monoid không yêu cầu mọi phần tử có nghịch đảo. Vì vậy nó phù hợp với nhiều phép toán tính toán không thể đảo ngược.

### 11.1. Chuỗi ký tự với phép nối

Tập tất cả chuỗi trên bảng chữ cái \(\Sigma\), ký hiệu \(\Sigma^*\), tạo thành monoid dưới phép nối chuỗi.

- Phép toán: nối \(u\) với \(v\), viết \(uv\).
- Đơn vị: chuỗi rỗng \(\varepsilon\).
- Kết hợp: \((uv)w=u(vw)\).

Ví dụ, đặt \(u=\text{ab}\), \(v=\text{c}\), \(w=\text{de}\). Khi đó:

\[
(uv)w=u(vw)=\text{abcde}
\]

Phép nối không giao hoán nói chung: \(\text{ab}\cdot\text{cd}\) khác \(\text{cd}\cdot\text{ab}\).

Tính kết hợp cho phép chia chuỗi thành các đoạn, xử lý từng đoạn rồi ghép kết quả theo cùng thứ tự. Đây là cơ sở cho một số phép giảm (reduce) và xử lý song song.

### 11.2. Hàm với phép hợp thành

Tập các hàm từ một tập \(X\) đến chính nó tạo thành monoid dưới phép hợp thành:

\[
(f\circ g)(x)=f(g(x))
\]

Phần tử đơn vị là hàm đồng nhất \(id_X(x)=x\). Phép hợp thành có tính kết hợp:

\[
(f\circ g)\circ h=f\circ(g\circ h)
\]

Không phải mọi hàm đều có nghịch đảo, vì vậy cấu trúc này thường là monoid chứ không phải nhóm. Nếu chỉ lấy các hàm song ánh từ \(X\) đến \(X\), ta thu được nhóm các hoán vị.

Mô hình này xuất hiện trong chuỗi biến đổi dữ liệu, pipeline xử lý và máy trạng thái hữu hạn.

## 12. Semiring trong thuật toán đồ thị

Một **semiring** là cấu trúc có hai phép toán, thường ký hiệu \(\oplus\) và \(\otimes\), với những tính chất kết hợp, phân phối và phần tử đơn vị phù hợp. Theo quy ước phổ biến:

- \((S,\oplus,0)\) là monoid giao hoán.
- \((S,\otimes,1)\) là monoid.
- Phép \(\otimes\) phân phối đối với \(\oplus\).
- \(0\) hấp thụ đối với \(\otimes\): \(0\otimes a=a\otimes0=0\).

Semiring không yêu cầu mọi phần tử có nghịch đảo. Điều này cho phép mô hình hóa những phép tính mà “cộng” và “nhân” mang ý nghĩa khác số học thông thường.

### 12.1. Boolean semiring cho khả năng đạt tới

Xét:

\[
S=\{false,true\}
\]

với:

\[
a\oplus b=a\vee b,\qquad
a\otimes b=a\wedge b
\]

Phần tử không của \(\oplus\) là false; phần tử đơn vị của \(\otimes\) là true.

Khi nhân ma trận trên Boolean semiring, phép OR kết hợp các đường đi thay thế, còn AND biểu diễn việc các cạnh liên tiếp đều tồn tại. Nếu \(A\) là ma trận kề của đồ thị, phần tử \((i,j)\) của \(A^k\) bằng true khi tồn tại một đường đi độ dài đúng \(k\) từ đỉnh \(i\) đến đỉnh \(j\).

Nhờ vậy, phép nhân ma trận Boolean có thể dùng để tính quan hệ đạt tới theo số bước.

### 12.2. Min-plus semiring cho đường đi ngắn nhất

Xét tập:

\[
S=\mathbb{R}\cup\{+\infty\}
\]

với hai phép toán:

\[
a\oplus b=\min(a,b)
\]

\[
a\otimes b=a+b
\]

Phần tử không của \(\oplus\) là \(+\infty\), vì \(\min(a,+\infty)=a\). Phần tử đơn vị của \(\otimes\) là 0, vì \(a+0=a\).

Trong phép nhân ma trận min-plus, công thức tương ứng là:

\[
(C)_{ij}=\min_k(A_{ik}+B_{kj})
\]

Nó tìm chi phí nhỏ nhất của một đường đi gồm hai đoạn: từ \(i\) đến \(k\), rồi từ \(k\) đến \(j\).

Đây là nền tảng đại số của các thuật toán đường đi ngắn nhất dựa trên quy hoạch động và phép nhân ma trận. Khi dùng cho bài toán đường đi, cần xét riêng các điều kiện về trọng số và chu trình âm để bảo đảm giá trị tối ưu được xác định.

## 13. Đồng cấu: bảo toàn cấu trúc khi chuyển biểu diễn

Một **đồng cấu** là ánh xạ giữa hai cấu trúc đại số bảo toàn phép toán tương ứng.

Với hai nhóm \((G,\circ)\), \((H,\star)\), ánh xạ:

\[
\phi:G\to H
\]

là đồng cấu nhóm nếu:

\[
\phi(a\circ b)=\phi(a)\star\phi(b)
\]

với mọi \(a,b\in G\).

Tính chất này cho phép chuyển một phép tính trong cấu trúc nguồn sang cấu trúc đích mà vẫn giữ kết quả tương ứng.

Ví dụ, ánh xạ:

\[
\phi:\mathbb{Z}\to\mathbb{Z}_m,\qquad
\phi(a)=[a]
\]

bảo toàn phép cộng:

\[
\phi(a+b)=[a+b]=[a]+[b]
\]

Đây là phép chuyển từ số nguyên sang lớp dư modulo \(m\). Nó cho phép thực hiện phép tính trong một tập hữu hạn mà vẫn giữ quan hệ cộng tương ứng.

### 13.1. Đồng cấu và tính toán bảo toàn phép toán

Một phép mã hóa có tính đồng cấu theo một phép toán nếu kết hợp các bản mã theo phép toán tương ứng cho kết quả giải mã tương đương với việc thực hiện phép toán trên bản rõ.

Ở dạng trừu tượng, bỏ qua ngẫu nhiên hóa và cách biểu diễn bản mã, tính chất bảo toàn phép toán được viết:

\[
E(a\circ b)=E(a)\star E(b)
\]

trong đó \(E\) là phép mã hóa, \(\circ\) là phép toán trên bản rõ và \(\star\) là phép toán tương ứng trên bản mã. Khi hệ mã hóa thỏa điều kiện đúng đắn, giải mã kết quả ở vế phải sẽ khôi phục \(a\circ b\).

Một số hệ mã hóa đồng cấu cho phép thực hiện phép cộng hoặc phép nhân trên dữ liệu đã mã hóa mà không cần giải mã trước. Tính chất này hữu ích cho tính toán trên dữ liệu được bảo vệ, nhưng cần phân biệt:

- Bảo toàn phép toán là một tính chất đại số.
- Tính bí mật, khả năng chống giả mạo và mô hình đe dọa là các yêu cầu an toàn khác.
- Không phải mọi phép đồng cấu đều tạo ra một hệ mã hóa an toàn.

## 14. Tóm tắt cấu trúc và ứng dụng

| Bài toán | Cấu trúc đại số | Phép toán cốt lõi | Lý do phù hợp |
|---|---|---|---|
| Thỏa thuận khóa Diffie–Hellman | Nhóm cyclic hữu hạn | Lũy thừa nhóm | Hai bên tính cùng \(g^{ab}\) từ các giá trị công khai |
| RSA | Vành modulo và nhóm phần tử khả nghịch | Lũy thừa modulo, nghịch đảo modulo | Tính đúng đắn dựa trên số học modulo và định lý số dư Trung Hoa |
| Mã sửa lỗi Reed–Solomon | Trường hữu hạn | Cộng, nhân, chia | Nội suy đa thức và giải hệ tuyến tính |
| CRC và mã vòng | Vành đa thức trên \(GF(2)\) | Cộng, nhân, chia đa thức | Biểu diễn chuỗi bit bằng đa thức |
| Đồ họa và biến đổi tuyến tính | Trường, không gian vector, nhóm ma trận | Cộng vector, nhân ma trận | Biến đổi có thể hợp thành và đảo ngược |
| Xử lý chuỗi | Monoid | Nối chuỗi | Tính kết hợp và chuỗi rỗng làm đơn vị |
| Đường đi ngắn nhất | Min-plus semiring | min và cộng | Kết hợp chi phí các đoạn và chọn đường rẻ nhất |
| Khả năng đạt tới | Boolean semiring | OR và AND | Kết hợp các lựa chọn đường đi và điều kiện cạnh |

Bảng cho thấy cùng một bài toán tính toán có thể được nhìn như phép tính trên một cấu trúc trừu tượng. Khi đã xác định cấu trúc, ta có thể dùng các định lý và thuật toán chung thay vì thiết kế lại mọi phép biến đổi từ đầu.

## 15. Quy trình chọn cấu trúc đại số cho một bài toán

Khi mô hình hóa một bài toán, hãy đi theo trình tự:

1. **Xác định đối tượng:** phần tử là số, lớp dư, vector, ma trận, chuỗi, đa thức hay trạng thái?
2. **Xác định phép toán:** bài toán cần cộng, nhân, hợp thành, lấy min/max hay phép biến đổi nào?
3. **Kiểm tra tính đóng:** kết quả của phép toán có còn nằm trong tập không?
4. **Kiểm tra tính kết hợp:** có thể đổi cách nhóm phép toán để chia nhỏ hoặc xử lý song song không?
5. **Tìm đơn vị:** có phần tử nào không làm thay đổi kết quả khi kết hợp không?
6. **Kiểm tra nghịch đảo:** có thể đảo phép toán cho mọi phần tử hay chỉ một tập con?
7. **Kiểm tra phân phối:** nếu có hai phép toán, chúng tương tác ra sao?
8. **Chọn cấu trúc tối thiểu phù hợp:** nhóm, vành, trường, monoid hay semiring.
9. **Chứng minh tính đúng đắn:** giải thích vì sao phép toán trong mô hình phản ánh đúng thao tác của bài toán.
10. **Xét giới hạn ứng dụng:** các tiên đề bảo đảm điều gì và không bảo đảm điều gì, đặc biệt với yêu cầu an toàn mật mã hoặc hiệu năng.

Ví dụ, nếu cần cộng và nhân lớp dư modulo \(m\), \(\mathbb{Z}_m\) là vành. Nếu cần chia cho mọi phần tử khác 0, cần \(m\) là số nguyên tố để \(\mathbb{Z}_m\) là trường. Nếu chỉ cần nhân và đảo các phần tử khả nghịch, dùng nhóm \(\mathbb{Z}_m^\times\).

## 16. Những lỗi thường gặp

1. **Nhầm vành với trường:** trong vành, phần tử khác 0 có thể không có nghịch đảo nhân.
2. **Cho rằng \(\mathbb{Z}_m\) luôn là trường:** chỉ khi \(m\) là số nguyên tố thì \(\mathbb{Z}_m\) mới là trường.
3. **Dùng nghịch đảo modulo khi ƯCLN khác 1:** \([a]\) khả nghịch modulo \(m\) khi và chỉ khi \(\gcd(a,m)=1\).
4. **Nhầm nhóm cộng với nhóm nhân:** phần tử đơn vị và nghịch đảo phụ thuộc phép toán đang xét.
5. **Cho rằng mọi phép biến đổi đều có nghịch đảo:** hàm bất kỳ tạo monoid dưới hợp thành; chỉ các song ánh mới có nghịch đảo.
6. **Nhầm CRC với mã hóa:** CRC phát hiện lỗi truyền tải, không giữ bí mật và không xác thực nguồn gửi.
7. **Cho rằng tính đồng cấu tự động bảo đảm an toàn:** bảo toàn phép toán là tính chất đại số, không thay thế chứng minh an toàn.
8. **Dùng trường khi cấu trúc chỉ là vành:** các thuật toán có phép chia cần kiểm tra nghịch đảo có tồn tại.
9. **Bỏ qua điều kiện của thuật toán đồ thị:** min-plus mô tả phép kết hợp chi phí, nhưng chu trình âm có thể làm bài toán đường đi ngắn nhất không có giá trị hữu hạn.
10. **Không xác định rõ phép toán:** cùng một tập có thể tạo thành nhóm, vành hoặc trường tùy phép toán được chọn và các tiên đề được thỏa mãn.

## 17. Bài tập tự kiểm tra

**Bài 1.** Trong \(\mathbb{Z}_{10}\), lớp dư \([3]\) có nghịch đảo nhân không? Nếu có, hãy tìm nghịch đảo.

**Đáp án:** Có vì \(\gcd(3,10)=1\). Ta có \(3\cdot7=21\equiv1\pmod{10}\), nên \([3]^{-1}=[7]\).

**Bài 2.** Vì sao \(\mathbb{Z}_8\) không phải trường?

**Đáp án:** Vì có hai phần tử khác 0 là \([2]\) và \([4]\) nhưng \([2][4]=[0]\). Do đó \([2]\) không có nghịch đảo nhân.

**Bài 3.** Trong Diffie–Hellman, vì sao hai bên tính được cùng khóa?

**Đáp án:** Vì phép lũy thừa trong nhóm cho \((g^b)^a=g^{ba}=g^{ab}=(g^a)^b\).

**Bài 4.** Tập chuỗi trên bảng chữ cái hữu hạn tạo monoid dưới phép nối. Phần tử đơn vị là gì?

**Đáp án:** Chuỗi rỗng \(\varepsilon\), vì nối chuỗi rỗng vào đầu hoặc cuối một chuỗi không làm thay đổi chuỗi đó.

**Bài 5.** Trong min-plus semiring, hai phép toán là gì và phần tử đơn vị tương ứng là gì?

**Đáp án:** Phép cộng của semiring là \(\min\), có phần tử không \(+\infty\); phép nhân là phép cộng số học, có phần tử đơn vị 0.

## Kết luận

Cấu trúc đại số cung cấp ngôn ngữ chung để mô hình hóa phép toán trong mật mã và tính toán. Nhóm mô tả phép biến đổi khả nghịch và là nền tảng của Diffie–Hellman; vành modulo và nhóm phần tử khả nghịch hỗ trợ RSA; trường hữu hạn cung cấp phép toán cho mã sửa lỗi và đại số tuyến tính; vành đa thức hỗ trợ CRC; monoid mô tả phép nối và hợp thành; semiring giúp xây dựng thuật toán đường đi ngắn nhất và khả năng đạt tới.

Khi áp dụng, cần xác định đúng tập phần tử, phép toán và các tiên đề được thỏa mãn. Đặc biệt, không được giả định mọi phần tử khác 0 đều có nghịch đảo trong một vành, hoặc xem tính đúng đắn đại số là bằng chứng đầy đủ cho an toàn mật mã. Việc chọn đúng cấu trúc giúp chứng minh phép tính hợp lệ, tái sử dụng định lý và thiết kế thuật toán có cơ sở toán học rõ ràng.
