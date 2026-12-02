# Duyệt không đệ quy bằng ngăn xếp tường minh

Khi duyệt cây bằng **đệ quy**, chương trình thường viết rất ngắn: thăm nút hiện tại, gọi hàm trên cây con trái, rồi gọi hàm trên cây con phải. Tuy nhiên, mỗi lần gọi hàm cần một **khung ngăn xếp lời gọi** (*call frame*) để nhớ vị trí quay lại. Với cây rất sâu, ngăn xếp lời gọi có thể vượt giới hạn của runtime. Ta có thể thay việc gọi đệ quy bằng một **ngăn xếp tường minh** (*explicit stack*) chứa các nút hoặc các khung trạng thái cần xử lý.

Bài thuộc chương **Duyệt và biến đổi cây** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Trọng tâm là duyệt cây theo **tiền tự (preorder)**, **trung tự (inorder)**, **hậu tự (postorder)** bằng vòng lặp và stack; mô phỏng trạng thái đệ quy, chứng minh bất biến, phân tích độ phức tạp, và sử dụng kết quả duyệt cho các phép biến đổi cây. Kiến thức này kết nối **cây** với **stack, queue, mảng, danh sách liên kết, bảng băm và đồ thị**, đồng thời chỉ ra khi nào DFS lặp phù hợp hơn DFS đệ quy hoặc BFS.

## 1. Bài toán và ba thứ tự duyệt sâu

Xét một cây nhị phân (*binary tree*) hữu hạn:

~~~text
                  A
                 / \
                B   C
               / \   \
              D   E   F
~~~

Mỗi nút có tối đa hai tham chiếu **left** và **right**. Duyệt cây nghĩa là **đến từng nút theo một quy tắc thứ tự**, có thể thu thập giá trị, tính toán hoặc thay đổi dữ liệu.

Với cây trên:

| Kiểu duyệt | Quy tắc ở mỗi nút | Dãy kết quả |
| --- | --- | --- |
| **Preorder (tiền tự)** | Nút hiện tại → cây con trái → cây con phải | **A, B, D, E, C, F** |
| **Inorder (trung tự)** | Cây con trái → nút hiện tại → cây con phải | **D, B, E, A, C, F** |
| **Postorder (hậu tự)** | Cây con trái → cây con phải → nút hiện tại | **D, E, B, F, C, A** |

Quy tắc này áp dụng với cây nhị phân **bất kỳ**, không yêu cầu các giá trị đã được sắp xếp. Nếu cây là **cây tìm kiếm nhị phân (BST)** thỏa bất biến thứ tự khóa, inorder thường cho các khóa theo thứ tự không giảm; nhưng **inorder không tự sắp xếp dữ liệu của một cây bất kỳ**.

Cả ba kiểu là các hình thức của **duyệt theo chiều sâu (DFS, depth-first search)**. Khi chuyển từ đệ quy sang vòng lặp, điều quan trọng không phải chỉ thay một lệnh gọi hàm bằng một lần push, mà là giữ đúng **thứ tự xử lý và điểm quay lại**.

## 2. Ngăn xếp tường minh thay thế điều gì trong đệ quy?

Hãy nhìn phiên bản đệ quy của preorder:

~~~python
def preorder_recursive(node):
    if node is None:
        return
    print(node.value)
    preorder_recursive(node.left)
    preorder_recursive(node.right)
~~~

Khi thực hiện lời gọi **preorder_recursive(B)**, chương trình cần nhớ rằng **sau khi duyệt xong B** phải quay về A để xử lý C. Trạng thái ấy được lưu trong **call stack** của runtime.

Ở phiên bản lặp, ta chủ động lưu những công việc còn chờ:

~~~text
Khởi đầu:
    stack = [A]                  (đỉnh ở bên phải)

Lấy A ra, ghi A, đưa C rồi B:
    stack = [C, B]
                  ▲ sẽ xử lý B trước

Lấy B ra, ghi B, đưa E rồi D:
    stack = [C, E, D]
                     ▲ sẽ xử lý D trước

Lấy D ra, ghi D:
    stack = [C, E]
...
~~~

**Stack là LIFO:** phần tử push cuối được pop trước. Vì muốn duyệt **trái trước phải**, ở preorder ta phải **push nút phải trước, push nút trái sau**.

### Nút chờ và khung trạng thái khác nhau

Có hai cách lưu thông tin trong stack tường minh:

1. **Chỉ lưu tham chiếu nút:** phù hợp khi đến nút là có thể xử lý ngay, ví dụ preorder.
2. **Lưu khung (node, trạng thái):** cần khi phải nhớ đang ở giai đoạn **trước khi duyệt con trái**, **giữa hai cây con**, hay **sau khi duyệt con phải**. Cách này mô phỏng lời gọi đệ quy chính xác hơn.

Khi học thuật toán, cần xác định **mỗi mục của stack có ý nghĩa gì**. Nếu chỉ lưu nút nhưng thuật toán đòi quay lại xử lý sau một cây con, sẽ thiếu thông tin để biết thời điểm thích hợp.

## 3. Mô hình dữ liệu, giả định và ký hiệu độ phức tạp

Ta dùng lớp Python tối giản:

~~~python
class TreeNode:
    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right


def make_demo_tree():
    return TreeNode(
        "A",
        TreeNode("B", TreeNode("D"), TreeNode("E")),
        TreeNode("C", None, TreeNode("F")),
    )


root = make_demo_tree()
~~~

Một **cây nhị phân hợp lệ** trong bài có các bất biến:

- **root** là None nếu cây rỗng, hoặc tham chiếu tới một nút gốc.
- Mỗi nút có **left/right** là None hoặc tham chiếu tới nút con.
- Không có **chu trình** đi theo liên kết con.
- Mỗi nút khác gốc có đúng **một cha**, và không chia sẻ cùng một nút con giữa nhiều nhánh.
- Từ root có thể đi tới mọi nút thuộc cây, và mỗi nút được gặp đúng một lần trong duyệt đầy đủ.

Đặt:

- **n:** số nút thật sự thuộc cây.
- **h:** số nút trên đường dài nhất từ gốc tới lá, tức **chiều cao tính bằng số nút**; cây rỗng có **h = 0**, một nút có **h = 1**.
- **w:** số nút lớn nhất ở một mức, dùng khi so với BFS.

Một cây cân bằng có h thường **O(log n)**; một cây lệch thành dây có thể có **h = n**. Các kết luận về bộ nhớ stack sẽ cần xét **h**, không chỉ n.

**Lưu ý:** nếu các liên kết tạo **đồ thị có chu trình hoặc chia sẻ nút**, thuật toán cây không có tập visited có thể xử lý lặp, cho kết quả trùng hoặc không kết thúc. Ta sẽ phân biệt trường hợp đó ở phần kiểm thử và ứng dụng.

## 4. Tiền tự không đệ quy: stack lưu những nút sắp xử lý

**Preorder** có quy tắc **nút – trái – phải**. Vì xử lý nút ngay khi pop, ta chỉ cần lưu những nút còn chờ.

### Thuật toán

~~~text
preorder(root):
    nếu root rỗng: trả kết quả rỗng
    stack = [root]
    result = []

    while stack không rỗng:
        node = stack.pop()
        result.append(node.value)

        nếu node.right tồn tại:
            stack.push(node.right)
        nếu node.left tồn tại:
            stack.push(node.left)

    return result
~~~

### Cài đặt Python

~~~python
def preorder_iterative(root):
    if root is None:
        return []

    result = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return result


assert preorder_iterative(make_demo_tree()) == [
    "A", "B", "D", "E", "C", "F"
]
assert preorder_iterative(None) == []
~~~

**Vì sao push phải trước trái?** Stack pop nút được đưa vào **gần nhất**. Nếu push trái trước phải, kết quả với cây ví dụ sẽ đi qua **A, C, F** trước khi tới B, tức không còn là preorder trái-trước-phải đã đặc tả.

### Bất biến của vòng lặp

Trước mỗi lượt:

- Các nút đã đưa vào **result** đã được thăm đúng một lần theo tiền tự của phần cây đã hoàn tất.
- **stack** chứa những gốc của các công việc/cây con chưa được xử lý; **đỉnh stack** là công việc tiếp theo theo thứ tự tiền tự.
- Không có nút nào đã đưa vào result vẫn được xem là một công việc chưa xử lý.

Khi pop nút X, ghi X trước các hậu duệ; sau đó push phải rồi trái nên công việc kế tiếp là cây con trái. Như vậy quy tắc nút–trái–phải được giữ. Vì mỗi nút của cây hợp lệ được push và pop đúng một lần, vòng lặp kết thúc sau n lượt.

**Chi phí:** **O(n)** thời gian, vì mỗi nút được xử lý một lần. Bộ nhớ stack phụ **O(h)** đối với cây nhị phân, do mỗi mức trên đường đang xét có tối đa một nhánh anh em chờ; trong trường hợp cây lệch, h = n. Mảng **result** chứa n giá trị và tốn **O(n) bộ nhớ đầu ra** ngoài stack.

## 5. Trung tự không đệ quy: đi hết nhánh trái rồi quay lại

**Inorder** theo quy tắc **trái – nút – phải**. Ta **không được xử lý nút ngay khi lần đầu gặp nó**, vì phải duyệt xong toàn bộ cây con trái.

Ta dùng:

- **current:** nút đang đi xuống nhánh trái.
- **stack:** các nút cần quay về sau khi hoàn thành nhánh trái.

~~~text
Với cây:
       A
      / \
     B   C
    / \
   D   E

Đi xuống nhánh trái:
    push A
    push B
    push D
    current = null

Pop D, thăm D.
Pop B, thăm B, rồi chuyển sang E.
Pop E, thăm E.
Pop A, thăm A, rồi chuyển sang C.
...
~~~

### Mã Python

~~~python
def inorder_iterative(root):
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.value)
        current = current.right

    return result


assert inorder_iterative(make_demo_tree()) == [
    "D", "B", "E", "A", "C", "F"
]
assert inorder_iterative(None) == []
~~~

**Vì sao điều kiện vòng ngoài dùng “current khác None HOẶC stack chưa rỗng”?** Khi current đi hết nhánh trái và thành None, vẫn còn các nút cha trong stack cần được xử lý. Nếu chỉ dùng điều kiện **current is not None**, thuật toán sẽ dừng quá sớm.

### Bất biến của stack inorder

Mỗi nút còn trong stack đang **chờ được thăm sau khi cây con trái của nó được hoàn tất**. Đỉnh stack là tổ tiên gần nhất cần quay lại. Sau khi pop và thăm nút X, ta đi sang X.right, vì theo inorder phải duyệt **cây con phải sau khi thăm X**.

Không cần một cờ “đã thăm” riêng: sự kết hợp giữa **đi xuống trái**, **pop để xử lý**, rồi **chuyển sang phải** đã mã hóa đúng các giai đoạn.

**Chi phí:** O(n) thời gian; mỗi nút được push và pop đúng một lần. Stack giữ nhiều nhất một đường tổ tiên, nên **O(h) bộ nhớ phụ**; ngoài ra result O(n). Với BST hợp lệ, kết quả inorder có thể kiểm tra quy tắc thứ tự khóa, nhưng không được dùng tính chất đó cho cây bất kỳ.

## 6. Hậu tự: vì sao khó hơn tiền tự và trung tự?

**Postorder** có quy tắc **trái – phải – nút**. Ta chỉ xử lý một nút **sau khi cả hai cây con của nó đã được xử lý**.

~~~text
         A
        / \
       B   C

Đúng postorder: B, C, A.

Nếu pop A rồi ghi A ngay như preorder:
    A, ...              (sai)

Nếu đi trái, pop B, rồi pop A ngay:
    B, A, C             (sai vì chưa xử lý C)
~~~

Khi quay lại A sau nhánh trái, ta phải biết **nhánh phải đã được xử lý hay chưa**. Đây là trạng thái bổ sung so với cách inorder.

Có ba hướng phổ biến:

1. **Hai stack:** thao tác dễ hiểu, nhưng lưu thêm O(n) nút.
2. **Một stack và last_visited:** chỉ giữ O(h) tham chiếu đang chờ, nhưng điều kiện đúng/sai tinh tế hơn.
3. **Khung trạng thái (node, phase):** mô phỏng đệ quy trực tiếp; dễ dùng chung cho cả ba thứ tự.

Những cách này đều có thể đạt **O(n) thời gian** cho một cây có n nút, nhưng khác nhau về bộ nhớ, số thao tác và khả năng mở rộng sang biến đổi cây.

## 7. Hậu tự bằng hai stack

Ý tưởng: stack thứ nhất sinh thứ tự **nút – phải – trái**, rồi đảo thứ tự này nhờ stack thứ hai để nhận **trái – phải – nút**.

~~~text
Cây: A(B(D,E), C(_,F))

Stack thứ nhất tạo thứ tự lấy ra:
    A, C, F, B, E, D

Đảo thứ tự qua stack thứ hai:
    D, E, B, F, C, A
~~~

### Cài đặt Python

~~~python
def postorder_two_stacks(root):
    if root is None:
        return []

    first = [root]
    second = []

    while first:
        node = first.pop()
        second.append(node)

        # Push trái trước, rồi phải:
        # ở stack first, nhánh phải sẽ được xử lý trước.
        if node.left is not None:
            first.append(node.left)
        if node.right is not None:
            first.append(node.right)

    result = []
    while second:
        result.append(second.pop().value)
    return result


assert postorder_two_stacks(make_demo_tree()) == [
    "D", "E", "B", "F", "C", "A"
]
~~~

**Chứng minh ngắn:** first đi theo nút–phải–trái. second đảo hoàn toàn thứ tự đó khi pop, nên mỗi nút xuất hiện sau toàn bộ hai cây con và nhánh trái xuất hiện trước nhánh phải.

**Độ phức tạp:** O(n) thời gian, **O(n) bộ nhớ phụ** vì second có thể chứa toàn bộ n tham chiếu nút. Ưu điểm là đơn giản, ít rủi ro điều kiện hơn khi mới học hậu tự.

## 8. Hậu tự bằng một stack và con trỏ last_visited

Muốn giảm bộ nhớ stack phụ về **O(h)**, ta có thể giữ:

- **current:** nút đang tiến xuống nhánh trái.
- **stack:** đường tổ tiên và các nút đang chờ xử lý.
- **last_visited:** nút được **hoàn thành gần đây nhất**.

Khi current đã là None, nhìn nút **peek** trên đỉnh stack:

1. Nếu peek có **cây con phải chưa hoàn thành**, chuyển sang nhánh phải.
2. Nếu peek **không có cây con phải**, hoặc nhánh phải **đã hoàn thành**, pop peek và ghi nó vào kết quả; cập nhật last_visited.

### Cài đặt Python

~~~python
def postorder_one_stack(root):
    result = []
    stack = []
    current = root
    last_visited = None

    while current is not None or stack:
        if current is not None:
            stack.append(current)
            current = current.left
        else:
            peek = stack[-1]

            if (peek.right is not None
                    and last_visited is not peek.right):
                # Cây con phải của peek chưa xử lý xong.
                current = peek.right
            else:
                # Cả hai cây con đã xong.
                result.append(peek.value)
                last_visited = stack.pop()

    return result


assert postorder_one_stack(make_demo_tree()) == [
    "D", "E", "B", "F", "C", "A"
]
assert postorder_one_stack(TreeNode("X")) == ["X"]
assert postorder_one_stack(None) == []
~~~

### Vì sao so sánh bằng định danh nút?

Điều kiện **last_visited is peek.right** hỏi liệu đối tượng nút bên phải đã là nút **hoàn thành gần nhất** hay chưa. Không nên thay bằng **last_visited.value == peek.right.value**: hai nút khác nhau hoàn toàn có thể chứa cùng một giá trị. Thuật toán dựa trên **danh tính nút**, không dựa vào tính duy nhất của nhãn.

~~~text
         A
        / \
       X   X

Hai nút X có cùng value.
Chúng vẫn là hai đối tượng khác nhau và đều phải được thăm.
~~~

### Vì sao không lặp vô hạn vào cây con phải?

Giả sử đã hoàn thành toàn bộ nhánh phải của peek. Nút gốc của nhánh phải là nút cuối cùng được thăm theo hậu tự trong nhánh đó, nên **last_visited chính là peek.right**. Điều kiện đi sang nhánh phải vì thế trở thành sai, cho phép pop và thăm peek. Trái lại, nếu nhánh phải chưa hoàn thành, thuật toán chuyển current sang đó để xử lý trước.

**Bộ nhớ phụ:** stack lưu các nút dọc theo đường đang duyệt và vài biến tham chiếu, tức **O(h)**. Với cây lệch h = n vẫn có thể tốn O(n), nhưng khác với đệ quy ở chỗ không dùng một lời gọi hàm mới cho từng nút.

## 9. Mô phỏng đệ quy tổng quát bằng khung trạng thái

Thay vì viết ba thuật toán riêng, ta có thể lưu trong stack một **khung (node, phase)**. Với cây nhị phân, mỗi nút có ba thời điểm:

~~~text
phase 0: chưa xử lý cây con trái
         ├─ nếu preorder: thăm node tại đây
         └─ đi vào left

phase 1: đã xong left, chưa xử lý right
         ├─ nếu inorder: thăm node tại đây
         └─ đi vào right

phase 2: đã xong cả left và right
         └─ nếu postorder: thăm node tại đây
~~~

Mỗi khung nhớ “**khi quay lại node, tiếp tục ở phase nào**”, tương tự thông tin mà call stack lưu khi đệ quy.

~~~python
def traverse_with_frames(root, order):
    if order not in ("pre", "in", "post"):
        raise ValueError("order phải là pre, in hoặc post")

    result = []
    stack = [] if root is None else [(root, 0)]

    while stack:
        node, phase = stack.pop()

        if phase == 0:
            if order == "pre":
                result.append(node.value)

            # Khi quay lại, tiếp tục ở phase 1.
            stack.append((node, 1))
            if node.left is not None:
                stack.append((node.left, 0))

        elif phase == 1:
            if order == "in":
                result.append(node.value)

            stack.append((node, 2))
            if node.right is not None:
                stack.append((node.right, 0))

        else:  # phase == 2
            if order == "post":
                result.append(node.value)

    return result


root = make_demo_tree()
assert traverse_with_frames(root, "pre") == [
    "A", "B", "D", "E", "C", "F"
]
assert traverse_with_frames(root, "in") == [
    "D", "B", "E", "A", "C", "F"
]
assert traverse_with_frames(root, "post") == [
    "D", "E", "B", "F", "C", "A"
]
~~~

### Bất biến của khung trạng thái

Mỗi khung trong stack là **một lời hẹn quay lại** một nút ở một phase xác định. Khi xử lý phase 0, ta đặt khung phase 1 xuống dưới công việc cây con trái; khi cây con trái kết thúc, phase 1 lại nằm trên đỉnh. Tương tự, phase 2 được đặt dưới công việc cây con phải.

Vì thế tại bất kỳ thời điểm nào, **thứ tự công việc trong stack tương ứng với trình tự lời gọi đệ quy**. Một nút có thể xuất hiện dưới dạng khung ở các thời điểm khác nhau, nhưng chỉ được **ghi vào kết quả một lần** theo order đã chọn.

Mỗi nút đi qua tối đa ba phase, nên **O(n) thời gian**. Những khung chờ thuộc các đường tổ tiên trên hành trình DFS, nên **O(h) bộ nhớ stack** với cây nhị phân; result vẫn O(n).

**Đánh đổi:** phiên bản này có thêm tuple, nhánh phase và lần push/pop so với các thuật toán chuyên biệt. Đổi lại nó minh bạch khi cần mô phỏng **trạng thái quay về** của đệ quy, và rất hữu ích để cài các phép biến đổi sau khi đã xử lý con.

## 10. Cây nhiều nhánh: push các con theo thứ tự ngược

Một **cây tổng quát (n-ary tree)** có thể có 0, 1 hoặc nhiều con, thường lưu các con trong một danh sách theo thứ tự đã quy định:

~~~text
               A
            /  |  \
           B   C   D
          / \      |
         E   F     G
~~~

Nếu muốn **tiền tự trái sang phải**: A, B, E, F, C, D, G, ta phải push các con **từ phải sang trái** vì stack là LIFO.

~~~python
class NaryNode:
    def __init__(self, value, children=None):
        self.value = value
        self.children = [] if children is None else list(children)


def preorder_nary(root):
    if root is None:
        return []
    result = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)
        for child in reversed(node.children):
            stack.append(child)

    return result


tree = NaryNode("A", [
    NaryNode("B", [NaryNode("E"), NaryNode("F")]),
    NaryNode("C"),
    NaryNode("D", [NaryNode("G")]),
])
assert preorder_nary(tree) == ["A", "B", "E", "F", "C", "D", "G"]
~~~

Để duyệt **hậu tự trên cây nhiều nhánh**, ta có thể lưu các công việc **chưa mở rộng/đã mở rộng**:

~~~python
def postorder_nary(root):
    if root is None:
        return []

    result = []
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()
        if expanded:
            result.append(node.value)
        else:
            # Lượt hoàn thành node phải nằm dưới mọi con.
            stack.append((node, True))
            for child in reversed(node.children):
                stack.append((child, False))

    return result


assert postorder_nary(tree) == ["E", "F", "B", "C", "G", "D", "A"]
~~~

**Độ phức tạp:** mỗi nút được xử lý hữu hạn lần, nên O(n) thời gian. Với số con tối đa **b**, stack frontier có thể tốn **O(bh)**; nếu không có giới hạn b, một nút có n−1 con có thể khiến stack chứa O(n) công việc. Có thể dùng **khung lưu iterator/index của con kế tiếp** để giữ chỉ O(h) khung đang hoạt động, đổi lại cần quản lý tiến độ từng nút.

**Trung tự không có một định nghĩa duy nhất cho cây nhiều nhánh** nếu chưa quy định điểm thăm nút nằm giữa những nhóm con nào. Preorder và postorder mở rộng khá tự nhiên; inorder cần đặc tả riêng cho loại cây.

## 11. Biến đổi cây tại chỗ: tạo cây gương bằng DFS lặp

Duyệt không nhất thiết chỉ dùng để **đọc**. Ta có thể cập nhật các liên kết của mỗi nút, miễn là giữ được đường đi tới các nút còn cần xử lý.

Một ví dụ là **đảo trái/phải** của mọi nút để tạo **cây gương**:

~~~text
Trước:                      Sau:

       A                         A
      / \                       / \
     B   C                     C   B
    / \   \                   /   / \
   D   E   F                 F   E   D
~~~

Đây là phép **mirror** của một cây nhị phân bất kỳ, **không phải** phép cân bằng cây và cũng không phải một phép biến đổi giữ bất biến **BST** nói chung.

### Cài đặt với stack tường minh

~~~python
def mirror_in_place(root):
    if root is None:
        return None

    stack = [root]

    while stack:
        node = stack.pop()
        node.left, node.right = node.right, node.left

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return root


tree = make_demo_tree()
mirror_in_place(tree)
assert preorder_iterative(tree) == [
    "A", "C", "F", "B", "E", "D"
]
assert inorder_iterative(tree) == [
    "F", "C", "A", "E", "B", "D"
]

# Đảo gương lần thứ hai khôi phục các liên kết ban đầu.
mirror_in_place(tree)
assert preorder_iterative(tree) == [
    "A", "B", "D", "E", "C", "F"
]
~~~

**Vì sao việc hoán đổi không làm mất nút?** Sau hoán đổi, cả hai tham chiếu con vẫn tồn tại ở hai trường của chính nút đó; ta chỉ đổi vị trí của chúng, không gán đè một liên kết rồi làm mất liên kết còn lại. Hai con được đưa vào stack sau khi hoán đổi, nên cả hai vẫn được duyệt.

**Chi phí:** mỗi nút được pop đúng một lần và đổi hai tham chiếu trong O(1), tổng **O(n)** thời gian, **O(h)** bộ nhớ stack cho cây nhị phân. Không cần tạo các nút dữ liệu mới.

Nếu muốn **cây gương độc lập** mà không sửa nguồn, phải tạo nút mới hoặc dùng một biểu diễn bất biến/persistent phù hợp. Khi đó chi phí cấp phát và bộ nhớ kết quả thường là **O(n)**.

## 12. Tính thông tin từ con lên cha: dùng hậu tự

Một số giá trị tại nút chỉ xác định được **sau khi biết kết quả của tất cả cây con**:

- **Số nút của cây con** tại X: \(size(X)=1+size(X.left)+size(X.right)\).
- **Chiều cao** tại X: \(height(X)=1+\max(height(X.left),height(X.right))\).
- **Tổng giá trị** tại X nếu các nút chứa số: \(sum(X)=value(X)+sum(left)+sum(right)\).
- **Đánh giá cây biểu thức**: cần giá trị hai toán hạng trước khi tính toán tử cha.

Đó là những phép tính **bottom-up**: hậu tự trái–phải–nút là một lựa chọn tự nhiên.

### Ví dụ tính kích thước từng cây con, không đệ quy

Ta dùng stack **(node, ready)**. Lượt đầu chưa sẵn sàng thì đẩy lại node với **ready=True** xuống dưới công việc hai con; lượt sau khi hai con đã hoàn thành mới tính kích thước:

~~~python
def subtree_sizes(root):
    if root is None:
        return {}

    sizes = {}
    stack = [(root, False)]

    while stack:
        node, ready = stack.pop()

        if ready:
            left_size = sizes.get(node.left, 0)
            right_size = sizes.get(node.right, 0)
            sizes[node] = 1 + left_size + right_size
        else:
            stack.append((node, True))
            if node.right is not None:
                stack.append((node.right, False))
            if node.left is not None:
                stack.append((node.left, False))

    return sizes


tree = make_demo_tree()
sizes = subtree_sizes(tree)
assert sizes[tree] == 6
assert sizes[tree.left] == 3
assert sizes[tree.right] == 2
assert sizes[tree.left.left] == 1
~~~

**Bất biến:** khi xử lý khung **(node, True)**, thông tin của mọi cây con trực tiếp đã được tính và lưu trong **sizes**. Bằng cách đặt khung hoàn thành xuống dưới các khung con, stack đảm bảo phép tính của cha không đến quá sớm.

**Chi phí:** O(n) thời gian. Stack duyệt phụ O(h) trong cây nhị phân, nhưng dictionary **sizes** lưu một kết quả cho mỗi nút nên tốn **O(n) bộ nhớ bổ sung**. Nếu chỉ cần kích thước hoặc chiều cao của **toàn bộ cây** mà không cần kết quả từng nút, có thể chọn thuật toán khác để giảm bộ nhớ lưu kết quả.

**Giả định kiểu khóa:** lớp TreeNode trong bài không ghi đè equality/hash nên các đối tượng nút có thể dùng làm khóa dictionary theo định danh. Với một kiểu node tự định nghĩa có equality nhưng không hashable, cần lưu kết quả theo một **ID ổn định** hoặc dùng cấu trúc khác.

## 13. Cây biểu thức: dùng hậu tự và một stack giá trị

Một ứng dụng rõ ràng của **hậu tự** là đánh giá cây biểu thức số học. Nút lá chứa số; nút trong chứa toán tử cần **hai kết quả con**.

~~~text
           *
          / \
         +   -
        / \ / \
       2  3 9  4

Hậu tự: 2, 3, +, 9, 4, -, *
Kết quả: (2 + 3) * (9 - 4) = 25.
~~~

Với hai stack, một stack chứa **(node, ready)** để thực hiện hậu tự; stack kia giữ **các giá trị biểu thức con đã được tính**:

~~~python
def evaluate_expression(root):
    if root is None:
        raise ValueError("Cây biểu thức rỗng")

    work = [(root, False)]
    values = []

    while work:
        node, ready = work.pop()

        if not ready:
            work.append((node, True))
            if node.right is not None:
                work.append((node.right, False))
            if node.left is not None:
                work.append((node.left, False))
            continue

        if isinstance(node.value, (int, float)):
            if node.left is not None or node.right is not None:
                raise ValueError("Nút số phải là lá")
            values.append(node.value)
        else:
            if (node.value not in ("+", "-", "*")
                    or node.left is None
                    or node.right is None
                    or len(values) < 2):
                raise ValueError("Cây biểu thức không hợp lệ")

            right = values.pop()
            left = values.pop()
            if node.value == "+":
                values.append(left + right)
            elif node.value == "-":
                values.append(left - right)
            else:
                values.append(left * right)

    if len(values) != 1:
        raise ValueError("Biểu thức không hợp lệ")
    return values[0]


expression = TreeNode(
    "*",
    TreeNode("+", TreeNode(2), TreeNode(3)),
    TreeNode("-", TreeNode(9), TreeNode(4)),
)
assert evaluate_expression(expression) == 25
~~~

**Thứ tự pop toán hạng rất quan trọng:** stack giá trị chứa **kết quả trái rồi kết quả phải**; toán hạng phải được pop **trước**, rồi mới đến toán hạng trái. Với phép trừ hoặc chia, đảo thứ tự sẽ cho kết quả khác.

Ví dụ chỉ xử lý toán tử nhị phân **+, −, ×** và lá số. Một cây biểu thức tổng quát cần hợp đồng rõ ràng về toán tử một ngôi, chia cho 0, kiểu dữ liệu, ưu tiên phép tính (đã được biểu diễn bằng cấu trúc cây) và quy tắc báo lỗi.

Tổng thời gian O(n) khi mỗi phép toán số có chi phí O(1) theo mô hình; hai stack có thể dùng O(h) cho công việc duyệt nhị phân và **O(h)** cho số kết quả con đang chờ trong trường hợp cây nhị phân có các phép toán hai ngôi, nhưng bộ nhớ thực tế phụ thuộc kiểu và kích thước các giá trị trung gian.

## 14. Đệ quy so với ngăn xếp tường minh

Đệ quy thường dễ viết vì cấu trúc chương trình tương ứng trực tiếp với cấu trúc cây. Ngăn xếp tường minh làm lộ ra những trạng thái mà runtime vốn tự lưu.

| Tiêu chí | Duyệt đệ quy | Duyệt lặp với stack |
| --- | --- | --- |
| Cách giữ trạng thái | Khung lời gọi của runtime | Các nút/khung do lập trình viên quản lý |
| Thời gian duyệt n nút | O(n) | O(n), thường thêm thao tác push/pop rõ ràng |
| Bộ nhớ đường sâu nhất | O(h) call stack | O(h) stack với thuật toán nhị phân phù hợp |
| Cây lệch rất sâu | Có thể vượt giới hạn recursion/call stack | Không phụ thuộc giới hạn độ sâu lời gọi theo từng nút |
| Dễ đọc khi bài toán đơn giản | Thường rất ngắn | Có thêm vòng lặp, trạng thái và điều kiện |
| Dừng sớm / tạm dừng / duyệt tăng dần | Cần tổ chức trả về hoặc generator | Có thể nắm trực tiếp stack và trạng thái iterator |
| Khả năng sai do thứ tự xử lý | Có thể sai nếu viết thứ tự lời gọi không đúng | Có thể sai do thứ tự push và thời điểm thăm |

**Không nên nói DFS lặp là O(1) bộ nhớ chỉ vì không gọi đệ quy.** Stack tường minh vẫn lưu đường đi và các công việc chưa hoàn thành. Với cây lệch h = n, nó vẫn có thể cần O(n) ô stack.

**Không tự động kết luận vòng lặp luôn nhanh hơn đệ quy** trong mọi ngôn ngữ. Chi phí tạo frame, gọi hàm, cấp phát tuple, tối ưu trình biên dịch và bố trí bộ nhớ khác nhau. Lợi ích chắc chắn nhất là **chủ động quản lý trạng thái** và tránh giới hạn chiều sâu đệ quy ở các runtime có giới hạn như Python.

### Cây rất sâu

~~~python
def make_right_chain(length):
    root = None
    for value in range(length - 1, -1, -1):
        root = TreeNode(value, None, root)
    return root


deep_tree = make_right_chain(10_000)
values = preorder_iterative(deep_tree)
assert len(values) == 10_000
assert values[0] == 0
assert values[-1] == 9_999
~~~

Ví dụ này **không dùng đệ quy khi tạo hay duyệt cây**. Nó minh họa khả năng xử lý một chuỗi nút dài mà không cần 10.000 lời gọi hàm lồng nhau. Với n rất lớn, việc **lưu mảng kết quả có n giá trị** vẫn tốn O(n), dù stack frontier của preorder với dây đơn như ví dụ chỉ cần rất ít mục.

## 15. DFS bằng stack và BFS bằng queue

**Stack** và **queue** quyết định thứ tự lấy công việc:

- **Stack (LIFO)** làm DFS: đi sâu vào một nhánh trước, rồi quay lại nhánh khác.
- **Queue (FIFO)** làm BFS: xử lý các nút theo từng tầng từ gốc xuống.

~~~text
               A
              / \
             B   C
            / \   \
           D   E   F

DFS preorder: A, B, D, E, C, F
BFS theo tầng: A, B, C, D, E, F
~~~

~~~python
from collections import deque

def level_order(root):
    if root is None:
        return []

    result = []
    waiting = deque([root])
    while waiting:
        node = waiting.popleft()
        result.append(node.value)

        if node.left is not None:
            waiting.append(node.left)
        if node.right is not None:
            waiting.append(node.right)

    return result


assert level_order(make_demo_tree()) == [
    "A", "B", "C", "D", "E", "F"
]
~~~

| Tiêu chí | DFS lặp bằng stack | BFS bằng queue |
| --- | --- | --- |
| Thứ tự | Sâu trước, theo quy tắc push | Từng mức gần gốc trước |
| Thời gian duyệt đủ n nút | O(n) | O(n) |
| Bộ nhớ phụ cây nhị phân | O(h) với các thuật toán duyệt DFS ở bài này | O(w), với w là số nút của mức rộng nhất |
| Phù hợp | Cấu trúc lồng nhau, duyệt hậu tự, thao tác cây con, đường sâu | Tìm mức, khoảng cách số cạnh, duyệt theo tầng |

Trong cây nhị phân cân bằng, **h = O(log n)** nhưng **w có thể O(n)**; DFS thường có lợi về bộ nhớ phụ nếu chỉ cần đi qua các nút. Trong cây dạng dây, **w = 1** còn h = n; BFS có thể giữ rất ít mục trong queue. Vì vậy **không phải DFS luôn tiết kiệm bộ nhớ hơn BFS** cho mọi hình dạng cây.

## 16. Duyệt lười và dừng sớm với generator

Không phải bài toán nào cũng cần tạo ngay một danh sách **n kết quả**. Nếu muốn tìm phần tử đầu tiên thỏa điều kiện, có thể **phát ra từng phần tử** bằng generator:

~~~python
def iter_preorder(root):
    if root is None:
        return

    stack = [root]
    while stack:
        node = stack.pop()

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

        yield node.value


tree = make_demo_tree()
iterator = iter_preorder(tree)
assert next(iterator) == "A"
assert next(iterator) == "B"

found = next(
    (value for value in iter_preorder(tree) if value == "E"),
    None,
)
assert found == "E"
~~~

**Lợi ích:** khi chỉ đọc vài nút đầu, không cần xây mảng toàn bộ kết quả. Bộ nhớ duyệt chủ yếu là **stack frontier O(h)** trong trường hợp cây nhị phân; phần tử được yield có thể xử lý ngay.

**Chi phí trường hợp xấu:** nếu phần tử cần tìm nằm gần cuối hoặc không tồn tại, vẫn có thể phải duyệt O(n) nút. Generator giúp **không cấp phát sẵn n kết quả**, không tự làm thao tác tìm kiếm trở thành O(1).

### Cần ổn định cấu trúc trong khi duyệt

Nếu cây bị sửa **left/right** trong khi generator đã tạm dừng tại yield, kết quả tiếp tục có thể khác thứ tự mong đợi. Thậm chí một nút mới có thể bị bỏ qua vì nhánh cũ đã được đẩy vào stack. Không thể tự động coi generator là **snapshot bất biến** của cây.

Với bộ duyệt chỉ đọc, nên quy định rằng cấu trúc không bị thay đổi trong suốt lượt duyệt; nếu cần thay đổi, phải thiết kế phiên bản hóa, snapshot, iterator có kiểm tra phiên bản hoặc chiến lược riêng cho phép sửa.

## 17. Giữ đường dẫn gốc–lá bằng sự kiện vào/ra

Đôi khi kết quả không chỉ là một giá trị nút, mà là **đường dẫn từ gốc đến lá**. Ta có thể mô phỏng việc **vào nút** và **rời nút** bằng các khung trạng thái:

~~~text
ENTER A -> path = [A]
ENTER B -> path = [A,B]
ENTER D -> path = [A,B,D] -> xuất đường gốc-lá
EXIT  D -> path = [A,B]
ENTER E -> path = [A,B,E] -> xuất đường gốc-lá
EXIT  E -> path = [A,B]
EXIT  B -> path = [A]
...
~~~

~~~python
def root_to_leaf_paths(root):
    if root is None:
        return []

    paths = []
    current_path = []
    stack = [(root, False)]   # False=ENTER, True=EXIT.

    while stack:
        node, leaving = stack.pop()

        if leaving:
            current_path.pop()
            continue

        current_path.append(node.value)
        stack.append((node, True))  # EXIT sau các con.

        if node.left is None and node.right is None:
            paths.append(current_path.copy())

        if node.right is not None:
            stack.append((node.right, False))
        if node.left is not None:
            stack.append((node.left, False))

    return paths


assert root_to_leaf_paths(make_demo_tree()) == [
    ["A", "B", "D"],
    ["A", "B", "E"],
    ["A", "C", "F"],
]
~~~

**Bất biến đường dẫn:** ở thời điểm ENTER của một nút, **current_path** chứa các tổ tiên từ gốc đến cha của nút. Ta thêm nút vào cuối; khung EXIT được đẩy **trước** các khung con nên chỉ chạy sau khi hoàn thành mọi cây con, rồi loại nút cuối ra khỏi đường đang hoạt động.

Stack trạng thái và **current_path** đều chỉ cần O(h) bộ nhớ phụ với cây nhị phân. Nhưng nếu cần **trả toàn bộ đường dẫn**, việc lưu các bản sao đường dẫn có chi phí theo **tổng độ dài các đường dẫn đầu ra**; một cây nhiều lá sâu có thể tạo kết quả lớn hơn O(n). Đây là chi phí do yêu cầu đầu ra, không phải do DFS lặp vốn có.

## 18. Khi dữ liệu không thực sự là cây

Thuật toán ở các mục trên giả định cấu trúc **cây hữu hạn không có chu trình và không chia sẻ nút**. Nhưng trong dữ liệu thực tế có thể gặp:

~~~text
Chu trình lỗi:
    A.left  -> B
    B.right -> A

Chia sẻ nút (DAG):
    A.left  -> B
    A.right -> C
    B.left  -> D
    C.left  -> D
~~~

Với chu trình, DFS không dùng visited có thể đi mãi. Với DAG, cùng một nút D có thể được duyệt **hai lần** theo hai đường khác nhau, dù D chỉ là **một đối tượng**.

### Khi nào cần visited?

- Nếu đặc tả là **cây** và cấu trúc đã được xác thực, không cần visited; tiết kiệm được O(n) bộ nhớ phụ.
- Nếu dữ liệu là **đồ thị có hướng/không hướng** và mỗi đỉnh chỉ được xử lý một lần, dùng **visited** theo định danh đỉnh/nút.
- Nếu đang duyệt để liệt kê **mọi đường đi** của đồ thị, một visited toàn cục có thể làm mất các đường hợp lệ; cần quy tắc bài toán khác, chẳng hạn visited theo đường đi hiện hành để tránh chu trình.

Ví dụ DFS preorder trên cấu trúc có thể là đồ thị và muốn thăm mỗi nút đúng một lần:

~~~python
def preorder_unique_nodes(root):
    if root is None:
        return []

    result = []
    seen_ids = set()
    stack = [root]

    while stack:
        node = stack.pop()
        identity = id(node)
        if identity in seen_ids:
            continue

        seen_ids.add(identity)
        result.append(node.value)

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return result
~~~

Đây là **DFS khám phá nút duy nhất**, không còn là định nghĩa preorder của cây có các cây con độc lập nếu các nút được chia sẻ. Bộ nhớ của seen_ids có thể O(n), và thuật toán cần định nghĩa rõ có cho phép nút xuất hiện ở hai nhánh hay không.

**Không dùng giá trị node.value làm visited** nếu các nút khác nhau có thể có cùng nhãn. Cần định danh nút hoặc ID nghiệp vụ ổn định tương ứng với khái niệm “cùng đỉnh”.

## 19. Kiểm thử và các lỗi thường gặp

### Một bộ kiểm thử nhỏ theo thứ tự duyệt

~~~python
cases = [
    (None, [], [], []),
    (TreeNode("X"), ["X"], ["X"], ["X"]),
    (
        TreeNode("A", TreeNode("B"), TreeNode("C")),
        ["A", "B", "C"],
        ["B", "A", "C"],
        ["B", "C", "A"],
    ),
    (
        TreeNode("A", None, TreeNode("B", None, TreeNode("C"))),
        ["A", "B", "C"],
        ["A", "B", "C"],
        ["C", "B", "A"],
    ),
]

for tree, expected_pre, expected_in, expected_post in cases:
    assert preorder_iterative(tree) == expected_pre
    assert inorder_iterative(tree) == expected_in
    assert postorder_one_stack(tree) == expected_post
    assert postorder_two_stacks(tree) == expected_post
    assert traverse_with_frames(tree, "pre") == expected_pre
    assert traverse_with_frames(tree, "in") == expected_in
    assert traverse_with_frames(tree, "post") == expected_post

# Trùng giá trị ở hai nút vẫn là hai lần thăm.
same_values = TreeNode("X", TreeNode("X"), TreeNode("X"))
assert postorder_one_stack(same_values) == ["X", "X", "X"]
assert len(preorder_iterative(same_values)) == 3
~~~

Với cây nhị phân hợp lệ, mỗi thứ tự duyệt phải trả **đúng n giá trị**, gồm cả các giá trị trùng. Đảo thứ tự duyệt không được xóa hay nhân bản nút. Nếu bài toán yêu cầu giữ **định danh nút**, kiểm thử thêm danh sách **đối tượng nút**, không chỉ các giá trị.

### Bảng lỗi và cách phòng tránh

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Preorder push trái trước phải | Duyệt nhánh phải trước | Push **right** trước, **left** sau |
| Inorder xử lý nút ngay khi vừa push | Trở thành preorder hoặc thứ tự lẫn lộn | Đi hết trái, **pop rồi mới thăm** |
| Inorder chỉ lặp khi current khác None | Dừng khi vẫn còn tổ tiên trong stack | Lặp khi **current tồn tại hoặc stack chưa rỗng** |
| Postorder xử lý cha trước cây con phải | Không còn là hậu tự | Lưu last_visited hoặc phase quay lại |
| So sánh last_visited theo value | Nhầm hai nút trùng nhãn | So theo **định danh nút**, ví dụ is trong Python |
| Quên nhánh None | Truy cập trường của None | Kiểm tra root và con trước khi push |
| Dùng pop đầu danh sách thay pop cuối | Có thể mất O(n) do dịch phần tử | Stack bằng append/pop ở cuối |
| Cho rằng stack lặp là O(1) bộ nhớ | Dự đoán sai khi cây sâu | Phân tích theo **h** và frontier |
| Lưu tất cả kết quả nhưng chỉ tính bộ nhớ stack | Quên bộ nhớ đầu ra | Tách **auxiliary space** và **output space** |
| Sửa liên kết con trong khi chưa giữ công việc cần xử lý | Mất một phần cây | Lưu tham chiếu hoặc hoán đổi an toàn |
| Duyệt cấu trúc có chu trình như cây | Có thể lặp vô hạn | Xác thực cây hoặc dùng visited với ngữ nghĩa thích hợp |
| Dùng visited theo giá trị | Bỏ sót các nút khác nhau nhưng trùng value | Dùng ID/danh tính nút |
| Nghĩ inorder của mọi cây đều tăng dần | Kết luận sai về dữ liệu | Chỉ dùng khi BST thỏa bất biến khóa |
| Cho rằng generator là snapshot | Kết quả sai khi cấu trúc đổi giữa các lần next | Quy định không sửa hoặc dùng snapshot/version |

### Kiểm thử thuộc tính

Ngoài so dãy kết quả, các thuộc tính sau giúp phát hiện lỗi:

1. **Đúng số nút:** mỗi kiểu duyệt toàn cây trả đúng n mục (nếu tree hợp lệ).
2. **Bảo toàn giá trị:** các kiểu duyệt có cùng multiset giá trị dù thứ tự khác nhau.
3. **Đúng thứ tự tại lá:** với cây chỉ một nút, ba kết quả bằng nhau.
4. **Đảo gương hai lần:** mirror(mirror(tree)) khôi phục cấu trúc liên kết ban đầu.
5. **Kết quả tính bottom-up:** subtree_sizes(root) đúng n, mỗi lá có size = 1.
6. **Lặp và đệ quy tương đương:** với cây nhỏ đã xác thực, đối chiếu hai phương pháp độc lập.
7. **Thử độ sâu lớn:** dùng chuỗi trái hoặc phải dài hơn giới hạn đệ quy thông thường để kiểm tra thuật toán lặp không phụ thuộc call stack.

## 20. Quy trình chọn phương pháp và tự kiểm tra

Khi cần duyệt hoặc biến đổi cây, có thể theo quy trình:

1. **Xác định cấu trúc đầu vào:** cây nhị phân, cây nhiều nhánh hay đồ thị có thể chia sẻ nút? Cần kiểm tra chu trình không?
2. **Chốt thứ tự xử lý:** nút trước con (preorder), giữa trái/phải (inorder), sau các con (postorder) hay theo tầng (BFS)?
3. **Xác định đơn vị công việc trong stack:** chỉ nút, (node, phase), (node, expanded) hay khung chứa iterator của con?
4. **Thiết kế thứ tự push:** nhớ **LIFO**; muốn duyệt con trái trước phải thì thường push phải trước.
5. **Viết bất biến:** stack đang giữ những công việc chưa hoàn thành nào, mỗi nút được thăm khi nào, và khi quay lại cha thì cần biết gì?
6. **Xác định tác động phụ:** chỉ đọc, cập nhật value, đổi liên kết hay tạo cây mới? Tránh làm mất đường đi tới các nút chưa duyệt.
7. **Phân tích n, h, w và bộ nhớ kết quả:** riêng stack DFS, queue BFS, bảng giá trị subtree và dãy đầu ra.
8. **Kiểm tra trường hợp biên:** rỗng, một nút, cây lệch, cây cân bằng, trùng giá trị, nhiều nhánh và cấu trúc không phải cây.

### Câu hỏi tự kiểm tra

1. Với cây A(B(D,E),C(_,F)), thứ tự preorder, inorder và postorder lần lượt là gì?
2. Vì sao preorder lặp phải **push right trước left** nếu muốn duyệt trái trước?
3. Trong inorder lặp, vì sao phải lưu tổ tiên khi đi sâu sang nhánh trái? Khi nào được pop và thăm tổ tiên đó?
4. Vì sao postorder khó hơn preorder khi chỉ dùng một stack? Vai trò của **last_visited** là gì?
5. Với hai nút có **value bằng nhau**, dùng so sánh value để quyết định đã duyệt xong nhánh phải có thể gây lỗi nào?
6. Trong khung **(node, phase)**, ba phase biểu diễn những thời điểm nào của lời gọi đệ quy?
7. Một cây có n = 1.000.000 và chiều cao h = 30: preorder lặp cần tối đa bao nhiêu bậc bộ nhớ phụ theo h, và mảng kết quả cần bao nhiêu theo n?
8. Vì sao hai-stack postorder có thể tốn O(n) bộ nhớ phụ còn phương pháp last_visited thường chỉ O(h)?
9. Với cây nhiều nhánh, làm sao bảo đảm các con được duyệt theo đúng thứ tự đã cho? Khi nào cần khung iterator?
10. Vì sao muốn tính kích thước cây con hoặc đánh giá biểu thức thường chọn hậu tự?
11. Tạo cây gương tại chỗ có phải luôn bảo toàn bất biến BST không? Vì sao?
12. Nếu hai nhánh cùng trỏ tới một đối tượng nút, thuật toán duyệt cây không visited có còn bảo đảm mỗi đối tượng chỉ được thăm một lần không?
13. Khi nào BFS bằng queue thích hợp hơn DFS bằng stack, dù cả hai đều duyệt đủ n nút trong O(n)?
14. Vì sao generator giúp giảm bộ nhớ đầu ra nhưng không tự giảm thời gian tìm kiếm trường hợp xấu dưới O(n)?

**Ghi nhớ:** **ngăn xếp tường minh** thay thế thông tin **công việc đang chờ và điểm quay lại** của lời gọi đệ quy. Với cây nhị phân, **preorder** thường chỉ cần stack nút và push phải trước trái; **inorder** cần đi hết nhánh trái rồi pop; **postorder** cần nhớ cây con phải đã hoàn thành hay dùng **khung trạng thái**. Cả ba đều có thể duyệt n nút trong **O(n) thời gian, O(h) bộ nhớ stack phụ** nếu chọn đúng biến thể (riêng phương pháp postorder hai stack dùng O(n) bộ nhớ phụ). Muốn biến đổi cây an toàn, luôn giữ các tham chiếu cần thiết và bất biến của cây, đồng thời tách rõ **chi phí ngăn xếp, dữ liệu kết quả và thông tin phụ**.
