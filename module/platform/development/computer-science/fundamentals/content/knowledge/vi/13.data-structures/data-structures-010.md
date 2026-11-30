# Biểu diễn đồ thị bằng danh sách kề hoặc ma trận kề

Một mạng máy tính có các thiết bị nối với nhau; một ứng dụng mạng xã hội lưu quan hệ theo dõi; một công cụ xây dựng phần mềm quản lý các gói phụ thuộc; hệ thống dẫn đường xem đường giao thông như những kết nối giữa địa điểm. Dù dữ liệu khác nhau, chúng thường có chung một mô hình: **đồ thị (graph)**, gồm các **đỉnh** và **cạnh**.

Hiểu đồ thị chưa đủ để viết chương trình hiệu quả. Cùng một đồ thị có thể được lưu bằng **danh sách kề (adjacency list)** hoặc **ma trận kề (adjacency matrix)**. Hai biểu diễn có thể giữ nguyên các đỉnh và cạnh, nhưng khác về bộ nhớ, thời gian kiểm tra cạnh, thời gian duyệt hàng xóm, khả năng thêm/xóa cạnh và cách triển khai thuật toán.

Bài thuộc chương **Cấu trúc dữ liệu** của nền tảng khoa học máy tính. Ta sẽ đi từ ký hiệu toán học đến biểu diễn trong bộ nhớ, chương trình Python, chứng minh tính nhất quán, độ phức tạp và ứng dụng ở mạng, hệ điều hành và cơ sở dữ liệu. Mục tiêu là **chọn biểu diễn phù hợp với thao tác cần làm**, không chỉ ghi nhớ rằng một kiểu dùng \(O(V+E)\), kiểu kia dùng \(O(V^2)\).

## 1. Mô hình đồ thị trước khi chọn cấu trúc lưu trữ

### 1.1. Đỉnh, cạnh và kiểu đồ thị

Một đồ thị có thể viết:

\[
G=(V,E),
\]

trong đó:

- \(V\): tập các **đỉnh** (*vertices/nodes*), biểu thị thực thể.
- \(E\): tập các **cạnh** (*edges*), biểu thị quan hệ hoặc kết nối.

Với **đồ thị vô hướng đơn** (undirected simple graph), một cạnh nối \(u,v\) thường ký hiệu \(\{u,v\}\). Thứ tự không quan trọng: \(\{u,v\}=\{v,u\}\). Theo quy ước “đơn” trong bài này, không có cạnh trùng giữa cùng một cặp đỉnh và không có khuyên (cạnh từ một đỉnh tới chính nó).

Với **đồ thị có hướng** (directed graph/digraph), một cung là cặp có thứ tự \((u,v)\) hoặc \(u\to v\). Cung \(u\to v\) không suy ra \(v\to u\); hai cung có thể tồn tại độc lập. Ví dụ A theo dõi B chưa chắc B theo dõi A.

Ngoài hai loại trên còn có:

- **Đồ thị có trọng số:** mỗi cạnh có giá trị như khoảng cách, phí, thời gian hoặc dung lượng.
- **Đa đồ thị (multigraph):** có thể có nhiều cạnh giữa cùng cặp đỉnh.
- **Đồ thị cho phép khuyên (self-loop):** có cạnh \(u\to u\) hoặc \(\{u,u\}\), tùy loại đồ thị.
- **Đồ thị hai phía, DAG, đồ thị liên thông:** các thuộc tính ảnh hưởng thuật toán nhưng không bắt buộc chỉ dùng một kiểu biểu diễn.

**Trước khi cấp phát dữ liệu**, hãy trả lời đồ thị có hướng không, cạnh trùng và khuyên có được phép không, trọng số thuộc kiểu gì, đỉnh được định danh ra sao và một cạnh có cần lưu metadata hay không. Không làm rõ những câu hỏi ấy có thể dẫn tới cấu trúc lưu trữ **đánh mất thông tin**.

### 1.2. Các ký hiệu về kích thước

Đặt:

\[
n=|V|,\qquad m=|E|.
\]

Ta cũng có thể dùng \(V\) và \(E\) để chỉ **số lượng** đỉnh và cạnh trong các biểu thức độ phức tạp, ví dụ \(O(V+E)\); phải nhận ra ngữ cảnh đang nói về tập hay lực lượng.

Với đồ thị vô hướng đơn, không có khuyên:

\[
0\leq m\leq\binom n2=\frac{n(n-1)}2.
\]

Với đồ thị có hướng đơn, không có khuyên:

\[
0\leq m\leq n(n-1).
\]

Đồ thị **thưa (sparse)** có tương đối ít cạnh so với số cặp đỉnh có thể nối; đồ thị **dày (dense)** có nhiều cạnh, thường xét trường hợp \(m=\Theta(n^2)\). “Thưa/dày” là mô tả mật độ; không có ngưỡng phần trăm duy nhất khiến một biểu diễn luôn tốt hơn biểu diễn kia.

### 1.3. Hàng xóm và bậc đỉnh

Đối với đồ thị vô hướng, tập hàng xóm của \(u\) là:

\[
N(u)=\{v\in V\mid\{u,v\}\in E\}.
\]

Bậc \(\deg(u)=|N(u)|\) đối với đồ thị vô hướng đơn không có khuyên. **Định lý bắt tay**:

\[
\sum_{u\in V}\deg(u)=2m.
\]

Mỗi cạnh vô hướng giữa hai đỉnh khác nhau đóng góp một lần vào bậc ở mỗi đầu. Với đồ thị có hướng, cần phân biệt:

- **Bậc ra** \(\deg^+(u)\): số cung rời khỏi u.
- **Bậc vào** \(\deg^-(u)\): số cung đi vào u.

Khi không có cạnh trùng, bậc ra cũng là số hàng xóm theo chiều đi ra. Với đồ thị có khuyên và đa đồ thị, quy ước đếm bậc cần được ghi rõ; một khuyên vô hướng đóng góp **2** vào bậc theo định nghĩa chuẩn.

## 2. Ví dụ xuyên suốt: năm đỉnh và bốn cạnh

Ta dùng đồ thị **vô hướng, đơn, không trọng số**:

\[
V=\{A,B,C,D,E\},
\]

\[
E=\bigl\{\{A,B\},\{A,C\},\{B,C\},\{C,D\}\bigr\}.
\]

Một sơ đồ:

~~~text
     A -------- B          E
      \        /            (cô lập)
       \      /
          C
          |
          |
          D
~~~

Đỉnh E **cô lập**: không có cạnh nối với đỉnh nào. D vẫn thuộc đồ thị dù chỉ có một hàng xóm C. Sơ đồ là công cụ trực quan; khi lưu trữ phải bảo đảm E không bị mất chỉ vì nó không xuất hiện trong danh sách cạnh.

Tập hàng xóm:

| Đỉnh u | N(u) | Bậc |
| --- | --- | ---: |
| A | {B, C} | 2 |
| B | {A, C} | 2 |
| C | {A, B, D} | 3 |
| D | {C} | 1 |
| E | {} | 0 |

Tổng bậc bằng \(2+2+3+1+0=8=2\cdot4\), phù hợp với \(m=4\).

**Đường đi** A → C → D gồm hai cạnh. E không có đường đi tới A trong đồ thị này. Sau đây, cả danh sách kề và ma trận kề đều phải lưu **đúng đồ thị này**, không tự thêm hay bỏ cạnh.

## 3. Danh sách kề: lưu hàng xóm của từng đỉnh

### 3.1. Ý tưởng

**Danh sách kề** (*adjacency list*) lưu, với mỗi đỉnh u, tập hoặc chuỗi các đỉnh kề u. Ký hiệu trừu tượng:

\[
Adj[u]=\text{danh sách các }v\text{ mà u kề với v}.
\]

Đối với ví dụ ở mục 2:

~~~text
A: [B, C]
B: [A, C]
C: [A, B, D]
D: [C]
E: []
~~~

Mỗi đỉnh có một danh sách, **kể cả E có danh sách rỗng**. Đối với cạnh vô hướng \(\{A,B\}\), có một mục B trong Adj[A] và một mục A trong Adj[B]. Với cạnh có hướng A → B, thông thường chỉ lưu B trong Adj[A] nếu đây là **danh sách kề đi ra**.

Không nên nhầm *adjacency list* với một *edge list* chỉ chứa các cặp cạnh:

~~~text
Edge list: (A,B), (A,C), (B,C), (C,D)
~~~

Edge list trực quan nhưng nếu muốn hỏi “những đỉnh nào kề C?”, ta có thể phải quét các cạnh, trừ khi xây dựng thêm chỉ mục. Danh sách kề đã nhóm sẵn cạnh theo đỉnh xuất phát.

### 3.2. Biểu diễn bằng Python

Với nhãn đỉnh là chuỗi:

~~~python
adj = {
    "A": ["B", "C"],
    "B": ["A", "C"],
    "C": ["A", "B", "D"],
    "D": ["C"],
    "E": [],
}

assert adj["C"] == ["A", "B", "D"]
assert adj["E"] == []
assert "B" in adj["A"]
~~~

Đây là **dictionary ánh xạ đỉnh đến list hàng xóm**. Trong Python, các nhãn là khóa dict; tính đúng của code không phụ thuộc nhãn phải là chữ cái. Với hệ khác, có thể dùng số nguyên 0 đến n−1 làm ID đỉnh và dùng một **mảng các danh sách**:

~~~python
adj_indexed = [
    [1, 2],     # 0 (A) kề 1,2
    [0, 2],     # 1 (B) kề 0,2
    [0, 1, 3],  # 2 (C) kề 0,1,3
    [2],        # 3 (D) kề 2
    [],         # 4 (E) cô lập
]
~~~

Cách lưu bằng mảng các danh sách phù hợp khi đỉnh được đánh số liên tiếp. Nếu ID thưa như 1001, 9002, 500000, việc dùng một mảng đến ID lớn nhất có thể **lãng phí bộ nhớ**; nên tạo ánh xạ từ ID ngoài sang chỉ số liên tiếp hoặc dùng cấu trúc ánh xạ phù hợp.

### 3.3. List, set và dictionary là các biến thể

Thuật ngữ “danh sách kề” mô tả **cách tổ chức theo đỉnh**, không buộc phải dùng đúng kiểu dữ liệu list trong một ngôn ngữ cụ thể:

~~~python
adj_as_sets = {
    "A": {"B", "C"},
    "B": {"A", "C"},
    "C": {"A", "B", "D"},
    "D": {"C"},
    "E": set(),
}
~~~

Một set hàng xóm giúp kiểm tra một cạnh có tồn tại hay không với chi phí **kỳ vọng** gần \(O(1)\) trong mô hình hash thích hợp, so với \(O(\deg(u))\) khi tìm tuyến tính trong list không có chỉ mục. Tuy nhiên set không giữ thứ tự hàng xóm cố định theo quy ước thuật toán, không lưu được cạnh song song trùng đỉnh theo cách đơn giản và có chi phí bộ nhớ cho cấu trúc hash.

Với đồ thị có trọng số, dictionary hàng xóm tới trọng số có thể thuận tiện:

~~~python
weighted_adj = {
    "A": {"B": 5, "C": 0},
    "B": {"A": 5},
    "C": {"A": 0},
}
~~~

Ví dụ trên là đồ thị vô hướng có hai cạnh AB trọng số 5 và AC trọng số **0**. Giá trị 0 **là trọng số hợp lệ**, không phải dấu hiệu “không có cạnh”. Một dictionary một giá trị trên mỗi cặp đỉnh không thể biểu diễn **nhiều cạnh song song khác trọng số** nếu không mở rộng cấu trúc dữ liệu.

### 3.4. Bộ nhớ của danh sách kề

Với đồ thị vô hướng đơn có n đỉnh và m cạnh, ta lưu:

- n mục cho các đỉnh (hoặc n danh sách, kể cả rỗng);
- 2m mục hàng xóm (mỗi cạnh xuất hiện ở hai đầu).

Số mục lưu chính tỷ lệ với:

\[
n+2m\in\Theta(n+m).
\]

Với đồ thị có hướng, nếu chỉ lưu danh sách cạnh đi ra, có đúng m mục hàng xóm, nên vẫn là \(\Theta(n+m)\).

**Đây là bộ nhớ theo số mục ở mức trừu tượng.** Trong Python, dict, list, set, đối tượng chuỗi, con trỏ và phần dung lượng dự phòng có hằng số bộ nhớ đáng kể. Với nhãn đỉnh lớn hoặc metadata phức tạp, kích thước byte thực có thể khác rất nhiều so với \(n+2m\).

### 3.5. Ưu điểm và hạn chế

**Ưu điểm:** tiết kiệm bộ nhớ khi đồ thị thưa, duyệt các hàng xóm thực có nhanh theo bậc của đỉnh, thích hợp cho BFS/DFS và nhiều thuật toán cần duyệt cạnh.

**Hạn chế:** nếu dùng list tuyến tính, kiểm tra có cạnh u–v cần duyệt hàng xóm của u; thứ tự hàng xóm phụ thuộc thứ tự chèn nếu không chuẩn hóa; cần xử lý trùng cạnh, đỉnh cô lập và đảm bảo hai chiều nhất quán cho đồ thị vô hướng.

Một danh sách kề có thể chứa nhiều thông tin hơn chỉ tên hàng xóm, ví dụ cạnh gồm (đích, trọng số, loại quan hệ, ID cạnh), nhưng thiết kế đó phải tuân theo đặc tả kiểu đồ thị.

## 4. Ma trận kề: lưu thông tin cho mọi cặp đỉnh

### 4.1. Ý tưởng và thứ tự đánh số

Với n đỉnh có thứ tự cố định \(v_0,\ldots,v_{n-1}\), **ma trận kề** (*adjacency matrix*) là một bảng \(n\times n\). Đối với đồ thị đơn không trọng số:

\[
M[i][j]=
\begin{cases}
1,&\text{nếu có cạnh từ }v_i\text{ tới }v_j,\\
0,&\text{nếu không có cạnh đó}.
\end{cases}
\]

Trong đồ thị vô hướng, cạnh giữa hai đỉnh khác nhau tồn tại theo cả hai chiều nên:

\[
M[i][j]=M[j][i].
\]

Ma trận vô hướng không trọng số là **đối xứng**. Nếu không có khuyên, các phần tử đường chéo \(M[i][i]\) bằng 0. Với đồ thị có hướng, ma trận **không bắt buộc đối xứng**.

### 4.2. Ma trận của ví dụ năm đỉnh

Chọn thứ tự chỉ số:

~~~text
0=A, 1=B, 2=C, 3=D, 4=E
~~~

Ma trận:

|     | A | B | C | D | E |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | 0 | 1 | 1 | 0 | 0 |
| **B** | 1 | 0 | 1 | 0 | 0 |
| **C** | 1 | 1 | 0 | 1 | 0 |
| **D** | 0 | 0 | 1 | 0 | 0 |
| **E** | 0 | 0 | 0 | 0 | 0 |

Trong Python:

~~~python
vertices = ["A", "B", "C", "D", "E"]
matrix = [
    [0, 1, 1, 0, 0],
    [1, 0, 1, 0, 0],
    [1, 1, 0, 1, 0],
    [0, 0, 1, 0, 0],
    [0, 0, 0, 0, 0],
]

index = {v: i for i, v in enumerate(vertices)}

assert matrix[index["A"]][index["C"]] == 1
assert matrix[index["B"]][index["D"]] == 0
assert matrix[index["E"]] == [0, 0, 0, 0, 0]
~~~

**Ma trận không tự giữ tên A, B, C, D, E.** Chương trình phải giữ **thứ tự đỉnh** hoặc ánh xạ nhãn → chỉ số. Nếu thay đổi thứ tự đỉnh mà không hoán vị các hàng và cột tương ứng, nội dung ma trận sẽ bị gán cho sai thực thể.

### 4.3. Bậc và số cạnh từ ma trận

Với đồ thị vô hướng đơn không khuyên:

\[
\deg(v_i)=\sum_{j=0}^{n-1}M[i][j].
\]

Và:

\[
m=\frac12\sum_{i=0}^{n-1}\sum_{j=0}^{n-1}M[i][j].
\]

Với ví dụ, tổng mọi ô là 8, nên có 4 cạnh. Chia hai là cần thiết vì mỗi cạnh vô hướng khác khuyên được tính hai lần. Với đồ thị có hướng đơn, tổng mọi ô bằng **m**, không chia hai:

\[
\deg^+(v_i)=\sum_jM[i][j],\qquad
\deg^-(v_j)=\sum_iM[i][j].
\]

Các công thức này là cho ma trận nhị phân thể hiện **sự có mặt của cung**; ma trận trọng số không thể cộng các trọng số để suy ra bậc theo cách ấy.

### 4.4. Bộ nhớ và truy cập

Ma trận đầy đủ có n hàng, mỗi hàng n ô:

\[
\Theta(n^2)\text{ ô lưu trữ}.
\]

Điều này đúng kể cả khi m=0; mọi cặp đỉnh vẫn có ô riêng. Với m lớn gần \(n^2\), bộ nhớ có thể hợp lý; với đồ thị thưa và n lớn, ma trận có thể tốn rất nhiều ô chứa “không có cạnh”.

Khi đã có chỉ số i,j hợp lệ, kiểm tra M[i][j] là truy cập trực tiếp \(O(1)\) theo mô hình mảng. Nhưng để **liệt kê tất cả hàng xóm của v_i**, cần quét cả hàng gồm n ô, tốn \(O(n)\), kể cả khi đỉnh chỉ có một hàng xóm.

Thêm hoặc xóa **một cạnh** trong ma trận có kích thước n cố định có thể được thực hiện bằng một hoặc hai phép gán, tức \(O(1)\). Nhưng thêm một **đỉnh mới** có thể đòi mở rộng nhiều hàng/cột, tốn \(\Theta(n)\) lượt ghi ô nếu cấu trúc hỗ trợ mở rộng từng hàng; có thể còn tốn hơn do cấp phát/sao chép tùy bản triển khai. Nếu ma trận là một khối bộ nhớ \(n\times n\) liên tục và cần cấp khối mới \((n+1)\times(n+1)\), có thể phải sao chép \(\Theta(n^2)\) ô. Vì vậy cần phân biệt **chi phí trừu tượng** và **cách bố trí bộ nhớ cụ thể**.

### 4.5. Ma trận số không luôn phù hợp với trọng số

Trong ma trận không trọng số, 0 thường nghĩa **không có cạnh**. Với đồ thị có trọng số, **cạnh trọng số 0 là hợp lệ** (ví dụ một đoạn chuyển tiếp miễn phí). Không thể dùng cùng một số 0 vừa biểu thị “không có cạnh” vừa là “có cạnh trọng số 0” nếu không có thông tin bổ sung.

Một biểu diễn rõ ràng trong Python dùng None khi không có cạnh:

~~~python
weighted_vertices = ["A", "B", "C"]
weighted_matrix = [
    [None, 5,    0],
    [5,    None, None],
    [0,    None, None],
]

assert weighted_matrix[0][2] == 0      # Có cạnh AC trọng số 0.
assert weighted_matrix[1][2] is None  # Không có cạnh BC.
~~~

Có thể dùng \(+\infty\) làm dấu “không có cạnh” trong một số thuật toán đường đi ngắn nhất, nhưng phải cân nhắc ngữ nghĩa, kiểu dữ liệu, phép toán trên vô cực và trường hợp đầu vào chứa giá trị đặc biệt. **Không nên dùng một sentinel tùy tiện có thể trùng với trọng số hợp lệ.**

## 5. Chuyển đổi giữa danh sách kề và ma trận kề

Để so sánh hai biểu diễn một cách công bằng, ta phải bảo đảm chúng mô tả **cùng tập đỉnh và tập cạnh**. Dưới đây là chương trình Python cho **đồ thị vô hướng đơn, không khuyên, không trọng số**. Ta giữ đỉnh cô lập và từ chối cạnh có đỉnh không tồn tại.

### 5.1. Xây dựng danh sách kề từ danh sách cạnh

~~~python
def build_adjacency_list(
    vertices: list[str],
    edges: list[tuple[str, str]],
) -> dict[str, set[str]]:
    if len(vertices) != len(set(vertices)):
        raise ValueError("Nhãn đỉnh phải duy nhất")

    adj = {vertex: set() for vertex in vertices}

    for u, v in edges:
        if u not in adj or v not in adj:
            raise ValueError("Cạnh tham chiếu đỉnh không tồn tại")
        if u == v:
            raise ValueError("Đồ thị đơn ví dụ không cho khuyên")

        # Set tự loại cạnh trùng nếu danh sách nguồn có bản ghi lặp.
        adj[u].add(v)
        adj[v].add(u)

    return adj


vertices = ["A", "B", "C", "D", "E"]
edges = [
    ("A", "B"),
    ("A", "C"),
    ("B", "C"),
    ("C", "D"),
]

adj = build_adjacency_list(vertices, edges)
assert adj["A"] == {"B", "C"}
assert adj["C"] == {"A", "B", "D"}
assert adj["E"] == set()
~~~

Set làm cấu trúc hàng xóm phù hợp cho đồ thị đơn vì không lưu nhiều lần cùng một hàng xóm. **Nhưng nó chủ động làm mất cạnh song song** nếu dữ liệu nguồn thực sự là đa đồ thị. Nếu các cạnh trùng là lỗi dữ liệu cần báo, thay vì bỏ trùng, phải kiểm tra trước khi thêm vào set.

### 5.2. Tạo ma trận từ danh sách kề

~~~python
def adjacency_list_to_matrix(
    vertices: list[str],
    adj: dict[str, set[str]],
) -> list[list[bool]]:
    if len(vertices) != len(set(vertices)):
        raise ValueError("Nhãn đỉnh phải duy nhất")
    if set(adj) != set(vertices):
        raise ValueError("Danh sách kề thiếu hoặc thừa đỉnh")

    index = {v: i for i, v in enumerate(vertices)}
    n = len(vertices)
    matrix = [[False] * n for _ in range(n)]

    for u in vertices:
        for v in adj[u]:
            if v not in index:
                raise ValueError("Hàng xóm không thuộc V")
            if u == v:
                raise ValueError("Không cho khuyên")

            matrix[index[u]][index[v]] = True

    for i in range(n):
        for j in range(n):
            if matrix[i][j] != matrix[j][i]:
                raise ValueError("Đồ thị vô hướng phải đối xứng")

    return matrix


matrix = adjacency_list_to_matrix(vertices, adj)
assert matrix[0] == [False, True, True, False, False]
assert matrix[4] == [False, False, False, False, False]
~~~

Code dùng **mỗi hàng là một list riêng biệt** nhờ list comprehension. Một lỗi Python phổ biến là viết [[False] * n] * n, khiến các hàng cùng tham chiếu đến **một list**; sửa một ô có thể làm đổi nhiều hàng ngoài ý định.

### 5.3. Chuyển ma trận về danh sách kề

~~~python
def adjacency_matrix_to_list(
    vertices: list[str],
    matrix: list[list[bool]],
) -> dict[str, set[str]]:
    n = len(vertices)

    if len(vertices) != len(set(vertices)):
        raise ValueError("Nhãn đỉnh phải duy nhất")
    if len(matrix) != n or any(len(row) != n for row in matrix):
        raise ValueError("Ma trận phải có kích thước n x n")
    if any(type(value) is not bool for row in matrix for value in row):
        raise ValueError("Ma trận ví dụ yêu cầu giá trị bool")

    result = {v: set() for v in vertices}

    for i in range(n):
        if matrix[i][i]:
            raise ValueError("Không cho khuyên")
        for j in range(n):
            if matrix[i][j] != matrix[j][i]:
                raise ValueError("Ma trận vô hướng không đối xứng")
            if matrix[i][j]:
                result[vertices[i]].add(vertices[j])

    return result


recovered = adjacency_matrix_to_list(vertices, matrix)
assert recovered == adj
assert recovered["E"] == set()
~~~

Việc kiểm tra tính đối xứng trong ví dụ ở trên quét \(n^2\) ô và có thể thực hiện theo cách tránh kiểm tra cặp hai lần bằng cách chỉ xét \(i<j\); cả hai đều là \(O(n^2)\).

Các hàm dùng nhãn **str** vì tiện minh họa. Một hệ thống có thể dùng ID số hoặc những đối tượng hashable khác, nhưng phải đảm bảo quan hệ định danh và ánh xạ chỉ số là nhất quán.

### 5.4. Phân tích chi phí chuyển đổi

Với danh sách kề dạng set hoặc list có đúng n đỉnh, tổng số mục hàng xóm là \(O(m)\) đối với đồ thị đơn. Để tạo **ma trận đầy đủ**, phải khởi tạo \(n^2\) ô, rồi đi qua các mục hàng xóm:

\[
T_{\text{list}\to\text{matrix}}=\Theta(n^2+m)=\Theta(n^2)
\]

vì với đồ thị đơn \(m=O(n^2)\). Bộ nhớ cho ma trận mới là \(\Theta(n^2)\).

Để tạo danh sách kề từ ma trận, ta phải xem các ô để biết cạnh nào tồn tại:

\[
T_{\text{matrix}\to\text{list}}=\Theta(n^2),
\qquad
S_{\text{result}}=\Theta(n+m).
\]

Độ phức tạp này không có nghĩa thuật toán chỉ duyệt n² cạnh: phần lớn ô trong đồ thị thưa có thể là **không có cạnh**.

## 6. Tính đúng của biểu diễn: những bất biến phải giữ

Biểu diễn dữ liệu cũng có **bất biến (invariants)**. Hai cấu trúc khác nhau đúng nếu chúng mã hóa cùng ý nghĩa theo một quy tắc chuyển đổi đã chọn.

### 6.1. Điều kiện tương ứng

Với thứ tự đỉnh \(v_0,\ldots,v_{n-1}\) và đồ thị vô hướng đơn, điều kiện chính là:

\[
M[i][j]=1
\iff
v_j\in Adj[v_i]
\iff
\{v_i,v_j\}\in E.
\]

Ngoài ra, cần giữ:

- Mọi đỉnh trong \(V\) có mục trong danh sách kề, kể cả đỉnh cô lập.
- Mỗi hàng và mỗi cột ma trận tương ứng đúng một đỉnh; thứ tự phải ổn định.
- Với mọi cạnh vô hướng giữa hai đỉnh khác nhau, quan hệ kề tồn tại **cả hai chiều**.
- Không có hàng xóm ngoài \(V\).
- Với đồ thị đơn, mỗi cặp cạnh được hiểu là có mặt hoặc không; không có cạnh trùng.
- Nếu cấm khuyên, \(M[i][i]=0\) và \(v_i\notin Adj[v_i]\).

### 6.2. Vì sao ma trận của đồ thị vô hướng đối xứng?

Nếu \(\{u,v\}\in E\), theo định nghĩa cạnh vô hướng, u kề v và v kề u. Do đó:

\[
u\in Adj[v]\iff v\in Adj[u].
\]

Suy ra \(M[i][j]=M[j][i]\). Ngược lại, khi một ma trận nhị phân đối xứng với đường chéo 0, ta có thể xây dựng một đồ thị vô hướng đơn bằng cách lấy một cạnh \(\{v_i,v_j\}\) cho mỗi ô \(M[i][j]=1\) với \(i<j\).

Đây là lập luận toán học chứng minh có thể chuyển đổi **không mất thông tin** giữa hai biểu diễn đối với kiểu đồ thị đang xét.

### 6.3. Kiểm tra tính nhất quán bằng tính chất đồ thị

Với ví dụ ở mục 2:

\[
\sum_{u\in V}|Adj[u]|=8=2m,
\]

và:

\[
\sum_{i,j}M[i][j]=8=2m.
\]

Nếu danh sách kề có tổng độ dài là 7, có thể một chiều của cạnh vô hướng đã bị bỏ sót. Tuy nhiên, tổng bằng 8 **chưa chứng minh hoàn toàn đúng**: có thể một cạnh sai thay cho cạnh đúng nhưng tổng vẫn giữ nguyên.

Một kiểm thử mạnh hơn là đối chiếu **tất cả các cặp đỉnh**:

~~~python
for i, u in enumerate(vertices):
    for j, v in enumerate(vertices):
        assert matrix[i][j] == (v in adj[u])
~~~

Với n đỉnh, phép kiểm tra toàn cặp cần \(O(n^2)\) lần kiểm tra; membership của set có chi phí kỳ vọng gần hằng số theo giả định hash thông dụng. Kiểm tra này hữu ích trong kiểm thử chuyển đổi, không nhất thiết nên thực hiện sau mỗi thao tác trên đồ thị rất lớn.

### 6.4. Những chi tiết không được bảo toàn nếu chưa quy ước

Danh sách hàng xóm bằng list có **thứ tự duyệt**; ma trận có thứ tự đỉnh theo chỉ số. Khi chuyển list → matrix → list, ta thường chỉ bảo toàn **tập cạnh**, không bảo toàn thứ tự chèn hàng xóm.

Một số thuật toán như BFS sẽ thăm các đỉnh theo **thứ tự khác** nếu thứ tự hàng xóm đổi. Điều đó không có nghĩa thuật toán tính sai **khả đạt** hay **khoảng cách ngắn nhất theo số cạnh**. Nhưng nếu API cam kết một thứ tự trả về ổn định, cần chuẩn hóa thứ tự hoặc đưa thứ tự vào đặc tả cần bảo toàn.

## 7. So sánh thời gian thao tác và bộ nhớ

Xét đồ thị vô hướng đơn, n đỉnh, m cạnh, không khuyên; hàng xóm dạng list không sắp xếp hoặc set. Ta giả định truy cập theo chỉ số của ma trận là \(O(1)\), các thao tác dict/set có **chi phí trung bình kỳ vọng** \(O(1)\) trong điều kiện hash phù hợp.

| Thao tác | Danh sách kề với list | Danh sách kề với set | Ma trận kề đầy đủ |
| --- | --- | --- | --- |
| Bộ nhớ | \(\Theta(n+m)\) mục | \(O(n+m)\) mục, hằng số bộ nhớ hash cao hơn | \(\Theta(n^2)\) ô |
| Liệt kê hàng xóm của u | \(O(\deg(u))\) | \(O(\deg(u))\) | \(O(n)\) |
| Kiểm tra có cạnh u–v | \(O(\deg(u))\) | \(O(1)\) kỳ vọng | \(O(1)\) |
| Thêm cạnh đã biết chưa có | \(O(1)\) khấu hao khi append | \(O(1)\) kỳ vọng | \(O(1)\) |
| Thêm cạnh nhưng phải tránh trùng | \(O(\deg(u)+\deg(v))\) để kiểm tra cả hai đầu | \(O(1)\) kỳ vọng cho hai phép add | \(O(1)\) |
| Xóa cạnh u–v | \(O(\deg(u)+\deg(v))\) | \(O(1)\) kỳ vọng | \(O(1)\) |
| Duyệt BFS/DFS toàn đồ thị | \(O(n+m)\) | \(O(n+m)\) kỳ vọng dưới giả định hash | \(O(n^2)\) |
| Liệt kê **toàn bộ** cạnh | \(O(n+m)\) | \(O(n+m)\) | \(O(n^2)\) |
| Thêm đỉnh mới | Thường \(O(1)\) khấu hao để tạo mục | Thường \(O(1)\) kỳ vọng để tạo mục | Ít nhất \(O(n)\) ô mở rộng, có thể \(O(n^2)\) khi cấp lại khối |
| Xóa đỉnh và cạnh liên quan | Phụ thuộc cấu trúc, có thể \(O(n+m)\) | Phụ thuộc cấu trúc, có thể \(O(n+m)\) | Thường phải xử lý hàng/cột, có thể \(O(n^2)\) để xây lại |

**Chú ý các điều kiện của bảng:**

1. Nếu danh sách kề **đã sắp xếp**, kiểm tra cạnh có thể dùng tìm kiếm nhị phân \(O(\log\deg(u))\), nhưng chèn/xóa để giữ thứ tự có thể cần dịch phần tử.
2. Với Python list, append một mục là \(O(1)\) **khấu hao**, không phải bất cứ lượt append nào cũng tuyệt đối hằng số do cấp phát lại.
3. Với đồ thị vô hướng, cần cập nhật **cả hai đầu** nếu không có khuyên. Với đồ thị có hướng, mỗi cung đi ra chỉ thêm vào một danh sách nếu không lưu thêm chỉ mục bậc vào.
4. Với ma trận bằng **bitset nén**, tổng bit có thể gần \(n^2\) bit, thay vì \(n^2\) đối tượng Python; thời gian thao tác trên một hàng bitset có thể hưởng lợi từ xử lý từ máy song song. Bảng trên xét **ma trận đầy đủ truy cập từng ô**.
5. Với đồ thị đã có các đỉnh mang nhãn tùy ý, thao tác ánh xạ nhãn → chỉ số của ma trận cần một cấu trúc phụ. Kiểm tra cạnh \(O(1)\) giả định ánh xạ ấy có chi phí phù hợp.
6. Những chi phí thêm/xóa đỉnh tùy mạnh vào cách đánh số lại, ổn định ID, bố trí bộ nhớ và cách xử lý cạnh liên quan. Không thể tuyên bố một cận duy nhất cho mọi triển khai.

### 7.1. Ưu tiên theo loại truy vấn

Nếu bài toán cần duyệt **các hàng xóm hiện có** rất thường xuyên và m nhỏ hơn nhiều so với \(n^2\), danh sách kề thường có lợi. Nếu cần hỏi **liên tục có cạnh u–v hay không** và n không quá lớn, ma trận có lợi thế truy cập trực tiếp. Tuy nhiên danh sách kề dạng set cũng có tra cứu cạnh \(O(1)\) kỳ vọng, nên ma trận không phải lựa chọn duy nhất cho truy vấn thành viên nhanh.

Cần phân tích cả **mẫu truy vấn** và **kiểu đồ thị**, không chỉ đếm đỉnh và cạnh.

### 7.2. Một ví dụ chênh lệch quy mô

Giả sử n=10.000 đỉnh và m=20.000 cạnh vô hướng, không khuyên.

- Danh sách kề lưu khoảng n mục đỉnh và 2m=40.000 mục hàng xóm, tức số mục chính tỷ lệ khoảng 50.000.
- Ma trận đầy đủ cần \(n^2=100.000.000\) ô, dù chỉ có 40.000 ô đánh dấu có cạnh đối với ma trận đối xứng.
- Nếu lý tưởng mỗi ô chỉ cần 1 bit, ma trận bit nén có khoảng 100 triệu bit, tương đương khoảng 12,5 MB **chỉ cho bit** (không kể cấu trúc phụ).
- Nếu mỗi ô là một byte, riêng dữ liệu ô đã khoảng 100 MB; nếu là các đối tượng/khung list Python, bộ nhớ thực có thể lớn hơn đáng kể.

Không nên suy kích thước RAM chính xác của một ma trận Python list-of-lists từ \(n^2\) rồi nhân một giá trị tùy ý. Cách lưu bit nén, mảng số hoặc đối tượng động có hằng số bộ nhớ rất khác nhau.

## 8. BFS: cùng phép duyệt, chi phí khác do biểu diễn

**BFS (Breadth-First Search, duyệt theo chiều rộng)** khám phá các đỉnh theo số cạnh từ điểm bắt đầu. Trong đồ thị không trọng số, BFS có thể tính **khoảng cách ngắn nhất theo số cạnh** từ một đỉnh nguồn đến mọi đỉnh đạt tới được.

BFS dùng một **hàng đợi (queue)**, một tập đánh dấu đã thăm và cách lấy hàng xóm.

### 8.1. BFS trên danh sách kề

~~~python
from collections import deque


def bfs_adjacency_list(
    adj: dict[str, list[str]], start: str
) -> list[str]:
    if start not in adj:
        raise ValueError("Đỉnh bắt đầu không tồn tại")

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


example_adj = {
    "A": ["B", "C"],
    "B": ["A", "C"],
    "C": ["A", "B", "D"],
    "D": ["C"],
    "E": [],
}

assert bfs_adjacency_list(example_adj, "A") == ["A", "B", "C", "D"]
assert bfs_adjacency_list(example_adj, "E") == ["E"]
~~~

Ở đây, danh sách hàng xóm được **cho trước theo thứ tự cố định**, nên kết quả duyệt có thứ tự xác định. Nếu thay bằng set, thứ tự duyệt có thể khác. BFS từ A không đi tới E vì E là đỉnh cô lập; điều đó không có nghĩa E bị bỏ khỏi tập đỉnh.

**Phân tích:** Mỗi đỉnh đạt tới được được đưa vào queue đúng một lần, nhờ đánh dấu ngay lúc enqueue. Mỗi mục hàng xóm của đỉnh đã lấy khỏi queue được duyệt một lần. Nếu chạy BFS từ từng đỉnh chưa thăm để duyệt toàn đồ thị, chi phí:

\[
T_{\mathrm{BFS,list}}\in O(n+m).
\]

Với đồ thị vô hướng, mỗi cạnh hiện hai lần trong các danh sách nhưng \(2m\) vẫn là \(O(m)\). Bộ nhớ bổ sung của queue và visited là \(O(n)\) trong trường hợp xấu nhất, chưa tính đầu ra dài tối đa n phần tử.

### 8.2. BFS trên ma trận kề

~~~python
from collections import deque


def bfs_adjacency_matrix(
    matrix: list[list[bool]], start: int
) -> list[int]:
    n = len(matrix)
    if not 0 <= start < n:
        raise ValueError("Chỉ số bắt đầu không hợp lệ")
    if any(len(row) != n for row in matrix):
        raise ValueError("Ma trận không vuông")

    visited = {start}
    queue = deque([start])
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        # Không có danh sách hàng xóm trực tiếp:
        # phải xét tất cả n cột ở hàng u.
        for v in range(n):
            if matrix[u][v] and v not in visited:
                visited.add(v)
                queue.append(v)

    return order


matrix_bool = adjacency_list_to_matrix(vertices, adj)
indices = bfs_adjacency_matrix(matrix_bool, 0)
assert [vertices[i] for i in indices] == ["A", "B", "C", "D"]
assert bfs_adjacency_matrix(matrix_bool, 4) == [4]
~~~

Để khám phá một đỉnh u, code phải quét toàn bộ n ô của hàng u kể cả khi u có bậc 1. Nếu r đỉnh đạt tới được từ start, chi phí quét hàng là \(O(rn)\); trong trường hợp xấu nhất r=n, chi phí \(O(n^2)\).

Với duyệt **toàn đồ thị**, ma trận có thời gian \(O(n^2)\) trong mô hình một phép kiểm tra ô có chi phí hằng số. BFS vẫn đúng về tập đỉnh đạt tới và khoảng cách theo số cạnh; **chỉ chi phí duyệt hàng xóm khác**.

### 8.3. Khoảng cách ngắn nhất của BFS

Nếu cần khoảng cách, khi phát hiện v lần đầu từ u, đặt:

\[
dist[v]=dist[u]+1.
\]

Với đồ thị ví dụ, tính từ A:

| Đỉnh | dist từ A |
| --- | ---: |
| A | 0 |
| B | 1 |
| C | 1 |
| D | 2 |
| E | Không đạt tới |

Có thể dùng giá trị None hoặc một sentinel được quy định rõ cho E thay vì tự gán khoảng cách 0. Trong bài toán **có trọng số không đồng đều**, BFS thông thường không còn đảm bảo tìm đường có **tổng trọng số nhỏ nhất**, vì BFS chỉ tối ưu số cạnh. Khi đó cần thuật toán phù hợp như Dijkstra cho trọng số không âm hoặc phương pháp khác theo điều kiện bài toán.

## 9. DFS và bài toán thành phần liên thông

**DFS (Depth-First Search, duyệt theo chiều sâu)** đi sâu theo một nhánh trước khi quay lại. Tương tự BFS, DFS chỉ cần biết **các hàng xóm của đỉnh hiện tại**, nên cả hai biểu diễn đều sử dụng được.

### 9.1. DFS với danh sách kề

Một bản lặp dùng ngăn xếp:

~~~python
def dfs_adjacency_list(
    adj: dict[str, list[str]], start: str
) -> list[str]:
    if start not in adj:
        raise ValueError("Đỉnh bắt đầu không tồn tại")

    visited = set()
    stack = [start]
    order = []

    while stack:
        u = stack.pop()
        if u in visited:
            continue

        visited.add(u)
        order.append(u)

        # Đẩy ngược thứ tự để đỉnh đứng trước trong
        # danh sách được duyệt trước khi dùng stack LIFO.
        for v in reversed(adj[u]):
            if v not in visited:
                stack.append(v)

    return order


assert dfs_adjacency_list(example_adj, "A") == ["A", "B", "C", "D"]
assert dfs_adjacency_list(example_adj, "E") == ["E"]
~~~

Mỗi đỉnh được xử lý khi **lấy ra lần đầu chưa thăm**; mỗi danh sách hàng xóm được duyệt một lần khi đỉnh được xử lý. Vì một đỉnh có thể được đẩy vào stack nhiều lần trước khi đánh dấu lúc pop, stack có thể chứa tới \(O(m)\) mục trong trường hợp xấu; tổng thời gian vẫn \(O(n+m)\) với đồ thị biểu diễn bằng các danh sách kề và các thao tác set có chi phí trung bình phù hợp.

Một bản DFS đệ quy có thể có stack lời gọi sâu tới \(O(n)\), và trong Python có giới hạn độ sâu đệ quy thực tế. **Không nên kết luận DFS luôn dùng \(O(1)\) bộ nhớ** chỉ vì chương trình có ít biến điều khiển.

### 9.2. Thành phần liên thông và đỉnh cô lập

Trong đồ thị **vô hướng**, một **thành phần liên thông** là một tập đỉnh tối đại trong đó mọi cặp đỉnh đều có đường đi nối với nhau. Với ví dụ:

\[
\{\{A,B,C,D\},\{E\}\}.
\]

Có hai thành phần: nhóm A-B-C-D và đỉnh E tự nó tạo một thành phần một đỉnh.

Ta có thể chạy BFS từ mỗi đỉnh chưa thăm:

~~~python
from collections import deque


def connected_components(
    adj: dict[str, list[str]],
) -> list[list[str]]:
    visited = set()
    components = []

    for start in adj:
        if start in visited:
            continue

        queue = deque([start])
        visited.add(start)
        component = []

        while queue:
            u = queue.popleft()
            component.append(u)

            for v in adj[u]:
                if v not in visited:
                    visited.add(v)
                    queue.append(v)

        components.append(component)

    return components


assert connected_components(example_adj) == [
    ["A", "B", "C", "D"],
    ["E"],
]
~~~

Với danh sách kề, duyệt toàn bộ n đỉnh và 2m mục hàng xóm tốn \(O(n+m)\). Với ma trận kề đầy đủ, nếu quét n ô cho mỗi đỉnh, độ phức tạp \(O(n^2)\). Nếu thiếu mục đỉnh E trong danh sách kề, thuật toán có thể **âm thầm mất một thành phần** — lỗi mô hình dữ liệu, không phải lỗi logic BFS.

**Lưu ý:** Với đồ thị có hướng, “thành phần liên thông” cần được xác định theo nghĩa **liên thông yếu** hay **liên thông mạnh**. Hàm trên được thiết kế cho đồ thị vô hướng; không được áp nó nguyên dạng để tính thành phần liên thông mạnh của một đồ thị có hướng.

### 9.3. Khi nào hai thứ tự duyệt khác nhau vẫn đúng?

Tùy thứ tự hàng xóm, BFS từ A có thể trả A, C, B, D thay vì A, B, C, D. DFS cũng có thể trả A, C, D, B hoặc một thứ tự khác. Đối với mục tiêu tìm **tập đỉnh đạt tới**, các thứ tự này đều hợp lệ.

Nếu yêu cầu đầu ra là **thứ tự duyệt xác định**, chẳng hạn để tạo kết quả kiểm thử ổn định, phải chỉ rõ quy tắc sắp xếp hàng xóm hoặc thứ tự đỉnh. Việc sắp xếp hàng xóm có **chi phí bổ sung**, không nên vô tình đưa vào thuật toán rồi vẫn giữ nguyên công thức thời gian mà không giải thích.

## 10. Đồ thị có hướng: hàng xóm đi ra và đi vào

Đối với một đồ thị có hướng:

\[
E=\{(A,B),(B,A),(B,C),(C,C)\}
\]

trên tập đỉnh \(\{A,B,C,D\}\), ta có cung A→B, B→A, B→C và **khuyên C→C**. D là đỉnh cô lập.

Danh sách kề **đi ra**:

~~~text
A: [B]
B: [A, C]
C: [C]
D: []
~~~

Ma trận theo thứ tự A, B, C, D:

|     | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| **A** | 0 | 1 | 0 | 0 |
| **B** | 1 | 0 | 1 | 0 |
| **C** | 0 | 0 | 1 | 0 |
| **D** | 0 | 0 | 0 | 0 |

Điểm khác với đồ thị vô hướng:

- Có cung A→B **không bắt buộc** B→A; ở ví dụ này cả hai cùng có là do tập cạnh đã liệt kê riêng.
- Mỗi cung được lưu **một lần** trong danh sách đi ra thông thường, nên tổng mục hàng xóm là m.
- Đường chéo M[C][C] bằng 1 do khuyên C→C.
- Một ma trận có hướng **có thể tình cờ đối xứng**, nếu mọi cung đều có cung ngược chiều; tính đối xứng không tự đổi ngữ nghĩa “có hướng” thành “vô hướng”.

### 10.1. Bậc vào khác bậc ra

Bậc ra tương ứng với số phần tử trong danh sách đi ra, còn bậc vào cần đếm những cung có đích là u.

| Đỉnh | Bậc ra | Bậc vào |
| --- | ---: | ---: |
| A | 1 | 1 |
| B | 2 | 1 |
| C | 1 | 2 |
| D | 0 | 0 |

Cung C→C đóng góp **1 cho bậc ra và 1 cho bậc vào** của C. Tổng bậc ra = tổng bậc vào = 4 = m.

Với ma trận, tính bậc ra bằng tổng hàng và bậc vào bằng tổng cột mất \(O(n)\) cho một đỉnh nếu không lưu trước thống kê. Với danh sách kề chỉ lưu cạnh đi ra, tính bậc ra là kích thước danh sách; muốn liệt kê **tất cả nguồn có cung đi vào u** thường phải duyệt các danh sách khác, có thể tốn \(O(n+m)\). Nếu thao tác theo chiều đi vào được dùng nhiều, có thể lưu thêm **danh sách kề ngược (reverse adjacency)**.

### 10.2. Danh sách kề ngược

~~~python
out_adj = {
    "A": ["B"],
    "B": ["A", "C"],
    "C": ["C"],
    "D": [],
}

in_adj = {u: [] for u in out_adj}
for u, neighbors in out_adj.items():
    for v in neighbors:
        in_adj[v].append(u)

assert set(in_adj["C"]) == {"B", "C"}
assert in_adj["D"] == []
~~~

Lưu cả hướng đi ra và hướng đi vào cần **thêm bộ nhớ \(O(n+m)\)** và phải giữ hai cấu trúc đồng bộ khi thêm/xóa cung. Đây là đánh đổi giữa bộ nhớ và hiệu năng truy vấn, tương tự việc cơ sở dữ liệu tạo thêm chỉ mục cho những chiều truy vấn khác nhau.

### 10.3. Đồ thị có hướng và duyệt

BFS/DFS trên danh sách kề đi ra chỉ đi theo **chiều cung**. Từ C trong ví dụ trên, không thể đi ngược C→B vì không có cung C→B; từ B có thể tới C. Nếu muốn kiểm tra **liên thông yếu**, cần coi mỗi cung như một cạnh vô hướng hoặc dùng cấu trúc thích hợp. Nếu muốn tìm **thành phần liên thông mạnh**, có thể dùng các thuật toán chuyên biệt như Kosaraju hoặc Tarjan.

**Đổi hướng đồ thị là thay bài toán**, không chỉ thay cấu trúc lưu trữ.

## 11. Đồ thị có trọng số và quy tắc biểu diễn cạnh vắng mặt

### 11.1. Danh sách kề có trọng số

Ví dụ một mạng ba địa điểm A, B, C, với cạnh vô hướng A–B trọng số 5 và A–C trọng số 0:

~~~python
weighted_adj = {
    "A": [("B", 5), ("C", 0)],
    "B": [("A", 5)],
    "C": [("A", 0)],
}

assert ("C", 0) in weighted_adj["A"]
~~~

Mỗi mục gồm **đỉnh đích và trọng số**. Nếu đồ thị đơn, có thể dùng dictionary như Adj[A] = {B: 5, C: 0}; nếu có thể có nhiều cạnh A–B với trọng số khác nhau, dictionary một giá trị sẽ không đủ.

### 11.2. Ma trận trọng số dùng None cho cạnh vắng mặt

~~~python
weighted_matrix = [
    [None, 5,    0],
    [5,    None, None],
    [0,    None, None],
]

assert weighted_matrix[0][2] == 0      # Cạnh AC trọng số 0.
assert weighted_matrix[1][2] is None  # Không có cạnh BC.
~~~

Một phép kiểm tra cạnh đúng là **weighted_matrix[i][j] is not None**, không phải dựa trên truthiness của ô. Nếu viết điều kiện “if weighted_matrix[i][j]” trong Python, cạnh trọng số 0 có thể bị bỏ qua, làm sai kết quả thuật toán đường đi.

### 11.3. Trọng số âm và các thuật toán đường đi

Biểu diễn dữ liệu không tự cấm trọng số âm; ta có thể lưu -3 trong danh sách hoặc ma trận. Nhưng **Dijkstra chuẩn yêu cầu trọng số cạnh không âm** để bảo đảm tính đúng. Nếu có trọng số âm, cần xem xét thuật toán khác như Bellman–Ford khi những điều kiện tương ứng được đáp ứng; chu trình âm còn đặt ra các vấn đề khác về việc có tồn tại khoảng cách ngắn nhất hữu hạn hay không.

Không nên xử lý vấn đề trọng số âm bằng cách “đổi số âm thành 0” hoặc “bỏ cạnh” để dùng Dijkstra, trừ khi đó là một biến đổi được đặc tả và chứng minh bảo toàn kết quả cần tìm.

### 11.4. Giá trị vô cực trong ma trận khoảng cách

Trong nhiều thuật toán, ma trận khoảng cách \(D[i][j]\) có thể bắt đầu bằng:

- \(D[i][i]=0\), vì đường đi rỗng từ một đỉnh về chính nó có tổng trọng số 0.
- \(D[i][j]=w(i,j)\) nếu có cạnh trực tiếp thích hợp.
- \(D[i][j]=+\infty\) nếu chưa biết đường đi nào.

**Ma trận khoảng cách không đồng nhất với ma trận kề.** Đường chéo 0 trong \(D\) không có nghĩa tồn tại khuyên trọng số 0 trong đồ thị, và \(D[i][j]=5\) có thể xuất phát từ một đường đi nhiều cạnh sau khi chạy thuật toán.

Khi dùng vô cực làm sentinel, phải xét kiểu số và phép so sánh; ví dụ phép cộng với vô cực và các giá trị NaN có quy tắc khác nhau trong từng ngôn ngữ.

## 12. Đa đồ thị, cạnh song song và khuyên

Một **đa đồ thị** có thể chứa nhiều cạnh giữa cùng hai đỉnh. Ví dụ A và B nối bằng hai tuyến cáp vật lý khác nhau:

~~~text
A === đường 1 === B
A === đường 2 === B
~~~

Nếu dùng danh sách kề thông thường:

~~~text
A: [B, B]
B: [A, A]
~~~

hai mục B ở Adj[A] có thể biểu thị **hai cạnh khác nhau**, nhưng cần thêm ID cạnh nếu muốn phân biệt độ trễ, nhà cung cấp hoặc trạng thái từng tuyến. Nếu chuyển sang **ma trận nhị phân** M[A][B]=1 thì thông tin “có hai cạnh” bị mất.

### 12.1. Ma trận số lượng cạnh

Một cách biểu diễn đa đồ thị là:

\[
C[i][j]=\text{số cạnh từ }v_i\text{ tới }v_j.
\]

Với hai cạnh vô hướng A–B, ta có C[A][B]=C[B][A]=2. Nhưng ma trận số lượng **không giữ trọng số và ID riêng của từng cạnh**. Nếu cần nhiều thuộc tính độc lập, ô ma trận có thể phải lưu một tập/list các bản ghi cạnh; đây không còn là ma trận số đơn giản.

### 12.2. Khuyên và quy ước bậc

Với đồ thị vô hướng có khuyên u–u, bậc \(\deg(u)\) theo quy ước chuẩn tăng **2** cho mỗi khuyên. Nếu danh sách kề lưu một khuyên bằng một mục u, lấy len(Adj[u]) làm bậc sẽ **không đúng** theo quy ước ấy; có thể phải lưu hai incidences hoặc tính bậc theo quy tắc riêng.

Với ma trận nhị phân có M[u][u]=1, tổng hàng không tự cho bậc vô hướng chuẩn khi có khuyên. Một công thức cần điều chỉnh theo cách mã hóa khuyên; ví dụ nếu mỗi khuyên chỉ biểu diễn bằng 1 trên đường chéo:

\[
\deg(u)=\sum_{v\ne u}M[u][v]+2M[u][u]
\]

trong đồ thị vô hướng không có cạnh song song.

**Bài học:** Phải nói rõ ma trận/danh sách đang mã hóa **quan hệ kề**, **số cạnh**, hay **các lần cạnh chạm đỉnh (incidences)**. Những biểu diễn này không tương đương trong mọi kiểu đồ thị.

## 13. Thưa và dày: khi nào ma trận đáng giá?

Với đồ thị vô hướng đơn không khuyên, định nghĩa mật độ:

\[
\rho=\frac{2m}{n(n-1)},\qquad n\geq2.
\]

Khi \(\rho\) gần 0, đồ thị thưa; khi gần 1, đồ thị gần đầy đủ. Với đồ thị có hướng đơn không khuyên, mẫu số là \(n(n-1)\) và tử số là m. Với n<2, công thức mật độ trên không xác định vì mẫu số bằng 0; ứng dụng cần quy ước riêng cho trường hợp này.

### 13.1. So sánh theo số ô/mục lưu

Với ma trận vô hướng đầy đủ, ta lưu \(n^2\) ô dù có bao nhiêu cạnh. Với danh sách kề, ta lưu n mục đỉnh và khoảng 2m mục hàng xóm.

Nếu \(m=\Theta(n)\), danh sách kề có bộ nhớ \(\Theta(n)\), còn ma trận vẫn \(\Theta(n^2)\).

Nếu \(m=\Theta(n^2)\), **cả hai** có thể cần \(\Theta(n^2)\) đơn vị lưu trữ theo bậc tiệm cận. Nhưng điều đó không chứng minh chúng chiếm đúng số byte như nhau; list, set, ma trận bit, mảng số và các bản ghi cạnh có hằng số rất khác.

### 13.2. Không có ngưỡng lựa chọn cố định

Có người dùng quy tắc “mật độ trên 50% thì chuyển sang ma trận”, nhưng đây không phải định lý phổ quát. Điểm giao bộ nhớ phụ thuộc:

- Một mục hàng xóm lưu bao nhiêu byte và có metadata không?
- Ma trận dùng bit, byte, int, float hay đối tượng?
- Có cần thêm ma trận trọng số, chỉ mục đỉnh, bảng nhãn hoặc cấu trúc dự phòng?
- Ứng dụng chủ yếu **liệt kê hàng xóm** hay **hỏi có cạnh**?
- Đồ thị có thêm/xóa đỉnh liên tục không?
- Dữ liệu có vừa trong RAM/cache/GPU hay phải xử lý theo khối?

Có thể dùng n, m và số byte đo thực tế để ước lượng; sau đó benchmark trên **cùng loại truy vấn và cùng môi trường**.

### 13.3. Ma trận kề dạng bitset

Một biến thể lưu mỗi hàng thành một **bitset**; phần tử 1 chỉ cạnh có mặt. Khi xử lý những thao tác như giao của tập hàng xóm \(N(u)\cap N(v)\), có thể dùng phép AND bitset trên nhiều bit cùng lúc, giúp tăng tốc một số thuật toán đồ thị dày.

Tuy nhiên, với n rất lớn và m rất nhỏ, bitset vẫn cần khoảng \(n^2\) bit. Danh sách kề thường tiết kiệm hơn trong bài toán đồ thị thưa.

## 14. Thêm, xóa và cập nhật đồ thị động

Đồ thị động là đồ thị có thể thay đổi đỉnh hoặc cạnh khi chương trình chạy. Lựa chọn biểu diễn cần tính tới **tần suất và loại cập nhật**.

### 14.1. Cập nhật cạnh vô hướng bằng set

~~~python
def add_undirected_edge(
    adj: dict[str, set[str]], u: str, v: str
) -> None:
    if u not in adj or v not in adj:
        raise ValueError("Đỉnh không tồn tại")
    if u == v:
        raise ValueError("Không cho khuyên")

    adj[u].add(v)
    adj[v].add(u)


def remove_undirected_edge(
    adj: dict[str, set[str]], u: str, v: str
) -> None:
    if u not in adj or v not in adj:
        raise ValueError("Đỉnh không tồn tại")
    if u == v:
        raise ValueError("Không cho khuyên")

    # discard không báo lỗi nếu cạnh không có.
    adj[u].discard(v)
    adj[v].discard(u)


small = {"A": set(), "B": set(), "C": set()}
add_undirected_edge(small, "A", "B")
assert small["A"] == {"B"}
assert small["B"] == {"A"}
remove_undirected_edge(small, "A", "B")
assert small["A"] == set()
assert small["B"] == set()
~~~

Trong mô hình thao tác hash kỳ vọng \(O(1)\), mỗi lần add/discard cho set có chi phí kỳ vọng hằng số. Code kiểm tra hai đỉnh trước khi cập nhật, nhưng trong hệ thống **đa luồng**, vẫn phải có cơ chế đồng bộ hoặc giao dịch nếu cần bảo đảm không có trạng thái trung gian bất đối xứng bị quan sát.

### 14.2. Thêm và xóa đỉnh

Với danh sách kề, thêm đỉnh cô lập bằng cách tạo một mục với danh sách/set rỗng thường đơn giản. Xóa một đỉnh u cần xóa **các cạnh liên quan** trong những danh sách khác, có thể đòi quét nhiều mục và bảo đảm đỉnh không còn được tham chiếu.

Với ma trận, thêm đỉnh đòi thêm một hàng và một cột; xóa đỉnh đòi bỏ hàng/cột hoặc dùng **tombstone** đánh dấu đỉnh không hoạt động. Tombstone tránh dịch chỉ số ngay lập tức nhưng làm ma trận còn chứa các hàng/cột không sử dụng, nên cần chính sách dọn dẹp và phân biệt ID logic với vị trí vật lý.

### 14.3. Những lỗi khi cập nhật

- Thêm cạnh vô hướng ở Adj[u] nhưng quên Adj[v].
- Xóa đỉnh khỏi danh sách khóa nhưng không xóa nó khỏi danh sách hàng xóm.
- Đổi thứ tự vertices nhưng không đổi hàng/cột matrix.
- Thêm cạnh trùng vào list dù đặc tả là đồ thị đơn.
- Dùng cùng một list hàng cho nhiều đỉnh do tham chiếu được chia sẻ.
- Cho phép cập nhật dữ liệu đồ thị trong lúc BFS đang chạy mà không xác định **tính nhất quán của snapshot**.

Nếu đồ thị được cập nhật liên tục, phải xác định mỗi thuật toán đọc một snapshot cố định hay chấp nhận cấu trúc thay đổi trong lúc duyệt. Một phép duyệt trên dữ liệu không nhất quán có thể không biểu diễn bất kỳ đồ thị hợp lệ nào.

## 15. Chọn biểu diễn cho các thuật toán đồ thị

Nhiều thuật toán chỉ yêu cầu các thao tác trừu tượng: “lấy hàng xóm của u”, “kiểm tra cạnh u–v”, “lấy trọng số”, “duyệt các đỉnh”. Cùng thuật toán có thể hiện thực trên hai biểu diễn, nhưng **chi phí của từng thao tác phụ thuộc biểu diễn**.

### 15.1. Bảng định hướng theo bài toán

| Bài toán hoặc thuật toán | Cấu trúc thường thuận lợi | Lý do |
| --- | --- | --- |
| BFS/DFS trên đồ thị thưa | Danh sách kề | Chỉ duyệt các cạnh thực có; \(O(n+m)\) |
| Thành phần liên thông vô hướng | Danh sách kề | Quét toàn bộ đỉnh/cạnh \(O(n+m)\) |
| Sắp xếp tô pô của DAG | Danh sách kề | Duyệt cung và cập nhật bậc vào \(O(n+m)\) |
| Dijkstra với heap và trọng số không âm | Danh sách kề có trọng số | Thích hợp khi m không quá lớn; thường \(O((n+m)\log n)\) |
| Dijkstra chọn đỉnh min bằng quét mảng | Ma trận hoặc danh sách phù hợp | Có thể đạt \(O(n^2)\), hữu ích ở một số đồ thị dày |
| Floyd–Warshall cho mọi cặp đường đi ngắn nhất | Ma trận khoảng cách | Quy hoạch động trên cặp đỉnh, \(O(n^3)\) thời gian, \(O(n^2)\) bộ nhớ |
| Kiểm tra có cạnh giữa nhiều cặp | Ma trận hoặc danh sách kề dạng set | Ma trận \(O(1)\) trực tiếp; set \(O(1)\) kỳ vọng |
| Giao của nhiều tập hàng xóm trên đồ thị dày | Ma trận bitset | Phép AND bitset xử lý nhiều bit song song |
| Thêm/xóa cạnh thường xuyên trên đồ thị thưa | Danh sách kề dạng set/dict | Không phải cấp ma trận \(n^2\) |
| Có nhiều đỉnh nhưng rất ít cạnh | Danh sách kề hoặc cấu trúc thưa chuyên dụng | Tránh lưu các cặp không có cạnh |

Những cận trên dựa trên **mô hình RAM** và các thuật toán/kiểu dữ liệu được nêu; việc chọn chính xác còn phụ thuộc loại truy vấn, kiểu nhãn, độ dài trọng số, bố trí dữ liệu và yêu cầu hệ thống.

### 15.2. Dijkstra: hiệu năng đến từ cấu trúc hỗ trợ

Với trọng số không âm, Dijkstra có thể dùng **hàng đợi ưu tiên (min-heap)** và danh sách kề:

- Lấy đỉnh có khoảng cách tạm thời nhỏ nhất từ heap.
- Duyệt các cạnh đi ra từ đỉnh đó.
- Thử cập nhật khoảng cách các hàng xóm.

Một cận trên thông dụng khi dùng binary heap với danh sách kề cho đồ thị có n đỉnh, m cung là:

\[
O((n+m)\log(n+1)).
\]

Ở bản đơn giản dùng **mảng** để chọn đỉnh có khoảng cách nhỏ nhất, mỗi lượt tìm min cần quét n giá trị; tổng n lượt có thể tốn \(O(n^2)\). Khi đồ thị dày với \(m=\Theta(n^2)\), cách \(O(n^2)\) có thể cạnh tranh tốt về bậc với một bản heap dùng \(O(m\log n)\).

**Không nhầm**: chỉ đổi danh sách kề thành ma trận không tự tạo ra thuật toán Dijkstra tốt hơn. Chi phí phụ thuộc **cả cách lấy đỉnh min, cách duyệt cạnh và biểu diễn đồ thị**.

### 15.3. Floyd–Warshall và ma trận khoảng cách

Floyd–Warshall dùng quy hoạch động:

\[
D^{(k)}[i][j]
=\min\left(D^{(k-1)}[i][j],
D^{(k-1)}[i][k]+D^{(k-1)}[k][j]\right).
\]

Thuật toán xét mọi cặp i,j qua các đỉnh trung gian và có thời gian \(O(n^3)\) với ba vòng lặp theo đỉnh. **Ma trận khoảng cách** là cách biểu diễn trực tiếp các trạng thái trung gian. Ngay cả khi đồ thị gốc là danh sách kề, thuật toán vẫn có thể tạo ma trận khoảng cách để chạy.

Nếu tồn tại chu trình trọng số âm đạt tới theo phạm vi thích hợp, khái niệm khoảng cách ngắn nhất có thể không hữu hạn; cần phát hiện/xử lý theo mục tiêu bài toán, không chỉ lấy kết quả ma trận như những khoảng cách hợp lệ.

### 15.4. Ma trận kề và đếm số lối đi

Với ma trận kề nhị phân của đồ thị, khi xem 0/1 là các số nguyên thông thường:

\[
(M^2)[i][j]=\sum_kM[i][k]M[k][j]
\]

đếm số **walk** dài đúng 2 cạnh từ đỉnh i đến đỉnh j trong mô hình đồ thị đơn. Tổng quát, \((M^k)[i][j]\) đếm số walk dài k cạnh; một walk có thể đi qua lại đỉnh hoặc cạnh. **Walk** không nhất thiết là **đường đi đơn (simple path)**.

Trong đồ thị vô hướng đơn không khuyên, số tam giác có thể tính:

\[
\#\text{triangles}=\frac{\operatorname{tr}(M^3)}6.
\]

Mỗi tam giác được đếm 6 lần trong tổng đường chéo của \(M^3\): 3 lựa chọn đỉnh bắt đầu và 2 hướng đi. Với ví dụ A–B–C là tam giác duy nhất nên số tam giác bằng 1.

Công thức này hữu ích để hiểu **phép nhân ma trận liên hệ cấu trúc đồ thị thế nào**. Không nhất thiết dùng phép nhân ma trận thông thường là cách nhanh nhất để đếm tam giác trên đồ thị thưa; chọn thuật toán còn phụ thuộc m, n, kiểu dữ liệu và phần cứng.

### 15.5. Dữ liệu lớn: CSR và CSC

Với đồ thị thưa có hàng triệu đỉnh/cạnh, một cấu trúc hiệu quả hơn dictionary chứa nhiều đối tượng có thể là **CSR (Compressed Sparse Row)**:

- Mảng **offsets** dài n+1: bắt đầu và kết thúc vùng hàng xóm của từng đỉnh.
- Mảng **neighbors** dài m với đồ thị có hướng, hoặc khoảng 2m với đồ thị vô hướng lưu hai chiều.
- Có thể có mảng **weights** tương ứng.

Ví dụ với một đồ thị có hướng:

~~~text
0 -> [1, 2]
1 -> [2]
2 -> []
3 -> [0]

offsets: [0, 2, 3, 3, 4]
neighbors: [1, 2, 2, 0]
~~~

Hàng xóm của đỉnh i nằm trong đoạn:

\[
neighbors[offsets[i]:offsets[i+1]].
\]

CSR vẫn là biểu diễn **theo danh sách cạnh kề**, nhưng dữ liệu được đóng gói thành các mảng liên tục thay vì nhiều đối tượng danh sách. Nó phù hợp cho đồ thị thưa **ít thay đổi**, duyệt cạnh hàng loạt và một số ứng dụng tính toán số/GPU.

Nhược điểm: chèn một cạnh mới vào giữa mảng neighbors có thể phải dịch nhiều phần tử và cập nhật offsets. **CSC (Compressed Sparse Column)** tổ chức theo cột, thuận tiện cho một số thao tác trên cạnh đi vào. Cần phân biệt **ma trận thưa lưu theo CSR/CSC** với **ma trận kề đầy đủ n×n**: chúng có mô hình lưu trữ và chi phí khác nhau.

## 16. Liên hệ với hệ điều hành, mạng, cơ sở dữ liệu và ứng dụng thực tế

### 16.1. Quản lý phụ thuộc gói phần mềm

Giả sử có các tác vụ BuildCore, BuildUI, TestUI và Deploy. Một quy ước hướng cung là:

~~~text
BuildCore --> BuildUI --> TestUI --> Deploy
       \-----------------> TestUI
~~~

Nếu cung \(u\to v\) nghĩa là **u phải hoàn tất trước v**, các thuật toán sắp xếp tô pô giúp tìm thứ tự thực thi hợp lệ khi đồ thị là DAG (đồ thị có hướng không chu trình).

Trong ứng dụng build, số phụ thuộc thường nhỏ so với mọi cặp tác vụ có thể tồn tại, nên danh sách kề thuận lợi. Hơn nữa, hệ thống cần duyệt “tác vụ nào được mở khóa sau khi u xong?” — chính là duyệt cạnh đi ra.

**Đặc biệt:** nếu quy ước cung là “u phụ thuộc vào v” thì hướng cung ngược lại. Thuật toán chỉ đúng khi định nghĩa hướng được nhất quán trong dữ liệu và lúc giải thích kết quả.

### 16.2. Sơ đồ mạng và định tuyến

Trong mạng, đỉnh có thể là router hoặc thiết bị; cạnh có thể là liên kết vật lý hoặc logic. Trọng số có thể là độ trễ, chi phí định tuyến hoặc một chỉ số riêng. Nhiều tuyến cáp song song giữa hai router có thể yêu cầu **đa đồ thị kèm ID liên kết**, thay vì ma trận nhị phân chỉ nói “có kết nối”.

Các thao tác thường gặp:

- Lấy hàng xóm trực tiếp của router để xem tuyến ra.
- Kiểm tra khả đạt khi một kết nối mất.
- Tính đường đi ít cạnh hoặc đường đi theo chi phí.
- Cập nhật cạnh khi topology thay đổi.

Với mạng lớn và thưa, danh sách kề/CSR thường thuận lợi cho duyệt, trong khi một ma trận bitset có thể hợp lý cho một vùng nhỏ cần kiểm tra kết nối dày. Không được đồng nhất “có cạnh trong đồ thị” với “thực tế có thể gửi được thông điệp ngay”: chính sách firewall, trạng thái đường truyền và giao thức có thể cần mô hình thêm.

### 16.3. Quan hệ theo dõi trên mạng xã hội

Một quan hệ A theo dõi B là cung có hướng A→B. Việc xem “A đang theo dõi ai?” tương ứng với danh sách đi ra; “ai theo dõi B?” là truy vấn cạnh đi vào. Nếu cả hai truy vấn phổ biến, hệ thống có thể duy trì **hai chỉ mục** hoặc hai hướng ánh xạ.

Với hàng triệu người dùng, hầu hết người dùng không theo dõi tất cả những người khác. Một ma trận n×n đầy đủ sẽ có rất nhiều ô 0. Cấu trúc thưa hoặc chỉ mục DB thường thích hợp hơn. Tuy vậy, dữ liệu quyền riêng tư và trạng thái tài khoản còn đặt ra các quy tắc truy cập không được suy chỉ từ hình học của đồ thị.

### 16.4. Cơ sở dữ liệu quan hệ và bảng cạnh

Một cách lưu đồ thị có hướng trong cơ sở dữ liệu quan hệ là bảng:

~~~sql
CREATE TABLE graph_edges (
    source_id BIGINT NOT NULL,
    target_id BIGINT NOT NULL,
    weight DOUBLE PRECISION,
    PRIMARY KEY (source_id, target_id)
);
~~~

Cấu trúc này mô tả **một cung cho mỗi cặp source_id,target_id** trong ví dụ, nên PRIMARY KEY trên cặp không cho phép cạnh song song. Nếu cần đa đồ thị, có thể dùng **edge_id** riêng và thay ràng buộc khóa theo đặc tả. Nếu bảng đỉnh tồn tại, nên dùng ràng buộc khóa ngoại phù hợp để ngăn cạnh trỏ tới đỉnh không tồn tại.

Chỉ mục theo source_id giúp tìm các cung đi ra nhanh hơn so với quét toàn bảng trong nhiều hệ CSDL; để tìm cung đi vào nhanh, có thể cần chỉ mục theo target_id. **Bảng cạnh trong DB không bắt buộc được lưu vật lý như một danh sách kề**; các chỉ mục và kế hoạch truy vấn mới quyết định cách dữ liệu được truy cập.

### 16.5. Đồ thị chờ tài nguyên trong hệ điều hành

Một mô hình **wait-for graph** có thể đặt các tiến trình làm đỉnh; cung P→Q biểu thị P đang đợi tài nguyên do Q giữ. Trong những mô hình tài nguyên phù hợp, chu trình chờ có thể chỉ ra bế tắc cần điều tra. Tuy nhiên, khi có nhiều loại tài nguyên, nhiều bản sao hoặc quy tắc cấp phát phức tạp, việc phát hiện deadlock cần mô hình đầy đủ hơn, không thể khẳng định mọi chu trình của mọi đồ thị quan hệ đều là deadlock thật.

Đồ thị chờ có thể thay đổi liên tục khi hệ điều hành cấp/thu hồi tài nguyên. Danh sách kề động thuận tiện cho thay đổi cạnh; một ma trận kề nhỏ có thể thuận tiện cho phân tích một snapshot với số tiến trình đã được giới hạn.

### 16.6. Lưới, bản đồ và đường đi

Một lưới n ô có mỗi ô kề tối đa bốn ô theo quy tắc đi lên/xuống/trái/phải. Tổng số cạnh chỉ tỷ lệ với số ô, nên đồ thị thường thưa dù n có thể rất lớn.

Đôi khi không cần lưu **bất kỳ danh sách kề hoặc ma trận kề nào**: có thể tính hàng xóm từ tọa độ ô theo quy tắc khi cần. Đây là **biểu diễn đồ thị ngầm (implicit graph)**. Nó có thể tiết kiệm bộ nhớ nếu quan hệ kề được sinh nhanh, nhưng chi phí lấy hàng xóm tùy phép tính và chướng ngại vật.

Tình huống này cho thấy danh sách kề và ma trận kề là hai lựa chọn phổ biến, **không phải toàn bộ các cách biểu diễn đồ thị**.

## 17. Kiểm tra chất lượng dữ liệu đồ thị và kiểm thử

Khi một ứng dụng đọc đồ thị từ JSON, CSV, cơ sở dữ liệu hoặc một dịch vụ mạng, cần xác minh dữ liệu trước khi chạy thuật toán.

### 17.1. Bộ điều kiện kiểm tra

Với đồ thị vô hướng đơn không khuyên và các nhãn đã cho:

1. **Danh sách đỉnh không trùng** và các ID được giải mã nhất quán.
2. **Cạnh chỉ tham chiếu đỉnh tồn tại**; không có đầu mút “mồ côi”.
3. **Không có khuyên** nếu kiểu đồ thị cấm.
4. **Không có cạnh trùng** hoặc có chính sách hợp lệ để loại trùng.
5. **Quan hệ kề đối xứng** trong đồ thị vô hướng.
6. **Đỉnh cô lập vẫn được lưu**, dù không có cạnh.
7. **Ma trận vuông n×n**, đúng thứ tự đỉnh, đúng kiểu ô.
8. Nếu có trọng số, **không đánh đồng 0 và cạnh vắng mặt**.
9. Nếu dữ liệu đổi liên tục, mỗi lần duyệt phải có **hợp đồng nhất quán** rõ.
10. Nếu có metadata cạnh, chuyển đổi phải giữ thông tin nào và có làm mất thuộc tính nào?

### 17.2. Kiểm thử chuyển đổi hai chiều

Một tính chất kiểm thử hữu ích: với mọi đồ thị đầu vào hợp lệ thuộc kiểu **vô hướng đơn, không khuyên**, chuyển từ danh sách kề sang ma trận rồi chuyển ngược phải trả về **cùng tập hàng xóm**:

~~~python
vertices = ["A", "B", "C", "D", "E"]
edges = [("A", "B"), ("A", "C"), ("B", "C"), ("C", "D")]

initial = build_adjacency_list(vertices, edges)
encoded = adjacency_list_to_matrix(vertices, initial)
decoded = adjacency_matrix_to_list(vertices, encoded)

assert decoded == initial
assert len(decoded) == len(vertices)
assert sum(map(len, decoded.values())) == 2 * len(edges)
~~~

Đẳng thức về tổng bậc áp dụng vì ví dụ không có cạnh trùng và không có khuyên. Đối với một bộ dữ liệu khác, nếu danh sách cạnh nguồn có bản ghi trùng nhưng build đã dùng set để gộp trùng, thì **len(edges) không còn là số cạnh phân biệt**; phải so sánh với số cạnh sau chuẩn hóa.

### 17.3. Bộ ca biên tối thiểu

| Trường hợp | Danh sách kề đúng | Ma trận kề đúng |
| --- | --- | --- |
| Không có đỉnh | {} hoặc [] | Ma trận 0×0 |
| Một đỉnh cô lập | A: [] | [0] |
| Hai đỉnh không nối | A: [], B: [] | 2×2 toàn 0 |
| Hai đỉnh có một cạnh vô hướng | A:[B], B:[A] | M[A][B]=M[B][A]=1 |
| Một cung A→B | A:[B], B:[] | M[A][B]=1, M[B][A]=0 |
| Một khuyên A→A được phép | A:[A] | M[A][A]=1 |
| Hai cạnh song song A–B | Hai mục hoặc hai bản ghi có ID | Ma trận nhị phân **không đủ** để giữ số cạnh |
| Một cạnh trọng số 0 | Mục hàng xóm có weight=0 | Ô có giá trị 0 và sentinel khác cho cạnh vắng mặt |

Những trường hợp này giúp phát hiện lỗi **mất đỉnh cô lập**, **quên cạnh ngược**, **bỏ cạnh trọng số 0** và **làm mất cạnh trùng**.

### 17.4. Lỗi phổ biến trong chương trình

Một lỗi đáng chú ý ở Python:

~~~python
n = 3
wrong = [[0] * n] * n
wrong[0][1] = 1
assert wrong[1][1] == 1  # Bị sửa ngoài ý muốn!

correct = [[0] * n for _ in range(n)]
correct[0][1] = 1
assert correct[1][1] == 0
~~~

Các hàng trong wrong đều tham chiếu cùng một list. Đây là lỗi của **cách cấp phát dữ liệu**, không liên quan đến lý thuyết đồ thị nhưng có thể phá hỏng mọi kết quả phân tích tiếp theo.

Một lỗi khác là ghi đè biến nhãn đỉnh bằng chỉ số, rồi dùng nhầm nhãn như vị trí mảng; nên giữ ánh xạ **index** và **vertices** rõ ràng. Với đồ thị có hướng, cần tránh tự động thêm cung ngược; với đồ thị vô hướng, cần tránh chỉ thêm một chiều.

### 17.5. Không chạy benchmark trên một loại đồ thị duy nhất

Khi so sánh tốc độ hai biểu diễn, nên dùng nhiều lớp dữ liệu:

- Đồ thị rỗng, cây, chuỗi dài, lưới, sao, các thành phần tách biệt.
- Đồ thị thưa và dày ở cùng n.
- Đồ thị có một số đỉnh bậc rất lớn và nhiều đỉnh bậc thấp.
- Đồ thị có hướng, có trọng số hoặc có cạnh trùng nếu ứng dụng hỗ trợ.
- Workload thiên về kiểm tra cạnh, duyệt hàng xóm, BFS/DFS hoặc cập nhật.
- Nhiều quy mô n và m; đo bộ nhớ thật cùng thời gian sau khi kiểm tra kết quả đúng.

Mục tiêu là đánh giá cấu trúc theo **mẫu dữ liệu và thao tác dự kiến**, không chỉ theo một ví dụ tình cờ thuận lợi.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao không chính xác | Cách hiểu đúng |
| --- | --- | --- |
| “Danh sách kề lúc nào cũng là list” | Có thể tổ chức theo set, dict, mảng nén hoặc CSR | Khái niệm là lưu hàng xóm theo từng đỉnh |
| “Một cạnh vô hướng chỉ được ghi một lần trong danh sách kề” | Nếu lưu danh sách hàng xóm ở mỗi đầu, cạnh u–v xuất hiện ở Adj[u] và Adj[v] | Phân biệt edge list với adjacency list; chuẩn hóa cách đếm |
| “Ma trận kề luôn đối xứng” | Đồ thị có hướng không đòi cung ngược lại | Đối xứng là tính chất của ma trận đồ thị vô hướng |
| “Đường chéo phải luôn bằng 0” | Nếu đồ thị cho phép khuyên, ô đường chéo có thể là 1 hoặc thông tin cạnh | Nêu rõ có cho phép khuyên không |
| “M[i][j]=0 luôn nghĩa không có cạnh” | Trọng số 0 có thể là một cạnh hợp lệ | Tách sự hiện diện cạnh khỏi giá trị trọng số |
| “Ma trận dùng ít bộ nhớ vì chỉ có số 0 và 1” | Ma trận đầy đủ cần \(n^2\) ô dù chỉ có vài cạnh | Xét số đỉnh, độ thưa và kiểu lưu bit/byte/object |
| “Danh sách kề luôn kiểm tra cạnh chậm” | Set/dict có tra cứu thành viên trung bình nhanh theo hash | Phân biệt list tuyến tính với set/dict |
| “Duyệt BFS luôn \(O(n+m)\)” | Với ma trận đầy đủ, lấy hàng xóm thường quét n cột mỗi đỉnh | Nêu biểu diễn: \(O(n+m)\) với danh sách kề, \(O(n^2)\) worst-case với ma trận |
| “Ma trận và danh sách kề có thứ tự BFS như nhau” | Thứ tự hàng xóm có thể khác nhau | So sánh tính chất đầu ra cần bảo toàn, không chỉ thứ tự |
| “Một đỉnh không có cạnh có thể bỏ qua” | Đỉnh cô lập vẫn thuộc V và là một thành phần riêng | Lưu tất cả đỉnh, kể cả danh sách hàng xóm rỗng |
| “Thêm cạnh vào set không bao giờ mất thông tin” | Set gộp các mục trùng nhau | Không dùng set đơn giản nếu cạnh song song có ý nghĩa |
| “Một ma trận Boolean mã hóa mọi đa đồ thị” | Ô 0/1 chỉ cho biết có cạnh, không lưu số lượng/ID cạnh | Dùng edge records hoặc ma trận chứa danh sách/count theo yêu cầu |
| “Ma trận luôn thích hợp với đồ thị dày” | Còn phụ thuộc workload, metadata và bố trí bộ nhớ | Đánh giá truy vấn, độ dày, bộ nhớ và phép đo thực tế |
| “Mảng 2D Python tạo bằng nhân list là an toàn” | Nhân list ngoài có thể chia sẻ tham chiếu hàng | Dùng list comprehension tạo mỗi hàng riêng |
| “Mọi ma trận có thể lưu bằng cùng một kiểu ô” | Ma trận Boolean, ma trận trọng số, ma trận số cạnh và ma trận khoảng cách có nghĩa khác nhau | Xác định loại ma trận và sentinel phù hợp |
| “Có cạnh thì chắc chắn có thể liên lạc” | Mô hình đồ thị có thể bỏ qua trạng thái mạng, quyền và lỗi | Xác định ý nghĩa cạnh theo nghiệp vụ |
| “Cứ lưu CSR là có thể thêm cạnh nhanh” | CSR nén liền mạch, chèn có thể phải dịch mảng | CSR tốt cho dữ liệu ít thay đổi; đồ thị động có thể cần cấu trúc khác |

## 19. Bài tập tự luyện và hướng giải

### Bài tập 1 — Chuyển đồ thị vô hướng sang hai biểu diễn

Cho \(V=\{P,Q,R,S\}\) và:

\[
E=\{\{P,Q\},\{Q,R\},\{R,S\}\}.
\]

Hãy viết danh sách kề và ma trận kề theo thứ tự P, Q, R, S.

**Đáp án:**

~~~text
P: [Q]
Q: [P, R]
R: [Q, S]
S: [R]
~~~

|     | P | Q | R | S |
| --- | ---: | ---: | ---: | ---: |
| **P** | 0 | 1 | 0 | 0 |
| **Q** | 1 | 0 | 1 | 0 |
| **R** | 0 | 1 | 0 | 1 |
| **S** | 0 | 0 | 1 | 0 |

Tổng bậc \(1+2+2+1=6=2m\) với m=3. Ma trận đối xứng và đường chéo bằng 0.

### Bài tập 2 — Vì sao không bỏ đỉnh cô lập?

Thêm đỉnh T vào đồ thị bài 1, nhưng không thêm cạnh. Danh sách kề và ma trận thay đổi thế nào?

**Đáp án:** Danh sách kề phải có mục **T: []**. Ma trận phải thêm một hàng và một cột toàn 0 theo thứ tự mới P,Q,R,S,T. Nếu bỏ T khỏi cấu trúc vì không có cạnh, số đỉnh và kết quả đếm thành phần liên thông sẽ sai. Đồ thị mới có hai thành phần: \(\{P,Q,R,S\}\) và \(\{T\}\).

### Bài tập 3 — Đồ thị có hướng

Cho các cung \(P\to Q\), \(P\to R\), \(R\to P\) trên bốn đỉnh P,Q,R,S. Hãy viết danh sách đi ra, ma trận và bậc vào/bậc ra của P.

**Đáp án:**

~~~text
P: [Q, R]
Q: []
R: [P]
S: []
~~~

|     | P | Q | R | S |
| --- | ---: | ---: | ---: | ---: |
| **P** | 0 | 1 | 1 | 0 |
| **Q** | 0 | 0 | 0 | 0 |
| **R** | 1 | 0 | 0 | 0 |
| **S** | 0 | 0 | 0 | 0 |

P có bậc ra 2 và bậc vào 1. Không tự thêm cung Q→P vì đó là đồ thị có hướng.

### Bài tập 4 — BFS trên cùng đồ thị có thể có nhiều thứ tự

Với đồ thị A-B-C-D-E ở mục 2, hãy thực hiện BFS từ C với danh sách hàng xóm đã cho theo thứ tự:

~~~text
A: [B,C]
B: [A,C]
C: [A,B,D]
D: [C]
E: []
~~~

**Đáp án:** BFS từ C theo thứ tự hàng xóm đó cho **C, A, B, D**; E không đạt tới được. Khoảng cách từ C là 0 cho C; 1 cho A,B,D; không xác định đường đi tới E. Nếu đổi thứ tự hàng xóm của C, thứ tự của A/B/D có thể đổi nhưng khoảng cách và tập đạt tới không đổi.

### Bài tập 5 — Độ phức tạp trên đồ thị hình sao

Một đồ thị hình sao có n≥2 đỉnh, một đỉnh trung tâm nối với n−1 đỉnh lá. Hãy so sánh bộ nhớ và thời gian lấy hàng xóm cho trung tâm/lá.

**Hướng giải:** Có m=n−1 cạnh. Danh sách kề có \(\Theta(n+m)=\Theta(n)\) mục; ma trận đầy đủ có \(\Theta(n^2)\) ô. Với danh sách kề, liệt kê hàng xóm trung tâm tốn \(\Theta(n)\), liệt kê hàng xóm của một lá tốn \(\Theta(1)\). Với ma trận thường, quét hàng ở cả hai loại đỉnh tốn \(\Theta(n)\). Cả hai biểu diễn đều cho phép tìm đúng hàng xóm; chi phí đọc dữ liệu khác nhau.

### Bài tập 6 — Cạnh trọng số bằng 0

Một đồ thị có cạnh A–B trọng số 0, A–C trọng số 7 và **không có** cạnh B–C. Vì sao ma trận dùng số 0 cho cạnh vắng mặt là không đủ? Hãy đề xuất biểu diễn.

**Đáp án:** Nếu dùng 0 cho cả “không cạnh” lẫn “cạnh trọng số 0”, ô AB không phân biệt được với BC. Có thể dùng **None** cho cạnh vắng mặt và lưu trọng số số học trực tiếp:

~~~text
          A      B      C
A       None     0      7
B         0    None   None
C         7    None   None
~~~

Nếu các khuyên trọng số 0 được phép, đường chéo cũng cần được mô tả rõ thay vì tự hiểu 0 là khoảng cách tới chính nó.

### Bài tập 7 — Cạnh song song

Có hai tuyến cáp khác nhau nối A và B, mang ID line_1 và line_2. Hãy so sánh danh sách kề dạng set, ma trận Boolean, ma trận đếm và danh sách bản ghi cạnh.

**Đáp án:** Set {B} và ma trận Boolean M[A][B]=1 chỉ giữ **sự tồn tại kết nối**, mất số lượng và ID. Ma trận đếm có thể lưu 2 nhưng vẫn mất từng ID. Danh sách bản ghi cạnh như (A,B,line_1), (A,B,line_2) hoặc danh sách kề chứa các bản ghi có ID giữ được cả hai tuyến. Chọn theo yêu cầu thao tác trên từng cáp.

### Bài tập 8 — Đếm số cạnh từ ma trận

Cho ma trận vô hướng nhị phân:

~~~text
0 1 1 0
1 0 1 0
1 1 0 1
0 0 1 0
~~~

Có bao nhiêu cạnh và bậc của mỗi đỉnh?

**Đáp án:** Tổng từng hàng là 2,2,3,1; tổng các ô bằng 8. Mỗi cạnh được đếm hai lần trong ma trận đối xứng, nên m=8/2=4. Bậc từng đỉnh lần lượt là 2,2,3,1. Công thức chia hai áp dụng cho đồ thị vô hướng đơn không khuyên như ví dụ này.

### Bài tập 9 — Độ phức tạp của BFS

Có n=5.000 đỉnh và m=8.000 cạnh vô hướng. Hãy nêu cận thời gian BFS để duyệt toàn bộ đồ thị nếu dùng danh sách kề và ma trận đầy đủ, theo mô hình mỗi mục hàng xóm hoặc ô ma trận được kiểm tra với chi phí hằng số.

**Đáp án:** Danh sách kề có cận \(O(n+m)\). Với số liệu đã cho, thuật toán đi qua 5.000 đỉnh và 16.000 mục hàng xóm (mỗi cạnh vô hướng được lưu hai chiều), tức khoảng 21.000 lượt xử lý cơ bản theo cách đếm này. Ma trận đầy đủ có cận \(O(n^2)\); khi duyệt toàn bộ đồ thị, các hàng chứa tổng cộng \(5.000^2=25.000.000\) ô cần kiểm tra. Những số cụ thể chỉ biểu thị quy mô công việc theo mô hình, **không phải thời gian mili giây**. Ký hiệu Big-O mô tả tốc độ tăng khi kích thước thay đổi, không nên viết \(O(13.000)\) thay cho số thao tác của một đầu vào cố định. Cần xét hằng số, kiểu lưu và phần cứng để dự đoán thời gian thật.

### Bài tập 10 — Sửa lỗi tạo ma trận Python

Một người viết:

~~~python
n = 4
matrix = [[False] * n] * n
matrix[0][1] = True
~~~

Tại sao tất cả các hàng có thể có ô cột 1 bằng True, và sửa thế nào?

**Đáp án:** Phép nhân list ngoài sao chép **tham chiếu tới cùng list hàng**, không tạo n list độc lập. Sửa:

~~~python
matrix = [[False] * n for _ in range(n)]
matrix[0][1] = True
assert matrix[1][1] is False
~~~

Khi biểu diễn đồ thị vô hướng, thêm một phép gán khác cho matrix[1][0] nếu cạnh 0–1 là vô hướng, để giữ tính đối xứng.

### Bài tập 11 — Chọn biểu diễn cho hệ phụ thuộc

Một hệ build có 100.000 tác vụ nhưng mỗi tác vụ phụ thuộc trực tiếp vào khoảng vài tác vụ khác. Hệ thường xuyên cần tìm “những tác vụ nào được mở khóa khi tác vụ u hoàn thành?” và chạy sắp xếp tô pô. Nên ưu tiên biểu diễn nào?

**Gợi ý:** Danh sách kề đi ra theo quy ước “u phải chạy trước v” phù hợp vì đồ thị thưa, cần duyệt các cung thực có và thuật toán tô pô theo Kahn có độ phức tạp \(O(n+m)\) với danh sách kề. Nếu dùng ma trận n×n đầy đủ sẽ cần khoảng \(10^{10}\) ô, dù rất ít cạnh. Nếu cần tra bậc vào nhanh, có thể lưu indegree trong một mảng riêng và cập nhật khi thêm/xóa cung.

### Bài tập 12 — Một ma trận không nhất thiết là ma trận kề

Một người thấy ma trận:

~~~text
0  5  7
5  0  2
7  2  0
~~~

và kết luận đây là “ma trận kề” của ba đỉnh nối với nhau, cạnh có trọng số đúng như các số. Nhận định chắc chắn đúng không?

**Đáp án:** Không thể kết luận chỉ từ con số. Nó có thể là **ma trận khoảng cách ngắn nhất** của một đồ thị khác, ma trận chi phí, ma trận trọng số cạnh trực tiếp hoặc một bảng số liệu bất kỳ. Ngay cả khi xác định đó là ma trận trọng số kề, phải nêu rõ **0 trên đường chéo** nghĩa không có khuyên, có khuyên trọng số 0 hay được gán theo quy tắc riêng. Ngữ nghĩa phải đến từ hợp đồng dữ liệu.

### Bài tập 13 — Chứng minh tính tương đương của hai biểu diễn

Cho một đồ thị vô hướng đơn không khuyên. Hãy phát biểu và chứng minh điều kiện để chuyển từ danh sách kề sang ma trận kề và trở lại không làm thay đổi đồ thị.

**Gợi ý:** Cố định ánh xạ song ánh giữa đỉnh và chỉ số. Đặt \(M[i][j]=1\) khi và chỉ khi \(v_j\in Adj[v_i]\). Do quan hệ kề đối xứng, ma trận đối xứng; đường chéo 0 do không có khuyên. Chuyển ngược bằng cách lấy tất cả \(v_j\) tại ô M[i][j]=1. Hai chiều xây dựng bảo toàn từng cặp đỉnh có cạnh, đồng thời giữ tập V gồm cả đỉnh cô lập. Thứ tự trong các list hàng xóm không nhất thiết được bảo toàn.

## 20. Tổng kết

Một đồ thị gồm **đỉnh** và **cạnh**; danh sách kề và ma trận kề là hai cách mã hóa thông tin ấy:

- **Danh sách kề:** Với mỗi đỉnh, lưu các hàng xóm; trong đồ thị đơn thưa, tổng số mục tỷ lệ \(\Theta(n+m)\). Duyệt BFS/DFS toàn đồ thị có thể đạt \(O(n+m)\); kiểm tra một cạnh phụ thuộc cách lưu hàng xóm bằng list, set hay dạng khác.
- **Ma trận kề:** Lưu một ô cho từng cặp đỉnh, dùng \(\Theta(n^2)\) ô. Kiểm tra cạnh trực tiếp theo chỉ số có thể đạt \(O(1)\), nhưng liệt kê hàng xóm một đỉnh bằng cách quét một hàng thường tốn \(O(n)\); BFS/DFS toàn đồ thị theo biểu diễn đầy đủ thường \(O(n^2)\).
- **Đồ thị có hướng:** Không tự nhân đôi cung theo chiều ngược; phân biệt danh sách đi ra và đi vào, bậc ra và bậc vào.
- **Đồ thị có trọng số:** Tách **không có cạnh** khỏi **cạnh trọng số 0**. Chọn kiểu dữ liệu và thuật toán theo điều kiện về trọng số.
- **Đa đồ thị và khuyên:** Ma trận Boolean hoặc set hàng xóm có thể không giữ đủ số lượng, ID cạnh và quy tắc đếm bậc; cần cấu trúc giàu thông tin hơn.
- **Đồ thị lớn, thưa, ít thay đổi:** CSR/CSC và những cách lưu thưa có thể tiết kiệm bộ nhớ và tăng hiệu quả duyệt theo khối.
- **Đồ thị động:** Xem xét chi phí cập nhật, tính nhất quán, thứ tự chỉ số và các cạnh liên quan trước khi chọn biểu diễn.

Không có biểu diễn **tốt nhất cho mọi đồ thị và mọi thuật toán**. Cần trả lời bốn câu hỏi: **đồ thị thuộc loại nào, có bao nhiêu đỉnh/cạnh, thao tác nào được gọi thường xuyên và tài nguyên nào bị giới hạn?** Từ đó mới chọn danh sách kề, ma trận kề hoặc một cấu trúc chuyên dụng khác.

Thói quen quan trọng nhất là giữ **ngữ nghĩa của đồ thị không đổi** qua mọi bước biểu diễn: bảo toàn đỉnh cô lập, hướng cung, cạnh có trọng số 0, cạnh song song nếu được phép và các bất biến về tính đối xứng hoặc thứ tự chỉ số. Khi dữ liệu mô hình đúng, thuật toán và phân tích độ phức tạp mới có một nền tảng đáng tin cậy.
