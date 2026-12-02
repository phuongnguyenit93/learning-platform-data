# Lựa chọn giữa bất biến, sao chép khi ghi và sửa trực tiếp

## 1. Bài toán chọn cách cập nhật dữ liệu

Một cấu trúc dữ liệu có thể được cập nhật theo nhiều cách. Ví dụ, một dịch vụ lưu cấu hình có thể sửa dictionary hiện tại, tạo một cấu hình mới không thay đổi cấu hình cũ, hoặc chia sẻ cấu hình cho tới khi có bên đầu tiên ghi dữ liệu.

Ba chiến lược phổ biến là:

- **Sửa trực tiếp (direct mutation):** thay đổi object hiện có.
- **Bất biến (immutability):** không sửa object đã tạo; thao tác cập nhật trả về giá trị hoặc phiên bản mới.
- **Sao chép khi ghi (copy-on-write, COW):** nhiều bản cùng chia sẻ dữ liệu lúc đầu; khi một bản cần ghi, nó tách phần dữ liệu bị sửa thành bản riêng.

Không có chiến lược nào luôn tốt nhất. Quyết định phụ thuộc vào số lần đọc/ghi, kích thước dữ liệu, số snapshot cần giữ, mức độ chia sẻ, yêu cầu đồng thời và khả năng chấp nhận chi phí cấp phát.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Bất biến và phiên bản** này tập trung vào lựa chọn giữa bất biến, copy-on-write và sửa trực tiếp.

Sau bài học, bạn có thể:

1. Phân biệt ngữ nghĩa và chi phí của ba chiến lược cập nhật.
2. Chọn cách cập nhật theo tỷ lệ đọc/ghi và số phiên bản cần giữ.
3. Giải thích copy granularity và write amplification.
4. Nhận diện aliasing và payload mutable trong cấu trúc được chia sẻ.
5. Cài đặt ví dụ sửa trực tiếp, cập nhật bất biến và COW.
6. Phân tích tác động tới concurrency, garbage collection và latency.
7. Thiết kế kiểm thử xác minh snapshot cũ không bị thay đổi.

## 2. Sửa trực tiếp: cập nhật cùng một object

Với direct mutation, nhiều phần của chương trình có thể giữ tham chiếu tới cùng object. Khi một phần sửa object, mọi nơi đang nhìn object đó đều thấy trạng thái mới.

~~~python
settings = {"theme": "light", "font_size": 14}
reader = settings

settings["theme"] = "dark"

assert reader["theme"] == "dark"
assert reader is settings
~~~

Đây là hành vi mong đợi nếu settings là trạng thái dùng chung và mọi caller đều cần nhìn giá trị hiện hành. Nhưng nó gây vấn đề nếu reader được kỳ vọng là snapshot cũ.

### 2.1. Ưu điểm

- Thường ít cấp phát object mới.
- Thao tác cập nhật một vị trí có thể O(1).
- Tận dụng vùng nhớ liên tục và cache locality tốt.
- Phù hợp với cấu trúc lớn, cập nhật thường xuyên và chỉ cần một trạng thái hiện hành.
- Dễ biểu diễn các thuật toán vốn được thiết kế theo kiểu tại chỗ.

### 2.2. Chi phí và rủi ro

- Caller khác có thể nhìn thấy thay đổi ngoài dự kiến.
- Khó giữ snapshot nhất quán nếu nhiều reader đang truy cập.
- Cần đồng bộ khi nhiều thread cùng đọc/ghi.
- Lỗi aliasing có thể khiến một thành phần sửa dữ liệu của thành phần khác.
- Khó Undo/Redo nếu không có log hoặc bản sao trước đó.

Direct mutation là lựa chọn hợp lý khi ownership rõ ràng, trạng thái cũ không cần giữ và chi phí đồng bộ được kiểm soát.

## 3. Bất biến: tạo trạng thái mới

Một object immutable không thay đổi sau khi tạo. Thao tác cập nhật trả về object mới:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    theme: str
    font_size: int


version_0 = Settings("light", 14)
version_1 = Settings("dark", version_0.font_size)

assert version_0.theme == "light"
assert version_1.theme == "dark"
~~~

Phiên bản cũ vẫn giữ nguyên. Nếu object gồm nhiều node immutable, phiên bản mới có thể chia sẻ các node không đổi bằng structural sharing.

### 3.1. Ưu điểm

- Snapshot cũ vẫn hợp lệ sau update.
- Nhiều reader có thể đọc cùng dữ liệu immutable mà không cần khóa để bảo vệ việc sửa node.
- Dễ Undo/Redo và tạo nhánh thử nghiệm.
- Equality và cache có thể đơn giản hơn khi giá trị không thay đổi.
- Giảm lỗi do aliasing trên chính các object immutable.

### 3.2. Chi phí và rủi ro

- Tạo object mới có thể gây allocation.
- Nếu không có structural sharing, update có thể sao chép O(n) dữ liệu.
- Cấu trúc persistent cần thiết kế path copying, trie hoặc cây phù hợp.
- Giữ nhiều phiên bản làm các node cũ tiếp tục sống.
- Immutable ở lớp ngoài không đảm bảo payload lồng bên trong cũng immutable.

Bất biến phù hợp khi cần snapshot, lịch sử phiên bản, chia sẻ nhiều reader hoặc suy luận trạng thái rõ ràng.

## 4. Copy-on-write: chia sẻ cho tới lần ghi

Copy-on-write trì hoãn việc sao chép. Hai bản ban đầu có thể tham chiếu cùng buffer. Khi một bản chuẩn bị ghi, nó tạo bản riêng cho vùng dữ liệu cần thay đổi rồi mới thực hiện phép ghi.

~~~text
Trước khi ghi:

  Bản A ----\
             +---- Buffer chung
  Bản B ----/

Sau khi B ghi:

  Bản A -------- Buffer gốc

  Bản B -------- Buffer đã sao chép và sửa
~~~

Ngữ nghĩa nhìn từ caller thường giống mutable object: caller gọi thao tác ghi trên bản của mình. COW bảo đảm bản khác không bị thay đổi ngoài ý muốn.

### 4.1. Các bước của một lần ghi

1. Kiểm tra vùng dữ liệu đang được chia sẻ hay không.
2. Nếu chưa chia sẻ, ghi trực tiếp vào vùng riêng.
3. Nếu đang chia sẻ, sao chép đơn vị dữ liệu bị ghi.
4. Chuyển bản hiện tại sang vùng mới.
5. Thực hiện phép ghi trên vùng riêng.

Nếu bản sao không bao giờ bị ghi, chi phí copy có thể được tránh hoàn toàn.

### 4.2. COW không đồng nghĩa với persistent data structure

COW thường giữ giao diện mutable và sao chép khi có write. Persistent structure thường giữ node immutable và mỗi update trả về một root mới. Cả hai có thể chia sẻ dữ liệu, nhưng thời điểm copy, đơn vị copy và ngữ nghĩa API khác nhau.

### 4.3. COW không tự động rẻ

Nếu một lần ghi buộc phải sao chép toàn bộ buffer kích thước n, lần ghi đầu vẫn tốn O(n). COW có lợi nhất khi nhiều bản được tạo nhưng ít bản thực sự ghi, hoặc khi đơn vị copy nhỏ hơn toàn bộ cấu trúc.

## 5. Đơn vị sao chép (copy granularity)

Hiệu quả COW phụ thuộc vào phần dữ liệu phải sao chép khi ghi:

| Đơn vị sao chép | Ví dụ | Hệ quả |
| --- | --- | --- |
| Toàn bộ object | Copy một list hoặc byte buffer | Dễ hiểu nhưng lần ghi đầu có thể O(n) |
| Chunk/page | Copy một page trong memory-mapped file hoặc storage engine | Chỉ copy vùng bị ghi |
| Node/path | Tạo node mới trên đường đi của cây | Gần với path copying và persistent structures |
| Block trong trie | Copy một nhánh của persistent vector | Chi phí theo chiều cao trie |

Copy granularity nhỏ giảm lượng dữ liệu copy, nhưng tăng metadata, indirection và độ phức tạp quản lý ownership.

### 5.1. Write amplification

Write amplification là lượng dữ liệu thực sự phải ghi/copy lớn hơn lượng dữ liệu logic mà ứng dụng thay đổi.

Ví dụ: sửa một byte trong buffer 1 MB nhưng COW phải copy toàn bộ 1 MB. Ứng dụng chỉ đổi 1 byte, nhưng hệ thống di chuyển 1 MB dữ liệu trước khi ghi.

### 5.2. Read amplification

Một cấu trúc chia sẻ nhiều lớp có thể cần đi qua nhiều con trỏ hoặc lớp indirection khi đọc. COW/persistent structure tiết kiệm copy nhưng có thể làm truy cập chậm hơn do cache miss hoặc phân mảnh bộ nhớ.

## 6. Bảng so sánh ba chiến lược

| Tiêu chí | Sửa trực tiếp | Bất biến/persistent | Copy-on-write |
| --- | --- | --- | --- |
| Cách cập nhật | Sửa object hiện tại | Trả về phiên bản mới | Copy vùng chia sẻ khi ghi |
| Phiên bản cũ | Bị thay đổi nếu cùng object | Được giữ nguyên | Được giữ nguyên sau khi fork |
| Chi phí đọc | Thường thấp | Thường thấp, có thể thêm indirection | Thường thấp trước/sau khi tách |
| Chi phí ghi | Thường thấp | Tạo node mới hoặc copy path | Có thể copy buffer/page trước khi ghi |
| Bộ nhớ khi chỉ đọc | Một bản dữ liệu | Chia sẻ node không đổi | Các bản dùng chung buffer |
| Nhiều snapshot | Cần tự copy/log | Hỗ trợ tự nhiên | Hỗ trợ theo cơ chế detach |
| Đồng thời | Cần đồng bộ read/write | Reader dễ chia sẻ immutable node | Cần đồng bộ detach và ghi |
| Phù hợp | Một trạng thái hiện hành, ghi nhiều | Nhiều snapshot, nhiều reader | Fork nhiều, ít bản ghi |

### 6.1. Một ví dụ ngắn

~~~python
# Sửa trực tiếp: cùng list bị thay đổi.
current = [1, 2, 3]
alias = current
current[0] = 9
assert alias == [9, 2, 3]

# Bất biến theo kiểu copy-on-update: tạo giá trị mới.
old_value = (1, 2, 3)
new_value = (9,) + old_value[1:]
assert old_value == (1, 2, 3)
assert new_value == (9, 2, 3)

# COW: fork tạo handle riêng, bản ghi mới tách buffer khi cần.
base = CowArray([1, 2, 3])
branch = base.fork()
branch.set(0, 9)
assert base.to_tuple() == (1, 2, 3)
assert branch.to_tuple() == (9, 2, 3)
~~~

## 7. Cách chọn theo workload

Không nên bắt đầu bằng câu hỏi “cách nào hiện đại hơn?”. Hãy mô tả workload:

- Bao nhiêu thao tác đọc cho mỗi lần ghi?
- Có bao nhiêu snapshot cùng sống?
- Bao nhiêu bản thực sự bị sửa sau khi fork?
- Mỗi lần ghi thay đổi một phần nhỏ hay gần như toàn bộ?
- Có cần Undo/Redo hoặc đọc snapshot nhất quán?
- Payload có thể immutable không?
- Có nhiều thread/process cùng truy cập không?

### 7.1. Chọn sửa trực tiếp

Ưu tiên direct mutation khi:

- Chỉ cần một trạng thái hiện hành.
- Ghi thường xuyên và cần latency thấp.
- Ownership rõ, không có caller cần snapshot cũ.
- Có thể bảo vệ vùng ghi bằng lock hoặc single-writer design.
- Cấu trúc có locality tốt và cập nhật tại chỗ đơn giản.

Ví dụ: bộ đếm trong một worker đơn luồng, buffer tái sử dụng trong vòng lặp xử lý, hoặc mảng tạm của thuật toán.

### 7.2. Chọn bất biến

Ưu tiên immutable/persistent khi:

- Cần giữ nhiều phiên bản hoặc nhánh lịch sử.
- Có nhiều reader cần snapshot ổn định.
- Update thường thay đổi một đường hoặc một phần nhỏ của cấu trúc.
- Muốn chia sẻ dữ liệu an toàn giữa các thành phần.
- Có thể dùng persistent tree, trie, vector hoặc map.

Ví dụ: state của UI, lịch sử chỉnh sửa, cấu hình theo version, AST hoặc trạng thái compiler.

### 7.3. Chọn copy-on-write

Ưu tiên COW khi:

- Tạo nhiều bản sao nhưng phần lớn chỉ đọc.
- Chỉ một số bản sao được ghi.
- Có cơ chế xác định và tách vùng ghi rõ ràng.
- Copy granularity đủ nhỏ so với dữ liệu tổng.
- Cần giao diện mutable hoặc tương thích với API hiện có.

Ví dụ: snapshot memory page, buffer lớn được fork cho nhiều worker, hoặc page tree trong storage engine.

### 7.4. Khi không chắc

Bắt đầu bằng cách đơn giản nhất đáp ứng đúng semantics, đo tỷ lệ đọc/ghi và bộ nhớ, sau đó tối ưu phần nóng. Đừng dùng COW nếu hầu hết bản sao đều bị ghi ngay; đừng dùng persistent structure nếu không cần giữ phiên bản; đừng sửa trực tiếp nếu reader phải nhìn snapshot nhất quán.

## 8. Ví dụ COW trên buffer Python

Ví dụ dưới đây minh họa COW ở mức toàn bộ buffer. Các bản fork ban đầu cùng tham chiếu một tuple immutable. Khi một bản ghi lần đầu, nó chuyển tuple thành list riêng. Các lần ghi tiếp theo trên bản đó sửa list riêng mà không phải copy lại.

~~~python
class CowArray:
    def __init__(self, values=()):
        self._buffer = tuple(values)

    @classmethod
    def _from_buffer(cls, buffer):
        instance = cls.__new__(cls)
        instance._buffer = buffer
        return instance

    def fork(self):
        # Nếu buffer đang mutable, đóng băng trước khi chia sẻ.
        if isinstance(self._buffer, list):
            self._buffer = tuple(self._buffer)
        return CowArray._from_buffer(self._buffer)

    def __len__(self):
        return len(self._buffer)

    def __getitem__(self, index):
        return self._buffer[index]

    def set(self, index, value):
        if isinstance(self._buffer, tuple):
            self._buffer = list(self._buffer)
        self._buffer[index] = value

    def to_tuple(self):
        return tuple(self._buffer)
~~~

### 8.1. Kiểm tra chia sẻ trước khi ghi

~~~python
original = CowArray([10, 20, 30])
copy_a = original.fork()
copy_b = original.fork()

assert original._buffer is copy_a._buffer
assert original._buffer is copy_b._buffer
~~~

Ba wrapper đang tham chiếu cùng tuple immutable. Chưa có buffer nào phải sao chép.

### 8.2. Ghi tách một bản

~~~python
copy_a.set(1, 99)

assert copy_a.to_tuple() == (10, 99, 30)
assert original.to_tuple() == (10, 20, 30)
assert copy_b.to_tuple() == (10, 20, 30)
assert copy_a._buffer is not original._buffer
~~~

Chỉ copy_a chuyển sang list riêng. original và copy_b tiếp tục dùng tuple gốc.

### 8.3. Fork sau khi một bản đã ghi

~~~python
copy_a.set(0, 7)
copy_c = copy_a.fork()

assert copy_a._buffer is copy_c._buffer

copy_c.set(2, 88)
assert copy_a.to_tuple() == (7, 99, 30)
assert copy_c.to_tuple() == (7, 99, 88)
~~~

Khi fork copy_a, lớp đóng băng list hiện tại thành tuple rồi chia sẻ tuple đó. Lần ghi tiếp theo trên copy_c tạo list riêng.

### 8.4. Giới hạn của ví dụ

- Đây là COW ở mức toàn buffer, nên lần ghi đầu có chi phí O(n).
- Ví dụ dùng tuple để bảo đảm buffer đang chia sẻ không bị sửa.
- Tuple chỉ bất biến nông: nếu phần tử bên trong là list hoặc dictionary, payload vẫn có thể bị sửa qua alias.
- Đây là minh họa một luồng; không có lock hoặc atomic reference management cho nhiều thread.
- API không theo dõi số owner. Python garbage collector quản lý vòng đời tuple; mỗi wrapper chỉ thay tham chiếu của chính nó khi detach.
- fork() tạo wrapper mới. Nếu chỉ gán alias = original, hai tên vẫn trỏ cùng wrapper và sẽ nhìn thấy cùng thay đổi; đó là aliasing bình thường của Python.

Trong hệ thống thực tế, COW thường cần quản lý reference count/ownership, granularity theo page/chunk và đồng bộ thao tác detach.

## 9. Cập nhật bất biến và persistent path copying

Đối với một cấu trúc dạng cây, bất biến không nhất thiết sao chép toàn bộ dữ liệu. Path copying tạo node mới trên đường từ root tới vị trí thay đổi và giữ nguyên các nhánh khác.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TreeNode:
    key: int
    left: TreeNode | None = None
    right: TreeNode | None = None


def insert(node, key):
    if node is None:
        return TreeNode(key)
    if key == node.key:
        return node
    if key < node.key:
        new_left = insert(node.left, key)
        if new_left is node.left:
            return node
        return TreeNode(node.key, new_left, node.right)

    new_right = insert(node.right, key)
    if new_right is node.right:
        return node
    return TreeNode(node.key, node.left, new_right)
~~~

### 9.1. Độ phức tạp

Với cây có chiều cao h:

- Tìm vị trí chèn: O(h).
- Số node mới: O(h).
- Các subtree ngoài đường cập nhật: O(1) tham chiếu được tái sử dụng.
- Nếu cây cân bằng: h = O(log n).
- Nếu cây lệch: h = O(n).

Đây là structural sharing có ngữ nghĩa bất biến. COW buffer ở mục trước sao chép toàn bộ buffer trong lần ghi đầu; path copying chỉ tạo lại đường đi.

Các ví dụ type union bằng dấu | và dataclass slots cần Python 3.10 trở lên.

## 10. Aliasing và bất biến sâu

Một wrapper immutable hoặc buffer tuple không làm payload lồng bên trong tự động immutable.

~~~python
base = CowArray([{"tags": ["red"]}])
branch = base.fork()

branch[0]["tags"].append("large")

assert base[0]["tags"] == ["red", "large"]
assert branch[0]["tags"] == ["red", "large"]
~~~

Hai buffer tuple khác nhau vẫn có thể chứa tham chiếu tới cùng dictionary. Thay đổi dictionary tác động tới cả hai phiên bản.

### 10.1. Cách tránh

- Lưu payload immutable như int, str, tuple và frozenset khi phù hợp.
- Chuyển object mutable thành immutable snapshot trước khi đưa vào cấu trúc chia sẻ.
- Dùng deep copy nếu cần bản sao độc lập của object graph và chi phí cho phép.
- Quy định ownership: chỉ một thành phần được ghi payload, các thành phần khác chỉ đọc.
- Không trả tham chiếu mutable nội bộ nếu caller không được phép sửa.

### 10.2. Chọn độ sâu copy

Shallow copy chỉ sao chép lớp container ngoài. Deep copy đi theo các tham chiếu và cố gắng sao chép object graph. Structural sharing chỉ an toàn nếu mọi object được chia sẻ đều bất biến hoặc tuân theo ownership rõ ràng.

Không nên deep copy mù quáng: file handle, socket, lock, generator và resource bên ngoài có thể không thể hoặc không nên sao chép.

## 11. Concurrency và tính nhất quán

Chiến lược cập nhật ảnh hưởng tới cách nhiều thread/process phối hợp:

### 11.1. Direct mutation

Nếu nhiều reader và writer cùng truy cập mutable object, cần bảo vệ invariant bằng lock, actor/single-writer hoặc cơ chế đồng bộ tương đương. Chỉ khóa riêng từng phép gán có thể chưa đủ; một thao tác nhiều bước cần được nhìn như một transaction nếu reader không được thấy trạng thái trung gian.

### 11.2. Immutable/persistent

Reader có thể cùng đọc một phiên bản immutable mà không cần khóa để bảo vệ việc sửa node. Writer tạo root mới rồi publish root mới bằng cơ chế đồng bộ phù hợp. Việc publish root, thứ tự bộ nhớ và thu hồi node cũ vẫn cần được xử lý đúng trong môi trường native/concurrent.

### 11.3. Copy-on-write

COW không tự động làm thao tác ghi an toàn thread. Hai thread có thể cùng thấy buffer đang chia sẻ và đồng thời detach, hoặc cùng ghi lên một bản mutable. Cần bảo vệ refcount, detach và publication bằng lock/atomic protocol phù hợp với runtime.

### 11.4. Snapshot không đồng nghĩa transaction

Một snapshot bất biến bảo đảm reader thấy một trạng thái ổn định. Nó không tự bảo đảm nhiều thao tác ghi được commit nguyên tử, không giải quyết conflict giữa writer và không thay thế transaction isolation.

## 12. Bộ nhớ, latency và số phiên bản

Gọi n là kích thước dữ liệu, k là số bản sao/snapshot đang sống, h là chiều cao đường cập nhật:

| Chiến lược | Chi phí ghi điển hình | Bộ nhớ khi giữ nhiều bản |
| --- | --- | --- |
| Direct mutation | O(1) cho cập nhật một vị trí | O(n) cho trạng thái hiện hành |
| Full immutable copy | O(n) cho container/cấu trúc đầy đủ | O(kn) |
| Persistent path copying | O(h) node mới | O(n + kh) với k update và cây ban đầu dùng chung |
| COW toàn buffer | O(n) ở lần ghi đầu của mỗi fork | Gần O(n) khi chỉ đọc; tăng theo số bản bị detach |
| COW theo page/chunk | O(page size/chunk size) ở lần ghi đầu vào vùng đó | Phụ thuộc số page/chunk bị detach |

Các công thức là mô hình đơn giản. Payload, metadata, allocator, alignment, fragmentation và số phiên bản còn sống làm thay đổi memory footprint thực tế.

### 12.1. Read-heavy workload

Nếu tạo nhiều snapshot nhưng hầu hết chỉ đọc, COW có thể tiết kiệm copy. Persistent immutable cũng phù hợp vì các reader chia sẻ node. Direct mutation chỉ phù hợp nếu mọi reader chấp nhận nhìn cùng trạng thái đang thay đổi hoặc có snapshot riêng.

### 12.2. Write-heavy workload

Nếu mọi bản fork đều bị ghi ngay, COW có thể trả chi phí copy ở gần như mọi bản cộng thêm metadata. Direct mutation có thể nhanh hơn nếu không cần snapshot. Persistent structure vẫn hữu ích khi cần giữ lịch sử nhưng nên đo allocation và GC.

### 12.3. Update nhỏ trên cấu trúc lớn

Nếu mỗi update chỉ thay một nhánh, path copying hoặc COW theo page/chunk có thể tránh copy toàn bộ. Chọn theo cấu trúc truy cập: cây phù hợp path copying; vùng nhớ hoặc file phù hợp page/chunk COW.

### 12.4. Latency đuôi

COW có thể tạo độ trễ đột biến ở lần ghi đầu do copy buffer/page. Full copy có thể tạo spike tương tự mỗi lần snapshot. Persistent structures phân tán allocation theo đường đi nhưng vẫn có thể tạo áp lực GC. Đo p95/p99 latency, không chỉ throughput trung bình.

## 13. COW trong hệ điều hành và storage

COW thường xuất hiện ở những hệ thống quản lý vùng dữ liệu lớn:

### 13.1. Process fork

Một số hệ điều hành cho phép process con ban đầu dùng chung các memory page với process cha. Page được đánh dấu để theo dõi ghi. Khi một bên ghi, kernel tạo page riêng cho bên đó rồi tiếp tục thao tác.

Lợi ích là fork process không cần copy toàn bộ RAM ngay lập tức. Nếu process con chỉ đọc hoặc kết thúc sớm, nhiều page có thể chưa bao giờ bị copy.

### 13.2. Snapshot filesystem hoặc volume

Một storage engine có thể tạo snapshot bằng cách giữ lại các block cũ. Khi block được sửa, hệ thống ghi block mới ở vị trí khác và cập nhật metadata để snapshot cũ vẫn tham chiếu block cũ.

Đây là COW theo block/page. Metadata và transaction log phải bảo đảm crash consistency; chỉ chia sẻ block không đủ để tạo snapshot bền vững an toàn.

### 13.3. Persistent tree trong storage engine

Một B-tree có thể dùng path copying: cập nhật một key tạo node mới trên đường từ root tới leaf. Root cũ giữ snapshot trước; root mới trỏ tới các node mới và subtree không đổi. Đây là structural sharing theo node.

Các hệ thống có thể kết hợp page COW, persistent tree và log để cân bằng hiệu năng, snapshot và khả năng phục hồi.

## 14. Bất biến trong UI và state management

UI thường có nhiều component cùng đọc một state. Nếu một component sửa trực tiếp object dùng chung, component khác có thể nhận thay đổi mà không qua cơ chế thông báo hoặc kiểm soát.

Một mô hình immutable:

~~~python
state_0 = {
    "user": {"name": "An", "role": "viewer"},
    "filters": ("active", "recent"),
}

state_1 = {
    **state_0,
    "user": {**state_0["user"], "role": "editor"},
}

assert state_0["user"]["role"] == "viewer"
assert state_1["user"]["role"] == "editor"
assert state_1["filters"] is state_0["filters"]
~~~

Ví dụ tạo dictionary mới ở root và ở nhánh user, đồng thời chia sẻ tuple filters bất biến. Đây là structural sharing thủ công ở hai cấp.

Trong UI framework, identity của object thường được dùng để phát hiện nhánh nào thay đổi. Nếu sửa object tại chỗ mà vẫn giữ identity, cơ chế so sánh tham chiếu có thể không nhận ra update.

## 15. Caching và memoization

Immutable value phù hợp với cache vì key/value không đổi sau khi được đưa vào cache:

- Hash của key ổn định.
- Kết quả đã tính có thể được tái sử dụng.
- Nhiều reader không cần khóa để bảo vệ payload immutable.

Với mutable object, cache có thể trở nên stale nếu object bị sửa mà cache không biết. Cần version number, invalidation hoặc copy để cách ly dữ liệu.

COW có thể hữu ích khi nhiều consumer đọc cùng một payload lớn nhưng chỉ một số consumer cần sửa. Tuy nhiên, nếu consumer sửa thường xuyên, chi phí detach có thể lớn hơn việc tạo bản sao rõ ràng ngay từ đầu.

## 16. Kiểm thử semantics của từng chiến lược

Kiểm thử không chỉ xác minh giá trị cuối. Cần xác minh ai được phép nhìn thấy thay đổi và snapshot nào phải giữ nguyên.

### 16.1. Direct mutation

~~~python
data = [1, 2]
alias = data
data.append(3)

assert alias == [1, 2, 3]
assert alias is data
~~~

Test này xác nhận alias nhìn thấy thay đổi theo đúng semantics mutable.

### 16.2. Immutable update

~~~python
old_state = (1, 2, 3)
new_state = (1, 9, 3)

assert old_state == (1, 2, 3)
assert new_state == (1, 9, 3)
assert old_state is not new_state
~~~

Trong cấu trúc persistent thực tế, nên kiểm tra cả giá trị snapshot lẫn identity của subtree được chia sẻ.

### 16.3. COW

~~~python
source = CowArray([4, 5, 6])
forked = source.fork()

assert source._buffer is forked._buffer

forked.set(1, 50)

assert source.to_tuple() == (4, 5, 6)
assert forked.to_tuple() == (4, 50, 6)
assert source._buffer is not forked._buffer
~~~

Test xác nhận dữ liệu được chia sẻ trước write và tách sau write.

### 16.4. Test payload lồng

Tạo payload mutable trong buffer và xác minh rằng tuple ngoài không bảo vệ được object con. Nếu semantics yêu cầu snapshot sâu, hãy chuyển payload thành immutable hoặc copy sâu trước khi chia sẻ.

### 16.5. Test tải

Đo riêng:

- Thời gian fork/clone.
- Thời gian lần ghi đầu.
- Thời gian các lần ghi tiếp theo.
- Số byte copy.
- Peak memory khi giữ k snapshot.
- Thời gian thu hồi snapshot.
- p95/p99 latency khi nhiều reader cùng chạy.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng direct mutation nhưng nhiều caller tưởng có snapshot | Caller thấy dữ liệu đổi ngoài ý muốn | Quy định ownership hoặc tạo snapshot |
| Chọn immutable rồi copy toàn bộ ở mọi update | Allocation O(n) không cần thiết | Dùng structural sharing/path copying |
| Chọn COW khi mọi bản đều ghi ngay | Copy xảy ra gần như trên mọi fork | Cân nhắc direct mutation hoặc copy rõ ràng |
| Không xác định copy granularity | Lần ghi nhỏ vẫn copy buffer lớn | Chọn page/chunk/node phù hợp |
| Cho rằng COW tự làm thread-safe | Race ở detach/refcount/write | Dùng lock hoặc atomic protocol |
| Buffer ngoài immutable nhưng payload mutable | Snapshot bị thay đổi qua alias | Dùng deep immutability/ownership |
| Giữ mọi snapshot vô thời hạn | Memory tăng liên tục | Retention policy và reclamation |
| Đo throughput mà bỏ latency đuôi | Không thấy spike ở lần detach | Đo p95/p99 và first-write latency |
| Chỉ test giá trị cuối | Không phát hiện snapshot cũ bị sửa | Giữ và kiểm tra mọi phiên bản |
| Coi persistence là durability | Dữ liệu mất khi process crash | Serialize/log xuống storage bền vững |
| Dùng COW cho object có external resource | Handle bị chia sẻ sai semantics | Thiết kế ownership riêng cho resource |
| So sánh hai object chỉ bằng identity | Bỏ qua trường hợp giá trị bằng nhau nhưng object khác | Chọn equality hoặc identity theo mục tiêu |

## 18. Quy trình ra quyết định

Có thể dùng chuỗi câu hỏi sau:

~~~text
Có cần giữ trạng thái cũ?
       |
   +---+---+
   |       |
  Không    Có
   |       |
Direct mutation
           |
     Cấu trúc có thể immutable?
           |
       +---+---+
       |       |
      Có      Không / cần API mutable
       |       |
Persistent    Nhiều bản fork chủ yếu đọc?
sharing             |
                +---+---+
                |       |
               Có      Không
                |       |
               COW   Full copy hoặc
                     thiết kế lại ownership
~~~

Đây là bộ lọc ban đầu, không thay thế benchmark. Một cấu trúc có thể kết hợp chiến lược: immutable metadata, mutable buffer riêng cho mỗi worker, COW page ở storage và persistent root cho snapshot.

## 19. Mini project: chọn chiến lược cho bộ cấu hình nhiều phiên bản

**Bối cảnh:** Một dịch vụ có bộ cấu hình kích thước lớn. Hàng trăm worker đọc cấu hình; mỗi lần phát hành chỉ một số worker cần thử thay đổi nhỏ trước khi chính thức áp dụng.

### 19.1. Yêu cầu

- Worker đang chạy phải tiếp tục đọc snapshot ổn định.
- Có thể tạo nhánh thử nghiệm từ cùng một cấu hình.
- Thay đổi nhỏ không nên copy toàn bộ cấu hình nếu có thể chia sẻ an toàn.
- Worker chỉ đọc không phát sinh copy dữ liệu lớn.
- Payload được chia sẻ phải có semantics rõ ràng.
- Có thể thu hồi snapshot cũ khi không còn worker sử dụng.

### 19.2. Phương án

Thiết kế metadata/config tree bất biến bằng path copying. Các worker giữ root snapshot của phiên bản đang dùng. Với payload lớn ở dạng byte buffer cần API mutable, có thể dùng COW theo chunk. Các counter runtime riêng của từng worker có thể sửa trực tiếp vì không chia sẻ.

### 19.3. Bất biến

- Root đã publish không bị sửa.
- Worker giữ root nào thì đọc snapshot của root đó.
- Update cấu hình trả về root mới.
- Chunk COW chỉ detach trước khi ghi.
- Runtime counter thuộc riêng worker và không được nhầm là dữ liệu cấu hình dùng chung.
- Snapshot chỉ được thu hồi khi không còn worker giữ tham chiếu.

### 19.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi mô tả được lý do chọn từng chiến lược, xác định granularity, kiểm thử snapshot cũ, đo first-write latency và nêu chính sách thu hồi phiên bản.

## 20. Bài tập tự luyện và gợi ý

### Bài 1 — Direct mutation

Hai biến cùng trỏ tới một list. Một biến append phần tử. Biến còn lại nhìn thấy thay đổi không?

**Gợi ý:** Có.

### Bài 2 — Immutability

Muốn giữ nguyên tuple cũ sau update, nên làm gì?

**Gợi ý:** Tạo tuple mới thay vì sửa tuple cũ.

### Bài 3 — Persistence

Persistent structure cho phép điều gì sau một update?

**Gợi ý:** Truy cập lại phiên bản cũ.

### Bài 4 — COW

Khi nào COW thực hiện copy?

**Gợi ý:** Khi một bản đang chia sẻ chuẩn bị ghi.

### Bài 5 — Copy granularity

Một buffer 1 MB bị sửa một byte nhưng toàn bộ buffer được copy. Đây là ví dụ gì?

**Gợi ý:** Write amplification.

### Bài 6 — Full copy

Tạo snapshot độc lập của mảng n phần tử thường tốn bao nhiêu?

**Gợi ý:** O(n).

### Bài 7 — Path copying

Update một key trong cây có chiều cao h tạo bao nhiêu node mới?

**Gợi ý:** O(h).

### Bài 8 — COW và persistent

Điểm khác nhau về semantics phổ biến giữa COW và persistent structure là gì?

**Gợi ý:** COW thường giữ API mutable và detach khi ghi; persistent update trả về phiên bản mới.

### Bài 9 — Read-heavy

Nhiều snapshot được tạo nhưng ít snapshot bị ghi. Chiến lược nào đáng cân nhắc?

**Gợi ý:** COW hoặc immutable sharing.

### Bài 10 — Write-heavy

Mọi bản fork đều bị ghi ngay. COW toàn buffer có thể có nhược điểm gì?

**Gợi ý:** Hầu hết bản đều phải trả chi phí copy.

### Bài 11 — Shallow copy

Vì sao tuple chứa dictionary không tạo snapshot sâu?

**Gợi ý:** Dictionary bên trong vẫn mutable và được chia sẻ.

### Bài 12 — Concurrency

COW có tự động thread-safe không?

**Gợi ý:** Không; detach, refcount và write cần đồng bộ.

### Bài 13 — Latency

Vì sao phải đo first-write latency riêng?

**Gợi ý:** Lần ghi đầu có thể kích hoạt copy lớn.

### Bài 14 — Ownership

Khi nào có thể sửa trực tiếp an toàn?

**Gợi ý:** Khi ownership rõ và không có reader/snapshot cần trạng thái cũ.

### Bài 15 — Snapshot

Một reader cần thấy dữ liệu ổn định trong suốt thao tác. Chiến lược nào phù hợp?

**Gợi ý:** Immutable snapshot hoặc COW snapshot với publication đúng.

### Bài 16 — GC

Khi nào node của phiên bản cũ có thể được thu hồi?

**Gợi ý:** Khi không còn root hoặc reader nào tham chiếu tới nó.

### Bài 17 — COW theo page

Vì sao page-level COW có thể rẻ hơn whole-buffer COW khi chỉ sửa một vùng nhỏ?

**Gợi ý:** Chỉ copy page bị ghi.

### Bài 18 — Direct mutation và Undo

Muốn Undo khi dùng direct mutation, cần bổ sung gì?

**Gợi ý:** Command log, inverse operation hoặc snapshot trước đó.

### Bài 19 — Kiểm thử

Ngoài kiểm tra giá trị mới, cần kiểm tra gì với persistent version?

**Gợi ý:** Phiên bản cũ vẫn giữ nguyên và subtree không đổi được chia sẻ.

### Bài 20 — Chọn chiến lược

Một worker sở hữu riêng buffer tạm, ghi liên tục và không cần snapshot. Chọn cách nào?

**Gợi ý:** Direct mutation thường phù hợp.

## 21. Checklist và tổng kết

Trước khi chọn chiến lược cập nhật, hãy kiểm:

1. **Semantics:** có cần giữ phiên bản cũ?
2. **Ownership:** ai được phép sửa dữ liệu?
3. **Read/write ratio:** workload thiên về đọc hay ghi?
4. **Snapshots:** có bao nhiêu bản cùng sống?
5. **Copy granularity:** copy object, page, chunk hay path?
6. **Payload:** dữ liệu lồng có immutable không?
7. **Aliasing:** có tham chiếu mutable dùng chung ngoài ý muốn?
8. **Concurrency:** detach, publish và write có đồng bộ?
9. **Allocation:** số node/buffer mới mỗi update?
10. **Write amplification:** lượng copy so với lượng dữ liệu logic đổi?
11. **Read amplification:** indirection có ảnh hưởng cache locality?
12. **Latency:** đã đo first-write và p95/p99?
13. **History:** có Undo/Redo hoặc retention policy?
14. **Reclamation:** snapshot cũ được thu hồi khi nào?
15. **Durability:** có cần serialize/log bền vững?
16. **Testing:** đã xác minh snapshot cũ và semantics alias?

### Những điểm cần nhớ

- Direct mutation sửa object hiện tại, thường rẻ nhưng mọi alias đều thấy thay đổi.
- Immutability giữ object cũ và tạo giá trị mới; persistent structures có thể chia sẻ node không đổi.
- Copy-on-write chia sẻ dữ liệu cho tới lần ghi, rồi detach vùng bị ghi.
- COW toàn buffer vẫn có thể copy O(n); copy granularity quyết định write amplification.
- Path copying trên cây có chiều cao h thường tạo O(h) node mới.
- COW không tự động thread-safe và không tự bảo đảm payload lồng immutable.
- Nhiều snapshot giúp đọc ổn định nhưng giữ node/page cũ sống lâu hơn.
- Full copy, persistent sharing và COW có thể được kết hợp trong cùng hệ thống.
- Chọn theo semantics, workload, memory, latency và ownership; đo trước khi tối ưu.

**Kết luận:** Sửa trực tiếp phù hợp khi chỉ có một trạng thái hiện hành và ownership rõ. Bất biến phù hợp khi cần giữ snapshot, tạo nhánh lịch sử hoặc chia sẻ dữ liệu an toàn; structural sharing giúp tránh sao chép những phần không đổi. Copy-on-write phù hợp khi nhiều bản sao chủ yếu được đọc và chỉ một số bản thực sự ghi, nhưng chi phí lần ghi đầu phụ thuộc vào đơn vị copy. Lựa chọn tốt cần dựa trên tỷ lệ đọc/ghi, số phiên bản, copy granularity, tính bất biến của payload, concurrency và latency đo được.
