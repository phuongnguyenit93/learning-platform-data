# Biểu diễn nén CSR, CSC và đánh đổi khi cập nhật

Đồ thị thưa có số cạnh nhỏ hơn rất nhiều so với số cặp đỉnh có thể có. Nếu lưu toàn bộ ma trận kề V × V, ta phải dành chỗ cho cả những vị trí không có cạnh. **Compressed Sparse Row (CSR)** và **Compressed Sparse Column (CSC)** lưu chủ yếu các phần tử khác 0 cùng các mốc phân chia hàng hoặc cột, nhờ đó bộ nhớ giảm từ O(V²) xuống O(V+E) khi đồ thị thưa.

CSR và CSC chứa cùng thông tin về một ma trận kề, nhưng sắp xếp dữ liệu theo hai hướng khác nhau. CSR gom các cạnh theo đỉnh nguồn, thuận cho việc duyệt láng giềng đi ra. CSC gom theo đỉnh đích, thuận cho việc duyệt các cạnh đi vào. Đổi lại, cả hai đều tối ưu cho đọc và tính toán theo cấu trúc đã nén; chèn hoặc xóa cạnh tùy ý thường đắt vì các mảng liên tục phải dịch chuyển hoặc được xây dựng lại.

Bài thuộc chương **Biểu diễn đồ thị** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này giải thích cấu trúc ba mảng của CSR/CSC, cách xây dựng và chuyển đổi, truy vấn cạnh, xử lý cạnh trọng số 0 và cạnh song song, cùng đánh đổi giữa truy cập tuần tự và cập nhật động.

## 1. Vì sao cần biểu diễn đồ thị thưa?

Với V đỉnh, ma trận kề có V² ô. Trong đồ thị có hướng, mỗi ô A[u,v] biểu diễn cung từ u tới v; trong đồ thị vô hướng, ma trận đối xứng.

Nếu V = 100.000 nhưng chỉ có E = 400.000 cạnh, ma trận đặc cần khoảng 10¹⁰ ô, trong khi danh sách cạnh hoặc CSR chỉ cần bộ nhớ tỷ lệ với V+E.

**Đồ thị thưa** là đồ thị có E nhỏ so với V². Không có một ngưỡng mật độ cố định cho mọi hệ thống; lựa chọn phụ thuộc kiểu dữ liệu, kích thước chỉ số, chi phí cấp phát và phần cứng.

CSR/CSC là các định dạng lưu ma trận thưa dạng nén. Chúng tránh lưu các ô không có cạnh, đồng thời giữ dữ liệu trong các mảng liên tục nên thường có locality tốt khi duyệt.

## 2. Quy ước ma trận kề dùng trong bài

Để tránh nhầm chiều, bài dùng ma trận A với quy ước:

\[
A[u,v] = \text{trọng số của cung }u\rightarrow v.
\]

- Hàng u chứa các cung đi ra từ u.
- Cột v chứa các cung đi vào v.
- Nếu không có cung u → v, vị trí đó không được lưu.
- Nếu đồ thị không trọng số, có thể bỏ mảng giá trị và chỉ lưu chỉ số đỉnh kề.
- Nếu đồ thị vô hướng, mỗi cạnh không phải khuyên thường được biểu diễn ở cả A[u,v] và A[v,u].

Với quy ước này:

- **CSR** nén theo hàng, nên hàng u là danh sách các đỉnh mà u đi tới.
- **CSC** nén theo cột, nên cột v là danh sách các đỉnh đi vào v.

Một số thư viện gọi chiều ma trận hoặc quy ước nguồn/đích khác nhau. Khi dùng API cụ thể, luôn xác nhận hàng và cột đang biểu diễn hướng nào.

## 3. CSR gồm ba mảng nào?

CSR thường dùng ba mảng:

- **indptr**: mảng con trỏ, có độ dài V+1; xác định đoạn dữ liệu của từng hàng.
- **indices**: chỉ số cột/đỉnh đích của từng phần tử được lưu.
- **data**: giá trị hoặc trọng số tương ứng với từng chỉ số trong indices.

Với hàng u, các phần tử của hàng nằm trong đoạn:

\[
p\in[indptr[u],indptr[u+1]).
\]

Các đỉnh đích là indices[p], còn trọng số là data[p].

Mảng indptr có V+1 phần tử vì cần cả điểm bắt đầu và điểm kết thúc của hàng cuối cùng. Hai giá trị liên tiếp cho biết số phần tử trong hàng:

\[
outdegree(u)=indptr[u+1]-indptr[u]
\]

nếu mỗi cung được lưu một lần trong hàng nguồn và các cung song song được giữ thành các entry riêng.

### 3.1. Ví dụ CSR

Xét đồ thị có hướng với các cung có trọng số:

| Nguồn | Đích | Trọng số |
|---|---|---:|
| 0 | 1 | 4 |
| 0 | 3 | 2 |
| 1 | 2 | 5 |
| 2 | 0 | 7 |
| 2 | 3 | 1 |
| 3 | 2 | 6 |

Ma trận kề:

~~~text
       cột 0  1  2  3
hàng 0       0  4  0  2
hàng 1       0  0  5  0
hàng 2       7  0  0  1
hàng 3       0  0  6  0
~~~

Các hàng có dữ liệu:

~~~text
hàng 0: (1,4), (3,2)
hàng 1: (2,5)
hàng 2: (0,7), (3,1)
hàng 3: (2,6)
~~~

Từ đó:

~~~text
indptr  = [0, 2, 3, 5, 6]
indices = [1, 3, 2, 0, 3, 2]
data    = [4, 2, 5, 7, 1, 6]
~~~

Đọc hàng 2:

- indptr[2] = 3.
- indptr[3] = 5.
- Lấy indices[3:5] = [0, 3].
- Lấy data[3:5] = [7, 1].

Nghĩa là có cung 2 → 0 trọng số 7 và cung 2 → 3 trọng số 1.

### 3.2. Các bất biến CSR

Một CSR hợp lệ cần thỏa:

1. indptr có độ dài V+1.
2. indptr[0] = 0.
3. indptr không giảm.
4. indptr[V] = len(indices).
5. Nếu có data thì len(data) = len(indices).
6. Mọi chỉ số trong indices thuộc [0,V).
7. Hàng u chính xác là đoạn từ indptr[u] tới indptr[u+1].
8. Nếu yêu cầu chỉ số cột đã sắp xếp, indices trong mỗi hàng phải không giảm.
9. Nếu cần đồ thị đơn, không có hai entry cùng đích trong một hàng; nếu cho phép cạnh song song, phải có chính sách multiplicity rõ ràng.

## 4. CSC gồm ba mảng nào?

CSC dùng cùng ý tưởng nhưng gom phần tử theo **cột**:

- **indptr**: mảng con trỏ tới đoạn dữ liệu của từng cột.
- **indices**: chỉ số hàng của mỗi phần tử được lưu.
- **data**: giá trị tương ứng.

Với cột v, các phần tử nằm trong:

\[
p\in[indptr[v],indptr[v+1]).
\]

Vì cột v chứa các cung đi vào v, số phần tử trong cột là indegree(v) nếu mỗi cung được lưu một lần.

### 4.1. Ví dụ CSC của cùng đồ thị

Dùng đúng ma trận ở mục trước, gom theo cột:

~~~text
cột 0: (hàng 2, 7)
cột 1: (hàng 0, 4)
cột 2: (hàng 1, 5), (hàng 3, 6)
cột 3: (hàng 0, 2), (hàng 2, 1)
~~~

Các mảng CSC:

~~~text
indptr  = [0, 1, 2, 4, 6]
indices = [2, 0, 1, 3, 0, 2]
data    = [7, 4, 5, 6, 2, 1]
~~~

Đọc cột 2:

- indptr[2] = 2.
- indptr[3] = 4.
- indices[2:4] = [1, 3].
- data[2:4] = [5, 6].

Nghĩa là có hai cung đi vào đỉnh 2: 1 → 2 trọng số 5 và 3 → 2 trọng số 6.

## 5. So sánh CSR và CSC

| Đặc điểm | CSR | CSC |
| --- | --- | --- |
| Nhóm dữ liệu | Theo hàng | Theo cột |
| Mảng indices | Chỉ số cột | Chỉ số hàng |
| Một đoạn indptr | Các phần tử trong một hàng | Các phần tử trong một cột |
| Đồ thị có hướng | Cạnh đi ra từ một đỉnh | Cạnh đi vào một đỉnh |
| Truy vấn tự nhiên | Duyệt successors/out-neighbors | Duyệt predecessors/in-neighbors |
| Bậc lấy trực tiếp | Out-degree | In-degree |
| Hợp với phép nhân | A × x | Aᵀ × x thường thuận tiện |
| Cập nhật cấu trúc | Tốn kém | Tốn kém tương tự |

CSR không nhanh hơn CSC trong mọi tác vụ. Mỗi định dạng tối ưu cho chiều mà nó gom dữ liệu. Nếu workload cần duyệt cả cạnh đi ra và cạnh đi vào thường xuyên, có thể giữ cả hai định dạng hoặc xây index phụ, đổi lại bộ nhớ tăng.

## 6. Xây CSR từ edge list

Một cách xây CSR trong O(V+E) là đếm số entry mỗi hàng, tính prefix sum để tạo indptr, rồi điền indices và data.

Các bước:

1. Tạo counts[u] bằng số cung có nguồn u.
2. Tính indptr[0] = 0 và indptr[u+1] = indptr[u] + counts[u].
3. Sao chép indptr[0:V] thành con trỏ ghi cursor.
4. Với mỗi cạnh (u,v,w), ghi v và w tại cursor[u], rồi tăng cursor[u].
5. Kết quả mỗi hàng nằm đúng đoạn của nó.

Pseudocode:

~~~text
counts = [0] * V

for (u, v, w) in edges:
    counts[u] += 1

indptr[0] = 0
for u in 0..V-1:
    indptr[u+1] = indptr[u] + counts[u]

cursor = copy(indptr[0:V])

for (u, v, w) in edges:
    p = cursor[u]
    indices[p] = v
    data[p] = w
    cursor[u] += 1
~~~

Thuật toán đi qua edge list một số lần cố định nên O(V+E). Nó giữ được cạnh song song nếu mỗi bản ghi đầu vào được ghi thành một entry riêng. Thứ tự đích trong từng hàng phụ thuộc thứ tự edge list đầu vào; nếu cần binary search theo đích, phải sắp xếp từng hàng sau đó.

### 6.1. Cài đặt Python

~~~python
def build_csr(vertex_count, edges):
    if (
        not isinstance(vertex_count, int)
        or isinstance(vertex_count, bool)
        or vertex_count < 0
    ):
        raise ValueError("vertex_count phải là số nguyên không âm")

    edge_list = list(edges)
    counts = [0] * vertex_count

    for u, v, weight in edge_list:
        if (
            not isinstance(u, int)
            or isinstance(u, bool)
            or not isinstance(v, int)
            or isinstance(v, bool)
        ):
            raise TypeError("vertex ID phải là số nguyên")
        if not (0 <= u < vertex_count and 0 <= v < vertex_count):
            raise IndexError("đỉnh nằm ngoài phạm vi")
        counts[u] += 1

    indptr = [0] * (vertex_count + 1)
    for u in range(vertex_count):
        indptr[u + 1] = indptr[u] + counts[u]

    indices = [0] * len(edge_list)
    data = [None] * len(edge_list)
    cursor = indptr[:-1].copy()

    for u, v, weight in edge_list:
        position = cursor[u]
        indices[position] = v
        data[position] = weight
        cursor[u] += 1

    return indptr, indices, data
~~~

Hàm này xây CSR cho cung có hướng theo quy ước nguồn là hàng. Nó giữ các entry trùng đích như những cung riêng biệt; nó không tự cộng trọng số hoặc loại cạnh trùng.

Nếu vertex_count bằng 0, indptr là [0], indices và data rỗng. Nếu một đỉnh không có cạnh đi ra, hai mốc indptr của hàng đó bằng nhau.

### 6.2. Sắp xếp chỉ số trong từng hàng

Nếu cần binary search hoặc muốn biểu diễn chuẩn hóa, có thể sắp xếp các entry theo đích trong từng hàng:

~~~python
def sort_csr_rows(indptr, indices, data):
    for u in range(len(indptr) - 1):
        start = indptr[u]
        end = indptr[u + 1]

        pairs = sorted(
            zip(indices[start:end], data[start:end]),
            key=lambda item: item[0],
        )

        indices[start:end] = [v for v, _ in pairs]
        data[start:end] = [weight for _, weight in pairs]
~~~

Bước xây CSR bằng đếm và điền là O(V+E). Sắp xếp thêm có chi phí:

\[
O\left(\sum_{u\in V} degree^+(u)\log degree^+(u)\right).
\]

Nếu có cạnh song song, sắp xếp theo đích vẫn có thể để nhiều entry cùng đích; muốn ổn định thứ tự giữa chúng thì cần thêm edge ID làm tiêu chí phụ.

## 7. Xây CSC và chuyển đổi giữa hai định dạng

CSC có thể được xây trực tiếp bằng cách đếm số cung đi vào mỗi đỉnh, sau đó điền theo cột. Cũng có thể xem CSC của A chính là CSR của ma trận chuyển vị Aᵀ.

Với mỗi cung u → v trong A, khi tạo CSR cho Aᵀ, ta thêm cung v → u với cùng giá trị. Khi đó hàng v của Aᵀ tương ứng cột v của A.

~~~python
def csr_to_csc(vertex_count, indptr, indices, data):
    transposed_edges = []

    for u in range(vertex_count):
        for p in range(indptr[u], indptr[u + 1]):
            v = indices[p]
            transposed_edges.append((v, u, data[p]))

    # CSR của A^T có cấu trúc chính là CSC của A.
    return build_csr(vertex_count, transposed_edges)
~~~

Việc chuyển đổi duyệt V hàng và E entry, sau đó xây định dạng đích, nên O(V+E) nếu không sắp xếp thêm. Kết quả CSC có cùng edge values và multiplicity với CSR ban đầu.

### 7.1. Không nhầm chuyển vị với đảo ngược dữ liệu tùy tiện

Đối với đồ thị có hướng, chuyển CSR sang CSC không xóa cạnh và cũng không đảo nghĩa đồ thị. Nó đổi cách nhóm cùng một ma trận A. Chỉ khi xây CSR của Aᵀ mới đổi mỗi cung u → v thành v → u.

CSC của A là cách lưu theo cột của A; về cấu trúc mảng, nó tương đương CSR của Aᵀ.

## 8. Truy vấn trên CSR và CSC

### 8.1. Duyệt các cạnh đi ra

Với CSR, tất cả cạnh đi ra từ u nằm liên tục:

~~~python
def outgoing_edges(u, indptr, indices, data):
    for p in range(indptr[u], indptr[u + 1]):
        yield indices[p], data[p]
~~~

Chi phí là O(outdegree(u)) vì chỉ duyệt đúng đoạn của hàng u.

### 8.2. Duyệt các cạnh đi vào

Với CSC, tất cả cạnh đi vào v nằm liên tục:

~~~python
def incoming_edges(v, indptr, indices, data):
    for p in range(indptr[v], indptr[v + 1]):
        yield indices[p], data[p]
~~~

Chi phí là O(indegree(v)).

### 8.3. Kiểm tra một cạnh có tồn tại không?

Nếu chỉ cần kiểm tra u → v:

- CSR chưa sắp xếp: quét hàng u, O(outdegree(u)).
- CSR đã sắp xếp theo đích: binary search, O(log outdegree(u)).
- CSC chưa sắp xếp: quét cột v để tìm nguồn u.
- Ma trận kề đặc: đọc A[u,v] trong O(1), nhưng tốn O(V²) bộ nhớ.

Nếu có cạnh song song, câu hỏi “có cạnh không?” khác với “có bao nhiêu cạnh?” và “cạnh nào?”. Binary search có thể tìm một entry; muốn lấy tất cả entry trùng đích, cần xác định cả đoạn bằng nhau hoặc dùng edge ID/index phụ.

### 8.4. Đếm bậc

Với CSR của đồ thị có hướng, outdegree(u) là indptr[u+1] - indptr[u] nếu mỗi cung được lưu một entry.

Với CSC, indegree(v) là indptr[v+1] - indptr[v].

Với đồ thị vô hướng, nếu lưu mỗi cạnh không phải khuyên ở cả hai chiều, mỗi hàng chứa các incidence đi ra từ đỉnh. Khuyên cần một quy ước nhất quán: lưu hai incidence tại cùng hàng để degree bằng độ dài hàng, hoặc lưu một entry đường chéo và cộng thêm một khi tính degree chuẩn. Không được trộn hai quy ước.

## 9. Cạnh song song, khuyên và giá trị trọng số 0

CSR/CSC là định dạng ma trận thưa, nên cách diễn giải entry trùng tọa độ cần được quyết định rõ.

### 9.1. Cạnh song song

Có hai cung u → v có thể được lưu theo hai cách:

- **Giữ từng cạnh:** hai entry có cùng chỉ số v trong hàng u, mỗi entry giữ trọng số hoặc edge ID riêng.
- **Gộp thành một tọa độ ma trận:** cộng, lấy min/max hoặc áp dụng phép tổng hợp phù hợp với bài toán.

Nếu cần xóa đúng một cạnh hoặc phân biệt từng tuyến, phải giữ từng cạnh bằng edge ID hoặc edge record. Nhiều thư viện sparse matrix cho phép duplicate indices tạm thời nhưng có thể coalesce chúng trong một số phép toán; phải đọc semantics của thư viện trước khi dựa vào duplicate entry.

### 9.2. Khuyên

Với cung có hướng u → u, CSR lưu một entry có chỉ số cột u trong hàng u; CSC lưu entry tương ứng trong cột u.

Với đồ thị vô hướng, khuyên có hai đầu mút trùng nhau. Nếu mô hình lưu adjacency incidence hai lần để degree chuẩn đóng góp 2, cần hai entry hoặc một metadata riêng. Nếu dùng ma trận kề, một ô đường chéo thường biểu diễn một khuyên, nhưng khi tính degree phải tính khuyên hai lần.

### 9.3. Cạnh trọng số 0

Không được mặc định data[p] = 0 có nghĩa là không có cạnh. Một cạnh hợp lệ có thể có trọng số 0. Trong CSR/CSC, sự hiện diện của cạnh được xác định bởi vị trí trong indices và indptr, không phải bởi giá trị data.

Một số thư viện sparse có thao tác loại bỏ explicit zeros. Nếu zero-weight edge có ý nghĩa, không gọi thao tác đó một cách mù quáng; có thể giữ edge list/edge ID riêng hoặc dùng cấu trúc phân biệt presence với value.

## 10. Thuật toán nào hợp với CSR, thuật toán nào hợp CSC?

### 10.1. CSR cho duyệt từ đỉnh nguồn

CSR thuận lợi khi thuật toán thường xuyên hỏi “từ u đi tới đâu?”:

- BFS/DFS theo cạnh đi ra.
- Dijkstra với adjacency theo nguồn.
- PageRank dạng push, phát đóng góp từ u tới các đích.
- Tính tổng trọng số hoặc số láng giềng đi ra của mỗi đỉnh.
- Nhân ma trận A × x theo từng hàng.

Khi duyệt BFS/DFS, mỗi hàng được quét đúng một lần khi đỉnh được xử lý; tổng số entry được duyệt là O(E), nên tổng thời gian O(V+E) với adjacency CSR.

### 10.2. CSC cho truy vấn cạnh đi vào

CSC thuận lợi khi thuật toán cần biết “ai trỏ tới v?”:

- Duyệt predecessors của một đỉnh.
- Tìm cạnh đi vào trong đồ thị có hướng.
- Thuật toán dạng pull, mỗi đỉnh thu thập đóng góp từ các nguồn.
- Nhân Aᵀ × x hoặc các phép tính theo cột.
- Duyệt đồ thị ngược mà không cần xây thêm adjacency list.

Nếu chỉ có CSR, tìm tất cả cạnh đi vào v có thể phải quét toàn bộ E cạnh. CSC biến thao tác đó thành O(indegree(v)).

### 10.3. Giữ cả CSR và CSC

Nếu workload cần duyệt cả chiều đi ra và đi vào thường xuyên, có thể giữ cả hai. Khi đó:

- Bộ nhớ tăng gần gấp đôi phần indices/data.
- Mỗi cập nhật cấu trúc phải cập nhật cả hai bản.
- Dễ phát sinh bất nhất nếu chỉ một định dạng được sửa.
- Cần edge ID chung để đối chiếu cạnh giữa hai bản.

Một lựa chọn khác là giữ CSR làm nguồn chuẩn và xây CSC theo lô khi cần truy vấn ngược.

## 11. Cập nhật dữ liệu: nơi CSR/CSC phải đánh đổi

CSR và CSC rất hiệu quả khi cấu trúc ít thay đổi. Nhưng chèn/xóa cạnh tùy ý khó vì dữ liệu của các hàng/cột được đóng gói liên tục.

### 11.1. Thay đổi trọng số của cạnh đã tồn tại

Nếu đã biết chính xác vị trí p trong data, cập nhật data[p] = new_weight là O(1).

Nếu chỉ biết u và v:

- Hàng CSR của u có thể phải quét O(outdegree(u)).
- Nếu indices trong hàng đã sắp xếp, binary search tìm vị trí trong O(log outdegree(u)).
- Nếu có cạnh song song, cần edge ID hoặc chính sách chọn đúng entry.
- CSC tương tự nhưng tìm trong cột v.

Cập nhật giá trị không đổi cấu trúc nếu cạnh vẫn tồn tại.

### 11.2. Chèn một cạnh mới

Giả sử muốn thêm u → v vào CSR:

- Entry mới phải nằm trong đoạn hàng u.
- Chèn vào mảng indices và data có thể phải dịch chuyển các entry phía sau.
- Các mốc indptr của các hàng tiếp theo phải tăng.
- Nếu mảng là vùng nhớ cố định như NumPy array, thường phải cấp phát mảng mới hoặc rebuild.

Với mảng liên tục, một lần chèn có thể tốn O(E+V) trong trường hợp xấu. Nếu luôn append ở cuối, vẫn không tự động đúng CSR vì entry mới có thể thuộc hàng ở giữa; phải duy trì vùng riêng hoặc rebuild.

CSC có vấn đề đối xứng: cạnh mới phải được chèn vào cột v và làm thay đổi mốc các cột sau.

### 11.3. Xóa một cạnh

Xóa entry ở giữa mảng cần dồn các entry phía sau để không có khoảng trống và cập nhật indptr. Chi phí worst-case O(E+V).

Nếu dùng tombstone hoặc đánh dấu cạnh đã xóa, có thể tránh dịch chuyển ngay nhưng truy vấn phải bỏ qua entry chết; bộ nhớ sẽ chứa rác cho tới khi compact/rebuild.

Nếu có cạnh song song, xóa theo cặp (u,v) chưa đủ để xác định cạnh nào. Cần edge ID hoặc semantics xóa tất cả cạnh cùng cặp đầu mút.

### 11.4. Cập nhật theo lô

Nếu có nhiều cạnh mới/xóa cùng lúc, thường tốt hơn khi:

1. Thu thập delta edges.
2. Áp dụng chính sách duplicate/delete theo edge ID.
3. Xây lại CSR/CSC một lần.
4. Hoán đổi sang phiên bản mới sau khi hoàn tất.

Rebuild từ edge list mất O(V+E) sau khi dữ liệu đã được chuẩn bị; nếu cần sort từng hàng, cộng thêm chi phí sắp xếp. Một batch lớn thường hiệu quả hơn nhiều lần chèn/xóa riêng lẻ làm dịch chuyển mảng lặp đi lặp lại.

## 12. Các cấu trúc hỗ trợ cập nhật động

Nếu đồ thị thay đổi liên tục, có thể dùng cấu trúc khác cho giai đoạn cập nhật rồi chuyển sang CSR/CSC cho giai đoạn đọc/tính toán.

### 12.1. Adjacency list động

Danh sách kề dùng vector/list cho mỗi đỉnh cho phép append cạnh tương đối thuận tiện. Xóa theo edge ID vẫn cần tìm entry hoặc dùng index phụ; xóa khỏi mảng có thể dịch chuyển phần tử trong hàng.

Ưu điểm là chỉ sửa hàng/cột liên quan, không phải dồn toàn bộ E cạnh. Nhược điểm là nhiều object/list nhỏ, locality và overhead bộ nhớ có thể kém hơn CSR.

### 12.2. COO hoặc edge list

Coordinate format (COO) lưu mỗi entry bằng bộ ba (row, column, value). Nó tiện cho việc thu thập cạnh mới và nối các batch. Để tính toán lặp lại hiệu quả, có thể sort/coalesce rồi chuyển sang CSR hoặc CSC.

COO không tối ưu cho duyệt toàn bộ hàng của một đỉnh nếu chưa có index phụ.

### 12.3. LIL và DOK

Một số thư viện sparse cung cấp:

- **LIL (List of Lists):** mỗi hàng là một danh sách entry; thuận tiện hơn cho chỉnh sửa theo hàng.
- **DOK (Dictionary of Keys):** map tọa độ (u,v) tới giá trị; thuận tiện cho tra cứu/cập nhật một tọa độ, nhưng không tự giữ nhiều cạnh cùng tọa độ nếu key chỉ là (u,v).

Các định dạng này thường phù hợp giai đoạn xây dựng/cập nhật. Khi cấu trúc ổn định, chuyển sang CSR/CSC để tính toán.

### 12.4. Delta + base CSR

Một thiết kế lai:

- Base CSR là snapshot lớn, ít thay đổi.
- Delta adjacency lưu cạnh mới kể từ lần compact gần nhất.
- Tombstone hoặc tập edge ID lưu cạnh đã xóa.
- Truy vấn kết hợp base với delta rồi loại tombstone.
- Định kỳ compact bằng cách áp dụng delta vào base và xây CSR mới.

Cách này tránh rebuild sau từng cập nhật nhưng làm truy vấn phức tạp hơn và cần quản lý trùng lặp giữa base/delta.

## 13. Bộ nhớ và locality

Với CSR có V đỉnh và E entry:

- indptr có V+1 chỉ số.
- indices có E chỉ số.
- data có E giá trị nếu có trọng số.
- Bộ nhớ xấp xỉ O(V+E).

Nếu chỉ số dùng 32 bit và trọng số dùng 64 bit, phần indices và data chiếm khoảng 12E byte, cộng khoảng 4(V+1) byte cho indptr, chưa tính object/header và alignment. Nếu V hoặc E vượt giới hạn 32 bit, cần kiểu chỉ số rộng hơn.

CSC có cùng bậc bộ nhớ. Giữ cả hai có thể gần gấp đôi chi phí lưu cạnh.

### 13.1. Locality và cache

Trong CSR, hàng của một đỉnh nằm liên tục trong bộ nhớ. Thuật toán quét các láng giềng đọc tuần tự, giảm pointer chasing so với cấu trúc nhiều object/list rời rạc.

CSR đặc biệt phù hợp với:
- Lặp qua mọi cạnh.
- Tính toán tuyến tính trên hàng.
- Batch processing và sparse matrix-vector multiplication.
- Đồ thị lớn cần giảm overhead mỗi cạnh.

CSC có locality tương tự khi quét cột. Đổi lại, chèn/xóa trong vùng liên tục đắt hơn cấu trúc động.

### 13.2. CSR không phải lúc nào cũng nhỏ hơn adjacency list

CSR thường tiết kiệm overhead vì dùng mảng đặc và ít object. Nhưng nếu đồ thị cực nhỏ, ma trận đặc có thể đơn giản và nhanh hơn; nếu mỗi đỉnh có rất ít cạnh và runtime có cấu trúc vector tối ưu, khác biệt bộ nhớ phụ thuộc cách cài đặt. Không nên chọn chỉ theo tên định dạng; hãy so sánh kích thước thực tế và workload.

## 14. Kiểm tra bất biến CSR/CSC

Validator CSR cần kiểm tra:

1. indptr có V+1 phần tử.
2. indptr bắt đầu từ 0 và không giảm.
3. indptr[-1] bằng số entry.
4. indices nằm trong miền đỉnh.
5. data có cùng số entry nếu tồn tại.
6. Các hàng được phân đoạn đúng.
7. Nếu yêu cầu sorted indices, mỗi hàng không giảm.
8. Nếu đồ thị đơn, duplicate destination trong một hàng bị từ chối.
9. Nếu đồ thị vô hướng, các entry đối xứng phải khớp theo chính sách trọng số/multiplicity.

Ví dụ validator cơ bản:

~~~python
def validate_csr(vertex_count, indptr, indices, data=None,
                 require_sorted=False):
    if len(indptr) != vertex_count + 1:
        return False

    if not indptr or indptr[0] != 0:
        return False

    if indptr[-1] != len(indices):
        return False

    if data is not None and len(data) != len(indices):
        return False

    previous = 0
    for pointer in indptr:
        if not isinstance(pointer, int) or isinstance(pointer, bool):
            return False
        if pointer < previous:
            return False
        previous = pointer

    if previous != len(indices):
        return False

    for index in indices:
        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or not 0 <= index < vertex_count
        ):
            return False

    if require_sorted:
        for row in range(vertex_count):
            start = indptr[row]
            end = indptr[row + 1]
            for p in range(start + 1, end):
                if indices[p - 1] > indices[p]:
                    return False

    return True
~~~

Validator CSC có cùng kiểm tra cấu trúc mảng; khác biệt là indices là chỉ số hàng thay vì chỉ số cột. Nếu cần bảo đảm đồ thị vô hướng, phải kiểm tra thêm tính đối xứng giữa các cặp (u,v) và (v,u), đồng thời xác định rõ cách xử lý khuyên và cạnh song song.

## 15. Kiểm thử CSR và CSC với mô hình tham chiếu

Một edge list đơn giản có thể làm nguồn tham chiếu. Sau khi xây CSR:

- Mỗi hàng CSR phải chứa đúng các cung có nguồn tương ứng.
- Tổng số entry phải bằng số cung đầu vào nếu giữ từng cạnh.
- Tổng độ dài các hàng bằng E.
- Chuyển CSR sang CSC rồi duyệt theo cột phải thu lại cùng tập cung và trọng số.
- Với đồ thị có hướng, tổng out-degree bằng E và tổng in-degree bằng E.

Ví dụ:

~~~python
edges = [
    (0, 1, 4),
    (0, 3, 2),
    (1, 2, 5),
    (2, 0, 7),
    (2, 3, 1),
    (3, 2, 6),
]

indptr, indices, data = build_csr(4, edges)
assert validate_csr(4, indptr, indices, data)

csc_ptr, csc_rows, csc_data = csr_to_csc(
    4, indptr, indices, data
)
assert validate_csr(4, csc_ptr, csc_rows, csc_data)

assert indptr == [0, 2, 3, 5, 6]
assert indices == [1, 3, 2, 0, 3, 2]
assert data == [4, 2, 5, 7, 1, 6]

assert csc_ptr == [0, 1, 2, 4, 6]
assert csc_rows == [2, 0, 1, 3, 0, 2]
assert csc_data == [7, 4, 5, 6, 2, 1]
~~~

Nếu có cạnh song song, kiểm thử phải so sánh multiplicity hoặc edge ID, không chuyển mọi hàng thành set rồi so sánh vì set sẽ làm mất duplicate.

### 15.1. Các trường hợp biên

- Đồ thị rỗng V=0, E=0.
- Có đỉnh cô lập, hàng/cột có độ dài 0.
- Chỉ một đỉnh và không có cạnh.
- Một khuyên.
- Nhiều cạnh song song.
- Cạnh có trọng số 0.
- Trọng số âm nếu thuật toán phía trên cho phép.
- Chỉ có cạnh đi ra hoặc chỉ có cạnh đi vào tại một đỉnh.
- Chỉ số đỉnh ở biên 0 và V-1.
- Hàng/cột rỗng ở đầu, giữa và cuối indptr.

## 16. Chọn CSR, CSC hay cấu trúc động?

| Workload | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Đồ thị ổn định, duyệt cạnh đi ra nhiều | CSR | Mỗi hàng liên tục |
| Đồ thị ổn định, truy vấn cạnh đi vào nhiều | CSC | Mỗi cột liên tục |
| Cần cả hai chiều thường xuyên | CSR + CSC | Tránh quét toàn bộ cạnh để tìm chiều ngược |
| Cập nhật cạnh liên tục | Adjacency list/LIL/DOK hoặc delta | Chỉ sửa vùng liên quan |
| Xây dữ liệu theo batch | COO/edge list, sau đó CSR/CSC | Dễ thu thập rồi nén |
| Ma trận rất dày | Dense adjacency matrix | Truy cập O(1), có thể hiệu quả hơn |
| Cần giữ edge ID và nhiều cạnh song song | Edge list + CSR/CSC có edge ID phụ | Phân biệt từng cạnh |
| Nhân A × x nhiều lần | CSR | Duyệt theo hàng |
| Nhân Aᵀ × x nhiều lần | CSC hoặc CSR của Aᵀ | Duyệt theo cột của A |

Một hệ thống thực tế có thể dùng nhiều representation ở các giai đoạn khác nhau: cập nhật bằng adjacency list hoặc COO, sau đó đóng băng thành CSR/CSC để phân tích.

## 17. Những lỗi thường gặp

1. **Nhầm CSR và CSC.** CSR gom theo hàng, CSC gom theo cột.
2. **Đọc indices như chỉ số đỉnh nguồn trong CSR.** Với ma trận A[u,v], indices trong hàng u là đỉnh đích v.
3. **Tạo indptr chỉ dài V.** Cần V+1 mốc để biểu diễn cả điểm kết thúc.
4. **Quên mốc cuối indptr[V] bằng E.** Dữ liệu cuối có thể bị bỏ sót hoặc vượt đoạn.
5. **Coi data bằng 0 là không có cạnh.** Một cạnh trọng số 0 vẫn có thể là entry hợp lệ.
6. **Dùng set khi cần giữ cạnh song song.** Duplicate destination bị gộp.
7. **Giả định mọi thư viện giữ duplicate indices qua mọi phép toán.** Một số thao tác sẽ coalesce hoặc chuẩn hóa chúng.
8. **Dùng CSR cho truy vấn incoming thường xuyên.** Có thể phải quét toàn bộ E cạnh nếu không có CSC.
9. **Chèn giữa mảng mà quên cập nhật các indptr phía sau.** Phân đoạn hàng sẽ sai.
10. **Xóa một entry nhưng không dồn dữ liệu hoặc cập nhật indptr.** Các hàng tiếp theo đọc sai vùng.
11. **Giữ cả CSR và CSC nhưng chỉ cập nhật một bản.** Hai representation mất đồng bộ.
12. **Cho rằng chuyển CSR sang CSC là đảo hướng đồ thị.** CSC của A vẫn biểu diễn A; CSR của Aᵀ mới biểu diễn ma trận chuyển vị.
13. **Quên quy ước khuyên trong đồ thị vô hướng.** Có thể làm bậc bị thiếu hoặc bị đếm gấp đôi.
14. **Dùng binary search khi indices chưa sắp xếp.** Kết quả không đáng tin cậy.
15. **Bỏ qua chi phí sort khi báo thời gian xây dựng.** Counting/prefix/fill là O(V+E), sort từng hàng cần chi phí thêm.

## 18. Bài tập tự luyện và gợi ý

**Bài 1.** Với CSR của đồ thị có 5 đỉnh, indptr = [0, 2, 2, 4, 5, 5]. Mỗi đỉnh có bao nhiêu cạnh đi ra?

*Gợi ý:* Lấy hiệu hai mốc liên tiếp: 2, 0, 2, 1, 0.

**Bài 2.** Vì sao indptr cần V+1 phần tử thay vì V?

*Gợi ý:* Mỗi hàng cần điểm bắt đầu và điểm kết thúc; mốc cuối cùng xác định điểm kết thúc của hàng cuối.

**Bài 3.** Với quy ước A[u,v] là cung u → v, indices trong hàng u của CSR biểu diễn gì?

*Gợi ý:* Các đỉnh đích v của cung đi ra từ u.

**Bài 4.** CSC thuận lợi cho thao tác nào mà CSR không thuận lợi trực tiếp?

*Gợi ý:* Liệt kê các nguồn có cung đi vào một đỉnh v.

**Bài 5.** Chuyển CSR của A sang CSC của A có cần đảo hướng từng cạnh không?

*Gợi ý:* Không. Về cấu trúc, đó là CSR của Aᵀ nhưng dùng để lưu theo cột của A; chỉ xây CSR của Aᵀ mới đổi nguồn/đích trong ma trận.

**Bài 6.** Một cạnh u → v có trọng số 0 có được lưu trong CSR không?

*Gợi ý:* Có. Sự tồn tại được xác định bởi entry trong indices/indptr, không phải data khác 0.

**Bài 7.** Một hàng CSR đã sắp xếp có 20 láng giềng. Tìm một đích cụ thể bằng binary search tốn bao nhiêu theo bậc tăng trưởng?

*Gợi ý:* O(log 20), tổng quát O(log outdegree(u)).

**Bài 8.** Vì sao chèn một cạnh vào giữa CSR có thể tốn O(E+V)?

*Gợi ý:* Mảng liên tục phải dịch chuyển entry phía sau và cập nhật các mốc indptr của những hàng sau.

**Bài 9.** Một ứng dụng vừa chạy BFS theo cạnh đi ra vừa thường xuyên tìm tất cả predecessor. Nên giữ cấu trúc nào?

*Gợi ý:* CSR cho BFS/outgoing và CSC cho incoming; cân nhắc bộ nhớ tăng và đồng bộ cập nhật.

**Bài 10.** Nếu CSR chứa hai entry cùng đích trong một hàng, có thể kết luận dữ liệu sai không?

*Gợi ý:* Không nhất thiết. Có thể đó là cạnh song song được giữ riêng; cần biết semantics duplicate của graph và thư viện.

## 19. Ghi nhớ trọng tâm

- CSR và CSC là định dạng lưu trữ ma trận thưa bằng các mảng liên tục, giúp tránh lưu V² ô của ma trận đặc.
- CSR gồm **indptr, indices, data**; indptr chia dữ liệu thành các hàng.
- CSC cũng có ba mảng nhưng indptr chia dữ liệu thành các cột.
- Với A[u,v] biểu diễn u → v, CSR thuận cho outgoing và CSC thuận cho incoming.
- indptr có V+1 phần tử, bắt đầu từ 0 và kết thúc ở E; đoạn của hàng/cột i là [indptr[i], indptr[i+1]).
- Xây CSR/CSC bằng đếm, prefix sum và điền mảng mất O(V+E); sắp xếp từng hàng/cột cần chi phí bổ sung.
- CSR của Aᵀ có cấu trúc tương ứng CSC của A; chuyển định dạng không đồng nghĩa đổi hướng dữ liệu.
- Cạnh song song cần chính sách giữ duplicate hoặc coalesce rõ ràng; cạnh trọng số 0 vẫn là entry nếu indices lưu nó.
- Cập nhật giá trị đã biết vị trí có thể O(1), nhưng chèn/xóa cấu trúc tùy ý thường cần dịch chuyển hoặc rebuild O(V+E).
- CSR phù hợp đọc theo hàng, CSC phù hợp đọc theo cột; nếu cần cả hai chiều có thể giữ cả hai với chi phí bộ nhớ và đồng bộ.
- Khi cập nhật liên tục, cân nhắc adjacency list, COO, LIL, DOK hoặc delta + base CSR rồi compact theo lô.
- Validator phải kiểm tra độ dài indptr, tính đơn điệu, mốc cuối, miền indices, data và các quy ước cạnh của đồ thị.

Hãy chọn CSR khi phần lớn công việc là đọc và duyệt cạnh đi ra theo từng đỉnh; chọn CSC khi cần đọc các cạnh đi vào theo từng đỉnh. Nếu cấu trúc cạnh thay đổi liên tục, dùng representation thuận cập nhật trong giai đoạn biến động rồi nén lại thành CSR/CSC khi cần quét và tính toán.
