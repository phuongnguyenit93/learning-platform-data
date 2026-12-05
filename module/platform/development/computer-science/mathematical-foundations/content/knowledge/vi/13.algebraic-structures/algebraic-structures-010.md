# Cấu trúc tích và cách kết hợp các mô hình đại số

Trong nhiều bài toán, một đối tượng có nhiều thành phần và mỗi thành phần tuân theo một quy tắc đại số riêng. Ví dụ, một trạng thái chương trình có thể gồm bộ đếm, tập quyền và trạng thái kết nối; một điểm trong không gian có nhiều tọa độ; một bản ghi dữ liệu kết hợp nhiều trường. **Cấu trúc tích** cung cấp cách ghép các cấu trúc thành một cấu trúc mới trên các bộ giá trị.

Ý tưởng cốt lõi là lấy tích Descartes của các tập nền và định nghĩa phép toán theo từng tọa độ. Nhờ vậy, các tính chất như kết hợp, phần tử đơn vị, phần tử nghịch đảo và các luật của dàn có thể được kế thừa từ từng thành phần. Bài học trình bày cách xây dựng tích của các cấu trúc đại số, những tính chất được bảo toàn, các giới hạn cần chú ý và ứng dụng khi kết hợp các mô hình trong khoa học máy tính.

## 1. Từ tích Descartes đến cấu trúc đại số

Cho hai tập hợp \(A\) và \(B\). Tích Descartes của chúng là:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}
\]

Mỗi phần tử của tích là một cặp có thứ tự. Với nhiều tập:

\[
A_1\times A_2\times\cdots\times A_n
\]

mỗi phần tử là một bộ \((a_1,a_2,\ldots,a_n)\), trong đó \(a_i\in A_i\).

Nếu mỗi tập \(A_i\) đi kèm các phép toán, ta có thể định nghĩa phép toán trên tích bằng cách áp dụng phép toán tương ứng cho từng thành phần. Cách xây dựng này được gọi là **tích trực tiếp** (direct product) của các cấu trúc.

Ví dụ, trên \(\mathbb{Z}\times\mathbb{Z}\), định nghĩa phép cộng:

\[
(a,b)+(c,d)=(a+c,b+d)
\]

Ta cộng tọa độ thứ nhất với tọa độ thứ nhất, và tọa độ thứ hai với tọa độ thứ hai. Phần tử \((3,5)\) cộng với \((2,7)\) cho:

\[
(3,5)+(2,7)=(5,12)
\]

Đây là cách cộng vector quen thuộc, nhưng cũng là ví dụ cơ bản về tích của hai cấu trúc đại số.

## 2. Định nghĩa phép toán theo từng tọa độ

Giả sử có hai cấu trúc cùng loại với các tập nền \(A\), \(B\) và phép toán hai ngôi lần lượt là \(\star_A\), \(\star_B\). Ta định nghĩa phép toán trên \(A\times B\):

\[
(a_1,b_1)\star(a_2,b_2)
=(a_1\star_A a_2,\ b_1\star_B b_2)
\]

Đối với \(n\) cấu trúc:

\[
(a_1,\ldots,a_n)\star(b_1,\ldots,b_n)
=(a_1\star_1 b_1,\ldots,a_n\star_n b_n)
\]

Điều kiện quan trọng là các phép toán phải có kiểu phù hợp: kết quả ở tọa độ \(i\) phải thuộc tập \(A_i\). Khi từng phép toán đóng trên tập tương ứng, phép toán tích cũng đóng trên tích Descartes.

Nếu cấu trúc có phần tử đơn vị \(e_i\), phần tử đơn vị của tích là bộ:

\[
e=(e_1,e_2,\ldots,e_n)
\]

Nếu có phép nghịch đảo, ta lấy nghịch đảo theo từng tọa độ:

\[
(a_1,\ldots,a_n)^{-1}
=(a_1^{-1},\ldots,a_n^{-1})
\]

Với phép toán một ngôi hoặc hằng số được đưa vào chữ ký đại số, ta cũng định nghĩa chúng theo từng thành phần.

## 3. Tích của các nửa nhóm và vị nhóm

### Tích của nửa nhóm

Một **nửa nhóm** (semigroup) là tập hợp khác rỗng cùng phép toán hai ngôi đóng và có tính kết hợp:

\[
(a\star b)\star c=a\star(b\star c)
\]

Nếu \(A\) và \(B\) là hai nửa nhóm, phép toán tích trên \(A\times B\) cũng có tính kết hợp. Thật vậy:

\[
((a,b)\star(c,d))\star(e,f)
\]

\[
=(a\star_A c,\ b\star_B d)\star(e,f)
\]

\[
=( (a\star_A c)\star_A e,\ (b\star_B d)\star_B f)
\]

Do từng phép toán thành phần có tính kết hợp, biểu thức này bằng:

\[
(a\star_A(c\star_A e),\ b\star_B(d\star_B f))
\]

và chính là:

\[
(a,b)\star((c,d)\star(e,f))
\]

Vậy tích của hai nửa nhóm là một nửa nhóm.

### Tích của vị nhóm

Một **vị nhóm** (monoid) là nửa nhóm có phần tử đơn vị \(e\), thỏa:

\[
e\star a=a\star e=a
\]

Nếu \(A,B\) là hai vị nhóm với phần tử đơn vị \(e_A,e_B\), thì \(A\times B\) là vị nhóm có phần tử đơn vị:

\[
(e_A,e_B)
\]

Ví dụ, xét:

- \((\mathbb{N}_0,+,0)\): số tự nhiên không âm với phép cộng và đơn vị 0.
- \((\mathbb{N}_0,\times,1)\): số tự nhiên không âm với phép nhân và đơn vị 1.

Trên \(\mathbb{N}_0\times\mathbb{N}_0\), định nghĩa phép toán:

\[
(a,b)\diamond(c,d)=(a+c,b\cdot d)
\]

Phép toán thứ nhất dùng cộng, phép toán thứ hai dùng nhân. Đây là tích của hai vị nhóm, có phần tử đơn vị \((0,1)\).

Ta kiểm tra:

\[
(a,b)\diamond(0,1)=(a+0,b\cdot1)=(a,b)
\]

và chiều còn lại cũng cho kết quả như vậy.

## 4. Tích của các nhóm

Một **nhóm** (group) là vị nhóm mà mọi phần tử đều có phần tử nghịch đảo. Nếu \(G\) và \(H\) là hai nhóm, tích trực tiếp:

\[
G\times H
\]

với phép toán theo từng tọa độ cũng là một nhóm.

Nếu ký hiệu phép toán bằng \(\cdot\), ta có:

- Phép toán đóng vì \(g_1g_2\in G\) và \(h_1h_2\in H\).
- Phép toán kết hợp vì nó kết hợp ở từng tọa độ.
- Phần tử đơn vị là \((e_G,e_H)\).
- Nghịch đảo của \((g,h)\) là \((g^{-1},h^{-1})\).

Nếu cả \(G\) và \(H\) giao hoán thì tích cũng giao hoán. Nếu ít nhất một thành phần không giao hoán, tích nói chung không giao hoán.

### Ví dụ: tích hai nhóm cộng modulo

Ký hiệu \(\mathbb{Z}_n\) là tập các lớp dư modulo \(n\) với phép cộng modulo \(n\). Xét:

\[
\mathbb{Z}_2\times\mathbb{Z}_3
\]

Phần tử là các cặp:

\[
(0,0),(0,1),(0,2),(1,0),(1,1),(1,2)
\]

Phép cộng được thực hiện riêng theo từng modulo:

\[
(a,b)+(c,d)=((a+c)\bmod2,\ (b+d)\bmod3)
\]

Ví dụ:

\[
(1,2)+(1,2)=(0,1)
\]

vì \(1+1\equiv0\pmod2\) và \(2+2\equiv1\pmod3\).

Phần tử đơn vị là \((0,0)\). Nghịch đảo cộng của \((1,2)\) là \((1,1)\), vì:

\[
(1,2)+(1,1)=(0,0)
\]

Nhóm này có 6 phần tử. Phần tử \((1,1)\) sinh ra toàn bộ nhóm khi cộng lặp:

\[
(0,0),(1,1),(0,2),(1,0),(0,1),(1,2)
\]

Do đó nhóm tích này là nhóm cyclic, đẳng cấu với \(\mathbb{Z}_6\).

### Tích không phải lúc nào cũng là nhóm cyclic

Xét \(\mathbb{Z}_2\times\mathbb{Z}_2\). Mọi phần tử khác đơn vị đều có bậc 2:

\[
(1,0)+(1,0)=(0,0)
\]

\[
(0,1)+(0,1)=(0,0)
\]

\[
(1,1)+(1,1)=(0,0)
\]

Không có phần tử bậc 4, nên không thể có một phần tử sinh ra cả bốn phần tử bằng cách cộng lặp. Vì vậy \(\mathbb{Z}_2\times\mathbb{Z}_2\) không cyclic và không đẳng cấu với \(\mathbb{Z}_4\).

## 5. Tích của vành và các phép toán số học

Một **vành** có hai phép toán cộng và nhân, thỏa các luật thích hợp: phép cộng tạo thành nhóm abel, phép nhân có tính kết hợp, và phép nhân phân phối đối với phép cộng.

Với hai vành \(R,S\), định nghĩa trên \(R\times S\):

\[
(r_1,s_1)+(r_2,s_2)
=(r_1+r_2,\ s_1+s_2)
\]

\[
(r_1,s_1)\cdot(r_2,s_2)
=(r_1r_2,\ s_1s_2)
\]

Các luật vành được thỏa mãn theo từng tọa độ. Nếu mỗi vành có đơn vị nhân, đơn vị nhân của tích là \((1_R,1_S)\); phần tử không là \((0_R,0_S)\).

### Tích của hai vành số nguyên

Trên \(\mathbb{Z}\times\mathbb{Z}\), cộng và nhân theo từng tọa độ:

\[
(a,b)+(c,d)=(a+c,b+d)
\]

\[
(a,b)(c,d)=(ac,bd)
\]

Ví dụ:

\[
(2,3)(4,5)=(8,15)
\]

Phần tử không là \((0,0)\), đơn vị nhân là \((1,1)\).

### Tích của hai trường không nhất thiết là trường

Đây là điểm quan trọng khi kết hợp các cấu trúc. Nếu \(R,S\) là hai trường, vành \(R\times S\) có các phần tử khác 0 nhưng không khả nghịch.

Chẳng hạn:

\[
(1,0)\ne(0,0),\qquad(0,1)\ne(0,0)
\]

nhưng:

\[
(1,0)(0,1)=(0,0)
\]

Hai phần tử khác 0 có tích bằng 0, nên \(R\times S\) có ước của 0 và không phải miền nguyên, do đó cũng không phải trường.

Vì thế, không phải mọi tính chất đặc biệt của từng thành phần đều được bảo toàn trong tích. Cần kiểm tra đúng định nghĩa của cấu trúc đích thay vì chỉ suy luận rằng “các thành phần đều có tính chất đó”.

## 6. Tích của poset và dàn

Nếu \((P,\preceq_P)\) và \((Q,\preceq_Q)\) là hai tập được sắp thứ tự bộ phận, ta định nghĩa thứ tự tích trên \(P\times Q\):

\[
(p_1,q_1)\preceq(p_2,q_2)
\]

khi và chỉ khi:

\[
p_1\preceq_Pp_2\land q_1\preceq_Qq_2
\]

Đây là thứ tự theo từng tọa độ. Nó phản xạ, phản đối xứng và bắc cầu vì các quan hệ thành phần đều có ba tính chất đó.

### Tích của dàn

Một **dàn** (lattice) là poset trong đó mọi cặp phần tử \(x,y\) có:

- Cận dưới lớn nhất (meet), ký hiệu \(x\wedge y\).
- Cận trên nhỏ nhất (join), ký hiệu \(x\vee y\).

Nếu \(P,Q\) là các dàn, tích \(P\times Q\) cũng là dàn với:

\[
(p_1,q_1)\wedge(p_2,q_2)
=(p_1\wedge_Pp_2,\ q_1\wedge_Qq_2)
\]

\[
(p_1,q_1)\vee(p_2,q_2)
=(p_1\vee_Pp_2,\ q_1\vee_Qq_2)
\]

Các luật giao hoán, kết hợp, lũy đẳng và hấp thụ được giữ theo từng tọa độ.

Ví dụ, tập lũy thừa \(\mathcal{P}(U)\) với quan hệ bao hàm là một dàn:

- Meet là giao tập hợp.
- Join là hợp tập hợp.

Tích \(\mathcal{P}(U)\times\mathcal{P}(V)\) có meet và join theo từng thành phần:

\[
(X_1,Y_1)\wedge(X_2,Y_2)
=(X_1\cap X_2,\ Y_1\cap Y_2)
\]

\[
(X_1,Y_1)\vee(X_2,Y_2)
=(X_1\cup X_2,\ Y_1\cup Y_2)
\]

## 7. Phép chiếu và cách tách cấu trúc tích

Từ tích \(A\times B\), ta có hai hàm chiếu:

\[
\pi_A:A\times B\to A,\qquad \pi_A(a,b)=a
\]

\[
\pi_B:A\times B\to B,\qquad \pi_B(a,b)=b
\]

Phép chiếu lấy ra một thành phần của bộ. Khi các thành phần là cấu trúc đại số và phép toán tích được định nghĩa theo từng tọa độ, các phép chiếu bảo toàn phép toán tương ứng. Vì vậy chúng là các **đồng cấu** (homomorphism) trong những cấu trúc phù hợp.

Ví dụ với nhóm cộng:

\[
\pi_A((a,b)+(c,d))
=\pi_A(a+c,b+d)=a+c
\]

và:

\[
\pi_A(a,b)+\pi_A(c,d)=a+c
\]

Hai kết quả bằng nhau, nên phép chiếu bảo toàn phép cộng. Tương tự cho \(\pi_B\).

### Kết hợp hai mô hình qua một đầu vào chung

Giả sử \(X\) là một cấu trúc đại số và có hai đồng cấu:

\[
f:X\to A,\qquad g:X\to B
\]

Ta có thể tạo hàm:

\[
h:X\to A\times B,\qquad h(x)=(f(x),g(x))
\]

Hàm \(h\) cũng là đồng cấu vì phép toán được thực hiện theo từng tọa độ:

\[
h(x\star y)=(f(x\star y),g(x\star y))
\]

\[
=(f(x)\star_Af(y),g(x)\star_Bg(y))
=h(x)\star h(y)
\]

Cách kết hợp này cho phép một mô hình duy nhất cung cấp đồng thời hai góc nhìn hoặc hai kết quả có cấu trúc.

## 8. Phân biệt tích, hợp và thứ tự từ điển

Các thao tác sau không nên nhầm lẫn:

- **Tích Descartes:** tạo các bộ bằng cách chọn một phần tử từ mỗi tập.
- **Hợp tập hợp:** gom phần tử thuộc ít nhất một tập, không tạo bộ.
- **Tích đại số:** dùng tích Descartes làm tập nền và định nghĩa phép toán theo từng tọa độ.
- **Thứ tự từ điển:** so sánh các bộ theo thành phần khác nhau đầu tiên; đây không phải thứ tự tích theo từng tọa độ.

Ví dụ trên \(\mathbb{N}_0^2\), thứ tự tích cho:

\[
(1,3)\npreceq(2,2)
\]

vì thành phần thứ hai \(3\le2\) sai. Theo thứ tự từ điển, ta vẫn có:

\[
(1,3)<_{\mathrm{lex}}(2,2)
\]

vì thành phần đầu tiên \(1<2\). Hai quan hệ so sánh có mục đích khác nhau và có thể cho kết luận khác nhau.

## 9. Ứng dụng trong khoa học máy tính

### Trạng thái chương trình gồm nhiều thành phần

Một trạng thái hệ thống có thể được mô hình hóa bằng tích:

\[
State=Counter\times PermissionSet\times ConnectionState
\]

Một trạng thái cụ thể là:

\[
(counter,\ permissions,\ connection)
\]

Tách trạng thái thành các thành phần giúp đặc tả từng khía cạnh độc lập. Nếu các phép cập nhật không tương tác, ta có thể định nghĩa phép chuyển theo từng thành phần. Nếu có phụ thuộc giữa các thành phần, trạng thái vẫn là bộ tích nhưng quy tắc chuyển phải mô tả rõ sự phối hợp; không được mặc định mọi cập nhật đều độc lập.

### Vector và dữ liệu nhiều trường

Vector \(n\) chiều là phần tử của tích:

\[
\mathbb{R}^n=
\underbrace{\mathbb{R}\times\cdots\times\mathbb{R}}_{n\text{ lần}}
\]

Phép cộng vector và phép nhân vô hướng được thực hiện theo tọa độ. Trong chương trình, tuple hoặc record cũng biểu diễn một phần tử của tích các kiểu dữ liệu:

~~~text
UserState = (isActive, role, retryCount)
~~~

Nếu ba trường thuộc các tập Boolean, Role và Natural, tập trạng thái có thể được mô hình hóa bằng:

\[
Boolean\times Role\times\mathbb{N}_0
\]

Mô hình toán học này làm rõ miền giá trị hợp lệ của từng trường và toàn bộ trạng thái.

### Tích của máy trạng thái

Hai máy trạng thái có thể được kết hợp thành một máy có trạng thái là cặp \((s_1,s_2)\). Mỗi bước chuyển của hệ thống kết hợp có thể:

- Chỉ cập nhật thành phần thứ nhất.
- Chỉ cập nhật thành phần thứ hai.
- Đồng bộ cập nhật cả hai thành phần.

Định nghĩa chính xác tập chuyển trạng thái quyết định hành vi của hệ thống kết hợp. Cấu trúc tích cung cấp không gian trạng thái; quy tắc chuyển mô tả cách các thành phần tương tác.

### Kết hợp nhiều tiêu chí hoặc phép tính

Một hàm có thể trả về bộ kết quả:

\[
Analyze:Input\to Complexity\times Memory\times Status
\]

Đầu ra gồm độ phức tạp, bộ nhớ và trạng thái phân tích. Mỗi trường có miền giá trị riêng, còn toàn bộ kết quả là một giá trị trong tích các miền đó. Cách mô hình hóa này hỗ trợ thiết kế API, hợp đồng kiểu và kiểm tra kết quả.

## 10. Quy trình xây dựng cấu trúc tích

Khi kết hợp nhiều mô hình đại số, hãy thực hiện:

1. **Xác định tập nền:** liệt kê các tập \(A_1,\ldots,A_n\) và kiểu phần tử của từng tập.
2. **Xác định chữ ký đại số:** ghi rõ phép toán, hằng số và phép toán một ngôi có trong từng thành phần.
3. **Kiểm tra tính tương thích:** các thành phần phải có cùng dạng chữ ký hoặc có cách ghép phép toán được xác định rõ.
4. **Tạo tập tích:** dùng các bộ có một thành phần từ mỗi tập nền.
5. **Định nghĩa theo tọa độ:** áp dụng phép toán của thành phần \(i\) lên tọa độ \(i\).
6. **Xác định phần tử đặc biệt:** ghép các đơn vị, phần tử không hoặc phần tử cực trị theo từng tọa độ khi cấu trúc yêu cầu.
7. **Kiểm tra các tiên đề:** chứng minh đóng, kết hợp, giao hoán, phân phối, nghịch đảo hoặc các luật dàn tùy cấu trúc.
8. **Kiểm tra tính chất không được bảo toàn:** không suy luận rằng tích giữ mọi tính chất mạnh của từng thành phần; ví dụ tích hai trường không phải trường.
9. **Xác định tương tác giữa thành phần:** nếu mô hình có phụ thuộc chéo, mô tả riêng quy tắc phối hợp thay vì giả định cập nhật độc lập.

## 11. Những lỗi thường gặp

- **Chỉ lấy tích tập hợp mà chưa định nghĩa phép toán:** tích Descartes tự nó chưa phải cấu trúc đại số.
- **Dùng sai phép toán ở một tọa độ:** phép toán phải phù hợp với tập nền của tọa độ đó.
- **Quên phần tử đơn vị của tích:** với các vị nhóm, đơn vị phải là bộ gồm đơn vị của từng thành phần.
- **Cho rằng tích của nhóm luôn cyclic:** \(\mathbb{Z}_2\times\mathbb{Z}_2\) là ví dụ không cyclic.
- **Cho rằng tích của trường luôn là trường:** tích của hai trường không tầm thường có ước của 0.
- **Nhầm phép chiếu với phép nhúng:** phép chiếu lấy một thành phần; phép nhúng đưa một thành phần vào tích bằng cách cố định các tọa độ khác theo quy tắc phù hợp.
- **Nhầm thứ tự tích với thứ tự từ điển:** một quan hệ yêu cầu mọi tọa độ cùng thỏa; quan hệ kia ưu tiên tọa độ đầu tiên khác nhau.
- **Giả định các thành phần hệ thống độc lập:** tập trạng thái có thể là tích, nhưng chuyển trạng thái vẫn có thể có phụ thuộc chéo.
- **Không kiểm tra chữ ký:** các phép toán thành phần không tương thích thì không thể ghép theo cách đã nêu.

## 12. Tự kiểm tra

**Bài 1.** Nếu \(G,H\) là hai nhóm với đơn vị lần lượt \(e_G,e_H\), phần tử đơn vị của \(G\times H\) là gì?

Là \((e_G,e_H)\), vì phép toán được thực hiện theo từng tọa độ.

**Bài 2.** Trong \(\mathbb{Z}_2\times\mathbb{Z}_3\), tính \((1,2)+(1,2)\).

\[
(1,2)+(1,2)=((1+1)\bmod2,(2+2)\bmod3)=(0,1)
\]

**Bài 3.** Vì sao \(\mathbb{Z}_2\times\mathbb{Z}_2\) không cyclic?

Mọi phần tử khác \((0,0)\) đều có bậc 2. Không có phần tử bậc 4 để sinh toàn bộ nhóm gồm bốn phần tử.

**Bài 4.** Tại sao tích của hai trường không tầm thường không phải trường?

Vì \((1,0)\) và \((0,1)\) đều khác phần tử không nhưng tích của chúng là \((0,0)\). Do đó tích có ước của 0 và không phải trường.

**Bài 5.** Phép meet và join trong tích của hai dàn được tính như thế nào?

Tính theo từng tọa độ:

\[
(p_1,q_1)\wedge(p_2,q_2)
=(p_1\wedge p_2,q_1\wedge q_2)
\]

\[
(p_1,q_1)\vee(p_2,q_2)
=(p_1\vee p_2,q_1\vee q_2)
\]

**Bài 6.** Tập trạng thái của một hệ thống gồm trạng thái mạng \(N\), người dùng \(U\) và bộ đếm \(C\) có thể viết như thế nào?

\[
State=N\times U\times C
\]

Mỗi trạng thái là bộ \((n,u,c)\). Quy tắc chuyển cần chỉ rõ thành phần nào thay đổi và các phụ thuộc giữa chúng.

Cấu trúc tích cho phép kết hợp nhiều tập và phép toán thành một mô hình thống nhất bằng cách xử lý từng tọa độ. Nó giúp xây dựng vector, tuple, trạng thái hệ thống và các cấu trúc đại số lớn hơn, đồng thời cung cấp cách kiểm tra có hệ thống những tính chất được kế thừa và những tính chất cần xem xét riêng.
