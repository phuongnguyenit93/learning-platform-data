# Danh sách kề và chi phí theo số đỉnh, số cạnh

## 1. Vì sao cần một cách biểu diễn đồ thị?

Một đồ thị gồm tập đỉnh và tập cạnh. Đỉnh biểu diễn đối tượng; cạnh biểu diễn quan hệ hoặc kết nối giữa các đối tượng. Ví dụ:

- Mạng xã hội: đỉnh là tài khoản, cạnh là quan hệ bạn bè hoặc theo dõi.
- Bản đồ: đỉnh là giao lộ, cạnh là đoạn đường.
- Mạng máy tính: đỉnh là thiết bị, cạnh là liên kết truyền dữ liệu.
- Lịch học: đỉnh là môn học, cạnh có hướng biểu diễn môn tiên quyết.

Cùng một đồ thị có thể được lưu theo nhiều cách. Cách biểu diễn ảnh hưởng trực tiếp tới:

- Bộ nhớ cần dùng.
- Chi phí kiểm tra một cạnh có tồn tại hay không.
- Chi phí duyệt hàng xóm của một đỉnh.
- Chi phí thêm/xóa đỉnh và cạnh.
- Hiệu quả của BFS, DFS và các thuật toán đồ thị khác.

Bài này tập trung vào **danh sách kề (adjacency list)** và phân tích chi phí theo:

- V: số đỉnh (vertices).
- E: số cạnh (edges).

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Biểu diễn đồ thị** này giúp lựa chọn danh sách kề dựa trên số đỉnh, số cạnh và loại truy vấn của ứng dụng.

Sau bài học, bạn có thể:

1. Mô tả danh sách kề và cách lưu hàng xóm của từng đỉnh.
2. Phân biệt biểu diễn đồ thị có hướng, vô hướng và có trọng số.
3. Tính số phần tử lưu trong danh sách kề theo V và E.
4. Phân tích chi phí thêm, xóa, tìm cạnh và lấy bậc đỉnh.
5. Giải thích vì sao BFS/DFS trên danh sách kề có chi phí O(V+E).
6. Cài đặt adjacency list bằng list và dictionary trong Python.
7. Chọn danh sách kề hoặc ma trận kề theo mật độ đồ thị và workload.

## 2. Ký hiệu V và E

Trước khi phân tích, cần xác định rõ:

- **V** là số đỉnh trong đồ thị.
- **E** là số cạnh trong đồ thị.
- **deg(v)** là bậc của đỉnh v trong đồ thị vô hướng.
- **outdeg(v)** là số cạnh đi ra khỏi v trong đồ thị có hướng.
- **indeg(v)** là số cạnh đi vào v trong đồ thị có hướng.

Ví dụ:

~~~text
      1
     / \
    0---2
        |
        3

V = {0,1,2,3}
E = {(0,1),(1,2),(2,0),(2,3)}

V = 4, E = 4
~~~

Và E cần được hiểu theo loại đồ thị:

- Đồ thị vô hướng: cạnh {u,v} không phân biệt chiều.
- Đồ thị có hướng: cung (u,v) khác với (v,u).
- Đồ thị đa cạnh: có thể có nhiều cạnh giữa cùng một cặp đỉnh.
- Đồ thị đơn: không có cạnh song song; tùy định nghĩa có thể cho phép hoặc cấm self-loop.

Khi nói số phần tử trong adjacency list, ta phải phân biệt **số cạnh logic E** với **số mục hàng xóm được lưu**. Hai đại lượng này không luôn bằng nhau.

## 3. Ý tưởng của danh sách kề

Với mỗi đỉnh u, lưu danh sách tất cả đỉnh kề với u. Nói cách khác, mỗi đỉnh có một danh sách hàng xóm.

Ví dụ đồ thị vô hướng:

~~~text
0 ----- 1
|     /
|   /
2 ----- 3
~~~

Một cách lưu:

~~~text
adj[0] = [1, 2]
adj[1] = [0, 2]
adj[2] = [0, 1, 3]
adj[3] = [2]
~~~

Mỗi hàng biểu diễn các đỉnh có cạnh nối với đỉnh ở bên trái.

### 3.1. Mỗi đỉnh có một danh sách riêng

Với V đỉnh, ta có V danh sách:

~~~text
adj
 |
 +-- adj[0] -> [1, 2]
 +-- adj[1] -> [0, 2]
 +-- adj[2] -> [0, 1, 3]
 +-- adj[3] -> [2]
~~~

Một đỉnh không có hàng xóm vẫn phải có một danh sách rỗng. Ví dụ đỉnh 4 cô lập:

~~~text
adj[4] = []
~~~

Đừng bỏ đỉnh cô lập khỏi cấu trúc chỉ vì nó không xuất hiện trong bất kỳ danh sách hàng xóm nào. Danh sách kề phải lưu cả tập đỉnh, không chỉ những đỉnh có cạnh.

### 3.2. Cài đặt bằng mảng các danh sách

Nếu đỉnh được đánh số liên tiếp từ 0 đến V−1, ta có thể dùng một mảng mà mỗi phần tử là một list:

~~~python
adj = [[] for _ in range(5)]
~~~

Khi đó:

- adj[u] là danh sách hàng xóm của u.
- len(adj) là số đỉnh V.
- len(adj[u]) là số mục hàng xóm đã lưu tại u.

Đây là cách biểu diễn phổ biến khi đỉnh được đánh số nguyên.

Trong Python, mỗi list và mỗi mục tham chiếu còn có overhead đối tượng; phân tích O(V+E) mô tả tốc độ tăng trưởng, không phải số byte chính xác.

## 4. Danh sách kề của đồ thị vô hướng

Trong đồ thị vô hướng, nếu có cạnh giữa u và v thì hai đỉnh là hàng xóm của nhau:

\[
v\in adj[u]\quad\text{và}\quad u\in adj[v].
\]

Vì vậy, một cạnh logic {u,v} thường được lưu ở **hai danh sách**.

Ví dụ có các cạnh:

\[
E=\{\{0,1\},\{0,2\},\{1,2\},\{2,3\}\}.
\]

Danh sách kề:

~~~text
0: [1, 2]
1: [0, 2]
2: [0, 1, 3]
3: [2]
~~~

### 4.1. Vì sao một cạnh được lưu hai lần?

Cạnh {0,2} cho biết:

- Khi duyệt từ 0, có thể đi tới 2.
- Khi duyệt từ 2, có thể đi tới 0.

Do đó, adjacency list lưu 2 trong adj[0] và 0 trong adj[2]. Mỗi cạnh vô hướng không có self-loop đóng góp hai mục hàng xóm.

### 4.2. Đếm số mục hàng xóm

Nếu đồ thị vô hướng không có self-loop:

\[
\sum_{v\in V}deg(v)=2E.
\]

Đây là hệ quả của định lý bắt tay: mỗi cạnh chạm vào đúng hai đầu mút, nên tổng bậc bằng hai lần số cạnh.

Vì vậy:

- Có V danh sách, kể cả danh sách rỗng.
- Tổng số mục hàng xóm là 2E.
- Tổng bộ nhớ theo bậc tăng trưởng là O(V+E).

Nếu có self-loop và quy ước lưu hai mục cho một vòng lặp tại cùng đỉnh, công thức tổng bậc vẫn tính loop hai lần. Nếu chọn quy ước lưu một mục, cần điều chỉnh cách tính degree và công thức tương ứng.

## 5. Danh sách kề của đồ thị có hướng

Trong đồ thị có hướng, cạnh (u,v) có chiều từ u tới v. Danh sách kề thường lưu **các đỉnh mà u có cạnh đi tới**:

\[
v\in adj[u]\iff (u,v)\in E.
\]

Ví dụ:

~~~text
0 ---> 1
^      |
|      v
2 <--- 3

Các cung:
(0,1), (1,3), (3,2), (2,0)
~~~

Danh sách kề:

~~~text
0: [1]
1: [3]
2: [0]
3: [2]
~~~

Mỗi cung được lưu một lần ở danh sách của đỉnh nguồn. Vì thế, nếu không có cạnh song song:

\[
\sum_{v\in V}outdeg(v)=E.
\]

### 5.1. Chiều đi vào không tự xuất hiện trong danh sách đi ra

Trong ví dụ trên, adj[0] = [1] cho biết 0 đi tới 1. Nó không cho biết các đỉnh nào có cạnh đi vào 0. Muốn biết các đỉnh đi vào 0, ta phải:

- Duyệt mọi danh sách để tìm đỉnh có 0 trong danh sách; hoặc
- Lưu thêm danh sách kề ngược (incoming adjacency list).

Nếu lưu cả outgoing và incoming, mỗi cung có thể được tham chiếu ở hai cấu trúc, đổi thêm bộ nhớ để truy vấn cả hai chiều nhanh hơn.

### 5.2. Out-degree và in-degree

Với adjacency list chỉ lưu cạnh đi ra:

- outdeg(u) = len(adj[u]), truy cập O(1) với list.
- indeg(u) cần quét tất cả danh sách, O(V+E), nếu không lưu thêm bộ đếm hoặc incoming list.

Đây là một khác biệt quan trọng khi chọn cấu trúc cho thuật toán cần nhiều truy vấn cạnh đi vào.

## 6. Danh sách kề có trọng số

Trong đồ thị có trọng số, mỗi cạnh mang thêm một giá trị như khoảng cách, chi phí, thời gian hoặc dung lượng.

Thay vì chỉ lưu đỉnh hàng xóm, lưu cặp:

\[
(neighbor, weight).
\]

Ví dụ mạng đường:

~~~text
A --5-- B
 \     /
  2   3
   \ /
    C
~~~

Một adjacency list có trọng số:

~~~text
adj[0] = [(1, 5), (2, 2)]
adj[1] = [(0, 5), (2, 3)]
adj[2] = [(0, 2), (1, 3)]
~~~

Khi duyệt hàng xóm, thuật toán nhận cả đỉnh đích và trọng số.

### 6.1. Đồ thị có hướng có trọng số

Với cung u → v trọng số w, lưu (v,w) trong adj[u]. Không tự động thêm (u,w) vào adj[v] trừ khi đồ thị là vô hướng.

### 6.2. Trọng số có thể là số hoặc dữ liệu khác

Trọng số thường là số để thuật toán so sánh hoặc cộng dồn. Nhưng cấu trúc danh sách kề không bắt buộc weight phải là số thực; nó có thể lưu nhãn, loại quan hệ hoặc metadata cạnh.

Nếu một cặp đỉnh có nhiều cạnh với trọng số khác nhau, danh sách dạng list các cặp có thể giữ tất cả. Nếu dùng dictionary neighbor → weight, mỗi neighbor chỉ có một giá trị nên cạnh song song sẽ bị ghi đè hoặc cần xử lý riêng.

## 7. Cấu trúc dữ liệu cụ thể

### 7.1. Mảng các list

Phù hợp khi:

- Đỉnh được đánh số 0..V−1.
- Số đỉnh đã biết hoặc ít thay đổi.
- Cần duyệt hàng xóm nhanh và tuần tự.

~~~python
adj = [[] for _ in range(4)]
adj[0].append(1)
adj[1].append(0)
~~~

### 7.2. Dictionary ánh xạ đỉnh sang list

Nếu đỉnh có nhãn như tên thành phố hoặc mã thiết bị, dùng dictionary:

~~~python
adj = {
    "HaNoi": ["HaiPhong", "Vinh"],
    "HaiPhong": ["HaNoi"],
    "Vinh": ["HaNoi"],
    "DaNang": [],
}
~~~

Dictionary cho phép nhãn không liên tiếp và vẫn giữ đỉnh cô lập bằng danh sách rỗng.

### 7.3. Weighted adjacency list

~~~python
weighted_adj = {
    "A": [("B", 5), ("C", 2)],
    "B": [("A", 5), ("C", 3)],
    "C": [("A", 2), ("B", 3)],
}
~~~

Đối với đồ thị lớn, kiểu dữ liệu cần được chọn theo yêu cầu về memory, tốc độ tra cứu và khả năng có cạnh song song.

## 8. Quy tắc lưu cạnh và các trường hợp biên

Trước khi cài đặt, phải quyết định đồ thị thuộc loại nào và danh sách kề có cho phép lặp hay không.

| Trường hợp | Cách biểu diễn bằng list |
| --- | --- |
| Đồ thị vô hướng đơn | Thêm v vào adj[u] và u vào adj[v] |
| Đồ thị có hướng | Chỉ thêm v vào adj[u] |
| Cạnh có trọng số | Lưu (v, weight) |
| Cạnh song song | Cho phép nhiều mục giống đỉnh, hoặc lưu ID cạnh riêng |
| Self-loop có hướng | Thêm u vào adj[u] một lần cho cung (u,u) |
| Self-loop vô hướng | Chọn quy ước rõ; ví dụ lưu hai mục u trong adj[u] để phản ánh hai đầu mút |
| Đỉnh cô lập | Giữ danh sách rỗng trong adj |

### 8.1. Cạnh song song

Với multigraph, hai cạnh khác nhau có thể nối cùng u và v. List có thể lưu:

~~~text
adj[u] = [v, v]
~~~

Nếu hai cạnh có trọng số khác nhau:

~~~text
adj[u] = [(v, 4), (v, 9)]
~~~

Không dùng set hoặc dictionary một giá trị cho mỗi neighbor nếu cần giữ các cạnh song song mà chưa có cơ chế lưu ID cạnh.

### 8.2. Self-loop

Self-loop là cạnh nối một đỉnh với chính nó. Với đồ thị có hướng, đó là cung u → u. Với đồ thị vô hướng, quy ước đếm bậc thường tính loop hai lần vì nó chạm vào đỉnh ở cả hai đầu.

Nếu triển khai undirected add_edge(u,u) bằng cách append hai lần vào cùng adj[u], len(adj[u]) phản ánh degree theo quy ước hai đầu mút. Hãy giữ quy tắc nhất quán khi xóa và đếm cạnh.

## 9. Bất biến của adjacency list

Một biểu diễn hợp lệ cần giữ:

1. Mỗi đỉnh thuộc tập V đều có một danh sách kề.
2. Mỗi mục hàng xóm tham chiếu tới một đỉnh hợp lệ.
3. Đồ thị có hướng: mục v trong adj[u] biểu diễn cung u → v.
4. Đồ thị vô hướng: nếu v nằm trong adj[u], u cũng phải nằm trong adj[v] theo cùng chính sách cạnh.
5. Với weighted graph, mỗi mục phải chứa cả neighbor và weight đúng kiểu.
6. Nếu cho phép cạnh song song, số mục lặp phải khớp số cạnh logic.
7. Đỉnh cô lập vẫn tồn tại với danh sách rỗng.

Nếu một cạnh vô hướng chỉ được thêm vào một phía, biểu diễn trở nên bất đối xứng. BFS từ một đầu có thể đi được nhưng từ đầu kia không đi được, dẫn đến kết quả sai.

## 10. Chi phí bộ nhớ theo V và E

Đây là ưu điểm chính của adjacency list trên đồ thị thưa.

### 10.1. Đồ thị có hướng

Mỗi đỉnh cần một danh sách, nên có V danh sách. Mỗi cung được lưu đúng một mục trong danh sách nguồn:

\[
space=O(V+E).
\]

### 10.2. Đồ thị vô hướng

Mỗi đỉnh cần một danh sách. Mỗi cạnh không self-loop được lưu ở hai đầu:

\[
\text{tổng số mục hàng xóm}=2E.
\]

Vì vậy:

\[
space=O(V+2E)=O(V+E).
\]

Hệ số 2 không làm đổi bậc tiệm cận, nhưng vẫn quan trọng khi ước lượng bộ nhớ thực tế.

### 10.3. Vì sao phải có O(V)?

Ngay cả đồ thị không có cạnh:

\[
E=0.
\]

Ta vẫn phải lưu V đỉnh, mỗi đỉnh có danh sách rỗng. Do đó bộ nhớ không phải O(E) mà là O(V+E).

### 10.4. Cận trên số cạnh trong đồ thị đơn

Với đồ thị đơn vô hướng không self-loop:

\[
E\le \frac{V(V-1)}{2}=O(V^2).
\]

Với đồ thị đơn có hướng không self-loop:

\[
E\le V(V-1)=O(V^2).
\]

Nếu đồ thị rất dày, E có thể là Θ(V²), khi đó adjacency list cũng dùng O(V²) mục. Lợi thế bộ nhớ rõ nhất khi E nhỏ hơn nhiều so với V².

## 11. Chi phí duyệt hàng xóm và kiểm tra cạnh

Với list, duyệt toàn bộ hàng xóm của u tốn:

\[
O(deg(u))
\]

trong đồ thị vô hướng, hoặc O(outdeg(u)) trong đồ thị có hướng.

Tổng quét mọi danh sách:

\[
\sum_u O(|adj[u]|)=O(V+E).
\]

### 11.1. Kiểm tra có cạnh u → v?

Nếu adj[u] là list, phải tìm v trong danh sách:

\[
O(|adj[u]|)=O(outdeg(u)).
\]

Với đồ thị vô hướng, chi phí là O(deg(u)).

Nếu cần kiểm tra cạnh rất thường xuyên, có thể dùng set cho hàng xóm để tra cứu trung bình O(1), nhưng set có overhead bộ nhớ và không tự giữ cạnh song song.

### 11.2. Lấy degree

Với list:

- Đồ thị vô hướng: degree(u) = len(adj[u]), O(1).
- Đồ thị có hướng: outdegree(u) = len(adj[u]), O(1).
- Indegree(u): cần quét toàn bộ danh sách, O(V+E), nếu không lưu thêm incoming list hoặc bộ đếm.

## 12. Chi phí thêm và xóa cạnh

### 12.1. Thêm cạnh

Nếu chỉ append và không kiểm tra cạnh trùng:

- Có hướng: append v vào adj[u], O(1) amortized.
- Vô hướng: append v vào adj[u] và u vào adj[v], O(1) amortized.

Chi phí amortized phản ánh việc list động đôi khi phải cấp phát/copy khi tăng capacity.

Nếu đồ thị đơn và cần bảo đảm không thêm cạnh trùng, phải kiểm tra v đã có trong adj[u] chưa. Với list, bước kiểm tra là O(deg(u)); sau đó mới append nếu chưa có.

### 12.2. Xóa cạnh

Với list, cần tìm mục rồi xóa:

- Có hướng: O(outdeg(u)).
- Vô hướng: tìm và xóa ở cả hai đầu, O(deg(u)+deg(v)).

Nếu có cạnh song song, cần xác định xóa một cạnh hay xóa tất cả cạnh giữa hai đỉnh. Với weighted multigraph, phải xác định cạnh nào theo weight hoặc edge ID.

## 13. Chi phí thêm và xóa đỉnh

### 13.1. Thêm đỉnh

Với dictionary, thêm một khóa mới có chi phí trung bình O(1). Với mảng list có kích thước V, thêm một đỉnh có thể append một danh sách rỗng, amortized O(1), nếu chỉ số mới được quản lý nhất quán.

### 13.2. Xóa đỉnh

Xóa u đòi hỏi:

- Bỏ danh sách cạnh đi ra từ u.
- Xóa mọi cạnh đi vào u.
- Cập nhật danh sách của các hàng xóm.
- Cập nhật ánh xạ nhãn/index nếu có.

Với adjacency list đơn giản không có incoming index, phải quét các danh sách để tìm cạnh trỏ tới u. Chi phí tổng quát O(V+E), cộng thao tác xóa các mục tìm được.

Trong đồ thị vô hướng, có thể duyệt danh sách hàng xóm của u để xóa u khỏi từng danh sách hàng xóm, nhưng xóa khỏi list vẫn cần tìm mục. Nếu dữ liệu lớn và thường xuyên xóa đỉnh/cạnh, cân nhắc set hoặc cấu trúc chỉ mục cạnh.

## 14. Bảng độ phức tạp tổng hợp

Giả định:

- Có V đỉnh và E cạnh logic.
- Mỗi đỉnh có một list.
- Đồ thị có hướng lưu mỗi cung một lần; đồ thị vô hướng lưu hai mục cho cạnh không self-loop.
- Không có chỉ mục phụ, trừ khi ghi chú.

| Thao tác | Đồ thị có hướng | Đồ thị vô hướng |
| --- | --- | --- |
| Bộ nhớ | O(V+E) | O(V+E), thường có 2E mục kề |
| Duyệt hàng xóm u | O(outdeg(u)) | O(deg(u)) |
| Duyệt toàn bộ danh sách | O(V+E) | O(V+E) |
| Kiểm tra cạnh u → v | O(outdeg(u)) | O(deg(u)) |
| Thêm cạnh, không kiểm tra trùng | O(1) amortized | O(1) amortized, append hai đầu |
| Thêm cạnh đơn, có kiểm tra trùng | O(outdeg(u)) | O(deg(u)) |
| Xóa một cạnh | O(outdeg(u)) | O(deg(u)+deg(v)) |
| Lấy out-degree/degree | O(1) | O(1) |
| Lấy in-degree nếu không có incoming list | O(V+E) | Không áp dụng riêng chiều vào |
| Thêm đỉnh | O(1) amortized với map/list động | O(1) amortized với map/list động |
| Xóa đỉnh, không có chỉ mục ngược | O(V+E) | O(V+E) |
| BFS/DFS toàn đồ thị | O(V+E), nếu chạy vòng ngoài qua mọi thành phần | O(V+E), nếu chạy vòng ngoài qua mọi thành phần |

Các chi phí tìm/xóa trong list phụ thuộc số hàng xóm của đỉnh, không trực tiếp là O(E) cho mọi thao tác. Tuy nhiên, cận trên của một danh sách đơn lẻ là O(E).

## 15. BFS trên danh sách kề

Breadth-First Search duyệt theo từng lớp khoảng cách từ đỉnh bắt đầu. Với đồ thị không trọng số, BFS còn tìm được số cạnh ít nhất từ nguồn tới các đỉnh có thể đến.

### 15.1. Các bước

1. Đánh dấu đỉnh bắt đầu đã thăm và đưa vào queue.
2. Lấy một đỉnh u khỏi đầu queue.
3. Duyệt adj[u].
4. Với mỗi hàng xóm chưa thăm, đánh dấu ngay khi đưa vào queue.
5. Lặp đến khi queue rỗng.

Đánh dấu khi enqueue giúp một đỉnh không bị thêm vào queue nhiều lần từ các cha khác nhau.

### 15.2. Ví dụ Python

~~~python
from collections import deque


def bfs(adj, start):
    visited = {start}
    queue = deque([start])
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in adj[u]:
            if v not in visited:
                visited.add(v)
                queue.append(v)

    return order


adj = [
    [1, 2],
    [0, 2],
    [0, 1, 3],
    [2],
    [],
]

assert bfs(adj, 0) == [0, 1, 2, 3]
assert bfs(adj, 4) == [4]
~~~

Kết quả BFS có thể khác thứ tự nếu danh sách hàng xóm được lưu theo thứ tự khác. Điều quan trọng là mỗi đỉnh reachable được thăm đúng một lần.

### 15.3. Vì sao BFS là O(V+E)?

Trong một lần BFS:

- Mỗi đỉnh được đưa vào queue và xử lý tối đa một lần: O(V).
- Khi xử lý u, ta quét toàn bộ adj[u].
- Tổng số mục kề được quét qua mọi đỉnh là O(E) với đồ thị có hướng hoặc O(2E) với vô hướng.

Do đó:

\[
T_{BFS}=O(V+E).
\]

Nếu chỉ chạy từ một nguồn, chính xác hơn là O(V_r+E_r), với V_r và E_r là số đỉnh/cạnh trong phần có thể đến từ nguồn. Cận O(V+E) là cận trên toàn đồ thị.

## 16. DFS trên danh sách kề

Depth-First Search đi sâu theo một nhánh trước khi quay lui. Có thể cài đặt đệ quy hoặc dùng stack tường minh.

### 16.1. DFS lặp

~~~python
def dfs(adj, start):
    visited = {start}
    order = [start]
    stack = [(start, iter(adj[start]))]

    # Mỗi frame giữ iterator hàng xóm, mô phỏng DFS đệ quy.
    while stack:
        u, neighbors = stack[-1]
        v = next(neighbors, None)
        if v is None:
            stack.pop()
            continue
        if v not in visited:
            visited.add(v)
            order.append(v)
            stack.append((v, iter(adj[v])))

    return order


assert set(dfs(adj, 0)) == {0, 1, 2, 3}
assert dfs(adj, 4) == [4]
~~~

### 16.2. Chi phí

DFS cũng xử lý mỗi đỉnh tối đa một lần và quét danh sách hàng xóm của mỗi đỉnh đã thăm. Vì vậy:

\[
T_{DFS}=O(V+E).
\]

Bộ nhớ phụ cho visited và stack/recursion là O(V). Danh sách kề chiếm O(V+E) riêng.

## 17. Duyệt toàn bộ đồ thị có nhiều thành phần

BFS/DFS bắt đầu từ một đỉnh chỉ thăm phần có thể đến từ đỉnh đó. Nếu đồ thị không liên thông, muốn duyệt mọi đỉnh phải lặp qua tất cả đỉnh:

~~~python
def connected_components(adj):
    visited = set()
    components = []

    for start in range(len(adj)):
        if start in visited:
            continue

        component = []
        stack = [start]
        visited.add(start)

        while stack:
            u = stack.pop()
            component.append(u)
            for v in adj[u]:
                if v not in visited:
                    visited.add(v)
                    stack.append(v)

        components.append(component)

    return components
~~~

Vòng ngoài bảo đảm cả đỉnh cô lập cũng được đưa vào một thành phần riêng. Tổng thời gian vẫn O(V+E), vì mỗi đỉnh và mỗi mục kề chỉ được xử lý số lần hằng.

Hàm này giả định đồ thị vô hướng. Với đồ thị có hướng, phép duyệt từ một đỉnh chưa thăm tạo ra các vùng reachable theo chiều cung; nó không tự động tính weakly connected components hoặc strongly connected components.

## 18. Danh sách kề và ma trận kề

Hai cách biểu diễn phổ biến có trade-off khác nhau:

| Tiêu chí | Danh sách kề | Ma trận kề |
| --- | --- | --- |
| Bộ nhớ | O(V+E) | O(V²) |
| Duyệt hàng xóm của u | O(deg(u)) | O(V) |
| Kiểm tra cạnh u-v | O(deg(u)) với list; trung bình O(1) nếu set | O(1) |
| Thêm cạnh | O(1) amortized nếu append | O(1) nếu ma trận đã cấp phát |
| Xóa cạnh | Tìm và xóa trong danh sách | Gán ô về 0/None, O(1) |
| Phù hợp | Đồ thị thưa, duyệt hàng xóm nhiều | Đồ thị dày hoặc truy vấn cạnh liên tục |

### 18.1. Đồ thị thưa

Đồ thị thưa có E nhỏ hơn nhiều so với V². Ví dụ mạng đường bộ thường không có kết nối trực tiếp giữa mọi cặp giao lộ.

Khi E = O(V), adjacency list dùng O(V) bộ nhớ, trong khi matrix vẫn dùng O(V²). Vì vậy list tiết kiệm đáng kể.

### 18.2. Đồ thị dày

Nếu gần như mọi cặp đỉnh đều nối với nhau, E = Θ(V²). Adjacency list lúc này cũng lưu Θ(V²) mục. Ma trận có thể tiện hơn nếu ứng dụng liên tục hỏi “u có nối trực tiếp với v không?”.

Không có một biểu diễn tốt nhất cho mọi workload. Hãy bắt đầu từ các thao tác thường dùng.

## 19. Các tối ưu và biến thể của adjacency list

### 19.1. List hay set cho hàng xóm?

**List**:

- Duyệt tuần tự nhanh và gọn.
- Cho phép cạnh song song.
- Kiểm tra tồn tại và xóa một neighbor cần tìm tuyến tính.

**Set**:

- Kiểm tra tồn tại trung bình O(1).
- Thêm/xóa trung bình O(1).
- Không giữ cạnh song song theo cách thông thường.
- Có overhead bộ nhớ lớn hơn và thứ tự duyệt không được đảm bảo.

Một số ứng dụng dùng set khi đồ thị đơn và truy vấn membership thường xuyên; dùng list khi duyệt là chủ yếu hoặc cần multigraph.

### 19.2. Lưu cả incoming và outgoing

Với đồ thị có hướng, có thể lưu:

- out_adj[u]: các đỉnh u trỏ tới.
- in_adj[v]: các đỉnh trỏ tới v.

Khi thêm cung u → v, cập nhật cả hai. Khi đó duyệt đỉnh đi ra hoặc đi vào đều theo số cạnh tương ứng. Đổi lại, phải giữ hai cấu trúc đồng bộ và dùng thêm O(E) bộ nhớ.

### 19.3. Lưu edge ID

Nếu mỗi cạnh có metadata riêng, dùng:

~~~text
adj[u] = [(edge_id, v, weight), ...]
~~~

Điều này hữu ích cho multigraph, xóa đúng một cạnh song song hoặc gắn trạng thái riêng cho từng cạnh.

### 19.4. Sắp xếp danh sách hàng xóm

Nếu cần duyệt theo thứ tự tăng, có thể sort từng adj[u]. Chi phí tổng quát:

\[
O\left(\sum_{u\in V}deg(u)\log(deg(u)+1)\right).
\]

Sắp xếp giúp kết quả BFS/DFS có thứ tự xác định theo nhãn, nhưng không cần thiết cho tính đúng đắn của các thuật toán cơ bản.

## 20. Cài đặt Graph bằng Python

Ví dụ dưới đây dùng đỉnh nguyên 0..n−1, hỗ trợ đồ thị có hướng hoặc vô hướng và cho phép cạnh song song. Với cạnh vô hướng, mỗi cạnh được lưu ở cả hai danh sách; self-loop được lưu hai mục trong cùng danh sách.

~~~python
class Graph:
    def __init__(self, n, directed=False):
        if n < 0:
            raise ValueError("n phải không âm")
        self.adj = [[] for _ in range(n)]
        self.directed = directed

    def _check_vertex(self, u):
        if type(u) is not int or not 0 <= u < len(self.adj):
            raise IndexError("đỉnh nằm ngoài đồ thị")

    def add_edge(self, u, v):
        self._check_vertex(u)
        self._check_vertex(v)
        self.adj[u].append(v)
        if not self.directed:
            self.adj[v].append(u)

    def has_edge(self, u, v):
        self._check_vertex(u)
        self._check_vertex(v)
        return v in self.adj[u]

    def remove_edge(self, u, v):
        self._check_vertex(u)
        self._check_vertex(v)
        if v not in self.adj[u]:
            return False

        self.adj[u].remove(v)
        if not self.directed:
            self.adj[v].remove(u)
        return True

    def neighbors(self, u):
        self._check_vertex(u)
        return iter(self.adj[u])

    def degree(self, u):
        self._check_vertex(u)
        if self.directed:
            raise ValueError("dùng out_degree cho đồ thị có hướng")
        return len(self.adj[u])

    def out_degree(self, u):
        self._check_vertex(u)
        return len(self.adj[u])

    def vertex_count(self):
        return len(self.adj)

    def adjacency_entry_count(self):
        return sum(len(neighbors) for neighbors in self.adj)
~~~

### 20.1. Ví dụ đồ thị vô hướng

~~~python
g = Graph(5)
g.add_edge(0, 1)
g.add_edge(0, 2)
g.add_edge(1, 2)
g.add_edge(2, 3)

assert g.vertex_count() == 5
assert g.adj == [
    [1, 2],
    [0, 2],
    [0, 1, 3],
    [2],
    [],
]
assert g.degree(2) == 3
assert g.has_edge(0, 1)
assert not g.has_edge(0, 4)
assert g.adjacency_entry_count() == 8
~~~

Có 4 cạnh logic và 8 mục hàng xóm vì mỗi cạnh vô hướng được lưu hai lần. Đỉnh 4 vẫn hiện diện với danh sách rỗng.

### 20.2. Ví dụ đồ thị có hướng

~~~python
dg = Graph(4, directed=True)
dg.add_edge(0, 1)
dg.add_edge(1, 3)
dg.add_edge(3, 2)

assert dg.adj == [
    [1],
    [3],
    [],
    [2],
]
assert dg.out_degree(1) == 1
assert dg.has_edge(1, 3)
assert not dg.has_edge(3, 1)
~~~

Không thêm chiều ngược tự động khi directed=True.

## 21. Ví dụ weighted adjacency list

Đồ thị có trọng số thường lưu tuple (neighbor, weight). Ví dụ đơn giản:

~~~python
weighted_adj = [[] for _ in range(4)]

def add_weighted_undirected_edge(adj, u, v, weight):
    adj[u].append((v, weight))
    adj[v].append((u, weight))


add_weighted_undirected_edge(weighted_adj, 0, 1, 5)
add_weighted_undirected_edge(weighted_adj, 0, 2, 2)
add_weighted_undirected_edge(weighted_adj, 1, 2, 3)

assert weighted_adj[0] == [(1, 5), (2, 2)]
assert weighted_adj[2] == [(0, 2), (1, 3)]
~~~

Trong đồ thị vô hướng, cùng một cạnh phải có cùng trọng số ở cả hai đầu. Nếu chỉ cập nhật một phía, dữ liệu không còn nhất quán.

## 22. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Đồ thị vô hướng chỉ thêm một chiều | Duyệt từ đầu kia không thấy cạnh | Thêm vào cả adj[u] và adj[v] |
| Đồ thị có hướng tự thêm cạnh ngược | Thay đổi ý nghĩa đồ thị | Chỉ lưu cung từ nguồn tới đích |
| Bỏ đỉnh cô lập | Sai V và bỏ sót thành phần riêng | Khởi tạo danh sách cho mọi đỉnh |
| Nhầm E với số mục hàng xóm | Sai ước lượng bộ nhớ | Vô hướng thường có 2E mục; có hướng E mục |
| Kiểm tra cạnh bằng cách quét toàn bộ đồ thị | Tốn O(V+E) không cần thiết | Chỉ quét adj[u], hoặc dùng set nếu phù hợp |
| Dùng set cho multigraph | Mất cạnh song song | Dùng list hoặc lưu edge ID |
| Xóa cạnh vô hướng ở một phía | Danh sách kề mất đối xứng | Xóa cả hai mục tương ứng |
| Bỏ qua self-loop | Sai degree hoặc xóa sai số mục | Định nghĩa rõ cách lưu loop |
| Dùng len(adj[u]) làm indegree | Nhầm cạnh đi ra và đi vào | Dùng incoming list hoặc bộ đếm indegree |
| Cho rằng list luôn O(1) khi tìm cạnh | Chi phí phụ thuộc degree | Phân tích O(deg(u)) |
| Dùng adjacency list cho mọi truy vấn cạnh dày đặc | Membership có thể tốn tuyến tính | Cân nhắc matrix hoặc set |

## 23. Bài tập tự luyện và gợi ý

### Bài 1 — Đếm mục hàng xóm

Đồ thị vô hướng không self-loop có 8 cạnh. Tổng số mục hàng xóm trong adjacency list là bao nhiêu?

**Gợi ý:** 2E = 16.

### Bài 2 — Đồ thị có hướng

Đồ thị có hướng có 10 cung. Nếu chỉ lưu outgoing adjacency list, tổng số mục là bao nhiêu?

**Gợi ý:** Mỗi cung lưu một lần, tổng E = 10.

### Bài 3 — Đỉnh cô lập

Đồ thị có 6 đỉnh và chỉ có cạnh giữa 0–1, 1–2. Danh sách của đỉnh 5 là gì? Bộ nhớ có tính đỉnh 5 không?

**Gợi ý:** adj[5] = []; vẫn có chi phí O(1) cho danh sách/entry đỉnh trong O(V+E).

### Bài 4 — Bậc đỉnh

Với đồ thị vô hướng adj[2] = [0,1,3,4], degree(2) là bao nhiêu?

**Gợi ý:** 4.

### Bài 5 — In-degree

Một đồ thị có hướng chỉ lưu outgoing list. Vì sao indegree(u) không thể lấy trực tiếp bằng len(adj[u])?

**Gợi ý:** adj[u] chứa cạnh đi ra, không phải cạnh đi vào.

### Bài 6 — Kiểm tra cạnh

Đỉnh u có 12 hàng xóm. Tìm v bằng list cần tối đa bao nhiêu lần so sánh theo cận trên?

**Gợi ý:** O(deg(u)), tối đa khoảng 12 lần kiểm tra phần tử.

### Bài 7 — Thêm cạnh vô hướng

Khi thêm cạnh {u,v}, cần thay đổi những danh sách nào?

**Gợi ý:** Thêm v vào adj[u] và u vào adj[v].

### Bài 8 — Self-loop

Theo quy ước lưu hai mục cho self-loop vô hướng, add_edge(u,u) thêm bao nhiêu mục vào adj[u]?

**Gợi ý:** Hai mục u.

### Bài 9 — BFS complexity

Vì sao BFS trên adjacency list là O(V+E), không phải O(V²) với đồ thị thưa?

**Gợi ý:** Mỗi đỉnh xử lý một lần, tổng số mục kề được quét O(E).

### Bài 10 — DFS từ một nguồn

Đồ thị có nhiều thành phần. DFS từ s có thăm mọi đỉnh không?

**Gợi ý:** Không; chỉ thăm phần reachable từ s. Muốn duyệt toàn đồ thị, lặp qua các đỉnh chưa thăm.

### Bài 11 — Weighted list

Với mục (v, 7) trong adj[u], ý nghĩa là gì?

**Gợi ý:** Có cạnh/cung từ u tới v với trọng số 7.

### Bài 12 — Cạnh song song

Vì sao list phù hợp với multigraph hơn set neighbor đơn giản?

**Gợi ý:** List giữ được nhiều mục cùng neighbor; set loại trùng.

### Bài 13 — Ma trận hay danh sách?

Đồ thị có V=10000 và E≈V. Nên cân nhắc biểu diễn nào để tiết kiệm bộ nhớ?

**Gợi ý:** Adjacency list O(V+E), ma trận O(V²).

### Bài 14 — Đồ thị dày

Nếu E=Θ(V²) và chương trình liên tục hỏi cạnh u-v có tồn tại không, cấu trúc nào có thể phù hợp?

**Gợi ý:** Adjacency matrix cho truy vấn O(1), hoặc set neighbor nếu vẫn muốn danh sách.

### Bài 15 — Xóa cạnh vô hướng

Vì sao xóa v khỏi adj[u] mà quên xóa u khỏi adj[v] là lỗi?

**Gợi ý:** Phá bất biến đối xứng; đồ thị không còn biểu diễn một cạnh vô hướng nhất quán.

### Bài 16 — Số mục với cạnh song song

Một đồ thị vô hướng có 5 cạnh logic, trong đó một cặp đỉnh có hai cạnh song song. Nếu không có self-loop, tổng mục hàng xóm là bao nhiêu?

**Gợi ý:** Vẫn là 2E = 10; mỗi cạnh riêng được lưu hai đầu.

### Bài 17 — Thêm cạnh đơn

Với list, vì sao bảo đảm không thêm cạnh trùng có thể làm add_edge thành O(deg(u))?

**Gợi ý:** Cần tìm v trong adj[u] trước khi append.

### Bài 18 — Incoming adjacency

Muốn lấy mọi đỉnh trỏ tới u nhanh, cần bổ sung gì?

**Gợi ý:** Incoming adjacency list hoặc bộ đếm indegree; nếu cần liệt kê thì incoming list.

### Bài 19 — Xóa đỉnh

Vì sao xóa một đỉnh khỏi đồ thị có hướng có thể cần quét tất cả danh sách nếu không có incoming index?

**Gợi ý:** Phải tìm mọi cung từ các đỉnh khác trỏ vào đỉnh bị xóa.

### Bài 20 — Thiết kế biểu diễn

Một ứng dụng bản đồ có trọng số, ít cạnh so với V, thường duyệt các đường đi ra từ một giao lộ. Chọn biểu diễn và nêu lý do.

**Gợi ý:** Weighted adjacency list; mỗi mục lưu (neighbor, distance), bộ nhớ O(V+E), duyệt hàng xóm theo degree.

## 24. Checklist và tổng kết

Trước khi chọn hoặc cài đặt danh sách kề, hãy hỏi:

1. **Loại đồ thị:** có hướng hay vô hướng?
2. **Trọng số:** cạnh có weight hoặc metadata không?
3. **Đỉnh:** nhãn liên tiếp để dùng array hay nhãn tùy ý để dùng dictionary?
4. **Đỉnh cô lập:** đã giữ mọi đỉnh với danh sách rỗng chưa?
5. **Cạnh vô hướng:** có cập nhật cả hai đầu?
6. **Cạnh có hướng:** có tránh thêm chiều ngược?
7. **Cạnh song song:** có cho phép và cần giữ ID cạnh không?
8. **Self-loop:** quy ước lưu và tính degree là gì?
9. **Bộ nhớ:** số mục là E hay 2E?
10. **Membership:** tìm cạnh bằng list hay set?
11. **Degree:** cần outdegree, indegree hay degree?
12. **Incoming edges:** có cần incoming adjacency không?
13. **Cập nhật:** add/remove edge và vertex có giữ bất biến?
14. **Duyệt:** BFS/DFS có xử lý mọi thành phần khi cần?
15. **Mật độ:** E nhỏ hơn nhiều V² hay gần V²?

### Những điểm cần nhớ

- Danh sách kề lưu danh sách hàng xóm cho từng đỉnh.
- Đồ thị có hướng thường lưu mỗi cung một lần ở đỉnh nguồn.
- Đồ thị vô hướng thường lưu mỗi cạnh hai lần, một lần ở mỗi đầu.
- Bộ nhớ adjacency list là O(V+E); với vô hướng có khoảng 2E mục kề.
- Duyệt hàng xóm u tốn O(deg(u)); tìm cạnh bằng list cũng tốn O(deg(u)).
- Thêm cạnh bằng append là O(1) amortized nếu không kiểm tra trùng.
- BFS và DFS có tổng chi phí O(V+E) khi duyệt adjacency list.
- Danh sách kề phù hợp với đồ thị thưa và thuật toán thường xuyên duyệt hàng xóm.
- Ma trận kề phù hợp hơn khi cần membership O(1) và đồ thị dày.

**Kết luận:** Danh sách kề biểu diễn đồ thị bằng một danh sách hàng xóm cho mỗi đỉnh. Nó dùng O(V+E) bộ nhớ và cho phép duyệt hàng xóm theo đúng số cạnh liên quan, vì vậy rất phù hợp với đồ thị thưa và BFS/DFS. Khi phân tích, hãy phân biệt số cạnh logic với số mục được lưu: đồ thị có hướng thường lưu E mục, còn đồ thị vô hướng lưu khoảng 2E mục. Việc xác định rõ chiều cạnh, trọng số, cạnh song song, self-loop và các truy vấn thường dùng giúp chọn đúng cấu trúc và giữ biểu diễn nhất quán.
