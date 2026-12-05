# Dàn, phép hợp và phép giao theo thứ tự

Một tập hợp có thể được tổ chức bằng một quan hệ thứ tự để mô tả mức độ bao hàm, ưu tiên, phụ thuộc hoặc khả năng so sánh giữa các phần tử. Trong một tập có thứ tự bộ phận, hai phần tử không nhất thiết so sánh được với nhau. Vì vậy, khi xét hai phần tử \(x,y\), ta cần tìm những phần tử nằm phía trên cả hai và những phần tử nằm phía dưới cả hai.

**Cận trên bé nhất** của \(x,y\) được gọi là phép hợp theo thứ tự (join), ký hiệu \(x\vee y\). **Cận dưới lớn nhất** được gọi là phép giao theo thứ tự (meet), ký hiệu \(x\wedge y\). Một tập có thứ tự bộ phận là **dàn** (lattice) nếu mọi cặp phần tử đều có cả join và meet.

Khái niệm dàn mở rộng ý tưởng hợp và giao của tập hợp. Với thứ tự bao hàm, join chính là hợp hai tập và meet chính là giao hai tập. Nhưng trong một dàn tổng quát, hai phép toán này được xác định bởi quan hệ thứ tự, không nhất thiết là phép hợp hoặc giao theo nghĩa tập hợp thông thường.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, dàn cung cấp cách mô hình hóa cấu trúc phân cấp, tập quyền, thông tin và trạng thái trong thuật toán. Bài học trình bày thứ tự bộ phận, cận trên/cận dưới, join/meet, các tính chất đại số và những ví dụ tiêu biểu.

## 1. Ôn lại tập có thứ tự bộ phận

Một **quan hệ thứ tự bộ phận** trên tập \(P\), ký hiệu \(\le\), phải thỏa mãn ba tính chất với mọi \(x,y,z\in P\):

1. **Phản xạ:** \(x\le x\).
2. **Phản đối xứng:** nếu \(x\le y\) và \(y\le x\), thì \(x=y\).
3. **Bắc cầu:** nếu \(x\le y\) và \(y\le z\), thì \(x\le z\).

Cặp \((P,\le)\) được gọi là một tập có thứ tự bộ phận (partially ordered set, viết tắt là poset).

Ví dụ:

- Các tập con của một tập nền, với quan hệ bao hàm \(\subseteq\).
- Các số nguyên dương, với quan hệ chia hết.
- Các số thực, với thứ tự thông thường \(\le\).
- Các trạng thái quyền truy cập, được sắp theo mức độ bao gồm quyền.

### 1.1. So sánh được và không so sánh được

Trong một poset, hai phần tử \(x,y\) **so sánh được** nếu \(x\le y\) hoặc \(y\le x\). Nếu cả hai điều kiện đều sai, chúng không so sánh được.

Ví dụ, xét các tập con của \(\{1,2,3\}\) theo quan hệ bao hàm:

\[
A=\{1\},\qquad B=\{2\}
\]

Ta không có \(A\subseteq B\) và cũng không có \(B\subseteq A\), nên \(A,B\) không so sánh được.

Điều này khác với thứ tự toàn phần, nơi mọi cặp phần tử đều so sánh được. Thứ tự bộ phận cho phép biểu diễn các đối tượng độc lập hoặc không có quan hệ lớn hơn/nhỏ hơn trực tiếp.

### 1.2. Sơ đồ Hasse

Với một poset hữu hạn, sơ đồ Hasse giúp biểu diễn thứ tự mà không cần vẽ mọi cạnh bắc cầu:

- Mỗi phần tử được biểu diễn bằng một nút.
- Nếu \(x<y\) và không có phần tử \(z\) nằm giữa \(x\) và \(y\), vẽ một cạnh từ \(x\) lên \(y\).
- Các cạnh được hiểu theo hướng từ dưới lên trên.
- Không vẽ vòng phản xạ và không vẽ cạnh đã được suy ra bởi tính bắc cầu.

Ví dụ, sơ đồ sau có một phần tử nhỏ nhất \(0\), hai phần tử \(a,b\) không so sánh được và một phần tử lớn nhất \(1\):

~~~text
       1
      / \
     a   b
      \ /
       0
~~~

Ta có \(0\le a\le1\) và \(0\le b\le1\), nhưng không có \(a\le b\) hoặc \(b\le a\).

## 2. Cận trên và cận dưới

Cho một poset \((P,\le)\) và một tập con \(S\subseteq P\).

Phần tử \(u\in P\) là **cận trên** (upper bound) của \(S\) nếu:

\[
\forall s\in S,\quad s\le u
\]

Nói cách khác, \(u\) nằm phía trên mọi phần tử của \(S\).

Phần tử \(l\in P\) là **cận dưới** (lower bound) của \(S\) nếu:

\[
\forall s\in S,\quad l\le s
\]

Một tập có thể có nhiều cận trên và nhiều cận dưới. Các cận này cũng có thể không tồn tại trong poset đang xét.

### 2.1. Ví dụ trên sơ đồ Hasse

Xét poset có các phần tử \(0,a,b,1\) như sơ đồ trên. Với tập \(S=\{a,b\}\):

- \(1\) là cận trên của \(S\), vì \(a\le1\) và \(b\le1\).
- \(0\) là cận dưới của \(S\), vì \(0\le a\) và \(0\le b\).
- \(a\) không phải cận trên của \(S\), vì không có \(b\le a\).
- \(b\) không phải cận trên của \(S\), vì không có \(a\le b\).

Trong poset này, \(1\) là cận trên duy nhất của \(\{a,b\}\), còn \(0\) là cận dưới duy nhất. Ở những poset khác, có thể có nhiều cận trên hoặc cận dưới.

### 2.2. Tập tất cả cận trên và cận dưới

Với \(S\subseteq P\), ta có thể định nghĩa:

\[
UB(S)=\{u\in P\mid \forall s\in S,\ s\le u\}
\]

\[
LB(S)=\{l\in P\mid \forall s\in S,\ l\le s\}
\]

Trong đó \(UB(S)\) là tập các cận trên và \(LB(S)\) là tập các cận dưới.

Cận trên bé nhất là một phần tử \(j\in UB(S)\) sao cho:

\[
\forall u\in UB(S),\quad j\le u
\]

Cận dưới lớn nhất là một phần tử \(m\in LB(S)\) sao cho:

\[
\forall l\in LB(S),\quad l\le m
\]

Từ “bé nhất” và “lớn nhất” ở đây được hiểu theo chính quan hệ thứ tự \(\le\), không phải theo một thứ tự số học bên ngoài.

## 3. Join: cận trên bé nhất

Với hai phần tử \(x,y\in P\), một phần tử \(j\in P\) là **join** của \(x,y\) nếu:

1. \(x\le j\) và \(y\le j\), tức \(j\) là cận trên của cả hai.
2. Với mọi cận trên \(u\) của \(x,y\), ta có \(j\le u\).

Ký hiệu:

\[
j=x\vee y
\]

Đọc là “x join y” hoặc “cận trên bé nhất của x và y”.

Join là cận trên nhỏ nhất theo quan hệ thứ tự. Nếu có nhiều cận trên, ta chọn cận nằm dưới tất cả các cận trên còn lại.

### 3.1. Join trong sơ đồ Hasse hình kim cương

Với poset:

~~~text
       1
      / \
     a   b
      \ /
       0
~~~

cả \(a\) và \(b\) đều nằm dưới \(1\). Không có phần tử nào khác là cận trên chung của chúng. Vì vậy:

\[
a\vee b=1
\]

Với cặp \(0,a\), vì \(a\) là phần tử nhỏ nhất trong các cận trên chung của hai phần tử, ta có:

\[
0\vee a=a
\]

### 3.2. Join không phải là một cận trên bất kỳ

Nếu \(u\) là cận trên của \(x,y\), điều đó chưa đủ để kết luận \(u=x\vee y\). Cần kiểm tra \(u\) là cận trên bé nhất.

Ví dụ, nếu có hai cận trên chung \(u,v\) và \(u\le v\), thì \(u\) có thể là join; \(v\) chỉ là một cận trên lớn hơn. Nếu hai cận trên không so sánh được và không có cận trên chung nhỏ hơn cả hai, join có thể không tồn tại.

Do tính phản đối xứng, nếu join tồn tại thì nó là duy nhất. Thật vậy, nếu \(j_1,j_2\) đều là cận trên bé nhất, thì \(j_1\le j_2\) và \(j_2\le j_1\), nên \(j_1=j_2\).

## 4. Meet: cận dưới lớn nhất

Với hai phần tử \(x,y\in P\), một phần tử \(m\in P\) là **meet** của \(x,y\) nếu:

1. \(m\le x\) và \(m\le y\), tức \(m\) là cận dưới của cả hai.
2. Với mọi cận dưới \(l\) của \(x,y\), ta có \(l\le m\).

Ký hiệu:

\[
m=x\wedge y
\]

Đọc là “x meet y” hoặc “cận dưới lớn nhất của x và y”.

Meet là cận dưới lớn nhất theo quan hệ thứ tự. Nếu có nhiều cận dưới, ta chọn cận nằm trên tất cả các cận dưới còn lại.

### 4.1. Meet trong sơ đồ Hasse hình kim cương

Với poset:

~~~text
       1
      / \
     a   b
      \ /
       0
~~~

phần tử \(0\) nằm dưới cả \(a\) và \(b\), nên:

\[
a\wedge b=0
\]

Với cặp \(a,1\), meet là \(a\):

\[
a\wedge1=a
\]

### 4.2. Meet cũng phải là cận dưới lớn nhất

Một phần tử \(l\) chỉ là cận dưới nếu nó nằm dưới cả hai phần tử. Để là meet, nó còn phải lớn hơn hoặc bằng mọi cận dưới chung khác.

Nếu có hai cận dưới chung không so sánh được và không có cận dưới chung nào nằm trên cả hai, meet không tồn tại. Khi đó poset chưa phải dàn.

Tương tự join, meet nếu tồn tại thì duy nhất do tính phản đối xứng của quan hệ thứ tự.

## 5. Định nghĩa dàn

Một poset \((L,\le)\) là **dàn** (lattice) nếu với mọi cặp \(x,y\in L\):

- Tồn tại join \(x\vee y\), tức cận trên bé nhất của cặp.
- Tồn tại meet \(x\wedge y\), tức cận dưới lớn nhất của cặp.

Có thể diễn đạt điều kiện tồn tại một cách tường minh: với mọi \(x,y\in L\), tồn tại \(j,m\in L\) sao cho:

\[
\begin{aligned}
&x\le j,\quad y\le j,\\
&\forall u\in L,\ (x\le u\land y\le u)\Rightarrow j\le u,\\
&m\le x,\quad m\le y,\\
&\forall l\in L,\ (l\le x\land l\le y)\Rightarrow l\le m.
\end{aligned}
\]

Ở đây \(j\) là join và \(m\) là meet của cặp; cả hai kết quả phải tồn tại và thuộc chính tập \(L\).

Dàn có thể là hữu hạn hoặc vô hạn. Quan hệ thứ tự có thể là thứ tự toàn phần hoặc bộ phận. Điều quan trọng là mọi cặp phần tử phải có đủ hai phép toán join và meet.

### 5.1. Ví dụ là dàn

Poset hình kim cương gồm \(0,a,b,1\) là một dàn:

- Với hai phần tử so sánh được, meet là phần tử nhỏ hơn và join là phần tử lớn hơn.
- Với cặp không so sánh được \(a,b\), meet là \(0\), join là \(1\).

Vì mọi cặp đều có meet và join nên đây là một dàn.

### 5.2. Ví dụ không phải dàn

Xét poset gồm ba phần tử \(0,a,b\), trong đó \(0\le a\), \(0\le b\), còn \(a,b\) không so sánh được:

~~~text
     a   b
      \ /
       0
~~~

Đối với cặp \(a,b\):

- \(0\) là cận dưới chung và là meet.
- Không có cận trên chung nào trong poset.

Vì \(a\vee b\) không tồn tại, poset này không phải dàn.

Một poset cũng có thể không phải dàn vì một cặp không có meet. Chỉ cần một cặp thiếu một trong hai phép toán là đủ để vi phạm định nghĩa.

## 6. Dàn trên tập các tập con: hợp và giao

Một ví dụ nền tảng là tập lũy thừa \(\mathcal{P}(U)\), gồm mọi tập con của tập nền \(U\), được sắp theo quan hệ bao hàm \(\subseteq\).

Với hai tập con \(A,B\subseteq U\):

\[
A\vee B=A\cup B
\]

và:

\[
A\wedge B=A\cap B
\]

Ta chứng minh điều này từ định nghĩa cận.

**Hợp là join.** Ta có \(A\subseteq A\cup B\) và \(B\subseteq A\cup B\), nên hợp là một cận trên. Nếu \(X\) là cận trên bất kỳ, tức \(A\subseteq X\) và \(B\subseteq X\), thì mọi phần tử của \(A\cup B\) đều thuộc \(X\). Do đó \(A\cup B\subseteq X\). Vậy \(A\cup B\) là cận trên bé nhất.

**Giao là meet.** Ta có \(A\cap B\subseteq A\) và \(A\cap B\subseteq B\), nên giao là một cận dưới. Nếu \(Y\) là cận dưới bất kỳ, tức \(Y\subseteq A\) và \(Y\subseteq B\), thì mọi phần tử của \(Y\) thuộc cả hai tập. Do đó \(Y\subseteq A\cap B\). Vậy \(A\cap B\) là cận dưới lớn nhất.

Ví dụ, với:

\[
A=\{1,2\},\qquad B=\{2,3\}
\]

ta có:

\[
A\vee B=A\cup B=\{1,2,3\}
\]

\[
A\wedge B=A\cap B=\{2\}
\]

Do mọi cặp tập con đều có hợp và giao, \((\mathcal{P}(U),\subseteq)\) là một dàn.

### 6.1. Vai trò của tập rỗng và tập nền

Trong dàn \((\mathcal{P}(U),\subseteq)\):

- \(\varnothing\) là phần tử nhỏ nhất vì \(\varnothing\subseteq A\) với mọi \(A\subseteq U\).
- \(U\) là phần tử lớn nhất vì \(A\subseteq U\) với mọi \(A\subseteq U\).

Vì vậy:

\[
A\vee\varnothing=A,\qquad A\wedge U=A
\]

\[
A\vee U=U,\qquad A\wedge\varnothing=\varnothing
\]

Các kết quả này phù hợp với luật đồng nhất và thống trị của đại số tập hợp.

## 7. Dàn trên các số nguyên dương theo quan hệ chia hết

Xét tập số nguyên dương \(\mathbb{Z}_{>0}\) với quan hệ:

\[
a\le_d b\iff a\mid b
\]

Ký hiệu \(a\mid b\) nghĩa là \(a\) là ước của \(b\) (hay \(b\) chia hết cho \(a\)), tức tồn tại số nguyên \(k\) sao cho \(b=ak\).

Đây là một thứ tự bộ phận:

- \(a\mid a\), nên phản xạ.
- Nếu \(a\mid b\) và \(b\mid a\), với \(a,b>0\), thì \(a=b\), nên phản đối xứng.
- Nếu \(a\mid b\) và \(b\mid c\), thì \(a\mid c\), nên bắc cầu.

Trong thứ tự chia hết:

\[
a\vee b=\operatorname{lcm}(a,b)
\]

\[
a\wedge b=\gcd(a,b)
\]

Trong đó:

- Bội chung của \(a,b\) là cận trên theo quan hệ chia hết.
- Bội chung nhỏ nhất theo quan hệ chia hết là bội chung nhỏ nhất theo nghĩa số học, tức BCNN.
- Ước chung của \(a,b\) là cận dưới.
- Ước chung lớn nhất theo quan hệ chia hết là ƯCLN.

Ví dụ, với \(a=12\) và \(b=18\):

\[
12\vee_d18=\operatorname{lcm}(12,18)=36
\]

\[
12\wedge_d18=\gcd(12,18)=6
\]

Vì mọi cặp số nguyên dương đều có ƯCLN và BCNN, tập số nguyên dương theo quan hệ chia hết là một dàn.

Lưu ý: thứ tự ở đây không phải thứ tự số học thông thường. Chẳng hạn \(12\le_d36\) vì 12 chia hết 36, nhưng \(12\le_d18\) sai dù \(12<18\) theo số học.

## 8. Dàn trên thứ tự toàn phần

Nếu \((L,\le)\) là một tập có thứ tự toàn phần, mọi cặp \(x,y\) đều so sánh được. Khi đó:

\[
x\vee y=\max(x,y)
\]

\[
x\wedge y=\min(x,y)
\]

Ví dụ, trên \(\mathbb{R}\) với thứ tự thông thường:

\[
3\vee5=5,\qquad 3\wedge5=3
\]

Trên đoạn \([0,1]\), phép join là giá trị lớn hơn và meet là giá trị nhỏ hơn. Do mọi cặp số thực đều có min và max, các tập số thực với thứ tự thông thường là dàn.

Một thứ tự toàn phần luôn tạo thành dàn vì min và max tồn tại cho mọi cặp. Chiều ngược lại không đúng: dàn có thể chứa những phần tử không so sánh được, như cặp \(a,b\) trong sơ đồ hình kim cương.

## 9. Các luật đại số của join và meet

Trong mọi dàn, join và meet thỏa mãn những đẳng thức cơ bản. Các luật này có thể được dùng để biến đổi biểu thức mà không cần quay lại tìm cận cho từng cặp.

### 9.1. Giao hoán

\[
x\vee y=y\vee x
\]

\[
x\wedge y=y\wedge x
\]

Thứ tự hai phần tử đầu vào không làm thay đổi join hoặc meet.

### 9.2. Kết hợp

\[
(x\vee y)\vee z=x\vee(y\vee z)
\]

\[
(x\wedge y)\wedge z=x\wedge(y\wedge z)
\]

Nhờ luật kết hợp, ta có thể viết \(x\vee y\vee z\) hoặc \(x\wedge y\wedge z\) mà không cần đặt ngoặc cho từng cặp.

### 9.3. Lũy đẳng

\[
x\vee x=x
\]

\[
x\wedge x=x
\]

Kết hợp một phần tử với chính nó không tạo ra phần tử mới.

### 9.4. Hấp thụ

\[
x\vee(x\wedge y)=x
\]

\[
x\wedge(x\vee y)=x
\]

Vì \(x\wedge y\le x\), join của \(x\) với một phần tử nằm dưới \(x\) vẫn là \(x\). Tương tự, \(x\vee y\ge x\), nên meet của \(x\) với một phần tử nằm trên \(x\) vẫn là \(x\).

### 9.5. Tương thích với thứ tự

Quan hệ thứ tự có thể được khôi phục từ join hoặc meet:

\[
x\le y\iff x\vee y=y
\]

\[
x\le y\iff x\wedge y=x
\]

Điều này cho thấy hai phép toán không phải là những thao tác được thêm tùy ý; chúng mã hóa chính cấu trúc thứ tự của dàn.

### 9.6. Tính đơn điệu

Nếu \(x\le y\), thì với mọi \(z\):

\[
x\vee z\le y\vee z
\]

\[
x\wedge z\le y\wedge z
\]

Join và meet bảo toàn thứ tự theo từng đối số. Tính chất này hữu ích khi biến đổi các giới hạn, trạng thái hoặc tập quyền.

## 10. Nguyên lý đối ngẫu trong dàn

Các định luật của dàn có tính đối ngẫu. Nếu một đẳng thức chỉ dùng \(\vee,\wedge\) và các biến mà đúng trong mọi dàn, thì đẳng thức thu được bằng cách đổi:

\[
\vee\longleftrightarrow\wedge
\]

cũng đúng trong mọi dàn.

Ví dụ, luật hấp thụ:

\[
x\vee(x\wedge y)=x
\]

có luật đối ngẫu:

\[
x\wedge(x\vee y)=x
\]

Tính chất này tương tự nguyên lý đối ngẫu của đại số tập hợp, trong đó hợp và giao đổi chỗ.

Đối ngẫu giúp kiểm tra và ghi nhớ các luật theo cặp. Tuy nhiên, cần đổi phép toán đồng bộ trong toàn bộ biểu thức; không chỉ thay một ký hiệu riêng lẻ.

## 11. Dàn bị chặn

Một dàn \(L\) được gọi là **dàn bị chặn** (bounded lattice) nếu có:

- Phần tử nhỏ nhất \(0_L\), thỏa \(0_L\le x\) với mọi \(x\in L\).
- Phần tử lớn nhất \(1_L\), thỏa \(x\le1_L\) với mọi \(x\in L\).

Khi đó:

\[
x\vee0_L=x,\qquad x\wedge1_L=x
\]

\[
x\vee1_L=1_L,\qquad x\wedge0_L=0_L
\]

Ký hiệu \(0_L,1_L\) là tên gọi trừu tượng cho phần tử nhỏ nhất và lớn nhất, không nhất thiết là số 0 và số 1 theo phép cộng, nhân thông thường.

Ví dụ, dàn tập lũy thừa \((\mathcal{P}(U),\subseteq)\) là dàn bị chặn với:

\[
0_L=\varnothing,\qquad 1_L=U
\]

Dàn hình kim cương cũng là dàn bị chặn với phần tử nhỏ nhất \(0\) và lớn nhất \(1\).

Không phải mọi dàn đều bị chặn. Chẳng hạn, \((\mathbb{Z},\le)\) là dàn vì min và max tồn tại cho mọi cặp số nguyên, nhưng không có phần tử nhỏ nhất và cũng không có phần tử lớn nhất.

## 12. Dàn phân phối

Một dàn \(L\) là **dàn phân phối** (distributive lattice) nếu hai luật phân phối đều đúng:

\[
x\wedge(y\vee z)
=(x\wedge y)\vee(x\wedge z)
\]

và:

\[
x\vee(y\wedge z)
=(x\vee y)\wedge(x\vee z)
\]

Dàn tập lũy thừa với join là hợp và meet là giao là dàn phân phối, vì hợp và giao của tập hợp thỏa hai luật phân phối.

Không phải mọi dàn đều phân phối. Ví dụ, dàn hình kim cương \(M_3\) với ba phần tử \(a,b,c\) nằm giữa \(0\) và \(1\), trong đó mọi cặp phần tử giữa khác nhau có meet bằng \(0\) và join bằng \(1\), không phân phối. Với ba phần tử giữa khác nhau \(a,b,c\):

\[
a\wedge(b\vee c)=a\wedge1=a
\]

nhưng:

\[
(a\wedge b)\vee(a\wedge c)=0\vee0=0
\]

Vì \(a\ne0\), hai vế khác nhau.

Do đó, khi một bài toán yêu cầu dùng luật phân phối, cần xác nhận dàn đang xét có tính phân phối; không thể suy ra tính chất đó chỉ từ định nghĩa dàn.

## 13. Dàn đầy đủ

Một dàn \(L\) được gọi là **dàn đầy đủ** (complete lattice) nếu mọi tập con \(S\subseteq L\), kể cả tập rỗng, đều có:

- Join của toàn bộ \(S\), tức cận trên bé nhất.
- Meet của toàn bộ \(S\), tức cận dưới lớn nhất.

Dàn đầy đủ mạnh hơn dàn thông thường. Dàn thông thường chỉ yêu cầu join và meet cho mọi cặp phần tử; dàn đầy đủ yêu cầu chúng tồn tại cho mọi tập con.

Ví dụ, tập lũy thừa \(\mathcal{P}(U)\) với quan hệ bao hàm là dàn đầy đủ:

\[
\bigvee_{A\in\mathcal{S}}A
=\bigcup_{A\in\mathcal{S}}A
\]

\[
\bigwedge_{A\in\mathcal{S}}A
=\bigcap_{A\in\mathcal{S}}A
\]

Với tập chỉ số rỗng, hợp của họ rỗng là \(\varnothing\), còn giao của họ rỗng được quy ước là tập nền \(U\). Chúng lần lượt là phần tử nhỏ nhất và lớn nhất của dàn.

Một ví dụ khác là tập \([0,1]\) với thứ tự thông thường. Mọi tập con của \([0,1]\) đều có supremum và infimum trong \([0,1]\). Với tập rỗng, join và meet lần lượt là phần tử nhỏ nhất 0 và phần tử lớn nhất 1. Vì vậy đây là dàn đầy đủ.

## 14. Ứng dụng của dàn trong khoa học máy tính

### 14.1. Hợp nhất tập quyền

Giả sử các quyền truy cập được biểu diễn bằng tập con của tập quyền nền \(U\). Thứ tự bao hàm mô tả quan hệ “có không nhiều quyền hơn”:

\[
A\le B\iff A\subseteq B
\]

Join là hợp:

\[
A\vee B=A\cup B
\]

Nó biểu diễn tập quyền kết hợp khi gộp hai vai trò. Meet là giao:

\[
A\wedge B=A\cap B
\]

Nó biểu diễn các quyền chung giữa hai vai trò. Cách mô hình hóa này giúp phân tích quyền được thừa kế, quyền chung và nguyên tắc cấp quyền tối thiểu.

Ví dụ, vai trò biên tập có quyền \(\{read,write\}\), vai trò kiểm duyệt có quyền \(\{read,approve\}\). Khi kết hợp quyền theo join, tập quyền là:

\[
\{read,write,approve\}
\]

Các quyền chung theo meet là:

\[
\{read\}
\]

### 14.2. Phân tích trạng thái và luồng dữ liệu

Trong phân tích tĩnh, một chương trình có thể được mô hình hóa bằng các trạng thái thông tin trừu tượng. Một trạng thái biểu diễn tập thuộc tính đã biết, miền giá trị có thể có hoặc thông tin về biến.

Quan hệ thứ tự cho biết trạng thái này chứa ít hoặc nhiều thông tin hơn trạng thái khác. Join có thể hợp nhất thông tin đến từ hai nhánh điều khiển; meet có thể biểu diễn phần thông tin chung theo cách sắp thứ tự đã chọn.

Ví dụ, khi hai nhánh chương trình cùng đi đến một điểm hợp nhất, bộ phân tích cần kết hợp kết quả của hai nhánh để tiếp tục phân tích. Nếu miền trừu tượng được tổ chức thành dàn, join cung cấp một phép hợp nhất có ý nghĩa và được xác định duy nhất.

### 14.3. Phân cấp kiểu và đặc quyền

Trong hệ thống kiểu hoặc mô hình vai trò, thứ tự có thể mô tả quan hệ bao hàm giữa các tập giá trị hoặc đặc quyền. Join tìm kiểu tổng quát nhỏ nhất có thể chứa hai kiểu; meet tìm kiểu cụ thể lớn nhất nằm trong cả hai, nếu các kết quả tồn tại trong miền kiểu đang xét.

Cách nhìn này giúp giải thích một số thao tác trong hệ thống kiểu, hợp nhất kiểu ở nhánh điều kiện và kết hợp quyền theo vai trò. Cần xác định rõ quan hệ thứ tự của mô hình cụ thể trước khi gán ý nghĩa cho join và meet.

## 15. Quy trình tìm join và meet của hai phần tử

Khi làm việc với một poset hữu hạn, có thể tìm join và meet bằng cách:

1. **Xác định quan hệ thứ tự:** ghi rõ \(x\le y\) có nghĩa gì.
2. **Liệt kê cận trên chung:** tìm các \(u\) sao cho \(x\le u\) và \(y\le u\).
3. **Chọn cận trên bé nhất:** tìm phần tử nằm dưới mọi cận trên chung. Nếu không có phần tử như vậy, join không tồn tại.
4. **Liệt kê cận dưới chung:** tìm các \(l\) sao cho \(l\le x\) và \(l\le y\).
5. **Chọn cận dưới lớn nhất:** tìm phần tử nằm trên mọi cận dưới chung. Nếu không có phần tử như vậy, meet không tồn tại.
6. **Kiểm tra tính duy nhất:** nếu kết quả tồn tại trong poset, nó duy nhất do phản đối xứng.
7. **Kiểm tra mọi cặp:** chỉ khi mọi cặp đều có cả join và meet thì poset mới là dàn.

Một bảng kiểm ngắn:

| Câu hỏi | Join | Meet |
|---|---|---|
| Điều kiện đầu tiên | \(x\le j,\ y\le j\) | \(m\le x,\ m\le y\) |
| Điều kiện cực trị | \(j\le u\) với mọi cận trên \(u\) | \(l\le m\) với mọi cận dưới \(l\) |
| Ý nghĩa | Cận trên bé nhất | Cận dưới lớn nhất |
| Ký hiệu | \(x\vee y\) | \(x\wedge y\) |

## 16. Những lỗi thường gặp

1. **Nhầm cận trên với join:** một cận trên bất kỳ chưa chắc là cận trên bé nhất.
2. **Nhầm cận dưới với meet:** một cận dưới bất kỳ chưa chắc là cận dưới lớn nhất.
3. **Dùng thứ tự số học thay cho thứ tự đang xét:** trong quan hệ chia hết, \(a\le_d b\) có nghĩa \(a\mid b\), không phải \(a\le b\) theo số học.
4. **Cho rằng mọi poset đều là dàn:** có thể có cặp không có cận trên chung hoặc không có cận dưới chung.
5. **Cho rằng mọi dàn là thứ tự toàn phần:** dàn có thể có các phần tử không so sánh được.
6. **Nhầm join/meet với hợp/giao thông thường:** chúng trùng nhau trong dàn tập con theo bao hàm, nhưng ở dàn tổng quát phải được xác định từ quan hệ thứ tự.
7. **Nhầm dàn với dàn phân phối:** tính phân phối là điều kiện bổ sung, không có trong định nghĩa dàn.
8. **Nhầm dàn bị chặn với dàn đầy đủ:** có phần tử nhỏ nhất và lớn nhất chưa bảo đảm mọi tập con đều có join và meet.
9. **Bỏ qua tập rỗng khi nói về dàn đầy đủ:** cần dùng quy ước join rỗng là phần tử nhỏ nhất và meet rỗng là phần tử lớn nhất.

## Kết luận

Trong một poset, join của hai phần tử là cận trên bé nhất và meet là cận dưới lớn nhất. Một poset là dàn khi mọi cặp phần tử đều có đủ hai kết quả này. Các phép toán join và meet là duy nhất, giao hoán, kết hợp, lũy đẳng và thỏa mãn hai luật hấp thụ.

Với thứ tự bao hàm trên tập lũy thừa, join chính là hợp và meet chính là giao. Với thứ tự chia hết trên số nguyên dương, join là BCNN và meet là ƯCLN; với thứ tự toàn phần, chúng lần lượt là max và min. Các khái niệm dàn bị chặn, dàn phân phối và dàn đầy đủ bổ sung những điều kiện mạnh hơn, tạo nền tảng cho mô hình hóa tập quyền, phân cấp kiểu và hợp nhất trạng thái trong khoa học máy tính.
