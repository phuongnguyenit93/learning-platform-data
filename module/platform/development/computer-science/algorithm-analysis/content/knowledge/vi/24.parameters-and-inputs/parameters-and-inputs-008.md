# XP với số mũ của n có thể phụ thuộc tham số

Trong phân tích thuật toán có tham số, một bài toán được mô tả bằng kích thước đầu vào \(n\) và một tham số \(k\) thể hiện cấu trúc hoặc độ khó đặc biệt của trường hợp đang xét. Ví dụ, với bài toán tìm clique trong đồ thị, \(k\) có thể là số đỉnh cần tìm; với bài toán Vertex Cover, \(k\) có thể là kích thước giới hạn của tập đỉnh phủ.

Một thuật toán thuộc lớp **XP** nếu thời gian chạy có dạng:

\[
\boxed{T(n,k)=n^{f(k)}}
\]

với một hàm tính được \(f\) chỉ phụ thuộc tham số \(k\). Khi cố định \(k\), số mũ \(f(k)\) là hằng số, nên thuật toán chạy trong thời gian đa thức theo \(n\). Tuy nhiên, bậc của đa thức có thể tăng theo \(k\).

Đây là điểm cốt lõi: XP bảo đảm tính đa thức cho từng giá trị tham số cố định, nhưng không yêu cầu có một số mũ chung áp dụng cho mọi \(k\). Bài học này định nghĩa XP, so sánh với FPT, phân tích các ví dụ \(k\)-Clique và \(k\)-Vertex-Cover, rồi chỉ ra cách đọc đúng một cận thời gian có số mũ phụ thuộc tham số.

## 1. Bài toán có tham số gồm những gì?

Một bài toán có tham số được biểu diễn bằng cặp:

\[
(I,k),
\]

trong đó \(I\) là thể hiện đầu vào chính, chẳng hạn một đồ thị hoặc một chuỗi; \(k\) là tham số không âm đi kèm thể hiện; và \(n=|I|\) là kích thước mã hóa của đầu vào theo quy ước đang dùng.

Tham số thường đo một đặc điểm có thể làm bài toán dễ hơn khi nhỏ. Ví dụ:

| Bài toán | Đầu vào | Tham số có thể chọn |
|---|---|---|
| \(k\)-Clique | Đồ thị \(G\) | Số đỉnh \(k\) của clique cần tìm |
| \(k\)-Vertex-Cover | Đồ thị \(G\) | Kích thước tối đa \(k\) của tập đỉnh phủ |
| Longest Path parameterized | Đồ thị \(G\) | Độ dài \(k\) của đường đi cần tìm |
| Subset Sum parameterized | Các số và mục tiêu | Một đại lượng cấu trúc như số phần tử được chọn |

Tham số không nhất thiết bằng kích thước đầu vào. Một đồ thị có thể có hàng nghìn đỉnh nhưng câu hỏi chỉ yêu cầu tìm clique kích thước 4. Khi đó \(n\) lớn còn \(k\) nhỏ.

Cần xác định rõ tham số ngay từ đầu. Cùng một bài toán có thể được tham số hóa theo nhiều cách khác nhau và có thể thuộc các lớp độ phức tạp khác nhau tùy cách chọn tham số.

## 2. Vì sao phân tích chỉ theo n đôi khi chưa đủ?

Nếu chỉ dùng \(n\), ta có thể kết luận một thuật toán có thời gian \(O(n^k)\), nhưng số mũ \(k\) lại là một phần của đầu vào. Viết đơn giản \(O(n^k)\) như thể đây là đa thức với bậc cố định có thể gây hiểu nhầm.

Phân tích có tham số tách riêng hai yếu tố:

- \(n\): lượng dữ liệu cần xử lý.
- \(k\): đặc điểm cấu trúc của trường hợp đang xét.

Khi \(k\) nhỏ và cố định, một thuật toán có thời gian \(n^k\) là đa thức theo \(n\). Nhưng nếu \(k\) tăng cùng đầu vào, số mũ cũng tăng và thời gian có thể trở nên rất lớn.

Ví dụ, với cùng \(n\), các cận \(n^3\), \(n^5\) và \(n^{20}\) đều là đa thức theo \(n\) khi số mũ được cố định. Tuy vậy, chi phí của chúng khác nhau rất nhiều. Nếu số mũ là một hàm của tham số, ta cần giữ rõ sự phụ thuộc đó trong ký hiệu.

## 3. Định nghĩa lớp XP

Một bài toán tham số hóa thuộc **XP** nếu tồn tại một thuật toán và một hàm tính được \(f:\mathbb{N}\to\mathbb{N}\) sao cho thời gian chạy bị chặn bởi:

\[
\boxed{T(n,k)=O(n^{f(k)}).}
\]

Một cách diễn đạt tương đương thường dùng là: với mỗi giá trị cố định của \(k\), bài toán có thể giải trong thời gian đa thức theo \(n\), nhưng bậc đa thức được phép phụ thuộc vào \(k\).

Ví dụ:

\[
T(n,k)=O(n^k),
\qquad
T(n,k)=O(n^{k^2}),
\qquad
T(n,k)=O(n^{2^k})
\]

đều có dạng XP vì số mũ chỉ phụ thuộc vào \(k\).

Định nghĩa này đòi hỏi một thuật toán thống nhất xử lý các giá trị \(k\) khác nhau. Không phải mỗi \(k\) được giải bằng một chương trình riêng không liên quan; cùng một thuật toán phải nhận cả thể hiện \(I\) và tham số \(k\).

Có thể hình dung XP là hợp của các lát bài toán theo tham số: khi giữ \(k\) cố định, mỗi lát là một bài toán đa thức. Tuy nhiên, bậc đa thức của lát \(k=2\) có thể khác lát \(k=10\).

## 4. Ý nghĩa của số mũ phụ thuộc tham số

Xét:

\[
T(n,k)=O(n^{f(k)}).
\]

Với một giá trị \(k=k_0\) được cố định, \(f(k_0)\) là một hằng số. Khi đó:

\[
T(n,k_0)=O(n^{c_0}),
\qquad c_0=f(k_0).
\]

Do đó thuật toán là đa thức theo \(n\) trên lát tham số \(k_0\).

Nhưng nếu \(k\) không được cố định, \(f(k)\) có thể tăng. Khi ấy không tồn tại một số mũ hằng \(c\) duy nhất áp dụng cho mọi giá trị tham số.

Ví dụ, nếu \(f(k)=k\), ta có:

| Giá trị tham số | Thời gian theo n |
|---:|---:|
| \(k=2\) | \(O(n^2)\) |
| \(k=3\) | \(O(n^3)\) |
| \(k=5\) | \(O(n^5)\) |
| \(k=10\) | \(O(n^{10})\) |

Mỗi hàng là đa thức khi \(k\) ở hàng đó được giữ cố định. Bậc đa thức tăng khi chuyển sang giá trị tham số lớn hơn.

Vì thế, câu “XP chạy đa thức” phải được hiểu là đa thức theo kích thước đầu vào khi tham số được cố định; không được tự động diễn giải thành một cận đa thức có số mũ chung không phụ thuộc tham số.

## 5. Ví dụ: tìm clique kích thước k bằng vét cạn

Một **clique** trong đồ thị vô hướng là tập đỉnh mà mọi cặp đỉnh trong tập đều có cạnh nối với nhau. Bài toán \(k\)-Clique hỏi đồ thị \(G=(V,E)\) có chứa clique gồm \(k\) đỉnh hay không.

Gọi \(n=|V|\) là số đỉnh. Cách vét cạn đơn giản:

1. Liệt kê mọi tập con gồm đúng \(k\) đỉnh.
2. Với mỗi tập, kiểm tra mọi cặp đỉnh có cạnh nối hay không.
3. Nếu mọi cặp đều có cạnh, trả lời có.
4. Nếu duyệt hết mà không tìm thấy, trả lời không.

Số tập con cần xét là:

\[
\binom{n}{k}.
\]

Mỗi tập có \(\binom{k}{2}=O(k^2)\) cặp cần kiểm tra. Nếu kiểm tra cạnh trong \(O(1)\) bằng bảng kề hoặc cấu trúc tra cứu phù hợp, tổng thời gian là:

\[
O\left(\binom{n}{k}k^2\right)
\subseteq O(n^k k^2).
\]

Với \(k\) cố định, \(k^2\) là hệ số hằng theo \(n\), còn \(n^k\) là đa thức. Vì vậy, thuật toán này chứng minh \(k\)-Clique thuộc XP.

Điểm cần chú ý là số mũ \(k\) phụ thuộc tham số. Khi \(k\) tăng, số tập con cần kiểm tra tăng rất nhanh.

## 6. Mã giả cho thuật toán k-Clique vét cạn

~~~python
from itertools import combinations


def has_k_clique(vertices, edges, k):
    if k == 0:
        return True
    if k > len(vertices):
        return False

    edge_set = set(edges)

    for chosen in combinations(vertices, k):
        is_clique = True

        for i in range(k):
            for j in range(i + 1, k):
                u, v = chosen[i], chosen[j]
                if (u, v) not in edge_set and (v, u) not in edge_set:
                    is_clique = False
                    break
            if not is_clique:
                break

        if is_clique:
            return True

    return False
~~~

Mã giả giả định đồ thị vô hướng và biến edges chứa các cặp đỉnh. Trong triển khai thực tế, nên chuẩn hóa cạnh thành cặp không thứ tự hoặc dùng bảng kề để tránh hai lần kiểm tra \((u,v)\) và \((v,u)\).

Số tập con là \(\binom{n}{k}\), và mỗi tập được kiểm tra trong \(O(k^2)\) phép tra cứu. Do đó:

\[
T(n,k)=O\left(\binom{n}{k}k^2+n+m\right),
\]

với \(m=|E|\) là số cạnh và phần \(n+m\) biểu diễn chi phí đọc/chuẩn bị đồ thị. Bỏ qua phần đọc đầu vào khi tập trung vào bước vét cạn, cận thường được viết \(O(n^k k^2)\).

Mã này là một thuật toán XP. Nó không chứng minh rằng \(k\)-Clique không có thuật toán FPT; để đưa ra kết luận đó cần lập luận phức tạp tham số riêng.

## 7. Ví dụ: Vertex Cover với tham số k

Một **vertex cover** của đồ thị \(G=(V,E)\) là tập đỉnh \(S\subseteq V\) sao cho mỗi cạnh có ít nhất một đầu mút thuộc \(S\).

Bài toán \(k\)-Vertex-Cover hỏi có tồn tại vertex cover kích thước không quá \(k\) hay không.

Cách vét cạn là thử mọi tập đỉnh có kích thước từ 0 đến \(k\). Số tập cần thử:

\[
\sum_{i=0}^{k}\binom{n}{i}.
\]

Với mỗi tập, có thể kiểm tra tất cả cạnh để xác định nó có phủ mọi cạnh hay không. Nếu kiểm tra trong \(O(n+m)\), tổng thời gian:

\[
O\left(
(n+m)\sum_{i=0}^{k}\binom{n}{i}
\right).
\]

Với \(k\le n\), cận thô:

\[
O((n+m)(k+1)n^k)
\]

cho thấy thời gian có số mũ phụ thuộc \(k\). Đây là một thuật toán XP.

Ví dụ này minh họa rằng một thuật toán có thể là đa thức khi \(k\) cố định dù cách vét cạn không thực tế khi \(k\) lớn.

## 8. Một thuật toán FPT cho Vertex Cover

Với Vertex Cover, ta có thể làm tốt hơn vét cạn bằng một thuật toán phân nhánh.

Nếu đồ thị còn một cạnh \((u,v)\), mọi vertex cover hợp lệ phải chọn ít nhất một trong hai đầu mút:

- Nhánh 1: chọn \(u\), giảm ngân sách còn \(k-1\).
- Nhánh 2: chọn \(v\), giảm ngân sách còn \(k-1\).

Nếu không còn cạnh, tập đã chọn là một vertex cover. Nếu còn cạnh nhưng ngân sách bằng 0, không thể hoàn thành.

Cây tìm kiếm có độ sâu tối đa \(k\) và mỗi nút tạo tối đa hai nhánh. Vì vậy số nút là \(O(2^k)\). Nếu mỗi nút xử lý đồ thị trong thời gian đa thức \(O(n+m)\), tổng thời gian:

\[
\boxed{T(n,k)=O(2^k(n+m)).}
\]

Đây là dạng:

\[
f(k)\cdot n^{O(1)}
\]

với số mũ của kích thước đầu vào không phụ thuộc \(k\). Vì vậy thuật toán thuộc lớp FPT.

Ví dụ này cho thấy cùng một bài toán có thể có một thuật toán vét cạn thuộc XP và một thuật toán tốt hơn thuộc FPT. Một cận XP không phải giới hạn tốt nhất mà bài toán có thể đạt được.

## 9. XP khác FPT như thế nào?

Lớp **FPT** (fixed-parameter tractable) yêu cầu thời gian chạy có dạng:

\[
\boxed{T(n,k)=f(k)\cdot n^c,}
\]

trong đó \(f\) là một hàm chỉ phụ thuộc \(k\), còn \(c\) là hằng số không phụ thuộc \(k\).

So sánh:

| Lớp | Dạng thời gian | Phụ thuộc tham số |
|---|---|---|
| XP | \(n^{f(k)}\) | Tham số có thể làm tăng số mũ của \(n\) |
| FPT | \(f(k)n^c\) | Tham số chỉ xuất hiện trong hệ số/hàm nhân, số mũ \(c\) cố định |

Ví dụ:

- \(n^k\) là dạng XP.
- \(2^k n^3\) là dạng FPT.
- \(k!n^2\) là dạng FPT.
- \(n^{k^2}\) là dạng XP.

Một hàm \(f(k)\) trong FPT có thể tăng rất nhanh, chẳng hạn \(2^{2^k}\). Điểm quan trọng không phải hàm theo tham số nhỏ hay lớn, mà là số mũ của \(n\) giữ cố định.

## 10. Vì sao FPT nằm trong XP?

Giả sử một thuật toán chạy trong:

\[
T(n,k)=f(k)n^c,
\]

với \(c\) là hằng số. Với \(n\ge2\), ta có thể viết:

\[
f(k)n^c
\le
n^{c+\lceil\log_2(\max(1,f(k)))\rceil}
\]

sau khi điều chỉnh hằng số thích hợp.

Số mũ mới:

\[
g(k)=c+\lceil\log_2(\max(1,f(k)))\rceil
\]

chỉ phụ thuộc \(k\). Do đó thuật toán FPT cũng có thể được biểu diễn bằng một cận dạng XP.

Vì vậy:

\[
\boxed{\mathrm{FPT}\subseteq\mathrm{XP}.}
\]

Nói cách khác, mọi thuật toán FPT đều là thuật toán XP. Chiều ngược lại không được suy ra từ định nghĩa: một thuật toán XP có thể có số mũ phụ thuộc tham số và chưa cho ta cận FPT.

Việc một thuật toán cụ thể có thời gian \(n^k\) chỉ chứng minh bài toán nằm trong XP. Nó không chứng minh bài toán không thể có một thuật toán khác với thời gian \(f(k)n^c\).

## 11. XP vẫn có thể rất chậm khi tham số tăng

Một thuật toán XP bảo đảm đa thức cho mỗi \(k\) cố định, nhưng bậc đa thức có thể làm thuật toán không thực tế khi \(k\) lớn.

Xét cận:

\[
T(n,k)=n^k.
\]

Nếu \(n=100\):

| k | Số phép toán theo cận |
|---:|---:|
| 2 | \(10^4\) |
| 3 | \(10^6\) |
| 5 | \(10^{10}\) |
| 8 | \(10^{16}\) |

Các con số này bỏ qua hằng số và chi phí cài đặt, nhưng cho thấy sự khác biệt do số mũ phụ thuộc tham số.

Nếu \(k\) là hằng số nhỏ, XP có thể hữu ích. Nếu \(k\) tăng theo kích thước đầu vào, \(n^{f(k)}\) có thể tăng nhanh hơn mọi đa thức có bậc cố định.

Do đó, khi đánh giá một thuật toán XP, không chỉ ghi “đa thức theo \(n\)”; cần nêu rõ hàm số mũ \(f(k)\), miền giá trị tham số dự kiến và kích thước đầu vào thực tế.

## 12. Đọc đúng ký hiệu n mũ f(k)

Khi gặp một cận thời gian, hãy kiểm tra phần nào phụ thuộc tham số:

| Cận | Cách phân loại |
|---|---|
| \(O(n^3)\) | FPT với \(f(k)=1\), nếu cận này đúng đồng đều cho mọi giá trị tham số |
| \(O(n^k)\) | XP; số mũ phụ thuộc \(k\) |
| \(O(n^{k^2})\) | XP; số mũ phụ thuộc \(k\) |
| \(O(3^k n^4)\) | FPT; hệ số theo tham số, số mũ của \(n\) cố định |
| \(O(k!n^2+n^5)\) | FPT; có thể gộp vào \(f(k)n^5\) với \(f(k)\ge1\) |
| \(O(n^{\log k})\) | XP nếu số mũ là hàm tính được của \(k\) |
| \(O(2^n)\) | Không thể kết luận XP chỉ từ biểu thức này nếu \(k\) không xuất hiện và \(n\) là kích thước đầu vào; đây là thời gian mũ theo \(n\) |

Đặc biệt, đừng nhầm:

\[
f(k)n^c
\quad\text{với}\quad
n^{f(k)}.
\]

Ở biểu thức đầu, tham số chỉ làm thay đổi hệ số. Ở biểu thức sau, tham số làm thay đổi bậc đa thức theo kích thước đầu vào.

## 13. XP và các lát bài toán với k cố định

Với mỗi hằng số \(k_0\), xét lát:

\[
Q_{k_0}=\{I\mid (I,k_0)\text{ là thể hiện có câu trả lời YES}\}.
\]

Nếu bài toán thuộc XP, mỗi lát \(Q_{k_0}\) có thuật toán đa thức theo \(n\). Tuy nhiên, số mũ có thể thay đổi khi chọn lát khác.

Ví dụ với \(k\)-Clique vét cạn:

- Lát \(k=2\) có thể kiểm tra mọi cặp đỉnh, thời gian \(O(n^2)\).
- Lát \(k=3\) kiểm tra bộ ba đỉnh, thời gian \(O(n^3)\).
- Lát \(k=5\) kiểm tra bộ năm đỉnh, thời gian \(O(n^5)\).

Mỗi lát là đa thức, nhưng không có một số mũ cố định từ chính thuật toán vét cạn này áp dụng cho mọi \(k\).

Cách nhìn theo lát giúp hiểu chính xác cụm từ “đa thức khi tham số cố định”. Nó cũng giải thích tại sao phân tích có tham số cần giữ riêng \(k\) thay vì gộp mọi thứ thành một biến kích thước.

## 14. Cách chứng minh một bài toán thuộc XP

Để chứng minh một bài toán tham số hóa thuộc XP, có thể làm theo các bước:

1. **Xác định thể hiện và tham số:** viết rõ đầu vào \(I\), kích thước \(n\) và tham số \(k\).
2. **Mô tả thuật toán thống nhất:** thuật toán phải xử lý mọi giá trị \(k\).
3. **Đếm số trường hợp:** chẳng hạn số tập con, cách chọn, cấu hình hoặc trạng thái cần xét.
4. **Tính chi phí mỗi trường hợp:** kiểm tra một cấu hình tốn bao nhiêu thời gian theo \(n,k\).
5. **Nhân hai thành phần:** tổng thời gian là số trường hợp nhân chi phí mỗi trường hợp, cộng tiền xử lý nếu có.
6. **Đưa về dạng XP:** chứng minh tồn tại hàm tính được \(f(k)\) sao cho thời gian \(O(n^{f(k)})\).
7. **Nêu ý nghĩa:** khi \(k\) cố định, thuật toán là đa thức theo \(n\), nhưng số mũ phụ thuộc \(k\).

Ví dụ \(k\)-Clique có \(\binom{n}{k}\) tập cần xét và mỗi tập tốn \(O(k^2)\) để kiểm tra. Vì:

\[
\binom{n}{k}k^2\le n^k k^2,
\]

ta thu được cận XP.

## 15. Những điều một cận XP không chứng minh

Một cận XP là một kết quả về khả năng giải được trong thời gian đa thức khi tham số cố định. Nó không tự động chứng minh:

- Thuật toán chạy nhanh với mọi giá trị \(k\).
- Có một số mũ hằng không phụ thuộc \(k\).
- Không tồn tại thuật toán FPT tốt hơn.
- Bài toán thuộc FPT hoặc không thuộc FPT.
- Hệ số ẩn và chi phí triển khai nhỏ.
- Một đầu vào có \(k\) lớn sẽ giải được trong thời gian thực tế.

Để chứng minh một bài toán không thuộc FPT theo một giả định phức tạp tham số, thường cần các công cụ như giảm tham số bảo toàn cấu trúc và lý thuyết các lớp \(W\). Chỉ việc đưa ra một thuật toán \(n^k\) không đủ để kết luận bài toán không có thuật toán FPT.

Ngược lại, nếu tìm được một thuật toán \(f(k)n^c\), ta có chứng minh FPT trực tiếp và mạnh hơn cận XP.

## 16. Ví dụ so sánh hai thuật toán cho cùng bài toán

Giả sử cùng giải một bài toán tham số hóa và có hai thuật toán:

\[
T_1(n,k)=O(n^k)
\]

và:

\[
T_2(n,k)=O(4^k n^3).
\]

Thuật toán thứ nhất thuộc XP. Thuật toán thứ hai thuộc FPT vì số mũ 3 không phụ thuộc \(k\).

Với \(k\) nhỏ, cả hai có thể có hiệu năng cạnh tranh tùy hằng số và cấu trúc dữ liệu. Khi \(k\) tăng, \(n^k\) làm số mũ theo \(n\) tăng; \(4^k n^3\) giữ phần đa thức theo \(n\) ở bậc 3 nhưng có hệ số tăng theo tham số.

Không thể chỉ nhìn tên lớp để kết luận thời gian chạy thực tế cho một bộ dữ liệu nhỏ. Phân tích lớp cho biết dạng phụ thuộc tiệm cận; benchmark và phân tích hằng số mới giúp đánh giá triển khai cụ thể.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| XP có nghĩa là thời gian đa thức với một bậc cố định. | Số mũ được phép phụ thuộc tham số \(k\). |
| \(n^k\) là FPT vì \(k\) được gọi là tham số. | \(n^k\) là dạng XP; số mũ của \(n\) phụ thuộc \(k\). |
| \(2^k n^3\) không phải đa thức vì có số mũ. | Nó là FPT vì phần \(2^k\) chỉ phụ thuộc tham số, còn số mũ của \(n\) cố định. |
| Mỗi giá trị \(k\) có thể dùng một chương trình riêng thì đủ định nghĩa XP. | Cần một thuật toán thống nhất với cận thời gian có hàm số mũ tính được theo \(k\). |
| Có thuật toán XP nghĩa là bài toán không thể thuộc FPT. | Một bài toán có thể có thuật toán vét cạn XP và một thuật toán FPT tốt hơn. |
| Nếu \(k\) nhỏ trong vài dữ liệu thì cận XP luôn thực tế. | Tính khả thi còn phụ thuộc \(n\), số mũ \(f(k)\), hằng số và chi phí triển khai. |
| XP và FPT là hai lớp không liên quan. | Mọi bài toán FPT đều thuộc XP; XP cho phép số mũ phụ thuộc tham số. |
| Benchmark một vài giá trị \(k\) chứng minh thuật toán thuộc XP. | Phân loại lớp cần một cận lý thuyết đúng cho mọi đầu vào trong miền tham số. |
| Không tìm thấy thuật toán FPT có nghĩa bài toán không thuộc FPT. | Không có thuật toán được tìm thấy không phải chứng minh không tồn tại; cần lập luận độ phức tạp thích hợp. |

XP mô tả các thuật toán có thời gian \(n^{f(k)}\): với mỗi tham số cố định, thời gian là đa thức theo kích thước đầu vào, nhưng bậc đa thức có thể tăng theo tham số. Vét cạn \(k\)-Clique là ví dụ điển hình với thời gian \(O(n^k k^2)\). FPT mạnh hơn ở dạng \(f(k)n^c\), trong đó số mũ \(c\) không phụ thuộc \(k\). Khi đọc một cận tham số, hãy kiểm tra tham số nằm trong hệ số hay trong số mũ của \(n\); đó là khác biệt quyết định giữa hai dạng bảo đảm này.
