# FPT với chi phí f(k)·n^c và điều kiện số mũ không phụ thuộc k

Trong nhiều bài toán tổ hợp, đầu vào có thể rất lớn nhưng một tham số mô tả phần khó của bài toán lại nhỏ. Ví dụ, ta cần tìm một tập phủ đỉnh có kích thước không quá \(k\) trong một đồ thị có hàng triệu đỉnh. Một thuật toán vét cạn có thể thử mọi tập gồm tối đa \(k\) đỉnh, nhưng số trường hợp tăng gần \(n^k\). Với \(k\) nhỏ, cách làm này đôi khi vẫn quá tốn kém vì số mũ của kích thước đầu vào phụ thuộc vào \(k\).

Lý thuyết tham số hóa tìm cách tách hai nguồn tăng trưởng đó. Một thuật toán được gọi là **fixed-parameter tractable** (FPT) theo tham số \(k\) nếu thời gian chạy có dạng:

\[
\boxed{T(n,k)=O(f(k)\,n^c)}
\]

trong đó \(f\) là một hàm chỉ phụ thuộc vào \(k\), còn \(c\) là một hằng số không phụ thuộc vào \(k\) và \(n\). Hàm \(f(k)\) có thể tăng nhanh, thậm chí theo hàm mũ hoặc nhanh hơn; điều kiện quyết định là số mũ của kích thước đầu vào vẫn cố định khi \(k\) thay đổi.

Bài học này giải thích cách đọc công thức FPT, phân biệt FPT với lớp XP, và chỉ ra vì sao điều kiện “số mũ không phụ thuộc tham số” là cốt lõi. Ví dụ Vertex Cover cho thấy một thuật toán phân nhánh có thời gian \(O(2^k(n+m))\), trong khi vét cạn \(O(n^k)\) chỉ cho một thuật toán XP. Ta cũng xem xét cách chọn tham số, phân tích chi phí thực tế, nhiều tham số, tiền xử lý và các lỗi thường gặp khi tuyên bố một thuật toán là FPT.

## 1. Bài toán có tham số

Một bài toán có tham số (parameterized problem) thường được biểu diễn bằng một cặp:

\[
(x,k),
\]

trong đó:

- \(x\) là dữ liệu chính của bài toán.
- \(k\) là tham số không âm, mô tả một khía cạnh cần quan tâm của đầu vào.

Kích thước mã hóa của đầu vào được ký hiệu là:

\[
N=|x|+\text{chi phí mã hóa tham số }k.
\]

Trong nhiều ví dụ, \(k\) là một số nguyên được mã hóa cùng đầu vào và \(N\) là độ dài biểu diễn theo bit. Với đồ thị \(G=(V,E)\), ta thường viết \(n=|V|\), \(m=|E|\), và dùng \(n+m\) làm thước đo kích thước cấu trúc. Cần nêu rõ đang dùng \(n\), \(n+m\) hay \(N\) trong công thức thời gian.

Tham số thường được chọn sao cho giá trị của nó nhỏ trong những trường hợp cần giải nhanh. Một số ví dụ:

- Kích thước nghiệm cần tìm, như số đỉnh trong Vertex Cover.
- Số biến trong một công thức logic.
- Treewidth của đồ thị.
- Số cạnh cần xóa để đồ thị trở thành một lớp cấu trúc đơn giản.
- Số ngoại lệ so với một trường hợp cơ sở dễ giải.
- Số máy, số tác vụ đặc biệt hoặc số tài nguyên hạn chế trong một mô hình lập lịch.

Một bài toán có thể có nhiều cách tham số hóa. Độ khó FPT phụ thuộc vào tham số được chọn, không chỉ phụ thuộc tên bài toán.

## 2. Mục tiêu của phân tích tham số

Phân tích thông thường đo thời gian theo kích thước đầu vào \(n\). Phân tích tham số tách riêng ảnh hưởng của \(k\):

\[
T(n,k).
\]

Ta muốn biết liệu phần tăng trưởng theo \(n\) có thể giữ ở mức đa thức với một số mũ cố định, trong khi phần tăng trưởng nhanh hơn được cô lập vào một hàm của \(k\) hay không.

Ví dụ:

\[
T_1(n,k)=2^k n^3
\]

và:

\[
T_2(n,k)=n^k.
\]

Với \(T_1\), số mũ của \(n\) là 3, không đổi khi \(k\) thay đổi. Với \(T_2\), số mũ của \(n\) chính là \(k\). Hai biểu thức có hành vi khác nhau khi đầu vào lớn và tham số tăng.

Một thuật toán FPT có thể xử lý đầu vào lớn miễn là tham số đủ nhỏ để \(f(k)\) có thể chấp nhận được. Đây là cách tiếp cận “tham số nhỏ, dữ liệu lớn”: ta không yêu cầu toàn bộ đầu vào nhỏ, mà khai thác việc phần khó được đo bằng \(k\) nhỏ.

## 3. Định nghĩa lớp FPT

Một bài toán có tham số được gọi là **FPT theo tham số \(k\)** nếu tồn tại một thuật toán xác định và một hàm tính được \(f:\mathbb{N}\to\mathbb{N}\), cùng một hằng số \(c\ge0\), sao cho thời gian chạy trên mọi đầu vào \((x,k)\) được chặn bởi:

\[
\boxed{T(x,k)\le f(k)\,|x|^c}
\]

hoặc dạng tiệm cận tương đương:

\[
\boxed{T(n,k)=O(f(k)n^c).}
\]

Điều kiện quan trọng:

1. \(f(k)\) chỉ phụ thuộc vào tham số \(k\).
2. \(c\) là hằng số cố định, không phụ thuộc vào \(k\).
3. \(c\) cũng không phụ thuộc vào kích thước đầu vào.
4. Hàm \(f\) phải tính được; không thể giấu một phép tính không tính được vào \(f\).
5. Cận phải đúng đồng đều cho các giá trị tham số, với các hằng số ẩn không làm số mũ của \(n\) phụ thuộc vào \(k\).

Ta gọi \(f(k)\) là **hàm tham số** hoặc phần chi phí phụ thuộc tham số. Phần \(n^c\) là phần đa thức theo kích thước dữ liệu.

### 3.1. Số mũ cố định là điều kiện trung tâm

Giả sử có hai thuật toán:

\[
T_A(n,k)=O(3^k n^2)
\]

và:

\[
T_B(n,k)=O(n^{k+2}).
\]

Thuật toán A là FPT vì có thể chọn \(f(k)=3^k\) và \(c=2\). Thuật toán B không được chứng minh là FPT từ biểu thức này vì số mũ \(k+2\) phụ thuộc vào tham số.

Không được xem \(k\) là hằng số chỉ vì nó thường nhỏ trong dữ liệu thực tế. Trong định nghĩa lớp FPT, \(k\) vẫn là một phần của đầu vào và có thể tăng; điều kiện số mũ cố định phải đúng cho toàn bộ họ đầu vào.

## 4. Hàm f(k) có thể lớn đến mức nào?

Định nghĩa FPT không yêu cầu \(f(k)\) là đa thức. Một số dạng thường gặp:

| Hàm tham số | Ví dụ thời gian | Có thể là FPT? |
|---|---|---|
| \(k^3\) | \(k^3n^2\) | Có |
| \(2^k\) | \(2^kn^3\) | Có |
| \(k!\) | \(k!n^2\) | Có |
| \(2^{k^2}\) | \(2^{k^2}n\) | Có |
| \(2^{2^k}\) | \(2^{2^k}n^2\) | Vẫn có thể là FPT về mặt định nghĩa |

Điều này có vẻ rộng, nhưng đó là chủ ý. Lý thuyết FPT phân loại sự phụ thuộc vào kích thước đầu vào và tham số; nó không tự khẳng định thuật toán thực tế nhanh với mọi giá trị \(k\).

Ví dụ, \(2^{2^k}n^2\) có số mũ của \(n\) cố định bằng 2, nên là một cận FPT. Nhưng nếu \(k=20\), riêng \(2^{2^{20}}\) đã quá lớn để sử dụng. Một thuật toán FPT trên lý thuyết vẫn có thể không thực dụng.

## 5. Vì sao số mũ không được phụ thuộc k?

Xét thời gian:

\[
T(n,k)=n^k.
\]

Với mỗi giá trị \(k\) cố định, đây là một đa thức theo \(n\). Nhưng khi \(k\) tăng, bậc đa thức cũng tăng. Không tồn tại một số mũ \(c\) cố định dùng được cho mọi \(k\) trong biểu thức này.

Trong khi đó:

\[
T(n,k)=2^k n^3
\]

có số mũ \(3\) cho mọi \(k\). Phần phụ thuộc tham số được tách ra thành \(2^k\).

Sự khác biệt này không chỉ là cách viết. Nó quyết định cách thuật toán tăng khi dữ liệu lớn lên:

- Với FPT, khi giữ \(k\) cố định, phần theo \(n\) tăng theo cùng một đa thức cho mọi \(k\).
- Với \(n^k\), khi \(k\) tăng, tốc độ tăng theo \(n\) cũng thay đổi.
- Với dữ liệu lớn, một thay đổi nhỏ của số mũ có thể làm chi phí tăng nhiều bậc độ lớn.

## 6. Phân biệt FPT và XP

Lớp **XP** gồm các bài toán có thuật toán chạy trong thời gian:

\[
\boxed{T(n,k)=n^{g(k)}}
\]

hoặc tổng quát hơn:

\[
T(n,k)=f(k)n^{g(k)},
\]

trong đó \(g(k)\) là một hàm của tham số. Với mỗi \(k\) cố định, thuật toán chạy trong thời gian đa thức theo \(n\), nhưng bậc đa thức có thể thay đổi theo \(k\).

FPT yêu cầu:

\[
T(n,k)=f(k)n^c
\]

với \(c\) cố định. Vì vậy:

\[
\boxed{FPT\subseteq XP.}
\]

Chưa biết liệu hai lớp có bằng nhau hay không; trong lý thuyết tham số hóa, người ta tin rằng FPT nhỏ hơn XP.

### 6.1. Ví dụ vét cạn là XP

Xét bài toán tìm tập gồm không quá \(k\) phần tử từ \(n\) phần tử. Thuật toán vét cạn thử mọi tập con kích thước \(0,1,\ldots,k\):

\[
\sum_{i=0}^{k}\binom{n}{i}\le(k+1)n^k.
\]

Sau khi kiểm tra mỗi tập trong thời gian đa thức, thời gian có dạng:

\[
O((k+1)n^k\operatorname{poly}(n)).
\]

Phần \(k+1\) có thể đưa vào hàm tham số, nhưng số mũ \(k\) của \(n\) vẫn phụ thuộc vào tham số. Đây là dạng XP, chưa phải cận FPT.

### 6.2. Bảng so sánh

| Thuộc tính | FPT | XP |
|---|---|---|
| Dạng thời gian điển hình | \(f(k)n^c\) | \(f(k)n^{g(k)}\) |
| Số mũ của \(n\) | Hằng số độc lập với \(k\) | Có thể phụ thuộc \(k\) |
| Với mỗi \(k\) cố định | Đa thức theo \(n\) | Đa thức theo \(n\) |
| Yêu cầu mạnh hơn | Có | Không |
| Vét cạn \(n^k\) | Không đủ để kết luận FPT | Thuộc XP |

## 7. Ví dụ chính: Vertex Cover tham số hóa theo k

Cho đồ thị vô hướng \(G=(V,E)\) và số nguyên \(k\). Bài toán **k-Vertex Cover** hỏi có tồn tại tập \(S\subseteq V\), \(|S|\le k\), sao cho mọi cạnh có ít nhất một đầu mút thuộc \(S\) hay không.

Tham số là \(k\), tức kích thước tối đa của tập phủ đỉnh cần tìm. Đồ thị có thể rất lớn trong khi \(k\) nhỏ.

Ta sẽ xây dựng thuật toán phân nhánh có thời gian:

\[
\boxed{O(2^k(n+m))}
\]

với \(n=|V|\) và \(m=|E|\). Đây là FPT vì số mũ của kích thước đồ thị là hằng số.

## 8. Ý tưởng phân nhánh theo một cạnh

Chọn một cạnh bất kỳ \((u,v)\in E\). Mọi vertex cover hợp lệ phải chứa ít nhất một trong hai đầu mút \(u\) hoặc \(v\), vì nếu không chọn cả hai thì cạnh \((u,v)\) không được phủ.

Ta có hai nhánh:

1. Chọn \(u\) vào tập phủ, xóa \(u\) và mọi cạnh kề \(u\), giảm ngân sách còn \(k-1\).
2. Chọn \(v\) vào tập phủ, xóa \(v\) và mọi cạnh kề \(v\), giảm ngân sách còn \(k-1\).

Nếu một trong hai nhánh tìm được lời giải, đầu vào ban đầu là YES. Nếu cả hai nhánh thất bại, không tồn tại vertex cover kích thước không quá \(k\).

## 9. Giả mã

~~~text
VERTEX-COVER(G, k):
    if k < 0:
        return NO

    if E(G) is empty:
        return YES

    if k == 0:
        return NO

    choose any edge (u, v) in E(G)

    G1 = G after selecting u and deleting u and its incident edges
    if VERTEX-COVER(G1, k - 1) == YES:
        return YES

    G2 = G after selecting v and deleting v and its incident edges
    if VERTEX-COVER(G2, k - 1) == YES:
        return YES

    return NO
~~~

Trong cài đặt, ta cần lưu các đỉnh đã chọn hoặc chỉ cần trả về kết quả quyết định YES/NO. Nếu muốn xuất tập phủ, mỗi nhánh có thể kèm theo danh sách đỉnh được chọn.

## 10. Chứng minh tính đúng đắn của phân nhánh

Ta chứng minh bằng quy nạp theo \(k\).

### Trường hợp cơ sở

- Nếu \(k<0\), thuật toán trả NO trước khi xét các điều kiện khác, vì nhánh đã chọn quá số đỉnh cho phép.
- Nếu \(k\ge0\) và đồ thị không còn cạnh, tập rỗng đã phủ mọi cạnh còn lại; thuật toán trả YES là đúng.
- Nếu còn cạnh nhưng \(k=0\), không thể chọn thêm đỉnh nào, nên cạnh còn lại không được phủ; trả NO là đúng.

### Bước quy nạp

Giả sử thuật toán đúng cho mọi ngân sách nhỏ hơn \(k\). Chọn cạnh \((u,v)\).

**Nếu thuật toán trả YES:** một nhánh đã tìm được tập phủ cho đồ thị sau khi chọn \(u\) hoặc \(v\), với tối đa \(k-1\) đỉnh. Thêm đỉnh đã chọn vào tập đó tạo ra tập có kích thước không quá \(k\). Mọi cạnh kề đỉnh đã chọn được phủ bởi đỉnh đó; các cạnh còn lại được phủ bởi lời giải của đồ thị con. Vì vậy, đồ thị ban đầu có vertex cover kích thước không quá \(k\).

**Nếu đồ thị ban đầu có vertex cover \(S\) kích thước không quá \(k\):** vì \((u,v)\) là cạnh, \(S\) phải chứa \(u\) hoặc \(v\). Nếu \(u\in S\), sau khi chọn \(u\) và xóa các cạnh kề \(u\), tập \(S\setminus\{u\}\) phủ mọi cạnh còn lại và có kích thước không quá \(k-1\). Theo giả thiết quy nạp, nhánh chọn \(u\) sẽ trả YES. Lập luận tương tự nếu \(v\in S\). Vì vậy, ít nhất một nhánh phải thành công.

Hai chiều chứng minh thuật toán trả YES khi và chỉ khi tồn tại vertex cover kích thước không quá \(k\).

## 11. Phân tích số nút của cây đệ quy

Ở mỗi bước, thuật toán tạo tối đa hai nhánh và giảm \(k\) đi 1. Độ sâu của cây đệ quy không vượt quá \(k\).

Ở độ sâu \(i\), số nút tối đa là:

\[
2^i.
\]

Tổng số nút trong cây:

\[
\sum_{i=0}^{k}2^i
=2^{k+1}-1
=O(2^k).
\]

Nếu mỗi nút đệ quy xử lý đồ thị trong \(O(n+m)\) thời gian, tổng thời gian là:

\[
\boxed{T(n,k)=O(2^k(n+m)).}
\]

Viết theo kích thước đầu vào \(N=O(n+m)\):

\[
T(N,k)=O(2^kN).
\]

Ta chọn \(f(k)=2^k\) và \(c=1\). Số mũ của \(N\) không phụ thuộc \(k\), nên thuật toán là FPT theo tham số kích thước vertex cover.

### 11.1. Cải thiện triển khai

Nếu sao chép toàn bộ đồ thị ở mỗi nút đệ quy, chi phí mỗi nút có thể là \(O(n+m)\). Đây vẫn là cận FPT vừa chứng minh.

Có thể dùng cấu trúc dữ liệu thay đổi trạng thái rồi hoàn tác (backtracking), danh sách kề và dấu đánh dấu để giảm chi phí thực tế. Những tối ưu này có thể cải thiện hằng số hoặc chi phí mỗi nút, nhưng không thay đổi lý do thuật toán thuộc FPT.

## 12. Vì sao vét cạn tập con chưa đủ?

Một cách giải trực tiếp là thử mọi tập \(S\subseteq V\) có kích thước không quá \(k\), rồi kiểm tra mọi cạnh có được phủ hay không.

Số tập phải xét:

\[
\sum_{i=0}^{k}\binom{n}{i}.
\]

Với \(k\le n\), ta có cận đơn giản:

\[
\sum_{i=0}^{k}\binom{n}{i}
\le(k+1)n^k.
\]

Mỗi tập có thể kiểm tra trong \(O(n+m)\), nên:

\[
T(n,k)=O((k+1)n^k(n+m)).
\]

Đây là thuật toán XP. Số mũ \(k\) của \(n\) tăng theo tham số.

So sánh:

| Phương pháp | Thời gian điển hình | Phân loại |
|---|---|---|
| Thử mọi tập con kích thước tối đa \(k\) | \(O((k+1)n^k(n+m))\) | XP |
| Phân nhánh theo cạnh | \(O(2^k(n+m))\) | FPT |

Với \(k=5\), cả hai có thể chạy được trên đồ thị vừa phải. Nhưng khi \(k\) tăng, \(n^k\) khiến chi phí phụ thuộc mạnh vào kích thước đồ thị, còn \(2^k n\) giữ phần theo đồ thị tuyến tính.

## 13. Một dạng FPT tổng quát

Định nghĩa không yêu cầu hàm tham số phải là \(2^k\). Ví dụ, các thời gian sau đều có dạng FPT:

\[
O(k^4n^3),
\]

\[
O(5^k n^2),
\]

\[
O(k!\,(n+m)^4),
\]

\[
O(2^{k^2}N).
\]

Trong từng trường hợp, ta tách được phần chỉ phụ thuộc \(k\) thành \(f(k)\), và phần theo dữ liệu có số mũ cố định.

Ngược lại, các biểu thức:

\[
O(n^{k+1}),\qquad
O(n^{2k}),\qquad
O(k^n)
\]

không tự cho một cận FPT theo \(k\). Biểu thức \(k^n\) còn có số mũ phụ thuộc kích thước đầu vào; nói chung nó không có dạng \(f(k)n^c\) với \(c\) cố định.

Không thể kết luận một thuật toán chắc chắn không FPT chỉ từ một cách phân tích thô có số mũ phụ thuộc \(k\). Có thể tồn tại một thuật toán khác tốt hơn. Kết luận đúng là: **cận đang xét chưa chứng minh tính FPT**.

## 14. Tham số không phải lúc nào cũng là kích thước nghiệm

Trong Vertex Cover, \(k\) là giới hạn kích thước nghiệm. Nhưng nhiều bài toán dùng tham số cấu trúc:

- Treewidth \(t\) của đồ thị.
- Số đỉnh cần xóa để đồ thị thuộc một lớp đơn giản.
- Số màu được phép dùng.
- Số biến hoặc số ràng buộc đặc biệt.
- Độ lệch so với một cấu trúc chuẩn.

Ví dụ, một số bài toán trên đồ thị có thuật toán quy hoạch động theo tree decomposition với thời gian:

\[
O(f(t)n^c),
\]

trong đó \(t\) là treewidth. Nếu số mũ \(c\) không phụ thuộc \(t\), thuật toán là FPT theo treewidth.

Một đồ thị có thể có rất nhiều đỉnh nhưng treewidth nhỏ, nên tham số cấu trúc này có thể hữu ích ngay cả khi kích thước nghiệm không nhỏ.

## 15. Chọn tham số phù hợp

Một tham số tốt cần phản ánh phần khó của bài toán và thường nhỏ trên các đầu vào thực tế mà ta quan tâm.

Khi lựa chọn tham số, hãy xem:

1. Tham số có được tính từ đầu vào một cách rõ ràng không?
2. Giá trị của nó có thường nhỏ trong miền ứng dụng không?
3. Thuật toán có thể khai thác cấu trúc do tham số đo lường không?
4. Hàm \(f(k)\) có tăng quá nhanh so với các giá trị \(k\) thực tế không?
5. Việc tính tham số hoặc cấu trúc hỗ trợ có tốn thời gian đáng kể không?

Một tham số có giá trị nhỏ nhưng không giúp giảm độ phức tạp có thể không hữu ích. Ngược lại, treewidth có thể không trực quan như số đỉnh, nhưng nó cho phép nhiều thuật toán quy hoạch động FPT.

## 16. FPT là một bảo đảm đồng đều

Điểm quan trọng của định nghĩa là tồn tại một thuật toán duy nhất cùng các hằng số cố định áp dụng cho mọi giá trị \(k\). Ta không được xây dựng một thuật toán riêng cho từng \(k\) rồi xem mỗi thuật toán đó là bằng chứng FPT nếu không có một cận thống nhất.

Ví dụ:

\[
T(n,k)\le 7\cdot 2^k n^3+12n^2
\]

có thể được chặn bởi:

\[
O(2^k n^3)
\]

vì số mũ 3 cố định.

Nhưng:

\[
T(n,k)=n^k
\]

không thể viết thành \(f(k)n^c\) với một \(c\) cố định chỉ bằng cách đưa \(n^{k-c}\) vào \(f(k)\), vì phần đó vẫn phụ thuộc \(n\), không chỉ phụ thuộc \(k\).

Đây là một phép kiểm tra hữu ích khi đọc một chứng minh FPT: mọi thừa số đưa vào \(f(k)\) phải thực sự chỉ phụ thuộc tham số.

## 17. Nhiều tham số

Một bài toán có thể có vector tham số:

\[
\mathbf{k}=(k_1,k_2,\ldots,k_r).
\]

Một thuật toán FPT theo vector tham số có thời gian:

\[
T(N,\mathbf{k})
=f(k_1,\ldots,k_r)N^c,
\]

trong đó \(c\) là hằng số độc lập với tất cả các tham số.

Ví dụ, một thuật toán có thể phụ thuộc vào cả số ngoại lệ \(k_1\) và treewidth \(k_2\). Khi đánh giá, cần nói rõ thuật toán FPT theo tham số nào. Một thuật toán FPT theo \(k_1+k_2\) cũng là FPT theo vector đó, nhưng không tự động cho biết nó FPT khi chỉ xem riêng một tham số.

Nếu thay vector bằng một tham số tổng \(K=k_1+\cdots+k_r\), hàm \(f(K)\) có thể hấp thụ mọi phụ thuộc vào các thành phần. Tuy nhiên, cách chọn tham số tổng có thể làm giá trị tham số lớn hơn và ảnh hưởng tính thực dụng.

## 18. FPT và tiền xử lý

Nhiều thuật toán FPT có hai giai đoạn:

1. Tiền xử lý để rút gọn đầu vào hoặc tìm cấu trúc thuận lợi.
2. Giải phần còn lại bằng thuật toán phụ thuộc tham số.

Nếu tiền xử lý chạy trong thời gian đa thức theo \(N\), còn phần sau chạy trong \(f(k)N^c\), tổng thời gian vẫn có dạng FPT sau khi chọn lại hằng số và hàm tham số phù hợp.

Một khái niệm liên quan là **kernelization**. Đây là thuật toán đa thức biến đầu vào \((x,k)\) thành một đầu vào tương đương \((x',k')\), sao cho kích thước đầu ra bị chặn bởi một hàm chỉ phụ thuộc \(k\):

\[
|x'|+k'\le g(k).
\]

Nếu \(g(k)\) là đa thức theo \(k\), ta có kernel đa thức. Kernel hóa là một cách chứng minh hoặc triển khai tính FPT: rút gọn đầu vào lớn thành một lõi có kích thước chỉ phụ thuộc tham số, rồi giải lõi.

Không phải mọi thuật toán FPT đều cần kernel đa thức. Một kernel có thể có kích thước \(g(k)\) rất lớn nhưng vẫn hữu hạn theo tham số; và một thuật toán FPT có thể đạt cận trực tiếp mà không tạo một kernel tường minh.

## 19. Chi phí bộ nhớ

Định nghĩa FPT thường nói về thời gian chạy, nhưng ta cũng nên phân tích bộ nhớ:

\[
S(N,k).
\]

Trong thuật toán phân nhánh Vertex Cover:

- Độ sâu đệ quy không vượt quá \(k\).
- Nếu lưu trạng thái mỗi mức, bộ nhớ phụ có thể tăng theo \(O(k)\) lần chi phí trạng thái.
- Nếu mỗi mức sao chép toàn bộ đồ thị, bộ nhớ đồng thời có thể là \(O(k(n+m))\).
- Nếu thay đổi trạng thái tại chỗ và hoàn tác, có thể giảm bộ nhớ phụ, tùy cấu trúc dữ liệu.

Một thuật toán có thời gian FPT nhưng bộ nhớ quá lớn theo \(f(k)\) vẫn có thể khó triển khai. Khi công bố thuật toán, nên nêu riêng cận thời gian và cận bộ nhớ.

## 20. Chi phí thực tế của f(k)

Hai thuật toán đều FPT nhưng có thể khác biệt lớn:

\[
T_1=2^kN^2,\qquad
T_2=2^{k^2}N.
\]

Thuật toán thứ hai có số mũ dữ liệu thấp hơn, nhưng phần tham số tăng nhanh hơn nhiều. Với \(k\) nhỏ, nó có thể tốt; với \(k\) lớn hơn, nó có thể trở nên không khả thi.

Khi đánh giá thực nghiệm, nên ghi:

- Giá trị tham số lớn nhất đã thử.
- Kích thước đầu vào tương ứng.
- Thời gian tiền xử lý và thời gian giải riêng.
- Bộ nhớ cực đại.
- Số nút tìm kiếm hoặc số trạng thái động.
- Hằng số triển khai và cách chọn nhánh.

Không nên chỉ ghi “thuật toán FPT nên chạy nhanh”. FPT là một phân loại tiệm cận; hiệu năng thực tế phụ thuộc \(f(k)\), hằng số, dữ liệu và cách cài đặt.

## 21. Đọc và chứng minh một cận FPT

Khi được cho một biểu thức thời gian, hãy thực hiện:

1. Xác định kích thước đầu vào \(N\).
2. Xác định tham số \(k\).
3. Tìm các thừa số chỉ phụ thuộc \(k\).
4. Tìm số mũ của \(N\).
5. Kiểm tra số mũ có cố định khi \(k\) thay đổi không.
6. Kiểm tra hàm tham số có tính được không.
7. Kiểm tra các chi phí bị bỏ qua có thể làm số mũ phụ thuộc \(k\) hay không.
8. Kết luận FPT, XP hoặc “chưa đủ thông tin”.

Ví dụ:

\[
T(N,k)=O(4^k k^3N^2+N^4).
\]

Vì \(k^3\le f(k)\) và \(N^4\) cũng có thể được hấp thụ bằng cách chọn \(f(k)\ge1\), ta có:

\[
T(N,k)=O((4^kk^3+1)N^4).
\]

Do đó, thuật toán là FPT với \(c=4\).

Ngược lại:

\[
T(N,k)=O(N^{k}+k^2N)
\]

không cho cận FPT theo biểu thức đã nêu. Số hạng \(N^k\) có số mũ phụ thuộc \(k\). Nó có thể thuộc XP, nhưng cần xem đầy đủ thuật toán và định nghĩa đầu vào.

## 22. Một số cách thiết kế thuật toán FPT

Nhiều kỹ thuật có thể tạo ra thời gian \(f(k)N^c\):

### 22.1. Bounded search tree

Phân nhánh theo một lựa chọn bắt buộc, đồng thời giảm tham số ở mỗi nhánh. Nếu độ sâu bị chặn bởi \(k\) và số nhánh mỗi nút là hằng số \(b\), số nút có thể bị chặn bởi:

\[
1+b+b^2+\cdots+b^k=O(b^k).
\]

Nếu xử lý mỗi nút trong thời gian đa thức với số mũ cố định, ta thu được một thuật toán FPT.

### 22.2. Quy hoạch động theo tham số cấu trúc

Khi một cấu trúc có decomposition với số trạng thái phụ thuộc \(k\), ta có thể lưu bảng trạng thái kích thước \(f(k)\) tại mỗi vị trí hoặc nút của decomposition. Nếu số vị trí là đa thức theo \(N\), thời gian thường có dạng:

\[
f(k)N^c.
\]

### 22.3. Kernelization

Rút gọn đầu vào về kích thước chỉ phụ thuộc \(k\), sau đó giải phần nhỏ. Phần tiền xử lý phải chạy trong thời gian đa thức và bảo toàn đáp án.

### 22.4. Thuật toán tham số hóa theo cấu trúc

Khai thác một tham số như treewidth, độ rộng đường đi hoặc số đỉnh đặc biệt để giới hạn số trạng thái cần xem xét.

Các kỹ thuật có thể kết hợp. Ví dụ, tiền xử lý tạo kernel, sau đó thuật toán phân nhánh giải kernel.

## 23. Khi tham số lớn, điều gì xảy ra?

Nếu \(k\) tăng theo \(N\), hàm \(f(k)\) có thể làm thuật toán FPT chậm. Ví dụ:

\[
2^kN^2
\]

trở thành thời gian mũ theo \(N\) nếu \(k=\Theta(N)\).

Điều này không mâu thuẫn với tính FPT. FPT không yêu cầu thời gian đa thức khi tham số có thể lớn bằng kích thước đầu vào; nó tách riêng chi phí phụ thuộc tham số để khai thác các trường hợp \(k\) nhỏ.

Một thuật toán FPT có thể kết hợp với thuật toán đa thức khác:

- Nếu \(k\) nhỏ, chạy thuật toán FPT.
- Nếu \(k\) lớn nhưng đầu vào có cấu trúc khác, dùng thuật toán chuyên biệt.
- Nếu không có phương pháp tốt, áp dụng giới hạn tài nguyên và trả về trạng thái chưa giải được trong thời hạn.

Đó là quyết định triển khai, không làm thay đổi định nghĩa lý thuyết.

## 24. FPT không đồng nghĩa với đa thức theo toàn bộ đầu vào

Nếu \(f(k)=2^k\), thời gian:

\[
O(2^kN^3)
\]

không phải là một bảo đảm đa thức theo \(N\) cho mọi đầu vào, vì \(k\) có thể tăng theo \(N\).

Tuy nhiên, khi \(k\) được chặn bởi một hằng số \(k_0\), ta có:

\[
2^k\le2^{k_0},
\]

và thời gian trở thành \(O(N^3)\) với hằng số phụ thuộc \(k_0\). Đây là ý nghĩa của việc thuật toán FPT chạy đa thức theo kích thước dữ liệu khi tham số bị cố định.

Điểm khác biệt là định nghĩa FPT cung cấp một cận đồng đều với hàm \(f(k)\), thay vì cho phép số mũ đa thức thay đổi theo từng giá trị tham số.

## 25. Phân biệt với thuật toán đa thức có số mũ phụ thuộc tham số

Giả sử ta viết:

\[
T(N,k)=O(N^{2k+5}).
\]

Với mọi \(k\) cố định, đây là đa thức theo \(N\). Nhưng không tồn tại hằng số \(c\) độc lập \(k\) sao cho:

\[
N^{2k+5}\le f(k)N^c
\]

cho mọi \(N\), nếu \(f(k)\) chỉ được phụ thuộc \(k\). Khi \(2k+5>c\), tỷ số \(N^{2k+5-c}\) tăng không giới hạn theo \(N\), nên không thể hấp thụ nó vào \(f(k)\).

Đây là cách hình thức để thấy vì sao không thể “đưa phần số mũ thừa” vào hàm tham số. Hàm \(f(k)\) không được phụ thuộc \(N\).

## 26. Một số ví dụ phân loại

Giả sử \(N\) là kích thước đầu vào và \(k\) là tham số:

| Thời gian | Phân loại từ cận đã cho | Lý do |
|---|---|---|
| \(7^kN^2\) | FPT | \(f(k)=7^k,c=2\) |
| \(k!N^5\) | FPT | \(f(k)=k!,c=5\) |
| \(N^{k+3}\) | XP | Số mũ phụ thuộc \(k\) |
| \(k^N\) | Không có dạng FPT/XP chuẩn từ cận này | Tăng theo kích thước đầu vào với cơ số phụ thuộc \(k\) |
| \(2^{k^2}N^4+N^7\) | FPT | Có thể chọn \(f(k)=2^{k^2}+1,c=7\) |
| \(N^{\log k}\) | XP khi \(k\ge2\) và biểu thức được hiểu hợp lệ | Số mũ phụ thuộc \(k\) |
| \(N^3+2^kN\) | FPT | Chọn \(f(k)=2^k+1,c=3\) |

Các phân loại trên áp dụng cho cận thời gian được ghi. Nếu biểu thức chỉ là một cận lỏng, nó có thể chưa phản ánh thuật toán tốt nhất có thể.

## 27. Tính đúng đắn vẫn phải được chứng minh riêng

Một cận thời gian FPT không chứng minh thuật toán trả lời đúng. Với thuật toán phân nhánh, cần chứng minh:

- Mọi lời giải hợp lệ của đầu vào gốc được đại diện trong ít nhất một nhánh.
- Mỗi lời giải được thuật toán trả về thực sự hợp lệ.
- Các điều kiện dừng xử lý đúng.
- Tham số giảm hoặc một đại lượng đo tiến triển ở mỗi bước để bảo đảm thuật toán kết thúc.

Trong Vertex Cover, cạnh \((u,v)\) buộc mọi vertex cover phải chọn \(u\) hoặc \(v\), nên hai nhánh là đầy đủ. Việc xóa các cạnh đã được phủ bảo toàn phần còn lại của bài toán. Đó là cơ sở đúng đắn; cận \(2^k\) chỉ là phân tích số nhánh.

## 28. Giới hạn và rủi ro khi sử dụng FPT

- Hàm \(f(k)\) có thể quá lớn cho giá trị tham số thực tế.
- Một tham số được chọn không phù hợp có thể lớn trên hầu hết dữ liệu.
- Chi phí tìm decomposition, kernel hoặc cấu trúc phụ có thể đáng kể.
- Một cận thời gian lý thuyết có thể bỏ qua hằng số lớn và chi phí bộ nhớ.
- Thuật toán FPT theo tham số này không tự động FPT theo tham số khác.
- Một thuật toán XP không trở thành FPT chỉ vì các thử nghiệm với \(k\) nhỏ chạy nhanh.
- Một cận FPT cho bài toán quyết định không tự động cho thuật toán tối ưu có cùng chi phí nếu việc tìm nghiệm cần thêm bước.

Khi triển khai, cần đo phân phối tham số trên dữ liệu thực tế và xác định vùng giá trị \(k\) mà thuật toán có thể xử lý.

## 29. Những lỗi thường gặp

- **Cho rằng \(n^k\) là FPT vì \(k\) thường nhỏ.** Đây là dạng XP; số mũ của kích thước đầu vào phụ thuộc \(k\).
- **Cho rằng \(f(k)\) phải là đa thức.** Hàm tham số có thể là mũ, giai thừa hoặc tăng nhanh hơn, miễn là chỉ phụ thuộc \(k\) và tính được.
- **Để số mũ ẩn phụ thuộc \(k\).** Ký hiệu \(n^{O(k)}\) không phải cận FPT chuẩn.
- **Đưa một thừa số chứa \(n\) vào \(f(k)\).** Hàm tham số không được phụ thuộc kích thước đầu vào.
- **Coi \(k\) là hằng số trong toàn bộ bài toán.** Tham số là một phần đầu vào; thuật toán cần một cận đồng đều cho mọi \(k\).
- **Nhầm FPT với đa thức theo \(N\).** FPT có thể có phần \(f(k)\) siêu đa thức theo \(k\).
- **Kết luận thuật toán thực dụng chỉ từ nhãn FPT.** Phải xét giá trị \(f(k)\), hằng số và bộ nhớ.
- **Không nêu tham số hóa.** Cùng một bài toán có thể FPT theo tham số này nhưng không có bảo đảm tương tự theo tham số khác.
- **Chỉ đếm số nhánh mà bỏ chi phí mỗi nút.** Phải nhân số nút với chi phí xử lý tại mỗi nút.
- **Không chứng minh tham số giảm.** Nếu nhánh không làm giảm ngân sách hoặc một đại lượng bị chặn, cây tìm kiếm có thể không có độ sâu \(k\).
- **Dùng cận XP để tuyên bố FPT.** Phải đưa được số mũ của \(N\) thành hằng số độc lập với tham số.

## 30. Quy trình đánh giá một thuật toán có phải FPT

Khi đọc hoặc thiết kế thuật toán tham số hóa, hãy làm theo thứ tự:

1. Xác định đầu vào \(x\), kích thước mã hóa \(N\) và tham số \(k\).
2. Nêu ý nghĩa của tham số và vì sao nó phù hợp với bài toán.
3. Chứng minh thuật toán đúng và luôn kết thúc.
4. Đếm số trạng thái, nhánh hoặc lần lặp theo \(k\).
5. Tính chi phí xử lý một trạng thái theo \(N\).
6. Nhân hai phần để có cận tổng.
7. Tách cận thành \(f(k)N^c\).
8. Kiểm tra \(c\) có phải hằng số độc lập với \(k\) không.
9. Phân tích bộ nhớ và chi phí tiền xử lý riêng.
10. Đánh giá liệu \(f(k)\) có phù hợp với phạm vi tham số thực tế không.

Nếu không thể tách cận theo dạng này, ta có thể mới chỉ chứng minh XP hoặc chưa có đủ thông tin để phân loại.

## 31. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa thời gian FPT theo tham số \(k\) là gì?

**Đáp án:** Có dạng \(O(f(k)N^c)\), trong đó \(f\) chỉ phụ thuộc \(k\), còn \(c\) là hằng số không phụ thuộc \(k\) và \(N\).

**Câu 2.** Hàm \(f(k)\) có bắt buộc là đa thức không?

**Đáp án:** Không. Nó có thể là \(2^k\), \(k!\) hoặc một hàm tính được tăng nhanh hơn; điều kiện là nó không phụ thuộc \(N\).

**Câu 3.** Vì sao \(N^k\) thường được xếp vào XP thay vì FPT?

**Đáp án:** Vì số mũ của kích thước đầu vào là \(k\), phụ thuộc tham số. XP cho phép số mũ phụ thuộc tham số, còn FPT yêu cầu số mũ cố định.

**Câu 4.** Thuật toán Vertex Cover phân nhánh theo một cạnh có bao nhiêu nhánh và độ sâu tối đa bao nhiêu?

**Đáp án:** Có tối đa hai nhánh, chọn một trong hai đầu mút của cạnh; mỗi nhánh giảm ngân sách \(k\) một đơn vị nên độ sâu không quá \(k\).

**Câu 5.** Vì sao thời gian \(O(2^k(n+m))\) là FPT?

**Đáp án:** Chọn \(f(k)=2^k\), \(N=n+m\), \(c=1\). Số mũ của kích thước đồ thị không phụ thuộc \(k\).

**Câu 6.** FPT có bảo đảm thuật toán chạy nhanh khi \(k\) lớn không?

**Đáp án:** Không. \(f(k)\) có thể tăng rất nhanh; FPT chủ yếu hữu ích khi tham số nhỏ hoặc vừa trong dữ liệu cần xử lý.

**Câu 7.** Nếu một thuật toán chạy \(O(N^{2k+5})\), có thể đưa \(N^{2k}\) vào \(f(k)\) không?

**Đáp án:** Không, vì \(f(k)\) không được phụ thuộc \(N\). Cận đó có số mũ phụ thuộc tham số nên có dạng XP, chưa chứng minh FPT.

---

FPT tách chi phí thuật toán thành \(f(k)N^c\), trong đó hàm \(f\) hấp thụ phần tăng trưởng theo tham số còn số mũ \(c\) của kích thước đầu vào phải là hằng số độc lập với tham số. Đây là điểm phân biệt FPT với XP: thuật toán \(N^k\) là đa thức khi giữ từng \(k\) cố định nhưng không có một số mũ chung cho mọi \(k\). Thuật toán phân nhánh Vertex Cover minh họa cách đạt FPT bằng cây tìm kiếm có tối đa \(2^k\) nút và chi phí đa thức tại mỗi nút. Nhãn FPT là bảo đảm về dạng tăng trưởng, không phải cam kết thực thi nhanh với mọi \(k\); cần phân tích hàm tham số, chi phí mỗi trạng thái, bộ nhớ và giá trị tham số trong dữ liệu thực tế.
