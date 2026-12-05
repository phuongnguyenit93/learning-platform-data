# Quan hệ ngược và phép hợp thành quan hệ

Quan hệ mô tả cách các phần tử của một tập liên kết với phần tử của một tập khác. Trong khoa học máy tính, quan hệ xuất hiện trong đồ thị, cơ sở dữ liệu, phân quyền, phụ thuộc công việc và mô hình hóa các bước chuyển trạng thái. Hai phép toán quan trọng giúp xây dựng và phân tích những liên kết đó là **quan hệ ngược** và **phép hợp thành quan hệ**.

Quan hệ ngược đổi chiều một liên kết. Phép hợp thành nối hai quan hệ qua một phần tử trung gian để tạo ra quan hệ mới. Bài học này trình bày định nghĩa, cách tính bằng tập cặp có thứ tự, các tính chất đại số và cách dùng chúng trong đồ thị, ma trận Boolean và truy vấn dữ liệu.

## 1. Nhắc lại quan hệ giữa hai tập hợp

Cho hai tập hợp \(A\) và \(B\). Một **quan hệ hai ngôi từ \(A\) đến \(B\)** là một tập con của tích Descartes:

\[
R\subseteq A\times B
\]

Mỗi phần tử của \(R\) là một cặp có thứ tự \((a,b)\), trong đó \(a\in A\) và \(b\in B\). Ta viết:

\[
aRb\quad\Longleftrightarrow\quad(a,b)\in R
\]

Nếu \(R\subseteq A\times A\), ta gọi \(R\) là quan hệ trên \(A\).

Ví dụ, cho:

\[
A=\{1,2,3\},\qquad B=\{x,y\}
\]

và:

\[
R=\{(1,x),(1,y),(3,y)\}
\]

Ta có \(1Rx\), \(1Ry\), \(3Ry\). Không có cặp \((2,x)\) hoặc \((2,y)\), nên phần tử 2 không liên hệ với phần tử nào của \(B\) theo quan hệ \(R\).

Một quan hệ không nhất thiết là hàm. Với \(R\) ở trên, phần tử 1 liên hệ với cả \(x\) và \(y\), còn phần tử 2 không có ảnh. Vì vậy, không thể xem \(R\) như một hàm toàn phần từ \(A\) đến \(B\).

## 2. Quan hệ ngược

Cho quan hệ \(R\subseteq A\times B\). **Quan hệ ngược** của \(R\), ký hiệu \(R^{-1}\), được định nghĩa:

\[
R^{-1}=\{(b,a)\in B\times A\mid(a,b)\in R\}
\]

Nói cách khác, ta đổi vị trí hai thành phần trong mỗi cặp:

\[
(a,b)\in R\quad\Longleftrightarrow\quad(b,a)\in R^{-1}
\]

Do đó \(R^{-1}\subseteq B\times A\). Quan hệ ngược có miền nguồn và miền đích đổi chỗ.

### Ví dụ tính quan hệ ngược

Với:

\[
R=\{(1,x),(1,y),(3,y)\}
\]

ta có:

\[
R^{-1}=\{(x,1),(y,1),(y,3)\}
\]

Nếu \(R\) biểu diễn “nhân viên \(e\) làm việc tại phòng ban \(d\)”, thì \(R^{-1}\) biểu diễn “phòng ban \(d\) có nhân viên \(e\) làm việc tại đó”. Các liên kết vẫn là những liên kết cũ, nhưng được nhìn từ phía đối tượng ở đầu còn lại.

### Các tính chất cơ bản

Với \(R\subseteq A\times B\), ta có:

**Lấy ngược hai lần thu lại quan hệ ban đầu**

\[
(R^{-1})^{-1}=R
\]

**Quan hệ rỗng và quan hệ đầy đủ**

\[
\varnothing^{-1}=\varnothing
\]

\[
(A\times B)^{-1}=B\times A
\]

**Quan hệ ngược phân phối qua hợp và giao**

Nếu \(R,S\subseteq A\times B\), thì:

\[
(R\cup S)^{-1}=R^{-1}\cup S^{-1}
\]

\[
(R\cap S)^{-1}=R^{-1}\cap S^{-1}
\]

Các đẳng thức này có thể kiểm tra trực tiếp bằng định nghĩa: một cặp thuộc vế trái khi và chỉ khi cặp đảo của nó thuộc quan hệ tương ứng ở vế phải.

### Quan hệ ngược và các tính chất của quan hệ trên một tập

Khi \(R\) là quan hệ trên \(A\), quan hệ \(R^{-1}\) cũng là quan hệ trên \(A\). Một số tính chất được bảo toàn khi đảo chiều:

- Nếu \(R\) phản xạ thì \(R^{-1}\) phản xạ.
- Nếu \(R\) đối xứng thì \(R^{-1}=R\).
- Nếu \(R\) phản đối xứng thì \(R^{-1}\) cũng phản đối xứng.
- Nếu \(R\) bắc cầu thì \(R^{-1}\) cũng bắc cầu.

Ví dụ, quan hệ \(\le\) trên số nguyên có quan hệ ngược là \(\ge\). Cả hai đều phản xạ, phản đối xứng và bắc cầu. Quan hệ \(\le\) không đối xứng, nên quan hệ ngược của nó không bằng chính nó.

### Quan hệ ngược không luôn là hàm ngược

Nếu \(f:A\to B\) là một hàm, ta có thể xem nó như quan hệ:

\[
R_f=\{(a,f(a))\mid a\in A\}
\]

Quan hệ ngược:

\[
R_f^{-1}=\{(f(a),a)\mid a\in A\}
\]

luôn tồn tại. Tuy nhiên, \(R_f^{-1}\) chỉ là đồ thị của một hàm toàn phần từ \(B\) đến \(A\) khi \(f\) là song ánh:

- Nếu \(f\) không đơn ánh, một phần tử của \(B\) có thể liên hệ với nhiều phần tử của \(A\) qua \(R_f^{-1}\).
- Nếu \(f\) không toàn ánh, có phần tử của \(B\) không liên hệ với phần tử nào của \(A\) qua \(R_f^{-1}\).

Vì vậy, không nên đồng nhất quan hệ ngược với hàm ngược. Mọi hàm đều có quan hệ ngược, nhưng chỉ hàm song ánh mới có hàm ngược toàn phần.

## 3. Phép hợp thành quan hệ

Cho ba tập hợp \(A,B,C\), với:

\[
R\subseteq A\times B,\qquad S\subseteq B\times C
\]

**Phép hợp thành** của \(R\) rồi \(S\), ký hiệu \(S\circ R\), là quan hệ từ \(A\) đến \(C\):

\[
S\circ R=
\{(a,c)\in A\times C\mid
\exists b\in B,\ (a,b)\in R\land(b,c)\in S\}
\]

Ta có thể viết ngắn:

\[
a(S\circ R)c
\Longleftrightarrow
\exists b\in B,\ aRb\land bSc
\]

Để \(a\) liên hệ với \(c\) trong quan hệ hợp thành, phải có ít nhất một phần tử trung gian \(b\) sao cho \(a\) liên hệ với \(b\) theo \(R\), đồng thời \(b\) liên hệ với \(c\) theo \(S\).

**Thứ tự ký hiệu:** \(S\circ R\) nghĩa là áp dụng \(R\) trước, rồi đến \(S\). Điều này tương tự cách hợp thành hàm \(g\circ f\): thực hiện \(f\) trước rồi thực hiện \(g\).

### Ví dụ tính từng cặp

Cho:

\[
A=\{1,2\},\quad B=\{a,b\},\quad C=\{X,Y\}
\]

\[
R=\{(1,a),(1,b),(2,b)\}
\]

\[
S=\{(a,X),(b,Y)\}
\]

Ta xét từng liên kết trong \(R\):

- Từ \(1\) đến \(a\), rồi từ \(a\) đến \(X\), suy ra \((1,X)\in S\circ R\).
- Từ \(1\) đến \(b\), rồi từ \(b\) đến \(Y\), suy ra \((1,Y)\in S\circ R\).
- Từ \(2\) đến \(b\), rồi từ \(b\) đến \(Y\), suy ra \((2,Y)\in S\circ R\).

Vậy:

\[
S\circ R=\{(1,X),(1,Y),(2,Y)\}
\]

Không có cặp \((2,X)\), vì không tồn tại phần tử trung gian \(b\in B\) nối 2 đến \(X\) qua cả hai quan hệ.

### Diễn giải bằng đường đi trong đồ thị

Có thể xem mỗi quan hệ là một tập cạnh có hướng:

- \(R\) chứa cạnh từ các đỉnh thuộc \(A\) sang các đỉnh thuộc \(B\).
- \(S\) chứa cạnh từ các đỉnh thuộc \(B\) sang các đỉnh thuộc \(C\).
- \(S\circ R\) chứa cạnh từ \(a\) đến \(c\) nếu có ít nhất một đường đi gồm hai cạnh \(a\to b\to c\).

Ví dụ:

~~~text
1 --R--> a --S--> X
1 --R--> b --S--> Y
2 --R--> b --S--> Y
~~~

Phép hợp thành bỏ qua phần tử trung gian và giữ lại quan hệ giữa điểm đầu với điểm cuối của đường đi.

## 4. Các tính chất đại số của phép hợp thành

Phép hợp thành có một số tính chất quan trọng giúp rút gọn biểu thức quan hệ.

### Tính kết hợp

Cho thêm quan hệ \(T\subseteq C\times D\). Khi các tập nguồn và đích phù hợp:

\[
T\circ(S\circ R)=(T\circ S)\circ R
\]

Hai cách nhóm phép hợp thành cho cùng một quan hệ. Cả hai vế đều chứa cặp \((a,d)\) khi và chỉ khi tồn tại \(b\in B,c\in C\) sao cho:

\[
aRb,\qquad bSc,\qquad cTd
\]

Vì vậy, khi có nhiều quan hệ nối tiếp, ta có thể thay đổi cách đặt dấu ngoặc mà không thay đổi kết quả.

### Không có tính giao hoán nói chung

Thông thường:

\[
S\circ R\ne R\circ S
\]

Không chỉ kết quả có thể khác, hai phép hợp thành còn có thể không xác định nếu miền nguồn và miền đích không khớp. Ví dụ \(R\subseteq A\times B\) và \(S\subseteq B\times C\) cho phép tạo \(S\circ R\); nhưng \(R\circ S\) đòi hỏi miền đích của \(S\) phải khớp miền nguồn của \(R\), điều không được bảo đảm.

### Phân phối qua hợp

Với các quan hệ có miền phù hợp:

\[
S\circ(R_1\cup R_2)
=(S\circ R_1)\cup(S\circ R_2)
\]

\[
(S_1\cup S_2)\circ R
=(S_1\circ R)\cup(S_2\circ R)
\]

Hợp thành cũng phân phối qua giao:

\[
S\circ(R_1\cap R_2)
\subseteq(S\circ R_1)\cap(S\circ R_2)
\]

Nói chung chỉ có bao hàm, không nhất thiết có đẳng thức. Hai quan hệ hợp thành ở vế phải có thể dùng hai phần tử trung gian khác nhau, trong khi vế trái yêu cầu cùng một cặp trung gian thỏa đồng thời cả hai quan hệ.

### Quan hệ đồng nhất

Trên tập \(A\), **quan hệ đồng nhất** là:

\[
I_A=\{(a,a)\mid a\in A\}
\]

Với \(R\subseteq A\times B\), ta có:

\[
R\circ I_A=R,\qquad I_B\circ R=R
\]

Quan hệ đồng nhất đóng vai trò phần tử đơn vị của phép hợp thành: nó giữ nguyên đầu mút khi nối quan hệ.

### Quan hệ ngược của phép hợp thành

Với \(R\subseteq A\times B\) và \(S\subseteq B\times C\):

\[
(S\circ R)^{-1}=R^{-1}\circ S^{-1}
\]

Khi đảo chiều một đường đi \(a\to b\to c\), ta nhận được đường đi ngược \(c\to b\to a\). Vì vậy thứ tự các quan hệ trong phép hợp thành cũng đảo lại.

## 5. Hợp thành quan hệ trên cùng một tập

Nếu \(R\) là quan hệ trên \(A\), ta có thể hợp thành \(R\) với chính nó:

\[
R^2=R\circ R
\]

Một cặp \((a,c)\) thuộc \(R^2\) khi tồn tại \(b\in A\) sao cho \(aRb\) và \(bRc\). Đây là quan hệ “có đường đi dài hai cạnh” trong đồ thị của \(R\).

Tổng quát:

\[
R^1=R,\qquad R^{n+1}=R^n\circ R
\]

Khi \(n\ge1\), \(R^n\) biểu diễn khả năng đi từ một đỉnh đến đỉnh khác bằng một đường đi gồm đúng \(n\) cạnh theo quan hệ \(R\).

Nếu thêm quan hệ đồng nhất:

\[
R^*=I_A\cup R\cup R^2\cup R^3\cup\cdots
\]

thì \(R^*\) biểu diễn khả năng đi từ một đỉnh đến đỉnh khác bằng một đường đi có thể dài 0 hoặc nhiều cạnh. Đây là bao đóng phản xạ và bắc cầu của \(R\), thường được dùng để mô tả khả năng đạt tới (reachability).

## 6. Biểu diễn phép hợp thành bằng ma trận Boolean

Với các tập hữu hạn, có thể biểu diễn quan hệ bằng ma trận 0–1. Giả sử:

\[
A=\{a_1,\ldots,a_m\},\qquad B=\{b_1,\ldots,b_n\}
\]

Ma trận \(M_R\) của quan hệ \(R\subseteq A\times B\) được định nghĩa:

\[
(M_R)_{ij}=
\begin{cases}
1,&(a_i,b_j)\in R\\
0,&(a_i,b_j)\notin R
\end{cases}
\]

Ma trận của quan hệ ngược là ma trận chuyển vị:

\[
M_{R^{-1}}=M_R^T
\]

Nếu \(S\subseteq B\times C\), ma trận của \(S\circ R\) được tính bằng **tích Boolean**:

\[
M_{S\circ R}=M_R\odot M_S
\]

Trong đó:

\[
(M_R\odot M_S)_{ik}
=\bigvee_{j=1}^{n}
((M_R)_{ij}\land(M_S)_{jk})
\]

Ta thay phép nhân bằng AND và phép cộng bằng OR. Một ô kết quả bằng 1 khi tồn tại ít nhất một chỉ số trung gian \(j\) tạo được đường đi qua cả \(R\) và \(S\).

### Ví dụ ma trận

Với hai quan hệ ở ví dụ trước:

\[
M_R=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix},
\qquad
M_S=
\begin{bmatrix}
1&0\\
0&1
\end{bmatrix}
\]

Ta có:

\[
M_R\odot M_S=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix}
\]

Theo thứ tự hàng \(1,2\) và cột \(X,Y\), ma trận này biểu diễn:

\[
S\circ R=\{(1,X),(1,Y),(2,Y)\}
\]

Phép nhân Boolean đặc biệt hữu ích khi tính khả năng đi qua nhiều cạnh trong đồ thị hoặc khi xử lý quan hệ trên tập hữu hạn bằng thuật toán.

## 7. Ứng dụng trong khoa học máy tính

### Ghép quan hệ trong cơ sở dữ liệu

Giả sử có hai quan hệ:

- \(Enroll\subseteq Student\times Course\): sinh viên đăng ký môn học.
- \(Teach\subseteq Course\times Teacher\): giảng viên phụ trách môn học.

Khi đó:

\[
Teach\circ Enroll
\subseteq Student\times Teacher
\]

biểu diễn quan hệ “sinh viên học môn do giảng viên này phụ trách”. Mỗi cặp sinh viên–giảng viên được tạo ra khi tồn tại ít nhất một môn học trung gian nối hai đối tượng.

Trong SQL, ý tưởng tương ứng là phép JOIN qua khóa Course:

~~~sql
SELECT DISTINCT e.student_id, t.teacher_id
FROM Enroll AS e
JOIN Teach AS t
  ON t.course_id = e.course_id;
~~~

DISTINCT loại bỏ các cặp trùng nếu một sinh viên học nhiều môn do cùng một giảng viên phụ trách. Trong lý thuyết quan hệ, quan hệ là tập hợp cặp nên mỗi cặp chỉ xuất hiện một lần; trong SQL, kết quả truy vấn thường giữ bản ghi trùng trừ khi dùng DISTINCT.

### Đồ thị và khả năng đạt tới

Trong đồ thị có hướng, quan hệ cạnh \(E\) là tập các cặp đỉnh liên kết trực tiếp. Hợp thành \(E^2\) cho biết các cặp đỉnh nối với nhau bằng đường đi dài hai cạnh; \(E^3\) cho biết đường đi dài ba cạnh.

Bao đóng \(E^*\) cho biết mọi cặp đỉnh mà đỉnh đầu có thể đi tới đỉnh cuối, kể cả đường đi dài 0. Ứng dụng gồm:

- Kiểm tra có đường đi giữa hai trạng thái.
- Tìm các phụ thuộc gián tiếp giữa công việc.
- Phân tích khả năng truy cập giữa các nút mạng.
- Xác định các đối tượng có thể được kế thừa quyền thông qua nhiều cấp.

### Phân quyền

Giả sử \(R\) biểu diễn “vai trò \(x\) kế thừa vai trò \(y\)” và \(S\) biểu diễn “vai trò \(y\) có quyền \(p\)”. Phép hợp thành \(S\circ R\) cho biết quyền nào có thể đến với vai trò \(x\) thông qua vai trò trung gian \(y\). Khi cần kiểm tra quyền hiệu lực qua nhiều cấp, có thể dùng lũy thừa quan hệ hoặc bao đóng bắc cầu.

### Chuyển trạng thái

Một hệ thống có tập trạng thái \(A\) và quan hệ chuyển \(T\subseteq A\times A\). Quan hệ \(T^2\) mô tả các chuyển tiếp qua đúng hai bước; \(T^*\) mô tả các trạng thái có thể đạt tới sau không hoặc nhiều bước. Đây là cách mô hình hóa nền tảng cho phân tích trạng thái và kiểm tra khả năng đạt tới.

## 8. Quy trình tính quan hệ ngược và hợp thành

Khi làm bài hoặc xử lý một quan hệ trong mô hình dữ liệu, hãy theo các bước:

1. **Ghi rõ tập nguồn và tập đích.** Xác định \(R\subseteq A\times B\), \(S\subseteq B\times C\).
2. **Với quan hệ ngược, đảo từng cặp.** Từ \((a,b)\) tạo \((b,a)\); đồng thời đổi không gian \(A\times B\) thành \(B\times A\).
3. **Với hợp thành, tìm phần tử trung gian.** Chỉ giữ \((a,c)\) nếu tồn tại \(b\in B\) thỏa cả \(aRb\) và \(bSc\).
4. **Kiểm tra chiều ký hiệu.** \(S\circ R\) áp dụng \(R\) trước rồi \(S\).
5. **Loại cặp trùng.** Quan hệ là tập hợp nên mỗi cặp chỉ cần xuất hiện một lần.
6. **Kiểm tra tính chất.** Có thể dùng ma trận Boolean, đồ thị hoặc các luật đại số để xác minh kết quả.

## 9. Những lỗi thường gặp

- **Đảo sai thứ tự cặp:** quan hệ ngược của \((a,b)\) là \((b,a)\), không phải một cặp mới tùy ý.
- **Quên đổi tập nguồn và tập đích:** \(R^{-1}\subseteq B\times A\).
- **Đảo nhầm thứ tự hợp thành:** \(S\circ R\) áp dụng \(R\) trước rồi \(S\).
- **Không kiểm tra tập trung gian:** phép hợp thành cần phần tử trung gian thuộc đúng tập \(B\).
- **Cho rằng hai quan hệ luôn hợp thành được:** miền đích của quan hệ trước phải khớp miền nguồn của quan hệ sau.
- **Cho rằng hợp thành giao hoán:** nói chung \(S\circ R\) khác \(R\circ S\).
- **Nhầm quan hệ ngược với hàm ngược:** quan hệ ngược có thể liên hệ một đầu vào với nhiều đầu ra hoặc không có đầu ra.
- **Dùng phép nhân ma trận thông thường:** ma trận quan hệ cần tích Boolean với AND và OR.
- **Bỏ qua cặp trùng khi chuyển sang SQL:** ngữ nghĩa tập hợp của quan hệ khác với kết quả SQL có thể chứa dòng trùng.

## 10. Tự kiểm tra

**Bài 1.** Cho \(R=\{(1,a),(2,a),(2,b)\}\). Hãy tìm \(R^{-1}\).

Đảo từng cặp, ta được:

\[
R^{-1}=\{(a,1),(a,2),(b,2)\}
\]

**Bài 2.** Cho:

\[
R=\{(1,a),(1,b),(2,b)\},\quad
S=\{(a,X),(b,Y)\}
\]

Hãy tính \(S\circ R\).

Từ các phần tử trung gian \(a,b\), ta thu được:

\[
S\circ R=\{(1,X),(1,Y),(2,Y)\}
\]

**Bài 3.** Vì sao \(S\circ R\) không nhất thiết bằng \(R\circ S\)?

Vì thứ tự liên kết và tập trung gian khác nhau; hai phép hợp thành có thể cho tập cặp khác nhau hoặc một phép không xác định nếu miền nguồn và miền đích không khớp.

**Bài 4.** Quan hệ ngược của một hàm có luôn là hàm không?

Không. Quan hệ ngược chỉ là đồ thị của một hàm toàn phần khi hàm ban đầu là song ánh.

**Bài 5.** Trong đồ thị có hướng, \(E^2\) biểu diễn điều gì?

\(E^2=E\circ E\) chứa cặp \((u,v)\) khi tồn tại đỉnh trung gian \(w\) với cạnh \(u\to w\) và \(w\to v\). Nói cách khác, có đường đi dài đúng hai cạnh từ \(u\) đến \(v\).

Quan hệ ngược giúp đổi góc nhìn của một liên kết, còn phép hợp thành giúp nối các liên kết qua đối tượng trung gian. Hai phép toán này cho phép xây dựng mô hình quan hệ phức tạp từ những quan hệ đơn giản, hỗ trợ truy vấn dữ liệu, phân tích đồ thị và lập luận về các trạng thái có thể đạt tới trong hệ thống máy tính.
