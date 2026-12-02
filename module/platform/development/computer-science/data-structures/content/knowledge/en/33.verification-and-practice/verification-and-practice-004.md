# Đối chiếu với một mô hình tham chiếu đơn giản

Khi tự cài đặt một cấu trúc dữ liệu, một câu hỏi khó là làm sao biết mọi thao tác đều đúng. Một mảng động có thể trả đúng kết quả ở ví dụ nhỏ nhưng sai khi resize; một hash table có thể lookup đúng trước khi xảy ra collision nhưng làm mất key sau khi xóa; một heap có thể trả đúng phần tử đầu tiên nhưng vi phạm thứ tự sau nhiều lần push/pop. **Đối chiếu với mô hình tham chiếu (differential testing)** giải quyết vấn đề bằng cách chạy cùng một chuỗi thao tác trên hai hệ thống: cấu trúc đang kiểm thử và một mô hình đơn giản có hành vi dễ tin cậy.

Mô hình tham chiếu thường dùng cấu trúc có sẵn hoặc thuật toán trực tiếp, dù chậm hơn. Ví dụ, kiểm thử stack có thể dùng Python list; queue dùng deque; hash map dùng dict; priority queue dùng một list luôn được sắp xếp; disjoint set dùng tập hợp các nhóm. Sau mỗi thao tác, ta so sánh kết quả quan sát được và trạng thái logic của hai bên. Nếu khác nhau, chuỗi thao tác đã tạo ra lỗi.

Bài thuộc chương **Kiểm chứng và thực hành** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **đối chiếu với một mô hình tham chiếu đơn giản**, gồm oracle, operation trace, model-based testing, kiểm tra invariant, sinh dữ liệu ngẫu nhiên có seed, thu nhỏ ca lỗi và giới hạn của phương pháp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích differential testing và vai trò của reference model/oracle.
2. Chọn mô hình tham chiếu đơn giản cho stack, queue, map, heap, cây và disjoint set.
3. Mô tả hợp đồng thao tác trước khi viết test.
4. Tạo operation trace dùng chung cho implementation và model.
5. So sánh cả giá trị trả về, exception và trạng thái sau mỗi thao tác.
6. Sinh chuỗi thao tác ngẫu nhiên nhưng tái lập được bằng seed.
7. Kết hợp differential testing với invariant và metamorphic testing.
8. Phân biệt lỗi implementation với khác biệt semantics giữa hai API.
9. Thu nhỏ chuỗi thao tác để tạo ca kiểm thử tối thiểu.
10. Thiết kế oracle độc lập để tránh lặp lại cùng một lỗi thuật toán.
11. Nhận biết giới hạn của test ngẫu nhiên và mô hình tham chiếu.
12. Tổ chức regression test để lỗi đã phát hiện không quay lại.

## 2. Mô hình tham chiếu là gì?

Mô hình tham chiếu là một cách triển khai đơn giản dùng để xác định kết quả mong đợi. Nó đóng vai trò **oracle**: với cùng đầu vào và cùng chuỗi thao tác, oracle cho biết hành vi đúng theo hợp đồng đã chọn.

Ví dụ, nếu đang kiểm thử một min-heap tự cài đặt, mô hình tham chiếu có thể là một list được sắp xếp sau mỗi lần chèn. Khi cần lấy phần tử nhỏ nhất, mô hình lấy phần tử ở đầu list. Cách này chậm hơn heap, nhưng dễ đọc và dễ kiểm chứng.

```text
                Cùng một operation trace
                         |
                +--------+--------+
                |                 |
                v                 v
        Implementation       Reference model
        (cấu trúc cần test)   (oracle đơn giản)
                |                 |
                v                 v
         Kết quả + state     Kết quả + state
                |                 |
                +--------+--------+
                         |
                         v
                  So sánh từng bước
                    /         \
                 Bằng nhau   Khác nhau
                    |           |
                  Tiếp tục    Ghi trace lỗi
```

Mô hình không cần có hiệu năng tốt. Nó cần:

- Có semantics giống hợp đồng của cấu trúc đang kiểm thử.
- Đủ đơn giản để có thể tin tưởng và review.
- Dùng một cách biểu diễn độc lập với implementation chính.
- Cho phép quan sát trạng thái hoặc kết quả cần so sánh.

## 3. Implementation và oracle phải độc lập

Nếu cả hai bên dùng cùng thuật toán, cùng helper hoặc cùng logic xử lý biên, một lỗi thiết kế có thể xuất hiện ở cả hai và test vẫn xanh.

Ví dụ:

| Implementation cần test | Mô hình tham chiếu đơn giản |
|---|---|
| Dynamic array tự quản lý capacity | Python list |
| Linked queue | collections.deque |
| Open-addressing hash table | dict |
| Binary heap | List luôn được sắp xếp |
| Binary search tree | Sorted list và binary search |
| Disjoint set / Union-Find | Danh sách các tập hợp rời nhau |
| Trie | Set các chuỗi đã thêm |
| Graph adjacency structure | Set các cặp đỉnh/cạnh |

Oracle có thể dùng một cấu trúc khác với implementation. Ví dụ, không nên kiểm thử heap bằng một heap thứ hai có cùng thuật toán; dùng sorted list sẽ độc lập hơn.

## 4. Bắt đầu từ hợp đồng thao tác

Trước khi viết oracle, hãy xác định chính xác API và semantics. Cùng tên thao tác có thể có quy ước khác nhau:

- Pop trên stack rỗng trả exception hay sentinel?
- Queue có cho phép giá trị null/None không?
- Map delete key không tồn tại trả false, None hay exception?
- Heap có cho phép phần tử trùng không?
- Comparator có xác định thứ tự ổn định khi hai phần tử bằng nhau không?
- Iterator có được phép tiếp tục khi cấu trúc bị sửa không?

Không thể kết luận implementation sai nếu mô hình và implementation đang tuân theo hai hợp đồng khác nhau. Viết hợp đồng trước, sau đó cho cả hai phía thực hiện cùng quy ước.

## 5. So sánh ba lớp kết quả

Một phép đối chiếu đầy đủ nên xem xét:

1. **Return value:** giá trị hoặc trạng thái trả về của thao tác.
2. **Exception:** thao tác không hợp lệ có ném đúng loại lỗi không?
3. **Observable state:** sau thao tác, nội dung logic có giống nhau không?

Chỉ so sánh return value là chưa đủ. Ví dụ, hash table có thể trả đúng value cho key vừa chèn nhưng vô tình làm mất một key khác do collision. Kiểm tra toàn bộ tập key/value sau mỗi bước sẽ phát hiện lỗi đó sớm.

Không nhất thiết so sánh byte nội bộ, capacity hay layout bộ nhớ. Hai cấu trúc có thể biểu diễn cùng một trạng thái logic bằng cách khác nhau.

## 6. Operation trace

Operation trace là chuỗi thao tác được biểu diễn thành dữ liệu. Ví dụ cho stack:

```text
[
  ("push", 4),
  ("push", 9),
  ("peek",),
  ("pop",),
  ("push", 2),
  ("pop",),
  ("pop",)
]
```

Trace này được chạy trên cả stack thật và mô hình list. Nếu khác nhau ở bước 6, ta biết lỗi xuất hiện sau một chuỗi cụ thể thay vì phải đoán từ kết quả cuối.

Trace có thể được lưu lại thành JSON hoặc dạng văn bản để tái chạy. Với test ngẫu nhiên, luôn ghi seed và trace đầy đủ khi thất bại.

## 7. So sánh sau mỗi thao tác

Giả sử hai bên bắt đầu ở trạng thái rỗng. Với từng operation:

1. Gọi thao tác trên implementation.
2. Gọi thao tác tương ứng trên oracle.
3. Chuẩn hóa return value hoặc exception.
4. So sánh hai kết quả.
5. So sánh trạng thái quan sát được.
6. Kiểm tra invariant riêng của implementation.

So sánh từng bước giúp tìm lỗi gần thời điểm nó xuất hiện. Nếu chỉ so sánh sau 10.000 thao tác, trạng thái đã sai từ lâu và operation gây lỗi có thể khó xác định.

## 8. Reference model cho stack

Stack tuân theo LIFO: phần tử được push sau cùng sẽ được pop trước. Python list có thể làm mô hình:

```python
class StackModel:
    def __init__(self):
        self.items = []

    def push(self, value):
        self.items.append(value)

    def pop(self):
        if not self.items:
            raise IndexError("pop from empty stack")
        return self.items.pop()

    def peek(self):
        if not self.items:
            raise IndexError("peek from empty stack")
        return self.items[-1]

    def snapshot(self):
        return tuple(reversed(self.items))
```

Mô hình dùng list và thao tác ở cuối list. Nó không cần mô phỏng capacity, resize hoặc cách lưu node của implementation.

## 9. Reference model cho queue

Queue tuân theo FIFO: phần tử vào trước được lấy ra trước. Dùng deque làm oracle:

```python
from collections import deque


class QueueModel:
    def __init__(self):
        self.items = deque()

    def enqueue(self, value):
        self.items.append(value)

    def dequeue(self):
        if not self.items:
            raise IndexError("dequeue from empty queue")
        return self.items.popleft()

    def front(self):
        if not self.items:
            raise IndexError("front from empty queue")
        return self.items[0]

    def snapshot(self):
        return tuple(self.items)
```

Deque là mô hình phù hợp cho queue vì thao tác ở hai đầu rõ ràng. Nếu implementation cần test là circular buffer hoặc linked queue, hai cách biểu diễn độc lập giúp phát hiện lỗi wrap-around, head/tail và xử lý queue rỗng.

## 10. Reference model cho map

Map ánh xạ key tới value. Dict có thể làm oracle cho custom hash table:

```python
class MapModel:
    def __init__(self):
        self.data = {}

    def put(self, key, value):
        existed = key in self.data
        old_value = self.data.get(key)
        self.data[key] = value
        return existed, old_value

    def get(self, key):
        if key not in self.data:
            return False, None
        return True, self.data[key]

    def delete(self, key):
        if key not in self.data:
            return False
        del self.data[key]
        return True

    def snapshot(self):
        return dict(self.data)
```

Ví dụ trên định nghĩa rõ get trả về cặp (found, value), nhờ vậy phân biệt key không tồn tại với key có value là None. Nếu API thật dùng sentinel hoặc exception, adapter cần chuyển cả hai phía về cùng semantics.

## 11. Reference model cho min-heap

Một list được giữ theo thứ tự tăng dần là oracle đơn giản cho min-heap:

```python
from bisect import insort


class MinHeapModel:
    def __init__(self):
        self.items = []

    def push(self, value):
        insort(self.items, value)

    def peek(self):
        if not self.items:
            raise IndexError("peek from empty heap")
        return self.items[0]

    def pop(self):
        if not self.items:
            raise IndexError("pop from empty heap")
        return self.items.pop(0)

    def snapshot(self):
        return tuple(self.items)
```

Chèn vào list có thứ tự tốn O(n), pop đầu list cũng tốn O(n). Điều đó chấp nhận được trong test với dữ liệu nhỏ. Mục tiêu là có oracle dễ hiểu để kiểm tra heap có trả phần tử nhỏ nhất đúng thứ tự không.

## 12. Reference model cho cây tìm kiếm

Với BST chứa khóa phân biệt, một sorted list là mô hình tham chiếu:

- Insert: dùng binary search tìm vị trí, sau đó chèn vào list.
- Contains: binary search.
- Delete: tìm khóa và xóa khỏi list.
- Minimum/maximum: lấy phần tử đầu/cuối.
- Rank: vị trí lower_bound.
- Select(i): lấy phần tử ở index i.

Sorted list có thể chậm O(n) khi insert/delete do phải dịch phần tử, nhưng nó đơn giản hơn logic pointer, rotation và metadata của cây. Khi kiểm thử BST cân bằng, AVL hoặc Red-Black Tree, oracle không cần tái tạo cân bằng.

## 13. Reference model cho Disjoint Set Union

Với Union-Find, mô hình đơn giản là một danh sách các tập hợp rời nhau:

```text
Ban đầu:
{0} {1} {2} {3} {4}

union(0, 2):
{0, 2} {1} {3} {4}

union(1, 3):
{0, 2} {1, 3} {4}

union(2, 3):
{0, 1, 2, 3} {4}
```

Oracle tìm tập chứa u và tập chứa v; nếu khác nhau thì gộp hai tập. find(u)==find(v) trong implementation phải tương đương với việc u và v nằm trong cùng một tập của oracle. Mô hình O(n) cho mỗi thao tác nhưng rất dễ kiểm tra.

## 14. Adapter: nối API khác nhau vào cùng harness

Implementation và oracle có thể đặt tên method hoặc cách trả kết quả khác nhau. Adapter chuyển chúng về một giao diện test chung:

```text
Operation trace
      |
      v
  Test adapter
   /       \
  v         v
SUT API   Model API
  |         |
  +----+----+
       |
       v
  Normalize outcome
       |
       v
  Compare result/state
```

Adapter chỉ nên chuyển đổi giao diện và cách biểu diễn kết quả. Không nên chứa lại thuật toán của implementation, nếu không oracle sẽ mất tính độc lập.

## 15. Chuẩn hóa return value và exception

Một thao tác có thể trả kết quả hoặc ném exception. Có thể chuẩn hóa thành hai dạng:

- ("return", value)
- ("raise", exception_type)

Khi so sánh exception, thường chỉ so loại exception được hợp đồng yêu cầu. So message quá chặt có thể làm test phụ thuộc câu chữ của runtime. Nếu API cam kết error code cụ thể, hãy so error code.

Ví dụ: cả hai stack đều phải ném IndexError khi pop rỗng. Nếu implementation trả None còn oracle ném IndexError, đó là khác biệt contract và test phải thất bại.

## 16. Harness đối chiếu tổng quát

Một harness có thể nhận hai đối tượng, trace và hai hàm quan sát trạng thái:

```python
from copy import deepcopy


def capture(call):
    try:
        return ("return", call())
    except Exception as error:
        return ("raise", type(error))


def compare_trace(
    implementation,
    model,
    trace,
    observe_implementation,
    observe_model,
):
    for step, (method_name, args) in enumerate(trace):
        # Mỗi phía nhận một bản sao để một thao tác mutate argument
        # không làm thay đổi đầu vào mà phía còn lại sắp nhận.
        actual_args = deepcopy(args)
        expected_args = deepcopy(args)
        actual = capture(
            lambda: getattr(implementation, method_name)(*actual_args)
        )
        expected = capture(
            lambda: getattr(model, method_name)(*expected_args)
        )

        if actual != expected:
            raise AssertionError(
                f"step {step}: {method_name}{args}; "
                f"actual={actual!r}, expected={expected!r}"
            )

        actual_state = observe_implementation(implementation)
        expected_state = observe_model(model)
        if actual_state != expected_state:
            raise AssertionError(
                f"state mismatch at step {step}: "
                f"operation={method_name}{args}; "
                f"actual={actual_state!r}, expected={expected_state!r}"
            )
```

Hàm capture giúp so sánh cả return và exception. Nếu thao tác ném lỗi, state vẫn được quan sát sau đó; điều này giúp phát hiện trường hợp thao tác thất bại nhưng đã làm hỏng cấu trúc trước khi ném.

Trong test thực tế, nên bắt các exception mà hợp đồng cho phép. Không nên bắt BaseException vì như vậy có thể che giấu KeyboardInterrupt hoặc SystemExit.

## 17. Chạy trace trên stack

Để harness hoạt động, implementation cần có cùng tên thao tác và adapter quan sát stack từ trên xuống dưới. Dùng linked stack làm implementation và Python list làm oracle để hai cách biểu diễn độc lập:

```python
class _StackNode:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedStack:
    def __init__(self):
        self._head = None
        self._size = 0

    def push(self, value):
        self._head = _StackNode(value, self._head)
        self._size += 1

    def pop(self):
        if self._head is None:
            raise IndexError("pop from empty stack")
        value = self._head.value
        self._head = self._head.next
        self._size -= 1
        return value

    def peek(self):
        if self._head is None:
            raise IndexError("peek from empty stack")
        return self._head.value

    def __iter__(self):
        node = self._head
        while node is not None:
            yield node.value
            node = node.next


def observe_stack(stack):
    return tuple(stack)


def observe_stack_model(model):
    return model.snapshot()


trace = [
    ("push", (4,)),
    ("push", (9,)),
    ("peek", ()),
    ("pop", ()),
    ("push", (2,)),
    ("pop", ()),
    ("pop", ()),
    ("pop", ()),  # cả hai phía phải ném IndexError và giữ state rỗng
]

compare_trace(
    LinkedStack(),
    StackModel(),
    trace,
    observe_stack,
    observe_stack_model,
)
```

Trace có thể được viết thủ công hoặc sinh tự động. Dùng cùng adapter cho mọi lần chạy để bảo đảm so sánh cùng thứ tự quan sát. Với argument là object mutable không thể deepcopy, hãy tạo hai input độc lập bằng factory; không truyền cùng một object cho hai phía nếu một thao tác có thể sửa nó.

## 18. Sinh trace ngẫu nhiên có thể tái lập

Random testing khám phá nhiều tổ hợp thao tác mà ví dụ thủ công khó bao phủ. Luôn dùng seed cố định khi chạy test:

```python
import random


def make_stack_trace(seed, operation_count):
    rng = random.Random(seed)
    trace = []

    for _ in range(operation_count):
        if rng.random() < 0.6:
            trace.append(("push", (rng.randint(-20, 20),)))
        else:
            trace.append(("pop", ()))
    return trace


trace = make_stack_trace(seed=2026, operation_count=500)
```

Seed giúp tái tạo cùng chuỗi thao tác khi test thất bại. Không dùng random global state chung giữa nhiều test vì thứ tự chạy test có thể làm thay đổi dữ liệu được sinh.

## 19. Model-based testing: sinh thao tác theo trạng thái

Model-based testing dùng chính trạng thái oracle để quyết định thao tác nào được sinh tiếp theo. Ví dụ:

- Nếu stack rỗng, có thể push hoặc thử pop để kiểm tra exception.
- Nếu queue không rỗng, có thể dequeue hoặc front.
- Nếu map có key, có thể update/delete key đó.
- Nếu heap không rỗng, có thể pop; nếu rỗng, thử pop để kiểm tra contract.

Sinh thao tác có điều kiện giúp tạo nhiều chuỗi hợp lệ, đồng thời vẫn có thể chủ động thêm thao tác biên không hợp lệ. Oracle là nguồn sự thật để biết trạng thái hiện tại, không dùng trạng thái nội bộ của implementation để quyết định trace.

## 20. Bao phủ trạng thái biên

Test nên có cả chuỗi phổ biến và chuỗi biên:

| Cấu trúc | Trạng thái cần kiểm tra |
|---|---|
| Dynamic array | Rỗng, capacity 0/1, đầy, resize, shrink, insert đầu/cuối |
| Linked list | Rỗng, một node, xóa head/tail, xóa node duy nhất |
| Stack | Pop/peek rỗng, push nhiều, pop tới rỗng |
| Queue/deque | Wrap-around, đầy, rỗng, enqueue/dequeue xen kẽ |
| Hash table | Collision, tombstone, resize, key trùng, delete key thiếu |
| BST | Khóa nhỏ nhất/lớn nhất, node lá, một con, hai con |
| Heap | Phần tử trùng, tăng/giảm key, pop tới rỗng |
| Union-Find | Union cùng component, union lặp, phần tử chưa nối |
| Trie | Chuỗi rỗng, prefix, chuỗi trùng, ký tự biên |

Random testing có thể không sinh đúng tình huống resize tại capacity cụ thể hoặc collision có chủ đích. Hãy kết hợp trace được thiết kế thủ công với trace ngẫu nhiên.

## 21. Kiểm tra invariant song song với oracle

Oracle trả lời “kết quả có giống mô hình không?”. Invariant trả lời “cấu trúc nội bộ có còn hợp lệ không?”. Hai cách kiểm tra bổ sung cho nhau.

Ví dụ:

- Dynamic array: 0≤size≤capacity; mọi phần tử logic nằm trong vùng hợp lệ.
- Linked list: số node đếm được bằng size; tail.next là null.
- Stack: size khớp số phần tử; thứ tự pop là LIFO.
- Queue vòng: head/tail/size nhất quán và không đọc ô chưa khởi tạo.
- Hash table: mọi key đang sống có thể được tìm thấy theo probe sequence.
- BST: inorder traversal tăng nghiêm ngặt nếu key duy nhất.
- Heap: parent không lớn hơn child trong min-heap.
- Union-Find: find(u)==find(v) khi và chỉ khi oracle xếp chúng cùng nhóm.

Một cấu trúc có thể trả đúng vài truy vấn nhưng đã vi phạm invariant, khiến lỗi chỉ lộ ra ở thao tác sau. Kiểm tra invariant sau mỗi bước giúp bắt lỗi sớm.

## 22. So sánh thứ tự và nội dung đúng semantics

Không phải mọi cấu trúc đều cam kết thứ tự duyệt:

- Với map không có ordering contract, so sánh mapping theo key/value, không so thứ tự iteration.
- Với set, so tập phần tử, không so thứ tự.
- Với ordered map hoặc BST, phải so thứ tự nếu API cam kết.
- Với heap, không so toàn bộ mảng nội bộ; so min/pop sequence hoặc heap property.
- Với graph không có thứ tự adjacency, so tập cạnh; nếu thứ tự cạnh có ý nghĩa thì so list.

So sánh quá chặt có thể tạo false failure; so sánh quá lỏng có thể bỏ sót lỗi. Chọn phép quan sát đúng với hợp đồng công khai.

## 23. Duplicate và equality

Các cấu trúc xử lý phần tử trùng khác nhau:

- Set loại bỏ phần tử trùng.
- Multiset giữ số lần xuất hiện.
- Map ghi đè value cho key đã tồn tại.
- Priority queue thường cho phép nhiều phần tử có cùng priority.
- BST có thể từ chối duplicate, đếm multiplicity hoặc đặt duplicate về một phía.

Oracle phải dùng cùng semantics. Nếu heap cho phép duplicate, mô hình sorted list cũng phải giữ mọi lần xuất hiện. Nếu map overwrite key, oracle không được thêm một entry mới cho cùng key.

Với object tùy chỉnh, phân biệt equality và identity. Nếu API dùng equality theo giá trị, oracle cần so theo equality; nếu API quản lý node theo identity, test cần kiểm tra identity ở đúng chỗ.

## 24. Metamorphic testing

Đôi khi khó biết output chính xác cho một input lớn, nhưng ta biết quan hệ phải đúng giữa nhiều lần chạy. Đó là **metamorphic relation**.

Ví dụ:

- Push x rồi pop ngay phải trả x nếu không có thao tác xen giữa.
- Enqueue x rồi dequeue ngay phải trả x nếu queue trước đó không đổi.
- Union(u,v) hai lần có cùng kết quả partition như union một lần.
- Insert key vào set hai lần không làm tăng size lần thứ hai.
- Sort một dãy đã sort không thay đổi dãy.
- Heap pop toàn bộ phải tạo ra dãy không giảm.
- Reverse hai lần phải khôi phục thứ tự ban đầu.

Metamorphic test không thay thế oracle; nó tạo thêm góc kiểm tra độc lập, đặc biệt hữu ích khi oracle khó xây.

## 25. Thu nhỏ trace khi có lỗi

Một trace ngẫu nhiên có thể dài hàng nghìn thao tác. Khi phát hiện sai khác, mục tiêu là tìm chuỗi ngắn nhất vẫn tái hiện lỗi:

1. Lưu seed, trace và bước đầu tiên sai khác.
2. Thử bỏ một đoạn thao tác.
3. Chạy lại test; nếu lỗi còn, giữ trace ngắn hơn.
4. Lặp lại với các đoạn nhỏ hơn.
5. Rút gọn giá trị đầu vào, ví dụ số lớn thành 0, 1 hoặc -1.
6. Giữ lại trace tối thiểu và thêm thành regression test cố định.

Quá trình này gọi là shrinking hoặc delta debugging. Một property-testing framework có thể tự shrink danh sách thao tác và giá trị. Với harness tự viết, có thể xóa từng chunk rồi thử lại.

## 26. Ví dụ lỗi collision trong hash table

Giả sử hash table dùng open addressing và xóa bằng tombstone. Một trace nhỏ:

```text
put(A, 10)
put(B, 20)      # A và B collision
delete(A)
get(B)
```

Kết quả đúng của get(B) vẫn là 20. Nếu implementation dừng probe ngay khi gặp slot đã xóa, nó có thể báo không tìm thấy B. Oracle dict vẫn giữ B, nên differential test phát hiện lỗi.

Ví dụ này cho thấy một lỗi không xuất hiện ở thao tác insert/get đơn giản; nó cần chuỗi collision rồi delete rồi lookup.

## 27. Ví dụ lỗi wrap-around trong circular queue

Circular queue thường có buffer kích thước C và index quay về đầu khi chạm cuối:

\[
next(i)=(i+1)\bmod C.
\]

Trace nên buộc head/tail vượt qua cuối buffer:

```text
enqueue(A)
enqueue(B)
enqueue(C)
dequeue()       # lấy A
enqueue(D)      # ghi vào vùng đầu buffer
dequeue()       # B
dequeue()       # C
dequeue()       # D
```

Một implementation sai có thể ghi đè phần tử chưa lấy hoặc tính size sai khi head==tail. Oracle deque cho thứ tự FIFO chính xác để đối chiếu.

## 28. Ví dụ heap và kiểm tra đa tập

Với heap, chỉ kiểm tra phần tử pop tiếp theo chưa đủ. Cần kiểm tra:

- Tất cả phần tử đã push nhưng chưa pop vẫn tồn tại.
- Không có phần tử thừa hoặc mất.
- Pop liên tiếp tạo thứ tự không giảm.
- Peek không làm thay đổi heap.

Có thể so multiset bằng Counter hoặc sorted list. Không so trực tiếp mảng nội bộ của heap với sorted list vì hai cách lưu có layout khác nhau.

## 29. Kiểm tra cây tìm kiếm bằng nhiều quan sát

Với BST, đối chiếu sorted list cho kết quả của:

- contains(key)
- insert(key)
- delete(key)
- minimum/maximum
- rank(key)
- select(index)
- range(low, high)

Ngoài ra, kiểm tra invariant bằng inorder traversal. Nếu API có subtree size, kiểm tra metadata bằng cách tính lại số node từ dưới lên. Một cây có thứ tự đúng nhưng metadata sai có thể làm rank/select trả kết quả sai.

## 30. Kiểm tra graph bằng mô hình cạnh đơn giản

Graph có thể được mô hình hóa bằng set các cạnh:

```python
class GraphModel:
    def __init__(self, directed=False):
        self.directed = directed
        self.edges = set()

    def add_edge(self, source, target):
        self.edges.add((source, target))
        if not self.directed:
            self.edges.add((target, source))

    def has_edge(self, source, target):
        return (source, target) in self.edges

    def remove_edge(self, source, target):
        self.edges.discard((source, target))
        if not self.directed:
            self.edges.discard((target, source))

    def snapshot(self):
        return set(self.edges)
```

Mô hình này thích hợp cho graph không có cạnh song song và không cần lưu trọng số. Nếu graph hỗ trợ multigraph, self-loop, edge ID hoặc trọng số, oracle phải mở rộng để giữ đầy đủ semantics đó.

## 31. Kiểm thử thao tác lỗi và không làm thay đổi state

Một thao tác thất bại thường phải giữ nguyên trạng thái:

- Pop stack rỗng không làm size âm.
- Delete key thiếu không làm thay đổi các key khác.
- Insert dữ liệu không hợp lệ không để lại node dở dang.
- Index ngoài phạm vi không làm dịch chuyển phần tử.
- Union với vertex không hợp lệ phải theo đúng contract, không nối nhầm component.

Trong harness, sau khi so exception, tiếp tục so state. Đây là cách phát hiện lỗi “ném exception sau khi đã sửa một phần”.

## 32. Kiểm tra snapshot, iterator và version

Một số cấu trúc trả iterator hoặc snapshot. Hợp đồng cần xác định:

- Iterator có fail-fast khi cấu trúc thay đổi không?
- Iterator có snapshot semantics hay đọc dữ liệu live?
- Snapshot cũ có giữ nguyên sau update không?
- Iterator có được dùng sau khi xóa node hoặc đóng resource không?

Reference model có thể giữ một bản copy của trạng thái tại thời điểm tạo snapshot. Sau đó cập nhật implementation và model; iterator snapshot cũ vẫn phải trả cùng nội dung nếu contract yêu cầu snapshot.

Không dùng một iterator đang bị invalidated để so sánh. Trước hết xác định hành vi iterator sau mutation theo tài liệu API.

## 33. Độ phức tạp của oracle

Oracle thường chậm hơn implementation:

| Cấu trúc | Implementation mục tiêu | Oracle đơn giản |
|---|---|---|
| Stack | O(1) push/pop | List append/pop O(1) amortized |
| Queue vòng | O(1) enqueue/dequeue | Deque O(1) ở hai đầu |
| Hash table | O(1) trung bình | Dict O(1) trung bình |
| Heap | O(log n) push/pop | Sorted list O(n) |
| BST cân bằng | O(log n) lookup/update | Sorted list insert/delete O(n) |
| Union-Find | Gần O(1) amortized | Scan nhóm O(n) |

Điều đó không phải vấn đề nếu test dùng kích thước nhỏ và vừa. Đừng dùng oracle chậm để benchmark hiệu năng. Tách correctness testing khỏi performance testing.

## 34. Hạn chế và rủi ro của differential testing

Differential testing rất hữu ích nhưng không chứng minh chương trình hoàn toàn đúng:

- Oracle cũng có thể có bug.
- Hai bên có thể cùng hiểu sai contract.
- Random generator có thể bỏ sót trạng thái hiếm.
- Adapter có thể chuẩn hóa sai và che giấu khác biệt.
- So sánh state có thể bỏ qua một invariant không quan sát được.
- Kết quả đúng trên input nhỏ không chứng minh độ phức tạp hoặc memory safety.
- Test tuần tự không chứng minh cấu trúc thread-safe.

Giảm rủi ro bằng cách dùng oracle độc lập, ví dụ cố định đã review, invariant, metamorphic relation, fuzzing, boundary tests và stress tests riêng.

## 35. Tổ chức regression test

Mỗi khi tìm được lỗi:

1. Rút gọn trace thành ca nhỏ.
2. Đặt tên test theo invariant bị vi phạm.
3. Ghi input/seed cố định.
4. Giữ test chạy nhanh và độc lập.
5. Không xóa test sau khi sửa lỗi.

Ví dụ tên test:

```text
test_hash_table_lookup_survives_tombstone_before_collision
test_circular_queue_wraparound_preserves_fifo
test_heap_pop_returns_all_duplicates
test_bst_delete_two_children_preserves_rank
test_union_same_component_is_idempotent
```

Một bộ regression tốt mô tả những lỗi hệ thống từng gặp, không chỉ liệt kê các method.

## 36. Những lỗi thường gặp khi viết oracle

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Oracle dùng cùng thuật toán với SUT | Hai bên có thể cùng sai | Dùng cách biểu diễn độc lập |
| Chỉ so kết quả cuối | Khó tìm bước gây lỗi | So sau từng thao tác |
| Không xác định semantics empty/error | Test báo sai hoặc bỏ lỗi | Viết contract trước |
| So thứ tự iteration không được bảo đảm | False failure | So theo set/map semantics |
| Bỏ qua duplicate | Sai size hoặc số lần xuất hiện | Chọn set/multiset/map đúng contract |
| Không kiểm tra state sau exception | Bỏ sót partial mutation | So state ngay cả khi thao tác lỗi |
| Random không có seed | Không tái tạo được lỗi | Ghi seed và trace |
| Trace quá dài không shrink | Debug khó | Delta debugging/shrinking |
| Oracle quá lớn | Test chậm | Giữ test data nhỏ, oracle trực tiếp |
| Chỉ test random | Bỏ sót boundary hiếm | Thêm test biên có chủ đích |
| Dùng correctness test để đo tốc độ | Kết luận hiệu năng sai | Benchmark riêng |
| Dùng test tuần tự để kết luận thread-safe | Không phát hiện race | Stress/concurrency test riêng |

## 37. Bài tập vận dụng

**Bài 1 — Chọn oracle.** Cấu trúc nào phù hợp làm oracle cho một circular queue?

**Gợi ý:** collections.deque.

**Bài 2 — Chọn oracle.** Cấu trúc nào đơn giản để kiểm tra min-heap?

**Gợi ý:** Một sorted list, chèn bằng bisect.insort và pop ở đầu.

**Bài 3 — Contract.** Vì sao phải thống nhất hành vi pop trên stack rỗng trước khi đối chiếu?

**Gợi ý:** Nếu một bên trả sentinel và bên kia ném exception, hai semantics khác nhau; cần xác định hợp đồng.

**Bài 4 — Trace.** Tạo trace ngắn làm lộ lỗi tombstone trong open-addressing hash table.

**Gợi ý:** Insert hai key collision, xóa key đầu, lookup key sau.

**Bài 5 — State.** Vì sao cần so trạng thái sau mỗi thao tác thay vì chỉ so kết quả cuối?

**Gợi ý:** Lỗi có thể xảy ra sớm nhưng chỉ làm sai kết quả của thao tác về sau.

**Bài 6 — Random seed.** Seed cố định giúp ích gì?

**Gợi ý:** Tái tạo đúng chuỗi thao tác gây lỗi.

**Bài 7 — Invariant.** Nêu invariant của min-heap.

**Gợi ý:** Mỗi node cha không lớn hơn các node con.

**Bài 8 — Duplicate.** Vì sao oracle cho heap phải giữ các phần tử trùng?

**Gợi ý:** Priority queue thường cho phép cùng một giá trị xuất hiện nhiều lần.

**Bài 9 — Shrinking.** Trace 1.000 thao tác làm test fail. Bước đầu để tìm ca nhỏ là gì?

**Gợi ý:** Thử bỏ từng đoạn thao tác và chạy lại để xem lỗi còn không.

**Bài 10 — Metamorphic.** Quan hệ nào phải đúng nếu push(x) được theo ngay bởi pop() và không có thao tác xen giữa?

**Gợi ý:** Pop phải trả lại x.

**Bài 11 — Giới hạn.** Vì sao differential testing tuần tự không chứng minh thread safety?

**Gợi ý:** Nó không tạo interleaving giữa các luồng và không kiểm tra race.

**Bài 12 — Regression.** Khi đã tìm được bug wrap-around trong queue, nên lưu lại điều gì?

**Gợi ý:** Trace tối thiểu thành test cố định để ngăn lỗi quay lại.

## 38. Checklist đối chiếu với mô hình tham chiếu

Trước khi hoàn tất một bộ test, hãy kiểm tra:

1. **Contract:** semantics của thao tác và lỗi đã rõ?
2. **Oracle:** mô hình có đơn giản và độc lập?
3. **Adapter:** chuyển API có giữ nguyên semantics?
4. **Trace:** cùng chuỗi thao tác chạy trên hai bên?
5. **Outcome:** so return value và exception?
6. **State:** so trạng thái quan sát được sau mỗi bước?
7. **Invariant:** kiểm tra bất biến riêng của implementation?
8. **Boundary:** có empty, singleton, duplicate, full và resize?
9. **Random:** có seed và trace tái lập?
10. **Model-based:** thao tác có được sinh theo trạng thái oracle?
11. **Metamorphic:** có kiểm tra các quan hệ độc lập?
12. **Shrinking:** có cách rút gọn trace gây lỗi?
13. **Regression:** lỗi cũ đã trở thành test cố định?
14. **Semantics:** thứ tự, equality và duplicate có đúng contract?
15. **Performance:** correctness test được tách khỏi benchmark?
16. **Concurrency:** có stress test riêng nếu cấu trúc được dùng đa luồng?
17. **Reproducibility:** log seed, input, version và bước đầu tiên sai?
18. **Oracle review:** có test độc lập xác nhận chính oracle?

## 39. Tổng kết

**Đối chiếu với mô hình tham chiếu là cách kiểm tra một cấu trúc dữ liệu bằng cách chạy cùng operation trace trên implementation và một oracle đơn giản, độc lập.** Stack có thể đối chiếu với list, queue với deque, map với dict, heap với sorted list, BST với sorted list và Union-Find với danh sách các tập hợp rời nhau. Sau mỗi thao tác, hãy so kết quả, exception và trạng thái logic; đồng thời kiểm tra invariant riêng của cấu trúc.

Trace ngẫu nhiên có seed giúp khám phá chuỗi thao tác khó đoán và tái tạo lỗi. Model-based testing sinh thao tác dựa trên trạng thái oracle; metamorphic testing bổ sung quan hệ phải đúng; shrinking rút trace dài thành ca tối thiểu để đưa vào regression suite. Oracle cần đơn giản và độc lập, nhưng vẫn phải tuân theo đúng contract của API.

Differential testing không thay thế review, proof, benchmark hoặc concurrency stress test. Nó đặc biệt mạnh trong việc tìm lỗi tương tác giữa nhiều thao tác—như collision rồi delete, wrap-around, resize hoặc cập nhật metadata—mà ví dụ đơn lẻ thường bỏ sót. **Một mô hình tham chiếu dễ tin cậy biến hành vi mong đợi thành thứ có thể so sánh tự động ở từng bước.**
