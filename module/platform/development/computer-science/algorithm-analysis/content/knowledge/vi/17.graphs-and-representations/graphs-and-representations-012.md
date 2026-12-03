# Prim và ảnh hưởng của biểu diễn cùng hàng đợi ưu tiên

Prim tìm cây khung nhỏ nhất của một đồ thị vô hướng có trọng số bằng cách mở rộng dần một tập đỉnh đã nối với nhau. Ở mỗi bước, thuật toán chọn cạnh nhẹ nhất nối tập đỉnh hiện tại với một đỉnh chưa được đưa vào cây. Cạnh đó được thêm vào cây, rồi các lựa chọn kết nối mới được cập nhật.

Ý tưởng tham lam của Prim không thay đổi theo cách lưu đồ thị, nhưng thời gian chạy có thể thay đổi đáng kể. Với ma trận kề và mảng tìm giá trị nhỏ nhất, thuật toán chạy \(O(V^2)\). Với danh sách kề và hàng đợi ưu tiên dạng heap, thời gian thường là \(O((V+E)\log V)\). Với đồ thị dày, cách \(O(V^2)\) có thể nhanh hơn; với đồ thị thưa, danh sách kề kết hợp heap thường có lợi.

Bài học này giải thích bất biến của Prim, cách biểu diễn trạng thái kết nối, chi phí của ma trận kề và danh sách kề, ảnh hưởng của các loại hàng đợi ưu tiên, và cách chọn phương án theo mật độ đồ thị.

## 1. Bài toán cây khung nhỏ nhất

Cho đồ thị vô hướng có trọng số \(G=(V,E)\). Mỗi cạnh \(\{u,v\}\) có trọng số \(w(u,v)\). Một cây khung là tập cạnh nối tất cả đỉnh, không chứa chu trình và có đúng \(V-1\) cạnh nếu đồ thị liên thông.

Cây khung nhỏ nhất (Minimum Spanning Tree, MST) là cây khung có tổng trọng số nhỏ nhất:

\[
w(T)=\sum_{\{u,v\}\in T}w(u,v)
\]

Prim xây dựng một MST bằng cách bắt đầu từ một đỉnh gốc rồi thêm từng đỉnh mới qua cạnh nhẹ nhất đang nối cây hiện tại với phần còn lại của đồ thị.

Các giả định cần làm rõ:

- Đồ thị là vô hướng. Prim không áp dụng trực tiếp để tìm cây khung nhỏ nhất có hướng.
- Đồ thị liên thông nếu yêu cầu một cây khung duy nhất.
- Trọng số có thể âm, bằng 0 hoặc dương. Tính đúng đắn của Prim không đòi hỏi trọng số không âm.
- Nếu có nhiều cạnh cùng trọng số, thuật toán có thể tạo ra nhiều MST khác nhau nhưng tổng trọng số vẫn tối ưu.

Nếu đồ thị không liên thông, không tồn tại cây khung nối tất cả đỉnh. Có thể chạy Prim riêng trên từng thành phần để tạo **rừng khung nhỏ nhất** (minimum spanning forest).

## 2. Ý tưởng tham lam và bất biến

Gọi \(S\) là tập đỉnh đã được đưa vào cây hiện tại. Ban đầu, \(S\) chỉ chứa đỉnh gốc \(r\). Mỗi bước chọn cạnh nhẹ nhất có một đầu thuộc \(S\) và đầu còn lại nằm ngoài \(S\).

Các cạnh như vậy đi qua lát cắt \((S,V\setminus S)\). Theo tính chất lát cắt của MST, một cạnh nhẹ nhất băng qua lát cắt là cạnh an toàn: có thể đưa cạnh đó vào một MST mà không làm tăng tổng trọng số.

Vì vậy, sau mỗi bước, tập cạnh đã chọn vẫn là một phần của ít nhất một MST. Khi tất cả đỉnh đã được đưa vào \(S\), ta có \(V-1\) cạnh và thu được một MST.

### 2.1. Mảng key và parent

Prim thường duy trì hai mảng:

- \(key[v]\): trọng số nhỏ nhất của một cạnh hiện biết nối \(v\) với một đỉnh đã thuộc \(S\).
- \(parent[v]\): đỉnh trong cây hiện tại tạo ra cạnh có trọng số \(key[v]\).

Nếu chưa có cạnh nào nối \(v\) với \(S\), đặt \(key[v]=+\infty\). Đỉnh gốc có \(key[r]=0\) để được chọn đầu tiên.

Khi thêm một đỉnh \(u\) vào \(S\), duyệt các cạnh \(\{u,v\}\). Với mỗi đỉnh \(v\) chưa được chọn, nếu:

\[
w(u,v)<key[v]
\]

thì cập nhật:

\[
key[v]\gets w(u,v),\qquad parent[v]\gets u
\]

Lưu ý \(key[v]\) là chi phí cạnh rẻ nhất nối \(v\) với cây hiện tại, không phải tổng trọng số đường đi từ gốc đến \(v\). Đây là điểm khác biệt quan trọng giữa Prim và Dijkstra.

## 3. Pseudocode tổng quát với hàng đợi ưu tiên

Một cách cài đặt dùng hàng đợi ưu tiên min-heap có hỗ trợ giảm khóa (decrease-key):

    function prim(G, root):
        for each vertex v:
            key[v] = INF
            parent[v] = NONE
            inTree[v] = false

        key[root] = 0
        Q = minPriorityQueue()
        Q.insert(root, 0)

        while Q is not empty:
            u = Q.extractMin()

            if inTree[u]:
                continue

            inTree[u] = true

            for each edge (u, v, weight) in G.adj[u]:
                if not inTree[v] and weight < key[v]:
                    key[v] = weight
                    parent[v] = u

                    if v is in Q:
                        Q.decreaseKey(v, key[v])
                    else:
                        Q.insert(v, key[v])

        return parent

Trong một hàng đợi ưu tiên có chỉ mục, mỗi đỉnh chưa được chọn có tối đa một mục trong heap. Khi tìm thấy cạnh kết nối rẻ hơn, thuật toán cập nhật khóa của mục đó.

Nếu đồ thị liên thông, mọi đỉnh sẽ được lấy ra khỏi hàng đợi với khóa hữu hạn. Nếu hàng đợi rỗng nhưng vẫn còn đỉnh chưa được chọn, đồ thị không liên thông; thuật toán đã hoàn tất thành phần chứa gốc.

### 3.1. Biến thể dùng bản ghi trùng (lazy heap)

Một số thư viện heap không cung cấp thao tác decrease-key. Có thể chèn một bản ghi mới mỗi khi tìm thấy khóa tốt hơn:

    if weight < key[v]:
        key[v] = weight
        parent[v] = u
        Q.push((key[v], v))

Khi lấy một bản ghi \((k,v)\), bỏ qua nó nếu \(v\) đã ở trong cây hoặc \(k\ne key[v]\). Các bản ghi cũ trở thành bản ghi lỗi thời.

Cách này đơn giản và thường hiệu quả trong thực tế, nhưng heap có thể chứa nhiều bản ghi cho cùng một đỉnh. Vì thế cần tính bộ nhớ và số thao tác theo số lần cập nhật, không giả định heap chỉ có \(V\) phần tử.

## 4. Prim với ma trận kề và mảng tìm min

Ma trận kề lưu trọng số cạnh trong \(A[u][v]\). Nếu không có cạnh, ô chứa một giá trị đánh dấu riêng hoặc một cờ tồn tại cạnh.

Có thể cài Prim mà không cần heap:

1. Duy trì key[v], parent[v] và inTree[v].
2. Mỗi bước quét toàn bộ đỉnh chưa chọn để tìm đỉnh có key nhỏ nhất.
3. Thêm đỉnh đó vào cây.
4. Quét toàn bộ hàng ma trận của đỉnh vừa chọn để cập nhật key của các đỉnh chưa chọn.

Pseudocode:

    for each vertex v:
        key[v] = INF
        parent[v] = NONE
        inTree[v] = false

    key[root] = 0

    repeat up to V times:
        u = unselected vertex with minimum key[u]

        if key[u] == INF:
            stop

        inTree[u] = true

        for v = 0 to V - 1:
            if A[u][v] exists and not inTree[v]:
                if A[u][v] < key[v]:
                    key[v] = A[u][v]
                    parent[v] = u

Ở mỗi vòng ngoài, tìm đỉnh có khóa nhỏ nhất cần quét \(V\) giá trị. Lặp tối đa \(V\) lần nên phần tìm min tốn \(O(V^2)\). Mỗi lần thêm một đỉnh, quét một hàng ma trận cũng tốn \(O(V)\), tổng thêm \(O(V^2)\).

Do đó:

\[
T(V)=O(V^2)
\]

Ma trận kề chiếm \(O(V^2)\) bộ nhớ; các mảng key, parent, inTree chiếm thêm \(O(V)\).

Cách này đặc biệt phù hợp với đồ thị dày, khi số cạnh \(E\) đã có bậc \(\Theta(V^2)\). Nó cũng tránh chi phí quản lý heap.

## 5. Prim với danh sách kề và tìm min tuyến tính

Danh sách kề lưu các cạnh đi ra từ mỗi đỉnh. Khi một đỉnh \(u\) được chọn, thuật toán chỉ cần duyệt các cạnh thực sự tồn tại trong adj[u].

Nếu vẫn tìm đỉnh có key nhỏ nhất bằng cách quét mảng, chi phí gồm:

- \(V\) lần tìm min, mỗi lần \(O(V)\): tổng \(O(V^2)\).
- Duyệt danh sách kề của mọi đỉnh: tổng \(O(V+E)\) với cách lưu chuẩn.

Vì vậy:

\[
T(V,E)=O(V^2+E)
\]

Với đồ thị đơn, \(E=O(V^2)\), nên cận rút gọn vẫn là \(O(V^2)\). Bộ nhớ của danh sách kề là \(O(V+E)\), tiết kiệm hơn ma trận khi đồ thị thưa.

Cách này có thể phù hợp khi cần tiết kiệm bộ nhớ nhưng số đỉnh chưa quá lớn. Tuy nhiên, trên đồ thị thưa rất lớn, việc quét toàn bộ mảng để tìm min ở mỗi bước có thể là nút thắt.

## 6. Prim với danh sách kề và binary heap

Dùng danh sách kề để duyệt cạnh và min-heap để chọn đỉnh có khóa nhỏ nhất.

Với **indexed binary heap**, mỗi đỉnh có tối đa một mục trong heap và có bảng ánh xạ từ đỉnh sang vị trí heap để hỗ trợ decrease-key.

Các chi phí:

- Khởi tạo mảng và heap: \(O(V)\).
- Thực hiện extract-min tối đa \(V\) lần, mỗi lần \(O(\log V)\): \(O(V\log V)\).
- Duyệt danh sách kề: tổng \(O(V+E)\).
- Mỗi lần cập nhật khóa có thể gọi decrease-key, chi phí \(O(\log V)\); có tối đa \(O(E)\) lần kiểm tra cạnh và cập nhật thành công không vượt quá số cạnh được xét.

Tổng thời gian:

\[
T(V,E)=O((V+E)\log V)
\]

Với đồ thị liên thông, \(E\geq V-1\), nên thường viết:

\[
T(V,E)=O(E\log V)
\]

Bộ nhớ ngoài đồ thị là \(O(V)\) cho heap và các mảng. Cộng với danh sách kề, tổng bộ nhớ là \(O(V+E)\).

Đây là lựa chọn phổ biến cho đồ thị thưa, vì thuật toán chỉ duyệt cạnh tồn tại và không phải quét mọi cặp đỉnh.

## 7. Lazy binary heap và chi phí bản ghi lỗi thời

Nếu heap không có decrease-key, mỗi lần giảm khóa sẽ chèn một bản ghi mới. Một đỉnh có thể xuất hiện nhiều lần trong heap, nhưng chỉ bản ghi khớp với key[v] hiện tại mới có giá trị.

Pseudocode phần xử lý:

    while Q is not empty:
        (k, u) = Q.popMin()

        if inTree[u] or k != key[u]:
            continue

        inTree[u] = true

        for each edge (u, v, weight) in adj[u]:
            if not inTree[v] and weight < key[v]:
                key[v] = weight
                parent[v] = u
                Q.push((key[v], v))

Mỗi cạnh được xét một số lần hằng số trong biểu diễn danh sách kề. Mỗi lần cải thiện khóa có thể tạo thêm một bản ghi, nên tổng số bản ghi được đẩy vào heap trong một lần chạy là \(O(V+E)\), tính cả các bản ghi gốc. Heap có thể có kích thước \(O(E+1)\); mỗi thao tác push/pop tốn \(O(\log(V+E+1))\).

Một cận an toàn là:

\[
T(V,E)=O((V+E)\log(V+E+1))
\]

và bộ nhớ phụ của heap trong trường hợp xấu nhất có thể là \(O(E+1)\).

Với đồ thị đơn liên thông, \(V-1\leq E=O(V^2)\), nên \(\log(V+E+1)=O(\log V)\). Khi đó cận thời gian có thể viết \(O(E\log V)\). Với đa đồ thị có nhiều cạnh song song, giữ \(\log(V+E+1)\) làm tham số tường minh sẽ chính xác hơn.

Lazy heap thường dễ cài đặt hơn indexed heap. Đổi lại, nó có thể dùng nhiều bộ nhớ và thực hiện thêm các lần pop cho bản ghi lỗi thời.

## 8. Các loại hàng đợi ưu tiên và độ phức tạp

Prim cần liên tục lấy đỉnh có khóa nhỏ nhất và cập nhật khóa của các đỉnh chưa thuộc cây. Loại hàng đợi ưu tiên quyết định chi phí của hai thao tác này.

| Cấu trúc chọn min | Insert | Decrease-key | Extract-min | Ghi chú |
|---|---:|---:|---:|---|
| Mảng chưa sắp xếp | \(O(1)\) | \(O(1)\) | \(O(V)\) | Tổng Prim thường \(O(V^2+E)\) |
| Binary heap có chỉ mục | \(O(\log V)\) | \(O(\log V)\) | \(O(\log V)\) | Thời gian \(O((V+E)\log V)\) |
| Binary heap lazy | \(O(\log(E+1))\) | Chèn bản ghi mới \(O(\log(E+1))\) | \(O(\log(E+1))\) | Bỏ qua bản ghi lỗi thời |
| Cây tìm kiếm cân bằng | \(O(\log V)\) | \(O(\log V)\) | \(O(\log V)\) | Cần xử lý cập nhật khóa |
| Fibonacci heap | \(O(1)\) khấu hao | \(O(1)\) khấu hao | \(O(\log V)\) khấu hao | Cận lý thuyết tốt, cấu trúc phức tạp |

Với Fibonacci heap, có \(O(V)\) lần extract-min và \(O(E)\) lần decrease-key. Tổng thời gian khấu hao là:

\[
T(V,E)=O(E+V\log V)
\]

Cận này có lợi về lý thuyết khi đồ thị rất thưa và số cạnh lớn so với số đỉnh. Trong thực tế, binary heap thường có hằng số nhỏ, dễ cài đặt và tận dụng bộ nhớ tốt hơn. Cấu trúc có cận tiệm cận tốt hơn không tự động chạy nhanh hơn trên mọi dữ liệu.

## 9. Vì sao ma trận kề kết hợp heap không tự động nhanh hơn?

Có thể dùng ma trận kề cùng một heap để lấy đỉnh có key nhỏ nhất. Tuy nhiên, sau khi chọn đỉnh \(u\), nếu muốn tìm mọi láng giềng, thuật toán vẫn phải quét cả hàng \(A[u][0\ldots V-1]\).

Quét một hàng tốn \(O(V)\), lặp \(V\) lần tốn \(O(V^2)\). Heap chỉ làm phần chọn min nhanh hơn, từ \(O(V)\) xuống \(O(\log V)\) mỗi lần, tổng phần chọn min còn \(O(V\log V)\).

Tổng vẫn là:

\[
O(V^2+V\log V)=O(V^2)
\]

Do đó, khi dùng ma trận kề, mảng tìm min đơn giản thường đã đủ tốt. Muốn tận dụng heap để giảm công việc theo số cạnh, cần một biểu diễn như danh sách kề để chỉ duyệt các cạnh tồn tại.

## 10. Ví dụ chạy Prim và cập nhật hàng đợi

Xét đồ thị vô hướng có các cạnh:

| Cạnh | Trọng số |
|---|---:|
| A–B | 4 |
| A–C | 2 |
| B–C | 1 |
| B–D | 5 |
| C–D | 8 |
| C–E | 10 |
| D–E | 2 |

Bắt đầu từ A. Các khóa ban đầu là \(key[A]=0\), còn lại là vô cực.

| Bước | Đỉnh được chọn | Cập nhật khóa | Các khóa hữu hạn sau bước |
|---:|---|---|---|
| 1 | A | B = 4, C = 2 | C:2, B:4 |
| 2 | C | B = 1, D = 8, E = 10 | B:1, D:8, E:10 |
| 3 | B | D = 5 | D:5, E:10 |
| 4 | D | E = 2 | E:2 |
| 5 | E | Không còn cập nhật | Hoàn tất |

Các cạnh được chọn theo parent là:

- A–C, trọng số 2.
- C–B, trọng số 1.
- B–D, trọng số 5.
- D–E, trọng số 2.

Tổng trọng số cây:

\[
2+1+5+2=10
\]

Mỗi lần một đỉnh được đưa vào cây, chỉ những cạnh kề với nó mới có thể cải thiện khóa của các đỉnh ngoài cây. Hàng đợi ưu tiên luôn chọn khóa nhỏ nhất trong các kết nối hiện biết.

## 11. Đồ thị dày và đồ thị thưa

Với đồ thị đơn vô hướng, số cạnh tối đa là:

\[
E\leq\frac{V(V-1)}2=O(V^2)
\]

- **Đồ thị thưa:** \(E\) nhỏ hơn nhiều so với \(V^2\), thường gần \(O(V)\). Danh sách kề kết hợp binary heap có thời gian \(O((V+E)\log V)\), thường gần \(O(V\log V)\).
- **Đồ thị dày:** \(E=\Theta(V^2)\). Prim với ma trận kề và mảng tìm min chạy \(O(V^2)\), thường tốt hơn \(O(E\log V)=O(V^2\log V)\).

| Đặc điểm | Ma trận kề + mảng min | Danh sách kề + binary heap |
|---|---|---|
| Thời gian | \(O(V^2)\) | \(O((V+E)\log V)\) |
| Bộ nhớ đồ thị | \(O(V^2)\) | \(O(V+E)\) |
| Đồ thị thưa | Lãng phí bộ nhớ và quét nhiều ô | Thường phù hợp |
| Đồ thị dày | Thường cạnh tranh hoặc tốt hơn về thời gian | Heap có thêm chi phí quản lý |
| Triển khai | Đơn giản | Phức tạp hơn, nhất là decrease-key |

Không có một ngưỡng cố định áp dụng cho mọi máy và mọi dữ liệu. Hệ số hằng số, kiểu trọng số, bố trí bộ nhớ, cách cấp phát và cài đặt heap đều ảnh hưởng hiệu năng thực tế.

## 12. Đồ thị không liên thông và rừng khung nhỏ nhất

Nếu chỉ chạy Prim từ một gốc, thuật toán chỉ bao phủ thành phần liên thông chứa gốc. Khi hàng đợi hết phần tử, các đỉnh ở thành phần khác vẫn chưa được chọn.

Để tạo rừng khung nhỏ nhất, duyệt qua mọi đỉnh. Mỗi khi gặp một đỉnh chưa thuộc cây nào, khởi tạo nó làm gốc mới với khóa 0 và chạy tiếp Prim cho thành phần đó.

Pseudocode ý tưởng:

    for each vertex r:
        if not inTree[r]:
            key[r] = 0
            runPrimFrom(r)

Mỗi thành phần có \(V_i\) đỉnh sẽ tạo \(V_i-1\) cạnh. Nếu đồ thị có \(c\) thành phần liên thông, rừng có:

\[
V-c
\]

cạnh. Tổng chi phí khi dùng danh sách kề và binary heap vẫn được chặn bởi \(O((V+E)\log V)\); với ma trận kề và tìm min tuyến tính là \(O(V^2)\).

## 13. Những chi tiết ảnh hưởng đến tính đúng đắn và chi phí

**Bỏ qua đỉnh đã thuộc cây.** Khi duyệt cạnh từ \(u\), không được cập nhật khóa của \(v\) nếu \(v\) đã được chọn. Nếu không, có thể tạo cạnh quay về cây và làm sai cấu trúc.

**Phân biệt cạnh không tồn tại với trọng số 0.** Đồ thị có thể có cạnh trọng số 0 hoặc âm. Ma trận cần cờ tồn tại cạnh hoặc sentinel không xung đột với miền trọng số.

**Xử lý trọng số bằng nhau.** Nếu hai cạnh có cùng trọng số, có thể chọn một trong hai. Kết quả MST có thể khác về tập cạnh nhưng vẫn có tổng trọng số tối thiểu.

**Dùng đúng comparator của heap.** Heap phải ưu tiên khóa nhỏ nhất. Nếu lưu cặp (key, vertex), cần quy định cách phá hòa để kết quả có tính xác định khi cần.

**Bản ghi lỗi thời trong lazy heap.** Luôn kiểm tra khóa lấy ra có còn bằng key[v] hiện tại và đỉnh đã được chọn hay chưa.

**Cập nhật hai chiều của cạnh vô hướng.** Với danh sách kề hoặc ma trận, dữ liệu phải phản ánh cùng một cạnh ở cả hai đầu mút. Nếu cập nhật thiếu một phía, thuật toán có thể bỏ qua cạnh.

**Không giả định trọng số không âm.** Prim vẫn đúng với trọng số âm vì lựa chọn dựa trên cạnh nhẹ nhất qua lát cắt, không dựa trên khoảng cách tích lũy từ gốc.

## 14. Quy trình chọn biểu diễn và hàng đợi

Khi triển khai Prim, có thể đi theo trình tự:

1. **Xác định yêu cầu.** Cần một MST cho đồ thị liên thông hay một rừng khung cho đồ thị bất kỳ.
2. **Đánh giá mật độ.** Ước lượng \(V\), \(E\) và tỷ lệ \(E/V^2\).
3. **Chọn biểu diễn.** Ma trận kề cho đồ thị dày và truy cập cạnh trực tiếp; danh sách kề cho đồ thị thưa và duyệt láng giềng.
4. **Chọn cách lấy min.** Mảng chưa sắp xếp cho cận \(O(V^2)\); heap cho việc lấy min nhanh khi cần.
5. **Quyết định cách cập nhật khóa.** Dùng indexed heap nếu cần decrease-key trực tiếp; dùng lazy heap nếu ưu tiên đơn giản và chấp nhận bản ghi trùng.
6. **Xác định loại cận.** Ghi rõ worst-case, expected hay amortized, nhất là với bảng băm hoặc Fibonacci heap.
7. **Tính bộ nhớ.** Bao gồm biểu diễn đồ thị, mảng khóa, parent, cờ đã chọn và các mục heap.
8. **Xử lý trường hợp biên.** Đỉnh cô lập, đồ thị không liên thông, cạnh trùng, trọng số âm, trọng số bằng nhau và cạnh trọng số 0.
9. **Đối chiếu kết quả.** MST phải có \(V-1\) cạnh nếu đồ thị liên thông; tổng trọng số phải tương ứng với các cạnh parent được chọn.

## 15. Bài tập tự luyện

1. Vì sao Prim chỉ cần lưu cạnh rẻ nhất nối mỗi đỉnh ngoài cây với tập đỉnh trong cây, thay vì lưu toàn bộ đường đi từ gốc?
2. Với ma trận kề, hãy chỉ ra hai phần công việc đều có thể tốn \(O(V^2)\).
3. Với danh sách kề và mảng tìm min, vì sao thời gian là \(O(V^2+E)\)?
4. Một indexed binary heap có \(V\) đỉnh. Hãy tính tổng chi phí của \(V\) lần extract-min và tối đa \(E\) lần decrease-key.
5. Vì sao lazy heap có thể chứa nhiều bản ghi cho cùng một đỉnh? Cần điều kiện nào để bỏ qua bản ghi lỗi thời?
6. Khi nào Prim với ma trận kề và mảng tìm min có thể tốt hơn danh sách kề với binary heap?
7. Vì sao dùng ma trận kề cùng heap vẫn có thể giữ thời gian \(O(V^2)\)?
8. Prim có còn đúng khi một số cạnh có trọng số âm không? Giải thích bằng tính chất lát cắt.
9. Nếu đồ thị không liên thông, thuật toán bắt đầu từ một gốc trả về kết quả gì? Cần sửa thế nào để tạo rừng khung nhỏ nhất?
10. So sánh cận thời gian và bộ nhớ của binary heap có decrease-key với lazy binary heap.

Prim luôn chọn cạnh nhẹ nhất nối cây hiện tại với một đỉnh bên ngoài, nhờ đó duy trì tính an toàn theo tính chất lát cắt. Biểu diễn đồ thị quyết định chi phí duyệt cạnh; hàng đợi ưu tiên quyết định chi phí chọn đỉnh có khóa nhỏ nhất và cập nhật khóa. Ma trận kề cùng mảng tìm min thường phù hợp với đồ thị dày ở \(O(V^2)\), còn danh sách kề cùng binary heap thường phù hợp với đồ thị thưa ở \(O((V+E)\log V)\). Khi đánh giá một cài đặt, cần tính cả bộ nhớ, loại heap, bản ghi lỗi thời và giả định về tính liên thông của đồ thị.
