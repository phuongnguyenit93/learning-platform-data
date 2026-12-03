# Dijkstra với mảng, heap nhị phân và thao tác giảm khóa ưu tiên (decrease-key)

Thuật toán Dijkstra tìm đường đi ngắn nhất từ một đỉnh nguồn đến các đỉnh còn lại trong đồ thị có trọng số cạnh không âm. Ở mỗi bước, thuật toán chọn đỉnh chưa hoàn tất có khoảng cách tạm thời nhỏ nhất, cố định khoảng cách đó rồi thử cải thiện khoảng cách của các đỉnh kề.

Phần quyết định hiệu năng là thao tác chọn đỉnh có khóa nhỏ nhất (**extract-min**). Nếu quét một mảng ở mỗi vòng, Dijkstra có thời gian `O(V²+E)` với danh sách kề. Nếu dùng heap nhị phân có hỗ trợ **decrease-key**, thời gian giảm còn `O((V+E) log V)`. Hai cách đều dựa trên cùng một lập luận đúng đắn; chúng khác nhau ở cách tổ chức hàng đợi ưu tiên và chi phí của các thao tác.

Bài học này phân tích hai cách triển khai, giải thích cách heap nhị phân cập nhật khóa khi tìm thấy đường đi tốt hơn, đếm số lần gọi từng thao tác và lựa chọn cấu trúc phù hợp với đồ thị thưa hoặc dày.

## 1. Bài toán đường đi ngắn nhất một nguồn

Cho đồ thị có hướng hoặc vô hướng:

\[
G=(V,E),
\]

trong đó `V` là tập đỉnh, `E` là tập cạnh và mỗi cạnh `(u,v)` có trọng số `w(u,v)`. Ký hiệu `|V|=V` và `|E|=E` để biểu diễn số lượng đỉnh và cạnh.

Với đỉnh nguồn `s`, ta cần tìm khoảng cách ngắn nhất:

\[
dist[v]=\min_{P:s\leadsto v}\sum_{e\in P}w(e).
\]

Nếu không có đường đi từ `s` đến `v`, ta đặt `dist[v]=∞`.

**Điều kiện quan trọng:** mọi trọng số cạnh phải không âm:

\[
w(u,v)\ge 0.
\]

Dijkstra vẫn xử lý được cạnh trọng số `0`, nhưng không bảo đảm đúng khi có cạnh âm. Với trọng số âm, một đỉnh đã được chọn và hoàn tất có thể nhận được đường đi ngắn hơn về sau; khi đó cần thuật toán khác như Bellman–Ford.

## 2. Relaxation: thử cải thiện khoảng cách

Mỗi đỉnh `v` có một nhãn khoảng cách tạm thời `dist[v]`. Ban đầu:

\[
dist[s]=0,\qquad dist[v]=∞\quad(v\ne s).
\]

Khi xử lý cạnh `(u,v)` có trọng số `w`, ta kiểm tra đường đi qua `u`:

\[
candidate=dist[u]+w.
\]

Nếu `candidate < dist[v]`, ta cập nhật:

\[
dist[v]\leftarrow candidate,
\qquad parent[v]\leftarrow u.
\]

Thao tác này gọi là **relaxation** (nới lỏng cạnh). `parent[v]` lưu đỉnh đứng trước `v` trên đường đi tốt nhất hiện biết, giúp khôi phục đường đi sau khi thuật toán kết thúc.

Relaxation có thể làm khóa ưu tiên của `v` giảm. Đây là lý do hàng đợi ưu tiên phải hỗ trợ thao tác cập nhật khóa, hoặc dùng một kỹ thuật khác để xử lý các bản ghi cũ.

## 3. Ý tưởng và bất biến đúng đắn của Dijkstra

Thuật toán duy trì tập `settled` gồm các đỉnh đã được hoàn tất. Mỗi vòng lặp chọn đỉnh `u` chưa hoàn tất có `dist[u]` nhỏ nhất, đưa `u` vào `settled`, rồi relax các cạnh đi ra từ `u`.

Bất biến chính:

**Khi một đỉnh `u` được chọn có khoảng cách tạm thời nhỏ nhất trong các đỉnh chưa hoàn tất, `dist[u]` đã bằng khoảng cách ngắn nhất thực sự từ `s` đến `u`.**

Lý do là mọi trọng số cạnh đều không âm. Giả sử tồn tại một đường đi ngắn hơn đến `u`. Trên đường đi đó, xét cạnh đầu tiên đi từ một đỉnh đã hoàn tất sang một đỉnh chưa hoàn tất. Khi đỉnh phía trước được xử lý, relaxation đã tạo cho đỉnh phía sau một nhãn không lớn hơn độ dài tiền tố của đường đi. Vì các cạnh còn lại không âm, nhãn đó không lớn hơn độ dài toàn đường đi giả định đến `u`. Điều này mâu thuẫn với việc `u` là đỉnh chưa hoàn tất có nhãn nhỏ nhất mà vẫn có khoảng cách lớn hơn đường đi ngắn hơn.

Do đó, khi `u` được lấy ra khỏi hàng đợi ưu tiên, khoảng cách của nó có thể được xem là cố định. Không cần cập nhật lại `u` sau thời điểm đó.

## 4. Dijkstra dùng mảng để chọn đỉnh nhỏ nhất

Cách đơn giản nhất là lưu `dist` trong một mảng và mỗi vòng quét tất cả đỉnh chưa hoàn tất để tìm đỉnh có khoảng cách nhỏ nhất.

```text
dijkstraArray(G, s):
    for each vertex v:
        dist[v] = infinity
        parent[v] = NIL
        settled[v] = false

    dist[s] = 0

    repeat at most V times:
        u = NIL
        for each vertex v:
            if not settled[v] and
               (u == NIL or dist[v] < dist[u]):
                u = v

        if u == NIL or dist[u] == infinity:
            break

        settled[u] = true

        for each edge (u, v, w) in adjacency[u]:
            if not settled[v] and dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u

    return (dist, parent)
```

### Đếm chi phí

Có tối đa `V` vòng lặp. Mỗi vòng quét `V` đỉnh để tìm `u`, nên tổng chi phí chọn đỉnh là:

\[
V\cdot O(V)=O(V^2).
\]

Với danh sách kề, mỗi đỉnh được hoàn tất tối đa một lần và danh sách cạnh đi ra của nó được duyệt một lần. Tổng số cạnh được xét là `O(E)` (với đồ thị vô hướng, danh sách kề lưu hai cung cho mỗi cạnh, nhưng vẫn là `O(E)`).

Vì vậy:

\[
\boxed{T_{array}(V,E)=O(V^2+E).}
\]

Với đồ thị đơn, `E=O(V²)`, nên thường viết gọn `O(V²)`. Nếu dùng ma trận kề, mỗi lần lấy `u` có thể quét cả hàng `V` phần tử để tìm các cạnh đi ra; tổng thời gian vẫn `O(V²)`.

### Bộ nhớ

Với danh sách kề, đồ thị chiếm `O(V+E)`, còn `dist`, `parent` và `settled` chiếm `O(V)`. Bộ nhớ tổng là:

\[
S_{array}=O(V+E).
\]

Với ma trận kề, phần biểu diễn đồ thị chiếm `O(V²)`.

## 5. Dijkstra với heap nhị phân

Thay vì quét toàn bộ mảng để tìm khoảng cách nhỏ nhất, ta lưu các đỉnh chưa hoàn tất trong một **min-heap**. Khóa của đỉnh `v` là `dist[v]`.

Min-heap bảo đảm phần tử có khóa nhỏ nhất nằm ở gốc. Với heap nhị phân có `h=O(log V)` mức:

- `insert(v, key)`: thêm một đỉnh và đẩy nó lên đúng vị trí, `O(log V)`.
- `extract-min()`: lấy đỉnh có khóa nhỏ nhất ở gốc, đưa phần tử cuối lên và vun đống, `O(log V)`.
- `decrease-key(v, newKey)`: giảm khóa của một đỉnh đang nằm trong heap rồi đẩy nó lên, `O(log V)`.

Kích thước heap không vượt quá `V` nếu mỗi đỉnh chỉ có một mục đang chờ. Vì vậy, chiều cao heap là `O(log V)`.

## 6. Decrease-key là gì?

Giả sử đỉnh `v` đang ở trong heap với khóa `12`. Khi xử lý một cạnh, thuật toán tìm được đường đi mới có độ dài `7`:

\[
dist[v]:12\longrightarrow 7.
\]

Ta phải cập nhật khóa của `v` từ `12` xuống `7`. Nếu chỉ sửa `dist[v]` trong mảng mà không sửa thứ tự heap, gốc heap có thể không còn là đỉnh có khóa nhỏ nhất. Khi đó, bước `extract-min` tiếp theo có thể chọn sai đỉnh.

Thao tác `decrease-key` thực hiện hai việc:

1. Ghi khóa mới cho đỉnh `v`.
2. So sánh với nút cha; nếu khóa mới nhỏ hơn, đổi chỗ với cha và tiếp tục đi lên cho đến khi bất biến min-heap được khôi phục.

Vì mỗi lần đổi chỗ đưa phần tử lên một mức và heap có `O(log V)` mức, `decrease-key` tốn `O(log V)`.

## 7. Heap có chỉ mục để tìm vị trí đỉnh

Một heap nhị phân thông thường lưu các phần tử trong mảng, nhưng để `decrease-key(v, key)` nhanh, ta phải biết `v` đang ở chỉ số nào trong mảng heap.

Một cách triển khai là duy trì thêm mảng vị trí:

\[
pos[v]=\text{chỉ số hiện tại của }v\text{ trong heap}.
\]

Nếu `v` không nằm trong heap, đặt `pos[v]=NIL`.

Mỗi khi heap đổi chỗ hai đỉnh `x` và `y`, phải cập nhật đồng thời:

```text
swapHeap(i, j):
    swap(heap[i], heap[j])
    pos[heap[i]] = i
    pos[heap[j]] = j
```

Nhờ `pos`, ta tìm được vị trí của `v` trong `O(1)` rồi thực hiện sift-up trong `O(log V)`. Nếu không có mảng vị trí hoặc handle tương đương, việc tìm `v` bằng cách quét heap có thể tốn `O(V)` và phá hỏng cận `O(log V)` của `decrease-key`.

## 8. Pseudocode Dijkstra với indexed binary heap

Trong cách triển khai dưới đây, heap chỉ chứa các đỉnh đã được phát hiện nhưng chưa hoàn tất. Mỗi đỉnh có tối đa một mục trong heap.

```text
dijkstraHeap(G, s):
    for each vertex v:
        dist[v] = infinity
        parent[v] = NIL
        pos[v] = NIL
        settled[v] = false

    dist[s] = 0
    insert(heap, s, 0)

    while heap is not empty:
        (u, du) = extractMin(heap)
        pos[u] = NIL

        if settled[u]:
            continue
        settled[u] = true

        for each edge (u, v, w) in adjacency[u]:
            if settled[v]:
                continue

            candidate = du + w
            if candidate < dist[v]:
                dist[v] = candidate
                parent[v] = u

                if pos[v] == NIL:
                    insert(heap, v, candidate)
                else:
                    decreaseKey(heap, v, candidate)

    return (dist, parent)
```

Trong một indexed heap được cài đặt nhất quán, đỉnh đã được lấy ra sẽ không được chèn lại vì các cạnh có trọng số không âm và đỉnh đó đã hoàn tất. Kiểm tra `settled` vẫn hữu ích để làm rõ bất biến và bảo vệ triển khai trước lỗi dữ liệu hoặc thay đổi mã.

Có thể khởi tạo heap với tất cả `V` đỉnh, trong đó nguồn có khóa `0` và các đỉnh khác có khóa `∞`. Khi đó, ta gọi `extract-min` tối đa `V` lần và chỉ gọi `decrease-key` khi tìm được đường đi tốt hơn. Cách chỉ chèn nguồn rồi thêm đỉnh khi được phát hiện thường tránh đưa các đỉnh không thể tới vào heap.

## 9. Đếm số thao tác của heap nhị phân

Với danh sách kề và cách chỉ chèn đỉnh khi được phát hiện:

- Mỗi đỉnh được chèn tối đa một lần: tối đa `V` lần `insert`.
- Mỗi đỉnh trong heap được lấy ra tối đa một lần: tối đa `V` lần `extract-min`.
- Mỗi cạnh được xét khi đỉnh đầu của nó được lấy ra: tổng `O(E)` lần relaxation.
- Một relaxation thành công có thể gây `decrease-key`; số lần thành công không vượt quá số cạnh được xét, nên có tối đa `O(E)` lần giảm khóa.

Mỗi thao tác heap tốn `O(log V)`. Do đó:

\[
\begin{aligned}
T_{heap}(V,E)
&=O(V\log V+V\log V+E\log V+E)\\
&=\boxed{O((V+E)\log V)}.
\end{aligned}
\]

Với đồ thị liên thông có ít nhất `V-1` cạnh, có thể viết gọn `O(E log V)`. Dạng `O((V+E) log V)` tổng quát hơn và vẫn đúng với đồ thị không liên thông.

Heap có chỉ mục chứa tối đa `V` đỉnh; mảng `pos`, `dist`, `parent` và `settled` đều có kích thước `O(V)`. Cộng với danh sách kề, bộ nhớ là:

\[
S_{heap}=O(V+E).
\]

## 10. Ví dụ: một lần decrease-key thay đổi thứ tự heap

Xét đồ thị có các cạnh có hướng:

```text
S -> A (4)
S -> B (1)
B -> A (2)
B -> C (5)
A -> C (1)
C -> D (3)
```

Nguồn là `S`. Ban đầu:

\[
dist[S]=0,\quad dist[A]=dist[B]=dist[C]=dist[D]=∞.
\]

Quá trình chính:

| Bước | Đỉnh lấy ra | Cập nhật | Khóa đang chờ sau cập nhật |
| ---: | --- | --- | --- |
| 1 | `S(0)` | `A:∞→4`, `B:∞→1` | `B:1`, `A:4` |
| 2 | `B(1)` | `A:4→3`, `C:∞→6` | `A:3`, `C:6` |
| 3 | `A(3)` | `C:6→4` | `C:4` |
| 4 | `C(4)` | `D:∞→7` | `D:7` |
| 5 | `D(7)` | Không có | Rỗng |

Ở bước 2, đường `S→B→A` có độ dài `1+2=3`, tốt hơn đường trực tiếp `S→A` dài `4`. Ta phải gọi `decrease-key(A,3)`. Ở bước 3, đường đến `C` qua `A` dài `3+1=4`, tốt hơn `6`, nên lại gọi `decrease-key(C,4)`.

Kết quả:

| Đỉnh | Khoảng cách ngắn nhất | Đường đi |
| --- | ---: | --- |
| `S` | `0` | `S` |
| `B` | `1` | `S → B` |
| `A` | `3` | `S → B → A` |
| `C` | `4` | `S → B → A → C` |
| `D` | `7` | `S → B → A → C → D` |

Mảng và heap tạo cùng kết quả. Heap chỉ làm cho bước tìm đỉnh có khoảng cách nhỏ nhất hiệu quả hơn trên đồ thị thưa.

## 11. So sánh độ phức tạp

Với danh sách kề:

| Cách chọn đỉnh | Thao tác chọn nhỏ nhất | Thao tác cập nhật khóa | Tổng thời gian |
| --- | --- | --- | --- |
| Mảng chưa sắp xếp | Quét `V` phần tử, `O(V)` mỗi lần | Cập nhật `dist` trực tiếp, `O(1)` | `O(V²+E)` |
| Heap nhị phân có `pos[]` | `extract-min`, `O(log V)` | `decrease-key`, `O(log V)` | `O((V+E) log V)` |

Với đồ thị thưa, `E=O(V)`, heap nhị phân cho:

\[
O((V+E)\log V)=O(V\log V),
\]

trong khi cách quét mảng là `O(V²)`. Khi `V` lớn và số cạnh gần tuyến tính, chênh lệch này đáng kể.

Với đồ thị dày, `E=Θ(V²)`, heap nhị phân cho `O(V² log V)`, còn cách quét mảng là `O(V²)`. Trong trường hợp này, mảng có thể tốt hơn cả về bậc tiệm cận lẫn hằng số triển khai.

## 12. Đồ thị thưa và đồ thị dày

Mật độ cạnh ảnh hưởng trực tiếp đến lựa chọn hàng đợi ưu tiên.

- **Đồ thị thưa:** `E` gần `V`, chẳng hạn mạng đường bộ hoặc mạng liên kết có số cạnh trung bình nhỏ. Heap nhị phân giảm chi phí chọn đỉnh từ `O(V²)` xuống `O(V log V)`.
- **Đồ thị dày:** số cạnh gần `V²`, chẳng hạn đồ thị có liên kết giữa phần lớn cặp đỉnh. Việc quét `V` phần tử để chọn đỉnh đã cùng bậc với lượng dữ liệu cạnh; mảng thường là lựa chọn hợp lý.

Một quy tắc so sánh thô là xem `E log V` so với `V²`. Nếu `E` nhỏ hơn nhiều so với `V²/log V`, heap có lợi thế tiệm cận. Đây không phải ngưỡng hiệu năng thực tế tuyệt đối vì còn phụ thuộc hằng số, biểu diễn đồ thị, bộ nhớ cache và chi phí của thao tác heap.

## 13. Decrease-key so với chèn bản ghi mới

Không phải thư viện hàng đợi ưu tiên nào cũng hỗ trợ `decrease-key` hoặc cung cấp handle để cập nhật một phần tử đang nằm trong heap. Một biến thể phổ biến là **lazy deletion**: mỗi khi tìm được khoảng cách tốt hơn, chèn một bản ghi mới `(candidate,v)` và để bản ghi cũ nằm lại. Khi lấy ra, bỏ qua bản ghi nếu khóa không còn bằng `dist[v]` hoặc đỉnh đã hoàn tất.

```text
if candidate < dist[v]:
    dist[v] = candidate
    parent[v] = u
    push(heap, (candidate, v))

...

(du, u) = popMin(heap)
if du != dist[u] or settled[u]:
    continue
```

Cách này đơn giản và tránh cần mảng `pos`, nhưng heap có thể chứa nhiều bản ghi cho cùng một đỉnh. Số bản ghi được chèn không vượt số lần relaxation thành công, tức `O(E)`; do đó bộ nhớ hàng đợi có thể là `O(E)` thay vì `O(V)`. Với heap nhị phân, thời gian vẫn có cận `O((V+E) log(E+1))`, thường viết `O((V+E) log V)` cho đồ thị đơn vì `E=O(V²)`.

Hai cách có cùng mục tiêu nhưng khác chi phí bộ nhớ và thao tác:

| Tiêu chí | Indexed heap + decrease-key | Lazy duplicate entries |
| --- | --- | --- |
| Số bản ghi mỗi đỉnh | Tối đa một | Có thể nhiều |
| Cập nhật khoảng cách | Sửa khóa hiện có | Chèn bản ghi mới |
| Cấu trúc phụ | Cần `pos[]` hoặc handle | Không cần tìm vị trí trong heap |
| Kích thước heap | `O(V)` | Có thể `O(E)` |
| Xử lý bản ghi cũ | Không cần bản sao cũ | Bỏ qua khi lấy ra |

Nếu đề bài yêu cầu phân tích thao tác `decrease-key`, cần dùng indexed heap hoặc một cấu trúc cung cấp handle tương đương. Không được mô tả cách chèn bản ghi mới như thể nó thực hiện decrease-key.

## 14. Vì sao chỉ giảm khóa, không tăng khóa?

Trong Dijkstra, `dist[v]` bắt đầu từ `∞` và chỉ được thay bằng độ dài một đường đi vừa tìm thấy. Mỗi cập nhật chỉ xảy ra khi:

\[
candidate<dist[v].
\]

Vì vậy, khóa chỉ giảm. Heap nhị phân có thể khôi phục thứ tự bằng sift-up; không cần thao tác tăng khóa hay sift-down cho một relaxation thành công.

Khi một đỉnh được `extract-min`, nó được hoàn tất. Với trọng số không âm, không tồn tại đường đi sau đó làm giảm khoảng cách của đỉnh đã hoàn tất. Nếu triển khai phát hiện một relaxation làm giảm khóa của đỉnh đã hoàn tất, thường có lỗi trong thuật toán, dữ liệu có cạnh âm hoặc sai số số học đã làm hỏng phép so sánh.

## 15. Ảnh hưởng của biểu diễn đồ thị

Hàng đợi ưu tiên không phải thành phần duy nhất quyết định độ phức tạp. Cách lưu cạnh cũng quan trọng.

### Danh sách kề

Mỗi đỉnh lưu danh sách các cạnh đi ra. Bộ nhớ `O(V+E)`, và tổng thời gian duyệt tất cả danh sách kề là `O(V+E)`. Đây là biểu diễn phù hợp với đồ thị thưa và thường được kết hợp với heap nhị phân.

### Ma trận kề

Ma trận `V×V` dùng `O(V²)` bộ nhớ. Kiểm tra có cạnh giữa hai đỉnh mất `O(1)`, nhưng quét hàng để tìm tất cả hàng xóm tốn `O(V)`. Dijkstra dùng mảng cùng ma trận kề có thời gian `O(V²)`.

Nếu dùng heap nhị phân nhưng vẫn quét toàn bộ hàng của ma trận ở mỗi đỉnh, chi phí quét hàng đã là `O(V²)`, trong khi thao tác heap thêm overhead `O(log V)`. Khi đồ thị dày và dùng ma trận, cách quét mảng thường hợp lý hơn.

## 16. Khôi phục đường đi

Mỗi khi relaxation cải thiện `dist[v]`, ta gán:

\[
parent[v]=u.
\]

Sau khi thuật toán kết thúc, có thể khôi phục đường đi từ `s` đến `t` bằng cách lần theo `parent[t]`, rồi `parent[parent[t]]`, cho đến nguồn. Đảo ngược dãy thu được để có đường đi theo thứ tự từ nguồn đến đích.

Nếu không có đường đi, `dist[t]=∞` và `parent[t]=NIL`. Thời gian khôi phục một đường đi có `L` cạnh là `O(L)`, tối đa `O(V)` với đường đi đơn trong đồ thị.

Nếu chỉ cần khoảng cách, có thể bỏ `parent` để tiết kiệm `O(V)` bộ nhớ. Nếu cần đường đi ngắn nhất cho mọi đích, lưu `parent` là cách phổ biến.

## 17. Trường hợp trọng số bằng nhau và nhiều đường đi tối ưu

Nếu có nhiều đường đi cùng độ dài ngắn nhất, điều kiện cập nhật thường dùng dấu `<`:

\[
candidate<dist[v].
\]

Khi bằng nhau, thuật toán giữ `parent[v]` hiện tại. Nếu muốn chọn một đường đi theo quy tắc phụ, chẳng hạn ít cạnh hơn hoặc ưu tiên thứ tự đỉnh, phải đưa quy tắc đó vào khóa hoặc phép so sánh một cách nhất quán.

Các cạnh trọng số `0` không làm mất tính đúng đắn của Dijkstra. Tuy nhiên, nếu muốn dựng cây đường đi ngắn nhất không có chu trình khi có nhiều cạnh `0`, cần tránh thay `parent` tùy tiện khi khoảng cách bằng nhau; chỉ cập nhật cha khi tiêu chí phụ được chứng minh không tạo chu trình.

## 18. Giới hạn số học và giá trị vô cực

Trong triển khai thực tế, `dist[u]+w` có thể tràn số nếu kiểu dữ liệu không đủ lớn. Khi đó, một đường đi dài có thể biến thành số âm hoặc số nhỏ bất thường và phá vỡ thứ tự ưu tiên.

Cần:

- Chọn kiểu số đủ miền biểu diễn cho tổng trọng số.
- Kiểm tra tràn trước phép cộng nếu miền dữ liệu không bảo đảm an toàn.
- Dùng một biểu diễn `∞` không thể bị nhầm với khoảng cách hữu hạn hợp lệ.
- Xác định cách xử lý NaN nếu trọng số là số dấu phẩy động; so sánh với NaN không tuân theo thứ tự thông thường.
- Nếu yêu cầu chính xác, cân nhắc số nguyên hoặc biểu diễn số học phù hợp thay vì so sánh số thực gần đúng một cách tùy tiện.

Đây là các vấn đề về mô hình số học và tính đúng đắn; chúng không làm thay đổi số lần thao tác heap trong phân tích cấu trúc, nhưng có thể khiến kết quả thuật toán sai nếu bỏ qua.

## 19. Bảng tổng hợp chi phí

Giả sử dùng danh sách kề và trọng số không âm:

| Thành phần | Dijkstra với mảng | Dijkstra với indexed binary heap |
| --- | --- | --- |
| Chọn đỉnh nhỏ nhất | `O(V)` mỗi vòng, tổng `O(V²)` | `extract-min`, `O(log V)` mỗi đỉnh |
| Relaxation | `O(E)` lần xét cạnh | `O(E)` lần xét cạnh |
| Cập nhật khóa | Ghi mảng `dist`, `O(1)` mỗi lần thành công | `decrease-key`, `O(log V)` mỗi lần thành công |
| Số lần lấy đỉnh | Tối đa `V` | Tối đa `V` |
| Số lần giảm khóa | Không dùng heap | Tối đa `O(E)` |
| Tổng thời gian | `O(V²+E)` | `O((V+E) log V)` |
| Bộ nhớ phụ trợ | `O(V)` | `O(V)` |
| Bộ nhớ gồm danh sách kề | `O(V+E)` | `O(V+E)` |

Với đồ thị đơn, `E=O(V²)`, nên cách mảng thường được viết `O(V²)`. Với đồ thị thưa, heap thường có lợi thế; với đồ thị dày, quét mảng có thể tốt hơn.

## 20. Quy trình lựa chọn cách triển khai

Khi thiết kế Dijkstra, hãy làm theo các bước:

1. Kiểm tra mọi trọng số có không âm không.
2. Xác định đồ thị có hướng hay vô hướng, số đỉnh `V` và số cạnh `E`.
3. Chọn biểu diễn: danh sách kề cho đồ thị thưa, ma trận kề khi đồ thị dày hoặc cần kiểm tra cạnh trực tiếp.
4. Ước lượng mật độ cạnh để so sánh `V²` với `(V+E)log V`.
5. Nếu dùng heap nhị phân, quyết định dùng indexed heap có `pos[]` để hỗ trợ decrease-key hay lazy duplicate entries.
6. Đếm tối đa `V` lần extract-min, `O(E)` lần relaxation và số lần giảm khóa thành công.
7. Kiểm tra bất biến heap sau insert, extract-min và decrease-key.
8. Giữ bất biến Dijkstra: chỉ hoàn tất đỉnh nhỏ nhất chưa hoàn tất; không cập nhật đỉnh đã hoàn tất.
9. Xử lý đồ thị không liên thông, giá trị vô cực và tràn số.
10. Nếu cần đường đi, lưu `parent` khi relaxation thành công.

```mermaid
flowchart TD
    A[Đồ thị có trọng số] --> B{Có cạnh âm?}
    B -->|Có| C[Dijkstra không áp dụng]
    B -->|Không| D[Đếm V và E, chọn biểu diễn]
    D --> E{Đồ thị thưa?}
    E -->|Có| F[Danh sách kề + indexed binary heap]
    E -->|Không, đồ thị dày| G[Mảng quét min + ma trận hoặc danh sách kề]
    F --> H[extract-min và relax cạnh]
    H --> I{Khoảng cách giảm?}
    I -->|Có| J[insert hoặc decrease-key]
    I -->|Không| K[Tiếp tục]
    J --> K
    K --> L{Heap còn đỉnh?}
    L -->|Có| H
    L -->|Không| M[Trả dist và parent]
    G --> N[Quét đỉnh chưa hoàn tất và relax cạnh]
    N --> O[Trả dist và parent]
```

## 21. Những lỗi thường gặp

- **Dùng Dijkstra với cạnh âm:** điều kiện trọng số không âm là nền tảng của bước hoàn tất đỉnh.
- **Chỉ cập nhật `dist` mà quên heap:** thứ tự min-heap sẽ sai nếu khóa thay đổi mà không gọi decrease-key hoặc chèn bản ghi mới.
- **Tìm vị trí đỉnh bằng quét heap:** thao tác tìm `v` có thể tốn `O(V)`, làm mất lợi ích của decrease-key.
- **Không cập nhật `pos[]` khi đổi chỗ:** heap có thể cập nhật nhầm phần tử hoặc phá hỏng chỉ mục.
- **Không bỏ bản ghi cũ trong lazy heap:** một khoảng cách lỗi thời có thể khiến xử lý lặp hoặc dùng dữ liệu sai.
- **Nhầm số lần relaxation với số lần decrease-key:** chỉ relaxation làm giảm nhãn mới cần cập nhật khóa; số lần thành công không vượt `O(E)`.
- **Bỏ qua mật độ đồ thị:** heap không phải lúc nào cũng nhanh hơn quét mảng, nhất là khi `E=Θ(V²)`.
- **Dùng heap với ma trận kề mà vẫn quét hàng:** chi phí quét `O(V²)` vẫn còn và heap có thể thêm overhead.
- **Coi mọi phép cộng trọng số là an toàn:** tràn số hoặc NaN có thể phá vỡ thứ tự khoảng cách.
- **Cập nhật cha khi khoảng cách bằng nhau mà không có quy tắc:** có thể tạo cây cha không ổn định hoặc chu trình với cạnh trọng số `0`.

## 22. Danh sách kiểm tra

Trước khi phân tích hoặc cài đặt Dijkstra, hãy tự hỏi:

- Tất cả trọng số cạnh có không âm không?
- Đang dùng danh sách kề hay ma trận kề?
- `extract-min` được thực hiện bằng quét mảng hay heap?
- Nếu dùng heap, có `pos[]` hoặc handle để tìm đỉnh trong `O(1)` không?
- `decrease-key` có sift-up và cập nhật chỉ mục đúng không?
- Mỗi đỉnh được lấy ra tối đa một lần chưa?
- Mỗi cạnh được xét bao nhiêu lần theo biểu diễn đã chọn?
- Số lần relaxation thành công có được tính vào số lần decrease-key không?
- Đã giữ đúng bất biến khoảng cách của các đỉnh đã hoàn tất chưa?
- Cận cuối cùng là `O(V²+E)` hay `O((V+E)log V)` theo cấu trúc thực tế?
- Mật độ đồ thị có khiến một lựa chọn khác tốt hơn không?
- Đã tính bộ nhớ cho đồ thị, heap, `pos`, `dist` và `parent` chưa?

Dijkstra với mảng chọn đỉnh nhỏ nhất bằng cách quét `V` phần tử ở mỗi vòng, cho thời gian `O(V²+E)`. Dijkstra với heap nhị phân giảm chi phí chọn đỉnh xuống `O(log V)` và dùng `decrease-key` để sửa khóa khi tìm thấy đường đi ngắn hơn, đạt `O((V+E)log V)`. Heap có chỉ mục bảo đảm tìm vị trí đỉnh nhanh; còn lựa chọn giữa mảng và heap phụ thuộc mật độ đồ thị, biểu diễn cạnh và yêu cầu về bộ nhớ. Cả hai cách đều dựa trên điều kiện trọng số không âm và cùng bất biến chọn đỉnh chưa hoàn tất có khoảng cách nhỏ nhất.
