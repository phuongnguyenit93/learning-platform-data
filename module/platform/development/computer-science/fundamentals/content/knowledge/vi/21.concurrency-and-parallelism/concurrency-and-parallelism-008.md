# Dữ liệu bất biến, quyền sở hữu và truyền thông điệp để giảm chia sẻ

> **Chương:** Đồng thời và song song  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một hệ thống bán hàng có hai tác vụ cùng cập nhật tồn kho. Mỗi tác vụ đọc rằng còn **10 sản phẩm**, rồi lần lượt trừ 2 và trừ 3. Nếu chúng đều ghi lại kết quả dựa trên **giá trị cũ**, kết quả cuối có thể là **8 hoặc 7** thay vì **5**. Mỗi tác vụ tính toán đúng riêng lẻ, nhưng toàn bộ chương trình sai vì **cùng chia sẻ trạng thái có thể thay đổi mà thiếu phối hợp**.

Có ba hướng thiết kế giúp giảm loại lỗi này:

1. **Dữ liệu bất biến** (*immutable data*): dữ liệu đã được chia sẻ không bị sửa tại chỗ; thay đổi tạo **một giá trị hoặc phiên bản mới**.
2. **Quyền sở hữu** (*ownership*): xác định **ai được phép thay đổi** đối tượng và khi nào quyền đó được chuyển giao hoặc được mượn.
3. **Truyền thông điệp** (*message passing*): các tác vụ giao tiếp bằng cách **gửi yêu cầu và nhận kết quả**, thay vì cùng đọc–ghi trực tiếp một cấu trúc dữ liệu dùng chung.

Ba ý tưởng này **bổ trợ nhau nhưng không đồng nghĩa**. Bất biến không tự làm mọi thao tác nhiều bước trở thành nguyên tử; quyền sở hữu không tự giải quyết thứ tự nghiệp vụ; truyền thông điệp không tự bảo đảm thông điệp được giao đúng một lần. Tuy vậy, nếu áp dụng hợp lý, chúng giúp giảm **số điểm có thể xảy ra tranh chấp** và làm chương trình dễ lập luận, kiểm thử và mở rộng hơn.

Sau bài này, bạn có thể:

- Phân biệt **concurrency** và **parallelism**, cũng như dữ liệu chia sẻ và dữ liệu truyền giữa tác vụ.
- Giải thích **race condition**, **data race**, **aliasing** và một chuỗi đọc–sửa–ghi bị mất cập nhật.
- Phân biệt bất biến thật với **chỉ không gán lại tên biến**, cùng bất biến nông và sâu.
- Hiểu **snapshot**, **copy-on-write**, **structural sharing**, các giới hạn về bộ nhớ và độ trễ.
- Diễn giải **sở hữu duy nhất, mượn đọc, mượn ghi, chuyển giao quyền sở hữu**, không dùng đồng thời tham chiếu ghi thiếu kiểm soát.
- Thiết kế mô hình **single-writer**, actor, hàng đợi và kênh truyền dữ liệu.
- Phân tích **độ thứ tự, backpressure, lỗi giao nhận, hủy tác vụ, shutdown và tính nhất quán** trong hệ thống truyền thông điệp.
- So sánh các kỹ thuật với **lock, atomic operation, thread-safe collection và transaction**.
- Xây dựng ví dụ Python và đọc ví dụ Rust ở mức cơ bản, không phụ thuộc vào một ngôn ngữ duy nhất.
- Liên hệ các nguyên tắc với **CPU/OS, server, cơ sở dữ liệu và hệ thống phân tán**.

## 1. Đồng thời, song song và trạng thái chia sẻ

**Đồng thời** (*concurrency*) là khả năng nhiều công việc đang tiến triển trong cùng một khoảng thời gian, có thể **đan xen** khi dùng một lõi CPU. **Song song** (*parallelism*) là khi nhiều công việc thực sự được thực hiện **cùng lúc**, chẳng hạn trên các lõi khác nhau.

~~~text
Đồng thời bằng cách đan xen:
Thời gian ─────────────────────────────────────>
CPU:       [A1][B1][A2][B2][A3][B3]

Song song trên hai lõi:
Core 1:    [A1][A2][A3][A4]
Core 2:    [B1][B2][B3][B4]
~~~

Lỗi đồng thời không cần CPU đa lõi. Chỉ cần tác vụ A **tạm dừng** sau khi đọc trạng thái, tác vụ B thay đổi trạng thái, rồi A chạy tiếp với dữ liệu **đã cũ**, chương trình đã có thể cho kết quả ngoài ý muốn.

### 1.1. Một ví dụ mất cập nhật

Giả sử hai tác vụ cùng tăng `counter` từ 0, mỗi tác vụ thực hiện khái niệm:

~~~text
old = counter
new = old + 1
counter = new
~~~

Một lịch xen kẽ:

| Bước | Tác vụ A | Tác vụ B | Counter chung |
|---:|---|---|---:|
| 0 | — | — | 0 |
| 1 | Đọc `old_A = 0` | — | 0 |
| 2 | — | Đọc `old_B = 0` | 0 |
| 3 | Tính `new_A = 1` | — | 0 |
| 4 | — | Tính `new_B = 1` | 0 |
| 5 | Ghi `counter = 1` | — | 1 |
| 6 | — | Ghi `counter = 1` | **1** |

Kết quả mong muốn là **2**, nhưng cuối cùng chỉ **1**: một lần tăng bị mất. Dù mỗi phép gán riêng lẻ có thể được máy thực hiện theo cơ chế nguyên tử ở một phạm vi nào đó, **chuỗi đọc–tính–ghi chưa chắc nguyên tử**.

### 1.2. Data race khác race condition

- **Data race** (theo mô hình bộ nhớ của một ngôn ngữ cụ thể) là truy cập xung đột vào cùng vùng nhớ bởi nhiều luồng, trong đó có ghi và thiếu quan hệ đồng bộ cần thiết. Một số ngôn ngữ như C/C++ định nghĩa data race trong bộ nhớ thường là **undefined behavior**.
- **Race condition** là lỗi hoặc sự phụ thuộc vào **thứ tự/timing của sự kiện**, có thể xuất hiện **ngay cả khi mọi truy cập bộ nhớ riêng lẻ được đồng bộ an toàn**.

Ví dụ logic:

~~~text
A: đọc "còn hàng = 10" dưới lock, rồi nhả lock
B: đọc "còn hàng = 10" dưới lock, rồi nhả lock
A: ghi "còn hàng = 8" dưới lock
B: ghi "còn hàng = 7" dưới lock
~~~

Không nhất thiết có data race ở từng truy cập nếu lock được dùng đúng, nhưng vẫn có **lost update ở cấp giao dịch** vì **đọc–kiểm tra–ghi không được bảo vệ như một đơn vị nghiệp vụ**.

### 1.3. Vì sao “chia sẻ” làm suy luận khó hơn?

Nếu một hàm chỉ xử lý **dữ liệu cục bộ của riêng nó**, ta thường có thể suy ra đầu ra từ đầu vào. Khi nhiều tác vụ có **tham chiếu tới cùng đối tượng mutable**, kết quả một hàm còn phụ thuộc:

- Ai có thể sửa đối tượng trong khi hàm đang chạy?
- Có đồng bộ hay giao dịch thích hợp không?
- Thứ tự đọc–ghi có được quy định không?
- Luồng kia đã công bố thay đổi cho luồng này chưa?
- Khi có lỗi, ai chịu trách nhiệm khôi phục trạng thái?

Ba chiến lược trọng tâm của bài có cùng mục tiêu: **thu hẹp số tác vụ có quyền thay đổi cùng một trạng thái và làm rõ giao thức tương tác**.

## 2. Aliasing: nhiều tên cùng tham chiếu một đối tượng

**Aliasing** là khi hai hoặc nhiều tham chiếu/tên có thể chỉ cùng một vùng trạng thái. Điều này không sai về bản chất; vấn đề phát sinh khi đối tượng **mutable** và nhiều bên giả định mình có quyền sửa độc lập.

### 2.1. Ví dụ aliasing trong Python

~~~python
items = ["a", "b"]
left = items
right = items

left.append("c")

assert right == ["a", "b", "c"]
assert left is right
~~~

`left` và `right` không phải **hai danh sách độc lập**. Chúng là hai tên cùng tham chiếu đến **một list object**.

### 2.2. Sao chép nông chưa chắc xóa mọi alias

~~~python
original = {"tags": ["new"]}
copied = original.copy()

copied["tags"].append("sale")

assert original["tags"] == ["new", "sale"]
assert copied is not original
assert copied["tags"] is original["tags"]
~~~

Hai dict là hai đối tượng khác nhau, nhưng **list nằm bên trong vẫn được chia sẻ**. Nếu trao dict `copied` cho một luồng khác rồi cho rằng toàn bộ dữ liệu độc lập, bạn có thể vẫn tạo chia sẻ mutable ở cấp sâu hơn.

### 2.3. Aliasing không đồng nghĩa “luôn nguy hiểm”

Nếu cả hai bên chỉ **đọc giá trị bất biến**, aliasing có thể hoàn toàn thích hợp:

~~~python
settings = ("en", 10, True)
reader_a = settings
reader_b = settings
~~~

Tuple này chứa các giá trị bất biến đơn giản, nên việc nhiều reader giữ cùng tham chiếu không gây tranh chấp ghi vào các thành phần của nó. Điều kiện quan trọng là **toàn bộ trạng thái mà reader phụ thuộc phải không bị sửa trong lúc đọc theo hợp đồng chương trình**.

## 3. Dữ liệu bất biến là gì?

Một giá trị **bất biến** (*immutable value*) không bị thay đổi nội dung sau khi được tạo theo **giao diện và mô hình đã quy định**. Khi cần một nội dung khác, ta tạo **giá trị mới**:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Position:
    x: int
    y: int

p1 = Position(2, 3)
p2 = Position(p1.x + 1, p1.y)

assert p1 == Position(2, 3)
assert p2 == Position(3, 3)
~~~

Ở đây, thay vì thay `p1.x`, ta tạo `p2`. Người đọc đang giữ `p1` vẫn quan sát **tọa độ cũ**.

### 3.1. Không gán lại biến khác với bất biến đối tượng

Ví dụ:

~~~python
numbers = [1, 2]
alias = numbers
numbers = [7, 8]

assert alias == [1, 2]
~~~

Gán `numbers = [7,8]` làm tên `numbers` trỏ sang **list mới**, không tự biến list cũ thành bất biến. Bản thân list `alias` vẫn có thể được sửa:

~~~python
alias.append(3)
assert alias == [1, 2, 3]
~~~

Vì vậy, **biến không được gán lại** (một quy tắc coding style) và **đối tượng không thể bị thay đổi qua bất kỳ alias hợp lệ nào** là hai khái niệm khác nhau.

### 3.2. Bất biến nông và bất biến sâu

`tuple` trong Python không cho thay trực tiếp phần tử ở vị trí của tuple, nhưng nó có thể chứa **phần tử mutable**:

~~~python
record = ("alice", ["read"])
record[1].append("write")

assert record[1] == ["read", "write"]
~~~

Bản thân tuple **không bị thay phần tử**; list bên trong **bị sửa**. Đó là giới hạn của một cấu trúc “bất biến nông” khi phần tử bên trong còn mutable.

Tương tự, `@dataclass(frozen=True)` ngăn **gán thuộc tính thông thường**, nhưng không tự đóng băng các list/dict nằm trong trường:

~~~python
@dataclass(frozen=True)
class Report:
    tags: list[str]

report = Report(["draft"])
report.tags.append("approved")   # list vẫn mutable
~~~

Muốn một đối tượng chia sẻ thật sự không thể bị sửa qua những đường thông thường, cần thiết kế **các trường cũng bất biến**, ví dụ lưu `tuple[str,...]` thay cho list; không nên coi `frozen=True` là bảo đảm an toàn bộ nhớ sâu hoặc an toàn giữa luồng.

### 3.3. Cấu trúc bất biến thường gặp

| Ngôn ngữ/công cụ | Ví dụ | Điều cần nhớ |
|---|---|---|
| Python | `int`, `str`, `bytes`, `tuple`, `frozenset` | Tuple có thể giữ tham chiếu tới phần tử mutable |
| Java | `String`, một số immutable collections | `final` trên biến tham chiếu không đóng băng đối tượng mutable |
| JavaScript | primitive, `Object.freeze` | `Object.freeze` thường **nông**, và một số object có trạng thái nội bộ đặc biệt |
| Rust | Giá trị không thể mutate qua tham chiếu đọc thông thường | Cần xét **interior mutability** và quy tắc `Send/Sync` |
| Functional languages | Persistent lists/maps | “Persistent” ở đây là giữ phiên bản cũ, không phải lưu bền trên đĩa |

Khái niệm “immutable” luôn cần một **phạm vi**: bất biến về giao diện, bất biến sâu, bất biến trong suốt thời gian có reader hay bất biến theo ngữ nghĩa ngôn ngữ?

## 4. Tại sao bất biến giúp giảm đồng bộ?

Giả sử ba luồng cùng đọc một cấu hình:

~~~text
       +--> Reader A
Config +--> Reader B
       +--> Reader C
~~~

Nếu cấu hình **không bị sửa tại chỗ**, mọi reader có thể đọc cùng một phiên bản mà không phải cạnh tranh **khóa ghi bảo vệ các trường đang đọc**. Một phương pháp là tạo phiên bản mới `ConfigV2` rồi công bố nó **một cách an toàn** để reader tiếp theo lấy được phiên bản mới.

~~~text
Trước:
  current ───────> ConfigV1
                     ↑ ↑ ↑
                    A  B  C

Writer tạo mới:
  ConfigV2 (chưa công bố)

Sau công bố an toàn:
  current ───────> ConfigV2
  Reader cũ có thể còn giữ ConfigV1
~~~

### 4.1. Snapshot và nhất quán trong một lần đọc

Một hàm nhận **một snapshot bất biến** của cấu hình có thể thực hiện nhiều kiểm tra trên **cùng phiên bản**:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Config:
    max_items: int
    allow_guests: bool
    version: int

def accept_request(config: Config, guest: bool, count: int) -> bool:
    if guest and not config.allow_guests:
        return False
    return count <= config.max_items
~~~

Nếu một caller truyền `Config(version=5)` rồi không ai sửa object ấy, hàm không quan sát **nửa bản v5, nửa bản v6**.

### 4.2. Công bố snapshot cần đồng bộ

**Bất biến không tự giải quyết cách công bố một tham chiếu mới giữa luồng.** Một ngôn ngữ có mô hình bộ nhớ nghiêm ngặt có thể yêu cầu **atomic publication, happens-before, lock, channel hoặc cơ chế đồng bộ tương đương** để bảo đảm reader nhìn thấy object đã khởi tạo đầy đủ.

Trong Python, ví dụ “thay `current_config` bằng một object mới” không nên được tuyên bố **an toàn và portable trên mọi interpreter và mọi mô hình luồng** chỉ vì object là frozen. Có thể dùng lock hoặc một cơ chế cung cấp hợp đồng đồng bộ rõ ràng để **giao snapshot**.

### 4.3. Lợi ích và chi phí

| Lợi ích | Chi phí/giới hạn |
|---|---|
| Reader ít phải tranh chấp khóa ghi | Phải tạo phiên bản mới khi thay đổi |
| Dễ giữ snapshot nhất quán trong thao tác | Phiên bản cũ có thể giữ bộ nhớ lâu |
| Thuận tiện rollback/so sánh phiên bản | Cần chính sách dọn phiên bản |
| Giảm alias mutable khó kiểm soát | Nếu copy sâu dữ liệu lớn, tốn thời gian/RAM |
| Hợp với xử lý hàm thuần và message payload | Đồng bộ công bố/thứ tự nghiệp vụ vẫn cần |

**Mục tiêu không phải xóa sạch mọi mutable state**; nhiều hệ thống cần mutable state nội bộ để đạt hiệu năng. Mục tiêu thực dụng là **giới hạn vị trí được phép mutate**, rồi đưa dữ liệu ổn định cho những bên còn lại.

## 5. Copy-on-write và structural sharing

Thay đổi một cấu trúc bất biến không nhất thiết phải **sao chép toàn bộ**. Hai kỹ thuật thường gặp:

### 5.1. Copy-on-write

**Copy-on-write (COW)** giữ dữ liệu được chia sẻ cho đến khi một bên cần ghi; lúc ấy một phần dữ liệu thích hợp được **sao chép** để không làm thay đổi phiên bản cũ.

~~~text
Trước:
  A ─┐
     ├──> [block X]  (chia sẻ)
  B ─┘

A cần ghi:
  A ───> [block X']  (bản riêng đã sửa)
  B ───> [block X]   (giữ bản cũ)
~~~

COW xuất hiện trong nhiều bối cảnh: virtual memory, snapshots của filesystem, runtime và các cấu trúc dữ liệu. Nhưng “copy-on-write” không phải một cơ chế duy nhất: **đơn vị sao chép** có thể là trang nhớ, node cây, buffer hay object.

### 5.2. Structural sharing

Với một cây bất biến, khi thay một lá, ta có thể xây lại **những nút trên đường đi tới lá**, còn các nhánh không đổi vẫn được chia sẻ:

~~~text
Phiên bản V1:               Phiên bản V2:
        Root A                      Root A'
       /      \                    /       \
    Left B    Right C          Left B'    Right C ─┐
    /   \      /   \           /    \      /   \   |
   x     y    u     v         x      y'   u     v  |
                                               (nhánh chung)
~~~

Đây là nguyên lý **persistent data structure** trong nghĩa **giữ được phiên bản cũ sau cập nhật**, không phải “persistent” theo nghĩa **lưu xuống ổ đĩa**. Những cấu trúc kiểu cây cân bằng hoặc trie có thể giảm lượng sao chép so với copy toàn bộ khi cập nhật.

### 5.3. Độ phức tạp và đánh đổi

Với một cây cân bằng có \(n\) phần tử và chiều cao \(\Theta(\log n)\), một cập nhật có thể tạo \(\Theta(\log n)\) node mới và tái sử dụng những nhánh còn lại, **nếu thiết kế cấu trúc cho phép**. Còn copy toàn bộ mảng \(n\) phần tử thường cần \(\Theta(n)\) phần tử được sao chép.

Tuy nhiên:

- Truy cập trên cây có thể khác hiệu năng cache so với array liên tục.
- Số lượng object nhỏ tạo thêm overhead bộ nhớ và GC/reference counting.
- Giữ nhiều phiên bản đồng nghĩa giữ những node chưa thể thu hồi.
- Cần cấu trúc được thiết kế đúng; Python `list.copy()` không tự biến list thành một persistent vector.

### 5.4. COW không tự phòng ngừa lỗi nghiệp vụ

Hai tác vụ cùng đọc snapshot `version=5`, tạo hai bản cập nhật khác nhau và cùng cố công bố `version=6`, vẫn có thể xảy ra **lost update** khi một bản ghi đè bản kia. COW giải quyết **cách giữ bản cũ ổn định**, không tự giải quyết **thứ tự chấp nhận các cập nhật cạnh tranh**.

Muốn tránh mất cập nhật, có thể dùng **single writer, compare-and-swap theo version, transaction hoặc giao thức merge** tùy bài toán.

## 6. Một mô hình đơn giản: trạng thái có phiên bản

Cho trạng thái tồn kho:

~~~python
from dataclasses import dataclass, replace

@dataclass(frozen=True)
class Inventory:
    remaining: int
    version: int

def reserve(snapshot: Inventory, amount: int) -> Inventory | None:
    if amount < 0:
        raise ValueError("amount must be non-negative")
    if snapshot.remaining < amount:
        return None
    return replace(
        snapshot,
        remaining=snapshot.remaining - amount,
        version=snapshot.version + 1,
    )

v1 = Inventory(10, 1)
v2 = reserve(v1, 3)
assert v2 == Inventory(7, 2)
assert v1 == Inventory(10, 1)
~~~

Hàm `reserve` có tính chất gần **hàm thuần**: với cùng snapshot và amount hợp lệ, trả cùng kết quả mà không sửa snapshot. Nó thuận tiện cho kiểm thử.

### 6.1. Nhưng hai cập nhật vẫn xung đột

~~~text
Worker A đọc v1=(remaining=10, version=1)
Worker B đọc v1=(remaining=10, version=1)
A tạo A'=(remaining=8, version=2)
B tạo B'=(remaining=7, version=2)
~~~

Nếu lưu A' rồi ghi đè bằng B', có thể mất đơn đặt hàng của A. **Tạo snapshot mới chưa đồng nghĩa commit thành công**. Cần một bộ quản lý có quyền quyết định phiên bản nào được công bố.

### 6.2. Lạc quan với compare-and-swap

Một chiến lược lý thuyết:

~~~text
expected = 1
new = (remaining=7, version=2)

COMMIT new CHỈ NẾU phiên bản hiện tại vẫn bằng expected.
Nếu phiên bản hiện tại đã đổi:
    không ghi đè
    đọc bản mới và đánh giá lại yêu cầu
~~~

Trong CSDL có transaction phù hợp, thao tác có thể tương đương một cập nhật **có điều kiện version**, và caller phải kiểm tra số hàng bị ảnh hưởng. Trong bộ nhớ, có thể dùng CAS/lock. Không thực hiện “đọc version bằng một thao tác, rồi ghi bằng thao tác khác” thiếu nguyên tử mà gọi đó là CAS.

### 6.3. Single-writer sẽ đơn giản hóa điều gì?

Nếu **chỉ một tác vụ sở hữu quyền cập nhật kho**, các yêu cầu đặt hàng được gửi **tới tác vụ đó**. Nó xem từng yêu cầu theo một thứ tự được quyết định, áp dụng lên trạng thái hiện tại và trả kết quả. Những caller khác không trực tiếp ghi `remaining`.

Đó là cầu nối giữa **bất biến**, **quyền sở hữu** và **truyền thông điệp**.

## 7. Quyền sở hữu: ai được quyền thay đổi trạng thái?

**Ownership** là một cách diễn đạt về **trách nhiệm và quyền truy cập**: một thành phần sở hữu một tài nguyên/trạng thái và kiểm soát ai có thể sử dụng, thay đổi hoặc chuyển giao nó.

Trong thiết kế phần mềm:

~~~text
         [Owner]
           |
           +----> quyết định thay đổi trạng thái
           |
           +----> công bố snapshot bất biến cho reader
           |
           +----> nhận yêu cầu từ những tác vụ khác
~~~

Mô hình này không nhất thiết đòi ngôn ngữ có bộ kiểm tra ownership tại compile time. Ta có thể thực thi **quy ước owner** qua kiến trúc actor, lớp/module, thread confinement hoặc API không để lộ tham chiếu mutable.

### 7.1. Quyền sở hữu không đồng nghĩa người tạo object

Một tác vụ có thể tạo một buffer rồi **chuyển quyền sử dụng** cho tác vụ khác. Sau chuyển giao, chủ cũ **không tiếp tục sửa buffer** theo giao thức, dù nó từng tạo object.

~~~text
Producer tạo Buffer X
     |
     v
Gửi X qua hàng đợi (chuyển quyền sở hữu theo hợp đồng)
     |
     +-- Producer không sửa X nữa
     |
     v
Consumer nhận X và trở thành owner của dữ liệu mutable
~~~

Trong Python thuần, gửi một list qua queue thường chỉ **gửi tham chiếu**, không tự tước quyền truy cập của producer. Vì vậy, “chuyển quyền sở hữu” ở đây có thể chỉ là **quy tắc thiết kế**, trừ khi ngôn ngữ/runtime cung cấp bảo đảm mạnh hơn.

### 7.2. Mượn đọc và mượn ghi

Ý tưởng cơ bản của một chính sách borrowing:

- Có thể có **nhiều reader** truy cập giá trị ổn định.
- Có **một writer độc quyền** khi trạng thái được sửa.
- Không cho reader và writer cùng truy cập xung đột mà thiếu phối hợp.

~~~text
Chế độ đọc:
  Reader A ─┐
  Reader B ─┼──> Data (không ghi)
  Reader C ─┘

Chế độ ghi:
  Writer X ─────> Data (được quyền sửa)
  Reader khác không được truy cập xung đột theo hợp đồng
~~~

Đây là **nguyên tắc bảo vệ mutable state**. Một số ngôn ngữ như Rust đưa nhiều điều kiện này vào **hệ kiểu và kiểm tra borrow**; các ngôn ngữ khác có thể dùng lock hoặc quy tắc runtime.

## 8. Ownership và borrowing trong Rust ở mức khái niệm

Rust nổi tiếng vì đưa **ownership và borrowing** vào cách kiểm tra chương trình ở thời điểm biên dịch. Để học tư duy thiết kế, ta cần phân biệt **quy tắc tổng quát** với **chi tiết của một ví dụ**.

### 8.1. Chuyển quyền sở hữu (*move*)

~~~rust
fn consume(text: String) {
    println!("{text}");
}

fn main() {
    let message = String::from("ready");
    consume(message);
    // Không sử dụng biến message ở đây: ownership đã được move.
}
~~~

`String` là kiểu sở hữu dữ liệu cấp phát động. Trong ví dụ, đối số được truyền **theo giá trị**, và việc chuyển `message` tới `consume` làm biến cũ không còn được sử dụng như một owner sau điểm move.

**Không suy rằng mọi kiểu trong Rust đều move theo cách này**: những kiểu `Copy` như một số kiểu số nguyên có thể được sao chép theo giá trị. Việc một ownership chuyển đi cũng không có nghĩa CPU luôn phải **copy toàn bộ byte nội dung của chuỗi**; đó là quy tắc ngữ nghĩa và quản lý tài nguyên, thường có thể chuyển metadata của đối tượng sở hữu.

### 8.2. Mượn đọc (*shared borrow*)

~~~rust
fn length_of(text: &str) -> usize {
    text.len()
}

fn main() {
    let message = String::from("abc");
    let n = length_of(&message);
    println!("{n}");  // 3 byte vì nội dung ASCII
    println!("{message}");
}
~~~

`&str` cho hàm đọc dữ liệu chuỗi mà **không nhận quyền sở hữu `String`**. Sau lời gọi, `message` vẫn thuộc caller. Hàm `len()` của chuỗi Rust trả **độ dài byte UTF-8**, không phải số ký tự Unicode tổng quát; ví dụ chọn ASCII cho rõ.

### 8.3. Mượn ghi (*mutable borrow*)

~~~rust
fn append_exclamation(text: &mut String) {
    text.push('!');
}

fn main() {
    let mut message = String::from("hello");
    append_exclamation(&mut message);
    assert_eq!(message, "hello!");
}
~~~

`&mut String` cho một tham chiếu có quyền mutate trong khoảng thời gian borrow phù hợp. Kiểm tra borrow giúp loại trừ nhiều tình huống **có đồng thời một tham chiếu ghi và một tham chiếu xung đột khác** trong mã an toàn thông thường.

### 8.4. Ví dụ mượn xung đột

Ví dụ sau **cố ý không biên dịch**:

~~~rust
fn main() {
    let mut data = vec![1, 2];
    let first = &data[0];
    data.push(3);             // Có thể cần cấp phát lại vector.
    println!("{first}");      // Mượn đọc vẫn còn được dùng.
}
~~~

Ý tưởng: nếu `push` làm vector chuyển sang vùng cấp phát khác, tham chiếu `first` có thể trở nên nguy hiểm trong những ngôn ngữ không kiểm tra lifetime. Rust từ chối kiểu sử dụng có thể làm vô hiệu borrow theo quy tắc của nó.

### 8.5. Không phải Rust “không có mutable state”

Rust cho phép:

- Mutable state dưới **quyền truy cập độc quyền**.
- Đồng bộ giữa luồng bằng `Mutex`, `RwLock`, atomic và channel.
- Những cơ chế **interior mutability** như `Cell` hoặc `RefCell` trong phạm vi phù hợp.

Rust cũng có mã `unsafe` và API có điều kiện sử dụng. **Ownership/borrow checker loại bỏ một lớp lỗi truy cập bộ nhớ**, không chứng minh mọi thuật toán đồng thời của chương trình đúng: **deadlock, lỗi thứ tự sự kiện, hủy tác vụ sai và lỗi giao thức** vẫn có thể xảy ra.

### 8.6. `Send` và `Sync`

Trong Rust, hai đặc điểm quan trọng đối với chia sẻ qua luồng:

- **`Send`**: giá trị của kiểu có thể được **chuyển quyền sở hữu** giữa các luồng theo các điều kiện của hệ kiểu.
- **`Sync`**: tham chiếu chia sẻ `&T` có thể được **chia sẻ giữa các luồng** một cách an toàn theo các điều kiện của kiểu.

Một kiểu không thể `Sync` không có nghĩa bản thân giá trị không thể được xử lý trên bất kỳ luồng nào; nó chỉ nói về **cách chia sẻ tham chiếu** theo hợp đồng của Rust. Những kiểu mutable nội bộ có thể yêu cầu đồng bộ bổ sung.

## 9. Thread confinement: giữ trạng thái mutable trong một nơi

**Thread confinement** là chính sách rằng một phần mutable state chỉ được truy cập/ghi trong **một luồng hoặc một executor được chỉ định**. Các tác vụ khác gửi yêu cầu tới owner thay vì sửa trực tiếp trạng thái.

~~~text
Worker A ── request ─┐
Worker B ── request ─┼──> [Owner thread]
Worker C ── request ─┘         |
                              +──> mutable state
                              |
                              +──> responses
~~~

Ưu điểm:

- Phần lớn code bên trong owner có thể xử lý trạng thái theo **một thứ tự**.
- Không phải giữ một lock lớn quanh **mọi lệnh truy cập** ở các caller.
- Thông điệp biểu thị hành động nghiệp vụ, dễ ghi log và kiểm thử.

Giới hạn:

- Owner có thể trở thành **nút cổ chai**.
- Thông điệp phải được đưa qua hàng đợi với một giao thức cụ thể.
- Một owner bị treo/chết có thể làm những caller khác chờ.
- Nếu owner có callback, await hoặc chia sẻ ngầm, giả định “chỉ một nơi ghi” có thể bị phá vỡ.

### 9.1. Sở hữu theo đối tượng, theo khóa hoặc theo phân vùng

Không nhất thiết cả hệ thống chỉ có **một owner duy nhất**. Có thể phân vùng:

~~~text
Account 101 ──> Owner/Shard 1
Account 102 ──> Owner/Shard 2
Account 103 ──> Owner/Shard 3
~~~

Mỗi owner có quyền ghi trạng thái của **những khóa được giao**. Các khóa độc lập có thể tiến triển song song; các thao tác cần **nhiều khóa** phải có giao thức đặc biệt để bảo đảm nhất quán.

### 9.2. Single-writer và sự thật cần kiểm chứng

Muốn khẳng định một đối tượng chỉ có một writer, phải xác định:

1. **Biên giới owner:** một luồng, một process, một actor, một partition hay một node?
2. **Mọi đường cập nhật:** có callback, API khác, tác vụ dọn dẹp, truy cập database trực tiếp không?
3. **Khi owner chuyển giao:** ai được viết trước/sau handoff?
4. **Khi lỗi:** owner khởi động lại thế nào để tránh có hai owner cùng hoạt động?

Một comment `# only this worker writes` không tự biến kiến trúc thành single-writer nếu các thành phần khác vẫn giữ tham chiếu mutable có thể sửa.

## 10. Truyền thông điệp: giao tiếp thay vì cùng chạm một object

**Message passing** tổ chức chương trình dưới dạng các tác vụ có trạng thái riêng, giao tiếp bằng **thông điệp**.

~~~text
Client A ── Reserve(item=42, n=2) ─┐
                                  ├──> Inventory owner
Client B ── Query(item=42) ───────┘          |
                                              v
                                         Inventory state
                                              |
             ┌────────────────────────────────┘
             v
    Result(accepted=True, remaining=8)
~~~

Thông điệp có thể truyền qua:

- **Hàng đợi nội bộ** giữa luồng.
- **Channel** giữa tác vụ/luồng.
- **Pipe/socket** giữa tiến trình.
- **Message broker** giữa dịch vụ hoặc máy.

Khái niệm giống nhau ở chỗ **caller đưa yêu cầu cho bên nhận**, nhưng bảo đảm **copy, ownership, thứ tự, độ trễ, lỗi và lưu bền** khác nhau đáng kể theo phương tiện.

### 10.1. Gửi một object không nhất thiết là gửi bản sao

Trong một chương trình Python nhiều luồng:

~~~python
from queue import Queue

messages = Queue()
payload = {"items": [1, 2]}
messages.put(payload)

# payload vẫn tồn tại ở sender và vẫn mutable.
payload["items"].append(3)
~~~

Nếu consumer lấy tham chiếu cùng dict trước hoặc sau thời điểm mutate, nội dung quan sát có thể phụ thuộc timing. **Queue giúp đồng bộ đưa/lấy một tham chiếu**, không tự đóng băng **toàn bộ đồ thị object** nằm bên trong thông điệp.

### 10.2. Tránh chia sẻ bằng payload bất biến

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Reserve:
    sku: str
    quantity: int
    request_id: str

request = Reserve("item-42", 2, "req-001")
messages.put(request)
~~~

Nếu trường đều là giá trị bất biến đúng nghĩa, caller không thể vô tình sửa thông điệp theo giao diện thông thường khi consumer đang xử lý nó.

### 10.3. Message passing không xóa trạng thái mutable

Actor/owner thường vẫn giữ một `dict`, `list`, map hay bảng dữ liệu mutable **bên trong**:

~~~text
Ngoài actor: chỉ thấy thông điệp.
Trong actor: mutable map tồn kho có một writer được chỉ định.
~~~

Do đó cách nói chính xác là **giảm chia sẻ mutable xuyên ranh giới**, không phải “hệ thống message passing tuyệt đối không có mutation”.

### 10.4. Hướng truyền dữ liệu cũng quan trọng

Có ba kiểu thường gặp:

- **Command:** “hãy thực hiện hành động này” (`Reserve`, `Cancel`).
- **Query:** “trả trạng thái hiện tại” (`GetStock`).
- **Event:** “điều này đã xảy ra” (`StockReserved`).

Không nên dùng cùng một tên cho cả **yêu cầu** và **sự kiện hoàn tất**, vì chúng có ngữ nghĩa khác nhau. `ReserveRequested` chưa có nghĩa rằng tồn kho đã thực sự được trừ thành công.

## 11. Hàng đợi và channel có những bảo đảm gì?

Một hàng đợi đa luồng được thiết kế đúng có thể bảo đảm các thao tác **enqueue/dequeue** phối hợp an toàn trong phạm vi của nó. Nhưng điều đó không tự trả lời:

- Nội dung thông điệp có bị sender mutate sau enqueue không?
- Có nhiều consumer cạnh tranh xử lý không?
- Thứ tự quan sát giữa hai producer là gì?
- Khi queue đầy, caller chờ, lỗi hay bỏ thông điệp?
- Khi consumer chết, thông điệp đã lấy có bị mất không?
- Một thông điệp có được xử lý **đúng một lần** không?

### 11.1. FIFO trong một queue

Một queue FIFO cố gắng đưa ra thông điệp theo **thứ tự chúng được ghi nhận vào queue**. Với hai producer chạy song song, thứ tự thực tế giữa `A1` và `B1` có thể phụ thuộc thời điểm enqueue:

~~~text
Producer A: A1 ---- A2
Producer B: --- B1 ---- B2

Queue có thể nhận: A1, B1, A2, B2
hoặc:             B1, A1, B2, A2
... tùy thứ tự gọi enqueue được ghi nhận.
~~~

Trong một queue thông thường có **một consumer** xử lý tuần tự, việc dequeue FIFO có thể dẫn đến thứ tự xử lý FIFO. Với **nhiều consumer**, dù dequeued theo FIFO, một thông điệp lấy sau có thể **hoàn tất trước** thông điệp lấy trước.

### 11.2. Một message và một transaction không đồng nhất

Gửi thành công một thông điệp vào **queue trong RAM** không bảo đảm thông điệp **sống sót khi tiến trình crash**. Queue bền vững trên mạng có thể phải ghi log, xác nhận, replicate và xử lý redelivery theo hợp đồng riêng.

Vì vậy cần phân biệt các mốc:

~~~text
Caller gửi → queue nhận → consumer lấy
     → consumer xử lý → cập nhật trạng thái
     → consumer phản hồi → caller nhận phản hồi
~~~

Ở mỗi mốc có thể có lỗi hoặc timeout. “Đã gửi” không tự có nghĩa “đã commit thay đổi nghiệp vụ”.

### 11.3. Channel đồng bộ và channel có buffer

Khái niệm hai kiểu:

| Kiểu | Cách hoạt động | Tác dụng thường gặp |
|---|---|---|
| **Synchronous/rendezvous** | Gửi chỉ hoàn tất khi bên nhận sẵn sàng nhận theo giao thức | Phối hợp nhịp producer/consumer |
| **Buffered channel** | Có thể giữ một số message chờ nhận | Hấp thụ sự chênh lệch tốc độ trong giới hạn buffer |

Một channel có buffer vô hạn về mặt khái niệm giúp producer ít chờ, nhưng trong máy thật bộ nhớ hữu hạn. Nếu producer nhanh hơn consumer lâu dài, queue sẽ tăng độ dài và có thể **hết RAM**.

## 12. Backpressure: không để hàng đợi tăng vô hạn

**Backpressure** là cơ chế khiến nguồn phát **giảm tốc, chờ, từ chối hoặc điều chỉnh lượng công việc** khi bên xử lý chưa theo kịp.

Giả sử tốc độ đến là \(\lambda\) message/giây và tốc độ xử lý là \(\mu\) message/giây. Nếu \(\lambda>\mu\) trong thời gian dài, queue không giới hạn sẽ tăng trung bình theo chênh lệch:

\[
\Delta Q \approx (\lambda-\mu)\,\Delta t
\]

trong mô hình đơn giản, bỏ qua tính ngẫu nhiên và giới hạn tải.

Ví dụ \(\lambda=800\) yêu cầu/giây, \(\mu=500\) yêu cầu/giây trong 10 giây:

\[
\Delta Q\approx(800-500)\times10=3000\text{ yêu cầu}.
\]

Nếu mỗi message giữ dữ liệu tham chiếu tới 200 KiB chưa được giải phóng, lượng bộ nhớ chỉ riêng payload có thể rất lớn; con số chính xác phụ thuộc cách copy/chia sẻ và vòng đời đối tượng.

### 12.1. Queue có giới hạn

Trong Python:

~~~python
from queue import Queue, Full

requests = Queue(maxsize=100)

def submit(message) -> bool:
    try:
        requests.put(message, block=False)
    except Full:
        return False
    return True
~~~

Khi đầy, API này trả `False` để caller tự quyết định **retry, báo bận, giảm tốc hoặc xử lý bằng chính sách khác**. Không được coi từ chối công việc là “đã xử lý xong”. Nếu muốn chờ với timeout, dùng hợp đồng `put(timeout=...)` thích hợp.

### 12.2. Tăng consumer có luôn giải quyết?

Thêm consumer có thể tăng thông lượng nếu công việc **chia được độc lập** và có CPU/I/O rảnh. Nhưng nếu mọi consumer cuối cùng cần **một khóa toàn cục hoặc một database writer**, nút cổ chai vẫn còn. Thêm consumer mà không giải quyết resource contention có thể làm **thời gian chờ và tranh chấp tăng lên**.

### 12.3. Little's Law ở mức định hướng

Với hệ thống ổn định, trong điều kiện đo phù hợp, **định luật Little** diễn tả:

\[
L=\lambda W,
\]

trong đó \(L\) là số công việc trung bình trong hệ, \(\lambda\) là thông lượng trung bình, \(W\) là thời gian trung bình công việc ở trong hệ. Đây là công cụ hữu ích để suy nghĩ về **số yêu cầu đang chờ**, nhưng phải xác định đúng **ranh giới hệ thống, trạng thái ổn định và đại lượng đo**, không lấy từ một mẫu đột biến 1 giây rồi suy ra bảo đảm dài hạn.

## 13. Actor model: một chủ sở hữu trạng thái nhận message

Trong **actor model**, mỗi actor có thể được hiểu như một thực thể:

1. Có **định danh** hoặc địa chỉ gửi thông điệp.
2. Có **trạng thái nội bộ** do nó kiểm soát.
3. Nhận và xử lý các thông điệp.
4. Có thể gửi thông điệp tới actor khác hoặc tạo actor mới theo hệ thống.

~~~text
                 +----------------+
  Reserve  ----->| InventoryActor |
  Query    ----->| state: stock=10|
                 | mailbox        |
                 +--------+-------+
                          |
                accepted / rejected
                          v
                      Caller
~~~

**Ý tưởng single-writer** được áp dụng ở biên actor: actor khác không được tự sửa `stock`, chỉ được gửi một **request**.

### 13.1. Xử lý một message như một bước chuyển trạng thái

Gọi `S` là trạng thái và `M` là thông điệp:

\[
(S',\ Result)=\operatorname{handle}(S,M).
\]

Với `Reserve(quantity=3)` và `S.remaining=10`:

\[
\operatorname{handle}((10),Reserve(3))=((7),Accepted).
\]

Actor chỉ cần bảo đảm bước cập nhật này được thực hiện đúng theo **giao thức xử lý một message**. Các caller khác không tự phép cập nhật `remaining` sau khi đọc.

### 13.2. Actor không đồng nghĩa một OS thread riêng

Một hệ actor có thể dùng **nhiều actor được lập lịch trên một nhóm thread nhỏ**, một event loop hoặc runtime phân phối riêng. Không nên khẳng định “mỗi actor tiêu tốn một thread” hoặc “mỗi actor luôn chạy song song”.

### 13.3. Reentrancy: actor có thể bị xen kẽ?

Một số runtime actor hoặc async actor cho phép handler **`await`** rồi xử lý message khác trước khi handler cũ tiếp tục. Khi đó giả định “handler đọc rồi sau await vẫn thấy cùng trạng thái” có thể sai, dù không có hai OS thread cùng sửa state tại đúng một thời điểm.

Vì vậy cần nêu rõ **mô hình actor đang dùng**: handler có được chạy đến hoàn tất trước message tiếp theo hay có thể reenter? Một thiết kế an toàn là **không giữ một quyết định dựa trên snapshot cũ qua điểm await mà thiếu kiểm tra lại**, khi quy tắc nghiệp vụ cần tuần tự hóa.

### 13.4. Actor không xóa bài toán đa actor

Một hành động “chuyển tiền từ tài khoản A sang B” liên quan **hai owner**. Cho mỗi tài khoản một actor giải quyết truy cập cục bộ nhưng **không tự tạo transaction nguyên tử giữa hai actor**. Cần giao thức nhiều bước, transaction, escrow/reservation, compensation hoặc một owner cấp cao hơn tùy yêu cầu.

## 14. Python: một thread làm owner của tồn kho

Ta sẽ mô phỏng cách nhiều caller có thể gửi **lệnh cập nhật** tới một owner, thay vì cùng sửa `dict` tồn kho. Dùng `queue.Queue` để phối hợp các thread trong **cùng một tiến trình Python**, và payload là dataclass với các trường bất biến đơn giản.

### 14.1. Khai báo thông điệp

~~~python
from dataclasses import dataclass
from queue import Queue
from threading import Thread


@dataclass(frozen=True)
class Reserve:
    request_id: str
    sku: str
    quantity: int


@dataclass(frozen=True)
class Stop:
    pass


@dataclass(frozen=True)
class Result:
    request_id: str
    accepted: bool
    remaining: int


Message = Reserve | Stop
~~~

`Reserve` chỉ chứa `str` và `int`, nên tránh tham chiếu tới list/dict mutable. `Result` là một **phản hồi giá trị** có thể được truyền cho caller. `Stop` là tín hiệu đóng cửa xử lý, không phải yêu cầu đặt hàng.

### 14.2. Vòng lặp owner

~~~python
def owner_loop(
    inbox: Queue[Message],
    outbox: Queue[Result],
) -> None:
    # Chỉ thread này được quyền sửa dict inventory.
    inventory = {"book": 10}

    while True:
        message = inbox.get()
        try:
            if isinstance(message, Stop):
                return

            available = inventory.get(message.sku, 0)
            accepted = (
                message.quantity > 0
                and message.sku in inventory
                and available >= message.quantity
            )
            if accepted:
                inventory[message.sku] = available - message.quantity
                available = inventory[message.sku]

            outbox.put(
                Result(
                    request_id=message.request_id,
                    accepted=accepted,
                    remaining=available,
                )
            )
        finally:
            inbox.task_done()
~~~

Trong thiết kế này, biến `inventory` **nằm bên trong hàm của thread owner**; caller khác chỉ nhận quyền gọi `inbox.put`. Chúng không giữ tham chiếu tới dict ấy để tự sửa.

**Điểm cần hiểu:** owner không cần khóa riêng quanh biểu thức `inventory[sku] -= quantity` để chống caller khác sửa dict, vì **chỉ một thread được giao quyền cập nhật dict**. `Queue` tự cung cấp cơ chế đồng bộ **các thao tác giao nhận message** theo hợp đồng của nó; bên trong vẫn có đồng bộ, chứ kiến trúc không “loại bỏ mọi khóa”.

### 14.3. Chạy thử theo logic của ví dụ

~~~python
inbox: Queue[Message] = Queue(maxsize=32)
outbox: Queue[Result] = Queue()

worker = Thread(target=owner_loop, args=(inbox, outbox))
worker.start()

inbox.put(Reserve("req-A", "book", 3))
inbox.put(Reserve("req-B", "book", 4))
inbox.put(Stop())

inbox.join()     # Chờ owner đánh dấu tất cả message đã xử lý.
worker.join()    # Chờ thread kết thúc sau Stop.

first = outbox.get()
second = outbox.get()
assert first == Result("req-A", True, 7)
assert second == Result("req-B", True, 3)
~~~

Ví dụ trên dùng **một producer** gửi hai yêu cầu theo thứ tự rõ ràng, một consumer, không có exception trong handler và một queue kết quả **không giới hạn**. Theo các giả định ấy, kết quả lần lượt còn 7 và 3. Đây là **kết quả kỳ vọng từ mã minh họa**, không phải khẳng định đã chạy hoặc kiểm thử trong quá trình viết bài.

### 14.4. Nếu có nhiều caller thì sao?

Khi nhiều producer gọi `inbox.put` đồng thời, owner vẫn xử lý **từng thông điệp được lấy ra**, nhưng **thứ tự liên tác vụ** phụ thuộc thời điểm queue nhận thông điệp. Nếu cần ánh xạ phản hồi về đúng request, phải dùng **`request_id` duy nhất** và một cơ chế dispatch/correlation thích hợp; **không nên giả định caller đầu tiên luôn nhận phần tử đầu tiên của outbox** trong thiết kế nhiều caller.

### 14.5. Những giới hạn của đoạn mã

Mẫu này được giữ nhỏ để thấy ý tưởng ownership. Nếu dùng trong ứng dụng thật cần xử lý thêm:

- Exception trong handler; tránh để owner chết và caller chờ mãi.
- Deadline, timeout và yêu cầu hủy.
- Đóng queue khi có producer còn gửi; không gửi `Stop` quá sớm.
- Mỗi request có một correlation ID và đường phản hồi riêng hoặc dispatcher.
- Idempotency nếu caller có thể gửi lại cùng yêu cầu.
- Bền vững dữ liệu: `inventory` đang ở RAM nên **mất khi process dừng**.
- Kiểm tra quyền, số lượng, giới hạn payload và logging phù hợp.

Điểm cốt lõi vẫn hữu ích: **một nơi nắm mutable state, các nơi khác gửi thông điệp có cấu trúc**.

## 15. Asyncio và reentrancy: một event loop không tự làm quy trình nguyên tử

Trong `asyncio`, nhiều coroutine có thể chạy **đồng thời theo nghĩa đan xen** trên một event loop. Một coroutine có thể **nhường quyền tại `await`**, để coroutine khác tiến hành trước khi nó tiếp tục.

### 15.1. Lost update không cần nhiều OS thread

~~~python
import asyncio

counter = 0

async def increment():
    global counter
    previous = counter
    await asyncio.sleep(0)
    counter = previous + 1

async def main():
    await asyncio.gather(increment(), increment())

asyncio.run(main())
# Trong lịch có cả hai cùng đọc 0 trước khi ghi,
# counter cuối có thể bằng 1 thay vì 2.
~~~

Việc `await asyncio.sleep(0)` ở giữa **đọc** và **ghi** tạo điểm nhường quyền rõ ràng. Dù có thể không có hai Python bytecode được thực hiện cùng lúc trên hai CPU trong event loop đơn, **race condition về thứ tự cập nhật** vẫn tồn tại.

### 15.2. Một owner coroutine qua `asyncio.Queue`

~~~python
import asyncio

async def counter_owner(inbox: asyncio.Queue):
    value = 0
    while True:
        request = await inbox.get()
        try:
            if request is None:
                return
            increment_by, reply_future = request
            value += increment_by
            if not reply_future.cancelled():
                reply_future.set_result(value)
        finally:
            inbox.task_done()

async def demo():
    queue = asyncio.Queue(maxsize=8)
    owner = asyncio.create_task(counter_owner(queue))
    loop = asyncio.get_running_loop()
    first_reply = loop.create_future()
    second_reply = loop.create_future()

    await queue.put((2, first_reply))
    await queue.put((3, second_reply))
    a = await first_reply
    b = await second_reply
    await queue.put(None)
    await queue.join()
    await owner
    return a, b

assert asyncio.run(demo()) == (2, 5)
~~~

Ở đây, chỉ coroutine owner sửa `value`, còn caller chờ phản hồi. `Future` dùng như **đường phản hồi nội bộ cùng event loop**, không phải message đã tuần tự hóa có thể gửi tự do qua mạng hay process.

### 15.3. Cảnh báo về cancellation

Ví dụ dùng một sender và đường đi thành công, chưa mô tả đầy đủ shutdown/cancellation. Trong sản phẩm, caller có thể bị hủy **sau khi owner đã cập nhật state nhưng trước khi caller nhận result**. Khi ấy phía caller không thể mặc định request “chưa được áp dụng” chỉ vì `await` bị hủy.

Một thiết kế hoàn chỉnh cần **request ID, trạng thái hoàn tất, idempotency và chính sách huỷ rõ** để tránh gửi lại làm cập nhật hai lần.

## 16. Thread và process: khác nhau về bộ nhớ chia sẻ

**Thread** trong cùng một process thường chia sẻ **không gian địa chỉ** và nhiều đối tượng trong bộ nhớ theo mô hình ngôn ngữ/runtime. **Process** tách biệt không gian địa chỉ ảo theo cơ chế hệ điều hành, dù có thể chia sẻ dữ liệu qua **shared memory, file mapping và IPC** khi chủ động thiết lập.

| Tiêu chí | Nhiều thread trong một process | Nhiều process |
|---|---|---|
| Không gian địa chỉ | Thường chung | Mặc định tách |
| Truyền object Python | Có thể truyền tham chiếu tới cùng object | Thường cần serialization/copy, hoặc shared memory có chủ đích |
| Cô lập lỗi bộ nhớ | Lỗi native có thể ảnh hưởng cùng process | Thường cô lập tốt hơn giữa process, không tuyệt đối |
| Chi phí trao đổi | Có thể thấp với queue cùng process | IPC/serialization thường tốn thêm |
| Mutable sharing | Rất dễ vô tình chia sẻ | Ít vô tình hơn, nhưng shared memory vẫn có race |
| Tận dụng đa lõi Python | Tùy interpreter, GIL, native extensions | Nhiều process có thể chạy trên nhiều lõi |

### 16.1. Python và GIL

Trong nhiều phiên bản **CPython thông dụng có Global Interpreter Lock (GIL)**, không phải mọi bytecode Python thông thường chạy song song trên nhiều core trong cùng một interpreter. Nhưng:

- GIL **không làm mọi chuỗi thao tác nghiệp vụ thành nguyên tử**.
- I/O và các phần native có thể nhường GIL.
- Có các cấu hình/triển khai CPython và interpreter khác nhau, bao gồm biến thể **free-threaded**, nên không nên lấy GIL làm hợp đồng đúng cho mọi Python.
- Khi cần CPU parallelism, có thể cân nhắc process, native extensions hoặc công cụ chuyên dụng tùy workload.

**Nguyên tắc:** không dùng GIL như phương pháp chứng minh thread-safety của cấu trúc mutable, dù chương trình có vẻ chạy ổn trên một runtime hiện tại.

### 16.2. Process queue có tự tạo dữ liệu bất biến không?

`multiprocessing.Queue` thường **serialize rồi truyền** object qua IPC, khiến bên nhận có **đối tượng độc lập** thay vì cùng một tham chiếu Python tới list ở bộ nhớ process gửi. Điều này có thể giảm alias giữa hai process.

Nhưng:

- Serialization có chi phí CPU và copy/buffer.
- Shared memory có thể được dùng để tránh copy, và khi ấy cần đồng bộ riêng.
- Queue có thể có feeder thread/buffer và những quy tắc shutdown riêng.
- Dữ liệu gửi sau khi được đưa vào queue có thể bị mutate trước khi thực sự serialized theo triển khai, nên phải đọc đúng hợp đồng của API và tránh mutate payload sau send.

Vì vậy, cách an toàn về mặt tư duy vẫn là **tạo payload ổn định trước khi gửi và không sửa payload sau điểm chuyển giao theo giao thức**.

### 16.3. Socket/pipe và ranh giới byte

Khi gửi message qua socket hoặc pipe, một thông điệp cấp ứng dụng phải được mã hóa thành byte theo **định dạng có ranh giới**:

~~~text
Message Reserve("book", 3)
          |
          v
Encode → length-prefix + payload bytes
          |
          v
TCP byte stream
          |
          v
Read exact frame → Decode → Validate
          |
          v
Owner xử lý message
~~~

TCP là byte stream nên **một lần send không tương ứng chắc chắn một lần recv**. Ứng dụng cần protocol framing, giới hạn kích thước, xử lý partial read/write và dữ liệu không tin cậy. Gửi một thông điệp trên mạng **không tự truyền quyền sở hữu của object trong RAM** theo kiểu compile-time borrowing.

## 17. Rust channel và chuyển quyền sở hữu qua thông điệp

Một ví dụ Rust với `std::sync::mpsc` giúp minh họa sự khác biệt giữa **chuyển giá trị** và **chia sẻ mutable reference**:

~~~rust
use std::sync::mpsc;
use std::thread;

fn main() {
    let (sender, receiver) = mpsc::channel::<String>();

    let worker = thread::spawn(move || {
        let message = receiver.recv().expect("channel closed");
        println!("received: {message}");
    });

    let payload = String::from("hello");
    sender.send(payload).expect("send failed");
    // payload không còn được dùng ở đây vì đã move.

    worker.join().expect("worker panicked");
}
~~~

`send(payload)` chuyển quyền sở hữu giá trị `String` vào channel theo hệ kiểu; sender không được sửa lại `payload` qua tên cũ sau move. Bên nhận sở hữu giá trị sau `recv`. Việc chuyển giao **không nhất thiết copy toàn bộ nội dung String**, và bản thân channel vẫn cần **đồng bộ nội bộ**.

### 17.1. Channel không làm mất mọi kiểu chia sẻ

Nếu payload là một **`Arc<Mutex<T>>`**, gửi nó có thể khiến hai nơi tiếp tục chia sẻ một state mutable sau khi clone `Arc`. Channel chỉ truyền một **giá trị**, không tự biến tất cả kiểu payload thành dữ liệu bất biến sâu.

~~~rust
use std::sync::{Arc, Mutex};

let shared = Arc::new(Mutex::new(5));
let another_handle = Arc::clone(&shared);
// Hai Arc cùng tham chiếu một Mutex bảo vệ một giá trị.
~~~

Đây là ví dụ rằng Rust cho phép **chia sẻ có đồng bộ** khi bài toán đòi hỏi; ownership và message passing là những **công cụ thiết kế**, không phải luật cấm mọi dữ liệu chung.

### 17.2. Các kênh có bảo đảm khác nhau

`std::sync::mpsc::channel` là kênh nhiều producer/một consumer, **không giới hạn buffer ở mức API thông thường**. `sync_channel(capacity)` cung cấp buffer hữu hạn; capacity=0 tạo kiểu rendezvous. Thư viện async và các framework khác có thêm kiểu channel riêng với backpressure/shutdown/fairness khác nhau.

Khi dùng ví dụ cho sản phẩm, hãy chọn channel theo:

- Số producer/consumer.
- Bounded hay unbounded.
- Thứ tự và fairness yêu cầu.
- Behavior khi sender/receiver bị drop.
- Khả năng hủy và thời hạn xử lý.

## 18. Khi thông điệp lỗi: gửi, nhận, xử lý và xác nhận

Trong cùng process, một queue có thể mất mọi message khi process crash. Qua mạng, một message có thể:

- Chưa được gửi.
- Đã tới broker nhưng acknowledgement bị mất.
- Đã tới consumer nhưng chưa bắt đầu xử lý.
- Đã cập nhật database nhưng consumer crash trước khi ack.
- Được broker **gửi lại** sau timeout.

Vì vậy không thể suy chỉ từ `send()` trả thành công rằng một hành động nghiệp vụ đã thực hiện **chính xác một lần**.

### 18.1. At-most-once, at-least-once và exactly-once

| Cách giao nhận | Ý tưởng | Điều cần chú ý |
|---|---|---|
| **At-most-once** | Một message có thể không được xử lý; tránh gửi lại theo hợp đồng | Dễ mất yêu cầu nếu có lỗi |
| **At-least-once** | Retry cho tới khi được xác nhận theo cơ chế | Consumer có thể thấy **trùng message** |
| **Exactly-once processing effect** | Hệ thống cố bảo đảm mỗi hành động có **một hiệu ứng nghiệp vụ** | Thường cần phối hợp transaction/deduplication, không chỉ “broker giao đúng một lần” |

Các thuật ngữ giao nhận có thể được nhà cung cấp định nghĩa cho **một ranh giới cụ thể** như broker log hoặc stream processor. Không nên suy một cam kết “exactly-once” ở lớp broker nghĩa là **mọi tác dụng phụ tới CSDL, email và dịch vụ ngoài** cũng xảy ra một lần duy nhất nếu không có giao thức end-to-end.

### 18.2. Idempotency key

Giả sử client gửi `Reserve(request_id="abc", qty=2)`, owner xử lý thành công nhưng response mất. Client gửi lại **cùng request_id**. Nếu owner không nhận diện trùng, kho có thể bị trừ **hai lần**.

Một chính sách tốt là lưu kết quả xử lý theo request ID trong phạm vi thích hợp:

~~~text
Nhận Reserve("abc", 2)
    nếu ID "abc" đã có kết quả:
        trả lại kết quả cũ
        KHÔNG trừ kho lần nữa
    ngược lại:
        kiểm tra tồn kho
        cập nhật tồn kho + lưu kết quả "abc" nguyên tử
        trả kết quả
~~~

Điều kiện **cập nhật tồn kho và ghi dấu request đã xử lý** cần cùng ranh giới nguyên tử/transaction phù hợp. Nếu cập nhật tồn kho xong rồi crash trước khi lưu idempotency key, retry có thể vẫn trừ lại.

### 18.3. Idempotency cũng có phạm vi

Key phải gắn với **đúng ý nghĩa yêu cầu**. Nếu client tái sử dụng `request_id="abc"` cho số lượng khác, server nên kiểm tra nội dung hoặc fingerprint yêu cầu để không trả nhầm kết quả cũ cho một yêu cầu khác.

Danh sách key đã xử lý cũng cần chính sách **thời gian lưu, dung lượng, phân vùng và phục hồi**. Xóa key quá sớm có thể làm một message gửi lại rất muộn được xử lý hai lần.

### 18.4. Timeout không có nghĩa “chưa được làm”

Caller đợi 2 giây rồi timeout. Nhưng owner có thể đã:

1. Nhận message.
2. Commit cập nhật.
3. Trả response nhưng mạng bị gián đoạn.

Đối với caller, trạng thái có thể là **không biết đã commit hay chưa**, không phải chắc chắn thất bại. Muốn retry an toàn phải dùng **request ID/tra cứu trạng thái/transaction** chứ không chỉ gửi lại một yêu cầu không thể phân biệt.

### 18.5. Dead-letter và xử lý lỗi không thể phục hồi

Nếu một thông điệp liên tục gây lỗi vì payload sai schema, retry vô hạn có thể chặn queue. Một hệ thống message broker thường cần chính sách:

- Giới hạn số lần retry.
- Delay/backoff.
- Chuyển sang **dead-letter queue** hoặc trạng thái cần xử lý thủ công.
- Ghi nguyên nhân đủ để điều tra nhưng không rò rỉ dữ liệu nhạy cảm.

Sử dụng dead-letter không tự sửa dữ liệu lỗi; đó là cách **cô lập và quan sát** những trường hợp cần xử lý riêng.

## 19. Thứ tự thông điệp và trạng thái nghiệp vụ

Với một owner nhận các message:

~~~text
SetPrice(100)
ApplyDiscount(10)
~~~

thứ tự xử lý có thể ảnh hưởng kết quả. Nếu `ApplyDiscount(10)` nghĩa là trừ 10 đơn vị tiền khỏi giá hiện tại, thực hiện sau `SetPrice(100)` cho giá **90**; nếu chạy trước trên giá cũ 80 rồi đặt lại 100, kết quả là **100**.

### 19.1. Local FIFO không tự thành global order

Một queue FIFO trong một process có thể bảo đảm thứ tự **message được enqueue vào queue**, nhưng khi nhiều producer hoặc nhiều broker partition:

- Không có một “thứ tự thời gian thật” được áp dụng tự động giữa mọi máy.
- Message có thể trễ hoặc được gửi lại.
- Thứ tự giữa hai khóa có thể không cần giống nhau.
- Hai consumer có thể hoàn tất theo thứ tự khác dequeue.

Hệ thống cần chọn **phạm vi thứ tự**: per account, per user, per aggregate, per partition hay toàn bộ hệ.

### 19.2. Sequence number và version

Một actor quản lý tài khoản có thể duy trì:

~~~text
account_id = "A"
version = 8

Command: Withdraw(amount=10, expected_version=8)
Kết quả:  AccountState(balance=90, version=9)
~~~

Nếu request đến với `expected_version=7`, owner có thể từ chối và yêu cầu client đọc lại trạng thái, tùy hợp đồng. Cách này giúp nhận diện **lệnh được tính trên snapshot cũ**, nhưng không tự bảo đảm toàn bộ message đến đúng thứ tự; phiên bản chỉ là **công cụ kiểm tra điều kiện**.

### 19.3. Commutativity: khi thứ tự không quan trọng

Hai thao tác **giao hoán** nếu đổi thứ tự vẫn cho cùng kết quả theo một mô hình:

\[
f(g(S))=g(f(S)).
\]

Ví dụ, trên số nguyên không tràn và không có điều kiện giới hạn, `increment(+2)` và `increment(+3)` giao hoán vì tổng đều tăng 5. Nhưng hai yêu cầu **trừ tồn kho có điều kiện không được âm** có thể không giao hoán về **kết quả chấp nhận của từng request**, dù tổng số cuối có vẻ tương tự trong trường hợp đều đủ hàng.

Nhận biết thao tác giao hoán giúp thiết kế **song song hóa theo partition** hoặc cơ chế merge trong hệ thống phân tán. Nhưng phải xét **toàn bộ kết quả quan sát**, không chỉ một trường số học.

### 19.4. Causality và correlation

Message B có thể được gửi **sau khi** đã nhận kết quả của message A:

~~~text
SubmitOrder(A) → OrderAccepted(A)
                        |
                        v
                 RequestPayment(A)
~~~

Quan hệ **happens-before/causality** này có ý nghĩa nghiệp vụ. Nếu message B được xử lý khi A chưa có trạng thái phù hợp, hệ thống cần **chờ, retry, kiểm tra version hoặc từ chối có lý do**. Không thể thay thế yêu cầu quan hệ nhân quả bằng “mọi message có timestamp”.

## 20. So sánh lock, atomic, snapshot và message passing

Không có chiến lược nào thắng mọi bài toán.

| Cách tiếp cận | Ai được đọc/ghi? | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|---|
| **Mutex/lock** | Nhiều thread, một writer trong critical section | Linh hoạt, ít copy | Deadlock, lock contention, phạm vi lock sai |
| **Atomic variable/CAS** | Nhiều thread dùng thao tác nguyên tử theo mô hình bộ nhớ | Tốt cho cập nhật đơn giản | Thuật toán phức tạp, retry, ABA, ordering |
| **Immutable snapshot** | Nhiều reader dùng phiên bản không đổi | Đọc ổn định, ít khóa đọc | Công bố phiên bản, copy/GC, concurrent writer vẫn cần phối hợp |
| **Ownership/borrowing** | Một owner hoặc quyền truy cập được kiểm soát | Giảm alias ghi, dễ lý luận | Vòng đời, handoff, design constraint |
| **Single-writer actor** | Owner duy nhất ghi state; caller gửi message | Ranh giới trách nhiệm rõ | Nút cổ chai, queue, shutdown, failure |
| **Database transaction** | DB kiểm soát cập nhật trong phạm vi transaction | Atomicity/isolation/durability theo cấu hình | Chi phí, tranh chấp và lỗi giao dịch phân tán |

### 20.1. Lock không phải “thiết kế xấu”

Với một bộ đếm đơn giản trong cùng process, sử dụng lock có thể là giải pháp **ngắn, dễ kiểm chứng**:

~~~python
from threading import Lock

class Counter:
    def __init__(self):
        self._value = 0
        self._lock = Lock()

    def increment(self) -> int:
        with self._lock:
            self._value += 1
            return self._value

    def value(self) -> int:
        with self._lock:
            return self._value
~~~

Theo giao diện lớp trên, mọi truy cập vào `_value` đều đi qua lock. Điều này đủ phù hợp cho một ví dụ cập nhật bộ đếm nội bộ. Không cần xây hẳn actor khi một mutex nhỏ, không bị contended và dễ bảo trì đã giải quyết bài toán.

Nhưng nếu code khác còn có quyền sửa `counter._value` trực tiếp, tính đúng không còn được bảo đảm bởi thiết kế API mong muốn. **Ownership được bảo vệ bằng giao diện và kỷ luật truy cập**.

### 20.2. Khi lock tạo deadlock

~~~text
Thread A: giữ lock X, chờ lock Y
Thread B: giữ lock Y, chờ lock X
~~~

Nếu cả hai giữ tài nguyên trong khi chờ tài nguyên của nhau và không có cơ chế giải tỏa, hệ thống có thể **deadlock**. Một biện pháp thường dùng là **thứ tự khóa toàn cục**: luôn lấy X trước Y.

Message passing có thể giảm việc chia sẻ mutex nhưng **không xóa deadlock**: actor A có thể chờ trả lời từ B trong khi B lại chờ A; hoặc queue bị lấp đầy khiến các bên giữ tài nguyên và chờ vòng tròn.

### 20.3. Atomics và memory ordering

Một atomic increment có thể giải quyết cập nhật bộ đếm đơn giản mà không dùng lock. Nhưng hệ thống có nhiều trường liên quan như `balance` và `version` cần thay đổi cùng nhau không tự được giải quyết chỉ bởi **mỗi trường là atomic riêng**.

Các mô hình bộ nhớ có những khái niệm như **relaxed, acquire, release, sequential consistency**, với cách ánh xạ khác nhau theo ngôn ngữ/ISA. Khi thiết kế thuật toán lock-free, cần hiểu rõ **happens-before, visibility và ordering**, không chỉ hỏi một lệnh CPU có “atomic” hay không.

### 20.4. Lock granularity

Một lock toàn cục dễ hiểu nhưng có thể làm các thao tác độc lập phải chờ nhau. Một lock cho từng tài khoản/partition tăng song song hóa nhưng làm thao tác nhiều khóa phức tạp hơn.

Tương tự, một owner duy nhất đơn giản hơn nhiều owner, nhưng có thể bị giới hạn thông lượng. **Phân chia ownership và phân chia khóa** đều là quyết định về **ranh giới nhất quán và mức tranh chấp**.

### 20.5. Tránh “giữ lock rồi gửi message đồng bộ”

Một mẫu nguy hiểm:

~~~text
Thread A:
    lock(X)
    gửi yêu cầu tới B và chờ B phản hồi
    unlock(X)

Thread B:
    cần lock(X) để trả lời A
~~~

A đang giữ lock cần thiết cho B, còn A lại đợi B: có thể deadlock. Nếu cần giao tiếp khi đang giữ tài nguyên, thiết kế phải xét **chu trình phụ thuộc**; tốt hơn thường là ghi nhận quyết định nhỏ trong lock, sau đó phát yêu cầu ngoài critical section theo một giao thức nhất quán.

## 21. Công bố dữ liệu và mô hình bộ nhớ

Giả sử thread A tạo:

~~~text
obj.field1 = 10
obj.field2 = "ready"
publish obj
~~~

Thread B nhận một tham chiếu tới obj. Để B quan sát object đã được khởi tạo đúng theo ngữ nghĩa ngôn ngữ, cần một cơ chế **safe publication/happens-before** phù hợp.

### 21.1. “Bất biến” không tự cung cấp hàng rào bộ nhớ

Dù A không sửa `obj` **sau** khi công bố, việc công bố tham chiếu thiếu đồng bộ có thể vi phạm hợp đồng memory visibility của một số ngôn ngữ. Cách giao an toàn có thể là:

- Gửi qua **thread-safe queue/channel** có bảo đảm đồng bộ.
- Ghi tham chiếu vào **atomic** với memory ordering thích hợp.
- Dùng **lock/condition variable** để điều phối công bố.
- Sử dụng **thread start/join** hoặc các cơ chế khác theo memory model.

Không nên tự phát minh một cờ `ready = True` là biến thường rồi khẳng định mọi core khác sẽ quan sát đúng nội dung mà không cần cơ chế đồng bộ.

### 21.2. Visibility, atomicity và order là các câu hỏi khác nhau

- **Visibility:** bên đọc có thấy cập nhật không?
- **Atomicity:** thao tác có bị quan sát như một phần của nhiều cập nhật xen kẽ không?
- **Ordering:** các cập nhật có được quan sát theo quan hệ thứ tự bắt buộc không?

Một thao tác có thể nguyên tử ở mức một biến nhưng **không bảo đảm** những trường khác đã được nhìn thấy đúng thứ tự. Khi cần công bố nhiều trường có tính nhất quán, snapshot bất biến cộng với **cơ chế publish thích hợp** thường dễ lập luận hơn việc cập nhật nhiều trường tại chỗ.

### 21.3. Read-copy-update (RCU) ở mức ý tưởng

Trong nhiều hệ thống hiệu năng cao, **read-copy-update** là một họ kỹ thuật cho phép reader đọc một cấu trúc gần như không cần khóa đọc, còn writer tạo/đổi cấu trúc hoặc con trỏ và trì hoãn thu hồi phiên bản cũ cho đến khi các reader cũ không còn dùng nó.

~~~text
Reader 1 ──> Version A
Reader 2 ──> Version A
Writer tạo Version B
Publish B
Reader 3 ──> Version B
Đợi các reader cũ rời vùng đọc → thu hồi A
~~~

Đây là **mô hình khái niệm**, không phải chỉ dẫn tự triển khai RCU bằng một phép gán pointer. Cơ chế thật cần giải quyết **memory ordering, lifetime, grace period và reclamation**, thường phụ thuộc runtime/kernel.

### 21.4. Read-mostly workloads

Immutable snapshots, RCU hoặc copy-on-write đặc biệt hữu ích khi:

- **Đọc rất nhiều, cập nhật ít**.
- Reader cần một góc nhìn ổn định trong khoảng thời gian ngắn.
- Có thể chấp nhận phiên bản cũ tồn tại trong khi bản mới được công bố.

Nếu update mỗi microsecond trên một cấu trúc rất lớn, chi phí tạo phiên bản, memory churn và thu hồi object có thể cao hơn việc dùng **một cấu trúc mutable với đồng bộ phù hợp**.

## 22. Cơ sở dữ liệu: MVCC như một hình thức đọc theo phiên bản

**Multi-Version Concurrency Control (MVCC)** là họ kỹ thuật cho phép nhiều transaction quan sát những phiên bản dữ liệu theo chính sách isolation, thay vì luôn cập nhật đè trực tiếp một bản duy nhất trong mọi tình huống.

Ví dụ logic:

~~~text
Row "stock" version 10: remaining=10
Transaction A đọc snapshot phiên bản 10
Transaction B cập nhật ra version 11: remaining=8
Transaction A có thể vẫn đọc version 10 trong phạm vi snapshot của nó
~~~

Điều này giống ý tưởng **snapshot bất biến**: reader có thể không bị ảnh hưởng ngay bởi writer đang công bố phiên bản mới.

### 22.1. MVCC không tự ngăn mọi anomaly

Hai transaction có thể:

1. Cùng đọc `remaining=10`.
2. Cùng tính hai bản cập nhật khác nhau.
3. Cố ghi kết quả.

DB có thể ngăn hoặc cho phép một số kiểu **lost update, write skew, phantom** tùy **isolation level, câu lệnh cập nhật và cơ chế kiểm tra xung đột**. Không nên nói “dùng MVCC” đồng nghĩa “mọi transaction được tuần tự hóa tuyệt đối”.

### 22.2. Bản cập nhật có điều kiện

Ví dụ SQL khái niệm:

~~~sql
UPDATE inventory
SET remaining = remaining - 3,
    version = version + 1
WHERE sku = 'book'
  AND remaining >= 3
  AND version = 10;
~~~

Nếu **một hàng** được cập nhật theo hợp đồng DB phù hợp, phiên bản được tăng và tồn kho giảm trong cùng một thao tác SQL. Nếu **không hàng nào** được cập nhật, caller phải xét khả năng **thiếu hàng, version đã đổi hoặc khóa không tồn tại** rồi quyết định xử lý.

Không thay đoạn SQL này bằng chuỗi `SELECT remaining` ở một connection, tính toán trong ứng dụng, rồi `UPDATE remaining=...` ở một connection khác mà giả định không thể có concurrent writer.

### 22.3. Event sourcing và immutable event

Một hệ thống có thể lưu **chuỗi sự kiện bất biến**:

~~~text
StockInitialized(10)
StockReserved(2)
StockReserved(3)
~~~

Trạng thái hiện tại được **dựng lại từ sự kiện** theo một hàm gấp (*fold/reduce*) có thứ tự, ví dụ từ 10 → 8 → 5. Event sourcing không đồng nhất với CQRS hay actor, dù chúng có thể kết hợp.

Lưu sự kiện không tự giải quyết:

- Chấp nhận hai command cạnh tranh ra sao?
- Đảm bảo mỗi event được append đúng ngữ nghĩa như thế nào?
- Đọc event từ nhiều partition cần thứ tự gì?
- Schema thay đổi thế nào qua thời gian?
- External side effects có idempotent không?

**Immutable history giúp tái hiện và kiểm toán**, nhưng phần quyết định **event nào được ghi và theo thứ tự nào** vẫn cần đồng bộ/transaction thích hợp.

## 23. Trong mạng phân tán: owner, leader và nguy cơ split-brain

Trong một process, “chỉ thread X ghi state” có thể là một quy tắc dễ kiểm chứng. Khi có nhiều máy, muốn mỗi bản ghi/partition có một **leader/owner**, hệ thống còn phải xử lý:

- Mất kết nối mạng hoặc network partition.
- Chậm heartbeat hoặc đồng hồ không đồng bộ.
- Leader cũ tưởng mình vẫn là owner.
- Leader mới được bầu trong khi leader cũ chưa dừng.
- Ghi chồng chéo và thứ tự replica khác nhau.

### 23.1. Split-brain

~~~text
         Mất kết nối
Node A ----------------X---------------- Node B
  |                                         |
  +-- "Tôi là leader"                      +-- "Tôi là leader"
          |                                          |
      Cả hai cố ghi cùng dữ liệu → nguy cơ xung đột
~~~

Một hệ thống cần **giao thức ownership/consensus/fencing** tùy yêu cầu, không chỉ “bầu chủ mới” rồi kỳ vọng chủ cũ ngừng ngay.

### 23.2. Fencing token

Một kỹ thuật là cấp **số thế hệ tăng dần** khi chuyển quyền sở hữu:

~~~text
Old owner: token = 41
New owner: token = 42

Storage từ chối thao tác ghi có token cũ 41
trong khi owner mới 42 đã được chấp nhận.
~~~

Điều kiện mấu chốt: **tài nguyên đích phải kiểm tra và thực thi fencing token một cách đáng tin cậy**, không chỉ owner tự so sánh số trong RAM. Bản thân token không bảo đảm an toàn nếu storage không có cơ chế từ chối writer cũ.

### 23.3. Sharding và vấn đề cross-shard

Phân vùng theo `user_id` cho phép nhiều owner ghi các user khác nhau song song. Nhưng thao tác “chuyển 100 từ user A sang B” có thể đụng **hai shard**:

~~~text
Shard A: trừ 100
Shard B: cộng 100
~~~

Nếu A commit rồi B thất bại, tổng tài sản bị sai theo nghiệp vụ nếu không có cơ chế bảo đảm. Hệ thống có thể cần **distributed transaction**, saga/compensation, escrow hoặc một thiết kế ledger có quyền sở hữu thích hợp. Actor/message passing không tự biến hai thao tác độc lập thành **atomic transfer**.

### 23.4. “Không chia sẻ bộ nhớ” không nghĩa “không chia sẻ trạng thái”

Hai dịch vụ không cùng một heap nhưng đều cập nhật **một database** thì vẫn **chia sẻ trạng thái logic**. Thay thread bằng process, queue hoặc service không tự loại bỏ race ở **nơi lưu dữ liệu chung**.

Phải xác định chính xác **điểm ghi có thẩm quyền** và **giao thức phối hợp** qua mọi tầng của hệ thống.

## 24. Độ phức tạp và giới hạn hiệu năng

Đánh giá một thiết kế concurrent cần xét:

| Đại lượng | Ý nghĩa |
|---|---|
| **Throughput** | Số message/công việc xử lý thành công mỗi giây |
| **Latency** | Thời gian từ khi yêu cầu được gửi tới khi nhận kết quả |
| **Queue depth** | Số yêu cầu đang chờ |
| **Contention** | Thời gian tranh chấp lock, owner hoặc tài nguyên |
| **Copy/serialize cost** | Chi phí tạo payload, mã hóa và sao chép |
| **Memory retention** | Bộ nhớ giữ các phiên bản snapshot/message |
| **Failure recovery** | Chi phí replay, retry, deduplication, checkpoint |

### 24.1. Giới hạn của single-writer

Nếu một owner cần trung bình \(t\) giây CPU/thời gian xử lý không chồng lấp cho một message, thông lượng tối đa lý tưởng của **một owner tuần tự** khoảng:

\[
\mu\lesssim \frac{1}{t}.
\]

Ví dụ mỗi message cần 2 ms xử lý độc quyền thì một owner tuần tự có chặn trên lý tưởng khoảng **500 message/giây**, bỏ qua overhead và chờ I/O. Nếu owner có thể thực hiện I/O bất đồng bộ xen kẽ, mô hình chi phí chi tiết phải xét phần việc **thực sự cần tuần tự hóa** thay vì lấy một \(t\) tổng mơ hồ.

### 24.2. Copying có thể là chi phí trội

Nếu mỗi request phải copy một payload \(s\) byte, với \(n\) request, tổng byte được copy có thể cỡ \(\Theta(ns)\) trong thiết kế copy tuyến tính, chưa tính cache/memory allocation.

Nếu xử lý chỉ cần một trường nhỏ trong dữ liệu bất biến lớn, có thể cân nhắc **structural sharing, zero-copy read-only views, memory mapping hoặc serialization tối ưu** trong điều kiện bảo vệ lifetime đúng. “Zero-copy” không có nghĩa “không có chi phí”, cũng không tự làm dữ liệu mutable an toàn khi cùng đọc/ghi.

### 24.3. Amdahl và phần việc tuần tự

Giả sử tỷ lệ \(p\) công việc có thể song song hóa và phần còn lại phải chạy tuần tự, tốc độ tăng lý tưởng trên \(N\) đơn vị xử lý theo định luật Amdahl:

\[
Speedup(N)\le\frac{1}{(1-p)+p/N}.
\]

Nếu \(p=0{,}8\) và \(N=8\):

\[
Speedup(8)\le\frac{1}{0{,}2+0{,}8/8}
=\frac{1}{0{,}3}\approx3{,}33.
\]

Đây là **chặn theo mô hình đơn giản**, không dự báo tốc độ một hệ actor cụ thể. Phần việc tuần tự, giao tiếp message, serialization và I/O có thể khiến speedup thực thấp hơn.

### 24.4. Đừng chỉ đo throughput

Một queue không giới hạn có thể **giữ throughput của producer cao** trong vài phút trong khi consumer không theo kịp, nhưng latency của request ở cuối hàng đợi tăng mạnh. Đánh giá đầy đủ nên có **p50/p95/p99 latency, queue depth, reject count, error rate, CPU/memory và thời gian khôi phục** theo tải.

### 24.5. Tính đúng trước, tối ưu có căn cứ sau

Một thiết kế dùng **một mutex đơn giản** có thể nhanh hơn/đúng hơn một mạng actor phức tạp cho cùng một bộ đếm nhỏ. Ngược lại, một hệ xử lý hàng nghìn đơn hàng với nhiều bước I/O có thể hưởng lợi từ việc tách owner, message và queue.

Chọn công cụ theo **độ phức tạp giao thức, phạm vi dữ liệu chia sẻ, mục tiêu latency/throughput và nhu cầu phục hồi**, không theo khẩu hiệu “lock-free luôn tốt hơn” hay “actor luôn nhanh hơn”.

## 25. Liên hệ hệ điều hành, mạng và ứng dụng thực tế

### 25.1. Scheduler không biết toàn bộ bất biến nghiệp vụ

Hệ điều hành quyết định khi nào một thread/process được chạy, có thể tạm dừng ở nhiều điểm. CPU có thể thực hiện các load/store và phép toán đúng theo ISA, nhưng **scheduler không biết** rằng hai lệnh của ứng dụng phải thuộc cùng giao dịch “trừ tồn kho”.

~~~text
Thread A: read(stock=10) ------ compute(8) ------ write(8)
Thread B: ------- read(stock=10) ------ compute(7) ------ write(7)
~~~

Lỗi tồn kho là vấn đề **phối hợp trạng thái**, không nhất thiết là CPU cộng/trừ sai. Muốn bảo vệ bất biến, ứng dụng phải dùng **lock, atomic operation, transaction hoặc owner** thích hợp.

### 25.2. IPC và message passing

Hệ điều hành cung cấp nhiều cơ chế **inter-process communication (IPC)**:

| Cơ chế | Mô hình giao tiếp | Chi tiết đáng nhớ |
|---|---|---|
| **Pipe** | Luồng byte một chiều theo giao diện | Cần framing nếu có bản ghi |
| **Unix domain socket** | Giao tiếp giữa process trên cùng máy | Có thể dùng stream/datagram, có cơ chế gửi FD trên nền tảng hỗ trợ |
| **TCP socket** | Luồng byte qua mạng hoặc loopback | Không bảo tồn ranh giới message |
| **Shared memory** | Nhiều process ánh xạ cùng vùng nhớ | Cần đồng bộ và lifetime/ownership rõ |
| **Message queue** | Gửi/nhận đơn vị message theo giao thức | Thứ tự, buffer, độ bền phụ thuộc API/engine |

**Chỉ đặt dữ liệu vào IPC không làm nó an toàn theo nghĩa nghiệp vụ.** Nếu bên nhận nhận một message có dữ liệu sai, xử lý hai lần hoặc cập nhật DB ngoài transaction, lỗi vẫn xảy ra.

### 25.3. FD là tài nguyên có ownership

Một file descriptor hoặc socket handle cũng cần quyền sở hữu rõ:

- Ai có quyền đóng?
- Có được truyền cho một process khác không?
- Khi chuyển giao, sender còn được dùng không?
- Khi một reader đang chờ dữ liệu, việc đóng tài nguyên xử lý thế nào?

Ownership không chỉ áp dụng cho **dữ liệu trong RAM**, mà còn áp dụng cho **vòng đời tài nguyên hệ điều hành**. Một ví dụ lỗi phổ biến: hai thành phần đều tưởng mình sở hữu cùng một FD rồi cùng đóng, khiến bên còn lại vô tình sử dụng số FD đã được kernel tái cấp cho tài nguyên khác.

### 25.4. Mạng và tính “ổn định” của thông điệp

Khi serialize một payload:

~~~text
Snapshot dữ liệu → Encode → Bytes → Send
                                    |
                               TCP/network
                                    |
                           Decode → Message
~~~

Payload nên được **đóng băng về nội dung** trong khoảng thời gian encode/đưa vào bộ đệm. Nếu producer sửa list trong lúc serializer đang duyệt, có thể nhận một gói dữ liệu không nhất quán hoặc lỗi runtime. Tốt hơn hãy tạo snapshot/DTO bất biến trước khi encode.

### 25.5. Tác vụ bất đồng bộ và truyền dữ liệu

Trong một service tải dữ liệu từ mạng, ta có thể thiết kế pipeline:

~~~text
Network Reader ── immutable PacketInfo ──> Parser
      |
      v
  payload bytes ──> Decoder ── immutable Record ──> Storage Owner
~~~

Nếu các stage chỉ trao **giá trị bất biến** hoặc **chuyển quyền sở hữu buffer**, mỗi stage có thể được kiểm thử riêng và tránh việc hai stage cùng sửa một buffer khi chưa xử lý xong.

### 25.6. Database là một owner hoặc một bộ điều phối cập nhật

Một database có transaction có thể đóng vai trò nơi **có thẩm quyền commit** thay đổi. Ứng dụng có thể dùng actor để gom yêu cầu, nhưng nếu còn service khác ghi trực tiếp vào DB, actor **không còn là single writer toàn cục**.

Thiết kế phải nêu rõ: **owner của state cục bộ**, **owner của row DB**, **owner của event log**, và **ai được phép cập nhật mỗi loại**. Không được đánh đồng “mỗi process có một actor” với “chỉ một writer cho toàn bộ dữ liệu hệ thống”.

## 26. Ví dụ thiết kế: dịch vụ ghi nhận đơn đặt hàng

Hãy ghép ba hướng tư duy vào một kịch bản có nhiều người dùng.

**Yêu cầu nghiệp vụ:**

1. Khách hàng gửi yêu cầu đặt số lượng \(q>0\).
2. Tồn kho không được âm.
3. Mỗi request ID chỉ được chấp nhận/từ chối theo một kết quả nhất quán trong cửa sổ idempotency.
4. Nhiều người dùng có thể gửi yêu cầu đồng thời.
5. Dữ liệu cần được phục hồi sau crash.

### 26.1. Tách command, state và result

~~~text
ReserveCommand(
    request_id="r-100",
    sku="book",
    quantity=2
)

InventoryState(
    sku="book",
    remaining=10,
    version=7
)

ReserveResult(
    request_id="r-100",
    accepted=true,
    remaining=8,
    version=8
)
~~~

Command và result nên có **schema rõ ràng**, tránh chuyển một dict dùng chung mà caller có thể mutate tùy ý sau khi gửi.

### 26.2. Một reducer thuần cho quyết định cục bộ

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Stock:
    remaining: int
    version: int

@dataclass(frozen=True)
class Decision:
    accepted: bool
    stock: Stock
    reason: str

def decide_reservation(stock: Stock, quantity: int) -> Decision:
    if quantity <= 0:
        return Decision(False, stock, "INVALID_QUANTITY")
    if stock.remaining < quantity:
        return Decision(False, stock, "OUT_OF_STOCK")
    return Decision(
        True,
        Stock(stock.remaining - quantity, stock.version + 1),
        "ACCEPTED",
    )

assert decide_reservation(Stock(10, 7), 2).stock == Stock(8, 8)
assert decide_reservation(Stock(1, 7), 2).stock == Stock(1, 7)
~~~

Hàm quyết định này **không ghi DB**, vì vậy rất dễ kiểm thử các đầu vào. Bản `Stock` ban đầu không bị mutate; quyết định trả trạng thái mới nếu yêu cầu được chấp nhận.

### 26.3. Commit phải có ranh giới nguyên tử

Khi xử lý command:

~~~text
1. Kiểm tra request ID đã có kết quả trong kho bền vững chưa.
2. Đọc trạng thái hiện tại trong phạm vi giao dịch phù hợp.
3. Chạy decide_reservation trên snapshot hợp lệ.
4. Nếu chấp nhận: cập nhật stock + version.
5. Lưu kết quả/idempotency record trong cùng giao dịch.
6. Commit.
7. Trả response; nếu trả lỗi mạng, client có thể hỏi lại bằng cùng ID.
~~~

Các bước chỉ là **giao thức khái niệm**. Trong một DB thật phải sử dụng isolation/locking/conditional update thích hợp để ngăn hai transaction đồng thời đều commit dựa trên cùng version. Nếu còn phát event ra message broker, cần cân nhắc **transactional outbox** hoặc cơ chế nhất quán giữa DB và broker, không tự cho rằng một commit DB đã đồng thời gửi message ra mạng.

### 26.4. Producer, queue và owner

~~~text
HTTP/API clients
    |
    +--> Validate/authenticate
            |
            v
       Bounded queue
            |
            v
   Inventory owner/shard
            |
            +--> DB transaction + request_id
            |
            +--> Result immutable
                      |
                      v
                  API response
~~~

**Queue trong RAM** giúp điều phối tải nhưng không thay thế durable transaction. Nếu process chết sau khi API đã xác nhận nhận yêu cầu mà command chưa được lưu bền, cần một cơ chế **durable inbox/outbox hoặc cam kết API khác** để không làm mất request.

### 26.5. Scale theo SKU nhưng giữ bảo đảm từng SKU

Với rất nhiều SKU, ta có thể phân vùng các request theo `sku`:

~~~text
hash(sku) % partitions → owner của partition
~~~

Tất cả yêu cầu cho cùng SKU đi tới **một nơi quyết định thứ tự** trong phạm vi partition. Yêu cầu cho SKU khác có thể được xử lý song song.

Nhưng nếu một đơn hàng cần **giữ đồng thời nhiều SKU**, phân vùng đơn lẻ không tự tạo một transaction liên SKU. Phải thiết kế **reserve/commit/cancel**, giao dịch DB chung hoặc giao thức nhiều owner phù hợp.

### 26.6. Các kịch bản lỗi phải kiểm thử

| Kịch bản | Hành vi mong muốn |
|---|---|
| Hai request cạnh tranh 8 và 7 trên kho 10 | Không được chấp nhận cả hai nếu dẫn tới âm tồn kho |
| Retry cùng request ID sau timeout | Không trừ hàng hai lần |
| Hai request khác ID cùng nội dung | Được xem là hai yêu cầu độc lập trừ khi hợp đồng khác |
| Payload bị sửa sau khi enqueue | Không ảnh hưởng thông điệp đã chấp nhận |
| Queue đầy | API phản hồi bận/áp dụng backpressure theo hợp đồng |
| Owner crash sau commit trước response | Retry lấy lại kết quả đã lưu |
| Event tới hai lần | Consumer idempotent hoặc có deduplication thích hợp |
| Đọc snapshot cũ | Kiểm tra version/transaction ở điểm commit |
| Mất kết nối giữa hai shard | Không kết luận giao dịch đa shard đã nguyên tử chỉ vì mỗi owner đúng |

### 26.7. Quan sát hệ thống

Các chỉ số quan trọng:

- Tỷ lệ chấp nhận/từ chối theo lý do.
- Queue depth, thời gian chờ, tỷ lệ bị backpressure.
- Độ trễ từ nhận command tới commit.
- Số xung đột version và retry.
- Tỷ lệ nhận message trùng và dedup hit.
- Số lần failover owner/shard.
- Kết quả đối soát **tồn kho không âm** và các bất biến nghiệp vụ.

Quan sát theo **request ID và version** giúp điều tra một kết quả, nhưng không đưa mọi dữ liệu nhạy cảm vào log mà thiếu bảo vệ.

## 27. Chọn một thiết kế giảm chia sẻ theo từng bước

Khi phân tích chương trình đồng thời, hãy đi theo trình tự:

**Bước 1 — Liệt kê những trạng thái mutable.** Ví dụ cache, bộ đếm, session, tài khoản, queue, file descriptor và DB rows.

**Bước 2 — Liệt kê ai đang giữ tham chiếu.** Thread/process/module/service nào có thể đọc hoặc sửa? Có alias không chủ ý không?

**Bước 3 — Viết bất biến nghiệp vụ.** Ví dụ `remaining >= 0`, `sum_balances = constant`, “mỗi request chỉ tạo một hiệu ứng”, “cấu hình version nhất quán”.

**Bước 4 — Chọn phạm vi bất biến.** Dữ liệu nào có thể chuyển thành **value object/snapshot immutable**? Trường nào cần mutable nội bộ vì hiệu năng?

**Bước 5 — Chọn owner của từng phần trạng thái.** Một thread, actor, shard, transaction DB hay tài nguyên có khóa? Có chỗ ghi khác đi vòng qua owner không?

**Bước 6 — Chọn giao thức giữa owner và caller.** Command, query, event; schema; version; request ID; loại phản hồi; timeout.

**Bước 7 — Xác định thứ tự và đồng bộ.** Phạm vi FIFO nào cần; có phải bảo toàn causal order không; phải dùng transaction/CAS nào tại điểm commit?

**Bước 8 — Giới hạn bộ đệm.** Queue bounded hay unbounded; chính sách khi đầy; consumer chết thì ai khôi phục; có mất message không?

**Bước 9 — Quy định lỗi và retry.** Phân biệt `rejected`, `failed`, `timed out`, `unknown commit status`; thiết kế idempotency và dead-letter.

**Bước 10 — Kiểm thử nhiều lịch xen kẽ.** Chủ động ép delay ở những điểm nhạy cảm, gửi nhiều producer, gửi trùng, hủy giữa chừng, làm owner crash khi commit.

**Bước 11 — Đo chi phí.** Thời gian copy payload, serialization, lock contention, queue depth, throughput, p95/p99 latency, GC và bộ nhớ giữ snapshot.

**Bước 12 — Rà soát khi mở rộng sang nhiều máy.** Single owner logic có vẫn là một không; có fencing/lease/consensus; các transaction liên shard giải quyết ra sao?

### 27.1. Ma trận lựa chọn theo tình huống

| Tình huống | Cách tiếp cận thường hữu ích | Điều vẫn phải giải quyết |
|---|---|---|
| Cấu hình đọc nhiều, ít cập nhật | Immutable snapshot + safe publication | Thu hồi phiên bản, versioning |
| Bộ đếm nhỏ trong một process | Mutex hoặc atomic | Memory ordering, tính đúng thao tác |
| Hàng nghìn yêu cầu tới một tập trạng thái | Partitioned single-writer + bounded queues | Nút cổ chai, thứ tự per key |
| Dòng xử lý ảnh/video lớn | Chuyển ownership buffer, tránh copy khi an toàn | Lifetime, RAM, backpressure |
| Công việc CPU độc lập | Process/thread pool tùy runtime | Chi phí phân chia, tổng hợp kết quả |
| Giao dịch tài khoản | Transaction DB + conditional update | Isolation, retry, cross-account |
| Hệ phân tán nhiều node | Leader/partition, durable messages, fencing | Split-brain, replay, nhất quán |
| Event audit | Immutable events + append-only log | Thứ tự, durability, deduplication |
| UI state đa luồng | UI thread owner + event/message | Không block UI, cancellation |

### 27.2. Những rủi ro lộ ra khi review mã

| Mùi lỗi | Vì sao đáng nghi | Hướng kiểm tra |
|---|---|---|
| Hàm trả về dict mutable nội bộ của owner | Caller có thể sửa ngầm | Trả snapshot/DTO bất biến |
| `frozen=True` chứa list | Bất biến nông | Chuyển list thành tuple hoặc copy |
| Sender mutate payload sau `queue.put` | Consumer có thể thấy bản thay đổi | Copy/đóng băng/chuyển ownership có kỷ luật |
| Handler giữ snapshot qua `await` | State có thể đổi khi coroutine khác chạy | Kiểm tra lại version hoặc dùng giao thức |
| `read version` rồi `write` riêng | Không phải CAS/transaction | Atomic conditional commit |
| Queue không giới hạn | Tăng RAM khi tải đến cao | Bounded queue/backpressure |
| Retry không request ID | Có thể cập nhật trùng | Idempotency key + commit nguyên tử |
| Actor gọi actor khác rồi chờ vòng tròn | Deadlock logic | Bỏ chu kỳ chờ hoặc đổi giao thức |
| Mọi SKU do một actor quản lý | Giới hạn thông lượng | Phân vùng theo khóa nếu bất biến cho phép |
| Có service ghi DB ngoài owner | Vi phạm single-writer | Định nghĩa thẩm quyền tại DB/route ghi |
| Dùng mutable singleton cho “shared config” | Reader có thể thấy trạng thái nửa chừng | Immutable snapshot + safe publication |
| Dùng `threading.Lock` quanh I/O chậm | Critical section dài | Rút ngắn/đổi thứ tự, nhưng giữ đúng bất biến |
| Xem timeout như thất bại chắc chắn | Có thể đã commit | Status lookup/idempotent retry |
| Dùng GIL như chứng minh thread safety | Sai phạm vi ngôn ngữ/runtime | Xét atomicity và giao thức rõ ràng |

### 27.3. Phản ví dụ quan trọng: bất biến dữ liệu nhưng vẫn sai

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Account:
    balance: int

snapshot = Account(100)
a_result = Account(snapshot.balance - 30)
b_result = Account(snapshot.balance - 50)
~~~

Hai kết quả đều bất biến, nhưng nếu ứng dụng công bố `a_result` rồi **ghi đè** bằng `b_result` mà không kiểm tra version, số dư cuối là **50** thay vì **20** trong tình huống hai lệnh rút đều được chấp nhận. Bất biến giúp dữ liệu **không bị mutate bí mật**, không bảo đảm **mọi thay đổi cạnh tranh đều được hợp nhất đúng**.

### 27.4. Phản ví dụ quan trọng: truyền thông điệp nhưng vẫn sai

~~~text
Client gửi Withdraw(30) đến AccountActor.
Actor cập nhật balance=70 và reply thành công.
Reply bị mất.
Client retry Withdraw(30) với request ID mới.
Actor cập nhật balance=40.
~~~

Actor đã tuần tự hóa chính xác hai message; lỗi nằm ở **giao thức retry**: một hành động nghiệp vụ bị biến thành **hai command độc lập**. Cần giữ **cùng idempotency key** và bảo vệ hiệu ứng ở ranh giới commit.

## 28. Bài tập vận dụng

Hãy giải từng bài trước khi xem phần đáp án. Các ví dụ lập luận dựa trên **những giả định ghi rõ trong đề**; không tự suy diễn rằng mỗi interpreter, CPU hoặc broker đều có cùng bảo đảm. Nếu hỏi về Python, xem code là ví dụ lý thuyết; **không có báo cáo đã chạy** trong quá trình biên soạn bài.

**Bài 1 — Concurrency và parallelism.** Một CPU một lõi chuyển luân phiên giữa các tác vụ A và B. Có concurrency không? Có parallelism của hai tác vụ trên cùng lõi tại cùng thời điểm không?

**Bài 2 — Race condition và data race.** Hai thread cùng dùng mutex bảo vệ **từng** lần đọc/ghi biến `stock` nhưng không bảo vệ **cả giao dịch đọc–kiểm tra–ghi**. Chúng vẫn có thể mất cập nhật không? Điều đó nhất thiết là data race không?

**Bài 3 — Lost update.** `counter=0`; A và B cùng thực hiện `old=counter; new=old+1; counter=new`. Hãy đưa ra một lịch 6 bước khiến `counter=1`, không phải 2.

**Bài 4 — Aliasing.** Với `a=[1,2]; b=a; b.append(3)`, giá trị `a` là gì? Vì sao?

**Bài 5 — Shallow copy.** Cho:

~~~python
a = {"numbers": [1]}
b = a.copy()
b["numbers"].append(2)
~~~

`a["numbers"]` là gì? Tại sao copy một dict chưa đủ để xóa alias của list?

**Bài 6 — Tuple có phần tử mutable.** `t = ([1], [2])` có làm hai list bên trong bất biến không? Sau `t[0].append(3)`, `t` biểu diễn dữ liệu nào?

**Bài 7 — Frozen dataclass.** `@dataclass(frozen=True)` chứa trường `tags: list[str]`. Điều gì vẫn có thể mutate dù không được gán lại `obj.tags`?

**Bài 8 — Hàm thuần với snapshot.** Vì sao hàm `reserve(snapshot,3)` trả **Inventory mới** mà không sửa snapshot cũ dễ kiểm thử hơn hàm trực tiếp thay global stock? Nêu một giới hạn của cách này.

**Bài 9 — Safe publication.** Reader nhận tham chiếu tới một object mà writer tuyên bố “không sửa sau khi tạo”. Có được mặc định tham chiếu đó được **công bố an toàn theo mọi memory model** nếu không có đồng bộ không? Nêu một cơ chế giúp.

**Bài 10 — Copy-on-write.** Giải thích ngắn gọn vì sao COW cho phép hai reader giữ bản cũ trong khi writer tạo bản mới. COW có tự xử lý hai writer cùng commit không?

**Bài 11 — Structural sharing.** Cây bất biến cân bằng có \(n\) phần tử, chiều cao \(\Theta(\log n)\). Nếu cập nhật một lá bằng cách copy các nút trên đường tới lá, cần tạo bao nhiêu nút mới theo bậc tăng trưởng trong trường hợp điển hình?

**Bài 12 — Version conflict.** Hai worker cùng đọc snapshot `stock=(remaining=10,version=5)` rồi tính trừ 3 và trừ 4. Nếu cả hai công bố kết quả mới với `version=6` mà không kiểm tra, có thể mất điều gì?

**Bài 13 — CAS thật.** Tại sao tách thành `if current.version==5:` rồi `current=new` trong hai thao tác không đồng bộ **không tương đương** atomic compare-and-swap?

**Bài 14 — Rust ownership.** Sau `let msg=String::from("hi"); sender.send(msg).unwrap();`, theo cách dùng channel chuẩn, sender có được dùng `msg.push('!')` nữa không? Vì sao?

**Bài 15 — Borrowing.** Giải thích khác biệt giữa `&T` và `&mut T` trong Rust ở cấp ý tưởng. Có được có một shared borrow đang được sử dụng và đồng thời mutate xung đột object đó qua `&mut` trong mã Rust an toàn không?

**Bài 16 — Ví dụ borrow không hợp lệ.** Vì sao đoạn:

~~~rust
let mut v = vec![1, 2];
let p = &v[0];
v.push(3);
println!("{p}");
~~~

có thể bị borrow checker từ chối?

**Bài 17 — `Send` và `Sync`.** Một kiểu có `Send` nhưng không có `Sync` có nhất thiết không thể chuyển giá trị sang thread khác không? Hãy phân biệt hai đặc điểm.

**Bài 18 — Quyền sở hữu của buffer.** Producer gửi một buffer mutable tới consumer bằng queue trong cùng process. Tại sao producer phải **ngừng sửa buffer hoặc chuyển thành payload bất biến/copy** nếu muốn tránh tranh chấp?

**Bài 19 — Queue Python.** `queue.Queue.put(my_list)` có tự deep-copy hoặc làm bất biến `my_list` không? Nếu không, cơ chế queue bảo vệ phần nào?

**Bài 20 — Single-writer.** Ba thread cần cập nhật cùng `dict` tồn kho. Hãy đề xuất cách tổ chức để chỉ một thread chạm vào dict, các thread khác vẫn đặt hàng được.

**Bài 21 — Phản hồi message.** Khi nhiều producer đồng thời gửi `Reserve` và đọc kết quả từ chung một outbox, vì sao không được giả định người gửi trước luôn nhận kết quả đầu tiên? Cần bổ sung gì?

**Bài 22 — FIFO và nhiều consumer.** Queue bảo đảm dequeue FIFO nhưng có hai consumer. Message A được lấy trước B. B có thể **hoàn tất trước** A không? Tại sao?

**Bài 23 — Backpressure.** Producer gửi đều **700 message/giây**, consumer xử lý đều **450 message/giây**, ban đầu không có backlog, chạy **12 giây** trong mô hình không giới hạn. Backlog xấp xỉ bao nhiêu?

**Bài 24 — Little's Law.** Một hệ ổn định hoàn tất trung bình **200 request/giây**, thời gian một request ở trong hệ trung bình **0,25 giây**. Số request trung bình trong hệ theo định luật Little là bao nhiêu?

**Bài 25 — Queue đầy.** Queue bounded `maxsize=100` đã đầy. Nêu ba chính sách xử lý producer hợp lệ và hệ quả của mỗi chính sách.

**Bài 26 — Asyncio race.** Trong:

~~~python
old = counter
await asyncio.sleep(0)
counter = old + 1
~~~

tại sao hai coroutine trên một event loop có thể mất cập nhật?

**Bài 27 — GIL.** Vì sao không nên nói “CPython có GIL nên mọi thao tác cập nhật nhiều bước đều thread-safe”?

**Bài 28 — Process queue.** `multiprocessing.Queue` thường truyền object giữa các process theo cơ chế nào? Có tự bảo đảm mọi dữ liệu trong shared memory sẽ không xảy ra race không?

**Bài 29 — Actor reentrancy.** Handler đọc `balance=100`, sau đó `await` một tác vụ mạng rồi tiếp tục cập nhật dựa trên giá trị 100. Vì sao có thể sai ngay cả khi actor được gắn với một event loop?

**Bài 30 — At-least-once.** Broker gửi lại cùng message khi không nhận ack. Consumer cần bảo vệ điều gì nếu message là `ChargeCard(100)`?

**Bài 31 — Idempotency nguyên tử.** Owner commit trừ tồn kho nhưng crash trước khi lưu `request_id` là đã xử lý. Retry có thể gây lỗi nào? Cần điều kiện transaction gì?

**Bài 32 — Timeout mơ hồ.** Client đợi phản hồi đặt hàng 2 giây rồi timeout. Có được kết luận đơn đặt hàng chưa được ghi không? Nên làm gì tiếp?

**Bài 33 — Thứ tự message.** `SetPrice(100)` và `ApplyDiscount(10)` được gửi từ hai producer, sản phẩm ban đầu có giá 80. Hãy cho kết quả nếu owner xử lý theo hai thứ tự khác nhau.

**Bài 34 — Giao hoán.** Hai lệnh tăng thuần `+2` và `+3` trên số nguyên không tràn có giao hoán không? Hai yêu cầu rút tiền có điều kiện không âm có luôn giao hoán về **kết quả chấp nhận từng yêu cầu** không?

**Bài 35 — Deadlock không cần lock.** Actor A gửi message tới B và chờ kết quả trước khi xử lý tiếp. B gửi message tới A và cũng chờ. Vì sao có thể deadlock? Nêu một cách đổi giao thức.

**Bài 36 — Mutex hay actor?** Một bộ đếm nhỏ chỉ dùng trong một process, ít tranh chấp, cần atomic increment. Có nhất thiết phải tạo actor không? Nêu lựa chọn giản đơn hơn.

**Bài 37 — MVCC.** MVCC cho phép transaction A đọc phiên bản cũ khi B cập nhật phiên bản mới. Điều đó có tự chứng minh không thể xảy ra lost update hoặc write skew không?

**Bài 38 — Event sourcing.** Với `Initialized(10)`, `Reserved(2)`, `Reserved(3)`, tồn kho dựng lại là bao nhiêu? Vì sao danh sách event bất biến vẫn cần cơ chế chấp nhận command/append có thứ tự?

**Bài 39 — Fencing.** Chủ cũ có token 41, chủ mới có token 42. Nếu chủ cũ vẫn gửi lệnh ghi sau khi chủ mới được chọn, thành phần nào phải từ chối token cũ để ngăn split-brain cập nhật?

**Bài 40 — Amdahl.** Nếu \(p=0{,}6\) công việc song song hóa được và dùng 4 lõi, speedup lý tưởng tối đa theo công thức là bao nhiêu?

**Bài 41 — Thông lượng owner.** Một owner thực hiện tuần tự mỗi message trong **4 ms** không có chồng lấp và bỏ qua overhead. Chặn trên thông lượng lý tưởng xấp xỉ bao nhiêu message/giây?

**Bài 42 — Thiết kế tổng hợp.** Một dịch vụ có 20 API instance cùng nhận request đặt hàng, sử dụng cùng một database. Yêu cầu: không âm tồn kho; retry không trừ hai lần; không vượt RAM vì message queue; chỉ cập nhật theo phiên bản hiện tại. Hãy phác thảo thiết kế dùng **immutable payload**, **owner/partition**, **bounded queue**, **transaction/idempotency** và **khôi phục sau crash**; nêu một rủi ro còn lại.

## 29. Đáp án và lập luận

Các lời giải dưới đây ưu tiên giải thích **vì sao**, không chỉ một đáp án ngắn. Trong hệ thống thực, luôn điều chỉnh theo **ngữ nghĩa ISA/ngôn ngữ/runtime/API và ranh giới giao dịch** được sử dụng.

### 29.1. Từ concurrency tới dữ liệu bất biến

1. **Có concurrency** vì A và B đều tiến triển trong cùng khoảng thời gian qua các lần chuyển ngữ cảnh. Không có **parallel execution của A và B trên cùng một lõi tại cùng một thời điểm** theo mô hình một lõi; nhiều lõi mới có thể thực hiện chúng song song.
2. **Vẫn có thể mất cập nhật.** Từng lần đọc/ghi dùng lock không làm chuỗi **đọc–kiểm tra–ghi** thành một giao dịch. Lỗi này là **race condition ở cấp logic**; nếu mọi truy cập xung đột được bảo vệ đúng theo mô hình ngôn ngữ, nó **không nhất thiết là data race**.
3. Một lịch: A đọc 0, B đọc 0, A tính 1, B tính 1, A ghi 1, B ghi 1. Giá trị cuối bằng **1** vì lần ghi của B dựa trên giá trị cũ, ghi đè kết quả A.
4. `a=[1,2,3]`. `b=a` chỉ tạo **alias** tới cùng list, không copy. `append` qua b sửa list mà a cũng tham chiếu.
5. `a["numbers"]=[1,2]`. `dict.copy()` sao chép **dict bên ngoài**, còn list bên trong vẫn là **cùng object**. Cần thiết kế nested values immutable hoặc sao chép sâu/chuyển ownership phù hợp.
6. **Không.** Tuple không cho thay phần tử trong tuple nhưng mỗi list vẫn mutable. Sau append, dữ liệu hiển thị tương đương `([1,3],[2])`, dù tuple object không bị thay bằng object khác.
7. List nằm trong `obj.tags` vẫn có thể `append`, `remove` hoặc sửa phần tử theo giao diện list. `frozen=True` ngăn gán trường thông thường, **không đóng băng sâu** mọi object con.
8. Hàm thuần/immutable giúp chạy lại cùng đầu vào để nhận cùng kết quả, không có side effect lên global stock; thuận tiện cho unit test và reasoning. **Giới hạn:** hai caller dùng cùng snapshot cũ vẫn có thể tạo **hai bản commit cạnh tranh**, cần CAS/transaction/single-writer ở nơi công bố.
9. **Không.** Object bất biến sau khi tạo không tự bảo đảm việc **publish tham chiếu** đúng về memory visibility trên mọi ngôn ngữ. Có thể dùng **queue/channel thread-safe**, lock, atomic publication với memory ordering phù hợp.
10. COW tạo vùng dữ liệu riêng khi writer muốn thay đổi, reader cũ vẫn giữ vùng/phiên bản trước. **Không**, hai writer cùng tạo phiên bản mới vẫn cần **giao thức nhận commit**, nếu không có thể mất cập nhật.
11. Với cây cân bằng, đường từ gốc tới lá dài \(\Theta(\log n)\), nên thường tạo **\(\Theta(\log n)\) node mới** (giả định copy các node trên đường đó) và chia sẻ phần còn lại. Không áp dụng số này cho mọi cấu trúc dữ liệu.
12. A tạo `remaining=7,version=6`, B tạo `remaining=6,version=6`. Nếu B ghi đè A, lệnh trừ 3 của A **không còn được phản ánh**; nếu cả hai được báo chấp nhận thì tồn kho đáng lẽ là **3**, không phải 6 hay 7. Version trong data object không tự làm commit nguyên tử.
13. Thread A và B có thể cùng thấy `version==5` trước khi bất kỳ ai ghi, rồi cả hai công bố bản mới. CAS thật phải thực hiện **so sánh điều kiện và thay tham chiếu/giá trị nguyên tử**, hoặc DB cần một lệnh cập nhật có điều kiện trong transaction phù hợp.

### 29.2. Ownership, queue và thực thi bất đồng bộ

14. **Không.** `String` được **move** vào `send`, nên biến `msg` cũ không còn quyền sử dụng sau move. Đó là quy tắc ownership của kiểu, không nhất thiết copy toàn bộ heap buffer.
15. `&T` là **shared borrow** để đọc theo hợp đồng; `&mut T` là **mutable borrow** cho quyền sửa độc quyền trong phạm vi lifetime tương ứng. Rust an toàn không cho kiểu sử dụng hai borrow xung đột như mô tả khi shared borrow vẫn còn được dùng.
16. `v.push(3)` có thể **cấp phát lại** vùng chứa vector, làm tham chiếu `p` tới phần tử cũ trở nên nguy hiểm. Vì `p` vẫn được sử dụng sau `push`, borrow checker từ chối biến đổi có thể làm vô hiệu tham chiếu.
17. **Vẫn có thể chuyển giá trị** nếu kiểu là `Send`. `Send` liên quan quyền move giữa các thread; `Sync` liên quan việc **chia sẻ `&T`** giữa thread theo quy tắc an toàn. Không có `Sync` không phủ định `Send`.
18. Queue Python trong cùng process thường trao **tham chiếu**, producer vẫn có thể sửa object sau send. Nếu consumer cũng truy cập, nội dung có thể thay đổi theo timing. Muốn tránh, dùng **snapshot bất biến**, copy hợp lý hoặc **quy ước chuyển owner** rồi producer tuyệt đối không sửa.
19. **Không.** `Queue.put(my_list)` không tự deep-copy hoặc đóng băng list; queue đồng bộ **enqueue/dequeue và trạng thái hàng đợi**, không bảo vệ các phép mutate xảy ra **bên trong object đã gửi**.
20. Cho ba thread tạo **`Reserve` command** bất biến, gửi tới một **owner queue**. Chỉ owner đọc/ghi `inventory`, mỗi request được xử lý một lượt, owner trả `Result` qua kênh phản hồi. Nếu cần bền vững, owner commit qua DB transaction.
21. Nhiều producer có thể enqueue theo thứ tự khác thời điểm bắt đầu; các thread gọi `outbox.get` cạnh tranh, nên một caller có thể lấy phản hồi của caller khác. Cần **correlation ID/request ID** và dispatcher hoặc queue/future phản hồi **theo từng request**, không dựa vào vị trí trong queue chung.
22. **Có.** Consumer A lấy message đầu nhưng xử lý lâu; consumer B lấy message tiếp theo rồi hoàn tất nhanh. Thứ tự **dequeue** và **finish/commit** không nhất thiết giống nhau khi có nhiều consumer.
23. \((700-450)\times12=\boxed{3000\text{ message}}\) trong mô hình đến/đi đều và queue không giới hạn. Trong hệ thực, producer có thể bị backpressure, lỗi hoặc tốc độ biến thiên, nên đây là phép tính minh họa.
24. \(L=\lambda W=200\times0{,}25=\boxed{50}\) request trung bình trong hệ theo điều kiện **ổn định và ranh giới đo nhất quán**.
25. Có thể **block/chờ** producer để backpressure (tăng latency), **trả lỗi/từ chối** yêu cầu (caller phải có chính sách retry phù hợp), hoặc **drop/coalesce** công việc trong những trường hợp nghiệp vụ cho phép (có thể mất update không thể khôi phục nếu chọn sai). Không coi drop là xử lý thành công.
26. Hai coroutine cùng đọc counter cũ, cả hai `await` để nhường điều khiển, rồi ghi `old+1` từ **cùng snapshot cũ**. Event loop một thread không ngăn **race condition qua điểm nhường quyền**.
27. GIL của một số CPython là chi tiết runtime, không làm chuỗi đọc–tính–ghi trở thành transaction; I/O/native code có thể nhường GIL và còn có các cấu hình/interpreter khác. Cần **đồng bộ hoặc ownership** phù hợp với dữ liệu thật.
28. `multiprocessing.Queue` thường serialize/trao dữ liệu giữa process qua IPC, giúp mỗi bên có object riêng sau deserialize theo cơ chế thông thường. **Không** bảo vệ race trên **shared memory** nếu các process chủ động cùng ánh xạ và sửa một vùng; vùng ấy cần đồng bộ riêng.
29. Một handler có thể `await`, cho actor xử lý message khác và **đổi balance** trong lúc handler cũ chờ. Khi trở lại, `balance=100` có thể đã cũ. Cần kiểm tra lại trạng thái/version hoặc thiết kế bước commit không bị xen kẽ sai.

### 29.3. Giao thức và bảo đảm trong hệ thống thực

30. **Chống thu tiền trùng**. Với at-least-once, cùng `ChargeCard` có thể tới nhiều lần; consumer cần **idempotency key**, đối chiếu trạng thái đã xử lý và một giao thức với nhà cung cấp thanh toán để tác dụng tài chính không bị thực hiện hai lần.
31. Nếu tồn kho đã trừ nhưng chưa lưu ID, retry **không nhận ra message trùng** và có thể trừ tiếp. Cần **commit hiệu ứng + ghi kết quả/idempotency record trong cùng ranh giới transaction nguyên tử** hoặc giao thức phục hồi có tính chất tương đương.
32. **Không thể kết luận chưa ghi**: server có thể đã commit nhưng response bị chậm/mất. Nên **tra cứu trạng thái theo request ID** hoặc retry **với cùng idempotency key** theo hợp đồng API; không tạo yêu cầu mới độc lập chỉ vì timeout.
33. Nếu xử lý `SetPrice(100)` rồi `ApplyDiscount(10)`, giá cuối **90**. Nếu xử lý `ApplyDiscount(10)` khi giá 80 rồi `SetPrice(100)`, giá cuối **100**. Cần thứ tự/phiên bản/correlation hợp với nghiệp vụ.
34. Hai phép tăng thuần \(+2\) và \(+3\) **giao hoán**, cho tổng \(+5\). Hai lệnh rút có điều kiện không âm **không nhất thiết giao hoán về kết quả chấp nhận**: ví dụ số dư 10, yêu cầu rút 7 và 6; ai đến trước có thể được chấp nhận, yêu cầu còn lại bị từ chối.
35. **Chu kỳ chờ**: A chờ B, B chờ A, nên cả hai không tiến triển dù không có mutex. Một cách sửa là **không chờ đồng bộ vòng tròn**, dùng message bất đồng bộ + correlation ID và một state machine phản hồi, hoặc chọn một coordinator có thứ tự giao thức rõ.
36. **Không nhất thiết.** Một `Lock` bảo vệ một bộ đếm trong process, hoặc một **atomic counter** phù hợp ngôn ngữ/runtime, có thể đơn giản, rõ và hiệu quả hơn một actor. Chọn theo phạm vi và contention.
37. **Không.** MVCC hỗ trợ đọc theo phiên bản, nhưng những anomaly được phép tùy isolation/transaction và cách viết truy vấn. Cần kiểm tra **conditional update, locking, isolation và retry** cho invariants nghiệp vụ.
38. Tồn kho là \(10-2-3=\boxed{5}\). Event bất biến giúp giữ lịch sử nhưng nếu append **trùng**, **sai thứ tự** hoặc chấp nhận lệnh làm tồn kho âm thì kết quả vẫn sai. Cần quyết định command, sequencing và commit của event log đúng.
39. **Storage/tài nguyên đích** hoặc bộ phận có thẩm quyền thực hiện ghi phải kiểm tra và **từ chối token=41** sau khi nhận owner có token=42. Nếu chỉ hai owner tự so sánh trong RAM, owner cũ có thể vẫn gửi lệnh làm hỏng dữ liệu.
40. \(Speedup(4)\le 1/(0{,}4+0{,}6/4)=1/0{,}55\approx\boxed{1{,}82}\). Kết quả thực có thể thấp hơn do giao tiếp và overhead.
41. \(4\text{ ms}=0{,}004\text{ s}\), nên \(1/0{,}004=\boxed{250\text{ message/giây}}\) trong mô hình một owner tuần tự, không chồng lấp và bỏ qua overhead.
42. Một thiết kế:

    - **API** xác thực, kiểm tra `quantity>0`, tạo/đòi hỏi `request_id` duy nhất; đóng gói **payload bất biến** `Reserve`.
    - **Router** định tuyến theo `sku` đến một **partition/owner** để giảm concurrent writer cho mỗi SKU.
    - **Bounded queue** áp dụng backpressure/reject khi đầy, không giữ request vô hạn trong RAM.
    - Owner dùng **transaction DB**: kiểm tra idempotency record, thực hiện conditional update `remaining >= quantity` và **version match**, ghi kết quả cùng transaction.
    - **Retry cùng ID** trả lại kết quả đã commit, không trừ hàng lần nữa.
    - Dữ liệu và trạng thái cần phục hồi phải có **độ bền**; message đã được API xác nhận nhận mà chưa commit cần cơ chế **durable inbox** hoặc chính sách xác nhận rõ để không mất sau crash.
    - **Rủi ro còn lại:** failover owner có thể tạo hai owner hoặc xử lý lại message, nên cần routing/fencing và kiểm tra transaction; ngoài ra request liên nhiều SKU vẫn cần giao thức riêng.

## 30. Checklist tự đánh giá

- [ ] Tôi phân biệt được **concurrency** với **parallelism**, và biết race có thể xảy ra trên một lõi.
- [ ] Tôi giải thích được **lost update** bằng một lịch đọc–tính–ghi cụ thể.
- [ ] Tôi phân biệt **race condition** và **data race** theo phạm vi mô hình bộ nhớ.
- [ ] Tôi biết **aliasing** tạo nhiều tên cùng trỏ tới một object.
- [ ] Tôi phân biệt **gán lại tên biến** với **mutate object**.
- [ ] Tôi phân biệt bất biến **nông** với bất biến **sâu**.
- [ ] Tôi biết tuple hoặc frozen dataclass có thể chứa đối tượng con **mutable**.
- [ ] Tôi có thể viết một **value object bất biến** và hàm trả phiên bản mới.
- [ ] Tôi hiểu vì sao snapshot bất biến giảm tranh chấp giữa nhiều **reader**.
- [ ] Tôi biết **safe publication** vẫn cần cơ chế đồng bộ phù hợp.
- [ ] Tôi giải thích được **copy-on-write** và **structural sharing**.
- [ ] Tôi biết “persistent data structure” không có nghĩa dữ liệu đã **fsync** xuống đĩa.
- [ ] Tôi nhận ra **hai writer trên cùng snapshot vẫn có thể mất cập nhật**.
- [ ] Tôi phân biệt **CAS nguyên tử** với cặp thao tác kiểm tra–ghi rời rạc.
- [ ] Tôi biết mô hình **owner duy nhất**, chuyển ownership và mượn đọc/mượn ghi.
- [ ] Tôi hiểu khái niệm move, `&T`, `&mut T`, `Send` và `Sync` trong Rust.
- [ ] Tôi biết sở hữu một object không tự chứng minh **thuật toán nghiệp vụ** đúng.
- [ ] Tôi biết **thread confinement** và **single writer** có thể giảm chia sẻ mutable.
- [ ] Tôi có thể mô tả một **actor** nhận command và tự cập nhật trạng thái.
- [ ] Tôi phân biệt **command, query và event** trong hệ thống message-driven.
- [ ] Tôi biết `queue.put(obj)` trong cùng process không tự **deep-copy** object.
- [ ] Tôi phân biệt **thread queue, process queue, channel và network message**.
- [ ] Tôi hiểu **FIFO trong queue** không tự bảo đảm thứ tự hoàn tất đa consumer.
- [ ] Tôi có thể tính backlog từ **tốc độ đến và xử lý** trong mô hình đơn giản.
- [ ] Tôi biết chọn **bounded queue/backpressure** thay vì tăng RAM vô hạn.
- [ ] Tôi biết **asyncio await** cũng có thể tạo race condition logic.
- [ ] Tôi không coi **GIL** là lời chứng minh mọi cập nhật nhiều bước thread-safe.
- [ ] Tôi phân biệt **send, receive, process, commit và acknowledge**.
- [ ] Tôi biết timeout không nhất thiết nghĩa là **request chưa commit**.
- [ ] Tôi hiểu **at-most-once**, **at-least-once** và phạm vi bảo đảm exactly-once.
- [ ] Tôi biết thiết kế **idempotency key** và nơi lưu kết quả trùng.
- [ ] Tôi hiểu thứ tự message cần được xác định **theo phạm vi nghiệp vụ**.
- [ ] Tôi biết actor/queue vẫn có thể gặp **deadlock, starvation hoặc nút cổ chai**.
- [ ] Tôi có thể so sánh **mutex/atomic/snapshot/actor/transaction** theo yêu cầu.
- [ ] Tôi hiểu cần kiểm tra **happens-before, visibility, atomicity, ordering**.
- [ ] Tôi biết **MVCC** cho đọc phiên bản nhưng không tự ngăn mọi transaction anomaly.
- [ ] Tôi biết **event sourcing** lưu sự kiện bất biến mà vẫn cần kiểm soát append/commit.
- [ ] Tôi hiểu hệ đa máy cần xử lý **failover, split-brain và fencing token**.
- [ ] Tôi nhận ra nhiều service không chia sẻ heap vẫn có thể **chia sẻ DB logic**.
- [ ] Tôi biết đo **throughput, latency, queue depth, contention và chi phí copy**.
- [ ] Tôi có thể giải thích tốc độ giới hạn bởi **phần việc tuần tự theo Amdahl**.
- [ ] Tôi thiết kế được một luồng **đặt hàng không âm tồn kho, không cập nhật trùng**, giới hạn queue và có đường khôi phục.

**Điểm cốt lõi:** khi nhiều tác vụ cùng tiến triển, vấn đề khó nhất thường không phải một phép tính đơn lẻ mà là **ai được quyền thay đổi trạng thái, khi nào thay đổi được công bố, và các hành động có được áp dụng theo thứ tự hợp lệ không**. **Dữ liệu bất biến** giúp reader giữ một góc nhìn ổn định; **ownership** giới hạn quyền mutate và vòng đời tham chiếu; **message passing** đưa tương tác về các yêu cầu/kết quả có giao thức rõ ràng. Kết hợp ba hướng này có thể giảm chia sẻ mutable và làm chương trình dễ kiểm chứng, nhưng **không xóa nhu cầu đồng bộ, kiểm soát version, transaction, backpressure, idempotency và phục hồi lỗi**. Thiết kế đúng là thiết kế có **bất biến nghiệp vụ rõ, owner có thẩm quyền, message có hợp đồng, và điểm commit được bảo vệ** trong đúng phạm vi của hệ thống.
