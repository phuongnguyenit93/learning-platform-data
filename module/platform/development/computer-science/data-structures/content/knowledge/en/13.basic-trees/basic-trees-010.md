# Biểu diễn cây tổng quát bằng danh sách con hoặc con đầu–anh em kế

Một **cây tổng quát có gốc** (*rooted general tree*) cho phép mỗi nút có **số lượng con bất kỳ**: không con, một con hoặc rất nhiều con. Một thư mục có thể chứa hàng trăm thư mục con; một nút trong cây biểu thức có thể chứa các toán hạng; một mục của cây giao diện có thể có hàng chục thành phần lồng nhau. Nếu chỉ biết cấu trúc **cây nhị phân** có `left` và `right`, ta cần cách biểu diễn linh hoạt hơn.

Hai cách thông dụng là:

1. **Danh sách con** (*children list*): mỗi nút trực tiếp giữ một danh sách các tham chiếu đến tất cả nút con.
2. **Con đầu–anh em kế** (*first-child/next-sibling*, còn gọi *left-child/right-sibling*, viết tắt **FCNS** hoặc **LC-RS**): mỗi nút chỉ giữ hai tham chiếu `first_child` và `next_sibling`. Các con cùng cha được nối thành một chuỗi anh em.

Cả hai mô tả được cùng một **cây có gốc và có thứ tự con**, nhưng có chi phí truy cập, chèn/xóa và bố trí bộ nhớ khác nhau. Đây là ví dụ điển hình trong chương **Cây cơ bản** của học phần cấu trúc dữ liệu: từ một **kiểu dữ liệu trừu tượng**, ta có nhiều **cách cài đặt**, mỗi cách phải bảo vệ bất biến và được đánh giá bằng thời gian lẫn không gian.

## Mục tiêu học tập

Sau bài, bạn có thể:

- Giải thích cây tổng quát có gốc, nút cha/con/anh em, bậc nút, lá, độ sâu và chiều cao.
- Vẽ cùng một cây bằng **children list** và **first-child/next-sibling** mà không làm đổi thứ tự con.
- Nêu và kiểm tra các bất biến: một gốc, mỗi nút khác gốc có đúng một cha, không chu trình và mọi nút đến được từ gốc.
- Phân biệt `first_child` với `next_sibling`: chỉ **con đầu** là cạnh cha–con; `next_sibling` là liên kết giữa các con của **cùng cha**.
- Cài đặt cây bằng Python và chuyển đổi qua lại giữa hai biểu diễn với thời gian **O(n)**.
- Duyệt tiền tự, hậu tự, theo mức bằng DFS/BFS; phân tích bộ nhớ phụ trợ và xử lý cây rất sâu.
- So sánh chi phí thêm, lấy con thứ `i`, tìm anh em trước, xóa/chuyển nhánh; chọn biểu diễn theo bài toán.

## 1. Đặc tả cây tổng quát có gốc

Một cây có gốc `T=(V,E)` gồm tập nút `V` và quan hệ cha–con `E`, thỏa mãn:

1. Nếu cây không rỗng thì có **đúng một nút gốc** `root`.
2. Mọi nút khác gốc có **đúng một cha**.
3. Không có chu trình theo các cạnh cha–con.
4. Tất cả nút đều có thể đến được từ gốc theo hướng đi xuống.
5. Với cây có `n` nút, số cạnh cha–con là **`n-1`** nếu `n≥1`.

Cây rỗng có thể được biểu diễn bằng `root = None`; ở một số ứng dụng, cây không rỗng là tiền điều kiện bắt buộc.

Ta xét **cây có thứ tự** (*ordered rooted tree*): với mỗi nút, các con được xếp theo thứ tự từ trái sang phải. Ví dụ `B, C, D` khác với `D, C, B` nếu thứ tự có ý nghĩa. Một cây tổng quát *không có thứ tự* chỉ quan tâm tập các con, nhưng hai cách biểu diễn trong bài vẫn cần một thứ tự tuần tự nào đó để duyệt.

### Thuật ngữ

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Gốc** (*root*) | Nút duy nhất không có cha. |
| **Cha** (*parent*) | Nút nằm ngay phía trên một nút theo cạnh cây. |
| **Con** (*child*) | Nút nằm ngay phía dưới một cha. |
| **Anh em** (*siblings*) | Các nút có cùng cha. |
| **Bậc nút** (*degree*) | Số con trực tiếp của nút. |
| **Lá** (*leaf*) | Nút có bậc bằng 0. |
| **Nút trong** (*internal node*) | Nút có ít nhất một con. |
| **Độ sâu** (*depth*) | Số cạnh từ gốc tới nút; gốc có độ sâu 0. |
| **Chiều cao cây** (*height*) | Số cạnh trên đường dài nhất từ gốc tới một lá; cây một nút có chiều cao 0. |
| **Cây con tại nút u** | Nút `u` và toàn bộ hậu duệ theo cạnh cha–con. |

**Không nhầm bậc cây với chiều cao:** một cây có rất nhiều con trực tiếp có thể rộng nhưng thấp; một cây mỗi nút chỉ một con có thể rất hẹp nhưng cao.

## 2. Một cây ví dụ dùng xuyên suốt

Xét cây có gốc `R` và thứ tự con sau:

- `R` có ba con theo thứ tự `A, B, C`.
- `A` có hai con `D, E`.
- `B` không có con.
- `C` có một con `F`.
- `D, E, F` đều là lá.

```text
           R
        /  |  \
       A   B   C
      / \       \
     D   E       F
```

```mermaid
flowchart TD
    R["R"] --> A["A"]
    R --> B["B"]
    R --> C["C"]
    A --> D["D"]
    A --> E["E"]
    C --> F["F"]
```

Cây có `n=7` nút, `n-1=6` cạnh. Các bậc:

| Nút | Các con có thứ tự | Bậc | Độ sâu |
|---|---|---:|---:|
| R | A, B, C | 3 | 0 |
| A | D, E | 2 | 1 |
| B | — | 0 | 1 |
| C | F | 1 | 1 |
| D | — | 0 | 2 |
| E | — | 0 | 2 |
| F | — | 0 | 2 |

Lá là `B, D, E, F`. Chiều cao cây là **2 cạnh**. Ta sẽ dùng chính cây này để kiểm tra hai cách cài đặt có giữ nguyên quan hệ và thứ tự hay không.

## 3. Cách thứ nhất: mỗi nút giữ danh sách con

Trong biểu diễn **children list**, mỗi nút có:

- `value`: dữ liệu của nút.
- `children`: danh sách tham chiếu tới **tất cả con trực tiếp**, đúng thứ tự.

```text
R.children = [A, B, C]
A.children = [D, E]
B.children = []
C.children = [F]
D.children = []
E.children = []
F.children = []
```

Mô hình đối tượng:

```text
R
+--------------------+
| value = "R"        |
| children = [A,B,C] |
+--------------------+
                 |
                 +--> A.children = [D,E]
                 +--> B.children = []
                 +--> C.children = [F]
```

Một danh sách `children` của nút không cần có cùng độ dài với nút khác. Với Python, danh sách động `list` phù hợp để cài đặt một tập con có thứ tự. Với các ngôn ngữ khác, có thể dùng vector/mảng động, danh sách liên kết, hoặc một container khác; điều đó ảnh hưởng chi phí cụ thể.

### Mã Python

```python
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=False)
class ChildrenNode:
    value: str
    children: list[ChildrenNode] = field(default_factory=list)


R = ChildrenNode("R")
A = ChildrenNode("A")
B = ChildrenNode("B")
C = ChildrenNode("C")
D = ChildrenNode("D")
E = ChildrenNode("E")
F = ChildrenNode("F")

R.children.extend([A, B, C])
A.children.extend([D, E])
C.children.append(F)

root = R

assert [node.value for node in root.children] == ["A", "B", "C"]
assert [node.value for node in A.children] == ["D", "E"]
assert B.children == []
assert len(C.children) == 1 and C.children[0] is F
```

`field(default_factory=list)` tạo **một danh sách riêng cho từng nút**. Nếu dùng sai một danh sách mutable mặc định được chia sẻ giữa các nút, việc thêm con vào một nút có thể làm các nút khác “có thêm con” ngoài ý muốn.

`eq=False` tránh việc tự sinh phép so sánh cấu trúc đệ quy trên toàn bộ cây; khi cần xác định **cùng một nút**, ta dùng **định danh đối tượng** (`is`), không chỉ dựa vào `value`. Hai nút hoàn toàn có thể mang cùng nhãn nhưng là hai nút khác nhau.

### Những thao tác thuận lợi

- **Lấy con thứ i:** `parent.children[i]` là O(1) khi `children` dùng mảng động và i hợp lệ.
- **Duyệt tất cả con:** O(d), với `d` là số con trực tiếp.
- **Thêm cuối:** `children.append(child)` có O(1) **khấu hao** với mảng động tăng dung lượng theo cấp số nhân.
- **Chèn đầu/giữa:** mảng động phải dịch các tham chiếu phía sau, thường O(d).
- **Xóa một con theo vị trí:** O(d) trong trường hợp xấu nhất vì các tham chiếu phía sau phải dịch.
- **Tìm con theo giá trị hoặc theo identity:** thường O(d) nếu chưa biết chỉ số hoặc không có chỉ mục phụ.

Một trường `children` giúp truy cập trực tiếp mọi con của nút, nhưng mỗi nút cần một đối tượng danh sách hoặc metadata tương đương, kể cả khi nút là lá.

## 4. Cách thứ hai: con đầu–anh em kế (FCNS)

Trong biểu diễn **first-child/next-sibling**, mỗi nút chỉ có hai liên kết:

- `first_child`: con **đầu tiên** trong danh sách các con trực tiếp; `None` nếu không có con.
- `next_sibling`: **anh em kế tiếp** của nút theo thứ tự con chung cha; `None` nếu là con cuối hoặc là gốc của một cây độc lập.

Không có một mảng `children` được giữ trực tiếp trong nút. Muốn duyệt tất cả con của `parent`, ta:

1. Bắt đầu từ `parent.first_child`.
2. Theo `next_sibling` cho đến `None`.

Ví dụ chính:

```text
R.first_child = A
A.next_sibling = B
B.next_sibling = C
C.next_sibling = None

A.first_child = D
D.next_sibling = E
E.next_sibling = None

B.first_child = None

C.first_child = F
F.next_sibling = None
```

Hai loại mũi tên phải được đọc **khác nhau**:

```text
                 first_child
R --------------------------------> A ---> B ---> C ---> None
                                     |     ^     ^
                            next_sibling   |     |
                           (A -> B -> C là ANH EM)
                                     |
                          A.first_child
                                     v
                                     D ---> E ---> None

C.first_child -> F -> None
```

Một sơ đồ quan hệ dễ kiểm tra hơn:

```mermaid
flowchart TD
    R["R"] -->|"first_child"| A["A"]
    A -->|"next_sibling"| B["B"]
    B -->|"next_sibling"| C["C"]
    A -->|"first_child"| D["D"]
    D -->|"next_sibling"| E["E"]
    C -->|"first_child"| F["F"]
```

**Lưu ý quan trọng:** `A.next_sibling = B` **không có nghĩa B là con của A**. A và B là hai con cùng cha R. Nếu xem mọi `next_sibling` là một cạnh cha–con, ta sẽ tính sai độ sâu, chiều cao và cây con.

### Mã Python tối giản

```python
from dataclasses import dataclass


@dataclass(eq=False)
class FCNode:
    value: str
    first_child: FCNode | None = None
    next_sibling: FCNode | None = None


r = FCNode("R")
a = FCNode("A")
b = FCNode("B")
c = FCNode("C")
d = FCNode("D")
e = FCNode("E")
f = FCNode("F")

r.first_child = a
a.next_sibling = b
b.next_sibling = c

a.first_child = d
d.next_sibling = e

c.first_child = f

assert r.next_sibling is None
assert a.first_child is d
assert a.next_sibling is b
assert b.first_child is None
assert c.first_child is f
```

Từ `r.first_child` ta tới A, rồi lần theo `next_sibling` tới B và C. Từ A theo `first_child` ta tới D, rồi `next_sibling` tới E. Hai trục liên kết thay thế cho một mảng chứa các con.

## 5. Vì sao FCNS đôi khi được gọi là biểu diễn nhị phân?

Một nút FCNS chỉ có **hai trường tham chiếu**. Có thể đặt chúng vào cấu trúc giống cây nhị phân:

```text
left  = first_child
right = next_sibling
```

Vì vậy sách thuật toán cũng gọi cách mã hóa này là **left-child/right-sibling representation**. Nó cho phép lưu một cây tổng quát có gốc và thứ tự con bằng hai tham chiếu trên mỗi nút.

Tuy nhiên, **đây là một phép mã hóa**, không biến ý nghĩa của cây tổng quát thành cây nhị phân hai con thông thường.

Ví dụ:

- Với FCNS, `A.right = B` (tức `A.next_sibling=B`) có nghĩa **A và B cùng cha R**.
- Với cây nhị phân thông thường, `A.right=B` có thể mang nghĩa **B là con phải của A**.
- Chiều cao của cấu trúc nhị phân mã hóa có thể lớn vì chuỗi anh em dài, dù chiều cao cây tổng quát chỉ là 1 hoặc 2.

Nếu gốc có 1.000 con và không có cháu, **cây tổng quát có chiều cao 1**, nhưng đường liên kết nhị phân qua một `first_child` rồi 999 `next_sibling` rất dài. **Không dùng thuật toán tính chiều cao cây nhị phân trực tiếp** rồi gán kết quả cho chiều cao cây tổng quát.

Trong FCNS, `root.next_sibling` phải là `None` nếu biểu diễn đúng một cây đơn lẻ. Nếu có nhiều gốc nối bằng `next_sibling`, ta đang biểu diễn một **rừng cây** (*forest*) hoặc một giao diện khác, không còn là một cây có gốc duy nhất theo quy ước ở đây.

## 6. Bất biến của hai cách biểu diễn

Hai biểu diễn phải giữ cùng quan hệ cha–con và thứ tự các con.

### Với children list

1. Gốc là một tham chiếu hợp lệ hoặc `None` khi cây rỗng.
2. Mỗi nút chứa danh sách con có thứ tự; không chứa một nút con hai lần trong cây chuẩn.
3. Mỗi nút khác gốc xuất hiện **đúng một lần** trong danh sách con của toàn bộ cây.
4. Không đưa chính nút hoặc tổ tiên của nó làm con, tránh chu trình.
5. Tất cả nút của cây phải đến được từ gốc.

### Với FCNS

1. `first_child` trỏ tới con đầu tiên hoặc `None`.
2. Từ `first_child` theo chuỗi `next_sibling` ta gặp **đúng tất cả con trực tiếp** của nút, theo đúng thứ tự.
3. Một chuỗi anh em không chứa chu trình và không đứt/hợp vào chuỗi khác ngoài quan hệ cây cho phép.
4. Một nút không được xuất hiện trong hai chuỗi con khác nhau; mọi nút trừ gốc có đúng một cha logic.
5. `root.next_sibling is None` với một cây đơn lẻ.
6. Nếu một nút được tách khỏi chuỗi anh em, phải ngắt hoặc cập nhật `next_sibling` của nút đó theo hợp đồng để tránh nối nhầm hai danh sách.

**Khác biệt với đồ thị có hướng:** trong cây, một nút không được có hai cha. Nếu hai nút `A` và `B` cùng tham chiếu đến một `X` làm con, cấu trúc đó đã là một **DAG** (nếu không chu trình) chứ không còn là cây chuẩn. Nếu tạo liên kết quay lại tổ tiên, ta có **chu trình**, và nhiều hàm duyệt có thể lặp vô hạn.

### Kiểm tra bằng số cạnh

Với một cây có `n≥1` nút:

\[
\sum_{u\in V}\operatorname{degree}(u)=n-1.
\]

Trong children list, tổng số **tham chiếu con đang sử dụng** bằng `n-1`. Trong FCNS, mỗi nhóm `d≥1` con được mã hóa bằng **1 liên kết `first_child` + (d-1) liên kết `next_sibling` = d liên kết không rỗng**. Cộng trên mọi cha, tổng số liên kết không rỗng cũng là `n-1`.

Nhưng mỗi nút FCNS vẫn **dự trữ hai trường tham chiếu**, ngay cả khi cả hai bằng `None`. Vì vậy, tổng số liên kết **không rỗng** không phải là tổng số ô con trỏ **được cấp phát**.

## 7. Chuyển từ danh sách con sang FCNS

Bài toán: nhận một cây có gốc dùng `children` và tạo cây FCNS độc lập với cùng thứ tự con.

Với mỗi nút `u`:

1. Tạo nút `v` mới giữ `u.value`.
2. Chuyển đổi từng nút con của `u` từ **trái sang phải**.
3. Gán con đầu tiên cho `v.first_child`.
4. Nối các con còn lại qua `previous.next_sibling`.
5. Đệ quy cho từng cây con.

```python
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=False)
class ChildrenNode:
    value: str
    children: list[ChildrenNode] = field(default_factory=list)


@dataclass(eq=False)
class FCNode:
    value: str
    first_child: FCNode | None = None
    next_sibling: FCNode | None = None


def to_fc(node: ChildrenNode) -> FCNode:
    converted = FCNode(node.value)
    previous: FCNode | None = None

    for child in node.children:
        child_fc = to_fc(child)

        if previous is None:
            converted.first_child = child_fc
        else:
            previous.next_sibling = child_fc

        previous = child_fc

    return converted


def make_example() -> ChildrenNode:
    root = ChildrenNode("R")
    a = ChildrenNode("A")
    b = ChildrenNode("B")
    c = ChildrenNode("C")

    root.children.extend((a, b, c))
    a.children.extend((ChildrenNode("D"), ChildrenNode("E")))
    c.children.append(ChildrenNode("F"))
    return root


tree = make_example()
encoded = to_fc(tree)

assert encoded.value == "R"
assert encoded.first_child is not None
assert encoded.first_child.value == "A"
assert encoded.first_child.next_sibling.value == "B"
assert encoded.first_child.next_sibling.next_sibling.value == "C"
assert encoded.first_child.first_child.value == "D"
assert encoded.first_child.first_child.next_sibling.value == "E"
assert encoded.next_sibling is None
```

**Phân tích:** mỗi nút được chuyển một lần, và mỗi liên kết con được xử lý một lần. Với `n` nút, thời gian **Θ(n)**; tạo **Θ(n)** nút FCNS và các trường tham chiếu. Ngăn xếp đệ quy cần **O(h+1)** độ sâu lời gọi, với `h` là chiều cao theo số cạnh của cây gốc. Một cây suy biến có chiều cao Θ(n) có thể vượt giới hạn đệ quy Python; khi đó có thể thay bằng cách duyệt tường minh dùng stack hoặc queue.

Ở đây các đối tượng **nút** được tạo mới, nhưng trường `value` được **gán lại cùng tham chiếu**. Nếu `value` là một đối tượng mutable, hai cây có thể chia sẻ giá trị đó dù cấu trúc nút đã tách riêng. Muốn sao chép cả dữ liệu nghiệp vụ phải định nghĩa chiến lược copy riêng.

## 8. Chuyển từ FCNS về danh sách con

Theo chiều ngược lại, với nút FCNS `v`:

1. Tạo nút children-list `u` giữ `v.value`.
2. Bắt đầu ở `child = v.first_child`.
3. Với mỗi `child`, chuyển đổi **cây con bắt đầu tại child** rồi append vào `u.children`.
4. Chuyển sang `child.next_sibling` cho đến `None`.

```python
def to_children(node: FCNode) -> ChildrenNode:
    converted = ChildrenNode(node.value)
    child = node.first_child

    while child is not None:
        converted.children.append(to_children(child))
        child = child.next_sibling

    return converted


restored = to_children(encoded)

assert [x.value for x in restored.children] == ["A", "B", "C"]
assert [x.value for x in restored.children[0].children] == ["D", "E"]
assert [x.value for x in restored.children[2].children] == ["F"]
assert restored.children[1].children == []
```

Chú ý: `to_children(child)` chuyển đổi **cây con có gốc tại child**, không tự đưa `child.next_sibling` vào làm con của chính child. Vòng `while` bên ngoài mới chịu trách nhiệm duyệt các anh em của child.

Độ phức tạp cũng là **Θ(n)** thời gian và **Θ(n)** bộ nhớ cho bản sao cấu trúc mới; ngăn xếp đệ quy là **O(h+1)**.

### Cách xác nhận hai chiều chuyển đổi không mất thứ tự

Một tiêu chí kiểm tra tốt là:

- Số nút giống nhau.
- Với mỗi nút ứng với nhau, **danh sách giá trị/định danh con trực tiếp theo đúng thứ tự** giống nhau.
- Duyệt tiền tự và duyệt theo mức cho cùng kết quả.
- Trường `next_sibling` của gốc FCNS bằng `None`.

**Không dùng chỉ giá trị nhãn làm khóa ghép nút** nếu cây có thể có nhiều nút cùng giá trị. Có thể dùng ID riêng hoặc xác nhận cấu trúc đệ quy theo vị trí con.

## 9. Duyệt cây bằng hai cách biểu diễn

Trong cây tổng quát có thứ tự, ba kiểu duyệt quan trọng:

- **Tiền tự (preorder):** xử lý nút hiện tại, sau đó xử lý lần lượt các cây con trái → phải.
- **Hậu tự (postorder):** xử lý tất cả các cây con trái → phải rồi mới xử lý nút hiện tại.
- **Theo mức (level-order/BFS):** xử lý nút theo độ sâu tăng dần, ở mỗi mức theo thứ tự trái → phải.

Với cây ví dụ:

```text
       R
     / | \
    A  B  C
   / \     \
  D   E     F
```

| Kiểu duyệt | Thứ tự kết quả |
|---|---|
| **Preorder** | `R, A, D, E, B, C, F` |
| **Postorder** | `D, E, A, B, F, C, R` |
| **Level-order** | `R, A, B, C, D, E, F` |

### Duyệt bằng children list

```python
from collections import deque


def preorder_children(root: ChildrenNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)
        # Stack LIFO: đẩy từ phải sang trái để xử lý con trái trước.
        stack.extend(reversed(node.children))

    return result


def postorder_children(root: ChildrenNode | None) -> list[str]:
    result: list[str] = []

    def visit(node: ChildrenNode) -> None:
        for child in node.children:
            visit(child)
        result.append(node.value)

    if root is not None:
        visit(root)

    return result


def levelorder_children(root: ChildrenNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    queue = deque([root])

    while queue:
        node = queue.popleft()
        result.append(node.value)
        queue.extend(node.children)

    return result


assert preorder_children(tree) == ["R", "A", "D", "E", "B", "C", "F"]
assert postorder_children(tree) == ["D", "E", "A", "B", "F", "C", "R"]
assert levelorder_children(tree) == ["R", "A", "B", "C", "D", "E", "F"]
```

`preorder_children` dùng stack để mô phỏng DFS; `levelorder_children` dùng queue để mô phỏng BFS. Đây là liên hệ trực tiếp giữa chương **Cây cơ bản** với cấu trúc **Ngăn xếp**, **Hàng đợi** đã học.

### Duyệt bằng FCNS

Với FCNS, vòng `while child is not None` thay cho `for child in node.children`. Lệnh thay `child = child.next_sibling` chuyển sang **con kế tiếp của cùng một cha**.

```python
def preorder_fc(root: FCNode | None) -> list[str]:
    result: list[str] = []

    def visit(node: FCNode) -> None:
        result.append(node.value)
        child = node.first_child

        while child is not None:
            visit(child)
            child = child.next_sibling

    if root is not None:
        visit(root)

    return result


def postorder_fc(root: FCNode | None) -> list[str]:
    result: list[str] = []

    def visit(node: FCNode) -> None:
        child = node.first_child

        while child is not None:
            visit(child)
            child = child.next_sibling

        result.append(node.value)

    if root is not None:
        visit(root)

    return result


def levelorder_fc(root: FCNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    queue = deque([root])

    while queue:
        node = queue.popleft()
        result.append(node.value)

        child = node.first_child
        while child is not None:
            queue.append(child)
            child = child.next_sibling

    return result


assert preorder_fc(encoded) == preorder_children(tree)
assert postorder_fc(encoded) == postorder_children(tree)
assert levelorder_fc(encoded) == levelorder_children(tree)
```

**Không tự gọi `visit(node.next_sibling)` như thể đó là một cây con độc lập** nếu đã có vòng lặp xử lý chuỗi anh em ở cấp cha: làm như vậy dễ đếm lặp, nhầm độ sâu hoặc xử lý trùng.

### Chi phí duyệt

Mỗi nút được thăm đúng một lần và các liên kết con/anh em hợp lệ được đi qua một số lần hằng, nên **cả hai biểu diễn** đều cho:

\[
T_{\text{traversal}}(n)=\Theta(n).
\]

Nếu hàm trả danh sách `n` nhãn, **bộ nhớ kết quả Θ(n)**. Riêng bộ nhớ phụ trợ:

- Duyệt DFS đệ quy có độ sâu gọi **O(h+1)**, với `h` là chiều cao cây theo số cạnh; cây sâu có thể gây tràn stack.
- Duyệt DFS lặp bằng stack có thể giữ nhiều anh em chờ xử lý; cận tổng quát **O(n)**, dù thường ít hơn tùy hình dạng cây.
- Duyệt BFS dùng queue có thể chứa các nút của một vùng mức rộng; cận **O(w)** theo kích thước hàng đợi cực đại và **O(n)** trong trường hợp xấu nhất.

Với các hàm `preorder_fc`/`postorder_fc` đệ quy trong ví dụ, số lời gọi lồng nhau theo **đường tổ tiên** chứ không theo độ dài toàn chuỗi anh em, vì liên kết anh em được xử lý bằng `while`. Điều này giúp tránh việc vô ý biến độ rộng của cây thành độ sâu đệ quy.

## 10. Thao tác với danh sách con và FCNS

Hai biểu diễn có cùng **ý nghĩa** nhưng không cùng **chi phí cập nhật**. Đặt `d` là số con trực tiếp của một nút cha, `i` là chỉ số con cần truy cập (bắt đầu từ 0).

| Thao tác | Children list dùng mảng động | FCNS chỉ có first_child/next_sibling |
|---|---:|---:|
| Kiểm tra có con không | **O(1)** với `len(children)` | **O(1)** với `first_child is not None` |
| Lấy con đầu tiên | **O(1)** nếu không rỗng | **O(1)** |
| Lấy con thứ `i` | **O(1)** | **O(i+1)**, vì phải theo chuỗi anh em |
| Duyệt `d` con | **Θ(d)** | **Θ(d)** |
| Thêm con mới vào **đầu** | **O(d)** do dịch mảng | **O(1)** khi nút mới chưa liên kết |
| Thêm con mới vào **cuối** | **O(1) khấu hao** | **O(d)** nếu chỉ giữ first_child |
| Chèn **ngay sau** con đã biết | **O(d)** nếu dùng mảng phải tìm/dịch phần đuôi | **O(1)** nếu có tham chiếu con đó và nút mới hợp lệ |
| Xóa con khi biết **chỉ số** | **O(d)** do dịch mảng | **O(d)** tìm nút trước (nếu không có handle tương ứng) |
| Xóa khi có con và **anh em trước** | **O(d)** nếu lưu con trong mảng và phải dịch | **O(1)** để nối bỏ nút |
| Tìm con theo giá trị | **O(d)** | **O(d)** |
| Tìm nút bất kỳ theo giá trị từ gốc | **O(n)** | **O(n)** |
| Duyệt toàn cây | **Θ(n)** | **Θ(n)** |

**Các cận trên giả định** phép gán/tham chiếu chi phí hằng số, không chạy xác thực toàn bộ membership và không sao chép sâu cây con. Nếu cần phát hiện việc một nút đã được gắn vào nơi khác hay kiểm tra chu trình trước khi chèn, phần xác minh có thể thêm chi phí.

### Khi FCNS cần thêm con cuối liên tục

Nếu nút chỉ lưu `first_child`, muốn append con mới ở cuối ta phải đi theo `next_sibling` tới nút cuối trong nhóm, mất O(d). Có thể lưu thêm `last_child` trên mỗi cha để thêm cuối O(1) **khi bất biến được duy trì đúng**, nhưng cách đó tăng số trường và khiến thao tác xóa/chuyển nhóm con phải cập nhật `last_child`.

Cũng có thể giữ danh sách anh em có hai chiều hoặc một con trỏ đuôi quản lý bên ngoài. Mỗi tối ưu đều là **thay đổi cách biểu diễn và trách nhiệm cập nhật**, không phải tính chất sẵn có của FCNS hai trường.

### Khi children list muốn chèn ở đầu liên tục

Với `list`/vector, chèn đầu phải dịch nhiều phần tử. Nếu ứng dụng chủ yếu thêm đầu và xóa đầu, một **danh sách liên kết các con** hoặc **deque** có thể phù hợp hơn mảng động; đổi lại việc lấy con thứ `i` không còn O(1). Đó là lý do phải phân tích **workload**, không chỉ cấu trúc cây ở mức trừu tượng.

## 11. Minh họa chèn và tháo nút con trong FCNS

Giả sử `parent.first_child` trỏ tới A, rồi A → B → C là chuỗi anh em. Nếu muốn chèn X **vào đầu**, ta đặt:

```text
Trước:  parent.first_child -> A -> B -> C -> None
         X (chưa liên kết)

Bước 1: X.next_sibling = parent.first_child
Bước 2: parent.first_child = X

Sau:    parent.first_child -> X -> A -> B -> C -> None
```

Ví dụ bằng Python, đặt điều kiện rõ ràng rằng X là **nút mới**, chưa thuộc bất kỳ cây nào:

```python
def prepend_new_leaf(parent: FCNode, value: str) -> FCNode:
    new_leaf = FCNode(value)
    new_leaf.next_sibling = parent.first_child
    parent.first_child = new_leaf
    return new_leaf


x = prepend_new_leaf(encoded, "X")
assert encoded.first_child is x
assert x.next_sibling is not None
assert x.next_sibling.value == "A"
```

Nếu đã biết `after` là một con hợp lệ của `parent`, chèn X **ngay sau after**:

```python
def insert_new_leaf_after(after: FCNode, value: str) -> FCNode:
    # Tiền điều kiện: after thuộc chuỗi con dự định sửa.
    new_leaf = FCNode(value)
    new_leaf.next_sibling = after.next_sibling
    after.next_sibling = new_leaf
    return new_leaf
```

Thứ tự gán rất quan trọng: `new_leaf.next_sibling` phải giữ phần đuôi cũ **trước** khi thay `after.next_sibling`, nếu không đường đi tới phần đuôi có thể bị mất.

### Tháo một cây con khỏi chuỗi anh em

Nếu có `parent`, `target` và `previous` là anh em đứng ngay trước target (hoặc `None` khi target là con đầu):

```python
def unlink_child(
    parent: FCNode,
    target: FCNode,
    previous: FCNode | None,
) -> FCNode:
    # Tiền điều kiện:
    # - target là con trực tiếp của parent;
    # - previous là anh em ngay trước target, hoặc None nếu target là con đầu.
    if previous is None:
        assert parent.first_child is target
        parent.first_child = target.next_sibling
    else:
        assert previous.next_sibling is target
        previous.next_sibling = target.next_sibling

    target.next_sibling = None
    return target
```

Phép **nối bỏ** ở đây tốn O(1) **khi đã có đúng `previous`**. Nếu chỉ biết `parent` và `target` nhưng không biết anh em trước, thường phải duyệt từ `parent.first_child` để tìm, mất O(d).

Một chi tiết dễ nhầm: tháo `target` khỏi chuỗi anh em **không có nghĩa xóa các con của target**. `target.first_child` vẫn giữ nguyên, vì thế hàm đang tháo **cả cây con tại target** để có thể nối sang nơi khác hoặc xử lý tiếp.

Trong một hệ thống hoàn chỉnh, phải làm rõ **quyền sở hữu nút**, việc giải phóng bộ nhớ, tham chiếu từ bên ngoài, và liệu target có đang ở cây khác không. Đoạn mã học tập giả định mọi tiền điều kiện đã được bảo đảm.

## 12. Chuyển cây con và nguy cơ tạo chu trình

Một cây có thể cho phép người dùng kéo một nhánh sang cha mới, ví dụ trong cây thư mục hoặc cây giao diện.

Giả sử chuyển cây con có gốc A từ R sang làm con của C. Dù dùng children list hay FCNS, thao tác cần:

1. Xác nhận A không phải gốc nếu API không cho đổi gốc theo cách này.
2. Xác nhận **C không nằm bên trong cây con A**; nếu không, nối A dưới C sẽ tạo chu trình.
3. Tháo A khỏi danh sách các con của R.
4. Gắn A vào đúng vị trí trong danh sách con của C.
5. Cập nhật các trường `parent`, `size`, `last_child` hoặc chỉ mục phụ nếu triển khai có lưu.

**Không thể gọi thao tác chuyển cây con O(1) một cách vô điều kiện.** Bước nối liên kết có thể O(1) nếu đã biết các handle thích hợp, nhưng kiểm tra tổ tiên/hậu duệ hoặc tìm vị trí tháo có thể O(h) hay O(n), tùy metadata sẵn có và độ phức tạp yêu cầu. Nếu di chuyển cả một nhánh lớn và phải cập nhật trường `depth` cho từng hậu duệ, tổng chi phí còn có thể tỷ lệ với **kích thước cây con**.

### Ví dụ lỗi tạo chu trình

```text
Trước:
R -> A -> D

Sai:
Đưa A làm con của D

Kết quả sẽ tạo quan hệ:
A -> D -> A -> D -> ...
```

Hàm duyệt đệ quy khi đó có thể lặp vô hạn hoặc tràn stack. Khi cấu trúc có thể bị sửa bởi nhiều thành phần, nên đóng gói thao tác attach/detach và xác thực membership thay vì công khai cho mọi mã sửa `children`/`first_child`/`next_sibling` tùy ý.

## 13. So sánh bộ nhớ và tính cục bộ dữ liệu

Một cây `n` nút có `n-1` quan hệ cha–con, nhưng biểu diễn các quan hệ đó có chi phí metadata khác nhau.

### Children list

Mỗi nút có **một tham chiếu tới danh sách con**; mỗi nút giữ một container mảng động và **d** tham chiếu đang sử dụng nếu có `d` con. Tổng số tham chiếu con **đang sử dụng** trên toàn cây là `n-1`.

Tuy nhiên, còn có:

- Metadata của các đối tượng `list` (kể cả danh sách rỗng).
- Các ô **capacity dự phòng** của mảng động.
- Đối tượng nút và dữ liệu nghiệp vụ.
- Có thể thêm trường `parent`, `size` hay chỉ mục phụ nếu cần.

Vì thế, không được chỉ nhìn `n-1` để khẳng định chi phí bộ nhớ thực tế luôn nhỏ.

### FCNS

Mỗi nút có hai trường tham chiếu `first_child` và `next_sibling`; tổng cộng **2n ô tham chiếu được dự trữ ở cấp mô hình**, không kể metadata đối tượng. Số liên kết **khác None** trong cây hợp lệ vẫn là `n-1`, nhưng ô trỏ rỗng vẫn tồn tại trong nút.

Không cần một đối tượng list riêng cho mỗi nút. Điều này có thể có lợi khi cây có **rất nhiều lá** và nút nhỏ, nhưng phụ thuộc ngôn ngữ, bộ cấp phát, cách đóng gói và bố trí thực tế.

### Bảng tổng hợp

| Khía cạnh | Children list | FCNS |
|---|---|---|
| Số trường liên kết riêng trong nút | 1 tham chiếu container con, container giữ các tham chiếu con | 2 tham chiếu trực tiếp (`first_child`, `next_sibling`) |
| Tổng liên kết con đang dùng | `n-1` | `n-1` liên kết khác rỗng |
| Metadata container con | Thường có cho mỗi nút | Không cần list riêng cho từng nút |
| Bộ nhớ tiệm cận để lưu cây | **Θ(n)**, nếu dùng danh sách động hợp lý | **Θ(n)** |
| Truy cập con theo chỉ số | Tốt với mảng động | Phải theo chuỗi anh em |
| Duyệt một nhóm con | Thường liên tiếp trong mảng tham chiếu | Lần theo `next_sibling` có thể phân tán trong bộ nhớ |

Nếu child list dùng mảng tham chiếu liên tiếp, việc quét các con có thể khai thác **tính cục bộ của CPU cache** tốt hơn chuỗi con trỏ anh em rải rác; nhưng bản thân các **đối tượng nút con** vẫn có thể nằm ở nhiều nơi. Không nên kết luận biểu diễn nào nhanh hơn trong mọi workload chỉ từ bảng Big-O.

## 14. Khi nào chọn cách nào?

| Nhu cầu | Ưu tiên cân nhắc | Giải thích |
|---|---|---|
| Cần thường xuyên lấy `child[i]` | **Children list** | Truy cập theo chỉ số O(1) với mảng động. |
| Cần duyệt cây theo DFS/BFS | **Cả hai** | Đều Θ(n), khác cách lấy từng con. |
| Nút có số con thay đổi linh hoạt và API đơn giản | **Children list** | Tự nhiên với `for child in node.children`. |
| Cần chèn con vào đầu rất nhiều | **FCNS** | Nối đầu O(1) nếu nút hợp lệ. |
| Có sẵn handle tới anh em trước để chèn/tháo | **FCNS** | Bước nối liên kết O(1). |
| Cần append con cuối liên tục | **Children list**, hoặc FCNS có thêm last_child | FCNS chỉ có first_child phải tìm cuối O(d). |
| Nhiều nút lá nhỏ, muốn tránh container riêng từng nút | **FCNS** có thể lợi | Chỉ giữ hai liên kết trong mỗi nút. |
| Cần giữ thứ tự con và chỉnh sửa ở nhiều vị trí | Tùy workload | Có thể dùng deque, linked list hoặc thứ tự có chỉ mục bổ sung. |
| Cần tìm nút theo ID từ gốc thường xuyên | Thêm **bảng băm chỉ mục ID→nút** | Không biểu diễn nào tự cho lookup O(1) theo ID. |
| Cần tìm nút thấp nhất theo ưu tiên | Cấu trúc heap phụ nếu cần | Cây cha–con tự nó không bảo đảm thứ tự ưu tiên. |

Ví dụ cây thư mục trong giao diện: danh sách con thuận tiện để render các mục theo thứ tự và truy cập theo index. Ví dụ cây phân tích cú pháp có số con tùy ý: cả hai đều thể hiện được, nhưng cấu trúc AST thường ưu tiên API dễ duyệt. Trong một hệ thống lưu nhiều nút nhỏ và thao tác nối cây con liên tục, FCNS có thể được cân nhắc để giảm overhead của container con, nếu đội ngũ kiểm soát được các bất biến con trỏ.

**Bài học chung:** đừng chọn biểu diễn chỉ vì nó dùng ít loại trường hơn. Hãy so chi phí thao tác **thường gặp nhất**, metadata, độ phức tạp kiểm tra tính đúng và độ an toàn của API.

## 15. Các lỗi thường gặp

1. **Coi `next_sibling` là con phải về mặt cây tổng quát.** Nó nối hai nút cùng cha, không tăng độ sâu.
2. **Chỉ theo `first_child` mà không theo `next_sibling`.** Sẽ bỏ sót các con từ thứ hai trở đi.
3. **Duyệt `next_sibling` đệ quy đồng thời vòng lặp ở cha.** Có thể đếm hoặc xử lý một anh em nhiều lần.
4. **Quên kết thúc chuỗi anh em bằng `None`.** Dễ nối nhầm hai nhóm con hoặc tạo chu trình.
5. **Cho rằng mỗi nút FCNS có tối đa hai con.** Có thể có bất kỳ số con; chúng được xâu thành chuỗi.
6. **Dùng phép tính chiều cao cây nhị phân trực tiếp cho FCNS.** Chuỗi anh em làm chiều cao mã hóa khác chiều cao cây tổng quát.
7. **Đảo thứ tự con khi chuyển biểu diễn.** Preorder và các thao tác nhạy thứ tự sẽ đổi kết quả.
8. **Tái sử dụng cùng một nút dưới hai cha.** Đây không còn là cây có gốc chuẩn.
9. **Gắn một tổ tiên dưới hậu duệ.** Tạo chu trình và khiến hàm duyệt không kết thúc.
10. **Bỏ qua tình huống root rỗng hoặc lá.** Hàm thao tác phải xử lý `None` và danh sách con rỗng.
11. **Dùng giá trị nút làm identity.** Hai nút có nhãn giống nhau vẫn là hai nút khác nhau.
12. **Cho rằng FCNS append cuối O(1) khi không có tail.** Phải tìm anh em cuối trong O(d).
13. **Cho rằng xóa nút đã biết luôn O(1).** Nếu không có anh em trước, phải tìm liên kết trỏ đến nó.
14. **Sao chép cấu trúc nhưng tưởng dữ liệu mutable đã deep-copy.** Trường `value` có thể vẫn dùng chung tham chiếu.
15. **Không cập nhật trường phụ.** Nếu có `parent`, `last_child`, `size`, chúng phải được duy trì nhất quán sau attach/detach.
16. **Duyệt đệ quy cây quá sâu.** Python có giới hạn độ sâu đệ quy; cân nhắc DFS bằng stack tường minh.
17. **Nhầm số liên kết khác None với số ô con trỏ cấp phát.** Trong FCNS vẫn có hai trường trên mỗi nút.
18. **Không tách rừng và cây đơn.** Nhiều gốc nối bằng `next_sibling` là một mô hình rừng, không phải cây một gốc theo quy ước bài.

## 16. Bài tập tự kiểm tra

**Câu 1.** Cây `R` có ba con `A,B,C`, A có hai con `D,E`, C có con `F`. Hãy viết `children` của từng nút và tất cả liên kết FCNS khác `None`.

**Câu 2.** Với cây câu 1, tính số nút, số cạnh, số lá, bậc của R và chiều cao tính theo số cạnh.

**Câu 3.** Trong FCNS, `R.first_child = A`, `A.next_sibling = B`, `B.next_sibling = C`. Tại sao không được nói B là “con phải của A” về mặt cây tổng quát?

**Câu 4.** Hãy nêu thứ tự preorder, postorder và level-order của cây ở câu 1.

**Câu 5.** Với một cha có `d=500` con, so sánh chi phí lấy con thứ `i=400` bằng mảng động `children` và bằng FCNS chỉ có `first_child/next_sibling`.

**Câu 6.** Giả sử A → B → C là chuỗi anh em và muốn thêm X ngay sau A. Hai phép gán liên kết cần thực hiện theo thứ tự nào?

**Câu 7.** Muốn tháo B khỏi chuỗi A → B → C bằng FCNS, bạn cần biết những nút nào để nối bỏ trong O(1)? Nếu chỉ biết B và cha R thì sao?

**Câu 8.** Tại sao tổng số liên kết FCNS khác `None` là `n-1` trong một cây n nút, dù mỗi nút dành hai trường tham chiếu?

**Câu 9.** Một cây có gốc R và 1.000 nút con trực tiếp nhưng không có cháu. Chiều cao cây tổng quát là bao nhiêu? Vì sao một thuật toán tính chiều cao cây nhị phân thông thường chạy trên encoding FCNS có thể trả kết quả lớn hơn?

**Câu 10.** Khi chuyển cây từ children list sang FCNS, thuật toán tạo nút mới nhưng giữ `value` là cùng một đối tượng mutable. Việc sửa thuộc tính của `value` ở cây chuyển đổi có thể tác động đến cây gốc không? Vì sao?

**Câu 11.** Muốn chuyển một cây con A dưới một hậu duệ D của chính A, sẽ vi phạm bất biến nào? Chỉ nối liên kết O(1) có đủ để bảo đảm đúng không?

**Câu 12.** Trong một công cụ quản lý cây thư mục, người dùng thường lấy mục con thứ `i`, thường xuyên duyệt hết các con và ít thay đổi cấu trúc. Nên ưu tiên biểu diễn nào? Trình bày trade-off.

**Câu 13.** Một ứng dụng dùng FCNS chỉ có `first_child` và `next_sibling`, thường xuyên thêm con vào cuối một cha có rất nhiều con. Hãy đề xuất trường bổ sung và phân tích trách nhiệm cập nhật của trường đó.

**Câu 14.** Vì sao một chuỗi `next_sibling` có thể rất dài mà ngăn xếp đệ quy của `preorder_fc` trong bài vẫn phụ thuộc chiều cao cây tổng quát, không nhất thiết phụ thuộc số anh em?

### Gợi ý đáp án

1. `R.children=[A,B,C]`, `A.children=[D,E]`, `B.children=[]`, `C.children=[F]`, `D/E/F.children=[]`. Liên kết FCNS khác None: `R.first_child=A`; `A.next_sibling=B`; `B.next_sibling=C`; `A.first_child=D`; `D.next_sibling=E`; `C.first_child=F`.
2. **7 nút, 6 cạnh, 4 lá** (`B,D,E,F`), bậc R là **3**, chiều cao là **2** cạnh.
3. Vì `next_sibling` là **liên kết anh em**. A và B cùng là con của R; B không nằm trong cây con A.
4. Preorder: `R,A,D,E,B,C,F`. Postorder: `D,E,A,B,F,C,R`. Level-order: `R,A,B,C,D,E,F`.
5. Mảng động: **O(1)** để lấy `children[400]` khi chỉ số hợp lệ; FCNS: **O(i+1)** theo `next_sibling`, tức phải đi qua khoảng 401 nút kể cả nút đầu.
6. Đặt `X.next_sibling = A.next_sibling` trước, sau đó `A.next_sibling = X`; kết quả A → X → B → C.
7. Cần B và **anh em trước A** (hoặc liên kết tới B), từ đó gán `A.next_sibling=C` và tách `B.next_sibling=None`. Nếu chỉ có B và R, thường phải duyệt từ `R.first_child` để tìm A, tốn O(d).
8. Với cha có `d≥1` con, có 1 `first_child` và `d-1` `next_sibling`, tổng là d. Cộng mọi cha bằng `n-1` cạnh; nhưng hai **ô trường** vẫn được cấp cho mỗi nút.
9. Chiều cao cây tổng quát là **1 cạnh**. Trong FCNS, 1.000 anh em được nối bởi `next_sibling`; thuật toán chiều cao của cây nhị phân mã hóa có thể tính cả đường này như nhiều cạnh.
10. **Có thể**. Chuyển đổi chỉ tạo nút cấu trúc mới; `value` có thể vẫn trỏ tới cùng đối tượng nghiệp vụ mutable. Muốn độc lập phải sao chép hoặc dùng dữ liệu bất biến.
11. Tạo **chu trình**, đồng thời phá định nghĩa mỗi nút có đường cha hợp lệ tới gốc; bước nối O(1) không thay thế kiểm tra tổ tiên/hậu duệ.
12. Ưu tiên **children list** dùng mảng động: lấy con theo chỉ số O(1), duyệt O(d). FCNS cũng duyệt được nhưng lấy con thứ i phải duyệt liên kết, đổi lại có thể ít metadata container hơn.
13. Thêm `last_child` cho cha để nối cuối O(1) khi hợp lệ. Mỗi thao tác xóa con cuối, thay nhóm con, chuyển nhánh hoặc tạo/xóa nút đầu phải cập nhật last_child đúng với bất biến.
14. Vì hàm dùng vòng `while` để duyệt các anh em **tuần tự**, chỉ gọi đệ quy khi đi xuống `first_child` của từng nút. Độ sâu lồng nhau phụ thuộc số cấp cha–con trên một đường, tức O(h+1).

## Ghi nhớ

**Cây tổng quát có gốc** cho phép một nút có bất kỳ số con nào. Với **danh sách con**, mỗi nút giữ `children=[c_0,c_1,...]`, rất thuận tiện khi truy cập con theo chỉ số và duyệt theo thứ tự. Với **con đầu–anh em kế**, mỗi nút chỉ giữ `first_child` và `next_sibling`; từ con đầu, ta theo các liên kết anh em để liệt kê hết con của một cha.

Hai biểu diễn lưu cùng quan hệ cha–con và **thứ tự con** nếu chuyển đổi đúng, đều dùng **Θ(n)** bộ nhớ và duyệt toàn cây trong **Θ(n)** thời gian. Tuy nhiên, children list có thể lấy con thứ i trong O(1) với mảng động, còn FCNS phải duyệt O(i+1); FCNS chèn vào đầu chuỗi con O(1), nhưng thêm cuối có thể O(d) nếu không lưu nút cuối.

Khi thiết kế hoặc sửa cây, phải giữ bất biến **một gốc, mỗi nút khác gốc có một cha, không chu trình, mọi nút đến được từ gốc**. Đặc biệt, **`next_sibling` không phải cạnh cha–con**: hiểu đúng liên kết này là điều kiện để duyệt, chuyển đổi, tính chiều cao và cập nhật cây chính xác.
