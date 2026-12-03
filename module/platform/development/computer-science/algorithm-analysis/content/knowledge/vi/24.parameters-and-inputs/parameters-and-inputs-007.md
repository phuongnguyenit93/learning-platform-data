# FPT với chi phí \(f(k)\cdot n^c\) và điều kiện số mũ không phụ thuộc \(k\)

Khi một bài toán khó phụ thuộc vào một đại lượng nhỏ như số đỉnh cần chọn, số lỗi được phép hoặc kích thước nghiệm, ta có thể phân tích thời gian chạy theo đại lượng đó thay vì chỉ theo tổng kích thước đầu vào. **Fixed-parameter tractable (FPT)** mô tả những bài toán có thuật toán chạy trong thời gian \(f(k)\cdot n^c\), trong đó \(k\) là tham số, \(f\) là một hàm chỉ phụ thuộc vào \(k\), còn số mũ \(c\) là hằng số không phụ thuộc \(k\).

Điều kiện số mũ độc lập với tham số là điểm phân biệt quan trọng. Một thuật toán có thời gian \(n^k\) vẫn là đa thức theo \(n\) nếu giữ \(k\) cố định, nhưng số mũ thay đổi theo \(k\), nên bảo đảm đó thuộc lớp XP chứ chưa phải FPT. Bài học này giải thích cách đọc hai dạng thời gian, cách nhận biết một thuật toán FPT và ví dụ tìm Vertex Cover bằng tìm kiếm phân nhánh.

## 1. Bài toán có tham số

Trong phân tích thông thường, ta thường mô tả đầu vào bằng một đại lượng \(n\), chẳng hạn số đỉnh của đồ thị hoặc độ dài chuỗi. Phân tích tham số bổ sung một đại lượng \(k\) có ý nghĩa đối với bài toán.

Một **bài toán tham số hóa** nhận đầu vào dạng \((x,k)\), trong đó:

- \(x\) là dữ liệu chính, có kích thước mã hóa \(n=|x|\).
- \(k\) là tham số không âm, thường đo một đặc trưng cần quan tâm như kích thước nghiệm, số thao tác sửa đổi hoặc độ phức tạp cấu trúc.

Ví dụ, trong bài toán Vertex Cover, đầu vào gồm đồ thị \(G=(V,E)\) và số nguyên \(k\). Câu hỏi là liệu có thể chọn không quá \(k\) đỉnh sao cho mỗi cạnh có ít nhất một đầu mút được chọn hay không. Ta chọn \(k\) làm tham số vì nó đo kích thước của phủ đỉnh cần tìm.

Tham số phải được xác định rõ trong phát biểu bài toán. Cùng một bài toán nền có thể được nghiên cứu với những tham số khác nhau, và lựa chọn tham số có thể làm thay đổi đáng kể kết quả phân tích.

## 2. Định nghĩa Fixed-Parameter Tractable

Một bài toán tham số hóa thuộc lớp **FPT** nếu tồn tại một thuật toán, một hàm khả tính \(f:\mathbb{N}\to\mathbb{N}\) và một hằng số \(c\geq 0\) sao cho thời gian chạy trên mọi đầu vào \((x,k)\) được chặn bởi:

\[
T(x,k)=O\bigl(f(k)\cdot n^c\bigr),
\qquad n=|x|.
\]

Ba thành phần trong công thức có vai trò khác nhau:

1. \(f(k)\) chỉ phụ thuộc vào tham số. Hàm này có thể tăng nhanh, ví dụ \(2^k\), \(k!\) hoặc một hàm khả tính lớn hơn.
2. \(n^c\) mô tả phần đa thức theo kích thước dữ liệu chính.
3. \(c\) là một hằng số cố định, không thay đổi theo \(k\), theo \(n\) hoặc theo từng đầu vào.

Điều kiện số mũ độc lập với \(k\) là trọng tâm của định nghĩa. Ta cần một thuật toán thống nhất cho mọi giá trị tham số, cùng một số mũ đa thức \(c\). Không được chọn số mũ \(c=k\) rồi xem đó là FPT.

Trong cách viết tiệm cận, các hệ số hằng và phần phụ thuộc riêng vào \(k\) có thể được gộp vào \(f(k)\). Tuy nhiên, phần phụ thuộc vào kích thước đầu vào phải được chặn bởi một đa thức có bậc cố định.

## 3. Vì sao \(f(k)\) có thể lớn nhưng số mũ phải cố định?

FPT tách chi phí thành hai phần. Phần \(f(k)\) có thể đắt khi tham số lớn, nhưng nó không tăng theo toàn bộ kích thước dữ liệu nếu giữ \(k\) cố định. Phần \(n^c\) xử lý dữ liệu lớn với một bậc đa thức cố định.

Ví dụ, thời gian:

\[
O(2^k n^3)
\]

là FPT với \(f(k)=2^k\) và \(c=3\). Khi \(k\) được giữ nhỏ, phần hàm mũ chỉ phụ thuộc vào giá trị tham số, còn dữ liệu có thể tăng mà bậc đa thức không đổi.

Tương tự, các dạng \(O(k!\,n^2)\) hoặc \(O(2^{2^k}n)\) vẫn là FPT theo định nghĩa lý thuyết, vì phần tăng nhanh chỉ phụ thuộc vào \(k\). Điều này không có nghĩa chúng luôn thực tế: với giá trị \(k\) vừa phải, \(f(k)\) có thể quá lớn để chạy được.

FPT là bảo đảm về cấu trúc độ phức tạp, không phải lời hứa rằng mọi đầu vào đều được giải nhanh. Tính hữu dụng thực tế còn phụ thuộc vào kích thước tham số thường gặp, tốc độ tăng của \(f\), hằng số ẩn và chi phí triển khai.

## 4. Phân biệt FPT với XP

Lớp XP gồm các bài toán tham số hóa có thuật toán chạy trong thời gian:

\[
T(x,k)=O\bigl(n^{g(k)}\bigr),
\]

với \(g\) là một hàm chỉ phụ thuộc vào \(k\). Với mỗi giá trị \(k\) cố định, đây là thời gian đa thức theo \(n\). Tuy nhiên, bậc đa thức thay đổi khi \(k\) thay đổi.

Ta có quan hệ bao hàm:

\[
FPT\subseteq XP.
\]

Một thuật toán FPT có dạng \(f(k)n^c\), nên với mỗi \(k\) cố định, \(f(k)\) chỉ là một hệ số hằng và thời gian là đa thức theo \(n\). Một cận XP như \(n^{g(k)}\) tự nó chưa chứng minh được FPT; muốn kết luận FPT, cần đưa ra một cận khác có số mũ cố định độc lập với \(k\).

| Dạng thời gian | Phân loại theo tham số \(k\) | Lý do |
|---|---|---|
| \(O(2^k n^3)\) | FPT | Số mũ của \(n\) luôn là 3 |
| \(O(k!\,n^2)\) | FPT | \(k!\) chỉ phụ thuộc vào \(k\) |
| \(O(n^{k+2})\) | XP | Số mũ \(k+2\) thay đổi theo \(k\) |
| \(O(n^k+k^3n^2)\) | XP theo bảo đảm đã nêu | Hạng \(n^k\) có số mũ phụ thuộc \(k\) |

Nếu một thuật toán được phân tích là \(O(n^k)\), ta chỉ có thể kết luận trực tiếp rằng nó thuộc XP. Điều này không chứng minh bài toán không thuộc FPT; có thể tồn tại một thuật toán khác với thời gian \(f(k)n^c\).

## 5. Ví dụ: Vertex Cover có thuật toán FPT

Xét bài toán Vertex Cover:

- Đầu vào: đồ thị vô hướng \(G=(V,E)\) và số nguyên \(k\).
- Câu hỏi: có tập \(C\subseteq V\), \(|C|\leq k\), sao cho mỗi cạnh có ít nhất một đầu mút thuộc \(C\) hay không?

Ta xây dựng thuật toán tìm kiếm phân nhánh. Nếu đồ thị còn một cạnh \(\{u,v\}\), mọi phủ đỉnh hợp lệ phải chọn ít nhất một trong hai đỉnh \(u\) hoặc \(v\). Vì vậy, ta có thể chia thành hai trường hợp:

1. Chọn \(u\) vào phủ đỉnh, xóa \(u\) cùng các cạnh kề với \(u\), giảm ngân sách còn \(k-1\).
2. Chọn \(v\) vào phủ đỉnh, xóa \(v\) cùng các cạnh kề với \(v\), giảm ngân sách còn \(k-1\).

Thuật toán dừng thành công khi đồ thị không còn cạnh. Nếu vẫn còn cạnh nhưng ngân sách đã bằng 0, thuật toán trả về NO.

~~~text
VertexCover(G, k):
    if E(G) is empty:
        return YES
    if k == 0:
        return NO

    choose an edge {u, v} in E(G)

    return VertexCover(G - u, k - 1)
        OR VertexCover(G - v, k - 1)
~~~

Ở đây, \(G-u\) là đồ thị thu được khi chọn \(u\) vào phủ: xóa \(u\) và mọi cạnh kề với \(u\). Nhánh chọn \(v\) được định nghĩa tương tự.

### 5.1. Tính đúng đắn

Nếu thuật toán trả về YES, nó đã chọn không quá \(k\) đỉnh và loại bỏ hết mọi cạnh. Mỗi cạnh bị loại bỏ khi một trong hai đầu mút được chọn, nên tập đỉnh đã chọn là một phủ đỉnh có kích thước không quá \(k\).

Ngược lại, giả sử đồ thị có phủ đỉnh \(C\) với \(|C|\leq k\). Với cạnh đang xét \(\{u,v\}\), ít nhất một trong hai đỉnh thuộc \(C\). Nếu \(u\in C\), nhánh chọn \(u\) vẫn còn một lời giải với ngân sách \(k-1\); nếu \(v\in C\), điều tương tự đúng với nhánh chọn \(v\). Vì thuật toán xét cả hai nhánh, ít nhất một nhánh giữ lại lời giải. Lập luận tiếp tục cho đến khi hết cạnh, nên thuật toán trả về YES.

Do đó, thuật toán trả lời YES khi và chỉ khi tồn tại phủ đỉnh kích thước không quá \(k\).

### 5.2. Phân tích thời gian

Mỗi lần phân nhánh, tham số giảm đi 1. Cây tìm kiếm có nhiều nhất hai nhánh tại mỗi nút và độ sâu không quá \(k\). Số nút của cây bị chặn bởi:

\[
1+2+2^2+\cdots+2^k=O(2^k).
\]

Tại mỗi nút, ta có thể tìm một cạnh và tạo trạng thái con trong thời gian đa thức theo kích thước đồ thị, chẳng hạn \(O(n+m)\) với cách biểu diễn phù hợp, trong đó \(n=|V|\) và \(m=|E|\). Với đồ thị được mã hóa tường minh, \(n+m\) bị chặn bởi kích thước đầu vào. Vì vậy:

\[
T(n,m,k)=O\bigl(2^k(n+m)\bigr).
\]

Đây là dạng \(f(k)\cdot n^c\) với \(f(k)=2^k\) và phần phụ thuộc kích thước đồ thị là đa thức có bậc cố định. Do đó Vertex Cover thuộc FPT theo tham số kích thước phủ đỉnh \(k\).

## 6. Ví dụ đối chiếu: vét cạn \(n^k\) chỉ cho XP

Một cách trực tiếp để giải Vertex Cover là liệt kê mọi tập gồm đúng \(k\) đỉnh rồi kiểm tra xem tập đó có phủ tất cả cạnh hay không. Nếu cho phép nghiệm có ít hơn \(k\) đỉnh, ta có thể bổ sung các đỉnh tùy ý khi \(k\leq n\), hoặc liệt kê mọi tập có kích thước không quá \(k\).

Số tập kích thước \(k\) là:

\[
\binom{n}{k}\leq n^k.
\]

Nếu kiểm tra mỗi tập trong thời gian đa thức, tổng thời gian có dạng \(O(n^k\cdot \operatorname{poly}(n,m))\). Với mỗi \(k\) cố định, đây là đa thức theo kích thước đồ thị. Nhưng số mũ của \(n\) tăng theo \(k\), nên cách phân tích này chỉ chứng minh thuật toán thuộc XP.

Hai thuật toán cho cùng một bài toán có thể tạo ra hai bảo đảm khác nhau:

| Thuật toán | Thời gian điển hình | Kết quả phân loại |
|---|---|---|
| Liệt kê mọi tập \(k\) đỉnh | \(O(n^k\operatorname{poly}(n,m))\) | XP |
| Phân nhánh theo một cạnh | \(O(2^k(n+m))\) | FPT |

Điểm cải thiện nằm ở việc chuyển sự phụ thuộc vào \(k\) ra khỏi số mũ của kích thước dữ liệu. Thuật toán phân nhánh vẫn có thể tốn hàm mũ theo \(k\), nhưng phần xử lý đồ thị có bậc đa thức cố định.

## 7. Cách kiểm tra một chứng minh FPT

Khi một tài liệu tuyên bố thuật toán chạy trong thời gian FPT, hãy kiểm tra lần lượt:

1. **Tham số là gì?** Nêu rõ \(k\) đo đại lượng nào và cách tính nó từ đầu vào.
2. **Kích thước dữ liệu là gì?** Dùng độ dài mã hóa \(n=|x|\) hoặc một đại lượng được chứng minh tương đương trong phạm vi đang xét.
3. **Có tách được hai phần không?** Viết thời gian thành \(f(k)\cdot n^c\).
4. **Hàm \(f\) có chỉ phụ thuộc \(k\) không?** Nếu còn chứa \(n\), cách phân tích chưa đáp ứng định nghĩa.
5. **Số mũ \(c\) có cố định không?** Nếu \(c=k\), \(c=\log k\) hoặc một hàm thay đổi theo \(k\), bảo đảm đó không phải dạng FPT.
6. **Thuật toán có thống nhất cho mọi \(k\) không?** Không được chọn một thuật toán khác với số mũ tăng theo giá trị tham số rồi gọi chung là một thuật toán FPT.
7. **Chi phí tiền xử lý có được tính không?** Đọc dữ liệu, tạo cấu trúc phụ, sao chép trạng thái và kiểm tra nghiệm đều phải nằm trong cận thời gian.

Nếu tham số là một bộ \((k_1,\ldots,k_r)\), ta có thể gộp thành một tham số tổng hợp \(K\), chẳng hạn \(K=k_1+\cdots+k_r\), rồi viết thời gian \(f(K)n^c\), miễn là mối quan hệ giữa tham số mới và các tham số ban đầu được nêu rõ.

## 8. FPT không có nghĩa là thời gian đa thức khi tham số tăng

Một thuật toán FPT có thể chạy trong \(2^k n^2\). Nếu \(k\) là hằng số hoặc tăng chậm, thuật toán có thể rất hiệu quả. Nhưng nếu \(k=n\), cận trở thành \(2^n n^2\), là thời gian hàm mũ theo kích thước đầu vào.

Do đó, cần phân biệt hai câu hỏi:

- Với một giá trị tham số nhỏ, thuật toán có giải được đầu vào lớn hiệu quả không?
- Khi tham số tăng cùng kích thước đầu vào, thời gian chạy tổng thể tăng như thế nào?

FPT trả lời câu hỏi thứ nhất bằng cách cô lập phần chi phí phụ thuộc tham số. Nó không khẳng định câu hỏi thứ hai luôn có câu trả lời thuận lợi.

Khi đánh giá tính thực tế, nên xem xét cả tốc độ tăng của \(f(k)\), giá trị tham số xuất hiện trong dữ liệu, hằng số ẩn và chi phí của các bước xử lý đa thức. Một thuật toán \(O(2^k n^3)\) có thể thực tế hơn \(O(k!n)\) với các giá trị \(k\) thường gặp, dù cả hai đều là FPT theo định nghĩa.

## 9. Một số cách thiết kế thuật toán FPT

Các kỹ thuật thường gặp để đạt dạng \(f(k)n^c\) gồm:

- **Tìm kiếm phân nhánh:** mỗi bước tạo một số nhánh bị chặn bởi hàm của \(k\), đồng thời làm tham số giảm theo từng nhánh. Ví dụ Vertex Cover có cây tìm kiếm kích thước \(O(2^k)\).
- **Kernelization:** rút gọn đầu vào trong thời gian đa thức thành một thể hiện tương đương có kích thước bị chặn bởi một hàm chỉ phụ thuộc vào \(k\). Sau đó giải thể hiện nhỏ hơn bằng một thuật toán phù hợp.
- **Quy hoạch động theo tham số:** xây dựng trạng thái có số lượng bị chặn bởi hàm của \(k\), trong khi mỗi trạng thái được xử lý với chi phí đa thức theo dữ liệu.
- **Phân tích cấu trúc:** khai thác một đặc trưng như độ rộng cây hoặc số đỉnh ngoại lệ để giới hạn số trạng thái cần xét.

Một kỹ thuật chỉ tạo ra thuật toán FPT khi phân tích cuối cùng có số mũ đa thức theo \(n\) độc lập với \(k\). Việc số trạng thái phụ thuộc vào \(k\) là chấp nhận được nếu phần phụ thuộc đó có thể gộp vào \(f(k)\).

## 10. Tóm lược cách đọc dạng \(f(k)\cdot n^c\)

Khi gặp một cận thời gian tham số, hãy xác định:

- Phần nào chỉ phụ thuộc tham số \(k\): đó là \(f(k)\).
- Phần nào phụ thuộc kích thước đầu vào \(n\): đó phải là một đa thức có bậc cố định.
- Số mũ của \(n\) có giữ nguyên khi thay đổi \(k\) hay không.

Nếu số mũ không phụ thuộc \(k\), thuật toán đáp ứng định nghĩa FPT. Nếu số mũ tăng theo \(k\), chẳng hạn \(n^k\), ta chỉ có bảo đảm XP từ cận đó. Phân biệt này giúp đánh giá đúng chất lượng thuật toán tham số và tránh nhầm “đa thức khi giữ tham số cố định” với “một đa thức có bậc thống nhất cho mọi tham số”.
