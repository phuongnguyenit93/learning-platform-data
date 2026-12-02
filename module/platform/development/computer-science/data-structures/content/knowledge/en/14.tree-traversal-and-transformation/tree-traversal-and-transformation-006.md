# Tính kích thước, chiều cao và tổng hợp thông tin từ cây con

Khi nhìn một cây thư mục, ta thường muốn biết một thư mục chứa bao nhiêu mục con, có bao nhiêu tệp ở toàn bộ nhánh, nhánh sâu nhất dài bao nhiêu hoặc tổng dung lượng của tất cả tệp bên dưới. Những câu hỏi này không chỉ cần duyệt cây; chúng cần **tổng hợp thông tin từ các cây con** để tính kết quả của nút cha.

Cách tiếp cận tự nhiên là **duyệt hậu tự (*postorder traversal*)**: xử lý các con trước, sau đó dùng kết quả của từng cây con để tính kết quả cho nút hiện tại. Đây là dạng **quy hoạch động trên cây (*tree DP*)**: mỗi nút nhận các kết quả đã tính ở dưới và kết hợp chúng thành một bản tóm tắt của chính cây con tại nút đó.

Trong học phần **Cấu trúc dữ liệu**, chương **Duyệt và biến đổi cây** kết nối bất biến của cây với thao tác duyệt, độ phức tạp thời gian và bộ nhớ. Bài này dùng cây tổng quát có gốc, nhưng các công thức cũng áp dụng cho cây nhị phân nếu mỗi nút chỉ có tối đa hai con.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa chính xác **kích thước cây con**, **chiều cao**, **tổng giá trị**, **số lá**, **giá trị nhỏ nhất/lớn nhất**.
- Chọn đúng **postorder** khi kết quả của nút cha phụ thuộc vào các cây con.
- Viết công thức đệ quy và cài đặt tính tổng hợp bằng Python.
- Tính kết quả cho **mọi cây con** trong một lượt duyệt, thay vì lặp lại việc duyệt từ mỗi nút.
- Cài đặt phiên bản lặp dùng stack để tránh giới hạn đệ quy trên cây sâu.
- Phân biệt thông tin **bottom-up** như chiều cao với thông tin **top-down** như độ sâu.
- Phân tích thời gian Θ(n), bộ nhớ phụ trợ O(h) hoặc O(n), và các lỗi do cây không hợp lệ, chia sẻ nút hoặc chu trình.

## 1. Cây con và những câu hỏi cần tổng hợp

Một **cây có gốc** gồm một nút gốc và các cây con gắn với nút đó theo thứ tự. Với nút `u`, **cây con tại `u`** bao gồm chính `u` và tất cả hậu duệ của `u`.

Xét cây có giá trị số ở mỗi nút:

```text
                 5
              /  |  \
             3   8   2
            / \   \
           1   4   7
```

Ta quy ước các con được liệt kê từ trái sang phải. Cây có 7 nút, 6 cạnh. Một số câu hỏi:

- Cây con tại nút 3 có bao nhiêu nút? Đáp án là 3: gồm 3, 1 và 4.
- Chiều cao cây con tại nút 8 là bao nhiêu cạnh? Đáp án là 1: đường dài nhất 8 → 7.
- Tổng giá trị trong cây con tại nút 3 là bao nhiêu? \(3+1+4=8\).
- Toàn cây có bao nhiêu lá? Các lá là 1, 4, 7 và 2, tổng cộng 4.
- Giá trị lớn nhất trong cây con gốc 5 là bao nhiêu? Đáp án 8.

Các kết quả này có thể tính riêng bằng nhiều lượt duyệt, nhưng ta có thể **tính một lần từ dưới lên** và tái sử dụng kết quả của các cây con.

### Thuật ngữ cần phân biệt

| Thuật ngữ | Định nghĩa |
|---|---|
| **Cây con tại u** | Nút u và toàn bộ hậu duệ của u. |
| **Kích thước cây con** | Số nút trong cây con, tính cả u. |
| **Độ sâu của u** | Số cạnh từ gốc tới u; gốc có độ sâu 0. |
| **Chiều cao của u** | Số cạnh trên đường dài nhất từ u xuống một lá. |
| **Chiều cao cây** | Chiều cao của nút gốc. |
| **Lá** | Nút không có con. |
| **Tổng cây con** | Tổng các giá trị nút trong cây con, theo phép cộng đã chọn. |

**Kích thước không phải số con trực tiếp.** Nút 5 có 3 con trực tiếp nhưng cây con tại 5 có 7 nút. Nút 3 có 2 con trực tiếp nhưng kích thước cây con của nó là 3.

## 2. Quy ước chiều cao và cây rỗng

Có hai quy ước thường gặp cho chiều cao:

- **Đếm cạnh:** chiều cao của lá là 0; chiều cao của cây một nút là 0.
- **Đếm nút:** chiều cao của lá là 1; chiều cao của cây một nút là 1.

Cả hai đều dùng được, nhưng phải nhất quán khi viết công thức và xử lý cây rỗng. Bài này dùng **quy ước đếm cạnh**:

\[
height(u)=
\begin{cases}
0,&u\text{ là lá},\\
1+\max\limits_{c\in children(u)}height(c),&\text{ngược lại}.
\end{cases}
\]

Với cây rỗng, ta định nghĩa chiều cao là **-1**. Nhờ đó có thể dùng chung công thức:

\[
height(u)=1+\max_{c\in children(u)}height(c),
\]

trong đó phép lấy max trên tập rỗng được quy ước là -1. Nếu u không có con, kết quả là \(1+(-1)=0\).

| Cấu trúc | Chiều cao theo cạnh | Chiều cao theo nút |
|---|---:|---:|
| Cây rỗng | -1 (quy ước bài này) | 0 |
| Một nút gốc | 0 | 1 |
| Gốc → con | 1 | 2 |
| Gốc → con → cháu | 2 | 3 |

Một số thư viện hoặc sách định nghĩa chiều cao cây rỗng là 0 và lá là 1. Điều đó không sai nếu dùng nhất quán. Khi so sánh kết quả giữa các API, hãy kiểm tra **quy ước gốc và lá** trước.

## 3. Công thức tổng hợp từ các cây con

Với nút u có các con theo thứ tự \(c_1,c_2,\ldots,c_d\), ta có thể tính nhiều đại lượng:

### Kích thước

\[
size(u)=1+\sum_{i=1}^{d}size(c_i).
\]

Số 1 là chính nút u. Nếu u là lá, tổng rỗng bằng 0 nên size(u)=1.

### Chiều cao

\[
height(u)=
\begin{cases}
0,&d=0,\\
1+\max_i height(c_i),&d>0.
\end{cases}
\]

Chỉ cây con sâu nhất quyết định chiều cao; không cộng chiều cao của tất cả con.

### Tổng giá trị

Nếu mỗi nút có giá trị số \(value(u)\):

\[
sum(u)=value(u)+\sum_{i=1}^{d}sum(c_i).
\]

### Số lá

\[
leaves(u)=
\begin{cases}
1,&d=0,\\
\sum_{i=1}^{d}leaves(c_i),&d>0.
\end{cases}
\]

Nút u chỉ được tính là lá khi không có con; nếu có con, số lá của cây con bằng tổng số lá từ các cây con.

### Nhỏ nhất và lớn nhất

Với giá trị có thứ tự:

\[
min(u)=\min\left(value(u),min(c_1),\ldots,min(c_d)\right),
\]

\[
max(u)=\max\left(value(u),max(c_1),\ldots,max(c_d)\right).
\]

Nếu u là lá, cả min và max đều bằng giá trị của u.

### Kết quả của ví dụ

| Nút | size | height (cạnh) | sum | leaves | min | max |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 1 | 1 | 1 | 1 |
| 4 | 1 | 0 | 4 | 1 | 4 | 4 |
| 3 | 3 | 1 | 8 | 2 | 1 | 4 |
| 7 | 1 | 0 | 7 | 1 | 7 | 7 |
| 8 | 2 | 1 | 15 | 1 | 7 | 8 |
| 2 | 1 | 0 | 2 | 1 | 2 | 2 |
| 5 | 7 | 2 | 30 | 4 | 1 | 8 |

Các hàng được tính từ lá lên gốc. Khi đến nút 5, ta đã có toàn bộ kết quả của các cây con tại 3, 8 và 2.

## 4. Vì sao phải duyệt hậu tự?

**Postorder** xử lý các cây con trước nút cha:

1. Duyệt cây con thứ nhất.
2. Duyệt cây con thứ hai, tiếp tục cho tới hết các con.
3. Sau khi mọi cây con hoàn tất, xử lý nút hiện tại.

Với cây ví dụ:

```text
             5
          /  |  \
         3   8   2
        / \   \
       1   4   7

Postorder: 1, 4, 3, 7, 8, 2, 5
```

Khi xử lý nút 3, kết quả tại 1 và 4 đã sẵn sàng. Khi xử lý 5, kết quả tại 3, 8 và 2 đều đã sẵn sàng. Đó chính là thứ tự cần thiết cho công thức tổng hợp.

### So với preorder và level-order

- **Preorder:** xử lý cha trước con. Phù hợp khi cần truyền thông tin từ cha xuống con, ví dụ tính độ sâu hoặc đường dẫn từ gốc.
- **Postorder:** xử lý con trước cha. Phù hợp khi kết quả cha phụ thuộc kết quả con, ví dụ kích thước, chiều cao, tổng hoặc giá trị lớn nhất của cây con.
- **Level-order/BFS:** xử lý theo từng mức. Hữu ích khi cần khoảng cách theo số cạnh từ gốc hoặc thống kê từng tầng.

Không phải cứ tính thông tin cây là luôn dùng postorder. Hãy hỏi **kết quả tại nút phụ thuộc vào dữ liệu của cha hay của con?** Phụ thuộc con thường cần bottom-up; phụ thuộc cha thường cần top-down.

## 5. Cài đặt Python: tính tóm tắt cho cây gốc

Ta dùng cây tổng quát có danh sách con. Mỗi nút có một giá trị số nguyên và danh sách các nút con theo thứ tự.

```python
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=False)
class TreeNode:
    value: int
    children: list[TreeNode] = field(default_factory=list)


@dataclass(frozen=True)
class TreeSummary:
    size: int
    height: int       # Đếm cạnh; cây rỗng có height = -1.
    total: int
    leaves: int
    minimum: int | None
    maximum: int | None


def summarize(root: TreeNode | None) -> TreeSummary:
    if root is None:
        return TreeSummary(
            size=0,
            height=-1,
            total=0,
            leaves=0,
            minimum=None,
            maximum=None,
        )

    size = 1
    height = 0
    total = root.value
    leaves = 1 if not root.children else 0
    minimum = root.value
    maximum = root.value

    for child in root.children:
        child_result = summarize(child)

        size += child_result.size
        height = max(height, child_result.height + 1)
        total += child_result.total
        leaves += child_result.leaves

        # child_result không rỗng vì child là một nút thật.
        assert child_result.minimum is not None
        assert child_result.maximum is not None
        minimum = min(minimum, child_result.minimum)
        maximum = max(maximum, child_result.maximum)

    return TreeSummary(
        size=size,
        height=height,
        total=total,
        leaves=leaves,
        minimum=minimum,
        maximum=maximum,
    )


root = TreeNode(5, [
    TreeNode(3, [TreeNode(1), TreeNode(4)]),
    TreeNode(8, [TreeNode(7)]),
    TreeNode(2),
])

result = summarize(root)

assert result == TreeSummary(
    size=7,
    height=2,
    total=30,
    leaves=4,
    minimum=1,
    maximum=8,
)
```

### Vì sao phép tính chỉ cần một lượt?

Mỗi lời gọi `summarize(child)` trả về một bản tóm tắt của toàn bộ cây con. Nút cha chỉ kết hợp các bản tóm tắt đó; nó **không duyệt lại toàn bộ hậu duệ** của từng con.

Mỗi nút được xử lý một lần, mỗi liên kết cha–con được đi qua một lần. Với `n` nút, thời gian là **Θ(n)**.

Hàm chỉ giữ kết quả của một con tại mỗi bước, nên bộ nhớ phụ trợ cho ngăn xếp đệ quy là **O(h+1)**, với `h` là chiều cao cây theo cạnh. Nếu cây rất sâu, giới hạn đệ quy của Python có thể bị vượt; khi đó dùng cách lặp ở mục 7.

### Cây rỗng và các giá trị trung hòa

Khi `root is None`, ví dụ trả:

- size = 0
- height = -1 theo quy ước đếm cạnh
- total = 0
- leaves = 0
- minimum = None
- maximum = None

Không nên gán min/max của cây rỗng bằng 0 nếu 0 có thể là một giá trị dữ liệu hợp lệ. Dùng `None` biểu thị “không có giá trị để so sánh” rõ ràng hơn.

## 6. Tính tóm tắt cho mọi cây con trong một lượt postorder

Đôi khi ta không chỉ cần kết quả của gốc. Ví dụ giao diện thư mục cần hiển thị **số mục và dung lượng của từng thư mục**; trình phân tích cú pháp cần biết **chiều cao của từng nút cú pháp**; một công cụ tối ưu cần đánh giá kích thước từng nhánh.

Ta có thể lưu một `TreeSummary` cho **mỗi nút** trong một bảng ánh xạ:

\[
summary[u]=\text{thông tin tổng hợp của cây con tại }u.
\]

Vì `TreeNode` dùng `eq=False`, các đối tượng có thể làm khóa theo identity trong dictionary. Điều này quan trọng khi hai nút có cùng `value` nhưng vẫn là hai nút khác nhau.

```python
def summarize_all(root: TreeNode | None) -> dict[TreeNode, TreeSummary]:
    """Tính summary cho mọi nút bằng postorder lặp.

    Tiền điều kiện: đầu vào là cây hợp lệ, mỗi nút chỉ có một cha.
    """
    if root is None:
        return {}

    summaries: dict[TreeNode, TreeSummary] = {}
    color: dict[TreeNode, int] = {}
    stack: list[tuple[TreeNode, bool]] = [(root, False)]

    while stack:
        node, expanded = stack.pop()

        if not expanded:
            if node in color:
                raise ValueError("Cấu trúc có chu trình hoặc nút dùng chung")

            color[node] = 1  # Đang đi xuống, chưa tổng hợp xong.
            stack.append((node, True))

            # Đẩy ngược để xử lý con trái trước con phải.
            for child in reversed(node.children):
                stack.append((child, False))

        else:
            size = 1
            height = 0
            total = node.value
            leaves = 1 if not node.children else 0
            minimum = node.value
            maximum = node.value

            for child in node.children:
                child_result = summaries[child]

                size += child_result.size
                height = max(height, child_result.height + 1)
                total += child_result.total
                leaves += child_result.leaves

                assert child_result.minimum is not None
                assert child_result.maximum is not None
                minimum = min(minimum, child_result.minimum)
                maximum = max(maximum, child_result.maximum)

            summaries[node] = TreeSummary(
                size=size,
                height=height,
                total=total,
                leaves=leaves,
                minimum=minimum,
                maximum=maximum,
            )
            color[node] = 2  # Đã tổng hợp xong.

    return summaries


all_summaries = summarize_all(root)

assert all_summaries[root].size == 7
assert all_summaries[root.children[0]].size == 3
assert all_summaries[root.children[1]].height == 1
assert all_summaries[root.children[2]].leaves == 1
```

Ở đây stack lưu cặp `(node, expanded)`:

- Khi `expanded=False`, ta đánh dấu nút đang được xử lý, đưa một sự kiện hoàn tất vào stack rồi đưa các con vào.
- Khi `expanded=True`, mọi con đã có kết quả; ta kết hợp chúng và lưu summary cho nút hiện tại.

Bảng `color` phát hiện một nút đã được gặp lần nữa. Trong cây hợp lệ, không có chu trình và không có nút con được chia sẻ bởi hai cha. Nếu phát hiện lại, hàm báo lỗi thay vì âm thầm tính một cấu trúc không còn là cây chuẩn.

**Chi phí:** Θ(n) thời gian và O(n) bộ nhớ cho bảng kết quả, màu và stack tường minh trong trường hợp xấu nhất. Đổi lại, không phụ thuộc giới hạn đệ quy của Python và có kết quả cho mọi cây con.

## 7. Dùng stack tường minh khi cây sâu

Phiên bản đệ quy ngắn và dễ đọc, nhưng chiều sâu lời gọi phụ thuộc chiều cao cây. Nếu cây suy biến:

```text
A
|
B
|
C
|
D
|
...
```

thì `h=Θ(n)`. Trong Python, một cây rất sâu có thể gây `RecursionError` trước khi thuật toán hoàn tất, dù độ phức tạp lý thuyết vẫn là O(n).

Phiên bản `summarize_all` ở mục trước dùng **postorder lặp**, nên không phụ thuộc call stack của ngôn ngữ. Nó lưu stack tường minh; trong trường hợp xấu nhất có thể O(n) mục.

Một cách khác là duyệt hai lượt:

1. Lấy thứ tự preorder hoặc DFS bằng stack.
2. Đảo thứ tự đó để có thứ tự con trước cha.
3. Duyệt danh sách đảo và tính summary từ các kết quả con đã có.

```python
def summarize_all_two_pass(
    root: TreeNode | None,
) -> dict[TreeNode, TreeSummary]:
    if root is None:
        return {}

    order: list[TreeNode] = []
    stack = [root]

    while stack:
        node = stack.pop()
        order.append(node)
        stack.extend(node.children)

    summaries: dict[TreeNode, TreeSummary] = {}

    for node in reversed(order):
        size = 1
        height = 0
        total = node.value
        leaves = 1 if not node.children else 0
        minimum = node.value
        maximum = node.value

        for child in node.children:
            sub = summaries[child]
            size += sub.size
            height = max(height, sub.height + 1)
            total += sub.total
            leaves += sub.leaves
            assert sub.minimum is not None and sub.maximum is not None
            minimum = min(minimum, sub.minimum)
            maximum = max(maximum, sub.maximum)

        summaries[node] = TreeSummary(
            size, height, total, leaves, minimum, maximum
        )

    return summaries


two_pass = summarize_all_two_pass(root)
assert two_pass[root] == result
```

Thứ tự DFS ban đầu không nhất thiết là postorder. Nhưng **đảo một thứ tự preorder** sẽ đặt mọi hậu duệ trước tổ tiên, đủ để tổng hợp bottom-up trên cây. Với cây có thứ tự, thứ tự các anh em trong danh sách đảo bị đảo lại, nhưng các phép tổng hợp trong ví dụ là phép cộng, min, max nên không phụ thuộc thứ tự. Nếu phép kết hợp có ý nghĩa thứ tự, cần giữ hoặc khôi phục đúng thứ tự con khi tổng hợp.

Cả hai phiên bản lặp đều Θ(n) thời gian và O(n) bộ nhớ cho danh sách thứ tự/kết quả. Phiên bản sự kiện postorder trực tiếp mô tả rõ thời điểm hoàn tất; phiên bản hai lượt có thể đơn giản hơn nếu đã có một thứ tự duyệt phù hợp.

## 8. Tổng hợp trên cây biểu diễn bằng con đầu–anh em kế

Trong biểu diễn **first-child/next-sibling (FCNS)**, mỗi nút có:

- `first_child`: con đầu tiên.
- `next_sibling`: anh em kế tiếp có cùng cha.

Khi tính thống kê cây tổng quát tại nút `u`, ta phải tổng hợp **từng cây con của u** bằng cách đi từ `u.first_child` rồi theo chuỗi anh em. Không được xem `u.next_sibling` là một cây con của u.

```text
u.first_child -> c1 -> c2 -> c3 -> None
                  |     |     |
               cây con cây con cây con
```

Một hàm đệ quy có thể:

```python
@dataclass(eq=False)
class FCNode:
    value: int
    first_child: FCNode | None = None
    next_sibling: FCNode | None = None


def summarize_fc(root: FCNode | None) -> TreeSummary:
    """Tóm tắt một cây có gốc root; không xử lý root.next_sibling."""
    if root is None:
        return TreeSummary(0, -1, 0, 0, None, None)

    size = 1
    height = 0
    total = root.value
    leaves = 0
    minimum = root.value
    maximum = root.value

    child = root.first_child
    if child is None:
        leaves = 1

    while child is not None:
        sub = summarize_fc(child)
        size += sub.size
        height = max(height, sub.height + 1)
        total += sub.total
        leaves += sub.leaves
        assert sub.minimum is not None and sub.maximum is not None
        minimum = min(minimum, sub.minimum)
        maximum = max(maximum, sub.maximum)

        child = child.next_sibling

    return TreeSummary(size, height, total, leaves, minimum, maximum)
```

Trong hàm này, `summarize_fc(child)` chỉ xử lý **cây con gốc tại child**, không xử lý các anh em của child. Vòng `while` bên ngoài chịu trách nhiệm đi qua chuỗi anh em của nút hiện tại.

**Bất biến chiều cao:** khi đi từ cha xuống một child, chiều cao của cây con được cộng thêm đúng 1 cạnh; đi từ một child sang `next_sibling` **không tăng chiều cao** vì đó không phải cạnh cha–con.

Độ phức tạp vẫn Θ(n) thời gian và O(h+1) ngăn xếp đệ quy trên cây hợp lệ. Nếu gọi hàm trên một nút giữa chuỗi anh em thay vì gốc cây con, kết quả vẫn chỉ mô tả cây con tại nút đó; anh em của nó không được tính.

## 9. Tổng hợp tổng quát: một nút kết hợp các summary con

Các đại lượng ở trên là những trường hợp cụ thể của một mẫu thiết kế:

\[
S(u)=combine(value(u),S(c_1),S(c_2),\ldots,S(c_d)).
\]

`S(u)` là **summary** của cây con tại u. Hàm `combine` quyết định cách ghép dữ liệu của nút hiện tại với kết quả từ các con.

Ví dụ:

| Summary | Dữ liệu tại nút | Cách kết hợp kết quả con |
|---|---|---|
| Số nút | 1 | Cộng size của các con. |
| Tổng giá trị | `value(u)` | Cộng total của các con. |
| Chiều cao | 0 | Lấy max của `height(child)+1`. |
| Số lá | 1 nếu u là lá, ngược lại 0 | Nếu u có con, cộng leaf count của các con. |
| Giá trị nhỏ nhất | `value(u)` | Lấy min với minimum của từng con. |
| Giá trị lớn nhất | `value(u)` | Lấy max với maximum của từng con. |
| Số nút thỏa điều kiện P | 1 nếu P(u), ngược lại 0 | Cộng count của các con. |

Có thể thêm nhiều trường vào summary mà vẫn giữ thời gian Θ(n), miễn mỗi lần kết hợp có chi phí tổng cộng O(1) cho mỗi nút/con đã xử lý. Nếu summary chứa một danh sách toàn bộ nhãn hậu duệ rồi nối lại ở mỗi cha, chi phí có thể lớn hơn O(n) do **sao chép dữ liệu lặp lại**.

### Phép kết hợp có thể phụ thuộc thứ tự con

Với tổng, min và max, đổi thứ tự con không đổi kết quả. Nhưng có những phép tổng hợp **nhạy thứ tự**:

- Tạo chuỗi tuần tự hóa cây.
- Ghép các token theo thứ tự trái sang phải.
- Tạo biểu thức hoặc mã nguồn từ cây cú pháp.
- Xây dựng danh sách các đường đi theo thứ tự từ trái qua phải.

Trong những trường hợp đó, phải kết hợp summary theo đúng thứ tự con; không thể tùy tiện đảo danh sách hoặc xử lý song song rồi ghép sai thứ tự.

## 10. Bottom-up khác top-down như thế nào?

Không phải mọi thông tin của nút đều được tổng hợp từ con.

### Bottom-up: dùng kết quả cây con

Các ví dụ:

- Kích thước cây con.
- Chiều cao.
- Tổng, min/max của hậu duệ.
- Số lá.
- Số nút thỏa điều kiện trong cây con.
- Đường đi dài nhất đi xuống từ nút.

Những giá trị này cần biết các kết quả bên dưới trước, nên thường dùng **postorder**.

### Top-down: truyền thông tin từ cha xuống con

Các ví dụ:

- Độ sâu của nút.
- Đường dẫn từ gốc tới nút.
- Tổng các giá trị từ gốc đến nút.
- Quyền thừa kế hoặc cấu hình môi trường từ nút cha.
- Số tổ tiên thỏa điều kiện.

Độ sâu có công thức:

\[
depth(root)=0,\qquad depth(child)=depth(parent)+1.
\]

Một phép duyệt preorder hoặc BFS đều có thể truyền độ sâu từ cha xuống con:

```python
def depths(root: TreeNode | None) -> dict[TreeNode, int]:
    if root is None:
        return {}

    result = {root: 0}
    stack = [root]

    while stack:
        node = stack.pop()
        for child in node.children:
            result[child] = result[node] + 1
            stack.append(child)

    return result


depth_map = depths(root)
assert depth_map[root] == 0
assert depth_map[root.children[0]] == 1
assert depth_map[root.children[0].children[1]] == 2
```

Có thể kết hợp **hai lượt**: lượt top-down tính độ sâu, lượt bottom-up tính kích thước/chiều cao. Nếu mỗi lượt thăm mỗi nút một lần, tổng vẫn Θ(n).

### Khi nào cần hai lượt?

Giả sử muốn tính **tỷ lệ kích thước cây con trên toàn cây** tại mỗi nút. Ta cần:

1. Tính size toàn cây hoặc size gốc.
2. Tính size từng cây con.
3. Dùng size gốc làm mẫu số để tính tỷ lệ.

Nếu thông tin cần dùng cả tổ tiên và hậu duệ, một lượt postorder đơn lẻ có thể chưa đủ; hãy xác định thứ tự phụ thuộc trước khi chọn traversal.

## 11. Tính các đại lượng mở rộng

Sau khi hiểu công thức cơ bản, ta có thể thêm các summary khác.

### Số nút có giá trị thỏa điều kiện

Ví dụ đếm số nút có giá trị chẵn:

\[
even(u)=\mathbf{1}[value(u)\bmod 2=0]+\sum_{c}even(c).
\]

Trong đó \(\mathbf{1}[P]\) bằng 1 nếu P đúng, bằng 0 nếu sai. Mỗi nút kiểm tra điều kiện một lần.

### Đường đi dài nhất từ nút xuống lá

Nếu trọng số mỗi cạnh bằng 1, đây chính là chiều cao theo cạnh:

\[
down(u)=
\begin{cases}
0,&u\text{ là lá},\\
1+\max_c down(c),&\text{ngược lại}.
\end{cases}
\]

Nếu mỗi cạnh có trọng số \(w(u,c)\), thay bằng:

\[
down(u)=\max_c\left(w(u,c)+down(c)\right),
\]

với giá trị cơ sở thích hợp cho lá. Khi có trọng số âm hoặc bài toán cho phép dừng ở nút hiện tại, phải xác định rõ đường đi hợp lệ và giá trị cơ sở.

### Đường kính cây

**Đường kính** là số cạnh trên đường đi dài nhất giữa hai nút bất kỳ. Có thể tính bottom-up bằng cách lấy hai nhánh đi xuống dài nhất từ mỗi nút:

- Gọi `h_1` là nhánh dài nhất từ u xuống một con.
- Gọi `h_2` là nhánh dài thứ hai từ u xuống một con.
- Đường đi đi qua u có độ dài `h_1+h_2`.
- Đường kính cây con tại u là max giữa đường kính của từng cây con và `h_1+h_2`.

Cần cẩn thận với nút lá, chỉ có một hoặc không có nhánh. Đây là ví dụ điển hình cho việc một summary cần **nhiều trường** (chiều cao và đường kính), vì chỉ lưu chiều cao là chưa đủ để tổng hợp đường kính của cha.

## 12. Độ phức tạp thời gian và bộ nhớ

Đặt `n` là số nút, `h` là chiều cao theo cạnh, `d(u)` là số con trực tiếp của nút u. Với cây hợp lệ:

\[
\sum_{u\in V}d(u)=n-1.
\]

Nếu mỗi nút được xử lý một lần và mỗi liên kết con được xét một lần:

\[
T(n)=\Theta(n).
\]

### Bảng chi phí

| Cách làm | Thời gian | Bộ nhớ phụ trợ | Khi phù hợp |
|---|---:|---:|---|
| Đệ quy, chỉ trả summary gốc | Θ(n) | O(h+1) stack lời gọi | Cây không quá sâu, chỉ cần kết quả gốc. |
| Đệ quy, lưu summary mọi nút | Θ(n) | O(n) cho bảng kết quả + O(h+1) stack | Cần hỏi nhiều cây con sau một lượt. |
| Postorder lặp với sự kiện mở/đóng | Θ(n) | O(n) trong trường hợp xấu nhất | Cây sâu, cần summary cho mọi nút. |
| Hai lượt: DFS rồi đảo thứ tự | Θ(n) | O(n) cho thứ tự + bảng summary | Đã có một thứ tự DFS tiện dùng. |
| Tính riêng từng cây con bằng duyệt lại | Có thể O(n²) | Tùy cách cài đặt | Thường tránh nếu nhiều cây con lồng nhau. |

**Vì sao tính riêng từng cây con có thể O(n²)?** Xét cây dạng một đường dài n nút. Nếu với mỗi nút lại duyệt toàn bộ cây con của nó để tính size, số nút được thăm là:

\[
n+(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

Postorder lưu kết quả con và dùng lại chỉ xử lý mỗi nút một lần, giảm về Θ(n).

### Bộ nhớ có phụ thuộc số con không?

Hàm đệ quy trong mục 5 duyệt con bằng vòng lặp và chỉ giữ summary của một con tại một thời điểm, nên bộ nhớ ngăn xếp theo độ sâu **O(h+1)**. Nếu thay bằng cách tạo một danh sách summary của toàn bộ con tại mỗi frame, một nút có hàng triệu con có thể làm tăng bộ nhớ tạm O(d) ở frame đó.

Bảng summary cho tất cả nút là O(n) vì có một mục cho mỗi nút. Đây là **bộ nhớ kết quả được yêu cầu**, không phải chỉ stack phụ trợ.

### Chi phí của phép kết hợp

Kết luận Θ(n) giả định tổng công việc kết hợp trên tất cả con là O(n). Nếu mỗi nút nối một chuỗi chứa toàn bộ hậu duệ, tổng độ dài các chuỗi trung gian có thể là Θ(n²) trên cây lệch. Cần chọn summary **gọn** (số, min/max, số đếm, vài chỉ số) hoặc dùng cấu trúc chia sẻ khi muốn giữ dữ liệu lớn.

## 13. Bất biến cây và dữ liệu không hợp lệ

Các công thức trên giả định đầu vào là **cây thực sự**, không phải đồ thị tùy ý.

Một cây có gốc hợp lệ cần:

1. Một gốc.
2. Mỗi nút khác gốc có đúng một cha.
3. Không có chu trình.
4. Mọi nút thuộc cây đều đến được từ gốc.
5. Không có một đối tượng nút bị gắn vào hai danh sách con của hai cha khác nhau.

Nếu có chu trình, hàm đệ quy có thể gọi lặp vô hạn. Nếu có nút dùng chung bởi hai cha, phép tính size có thể **đếm nút đó hai lần** theo đường đi, trong khi một cấu trúc DAG cần quy ước tổng hợp khác.

### Kiểm tra cấu trúc trong lúc duyệt

Phiên bản `summarize_all` dùng bảng `color`:

- Màu 1: nút đã được mở nhưng chưa hoàn tất; gặp lại thường chỉ ra chu trình.
- Màu 2: nút đã hoàn tất; gặp lại cho thấy nút được tham chiếu từ nhiều nơi hoặc có cạnh lặp.

Với cây chuẩn, mỗi nút chỉ được mở một lần. Kiểm tra này dùng O(n) bộ nhớ; nếu hệ thống đã bảo đảm bất biến ở API attach/detach, có thể không cần lặp lại validation đầy đủ ở mỗi lần tổng hợp.

**Không dùng giá trị nút làm dấu đã thăm.** Hai nút khác nhau có thể có cùng giá trị. Phải theo dõi **identity** của đối tượng hoặc ID duy nhất có bảo đảm.

### Trường hợp FCNS

Với FCNS, cần kiểm tra thêm:

- Chuỗi `next_sibling` không có chu trình.
- Mỗi nút chỉ thuộc một chuỗi con.
- Gốc của một cây đơn lẻ không có `next_sibling`.
- `first_child` và chuỗi anh em không tạo liên kết quay về tổ tiên.
- Không xem liên kết anh em là cạnh cha–con khi tính size/height.

Một chuỗi anh em bị vòng có thể làm vòng `while child is not None` không kết thúc dù cây con theo chiều cha–con có vẻ nhỏ.

## 14. Ví dụ ứng dụng: tổng dung lượng của cây thư mục

Một thư mục chứa tệp và thư mục con. Giả sử:

- Tệp có kích thước byte.
- Thư mục có kích thước bằng tổng kích thước của mọi tệp nằm trong nó, trực tiếp hoặc qua thư mục con.
- Thư mục rỗng có tổng dung lượng 0.

Đây là một phép tổng hợp bottom-up tự nhiên:

\[
bytes(u)=own\_bytes(u)+\sum_{c\in children(u)}bytes(c).
\]

Trong mô hình dữ liệu, một thư mục có thể có giá trị riêng 0; một tệp lá mang kích thước của tệp. Để đơn giản, ta dùng một nút số nguyên lưu dung lượng của chính nó, và mọi nút có thể có con.

```python
@dataclass(eq=False)
class FileNode:
    name: str
    own_bytes: int = 0
    children: list[FileNode] = field(default_factory=list)


def total_bytes(node: FileNode | None) -> int:
    if node is None:
        return 0

    total = node.own_bytes
    for child in node.children:
        total += total_bytes(child)
    return total


documents = FileNode("documents")
reports = FileNode("reports")
images = FileNode("images")

documents.children.extend([reports, images])
reports.children.append(FileNode("q1.pdf", own_bytes=1200))
reports.children.append(FileNode("q2.pdf", own_bytes=1800))
images.children.append(FileNode("logo.png", own_bytes=5000))

assert total_bytes(documents) == 8000
assert total_bytes(reports) == 3000
```

Nếu ứng dụng cần hiển thị tổng dung lượng **của từng thư mục**, dùng biến thể lưu summary theo nút như mục 6. Nếu chỉ cần tổng của thư mục gốc, hàm đệ quy trả một số là đủ.

Trong hệ thống tệp thật, phải quyết định cách xử lý **hard link, symbolic link, mount point và vòng tham chiếu**. Một cây thư mục logic không nhất thiết là cây đối tượng đơn giản nếu cùng một tệp được tham chiếu từ nhiều đường dẫn. Khi đó cần quy tắc định danh và phát hiện lặp phù hợp để tránh đếm đôi hoặc đi vào chu trình.

## 15. Lỗi thường gặp khi tổng hợp cây

1. **Dùng preorder cho công thức phụ thuộc con:** cha được tính trước khi summary của con sẵn sàng.
2. **Nhầm size với số con trực tiếp:** size gồm toàn bộ hậu duệ và chính nút hiện tại.
3. **Cộng chiều cao của mọi con:** chiều cao lấy nhánh dài nhất, không phải tổng.
4. **Quên cộng 1 cho cạnh cha–con:** làm chiều cao thấp hơn một mức.
5. **Trộn quy ước đếm cạnh và đếm nút:** lá có height 0 hoặc 1 tùy quy ước; phải ghi rõ.
6. **Không xác định giá trị của cây rỗng:** size 0, sum 0, leaves 0; min/max nên là None hoặc kiểu biểu diễn vắng mặt.
7. **Duyệt lại cây con cho từng nút:** có thể làm thuật toán từ Θ(n) thành Θ(n²).
8. **Không lưu summary con khi cần tính cho cha:** tính lại khiến mất lợi ích của tree DP.
9. **Giữ danh sách lớn các hậu duệ trong mỗi summary:** có thể sao chép dữ liệu lặp và tăng bộ nhớ/thời gian.
10. **Dùng nhãn làm identity:** hai nút cùng giá trị không phải một nút.
11. **Bỏ qua cây sâu:** đệ quy có thể vượt giới hạn ngôn ngữ; dùng stack tường minh khi cần.
12. **Không kiểm tra chu trình hoặc nút dùng chung:** hàm có thể lặp vô hạn hoặc đếm sai.
13. **Xử lý sai FCNS:** cộng liên kết anh em như một cấp chiều cao mới.
14. **Nhầm depth với height:** depth đo từ gốc xuống; height đo từ nút xuống lá.
15. **Cho rằng mọi phép tổng hợp đều không phụ thuộc thứ tự:** nối chuỗi, tuần tự hóa và biểu thức phải giữ thứ tự con.
16. **Không tính chi phí kết hợp:** một lượt duyệt vẫn có thể vượt O(n) nếu mỗi nút sao chép toàn bộ kết quả hậu duệ.

## 16. Bài tập tự kiểm tra

Dùng cây sau cho các câu 1–5:

```text
             6
          /  |  \
         2   9   4
        / \      |
       1   3     8
```

**Câu 1.** Tính số nút, số cạnh, số lá và chiều cao theo quy ước đếm cạnh của toàn cây.

**Câu 2.** Tính `size`, `height` và `sum` của cây con tại nút 2, nút 9 và nút 4.

**Câu 3.** Viết thứ tự postorder của cây trên. Vì sao nút 6 phải được xử lý sau các nút 2, 9 và 4?

**Câu 4.** Nếu chiều cao được tính theo số nút thay vì số cạnh, chiều cao của cây trên là bao nhiêu? Cây một nút có chiều cao theo quy ước mới là bao nhiêu?

**Câu 5.** Một thuật toán với mỗi nút lại duyệt toàn bộ cây con để tính size. Với cây dạng đường dài n nút, tổng số lượt thăm có bậc bao nhiêu? Postorder lưu kết quả con giảm xuống bậc nào?

**Câu 6.** Viết công thức đệ quy tính số nút có giá trị chẵn trong cây con tại u.

**Câu 7.** Khi nào dùng preorder hoặc BFS để tính thông tin thay vì postorder? Cho một ví dụ top-down.

**Câu 8.** Tại sao hàm tính summary cho mọi nút cần dictionary keyed by node identity thay vì keyed by value nếu hai nút có thể mang cùng giá trị?

**Câu 9.** Với FCNS, một nút u có chuỗi con `A -> B -> C`. Khi tính chiều cao tại u, tại sao chuyển từ A sang B qua `next_sibling` không cộng thêm một cạnh vào chiều cao?

**Câu 10.** Hàm `summarize(root)` dùng đệ quy có thời gian Θ(n), nhưng vẫn có thể lỗi trên cây có n=100.000 nút. Nguyên nhân là gì và cách thay thế?

**Câu 11.** Một DAG có cùng nút X được hai nút cha tham chiếu. Vì sao thuật toán tổng hợp trên cây có thể đếm X hai lần? Nếu muốn xử lý DAG, cần định nghĩa lại điều gì?

**Câu 12.** Muốn tính đường kính cây bottom-up, vì sao chỉ lưu height của mỗi cây con có thể chưa đủ để tổng hợp kết quả đường kính của cha?

**Câu 13.** Khi tính tổng dung lượng thư mục, symbolic link có thể dẫn ngược tới một thư mục tổ tiên. Hệ thống cần bổ sung quy tắc nào để tránh lặp vô hạn?

**Câu 14.** So sánh bộ nhớ phụ trợ của (a) hàm đệ quy chỉ trả summary gốc và (b) hàm lặp lưu summary cho tất cả nút.

### Gợi ý đáp án

1. Có **7 nút**, **6 cạnh**, **4 lá** (1, 3, 9, 8), chiều cao **2 cạnh**.
2. Cây con 2: size 3, height 1, sum 6. Cây con 9: size 1, height 0, sum 9. Cây con 4: size 2, height 1, sum 12.
3. Postorder: **1, 3, 2, 9, 8, 4, 6**. Nút 6 cần summary của ba cây con trước khi tính size/height/sum.
4. Theo số nút, cây có chiều cao **3**; cây một nút có chiều cao **1**.
5. Tổng số lượt thăm là \(n+(n-1)+\cdots+1=\Theta(n^2)\). Postorder lưu kết quả con xử lý mỗi nút/cạnh một lần, **Θ(n)**.
6. \(even(u)=\mathbf{1}[value(u)\bmod 2=0]+\sum_{c\in children(u)}even(c)\).
7. Khi thông tin cha truyền xuống con. Ví dụ depth: gốc có depth 0, mỗi con nhận depth cha + 1; có thể dùng preorder DFS hoặc BFS.
8. Hai nút cùng value vẫn là hai đối tượng khác nhau; dùng value làm khóa sẽ ghi đè summary. Cần identity hoặc ID duy nhất.
9. `next_sibling` nối **hai con cùng cha**, không phải cạnh cha–con. Chỉ khi đi từ u xuống first_child mới cộng 1 vào chiều cao.
10. Chiều sâu lời gọi có thể Θ(n) và vượt giới hạn recursion của Python. Dùng stack tường minh/postorder lặp hoặc thuật toán không đệ quy.
11. Nếu đi theo cả hai cạnh cha, X được cộng vào cả hai nhánh; đó là semantics đếm theo đường đi chứ không phải đếm nút duy nhất. Với DAG cần định nghĩa muốn đếm **đường đi**, **nút phân biệt**, hay giá trị chia sẻ; có thể dùng memoization/visited và quy tắc kết hợp tương ứng.
12. Đường kính có thể nằm hoàn toàn trong một cây con hoặc đi qua cha bằng cách ghép hai nhánh sâu nhất. Cần lưu cả **height** và **diameter** của mỗi cây con.
13. Cần phát hiện vòng/visited identity, định nghĩa có theo symbolic link hay không và quy tắc xử lý liên kết lặp để không duyệt lại tổ tiên.
14. (a) O(h+1) stack lời gọi với bộ kết hợp tăng dần; (b) O(n) cho bảng summary và stack tường minh trong trường hợp xấu nhất, đổi lại có kết quả từng nút và tránh call-stack giới hạn.

## Ghi nhớ

Các thông tin như **kích thước, chiều cao, tổng, min/max và số lá** của một cây con được tính tự nhiên bằng **bottom-up postorder**: xử lý mọi con trước, rồi kết hợp summary của chúng tại nút cha.

Với nút u:

\[
size(u)=1+\sum_c size(c),\qquad
height(u)=
\begin{cases}
0,&u\text{ là lá},\\
1+\max_c height(c),&\text{ngược lại},
\end{cases}
\]

\[
sum(u)=value(u)+\sum_c sum(c).
\]

Nếu mỗi nút và mỗi liên kết được xử lý một lần, thời gian là **Θ(n)**. Chỉ cần kết quả gốc, đệ quy có thể dùng O(h+1) bộ nhớ stack; cần kết quả mọi cây con thì lưu bảng summary O(n), hoặc dùng postorder lặp để tránh giới hạn đệ quy. **Độ sâu** và thông tin kế thừa từ cha thường là bài toán **top-down**, không nên nhầm với chiều cao bottom-up.

Trước khi tổng hợp, hãy xác nhận đầu vào là **cây hợp lệ**: một gốc, mỗi nút khác gốc có một cha, không chu trình và mọi nút đến được từ gốc. Với biểu diễn con đầu–anh em kế, **next_sibling không phải cạnh cha–con**; chỉ first_child làm tăng thêm một mức chiều cao.
