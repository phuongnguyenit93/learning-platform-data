# Bộ duyệt lười và trạng thái cần giữ giữa các lần lấy phần tử

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Duyệt và biến đổi cây

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **bộ duyệt lười (lazy iterator)** và vì sao nó trả từng phần tử khi được yêu cầu thay vì tạo ngay một danh sách kết quả.
2. Mô tả giao thức **iterator**: trạng thái hiện tại, phép lấy phần tử kế tiếp, thời điểm kết thúc và vai trò của StopIteration.
3. Xác định trạng thái cần giữ giữa hai lần lấy phần tử cho **preorder, inorder, postorder và level-order**.
4. Cài đặt các bộ duyệt bằng **generator** hoặc lớp iterator tường minh, sử dụng **stack** và **queue**.
5. Phân tích thời gian tổng, bộ nhớ phụ, trường hợp dừng sớm và chi phí nếu người dùng chuyển kết quả thành list.
6. Định nghĩa hợp đồng khi cây thay đổi trong lúc duyệt, và nhận diện rủi ro bỏ sót, lặp nút hoặc giữ tham chiếu ngoài dự kiến.

## 1. Bài toán: không phải lúc nào cũng cần tạo toàn bộ kết quả

Cho cây nhị phân:

~~~text
             A
           /   \
          B     C
         / \   /
        D   E F
~~~

Một phép duyệt có thể tạo ra dãy:

| Kiểu duyệt | Thứ tự giá trị |
| --- | --- |
| **Preorder (N-L-R)** | A, B, D, E, C, F |
| **Inorder (L-N-R)** | D, B, E, A, F, C |
| **Postorder (L-R-N)** | D, E, B, F, C, A |
| **Level-order (theo tầng)** | A, B, C, D, E, F |

Một cách làm **eager** là duyệt hết cây rồi lưu tất cả giá trị vào danh sách:

~~~python
result = list(preorder_values(root))
~~~

Điều đó hợp lý khi chương trình cần toàn bộ dãy nhiều lần. Nhưng có tình huống chỉ cần phần tử đầu tiên, 10 kết quả đầu tiên, hoặc muốn tìm phần tử thỏa điều kiện rồi dừng. Khi ấy, **bộ duyệt lười** giữ trạng thái đủ để biết phần tử tiếp theo, rồi chỉ tạo/trả phần tử đó khi người gọi yêu cầu.

~~~text
Người gọi                 Bộ duyệt lười
    |                           |
    |---- next() -------------->|
    |<--- A --------------------|
    |                           | giữ trạng thái còn lại
    |---- next() -------------->|
    |<--- B --------------------|
    |                           | giữ trạng thái còn lại
    |---- next() -------------->|
    |<--- D --------------------|
~~~

**Ý chính:** Bộ duyệt không cần lưu toàn bộ dãy đầu ra. Nó cần lưu **những nút chưa thể trả nhưng có thể cần tới trong tương lai**, cùng các biến điều khiển để tiếp tục đúng thứ tự.

## 2. Iterator là một đối tượng có trạng thái

Một **iterator (bộ lặp)** cho phép lấy từng phần tử theo một trình tự. Mỗi lần yêu cầu phần tử tiếp theo:

1. Xem trạng thái hiện tại.
2. Xác định phần tử kế tiếp theo quy tắc duyệt.
3. Cập nhật trạng thái để lần gọi sau tiếp tục ở đúng vị trí.
4. Trả một phần tử.

Khi không còn phần tử nào, iterator báo **kết thúc**.

### 2.1. Trạng thái không chỉ là “nút hiện tại”

Với duyệt cây, chỉ lưu một con trỏ đến nút hiện tại thường không đủ:

- **Preorder:** Cần nhớ các nhánh chưa đi tới; thường giữ một stack nút chờ.
- **Inorder:** Cần nhớ đường đi xuống trái và các nút sẽ quay lại xử lý; giữ stack cùng con trỏ current.
- **Postorder:** Cần biết cây con trái/phải đã xử lý đến đâu; giữ stack và thông tin nút vừa hoàn tất.
- **Level-order:** Cần nhớ các nút ở những tầng tiếp theo theo thứ tự FIFO; giữ queue.

Trạng thái là một **tóm tắt đủ dùng của lịch sử duyệt**. Nó không cần chứa mọi bước đã thực hiện, nhưng phải chứa đủ thông tin để xác định phần tiếp theo mà không bắt đầu lại từ gốc.

### 2.2. Giao thức iterator trong Python

Trong Python, một iterator hỗ trợ:

- **iter(obj)** để lấy iterator.
- **next(iterator)** để lấy phần tử kế tiếp.
- Khi hết, next phát sinh **StopIteration**.

~~~python
it = iter(["A", "B"])

assert next(it) == "A"
assert next(it) == "B"

try:
    next(it)
except StopIteration:
    print("Đã hết phần tử")
~~~

Với iterator tự thân, gọi iter(it) thường trả về chính nó. Iterator là một luồng tiến về phía trước, không tự quay lại đầu sau khi đã tiêu thụ.

### 2.3. Iterator một lần và iterable tạo iterator mới

Phân biệt:

- **Iterable:** Một đối tượng có thể tạo iterator, ví dụ cây có phương thức iter.
- **Iterator:** Đối tượng đang giữ trạng thái duyệt và được tiêu thụ dần.

Một generator Python là iterator. Gọi hàm generator hai lần thường tạo **hai iterator độc lập**:

~~~python
first = preorder_values(root)
second = preorder_values(root)

# first và second có trạng thái riêng.
~~~

Nếu dùng lại chính first sau khi đã tiêu thụ hết, nó không tự chạy lại từ đầu. Muốn duyệt lại, hãy tạo iterator mới từ cây.

## 3. Mô hình cây dùng trong bài

Các ví dụ sử dụng cây nhị phân không có liên kết cha:

~~~python
class Node:
    __slots__ = ("value", "left", "right")

    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right


root = Node(
    "A",
    left=Node("B", Node("D"), Node("E")),
    right=Node("C", Node("F"), None),
)
~~~

Giả định:

1. Cấu trúc là **cây nhị phân**: mỗi nút có tối đa một con trái và một con phải.
2. Cây không có chu trình và mỗi nút (trừ root) có đúng một cha.
3. Các liên kết không thay đổi trong khi một phép duyệt đang chạy, trừ khi API quy định chính sách khác.
4. Iterator trả **giá trị** node.value; nếu hai nút có cùng giá trị, chúng vẫn là hai nút khác nhau và phải được duyệt riêng.

~~~text
             A
           /   \
          B     C
         / \   /
        D   E F
~~~

Các ví dụ sau dùng cùng cây để so sánh thứ tự và trạng thái của bốn bộ duyệt.

## 4. Bộ duyệt preorder: giữ các nút đang chờ trong stack

**Preorder (N-L-R)** xử lý nút hiện tại, cây con trái, rồi cây con phải. Với cây ví dụ, thứ tự là **A, B, D, E, C, F**.

### 4.1. Ý tưởng lặp

Ta dùng stack theo quy tắc LIFO:

1. Đẩy root vào stack.
2. Lấy một nút khỏi stack và trả giá trị của nó.
3. Đẩy **con phải trước**, rồi **con trái sau**.
4. Vì stack LIFO, con trái nằm trên đỉnh và được xử lý trước con phải.

~~~text
Ban đầu:
    stack = [A]            (đỉnh ở bên phải)

Lấy A, đẩy C rồi B:
    stack = [C, B]
    phần tử tiếp theo: B

Lấy B, đẩy E rồi D:
    stack = [C, E, D]
    phần tử tiếp theo: D
~~~

### 4.2. Generator preorder

~~~python
def preorder_values(root):
    if root is None:
        return

    pending = [root]
    while pending:
        node = pending.pop()

        # Đẩy phải trước để trái được pop trước.
        if node.right is not None:
            pending.append(node.right)
        if node.left is not None:
            pending.append(node.left)

        yield node.value
~~~

### 4.3. Trạng thái giữ giữa hai lần lấy

Khi generator tạm dừng ở yield, nó giữ:

- Stack pending: các nút chưa trả theo thứ tự LIFO.
- Vị trí thực thi của generator: sẽ tiếp tục sau yield.
- Các biến cục bộ còn cần dùng ở phần tiếp theo.

Sau khi next trả **A**, stack đã là [C, B]. Lần tiếp theo không cần quay lại root; nó pop B và tiếp tục.

**Bất biến:** Stack chứa các gốc của những nhánh chưa được xử lý; pop một nút rồi đẩy phải trước/trái sau bảo đảm thứ tự N-L-R.

## 5. Bộ duyệt inorder: giữ đường đi trái bằng stack và current

**Inorder (L-N-R)** xử lý cây con trái, nút hiện tại, rồi cây con phải. Với cây ví dụ, thứ tự là **D, B, E, A, F, C**.

### 5.1. Vì sao cần stack?

Khi đi từ root xuống trái, ta chưa thể trả các nút cha vì phải đợi xử lý xong cây con trái. Cần giữ lại đường đi để sau khi tới nút trái nhất, ta có thể **quay lại nút cha**.

Ta dùng:

- **current:** Nút đang tiếp tục đi xuống.
- **pending:** Stack các nút đã đi qua nhưng chưa trả.

### 5.2. Generator inorder

~~~python
def inorder_values(root):
    pending = []
    current = root

    while current is not None or pending:
        # Đẩy toàn bộ đường trái hiện tại vào stack.
        while current is not None:
            pending.append(current)
            current = current.left

        # Nút trên đỉnh là nút trái nhất chưa xử lý.
        current = pending.pop()
        yield current.value

        # Sau khi yield tiếp tục bằng cây con phải.
        current = current.right
~~~

### 5.3. Theo dõi trạng thái

~~~text
Đi từ A xuống B xuống D:
    pending = [A, B, D]
    current = None

Lấy D:
    pending = [A, B]
    trả D

Tiếp tục:
    current = D.right = None
    pop B, trả B
    sau đó current = B.right = E

Đi xuống trái của E (không có):
    pop E, trả E
~~~

Sau khi trả một nút, bộ duyệt chưa nhất thiết xử lý cây con phải của nút đó. Nó giữ current = node.right để lần gọi tiếp theo đi vào nhánh phải rồi tiếp tục đẩy đường trái.

**Bất biến:** Stack chứa đường đi từ root đến các tổ tiên đang chờ; mỗi nút chỉ được pop/trả một lần, và trước khi trả nút, cây con trái của nó đã được xử lý.

## 6. Bộ duyệt postorder: phải nhớ cây con phải đã xong hay chưa

**Postorder (L-R-N)** xử lý cây con trái, cây con phải, rồi nút hiện tại. Với cây ví dụ, thứ tự là **D, E, B, F, C, A**.

Đây là kiểu duyệt dễ sai hơn vì khi một nút nằm trên đỉnh stack, ta cần biết cây con phải đã được xử lý hay chưa.

### 6.1. Một stack và last_visited

Ta giữ:

- **pending:** Các nút đang chờ hoàn tất.
- **current:** Nhánh tiếp tục đi xuống.
- **last_visited:** Nút vừa hoàn tất gần nhất.

Nếu nút trên đỉnh có con phải và con phải chưa phải nút vừa hoàn tất, ta đi vào con phải. Ngược lại, ta có thể pop và trả nút cha.

~~~python
def postorder_values(root):
    pending = []
    current = root
    last_visited = None

    while current is not None or pending:
        if current is not None:
            pending.append(current)
            current = current.left
        else:
            node = pending[-1]

            if (node.right is not None
                    and last_visited is not node.right):
                current = node.right
            else:
                node = pending.pop()
                last_visited = node
                yield node.value
~~~

### 6.2. Vì sao so sánh bằng danh tính nút?

Hai nút khác nhau có thể có cùng giá trị. Điều cần biết là **đúng đối tượng con phải ấy** đã hoàn tất chưa, vì vậy dùng phép so sánh danh tính:

~~~python
last_visited is node.right
~~~

Không dùng giá trị của hai nút để thay thế kiểm tra danh tính.

### 6.3. Bất biến của postorder

Khi một nút được trả:

- Cây con trái của nó đã được duyệt xong.
- Nếu có cây con phải, cây con phải cũng đã được duyệt xong.
- Chính nút đó bị lấy khỏi stack và trở thành last_visited.

Do đó, thứ tự L-R-N được duy trì mà không cần lưu toàn bộ kết quả.

**Lựa chọn khác:** Dùng hai stack để tạo thứ tự đảo rồi đảo kết quả, nhưng cách đó thường cần O(n) bộ nhớ phụ và không tiện trả lười nếu phải xây toàn bộ cấu trúc kết quả trước khi xuất.

## 7. Bộ duyệt level-order: giữ các nút theo FIFO trong queue

**Level-order traversal** xử lý các nút theo từng tầng, từ trái sang phải trong mỗi tầng. Nó dùng queue:

1. Enqueue root.
2. Dequeue nút đầu và trả giá trị.
3. Enqueue con trái rồi con phải nếu tồn tại.
4. Lặp đến khi queue rỗng.

~~~python
from collections import deque


def levelorder_values(root):
    if root is None:
        return

    pending = deque([root])
    while pending:
        node = pending.popleft()

        if node.left is not None:
            pending.append(node.left)
        if node.right is not None:
            pending.append(node.right)

        yield node.value
~~~

### Theo dõi trạng thái

~~~text
Khởi đầu: queue = [A]

Lấy A, thêm B rồi C:
    queue = [B, C]
    trả A

Lấy B, thêm D rồi E:
    queue = [C, D, E]
    trả B

Lấy C, thêm F:
    queue = [D, E, F]
    trả C
~~~

**Bất biến:** Queue chứa các nút đã được phát hiện nhưng chưa trả, theo thứ tự tầng và thứ tự trái-phải. Vì queue FIFO, mọi nút ở tầng gần được lấy trước các nút ở tầng xa hơn.

## 8. Bảng tổng hợp bốn bộ duyệt

| Kiểu duyệt | Cấu trúc trạng thái | Thứ tự con | Dãy với cây ví dụ |
| --- | --- | --- | --- |
| **Preorder** | Stack nút chờ | Nút, trái, phải | A, B, D, E, C, F |
| **Inorder** | Stack đường trái + current | Trái, nút, phải | D, B, E, A, F, C |
| **Postorder** | Stack + current + last_visited | Trái, phải, nút | D, E, B, F, C, A |
| **Level-order** | Queue nút chờ | Theo tầng, trái trước phải | A, B, C, D, E, F |

Điểm khác nhau không nằm ở yield — cả bốn đều có thể dùng yield — mà ở **cấu trúc trạng thái đủ để xác định phần tử tiếp theo**.

## 9. Generator và lớp iterator tường minh

### 9.1. Generator là cách viết gọn một iterator có trạng thái

Khi Python gọi một hàm có yield, hàm trả về một generator. Phần thân hàm chưa chạy hết ngay; nó tiếp tục tới yield, trả một giá trị và tạm dừng.

~~~python
def values():
    print("bắt đầu")
    yield 10
    print("tiếp tục")
    yield 20


it = values()       # Chưa in "bắt đầu".
assert next(it) == 10
# Lúc này mới in "bắt đầu".
assert next(it) == 20
# Lần next thứ hai in "tiếp tục".
~~~

Generator tự giữ **biến cục bộ, vị trí thực thi và stack/queue** trong frame của nó giữa những lần next. Người viết không cần tự tạo một biến program counter.

### 9.2. Cài lớp preorder iterator tường minh

Để nhìn rõ trạng thái, có thể cài iterator bằng class:

~~~python
class PreorderIterator:
    def __init__(self, root):
        self._pending = [] if root is None else [root]

    def __iter__(self):
        return self

    def __next__(self):
        if not self._pending:
            raise StopIteration

        node = self._pending.pop()
        if node.right is not None:
            self._pending.append(node.right)
        if node.left is not None:
            self._pending.append(node.left)
        return node.value
~~~

Sử dụng:

~~~python
it = PreorderIterator(root)
assert iter(it) is it
assert next(it) == "A"
assert next(it) == "B"
assert next(it) == "D"
~~~

Khi stack rỗng, __next__ phát sinh **StopIteration**. Đây là tín hiệu kết thúc chuẩn của iterator Python, không phải lỗi ứng dụng trong vòng for.

### 9.3. Hai iterator độc lập

~~~python
left_reader = PreorderIterator(root)
right_reader = PreorderIterator(root)

assert next(left_reader) == "A"
assert next(left_reader) == "B"
assert next(right_reader) == "A"
~~~

Mỗi iterator có stack riêng. Cả hai cùng đọc một cây, nhưng tiến độ không ảnh hưởng nhau nếu cây không bị sửa.

**Lưu ý:** Hai iterator độc lập về trạng thái duyệt, không phải hai bản sao của cây. Chúng vẫn tham chiếu đến các đối tượng nút chung.

## 10. Bộ duyệt lười có thực sự dùng ít bộ nhớ hơn?

Gọi:

- **n:** Số nút của cây.
- **h:** Chiều cao cây, tính theo số nút trên đường dài nhất từ root tới lá.
- **w:** Chiều rộng lớn nhất của cây, tức số nút lớn nhất trên một tầng.

Với các bộ duyệt lặp ở trên:

| Kiểu duyệt | Thời gian toàn bộ | Trạng thái phụ tối đa | Lý do |
| --- | --- | --- | --- |
| **Preorder** | O(n) | O(h) | Stack chứa các nhánh còn chờ |
| **Inorder** | O(n) | O(h) | Stack chứa đường đi và tổ tiên chưa trả |
| **Postorder một stack** | O(n) | O(h) | Stack và last_visited |
| **Level-order** | O(n) | O(w) | Queue chứa một phần các nút ở những tầng kế tiếp |

Mỗi nút được đưa vào và lấy khỏi stack/queue một số lần hằng số, nên **tổng thời gian duyệt là O(n)**. Với inorder và postorder, một lần next có thể phải đi qua một đoạn đường dài O(h), nhưng cộng trên toàn bộ lần lấy phần tử, mỗi liên kết/nút chỉ được xử lý một số lần hằng số; chi phí **trung bình phân bổ trên mỗi phần tử** là O(1).

### 10.1. Cây cân bằng và cây lệch có bộ nhớ khác nhau

Với cây cân bằng, chiều cao thường là **O(log n)**:

~~~text
             A
           /   \
          B     C
         / \   / \
        D   E F   G
~~~

Stack DFS có thể chỉ cần O(log n) nút. Với cây lệch:

~~~text
A
 \
  B
   \
    C
     \
      D
       \
        E
~~~

Chiều cao là O(n), nên stack DFS có thể tăng lên O(n). **O(h) không đồng nghĩa luôn O(log n)**; nó phụ thuộc hình dạng cây.

Với level-order, queue lớn nhất phụ thuộc **w**, không phụ thuộc trực tiếp vào chiều cao. Cây gần đầy có một tầng rất rộng, nên queue có thể giữ O(n) nút cùng lúc.

### 10.2. Bộ duyệt lười không lưu toàn bộ đầu ra

So sánh:

~~~python
all_values = list(inorder_values(root))
~~~

và:

~~~python
for value in inorder_values(root):
    process(value)
~~~

Ở cách đầu, danh sách kết quả cần **O(n)** bộ nhớ ngoài trạng thái traversal. Ở cách sau, nếu process không tự tích lũy mọi giá trị, bộ duyệt chỉ cần trạng thái phụ O(h) hoặc O(w).

**Lazy không có nghĩa là O(1) bộ nhớ.** Nó có nghĩa là không bắt buộc tạo và giữ toàn bộ dãy kết quả trước khi người dùng tiêu thụ.

## 11. Dừng sớm: chỉ duyệt phần thực sự cần

Một lợi ích rõ của lazy traversal là người gọi có thể dừng ngay khi đủ kết quả.

### 11.1. Lấy k phần tử đầu

~~~python
from itertools import islice

first_three = list(islice(preorder_values(root), 3))
assert first_three == ["A", "B", "D"]
~~~

Nếu chỉ cần ba phần tử đầu, preorder không cần xử lý các nhánh sau D. Đây có thể là tiết kiệm đáng kể trên cây lớn.

### 11.2. Tìm giá trị đầu tiên thỏa điều kiện

~~~python
def find_first(root, predicate):
    for value in inorder_values(root):
        if predicate(value):
            return value
    return None
~~~

Hàm dừng ngay khi tìm được giá trị thỏa điều kiện. Nếu không tìm thấy, nó phải tiêu thụ hết iterator.

Trong ứng dụng mà **None là giá trị nút hợp lệ**, kết quả None không phân biệt được “tìm thấy nút có giá trị None” với “không tìm thấy”. Khi đó nên trả **(found, value)**, một đối tượng kết quả, hoặc chính nút thay vì chỉ trả value.

### 11.3. Kiểm tra một điều kiện mà không tạo danh sách

~~~python
has_negative = any(
    value < 0 for value in preorder_values(root)
)
~~~

Hàm **any** dừng ở phần tử đầu tiên làm điều kiện đúng. Tương tự, **all** dừng ở phần tử đầu tiên làm điều kiện sai.

### 11.4. Dừng sớm không có nghĩa trạng thái tự quay lại đầu

Khi một iterator đã trả ba phần tử, nó đang ở trạng thái thứ tư. Nếu giữ biến iterator và tiếp tục dùng, lần tiếp theo sẽ tiếp tục từ đó:

~~~python
it = preorder_values(root)

assert next(it) == "A"
assert next(it) == "B"

remaining = list(it)
assert remaining == ["D", "E", "C", "F"]
~~~

Muốn bắt đầu lại, gọi **preorder_values(root)** để tạo generator mới.

## 12. Trạng thái iterator là gì ở thời điểm tạm dừng?

Để thiết kế bộ duyệt lười, hãy trả lời bốn câu hỏi:

1. **Đã trả nút nào?** Nút đó không được trả lại lần thứ hai.
2. **Nút nào đã phát hiện nhưng chưa trả?** Chúng phải được giữ trong stack hoặc queue.
3. **Cây con nào còn phải xử lý?** Có thể được biểu diễn bằng các liên kết chưa đi qua hoặc biến trạng thái.
4. **Lần tiếp theo bắt đầu ở đâu?** Cần giữ con trỏ hiện tại, stack, queue hoặc trạng thái con đã hoàn tất.

| Bộ duyệt | Trạng thái tối thiểu tiêu biểu | Điều cần biết khi resume |
| --- | --- | --- |
| Preorder | Stack nút chờ | Nhánh nào cần xử lý tiếp, trái hay phải |
| Inorder | Stack tổ tiên + current | Đi xuống trái tiếp hay quay lại nút trên stack |
| Postorder | Stack + current + last_visited | Con phải đã hoàn tất chưa |
| Level-order | Queue nút chờ | Nút nào ở đầu tầng cần xử lý tiếp |

Một iterator đúng không cần lưu lại **toàn bộ lịch sử**, chỉ cần đủ thông tin để không vi phạm thứ tự và không lặp/bỏ nút.

### 12.1. Tại sao giá trị không thay thế được danh tính nút?

~~~text
        root("A")
        /      \
   node("X")  node("X")
~~~

Hai nút con có cùng value nhưng là hai đối tượng riêng. Nếu bộ duyệt dùng tập giá trị đã thấy để quyết định bỏ qua nút lặp, nó sẽ bỏ sót một nút hợp lệ.

Trong cây chuẩn, mỗi nút chỉ có một đường đi từ root, nên không cần visited set. Nếu cấu trúc thực tế là **DAG có nút dùng chung** hoặc đồ thị có chu trình, phải xác định muốn duyệt theo **đường đi** hay mỗi **đối tượng nút một lần**; khi cần mỗi nút một lần, dùng visited theo danh tính nút.

## 13. Cây có thay đổi trong khi iterator đang chạy không?

Các bộ duyệt ở trên giả định **các liên kết left/right ổn định trong suốt lượt duyệt**. Nếu sửa cây giữa hai lần next, hành vi có thể thay đổi theo thời điểm sửa và theo trạng thái đã giữ.

### 13.1. Thay đổi có thể khiến bỏ sót hoặc duyệt thêm nút

Ví dụ preorder đẩy con phải và con trái vào stack **trước khi yield nút hiện tại**. Nếu người dùng sửa con của một nút sau khi nó đã được xử lý, các tham chiếu cũ đã nằm trong stack có thể vẫn được duyệt. Nếu sửa con của một nút chưa được xử lý, bộ duyệt có thể nhìn thấy liên kết mới khi tới nút đó.

Với inorder, iterator có thể đang giữ một nút trong stack và sẽ đọc **right** sau khi yield nút ấy. Thay đổi right trong khoảng tạm dừng có thể ảnh hưởng nhánh được đi vào khi resume.

Do đó, không có một kết quả “tự động đúng” cho mọi phép sửa cây trong lúc duyệt.

### 13.2. Ba chính sách API thường gặp

**Không cho sửa trong lúc duyệt:** Ghi rõ cây phải ổn định cho tới khi iterator kết thúc. Đây là hợp đồng đơn giản nhất cho ví dụ học tập.

**Fail-fast:** Cây giữ một bộ đếm version/modification count. Iterator ghi nhận version khi tạo; mỗi lần next kiểm tra version hiện tại. Nếu cây đã bị sửa, phát sinh lỗi như ConcurrentModificationError tùy API. Cách này phát hiện thay đổi, nhưng không tự khôi phục iterator.

**Snapshot:** Tạo một bản chụp cấu trúc trước khi duyệt. Iterator đi trên snapshot nên không bị ảnh hưởng bởi thay đổi ở cây gốc; đổi lại, việc sao chép có thể tốn **O(n)** bộ nhớ và thời gian.

Không nên tuyên bố iterator là **snapshot** hoặc **fail-fast** nếu mã không thực hiện cơ chế tương ứng.

### 13.3. Sửa value và sửa liên kết là hai loại thay đổi

Nếu iterator trả **tham chiếu Node**, người dùng có thể quan sát value mới ở nút đã được giữ. Nếu iterator trả **giá trị đã đọc tại thời điểm yield**, giá trị đã trả không tự thay đổi sau đó.

Sửa liên kết left/right có thể thay đổi **tập nút còn có thể tới được**. Sửa payload chỉ thay dữ liệu của nút. API cần phân biệt nếu ứng dụng dựa vào snapshot hoặc fail-fast.

## 14. Dừng, đóng và vòng đời của generator

Một generator bị tạm dừng có thể giữ tham chiếu đến:

- Stack hoặc queue các nút còn chờ.
- Nút hiện tại, nút vừa duyệt và các biến cục bộ khác.
- Các đối tượng mà biến cục bộ tham chiếu tới.

Nếu cây rất lớn và người gọi giữ generator dù không dùng nữa, các tham chiếu trong frame có thể khiến một phần cây vẫn còn được giữ sống.

### 14.1. Đóng generator rõ ràng

Python generator có phương thức **close()**. Gọi close làm generator nhận GeneratorExit tại điểm tạm dừng và kết thúc; frame có thể giải phóng các biến cục bộ mà nó giữ khi kết thúc.

~~~python
it = preorder_values(root)
first = next(it)

# Không cần duyệt tiếp:
it.close()
~~~

Nếu generator đang dùng tài nguyên bên ngoài như file hoặc cursor, nên quản lý bằng **try/finally** hoặc context manager để đóng tài nguyên khi kết thúc, bị lỗi hay bị đóng sớm.

### 14.2. Không phải mọi iterator đều cần close

Iterator thuần chỉ giữ stack/queue trong RAM thường không cần đóng để bảo đảm kết quả. close hữu ích khi muốn kết thúc generator đang tạm dừng và giải phóng sớm các tham chiếu/tài nguyên mà nó sở hữu.

Không nên nhầm **StopIteration** với **GeneratorExit**:

- StopIteration báo iterator đã hết phần tử.
- GeneratorExit được dùng khi generator bị đóng.

## 15. Lỗi thường gặp khi thiết kế bộ duyệt lười

1. **Chỉ lưu nút vừa trả:** Không đủ để nhớ các nhánh còn chờ; lần next sau có thể phải quay lại gốc hoặc bỏ sót nút.
2. **Đẩy con trái trước trong preorder stack:** Do LIFO, con phải sẽ bị lấy trước, làm sai N-L-R.
3. **Quên gán current sang cây con phải trong inorder:** Sau khi trả nút, bộ duyệt có thể bỏ qua toàn bộ nhánh phải.
4. **Dùng giá trị để so sánh last_visited:** Hai nút có thể trùng value; cần so sánh danh tính.
5. **Trả nút cha trong postorder quá sớm:** Phải xử lý cả con trái và con phải trước.
6. **Dùng stack cho level-order:** Stack đổi thứ tự FIFO thành LIFO, làm thuật toán không còn duyệt theo tầng.
7. **Tạo list kết quả ngay từ đầu:** Mất lợi ích dừng sớm và tăng bộ nhớ lên O(n).
8. **Cho rằng lazy luôn dùng O(1) bộ nhớ:** Stack có thể O(h), queue có thể O(w).
9. **Dùng lại generator đã tiêu thụ:** Generator không tự quay lại đầu; phải tạo iterator mới.
10. **Giả định hai iterator chia sẻ tiến độ:** Hai generator được tạo riêng có trạng thái riêng, dù cùng tham chiếu một cây.
11. **Sửa cây mà không có hợp đồng:** Có thể duyệt thiếu, lặp hoặc đi vào nhánh mới không dự kiến.
12. **Nhầm cây với đồ thị:** Nếu có chu trình, duyệt không có visited có thể lặp vô hạn.
13. **Giữ iterator không dùng trong thời gian dài:** Frame của generator có thể tiếp tục giữ các nút đang chờ.
14. **Bắt StopIteration bên trong vòng for để báo lỗi:** Vòng for đã tự xử lý tín hiệu kết thúc; chỉ cần bắt khi gọi next thủ công.

## 16. Kiểm thử bộ duyệt trên các hình dạng cây

Một bộ duyệt đúng cần được kiểm tra trên nhiều hình dạng, không chỉ cây cân bằng trong ví dụ.

### 16.1. Cây rỗng

~~~python
assert list(preorder_values(None)) == []
assert list(inorder_values(None)) == []
assert list(postorder_values(None)) == []
assert list(levelorder_values(None)) == []
~~~

### 16.2. Cây một nút

~~~python
single = Node("only")

assert list(preorder_values(single)) == ["only"]
assert list(inorder_values(single)) == ["only"]
assert list(postorder_values(single)) == ["only"]
assert list(levelorder_values(single)) == ["only"]
~~~

### 16.3. Chỉ có con trái hoặc chỉ có con phải

~~~python
left_chain = Node("A", Node("B", Node("C")))
right_chain = Node("A", None, Node("B", None, Node("C")))

assert list(preorder_values(left_chain)) == ["A", "B", "C"]
assert list(inorder_values(left_chain)) == ["C", "B", "A"]
assert list(postorder_values(left_chain)) == ["C", "B", "A"]

assert list(preorder_values(right_chain)) == ["A", "B", "C"]
assert list(inorder_values(right_chain)) == ["A", "B", "C"]
assert list(postorder_values(right_chain)) == ["C", "B", "A"]
~~~

Với cây lệch, h = n; đây cũng là ca kiểm tra bộ duyệt lặp không phụ thuộc giới hạn đệ quy của Python.

### 16.4. Giá trị trùng nhưng nút khác nhau

~~~python
duplicates = Node("X", Node("X"), Node("X"))

assert list(preorder_values(duplicates)) == ["X", "X", "X"]
assert list(postorder_values(duplicates)) == ["X", "X", "X"]
~~~

Nếu một bộ duyệt bỏ qua nút chỉ vì value đã xuất hiện, nó không còn là traversal của cây.

### 16.5. Kiểm tra iterator hết và trạng thái độc lập

~~~python
it = iter(preorder_values(single))
assert next(it) == "only"

try:
    next(it)
except StopIteration:
    pass
else:
    raise AssertionError("iterator should be exhausted")

again = iter(preorder_values(single))
assert next(again) == "only"
~~~

Lần duyệt mới tạo iterator mới; iterator cũ vẫn đã hết.

## 17. Chọn bộ duyệt và cấu trúc trạng thái theo nhu cầu

| Nhu cầu | Bộ duyệt/cấu trúc phù hợp | Trạng thái cần giữ |
| --- | --- | --- |
| Xử lý nút trước các cây con | Preorder | Stack nút chờ |
| Cây tìm kiếm nhị phân, lấy khóa tăng dần khi comparator phù hợp | Inorder | Stack đường trái + current |
| Xử lý cây con trước nút cha | Postorder | Stack + current + last_visited |
| Xử lý theo tầng, tìm khoảng cách theo số cạnh | Level-order/BFS | Queue FIFO |
| Chỉ cần vài kết quả đầu | Bất kỳ iterator phù hợp + dừng sớm | Trạng thái traversal tại điểm dừng |
| Cần nhiều lần duyệt độc lập | Tạo iterator mới cho mỗi lượt | Một trạng thái riêng mỗi iterator |
| Cần snapshot bất biến trong lúc cây thay đổi | Iterator trên bản chụp | Snapshot và trạng thái duyệt |

### Ví dụ: inorder trên cây tìm kiếm nhị phân

Với **binary search tree (BST)** có quy tắc khóa trái nhỏ hơn nút và khóa phải lớn hơn nút theo comparator, inorder trả khóa theo thứ tự tăng dần:

~~~text
          8
        /   \
       3     10
      / \      \
     1   6      14

Inorder: 1, 3, 6, 8, 10, 14
~~~

Điều này dựa vào **bất biến BST**, không phải tính chất chung của mọi cây nhị phân. Với cây không có thứ tự khóa, inorder chỉ là một quy ước duyệt L-N-R.

## 18. Tự kiểm tra

**Câu 1.** Bộ duyệt lười khác cách duyệt eager tạo list ở điểm nào?

**Câu 2.** Một iterator cần giữ thông tin gì để lần lấy phần tử tiếp theo không phải bắt đầu lại từ root?

**Câu 3.** Với preorder dùng stack, tại sao phải đẩy con phải trước rồi con trái?

**Câu 4.** Inorder cần cả stack và current để giải quyết hai việc nào?

**Câu 5.** Postorder dùng biến last_visited để phân biệt tình huống nào?

**Câu 6.** Vì sao so sánh last_visited.value với node.right.value có thể làm sai?

**Câu 7.** Level-order dùng queue hay stack? Vì sao?

**Câu 8.** Nêu độ phức tạp thời gian tổng và bộ nhớ phụ của inorder trên cây có n nút, chiều cao h.

**Câu 9.** Với cây cân bằng, h thường là bao nhiêu theo n? Với cây lệch, h có thể là bao nhiêu?

**Câu 10.** Vì sao chuyển generator thành list làm mất lợi ích bộ nhớ của lazy traversal?

**Câu 11.** Nếu chỉ cần ba giá trị đầu của preorder, công cụ Python nào có thể giới hạn số phần tử tiêu thụ?

**Câu 12.** Hai lần gọi hàm generator tạo hai generator có dùng chung tiến độ không?

**Câu 13.** Nếu thay đổi liên kết right của một nút trong khi inorder generator đang tạm dừng sau khi yield nút đó, lần next sau có thể bị ảnh hưởng không?

**Câu 14.** Iterator trên cây có chu trình nhưng không có visited set có thể gặp vấn đề gì?

**Câu 15.** Khi nào nên chọn fail-fast, khi nào nên chọn snapshot?

**Câu 16.** Một generator không còn được sử dụng nhưng vẫn được giữ trong biến có thể giữ tham chiếu nào?

**Câu 17.** Tại sao hai nút có cùng value vẫn phải được trả thành hai phần tử?

**Câu 18.** Inorder của mọi cây nhị phân có luôn tạo dãy tăng dần không?

<details>
<summary>Gợi ý đáp án</summary>

1. Lazy tạo/trả từng phần tử khi được yêu cầu; eager thường tạo và giữ toàn bộ dãy trước khi người dùng xử lý.
2. Các nút đã phát hiện nhưng chưa trả, vị trí hiện tại và thông tin cây con/nhánh còn phải xử lý.
3. Stack LIFO; đẩy phải trước khiến trái nằm trên đỉnh và được lấy trước.
4. Stack giữ tổ tiên cần quay lại; current cho biết nhánh đang đi xuống hoặc cây con phải tiếp theo.
5. Biết cây con phải của nút trên đỉnh đã được xử lý hay chưa trước khi trả nút cha.
6. Hai nút khác nhau có thể có cùng value; cần so sánh danh tính đối tượng bằng is.
7. Queue FIFO để xử lý các nút theo tầng; stack sẽ đi sâu theo nhánh.
8. **O(n)** thời gian tổng, **O(h)** bộ nhớ phụ.
9. Cây cân bằng thường h = O(log n); cây lệch có thể h = O(n).
10. List giữ thêm n giá trị đầu ra, cần O(n) bộ nhớ ngoài trạng thái iterator.
11. **itertools.islice(iterator, 3)**.
12. Không. Mỗi generator mới có frame và trạng thái riêng.
13. Có. Generator sẽ đọc liên kết right khi tiếp tục sau yield, nên có thể đi vào nhánh mới hoặc bỏ qua nhánh cũ.
14. Có thể duyệt lặp vô hạn hoặc thăm lại nút; cần visited theo danh tính nếu cấu trúc thực sự là graph.
15. Fail-fast khi muốn phát hiện sửa đổi và từ chối tiếp tục; snapshot khi cần kết quả dựa trên trạng thái cây tại một thời điểm, chấp nhận chi phí sao chép.
16. Stack/queue các nút đang chờ, current, last_visited và các tham chiếu cục bộ trong frame.
17. Traversal duyệt **nút**, không duyệt tập giá trị duy nhất; hai đối tượng nút là hai vị trí khác nhau trong cây.
18. Không. Chỉ BST với bất biến khóa phù hợp mới cho inorder theo thứ tự khóa.

</details>

## Ghi nhớ

**Bộ duyệt lười** không tạo toàn bộ dãy kết quả trước; nó giữ trạng thái để trả từng nút khi người gọi yêu cầu. **Preorder** thường giữ stack các nhánh chờ, **inorder** giữ stack đường trái cùng con trỏ current, **postorder** cần biết cây con phải đã hoàn tất qua last_visited, còn **level-order** giữ queue FIFO.

Mỗi nút chỉ được xử lý một số lần hằng số, nên thời gian toàn bộ là **O(n)**. Bộ nhớ traversal thường **O(h)** cho các kiểu DFS và **O(w)** cho level-order; chuyển sang list vẫn cần **O(n)** bộ nhớ cho đầu ra. Hãy xác định rõ hợp đồng khi cây thay đổi, phân biệt danh tính nút với giá trị, và tạo iterator mới khi cần một lượt duyệt độc lập.
