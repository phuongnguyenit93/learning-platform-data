# Danh sách nội tại (intrusive list) và quyền sở hữu nút

Khi cài đặt danh sách liên kết thông thường, ta hay tạo một lớp `Node` gồm `value` và `next`, rồi đặt đối tượng nghiệp vụ vào `Node.value`. **Danh sách nội tại (*intrusive list*)** chọn cách khác: **liên kết của danh sách nằm ngay bên trong đối tượng nghiệp vụ**. Chẳng hạn, đối tượng `Task` tự chứa các trường `prev` và `next` để một danh sách công việc có thể nối chính các đối tượng `Task` với nhau.

Cách biểu diễn này có thể giảm số lần cấp phát nút bao bên ngoài, đồng thời cho phép chèn hoặc tháo một đối tượng đã biết bằng vài phép nối liên kết. Tuy nhiên, nó buộc người lập trình phải làm rõ **ai tạo và hủy đối tượng, ai được sửa các liên kết, một đối tượng có đang thuộc danh sách nào không, và khi nào có thể di chuyển hoặc tái sử dụng đối tượng**.

Bài thuộc chương **Danh sách liên kết** của học phần cấu trúc dữ liệu. Nội dung kết nối kiến thức về mảng, danh sách liên kết, stack, queue, bảng băm, cây và heap thông qua ba câu hỏi nền tảng: **bất biến nào phải giữ**, **thao tác tốn bao nhiêu thời gian và bộ nhớ**, và **vòng đời dữ liệu được quản lý ở đâu**.

Sau bài học, bạn có thể:

- Phân biệt danh sách liên kết **thông thường** (*non-intrusive*) với **intrusive list** bằng sơ đồ bộ nhớ và ví dụ mã.
- Giải thích sự khác nhau giữa **quyền sở hữu đối tượng**, **tư cách thành viên trong danh sách** và **quyền thay đổi liên kết**.
- Cài đặt một intrusive doubly linked list nhỏ, quản lý `head`, `tail`, `prev`, `next` và trạng thái liên kết.
- Xác định điều kiện để chèn/xóa hoặc chuyển vị trí phần tử trong O(1), và lý do tìm kiếm vẫn O(n).
- Nhận biết lỗi liên kết trùng, nút còn trong danh sách khi bị hủy, địa chỉ nút mất ổn định, iterator không hợp lệ và chia sẻ đối tượng giữa nhiều danh sách.
- Chọn intrusive list khi lợi ích về cấp phát và quản lý phần tử lớn hơn sự phức tạp về quyền sở hữu.

## 1. Intrusive nghĩa là gì?

Xét một ứng dụng quản lý công việc có các đối tượng `Task`.

### Danh sách liên kết thông thường

Danh sách lưu **các nút bao**; mỗi nút có liên kết và trỏ tới `Task`:

```text
head
 |
 v
[ Node A: value ---> Task A, next ] --> [ Node B: value ---> Task B, next ] --> None
   ^ nút do danh sách quản lý         ^ nút do danh sách quản lý
```

Ví dụ ở mức khái niệm:

```python
class Node:
    def __init__(self, value, next_node=None):
        self.value = value      # Có thể là một Task.
        self.next = next_node

task_a = {"id": 1, "name": "A"}
task_b = {"id": 2, "name": "B"}
head = Node(task_a, Node(task_b))
```

Ở đây, **nút danh sách** và **đối tượng công việc** là hai thực thể riêng. Tùy API, `Node.value` có thể giữ chính đối tượng, một tham chiếu, một con trỏ, hoặc bản sao của giá trị.

### Danh sách nội tại

Đối tượng nghiệp vụ tự chứa thông tin liên kết:

```text
head
 |
 v
[ Task A: id, name, next ] --> [ Task B: id, name, next ] --> None
  ^ vừa là công việc, vừa là phần tử được liên kết
```

```python
class Task:
    def __init__(self, task_id: int, name: str):
        self.task_id = task_id
        self.name = name
        self.next: Task | None = None
```

Không còn đối tượng `Node` bọc quanh mỗi `Task`. Danh sách trỏ trực tiếp tới các đối tượng `Task`, còn liên kết là một phần trạng thái của chúng.

**Đây là ý nghĩa của “intrusive”:** kiểu dữ liệu của phần tử phải biết về cấu trúc liên kết mà nó tham gia. Nó không có nghĩa là danh sách tự động sở hữu hay được phép hủy phần tử.

| Tiêu chí | Non-intrusive list | Intrusive list |
|---|---|---|
| Liên kết đặt ở đâu? | Trong đối tượng `Node` riêng của container. | Bên trong `Task` hoặc một trường *hook* nằm trong `Task`. |
| Kiểu phần tử cần biết về danh sách? | Không bắt buộc. | Có: phải có hook đúng kiểu hoặc tương đương. |
| Cấp phát nút bao cho mỗi lần thêm? | Thông thường có, tùy bộ cấp phát/container. | Không cần nút bao riêng nếu đối tượng/hook đã tồn tại. |
| Di chuyển phần tử giữa các danh sách | Có thể cần thao tác lên nút bao hoặc chuyển node handle. | Có thể tháo rồi nối lại chính đối tượng đó. |
| Một đối tượng ở hai danh sách | Có thể dùng hai nút bao trỏ tới cùng một đối tượng. | **Một hook** không được đồng thời tham gia hai danh sách; cần **hai hook độc lập** nếu muốn hai tư cách thành viên. |
| Ràng buộc vòng đời | Container quản lý nút bao theo hợp đồng của mình. | Phải phối hợp chặt chẽ vòng đời phần tử với việc nối/tháo hook. |

**Lưu ý:** `std::list<Task>` trong C++ là container thông thường sở hữu các đối tượng `Task` nằm bên trong những nút do container quản lý; `std::list<Task*>` cũng là container thông thường chứa các con trỏ trong nút của chính nó. **Cả hai không tự trở thành intrusive list** chỉ vì phần tử là đối tượng hoặc con trỏ.

## 2. Hook: phần dữ liệu liên kết nằm trong đối tượng

*Hook* là tập trường cần thiết để tham gia một danh sách. Với **danh sách liên kết đơn**, hook có thể chỉ cần `next`; với **danh sách liên kết đôi**, hook thường có `prev` và `next`.

```text
Task
+-----------------------+
| task_id               |
| name                  |
+-----------------------+
| HOOK cho ready_list   |
|   prev                |
|   next                |
+-----------------------+
```

Một danh sách đôi được biểu diễn:

```mermaid
flowchart LR
    H["head"] --> A["Task A"]
    A --> B["Task B"]
    B --> C["Task C"]
    C --> N["None"]
    T["tail"] --> C
```

Mỗi đối tượng có thêm liên kết `prev` theo chiều ngược lại, dù sơ đồ trên chỉ vẽ chiều `next` cho dễ đọc. Hai liên kết ở mỗi nút cho phép **tháo một nút đã biết trong O(1)**, vì đã có trực tiếp cả nút trước và nút sau. Với danh sách **đơn** chỉ có `next`, muốn tháo một nút giữa khi không biết nút trước thường cần tìm nút trước trong O(n).

Trong môi trường hệ thống như C/C++, hook có thể là một thành viên cấu trúc (*member hook*) hoặc được cung cấp bằng cách kế thừa một lớp hook (*base hook*). Kiểu phần tử cần giữ địa chỉ ổn định khi đang được liên kết; sao chép hay di chuyển đối tượng bừa bãi có thể làm con trỏ nội bộ không còn đúng.

### Không có “con trỏ tới nút bao” riêng

Khi thêm một `Task` đã tồn tại vào intrusive list, thao tác thường chỉ nối các liên kết; không cần cấp phát `Node` mới. Tuy vậy, **Task vẫn phải được tạo ở đâu đó**, và các trường hook vẫn tiêu thụ bộ nhớ. Intrusive list giảm một **lớp bao** và chi phí cấp phát liên quan trong một số thiết kế; nó không làm phần tử hoặc metadata trở nên miễn phí.

## 3. Ba khái niệm quyền sở hữu thường bị trộn lẫn

Cụm “danh sách sở hữu nút” có thể mang nhiều nghĩa. Khi đọc API hoặc thiết kế intrusive list, cần tách ít nhất ba vấn đề:

| Vấn đề | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Quyền sở hữu vòng đời** (*lifetime ownership*) | Ai tạo, hủy, giải phóng bộ nhớ của `Task`? | Một pool/arena hoặc đối tượng quản lý công việc có thể chịu trách nhiệm; danh sách chỉ liên kết. |
| **Quyền quản lý tư cách thành viên** (*membership*) | `Task` hiện thuộc danh sách nào, đã được nối chưa? | Một hook có thể ở trạng thái `unlinked` hoặc thuộc `ready_list`. |
| **Quyền thay đổi liên kết** (*mutation authority*) | Thành phần nào được sửa `prev`/`next` và các trường `head`/`tail`? | Chỉ các phương thức `append`, `remove`, `move` của container. |

Với một intrusive list kiểu C++ dùng **con trỏ không sở hữu** (*non-owning pointer*), thao tác `remove(task)` thường chỉ **tháo liên kết**, không tự động gọi `delete task`. Đối tượng vẫn có thể tồn tại để được dùng tiếp hoặc nối vào danh sách khác. Nhưng **hợp đồng hủy thực tế phụ thuộc thư viện và chế độ hook**; cần đọc tài liệu cụ thể để biết container/destructor có tự tháo hook, yêu cầu danh sách rỗng hay có điều kiện nào khác.

Ngược lại, trong Python, `head` và các trường `next` là **tham chiếu mạnh** thông thường, nên danh sách còn có thể giữ đối tượng sống nhờ khả năng tiếp cận của bộ gom rác. Điều này không tự định nghĩa quy tắc nghiệp vụ “ai được quyền hủy”, và không tương đương với con trỏ không sở hữu trong C++.

### Một ví dụ về ranh giới sở hữu

Giả sử hệ thống công việc có ba thành phần:

- **TaskStore** tạo và quản lý vòng đời các `Task`.
- **ReadyList** là intrusive list các task đang chờ xử lý.
- **Worker** lấy task khỏi ReadyList để xử lý.

Quy tắc hợp lý là: TaskStore sở hữu vòng đời; ReadyList sở hữu **liên kết tư cách thành viên** khi task đang chờ; Worker nhận nhiệm vụ khi task đã được **tháo khỏi ReadyList**. Nếu TaskStore phá hủy task trong lúc vẫn đang được liên kết ở một intrusive list dùng con trỏ thô, `head` hoặc `prev/next` có thể trở thành con trỏ treo.

```mermaid
flowchart TD
    A["TaskStore tạo Task"] --> B["Task ở trạng thái unlinked"]
    B --> C["ReadyList.append(Task)"]
    C --> D["Task thuộc ReadyList"]
    D --> E["ReadyList.remove(Task)"]
    E --> F["Task trở lại unlinked"]
    F --> G["TaskStore có thể hủy hoặc tái sử dụng Task"]
```

Trạng thái **unlinked** là điều kiện cần trong thiết kế ví dụ trước khi chuyển phần tử sang một danh sách khác hoặc giải phóng. Trong một số thư viện, hợp đồng quản lý vòng đời/hủy có thể chi tiết hơn; không được suy luận chỉ từ tên “intrusive”.

## 4. Bất biến của một intrusive doubly linked list

Để thao tác đúng, ta đặt ra một hợp đồng biểu diễn đơn giản. Giả sử danh sách lưu `head`, `tail`, `size` và mỗi `Task` có `prev`, `next`, `owner`, trong đó `owner` ghi danh sách hiện tại hoặc `None`.

| Bất biến | Ý nghĩa |
|---|---|
| Danh sách rỗng | `head is None`, `tail is None`, `size == 0`. |
| Danh sách không rỗng | `head.prev is None` và `tail.next is None`. |
| Liên kết hai chiều | Nếu `a.next is b` thì `b.prev is a`; nếu `b.prev is a` thì `a.next is b`. |
| Liên kết đúng thành viên | Mỗi phần tử đi tới được từ `head` theo `next` có `owner is list`. |
| Không liên kết trùng | Một hook tham gia tối đa một danh sách tại một thời điểm. |
| Số phần tử | `size` bằng số phần tử đi tới được theo `next` từ `head`. |
| Không có chu trình trong biểu diễn tuyến tính | Duyệt từ `head` qua `next` cuối cùng gặp `None`. |
| Sau khi tháo một Task | `task.prev is None`, `task.next is None` và `task.owner is None`. |

Các bất biến này **không xuất hiện tự nhiên** chỉ vì có `prev` và `next`. Mọi thao tác phải thiết kế để khôi phục chúng trước khi trả quyền điều khiển cho người gọi.

**Lưu ý về quy ước `owner`:** Đây là lựa chọn của ví dụ học tập nhằm kiểm tra membership trong O(1). Intrusive list thực tế có thể dùng *sentinel*, bit trạng thái, hook đặc biệt hoặc cơ chế riêng; không phải mọi triển khai đều lưu con trỏ `owner` ở từng phần tử. Nếu không lưu thông tin thành viên, kiểm tra nút thuộc danh sách nào có thể tốn O(n) hoặc phải dựa vào tiền điều kiện của API.

## 5. Chèn và tháo: vì sao các phép nối có thể O(1)?

### Chèn một nút vào cuối

Với `tail` hiện tại là `B` và phần tử mới `C` đang `unlinked`:

```text
Trước:
head -> [A] <-> [B] <- tail          [C] (unlinked)

Sau:
head -> [A] <-> [B] <-> [C] <- tail
```

Ta cần:

1. Kiểm tra `C` chưa thuộc danh sách nào.
2. Đặt `C.prev = tail`, `C.next = None`.
3. Nếu danh sách không rỗng, đặt `tail.next = C`; nếu rỗng, đặt `head = C`.
4. Đặt `tail = C`, `C.owner = list`, tăng `size`.

Không cần duyệt từ đầu, không cần dịch các phần tử trong mảng và cũng không cần tạo một node wrapper mới. **Chèn cuối là O(1)** nếu `tail` sẵn có và phần tử đã tồn tại.

### Tháo một nút đã biết

Với `B` ở giữa `A <-> B <-> C`:

```text
Trước:
[A] <-> [B] <-> [C]
         ^
       removed

Sau:
[A] <----------> [C]        [B] (unlinked)
```

Gọi `previous = B.prev` và `following = B.next`. Cập nhật:

- Nếu `previous` tồn tại, `previous.next = following`; nếu không, `head = following`.
- Nếu `following` tồn tại, `following.prev = previous`; nếu không, `tail = previous`.
- Xóa `B.prev`, `B.next`, `B.owner` và giảm `size`.

Vì `B` có sẵn cả liên kết trước và sau, **tháo là O(1)**. Nhưng nếu người dùng chỉ biết “xóa công việc có ID 42” mà không có tham chiếu tới `Task`, cần **tìm nó** bằng cách duyệt hoặc tra bảng băm; bản thân việc duyệt intrusive list vẫn O(n).

Với **intrusive singly linked list** chỉ có `next`, việc xóa nút đã biết không tự động O(1) theo cách thông thường: cần **nút đứng trước** hoặc một cấu trúc liên kết khác hỗ trợ thao tác đó.

## 6. Cài đặt minh họa bằng Python

Python không dùng con trỏ thô như C++, nhưng ta có thể mô phỏng cùng một **giao thức membership và thay đổi liên kết** bằng tham chiếu đối tượng. Ví dụ này dùng danh sách **liên kết đôi** để cho thấy `remove(task)` có thể chạy O(1) khi đã có chính `task`.

```python
from __future__ import annotations


class Task:
    """Đối tượng nghiệp vụ chứa luôn hook của intrusive list."""

    __slots__ = ("task_id", "name", "prev", "next", "owner")

    def __init__(self, task_id: int, name: str) -> None:
        self.task_id = task_id
        self.name = name
        self.prev: Task | None = None
        self.next: Task | None = None
        self.owner: IntrusiveTaskList | None = None

    def __repr__(self) -> str:
        return f"Task({self.task_id}, {self.name!r})"


class IntrusiveTaskList:
    def __init__(self) -> None:
        self.head: Task | None = None
        self.tail: Task | None = None
        self.size = 0

    def append(self, task: Task) -> None:
        if task.owner is not None:
            raise ValueError("Task đã thuộc một danh sách")

        task.prev = self.tail
        task.next = None
        task.owner = self

        if self.tail is None:
            self.head = task
        else:
            self.tail.next = task

        self.tail = task
        self.size += 1

    def remove(self, task: Task) -> Task:
        if task.owner is not self:
            raise ValueError("Task không thuộc danh sách này")

        previous = task.prev
        following = task.next

        if previous is None:
            self.head = following
        else:
            previous.next = following

        if following is None:
            self.tail = previous
        else:
            following.prev = previous

        task.prev = None
        task.next = None
        task.owner = None
        self.size -= 1
        return task

    def pop_front(self) -> Task:
        first = self.head
        if first is None:
            raise IndexError("Danh sách rỗng")
        return self.remove(first)

    def names(self) -> list[str]:
        result: list[str] = []
        current = self.head
        while current is not None:
            result.append(current.name)
            current = current.next
        return result


ready = IntrusiveTaskList()
running = IntrusiveTaskList()

a = Task(1, "biên dịch")
b = Task(2, "kiểm thử")
c = Task(3, "triển khai")

ready.append(a)
ready.append(b)
ready.append(c)
assert ready.names() == ["biên dịch", "kiểm thử", "triển khai"]
assert ready.size == 3

# Không thể liên kết cùng một hook vào hai danh sách.
try:
    running.append(b)
except ValueError:
    pass
else:
    raise AssertionError("Phải từ chối thêm trùng hook")

# Tháo khỏi ready rồi mới chuyển sang running.
ready.remove(b)
running.append(b)

assert ready.names() == ["biên dịch", "triển khai"]
assert running.names() == ["kiểm thử"]
assert b.owner is running

assert running.pop_front() is b
assert b.owner is None
assert b.prev is None and b.next is None
assert running.size == 0
```

### Điều gì làm ví dụ này là intrusive?

Đối tượng `Task` tự chứa **`prev`, `next`, `owner`**. Hai danh sách `ready` và `running` không tạo thêm một wrapper `Node(Task)` cho mỗi lần thêm. Khi `ready.remove(b)`, đối tượng `b` vẫn tồn tại và có thể tham gia `running`; đây là **tháo tư cách thành viên** chứ không phải xóa đối tượng nghiệp vụ.

Bản triển khai cố tình công khai các trường để phục vụ học tập. Trong ứng dụng thực, cần hạn chế việc mã ngoài sửa `task.prev`/`task.next`/`task.owner`; nếu sửa trực tiếp, người gọi có thể phá bất biến mà `append` và `remove` không kiểm soát được.

### Chi phí của các phương thức

| Phương thức | Thời gian | Bộ nhớ phụ trợ |
|---|---|---|
| `append(task)` với một Task có sẵn, chưa liên kết | **O(1)** | **O(1)**; không tạo wrapper nút mới |
| `remove(task)` khi đã biết Task thuộc danh sách | **O(1)** | **O(1)** |
| `pop_front()` | **O(1)** | **O(1)** |
| `names()` | **O(n)** | **O(n)** cho danh sách kết quả |
| Tìm Task theo `task_id` chỉ bằng cách duyệt | **O(n)** trường hợp xấu nhất | **O(1)** nếu chỉ giữ biến hiện tại |
| Chuyển một Task đã biết giữa hai danh sách | **O(1)** cho tháo và nối | **O(1)** |

Mỗi Task vẫn cần lưu dữ liệu nghiệp vụ và thêm **ba tham chiếu hook** trong ví dụ, nên chi phí lưu trữ các `n` Task vẫn là **Θ(n)**. Với một hệ thống có nhiều Task, các trường hook có thể đã tồn tại trong đối tượng từ trước; tiết kiệm chính nằm ở việc **không cần cấp phát một nút bao riêng cho mỗi lần liên kết**.

## 7. Vì sao một hook chỉ được tham gia một danh sách?

Giả sử một `Task` có duy nhất `prev` và `next`, đang ở danh sách A:

```text
Danh sách A:
[A1] <-> [Task] <-> [A2]
```

Nếu nối chính `Task` vào danh sách B bằng cách ghi lại `Task.prev` và `Task.next`, hai trường này sẽ thay bằng các hàng xóm trong B. Danh sách A vẫn có thể giữ tham chiếu từ `A1.next` tới `Task`, nhưng `Task.next` đã trỏ sang phần tử của B. **Đường đi của A có thể bị nối nhầm sang B**, và việc xóa `Task` từ một bên dễ làm hỏng cả hai.

Quy tắc an toàn với **một hook** là:

> **Một hook chỉ được liên kết vào tối đa một danh sách tại cùng thời điểm. Muốn chuyển, phải tháo khỏi danh sách cũ trước.**

Trạng thái unlinked trong ví dụ được nhận diện bằng `owner is None`. Chỉ kiểm tra `prev is None` hoặc `next is None` là **không đủ**: một nút đang ở đầu có `prev is None`, nút cuối có `next is None`, và một danh sách một phần tử có thể có cả hai bằng `None`.

### Muốn một Task thuộc nhiều danh sách thì sao?

Một Task có thể cần xuất hiện đồng thời trong:

- Danh sách tác vụ theo **thứ tự lập lịch**.
- Danh sách tác vụ theo **nhóm ưu tiên**.

Giải pháp intrusive là dùng **hai hook riêng biệt**, mỗi hook có liên kết và trạng thái thành viên độc lập:

```text
Task
+------------------------------+
| task_id, priority, payload   |
+------------------------------+
| scheduling_hook: prev, next  |
+------------------------------+
| priority_hook: prev, next    |
+------------------------------+
```

Hai danh sách phải được thiết kế để truy cập **đúng hook** của mình; không được cùng ghi lên một cặp `prev/next`. Điều này cho phép một đối tượng có nhiều tư cách thành viên nhưng tăng kích thước mỗi đối tượng và độ phức tạp quản lý vòng đời. Từ một hook, hệ thống cũng cần biết cách truy lại đối tượng chứa hook theo hợp đồng thư viện hoặc biểu diễn đã chọn.

Một lựa chọn khác là **non-intrusive list** với nhiều node wrapper riêng cùng trỏ tới một Task; cách này thường thuận tiện hơn nếu muốn tách kiểu nghiệp vụ khỏi các kiểu chỉ mục.

## 8. Quyền sở hữu, vòng đời và địa chỉ ổn định trong C/C++

Các hệ thống dùng intrusive list với con trỏ trực tiếp cần giải quyết vấn đề mà Python che bớt nhờ quản lý đối tượng: **con trỏ chỉ hợp lệ khi vùng nhớ của đối tượng còn sống và ở địa chỉ đúng**.

Ví dụ cấu trúc C++ mang tính minh họa:

```cpp
struct Job {
    int id;
    Job* prev = nullptr;
    Job* next = nullptr;
    // Nội dung công việc...
};

struct JobList {
    Job* head = nullptr;
    Job* tail = nullptr;
};
```

Những con trỏ này có thể trỏ trực tiếp từ một đối tượng `Job` sang đối tượng khác. Nhưng hai kiểu con trỏ `Job*` không cho biết ai **sở hữu bộ nhớ** và ai có quyền `delete` nó. Phải có quy tắc ngoài cấu trúc này.

### Điều kiện vòng đời bắt buộc

1. **Đối tượng còn sống suốt thời gian được liên kết.** Hủy một `Job` khi `head`, `tail` hoặc các nút khác còn giữ con trỏ tới nó tạo ra tham chiếu treo và có thể dẫn tới hành vi không xác định khi truy cập.
2. **Tháo nút trước khi giải phóng hoặc tái sử dụng vùng nhớ.** Tránh để các liên kết tiếp tục trỏ vào nơi đã được dùng cho đối tượng khác.
3. **Giữ địa chỉ ổn định khi đang liên kết.** Nếu đối tượng nằm trong một buffer có thể di chuyển khi mở rộng, các con trỏ đến địa chỉ cũ có thể vô hiệu.
4. **Không sao chép hook như một giá trị độc lập rồi mặc nhiên xem bản sao là thành viên.** Bản sao của `prev/next` có thể trỏ vào hàng xóm của đối tượng cũ nhưng các hàng xóm chưa hề nối tới bản sao.
5. **Có chủ sở hữu vòng đời rõ ràng.** Có thể là một pool cấp phát, arena với chính sách giải phóng, hoặc đối tượng được quản lý bằng con trỏ sở hữu như `std::unique_ptr`; danh sách intrusive chỉ giữ các liên kết theo hợp đồng riêng.

Ví dụ, một `std::vector<Job>` có thể cấp phát lại và **di chuyển các Job** khi tăng capacity. Nếu liên kết giữa các Job đang dùng `Job*` trỏ vào vị trí cũ, cấu trúc có nguy cơ bị phá. Một thiết kế có địa chỉ phần tử ổn định hơn là cấp từng `Job` riêng và quản lý vòng đời bằng những chủ sở hữu thích hợp; việc di chuyển **chính đối tượng `unique_ptr`** không đồng nghĩa di chuyển đối tượng `Job` mà nó quản lý.

**Quan trọng:** đây là lý do không thể nhìn vào độ phức tạp O(1) của `unlink` rồi bỏ qua chi phí và ràng buộc quản lý vòng đời. Các ràng buộc bộ nhớ là **một phần của tính đúng**.

### Ownership và membership khác nhau trong mã

Một thành phần có thể dùng `std::unique_ptr<Job>` để sở hữu công việc, còn danh sách intrusive dùng `Job*` để liên kết. Danh sách **không tự nhận quyền sở hữu đối tượng** chỉ nhờ được phép liên kết nó. Trước khi chủ sở hữu cho `unique_ptr` hủy `Job`, mọi hook của `Job` phải được tháo an toàn theo hợp đồng.

Trong Rust, việc tạo intrusive list an toàn còn phức tạp vì phải phối hợp **pinning, aliasing và lifetime**; không thể giả định một tham chiếu bình thường được phép giữ lại sau khi đối tượng di chuyển. Các thư viện intrusive thường định nghĩa ràng buộc riêng; người dùng nên ưu tiên API đã được kiểm chứng khi nhu cầu thật sự cần cấu trúc này.

## 9. Bộ cấp phát, chi phí và những đánh đổi thực tế

Intrusive list và non-intrusive list đều có thể cho **O(1)** khi chèn/xóa tại vị trí đã biết. Điểm khác biệt không chỉ nằm ở Big-O.

| Khía cạnh | Intrusive list | Non-intrusive linked list |
|---|---|---|
| Cấp phát khi thêm đối tượng đã tồn tại | Thường chỉ nối hook, không cần tạo wrapper. | Thường cần tạo/cấp phát node wrapper, trừ khi dùng pool/handle có sẵn. |
| Bộ nhớ cho liên kết | Nằm ngay trong đối tượng; có thể gồm `prev/next/owner`. | Nằm trong node wrapper của container. |
| Quyền sở hữu dữ liệu | Thường phải thiết kế bên ngoài container; tùy thư viện. | Container thường quản lý nút; quyền sở hữu giá trị/đối tượng vẫn phụ thuộc kiểu lưu. |
| Tái sử dụng phần tử | Có thể tháo/nối lại chính một đối tượng mà không cấp phát wrapper. | Có thể phải chuyển node handle hoặc tạo nút mới theo API. |
| Tính độc lập của kiểu nghiệp vụ | Kiểu chứa hook nên bị ràng buộc vào cấu trúc. | Kiểu nghiệp vụ không nhất thiết biết về container. |
| Nguy cơ lỗi | Trùng hook, vòng đời, địa chỉ, mutation trực tiếp, nhầm membership. | Chủ yếu do lỗi thao tác node/iterator và hợp đồng sở hữu của container. |
| Khả năng truy cập theo chỉ số | O(n) nếu chỉ có liên kết. | O(n) nếu chỉ có liên kết. |

Cả hai biểu diễn dùng **Θ(n)** không gian lưu `n` phần tử và liên kết. Intrusive list có thể giảm **số đối tượng wrapper và số lần gọi bộ cấp phát**, nhưng không có bảo đảm rằng nó luôn dùng ít RAM hơn hoặc chạy nhanh hơn trong mọi chương trình. Bố trí `Task` trong bộ nhớ, kích thước mỗi hook, cách cấp phát pool, nhánh điều kiện và tính cục bộ CPU cache đều ảnh hưởng thực tế.

### So với mảng động

Mảng động lưu phần tử/tham chiếu trong một vùng liên tiếp, truy cập `a[i]` O(1), và có tính cục bộ bộ nhớ thường tốt. Chèn/xóa giữa mảng giữ thứ tự thường mất O(n) vì phải dịch dữ liệu. Intrusive list cho phép **O(1) chèn/xóa khi đã biết phần tử hoặc vị trí liên kết**, nhưng truy cập phần tử theo chỉ số và tìm theo giá trị vẫn mất O(n).

Vì thế, intrusive list có lợi nhất khi hệ thống **đã nắm giữ handle/con trỏ tới Task**, cần di chuyển nhiều Task giữa các hàng đợi/danh sách, và muốn giảm cấp phát node wrapper. Nếu thao tác chính là truy cập chỉ số hoặc duyệt liên tục dữ liệu lớn, mảng động có thể phù hợp hơn.

## 10. Tình huống áp dụng: hàng đợi công việc và bộ lập lịch

Hãy xét một bộ lập lịch có hàng đợi **ready**, **blocked** và **running**. Mỗi Task tồn tại độc lập trong một kho quản lý vòng đời.

Với **một hook** trên Task, nó chỉ có thể thuộc **một** hàng đợi tại một thời điểm:

```text
TaskStore sở hữu Task
         |
         v
ready_list --remove(task)--> task unlinked --append(task)--> blocked_list
         |                                                 |
         +---------------- giữ cùng một đối tượng Task -----+
```

Một quy trình chuyển Task:

1. Bộ lập lịch đã biết tham chiếu tới Task cần chuyển.
2. Kiểm tra Task thuộc `ready_list`.
3. Gọi `ready_list.remove(task)`: tháo liên kết, O(1) với hook đôi hợp lệ.
4. Gọi `blocked_list.append(task)`: nối vào đuôi danh sách khác, O(1).
5. Cập nhật trạng thái nghiệp vụ của Task cho nhất quán với danh sách mới.

Lưu ý thao tác 3–5 cần được phối hợp cẩn thận: nếu cập nhật trạng thái nghiệp vụ thất bại giữa chừng hoặc nhiều luồng cùng thao tác, hệ thống có thể thấy Task không nhất quán. Với yêu cầu giao dịch hoặc đồng thời, dùng cơ chế **khóa/giao thức cập nhật nguyên tử** phù hợp thay vì chỉ dựa vào vài phép gán liên kết.

### Điều gì sẽ xảy ra nếu cần vừa “ready” vừa “in deadline order”?

Nếu mỗi Task cần xuất hiện đồng thời trong **hàng đợi ready** và **chỉ mục theo hạn xử lý**, một hook không đủ. Có thể sử dụng:

- Hai hook độc lập nếu cả hai chỉ mục đều là intrusive list.
- Một intrusive list cho ready, cộng một heap hoặc cây theo deadline giữ **handle tới Task**.
- Các cấu trúc không intrusive hoặc kết hợp tùy thao tác chủ đạo.

Heap giữ bất biến ưu tiên, Map/bảng băm hỗ trợ tìm Task theo ID, còn intrusive list hỗ trợ di chuyển hoặc tháo Task đã biết nhanh. **Không phải mọi cấu trúc đều cần dùng intrusive**, và cùng một đối tượng có thể được tham chiếu trong nhiều chỉ mục nếu quy tắc vòng đời và đồng bộ được thiết kế rõ.

## 11. An toàn khi duyệt, xóa và cập nhật đồng thời

### Tháo nút ngay trong lúc duyệt

Một lỗi thường gặp là xóa `current` rồi ngay lập tức đọc `current.next` để tiếp tục. Nếu thao tác `remove` đặt `current.next = None`, vòng duyệt có thể dừng sớm; nếu giải phóng vùng nhớ ở môi trường con trỏ thô, đọc `current.next` còn có thể nguy hiểm.

Khi API cho phép xóa trong lúc duyệt, cần lưu **nút kế trước khi tháo nút hiện tại**:

```python
current = ready.head

while current is not None:
    following = current.next
    if current.name.startswith("x-"):
        ready.remove(current)
    current = following
```

Đoạn mã giả định không có thành phần khác đồng thời sửa `ready` và chỉ tháo `current`; dưới điều kiện này, `following` là nút tiếp theo đã được giữ tham chiếu trước khi liên kết của `current` bị xóa. Trong môi trường C/C++, nếu phần tử bị hủy, không được giữ hay dùng con trỏ sau khi vòng đời kết thúc; phải tuân thủ quy tắc iterator hoặc API xóa an toàn của thư viện.

### Iterator/handle không tự luôn hợp lệ

Một intrusive list có thể giữ **con trỏ ổn định tới Task** miễn Task còn sống, nhưng điều đó **không** đồng nghĩa một iterator hoặc vị trí duyệt vẫn thuộc danh sách cũ sau khi Task bị tháo. Một số thư viện định nghĩa chính xác iterator nào còn hợp lệ sau `erase`, `splice`, hủy container hoặc thay đổi liên kết. Nếu tự cài đặt, phải ghi rõ hợp đồng để người gọi không đọc nhầm một đường liên kết đã bị thay đổi.

### Nhiều luồng

Nếu hai luồng cùng sửa `head`, `tail`, `prev` hay `next` mà không đồng bộ, danh sách có thể bị mất liên kết, tạo chu trình, hoặc làm hỏng bộ đếm `size`. Bảo đảm **O(1)** của thao tác nối liên kết không cung cấp an toàn luồng. Cần khóa, giới hạn quyền ghi cho một luồng, hoặc cấu trúc đồng thời được thiết kế chuyên biệt theo yêu cầu hệ thống.

## 12. Quy trình lựa chọn và kiểm tra

Trước khi dùng intrusive list, hãy tự trả lời tuần tự:

1. **Đối tượng có tồn tại độc lập với danh sách không?** Nếu Task được tạo trong pool/store và được chuyển qua nhiều hàng đợi, intrusive list có thể phù hợp.
2. **Ai quản lý vòng đời?** Xác định nơi tạo/hủy Task và thời điểm bắt buộc unlink từng hook.
3. **Một Task cần tham gia mấy danh sách đồng thời?** Một hook cho một membership; dùng nhiều hook nếu cần nhiều membership độc lập.
4. **Ta có sẵn handle tới Task không?** Nếu phải tìm bằng ID qua danh sách mỗi lần, vẫn tốn O(n); có thể cần Map để tìm nhanh.
5. **Địa chỉ Task có ổn định không?** Nếu dùng con trỏ, xác minh việc cấp phát, di chuyển, copy và hủy không làm vô hiệu các liên kết.
6. **Ai được quyền thay đổi hook?** Đóng gói các thao tác thay liên kết và kiểm tra owner/membership khi cần.
7. **Có yêu cầu xóa trong lúc duyệt hay đa luồng?** Định nghĩa hợp đồng iterator và đồng bộ.
8. **Đã tính cả chi phí bộ nhớ chưa?** So sánh kích thước hook, node wrapper, pool, metadata và hành vi cấp phát theo workload thực tế.

### Các lỗi cần nhận biết

- **Liên kết hai lần cùng một hook:** một Task xuất hiện ở hai danh sách nhưng chỉ có một cặp `prev/next`.
- **Hủy Task khi vẫn liên kết:** để lại con trỏ treo trong intrusive list dùng con trỏ không sở hữu.
- **Di chuyển Task trong bộ nhớ:** các con trỏ tới địa chỉ trước đó mất hiệu lực.
- **Sao chép nguyên hook đã liên kết:** bản sao giữ liên kết không phù hợp với hàng xóm và owner.
- **Quên cập nhật đầu/cuối:** xóa phần tử đầu/cuối mà `head` hoặc `tail` vẫn trỏ tới đối tượng cũ.
- **Đọc hook sau khi tháo:** `remove` có thể xóa `prev/next`; phải lưu nút kế trước khi dùng cho duyệt có xóa.
- **Nhầm identity với giá trị:** hai Task cùng tên không phải cùng đối tượng; cần membership theo đối tượng/hook thực.
- **Cho rằng `prev is None` nghĩa là chưa liên kết:** nút đầu hợp lệ cũng có `prev is None`.
- **Coi Python reference và C++ raw pointer có cùng ngữ nghĩa vòng đời:** Python giữ đối tượng sống qua tham chiếu mạnh; C++ raw pointer không sở hữu vùng nhớ.
- **Gọi xóa O(1) mà quên bước tìm:** biết ID khác với đã có con trỏ tới nút.
- **Sửa hook từ bên ngoài container:** phá bất biến về chiều thuận/ngược và `size`.
- **Bỏ qua đồng thời:** nhiều luồng thao tác mà không có giao thức an toàn có thể phá cấu trúc.

## 13. Tự kiểm tra

**Câu 1.** Trong một non-intrusive list chứa con trỏ `Task*`, node wrapper và Task khác nhau như thế nào? Điều gì thay đổi khi chuyển sang intrusive list?

**Câu 2.** Tại sao một Task chỉ có một cặp `prev/next` không thể đồng thời thuộc `ready_list` và `blocked_list`? Hãy đề xuất hai giải pháp.

**Câu 3.** Intrusive doubly linked list có tham chiếu `task` đã biết. Nêu các phép cập nhật khi tháo `task` khỏi giữa danh sách, và phân tích thời gian.

**Câu 4.** Một hệ thống C++ lưu các Job trực tiếp trong `std::vector<Job>` và liên kết chúng với nhau bằng `Job*`. Khi vector tăng capacity và di chuyển phần tử, rủi ro là gì?

**Câu 5.** Với Python, sau `ready.append(task)` rồi `del task`, có thể khẳng định đối tượng Task đã bị hủy không? Vì sao? Việc này khác thế nào so với một danh sách intrusive dùng con trỏ thô không sở hữu?

**Câu 6.** Vì sao `remove(task)` của ví dụ là O(1), nhưng thao tác “xóa Task có ID 123” chỉ bằng cách duyệt intrusive list vẫn O(n)?

**Câu 7.** Khi duyệt danh sách và xóa một số phần tử, tại sao cần lưu `following = current.next` trước khi tháo `current`? Điều kiện nào khiến cách duyệt này không còn an toàn?

**Câu 8.** Một hệ thống cần các Task đồng thời thuộc danh sách xử lý và danh sách theo deadline. Nếu dùng intrusive, mỗi Task cần bao nhiêu hook, và quyền sở hữu vòng đời Task nên nằm ở đâu?

### Gợi ý đáp án

1. Non-intrusive list có **node wrapper riêng** giữ con trỏ hoặc giá trị Task; Task không cần biết liên kết. Intrusive list lưu trường hook **ngay trong Task**, và container nối trực tiếp các Task.
2. Hai danh sách sẽ cùng ghi đè lên `prev/next` của một Task, gây phá cấu trúc. Có thể **tháo khỏi danh sách cũ trước khi nối sang danh sách mới**, hoặc dùng **hai hook độc lập** nếu Task phải thuộc cả hai cùng lúc.
3. Cho `p=task.prev`, `q=task.next`; đặt `p.next=q` và `q.prev=p` (cùng xử lý trường hợp đầu/cuối), cập nhật `head`/`tail` nếu cần, xóa hook và giảm size. Với task đã biết và membership hợp lệ, các thao tác là **O(1)**.
4. Khi vector tái cấp phát, địa chỉ phần tử có thể thay đổi, trong khi các con trỏ liên kết vẫn trỏ tới vùng cũ; truy cập chúng có thể dẫn đến hành vi không xác định. Phải giữ địa chỉ ổn định hoặc thiết kế lại liên kết bằng chỉ số/handle hợp lệ.
5. Không. `ready.head` và các liên kết có thể vẫn giữ tham chiếu mạnh tới Task, nên xóa **tên biến** không nhất thiết xóa đối tượng. Trong C++, một `Job*` không sở hữu **không** tự kéo dài vòng đời `Job`; nếu chủ sở hữu hủy Job khi đang linked thì có thể xuất hiện con trỏ treo.
6. `remove(task)` dùng trực tiếp `prev/next` đã có để nối lại hai hàng xóm, O(1). Muốn tìm theo ID mà không có chỉ mục cần quét tối đa `n` Task, O(n); có thể kết hợp bảng băm để tìm theo ID.
7. Sau remove, `current.next` có thể đã bị đặt `None` hoặc đối tượng có thể không còn sống. Lưu trước giúp tiếp tục dưới giả thiết không có sửa đổi khác và `following` vẫn hợp lệ. Nếu có luồng khác thay liên kết hoặc hủy nút, cần đồng bộ và tuân thủ hợp đồng vòng đời.
8. Nếu cả hai danh sách đều dùng intrusive list và Task phải có hai membership đồng thời, cần **hai hook riêng biệt**. Một TaskStore/pool hoặc chủ sở hữu độc lập quản lý vòng đời và bảo đảm tháo cả hai hook trước khi giải phóng.

## Ghi nhớ

**Intrusive list** đặt các liên kết ngay trong đối tượng nghiệp vụ, giúp nối/tháo **một phần tử đã biết** mà không cần node wrapper riêng. Với hook đôi và `head/tail`, các thao tác nối cuối, tháo nút và chuyển phần tử giữa danh sách có thể **O(1)**.

Đổi lại, loại danh sách này đòi hỏi kỷ luật cao về **quyền sở hữu vòng đời, tư cách thành viên, địa chỉ ổn định và quyền sửa hook**. Một hook chỉ nên thuộc **một danh sách tại một thời điểm**; muốn tham gia nhiều danh sách đồng thời cần các hook độc lập. Trong hệ thống dùng con trỏ không sở hữu, **phải tháo liên kết trước khi hủy hoặc tái sử dụng đối tượng**.

Hãy chọn intrusive list khi tiết kiệm node wrapper và cấp phát mang lại lợi ích thực tế, đồng thời có thể giữ chắc các bất biến. Khi cần API đơn giản, ít phụ thuộc kiểu phần tử hoặc quản lý vòng đời dễ hơn, danh sách không intrusive hoặc mảng động thường thuận tiện hơn.
