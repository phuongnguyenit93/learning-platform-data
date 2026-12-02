# Ghép, tách và chuyển đoạn nút giữa các danh sách

Giả sử một hệ thống quản lý các tác vụ đang chờ xử lý. Khi chuyển một nhóm tác vụ từ hàng đợi A sang hàng đợi B, ta có nhất thiết phải tạo bản sao từng tác vụ, rồi xóa bản cũ không? Nếu danh sách được lưu bằng các **nút liên kết**, nhiều trường hợp chỉ cần đổi một số liên kết là có thể chuyển nguyên cả đoạn nút sang vị trí khác. Các đối tượng trong nút không cần bị sao chép hoặc tạo lại.

Bài học thuộc chương **Danh sách liên kết** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; rèn tư duy về bất biến, thao tác và chi phí thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với bài toán. Trong bài này, chúng ta tập trung vào ba nhóm thao tác trên danh sách liên kết: **ghép danh sách**, **tách danh sách** và **chuyển một đoạn nút** (*splice*).

Sau bài học, bạn có thể:

- Phân biệt ghép bằng **nối lại các nút cũ** với ghép bằng **sao chép giá trị**.
- Thiết kế thao tác ghép và tách cho danh sách liên kết đơn có `head`, `tail` và `size`.
- Mô tả cách di chuyển đoạn nút liên tiếp giữa hai danh sách, hoặc đến một vị trí khác trong cùng danh sách.
- Duy trì bất biến về liên kết, nút đầu/cuối, số phần tử, vòng đời và quyền sở hữu nút.
- Phân tích khi nào thao tác chỉ cần `O(1)` phép nối con trỏ, và khi nào việc tìm ranh giới hoặc đếm nút khiến tổng thời gian là `O(k)` hay `O(n)`.
- Sử dụng đúng ngữ nghĩa `std::list::splice` trong C++ và nhận diện các trường hợp nguy hiểm như đoạn chồng lấn hoặc tham chiếu vào nút đã xóa.

## 1. Vì sao danh sách liên kết thích hợp để nối và chuyển nút?

Trong **danh sách liên kết đơn** (*singly linked list*), mỗi nút chứa một giá trị và liên kết `next` đến nút kế tiếp:

```text
head
 ↓
[A | next] -> [B | next] -> [C | null]
                             ↑
                            tail
```

Các nút không cần nằm liền nhau trong bộ nhớ. Vì vậy, để nối thêm một chuỗi nút sau `C`, ta có thể sửa `C.next` thay vì di chuyển toàn bộ phần tử như khi chèn ở giữa một mảng.

Trong **danh sách liên kết đôi** (*doubly linked list*), mỗi nút có cả `prev` và `next`:

```text
head                              tail
 ↓                                 ↓
[A] <-> [B] <-> [C] <-> [D]
```

Nhờ hai chiều liên kết, nếu đã có tham chiếu đến nút biên, ta có thể tháo hoặc lắp một đoạn bằng một số phép gán con trỏ hằng số. Nhưng cần nhớ: **tìm đến vị trí thứ `i` trong danh sách liên kết thông thường vẫn tốn `O(i)` bước duyệt**.

Hai cách thực hiện một thao tác tưởng như giống nhau:

| Cách thực hiện | Bản chất | Hậu quả |
| --- | --- | --- |
| **Sao chép phần tử** | Tạo nút mới ở đích, chép giá trị từ nguồn | Có thêm cấp phát và sao chép; nút nguồn vẫn tồn tại cho đến khi được xóa |
| **Chuyển nút** (*node transfer/splice*) | Tháo các liên kết cũ rồi nối chính những nút đó vào đích | Không cấp phát nút cho từng phần tử; **danh tính nút** được giữ trong phạm vi hợp đồng |

Ví dụ, nếu `B` đang là nút chứa một tác vụ có trạng thái nội bộ, chuyển chính nút `B` giúp tránh tạo bản sao của tác vụ. Tuy nhiên điều này cũng đòi hỏi quản lý chặt **quyền sở hữu**, **vị trí** và **vòng đời** của nút.

## 2. Đặc tả trạng thái và bất biến trước khi thao tác

Để phân tích nhất quán, trước tiên xét danh sách liên kết đơn **không có chu trình**, có ba trường:

- `head`: nút đầu hoặc `None` khi rỗng.
- `tail`: nút cuối hoặc `None` khi rỗng.
- `size`: số nút hiện có.

Các bất biến phải đúng ở mọi thời điểm quan sát công khai sau khi thao tác hoàn tất:

1. `size >= 0` và `size == 0` khi và chỉ khi `head is None` và `tail is None`.
2. Nếu không rỗng, đi theo `next` từ `head` sẽ gặp **đúng `size` nút phân biệt**, rồi đến `None`.
3. Nếu không rỗng, `tail` là nút cuối đi được từ `head` và `tail.next is None`.
4. Với hai danh sách sở hữu nút độc lập, **một nút không được đồng thời thuộc cả hai**. Chuyển nút phải đồng thời loại nút khỏi nguồn và thêm nút vào đích.
5. Nếu thao tác hứa giữ nguyên thứ tự tương đối của đoạn chuyển, liên kết trong đoạn không được đảo chiều hoặc thay thứ tự.

Đối với danh sách liên kết đôi, cần bổ sung:

- Với hai nút kề nhau `x` và `y`: nếu `x.next is y` thì `y.prev is x`.
- Liên kết ở hai đầu phải nhất quán với quy ước `head/tail` hoặc với **nút canh gác** (*sentinel*).

Ví dụ danh sách đôi dùng sentinel ở hai đầu:

```text
[HEAD] <-> [A] <-> [B] <-> [C] <-> [TAIL]
```

Hai sentinel không phải phần tử dữ liệu; danh sách rỗng có `HEAD.next = TAIL` và `TAIL.prev = HEAD`. Cách này loại bỏ nhiều nhánh kiểm tra `None` trong công thức nối con trỏ.

**Ranh giới quan trọng:** mọi sơ đồ nối nút dưới đây giả định mỗi danh sách có một chủ sở hữu hợp lệ và không có liên kết chia sẻ bất ngờ. Nếu hai danh sách đang cùng trỏ vào một đoạn nút, các phép ghép thông thường có thể tạo chu trình hoặc dẫn đến hủy một nút hai lần trong mô hình quản lý bộ nhớ thủ công.

## 3. Ghép hai danh sách: nối toàn bộ nguồn vào cuối đích

Gọi danh sách đích là `A` và danh sách nguồn là `B`. Ta định nghĩa:

`concat(A, B)`: đưa toàn bộ các nút đang thuộc `B` vào **cuối `A`**, giữ nguyên thứ tự từng danh sách; sau thao tác, `B` rỗng.

Ví dụ:

```text
Trước:
A: head -> [1] -> [2] -> [3] -> null   tail = 3, size = 3
B: head -> [4] -> [5] -> null          tail = 5, size = 2

Sau concat(A, B):
A: head -> [1] -> [2] -> [3] -> [4] -> [5] -> null
                                            tail = 5, size = 5
B: head = null, tail = null, size = 0
```

### 3.1. Công thức nối

Khi cả hai danh sách không rỗng:

```text
A.tail.next = B.head
A.tail      = B.tail
A.size      = A.size + B.size

B.head = null
B.tail = null
B.size = 0
```

Các trường hợp biên phải được xử lý riêng:

| Trạng thái đầu vào | Kết quả mong muốn |
| --- | --- |
| `B` rỗng | `A` không đổi, `B` vẫn rỗng |
| `A` rỗng, `B` không rỗng | Chuyển `head` và `tail` của `B` sang `A` |
| Cả hai rỗng | Cả hai vẫn rỗng |
| `A` và `B` chính là **cùng một đối tượng** | Với hợp đồng “chuyển nút không sao chép”, nên từ chối hoặc định nghĩa rõ là không hợp lệ |

Nếu có sẵn `tail` và `size`, số phép gán con trỏ/metadata để ghép là **`O(1)`**, không phụ thuộc số nút. Nếu danh sách đơn **không lưu `tail`**, phải đi từ `head` đến cuối `A`, tốn `O(|A|)`. Nếu thiếu thông tin `size` mà vẫn yêu cầu cập nhật kích thước chính xác, phải đếm những nút cần thiết, có thể mất `O(|B|)`.

Ghép chuyển nút khác với biểu thức tạo **danh sách mới** chứa bản sao của `A` và `B`. Bản sao có thể cần `Θ(|A|+|B|)` thời gian và bộ nhớ nút mới; một phép ghép chuyển nút có thể giữ bộ nhớ phụ `O(1)`.

## 4. Tách danh sách tại một ranh giới

Định nghĩa `split_at(L, k)`: giữ **`k` nút đầu tiên** ở `L`, trả về một danh sách mới chứa toàn bộ nút còn lại, với `0 <= k <= size`.

```text
Ban đầu:
L: [A] -> [B] -> [C] -> [D] -> [E] -> null   size = 5

split_at(L, 3):
L:      [A] -> [B] -> [C] -> null             size = 3
suffix: [D] -> [E] -> null                    size = 2
```

Để tách tại `k` trong danh sách đơn, ta cần biết nút `before` ở vị trí `k-1` (nếu `0 < k < size`). Sau đó:

```text
suffix.head = before.next
suffix.tail = L.tail
suffix.size = L.size - k

before.next = null
L.tail      = before
L.size      = k
```

`L.head` không đổi. Cả hai danh sách đều kết thúc bằng `null` và không còn chia sẻ nút.

### 4.1. Hai trường hợp biên

- **`k = 0`:** chuyển toàn bộ `head/tail/size` sang danh sách trả về; đặt `L` rỗng.
- **`k = size`:** danh sách trả về rỗng; `L` giữ nguyên.

Không được truy cập `before.next` khi `k = 0` và không được giả định nút kế tiếp tồn tại khi `k = size`.

### 4.2. Chi phí thực tế của việc tách

Nếu chỉ biết **chỉ số `k`**, phải duyệt từ `head` để tìm nút biên: `O(k)` thời gian, `O(1)` bộ nhớ phụ. Khi đã có sẵn con trỏ `before` **và biết số phần tử ở mỗi phía**, việc tháo và gán `head/tail/size` cần `O(1)` thao tác.

Điều kiện “biết số phần tử” không nên bỏ qua: nếu một API tách bằng con trỏ mà các danh sách luôn duy trì `size` chính xác, nó có thể phải duyệt để đếm số nút ở một phía. Vì vậy **`O(1)` để nối con trỏ** chưa chắc tương đương **`O(1)` cho toàn bộ lời gọi API**.

## 5. Chuyển một đoạn liên tiếp giữa hai danh sách đơn

Xét hai danh sách không có nút chung:

```text
Nguồn S: [A] -> [B] -> [C] -> [D] -> [E] -> null
Đích   T: [X] -> [Y] -> [Z] -> null
```

Ta muốn chuyển nguyên đoạn **`[B, C]`** của `S` vào sau nút `X` trong `T`. Kết quả:

```text
Nguồn S: [A] -> [D] -> [E] -> null
Đích   T: [X] -> [B] -> [C] -> [Y] -> [Z] -> null
```

Cách làm không phải sao chép `B` hoặc `C`. Giả sử đã có:

- `before_first = A`: nút ngay trước đoạn cần tách, trong nguồn.
- `first = B`, `last = C`: hai biên của đoạn cần chuyển.
- `after_last = D`: nút ngay sau đoạn.
- `dest_before = X`, `dest_after = Y`: vị trí chèn trong đích.

### 5.1. Tháo đoạn rồi lắp lại

**Bước 1 — Xác định đầy đủ các ranh giới trước khi thay liên kết.**

```text
first       = before_first.next
after_last  = last.next
dest_after  = dest_before.next
```

**Bước 2 — Tháo đoạn khỏi nguồn.**

```text
before_first.next = after_last
```

**Bước 3 — Lắp đoạn vào đích.**

```text
dest_before.next = first
last.next        = dest_after
```

Cuối cùng cập nhật `head`, `tail` và `size` nếu biên đoạn chạm vào đầu/cuối danh sách. Trong ví dụ, cả hai danh sách đều có nút đứng trước/sau đoạn, nên `head/tail` có thể giữ nguyên; còn kích thước thay đổi:

```text
S.size -= 2
T.size += 2
```

**Tại sao lưu `after_last` và `dest_after` trước?** Sau khi gán một liên kết, cấu trúc ban đầu có thể không còn đường đi để tìm vị trí biên bằng cách cũ. Việc giữ các mốc cần thiết giúp không làm thất lạc phần còn lại của danh sách.

### 5.2. Chèn ở đầu, ở cuối hoặc chuyển hết

Ví dụ vừa rồi dùng nút đứng trước đoạn và vị trí chèn. Nếu đoạn cần chuyển bắt đầu từ `head`, danh sách có thể dùng **nút giả** (*dummy head*) làm `before_first`. Nếu chèn vào đầu đích, dùng nút giả của đích làm `dest_before`. Khi không có sentinel, phải gán lại `head` trực tiếp.

Nếu đoạn chứa `tail` của nguồn, `tail` mới là nút ngay trước đoạn; nếu chuyển toàn bộ nút nguồn, cả `head` và `tail` nguồn phải trở thành `None`. Nếu chèn vào cuối đích, `tail` đích phải thành `last`.

Hợp đồng nên xử lý rõ **đoạn rỗng**: chuyển `0` nút là thao tác không đổi. Nếu không xác định trước quy tắc đó, code có thể dereference một con trỏ `first` không tồn tại.

### 5.3. Chuyển đoạn bên trong cùng một danh sách

Có thể dùng ý tưởng tương tự để di chuyển đoạn trong **một** danh sách:

```text
Ban đầu: A -> B -> C -> D -> E -> F
Chuyển [B, C] ra sau E:
Kết quả: A -> D -> E -> B -> C -> F
```

Điểm nguy hiểm là **vị trí nhận không được nằm bên trong chính đoạn đang chuyển**. Nếu `dest_before = B` hoặc `C`, những phép gán trực tiếp có thể tạo chu trình, cắt mất nút hoặc làm cấu trúc sai bất biến. Một API an toàn nên từ chối trường hợp chồng lấn, hoặc định nghĩa các trường hợp đặc biệt là không thay đổi.

Với thao tác ngay trong một danh sách, `size` tổng **không đổi**; với hai danh sách khác nhau, phải cộng/trừ đúng số nút chuyển. Nếu API kiểm tra xem vị trí đích có nằm trong đoạn hay không bằng cách duyệt đoạn, bước kiểm tra ấy có thể tốn `O(k)`.

## 6. Danh sách đôi: công thức splice bằng bốn biên

Với danh sách đôi dùng sentinel, việc tháo và lắp một đoạn dễ viết hơn vì ta biết cả nút đứng trước lẫn đứng sau qua `prev/next`.

Đặc tả thao tác:

`move_before(position, first, last_exclusive)`

chuyển mọi nút trong đoạn nửa mở `[first, last_exclusive)` vào **ngay trước `position`**, giữ nguyên thứ tự. Các giả định:

- `first` đến `last_exclusive` phải là một đoạn hợp lệ của nguồn.
- `position` là vị trí hợp lệ của danh sách đích (có thể là sentinel `TAIL`).
- Nếu chuyển trong cùng danh sách, `position` không nằm bên trong đoạn chuyển; trường hợp `position == last_exclusive` có thể được quy định là không đổi.
- Hai danh sách không chia sẻ nút ngoài thao tác chuyển và các bộ phận quản lý bộ nhớ cho phép chuyển quyền sở hữu.

Gọi `before = first.prev` và `last = last_exclusive.prev`, trong đó `last` là nút cuối **được chuyển**.

**Tháo:**

```text
before.next         = last_exclusive
last_exclusive.prev = before
```

**Lắp vào ngay trước `position`:**

```text
left = position.prev

left.next       = first
first.prev      = left
last.next       = position
position.prev   = last
```

Mô hình liên kết:

```text
Nguồn trước:  [P] <-> [B] <-> [C] <-> [Q]
                        first    last_exclusive = Q
Nguồn sau:    [P] <-> [Q]

Đích trước:   [X] <-> [Y]
Đích sau:     [X] <-> [B] <-> [C] <-> [Y]
```

Khi các mốc đã biết và không có yêu cầu duyệt để đếm hoặc kiểm tra, số phép gán con trỏ cần cho thao tác là **`O(1)`**, bất kể đoạn chứa hai hay hai triệu nút. Còn **tìm các mốc** và **cập nhật kích thước** có thể làm tổng chi phí lớn hơn, tùy thiết kế.

### 6.1. Không nhầm ranh giới nửa mở

Đoạn `[first, last_exclusive)` **có `first` nhưng không chứa `last_exclusive`**. Khi `first == last_exclusive`, đoạn rỗng; không được truy cập `last_exclusive.prev` như thể đó là nút thuộc đoạn và lắp lại theo công thức dành cho đoạn không rỗng.

Nếu một API dùng đoạn **đóng** `[first,last]`, cách tìm `after_last` và điều kiện kiểm tra sẽ khác. Phải thống nhất một quy ước trước khi cài đặt, nhất là khi chuyển mã giữa thư viện C++ và mã con trỏ tự viết.

## 7. Ví dụ Python: ghép, tách và chuyển tiền tố bằng nút cũ

Python cung cấp `list` kiểu mảng động, nên để minh họa **chuyển nút** thật sự, ta tự tạo một danh sách liên kết đơn. Mã dưới đây không sao chép hoặc cấp phát nút khi gọi `concat`, `split_at` hay `move_prefix_to_end`; chỉ `append` tạo nút mới.

```python
class Node:
    def __init__(self, value: int) -> None:
        self.value = value
        self.next: Node | None = None


class Chain:
    def __init__(self) -> None:
        self.head: Node | None = None
        self.tail: Node | None = None
        self.size = 0

    def append(self, value: int) -> None:
        node = Node(value)
        if self.tail is None:
            self.head = node
        else:
            self.tail.next = node
        self.tail = node
        self.size += 1

    def concat(self, other: "Chain") -> None:
        """Chuyển mọi nút của other vào cuối self."""
        if self is other:
            raise ValueError("Không được ghép danh sách với chính nó")
        if other.head is None:
            return

        if self.tail is None:
            self.head = other.head
        else:
            self.tail.next = other.head
        self.tail = other.tail
        self.size += other.size

        other.head = None
        other.tail = None
        other.size = 0

    def split_at(self, k: int) -> "Chain":
        """Giữ k nút đầu; trả danh sách chứa các nút còn lại."""
        if not 0 <= k <= self.size:
            raise IndexError("Vị trí tách nằm ngoài danh sách")

        suffix = Chain()
        if k == self.size:
            return suffix
        if k == 0:
            suffix.head = self.head
            suffix.tail = self.tail
            suffix.size = self.size
            self.head = self.tail = None
            self.size = 0
            return suffix

        before = self.head
        assert before is not None
        for _ in range(k - 1):
            assert before.next is not None
            before = before.next

        suffix.head = before.next
        suffix.tail = self.tail
        suffix.size = self.size - k
        before.next = None
        self.tail = before
        self.size = k
        return suffix

    def move_prefix_to_end(self, dest: "Chain", k: int) -> None:
        """Chuyển k nút đầu của self sang cuối dest."""
        if self is dest:
            raise ValueError("Ví dụ này chỉ nhận hai danh sách khác nhau")
        if not 0 <= k <= self.size:
            raise IndexError("Số nút chuyển không hợp lệ")
        if k == 0:
            return

        first = self.head
        assert first is not None
        last = first
        for _ in range(k - 1):
            assert last.next is not None
            last = last.next

        self.head = last.next
        if self.head is None:
            self.tail = None
        self.size -= k
        last.next = None

        if dest.tail is None:
            dest.head = first
        else:
            dest.tail.next = first
        dest.tail = last
        dest.size += k

    def values(self) -> list[int]:
        result: list[int] = []
        current = self.head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result


a, b = Chain(), Chain()
for value in [1, 2, 3, 4, 5]:
    a.append(value)
for value in [10, 20]:
    b.append(value)

suffix = a.split_at(3)
assert a.values() == [1, 2, 3]
assert suffix.values() == [4, 5]

suffix.move_prefix_to_end(b, 1)
assert suffix.values() == [5]
assert b.values() == [10, 20, 4]

a.concat(suffix)
assert a.values() == [1, 2, 3, 5]
assert suffix.values() == []
assert (a.size, b.size, suffix.size) == (4, 3, 0)
```

Trong ví dụ:

- `split_at(3)` tìm ranh giới bằng cách đi `3` nút đầu, nên tốn `O(3)` trong trường hợp cụ thể và `O(k)` nếu tham số là `k`; không tạo lại nút.
- `move_prefix_to_end(dest,k)` đi qua `k` nút để biết nút cuối đoạn, nên tốn `O(k)`; sau khi tìm được biên chỉ cần số phép nối con trỏ hằng số.
- `concat` là `O(1)` khi có `tail` và `size`.
- `values()` chỉ phục vụ quan sát/kiểm thử; nó tạo **danh sách Python mới**, do đó mất `O(n)` thời gian và bộ nhớ. Chi phí này không thuộc các thao tác chuyển nút.

Ví dụ trên **không hỗ trợ hai danh sách khác nhau nhưng đang chia sẻ nút từ trước**. Đó là tiền điều kiện của cấu trúc tự cài: mỗi nút có đúng một chủ sở hữu, và các thao tác tạo danh sách phải tuân theo tiền điều kiện đó.

### 7.1. Kiểm tra danh tính nút được giữ

Sau `split_at` hoặc `concat`, giá trị của các nút vẫn như cũ; quan trọng hơn, **chính đối tượng nút** cũng không bị thay. Có thể tự xác minh bằng cách giữ tham chiếu trước khi chuyển:

```python
left, right = Chain(), Chain()
for value in [7, 8, 9]:
    left.append(value)
original_first = left.head

left.move_prefix_to_end(right, 2)

assert right.head is original_first
assert right.values() == [7, 8]
assert left.values() == [9]
```

Trong hệ thống dùng nút chứa tài nguyên, việc giữ danh tính này hữu ích nhưng cũng yêu cầu chú ý vòng đời. Nếu một nút bị xóa hoặc trả lại cho bộ nhớ tái sử dụng, một tham chiếu hoặc con trỏ bên ngoài không thể tiếp tục xem nó là nút đang thuộc danh sách cũ.

## 8. Thư viện C++: chuyển đoạn bằng `std::list::splice`

`std::list<T>` là danh sách liên kết đôi và cung cấp `splice` để chuyển **nút hiện có** giữa hai danh sách. Các dạng thường gặp:

- `dest.splice(pos, source)`: chuyển **toàn bộ** `source` vào trước `pos`.
- `dest.splice(pos, source, it)`: chuyển **một nút** `it`.
- `dest.splice(pos, source, first, last)`: chuyển **đoạn nửa mở** `[first,last)`.

Ví dụ chuyển hai nút `2` và `3` từ nguồn sang cuối đích:

```cpp
#include <cassert>
#include <iterator>
#include <list>

int main() {
    std::list<int> source{1, 2, 3, 4};
    std::list<int> dest{10, 20};

    auto first = std::next(source.begin()); // Nút chứa 2
    auto last = std::next(first, 2);        // Nút chứa 4 (không chuyển)
    auto moved = first;                     // Giữ iterator tới nút 2

    dest.splice(dest.end(), source, first, last);

    assert((source == std::list<int>{1, 4}));
    assert((dest == std::list<int>{10, 20, 2, 3}));
    assert(*moved == 2); // Iterator vẫn trỏ đúng nút vừa chuyển
}
```

Iterator/reference trỏ đến các phần tử **được chuyển bằng `splice`** của `std::list` vẫn hợp lệ và từ đó tham chiếu các phần tử trong danh sách đích. Đây là lợi ích của chuyển **nút** trên container có bảo đảm ổn định địa chỉ; không được suy ra điều tương tự cho `std::vector` khi cấp phát lại.

### 8.1. Những điều kiện cần đọc trong hợp đồng `splice`

1. Với biến thể chuyển **đoạn**, các iterator `first` và `last` phải xác định đoạn hợp lệ trong nguồn; `pos` là vị trí hợp lệ trong đích.
2. Nếu chuyển đoạn **trong cùng danh sách**, `pos` không được nằm bên trong đoạn `[first,last)`; muốn giữ nguyên thứ tự, có thể chọn vị trí không làm thay đổi dãy theo đúng hợp đồng thư viện.
3. Nếu chuyển **toàn bộ** danh sách bằng dạng `splice(pos, source)`, không dùng chính danh sách đó làm cả nguồn và đích theo biến thể này.
4. Trong C++, các bộ cấp phát (*allocator*) của hai `std::list` phải đáp ứng điều kiện bằng nhau mà chuẩn yêu cầu khi splice; không được giả định chuyển nút tự do giữa những vùng sở hữu không tương thích.

**Điểm quan trọng về độ phức tạp:** theo đặc tả của `std::list`, splice toàn bộ một danh sách và splice một phần tử đều có độ phức tạp **hằng số**. Với splice một **đoạn**, nếu nguồn và đích là **cùng một danh sách** thì độ phức tạp **hằng số**; nếu là hai danh sách khác nhau thì độ phức tạp **tuyến tính theo số phần tử trong đoạn**. Điều này phù hợp với việc cần điều chỉnh metadata kích thước của hai danh sách, cho dù bản thân thao tác nối lại các liên kết nút là `O(1)`.

`std::forward_list<T>` là danh sách liên kết đơn của C++, có API `splice_after` để chuyển nút/đoạn theo vị trí **đứng trước**, thay vì `splice` theo vị trí **đứng sau** như `std::list`. Đọc sai quy ước “trước/sau” rất dễ dẫn đến lỗi lệch một nút.

## 9. Phân tích chi phí và lựa chọn biểu diễn

Giả sử `n` là số nút nguồn, `m` là số nút đích và `k` là số nút cần chuyển. Bảng dưới mô tả danh sách liên kết đơn có `head/tail/size`, không cấp phát nút mới khi chuyển:

| Phép toán | Đã có đủ nút biên và số lượng? | Chi phí khi chỉ biết đầu danh sách/chỉ số | Bộ nhớ phụ |
| --- | --- | --- | --- |
| Ghép toàn bộ `B` vào cuối `A` | `O(1)` với `tail` và `size` | `O(m)` nếu phải tìm cuối đích không lưu `tail` | `O(1)` |
| Tách tại chỉ số `k` | `O(1)` nếu biết nút đứng trước và kích thước hai phía | `O(k)` để tìm ranh giới trong danh sách đơn | `O(1)` ngoài đối tượng danh sách kết quả |
| Chuyển `k` nút đầu nguồn sang cuối đích | `O(1)` khi biết nút cuối đoạn và `k` | `O(k)` để tìm nút cuối đoạn | `O(1)` |
| Chuyển đoạn giữa nguồn sang giữa đích | `O(1)` để gán liên kết với các mốc đã biết | Có thể `O(n+m)` nếu phải duyệt để tìm hai vị trí, thêm `O(k)` nếu cần đếm đoạn | `O(1)` |
| Sao chép `k` phần tử sang nút mới | Không áp dụng tối ưu nối lại nút | `Θ(k)` thao tác sao chép/cấp phát nút trong mô hình thường gặp | `Θ(k)` bộ nhớ cho nút mới |

Giả định một lần gán/truy cập con trỏ là `O(1)` và không tính chi phí nội tại của `T` nếu không sao chép giá trị. Trong chương trình có kiểm tra quyền sở hữu từng nút, ghi log từng phần tử hoặc yêu cầu thay metadata riêng cho từng nút, thao tác chuyển đoạn có thể cần `Ω(k)` dù các liên kết chính chỉ thay đổi hằng số lần.

### 9.1. So sánh với mảng động

Nếu có hai mảng động, chuyển một đoạn phần tử ở giữa thường đòi hỏi sao chép/di chuyển các phần tử, dồn phần tử còn lại, hoặc cấp phát vùng mới. Dù có chỉ số biên trong `O(1)`, chi phí cập nhật có thể tăng theo số phần tử bị dời.

Danh sách liên kết phù hợp hơn khi thao tác chủ yếu là **chèn, xóa hoặc chuyển đoạn tại các nút biên đã biết**. Mảng động có lợi thế **truy cập ngẫu nhiên `O(1)`**, lưu trữ liên tiếp và tính cục bộ cache tốt hơn. Danh sách liên kết có thể tốn thêm bộ nhớ cho con trỏ, cấp phát nhiều nút riêng và mất `O(n)` để tìm đến vị trí bất kỳ.

Một lựa chọn tốt phụ thuộc toàn bộ tải công việc: cần chuyển đoạn thường xuyên hay tra cứu theo chỉ số? Có sẵn iterator đến các nút không? Có cần giữ địa chỉ phần tử không? Có yêu cầu truy cập đồng thời không?

### 9.2. Bảo toàn thứ tự và bất biến là phần của chi phí đúng

Khi chuyển đoạn `[B,C,D]`, yêu cầu **giữ thứ tự** nghĩa là kết quả phải chứa `B -> C -> D`, không phải `D -> C -> B`. Nếu thuật toán vô tình đổi `next` bên trong đoạn theo chiều ngược, tính đúng của danh sách đã bị phá ngay cả khi thời gian chạy là `O(1)`.

Sau mỗi thao tác, nên kiểm tra ít nhất:

- Đi từ `head` gặp đúng `size` nút rồi kết thúc.
- `tail.next` là `None` nếu danh sách không rỗng.
- Không có chu trình ngoài ý muốn và không có nút chung giữa nguồn/đích.
- Dãy phần tử ở mỗi danh sách đúng thứ tự đặc tả.
- Khi chuyển giữa hai danh sách, **tổng số nút được bảo toàn**: `size(source) + size(dest)` sau bằng trước.

## 10. Những lỗi thường gặp khi ghép, tách và splice

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ nối `tail.next` nhưng quên đổi `tail` | Lần thêm sau có thể gắn nút vào vị trí sai | Cập nhật cùng lúc `head/tail/size` |
| Không xóa `head` và `tail` của nguồn sau ghép | Hai danh sách cùng sở hữu nút, dễ tạo chu trình hoặc giải phóng lặp | Chuyển quyền sở hữu và đặt nguồn rỗng |
| Tách rồi quên gán `before.next = None` | Hai danh sách còn thông nhau | Cắt đúng liên kết tại ranh giới |
| Không xử lý tách tại `k=0` hoặc `k=size` | Truy cập nút không tồn tại hoặc sai `tail` | Chọn nhánh biên trước khi thao tác |
| Tính `O(1)` chỉ từ phép nối con trỏ | Bỏ qua `O(k)` để tìm mốc, đếm nút, kiểm tra chồng lấn | Tách chi phí tìm ranh giới, cập nhật metadata và nối |
| Chuyển đoạn vào vị trí nằm trong chính đoạn | Có thể tạo chu trình, mất nút hoặc vi phạm tiền điều kiện API | Chặn chồng lấn hoặc dùng biến thể được đặc tả |
| Chuyển từ danh sách sang chính nó bằng `concat` thường | Có thể tự nối `tail` với `head` thành chu trình | Từ chối self-concat hoặc thiết kế riêng thao tác sắp lại |
| Chèn đoạn nhưng quên nối `last.next` tới phần tiếp theo | Làm thất lạc phần đuôi danh sách đích | Lưu `dest_after` rồi nối đủ hai biên |
| Xóa nút nguồn sau khi đã chuyển nó sang đích | Đích giữ con trỏ treo | Phân biệt **chuyển sở hữu** với **sao chép** |
| Giữ iterator đến nút bị `erase` rồi sử dụng lại | Iterator/tham chiếu đến nút đã xóa mất hiệu lực | Dùng API trả iterator kế tiếp hoặc cập nhật tay nắm |
| Suy `splice` luôn `O(1)` cho mọi overload | Phân tích sai khi chuyển đoạn giữa hai `std::list` có theo dõi kích thước | Đọc bảng độ phức tạp của đúng overload |
| Cập nhật danh sách từ nhiều luồng mà không đồng bộ | Quan sát trạng thái liên kết dở dang, có thể hỏng cấu trúc | Dùng khóa hoặc cơ chế đồng bộ thích hợp cho thao tác nhiều liên kết |

**Lưu ý về cập nhật nguyên tử:** ví dụ thay nhiều con trỏ có thể đúng trong chương trình tuần tự, nhưng không tự trở thành thao tác nguyên tử trong môi trường đa luồng. Một luồng khác đọc danh sách giữa các phép gán có thể thấy trạng thái chưa hoàn chỉnh. Nếu có đọc/ghi đồng thời, phải định nghĩa rõ cơ chế đồng bộ và thời điểm quan sát hợp lệ.

## 11. Bài tập vận dụng

**Bài 1 — Ghép toàn bộ.** Cho `A: 1 -> 3 -> 5` và `B: 2 -> 4`, mỗi danh sách có `head`, `tail`, `size`. Hãy vẽ trạng thái sau `concat(A,B)` theo hợp đồng chuyển nút, nêu giá trị metadata và độ phức tạp.

**Bài 2 — Tách tại chỉ số.** Danh sách `L=[A,B,C,D,E]` được tách bằng `split_at(L,2)`. Hai danh sách sau thao tác chứa gì? Nút nào có `next = None` sau khi tách? Phân tích chi phí nếu chỉ có `head` và chỉ số `2`.

**Bài 3 — Đoạn ở giữa.** Nguồn `S=[1,2,3,4,5,6]`, đích `T=[10,20,30]`. Chuyển đoạn `[3,4,5]` sang ngay sau `10`, giữ thứ tự. Hãy viết hai dãy kết quả và cho biết phải lưu những nút biên nào.

**Bài 4 — Trường hợp nguy hiểm.** Danh sách `A -> B -> C -> D -> E`; yêu cầu di chuyển đoạn `[B,C,D]` vào sau `C`. Vì sao công thức nối trực tiếp không được áp dụng? Hãy đề xuất hợp đồng xử lý hợp lệ.

**Bài 5 — Độ phức tạp.** So sánh: (a) ghép hai danh sách đơn có `tail`; (b) ghép khi chỉ có `head`; (c) chuyển một đoạn `k` nút khi đã có đủ mốc và biết `k`; (d) chuyển khi phải tìm mốc bằng cách đi từng nút.

**Bài 6 — `std::list::splice`.** Với `source={1,2,3,4}`, `dest={10,20}`, chuyển đoạn `[2,3]` vào cuối đích bằng C++ `std::list::splice`. Iterator tới nút `2` trước thao tác có còn hợp lệ không? Chi phí chuyển một đoạn giữa hai danh sách được chuẩn nêu ra sao?

**Bài 7 — Khác biệt với mảng động.** Một hệ thống liên tục chuyển khối 500 nút giữa hai hàng đợi, luôn có sẵn con trỏ tới biên đoạn. Vì sao cấu trúc liên kết có thể hữu ích hơn mảng động? Cần tính thêm khoản chi phí nào nếu hàng đợi còn phục vụ truy cập phần tử thứ `i` rất thường xuyên?

**Bài 8 — Thiết kế kiểm thử.** Hãy nêu ít nhất sáu trường hợp biên cần kiểm tra cho `concat`, `split_at` và `move_prefix_to_end`, và ít nhất ba bất biến phải giữ sau mỗi thao tác.

<details>
<summary>Gợi ý đáp án</summary>

1. `A=[1,3,5,2,4]` với `head=1`, `tail=4`, `size=5`. `B` rỗng: `head=None`, `tail=None`, `size=0`. Với `tail` và `size` sẵn có, cập nhật liên kết/metadata tốn `O(1)`.
2. `L=[A,B]`, danh sách mới `[C,D,E]`. Nút `B` là `tail` mới của `L` nên `B.next=None`; `E.next=None` vốn đã là cuối danh sách. Dò ranh giới bằng `head` tốn `O(k)` với `k=2`.
3. `S=[1,2,6]`; `T=[10,3,4,5,20,30]`. Cần biết nút trước đoạn `2`, đầu `3`, cuối `5`, nút sau đoạn `6` và vị trí đích `10`, nút tiếp theo `20`.
4. `C` nằm trong đoạn `[B,C,D]`; nối dựa trên `C` trong lúc tháo đoạn có thể tạo vòng hoặc làm mất liên kết. Hợp đồng nên từ chối vị trí đích nằm trong đoạn; một biến thể có thể định nghĩa thao tác này là không đổi và xử lý trước khi gán con trỏ.
5. (a) `O(1)`; (b) `O(|A|)` để tìm `tail` của đích nếu không có mốc; (c) `O(1)` cho relink và metadata nếu đã biết số nút; (d) có thể `O(n+m)` để xác định vị trí, hoặc `O(k)` khi chỉ cần tìm nút cuối đoạn tiền tố.
6. `source={1,4}`, `dest={10,20,2,3}`. Iterator trỏ đến nút `2` vẫn hợp lệ và nay thuộc `dest`. Với đoạn chuyển giữa hai `std::list` khác nhau, chuẩn quy định độ phức tạp tuyến tính theo số nút trong đoạn, dù chỉ nối lại một số liên kết.
7. Khi đã biết biên, có thể nối chuyển một khối nút bằng số thao tác con trỏ hằng số; với mảng động có thể phải dịch nhiều phần tử. Ngược lại, danh sách liên kết thường cần `O(i)` để tới phần tử thứ `i` và có thêm chi phí cấp phát nút, con trỏ, cache.
8. Ví dụ: ghép vào đích rỗng, ghép nguồn rỗng, ghép hai danh sách rỗng, từ chối self-concat, tách `k=0`, tách `k=size`, tách giữa danh sách, chuyển `k=0`, chuyển hết nguồn, chuyển vào đích rỗng, từ chối `k>size`. Bất biến: `size` đúng; `head/tail` khớp trạng thái rỗng; `tail.next=None`; không có chu trình; không có nút chung giữa các danh sách sau chuyển; thứ tự đoạn giữ nguyên.

</details>

## 12. Ghi nhớ

**Ghép, tách và chuyển đoạn trên danh sách liên kết là các thao tác chỉnh sửa liên kết giữa nút.** Nếu đã biết các nút biên, có `tail`/`size` hoặc thông tin chiều dài cần thiết, ta có thể chuyển cả một đoạn bằng `O(1)` phép gán liên kết, không sao chép phần tử. Nhưng nếu phải **tìm vị trí, đếm số nút, kiểm tra chồng lấn hoặc cập nhật thông tin sở hữu từng nút**, toàn bộ thao tác có thể tốn `O(k)` hay `O(n)`.

Khi triển khai, hãy luôn xác định rõ **đoạn nào được chuyển, biên nào không thuộc đoạn, nguồn có còn sở hữu nút hay không, và `head/tail/size` thay đổi thế nào**. Đặc biệt, tránh tự ghép một danh sách với chính nó và tránh chuyển đoạn vào một vị trí nằm trong đoạn. Một thao tác đúng phải giữ bất biến liên kết và danh tính nút, đồng thời có chi phí phù hợp với nhu cầu thực tế.
