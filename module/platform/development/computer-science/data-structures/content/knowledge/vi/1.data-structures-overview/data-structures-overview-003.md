# Phân biệt kiểu dữ liệu, kiểu dữ liệu trừu tượng và cách cài đặt

Khi học cấu trúc dữ liệu, ta thường nghe các từ *kiểu dữ liệu* (data type), *kiểu dữ liệu trừu tượng* (abstract data type, viết tắt **ADT**) và *cách cài đặt* (implementation). Chúng liên quan chặt chẽ nhưng trả lời **ba câu hỏi khác nhau**:

- **Kiểu dữ liệu:** Dữ liệu có thể mang những giá trị gì, và những phép toán nào là hợp lệ?
- **ADT:** Người dùng được phép thực hiện những thao tác nào, và các thao tác phải có hành vi ra sao?
- **Cách cài đặt:** Các giá trị được lưu trong bộ nhớ thế nào, và những thuật toán nào thực hiện các thao tác đó?

Phân biệt ba mức này giúp ta chọn đúng cấu trúc cho bài toán, thay đổi cách lưu trữ mà không làm hỏng chương trình sử dụng nó, và đánh giá đúng chi phí thời gian lẫn bộ nhớ.

## 1. Nhìn cùng một đối tượng ở ba mức

Giả sử cần lưu lịch sử thao tác để hoàn tác (*undo*). Thao tác được thêm sau cùng phải được lấy ra trước tiên.

| Mức xem xét | Câu hỏi chính | Ví dụ trong chức năng undo |
|---|---|---|
| Kiểu dữ liệu | Một thao tác được biểu diễn bằng giá trị gì? | `EditAction` có thể chứa loại thao tác, vị trí và nội dung thay đổi. |
| ADT | Lịch sử phải cho phép làm gì? | **Stack**: `push(action)`, `pop()`, `peek()`, kiểm tra rỗng; tuân theo **LIFO** (*last in, first out*). |
| Cách cài đặt | Lưu các thao tác và thực hiện `push/pop` bằng gì? | Mảng động, hoặc danh sách liên kết với đầu danh sách là đỉnh stack. |

Điểm quan trọng: **kiểu phần tử** và **quy tắc truy cập tập hợp phần tử** không phải cùng một điều. Stack có thể chứa số nguyên, chuỗi hay đối tượng `EditAction`; thay kiểu phần tử không làm thay đổi quy tắc LIFO.

```mermaid
flowchart TD
    A["Kiểu phần tử: EditAction"] --> B["ADT Stack: push / pop / peek, LIFO"]
    B --> C["Cài đặt bằng mảng động"]
    B --> D["Cài đặt bằng danh sách liên kết"]
    C --> E["Ứng dụng: hoàn tác"]
    D --> E
```

## 2. Kiểu dữ liệu (data type): tập giá trị và thao tác hợp lệ

Một kiểu dữ liệu quy định các giá trị mà biến hoặc biểu thức có thể biểu diễn và những thao tác có ý nghĩa với các giá trị ấy. Trong ngôn ngữ lập trình, kiểu còn giúp kiểm tra chương trình và xác định cách các phép toán được sử dụng.

Ví dụ:

- `int`: các giá trị nguyên; thường hỗ trợ cộng, trừ, so sánh, v.v.
- `bool`: `True` hoặc `False`; hỗ trợ các phép toán logic.
- `str`: chuỗi ký tự; có thể nối chuỗi, truy cập ký tự theo vị trí.
- Một kiểu do người lập trình định nghĩa như `EditAction`: nhóm các thuộc tính cần cho một thao tác chỉnh sửa.

```python
from dataclasses import dataclass

@dataclass
class EditAction:
    position: int
    old_text: str
    new_text: str

action = EditAction(position=4, old_text="a", new_text="b")
```

Ở đây, `EditAction` cho biết *một phần tử* có hình dạng gì. Nó chưa nói lịch sử thao tác nên ưu tiên phần tử nào khi hoàn tác. Quy tắc ấy thuộc về ADT của cấu trúc lưu lịch sử.

**Lưu ý về thuật ngữ:** Trong lý thuyết, một ADT cũng có thể được xem là một kiểu dữ liệu được đặc tả trừu tượng. Vì vậy, hai khái niệm không phải hai tập hợp hoàn toàn tách biệt. Cách phân biệt hữu ích khi thiết kế là: *kiểu dữ liệu* nói về giá trị và phép toán được cung cấp, còn *ADT* nhấn mạnh hợp đồng hành vi độc lập với biểu diễn nội bộ.

## 3. ADT (abstract data type): hợp đồng hành vi

ADT mô tả một tập trạng thái logic, các phép toán được phép gọi, điều kiện áp dụng và kết quả quan sát được. ADT **không bắt buộc** phải nói các phần tử nằm liên tiếp trong RAM, có dùng con trỏ hay không, hoặc thuật toán nào được chọn.

Với **Stack**, ta xem trạng thái logic là dãy `S = [x₁, x₂, ..., xₖ]`, trong đó `xₖ` là phần tử trên đỉnh:

| Thao tác | Ý nghĩa trong hợp đồng Stack |
|---|---|
| `push(x)` | Đưa `x` lên đỉnh; trạng thái mới là `[x₁, ..., xₖ, x]`. |
| `pop()` | Trả về `xₖ` và loại nó khỏi stack. |
| `peek()` | Trả về `xₖ` nhưng không thay đổi trạng thái. |
| `is_empty()` | Trả về đúng khi stack không chứa phần tử nào. |

Với stack rỗng, `pop()` và `peek()` không có phần tử để trả về. **Hợp đồng của một thư viện cụ thể** phải quy định cách xử lý: ví dụ, ném `IndexError`. Không phải mọi thư viện đều chọn cùng một cách xử lý trường hợp này.

Bất biến hành vi quan trọng của Stack là **LIFO**: sau `push(a)`, `push(b)`, phép `pop()` đầu tiên phải trả về `b`. Người dùng chỉ cần dựa vào quy tắc này và các thao tác đã được hứa hẹn.

Một số ADT thường gặp trong học phần cấu trúc dữ liệu:

| ADT hoặc mô hình dữ liệu | Đặc trưng cần giữ đúng | Thao tác tiêu biểu |
|---|---|---|
| **Stack** | Vào sau, ra trước (LIFO) | `push`, `pop`, `peek` |
| **Queue** | Vào trước, ra trước (FIFO) | `enqueue`, `dequeue`, `front` |
| **Set** | Mỗi giá trị chỉ xuất hiện một lần theo quan hệ bằng nhau đã định nghĩa | `add`, `remove`, `contains` |
| **Map / Dictionary** | Ánh xạ khóa sang giá trị; khóa là duy nhất | `put`, `get`, `remove` |
| **Priority Queue** | Phần tử có độ ưu tiên phù hợp được lấy ra trước | `insert`, `find_min`, `extract_min` |

Ở Priority Queue kiểu *min*, phần tử có khóa ưu tiên nhỏ nhất được chọn trước. Nếu các khóa bằng nhau, thứ tự giữa chúng cần được đặc tả riêng nếu ứng dụng yêu cầu tính ổn định.

### ADT khác interface ở đâu?

Một `interface` hoặc `Protocol` trong mã nguồn thường mô tả **tên phương thức và kiểu tham số / kết quả**. Đó là cách thể hiện một phần hợp đồng của ADT, nhưng chỉ chữ ký `pop() -> T` **không bảo đảm** cài đặt tuân theo LIFO. Để nhận đúng ADT, ta còn cần quy tắc ngữ nghĩa, điều kiện lỗi và kiểm thử hành vi.

## 4. Cách cài đặt (implementation): biểu diễn và thuật toán

Cách cài đặt chọn một biểu diễn bộ nhớ cụ thể rồi viết thuật toán để đáp ứng hợp đồng ADT. Hai cách cài đặt cùng một ADT có thể cho **kết quả quan sát được như nhau** nhưng dùng lượng bộ nhớ khác nhau và có độ phức tạp khác nhau.

Ví dụ với Stack:

- **Mảng động:** phần tử ở cuối mảng là đỉnh; `push` dùng thêm vào cuối, `pop` lấy ở cuối. Mảng có thể cần cấp phát lại khi đầy.
- **Danh sách liên kết đơn:** phần tử đầu danh sách là đỉnh; `push` tạo nút mới ở đầu, `pop` bỏ nút đầu. Mỗi nút cần thêm tham chiếu tới nút tiếp theo.

Các cách cài đặt phải duy trì **bất biến biểu diễn** của riêng mình. Với mảng động, đỉnh luôn ở vị trí cuối vùng chứa phần tử hợp lệ. Với danh sách liên kết, `head` luôn trỏ tới đỉnh (hoặc `None` khi rỗng); chuỗi nút đi từ `head` biểu diễn thứ tự từ đỉnh xuống đáy.

### Ví dụ Python: một hợp đồng, hai cài đặt

Đoạn mã chạy với Python 3.10 trở lên. `Stack` là giao diện kiểu; hai lớp bên dưới thực hiện cùng quy tắc LIFO và cùng ném `IndexError` khi lấy phần tử từ stack rỗng.

```python
from __future__ import annotations

from typing import Generic, Protocol, TypeVar

T = TypeVar("T")


class Stack(Protocol[T]):
    def push(self, value: T) -> None: ...
    def pop(self) -> T: ...
    def peek(self) -> T: ...
    def is_empty(self) -> bool: ...


class ArrayStack(Generic[T]):
    def __init__(self) -> None:
        self._data: list[T] = []

    def push(self, value: T) -> None:
        self._data.append(value)

    def pop(self) -> T:
        if self.is_empty():
            raise IndexError("pop from empty stack")
        return self._data.pop()

    def peek(self) -> T:
        if self.is_empty():
            raise IndexError("peek from empty stack")
        return self._data[-1]

    def is_empty(self) -> bool:
        return len(self._data) == 0


class _Node(Generic[T]):
    def __init__(self, value: T, next_node: _Node[T] | None = None):
        self.value = value
        self.next = next_node


class LinkedStack(Generic[T]):
    def __init__(self) -> None:
        self._head: _Node[T] | None = None

    def push(self, value: T) -> None:
        self._head = _Node(value, self._head)

    def pop(self) -> T:
        head = self._head
        if head is None:
            raise IndexError("pop from empty stack")
        self._head = head.next
        return head.value

    def peek(self) -> T:
        if self._head is None:
            raise IndexError("peek from empty stack")
        return self._head.value

    def is_empty(self) -> bool:
        return self._head is None


def check_lifo(stack: Stack[int]) -> None:
    assert stack.is_empty()
    stack.push(10)
    stack.push(20)
    assert stack.peek() == 20
    assert stack.pop() == 20
    assert stack.pop() == 10
    assert stack.is_empty()

    try:
        stack.pop()
    except IndexError:
        pass  # Đúng hợp đồng: không thể pop stack rỗng.
    else:
        raise AssertionError("pop() phải báo lỗi khi stack rỗng")


for implementation in (ArrayStack[int](), LinkedStack[int]()):
    check_lifo(implementation)

print("Cả hai cài đặt đều thỏa hợp đồng Stack")
```

Hàm `check_lifo` không cần biết stack được cài đặt bằng mảng hay liên kết. Đây là lợi ích trực tiếp của **lập trình theo hợp đồng trừu tượng**: phần mềm gọi ADT có thể được giữ nguyên khi cài đặt thay đổi, miễn hành vi đã cam kết vẫn được bảo toàn.

### So sánh độ phức tạp

Với `n` phần tử trong stack, xét hai cài đặt như đoạn mã trên:

| Phép toán / tài nguyên | Mảng động (cuối mảng là đỉnh) | Danh sách liên kết đơn (đầu là đỉnh) |
|---|---|---|
| `push` | **O(1) khấu hao**; có lần **O(n)** nếu phải tăng sức chứa | **O(1)** mỗi thao tác, không kể chi phí cấp phát thực tế |
| `pop` | **O(1) khấu hao** khi lấy ở cuối; việc thu nhỏ vùng nhớ có thể phát sinh chi phí | **O(1)** |
| `peek`, `is_empty` | **O(1)** | **O(1)** |
| Bộ nhớ lưu `n` phần tử | **O(n)**, có thể có ô dự trữ chưa dùng | **O(n)**, thêm tham chiếu và thông tin quản lý cho từng nút |
| Đặc điểm thực tế | Thường có tính cục bộ bộ nhớ tốt; đôi lúc cần cấp phát lại | Không cần dịch chuyển các phần tử khi thao tác ở đầu; mỗi nút có chi phí riêng |

**Khấu hao (amortized)** là chi phí trung bình tính trên một *chuỗi thao tác* theo cách phân tích toán học, không có nghĩa một lệnh riêng lẻ luôn chạy trong O(1). Với bảng băm, **trung bình/kỳ vọng** lại phụ thuộc vào giả thiết về hàm băm và phân bố khóa; không nên đánh đồng hai khái niệm.

Với Python, `list` trong những cài đặt phổ biến như CPython dùng mảng động. Thời gian thực tế còn phụ thuộc bộ cấp phát, bộ nhớ đệm CPU, kích thước đối tượng và môi trường chạy; độ phức tạp Big-O không tự quyết định cấu trúc nào luôn nhanh hơn.

## 5. Cùng một ADT có thể có nhiều cách cài đặt

Mẫu tư duy trên áp dụng cho các chủ đề khác trong học phần:

| Nhu cầu hành vi | ADT / mô hình logic | Hai cách biểu diễn hoặc cài đặt | Đánh đổi đáng chú ý |
|---|---|---|---|
| Xử lý công việc theo thứ tự đến | **Queue** (FIFO) | Mảng vòng (*circular buffer*); danh sách liên kết có cả `head/tail` | Cả hai có thể `enqueue/dequeue` O(1) khấu hao hoặc O(1); nếu dùng mảng rồi xóa phần tử đầu bằng dịch trái, `dequeue` sẽ là O(n). |
| Tìm giá trị theo khóa | **Map** | Bảng băm; cây tìm kiếm nhị phân tự cân bằng | Bảng băm thường O(1) kỳ vọng cho tra cứu; trường hợp xấu có thể O(n). Cây cân bằng tra cứu O(log n) và hỗ trợ thứ tự khóa. |
| Lấy nhiệm vụ có độ ưu tiên nhỏ nhất | **Priority Queue** | Binary min-heap; mảng chưa sắp xếp | Heap cho `find_min` O(1), thêm/lấy min O(log n). Mảng chưa sắp xếp có thể thêm cuối O(1) khấu hao nhưng tìm/lấy min O(n). |
| Kiểm tra phần tử đã xuất hiện | **Set** | Bảng băm; cây tìm kiếm cân bằng | Thường chọn bảng băm để kiểm tra thành viên nhanh; chọn cây nếu cần duyệt có thứ tự. |
| Biểu diễn đỉnh và cạnh | **Graph** (mô hình đồ thị) | Danh sách kề; ma trận kề | Danh sách kề tốn O(V + E) bộ nhớ; ma trận kề tốn O(V²) nhưng kiểm tra cạnh giữa hai đỉnh theo chỉ số là O(1). |

Trong dòng Graph, `V` là số đỉnh và `E` là số cạnh. Với danh sách kề thông thường, kiểm tra xem có cạnh từ `u` tới `v` có thể phải duyệt các láng giềng của `u`, mất O(deg(u)); chi phí có thể khác nếu mỗi danh sách kề dùng thêm bảng băm. Đây là ví dụ rõ nhất cho thấy **đổi biểu diễn có thể đổi độ phức tạp một thao tác**.

Một cấu trúc dữ liệu cụ thể cũng có thể phục vụ nhiều mục đích: mảng động có thể làm vùng chứa phần tử cho Stack, Queue với chỉ số vòng, hoặc danh sách truy cập theo chỉ số. Do đó, không nên đồng nhất tên một cấu trúc vật lý với tên ADT.

## 6. Phân biệt khi đọc mã và thiết kế API

Hãy xem ba câu mô tả:

1. “Mỗi bản ghi có `id: int` và `name: str`.” Đây chủ yếu là câu chuyện về **kiểu dữ liệu của bản ghi**.
2. “Thêm công việc vào cuối hàng; công việc đến trước được lấy ra trước.” Đây là **hợp đồng của Queue**.
3. “Lưu hàng đợi trong mảng, dùng hai chỉ số `front` và `rear`; khi đến cuối mảng thì quay về đầu.” Đây là **một cách cài đặt Queue bằng mảng vòng**.

Thiết kế tốt thường đi từ **yêu cầu hành vi → ADT → các thao tác thường xuyên và giới hạn tài nguyên → cài đặt**:

- Nếu chức năng cần *undo*, ưu tiên mô hình Stack vì hành vi đòi LIFO.
- Nếu máy chủ xử lý yêu cầu theo thứ tự nhận, dùng Queue vì hành vi đòi FIFO; khi số yêu cầu biến động, cân nhắc mảng vòng có thể mở rộng hoặc danh sách liên kết.
- Nếu cần tra cứu hồ sơ theo mã định danh, bắt đầu từ Map; dùng bảng băm khi trọng tâm là tra cứu theo khóa, cân nhắc cây có thứ tự khi cần duyệt khóa tăng dần hoặc truy vấn khoảng.
- Nếu luôn cần lấy công việc ưu tiên cao nhất, xem Priority Queue; heap là lựa chọn quen thuộc cho thêm và lấy phần tử ưu tiên với O(log n).
- Với đồ thị thưa (ít cạnh so với `V²`), danh sách kề thường tiết kiệm bộ nhớ hơn ma trận kề.

Sau đó mới xét các **bất biến cài đặt** và phân tích thời gian, bộ nhớ: mảng vòng phải cập nhật chỉ số đúng khi quấn vòng; bảng băm phải xử lý va chạm; cây cân bằng phải duy trì điều kiện cân bằng; heap phải giữ quan hệ thứ tự cha–con. Nếu bất biến bị phá vỡ, cài đặt có thể cho kết quả sai dù API không thay đổi.

## 7. Những nhầm lẫn thường gặp

**“Stack là mảng.”** Không. Stack là ADT với quy tắc LIFO; mảng chỉ là một cách cài đặt Stack. Một mảng thông thường còn hỗ trợ truy cập theo chỉ số, điều mà hợp đồng Stack tối giản không cung cấp.

**“Lớp có `push` và `pop` thì chắc chắn là Stack.”** Không. Tên và chữ ký phương thức không đủ; phải kiểm tra `pop` trả về phần tử mới thêm gần nhất và tuân thủ hợp đồng khi rỗng.

**“Bảng băm và Map là hai từ đồng nghĩa.”** Không. Map là ý tưởng ánh xạ khóa–giá trị; bảng băm là một cách cài đặt. Map cũng có thể dùng cây cân bằng.

**“O(1) nghĩa là luôn đúng một đơn vị thời gian.”** Không. Big-O mô tả tốc độ tăng chi phí theo quy mô đầu vào và phải kèm loại bảo đảm: xấu nhất, trung bình/kỳ vọng hay khấu hao. Chi phí cấp phát và hệ số hằng vẫn quan trọng.

**“Kiểu dữ liệu, ADT và cấu trúc dữ liệu là ba nhãn không bao giờ chồng nhau.”** Không. Ngôn ngữ và giáo trình có thể gọi `array` là *kiểu mảng*, *cấu trúc mảng* hoặc dùng “list” để chỉ một ADT lẫn một kiểu tích hợp. Hãy xác định người viết đang nói đến **giá trị**, **hành vi quan sát được**, hay **biểu diễn nội bộ**.

## 8. Tự kiểm tra

**Câu 1.** Một hệ thống có kiểu `Ticket` chứa `priority: int`. Mỗi lần xử lý phải lấy ticket có độ ưu tiên lớn nhất. Đâu là kiểu phần tử, ADT và một cách cài đặt phù hợp?

**Câu 2.** Tại sao thay `ArrayStack` bằng `LinkedStack` không buộc mã ở hàm `check_lifo` phải đổi?

**Câu 3.** Một Queue được lưu bằng mảng Python. Mỗi lần lấy công việc, chương trình gọi `pop(0)`. Dù đúng FIFO, vấn đề hiệu năng là gì? Có thể thay cách cài đặt nào?

**Câu 4.** Nếu ứng dụng cần lấy danh sách khóa từ bé tới lớn, ta cần bổ sung điều gì khi chọn ADT Map và cài đặt của nó?

### Gợi ý đáp án

1. `Ticket` là kiểu phần tử; **Priority Queue kiểu max** là ADT; **max-heap** là một cách cài đặt. Cần định nghĩa cách xử lý khi hai ticket cùng mức ưu tiên.
2. Cả hai cùng cung cấp thao tác và tuân theo hợp đồng LIFO, kể cả quy tắc ném lỗi khi rỗng; `check_lifo` chỉ dùng các hành vi ấy.
3. `pop(0)` phải dịch các tham chiếu còn lại nên mất O(n) mỗi lần lấy đầu mảng. Có thể dùng mảng vòng, `collections.deque` trong Python, hoặc danh sách liên kết với hai đầu.
4. Phải làm rõ **yêu cầu thứ tự khóa** trong hợp đồng hoặc API; cây tìm kiếm cân bằng hỗ trợ duyệt có thứ tự với chi phí phù hợp. Map dùng bảng băm nói chung không hứa duyệt khóa theo thứ tự tăng dần.

## Ghi nhớ

**Kiểu dữ liệu** cho biết *giá trị và phép toán hợp lệ*; **ADT** xác định *hành vi phải được bảo đảm*; **cách cài đặt** quyết định *biểu diễn bộ nhớ và thuật toán thực hiện hành vi*. Hãy chọn ADT theo nghiệp vụ, chọn cài đặt theo thao tác chủ đạo và yêu cầu tài nguyên, rồi kiểm tra bất biến cùng độ phức tạp của lựa chọn đó.
