# Chi phí tiền xử lý được chia sẻ giữa nhiều truy vấn

Nhiều hệ thống không chỉ giải một truy vấn trên một bộ dữ liệu. Chúng nhận một tập dữ liệu tương đối ổn định, thực hiện một lần chuẩn bị ban đầu, rồi trả lời rất nhiều truy vấn trên cùng dữ liệu đó. Trong tình huống này, đánh giá từng truy vấn riêng lẻ sẽ bỏ qua một phần quan trọng của chi phí: tiền xử lý được thực hiện một lần nhưng lợi ích của nó được chia sẻ cho nhiều lần sử dụng.

Ví dụ, ta có thể sắp xếp một mảng một lần rồi dùng tìm kiếm nhị phân cho hàng nghìn truy vấn; xây dựng chỉ mục cho bảng dữ liệu rồi tra cứu nhiều khóa; tính mảng tổng tiền tố để trả lời truy vấn tổng đoạn; hoặc chạy BFS từ một nguồn cố định để trả lời nhiều câu hỏi về khoảng cách từ nguồn đó.

Nếu dữ liệu có kích thước \(n\), có \(q\) truy vấn và chi phí tiền xử lý là \(P(n)\), còn chi phí trả lời truy vấn thứ \(i\) là \(Q_i(n)\), tổng chi phí có dạng:

\[
\boxed{
T_{\mathrm{total}}(n,q)
=
P(n)+\sum_{i=1}^{q}Q_i(n).
}
\]

Nếu mọi truy vấn có cùng cận \(Q(n)\), ta viết:

\[
T_{\mathrm{total}}(n,q)=P(n)+qQ(n).
\]

Chi phí trung bình trên mỗi truy vấn, khi \(q>0\), là:

\[
\boxed{
T_{\mathrm{per\ query}}(n,q)
=
\frac{P(n)}{q}+Q(n).
}
\]

Khi số truy vấn tăng, phần tiền xử lý phân bổ cho mỗi truy vấn giảm. Tuy nhiên, tiền xử lý không biến mất: nó vẫn phải được trả một lần, và có thể không đáng thực hiện nếu chỉ có ít truy vấn hoặc dữ liệu thay đổi liên tục.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo kích thước đầu vào, số truy vấn, mô hình chi phí và quy mô sử dụng. Ta sẽ mô hình hóa chi phí dùng chung, xác định điểm hòa vốn, so sánh nhiều chiến lược trả lời truy vấn, rồi xem ảnh hưởng của cập nhật dữ liệu, bộ nhớ, I/O và đo thực nghiệm.

Sau bài học, bạn có thể:

- Tách chi phí tiền xử lý một lần khỏi chi phí trả lời từng truy vấn.
- Biểu diễn tổng thời gian theo kích thước dữ liệu \(n\) và số truy vấn \(q\).
- Tính chi phí phân bổ trung bình trên mỗi truy vấn.
- Xác định điều kiện hòa vốn giữa tiền xử lý và phương pháp xử lý trực tiếp.
- So sánh quét tuần tự với sắp xếp, tìm kiếm nhị phân và chỉ mục băm.
- Dùng tổng tiền tố để trả lời nhiều truy vấn tổng đoạn.
- Nhận biết khi tiền xử lý có thể được tái sử dụng và khi cập nhật làm nó lỗi thời.
- Tính cả chi phí xây dựng lại, bộ nhớ và truy cập I/O.
- Phân biệt chi phí trung bình trên cả lô truy vấn với độ trễ của một truy vấn.
- Thiết kế phép đo tách riêng giai đoạn chuẩn bị và giai đoạn phục vụ truy vấn.

## 1. Mô hình dữ liệu và nhiều truy vấn

Giả sử một hệ thống nhận bộ dữ liệu \(D\) có kích thước \(n\). Sau khi dữ liệu được nạp, hệ thống nhận \(q\) truy vấn:

\[
R_1,R_2,\ldots,R_q.
\]

Mỗi truy vấn yêu cầu một kết quả được tính từ \(D\). Ta có hai cách tổ chức tổng quát:

- Xử lý trực tiếp: giải từng truy vấn trên dữ liệu gốc.
- Tiền xử lý: xây dựng một cấu trúc hoặc kết quả phụ từ \(D\), sau đó dùng nó để trả lời truy vấn.

### Chi phí của cách xử lý trực tiếp

Gọi \(B_i(n)\) là chi phí giải trực tiếp truy vấn thứ \(i\). Tổng chi phí là:

\[
T_{\mathrm{direct}}(n,q)
=
\sum_{i=1}^{q}B_i(n).
\]

Nếu mỗi truy vấn có cận \(B(n)\):

\[
T_{\mathrm{direct}}(n,q)=O(qB(n)).
\]

Ví dụ, nếu mỗi truy vấn phải quét toàn bộ mảng \(n\) phần tử, một lô \(q\) truy vấn cần \(O(qn)\) thời gian.

### Chi phí của cách tiền xử lý

Gọi \(P(n)\) là chi phí xây dựng cấu trúc phụ. Sau đó, truy vấn thứ \(i\) có chi phí \(Q_i(n)\):

\[
T_{\mathrm{preprocessed}}(n,q)
=
P(n)+\sum_{i=1}^{q}Q_i(n).
\]

Nếu mỗi truy vấn có cận \(Q(n)\):

\[
T_{\mathrm{preprocessed}}(n,q)
=
O(P(n)+qQ(n)).
\]

Điểm quan trọng là \(P(n)\) xuất hiện một lần trong tổng, còn \(Q(n)\) được nhân với số truy vấn.

### Vì sao cần giữ riêng n và q?

\(n\) mô tả lượng dữ liệu cần chuẩn bị. \(q\) mô tả số lần cấu trúc đã chuẩn bị được sử dụng. Hai hệ thống có cùng \(n\) nhưng số truy vấn khác nhau có thể cần chiến lược khác nhau.

- Khi \(q\) rất nhỏ, quét trực tiếp có thể rẻ hơn.
- Khi \(q\) lớn, đầu tư vào chỉ mục có thể giảm tổng chi phí.
- Khi dữ liệu thường xuyên thay đổi, tiền xử lý có thể phải xây dựng lại nhiều lần.

Một phân tích chỉ viết \(O(n\log n)\) cho bước sắp xếp hoặc \(O(\log n)\) cho một truy vấn sẽ chưa mô tả đầy đủ chi phí của toàn bộ hệ thống.

## 2. Tổng chi phí và chi phí phân bổ trên mỗi truy vấn

Giả sử tiền xử lý tốn \(P(n)\), mỗi truy vấn sau tiền xử lý tốn \(Q(n)\), và có \(q>0\) truy vấn.

Tổng chi phí:

\[
T(n,q)=P(n)+qQ(n).
\]

Chia cho \(q\), chi phí trung bình phân bổ trên một truy vấn là:

\[
\bar T(n,q)
=
\frac{P(n)+qQ(n)}q
=
\frac{P(n)}q+Q(n).
\]

Đại lượng này hữu ích khi đánh giá một lô truy vấn. Nó không có nghĩa mỗi truy vấn riêng lẻ thật sự tốn \(P(n)/q+Q(n)\) thời gian. Trong triển khai, tiền xử lý xảy ra trước; từng truy vấn sau đó chỉ chịu chi phí \(Q(n)\), còn hệ thống chịu chi phí khởi tạo một lần.

### Ví dụ đơn giản

Một cấu trúc cần \(P(n)=1000\) đơn vị công việc để xây dựng. Mỗi truy vấn sau đó tốn \(Q(n)=2\) đơn vị.

| Số truy vấn \(q\) | Tổng chi phí \(1000+2q\) | Chi phí phân bổ mỗi truy vấn |
|---:|---:|---:|
| 1 | 1002 | 1002 |
| 10 | 1020 | 102 |
| 100 | 1200 | 12 |
| 1000 | 3000 | 3 |
| 10000 | 21000 | 2.1 |

Khi \(q\) tăng, phần tiền xử lý phân bổ trên mỗi truy vấn tiến dần về \(0\), còn chi phí truy vấn \(2\) vẫn tồn tại.

### Không được bỏ chi phí khởi tạo khi q nhỏ

Nếu chỉ báo cáo \(Q(n)=2\), ta có thể tạo ấn tượng rằng hệ thống trả lời truy vấn rất rẻ ngay cả khi chỉ có một truy vấn. Trong ví dụ trên, truy vấn đầu tiên phải đi kèm chi phí xây dựng \(1000\). Vì vậy cần báo cáo cả chi phí khởi tạo lẫn chi phí phục vụ sau khởi tạo.

## 3. Điểm hòa vốn giữa hai chiến lược

Giả sử:

- Xử lý trực tiếp mỗi truy vấn tốn \(B(n)\).
- Tiền xử lý tốn \(P(n)\).
- Mỗi truy vấn sau tiền xử lý tốn \(Q(n)\).
- \(Q(n)<B(n)\).

Hai tổng chi phí xấp xỉ:

\[
T_{\mathrm{direct}}=qB(n)
\]

và:

\[
T_{\mathrm{preprocessed}}=P(n)+qQ(n).
\]

Tiền xử lý có lợi về tổng thời gian khi:

\[
P(n)+qQ(n)<qB(n).
\]

Chuyển vế:

\[
P(n)<q(B(n)-Q(n)).
\]

Nếu \(B(n)>Q(n)\), điều kiện hòa vốn là:

\[
\boxed{
q>\frac{P(n)}{B(n)-Q(n)}.
}
\]

Đây là ngưỡng gần đúng dựa trên các cận chi phí. Trong thực tế, hằng số, bộ nhớ, I/O và phân bố truy vấn có thể làm ngưỡng thay đổi.

### Trường hợp không có điểm hòa vốn

Nếu \(Q(n)\geq B(n)\), tiền xử lý vừa tốn chi phí khởi tạo vừa không làm mỗi truy vấn rẻ hơn. Khi đó chiến lược tiền xử lý không có lợi về thời gian theo mô hình này, trừ khi nó cung cấp một yêu cầu khác như độ trễ ổn định, giảm tải I/O hoặc hỗ trợ thêm loại truy vấn.

### Hòa vốn theo bậc tiệm cận

Nếu các chi phí thực tế có bậc tương ứng:

\[
P(n)=\Theta(n\log n),\quad
B(n)=\Theta(n),\quad
Q(n)=\Theta(\log n),
\]

thì điểm hòa vốn có quy mô:

\[
q\approx
\frac{n\log n}{n-\log n}
=
\Theta(\log n)
\]

khi \(n\) đủ lớn, nếu các hằng số ẩn không làm thay đổi thứ tự so sánh tại vùng đang xét. Vì vậy, số truy vấn hòa vốn có bậc \(\Theta(\log n)\); ngưỡng cụ thể vẫn phụ thuộc hằng số thực tế của sắp xếp, quét và tìm kiếm nhị phân.

Các ký hiệu tiệm cận không cho hằng số chính xác. Muốn xác định ngưỡng hòa vốn thực nghiệm, phải đo các phiên bản triển khai trên dữ liệu đại diện.

## 4. Ví dụ: sắp xếp một lần, tìm kiếm nhiều lần

Cho mảng \(A\) gồm \(n\) phần tử và cần trả lời \(q\) truy vấn: một giá trị \(x\) có xuất hiện trong mảng hay không?

### Chiến lược 1: quét tuyến tính mỗi lần

Với mỗi truy vấn, duyệt các phần tử cho đến khi tìm thấy \(x\) hoặc hết mảng.

- Tiền xử lý: \(O(1)\).
- Mỗi truy vấn: \(O(n)\) trong trường hợp xấu nhất.
- Tổng: \(O(qn)\).

Nếu truy vấn thường tìm thấy phần tử sớm, thời gian trung bình thực tế có thể thấp hơn, nhưng cận xấu nhất vẫn tuyến tính.

### Chiến lược 2: sắp xếp một lần rồi tìm kiếm nhị phân

Ta tạo bản sao nếu cần giữ nguyên thứ tự mảng ban đầu, rồi sắp xếp bản sao:

\[
P(n)=O(n\log n).
\]

Sau đó, mỗi truy vấn dùng tìm kiếm nhị phân:

\[
Q(n)=O(\log n).
\]

Tổng chi phí:

\[
\boxed{
T(n,q)=O(n\log n+q\log n).
}
\]

Nếu so với quét tuyến tính trong trường hợp xấu nhất, điểm hòa vốn xấp xỉ nghiệm của:

\[
n\log n+q\log n<qn.
\]

Với \(n\) lớn, số truy vấn cần để bù chi phí sắp xếp có bậc khoảng \(\log n\).

### Ví dụ minh họa

Giả sử \(n=1\,000\,000\). Sắp xếp mảng cần một chi phí đáng kể, nhưng sau đó mỗi truy vấn chỉ cần khoảng vài chục bước so sánh nhị phân. Nếu chỉ có một truy vấn, quét tuyến tính có thể đơn giản và rẻ hơn. Nếu có hàng nghìn hoặc hàng triệu truy vấn, sắp xếp một lần thường có lợi.

### Điều kiện đúng đắn

Sắp xếp không làm mất phần tử. Tìm kiếm nhị phân trả lời đúng nếu mảng đã được sắp xếp theo cùng thứ tự mà phép so sánh truy vấn sử dụng.

Nếu mảng chứa phần tử trùng nhau, truy vấn tồn tại vẫn đúng. Nếu cần trả về tất cả vị trí ban đầu của một giá trị, phải lưu ánh xạ từ giá trị đã sắp xếp về vị trí gốc hoặc thiết kế chỉ mục phù hợp.

## 5. Ví dụ: xây dựng chỉ mục băm

Giả sử dữ liệu gồm \(n\) bản ghi, mỗi bản ghi có một khóa. Ta cần tìm bản ghi theo khóa trong nhiều truy vấn.

### Không có chỉ mục

Mỗi truy vấn quét lần lượt các bản ghi:

\[
B(n)=O(n)
\]

trong trường hợp xấu nhất.

Với \(q\) truy vấn:

\[
T_{\mathrm{direct}}=O(qn).
\]

### Có chỉ mục băm

Ta xây dựng bảng băm ánh xạ khóa tới bản ghi:

- Xây dựng chỉ mục: \(P(n)=O(n)\) kỳ vọng với giả thiết băm và xử lý va chạm phù hợp.
- Tra cứu: \(Q(n)=O(1)\) kỳ vọng.
- Tổng: \(O(n+q)\) kỳ vọng.

Đây là phân tích kỳ vọng, không phải bảo đảm xấu nhất cho mọi hàm băm và mọi dữ liệu. Nếu khóa bị phân bố bất lợi hoặc hàm băm kém, va chạm có thể làm truy vấn chậm hơn.

### Chi phí bộ nhớ

Chỉ mục băm cần bộ nhớ phụ \(O(n)\) để lưu khóa, tham chiếu hoặc bản ghi. Nếu dữ liệu gốc đã chiếm gần hết giới hạn bộ nhớ, chi phí này có thể khiến chiến lược không khả thi.

### Khi nào chỉ mục băm phù hợp?

- Truy vấn chủ yếu là tìm khóa chính xác.
- Dữ liệu ít thay đổi hoặc cập nhật có thể duy trì chỉ mục.
- Có đủ bộ nhớ cho cấu trúc phụ.
- Chấp nhận phân tích kỳ vọng của thời gian tra cứu.

Nếu cần truy vấn theo khoảng, tiền tố hoặc thứ tự, chỉ mục cây cân bằng hay mảng đã sắp xếp có thể phù hợp hơn.

## 6. Ví dụ: tổng tiền tố cho truy vấn tổng đoạn

Cho mảng số:

\[
A[1],A[2],\ldots,A[n].
\]

Ta cần trả lời nhiều truy vấn: tính tổng các phần tử từ vị trí \(l\) đến \(r\).

### Quét trực tiếp

Mỗi truy vấn tính:

\[
A[l]+A[l+1]+\cdots+A[r].
\]

Chi phí là \(O(r-l+1)\), tối đa \(O(n)\). Với \(q\) truy vấn, tổng thời gian xấu nhất là \(O(qn)\).

### Tiền xử lý tổng tiền tố

Định nghĩa:

\[
P[0]=0,
\qquad
P[i]=P[i-1]+A[i].
\]

Ta tính toàn bộ mảng \(P\) trong một lượt:

\[
P(n)=O(n).
\]

Sau đó:

\[
\boxed{
\operatorname{sum}(l,r)=P[r]-P[l-1].
}
\]

Mỗi truy vấn chỉ cần một phép trừ:

\[
Q(n)=O(1).
\]

Tổng chi phí:

\[
\boxed{
T(n,q)=O(n+q).
}
\]

### Pseudocode

~~~text
BUILD-PREFIX-SUM(A):
    P[0] = 0
    for i = 1 to n:
        P[i] = P[i - 1] + A[i]
    return P

RANGE-SUM(P, l, r):
    require 1 <= l <= r <= n
    return P[r] - P[l - 1]
~~~

### Chứng minh công thức

Theo định nghĩa:

\[
P[r]=\sum_{i=1}^{r}A[i],
\qquad
P[l-1]=\sum_{i=1}^{l-1}A[i].
\]

Lấy hiệu sẽ triệt tiêu các phần tử trước \(l\):

\[
P[r]-P[l-1]
=
\sum_{i=l}^{r}A[i].
\]

### Điều cần lưu ý

- Dùng kiểu số đủ rộng để tránh tràn khi tổng lớn.
- Nếu mảng thay đổi, các tổng tiền tố phía sau vị trí cập nhật có thể cần sửa.
- Nếu chỉ có một vài truy vấn ngắn, quét trực tiếp có thể ít tốn công hơn.
- Nếu cần truy vấn tổng và cập nhật điểm xen kẽ, Fenwick tree hoặc segment tree có thể phù hợp hơn.

## 7. Ví dụ: BFS một lần cho nhiều truy vấn từ cùng nguồn

Cho đồ thị \(G=(V,E)\) và một nguồn \(s\). Ta cần trả lời nhiều câu hỏi về khoảng cách ngắn nhất không trọng số từ \(s\) tới các đỉnh đích \(t_1,\ldots,t_q\).

### Chạy BFS riêng cho từng truy vấn

Mỗi lần BFS có thời gian:

\[
O(|V|+|E|).
\]

Nếu chạy lại cho mỗi đích, tổng thời gian:

\[
O(q(|V|+|E|)).
\]

### Tiền xử lý khoảng cách một lần

Chạy BFS từ nguồn \(s\), lưu mảng \(dist[v]\):

- Tiền xử lý: \(O(|V|+|E|)\).
- Mỗi truy vấn: tra \(dist[t_i]\) trong \(O(1)\).
- Tổng: \(O(|V|+|E|+q)\).

Pseudocode:

~~~text
PREPROCESS-SOURCE-DISTANCES(G, s):
    for each vertex v:
        dist[v] = INFINITY

    dist[s] = 0
    queue.push(s)

    while queue is not empty:
        u = queue.pop()
        for each neighbor v of u:
            if dist[v] == INFINITY:
                dist[v] = dist[u] + 1
                queue.push(v)

    return dist

QUERY-DISTANCE(dist, t):
    return dist[t]
~~~

### Phạm vi tái sử dụng

BFS một lần trả lời nhanh các truy vấn có cùng nguồn \(s\). Nếu truy vấn thay đổi nguồn liên tục, một mảng khoảng cách duy nhất không đủ. Có thể:

- Chạy BFS cho mỗi nguồn khác nhau.
- Lưu kết quả theo các nguồn thường gặp.
- Dùng thuật toán all-pairs nếu số đỉnh đủ nhỏ và số truy vấn rất lớn.
- Chọn cấu trúc phù hợp với loại đồ thị và yêu cầu truy vấn.

Tiền xử lý chỉ có ích khi nó phục vụ đúng họ truy vấn đã được chuẩn bị.

## 8. Một số dạng tiền xử lý dùng chung

| Cấu trúc hoặc phép chuẩn bị | Chi phí tiền xử lý điển hình | Chi phí truy vấn điển hình | Loại truy vấn |
|---|---:|---:|---|
| Mảng đã sắp xếp | \(O(n\log n)\) | \(O(\log n)\) | Tìm kiếm, cận dưới, cận trên |
| Bảng băm | \(O(n)\) kỳ vọng | \(O(1)\) kỳ vọng | Tra cứu khóa chính xác |
| Tổng tiền tố | \(O(n)\) | \(O(1)\) | Tổng đoạn tĩnh |
| Bảng sparse table | \(O(n\log n)\) | \(O(1)\) cho phép toán idempotent phù hợp | Min/max đoạn tĩnh |
| BFS từ một nguồn | \(O(V+E)\) | \(O(1)\) | Khoảng cách từ nguồn cố định |
| Khoảng cách mọi cặp bằng Floyd–Warshall | \(O(V^3)\) | \(O(1)\) | Khoảng cách giữa hai đỉnh bất kỳ |

Các cận trong bảng phụ thuộc mô hình và điều kiện bài toán. Ví dụ, sparse table hỗ trợ truy vấn min/max đoạn tĩnh trong \(O(1)\) nhờ tính chất idempotent của phép min/max; không thể dùng cùng công thức cho mọi phép toán kết hợp.

### Chọn cấu trúc theo mẫu truy vấn

Không nên xây dựng cấu trúc phức tạp chỉ vì nó có truy vấn nhanh. Trước hết cần biết:

- Truy vấn là tìm chính xác, tìm theo khoảng, tổng đoạn hay đường đi?
- Dữ liệu có thay đổi không?
- Có bao nhiêu truy vấn?
- Có thể lưu cấu trúc phụ trong bộ nhớ không?
- Cần độ trễ xấu nhất hay chấp nhận thời gian kỳ vọng?

Một chỉ mục rất nhanh cho truy vấn chính xác có thể không hỗ trợ tốt truy vấn theo tiền tố. Một cấu trúc trả lời truy vấn đoạn nhanh có thể cần cập nhật đắt.

## 9. Dữ liệu tĩnh và dữ liệu có cập nhật

Mô hình chi phí tiền xử lý dùng chung thường giả định dữ liệu ổn định trong suốt một lô truy vấn. Nếu dữ liệu thay đổi, cấu trúc phụ có thể không còn đúng.

### Dữ liệu tĩnh

Dữ liệu được nạp, tiền xử lý một lần rồi chỉ đọc. Đây là trường hợp thuận lợi nhất:

\[
T=P(n)+qQ(n).
\]

Ví dụ: bộ dữ liệu phân tích, danh mục sản phẩm chốt theo ngày, đồ thị cố định hoặc mảng chỉ đọc.

### Dữ liệu cập nhật theo lô

Nếu dữ liệu thay đổi sau mỗi lô, ta có thể xây dựng lại chỉ mục một lần cho lô mới. Với \(b\) lô, mỗi lô có \(q_j\) truy vấn và dữ liệu kích thước \(n_j\):

\[
T_{\mathrm{total}}
=
\sum_{j=1}^{b}
\left(P(n_j)+q_jQ(n_j)\right).
\]

Không được chia một chi phí tiền xử lý duy nhất cho tất cả truy vấn nếu cấu trúc phải được xây dựng lại nhiều lần.

### Dữ liệu cập nhật liên tục

Nếu mỗi cập nhật làm thay đổi dữ liệu, có ba hướng:

1. Cập nhật trực tiếp cấu trúc phụ.
2. Ghi nhận thay đổi và xử lý bù khi truy vấn.
3. Xây dựng lại cấu trúc theo chu kỳ hoặc khi số thay đổi đạt ngưỡng.

Gọi \(U(n)\) là chi phí cập nhật cấu trúc. Với \(u\) lần cập nhật và \(q\) truy vấn, một mô hình đơn giản là:

\[
T(n,u,q)
=
P(n)+uU(n)+qQ(n).
\]

Nếu cấu trúc không hỗ trợ cập nhật, \(U(n)\) có thể gần bằng chi phí xây dựng lại \(P(n)\). Khi đó phải tính chi phí này vào tổng.

### Ví dụ tổng tiền tố

Sau khi thay đổi \(A[j]\) một lượng \(\Delta\), mọi tổng tiền tố \(P[i]\) với \(i\geq j\) đều thay đổi. Cập nhật trực tiếp có thể tốn \(O(n)\). Fenwick tree hỗ trợ cập nhật điểm và truy vấn tổng tiền tố trong \(O(\log n)\), đổi lại truy vấn tổng đoạn cũng mất \(O(\log n)\) thay vì \(O(1)\).

Lựa chọn tốt phụ thuộc tỷ lệ giữa truy vấn và cập nhật.

## 10. Nhiều loại truy vấn dùng chung một lần chuẩn bị

Một cấu trúc có thể hỗ trợ nhiều loại truy vấn. Khi đó, chi phí tiền xử lý được chia sẻ giữa các loại, nhưng mỗi loại có chi phí riêng.

Giả sử có \(r\) loại truy vấn. Loại \(j\) xuất hiện \(q_j\) lần và tốn \(Q_j(n)\) sau tiền xử lý. Tổng chi phí:

\[
\boxed{
T(n,q_1,\ldots,q_r)
=
P(n)+\sum_{j=1}^{r}q_jQ_j(n).
}
\]

Ví dụ, một mảng đã sắp xếp có thể hỗ trợ:

- Kiểm tra một giá trị có tồn tại.
- Tìm vị trí đầu tiên không nhỏ hơn \(x\).
- Đếm số phần tử trong đoạn giá trị \([a,b]\).
- Trả về phần tử nhỏ nhất lớn hơn hoặc bằng một ngưỡng.

Các truy vấn có thể dùng chung thứ tự đã xây dựng. Tuy nhiên, một số yêu cầu như trả về tất cả bản ghi khớp có chi phí ít nhất tỷ lệ với kích thước đầu ra.

### Chi phí đầu ra

Nếu truy vấn phải trả về \(r_i\) phần tử, chỉ riêng việc ghi các phần tử đó đã cần:

\[
\Omega(r_i)
\]

thời gian trong mô hình xuất tuần tự. Vì vậy, một truy vấn liệt kê kết quả không thể luôn được mô tả là \(O(1)\), ngay cả khi tìm được vị trí bắt đầu trong \(O(\log n)\).

Cần tách:

\[
Q_i(n)=Q_{\mathrm{locate}}(n)+O(r_i).
\]

## 11. Chi phí bộ nhớ của cấu trúc dùng chung

Tiền xử lý thường tạo ra dữ liệu phụ. Gọi \(S_P(n)\) là bộ nhớ của cấu trúc được xây dựng và \(S_Q(n)\) là bộ nhớ tạm trong lúc trả lời truy vấn.

Tổng bộ nhớ có thể mô tả:

\[
S_{\mathrm{total}}(n,q)
=
S_D(n)+S_P(n)+S_Q(n),
\]

trong đó \(S_D(n)\) là bộ nhớ lưu dữ liệu gốc.

Số truy vấn \(q\) không nhất thiết làm tăng bộ nhớ nếu xử lý từng truy vấn tuần tự. Nhưng nếu hệ thống xử lý đồng thời nhiều truy vấn, cần cộng bộ nhớ tạm của các truy vấn đang hoạt động.

### Ví dụ

- Tổng tiền tố: thêm \(O(n)\) số.
- Mảng đã sắp xếp: thêm \(O(n)\) phần tử nếu cần bản sao.
- Bảng băm: thêm \(O(n)\) mục chỉ mục, có thể có hệ số bộ nhớ lớn.
- BFS một nguồn: thêm \(O(V)\) cho khoảng cách và hàng đợi.
- Floyd–Warshall: lưu ma trận khoảng cách \(O(V^2)\).

Một cấu trúc làm truy vấn nhanh hơn có thể không phù hợp nếu nó nhân đôi hoặc nhân nhiều lần bộ nhớ cần thiết.

### Bộ nhớ và thời gian có thể đổi chỗ

Có hệ thống lưu kết quả đã tính để tránh tính lại. Cách này giảm thời gian truy vấn lặp nhưng tăng bộ nhớ. Cần xác định liệu kết quả được lưu toàn bộ, lưu theo bộ nhớ đệm có giới hạn hay chỉ lưu một phần.

## 12. Chi phí I/O và bộ nhớ đệm

Trong dữ liệu lớn, chi phí đọc và ghi có thể chiếm phần lớn thời gian. Một phép tiền xử lý có thể cần đọc toàn bộ dữ liệu một lần, sắp xếp ngoài hoặc ghi chỉ mục xuống đĩa.

Gọi:

- \(I_P(n)\): số khối I/O trong tiền xử lý.
- \(I_Q(n)\): số khối I/O cho một truy vấn.
- \(B\): số bản ghi hoặc byte trong một khối I/O.

Một mô hình tổng quát có thể tách:

\[
T_{\mathrm{I/O}}
=
I_P(n)+qI_Q(n)
\]

nếu mỗi đại lượng đang đo số khối truyền và các truy vấn có chi phí tương tự.

### Vì sao chỉ đếm phép toán RAM có thể gây hiểu lầm?

Một chỉ mục có thể cần \(O(1)\) phép tính CPU nhưng phải đọc một trang đĩa ngẫu nhiên. Một lần quét tuần tự có thể đọc nhiều bản ghi hơn nhưng tận dụng đọc trước và truy cập tuần tự hiệu quả hơn.

Do đó, trong hệ thống ngoài bộ nhớ, hãy đo riêng:

- Số lần đọc/ghi khối.
- Kích thước chỉ mục.
- Tính tuần tự hay ngẫu nhiên của truy cập.
- Tỷ lệ cache hit.
- Chi phí nạp dữ liệu ban đầu.

### Cache và chi phí dùng chung

Một truy vấn đầu tiên có thể làm dữ liệu được đưa vào cache. Các truy vấn sau trên cùng vùng dữ liệu có thể nhanh hơn. Đây là một dạng lợi ích dùng chung, nhưng không nên nhầm nó với tiền xử lý thuật toán có bảo đảm. Cache có thể bị thay thế, bị xóa hoặc chịu tải từ tiến trình khác.

Khi đo, cần phân biệt trạng thái cache lạnh và cache nóng.

## 13. Tiền xử lý từng phần và xây dựng lười

Không phải lúc nào cũng cần xây dựng toàn bộ cấu trúc ngay từ đầu. Nếu chỉ một phần dữ liệu được truy vấn, có thể dùng tiền xử lý lười (lazy preprocessing).

### Xây dựng lười

Khi một truy vấn đầu tiên cần một phần cấu trúc, hệ thống xây dựng phần đó rồi lưu lại. Các truy vấn sau tái sử dụng kết quả.

Gọi \(P_j\) là chi phí xây dựng phần \(j\), và \(q_j\) là số truy vấn sử dụng phần đó. Tổng chi phí:

\[
T=
\sum_j P_j+
\sum_i Q_i.
\]

Chỉ những phần thực sự được yêu cầu mới phát sinh chi phí xây dựng.

### Ví dụ

Một đồ thị có nhiều thành phần hoặc nhiều nguồn truy vấn tiềm năng. Thay vì chạy BFS từ mọi đỉnh ngay khi nạp dữ liệu, hệ thống có thể chạy BFS từ một nguồn khi nguồn đó được truy vấn lần đầu, rồi lưu mảng khoảng cách cho những lần sau.

Cách này tiết kiệm công việc nếu chỉ một số ít nguồn được sử dụng. Nếu hầu hết nguồn đều được truy vấn, việc xây dựng lười có thể cuối cùng tốn gần bằng tiền xử lý toàn bộ, cộng thêm chi phí quản lý cache.

### Giới hạn cache

Nếu bộ nhớ chỉ đủ lưu kết quả cho một số nguồn, hệ thống có thể phải loại bỏ kết quả cũ. Khi một nguồn bị yêu cầu lại sau khi bị loại, chi phí tiền xử lý phát sinh lần nữa. Khi đó, mô hình cần tính số lần xây dựng lại, không chỉ số nguồn phân biệt.

## 14. Tiền xử lý song song

Tiền xử lý có thể được chia cho nhiều lõi hoặc máy, nhưng chi phí tổng công việc và thời gian hoàn thành không giống nhau.

Gọi \(W_P(n)\) là tổng công việc tiền xử lý, \(D_P(n)\) là độ sâu hoặc đường găng. Trên \(p\) bộ xử lý, thời gian song song thường bị chặn dưới bởi:

\[
T_P(n,p)\geq
\max\left(\frac{W_P(n)}p,D_P(n)\right).
\]

Nếu tiền xử lý song song giảm thời gian khởi tạo, điểm hòa vốn theo thời gian thực có thể khác điểm hòa vốn theo tổng số phép toán.

Tuy nhiên, cần tính:

- Chi phí chia dữ liệu.
- Đồng bộ giữa các luồng.
- Truyền dữ liệu giữa máy.
- Xung đột ghi vào cấu trúc dùng chung.
- Chi phí hợp nhất các phần kết quả.

Không được chia đơn giản \(P(n)\) cho số lõi nếu thuật toán không có khả năng song song hóa hoàn toàn.

## 15. Phân biệt chi phí chia sẻ với phân tích khấu hao

Hai khái niệm có liên quan nhưng khác nhau.

### Tiền xử lý dùng chung

Một giai đoạn chuẩn bị chạy trước một lô truy vấn. Chi phí đó được phân bổ trên nhiều truy vấn:

\[
\frac{P(n)}q+Q(n).
\]

Mô hình thường giả định cấu trúc được xây dựng xong rồi được tái sử dụng.

### Phân tích khấu hao

Phân tích khấu hao nghiên cứu chuỗi thao tác trên một cấu trúc dữ liệu có trạng thái thay đổi. Một thao tác đắt có thể được bù bởi nhiều thao tác rẻ trong cùng chuỗi. Các phương pháp tổng chi phí, kế toán và thế năng thường được dùng.

Ví dụ, mảng động đôi khi phải sao chép toàn bộ phần tử khi mở rộng, nhưng chi phí trung bình khấu hao của thao tác thêm phần tử vẫn là \(O(1)\).

### Không gọi mọi chi phí trung bình là khấu hao

Nếu ta sắp xếp dữ liệu một lần rồi trả lời nhiều truy vấn, đây là phân tích chi phí khởi tạo được chia sẻ. Nó không tự động là phân tích khấu hao của một cấu trúc dữ liệu. Nếu truy vấn làm thay đổi cấu trúc và chi phí các thao tác phụ thuộc lịch sử, lúc đó phân tích khấu hao có thể phù hợp.

## 16. Đo thực nghiệm: báo cáo riêng khởi tạo và truy vấn

Để so sánh hai chiến lược, không nên chỉ đo tổng thời gian mà không ghi lại số truy vấn. Một báo cáo hữu ích tách:

- Thời gian nạp dữ liệu.
- Thời gian tiền xử lý.
- Thời gian phục vụ truy vấn.
- Số truy vấn và phân bố loại truy vấn.
- Bộ nhớ đỉnh và kích thước cấu trúc phụ.
- Chi phí cập nhật hoặc xây dựng lại.
- Thời gian trung bình, trung vị và các phân vị đuôi nếu độ trễ quan trọng.

### Thí nghiệm theo q

Giữ kích thước dữ liệu \(n\) cố định, thay đổi \(q\). Với mỗi giá trị \(q\), đo:

\[
T_{\mathrm{total}}(n,q)
\]

và:

\[
T_{\mathrm{per\ query}}(n,q)
=
\frac{T_{\mathrm{total}}(n,q)}q.
\]

Nếu mô hình tiền xử lý đúng, phần khởi tạo phân bổ trên mỗi truy vấn sẽ giảm khi \(q\) tăng. Tuy nhiên, nếu cache, cập nhật hoặc tải đồng thời thay đổi, đường đo có thể không khớp mô hình đơn giản.

### Đo truy vấn lạnh và nóng

- Truy vấn lạnh có thể chịu chi phí nạp trang hoặc khởi tạo cache.
- Truy vấn nóng có thể tận dụng dữ liệu đã có trong bộ nhớ.
- Một lô truy vấn thực tế thường chứa cả hai trạng thái.

Hãy đo đúng trạng thái mà ứng dụng sẽ sử dụng. Không so sánh một phương pháp với cache nóng với phương pháp khác trong cache lạnh.

### Seed và khả năng tái lập

Nếu truy vấn hoặc dữ liệu thử nghiệm được tạo ngẫu nhiên, hãy ghi lại seed, kích thước dữ liệu, phân bố khóa và số truy vấn. Dùng cùng một tập truy vấn khi so sánh các chiến lược để giảm nhiễu do dữ liệu khác nhau.

### Không chỉ đo trung bình

Một hệ thống có thể có tổng thông lượng tốt nhưng một số truy vấn rất chậm. Nếu yêu cầu dịch vụ quan tâm đến độ trễ, hãy báo cáo thêm trung vị, phân vị 95/99 và thời gian truy vấn đầu tiên sau khi khởi tạo.

## 17. Quy trình chọn chiến lược cho nhiều truy vấn

Khi thiết kế hệ thống, hãy đi theo trình tự:

1. **Mô tả dữ liệu:** xác định kích thước \(n\), cách mã hóa và dữ liệu có tĩnh hay không.
2. **Mô tả truy vấn:** xác định các loại truy vấn và chi phí xử lý trực tiếp \(B_i(n)\).
3. **Ước lượng số lượng:** xác định số truy vấn \(q_i\) của mỗi loại trong một lô hoặc vòng đời dữ liệu.
4. **Đề xuất tiền xử lý:** chọn sắp xếp, chỉ mục, tổng tiền tố, bảng khoảng cách hoặc cấu trúc khác.
5. **Tính chi phí xây dựng:** xác định \(P(n)\), kể cả sao chép, đọc và ghi dữ liệu.
6. **Tính chi phí truy vấn:** xác định \(Q_i(n)\) và chi phí đầu ra.
7. **Tính tổng:** dùng \(P(n)+\sum_iq_iQ_i(n)\).
8. **So sánh trực tiếp:** đối chiếu với \(\sum_iq_iB_i(n)\).
9. **Tìm điểm hòa vốn:** xác định số truy vấn tối thiểu để bù chi phí khởi tạo.
10. **Tính bộ nhớ:** cộng dữ liệu gốc, chỉ mục, cache và vùng tạm.
11. **Xử lý cập nhật:** tính chi phí cập nhật hoặc xây dựng lại.
12. **Đo thực nghiệm:** thử nhiều giá trị \(n,q\) và phân bố truy vấn đại diện.

### Mẫu trình bày phân tích

“Dữ liệu có kích thước \(n\). Ta xây dựng cấu trúc \(I\) trong \(P(n)\) thời gian. Mỗi truy vấn sau đó được trả lời trong \(Q(n)\), và có \(q\) truy vấn. Vì vậy:

\[
T(n,q)=P(n)+qQ(n).
\]

Chiến lược trực tiếp cần \(qB(n)\). Tiền xử lý có lợi khi:

\[
q>\frac{P(n)}{B(n)-Q(n)}
\]

với điều kiện \(B(n)>Q(n)\). Ngoài thời gian, cấu trúc \(I\) dùng \(S_I(n)\) bộ nhớ và cần được cập nhật hoặc xây dựng lại khi dữ liệu thay đổi.”

## 18. Những lỗi thường gặp

**Chỉ báo cáo chi phí truy vấn.** Cần cộng chi phí tiền xử lý nếu nó được thực hiện trong vòng đời đang đánh giá.

**Nhân chi phí tiền xử lý với q.** Nếu cấu trúc chỉ được xây dựng một lần, \(P(n)\) xuất hiện một lần, không phải \(qP(n)\).

**Chia chi phí tiền xử lý cho q rồi coi đó là độ trễ thật của từng truy vấn.** Đây chỉ là chi phí phân bổ trung bình trên cả lô; truy vấn đầu tiên vẫn phải chờ cấu trúc được xây dựng.

**Bỏ qua điểm hòa vốn.** Một cấu trúc nhanh hơn sau khởi tạo chưa chắc có lợi nếu số truy vấn quá ít.

**Giả định mọi truy vấn có cùng chi phí.** Truy vấn liệt kê nhiều kết quả, truy vấn cache miss hoặc truy vấn theo vùng có thể tốn chi phí khác nhau.

**Bỏ qua cập nhật dữ liệu.** Chỉ mục hoặc tổng tiền tố có thể lỗi thời. Phải tính chi phí duy trì hoặc xây dựng lại.

**Bỏ qua bộ nhớ phụ.** Chỉ mục nhanh có thể cần thêm \(O(n)\) hoặc nhiều hơn bộ nhớ.

**Không tính chi phí đầu ra.** Trả về \(r\) bản ghi cần ít nhất \(\Omega(r)\) thao tác xuất trong mô hình tuần tự.

**Nhầm thời gian kỳ vọng với cận xấu nhất.** Tra cứu bảng băm thường có phân tích kỳ vọng; không nên trình bày như bảo đảm xấu nhất nếu chưa chứng minh.

**Đánh giá I/O như phép toán RAM.** Một lần truy cập ngẫu nhiên trên đĩa có thể đắt hơn nhiều phép tính CPU.

**Đo cache không nhất quán.** So sánh cache lạnh với cache nóng tạo kết quả sai lệch.

**Gọi chi phí chia sẻ là phân tích khấu hao.** Tiền xử lý một lần cho lô truy vấn và chuỗi thao tác trạng thái thay đổi là hai mô hình khác nhau.

## 19. Bài tập tự kiểm tra

### Bài 1 — Tổng chi phí

Tiền xử lý tốn \(P(n)\), mỗi truy vấn tốn \(Q(n)\), có \(q\) truy vấn giống nhau. Viết tổng chi phí.

**Đáp án:**

\[
T(n,q)=P(n)+qQ(n).
\]

### Bài 2 — Chi phí phân bổ

Với \(q>0\), chi phí trung bình phân bổ trên mỗi truy vấn là bao nhiêu?

**Đáp án:**

\[
\frac{P(n)}q+Q(n).
\]

### Bài 3 — Điểm hòa vốn

Xử lý trực tiếp tốn \(B(n)\) mỗi truy vấn, tiền xử lý tốn \(P(n)\), sau tiền xử lý mỗi truy vấn tốn \(Q(n)\). Khi nào tiền xử lý có lợi?

**Đáp án:** Khi \(B(n)>Q(n)\) và:

\[
q>\frac{P(n)}{B(n)-Q(n)}.
\]

### Bài 4 — Tổng tiền tố

Xây dựng tổng tiền tố trên mảng \(n\) phần tử tốn \(O(n)\), mỗi truy vấn tổng đoạn tốn \(O(1)\). Tổng thời gian cho \(q\) truy vấn là bao nhiêu?

**Đáp án:** \(O(n+q)\).

### Bài 5 — Sắp xếp và tìm kiếm

Sắp xếp mảng tốn \(O(n\log n)\), mỗi tìm kiếm nhị phân tốn \(O(\log n)\). Viết tổng thời gian cho \(q\) truy vấn.

**Đáp án:**

\[
O(n\log n+q\log n).
\]

### Bài 6 — Bảng băm

Xây dựng bảng băm tốn \(O(n)\) kỳ vọng, mỗi tra cứu tốn \(O(1)\) kỳ vọng. Tổng chi phí kỳ vọng của \(q\) truy vấn là gì?

**Đáp án:** \(O(n+q)\) kỳ vọng, với giả thiết băm phù hợp.

### Bài 7 — BFS dùng chung

Một BFS từ nguồn cố định tốn \(O(V+E)\), mỗi truy vấn khoảng cách từ nguồn đó tốn \(O(1)\). Có \(q\) đích truy vấn. Tổng thời gian là bao nhiêu?

**Đáp án:** \(O(V+E+q)\).

### Bài 8 — Cập nhật

Nếu mỗi lần cập nhật buộc xây dựng lại chỉ mục với chi phí \(P(n)\), có \(u\) lần cập nhật và \(q\) truy vấn, một mô hình tổng chi phí đơn giản là gì?

**Đáp án:** Nếu mỗi lần cập nhật đều cần xây dựng lại, chi phí có dạng \(O((u+1)P(n)+qQ(n))\), ngoài chi phí nhận và áp dụng cập nhật.

### Bài 9 — Chi phí đầu ra

Một truy vấn tìm được vị trí bắt đầu trong \(O(\log n)\) nhưng phải xuất \(r\) bản ghi. Cận thời gian tối thiểu cần tính thêm là gì?

**Đáp án:** \(O(\log n+r)\), với thành phần xuất kết quả ít nhất \(\Omega(r)\).

### Bài 10 — Bộ nhớ

Một chỉ mục băm dùng \(O(n)\) bộ nhớ phụ. Vì sao không thể chỉ so sánh thời gian truy vấn để quyết định dùng nó?

**Đáp án:** Hệ thống còn phải có đủ bộ nhớ cho chỉ mục, dữ liệu gốc và vùng tạm; chi phí bộ nhớ có thể làm phương án không khả thi.

### Bài 11 — Tiền xử lý lười

Một hệ thống chỉ xây dựng khoảng cách BFS từ một nguồn khi nguồn đó được truy vấn lần đầu. Nếu có \(s\) nguồn phân biệt được sử dụng, tổng chi phí xây dựng gần với biểu thức nào?

**Đáp án:** \(O(s(V+E))\) nếu mỗi nguồn cần một BFS, cộng chi phí trả lời các truy vấn và quản lý cache.

### Bài 12 — Độ trễ và chi phí phân bổ

Một lô có \(q=1000\) truy vấn, tiền xử lý mất 10 giây và mỗi truy vấn mất 1 mili giây. Chi phí phân bổ trung bình trên mỗi truy vấn là bao nhiêu?

**Đáp án:** Tiền xử lý phân bổ \(10/1000=0.01\) giây, tức 10 ms mỗi truy vấn. Cộng 1 ms truy vấn, trung bình phân bổ là 11 ms. Độ trễ của một truy vấn sau khi khởi tạo vẫn khoảng 1 ms theo mô hình, còn lô phải trả 10 giây khởi tạo.

## 20. Tiêu chí hoàn thành bài học

Bạn đã nắm được chi phí tiền xử lý dùng chung khi có thể:

- Viết tổng chi phí \(P(n)+\sum_iQ_i(n)\).
- Phân biệt chi phí khởi tạo một lần với chi phí từng truy vấn.
- Tính chi phí phân bổ trung bình trên mỗi truy vấn.
- Tìm điều kiện hòa vốn giữa xử lý trực tiếp và tiền xử lý.
- Phân tích sắp xếp một lần rồi tìm kiếm nhiều lần.
- Phân tích chỉ mục băm và các giả thiết thời gian kỳ vọng.
- Dùng tổng tiền tố cho nhiều truy vấn tổng đoạn.
- Tái sử dụng BFS từ một nguồn cho nhiều truy vấn đích.
- Mở rộng mô hình cho nhiều loại truy vấn và chi phí đầu ra.
- Tính bộ nhớ, I/O và ảnh hưởng của cập nhật.
- Phân biệt tiền xử lý dùng chung với phân tích khấu hao.
- Thiết kế phép đo tách riêng thời gian khởi tạo, truy vấn và độ trễ.

Khi nhiều truy vấn cùng sử dụng một bộ dữ liệu, chi phí tiền xử lý cần được tính một lần cho mỗi vòng đời của cấu trúc, còn chi phí truy vấn được cộng theo số lần sử dụng. Tiền xử lý có lợi khi khoản tiết kiệm trên từng truy vấn đủ lớn để bù chi phí khởi tạo, đồng thời cấu trúc phụ vừa với bộ nhớ và có thể được duy trì đúng khi dữ liệu thay đổi. Hãy luôn báo cáo cả tổng chi phí của lô, chi phí truy vấn sau khởi tạo và các tài nguyên cần thiết để giữ cấu trúc dùng chung.
