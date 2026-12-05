# Quan hệ hai ngôi và biểu diễn bằng tập cặp

Trong khoa học máy tính, nhiều bài toán cần mô tả mối liên hệ giữa các đối tượng: người dùng sở hữu tài nguyên nào, thành phố nối với thành phố nào, môn học là điều kiện tiên quyết của môn học nào, hoặc một nhân viên biết ngôn ngữ lập trình nào. Một cách mô hình hóa thống nhất là dùng **quan hệ hai ngôi** và biểu diễn quan hệ đó bằng một tập các cặp có thứ tự.

Quan hệ hai ngôi kết nối một đối tượng với một đối tượng khác. Khi mỗi cặp được viết theo thứ tự \((a,b)\), vị trí thứ nhất và thứ hai có vai trò riêng. Điều này giúp mô tả các quan hệ có hướng, truy vấn dữ liệu và xây dựng những cấu trúc như đồ thị. Bài học đặt nền tảng cho việc nghiên cứu các tính chất của quan hệ và cách dùng chúng để mô hình hóa vấn đề trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS.

## 1. Cặp có thứ tự

Một **cặp có thứ tự** gồm hai thành phần được viết là \((a,b)\). Thành phần thứ nhất là \(a\), thành phần thứ hai là \(b\). Thứ tự có ý nghĩa:

\[
(a,b)=(c,d)\iff a=c\land b=d
\]

Do đó, nói chung:

\[
(a,b)\ne(b,a)\quad\text{khi }a\ne b
\]

Ví dụ, cặp \((\text{Lan},\text{Python})\) có thể biểu thị Lan biết Python. Cặp \((\text{Python},\text{Lan})\) có vị trí hai thành phần đảo ngược và không mang cùng ý nghĩa.

Cặp có thứ tự khác với tập hợp hai phần tử:

- Tập hợp \(\{a,b\}\) không phân biệt thứ tự và không lưu số lần xuất hiện của phần tử.
- Cặp \((a,b)\) phân biệt vị trí thứ nhất và thứ hai.
- Nếu \(a=b\), cặp \((a,a)\) vẫn là một cặp có thứ tự hợp lệ.

Vì vậy, khi mô tả quan hệ, không được tự ý đổi vị trí hai thành phần của cặp.

## 2. Tích Descartes

Cho hai tập hợp \(A\) và \(B\). **Tích Descartes** của \(A\) và \(B\), ký hiệu \(A\times B\), là tập tất cả các cặp có thứ tự mà thành phần thứ nhất thuộc \(A\) và thành phần thứ hai thuộc \(B\):

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}
\]

Ví dụ, cho:

\[
A=\{\text{An},\text{Bình}\},\qquad
B=\{\text{Java},\text{Python}\}
\]

Khi đó:

\[
\begin{aligned}
A\times B=\{&
(\text{An},\text{Java}),
(\text{An},\text{Python}),\\
&(\text{Bình},\text{Java}),
(\text{Bình},\text{Python})\}
\end{aligned}
\]

Có bốn cặp vì mỗi phần tử của \(A\) được ghép với mỗi phần tử của \(B\).

Nếu \(A\) và \(B\) là hai tập hữu hạn, thì:

\[
|A\times B|=|A|\cdot|B|
\]

Trong ví dụ trên, \(|A|=2\) và \(|B|=2\), nên \(|A\times B|=4\).

Một số tính chất cần nhớ:

- \(A\times B\) nói chung khác \(B\times A\), vì vị trí của hai thành phần khác nhau.
- Nếu \(A=\varnothing\) hoặc \(B=\varnothing\), thì \(A\times B=\varnothing\).
- \(A\times A\) gồm các cặp mà cả hai thành phần đều thuộc cùng tập \(A\).

Tích Descartes xác định toàn bộ những cặp có thể có. Một quan hệ sẽ chọn ra một số cặp trong tập đó để biểu thị những liên hệ thực sự được quan tâm.

## 3. Định nghĩa quan hệ hai ngôi

Cho hai tập \(A\) và \(B\). **Quan hệ hai ngôi từ \(A\) đến \(B\)** là một tập con của tích Descartes:

\[
R\subseteq A\times B
\]

Mỗi phần tử của \(R\) là một cặp có thứ tự \((a,b)\). Việc \((a,b)\in R\) có nghĩa là đối tượng \(a\) có quan hệ đã định nghĩa với đối tượng \(b\).

Ta có thể viết:

\[
aRb\iff(a,b)\in R
\]

Ký hiệu \(aRb\) là cách viết ngắn gọn cho việc cặp \((a,b)\) thuộc quan hệ \(R\). Ký hiệu cụ thể có thể thay đổi theo bài toán, chẳng hạn \(a\le b\), \(u\to v\), hoặc \(Owns(u,r)\).

### 3.1. Ví dụ: nhân viên và kỹ năng

Giả sử:

\[
A=\{\text{An},\text{Bình},\text{Chi}\}
\]

là tập nhân viên, và:

\[
B=\{\text{Java},\text{Python},\text{SQL}\}
\]

là tập kỹ năng. Định nghĩa quan hệ \(R\) bằng câu “nhân viên biết kỹ năng”:

\[
R=\{
(\text{An},\text{Java}),
(\text{An},\text{SQL}),
(\text{Bình},\text{Python}),
(\text{Chi},\text{Java})
\}
\]

Khi đó:

- \((\text{An},\text{Java})\in R\): An biết Java.
- \((\text{Bình},\text{SQL})\notin R\): theo dữ liệu của mô hình, Bình không được ghi nhận là biết SQL.
- \((\text{Python},\text{Bình})\) không thuộc \(A\times B\), vì thành phần thứ nhất phải là nhân viên và thành phần thứ hai phải là kỹ năng.

Tập \(A\times B\) chứa mọi khả năng ghép nhân viên với kỹ năng; \(R\) chỉ chứa các cặp được xác nhận trong mô hình.

### 3.2. Quan hệ trên một tập

Khi hai tập nguồn và đích giống nhau, quan hệ được gọi là **quan hệ hai ngôi trên \(A\)**:

\[
R\subseteq A\times A
\]

Ví dụ, trên tập các tác vụ \(A\), định nghĩa \(aRb\) nghĩa là “tác vụ \(a\) phải hoàn thành trước tác vụ \(b\)”. Một số cặp có thể là:

\[
R=\{(T_1,T_2),(T_1,T_3),(T_2,T_4)\}
\]

Đây là quan hệ có hướng: \((T_1,T_2)\) nói về thứ tự từ \(T_1\) đến \(T_2\). Không thể tự suy ra \((T_2,T_1)\) cũng thuộc quan hệ.

Một quan hệ trên \(A\) có thể chứa cặp \((a,a)\), gọi là cặp tự liên hệ. Việc cặp này có được phép xuất hiện hay không phụ thuộc vào ý nghĩa của quan hệ. Ví dụ, quan hệ “có cùng mã với” có thể chứa \((a,a)\), trong khi quan hệ “phải hoàn thành trước chính nó” thường không nên có cặp như vậy.

## 4. Quan hệ được xác định bằng điều kiện

Không nhất thiết phải liệt kê từng cặp. Ta có thể định nghĩa quan hệ bằng một điều kiện:

\[
R=\{(a,b)\in A\times B\mid P(a,b)\}
\]

Trong đó \(P(a,b)\) là mệnh đề mô tả khi nào cặp \((a,b)\) được đưa vào quan hệ.

Ví dụ, trên tập số nguyên \(\mathbb{Z}\), định nghĩa:

\[
R=\{(a,b)\in\mathbb{Z}\times\mathbb{Z}\mid a\le b\}
\]

Khi đó \(aRb\) có nghĩa là \(a\le b\). Một số cặp thuộc quan hệ là \((-2,0)\), \((3,3)\), \((1,5)\). Cặp \((5,1)\) không thuộc quan hệ vì \(5\le1\) sai.

Một ví dụ khác trên tập số nguyên dương:

\[
R=\{(a,b)\in\mathbb{Z}_{>0}\times\mathbb{Z}_{>0}\mid a\text{ là ước của }b\}
\]

Theo định nghĩa chia hết, \((a,b)\in R\) khi tồn tại số nguyên \(k\) sao cho \(b=ak\), tức là \(b\) chia hết cho \(a\). Cách viết bằng điều kiện phù hợp khi quan hệ có vô hạn cặp hoặc khi ta muốn làm rõ quy tắc tạo cặp.

### 4.1. Quan hệ như một vị từ hai biến

Có thể xem quan hệ \(R\) như một vị từ hai biến \(R(a,b)\). Khi biết hai đối tượng, vị từ trả lời câu hỏi cặp đó có thuộc quan hệ hay không:

\[
R(a,b)=
\begin{cases}
\text{đúng}, & (a,b)\in R\\
\text{sai}, & (a,b)\notin R
\end{cases}
\]

Cách nhìn này nối quan hệ với logic vị từ. Ví dụ, câu “mọi tác vụ đều có mã định danh khác rỗng” là một thuộc tính một biến; còn “tác vụ \(a\) phụ thuộc vào tác vụ \(b\)” là một quan hệ hai biến.

Khi định nghĩa quan hệ, cần nêu rõ miền của từng biến và ý nghĩa của thứ tự trong cặp. Cùng một tập cặp nhưng đổi cách diễn giải có thể dẫn đến mô hình khác.

## 5. Miền xác định và miền giá trị của quan hệ

Cho \(R\subseteq A\times B\).

**Miền xác định** (domain) của quan hệ là tập các phần tử của \(A\) xuất hiện ở vị trí thứ nhất trong ít nhất một cặp của \(R\):

\[
\operatorname{dom}(R)=
\{a\in A\mid \exists b\in B,\ (a,b)\in R\}
\]

**Miền giá trị** (range, hay ảnh của quan hệ) là tập các phần tử của \(B\) xuất hiện ở vị trí thứ hai trong ít nhất một cặp:

\[
\operatorname{ran}(R)=
\{b\in B\mid \exists a\in A,\ (a,b)\in R\}
\]

Với ví dụ nhân viên và kỹ năng:

\[
R=\{
(\text{An},\text{Java}),
(\text{An},\text{SQL}),
(\text{Bình},\text{Python}),
(\text{Chi},\text{Java})
\}
\]

ta có:

\[
\operatorname{dom}(R)=\{\text{An},\text{Bình},\text{Chi}\}
\]

và:

\[
\operatorname{ran}(R)=\{\text{Java},\text{Python},\text{SQL}\}
\]

Trong ví dụ này, mọi nhân viên đều xuất hiện trong ít nhất một cặp. Nếu thêm một nhân viên chưa có kỹ năng được ghi nhận vào \(A\), người đó vẫn thuộc tập nguồn \(A\), nhưng không thuộc \(\operatorname{dom}(R)\).

Cần phân biệt:

- \(A\): tập nguồn được khai báo.
- \(B\): tập đích được khai báo.
- \(\operatorname{dom}(R)\): các phần tử nguồn thực sự tham gia ít nhất một cặp.
- \(\operatorname{ran}(R)\): các phần tử đích thực sự xuất hiện trong ít nhất một cặp.

Ta luôn có:

\[
\operatorname{dom}(R)\subseteq A,\qquad
\operatorname{ran}(R)\subseteq B
\]

Nếu \(R=\varnothing\), cả miền xác định và miền giá trị đều là tập rỗng.

## 6. Biểu diễn quan hệ bằng tập cặp

Cách biểu diễn trực tiếp nhất là liệt kê các cặp thuộc quan hệ:

\[
R=\{(a_1,b_1),(a_2,b_2),\ldots,(a_m,b_m)\}
\]

Cách này phù hợp với quan hệ hữu hạn và giúp nhìn rõ từng liên hệ. Ví dụ:

\[
R=\{(1,2),(1,3),(2,3)\}
\]

Nếu tập nền là \(A=\{1,2,3\}\), ta có thể đọc các cặp như những mũi tên \(1\to2\), \(1\to3\) và \(2\to3\).

Vì \(R\) là một tập hợp nên:

- Một cặp không được tính lặp lại nhiều lần.
- Thứ tự hai thành phần trong cặp được giữ nguyên.
- Hai cặp \((a,b)\) và \((b,a)\) là hai phần tử khác nhau nếu \(a\ne b\).
- Quan hệ có thể là tập rỗng hoặc bằng toàn bộ tích Descartes.

Nếu một nguồn dữ liệu cho phép ghi nhiều dòng giống nhau, cần phân biệt bảng dữ liệu dạng đa tập (bag) với quan hệ toán học dạng tập. Trong mô hình tập hợp, các cặp trùng lặp được xem là một phần tử duy nhất.

## 7. Biểu diễn bằng bảng quan hệ

Với quan hệ từ \(A\) đến \(B\), có thể lập bảng có hai cột tương ứng với hai tập. Mỗi dòng là một cặp thuộc quan hệ.

Ví dụ:

| Nhân viên | Kỹ năng |
|---|---|
| An | Java |
| An | SQL |
| Bình | Python |
| Chi | Java |

Bảng này biểu diễn đúng tập cặp \(R\) đã nêu. Một nhân viên có thể xuất hiện ở nhiều dòng vì họ có thể liên hệ với nhiều kỹ năng. Một kỹ năng cũng có thể xuất hiện trong nhiều dòng vì nhiều nhân viên có thể cùng biết kỹ năng đó.

Bảng quan hệ là cách biểu diễn quen thuộc trong cơ sở dữ liệu quan hệ. Một bảng liên kết (junction table) có thể lưu các cặp khóa ngoại để thể hiện quan hệ nhiều-nhiều giữa hai thực thể. Ví dụ, bảng EmployeeSkill có thể chứa employee_id và skill_id; mỗi dòng tương ứng với một cặp nhân viên-kỹ năng.

Trong mô hình toán học, hai cột phải được hiểu theo đúng miền và thứ tự. Nếu đổi hai cột, ta đang biểu diễn quan hệ nghịch đảo chứ không còn cùng cách diễn giải ban đầu.

## 8. Biểu diễn bằng ma trận

Khi \(A\) và \(B\) hữu hạn, quan hệ \(R\subseteq A\times B\) có thể được biểu diễn bằng ma trận Boolean. Chọn thứ tự các phần tử:

\[
A=\{a_1,\ldots,a_m\},\qquad
B=\{b_1,\ldots,b_n\}
\]

Định nghĩa ma trận \(M_R\) kích thước \(m\times n\):

\[
(M_R)_{ij}=
\begin{cases}
1,&(a_i,b_j)\in R\\
0,&(a_i,b_j)\notin R
\end{cases}
\]

Với quan hệ nhân viên-kỹ năng, chọn thứ tự hàng là An, Bình, Chi và thứ tự cột là Java, Python, SQL:

\[
M_R=
\begin{bmatrix}
1&0&1\\
0&1&0\\
1&0&0
\end{bmatrix}
\]

Cách đọc ma trận:

- Hàng An là \([1,0,1]\): An biết Java và SQL.
- Hàng Bình là \([0,1,0]\): Bình biết Python.
- Cột Java có hai số 1: có hai nhân viên được ghi nhận biết Java.
- Ô hàng Chi, cột SQL bằng 0: cặp \((\text{Chi},\text{SQL})\) không thuộc quan hệ.

Ma trận tiết kiệm không gian biểu diễn khi cần kiểm tra nhiều cặp trong một miền hữu hạn. Tuy nhiên, cần ghi rõ thứ tự hàng và cột; nếu không, không thể xác định mỗi ô tương ứng với cặp nào.

Với quan hệ trên cùng một tập \(A\), ma trận có kích thước vuông \(|A|\times|A|\). Các ô trên đường chéo chính tương ứng với những cặp tự liên hệ \((a,a)\).

## 9. Biểu diễn bằng đồ thị có hướng

Khi \(R\subseteq A\times A\), ta có thể xem mỗi phần tử của \(A\) là một đỉnh và mỗi cặp \((a,b)\in R\) là một cạnh có hướng từ \(a\) đến \(b\). Cấu trúc này là một đồ thị có hướng:

\[
G=(A,R)
\]

Ví dụ:

\[
A=\{1,2,3\},\qquad
R=\{(1,2),(1,3),(2,3)\}
\]

có thể biểu diễn như sau:

~~~text
1 ----> 2
 \       |
  \      v
   ----> 3
~~~

Mũi tên biểu thị hướng của cặp có thứ tự. Có cạnh \(1\to2\) không có nghĩa là có cạnh \(2\to1\). Nếu \((a,a)\in R\), đồ thị có một khuyên tại đỉnh \(a\).

Nếu quan hệ là từ hai tập khác nhau \(A\) đến \(B\), có thể biểu diễn bằng đồ thị hai phía: các đỉnh của \(A\) nằm ở một phía, các đỉnh của \(B\) nằm ở phía còn lại, và mỗi cặp tạo một cạnh nối từ phía \(A\) sang phía \(B\). Không nên coi một quan hệ giữa hai miền khác nhau là đồ thị có hướng trên một tập đỉnh duy nhất nếu chưa hợp nhất hai miền theo một cách có ý nghĩa.

Đồ thị phù hợp khi muốn quan sát cấu trúc liên kết, đường đi, phụ thuộc và kết nối. Ma trận phù hợp khi muốn kiểm tra sự tồn tại của một cạnh bằng truy cập chỉ số. Tập cặp phù hợp khi cần biểu diễn chính xác danh sách các liên hệ.

## 10. Quan hệ nghịch đảo

Cho \(R\subseteq A\times B\). **Quan hệ nghịch đảo** của \(R\), ký hiệu \(R^{-1}\), được tạo bằng cách đổi vị trí hai thành phần trong mỗi cặp:

\[
R^{-1}=\{(b,a)\mid(a,b)\in R\}
\]

Khi đó:

\[
R^{-1}\subseteq B\times A
\]

Với quan hệ nhân viên-kỹ năng, \(R\) trả lời câu hỏi “nhân viên biết kỹ năng nào?”. Quan hệ nghịch đảo trả lời “kỹ năng được biết bởi nhân viên nào?”.

Nếu:

\[
R=\{
(\text{An},\text{Java}),
(\text{An},\text{SQL}),
(\text{Bình},\text{Python})
\}
\]

thì:

\[
R^{-1}=\{
(\text{Java},\text{An}),
(\text{SQL},\text{An}),
(\text{Python},\text{Bình})
\}
\]

Một số tính chất:

\[
(R^{-1})^{-1}=R
\]

Nếu ma trận của \(R\) là \(M_R\), thì ma trận của quan hệ nghịch đảo là ma trận chuyển vị:

\[
M_{R^{-1}}=M_R^{T}
\]

với thứ tự hàng và cột được đổi tương ứng.

Quan hệ nghịch đảo không khẳng định quan hệ ban đầu có tính đối xứng. Nó chỉ là một quan hệ mới thu được bằng cách đảo từng cặp.

## 11. Phân biệt quan hệ với hàm

Một hàm \(f:A\to B\) cũng có thể được xem như một quan hệ đặc biệt:

\[
R_f=\{(a,f(a))\mid a\in A\}
\]

Điểm khác biệt là hàm phải gán cho **mỗi** phần tử đầu vào trong \(A\) **đúng một** phần tử đầu ra trong \(B\).

Với một quan hệ tổng quát \(R\subseteq A\times B\):

- Một phần tử \(a\in A\) có thể không liên hệ với phần tử nào trong \(B\).
- Một phần tử \(a\in A\) có thể liên hệ với nhiều phần tử khác nhau trong \(B\).
- Nhiều phần tử của \(A\) có thể cùng liên hệ với một phần tử của \(B\).

Ví dụ, quan hệ “nhân viên biết kỹ năng” thường không phải hàm vì một nhân viên có thể biết nhiều kỹ năng. Một nhân viên cũng có thể chưa có kỹ năng nào được ghi nhận.

Ngược lại, quan hệ “mỗi nhân viên có đúng một mã nhân viên” có thể biểu diễn bằng hàm từ tập nhân viên sang tập mã, nếu mỗi nhân viên được gán đúng một mã. Nếu yêu cầu mã không trùng giữa các nhân viên, ta còn cần tính đơn ánh; điều kiện đó không tự động có trong định nghĩa hàm.

Vì vậy, mọi hàm đều là quan hệ hai ngôi theo cách biểu diễn bằng tập cặp, nhưng không phải mọi quan hệ hai ngôi đều là hàm.

## 12. Ví dụ mô hình hóa quan hệ phụ thuộc giữa tác vụ

Giả sử một hệ thống xây dựng phần mềm có các tác vụ:

\[
T=\{\text{Phân tích},\text{Thiết kế},\text{Lập trình},\text{Kiểm thử}\}
\]

Định nghĩa \(aRb\) nghĩa là “tác vụ \(a\) phải hoàn thành trước tác vụ \(b\)”. Quan hệ có thể là:

\[
\begin{aligned}
R=\{&
(\text{Phân tích},\text{Thiết kế}),\\
&(\text{Thiết kế},\text{Lập trình}),\\
&(\text{Lập trình},\text{Kiểm thử})
\}
\end{aligned}
\]

Từ tập cặp này, ta có thể:

- Xác định tác vụ nào có công việc phụ thuộc phía sau.
- Tìm tác vụ nào cần hoàn tất trước một tác vụ cụ thể.
- Biểu diễn quan hệ bằng đồ thị có hướng để quan sát chuỗi phụ thuộc.
- Dùng ma trận để kiểm tra trực tiếp một cặp phụ thuộc có tồn tại hay không.

Cần phân biệt quan hệ được khai báo với quan hệ suy ra qua nhiều bước. Ví dụ, trong tập cặp trên không có trực tiếp \((\text{Phân tích},\text{Kiểm thử})\), nhưng có thể suy ra rằng Phân tích đứng trước Kiểm thử thông qua chuỗi phụ thuộc. Việc thêm các cặp suy ra là một phép xây dựng quan hệ khác, thường liên quan đến bao đóng bắc cầu; không nên tự ý thêm chúng khi đang mô tả tập cặp ban đầu.

## 13. Các thao tác cơ bản trên quan hệ

Vì quan hệ là tập hợp các cặp có thứ tự, ta có thể dùng phép toán tập hợp để thao tác với quan hệ, miễn là các quan hệ có cùng kiểu miền nguồn và miền đích.

Nếu \(R,S\subseteq A\times B\), ta có:

- **Hợp:** \(R\cup S\) chứa các cặp thuộc \(R\) hoặc \(S\).
- **Giao:** \(R\cap S\) chứa các cặp thuộc cả \(R\) và \(S\).
- **Hiệu:** \(R\setminus S\) chứa các cặp thuộc \(R\) nhưng không thuộc \(S\).
- **Bao hàm:** \(R\subseteq S\) khi mọi cặp của \(R\) cũng thuộc \(S\).

Ví dụ, đặt \(R=\{(u,\text{Java})\mid u\text{ biết Java}\}\) và \(S=\{(u,\text{Python})\mid u\text{ biết Python}\}\), cùng là các tập con của tích nhân viên \(\times\) kỹ năng. Khi đó \(R\cup S\) chứa các cặp nhân viên-kỹ năng thuộc ít nhất một trong hai quan hệ. Vì thành phần kỹ năng của hai quan hệ khác nhau, \(R\cap S\) rỗng. Muốn tìm nhân viên biết cả Java lẫn Python, cần lấy miền xác định của từng quan hệ rồi giao hai tập nhân viên đó.

Điểm này cho thấy phải kiểm tra kiểu của các cặp trước khi áp dụng phép toán. Các quan hệ có miền nguồn hoặc miền đích khác nhau không thể tùy tiện kết hợp như thể chúng cùng thuộc một tích Descartes.

## 14. Những lỗi thường gặp

1. **Đảo thứ tự trong cặp:** \((a,b)\) và \((b,a)\) thường biểu thị hai liên hệ khác nhau.
2. **Nhầm cặp có thứ tự với tập hai phần tử:** tập \(\{a,b\}\) không thể thay thế cho cặp \((a,b)\).
3. **Quên miền nguồn và miền đích:** quan hệ \(R\subseteq A\times B\) chỉ chứa cặp có thành phần đầu trong \(A\), thành phần sau trong \(B\).
4. **Nhầm tập đích với miền giá trị:** \(B\) có thể chứa phần tử không xuất hiện trong bất kỳ cặp nào; \(\operatorname{ran}(R)\) chỉ gồm phần tử thực sự xuất hiện.
5. **Cho rằng mỗi đầu vào chỉ có một đầu ra:** đó là điều kiện của hàm, không phải quan hệ tổng quát.
6. **Bỏ qua cặp tự liên hệ:** \((a,a)\) có thể thuộc quan hệ nếu định nghĩa cho phép.
7. **Đọc ma trận mà không biết thứ tự:** đổi thứ tự hàng hoặc cột làm thay đổi cách diễn giải từng ô.
8. **Coi quan hệ nghịch đảo là quan hệ đối xứng:** đảo mọi cặp tạo \(R^{-1}\), nhưng không có nghĩa \(R=R^{-1}\).
9. **Tự thêm cặp suy ra:** một quan hệ chỉ chứa các cặp được định nghĩa hoặc liệt kê; các cặp suy ra qua chuỗi cần một phép xây dựng bổ sung.

## 15. Quy trình xây dựng và kiểm tra quan hệ hai ngôi

Khi mô hình hóa một mối liên hệ, hãy thực hiện theo các bước:

1. **Xác định hai miền:** tập nguồn \(A\) và tập đích \(B\).
2. **Nêu ý nghĩa của thứ tự:** thành phần thứ nhất và thứ hai của cặp đại diện cho những loại đối tượng nào.
3. **Định nghĩa điều kiện thuộc quan hệ:** viết \(aRb\) bằng lời hoặc bằng vị từ \(P(a,b)\).
4. **Kiểm tra tính hợp lệ của cặp:** bảo đảm mỗi cặp thuộc \(A\times B\).
5. **Tạo tập cặp:** liệt kê các liên hệ hoặc mô tả bằng điều kiện tập hợp.
6. **Tính miền xác định và miền giá trị:** tìm các phần tử thực sự xuất hiện ở từng vị trí.
7. **Chọn cách biểu diễn phù hợp:** tập cặp, bảng, ma trận hoặc đồ thị.
8. **Kiểm tra các trường hợp biên:** quan hệ rỗng, quan hệ đầy đủ, cặp tự liên hệ và cặp đảo chiều.
9. **Phân biệt với hàm:** kiểm tra mỗi đầu vào có đúng một đầu ra hay không nếu bài toán yêu cầu một hàm.

## Kết luận

Quan hệ hai ngôi từ \(A\) đến \(B\) là một tập con của tích Descartes \(A\times B\). Mỗi cặp có thứ tự \((a,b)\) ghi nhận một liên hệ từ đối tượng \(a\) ở miền nguồn đến đối tượng \(b\) ở miền đích. Từ tập cặp, ta xác định được miền xác định, miền giá trị và có thể tạo các cách biểu diễn tương đương bằng bảng, ma trận hoặc đồ thị.

Quan hệ tổng quát cho phép một đối tượng liên hệ với không, một hoặc nhiều đối tượng khác, trong khi hàm yêu cầu đúng một đầu ra cho mỗi đầu vào. Xác định đúng hai miền, giữ nguyên thứ tự cặp và phân biệt các liên hệ được khai báo với các liên hệ suy ra là nền tảng để mô hình hóa dữ liệu, phụ thuộc và cấu trúc đồ thị trong khoa học máy tính.
