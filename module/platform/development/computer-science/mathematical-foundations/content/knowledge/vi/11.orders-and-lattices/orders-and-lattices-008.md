# Dàn đầy đủ và các ví dụ bằng tập hợp

Trong toán học rời rạc, ta thường so sánh các đối tượng bằng quan hệ thứ tự bộ phận. Ví dụ, một tập hợp có thể là tập con của tập khác, một số có thể chia hết cho số khác, hoặc một không gian con có thể nằm trong một không gian con lớn hơn. Với hai đối tượng, ta có thể tìm một cận trên nhỏ nhất và một cận dưới lớn nhất. **Dàn đầy đủ** mở rộng ý tưởng đó: không chỉ hai phần tử, mà mọi tập con đều có cận trên nhỏ nhất và cận dưới lớn nhất.

Dàn đầy đủ là một cấu trúc quan trọng trong đại số thứ tự và khoa học máy tính. Nó xuất hiện trong phân tích dữ liệu trừu tượng, ngữ nghĩa chương trình, tính điểm cố định, mô hình hóa tập trạng thái và các phép hợp nhất thông tin. Bài học này xây dựng khái niệm từ quan hệ thứ tự, giải thích supremum và infimum, rồi khảo sát các ví dụ tiêu biểu bằng tập hợp.

## 1. Ôn lại tập có thứ tự bộ phận

Một **tập có thứ tự bộ phận** (partially ordered set, viết tắt là poset) là cặp \((P,\le)\), trong đó \(P\) là tập hợp và quan hệ \(\le\) thỏa mãn ba tính chất:

1. **Phản xạ:** \(a\le a\) với mọi \(a\in P\).
2. **Phản đối xứng:** nếu \(a\le b\) và \(b\le a\), thì \(a=b\).
3. **Bắc cầu:** nếu \(a\le b\) và \(b\le c\), thì \(a\le c\).

Tên “thứ tự bộ phận” nhấn mạnh rằng không phải mọi cặp phần tử đều so sánh được. Có thể tồn tại \(a,b\in P\) sao cho cả \(a\le b\) lẫn \(b\le a\) đều sai.

**Ví dụ:** tập lũy thừa \(\mathcal P(X)\) được sắp thứ tự bởi quan hệ bao hàm \(\subseteq\). Hai tập \(\{a\}\) và \(\{b\}\) không so sánh được nếu \(a\ne b\), vì không tập nào là tập con của tập còn lại.

Một thứ tự toàn phần là trường hợp đặc biệt mà mọi cặp phần tử đều so sánh được. Dàn đầy đủ không yêu cầu thứ tự phải toàn phần.

## 2. Cận trên và cận dưới của một tập con

Cho poset \((P,\le)\) và tập con \(S\subseteq P\).

- Phần tử \(u\in P\) là **cận trên** (upper bound) của \(S\) nếu mọi \(s\in S\) đều thỏa \(s\le u\).
- Phần tử \(l\in P\) là **cận dưới** (lower bound) của \(S\) nếu mọi \(s\in S\) đều thỏa \(l\le s\).

Cận trên hoặc cận dưới không nhất thiết thuộc \(S\). Chúng chỉ cần thuộc poset \(P\) và thỏa điều kiện tương ứng.

### 2.1. Cận trên nhỏ nhất

Một phần tử \(u\in P\) là **cận trên nhỏ nhất** (least upper bound, supremum) của \(S\) nếu:

1. \(u\) là cận trên của \(S\).
2. Với mọi cận trên \(v\) của \(S\), ta có \(u\le v\).

Ký hiệu:

\[
u=\sup S.
\]

Supremum là cận trên nhỏ nhất theo thứ tự của poset. Nếu supremum thuộc chính \(S\), nó cũng là phần tử lớn nhất (maximum) của \(S\). Nhưng supremum có thể không thuộc \(S\).

### 2.2. Cận dưới lớn nhất

Một phần tử \(l\in P\) là **cận dưới lớn nhất** (greatest lower bound, infimum) của \(S\) nếu:

1. \(l\) là cận dưới của \(S\).
2. Với mọi cận dưới \(v\) của \(S\), ta có \(v\le l\).

Ký hiệu:

\[
l=\inf S.
\]

Nếu infimum thuộc \(S\), nó là phần tử nhỏ nhất (minimum) của \(S\). Nếu không, infimum vẫn có thể tồn tại bên ngoài \(S\).

### 2.3. Ví dụ trên trục số

Xét \(S=(0,1)\) trong poset \((\mathbb R,\le)\). Các cận trên gồm mọi số thực lớn hơn hoặc bằng 1; cận trên nhỏ nhất là 1. Các cận dưới gồm mọi số thực nhỏ hơn hoặc bằng 0; cận dưới lớn nhất là 0.

\[
\sup(0,1)=1,\qquad \inf(0,1)=0.
\]

Ở đây 1 và 0 không thuộc khoảng mở \((0,1)\), nên tập này không có phần tử lớn nhất hoặc nhỏ nhất, dù supremum và infimum vẫn tồn tại.

Điều này giúp phân biệt ba khái niệm: cận trên, phần tử lớn nhất và cận trên nhỏ nhất. Một tập có thể có nhiều cận trên, không có phần tử lớn nhất, nhưng vẫn có đúng một supremum.

## 3. Dàn

Một poset \((L,\le)\) được gọi là **dàn** (lattice) nếu với mọi cặp \(a,b\in L\), hai phần tử sau đều tồn tại:

- **Join** \(a\vee b\): cận trên nhỏ nhất của tập \(\{a,b\}\).
- **Meet** \(a\wedge b\): cận dưới lớn nhất của tập \(\{a,b\}\).

Nói cách khác:

\[
a\vee b=\sup\{a,b\},\qquad
a\wedge b=\inf\{a,b\}.
\]

Một dàn bảo đảm mọi cặp phần tử có thể được hợp nhất theo cách nhỏ nhất đủ bao phủ cả hai, và giao theo cách lớn nhất vẫn nằm dưới cả hai.

Các phép join và meet có những tính chất cơ bản:

- **Giao hoán:** \(a\vee b=b\vee a\), \(a\wedge b=b\wedge a\).
- **Kết hợp:** \((a\vee b)\vee c=a\vee(b\vee c)\), và tương tự với meet.
- **Lũy đẳng:** \(a\vee a=a\), \(a\wedge a=a\).
- **Hấp thụ:** \(a\vee(a\wedge b)=a\), \(a\wedge(a\vee b)=a\).

Những tính chất này cho phép thay đổi cách nhóm phép hợp nhất mà không làm đổi kết quả.

## 4. Dàn đầy đủ

Một dàn \(L\) được gọi là **dàn đầy đủ** (complete lattice) nếu với mọi tập con \(S\subseteq L\), kể cả tập rỗng, supremum và infimum đều tồn tại trong \(L\).

Viết bằng ký hiệu:

\[
\forall S\subseteq L,\quad
\sup S\in L\ \text{và}\ \inf S\in L.
\]

Với tập con bất kỳ, ta cũng dùng ký hiệu:

\[
\bigvee S=\sup S,\qquad
\bigwedge S=\inf S.
\]

\(\bigvee S\) là join của toàn bộ các phần tử trong \(S\), còn \(\bigwedge S\) là meet của chúng.

Điểm mở rộng quan trọng là: dàn thông thường chỉ yêu cầu join và meet cho mọi cặp; dàn đầy đủ yêu cầu chúng tồn tại cho cả những tập con vô hạn.

### 4.1. Tập rỗng và phần tử đáy, phần tử đỉnh

Điều kiện “mọi tập con” bao gồm cả \(S=\varnothing\). Theo logic, mọi phần tử của \(L\) đều là cận trên của tập rỗng, vì không có phần tử nào trong tập để vi phạm điều kiện cận trên. Tương tự, mọi phần tử đều là cận dưới của tập rỗng.

Do đó:

- \(\sup\varnothing\) là phần tử nhỏ nhất của \(L\), gọi là **phần tử đáy** (bottom), ký hiệu \(\bot\).
- \(\inf\varnothing\) là phần tử lớn nhất của \(L\), gọi là **phần tử đỉnh** (top), ký hiệu \(\top\).

Ta có:

\[
\bigvee\varnothing=\bot,\qquad
\bigwedge\varnothing=\top.
\]

Vì vậy, mọi dàn đầy đủ đều có phần tử đáy và phần tử đỉnh. Đây là lý do phải tính cả tập rỗng khi định nghĩa dàn đầy đủ.

## 5. Ví dụ quan trọng: dàn tập lũy thừa

Cho tập hợp \(X\). Tập lũy thừa \(\mathcal P(X)\) là tập gồm tất cả tập con của \(X\). Xét thứ tự bao hàm:

\[
(\mathcal P(X),\subseteq).
\]

Với một họ tập con \(\mathcal A\subseteq\mathcal P(X)\), ta có:

\[
\bigvee\mathcal A=\bigcup_{A\in\mathcal A}A,
\]

\[
\bigwedge\mathcal A=\bigcap_{A\in\mathcal A}A.
\]

Hợp là cận trên nhỏ nhất vì nó chứa mọi tập trong họ, và nằm trong mọi tập khác cũng chứa toàn bộ họ. Giao là cận dưới lớn nhất vì nó nằm trong mọi tập của họ, và mọi tập khác nằm dưới tất cả các phần tử của họ đều phải là tập con của giao.

Với họ rỗng, dùng các quy ước:

\[
\bigcup\varnothing=\varnothing,\qquad
\bigcap\varnothing=X.
\]

Do đó:

\[
\bot=\varnothing,\qquad \top=X.
\]

Mọi họ tập con của \(X\), kể cả họ vô hạn và họ rỗng, đều có hợp và giao thuộc \(\mathcal P(X)\). Vì vậy \((\mathcal P(X),\subseteq)\) là dàn đầy đủ.

### 5.1. Ví dụ hữu hạn

Cho \(X=\{a,b\}\). Khi đó:

\[
\mathcal P(X)=\{\varnothing,\{a\},\{b\},\{a,b\}\}.
\]

Sơ đồ thứ tự bao hàm:

~~~text
          {a,b}
          /   \
        {a}   {b}
          \   /
            {}
~~~

Trong sơ đồ Hasse, một đường đi lên biểu thị quan hệ bao hàm. Phần tử \(\varnothing\) là đáy, còn \(\{a,b\}=X\) là đỉnh.

Ví dụ:

\[
\{a\}\vee\{b\}=\{a,b\},
\qquad
\{a\}\wedge\{b\}=\varnothing.
\]

Nếu lấy họ \(\mathcal A=\{\{a\},\{a,b\}\}\), ta có:

\[
\bigvee\mathcal A=\{a,b\},\qquad
\bigwedge\mathcal A=\{a\}.
\]

## 6. Dàn đầy đủ trên đoạn số thực

Xét \(L=[0,1]\) với thứ tự thông thường \(\le\). Với mọi tập con \(S\subseteq[0,1]\):

- Nếu \(S\ne\varnothing\), supremum và infimum tồn tại theo tính đầy đủ của \(\mathbb R\), đồng thời vẫn thuộc \([0,1]\).
- Nếu \(S=\varnothing\), supremum là 0 và infimum là 1 theo quy ước của dàn.

Vì vậy \([0,1]\) là dàn đầy đủ, với:

\[
\bot=0,\qquad\top=1.
\]

Ví dụ, với \(S=[0,1/2)\cup\{1\}\):

\[
\sup S=1,\qquad\inf S=0.
\]

Tập \(\mathbb R\) với thứ tự thông thường không phải dàn đầy đủ theo định nghĩa này: nó không có phần tử nhỏ nhất hoặc lớn nhất, nên supremum của tập rỗng và infimum của tập rỗng không tồn tại trong \(\mathbb R\). Ngoài ra, các tập con không bị chặn cũng không có đủ cận trong \(\mathbb R\).

Điều này cho thấy tính đầy đủ phụ thuộc vào cả tập nền và quan hệ thứ tự, không chỉ phụ thuộc vào công thức so sánh.

## 7. Ví dụ: các ước dương của một số nguyên

Cho \(n\) là số nguyên dương và \(D_n\) là tập các ước dương của \(n\). Xét quan hệ chia hết:

\[
a\preceq b\iff a\mid b.
\]

Đây là một thứ tự bộ phận trên \(D_n\). Với hai ước \(a,b\) của \(n\):

- Meet là ước chung lớn nhất: \(a\wedge b=\gcd(a,b)\).
- Join là bội chung nhỏ nhất: \(a\vee b=\operatorname{lcm}(a,b)\).

Vì cả gcd và lcm của hai ước của \(n\) vẫn là ước của \(n\), mọi cặp đều có meet và join. Tập \(D_n\) hữu hạn, nên mọi tập con hữu hạn đều có meet và join bằng cách kết hợp các phép hai ngôi. Phần tử đáy là 1, phần tử đỉnh là \(n\). Do đó \(D_n\) là dàn đầy đủ.

Với một họ không rỗng \(S\subseteq D_n\), ta có:

\[
\bigwedge S=\gcd\{s\mid s\in S\},\qquad
\bigvee S=\operatorname{lcm}\{s\mid s\in S\}.
\]

Với họ rỗng, \(\bigvee\varnothing=1\) và \(\bigwedge\varnothing=n\), phù hợp với quy ước đáy và đỉnh.

**Ví dụ:** \(n=12\), khi đó \(D_{12}=\{1,2,3,4,6,12\}\). Với \(S=\{2,3,4\}\):

\[
\bigwedge S=\gcd(2,3,4)=1,\qquad
\bigvee S=\operatorname{lcm}(2,3,4)=12.
\]

## 8. Dàn đầy đủ của các không gian con

Cho \(V\) là một không gian vector trên một trường. Xét tập tất cả không gian con của \(V\), sắp thứ tự theo quan hệ bao hàm.

Với một họ không gian con \(\mathcal U\):

- Meet là giao của chúng:
  \[
  \bigwedge\mathcal U=\bigcap_{U\in\mathcal U}U.
  \]
- Join là không gian con nhỏ nhất chứa tất cả các không gian con trong họ:
  \[
  \bigvee\mathcal U=\operatorname{span}\left(\bigcup_{U\in\mathcal U}U\right).
  \]

Giao của các không gian con vẫn là không gian con. Hợp của các không gian con nói chung không phải không gian con, vì có thể không đóng với phép cộng; do đó cần lấy không gian sinh của hợp để có join.

Với họ rỗng:

- Giao rỗng được quy ước là toàn bộ \(V\), là phần tử đỉnh.
- Không gian sinh của hợp rỗng là không gian không \(\{0\}\), là phần tử đáy.

Vì mọi họ không gian con đều có giao và không gian sinh của hợp, tập các không gian con của \(V\) tạo thành một dàn đầy đủ.

## 9. Dàn tích

Cho hai dàn đầy đủ \(L_1,L_2\). Trên tích \(L_1\times L_2\), định nghĩa thứ tự theo từng tọa độ:

\[
(a_1,a_2)\le(b_1,b_2)
\iff a_1\le b_1\land a_2\le b_2.
\]

Với họ các cặp \(\mathcal S\subseteq L_1\times L_2\), join và meet được tính theo từng tọa độ:

\[
\bigvee\mathcal S=
\left(
\bigvee_{(a,b)\in\mathcal S}a,\
\bigvee_{(a,b)\in\mathcal S}b
\right),
\]

\[
\bigwedge\mathcal S=
\left(
\bigwedge_{(a,b)\in\mathcal S}a,\
\bigwedge_{(a,b)\in\mathcal S}b
\right).
\]

Vì mỗi thành phần đều có supremum và infimum, tích cũng có đủ hai phép toán cho mọi tập con. Phần tử đáy là \((\bot_1,\bot_2)\), còn phần tử đỉnh là \((\top_1,\top_2)\).

Kết quả mở rộng tương tự cho tích hữu hạn hoặc tích bất kỳ của các dàn đầy đủ, với thứ tự và phép join/meet được xác định theo từng tọa độ.

## 10. Dàn đầy đủ và dàn hữu hạn

Mọi dàn đầy đủ đều là dàn, nhưng chiều ngược lại không đúng với dàn vô hạn nói chung. Dàn đầy đủ yêu cầu join và meet cho cả tập con vô hạn.

Một kết quả hữu ích là **mọi dàn hữu hạn đều là dàn đầy đủ**. Thật vậy, mọi tập con của một tập hữu hạn đều hữu hạn. Nếu tập con không rỗng, có thể lần lượt lấy join của các phần tử để thu được join của cả tập; tương tự với meet. Dàn hữu hạn cũng có phần tử đáy và đỉnh, lần lượt là meet và join của toàn bộ các phần tử. Tập rỗng được xử lý bằng hai phần tử này.

Ngược lại, một dàn vô hạn có thể thiếu supremum hoặc infimum cho một tập con vô hạn. Ví dụ, xét các số hữu tỉ trong đoạn \([0,2]\) theo thứ tự thông thường. Tập:

\[
S=\{q\in\mathbb Q\mid 0\le q\le2,\ q^2<2\}
\]

có cận trên nhỏ nhất trong \(\mathbb R\) là \(\sqrt2\), nhưng \(\sqrt2\notin\mathbb Q\). Trong poset \(\mathbb Q\cap[0,2]\), tập \(S\) không có supremum: mọi cận trên hữu tỉ đều lớn hơn \(\sqrt2\), và do tính trù mật của \(\mathbb Q\), giữa \(\sqrt2\) và bất kỳ cận trên hữu tỉ nào luôn có một cận trên hữu tỉ nhỏ hơn. Vì vậy không có cận trên hữu tỉ nhỏ nhất, nên poset này không phải dàn đầy đủ.

## 11. Tính chất và cách tính join, meet của các họ

Với các họ tập con \(\mathcal A,\mathcal B\) trong một dàn đầy đủ:

- Nếu \(\mathcal A\subseteq\mathcal B\), thì \(\bigvee\mathcal A\le\bigvee\mathcal B\).
- Nếu \(\mathcal A\subseteq\mathcal B\), thì \(\bigwedge\mathcal B\le\bigwedge\mathcal A\).
- Join của hợp hai họ bằng join của các join:
  \[
  \bigvee(\mathcal A\cup\mathcal B)
  =(\bigvee\mathcal A)\vee(\bigvee\mathcal B).
  \]
- Meet của hợp hai họ bằng meet của các meet:
  \[
  \bigwedge(\mathcal A\cup\mathcal B)
  =(\bigwedge\mathcal A)\wedge(\bigwedge\mathcal B).
  \]

Trong dàn tập lũy thừa, các quy tắc này tương ứng với tính chất hợp và giao của tập hợp. Chẳng hạn, nếu \(\mathcal A\) là một họ các tập con thì join của họ là hợp của mọi thành viên; thêm một tập mới vào họ chỉ có thể làm hợp lớn hơn hoặc bằng theo quan hệ bao hàm.

Không nên suy ra rằng mọi dàn đầy đủ đều phân phối. Tính đầy đủ bảo đảm mọi join và meet tồn tại; tính phân phối là một điều kiện đại số bổ sung và có thể đúng hoặc sai tùy dàn.

## 12. Ứng dụng trong khoa học máy tính

### 12.1. Phân tích dữ liệu trừu tượng

Trong phân tích tĩnh, ta thường không chạy chương trình với mọi giá trị cụ thể. Thay vào đó, ta dùng một miền trừu tượng để mô tả thông tin như:

- Giá trị có thể âm, bằng 0 hay dương.
- Một biến có thể nhận những hằng số nào.
- Một biểu thức có chắc chắn khác 0 hay không.
- Một tập trạng thái có thể đạt được.

Các thông tin trừu tượng thường được sắp theo mức độ thông tin. Một phần tử lớn hơn có thể biểu diễn một tập trạng thái cụ thể rộng hơn hoặc một mô tả kém chính xác hơn, tùy quy ước thứ tự. Join được dùng để hợp nhất thông tin từ nhiều nhánh điều khiển; meet có thể dùng để kết hợp các ràng buộc.

Ví dụ, khi hai nhánh chương trình đi đến cùng một điểm:

- Nhánh thứ nhất cho biết biến \(x\) thuộc miền \(\{1,2\}\).
- Nhánh thứ hai cho biết \(x\) thuộc miền \(\{2,3\}\).

Nếu miền trừu tượng được sắp theo quan hệ bao hàm của tập giá trị có thể, join là hợp:

\[
\{1,2\}\vee\{2,3\}=\{1,2,3\}.
\]

Phép hợp giữ lại mọi khả năng có thể xuất hiện ở một trong hai nhánh.

### 12.2. Tính điểm cố định

Một hàm \(F:L\rightarrow L\) có điểm cố định \(x\) nếu:

\[
F(x)=x.
\]

Định lý điểm cố định Knaster–Tarski phát biểu rằng mọi hàm đơn điệu trên một dàn đầy đủ đều có điểm cố định nhỏ nhất và lớn nhất. Ở đây, đơn điệu nghĩa là:

\[
x\le y\Rightarrow F(x)\le F(y).
\]

Kết quả này là nền tảng toán học cho nhiều phân tích luồng dữ liệu, ngữ nghĩa đệ quy và tính toán tập trạng thái ổn định.

Trong thực hành, ta có thể bắt đầu từ phần tử đáy rồi lặp áp dụng \(F\) để tìm một điểm cố định nhỏ nhất khi có thêm điều kiện thích hợp, chẳng hạn tính liên tục Scott hoặc tính chất bảo đảm quá trình lặp đạt giới hạn theo miền đang xét. Không nên suy ra rằng mọi phép lặp đơn điệu trên mọi dàn đầy đủ đều phải ổn định sau hữu hạn bước.

### 12.3. Hợp nhất thông tin

Một hệ thống có thể nhận thông tin từ nhiều nguồn. Nếu thứ tự biểu diễn mức thông tin và join được định nghĩa phù hợp, join cho phép hợp nhất các kết quả mà không làm mất thông tin cần giữ. Dàn đầy đủ cung cấp một khuôn khổ để nói về việc hợp nhất cả một họ thông tin, kể cả họ vô hạn.

Ví dụ, trong phân tích quyền truy cập, một trạng thái có thể mô tả tập quyền đã biết. Nếu hai nhánh cung cấp hai tập quyền, hợp của chúng biểu diễn tất cả quyền có thể xuất hiện ở ít nhất một nhánh. Với một bài toán cần quyền chung ở mọi nhánh, giao của các tập có thể là phép meet thích hợp. Việc chọn join hay meet phụ thuộc vào ý nghĩa của thứ tự và mục tiêu phân tích.

## 13. Quy trình kiểm tra một poset có phải dàn đầy đủ

Khi được cho một tập có thứ tự \((P,\le)\), có thể kiểm tra theo trình tự:

1. **Xác minh thứ tự bộ phận:** kiểm tra phản xạ, phản đối xứng và bắc cầu.
2. **Xác minh dàn:** với mọi cặp \(a,b\), tìm cận trên nhỏ nhất và cận dưới lớn nhất.
3. **Xét tập con tùy ý:** kiểm tra có supremum và infimum cho mọi \(S\subseteq P\), không chỉ tập con hữu hạn.
4. **Kiểm tra tập rỗng:** xác định phần tử đáy và đỉnh.
5. **Dùng cấu trúc đặc biệt nếu có:** với tập lũy thừa, thử hợp và giao; với tập số, dùng tính đầy đủ của miền; với không gian con, dùng giao và không gian sinh.

Với poset hữu hạn, chỉ cần kiểm tra các tập con hữu hạn và xác nhận có đáy, đỉnh; mọi dàn hữu hạn đều đầy đủ. Với poset vô hạn, cần lập luận riêng cho các họ vô hạn.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra join và meet của từng cặp rồi kết luận dàn đầy đủ | Chưa xét các tập con vô hạn | Kiểm tra supremum và infimum của mọi tập con |
| Quên tập rỗng | Dàn đầy đủ phải có cả đáy và đỉnh | Dùng \(\bigvee\varnothing=\bot\), \(\bigwedge\varnothing=\top\) |
| Nhầm supremum với phần tử lớn nhất | Supremum có thể không thuộc tập đang xét | Kiểm tra riêng điều kiện thuộc tập |
| Cho rằng hợp của không gian con luôn là không gian con | Hợp có thể không đóng dưới phép cộng | Lấy không gian sinh của hợp để tạo join |
| Cho rằng mọi dàn đầy đủ đều phân phối | Tính đầy đủ không kéo theo tính phân phối | Kiểm tra tính phân phối như điều kiện riêng |
| Cho rằng mọi poset vô hạn đều không đầy đủ | Một poset vô hạn như \([0,1]\) vẫn là dàn đầy đủ | Xét cấu trúc và miền cụ thể |
| Nghĩ lặp hàm đơn điệu luôn dừng sau hữu hạn bước | Dàn có thể chứa chuỗi tăng vô hạn | Phân biệt định lý điểm cố định với điều kiện hội tụ của thuật toán lặp |

## 15. Bài tập tự kiểm tra

**Câu 1.** Phát biểu định nghĩa dàn đầy đủ bằng supremum và infimum của mọi tập con.

**Câu 2.** Trong \((\mathcal P(X),\subseteq)\), join và meet của một họ tập con là gì? Hai phép toán ứng xử thế nào với họ rỗng?

**Câu 3.** Vì sao \([0,1]\) với thứ tự thông thường là dàn đầy đủ, còn \(\mathbb R\) với thứ tự thông thường không phải dàn đầy đủ theo định nghĩa có tính cả tập rỗng?

**Câu 4.** Cho \(D_{18}\) là tập các ước dương của 18, sắp theo quan hệ chia hết. Tìm join và meet của \(\{2,3,6\}\), đồng thời xác định đáy và đỉnh.

**Câu 5.** Với các không gian con \(U,W\) của \(V\), meet và join là gì? Vì sao hợp \(U\cup W\) nói chung không phải join?

**Câu 6.** Phát biểu ngắn gọn định lý Knaster–Tarski và định nghĩa hàm đơn điệu trên một dàn.

### Gợi ý đáp án

1. Poset \(L\) là dàn đầy đủ nếu mọi \(S\subseteq L\), kể cả \(S=\varnothing\), đều có \(\sup S\) và \(\inf S\) thuộc \(L\).
2. Join là hợp, meet là giao. Hợp rỗng bằng \(\varnothing\), giao rỗng bằng \(X\).
3. Mọi tập con của \([0,1]\) có supremum và infimum trong đoạn, với đáy 0 và đỉnh 1. \(\mathbb R\) không có phần tử nhỏ nhất/lớn nhất nên không có supremum/infimum của tập rỗng trong \(\mathbb R\).
4. \(\gcd(2,3,6)=1\), \(\operatorname{lcm}(2,3,6)=6\). Đáy là 1, đỉnh là 18.
5. Meet là \(U\cap W\), join là \(\operatorname{span}(U\cup W)\). Hợp có thể không đóng dưới phép cộng và nhân vô hướng nên chưa chắc là không gian con.
6. Mọi hàm đơn điệu từ một dàn đầy đủ vào chính nó có điểm cố định nhỏ nhất và lớn nhất. Đơn điệu nghĩa là \(x\le y\Rightarrow F(x)\le F(y)\).

## Kết luận

Dàn đầy đủ là poset trong đó mọi tập con đều có cận trên nhỏ nhất và cận dưới lớn nhất. Hai phép toán tổng quát là join \(\bigvee\) và meet \(\bigwedge\); với tập rỗng, chúng lần lượt cho phần tử đáy và phần tử đỉnh. Dàn tập lũy thừa dùng hợp và giao, dàn các ước dùng lcm và gcd, còn dàn không gian con dùng không gian sinh của hợp và giao. Cấu trúc này cung cấp ngôn ngữ toán học để hợp nhất thông tin, phân tích trạng thái và nghiên cứu điểm cố định trong khoa học máy tính.
