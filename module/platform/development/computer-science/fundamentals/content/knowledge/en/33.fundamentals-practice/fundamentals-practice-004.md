# So sánh hai cấu trúc dữ liệu với cùng tập thao tác thực tế

Một cấu trúc dữ liệu không thể được đánh giá chỉ bằng câu hỏi “cái nào nhanh hơn?”. Cùng một tập dữ liệu, **thao tác nào được thực hiện nhiều nhất** và **kích thước dữ liệu thay đổi ra sao** sẽ quyết định cấu trúc phù hợp. Một lựa chọn rất hiệu quả khi truy cập phần tử theo chỉ số có thể kém hiệu quả khi liên tục lấy phần tử ở đầu.

Trong phần **Thực hành nền tảng** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**, chúng ta sẽ thực hiện một phép so sánh công bằng: dùng **hai cấu trúc dữ liệu khác nhau để giải quyết cùng một bài toán, cùng thao tác và cùng kết quả mong đợi**, rồi phân tích tính đúng đắn, thời gian, bộ nhớ và tình huống sử dụng. Cách tư duy này kết nối kiến thức thuật toán, cấu trúc dữ liệu, độ phức tạp với việc chương trình thật lưu trữ và xử lý thông tin.

Bài thực hành sử dụng **`list` (mảng động)** và **`collections.deque` (hàng đợi hai đầu)** trong Python. Đây là hai cấu trúc đã có sẵn trong thư viện chuẩn, có giao diện khác nhau nhưng đều có thể lưu một dãy yêu cầu theo thứ tự.

## 1. Đề bài: hàng đợi yêu cầu hỗ trợ

Giả sử hệ thống hỗ trợ kỹ thuật tiếp nhận các phiếu yêu cầu (ticket). Mỗi ticket gồm **mã định danh duy nhất** và **mô tả ngắn**. Những ticket mới được xếp ở cuối hàng; nhân viên nhận ticket lâu nhất còn chờ xử lý trước. Trong lúc chờ, người dùng có thể hủy một ticket, bộ phận vận hành có thể tìm ticket theo mã hoặc xem ticket ở vị trí bất kỳ.

Quy tắc xử lý mặc định là **FIFO — First In, First Out**: *vào trước, ra trước*, sau khi loại những ticket đã hủy.

| Thao tác cần hỗ trợ | Tên trong ví dụ | Kết quả và thay đổi trạng thái |
|---|---|---|
| Thêm ticket mới | `enqueue(ticket)` | Đưa ticket vào **cuối** dãy |
| Nhận ticket tiếp theo | `dequeue()` | Lấy và xóa ticket ở **đầu**; nếu rỗng, trả `None` |
| Xem ticket tiếp theo | `peek()` | Trả ticket ở đầu nhưng **không xóa**; nếu rỗng, trả `None` |
| Tìm theo mã | `find_by_id(id)` | Trả ticket có mã tương ứng hoặc `None` |
| Hủy theo mã | `cancel(id)` | Xóa ticket đang chờ và trả `True`; nếu không tồn tại, trả `False` |
| Xem theo vị trí | `get_at(i)` | Trả ticket tại chỉ số `i`, đánh số từ 0; vị trí không hợp lệ gây `IndexError` |
| Liệt kê hàng chờ | `ids()` | Trả danh sách mã ticket theo đúng thứ tự hiện tại |

**Điều kiện tiên quyết:** mã ticket là duy nhất giữa các ticket đang chờ; hệ thống tạo mã hoặc kiểm tra trùng trước khi gọi `enqueue`. Trong ví dụ, `cancel` chỉ thao tác trên **hàng chờ**, không hủy ticket đã được nhân viên nhận xử lý. Nếu sản phẩm cần xử lý mã trùng hoặc hủy ticket đang phục vụ, hợp đồng phải mở rộng riêng.

Cần phân biệt **kiểu dữ liệu trừu tượng** (ADT) với **cấu trúc dữ liệu**: FIFO là quy tắc hành vi của hàng đợi; `list` và `deque` là hai cách lưu trữ và hiện thực hành vi đó. Việc hai cách cho **cùng kết quả đúng** không có nghĩa chúng có cùng chi phí.

## 2. Hai cấu trúc được so sánh

### 2.1. `list` — mảng động

Python `list` lưu một dãy **tham chiếu tới các đối tượng**, hỗ trợ truy cập phần tử bằng chỉ số. Khi cần thêm phần tử và bộ nhớ dự phòng đã hết, bộ nhớ chứa các tham chiếu có thể được cấp phát lại với sức chứa lớn hơn.

~~~python
tickets = []
tickets.append("T01")         # ["T01"]
tickets.append("T02")         # ["T01", "T02"]
first = tickets.pop(0)        # "T01"; còn ["T02"]
~~~

Trong ví dụ này, `append` thêm cuối dãy rất thuận tiện. Nhưng `pop(0)` phải làm cho các phần tử còn lại dịch vị trí về đầu để giữ chỉ số liên tục: phần tử từng ở chỉ số 1 trở thành chỉ số 0, v.v. Vì vậy lấy đầu danh sách có chi phí **O(n)** khi hàng có n phần tử.

Ưu điểm nổi bật của `list` là `tickets[i]` đọc phần tử ở chỉ số bất kỳ trong **O(1)**. Đây là lợi thế khi nghiệp vụ cần thường xuyên truy cập theo vị trí.

### 2.2. `deque` — hàng đợi hai đầu

`collections.deque` được thiết kế để thêm và lấy phần tử hiệu quả ở **cả hai đầu**. Trong các phiên bản Python thông dụng, nó sử dụng các khối lưu trữ bên trong, nên không nên đồng nhất `deque` với cách cài đặt danh sách liên kết từng nút trong sách giáo khoa.

~~~python
from collections import deque

tickets = deque()
tickets.append("T01")         # deque(["T01"])
tickets.append("T02")         # deque(["T01", "T02"])
first = tickets.popleft()     # "T01"; còn deque(["T02"])
~~~

`popleft()` lấy phần tử đầu trong **O(1)**; cấu trúc không phải dời toàn bộ các phần tử còn lại. `deque` vẫn cho phép `tickets[i]`, nhưng truy cập vào vị trí **giữa dãy** có thể cần đi qua nhiều phần tử và có độ phức tạp xấu nhất **O(n)**. Những vị trí sát hai đầu thường được truy cập hiệu quả hơn.

**Lưu ý:** đánh giá này là so sánh **hai cấu trúc cụ thể trong Python**. Không thể kết luận “mọi cấu trúc dựa trên mảng đều lấy đầu O(n)”: một **hàng đợi vòng** (circular buffer) dùng mảng cùng hai chỉ số đầu/cuối có thể đạt chi phí thêm/lấy đầu O(1) trung bình nếu được triển khai phù hợp.

## 3. Lần vết cùng một chuỗi sự kiện

Bắt đầu với hàng đợi trống. Các ticket T01, T02, T03, T04 có mã duy nhất. Cả hai cấu trúc phải cho ra cùng bảng trạng thái dưới đây. Phần tử ngoài cùng **bên trái** là ticket sắp được phục vụ.

| Bước | Thao tác | Kết quả trả về | Dãy mã còn chờ sau thao tác |
|---|---|---|---|
| 0 | Khởi tạo | — | `[]` |
| 1 | `enqueue(T01)` | — | `[T01]` |
| 2 | `enqueue(T02)` | — | `[T01, T02]` |
| 3 | `enqueue(T03)` | — | `[T01, T02, T03]` |
| 4 | `peek()` | `T01` | `[T01, T02, T03]` |
| 5 | `find_by_id("T02")` | `T02` | `[T01, T02, T03]` |
| 6 | `cancel("T02")` | `True` | `[T01, T03]` |
| 7 | `enqueue(T04)` | — | `[T01, T03, T04]` |
| 8 | `get_at(1)` | `T03` | `[T01, T03, T04]` |
| 9 | `dequeue()` | `T01` | `[T03, T04]` |
| 10 | `dequeue()` | `T03` | `[T04]` |
| 11 | `dequeue()` | `T04` | `[]` |
| 12 | `dequeue()` | `None` | `[]` |
| 13 | `cancel("T02")` | `False` | `[]` |

Bảng này cho ta **đáp án chuẩn độc lập với phần cài đặt**. Sau bước 6, T02 bị hủy, nên kết quả phục vụ lần lượt là T01, T03, T04. Việc chọn `list` hay `deque` không được làm đổi thứ tự này.

Hai tính chất phải luôn đúng sau mỗi thao tác:

1. **Thứ tự:** dãy hiện tại chứa đúng những ticket đã thêm nhưng chưa phục vụ hoặc hủy, theo thứ tự chúng được thêm.
2. **Quan sát nhất quán:** `peek()` phải trùng ticket sẽ được `dequeue()` trả về ngay sau đó nếu không có thao tác thay đổi hàng đợi ở giữa.

Đây là các **bất biến của trạng thái nghiệp vụ**; có thể dùng chúng để kiểm tra tính đúng đắn của cả hai bản cài đặt.

## 4. Bảng so sánh độ phức tạp cho cùng thao tác

Đặt **n** là số ticket hiện có trong hàng chờ. Bảng giả định `find_by_id` và `cancel` phải duyệt để tìm mã vì chưa có chỉ mục tra cứu riêng; `get_at` nhận chỉ số hợp lệ.

| Thao tác | `list` (mảng động) | `deque` | Giải thích |
|---|---|---|---|
| `enqueue` ở cuối | **O(1) trung bình khấu hao** | **O(1)** | `list` đôi khi phải mở rộng bộ nhớ; `deque` thiết kế cho thêm ở đầu/cuối |
| `dequeue` ở đầu | **O(n)** | **O(1)** | `list.pop(0)` dịch phần tử; `deque.popleft()` không cần dịch cả dãy |
| `peek` đầu | **O(1)** | **O(1)** | Chỉ đọc phần tử đầu |
| `find_by_id` | **O(n)** | **O(n)** | Duyệt tuần tự cho đến khi gặp mã cần tìm |
| `cancel` theo mã | **O(n)** | **O(n)** | Phải tìm ticket; xóa phần tử ở giữa cũng có thể tốn thời gian tuyến tính |
| `get_at(i)` | **O(1)** | **O(n) xấu nhất** | Mảng động hỗ trợ truy cập chỉ số trực tiếp; `deque` tìm vị trí giữa chậm hơn |
| `ids()` duyệt toàn bộ | **O(n)** | **O(n)** | Phải đọc đủ n mã để tạo danh sách kết quả |
| `len` | **O(1)** | **O(1)** | Hai cấu trúc đều theo dõi số phần tử |
| Bộ nhớ chứa n phần tử | **O(n)** | **O(n)** | Cách bố trí và hằng số bộ nhớ phụ thuộc cài đặt |

**Khấu hao (amortized)** có nghĩa là một lần `append` trên `list` đôi khi mất O(n) để mở rộng vùng lưu trữ, nhưng chi phí bình quân trên nhiều lần thêm liên tiếp vẫn là O(1). Không nên nhầm “khấu hao” với “lần nào cũng O(1) trong trường hợp xấu nhất”.

Hai thao tác khiến quyết định thay đổi mạnh nhất là:

- Nếu liên tục **lấy phần tử ở đầu**, `deque` có lợi thế về độ phức tạp.
- Nếu liên tục **đọc phần tử ở vị trí ngẫu nhiên**, `list` có lợi thế về độ phức tạp.

Các ký hiệu Big-O mô tả xu hướng khi dữ liệu lớn, không đo tốc độ tuyệt đối của mọi lần chạy. Thời gian thực còn chịu tác động bởi kích thước hàng chờ, cấp phát bộ nhớ, hiệu ứng bộ nhớ đệm, phiên bản Python và chi phí xử lý một ticket.

### Một phép tính minh họa

Giả sử hàng chờ `list` ban đầu chứa **10.000** ticket, sau đó có **1.000** lần `pop(0)` liên tiếp mà không thêm ticket nào. Nếu xét số tham chiếu phải dịch sang trái, lần đầu dịch 9.999 tham chiếu; lần cuối dịch 9.000 tham chiếu. Tổng là:

```text
9.999 + 9.998 + ... + 9.000
= 1.000 × (9.999 + 9.000) / 2
= 9.499.500 lần dịch tham chiếu
```

Đây là **số thao tác dịch về mặt mô hình**, không phải số giây đo được. Với `deque.popleft()`, các lần lấy đầu không kéo theo việc dịch toàn bộ dãy còn lại. Càng thường xuyên lấy đầu trên hàng dài, khác biệt này càng đáng quan tâm.

## 5. Cài đặt hai phiên bản có cùng giao diện

Để so sánh công bằng, ta dùng cùng kiểu ticket, cùng hợp đồng và cùng tên hàm. Ví dụ sau dành cho Python **3.10 trở lên**.

~~~python
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    summary: str


class ListTicketQueue:
    def __init__(self) -> None:
        self.items: list[Ticket] = []

    def enqueue(self, ticket: Ticket) -> None:
        self.items.append(ticket)

    def dequeue(self) -> Ticket | None:
        if not self.items:
            return None
        return self.items.pop(0)

    def peek(self) -> Ticket | None:
        return self.items[0] if self.items else None

    def find_by_id(self, ticket_id: str) -> Ticket | None:
        for ticket in self.items:
            if ticket.ticket_id == ticket_id:
                return ticket
        return None

    def cancel(self, ticket_id: str) -> bool:
        for index, ticket in enumerate(self.items):
            if ticket.ticket_id == ticket_id:
                del self.items[index]
                return True
        return False

    def get_at(self, index: int) -> Ticket:
        if index < 0 or index >= len(self.items):
            raise IndexError("Vi tri nam ngoai hang cho")
        return self.items[index]

    def ids(self) -> list[str]:
        return [ticket.ticket_id for ticket in self.items]


class DequeTicketQueue:
    def __init__(self) -> None:
        self.items: deque[Ticket] = deque()

    def enqueue(self, ticket: Ticket) -> None:
        self.items.append(ticket)

    def dequeue(self) -> Ticket | None:
        if not self.items:
            return None
        return self.items.popleft()

    def peek(self) -> Ticket | None:
        return self.items[0] if self.items else None

    def find_by_id(self, ticket_id: str) -> Ticket | None:
        for ticket in self.items:
            if ticket.ticket_id == ticket_id:
                return ticket
        return None

    def cancel(self, ticket_id: str) -> bool:
        ticket = self.find_by_id(ticket_id)
        if ticket is None:
            return False
        self.items.remove(ticket)
        return True

    def get_at(self, index: int) -> Ticket:
        if index < 0 or index >= len(self.items):
            raise IndexError("Vi tri nam ngoai hang cho")
        return self.items[index]

    def ids(self) -> list[str]:
        return [ticket.ticket_id for ticket in self.items]
~~~

Các chi tiết đáng chú ý:

- **Không dùng `pop()` cho `ListTicketQueue.dequeue`:** `pop()` mặc định lấy **cuối** danh sách, tạo hành vi LIFO (vào sau, ra trước). Để giữ FIFO trên `list`, cần `pop(0)`.
- **Không dùng `deque.pop()` thay `popleft()`:** hai đầu của `deque` có ý nghĩa khác nhau đối với thứ tự hàng chờ.
- **Kiểm tra rỗng trước khi lấy đầu:** `pop(0)` trên danh sách rỗng và `popleft()` trên deque rỗng đều ném ngoại lệ; hợp đồng nghiệp vụ ở đây yêu cầu trả `None`.
- **Thống nhất chỉ số hợp lệ:** Python cho phép chỉ số âm ở cả hai cấu trúc, nhưng hợp đồng `get_at` ở đây chỉ chấp nhận 0 đến n − 1, nên hai bản đều chủ động từ chối chỉ số âm.
- **Hủy theo mã:** với `deque`, `find_by_id` rồi `remove` có thể phải quét dãy hai lượt; tổng độ phức tạp vẫn O(n). Bản `list` tìm phần tử trong lúc quét rồi xóa tại vị trí đã tìm.

Trong ví dụ này `Ticket` là đối tượng bất biến (`frozen=True`) để các trường của ticket không thay đổi ngoài ý muốn. Hai hàng đợi cùng lưu **tham chiếu** tới ticket; không có chuyện `deque` tự động tạo bản sao sâu của ticket. Chúng ta chỉ giả định `ticket_id` không trùng; hai lớp chưa thực hiện kiểm tra trùng ở `enqueue`.

## 6. Kiểm tra kết quả của hai cấu trúc trên cùng kịch bản

Có thể dùng chính bảng lần vết ở mục 3 để đặt các khẳng định cho hai phiên bản. Mã dưới đây **tiếp nối** định nghĩa ở mục 5:

~~~python
def run_scenario(queue_class: type) -> list[str]:
    queue = queue_class()

    t01 = Ticket("T01", "Khong dang nhap duoc")
    t02 = Ticket("T02", "Can doi mat khau")
    t03 = Ticket("T03", "Khong nhan duoc email")
    t04 = Ticket("T04", "Can xem lich su giao dich")

    assert queue.dequeue() is None
    queue.enqueue(t01)
    queue.enqueue(t02)
    queue.enqueue(t03)

    assert queue.peek() == t01
    assert queue.find_by_id("T02") == t02
    assert queue.cancel("T02") is True

    queue.enqueue(t04)
    assert queue.ids() == ["T01", "T03", "T04"]
    assert queue.get_at(1) == t03

    served = []
    served.append(queue.dequeue().ticket_id)  # T01
    served.append(queue.dequeue().ticket_id)  # T03
    served.append(queue.dequeue().ticket_id)  # T04

    assert queue.dequeue() is None
    assert queue.peek() is None
    assert queue.cancel("T02") is False
    assert queue.ids() == []
    return served


expected = ["T01", "T03", "T04"]

assert run_scenario(ListTicketQueue) == expected
assert run_scenario(DequeTicketQueue) == expected
~~~

Hai chuỗi kết quả dự kiến đều bằng `["T01", "T03", "T04"]`. Đây là **kiểm thử hành vi**: nó chứng minh cả hai phiên bản đáp ứng các bước đã chọn khi chạy thành công, chứ không chứng minh chúng có thời gian thực thi bằng nhau hoặc đúng trên mọi đầu vào.

Có thể kiểm tra thêm các điểm thường phát sinh lỗi:

| Trường hợp thử | Kết quả mong đợi cho cả hai |
|---|---|
| Hàng rỗng: `peek()`, `dequeue()` | Đều trả `None` |
| Hàng có một ticket: `dequeue()` | Trả đúng ticket đó; hàng trở thành rỗng |
| Hủy ticket ở đầu, giữa hoặc cuối | Đúng ticket bị loại; thứ tự các ticket còn lại giữ nguyên |
| Hủy mã không tồn tại | Trả `False`; trạng thái không đổi |
| Tìm mã không tồn tại | Trả `None`; trạng thái không đổi |
| `get_at(0)` khi có phần tử | Trả phần tử đầu |
| `get_at(-1)`, `get_at(n)` | Đều phát sinh `IndexError` theo hợp đồng đã chọn |
| Thêm rồi hủy một ticket | Hàng trở về trạng thái trước khi thêm ticket đó |
| Nhiều ticket liên tiếp | Thứ tự phục vụ trùng thứ tự thêm, trừ các ticket bị hủy |

Một cách kiểm thử mạnh hơn là phát sinh nhiều chuỗi lệnh hợp lệ nhỏ, đưa chúng cho **cả hai** phiên bản, rồi so sánh kết quả trả về và `ids()` sau mỗi bước. Tuy nhiên, hai phiên bản cùng sai theo một cách vẫn có thể cho kết quả giống nhau; cần giữ một **mô tả hành vi chuẩn độc lập** như bảng mục 3 và các bất biến FIFO.

## 7. Chọn cấu trúc theo khối lượng thao tác thực tế

Giả sử trong một khoảng thời gian có **100.000 thao tác** trên hàng chờ. Con số dưới đây là **kịch bản giả định để phân tích**, không phải số đo từ một hệ thống đang chạy.

| Kịch bản | Tỷ trọng thao tác chính | Điểm nghẽn dự kiến | Lựa chọn phù hợp |
|---|---|---|---|
| A. Tổng đài tiếp nhận liên tục | 45% thêm cuối, 45% lấy đầu; 10% xem/tìm | `list.pop(0)` tốn O(n) khi hàng dài | **`deque`** |
| B. Công cụ xem và sửa dãy theo vị trí | 80% `get_at(i)`, 15% thêm cuối, 5% lấy đầu | Truy cập vị trí giữa của `deque` tốn O(n) | **`list`** |
| C. Hủy theo mã thường xuyên | 60% `find_by_id` hoặc `cancel`; 40% thêm/lấy | Hai bản đều tìm tuần tự O(n) | **Cần xem lại cách lập chỉ mục**, chỉ đổi `list` sang `deque` chưa đủ |

Tỷ trọng thao tác **chưa phải toàn bộ câu chuyện**. Cần biết thêm:

- **n thường lớn đến mức nào?** Lấy đầu O(n) trên danh sách một phần tử rất nhỏ khác với trên hàng trăm nghìn phần tử.
- **Thao tác nào nằm trên đường xử lý quan trọng?** Nếu lấy ticket tiếp theo phải phản hồi nhanh, ưu tiên giảm chi phí của `dequeue`.
- **Mã ticket được tìm/hủy nhiều ra sao?** Khi tìm theo mã trở thành thao tác chủ đạo, một chỉ mục `dict` có thể giúp tìm nhanh trung bình, nhưng **duy trì thứ tự và xóa khỏi hàng chờ vẫn cần được thiết kế cẩn thận**. Chỉ thêm `dict` mà không thay cách xóa không khiến `deque.remove` tự động thành O(1).
- **Bộ nhớ và môi trường thực thi:** cả hai cần O(n) bộ nhớ cho các tham chiếu, nhưng hằng số bộ nhớ, phân mảnh, hiệu năng bộ nhớ đệm và phiên bản Python có thể ảnh hưởng kết quả thực tế.

### Khi nhiều yêu cầu xung đột nhau

Nếu vừa cần FIFO hiệu quả, vừa cần truy cập theo chỉ số bất kỳ và hủy theo mã nhanh, rất khó tối ưu tất cả chỉ bằng một `list` hoặc một `deque`. Một thiết kế lớn hơn có thể phối hợp hàng đợi với bảng ánh xạ theo ID, hoặc dùng cách đánh dấu ticket đã hủy rồi bỏ qua khi lấy đầu (**lazy deletion**). Cách đánh dấu đòi hỏi quy tắc làm sạch ticket không còn hiệu lực và quản lý bộ nhớ, nên phải đánh giá thêm.

Phạm vi bài này vẫn chỉ **so sánh hai cấu trúc đã chọn**. Những giải pháp kết hợp là hướng mở rộng khi yêu cầu vượt khỏi thế mạnh của cả hai.

## 8. Đo thực nghiệm mà không nhầm lẫn với lý thuyết

Sau khi xác nhận **cùng hành vi**, bạn có thể đo chi phí lấy đầu với cùng kích thước và số lần thao tác. Chuẩn bị dữ liệu phải nằm **ngoài** khoảng cần đo để tránh lẫn chi phí tạo ticket vào phép so sánh.

~~~python
from time import perf_counter


def measure_dequeues(queue_class: type, n: int, times: int) -> float:
    queue = queue_class()
    for i in range(n):
        queue.enqueue(Ticket(f"T{i}", "demo"))

    start = perf_counter()
    for _ in range(times):
        queue.dequeue()
    return perf_counter() - start


n = 10_000
times = 3_000

for cls in (ListTicketQueue, DequeTicketQueue):
    elapsed = measure_dequeues(cls, n, times)
    print(cls.__name__, f"{elapsed:.6f} s")
~~~

**Cách đọc kết quả:**

1. Hai cấu trúc được khởi tạo với cùng n ticket và có cùng số lần lấy đầu; chỉ chi phí của chuỗi lấy đầu nằm trong khoảng đo.
2. Lặp lại phép đo nhiều lần trên cùng môi trường, thử nhiều kích thước n và so sánh xu hướng; một phép đo rất nhỏ thường chịu nhiễu.
3. Không suy ra một con số tốc độ cố định từ Big-O. O(1) và O(n) không xác định chính xác thời gian chạy bằng giây.
4. Khi đặt phép đo vào ứng dụng thật, cân nhắc cả chi phí tìm/hủy, số lượng dữ liệu, tải đồng thời và yêu cầu bộ nhớ. Những yếu tố này có thể làm thay đổi quyết định.

Chẳng hạn, nếu khi tăng n, thời gian cho một lần `list.pop(0)` có xu hướng tăng theo kích thước hàng thì đó là điều phù hợp với phân tích O(n). Chi phí `deque.popleft()` thường ổn định hơn đối với cùng kiểu phép đo, nhưng độ ổn định thực tế vẫn phải được xác nhận bằng số liệu đo.

## 9. Các lỗi thường gặp khi so sánh

**Lỗi 1 — Đổi hành vi rồi kết luận cấu trúc nhanh hơn.** Dùng `list.pop()` lấy cuối để so với `deque.popleft()` lấy đầu có thể nhanh, nhưng kết quả đã chuyển từ FIFO thành LIFO. So sánh hiệu năng chỉ có giá trị khi **hợp đồng nghiệp vụ giống nhau**.

**Lỗi 2 — Chỉ thử trường hợp hàng có nhiều ticket.** Không kiểm tra hàng rỗng có thể khiến `dequeue` phát sinh ngoại lệ thay vì trả `None`; không thử một ticket khiến lỗi cận chỉ số dễ bị bỏ sót.

**Lỗi 3 — Gọi mọi thao tác của `deque` là O(1).** Thao tác ở hai đầu nhanh, nhưng tìm mã, xóa giá trị bất kỳ và truy cập giữa dãy vẫn có thể là O(n).

**Lỗi 4 — Giả định có `dict` là mọi thao tác đều O(1).** Một bảng ánh xạ cho phép tìm theo khóa nhanh trung bình, nhưng không tự giải quyết thứ tự FIFO và xóa vật lý khỏi dãy có thứ tự.

**Lỗi 5 — Kết luận từ một lần đo.** Khác biệt vài micro giây có thể chịu ảnh hưởng của môi trường; không nên bỏ qua phân tích cấu trúc, quy mô n và phép đo lặp lại.

**Lỗi 6 — Bỏ qua dữ liệu trùng hoặc đầu vào không hợp lệ.** Nếu cùng mã ticket được thêm hai lần, `cancel(id)` phải hủy một hay tất cả? Bài này quy định mã duy nhất; ứng dụng thật phải kiểm tra hoặc xác định một chính sách khác.

## 10. Bài tập thực hành

### Bài 1 — Phân tích chuỗi lệnh

Bắt đầu với hàng trống, thực hiện theo thứ tự: `enqueue(A)`, `enqueue(B)`, `enqueue(C)`, `dequeue()`, `enqueue(D)`, `cancel(C)`, `peek()`, `dequeue()`. Hãy lập bảng trạng thái sau từng bước và nêu **hai lần lấy phần tử** trả về giá trị nào. Hai bản cài đặt phải cho cùng đáp án hay không?

### Bài 2 — Đổi tỷ trọng thao tác

Bạn có một hàng chờ rất dài. Trong 10.000 thao tác tiếp theo, 9.000 thao tác là lấy đầu, 1.000 thao tác là thêm cuối. Chọn `list` hay `deque` và giải thích bằng bảng độ phức tạp. Sau đó giả sử ứng dụng chuyển sang 9.000 lần `get_at` tại vị trí giữa và chỉ 1.000 lần thêm cuối: nhận định có thay đổi không?

### Bài 3 — Tìm lỗi FIFO

Một lập trình viên dùng:

~~~python
pending = ["A", "B", "C"]
next_ticket = pending.pop()
~~~

Hãy cho biết `next_ticket` là gì, tại sao sai với FIFO, và sửa bằng một dòng nếu vẫn dùng `list`. Nếu chuyển sang `deque`, dùng phương thức nào?

### Bài 4 — Đặc tả ca biên

Viết ít nhất sáu ca thử độc lập cho `cancel`, `dequeue` và `get_at`, gồm hàng rỗng, một phần tử, không tìm thấy, hủy ticket giữa dãy, chỉ số âm và chỉ số bằng số phần tử. Với mỗi ca, ghi trạng thái đầu, thao tác, kết quả mong đợi và trạng thái cuối.

### Bài 5 — Mở rộng tư duy thiết kế

Yêu cầu mới: 70% thao tác tra cứu bằng ticket ID, 20% hủy theo ID, 10% FIFO. Vì sao chỉ thay `list` bằng `deque` chưa giải quyết được chi phí chính? Hãy nêu một hướng kết hợp cấu trúc dữ liệu và ít nhất một rủi ro phải xử lý.

### Gợi ý lời giải

**Bài 1:** Trạng thái lần lượt là `[A]`, `[A,B]`, `[A,B,C]`, `[B,C]`, `[B,C,D]`, `[B,D]`, `[B,D]`, `[D]`. Hai lệnh `dequeue()` trả **A** và **B**; `peek()` trả B mà không xóa. Cả hai cấu trúc phải có cùng kết quả.

**Bài 2:** Với hàng dài và nhiều lần lấy đầu, chọn **`deque`** vì `popleft()` có O(1), trong khi `list.pop(0)` có O(n). Khi đa số là truy cập giữa bằng chỉ số, `list` là lựa chọn phù hợp hơn vì `list[i]` O(1), còn truy cập giữa của `deque` có thể O(n).

**Bài 3:** `pending.pop()` trả **C**, tức phần tử đến sau cùng, sai FIFO. Với `list`, dùng `pending.pop(0)`; với `deque`, dùng `pending.popleft()`. Trước khi gọi trực tiếp, cần kiểm tra trường hợp hàng trống nếu hợp đồng quy định trả `None`.

**Bài 4:** Ví dụ sáu ca: (1) rỗng/`dequeue()` → `None`, vẫn rỗng; (2) `[A]`/`dequeue()` → A, còn `[]`; (3) `[A]`/`cancel("Z")` → `False`, còn `[A]`; (4) `[A,B,C]`/`cancel("B")` → `True`, còn `[A,C]`; (5) `[A]`/`get_at(-1)` → `IndexError`, trạng thái không đổi; (6) `[A,B]`/`get_at(2)` → `IndexError`, trạng thái không đổi.

**Bài 5:** Cả hai cấu trúc đều tìm theo ID bằng cách duyệt O(n). Có thể dùng **bảng ánh xạ ID → ticket** để tìm theo ID nhanh trung bình, kết hợp với một hàng đợi giữ thứ tự xử lý. Một rủi ro là khi hủy theo ID, dữ liệu trong bảng ánh xạ và phần tử còn nằm trong hàng chờ có thể không đồng bộ; thiết kế cần quy tắc xóa hoặc đánh dấu hủy và bỏ qua ticket đã hủy khi lấy đầu.

## 11. Checklist trước khi chọn cấu trúc dữ liệu

| Câu hỏi | Điều cần có |
|---|---|
| Hai phiên bản có cùng hợp đồng không? | Cùng đầu vào, kết quả, cách xử lý rỗng, lỗi và quy tắc thứ tự |
| Các thao tác nào thường gặp nhất? | Có tỷ trọng thêm, lấy đầu, tìm theo ID, hủy và đọc theo vị trí |
| Đã xác định n chưa? | Biết quy mô nhỏ, trung bình, lớn và tình huống đỉnh tải |
| Đã phân tích chi phí từng thao tác chưa? | Có bảng Big-O, nêu trường hợp trung bình khấu hao và trường hợp xấu nhất |
| Đã kiểm thử hành vi chưa? | Cùng kịch bản, cùng kết quả FIFO, có ca rỗng và ca biên |
| Có đo trên môi trường phù hợp chưa? | Nếu hiệu năng quan trọng, đo nhiều lần với khối lượng và dữ liệu đại diện |
| Có thao tác nào vẫn O(n) quá thường xuyên không? | Nếu có, đánh giá chỉ mục bổ sung hoặc cấu trúc khác |
| Đã ghi giả định chưa? | Mã ticket duy nhất, xử lý hủy, chỉ số hợp lệ và thứ tự phục vụ |

**Kết luận thực hành:** với yêu cầu hỗ trợ xử lý theo thứ tự đến và nhiều lần lấy đầu, **`deque` thường phù hợp hơn `list`**. Với nhu cầu chủ yếu xem phần tử theo vị trí, **`list` có ưu thế rõ ràng**. Phương pháp quan trọng hơn tên cấu trúc: **xác định hợp đồng → mô tả cùng tập thao tác → lần vết kết quả → phân tích Big-O → thử trường hợp biên → đo trên khối lượng thực tế**. Cách làm này có thể áp dụng tiếp khi so sánh mảng và danh sách liên kết, bảng băm và cây tìm kiếm, hoặc hàng đợi và hàng đợi ưu tiên.
