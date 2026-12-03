# Tham số k tách biệt với kích thước đầu vào n

Khi một thuật toán nhận đầu vào lớn nhưng chỉ có một phần nhỏ của đầu vào quyết định độ khó, ta có thể phân tích thời gian theo hai đại lượng: kích thước chính của đầu vào n và một tham số k. Ví dụ, một đồ thị có hàng nghìn đỉnh nhưng lời giải chỉ cần chọn tối đa k đỉnh. Nếu k nhỏ, thuật toán có thể xử lý nhanh nhờ khai thác tham số này.

Phân tích tham số hóa tách riêng phần tăng trưởng theo n và phần phụ thuộc vào k. Cách nhìn này dẫn đến khái niệm thuật toán fixed-parameter tractable (FPT), giúp nhận diện những bài toán có thể giải hiệu quả khi tham số nhỏ, ngay cả khi đầu vào tổng thể lớn.

## 1. Kích thước đầu vào n và tham số k

Gọi n là kích thước chính của đầu vào. Với đồ thị, n có thể là số đỉnh; khi cần tính đầy đủ chi phí đọc dữ liệu, ta thường dùng cả số đỉnh và số cạnh hoặc độ dài mã hóa L. Gọi k là một đại lượng được chọn làm tham số, có thể mô tả cấu trúc đầu vào hoặc giới hạn lời giải.

Ví dụ:

- Bài toán Vertex Cover: n là số đỉnh, k là số đỉnh tối đa được phép chọn để phủ mọi cạnh.
- Bài toán Clique: n là số đỉnh, k là kích thước clique cần tìm.
- Bài toán chỉnh sửa đồ thị: n mô tả kích thước đồ thị, k là số phép thêm hoặc xóa cạnh được phép.
- Bài toán tổng tập con: n là số phần tử, k có thể là giá trị mục tiêu T.

Hai đại lượng này có vai trò khác nhau:

- n đo quy mô dữ liệu cần đọc hoặc xử lý.
- k đo một giới hạn hoặc đặc điểm cấu trúc có thể làm không gian tìm kiếm nhỏ hơn.

Thông thường k không vượt quá một hàm của n, nhưng không nên thay k bằng n trong biểu thức nếu muốn thấy lợi ích của tham số hóa.

## 2. Vì sao cần tách k khỏi n?

Một cận thời gian chỉ viết theo n có thể che khuất trường hợp tham số nhỏ. Ví dụ, thuật toán có thời gian O(n^k) có thể rất nhanh khi k = 2, nhưng tăng mạnh khi k tăng.

Ngược lại, một thuật toán có thời gian:

\[
T(n,k)=2^k n^3
\]

có thể xử lý đầu vào lớn nếu k nhỏ. Phần \(2^k\) tăng theo tham số, còn phần \(n^3\) là đa thức với số mũ cố định.

Khi chỉ ghi O(n^3) hoặc O(2^k n^3) mà bỏ vai trò của k, ta mất thông tin về điều kiện nào làm thuật toán khả thi. Phân tích tham số hóa cho biết hiệu năng thay đổi ra sao khi n tăng trong khi k được giữ nhỏ, và khi k tăng trong khi n cố định.

## 3. Thuật toán fixed-parameter tractable (FPT)

Một bài toán tham số hóa được gọi là **fixed-parameter tractable** nếu có thuật toán chạy trong thời gian:

\[
T(n,k)=f(k)\cdot n^c
\]

Trong đó:

- f là một hàm chỉ phụ thuộc vào k.
- c là một hằng số không phụ thuộc vào k.
- n là kích thước đầu vào theo quy ước của bài toán.

Ví dụ về các dạng FPT:

\[
2^k n,\qquad k^2 n^3,\qquad k! \, n^2
\]

Các hàm \(2^k\), \(k^2\) hoặc \(k!\) có thể tăng nhanh theo k, nhưng chúng không làm thay đổi số mũ của n. Đây là đặc điểm cốt lõi của FPT.

FPT không có nghĩa thuật toán luôn nhanh với mọi giá trị k. Nếu k lớn, f(k) vẫn có thể rất lớn. Khái niệm này nói rằng độ phụ thuộc vào n được giữ ở mức đa thức với số mũ cố định, còn phần tăng trưởng khó được cô lập trong tham số.

## 4. Phân biệt FPT với thuật toán đa thức thông thường

Một thuật toán đa thức theo kích thước đầu vào có cận \(n^c\), trong đó c là hằng số. Đây là trường hợp đặc biệt của FPT khi f(k) bị chặn bởi một hằng số hoặc khi thuật toán không cần dùng k.

Một thuật toán FPT có thể chứa \(2^k\), \(k!\) hoặc một hàm tăng nhanh khác. Nếu k nhỏ, phần này có thể chấp nhận được dù n lớn.

Ví dụ, với n = 1.000.000 và k = 10:

\[
2^k n = 1.024.000.000
\]

Cận vẫn có thể lớn về mặt thực tế, nhưng phần phụ thuộc k chỉ là 1.024. Khi k = 30, hệ số đã vượt một tỷ. Vì vậy, FPT là bảo đảm về hình dạng cận, không phải cam kết thời gian nhỏ cho mọi cấu hình.

Nếu k được chặn bởi \(O(\log n)\), một số hàm như \(2^k\) có thể được hấp thụ vào một đa thức theo n. Nếu k có thể bằng n, cùng thuật toán đó có thể có thời gian hàm mũ theo n.

## 5. Lớp XP và khác biệt với FPT

Một thuật toán thuộc lớp **XP** nếu với mỗi giá trị k cố định, thời gian chạy là đa thức theo n, nhưng số mũ của n có thể phụ thuộc vào k.

Một dạng cận điển hình là:

\[
T(n,k)=n^{g(k)}
\]

Ví dụ:

\[
T(n,k)=n^k
\]

Với k = 2, thời gian là O(n²); với k = 5, thời gian là O(n⁵). Mỗi k cố định đều cho một thuật toán đa thức, nhưng không có một số mũ chung áp dụng cho mọi k.

So sánh:

| Loại | Dạng thời gian | Số mũ của n |
|---|---|---|
| FPT | \(f(k)n^c\) | Hằng số c độc lập với k |
| XP | \(n^{g(k)}\) | Có thể tăng theo k |
| Đa thức thông thường | \(n^c\) | Hằng số c |

FPT là một lớp con của XP. Một thuật toán FPT luôn có dạng thời gian đa thức theo n khi k được cố định, nhưng một thuật toán XP chưa chắc là FPT.

Điểm khác biệt không nằm ở việc “mỗi k cố định có chạy đa thức hay không”, mà ở việc số mũ của n có được giữ độc lập với k hay không.

## 6. Ví dụ XP: tìm clique kích thước k bằng vét cạn

Cho đồ thị G có n đỉnh. Bài toán k-Clique hỏi có tồn tại tập gồm k đỉnh mà mọi cặp đỉnh đều có cạnh nối hay không.

Cách trực tiếp là liệt kê mọi tập con gồm k đỉnh, sau đó kiểm tra từng tập có tạo thành clique hay không.

Số tập cần xét là:

\[
\binom nk\leq n^k
\]

Mỗi tập có thể được kiểm tra bằng tối đa \(O(k^2)\) phép tra cứu cạnh. Vì vậy, một cận đơn giản là:

\[
T(n,k)=O(n^k k^2)
\]

Đây là cận XP: với k cố định, thời gian đa thức theo n; nhưng số mũ của n phụ thuộc vào k.

Trong lý thuyết tham số hóa, k-Clique là bài toán W[1]-complete theo tham số k. Điều này được xem là bằng chứng mạnh rằng không có thuật toán FPT cho k-Clique, trừ khi giả thuyết \(FPT\neq W[1]\) thất bại. Đây là kết luận dựa trên giả thuyết độ phức tạp, không phải định lý đã chứng minh rằng thuật toán FPT chắc chắn không tồn tại.

## 7. Ví dụ FPT: Vertex Cover bằng phân nhánh

Cho đồ thị vô hướng G = (V, E). Một **vertex cover** là tập đỉnh C sao cho mỗi cạnh có ít nhất một đầu mút thuộc C. Bài toán tham số hóa hỏi có vertex cover kích thước không quá k hay không.

Nếu đồ thị còn một cạnh (u, v), mọi vertex cover hợp lệ phải chọn u hoặc v. Vì thế ta có thể phân nhánh thành hai trường hợp:

1. Chọn u vào cover, xóa u và các cạnh kề u, giảm ngân sách còn k - 1.
2. Chọn v vào cover, xóa v và các cạnh kề v, giảm ngân sách còn k - 1.

Giả mã:

~~~text
vertexCover(G, k):
    if E(G) is empty:
        return true

    if k == 0:
        return false

    choose an edge (u, v)

    return vertexCover(G without u, k - 1)
        or vertexCover(G without v, k - 1)
~~~

Mỗi mức đệ quy giảm k đi một đơn vị và có tối đa hai nhánh. Cây tìm kiếm có tối đa:

\[
1+2+4+\cdots+2^k=O(2^k)
\]

nút. Nếu mỗi nút xử lý đồ thị trong thời gian đa thức O(n + m), tổng thời gian là:

\[
T(n,m,k)=O(2^k(n+m))
\]

Đây là thuật toán FPT theo k. Nó có thể xử lý đồ thị lớn khi số đỉnh cần chọn k nhỏ.

Tính đúng đắn đến từ việc mọi vertex cover phải chứa ít nhất một đầu mút của cạnh được chọn. Hai nhánh bao phủ tất cả khả năng, nên thuật toán không bỏ sót lời giải.

## 8. Kernelization: rút gọn đầu vào theo k

Một kỹ thuật quan trọng của FPT là **kernelization**. Trong thời gian đa thức, ta biến đổi đầu vào thành một thể hiện tương đương có kích thước bị chặn bởi một hàm chỉ phụ thuộc vào k.

Với Vertex Cover, có thể dùng các quy tắc đơn giản:

- Nếu một đỉnh v có bậc lớn hơn k, mọi vertex cover kích thước không quá k bắt buộc phải chứa v. Nếu không chọn v, tất cả láng giềng của v đều phải được chọn, vượt quá k. Vì vậy chọn v, xóa v và các cạnh kề, rồi giảm k đi một.
- Sau khi áp dụng quy tắc trên, mọi đỉnh còn lại có bậc không quá k. Nếu đồ thị có hơn \(k^2\) cạnh, không thể có vertex cover kích thước k, vì k đỉnh có thể phủ tối đa \(k\cdot k=k^2\) cạnh.
- Nếu số cạnh không vượt quá \(k^2\), số đỉnh không cô lập có thể giữ lại không vượt quá \(2k^2\), vì mỗi cạnh có hai đầu mút. Đỉnh cô lập không ảnh hưởng đến việc phủ cạnh và có thể loại bỏ.

Do đó, ta thu được một kernel có O(k²) đỉnh và O(k²) cạnh. Bài toán ban đầu có câu trả lời “có” khi và chỉ khi kernel tương ứng có câu trả lời “có”.

Kernelization giúp tách công việc thành hai phần: tiền xử lý đa thức theo kích thước đầu vào và giải một thể hiện nhỏ phụ thuộc vào k. Nếu giải kernel bằng vét cạn, phần vét cạn chỉ phụ thuộc vào k, nên tổng thuật toán vẫn có dạng FPT.

## 9. Tham số số học và mối liên hệ với giả đa thức

Tham số k không nhất thiết phải là kích thước cấu trúc như vertex cover. Nó có thể là một giá trị số, chẳng hạn tổng mục tiêu T trong bài toán tổng tập con.

Quy hoạch động cho bài toán tổng tập con có thời gian:

\[
T(n,T)=O(nT)
\]

Nếu chọn tham số k = T, ta có:

\[
T(n,k)=O(kn)
\]

Đây là dạng FPT với \(f(k)=k\) và số mũ của n bằng 1.

Tuy nhiên, nếu T được mã hóa nhị phân, k có thể lớn theo cấp số nhân so với số bit dùng để biểu diễn nó. Vì vậy, thuật toán này có thể là FPT theo tham số T nhưng vẫn chỉ là giả đa thức theo độ dài mã hóa đầu vào.

Điều này cho thấy FPT và giả đa thức trả lời hai câu hỏi khác nhau:

- FPT hỏi thời gian có tách thành hàm của tham số k nhân với đa thức có số mũ cố định theo kích thước đầu vào hay không.
- Giả đa thức hỏi thời gian có đa thức theo giá trị số nhưng không nhất thiết đa thức theo số bit mã hóa hay không.

Một thuật toán có thể đồng thời là FPT theo một tham số số học và giả đa thức theo cách mã hóa nhị phân.

## 10. Chọn tham số nào cho một bài toán?

Một bài toán có thể có nhiều tham số hợp lý. Lựa chọn tham số ảnh hưởng mạnh đến khả năng tìm thuật toán FPT.

Ví dụ với đồ thị:

- Số đỉnh n là kích thước chính của đầu vào.
- Kích thước vertex cover nhỏ nhất là một tham số.
- Treewidth là một tham số mô tả mức độ gần với cây.
- Số đỉnh cần xóa để đồ thị trở thành đồ thị thuộc một lớp dễ xử lý có thể là một tham số khác.

Một thuật toán có thể khó theo một tham số nhưng dễ theo tham số khác. Chẳng hạn, một thuật toán có thời gian \(2^k n^3\) có thể hiệu quả khi treewidth k nhỏ, dù đồ thị có rất nhiều đỉnh.

Khi chọn tham số, nên hỏi:

1. Giá trị k có nhỏ trong các thể hiện thực tế không?
2. Có thể tính hoặc giới hạn k từ đầu vào không?
3. Thuật toán có cận FPT theo k hay chỉ XP?
4. Hàm f(k) tăng nhanh đến mức nào?
5. Tham số có phản ánh cấu trúc khiến bài toán trở nên dễ hơn không?

Một tham số có ý nghĩa toán học nhưng thường rất lớn trong dữ liệu thực tế có thể không hữu ích về mặt triển khai.

## 11. Nhiều tham số cùng lúc

Một số bài toán phụ thuộc vào nhiều đại lượng nhỏ, chẳng hạn k là số đỉnh được chọn và t là số màu hoặc số loại ràng buộc.

Có thể phân tích theo một bộ tham số:

\[
\mathbf{k}=(k_1,k_2,\ldots,k_r)
\]

Một thuật toán FPT theo bộ tham số có dạng:

\[
T(n,\mathbf{k})=
f(k_1,k_2,\ldots,k_r)\,n^c
\]

Số mũ c vẫn độc lập với tất cả các tham số. Nếu chỉ biết cận \(n^{k_1+k_2}\), thuật toán thuộc XP theo bộ tham số chứ chưa phải FPT.

Có thể gộp các tham số thành một tham số tổng hợp, ví dụ \(k=k_1+k_2\), nếu hàm phụ thuộc có thể biểu diễn chỉ theo k. Tuy nhiên, phải nêu rõ cách gộp và không được bỏ mất một tham số ảnh hưởng đến cận.

## 12. Quy dẫn tham số hóa

Để so sánh độ khó giữa các bài toán tham số hóa, ta dùng **quy dẫn tham số hóa**. Một phép quy dẫn cần biến đổi thể hiện của bài toán A thành thể hiện của bài toán B sao cho:

- Câu trả lời “có/không” được bảo toàn.
- Thời gian biến đổi có dạng FPT theo tham số nguồn.
- Tham số của thể hiện đích được chặn bởi một hàm chỉ phụ thuộc vào tham số nguồn.

Nếu một bài toán A quy dẫn tham số hóa sang B và B có thuật toán FPT, ta có thể chuyển lời giải FPT của B về để giải A, với phần chi phí vẫn có dạng FPT.

Điều kiện tham số đích rất quan trọng. Một phép quy dẫn đa thức thông thường chưa chắc bảo toàn cấu trúc tham số. Nếu tham số của thể hiện đích có thể tăng theo kích thước n không kiểm soát, quy dẫn đó có thể không hữu ích cho phân tích FPT.

Các lớp như W[1] và W[2] được dùng để phân loại độ khó tham số hóa. W[1]-hard thường được xem là dấu hiệu bài toán khó tham số hóa; nếu một bài toán W[1]-hard có thuật toán FPT thì suy ra \(FPT=W[1]\).

## 13. Thời gian FPT có thể lớn đến đâu?

Điều kiện FPT chỉ yêu cầu phần phụ thuộc n có số mũ cố định. Nó không giới hạn f(k) phải là đa thức hoặc hàm mũ đơn giản.

Các hàm sau đều có thể xuất hiện trong cận FPT:

\[
f(k)=2^k,\qquad f(k)=k!,\qquad f(k)=2^{2^k}
\]

Tuy nhiên, mức độ hữu dụng thực tế rất khác nhau. \(2^k n^2\) có thể khả thi với k nhỏ; \(2^{2^k}n\) có thể đã quá lớn khi k chỉ tăng vài đơn vị.

Một cách đánh giá là tính thời gian cho các giá trị k thực tế, thay vì chỉ dừng ở kết luận “FPT”. Cũng cần xem n có thể lớn đến đâu, chi phí tiền xử lý, bộ nhớ và hằng số ẩn.

## 14. Bảng so sánh FPT, XP và đa thức

| Thuộc tính | Đa thức | FPT | XP |
|---|---|---|---|
| Dạng cận | \(n^c\) | \(f(k)n^c\) | \(n^{g(k)}\) |
| Số mũ của n | Hằng số | Hằng số độc lập với k | Phụ thuộc k |
| Phụ thuộc tham số | Không bắt buộc | Tách trong f(k) | Có thể nằm trong số mũ n |
| Khi k nhỏ | Thường hiệu quả theo cận | Có thể hiệu quả nếu f(k) vừa phải | Có thể hiệu quả với k rất nhỏ |
| Quan hệ lớp | Nằm trong FPT nếu thêm tham số | Nằm trong XP | Chứa FPT |

Cần nhớ rằng một thuật toán XP vẫn có thể là lựa chọn tốt cho k rất nhỏ. Ngược lại, một thuật toán FPT với f(k) cực lớn có thể không thực tế. Phân loại độ phức tạp cho biết cấu trúc cận, còn quyết định triển khai cần thêm số liệu và ràng buộc thực tế.

## 15. Quy trình phân tích một bài toán theo tham số k

Khi được giao một bài toán có tham số, hãy thực hiện:

1. **Xác định đầu vào:** mô tả thể hiện và kích thước chính n hoặc độ dài mã hóa L.
2. **Chọn tham số:** nêu rõ k đo đại lượng gì và vì sao nó liên quan đến độ khó.
3. **Viết cận theo cả hai đại lượng:** không gộp k vào n nếu mục tiêu là phân tích tham số.
4. **Kiểm tra dạng FPT:** tìm cách viết \(f(k)n^c\) với c độc lập k.
5. **Nếu số mũ phụ thuộc k:** phân loại là XP nếu cận có dạng \(n^{g(k)}\).
6. **Tìm quy tắc phân nhánh:** xem mỗi bước có giảm k và tạo số nhánh chỉ phụ thuộc k hay không.
7. **Tìm kernel:** kiểm tra có thể rút gọn đầu vào về kích thước chỉ phụ thuộc k không.
8. **Kiểm tra mã hóa số:** nếu k là giá trị số, phân biệt giá trị k với số bit biểu diễn k.
9. **Đánh giá hàm f(k):** tính thử với các giá trị tham số thực tế.
10. **Nêu giới hạn:** ghi rõ giả định, lớp độ phức tạp và điều kiện mà cận có ý nghĩa.

## 16. Những lỗi thường gặp

- **Đồng nhất k với n:** tham số k có vai trò riêng và có thể nhỏ hơn nhiều so với kích thước đầu vào.
- **Gọi \(n^k\) là FPT:** đây thường là XP vì số mũ của n phụ thuộc k.
- **Cho rằng FPT luôn nhanh:** hàm f(k) có thể tăng rất nhanh.
- **Cho rằng FPT đồng nghĩa đa thức theo toàn bộ đầu vào:** nếu k tăng cùng n, f(k) có thể làm thời gian hàm mũ.
- **Bỏ qua cách mã hóa tham số số học:** f(k) có thể lớn theo cấp số nhân của số bit biểu diễn k.
- **Nhầm XP với FPT:** XP cho phép số mũ phụ thuộc k; FPT yêu cầu số mũ cố định.
- **Dùng quy dẫn đa thức thay cho quy dẫn tham số hóa:** phải kiểm tra tham số đích được chặn theo tham số nguồn.
- **Chỉ nêu tham số mà không nêu thuật toán:** cần chỉ ra cách cận phụ thuộc k và n được tạo ra.

## 17. Ghi nhớ

Phân tích tham số hóa tách kích thước đầu vào n khỏi tham số k để cho biết phần nào của chi phí tăng theo dữ liệu và phần nào tăng theo đặc điểm cấu trúc hoặc giới hạn lời giải.

Thuật toán FPT có thời gian \(f(k)n^c\), trong đó c không phụ thuộc k. Thuật toán XP có thể có thời gian \(n^{g(k)}\), nên số mũ tăng theo tham số. Vertex Cover có thuật toán phân nhánh \(O(2^k(n+m))\), còn cách liệt kê clique kích thước k cho cận XP \(O(n^k k^2)\).

Luôn nêu rõ k là gì, n được đo ra sao, cách mã hóa số và tốc độ tăng của f(k). Một bài toán có thể dễ khi tham số nhỏ dù đầu vào lớn, nhưng kết luận đó chỉ có giá trị khi tham số và cận thời gian được xác định chính xác.
