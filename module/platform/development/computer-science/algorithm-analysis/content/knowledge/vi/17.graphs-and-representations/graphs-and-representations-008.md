# Phần tử cũ trong heap khi dùng cách thêm bản ghi mới

Trong nhiều thuật toán đồ thị, hàng đợi ưu tiên (priority queue) được cài đặt bằng heap để luôn lấy ra trạng thái có độ ưu tiên nhỏ nhất hoặc lớn nhất. Một thao tác thường gặp là cập nhật độ ưu tiên của một đỉnh đã có trong heap. Nếu cấu trúc dữ liệu hỗ trợ giảm khóa (decrease-key), ta có thể sửa trực tiếp phần tử hiện có. Nhưng một cách cài đặt đơn giản hơn là thêm một bản ghi mới với khóa tốt hơn và để bản ghi cũ nằm lại trong heap.

Cách làm này tạo ra nhiều bản ghi cho cùng một đỉnh. Khi lấy phần tử ra, một bản ghi có thể đã lỗi thời vì giá trị tốt hơn của đỉnh đó đã được thêm sau. Bản ghi cũ vẫn nằm trong heap nhưng không còn đại diện cho trạng thái hiện tại. Thuật toán phải nhận diện và bỏ qua nó trước khi xử lý.

Kỹ thuật này thường được gọi là **lazy deletion** (xóa lười) hoặc **lazy invalidation** (đánh dấu lỗi thời và bỏ qua khi lấy ra). Nó được dùng phổ biến trong Dijkstra với heap không hỗ trợ decrease-key, và cũng xuất hiện trong Prim, A* cùng nhiều thuật toán sự kiện có thể thay đổi độ ưu tiên.

Bài học thuộc chương **Đồ thị và biểu diễn** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài này giải thích cách quản lý bản ghi heap cũ, điều kiện nhận diện bản ghi hiện hành, tính đúng đắn và tổng chi phí khi dùng cách thêm bản ghi mới thay cho decrease-key.

## 1. Vì sao heap có thể chứa nhiều bản ghi cho cùng một đỉnh?

Xét bài toán đường đi ngắn nhất từ nguồn \(s\). Thuật toán Dijkstra duy trì khoảng cách tốt nhất hiện biết đến mỗi đỉnh:

\[
dist[v]=\text{độ dài đường đi tốt nhất hiện biết từ }s\text{ đến }v.
\]

Khi tìm thấy đường đi tốt hơn đến \(v\), thuật toán cập nhật \(dist[v]\). Nếu hàng đợi ưu tiên hỗ trợ decrease-key, ta tìm phần tử đại diện cho \(v\) trong heap và giảm khóa của nó.

Một binary heap thông thường chỉ cung cấp thao tác chèn và lấy phần tử cực tiểu khá đơn giản. Tìm một phần tử tùy ý theo đỉnh có thể cần \(O(n)\) nếu không duy trì thêm bảng vị trí. Vì vậy, một cài đặt khác là:

1. Ghi giá trị mới vào mảng dist.
2. Chèn một cặp mới \((dist[v],v)\) vào heap.
3. Để cặp cũ nằm trong heap.
4. Khi cặp cũ được lấy ra, kiểm tra xem nó còn khớp với dist hiện tại không; nếu không thì bỏ qua.

Heap lúc này là tập các **ứng viên** để xử lý, còn mảng dist mới là nơi lưu trạng thái tốt nhất hiện tại.

### 1.1. Bản ghi hiện hành và bản ghi lỗi thời

Với một đỉnh \(v\), giả sử các lần tìm đường tốt hơn lần lượt tạo ra:

\[
(20,v),\quad (12,v),\quad (7,v).
\]

Sau lần cập nhật cuối:

\[
dist[v]=7.
\]

Ba bản ghi có thể cùng tồn tại trong heap. Chỉ \((7,v)\) là bản ghi hiện hành. Hai bản ghi \((20,v)\) và \((12,v)\) là **stale entries** (bản ghi lỗi thời).

Bản ghi lỗi thời không nhất thiết phải bị xóa ngay tại thời điểm dist thay đổi. Ta chỉ cần bảo đảm rằng nó không được dùng để mở rộng đỉnh hoặc tạo ra các cập nhật sai khi nó được lấy ra sau này.

### 1.2. Hai nơi lưu thông tin có vai trò khác nhau

Một cách thiết kế rõ ràng là phân biệt:

- **Mảng trạng thái:** lưu giá trị mới nhất có thẩm quyền, ví dụ dist, phiên bản hoặc trạng thái đã hoàn tất.
- **Heap:** lưu các bản ghi ứng viên theo thứ tự ưu tiên, kể cả ứng viên đã lỗi thời.

Heap không phải nguồn chân lý cho khoảng cách hiện tại. Một bản ghi lấy ra từ heap chỉ được xử lý sau khi xác minh nó còn hợp lệ theo mảng trạng thái.

## 2. Cách nhận diện bản ghi lỗi thời bằng khóa

Với Dijkstra dùng trọng số không âm, mỗi bản ghi heap có thể chứa cặp:

\[
(d,v),
\]

trong đó \(d\) là khoảng cách tại thời điểm bản ghi được chèn, còn \(v\) là đỉnh.

Khi lấy \((d,v)\) ra, so sánh \(d\) với \(dist[v]\):

- Nếu \(d=dist[v]\), bản ghi vẫn hiện hành.
- Nếu \(d>dist[v]\), đã có đường đi tốt hơn được tìm thấy; bản ghi hiện tại đã lỗi thời và phải bỏ qua.

Mã giả phần kiểm tra:

~~~text
(d, v) = heap.pop_min()

if d != dist[v]:
    continue
~~~

Với cách cập nhật chỉ khi tìm được khoảng cách **nhỏ hơn nghiêm ngặt**, một bản ghi cũ luôn có khóa lớn hơn giá trị dist hiện hành. Kiểm tra này đủ để loại bản ghi lỗi thời.

Không nên chỉ kiểm tra xem đỉnh đã từng xuất hiện trong heap hay chưa. Một đỉnh có thể có nhiều bản ghi, và sự tồn tại của bản ghi không nói lên bản ghi nào đang phản ánh trạng thái mới nhất.

## 3. Ví dụ từng bước

Xét đồ thị có hướng với các cạnh và trọng số:

- \(s\to a\) có trọng số 10.
- \(s\to b\) có trọng số 2.
- \(b\to a\) có trọng số 3.
- \(a\to t\) có trọng số 4.
- \(b\to t\) có trọng số 20.

Ta chạy Dijkstra từ \(s\).

### 3.1. Khởi tạo

Đặt:

\[
dist[s]=0,
\qquad
dist[v]=\infty\quad(v\ne s).
\]

Chèn \((0,s)\) vào heap.

### 3.2. Xử lý nguồn s

Lấy \((0,s)\). Vì \(0=dist[s]\), bản ghi hợp lệ.

Quét các cạnh đi ra:

- Qua \(s\to a\): tìm được khoảng cách 10, đặt \(dist[a]=10\), chèn \((10,a)\).
- Qua \(s\to b\): tìm được khoảng cách 2, đặt \(dist[b]=2\), chèn \((2,b)\).

Heap có thể biểu diễn:

~~~text
(2, b)
(10, a)
~~~

### 3.3. Xử lý b và cải thiện a

Lấy \((2,b)\). Vì \(2=dist[b]\), bản ghi hợp lệ.

Quét cạnh \(b\to a\):

\[
2+3=5<dist[a]=10.
\]

Cập nhật \(dist[a]=5\), rồi chèn bản ghi mới \((5,a)\). Bản ghi \((10,a)\) vẫn nằm trong heap nhưng đã lỗi thời.

Heap lúc này chứa:

~~~text
(5, a)     current
(10, a)    stale
~~~

### 3.4. Lấy a với khoảng cách 5

Lấy \((5,a)\). Vì \(5=dist[a]\), đây là bản ghi hiện hành. Thuật toán có thể xử lý các cạnh đi ra của \(a\).

Qua cạnh \(a\to t\):

\[
5+4=9<dist[t]=\infty.
\]

Cập nhật \(dist[t]=9\), chèn \((9,t)\).

### 3.5. Bỏ qua bản ghi cũ của a

Khi \((10,a)\) được lấy ra sau đó, kiểm tra:

\[
10\ne dist[a]=5.
\]

Bản ghi đã lỗi thời. Thuật toán bỏ qua và không quét lại các cạnh đi ra của \(a\).

Nếu xử lý bản ghi cũ như một trạng thái mới, thuật toán có thể lặp lại công việc, làm tăng thời gian và gây khó khăn khi lập luận về số lần mở rộng mỗi đỉnh. Nếu không kiểm tra stale, một số biến thể cập nhật trạng thái hoặc đường đi có thể xử lý dựa trên khóa không còn hiện hành.

## 4. Dijkstra dùng lazy deletion

Mã giả đầy đủ với danh sách kề và min-heap:

~~~text
DIJKSTRA_LAZY(G, source):
    for each vertex v:
        dist[v] = INFINITY
        parent[v] = NONE

    dist[source] = 0

    heap = empty min-priority-queue
    heap.push((0, source))

    while heap is not empty:
        (d, u) = heap.pop_min()

        if d != dist[u]:
            continue

        for each edge (u, v, weight) in G.adj[u]:
            candidate = d + weight

            if candidate < dist[v]:
                dist[v] = candidate
                parent[v] = u
                heap.push((candidate, v))

    return dist, parent
~~~

Mỗi lần tìm thấy một đường đi tốt hơn, thuật toán chèn bản ghi mới. Nó không cần tìm và sửa bản ghi cũ trong heap.

Điều kiện kiểm tra phải được đặt ngay sau khi lấy phần tử ra và trước khi quét danh sách kề. Như vậy, bản ghi stale không làm phát sinh lượt duyệt cạnh thừa.

### 4.1. Vì sao dùng d thay cho dist[u] khi mở rộng?

Sau khi kiểm tra \(d=dist[u]\), hai giá trị bằng nhau. Dùng \(d\) trong phép tính:

\[
candidate=d+w(u,v)
\]

làm rõ rằng thuật toán mở rộng đúng bản ghi đã được xác minh. Nếu dùng dist[u], kết quả tương đương tại thời điểm đó, nhưng cần giữ nguyên quy tắc kiểm tra trước.

### 4.2. Điều kiện trọng số

Dijkstra yêu cầu trọng số cạnh không âm:

\[
w(u,v)\ge0.
\]

Nếu có cạnh âm, việc lấy ra đỉnh có khoảng cách nhỏ nhất hiện tại không còn bảo đảm rằng khoảng cách của nó đã tối ưu. Kiểm tra stale không sửa được giới hạn này; lazy deletion chỉ là cách cài đặt hàng đợi ưu tiên, không thay đổi điều kiện đúng đắn của Dijkstra.

Với trọng số âm, cần thuật toán phù hợp như Bellman–Ford hoặc một phương pháp khác đáp ứng đặc tả.

## 5. Bất biến trạng thái và tính đúng đắn

Để chứng minh cách dùng bản ghi mới và bỏ qua bản ghi cũ là đúng, cần tách hai bất biến.

**Bất biến 1 — dist là khoảng cách tốt nhất đã phát hiện:** \(dist[v]\) luôn bằng độ dài nhỏ nhất trong các đường đi từ nguồn đến \(v\) đã được phát hiện qua các đỉnh được xử lý.

**Bất biến 2 — bản ghi heap là ảnh chụp tại thời điểm chèn:** mỗi bản ghi \((d,v)\) giữ giá trị của dist[v] tại thời điểm nó được tạo. Nếu dist[v] sau đó giảm, bản ghi cũ không còn hiện hành.

Khi lấy \((d,u)\):

- Nếu \(d\ne dist[u]\), bản ghi không đại diện cho trạng thái hiện tại. Bỏ qua nó không làm mất một đường đi tốt hơn vì giá trị tốt hơn đã được ghi trong dist[u] và bản ghi tương ứng đã được chèn.
- Nếu \(d=dist[u]\), ta có một ứng viên hiện hành có khóa nhỏ nhất trong heap. Với trọng số không âm, lập luận chọn đỉnh nhỏ nhất của Dijkstra cho phép xác nhận khoảng cách của \(u\) là tối ưu khi đỉnh được lấy ra hợp lệ.

Do đó, bỏ qua bản ghi stale không loại bỏ một trạng thái tốt hơn; nó chỉ loại bỏ bản sao cũ của trạng thái đã được cải thiện.

### 5.1. Vì sao bản ghi mới không bị bỏ nhầm?

Giả sử dist[v] đã giảm từ 10 xuống 5 và heap có bản ghi \((5,v)\). Nếu không có lần giảm tiếp theo, khi bản ghi này được lấy ra, nó vẫn thỏa \(5=dist[v]\), nên được xử lý.

Nếu dist[v] tiếp tục giảm xuống 3, bản ghi \((5,v)\) trở thành stale và bản ghi \((3,v)\) là ứng viên mới. Chỉ bản ghi khớp trạng thái mới nhất được xử lý.

Với cập nhật nghiêm ngặt, mỗi lần thay đổi dist đều tạo một giá trị nhỏ hơn, nên một bản ghi cũ không thể trở thành hiện hành trở lại.

## 6. Vì sao không cần xóa bản ghi cũ ngay?

Xóa một phần tử tùy ý khỏi binary heap cần biết vị trí của phần tử đó. Nếu heap chỉ lưu cặp \((d,v)\) mà không duy trì bảng ánh xạ từ đỉnh đến vị trí heap, việc tìm vị trí có thể tốn \(O(H)\), với \(H\) là số bản ghi đang nằm trong heap.

Có thể duy trì bảng vị trí để hỗ trợ cập nhật và xóa, nhưng khi đó mọi phép đổi chỗ trong heap phải cập nhật bảng này. Cấu trúc phức tạp hơn và dễ có lỗi đồng bộ giữa heap và bảng vị trí.

Lazy deletion chọn cách khác:

- Chỉ thêm bản ghi mới.
- Không tìm bản ghi cũ.
- Kiểm tra tính hợp lệ khi lấy ra.
- Bỏ qua bản ghi đã lỗi thời.

Cách này giảm độ phức tạp cài đặt và thường phù hợp khi số lần cập nhật không quá lớn so với số cạnh. Đổi lại, heap có thể chứa nhiều bản ghi hơn số đỉnh.

## 7. Phân tích số lần chèn và số lần lấy ra

Gọi:

- \(V\): số đỉnh.
- \(E\): số cung trong đồ thị có hướng hoặc số mục cạnh trong danh sách kề. Với đồ thị vô hướng, mỗi cạnh thường được lưu thành hai cung; khi đếm cạnh vật lý thay vì cung, các cận theo \(E\) chỉ thay đổi bởi hệ số hằng số.
- \(R\): số lần relaxation thành công, tức số lần một cạnh tạo ra khoảng cách nhỏ hơn dist hiện tại.
- \(P\): số lần chèn bản ghi vào heap.

Dijkstra lazy chèn một bản ghi ban đầu cho nguồn, sau đó chèn thêm một bản ghi cho mỗi relaxation thành công:

\[
P=1+R.
\]

Mỗi cạnh được quét tối đa một lần từ đỉnh được xử lý hợp lệ. Vì có \(E\) cạnh:

\[
R\le E.
\]

Do đó:

\[
P\le E+1.
\]

Mỗi bản ghi được chèn vào heap chỉ có thể được lấy ra tối đa một lần. Số lần pop cũng không vượt quá số lần push:

\[
\#pop\le P\le E+1.
\]

Điều này là cơ sở để phân tích tổng chi phí heap. Không được nhân chi phí pop với \(V\) nếu thuật toán có thể chèn đến \(E+1\) bản ghi.

## 8. Phân tích thời gian của Dijkstra lazy

Với binary heap, push và pop-min trên heap có \(H\) phần tử tốn \(O(\log(H+1))\).

### 8.1. Chi phí quét danh sách kề

Mỗi đỉnh được xử lý hợp lệ tối đa một lần. Khi xử lý một đỉnh, thuật toán quét các cạnh đi ra của nó. Tổng số cạnh được quét không vượt \(E\), nên:

\[
T_{\text{scan}}=O(V+E).
\]

Số hạng \(V\) bao gồm khởi tạo mảng dist, parent và các cấu trúc trạng thái.

### 8.2. Chi phí heap

Có tối đa \(E+1\) lần push và \(E+1\) lần pop. Kích thước heap cũng không vượt tổng số bản ghi đã chèn:

\[
H_{\max}=O(E+1).
\]

Mỗi thao tác heap tốn tối đa \(O(\log(E+2))\), kể cả khi heap chỉ có một bản ghi. Vì vậy:

\[
T_{\text{heap}}
=
O((E+1)\log(E+2)).
\]

### 8.3. Tổng thời gian

Cộng khởi tạo, quét cạnh và thao tác heap:

\[
\boxed{
T(V,E)
=
O\left(
V+E+(E+1)\log(E+2)
\right).
}
\]

Có thể viết gọn:

\[
T(V,E)=O\left(V+(E+1)\log(E+2)\right).
\]

Với đồ thị đơn, số cạnh bị chặn bởi \(O(V^2)\). Khi \(V\ge2\), ta có \(\log(E+2)=O(\log V)\), do đó cận thường được viết:

\[
T(V,E)=O((V+E)\log V).
\]

Trong nhiều tài liệu, Dijkstra dùng heap nhị phân và danh sách kề được mô tả bằng \(O((V+E)\log V)\). Cận theo \(E+1\) ở trên làm rõ lý do: lazy deletion có thể tạo số bản ghi heap tỷ lệ với số lần relaxation thành công, không chỉ số đỉnh.

Với đa đồ thị có thể có số cạnh lớn hơn \(V^2\), nên giữ biểu thức \(\log(E+2)\) để mô tả đúng kích thước heap.

## 9. Phân tích bộ nhớ

Lazy deletion tiết kiệm công sức cập nhật heap nhưng có thể dùng thêm bộ nhớ cho các bản ghi cũ.

Bộ nhớ gồm:

- Danh sách kề: \(O(V+E)\).
- Mảng dist: \(O(V)\).
- Mảng parent: \(O(V)\).
- Heap: tối đa \(O(E+1)\) bản ghi.
- Các mảng trạng thái phụ: thường \(O(V)\).

Vì vậy, tổng bộ nhớ của cài đặt lazy với danh sách kề là:

\[
S(V,E)=O(V+E).
\]

Nếu chỉ xét bộ nhớ phụ ngoài đồ thị đầu vào, dist, parent và heap vẫn cần \(O(V+E)\), trong đó heap có thể là \(O(E)\).

### 9.1. Đồ thị thưa và đồ thị dày

- Với đồ thị thưa, \(E=O(V)\), số bản ghi heap tối đa \(O(V)\); bộ nhớ heap có cùng bậc với số đỉnh.
- Với đồ thị dày, \(E=O(V^2)\), số bản ghi heap có thể lớn hơn đáng kể so với \(V\).
- Với đa đồ thị, \(E\) có thể lớn hơn nhiều so với \(V^2\), và số bản ghi stale có thể làm heap tăng theo \(E\).

Do đó, lazy deletion có thể rất phù hợp cho đồ thị thưa, nhưng cần cân nhắc bộ nhớ khi số cạnh rất lớn hoặc số lần relaxation thành công cao.

## 10. So sánh lazy deletion với decrease-key

Có hai cách phổ biến để duy trì ưu tiên của một đỉnh trong Dijkstra.

### 10.1. Cách 1: thêm bản ghi mới và bỏ qua bản ghi cũ

Khi tìm thấy đường đi tốt hơn:

~~~text
dist[v] = candidate
heap.push((candidate, v))
~~~

Không sửa bản ghi cũ. Khi pop, so sánh khóa với dist[v] và bỏ qua nếu stale.

Ưu điểm:

- Cài đặt đơn giản.
- Heap chỉ cần push và pop-min.
- Không cần ánh xạ đỉnh sang vị trí trong heap.
- Dễ dùng với thư viện priority queue chỉ hỗ trợ insert/pop.

Nhược điểm:

- Có thể có nhiều bản ghi cho cùng đỉnh.
- Heap có thể chứa \(O(E)\) bản ghi.
- Nhiều lần pop chỉ để bỏ qua bản ghi stale.
- Chi phí heap phụ thuộc số lần relaxation thành công.

### 10.2. Cách 2: decrease-key

Duy trì một phần tử cho mỗi đỉnh đang nằm trong heap. Khi dist[v] giảm, cập nhật khóa của phần tử đó và đẩy nó lên đúng vị trí.

Với binary heap có bảng vị trí:

- Mỗi đỉnh có tối đa một bản ghi trong heap.
- Heap có tối đa \(O(V)\) phần tử.
- Có tối đa \(O(E)\) thao tác decrease-key.
- Mỗi thao tác heap tốn \(O(\log V)\).

Cận thời gian điển hình:

\[
O((V+E)\log V).
\]

Bộ nhớ heap là \(O(V)\), ngoài đồ thị và các mảng trạng thái.

### 10.3. Bảng so sánh

| Tiêu chí | Lazy deletion | Decrease-key |
|---|---|---|
| Khi dist giảm | Chèn bản ghi mới | Sửa khóa phần tử hiện có |
| Bản ghi cũ | Giữ lại và bỏ qua khi pop | Không cần bản ghi cũ |
| Heap size | Có thể \(O(E)\) | \(O(V)\) |
| Thao tác cần hỗ trợ | Push, pop-min | Push, pop-min, decrease-key |
| Bảng vị trí | Không bắt buộc | Thường cần |
| Độ phức tạp cài đặt | Đơn giản hơn | Nhiều bookkeeping hơn |
| Bộ nhớ heap | Có thể lớn hơn | Bị chặn theo số đỉnh |

Không có lựa chọn nào tốt nhất cho mọi môi trường. Nếu thư viện heap không hỗ trợ decrease-key, lazy deletion là giải pháp thực tế. Nếu đồ thị lớn, bộ nhớ hạn chế hoặc số lần cập nhật nhiều, indexed heap có thể đáng cân nhắc.

## 11. Dùng bộ đếm phiên bản thay cho so sánh khóa

Kiểm tra \(d=dist[v]\) phù hợp khi khóa có kiểu số và có thể so sánh chính xác theo cùng cách đã chèn. Tuy nhiên, một số ứng dụng có khóa phức tạp, nhiều trường hoặc giá trị số thực.

Một cách tổng quát là gắn phiên bản cho mỗi trạng thái.

Duy trì:

\[
version[v]\in\mathbb{N}.
\]

Mỗi lần cập nhật trạng thái của \(v\):

1. Tăng version[v].
2. Ghi trạng thái mới.
3. Chèn bản ghi \((priority,v,version[v])\).

Khi pop \((p,v,ver)\), chỉ xử lý nếu:

\[
ver=version[v].
\]

Mã giả:

~~~text
UPDATE_PRIORITY(v, new_priority):
    priority[v] = new_priority
    version[v] = version[v] + 1

    heap.push((new_priority, v, version[v]))

PROCESS_NEXT():
    while heap is not empty:
        (p, v, ver) = heap.pop_min()

        if ver != version[v]:
            continue

        return p, v

    return EMPTY
~~~

Phiên bản giúp phân biệt bản ghi hiện hành ngay cả khi hai lần cập nhật có cùng giá trị ưu tiên. Nó cũng tránh phụ thuộc vào phép so sánh số thực.

### 11.1. Khi nào cần version?

Dùng version khi:

- Trạng thái có nhiều trường và không thể so sánh chỉ bằng priority.
- Một priority có thể lặp lại nhưng nội dung hoặc quyết định đã thay đổi.
- Khóa là số thực và không muốn dựa vào phép so sánh bằng tuyệt đối.
- Cần phát hiện một sự kiện cũ sau nhiều lần thay đổi trạng thái.

Nếu chỉ dùng Dijkstra với khoảng cách số nguyên hoặc kiểu số có phép so sánh chính xác và cập nhật nghiêm ngặt, so sánh \(d\) với dist[v] thường đủ đơn giản.

## 12. So sánh số thực và điều kiện stale

Trong một số bài toán, trọng số hoặc priority là số thực. Không nên tự động thay điều kiện kiểm tra bằng phép so sánh gần đúng với epsilon tùy tiện.

Một epsilon không phù hợp có thể khiến bản ghi cũ được coi là hiện hành hoặc bản ghi mới bị bỏ qua. Nó cũng có thể làm thay đổi quan hệ thứ tự cần thiết của thuật toán.

Các lựa chọn an toàn hơn:

- Dùng số nguyên đã scale nếu miền dữ liệu cho phép.
- Dùng kiểu số và quy tắc làm tròn nhất quán trong toàn bộ phép tính.
- Gắn version vào bản ghi heap.
- Định nghĩa rõ phép so sánh ưu tiên và điều kiện cập nhật của bài toán.

Trong Dijkstra, điều kiện relaxation thường là:

\[
candidate<dist[v].
\]

Nếu dùng số thực, cách tính candidate và cách lưu dist phải nhất quán để phép kiểm tra stale có ý nghĩa.

## 13. Xử lý khóa bằng nhau và đường đi cùng độ dài

Giả sử hai đường khác nhau đến \(v\) có cùng độ dài. Nếu thuật toán chỉ cần khoảng cách ngắn nhất, cập nhật khi:

\[
candidate<dist[v]
\]

sẽ không chèn bản ghi mới khi candidate bằng dist[v]. Điều này tránh các bản ghi trùng không cần thiết.

Nếu cần lưu nhiều đường đi tối ưu hoặc đếm số đường đi ngắn nhất, đặc tả thay đổi. Có thể cần cập nhật thông tin predecessor hoặc số lượng đường đi ngay cả khi khoảng cách không giảm. Khi đó, chỉ so sánh khóa với dist[v] có thể không đủ để xác định bản ghi hiện hành; cần version hoặc một mô hình trạng thái phong phú hơn.

Cần phân biệt:

- Tìm một khoảng cách ngắn nhất.
- Tìm một đường đi ngắn nhất.
- Tìm tất cả đường đi ngắn nhất.
- Đếm số đường đi ngắn nhất.

Mỗi yêu cầu có quy tắc cập nhật và chi phí khác nhau.

## 14. Áp dụng cho Prim lazy

Thuật toán Prim xây cây khung nhỏ nhất (minimum spanning tree) bằng cách liên tục chọn cạnh nhẹ nhất nối cây hiện tại với một đỉnh chưa được đưa vào cây.

Một cài đặt có thể thêm ứng viên cạnh mới vào heap mỗi khi tìm thấy cạnh tốt hơn cho một đỉnh. Các cạnh cũ vẫn nằm trong heap. Khi pop cạnh \((w,u,v)\), nếu đỉnh \(v\) đã được đưa vào cây, cạnh đó không còn là lựa chọn hợp lệ và phải bỏ qua.

Mã giả khái quát:

~~~text
PRIM_LAZY(G, start):
    visited[v] = false for each vertex v
    heap = empty min-heap
    heap.push((0, start, NONE))

    while heap is not empty:
        (weight, v, parent) = heap.pop_min()

        if visited[v]:
            continue

        visited[v] = true
        if parent is not NONE:
            add edge (parent, v) to MST

        for each edge (v, u, w) in G.adj[v]:
            if not visited[u]:
                heap.push((w, u, v))

    return MST
~~~

Trong Prim lazy, điều kiện stale thường dựa trên trạng thái visited, không nhất thiết so sánh một mảng dist. Một đỉnh chỉ được nhận vào cây một lần; các cạnh ứng viên còn lại dẫn đến đỉnh đã thăm sẽ bị bỏ qua.

Mã giả trên bắt đầu từ một đỉnh nên giả định đồ thị liên thông nếu mục tiêu là tạo một cây khung cho toàn đồ thị. Với đồ thị không liên thông, chạy lại quy trình từ mỗi đỉnh chưa thăm để tạo một rừng khung nhỏ nhất.

Với đồ thị vô hướng, mỗi cạnh có thể được đưa vào heap từ một đầu mút trước khi đầu mút còn lại được thăm. Số bản ghi heap có thể tỷ lệ với \(E\), dẫn đến cận thường gặp \(O(E\log E)\), tương đương \(O(E\log V)\) với đồ thị đơn.

Đây là cùng một nguyên tắc: heap lưu ứng viên; trạng thái bên ngoài quyết định ứng viên còn hợp lệ hay không.

## 15. Áp dụng cho A* và các thuật toán tìm kiếm

A* duy trì điểm đánh giá:

\[
f(v)=g(v)+h(v),
\]

trong đó:

- \(g(v)\) là chi phí đường đi hiện tại từ nguồn đến \(v\).
- \(h(v)\) là heuristic ước lượng chi phí còn lại đến đích.

Khi tìm được đường đi tốt hơn, \(g(v)\) giảm và \(f(v)\) cũng có thể giảm. Nếu priority queue không hỗ trợ decrease-key, ta chèn bản ghi mới \((f(v),g(v),v)\) và để bản ghi cũ lại.

Khi pop, có thể kiểm tra bản ghi có còn khớp với g[v] hoặc version[v] không. Nếu không, bỏ qua.

Điều kiện đúng đắn của A* còn phụ thuộc tính chất heuristic, cách xử lý nút đã mở/đóng và khả năng mở lại đỉnh. Lazy deletion chỉ giải quyết việc bản ghi heap cũ không còn đại diện cho trạng thái hiện tại; nó không thay thế các điều kiện của thuật toán tìm kiếm.

## 16. Đồ thị phụ thuộc và trạng thái có thể thay đổi

Nguyên tắc lazy deletion không chỉ dành cho khoảng cách đường đi. Nó phù hợp với bất kỳ bài toán nào có:

1. Tập đối tượng hoặc trạng thái.
2. Một priority có thể thay đổi.
3. Heap hoặc hàng đợi ưu tiên không hỗ trợ cập nhật tại chỗ.
4. Một trạng thái ngoài heap có thể xác minh bản ghi còn hiện hành.

Ví dụ:

- Bộ lập lịch tác vụ: thời điểm ưu tiên của tác vụ thay đổi.
- Mô phỏng sự kiện: sự kiện đã lên lịch bị thay thế bởi sự kiện mới.
- Tìm đường trên bản đồ: ước lượng hoặc chi phí một trạng thái được cải thiện.
- Hệ thống xử lý cảnh báo: mức ưu tiên của cảnh báo thay đổi.
- Thuật toán nhánh cận: cận của một nút tìm kiếm được cập nhật.

Trong mọi trường hợp, cần định nghĩa rõ cách xác định bản ghi stale. Nếu không có version, timestamp hoặc giá trị hiện hành để so sánh, thuật toán có thể không phân biệt được bản ghi mới và cũ.

## 17. Tổng chi phí khi có nhiều bản ghi cũ

Giả sử có \(P\) bản ghi được chèn vào heap trong toàn bộ thuật toán, và heap là binary heap.

Mỗi lần push tốn \(O(\log P)\) trong cận trên; mỗi lần pop cũng tốn \(O(\log P)\). Vì mỗi bản ghi được pop tối đa một lần, tổng chi phí heap có cận:

\[
O(P\log(P+1)).
\]

Nếu mỗi lần cập nhật ưu tiên đều chèn bản ghi mới, \(P\) là số lần cập nhật cộng số bản ghi khởi tạo. Không thể chỉ dùng số đối tượng \(V\) để tính nếu một đối tượng có thể được cập nhật nhiều lần.

Với Dijkstra lazy:

\[
P\le E+1,
\]

nên tổng chi phí heap là:

\[
O((E+1)\log(E+2)).
\]

Đây là cách cộng chi phí theo tổng số bản ghi, bao gồm cả bản ghi stale. Các bản ghi stale không tạo thêm lượt quét cạnh, nhưng vẫn tốn chi phí lưu trữ, push và pop.

### 17.1. Chi phí bỏ qua stale không bằng 0

Khi một bản ghi stale được pop:

- Heap phải thực hiện thao tác pop-min.
- Thuật toán phải đọc bản ghi và kiểm tra version hoặc khóa.
- Có thể phải cập nhật bộ đếm thống kê hoặc log nếu hệ thống cần.

Do đó, stale entry không tốn chi phí mở rộng đỉnh, nhưng vẫn tốn chi phí heap và kiểm tra. Phân tích đúng phải tính các lần pop này.

### 17.2. Số bản ghi stale trong heap tại một thời điểm

Số bản ghi được chèn tổng cộng không đồng nghĩa mọi bản ghi đều cùng nằm trong heap tại một thời điểm. Một số đã được pop. Tuy nhiên, cận trên đơn giản và an toàn cho kích thước heap là tổng số bản ghi từng được chèn:

\[
H_{\max}\le P.
\]

Vì vậy, \(O(P)\) là cận bộ nhớ heap dễ dùng. Muốn cận chặt hơn cần phân tích lịch chèn và pop cụ thể.

## 18. Những lỗi cài đặt thường gặp

- **Quên kiểm tra stale sau pop.** Đỉnh có thể bị mở rộng nhiều lần từ các bản ghi cũ.
- **Đặt kiểm tra sau khi quét cạnh.** Bản ghi stale đã gây ra công việc thừa trước khi bị loại.
- **Dùng heap làm nguồn chân lý.** Giá trị ưu tiên hiện hành phải nằm trong dist, version hoặc trạng thái tương đương.
- **Chèn bản ghi mới nhưng không cập nhật dist.** Khi pop, điều kiện kiểm tra có thể không phản ánh trạng thái thực.
- **Cập nhật dist nhưng quên push bản ghi mới.** Trạng thái mới có thể không bao giờ được xử lý.
- **Dùng phép bằng gần đúng tùy tiện.** Epsilon không phù hợp có thể làm sai việc nhận diện stale.
- **Không giới hạn số lần cập nhật trong phân tích.** Số bản ghi phụ thuộc số lần push, có thể là \(O(E)\) thay vì \(O(V)\).
- **Cho rằng mọi bản ghi cũ được xóa ngay.** Lazy deletion giữ chúng cho đến khi pop.
- **Nhầm lazy deletion với decrease-key.** Một cách thêm bản ghi mới, cách kia sửa phần tử hiện có.
- **Dùng Dijkstra với cạnh âm.** Bỏ qua stale không làm Dijkstra đúng với trọng số âm.
- **Không xử lý khóa bằng nhau theo đặc tả.** Nếu cần nhiều đường đi tối ưu, điều kiện cập nhật nghiêm ngặt có thể không đáp ứng yêu cầu.
- **Quên xét bộ nhớ heap.** Các bản ghi cũ có thể làm heap tăng theo số lần relaxation.
- **Bỏ qua bản ghi stale trong benchmark.** Chúng vẫn tạo push/pop và ảnh hưởng thời gian, bộ nhớ.
- **Dùng visited thay cho so sánh dist trong mọi thuật toán.** Điều kiện hợp lệ phụ thuộc thuật toán; Dijkstra và Prim có quy tắc trạng thái khác nhau.

## 19. Quy trình thiết kế và phân tích

Khi dùng heap theo cách thêm bản ghi mới, hãy trả lời lần lượt:

1. **Trạng thái có thẩm quyền nằm ở đâu?** Ví dụ dist[v], version[v] hoặc visited[v].
2. **Khi nào một bản ghi mới được chèn?** Chỉ khi priority cải thiện, hay mỗi lần trạng thái thay đổi?
3. **Bản ghi chứa những trường nào?** Priority, id đối tượng, version hoặc metadata cần thiết.
4. **Điều kiện nhận diện stale là gì?** So sánh khóa, version hay trạng thái đã hoàn tất?
5. **Kiểm tra stale ở đâu?** Ngay sau pop và trước khi mở rộng hoặc thực hiện tác dụng phụ.
6. **Có bao nhiêu lần push?** Tính từ số lần relaxation/cập nhật tối đa.
7. **Có bao nhiêu lần pop?** Mỗi bản ghi được lấy tối đa một lần; tính cả stale.
8. **Heap lớn nhất bao nhiêu?** Bị chặn bởi tổng số bản ghi có thể được chèn.
9. **Tổng chi phí heap là gì?** Số thao tác nhân chi phí mỗi push/pop theo kích thước heap.
10. **Bộ nhớ phụ là bao nhiêu?** Tính heap cùng các mảng trạng thái.
11. **Điều kiện đúng đắn của thuật toán gốc là gì?** Ví dụ Dijkstra cần trọng số không âm.
12. **Có nên dùng decrease-key không?** So sánh độ phức tạp cài đặt, bộ nhớ và tải cập nhật.

## 20. Bài tập tự kiểm tra

1. Vì sao một đỉnh có thể xuất hiện nhiều lần trong heap khi dùng cách thêm bản ghi mới?
2. Trong Dijkstra lazy, bản ghi \((d,v)\) được xem là stale khi nào?
3. Vì sao phải kiểm tra stale ngay sau pop và trước khi quét cạnh?
4. Nếu dist[v] lần lượt giảm từ 15 xuống 9 rồi xuống 4, những bản ghi nào có thể nằm trong heap?
5. Với \(E\) cạnh, số lần relaxation thành công có thể vượt quá \(E\) không nếu mỗi cạnh được quét tối đa một lần?
6. Vì sao số lần push trong Dijkstra lazy có cận \(E+1\)?
7. Nếu có \(P\) lần push, tổng chi phí heap nhị phân được chặn bởi biểu thức nào?
8. Vì sao lazy deletion có thể cần \(O(E)\) bộ nhớ heap?
9. So sánh lazy deletion và decrease-key về yêu cầu bảng vị trí.
10. Vì sao stale check không làm Dijkstra đúng khi có cạnh âm?
11. Khi nào nên dùng version thay vì so sánh priority với dist?
12. Trong Prim lazy, điều kiện bỏ qua một cạnh ứng viên thường dựa trên trạng thái nào?

**Đáp án gợi ý**

1. Mỗi lần tìm thấy priority tốt hơn, thuật toán chèn bản ghi mới mà không tìm và xóa bản ghi cũ.
2. Khi khóa trong bản ghi không còn bằng dist[v] hiện tại; với cập nhật giảm nghiêm ngặt, bản ghi cũ có khóa lớn hơn.
3. Để bản ghi lỗi thời không gây thêm lượt mở rộng đỉnh hoặc quét cạnh.
4. Heap có thể chứa \((15,v)\), \((9,v)\), \((4,v)\); chỉ \((4,v)\) là hiện hành sau lần cập nhật cuối.
5. Không. Mỗi cạnh được kiểm tra tối đa một lần và mỗi lần relaxation thành công gắn với một cạnh được kiểm tra.
6. Có một bản ghi cho nguồn và tối đa một lần push cho mỗi relaxation thành công, nên không vượt \(E+1\).
7. \(O(P\log(P+1))\), vì có tối đa \(P\) push và \(P\) pop, mỗi thao tác logarithmic theo kích thước heap.
8. Vì có thể có đến \(E+1\) bản ghi được chèn trước khi tất cả được lấy ra; heap không giới hạn một bản ghi cho mỗi đỉnh.
9. Lazy deletion chỉ cần push/pop và mảng trạng thái; decrease-key thường cần ánh xạ đỉnh sang vị trí trong heap để sửa khóa.
10. Dijkstra dựa trên tính chất khi lấy ra đỉnh có khoảng cách nhỏ nhất thì không thể có đường đi tốt hơn qua một đỉnh chưa xử lý; cạnh âm phá vỡ lập luận này.
11. Khi priority phức tạp, có thể bằng nhau qua nhiều lần cập nhật, hoặc khi không muốn dựa vào phép so sánh bằng của số thực.
12. Nếu đỉnh đích của cạnh ứng viên đã được đưa vào cây khung, cạnh đó không còn cần thiết và được bỏ qua.

## 21. Ghi nhớ

Khi heap không hỗ trợ decrease-key, ta có thể cập nhật ưu tiên bằng cách thêm bản ghi mới và để bản ghi cũ lại trong heap. Mảng trạng thái như dist hoặc version giữ giá trị hiện hành; heap chỉ lưu các ứng viên. Khi pop, phải kiểm tra tính hợp lệ ngay lập tức và bỏ qua bản ghi stale trước khi xử lý đỉnh hoặc quét cạnh.

Với Dijkstra dùng danh sách kề và binary heap, số lần relaxation thành công không vượt \(E\), nên số lần push không vượt \(E+1\). Các bản ghi stale vẫn tốn chi phí push/pop và bộ nhớ; tổng chi phí heap được chặn bởi \(O((E+1)\log(E+2))\), còn bộ nhớ heap có thể là \(O(E)\). Lazy deletion đơn giản hóa cài đặt nhưng đánh đổi bằng các bản ghi thừa. Hãy phân tích theo tổng số bản ghi thực sự được chèn, chọn điều kiện stale phù hợp và luôn giữ nguyên các giả định đúng đắn của thuật toán đồ thị nền tảng.
