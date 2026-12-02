# Heap Fibonacci, cập nhật lười và bảo đảm khấu hao

Binary heap là lựa chọn phổ biến cho hàng đợi ưu tiên vì thêm phần tử và lấy phần tử nhỏ nhất đều có thời gian `O(log n)`, còn xem phần tử nhỏ nhất là `O(1)`. Nhưng trong một số thuật toán đồ thị, thao tác **giảm khóa ưu tiên (decrease-key)** có thể xảy ra rất nhiều lần. Nếu mỗi lần đều phải đi lên heap theo chiều cao, chi phí cộng dồn có thể đáng kể.

**Fibonacci heap** được thiết kế để làm cho `decrease-key` có chi phí **khấu hao `O(1)`**, đồng thời hỗ trợ `insert` và `meld` với chi phí khấu hao `O(1)`. Ý tưởng chính là **trì hoãn một phần công việc cấu trúc**: không lập tức hợp nhất các cây sau mỗi lần thêm, mà để việc gom các cây cùng bậc diễn ra khi lấy phần tử nhỏ nhất. Khi một nút mất con, thuật toán cũng chỉ cắt nó khi cần; các lần cắt dây chuyền được kiểm soát bằng bit đánh dấu và phân tích thế năng.

Bài thuộc chương **Heap và hàng đợi ưu tiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **cấu trúc Fibonacci heap, cập nhật lười và phương pháp phân tích khấu hao**, đặc biệt là phương pháp thế năng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả Fibonacci heap như một tập các cây có thứ tự heap, cùng danh sách gốc và con trỏ minimum.
2. Giải thích vì sao cấu trúc trì hoãn consolidation sau `insert` và `meld`.
3. Mô tả thao tác `extract-min`, gom các cây có cùng bậc và cập nhật con trỏ minimum.
4. Giải thích `cut` và `cascading cut`, cùng vai trò của bit `mark`.
5. Phân biệt độ phức tạp thực tế của một thao tác với **độ phức tạp khấu hao** trên một chuỗi thao tác.
6. Dùng hàm thế năng `Φ(H)=t(H)+2m(H)` để giải thích các cận khấu hao.
7. Hiểu vì sao bậc tối đa của một nút là `O(log n)` nhờ quan hệ với dãy Fibonacci.
8. Phân biệt lazy consolidation của Fibonacci heap với lazy invalidation dùng các entry cũ trong một priority queue.
9. So sánh Fibonacci heap với binary heap và chọn cấu trúc theo workload.
10. Nhận diện ứng dụng của `decrease-key` trong Dijkstra và Prim.

## 2. Vì sao binary heap chưa phải lựa chọn tối ưu cho mọi workload?

Với binary min-heap:

| Thao tác | Độ phức tạp |
|---|---:|
| `find-min` / `peek` | `O(1)` |
| `insert` | `O(log n)` |
| `extract-min` | `O(log n)` |
| `decrease-key` nếu có handle | `O(log n)` |
| `meld` hai heap | Thường `O(n)` nếu phải gộp rồi dựng lại |

Trong Dijkstra, một đỉnh có thể được cải thiện khoảng cách nhiều lần trước khi được chốt. Mỗi lần tìm thấy đường ngắn hơn có thể gọi `decrease-key`. Với đồ thị có nhiều cạnh, số lần giảm khóa có thể gần `O(E)`, trong đó `E` là số cạnh.

Fibonacci heap giảm chi phí khấu hao của thao tác này xuống `O(1)`. Đổi lại, cấu trúc phức tạp hơn, dùng nhiều con trỏ và thường có hằng số thực thi lớn hơn binary heap.

**Điểm cần nhớ:** Fibonacci heap không làm mọi thao tác đều nhanh hơn binary heap. Nó đặc biệt có lợi trong phân tích lý thuyết khi workload có nhiều `decrease-key` và/hoặc `meld`.

## 3. Cấu trúc tổng thể của Fibonacci heap

Fibonacci heap không phải một cây duy nhất. Nó là **một tập các cây có thứ tự heap** (heap-ordered trees).

Một heap thường lưu:

```text
FibonacciHeap:
    min        // con trỏ tới root có key nhỏ nhất
    n          // tổng số node
    root_list  // danh sách vòng, liên kết đôi các root

Node:
    key
    value
    parent
    child
    left
    right
    degree
    mark
```

Ý nghĩa:

- `min`: trỏ tới root có khóa nhỏ nhất theo comparator.
- `n`: số nút đang có trong heap.
- `root_list`: danh sách vòng liên kết đôi chứa mọi root.
- `parent`: cha của nút; root có `parent = None`.
- `child`: một nút con bất kỳ (hoặc `None` nếu không có con).
- `left`, `right`: hai liên kết trong danh sách vòng cùng cấp.
- `degree`: số con trực tiếp.
- `mark`: cho biết nút không phải root đã mất ít nhất một con kể từ lần nó trở thành con của một nút khác.

Các cây thỏa **min-heap order**: khóa của cha không lớn hơn khóa của bất kỳ con nào. Vì vậy minimum của toàn heap luôn nằm ở một root; con trỏ `min` cho phép đọc nó trực tiếp.

### Danh sách vòng liên kết đôi

Danh sách root và danh sách con thường là danh sách vòng liên kết đôi:

```text
       +-------------------------------+
       |                               |
       v                               |
    [A] <----> [B] <----> [C] <----> [D]
     ^                                 |
     +---------------------------------+

Mỗi node có thể được tháo khỏi danh sách hoặc nối vào
danh sách khác bằng một số phép cập nhật pointer.
```

Nhờ vậy, cắt một node khỏi danh sách anh em hoặc nối hai danh sách root có thể thực hiện trong `O(1)` phép gán con trỏ, nếu đã có handle tới node.

## 4. Bất biến của Fibonacci heap

Fibonacci heap duy trì các bất biến:

1. **Heap order:** mỗi node cha có khóa nhỏ hơn hoặc bằng khóa của các con (với min-heap).
2. **Root list:** mọi node không có parent đều nằm trong danh sách root.
3. **Child list:** mỗi node con xuất hiện đúng một lần trong danh sách con của parent.
4. **Degree:** `degree(x)` bằng số con trực tiếp thực tế của `x`.
5. **Minimum pointer:** nếu heap không rỗng, `min` trỏ tới root có khóa nhỏ nhất.
6. **Mark:** root không cần mark; node không phải root có thể được đánh dấu sau lần mất con đầu tiên.
7. **Số node:** `n` bằng tổng số node trong tất cả các cây.

Không có yêu cầu các cây phải có cùng chiều cao hoặc cùng bậc. Fibonacci heap có thể giữ nhiều cây root trong một thời gian; việc giảm số cây được trì hoãn tới `extract-min`.

## 5. Ý tưởng cập nhật lười (lazy consolidation)

Trong binary heap, mỗi lần insert phải sift-up để đưa phần tử vào vị trí phù hợp trong một cây hoàn chỉnh duy nhất.

Trong Fibonacci heap, insert đơn giản hơn:

1. Tạo một node riêng lẻ, chưa có con.
2. Thêm node đó vào root list.
3. Nếu khóa mới nhỏ hơn `min`, cập nhật `min`.
4. Tăng `n`.

Không cần gộp cây, không cần tìm vị trí sâu hơn. Sau nhiều lần insert, root list có thể có rất nhiều cây một node.

**Lazy consolidation** có nghĩa là trì hoãn việc hợp nhất các cây cho tới khi `extract-min`. Khi cần lấy minimum, thuật toán mới gom các root có cùng bậc để giới hạn số cây còn lại.

```text
Sau nhiều insert:

Root list:
  [4] <-> [9] <-> [2] <-> [7] <-> [5]
          min = [2]

Chưa cần hợp nhất các cây ngay.

Khi extract-min:
  - bỏ root [2]
  - đưa các con của [2] lên root list
  - hợp nhất các root cùng degree
  - tìm min mới
```

Đây là một hình thức **trì hoãn công việc**: insert rẻ, còn extract-min nhận phần chi phí consolidation đã tích lũy.

## 6. Insert và find-min

### Insert

Mã giả:

```text
INSERT(H, key, value):
    x = new singleton node(key, value)
    add x to H.root_list

    if H.min == NIL or x.key < H.min.key:
        H.min = x

    H.n = H.n + 1
    return handle(x)
```

Node mới có:

- `parent = None`
- `child = None`
- `degree = 0`
- `mark = false`

Insert cần một số lượng hằng số phép gán pointer và một lần so sánh khóa. Chi phí thực tế là `O(1)`.

### Find-min

```text
FIND-MIN(H):
    return H.min
```

Vì `min` luôn được cập nhật khi insert, meld, decrease-key và extract-min, thao tác này có thời gian `O(1)` worst-case.

## 7. Meld: gộp hai Fibonacci heap

Giả sử hai heap `H1` và `H2` có cùng comparator, chứa hai tập node không giao nhau. Ta có thể:

1. Nối danh sách root của `H1` và `H2` thành một danh sách vòng.
2. Chọn con trỏ minimum nhỏ hơn trong `H1.min` và `H2.min`.
3. Cộng số node.

```text
MELD(H1, H2):
    H.root_list = concatenate(H1.root_list, H2.root_list)
    H.min = smaller(H1.min, H2.min)
    H.n = H1.n + H2.n
    return H
```

Với danh sách vòng liên kết đôi, việc nối hai root list tốn `O(1)` phép cập nhật. Không cần consolidation ngay. Do đó `meld` có chi phí `O(1)` thực tế và `O(1)` khấu hao.

API cần quy định ownership sau meld: `H1` và `H2` có còn dùng được độc lập hay bị tiêu thụ/invalidated? Không được để hai heap cùng quản lý một node sau khi gộp.

## 8. Extract-min: lấy root nhỏ nhất và consolidation

`extract-min` là thao tác phức tạp hơn:

1. Lưu node `z = H.min`.
2. Đưa tất cả con của `z` lên root list; đặt parent của chúng thành `None` và `mark=false`.
3. Gỡ `z` khỏi root list.
4. Nếu không còn root, đặt `min=None`.
5. Nếu còn root, chạy consolidation để hợp nhất các root có cùng degree.
6. Quét root list sau consolidation để tìm minimum mới.
7. Giảm `n` và trả entry của `z`.

### Vì sao cần gom các root cùng degree?

Nếu có hai root cùng degree `d`, ta có thể **link** chúng: root có khóa lớn hơn trở thành con của root có khóa nhỏ hơn. Degree của root mới tăng lên một.

```text
Trước link (cùng degree):

      3                 8
    /   \             /   \
   ...  ...          ...  ...

Sau link:

          3
       /  |  \
      ... ... 8
               / \
             ... ...

Root có key nhỏ hơn giữ vai trò cha.
```

Sau khi gom, mỗi bậc chỉ còn tối đa một root. Vì bậc tối đa là `O(log n)`, số root sau consolidation cũng là `O(log n)`.

## 9. Consolidation bằng bảng theo degree

Ta dùng một mảng tạm `A`, trong đó `A[d]` giữ một root có degree `d` nếu đã gặp.

Mã giả khái quát:

```text
CONSOLIDATE(H):
    A = empty array indexed by degree

    for each root w in a snapshot of H.root_list:
        if w.parent != NIL:
            continue
        x = w
        d = x.degree

        while A[d] is not empty:
            y = A[d]
            if y.key < x.key:
                swap(x, y)
            link(y, x)
            A[d] = empty
            d = x.degree

        A[d] = x

    rebuild H.root_list from all non-empty A[d]
    H.min = the root with smallest key
```

Trong cài đặt thực tế, cần cẩn thận khi duyệt root list vì thao tác link thay đổi danh sách. Có thể chụp danh sách root ban đầu hoặc lặp qua các node theo cách bảo đảm không bỏ sót node chưa xử lý.

`link(y, x)` phải:

- Gỡ `y` khỏi root list.
- Đặt `y.parent = x`.
- Đưa `y` vào danh sách con của `x`.
- Tăng `x.degree`.
- Đặt `y.mark = false`.

Chỉ link hai root khi chúng có cùng degree, và giữ root có key nhỏ hơn làm cha để bảo toàn heap order.

## 10. Cut: cắt một node khỏi cha

Khi giảm khóa của một node `x`, khóa mới có thể nhỏ hơn khóa cha `y`. Nếu để `x` làm con, heap order bị phá.

Ta **cut** `x` khỏi `y`:

1. Gỡ `x` khỏi danh sách con của `y`.
2. Giảm `y.degree`.
3. Đặt `x.parent=None`.
4. Đặt `x.mark=false`.
5. Thêm `x` vào root list.
6. Cập nhật `min` nếu cần.

```text
CUT(H, x, y):
    remove x from y.child_list
    y.degree = y.degree - 1
    x.parent = NIL
    x.mark = false
    add x to H.root_list
```

Nhờ danh sách vòng liên kết đôi, việc tháo và nối node đã biết vị trí có thể thực hiện trong `O(1)`.

## 11. Mark và cascading cut

Fibonacci heap cho phép một node không phải root mất **một con** mà chưa bị cắt khỏi cha. Khi mất con đầu tiên, ta đặt `mark=true`.

Nếu node đã mark lại mất thêm một con nữa, ta cắt node đó khỏi cha và đưa nó lên root list. Sau đó xét tiếp cha của nó. Quá trình có thể lan truyền lên nhiều tầng, gọi là **cascading cut** (cắt dây chuyền).

Quy tắc:

- Node không phải root chưa mark mất con đầu tiên → đánh dấu nó.
- Node đã mark mất thêm con → cắt node đó, rồi tiếp tục kiểm tra cha.
- Node được cắt trở thành root và mark được đặt lại `false`.

Mã giả:

```text
CASCADING-CUT(H, y):
    z = y.parent

    if z != NIL:
        if y.mark == false:
            y.mark = true
        else:
            CUT(H, y, z)
            CASCADING-CUT(H, z)
```

Mark ghi nhận việc node đã mất một con kể từ lần được nối dưới một parent. Giới hạn mất tối đa một con trước khi bị cắt giúp ta chứng minh rằng một node bậc `k` phải có cây con đủ lớn, từ đó giới hạn bậc tối đa.

## 12. Decrease-key

Thao tác `decrease-key` cần handle tới node cần cập nhật:

1. Kiểm tra khóa mới không lớn hơn khóa cũ theo quy ước min-heap.
2. Gán khóa mới.
3. Nếu node có parent và khóa mới nhỏ hơn khóa parent, cut node đó.
4. Gọi cascading cut trên parent cũ.
5. Nếu khóa mới nhỏ hơn `H.min.key`, cập nhật `H.min`.

```text
DECREASE-KEY(H, x, new_key):
    if new_key > x.key:
        error "new key is larger"

    x.key = new_key
    y = x.parent

    if y != NIL and x.key < y.key:
        CUT(H, x, y)
        CASCADING-CUT(H, y)

    if H.min == NIL or x.key < H.min.key:
        H.min = x
```

Nếu node `x` đang là root, không cần cut. Nếu khóa mới vẫn không nhỏ hơn parent, heap order được giữ và không có thay đổi cấu trúc.

Một lần `decrease-key` có thể gây nhiều cascading cut trong trường hợp xấu, nhưng chi phí **khấu hao** là `O(1)`. Đây là kết quả quan trọng nhất của Fibonacci heap.

## 13. Hàm thế năng: đếm công việc đã trì hoãn

Để phân tích khấu hao, định nghĩa:

\[
\boxed{\Phi(H)=t(H)+2m(H)}
\]

Trong đó:

- `t(H)`: số root hiện có trong root list.
- `m(H)`: số node không phải root đang được đánh dấu `mark=true`.

Hàm thế năng luôn không âm:

\[
\Phi(H)\ge 0.
\]

Ý nghĩa trực giác:

- Nhiều root nghĩa là có nhiều cây chưa được gom; `extract-min` có thể phải làm thêm việc.
- Nhiều node marked nghĩa là đã có các node mất con và có thể gây cascading cut sau này.
- Hệ số `2` đặt một khoản “tín dụng” đủ để trả cho chi phí cắt dây chuyền.

Độ phức tạp khấu hao của thao tác thứ `i` được định nghĩa:

\[
\boxed{\hat c_i=c_i+\Phi(H_i)-\Phi(H_{i-1})}
\]

Trong đó `c_i` là chi phí thực tế, `H_{i-1}` là trạng thái trước và `H_i` là trạng thái sau thao tác.

Nếu một thao tác tốn nhiều công việc thực tế nhưng làm thế năng giảm mạnh, chi phí khấu hao có thể nhỏ. Nếu thao tác rẻ nhưng làm tăng thế năng, nó “nạp tín dụng” cho các thao tác sau.

## 14. Vì sao tổng chi phí khấu hao giới hạn tổng chi phí thực tế?

Cộng công thức qua `N` thao tác:

\[
\sum_{i=1}^{N}\hat c_i
=\sum_{i=1}^{N}c_i+\Phi(H_N)-\Phi(H_0).
\]

Sắp xếp lại:

\[
\sum_{i=1}^{N}c_i
=\sum_{i=1}^{N}\hat c_i+\Phi(H_0)-\Phi(H_N).
\]

Vì `Φ(H_N) ≥ 0`:

\[
\boxed{
\sum_{i=1}^{N}c_i
\le
\sum_{i=1}^{N}\hat c_i+\Phi(H_0)
}
\]

Nếu heap ban đầu rỗng thì `Φ(H_0)=0`. Do đó, nếu tổng chi phí khấu hao của chuỗi thao tác là `O(f(N))`, tổng chi phí thực tế cũng là `O(f(N))`.

**Khấu hao không có nghĩa mỗi thao tác đều chạy trong cận đó.** Nó bảo đảm tổng chi phí của một chuỗi thao tác; một thao tác riêng lẻ vẫn có thể đắt hơn cận khấu hao.

## 15. Phân tích khấu hao của insert và meld

### Insert

Insert tạo một root mới:

- Chi phí thực tế `c_i=O(1)`.
- Số root tăng một: `Δt=+1`.
- Số node marked không đổi: `Δm=0`.

Vì vậy:

\[
\Delta\Phi=1,\qquad
\hat c_i=O(1)+1=O(1).
\]

Insert có chi phí `O(1)` khấu hao.

### Meld

Với hai heap rời nhau, cùng comparator:

- Nối hai root list tốn `O(1)`.
- Chọn minimum mới tốn `O(1)`.
- Số root và số marked của heap kết quả bằng tổng hai heap trước đó.

Do đó thế năng kết quả bằng tổng thế năng đầu vào; không cần trả một khoản consolidation ngay lúc meld. Chi phí meld là `O(1)` khấu hao (và `O(1)` phép nối danh sách trong mô hình pointer).

## 16. Phân tích khấu hao của decrease-key

Giả sử một lần `decrease-key` gây `c` lần cut, tính cả lần cắt node mục tiêu nếu có.

Mỗi cut:

- Tăng số root thêm một, nên `t` tăng `c`.
- Mỗi node marked bị cắt được bỏ mark, làm `m` giảm.
- Khi quá trình dừng ở một node chưa mark, node đó có thể được đánh dấu, làm `m` tăng tối đa một.

Với `c` lần cut, trong số các node bị cắt, tối đa `c−1` node trước đó đã marked (các node cascade); một node dừng cuối cùng có thể vừa được mark. Vì thế:

\[
\Delta m\le 1-(c-1)=2-c.
\]

Suy ra:

\[
\Delta\Phi=\Delta t+2\Delta m
\le c+2(2-c)=4-c.
\]

Trong mô hình đếm mỗi cut và thao tác đánh dấu là một số hằng đơn vị, chi phí thực tế không vượt quá số lần cut cộng một hằng số cố định:

\[
c_i\le c+c_0.
\]

Kết hợp với thay đổi thế năng:

\[
\hat c_i=c_i+\Delta\Phi
\le (c+c_0)+(4-c)=c_0+4=O(1).
\]

Đây là trực giác của phân tích: những lần cut dây chuyền tốn thời gian thật, nhưng các mark đã tích lũy từ trước cung cấp thế năng để bù chi phí đó.

## 17. Vì sao extract-min có chi phí khấu hao O(log n)?

Trước khi consolidation, root list có thể chứa `t` root, thậm chí `Θ(n)` root sau nhiều insert.

`extract-min` có thể cần:

- Gỡ root minimum.
- Đưa các con của nó lên root list.
- Duyệt danh sách root.
- Link các root trùng degree.
- Tìm minimum mới.

Chi phí thực tế có dạng `O(t + D(n))`, trong đó `D(n)` là bậc tối đa của một node. Sau consolidation, mỗi degree chỉ còn tối đa một root, nên số root còn lại là `O(D(n))`.

Thế năng giảm do số root giảm:

- Trước thao tác có `t` root.
- Sau consolidation có tối đa `D(n)+1` root.
- Việc đưa con của minimum lên root và link các root đã được tính trong số root cuối cùng; link làm giảm root count.
- Các mark của con minimum được xóa khi đưa chúng lên root, không làm tăng số mark.

Vì vậy phần thay đổi thế năng có một thành phần giảm xấp xỉ `t-D(n)`, bù lại chi phí quét root list. Sau khi triệt tiêu thành phần phụ thuộc `t`, còn:

\[
\boxed{\hat c_{\mathrm{extract-min}}=O(D(n)).}
\]

Ở mục tiếp theo, ta chứng minh `D(n)=O(log n)`. Do đó:

\[
\boxed{\hat c_{\mathrm{extract-min}}=O(\log n).}
\]

Một lần extract-min riêng lẻ vẫn có thể tốn `O(n)` trong trường hợp root list rất lớn; cận logarithmic là cận **khấu hao** trên chuỗi thao tác.

## 18. Vì sao bậc tối đa chỉ là O(log n)?

Điểm khó là một Fibonacci heap không bắt buộc cây phải cân bằng theo chiều cao. Tuy nhiên, quy tắc mark/cascading cut bảo đảm **mỗi node có degree `k` phải có ít nhất một số lượng node tăng theo dãy Fibonacci**.

Gọi các con của một node `x` theo thứ tự chúng được link vào `x` là `y1, y2, ..., yk`.

- Con thứ nhất có degree ít nhất `0`.
- Con thứ hai có degree ít nhất `0`.
- Khi con thứ `i` được link, `x` đã có ít nhất `i−1` con. Hai root được link phải có cùng degree, nên con mới có degree ít nhất `i−1` tại thời điểm link.
- Sau khi trở thành con của `x`, nó có thể mất tối đa một con mà vẫn ở lại. Nếu mất con thứ hai, cascading cut sẽ tách nó khỏi `x`.
- Vì vậy degree hiện tại của `yi` ít nhất `max(0, i−2)`.

Gọi `S(k)` là số node nhỏ nhất trong cây gốc có degree `k`. Từ các cận degree của con:

\[
S(0)=1,\quad S(1)\ge2,
\]

và với `k≥2`:

\[
S(k)\ge 1+\sum_{i=1}^{k}S(\max(0,i-2)).
\]

Các giá trị nhỏ đầu tiên:

| Degree `k` | Số node nhỏ nhất `S(k)` | Số Fibonacci tương ứng |
|---:|---:|---:|
| 0 | 1 | `F2 = 1` |
| 1 | 2 | `F3 = 2` |
| 2 | 3 | `F4 = 3` |
| 3 | 5 | `F5 = 5` |
| 4 | 8 | `F6 = 8` |
| 5 | 13 | `F7 = 13` |

Từ đó có cận:

\[
S(k)\ge F_{k+2}.
\]

Dãy Fibonacci tăng theo hàm mũ với tỷ lệ vàng `φ=(1+√5)/2`. Nếu heap có `n` node:

\[
n\ge F_{D+2}\approx \frac{\varphi^{D+2}}{\sqrt5}.
\]

Lấy logarithm:

\[
\boxed{D(n)=O(\log_{\varphi} n)=O(\log n).}
\]

Đây là lý do tên Fibonacci heap gắn với dãy Fibonacci: **cận bậc của node** được chứng minh bằng tốc độ tăng của dãy này.

## 19. Bảng độ phức tạp khấu hao

Với Fibonacci heap chuẩn:

| Thao tác | Chi phí khấu hao | Ghi chú |
|---|---:|---|
| `make-heap` | `O(1)` | Tạo heap rỗng |
| `find-min` | `O(1)` | Đọc con trỏ `min` |
| `insert` | `O(1)` | Thêm một root, chưa consolidate |
| `meld` / `union` | `O(1)` | Nối root list tương thích |
| `decrease-key` | `O(1)` | Có thể cut dây chuyền trong thực tế |
| `extract-min` | `O(log n)` | Consolidate và giới hạn degree |
| `delete` | `O(log n)` | Thường giảm khóa xuống cực tiểu rồi extract |
| Search tùy ý | `O(n)` | Heap order không hỗ trợ tìm theo khóa tùy ý nhanh |

Các cận trong bảng là **amortized bounds**, ngoại trừ `find-min` vốn cũng là `O(1)` worst-case. Không được diễn giải `decrease-key O(1)` thành “mọi lần gọi đều chỉ thực hiện một phép gán”.

## 20. Delete một node bất kỳ

Nếu có handle tới node `x`, một cách triển khai delete là:

1. Giảm khóa của `x` xuống nhỏ hơn mọi khóa khác (ví dụ `−∞` trong miền số).
2. Gọi `extract-min`.

```text
DELETE(H, x):
    DECREASE-KEY(H, x, NEGATIVE_INFINITY)
    EXTRACT-MIN(H)
```

Chi phí khấu hao:

\[
O(1)+O(\log n)=O(\log n).
\]

Với comparator tổng quát không có giá trị `−∞`, cần dùng một sentinel được định nghĩa là nhỏ hơn mọi khóa hoặc triển khai thao tác delete trực tiếp có handle. Không nên giả định mọi kiểu dữ liệu đều có một số âm vô cực.

Nếu không có handle và chỉ biết payload, tìm node có thể tốn `O(n)`; cận `O(log n)` cho delete không bao gồm bước tìm kiếm tùy ý đó.

## 21. Lazy consolidation và lazy invalidation không phải một

Hai kỹ thuật đều trì hoãn công việc nhưng trì hoãn **hai loại việc khác nhau**:

| Kỹ thuật | Trì hoãn điều gì? | Khi nào xử lý? | Chi phí/rủi ro |
|---|---|---|---|
| Lazy consolidation trong Fibonacci heap | Hợp nhất các root cùng degree | Khi `extract-min` | Root list có thể lớn; extract-min phải gom cây |
| Lazy invalidation trong priority queue dùng heap thông thường | Xóa/cập nhật entry cũ | Khi entry cũ được pop | Heap có thể chứa nhiều entry stale và dùng thêm bộ nhớ |

### Lazy invalidation với binary heap

Một cách triển khai Dijkstra bằng `heapq` có thể không giảm khóa tại chỗ:

1. Khi khoảng cách của đỉnh tốt hơn, push một entry mới.
2. Giữ khoảng cách tốt nhất trong một bảng `dist`.
3. Đánh dấu entry cũ là stale hoặc đã bị hủy.
4. Khi pop, nếu giá trị lấy ra khác `dist[v]`, bỏ qua vì entry đã cũ.

```python
import heapq


def dijkstra_lazy(graph, source):
    dist = {v: float("inf") for v in graph}
    dist[source] = 0
    heap = [(0, source)]

    while heap:
        popped_distance, u = heapq.heappop(heap)

        # Bỏ entry cũ nếu dist[u] đã được cải thiện.
        if popped_distance != dist[u]:
            continue

        for v, weight in graph[u]:
            candidate = popped_distance + weight
            if candidate < dist[v]:
                dist[v] = candidate
                heapq.heappush(heap, (candidate, v))

    return dist
```

Đây là **lazy duplicate/stale-entry strategy**, không phải Fibonacci heap. Nó đơn giản và thường hiệu quả trong thực tế, nhưng số entry trong heap có thể lên tới `O(E)` theo số lần relax; chi phí heap dựa trên kích thước heap thực tế, không chỉ số đỉnh `V`.

## 22. Fibonacci heap trong Dijkstra và Prim

### Dijkstra

Với đồ thị có trọng số cạnh không âm, Dijkstra cần:

- `extract-min` để chọn đỉnh chưa chốt có khoảng cách nhỏ nhất.
- `decrease-key` khi tìm được đường ngắn hơn tới một đỉnh.

Dùng Fibonacci heap:

- Có tối đa `V` lần insert.
- Có `V` lần extract-min.
- Có tối đa `O(E)` lần decrease-key thành công.

Tổng thời gian:

\[
O(V)+O(V\log V)+O(E)=
\boxed{O(E+V\log V)}.
\]

Với binary heap, một cách triển khai decrease-key có handle thường cho cận `O((V+E)\log V)`; lazy duplicate implementation có thể phụ thuộc `E` entry trong heap và cho cận thường viết `O((V+E)\log E)`.

### Prim

Prim cũng duy trì khóa của mỗi đỉnh: trọng số cạnh nhỏ nhất nối đỉnh đó vào cây khung hiện tại. Khi tìm thấy cạnh tốt hơn, gọi decrease-key.

Với Fibonacci heap, cận thời gian lý thuyết cho đồ thị liên thông dạng adjacency list là `O(E+V log V)`.

**Cần nhớ:** các cận này giả định thao tác và cấu trúc được triển khai đúng; Dijkstra vẫn yêu cầu trọng số không âm. Fibonacci heap không thay đổi điều kiện đúng đắn của thuật toán đồ thị.

## 23. Fibonacci heap so với binary heap và pairing heap

| Tiêu chí | Binary heap | Fibonacci heap | Pairing heap |
|---|---|---|---|
| Cấu trúc | Mảng complete tree | Danh sách các cây pointer-based | Cây pointer-based |
| `find-min` | `O(1)` | `O(1)` | `O(1)` |
| `insert` | `O(log n)` worst-case | `O(1)` amortized | `O(1)` amortized trong phân tích phổ biến |
| `meld` | Thường không rẻ | `O(1)` amortized | `O(1)` amortized |
| `decrease-key` | `O(log n)` | `O(1)` amortized | Thực tế thường nhanh; cận lý thuyết phụ thuộc biến thể |
| `extract-min` | `O(log n)` | `O(log n)` amortized | Cận amortized phụ thuộc biến thể |
| Bộ nhớ và pointer | Gọn, liên tục | Nhiều pointer/metadata | Pointer-based, ít quy tắc hơn Fibonacci |
| Độ phức tạp cài đặt | Thấp | Cao | Trung bình |

Fibonacci heap nổi bật về cận lý thuyết, nhưng trong nhiều ứng dụng thực tế binary heap hoặc pairing heap có thể nhanh hơn nhờ locality bộ nhớ tốt hơn, ít pointer và code đơn giản hơn.

## 24. Khi nào Fibonacci heap đáng dùng?

Cân nhắc Fibonacci heap khi:

- Workload có rất nhiều `decrease-key` so với `extract-min`.
- Cần meld hai heap thường xuyên.
- Bài toán cần cận lý thuyết tốt, chẳng hạn phân tích Dijkstra/Prim.
- Có thể quản lý handle và vòng đời node rõ ràng.
- Chi phí pointer và độ phức tạp triển khai chấp nhận được.

Ưu tiên binary heap hoặc một implementation đơn giản hơn khi:

- `decrease-key` hiếm hoặc có thể dùng lazy duplicate.
- Không cần meld.
- Muốn dữ liệu lưu liên tục trong mảng để tận dụng cache.
- Đội ngũ cần code dễ kiểm thử và bảo trì.
- Benchmark cho thấy cấu trúc đơn giản nhanh hơn trên workload thực.

Không nên chọn chỉ dựa vào một dòng `O(1)` hay `O(log n)`. Hãy tính **tỷ lệ thao tác**, kích thước dữ liệu, bộ nhớ, hằng số thực thi và chi phí vận hành.

## 25. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Consolidate sau mọi insert | Mất lợi thế insert `O(1)` khấu hao | Trì hoãn consolidate tới extract-min |
| Quên cập nhật `min` khi insert/decrease-key | `find-min` trả sai root | So sánh và cập nhật min ở mọi thao tác có thể tạo min mới |
| Đưa con của min lên root nhưng giữ parent cũ | Quan hệ cha–con sai | Đặt `parent=None`, `mark=false` |
| Link hai root khác degree | Consolidation không theo invariant | Chỉ link khi degree bằng nhau |
| Giữ node có key lớn làm cha | Vi phạm heap order | Root có key nhỏ hơn phải làm cha |
| Quên cập nhật degree khi cut/link | Bảng consolidate dùng bậc sai | Cập nhật degree đúng số con trực tiếp |
| Không xóa mark khi cut node | Thế năng và cascading cut sai | Node được đưa lên root phải `mark=false` |
| Cắt node ở lần mất con đầu tiên | Mất lợi thế khấu hao của mark | Đánh dấu lần đầu, cắt từ lần mất con tiếp theo |
| Không cascading cut khi node đã mark mất con | Node có thể mất quá nhiều con, phá degree bound | Gọi cascading cut lên parent |
| Nghĩ decrease-key luôn chạy O(1) worst-case | Bỏ qua chuỗi cut dài | Phân biệt worst-case và amortized |
| Quên handle | Không xác định được node để decrease-key | Lưu handle tới node hoặc chấp nhận tìm `O(n)` |
| Dùng comparator không nhất quán | Heap order không xác định | Comparator phải tạo thứ tự hợp lệ |
| Nhầm lazy consolidation với lazy invalidation | Phân tích sai bộ nhớ và chi phí | Xác định công việc nào đang bị trì hoãn |
| Chỉ nhìn cận khấu hao để chọn cấu trúc | Có thể bỏ qua hằng số và locality | Benchmark trên workload thực tế |

## 26. Bài tập vận dụng

**Bài 1 — Cấu trúc.** Fibonacci heap có bắt buộc chỉ chứa một cây không?

**Gợi ý:** Không. Nó là một tập các cây có thứ tự heap, nối bằng root list.

**Bài 2 — Insert.** Vì sao insert không cần consolidation ngay?

**Gợi ý:** Node mới có thể trở thành một root đơn; heap order vẫn đúng và `min` có thể cập nhật trong `O(1)`.

**Bài 3 — Extract-min.** Vì sao thao tác này phải gom các root cùng degree?

**Gợi ý:** Link các root cùng bậc để giới hạn số root và chuẩn bị cho cận logarithmic của degree.

**Bài 4 — Mark.** Một node không phải root mất con đầu tiên thì điều gì xảy ra?

**Gợi ý:** Đặt `mark=true`; chưa cắt node khỏi parent.

**Bài 5 — Cascading cut.** Một node đã marked lại mất thêm một con. Thuật toán làm gì?

**Gợi ý:** Cắt node khỏi cha, đưa lên root list, bỏ mark và tiếp tục xét cha của nó.

**Bài 6 — Potential.** Với heap có 5 root và 3 marked non-root node, thế năng là bao nhiêu?

**Gợi ý:** `Φ=5+2·3=11`.

**Bài 7 — Insert khấu hao.** Một insert tạo thêm một root và không thay đổi mark. ΔΦ bằng bao nhiêu?

**Gợi ý:** `+1`; chi phí thực tế hằng số nên chi phí khấu hao `O(1)`.

**Bài 8 — Decrease-key.** Vì sao nhiều cut vẫn có thể cho chi phí khấu hao `O(1)`?

**Gợi ý:** Mỗi cut tăng root count nhưng cũng gỡ mark ở các node cascade; phần giảm thế năng bù chi phí thực tế tỷ lệ với số cut.

**Bài 9 — Degree bound.** Vai trò của quy tắc “node chỉ mất tối đa một con trước khi bị cắt” là gì?

**Gợi ý:** Nó đặt cận dưới cho degree của các con theo thứ tự được link, từ đó subtree size tăng ít nhất theo Fibonacci.

**Bài 10 — Delete.** Vì sao delete bằng decrease-key rồi extract-min có chi phí khấu hao `O(log n)`?

**Gợi ý:** `decrease-key O(1)` amortized cộng `extract-min O(log n)` amortized.

**Bài 11 — Lazy invalidation.** Dijkstra dùng `heapq` push nhiều entry cho cùng đỉnh và bỏ qua entry cũ khi pop. Đây có phải Fibonacci heap không?

**Gợi ý:** Không. Đó là lazy duplicate/stale-entry strategy trên binary heap.

**Bài 12 — Chọn cấu trúc.** Một ứng dụng có rất nhiều decrease-key và meld, cần phân tích worst sequence tốt. Vì sao Fibonacci heap đáng cân nhắc? Khi nào binary heap vẫn hợp hơn?

**Gợi ý:** Fibonacci heap có decrease-key và meld `O(1)` amortized; binary heap đơn giản, gọn và có locality tốt nếu các thao tác này không chiếm ưu thế.

## 27. Checklist khi phân tích hoặc chọn Fibonacci heap

Trước khi triển khai hoặc sử dụng, hãy kiểm tra:

1. **Comparator:** min-heap hay max-heap, thứ tự có nhất quán?
2. **Root list:** mọi root đều nằm trong danh sách vòng liên kết đôi?
3. **Minimum pointer:** `min` luôn trỏ tới root nhỏ nhất?
4. **Heap order:** parent không lớn hơn child?
5. **Degree:** số con trực tiếp khớp trường `degree`?
6. **Mark:** lần mất con đầu tiên đánh dấu, lần mất tiếp theo kích hoạt cascading cut?
7. **Cut:** node bị cắt được tháo khỏi child list, cập nhật degree và thành root?
8. **Extract-min:** các con được đưa lên root list và bỏ mark?
9. **Consolidation:** chỉ link các root cùng degree, root nhỏ hơn làm cha?
10. **Meld:** hai heap có comparator tương thích và ownership node không bị chia sẻ?
11. **Handle:** decrease-key/delete xác định đúng node?
12. **Potential:** đang dùng `Φ=t+2m` và phân biệt chi phí thực tế/khấu hao?
13. **Degree bound:** dùng tính chất Fibonacci để chứng minh `D(n)=O(log n)`?
14. **Workload:** có đủ nhiều decrease-key/meld để lợi ích lý thuyết đáng giá?
15. **Lazy strategy:** đang trì hoãn consolidation hay đang giữ entry stale?

## 28. Tổng kết

**Fibonacci heap là một tập các cây có thứ tự heap, dùng root list, con trỏ minimum, degree và mark để trì hoãn việc tái cấu trúc.** Insert và meld chỉ cần nối danh sách root; extract-min mới thực hiện consolidation. Khi decrease-key phá heap order, node được cut; nếu cha đã mark, cascading cut tiếp tục đưa các node lên root list.

Bảo đảm khấu hao được giải thích bằng thế năng:

\[
\Phi(H)=t(H)+2m(H),
\]

với `t` là số root và `m` là số node marked không phải root. Insert, meld và decrease-key có chi phí `O(1)` khấu hao; extract-min và delete có chi phí `O(log n)` khấu hao. Bậc tối đa là `O(log n)` vì cây con của node degree `k` có ít nhất cỡ số Fibonacci `F(k+2)` node.

**Khấu hao là bảo đảm cho tổng chi phí của chuỗi thao tác, không phải lời hứa mọi lần gọi đều có worst-case nhỏ.** Fibonacci heap có lợi thế khi decrease-key và meld xuất hiện thường xuyên, nhưng pointer overhead và độ phức tạp triển khai khiến binary heap hoặc lazy invalidation vẫn là lựa chọn thực tế tốt trong nhiều ứng dụng. Hãy chọn theo workload, hợp đồng và chi phí đo được.
