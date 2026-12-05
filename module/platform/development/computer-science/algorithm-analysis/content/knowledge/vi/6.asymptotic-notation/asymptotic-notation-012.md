+# Ký hiệu Õ và O* cùng những thừa số bị ẩn

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao ngoài \(O\), \(\Omega\) và \(\Theta\), phân tích thuật toán còn dùng các ký hiệu rút gọn như \(\tilde O\) và \(O^*\).
- Phân biệt thừa số polylogarit bị ẩn trong \(\tilde O\) với thừa số đa thức bị ẩn trong \(O^*\).
- Diễn giải chính xác một phát biểu như \(\tilde O(n)\), \(O^*(2^n)\) theo quy ước đã chọn.
- Nhận biết những yếu tố không được phép giấu, đặc biệt là cơ số hàm mũ và các tham số làm thay đổi bản chất độ phức tạp.
- Chuyển một biểu thức chi phí đầy đủ sang dạng ký hiệu rút gọn mà không làm mất thông tin quan trọng.
- So sánh thuật toán bằng cách xác định phần chi phí đã được hiển thị và phần chi phí đã bị ẩn.
- Ghi rõ kích thước đầu vào, tham số và mô hình tài nguyên khi sử dụng ký hiệu rút gọn.

## 1. Vì sao cần ký hiệu Õ và O*?

Trong phân tích thuật toán, ký hiệu \(O(g(n))\) biểu diễn một cận trên tiệm cận. Tuy nhiên, có những lĩnh vực mà biểu thức chi phí thường chứa thêm các thừa số chậm hoặc không làm thay đổi trọng tâm so sánh.

Ví dụ:

\[
T(n)=O(n\log n),\qquad
T(n)=O(n\log^2 n),\qquad
T(n)=O(n\log^5 n).
\]

Nếu mục tiêu là tập trung vào phần tăng gần tuyến tính và tạm thời không quan tâm số mũ cố định của logarit, người ta có thể viết các cận trên này dưới dạng:

\[
T(n)=\tilde O(n).
\]

Ở một nhóm thuật toán khác, đặc biệt là thuật toán chính xác có thời gian chạy hàm mũ, biểu thức có thể có dạng:

\[
T(n)=O(n^3 2^n),\qquad
T(n)=O(n^7 2^n).
\]

Khi muốn tập trung vào phần hàm mũ \(2^n\) và bỏ qua thừa số đa thức, ta thường viết:

\[
T(n)=O^*(2^n).
\]

Hai ký hiệu rút gọn này giúp biểu thức ngắn hơn và làm nổi bật yếu tố đang được nghiên cứu. Nhưng chúng cũng làm mất một phần thông tin. Vì vậy, phải hiểu rõ quy ước và phạm vi của thừa số bị ẩn trước khi dùng chúng để so sánh thuật toán.

Trong bài học này, quy ước được sử dụng là:

- \(\tilde O\) (đọc là soft-O, có thể viết bằng ký hiệu Õ) ẩn các thừa số polylogarit của kích thước liên quan.
- \(O^*\) (đọc là O-star) ẩn các thừa số đa thức của kích thước đầu vào được chỉ rõ.

Các tài liệu và lĩnh vực khác nhau đôi khi dùng biến hoặc phạm vi ẩn hơi khác nhau. Khi một bài báo, giáo trình hoặc thư viện định nghĩa quy ước riêng, cần tuân theo định nghĩa tại nguồn đó.

## 2. Ôn lại cận Big O thông thường

Trước khi ẩn thêm thừa số, cần biết biểu thức đầy đủ đang nói gì.

Với hai hàm không âm đủ lớn, ta viết:

\[
f(n)=O(g(n))
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
f(n)\leq c\,g(n)
\qquad\text{với mọi }n\geq n_0.
\]

Ví dụ:

\[
5n\log n+3n=O(n\log n).
\]

Big O đã bỏ qua hằng số nhân và các số hạng không chi phối. Tuy nhiên, nó vẫn giữ lại thừa số \(\log n\). Vì vậy, \(O(n\log n)\) và \(O(n)\) là hai cận khác nhau; không được bỏ logarit nếu chưa tuyên bố dùng một ký hiệu rút gọn cho phép làm việc đó.

Một phát biểu độ phức tạp luôn cần xác định biến kích thước. Trong bài này, \(n\) thường là số phần tử hoặc kích thước đầu vào. Với bài toán có nhiều tham số, chẳng hạn số đỉnh \(V\), số cạnh \(E\), hoặc kích thước đầu vào \(N\) và tham số \(k\), phải nêu rõ thừa số ẩn phụ thuộc vào đại lượng nào.

## 3. Ký hiệu Õ: ẩn các thừa số polylogarit

Ký hiệu \(\tilde O\), thường được gọi là soft-O, được dùng để bỏ qua các thừa số là lũy thừa cố định của logarit.

Theo quy ước một tham số phổ biến:

\[
f(n)=\tilde O(g(n))
\]

có nghĩa là tồn tại một hằng số \(c\geq0\) sao cho:

\[
f(n)=O\big(g(n)\log^c n\big).
\]

Ở đây \(c\) là hằng số không phụ thuộc vào \(n\). Ta có thể viết tường minh hơn:

\[
\tilde O(g(n))
=
O\big(g(n)\operatorname{polylog}(n)\big),
\]

trong đó \(\operatorname{polylog}(n)\) là một lũy thừa logarit với số mũ cố định, hoặc một biểu thức được chặn bởi lũy thừa logarit như vậy.

Ví dụ:

\[
n\log n=\tilde O(n),
\]

\[
n\log^2 n=\tilde O(n),
\]

\[
n^2\log^4 n=\tilde O(n^2).
\]

Trong cách viết này, phần \(n\) hoặc \(n^2\) được giữ lại; số mũ cố định của logarit được ẩn.

### Một số cách diễn giải

| Biểu thức đầy đủ | Cách viết rút gọn |
|---|---|
| \(O(n\log n)\) | \(\tilde O(n)\) |
| \(O(n\log^3 n)\) | \(\tilde O(n)\) |
| \(O(n^2\log^2 n)\) | \(\tilde O(n^2)\) |
| \(O((m+n)\log^4 n)\) | \(\tilde O(m+n)\), nếu logarit theo \(n\) là thừa số được phép ẩn |

Ở hàng cuối, điều kiện về tham số cần được nêu rõ: ký hiệu soft-O phải cho biết polylogarit của đại lượng nào đang bị ẩn. Nếu bài toán có \(m\) và \(n\) độc lập, không nên tự ý thay \(\log n\) bằng \(\log(m+n)\) hoặc ngược lại khi chưa chứng minh quan hệ giữa chúng.

### Õ không có nghĩa là bỏ mọi thừa số chậm

Soft-O chỉ ẩn các thừa số polylogarit theo quy ước đã nêu. Nó không cho phép bỏ một thừa số đa thức như \(n^{0.1}\), \(n\), hoặc một thừa số hàm mũ như \(2^{\sqrt n}\).

Chẳng hạn:

\[
n^{1.1}\ne \tilde O(n).
\]

Lý do là tỷ số:

\[
\frac{n^{1.1}}{n}=n^{0.1}
\]

không thể bị chặn bởi bất kỳ lũy thừa logarit cố định nào khi \(n\) tăng đủ lớn.

Ngược lại:

\[
n\log^7 n=\tilde O(n)
\]

vì thừa số \(\log^7 n\) là polylogarit.

## 4. Ký hiệu O*: ẩn các thừa số đa thức

Ký hiệu \(O^*\), đọc là O-star, thường được dùng trong phân tích thuật toán hàm mũ để bỏ qua các thừa số đa thức theo kích thước đầu vào.

Theo quy ước một tham số phổ biến:

\[
f(n)=O^*(g(n))
\]

có nghĩa là tồn tại một hằng số \(c\geq0\) sao cho:

\[
f(n)=O\big(g(n)n^c\big).
\]

Nói cách khác, \(O^*(g(n))\) giữ lại phần tăng chính \(g(n)\), nhưng không hiển thị một thừa số đa thức có bậc cố định theo \(n\).

Ví dụ:

\[
n^3 2^n=O^*(2^n),
\]

\[
n^{10} 1.5^n=O^*(1.5^n),
\]

\[
n^2 3^n=O^*(3^n).
\]

Ký hiệu này thường hữu ích khi phân tích thuật toán vét cạn có cải tiến, quy hoạch động trên tập con, thuật toán nhánh cận hoặc thuật toán chính xác cho bài toán khó.

### Ví dụ: duyệt mọi tập con

Một tập có \(n\) phần tử có \(2^n\) tập con. Giả sử thuật toán duyệt từng tập con và thực hiện tối đa \(O(n^2)\) công việc cho mỗi tập con. Tổng thời gian là:

\[
T(n)=O(2^n n^2).
\]

Khi trọng tâm là số lượng tập con, ta có thể viết:

\[
T(n)=O^*(2^n).
\]

Phần \(2^n\) thể hiện số cấu hình tăng theo hàm mũ; thừa số \(n^2\) là chi phí đa thức để xử lý mỗi cấu hình và được ẩn theo quy ước O-star.

### Phải chỉ rõ kích thước nào bị ẩn

Trong thuật toán tham số hóa, người ta thường phân biệt:

- \(N\): kích thước toàn bộ đầu vào, chẳng hạn độ dài tệp hoặc kích thước đồ thị.
- \(k\): tham số cấu trúc, chẳng hạn kích thước lời giải cần tìm hoặc độ rộng của một phân hoạch.

Một phát biểu dạng:

\[
T(N,k)=O^*(2^k)
\]

thường có nghĩa:

\[
T(N,k)=O(2^k N^c)
\]

với một hằng số \(c\) cố định. Ở đây, thừa số đa thức được tính theo kích thước toàn bộ đầu vào \(N\), còn phần phụ thuộc hàm mũ vào tham số \(k\) được giữ lại.

Đây là dạng viết thường gặp trong thuật toán tham số hóa. Tuy nhiên, một nguồn khác có thể định nghĩa phạm vi ẩn theo quy ước riêng. Vì vậy, nếu \(O^*(2^k)\) xuất hiện trong tài liệu, cần tìm xem tác giả đang ẩn đa thức theo \(N\), theo \(k\), hay theo một kích thước đầu vào khác.

## 5. Khác biệt cốt lõi giữa Õ và O*

Hai ký hiệu đều rút gọn biểu thức, nhưng ẩn các loại thừa số khác nhau:

| Ký hiệu | Thừa số thường bị ẩn | Ví dụ |
|---|---|---|
| \(\tilde O(g(n))\) | Polylogarit \(\log^c n\) | \(n\log^4 n=\tilde O(n)\) |
| \(O^*(g(n))\) | Đa thức \(n^c\) | \(n^4 2^n=O^*(2^n)\) |

Một lũy thừa logarit tăng chậm hơn mọi lũy thừa dương của \(n\). Vì vậy, theo các quy ước chuẩn trên, thừa số bị ẩn trong soft-O hẹp hơn thừa số bị ẩn trong O-star.

Ví dụ:

\[
n\log^5 n=\tilde O(n)
\]

và cũng có thể viết:

\[
n\log^5 n=O^*(n),
\]

vì \(\log^5 n\) được chặn bởi một đa thức theo \(n\) từ một ngưỡng đủ lớn.

Nhưng chiều ngược lại không đúng:

\[
n^2=O^*(n)
\]

theo quy ước cho phép ẩn đa thức, trong khi:

\[
n^2\ne\tilde O(n).
\]

Tỷ số \(n^2/n=n\) lớn hơn mọi lũy thừa logarit cố định khi \(n\) đủ lớn.

Do đó, nếu cần so sánh chi tiết hơn, soft-O giữ lại nhiều thông tin hơn O-star về các thừa số đa thức.

## 6. Các ký hiệu rút gọn không thay thế cận thông thường

Ký hiệu Õ và O-star là cách viết tắt có quy ước. Chúng không thay đổi định nghĩa của Big O, và không làm cho một cận trở thành cận chặt.

Ví dụ:

\[
T(n)=O^*(2^n)
\]

không có nghĩa:

\[
T(n)=\Theta(2^n).
\]

Thuật toán có thể mất \(n^2 2^n\), \(n^7 2^n\), hoặc một thừa số đa thức khác nhân với \(2^n\). Tất cả đều có thể được viết là \(O^*(2^n)\), nhưng thời gian thực tế khác nhau.

Tương tự:

\[
T(n)=\tilde O(n)
\]

không có nghĩa \(T(n)=\Theta(n)\). Thuật toán có thể mất \(n\log^2 n\), vẫn phù hợp với soft-O của \(n\), nhưng không phải thời gian tuyến tính chặt.

Cần nhớ:

- \(O\), \(\Omega\), \(\Theta\) vẫn mang ý nghĩa cận trên, cận dưới và cận chặt.
- Dấu ngã hoặc dấu sao cho biết một loại thừa số được phép ẩn trong cách viết.
- Ký hiệu rút gọn không tự động cung cấp cận dưới.
- Ký hiệu rút gọn không cho biết hằng số hoặc số mũ cụ thể của thừa số bị ẩn.

Nếu một kết quả cần được kiểm tra nghiêm ngặt, hãy khai triển ký hiệu rút gọn thành một phát biểu Big O đầy đủ với các thừa số được nêu rõ.

## 7. Điều gì không được phép ẩn?

Khi dùng Õ hoặc O-star, mục tiêu là rút gọn cách trình bày mà vẫn giữ lại yếu tố chi phối quan trọng. Không được ẩn một thành phần làm thay đổi bản chất của kết quả.

### Không được ẩn cơ số hàm mũ

Hai biểu thức:

\[
2^n
\qquad\text{và}\qquad
3^n
\]

khác nhau theo cấp số nhân. Nếu thời gian thực sự có bậc \(\Theta(3^n)\), nó không thể được chặn bởi \(2^n\) nhân với một đa thức. Tỷ số:

\[
\frac{3^n}{2^n}=\left(\frac32\right)^n
\]

tăng theo hàm mũ, không phải đa thức. Vì vậy:

\[
O^*(2^n)
\]

không thể được dùng để mô tả một thuật toán có thời gian \(\Theta(3^n)\). Chỉ biết một cận trên lỏng \(O(3^n)\) thì chưa đủ để loại trừ một cận tốt hơn như \(O^*(2^n)\); cần xét tốc độ tăng thực sự hoặc có thêm cận dưới.

Cơ số hàm mũ là thông tin quan trọng cần giữ lại khi so sánh thuật toán chính xác.

### Không được ẩn một thừa số siêu đa thức

Ví dụ:

\[
2^{n+\sqrt n}=2^n\cdot2^{\sqrt n}.
\]

Thừa số \(2^{\sqrt n}\) tăng nhanh hơn mọi đa thức theo \(n\). Vì vậy, nếu thời gian thực sự có bậc \(\Theta(2^{n+\sqrt n})\), không thể viết:

\[
2^{n+\sqrt n}\ne O^*(2^n).
\]

Tương tự, thừa số này cũng không phải polylogarit để có thể ẩn trong \(\tilde O(2^n)\). Một cận trên lỏng cho biểu thức lớn hơn không tự nó chứng minh rằng không tồn tại cận trên tốt hơn; cần đọc phát biểu như một mô tả về tốc độ tăng thực tế hoặc kết hợp với cận dưới.

### Không được tùy tiện bỏ tham số độc lập

Nếu thời gian phụ thuộc cả \(m\) và \(n\), chẳng hạn:

\[
T(m,n)=O(mn),
\]

không thể bỏ \(m\) chỉ vì đang tập trung vào \(n\), trừ khi đã nêu rõ quan hệ giữa \(m\) và \(n\) hoặc phạm vi nào được phép ẩn.

Trong thuật toán đồ thị, số đỉnh \(V\) và số cạnh \(E\) có thể thay đổi độc lập trong một miền đáng kể. Một cận \(O(E+V)\) và một cận \(O(V)\) không thể được coi là tương đương nếu không có giả định về mật độ đồ thị.

### Không được nhầm thừa số ẩn với số hạng cộng

Giả sử:

\[
T(n)=2^n+n^{10}.
\]

Vì \(2^n\) lớn hơn \(n^{10}\) khi \(n\) đủ lớn, ta có \(T(n)=\Theta(2^n)\), và do đó cũng có \(O^*(2^n)\).

Nhưng với:

\[
T(n)=2^n+3^n,
\]

số hạng \(3^n\) chi phối, nên tốc độ tăng là \(\Theta(3^n)\); cận rút gọn phù hợp là \(O^*(3^n)\), không phải \(O^*(2^n)\).

Cần rút gọn tổng trước khi chọn phần tăng chính để giữ lại.

## 8. Ví dụ sử dụng Õ trong thuật toán

### Tìm đường đi ngắn nhất với hàng đợi ưu tiên

Một triển khai Dijkstra dùng hàng đợi ưu tiên nhị phân thường có cận thời gian:

\[
O((V+E)\log V),
\]

với \(V\) là số đỉnh và \(E\) là số cạnh.

Nếu mục tiêu là tập trung vào phần gần tuyến tính theo kích thước biểu diễn đồ thị và cho phép ẩn một thừa số logarit, ta có thể viết:

\[
\tilde O(V+E).
\]

Cách viết này ngắn gọn nhưng không còn cho biết số mũ logarit cụ thể hoặc chi phí thao tác hàng đợi.

### Thuật toán nhân ma trận nhanh hơn cách ngây thơ

Một thuật toán có thời gian \(O(n^2\log n)\) có thể được viết:

\[
\tilde O(n^2)
\]

nếu quy ước cho phép ẩn thừa số polylogarit theo \(n\).

Ký hiệu rút gọn giúp so sánh bậc đa thức chính mà không phải lặp lại số mũ logarit trong mọi biểu thức. Nhưng khi triển khai hoặc ước lượng thời gian thực tế, số mũ logarit và hằng số vẫn có thể rất đáng kể.

### Khi nhiều tham số cùng xuất hiện

Giả sử một thuật toán xử lý \(V\) đỉnh, \(E\) cạnh và dùng một cấu trúc có chi phí logarit theo \(V\):

\[
T(V,E)=O((V+E)\log V).
\]

Ta có thể viết:

\[
T(V,E)=\tilde O(V+E)
\]

với quy ước rõ rằng thừa số polylogarit được tính theo \(V\). Nếu có thêm tham số \(k\) và thừa số logarit theo \(k\), cần nêu rõ có ẩn cả \(\log V\) lẫn \(\log k\) hay không.

## 9. Ví dụ sử dụng O* trong thuật toán hàm mũ

### Quy hoạch động trên tập con

Giả sử một thuật toán xét mọi tập con của tập có \(n\) phần tử. Có \(2^n\) tập con. Nếu mỗi tập con cần tối đa \(O(n^2)\) thời gian để cập nhật trạng thái, tổng thời gian là:

\[
T(n)=O(2^n n^2).
\]

Khi tập trung vào số trạng thái hàm mũ, có thể viết:

\[
T(n)=O^*(2^n).
\]

Nếu một cải tiến giảm số trạng thái từ \(2^n\) xuống \(1.8^n\), thì:

\[
T(n)=O^*(1.8^n)
\]

là một cải thiện đáng kể về phần hàm mũ, dù vẫn có thể còn một thừa số đa thức bị ẩn.

### Thuật toán có nhiều giai đoạn

Giả sử thời gian gồm:

\[
T(n)=O(n^4 2^n+n^3 1.5^n).
\]

Vì \(2^n\) tăng nhanh hơn \(1.5^n\), số hạng đầu chi phối khi \(n\) đủ lớn. Do đó:

\[
T(n)=O(n^4 2^n)=O^*(2^n).
\]

Khi dùng O-star, cần xác định số hạng hàm mũ lớn nhất trước. Không thể chọn cơ số nhỏ hơn chỉ vì muốn biểu thức đẹp hơn.

### Thuật toán tham số hóa

Trong bài toán tham số hóa, ta thường muốn tách phần phụ thuộc vào tham số \(k\) khỏi phần đa thức theo toàn bộ đầu vào \(N\).

Ví dụ:

\[
T(N,k)=O(2^k N^3)
\]

có thể được viết:

\[
T(N,k)=O^*(2^k)
\]

nếu quy ước O-star ẩn đa thức theo \(N\).

Phát biểu này nhấn mạnh rằng phần tăng theo tham số là \(2^k\), trong khi phần còn lại là đa thức theo kích thước đầu vào. Đây là một dạng quan trọng để mô tả thuật toán fixed-parameter tractable (FPT), khi thời gian có dạng \(f(k)N^{O(1)}\).

Tuy nhiên, không phải mọi thuật toán có \(O^*(2^k)\) đều là nhanh với mọi giá trị \(k\). Khi \(k\) gần \(N\), phần hàm mũ vẫn có thể rất lớn. O-star chỉ giúp tách riêng các loại phụ thuộc; nó không xóa bỏ chi phí thực tế.

## 10. So sánh hai thuật toán khi có thừa số bị ẩn

Giả sử hai thuật toán có thời gian:

\[
T_A(n)=O(n^2\log n)
\]

và:

\[
T_B(n)=O(n^2\log^4 n).
\]

Cả hai đều có thể được viết:

\[
\tilde O(n^2).
\]

Điều đó không có nghĩa chúng có cùng thời gian chạy hoặc cùng hằng số. Thuật toán B có thể chậm hơn đáng kể vì có thêm các thừa số logarit.

Tương tự, hai thuật toán:

\[
T_A(n)=O(n^2 2^n),
\qquad
T_B(n)=O(n^8 2^n)
\]

đều có thể viết là \(O^*(2^n)\). Ký hiệu này không đủ để so sánh hiệu năng ở kích thước thực tế nếu thừa số đa thức có ảnh hưởng lớn.

Khi cần so sánh kỹ hơn, hãy khai triển cận:

| Mức mô tả | Thông tin còn nhìn thấy |
|---|---|
| \(O(n^2\log n)\) | Bậc đa thức và một logarit |
| \(\tilde O(n^2)\) | Bậc đa thức, ẩn số mũ logarit |
| \(O(n^8 2^n)\) | Cơ số hàm mũ và thừa số đa thức |
| \(O^*(2^n)\) | Cơ số hàm mũ, ẩn thừa số đa thức |

Vì vậy, ký hiệu rút gọn phù hợp cho phân tích cấu trúc và so sánh ở mức tổng quát. Khi quyết định triển khai, cần quay lại biểu thức chi tiết, hằng số, bộ nhớ và dữ liệu thực nghiệm.

## 11. Cách đọc và viết ký hiệu rút gọn một cách chính xác

Khi gặp một biểu thức \(\tilde O\) hoặc \(O^*\), hãy thực hiện các bước sau:

1. **Xác định hàm chi phí:** đang nói về thời gian, bộ nhớ, số phép toán, số lần I/O hay một đại lượng khác?
2. **Xác định kích thước đầu vào:** \(n\), \(N\), \(V\), \(E\), hay tham số \(k\)?
3. **Tìm quy ước của tài liệu:** soft-O đang ẩn polylogarit theo biến nào? O-star đang ẩn đa thức theo kích thước nào?
4. **Khai triển phần bị ẩn:** viết lại thành \(O(g(n)\log^c n)\) hoặc \(O(g(n)n^c)\) với phạm vi thích hợp.
5. **Kiểm tra phần được giữ lại:** các cơ số hàm mũ, tham số quan trọng và số hạng chi phối phải còn xuất hiện.
6. **So sánh cùng mức chi tiết:** không nên so sánh một cận đầy đủ với một cận đã ẩn nhiều thừa số mà bỏ qua thông tin bị mất.
7. **Ghi chú quy ước:** nếu tài liệu tự định nghĩa ký hiệu, hãy dùng đúng quy ước đó xuyên suốt.

### Mẫu diễn giải

- \(T(n)=\tilde O(n)\): tồn tại hằng số \(c\) sao cho \(T(n)=O(n\log^c n)\), theo quy ước soft-O theo \(n\).
- \(T(n)=O^*(2^n)\): tồn tại hằng số \(d\) sao cho \(T(n)=O(2^n n^d)\), theo quy ước O-star theo \(n\).
- \(T(N,k)=O^*(2^k)\): thường có nghĩa \(T(N,k)=O(2^k N^d)\), nếu đa thức bị ẩn theo tổng kích thước đầu vào \(N\).

Không nên chỉ viết “ẩn các yếu tố nhỏ” hoặc “bỏ qua phần không quan trọng”. Polylogarit và đa thức là hai lớp thừa số được xác định cụ thể; một thừa số có thể nhỏ trong một kích thước nhưng lại làm thay đổi lớp độ phức tạp khi kích thước tăng.

## 12. Mối liên hệ với thời gian, bộ nhớ và bảo đảm thuật toán

Một ký hiệu rút gọn không tự cho biết loại tài nguyên được đo. Ví dụ:

\[
T(n)=O^*(2^n)
\]

là cận thời gian nếu \(T\) được định nghĩa là thời gian chạy. Nếu thuật toán cần bộ nhớ \(S(n)=O(2^n)\), không thể suy ra bộ nhớ cũng là \(O^*(2^n)\) chỉ từ cận thời gian. Mỗi tài nguyên cần được phân tích riêng.

Tương tự, phải xác định cận đang nói về:

- Trường hợp xấu nhất.
- Kỳ vọng theo ngẫu nhiên của thuật toán.
- Kỳ vọng theo phân phối đầu vào.
- Một bảo đảm xác suất cao.
- Chi phí khấu hao trên một chuỗi thao tác.

Ví dụ, \(O^*(2^n)\) trong trường hợp xấu nhất khác với \(O^*(2^n)\) cho thời gian kỳ vọng. Ký hiệu O-star chỉ mô tả loại thừa số được ẩn; nó không thay thế phần mô tả bảo đảm.

Khi đánh giá thuật toán trên dữ liệu lớn, cũng cần xem xét I/O và bộ nhớ. Một thuật toán có thời gian CPU \(\tilde O(n)\) nhưng cần bộ nhớ \(O(n^2)\) có thể không khả thi với đầu vào lớn. Không nên để ký hiệu rút gọn che khuất tài nguyên đang là nút thắt.

## 13. Những lỗi thường gặp

- **Coi Õ và O là cùng một ký hiệu.** Soft-O ẩn thêm thừa số polylogarit, trong khi Big O thông thường vẫn giữ chúng trong biểu thức.
- **Coi O* chỉ ẩn hằng số.** O-star thường ẩn thừa số đa thức, lớn hơn rất nhiều so với hằng số.
- **Cho rằng O* có thể ẩn mọi thứ.** Nó không được phép che một thừa số siêu đa thức hoặc làm thay đổi cơ số hàm mũ.
- **Nhầm polylogarit với đa thức.** \(\log^c n\) và \(n^\epsilon\) có tốc độ tăng khác nhau.
- **Bỏ qua tham số độc lập.** Cần nêu rõ đa thức bị ẩn theo \(N\), \(k\) hay một đại lượng khác.
- **So sánh các cận ở mức chi tiết khác nhau.** Hai thuật toán cùng \(O^*(2^n)\) vẫn có thể có thời gian thực tế rất khác.
- **Suy ra cận chặt từ cận trên rút gọn.** \(O^*(2^n)\) không có nghĩa \(\Theta(2^n)\).
- **Quên loại tài nguyên.** Cận thời gian không tự động là cận bộ nhớ.
- **Dùng ký hiệu mà không định nghĩa quy ước.** Các lĩnh vực hoặc tài liệu có thể chọn biến kích thước khác nhau cho phần bị ẩn.

## 14. Tự kiểm tra

### Câu 1

Một thuật toán có thời gian \(O(n\log^3 n)\). Có thể viết cận này bằng soft-O như thế nào?

**Đáp án:** \(\tilde O(n)\), theo quy ước ẩn các lũy thừa logarit cố định theo \(n\).

### Câu 2

Một thuật toán có thời gian \(O(n^5 2^n)\). Có thể viết bằng O-star như thế nào?

**Đáp án:** \(O^*(2^n)\), vì \(n^5\) là một thừa số đa thức theo kích thước đầu vào.

### Câu 3

Có thể kết luận \(n^2=\tilde O(n)\) không?

**Đáp án:** Không. Thừa số \(n\) không phải polylogarit. Tỷ số \(n^2/n=n\) lớn hơn mọi \(\log^c n\) với \(c\) cố định khi \(n\) đủ lớn.

### Câu 4

Một thuật toán có thời gian \(\Theta(2^{n+\sqrt n})\). Có thể viết \(O^*(2^n)\) không?

**Đáp án:** Không. Thừa số \(2^{\sqrt n}\) không bị chặn bởi một đa thức theo \(n\), nên không thể ẩn trong O-star.

### Câu 5

Trong thuật toán tham số hóa, phát biểu \(O^*(2^k)\) thường cần làm rõ điều gì?

**Đáp án:** Cần xác định đa thức bị ẩn theo kích thước toàn bộ đầu vào \(N\), theo tham số \(k\), hay theo biến nào khác. Quy ước phổ biến là \(O(2^k N^c)\) với \(c\) cố định.

## Kết luận

Ký hiệu \(\tilde O\) và \(O^*\) giúp rút gọn biểu thức độ phức tạp bằng cách ẩn những lớp thừa số đã được xác định. Soft-O thường ẩn các lũy thừa logarit, còn O-star thường ẩn các thừa số đa thức theo kích thước đầu vào. Chúng hữu ích khi muốn tập trung vào phần tăng chính như bậc đa thức hoặc cơ số hàm mũ, nhưng không làm mất trách nhiệm nêu rõ tham số, loại tài nguyên và bảo đảm đang xét. Khi so sánh thuật toán hoặc đưa ra kết luận chặt chẽ, cần khai triển phần bị ẩn để biết chính xác thông tin nào đã được lược bỏ.
