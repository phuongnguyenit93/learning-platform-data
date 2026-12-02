# Đồ thị thưa, đồ thị dày và lựa chọn cách lưu trữ

Một bản đồ giao thông có thể chứa hàng triệu giao lộ nhưng mỗi giao lộ chỉ nối với vài con đường. Ngược lại, trong mạng tương tác nhỏ hoặc đồ thị mô tả quan hệ gần như đầy đủ, phần lớn cặp đỉnh có thể được nối với nhau. Cùng là đồ thị, nhưng hai trường hợp có cấu trúc khác nhau rõ rệt. Cách lưu trữ phù hợp giúp tiết kiệm bộ nhớ, tăng tốc duyệt láng giềng và làm cho những thao tác thường dùng trở nên đơn giản.

**Đồ thị thưa (sparse graph)** có số cạnh nhỏ so với số cặp đỉnh có thể có; **đồ thị dày (dense graph)** có số cạnh chiếm một tỷ lệ đáng kể trong số cặp đó. Không có một ngưỡng phần trăm cố định áp dụng cho mọi ứng dụng. Ta cần xem đồng thời số đỉnh, số cạnh, loại đồ thị, thao tác chính và giới hạn bộ nhớ. Các cách biểu diễn phổ biến gồm **danh sách kề (adjacency list)**, **ma trận kề (adjacency matrix)**, **danh sách cạnh (edge list)** và **CSR (Compressed Sparse Row)**.

Bài thuộc chương **Biểu diễn đồ thị** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này giải thích cách nhận diện đồ thị thưa/dày, so sánh chi phí của từng biểu diễn và chọn cấu trúc theo workload thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô hình hóa đồ thị bằng tập đỉnh V và tập cạnh E.
2. Phân biệt đồ thị có hướng, vô hướng, có trọng số, đa đồ thị và đồ thị đơn.
3. Định nghĩa mật độ đồ thị và nhận diện trường hợp thưa hoặc dày.
4. Giải thích cách lưu đồ thị bằng adjacency list, adjacency matrix, edge list và CSR.
5. So sánh bộ nhớ và thời gian của các thao tác kiểm tra cạnh, duyệt láng giềng, thêm/xóa cạnh.
6. Hiểu vì sao BFS/DFS trên adjacency list thường có chi phí O(V+E), còn ma trận thường cần O(V²).
7. Chọn biểu diễn phù hợp cho Dijkstra, Prim, Kruskal và các thuật toán đồ thị khác.
8. Cài đặt các biểu diễn cơ bản bằng Python và chuyển đổi giữa chúng.
9. Xử lý đúng trọng số bằng 0, self-loop, cạnh song song và cạnh có hướng.
10. Đưa ra lựa chọn dựa trên số liệu, workload và giới hạn bộ nhớ thay vì chỉ dựa vào tên gọi sparse/dense.

## 2. Mô hình đồ thị và số lượng cạnh

### 2.1. Đồ thị là gì?

Đồ thị được mô hình hóa:

\[
G=(V,E)
\]

Trong đó:

- V là tập đỉnh (vertices), mỗi đỉnh đại diện cho một thực thể.
- E là tập cạnh (edges), mỗi cạnh biểu diễn một quan hệ giữa các đỉnh.

Ví dụ mạng đường bộ:

- Đỉnh là giao lộ.
- Cạnh là con đường nối hai giao lộ.
- Trọng số cạnh có thể là khoảng cách, thời gian di chuyển hoặc chi phí.

Gọi V là số đỉnh và E là số cạnh. Khi phân tích độ phức tạp, cần nêu rõ thuật toán đang dùng V và E theo quy ước nào. Trong bài này, V và E là số đỉnh và số cạnh của đồ thị đầu vào.

### 2.2. Đồ thị vô hướng đơn

Trong đồ thị vô hướng, cạnh nối u với v không có chiều; (u,v) và (v,u) biểu diễn cùng một cạnh.

Với đồ thị đơn:

- Không có self-loop (cạnh từ một đỉnh tới chính nó).
- Không có cạnh song song giữa cùng một cặp đỉnh.

Số cạnh tối đa là:

\[
E_{\max}=\frac{V(V-1)}{2}.
\]

Ví dụ với 5 đỉnh, tối đa có 10 cạnh.

### 2.3. Đồ thị có hướng đơn

Trong đồ thị có hướng, cạnh u → v khác cạnh v → u. Nếu không có self-loop, số cạnh tối đa là:

\[
E_{\max}=V(V-1).
\]

Nếu cho phép self-loop, số cạnh có thể lên tới V².

### 2.4. Đồ thị có trọng số

Mỗi cạnh có thể mang một trọng số:

\[
w(u,v).
\]

Trọng số có thể là số nguyên, số thực, thời gian, khoảng cách hoặc chi phí. Khi lưu trong adjacency list, ta thường lưu cặp (v, weight). Với ma trận, ô (u,v) lưu trọng số nếu có cạnh.

Cần chọn một giá trị biểu thị “không có cạnh” không thể nhầm với trọng số hợp lệ. Nếu trọng số 0 có ý nghĩa, không dùng 0 làm sentinel cho cạnh vắng mặt.

### 2.5. Đa đồ thị và self-loop

Đa đồ thị cho phép nhiều cạnh giữa cùng một cặp đỉnh. Khi đó:

- Adjacency list có thể lưu nhiều entry cho cùng neighbor.
- Edge list lưu từng cạnh riêng, nên giữ được ID và thuộc tính từng cạnh.
- Một ma trận đơn chỉ có một ô cho cặp (u,v); muốn giữ nhiều cạnh phải lưu danh sách hoặc cấu trúc phụ trong mỗi ô.

Self-loop có thể được lưu trong danh sách kề. Với đồ thị vô hướng, quy ước số entry cho self-loop cần thống nhất: thường lưu một entry tại chính đỉnh đó, không thêm hai bản sao như cạnh nối hai đỉnh khác nhau.

## 3. Đồ thị thưa và đồ thị dày

### 3.1. Mật độ đồ thị

Với đồ thị vô hướng đơn, mật độ:

\[
\rho=\frac{E}{V(V-1)/2}
=\frac{2E}{V(V-1)}
\]

khi V > 1.

Với đồ thị có hướng đơn không self-loop:

\[
\rho=\frac{E}{V(V-1)}.
\]

Mật độ nằm trong khoảng 0 đến 1. Mật độ càng gần 0, đồ thị càng thưa; càng gần 1, đồ thị càng dày.

### 3.2. Đồ thị thưa

Đồ thị thưa có số cạnh tăng chậm hơn V². Một dạng thường gặp:

\[
E=O(V)
\]

hoặc nói rộng hơn là \(E\ll V^2\).

Ví dụ:

- Mạng đường bộ: mỗi giao lộ thường chỉ nối với một số ít giao lộ khác.
- Mạng xã hội: số bạn bè của một tài khoản thường nhỏ hơn rất nhiều tổng số tài khoản.
- Đồ thị phụ thuộc package: mỗi package phụ thuộc một số package khác.
- Đồ thị lưới hai chiều: số đỉnh là V, số cạnh thường xấp xỉ một hằng số nhân V.

Với V = 100.000 và E = 300.000, ma trận kề có 10 tỷ ô trong khi danh sách kề chỉ lưu cỡ vài trăm nghìn entry cạnh.

### 3.3. Đồ thị dày

Đồ thị dày có số cạnh cùng bậc với V²:

\[
E=\Theta(V^2).
\]

Ví dụ:

- Mạng nhỏ mà hầu hết người tham gia đều có quan hệ trực tiếp với nhau.
- Ma trận tương đồng giữa các đối tượng sau khi nối mọi cặp vượt ngưỡng.
- Mô hình bài toán có quan hệ giữa gần như mọi cặp đỉnh.

Với V = 1.000, đồ thị vô hướng đơn có tối đa 499.500 cạnh. Nếu có 400.000 cạnh, mật độ xấp xỉ 0,80 và ma trận kề có thể là lựa chọn hợp lý.

### 3.4. Không có ngưỡng sparse/dense phổ quát

Một đồ thị có mật độ 10% có thể được xem là dày trong một thuật toán cần kiểm tra liên tục hàng triệu cặp, nhưng vẫn có thể phù hợp với adjacency list nếu bộ nhớ hạn chế và thuật toán chủ yếu duyệt các láng giềng thực sự.

Hãy xem xét:

- V và E tuyệt đối.
- Mật độ \(\rho\).
- Bộ nhớ cho mỗi entry trong ngôn ngữ triển khai.
- Tần suất kiểm tra có cạnh hay không.
- Tần suất duyệt toàn bộ láng giềng.
- Cập nhật động hay dữ liệu tĩnh.
- Thuật toán phía trên cần cấu trúc truy cập nào.

## 4. Danh sách kề (Adjacency List)

### 4.1. Ý tưởng

Danh sách kề lưu các láng giềng của từng đỉnh. Với mỗi đỉnh u, ta có một danh sách các đỉnh v sao cho cạnh u → v tồn tại.

Ví dụ đồ thị vô hướng:

~~~text
0 --- 1
|     |
2 --- 3

Adjacency list:
0: [1, 2]
1: [0, 3]
2: [0, 3]
3: [1, 2]
~~~

Với đồ thị có trọng số, mỗi entry thường là (v, weight).

### 4.2. Cài đặt Python

~~~python
def build_adjacency_list(n, edges, directed=False, weighted=False):
    graph = [[] for _ in range(n)]

    for edge in edges:
        if weighted:
            u, v, weight = edge
            graph[u].append((v, weight))
            if not directed and u != v:
                graph[v].append((u, weight))
        else:
            u, v = edge
            graph[u].append(v)
            if not directed and u != v:
                graph[v].append(u)

    return graph
~~~

Ví dụ:

~~~python
edges = [(0, 1), (0, 2), (1, 3), (2, 3)]
graph = build_adjacency_list(4, edges)

assert graph == [[1, 2], [0, 3], [0, 3], [1, 2]]
~~~

### 4.3. Bộ nhớ

Danh sách kề cần:

- O(V) danh sách hoặc header cho từng đỉnh.
- O(E) entry với đồ thị có hướng.
- O(2E) entry với đồ thị vô hướng nếu mỗi cạnh không phải self-loop được lưu ở cả hai đầu.

Bỏ qua hằng số, độ phức tạp bộ nhớ là:

\[
O(V+E).
\]

Đây là lý do adjacency list thường được ưu tiên cho đồ thị thưa.

### 4.4. Thời gian thao tác

Gọi deg(u) là số láng giềng của u:

| Thao tác | Adjacency list |
| --- | --- |
| Duyệt láng giềng của u | O(deg(u)) |
| Kiểm tra u có nối v không | O(deg(u)) nếu dùng list |
| Thêm cạnh vào cuối danh sách | O(1) amortized |
| Xóa một cạnh đã biết đầu mút | O(deg(u)) có hướng; O(deg(u)+deg(v)) vô hướng với list |
| Duyệt toàn bộ đồ thị | O(V+E) |

Nếu mỗi danh sách là một set, kiểm tra cạnh và xóa cạnh có thể O(1) kỳ vọng, nhưng tốn bộ nhớ nhiều hơn và không giữ nhiều cạnh song song một cách tự nhiên. Với đồ thị có trọng số hoặc multigraph, cần xác định cách định danh từng cạnh.

### 4.5. Ưu và nhược điểm

**Ưu điểm:**

- Bộ nhớ tỷ lệ với số đỉnh và số cạnh thực sự có.
- Duyệt láng giềng rất hiệu quả.
- Thêm cạnh thuận tiện.
- Phù hợp BFS, DFS và nhiều thuật toán trên đồ thị thưa.
- Hỗ trợ tự nhiên đồ thị có trọng số và đa đồ thị.

**Hạn chế:**

- Kiểm tra một cạnh cụ thể bằng list cần quét danh sách láng giềng.
- Xóa cạnh bằng list cần tìm entry.
- Trong đồ thị rất dày, số entry vẫn tiến gần O(V²).
- Python list-of-lists có overhead object đáng kể so với mảng số nguyên liên tục.

## 5. Ma trận kề (Adjacency Matrix)

### 5.1. Ý tưởng

Ma trận kề là ma trận V × V. Ô tại hàng u, cột v biểu diễn có cạnh từ u tới v hay không.

Với đồ thị vô hướng, ma trận đối xứng:

\[
A[u][v]=A[v][u].
\]

Ví dụ:

~~~text
Đồ thị:
0 --- 1
|     |
2 --- 3

Ma trận:
    0 1 2 3
0 [ 0 1 1 0 ]
1 [ 1 0 0 1 ]
2 [ 1 0 0 1 ]
3 [ 0 1 1 0 ]
~~~

Trong ma trận boolean, True nghĩa là có cạnh, False nghĩa là không có cạnh.

### 5.2. Cài đặt Python cho đồ thị không trọng số

~~~python
def build_adjacency_matrix(n, edges, directed=False):
    matrix = [[False] * n for _ in range(n)]

    for u, v in edges:
        matrix[u][v] = True
        if not directed:
            matrix[v][u] = True

    return matrix
~~~

Kiểm tra cạnh:

~~~python
matrix = build_adjacency_matrix(
    4,
    [(0, 1), (0, 2), (1, 3), (2, 3)],
)

assert matrix[0][1] is True
assert matrix[1][0] is True
assert matrix[0][3] is False
~~~

### 5.3. Ma trận trọng số

Với đồ thị có trọng số, dùng một sentinel như None để biểu thị không có cạnh:

~~~python
def build_weight_matrix(n, edges, directed=False):
    matrix = [[None] * n for _ in range(n)]

    for u, v, weight in edges:
        matrix[u][v] = weight
        if not directed:
            matrix[v][u] = weight

    return matrix
~~~

Ví dụ cạnh có trọng số 0 vẫn được biểu diễn đúng:

~~~python
weighted = build_weight_matrix(
    3,
    [(0, 1, 0), (1, 2, 7)],
)

assert weighted[0][1] == 0
assert weighted[0][2] is None
~~~

Nếu bài toán cho phép nhiều cạnh song song có trọng số khác nhau, một ô đơn chỉ lưu được một giá trị. Ta phải quy định giữ cạnh nhỏ nhất/lớn nhất, tổng hợp trọng số, hoặc dùng danh sách cạnh trong từng ô nếu phải giữ từng ID.

### 5.4. Bộ nhớ và thao tác

Ma trận luôn cấp V² ô, kể cả khi hầu hết cặp đỉnh không có cạnh:

\[
O(V^2).
\]

| Thao tác | Adjacency matrix |
| --- | --- |
| Kiểm tra u có nối v không | O(1) |
| Thêm cạnh | O(1) |
| Xóa cạnh | O(1) |
| Duyệt láng giềng của u | O(V) |
| Duyệt toàn bộ đồ thị | O(V²) |

### 5.5. Ưu và nhược điểm

**Ưu điểm:**

- Kiểm tra cạnh nhanh, O(1).
- Thêm/xóa cạnh đơn giản.
- Cấu trúc dễ hiểu và dễ cài đặt.
- Truy cập ô ma trận liên tục, có thể tận dụng locality.
- Phù hợp đồ thị dày hoặc bài toán thường xuyên hỏi quan hệ giữa cặp đỉnh.
- Ma trận bitset có thể xử lý nhiều quan hệ song song bằng phép toán bit.

**Hạn chế:**

- Bộ nhớ O(V²) ngay cả khi đồ thị rất thưa.
- Duyệt láng giềng của một đỉnh phải quét cả hàng.
- Mở rộng V có thể cần cấp phát ma trận lớn hơn.
- Với Python list-of-lists, chi phí thực tế lớn hơn nhiều so với một bit cho mỗi cặp.

## 6. Danh sách cạnh (Edge List)

### 6.1. Ý tưởng

Edge list lưu mỗi cạnh một lần dưới dạng cặp (u,v) hoặc bộ ba (u,v,w).

~~~text
Edges:
(0, 1)
(0, 2)
(1, 3)
(2, 3)
~~~

Với đồ thị vô hướng, mỗi cạnh thường chỉ lưu một lần. Với đồ thị có hướng, thứ tự hai đầu mút biểu diễn chiều.

### 6.2. Cài đặt Python

~~~python
def build_edge_list(edges, weighted=False):
    if weighted:
        return [(u, v, weight) for u, v, weight in edges]

    return [(u, v) for u, v in edges]
~~~

### 6.3. Bộ nhớ và thao tác

Edge list dùng O(E) bộ nhớ. Nếu muốn biết một đỉnh có những láng giềng nào, ta phải quét cạnh hoặc xây thêm chỉ mục.

| Thao tác | Edge list thuần |
| --- | --- |
| Liệt kê toàn bộ cạnh | O(E) |
| Kiểm tra u có nối v không | O(E) |
| Tìm các cạnh kề u | O(E) |
| Thêm cạnh cuối danh sách | O(1) amortized |
| Xóa cạnh theo ID hoặc nội dung | O(E) nếu tìm tuyến tính |

### 6.4. Khi nào edge list là lựa chọn tốt?

- Đầu vào vốn đã là danh sách cạnh.
- Thuật toán cần sắp xếp hoặc duyệt toàn bộ cạnh.
- Kruskal cần sắp cạnh theo trọng số.
- Cần lưu ID, loại cạnh hoặc metadata riêng cho từng cạnh.
- Muốn lưu đồ thị gọn và chưa cần truy vấn láng giềng thường xuyên.

Nếu phải chạy BFS/DFS nhiều lần, hãy chuyển sang adjacency list hoặc xây chỉ mục theo đỉnh để tránh quét toàn bộ E cạnh ở mỗi bước.

## 7. CSR: Compressed Sparse Row

### 7.1. Ý tưởng

CSR là cách lưu adjacency list bằng các mảng liên tục, rất phổ biến trong thư viện đồ thị và tính toán hiệu năng cao.

CSR dùng hai mảng chính:

- offset: V+1 phần tử, xác định đoạn láng giềng của từng đỉnh.
- to: chứa các đỉnh đích nối tiếp nhau.

Láng giềng của u nằm trong:

\[
to[offset[u]\,..\,offset[u+1]).
\]

Ví dụ:

~~~text
Adjacency list:
0: [1, 2]
1: [0, 3]
2: [0, 3]
3: [1, 2]

CSR:
offset = [0, 2, 4, 6, 8]
to     = [1, 2, 0, 3, 0, 3, 1, 2]

Láng giềng của đỉnh 2:
to[offset[2]:offset[3]] = to[4:6] = [0, 3]
~~~

### 7.2. Xây CSR từ edge list

~~~python
def build_csr(n, edges, directed=False):
    adjacency = [[] for _ in range(n)]

    for u, v in edges:
        adjacency[u].append(v)
        if not directed and u != v:
            adjacency[v].append(u)

    offset = [0] * (n + 1)
    to = []

    for u in range(n):
        to.extend(adjacency[u])
        offset[u + 1] = len(to)

    return offset, to
~~~

Lấy láng giềng:

~~~python
offset, to = build_csr(
    4,
    [(0, 1), (0, 2), (1, 3), (2, 3)],
)

neighbors_of_2 = to[offset[2]:offset[3]]
assert neighbors_of_2 == [0, 3]
~~~

Trong ứng dụng hiệu năng cao, nên tránh tạo slice mới mỗi lần duyệt; dùng vòng lặp chỉ số từ offset[u] tới offset[u+1].

### 7.3. Độ phức tạp và ưu nhược điểm

- Bộ nhớ: O(V+E).
- Duyệt láng giềng u: O(deg(u)).
- Duyệt toàn đồ thị: O(V+E).
- Kiểm tra cạnh: O(deg(u)) nếu quét đoạn; O(log deg(u)) nếu đoạn đã sắp xếp và binary search.
- Thêm/xóa cạnh động: không thuận tiện vì các đoạn trong mảng liên tục cần dịch chuyển hoặc xây lại.

CSR phù hợp với đồ thị tĩnh lớn, đặc biệt khi cần duyệt lặp đi lặp lại và muốn dữ liệu liên tục, ít overhead. Adjacency list linh hoạt hơn khi đồ thị thay đổi thường xuyên.

## 8. So sánh bốn cách biểu diễn

### 8.1. Bảng tổng hợp

Gọi deg(u) là bậc của đỉnh u. Với đồ thị vô hướng, một cạnh thường tạo hai adjacency entries.

| Tiêu chí | Adjacency list | Adjacency matrix | Edge list | CSR |
| --- | --- | --- | --- | --- |
| Bộ nhớ | O(V+E) | O(V²) | O(E) | O(V+E) |
| Duyệt láng giềng u | O(deg(u)) | O(V) | O(E) | O(deg(u)) |
| Kiểm tra cạnh u-v | O(deg(u)) với list | O(1) | O(E) | O(deg(u)) hoặc O(log deg) |
| Thêm cạnh | O(1) amortized | O(1) | O(1) amortized | Thường cần rebuild |
| Xóa cạnh | O(deg(u)) | O(1) | O(E) | Thường cần rebuild |
| Duyệt toàn bộ cạnh | O(V+E) | O(V²) | O(E) | O(V+E) |
| Phù hợp | Đồ thị thưa, cập nhật | Đồ thị dày, hỏi cạnh nhiều | Sắp xếp/xử lý cạnh | Đồ thị tĩnh lớn |

Các cận giả định thao tác trên cấu trúc tương ứng và bỏ qua chi phí cấp phát hoặc resize. Một adjacency list dùng set sẽ có chi phí membership kỳ vọng O(1), khác với list thuần.

### 8.2. Một ví dụ cùng đồ thị

Xét đồ thị vô hướng có 4 đỉnh và 4 cạnh:

~~~text
0 --- 1
|     |
2 --- 3
~~~

Adjacency list:

~~~python
[
    [1, 2],
    [0, 3],
    [0, 3],
    [1, 2],
]
~~~

Adjacency matrix:

~~~python
[
    [False, True,  True,  False],
    [True,  False, False, True ],
    [True,  False, False, True ],
    [False, True,  True,  False],
]
~~~

Edge list:

~~~python
[(0, 1), (0, 2), (1, 3), (2, 3)]
~~~

CSR:

~~~python
offset = [0, 2, 4, 6, 8]
to = [1, 2, 0, 3, 0, 3, 1, 2]
~~~

Tất cả biểu diễn cùng một quan hệ đồ thị, nhưng tối ưu cho các thao tác khác nhau.

## 9. Tác động tới BFS và DFS

### 9.1. BFS/DFS với adjacency list

BFS hoặc DFS cần duyệt các cạnh kề mỗi đỉnh đã thăm. Các hàm minh họa bên dưới giả định đồ thị không trọng số, đỉnh được đánh số liên tục từ 0 đến V−1 và chỉ duyệt thành phần chứa start. Với adjacency list:

- Mỗi đỉnh được đưa vào hàng đợi/ngăn xếp tối đa một số hằng lần.
- Mỗi adjacency entry được xét một lần.
- Tổng thời gian là O(V+E).

~~~python
from collections import deque


def bfs_list(graph, start):
    visited = [False] * len(graph)
    order = []

    visited[start] = True
    queue = deque([start])

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in graph[u]:
            if not visited[v]:
                visited[v] = True
                queue.append(v)

    return order
~~~

DFS lặp:

~~~python
def dfs_list(graph, start):
    visited = [False] * len(graph)
    order = []
    stack = [start]

    while stack:
        u = stack.pop()

        if visited[u]:
            continue

        visited[u] = True
        order.append(u)

        for v in reversed(graph[u]):
            if not visited[v]:
                stack.append(v)

    return order
~~~

### 9.2. BFS/DFS với adjacency matrix

Với ma trận, để tìm láng giềng của u, ta phải quét V ô trong hàng u. Nếu duyệt tất cả đỉnh, tổng thời gian thường là O(V²), kể cả khi số cạnh thực tế rất nhỏ.

~~~python
def bfs_matrix(matrix, start):
    n = len(matrix)
    visited = [False] * n
    order = []

    visited[start] = True
    queue = deque([start])

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in range(n):
            if matrix[u][v] and not visited[v]:
                visited[v] = True
                queue.append(v)

    return order
~~~

Với đồ thị dày, E = Θ(V²), nên O(V²) cùng bậc O(V+E). Với đồ thị thưa, adjacency list thường tiết kiệm thời gian và bộ nhớ hơn.

### 9.3. Duyệt đồ thị không liên thông

Các hàm BFS/DFS ở trên chỉ duyệt thành phần chứa start. Muốn duyệt toàn bộ đồ thị, lặp qua mọi đỉnh chưa thăm và khởi động một lần duyệt mới. Với adjacency list, tổng chi phí vẫn O(V+E).

## 10. Chọn biểu diễn theo thuật toán

### 10.1. Dijkstra

Với adjacency list và binary heap, Dijkstra thường có cận:

\[
O((V+E)\log V)
\]

trong cách phân tích phổ biến (bỏ qua khác biệt hằng số và chi tiết decrease-key/lazy entries).

Với ma trận và cách chọn đỉnh chưa xử lý có khoảng cách nhỏ nhất bằng quét tuyến tính, Dijkstra có thể chạy O(V²). Khi đồ thị dày, E = Θ(V²), đây có thể là lựa chọn cạnh tranh và đơn giản hơn heap.

### 10.2. Prim

Prim có hai kiểu cài đặt thường gặp:

- Adjacency list + priority queue: phù hợp đồ thị thưa.
- Adjacency matrix + quét tuyến tính: O(V²), phù hợp đồ thị dày.

Không có nghĩa ma trận luôn tốt hơn trên đồ thị dày; còn phải xét bộ nhớ và chi phí truy cập.

### 10.3. Kruskal

Kruskal cần sắp xếp toàn bộ cạnh theo trọng số:

\[
O(E\log E).
\]

Edge list là biểu diễn đầu vào tự nhiên. DSU được dùng để kiểm tra hai đầu cạnh có ở hai thành phần khác nhau không. Sau khi sắp xếp, không nhất thiết phải xây ma trận kề.

### 10.4. Floyd–Warshall

Floyd–Warshall cập nhật khoảng cách giữa mọi cặp đỉnh trong O(V³) thời gian và thường dùng ma trận khoảng cách O(V²). Bài toán vốn cần thông tin mọi cặp, nên ma trận tự nhiên dù đồ thị ban đầu có thể thưa.

### 10.5. Chọn theo workload

| Workload chính | Biểu diễn thường phù hợp |
| --- | --- |
| BFS/DFS trên đồ thị thưa | Adjacency list hoặc CSR |
| Duyệt lặp trên đồ thị tĩnh rất lớn | CSR |
| Kiểm tra cạnh u-v liên tục | Adjacency matrix hoặc adjacency sets |
| Thêm/xóa cạnh động, V vừa phải | Adjacency list/set |
| Sắp xếp cạnh theo trọng số | Edge list |
| Thuật toán trên mọi cặp đỉnh | Adjacency/distance matrix |
| Đồ thị dày, thuật toán quét toàn bộ hàng | Adjacency matrix hoặc bitset matrix |

## 11. Chi phí bộ nhớ trong thực tế

### 11.1. Big-O chưa kể overhead

Hai cấu trúc cùng O(V+E) vẫn có thể dùng bộ nhớ khác nhau đáng kể.

Trong Python:

- List chứa tham chiếu tới object, không phải mảng số nguyên thuần.
- Mỗi số nguyên và tuple có overhead object.
- List-of-lists có thêm overhead cho từng danh sách.
- Set thường tốn bộ nhớ hơn list nhưng hỗ trợ membership nhanh.
- Ma trận list-of-lists lưu V² tham chiếu; các giá trị boolean có thể dùng chung object, nhưng vẫn phải lưu toàn bộ tham chiếu.

Vì vậy, không nên quy đổi O(V²) thành “mỗi ô đúng một byte” nếu chưa biết kiểu lưu trữ thực tế. NumPy boolean array, packed bitset và Python list-of-lists có footprint rất khác nhau.

### 11.2. Ma trận bitset

Nếu mỗi ô chỉ là một bit, ma trận có thể cần khoảng:

\[
\frac{V^2}{8}\text{ bytes}
\]

chưa tính overhead và padding. Với V lớn, ngay cả bitset matrix vẫn có chi phí bậc hai.

Bitset có thể kiểm tra cạnh nhanh và thực hiện các phép giao/hợp láng giềng theo từng word máy. Đây là lựa chọn hữu ích cho đồ thị dày có V vừa phải hoặc thuật toán khai thác phép toán bit.

### 11.3. Ước lượng trước khi cấp phát

Với ma trận chứa V² ô, hãy tính trước số ô và ước lượng bytes/ô theo kiểu dữ liệu. Ví dụ V = 50.000 tạo 2,5 tỷ ô; ngay cả một bit mỗi ô cũng cần khoảng 312,5 MB trước overhead. Ma trận Python thông thường có thể vượt xa mức này.

Đồ thị thưa với cùng V nhưng chỉ vài trăm nghìn cạnh thường phù hợp adjacency list hoặc CSR hơn nhiều.

## 12. Những chi tiết mô hình hóa dễ gây lỗi

### 12.1. Đồ thị có hướng

Adjacency list của đỉnh u chỉ lưu out-neighbors nếu ta xây theo cạnh u → v. Nếu cần liệt kê incoming-neighbors, ta phải:

- Xây thêm reverse adjacency list.
- Hoặc quét toàn bộ đỉnh/cạnh, thường chậm hơn.

Với ma trận, A[u][v] và A[v][u] là hai ô độc lập; không tự động đối xứng.

### 12.2. Cạnh vô hướng phải lưu hai chiều trong adjacency list

Với cạnh vô hướng (u,v), cần thêm v vào list của u và u vào list của v. Nếu quên một chiều, BFS/DFS có thể cho kết quả sai hoặc biểu diễn thực tế trở thành đồ thị có hướng.

### 12.3. Trọng số 0 không đồng nghĩa không có cạnh

Nếu ma trận trọng số dùng 0 để biểu diễn “không có cạnh”, một cạnh có trọng số 0 sẽ bị mất. Dùng None, một sentinel ngoài miền trọng số hợp lệ hoặc một ma trận boolean riêng.

### 12.4. Cạnh song song

Adjacency list và edge list có thể giữ nhiều cạnh song song. Ma trận boolean chỉ nói có ít nhất một cạnh. Ma trận trọng số một ô cần quy tắc gộp, ví dụ giữ trọng số nhỏ nhất cho shortest path hoặc lưu một list cạnh nếu phải giữ từng ID.

### 12.5. Self-loop

Với đồ thị vô hướng, self-loop u—u chỉ có một cặp đầu mút. Khi đếm bậc, nhiều quy ước tính self-loop đóng góp 2 vào degree của u; khi lưu adjacency list, cần quy ước entry nhất quán với thuật toán sử dụng.

### 12.6. Thứ tự láng giềng

Adjacency list có thể giữ thứ tự đầu vào hoặc được sắp xếp. Thứ tự này có thể làm thay đổi thứ tự BFS/DFS trả về, dù tập đỉnh được thăm không đổi. Nếu bài toán yêu cầu kết quả xác định, hãy sắp xếp láng giềng hoặc quy định thứ tự xây dựng.

## 13. Chuyển đổi giữa các biểu diễn

### 13.1. Adjacency list sang edge list

Với đồ thị có hướng, có thể xuất mọi entry. Với đồ thị vô hướng, chỉ xuất khi u < v để tránh lưu hai lần:

~~~python
def adjacency_list_to_edges(graph, directed=False):
    edges = []

    for u, neighbors in enumerate(graph):
        for v in neighbors:
            if directed or u < v:
                edges.append((u, v))

    return edges
~~~

Hàm này giả định đồ thị vô hướng không có self-loop hoặc đã quy định cách xử lý self-loop riêng. Với multigraph, lọc bằng u < v vẫn giữ các entry song song nếu chúng xuất hiện đúng hai phía; cần giữ ID cạnh để ghép đúng bản sao.

### 13.2. Edge list sang adjacency matrix

~~~python
def edge_list_to_matrix(n, edges, directed=False):
    matrix = [[False] * n for _ in range(n)]

    for u, v in edges:
        matrix[u][v] = True
        if not directed:
            matrix[v][u] = True

    return matrix
~~~

Chi phí xây ma trận là O(V² + E) vì phải cấp phát V² ô, dù số cạnh ít.

### 13.3. Adjacency matrix sang edge list

~~~python
def matrix_to_edges(matrix, directed=False):
    n = len(matrix)
    edges = []

    for u in range(n):
        start = 0 if directed else u + 1

        for v in range(start, n):
            if matrix[u][v]:
                edges.append((u, v))

    return edges
~~~

Với đồ thị vô hướng đơn không self-loop, bắt đầu v từ u+1 để mỗi cạnh chỉ xuất hiện một lần. Nếu cần giữ self-loop, phải xử lý đường chéo riêng.

## 14. Ví dụ quyết định: cùng V, E nhưng workload khác nhau

Giả sử hai đồ thị đều có V = 2.000 và E = 100.000.

**Ứng dụng A** chạy BFS/DFS hàng nghìn lần, thường chỉ cần duyệt các láng giềng thực sự. Adjacency list hoặc CSR có lợi vì mỗi lần duyệt xem khoảng O(V+E) entry.

**Ứng dụng B** liên tục hỏi hàng triệu lần liệu u có nối trực tiếp với v không, và V đủ nhỏ để ma trận vừa bộ nhớ. Adjacency matrix có thể hợp lý vì mỗi câu trả lời đọc một ô O(1). Nếu dùng list thuần, mỗi truy vấn có thể quét tới deg(u) entry.

**Ứng dụng C** cần sắp xếp tất cả cạnh theo trọng số một lần. Edge list tự nhiên hơn vì không cần xây adjacency structure chỉ để duyệt từng cạnh.

Cùng một cặp (V,E) chưa đủ quyết định biểu diễn. Workload mới là yếu tố phân biệt.

## 15. Những lỗi thường gặp

**Lỗi 1 — Gọi mọi đồ thị có ít cạnh là sparse mà không xét V.** Cần so E với số cặp đỉnh tối đa, không chỉ nhìn E tuyệt đối.

**Lỗi 2 — Nghĩ đồ thị dày bắt buộc phải dùng ma trận.** Ma trận có lợi cho membership và truy cập cặp; adjacency list vẫn có thể phù hợp nếu workload chủ yếu duyệt láng giềng hoặc bộ nhớ bị giới hạn.

**Lỗi 3 — Dùng ma trận cho đồ thị rất thưa với V lớn.** Bộ nhớ O(V²) có thể áp đảo dù chỉ có ít cạnh.

**Lỗi 4 — Nghĩ adjacency list kiểm tra cạnh luôn O(1).** List thuần cần O(deg(u)); chỉ set/dictionary mới cho O(1) kỳ vọng.

**Lỗi 5 — Quên lưu cạnh vô hướng ở cả hai đầu.** Điều này làm mất tính đối xứng khi duyệt.

**Lỗi 6 — Dùng 0 làm sentinel cho ma trận trọng số.** Cạnh trọng số 0 là hợp lệ trong nhiều bài toán.

**Lỗi 7 — Nghĩ edge list thích hợp cho BFS/DFS trực tiếp.** Quét toàn bộ E cạnh cho mỗi đỉnh có thể làm chi phí lên tới O(VE); hãy xây adjacency index.

**Lỗi 8 — Coi CSR là cấu trúc cập nhật động.** CSR tối ưu dữ liệu tĩnh; thêm/xóa cạnh thường cần xây lại hoặc dùng cấu trúc khác.

**Lỗi 9 — Dùng ma trận đơn cho multigraph mà không định nghĩa cách gộp.** Nhiều cạnh song song có thể bị ghi đè hoặc mất ID.

**Lỗi 10 — Nhầm out-degree với in-degree trong đồ thị có hướng.** Adjacency list thông thường lưu outgoing neighbors; muốn truy vấn incoming neighbors cần reverse index.

**Lỗi 11 — Cho rằng O(V²) luôn quá chậm.** Với đồ thị dày, E = Θ(V²), quét ma trận có thể cùng bậc với việc xét toàn bộ cạnh.

**Lỗi 12 — Chỉ dựa vào Big-O mà bỏ qua footprint thực tế.** Python list, set, NumPy array và bitset có overhead khác nhau.

**Lỗi 13 — Không xác định quy ước self-loop và cạnh song song.** Điều này có thể làm sai degree, số cạnh và kết quả thuật toán.

**Lỗi 14 — Không kiểm thử đồ thị rỗng hoặc đỉnh cô lập.** Adjacency list vẫn cần một danh sách rỗng cho mỗi đỉnh; ma trận vẫn cấp V² ô.

## 16. Bài tập vận dụng có đáp án

Dùng đồ thị vô hướng đơn:

~~~text
V = {0, 1, 2, 3}
E = {(0,1), (0,2), (1,3), (2,3)}
~~~

### Bài 1 — Số cạnh tối đa

Đồ thị vô hướng đơn có 4 đỉnh tối đa bao nhiêu cạnh?

**Đáp án:** 4 × 3 / 2 = 6 cạnh.

### Bài 2 — Mật độ

Đồ thị trên có mật độ bao nhiêu?

**Đáp án:** 4/6 = 2/3.

### Bài 3 — Danh sách kề

Danh sách láng giềng của đỉnh 2 là gì?

**Đáp án:** [0, 3].

### Bài 4 — Ma trận đối xứng

Trong ma trận kề của đồ thị vô hướng, nếu matrix[0][1] là True thì matrix[1][0] phải là gì?

**Đáp án:** True.

### Bài 5 — Bộ nhớ adjacency list

Với đồ thị vô hướng có E cạnh không phải self-loop, adjacency list lưu khoảng bao nhiêu adjacency entries?

**Đáp án:** 2E entry, vì mỗi cạnh xuất hiện ở danh sách của cả hai đầu.

### Bài 6 — Bộ nhớ ma trận

Nếu V = 10.000, ma trận kề có bao nhiêu ô?

**Đáp án:** 100.000.000 ô.

### Bài 7 — Kiểm tra cạnh

Cấu trúc nào kiểm tra cạnh u-v trong O(1) theo mô hình cơ bản?

**Đáp án:** Adjacency matrix.

### Bài 8 — Duyệt láng giềng

Nếu đỉnh u có bậc 4 trong adjacency list, cần duyệt bao nhiêu entry để liệt kê láng giềng của u?

**Đáp án:** 4 entry, tức O(deg(u)).

### Bài 9 — BFS trên đồ thị thưa

Vì sao adjacency list giúp BFS chạy O(V+E)?

**Đáp án:** Mỗi đỉnh được xử lý hữu hạn lần và mỗi adjacency entry được xét một lần; không phải quét V ô cho từng đỉnh.

### Bài 10 — Edge list và Kruskal

Vì sao edge list là đầu vào tự nhiên cho Kruskal?

**Đáp án:** Kruskal cần sắp xếp toàn bộ cạnh theo trọng số; edge list lưu mỗi cạnh thành một bản ghi độc lập.

### Bài 11 — CSR

Nếu offset[2] = 4 và offset[3] = 6, láng giềng của đỉnh 2 nằm ở đoạn nào của mảng to?

**Đáp án:** to[4:6].

### Bài 12 — Trọng số 0

Một cạnh có trọng số 0. Có nên dùng 0 để biểu diễn “không có cạnh” trong ma trận trọng số không?

**Đáp án:** Không. Dùng None hoặc sentinel ngoài miền trọng số hợp lệ.

### Bài 13 — Đồ thị có hướng

Adjacency list lưu cạnh u → v. Muốn liệt kê các đỉnh có cạnh đi vào u, có thể dùng cùng danh sách đó trực tiếp không?

**Đáp án:** Không. Cần reverse adjacency list hoặc quét cạnh.

### Bài 14 — Chọn biểu diễn

Đồ thị tĩnh rất lớn, thưa, cần chạy BFS nhiều lần. Nên cân nhắc cấu trúc nào?

**Đáp án:** CSR nếu dữ liệu đã ổn định và cần duyệt hiệu năng cao; adjacency list nếu cần tính linh hoạt khi cập nhật.

## 17. Quy trình chọn cách lưu trữ

Trước khi chọn cấu trúc, hãy trả lời:

1. **Kích thước:** Có bao nhiêu đỉnh V và cạnh E? V² có nằm trong giới hạn bộ nhớ không?
2. **Mật độ:** E là O(V), nhỏ hơn nhiều V² hay Θ(V²)?
3. **Loại cạnh:** Đồ thị có hướng hay vô hướng, có trọng số, self-loop hoặc cạnh song song không?
4. **Truy vấn:** Thường kiểm tra một cặp đỉnh hay duyệt toàn bộ láng giềng?
5. **Cập nhật:** Đồ thị tĩnh hay thêm/xóa cạnh liên tục?
6. **Thuật toán:** BFS/DFS, Dijkstra, Prim, Kruskal hay thuật toán mọi cặp?
7. **Bộ nhớ thực tế:** Dùng Python object, mảng số nguyên, NumPy hay bitset?
8. **Định danh cạnh:** Có cần giữ ID hoặc metadata cho từng cạnh song song không?
9. **Thứ tự:** Kết quả duyệt có cần thứ tự láng giềng xác định không?
10. **Chuyển đổi:** Có cần giữ nhiều biểu diễn đồng thời để phục vụ các workload khác nhau không?

Quy tắc thực hành:

- Chọn **adjacency list** cho đồ thị thưa, duyệt láng giềng thường xuyên và cập nhật tương đối linh hoạt.
- Chọn **adjacency matrix** khi V vừa phải, đồ thị dày hoặc kiểm tra cạnh theo cặp là thao tác trọng tâm.
- Chọn **edge list** khi cần lưu/sắp xếp/xử lý toàn bộ cạnh.
- Chọn **CSR** cho đồ thị tĩnh lớn, thưa và cần duyệt lặp với dữ liệu liên tục.
- Cân nhắc **bitset matrix** khi đồ thị dày và phép toán tập láng giềng theo word có ích.

## 18. Tổng kết

Đồ thị thưa có E nhỏ hơn nhiều so với V²; đồ thị dày có E = Θ(V²). Mật độ giúp mô tả mức kết nối, nhưng ngưỡng lựa chọn thực tế còn phụ thuộc số đỉnh, bộ nhớ, loại truy vấn và thuật toán.

Bốn biểu diễn chính có đặc điểm khác nhau:

- **Adjacency list:** O(V+E) bộ nhớ, duyệt láng giềng O(deg(u)); phù hợp đồ thị thưa và cập nhật.
- **Adjacency matrix:** O(V²) bộ nhớ, kiểm tra cạnh O(1); hữu ích cho đồ thị dày và truy vấn theo cặp.
- **Edge list:** O(E) bộ nhớ; thuận tiện khi xử lý hoặc sắp xếp toàn bộ cạnh.
- **CSR:** O(V+E) bộ nhớ với các mảng liên tục; phù hợp đồ thị tĩnh lớn và duyệt hiệu năng cao.

Đừng chọn cấu trúc chỉ vì đồ thị được gọi là sparse hay dense. Hãy xác định thao tác nào chiếm phần lớn thời gian, ước lượng bộ nhớ theo V và E, rồi chọn biểu diễn đáp ứng workload đó. Một biểu diễn đúng phải giữ nguyên ngữ nghĩa cạnh, trọng số, hướng và cạnh song song của bài toán.
