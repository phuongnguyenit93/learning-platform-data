# Prim và ảnh hưởng của biểu diễn cùng hàng đợi ưu tiên

Prim là thuật toán tham lam tìm **cây khung nhỏ nhất** (minimum spanning tree, MST) của đồ thị vô hướng, liên thông và có trọng số. Ở mỗi bước, thuật toán mở rộng cây hiện tại bằng cạnh nhẹ nhất nối một đỉnh đã nằm trong cây với một đỉnh chưa nằm trong cây. Quy tắc này nghe đơn giản, nhưng chi phí chạy phụ thuộc mạnh vào cách lưu đồ thị và cách lấy đỉnh có khóa nhỏ nhất. Cùng một ý tưởng Prim có thể chạy trong \(O(V^2)\) với ma trận kề, hoặc khoảng \(O((V+E)\log V)\) với danh sách kề và binary heap.

Điểm quan trọng khi phân tích Prim là phải tách ba phần: số lần duyệt cạnh, chi phí cập nhật ứng viên cho mỗi đỉnh, và chi phí lấy ứng viên nhỏ nhất từ hàng đợi ưu tiên. Nếu chỉ nói “Prim dùng hàng đợi ưu tiên nên là \(O(E\log V)\)” mà không nêu cách biểu diễn đồ thị hoặc thao tác decrease-key, ta có thể bỏ sót yếu tố quyết định độ phức tạp và bộ nhớ.

Bài học thuộc chương **Đồ thị và biểu diễn** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, ta dùng Prim để thấy rõ biểu diễn đồ thị và cấu trúc hàng đợi ưu tiên tác động trực tiếp đến thời gian, bộ nhớ và khả năng mở rộng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nêu bài toán cây khung nhỏ nhất và điều kiện áp dụng Prim.
- Giải thích bất biến của cây đang xây dựng và lập luận cạnh an toàn bằng tính chất lát cắt.
- Mô tả vai trò của key, parent và tập đỉnh đã chọn.
- Phân tích Prim với ma trận kề và danh sách kề.
- Giải thích vì sao binary heap, Fibonacci heap và hàng đợi ưu tiên kiểu lazy tạo ra các cận thời gian khác nhau.
- Tính độ phức tạp thời gian và bộ nhớ theo V, E và số thao tác hàng đợi.
- Chọn biến thể Prim phù hợp với đồ thị thưa, đồ thị dày và thư viện hàng đợi ưu tiên đang có.

## 1. Bài toán cây khung nhỏ nhất

Cho đồ thị vô hướng có trọng số:

\[
G=(V,E,w)
\]

Trong đó V là tập đỉnh, E là tập cạnh và \(w(u,v)\) là trọng số của cạnh nối u với v. Một **cây khung** là đồ thị con chứa tất cả đỉnh, liên thông và không có chu trình. Nếu đồ thị có V đỉnh, mọi cây khung đều có đúng \(V-1\) cạnh.

Một cây khung nhỏ nhất là cây khung có tổng trọng số cạnh nhỏ nhất:

\[
MST=\arg\min_{T\text{ là cây khung}}
\sum_{e\in T}w(e)
\]

Prim xây dựng một cây khung nhỏ nhất bằng cách bắt đầu từ một đỉnh bất kỳ rồi thêm dần các đỉnh khác. Thuật toán áp dụng cho đồ thị vô hướng, có trọng số và liên thông nếu cần một cây khung duy nhất.

### Phân biệt MST với đường đi ngắn nhất

MST tối thiểu hóa **tổng trọng số của toàn bộ cây**. Nó không bảo đảm đường đi giữa mọi cặp đỉnh là ngắn nhất trong đồ thị gốc.

Thuật toán đường đi ngắn nhất một nguồn, chẳng hạn Dijkstra, tối thiểu hóa khoảng cách từ một đỉnh nguồn đến từng đỉnh. Dijkstra chọn đỉnh có khoảng cách tạm thời nhỏ nhất và cập nhật khoảng cách đường đi; Prim chọn cạnh nhẹ nhất nối cây hiện tại với một đỉnh bên ngoài. Hai thuật toán có thể dùng hàng đợi ưu tiên và cấu trúc dữ liệu gần giống nhau, nhưng khóa và bất biến của chúng khác nhau.

### Ví dụ trực giác

Giả sử các thành phố là đỉnh, các tuyến đường có chi phí xây dựng là trọng số cạnh. Ta muốn nối tất cả thành phố sao cho tổng chi phí xây dựng nhỏ nhất và không cần đường vòng. Đây là bài toán MST. Prim mở rộng mạng lưới đã xây bằng tuyến đường rẻ nhất dẫn đến một thành phố chưa được nối.

## 2. Ý tưởng tham lam của Prim

Chọn một đỉnh bắt đầu s. Gọi S là tập các đỉnh đã được đưa vào cây hiện tại. Ban đầu:

\[
S=\{s\}
\]

Ở mỗi bước:

1. Xét các cạnh có một đầu thuộc S và đầu kia nằm ngoài S.
2. Chọn cạnh có trọng số nhỏ nhất trong các cạnh đó.
3. Thêm cạnh và đỉnh bên ngoài vào cây.
4. Cập nhật các cạnh có thể nối những đỉnh chưa chọn vào cây.

Khi đồ thị liên thông, sau \(V-1\) lần thêm cạnh, tất cả đỉnh đã được chọn và ta có một cây khung nhỏ nhất.

### Khóa của một đỉnh

Prim thường không lưu trực tiếp mọi cạnh bắc qua lát cắt trong hàng đợi. Thay vào đó, với mỗi đỉnh v chưa chọn, ta lưu:

\[
key[v]=\min_{u\in S,\ (u,v)\in E}w(u,v)
\]

Đây là trọng số nhỏ nhất của một cạnh nối v với cây hiện tại. Nếu chưa có cạnh nào nối v với S, ta đặt key[v] bằng vô cực.

Mảng parent lưu đầu mút trong cây tạo ra khóa tốt nhất:

\[
parent[v]=u
\quad\text{khi cạnh }(u,v)\text{ đạt }key[v]
\]

Khi v được lấy ra khỏi hàng đợi ưu tiên, ta thêm cạnh \((parent[v],v)\) vào MST. Đỉnh gốc s có key bằng 0 và không có parent.

### Bất biến

Trong suốt thuật toán:

- Các đỉnh trong S tạo thành một cây liên thông.
- Với mỗi đỉnh v chưa chọn có thể nối với S, key[v] là trọng số cạnh nhẹ nhất hiện biết nối v với S.
- parent[v] xác định cạnh đạt khóa đó.
- Hàng đợi ưu tiên lưu các đỉnh chưa chọn cùng khóa hiện tại hoặc các bản ghi ứng viên tương ứng.

Việc duy trì đúng bất biến này là cơ sở để chứng minh Prim và phân tích các thao tác cập nhật.

## 3. Vì sao chọn cạnh nhẹ nhất là an toàn?

Lập luận đúng đắn dựa trên **tính chất lát cắt** của cây khung nhỏ nhất.

Một lát cắt chia tập đỉnh thành hai phần A và \(V\setminus A\). Một cạnh bắc qua lát cắt có một đầu ở mỗi phía. Nếu e là cạnh nhẹ nhất bắc qua một lát cắt, thì tồn tại một MST chứa e. Vì vậy e được gọi là cạnh an toàn cho một cây khung nhỏ nhất.

Trong Prim, lát cắt ở mỗi bước là:

\[
(S,\ V\setminus S)
\]

Hàng đợi ưu tiên chọn đỉnh v có key nhỏ nhất trong các đỉnh chưa chọn. Cạnh \((parent[v],v)\) chính là cạnh nhẹ nhất bắc qua lát cắt hiện tại. Theo tính chất lát cắt, thêm cạnh này không làm mất khả năng hoàn thiện thành một MST.

Lặp lại lập luận cho đến khi S chứa mọi đỉnh, ta thu được một cây khung nhỏ nhất.

### Lập luận hoán đổi cho tính chất lát cắt

Giả sử T là một MST chưa chứa cạnh nhẹ nhất e bắc qua lát cắt. Thêm e vào T sẽ tạo đúng một chu trình. Trên chu trình đó phải có một cạnh f khác cũng bắc qua lát cắt, vì chu trình đi từ một phía của lát cắt sang phía kia rồi quay trở lại. Do e là cạnh nhẹ nhất bắc qua lát cắt nên \(w(e)\leq w(f)\).

Xóa f khỏi chu trình sau khi thêm e sẽ thu được một cây khung mới:

- Cây vẫn liên thông vì chu trình cung cấp đường thay thế cho f.
- Cây không còn chu trình vì đã bỏ một cạnh trên chu trình vừa tạo.
- Tổng trọng số không tăng vì \(w(e)\leq w(f)\).

Do T đã là cây khung nhỏ nhất, cây mới cũng là một MST. Cây mới chứa e, chứng minh e là cạnh an toàn. Nếu có nhiều cạnh cùng trọng số nhỏ nhất, phép hoán đổi vẫn đúng với dấu bằng.

### Trường hợp có nhiều cạnh cùng trọng số

Nếu nhiều cạnh cùng đạt trọng số nhỏ nhất, có thể chọn bất kỳ cạnh nào trong số đó mà vẫn giữ tính chất an toàn. Đồ thị có thể có nhiều MST khác nhau với cùng tổng trọng số. Prim vẫn trả về một MST, nhưng không nhất thiết là cùng một cây qua mọi cách phá hòa.

### Trọng số âm và cạnh song song

Prim vẫn đúng khi có cạnh trọng số âm. Chứng minh lát cắt không yêu cầu trọng số không âm; điều kiện quan trọng là chọn cạnh nhẹ nhất bắc qua lát cắt.

Đồ thị có thể có nhiều cạnh song song giữa cùng một cặp đỉnh. Khi cập nhật key[v], thuật toán chỉ cần giữ cạnh có trọng số nhỏ nhất nối v với S. Khuyên (cạnh nối một đỉnh với chính nó) không thể đưa thêm đỉnh mới vào cây và có thể bỏ qua.

## 4. Prim dùng ma trận kề và quét tuyến tính

Ma trận kề lưu trọng số giữa mọi cặp đỉnh. Với V đỉnh, ma trận có \(V\times V\) ô. Nếu không có cạnh giữa u và v, ô tương ứng lưu một giá trị biểu thị không có cạnh.

### Cách thực hiện

Không cần hàng đợi ưu tiên. Ta lưu key, parent và mảng đánh dấu đỉnh đã chọn. Mỗi vòng lặp quét tất cả đỉnh chưa chọn để tìm đỉnh có key nhỏ nhất, sau đó quét hàng tương ứng trong ma trận để cập nhật các đỉnh kề.

~~~text
prim_matrix(W, start):
    for v in vertices:
        key[v] = infinity
        parent[v] = NIL
        used[v] = false

    key[start] = 0

    repeat V times:
        u = unused vertex with minimum key
        if key[u] == infinity:
            break

        used[u] = true

        for v from 0 to V - 1:
            if not used[v] and W[u][v] exists:
                if W[u][v] < key[v]:
                    key[v] = W[u][v]
                    parent[v] = u

    return parent
~~~

### Phân tích thời gian

Mỗi vòng lặp chọn đỉnh có key nhỏ nhất bằng cách quét tối đa V đỉnh, tốn \(O(V)\). Có tối đa V vòng, nên tổng phần chọn đỉnh là \(O(V^2)\).

Sau khi chọn u, thuật toán quét toàn bộ hàng u của ma trận để kiểm tra và cập nhật tối đa V đỉnh, cũng tốn \(O(V)\) mỗi vòng. Qua V vòng là \(O(V^2)\).

Vì vậy:

\[
T_{\mathrm{matrix}}(V)=O(V^2)
\]

Khởi tạo ma trận kề cần \(O(V^2)\) bộ nhớ. Các mảng key, parent và used chỉ cần \(O(V)\) bộ nhớ phụ. Nếu ma trận đã được cấp phát làm đầu vào, phần bộ nhớ của nó vẫn là \(O(V^2)\).

### Vì sao ma trận phù hợp với đồ thị dày?

Đồ thị đơn vô hướng có nhiều nhất \(V(V-1)/2\) cạnh. Khi E gần \(V^2\), việc quét cả một hàng ma trận không lãng phí quá nhiều so với số cạnh thực sự có. Prim ma trận có thời gian \(O(V^2)\), tránh overhead của heap và cấu trúc nút danh sách.

Với đồ thị thưa, \(E=O(V)\), ma trận vẫn phải dành và quét \(V^2\) ô dù chỉ có ít cạnh. Khi đó danh sách kề và hàng đợi ưu tiên thường tiết kiệm hơn.

## 5. Prim với danh sách kề và binary heap

Danh sách kề lưu các cạnh đi ra từ mỗi đỉnh. Với đồ thị vô hướng, mỗi cạnh thường xuất hiện hai lần: một lần trong danh sách của mỗi đầu mút. Tổng số mục kề là \(2E\).

### Cách thực hiện

Binary min-heap hỗ trợ lấy đỉnh có key nhỏ nhất. Khi tìm được cạnh tốt hơn nối một đỉnh v chưa chọn vào cây, ta giảm key[v] và cập nhật vị trí của v trong heap.

~~~text
prim_heap(G, start):
    for v in vertices:
        key[v] = infinity
        parent[v] = NIL
        in_tree[v] = false

    key[start] = 0
    pq.insert(start, 0)

    while pq is not empty:
        u = pq.extract_min()
        if in_tree[u]:
            continue

        in_tree[u] = true

        for each edge (u, v, weight) in adj[u]:
            if not in_tree[v] and weight < key[v]:
                key[v] = weight
                parent[v] = u
                if pq.contains(v):
                    pq.decrease_key(v, weight)
                else:
                    pq.insert(v, weight)

    return parent
~~~

Đây là giả mã dùng **indexed heap**: heap lưu mỗi đỉnh chưa chọn tối đa một lần và có bảng vị trí để tìm đỉnh v trong heap khi cần decrease-key. Vì vậy, kiểm tra contains và cập nhật khóa có thể thực hiện hiệu quả.

### Đếm thao tác

Với đồ thị liên thông:

- Mỗi đỉnh được lấy khỏi heap tối đa một lần: V lần extract-min.
- Mỗi danh sách kề được duyệt khi đỉnh tương ứng được chọn. Tổng số mục kề là \(2E\), nên phần duyệt cạnh là \(O(E)\).
- Mỗi cạnh có thể dẫn đến một lần thử cập nhật key. Số lần decrease-key thành công không vượt quá số lần duyệt cạnh, tức \(O(E)\).
- Heap có tối đa V đỉnh, nên insert, extract-min và decrease-key đều tốn \(O(\log V)\) với binary heap.

Tổng thời gian:

\[
T_{\mathrm{binary}}(V,E)
=O(V\log V+E\log V+E)
=O((V+E)\log V)
\]

Với đồ thị liên thông, \(E\geq V-1\), nên thường viết gọn là \(O(E\log V)\). Cách viết \(O((V+E)\log V)\) cho thấy rõ cả chi phí khởi tạo và các thao tác theo đỉnh.

Danh sách kề cần \(O(V+E)\) bộ nhớ. Các mảng key, parent, in_tree và indexed heap cần thêm \(O(V)\), nên tổng bộ nhớ là:

\[
S_{\mathrm{adj+heap}}=O(V+E)
\]

## 6. Hàng đợi ưu tiên lazy: không có decrease-key

Một số thư viện cung cấp priority queue với insert và extract-min nhưng không hỗ trợ decrease-key hoặc không cho tìm vị trí một phần tử đang nằm trong heap. Có thể dùng kỹ thuật **lazy deletion**: mỗi khi tìm được khóa tốt hơn cho v, ta chèn một bản ghi mới \((key[v],v)\) vào heap. Bản ghi cũ vẫn còn, nhưng sẽ bị bỏ qua khi lấy ra nếu nó không còn khớp với key hiện tại hoặc đỉnh đã được chọn.

### Giả mã

~~~text
prim_lazy(G, start):
    for v in vertices:
        key[v] = infinity
        parent[v] = NIL
        in_tree[v] = false

    key[start] = 0
    pq.push((0, start))

    while pq is not empty:
        (candidate, u) = pq.pop_min()

        if in_tree[u] or candidate != key[u]:
            continue

        in_tree[u] = true

        for each edge (u, v, weight) in adj[u]:
            if not in_tree[v] and weight < key[v]:
                key[v] = weight
                parent[v] = u
                pq.push((weight, v))

    return parent
~~~

Kiểm tra candidate khác key[u] loại bỏ mục heap cũ. Kiểm tra in_tree ngăn một đỉnh đã được đưa vào cây bị xử lý lần nữa.

### Chi phí

Mỗi lần duyệt cạnh có thể tạo tối đa một bản ghi mới, do đó số lần push là \(O(E)\). Số bản ghi có thể nằm đồng thời trong heap cũng lên đến \(O(E)\), không còn bị giới hạn bởi V như indexed heap. Mỗi push/pop tốn \(O(\log E)\), nên cận đơn giản là:

\[
T_{\mathrm{lazy}}=O(E\log E+V)
\]

Bộ nhớ heap có thể là \(O(E)\); cộng danh sách kề và các mảng theo đỉnh, tổng vẫn \(O(V+E)\).

Với đồ thị đơn, \(E\leq V(V-1)/2\), do đó \(\log E=O(\log V)\) và có thể viết \(O(E\log V)\). Với đa đồ thị có số cạnh song song rất lớn, nên giữ biểu thức \(\log E\) để phản ánh kích thước heap.

Lazy heap dễ cài đặt và thường phù hợp khi thư viện không hỗ trợ decrease-key. Đổi lại, heap có thể chứa nhiều bản ghi lỗi thời, gây thêm thao tác và bộ nhớ so với indexed heap.

## 7. Fibonacci heap và ảnh hưởng của decrease-key

Fibonacci heap là một cấu trúc hàng đợi ưu tiên có các cận khấu hao:

- insert: \(O(1)\) khấu hao.
- decrease-key: \(O(1)\) khấu hao.
- extract-min: \(O(\log V)\) khấu hao.

Prim thực hiện V lần extract-min và tối đa O(E) lần decrease-key. Vì vậy:

\[
T_{\mathrm{Fibonacci}}
=O(V\log V+E)
\]

Đây là cận khấu hao, không phải cận tệ nhất của từng thao tác riêng lẻ. Cấu trúc có độ phức tạp triển khai cao hơn binary heap, có overhead con trỏ và locality thường kém hơn. Trong nhiều chương trình thực tế, binary heap vẫn có thể nhanh hơn nhờ đơn giản, gọn và tận dụng bộ nhớ liên tiếp.

### Vì sao cải thiện decrease-key có ích?

Trong Prim, một đỉnh v có thể được phát hiện qua nhiều cạnh khác nhau trước khi được chọn. Mỗi khi tìm được cạnh nhẹ hơn, key[v] giảm. Với binary heap, mỗi lần giảm khóa tốn \(O(\log V)\). Với Fibonacci heap, decrease-key có chi phí khấu hao \(O(1)\), nên tổng phần cập nhật cạnh giảm từ \(O(E\log V)\) xuống \(O(E)\).

Lợi ích nổi bật khi đồ thị thưa đến trung bình và có nhiều thao tác giảm khóa. Với đồ thị rất dày, số cạnh E lớn và overhead thực tế của Fibonacci heap có thể làm lợi thế lý thuyết ít hấp dẫn hơn.

## 8. Ví dụ chạy Prim và theo dõi hàng đợi

Xét đồ thị vô hướng có các đỉnh A, B, C, D, E, F và các cạnh:

| Cạnh | Trọng số |
| --- | ---: |
| A-B | 4 |
| A-C | 2 |
| B-C | 1 |
| B-D | 5 |
| C-D | 8 |
| C-E | 10 |
| D-E | 2 |
| D-F | 6 |
| E-F | 3 |

Bắt đầu từ A. Ban đầu key[A]=0, các key khác bằng vô cực. parent của mọi đỉnh đều chưa xác định.

### Các bước

| Đỉnh vừa lấy ra | Cập nhật khóa mới | Cạnh được ghi nhận |
| --- | --- | --- |
| A (0) | B: 4, C: 2 | A-B (4), A-C (2) |
| C (2) | B: 1, D: 8, E: 10 | C-B (1), C-D (8), C-E (10) |
| B (1) | D: 5 | B-D (5) thay cho C-D (8) |
| D (5) | E: 2, F: 6 | D-E (2) thay cho C-E (10), D-F (6) |
| E (2) | F: 3 | E-F (3) thay cho D-F (6) |
| F (3) | Không có cập nhật | Kết thúc |

Lưu ý thứ tự lấy đỉnh là theo key nhỏ nhất hiện tại, không theo thứ tự chữ cái. Sau khi lấy A, C có key 2 nên được lấy trước B có key 4. Sau khi lấy C, B giảm xuống 1 và trở thành ứng viên nhỏ nhất.

### Cây khung thu được

Các cạnh được chọn là:

\[
\{A\!-\!C,\ C\!-\!B,\ B\!-\!D,\ D\!-\!E,\ E\!-\!F\}
\]

Tổng trọng số:

\[
2+1+5+2+3=13
\]

Cây có sáu đỉnh và năm cạnh, liên thông, không có chu trình. Theo lập luận cạnh an toàn của Prim, đây là một MST.

### Diễn giải nội dung heap

Sau khi xử lý A, heap chứa các ứng viên B với khóa 4 và C với khóa 2. Sau khi xử lý C, khóa B giảm còn 1; khóa D và E lần lượt là 8 và 10. Một indexed heap thay đổi khóa B ngay tại vị trí của B. Lazy heap chèn bản ghi (1,B), còn bản ghi (4,B) cũ được giữ lại và bỏ qua nếu xuất hiện sau.

Ví dụ này cho thấy hai cách cài đặt có cùng lựa chọn MST nhưng khác số bản ghi heap và chi phí cập nhật.

## 9. So sánh theo biểu diễn đồ thị và hàng đợi ưu tiên

| Biểu diễn và cấu trúc | Thời gian điển hình | Bộ nhớ | Đặc điểm |
| --- | --- | --- | --- |
| Ma trận kề + quét tuyến tính | \(O(V^2)\) | \(O(V^2)\) | Không cần heap; phù hợp đồ thị dày |
| Danh sách kề + binary heap có decrease-key | \(O((V+E)\log V)\) | \(O(V+E)\) | Heap có tối đa V đỉnh; cận dễ dự đoán |
| Danh sách kề + lazy binary heap | \(O(E\log E+V)\) | \(O(V+E)\) | Dễ dùng với thư viện không có decrease-key; có mục lỗi thời |
| Danh sách kề + Fibonacci heap | \(O(E+V\log V)\) khấu hao | \(O(V+E)\) | Giảm chi phí decrease-key; cấu trúc phức tạp |

Các cận giả định đồ thị liên thông và cách cài đặt tương ứng. Với đồ thị đơn, lazy heap có thể viết gọn \(O(E\log V)\) vì \(E=O(V^2)\). Với đa đồ thị, \(O(E\log E)\) mô tả trực tiếp kích thước heap an toàn hơn.

### Đồ thị thưa

Đồ thị thưa có \(E=O(V)\) hoặc E nhỏ so với \(V^2\). Danh sách kề chỉ lưu các cạnh hiện diện, nên dùng \(O(V+E)\) bộ nhớ. Kết hợp binary heap cho thời gian gần \(O(V\log V)\) khi \(E=O(V)\).

Ma trận kề phải lưu \(V^2\) ô và quét \(V^2\) vị trí, nên có thể tốn nhiều bộ nhớ và thời gian hơn đáng kể.

### Đồ thị dày

Đồ thị dày có E gần \(V^2\). Prim ma trận chạy \(O(V^2)\), trong khi binary heap có cận \(O(E\log V)=O(V^2\log V)\) trên đồ thị đơn dày. Vì vậy, ma trận và quét tuyến tính thường là lựa chọn hợp lý hơn về mặt tiệm cận.

Fibonacci heap có cận \(O(E+V\log V)\), nhưng khi E là \(\Theta(V^2)\), thành phần chính vẫn là \(\Theta(V^2)\); lợi thế tiệm cận so với ma trận không còn. Overhead và hằng số triển khai có thể khiến ma trận nhanh hơn trong thực tế.

## 10. Đồ thị không liên thông và rừng khung nhỏ nhất

Prim bắt đầu từ một đỉnh s chỉ thăm được thành phần liên thông chứa s. Nếu đồ thị không liên thông, không tồn tại cây khung bao phủ tất cả đỉnh.

Nếu mục tiêu là **rừng khung nhỏ nhất** (minimum spanning forest), ta chạy Prim lại từ một đỉnh chưa thăm cho đến khi mọi đỉnh đã thuộc một thành phần được xử lý:

~~~text
minimum_spanning_forest(G):
    mark every vertex unvisited
    forest = empty set

    for each vertex s:
        if s is unvisited:
            run Prim starting at s
            add the resulting component tree to forest

    return forest
~~~

Với danh sách kề và binary heap, mỗi thành phần có thể được xử lý trong khi mỗi đỉnh và cạnh được xét số lần hằng. Tổng độ phức tạp trên toàn đồ thị vẫn theo các cận tương ứng \(O((V+E)\log V)\) với binary heap, cộng chi phí khởi tạo. Khi bắt đầu một thành phần mới, đặt key của gốc thành 0; không cố lấy đỉnh có key vô cực từ heap của thành phần trước.

## 11. Những chi tiết triển khai ảnh hưởng đến tính đúng đắn

### Không cập nhật đỉnh đã ở trong cây

Khi u được lấy khỏi hàng đợi và đưa vào S, key[u] đã được chốt. Các cạnh từ những đỉnh được chọn sau đó không được thay đổi parent[u] hoặc key[u]. Vì vậy, điều kiện cập nhật luôn phải kiểm tra v chưa thuộc cây.

Nếu bỏ kiểm tra này, một đỉnh đã được chọn có thể bị gán parent mới, làm cấu trúc parent không còn phản ánh thứ tự xây dựng cây và có thể tạo chu trình trong kết quả được dựng lại.

### Bỏ qua bản ghi cũ trong lazy heap

Giả sử một đỉnh v lần lượt được đưa vào heap với các khóa 12, 9 và 4. Chỉ khóa 4 là khóa hiện tại. Khi bản ghi (9,v) hoặc (12,v) được lấy ra, thuật toán phải bỏ qua vì candidate khác key[v] hoặc v đã ở trong cây.

Nếu không kiểm tra bản ghi lỗi thời, thuật toán có thể xử lý v nhiều lần, duyệt lại danh sách kề và thêm cạnh sai vào kết quả. Điều này vừa ảnh hưởng tính đúng đắn vừa làm tăng thời gian.

### Cạnh song song và khuyên

Với nhiều cạnh nối cùng u và v, thuật toán có thể duyệt tất cả cạnh. Mỗi cạnh có trọng số nhỏ hơn key[v] sẽ cập nhật ứng viên. Cuối cùng parent[v] trỏ về cạnh nhẹ nhất tìm được từ cây hiện tại. Có thể tiền xử lý để giữ cạnh nhẹ nhất giữa mỗi cặp, nhưng chi phí tiền xử lý cũng phải được tính.

Khuyên (u,u) không bắc qua lát cắt và không thể đưa một đỉnh mới vào cây. Điều kiện v chưa ở trong cây tự loại bỏ khuyên.

### Trọng số bằng nhau

Điều kiện cập nhật có thể dùng nhỏ hơn nghiêm ngặt hoặc có quy tắc phá hòa rõ ràng. Dùng \(w<key[v]\) giữ ứng viên đầu tiên khi bằng nhau; dùng \(w\leq key[v]\) có thể thay parent khi gặp cạnh bằng trọng số. Cả hai vẫn cho MST nếu không làm thay đổi điều kiện chọn cạnh an toàn. Nếu cần kết quả xác định lặp lại, hãy quy định cách phá hòa ổn định, chẳng hạn so thêm mã đỉnh hoặc mã cạnh.

### Vô cực và kiểu số

Giá trị biểu diễn vô cực phải nằm ngoài miền trọng số hợp lệ. Prim chỉ so sánh trọng số cạnh và cập nhật key, không cộng dồn khoảng cách như Dijkstra; tuy vậy vẫn cần kiểu dữ liệu đủ chứa mọi trọng số hợp lệ và một cách biểu diễn trạng thái chưa có cạnh an toàn. Nếu trọng số có thể đạt giá trị cực đại của kiểu số, nên dùng cờ riêng thay vì dựa vào một số sentinel có thể trùng dữ liệu.

## 12. Phân tích tổng chi phí theo từng cấu trúc

Để tự suy ra độ phức tạp thay vì học thuộc công thức, hãy lập bảng số lần gọi mỗi thao tác:

| Thành phần | Số lần tối đa | Chi phí mỗi lần với binary heap |
| --- | ---: | ---: |
| Khởi tạo mảng theo đỉnh | V | \(O(1)\) mỗi phần tử |
| Insert gốc | Tối đa số thành phần, không quá V | \(O(\log V)\) |
| Extract-min | Tối đa V | \(O(\log V)\) |
| Duyệt mục kề | Tổng \(2E\) với đồ thị vô hướng | \(O(1)\) cho mỗi mục kề, chưa tính cập nhật heap |
| Decrease-key thành công | Tối đa \(O(E)\) | \(O(\log V)\) |
| Thêm cạnh vào kết quả | V-1 với đồ thị liên thông | \(O(1)\) mỗi cạnh |

Tổng thời gian có dạng:

\[
O(V)+O(V\log V)+O(E)+O(E\log V)
=O((V+E)\log V)
\]

Phép đếm này giải thích tại sao chỉ biết heap có extract-min \(O(\log V)\) vẫn chưa đủ. Ta phải đếm cả số lần giảm khóa và chi phí duyệt cạnh.

### Khi heap không hỗ trợ contains trong O(1)

Giả mã indexed heap giả định có mảng vị trí để biết một đỉnh đang nằm ở đâu trong heap. Nếu cài đặt tìm đỉnh bằng cách quét heap để kiểm tra membership, mỗi lần cập nhật có thể tốn \(O(V)\), làm hỏng cận \(O((V+E)\log V)\).

Nếu thư viện chỉ có push và pop, dùng lazy heap để tránh tìm vị trí và decrease-key. Nếu muốn indexed heap, cần duy trì ánh xạ từ đỉnh sang chỉ số heap và cập nhật ánh xạ sau mỗi lần hoán đổi hai phần tử.

### Biểu diễn ma trận và danh sách kề

| Đặc điểm | Ma trận kề | Danh sách kề |
| --- | --- | --- |
| Bộ nhớ | \(O(V^2)\) | \(O(V+E)\) |
| Kiểm tra có cạnh u-v | \(O(1)\) | \(O(\deg(u))\) nếu tìm trong danh sách u |
| Duyệt mọi hàng xóm của u | \(O(V)\) | \(O(\deg(u))\) |
| Phù hợp | Đồ thị dày, truy vấn cạnh thường xuyên | Đồ thị thưa, cần duyệt cạnh hiện diện |
| Prim điển hình | Quét key và hàng ma trận: \(O(V^2)\) | Heap và duyệt cạnh: phụ thuộc heap |

Trong ma trận đối xứng của đồ thị vô hướng, có thể lưu cả hai ô W[u][v] và W[v][u]. Cách lưu này đơn giản hóa truy cập hàng nhưng dùng gần gấp đôi số ô so với chỉ lưu một nửa ma trận. Danh sách kề thường lưu mỗi cạnh hai lần để duyệt từ cả hai đầu.

## 13. Những lỗi thường gặp khi phân tích Prim

- **Nhầm key với khoảng cách từ gốc:** key[v] là cạnh nhẹ nhất nối v với cây hiện tại, không phải tổng trọng số đường đi từ s đến v.
- **Áp dụng Prim cho đồ thị có hướng:** MST được định nghĩa cho đồ thị vô hướng; bài toán tương ứng trên đồ thị có hướng là một bài toán khác.
- **Bỏ qua điều kiện liên thông:** một lần chạy Prim chỉ phủ thành phần chứa đỉnh bắt đầu.
- **Dùng ma trận nhưng ghi thời gian \(O(E\log V)\):** ma trận và quét tuyến tính có cận \(O(V^2)\).
- **Dùng danh sách kề nhưng vẫn quét mọi đỉnh để tìm min:** phần chọn đỉnh có thể tốn \(O(V^2)\), làm mất lợi thế heap.
- **Không tính decrease-key:** có tối đa O(E) lần giảm khóa, mỗi lần tốn \(O(\log V)\) với binary heap.
- **Giả định mọi priority queue đều có decrease-key:** nhiều thư viện chỉ hỗ trợ push/pop; khi đó cần lazy deletion hoặc một cấu trúc có định danh phần tử.
- **Quên bỏ bản ghi lỗi thời:** lazy heap có thể xử lý lại đỉnh và tạo kết quả sai nếu không kiểm tra khóa hiện tại và trạng thái đã chọn.
- **Ghi \(O(E\log V)\) cho mọi đa đồ thị lazy heap:** heap có thể chứa O(E) mục, nên \(O(E\log E)\) là biểu thức trực tiếp; với đồ thị đơn có thể rút gọn về \(O(E\log V)\).
- **So sánh chỉ bằng Big-O:** ma trận có thể nhanh trên đồ thị dày; binary heap thường đơn giản và có locality tốt hơn Fibonacci heap.
- **Quên bộ nhớ của cấu trúc:** ma trận dùng \(O(V^2)\), danh sách kề \(O(V+E)\), lazy heap có thể giữ \(O(E)\) mục.

## 14. Quy trình chọn cách cài đặt Prim

Khi triển khai Prim cho một bài toán cụ thể, hãy thực hiện:

1. Xác nhận đồ thị vô hướng, có trọng số và yêu cầu là MST hay rừng khung nhỏ nhất.
2. Xác định V, E và đồ thị thưa hay dày.
3. Chọn ma trận kề nếu đồ thị dày hoặc cần kiểm tra cạnh thường xuyên; chọn danh sách kề nếu đồ thị thưa và cần duyệt các cạnh hiện diện.
4. Xác định priority queue có hỗ trợ decrease-key và tra cứu vị trí phần tử hay không.
5. Dùng binary heap indexed nếu cần giới hạn heap ở O(V); dùng lazy heap nếu API chỉ có push/pop và chấp nhận bản ghi lỗi thời.
6. Chỉ cân nhắc Fibonacci heap khi số lần decrease-key lớn và lợi ích lý thuyết đủ quan trọng để bù độ phức tạp triển khai.
7. Duy trì key, parent và trạng thái in_tree nhất quán.
8. Kiểm tra các trường hợp cạnh trùng trọng số, trọng số âm, cạnh song song, khuyên và đồ thị không liên thông.
9. Đếm riêng số lần duyệt cạnh, extract-min, decrease-key, push và pop.
10. Đo thực nghiệm trên dữ liệu có mật độ và phân bố trọng số đại diện; ghi cả thời gian, bộ nhớ và số mục heap lỗi thời.

## Kết luận

Prim mở rộng cây hiện tại bằng cạnh nhẹ nhất bắc qua lát cắt giữa các đỉnh đã chọn và chưa chọn. Tính chất lát cắt bảo đảm cạnh được chọn là an toàn, nên thuật toán xây dựng được cây khung nhỏ nhất. Trong cài đặt, key[v] lưu cạnh tốt nhất nối v vào cây, parent[v] lưu đầu mút tạo ra cạnh đó.

Biểu diễn đồ thị và hàng đợi ưu tiên quyết định chi phí. Ma trận kề kết hợp quét tuyến tính cho \(O(V^2)\), phù hợp đồ thị dày. Danh sách kề kết hợp binary heap indexed cho \(O((V+E)\log V)\); lazy heap dễ dùng nhưng có thể giữ \(O(E)\) bản ghi và tốn \(O(E\log E)\); Fibonacci heap đạt \(O(E+V\log V)\) theo phân tích khấu hao nhờ decrease-key rẻ hơn.

Khi phân tích hoặc triển khai, phải nêu rõ giả định về liên thông, kiểu heap, thao tác decrease-key, biểu diễn đồ thị và mật độ cạnh. Cùng một thuật toán Prim có thể có cận thời gian và bộ nhớ khác nhau đáng kể chỉ vì lựa chọn cấu trúc dữ liệu.
