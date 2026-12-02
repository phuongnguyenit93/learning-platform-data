# Duyệt theo tầng bằng hàng đợi

Một cây lưu cấu trúc thư mục, sơ đồ phân quyền hoặc các mục của bài học theo quan hệ cha–con. Khi cần xem **nút gốc trước, sau đó tất cả nút ở độ sâu 1, rồi độ sâu 2, ...**, cách duyệt tự nhiên là **duyệt theo tầng (level-order traversal)**. Kỹ thuật thường dùng là **tìm kiếm theo chiều rộng (Breadth-First Search — BFS)** với **hàng đợi FIFO**: nút nào được đưa vào trước thì được lấy ra trước.

Khác với duyệt sâu như preorder, inorder hoặc postorder, duyệt theo tầng ưu tiên **độ sâu nhỏ trước độ sâu lớn**. Nhờ đó, nó thuận lợi để tính chiều cao, thống kê số nút mỗi tầng, tìm lá gần gốc nhất, xử lý cấu trúc giao diện theo từng mức hoặc biến đổi cây mà vẫn giữ được ranh giới giữa các tầng.

Bài thuộc chương **Duyệt và biến đổi cây** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng cấu trúc dữ liệu qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, đồng thời xem xét bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Trọng tâm bài này là **cách duyệt cây từ gốc xuống dưới bằng hàng đợi**, chứng minh tính đúng đắn, phân tích chi phí và khai thác kết quả theo tầng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **duyệt theo tầng**, **duyệt sâu (DFS)** và các thứ tự preorder/inorder/postorder.
2. Mô phỏng từng bước một hàng đợi FIFO trong khi duyệt cây nhị phân.
3. Cài đặt `level_order(root)` trong Python bằng `collections.deque`.
4. Dùng `level_size = len(queue)` để phân chia kết quả thành các tầng mà không cần lưu trường `depth` trong mỗi nút.
5. Phát biểu bất biến: queue chứa **các nút đã phát hiện nhưng chưa xử lý**, theo thứ tự tầng từ nông đến sâu.
6. Chứng minh duyệt một cây có n nút tốn **O(n) thời gian** và tối đa **O(W) bộ nhớ phụ**, với W là độ rộng lớn nhất của một tầng (bỏ qua bộ nhớ kết quả).
7. Xử lý cây rỗng, cây một nút, cây lệch và cây có nhiều nút trùng giá trị.
8. Vận dụng duyệt theo tầng để tính chiều cao, đếm nút mỗi tầng, tìm lá gần gốc nhất và thực hiện một phép biến đổi cây đơn giản.
9. Nhận diện khi nào cấu trúc không còn là cây hợp lệ và cần đánh dấu nút đã thăm như BFS trên đồ thị.

## 2. “Tầng” và “độ sâu” trong cây

### 2.1. Mô hình cây có gốc

Một **cây có gốc (rooted tree)** hữu hạn có một nút gốc. Ngoại trừ gốc, mỗi nút có **đúng một cha**; từ gốc có một đường duy nhất tới mỗi nút. Cây không có chu trình và không có một nút con được hai cha dùng chung trong mô hình cây thông thường.

Với **cây nhị phân**, một nút có tối đa hai liên kết con được gọi là `left` và `right`. Một liên kết không có con được biểu diễn bằng `None` trong ví dụ Python.

Xét cây:

~~~text
                 A
               /   \
              B     C
             / \     \
            D   E     F
               /
              G
~~~

Định nghĩa:

- **Độ sâu (depth)** của gốc A là **0**, bằng số cạnh trên đường từ gốc tới nút.
- Mỗi con trực tiếp của một nút ở độ sâu d có độ sâu **d + 1**.
- **Tầng 0**: A.
- **Tầng 1**: B, C.
- **Tầng 2**: D, E, F.
- **Tầng 3**: G.

Vậy dãy thứ tự duyệt theo tầng, với quy ước **con trái trước con phải**, là:

~~~text
A, B, C, D, E, F, G
~~~

Nếu cần kết quả nhóm theo tầng:

~~~python
[
    ["A"],
    ["B", "C"],
    ["D", "E", "F"],
    ["G"],
]
~~~

Trong tài liệu này, **depth** đếm **cạnh** từ gốc; còn khi nói **số tầng** hoặc **chiều cao tính theo số nút trên đường dài nhất**, cây trên có 4 tầng. Có hai quy ước chiều cao phổ biến (đếm cạnh hoặc đếm nút), nên phải ghi rõ đơn vị ở mỗi hàm.

### 2.2. Duyệt theo tầng không phải duyệt theo giá trị

Một cây có các giá trị `[9,2,8,1]` không bắt buộc được xuất theo thứ tự số học. BFS chỉ quan tâm **vị trí trong cấu trúc cây**:

~~~text
       9
      / \
     2   8
    /
   1

Level-order: [9, 2, 8, 1]
Không phải [1, 2, 8, 9].
~~~

Nó cũng không phải kết quả của một heap sort hoặc một bộ duyệt tự sắp xếp. Nếu cây là **binary search tree (BST)**, duyệt theo tầng vẫn lấy gốc trước; duyệt inorder mới thường cho thứ tự khóa không giảm đối với BST hợp lệ.

### 2.3. Thứ tự trong cùng một tầng

Thứ tự **giữa các tầng** được quyết định bởi độ sâu; thứ tự **trong cùng tầng** phụ thuộc quy ước thêm con. Với cây nhị phân ở trên:

- Thêm **left rồi right** → `["B","C"]` và `["D","E","F"]`.
- Thêm **right rồi left** → nhận một thứ tự khác trong cùng tầng, phản ánh thứ tự con đang chọn.

Nói “duyệt theo tầng” chưa đủ để xác định thứ tự duy nhất nếu cây cho phép các con không có thứ tự. Trong cây nhị phân, thứ tự left-to-right là quy ước thường được yêu cầu và cần được giữ nhất quán.

## 3. Tại sao hàng đợi FIFO tạo ra thứ tự theo tầng?

### 3.1. Hai thao tác chủ chốt

**Queue** là kiểu dữ liệu trừu tượng FIFO (*First In, First Out*): vào trước, ra trước. Hai thao tác chính là:

- `enqueue(node)`: thêm một nút vào **cuối hàng đợi**.
- `dequeue()`: lấy nút ở **đầu hàng đợi** ra để xử lý.

Trong Python, `collections.deque` cho phép:

~~~python
from collections import deque

q = deque()
q.append("A")       # enqueue ở bên phải
q.append("B")
assert q.popleft() == "A"  # dequeue ở bên trái
assert q.popleft() == "B"
~~~

Đối với cây, quy tắc rất đơn giản:

1. Enqueue nút gốc.
2. Dequeue nút ở đầu và xử lý nó.
3. Enqueue những nút con hợp lệ của nút vừa xử lý theo thứ tự đã chọn.
4. Lặp cho đến khi queue rỗng.

~~~text
Bước xử lý một nút u:

queue trước: [u, ..., các nút đang chờ]
dequeue u
xử lý u
enqueue u.left nếu tồn tại
enqueue u.right nếu tồn tại

queue sau:  [..., u.left, u.right]
           (các con mới ở CUỐI)
~~~

Các nút đã nằm trong hàng đợi được xử lý **trước** những nút con vừa thêm. Vì vậy, không thể “nhảy xuống” tầng kế tiếp khi những nút đã được phát hiện ở tầng hiện tại còn chờ.

### 3.2. Điều gì xảy ra nếu thay queue bằng stack?

**Stack** dùng quy tắc LIFO: vào sau, ra trước. Nếu đẩy các con vào stack, một con mới có thể được xử lý **ngay trước** những nút cùng tầng đang chờ. Đó là hướng tiếp cận của **DFS**, không bảo đảm thứ tự theo tầng.

~~~text
Cây:
       A
      / \
     B   C
    /
   D

BFS left-first (queue): A, B, C, D

DFS preorder left-first: A, B, D, C
~~~

Cả hai đều có thể thăm tất cả nút, nhưng **thứ tự xử lý** khác nhau. Chọn queue hay stack vì vậy là chọn **ngữ nghĩa thao tác**, không chỉ chọn một thư viện container.

## 4. Thuật toán BFS theo tầng trên cây nhị phân

### 4.1. Giả mã

~~~text
LEVEL_ORDER(root):
    nếu root là null:
        trả []

    queue = FIFO chứa root
    result = []

    trong khi queue không rỗng:
        node = lấy đầu queue
        thêm node.value vào result

        nếu node.left tồn tại:
            thêm node.left vào cuối queue
        nếu node.right tồn tại:
            thêm node.right vào cuối queue

    trả result
~~~

Ở dạng cơ bản này, ta **không cần** biến `visited`, vì đầu vào được giả định là **cây đúng nghĩa**: mỗi nút trừ gốc có đúng một cha, không có vòng, không có nút dùng chung. Mỗi nút được phát hiện đúng một lần qua liên kết từ cha nó.

### 4.2. Cài đặt Python hoàn chỉnh

Dùng lớp nút đơn giản, `dataclass` và `deque`. Ví dụ chạy với Python 3.10 trở lên:

~~~python
from collections import deque
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class TreeNode:
    value: str
    left: "TreeNode | None" = None
    right: "TreeNode | None" = None


def level_order(root):
    """Trả các giá trị theo thứ tự tầng, từ trái sang phải."""
    if root is None:
        return []

    queue = deque([root])
    result = []

    while queue:
        node = queue.popleft()
        result.append(node.value)

        if node.left is not None:
            queue.append(node.left)

        if node.right is not None:
            queue.append(node.right)

    return result


#          A
#        /   \
#       B     C
#      / \     \
#     D   E     F
#        /
#       G
root = TreeNode(
    "A",
    left=TreeNode(
        "B",
        left=TreeNode("D"),
        right=TreeNode("E", left=TreeNode("G")),
    ),
    right=TreeNode("C", right=TreeNode("F")),
)

assert level_order(root) == ["A", "B", "C", "D", "E", "F", "G"]
assert level_order(None) == []
assert level_order(TreeNode("X")) == ["X"]
~~~

Các điểm cần ghi nhớ:

- Hàng đợi chứa **tham chiếu tới nút**, không chỉ chứa `value`; cần tham chiếu để đọc được `left` và `right`.
- `while queue` kết thúc khi **không còn nút đã phát hiện mà chưa xử lý**.
- Mỗi nút chỉ được thêm khi đọc liên kết con hợp lệ.
- `node.left is not None` kiểm tra **sự tồn tại của nút con**. Giá trị dữ liệu `0`, `False`, `""` hay `None` trong `node.value` (nếu ứng dụng cho phép) **không có nghĩa nút không tồn tại**.
- `deque.popleft()` là thao tác lấy đầu hiệu quả; không nên dùng `list.pop(0)` cho một queue thường xuyên phải lấy đầu.

## 5. Mô phỏng từng bước với trạng thái queue

Xét lại cây:

~~~text
                 A
               /   \
              B     C
             / \     \
            D   E     F
               /
              G
~~~

Ban đầu hàng đợi có gốc:

~~~text
queue = [A]
result = []
~~~

Duyệt từng vòng; trong bảng, **đầu hàng đợi nằm bên trái**:

| Bước | Nút dequeue | Con được enqueue | Queue sau thao tác | Result |
| ---: | --- | --- | --- | --- |
| 0 | — | Gốc A | `[A]` | `[]` |
| 1 | A | B, C | `[B,C]` | `[A]` |
| 2 | B | D, E | `[C,D,E]` | `[A,B]` |
| 3 | C | F | `[D,E,F]` | `[A,B,C]` |
| 4 | D | Không có | `[E,F]` | `[A,B,C,D]` |
| 5 | E | G | `[F,G]` | `[A,B,C,D,E]` |
| 6 | F | Không có | `[G]` | `[A,B,C,D,E,F]` |
| 7 | G | Không có | `[]` | `[A,B,C,D,E,F,G]` |

Ta thấy:

- Gốc A được lấy trước.
- Cả B và C ở tầng 1 được lấy trước D, E, F của tầng 2.
- Nút G thuộc tầng 3 được thêm sau khi xử lý E, nhưng chỉ được lấy **sau** F vì F đã chờ từ trước.
- Thứ tự xử lý do **FIFO** và **thứ tự enqueue con** quyết định, không phụ thuộc vào giá trị ký tự của nút.

### 5.1. Quan sát hàng đợi có thể chứa hai tầng

Ở bước 2, sau khi lấy B, queue là `[C,D,E]`: C thuộc tầng 1, D và E thuộc tầng 2. Hàng đợi **không phải lúc nào cũng chỉ chứa một tầng**; nó có thể chứa **phần còn lại của tầng hiện tại** và **một phần hoặc toàn bộ tầng kế tiếp**.

Điều này quan trọng khi tính **bộ nhớ theo độ rộng cây** và khi xây thuật toán **trả kết quả từng tầng**. Không thể lấy mọi phần tử còn trong queue ở một thời điểm bất kỳ rồi kết luận chúng đều cùng tầng.

## 6. Trả danh sách riêng cho từng tầng

Nhiều bài toán không chỉ muốn dãy phẳng `[A,B,C,D,E,F,G]`, mà muốn biết **những nút nào ở cùng tầng**. Có hai cách phổ biến:

- Giữ `depth` đi kèm mỗi nút trong queue.
- Hoặc, tại **đầu mỗi vòng lặp ngoài**, chụp `level_size = len(queue)`. Khi ấy các phần tử **đã ở queue từ đầu vòng** chính là các nút chưa xử lý của tầng đang xét.

### 6.1. Cách dùng level_size

~~~python
from collections import deque


def levels(root):
    """Trả danh sách các tầng; gốc là tầng 0."""
    if root is None:
        return []

    queue = deque([root])
    result = []

    while queue:
        level_size = len(queue)  # Chụp một lần tại ĐẦU vòng.
        current_level = []

        for _ in range(level_size):
            node = queue.popleft()
            current_level.append(node.value)

            if node.left is not None:
                queue.append(node.left)

            if node.right is not None:
                queue.append(node.right)

        result.append(current_level)

    return result


assert levels(root) == [
    ["A"],
    ["B", "C"],
    ["D", "E", "F"],
    ["G"],
]
assert levels(None) == []
~~~

### 6.2. Tại sao phải chụp kích thước tại đầu vòng?

Giả sử queue đầu vòng là `[B,C]`, nghĩa là còn hai nút tầng 1. Khi lấy B, ta enqueue D và E:

~~~text
Đầu vòng:          [B,C]       level_size = 2
Xử lý B:           [C,D,E]
Xử lý C:           [D,E,F]
Kết thúc 2 lượt:   [D,E,F]     -> tầng 2 chờ vòng sau
~~~

Vòng `for` chạy **đúng hai lượt** vì `level_size` đã cố định. Các nút D, E, F được thêm vào **cuối queue** và **không bị lấy trong cùng vòng tầng 1**.

Nếu vô tình làm một vòng `while queue` lồng bên trong để xử lý “hết queue của tầng này”, các nút con mới được enqueue sẽ bị xử lý ngay, và ranh giới tầng biến mất.

### 6.3. Cách gắn depth trực tiếp

Khi ứng dụng cần từng cặp `(node, depth)`, ta có thể đặt trong queue:

~~~python
from collections import deque


def values_with_depth(root):
    if root is None:
        return []

    queue = deque([(root, 0)])
    result = []

    while queue:
        node, depth = queue.popleft()
        result.append((node.value, depth))

        if node.left is not None:
            queue.append((node.left, depth + 1))

        if node.right is not None:
            queue.append((node.right, depth + 1))

    return result


assert values_with_depth(root) == [
    ("A", 0),
    ("B", 1),
    ("C", 1),
    ("D", 2),
    ("E", 2),
    ("F", 2),
    ("G", 3),
]
~~~

Cả hai cách đều đúng. Dùng `level_size` khi cần **mỗi tầng là một nhóm**; dùng cặp `(node, depth)` khi cần xử lý depth của từng nút riêng lẻ mà không nhất thiết tạo danh sách các tầng.

## 7. Bất biến và chứng minh tính đúng đắn

### 7.1. Bất biến của hàng đợi

Đầu mỗi vòng xử lý nút trong BFS cơ bản, **queue chứa đúng các nút đã được phát hiện nhưng chưa xử lý**, sắp theo:

1. **Độ sâu không giảm** từ đầu đến cuối queue.
2. **Thứ tự trái–phải nhất quán** đối với các nút cùng tầng, theo thứ tự enqueue con.

Nút gốc được enqueue đầu tiên ở độ sâu 0, nên bất biến đúng lúc khởi tạo.

Giả sử bất biến đúng trước khi lấy một nút u có độ sâu d. Vì u nằm đầu hàng đợi, không còn nút độ sâu nhỏ hơn d chờ xử lý. Các nút đang chờ phía sau u có thể cùng độ sâu d hoặc d+1. Khi enqueue các con của u, chúng đều có độ sâu d+1 và được đặt ở **cuối** queue. Vì vậy không có nút sâu hơn được chen lên trước nút nông hơn còn chờ. Quy tắc enqueue left trước right bảo toàn thứ tự yêu cầu trong cùng tầng.

Bất biến được duy trì sau mỗi vòng.

### 7.2. Vì sao mỗi nút được xử lý đúng một lần?

Ta giả định đầu vào là một **cây hữu hạn hợp lệ**:

- Gốc có một vị trí khởi đầu.
- Mỗi nút còn lại có đúng một cha.
- Không có chu trình hoặc liên kết tới một nút đã xuất hiện qua cha khác.

Do đó, mỗi nút được enqueue **đúng một lần** khi cha của nó được xử lý, và được dequeue **đúng một lần** sau đó. Thuật toán không bỏ sót nút nào reachable từ gốc vì mọi nút con hợp lệ đều được đưa vào queue.

Khi tất cả nút đã xử lý và không còn con chờ, queue rỗng; vòng lặp kết thúc.

### 7.3. Chứng minh theo lớp

Có thể chứng minh bằng quy nạp trên độ sâu:

- **Tầng 0:** queue ban đầu chỉ chứa root, nên root được xử lý trước mọi nút khác.
- **Giả sử** toàn bộ các tầng tới d được xử lý theo thứ tự yêu cầu. Khi xử lý các nút tầng d, các con của chúng ở tầng d+1 được enqueue theo thứ tự trái–phải.
- Do FIFO, các nút tầng d+1 chỉ được dequeue sau những nút tầng d còn chờ; chúng cũng đứng trước các con tầng d+2 được enqueue về sau.

Suy ra thuật toán xử lý đúng **tầng 0, tầng 1, tầng 2, ...** theo thứ tự.

### 7.4. Bất biến mạnh hơn ở cách chia tầng

Ở đầu **mỗi vòng `while`** của hàm `levels`, queue chứa đúng các nút còn chờ của **một tầng duy nhất**. `level_size` chụp số nút ấy. Sau khi xử lý đúng `level_size` nút, tất cả các con (tầng kế tiếp) nằm lại trong queue; do đó bất biến được giữ cho vòng kế.

Đây là lý do cách dùng `len(queue)` đơn giản mà vẫn đủ đúng, không cần một marker `None` để đánh dấu hết tầng.

## 8. Độ phức tạp: O(n) thời gian, O(W) bộ nhớ phụ

### 8.1. Tổng thời gian O(n)

Gọi n là số nút của cây nhị phân hợp lệ. Mỗi nút:

- Được enqueue **một lần**.
- Được dequeue **một lần**.
- Được đọc giá trị và kiểm tra tối đa hai liên kết con.
- Không được duyệt lại chỉ để tìm tầng.

Với `collections.deque`, `append` và `popleft` ở hai đầu có chi phí O(1) theo mô hình thao tác container. Vì vậy:

\[
T(n) = \Theta(n)
\]

để thăm toàn bộ n nút và xuất n giá trị, với phép đọc giá trị/đưa tham chiếu vào danh sách được xem là chi phí hằng số. Khi cây rỗng, hàm trả ngay trong O(1).

Đối với `levels`, chụp `len(queue)` mỗi tầng là O(1), nhưng không làm một nút bị thăm lại; tổng thời gian vẫn **O(n)**.

### 8.2. Bộ nhớ của queue phụ thuộc độ rộng cây

Đặt `W` là **số nút lớn nhất ở một tầng**:

\[
W = \max_d |\mathrm{level}(d)|.
\]

Trong quá trình BFS, queue có thể chứa **phần còn lại của tầng d** và **các nút tầng d+1 đã phát hiện**. Vì mỗi trong hai tầng có không quá W nút, kích thước queue không quá **2W** theo cận đơn giản:

\[
\mathrm{maxQueueSize}=O(W).
\]

Đây là **bộ nhớ phụ của thuật toán** cho queue. Nếu trả danh sách toàn bộ n giá trị, danh sách kết quả còn chiếm **O(n)**. Với cách nhóm theo tầng, tổng các danh sách con trong kết quả vẫn chứa n giá trị, nên O(n) cho output.

**Không nên khẳng định queue luôn chứa đúng một tầng**, vì nó có thể chứa hai tầng như phần mô phỏng; O(W) mới là kết luận bậc đúng cho cây hữu hạn.

### 8.3. Cây lệch và cây gần hoàn chỉnh

~~~text
Cây lệch (W = 1):            Cây cân đối rộng:

A                                 A
 \                               / \
  B                             B   C
   \                           / \ / \
    C                         D  E F  G
     \
      D
~~~

- **Cây lệch**: mỗi tầng chỉ có một nút, nên W=1; BFS dùng queue có kích thước O(1) và thời gian O(n).
- **Cây nhị phân đầy/cân đối gần hoàn chỉnh**: tầng cuối có thể chứa Θ(n) nút; BFS dùng **Θ(n) bộ nhớ queue** trong trường hợp xấu nhất, dù chiều cao chỉ O(log n).

Do đó, **O(W)** là mô tả sắc nét hơn cho queue so với chỉ nói “O(n) bộ nhớ”. Trong trường hợp xấu nhất W có thể Θ(n), nên O(n) vẫn là một cận trên hợp lệ.

### 8.4. Cảnh giác với Python list.pop(0)

Nếu dùng:

~~~python
# Cách cài có hành vi đúng nhưng không tối ưu.
queue = [root]

while queue:
    node = queue.pop(0)  # Có thể tốn O(len(queue)).
    # Xử lý rồi append các con...
~~~

`list.pop(0)` phải dịch các tham chiếu phía sau sang trái trong mảng động Python. Khi queue rộng Θ(n) và có nhiều lần lấy đầu, tổng chi phí có thể lên **Θ(n²)** trong các dạng cây đủ rộng.

`collections.deque.popleft()` là lựa chọn thích hợp hơn để duy trì hành vi FIFO hiệu quả. Đừng nhầm một thuật toán BFS **có số lần dequeue O(n)** với bảo đảm **mọi biểu diễn queue** đều thực hiện mỗi dequeue O(1).

## 9. Trường hợp biên và hình dạng cây

### 9.1. Cây rỗng

~~~python
assert level_order(None) == []
assert levels(None) == []
~~~

Khi `root is None`, không có nút để đưa vào queue. Việc trả `[]` tránh truy cập `root.left` trên `None`.

### 9.2. Cây một nút

~~~python
single = TreeNode("only")

assert level_order(single) == ["only"]
assert levels(single) == [["only"]]
~~~

Queue ban đầu có một nút, sau khi lấy nút đó không có con mới; queue rỗng và vòng lặp dừng.

### 9.3. Cây lệch trái hoặc lệch phải

~~~python
chain = TreeNode(
    "A",
    left=TreeNode(
        "B",
        left=TreeNode("C"),
    ),
)

assert level_order(chain) == ["A", "B", "C"]
assert levels(chain) == [["A"], ["B"], ["C"]]
~~~

Khi mỗi nút chỉ có một con, duyệt theo tầng có thể có cùng thứ tự với preorder, nhưng **đó là do hình dạng cây cụ thể**, không có nghĩa BFS và DFS là cùng thuật toán.

### 9.4. Nút chỉ có con phải

~~~python
right_only = TreeNode("A", right=TreeNode("B"))

assert level_order(right_only) == ["A", "B"]
~~~

Không được giả định “có con phải thì chắc có con trái”. Cần kiểm tra **từng con độc lập**.

### 9.5. Giá trị lặp lại và giá trị None

~~~python
repeated = TreeNode(
    "X",
    left=TreeNode("X"),
    right=TreeNode("X"),
)

assert level_order(repeated) == ["X", "X", "X"]
~~~

Ba nút có cùng `value` vẫn là **ba nút khác nhau**. Không được dùng tập giá trị để loại trùng khi đang duyệt một cây hợp lệ.

Nếu `value` của nút được phép bằng `None`, node `TreeNode(None)` vẫn tồn tại, khác với **tham chiếu con `None`** biểu thị không có nút. Một cài đặt đúng kiểm tra `node.left is not None`, chứ không so `node.left.value` với một sentinel dữ liệu.

## 10. Ứng dụng 1: tính chiều cao bằng số tầng

Nếu quy ước **chiều cao theo số nút trên đường dài nhất**:

- Cây rỗng có chiều cao 0.
- Cây một nút có chiều cao 1.
- Cây ví dụ có bốn tầng nên chiều cao 4.

Ta không cần lưu tất cả giá trị mỗi tầng, chỉ đếm số vòng xử lý tầng:

~~~python
from collections import deque


def height_in_nodes(root):
    if root is None:
        return 0

    queue = deque([root])
    height = 0

    while queue:
        count = len(queue)

        for _ in range(count):
            node = queue.popleft()

            if node.left is not None:
                queue.append(node.left)
            if node.right is not None:
                queue.append(node.right)

        height += 1

    return height


assert height_in_nodes(root) == 4
assert height_in_nodes(TreeNode("X")) == 1
assert height_in_nodes(None) == 0
~~~

Với **chiều cao tính theo số cạnh**, người ta thường đặt cây một nút có chiều cao 0 và cây rỗng có chiều cao −1 theo một quy ước phổ biến. Nếu dùng quy ước đó, có thể lấy `height_in_nodes(root) - 1`, nhưng phải ghi rõ điều kiện của bài toán và cách xử lý cây rỗng.

**Độ phức tạp:** O(n) thời gian vì duyệt mọi nút; O(W) bộ nhớ phụ cho queue; không cần lưu mảng output n phần tử.

## 11. Ứng dụng 2: số nút mỗi tầng và độ rộng lớn nhất

Ta có thể đếm mỗi tầng để quan sát hình dạng cây:

~~~python
from collections import deque


def level_counts(root):
    if root is None:
        return []

    queue = deque([root])
    counts = []

    while queue:
        count = len(queue)
        counts.append(count)

        for _ in range(count):
            node = queue.popleft()

            if node.left is not None:
                queue.append(node.left)
            if node.right is not None:
                queue.append(node.right)

    return counts


assert level_counts(root) == [1, 2, 3, 1]
assert max(level_counts(root)) == 3
~~~

Trong cây ví dụ, **độ rộng lớn nhất theo số nút của một tầng** là 3, ứng với tầng `D,E,F`.

Chú ý một thuật ngữ dễ nhầm: một số bài toán “maximum width of binary tree” lại định nghĩa **độ rộng bao gồm cả các vị trí null giữa hai nút ngoài cùng theo chỉ số cây hoàn chỉnh**, không chỉ đếm số nút thực. Khi ấy, `len(queue)` không cho đáp án theo quy ước mở rộng đó. Cần quản lý **chỉ số vị trí** của từng nút để đo khoảng cách, đồng thời chuẩn hóa chỉ số theo tầng để tránh số nguyên tăng không cần thiết.

### 11.1. Chỉ số vị trí cho độ rộng có lỗ hổng

Đánh chỉ số cho cây nhị phân như trên mảng cây hoàn chỉnh:

- Gốc có chỉ số 0.
- Nút trái của chỉ số p có chỉ số `2*p+1`.
- Nút phải có chỉ số `2*p+2`.

Ở mỗi tầng, độ rộng theo **khoảng vị trí** là `last_index - first_index + 1`, kể cả vị trí không có nút nằm giữa. Nếu bài toán chỉ yêu cầu **số nút thật**, cách đếm bằng `level_counts` là đủ; đừng áp công thức chỉ số vào sai định nghĩa.

## 12. Ứng dụng 3: tìm lá gần gốc nhất

Một **lá (leaf)** trong cây nhị phân là nút không có cả con trái lẫn con phải. Vì BFS xử lý từ độ sâu nhỏ đến lớn, **lá đầu tiên được dequeue** chính là một lá ở độ sâu nhỏ nhất.

Nếu muốn trả **độ sâu tối thiểu tính theo số nút** trên đường từ root đến lá (root một mình có độ sâu tối thiểu bằng 1):

~~~python
from collections import deque


def min_depth_in_nodes(root):
    if root is None:
        return 0

    queue = deque([(root, 1)])

    while queue:
        node, depth = queue.popleft()

        if node.left is None and node.right is None:
            return depth

        if node.left is not None:
            queue.append((node.left, depth + 1))
        if node.right is not None:
            queue.append((node.right, depth + 1))


assert min_depth_in_nodes(root) == 3
assert min_depth_in_nodes(TreeNode("X")) == 1
assert min_depth_in_nodes(None) == 0
~~~

Tại cây ví dụ, các lá D và F nằm ở độ sâu cạnh 2, tức **ba nút trên đường từ gốc đến lá**. Lá G sâu hơn, nên không phải đáp án.

**Điểm hay:** bài toán này có thể kết thúc **ngay khi gặp lá đầu tiên**, không cần duyệt toàn bộ cây. Trường hợp xấu nhất vẫn O(n), nhưng thực tế có thể ít hơn khi gặp lá gần gốc.

Cẩn thận với một lỗi thường gặp: thấy `node.left is None` rồi kết luận nút là lá, trong khi nó còn `node.right`. Phải kiểm tra **cả hai con đều là None**.

## 13. Ứng dụng 4: thực hiện một phép biến đổi cây theo BFS

Chương **Duyệt và biến đổi cây** không chỉ quan tâm đọc nút. Cùng khung BFS có thể được dùng để **cập nhật mỗi nút**, miễn thao tác cập nhật bảo toàn cấu trúc và không làm sai giả định của hàng đợi.

Một ví dụ dễ kiểm chứng là **lật gương cây nhị phân (mirror/invert binary tree)**: tại mỗi nút, đổi chỗ `left` và `right`.

### 13.1. Minh họa

~~~text
Trước:                  Sau lật gương:

      A                       A
     / \                     / \
    B   C                   C   B
   / \   \                 /   / \
  D   E   F               F   E   D
     /                         \
    G                           G
~~~

Sau biến đổi, nếu tiếp tục duyệt left trước right, thứ tự level-order cũng đổi theo cấu trúc mới.

### 13.2. Cài đặt lặp bằng queue

~~~python
from collections import deque


def invert_tree(root):
    """Lật gương cây tại chỗ, rồi trả lại root."""
    if root is None:
        return None

    queue = deque([root])

    while queue:
        node = queue.popleft()

        # Đổi hai liên kết của đúng nút đang xét.
        node.left, node.right = node.right, node.left

        # Enqueue theo cấu trúc MỚI sau khi đổi.
        if node.left is not None:
            queue.append(node.left)
        if node.right is not None:
            queue.append(node.right)

    return root


copy_root = TreeNode(
    "A",
    left=TreeNode(
        "B",
        left=TreeNode("D"),
        right=TreeNode("E", left=TreeNode("G")),
    ),
    right=TreeNode("C", right=TreeNode("F")),
)

invert_tree(copy_root)

assert level_order(copy_root) == [
    "A", "C", "B", "F", "E", "D", "G"
]

# Lật hai lần khôi phục cấu trúc ban đầu.
invert_tree(copy_root)
assert level_order(copy_root) == [
    "A", "B", "C", "D", "E", "F", "G"
]
~~~

**Chú ý về mutation:**

- `invert_tree` **thay đổi cây gốc tại chỗ**, không tạo một cây độc lập.
- Thứ tự xử lý các nút trong BFS có thể đổi khi thay đổi liên kết trái/phải, nhưng **mỗi nút vẫn sẽ được xử lý đúng một lần** nếu đầu vào ban đầu là một cây nhị phân hợp lệ.
- Không nên vừa sửa quan hệ cha–con theo một logic phức tạp vừa duyệt bằng queue nếu thao tác có thể tạo chu trình, tách nút, thêm cùng một nút dưới nhiều cha hoặc làm mất khả năng đi tới con.
- Khi cần phiên bản cây mới bất biến, phải thiết kế một phép biến đổi **tạo nút mới** hoặc cơ chế copy thích hợp, không dùng phiên bản tại chỗ này.

### 13.3. Biến đổi theo tầng không đồng nghĩa duyệt xong rồi mới đổi

Có những yêu cầu như “đổi màu toàn bộ nút ở tầng 2” hoặc “tính tổng giá trị các nút cùng tầng rồi cập nhật chúng”. Nếu cập nhật giá trị trong lúc đang tính tổng có thể làm các bước sau nhìn thấy giá trị đã đổi, nên phải **tách pha đọc và pha ghi**:

1. Lấy một snapshot các nút thuộc cùng tầng (hoặc tính dữ liệu cần thiết).
2. Tính kết quả dựa trên **giá trị gốc của cả tầng**.
3. Chỉ sau đó mới cập nhật giá trị của các nút trong tầng ấy.

Không phải mọi phép biến đổi cần làm hai pha; đó là yêu cầu khi **kết quả của một nút phụ thuộc các giá trị chưa bị sửa của các nút khác**.

## 14. Cây nhiều nhánh (N-ary tree) cũng duyệt bằng FIFO

Với cây có số con không cố định, nguyên lý **không thay đổi**: lấy một nút, xử lý, rồi enqueue từng con theo thứ tự do cấu trúc định nghĩa.

~~~python
from collections import deque
from dataclasses import dataclass, field


@dataclass(eq=False)
class NaryNode:
    value: str
    children: list["NaryNode"] = field(default_factory=list)


def nary_level_order(root):
    if root is None:
        return []

    queue = deque([root])
    values = []

    while queue:
        node = queue.popleft()
        values.append(node.value)

        for child in node.children:
            queue.append(child)

    return values


root_nary = NaryNode(
    "A",
    children=[
        NaryNode("B", [NaryNode("E")]),
        NaryNode("C"),
        NaryNode("D", [NaryNode("F"), NaryNode("G")]),
    ],
)

assert nary_level_order(root_nary) == [
    "A", "B", "C", "D", "E", "F", "G"
]
~~~

Trong mã, `field(default_factory=list)` tạo danh sách con riêng cho từng nút; tránh tình huống các instance vô tình dùng chung một list mutable mặc định.

**Giả định:** mỗi phần tử trong `children` là một nút hợp lệ, mỗi nút không gốc có đúng một cha, không có chu trình. Nếu cấu trúc chứa `None` trong danh sách con, code phải có quy ước bỏ qua hoặc báo lỗi rõ ràng. Nếu cùng một object nằm ở nhiều đường đi, đó không còn là cây thông thường.

**Độ phức tạp:** với n nút và n−1 cạnh của một cây hữu hạn, mỗi nút được xử lý một lần, mỗi cạnh cha–con được xét một lần, nên O(n) thời gian. Queue vẫn O(W) theo độ rộng tầng, kể cả khi số nhánh mỗi nút không cố định.

## 15. Khi dữ liệu là đồ thị hoặc liên kết cây bị hỏng

Một cấu trúc nhìn giống cây nhưng có:

- **Chu trình**, ví dụ `A.left = A`.
- **Một nút có hai cha**, ví dụ cả B và C cùng trỏ tới D.
- **Liên kết quay ngược lên tổ tiên**, ví dụ nút lá trỏ lại gốc.

...thì thuật toán `level_order` đơn giản có thể **thăm lại nút**, xuất dữ liệu trùng hoặc **không bao giờ kết thúc**.

~~~text
Ví dụ không phải cây:

    A
   / \
  B   C
   \ /
    D

D có hai cha B và C.
BFS kiểu cây sẽ enqueue D hai lần.
~~~

### 15.1. BFS trên đồ thị cần đánh dấu khi enqueue

Khi một đỉnh có thể được phát hiện theo nhiều đường, phải giữ tập **visited/seen** để ngăn enqueue trùng. Với lớp `TreeNode` được khai báo `eq=False`, Python dùng **danh tính đối tượng** làm cơ sở so sánh và hash, nên có thể đưa chính tham chiếu node vào set:

~~~python
from collections import deque


def reachable_once(root):
    """Duyệt các nút có thể tới được theo left/right, mỗi nút 1 lần."""
    if root is None:
        return []

    seen = {root}
    queue = deque([root])
    values = []

    while queue:
        node = queue.popleft()
        values.append(node.value)

        for child in (node.left, node.right):
            if child is not None and child not in seen:
                seen.add(child)  # Đánh dấu NGAY KHI enqueue.
                queue.append(child)

    return values


a = TreeNode("A")
b = TreeNode("B")
a.left = b
b.right = a  # Cố tình tạo chu trình.

assert reachable_once(a) == ["A", "B"]
~~~

**Vì sao đánh dấu lúc enqueue?** Nếu chỉ đánh dấu khi dequeue, cùng một nút có thể đã được enqueue từ nhiều cha trước khi lần dequeue đầu tiên diễn ra. Đánh dấu sớm giúp giới hạn mỗi nút được thêm một lần.

Đối với một đồ thị hữu hạn có V đỉnh reachable và E cạnh, BFS dùng **O(V+E)** thời gian khi có cơ chế lưu danh sách kề và kiểm tra thành viên set O(1) kỳ vọng, **O(V)** bộ nhớ cho queue và seen. Với kiểu liên kết `left/right`, mỗi nút có tối đa hai cung đi ra nên E=O(V) đối với tập đỉnh hữu hạn.

### 15.2. “Bỏ nút đã thấy” khác “xác minh đây là cây”

`reachable_once` xử lý chu trình hoặc chia sẻ nút bằng cách **bỏ qua lượt thăm trùng**, nhưng **không chứng minh cấu trúc là cây**. Nếu nghiệp vụ yêu cầu một cây thật sự, gặp lại cùng object qua một liên kết con là **dấu hiệu dữ liệu sai**.

Một hàm kiểm tra cấu trúc theo các liên kết con:

~~~python
from collections import deque


def assert_tree_shape(root):
    """Báo lỗi nếu từ root có chu trình hoặc nút được dùng chung."""
    if root is None:
        return

    seen = {root}
    queue = deque([root])

    while queue:
        node = queue.popleft()

        for child in (node.left, node.right):
            if child is None:
                continue

            if child in seen:
                raise ValueError(
                    "Không phải cây: chu trình hoặc nút có nhiều cha"
                )

            seen.add(child)
            queue.append(child)


valid = TreeNode("A", left=TreeNode("B"))
assert_tree_shape(valid)

invalid = TreeNode("A")
invalid.left = invalid

try:
    assert_tree_shape(invalid)
except ValueError:
    pass
else:
    raise AssertionError("Phải báo lỗi đối với chu trình")
~~~

Hàm này xét **các nút reachable từ root**. Nó không phát hiện các object nằm ngoài đường liên kết từ root. Một cây được quản lý bởi hệ thống có thể còn cần kiểm chứng danh sách owner, trường `parent`, số lượng phần tử và các bất biến chuyên biệt khác.

## 16. BFS theo tầng và DFS: so sánh để lựa chọn

| Tiêu chí | BFS / level-order dùng queue | DFS dùng stack hoặc đệ quy |
| --- | --- | --- |
| Thứ tự duyệt | Tầng nông trước tầng sâu | Đi sâu theo một nhánh trước khi chuyển nhánh |
| Cấu trúc hỗ trợ | FIFO queue | LIFO stack hoặc call stack |
| Thời gian trên cây n nút | O(n) | O(n) |
| Bộ nhớ phụ điển hình | O(W), W là độ rộng tầng lớn nhất | O(H), H là số nút trên đường gốc–lá dài nhất đối với DFS chuẩn |
| Truy xuất nhóm theo tầng | Tự nhiên với `level_size` | Phải mang thêm depth/nhóm dữ liệu |
| Tìm lá gần gốc | Có thể dừng tại lá đầu tiên | Không mặc nhiên bảo đảm lá đầu là gần nhất |
| Cây rất rộng và thấp | Queue có thể tốn Θ(n) bộ nhớ | Stack thường tương đối nhỏ theo chiều cao |
| Cây rất sâu và lệch | Queue thường nhỏ | Đệ quy có thể gặp giới hạn call stack; stack tường minh có thể phù hợp hơn |

**Ví dụ sử dụng:**

- **BFS:** hiển thị cây thư mục theo độ sâu, thống kê số nút mỗi tầng, tìm lá gần gốc, xử lý phụ thuộc kiểu “cha trước con”.
- **DFS preorder:** in cây theo thứ tự cha trước rồi đi sâu theo nhánh; có thể tiện để sao chép/serialize khi định dạng phù hợp.
- **DFS postorder:** tính toán kết quả từ con lên cha, như tổng trọng số cây con hoặc giải phóng cấu trúc theo quan hệ phụ thuộc.
- **DFS inorder:** đặc biệt hữu ích với cây nhị phân tìm kiếm cần duyệt khóa theo thứ tự.

Không có phương pháp nào tốt hơn cho mọi bài toán. Một thuật toán đòi hỏi **biết kết quả của con trước khi xử lý cha** thường có cấu trúc tự nhiên hơn với postorder/DFS; một bài toán cần **ưu tiên nút gần gốc** lại phù hợp với BFS.

### 16.1. BFS trên cây không phải thuật toán đường đi ngắn cho mọi đồ thị có trọng số

Trong cây, đường từ root tới mỗi nút là duy nhất. Trên đồ thị **không trọng số**, BFS tìm khoảng cách ít cạnh nhất từ đỉnh xuất phát. Trên đồ thị **có trọng số cạnh khác nhau**, BFS theo tầng chỉ đếm số cạnh, **không bảo đảm tổng trọng số nhỏ nhất**. Khi đó cần thuật toán phù hợp như Dijkstra với trọng số không âm, tùy điều kiện bài toán.

Bài này dùng queue để duyệt **các tầng của cây**, không suy ra rằng queue FIFO giải quyết mọi bài toán đường đi ngắn.

## 17. Kết quả duyệt có phải biểu diễn đủ để dựng lại cây?

Dãy `level_order(root)` chỉ chứa **giá trị theo thứ tự duyệt**. Nó thường **không đủ** để khôi phục chính xác cấu trúc con trái/con phải của một cây nhị phân bất kỳ.

Ví dụ:

~~~text
Cây 1:                  Cây 2:

   A                       A
  /                         \
 B                           B

Level-order cả hai đều là: [A, B]
~~~

Không thể biết B là **con trái** hay **con phải** chỉ từ `[A,B]`.

Nếu cần **serialization** đủ thông tin để dựng lại cây, phải thêm cấu trúc: ví dụ marker cho con trống, quy tắc đánh số vị trí hoặc định dạng ghi rõ mỗi nút có những con nào. Khi đó còn phải quy định cách biểu diễn **giá trị dữ liệu bằng None** khác với **ô con không tồn tại**.

BFS rất hữu ích để **quét và xuất dữ liệu theo tầng**, nhưng không nên nhầm một **traversal listing** với định dạng serialization đủ khả năng phục hồi cấu trúc.

## 18. Những lỗi triển khai thường gặp

**Lỗi 1 — Dùng stack nhưng gọi là level-order.** Stack lấy phần tử mới nhất; thứ tự sẽ đi sâu thay vì giữ FIFO.

**Lỗi 2 — Dùng `list.pop(0)` cho queue dài.** Hành vi đúng nhưng có thể tốn O(n) cho một lần lấy đầu; với cây rộng, tổng thời gian có thể tăng lớn. Dùng `deque.popleft()`.

**Lỗi 3 — Không kiểm tra `root is None`.** Cây rỗng sẽ gây lỗi truy cập thuộc tính nếu lập tức đọc `root.left`.

**Lỗi 4 — Thêm `None` vào queue rồi xử lý như nút.** Phải kiểm tra `child is not None` trước khi enqueue, trừ khi thuật toán dùng sentinel có quy tắc riêng.

**Lỗi 5 — Dùng `node.value` để xác định nút đã thăm.** Hai nút khác nhau có thể trùng giá trị; nếu cần seen trên đồ thị, nên dựa vào **định danh nút** hoặc ID duy nhất có hợp đồng rõ.

**Lỗi 6 — Quên enqueue một trong hai con.** Với cây nhị phân, cần xét **độc lập** left và right; nút chỉ có con phải vẫn phải được thăm.

**Lỗi 7 — Muốn nhóm theo tầng nhưng không chụp `level_size` trước khi xử lý.** Các con mới thêm vào có thể bị xử lý ngay, làm lẫn tầng.

**Lỗi 8 — Coi mọi nút còn trong queue luôn thuộc cùng một tầng.** Ở giữa một vòng BFS, queue có thể chứa nút còn lại tầng d và nút mới phát hiện tầng d+1.

**Lỗi 9 — Cho rằng bộ nhớ BFS luôn O(H), H là chiều cao cây.** Queue phụ thuộc độ rộng W, có thể Θ(n) với cây cân đối rộng.

**Lỗi 10 — Thêm visited cho cây nhưng dùng tập giá trị.** Điều này có thể làm bỏ sót các nút trùng `value`. Với cây đúng, không cần visited; với đồ thị, phải đánh dấu theo danh tính.

**Lỗi 11 — Duyệt một cấu trúc có chu trình bằng BFS của cây.** Nếu không có seen, cùng nút có thể được enqueue vô hạn. Phải kiểm tra hình dạng cấu trúc hoặc dùng BFS đồ thị tùy hợp đồng.

**Lỗi 12 — Nhầm “độ rộng bằng số nút” với “độ rộng gồm vị trí trống”.** Các bài về maximum width có thể dùng định nghĩa khác nhau, cần đọc rõ.

**Lỗi 13 — Nghĩ `[A,B]` là đủ để dựng lại cây.** Thiếu thông tin B là con trái hay con phải.

**Lỗi 14 — Vừa biến đổi quan hệ cha–con vừa duyệt mà không duy trì bất biến.** Chia sẻ nút, tạo vòng hoặc tách nút có thể làm thuật toán bỏ sót hay thăm lặp.

**Lỗi 15 — Đếm chiều cao theo số cạnh trong khi hàm dùng số tầng.** Hai quy ước lệch một đơn vị với cây không rỗng; cần ghi rõ hợp đồng.

**Lỗi 16 — Cho rằng BFS là thuật toán đường đi nhẹ nhất trên đồ thị trọng số tùy ý.** BFS tối ưu số cạnh trên đồ thị không trọng số; tổng trọng số cần thuật toán phù hợp.

## 19. Bài tập vận dụng có hướng dẫn đáp án

### Bài 1 — Tự viết thứ tự duyệt

Cho cây:

~~~text
       8
      / \
     3   10
      \    \
       6    14
      /
     4
~~~

Hãy cho dãy level-order từ trái qua phải và các nhóm tầng.

**Đáp án:** dãy phẳng `[8,3,10,6,14,4]`; các nhóm `[[8],[3,10],[6,14],[4]]`.

### Bài 2 — Mô phỏng queue

Cho cây:

~~~text
       A
      / \
     B   C
    /   / \
   D   E   F
~~~

Sau khi dequeue A rồi dequeue B (đã enqueue các con đúng thứ tự), queue còn các nút nào?

**Đáp án:** Sau A, queue `[B,C]`; sau B, enqueue D, queue `[C,D]`. C vẫn đứng trước D theo FIFO.

### Bài 3 — Bắt lỗi lấy nhóm tầng

Một chương trình viết:

~~~python
while queue:
    current_level = []
    while queue:
        node = queue.popleft()
        current_level.append(node.value)
        # enqueue children...
    result.append(current_level)
~~~

Vì sao thường sai khi muốn nhóm theo tầng?

**Đáp án:** Vòng `while queue` bên trong tiếp tục lấy cả các con vừa enqueue nên có thể duyệt hết cây thành **một nhóm**. Phải chụp `level_size=len(queue)` ở đầu vòng và chạy đúng số lượt đó.

### Bài 4 — Cây rất sâu

Một cây gồm n nút, mỗi nút chỉ có con phải. Thời gian và bộ nhớ queue của BFS là bao nhiêu?

**Đáp án:** O(n) thời gian, **O(1)** bộ nhớ queue vì mỗi tầng chỉ có một nút (`W=1`). Nếu lưu dãy kết quả, output tốn thêm O(n).

### Bài 5 — Cây hoàn chỉnh rộng

Một cây nhị phân gần hoàn chỉnh có n nút và tầng cuối chứa Θ(n) nút. Có thể khẳng định queue của BFS chỉ dùng O(log n) bộ nhớ vì chiều cao O(log n) không?

**Đáp án:** Không. Queue có thể giữ Θ(n) tham chiếu cùng tầng hoặc lân cận tầng cuối; bộ nhớ phụ O(W) và ở trường hợp này W=Θ(n). DFS tường minh/đệ quy thường cần O(H)=O(log n) không gian đường đi, nhưng có thứ tự khác.

### Bài 6 — Lá gần gốc

Cho cây:

~~~text
       R
      / \
     A   B
    /
   C
  /
 D
~~~

`min_depth_in_nodes` trả mấy? Vì sao BFS có thể kết thúc sớm?

**Đáp án:** **2** vì B là lá ở tầng 1 (đường R→B gồm 2 nút). BFS xử lý các nút tầng nông trước, nên khi gặp B có thể dừng, không cần duyệt C và D.

### Bài 7 — Giá trị trùng

Cây có gốc A và hai con đều mang `value="X"` nhưng là hai object khác nhau. Kết quả level-order gồm bao nhiêu phần tử? Có dùng set giá trị để loại trùng không?

**Đáp án:** `["A","X","X"]`, gồm **ba nút**. Không dùng set giá trị để bỏ trùng; giá trị bằng nhau không làm hai nút thành cùng đối tượng.

### Bài 8 — Tính chiều cao

Dùng cây ví dụ chính A, B, C, D, E, F, G. `height_in_nodes(root)` và `level_counts(root)` trả gì?

**Đáp án:** `height_in_nodes(root)==4`; `level_counts(root)==[1,2,3,1]`. Nếu chiều cao theo số cạnh từ gốc tới lá sâu nhất, giá trị là **3**.

### Bài 9 — Lật gương cây

Với cây:

~~~text
   A
  / \
 B   C
~~~

Sau `invert_tree`, thứ tự BFS left-first là gì? Lật thêm lần nữa thì sao?

**Đáp án:** Sau lần đầu: `[A,C,B]`. Sau lần thứ hai: `[A,B,C]`. Mỗi lần đổi `left` và `right` tại mọi nút.

### Bài 10 — Cây hay đồ thị?

Giả sử cả `B.left` và `C.right` đều trỏ tới **cùng object D**. BFS đơn giản trên cây có thể cho `D` xuất hiện bao nhiêu lần? Nếu phải duyệt mỗi object đúng một lần thì làm thế nào?

**Đáp án:** D có thể được enqueue và xử lý **hai lần**. Để duyệt reachable nodes một lần, dùng set seen theo **danh tính node**, đánh dấu ngay khi enqueue. Nếu hợp đồng yêu cầu cây hợp lệ, cấu trúc này phải được báo lỗi thay vì lặng lẽ bỏ lần thăm thứ hai.

### Bài 11 — Level-order có đủ để khôi phục cây?

Hai cây `A.left=B` và `A.right=B` đều cho level-order `[A,B]`. Điều này chứng minh điều gì?

**Đáp án:** Danh sách giá trị BFS đơn thuần không đủ để phục hồi chính xác cấu trúc cây. Muốn serialize cần lưu thêm vị trí con trống, liên kết hoặc một quy ước cấu trúc khác.

### Bài 12 — N-ary tree

Gốc A có ba con B, C, D; B có con E, D có con F rồi G. Duyệt theo tầng left-to-right cho thứ tự nào?

**Đáp án:** `A,B,C,D,E,F,G`. Queue không phụ thuộc số con cố định; mỗi nút dequeue rồi enqueue các con theo thứ tự đang định nghĩa.

## 20. Tổng kết và quy trình áp dụng

**Duyệt theo tầng bằng hàng đợi** là một dạng BFS trên cây: **enqueue gốc**, rồi lặp lại thao tác **dequeue một nút, xử lý nút ấy, enqueue các con hợp lệ theo thứ tự trái–phải**. Quy tắc FIFO khiến tất cả nút ở tầng nông được xử lý trước nút ở tầng sâu.

Những điểm trọng tâm:

- **Bất biến:** queue chứa những nút đã phát hiện nhưng chưa xử lý theo độ sâu không giảm; trong mỗi tầng, thứ tự do quy tắc enqueue con quyết định.
- **Kết quả phẳng:** dùng `deque` với `append` và `popleft` để nhận một dãy level-order.
- **Kết quả theo tầng:** chụp `level_size = len(queue)` tại đầu vòng `while`, xử lý đúng số nút ấy, rồi để các con sang vòng kế tiếp.
- **Độ phức tạp:** O(n) thời gian cho n nút; **O(W) bộ nhớ phụ** theo độ rộng tầng lớn nhất W. Nếu lưu kết quả đầy đủ, cần thêm O(n) bộ nhớ đầu ra.
- **Ứng dụng:** đếm nút và tìm chiều cao theo tầng, tìm lá gần gốc nhất, duyệt cây nhiều nhánh và cập nhật/biến đổi cây có kiểm soát.
- **Phạm vi đúng:** với cây hợp lệ không cần visited; với đồ thị, chu trình hoặc nút dùng chung cần xử lý định danh nút và chính sách duyệt khác.

Khi áp dụng, hãy kiểm tra **cây có rỗng không**, **thứ tự con cần là trái–phải hay theo quy tắc khác**, **cần kết quả phẳng hay từng tầng**, **độ rộng cây có thể lớn đến đâu**, và **đầu vào có thực sự là cây không**. Cách đặt những câu hỏi ấy phản ánh tư duy chọn cấu trúc dữ liệu theo bất biến, thao tác và chi phí thực tế của toàn bộ mô-đun.
