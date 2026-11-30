# Sao chép nông, sao chép sâu và phần tử có trạng thái khả biến

## 1. Vì sao sao chép cấu trúc dữ liệu chưa chắc đã tách biệt dữ liệu?

Trong chương **Bộ nhớ và biểu diễn**, một câu hỏi quan trọng là: sau khi “sao chép” mảng, danh sách, bảng băm, cây hoặc đồ thị, việc sửa phần tử ở bản sao có làm thay đổi bản gốc hay không?

Câu trả lời phụ thuộc vào **cách các đối tượng được lưu và tham chiếu**:

- Một container có thể chứa **giá trị trực tiếp** hoặc **tham chiếu đến đối tượng** ở nơi khác.
- Hai container khác nhau có thể cùng trỏ đến **một đối tượng khả biến** (*mutable object*).
- Sao chép nông (*shallow copy*) thường tạo container mới nhưng giữ các tham chiếu tới phần tử cũ.
- Sao chép sâu (*deep copy*) cố gắng sao chép đệ quy các đối tượng được tham chiếu theo quy tắc của ngôn ngữ và từng kiểu dữ liệu; nó không có nghĩa mọi tài nguyên hay mọi đối tượng đều được nhân đôi.

Nếu nhầm lẫn các khái niệm này, một thay đổi nhỏ có thể làm hỏng dữ liệu của phần chương trình khác. Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, điều đó ảnh hưởng trực tiếp đến **bất biến**, độ đúng của thao tác và chi phí thời gian/bộ nhớ khi lựa chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị.

**Mục tiêu bài học:** giải thích được khác biệt giữa gán tham chiếu, sao chép nông và sao chép sâu; dự đoán được phần nào thay đổi khi phần tử có trạng thái khả biến; chọn chiến lược sao chép phù hợp với yêu cầu nhất quán dữ liệu và chi phí.

## 2. Nền tảng: đối tượng, tham chiếu, danh tính và khả biến

### 2.1. Gán biến chưa phải sao chép đối tượng

Xét ví dụ Python, nơi `list` là container khả biến:

```python
original = [{"name": "An", "skills": ["array"]}]
alias = original

print(alias is original)             # True: cùng một list
alias.append({"name": "Bình", "skills": []})
print(len(original))                 # 2
```

`alias = original` chỉ gán thêm **một tên cho cùng đối tượng**. Python không tự tạo list mới chỉ vì có biến mới.

Để phân tích chính xác, phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Danh tính (*identity*) | Hai tham chiếu có trỏ tới cùng đối tượng không? | `a is b` |
| Giá trị tương đương | Nội dung có được coi là bằng nhau không? | `a == b` |
| Khả biến (*mutability*) | Trạng thái bên trong đối tượng có thể thay đổi sau khi tạo không? | `list.append`, `dict.update` |
| Tham chiếu chia sẻ (*aliasing*) | Nhiều đường truy cập cùng dẫn đến một đối tượng | `rows[0] is backup[0]` |

Hai list có thể **bằng nhau theo giá trị** nhưng **khác danh tính**:

```python
a = [1, 2]
b = [1, 2]
print(a == b)   # True
print(a is b)   # False
```

### 2.2. Khả biến nằm ở từng đối tượng, không chỉ ở container ngoài cùng

- Thường **khả biến** trong Python: `list`, `dict`, `set` và các instance lớp có trường có thể sửa.
- Thường **bất biến**: `int`, `float`, `str`, `bytes`, `tuple` (bản thân tuple không cho thay các vị trí).
- **Bất biến của container không đồng nghĩa mọi đối tượng bên trong bất biến**. Một tuple vẫn có thể giữ tham chiếu tới list khả biến.

```python
record = ("A", ["new"])
# record[1] = ["done"]       # TypeError: không gán được vị trí tuple
record[1].append("done")     # Hợp lệ: đang thay đổi list bên trong
print(record)                # ('A', ['new', 'done'])
```

Vì vậy, khi đặt câu hỏi “bản sao có độc lập không?”, phải làm rõ **độc lập đến độ sâu nào** và **đối tượng nào còn khả biến**.

## 3. Sao chép nông: tạo lớp vỏ mới, giữ liên kết bên trong

Trong Python, các cách sao chép nông thông dụng gồm `items.copy()`, `list(items)`, `items[:]` đối với list; `mapping.copy()` đối với dict; và `copy.copy(obj)` đối với nhiều kiểu dữ liệu.

Xét list chứa dict, dict lại chứa một list:

```python
original = [
    {"id": 1, "tags": ["core"]},
    {"id": 2, "tags": ["graph"]},
]
shallow = original.copy()

print(shallow is original)          # False: hai list khác nhau
print(shallow[0] is original[0])    # True: cùng dict phần tử
print(shallow[0]["tags"] is original[0]["tags"])  # True

shallow.append({"id": 3, "tags": []})
print(len(original))               # 2: thay đổi cấu trúc list mới

shallow[0]["tags"].append("hash")
print(original[0]["tags"])         # ['core', 'hash']: list lồng nhau được chia sẻ
```

Sơ đồ tham chiếu:

```text
 original ───► List A ───┬──► Dict X ──► tags: List T
                        └──► Dict Y

 shallow  ───► List B ───┬──► Dict X ──► tags: List T
                        └──► Dict Y

 List A và List B khác nhau.
 Dict X, Dict Y và các phần tử con vẫn dùng chung.
```

Phân biệt hai hành động thường bị nhầm:

```python
source = [[10], [20]]
copied = source.copy()

copied[0] = [999]                  # Thay tham chiếu ở list 'copied'
print(source[0])                  # [10]: list gốc không bị thay phần tử

copied[1].append(30)              # Sửa list con được chia sẻ
print(source[1])                  # [20, 30]
```

Khi **gán lại vị trí** (`copied[0] = ...`), ta sửa cấu trúc list bên ngoài của bản sao. Khi **gọi phương thức làm thay đổi phần tử chung** (`copied[1].append(...)`), cả hai đường tham chiếu đều nhìn thấy trạng thái mới.

### Sao chép nông của dict, stack và queue

Với `dict.copy()`, dict ngoài cùng được tạo mới nhưng **khóa và giá trị vẫn được tham chiếu**. Ví dụ `settings.copy()` không đủ để tách các list, dict lồng nhau.

Stack hoặc queue thường được cài bằng list, `deque` hay danh sách liên kết. Sao chép **container** chỉ tách lịch sử thêm/lấy phần tử khỏi hai container; không bảo đảm các **tác vụ** hay **nút dữ liệu** khả biến bên trong độc lập.

```python
from collections import deque

task = {"job": "import", "status": "pending"}
queue_a = deque([task])
queue_b = queue_a.copy()

queue_b.popleft()["status"] = "done"
print(queue_a[0]["status"])        # done: cùng dict 'task'
print(len(queue_b), len(queue_a))  # 0 1: hai deque khác nhau
```

## 4. Sao chép sâu: nhân bản đồ thị đối tượng được tham chiếu

Trong Python, `copy.deepcopy(obj)` duyệt và sao chép các đối tượng con khi quy tắc sao chép của chúng cho phép. Với dữ liệu lồng nhau thường gặp như list và dict, kết quả giúp các đối tượng khả biến được sao chép **tách khỏi bản gốc**.

```python
import copy

original = [
    {"id": 1, "tags": ["core"]},
    {"id": 2, "tags": ["graph"]},
]
deep = copy.deepcopy(original)

print(deep is original)              # False
print(deep[0] is original[0])        # False
print(deep[0]["tags"] is original[0]["tags"])  # False

deep[0]["tags"].append("hash")
print(deep[0]["tags"])              # ['core', 'hash']
print(original[0]["tags"])          # ['core']
```

Tuy nhiên, **deep copy không nhất thiết tạo đối tượng mới cho mọi thứ**. Với đối tượng bất biến như số và chuỗi, giữ lại đối tượng gốc có thể là hoàn toàn hợp lý. Với đối tượng tự định nghĩa, hành vi phụ thuộc vào `__copy__`, `__deepcopy__` và cách các trường được quản lý.

### 4.1. Nhiều tham chiếu chung có còn chung ở bản sao?

Một phần tử có thể xuất hiện ở nhiều nhánh của đồ thị đối tượng. `deepcopy` của Python dùng một bảng ghi nhớ (*memo*) để xử lý những đối tượng đã sao chép: các nhánh cùng trỏ tới đối tượng cũ thường cùng trỏ tới **một bản sao tương ứng**, thay vì tạo các bản sao không liên quan.

```python
import copy

shared = {"visits": 0}
source = [shared, shared]            # Hai vị trí chung một dict
cloned = copy.deepcopy(source)

print(cloned[0] is cloned[1])       # True: chia sẻ trong bản sao được bảo toàn
print(cloned[0] is shared)          # False: tách khỏi đối tượng gốc

cloned[0]["visits"] += 1
print(cloned[1]["visits"])         # 1
print(shared["visits"])            # 0
```

**Ý nghĩa:** mục tiêu là giữ quan hệ tham chiếu bên trong cấu trúc đã nhân bản, đồng thời tách các đối tượng khả biến thông thường khỏi nguồn; không phải “mỗi lần gặp tham chiếu là tạo một đối tượng mới”.

### 4.2. Đồ thị đối tượng có chu trình

Không phải mọi cấu trúc lồng nhau đều là cây. Danh sách liên kết vòng, đồ thị có cạnh quay lại hoặc quan hệ cha–con có thể tạo **chu trình tham chiếu**.

```python
import copy

cyclic = []
cyclic.append(cyclic)                # Phần tử 0 trỏ lại chính list
cloned = copy.deepcopy(cyclic)

print(cloned is cyclic)              # False
print(cloned[0] is cloned)           # True: chu trình trong bản sao được giữ
```

Thuật toán sao chép sâu tự viết bằng đệ quy **không có bảng ghi nhớ** có nguy cơ lặp vô hạn khi gặp chu trình, và có thể nhân bản sai các đối tượng dùng chung. Bản cài thông thường của `copy.deepcopy` đã xử lý các trường hợp này cho những container được hỗ trợ; đồ thị phức tạp hoặc lớp tùy biến vẫn cần kiểm thử theo kiểu đối tượng thực tế.

### 4.3. Những thứ không thể mặc nhiên sao chép sâu

Không thể suy ra rằng nhân bản một đối tượng ứng dụng sẽ nhân bản đúng mọi tài nguyên bên ngoài nó quản lý. File đang mở, socket, lock, kết nối cơ sở dữ liệu, luồng thực thi hoặc bộ nhớ do thư viện native quản lý có thể **không sao chép được**, cần quy tắc riêng hoặc phải tiếp tục dùng chung. Trong Python, một số loại đối tượng sẽ phát sinh ngoại lệ khi gọi `deepcopy`.

Nếu đối tượng có bất biến nghiệp vụ hoặc tài nguyên riêng, hãy thiết kế hàm tạo bản sao có chủ đích, ví dụ sao chép trường dữ liệu nhưng tạo kết nối mới hoặc không mang kết nối sang bản sao. Đừng coi `deepcopy` là cơ chế sao lưu hệ thống hay một giao dịch đảm bảo nhất quán.

## 5. Phần tử có trạng thái khả biến trong cấu trúc dữ liệu

Một **phần tử khả biến** là phần tử mà trạng thái có thể thay đổi sau khi được đưa vào cấu trúc. Ví dụ: đối tượng người dùng có `score`, công việc có `status`, nút đồ thị có danh sách cạnh, hoặc khóa có các thuộc tính nội bộ.

Hãy xem điều gì xảy ra khi cùng một tác vụ được lưu trong mảng và queue:

```python
from collections import deque
from dataclasses import dataclass

@dataclass
class Task:
    title: str
    status: str = "pending"

task = Task("Xây bảng băm")
array = [task]
queue = deque([task])

array[0].status = "done"
print(queue[0].status)              # done
print(array[0] is queue[0])         # True
```

Việc một container có danh sách riêng **không quyết định** sự độc lập của phần tử. Nếu muốn snapshot độc lập tại thời điểm tạo, có thể sao chép từng tác vụ theo quy tắc mong muốn hoặc dùng `copy.deepcopy` khi kiểu dữ liệu phù hợp. Nếu mục tiêu là để mọi màn hình nhìn thấy trạng thái hiện tại của cùng tác vụ, **chia sẻ tham chiếu lại là hành vi đúng**.

### 5.1. Không phải mọi thay đổi đều vô hại: bất biến cấu trúc

Mỗi cấu trúc dữ liệu duy trì các **bất biến** mà thao tác bên ngoài không được phá vỡ.

| Cấu trúc | Phần tử khả biến có thể gây vấn đề gì? | Nguyên tắc bảo vệ |
| --- | --- | --- |
| Mảng, danh sách liên kết | Hai nơi cùng tham chiếu một bản ghi nên sửa một nơi ảnh hưởng nơi khác | Nêu rõ quy tắc sở hữu và chia sẻ |
| Stack, queue | Một công việc có thể thay đổi trạng thái sau khi enqueue/push | Phân biệt lưu tham chiếu tới tác vụ sống với lưu snapshot |
| Bảng băm | Thay đổi thuộc tính chi phối giá trị hash/equality của khóa có thể làm hỏng tra cứu | Dùng khóa có hash ổn định suốt thời gian nằm trong bảng |
| Cây tìm kiếm | Sửa khóa dùng để so sánh có thể phá vỡ thứ tự cây | Xóa và chèn lại theo khóa mới, hoặc cố định khóa |
| Heap | Sửa độ ưu tiên ngay trong phần tử có thể phá bất biến heap | Cập nhật bằng thao tác phù hợp và tái lập bất biến |
| Đồ thị | Các danh sách kề dùng chung ngoài ý muốn làm xuất hiện cạnh ở nhiều đỉnh | Tạo danh sách kề độc lập và kiểm soát cập nhật cạnh |

**Bảng băm.** Nhiều cách cài đặt dùng `hash(key)` để chọn vị trí lưu và dùng equality để so sánh. Một khóa không phù hợp khi giá trị hash thay đổi sau lúc chèn. Trong Python, `list` và `dict` không thể làm khóa `dict` thông thường vì không hashable; một lớp tự định nghĩa có hash dựa trên trường khả biến vẫn có thể tạo lỗi logic.

```python
# Mẫu an toàn: dùng khóa bất biến, sửa dữ liệu ở VALUE.
students = {
    ("CS", 101): {"name": "An", "score": 7},
}
students[("CS", 101)]["score"] = 9
print(students[("CS", 101)]["score"])     # 9
```

**Heap.** Giả sử một heap nhỏ nhất chứa phần tử là list `[priority, label]`. Sửa `priority` trực tiếp không tự chạy các bước nâng/hạ phần tử:

```python
import heapq

jobs = [[1, "A"], [5, "B"]]
heapq.heapify(jobs)
jobs[1][0] = 0                       # Đổi độ ưu tiên của phần tử đang ở dưới

print(jobs[0])                      # [1, 'A']: gốc không còn nhỏ nhất
heapq.heapify(jobs)                 # Xây lại heap khi cần
print(heapq.heappop(jobs))          # [0, 'B']
```

Trong ứng dụng cần đổi ưu tiên thường xuyên, có thể thiết kế bảng ánh xạ khóa–vị trí cùng thao tác cập nhật đúng, hoặc dùng chiến lược **thêm bản ghi ưu tiên mới, bỏ qua bản ghi cũ khi lấy** (*lazy deletion*). Không được sửa phần tử rồi giả định heap đã tự cân bằng.

**Cây tìm kiếm.** Nếu nút được đặt ở nhánh trái vì khóa nhỏ hơn cha, sau đó thuộc tính khóa tăng lên thành lớn hơn cha, cây không tự chuyển nút sang nhánh phải. Sao chép nông cây cũng có thể giữ nút dùng chung nếu phương thức clone chỉ tạo phần gốc mà giữ tham chiếu đến con: thao tác sửa khóa một nơi sẽ tác động đến cả hai.

## 6. Một lỗi phổ biến khi biểu diễn đồ thị và ma trận

Trong Python, phép nhân list **lặp lại tham chiếu**, không nhân bản đệ quy các phần tử:

```python
# Sai nếu cần một danh sách hàng xóm riêng cho mỗi đỉnh.
adj = [[]] * 3
adj[0].append(2)
print(adj)                          # [[2], [2], [2]]
print(adj[0] is adj[1])             # True

# Đúng: tạo ba list độc lập.
adj = [[] for _ in range(3)]
adj[0].append(2)
print(adj)                          # [[2], [], []]
```

Tương tự, tạo ma trận bằng `[[0] * cols] * rows` khiến các hàng dùng chung một list. Sửa `matrix[0][0]` có thể thay cả cột ở mọi hàng. Hãy viết `[[0 for _ in range(cols)] for _ in range(rows)]` hoặc dạng comprehension tương đương.

Sao chép nông một danh sách kề cũng có rủi ro tương tự:

```python
import copy

graph = {"A": ["B"], "B": ["A"]}
shallow_graph = graph.copy()
deep_graph = copy.deepcopy(graph)

shallow_graph["A"].append("C")
print(graph["A"])                  # ['B', 'C']: list kề chung

deep_graph["B"].append("D")
print(graph["B"])                  # ['A']: bản sao sâu tách list kề
```

Với đồ thị thực sự được biểu diễn bằng các **đối tượng đỉnh có liên kết**, thao tác sao chép sâu cần bảo toàn cả chu trình và quan hệ một đỉnh được nhiều cạnh tham chiếu. Bảng `memo` có vai trò quan trọng để không tạo nhiều bản sao khác nhau cho cùng một đỉnh nguồn.

## 7. So sánh chi phí thời gian và bộ nhớ

Xét một container tuần tự có `n` vị trí tham chiếu và một đồ thị đối tượng gồm `V` đối tượng, `E` liên kết có thể đi qua.

| Chiến lược | Tính độc lập đạt được | Chi phí ước lượng | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| Gán tham chiếu (`b = a`) | Không tạo đối tượng mới | `O(1)` thời gian và bộ nhớ thêm cho tên/tham chiếu | Sửa container hay con chung đều ảnh hưởng hai tên |
| Sao chép nông container tuyến tính | Container ngoài độc lập; phần tử thường dùng chung | Thường `O(n)` thời gian và bộ nhớ cho `n` tham chiếu | Thay đổi phần tử khả biến vẫn lan truyền |
| Sao chép sâu cấu trúc lồng nhau | Có thể tách các đối tượng khả biến được sao chép | Thường tỷ lệ với số đối tượng và liên kết đã duyệt, ví dụ `O(V + E)` trong mô hình đồ thị thông thường | Tốn thời gian/RAM, có giới hạn về tài nguyên và custom class |
| Sao chép có chọn lọc | Chỉ các nhánh được chọn là độc lập | Phụ thuộc số phần tử/nhánh thực sự sao chép | Cần quy tắc rõ nhánh nào chia sẻ, nhánh nào tách |
| Dùng dữ liệu bất biến | Chia sẻ an toàn nếu không còn trạng thái khả biến có thể đổi qua các tham chiếu | Có thể giảm nhu cầu clone; tạo phiên bản mới vẫn có chi phí | Phải thiết kế đường cập nhật dữ liệu phù hợp |

**Các giả định cần nhớ:**

- `O(n)` cho shallow copy đúng với container tuyến tính phải chép `n` vị trí. Một đối tượng chỉ có vài trường có thể được sao chép nông với công việc hằng số; với các kiểu khác, chi phí phụ thuộc quy tắc cài đặt.
- Deep copy không có một Big-O chung áp dụng cho mọi đối tượng. Ký hiệu `O(V + E)` là ước lượng trong mô hình duyệt đồ thị đối tượng với lượng công việc hữu hạn trên từng nút/cạnh, không bao gồm chi phí nặng của logic tùy biến hoặc sao chép payload lớn.
- Dù dùng `deepcopy`, bộ nhớ thực tế không nhất thiết **gấp đôi chính xác**: đối tượng bất biến có thể được tái dùng; object graph có thể chứa các vùng chia sẻ; allocator có overhead; và bản gốc cùng bản sao có thể cùng tồn tại tại thời điểm đỉnh RAM.
- Sao chép không tự giúp chương trình **thread-safe**. Nếu luồng khác sửa nguồn trong khi đang sao chép, snapshot thu được có thể không phản ánh một thời điểm nhất quán nếu thiếu cơ chế đồng bộ.

### Khi sao chép sâu làm hệ thống chậm hơn

Giả sử một dịch vụ có cây 100.000 nút, mỗi lần cập nhật một nút lại `deepcopy` toàn bộ cây. Dù mỗi cập nhật chỉ chạm một nút, công việc sao chép có thể tỷ lệ với toàn bộ cây và làm tăng bộ nhớ đỉnh. Nếu yêu cầu là lưu nhiều phiên bản của cây, các kỹ thuật **copy-on-write**, **path copying** hoặc **persistent data structure** có thể chỉ tạo mới phần thay đổi và chia sẻ những nhánh bất biến. Đổi lại, cách cài đặt, quản lý vòng đời và bảo đảm không sửa nhánh chia sẻ phức tạp hơn.

Với ứng dụng nhỏ, `deepcopy` nhiều khi đủ dễ hiểu và đáng tin nếu các kiểu được hỗ trợ; tối ưu hóa phân chia bản sao chỉ nên được cân nhắc khi có yêu cầu cụ thể về RAM, độ trễ hoặc số lượng phiên bản.

## 8. Thiết kế để kiểm soát trạng thái chia sẻ

### 8.1. Nêu rõ chính sách sở hữu dữ liệu

Khi thiết kế API hoặc lớp container, cần trả lời:

1. Khi **đưa phần tử vào**, container giữ nguyên tham chiếu hay tạo bản sao?
2. Khi **lấy phần tử ra**, người gọi có được phép sửa trực tiếp đối tượng đang lưu không?
3. Khi **sao chép container**, mong muốn một view chung dữ liệu, một snapshot độc lập hay một cấu trúc có chia sẻ bất biến?
4. Nếu phần tử là **khóa hoặc độ ưu tiên**, ai chịu trách nhiệm duy trì hash, thứ tự và bất biến heap/cây?
5. Có tài nguyên **không sao chép được** hoặc trạng thái liên quan đến bên ngoài như file, kết nối, lock không?

Không có chính sách chung phù hợp mọi bài toán. Một bộ nhớ đệm muốn tất cả người đọc nhận cùng đối tượng đang sống; một bước chạy mô phỏng muốn mỗi kịch bản có trạng thái riêng. Chính sách sao chép phải bắt nguồn từ yêu cầu đúng đắn trước khi tối ưu chi phí.

### 8.2. Sao chép đúng phần cần thay đổi

Nếu muốn đổi một thuộc tính của một phần tử trong danh sách mà giữ các phần tử khác chung tham chiếu, có thể tạo list ngoài mới rồi thay đúng phần tử:

```python
from dataclasses import dataclass, replace

@dataclass
class Task:
    title: str
    status: str

tasks = [Task("A", "pending"), Task("B", "pending")]
updated = tasks.copy()             # Sao chép nông list ngoài
updated[0] = replace(updated[0], status="done")

print(tasks[0].status)             # pending
print(updated[0].status)           # done
print(tasks[1] is updated[1])      # True: phần tử B được chia sẻ
```

Cách này chỉ an toàn nếu quy tắc nghiệp vụ **cho phép chia sẻ phần tử B** và các trường còn lại của phần tử A không giữ tham chiếu khả biến cần tách. `dataclasses.replace` tạo instance mới theo các trường được cung cấp và những trường hiện có; nó **không phải deep copy** các trường lồng nhau.

### 8.3. Tránh tham số mặc định khả biến và cache vô tình chia sẻ

```python
# Không nên: cùng list mặc định được giữ qua nhiều lần gọi.
def add_bad(item, bucket=[]):
    bucket.append(item)
    return bucket

print(add_bad("A"))                # ['A']
print(add_bad("B"))                # ['A', 'B']

# Nên: tạo list mới cho mỗi lần gọi nếu không được truyền vào.
def add_good(item, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(item)
    return bucket

print(add_good("A"))               # ['A']
print(add_good("B"))               # ['B']
```

Nguyên nhân của lỗi này tương tự aliasing trong cấu trúc lồng nhau: nhiều lần gọi vô tình chia sẻ một đối tượng có thể thay đổi.

## 9. Quy trình chọn cách sao chép

| Yêu cầu | Hướng xử lý thường phù hợp | Cần kiểm tra |
| --- | --- | --- |
| Chỉ thêm/xóa vị trí trong container riêng, phần tử có thể chia sẻ | Sao chép nông | Không có thao tác sửa trường phần tử được chia sẻ ngoài ý muốn |
| Muốn chỉnh dữ liệu lồng nhau mà nguồn giữ nguyên | Sao chép sâu hoặc sao chép có chọn lọc | Chu trình, đối tượng chung, tài nguyên, lớp tùy biến |
| Chia sẻ trạng thái tác vụ thực giữa queue, cache và giao diện | Giữ tham chiếu có chủ đích | Ai được phép thay đổi, đồng bộ khi truy cập đồng thời |
| Cần nhiều phiên bản dữ liệu lớn với thay đổi nhỏ | Cấu trúc bất biến, path copying hoặc copy-on-write | Quy tắc không sửa các nhánh đang được chia sẻ |
| Phần tử đóng vai trò khóa, độ ưu tiên hoặc giá trị sắp xếp | Giữ trường đó bất biến hoặc dùng API cập nhật cấu trúc | Hash ổn định, bất biến heap/cây đúng sau cập nhật |

Một quyết định tốt thường theo thứ tự:

1. **Xác định mức độc lập cần có.** Chỉ container bên ngoài khác nhau hay cả đối tượng lồng nhau phải khác?
2. **Tìm những nơi có thể thay đổi trạng thái.** Sơ đồ tham chiếu giúp phát hiện các đường truy cập cùng đến một đối tượng.
3. **Kiểm tra bất biến cấu trúc.** Với hash, tree, heap, không được thay khóa/độ ưu tiên theo cách khiến cấu trúc mất nhất quán.
4. **Ước lượng chi phí.** Đếm số vị trí, số đối tượng và liên kết cần sao chép; xét bộ nhớ đỉnh, độ trễ và vòng đời.
5. **Thử nghiệm trường hợp biên.** Có phần tử trùng tham chiếu, container rỗng, đồ thị có chu trình, phần tử chứa resource và thao tác cập nhật liên tiếp.

## 10. Bài tập tự kiểm tra

**Bài 1 — Dự đoán kết quả:**

```python
import copy

a = [{"scores": [1, 2]}]
b = a
c = a.copy()
d = copy.deepcopy(a)

c[0]["scores"].append(3)
d[0]["scores"].append(4)
print(a[0]["scores"])
print(b is a, c is a, d[0] is a[0])
```

Hãy giải thích từng dòng theo quan hệ tham chiếu. **Gợi ý kiểm tra:** hai phép `append` tác động lên các list con khác nhau; `b` chỉ là tên khác của `a`.

**Bài 2 — Đồ thị:** Cho `adj = [[]] * 4`. Sau lệnh `adj[2].append(3)`, đồ thị biểu diễn bao nhiêu danh sách kề khác nhau trong bộ nhớ? Viết lại cách tạo `adj` để mỗi đỉnh có danh sách riêng.

**Bài 3 — Hash và heap:** Giải thích tại sao (a) thay một thuộc tính dùng để tính hash của khóa đang nằm trong bảng băm, và (b) thay trường ưu tiên của phần tử đang nằm trong heap đều có thể làm hỏng bất biến của cấu trúc. Đề xuất một cách cập nhật đúng cho mỗi trường hợp.

**Bài 4 — Đồ thị có chu trình:** Tạo một list tự tham chiếu, dùng `copy.deepcopy` rồi kiểm tra rằng bản sao không phải list gốc nhưng phần tử tự tham chiếu vẫn trỏ về chính bản sao. Vì sao thuật toán clone đệ quy không có `memo` khó xử lý tình huống này?

**Bài 5 — Chọn giải pháp:** Một hệ thống có 50.000 bản ghi, mỗi bản ghi gồm ID bất biến và danh sách lịch sử khả biến. Cần tạo báo cáo rồi thêm ghi chú tạm vào lịch sử trong báo cáo mà dữ liệu nguồn không đổi. Sao chép nông toàn bộ list bản ghi có đủ không? Có phương án nào giảm số đối tượng phải sao chép so với `deepcopy` toàn bộ nếu chỉ 100 bản ghi cần chỉnh?

## 11. Ghi nhớ

**Gán tham chiếu** tạo thêm một đường truy cập đến cùng đối tượng; **sao chép nông** tạo lớp container mới nhưng thường giữ các phần tử chung; **sao chép sâu** tạo bản sao đệ quy của phần dữ liệu được hỗ trợ và thường bảo toàn quan hệ dùng chung/chu trình trong đồ thị đối tượng. Khi phần tử **khả biến**, hãy kiểm tra ai đang cùng tham chiếu tới nó, đặc biệt nếu các thuộc tính của nó quyết định thứ tự hoặc vị trí trong bảng băm, cây hay heap. Lựa chọn sao chép phải đáp ứng yêu cầu đúng đắn, rồi mới cân đối thời gian, bộ nhớ và độ phức tạp triển khai.
