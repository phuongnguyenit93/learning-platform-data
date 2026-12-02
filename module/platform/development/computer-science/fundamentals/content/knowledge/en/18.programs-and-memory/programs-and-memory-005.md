# Chia sẻ tham chiếu, bí danh và thay đổi dữ liệu qua nhiều tên

> **Chương:** Chương trình và bộ nhớ  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Hãy xem một tình huống tưởng đơn giản trong Python:

~~~python
scores = [8, 9]
other_name = scores
other_name.append(10)

print(scores)  # [8, 9, 10]
~~~

Tại sao việc gọi `append` qua tên `other_name` lại làm thay đổi danh sách được nhìn thấy qua `scores`? Không có phép gán `scores = ...` mới. Câu trả lời là **hai tên đang tham chiếu đến cùng một đối tượng danh sách**. Chúng là **bí danh (aliases)** của cùng một đối tượng, chứ không phải hai danh sách độc lập.

Hiện tượng này có mặt trong rất nhiều ngôn ngữ và hệ thống: một hàm nhận danh sách rồi sửa nó, hai trường trong một object cùng giữ một cấu trúc, hai thành phần UI chia sẻ một mô hình trạng thái, nhiều luồng dùng chung vùng nhớ, hoặc một cache đưa ra đối tượng mutable mà bên ngoài có thể thay đổi. Hiểu **tham chiếu, tính đồng nhất đối tượng, khả năng thay đổi và vòng đời dữ liệu** là điều cần thiết để viết chương trình đúng và tránh những lỗi khó truy vết.

Bài này tập trung vào cách **nhiều tên cùng dẫn tới một trạng thái**, tại sao gán tên khác với sao chép, cách aliasing lan qua hàm và cấu trúc lồng nhau, những khác biệt giữa các ngôn ngữ, và các chiến lược kiểm soát chia sẻ dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **biến/tên**, **giá trị**, **đối tượng**, **tham chiếu**, **địa chỉ bộ nhớ** và **bí danh** trong mô hình lập trình.
2. Giải thích tại sao **hai tên có thể cùng trỏ tới một đối tượng**, trong khi hai đối tượng khác nhau vẫn có thể chứa dữ liệu bằng nhau.
3. Phân biệt **gán lại tên (rebinding)**, **thay đổi tại chỗ (mutation)** và **tạo đối tượng mới**.
4. Dự đoán kết quả của các phép gán, thao tác danh sách, tham số hàm và kết quả trả về khi có chia sẻ tham chiếu.
5. Phân tích đúng sự khác nhau giữa **shallow copy**, **deep copy**, đối tượng bất biến và những cấu trúc chứa các phần tử mutable.
6. Vẽ **đồ thị đối tượng** cho cấu trúc lồng nhau, nhận diện alias ẩn, chu trình tham chiếu và trạng thái được chia sẻ.
7. Đọc được những tình huống tương tự ở **Python, JavaScript, Java, C++ và Rust**, đồng thời không áp đặt ngữ nghĩa một ngôn ngữ lên ngôn ngữ khác.
8. Hiểu mối liên hệ giữa aliasing với **vòng đời đối tượng, garbage collection, ownership, data race, đồng bộ** và bất biến chương trình.
9. Chọn chiến lược thiết kế như **defensive copy, immutable data, ownership rõ ràng, API không lộ trạng thái mutable** để giảm lỗi.
10. Kết nối aliasing với cấu trúc dữ liệu, bộ nhớ heap/stack, cache, mạng, cơ sở dữ liệu và bài toán hệ thống thực tế.

## 2. Mô hình tư duy: tên, đối tượng và cạnh tham chiếu

### 2.1. Biến không nhất thiết là một “hộp chứa toàn bộ đối tượng”

Trong mô hình dễ học của Python, một tên như `scores` được **liên kết (bound)** với một đối tượng. Khi viết:

~~~python
scores = [8, 9]
~~~

ta có thể hình dung:

~~~text
Tên trong phạm vi hiện tại            Đối tượng
┌─────────────┐                       ┌────────────┐
│ scores      │ ────────────────────> │ [8, 9]     │
└─────────────┘                       └────────────┘
~~~

Đây là **mô hình khái niệm**, không phải bản mô tả byte-by-byte của CPython. Python không yêu cầu người viết hiểu vị trí vật lý của mọi đối tượng để giải thích ngữ nghĩa ở tầng ngôn ngữ.

Trong một số ngôn ngữ hoặc kiểu dữ liệu khác, biến có thể giữ **giá trị trực tiếp** trong một vùng lưu trữ, chẳng hạn một số nguyên C. Vì vậy không nên tuyên bố “mọi biến trong mọi ngôn ngữ đều là con trỏ” hoặc “mọi biến luôn chứa nguyên đối tượng”. Ta phải xét **mô hình giá trị và phép gán của từng ngôn ngữ/kiểu**.

### 2.2. Hai tên, một đối tượng

~~~python
scores = [8, 9]
other_name = scores
~~~

Sơ đồ sau phép gán:

~~~text
┌─────────────┐
│ scores      │ ──────┐
└─────────────┘       │
                      v
                   ┌──────────────┐
                   │ List [8, 9]  │
                      ^
┌─────────────┐       │
│ other_name  │ ──────┘
└─────────────┘
~~~

Không có một bản sao danh sách mới được tạo bởi câu `other_name = scores` trong mô hình Python. Hai tên cùng tham chiếu đối tượng danh sách đã tồn tại. Hiện tượng **nhiều đường truy cập cùng dẫn tới một đối tượng/vùng trạng thái** được gọi là **aliasing**.

Kiểm tra:

~~~python
a = [8, 9]
b = a

assert a is b          # Đồng nhất đối tượng.
assert a == b          # Giá trị bằng nhau.
b.append(10)
assert a == [8, 9, 10]
~~~

Khi thực hiện `b.append(10)`, Python thay đổi **đối tượng mà b đang tham chiếu**. Vì `a` cũng tham chiếu đúng đối tượng ấy, đọc qua `a` thấy trạng thái mới.

### 2.3. Giá trị bằng nhau không đồng nghĩa cùng đối tượng

~~~python
first = [2, 4, 6]
second = [2, 4, 6]

assert first == second      # Cùng nội dung list.
assert first is not second  # Hai list khác nhau.

second.append(8)
assert first == [2, 4, 6]
assert second == [2, 4, 6, 8]
~~~

Hai danh sách có cùng các phần tử theo phép so sánh `==`, nhưng việc sửa một danh sách **không ảnh hưởng** danh sách kia vì chúng là hai đối tượng riêng biệt.

**Đồng nhất (identity)** và **bằng nhau về giá trị (equality)** trả lời hai câu hỏi:

- **Identity:** “Đây có đúng là *cùng một đối tượng* không?”
- **Equality:** “Theo quy tắc so sánh của kiểu dữ liệu, hai giá trị có bằng nhau không?”

Quy tắc `==` có thể được kiểu dữ liệu tự định nghĩa. Nó không bắt buộc là phép so sánh từng byte hoặc so sánh đệ quy theo một cách duy nhất cho mọi object.

### 2.4. Bí danh là quan hệ giữa các đường truy cập

Aliasing không chỉ có giữa hai **biến đơn giản**. Các đường truy cập sau có thể cùng dẫn tới một đối tượng:

~~~python
shared = {"visits": 0}
left = {"counter": shared}
right = {"counter": shared}

assert left["counter"] is right["counter"]

left["counter"]["visits"] += 1
assert right["counter"]["visits"] == 1
~~~

Đồ thị:

~~~mermaid
flowchart LR
    L["left"] --> LD["dict: counter"]
    R["right"] --> RD["dict: counter"]
    LD --> S["shared dict: visits = 1"]
    RD --> S
~~~

`left` và `right` là **hai dictionary khác nhau**, nhưng **giá trị tại khóa `counter`** trong hai dictionary cùng trỏ tới dictionary `shared`. Do đó không thể chỉ kiểm tra `left is not right` rồi kết luận mọi dữ liệu lồng trong chúng độc lập.

### 2.5. Đồ thị đối tượng: nút và cạnh

Một cách biểu diễn hữu ích:

- **Nút:** đối tượng hoặc vùng trạng thái có thể truy cập.
- **Cạnh:** tham chiếu từ biến, trường, vị trí mảng hoặc cấu trúc khác tới nút.
- **Aliasing:** hai đường đi khác nhau kết thúc tại **cùng nút**.
- **Mutation:** thay đổi trạng thái của nút.
- **Rebinding:** thay cạnh xuất phát từ một tên/ô để nó dẫn tới nút khác.

Mô hình đồ thị không bắt buộc mọi đối tượng đều nằm trên heap hoặc mọi cạnh đều là một con trỏ máy thô. Nó là công cụ để **suy luận về hành vi quan sát**, độc lập với nhiều chi tiết runtime.

## 3. Rebinding và mutation: hai hành động khác nhau

### 3.1. Gán lại tên không phải sửa đối tượng cũ

~~~python
original = [1, 2]
alias = original

alias = [7, 8]  # alias nay tham chiếu một list khác.

assert original == [1, 2]
assert alias == [7, 8]
assert original is not alias
~~~

Lệnh `alias = [7, 8]` tạo list mới và gán lại **tên `alias`** tới list đó. Nó **không thay nội dung** list cũ, nên `original` tiếp tục thấy `[1,2]`.

Trước:

~~~text
original ─┐
          ├────> List A: [1,2]
alias ────┘
~~~

Sau:

~~~text
original ──────> List A: [1,2]
alias ─────────> List B: [7,8]
~~~

### 3.2. Mutation làm thay đổi đối tượng qua một đường truy cập

~~~python
original = [1, 2]
alias = original

alias[0] = 99

assert original == [99, 2]
assert original is alias
~~~

Phép `alias[0] = 99` thay đổi **phần tử bên trong đối tượng list**, giữ nguyên quan hệ alias. Khi đó mọi đường tham chiếu tới list ấy đều có thể quan sát sự thay đổi.

Các thao tác thường thay đổi list Python tại chỗ gồm `append`, `extend`, `insert`, `pop`, `remove`, `sort`, `reverse`, gán chỉ số và gán lát cắt. Một số thao tác có thể trả kết quả phụ, nhưng dấu hiệu quan trọng là **đối tượng ban đầu bị thay đổi**.

### 3.3. Phép `+` khác `+=` với đối tượng mutable

~~~python
left = [1]
alias = left

left = left + [2]
assert left == [1, 2]
assert alias == [1]
assert left is not alias
~~~

Với list, `left + [2]` tạo danh sách mới; việc gán lại tên `left` **không làm biến đổi danh sách cũ**.

Tuy nhiên:

~~~python
left = [1]
alias = left

left += [2]
assert left == [1, 2]
assert alias == [1, 2]
assert left is alias
~~~

Với **Python list**, `+=` được triển khai như phép mở rộng tại chỗ và giữ identity của list. Không được tổng quát rằng `+=` **luôn mutate** mọi đối tượng: đối với `tuple`, `str` hoặc các kiểu tùy biến, ngữ nghĩa có thể là tạo giá trị mới rồi gán lại tên.

### 3.4. Phân biệt `append` và phép gán biến

~~~python
def append_to_local_name(values: list[int]) -> list[int]:
    values.append(10)
    return values


def assign_new_local_list(values: list[int]) -> list[int]:
    values = [10]
    return values


a = [1, 2]
append_to_local_name(a)
assert a == [1, 2, 10]

b = [1, 2]
new_b = assign_new_local_list(b)
assert b == [1, 2]
assert new_b == [10]
~~~

Ở hàm đầu, `values` tham chiếu list của người gọi; `append` sửa nó. Ở hàm sau, `values = [10]` chỉ **gán lại tên cục bộ** trong hàm, không sửa tên `b` của người gọi.

### 3.5. Cùng một đối tượng có thể có nhiều biểu diễn trạng thái

Một đối tượng thay đổi không nhất thiết chỉ có một danh sách các ô. Ví dụ, một object có thể chứa cache, bảng băm và chỉ số. Mutation có thể thay đổi những chi tiết nội bộ ấy; người gọi chỉ được dựa vào **hợp đồng công khai**. Điều cốt lõi của aliasing là **hai đường truy cập có thể nhìn thấy cùng trạng thái được chia sẻ**, không phải cả hai đều trực tiếp thao tác một địa chỉ RAM cụ thể.

## 4. Mutable và immutable: có thay được trạng thái qua tham chiếu không?

### 4.1. Khả biến là một tính chất quan trọng của kiểu/đối tượng

**Mutable** là đối tượng có trạng thái có thể thay đổi trong phạm vi các thao tác của kiểu. **Immutable** là đối tượng có giá trị/trạng thái logic không thay đổi sau khi được tạo theo hợp đồng.

Ví dụ thường gặp trong Python:

| Kiểu | Đặc trưng thông thường | Ví dụ |
| --- | --- | --- |
| `list` | Mutable | `a.append(x)` |
| `dict` | Mutable | `d["x"] = 1` |
| `set` | Mutable | `s.add(x)` |
| `bytearray` | Mutable | `buffer[0] = 255` |
| `tuple` | Immutable về cấu trúc của tuple | Không thể gán `t[0] = ...` |
| `str` | Immutable | `s += "x"` tạo chuỗi mới theo ngữ nghĩa |
| `bytes` | Immutable | Không thể gán một byte tại chỗ |
| `int` | Immutable | `n += 1` gán tên tới kết quả mới |

Trong Python, `tuple` không thể đổi số lượng phần tử hoặc **thay tham chiếu phần tử ở một vị trí**; nhưng nếu một phần tử của tuple trỏ tới list mutable thì **nội dung list ấy vẫn có thể thay đổi**.

### 4.2. “Bất biến” không có nghĩa mọi đối tượng liên quan đều bất biến sâu

~~~python
inner = [1, 2]
outer = (inner, "tag")

assert outer[0] is inner
inner.append(3)

assert outer == ([1, 2, 3], "tag")
~~~

`outer` là tuple không cho thay **phần tử tại chỉ số 0** bằng tham chiếu khác; nhưng đối tượng list tại đó vẫn mutable. Đây là khác biệt giữa:

- **Bất biến nông (shallow immutability):** cấu trúc/trường bên ngoài không đổi.
- **Bất biến sâu (deep immutability):** toàn bộ trạng thái có thể truy cập qua các thành phần liên quan được bảo đảm không đổi theo một mô hình thích hợp.

Một kiểu được đánh dấu frozen/read-only không tự đảm bảo tất cả object tham chiếu bên trong cũng immutable. Để thiết kế deep immutability cần chọn kiểu phần tử bất biến, hạn chế alias mutable và mô tả rõ quyền truy cập.

### 4.3. Gán lại số nguyên không làm thay đổi số nguyên của người khác

~~~python
x = 10
y = x
y += 1

assert x == 10
assert y == 11
~~~

Điều này khác list vì **đối tượng số nguyên không có thao tác tăng giá trị tại chỗ theo ngữ nghĩa Python**. Lệnh `y += 1` tính một số nguyên kết quả rồi gán lại tên `y`; nó không “sửa số 10” khiến `x` thành 11.

Không nên dùng phép `is` để kiểm tra hai số nguyên nhỏ có bằng nhau không. Một số implementation có thể **intern/cache** một số object bất biến, khiến kết quả identity trên các trường hợp đặc biệt khó dùng để suy luận; để so **giá trị**, dùng `==`.

### 4.4. Immutability giúp gì cho chia sẻ?

Nếu hai thành phần cùng tham chiếu một **đối tượng thật sự bất biến**, không thành phần nào có thể thay đổi trạng thái logic của đối tượng ấy qua tham chiếu. Điều này làm chia sẻ an toàn hơn về mặt **không bị mutate bất ngờ**.

Tuy nhiên, một object immutable vẫn có thể:

- Chứa tham chiếu tới các đối tượng mutable nếu chỉ bất biến nông.
- Tham chiếu đến dữ liệu ngoài như file, đồng hồ hoặc nguồn mạng có thể thay đổi.
- Có cấu trúc cache/lazy initialization nội bộ mà runtime quản lý theo hợp đồng.

Vì thế “immutable” không tự động bảo đảm **mọi lời gọi liên quan đều thuần**, **thread-safe** hoặc không có side effect. Cần xét toàn bộ mô hình truy cập.

### 4.5. Khi nào nên ưu tiên immutable?

Một bản cấu hình được nhiều hàm đọc, một snapshot trạng thái đã phát hành hoặc một giá trị tiền tệ có quy tắc rõ thường thích hợp được biểu diễn bằng đối tượng bất biến. Khi cần thay đổi, tạo **giá trị mới**:

~~~python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Config:
    retries: int
    timeout_seconds: int


base = Config(retries=2, timeout_seconds=10)
updated = replace(base, retries=3)

assert base.retries == 2
assert updated.retries == 3
assert updated.timeout_seconds == 10
~~~

Vì các trường ở đây là số nguyên bất biến, `replace` tạo một object Config mới mà không có rủi ro sửa list bên trong. Nếu Config chứa trường kiểu list, `replace` **không tự deep-copy list ấy**. Giá của cách tạo mới có thể gồm thêm cấp phát và copy/structural sharing tùy cấu trúc.

## 5. Gán tham chiếu, sao chép nông và sao chép sâu

### 5.1. Ba thao tác cho ba quan hệ đối tượng khác nhau

Xét một danh sách các danh sách:

~~~python
source = [[1, 2], [3, 4]]

alias = source
shallow = source.copy()

import copy
deep = copy.deepcopy(source)
~~~

Sơ đồ lý tưởng:

~~~text
source ──────────┐
alias ───────────┴──> List A ──> List X [1,2]
                         └─────> List Y [3,4]

shallow ────────────> List B ──> List X [1,2]
                         └─────> List Y [3,4]

deep ───────────────> List C ──> List X' [1,2]
                         └─────> List Y' [3,4]
~~~

**Gán alias** giữ nguyên đối tượng ngoài. **Shallow copy** tạo đối tượng container mới nhưng giữ tham chiếu đến các phần tử. **Deep copy** cố tạo bản sao đệ quy của các thành phần theo quy tắc của phép sao chép, tạo những đối tượng con mutable mới khi phù hợp.

### 5.2. Xác minh identity và equality

~~~python
import copy

source = [[1, 2], [3, 4]]
alias = source
shallow = source.copy()
deep = copy.deepcopy(source)

assert alias is source
assert shallow == source
assert shallow is not source
assert shallow[0] is source[0]  # Vẫn chia sẻ list con.

assert deep == source
assert deep is not source
assert deep[0] is not source[0]
assert deep[1] is not source[1]
~~~

Để biết một phép sao chép có phù hợp, phải xác định **cấp độ độc lập cần thiết**. Nếu chỉ thay phần tử ở list ngoài, shallow copy có thể đủ. Nếu sửa những list con, shallow copy có thể chưa đủ để tránh hiệu ứng xuyên alias.

### 5.3. Mutation ở container ngoài so với container trong

~~~python
source = [[1], [2]]
shallow = source.copy()

shallow.append([3])
assert source == [[1], [2]]     # Container ngoài độc lập.

shallow[0].append(99)
assert source == [[1, 99], [2]] # List con vẫn chia sẻ.
~~~

Ở câu `shallow.append([3])`, ta mutate **list ngoài B**, không ảnh hưởng list ngoài A. Ở câu `shallow[0].append(99)`, ta mutate **list con X dùng chung**, nên thay đổi xuất hiện qua cả hai container.

Nhận diện **đối tượng đích của mutation** là cách suy luận hiệu quả hơn việc chỉ nhớ “copy là copy”.

### 5.4. Những cách shallow copy phổ biến trong Python

Với list:

~~~python
original = [[10], [20]]

via_slice = original[:]
via_list = list(original)
via_copy = original.copy()

for cloned in (via_slice, via_list, via_copy):
    assert cloned is not original
    assert cloned[0] is original[0]
~~~

Với dictionary, `dict.copy()` và `dict(original)` cũng tạo **dictionary ngoài mới** nhưng không tự deep-copy tất cả giá trị. Với set, shallow copy của set mới giữ các đối tượng phần tử theo ngữ nghĩa kiểu. Không được hiểu một cú pháp tạo container mới là “sao chép sâu toàn bộ đồ thị object”.

### 5.5. Deep copy không phải lúc nào cũng đúng hoặc khả thi

`copy.deepcopy` trong Python có cơ chế theo dõi những object đã được sao chép để **xử lý chia sẻ tham chiếu và nhiều chu trình**, nhưng không có nghĩa:

- Mọi kiểu đối tượng đều sao chép được.
- Socket, file handle, lock, tiến trình, kết nối DB hoặc tài nguyên hệ điều hành tự nhiên được nhân bản an toàn.
- Sao chép object với state nội bộ phức tạp luôn có ngữ nghĩa mong muốn.
- Mọi loại dữ liệu đều phải tạo đối tượng hoàn toàn mới (một số đối tượng immutable có thể được tái sử dụng).

Một lớp có thể định nghĩa cách sao chép tùy biến qua giao thức phù hợp. Đối với nguồn dữ liệu và tài nguyên có quyền sở hữu đặc biệt, **sao chép theo hợp đồng domain** thường đúng hơn deep-copy một cách máy móc.

### 5.6. Deep copy và quan hệ chia sẻ bên trong bản sao

Giả sử đối tượng gốc có hai đường tham chiếu tới cùng một list con:

~~~python
import copy

shared = [1]
root = [shared, shared]
duplicated = copy.deepcopy(root)

assert root[0] is root[1]
assert duplicated[0] is duplicated[1]
assert duplicated[0] is not shared

duplicated[0].append(2)
assert duplicated[1] == [1, 2]
assert root[0] == [1]
~~~

Trong ví dụ này, `deepcopy` **không biến hai đường tham chiếu thành hai list con khác nhau**. Nó giữ quan hệ **chia sẻ trong đồ thị được sao chép** thông qua cơ chế memo, đồng thời tách đồ thị mới khỏi list con của bản gốc.

Nếu nghiệp vụ muốn mỗi phần tử trở thành một đối tượng con **riêng biệt dù gốc chia sẻ**, phải mô tả và cài đặt thao tác **nhân bản theo domain** thay vì ngầm giả định deep copy sẽ “gỡ hết alias”.

### 5.7. Chi phí thời gian và bộ nhớ của sao chép

Một shallow copy của list n phần tử cần sao chép n tham chiếu trong mô hình, nên thường tốn \(O(n)\) thời gian và \(O(n)\) bộ nhớ **cho container ngoài**.

Deep copy phải duyệt phần đồ thị được sao chép. Nếu đồ thị có V đối tượng và E quan hệ tham chiếu, chi phí cơ bản có thể được mô hình gần \(O(V+E)\) **cộng chi phí sao chép nội dung của từng đối tượng**, kiểm tra memo và các phép copy tùy biến. Số byte cấp phát có thể lớn hơn shallow copy nhiều lần.

Nếu cấu trúc có các object lớn hoặc tài nguyên không copy được, đây không còn là thao tác “rẻ và tổng quát”. Trước khi deep-copy một kết quả truy vấn hàng triệu dòng, cần hỏi **có thực sự cần độc lập sâu**, hay có thể dùng dữ liệu bất biến, chỉ sao chép phần sẽ thay đổi, hoặc chuyển quyền sở hữu.

## 6. Aliasing ẩn trong cấu trúc lồng nhau và phép nhân danh sách

### 6.1. Ma trận giả tạo bằng phép nhân một list con

Một lỗi rất thường gặp khi muốn tạo ma trận hai chiều:

~~~python
rows = [[0] * 3] * 4
rows[0][1] = 7

assert rows == [
    [0, 7, 0],
    [0, 7, 0],
    [0, 7, 0],
    [0, 7, 0],
]
~~~

Tại sao sửa hàng đầu lại ảnh hưởng cả bốn hàng? Biểu thức `[[0] * 3] * 4` tạo **một list con** chứa ba số 0, rồi list ngoài có **bốn tham chiếu tới cùng list con ấy**. Nó không tạo bốn list con độc lập.

~~~text
rows
  |
  v
List ngoài [ ─┐, ─┐, ─┐, ─┐ ]
             │    │    │    │
             └────┴────┴────┴──> List hàng chung [0,7,0]
~~~

### 6.2. Cách tạo các hàng độc lập

~~~python
rows = [[0] * 3 for _ in range(4)]
rows[0][1] = 7

assert rows == [
    [0, 7, 0],
    [0, 0, 0],
    [0, 0, 0],
    [0, 0, 0],
]
assert rows[0] is not rows[1]
~~~

Ở đây list comprehension tạo **một list con mới mỗi lần lặp**. Đó là yêu cầu đúng khi mỗi hàng ma trận phải lưu trạng thái riêng. Tuy vậy, nếu các phần tử trong hàng cũng là object mutable và được tái sử dụng, vẫn cần xét cấp độ chia sẻ tiếp theo.

### 6.3. Phép nhân list không luôn là lỗi

~~~python
values = [0] * 5
values[0] = 9

assert values == [9, 0, 0, 0, 0]
~~~

Trong ví dụ này các phần tử là **số nguyên bất biến**. Nhiều vị trí có thể tham chiếu tới cùng đối tượng số nguyên 0 trong một implementation, nhưng thao tác `values[0] = 9` chỉ **thay tham chiếu trong ô 0**, không mutate object số 0.

Vì vậy phép nhân list là một cách tạo nhiều ô hợp lý cho các giá trị bất biến đơn giản. Rủi ro xuất hiện khi phần tử được lặp lại là **object mutable**, rồi code sửa nội dung object qua một trong các ô.

### 6.4. Các trường của hai object có thể cùng trỏ một list

~~~python
from dataclasses import dataclass


@dataclass
class Report:
    title: str
    tags: list[str]


shared_tags = ["draft"]
first = Report("A", shared_tags)
second = Report("B", shared_tags)

first.tags.append("reviewed")
assert second.tags == ["draft", "reviewed"]
~~~

`first` và `second` là hai object Report khác nhau nhưng **trường `tags`** của chúng cùng tham chiếu list. Nếu mỗi báo cáo phải có tags riêng, constructor/factory cần nhận bản sao hoặc luôn tạo list mới theo hợp đồng.

### 6.5. Bẫy default mutable của dataclass và hàm

Một thiết kế an toàn với dataclass Python:

~~~python
from dataclasses import dataclass, field


@dataclass
class ReportSafe:
    title: str
    tags: list[str] = field(default_factory=list)


a = ReportSafe("A")
b = ReportSafe("B")
a.tags.append("draft")

assert a.tags == ["draft"]
assert b.tags == []
assert a.tags is not b.tags
~~~

`default_factory=list` tạo một list mới cho mỗi instance trong cách khởi tạo mặc định. Nó **không deep-copy** dữ liệu nếu người gọi chủ động truyền một list có sẵn vào constructor:

~~~python
existing = ["shared"]
one = ReportSafe("A", existing)
two = ReportSafe("B", existing)

assert one.tags is two.tags
~~~

Nếu yêu cầu lớp **không chia sẻ danh sách đầu vào**, cần sao chép trong factory hoặc `__post_init__` (đồng thời mô tả rõ rằng constructor sẽ snapshot dữ liệu). Đây là quyết định **ngữ nghĩa API**, không phải một chi tiết cosmetic.

### 6.6. Dictionary lồng nhau và aliasing gián tiếp

~~~python
profile = {"preferences": {"theme": "light"}}
snapshot = profile.copy()

snapshot["preferences"]["theme"] = "dark"

assert profile["preferences"]["theme"] == "dark"
assert snapshot is not profile
assert snapshot["preferences"] is profile["preferences"]
~~~

Một shallow copy dictionary mới chỉ độc lập ở tầng **dictionary ngoài**. Khi phân tích lỗi trong các cấu trúc lồng nhau, hãy tìm **nút đầu tiên mà hai đường truy cập hợp lại**, không chỉ kiểm tra identity của root.

### 6.7. Những cấu trúc có vòng tham chiếu

~~~python
cycle = []
cycle.append(cycle)

assert cycle[0] is cycle
~~~

Đồ thị có một **chu trình**: list chứa chính nó. Trong nhiều cấu trúc như đồ thị, parent/child link hay mô hình đối tượng, chu trình có thể xuất hiện hợp pháp.

Khi viết hàm duyệt/copy/serialize trên đồ thị đối tượng, cần tránh đệ quy vô hạn bằng một cơ chế như **tập object đã thăm**, memo hoặc giới hạn độ sâu. Thao tác không thiết kế cho chu trình có thể gây lỗi hoặc không thể biểu diễn dưới định dạng đích (chẳng hạn JSON thông thường không trực tiếp biểu diễn tham chiếu vòng).

## 7. Chia sẻ tham chiếu qua lời gọi hàm

### 7.1. Tham số là một đường truy cập khác tới dữ liệu

Trong Python, một lời gọi hàm gán các **đối tượng đối số** cho những **tên tham số cục bộ**; cách mô tả thường dùng là *call by sharing* hoặc *pass by assignment*. Nó không copy sâu đối tượng chỉ vì truyền vào hàm.

~~~python
def add_score(items: list[int], score: int) -> None:
    items.append(score)


scores = [6, 7]
add_score(scores, 8)
assert scores == [6, 7, 8]
~~~

Khi vào `add_score`, tên `items` tham chiếu **cùng list** với `scores`. Lệnh `items.append` mutate list chung. Trong khi đó, gán lại `items` ở bên trong hàm sẽ chỉ ảnh hưởng tên cục bộ của hàm, không tự đổi binding của `scores`.

### 7.2. Một phản ví dụ rõ ràng cho rebinding trong hàm

~~~python
def try_replace(items: list[int]) -> None:
    items = [100, 200]  # Chỉ thay tên local.


original = [1, 2]
try_replace(original)
assert original == [1, 2]
~~~

Nếu muốn người gọi nhận danh sách mới, nên **trả giá trị** và để người gọi quyết định gán:

~~~python
def replaced_copy(items: list[int]) -> list[int]:
    return [100, 200]


original = [1, 2]
original = replaced_copy(original)
assert original == [100, 200]
~~~

Tên tham số `items` trong hàm này không cần để tạo kết quả cố định; nó được giữ để minh họa việc **đổi từ mutate sang return**. Trong code thực, nên đặt hợp đồng có ý nghĩa và tránh tham số không sử dụng.

### 7.3. Không gọi Python là call-by-reference theo nghĩa hoán đổi biến

Nếu Python truyền **biến của người gọi theo tham chiếu tới chính ô binding**, hàm có thể hoán đổi hai tên ở caller chỉ bằng cách gán lại tham số. Nhưng thực tế:

~~~python
def swap_locals(a, b) -> None:
    a, b = b, a


x = 1
y = 2
swap_locals(x, y)
assert (x, y) == (1, 2)
~~~

`swap_locals` chỉ gán lại các tên cục bộ `a`, `b`. Muốn thay hai biến `x`, `y` trong Python, có thể gán ở caller:

~~~python
x, y = y, x
assert (x, y) == (2, 1)
~~~

Vì thế, mô tả “Python truyền tham chiếu” chỉ hữu ích nếu nói **tham chiếu đến object**; nó dễ gây nhầm với **pass-by-reference** của một số ngôn ngữ có cơ chế tham số cho phép sửa trực tiếp biến người gọi.

### 7.4. In-place API và copy-return API là hai hợp đồng

~~~python
def normalize_in_place(values: list[int]) -> None:
    for i, value in enumerate(values):
        values[i] = max(value, 0)


def normalized_copy(values: list[int]) -> list[int]:
    return [max(value, 0) for value in values]


data = [-2, 5, -1]
alias = data
normalize_in_place(data)
assert alias == [0, 5, 0]

data2 = [-2, 5, -1]
result = normalized_copy(data2)
assert data2 == [-2, 5, -1]
assert result == [0, 5, 0]
assert result is not data2
~~~

Hàm đầu sửa list được chia sẻ; hàm sau tạo list mới. **Không phải lúc nào copy cũng đúng hơn**: thuật toán in-place có thể tiết kiệm RAM, nhưng cần hợp đồng và quyền sở hữu dữ liệu rõ. Người dùng hàm phải biết nó có được phép sửa đầu vào hay không.

### 7.5. Giá trị trả về cũng có thể làm lộ alias

~~~python
class Store:
    def __init__(self):
        self._items = ["A", "B"]

    def get_items_unsafe(self) -> list[str]:
        return self._items  # Lộ tham chiếu tới list nội bộ.


store = Store()
leaked = store.get_items_unsafe()
leaked.append("HACK")

assert store.get_items_unsafe() == ["A", "B", "HACK"]
~~~

Đó là **rò rỉ representation**: người gọi nhận được tham chiếu mutable tới cấu trúc nội bộ và có thể sửa nó ngoài các thao tác có kiểm soát.

Nếu Store cần kiểm soát cách thêm/xóa, API trả dữ liệu nên cân nhắc **snapshot**, **read-only view thích hợp** hoặc một kiểu giá trị không để người gọi sửa state nội bộ. Mỗi cách có chi phí và giới hạn riêng; trả tuple của phần tử immutable có thể là lựa chọn đơn giản cho ví dụ này.

### 7.6. Closure và dữ liệu dùng chung giữa các lần gọi

~~~python
def make_counter():
    state = {"count": 0}

    def increase():
        state["count"] += 1
        return state["count"]

    def read():
        return state["count"]

    return increase, read


inc, current = make_counter()
assert inc() == 1
assert current() == 1
assert inc() == 2
assert current() == 2
~~~

Hai hàm closure `increase` và `read` cùng truy cập một dictionary `state` được tạo khi gọi `make_counter`. Dù tên `state` là biến cục bộ của một lời gọi đã hoàn thành, đối tượng vẫn có thể sống tiếp nhờ **các tham chiếu từ closure**.

Đây là một dạng chia sẻ trạng thái hữu ích, nhưng cũng cho thấy **vòng đời đối tượng không đơn giản bằng vòng đời khối lệnh đã khai báo tên**.

### 7.7. Đối số mặc định mutable là một nguồn alias kéo dài

~~~python
def bad_append(value, bucket=[]):
    bucket.append(value)
    return bucket


first = bad_append(1)
second = bad_append(2)
assert first is second
assert second == [1, 2]
~~~

Danh sách mặc định được tạo khi **định nghĩa hàm**, rồi dùng lại ở các lời gọi không cung cấp `bucket`. Vì vậy các lời gọi bất ngờ chia sẻ cùng object.

~~~python
def append_fresh(value, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(value)
    return bucket


assert append_fresh(1) == [1]
assert append_fresh(2) == [2]
~~~

Thủ thuật dùng `None` làm giá trị mặc định giải quyết trường hợp “muốn list mới khi không truyền tham số”. Nó không tự ngăn chia sẻ nếu caller cố ý truyền cùng một list vào nhiều lần; điều đó thuộc **hợp đồng về quyền sở hữu và mutation**.

## 8. Identity, equality, hash và sự ổn định khi dữ liệu thay đổi

### 8.1. Hai câu hỏi khác nhau khi so sánh

Trong Python, `is` so sánh **identity** và `==` so sánh **equality theo kiểu**:

~~~python
left = {"x": [1, 2]}
right = {"x": [1, 2]}
alias = left

assert left == right
assert left is not right
assert alias is left
~~~

Không nên dùng `is` để so các chuỗi hoặc số chỉ vì chúng có thể được intern/cache trong một số trường hợp. Dùng `is None` hợp lý khi hỏi một giá trị có đúng singleton `None` hay không; dùng `==` để hỏi **hai giá trị theo quy tắc của kiểu** có bằng nhau không.

### 8.2. Object tùy biến có thể định nghĩa equality

~~~python
from dataclasses import dataclass


@dataclass
class Point:
    x: int
    y: int


p1 = Point(2, 3)
p2 = Point(2, 3)

assert p1 == p2
assert p1 is not p2
~~~

Các `Point` khác nhau về identity nhưng bằng nhau về giá trị theo quy tắc so sánh được dataclass tạo ra. Ngược lại, với một kiểu không định nghĩa equality theo các trường, `==` có thể dựa vào identity mặc định. Không có định nghĩa “`==` luôn so sánh nội dung đệ quy” áp dụng cho mọi kiểu.

### 8.3. Key của bảng băm cần được xử lý cẩn thận

Một dictionary hoặc set dựa trên hash phải đảm bảo **quan hệ giữa hash và equality**: nếu hai key được coi là bằng nhau, chúng phải có hash phù hợp. Những kiểu mutable như `list` và `dict` không hashable theo cách thông thường trong Python, nên không thể dùng trực tiếp làm key:

~~~python
lookup = {}
try:
    lookup[[1, 2]] = "value"
except TypeError:
    pass  # list không hashable.
else:
    raise AssertionError("Đã kỳ vọng TypeError")
~~~

Một tuple **có thể** dùng làm key khi các phần tử của nó có thể hash được. Tuple chứa list mutable thì không hashable theo cách này:

~~~python
valid = {(1, 2): "ok"}
assert valid[(1, 2)] == "ok"

try:
    hash(([1, 2],))
except TypeError:
    pass
else:
    raise AssertionError("Tuple chứa list không hashable")
~~~

### 8.4. Đối tượng mutable nhưng có hash dựa trên trạng thái có thể gây lỗi

Một class tự định nghĩa `__hash__` bằng trường mutable có thể tạo tình huống nghiêm trọng nếu object đang được dùng làm key rồi bị sửa. Ví dụ dưới đây **cố ý minh họa thiết kế sai**:

~~~python
class MutableKey:
    def __init__(self, value: int):
        self.value = value

    def __hash__(self) -> int:
        return hash(self.value)

    def __eq__(self, other) -> bool:
        return (
            isinstance(other, MutableKey)
            and self.value == other.value
        )


key = MutableKey(1)
mapping = {key: "record"}
key.value = 2  # Phá giả định hash ổn định khi đang làm key.
~~~

Sau khi sửa `value`, hash của key có thể đổi trong khi dictionary đã đặt nó vào vị trí dựa trên hash cũ. Các phép tìm kiếm có thể không còn làm việc như mong đợi. Không nên dùng kết quả cụ thể của một lần lookup làm một “bảo đảm” về cách bảng băm xử lý object bị sửa sai hợp đồng.

**Nguyên tắc:** nếu equality và hash phụ thuộc trạng thái, trạng thái ấy cần được **ổn định trong thời gian object làm key**, hoặc dùng **khóa định danh bất biến** riêng thay vì dùng object mutable trực tiếp.

### 8.5. Identity của object không phải định danh nghiệp vụ

`id(obj)` trong Python trả một số nguyên đại diện cho identity **trong vòng đời của object**, nhưng không phải mã định danh nghiệp vụ ổn định để lưu database. Trên CPython nhiều trường hợp số này liên quan đến địa chỉ, nhưng **không nên dựa vào việc đó làm đặc tả ngôn ngữ**. Sau khi object kết thúc vòng đời, một identity value có thể được tái sử dụng.

Nếu cần định danh một đơn hàng, tài khoản hoặc bản ghi xuyên qua tiến trình và lần khởi động, hãy dùng **ID do hệ thống định nghĩa và lưu trữ**, không dùng `id(obj)` hoặc địa chỉ con trỏ máy.

### 8.6. Giá trị bằng nhau có thể không đủ để khẳng định độc lập

~~~python
first = [[1], [2]]
second = first.copy()
assert first == second
assert first is not second
assert first[0] is second[0]
~~~

Hai root khác nhau về identity và bằng nhau về giá trị, nhưng list con đầu vẫn chia sẻ. Muốn kiểm tra tính độc lập sau một thao tác copy, cần kiểm tra **đúng tầng dữ liệu mà chương trình định mutate**, không chỉ so root.

## 9. Đồ thị tham chiếu, vòng đời đối tượng và bộ nhớ

### 9.1. Tên ra khỏi phạm vi không nhất thiết làm object biến mất

~~~python
def build_list() -> list[int]:
    temporary = [1, 2, 3]
    return temporary


result = build_list()
assert result == [1, 2, 3]
~~~

Khi hàm kết thúc, tên cục bộ `temporary` không còn tồn tại trong phạm vi ấy, nhưng **đối tượng list** vẫn được truy cập qua `result`. Vòng đời object phụ thuộc vào **các tham chiếu còn tới nó** và mô hình quản lý bộ nhớ của runtime, không đơn giản là thời điểm kết thúc lệnh khai báo tên đầu tiên.

### 9.2. Phạm vi (scope), lifetime và reachability

Ba khái niệm:

- **Scope:** vùng mã mà một tên/biến được phép truy cập trực tiếp theo quy tắc ngôn ngữ.
- **Lifetime:** khoảng thời gian một object/vùng lưu trữ còn tồn tại theo mô hình quản lý tài nguyên.
- **Reachability:** có thể đi theo các tham chiếu từ tập **roots** tới object hay không.

Trong runtime có garbage collector truy vết, những object không còn reachable từ các root thích hợp trở thành ứng viên thu gom. Các root có thể gồm stack, thanh ghi, biến global hoặc cấu trúc runtime, tùy implementation.

**Không nên khẳng định cứ gán `x = None` là bộ nhớ vật lý được trả ngay cho hệ điều hành.** Garbage collector, reference counting, allocator và OS có chính sách riêng. Một object có thể không còn được ứng dụng sử dụng nhưng vùng nhớ vẫn được runtime giữ để tái sử dụng.

### 9.3. Một object được giữ sống bởi tham chiếu gián tiếp

~~~python
def make_reader():
    data = {"items": [10, 20]}

    def reader():
        return data["items"][0]

    return reader


get_first = make_reader()
assert get_first() == 10
~~~

`data` không còn là tên cục bộ trong một frame đang chạy của `make_reader`, nhưng closure `reader` giữ tham chiếu phù hợp để truy cập nó. Trực giác “hàm đã return nên mọi dữ liệu bên trong phải bị hủy” là sai.

### 9.4. Chu trình và garbage collection

~~~python
a = []
b = []
a.append(b)
b.append(a)

assert a[0] is b
assert b[0] is a
~~~

Hai list tạo thành chu trình. Nếu không còn tham chiếu nào từ root tới chúng, một **garbage collector truy vết có xử lý chu trình** có thể thu gom cả nhóm. Một hệ thống chỉ dùng **reference counting thuần túy** mà không có cơ chế xử lý chu trình có thể không thu gom được nhóm self-referential nếu các bộ đếm không về 0.

CPython dùng reference counting kết hợp cơ chế garbage collector xử lý nhiều trường hợp chu trình; các runtime khác có thuật toán, lịch chạy và chính sách khác nhau. **Chu trình không đồng nghĩa rò rỉ bộ nhớ tất yếu**, nhưng có thể là vấn đề ở một số mô hình quản lý hoặc khi object còn reachable ngoài ý muốn.

### 9.5. Stack và heap: mô hình vật lý khác đồ thị logic

Một sơ đồ thường gặp:

~~~text
Stack frame / vùng thực thi:
    tên local, tham số, giá trị tạm
                |
                v
Heap / vùng cấp phát:
    object list, object dict, object tùy biến
~~~

Sơ đồ này hữu ích cho nhiều chương trình nhưng **không phải định luật rằng mọi đối tượng nằm trên heap và mọi biến nằm trên stack**. Compiler có thể giữ giá trị trong thanh ghi, inline object hoặc đặt vùng lưu trữ theo phân tích escape; runtime managed có cách tổ chức riêng. Việc lập luận aliasing nên dựa trên **ngữ nghĩa tham chiếu và quyền truy cập**, không suy quá mức từ một bố trí vật lý giả định.

Trong C++ hoặc Rust, object có thể có **automatic storage duration**, nằm trong một vùng stack thường gặp, trong khi có những tham chiếu hoặc con trỏ tới vùng ấy. Trả về con trỏ/tham chiếu đến object đã hết lifetime là lỗi nghiêm trọng, cho dù địa chỉ vật lý chưa bị ghi đè ngay.

### 9.6. Dangling reference và use-after-free

Ở ngôn ngữ quản lý bộ nhớ thủ công, một con trỏ có thể tiếp tục chứa giá trị địa chỉ sau khi object đã bị hủy:

~~~cpp
// Ví dụ lỗi C++: KHÔNG chạy vì có hành vi không xác định.
int* bad_pointer() {
    int local = 42;
    return &local;  // Trả địa chỉ biến tự động sắp hết lifetime.
}
~~~

Khi `bad_pointer` kết thúc, `local` không còn sống. Việc dereference con trỏ trả về không hợp lệ. Lỗi tương tự xảy ra nếu hai alias cùng trỏ vùng heap và một alias **giải phóng vùng ấy** trong khi alias khác vẫn được dùng.

Python/Java với quản lý bộ nhớ tự động ngăn nhiều lỗi dangling pointer ở tầng code thông thường, nhưng **không loại bỏ logic aliasing**, rò rỉ tham chiếu, chi phí GC hoặc những rủi ro trong native extensions/FFI.

### 9.7. Tái sử dụng vùng nhớ không làm hai đối tượng thành một

Một allocator có thể dùng lại địa chỉ của object đã hủy cho object được tạo sau đó. Điều này không có nghĩa hai object ấy **cùng identity trong một thời điểm**, và không thể dùng địa chỉ cũ làm một handle vĩnh viễn.

Trong hệ thống có object pool, generation counter hoặc ID có phiên bản có thể giúp phát hiện việc **slot bị tái sử dụng**. Đây là một tình huống tương tự vấn đề *ABA* trong concurrency: cùng một vị trí hoặc giá trị được quan sát lại sau những thay đổi trung gian không có nghĩa trạng thái chưa từng thay đổi.

## 10. API và quyền sở hữu: ai được phép thay đổi dữ liệu?

### 10.1. Mô tả hợp đồng sử dụng tham chiếu

Một API nhận dữ liệu mutable nên trả lời:

1. Hàm **đọc nhưng không sửa** đầu vào, hay có thể mutate?
2. Nếu mutate, có làm đổi **cấu trúc ngoài**, **các object con**, hay cả hai?
3. Kết quả trả về là **bản sao**, **view**, hay **alias** của đầu vào?
4. Người gọi có còn quyền mutate sau khi truyền object không?
5. Hàm có giữ tham chiếu để sử dụng **sau khi lời gọi kết thúc** không?
6. Có hỗ trợ truy cập đồng thời hay phải đồng bộ?
7. Ai chịu trách nhiệm quản lý **lifetime** và tài nguyên?

Không nhất thiết đưa cả bảy dòng vào docstring của hàm nhỏ; nhưng với interface được nhiều module dùng, chúng là những cam kết quan trọng.

### 10.2. Trả về snapshot thay vì lộ list nội bộ

~~~python
class StudentRegistry:
    def __init__(self):
        self._names: list[str] = []

    def register(self, name: str) -> None:
        if not name:
            raise ValueError("Tên không được trống")
        self._names.append(name)

    def names_snapshot(self) -> tuple[str, ...]:
        return tuple(self._names)


registry = StudentRegistry()
registry.register("An")
snapshot = registry.names_snapshot()

registry.register("Bình")
assert snapshot == ("An",)
assert registry.names_snapshot() == ("An", "Bình")
~~~

`names_snapshot` tạo tuple mới giữ những **chuỗi bất biến** ở thời điểm gọi, không bị thay đổi khi danh sách nội bộ được append sau đó. Với **object mutable** thay vì chuỗi, tuple chỉ bảo vệ **cấu trúc ngoài** chứ không tạo snapshot sâu cho trạng thái con.

### 10.3. Trả về view: giảm copy nhưng có quan hệ sống

Một **view** có thể cho phép truy cập vào dữ liệu đang được quản lý mà không sao chép toàn bộ. Lợi ích: giảm RAM và có thể cập nhật tức thời khi nguồn thay đổi. Đổi lại người gọi có thể thấy thay đổi ngoài ý muốn hoặc đối mặt với quy tắc vô hiệu hóa khi vùng lưu trữ đổi.

Ví dụ `memoryview` Python có thể tạo một góc nhìn tới một vùng buffer:

~~~python
data = bytearray(b"abc")
view = memoryview(data)

view[1] = ord("Z")
assert data == bytearray(b"aZc")

view.release()
~~~

Đây là **chia sẻ buffer**, không phải sao chép. Những thao tác resize `bytearray` khi còn view đang hoạt động có thể bị hạn chế bởi runtime; cần tuân theo hợp đồng của buffer protocol. Không được coi view như một mảng độc lập tự giữ bản sao byte cũ.

### 10.4. Defensive copy khi nhận dữ liệu đầu vào

~~~python
class Playlist:
    def __init__(self, songs: list[str]):
        self._songs = list(songs)  # Copy cấu trúc list ngoài.

    def titles(self) -> tuple[str, ...]:
        return tuple(self._songs)


external = ["A", "B"]
playlist = Playlist(external)
external.append("C")

assert playlist.titles() == ("A", "B")
~~~

Sao chép ở constructor tránh việc caller sửa **danh sách đầu vào** sau khi khởi tạo làm thay đổi list của Playlist. Ví dụ an toàn vì các phần tử là chuỗi immutable. Nếu phần tử là object bài hát mutable, việc sao chép list ngoài không ngăn người gọi sửa trường của object bài hát đang chia sẻ.

### 10.5. Ownership transfer: tránh copy bằng cách đổi quyền

Một API có thể quy định **người gọi chuyển quyền sở hữu** object cho thành phần nhận, và từ đó không được sử dụng hoặc mutate object cũ. Về mặt kỹ thuật, Python không tự cấm người gọi tiếp tục giữ tham chiếu như sau:

~~~python
items = [1, 2]
queue = []
queue.append(items)
items.append(3)  # Python cho phép, dù hợp đồng chuyển quyền có thể cấm.
~~~

Vì vậy trong ngôn ngữ không kiểm tra ownership ở compile-time, chuyển quyền chủ yếu dựa vào **tài liệu, kiểu API, copy hoặc ràng buộc runtime**. Trong Rust, hệ thống ownership và borrow checking có thể **áp đặt nhiều hạn chế sử dụng sau move và alias mutable tại thời điểm biên dịch**.

### 10.6. Immutability và structural sharing

Sao chép toàn bộ dữ liệu sau mỗi thay đổi có thể quá tốn. Các **cấu trúc dữ liệu persistent/immutable** có thể tái sử dụng những phần không đổi của cấu trúc cũ:

~~~text
Phiên bản 1: Root1 → A → B → C
                      \
                       D

Phiên bản 2: Root2 → A' → B' → C'    (nhánh đổi)
                        \
                         D          (nhánh không đổi dùng chung)
~~~

**Structural sharing** là chia sẻ các nút *bất biến* giữa nhiều phiên bản. Vì các nút được dùng chung không bị mutate, hai phiên bản có thể cùng tồn tại mà không gây hiệu ứng thay đổi ngoài ý muốn.

Điều này khác việc chia sẻ một **list mutable** rồi để cả hai phiên bản cùng sửa. Persistent data structures thường cần metadata và chi phí thao tác khác; có thể dùng nhiều cấp phát hơn nhưng giảm lượng dữ liệu phải sao chép so với deep copy toàn bộ.

### 10.7. Copy-on-write: sao chép khi sắp thay đổi

**Copy-on-write (COW)** cho phép nhiều bên chia sẻ một vùng dữ liệu **cho đến khi có bên cần ghi**. Khi đó hệ thống tạo bản riêng theo quy tắc rồi áp dụng mutation, nhằm giữ dữ liệu của các bên khác không đổi.

Đây là **một chiến lược có quản lý**, không phải đặc tính tự động của phép gán Python. COW có thể thực hiện ở tầng thư viện, cấu trúc dữ liệu hoặc bộ nhớ ảo OS. Người sử dụng vẫn cần hiểu **điều gì được sao chép** (toàn bộ object, page, nút cây), **khi nào sao chép** và chi phí đỉnh.

Một COW làm giảm copy khi chủ yếu đọc, nhưng khi nhiều bên cùng ghi nhiều vùng khác nhau, số bản sao và chi phí theo dõi chia sẻ có thể cao. Lựa chọn phải dựa vào phân bố đọc/ghi và yêu cầu nhất quán.

## 11. JavaScript và Java: chia sẻ đối tượng dù “truyền giá trị”

### 11.1. JavaScript: `const` khóa binding, không đóng băng object

~~~javascript
const values = [1, 2];
const alias = values;

alias.push(3);
console.log(values); // [1, 2, 3]

// values = [7, 8]; // TypeError: không thể gán lại const binding.
~~~

Trong JavaScript, `const` ngăn việc **gán lại binding** của tên `values`, nhưng **không làm mảng hay object được tham chiếu trở thành immutable**. `values.push` và `alias.push` đều có thể mutate cùng array.

Với `let`, có thể gán lại binding:

~~~javascript
let first = { count: 1 };
const second = first;

first = { count: 9 };
second.count += 1;

console.log(first.count);  // 9
console.log(second.count); // 2
~~~

`first` sau phép gán lại trỏ tới object mới, còn `second` tiếp tục trỏ tới object cũ. Mutation qua `second` không làm object mới của `first` thay đổi.

### 11.2. JavaScript: primitive và object có quy tắc chia sẻ khác

Các giá trị primitive như `number`, `boolean`, `string`, `bigint`, `symbol`, `null` và `undefined` không có các thao tác mutate trạng thái nội bộ như một object array tùy ý.

~~~javascript
let x = 10;
let y = x;
y += 1;
console.log(x, y); // 10, 11

const a = { score: 10 };
const b = a;
b.score += 1;
console.log(a.score); // 11
~~~

Cách nói phổ biến “JavaScript truyền object theo tham chiếu” dễ gây nhầm rằng hàm có thể **gán lại binding của người gọi**. Chính xác hơn, khi truyền một object, **giá trị tham chiếu tới object** được truyền theo mô hình ngôn ngữ; hàm có thể mutate object nhưng không gán lại biến ở caller chỉ bằng cách gán lại tham số.

~~~javascript
function replaceLocal(input) {
  input = { score: 0 };
}

const state = { score: 5 };
replaceLocal(state);
console.log(state.score); // 5
~~~

### 11.3. Spread và Object.assign là shallow copy

~~~javascript
const original = {
  name: "A",
  options: { theme: "light" }
};

const copied = { ...original };
copied.name = "B";
copied.options.theme = "dark";

console.log(original.name);          // "A"
console.log(original.options.theme); // "dark"
console.log(copied.options === original.options); // true
~~~

Phép object spread tạo object ngoài mới, nhưng trường `options` vẫn cùng trỏ tới object lồng bên trong. Với array spread `[...items]`, các phần tử object cũng vẫn dùng chung tham chiếu.

`Object.assign({}, original)` cũng là một cách **copy các thuộc tính ở tầng ngoài** theo quy tắc tương ứng, không tự đệ quy nhân bản mọi object con. Cần lưu ý getters, property descriptors và prototype có thể làm hành vi copy object phức tạp hơn một sơ đồ JSON đơn giản.

### 11.4. Object.freeze và structuredClone

~~~javascript
const frozen = Object.freeze({
  flags: { debug: false }
});

// frozen.flags = { debug: true }; // Không hợp lệ theo chính sách freeze.
frozen.flags.debug = true;        // Object lồng không tự được freeze.
console.log(frozen.flags.debug);  // true
~~~

`Object.freeze` thường chỉ đóng băng **object ngoài ở một cấp**, không tự làm bất biến sâu tất cả object lồng trong. Với module cần dữ liệu bất biến sâu, cần cơ chế **recursive freeze phù hợp, persistent data structures hoặc thiết kế kiểu dữ liệu**.

Trong môi trường JavaScript hỗ trợ **`structuredClone`**, có thể sao chép sâu nhiều kiểu dữ liệu được hỗ trợ, kể cả nhiều đồ thị có chu trình:

~~~javascript
const original = {
  profile: { name: "A" },
  scores: [1, 2]
};

const cloned = structuredClone(original);
cloned.profile.name = "B";

console.log(original.profile.name); // "A"
console.log(cloned.profile.name);   // "B"
~~~

`structuredClone` **không sao chép được mọi thứ** như function, một số object đặc thù hoặc tài nguyên host, và có thể có cơ chế **transfer** với những kiểu transferable làm vùng gốc không còn được sử dụng theo cách cũ. Không được coi đây là công cụ clone mọi kiểu bất kỳ hoặc thay thế một hợp đồng serialization.

### 11.5. Java: gán biến reference và sửa object

Java phân biệt **primitive values** và **reference values**. Với array:

~~~java
public class ArrayAlias {
    static void setFirst(int[] values) {
        values[0] = 99;
    }

    static void replaceLocal(int[] values) {
        values = new int[] {7, 8};
    }

    public static void main(String[] args) {
        int[] a = {1, 2};
        int[] b = a;

        setFirst(b);
        assert a[0] == 99;

        replaceLocal(b);
        assert a.length == 2;
        assert a[0] == 99;
    }
}
~~~

`a` và `b` chứa **cùng một reference value** dẫn tới array object. Hàm `setFirst` mutate array; hàm `replaceLocal` chỉ gán lại biến tham số `values` bên trong hàm.

Java thường được mô tả là **pass-by-value**: cả primitive value lẫn **giá trị tham chiếu object** được chuyển vào tham số bằng cách truyền giá trị. Nó **không cho phép** sửa trực tiếp binding của biến caller bằng cách gán lại tham số.

### 11.6. Java: `==` và `equals`

~~~java
import java.util.ArrayList;
import java.util.List;

public class EqualityExample {
    public static void main(String[] args) {
        List<Integer> a = new ArrayList<>(List.of(1, 2));
        List<Integer> b = new ArrayList<>(List.of(1, 2));
        List<Integer> alias = a;

        assert a.equals(b); // Nội dung List bằng nhau.
        assert a != b;      // Hai object khác nhau.
        assert a == alias;  // Cùng reference object.
    }
}
~~~

`==` với hai reference trong Java kiểm tra **cùng đối tượng hay không**; `equals` là phương thức có thể được kiểu dữ liệu triển khai để so **giá trị**. Với số kiểu primitive như `int`, `==` so giá trị số theo quy tắc của kiểu.

### 11.7. Java collection: unmodifiable view không phải snapshot sâu

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class ViewExample {
    public static void main(String[] args) {
        ArrayList<String> mutable = new ArrayList<>();
        mutable.add("A");

        List<String> view =
            Collections.unmodifiableList(mutable);

        mutable.add("B");
        assert view.size() == 2;
        // view.add("C") sẽ ném UnsupportedOperationException.
    }
}
~~~

`unmodifiableList` trong ví dụ là **view không cho mutate qua view**, nhưng nguồn `mutable` vẫn có thể thay đổi và view có thể phản ánh thay đổi ấy. Đây là khác biệt quan trọng giữa **không cho sửa qua giao diện** và **snapshot bất biến, độc lập với nguồn**.

`List.copyOf` có thể tạo một danh sách không cho mutate và không phản ánh thay đổi cấu trúc từ nguồn trong cách dùng chuẩn, nhưng vẫn chỉ giữ **tham chiếu tới các phần tử**: nếu phần tử là object mutable, trạng thái của nó vẫn có thể bị thay đổi qua alias ngoài. Không nên nhầm một danh sách **unmodifiable** với **deep immutable object graph**.

### 11.8. Không suy từ cú pháp giống nhau sang ngữ nghĩa giống nhau

| Tình huống | Python | JavaScript | Java |
| --- | --- | --- | --- |
| Gán hai tên tới một list/array object | Hai tên cùng tham chiếu list | Hai binding cùng tham chiếu array | Hai biến reference cùng trỏ array |
| Gán lại tham số trong hàm | Không sửa binding caller | Không sửa binding caller | Không sửa biến caller |
| Sửa trường/phần tử qua tham số | Caller thấy mutation nếu cùng object | Caller thấy mutation nếu cùng object | Caller thấy mutation nếu cùng object |
| Kiểu bất biến thông thường | `int`, `str`, `tuple` ngoài | Primitive values | `String` là immutable |
| Shallow copy | `list.copy()`, `dict.copy()` | Spread/assign | `clone()` của array hoặc copy collection theo API |
| Deep copy tổng quát | `copy.deepcopy` cho kiểu hỗ trợ | `structuredClone` cho kiểu hỗ trợ | Không có một phép deep-copy chung cho mọi object |

Cùng là “gán tham chiếu” nhưng **kiểu object, API, equality, copy và quản lý bộ nhớ** khác nhau. Bài học chung là cần tìm **đối tượng đang được mutate** và **các đường dẫn tới nó**.

## 12. C và C++: tham chiếu, con trỏ, giá trị và vòng đời

### 12.1. Gán giá trị cho kiểu số và tham chiếu C++

~~~cpp
int a = 10;
int b = a;
b = 20;
// a vẫn bằng 10, b bằng 20.

int& alias = a;
alias = 30;
// a nay bằng 30.
~~~

Trong ví dụ đầu, `b` là một biến `int` riêng chứa bản sao giá trị của `a`; gán `b` không đổi `a`. Trong ví dụ sau, `alias` là **reference** đã liên kết với `a`; gán qua alias sửa chính `a`.

Trong C++, một reference thông thường không thể được **reseat** sang object khác bằng phép gán sau khi bind. `alias = b` nghĩa là gán **giá trị của b vào a**, không chuyển `alias` để tham chiếu b.

### 12.2. Con trỏ có thể đổi đối tượng được trỏ tới

~~~cpp
int a = 10;
int b = 20;

int* p = &a;
*p = 11;
// a == 11.

p = &b;
*p = 21;
// b == 21, còn a vẫn 11.
~~~

`p` giữ một địa chỉ/con trỏ tới object thích hợp. `*p` truy cập object mà p đang trỏ. Gán `p = &b` đổi **giá trị con trỏ**; gán `*p = 21` mutate **object đích**. Hai thao tác khác nhau tương tự rebinding so với mutation, nhưng phải tuân các quy tắc C++ về lifetime, type và aliasing.

### 12.3. Truyền tham trị và tham chiếu trong C++

~~~cpp
#include <vector>

void modify_copy(std::vector<int> values) {
    values.push_back(9);
}

void modify_original(std::vector<int>& values) {
    values.push_back(9);
}

void read_only(const std::vector<int>& values) {
    // values.push_back(9); // Không được phép qua const reference.
    (void)values.size();
}

int main() {
    std::vector<int> data = {1, 2};
    modify_copy(data);
    // data vẫn là {1, 2}.
    modify_original(data);
    // data thành {1, 2, 9}.
    read_only(data);
}
~~~

`std::vector<int> values` **pass by value** tạo vector parameter riêng theo ngữ nghĩa giá trị; sao chép vector chứa các số `int` tạo nội dung phần tử độc lập. `std::vector<int>&` là **pass by reference**, có thể mutate vector gốc. `const std::vector<int>&` ngăn các thao tác mutate vector **qua tham chiếu ấy**, nhưng không tự loại trừ những alias writable ở nơi khác.

### 12.4. Const view có thể không đủ để bảo vệ đồ thị con

~~~cpp
#include <memory>
#include <vector>

void inspect(
    const std::vector<std::shared_ptr<int>>& values
) {
    // Không thể push_back vào vector qua const reference.
    *values[0] = 42; // Vẫn có thể sửa int được shared_ptr trỏ tới.
}
~~~

`const` ở đây áp dụng lên **vector container**, trong khi phần tử `shared_ptr<int>` có thể truy cập một `int` mutable qua dereference. Vì vậy đây không phải **deep const** cho toàn bộ đồ thị tham chiếu.

Nếu muốn bảo vệ dữ liệu đích qua con trỏ đó, có thể xem `shared_ptr<const int>` hoặc các cấu trúc value/ownership phù hợp. Ngay cả khi một đường truy cập là read-only, một alias mutable khác vẫn có thể thay đổi object theo quy tắc đồng bộ và lifetime.

### 12.5. Copy vector có phần tử con trỏ thông minh

~~~cpp
#include <memory>
#include <vector>

auto ptr = std::make_shared<int>(5);
std::vector<std::shared_ptr<int>> first = {ptr};
auto second = first;

*second[0] = 8;
// *first[0] cũng bằng 8.
~~~

`second` là **vector object riêng**, nhưng bản sao của từng `shared_ptr` vẫn cùng quản lý **object int đích**. Vì vậy “copy vector” **không có nghĩa copy sâu toàn bộ những object được trỏ tới**. Với `std::vector<std::vector<int>>`, phép copy theo ngữ nghĩa giá trị sẽ sao chép các vector con và các giá trị int của chúng; loại phần tử quyết định mức chia sẻ.

### 12.6. Aliasing và tối ưu compiler

Trong code cấp thấp, compiler muốn biết hai con trỏ có thể cùng trỏ vào vùng nhớ hay không. Nếu có khả năng alias, phép ghi qua một con trỏ có thể làm đổi dữ liệu đọc qua con trỏ khác, khiến compiler phải thận trọng khi giữ giá trị trong thanh ghi hoặc sắp xếp lại thao tác.

Các quy tắc aliasing, bộ nhớ và tối ưu của C/C++ phức tạp; không được tự ép compiler giả định hai con trỏ độc lập nếu thực tế có thể alias. Vi phạm quy tắc ngôn ngữ có thể gây **undefined behavior**, khiến chương trình chạy “có vẻ đúng” ở bản debug nhưng sai sau tối ưu.

Điều học viên cần nhớ ở đây không phải từng điều khoản của chuẩn, mà là: **aliasing ảnh hưởng cả tính đúng của phép biến đổi compiler**, không chỉ khả năng nhìn thấy mutation trong code ứng dụng.

### 12.7. Container thay vùng lưu trữ làm con trỏ nội bộ mất hiệu lực

~~~cpp
#include <vector>

std::vector<int> v = {10, 20};
int* first_address = &v[0];

const auto old_capacity = v.capacity();
v.reserve(old_capacity + 1);

// Không dereference first_address nữa: reserve đã gây reallocation.
int* current_address = &v[0];
(void)current_address;
~~~

Khi `std::vector` tái cấp phát, con trỏ/tham chiếu/iterator tới các phần tử ở vùng cũ bị **invalidated**. Giá trị logic `v[0]` vẫn là 10, nhưng **đường truy cập cũ** không còn hợp lệ. Việc dùng nó có thể dẫn đến hành vi không xác định.

Không nên nhầm **còn object logic** với **còn địa chỉ vật lý cũ**. Đây là một loại lỗi tương tác giữa aliasing, cấu trúc dữ liệu và quản lý lifetime.

### 12.8. Raw pointer, shared ownership và unique ownership

Một số chiến lược C++:

- **Giá trị trực tiếp:** sao chép/move theo kiểu, phù hợp dữ liệu có ownership đơn giản.
- **`T*` raw pointer:** chỉ đường truy cập; bản thân kiểu con trỏ **không thể hiện rõ ai sở hữu** và giải phóng object.
- **`std::unique_ptr<T>`:** biểu diễn quyền sở hữu độc quyền ở mức smart pointer; chuyển giao ownership bằng move.
- **`std::shared_ptr<T>`:** nhiều chủ sở hữu chia sẻ quyền giữ object sống thông qua reference counting, nhưng **không tự đồng bộ các phép ghi vào object đích**.

Nếu dùng `shared_ptr` để chia sẻ một object mutable giữa nhiều luồng, cần cơ chế đồng bộ cho chính **trạng thái bên trong object**. Reference counting thread-safe theo hợp đồng của control block không đồng nghĩa mọi field của object được bảo vệ.

## 13. Rust: ownership và borrowing làm rõ quyền alias mutable

### 13.1. Tại sao Rust quan tâm tới aliasing?

Rust thiết kế hệ thống **ownership và borrowing** để ngăn nhiều lỗi lifetime và truy cập mutable không hợp lệ trong code safe. Một nguyên tắc cơ bản:

- Có thể có nhiều **shared references `&T`** để đọc trong phạm vi phù hợp.
- Hoặc có **mutable reference `&mut T`** cho một vùng dữ liệu, với quy tắc độc quyền truy cập trong thời gian borrow có hiệu lực.

Đây là mô hình khái niệm. Những quy tắc chính xác liên quan lifetime, reborrowing, interior mutability và unsafe code có thể phức tạp hơn.

### 13.2. Borrow đọc và borrow ghi

~~~rust
fn main() {
    let mut values = vec![1, 2];

    let first_read = &values;
    let second_read = &values;
    assert_eq!(first_read.len(), second_read.len());

    // Sau lần sử dụng cuối của các shared borrows ở trên:
    let writer = &mut values;
    writer.push(3);
    assert_eq!(values, vec![1, 2, 3]);
}
~~~

Safe Rust cho phép nhiều tham chiếu đọc đồng thời khi hợp lệ. Khi cần mutation độc quyền, borrow checker kiểm tra những ràng buộc giúp tránh việc vừa giữ một tham chiếu đọc đang được sử dụng vừa sửa cùng dữ liệu theo cách không hợp lệ.

### 13.3. Một ví dụ bị Rust ngăn ở compile-time

~~~rust
// Mã minh họa KHÔNG hợp lệ theo quy tắc borrow.
// fn main() {
//     let mut values = vec![1, 2];
//     let read = &values;
//     let write = &mut values;   // Mutable borrow xung đột.
//     write.push(3);
//     println!("{:?}", read);    // Read borrow vẫn còn cần sử dụng.
// }
~~~

Khác với ngôn ngữ cho phép caller mutate object qua alias bất kỳ rồi mới phát sinh lỗi logic, Rust safe code có thể **bác bỏ những lịch sử sử dụng tham chiếu không hợp lệ trước khi chạy**.

### 13.4. Move không giống copy một tham chiếu

~~~rust
fn main() {
    let original = vec![1, 2];
    let moved = original; // Chuyển ownership.
    assert_eq!(moved, vec![1, 2]);
    // original không còn được sử dụng sau move.
}
~~~

Với `Vec<T>` không triển khai `Copy`, phép gán `let moved = original` **chuyển quyền sở hữu**, không deep-copy các phần tử, cũng không tạo hai owner tự do truy cập cùng một vector.

Muốn một vector độc lập:

~~~rust
fn main() {
    let original = vec![1, 2];
    let cloned = original.clone();
    assert_eq!(original, cloned);
}
~~~

`Vec<i32>::clone()` tạo vector lưu các giá trị i32 riêng theo ngữ nghĩa clone. Nhưng với vector chứa `Rc<RefCell<T>>` hoặc smart pointer chia sẻ, `clone` của phần tử có thể **tăng số owner chia sẻ**, không clone sâu object T.

### 13.5. Rust vẫn có chia sẻ mutable có kiểm soát

Rust không cấm mọi chia sẻ trạng thái:

- `Rc<T>` cho phép **shared ownership đơn luồng**.
- `RefCell<T>` cho phép interior mutability với các kiểm tra borrow **khi chạy**.
- `Arc<T>` chia sẻ ownership với reference counting thích hợp cho ngữ cảnh đa luồng.
- `Mutex<T>` hoặc `RwLock<T>` kiểm soát truy cập mutable đồng thời khi dùng đúng.

Ví dụ:

~~~rust
use std::cell::RefCell;
use std::rc::Rc;

fn main() {
    let shared = Rc::new(RefCell::new(vec![1]));
    let alias = Rc::clone(&shared);

    alias.borrow_mut().push(2);
    assert_eq!(*shared.borrow(), vec![1, 2]);
}
~~~

`Rc::clone` không copy sâu vector; nó tạo một owner mới cùng tham chiếu `RefCell` chung. `RefCell` áp dụng borrow rules **tại runtime**, và có thể panic nếu vi phạm. `Rc<RefCell<T>>` không phù hợp để tự ý chia sẻ qua nhiều luồng; dùng các cấu trúc đồng bộ phù hợp như `Arc<Mutex<T>>` khi cần.

### 13.6. Lợi ích và chi phí của ownership rõ ràng

Kiểm soát aliasing giúp compiler và người viết dễ suy luận:

- Ai được sửa object ở thời điểm nào?
- Object nào phải còn sống khi tham chiếu được dùng?
- Có thể di chuyển dữ liệu mà không copy không?
- Có thể chia sẻ an toàn giữa các tác vụ không?

Đổi lại, người viết phải mô hình hóa quyền sở hữu, lifetime và những trường hợp cần interior mutability. **Rust không loại bỏ mọi bug logic**, nhưng cung cấp nhiều cơ chế ở ngôn ngữ để giới hạn những cách sử dụng alias mutable không hợp lệ trong safe code.

## 14. Chia sẻ dữ liệu giữa luồng và tác vụ: aliasing trở thành vấn đề đồng thời

### 14.1. Một đối tượng mutable được chia sẻ giữa hai luồng

Giả sử hai luồng cùng cập nhật một bộ đếm ban đầu là 0:

~~~text
counter.value = 0
Thread A muốn counter += 1
Thread B muốn counter += 1
~~~

Ở mức thao tác logic “đọc – tính – ghi”, có thể xảy ra:

| Thời điểm | Luồng A | Luồng B | Giá trị đang lưu |
| --- | --- | --- | ---: |
| 1 | Đọc 0 | — | 0 |
| 2 | — | Đọc 0 | 0 |
| 3 | Tính 0+1 | — | 0 |
| 4 | — | Tính 0+1 | 0 |
| 5 | Ghi 1 | — | 1 |
| 6 | — | Ghi 1 | 1 |

Kết quả là **1 thay vì 2**: một lần tăng đã bị mất, gọi là **lost update**. Cả hai đường truy cập cùng dẫn tới một trạng thái mutable, nhưng các thao tác không được bảo đảm nguyên tử theo lịch thực thi minh họa.

Trong code máy thật, compiler, CPU, memory model và runtime có thể làm tình huống phức tạp hơn bảng này. Đây là **mô hình interleaving để giải thích một loại race**, không phải cam kết lịch thực thi cụ thể của mọi ngôn ngữ.

### 14.2. Data race và race condition không hoàn toàn là một

**Race condition** là lỗi/hành vi phụ thuộc vào thứ tự các sự kiện đồng thời theo cách không được kiểm soát. **Data race** có định nghĩa kỹ thuật tùy memory model của ngôn ngữ; thường liên quan những truy cập xung đột đến cùng vùng nhớ mà không có quan hệ đồng bộ cần thiết.

Trong C++, một **data race** trên object thông thường có thể gây **undefined behavior**, không chỉ “thỉnh thoảng đếm sai 1”. Trong một hệ thống có mutex bảo vệ từng lần đọc/ghi riêng nhưng vẫn tách kiểm tra khỏi cập nhật, có thể không có data race ở mức truy cập ô nhưng vẫn có **race condition logic** giữa hai bước.

Do đó khóa từng getter/setter chưa chắc bảo vệ bất biến nghiệp vụ kiểu “kiểm tra còn hàng rồi trừ hàng” nếu hai thao tác không được **gộp trong một vùng đồng bộ/giao dịch**.

### 14.3. Đồng bộ làm rõ quyền mutation

Ví dụ Java minh họa một bộ đếm:

~~~java
public class SafeCounter {
    private int value = 0;

    public synchronized void increment() {
        value += 1;
    }

    public synchronized int get() {
        return value;
    }
}
~~~

Với mọi truy cập tới `value` thông qua các phương thức được đồng bộ đúng trên cùng monitor, các lời gọi `increment` không bị mất cập nhật theo cách bảng trên và có bảo đảm visibility tương ứng của Java Memory Model.

Tuy nhiên, nếu một luồng kiểm tra `if (counter.get() < limit)` rồi gọi `counter.increment()`, hai lời gọi riêng có thể bị luồng khác xen vào. Muốn giữ ràng buộc **không vượt giới hạn**, cần thao tác `incrementIfBelow(limit)` kiểm tra và cập nhật **trong cùng vùng đồng bộ**.

### 14.4. Python: lock cho trạng thái được chia sẻ

~~~python
from threading import Lock


class Counter:
    def __init__(self):
        self._value = 0
        self._lock = Lock()

    def increase(self) -> None:
        with self._lock:
            self._value += 1

    def read(self) -> int:
        with self._lock:
            return self._value
~~~

`Lock` làm rõ quy tắc đồng bộ của đối tượng: các thao tác qua hai phương thức này bảo vệ cùng `_value` bằng cùng khóa. Điều kiện là **mọi nơi truy cập trạng thái cần bảo vệ đều tuân theo quy tắc**.

Không nên dựa vào giả định “Python có GIL nên mọi câu lệnh `x += 1` trên đối tượng chia sẻ đều nguyên tử”. Chi tiết GIL khác nhau theo trình triển khai/phiên bản/cấu hình; các bước cấp cao, thư viện native và thao tác có thể thả GIL làm hành vi khác dự đoán. Đồng bộ phải dựa trên **hợp đồng concurrency**, không dựa vào may mắn của runtime.

### 14.5. Async tasks cũng có thể chia sẻ alias

Ngay cả trong một luồng, hai tác vụ `async` có thể xen kẽ khi gặp `await`. Ví dụ mô hình:

~~~python
# Pseudocode Python asyncio để suy luận, không chạy song song OS threads.
async def add_one(state, pause):
    old = state["count"]
    await pause()
    state["count"] = old + 1
~~~

Nếu hai tác vụ đọc cùng `old=0` trước khi mỗi tác vụ `await`, sau khi tiếp tục cả hai có thể ghi 1; kết quả mất cập nhật. Cần quản lý trạng thái bằng **async lock**, actor/message queue hoặc gom phần đọc–sửa–ghi thành thao tác không bị xen kẽ phù hợp với mô hình tác vụ.

Đừng nghĩ “không có thread” đồng nghĩa **không có bất đồng bộ hoặc race logic**. Câu hỏi quan trọng là **có điểm nào cho phép một thao tác khác nhìn/sửa trạng thái giữa các bước không**.

### 14.6. CPU memory visibility và thứ tự thao tác

Trên hệ thống đa lõi, compiler và CPU có thể sắp xếp lại hoặc trì hoãn một số thao tác theo memory model. Một thread ghi `ready=True` và thread khác đọc `ready` không tự tạo mọi bảo đảm nhìn thấy đúng dữ liệu liên quan nếu dùng biến không đồng bộ theo quy tắc ngôn ngữ.

Công cụ như **mutex, atomic operations, memory barriers và channels** giúp thiết lập thứ tự quan sát được/happens-before theo mô hình ngôn ngữ. Những phép cộng nguyên tử không tự bảo vệ cả một **bất biến nhiều trường**; có thể cần transaction hoặc vùng khóa lớn hơn.

### 14.7. Immutability và ownership giúp giảm chia sẻ mutable

Các chiến lược phổ biến:

1. **Dữ liệu immutable:** nhiều bên đọc cùng một snapshot, không ai mutate nó.
2. **Single writer:** chỉ một thành phần sở hữu quyền ghi, các bên khác gửi thông điệp.
3. **Thread/task confinement:** mỗi tác vụ giữ state riêng, không chia sẻ object mutable tùy ý.
4. **Copy/snapshot:** chuyển bản độc lập cho một tác vụ cần thay đổi.
5. **Lock/transaction:** mọi mutation trên state chung qua một giao diện đồng bộ.
6. **Atomic data types:** dùng khi thao tác và hợp đồng phù hợp với mức nguyên tử cung cấp.

Không có chiến lược nào luôn rẻ nhất. Copy lớn có thể tốn RAM, lock có thể gây contention/deadlock, immutable persistent structures có metadata và phí cấp phát, còn single writer có thể tạo điểm nghẽn. Phải chọn theo **tính đúng, lưu lượng và giới hạn độ trễ**.

### 14.8. Shared ownership không tự đồng nghĩa thread-safe

Một `shared_ptr` trong C++ hoặc `Arc<T>` trong Rust giúp **quản lý vòng đời object** giữa nhiều chủ sở hữu. Điều đó khác với việc mọi phép ghi vào **dữ liệu đích** đều được bảo vệ. Một object được giữ sống an toàn vẫn có thể bị sửa sai bởi nhiều luồng.

Vì vậy cần phân biệt ba câu hỏi:

| Câu hỏi | Ví dụ cơ chế |
| --- | --- |
| Object còn sống khi có người dùng? | Ownership, reference counting, GC |
| Ai được mutate object? | Mutable borrow, encapsulation, single writer |
| Khi nhiều tác vụ truy cập, thứ tự/visibility thế nào? | Mutex, atomics, transactions, message passing |

Một chương trình đúng cần giải quyết đúng **cả những câu hỏi liên quan**, không chỉ có một smart pointer.

## 15. Liên hệ aliasing với cấu trúc dữ liệu, OS, mạng và cơ sở dữ liệu

### 15.1. Hai collection có thể chứa cùng một object nghiệp vụ

Giả sử một hệ thống quản lý sinh viên giữ:

~~~python
students_by_id = {}
students_in_class = []

student = {"id": "S01", "grade": 7}
students_by_id[student["id"]] = student
students_in_class.append(student)

students_by_id["S01"]["grade"] = 9
assert students_in_class[0]["grade"] == 9
~~~

Dictionary và list là hai collection khác nhau, nhưng cùng giữ **tham chiếu tới một dictionary sinh viên**. Thay đổi điểm qua một chỉ mục xuất hiện qua chỉ mục còn lại.

Đây có thể là **thiết kế hữu ích** khi muốn mọi nơi nhìn cùng trạng thái. Nó trở thành lỗi khi một thành phần tưởng mình đã tạo bản snapshot độc lập. Nếu cần lịch sử điểm theo thời gian, hãy lưu **record bất biến có phiên bản** hoặc bản sao theo hợp đồng thay vì dựa trên một object mutable liên tục bị cập nhật.

### 15.2. Cấu trúc dữ liệu nhiều view

Một danh sách các object có thể đồng thời được lập chỉ mục bằng:

- `by_id[id]` để tìm nhanh.
- `by_category[category]` để nhóm.
- `recent_items` để hiển thị các mục mới.

Nếu các cấu trúc này giữ cùng reference tới object, thay đổi một trường như `status` có thể được nhìn thấy ở cả ba nơi. Nhưng nếu **key chỉ mục** phụ thuộc vào trường bị thay đổi — ví dụ category đổi từ A sang B — các collection phụ có thể **không tự cập nhật vị trí lưu chỉ mục**.

Aliasing giúp chia sẻ **object hiện tại**, nhưng không giải quyết tự động tính **nhất quán của tất cả chỉ mục**. Người viết phải cập nhật chỉ mục, dùng một kho dữ liệu chuẩn và tái xây view, hoặc thiết kế giao diện mutation bảo vệ bất biến.

### 15.3. Bộ nhớ dùng chung trong một tiến trình và giữa tiến trình

Hai biến trong cùng một tiến trình có thể trỏ tới một object trong heap. Nhưng **hai tiến trình thông thường có không gian địa chỉ ảo riêng**, nên một địa chỉ cùng số không có nghĩa chúng đang nhìn **cùng object được chia sẻ**.

Muốn các tiến trình thực sự chia sẻ vùng nhớ, hệ điều hành có thể cung cấp **shared memory**, memory-mapped file với chế độ chia sẻ thích hợp hoặc cơ chế IPC. Với shared memory, các bên có thể nhìn thay đổi byte trong vùng chung nhưng phải xác định **cách đồng bộ**, layout dữ liệu, quyền truy cập và lifetime.

Một số hệ điều hành sử dụng **copy-on-write** sau `fork`: parent và child có thể ban đầu chia sẻ các trang vật lý nhưng khi một bên ghi, hệ thống có thể tạo trang riêng. Đây là chia sẻ ở **tầng page bộ nhớ**, khác với alias hai biến trong cùng một object của Python.

### 15.4. Memory-mapped file và views

Với một file được ánh xạ vào bộ nhớ, một hoặc nhiều view có thể cùng trỏ tới vùng nội dung file theo chế độ mapping. Tùy chế độ:

- **Shared mapping:** thay đổi có thể được chia sẻ/phản ánh theo quy tắc của OS.
- **Private/COW mapping:** thay đổi có thể tạo bản riêng và không ghi trở lại file theo cách như shared mapping.

Không được suy từ tên `mmap` rằng tất cả mutation tự được ghi bền vững ngay lập tức. Cần xét chế độ map, flush/fsync, file system, synchronization và khả năng bị lỗi I/O. Đây là lúc aliasing liên hệ trực tiếp tới **quyền truy cập và tính bền vững**.

### 15.5. Gửi dữ liệu qua mạng thường tạo một ranh giới bản sao/serialize

Ví dụ hai object trong cùng tiến trình cùng trỏ tới một list. Khi một object được **serialize thành JSON** rồi gửi qua HTTP và parse ở máy khác, phía nhận thường có **đồ thị object mới** được tạo từ dữ liệu đã truyền. Nó không tự có một tham chiếu sống tới vùng RAM trong tiến trình gửi.

~~~python
import json

original = {"items": [1, 2]}
wire = json.dumps(original)
received = json.loads(wire)

assert received == original
assert received is not original
assert received["items"] is not original["items"]

received["items"].append(3)
assert original["items"] == [1, 2]
~~~

**Serialization** chuyển dữ liệu sang một biểu diễn để lưu hoặc gửi; không phải mọi quan hệ alias và chu trình đều được bảo toàn. Ví dụ, JSON thông thường không có cơ chế tham chiếu object tùy ý hay vòng tròn; nếu một đồ thị cần bảo toàn identity, định dạng/protocol phải có quy tắc ID/reference rõ ràng.

### 15.6. Không đồng nhất alias object với hai bản ghi DB cùng khóa

Hai đối tượng ORM có cùng **primary key** có thể là:

1. Hai **instance khác nhau** trong RAM đại diện cho một hàng dữ liệu.
2. Một instance được tái sử dụng trong **identity map** của session.
3. Hai snapshot được đọc ở những thời điểm hoặc transaction khác nhau.

Ngữ nghĩa phụ thuộc ORM, session và chính sách theo dõi. **Cùng khóa DB** không tự chứng minh **cùng object identity trong RAM**; ngược lại, hai tham chiếu cùng object ORM không tự chứng minh dữ liệu trong DB đã commit hoặc còn mới nhất.

Một cache ORM hoặc identity map có thể giữ nhiều nơi cùng tham chiếu object mutable, làm thay đổi ở một chỗ xuất hiện tại chỗ khác trước cả khi ghi DB. Cần hiểu **dirty tracking, flush, commit, rollback, transaction isolation** của hệ thống đang dùng.

### 15.7. Cache dữ liệu mutable và lỗi “cache poisoning” logic

~~~python
cache = {"u1": {"roles": ["reader"]}}

def get_user_unsafe(user_id: str):
    return cache[user_id]


user = get_user_unsafe("u1")
user["roles"].append("admin")

assert cache["u1"]["roles"] == ["reader", "admin"]
~~~

Ví dụ này chỉ minh họa **lỗi chia sẻ tham chiếu**: API trả thẳng dictionary cached mutable, người gọi sửa dữ liệu cache. Đây **không phải cơ chế phân quyền an toàn** và không nên dùng cache như nguồn quyết định quyền chỉ dựa trên object có thể bị sửa tùy ý.

Cách thiết kế tốt hơn có thể gồm **snapshot bất biến**, API cập nhật có kiểm tra quyền, cache giữ dữ liệu immutable, hoặc read-only projection đủ rõ. Nếu một thành phần được phép mutate cache, việc vô hiệu hóa cache và đồng bộ với nguồn dữ liệu phải nằm trong hợp đồng.

### 15.8. UI state và shared mutable model

Trong một ứng dụng UI, hai component có thể cùng được truyền một object `settings`. Nếu một component sửa trực tiếp object ấy, component khác có thể nhìn dữ liệu đã đổi nhưng **framework không nhất thiết phát hiện thay đổi để render lại** nếu cơ chế cập nhật dựa trên identity hoặc quy tắc bất biến.

Ví dụ khái niệm:

~~~javascript
const state = { theme: "light", options: { compact: false } };
const next = { ...state, theme: "dark" };

console.log(next !== state);               // true
console.log(next.options === state.options); // true
~~~

Tạo object ngoài mới giúp một số cơ chế UI nhận biết thay đổi ở tầng đó, nhưng trường `options` vẫn chia sẻ. Nếu cần đổi `options.compact` theo mô hình immutable, phải tạo object mới ở **đúng đường nhánh thay đổi**, hoặc dùng thư viện có cơ chế quản lý immutable updates phù hợp.

Đây là ví dụ tại sao aliasing liên hệ trực tiếp với **state management, memoization, caching và cơ chế phát hiện thay đổi**, không chỉ là lỗi ở một câu `append`.

### 15.9. Gói tin và buffer zero-copy

Một hệ thống mạng hiệu năng cao có thể tránh sao chép byte nhiều lần bằng cách truyền **view/reference tới cùng buffer** giữa các tầng xử lý. Kỹ thuật **zero-copy** có thể giảm CPU và băng thông bộ nhớ, nhưng làm tăng yêu cầu về:

- **Lifetime:** buffer phải còn sống khi bên nhận dùng.
- **Ownership:** bên nào được phép ghi hoặc tái sử dụng buffer?
- **Synchronization:** khi nào có thể chuyển buffer sang tác vụ tiếp?
- **Security:** dữ liệu từ yêu cầu trước không được rò sang người dùng khác khi buffer được tái sử dụng.

Không phải mọi API “zero-copy” loại bỏ tất cả sao chép ở mọi tầng; chi phí và số lần copy thực tế phụ thuộc OS, driver, giao thức và thiết bị. **Tiết kiệm copy bằng chia sẻ tham chiếu là một đánh đổi có điều kiện**, không phải miễn phí.

## 16. Aliasing trong thiết kế thuật toán: tính đúng và chi phí

### 16.1. Một hàm có thể đúng với dữ liệu độc lập nhưng sai khi có alias

Xét hàm ghi hai kết quả vào hai list:

~~~python
def write_results(left: list[int], right: list[int]) -> None:
    left.append(10)
    right.append(20)


first = []
second = []
write_results(first, second)
assert first == [10]
assert second == [20]
~~~

Nếu người gọi truyền **cùng một list** vào cả hai tham số:

~~~python
shared = []
write_results(shared, shared)
assert shared == [10, 20]
~~~

Hàm không lỗi cú pháp nhưng hậu điều kiện “left chỉ nhận 10 và right chỉ nhận 20” không còn có ý nghĩa như khi hai list độc lập. Trong thiết kế API, phải quyết định:

- **Cho phép alias:** mô tả kết quả khi cùng object được truyền nhiều lần.
- **Cấm alias bằng tiền điều kiện:** kiểm tra hoặc tài liệu hóa ràng buộc.
- **Sao chép dữ liệu:** tạo vùng kết quả độc lập với chi phí nhất định.
- **Đổi kiểu API:** trả dữ liệu mới thay vì nhận hai buffer để mutate.

Sự độc lập của tham số là **một giả định cần được làm rõ**, không phải mặc định đúng vì tham số có hai tên khác nhau.

### 16.2. Trường hợp có thể kiểm tra và từ chối alias

~~~python
def append_separately(
    left: list[int],
    right: list[int],
) -> None:
    if left is right:
        raise ValueError("Hai danh sách phải là hai đối tượng khác nhau")
    left.append(10)
    right.append(20)


a, b = [], []
append_separately(a, b)
assert (a, b) == ([10], [20])
~~~

Kiểm tra `left is right` chỉ phát hiện **trùng root list**, không phát hiện chia sẻ **đối tượng con** giữa hai cấu trúc lồng nhau. Khi muốn bảo vệ một bất biến sâu, có thể cần hợp đồng mạnh hơn hoặc cách biểu diễn dữ liệu không cho alias mutable không mong muốn.

### 16.3. Một hàm lọc có thể làm thay đổi đầu vào mà caller không ngờ

~~~python
def only_positive_in_place(values: list[int]) -> None:
    values[:] = [x for x in values if x > 0]


data = [-2, 4, -1, 5]
alias = data
only_positive_in_place(data)

assert data == [4, 5]
assert alias == [4, 5]
assert alias is data
~~~

Phép gán lát cắt `values[:] = ...` **thay đổi nội dung của list hiện tại**, nên mọi alias tới list đều quan sát kết quả. Trong khi đó:

~~~python
data = [-2, 4, -1, 5]
alias = data
data = [x for x in data if x > 0]

assert data == [4, 5]
assert alias == [-2, 4, -1, 5]
~~~

List comprehension tạo list mới rồi gán lại tên `data`. Hai cách có **kết quả đọc qua data giống nhau**, nhưng hợp đồng về identity, mutation và alias khác nhau.

### 16.4. Truy vết mutation theo đường đi trong đồ thị

Khi phân tích đoạn code có alias:

1. **Liệt kê các đối tượng mutable** được tạo ra.
2. Vẽ **cạnh từ tên hoặc ô chứa** đến đối tượng.
3. Với phép gán, xác định **cạnh nào đổi**.
4. Với phép mutate, xác định **nút nào bị sửa**.
5. Theo tất cả các đường đi tới nút ấy để biết **ai quan sát được**.
6. Nếu có copy, xác định **copy tới độ sâu nào**.
7. Kiểm tra đối tượng còn sống và các quy tắc đồng bộ nếu có nhiều tác vụ.

Ví dụ:

~~~python
p = [[1], [2]]
q = p[:]
r = q[0]

q[1] = [9]
r.append(7)
~~~

Phân tích:

- `p` và `q` là hai list ngoài riêng vì `p[:]` tạo shallow copy.
- `r` và `p[0]` và `q[0]` cùng trỏ list con đầu.
- `q[1] = [9]` thay ô chỉ số 1 trong list ngoài q, không sửa p[1].
- `r.append(7)` sửa list con dùng chung, nên p[0] và q[0] đều thành `[1,7]`.

Kiểm tra:

~~~python
assert p == [[1, 7], [2]]
assert q == [[1, 7], [9]]
assert r is p[0] is q[0]
~~~

### 16.5. Độ phức tạp của alias, copy và mutation

| Thao tác | Chi phí mô hình điển hình | Ý nghĩa alias |
| --- | --- | --- |
| Gán thêm một tên tới object | \(O(1)\) | Tạo thêm đường tham chiếu, không copy sâu |
| Gán một ô của list | \(O(1)\) | Đổi tham chiếu ở vị trí đó, không tự mutate object cũ |
| `append` vào mảng động | \(O(1)\) khấu hao trong chiến lược tăng hình học | Mọi alias tới cùng list thấy thay đổi |
| Shallow copy list n ô | \(O(n)\) | Root mới, các element references được chia sẻ |
| Deep copy đồ thị | Phụ thuộc số object/cạnh và chi phí clone | Cố tạo đồ thị mới theo quy tắc copy |
| Tạo tuple từ list n phần tử | \(O(n)\) | Container ngoài immutable, phần tử có thể vẫn mutable |
| Serialize n byte dữ liệu | Thường phụ thuộc kích thước biểu diễn và thuật toán | Truyền **giá trị** qua ranh giới, không giữ pointer gốc |
| COW khi nhiều bên chỉ đọc | Có thể tránh copy ban đầu | Đòi cơ chế copy khi ghi và quản lý lifetime |
| Mutex quanh update | Thêm chi phí đồng bộ | Bảo vệ state chung, có thể gây contention |

Trong bảng này, \(O(1)\) cho gán một tham chiếu giả định mô hình RAM và kích thước tham chiếu hằng số. Phép copy một object có thể có logic tùy biến, có thể gây I/O hoặc tốn công việc phụ thuộc nội dung. Không thể suy chi phí thực từ tên phương thức đơn thuần.

### 16.6. In-place giúp RAM nhưng thay hợp đồng

Một phép biến đổi in-place có thể dùng ít bộ nhớ hơn tạo bản sao:

~~~python
def multiply_in_place(values: list[int], factor: int) -> None:
    for i in range(len(values)):
        values[i] *= factor


def multiplied_copy(values: list[int], factor: int) -> list[int]:
    return [x * factor for x in values]
~~~

Cả hai có thời gian \(O(n)\) theo mô hình toán học đơn vị cho n phần tử; `multiplied_copy` cấp thêm list n ô, còn `multiply_in_place` không cần list kết quả. Nhưng trong Python, các số nguyên là immutable; phép nhân tạo **giá trị số mới** và có thể cấp phát object mới, nên không nên diễn đạt “in-place không cấp phát bất kỳ byte nào”.

Ngoài ra, kết quả bị mutate có thể xuất hiện tại mọi alias tới list ban đầu; trong code có cache hoặc nhiều component, chi phí **tính đúng** của thiết kế không đo chỉ bằng RAM.

### 16.7. Bất biến vòng lặp và quyền sửa dữ liệu

Khi một hàm mutate danh sách, muốn chứng minh đúng cần chỉ rõ trạng thái có thể bị thay đổi. Ví dụ hàm nhân từng phần tử với k:

\[
\text{Sau i vòng lặp: } 
\begin{cases}
\texttt{values}[j]=k\cdot\texttt{old}[j],&0\le j<i,\\
\texttt{values}[j]=\texttt{old}[j],&i\le j<n.
\end{cases}
\]

Đây là **bất biến minh họa** nếu các giá trị `old[j]` được hiểu là giá trị tại thời điểm đầu và không bị tác nhân khác sửa xen kẽ. Nếu một luồng khác cùng mutate list, tiền điều kiện “không có thay đổi đồng thời” không còn đúng và chứng minh có thể không áp dụng.

**Aliasing ảnh hưởng giả định của chứng minh**, vì một đối tượng có thể bị sửa qua đường truy cập mà hàm hiện tại không biết nếu không kiểm soát quyền mutation.

### 16.8. Hàm thuần và lập luận cục bộ

Một hàm chỉ nhận đầu vào và tạo kết quả mới, không sửa trạng thái chia sẻ, thường dễ kiểm thử:

~~~python
def update_score_copy(
    records: tuple[tuple[str, int], ...],
    student_id: str,
    new_score: int,
) -> tuple[tuple[str, int], ...]:
    return tuple(
        (id_, new_score if id_ == student_id else score)
        for id_, score in records
    )


old = (("S01", 7), ("S02", 8))
new = update_score_copy(old, "S01", 9)
assert old == (("S01", 7), ("S02", 8))
assert new == (("S01", 9), ("S02", 8))
~~~

Đầu vào ở đây là tuple chứa chuỗi và số nguyên immutable, nên kết quả mới không bị ảnh hưởng bởi một mutation của đối tượng con mutable. Giá là tạo một tuple mới với độ phức tạp \(O(n)\) theo n bản ghi. Với khối dữ liệu rất lớn, có thể chọn persistent map/tree để giảm chi phí cập nhật một phần, hoặc quản lý mutation tập trung thay vì copy toàn bộ.

### 16.9. Quyết định theo ràng buộc của bài toán

Nếu cần một hàm nhanh trên một list lớn được gọi một lần và không ai khác dùng list, xử lý in-place có thể hợp lý. Nếu dữ liệu được chia sẻ cho UI, cache và nhiều luồng, snapshot hoặc immutable data có thể giảm rủi ro. Nếu cấu trúc là đồ thị có chu trình, deep-copy phải biết quy tắc identity, lifetime và đối tượng ngoại vi.

**Không có chiến lược “luôn copy” hoặc “luôn chia sẻ” tốt nhất**. Điều đúng là chọn một **hợp đồng quyền sở hữu/mutation** phù hợp với loại dữ liệu, mức đồng thời, RAM, độ trễ và yêu cầu bảo trì.

## 17. Những ngộ nhận và lỗi thiết kế thường gặp

### 17.1. Bảng phân biệt nhanh

| Ngộ nhận | Vì sao sai hoặc thiếu? | Cách hiểu đúng |
| --- | --- | --- |
| “Hai biến có tên khác nhau luôn lưu hai dữ liệu độc lập.” | Cả hai có thể tham chiếu cùng object. | Kiểm tra đường tham chiếu, không suy từ tên. |
| “Gán `b = a` là copy list.” | Trong Python, nó gán thêm tên đến cùng list. | Dùng copy có chủ đích nếu cần container mới. |
| “Hai list `==` nhau là cùng object.” | Equality có thể đúng dù identity khác. | Phân biệt `==` và `is`. |
| “Hai list `is not` là mọi object con cũng độc lập.” | Shallow copy tạo root mới nhưng có thể giữ con chung. | Xét toàn bộ đường dẫn cần mutate. |
| “Gán `x = [...] ` luôn sửa list x trước đó.” | Gán tên tới list mới không mutate list cũ. | Rebinding khác mutation. |
| “`+=` luôn tạo object mới.” | Với Python list, `+=` mutate chính list. | Ngữ nghĩa tùy kiểu và giao thức toán tử. |
| “`+=` luôn mutate.” | Với tuple, str hoặc một số kiểu tùy biến, có thể tạo giá trị mới. | Không suy một kiểu sang mọi kiểu. |
| “Tuple immutable nghĩa là các phần tử bên trong cũng immutable.” | Tuple có thể chứa list mutable. | Phân biệt bất biến nông và sâu. |
| “Một danh sách số nguyên lặp bằng `[0]*n` cũng lỗi như ma trận.” | Số nguyên immutable, gán một ô không mutate số 0 chung. | Rủi ro lớn khi lặp lại **phần tử mutable**. |
| “`[[0]*m]*n` tạo n hàng khác nhau.” | Nó lặp tham chiếu tới cùng list hàng. | Dùng comprehension tạo mỗi hàng mới. |
| “`list.copy()` copy sâu mọi thứ.” | Chỉ tạo container ngoài mới. | Các phần tử object mutable vẫn có thể chia sẻ. |
| “`deepcopy` gỡ mọi alias trong bản sao.” | Memo có thể giữ quan hệ các đường cùng trỏ một object mới. | Deep copy cố giữ cấu trúc đồ thị phù hợp. |
| “`deepcopy` dùng được cho mọi resource.” | File/socket/lock có lifetime và ngữ nghĩa riêng. | Dùng copy theo domain hoặc chuyển ownership. |
| “Biến local không thể chia sẻ state với bên ngoài.” | Nó có thể tham chiếu object được caller/closure giữ. | Scope của tên khác lifetime và reachability của object. |
| “Gán lại tham số trong Python thay binding caller.” | Chỉ gán tên cục bộ của hàm. | Muốn thay giá trị caller, trả kết quả hoặc mutate object theo hợp đồng. |
| “Java truyền object pass-by-reference tới biến caller.” | Java truyền **giá trị tham chiếu** theo giá trị. | Mutation object có hiệu lực chung; gán lại parameter không đổi caller. |
| “JavaScript `const` làm object immutable.” | `const` chỉ ngăn gán lại binding. | Object có thể mutable, trừ các ràng buộc khác. |
| “Spread object/array JavaScript là deep copy.” | Copy cấp ngoài, nested objects giữ reference. | Dùng quy tắc clone phù hợp nếu cần độc lập sâu. |
| “`Object.freeze` đóng băng toàn bộ đồ thị object.” | Freeze không tự đệ quy mọi object con. | Chọn kiểu/cơ chế deep immutable có chủ đích. |
| “`std::vector<T>` copy là copy sâu mọi con trỏ T trỏ tới.” | Copy phần tử pointer/smart pointer có thể giữ object đích chia sẻ. | Kiểu T quyết định semantics của copy. |
| “`const vector<shared_ptr<T>>&` cấm sửa T.” | Có thể sửa object đích qua `shared_ptr<T>`. | Const ở container không tự trở thành deep const. |
| “Con trỏ cũ trong C++ vẫn hợp lệ sau reallocation.” | Vector có thể đổi vùng lưu trữ. | Tuân theo iterator/reference invalidation rules. |
| “`shared_ptr` nghĩa là state được bảo vệ đa luồng.” | Nó quản lý ownership, không tự bảo vệ trường của T. | Cần đồng bộ cho mutation state đích. |
| “Rust không cho phép chia sẻ object.” | Rust hỗ trợ shared borrows, Rc/Arc và interior mutability có kiểm soát. | Rust kiểm soát alias mutable/lifetime theo những quy tắc cụ thể. |
| “Một lệnh tăng biến chung luôn là nguyên tử.” | Có thể gồm đọc–tính–ghi và bị interleave. | Dùng atomic, lock hoặc transaction phù hợp. |
| “Python có GIL nên mọi mutation list/dict nghiệp vụ đều an toàn.” | Hợp đồng nguyên tử nhiều bước không được suy từ GIL. | Đồng bộ theo invariants cần bảo vệ. |
| “Hai tiến trình cùng có địa chỉ `0x1000` là cùng object.” | Không gian địa chỉ ảo có thể riêng. | Cần shared memory/IPC theo OS để chia sẻ thật. |
| “Gửi object qua JSON là gửi tham chiếu RAM.” | Serialization tạo biểu diễn byte, phía nhận thường dựng object mới. | Phân biệt bản sao giá trị với shared live object. |
| “Cùng khóa DB nghĩa là cùng object trong RAM.” | Có thể là hai ORM instance/snapshot khác nhau. | Phân biệt object identity, row identity và transaction. |
| “Xóa tên cuối cùng là OS trả RAM ngay.” | GC/allocator có chính sách riêng và có thể còn tham chiếu gián tiếp. | Phân biệt reachability, thu gom và trả RAM. |
| “Chia sẻ càng nhiều càng tiết kiệm, nên luôn tốt.” | Tăng rủi ro mutate bất ngờ, synchronization và coupling. | Cân bằng chi phí copy với tính đúng và ownership. |

### 17.2. Những dấu hiệu cảnh báo trong code review

Một số đoạn code nên xem xét kỹ:

~~~python
# 1. Trả thẳng list nội bộ:
def get_items(self):
    return self._items

# 2. Shallow copy nhưng mutate object con:
cloned = original.copy()
cloned["settings"]["enabled"] = False

# 3. Nhiều hàng cùng một list:
grid = [[None] * width] * height

# 4. Default mutable của hàm:
def register(item, cache=[]):
    cache.append(item)

# 5. Một hàm mutate dữ liệu nhưng tên gợi ý chỉ đọc:
def calculate_report(records):
    records.sort()
    return len(records)
~~~

Không phải mọi trường hợp đều tự động là bug: có API cố ý trả **live view**, có hàm cố ý mutate tại chỗ, và có cấu trúc cần chia sẻ dữ liệu. Vấn đề là **thiếu hợp đồng, không có kiểm thử và người dùng hiểu khác ngữ nghĩa thực tế**.

### 17.3. Checklist nhận diện alias bug

Khi kết quả thay đổi “không hiểu vì sao”, hãy kiểm tra theo thứ tự:

1. **Object nào đã được tạo?** Đánh dấu các object mutable mới.
2. **Tên nào trỏ tới object nào?** Xem phép gán, return, trường object, list/dict.
3. **Có shallow copy không?** Các nested objects có còn chia sẻ?
4. **Phép toán mutate đích nào?** `append`, gán chỉ số, cập nhật trường, thay đổi qua view.
5. **Có rebinding làm người đọc nhầm không?** `x = x + y` khác `x += y` với list.
6. **Có object được giữ qua closure, cache, global hoặc default argument không?**
7. **Có tài nguyên/đường truy cập đã hết lifetime không?** Đặc biệt ở C/C++ và FFI.
8. **Có nhiều luồng, task hoặc request dùng cùng state không?**
9. **Có ranh giới serialize/snapshot/DB khiến identity bị cắt hoặc thay đổi không?**
10. **Hợp đồng nói rõ ai được mutate và khi nào dữ liệu có thể thay đổi không?**

Nếu khó suy luận, hãy giảm bài toán thành một chương trình rất nhỏ và **vẽ đồ thị object** ở từng bước. Đó thường là cách phát hiện nhầm lẫn giữa identity, equality, copy và mutation.

### 17.4. Những phép kiểm tra hỗ trợ nhưng không thay thế thiết kế

Trong Python, `is` giúp xác định hai tên có trỏ cùng object không; `id` có thể giúp debug identity trong vòng đời object; các công cụ profiling có thể giúp kiểm tra object vẫn được giữ sống. Tuy nhiên:

- `id` **không phải địa chỉ bền vững** để ghi DB hay truyền qua mạng.
- `sys.getsizeof` thường chỉ đo kích thước nông của một object, không tự cộng mọi object được tham chiếu.
- Một đồ thị tham chiếu lớn có thể chứa nhiều đường trỏ tới cùng object; cộng kích thước qua từng đường có thể **đếm trùng**.
- Log một object bằng `repr` hoặc `print` có thể không cho biết identity, vòng đời hoặc số owner.

Các phép đo giúp quan sát; **hợp đồng và mô hình bộ nhớ** mới quyết định điều gì được phép.

### 17.5. Phân biệt lỗi aliasing với lỗi thuật toán

Một thuật toán có thể sai vì:

- Công thức tính sai dù mọi object độc lập.
- Mutation ngoài ý muốn làm hỏng dữ liệu trung gian.
- Copy nông khiến dữ liệu tham chiếu nhau.
- Kết quả cache cũ hoặc nhiều luồng sửa state chung.
- Object/vùng nhớ bị hủy nhưng còn tham chiếu được dùng.

Chẩn đoán đúng giúp chọn cách sửa đúng. Thêm deep copy vào mọi nơi không chữa được một công thức sai; thêm lock không chữa được một tham chiếu đã dangling; dùng tuple ngoài không ngăn sửa list con.

## 18. Bài tập thực hành, câu hỏi tự kiểm tra và tổng kết

### Bài 1 — Phân biệt alias, mutation và rebinding

**Đề:** Không chạy code, hãy dự đoán `a`, `b`, `c` sau mỗi bước:

~~~python
a = [1, 2]
b = a
c = a.copy()

b.append(3)
c[0] = 9
a = [7]
~~~

**Đáp án và giải thích:**

- Sau `b = a`: a và b là alias tới **list A**; c là **list B** mới chứa cùng giá trị.
- Sau `b.append(3)`: list A là `[1,2,3]`, nên cả a và b đều thấy nó; c vẫn `[1,2]`.
- Sau `c[0]=9`: list B là `[9,2]`; a/b không đổi.
- Sau `a=[7]`: tên a trỏ **list C** mới; b tiếp tục trỏ list A.

Kết quả:

~~~python
assert a == [7]
assert b == [1, 2, 3]
assert c == [9, 2]
assert a is not b
~~~

**Kỹ năng:** chỉ đổi cạnh tham chiếu khi có phép gán tên; mutate chỉ đổi trạng thái object đích.

### Bài 2 — Lỗi shallow copy lồng nhau

**Đề:** Dự đoán kết quả:

~~~python
source = {"profile": {"city": "Hanoi"}, "active": True}
copy1 = source.copy()
copy1["active"] = False
copy1["profile"]["city"] = "Hue"
~~~

**Đáp án:**

~~~python
assert source["active"] is True
assert copy1["active"] is False
assert source["profile"]["city"] == "Hue"
assert copy1["profile"] is source["profile"]
~~~

`active` là giá trị ở dictionary ngoài được gán lại riêng từng object; `profile` vẫn cùng trỏ tới dictionary con. Muốn thay đổi city mà không ảnh hưởng nguồn, có thể copy **đúng nhánh**:

~~~python
copy2 = {
    **source,
    "profile": {**source["profile"], "city": "Da Nang"}
}
assert source["profile"]["city"] == "Hue"
assert copy2["profile"]["city"] == "Da Nang"
~~~

Đây là copy theo cấu trúc cụ thể, không phải deep-copy tổng quát mọi object lồng.

### Bài 3 — Tạo bảng 3×4 độc lập

**Đề:** Tạo ba hàng, bốn cột giá trị 0 trong Python. Khi sửa một ô, không được ảnh hưởng các hàng khác.

**Đáp án:**

~~~python
matrix = [[0] * 4 for _ in range(3)]
matrix[0][2] = 5

assert matrix == [
    [0, 0, 5, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0],
]
assert matrix[0] is not matrix[1]
~~~

**Vì sao tránh `[[0]*4]*3`?** Nó lặp lại **tham chiếu tới cùng list con**, nên mutation một ô xảy ra trên cả những đường đi của các hàng.

### Bài 4 — Một hàm có mutate tham số không?

**Đề:** Dự đoán hai trường hợp:

~~~python
def f(items):
    items += [10]


def g(items):
    items = items + [10]


a = [1]
f(a)

b = [1]
g(b)
~~~

**Đáp án:** a là `[1,10]` vì `+=` của list Python mutate tại chỗ. b vẫn `[1]` vì `items + [10]` tạo list mới, chỉ binding local `items` được gán lại. Không tổng quát kết luận này sang mọi kiểu: toán tử `+=` có thể có ngữ nghĩa khác.

### Bài 5 — Giải thích identity khác equality

**Đề:** Viết hai list `x`, `y` sao cho `x == y` là `True` nhưng `x is y` là `False`. Sau đó tạo `z` là alias của x và chứng minh sửa z làm đổi x nhưng không đổi y.

**Đáp án:**

~~~python
x = [1, 2]
y = [1, 2]
z = x

assert x == y and x is not y
assert z is x

z.append(3)
assert x == [1, 2, 3]
assert y == [1, 2]
~~~

**Mở rộng:** với lớp tự định nghĩa equality, hai object có thể so bằng nhau theo một số trường mà vẫn có state nội bộ khác. Không dùng `==` làm phép kiểm tra alias.

### Bài 6 — Copy sâu nhưng vẫn có alias trong bản sao

**Đề:** Với `shared=[0]` và `root=[shared,shared]`, chạy `clone=copy.deepcopy(root)`. Sau đó mutate `clone[0]`. Hãy dự đoán `clone[1]` và `root[0]`.

**Đáp án:**

~~~python
import copy

shared = [0]
root = [shared, shared]
clone = copy.deepcopy(root)

clone[0].append(9)
assert clone[1] == [0, 9]
assert root[0] == [0]
assert clone[0] is clone[1]
assert clone[0] is not root[0]
~~~

Deep copy trong ví dụ tạo **list con mới** nhưng giữ các đường tham chiếu **cùng trỏ tới list con mới trong bản sao**. Do đó “deep” không có nghĩa “mọi đường đi có object riêng”.

### Bài 7 — API trả dữ liệu nội bộ

**Đề:** Một lớp `Configuration` có trường `_settings: dict[str, str]`. Phương thức `get_settings()` trả thẳng `self._settings`. Người gọi có thể làm hỏng bất biến gì? Hãy đề xuất API thay thế.

**Gợi ý:** nếu mọi giá trị phải thuộc một tập hợp hợp lệ, caller có thể gán trực tiếp giá trị không hợp lệ; mutation xảy ra ngoài các hàm validation. Một cách đơn giản với `str` immutable:

~~~python
class Configuration:
    def __init__(self):
        self._settings = {"mode": "safe"}

    def settings_snapshot(self) -> dict[str, str]:
        return self._settings.copy()

    def set_mode(self, value: str) -> None:
        if value not in ("safe", "fast"):
            raise ValueError("mode không hợp lệ")
        self._settings["mode"] = value


config = Configuration()
copy_settings = config.settings_snapshot()
copy_settings["mode"] = "invalid"

assert config.settings_snapshot()["mode"] == "safe"
~~~

Copy dictionary ngoài đủ cho ví dụ vì các giá trị là chuỗi immutable. Nếu giá trị là list/dict mutable, phải thiết kế snapshot sâu hơn hoặc kiểu bất biến phù hợp.

### Bài 8 — JavaScript const và shallow copy

**Đề:** Dự đoán:

~~~javascript
const a = { profile: { name: "A" } };
const b = { ...a };
b.profile.name = "B";
console.log(a.profile.name);
~~~

**Đáp án:** in `"B"`. Spread tạo object b mới, nhưng `b.profile` và `a.profile` cùng tham chiếu object con. `const` không đóng băng nội dung object. Nếu muốn copy object profile riêng, có thể tạo `{ ...a, profile: { ...a.profile } }` cho cấu trúc minh họa.

### Bài 9 — Java: tham chiếu được truyền bằng giá trị

**Đề:** Hai hàm Java nhận `int[] data`. Hàm A thực hiện `data[0]=7`. Hàm B thực hiện `data=new int[]{7}`. Với caller có array ban đầu `{1}`, hàm nào làm array của caller thay đổi?

**Đáp án:** hàm A mutate **array chung**, nên caller thấy phần tử đầu thành 7. Hàm B chỉ gán lại biến tham số local tới array mới, nên caller vẫn thấy `{1}`. Trong Java, **reference value được truyền theo giá trị**, không được truyền quyền gán lại biến của caller.

### Bài 10 — C++: vector copy và shared_ptr copy

**Đề:** Dự đoán:

~~~cpp
std::vector<int> a = {1};
auto b = a;
b[0] = 9;

auto p = std::make_shared<int>(1);
auto q = p;
*q = 9;
~~~

**Đáp án:** sau khi copy vector các số int, `a[0]` vẫn bằng 1, `b[0]` là 9. Nhưng `p` và `q` là hai smart pointer cùng giữ object int, nên `*p` và `*q` đều là 9. Chi phí, lifetime và hành vi copy phụ thuộc **kiểu phần tử**, không chỉ tên collection.

### Bài 11 — Rust: move hay clone?

**Đề:** Với `let a = vec![1,2]; let b = a;`, câu `println!("{:?}", a)` sau đó có hợp lệ không? Muốn có hai vector giá trị độc lập nên làm gì?

**Đáp án:** `Vec` không `Copy` nên binding `b=a` **chuyển ownership**; không còn được sử dụng a như một owner hợp lệ sau move. Muốn giữ cả hai vector, dùng `let b = a.clone();` khi kiểu phần tử có ngữ nghĩa clone phù hợp. Với `Rc`, `clone` có nghĩa tăng shared ownership, không deep-copy object bên trong.

### Bài 12 — Lost update khi nhiều tác vụ

**Đề:** Hai worker cùng đọc bộ đếm 5, sau đó mỗi worker ghi kết quả đọc cộng 1. Kết quả cuối có thể là bao nhiêu, và cần gì để bảo đảm có đúng hai lần tăng?

**Đáp án:** nếu cả hai đọc 5 trước khi ghi, mỗi bên ghi 6 nên kết quả cuối là **6 thay vì 7**. Muốn bảo đảm đúng, phải dùng **atomic increment**, mutex bảo vệ toàn bộ thao tác đọc–sửa–ghi, hoặc giao dịch có cơ chế concurrency phù hợp ở storage. Chỉ đồng bộ riêng thao tác đọc và thao tác ghi chưa đủ cho bất biến cộng dồn.

### Bài 13 — Tại sao JSON không chia sẻ identity RAM?

**Đề:** Một object Python chứa list được gửi dưới dạng JSON tới một dịch vụ khác. Dịch vụ nhận parse JSON rồi sửa list. List gốc ở tiến trình gửi có tự thay đổi không?

**Đáp án:** không, chỉ vì thao tác JSON thông thường. Phía nhận dựng **đối tượng mới** từ bytes; không có con trỏ sống tới RAM của tiến trình gửi. Để đồng bộ thay đổi cần **giao thức cập nhật có chủ đích** qua mạng, DB hoặc shared storage. Nếu cần giữ alias trong một đồ thị, JSON mặc định không chứa cú pháp tham chiếu tùy ý.

### Bài 14 — Cùng row DB nhưng khác object

**Đề:** Hai transaction đọc cùng hàng người dùng từ DB ở hai thời điểm. Có nên dùng `object_a is object_b` (hoặc một phép so reference tương đương) để kết luận chúng là cùng bản ghi nghiệp vụ?

**Đáp án:** không. Cùng **primary key** là quan hệ định danh bản ghi theo domain; object trong RAM có thể được tạo khác nhau cho mỗi session/transaction. Cũng không được kết luận object trong RAM chứa dữ liệu mới nhất chỉ vì cùng ID. Phải xét **cơ chế ORM identity map, snapshot, transaction isolation và freshness**.

### Bài 15 — Đồ thị bí danh nhiều tầng

**Đề:** Cho:

~~~python
child = {"n": 1}
a = [child]
b = [child]
c = b.copy()

a[0]["n"] = 2
c.append({"n": 3})
b[0] = {"n": 9}
~~~

Hãy tìm các giá trị cuối và quan hệ identity còn lại.

**Đáp án:**

~~~python
assert a == [{"n": 2}]
assert b == [{"n": 9}]
assert c == [{"n": 2}, {"n": 3}]
assert a[0] is c[0]
assert b[0] is not a[0]
~~~

Lúc đầu a[0], b[0], c[0] cùng trỏ child. Mutation qua a[0] sửa child cho cả ba. Sau đó c.append tạo thêm object ở c ngoài. Cuối cùng `b[0] = ...` chỉ **thay cạnh tham chiếu tại ô 0 của b**, không sửa child cũ và không thay a/c.

### Bài 16 — Chọn copy, COW hay shared mutable state?

**Đề:** Một dịch vụ xử lý cấu hình 100.000 khóa. Có 1.000 request/giây chỉ đọc, mỗi phút có vài cập nhật. Hai yêu cầu: request đọc phải thấy một bản cấu hình nhất quán; không được mất dữ liệu khi cập nhật. Hãy đề xuất lựa chọn thiết kế.

**Gợi ý:** ưu tiên **snapshot immutable** hoặc **copy-on-write/structural sharing** và đổi tham chiếu tới phiên bản cấu hình mới theo cơ chế đồng bộ phù hợp. Những request đang đọc tiếp tục dùng phiên bản cũ hợp lệ; request mới nhận snapshot mới. Không nhất thiết deep-copy toàn bộ 100.000 khóa ở mỗi request. Cập nhật phải được **phối hợp nguyên tử** theo yêu cầu; nếu dữ liệu đến từ DB cần quy tắc transaction, versioning và cache invalidation.

Không thể tuyên bố phương án nhanh nhất nếu chưa đo **số khóa thay đổi, cấu trúc dữ liệu, RAM đỉnh, GC và chi phí đồng bộ**.

### 18.1. Câu hỏi tự kiểm tra

**1. Aliasing là gì?**  
Nhiều đường truy cập cùng dẫn tới một object/vùng trạng thái, nên mutation qua một đường có thể được quan sát qua đường khác.

**2. Hai object `==` có nhất thiết là alias?**  
Không. Equality so giá trị theo quy tắc kiểu; identity kiểm tra cùng object.

**3. Rebinding khác mutation ở đâu?**  
Rebinding đổi liên kết giữa một tên và object; mutation đổi trạng thái object đang được tham chiếu.

**4. Shallow copy có tạo object ngoài mới?**  
Có trong những thao tác copy container minh họa, nhưng có thể vẫn chia sẻ các object con.

**5. Deep copy có phải một phép copy hợp lệ cho mọi resource?**  
Không. Tùy loại object, quyền sở hữu, chu trình, external state và cách copy tùy biến.

**6. Tuple chứa list có hoàn toàn immutable không?**  
Tuple không đổi tham chiếu phần tử tại chỉ số, nhưng list được trỏ tới vẫn có thể mutable.

**7. Tại sao `[[0]*3]*4` dễ lỗi?**  
Vì bốn ô list ngoài cùng giữ tham chiếu tới một list hàng mutable.

**8. Gán lại tham số trong Python có gán lại biến caller không?**  
Không. Gán chỉ đổi binding cục bộ; mutate object chung mới ảnh hưởng dữ liệu caller thấy.

**9. Java là pass-by-value hay pass-by-reference?**  
Theo ngữ nghĩa tham số Java, **pass-by-value**, kể cả khi giá trị được truyền là một tham chiếu object.

**10. `const` trong JavaScript có làm array immutable không?**  
Không. Nó ngăn gán lại binding, không tự cấm mutation của array.

**11. C++ `std::vector` tái cấp phát ảnh hưởng con trỏ cũ thế nào?**  
Các con trỏ/tham chiếu/iterator tới phần tử vùng cũ bị invalidated theo hợp đồng container.

**12. Rust có cấm chia sẻ dữ liệu không?**  
Không. Nó kiểm soát ownership, borrow và những cách chia sẻ mutable qua các cơ chế an toàn cụ thể.

**13. Có smart pointer chia sẻ ownership là state đã thread-safe?**  
Không. Quản lý lifetime và đồng bộ mutation là hai bài toán khác nhau.

**14. Hai tiến trình truyền JSON có chia sẻ một object RAM không?**  
Thông thường không. Serialize/deserialize tạo một biểu diễn dữ liệu và object mới ở phía nhận.

**15. Tại sao cache trả object mutable dễ gây lỗi?**  
Người gọi có thể mutate dữ liệu cache ngoài API cập nhật, làm thay đổi những nơi khác đang đọc cùng object.

**16. Khi nào copy là cần thiết?**  
Khi cần độc lập về trạng thái, snapshot, ranh giới trust hoặc tránh side effect; phải chọn đúng độ sâu và chấp nhận chi phí.

### 18.2. Quy trình 7 bước khi thiết kế dữ liệu được chia sẻ

1. **Định nghĩa dữ liệu nào mutable** và bất biến nào phải giữ.
2. **Vẽ các đường tham chiếu** từ biến, tham số, trường và collection tới object.
3. **Chỉ định quyền sửa:** ai được mutate, qua API nào, ở thời điểm nào.
4. **Quyết định ranh giới độc lập:** alias cố ý, shallow copy, deep copy, immutable snapshot, COW hay move ownership.
5. **Xử lý lifetime:** object/tài nguyên còn sống và các view/pointer còn hợp lệ khi dùng.
6. **Xử lý concurrency:** nếu nhiều worker truy cập, chọn lock, atomic, transaction, actor hoặc immutable snapshots.
7. **Kiểm thử và đo chi phí:** test identity/equality/mutation và các ca biên; đo RAM, thời gian copy, P99, số object chia sẻ nếu có.

### 18.3. Kết luận

**Chia sẻ tham chiếu** giúp nhiều phần chương trình làm việc trên **cùng một đối tượng** mà không phải sao chép toàn bộ dữ liệu. Hai tên khác nhau có thể là **bí danh**; vì vậy **thay đổi đối tượng qua một tên** có thể xuất hiện khi đọc qua tên kia. Ngược lại, **gán lại một tên** không tự làm thay đổi object cũ. Đây là sự khác biệt nền tảng giữa **identity, equality, rebinding và mutation**.

Mức chia sẻ không dừng ở root object: **shallow copy** tạo container mới nhưng có thể giữ các object con chung; **deep copy** sao chép đệ quy theo quy tắc và có thể giữ quan hệ alias bên trong bản sao; **immutable data** làm chia sẻ an toàn hơn với mutation; **ownership và đồng bộ** giúp kiểm soát quyền thay đổi khi có nhiều bên truy cập.

Trong chương trình thật, aliasing liên quan trực tiếp tới **độ phức tạp thuật toán và chi phí sao chép**, **vòng đời bộ nhớ và GC**, **con trỏ và borrow checking**, **nhiều luồng/tác vụ**, **cache**, **bộ đệm mạng**, **cơ sở dữ liệu** và **snapshot trạng thái ứng dụng**. Hiểu một bug aliasing không chỉ là nhớ cú pháp Python `is` hay `copy()`, mà là biết **ai đang giữ đường truy cập tới vùng trạng thái nào, ai được phép sửa và khi nào thay đổi trở nên quan sát được**.

Khi phân rã bài toán, thiết kế API hoặc tối ưu chương trình, hãy luôn đặt câu hỏi: **“Đây là một đối tượng được chia sẻ hay một bản sao độc lập? Thao tác này đổi tên hay đổi dữ liệu? Ai khác còn có thể nhìn thấy sự thay đổi?”** Trả lời ba câu ấy một cách rõ ràng là bước quan trọng để viết chương trình **đúng, có thể kiểm thử, dễ bảo trì và an toàn khi mở rộng**.
