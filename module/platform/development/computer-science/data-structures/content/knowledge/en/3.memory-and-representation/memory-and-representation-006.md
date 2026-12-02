# Bí danh tham chiếu và thay đổi có thể quan sát từ nhiều nơi

Trong chương **Bộ nhớ và biểu diễn** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, hiểu cách dữ liệu nằm trong bộ nhớ quan trọng không kém việc biết độ phức tạp của thao tác. Một danh sách có thể được dùng trong nhiều hàm, một nút cây có thể được giữ bởi cả cấu trúc cây lẫn bảng tra cứu, và một đối tượng công việc có thể đồng thời xuất hiện trong hàng đợi và bảng băm. Khi một nơi thay đổi đối tượng, những nơi khác có thể **quan sát cùng thay đổi đó**.

Hiện tượng này xuất phát từ **bí danh tham chiếu** (*reference aliasing*): nhiều tên, vị trí chứa hoặc đường dẫn truy cập cùng tham chiếu đến **một đối tượng**. Đây là kiến thức nền để xây dựng và sử dụng đúng mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời giúp phân tích các **bất biến cấu trúc**, chi phí thời gian và chi phí bộ nhớ của cách sao chép hay chia sẻ dữ liệu.

## 1. Mô hình tư duy: tên, tham chiếu và đối tượng

Xét đoạn Python:

```python
scores = [10, 20, 30]
current = scores
current.append(40)

print(scores)              # [10, 20, 30, 40]
print(current is scores)   # True
```

Lệnh `current = scores` không tạo một danh sách mới. Nó ràng buộc hai tên với cùng đối tượng danh sách; phương thức `append` sửa đối tượng này. Vì vậy, đọc thông qua tên nào cũng thấy bốn phần tử.

Có thể hình dung trạng thái **trước khi `append`** như sau:

```text
  Biến/tên                       Đối tượng trong bộ nhớ
  ┌─────────┐                 ┌─────────────────┐
  │ scores  │ ──────────────► │ [10, 20, 30]    │
  └─────────┘                 └─────────────────┘
                                   ▲
  ┌─────────┐                      │
  │ current │ ─────────────────────┘
  └─────────┘
```

Sau `current.append(40)`, cả hai đường tham chiếu dẫn tới **cùng** danh sách `[10, 20, 30, 40]`. Đây là sơ đồ khái niệm, không mô tả chính xác cách một trình thông dịch cụ thể bố trí con trỏ, header đối tượng hoặc bộ đệm ở địa chỉ vật lý.

Ta cần phân biệt ba thứ:

1. **Tên hoặc ô chứa tham chiếu:** `scores`, `current`, trường của một object, phần tử của list, giá trị trong map, con trỏ `next` của nút.
2. **Danh tính đối tượng (identity):** đối tượng nào đang được tham chiếu; hai tên có thể dẫn đến cùng đối tượng.
3. **Giá trị/trạng thái đối tượng:** các phần tử hoặc thuộc tính hiện tại; trạng thái này có thể thay đổi nếu đối tượng khả biến.

### 1.1. Bằng giá trị chưa chắc cùng danh tính

```python
a = [1, 2]
b = [1, 2]
c = a

print(a == b)   # True: nội dung bằng nhau.
print(a is b)   # False: hai list khác nhau.
print(a is c)   # True: cùng một list.

a.append(3)
print(b)        # [1, 2]: không bị ảnh hưởng.
print(c)        # [1, 2, 3]: thấy thay đổi qua bí danh.
```

Trong Python, toán tử `==` thường kiểm tra tính bằng nhau theo định nghĩa của kiểu dữ liệu, còn `is` kiểm tra **cùng đối tượng**. Hàm `id(obj)` có thể hỗ trợ quan sát danh tính trong lúc đối tượng còn tồn tại, nhưng không nên coi giá trị trả về luôn là địa chỉ vật lý: chi tiết này tùy cách triển khai Python.

**Quy tắc nhận diện:** thay đổi quan sát được qua một tên khác là dấu hiệu hai đường truy cập cùng chạm đến một vùng trạng thái khả biến. Tuy vậy, kết quả giống nhau chưa đủ chứng minh dùng chung tham chiếu; hai đối tượng độc lập cũng có thể tình cờ mang cùng giá trị.

## 2. Gán lại tên khác với sửa đối tượng

Nhiều lỗi bắt đầu từ việc nhầm lẫn **gán lại tham chiếu** (*rebinding*) và **thay đổi đối tượng tại chỗ** (*mutation*).

### 2.1. Gán lại chỉ đổi tên trỏ đến đâu

```python
left = [1, 2]
right = left

left = [9, 8]     # Tạo list mới, rồi gán lại tên left.

print(left)       # [9, 8]
print(right)      # [1, 2]
print(left is right)  # False
```

Tên `right` vẫn giữ tham chiếu đến danh sách cũ. Việc gán lại `left` không sửa danh sách cũ.

### 2.2. Sửa tại chỗ làm mọi bí danh quan sát được

```python
left = [1, 2]
right = left

left[0] = 9       # Sửa đối tượng chung.
right.append(3)   # Tiếp tục sửa chính đối tượng đó.

print(left)       # [9, 2, 3]
print(right)      # [9, 2, 3]
```

Không chỉ `append`: gán chỉ số, `extend`, `clear`, `sort`, cập nhật giá trị của một `dict` và thay trường của một object khả biến đều có thể gây thay đổi mà các bí danh nhìn thấy.

### 2.3. Cẩn thận với toán tử kết hợp

Trong Python, hai biểu thức có vẻ gần nhau nhưng có thể có ngữ nghĩa khác nhau:

```python
first = [1, 2]
alias = first

first = first + [3]     # Tạo list mới rồi gán lại first.
print(alias)            # [1, 2]

first = alias
first += [3]            # Với list, += sửa list hiện có.
print(alias)            # [1, 2, 3]
```

Không suy rộng hành vi của `+=` cho mọi kiểu: với tuple bất biến, `+=` tạo tuple mới và gán lại tên; với nhiều kiểu đối tượng tự định nghĩa, cách xử lý do phương thức của kiểu quyết định. Khi kiểm tra code, hãy tìm hiểu **thao tác tạo giá trị mới hay sửa tại chỗ**.

## 3. Bí danh có thể nằm sâu trong cấu trúc dữ liệu

Chia sẻ không nhất thiết xuất hiện qua hai tên biến đứng cạnh nhau. Hai cấu trúc bề ngoài khác nhau vẫn có thể trỏ tới một **đối tượng con** chung.

```python
shared = {"status": "pending"}

queue_view = [shared]
index_view = {"task-01": shared}

index_view["task-01"]["status"] = "done"

print(queue_view[0]["status"])  # done
print(queue_view[0] is index_view["task-01"])  # True
```

Trong sơ đồ tham chiếu:

```text
queue_view ──► list ──[0]─────────┐
                                  ▼
                           ┌───────────────┐
                           │ task object   │
                           │ status=done   │
                           └───────────────┘
                                  ▲
index_view ──► dict ──["task-01"]┘
```

Đây là mẫu thường gặp trong hệ thống:

- Một **queue** giữ các object công việc đang chờ.
- Một **bảng băm** ánh xạ ID → object để tra cứu nhanh.
- Có thể một **heap** hoặc **cây** cũng giữ tham chiếu đến chính object ấy nhằm ưu tiên hoặc sắp xếp.

Một thay đổi thuộc tính của công việc có thể xuất hiện qua cả ba cấu trúc. Nhưng **cấu trúc chỉ mục có thể không tự cập nhật**: nếu heap sắp theo `priority` và ta đổi trường `priority` tại chỗ, heap có thể không còn thỏa quan hệ cha–con. Truy cập đến cùng một object không đồng nghĩa mọi bất biến liên quan đều được duy trì tự động.

### 3.1. Tham chiếu chung khác với nội dung được sao chép

```python
x = {"count": 1}
a = [x]
b = [{"count": 1}]

x["count"] = 2

print(a)  # [{'count': 2}]
print(b)  # [{'count': 1}]
```

Hai dictionary ban đầu có giá trị bằng nhau, nhưng `b` chứa đối tượng độc lập. Để suy ra việc thay đổi có lan sang nơi khác hay không, phải lần theo **đường tham chiếu**, không chỉ so sánh nội dung lúc đầu.

## 4. Sao chép nông, sao chép sâu và bẫy danh sách lồng nhau

### 4.1. Bản sao nông chỉ tách lớp vỏ ngoài

```python
original = [["A"], ["B"]]
shallow = original.copy()

print(shallow is original)       # False: hai list ngoài khác nhau.
print(shallow[0] is original[0]) # True: cùng list con đầu tiên.

shallow.append(["C"])           # Chỉ thay cấu trúc list ngoài shallow.
shallow[0].append("X")          # Thay list con được chia sẻ.

print(original)                 # [['A', 'X'], ['B']]
print(shallow)                  # [['A', 'X'], ['B'], ['C']]
```

Các cách phổ biến như `list.copy()`, `list[:]`, `dict.copy()` và `copy.copy(obj)` thường là **sao chép nông**: tạo container mới nhưng giữ các tham chiếu đến đối tượng con.

Bảng minh họa:

| Thao tác | List ngoài có là đối tượng khác? | Object con khả biến có bị chia sẻ? |
|---|---|---|
| `alias = original` | Không | Có, vì toàn bộ cấu trúc là một. |
| `shallow = original.copy()` | Có | Có, với các phần tử con được giữ nguyên tham chiếu. |
| `deep = copy.deepcopy(original)` | Thông thường có | Các đối tượng con khả biến có thể được sao chép đệ quy, tùy loại đối tượng. |
| Tạo list hoàn toàn mới từ các giá trị bất biến | Có | Không có trạng thái con khả biến cần lo ở những giá trị đó. |

### 4.2. Bản sao sâu tách nhiều tầng đối tượng

```python
from copy import deepcopy

original = [{"tags": ["important"]}]
deep = deepcopy(original)

deep[0]["tags"].append("reviewed")

print(original)  # [{'tags': ['important']}]
print(deep)      # [{'tags': ['important', 'reviewed']}]
```

`copy.deepcopy` sử dụng cơ chế ghi nhớ để giữ quan hệ chia sẻ/vòng tham chiếu trong nhiều đồ thị đối tượng, nhưng **không thể xem là lời hứa sao chép mọi tài nguyên**: file, socket, đối tượng gắn với hệ thống và một số lớp tự định nghĩa có quy tắc sao chép riêng. Các giá trị bất biến cũng có thể được tái sử dụng thay vì nhân bản.

Nếu một cấu trúc có `N` đối tượng và `E` liên kết tham chiếu cần duyệt, một phép sao chép sâu tổng quát thường phải xử lý lượng công việc tỷ lệ với phần đồ thị có thể tới được: **O(N + E)** trong mô hình duyệt đồ thị đơn giản, cộng chi phí sao chép dữ liệu của từng đối tượng. Đây không phải bảo đảm cho mọi thư viện hay kiểu tùy biến.

### 4.3. Bẫy tạo ma trận bằng phép nhân list

```python
wrong = [[0] * 3] * 2
wrong[0][1] = 7

print(wrong)                   # [[0, 7, 0], [0, 7, 0]]
print(wrong[0] is wrong[1])    # True
```

Phép nhân list ngoài lặp lại **tham chiếu đến cùng một hàng**; nó không tạo hai hàng độc lập.

Cách sửa:

```python
correct = [[0] * 3 for _ in range(2)]
correct[0][1] = 7

print(correct)                 # [[0, 7, 0], [0, 0, 0]]
print(correct[0] is correct[1])  # False
```

Trong ứng dụng như bảng điểm, ma trận kề hoặc lưới trò chơi, bẫy này có thể khiến cập nhật một hàng làm nhiều hàng đổi theo. Với ma trận có `r` hàng và `c` cột, cách nhân list ngoài ở ví dụ sai chỉ tạo **một** hàng gồm `c` phần tử rồi lặp `r` tham chiếu (O(c + r) thời gian và số ô tham chiếu được tạo); cách comprehension tạo đủ `r` hàng độc lập với tổng `r × c` ô (O(r × c) thời gian và bộ nhớ). Chúng có cả cấu trúc tham chiếu lẫn chi phí khác nhau.

## 5. Truyền đối tượng vào hàm: thay đổi ở bên trong có thể lộ ra bên ngoài

Python truyền **tham chiếu đến đối tượng qua tham số**: khi gọi hàm, tên tham số trong hàm được ràng buộc với chính đối tượng mà biểu thức đối số đánh giá ra. Điều này khác với ý tưởng mọi đối số đều được tạo bản sao nội dung.

```python
def add_item(items):
    items.append("new")  # Sửa list mà caller truyền đến.

def replace_local(items):
    items = ["other"]     # Chỉ gán lại tên cục bộ.

tasks = ["old"]
add_item(tasks)
print(tasks)               # ['old', 'new']

replace_local(tasks)
print(tasks)               # ['old', 'new']
```

Bản thân lời gọi không tự sao chép danh sách. Nếu hàm hứa không thay đổi dữ liệu đầu vào, nó phải **tuân thủ hợp đồng đó**; ví dụ tạo bản mới trước khi sửa hoặc chỉ làm việc với các giá trị bất biến.

### 5.1. Bẫy đối số mặc định khả biến

```python
def collect_bad(item, bucket=[]):
    bucket.append(item)
    return bucket

print(collect_bad("A"))    # ['A']
print(collect_bad("B"))    # ['A', 'B']: dùng chung list mặc định.
```

Giá trị mặc định `[]` được tạo khi hàm được định nghĩa và được tái sử dụng qua các lời gọi không truyền `bucket`. Mỗi lời gọi sau lại sửa cùng đối tượng.

Cách viết rõ ràng hơn:

```python
def collect(item, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(item)
    return bucket

print(collect("A"))        # ['A']
print(collect("B"))        # ['B']
```

Lưu ý: nếu người gọi **chủ động truyền** một list có sẵn làm `bucket`, hàm `collect` trên vẫn sửa list ấy. Đây là hợp đồng API cần mô tả, không phải lỗi tự động.

## 6. Khả biến, bất biến và mức độ chia sẻ an toàn

Một **đối tượng khả biến** có thể thay trạng thái tại chỗ, làm các bí danh thấy giá trị mới. Một **đối tượng bất biến** không cho thay trạng thái của chính nó sau khi tạo; nhiều tên cùng tham chiếu đến nó thường dễ kiểm soát hơn vì không thể sửa trạng thái trực tiếp.

```python
a = (1, 2)
b = a

a = a + (3,)    # Tạo tuple mới rồi gán lại a.

print(a)        # (1, 2, 3)
print(b)        # (1, 2)
```

Tuy nhiên, **bất biến bên ngoài không tự bảo đảm bất biến sâu**:

```python
outer = ({"count": 0},)
mirror = outer

outer[0]["count"] += 1

print(mirror[0]["count"])  # 1
print(outer is mirror)     # True
```

Ta không thay tham chiếu phần tử của tuple, nhưng dictionary nằm trong tuple vẫn khả biến và được chia sẻ. Câu hỏi đúng là: **có đường tham chiếu nào cho phép sửa trạng thái mà phần khác đang quan sát hay không?**

Tương tự, đánh dấu một lớp dữ liệu là `frozen` theo cơ chế của thư viện có thể chặn việc gán lại các trường của lớp, nhưng chưa chắc chặn sửa đối tượng khả biến mà trường đang chứa. Khi cần snapshot hoàn toàn ổn định, phải kiểm tra cả đồ thị đối tượng liên quan.

## 7. Bí danh trong các cấu trúc dữ liệu cụ thể

### 7.1. Mảng và mảng động

Trong nhiều ngôn ngữ, biến mảng hoặc phần tử mảng có thể trực tiếp chứa giá trị hoặc tham chiếu tùy loại dữ liệu. Với `list` Python, các phần tử là tham chiếu đến đối tượng. Do vậy:

```python
record = {"score": 10}
array = [record]
backup_array = array[:]       # List ngoài mới, record vẫn chung.

record["score"] = 11
print(backup_array[0]["score"])  # 11
```

Khi mảng động cần mở rộng vùng chứa, cách cài đặt có thể cấp phát lại **bộ đệm các tham chiếu** và chuyển chúng sang vùng mới; điều đó không tự sao chép sâu các object được tham chiếu. Đừng nhầm việc thay bộ đệm của container với việc nhân bản đối tượng con.

### 7.2. Danh sách liên kết: chia sẻ cùng nút đuôi

```python
from dataclasses import dataclass

@dataclass
class Node:
    value: int
    next: "Node | None" = None

shared_tail = Node(30)
list_a = Node(10, shared_tail)
list_b = Node(20, shared_tail)

shared_tail.value = 99
print(list_a.next.value)   # 99
print(list_b.next.value)   # 99
print(list_a.next is list_b.next)  # True
```

Hai nút đầu `10` và `20` dẫn đến **cùng** nút đuôi. Ví dụ cho thấy chia sẻ cấu trúc giúp tái sử dụng bộ nhớ; nếu các nút khả biến, sửa đuôi tác động đến cả hai danh sách.

```text
list_a ──► [10 | next] ──┐
                         ▼
                       [30 | ∅]  ← sau đó sửa thành [99 | ∅]
                         ▲
list_b ──► [20 | next] ──┘
```

Nếu một danh sách liên kết dùng chung nút mà thao tác xóa/sửa `next` không được thiết kế cho việc chia sẻ, nó có thể làm biến dạng đường đi của cấu trúc khác. Ngược lại, **danh sách liên kết bất biến bền vững** cho phép nhiều phiên bản chia sẻ đuôi an toàn hơn vì không ai sửa các nút cũ.

### 7.3. Stack và queue: phần tử được đẩy vào có cần sao chép?

Phụ thuộc đặc tả và cách triển khai. Ví dụ với `deque` trong Python:

```python
from collections import deque

task = {"status": "queued"}
queue = deque()
queue.append(task)

task["status"] = "cancelled"
print(queue[0]["status"])       # cancelled
```

`queue.append(task)` lưu tham chiếu đến dictionary; nó không làm nhiệm vụ snapshot. Nếu hợp đồng hệ thống yêu cầu trạng thái công việc **tại thời điểm xếp hàng**, có thể cần lưu một giá trị bất biến, bản sao được kiểm soát hoặc snapshot riêng.

Các stack, queue và deque có thể bảo toàn đúng quy tắc **LIFO/FIFO** nhưng giá trị bên trong vẫn đổi vì có bí danh bên ngoài. Bất biến về **thứ tự thao tác** không bảo đảm phần tử là bất biến.

### 7.4. Bảng băm: thay value và thay key là hai chuyện khác

```python
item = {"stock": 5}
by_sku = {"SKU-01": item}

item["stock"] = 4
print(by_sku["SKU-01"]["stock"])  # 4
```

Đây là chia sẻ object trong **giá trị (value)** của dictionary, thường hợp lệ nếu ứng dụng chủ ý chia sẻ trạng thái. Nhưng **khóa (key)** phải duy trì tính hashable và quan hệ bằng nhau/hàm băm nhất quán trong lúc nằm trong bảng; thay đổi những thuộc tính quyết định hash hoặc equality của một đối tượng dùng làm khóa có thể phá hỏng việc tra cứu.

Dictionary Python không nhận list trực tiếp làm khóa vì list không hashable. Tuy nhiên, có những lớp đối tượng tự định nghĩa có hash dựa trên trường khả biến; khi dùng các đối tượng đó làm khóa, cần thiết kế cẩn thận.

### 7.5. Cây, heap và đồ thị

**Cây:** một nút có thể được giữ bởi biến `root` và bởi bảng `node_by_id` để tra nhanh. Sửa nội dung nút qua bảng sẽ thấy qua cây. Nếu sửa trường khóa dùng cho thứ tự tìm kiếm mà không thực hiện thao tác cập nhật cây đúng chuẩn, có thể phá **invariant tìm kiếm** dù các tham chiếu đều còn hợp lệ.

**Heap:** nếu heap lưu các object khả biến và so sánh theo trường `priority`, sửa `priority` từ nơi khác không tự kích hoạt `sift-up`/`sift-down`. Một lần lấy phần tử ưu tiên nhất sau đó có thể trả kết quả sai về thứ tự. Thay vì sửa tùy ý, nên dùng API cập nhật ưu tiên, hoặc lưu mục mới và đánh dấu mục cũ là hết hiệu lực nếu triển khai hỗ trợ.

**Đồ thị:** một đỉnh có thể được nhiều cạnh hoặc nhiều danh sách kề tham chiếu. Sửa thuộc tính của đỉnh có thể lộ qua mọi vị trí giữ cùng object đỉnh. Nếu một cạnh được biểu diễn bằng **hai bản ghi khác nhau** ở hai danh sách kề của đồ thị vô hướng, sửa một bản ghi không mặc nhiên sửa bản còn lại. Cần biết biểu diễn cụ thể có chia sẻ object cạnh hay chỉ lưu hai bản sao thông tin cạnh.

Bài học chung: **aliasing là quan hệ của biểu diễn bộ nhớ; invariant là điều kiện logic của cấu trúc**. Một thao tác có thể cập nhật đúng object được chia sẻ nhưng vẫn làm hỏng invariant của bảng chỉ mục, cây hoặc heap bao quanh object đó.

## 8. Đường tham chiếu và chu trình

Không phải mọi cấu trúc chỉ có một đường đi từ gốc đến một đối tượng. Các đồ thị có thể chứa nhiều đường dẫn và **chu trình**:

```python
node = []
node.append(node)

print(node[0] is node)  # True
```

List `node` chứa tham chiếu đến chính nó. Một thuật toán duyệt đệ quy không kiểm tra đỉnh/đối tượng đã thăm có thể đi mãi hoặc tràn ngăn xếp gọi hàm.

Trong cấu trúc đồ thị, thường cần một tập `visited` dùng **danh tính hoặc ID đỉnh** phù hợp để tránh thăm lại. Với object có thể thay đổi nội dung, cũng phải phân biệt ID ổn định của đỉnh và giá trị thuộc tính có thể thay đổi.

Các phép sao chép sâu tổng quát cần cơ chế ghi nhớ các đối tượng đã sao chép để tránh đệ quy vô hạn và, trong trường hợp được hỗ trợ, bảo toàn quan hệ nhiều tham chiếu cùng trỏ đến một đối tượng.

## 9. Chia sẻ dữ liệu để tiết kiệm bộ nhớ hay sao chép để tránh tác dụng phụ?

### 9.1. Lợi ích của chia sẻ

- **Giảm bản sao:** nhiều cấu trúc giữ tham chiếu đến cùng object thay vì nhân đôi toàn bộ nội dung.
- **Giữ một nguồn trạng thái chung:** thay đổi hợp lệ qua một đường truy cập được nhìn thấy từ những nơi khác.
- **Cập nhật ít dữ liệu:** thay trường một object dùng chung có thể chỉ tốn O(1), nếu không phải sửa chỉ mục hoặc các cấu trúc phụ.
- **Xây cấu trúc bền vững:** các phiên bản bất biến chia sẻ phần lớn những nút không đổi mà vẫn giữ bản cũ.

### 9.2. Rủi ro của chia sẻ

- Hàm sửa đối số làm người gọi bất ngờ.
- Một bản sao nông nhìn giống snapshot nhưng các phần tử con tiếp tục đổi.
- Tổ chức phụ như heap/cây/chỉ mục mất invariant khi object được sửa “sau lưng” cấu trúc.
- Dữ liệu đi qua API có thể bị người gọi sửa ngoài kiểm soát.
- Trong mã chạy đồng thời, nhiều luồng cùng đọc/ghi trạng thái dùng chung có thể dẫn đến **race condition** nếu không được đồng bộ.

Aliasing tự nó **không đồng nghĩa có race**: trong chương trình tuần tự, thay đổi vẫn quan sát được mà không có vấn đề đồng thời. Khi có nhiều luồng/tác vụ chạy xen kẽ, cần xét quy tắc nhất quán và đồng bộ của ngôn ngữ/runtime; chỉ có tham chiếu chung không bảo đảm mọi chuỗi thao tác là nguyên tử hay có thứ tự quan sát đúng ý.

## 10. Các chiến lược kiểm soát bí danh

| Chiến lược | Cách làm | Chi phí/giới hạn |
|---|---|---|
| **Quy định quyền sở hữu (ownership)** | Chỉ một thành phần được sửa object; thành phần khác nhận tham chiếu chỉ đọc hoặc truy cập qua API. | Cần kỷ luật API hoặc cơ chế ngôn ngữ kiểm tra quyền truy cập. |
| **Sao chép nông** | Tách container ngoài bằng `copy()`, slicing hoặc hàm tạo container phù hợp. | Sao chép `n` tham chiếu thường O(n) thời gian/bộ nhớ; object con vẫn dùng chung. |
| **Sao chép sâu** | Nhân bản các phần con cần tách khỏi nguồn. | Thường tốn công và bộ nhớ theo kích thước đồ thị đối tượng; có hạn chế với một số tài nguyên/lớp. |
| **Giá trị bất biến sâu** | Chỉ chia sẻ những đối tượng mà toàn bộ trạng thái liên quan không thể sửa. | Cập nhật cần tạo giá trị/phiên bản mới; tùy cấu trúc có thể tốn O(n) hoặc ít hơn. |
| **Copy-on-write** | Nhiều nơi chia sẻ bản gốc, chỉ sao chép phần cần đổi khi có cập nhật. | Cần cơ chế phát hiện/chặn sửa trực tiếp vào bản được chia sẻ; không thể chỉ dùng copy nông tùy tiện. |
| **Cấu trúc bền vững (persistent)** | Cập nhật tạo phiên bản mới và chia sẻ các nhánh cũ bất biến. | Chi phí cập nhật, truy cập và bộ nhớ phụ thuộc loại cấu trúc; giữ nhiều phiên bản có thể giữ nhiều nút sống. |
| **Đóng gói thao tác cập nhật** | Chỉ sửa qua phương thức của cấu trúc, đồng thời cập nhật mọi chỉ mục và bảo toàn invariant. | Đòi hỏi thiết kế API và xử lý lỗi/đồng bộ phù hợp. |

### 10.1. Ví dụ cập nhật bằng phiên bản mới

Với dữ liệu được biểu diễn bằng tuple các giá trị bất biến, việc tạo một phiên bản mới rõ ràng giúp trạng thái cũ không đổi:

```python
history_v1 = ("queued", "running")
history_v2 = history_v1 + ("done",)

assert history_v1 == ("queued", "running")
assert history_v2 == ("queued", "running", "done")
```

Ở ví dụ này, nối tuple phải tạo tuple mới chứa các tham chiếu: thời gian và bộ nhớ phụ trợ đều là O(n), với `n` là chiều dài tuple kết quả. Một cấu trúc cây/vector bất biến bền vững có thể đạt mức sao chép đường đi O(log n) trong các cài đặt phù hợp; không được suy điều đó cho tuple.

### 10.2. Đóng gói sửa để duy trì nhiều cấu trúc

Giả sử một công việc có `id` và `priority` được lưu trong bảng tra cứu và heap. Phương án an toàn về mặt thiết kế là công khai một thao tác như:

```text
update_priority(task_id, new_priority):
    1. Tìm đúng công việc qua chỉ mục ID.
    2. Cập nhật mục ưu tiên theo cơ chế heap hỗ trợ.
    3. Khôi phục invariant heap và chỉ mục ID → vị trí.
    4. Chỉ sau khi hoàn tất mới cho bên ngoài quan sát trạng thái mới.
```

Đây là **giả mã mô tả hợp đồng**, không phải hàm Python có thể chạy trực tiếp. Một cài đặt khác có thể thêm bản ghi ưu tiên mới và đánh dấu bản cũ không còn hiệu lực. Điểm quan trọng là **không cho phép sửa trực tiếp trường làm khóa thứ tự qua một bí danh ngoài API**.

## 11. So sánh chi phí bộ nhớ và cập nhật

Gọi `n` là số phần tử trong một container phẳng, `N` là số đối tượng có thể tới được và `E` là số liên kết tham chiếu của đồ thị đối tượng. Những độ phức tạp sau là mô hình phổ biến, không phải cam kết của mọi kiểu dữ liệu:

| Thao tác | Thời gian | Bộ nhớ bổ sung | Các bí danh khác quan sát gì? |
|---|---:|---:|---|
| Tạo tên bí danh `b = a` | O(1) | O(1) cho tham chiếu | Cùng object; sửa tại chỗ qua một tên hiện qua tên kia. |
| Gán lại tên `a = new_value` | O(1) cho phép ràng buộc, không tính tạo `new_value` | O(1) cho ràng buộc | Các tên khác vẫn trỏ đến object cũ. |
| Sửa một phần tử của list theo chỉ số | O(1) | O(1) | Mọi bí danh của list thấy phần tử mới. |
| Sao chép nông list `a.copy()` | O(n) | O(n) cho list mới | Không chia sẻ list ngoài nhưng có thể chia sẻ object con. |
| Sao chép sâu đồ thị thông thường | Thường O(N + E), cộng chi phí dữ liệu đối tượng | Theo kích thước phần được sao chép | Đối tượng khả biến đã tách có thể được sửa độc lập, tùy chính sách sao chép. |
| Tạo tuple mới từ tuple cũ bằng nối | O(n) | O(n) | Tuple cũ không đổi, nhưng object con nếu khả biến vẫn có thể dùng chung. |
| Thêm đầu danh sách liên kết bền vững | O(1) | O(1) cho nút đầu mới | Đuôi cũ được chia sẻ an toàn nếu nút không thể sửa. |
| Cập nhật một nút trong cây bền vững cân bằng bằng path copying | O(log n) | O(log n) nút mới | Phiên bản cũ giữ nguyên, các nhánh không đổi có thể chia sẻ. |

Chi phí thời gian không phải tiêu chí duy nhất. Sao chép sâu giúp cô lập nhưng tăng bộ nhớ; chia sẻ tham chiếu có thể tiết kiệm bộ nhớ nhưng đòi hỏi hợp đồng sửa chặt chẽ. Một cách biểu diễn hợp lý phải cân bằng cả hiệu năng và tính đúng của invariant.

## 12. Tình huống thực tế

### Tình huống A: Ứng dụng quản lý đơn hàng

`by_id` là bảng băm chứa các object đơn hàng, `pending` là queue giữ các đơn chờ xử lý. Cả hai cùng chứa tham chiếu đến từng đơn. Khi một chức năng đặt `status = "cancelled"` qua `by_id`, chức năng đọc queue có thể thấy trạng thái hủy; tuy nhiên **đơn vẫn nằm trong queue** nếu không có thao tác loại nó ra. Quyết định thiết kế: khi lấy phần tử từ queue, kiểm tra trạng thái; hoặc cập nhật đồng thời quy tắc quản lý hàng đợi.

### Tình huống B: Tạo lịch làm việc thử nghiệm

Một chức năng dùng `copy()` để tạo bản nháp lịch gồm danh sách các ca làm. Danh sách ca mới là list khác, nhưng mỗi ca vẫn là dictionary chung. Thay giờ bắt đầu trong bản nháp vô tình sửa lịch chính. Quyết định thiết kế: sao chép những ca có thể sửa, biểu diễn ca bằng giá trị bất biến hoặc áp dụng cơ chế phiên bản riêng.

### Tình huống C: Thuật toán trên đồ thị

Hai đường duyệt tìm tới cùng một object đỉnh. Nếu đánh dấu `visited = True` ngay trên object đỉnh, một lượt duyệt khác dùng chung đồ thị có thể thấy dấu đã thăm và bỏ qua đỉnh cần xử lý. Quyết định thiết kế: giữ tập `visited` riêng cho mỗi lượt chạy, sử dụng ID đỉnh ổn định, hoặc đặt quy tắc reset và đồng bộ rõ ràng.

### Tình huống D: Bảng xếp hạng và heap

Một object người chơi nằm trong bảng băm theo ID và trong heap theo điểm. Sửa điểm qua bảng băm làm giá trị điểm mới xuất hiện trong heap nhưng **không di chuyển vị trí của object theo thứ tự heap**. Quyết định thiết kế: chỉ đổi điểm qua API duy trì heap, hoặc xây một chỉ mục phù hợp cho thao tác thường xuyên thay điểm.

## 13. Cách truy tìm lỗi do bí danh

Khi một giá trị “tự nhiên thay đổi” ở nơi không dự kiến, hãy kiểm tra theo trình tự:

1. **Xác định object thực sự bị đổi.** Ghi lại kiểu và danh tính trong phạm vi cần thiết; với Python có thể dùng `is` cho hai đường tham chiếu nghi ngờ.
2. **Lần theo đường trỏ tới object.** Tên biến, phần tử list, value trong dict, trường object, `next` của linked list, nút cây, cạnh đồ thị.
3. **Tìm thao tác sửa tại chỗ.** Ví dụ `append`, `sort`, gán chỉ số, cập nhật dictionary, sửa trường, đổi `next`.
4. **Phân biệt gán lại và mutation.** `x = new_list` chỉ đổi ràng buộc của `x`; `x[:] = values` sửa list hiện có.
5. **Kiểm tra bản sao nông.** Hãy hỏi những phần tử con nào vẫn được chia sẻ.
6. **Kiểm tra invariant phụ thuộc.** Sau khi sửa một object, heap/cây/chỉ mục/bảng băm còn hợp lệ không?
7. **Sửa tại ranh giới đúng.** Sao chép, bất biến hóa dữ liệu hoặc buộc cập nhật qua API có kiểm soát; thêm kiểm tra tình huống có hai đường tham chiếu chung.

Một kỹ thuật thử nghiệm đơn giản là cố ý tạo hai bí danh rồi thực hiện cập nhật qua một đường; nếu hành vi của đường còn lại nằm ngoài hợp đồng mong muốn, thiết kế cần được điều chỉnh.

## 14. Tự kiểm tra

**Câu 1.** Cho `a = [1, 2]` và `b = a`. Sau `a = [3]`, `b` chứa gì?

**Đáp án:** `b` vẫn là `[1, 2]` vì `a` được gán tham chiếu mới, đối tượng list cũ không bị sửa.

**Câu 2.** Với `a = [[1], [2]]`, `b = a[:]`, sau `b[0].append(5)` thì `a` là gì?

**Đáp án:** `[[1, 5], [2]]` vì `b` là bản sao nông; cả hai list ngoài giữ tham chiếu đến cùng list con đầu tiên.

**Câu 3.** Tại sao `[[0] * 3] * 2` không phải cách an toàn để tạo hai hàng độc lập trong Python?

**Đáp án:** Hai vị trí hàng cùng trỏ đến một list con. Sửa phần tử hàng thứ nhất làm hàng thứ hai phản ánh cùng thay đổi. Dùng comprehension tạo mới từng hàng.

**Câu 4.** Một object được tham chiếu trong bảng băm và heap. Vì sao thay `priority` bằng cách sửa trực tiếp object có thể nguy hiểm?

**Đáp án:** Tất cả bí danh thấy giá trị mới, nhưng heap không tự sắp xếp lại khi một object bị sửa bên ngoài cơ chế heap. Bất biến thứ tự ưu tiên có thể bị phá vỡ.

**Câu 5.** Một tuple chứa dictionary có phải bất biến hoàn toàn không?

**Đáp án:** Không. Tuple không cho thay phần tử của nó, nhưng dictionary được tham chiếu bên trong vẫn có thể sửa. Đây là khác biệt giữa bất biến vỏ ngoài và bất biến sâu.

**Câu 6.** Vì sao hai danh sách liên kết bất biến có thể chia sẻ cùng đuôi mà không cần sao chép toàn bộ?

**Đáp án:** Vì các nút đuôi không thể sửa, cả hai phiên bản có thể cùng trỏ đến chúng mà vẫn duy trì giá trị lịch sử. Thêm một nút mới ở đầu chỉ cần O(1) thời gian và một nút mới.

**Câu 7.** Chia sẻ một object giữa hai hàm có đồng nghĩa xảy ra tranh chấp dữ liệu (*data race*) không?

**Đáp án:** Không. Chia sẻ tham chiếu chỉ tạo khả năng cùng truy cập trạng thái. Race liên quan đến các thao tác chạy xen kẽ/đồng thời và thiếu đồng bộ thích hợp; bài toán phụ thuộc mô hình thực thi của ngôn ngữ.

## Ghi nhớ

- **Bí danh tham chiếu** xuất hiện khi nhiều tên hoặc đường truy cập dẫn tới **cùng đối tượng**; thay đổi tại chỗ đối tượng khả biến có thể quan sát từ mọi bí danh.
- **Gán lại tham chiếu** thay đổi một đường trỏ; **mutation** thay đổi trạng thái của đối tượng đang được chia sẻ.
- **Bản sao nông** tách container ngoài nhưng thường giữ tham chiếu đến các đối tượng con; **bản sao sâu** cần xét chính sách sao chép và chi phí đồ thị đối tượng.
- Trong bảng băm, heap, cây và đồ thị, **cập nhật object được chia sẻ không tự bảo đảm invariant của các chỉ mục và cấu trúc bao quanh**.
- Chia sẻ giúp tiết kiệm bộ nhớ; bản sao, bất biến, ownership và cập nhật qua API có kiểm soát giúp quản lý tác dụng phụ. Luôn đánh giá cả **tính đúng**, **độ phức tạp thời gian** và **bộ nhớ** theo nhu cầu bài toán.
