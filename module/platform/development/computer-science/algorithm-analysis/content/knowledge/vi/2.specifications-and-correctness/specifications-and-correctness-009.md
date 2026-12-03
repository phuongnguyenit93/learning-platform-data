# Quan hệ tối ưu con và lập luận cho quy hoạch động

Quy hoạch động (dynamic programming) giải một bài toán bằng cách mô tả lời giải tối ưu thông qua lời giải của những bài toán nhỏ hơn. Ý tưởng này chỉ đúng khi cách chia bài toán bảo toàn được tính tối ưu: các phần của một lời giải tối ưu phải giải những bài toán con tương ứng một cách tối ưu. Tính chất đó được gọi là **quan hệ tối ưu con** (optimal substructure).

Nhận ra quan hệ tối ưu con mới là bước đầu. Để có một thuật toán quy hoạch động đúng, ta còn phải xác định trạng thái đủ thông tin, liệt kê đầy đủ các lựa chọn, thiết lập điều kiện cơ sở và chứng minh công thức truy hồi. Lập luận đúng đắn thường dựa trên nguyên lý tối ưu, phép thay thế lời giải và quy nạp theo kích thước trạng thái.

## 1. Quan hệ tối ưu con là gì?

Một bài toán tối ưu yêu cầu tìm một lời giải khả thi có giá trị tốt nhất theo mục tiêu đã cho, chẳng hạn chi phí nhỏ nhất, lợi nhuận lớn nhất hoặc số thao tác ít nhất. Gọi \(S\) là một trạng thái của bài toán, \(F(S)\) là giá trị tối ưu tại trạng thái đó và \(a\) là một lựa chọn khả thi đầu tiên. Lựa chọn này tạo ra một hoặc nhiều trạng thái con.

Bài toán có quan hệ tối ưu con khi có thể chọn một lời giải tối ưu sao cho lời giải của các trạng thái con mà nó sử dụng cũng tối ưu đối với chính các trạng thái con đó. Với bài toán có một bước chuyển tiếp, ta thường viết:

\[
F(S)=\operatorname{opt}_{a\in A(S)}
\left\{c(S,a)+F(S_a)\right\}
\]

Trong đó:

- \(A(S)\) là tập các lựa chọn hợp lệ tại trạng thái \(S\).
- \(S_a\) là trạng thái còn lại sau khi chọn \(a\).
- \(c(S,a)\) là chi phí hoặc phần giá trị phát sinh từ lựa chọn đó.
- \(\operatorname{opt}\) là phép lấy min hoặc max, tùy mục tiêu.

Đây là dạng khái quát của phương trình Bellman. Một số bài toán có nhiều trạng thái con hoặc có thêm tham số, nhưng ý tưởng vẫn giống nhau: lời giải tối ưu của trạng thái hiện tại được xây dựng từ các lời giải tối ưu của những trạng thái nhỏ hơn.

**Ví dụ trực quan:** muốn đi từ thành phố \(A\) đến thành phố \(C\) với tổng chi phí thấp nhất, giả sử một đường đi tối ưu đi qua thành phố \(B\). Đoạn đường từ \(A\) đến \(B\) phải là đường đi rẻ nhất từ \(A\) đến \(B\). Nếu tồn tại đoạn đường khác rẻ hơn, ta có thể thay đoạn \(A\) đến \(B\) trong lời giải ban đầu bằng đoạn rẻ hơn đó, giữ nguyên phần từ \(B\) đến \(C\), và thu được một hành trình rẻ hơn. Điều này mâu thuẫn với giả định hành trình ban đầu tối ưu.

Lập luận thay thế này là một cách chứng minh quan hệ tối ưu con. Nó cần các điều kiện của bài toán bảo đảm phép thay thế vẫn tạo ra lời giải khả thi. Nếu một lựa chọn trước đó làm thay đổi những ràng buộc ở phần sau, trạng thái con phải ghi nhận đủ thông tin về ảnh hưởng đó.

## 2. Quan hệ tối ưu con khác gì các bài toán con lặp lại?

Hai đặc điểm thường xuất hiện cùng nhau trong quy hoạch động nhưng trả lời hai câu hỏi khác nhau:

| Đặc điểm | Ý nghĩa | Vai trò |
|---|---|---|
| Quan hệ tối ưu con | Lời giải tối ưu có thể được xây dựng từ lời giải tối ưu của các trạng thái con phù hợp | Giúp thiết lập công thức đúng |
| Bài toán con lặp lại (overlapping subproblems) | Cùng một trạng thái con được tính lại qua nhiều nhánh hoặc nhiều lời gọi | Giúp tránh tính toán trùng lặp bằng lưu kết quả |

Quan hệ tối ưu con nói về cấu trúc của lời giải. Bài toán con lặp lại nói về hiệu quả khi tính toán. Một bài toán có thể có quan hệ tối ưu con nhưng số trạng thái con không lặp lại đáng kể; khi đó quy hoạch động có thể không đem lại lợi ích lớn so với cách giải chia để trị. Ngược lại, việc một chương trình gọi lại cùng một phép tính nhiều lần tự nó không chứng minh rằng công thức tối ưu đang dùng là đúng.

Quy hoạch động thường hiệu quả khi có cả hai yếu tố: lời giải tối ưu được mô tả đúng bằng các trạng thái con và số trạng thái khác nhau đủ nhỏ để lưu trữ, tái sử dụng kết quả. Có thể triển khai bằng:

- **Ghi nhớ (memoization):** viết đệ quy, lưu kết quả mỗi trạng thái sau lần tính đầu tiên; các lần gọi sau dùng lại kết quả.
- **Lập bảng từ dưới lên (tabulation):** xác định thứ tự mà các trạng thái nhỏ hơn được tính trước, sau đó điền bảng cho trạng thái lớn hơn.

Hai cách triển khai có thể tính cùng một hệ trạng thái và công thức. Chọn cách nào tùy vào cấu trúc phụ thuộc, độ sâu đệ quy, khả năng chỉ tính các trạng thái cần thiết và giới hạn bộ nhớ.

## 3. Xây dựng trạng thái và công thức truy hồi

Một công thức truy hồi chỉ có ý nghĩa khi trạng thái mô tả đầy đủ phần thông tin cần thiết để quyết định những bước tiếp theo. Nếu hai tình huống được gộp vào cùng một trạng thái dù chúng có các lựa chọn tương lai khác nhau, công thức có thể bỏ sót ràng buộc hoặc tạo ra lời giải không khả thi.

Có thể xây dựng quy hoạch động theo trình tự sau:

1. **Định nghĩa bài toán con:** nói rõ trạng thái biểu diễn điều gì, phạm vi đầu vào nào và giá trị \(F(S)\) có ý nghĩa gì.
2. **Xác định lựa chọn:** liệt kê các quyết định có thể xuất hiện trong một lời giải khả thi, thường là chọn hoặc không chọn một đối tượng, chọn điểm kết thúc, hay chọn bước cuối cùng.
3. **Mô tả trạng thái kế tiếp:** xác định chính xác dữ liệu còn lại sau mỗi lựa chọn. Những ràng buộc ảnh hưởng đến tương lai phải được giữ trong trạng thái.
4. **Viết công thức truy hồi:** kết hợp giá trị phát sinh ở bước hiện tại với giá trị tối ưu của trạng thái con, rồi lấy min hoặc max.
5. **Xác định điều kiện cơ sở:** nêu kết quả ở trạng thái nhỏ nhất hoặc trạng thái không còn lựa chọn.
6. **Chọn thứ tự tính:** bảo đảm mọi trạng thái con cần thiết đã có kết quả trước khi tính trạng thái hiện tại.
7. **Khôi phục lời giải nếu cần:** lưu lựa chọn tạo ra giá trị tối ưu hoặc lần theo bảng sau khi tính xong.

Khi định nghĩa \(F(S)\), hãy viết thành một câu có thể kiểm tra được. Ví dụ, “\(F(i)\) là giá trị lớn nhất có thể đạt được khi chỉ xét \(i\) công việc đầu tiên” rõ hơn câu “\(F(i)\) là kết quả tốt nhất đến vị trí \(i\)”. Định nghĩa chính xác giúp kiểm tra xem chỉ số, điều kiện cơ sở và công thức có nhất quán hay không.

## 4. Ví dụ đầy đủ: lập lịch công việc có trọng số

Cho \(n\) công việc. Công việc \(j\) có thời điểm bắt đầu \(s_j\), thời điểm kết thúc \(f_j\) và giá trị \(w_j\). Ta cần chọn một tập công việc không chồng lấn thời gian sao cho tổng giá trị lớn nhất. Mỗi công việc chiếm khoảng thời gian nửa mở \([s_j,f_j)\), nên một công việc kết thúc đúng lúc công việc tiếp theo bắt đầu vẫn được xem là tương thích, tức là \(f_i\leq s_j\).

Đây là bài toán tối ưu: một tập công việc được chọn phải thỏa điều kiện tương thích và mục tiêu là tối đa hóa tổng trọng số.

### Sắp xếp và xác định trạng thái

Trước tiên, sắp xếp công việc theo thời điểm kết thúc tăng dần. Đánh số lại sau khi sắp xếp từ \(1\) đến \(n\). Với mỗi công việc \(j\), đặt \(p(j)\) là chỉ số lớn nhất \(i<j\) sao cho \(f_i\leq s_j\). Nếu không có công việc nào tương thích đứng trước \(j\), đặt \(p(j)=0\).

Định nghĩa:

\[
OPT(j)=\text{tổng trọng số lớn nhất của một tập công việc tương thích trong }1,\ldots,j.
\]

Ta quy ước \(OPT(0)=0\), vì không có công việc nào thì tổng giá trị bằng 0.

### Suy ra công thức truy hồi

Xét một tập công việc tối ưu trong \(1,\ldots,j\). Có hai trường hợp bao phủ mọi khả năng:

- **Không chọn công việc \(j\):** tập công việc còn lại chỉ nằm trong \(1,\ldots,j-1\). Giá trị tốt nhất của trường hợp này là \(OPT(j-1)\).
- **Có chọn công việc \(j\):** mọi công việc khác được chọn phải kết thúc không muộn hơn \(s_j\). Theo định nghĩa của \(p(j)\), chúng chỉ có thể nằm trong \(1,\ldots,p(j)\). Giá trị tốt nhất của trường hợp này là \(w_j+OPT(p(j))\).

Do đó:

\[
OPT(j)=\max\left(OPT(j-1),\;w_j+OPT(p(j))\right)
\]

Hai nhánh đều mô tả một lựa chọn hợp lệ. Nhánh thứ nhất bỏ công việc \(j\); nhánh thứ hai ghép \(j\) với một lịch tối ưu trong các công việc tương thích đứng trước nó.

### Tính thử trên dữ liệu

Xét sáu công việc sau. Bảng đã được sắp theo thời điểm kết thúc:

| \(j\) | Khoảng thời gian \([s_j,f_j)\) | \(w_j\) | \(p(j)\) | \(OPT(j)\) |
|---:|---:|---:|---:|---:|
| 0 | — | — | — | 0 |
| 1 | [1, 3) | 5 | 0 | 5 |
| 2 | [2, 5) | 6 | 0 | 6 |
| 3 | [4, 6) | 5 | 1 | 10 |
| 4 | [6, 7) | 4 | 3 | 14 |
| 5 | [5, 8) | 11 | 2 | 17 |
| 6 | [7, 9) | 2 | 4 | 17 |

Một vài bước tính:

\[
\begin{aligned}
OPT(3)&=\max(OPT(2),5+OPT(1))\\
&=\max(6,10)=10\\[4pt]
OPT(5)&=\max(OPT(4),11+OPT(2))\\
&=\max(14,17)=17\\[4pt]
OPT(6)&=\max(OPT(5),2+OPT(4))\\
&=\max(17,16)=17
\end{aligned}
\]

Giá trị tối ưu là \(OPT(6)=17\). Lần theo các lựa chọn cho thấy ta chọn công việc 5 và công việc 2, với tổng giá trị \(11+6=17\). Hai công việc này tương thích vì công việc 2 kết thúc tại thời điểm 5 và công việc 5 bắt đầu tại thời điểm 5.

### Chứng minh công thức đúng

Ta chứng minh bằng quy nạp theo \(j\).

**Cơ sở:** Với \(j=0\), không có công việc nào được chọn. Giá trị tối ưu bằng 0, đúng với \(OPT(0)=0\).

**Bước quy nạp:** Giả sử các giá trị \(OPT(0),\ldots,OPT(j-1)\) đều là tối ưu. Xét một lời giải tối ưu cho \(j\) công việc đầu tiên.

Nếu lời giải không chọn \(j\), giá trị của nó không thể lớn hơn \(OPT(j-1)\), và theo giả thiết quy nạp, \(OPT(j-1)\) là giá trị tốt nhất có thể đạt được trong trường hợp này.

Nếu lời giải chọn \(j\), các công việc còn lại phải thuộc \(1,\ldots,p(j)\). Phần còn lại phải là một lời giải tối ưu cho \(p(j)\) công việc đầu tiên. Thật vậy, nếu phần đó chưa tối ưu, ta có thể thay nó bằng một tập công việc tương thích có giá trị lớn hơn; tập thay thế vẫn tương thích với \(j\) vì mọi công việc trong \(1,\ldots,p(j)\) kết thúc không muộn hơn \(s_j\). Khi đó tổng giá trị tăng lên, trái với giả định lời giải ban đầu tối ưu. Theo giả thiết quy nạp, giá trị tốt nhất của nhánh này là \(w_j+OPT(p(j))\).

Hai trường hợp trên bao phủ mọi lời giải khả thi. Công thức lấy giá trị lớn hơn trong hai nhánh, và mỗi nhánh đều có thể tạo ra một lời giải khả thi. Vì vậy công thức tính đúng \(OPT(j)\). Theo quy nạp, mọi giá trị trong bảng đều đúng, đặc biệt \(OPT(n)\) là giá trị tối ưu của bài toán.

Lập luận này thể hiện rõ vai trò của quan hệ tối ưu con: khi một công việc được chọn, phần lịch còn lại phải tối ưu trong tập công việc tương thích với nó. Nếu phần còn lại không tối ưu, thay thế nó sẽ cải thiện lời giải tổng thể.

### Độ phức tạp

Sau khi sắp xếp theo thời điểm kết thúc, mỗi \(p(j)\) có thể được tìm bằng tìm kiếm nhị phân trong \(O(\log n)\) thời gian. Tính toàn bộ các giá trị \(p(j)\) cần \(O(n\log n)\). Bảng \(OPT\) có \(n+1\) trạng thái, mỗi trạng thái chỉ cần so sánh hai phương án, nên phần quy hoạch động tốn \(O(n)\) thời gian và \(O(n)\) bộ nhớ. Tổng thời gian là \(O(n\log n)\), bị chi phối bởi bước sắp xếp và tìm \(p(j)\).

Nếu chỉ cần giá trị tối ưu, có thể lưu các giá trị trong mảng một chiều. Nếu cần biết những công việc cụ thể được chọn, ta lưu hoặc tính lại quyết định tại mỗi trạng thái rồi lần ngược từ \(OPT(n)\). Khi hai nhánh bằng nhau, cả hai đều cho giá trị tối ưu; có thể chọn một nhánh theo quy tắc nhất quán.

## 5. Ví dụ khác: đường đi ngắn nhất với giới hạn số cạnh

Quan hệ tối ưu con cũng xuất hiện trong bài toán đường đi. Cho đồ thị có hướng \(G=(V,E)\), trọng số cạnh \(w(u,v)\), đỉnh nguồn \(s\). Đặt \(D_k(v)\) là chi phí nhỏ nhất của một đường đi từ \(s\) đến \(v\) dùng không quá \(k\) cạnh.

Điều kiện cơ sở:

\[
D_0(s)=0,\qquad D_0(v)=\infty\quad(v\ne s)
\]

Với \(k\geq1\), một đường đi dùng không quá \(k\) cạnh đến \(v\) hoặc đã dùng không quá \(k-1\) cạnh, hoặc kết thúc bằng một cạnh \((u,v)\). Vì vậy:

\[
D_k(v)=\min\left(
D_{k-1}(v),
\min_{(u,v)\in E}\left(D_{k-1}(u)+w(u,v)\right)
\right)
\]

Lập luận đúng đắn xét cạnh cuối cùng của đường đi. Nếu đường đi không cần thêm cạnh cuối, giá trị nằm trong \(D_{k-1}(v)\). Nếu có cạnh cuối \((u,v)\), phần đường đi từ \(s\) đến \(u\) phải có chi phí tối ưu trong giới hạn \(k-1\) cạnh; nếu có phần thay thế rẻ hơn, ghép phần đó với \((u,v)\) sẽ cho đường đi rẻ hơn đến \(v\).

Với đồ thị không có chu trình âm có thể tiếp cận từ \(s\), một đường đi ngắn nhất có thể chọn là đường đi đơn, nên không cần quá \(|V|-1\) cạnh. Vì thế, \(D_{|V|-1}(v)\) cho khoảng cách ngắn nhất từ \(s\) đến \(v\). Nếu tồn tại chu trình âm có thể tiếp cận và từ đó đi đến \(v\), chi phí có thể giảm không giới hạn; khi ấy không có giá trị đường đi ngắn nhất hữu hạn cho đỉnh đó.

Ví dụ này cho thấy trạng thái có thể thêm một tham số như số cạnh tối đa. Tham số đó làm rõ phạm vi lời giải con và tạo thứ tự tính từ \(k-1\) đến \(k\). Đây cũng là cách nhìn nền tảng của thuật toán Bellman–Ford.

## 6. Cách kiểm tra một lập luận quy hoạch động

Khi đọc hoặc thiết kế một lời giải quy hoạch động, hãy kiểm tra các câu hỏi sau:

| Câu hỏi | Dấu hiệu cần có |
|---|---|
| Trạng thái có được định nghĩa chính xác không? | Mỗi trạng thái nói rõ đầu vào con, ràng buộc và giá trị cần tối ưu |
| Trạng thái có đủ thông tin không? | Các lựa chọn tương lai chỉ phụ thuộc vào thông tin được lưu trong trạng thái |
| Các lựa chọn có đầy đủ không? | Mọi lời giải khả thi đều thuộc ít nhất một nhánh chuyển tiếp |
| Mỗi nhánh có hợp lệ không? | Ghép lời giải con với lựa chọn hiện tại vẫn thỏa đặc tả |
| Tính tối ưu con có được chứng minh không? | Có lập luận thay thế hoặc phân tích lựa chọn đầu/cuối để chỉ ra phần con phải tối ưu |
| Điều kiện cơ sở có đúng không? | Trạng thái nhỏ nhất phản ánh chính xác bài toán rỗng hoặc trường hợp đơn giản |
| Thứ tự tính có phù hợp không? | Mọi trạng thái phụ thuộc đã được tính trước |
| Kết quả có được khôi phục đúng không? | Các quyết định được lưu hoặc có thể lần ngược mà không vi phạm ràng buộc |

Một lỗi phổ biến là viết công thức có vẻ hợp lý rồi chỉ chứng minh rằng nó tạo ra một lời giải khả thi. Điều đó chưa đủ: còn phải chứng minh công thức không bỏ sót lời giải tối ưu. Lỗi khác là chứng minh rằng một lời giải tối ưu chứa một phần tối ưu nhưng không xác định chính xác phần đó thuộc trạng thái nào. Định nghĩa trạng thái và chứng minh quan hệ tối ưu con phải khớp nhau.

Ngoài ra, không nên suy ra rằng cứ thấy một bài toán có thể chia nhỏ thì có thể dùng quy hoạch động. Việc chia nhỏ phải bảo toàn cấu trúc tối ưu; số trạng thái phải có thể quản lý; và các phụ thuộc phải cho phép tính toán theo thứ tự hữu hạn. Nếu một trạng thái bỏ qua thông tin ảnh hưởng đến các lựa chọn sau, cần mở rộng trạng thái hoặc tìm một cách phân rã khác.

## 7. Quan hệ với đặc tả và chứng minh tính đúng đắn

Đặc tả bài toán xác định những đầu vào nào hợp lệ, lời giải nào được chấp nhận và mục tiêu tối ưu là gì. Chứng minh quy hoạch động phải bám sát đặc tả đó. Chẳng hạn, nếu hai công việc có thể nối tiếp khi thời điểm kết thúc bằng thời điểm bắt đầu, điều kiện tương thích phải dùng \(f_i\leq s_j\). Nếu đặc tả yêu cầu có khoảng nghỉ dương, quan hệ tương thích phải thay đổi và \(p(j)\) cũng thay đổi theo.

Một chứng minh đầy đủ thường có ba phần liên kết:

1. **Tính khả thi:** mọi lựa chọn được công thức xét đến đều tạo ra lời giải thỏa các ràng buộc.
2. **Tính đầy đủ và tối ưu:** mọi lời giải tối ưu đều được bao phủ bởi một nhánh; phần lời giải con trong nhánh tối ưu cũng phải tối ưu, nếu không có thể thay thế để cải thiện lời giải tổng thể.
3. **Tính đúng của phép tính:** điều kiện cơ sở đúng và thứ tự tính bảo đảm công thức dùng các giá trị con đã được chứng minh đúng.

Khi ba phần này được chứng minh, ta có cơ sở kết luận thuật toán trả về giá trị tối ưu theo đặc tả. Phân tích độ phức tạp sau đó trả lời thuật toán cần bao nhiêu thời gian và bộ nhớ. Tính đúng đắn và hiệu quả là hai yêu cầu riêng: một bảng được tính rất nhanh vẫn không có giá trị nếu trạng thái hoặc công thức truy hồi mô tả sai bài toán.
