# Tập không đếm được và lập luận đường chéo

Có những tập vô hạn không thể được đặt thành một danh sách theo các chỉ số tự nhiên sao cho danh sách chứa hết phần tử. Với bất kỳ danh sách được đề xuất, ta vẫn có thể tạo một phần tử của tập nằm ngoài danh sách ấy.

Lập luận đường chéo của Cantor là một cách chứng minh điều đó. Ý tưởng là tạo một đối tượng mới khác phần tử thứ \(n\) ở vị trí thứ \(n\), với mọi \(n\). Nhờ vậy, đối tượng mới không thể trùng với bất kỳ dòng nào.

Bài học thuộc chương **Lực lượng và vô hạn**, giải thích tính không đếm được qua dãy bit, tập lũy thừa và số thực, đồng thời làm rõ những điều kiện giúp một lập luận đường chéo hợp lệ.

## 1. Thế nào là không đếm được?

Quy ước:

\[
\mathbb N=\{0,1,2,\ldots\}.
\]

Một tập vô hạn đếm được có song ánh với \(\mathbb N\). Tập có nhiều nhất đếm được phần tử có thể hữu hạn hoặc vô hạn đếm được.

Một tập **không đếm được** là tập không thuộc hai trường hợp đó. Nó không thể được bao phủ bởi một danh sách chỉ số tự nhiên.

Với một tập không rỗng \(A\), một cách chứng minh mạnh và thuận tiện là cho thấy không tồn tại toàn ánh:

\[
e:\mathbb N\rightarrow A.
\]

Ngay cả nếu danh sách được phép lặp, nó vẫn bỏ sót phần tử. Điều này đặc biệt loại được khả năng có một song ánh.

Không đếm được không chỉ có nghĩa “rất nhiều” hoặc “khó liệt kê trong thực tế”. Đây là một phát biểu toán học về sự không tồn tại của mọi phép liệt kê có dạng đã nêu.

## 2. Tập các dãy bit vô hạn

Xét:

\[
B=\{0,1\}^{\mathbb N}.
\]

Mỗi phần tử \(b\in B\) là một hàm từ \(\mathbb N\) đến \(\{0,1\}\), hay một dãy vô hạn:

\[
b=(b(0),b(1),b(2),\ldots).
\]

Hai dãy bằng nhau khi mọi tọa độ bằng nhau. Muốn chứng minh hai dãy khác nhau, chỉ cần một tọa độ có hai bit khác nhau.

Ví dụ:

\[
(0,0,0,\ldots)
\]

và:

\[
(1,0,0,\ldots)
\]

khác ở tọa độ 0.

Mỗi dãy ở đây có vô hạn tọa độ. Nó khác một chuỗi hữu hạn như `0101`, vốn có một độ dài tự nhiên và chỉ có hữu hạn vị trí.

## 3. Chứng minh đường chéo cho dãy bit

**Định lý.** Tập \(B=\{0,1\}^{\mathbb N}\) không đếm được.

**Chứng minh.** Giả sử có một danh sách chứa mọi dãy bit:

\[
b_0,b_1,b_2,\ldots.
\]

Dãy thứ \(i\) có các bit \(b_i(0),b_i(1),\ldots\). Có thể hình dung một ma trận vô hạn, mỗi dòng là một dãy:

| Dòng | Vị trí 0 | Vị trí 1 | Vị trí 2 | Vị trí 3 | Vị trí 4 | ... |
|---|---|---|---|---|---|---|
| \(b_0\) | **0** | 0 | 1 | 0 | 1 | ... |
| \(b_1\) | 1 | **1** | 0 | 0 | 1 | ... |
| \(b_2\) | 0 | 1 | **0** | 1 | 0 | ... |
| \(b_3\) | 1 | 0 | 1 | **1** | 0 | ... |
| \(b_4\) | 0 | 0 | 0 | 1 | **1** | ... |
| ... | ... | ... | ... | ... | ... | ... |

Các bit in đậm nằm trên đường chéo. Những giá trị cụ thể trong bảng chỉ minh họa; lập luận áp dụng cho một danh sách bất kỳ.

Định nghĩa dãy mới \(d\) bằng:

\[
\boxed{d(n)=1-b_n(n)\quad\text{với mọi }n\in\mathbb N.}
\]

Mỗi \(b_n(n)\) là 0 hoặc 1, nên \(d(n)\) cũng là 0 hoặc 1. Vì vậy \(d\in B\).

Với mỗi dòng \(n\), ta có:

\[
d(n)\ne b_n(n).
\]

Do đó \(d\ne b_n\). Dãy mới khác dòng 0 ở vị trí 0, khác dòng 1 ở vị trí 1 và nói chung khác dòng \(n\) ở vị trí \(n\).

Vậy \(d\) không nằm ở bất kỳ dòng nào, trái với giả sử danh sách chứa mọi dãy bit. Không có một phép liệt kê bao phủ \(B\), nên \(B\) không đếm được. \(\square\)

## 4. Vì sao đây là một chứng minh tổng quát?

Ta không bác bỏ riêng bảng minh họa. Bắt đầu với **bất kỳ** danh sách nào, cùng quy tắc đổi bit đường chéo đều tạo một dãy còn thiếu.

Dạng lượng từ là:

\[
\forall e:\mathbb N\rightarrow B,
\quad\exists d\in B,
\quad\forall n\in\mathbb N,\ d\ne e(n).
\]

Dãy \(d\) phụ thuộc vào danh sách \(e\). Không có khẳng định rằng một dãy cố định nằm ngoài mọi danh sách: với bất kỳ dãy cụ thể nào, ta luôn có thể đặt nó ở dòng đầu của một danh sách nào đó.

### Không cần “chờ hết vô hạn dòng”

Định nghĩa \(d(n)=1-b_n(n)\) xác định trực tiếp giá trị tại từng tọa độ hữu hạn. Nó không yêu cầu hoàn thành một thao tác vô hạn rồi mới có quyền nói đến dãy \(d\).

Tuy nhiên, chứng minh về sự tồn tại của dãy không tự bảo đảm một chương trình tính được mọi bit nếu chính danh sách đầu vào chưa có quy tắc tính thích hợp. Lập luận lực lượng và yêu cầu thuật toán là những vấn đề cần phát biểu riêng.

### Cho phép dòng lặp cũng không cứu được danh sách

Quy tắc tạo \(d\) không cần giả sử các dòng khác nhau. Nó vẫn khác từng dòng ở một tọa độ cụ thể, nên không có toàn ánh ngay cả khi danh sách lặp phần tử.

## 5. Tập lũy thừa của N cũng không đếm được

Với mỗi tập con \(S\subseteq\mathbb N\), định nghĩa dãy đặc trưng:

\[
\chi_S(n)=
\begin{cases}
1 & \text{nếu }n\in S,\\
0 & \text{nếu }n\notin S.
\end{cases}
\]

Mỗi tập con tạo một dãy bit duy nhất. Ngược lại, mỗi dãy bit \(b\) xác định tập:

\[
S_b=\{n\in\mathbb N:b(n)=1\}.
\]

Hai phép này đảo ngược nhau, nên có song ánh:

\[
\mathcal P(\mathbb N)\longleftrightarrow\{0,1\}^{\mathbb N}.
\]

Vì tập dãy bit không đếm được, tập mọi tập con của \(\mathbb N\) cũng không đếm được.

Cần phân biệt \(\mathbb N\) với \(\mathcal P(\mathbb N)\). Phần tử của tập thứ nhất là một số; phần tử của tập thứ hai là cả một tập số, có thể hữu hạn hoặc vô hạn.

## 6. Định lý Cantor cho tập bất kỳ

**Định lý.** Không tồn tại toàn ánh từ một tập \(A\) đến tập lũy thừa \(\mathcal P(A)\).

**Chứng minh.** Giả sử có toàn ánh:

\[
f:A\rightarrow\mathcal P(A).
\]

Định nghĩa:

\[
\boxed{D=\{a\in A:a\notin f(a)\}.}
\]

Vì \(D\subseteq A\), ta có \(D\in\mathcal P(A)\). Do \(f\) toàn ánh, tồn tại \(d\in A\) sao cho:

\[
f(d)=D.
\]

Theo định nghĩa của \(D\):

\[
d\in D
\quad\Longleftrightarrow\quad
 d\notin f(d)
\quad\Longleftrightarrow\quad
 d\notin D.
\]

Điều này không thể xảy ra:

- Nếu \(d\in D\), định nghĩa buộc \(d\notin D\).
- Nếu \(d\notin D\), do \(f(d)=D\), định nghĩa lại cho \(d\in D\).

Mâu thuẫn, nên \(f\) không thể toàn ánh. \(\square\)

Mặt khác, ánh xạ:

\[
a\longmapsto\{a\}
\]

là đơn ánh từ \(A\) đến \(\mathcal P(A)\). Vì vậy:

\[
\boxed{|A|<|\mathcal P(A)|.}
\]

Định lý áp dụng cả cho tập hữu hạn và vô hạn. Với tập hữu hạn \(n\) phần tử, tập lũy thừa có \(2^n\) phần tử; với tập vô hạn, định lý vẫn bảo đảm lực lượng tăng nghiêm ngặt.

### Vai trò của tập D

Tập \(D\) được chọn trong miền \(A\) đã có, bằng một điều kiện rõ ràng. Mâu thuẫn xuất hiện khi giả sử nó nằm trong ảnh của \(f\), không phải do việc định nghĩa một tập con như vậy tự gây mâu thuẫn.

Khi \(A=\mathbb N\), điều kiện \(n\notin f(n)\) chính là đổi bit tại vị trí đường chéo của dãy đặc trưng của \(f(n)\).

## 7. Số thực trong khoảng (0,1) không đếm được

Có thể dùng khai triển thập phân, nhưng cần xử lý việc một số có hai cách viết như:

\[
0.5000\ldots=0.4999\ldots.
\]

Ta quy ước mỗi số được viết bằng khai triển **không có một đuôi toàn chữ số 9**. Khi có hai cách viết, chọn cách kết thúc bằng các chữ số 0. Theo quy ước đó, biểu diễn thập phân là duy nhất.

**Chứng minh.** Giả sử liệt kê được mọi số trong \((0,1)\):

\[
r_1=0.a_{11}a_{12}a_{13}\ldots,
\]

\[
r_2=0.a_{21}a_{22}a_{23}\ldots,
\]

và tiếp tục như vậy. Mỗi dòng được viết theo quy ước duy nhất đã nêu.

Định nghĩa số:

\[
d=0.d_1d_2d_3\ldots,
\]

với:

\[
d_n=
\begin{cases}
2 & \text{nếu }a_{nn}=1,\\
1 & \text{nếu }a_{nn}\ne1.
\end{cases}
\]

Mỗi \(d_n\) là 1 hoặc 2 và khác \(a_{nn}\). Dãy chữ số này xác định một số thực trong \((0,1)\), không có đuôi toàn 9.

Do các biểu diễn đang dùng đều duy nhất, việc khác chữ số ở vị trí \(n\) cho biết \(d\ne r_n\). Vì điều này đúng với mọi dòng, \(d\) không nằm trong danh sách, mâu thuẫn.

Vậy \((0,1)\) không đếm được. \(\square\)

Vì \((0,1)\subseteq\mathbb R\), tập số thực cũng không đếm được. Nếu \(\mathbb R\) có nhiều nhất đếm được phần tử, mọi tập con của nó cũng có nhiều nhất đếm được phần tử, trái với kết quả vừa chứng minh.

## 8. Vì sao phải cẩn thận với chữ số?

Hai dãy chữ số khác nhau chưa luôn biểu diễn hai số thực khác nhau nếu cho phép các biểu diễn không chuẩn. Cặp \(0.5000\ldots\) và \(0.4999\ldots\) là ví dụ.

Chứng minh thập phân đã làm hai việc:

1. Chọn một biểu diễn duy nhất cho mỗi số trong danh sách.
2. Tạo số mới chỉ dùng chữ số 1 và 2, nên số đó cũng thỏa quy ước duy nhất.

Nhờ vậy, khác chữ số thực sự kéo theo khác giá trị.

Không nên chỉ nói “đổi một chữ số nên chắc chắn ra số khác” mà không kiểm tra vấn đề biểu diễn. Chứng minh bằng dãy bit ở phần đầu tránh hoàn toàn vấn đề này vì đối tượng là chính dãy, không phải số thực được dãy đó mã hóa.

## 9. Các khoảng thực không suy biến đều không đếm được

Với \(a<b\), ánh xạ:

\[
f:(0,1)\rightarrow(a,b),
\qquad f(x)=a+(b-a)x
\]

là song ánh. Hàm ngược là:

\[
f^{-1}(y)=\frac{y-a}{b-a}.
\]

Vì vậy mọi khoảng mở \((a,b)\) với độ dài dương đều không đếm được.

Các khoảng đóng hoặc nửa mở có hai đầu mút phân biệt cũng chứa một khoảng mở như vậy, nên không đếm được. Điều kiện hai đầu mút khác nhau là cần thiết: tập \([a,a]=\{a\}\) chỉ có một phần tử.

Một tập vô hạn nằm trong \(\mathbb R\) chưa nhất thiết không đếm được. Tập \(\mathbb Z\), tập \(\mathbb Q\) hoặc một dãy giá trị \(\{1,1/2,1/3,\ldots\}\) đều có thể liệt kê.

## 10. Tập số vô tỉ không đếm được

Gọi:

\[
Irr=\mathbb R\setminus\mathbb Q.
\]

Biết \(\mathbb Q\) đếm được. Giả sử \(Irr\) cũng có nhiều nhất đếm được phần tử. Khi đó có thể xen kẽ các danh sách của hai tập để có một danh sách bao phủ:

\[
\mathbb R=\mathbb Q\cup Irr.
\]

Một hợp của hai tập có nhiều nhất đếm được phần tử vẫn có nhiều nhất đếm được phần tử: nếu danh sách hữu hạn, xử lý phần hữu hạn riêng; nếu vô hạn, xen kẽ và bỏ các lần lặp nếu cần.

Điều này mâu thuẫn với việc \(\mathbb R\) không đếm được. Vậy tập số vô tỉ không đếm được.

Đưa ra một số vô tỉ như \(\sqrt2\) chỉ chứng minh tập vô tỉ không rỗng. Kết luận không đếm được là một phát biểu mạnh hơn về cả tập, cần lập luận tương ứng.

## 11. Chuỗi hữu hạn và dãy vô hạn khác nhau về lực lượng

Với bảng chữ cái nhị phân:

\[
\{0,1\}^*
\]

là tập mọi chuỗi hữu hạn, gồm cả chuỗi rỗng. Có thể liệt kê theo độ dài rồi theo thứ tự từ điển trong từng độ dài:

\[
\varepsilon,0,1,00,01,10,11,000,\ldots.
\]

Mỗi khối độ dài hữu hạn có hữu hạn phần tử, nên mọi chuỗi có vị trí hữu hạn. Tập này vô hạn đếm được.

Trong khi đó:

\[
\{0,1\}^{\mathbb N}
\]

là tập dãy bit vô hạn, đã được chứng minh không đếm được.

Việc mọi đoạn đầu hữu hạn của một dãy đều xuất hiện đâu đó trong danh sách chuỗi hữu hạn không làm cho toàn bộ dãy vô hạn trở thành một phần tử của danh sách đó.

Sự khác biệt này quan trọng khi phân biệt một đối tượng vô hạn với một mô tả hoặc một xấp xỉ hữu hạn của nó.

## 12. Ý nghĩa đối với mô tả dữ liệu và thuật toán

Một mô tả hữu hạn trên bảng chữ cái hữu hạn là một chuỗi hữu hạn. Tập mọi mô tả như vậy có nhiều nhất đếm được phần tử.

Do số thực không đếm được, không thể gán cho mỗi số thực một mô tả hữu hạn khác nhau trong cùng một hệ mô tả như thế. Điều này không cấm việc xấp xỉ một số thực hoặc mô tả một số thực cụ thể; nó nói về khả năng bao phủ toàn bộ tập bằng các mã hữu hạn riêng biệt.

### Có nhiều bài toán quyết định hơn các chương trình hữu hạn

Lấy một bảng chữ cái hữu hạn không rỗng \(\Sigma\). Một ngôn ngữ là một tập:

\[
L\subseteq\Sigma^*.
\]

Tập mọi ngôn ngữ là \(\mathcal P(\Sigma^*)\). Vì \(\Sigma^*\) vô hạn đếm được, định lý Cantor cho biết tập mọi ngôn ngữ không đếm được.

Trong một mô hình thuật toán có mô tả chương trình hữu hạn, chỉ có nhiều nhất đếm được chương trình. Mỗi chương trình quyết định đúng một ngôn ngữ khi nó kết thúc với câu trả lời có/không trên mọi chuỗi đầu vào.

Vì vậy không thể có một chương trình quyết định cho từng ngôn ngữ. Tồn tại những ngôn ngữ không có thuật toán quyết định trong mô hình đó.

Đây là một kết luận tồn tại bằng lập luận lực lượng. Nó chưa tự chỉ ra một ngôn ngữ cụ thể nào không quyết định được; để xử lý một bài toán cụ thể, cần một chứng minh riêng phù hợp.

## 13. Khuôn kiểm tra một lập luận đường chéo

Một chứng minh đường chéo thường cần bốn phần:

1. **Giả sử có danh sách đầy đủ.** Ghi miền chỉ số và đối tượng ở mỗi dòng.
2. **Tạo đối tượng mới.** Cho một quy tắc xác định từng thành phần.
3. **Chứng minh đối tượng mới thuộc tập đích.** Đây là nghĩa vụ không được bỏ qua.
4. **Chứng minh nó khác từng dòng.** Với dòng \(n\), chỉ ra thành phần cụ thể làm hai đối tượng khác nhau.

Khi cả bốn phần hợp lệ, ta bác bỏ khả năng danh sách đã đầy đủ.

Đối tượng mới không cần khác dòng \(n\) ở mọi vị trí. Một vị trí khác là đủ, và chọn vị trí \(n\) giúp mỗi dòng có một điểm chứng kiến riêng.

## 14. Những lỗi thường gặp

### Dùng một danh sách cụ thể rồi kết luận không có danh sách nào

Phải bắt đầu từ một danh sách tùy ý và cho cách tạo phần tử còn thiếu với mọi danh sách như vậy. Bác bỏ riêng một cách sắp xếp chưa đủ.

### Quên kiểm tra phần tử đường chéo thuộc tập đích

Nếu định bác bỏ phép liệt kê số hữu tỉ bằng cách đổi chữ số thập phân, số tạo ra chưa chắc hữu tỉ. Khi nó nằm ngoài \(\mathbb Q\), việc không có trong danh sách hữu tỉ không tạo mâu thuẫn.

Tương tự, đổi bit trên vô hạn dòng có thể tạo dãy vô hạn; dãy đó không phải chuỗi hữu hạn để dùng làm phản ví dụ cho danh sách \(\{0,1\}^*\).

### Nhầm dãy chữ số với giá trị số

Các biểu diễn có đuôi 9 có thể tạo hai cách viết của một số. Phải dùng quy ước duy nhất hoặc một cách mã hóa đã chứng minh đơn ánh.

### Đổi thứ tự lượng từ

Kết luận là mỗi danh sách có một phần tử riêng bị bỏ sót, không phải có một phần tử cố định nằm ngoài mọi danh sách.

### Cho rằng hợp vô hạn bất kỳ của các tập đếm được vẫn đếm được

Phải kiểm soát cả tập chỉ số. Một hợp được đánh chỉ số bởi một tập không đếm được có thể không đếm được, dù mỗi tập thành viên chỉ có một phần tử.

### Xem chữ số thập phân vô hạn là dấu hiệu không đếm được

Một số hữu tỉ như \(1/3\) có khai triển vô hạn tuần hoàn. Độ dài biểu diễn của một phần tử không tự quyết định lực lượng của tập chứa nó.

## 15. Bài tập có lời giải

### Bài 1: Bit đường chéo

Nếu các bit đường chéo đầu tiên là \(0,1,1,0,1\), năm bit đầu của dãy mới là gì?

**Lời giải:** Đổi từng bit cho \(1,0,0,1,0\). Dãy mới khác mỗi dòng tương ứng ở vị trí đường chéo đã chọn.

### Bài 2: Danh sách có lặp

Nếu một danh sách dãy bit lặp cùng một dòng nhiều lần, lập luận đường chéo có còn dùng được không?

**Lời giải:** Có. Dãy mới khác dòng thứ \(n\) ở tọa độ \(n\), bất kể dòng đó có trùng dòng khác hay không. Vì vậy danh sách vẫn thiếu dãy mới.

### Bài 3: Tập đường chéo của Cantor

Với \(f:A\rightarrow\mathcal P(A)\), đặt \(D=\{a\in A:a\notin f(a)\}\). Nếu giả sử \(D=f(d)\), điều gì xảy ra?

**Lời giải:** Ta có \(d\in D\) khi và chỉ khi \(d\notin f(d)=D\), tức một phát biểu đúng khi và chỉ khi phủ định của nó đúng. Mâu thuẫn cho thấy \(D\) không thể là giá trị của \(f\) tại bất kỳ đầu vào nào.

### Bài 4: Khoảng nhỏ

Khoảng \((0,0.001)\) có đếm được vì rất ngắn không?

**Lời giải:** Không. Ánh xạ \(x\mapsto0.001x\) là song ánh từ \((0,1)\) đến khoảng đó. Độ dài hình học nhỏ không làm nó trở thành tập đếm được.

### Bài 5: Đường chéo trên danh sách hữu tỉ

Vì sao không thể chỉ đổi chữ số thập phân của một danh sách hữu tỉ rồi tuyên bố \(\mathbb Q\) không đếm được?

**Lời giải:** Phải chứng minh số mới vẫn hữu tỉ, trong khi quy tắc đổi chữ số không bảo đảm điều đó. Một số thực nằm ngoài danh sách hữu tỉ có thể chỉ là số vô tỉ, nên không bác bỏ tính đầy đủ của danh sách trong miền \(\mathbb Q\).

### Bài 6: Mô tả hữu hạn

Vì sao một hệ mã gồm các chuỗi hữu hạn trên bảng chữ cái hữu hạn không thể có một mã khác nhau cho mỗi số thực?

**Lời giải:** Tập mã có nhiều nhất đếm được phần tử, còn tập số thực không đếm được. Một phép gán mã riêng biệt cho mọi số thực sẽ là một đơn ánh từ tập không đếm được vào tập có nhiều nhất đếm được, điều không thể có.

## 16. Điều làm lập luận đường chéo hiệu quả

Một danh sách theo chỉ số tự nhiên cho mỗi dòng một vị trí hữu hạn. Đường chéo tận dụng chính cấu trúc đó để chọn một điểm khác biệt cho từng dòng, rồi ghép các khác biệt thành một đối tượng mới thuộc cùng tập đích.

Khi đọc hoặc viết chứng minh, hãy kiểm tra cả tư cách phần tử của đối tượng mới lẫn sự khác nhau với mọi dòng. Hai nghĩa vụ đó làm rõ vì sao một số tập vô hạn có thể liệt kê, trong khi những tập khác lớn hơn mọi danh sách tự nhiên.