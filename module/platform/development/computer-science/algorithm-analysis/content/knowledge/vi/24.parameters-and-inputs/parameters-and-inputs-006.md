# Tham số k tách biệt với kích thước đầu vào n

Khi phân tích một thuật toán, kích thước đầu vào \(n\) thường là đại lượng chính để mô tả tốc độ tăng của thời gian và bộ nhớ. Tuy nhiên, nhiều bài toán còn có một đại lượng đặc biệt \(k\) mô tả cấu trúc của thể hiện hoặc giới hạn của lời giải. Ví dụ, \(k\) có thể là số đỉnh cần chọn, số ngoại lệ được phép, số màu, số thành phần cần xóa hoặc độ rộng của một cấu trúc đồ thị.

Không nên gộp \(k\) vào \(n\) rồi bỏ qua vai trò riêng của nó. Hai thể hiện có cùng kích thước đầu vào \(n\) nhưng giá trị \(k\) khác nhau có thể có độ khó thực tế rất khác nhau. Ngược lại, một thuật toán có thể xử lý đầu vào rất lớn nếu tham số \(k\) nhỏ.

Phân tích tham số mô tả chi phí theo cả hai đại lượng. Một dạng quan trọng là:

\[
T(n,k)=f(k)\,n^c,
\]

trong đó \(f(k)\) phụ thuộc vào tham số, còn số mũ \(c\) là hằng số không phụ thuộc \(k\). Nếu có thuật toán với dạng này, bài toán được gọi là khả giải trong thời gian cố định theo tham số (fixed-parameter tractable, viết tắt FPT) đối với tham số \(k\).

Cần phân biệt dạng trên với một thuật toán có thời gian:

\[
T(n,k)=n^{g(k)}.
\]

Với mỗi giá trị \(k\) cố định, biểu thức thứ hai vẫn là đa thức theo \(n\), nhưng số mũ tăng theo \(k\). Nó thuộc dạng XP, không tự động là FPT. Sự khác biệt giữa hệ số chỉ phụ thuộc \(k\) và số mũ phụ thuộc \(k\) là trọng tâm của bài học.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng phân tích tiệm cận, cận dưới, phân tích xác suất và các mô hình độ khó. Ta sẽ xác định kích thước đầu vào, tách tham số cấu trúc, phân tích độ phức tạp kết hợp, so sánh FPT với XP, rồi áp dụng vào bài toán Vertex Cover và các ví dụ có tham số khác.

Sau bài học, bạn có thể:

- Phân biệt kích thước đầu vào \(n\) với tham số \(k\).
- Giải thích vì sao \(k\) vẫn là một phần của đầu vào nhưng được phân tích riêng.
- Viết độ phức tạp dưới dạng hàm của cả \(n\) và \(k\).
- Phân biệt thuật toán đa thức với mỗi \(k\) cố định, XP và FPT.
- Nhận diện khi số mũ của \(n\) phụ thuộc vào \(k\).
- Phân tích thuật toán nhánh cận cho Vertex Cover với thời gian \(O(2^k n)\).
- Hiểu vì sao vét cạn \(n^k\) thuộc XP nhưng chưa chứng minh FPT.
- Xác định một tham số phù hợp cho bài toán và dữ liệu.
- Kiểm tra ảnh hưởng của cách mã hóa tham số lên độ phức tạp.
- Phân tích bài toán có nhiều tham số và tránh nhầm tham số với kích thước mã hóa.

## 1. Kích thước đầu vào n là gì?

Kích thước đầu vào là lượng thông tin cần cung cấp để mô tả một thể hiện của bài toán. Trong lý thuyết độ phức tạp, ký hiệu chuẩn là:

\[
n=|x|,
\]

với \(x\) là chuỗi mã hóa đầu vào. Nếu đầu vào là một mảng, \(n\) thường tỷ lệ với số phần tử cộng kích thước mã hóa các phần tử. Nếu đầu vào là đồ thị, kích thước phụ thuộc số đỉnh, số cạnh và cách biểu diễn.

Kích thước đầu vào không nhất thiết bằng giá trị số học lớn nhất xuất hiện trong dữ liệu. Một số nguyên \(M\) được viết ở hệ nhị phân cần \(\Theta(\log M)\) bit. Nếu thuật toán chạy \(O(M)\), chi phí đó có thể là hàm mũ theo độ dài mã hóa của \(M\).

### Ví dụ với đồ thị

Cho đồ thị \(G=(V,E)\), có thể dùng:

- \(V\): số đỉnh.
- \(E\): số cạnh.
- \(n\): độ dài mã hóa của toàn bộ đồ thị và các tham số đi kèm.

Với danh sách kề, \(n\) thường có quan hệ đa thức với \(V+E\). Với ma trận kề, phần biểu diễn đồ thị có kích thước \(\Theta(V^2)\). Vì vậy, khi viết cận theo \(n\), phải nói rõ mô hình biểu diễn đang dùng hoặc dùng một quan hệ tương đương phù hợp.

### Ví dụ với chuỗi

Với chuỗi ký tự dài \(n\), nếu \(k\) là số vị trí được phép thay đổi, thì:

- \(n\) mô tả toàn bộ chuỗi đầu vào.
- \(k\) mô tả giới hạn biến đổi.
- Hai chuỗi cùng độ dài \(n\) có thể có giới hạn \(k\) khác nhau.

\(k\) không thay thế \(n\). Nó là thông tin bổ sung giúp phân tích các thể hiện có cấu trúc đặc biệt.

## 2. Tham số k mô tả điều gì?

Một tham số là một số nguyên không âm gắn với thể hiện bài toán, dùng để đo một đặc điểm mà ta muốn khai thác trong phân tích hoặc thuật toán.

Ví dụ:

| Bài toán | Kích thước đầu vào | Tham số có thể chọn |
|---|---|---|
| Vertex Cover | Đồ thị \(G\) | Số đỉnh tối đa \(k\) trong phủ đỉnh |
| CLIQUE | Đồ thị \(G\) | Kích thước clique cần tìm \(k\) |
| Tìm đường đi đơn | Đồ thị \(G\) | Số cạnh tối đa của đường đi \(k\) |
| Sửa chuỗi | Hai chuỗi đầu vào | Số phép sửa được phép \(k\) |
| Tập con có tổng | Danh sách số | Số phần tử được chọn \(k\) |
| Xóa đỉnh để đạt thuộc tính | Đồ thị \(G\) | Số đỉnh được phép xóa \(k\) |

Một tham số tốt thường nhỏ trên các thể hiện mà ta muốn xử lý hiệu quả, hoặc có ý nghĩa cấu trúc rõ ràng. Chẳng hạn, một đồ thị có hàng triệu đỉnh nhưng chỉ cần xóa vài đỉnh để trở thành rừng có thể có tham số nhỏ dù đầu vào lớn.

### Tham số không nhất thiết là một phần tử riêng biệt

Có lúc \(k\) được ghi trực tiếp trong đầu vào, như “tìm clique kích thước ít nhất \(k\)”. Có lúc \(k\) được tính từ cấu trúc đầu vào, như số đỉnh của một tập phủ đã cho hoặc độ rộng của một phân rã. Trong cả hai trường hợp, ta phải định nghĩa rõ hàm tham số:

\[
\kappa(x)=k.
\]

Một bài toán tham số hóa gồm các thể hiện \(x\) cùng giá trị tham số \(\kappa(x)\). Cùng một bài toán gốc có thể có nhiều cách tham số hóa khác nhau.

### Một bài toán có thể có nhiều tham số hợp lý

Với bài toán đồ thị, ta có thể chọn số đỉnh, số cạnh, kích thước nghiệm, độ rộng cây, số đỉnh cần xóa hoặc số thành phần liên thông làm tham số. Mỗi lựa chọn có thể dẫn đến một thuật toán và một phân loại độ phức tạp khác nhau.

Không có một tham số “đúng duy nhất” cho mọi mục tiêu. Ta chọn tham số theo cấu trúc của bài toán, nguồn dữ liệu và loại bảo đảm cần đạt.

## 3. Phân tích theo n và k cùng lúc

Khi \(k\) được tách riêng, thời gian chạy nên được biểu diễn thành hàm hai biến:

\[
T=T(n,k).
\]

Một phân tích chỉ viết \(O(n^k)\) hoặc chỉ viết \(O(n^3)\) có thể che mất mối quan hệ giữa kích thước và tham số.

Ví dụ:

\[
T(n,k)=O(n^2+k^3)
\]

cho biết chi phí có hai thành phần, một thành phần phụ thuộc kích thước và một thành phần phụ thuộc tham số.

Một dạng khác:

\[
T(n,k)=O(2^k n)
\]

cho thấy khi \(k\) cố định, thuật toán tăng tuyến tính theo \(n\), nhưng hệ số tăng theo hàm mũ của \(k\).

### Không gộp hai đại lượng thành một biến nếu điều đó làm mất thông tin

Giả sử ta đặt \(N=n+k\) rồi viết một cận chỉ theo \(N\). Cách viết này có thể đúng nhưng không cho biết thuật toán phản ứng thế nào khi \(n\) rất lớn và \(k\) nhỏ.

Ví dụ, \(O(2^k n)\) có thể rất hữu ích với \(n=10^7\) và \(k=10\), trong khi một cận thô theo \(N\) không thể hiện rõ lợi thế đó.

### Hai cách khảo sát

Ta có thể xem:

1. **Giữ k cố định, tăng n:** khảo sát thuật toán trên các đầu vào lớn nhưng có cấu trúc được giới hạn.
2. **Tăng cả n và k:** khảo sát cách chi phí thay đổi khi cấu trúc khó hơn.

Phân tích tham số không bỏ qua trường hợp \(k\) lớn. Nó làm rõ chi phí tăng theo \(k\) để người dùng đánh giá xem tham số thực tế có đủ nhỏ hay không.

## 4. Đa thức với k cố định chưa đủ để là FPT

Giả sử một thuật toán có thời gian:

\[
T(n,k)=O(n^k).
\]

Nếu chọn một giá trị \(k=3\) cố định, thời gian là \(O(n^3)\). Nếu \(k=5\) cố định, thời gian là \(O(n^5)\). Với mọi giá trị \(k\) cố định, thuật toán chạy đa thức theo \(n\).

Tuy nhiên, số mũ của \(n\) thay đổi theo \(k\). Khi \(k\) tăng, bậc đa thức cũng tăng. Vì vậy, không tồn tại một số mũ chung \(c\) độc lập với \(k\) trong biểu thức này.

Đây là điểm khác biệt giữa:

\[
n^{g(k)}
\]

và:

\[
f(k)n^c.
\]

Trong biểu thức thứ nhất, tham số kiểm soát số mũ. Trong biểu thức thứ hai, tham số chỉ ảnh hưởng hệ số nhân.

### Ví dụ số

Xét \(n=1000\):

- Với \(k=2\), \(n^k=10^6\).
- Với \(k=4\), \(n^k=10^{12}\).
- Với \(k=6\), \(n^k=10^{18}\).

Một thay đổi nhỏ của \(k\) làm chi phí tăng rất nhanh. Trong khi đó, một thuật toán \(2^k n^2\) với cùng \(n\) có thể có chi phí thấp hơn nhiều khi \(k\) nhỏ.

### Kết luận cần giữ chính xác

Một thuật toán chạy đa thức theo \(n\) cho từng \(k\) cố định chưa chắc là FPT. Ta cần một cận có số mũ của \(n\) độc lập với \(k\).

## 5. Lớp FPT: thời gian cố định theo tham số

Một bài toán tham số hóa thuộc lớp **FPT** đối với tham số \(k\) nếu tồn tại thuật toán chạy trong thời gian:

\[
\boxed{
T(n,k)=f(k)\,n^c
}
\]

với:

- \(f\) là một hàm chỉ phụ thuộc \(k\).
- \(c\) là hằng số không phụ thuộc \(k\).
- \(n\) là kích thước đầu vào.

Hàm \(f(k)\) có thể là đa thức, hàm mũ, giai thừa hoặc một hàm tăng nhanh hơn. Điều kiện cốt lõi là toàn bộ sự phụ thuộc phức tạp vào \(k\) được gom vào \(f(k)\), còn số mũ của \(n\) giữ cố định.

### Ví dụ các dạng FPT

Các thời gian sau đều có dạng FPT theo \(k\):

\[
O(2^k n),\quad
O(k^3 n^2),\quad
O(k!n),\quad
O(2^{2^k}n^4).
\]

Một số hàm \(f(k)\) trong các ví dụ này tăng rất nhanh. Do đó, FPT là phân loại lý thuyết; một thuật toán FPT chưa chắc thực tế với giá trị \(k\) lớn.

### Vì sao số mũ phải độc lập với k?

Nếu số mũ tăng theo \(k\), một tham số lớn có thể làm cho chi phí phụ thuộc vào kích thước \(n\) tăng quá nhanh. FPT bảo đảm rằng khi \(k\) được giữ nhỏ, phần tăng theo \(n\) luôn bị chặn bởi cùng một đa thức.

Ví dụ, \(O(2^k n^3)\) có số mũ \(3\) không đổi. Với mọi \(k\) cố định, chi phí tăng theo \(n^3\), và sự thay đổi giữa các giá trị \(k\) chỉ nằm trong hệ số \(2^k\).

### FPT không đồng nghĩa với thời gian đa thức tổng quát

Nếu \(k\) có thể tăng theo \(n\), \(f(k)\) có thể là hàm mũ theo \(n\). Vì vậy, một thuật toán FPT không nhất thiết là thuật toán đa thức theo toàn bộ đầu vào khi tham số không bị giới hạn.

FPT nói rằng độ khó theo kích thước được kiểm soát bởi một đa thức có số mũ cố định, còn phần phụ thuộc tham số được biểu diễn tách riêng.

## 6. Lớp XP: đa thức khi tham số cố định

Một bài toán thuộc lớp **XP** đối với tham số \(k\) nếu tồn tại thuật toán chạy trong thời gian:

\[
\boxed{
T(n,k)=n^{g(k)}\cdot f(k)
}
\]

với \(g\) và \(f\) là các hàm chỉ phụ thuộc tham số. Có thể viết dạng đơn giản thường gặp là \(n^{O(g(k))}\).

Với mỗi \(k\) cố định, số mũ là hằng số, nên thời gian là đa thức theo \(n\). Nhưng số mũ có thể tăng khi \(k\) tăng.

FPT là lớp mạnh hơn XP:

\[
\boxed{FPT\subseteq XP.}
\]

Lý do: nếu thời gian là \(f(k)n^c\) với \(c\) cố định, đây cũng là một dạng XP với số mũ không phụ thuộc tham số.

### Ví dụ thuật toán XP

Một thuật toán thử tất cả tập con có đúng \(k\) phần tử trong tập gồm \(n\) phần tử có số ứng viên:

\[
\binom nk\leq n^k.
\]

Nếu kiểm tra mỗi tập con mất thời gian đa thức, tổng thời gian có dạng \(n^{O(k)}\). Đây là XP theo \(k\).

### Không được kết luận bài toán không thuộc FPT

Một thuật toán \(n^k\) chỉ chứng minh rằng ta có một thuật toán XP. Nó không chứng minh bài toán không có một thuật toán khác dạng \(f(k)n^c\). Muốn chứng minh một bài toán không thuộc FPT, thường cần các công cụ độ phức tạp tham số sâu hơn và một giả thiết phân lớp thích hợp.

## 7. Ví dụ FPT: Vertex Cover

Cho đồ thị vô hướng \(G=(V,E)\) và số nguyên \(k\). Bài toán Vertex Cover hỏi liệu có tập đỉnh \(C\subseteq V\) sao cho:

\[
|C|\leq k
\]

và mỗi cạnh có ít nhất một đầu mút thuộc \(C\) hay không.

Tham số \(k\) là kích thước phủ đỉnh tối đa cần tìm. Đầu vào còn chứa toàn bộ đồ thị; gọi \(n\) là kích thước mã hóa đồ thị.

### Quan sát cấu trúc

Nếu một cạnh \((u,v)\) chưa được phủ, mọi vertex cover hợp lệ phải chọn ít nhất một trong hai đỉnh \(u\) hoặc \(v\). Không thể bỏ qua cả hai vì khi đó cạnh vẫn không được phủ.

Ta có thể phân nhánh:

- Nhánh 1: chọn \(u\) vào phủ, giảm ngân sách còn \(k-1\).
- Nhánh 2: chọn \(v\) vào phủ, giảm ngân sách còn \(k-1\).

Mỗi bước giảm tham số đi một đơn vị.

### Thuật toán

~~~text
VERTEX-COVER(G, k):
    if E is empty:
        return YES

    if k == 0:
        return NO

    choose any edge (u, v) in E

    G1 = G after deleting u and all incident edges
    G2 = G after deleting v and all incident edges

    return VERTEX-COVER(G1, k - 1)
           OR VERTEX-COVER(G2, k - 1)
~~~

Trong triển khai, ta có thể duy trì đồ thị còn lại bằng danh sách cạnh hoặc một cấu trúc dữ liệu thích hợp để tránh sao chép toàn bộ đồ thị ở mỗi nút.

### Chứng minh đúng đắn

Ta chứng minh bằng quy nạp theo \(k\).

**Trường hợp cơ sở:**

- Nếu không còn cạnh, tập đỉnh đã chọn phủ mọi cạnh, nên trả lời YES là đúng.
- Nếu vẫn còn cạnh nhưng \(k=0\), không thể chọn thêm đỉnh nào để phủ cạnh đó, nên trả lời NO là đúng.

**Bước quy nạp:**

Chọn một cạnh chưa được phủ \((u,v)\). Mọi vertex cover hợp lệ phải chứa \(u\) hoặc \(v\).

- Nếu có một vertex cover chứa \(u\), sau khi chọn \(u\), phần còn lại là vertex cover của đồ thị đã xóa \(u\), với ngân sách \(k-1\).
- Tương tự, nếu có một vertex cover chứa \(v\), phần còn lại là vertex cover của đồ thị đã xóa \(v\), với ngân sách \(k-1\).

Vì thuật toán xét cả hai khả năng và mỗi nhánh giải bài toán con tương ứng, thuật toán trả lời YES khi và chỉ khi tồn tại vertex cover kích thước không quá \(k\).

### Phân tích thời gian

Ở mỗi bước, tham số giảm một. Cây đệ quy có nhiều nhất:

\[
1+2+2^2+\cdots+2^k=O(2^k)
\]

nút.

Nếu mỗi nút thực hiện công việc đa thức theo kích thước đầu vào, chẳng hạn \(O(n)\) với cấu trúc dữ liệu phù hợp, tổng thời gian là:

\[
\boxed{T(n,k)=O(2^k n).}
\]

Số mũ của \(n\) là \(1\), không phụ thuộc \(k\). Vì vậy Vertex Cover thuộc FPT theo tham số kích thước phủ đỉnh \(k\).

### Ý nghĩa thực tế

Đồ thị có thể rất lớn, nhưng nếu chỉ cần một vertex cover nhỏ thì thuật toán có thể hữu ích. Khi \(k\) tăng, cây nhánh tăng theo hàm mũ; vì vậy phải theo dõi giá trị \(k\) thực tế và hằng số của triển khai.

## 8. Ví dụ XP: tìm clique kích thước k bằng vét cạn

Bài toán CLIQUE nhận đồ thị \(G=(V,E)\) và số nguyên \(k\), hỏi có tập \(k\) đỉnh mà mọi cặp đều kề nhau hay không.

Một cách trực tiếp là liệt kê mọi tập con kích thước \(k\) rồi kiểm tra từng tập.

Số tập con là:

\[
\binom nk.
\]

Với mỗi tập, ta kiểm tra tối đa:

\[
\binom k2=O(k^2)
\]

cặp đỉnh. Tổng thời gian có dạng:

\[
O\left(\binom nk k^2\right)
\subseteq O(n^k k^2).
\]

Với \(k\) cố định, đây là đa thức theo \(n\). Nhưng số mũ của \(n\) phụ thuộc \(k\), nên cận này thuộc XP.

### Ví dụ số

Nếu \(n=1000\):

- \(k=2\): số cặp cần xem xét xấp xỉ nửa triệu.
- \(k=5\): số tập con tăng lên hàng nghìn tỷ ở quy mô lớn.
- \(k=10\): số ứng viên còn tăng mạnh hơn.

Đây chỉ là cách vét cạn. Nó không chứng minh CLIQUE không thuộc FPT; nó chỉ cho ta một thuật toán XP đơn giản theo tham số \(k\).

### So sánh với Vertex Cover

Cả hai bài toán đều dùng đồ thị và tham số kích thước nghiệm, nhưng cấu trúc phân nhánh có thể khác nhau. Với Vertex Cover, một cạnh chưa phủ buộc nghiệm phải chọn một trong hai đầu mút, tạo cây nhánh có độ sâu \(k\) và hệ số nhánh \(2\). Với CLIQUE, việc liệt kê mọi tập con kích thước \(k\) tạo số ứng viên khoảng \(n^k\).

Bài học không phải mọi bài toán đồ thị đều có thuật toán FPT đơn giản. Ta phải tìm một cấu trúc buộc lựa chọn để chuyển phần phụ thuộc \(k\) ra ngoài số mũ của \(n\).

## 9. Tham số hóa một bài toán: chọn k như thế nào?

Để phân tích tham số, cần chọn một đại lượng phản ánh phần khó đặc biệt của bài toán.

Một số lựa chọn thường gặp:

- **Kích thước nghiệm:** số đỉnh trong phủ đỉnh, số cạnh trong đường đi, số phần tử được chọn.
- **Số ngoại lệ:** số phần tử được phép sai, số phép sửa tối đa, số đỉnh cần xóa.
- **Độ rộng cấu trúc:** treewidth, pathwidth hoặc một độ rộng phân rã khác.
- **Số nhóm hoặc màu:** số màu, số loại tài nguyên hoặc số lớp phân hoạch.
- **Số chiều:** số thuộc tính hoặc số chiều trong một bài toán hình học.
- **Số truy vấn hoặc ngân sách:** số lần được phép hỏi, số thao tác sửa hoặc số bước tìm kiếm.

### Một tham số hữu ích có hai đặc điểm

Thứ nhất, nó nhỏ trên các thể hiện quan trọng. Thứ hai, thuật toán có thể khai thác giá trị nhỏ đó để giảm số lựa chọn hoặc đơn giản hóa cấu trúc.

Một tham số có thể được tính dễ dàng nhưng không hữu ích nếu nó luôn tăng cùng kích thước đầu vào. Ví dụ, đặt \(k=n\) trong mọi thể hiện không tách được một lớp trường hợp đặc biệt nào.

### Tham số cấu trúc và tham số mục tiêu

- Tham số mục tiêu thường được ghi trong câu hỏi, như “có nghiệm kích thước không quá \(k\) không?”.
- Tham số cấu trúc được suy ra từ đầu vào, như treewidth của đồ thị.

Một thuật toán có thể FPT theo tham số cấu trúc nhưng không rõ ràng FPT theo tham số mục tiêu, hoặc ngược lại. Phải ghi chính xác thuật toán đang được phân tích theo tham số nào.

## 10. Tham số k và cách mã hóa số nguyên

Một điểm dễ nhầm là giá trị của \(k\) và số bit dùng để mã hóa \(k\) là hai đại lượng khác nhau.

Nếu \(k\) được mã hóa nhị phân, độ dài mã hóa của nó là:

\[
\Theta(\log(k+1)).
\]

Một vòng lặp chạy \(k\) lần có thời gian \(O(k)\), không phải \(O(\log k)\). Khi \(k\) có thể rất lớn so với độ dài mã hóa, thuật toán tuyến tính theo giá trị \(k\) có thể là giả đa thức theo tham số đầu vào.

### Ví dụ

Đầu vào chứa số \(K=2^{40}\) ở dạng nhị phân chỉ cần khoảng 41 bit. Một thuật toán lặp \(K\) lần có thể cần hơn một nghìn tỷ bước dù phần mã hóa của \(K\) rất ngắn.

Vì vậy, khi phân tích:

- Dùng \(n\) cho độ dài mã hóa toàn bộ đầu vào.
- Dùng \(k\) cho giá trị tham số theo định nghĩa bài toán.
- Ghi rõ \(k\) được giới hạn bởi cấu trúc nào, nếu có.
- Không thay \(k\) bằng \(\log k\) nếu thuật toán thực hiện \(k\) thao tác.

### Trường hợp k bị chặn bởi n

Trong nhiều bài toán đồ thị, \(k\leq |V|\), và số đỉnh được mã hóa trong đầu vào. Khi đó \(k\) không thể lớn tùy ý so với kích thước đầu vào. Tuy nhiên, phân tích tham số vẫn hữu ích vì thuật toán có thể rất nhanh khi \(k\) nhỏ so với \(n\).

## 11. Nhiều tham số cùng lúc

Một bài toán có thể có nhiều đại lượng cấu trúc:

\[
k_1,k_2,\ldots,k_r.
\]

Ta có thể phân tích:

\[
T(n,k_1,\ldots,k_r)
=
f(k_1,\ldots,k_r)n^c.
\]

Ví dụ, một thuật toán có thể phụ thuộc vào kích thước nghiệm \(k\) và số màu \(q\), hoặc treewidth \(w\) và số đỉnh đặc biệt \(r\).

### Gộp tham số

Nếu số tham số cố định, ta có thể định nghĩa một tham số tổng hợp:

\[
K=k_1+k_2+\cdots+k_r
\]

hoặc một hàm khác phù hợp. Nhưng việc gộp có thể làm mất thông tin về tham số nào thực sự gây chi phí.

### Phân tích theo từng tham số

Một thuật toán có thể chạy:

\[
O(2^{k_1}n^3)
\]

và không phụ thuộc \(k_2\), hoặc:

\[
O(2^{k_1k_2}n)
\]

với tương tác giữa hai tham số. Cần giữ đúng hàm phụ thuộc để đánh giá dữ liệu thực tế.

### Tham số tổng hợp không phải lúc nào cũng tốt

Nếu \(k_1\) nhỏ nhưng \(k_2\) lớn, tổng \(K\) có thể lớn và che khuất lợi thế của \(k_1\). Có lúc phân tích đa tham số cho bức tranh chính xác hơn một tham số duy nhất.

## 12. Bộ nhớ cũng cần phân tích theo tham số

Thời gian không phải tài nguyên duy nhất. Một thuật toán có thể chạy FPT nhưng dùng bộ nhớ phụ thuộc mạnh vào \(k\).

Ví dụ:

\[
T(n,k)=O(2^k n),
\qquad
S(n,k)=O(2^k+k n).
\]

Khi đó thuật toán có thời gian FPT theo \(k\), nhưng bộ nhớ cũng tăng theo hàm \(2^k\). Nếu bộ nhớ là giới hạn thực tế, giá trị \(k\) có thể trở thành nút thắt trước thời gian.

Đối với thuật toán nhánh đệ quy Vertex Cover, nếu triển khai duyệt sâu (depth-first), ta chỉ cần lưu một nhánh hiện tại và trạng thái đồ thị có thể được cập nhật/hoàn tác. Bộ nhớ phụ có thể được giữ đa thức theo \(n\) và \(k\), thay vì lưu toàn bộ cây đệ quy.

### Phân biệt bộ nhớ cây tìm kiếm và độ sâu đệ quy

- Duyệt toàn bộ cây theo chiều rộng có thể phải lưu nhiều nút.
- Duyệt sâu chỉ giữ đường đi hiện tại và các trạng thái cần hoàn tác.
- Cả hai có cùng số nút được xét trong cận thời gian nhưng bộ nhớ khác nhau.

Khi công bố một thuật toán FPT, hãy báo cáo riêng thời gian và bộ nhớ theo \(n,k\).

## 13. Kernelization: rút gọn đầu vào theo tham số

Một kỹ thuật quan trọng trong phân tích tham số là **kernelization**. Ý tưởng là biến thể hiện \((x,k)\) thành một thể hiện tương đương nhỏ hơn \((x',k')\), sao cho:

- Câu trả lời YES/NO được giữ nguyên.
- Thời gian rút gọn là đa thức theo kích thước đầu vào.
- Kích thước thể hiện mới bị chặn bởi một hàm chỉ phụ thuộc tham số ban đầu.

Nếu tồn tại kernel có kích thước \(g(k)\), ta có thể giải thể hiện nhỏ sau khi rút gọn. Kernel có kích thước đa thức theo \(k\) được gọi là kernel đa thức.

### Trực giác với Vertex Cover

Nếu một đỉnh có bậc lớn hơn \(k\), mọi vertex cover kích thước không quá \(k\) phải chứa đỉnh đó. Nếu không chọn đỉnh này, ta phải chọn tất cả các láng giềng của nó, nhiều hơn ngân sách \(k\).

Ta có thể áp dụng quy tắc:

1. Tìm đỉnh \(v\) có \(\deg(v)>k\).
2. Chọn \(v\) vào phủ.
3. Xóa \(v\) và các cạnh kề với nó.
4. Giảm \(k\) đi một.
5. Lặp lại cho đến khi không còn đỉnh như vậy hoặc ngân sách âm.

Đây là một quy tắc rút gọn đúng cho Vertex Cover. Nó minh họa cách tham số tạo ra giới hạn cấu trúc. Kernelization đầy đủ cho Vertex Cover còn có các quy tắc khác và có thể tạo kernel với số đỉnh bị chặn bởi một hàm tuyến tính theo \(k\).

### Kernel không đồng nghĩa với thuật toán đa thức tổng quát

Nếu kernel có kích thước \(O(k^2)\), ta vẫn phải giải bài toán trên kernel. Nếu thuật toán giải kernel mất thời gian mũ theo \(k\), tổng thời gian vẫn có thể là FPT, nhưng không nhất thiết là đa thức khi \(k\) tăng theo \(n\).

## 14. Đọc đúng các cận thời gian có tham số

Khi thấy một biểu thức, hãy xác định tham số xuất hiện ở đâu.

| Dạng thời gian | Diễn giải | Phân loại theo k |
|---|---|---|
| \(O(n^3+k^4)\) | Tổng hai đa thức riêng | FPT |
| \(O(2^k n^2)\) | Hàm mũ theo k, đa thức cố định theo n | FPT |
| \(O(k!n)\) | Giai thừa theo k, đa thức cố định theo n | FPT |
| \(O(n^k)\) | Số mũ của n phụ thuộc k | XP |
| \(O(n^{k}+2^k n)\) | Có thành phần \(n^k\) | XP theo cận đã cho |
| \(O(2^n)\) | Không thể suy ra FPT theo k nếu không có quan hệ khác | Cần phân tích thêm |

Một biểu thức có thể được viết theo nhiều cách tương đương. Ví dụ \(O(n^2+k^3)\) được chặn bởi \(O((k^3+1)n^2)\) với \(n\geq1\), nên có dạng FPT. Nhưng không phải mọi tổng hoặc tích đều có thể chuyển thành FPT; thành phần \(n^k\) vẫn giữ số mũ phụ thuộc tham số.

### Cận là cận trên của thuật toán cụ thể

Nếu ta tìm được thuật toán chạy \(O(n^k)\), điều đó không chứng minh bài toán không có thuật toán FPT. Nó chỉ mô tả thuật toán đã xây dựng. Phân loại độ phức tạp của bài toán thường đòi hỏi tồn tại hoặc không tồn tại một thuật toán thuộc một lớp, không chỉ nhìn một thuật toán duy nhất.

## 15. Quy trình phân tích một bài toán có tham số

Khi thiết kế hoặc đánh giá thuật toán, hãy làm theo trình tự:

1. **Xác định đầu vào:** mô tả đầy đủ thể hiện và cách mã hóa.
2. **Định nghĩa n:** dùng độ dài mã hóa hoặc một đại lượng kích thước tương đương đã nêu rõ.
3. **Định nghĩa k:** ghi chính xác tham số được đo từ đầu vào hoặc yêu cầu.
4. **Kiểm tra miền giá trị:** xác định \(k\) có bị chặn bởi \(n\) hay không.
5. **Mô tả thuật toán:** nêu các bước xử lý và chỗ thuật toán khai thác tham số.
6. **Lập truy hồi hoặc đếm trạng thái:** xác định số nhánh, số trạng thái hoặc số lựa chọn theo \(k\).
7. **Đếm công việc mỗi trạng thái:** biểu diễn chi phí theo \(n\) và \(k\).
8. **Rút gọn biểu thức:** đưa về \(f(k)n^c\), \(n^{g(k)}\) hoặc một dạng khác.
9. **Phân loại:** xác định cận đã chứng minh là FPT, XP hay một dạng khác.
10. **Phân tích bộ nhớ:** tính riêng bộ nhớ theo \(n,k\).
11. **Kiểm tra cách mã hóa:** bảo đảm các thao tác theo giá trị số không bị nhầm với chi phí theo số bit.
12. **Diễn giải thực tế:** đánh giá giá trị \(k\) mà dữ liệu ứng dụng thường gặp.

### Mẫu trình bày

“Gọi \(n\) là độ dài mã hóa của thể hiện và \(k\) là tham số kích thước nghiệm. Thuật toán tạo nhiều nhất \(2^k\) trạng thái. Mỗi trạng thái xử lý dữ liệu trong \(O(n)\) thời gian. Do đó:

\[
T(n,k)=O(2^k n).
\]

Số mũ của \(n\) là hằng số độc lập với \(k\), nên thuật toán là FPT theo tham số \(k\).”

## 16. Những lỗi thường gặp

**Gộp k vào n.** Viết một cận duy nhất có thể che khuất lợi thế của trường hợp tham số nhỏ. Hãy biểu diễn \(T(n,k)\) khi tham số có vai trò riêng.

**Gọi mọi thuật toán đa thức khi k cố định là FPT.** Cận \(n^k\) là XP; số mũ vẫn phụ thuộc \(k\).

**Cho rằng FPT nghĩa là thời gian đa thức với mọi k.** Hàm \(f(k)\) có thể tăng theo hàm mũ hoặc nhanh hơn. FPT tách phần phụ thuộc tham số khỏi số mũ của kích thước.

**Bỏ qua độ dài mã hóa của k.** Giá trị \(k\) có thể lớn hơn rất nhiều so với số bit biểu diễn nó. Một vòng lặp \(k\) bước không phải là đa thức theo \(\log k\).

**Không định nghĩa tham số.** Cần nói rõ \(k\) là kích thước nghiệm, số ngoại lệ, treewidth hay một đại lượng nào khác.

**Dùng một tham số không phản ánh cấu trúc khó.** Nếu tham số luôn lớn gần bằng \(n\), việc phân tích theo nó có thể không đem lại lợi ích thực tế.

**Chỉ phân tích thời gian.** Một thuật toán có thể có bộ nhớ tăng theo \(2^k\) dù thời gian được biểu diễn gọn. Cần báo cáo riêng cả hai.

**Kết luận bài toán không FPT từ thuật toán XP.** Một thuật toán \(n^k\) không loại trừ sự tồn tại của thuật toán khác dạng \(f(k)n^c\).

**Bỏ qua chi phí mỗi trạng thái.** Đếm số nút của cây tìm kiếm chưa đủ; phải nhân với chi phí xử lý tại mỗi nút.

**Không theo dõi trường hợp biên.** Khi \(k=0\), \(k>n\), đồ thị rỗng hoặc tham số vượt ngân sách, thuật toán phải có cách xử lý đúng.

**Nhầm tham số đầu vào với tham số cấu trúc.** Một giá trị ghi trong đầu vào và một đại lượng suy ra từ cấu trúc có thể có cách tính và chi phí khác nhau.

## 17. Bài tập tự kiểm tra

### Bài 1 — Phân biệt n và k

Trong bài toán Vertex Cover, \(n\) và \(k\) biểu diễn điều gì?

**Đáp án:** \(n\) biểu diễn kích thước mã hóa của đồ thị và dữ liệu đầu vào; \(k\) là giới hạn số đỉnh được phép chọn trong vertex cover.

### Bài 2 — Dạng FPT

Một thuật toán có thời gian \(O(3^k n^4)\). Nó có dạng FPT theo tham số nào?

**Đáp án:** FPT theo \(k\), vì \(3^k\) chỉ phụ thuộc \(k\) và số mũ \(4\) của \(n\) là hằng số.

### Bài 3 — Dạng XP

Một thuật toán có thời gian \(O(n^{k+2})\). Vì sao đây là dạng XP?

**Đáp án:** Với mỗi \(k\) cố định, thời gian là đa thức theo \(n\), nhưng số mũ \(k+2\) phụ thuộc tham số.

### Bài 4 — FPT hay XP?

Cận \(O(k^2n^3+2^k n)\) có phải dạng FPT không?

**Đáp án:** Có. Có thể gom các hệ số phụ thuộc \(k\) vào \(f(k)=k^2+2^k\) và dùng số mũ cố định của \(n\), chẳng hạn \(c=3\).

### Bài 5 — Cây nhánh Vertex Cover

Một thuật toán có hai nhánh ở mỗi mức và độ sâu không quá \(k\). Số nút tối đa theo bậc tiệm cận là bao nhiêu?

**Đáp án:** \(O(2^k)\), vì tổng số nút là \(1+2+\cdots+2^k\).

### Bài 6 — Phân tích thời gian

Nếu mỗi nút của cây nhánh Vertex Cover xử lý trong \(O(n)\), tổng thời gian là bao nhiêu?

**Đáp án:** \(O(2^k n)\), là FPT theo \(k\).

### Bài 7 — Vét cạn tập con

Liệt kê mọi tập con kích thước \(k\) trong \(n\) phần tử có số ứng viên không vượt quá biểu thức nào?

**Đáp án:**

\[
\binom nk\leq n^k.
\]

Đây là thành phần dẫn đến cận XP khi số mũ phụ thuộc \(k\).

### Bài 8 — Tham số có mã hóa nhị phân

Giá trị \(K=2^{30}\) được mã hóa bằng khoảng bao nhiêu bit? Thuật toán lặp \(K\) lần có thể xem là tuyến tính theo độ dài mã hóa không?

**Đáp án:** Cần khoảng 31 bit. Lặp \(K\) lần là tuyến tính theo giá trị \(K\), không phải theo số bit \(\Theta(\log K)\).

### Bài 9 — Nhiều tham số

Một thuật toán chạy \(O(2^{k_1+k_2}n^2)\). Nếu gộp \(K=k_1+k_2\), dạng thời gian là gì?

**Đáp án:** \(O(2^K n^2)\), là FPT theo tham số tổng hợp \(K\).

### Bài 10 — Bộ nhớ

Một thuật toán dùng \(O(2^k n)\) thời gian và \(O(k+n)\) bộ nhớ phụ. Có thể gọi nó là FPT về thời gian và bộ nhớ theo \(k\) không?

**Đáp án:** Có. Cả hai cận đều có dạng một hàm của \(k\) nhân với một đa thức có số mũ cố định theo \(n\).

### Bài 11 — Cận thuật toán không phải cận bài toán

Ta đã tìm được thuật toán XP cho một bài toán. Điều đó có chứng minh bài toán không thuộc FPT không?

**Đáp án:** Không. Nó chỉ chứng minh tồn tại thuật toán XP. Có thể còn một thuật toán FPT khác.

### Bài 12 — Chọn tham số

Một đồ thị rất lớn nhưng có vertex cover kích thước nhỏ. Vì sao tham số \(k\) có thể hữu ích?

**Đáp án:** Thuật toán FPT theo \(k\) có thể xử lý phần phụ thuộc tham số bằng một hàm \(f(k)\), trong khi số mũ của kích thước đồ thị vẫn cố định.

## 18. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách tách tham số \(k\) khỏi kích thước đầu vào \(n\) khi có thể:

- Định nghĩa \(n\) theo độ dài mã hóa của thể hiện.
- Xác định rõ tham số \(k\) và ý nghĩa cấu trúc của nó.
- Biểu diễn chi phí bằng hàm hai biến \(T(n,k)\).
- Giải thích sự khác biệt giữa \(n^{g(k)}\) và \(f(k)n^c\).
- Phát biểu lớp FPT và XP.
- Chứng minh thuật toán Vertex Cover nhánh có thời gian \(O(2^k n)\).
- Giải thích vì sao vét cạn clique kích thước \(k\) cho cận XP.
- Không suy ra bài toán không FPT chỉ từ một thuật toán XP.
- Phân biệt giá trị số \(k\) với độ dài bit mã hóa \(k\).
- Phân tích nhiều tham số và bộ nhớ theo tham số.
- Nhận diện vai trò của kernelization trong việc rút gọn thể hiện.

Phân tích tham số giữ riêng hai câu hỏi: đầu vào lớn đến đâu và cấu trúc đặc biệt của nó được đo bằng \(k\) như thế nào. Cận FPT có dạng \(f(k)n^c\), với số mũ của kích thước không phụ thuộc tham số; cận XP cho phép số mũ phụ thuộc \(k\). Khi đọc hoặc thiết kế thuật toán, hãy định nghĩa rõ \(n\), \(k\), cách mã hóa và chi phí mỗi trạng thái trước khi kết luận.