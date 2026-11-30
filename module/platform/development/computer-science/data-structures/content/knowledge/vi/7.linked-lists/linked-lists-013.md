# Phát hiện chu trình và phân biệt chu trình hợp lệ với lỗi liên kết

Một danh sách liên kết đơn thông thường kết thúc tại `null`/`None`. Nhưng đôi khi đường `next` từ một nút lại quay về nút đã gặp. Đây là **chu trình (cycle)**: thao tác duyệt bằng vòng lặp “đi đến khi gặp null” có thể không bao giờ dừng. Điều đáng chú ý là chu trình **không phải lúc nào cũng là lỗi**. Danh sách liên kết vòng được thiết kế để nút cuối nối về nút đầu, phù hợp với lịch xử lý luân phiên hoặc một số cách cài hàng đợi. Ngược lại, nếu danh sách đáng lẽ kết thúc tại null mà một nút lại nối về giữa danh sách, đó là một liên kết sai có thể gây lặp vô hạn và khiến dữ liệu mất khả năng truy cập theo cách dự kiến.

Bài này thuộc chương **Danh sách liên kết** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun đặt nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**; nghiên cứu bất biến, thao tác cùng độ phức tạp thời gian và bộ nhớ để chọn cấu trúc phù hợp. Ta sẽ xác định chu trình bằng **tập nút đã thăm** và **thuật toán hai con trỏ Floyd**, tìm điểm bắt đầu/độ dài chu trình, rồi dùng **hợp đồng cấu trúc** để quyết định chu trình đó hợp lệ hay phản ánh lỗi liên kết.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả chính xác chu trình trong đường `next` của danh sách liên kết, phân biệt **đường dẫn tới chu trình** và **phần vòng lặp**.
2. Phát hiện chu trình bằng tập **định danh nút đã thăm** trong O(n) thời gian, O(n) bộ nhớ phụ; giải thích vì sao không thể chỉ so sánh giá trị dữ liệu của nút.
3. Cài đặt và giải thích thuật toán **Floyd (slow/fast pointers)** trong O(n) thời gian, O(1) bộ nhớ phụ.
4. Xác định **nút vào chu trình**, **độ dài chu trình** và **số nút trước chu trình** mà không duyệt vô hạn.
5. Phân biệt danh sách **tuyến tính**, **vòng đơn**, **vòng đôi**, danh sách có **nút canh (sentinel)**; nêu được bất biến xác định chu trình hợp lệ.
6. Phát hiện những lỗi như `tail.next` trỏ nhầm vào nút giữa, tự nối sai, liên kết `next/prev` không đối xứng và con trỏ treo.
7. Đề xuất cách duyệt, chèn, xóa, kiểm tra và gỡ lỗi an toàn theo cấu trúc được chọn.

## 2. Chu trình là thuộc tính của liên kết, không phải của giá trị

### 2.1. Định nghĩa trên đường next

Cho một `head` và một chuỗi đi theo `next`:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> [D] -> null
~~~

Đây là **danh sách tuyến tính không vòng**: mỗi nút được ghé tối đa một lần; sau nút cuối, `next` là null. Nếu đổi liên kết của D để nó quay về B:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> [D]
        ^             |
        |_____________|
~~~

Ta có đường duyệt `A, B, C, D, B, C, D, ...`. Nút B, C và D tạo thành một chu trình. A là nút nằm trên **đường dẫn trước chu trình**, không thuộc vòng. Vì vậy câu “danh sách có chu trình” **không đồng nghĩa** “mọi nút đều nằm trên vòng”.

Trong danh sách liên kết đơn hữu hạn, mỗi nút có **nhiều nhất một liên kết `next`**. Bắt đầu từ một `head` hợp lệ, liên tục theo `next` chỉ có hai khả năng:

- Gặp null: đường liên kết chấm dứt, **không có chu trình reachable từ head**.
- Gặp lại một nút đã thăm: đường liên kết có **chu trình**; từ thời điểm ấy, việc theo `next` lặp vô hạn nếu không có điều kiện dừng khác.

Từ “reachable” nghĩa là **đi tới được từ head theo next**. Một chu trình ở nhóm nút hoàn toàn không nối với head sẽ không được thuật toán bắt đầu từ head phát hiện. Muốn kiểm tra toàn bộ các nút được cấp phát, cần thêm danh sách hoặc bộ đăng ký nút ngoài cấu trúc bắt đầu tại head.

### 2.2. Ba đại lượng cần phân biệt

Trong mô hình danh sách đơn có đường đi tới vòng, đặt:

- \(\mu\) (mu): số cạnh/nút **trước nút đầu tiên của chu trình**, bắt đầu từ head; còn gọi là độ dài tiền tố.
- \(\lambda\) (lambda): **độ dài chu trình**, bằng số nút khác nhau trên vòng.
- \(n=\mu+\lambda\): số nút **khác nhau có thể tới từ head**.

~~~text
          Tiền tố (μ = 2)     Chu trình (λ = 3)
head
 |
 v
[A] -> [B] -> [C] -> [D] -> [E]
               ^             |
               |_____________|

Đầu chu trình = C
Các nút khác nhau reachable = A, B, C, D, E
n = 2 + 3 = 5
~~~

Với danh sách vòng đơn hợp lệ có `head` nằm trên chính vòng, \(\mu=0\). Nếu \(\mu>0\), danh sách vẫn có chu trình nhưng **không** là một vòng khép kín bắt đầu và kết thúc đúng tại head theo hợp đồng danh sách vòng thông thường.

### 2.3. Giá trị trùng không tạo chu trình

~~~text
[7] -> [4] -> [7] -> null
~~~

Hai nút mang giá trị `7` nhưng là **hai đối tượng/nút khác nhau**. Đường `next` vẫn kết thúc tại null nên không có chu trình. Ngược lại:

~~~text
[7] -> [4] -> [9]
        ^      |
        |______|
~~~

Vòng là do liên kết quay lại **cùng nút** có giá trị 4, không phụ thuộc nhãn giá trị trên nút. Khi phát hiện chu trình, hãy so sánh **danh tính nút/tham chiếu** (`is` trong Python), không dùng phép bằng nhau nội dung (`==`) nếu các nút có thể chứa giá trị trùng.

## 3. Chu trình khi nào hợp lệ, khi nào là lỗi?

Câu trả lời phụ thuộc vào **cấu trúc mà chương trình cam kết duy trì**. Phát hiện được một vòng chỉ cung cấp thông tin về hình dạng đường liên kết; **chưa đủ** để kết luận đúng hay sai.

| Kiểu cấu trúc được thiết kế | Bất biến về liên kết | Chu trình theo next được hiểu thế nào? |
| --- | --- | --- |
| Danh sách liên kết đơn tuyến tính | `tail.next is None`; duyệt từ head kết thúc tại null | Bất kỳ chu trình reachable nào cũng vi phạm hợp đồng |
| Danh sách liên kết vòng đơn, không sentinel | Rỗng: `head is None`; không rỗng: từ head đi đúng `size` bước trở lại head | Vòng có điểm vào đúng head và số nút đúng size là điều kiện cần của cấu trúc hợp lệ |
| Danh sách vòng đôi | Vòng theo next/prev; `x.next.prev is x` và `x.prev.next is x`; đếm đúng size | Vòng next hợp lệ nếu đồng thời giữ các liên kết ngược và quy ước head/tail |
| Danh sách tuyến tính có nút canh | Nút canh kết nối tới nút đầu/cuối theo quy ước riêng | Phải kiểm tra quy ước; không thể suy ra hợp lệ chỉ từ việc có chu trình |
| Danh sách vòng đôi dùng sentinel | Sentinel nối về chính nó khi rỗng; các nút dữ liệu nối thành vòng bao gồm sentinel khi không rỗng | Chu trình có chủ đích, nhưng sentinel không được đếm là phần tử dữ liệu |

**Ví dụ chu trình hợp lệ** trong danh sách vòng đơn:

~~~text
head
 |
 v
[A] -> [B] -> [C]
 ^             |
 |_____________|

size = 3
tail = C
tail.next = head
~~~

**Ví dụ lỗi liên kết** trong một danh sách vòng đơn kỳ vọng có head A:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> [D]
        ^             |
        |_____________|

Floyd tìm thấy chu trình, nhưng điểm vào là B, không phải A.
Không thể duyệt từ A rồi quay lại A.
~~~

**Ví dụ lỗi ngay cả khi đã có vòng quay về head:** danh sách vòng đôi có thể có liên kết `next` đúng nhưng một `prev` trỏ sai nút. Vì vậy, phải kiểm tra cả **bất biến hai chiều**, không chỉ sự tồn tại của vòng.

Một ứng dụng có thể chủ ý dùng chu trình trong **đồ thị** nói chung, ví dụ mạng giao thông. Nhưng ở bài này ta đang xét đường **`next` một chiều của danh sách**; quy ước đúng của danh sách mới là tiêu chí đánh giá.

## 4. Phát hiện bằng tập nút đã thăm

Cách dễ hiểu nhất là giữ một tập các **nút đã gặp**. Nếu đang đi theo `next` mà gặp lại đúng một nút, tức có chu trình.

### 4.1. Ví dụ Python hoàn chỉnh

Để tránh so sánh nội dung giữa hai nút khác nhau, mẫu dưới đây dùng `@dataclass(eq=False)`. Các nút được so sánh bằng danh tính và có thể dùng làm khóa trong `set`.

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: int
    next: "Node | None" = None


def first_repeated_node(head):
    """Nút đầu tiên bị gặp lại; trả None nếu đến cuối danh sách."""
    seen = set()
    current = head

    while current is not None:
        if current in seen:
            return current

        seen.add(current)
        current = current.next

    return None


# Danh sách tuyến tính: A -> B -> C -> None
a = Node(7)
b = Node(4)
c = Node(7)  # Giá trị trùng với a, nhưng là nút khác.
a.next = b
b.next = c
assert first_repeated_node(a) is None

# C -> B tạo chu trình: A -> B -> C -> B -> ...
c.next = b
assert first_repeated_node(a) is b

# Danh sách rỗng không có chu trình.
assert first_repeated_node(None) is None
~~~

Ở ví dụ này, `set` chứa **tham chiếu tới chính nút**, không phải `node.value`. Với các kiểu nút có quy tắc hash/so sánh bằng nhau theo nội dung, phải chủ động chọn cơ chế định danh nút; không được mặc định một bộ `set` các giá trị dữ liệu sẽ phát hiện đúng chu trình.

### 4.2. Chi phí và lợi ích

Gọi n là số nút khác nhau reachable từ head:

- **Thời gian O(n) kỳ vọng** nếu tra/thêm nút vào hash set có chi phí O(1) kỳ vọng.
- **Bộ nhớ phụ O(n)** để giữ tối đa n tham chiếu tới những nút đã đi qua.
- Khi phát hiện chu trình, **nút đầu tiên bị gặp lại chính là nút vào vòng** đối với đường đi có một liên kết `next` mỗi nút.
- Có thể tận dụng tập đã thăm để hiển thị danh sách nút duy nhất phục vụ kiểm tra, nhưng cần thêm bộ nhớ.

Cách này thích hợp khi ưu tiên **dễ hiểu và thuận tiện để gỡ lỗi**. Tuy nhiên, nếu danh sách dài hàng triệu nút và chỉ cần phát hiện có chu trình, bộ nhớ O(n) có thể quá lớn; khi ấy dùng thuật toán hai con trỏ.

## 5. Floyd: rùa và thỏ (slow/fast pointers)

**Floyd's cycle detection algorithm** dùng hai tham chiếu bắt đầu từ head:

- `slow` đi **một** bước `next` mỗi vòng.
- `fast` đi **hai** bước `next` mỗi vòng.
- Nếu một trong các đường đi tới null, không có chu trình reachable.
- Nếu `slow is fast` tại một nút, có chu trình.

### 5.1. Cài đặt chuẩn, không cần hash set

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: int
    next: "Node | None" = None


def floyd_meeting_node(head):
    """Trả một nút gặp nhau trong vòng; None nếu không có vòng."""
    slow = head
    fast = head

    while fast is not None and fast.next is not None:
        slow = slow.next
        fast = fast.next.next

        if slow is fast:
            return slow

    return None


a = Node(1)
b = Node(2)
c = Node(3)
d = Node(4)

a.next = b
b.next = c
c.next = d

assert floyd_meeting_node(a) is None

d.next = b
assert floyd_meeting_node(a) is not None

one = Node(99)
one.next = one
assert floyd_meeting_node(one) is one

assert floyd_meeting_node(None) is None
~~~

Điều kiện `while fast is not None and fast.next is not None` bảo vệ việc đọc `fast.next.next` trên **danh sách nút Python hợp lệ**, kể cả danh sách có 0 hoặc 1 phần tử. Nếu danh sách không có chu trình, `fast` sẽ đi tới cuối và vòng lặp dừng. Nếu có chu trình, khi cả hai vào vòng, tốc độ tương đối của `fast` so với `slow` là một bước mỗi lượt; chúng sẽ gặp nhau.

**Không dùng `slow == fast` nếu lớp nút so sánh bằng giá trị.** Bài toán yêu cầu hai tham chiếu trỏ tới **cùng một nút**, nên dùng `is` trong Python hoặc so sánh con trỏ tới nút tương ứng trong C/C++.

### 5.2. Vì sao chúng chắc chắn gặp nhau khi có vòng?

Giả sử chu trình có \(\lambda\) nút. Sau khi cả `slow` và `fast` đi vào chu trình, xét khoảng cách giữa vị trí của hai con trỏ **theo modulo \(\lambda\)**:

- Mỗi lượt `slow` tăng một bước.
- Mỗi lượt `fast` tăng hai bước.
- Vì vậy khoảng cách tương đối tăng một bước modulo \(\lambda\) ở mỗi lượt.

Sau nhiều nhất \(\lambda\) lượt kể từ khi cả hai nằm trên vòng, khoảng cách tương đối sẽ bằng 0, tức **hai con trỏ gặp nhau**. Nếu danh sách tuyến tính có n nút, `fast` tới null sau O(n) bước.

Không có nguy cơ bỏ lỡ điểm gặp chỉ vì `fast` “nhảy qua” `slow`: chuyển động trên các vị trí nút rời rạc của một vòng hữu hạn và sự thay đổi khoảng cách modulo \(\lambda\) buộc chúng trùng tại một vị trí.

### 5.3. Độ phức tạp

Với \(\mu\) nút trước vòng và \(\lambda\) nút trên vòng:

- Floyd phát hiện chu trình trong **O(\(\mu+\lambda\))** bước, hay **O(n)** khi n là số nút khác nhau reachable.
- Chỉ giữ một số tham chiếu `slow`, `fast`, nên bộ nhớ phụ **O(1)**.
- Nó cho biết có chu trình và một **nút gặp nhau**, nhưng nút gặp nhau **không nhất thiết là nút đầu vòng** khi có tiền tố.

Lợi thế O(1) bộ nhớ không làm thuật toán tự xác nhận “chu trình hợp lệ”: phần xác minh hợp đồng cấu trúc vẫn cần thực hiện.

## 6. Tìm nút vào chu trình và độ dài vòng

### 6.1. Nút gặp nhau có thể khác nút vào

Với danh sách:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> [D] -> [E]
               ^             |
               |_____________|

μ = 2, λ = 3
Nút vào = C
~~~

Floyd có thể gặp tại một nút trong `C, D, E`. Để tìm **đúng nút vào**, sau khi hai con trỏ gặp nhau:

1. Đặt một con trỏ tại `head`, con trỏ còn lại tại **nút gặp**.
2. Cho cả hai đi **một bước mỗi lượt**.
3. Nơi hai con trỏ gặp lại chính là **nút vào chu trình**.

### 6.2. Lấy cả ba thông tin một cách có giới hạn

Ví dụ sau chứa một thuật toán hoàn chỉnh; kết quả là `(entry, prefix_length, cycle_length)`, hoặc `None` khi danh sách không có chu trình:

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: int
    next: "Node | None" = None


def cycle_details(head):
    slow = head
    fast = head

    # Bước 1: tìm điểm gặp trong vòng.
    while fast is not None and fast.next is not None:
        slow = slow.next
        fast = fast.next.next

        if slow is fast:
            break
    else:
        return None

    # Bước 2: hai con trỏ cùng tốc độ để tìm entry.
    left = head
    right = slow
    prefix_length = 0

    while left is not right:
        left = left.next
        right = right.next
        prefix_length += 1

    entry = left

    # Bước 3: đi trọn một vòng để đo độ dài λ.
    cycle_length = 1
    current = entry.next

    while current is not entry:
        cycle_length += 1
        current = current.next

    return entry, prefix_length, cycle_length


a = Node(10)
b = Node(20)
c = Node(30)
d = Node(40)
e = Node(50)

a.next = b
b.next = c
c.next = d
d.next = e

assert cycle_details(a) is None

e.next = c
entry, mu, lam = cycle_details(a)
assert entry is c
assert (mu, lam) == (2, 3)

# Danh sách vòng hoàn chỉnh, head nằm trên vòng.
e.next = a
entry, mu, lam = cycle_details(a)
assert entry is a
assert (mu, lam) == (0, 5)

# Một nút tự trỏ về chính nó: vòng dài 1.
one = Node(1)
one.next = one
entry, mu, lam = cycle_details(one)
assert entry is one and (mu, lam) == (0, 1)
~~~

**Chứng minh ngắn cho bước 2:** gọi t là số bước mà `slow` đã đi khi gặp `fast`. Khi ấy `fast` đã đi 2t bước; độ lệch là t và phải là bội số của \(\lambda\). Vị trí gặp của slow trên vòng có độ lệch \((t-\mu)\bmod\lambda\) so với entry. Sau khi con trỏ từ head đi \(\mu\) bước và con trỏ từ điểm gặp cũng đi \(\mu\) bước, con trỏ thứ hai ở vị trí \((t-\mu+\mu)\bmod\lambda = t\bmod\lambda=0\): cả hai cùng ở entry.

Bước đếm độ dài đi từ `entry.next` và dừng khi **về lại cùng entry**, nên không lặp vô hạn khi dữ liệu đã được xác định có chu trình. Tổng ba bước vẫn **O(\(\mu+\lambda\)) thời gian, O(1) bộ nhớ phụ**.

## 7. Kiểm chứng danh sách tuyến tính và vòng đơn

Phát hiện **có chu trình** chỉ là bước đầu. Để đánh giá đúng/sai cần biết danh sách được thiết kế như thế nào và số lượng nút logic mong đợi.

### 7.1. Danh sách tuyến tính

Một danh sách liên kết đơn tuyến tính hợp lệ cần:

- Rỗng: `head is None`, thường `size == 0`.
- Không rỗng: đường `next` từ head đi qua từng nút một lần và **kết thúc tại None**.
- Nếu lưu `tail`, `tail.next is None` và `tail` phải là nút reachable cuối cùng.
- Nếu lưu `size`, giá trị ấy phải bằng số nút khác nhau reachable từ head.

Nếu `cycle_details(head)` trả kết quả khác None, đó **là lỗi cấu trúc** đối với danh sách tuyến tính, bất kể vòng có bắt đầu tại head hay không. Sau khi chắc chắn không có chu trình, có thể đếm và xác minh tail theo cách duyệt tới null. Nhưng chỉ thấy không có vòng **chưa đủ** để chứng minh size hay tail đúng.

### 7.2. Danh sách vòng đơn không sentinel

Với thiết kế **danh sách vòng đơn có head và size**, hợp đồng thường là:

1. Rỗng: `head is None`, `size == 0` (nếu có `tail` thì `tail is None`).
2. Không rỗng: các liên kết `next` từ head tạo **một vòng chứa đúng size nút khác nhau**.
3. Sau đúng size bước `next` kể từ head, con trỏ trở lại **head**; không được gặp lại head sớm hơn.
4. Nếu lưu `tail`, `tail.next is head`, và tail chính là nút đứng trước head trên vòng.
5. Không nút nào trên đường `next` hợp lệ bị null; mọi nút phải còn tồn tại.

Với `cycle_details`, cần có `entry is head`, `prefix_length == 0` và `cycle_length == size`. Đây là bộ kiểm tra mạnh đối với **các nút reachable từ head**; nếu còn các nút bị tách khỏi vòng nhưng vẫn được nơi khác xem là phần tử của danh sách, phải kiểm thêm tập sở hữu/đăng ký nút để phát hiện chúng.

~~~python
# Sử dụng Node và cycle_details ở mục 6.

def is_valid_simple_ring(head, expected_size):
    if expected_size < 0:
        return False

    if expected_size == 0:
        return head is None

    if head is None:
        return False

    details = cycle_details(head)
    if details is None:
        return False

    entry, prefix_length, cycle_length = details
    return (
        entry is head
        and prefix_length == 0
        and cycle_length == expected_size
    )


a = Node(1)
b = Node(2)
c = Node(3)

a.next = b
b.next = c
c.next = a

assert is_valid_simple_ring(a, 3)
assert not is_valid_simple_ring(a, 2)

# Liên kết sai: vòng quay về B, không về head A.
c.next = b
assert not is_valid_simple_ring(a, 3)

# Rỗng và một nút vòng hợp lệ.
assert is_valid_simple_ring(None, 0)
single = Node(9)
single.next = single
assert is_valid_simple_ring(single, 1)
~~~

Cần chú ý: mã kiểm tra trên giả định các `next` **là tham chiếu Python hợp lệ hoặc None**. Nó không phân tích được vùng nhớ đã giải phóng của một chương trình C/C++; xem mục 10.

### 7.3. Duyệt vòng đơn phải có quy tắc dừng

Không dùng:

~~~python
# Sai với danh sách vòng: không bao giờ thấy None khi cấu trúc hợp lệ.
current = head
while current is not None:
    print(current.value)
    current = current.next
~~~

Với danh sách vòng **đã xác minh hợp lệ** và có `size`, có thể duyệt đúng số phần tử:

~~~python
# Sử dụng is_valid_simple_ring từ mục trên.

def ring_values(head, size):
    if not is_valid_simple_ring(head, size):
        raise ValueError("Liên kết không thỏa bất biến vòng đơn")

    result = []
    current = head

    for _ in range(size):
        result.append(current.value)
        current = current.next

    return result


a.next = b
b.next = c
c.next = a
assert ring_values(a, 3) == [1, 2, 3]
~~~

Nếu biết chắc head nằm trên vòng và danh sách không rỗng, `do...while` theo kiểu `current = current.next` rồi dừng khi trở lại head cũng là một cách hợp lý. Nhưng **nếu danh sách lỗi với điểm vào nằm giữa**, vòng lặp “đến khi quay lại head” sẽ không bao giờ dừng. Một bộ giới hạn số bước hoặc xác minh bất biến trước khi duyệt giúp tránh treo khi kiểm tra dữ liệu đáng ngờ.

## 8. Danh sách liên kết đôi: vòng next chưa chứng minh liên kết đúng

Một nút danh sách liên kết đôi thường có cả `next` và `prev`:

~~~text
A <-> B <-> C
~~~

Trong danh sách tuyến tính đôi, `A.prev == None` và `C.next == None`. Trong danh sách vòng đôi:

~~~text
head = A
A.next = B, B.next = C, C.next = A
A.prev = C, B.prev = A, C.prev = B
~~~

Ngoài việc đi theo `next` rồi quay về head, cần giữ:

\[
x.next.prev \equiv x,\quad x.prev.next \equiv x
\]

với mỗi nút x trong vòng, trong đó \(\equiv\) nghĩa là **cùng một đối tượng nút**, không phải cùng giá trị.

### 8.1. Kiểm chứng vòng đôi có số nút đã biết

Ví dụ dưới đây dùng `expected_size` để dừng sau số bước hữu hạn và kiểm tra cả hai chiều:

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class DNode:
    value: int
    next: "DNode | None" = None
    prev: "DNode | None" = None


def valid_doubly_ring(head, expected_size):
    if expected_size < 0:
        return False

    if expected_size == 0:
        return head is None

    if head is None:
        return False

    current = head

    for i in range(expected_size):
        if current is None:
            return False
        if current.next is None or current.prev is None:
            return False

        if current.next.prev is not current:
            return False
        if current.prev.next is not current:
            return False

        current = current.next

        # Quay về head sớm hơn size là sai.
        if current is head and i < expected_size - 1:
            return False

    return current is head


a = DNode(1)
b = DNode(2)
c = DNode(3)

a.next, a.prev = b, c
b.next, b.prev = c, a
c.next, c.prev = a, b

assert valid_doubly_ring(a, 3)

# Phá liên kết ngược trong khi next vẫn tạo vòng đúng.
c.prev = a
assert not valid_doubly_ring(a, 3)
~~~

Chỉ chạy Floyd theo `next` đối với ví dụ sai ở cuối sẽ vẫn phát hiện vòng, nhưng **không báo được lỗi `prev`**. Với danh sách đôi, kiểm chứng đúng phải xét đồng thời cả hai quan hệ.

Một chi tiết dễ nhầm: theo `A.next = B` rồi `B.prev = A` khiến ta “quay về A” bằng hai thao tác, nhưng đó **không** phải chu trình theo **một quan hệ `next` duy nhất**. Khi áp Floyd, chỉ chạy theo hướng `next` hoặc một liên kết đã xác định rõ.

### 8.2. Biến thể sentinel

Một số cài đặt danh sách đôi vòng dùng **nút canh (sentinel)** không chứa dữ liệu nghiệp vụ. Khi danh sách rỗng:

~~~text
sentinel.next = sentinel
sentinel.prev = sentinel
size = 0
~~~

Khi có hai phần tử:

~~~text
sentinel <-> A <-> B <-> sentinel
size = 2  (không tính sentinel)
~~~

Thuật toán Floyd theo `next` sẽ thấy một chu trình ngay cả khi danh sách sentinel rỗng; đó là **hành vi đúng theo thiết kế**. Kiểm chứng phải dùng hợp đồng riêng: sentinel luôn hiện diện, số nút dữ liệu đi từ `sentinel.next` tới khi quay lại sentinel phải bằng size và `next/prev` phải đối xứng. **Không** dùng trực tiếp `is_valid_simple_ring(None, 0)` của danh sách vòng không sentinel cho cấu trúc này.

## 9. Các trường hợp biên cần nghĩ tới

| Trường hợp | Kết quả mong đợi từ Floyd | Đánh giá đúng/sai phụ thuộc vào |
| --- | --- | --- |
| `head = None` | Không có chu trình | Danh sách tuyến tính/vòng không sentinel rỗng là hợp lệ |
| Một nút, `next = None` | Không có chu trình | Tuyến tính một nút hợp lệ; vòng một nút không hợp lệ |
| Một nút, `next = self` | Có chu trình dài 1 | Vòng một nút hợp lệ; tuyến tính một nút là lỗi |
| Hai nút A → B → null | Không có chu trình | Tuyến tính hợp lệ nếu size/tail đúng |
| Hai nút A → B → A | Có chu trình dài 2, entry A | Vòng hợp lệ nếu size = 2, tail B và các bất biến khác đúng |
| A → B → C → B | Có vòng, entry B, \(\mu=1\) | Lỗi nếu hợp đồng cần một vòng xuất phát và quay về A |
| A → B → C → A nhưng size ghi 4 | Có vòng dài 3, entry A | Lỗi metadata size, dù cấu trúc vòng next khép kín |
| Hai nút khác nhau cùng `value` | Chưa chắc có chu trình | Phải so sánh **danh tính nút**, không so sánh nội dung |
| Vòng next hợp lệ nhưng prev sai | Có chu trình theo next | Sai trong danh sách vòng đôi |
| Nút detached không reachable từ head | Thuật toán từ head không thấy | Cần hệ thống sở hữu/đăng ký nút để kiểm tra toàn diện |

Một trường hợp thực tế khác là **nút tự trỏ do lỗi thao tác chèn**. Ví dụ, nếu trong danh sách tuyến tính một đoạn mã vô tình viết `new.next = new`, Floyd phát hiện một vòng dài 1 khi đường từ head dẫn đến new. Nhưng nếu đây là vòng đơn với đúng một phần tử, `node.next = node` lại chính là bất biến đúng.

## 10. Tránh lỗi khi duyệt, chèn, xóa và thao tác bộ nhớ

### 10.1. Chèn phần tử vào vòng đơn

Một danh sách vòng đơn thường lưu `head`, `tail`, `size`. Khi chưa rỗng, để thêm nút mới vào cuối:

~~~text
Trước:
head=A                 tail=C
  |                      |
  v                      v
[A] -> [B] -> [C] -----+
 ^                     |
 +---------------------+

Thêm D vào cuối:
new.next  = head
tail.next = new
tail      = new
size      = size + 1
~~~

Nếu rỗng, nút mới phải tự trỏ tới nó:

~~~text
new.next = new
head = new
tail = new
size = 1
~~~

Nếu quên `tail.next = new` hoặc đặt nhầm `new.next`, cấu trúc có thể bị tách nút, mất vòng hoặc tạo vòng vào giữa. Những thao tác cần giữ **cùng lúc** bất biến về head, tail, size và `tail.next is head`.

### 10.2. Xóa nút đầu trong vòng đơn

Xử lý riêng hai tình huống:

- **Một phần tử:** đặt `head = tail = None`, `size = 0`; không để một tham chiếu bên ngoài tiếp tục hiểu nút đã xóa vẫn thuộc danh sách.
- **Từ hai phần tử:** chuyển `head = head.next`, cập nhật `tail.next = head`, giảm size; nếu quên sửa `tail.next`, vòng có thể vẫn quay về nút đầu cũ không còn là head.

Với danh sách vòng đôi còn phải sửa `prev` của các nút kề, đặc biệt ở ranh giới head/tail. Khi một cấu trúc hỗ trợ giao dịch hoặc nhiều luồng thao tác, điều kiện bất biến cần được bảo vệ tại các thời điểm quan sát hợp lệ; cập nhật nhiều liên kết thiếu đồng bộ có thể làm một luồng khác đọc thấy trạng thái dở dang.

### 10.3. Con trỏ treo và vùng nhớ hỏng không được Floyd “sửa”

Trong C/C++, con trỏ của một danh sách có thể trỏ tới vùng đã `free`, giá trị chưa khởi tạo hoặc địa chỉ ngoài phạm vi. **Thuật toán Floyd giả định việc theo `next` là hợp lệ.** Nó không thể an toàn giải tham chiếu một con trỏ treo để rồi trả kết quả “không có chu trình”.

Ví dụ lỗi cần tránh:

~~~c
/* Ví dụ sai để phân tích: KHÔNG chạy. */
struct Node {
    int value;
    struct Node *next;
};

void broken(struct Node *head) {
    struct Node *current = head;
    while (current != NULL) {
        current = current->next; /* Có thể treo nếu có vòng. */
    }
}
~~~

Với danh sách vòng hợp lệ, vòng `while` trên **không** dừng. Với danh sách có `next` trỏ tới vùng đã giải phóng, phép `current->next` có thể gây **undefined behavior**, chưa cần xét có vòng hay không.

Các biện pháp thực tế gồm: quy định chủ sở hữu/tuổi thọ nút rõ ràng, khởi tạo `next` đúng, không truy cập sau giải phóng, kiểm soát thao tác xóa, dùng container an toàn/RAII trong C++ khi phù hợp và sử dụng công cụ kiểm tra bộ nhớ khi gỡ lỗi. Việc kiểm tra `pointer != NULL` chỉ ngăn một trường hợp lỗi; **không chứng minh** con trỏ còn hợp lệ.

### 10.4. Không vừa duyệt vô hạn vừa “đếm để xem có bao nhiêu”

Sai lầm thường gặp là muốn tính size rồi viết `while current is not None: count += 1`. Nếu có vòng, cách đếm này không kết thúc.

Chọn một trong những chiến lược có điều kiện dừng rõ:

1. **Dùng hash set** để dừng trước khi lặp lại nút, đồng thời biết số nút khác nhau đã gặp.
2. **Dùng Floyd** để xác định trước có vòng và đo \(\mu+\lambda\).
3. **Nếu đã biết chắc cấu trúc vòng hợp lệ**, đi đúng `size` bước.
4. **Khi đang chẩn đoán dữ liệu khả nghi**, áp giới hạn số bước hoặc kiểm tra shape trước khi hiển thị.

Giới hạn số bước chỉ ngăn chương trình treo; nếu dừng vì vượt ngưỡng, không được kết luận “không có chu trình” nếu chưa hoàn thành phép kiểm chứng.

## 11. Độ phức tạp và đánh đổi phương pháp

Gọi n là số nút khác nhau reachable từ head; nếu có chu trình thì n = \(\mu+\lambda\).

| Phương pháp | Mục đích | Thời gian | Bộ nhớ phụ | Ghi chú |
| --- | --- | --- | --- | --- |
| Duyệt đến null | Duyệt danh sách tuyến tính đã biết hợp lệ | **O(n)** | **O(1)** | Có thể không dừng nếu tồn tại vòng |
| Hash set các **nút** đã thăm | Phát hiện vòng và nút vào | **O(n) kỳ vọng** | **O(n)** | Dễ giải thích/debug, dùng thêm bộ nhớ |
| Floyd slow/fast | Phát hiện vòng | **O(n)** | **O(1)** | Trả nút gặp nhau, không nhất thiết entry |
| Floyd + đặt lại con trỏ | Tìm nút vào | **O(n)** tổng | **O(1)** | Bắt đầu cả hai từ head và điểm gặp, mỗi bước 1 |
| Đi một vòng từ entry | Đo độ dài \(\lambda\) | **O(\(\lambda\))** | **O(1)** | Chỉ dùng sau khi đã xác định có vòng |
| Kiểm chứng vòng đơn theo size | Xác minh entry=head, \(\lambda=size\) | **O(n)** | **O(1)** | Chưa kiểm được nút detached ngoài tập reachable |
| Kiểm chứng vòng đôi theo size | Xác minh next/prev và trở về head | **O(size)** | **O(1)** | Phải kiểm tra tính đối xứng liên kết |

**Floyd không tìm đường ngắn nhất** hay giải bài toán duyệt đồ thị có nhiều nhánh. Đó là thuật toán dành cho một quan hệ kế tiếp xác định, nơi mỗi trạng thái/nút có **một** `next` (hoặc hàm chuyển trạng thái duy nhất). Đồ thị có nhiều cạnh mỗi đỉnh cần thuật toán duyệt phù hợp như DFS/BFS với trạng thái đã thăm; nhận thấy đồ thị có chu trình không thể suy ra điều tương tự danh sách liên kết tuyến tính.

## 12. Quy trình chẩn đoán khi nghi ngờ lỗi liên kết

Giả sử ứng dụng duyệt danh sách hồ sơ nhân sự thì bị treo, hoặc bộ thống kê size báo số phần tử không khớp. Quy trình có thể gồm:

1. **Xác định hợp đồng:** đây là danh sách tuyến tính, vòng đơn, vòng đôi, hay vòng có sentinel? Có lưu head, tail, size không?
2. **Tạm ngừng thao tác thay đổi** trên cấu trúc khi có thể, để hình dạng liên kết không bị một luồng khác sửa giữa lúc kiểm tra.
3. **Kiểm tra khả năng truy cập an toàn:** trong ngôn ngữ quản lý con trỏ thủ công, xác minh vòng đời và vùng nhớ trước khi thực hiện phép duyệt; dùng công cụ kiểm tra bộ nhớ khi nghi ngờ con trỏ treo.
4. **Phát hiện chu trình:** dùng Floyd khi cần bộ nhớ O(1), hoặc hash set khi cần log từng nút đã gặp.
5. **Tìm điểm vào và độ dài:** nếu có chu trình, xác định \(\mu\), \(\lambda\), entry.
6. **Đối chiếu hợp đồng:** tuyến tính yêu cầu không vòng; vòng đơn thường yêu cầu entry=head và \(\lambda=size\); vòng đôi cần thêm quy tắc `next/prev`; sentinel cần quy ước riêng.
7. **Kiểm tra metadata và nút ngoài đường duyệt:** đối chiếu tail, size, danh sách chủ sở hữu; có thể có nút bị rơi khỏi đường next.
8. **Sửa thao tác gây lỗi:** xem các nhánh chèn/xóa đầu, cuối, nút duy nhất và chuyển từ rỗng sang không rỗng. Sau đó kiểm tra lại bất biến.
9. **Ghi nhận trường hợp biên:** danh sách rỗng, một nút, hai nút, vòng đúng, vòng vào giữa, giá trị trùng, liên kết ngược sai, dữ liệu bị sửa đồng thời.

Các bước 4–6 chỉ phát hiện và phân loại **hình dạng liên kết**, không tự xác định nguyên nhân cấp phát sai hay đồng bộ sai. Khi tìm được entry bất thường, hãy xem thao tác nào cuối cùng ghi vào `next` của nút đứng trước entry để thu hẹp phạm vi điều tra.

## 13. Các nhầm lẫn thường gặp

**Nhầm 1 — “Tìm được chu trình tức danh sách đã lỗi.”** Sai với danh sách vòng đơn, vòng đôi hoặc sentinel; phải xét hợp đồng cấu trúc.

**Nhầm 2 — “Hai nút có cùng value là vòng.”** Chu trình được xác định bằng **nút lặp lại qua next**, không phải giá trị dữ liệu trùng.

**Nhầm 3 — “Floyd chỉ dùng được khi biết trước size.”** Floyd không cần size, chỉ cần đi theo `next` hợp lệ; O(1) bộ nhớ phụ.

**Nhầm 4 — “Nút slow gặp fast chính là nút vào vòng.”** Nút gặp có thể ở bất kỳ vị trí nào trên vòng. Muốn lấy entry, cần bước đặt lại con trỏ như mục 6.

**Nhầm 5 — “Có vòng và số nút đúng thì chắc là vòng hợp lệ.”** Nếu vòng bắt đầu ở nút giữa, head nằm ngoài vòng; với vòng đơn thông thường đó là lỗi. Với vòng đôi còn phải xét prev và tail.

**Nhầm 6 — “Duyệt bằng while current != null an toàn cho mọi linked list.”** Cách duyệt chỉ bảo đảm kết thúc khi danh sách thực sự tuyến tính và không có lỗi liên kết.

**Nhầm 7 — “Doubly linked list có next rồi prev quay lại nên luôn có cycle.”** Floyd cần một hướng `next` cố định; bước lùi bằng `prev` không được tính như một cạnh next.

**Nhầm 8 — “Hash set lưu value là đủ.”** Hai nút khác nhau có thể có cùng value; phải lưu danh tính nút.

**Nhầm 9 — “Floyd bảo vệ chương trình khỏi con trỏ treo.”** Floyd có thể giải tham chiếu con trỏ không hợp lệ trong C/C++; nó không phải công cụ kiểm chứng an toàn bộ nhớ.

**Nhầm 10 — “Kiểm tra từ head chắc chắn thấy mọi nút đã cấp phát.”** Các nút detached không reachable sẽ không xuất hiện trong đường duyệt; cần thêm thông tin sở hữu hay registry.

## 14. Bài tập vận dụng có hướng dẫn

### Bài 1 — Chu trình hay giá trị lặp?

Cho `A(value=2) -> B(value=5) -> C(value=2) -> None`. Hai nút A, C có cùng value. Danh sách có chu trình không?

**Đáp án:** Không. A và C là hai đối tượng khác nhau; đường next kết thúc tại None. So sánh value để phát hiện vòng sẽ cho kết quả sai.

### Bài 2 — Tính μ và λ

Cho `A -> B -> C -> D -> E -> F -> C`. Xác định entry, \(\mu\), \(\lambda\) và số nút khác nhau reachable.

**Đáp án:** entry C; trước vòng có A và B nên \(\mu=2\); vòng C–D–E–F có bốn nút nên \(\lambda=4\); tổng n=6.

### Bài 3 — Danh sách vòng bị lỗi head

Một cấu trúc yêu cầu vòng đơn có `head=A`, `size=4`. Thực tế `A -> B -> C -> D -> B`. Floyd thấy chu trình. Có nên chấp nhận không?

**Đáp án:** Không. Entry là B, \(\mu=1\), \(\lambda=3\). A không nằm trên vòng, nên sau bất kỳ số bước dương nào cũng không thể trở lại A; vi phạm hợp đồng vòng đơn có head trên vòng.

### Bài 4 — Một nút có vòng

Một nút `X.next = X`. Trường hợp nào đúng, trường hợp nào sai?

**Đáp án:** Đúng với danh sách vòng đơn một nút, `head=tail=X`, `size=1`. Sai với danh sách tuyến tính một nút, nơi `X.next` phải là None.

### Bài 5 — Bẫy liên kết đôi

Cho A, B, C có `next`: A→B→C→A. Nhưng `C.prev=A` trong khi đúng phải là B. Floyd có tìm thấy chu trình không? Cấu trúc vòng đôi có hợp lệ không?

**Đáp án:** Floyd theo next vẫn tìm thấy vòng dài 3. Nhưng `C.prev` không đối xứng với `B.next=C`, nên **không hợp lệ** theo hợp đồng vòng đôi.

### Bài 6 — Tại sao dùng is?

Trong Python, lớp `Node` cài `__eq__` so sánh hai nút chỉ dựa vào `value`. Vì sao `slow == fast` có thể báo sai khi danh sách không có vòng?

**Đáp án:** Hai con trỏ có thể nằm ở **hai nút khác nhau cùng giá trị**, nên so sánh nội dung trả `True`. Cần `slow is fast` để xác định cùng đối tượng, hoặc so sánh địa chỉ nút trong C/C++.

### Bài 7 — So sánh bộ nhớ

Bạn phải kiểm tra một danh sách đơn với hàng triệu nút, bộ nhớ phụ rất hạn chế. Chọn hash set hay Floyd? Nếu cần log lại toàn bộ nút đã gặp, lựa chọn thay đổi ra sao?

**Gợi ý:** Floyd dùng O(1) bộ nhớ phụ, phù hợp chỉ để phát hiện/đo vòng. Hash set cần O(n) bộ nhớ nhưng thuận tiện để lưu các nút đã gặp phục vụ debug.

### Bài 8 — Duyệt an toàn khi có size

Danh sách vòng hợp lệ có `size=5`. Vì sao duyệt đúng năm bước có thể an toàn về mặt kết thúc, nhưng chỉ “tin vào size=5” chưa đủ khi đang nghi dữ liệu bị lỗi?

**Đáp án:** `for _ in range(5)` tự dừng sau số lượt hữu hạn, nhưng nếu liên kết lỗi nó có thể thăm lặp một nút, bỏ sót nút khác hoặc gặp None sớm. Cần xác minh entry=head, độ dài vòng đúng 5 và các bất biến phù hợp.

## 15. Tổng kết

**Phát hiện chu trình** và **đánh giá chu trình hợp lệ** là hai bài toán liên quan nhưng khác nhau:

- **Hash set** lưu danh tính các nút đã thăm để phát hiện gặp lại nút: **O(n) thời gian kỳ vọng, O(n) bộ nhớ phụ**.
- **Floyd** dùng slow/fast để phát hiện vòng trong **O(n) thời gian, O(1) bộ nhớ phụ**. Sau điểm gặp có thể tìm entry và độ dài \(\lambda\) mà không cần cấp thêm cấu trúc phụ.
- **Danh sách tuyến tính** phải kết thúc ở null: mọi chu trình reachable từ head đều là lỗi theo hợp đồng này.
- **Danh sách vòng đơn** yêu cầu quay lại đúng head sau đúng size nút, không tạo một tiền tố dẫn vào vòng ở giữa.
- **Danh sách vòng đôi** còn cần kiểm chứng **next/prev đối xứng**; cấu trúc có sentinel có quy ước riêng và có thể chứa vòng ngay cả khi rỗng.

Một chương trình đúng phải bảo vệ cả **bất biến liên kết**, **vòng đời nút** và **quy tắc kết thúc khi duyệt**. Hãy xác định cấu trúc mong đợi trước, chọn thuật toán phát hiện thích hợp, rồi đối chiếu điểm vào, độ dài và các liên kết với hợp đồng thiết kế. Đây là cách phân biệt một chu trình phục vụ mục đích của cấu trúc dữ liệu với một lỗi liên kết gây mất tính đúng đắn.
