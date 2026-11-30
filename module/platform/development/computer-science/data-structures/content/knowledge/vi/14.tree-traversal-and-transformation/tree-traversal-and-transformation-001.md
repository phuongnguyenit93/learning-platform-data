# Duyệt trước, giữa, sau và ý nghĩa thứ tự xử lý nút

Trong chương **Duyệt và biến đổi cây** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, sau khi biết một cây được tạo từ các nút và liên kết cha–con, ta cần trả lời câu hỏi: **Nên xử lý nút cha trước, giữa hay sau những nút con?** Cùng một cây, chỉ cần thay đổi thời điểm xử lý nút, ta thu được ba thứ tự duyệt khác nhau: **preorder (duyệt trước), inorder (duyệt giữa)** và **postorder (duyệt sau)**.

Đây không đơn thuần là ba cách in danh sách nút. Thứ tự duyệt quyết định dữ liệu nào **đã có sẵn** ở thời điểm xử lý: thông tin từ cha, kết quả cây con bên trái hay kết quả của cả hai cây con. Lựa chọn đúng giúp viết thuật toán tính chiều cao, đánh giá biểu thức, sao chép hoặc biến đổi cây, truy vấn cây tìm kiếm và giải phóng cấu trúc một cách dễ chứng minh.

Bài học sử dụng **cây nhị phân có thứ tự trái/phải** làm mô hình chính. Ta sẽ phân tích bất biến, xây mã Python đệ quy và không đệ quy, so sánh độ phức tạp thời gian/bộ nhớ, liên hệ với mảng, danh sách liên kết, stack, queue, bảng băm, heap và đồ thị để xác định khi nào mỗi kiểu duyệt phù hợp.

## 1. Cây nhị phân và ý nghĩa của thứ tự trái/phải

Một **cây nhị phân (binary tree)** là cấu trúc phân cấp, trong đó mỗi nút có nhiều nhất **hai vị trí con**: `left` và `right`. Mỗi vị trí có thể chứa một nút khác hoặc rỗng. Theo mô hình cây thông thường, một nút không được làm con của nhiều cha và không có chu trình.

Ta dùng cây mẫu sau trong suốt bài:

```text
                    A
                  /   \
                 B     C
                / \     \
               D   E     F
```

Các liên kết là:

- `A.left = B` và `A.right = C`.
- `B.left = D` và `B.right = E`.
- `C.left = None` và `C.right = F`.
- `D`, `E` và `F` là **lá (leaf)**: không có con.

Cây có sáu nút. Thứ tự **trái trước, phải sau** là một phần của đặc tả; đổi hai con không giữ nguyên thứ tự duyệt, dù tập giá trị vẫn là `{A,B,C,D,E,F}`.

### 1.1. Các khái niệm nền tảng

| Khái niệm | Ý nghĩa trong bài |
|---|---|
| **Root / gốc** | Nút đầu tiên của cây: `A`. |
| **Parent / cha** | Nút có liên kết dẫn tới nút con; `B` là cha của `D` và `E`. |
| **Left subtree / cây con trái** | Cây bắt đầu từ `node.left`, có thể rỗng. |
| **Right subtree / cây con phải** | Cây bắt đầu từ `node.right`, có thể rỗng. |
| **Leaf / lá** | Nút không có cả hai con. |
| **Depth / độ sâu** | Số cạnh từ gốc đến nút; gốc có depth 0. |
| **Height / chiều cao** | Trong bài, `h` là **số nút trên đường dài nhất từ gốc tới lá**; cây rỗng có `h=0`, cây một nút có `h=1`. |
| **Visit / xử lý nút** | Công việc cần làm tại nút: ghi nhận giá trị, cộng tổng, kiểm tra điều kiện, cập nhật cấu trúc... |

Định nghĩa chiều cao cần được nói rõ. Một số tài liệu tính chiều cao bằng **số cạnh** trên đường dài nhất, nên có thể chênh đúng một đơn vị so với quy ước `h` trong bài. Các kết luận Big-O không đổi.

### 1.2. Bất biến cấu trúc trước khi duyệt

Với cây liên kết thông thường:

1. `root` có thể là `None` (cây rỗng).
2. Mỗi nút thuộc cây chỉ được đi tới qua **một đường từ gốc**.
3. Không có chu trình ngược về tổ tiên.
4. Một nút được nhận diện bằng **đối tượng/vị trí nút**, không chỉ bằng giá trị: hai nút khác nhau có thể cùng giá trị `5`.
5. Vị trí con trái và con phải được giữ ổn định trong lúc duyệt, trừ khi thuật toán có quy tắc biến đổi rõ ràng.

Nếu các liên kết tạo ra **đồ thị có chu trình** hoặc **cây con dùng chung giữa nhiều cha**, mã duyệt cây thuần túy có thể lặp vô hạn hoặc xử lý cùng một đối tượng nhiều lần. Trường hợp đó cần xác định lại ngữ nghĩa và có thể phải dùng tập `visited` như khi duyệt đồ thị.

## 2. Ba quy tắc DFS trên cùng một nút

Cả preorder, inorder và postorder đều là những cách **duyệt theo chiều sâu (depth-first traversal)** trên cây nhị phân. Sự khác nhau nằm ở thời điểm gọi hành động `visit(node)` so với hai cây con.

| Kiểu duyệt | Quy tắc | Tên tiếng Anh | Thời điểm xử lý nút cha |
|---|---|---|---|
| **Duyệt trước** | **Nút → Trái → Phải** | Preorder / NLR | Trước khi xử lý cả hai cây con. |
| **Duyệt giữa** | **Trái → Nút → Phải** | Inorder / LNR | Sau cây con trái và trước cây con phải. |
| **Duyệt sau** | **Trái → Phải → Nút** | Postorder / LRN | Sau khi xử lý cả hai cây con. |

Chữ `N` là hành động xử lý **nút hiện tại** (*node*), `L` là duyệt **cây con trái** (*left*), `R` là duyệt **cây con phải** (*right*).

### 2.1. Kết quả trên cây mẫu

```text
                    A
                  /   \
                 B     C
                / \     \
               D   E     F

Preorder:  A → B → D → E → C → F
Inorder:   D → B → E → A → C → F
Postorder: D → E → B → F → C → A
```

**Kiểm tra bằng tay:**

- Preorder xử lý `A` ngay, rồi toàn bộ cây con `B`, sau đó cây con `C`.
- Inorder xử lý toàn bộ cây `B`, sau đó tới `A`, rồi toàn bộ cây `C`.
- Postorder hoàn thành cây `B` và cây `C` trước, cuối cùng mới xử lý `A`.

Ba kết quả đều có **chính xác sáu lần xử lý nút**. Thay đổi thứ tự không làm mất hay sinh thêm nút nếu thuật toán đúng và cây không bị sửa trong lúc duyệt.

### 2.2. Với một lá hoặc cây rỗng

Một nút lá `D` có hai cây con rỗng. Cả ba thứ tự đều chỉ sinh `D`. Với `root=None`, không có gì để xử lý. Đây là các **điều kiện cơ sở** của thuật toán đệ quy.

## 3. Duyệt trước (preorder): xử lý cha rồi truyền xuống con

Quy tắc:

```text
preorder(node):
    nếu node rỗng: return
    visit(node)
    preorder(node.left)
    preorder(node.right)
```

**Ý nghĩa:** tại thời điểm `visit(node)`, ta đã đến nút cha nhưng **chưa xử lý cây con của nó** theo cùng thuật toán. Điều này phù hợp với các công việc **từ trên xuống (top-down)**, khi quyết định hoặc ngữ cảnh của nút cha cần được truyền cho các nút con.

### 3.1. Minh họa thứ tự gọi hàm

```text
preorder(A)
  visit A
  preorder(B)
    visit B
    preorder(D)
      visit D
    preorder(E)
      visit E
  preorder(C)
    visit C
    preorder(F)
      visit F

Kết quả: A, B, D, E, C, F
```

Mỗi lần vào một nút, thuật toán xử lý nút đó ngay rồi đi sâu hết nhánh trái trước. Chỉ sau khi hoàn tất nhánh trái mới chuyển sang nhánh phải.

### 3.2. Các tình huống phù hợp

- **Xuất sơ đồ phân cấp:** in thư mục trước khi in các phần tử bên trong, hiển thị cấu trúc tổ chức theo cha rồi con.
- **Truyền thuộc tính từ cha xuống con:** tính đường dẫn từ gốc, depth, quyền truy cập kế thừa hoặc phép biến đổi tọa độ trong cây cảnh.
- **Khởi tạo hoặc tạo bản sao nút cha trước:** cấp phát nút mới trước khi lần lượt xây các cây con.
- **Biểu thức tiền tố (prefix notation):** toán tử được viết trước các toán hạng trong cây biểu thức.

Ví dụ cần ghi cặp `(giá trị, độ sâu)` theo preorder:

```python
def preorder_with_depth(root):
    result = []

    def walk(node, depth):
        if node is None:
            return
        result.append((node.value, depth))
        walk(node.left, depth + 1)
        walk(node.right, depth + 1)

    walk(root, 0)
    return result
```

Với cây mẫu, kết quả là:

```text
[("A",0), ("B",1), ("D",2), ("E",2), ("C",1), ("F",2)]
```

`depth` của cha phải biết trước khi tính `depth+1` cho con. Vì vậy, lối duyệt preorder phản ánh tự nhiên **luồng thông tin cha → con**.

### 3.3. Không phải mọi công việc “trên cây” đều nên dùng preorder

Nếu cần biết **chiều cao cây con** hoặc tổng số nút **đã xử lý của hai cây con**, tại thời điểm xử lý cha theo preorder, kết quả đó chưa có sẵn theo một lượt duyệt thông thường. Có thể thiết kế thuật toán khác hoặc duyệt bổ sung, nhưng cách tự nhiên hơn là **postorder**.

## 4. Duyệt giữa (inorder): xử lý cha giữa trái và phải

Quy tắc:

```text
inorder(node):
    nếu node rỗng: return
    inorder(node.left)
    visit(node)
    inorder(node.right)
```

**Ý nghĩa:** khi xử lý nút, toàn bộ cây con trái đã được duyệt, còn cây con phải chưa được duyệt. Đây là thứ tự quan trọng cho **cây tìm kiếm nhị phân (BST)** và cách viết biểu thức dạng trung tố.

### 4.1. Theo dõi trên cây mẫu

```text
inorder(A):
    inorder(B):
        inorder(D): visit D
        visit B
        inorder(E): visit E
    visit A
    inorder(C):
        inorder(None): không làm gì
        visit C
        inorder(F): visit F

Kết quả: D, B, E, A, C, F
```

### 4.2. Vì sao inorder của BST cho các khóa theo thứ tự?

Một **BST hợp lệ** với khóa không trùng theo chính sách của ví dụ có bất biến:

- Mọi khóa trong cây con trái của `node` **nhỏ hơn** `node.key`.
- Mọi khóa trong cây con phải **lớn hơn** `node.key`.
- Hai cây con cũng thỏa bất biến BST.

Khi duyệt **Trái → Nút → Phải**, ta lần lượt gặp các khóa nhỏ hơn, rồi khóa tại nút, rồi các khóa lớn hơn. Áp dụng lập luận tương tự cho mọi cây con, danh sách khóa được sinh ra **tăng dần**.

Ví dụ BST:

```text
                       8
                     /   \
                    3     10
                   / \      \
                  1   6      14
                     / \     /
                    4   7   13

Inorder:
1 → 3 → 4 → 6 → 7 → 8 → 10 → 13 → 14
```

Đây là tính chất do **invariant BST kết hợp với inorder**, không phải do riêng thuật toán inorder “tự sắp xếp” dữ liệu.

**Phản ví dụ:** với cây chữ `A/B/C/D/E/F` ở đầu bài, inorder cho `D,B,E,A,C,F`, không phải thứ tự chữ cái. Nếu cây nhị phân không thỏa invariant tìm kiếm, inorder **không bảo đảm sorted output**.

### 4.3. Khi nào dùng inorder?

- Xuất các khóa của BST **theo thứ tự** mà không cần tạo một bản sao rồi sắp xếp.
- Lấy phần tử **nhỏ nhất/kế tiếp/lớn nhất** của một cây tìm kiếm.
- Duyệt theo khoảng khóa bằng cách **cắt tỉa nhánh** không liên quan trong BST.
- Tạo dạng **trung tố (infix)** của một cây biểu thức nhị phân.

Đối với biểu thức, thứ tự inorder thô chưa đủ để giữ đúng ý nghĩa nếu có độ ưu tiên toán tử. Ví dụ `A + B * C` và `(A + B) * C` có thể cần dấu ngoặc khi biểu diễn. Phần sau sẽ minh họa cách sinh biểu thức trung tố **có ngoặc**.

### 4.4. Inorder không có nghĩa chuẩn chung cho cây nhiều con

Preorder và postorder có thể mở rộng một cách tự nhiên tới **cây có danh sách con có thứ tự**: xử lý cha trước mọi con hoặc xử lý cha sau mọi con.

Với **inorder**, phải biết **xử lý cha ở giữa những cây con nào**. Trong cây nhị phân, vị trí đó được xác định rõ bởi hai nhánh trái/phải. Với một nút có 3, 4 hoặc nhiều con, không có một quy tắc inorder duy nhất được mọi tài liệu và API mặc định sử dụng.

## 5. Duyệt sau (postorder): hoàn thành con rồi xử lý cha

Quy tắc:

```text
postorder(node):
    nếu node rỗng: return
    postorder(node.left)
    postorder(node.right)
    visit(node)
```

**Ý nghĩa:** tại thời điểm `visit(node)`, cả hai cây con đã được xử lý. Ta có thể dùng kết quả đã tính từ các con để tạo kết quả của nút cha. Đây là lối tư duy **từ dưới lên (bottom-up)**.

### 5.1. Lần theo cây mẫu

```text
postorder(A):
    postorder(B):
        postorder(D): visit D
        postorder(E): visit E
        visit B
    postorder(C):
        postorder(F): visit F
        visit C
    visit A

Kết quả: D, E, B, F, C, A
```

### 5.2. Bài toán tổng hợp dữ liệu cây con

Chiều cao theo số nút của một cây nhị phân thỏa:

\[
height(node)=
\begin{cases}
0,& node=None,\\
1+\max(height(node.left),height(node.right)),& node\ne None.
\end{cases}
\]

Ta cần biết chiều cao của cả cây con trái và phải **trước khi tính chiều cao của cha**. Mã đệ quy tự nhiên là:

```python
def height(root):
    if root is None:
        return 0

    left_height = height(root.left)
    right_height = height(root.right)
    return 1 + max(left_height, right_height)
```

Thao tác `return` tại nút cha xảy ra **sau khi** hai lời gọi đệ quy kết thúc, tương ứng với ý tưởng postorder.

Tương tự, nếu nút lưu số:

\[
sum(node)=node.value+sum(node.left)+sum(node.right).
\]

`sum(None)=0`. Không cần duyệt cây thêm lần nữa cho mỗi nút cha; một lượt postorder có thể tính kết quả trong Θ(n) thời gian.

### 5.3. Những tình huống phù hợp

- Tính **kích thước, tổng, chiều cao, giá trị tối ưu** của mỗi cây con.
- **Đánh giá cây biểu thức:** toán hạng phải được tính trước khi áp dụng toán tử cha.
- **Xóa/giải phóng cây con:** xử lý các nút con trước khi bỏ nút cha, đặc biệt trong ngôn ngữ quản lý bộ nhớ thủ công.
- **Biến đổi cây bottom-up:** gộp, rút gọn biểu thức, tính thuộc tính tổng hợp hoặc nén cây.
- Sinh **biểu thức hậu tố (postfix/RPN)**, nơi toán tử nằm sau các toán hạng.

Không phải mọi thuật toán postorder đều cần **tạo mảng thứ tự duyệt**. Nhiều thuật toán tính một giá trị và trả ngược lên qua lời gọi đệ quy, sử dụng ngăn xếp lời gọi làm cấu trúc điều phối.

## 6. Cài đặt Python cơ sở: cùng một cây, ba thứ tự

Để quan sát trực tiếp, ta định nghĩa một nút nhị phân chung. `value` có thể là chuỗi, số hoặc token biểu thức; ví dụ duyệt chỉ đọc giá trị.

```python
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterator


@dataclass(slots=True)
class Node:
    value: object
    left: Node | None = None
    right: Node | None = None


def preorder(root: Node | None) -> Iterator[object]:
    if root is None:
        return
    yield root.value
    yield from preorder(root.left)
    yield from preorder(root.right)


def inorder(root: Node | None) -> Iterator[object]:
    if root is None:
        return
    yield from inorder(root.left)
    yield root.value
    yield from inorder(root.right)


def postorder(root: Node | None) -> Iterator[object]:
    if root is None:
        return
    yield from postorder(root.left)
    yield from postorder(root.right)
    yield root.value


root = Node(
    "A",
    Node("B", Node("D"), Node("E")),
    Node("C", None, Node("F")),
)

assert list(preorder(root)) == ["A", "B", "D", "E", "C", "F"]
assert list(inorder(root)) == ["D", "B", "E", "A", "C", "F"]
assert list(postorder(root)) == ["D", "E", "B", "F", "C", "A"]

assert list(preorder(None)) == []
assert list(inorder(None)) == []
assert list(postorder(None)) == []
```

Ở đây dùng **generator** (`yield`) thay vì gom ngay mọi phần tử vào một list. Người gọi có thể đọc kết quả theo dòng, ví dụ:

```python
for label in preorder(root):
    print(label)
```

Điều này tránh việc phải tạo **danh sách chứa `n` giá trị** nếu chỉ cần xử lý từng giá trị một lần. Tuy vậy, generator đệ quy vẫn giữ các khung gọi trên đường từ gốc tới nút đang xét: bộ nhớ điều phối là O(h), không phải O(1) cho mọi hình dạng cây.

### 6.1. Không nhầm giá trị với danh tính nút

Giả sử cả nút trái và nút phải của gốc đều có `value=5`. Thuật toán vẫn phải thăm **hai nút khác nhau**. Nếu viết phép duyệt chỉ dựa trên tập các giá trị đã thấy để bỏ trùng, ta có thể bỏ sót nút hợp lệ.

Trong một cây đúng, **không cần tập visited** nếu mỗi nút có đúng một đường từ gốc. `visited` thường dành cho đồ thị có chu trình hoặc các liên kết nút dùng chung, nhưng dùng nó cũng thay đổi ngữ nghĩa nếu cần xử lý mỗi **lần xuất hiện** trong cấu trúc chia sẻ.

## 7. Duyệt không đệ quy: tự quản lý stack

Đệ quy dễ đọc, nhưng với cây sâu, số khung gọi có thể lớn. Ta có thể chuyển các thuật toán DFS thành vòng lặp dùng **stack tường minh**. Việc chọn thứ tự đẩy vào stack là rất quan trọng vì stack tuân theo **LIFO**.

### 7.1. Preorder dùng một stack

Mong muốn `Nút → Trái → Phải`. Sau khi lấy một nút khỏi stack, ta cần đi vào **trái trước**. Do đó, phải **đẩy con phải trước rồi mới đẩy con trái**:

```python
def preorder_iter(root):
    if root is None:
        return

    pending = [root]
    while pending:
        node = pending.pop()
        yield node.value

        if node.right is not None:
            pending.append(node.right)
        if node.left is not None:
            pending.append(node.left)


assert list(preorder_iter(root)) == list(preorder(root))
```

Ví dụ khi lấy `A`, stack được thêm `C` trước, rồi `B`; do LIFO, `B` được lấy ra trước. Nếu đổi thứ tự đẩy, ta sẽ nhận **Nút → Phải → Trái**, không phải preorder đã định nghĩa.

**Bất biến stack:** các nút chờ trong `pending` là các gốc cây con chưa được xử lý; nút ở đỉnh stack là nút cần xử lý tiếp theo để tạo đúng thứ tự preorder.

### 7.2. Inorder dùng stack và con trỏ `current`

Duyệt giữa yêu cầu đi **hết nhánh trái** trước khi xử lý nút cha. Một vòng lặp có thể mô phỏng hành vi đó:

```python
def inorder_iter(root):
    pending = []
    current = root

    while current is not None or pending:
        while current is not None:
            pending.append(current)
            current = current.left

        current = pending.pop()
        yield current.value
        current = current.right


assert list(inorder_iter(root)) == list(inorder(root))
```

Ý nghĩa từng bước:

1. Đi hết về trái, đồng thời lưu các tổ tiên cần quay lại.
2. Khi không còn con trái, lấy tổ tiên gần nhất ra để xử lý.
3. Chuyển sang cây con phải của nút vừa xử lý.
4. Lặp lại cho tới khi không còn nút hiện tại và stack rỗng.

**Bất biến stack:** một nút trên stack chưa được xử lý, và ta vẫn đang/đã xử lý cây con trái của nó trước khi quay lại nút ấy.

### 7.3. Postorder dùng cặp `(node, ready)`

Với `Trái → Phải → Nút`, ta không thể xử lý nút ngay khi lấy nó ra lần đầu. Một cách rõ ràng là đặt nút lên stack **hai trạng thái**:

- `ready=False`: cần lập lịch xử lý hai cây con trước.
- `ready=True`: hai cây con đã đến lượt trước đó, bây giờ có thể xử lý nút.

```python
def postorder_iter(root):
    if root is None:
        return

    pending = [(root, False)]

    while pending:
        node, ready = pending.pop()

        if node is None:
            continue

        if ready:
            yield node.value
        else:
            # Đẩy "xử lý nút" trước, để nó nằm dưới các công việc con.
            pending.append((node, True))
            pending.append((node.right, False))
            pending.append((node.left, False))


assert list(postorder_iter(root)) == list(postorder(root))
```

Vì LIFO, khung xử lý con trái nằm trên cùng; tiếp đến con phải; cuối cùng mới đến `(node, True)`. Đây là phiên bản tường minh của thứ tự **LRN**.

Cách này không cần sửa cấu trúc cây; bộ nhớ phụ trợ là O(h) với cây nhị phân có chiều cao `h`, tính cả các công việc đang chờ. Nếu phải lưu **toàn bộ kết quả vào một list**, cộng thêm O(n) bộ nhớ đầu ra.

### 7.4. Không phải “không đệ quy” đồng nghĩa O(1) bộ nhớ

Vòng lặp sử dụng stack tường minh thường cần O(h) phần tử chờ, tương tự số khung gọi của bản đệ quy. Nó giúp tránh giới hạn đệ quy của ngôn ngữ và cho phép kiểm soát tiến trình, nhưng không tự biến chi phí bộ nhớ thành O(1).

Có những kỹ thuật chuyên dụng như **Morris traversal** tận dụng liên kết tạm trong cây để giảm bộ nhớ phụ trợ xuống O(1) cho một số kiểu duyệt. Tuy nhiên, kỹ thuật đó **tạm thay đổi con trỏ**, cần khôi phục chính xác ngay cả khi có lỗi và không phù hợp với mọi cây bất biến hoặc hệ thống có nhiều luồng đọc. Không cần sử dụng nó để hiểu ba thứ tự cơ bản.

## 8. Chứng minh tính đúng và độ phức tạp

### 8.1. Chứng minh bằng quy nạp cấu trúc

Đối với mỗi thuật toán đệ quy, xét cây `T` có gốc `r`, cây con trái `L` và cây con phải `R`.

**Cơ sở:** cây rỗng không có nút, thuật toán không sinh giá trị; đúng với bất kỳ thứ tự nào.

**Giả thiết quy nạp:** các lời gọi trên `L` và `R` sinh đúng thứ tự mong muốn trên từng cây con.

**Bước quy nạp:**

- Preorder sinh `r`, rồi kết quả preorder của `L`, rồi preorder của `R`: đúng NLR.
- Inorder sinh inorder của `L`, rồi `r`, rồi inorder của `R`: đúng LNR.
- Postorder sinh postorder của `L`, rồi postorder của `R`, rồi `r`: đúng LRN.

Ba phần không trùng nút trong một cây hợp lệ; vậy mọi nút được xử lý đúng một lần, đúng thứ tự. Với các bản iterative, stack lưu chính xác **công việc còn lại** theo thứ tự đối nghịch với thứ tự lấy LIFO; có thể đối chiếu từng bước với lời gọi đệ quy tương ứng.

### 8.2. Thời gian

Gọi `n` là số nút. Khi xử lý một nút mất O(1):

\[
T(n)=T(n_L)+T(n_R)+O(1),
\]

với `n_L+n_R=n-1`. Vì mỗi nút chỉ tạo số công việc hằng số, tổng thời gian của cả ba kiểu duyệt là:

\[
\boxed{T(n)=\Theta(n)}.
\]

Điều này áp dụng cho cả bản đệ quy và các bản iterative đã trình bày, giả định thao tác xử lý nút đơn giản. Nếu `visit(node)` phải sao chép một chuỗi dài, tìm kiếm trong một danh sách lớn hoặc sắp xếp dữ liệu, cần **cộng thêm chi phí riêng** của việc xử lý.

Nếu mục tiêu là **xuất ra `n` giá trị**, bản thân việc xuất cũng cần Ω(n) công và O(n) dung lượng kết quả nếu lưu tất cả vào bộ nhớ.

### 8.3. Bộ nhớ phụ trợ và chiều cao cây

| Hình dạng cây | Chiều cao `h` theo số nút | Ngăn xếp đệ quy / tường minh | Tổng thời gian duyệt |
|---|---:|---:|---:|
| Cây rỗng | 0 | O(1) | O(1) |
| Cây một nút | 1 | O(1) | Θ(1) |
| Cây nhị phân cân bằng theo chiều cao | Θ(log n) | O(log n) | Θ(n) |
| Cây lệch hoàn toàn như danh sách liên kết | Θ(n) | O(n) | Θ(n) |

Độ phức tạp **bộ nhớ phụ trợ là O(h)** cho các thuật toán trong bài, không tính danh sách kết quả. Trong trường hợp xấu nhất `h=n`, bộ nhớ có thể O(n). Với cây có chiều cao cân bằng, bộ nhớ chỉ O(log n).

Python có giới hạn độ sâu đệ quy; với cây rất lệch, hàm đệ quy có thể gặp `RecursionError`. Bản iterative quản lý stack tường minh có thể tránh giới hạn khung gọi này, dù vẫn phải cấp phát O(h) bộ nhớ cho các nút chờ.

## 9. Postorder để tính thuộc tính từ dưới lên

Những thuật toán tổng hợp theo cây con là ví dụ quan trọng cho ý nghĩa của thứ tự xử lý. Ta áp dụng với BST số nguyên ở mục 4.

### 9.1. Tính số nút, tổng và chiều cao chỉ bằng một lượt

```python
def aggregate(root):
    """Trả (số nút, tổng giá trị, chiều cao tính theo số nút)."""
    if root is None:
        return 0, 0, 0

    left_count, left_sum, left_height = aggregate(root.left)
    right_count, right_sum, right_height = aggregate(root.right)

    count = 1 + left_count + right_count
    total = root.value + left_sum + right_sum
    h = 1 + max(left_height, right_height)
    return count, total, h


bst = Node(
    8,
    Node(3, Node(1), Node(6, Node(4), Node(7))),
    Node(10, None, Node(14, Node(13))),
)

assert list(inorder(bst)) == [1, 3, 4, 6, 7, 8, 10, 13, 14]
assert aggregate(bst) == (9, 66, 4)
```

Mỗi nút chỉ gọi đệ quy trên hai con **một lần**, rồi kết hợp kết quả trong O(1). Vì vậy, thời gian tổng thể Θ(n), bộ nhớ phụ trợ O(h).

Nếu thay bằng cách “ở mỗi nút, gọi hàm duyệt toàn bộ cây con để đếm lại”, ta có thể xử lý cùng nút nhiều lần. Với cây lệch, cách lặp tính kích thước cây con như vậy có thể sinh tổng công `1+2+\dots+n=\Theta(n^2)`. Việc **trả kết quả của con lên cha** giúp tránh công việc lặp.

### 9.2. Tổng hợp khác với in postorder

Hàm `aggregate` **không in** các nút theo thứ tự `D,E,B,...`. Nó xử lý các cây con trước khi tính kết quả tại cha: chính đó là **ý nghĩa thuật toán của postorder**. Thuật toán duyệt không nhất thiết tạo ra một dãy các nhãn; nó có thể tạo một giá trị, một trạng thái hay một cây mới.

## 10. Preorder để truyền trạng thái từ trên xuống

Giả sử mỗi nút có một trọng số, cần tính tổng trọng số từ gốc đến nút ấy. Khi tới con, ta phải biết tổng trên đường tới cha.

```python
def root_to_node_sums(root):
    result = []

    def walk(node, inherited):
        if node is None:
            return

        current = inherited + node.value
        result.append((node.value, current))

        walk(node.left, current)
        walk(node.right, current)

    walk(root, 0)
    return result


numeric_tree = Node(
    5,
    Node(2, Node(1), Node(3)),
    Node(8),
)

assert root_to_node_sums(numeric_tree) == [
    (5, 5),
    (2, 7),
    (1, 8),
    (3, 10),
    (8, 13),
]
```

Ở đây `inherited` là thông tin từ tổ tiên; `current` phải được tính **trước** khi truyền xuống hai cây con. Preorder phù hợp với hướng phụ thuộc này.

Nếu thay yêu cầu thành “tổng của **mọi nút trong cây con** tại mỗi vị trí”, cần tính hai cây con trước; đó là bài toán bottom-up, phù hợp postorder.

### 10.1. Khi cần cả thông tin từ trên xuống và dưới lên

Một số bài toán phức tạp yêu cầu biết:

- Thông tin từ tổ tiên của nút.
- Thông tin tổng hợp trong cây con.
- Thông tin từ phần cây **ngoài** cây con đó.

Chúng có thể cần **hai lượt**: một lượt postorder tính thông tin cây con và một lượt preorder truyền thông tin từ cha. Ví dụ kỹ thuật *rerooting dynamic programming* trên cây thường dùng cách này. Không nên ép mọi thông tin vào một thứ tự duy nhất nếu hướng phụ thuộc yêu cầu nhiều lượt.

## 11. Cây biểu thức: tiền tố, trung tố và hậu tố

Một ứng dụng kinh điển là **cây biểu thức (expression tree)**. Mỗi toán tử nhị phân là nút trong, còn toán hạng là lá.

Xét biểu thức:

\[
(3+4)\times(5-2).
\]

Biểu diễn cây:

```text
                  *
                /   \
               +     -
              / \   / \
             3   4 5   2
```

Ba thứ tự duyệt cho ba dạng ký pháp:

| Kiểu duyệt | Dãy token | Dạng biểu thức |
|---|---|---|
| **Preorder** | `* + 3 4 - 5 2` | **Tiền tố (prefix)**: toán tử trước hai toán hạng. |
| **Inorder** | `3 + 4 * 5 - 2` | **Trung tố (infix)**: toán tử giữa hai toán hạng; cần **ngoặc** để giữ cấu trúc cây. |
| **Postorder** | `3 4 + 5 2 - *` | **Hậu tố (postfix/RPN)**: toán tử xuất hiện sau hai toán hạng. |

Chuỗi token inorder thô `3 + 4 * 5 - 2` **không giữ đúng cấu trúc** nếu được tính theo quy tắc ưu tiên thông thường. Dạng trung tố đúng với cây này là:

```text
((3 + 4) * (5 - 2))
```

### 11.1. Cài đặt và kiểm tra bằng Python

```python
expr = Node(
    "*",
    Node("+", Node(3), Node(4)),
    Node("-", Node(5), Node(2)),
)

prefix = " ".join(str(token) for token in preorder(expr))
postfix = " ".join(str(token) for token in postorder(expr))

assert prefix == "* + 3 4 - 5 2"
assert postfix == "3 4 + 5 2 - *"


def infix_tokens(node):
    if node is None:
        return

    if node.left is None and node.right is None:
        yield str(node.value)
        return

    if node.left is None or node.right is None:
        raise ValueError("Toán tử nhị phân phải có hai con")

    yield "("
    yield from infix_tokens(node.left)
    yield f" {node.value} "
    yield from infix_tokens(node.right)
    yield ")"


assert "".join(infix_tokens(expr)) == "((3 + 4) * (5 - 2))"
```

Ở đây dùng generator và `join` khi xuất trung tố để tránh việc phải tạo các bản sao chuỗi tiền tố nhiều lần bằng phép nối lặp. Với token có tổng chiều dài ký tự `L`, công xuất văn bản còn phụ thuộc `L` chứ không chỉ số nút.

### 11.2. Đánh giá biểu thức bằng postorder

Vì toán tử cần kết quả của hai toán hạng, ta tính cây con trước:

```python
def evaluate_expression(node):
    if node is None:
        raise ValueError("Biểu thức thiếu nút")

    # Ví dụ giới hạn: lá là số nguyên, nút trong là toán tử +, -, *.
    if node.left is None and node.right is None:
        if not isinstance(node.value, int):
            raise ValueError("Lá phải chứa số nguyên")
        return node.value

    if node.left is None or node.right is None:
        raise ValueError("Toán tử nhị phân phải có đủ hai con")

    left_value = evaluate_expression(node.left)
    right_value = evaluate_expression(node.right)

    if node.value == "+":
        return left_value + right_value
    if node.value == "-":
        return left_value - right_value
    if node.value == "*":
        return left_value * right_value
    raise ValueError("Toán tử không được hỗ trợ")


assert evaluate_expression(expr) == 21
```

Không phải vì ta **in** ký pháp hậu tố mà phép tính đúng; nguyên nhân là **thứ tự phụ thuộc**: giá trị hai cây con đã được tính trước khi áp dụng toán tử nút cha.

Nếu cho phép phép chia, lũy thừa hay toán tử đơn ngôi, phải bổ sung đặc tả kiểu toán tử và quy tắc đánh giá. Ví dụ trong bài chủ động giới hạn ba toán tử nhị phân.

### 11.3. Postfix và stack

Dãy postfix có thể được tính bằng **stack**: đọc token từ trái sang phải, đẩy toán hạng; gặp toán tử nhị phân thì lấy **toán hạng phải trước**, rồi toán hạng trái, tính và đẩy kết quả. Điều này cho thấy sự liên hệ giữa duyệt cây và các cấu trúc tuyến tính.

```python
def evaluate_postfix(tokens):
    pending = []

    for token in tokens:
        if isinstance(token, int):
            pending.append(token)
            continue

        if len(pending) < 2:
            raise ValueError("Thiếu toán hạng")

        right = pending.pop()
        left = pending.pop()

        if token == "+":
            pending.append(left + right)
        elif token == "-":
            pending.append(left - right)
        elif token == "*":
            pending.append(left * right)
        else:
            raise ValueError("Toán tử không hợp lệ")

    if len(pending) != 1:
        raise ValueError("Biểu thức hậu tố không hợp lệ")
    return pending[0]


assert evaluate_postfix(list(postorder(expr))) == 21
```

Với `n` token, chương trình đọc mỗi token một lần và thực hiện số thao tác stack hữu hạn trên mỗi token: O(n) thời gian; bộ nhớ stack tối đa O(n) trong trường hợp tổng quát.

## 12. Biến đổi cây: thứ tự thao tác có thể đổi tính đúng

Trong một thuật toán **chỉ đọc**, ba thứ tự đều thăm cùng tập nút, chỉ khác thứ tự xuất. Nhưng với thuật toán **sửa cấu trúc**, thời điểm đổi liên kết có thể quyết định ta còn tới được các cây con hay không.

### 12.1. Đảo gương cây (mirror)

Đảo gương cây nhị phân nghĩa là **hoán đổi left và right của mọi nút**. Có thể thực hiện theo postorder:

```python
def mirror_postorder(node):
    if node is None:
        return

    mirror_postorder(node.left)
    mirror_postorder(node.right)
    node.left, node.right = node.right, node.left


sample = Node(
    "A",
    Node("B", Node("D"), Node("E")),
    Node("C", None, Node("F")),
)

mirror_postorder(sample)

assert list(preorder(sample)) == ["A", "C", "F", "B", "E", "D"]

# Đảo gương lần nữa khôi phục thứ tự ban đầu.
mirror_postorder(sample)
assert list(preorder(sample)) == ["A", "B", "D", "E", "C", "F"]
```

Ở đây, mỗi nút chờ cho đến khi hai cây con **đã được đảo gương** rồi mới đổi chỗ hai liên kết. Một bản preorder cũng có thể đúng nếu **đổi chỗ trước rồi đệ quy đúng các liên kết sau hoán đổi**. Điều quan trọng không phải là “mirror bắt buộc postorder”, mà là **bảo toàn đầy đủ hai cây con trong quá trình thao tác**.

### 12.2. Cắt bỏ/giải phóng nút

Trong ngôn ngữ có quản lý bộ nhớ thủ công, muốn giải phóng toàn bộ một cây có thể xử lý **các con trước cha**:

```text
destroy(node):
    if node == null: return
    destroy(node.left)
    destroy(node.right)
    free(node)
```

Nếu `free(node)` ở đầu rồi mới cố đọc `node.left` hoặc `node.right`, chương trình có nguy cơ truy cập vùng nhớ đã giải phóng. Postorder phản ánh đúng phụ thuộc này.

Trong Python, **xóa liên kết không đồng nghĩa giải phóng đối tượng ngay lập tức**. Đối tượng còn có thể được tham chiếu từ biến khác; thời điểm thu hồi phụ thuộc cơ chế quản lý bộ nhớ. Ví dụ đơn giản:

```python
def detach_subtree(root):
    if root is None:
        return

    detach_subtree(root.left)
    detach_subtree(root.right)

    root.left = None
    root.right = None
```

Hàm tách các liên kết con theo hướng bottom-up, nhưng không được quảng bá là một hàm `free` bảo đảm giải phóng mọi nút trong Python. Hơn nữa, nếu cây có thể được dùng ở nơi khác, việc sửa các liên kết sẽ có tác dụng phụ quan sát được từ các tham chiếu chung.

### 12.3. Tránh sửa liên kết đang dùng để duyệt

Giả sử thuật toán đang duyệt preorder:

```text
visit(node)          ← tại đây lại thay node.left
walk(node.left)      ← có thể không còn là cây con ban đầu
walk(node.right)
```

Nếu `visit` thay hoặc xóa con trái, nút thuộc cây con cũ có thể bị bỏ qua. Nếu `visit` tạo chu trình, thuật toán còn có thể lặp vô hạn.

Cách xử lý phụ thuộc đặc tả:

- **Duyệt trên snapshot ban đầu:** lưu tham chiếu tới các con trước khi sửa nếu cần xử lý chính chúng; hoặc tạo bản sao cấu trúc khi cần cô lập thay đổi.
- **Duyệt cấu trúc sau biến đổi:** thiết kế tường minh thời điểm hoán đổi và thứ tự truy cập con mới.
- **Tạo cây mới bất biến:** tính và trả về nút kết quả thay vì sửa cây nguồn tại chỗ.
- **Xóa/cắt cây:** xác định rõ các nhánh có còn cần truy cập sau khi cắt không.

Không thể suy rằng thay `preorder` thành `postorder` sẽ tự giải mọi lỗi do mutation. Cần viết invariant của phép biến đổi và xem chính xác liên kết nào còn được đọc sau mỗi thao tác.

## 13. Preorder để tuần tự hóa cấu trúc cây

Nếu chỉ lưu dãy preorder của **giá trị**, ta thường **không thể dựng lại duy nhất** hình dạng cây nhị phân bất kỳ.

Ví dụ hai cây:

```text
Cây 1:           Cây 2:

    A               A
   /                 \
  B                   B

Preorder đều là: A, B
```

Vì vậy, khi muốn serialize một cây tùy ý bằng preorder, ta có thể lưu thêm **dấu vị trí con rỗng**.

### 13.1. Preorder có marker cho con rỗng

```python
def serialize_preorder(node):
    if node is None:
        yield None  # Marker: không có nút ở vị trí này.
        return

    if node.value is None:
        raise ValueError("Ví dụ dành None làm marker con rỗng")

    yield node.value
    yield from serialize_preorder(node.left)
    yield from serialize_preorder(node.right)


encoded = list(serialize_preorder(root))
assert encoded == [
    "A", "B", "D", None, None, "E", None, None,
    "C", None, "F", None, None,
]
```

Mỗi nút có đúng hai vị trí con, kể cả khi một vị trí rỗng. Với cây nhị phân có `n` nút, biểu diễn bằng giá trị + marker null chứa `n` giá trị nút và `n+1` marker con rỗng, tức **`2n+1` token**. Đây là O(n) dữ liệu đầu ra.

Giá trị `None` trong ví dụ được dành riêng làm marker, vì vậy không thể dùng nó như một payload nút hợp lệ nếu không có cơ chế **tag hoặc escape** khác. Trong định dạng thực tế, nên dùng marker có kiểu riêng để không lẫn dữ liệu.

### 13.2. Dựng lại cây theo cùng thứ tự

```python
def deserialize_preorder(tokens):
    iterator = iter(tokens)

    def build():
        try:
            value = next(iterator)
        except StopIteration as exc:
            raise ValueError("Thiếu token cấu trúc cây") from exc

        if value is None:
            return None

        left = build()
        right = build()
        return Node(value, left, right)

    reconstructed = build()

    # Không được có dữ liệu thừa sau khi dựng xong một cây.
    try:
        next(iterator)
    except StopIteration:
        return reconstructed

    raise ValueError("Dư token sau khi dựng xong cây")


clone = deserialize_preorder(encoded)
assert list(preorder(clone)) == list(preorder(root))
assert list(inorder(clone)) == list(inorder(root))
```

Cả serialize và deserialize đều có Θ(n) thời gian theo số nút, bộ nhớ ngăn xếp O(h) khi dùng đệ quy, chưa tính `2n+1` token đầu ra hoặc đầu vào. Khi cây rất sâu, cần xem xét giới hạn đệ quy hoặc định dạng/thuật toán iterative.

Nếu chỉ biết **preorder và inorder** của một cây có **giá trị nút đôi một phân biệt**, có thể dựng lại cấu trúc nhị phân duy nhất. Nhưng nếu có **giá trị trùng** hoặc không có thông tin phân biệt danh tính nút, phát biểu duy nhất cần thêm điều kiện; marker null là cách trực tiếp mô tả cả hình dạng.

## 14. Phân biệt DFS trước/giữa/sau với duyệt theo mức

Một kiểu duyệt cây phổ biến khác là **level-order traversal (duyệt theo mức / BFS)**: thăm các nút theo độ sâu tăng dần, và trong một mức thường từ trái sang phải.

Với cây mẫu:

```text
                    A
                  /   \
                 B     C
                / \     \
               D   E     F

Level-order: A, B, C, D, E, F
Preorder:    A, B, D, E, C, F
```

### 14.1. BFS dùng queue

```python
from collections import deque


def level_order(root):
    if root is None:
        return

    pending = deque([root])

    while pending:
        node = pending.popleft()
        yield node.value

        if node.left is not None:
            pending.append(node.left)
        if node.right is not None:
            pending.append(node.right)


assert list(level_order(root)) == ["A", "B", "C", "D", "E", "F"]
```

- Các bản DFS iterative dùng **stack** để ưu tiên đi sâu.
- BFS dùng **queue FIFO** để xử lý theo lớp.
- Cả hai thường Θ(n) thời gian.
- DFS dùng O(h) bộ nhớ phụ trợ trong các triển khai cây nhị phân đã trình bày.
- BFS dùng O(w) bộ nhớ cho queue ở thời điểm lớn nhất, với `w` là độ rộng lớn nhất của một mức (trong một số cách đánh giá hàng đợi, số nút chờ có thể vượt một mức đơn lẻ bởi các nút thuộc hai mức kề nhau, nhưng vẫn O(w) đối với cây nhị phân khi mức liền kề có kích thước trong hệ số hằng của `w`).

Điều này liên hệ trực tiếp với các chương **stack** và **queue**: cùng một cây, việc dùng LIFO hay FIFO thay đổi thứ tự được ưu tiên xử lý.

### 14.2. Cây nhị phân khác binary heap

**Binary heap** thường lưu dạng **mảng** theo thứ tự mức để tính chỉ số cha và con:

```text
left_child(i)  = 2*i + 1
right_child(i) = 2*i + 2
parent(i)      = (i-1)//2  với i > 0
```

Đây là quy tắc của heap nhị phân **đầy đủ theo mức (complete binary tree)** khi đánh chỉ số từ 0, không phải công thức cho mọi cây liên kết tùy ý.

Heap có bất biến ưu tiên giữa cha và con, **không phải bất biến BST**. Duyệt inorder của heap **không bảo đảm khóa tăng dần**. Nếu mục tiêu là liên tiếp lấy phần tử nhỏ nhất, thao tác heap `extract-min` mới phù hợp; không cần kỳ vọng inorder của heap tạo dãy đã sắp.

### 14.3. Đồ thị và tập visited

Cây là trường hợp đặc biệt của cấu trúc liên kết không có chu trình và không chia sẻ con theo mô hình đang dùng. Khi duyệt **đồ thị**, có thể có:

- Chu trình `A→B→C→A`.
- Nhiều đường tới cùng một đỉnh.
- Đỉnh không thể tới từ điểm bắt đầu.

DFS/BFS trên đồ thị thường phải quản lý một **tập visited**, có thể cài bằng bảng băm hoặc mảng đánh dấu theo ID, để tránh lặp và xử lý đúng các đỉnh reachable. Khi đó độ phức tạp thường được phân tích theo `V+E` chứ không chỉ theo số nút `n` như cây.

## 15. Bảng lựa chọn thứ tự duyệt theo mục tiêu

| Bài toán | Thứ tự hay chọn | Lý do cốt lõi |
|---|---|---|
| In phân cấp cha trước con | **Preorder** | Hiển thị/khởi tạo cha trước khi đi xuống. |
| Truyền depth, prefix path, trạng thái kế thừa | **Preorder** | Thông tin từ cha sẵn sàng trước khi xử lý con. |
| Duyệt khóa BST theo thứ tự tăng | **Inorder** | Bất biến BST: trái nhỏ hơn nút, phải lớn hơn nút. |
| Xuất biểu thức trung tố có ngoặc | **Inorder**, cộng logic ngoặc | Toán tử đứng giữa cây con trái và phải. |
| Tính kích thước, tổng, chiều cao cây con | **Postorder** | Cần kết quả từ cả hai con trước khi tính cha. |
| Đánh giá cây biểu thức | **Postorder** | Toán hạng trước, toán tử sau. |
| Giải phóng cấu trúc cây trong ngôn ngữ quản lý thủ công | **Postorder** | Dùng/xử lý liên kết con trước khi giải phóng cha. |
| Serialize cây với marker null | **Preorder** | Ghi nút rồi hình dạng hai cây con theo quy tắc thống nhất. |
| Duyệt theo mức, tìm độ sâu nhỏ nhất trong cây không trọng số | **Level-order/BFS** | Queue xử lý các nút ở mức nhỏ trước. |
| Cập nhật cần thông tin từ cả tổ tiên và cây con | **Có thể nhiều lượt** | Postorder tính từ dưới lên, preorder truyền từ trên xuống. |

Không nên chọn thứ tự chỉ vì tên gọi nghe phù hợp. Hãy **viết rõ phụ thuộc dữ liệu**: kết quả của nút cha cần những gì, tại thời điểm nào, và liệu hành động của nút có làm thay đổi các liên kết mà phần còn lại phải duyệt hay không.

## 16. Sai lầm thường gặp

1. **Nhầm NLR, LNR, LRN.** Preorder: Nút–Trái–Phải; inorder: Trái–Nút–Phải; postorder: Trái–Phải–Nút.
2. **Cho rằng ba thứ tự sinh cùng một dãy.** Chúng thường chỉ có cùng *tập các nút* được xử lý, không cùng thứ tự.
3. **Cho rằng inorder luôn tăng dần.** Chỉ có tính chất sorted khi cây thỏa invariant BST phù hợp.
4. **Dùng inorder như một quy tắc chung cho cây nhiều con.** Cần định nghĩa thêm nơi xử lý nút cha giữa các con.
5. **Chọn preorder để tính chiều cao cây con mà không lưu kết quả con.** Giá trị tổng hợp từ hai con chỉ có đầy đủ sau khi xử lý chúng.
6. **Dùng postorder để xử lý tác vụ cần truyền trạng thái cha xuống con nhưng không truyền tham số.** Phải mô hình đúng luồng phụ thuộc top-down.
7. **Đẩy con trái lên stack trước con phải rồi mong nhận preorder NLR.** Do LIFO, sẽ đi phải trước; phải đẩy phải trước rồi trái.
8. **Bỏ xử lý trường hợp `node is None`.** Với cây rỗng hoặc thiếu một con, truy cập `node.left` không kiểm tra có thể gây lỗi.
9. **Bỏ qua độ sâu ngăn xếp đệ quy.** Thời gian vẫn Θ(n), nhưng cây lệch có thể cần O(n) stack và vượt giới hạn đệ quy của Python.
10. **Tạo danh sách giá trị mà quên tính bộ nhớ đầu ra.** Generator có thể dùng O(h) bộ nhớ điều phối, còn list kết quả chứa `n` giá trị cần O(n) ô tham chiếu.
11. **Làm thay đổi cây con trong lúc duyệt mà không xác định ngữ nghĩa.** Có thể bỏ sót, lặp lại hoặc mất liên kết tới nút.
12. **Dùng chỉ giá trị nút làm khóa visited rồi loại các giá trị trùng.** Hai nút khác nhau được phép có cùng dữ liệu.
13. **Áp dụng thuật toán cây cho đồ thị có chu trình.** Có thể lặp vô hạn; cần định nghĩa visited và đường đi.
14. **Sinh biểu thức trung tố không có ngoặc mà nghĩ vẫn biểu diễn đúng cây.** Độ ưu tiên và kết hợp toán tử có thể làm thay đổi ý nghĩa.
15. **Giải phóng nút cha trước rồi truy cập các con.** Trong ngôn ngữ quản lý bộ nhớ thủ công, điều này có thể là truy cập bộ nhớ đã giải phóng.
16. **Nhầm BST và heap.** Duyệt inorder của binary heap không tự tạo thứ tự tăng dần.
17. **Nối các chuỗi kết quả từ cây con lặp lại mà bỏ qua chi phí.** Nếu tạo chuỗi phẳng mới cho mỗi nút, tổng công sao chép trên cây lệch có thể lên tới Θ(n²); cân nhắc builder hoặc generator + join.
18. **Đánh đồng O(n) thời gian với O(1) bộ nhớ.** Thời gian đếm số nút được xử lý; bộ nhớ phụ thuộc chiều cao và cách xuất kết quả.

## 17. Tự kiểm tra

**Câu 1.** Với cây `A` có con trái `B`, con phải `C`; `B` có con trái `D` và phải `E`; `C` có con phải `F`, kết quả preorder là gì?

**Đáp án:** `A,B,D,E,C,F`. Xử lý gốc trước, sau đó đi hết cây trái rồi cây phải.

**Câu 2.** Trên cùng cây, inorder và postorder lần lượt là gì?

**Đáp án:** Inorder: `D,B,E,A,C,F`. Postorder: `D,E,B,F,C,A`.

**Câu 3.** Vì sao inorder của BST cho dữ liệu tăng dần nhưng inorder của cây nhị phân bất kỳ có thể không?

**Đáp án:** BST duy trì khóa trái nhỏ hơn nút và khóa phải lớn hơn nút ở mọi cây con. Inorder đi trái–nút–phải tận dụng invariant đó; cây bất kỳ không có quan hệ sắp xếp giữa các vị trí.

**Câu 4.** Muốn tính chiều cao tại mỗi nút theo kết quả hai cây con, nên dùng thứ tự nào?

**Đáp án:** Postorder. Chiều cao của hai con phải được biết trước khi tính `1+max(left_height,right_height)` tại cha.

**Câu 5.** Muốn tính độ sâu của từng nút khi đi từ gốc, kiểu duyệt nào dễ diễn đạt nhất?

**Đáp án:** Preorder với tham số `depth` truyền từ cha xuống con. Khi vào nút, ghi depth hiện tại, rồi truyền `depth+1` cho hai con.

**Câu 6.** Tại sao bản preorder iterative phải đẩy nút phải trước nút trái?

**Đáp án:** Stack lấy phần tử cuối được đẩy ra trước. Đẩy phải trước rồi trái giúp nút trái đứng trên cùng và được xử lý trước.

**Câu 7.** Một cây nhị phân có `n` nút và chiều cao `h`. Ba kiểu duyệt cơ bản tốn bao nhiêu thời gian và bộ nhớ phụ trợ?

**Đáp án:** Θ(n) thời gian khi xử lý mỗi nút O(1); O(h) bộ nhớ stack/đệ quy, chưa tính bộ nhớ kết quả. Với cây cân bằng, `h=Θ(log n)`; với cây lệch, `h=Θ(n)`.

**Câu 8.** Vì sao hậu tố `3 4 + 5 2 - *` tính được giá trị 21?

**Đáp án:** Tính `3+4=7`, `5-2=3`, rồi `7*3=21`. Toán tử của cây biểu thức được xử lý sau khi có hai toán hạng.

**Câu 9.** Nếu chỉ lưu preorder `A,B`, có dựng được duy nhất cây nhị phân bất kỳ không?

**Đáp án:** Không. `A` có thể có con trái `B` hoặc con phải `B`; cả hai đều có preorder `A,B`. Cần thêm thông tin cấu trúc, chẳng hạn marker cho các con rỗng, để dựng lại duy nhất theo định dạng quy định.

**Câu 10.** Với `n` nút, serialize preorder có marker ở mọi vị trí con rỗng chứa bao nhiêu token?

**Đáp án:** `2n+1` token: `n` giá trị nút và `n+1` marker null trong cây nhị phân hợp lệ.

**Câu 11.** Khi xóa một cây trong ngôn ngữ phải gọi `free` cho từng nút, tại sao xử lý sau thường phù hợp?

**Đáp án:** Cần dùng liên kết của cha để đi tới và xử lý hai cây con trước khi giải phóng cha. Giải phóng cha trước rồi đọc `left/right` có nguy cơ dùng vùng nhớ không hợp lệ.

**Câu 12.** Khi đổi hai con ở mọi nút để tạo ảnh gương, có bắt buộc dùng postorder không?

**Đáp án:** Không. Postorder là một phương án tự nhiên, nhưng preorder cũng có thể đúng nếu hoán đổi rồi tiếp tục theo đúng các liên kết mới. Cần chứng minh không bỏ sót hoặc xử lý trùng cây con.

**Câu 13.** BFS trên cây và ba kiểu duyệt DFS khác nhau ở cấu trúc phụ nào?

**Đáp án:** BFS dùng **queue FIFO** để ưu tiên các nút theo mức. DFS recursive hoặc iterative dùng **stack/LIFO** để đi sâu theo nhánh. Bộ nhớ phụ trợ BFS gắn với độ rộng, DFS gắn với chiều cao trong mô hình cây này.

**Câu 14.** Với cây có hai nút mang cùng giá trị `7`, có nên bỏ qua nút thứ hai chỉ vì đã thấy giá trị 7?

**Đáp án:** Không. Hai nút riêng biệt có thể cùng dữ liệu; phép duyệt phải thăm cả hai. Nếu xử lý đồ thị có chia sẻ nút, tập visited phải theo **danh tính nút** hoặc ID được định nghĩa rõ, không theo payload tình cờ trùng.

## Ghi nhớ

- **Preorder (NLR): Nút → Trái → Phải.** Phù hợp xử lý cha trước con, truyền ngữ cảnh từ gốc xuống, hiển thị phân cấp và biểu thức tiền tố.
- **Inorder (LNR): Trái → Nút → Phải.** Đặc biệt hữu ích với **BST**, nơi nó xuất khóa theo thứ tự; không tự sắp dữ liệu của cây bất kỳ.
- **Postorder (LRN): Trái → Phải → Nút.** Phù hợp khi cần kết quả hai cây con trước, như tính chiều cao/tổng, đánh giá biểu thức, rút gọn hoặc giải phóng cây.
- Cả ba duyệt mỗi nút một lần: **Θ(n) thời gian** khi xử lý mỗi nút O(1); dùng **O(h) bộ nhớ phụ trợ** cho đệ quy hoặc stack tường minh, với `h` là chiều cao cây.
- Với phép biến đổi cây, thứ tự duyệt phải đi cùng **bất biến liên kết, quy tắc xử lý mutation và quyền sở hữu nút**. Cấu trúc dữ liệu phù hợp được chọn dựa trên phụ thuộc cha–con, thời gian và bộ nhớ, không chỉ tên thuật toán.
