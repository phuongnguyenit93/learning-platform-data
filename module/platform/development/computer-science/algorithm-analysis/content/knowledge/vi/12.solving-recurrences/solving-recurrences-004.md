# Độ cao cây, số lá và vai trò của điều kiện cơ sở

Khi giải một hệ thức truy hồi bằng cây đệ quy, ta không chỉ cần biết mỗi lời gọi tạo ra bao nhiêu lời gọi con. Ta còn phải xác định cây có bao nhiêu mức, đường đi dài nhất sâu đến đâu, có bao nhiêu lá và khi nào quá trình chia bài toán dừng lại.

**Độ cao cây** cho biết số tầng lời gọi mà một nhánh phải đi qua. **Số lá** cho biết có bao nhiêu bài toán con cuối cùng được giải trực tiếp ở điều kiện cơ sở. **Điều kiện cơ sở** quyết định điểm dừng, chi phí tại lá và kích thước bài toán nhỏ nhất còn được xử lý đệ quy.

Ba yếu tố này giúp ta chuyển một hệ thức truy hồi thành tổng chi phí có thể phân tích. Bài học tập trung vào cây truy hồi cân bằng, cây có nhánh không đều, và cách chọn điều kiện cơ sở phù hợp trong phân tích thuật toán.

## 1. Cây truy hồi biểu diễn điều gì?

Một hệ thức truy hồi mô tả chi phí của bài toán kích thước \(n\) thông qua chi phí của các bài toán con nhỏ hơn. Ví dụ:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Có thể đọc công thức này như sau:

- Một lời gọi ở kích thước \(n\) thực hiện công việc ngoài đệ quy có bậc \(\Theta(n)\).
- Nó tạo ra hai lời gọi con, mỗi lời gọi xử lý bài toán kích thước \(n/2\).
- Các lời gọi tiếp tục chia nhỏ cho đến khi đạt điều kiện cơ sở.

Biểu diễn quá trình đó thành **cây truy hồi (recursion tree)**:

- Mỗi nút biểu diễn một lời gọi và chi phí cục bộ của lời gọi đó.
- Các cạnh nối nút cha với những lời gọi con do nó tạo ra.
- Gốc là bài toán ban đầu.
- Lá là những lời gọi dừng ở điều kiện cơ sở.

Ví dụ, nếu mỗi nút tạo hai bài toán con:

~~~text
                 T(n)
                /    \
           T(n/2)    T(n/2)
           /   \      /   \
       T(n/4) T(n/4) T(n/4) T(n/4)
            ... tiếp tục ...
~~~

Cây truy hồi giúp ta nhìn riêng ba thông tin: số nút ở mỗi mức, kích thước bài toán tại mức đó và chi phí cục bộ của mỗi nút. Tổng thời gian là tổng chi phí của tất cả nút, bao gồm cả lá.

## 2. Độ cao, mức và số lá

Cần thống nhất cách đếm độ cao trước khi dùng công thức.

Trong bài này:

- Gốc nằm ở mức 0.
- Một cạnh đi từ mức này sang mức tiếp theo.
- **Độ cao \(h\)** là số cạnh trên đường đi dài nhất từ gốc đến một lá.
- Cây có độ cao \(h\) có \(h+1\) mức nếu tính cả mức gốc và mức lá.

Ví dụ, đường đi gốc → con → cháu có hai cạnh, nên độ cao là 2 và cây có ba mức trên đường đi đó.

**Số lá** là số nút không tạo thêm lời gọi con. Nếu mọi nút đều có đúng \(a\) con và mọi nhánh dừng ở cùng độ sâu \(h\), thì:

\[
L=a^h.
\]

Ở đây \(a\) là hệ số phân nhánh và \(h\) là độ cao tính theo số cạnh. Nếu \(a=2\), mỗi mức có số nút gấp đôi mức trước; nếu \(a=1\), cây chỉ là một đường thẳng và có một lá.

Với cây đầy đủ có \(a>1\), số nút ở mức \(i\) là \(a^i\). Tổng số nút từ mức 0 đến mức \(h\) là:

\[
N_{\mathrm{tree}}
=1+a+a^2+\cdots+a^h
=\frac{a^{h+1}-1}{a-1}.
\]

Nếu \(a=1\), tổng số nút là \(h+1\). Công thức này chỉ áp dụng trực tiếp cho cây đầy đủ có cùng số con ở mọi nút và các lá cùng độ sâu. Với cây không đều, cần đếm theo từng mức hoặc phân tích cấu trúc nhánh cụ thể.

## 3. Độ cao của cây khi kích thước bài toán giảm theo tỷ lệ

Xét hệ thức truy hồi có \(a\) lời gọi con, mỗi lời gọi xử lý bài toán nhỏ hơn theo tỷ lệ \(b\):

\[
T(n)=aT(n/b)+g(n),\qquad n>n_0,
\]

với \(a\ge1\), \(b>1\), và điều kiện cơ sở được áp dụng khi kích thước không vượt quá ngưỡng cố định \(n_0\).

Sau một mức, kích thước bài toán còn \(n/b\). Sau hai mức, kích thước còn \(n/b^2\). Tổng quát, sau \(i\) mức:

\[
n_i=\frac{n}{b^i}.
\]

Cây dừng khi kích thước đạt ngưỡng cơ sở:

\[
\frac{n}{b^h}\le n_0.
\]

Biến đổi bất đẳng thức:

\[
b^h\ge\frac{n}{n_0}
\]

nên:

\[
h\ge\log_b\left(\frac{n}{n_0}\right).
\]

Số mức chia cần thiết là số nguyên nhỏ nhất thỏa điều kiện đó:

\[
\boxed{
h=\left\lceil\log_b\left(\frac{n}{n_0}\right)\right\rceil
}
\]

trong mô hình chia đều chính xác. Nếu \(n\) không chia hết theo các mức, kích thước con thường được làm tròn; khi đó dùng đường đi dài nhất và các cận tương ứng, nhưng bậc logarit vẫn giữ nguyên khi mỗi bước giảm theo một tỷ lệ cố định.

Nếu \(n_0\) là hằng số không phụ thuộc \(n\), ta có:

\[
h=\Theta(\log n).
\]

Điều này giải thích vì sao các thuật toán liên tục chia đôi hoặc chia thành một số phần theo tỷ lệ cố định thường có cây truy hồi cao logarit.

## 4. Số lá của cây phân nhánh đều

Với cây có \(a\) lời gọi con tại mỗi nút trong và mọi nhánh dừng ở độ cao \(h\), số nút ở mức \(i\) là:

\[
N_i=a^i.
\]

Vì tất cả lá nằm ở mức \(h\), số lá là:

\[
L=a^h.
\]

Thay độ cao xấp xỉ \(\log_b(n/n_0)\):

\[
\begin{aligned}
L
&=a^{\log_b(n/n_0)}\\
&=\left(\frac{n}{n_0}\right)^{\log_b a}.
\end{aligned}
\]

Do đó, khi \(n_0\) cố định:

\[
\boxed{L=\Theta(n^{\log_b a})}.
\]

Công thức này là kết quả hình học quan trọng của cây truy hồi cân bằng. Nó cũng là số mũ xuất hiện trong định lý Master cho dạng truy hồi \(T(n)=aT(n/b)+g(n)\).

Ví dụ:

- \(a=1,b=2\): \(L=1\), chỉ có một nhánh tiếp tục.
- \(a=2,b=2\): \(L=\Theta(n)\).
- \(a=4,b=2\): \(L=\Theta(n^2)\).

Số lá tăng khi có nhiều nhánh hơn, nhưng số lá không tự quyết định tổng thời gian. Ta còn phải tính chi phí cục bộ ở các nút trong.

## 5. Điều kiện cơ sở quyết định điểm dừng

Điều kiện cơ sở cho biết kích thước nào được xử lý trực tiếp thay vì tiếp tục chia nhỏ. Ví dụ:

\[
T(n)=
\begin{cases}
\Theta(1),&n\le1,\\
2T(n/2)+\Theta(n),&n>1.
\end{cases}
\]

Ở đây, bài toán kích thước 1 được giải trực tiếp. Các lời gọi lớn hơn tiếp tục chia đôi.

Điều kiện cơ sở có ba vai trò:

1. **Bảo đảm quá trình đệ quy dừng:** mỗi nhánh phải tiến gần đến một trạng thái thỏa điều kiện cơ sở.
2. **Xác định chi phí tại lá:** nếu mỗi lá tốn \(\Theta(1)\), tổng chi phí lá là \(\Theta(L)\).
3. **Xác định số mức và số lá:** thay đổi ngưỡng dừng sẽ thay đổi độ cao và số bài toán con cuối cùng.

Nếu bỏ điều kiện cơ sở hoặc đặt điều kiện không thể đạt được, thuật toán có thể gọi đệ quy vô hạn. Nếu điều kiện cơ sở dừng quá sớm nhưng không giải đúng bài toán nhỏ còn lại, thuật toán có thể kết thúc nhưng cho kết quả sai.

### Ngưỡng cơ sở cố định và ngưỡng thay đổi

Nếu \(n_0\) là một hằng số, thay đổi từ 1 lên 16 thường chỉ làm thay đổi số mức bởi một lượng hằng số và thay đổi số lá bởi một hệ số hằng số. Vì vậy, bậc tiệm cận theo \(n\) thường không đổi.

Nếu \(n_0\) phụ thuộc vào \(n\), kết luận có thể khác. Ví dụ, nếu dừng khi kích thước còn \(\sqrt n\), số mức chia đôi không còn là \(\log_2 n\) mà là khoảng:

\[
\log_2\left(\frac{n}{\sqrt n}\right)
=\frac12\log_2 n.
\]

Bậc vẫn là \(\Theta(\log n)\), nhưng số lá và công việc tại lá cần được tính theo kích thước cơ sở mới. Nếu ngưỡng tăng nhanh hơn, hoặc chi phí xử lý trực tiếp tại lá không còn hằng số, kết quả tổng thể có thể thay đổi.

## 6. Tổng chi phí theo từng mức của cây

Độ cao và số lá cho biết cấu trúc cây, nhưng để giải \(T(n)\), ta cần cộng công việc của mọi nút.

Với truy hồi:

\[
T(n)=aT(n/b)+g(n),
\]

ở mức \(i\):

- Có \(a^i\) nút.
- Mỗi nút xử lý bài toán kích thước \(n/b^i\).
- Chi phí cục bộ mỗi nút là \(g(n/b^i)\).

Vì vậy, tổng chi phí ở mức \(i\) là:

\[
W_i=a^i g(n/b^i).
\]

Nếu độ cao là \(h\), tổng chi phí có dạng:

\[
\boxed{
T(n)=
\sum_{i=0}^{h-1}a^i g(n/b^i)
+\Theta(a^h)
}
\]

khi chi phí mỗi lá là hằng số. Số hạng cuối là tổng chi phí tại các lá.

Công thức này giải thích vì sao cần xem xét cả nút trong lẫn lá. Có trường hợp công việc tại mỗi mức bằng nhau; có trường hợp mức trên chi phối; cũng có trường hợp các mức gần lá chi phối.

## 7. Ví dụ 1: Tìm kiếm nhị phân có một lá

Tìm kiếm nhị phân trên dãy đã sắp xếp loại bỏ một nửa vùng tìm kiếm sau mỗi phép so sánh. Nếu không tìm thấy ngay, mỗi lời gọi chỉ phát sinh một lời gọi con:

\[
T(n)=T(n/2)+\Theta(1),\qquad T(1)=\Theta(1).
\]

Ở đây \(a=1\), \(b=2\), nên độ cao:

\[
h=\log_2 n
\]

với \(n\) là lũy thừa của 2. Số lá:

\[
L=1^h=1.
\]

Mỗi mức có một nút và tốn \(\Theta(1)\) công việc. Có \(\Theta(\log n)\) mức, do đó:

\[
T(n)=\Theta(\log n).
\]

Trường hợp này cho thấy cây có độ cao logarit nhưng chỉ có một lá. Số lá ít không có nghĩa thời gian hằng số, vì thuật toán vẫn phải thực hiện công việc ở từng mức.

## 8. Ví dụ 2: Merge Sort có n lá

Merge Sort chia bài toán thành hai nửa, sắp xếp từng nửa và trộn hai kết quả. Hệ thức truy hồi là:

\[
T(n)=2T(n/2)+\Theta(n),\qquad T(1)=\Theta(1).
\]

Ở đây \(a=2,b=2\). Độ cao:

\[
h=\log_2 n
\]

và số lá:

\[
L=2^h=n.
\]

Ở mức \(i\), có \(2^i\) bài toán kích thước \(n/2^i\). Mỗi bài toán tốn \(\Theta(n/2^i)\) cho bước trộn. Tổng công việc ở mức đó là:

\[
W_i=2^i\cdot\Theta(n/2^i)=\Theta(n).
\]

Có \(\Theta(\log n)\) mức, mỗi mức tốn \(\Theta(n)\), nên:

\[
T(n)=\Theta(n\log n).
\]

Các lá có tổng chi phí \(\Theta(n)\), thấp hơn tổng chi phí các mức trong khi trộn. Đây là ví dụ mà số lá tuyến tính nhưng thời gian là \(n\log n\), vì công việc tại mỗi mức cũng đáng kể.

## 9. Ví dụ 3: Đệ quy giảm một đơn vị tạo cây dạng đường thẳng

Xét hệ thức:

\[
T(n)=T(n-1)+\Theta(1),\qquad T(1)=\Theta(1).
\]

Mỗi lời gọi chỉ tạo một lời gọi con có kích thước giảm một đơn vị. Cây truy hồi là một đường thẳng:

~~~text
T(n)
 |
T(n-1)
 |
T(n-2)
 |
 ...
 |
T(1)
~~~

Độ cao là:

\[
h=n-1=\Theta(n).
\]

Chỉ có một lá:

\[
L=1.
\]

Mỗi nút trong thực hiện công việc hằng số và có \(n-1\) mức trước lá, nên:

\[
T(n)=\Theta(n).
\]

Đây là đối chiếu hữu ích với tìm kiếm nhị phân: cả hai đều có một nhánh và một lá, nhưng độ cao khác nhau do kích thước bài toán giảm theo cách khác nhau. Chia đôi tạo chiều cao logarit; giảm một đơn vị tạo chiều cao tuyến tính.

## 10. Cây không đều: các nhánh có độ sâu khác nhau

Không phải cây truy hồi nào cũng có mọi lá ở cùng một mức. Ví dụ, một thuật toán có thể chia bài toán thành hai phần kích thước \(n/3\) và \(2n/3\):

\[
T(n)=T(n/3)+T(2n/3)+g(n).
\]

Nhánh lớn \(2n/3\) tiếp tục lâu hơn nhánh nhỏ \(n/3\). Độ cao của cây được quyết định bởi đường đi dài nhất, thường là đường liên tục đi theo bài toán con lớn hơn.

Với ngưỡng cơ sở cố định, số mức trên đường đi dài nhất có bậc:

\[
h_{\max}=\Theta(\log n),
\]

vì kích thước giảm theo tỷ lệ không đổi \(2/3\) ở mỗi bước trên nhánh dài nhất.

Trong cây không đều:

- Không thể lấy một độ cao duy nhất rồi kết luận mọi lá nằm ở mức đó.
- Số lá không nhất thiết bằng \(a^h\).
- Cần xét số nhánh thực tế, kích thước từng nhánh và điều kiện dừng của từng đường đi.
- Tổng chi phí vẫn là tổng chi phí của mọi nút, không chỉ đường đi dài nhất.

Độ cao giúp xác định độ sâu đệ quy lớn nhất và số tầng phụ thuộc; số lá giúp đánh giá số bài toán cơ sở. Hai đại lượng bổ sung cho nhau nhưng không thay thế việc cộng chi phí trên toàn cây.

## 11. Vai trò của điều kiện cơ sở trong tính đúng và tính dừng

Điều kiện cơ sở không chỉ là một chi tiết kỹ thuật để dừng hàm. Nó phải phù hợp với đặc tả của bài toán.

Khi chứng minh thuật toán đệ quy đúng, cần kiểm tra:

- **Trường hợp cơ sở đúng:** thuật toán trả về kết quả đúng cho mọi đầu vào thuộc miền cơ sở.
- **Bước đệ quy tiến triển:** mỗi bài toán con nhỏ hơn theo một đại lượng đo phù hợp.
- **Bước kết hợp đúng:** kết quả từ các bài toán con được kết hợp để tạo ra kết quả đúng cho bài toán hiện tại.
- **Tính kết thúc:** không có đường đi lời gọi nào kéo dài vô hạn.

Ví dụ, tìm kiếm nhị phân có thể dừng khi đoạn tìm kiếm rỗng hoặc khi tìm thấy khóa. Nếu cập nhật biên sai khiến kích thước đoạn không giảm, thuật toán có thể lặp vô hạn dù đã có điều kiện cơ sở trong mã.

Với hệ thức truy hồi, điều kiện cơ sở cũng cung cấp giá trị ban đầu để xác định nghiệm. Một truy hồi như \(T(n)=2T(n/2)+n\) chưa được xác định đầy đủ nếu thiếu các giá trị tại kích thước nhỏ, chẳng hạn \(T(1)\).

## 12. Quy trình dùng độ cao, số lá và điều kiện cơ sở để giải truy hồi

Khi phân tích một cây truy hồi, có thể làm theo các bước:

1. **Viết truy hồi và điều kiện cơ sở.** Nêu rõ \(T(n)\), chi phí cục bộ và ngưỡng \(n_0\).
2. **Xác định hệ số phân nhánh.** Mỗi lời gọi tạo ra bao nhiêu bài toán con?
3. **Xác định kích thước bài toán con.** Các kích thước có bằng nhau hay khác nhau?
4. **Tính độ cao.** Theo dõi kích thước trên đường đi dài nhất cho đến khi đạt điều kiện cơ sở.
5. **Đếm số nút và số lá.** Với cây đều dùng cấp số nhân; với cây không đều cần phân tích từng loại nhánh.
6. **Tính công việc mỗi mức.** Nhân số nút ở mức đó với chi phí cục bộ mỗi nút.
7. **Cộng chi phí các mức và lá.** Xác định mức nào chi phối tổng.
8. **Kiểm tra điều kiện cơ sở và tính dừng.** Bảo đảm mọi nhánh tiến đến trường hợp cơ sở và kết quả cơ sở phù hợp đặc tả.

Bảng sau tóm tắt các đại lượng cần tách riêng:

| Đại lượng | Ý nghĩa | Cách xác định |
|---|---|---|
| Độ cao \(h\) | Số cạnh trên đường đi dài nhất từ gốc đến lá | Theo dõi nhánh giảm chậm nhất |
| Số mức | Số tầng nút trên một đường đi đầy đủ | \(h+1\) nếu gốc ở mức 0 |
| Số lá \(L\) | Số bài toán được xử lý trực tiếp ở điều kiện cơ sở | Đếm nút không có lời gọi con |
| Công việc mức \(i\) | Tổng chi phí tại mọi nút ở mức \(i\) | Số nút nhân chi phí mỗi nút |
| Tổng thời gian | Chi phí của toàn bộ cây | Cộng công việc tất cả mức và lá |

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Cây cao logarit thì luôn có logarit lá. | Độ cao và số lá là hai đại lượng khác nhau; cây tìm kiếm nhị phân có thể có một lá trên đường tìm kiếm. |
| Số lá quyết định trực tiếp tổng thời gian. | Còn phải cộng chi phí tại các nút trong và từng mức. |
| Mọi cây có \(a\) nhánh đều có \(a^h\) lá. | Công thức chỉ đúng với cây đầy đủ, mọi nút phân nhánh đều và các lá cùng độ sâu. |
| Có điều kiện cơ sở là chắc chắn đệ quy kết thúc. | Mọi lời gọi con phải tiến triển đến miền cơ sở; điều kiện cơ sở phải có thể đạt được. |
| Thay ngưỡng cơ sở luôn làm thay đổi bậc tiệm cận. | Với ngưỡng cố định, thay đổi thường chỉ ảnh hưởng hằng số; ngưỡng phụ thuộc \(n\) có thể làm thay đổi phân tích. |
| Độ cao cây bằng tổng số lời gọi. | Độ cao là đường đi dài nhất; tổng lời gọi là tổng số nút của toàn cây. |
| Có thể bỏ qua chi phí ở lá. | Chỉ được bỏ qua khi đã chứng minh tổng chi phí lá không chi phối các mức còn lại. |

Khi giải truy hồi bằng cây, hãy bắt đầu từ điều kiện cơ sở, theo dõi kích thước bài toán qua từng mức và xác định đường đi dài nhất. Sau đó đếm số lá, tính chi phí mỗi mức và cộng lại. Độ cao cho biết quá trình chia sâu đến đâu; số lá cho biết có bao nhiêu bài toán cơ sở; điều kiện cơ sở quyết định điểm dừng và chi phí cuối cùng. Chỉ khi kết hợp cả ba với chi phí tại các nút trong, ta mới có thể kết luận đúng tốc độ tăng của thuật toán.
