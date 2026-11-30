# Phân biệt cấu trúc bất biến với một khung nhìn chỉ đọc

> **Chương:** Bất biến và phiên bản
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một cấu trúc dữ liệu **bất biến** (*immutable*) giữ nguyên giá trị sau khi được tạo. Khi cần thay đổi, chương trình tạo ra một phiên bản mới; phiên bản cũ vẫn giữ nguyên. Một **khung nhìn chỉ đọc** (*read-only view*) chỉ giới hạn những thao tác mà người đang giữ khung nhìn được phép gọi. Đối tượng hoặc vùng nhớ đứng sau khung nhìn vẫn có thể bị thay đổi thông qua một tham chiếu khác.

Hai khái niệm có thể trông giống nhau vì cả hai đều ngăn một đoạn mã ghi dữ liệu trực tiếp. Nhưng chúng đưa ra những bảo đảm khác nhau. Bất biến nói về trạng thái và vòng đời của dữ liệu; read-only view nói về quyền truy cập qua một đường tham chiếu cụ thể.

Bài học này đặt sự khác biệt trong bối cảnh các cấu trúc dữ liệu của `COMPUTER_SCIENCE_DATA_STRUCTURES`: mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Ta sẽ xem xét aliasing, quyền sở hữu, phiên bản, structural sharing, độ phức tạp thời gian/bộ nhớ và ảnh hưởng tới tính đúng đắn khi nhiều phần của chương trình cùng đọc dữ liệu.

## 1. Hai khái niệm và bảo đảm của chúng

### 1.1. Cấu trúc bất biến

Một cấu trúc bất biến có giá trị trừu tượng không thay đổi sau khi được tạo. Nếu một phép toán cần cập nhật, phép toán trả về cấu trúc mới:

- Phiên bản cũ tiếp tục đại diện cho giá trị cũ.
- Phiên bản mới đại diện cho giá trị sau cập nhật.
- Một tham chiếu tới phiên bản cũ không đột nhiên nhìn thấy nội dung mới.
- Các phiên bản có thể dùng chung những phần dữ liệu không đổi.

Ví dụ, tuple (4, 7, 9) không cho phép gán lại phần tử ở chỉ số 1. Nếu cần thay 7 bằng 8, tạo tuple mới (4, 8, 9). Tuple ban đầu vẫn là (4, 7, 9).

### 1.2. Khung nhìn chỉ đọc

Read-only view là một giao diện hoặc tham chiếu cho phép đọc nhưng không cung cấp thao tác ghi. Nó có thể chỉ là một lớp bọc quanh vùng dữ liệu thuộc sở hữu của đối tượng khác.

Ví dụ, một view chỉ đọc của danh sách có thể từ chối append, remove hoặc gán phần tử. Tuy vậy, chủ sở hữu danh sách vẫn có thể sửa danh sách gốc. View khi đó sẽ thấy nội dung mới nếu nó là live view.

### 1.3. Khác biệt cốt lõi

| Câu hỏi | Cấu trúc bất biến | Read-only view |
|---|---|---|
| Điều gì được bảo đảm? | Giá trị của cấu trúc không đổi | Không thể ghi qua view đó |
| Ai có thể thay đổi dữ liệu nền? | Không ai được phép làm thay đổi giá trị đã công bố | Chủ sở hữu hoặc alias có quyền ghi vẫn có thể |
| Đọc sau khi alias khác ghi | Giá trị bất biến vẫn như cũ | Có thể thấy dữ liệu mới |
| Có tạo bản sao không? | Không bắt buộc; có thể chia sẻ node bất biến | Thường không; view thường trỏ tới dữ liệu gốc |
| Có phiên bản ổn định không? | Có, mỗi phiên bản giữ giá trị riêng | Không nhất thiết |
| Dùng để làm gì? | Snapshot ổn định, chia sẻ an toàn, lưu lịch sử | Giới hạn quyền ghi, công khai API đọc |

Quy tắc ghi nhớ: **bất biến là bảo đảm về dữ liệu; read-only là giới hạn quyền ghi qua một tham chiếu**.

## 2. Aliasing và quyền sở hữu

Aliasing xảy ra khi nhiều biến hoặc đối tượng cùng tham chiếu tới một vùng dữ liệu. Đây là lý do một view chỉ đọc không tự làm cho dữ liệu nền trở thành bất biến.

Xét danh sách items và một view trỏ tới nó. Nếu view không có phương thức sửa nhưng danh sách gốc vẫn có thể thay đổi, cả hai cùng quan sát một vùng dữ liệu. Người giữ view không thể ghi trực tiếp, nhưng vẫn có thể thấy thay đổi do chủ sở hữu tạo ra.

### 2.1. Sơ đồ alias

```text
owner ───────────────┐
                     v
                [ backing data ]
                     ^
read_only_view ──────┘

owner có quyền ghi.
read_only_view chỉ có quyền đọc.
Cả hai cùng nhìn một vùng dữ liệu.
```

Nếu owner sửa dữ liệu, view có thể quan sát trạng thái mới. Vì vậy, read-only view không đồng nghĩa với snapshot.

### 2.2. Ví dụ Python: MappingProxyType là live view

Python types.MappingProxyType tạo một view chỉ đọc của dictionary. Không thể gán qua proxy, nhưng thay đổi dictionary gốc sẽ được phản ánh trong proxy.

```python
from types import MappingProxyType

source = {"mode": "draft"}
view = MappingProxyType(source)

# Không thể ghi thông qua view:
try:
    view["mode"] = "published"
except TypeError:
    pass

# Chủ sở hữu vẫn có thể sửa dictionary gốc.
source["mode"] = "published"

# Live view quan sát giá trị mới.
assert view["mode"] == "published"
```

Đoạn mã cho thấy view hạn chế quyền ghi của người dùng view, không đóng băng dictionary nền.

### 2.3. Snapshot bằng bản sao nông

Nếu cần một snapshot độc lập về tập khóa và ánh xạ giá trị tại thời điểm tạo, có thể sao chép dictionary rồi bọc bản sao:

```python
from types import MappingProxyType

source = {"count": 2}
snapshot = MappingProxyType(dict(source))

source["count"] = 3

assert source["count"] == 3
assert snapshot["count"] == 2
```

dict(source) tạo dictionary mới. Proxy bọc bản sao đó nên thay đổi source không ảnh hưởng snapshot. Tuy nhiên, đây là **bản sao nông**: nếu value là một list hoặc object mutable, snapshot và source vẫn có thể cùng tham chiếu tới value đó.

## 3. Bất biến nông và bất biến sâu

Một cấu trúc có thể ngăn thay đổi các vị trí bên ngoài nhưng vẫn chứa những đối tượng mutable. Khi đó cấu trúc chỉ bất biến nông (*shallow immutability*).

### 3.1. Tuple không tự làm phần tử trở nên bất biến

```python
values = ([1, 2],)

# Không thể thay tham chiếu ở vị trí 0:
try:
    values[0] = [8, 9]
except TypeError:
    pass

# Nhưng list bên trong vẫn mutable:
values[0].append(3)

assert values == ([1, 2, 3],)
```

Tuple giữ nguyên các tham chiếu ở các vị trí của nó, nhưng đối tượng list được tham chiếu vẫn có thể thay đổi. Vì vậy, tuple này không phải một snapshot sâu của toàn bộ dữ liệu.

### 3.2. Frozen dataclass cũng có thể chứa mutable field

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    tags: list[str]

settings = Settings(tags=["stable"])

# Không thể gán lại field:
try:
    settings.tags = ["new"]
except AttributeError:
    pass

# Nhưng có thể thay đổi list bên trong:
settings.tags.append("changed")

assert settings.tags == ["stable", "changed"]
```

frozen=True ngăn gán lại thuộc tính theo giao diện dataclass. Nó không tự biến list bên trong thành tuple hay một cấu trúc bất biến.

### 3.3. Bất biến sâu cần điều kiện gì?

Muốn một giá trị bất biến sâu (*deeply immutable*), mọi dữ liệu có thể quan sát từ giá trị đó phải ổn định:

- Các trường và phần tử không thể bị thay thế.
- Các đối tượng con cũng bất biến hoặc được bảo vệ khỏi mọi alias có thể sửa.
- Không có tham chiếu mutable bị rò rỉ ra ngoài.
- Các cache hoặc trạng thái phụ không được làm thay đổi giá trị quan sát được.

Một cách thực tế là xây dựng cấu trúc từ các giá trị bất biến như số, chuỗi, tuple chỉ chứa giá trị bất biến và các node bất biến. Nếu phải chứa object mutable, cần xác định rõ hợp đồng: bất biến chỉ áp dụng cho cấu trúc bao ngoài hay cho toàn bộ đồ thị đối tượng.

## 4. Live view, snapshot và bản sao

Ba khái niệm này thường bị nhầm lẫn:

- **Live view:** đọc trực tiếp dữ liệu nền; thay đổi của owner có thể xuất hiện ngay trong lần đọc tiếp theo.
- **Snapshot:** biểu diễn trạng thái tại một thời điểm; các lần cập nhật sau không làm thay đổi snapshot.
- **Copy:** một kỹ thuật tạo vùng lưu trữ mới. Copy có thể nông hoặc sâu; chỉ riêng việc copy chưa đảm bảo bất biến.

| Cách tạo | Dữ liệu nền có dùng chung? | Thấy cập nhật sau từ owner? | Đảm bảo sâu? |
|---|---|---|---|
| Live read-only view | Có | Có | Không |
| Read-only wrapper quanh bản sao nông | Chỉ dùng chung object con | Không thấy thay đổi membership/slot của container gốc; có thể thấy thay đổi object con | Không |
| Deep copy | Không dùng chung các object được sao chép theo định nghĩa copy | Không | Tùy loại object và quy tắc copy |
| Cấu trúc bất biến có structural sharing | Có thể dùng chung node bất biến | Không | Có nếu mọi node và payload quan sát được đều bất biến |

### 4.1. Snapshot không nhất thiết phải copy toàn bộ

Một cấu trúc dữ liệu persistent có thể tạo phiên bản mới bằng cách chỉ cấp phát các node trên đường đi bị thay đổi và chia sẻ phần còn lại. Đây là *structural sharing*. Vì node được chia sẻ là bất biến, các phiên bản không thể làm hỏng lẫn nhau.

Do đó, snapshot ổn định không đồng nghĩa với sao chép mọi byte. Một thiết kế persistent tốt có thể tạo snapshot với chi phí thấp hơn bản sao đầy đủ.

## 5. Cấu trúc persistent và phiên bản

Cấu trúc persistent giữ lại các phiên bản cũ sau khi cập nhật. Thay vì sửa tại chỗ, thao tác tạo một gốc mới đại diện cho trạng thái mới. Gốc cũ vẫn hợp lệ.

Một cấu trúc persistent thường dựa trên bất biến và structural sharing. Persistent không có nghĩa là mọi thao tác luôn copy toàn bộ dữ liệu.

### 5.1. Ví dụ danh sách liên kết bất biến

Danh sách liên kết đơn là ví dụ đơn giản. Phép prepend tạo node mới trỏ tới head cũ:

```text
Version 0:  20 ──> 30 ──> 40 ──> None
             ^
             |
Version 1:  10 ─┘

Version 2:   5 ──> (head của Version 0)
```

Hai phiên bản mới dùng chung đuôi bất biến của Version 0. Không node nào trong phần dùng chung bị sửa.

### 5.2. Cài đặt danh sách liên kết persistent bằng Python

Ví dụ dùng cú pháp `slots=True` có từ Python 3.10.

```python
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True, slots=True)
class Node:
    value: int
    next: Optional["Node"] = None


def prepend(head: Optional[Node], value: int) -> Node:
    """Tạo phiên bản mới; head cũ không thay đổi."""
    return Node(value=value, next=head)


v0 = Node(20, Node(30, Node(40)))

v1 = prepend(v0, 10)
v2 = prepend(v0, 5)

assert v0.value == 20
assert v1.value == 10
assert v2.value == 5

# Hai phiên bản dùng chung chính xác phần đuôi cũ.
assert v1.next is v0
assert v2.next is v0
```

Node là frozen dataclass và payload ở ví dụ là int, một kiểu bất biến. Nếu value là list mutable, cấu trúc node vẫn chỉ bất biến nông; cần bảo vệ payload hoặc dùng payload bất biến.

### 5.3. Chi phí của prepend

Với danh sách có n node:

| Cách làm | Thời gian | Bộ nhớ mới | Phiên bản cũ |
|---|---:|---:|---|
| Sửa head tại chỗ | `O(1)` | `O(1)` | Bị thay đổi |
| Copy toàn bộ rồi prepend | `O(n)` | `O(n)` | Được giữ nguyên |
| Persistent prepend | `O(1)` | `O(1)` node | Được giữ nguyên, chia sẻ đuôi |

Nếu giữ nhiều phiên bản, node dùng chung chỉ cần lưu một lần. Bộ nhớ tăng theo số node mới được tạo và còn được các phiên bản tham chiếu, không nhất thiết tăng bằng kích thước đầy đủ nhân số phiên bản.

## 6. Copy-on-write không đồng nghĩa với bất biến

Copy-on-write (COW) trì hoãn việc sao chép cho tới khi có một bên muốn ghi. Nhiều bản tham chiếu có thể dùng chung vùng nhớ khi chỉ đọc; khi một bên ghi, hệ thống tạo bản sao để tách thay đổi.

COW có thể giúp triển khai snapshot hiệu quả, nhưng bản thân cơ chế COW không có nghĩa đối tượng luôn bất biến. Sau khi tách, một phiên bản có thể được sửa tại chỗ theo hợp đồng của nó.

Cần phân biệt:

- Persistent immutable: cập nhật tạo phiên bản mới và phiên bản cũ giữ nguyên.
- Read-only view: chỉ hạn chế thao tác ghi qua một tham chiếu.
- Copy-on-write: chia sẻ vùng nhớ cho tới khi cần ghi, rồi sao chép để cô lập thay đổi.

Một API COW có thể cung cấp ngữ nghĩa snapshot, nhưng phải xem hợp đồng cụ thể và cách quản lý alias.

## 7. Ví dụ read-only view trong các ngôn ngữ

### 7.1. Java: unmodifiable view và immutable copy

Collections.unmodifiableList(source) tạo wrapper không cho sửa qua wrapper. Nếu source thay đổi, wrapper vẫn nhìn thấy thay đổi đó.

```java
List<String> source = new ArrayList<>();
source.add("red");

List<String> view = Collections.unmodifiableList(source);

try {
    view.add("blue"); // UnsupportedOperationException
} catch (UnsupportedOperationException expected) {
    // View chặn thao tác ghi qua chính nó.
}

source.add("green");
assert view.size() == 2; // Live view nhìn thấy phần tử mới.
```

List.copyOf(source) tạo danh sách không sửa được từ phía người gọi và không phản ánh việc thêm/xóa sau đó trên source. Tuy nhiên, đây là bản sao nông về mặt tham chiếu phần tử: nếu các phần tử là object mutable, trạng thái bên trong chúng vẫn có thể thay đổi.

List.copyOf có từ Java 10. Ví dụ trên giả định đã import các kiểu cần thiết từ java.util.

### 7.2. C++: const span là view chỉ đọc

std::span<const int> cung cấp một view không cho ghi phần tử thông qua span. Nó không sở hữu vùng nhớ và không đóng băng vector đứng sau.

std::span có từ C++20. Ví dụ giả định vector còn sống và không reallocate trong lúc view được sử dụng.

```cpp
#include <cassert>
#include <span>
#include <vector>

std::vector<int> values{1, 2, 3};
std::span<const int> view(values);

// Không thể ghi qua view:
// view[0] = 9; // lỗi biên dịch

// Owner vẫn có thể sửa phần tử:
values[0] = 9;
assert(view[0] == 9);
```

Span cũng phụ thuộc lifetime của vùng nhớ gốc. Nếu vector bị hủy hoặc reallocate làm đổi địa chỉ, span có thể trở thành dangling hoặc không còn hợp lệ. Read-only không đồng nghĩa với ownership hay lifetime safety.

### 7.3. Ý nghĩa của const

Trong C++, const giới hạn những gì có thể làm thông qua một đường truy cập cụ thể. Nó không tự đảm bảo không có alias mutable khác. Tương tự, một tham chiếu Java final chỉ ngăn gán lại biến tham chiếu; nó không làm object được tham chiếu trở thành immutable.

Khi đọc API, cần hỏi: đối tượng có thật sự bất biến không, hay chỉ có một handle không cung cấp thao tác ghi?

## 8. Tác động tới tính đúng đắn và đồng thời

Bất biến hữu ích vì người đọc có thể dựa vào việc giá trị không thay đổi sau khi nhận được tham chiếu. Điều này giảm một số dạng lỗi do aliasing và làm việc chia sẻ dữ liệu giữa các thành phần dễ suy luận hơn.

### 8.1. Read-only view vẫn có thể thay đổi giữa hai lần đọc

Nếu một thread giữ live view trong khi thread khác sửa backing collection, lần đọc sau có thể thấy trạng thái khác lần đọc trước. Nếu writer và reader chạy đồng thời mà không có đồng bộ phù hợp, chương trình có thể gặp data race, lỗi iterator hoặc quan sát trạng thái không nhất quán tùy ngôn ngữ và thư viện.

Không nên kết luận “API chỉ đọc nên thread-safe”. Quyền ghi qua view và an toàn đồng thời là hai vấn đề riêng.

### 8.2. Immutable snapshot hỗ trợ nhiều reader

Nếu snapshot thực sự bất biến sâu và được công bố an toàn giữa các thread, nhiều reader có thể đọc cùng phiên bản mà không cần khóa để bảo vệ các thao tác ghi lên chính dữ liệu đó, vì không có thao tác ghi hợp lệ lên phiên bản.

Tuy vậy, bất biến không tự giải quyết mọi vấn đề đồng thời: quá trình tạo phiên bản mới, công bố tham chiếu, cache lazy, bộ đếm hoặc trạng thái phụ vẫn cần thiết kế đồng bộ đúng.

### 8.3. Phiên bản giúp đọc nhất quán

Một tác vụ có thể giữ gốc phiên bản `V_1` trong toàn bộ quá trình xử lý. Trong khi đó, writer tạo `V_2` từ `V_1` và công bố gốc mới. Reader cũ tiếp tục đọc `V_1`; reader mới nhận `V_2`. Không reader nào thấy một nửa trạng thái cũ và một nửa trạng thái mới nếu mọi node được chia sẻ đều bất biến.

## 9. So sánh chi phí

| Thao tác | Read-only live view | Snapshot copy đầy đủ | Persistent structure |
|---|---:|---:|---:|
| Tạo view/phiên bản | Thường `O(1)` | `O(n)` | Phụ thuộc thao tác; thường chỉ copy đường đi |
| Đọc phần tử | Theo cấu trúc gốc | Theo cấu trúc gốc | Theo cấu trúc gốc |
| Cập nhật backing data | Owner có thể làm | Không làm đổi container snapshot | Tạo phiên bản mới |
| Bộ nhớ thêm | Thường `O(1)` | `O(n)` | Số node thay đổi |
| Giá trị cũ ổn định | Không | Có với container đã copy; payload có thể mutable | Có nếu cấu trúc và payload bất biến sâu |
| Alias có thể ghi | Có thể tồn tại | Có thể tồn tại ở object con | Không được phép sửa node dùng chung |

Chi phí cụ thể phụ thuộc cấu trúc:

- Copy mảng hoặc vector đầy đủ thường tốn `O(n)` thời gian và bộ nhớ.
- Deep copy có thể tốn thêm theo tổng kích thước đồ thị object được sao chép, không chỉ số phần tử container.
- Persistent linked list prepend tốn `O(1)` node mới.
- Persistent balanced tree update thường tạo lại `O(log n)` node trên đường từ gốc tới vị trí thay đổi.
- Một live view thường chỉ cần wrapper hoặc cặp tham chiếu, nhưng không cung cấp snapshot ổn định.

## 10. Chọn hợp đồng phù hợp

### 10.1. Dùng cấu trúc bất biến khi

- Nhiều thành phần cần đọc cùng một phiên bản ổn định.
- Cần undo/redo, lịch sử hoặc snapshot.
- Muốn tránh một caller âm thầm sửa dữ liệu của caller khác.
- Có thể tận dụng structural sharing để giảm chi phí tạo phiên bản.
- Cần dễ kiểm thử vì đầu vào không thay đổi trong quá trình xử lý.

### 10.2. Dùng read-only view khi

- Muốn công khai dữ liệu nội bộ mà không cấp quyền sửa qua API.
- Dữ liệu nền thuộc sở hữu của một thành phần khác.
- Caller chấp nhận view phản ánh cập nhật của owner.
- Muốn tránh sao chép một collection lớn chỉ để đọc.

### 10.3. Dùng snapshot copy khi

- Caller cần trạng thái ổn định tại một thời điểm.
- Collection gốc có thể thay đổi trong khi caller xử lý.
- Chi phí copy phù hợp với kích thước dữ liệu.
- Cần làm rõ copy nông hay copy sâu đối với payload.

Nếu cần vừa snapshot ổn định vừa chi phí cập nhật thấp, cân nhắc persistent data structure. Nếu chỉ cần hạn chế quyền ghi, live read-only view thường đủ và rẻ hơn.

## 11. Lỗi thường gặp

| Nhầm lẫn | Hậu quả | Cách kiểm tra |
|---|---|---|
| Xem read-only view là immutable | Dữ liệu có thể đổi do owner | Thử sửa backing collection rồi đọc lại view |
| Xem tuple/frozen object là deep immutable | Payload mutable vẫn đổi | Kiểm tra toàn bộ object graph |
| Cho rằng snapshot luôn là deep copy | Object con vẫn có thể dùng chung | Xác định shallow/deep copy contract |
| Cho rằng const bảo vệ object khỏi mọi alias | Alias khác có thể ghi | Kiểm tra ownership và alias |
| Cho rằng immutable luôn copy toàn bộ | Bỏ lỡ structural sharing | Kiểm tra node nào thực sự được tạo mới |
| Coi read-only là thread-safe | Writer có thể gây race hoặc thay đổi giữa lần đọc | Xác định đồng bộ và lifetime |
| Dùng view sau khi owner giải phóng bộ nhớ | Dangling reference hoặc lỗi truy cập | Quản lý lifetime/ownership |
| Dùng persistent structure nhưng payload mutable | Phiên bản cũ có thể quan sát payload đổi | Dùng payload bất biến hoặc copy phù hợp |

## 12. Bài tập tự luyện và gợi ý

**Bài 1 — Phân loại.** Một wrapper không có phương thức add, nhưng chủ sở hữu vẫn thêm phần tử vào collection gốc. Đây là immutable structure hay read-only view?

*Gợi ý:* Read-only view; quyền ghi bị giới hạn qua wrapper, backing collection vẫn mutable.

**Bài 2 — Live view.** Vì sao MappingProxyType nhìn thấy cập nhật của dictionary gốc?

*Gợi ý:* Proxy giữ tham chiếu tới dictionary đó, không tạo snapshot độc lập.

**Bài 3 — Shallow immutability.** Tuple chứa một list có phải deep immutable không?

*Gợi ý:* Không; tuple không cho thay tham chiếu phần tử nhưng list bên trong vẫn mutable.

**Bài 4 — Snapshot nông.** Sao chép dictionary rồi bọc bằng read-only proxy. Nếu một value là list, điều gì vẫn có thể thay đổi?

*Gợi ý:* Nội dung list có thể đổi nếu bản sao và nguồn cùng giữ tham chiếu tới list đó.

**Bài 5 — Persistent list.** Vì sao prepend vào danh sách liên kết bất biến chỉ cần một node mới?

*Gợi ý:* Node mới trỏ tới head cũ; toàn bộ đuôi được chia sẻ vì không bị sửa.

**Bài 6 — Structural sharing.** Điều kiện nào cho phép hai phiên bản dùng chung một node?

*Gợi ý:* Node và mọi dữ liệu quan sát được qua node đó phải bất biến.

**Bài 7 — Copy-on-write.** COW có đồng nghĩa với cấu trúc luôn bất biến không?

*Gợi ý:* Không; nó chỉ trì hoãn copy cho tới khi có ghi. Sau khi tách, phiên bản có thể mutable.

**Bài 8 — Java.** Phân biệt Collections.unmodifiableList(source) với List.copyOf(source).

*Gợi ý:* Cái đầu là live wrapper; cái sau là unmodifiable copy nông, không phản ánh thay đổi cấu trúc sau đó của source.

**Bài 9 — C++.** Một std::span<const int> có thể thấy vector gốc thay đổi phần tử không?

*Gợi ý:* Có, nếu vùng nhớ vẫn hợp lệ; span chỉ ngăn ghi thông qua chính span.

**Bài 10 — Đồng thời.** Vì sao một thread đọc live view trong khi thread khác ghi vẫn cần đồng bộ?

*Gợi ý:* View không khóa backing data và không tạo snapshot; reader có thể thấy thay đổi hoặc race.

**Bài 11 — Chi phí.** Với mảng n phần tử, snapshot copy đầy đủ thường tốn bao nhiêu thời gian và bộ nhớ thêm?

*Gợi ý:* `O(n)` cho cả hai.

**Bài 12 — Cây persistent.** Nếu update một node trong persistent balanced tree, vì sao thường chỉ tạo `O(log n)` node mới?

*Gợi ý:* Chỉ các node trên đường từ gốc tới vị trí cập nhật cần được tạo lại; các nhánh khác được chia sẻ.

**Bài 13 — API design.** Khi trả collection nội bộ cho caller chỉ đọc, nên dùng live view hay snapshot?

*Gợi ý:* Phụ thuộc caller cần thấy cập nhật mới hay cần trạng thái cố định tại thời điểm gọi.

**Bài 14 — Kiểm tra deep immutability.** Nêu hai câu hỏi cần đặt ra khi một object được gọi là immutable.

*Gợi ý:* Payload con có mutable không? Có alias nào bên ngoài còn quyền sửa dữ liệu quan sát được không?

**Bài 15 — Chọn cấu trúc.** Một hệ thống cần giữ nhiều phiên bản cấu hình để các request đang chạy đọc ổn định, trong khi request mới nhận cấu hình cập nhật. Cách tổ chức nào phù hợp?

*Gợi ý:* Dùng snapshot bất biến/persistent version; công bố gốc mới, giữ gốc cũ cho reader đang dùng.

---

**Điểm cần nắm:** Cấu trúc bất biến bảo đảm giá trị của phiên bản không đổi; read-only view chỉ chặn thao tác ghi qua một tham chiếu. Live view vẫn có thể thấy owner sửa backing data, còn snapshot cần tách trạng thái tại thời điểm tạo. Bản sao nông không làm payload mutable trở nên bất biến sâu. Persistent structure giữ phiên bản cũ bằng cách tạo node mới ở phần thay đổi và chia sẻ phần bất biến còn lại. Hãy xác định quyền sở hữu, alias, lifetime, shallow/deep semantics và nhu cầu đồng thời trước khi chọn giữa immutable structure, read-only view và snapshot copy.
