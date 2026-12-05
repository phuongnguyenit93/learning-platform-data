# Cây có gốc, quan hệ tổ tiên và quan hệ hậu duệ

Trong **Computer Science Mathematical Foundations**, cây là cấu trúc dữ liệu và mô hình toán học dùng để biểu diễn quan hệ phân cấp. Hệ thống thư mục, cây cú pháp của chương trình, sơ đồ tổ chức và cấu trúc phân loại đều có thể được mô tả bằng cây có gốc. Khi chọn một đỉnh làm gốc, ta xác định được cha, con, tổ tiên, hậu duệ, độ sâu và cây con của từng đỉnh.

Quan hệ tổ tiên và hậu duệ cho biết vị trí tương đối của hai nút trong cấu trúc. Đây là cơ sở để duyệt cây, tìm đường dẫn trong hệ thống phân cấp, kiểm tra một nút có nằm trong cây con của nút khác hay không và phân tích các thuật toán trên cây.

Bài học xây dựng định nghĩa cây có gốc từ đường đi duy nhất, giải thích các quan hệ cha–con và tổ tiên–hậu duệ, phân biệt độ sâu với chiều cao, rồi trình bày cách kiểm tra quan hệ tổ tiên bằng DFS và khoảng thời gian vào/ra.

## 1. Từ cây đến cây có gốc

Một **cây** (tree) là đồ thị vô hướng liên thông và không có chu trình. Giữa hai đỉnh bất kỳ của cây có đúng một đường đi đơn.

Một **cây có gốc** (rooted tree) là cây có một đỉnh được chọn làm **gốc** (root), thường ký hiệu \(r\). Việc chọn gốc định hướng cách ta diễn giải các quan hệ phân cấp:

- Gốc không có cha.
- Mỗi đỉnh khác gốc có đúng một cha.
- Các đỉnh nối trực tiếp bên dưới một đỉnh là các con của nó.
- Đường đi duy nhất từ gốc đến một đỉnh xác định chuỗi tổ tiên của đỉnh đó.

Ví dụ, xét cây:

```mermaid
flowchart TD
    A["A: gốc"] --> B["B"]
    A --> C["C"]
    B --> D["D"]
    B --> E["E"]
    E --> G["G"]
    C --> F["F"]
```

Trong cây này, A là gốc; B và C là con của A; D và E là con của B; G là con của E; F là con của C.

Một cây không có gốc có thể được chọn gốc theo nhiều cách. Khi đổi gốc, cấu trúc đồ thị không đổi nhưng quan hệ cha, con, tổ tiên và hậu duệ có thể thay đổi.

## 2. Cha, con và anh chị em

Với một đỉnh \(v\ne r\), **cha** (parent) của \(v\), ký hiệu \(parent(v)\), là đỉnh đứng ngay trước \(v\) trên đường đi duy nhất từ gốc đến \(v\).

Nếu \(u=parent(v)\), ta nói:

- \(u\) là cha của \(v\).
- \(v\) là con của \(u\).

Hai đỉnh có cùng cha được gọi là **anh chị em** (siblings). Trong ví dụ trên, B và C là anh chị em; D và E cũng là anh chị em.

Một đỉnh có thể có nhiều con, một con hoặc không có con. Đỉnh không có con được gọi là **lá** (leaf). Đỉnh có ít nhất một con được gọi là **nút trong** (internal node).

Trong cây ví dụ:

- A, B và E là nút trong.
- C cũng là nút trong vì có con F.
- D, F và G là các lá.

Gốc có thể là lá nếu cây chỉ gồm một đỉnh.

## 3. Đường đi từ gốc và chuỗi tổ tiên

Với mỗi đỉnh \(v\), có đúng một đường đi đơn từ gốc \(r\) đến \(v\). Viết đường đi đó thành:

\[
r=v_0,v_1,\ldots,v_k=v.
\]

Các đỉnh \(v_0,v_1,\ldots,v_{k-1}\) là **tổ tiên thực sự** (proper ancestors) của \(v\). Đỉnh \(v_k=v\) là chính \(v\), không phải tổ tiên thực sự của nó.

Trong ví dụ:

- Đường đi từ A đến G là A–B–E–G.
- Các tổ tiên thực sự của G là A, B và E.
- Các tổ tiên hoặc chính nó của G là A, B, E và G.

Cần nêu rõ quy ước khi dùng từ “tổ tiên”. Trong bài học này:

- **Tổ tiên thực sự** không bao gồm chính đỉnh đang xét.
- **Tổ tiên không nghiêm ngặt** (ancestor-or-self) bao gồm cả chính đỉnh đó.

Tương tự, hậu duệ thực sự không bao gồm chính nút đang xét; hậu duệ không nghiêm ngặt có thể bao gồm chính nó.

## 4. Quan hệ tổ tiên và hậu duệ

Một đỉnh \(u\) là tổ tiên của \(v\) nếu \(u\) nằm trên đường đi từ gốc đến \(v\). Ta ký hiệu quan hệ tổ tiên không nghiêm ngặt bằng:

\[
u\preceq v.
\]

Theo quy ước này, \(u\preceq v\) khi \(u=v\) hoặc \(u\) là tổ tiên thực sự của \(v\).

Quan hệ **hậu duệ** là quan hệ ngược lại:

\[
v\text{ là hậu duệ của }u
\quad\Longleftrightarrow\quad
u\preceq v.
\]

Ví dụ, trong cây đã cho:

| Đỉnh \(u\) | Các hậu duệ thực sự của \(u\) |
|---|---|
| A | B, C, D, E, F, G |
| B | D, E, G |
| C | F |
| E | G |
| D | Không có |
| F | Không có |
| G | Không có |

Mỗi đỉnh là hậu duệ không nghiêm ngặt của chính nó theo quy ước quan hệ \(\preceq\).

## 5. Quan hệ tổ tiên là một thứ tự bộ phận

Quan hệ \(\preceq\) trên các đỉnh của cây có gốc là một **thứ tự bộ phận** (partial order), vì thỏa ba tính chất:

### Phản xạ

Với mọi đỉnh \(u\):

\[
u\preceq u.
\]

Mỗi đỉnh là tổ tiên không nghiêm ngặt của chính nó.

### Phản đối xứng

Nếu:

\[
u\preceq v
\quad\text{và}\quad
v\preceq u,
\]

thì \(u=v\). Một đỉnh không thể đồng thời nằm phía trên và phía dưới một đỉnh khác trong cây có gốc.

### Bắc cầu

Nếu:

\[
u\preceq v
\quad\text{và}\quad
v\preceq w,
\]

thì:

\[
u\preceq w.
\]

Nếu A là tổ tiên của B và B là tổ tiên của G, thì A cũng là tổ tiên của G.

Đây là thứ tự bộ phận vì không phải mọi cặp đỉnh đều so sánh được. Chẳng hạn, B và C là anh chị em nên B không phải tổ tiên của C, và C cũng không phải tổ tiên của B.

Nếu chỉ xét quan hệ **tổ tiên thực sự**, quan hệ đó có tính bắc cầu và bất phản xạ, nhưng không phản xạ. Nó là một thứ tự bộ phận nghiêm ngặt.

## 6. Độ sâu của một đỉnh

**Độ sâu** (depth) của đỉnh \(v\), ký hiệu \(depth(v)\), là số cạnh trên đường đi từ gốc đến \(v\):

\[
depth(v)=dist(r,v).
\]

Theo định nghĩa:

\[
depth(r)=0.
\]

Với mọi đỉnh khác gốc:

\[
depth(v)=depth(parent(v))+1.
\]

Trong cây ví dụ:

| Đỉnh | Độ sâu |
|---|---:|
| A | 0 |
| B, C | 1 |
| D, E, F | 2 |
| G | 3 |

Độ sâu cho biết một đỉnh nằm cách gốc bao nhiêu tầng cạnh. Hai đỉnh có cùng độ sâu không nhất thiết có cùng cha hoặc có quan hệ tổ tiên với nhau.

## 7. Chiều cao của một đỉnh và chiều cao của cây

**Chiều cao** (height) của đỉnh \(v\) là số cạnh lớn nhất trên một đường đi từ \(v\) xuống một lá trong cây con của \(v\):

\[
height(v)=
\begin{cases}
0,&v\text{ là lá},\\
1+\max\limits_{c\in children(v)}height(c),&\text{nếu }v\text{ có con}.
\end{cases}
\]

Chiều cao của cây có gốc là chiều cao của gốc:

\[
height(T)=height(r).
\]

Trong ví dụ:

- \(height(D)=height(F)=height(G)=0\).
- \(height(E)=1\).
- \(height(B)=2\), do đường dài nhất từ B xuống lá là B–E–G.
- \(height(C)=1\).
- \(height(A)=3\), do đường dài nhất là A–B–E–G.

Độ sâu đo từ gốc đi xuống một đỉnh; chiều cao đo từ một đỉnh đi xuống lá xa nhất. Hai khái niệm có hướng đo ngược nhau và không nên dùng thay thế nhau.

## 8. Cây con gốc tại một đỉnh

Với đỉnh \(v\), **cây con gốc tại \(v\)** (subtree rooted at \(v\)) gồm:

- Đỉnh \(v\).
- Tất cả hậu duệ của \(v\).
- Các cạnh nối những đỉnh này theo cấu trúc cây ban đầu.

Ký hiệu tập đỉnh của cây con là:

\[
T_v=\{u\in V\mid v\preceq u\}.
\]

Trong ví dụ, cây con gốc tại B chứa các đỉnh B, D, E và G. Cây con gốc tại E chứa E và G.

Một tính chất hữu ích: nếu \(u\) là tổ tiên của \(v\), thì toàn bộ cây con gốc tại \(v\) nằm trong cây con gốc tại \(u\).

Hai cây con gốc tại hai đỉnh không có quan hệ tổ tiên với nhau thì không giao nhau về tập đỉnh. Chẳng hạn, cây con gốc tại B và cây con gốc tại C rời nhau.

## 9. Cây có thứ tự và cây không có thứ tự

Trong **cây có thứ tự** (ordered rooted tree), thứ tự các con của mỗi đỉnh là một phần của cấu trúc. Ví dụ, cây có con trái B và con phải C khác với cây có con trái C và con phải B.

Trong **cây không có thứ tự** (unordered rooted tree), chỉ tập các con được quan tâm; hoán đổi vị trí các con không tạo ra cấu trúc mới.

Sự phân biệt này quan trọng trong:

- Cây cú pháp, nơi thứ tự toán hạng có thể làm thay đổi biểu thức.
- Cây tìm kiếm nhị phân, nơi trái và phải có ý nghĩa.
- Cây phân cấp tổ chức, nơi các báo cáo trực tiếp có thể không cần thứ tự.
- Cây phân loại, nơi thứ tự hiển thị các nhánh có thể chỉ là lựa chọn trình bày.

Quan hệ tổ tiên và hậu duệ không phụ thuộc thứ tự trái/phải của các con; nó phụ thuộc vào đường đi từ gốc.

## 10. Biểu diễn cây có gốc trong chương trình

Có nhiều cách lưu cây có gốc. Cách phù hợp phụ thuộc vào thao tác chính của chương trình.

### Danh sách con

Mỗi đỉnh lưu danh sách các con trực tiếp. Đây là biểu diễn thuận tiện khi thường xuyên duyệt từ cha xuống con.

```python
children = {
    "A": ["B", "C"],
    "B": ["D", "E"],
    "C": ["F"],
    "D": [],
    "E": ["G"],
    "F": [],
    "G": [],
}
```

### Mảng cha

Mỗi đỉnh khác gốc lưu đỉnh cha của nó. Gốc có giá trị đặc biệt, chẳng hạn None.

```python
parent = {
    "A": None,
    "B": "A",
    "C": "A",
    "D": "B",
    "E": "B",
    "F": "C",
    "G": "E",
}
```

Mảng cha tiện khi cần đi ngược từ một đỉnh lên gốc. Để liệt kê mọi con của một đỉnh, cần thêm cấu trúc chỉ mục hoặc quét các giá trị cha.

### Danh sách kề vô hướng kèm gốc

Có thể lưu cây như đồ thị vô hướng rồi ghi nhận gốc riêng. Khi duyệt, bỏ qua đỉnh cha để không quay ngược về đỉnh vừa đi qua.

Cách này hữu ích khi cần dùng các thuật toán đồ thị tổng quát, nhưng phải giữ thông tin cha hoặc trạng thái đã thăm.

## 11. Tìm tổ tiên bằng cách lần theo cha

Với mảng cha, cách đơn giản nhất để kiểm tra \(u\) có phải tổ tiên của \(v\) hay không là lần ngược từ \(v\) lên gốc:

```python
def is_ancestor_by_parent(u, v, parent):
    current = v

    while current is not None:
        if current == u:
            return True
        current = parent[current]

    return False
```

Nếu \(u=v\), hàm trả về True vì đang dùng quy ước tổ tiên không nghiêm ngặt. Để kiểm tra tổ tiên thực sự, có thể thêm điều kiện \(u\ne v\) hoặc bắt đầu lần theo từ cha của \(v\).

Thời gian của một truy vấn là \(O(h)\), với \(h\) là chiều cao cây, vì trong trường hợp xấu nhất ta đi từ nút đến gốc.

Cách này đơn giản và không cần tiền xử lý. Nếu có rất nhiều truy vấn trên cùng một cây, ta có thể dùng DFS để tiền xử lý khoảng vào/ra.

## 12. Kiểm tra tổ tiên bằng thời điểm vào và ra của DFS

Trong DFS, ta ghi lại hai mốc thời gian cho mỗi đỉnh:

- \(tin[v]\): thời điểm vừa đi vào đỉnh \(v\).
- \(tout[v]\): thời điểm hoàn tất duyệt toàn bộ cây con của \(v\) và rời khỏi \(v\).

Khi DFS đi vào một đỉnh, nó duyệt hết cây con của đỉnh đó trước khi quay lại cha. Vì vậy, khoảng thời gian của một đỉnh bao trọn khoảng thời gian của mọi hậu duệ.

Ta có điều kiện:

\[
\boxed{
u\preceq v
\iff
tin[u]\leq tin[v]
\ \land\
tout[v]\leq tout[u]
}.
\]

Đây là kiểm tra tổ tiên không nghiêm ngặt. Nếu muốn kiểm tra tổ tiên thực sự, bổ sung \(u\ne v\).

### Ví dụ

Trong cây ví dụ, DFS có thể gán khoảng thời gian như sau (giá trị cụ thể phụ thuộc thứ tự duyệt các con):

| Đỉnh | \(tin\) | \(tout\) |
|---|---:|---:|
| A | 0 | 13 |
| B | 1 | 8 |
| D | 2 | 3 |
| E | 4 | 7 |
| G | 5 | 6 |
| C | 9 | 12 |
| F | 10 | 11 |

Khoảng của G nằm hoàn toàn trong khoảng của E, B và A, nên cả ba đều là tổ tiên của G. Khoảng của C không nằm trong khoảng của B, nên B không phải tổ tiên của C.

### Cài đặt Python

```python
def build_dfs_intervals(root, children):
    tin = {}
    tout = {}
    timer = 0

    def dfs(node):
        nonlocal timer

        tin[node] = timer
        timer += 1

        for child in children.get(node, []):
            dfs(child)

        tout[node] = timer
        timer += 1

    dfs(root)
    return tin, tout


def is_ancestor(u, v, tin, tout):
    return tin[u] <= tin[v] and tout[v] <= tout[u]


tin, tout = build_dfs_intervals("A", children)

print(is_ancestor("B", "G", tin, tout))  # True
print(is_ancestor("C", "G", tin, tout))  # False
print(is_ancestor("G", "G", tin, tout))  # True: ancestor-or-self
```

Sau khi tiền xử lý, mỗi truy vấn tổ tiên chỉ cần hai phép so sánh, nên có thời gian \(O(1)\) nếu tra cứu bảng thời gian trong \(O(1)\) trung bình. DFS xử lý mỗi đỉnh và mỗi cạnh một số lần hằng, nên thời gian tiền xử lý là \(O(|V|)\) với cây được lưu bằng danh sách con.

Với cây rất sâu, DFS đệ quy có thể vượt giới hạn ngăn xếp của ngôn ngữ hoặc môi trường chạy. Khi đó có thể dùng DFS lặp với ngăn xếp tường minh để tránh giới hạn đệ quy.

## 13. Duyệt cây theo chiều sâu và chiều rộng

Hai cách duyệt phổ biến giúp thăm các đỉnh trong cây có gốc:

### DFS — duyệt theo chiều sâu

DFS đi sâu vào một nhánh trước khi quay lui. Nó thường được cài bằng đệ quy hoặc ngăn xếp. DFS phù hợp để:

- Tính độ sâu và chiều cao.
- Tạo thời điểm vào/ra.
- Duyệt toàn bộ cây con.
- Tính các thuộc tính cần tổng hợp từ con lên cha.

### BFS — duyệt theo chiều rộng

BFS thăm các đỉnh theo từng tầng, bắt đầu từ gốc. Nó thường sử dụng hàng đợi. BFS thuận tiện để:

- Liệt kê các đỉnh theo độ sâu tăng dần.
- Tính khoảng cách từ gốc trong cây.
- Xử lý từng tầng của cây.

```mermaid
flowchart TD
    A["A: tầng 0"] --> B["B: tầng 1"]
    A --> C["C: tầng 1"]
    B --> D["D: tầng 2"]
    B --> E["E: tầng 2"]
    C --> F["F: tầng 2"]
    E --> G["G: tầng 3"]
```

Với cây trên, thứ tự BFS theo danh sách con đã cho là A, B, C, D, E, F, G. Một thứ tự DFS tiền thứ tự có thể là A, B, D, E, G, C, F.

Thứ tự duyệt phụ thuộc thứ tự các con được lưu. Dù thứ tự có thể thay đổi, tập tổ tiên và hậu duệ không đổi nếu cấu trúc cây và gốc giữ nguyên.

## 14. Tổ tiên chung gần nhất

Với hai đỉnh \(u,v\), một **tổ tiên chung** là đỉnh vừa là tổ tiên của \(u\), vừa là tổ tiên của \(v\). Các tổ tiên chung tạo thành đoạn đường từ gốc đến nút chung sâu nhất trên hai đường đi.

**Tổ tiên chung gần nhất** (lowest common ancestor, LCA) là tổ tiên chung có độ sâu lớn nhất.

Ví dụ:

- Tổ tiên không nghiêm ngặt của D gồm A, B và D.
- Tổ tiên không nghiêm ngặt của G gồm A, B, E và G.
- Các tổ tiên chung của D và G là A và B.
- Tổ tiên chung gần nhất của D và G là B.

LCA hữu ích trong cây thư mục, cây phân cấp và cấu trúc cú pháp. Nó giúp tìm nút phân cấp gần nhất chứa cả hai đối tượng.

Một cách đơn giản để tìm LCA là lưu tập tổ tiên của một đỉnh rồi lần theo cha của đỉnh kia. Cách này có thể tốn \(O(h)\) thời gian và bộ nhớ. Với nhiều truy vấn, có thể dùng các kỹ thuật tiền xử lý như binary lifting hoặc Euler tour kết hợp cấu trúc truy vấn khoảng.

## 15. Ứng dụng trong khoa học máy tính

### Hệ thống tệp

Thư mục là nút trong, tệp thường là lá. Đường dẫn từ thư mục gốc đến một tệp chính là chuỗi tổ tiên của tệp. Một thư mục là tổ tiên của tất cả thư mục con và tệp nằm bên dưới nó.

### Cây cú pháp trừu tượng

Trong AST (Abstract Syntax Tree), nút biểu diễn toán tử, câu lệnh hoặc biểu thức; các nút con biểu diễn thành phần cấu thành. Tổ tiên của một nút biểu thức cho biết ngữ cảnh cú pháp chứa biểu thức đó.

### Cây DOM

Trong tài liệu HTML, các phần tử được lồng nhau theo quan hệ cha–con. Truy vấn tổ tiên có thể tìm phần tử chứa một phần tử khác, chẳng hạn xác định một nút nằm bên trong một biểu mẫu hay vùng nội dung nào.

### Cây phân cấp quyền và tổ chức

Một nút có thể đại diện cho phòng ban, vai trò hoặc phạm vi quyền. Quan hệ tổ tiên có thể được dùng để xác định phạm vi thừa kế hoặc nhóm chứa một đơn vị.

Trong mọi ứng dụng, cần xác định rõ gốc và ý nghĩa của quan hệ cha–con. Một quan hệ tổ tiên trong mô hình dữ liệu chỉ đúng khi cấu trúc phân cấp thực sự là cây hoặc đã được chuyển đổi thành cây phù hợp.

## 16. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Cho rằng cây có gốc có nhiều gốc | Một cây có gốc chỉ có một đỉnh được chọn làm gốc. |
| Quên gốc không có cha | Mọi đỉnh khác gốc có đúng một cha. |
| Nhầm cha với tổ tiên | Cha là tổ tiên trực tiếp; tổ tiên có thể cách nhiều cạnh. |
| Nhầm con với hậu duệ | Con là hậu duệ trực tiếp; hậu duệ có thể ở nhiều tầng bên dưới. |
| Không nói rõ tổ tiên có bao gồm chính nó không | Chọn quy ước nghiêm ngặt hoặc không nghiêm ngặt và dùng nhất quán. |
| Nhầm độ sâu với chiều cao | Độ sâu đo từ gốc đến nút; chiều cao đo từ nút xuống lá xa nhất. |
| Cho rằng anh chị em có quan hệ tổ tiên | Các nút cùng cha thường không phải tổ tiên của nhau. |
| Coi mọi cặp nút đều so sánh được | Quan hệ tổ tiên là thứ tự bộ phận; các nhánh khác nhau có thể không so sánh được. |
| Cho rằng đổi gốc không ảnh hưởng quan hệ cha–con | Chọn gốc khác có thể làm thay đổi hướng phân cấp. |
| Kiểm tra tổ tiên bằng khoảng DFS sai chiều | Khoảng của tổ tiên phải bao trọn khoảng của hậu duệ. |
| Dùng DFS đệ quy trên cây quá sâu mà không xét ngăn xếp | Dùng DFS lặp khi chiều sâu có thể vượt giới hạn đệ quy. |

## 17. Tự kiểm tra

**Câu 1.** Trong cây có gốc, cha của một đỉnh \(v\ne r\) là gì?

**Gợi ý:** Là đỉnh ngay trước \(v\) trên đường đi duy nhất từ gốc đến \(v\).

**Câu 2.** Nếu đường đi từ gốc A đến G là A–B–E–G, các tổ tiên thực sự của G là những đỉnh nào?

**Gợi ý:** A, B và E.

**Câu 3.** Quan hệ tổ tiên không nghiêm ngặt có ba tính chất nào của thứ tự bộ phận?

**Gợi ý:** Phản xạ, phản đối xứng và bắc cầu.

**Câu 4.** Độ sâu của gốc bằng bao nhiêu?

**Gợi ý:** Bằng 0 vì đường đi từ gốc đến chính nó có 0 cạnh.

**Câu 5.** Chiều cao của một lá bằng bao nhiêu theo định nghĩa dùng số cạnh?

**Gợi ý:** Bằng 0 vì không có cạnh nào đi từ lá xuống một hậu duệ.

**Câu 6.** Nếu \(tin[u]\leq tin[v]\) và \(tout[v]\leq tout[u]\), ta có thể kết luận gì?

**Gợi ý:** \(u\) là tổ tiên không nghiêm ngặt của \(v\) trong cây đã được DFS tiền xử lý.

**Câu 7.** Trong cây ví dụ, tổ tiên chung gần nhất của D và G là đỉnh nào?

**Gợi ý:** B.

**Câu 8.** Khi nào nên dùng BFS thay cho DFS để duyệt cây?

**Gợi ý:** Khi cần xử lý theo từng tầng hoặc theo độ sâu tăng dần.

## 18. Kết nối với các chủ đề tiếp theo

Cây có gốc tạo ra một cấu trúc phân cấp với quan hệ cha–con rõ ràng. Từ đường đi duy nhất giữa gốc và mỗi nút, ta xác định được tổ tiên, hậu duệ, độ sâu, chiều cao và cây con. Quan hệ tổ tiên không nghiêm ngặt là một thứ tự bộ phận, giúp mô tả chính xác cấu trúc bao hàm giữa các nút.

Trong khoa học máy tính, các khái niệm này là nền tảng cho duyệt cây, phân tích cú pháp, quản lý thư mục, xử lý DOM và truy vấn LCA. Khi cài đặt, hãy thống nhất quy ước về tổ tiên có bao gồm chính nó hay không, chọn cách biểu diễn phù hợp và kiểm tra thứ tự thời gian DFS trước khi dùng để trả lời nhiều truy vấn.
