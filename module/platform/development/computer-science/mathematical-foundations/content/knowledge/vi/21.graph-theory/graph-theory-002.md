# Đồ thị vô hướng, có hướng và có trọng số

Trong **Computer Science Mathematical Foundations**, đồ thị là mô hình toán học để biểu diễn các đối tượng và mối liên hệ giữa chúng. Một mạng máy tính gồm các thiết bị và kết nối, mạng xã hội gồm người dùng và quan hệ, bản đồ gồm địa điểm và tuyến đường, còn đồ thị phụ thuộc biểu diễn thứ tự thực hiện công việc. Tùy ý nghĩa của mối liên hệ, ta chọn đồ thị vô hướng, đồ thị có hướng hoặc đồ thị có trọng số.

Ba đặc điểm này mô tả những khía cạnh khác nhau. Đồ thị vô hướng không phân biệt chiều của cạnh; đồ thị có hướng lưu chiều đi từ đỉnh này đến đỉnh khác; đồ thị có trọng số gắn thêm một giá trị lên mỗi cạnh hoặc cung. Một đồ thị có thể vừa có hướng vừa có trọng số. Chọn đúng mô hình giúp biểu diễn dữ liệu chính xác và chọn được thuật toán phù hợp.

## 1. Đồ thị gồm những thành phần nào?

Một đồ thị thường được ký hiệu:

\[
G=(V,E),
\]

trong đó:

- \(V\) là tập **đỉnh** (vertices), biểu diễn các đối tượng.
- \(E\) là tập **cạnh** (edges) hoặc **cung** (arcs), biểu diễn mối liên hệ giữa các đỉnh.

Ví dụ, trong mạng máy tính, mỗi máy chủ là một đỉnh và mỗi kết nối trực tiếp là một cạnh hoặc cung. Trong bản đồ, mỗi giao lộ có thể là một đỉnh và mỗi đoạn đường nối hai giao lộ là một cạnh.

Kích thước của đồ thị thường được mô tả bằng:

\[
|V|=\text{số đỉnh},\qquad |E|=\text{số cạnh hoặc cung}.
\]

Hai đỉnh được gọi là **kề nhau** nếu có cạnh hoặc cung nối chúng theo mô hình đang xét. Một cạnh nối hai đỉnh \(u,v\) được viết theo cách phù hợp với loại đồ thị.

### Ví dụ

Cho:

\[
V=\{A,B,C,D\},
\qquad
E=\{\{A,B\},\{A,C\},\{C,D\}\}.
\]

Đây là đồ thị vô hướng có bốn đỉnh và ba cạnh. Đỉnh \(A\) kề với \(B\) và \(C\); đỉnh \(B\) chỉ kề với \(A\).

## 2. Đồ thị vô hướng

Trong **đồ thị vô hướng** (undirected graph), một cạnh nối hai đỉnh mà không gắn chiều đi. Cạnh giữa \(u\) và \(v\) được viết:

\[
\{u,v\}=\{v,u\}.
\]

Vì thứ tự hai đầu mút không quan trọng, cạnh A–B cũng chính là cạnh B–A.

### Ví dụ: mạng bạn bè

Nếu quan hệ bạn bè được xem là hai chiều, ta có thể mô hình hóa mỗi người bằng một đỉnh và mỗi quan hệ bạn bè bằng một cạnh vô hướng. Nếu An là bạn của Bình thì Bình cũng là bạn của An trong mô hình này.

Một đồ thị vô hướng đơn giản có thể minh họa như sau:

```mermaid
graph LR
    A((A)) --- B((B))
    A --- C((C))
    C --- D((D))
```

Trong hình, cạnh chỉ biểu thị sự kết nối; không có mũi tên chỉ chiều.

### Đồ thị đơn, đa đồ thị và khuyên

Một **đồ thị đơn** (simple graph) không có khuyên và không có nhiều cạnh trùng nhau giữa cùng một cặp đỉnh.

- **Khuyên** (loop) là cạnh nối một đỉnh với chính nó.
- **Đa cạnh** (parallel edges) là nhiều cạnh riêng biệt cùng nối một cặp đỉnh.

Tùy bài toán, ta có thể cần đồ thị đơn, đa đồ thị hoặc giả đồ thị cho phép khuyên. Chẳng hạn, nếu hai thành phố có nhiều tuyến đường độc lập, đa đồ thị có thể biểu diễn từng tuyến riêng; nếu chỉ quan tâm có kết nối hay không, đồ thị đơn thường đủ dùng.

## 3. Bậc của đỉnh trong đồ thị vô hướng

**Bậc** (degree) của một đỉnh \(v\), ký hiệu \(\deg(v)\), là số cạnh kề với đỉnh đó. Trong đồ thị đơn, đây cũng là số láng giềng của đỉnh.

Với ví dụ:

\[
V=\{A,B,C,D\},
\quad
E=\{\{A,B\},\{A,C\},\{C,D\}\},
\]

ta có:

\[
\deg(A)=2,\quad
\deg(B)=1,\quad
\deg(C)=2,\quad
\deg(D)=1.
\]

Đỉnh có bậc 0 là **đỉnh cô lập** (isolated vertex). Đỉnh có bậc 1 thường được gọi là đỉnh treo (leaf hoặc pendant vertex) trong ngữ cảnh đồ thị.

### Định lý bắt tay

Trong mọi đồ thị vô hướng hữu hạn:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|}.
\]

Mỗi cạnh có hai đầu mút, nên khi cộng bậc của tất cả đỉnh, mỗi cạnh được tính đúng hai lần. Nếu có khuyên, khuyên đóng góp hai vào bậc của đỉnh chứa nó.

Một hệ quả là số đỉnh có bậc lẻ luôn là số chẵn, vì tổng các bậc bằng số chẵn \(2|E|\).

### Đỉnh bậc đều

Đồ thị là **đều bậc \(k\)** (k-regular) nếu mọi đỉnh đều có bậc \(k\). Ví dụ, một chu trình có ít nhất ba đỉnh là đồ thị đều bậc 2.

## 4. Đồ thị có hướng

Trong **đồ thị có hướng** (directed graph hoặc digraph), mỗi cạnh có một chiều xác định, thường gọi là cung. Cung từ \(u\) đến \(v\) được ký hiệu:

\[
(u,v)\quad\text{hoặc}\quad u\rightarrow v.
\]

Nói chung:

\[
(u,v)\ne(v,u).
\]

Có cung \(u\rightarrow v\) không có nghĩa là có cung \(v\rightarrow u\).

### Ví dụ: liên kết trang web

Nếu trang web A chứa liên kết đến trang B, ta mô hình hóa bằng cung \(A\rightarrow B\). Trang B không nhất thiết phải có liên kết ngược về A.

```mermaid
flowchart LR
    A["Trang A"] --> B["Trang B"]
    A --> C["Trang C"]
    C --> B
    B --> D["Trang D"]
```

Mũi tên biểu diễn chiều của liên kết. Từ hình, A có thể đi đến B và C, còn D nhận liên kết từ B.

### Bậc vào và bậc ra

Trong đồ thị có hướng, ta phân biệt:

- **Bậc vào** (in-degree) \(\deg^-(v)\): số cung đi vào \(v\).
- **Bậc ra** (out-degree) \(\deg^+(v)\): số cung đi ra khỏi \(v\).

Với đồ thị trong hình:

\[
\deg^+(A)=2,\qquad \deg^-(A)=0,
\]

\[
\deg^+(B)=1,\qquad \deg^-(B)=2.
\]

Tổng bậc vào và tổng bậc ra đều bằng số cung:

\[
\boxed{
\sum_{v\in V}\deg^-(v)
=
\sum_{v\in V}\deg^+(v)
=
|E|
}.
\]

Mỗi cung có đúng một đỉnh đầu và một đỉnh cuối, vì vậy đóng góp một lần vào tổng bậc ra và một lần vào tổng bậc vào.

## 5. Đường đi và tính liên thông

Một **lộ trình** (walk) là dãy đỉnh mà mỗi cặp đỉnh liên tiếp được nối bởi cạnh hoặc cung; đỉnh và cạnh có thể xuất hiện lặp lại. Một **đường đi đơn** (simple path) là lộ trình không lặp đỉnh. Trong đồ thị có hướng, mỗi bước phải đi đúng chiều của cung. Trong phần phân tích đường đi ngắn nhất, ta xét tổng trọng số của các lộ trình hợp lệ.

Ví dụ, nếu có:

\[
A\rightarrow B,\quad B\rightarrow C,
\]

thì có đường đi có hướng từ A đến C. Nếu chỉ có \(A\rightarrow B\), ta không thể tự suy ra có đường đi từ B đến A.

Trong đồ thị vô hướng, đồ thị **liên thông** (connected) nếu tồn tại đường đi giữa mọi cặp đỉnh. Nếu không, đồ thị được chia thành các thành phần liên thông (connected components).

Với đồ thị có hướng, có hai khái niệm thường gặp:

- **Liên thông mạnh** (strongly connected): với mọi cặp đỉnh \(u,v\), có đường đi có hướng từ \(u\) đến \(v\) và từ \(v\) đến \(u\).
- **Liên thông yếu** (weakly connected): nếu bỏ hướng các cung, đồ thị vô hướng thu được là liên thông.

Một đồ thị có hướng không liên thông mạnh vẫn có thể liên thông yếu.

### Đồ thị có hướng không chu trình

**DAG** (directed acyclic graph) là đồ thị có hướng không chứa chu trình có hướng. DAG thường dùng để biểu diễn phụ thuộc công việc, thứ tự biên dịch, quan hệ tiên quyết của môn học hoặc các bước trong một quy trình.

Nếu A phải hoàn thành trước B, ta có thể biểu diễn bằng cung \(A\rightarrow B\). Một thứ tự thực hiện hợp lệ của DAG được gọi là thứ tự tô pô (topological order).

## 6. Đồ thị có trọng số

Trong **đồ thị có trọng số** (weighted graph), mỗi cạnh hoặc cung được gắn một giá trị gọi là **trọng số** (weight). Ta có thể mô hình hóa bằng hàm:

\[
w:E\rightarrow\mathbb{R}.
\]

Trọng số có thể biểu diễn:

- Khoảng cách giữa hai địa điểm.
- Thời gian truyền dữ liệu.
- Chi phí đi qua một tuyến.
- Dung lượng hoặc năng lực của một kết nối.
- Mức độ ưu tiên hoặc điểm phạt.

Trọng số không nhất thiết là khoảng cách. Ý nghĩa và miền giá trị của nó phụ thuộc vào bài toán.

### Ví dụ: mạng đường đi

Giả sử các địa điểm A, B, C, D được nối bởi các tuyến đường với độ dài:

\[
w(A,B)=4,\quad w(A,C)=2,\quad
w(C,B)=1,\quad w(B,D)=5,\quad w(C,D)=8.
\]

Đồ thị có thể biểu diễn bằng:

```mermaid
flowchart LR
    A((A)) ---|"4"| B((B))
    A ---|"2"| C((C))
    C ---|"1"| B
    B ---|"5"| D((D))
    C ---|"8"| D
```

Nếu cần tìm đường đi từ A đến D có tổng khoảng cách nhỏ nhất, ta cộng trọng số các cạnh trên mỗi đường đi. Hai lựa chọn:

- A–B–D: \(4+5=9\).
- A–C–B–D: \(2+1+5=8\).

Đường A–C–B–D có tổng trọng số 8, nhỏ hơn 9.

### Đồ thị có hướng và có trọng số

Hai đặc điểm có thể cùng xuất hiện. Ví dụ, mạng truyền dữ liệu có thể có chiều truyền được phép và mỗi cung có độ trễ riêng. Khi đó \(w(u,v)\) và \(w(v,u)\) có thể khác nhau, hoặc một chiều không có cung.

## 7. Ba loại đồ thị khác nhau ở đâu?

| Loại đồ thị | Cách mô tả cạnh | Thông tin chính |
|---|---|---|
| Vô hướng | \(\{u,v\}\) | Hai đỉnh có kết nối, không có chiều |
| Có hướng | \((u,v)\) hoặc \(u\rightarrow v\) | Chiều đi từ đỉnh đầu đến đỉnh cuối |
| Có trọng số | Cạnh/cung kèm \(w(e)\) | Giá trị chi phí, độ dài, dung lượng hoặc thuộc tính khác |

Đây không phải ba loại loại trừ lẫn nhau. Một đồ thị có thể là:

- Vô hướng, không trọng số.
- Có hướng, không trọng số.
- Vô hướng, có trọng số.
- Có hướng, có trọng số.

Khi mô hình hóa, hãy trả lời hai câu hỏi riêng: quan hệ có chiều hay không, và mỗi quan hệ có mang giá trị hay không?

## 8. Biểu diễn đồ thị bằng danh sách cạnh

**Danh sách cạnh** (edge list) lưu mỗi cạnh hoặc cung như một bản ghi. Với đồ thị vô hướng, một cạnh có thể được ghi dưới dạng cặp không thứ tự; trong chương trình, ta thường lưu hai đầu mút trong một bộ.

Ví dụ:

```python
vertices = ["A", "B", "C", "D"]
edges = [
    ("A", "B"),
    ("A", "C"),
    ("C", "B"),
    ("B", "D"),
]
```

Với đồ thị có trọng số, thêm trọng số vào bản ghi:

```python
weighted_edges = [
    ("A", "B", 4),
    ("A", "C", 2),
    ("C", "B", 1),
    ("B", "D", 5),
]
```

Danh sách cạnh thuận tiện khi cần duyệt toàn bộ cạnh, sắp xếp cạnh theo trọng số hoặc triển khai thuật toán Kruskal. Dung lượng lưu trữ là \(O(|E|)\), ngoài phần lưu tên đỉnh.

## 9. Biểu diễn bằng danh sách kề

**Danh sách kề** (adjacency list) lưu các láng giềng của từng đỉnh.

Với đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) thường được lưu ở cả danh sách của \(u\) và \(v\). Với đồ thị có hướng, cung \(u\rightarrow v\) được lưu trong danh sách đi ra của \(u\).

### Ví dụ Python: đồ thị vô hướng

```python
graph = {
    "A": ["B", "C"],
    "B": ["A", "C", "D"],
    "C": ["A", "B"],
    "D": ["B"],
}

# Các đỉnh kề với A
print(graph["A"])  # ["B", "C"]
```

### Ví dụ Python: đồ thị có hướng

```python
directed_graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["B"],
    "D": [],
}

# Các cung đi ra từ A
print(directed_graph["A"])  # ["B", "C"]
```

Với đồ thị thưa, danh sách kề thường tiết kiệm bộ nhớ vì cần khoảng \(O(|V|+|E|)\). Duyệt các láng giềng của một đỉnh mất thời gian tỷ lệ với bậc của đỉnh đó.

### Danh sách kề có trọng số

Mỗi láng giềng được lưu kèm trọng số:

```python
weighted_graph = {
    "A": [("B", 4), ("C", 2)],
    "B": [("A", 4), ("C", 1), ("D", 5)],
    "C": [("A", 2), ("B", 1), ("D", 8)],
    "D": [("B", 5), ("C", 8)],
}
```

Trong đồ thị vô hướng, thông tin cạnh được lưu ở cả hai đầu với cùng trọng số. Trong đồ thị có hướng, chỉ lưu cung theo chiều tồn tại.

## 10. Biểu diễn bằng ma trận kề

Nếu đánh số các đỉnh từ 0 đến \(n-1\), **ma trận kề** (adjacency matrix) là ma trận \(A\) kích thước \(n\times n\). Với đồ thị đơn không trọng số:

\[
A_{ij}=
\begin{cases}
1,&\text{nếu có cạnh hoặc cung từ }i\text{ đến }j,\\
0,&\text{nếu không có}.
\end{cases}
\]

Trong đồ thị vô hướng, ma trận kề đối xứng:

\[
A_{ij}=A_{ji}.
\]

Trong đồ thị có hướng, ma trận nói chung không đối xứng vì có cung \(i\rightarrow j\) không bảo đảm có cung \(j\rightarrow i\).

### Ví dụ

Với đồ thị vô hướng có các cạnh \(\{A,B\},\{A,C\},\{C,D\}\), theo thứ tự đỉnh A, B, C, D:

\[
A=
\begin{bmatrix}
0&1&1&0\\
1&0&0&0\\
1&0&0&1\\
0&0&1&0
\end{bmatrix}.
\]

Mỗi hàng biểu diễn các đỉnh kề với đỉnh tương ứng. Tổng các phần tử ở hàng \(i\) bằng bậc của đỉnh \(i\) trong đồ thị đơn vô hướng.

### Ma trận kề có trọng số

Với đồ thị có trọng số, thay giá trị 1 bằng trọng số của cạnh hoặc cung. Nếu không có cạnh, thường dùng \(\infty\), `None` hoặc một giá trị đánh dấu riêng.

Không nên mặc định 0 có nghĩa là không có cạnh nếu bài toán cho phép cạnh trọng số 0. Một cạnh có trọng số 0 vẫn là cạnh hợp lệ.

Ma trận kề dùng \(O(|V|^2)\) bộ nhớ. Nó phù hợp khi đồ thị dày hoặc cần kiểm tra nhanh có cạnh giữa hai đỉnh hay không.

## 11. So sánh các cách biểu diễn

| Biểu diễn | Bộ nhớ điển hình | Kiểm tra cạnh \(u,v\) | Duyệt láng giềng |
|---|---:|---:|---:|
| Danh sách cạnh | \(O(|E|)\) | \(O(|E|)\) | Phải quét danh sách |
| Danh sách kề | \(O(|V|+|E|)\) | Tùy cấu trúc; thường \(O(\deg(u))\) | \(O(\deg(u))\) |
| Ma trận kề | \(O(|V|^2)\) | \(O(1)\) | \(O(|V|)\) |

Với đồ thị vô hướng, danh sách kề lưu mỗi cạnh hai lần. Với đồ thị có hướng, mỗi cung thường được lưu một lần trong danh sách đi ra của đỉnh đầu.

Đồ thị **thưa** có số cạnh nhỏ so với \(|V|^2\), nên danh sách kề thường phù hợp. Đồ thị **dày** có nhiều cạnh, ma trận kề có thể tiện lợi hơn.

Không có một cách biểu diễn tốt nhất cho mọi bài toán. Hãy chọn theo thao tác cần thực hiện nhiều nhất và giới hạn bộ nhớ.

## 12. Đường đi trong đồ thị có trọng số

Trọng số của một đường đi là tổng trọng số các cạnh hoặc cung trên đường đi đó. Với đường đi:

\[
P=(v_0,v_1,\ldots,v_k),
\]

ta có:

\[
w(P)=\sum_{i=0}^{k-1}w(v_i,v_{i+1}).
\]

**Bài toán đường đi ngắn nhất** (shortest path) tìm đường đi có tổng trọng số nhỏ nhất giữa hai đỉnh hoặc từ một đỉnh nguồn đến các đỉnh khác.

Cần phân biệt:

- Đồ thị không trọng số: mỗi cạnh được xem có chi phí như nhau; BFS tìm đường đi ít cạnh nhất.
- Đồ thị có trọng số không âm: Dijkstra là lựa chọn phổ biến.
- Đồ thị có cạnh trọng số âm: Bellman–Ford có thể xử lý nếu không có chu trình âm có thể đi tới làm khoảng cách không bị chặn dưới.

Dijkstra không phù hợp với cạnh trọng số âm vì giả định tham lam của thuật toán có thể sai. Nếu từ nguồn có thể đi đến một chu trình âm, rồi từ chu trình đó đi tiếp đến một đỉnh đích, thì chi phí đến đích có thể giảm không giới hạn bằng cách lặp chu trình; vì vậy không tồn tại khoảng cách ngắn nhất hữu hạn cho đỉnh đích đó.

## 13. Cây khung nhỏ nhất trên đồ thị vô hướng có trọng số

Một **cây khung** (spanning tree) của đồ thị vô hướng liên thông là đồ thị con chứa tất cả đỉnh và là cây. Với \(n=|V|\) đỉnh, cây khung có đúng \(n-1\) cạnh.

Nếu đồ thị có trọng số, **cây khung nhỏ nhất** (minimum spanning tree, MST) là cây khung có tổng trọng số nhỏ nhất.

Hai thuật toán kinh điển:

- **Kruskal:** sắp xếp cạnh theo trọng số tăng dần, lần lượt chọn cạnh nếu nó không tạo chu trình với các cạnh đã chọn.
- **Prim:** bắt đầu từ một đỉnh và mở rộng cây bằng cạnh nhẹ nhất nối cây hiện tại với một đỉnh chưa được chọn.

MST dùng trong thiết kế mạng cần kết nối tất cả điểm với tổng chi phí thấp, chẳng hạn nối các cơ sở bằng cáp. MST không giải bài toán đường đi ngắn nhất giữa mọi cặp đỉnh; hai mục tiêu này khác nhau.

## 14. Ví dụ tổng hợp: chọn mô hình phù hợp

Xét bốn máy chủ A, B, C, D.

- Nếu chỉ quan tâm hai máy có kết nối trực tiếp hay không và kết nối hoạt động hai chiều, dùng đồ thị vô hướng.
- Nếu A có thể gửi dữ liệu đến B nhưng B không thể gửi ngược, dùng đồ thị có hướng.
- Nếu mỗi kết nối có độ trễ, chi phí hoặc dung lượng, gắn trọng số lên cạnh/cung.
- Nếu kết nối vừa có chiều vừa có độ trễ, dùng đồ thị có hướng có trọng số.

Một mô hình dữ liệu cần giữ đủ thông tin của bài toán. Nếu bỏ hướng, ta có thể tạo ra những đường đi không tồn tại. Nếu bỏ trọng số, ta không thể so sánh chi phí các tuyến. Nếu thêm trọng số không có ý nghĩa, thuật toán có thể tối ưu sai mục tiêu.

## 15. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Xem cạnh vô hướng là có chiều | \(\{u,v\}=\{v,u\}\); không có hướng đi riêng. |
| Giả định có cung \(u\rightarrow v\) thì có cung ngược | Đồ thị có hướng không tự động có hai chiều. |
| Nhầm bậc vào với bậc ra | Bậc vào đếm cung đi đến đỉnh; bậc ra đếm cung rời đỉnh. |
| Cộng bậc vô hướng mà quên mỗi cạnh được tính hai lần | Tổng bậc bằng \(2|E|\). |
| Coi trọng số luôn là khoảng cách | Trọng số có thể là thời gian, chi phí, dung lượng hoặc điểm phạt. |
| Dùng 0 để biểu thị không có cạnh trong mọi ma trận trọng số | Nếu cạnh trọng số 0 hợp lệ, cần một ký hiệu vắng cạnh riêng. |
| Lưu cạnh vô hướng chỉ ở một đầu trong danh sách kề | Muốn duyệt láng giềng từ cả hai đầu, lưu cạnh ở cả hai danh sách. |
| Dùng Dijkstra khi có cạnh âm | Chọn thuật toán phù hợp, chẳng hạn Bellman–Ford. |
| Nhầm đường đi ngắn nhất với cây khung nhỏ nhất | Một bài tối ưu đường giữa các đỉnh; bài kia tối thiểu tổng trọng số để kết nối toàn bộ đỉnh. |
| Dùng ma trận kề cho đồ thị rất thưa mà không cân nhắc bộ nhớ | Danh sách kề thường tiết kiệm hơn với đồ thị thưa. |

## 16. Tự kiểm tra

**Câu 1.** Đồ thị \(G=(V,E)\) gồm những thành phần nào?

**Gợi ý:** \(V\) là tập đỉnh, \(E\) là tập cạnh hoặc cung.

**Câu 2.** Cạnh vô hướng nối A và B khác cung có hướng \(A\rightarrow B\) như thế nào?

**Gợi ý:** Cạnh vô hướng không phân biệt thứ tự hai đầu; cung có hướng có chiều và không suy ra cung ngược.

**Câu 3.** Một đồ thị vô hướng có 5 cạnh. Tổng bậc của tất cả đỉnh bằng bao nhiêu?

**Gợi ý:** Theo định lý bắt tay, tổng bậc là \(2\cdot5=10\).

**Câu 4.** Trong một đồ thị có hướng có 12 cung, tổng bậc vào và tổng bậc ra lần lượt bằng bao nhiêu?

**Gợi ý:** Mỗi tổng đều bằng 12.

**Câu 5.** Vì sao ma trận kề của đồ thị vô hướng đối xứng?

**Gợi ý:** Nếu có cạnh giữa \(i\) và \(j\), thì \(i\) kề \(j\) đồng thời \(j\) kề \(i\).

**Câu 6.** Khi nào nên ưu tiên danh sách kề thay cho ma trận kề?

**Gợi ý:** Khi đồ thị thưa và cần lưu trữ, duyệt các láng giềng mà không cấp phát ma trận kích thước \(|V|\times|V|\).

**Câu 7.** Đồ thị có trọng số âm có thể dùng Dijkstra không?

**Gợi ý:** Không nên. Dijkstra yêu cầu trọng số cạnh không âm; Bellman–Ford có thể xử lý cạnh âm khi không có chu trình âm gây khoảng cách không bị chặn dưới.

**Câu 8.** Cây khung nhỏ nhất giải quyết mục tiêu gì?

**Gợi ý:** Kết nối tất cả đỉnh của đồ thị vô hướng liên thông với tổng trọng số cạnh nhỏ nhất.

## 17. Kết nối với các chủ đề tiếp theo

Đồ thị vô hướng mô tả quan hệ hai chiều; đồ thị có hướng mô tả quan hệ có chiều; đồ thị có trọng số bổ sung chi phí hoặc thuộc tính lên các kết nối. Những đặc điểm này quyết định cách xác định bậc đỉnh, đường đi, tính liên thông và cách lưu trữ.

Trong khoa học máy tính, đồ thị là nền tảng cho mạng, đồ thị phụ thuộc, định tuyến, tìm kiếm, phân tích cấu trúc và tối ưu kết nối. Khi giải bài toán, hãy xác định đỉnh, cạnh/cung, hướng và ý nghĩa trọng số trước; sau đó chọn danh sách cạnh, danh sách kề hoặc ma trận kề phù hợp. Mô hình đúng là cơ sở để thuật toán trả lời đúng câu hỏi thực tế.
