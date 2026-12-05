# Nhóm, nghịch đảo và các ví dụ

Trong đại số trừu tượng, một phép toán có thể được nghiên cứu thông qua những quy tắc mà nó thỏa mãn, thay vì chỉ qua các con số cụ thể. **Nhóm** (group) là một cấu trúc đại số gồm một tập hợp cùng một phép toán hai ngôi, trong đó phép toán có tính kết hợp, có phần tử đơn vị và mọi phần tử đều có nghịch đảo. Các quy tắc này tạo nên một khuôn khổ thống nhất để nghiên cứu phép cộng, phép nhân khả nghịch, phép hợp thành và phép biến đổi đối xứng.

Khái niệm nhóm giúp giải thích vì sao nhiều phép toán khác nhau có cùng hành vi đại số. Chẳng hạn, số nguyên với phép cộng, các số thực khác 0 với phép nhân, các phép quay của một hình vuông với phép hợp thành đều tạo thành nhóm. Nhóm cũng là nền tảng của số học modulo, mật mã, lý thuyết mã hóa, hình học và thuật toán trên các cấu trúc rời rạc.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, nơi người học xây dựng khả năng lập luận về cấu trúc toán học và mô hình hóa các phép toán. Ta sẽ định nghĩa nhóm, làm rõ phần tử đơn vị và nghịch đảo, chứng minh một số tính chất cơ bản, rồi kiểm tra các ví dụ và phản ví dụ.

## 1. Phép toán hai ngôi và cấu trúc đại số

Cho tập hợp \(S\). Một **phép toán hai ngôi** trên \(S\) là một quy tắc nhận hai phần tử của \(S\) và trả về một phần tử cũng thuộc \(S\). Viết dưới dạng:

\[
*:S\times S\to S
\]

Với \(a,b\in S\), kết quả được ký hiệu là \(a*b\).

Điều kiện đầu ra thuộc \(S\) được gọi là **tính đóng** (closure):

\[
\forall a,b\in S,\quad a*b\in S
\]

Ví dụ, phép cộng là phép toán hai ngôi trên \(\mathbb{Z}\), vì tổng của hai số nguyên luôn là số nguyên. Phép chia không phải phép toán hai ngôi trên \(\mathbb{Z}\), vì chẳng hạn \(1/2\notin\mathbb{Z}\), đồng thời phép chia cho 0 không xác định.

Một cấu trúc đại số thường gồm:

- Một tập hợp các phần tử.
- Một hoặc nhiều phép toán được định nghĩa trên tập đó.
- Các tiên đề mô tả hành vi của phép toán.

Nhóm là một cấu trúc có một phép toán hai ngôi thỏa mãn bốn điều kiện: đóng, kết hợp, có đơn vị và có nghịch đảo.

## 2. Định nghĩa nhóm

Một **nhóm** là cặp \((G,*)\), trong đó \(G\) là tập hợp không rỗng và \(*\) là phép toán hai ngôi trên \(G\), thỏa mãn các tiên đề sau.

### 2.1. Tính đóng

Với mọi \(a,b\in G\):

\[
a*b\in G
\]

Kết quả của phép toán vẫn nằm trong tập đang xét. Nếu tính đóng không đúng, phép toán không tạo thành cấu trúc nhóm trên tập đó.

### 2.2. Tính kết hợp

Với mọi \(a,b,c\in G\):

\[
(a*b)*c=a*(b*c)
\]

Có thể thay đổi cách đặt ngoặc trong một phép toán gồm nhiều phần tử mà không làm thay đổi kết quả. Tính kết hợp không có nghĩa là được phép đổi thứ tự các phần tử.

Ví dụ, phép cộng số nguyên có tính kết hợp:

\[
(2+3)+4=2+(3+4)
\]

Nhưng phép trừ không có tính kết hợp:

\[
(8-5)-2=1,\qquad 8-(5-2)=5
\]

### 2.3. Phần tử đơn vị

Tồn tại một phần tử \(e\in G\) sao cho với mọi \(a\in G\):

\[
e*a=a*e=a
\]

Phần tử \(e\) được gọi là **phần tử đơn vị** (identity element).

Đơn vị có thể khác nhau tùy phép toán:

- Với phép cộng, đơn vị là \(0\), vì \(0+a=a+0=a\).
- Với phép nhân, đơn vị là \(1\), vì \(1\cdot a=a\cdot1=a\).
- Với phép hợp thành hàm hoặc phép biến đổi, đơn vị là phép biến đổi không làm thay đổi đối tượng.

### 2.4. Phần tử nghịch đảo

Với mỗi \(a\in G\), tồn tại một phần tử \(b\in G\) sao cho:

\[
a*b=b*a=e
\]

Phần tử \(b\) được gọi là **nghịch đảo** của \(a\), ký hiệu \(a^{-1}\). Vì vậy:

\[
a*a^{-1}=a^{-1}*a=e
\]

Trong nhóm, mọi phần tử đều phải có nghịch đảo thuộc chính tập \(G\).

Ký hiệu \(a^{-1}\) là ký hiệu trừu tượng cho nghịch đảo theo phép toán đang xét. Nó không phải lúc nào cũng có nghĩa là \(1/a\). Với nhóm cộng, nghịch đảo của \(a\) là \(-a\); với nhóm các phép biến đổi, nghịch đảo là phép biến đổi đưa đối tượng trở về trạng thái ban đầu.

### 2.5. Nhóm Abel

Một nhóm được gọi là **nhóm Abel** (hay nhóm giao hoán) nếu phép toán còn thỏa mãn:

\[
a*b=b*a,\qquad \forall a,b\in G
\]

Tính giao hoán là điều kiện bổ sung, không nằm trong định nghĩa nhóm tổng quát. Có những nhóm mà thứ tự thực hiện phép toán làm thay đổi kết quả.

## 3. Đơn vị và nghịch đảo là duy nhất

Các tiên đề nhóm bảo đảm phần tử đơn vị và nghịch đảo không mơ hồ.

### 3.1. Tính duy nhất của phần tử đơn vị

Giả sử \(e\) và \(e'\) đều là phần tử đơn vị của \(G\). Vì \(e\) là đơn vị:

\[
e*e'=e'
\]

Vì \(e'\) cũng là đơn vị:

\[
e*e'=e
\]

Do đó \(e=e'\). Vậy phần tử đơn vị của một nhóm là duy nhất.

### 3.2. Tính duy nhất của nghịch đảo

Giả sử \(b\) và \(c\) đều là nghịch đảo của \(a\), tức:

\[
a*b=b*a=e,\qquad a*c=c*a=e
\]

Khi đó:

\[
\begin{aligned}
b
&=b*e\\
&=b*(a*c)\\
&=(b*a)*c\\
&=e*c\\
&=c
\end{aligned}
\]

Ta đã dùng tính kết hợp và định nghĩa nghịch đảo. Vì \(b=c\), nghịch đảo của mỗi phần tử là duy nhất.

Do đó ký hiệu \(a^{-1}\) xác định chính xác một phần tử trong nhóm.

## 4. Các tính chất cơ bản của nghịch đảo

Từ các tiên đề nhóm, ta suy ra một số quy tắc quan trọng.

### 4.1. Nghịch đảo của đơn vị

\[
e^{-1}=e
\]

Vì \(e*e=e\), nên \(e\) chính là nghịch đảo của nó. Tính duy nhất của nghịch đảo bảo đảm không có phần tử nào khác là nghịch đảo của \(e\).

### 4.2. Nghịch đảo của nghịch đảo

\[
(a^{-1})^{-1}=a
\]

Thật vậy, \(a^{-1}*a=a*a^{-1}=e\), nên \(a\) là nghịch đảo của \(a^{-1}\).

### 4.3. Nghịch đảo của tích

Với mọi \(a,b\in G\):

\[
\boxed{(a*b)^{-1}=b^{-1}*a^{-1}}
\]

Thứ tự bị đảo ngược. Ta kiểm tra:

\[
\begin{aligned}
(a*b)*(b^{-1}*a^{-1})
&=a*(b*b^{-1})*a^{-1}\\
&=a*e*a^{-1}\\
&=e
\end{aligned}
\]

Tương tự:

\[
(b^{-1}*a^{-1})*(a*b)=e
\]

Vì vậy \(b^{-1}*a^{-1}\) là nghịch đảo của \(a*b\).

Nếu nhóm Abel, phép toán giao hoán nên có thể viết tương đương \(a^{-1}*b^{-1}\). Với nhóm không giao hoán, không được tự ý đổi thứ tự này.

### 4.4. Phương trình có thể khử cùng một phần tử

Nếu \(a*x=a*y\), ta nhân hai vế bên trái với \(a^{-1}\):

\[
a^{-1}*(a*x)=a^{-1}*(a*y)
\]

Dùng tính kết hợp và \(a^{-1}*a=e\):

\[
e*x=e*y
\]

Suy ra:

\[
x=y
\]

Đây là **luật khử trái**. Tương tự, nếu \(x*a=y*a\), ta nhân bên phải với \(a^{-1}\) và thu được \(x=y\), gọi là luật khử phải.

Luật khử là hệ quả của sự tồn tại nghịch đảo. Nó giúp giải phương trình trong nhóm mà không cần giả sử phép toán giao hoán.

## 5. Ví dụ 1: số nguyên với phép cộng

Xét:

\[
(\mathbb{Z},+)
\]

Ta kiểm tra bốn tiên đề:

- **Đóng:** nếu \(a,b\in\mathbb{Z}\), thì \(a+b\in\mathbb{Z}\).
- **Kết hợp:** \((a+b)+c=a+(b+c)\).
- **Đơn vị:** \(0\), vì \(a+0=0+a=a\).
- **Nghịch đảo:** với mỗi \(a\), phần tử \(-a\) thuộc \(\mathbb{Z}\) và \(a+(-a)=(-a)+a=0\).

Vậy \((\mathbb{Z},+)\) là một nhóm. Vì phép cộng số nguyên còn giao hoán, đây là nhóm Abel.

Tương tự:

\[
(\mathbb{Q},+),\qquad(\mathbb{R},+)
\]

đều là nhóm Abel.

Tập số tự nhiên không âm với phép cộng không phải nhóm, vì các số dương không có nghịch đảo cộng trong tập này. Chẳng hạn, không có \(b\in\mathbb{N}_0\) sao cho \(3+b=0\).

## 6. Ví dụ 2: số thực khác 0 với phép nhân

Xét tập:

\[
\mathbb{R}^{\times}=\mathbb{R}\setminus\{0\}
\]

với phép nhân thông thường.

Ta kiểm tra:

- **Đóng:** tích của hai số thực khác 0 vẫn khác 0.
- **Kết hợp:** \((ab)c=a(bc)\).
- **Đơn vị:** \(1\), vì \(1a=a1=a\).
- **Nghịch đảo:** với mọi \(a\ne0\), số \(1/a\) là số thực khác 0 và \(a(1/a)=1\).

Vậy \((\mathbb{R}^{\times},\cdot)\) là nhóm Abel.

Nếu thay tập nguồn bằng toàn bộ \(\mathbb{R}\), kể cả 0, thì cấu trúc không còn là nhóm theo phép nhân: 0 không có nghịch đảo nhân vì không tồn tại số thực \(b\) sao cho \(0\cdot b=1\).

Ví dụ này cho thấy việc chọn tập hợp là một phần thiết yếu của cấu trúc đại số. Cùng một phép toán có thể tạo thành nhóm trên một tập nhưng không tạo thành nhóm trên tập lớn hơn.

## 7. Ví dụ 3: nhóm cộng modulo \(n\)

Với số nguyên dương \(n\), tập các lớp dư modulo \(n\) được ký hiệu:

\[
\mathbb{Z}_n=\{[0],[1],\ldots,[n-1]\}
\]

Phép cộng modulo \(n\) được định nghĩa:

\[
[a]+[b]=[a+b]
\]

trong đó kết quả được lấy theo lớp dư modulo \(n\).

Ví dụ với \(n=5\):

\[
[3]+[4]=[7]=[2]
\]

vì \(7\equiv2\pmod5\).

Ta có:

- **Đóng:** tổng hai lớp dư vẫn là một lớp dư modulo \(n\).
- **Kết hợp:** kế thừa tính kết hợp của phép cộng số nguyên.
- **Đơn vị:** \([0]\).
- **Nghịch đảo:** nghịch đảo cộng của \([a]\) là \([-a]\), tương đương \([n-a]\) nếu \(a\ne0\).

Do phép cộng modulo có tính giao hoán, \((\mathbb{Z}_n,+)\) là nhóm Abel hữu hạn.

### 7.1. Bảng phép toán trong \(\mathbb{Z}_5\)

| \(+\) | [0] | [1] | [2] | [3] | [4] |
|---|---:|---:|---:|---:|---:|
| **[0]** | [0] | [1] | [2] | [3] | [4] |
| **[1]** | [1] | [2] | [3] | [4] | [0] |
| **[2]** | [2] | [3] | [4] | [0] | [1] |
| **[3]** | [3] | [4] | [0] | [1] | [2] |
| **[4]** | [4] | [0] | [1] | [2] | [3] |

Từ bảng:

- Hàng và cột \([0]\) giữ nguyên phần tử, nên \([0]\) là đơn vị.
- \([1]\) và \([4]\) là một cặp nghịch đảo vì \([1]+[4]=[0]\).
- \([2]\) và \([3]\) là một cặp nghịch đảo vì \([2]+[3]=[0]\).
- \([0]\) là nghịch đảo của chính nó.

Phép cộng modulo hữu ích khi mô hình hóa bộ đếm vòng, chỉ số quay vòng, thời gian theo chu kỳ và các trạng thái tuần hoàn.

## 8. Ví dụ 4: nhóm nhân modulo và điều kiện khả nghịch

Không phải mọi lớp dư modulo \(n\) đều có nghịch đảo nhân. Ta xét tập các lớp dư nguyên tố cùng nhau với \(n\):

\[
\mathbb{Z}_n^\times=
\{[a]\in\mathbb{Z}_n\mid\gcd(a,n)=1\}
\]

với phép nhân modulo \(n\).

Một lớp dư \([a]\) có nghịch đảo nhân khi tồn tại \([b]\) sao cho:

\[
[a][b]=[1]
\]

Điều này tương đương:

\[
ab\equiv1\pmod n
\]

Theo định lý Bézout, nghịch đảo như vậy tồn tại khi và chỉ khi \(\gcd(a,n)=1\).

Ví dụ với \(n=8\):

\[
\mathbb{Z}_8^\times=\{[1],[3],[5],[7]\}
\]

Ta có:

\[
[3]\cdot[3]=[9]=[1]
\]

nên \([3]^{-1}=[3]\). Tương tự:

\[
[5]\cdot[5]=[25]=[1],\qquad
[7]\cdot[7]=[49]=[1]
\]

Nhóm nhân modulo 8 có đơn vị \([1]\), và mọi phần tử trong tập trên đều có nghịch đảo. Phép nhân modulo giao hoán, nên đây là nhóm Abel.

Nếu lấy toàn bộ \(\mathbb{Z}_8\) với phép nhân modulo 8, cấu trúc không phải nhóm vì \([0]\), \([2]\), \([4]\), \([6]\) không có nghịch đảo nhân.

## 9. Ví dụ 5: nhóm các phép hoán vị

Một **hoán vị** của tập hữu hạn \(A\) là một song ánh từ \(A\) đến chính nó. Tập tất cả hoán vị của \(A\), với phép hợp thành hàm, tạo thành một nhóm.

Ký hiệu nhóm hoán vị của tập \(n\) phần tử là \(S_n\), còn gọi là nhóm đối xứng bậc \(n\).

Ta kiểm tra:

- **Đóng:** hợp thành của hai song ánh vẫn là song ánh.
- **Kết hợp:** phép hợp thành hàm có tính kết hợp.
- **Đơn vị:** hàm đồng nhất \(id_A\), với \(id_A(x)=x\).
- **Nghịch đảo:** mỗi song ánh có hàm nghịch đảo, cũng là một song ánh từ \(A\) đến \(A\).

Vậy \(S_n\) là một nhóm.

### 9.1. Ví dụ với tập ba phần tử

Cho \(A=\{1,2,3\}\). Xét hoán vị:

\[
\sigma:
\begin{cases}
1\mapsto2\\
2\mapsto3\\
3\mapsto1
\end{cases}
\]

Nghịch đảo của \(\sigma\) đưa mỗi phần tử trở lại vị trí ban đầu:

\[
\sigma^{-1}:
\begin{cases}
1\mapsto3\\
2\mapsto1\\
3\mapsto2
\end{cases}
\]

Ta có:

\[
\sigma^{-1}\circ\sigma
=\sigma\circ\sigma^{-1}=id_A
\]

Nhóm \(S_3\) có \(3!=6\) hoán vị. Với \(n\ge3\), nhóm \(S_n\) không giao hoán nói chung: hợp thành hai hoán vị có thể phụ thuộc vào thứ tự thực hiện.

Điều này cung cấp một ví dụ quan trọng về nhóm không Abel.

## 10. Ví dụ 6: nhóm các ma trận khả nghịch

Với một trường số \(F\), xét tập các ma trận vuông kích thước \(n\times n\) có định thức khác 0:

\[
GL_n(F)=\{A\in F^{n\times n}\mid\det(A)\ne0\}
\]

với phép nhân ma trận.

Các ma trận trong tập này đều khả nghịch:

- **Đóng:** tích hai ma trận khả nghịch vẫn khả nghịch vì \((AB)^{-1}=B^{-1}A^{-1}\).
- **Kết hợp:** phép nhân ma trận có tính kết hợp.
- **Đơn vị:** ma trận đơn vị \(I_n\).
- **Nghịch đảo:** theo định nghĩa, mỗi ma trận có định thức khác 0 có ma trận nghịch đảo cùng kích thước.

Do đó \(GL_n(F)\) là một nhóm, gọi là nhóm tuyến tính tổng quát.

Với \(n\ge2\), nhóm này không giao hoán nói chung vì phép nhân ma trận không giao hoán. Chẳng hạn, trên số thực, đặt:

\[
A=\begin{bmatrix}1&1\\0&1\end{bmatrix},
\qquad
B=\begin{bmatrix}1&0\\1&1\end{bmatrix}
\]

Ta có:

\[
AB=\begin{bmatrix}2&1\\1&1\end{bmatrix},
\qquad
BA=\begin{bmatrix}1&1\\1&2\end{bmatrix}
\]

nên \(AB\ne BA\). Cả hai ma trận đều có định thức bằng 1, vì vậy đều thuộc \(GL_2(\mathbb{R})\).

## 11. Ví dụ về cấu trúc không phải nhóm

Kiểm tra phản ví dụ giúp hiểu vai trò riêng của từng tiên đề.

### 11.1. Số tự nhiên với phép cộng

\[
(\mathbb{N}_0,+)
\]

có tính đóng, kết hợp và đơn vị 0. Nhưng số 2 không có nghịch đảo cộng trong \(\mathbb{N}_0\), vì không có số tự nhiên không âm \(b\) sao cho \(2+b=0\). Do đó đây không phải nhóm.

### 11.2. Số nguyên với phép nhân

\[
(\mathbb{Z},\cdot)
\]

có tính đóng, kết hợp và đơn vị 1. Nhưng phần tử 2 không có nghịch đảo nhân trong \(\mathbb{Z}\), vì \(1/2\notin\mathbb{Z}\). Vì vậy không phải nhóm.

### 11.3. Số nguyên khác 0 với phép nhân

\[
(\mathbb{Z}\setminus\{0\},\cdot)
\]

vẫn không phải nhóm. Chẳng hạn, 2 không có nghịch đảo nhân là số nguyên. Loại bỏ số 0 là chưa đủ; cần bảo đảm mọi phần tử đều có nghịch đảo thuộc tập đang xét.

### 11.4. Phép trừ trên số nguyên

Phép trừ có tính đóng trên \(\mathbb{Z}\), nhưng không có tính kết hợp:

\[
(8-5)-2=1\ne5=8-(5-2)
\]

Vì vậy \((\mathbb{Z},-)\) không phải nhóm.

### 11.5. Ma trận suy biến

Tập tất cả ma trận vuông với phép nhân có tính đóng, kết hợp và có ma trận đơn vị. Tuy nhiên, ma trận suy biến có định thức bằng 0 không có nghịch đảo. Vì vậy tập tất cả ma trận vuông không phải nhóm nhân; chỉ tập các ma trận khả nghịch tạo thành nhóm.

## 12. Cấp của nhóm và cấp của phần tử

Nếu một nhóm \(G\) có hữu hạn phần tử, số phần tử của nó được gọi là **cấp của nhóm**, ký hiệu \(|G|\).

Ví dụ:

\[
|\mathbb{Z}_5|=5,\qquad |S_3|=6
\]

Nếu \(G\) có vô hạn phần tử, ta gọi đó là nhóm vô hạn.

Với một phần tử \(a\in G\), **cấp của phần tử** là số nguyên dương nhỏ nhất \(k\) sao cho:

\[
a^k=e
\]

nếu tồn tại \(k\). Ở đây lũy thừa được định nghĩa theo phép toán nhóm:

\[
a^2=a*a,\qquad a^3=a*a*a
\]

Nếu không tồn tại số nguyên dương \(k\) như vậy, phần tử có cấp vô hạn.

Với nhóm viết theo phép cộng, ta dùng bội:

\[
ka=\underbrace{a+\cdots+a}_{k\text{ lần}}
\]

và tìm số nguyên dương nhỏ nhất \(k\) sao cho \(ka=0\).

Ví dụ trong nhóm cộng \(\mathbb{Z}_6\):

- Phần tử \([0]\) có cấp 1 vì \([0]=[0]\).
- Phần tử \([2]\) có cấp 3 vì \(3[2]=[6]=[0]\), còn \([2]\ne[0]\) và \(2[2]=[4]\ne[0]\).
- Phần tử \([1]\) có cấp 6.

Cấp của phần tử giúp hiểu chu kỳ của phép toán lặp, chẳng hạn trạng thái quay vòng hoặc lặp phép biến đổi.

## 13. Giải phương trình trong nhóm

Nghịch đảo cho phép giải các phương trình dạng đơn giản mà không cần phép toán giao hoán.

Xét phương trình:

\[
a*x=b
\]

Nhân bên trái với \(a^{-1}\):

\[
a^{-1}*(a*x)=a^{-1}*b
\]

Dùng tính kết hợp:

\[
(a^{-1}*a)*x=a^{-1}*b
\]

Suy ra:

\[
\boxed{x=a^{-1}*b}
\]

Tương tự, với phương trình:

\[
x*a=b
\]

nhân bên phải với \(a^{-1}\):

\[
\boxed{x=b*a^{-1}}
\]

Trong nhóm không giao hoán, hai công thức khác nhau về vị trí của nghịch đảo. Không được tự ý viết \(a^{-1}*b=b*a^{-1}\).

Ví dụ trong nhóm hoán vị, nếu \(\sigma\circ\tau=\rho\), ta giải được:

\[
\tau=\sigma^{-1}\circ\rho
\]

Thứ tự hợp thành được giữ nguyên. Quy tắc này cũng xuất hiện trong nhóm ma trận khả nghịch: phương trình \(AX=B\) có nghiệm duy nhất \(X=A^{-1}B\), còn \(XA=B\) có nghiệm \(X=BA^{-1}\).

## 14. Nhóm con

Một tập con \(H\subseteq G\) là **nhóm con** nếu \(H\) cũng là nhóm với phép toán được kế thừa từ \(G\). Ký hiệu:

\[
H\le G
\]

Để kiểm tra một tập con không rỗng \(H\) là nhóm con, ta có thể dùng tiêu chuẩn:

\[
\forall a,b\in H,\quad a*b^{-1}\in H
\]

Tiêu chuẩn này tương đương với việc \(H\) đóng dưới phép toán, chứa đơn vị và chứa nghịch đảo. Trong thực hành, cần chú ý phép toán của \(H\) chính là phép toán đã định nghĩa trên \(G\).

Ví dụ, tập các số nguyên chẵn:

\[
2\mathbb{Z}=\{\ldots,-4,-2,0,2,4,\ldots\}
\]

là nhóm con của \((\mathbb{Z},+)\):

- Hiệu của hai số chẵn vẫn là số chẵn.
- Tập này không rỗng và chứa 0.
- Nghịch đảo cộng của một số chẵn vẫn là số chẵn.

Ngược lại, tập các số nguyên dương không là nhóm con của \((\mathbb{Z},+)\), vì không chứa đơn vị 0 và không chứa nghịch đảo cộng của các phần tử dương.

Nhóm con cho phép phân tích một nhóm lớn thành các cấu trúc nhỏ hơn có cùng phép toán.

## 15. Cách kiểm tra một cấu trúc có phải nhóm

Khi được cho tập \(G\) và phép toán \(*\), hãy kiểm tra theo trình tự:

1. **Xác định miền:** tập \(G\) có không rỗng và phép toán được định nghĩa cho mọi cặp trong \(G\) không?
2. **Kiểm tra tính đóng:** \(a*b\) có luôn thuộc \(G\)?
3. **Kiểm tra tính kết hợp:** có thể chứng minh \((a*b)*c=a*(b*c)\) với mọi \(a,b,c\in G\)?
4. **Tìm phần tử đơn vị:** có một \(e\in G\) thỏa \(e*a=a*e=a\) cho mọi \(a\)?
5. **Tìm nghịch đảo:** với mỗi \(a\in G\), có \(a^{-1}\in G\) sao cho hai thứ tự nhân đều cho \(e\)?
6. **Kiểm tra giao hoán nếu cần:** nếu \(a*b=b*a\) với mọi cặp, nhóm là Abel.
7. **Dùng phản ví dụ khi một tiên đề sai:** chỉ cần một cặp hoặc một bộ ba vi phạm để kết luận không phải nhóm.

Không nên kiểm tra nhóm chỉ bằng cách thử vài phép tính. Các tiên đề phải đúng với mọi phần tử thuộc tập đang xét.

## 16. Những lỗi thường gặp

1. **Nhầm nhóm với nhóm Abel:** nhóm không bắt buộc có tính giao hoán.
2. **Quên tính đóng:** phép toán có thể cho kết quả nằm ngoài tập đã chọn.
3. **Nhầm đơn vị với số 1:** đơn vị phụ thuộc phép toán; với phép cộng là 0.
4. **Cho rằng mọi phần tử đều có nghịch đảo nhân:** nghịch đảo luôn được xác định theo phép toán của nhóm.
5. **Nhầm nghịch đảo với phép chia:** trong nhóm hoán vị hoặc nhóm ma trận, nghịch đảo là phép biến đổi hoặc ma trận, không phải \(1/a\).
6. **Chỉ kiểm tra một chiều của nghịch đảo:** cần \(a*a^{-1}=e\) và \(a^{-1}*a=e\) theo định nghĩa nhóm.
7. **Đổi thứ tự trong nhóm không giao hoán:** nói chung \(a*b\ne b*a\).
8. **Bỏ qua tập nền:** số nguyên với phép cộng là nhóm, nhưng số tự nhiên không âm với phép cộng thì không.
9. **Kết luận từ vài ví dụ:** một số phép tính đúng không chứng minh được các tiên đề đúng cho mọi phần tử.

## Kết luận

Nhóm là một tập hợp không rỗng cùng phép toán hai ngôi thỏa mãn tính đóng, kết hợp, có phần tử đơn vị và mỗi phần tử có nghịch đảo. Đơn vị và nghịch đảo đều duy nhất; từ các tiên đề có thể suy ra luật khử, công thức nghịch đảo của tích và cách giải phương trình trong nhóm. Nếu phép toán còn giao hoán, nhóm được gọi là nhóm Abel.

Các ví dụ như số nguyên với phép cộng, lớp dư modulo với phép cộng, các lớp dư khả nghịch với phép nhân, nhóm hoán vị và nhóm ma trận khả nghịch cho thấy cùng một cấu trúc có thể xuất hiện trong nhiều miền khác nhau. Kiểm tra đúng tập nền và từng tiên đề giúp phân biệt nhóm với những cấu trúc gần giống nhưng thiếu nghịch đảo hoặc tính kết hợp. Đây là nền tảng để nghiên cứu cấu trúc đại số và ứng dụng chúng trong số học, mật mã, đồ thị và thuật toán.
