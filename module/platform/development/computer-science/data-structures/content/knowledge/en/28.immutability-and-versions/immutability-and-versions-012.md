# Phân biệt lưu phiên bản với ghi bền dữ liệu xuống thiết bị lưu trữ

Trong cấu trúc dữ liệu, **lưu phiên bản** thường có nghĩa là sau một lần cập nhật, ta vẫn có thể truy cập trạng thái cũ và trạng thái mới. Một persistent data structure đạt điều này bằng cách tạo phiên bản mới, thường dùng tính bất biến và structural sharing để chia sẻ các phần không đổi. **Ghi bền dữ liệu xuống thiết bị lưu trữ** lại là bảo đảm dữ liệu đã được ghi qua các lớp đệm và có thể phục hồi sau khi tiến trình dừng, hệ điều hành gặp sự cố hoặc mất điện theo mức bảo đảm của hệ thống lưu trữ. Hai khái niệm có liên quan nhưng không thay thế cho nhau: giữ được nhiều phiên bản trong RAM không có nghĩa các phiên bản đó đã được ghi bền xuống SSD hoặc đĩa.

Bài thuộc chương **Bất biến và phiên bản** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời phân tích bất biến, thao tác và độ phức tạp thời gian/bộ nhớ. Bài này làm rõ hai nghĩa thường bị gọi chung là “persistence”: khả năng giữ các phiên bản logic của cấu trúc dữ liệu và tính bền vững của dữ liệu trên thiết bị lưu trữ. Ta sẽ đi từ immutable values, structural sharing và MVCC đến buffer, flush, fsync, atomic replace, write-ahead log và phục hồi sau crash, kèm ví dụ Python để thấy ranh giới giữa hai lớp.

## 1. Hai câu hỏi khác nhau: còn phiên bản cũ không, và dữ liệu có sống sót sau crash không?

Hãy xét một ứng dụng chỉnh sửa tài liệu. Người dùng thay đổi nội dung từ phiên bản V1 thành V2.

Có hai câu hỏi:

1. **Versioning:** Sau khi tạo V2, ứng dụng có thể mở lại V1 không? Có thể tạo nhánh mới từ V1 không?
2. **Durability:** Nếu ứng dụng báo đã lưu V2 rồi máy bị mất điện ngay sau đó, V2 có còn sau khi khởi động lại không?

Câu hỏi thứ nhất thuộc thiết kế dữ liệu và quản lý phiên bản. Câu hỏi thứ hai thuộc hệ thống lưu trữ, thứ tự ghi, bộ đệm và cơ chế phục hồi.

Một ứng dụng có thể giữ V1 và V2 trong RAM rất tốt nhưng mất cả hai khi tiến trình bị kết thúc. Ngược lại, một ứng dụng có thể ghi đè một file duy nhất xuống đĩa rất bền nhưng không giữ lịch sử để quay lại V1.

| Khả năng | Lưu phiên bản | Ghi bền xuống storage |
| --- | --- | --- |
| Giữ trạng thái cũ sau cập nhật | Có | Không tự cung cấp |
| Đọc trạng thái mới nhất | Có | Có nếu đã ghi và phục hồi đúng |
| Tạo nhánh từ phiên bản cũ | Có thể | Không tự cung cấp |
| Sống sót sau process crash | Chỉ nếu phiên bản đã được lưu ở nơi còn tồn tại | Mục tiêu chính |
| Sống sót sau mất điện | Không được bảo đảm chỉ bằng RAM | Phụ thuộc giao thức và storage stack |
| Chi phí chính | Bộ nhớ cho node/metadata phiên bản | I/O, flush, log, đồng bộ và phục hồi |

## 2. “Persistent” có hai nghĩa trong kỹ thuật

Trong lý thuyết cấu trúc dữ liệu, **persistent data structure** là cấu trúc mà các phiên bản trước vẫn có thể được truy cập sau cập nhật. Từ “persistent” ở đây nói về thời gian sống của các phiên bản logic.

Trong hệ thống lưu trữ, **durability** là thuộc tính dữ liệu đã được xác nhận ghi vẫn tồn tại sau sự cố nằm trong phạm vi bảo đảm. Từ “durable” nói về việc dữ liệu đã vượt qua các lớp lưu trữ tạm thời và được ghi theo giao thức phù hợp.

Không nên suy ra durability từ tên “persistent data structure”. Một cây bất biến có thể giữ mười phiên bản trong RAM; nếu không serialize và ghi bền, cả mười phiên bản có thể biến mất khi tiến trình kết thúc.

Cũng không nên suy ra versioning từ durability. Một file được fsync thành công có thể bền, nhưng nếu lần lưu tiếp theo ghi đè file cũ thì lịch sử trước đó không còn để truy cập.

## 3. Bất biến (immutability) là nền tảng thuận tiện để tạo phiên bản

Một đối tượng bất biến không bị thay đổi sau khi tạo. Muốn cập nhật, ta tạo đối tượng mới biểu diễn trạng thái sau cập nhật.

Ví dụ với một stack:

- V0 là stack rỗng.
- Push A tạo V1.
- Push B trên V1 tạo V2.
- Pop trên V2 tạo V3.

V0, V1 và V2 vẫn có thể được đọc vì các thao tác không sửa node cũ. Một biến tham chiếu có thể được đổi sang root mới, nhưng các root phiên bản trước vẫn tồn tại nếu còn tham chiếu.

Bất biến giúp:
- Đọc một phiên bản mà không lo luồng khác sửa nội dung dưới chân.
- Chia sẻ node giữa nhiều phiên bản.
- Tạo snapshot nhất quán.
- So sánh hoặc quay lại trạng thái trước.
- Giảm nhu cầu khóa khi các node thực sự chỉ đọc.

Bất biến không tự động làm dữ liệu bền. Nó chỉ kiểm soát cách trạng thái logic được thay đổi trong bộ nhớ.

## 4. Ephemeral và persistent data structures

Một cấu trúc **ephemeral** chỉ giữ trạng thái hiện tại. Cập nhật sửa cấu trúc tại chỗ hoặc thay thế trạng thái cũ, nên phiên bản trước không còn truy cập trực tiếp được.

Một cấu trúc **persistent** giữ các phiên bản trước sau cập nhật. Thay vì sửa node đang được dùng bởi phiên bản cũ, thao tác tạo node mới và trả về root mới.

Ví dụ:

~~~text
Ephemeral:
V0 --update--> V1
V0 bị ghi đè, chỉ còn V1

Persistent:
V0 --update--> V1
 |              |
 +-- vẫn đọc    +-- trạng thái mới
~~~

Persistent không nhất thiết nghĩa là mọi phiên bản được lưu mãi mãi. Một phiên bản chỉ còn tồn tại khi hệ thống còn giữ root hoặc một đường tham chiếu tới các node của nó. Garbage collector hoặc cơ chế reference counting có thể thu hồi node không còn được phiên bản nào sử dụng.

## 5. Partial, full và confluent persistence

Có nhiều mức khả năng tạo phiên bản:

- **Partial persistence:** có thể đọc mọi phiên bản cũ, nhưng chỉ cập nhật phiên bản mới nhất.
- **Full persistence:** có thể cập nhật từ bất kỳ phiên bản nào, tạo ra nhiều nhánh lịch sử.
- **Confluent persistence:** ngoài việc tạo nhánh, cấu trúc còn hỗ trợ kết hợp hai phiên bản thành một phiên bản mới theo quy tắc được định nghĩa.

Ví dụ full persistence:

~~~text
             V0
            /  \
         V1      V2
          |       |
         V3      V4
~~~

V3 được tạo từ V1, còn V4 được tạo từ V2. Hai nhánh cùng chia sẻ tổ tiên V0 nhưng có thay đổi riêng.

Confluent persistence khó hơn vì cần định nghĩa chính xác cách hợp nhất hai trạng thái. Không phải mọi cấu trúc dữ liệu đều có phép merge tự nhiên; với một map, chẳng hạn, phải quy định xung đột khi hai nhánh thay đổi cùng một khóa.

Các thuật ngữ này mô tả cách truy cập và cập nhật phiên bản, không mô tả dữ liệu có được ghi xuống thiết bị lưu trữ hay không.

## 6. Structural sharing: chia sẻ phần không đổi

Nếu mỗi lần cập nhật sao chép toàn bộ cấu trúc, một phiên bản mới có thể tốn O(n) thời gian và bộ nhớ. **Structural sharing** tạo mới chỉ phần đường đi bị ảnh hưởng và dùng lại các node không đổi.

Ví dụ persistent linked list:

~~~text
V1: A -> B -> C -> nil
V2: X -> A -> B -> C -> nil

V1 và V2 dùng chung các node A, B, C.
V2 chỉ cần tạo node X mới.
~~~

Với persistent binary search tree, khi thay đổi một khóa, ta tạo lại các node trên đường từ root đến vị trí khóa. Các cây con ở nhánh không đi qua vẫn được chia sẻ.

Nếu cây cân bằng có chiều cao O(log n), một cập nhật có thể tạo O(log n) node mới thay vì sao chép O(n) node. Chi phí chính xác phụ thuộc cấu trúc, thuật toán cân bằng và số node phải tái tạo.

Structural sharing giảm chi phí lưu phiên bản, nhưng nó không ghi node mới xuống storage. Nếu muốn phục hồi sau crash, cần serialize hoặc ghi log các thay đổi cùng root/version metadata theo một giao thức bền.

## 7. Ví dụ persistent stack bằng Python

Node của stack được khai báo frozen. Thao tác push tạo node mới trỏ tới node đầu cũ; pop trả giá trị và stack mới mà không sửa stack cũ.

~~~python
from dataclasses import dataclass
from typing import Generic, Optional, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class Node(Generic[T]):
    value: T
    next: Optional["Node[T]"] = None


@dataclass(frozen=True)
class PersistentStack(Generic[T]):
    head: Optional[Node[T]] = None

    def push(self, value: T) -> "PersistentStack[T]":
        return PersistentStack(Node(value, self.head))

    def pop(self):
        if self.head is None:
            raise IndexError("pop from empty stack")
        return self.head.value, PersistentStack(self.head.next)

    def is_empty(self) -> bool:
        return self.head is None


v0 = PersistentStack[int]()
v1 = v0.push(10)
v2 = v1.push(20)
value, v3 = v2.pop()

assert value == 20
assert v0.is_empty()
assert v1.head.value == 10
assert v2.head.value == 20
assert v3.head.value == 10
~~~

V1 và V2 chia sẻ phần đuôi chứa node 10. Pop tạo root mới trỏ tới node 10; V2 vẫn giữ node 20 ở đầu. Đây là versioning trong bộ nhớ, chưa có thao tác nào ghi V0–V3 xuống file.

## 8. Persistent tree và cập nhật theo đường đi

Với cây tìm kiếm bất biến, insert một khóa chỉ cần tạo lại các node trên đường tìm kiếm. Các cây con không đổi được chia sẻ.

~~~text
Trước khi chèn 7:

          10
         /  \
        5    15
       / \
      2   8

Sau khi chèn 7:

          10                 10'
         /  \               /   \
        5    15             5'    15
       / \                 / \
      2   8               2   8'
                         /
                        7

Các node trên đường tìm kiếm được tạo mới.
Nhánh 15 không thay đổi nên được chia sẻ.
~~~

Trong cây cân bằng, chiều cao thường O(log n), vì vậy path copying tạo O(log n) node cho một cập nhật. Nếu cây không cân bằng và có chiều cao O(n), cập nhật có thể tạo O(n) node.

Cấu trúc persistent tree thường dùng root làm định danh phiên bản. Giữ lại root cũ là giữ lại khả năng truy cập trạng thái cũ.

## 9. Version root, snapshot và vòng đời phiên bản

Một phiên bản thường được đại diện bởi một root pointer hoặc một ID trỏ tới root:

~~~text
versions:
  v100 -> root_A
  v101 -> root_B
  v102 -> root_C

root_B và root_C có thể chia sẻ nhiều node.
~~~

Metadata phiên bản có thể gồm:
- ID hoặc số thứ tự phiên bản.
- Parent version.
- Root pointer hoặc root object.
- Thời điểm tạo.
- Người tạo hoặc transaction tạo phiên bản.
- Mô tả thay đổi.
- Trạng thái đã commit hay chỉ là phiên bản tạm.

Khi xóa metadata của một phiên bản, node chỉ được thu hồi nếu không còn root nào khác tham chiếu tới chúng. Reference counting hoặc tracing garbage collection có thể xử lý việc này trong bộ nhớ.

Snapshot trong RAM là một mốc logic. Để snapshot có thể phục hồi sau crash, cần lưu nội dung và metadata snapshot xuống storage theo thứ tự đảm bảo tính nhất quán.

## 10. MVCC: nhiều phiên bản trong cơ sở dữ liệu

**Multi-Version Concurrency Control (MVCC)** cho phép nhiều transaction đọc các phiên bản dữ liệu phù hợp với snapshot của chúng trong khi transaction khác cập nhật.

Một bản ghi có thể có nhiều version:

~~~text
key = account:7

v1: balance = 100, visible from timestamp 10
v2: balance = 130, visible from timestamp 25
v3: balance = 90,  visible from timestamp 40
~~~

Transaction có snapshot timestamp 30 có thể đọc v2, trong khi transaction bắt đầu sau timestamp 40 đọc v3. Việc cập nhật tạo version mới hoặc metadata mới, còn version cũ được giữ cho reader chưa hoàn thành.

MVCC giải quyết cô lập và khả năng đọc snapshot; nó không tự bảo đảm version mới đã được ghi bền. Database còn cần write-ahead log, commit protocol và cấu hình durability để phục hồi các transaction đã xác nhận.

Một database có thể giữ nhiều version logic trong buffer pool hoặc page cache. Nếu mất điện trước khi log/commit record được ghi bền, transaction chưa được bảo đảm durable dù reader từng nhìn thấy dữ liệu trong bộ nhớ.

## 11. RAM, page cache và thiết bị lưu trữ

Một lần gọi hàm ghi file không nhất thiết đưa dữ liệu thẳng xuống thiết bị lưu trữ. Đường đi thường có nhiều lớp:

~~~text
Ứng dụng
   |
   v
Buffer của thư viện/runtime
   |
   v
System call / kernel
   |
   v
Page cache của hệ điều hành
   |
   v
Driver / controller / thiết bị
   |
   v
SSD hoặc HDD
~~~

Mỗi lớp có thể giữ dữ liệu tạm. Một thao tác write thành công thường chỉ xác nhận dữ liệu đã được nhận ở một lớp nào đó, không nhất thiết đã nằm trên media ổn định.

Khi process crash, buffer riêng của process có thể mất. Khi kernel crash hoặc mất điện, dữ liệu chỉ ở page cache có thể mất. Để có durability, ứng dụng hoặc database phải dùng giao thức đồng bộ phù hợp với hệ điều hành, filesystem, controller và thiết bị.

## 12. write, flush, fsync và close không có cùng ý nghĩa

Các thao tác thường gặp:

- **write:** yêu cầu hệ điều hành nhận dữ liệu; dữ liệu có thể còn trong cache.
- **flush ở thư viện:** đẩy buffer của runtime xuống kernel; không đồng nghĩa đã ghi bền lên thiết bị.
- **fsync:** yêu cầu hệ điều hành đồng bộ dữ liệu và metadata cần thiết của file tới storage theo hợp đồng của nền tảng.
- **fdatasync:** trên hệ thống hỗ trợ, ưu tiên đồng bộ dữ liệu và metadata cần thiết để đọc lại dữ liệu.
- **close:** đóng file descriptor; không nên xem close đơn thuần là bảo đảm durability.

Ngay cả khi fsync trả thành công, bảo đảm cuối cùng còn phụ thuộc filesystem, mount option, thiết bị, controller và việc phần cứng có thực hiện đúng lệnh flush hay không. Một số thiết bị có write cache cần nguồn điện dự phòng hoặc firmware tuân thủ flush để bảo vệ dữ liệu.

Vì vậy, phải đọc tài liệu của nền tảng và storage stack nếu ứng dụng cần bảo đảm chống mất điện nghiêm ngặt. Không nên dùng “đã gọi write” hoặc “đã close file” làm bằng chứng dữ liệu đã bền.

## 13. Atomicity khác durability

Hai khái niệm này thường bị trộn:

- **Atomicity:** một thao tác được quan sát như xảy ra toàn bộ hoặc không xảy ra; tránh trạng thái ghi dở dang.
- **Durability:** sau khi thao tác đã được xác nhận commit, kết quả vẫn còn sau sự cố trong phạm vi bảo đảm.

Một file có thể được thay thế nguyên tử nhưng rename chưa được đồng bộ xuống thư mục nên tên file mới chưa chắc sống sót sau mất điện trên mọi filesystem. Ngược lại, ghi bền từng phần không tự đảm bảo một cập nhật nhiều file là atomic.

Trong database:
- Atomicity thuộc tính ACID đảm bảo transaction không để lại nửa chừng.
- Durability thuộc tính ACID đảm bảo transaction đã commit được phục hồi sau crash theo cấu hình cam kết.

Một giao thức cần cả hai nếu muốn cập nhật nhất quán và bền.

## 14. Ghi file an toàn bằng file tạm và atomic replace

Một mẫu thường dùng để thay file cấu hình hoặc snapshot là:

1. Tạo file tạm trong cùng filesystem với file đích.
2. Ghi toàn bộ nội dung vào file tạm.
3. Flush buffer của Python.
4. Gọi fsync trên file tạm.
5. Đóng file.
6. Dùng atomic replace/rename để đổi tên file tạm thành file đích.
7. Trên POSIX, fsync thư mục cha để đồng bộ thay đổi directory entry nếu cần bảo đảm rename sau crash.

~~~python
import os
import tempfile
from pathlib import Path


def durable_replace(path: str, content: bytes) -> None:
    target = Path(path)
    parent = target.parent
    temp_name = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=parent,
            prefix=target.name + ".",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_name = temp_file.name
            temp_file.write(content)
            temp_file.flush()
            os.fsync(temp_file.fileno())

        # Cùng filesystem giúp replace/rename có thể atomic theo nền tảng.
        os.replace(temp_name, target)
        temp_name = None

        # POSIX: đồng bộ directory entry sau rename.
        # Trên Windows, cách mở/fsync directory khác và không portable.
        if os.name == "posix":
            directory_fd = os.open(parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)

    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass
~~~

Đây là mẫu minh họa, không phải một API portable bảo đảm giống nhau trên mọi hệ điều hành và filesystem. Atomic replace thường yêu cầu file tạm cùng filesystem; quyền truy cập, metadata, symlink, antivirus và semantics rename có thể khác giữa nền tảng. Ứng dụng cần xác định rõ mục tiêu crash consistency và kiểm tra hành vi trên môi trường triển khai.

## 15. Write-ahead log: ghi log trước khi xác nhận transaction

Database thường dùng **Write-Ahead Logging (WAL)** để tách thời điểm commit khỏi thời điểm ghi các data page cuối cùng.

Một trình tự khái quát:

~~~text
1. Tạo log record mô tả thay đổi
2. Append log record vào WAL
3. Ghi commit record
4. Flush và fsync WAL theo chính sách durability
5. Xác nhận commit cho client
6. Ghi data page xuống vị trí chính thức sau đó
7. Checkpoint để rút ngắn recovery
~~~

Quy tắc write-ahead yêu cầu log mô tả thay đổi phải được ghi bền trước khi data page tương ứng được ghi xuống vị trí chính thức. Nếu crash sau khi commit log đã bền nhưng data page chưa được ghi, database có thể replay log để dựng lại trạng thái.

Nếu database xác nhận commit trước khi commit record được ghi bền, mất điện có thể làm transaction đã báo thành công biến mất. Một số database cho phép asynchronous commit để giảm latency; khi đó mức bảo đảm durability yếu hơn và cần hiểu rõ cấu hình.

Group commit cho phép gom nhiều transaction vào một lần fsync, giảm số lần đồng bộ nhưng vẫn phải đảm bảo commit record của từng transaction được ghi bền trước khi xác nhận theo chính sách synchronous commit.

## 16. Snapshot, checkpoint và phục hồi sau crash

Một database hoặc hệ thống versioning có thể kết hợp snapshot với log:

- Snapshot ghi trạng thái tại một mốc.
- WAL lưu các thay đổi sau mốc snapshot.
- Checkpoint xác nhận các data page đã được ghi theo một mốc log nhất định.
- Recovery tải snapshot/page đã bền rồi replay các log record cần thiết.

~~~text
Snapshot S100
    |
    +-- WAL: T101 -- T102 -- T103 -- T104
                         |
                         +-- crash
                              |
                              v
                  Load S100, replay log bền
                  tới transaction đã commit
~~~

Để phục hồi đúng, snapshot phải nhất quán với vị trí log mà nó ghi nhận. Nếu snapshot metadata nói đã chứa T103 nhưng snapshot thực tế chưa có dữ liệu đó, hoặc log T103 bị xóa quá sớm, recovery có thể mất dữ liệu.

Hệ thống thường ghi snapshot vào file tạm, đồng bộ file, atomic replace, đồng bộ thư mục, rồi chỉ sau đó mới cập nhật metadata checkpoint và thu hồi log cũ theo giao thức an toàn.

## 17. Kết hợp persistent data structure với durable storage

Một ứng dụng có thể dùng persistent tree trong RAM để tạo phiên bản nhanh, rồi ghi các phiên bản xuống storage:

~~~text
Persistent tree trong RAM
    |
    +-- root V10
    +-- root V11 (chia sẻ node với V10)
    +-- root V12 (chia sẻ node với V11)
             |
             v
Serialize snapshot hoặc append version log
             |
             v
Flush / fsync / commit protocol
             |
             v
Durable storage
~~~

Cần quyết định thời điểm phiên bản được xem là:

- **Created:** root mới đã được tạo trong bộ nhớ.
- **Published:** reader trong tiến trình có thể nhìn thấy root mới.
- **Committed:** giao thức transaction đã chấp nhận phiên bản.
- **Durable:** dữ liệu cần thiết để phục hồi phiên bản đã được ghi bền theo cam kết.

Các mốc này có thể trùng nhau trong một thiết kế đơn giản, nhưng không nên coi chúng mặc nhiên là một. Ví dụ, ứng dụng có thể publish root mới cho reader trước khi fsync; nếu crash trước fsync, reader đã từng thấy phiên bản nhưng phiên bản không được bảo đảm phục hồi.

Một thiết kế cần durability nghiêm ngặt thường ghi log hoặc snapshot bền trước khi trả lời “đã lưu thành công” cho caller.

## 18. Bảng phân biệt bảo đảm

| Cơ chế | Giữ phiên bản logic cũ | Chia sẻ node | Sống sót sau process crash | Sống sót sau mất điện |
| --- | --- | --- | --- | --- |
| Mutable object | Không tự động | Không áp dụng | Không nếu chỉ ở RAM | Không |
| Immutable object | Giá trị không đổi, nhưng cần giữ tham chiếu | Có thể | Không nếu chỉ ở RAM | Không |
| Persistent data structure | Có khi còn giữ root | Thường có | Không tự động | Không tự động |
| Snapshot trong RAM | Có trong tiến trình | Có thể | Không tự động | Không |
| File write chưa fsync | Không nhất thiết có lịch sử | Không áp dụng | Thường qua process crash nếu kernel còn sống, tùy buffer | Không được bảo đảm |
| File snapshot đã đồng bộ đúng | Chỉ có các snapshot đã lưu | Không áp dụng | Có theo semantics storage | Có theo phạm vi bảo đảm storage |
| Database transaction commit synchronous | Tùy database có version history hay không | Không bắt buộc | Có | Có theo durability contract |
| WAL + checkpoint | Có thể phục hồi trạng thái đã commit | Không bắt buộc | Có | Có theo giao thức và storage contract |

Không có một hàng nào thay thế mọi hàng khác. Persistent data structure giải quyết quản lý phiên bản trong bộ nhớ; WAL, fsync và snapshot giải quyết khả năng phục hồi.

## 19. Lỗi thường gặp và cách kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nghĩ persistent data structure đồng nghĩa dữ liệu đã bền | Mất mọi phiên bản khi process/máy dừng | Serialize và dùng giao thức storage durability |
| Nghĩ immutable object tự được lưu vĩnh viễn | Node không còn root có thể bị GC | Quản lý root/version retention |
| Gọi write rồi báo đã lưu bền | Dữ liệu có thể mới ở page cache | Flush và fsync theo hợp đồng nền tảng |
| Coi flush của Python là fsync | Nhầm buffer runtime với storage | Flush file object rồi fsync file descriptor |
| Coi close là durability | Dữ liệu có thể chưa xuống thiết bị | Dùng sync primitive phù hợp |
| Coi rename atomic là durable | Directory entry có thể chưa bền sau crash | Đồng bộ file và thư mục theo nền tảng |
| Ghi data page trước WAL bền | Recovery không đủ thông tin dựng lại | Tuân thủ write-ahead rule |
| Xác nhận commit trước khi log bền | Transaction có thể biến mất sau crash | Đồng bộ commit record trước ACK khi cần synchronous durability |
| Xóa WAL trước khi snapshot/checkpoint bền | Không thể replay để phục hồi | Chỉ thu hồi log sau checkpoint an toàn |
| Nhầm atomicity với durability | Cập nhật có thể nguyên tử nhưng mất sau mất điện | Thiết kế cả transaction atomicity và durable commit |
| Không kiểm tra crash ở mọi điểm ghi | Lỗi chỉ xuất hiện trong tình huống hiếm | Fault-injection và recovery tests |

Các bài kiểm tra nên mô phỏng process termination, kernel/power-loss nếu môi trường cho phép, crash giữa các bước ghi, file bị cắt ngắn, log record dở dang và snapshot chưa hoàn tất. Chỉ test rằng “đọc lại được ngay sau write” chưa đủ để chứng minh durability.

## 20. Quy trình lựa chọn và câu hỏi tự kiểm tra

Khi thiết kế hệ thống cần phiên bản và lưu bền, hãy đi theo các bước:

1. **Xác định yêu cầu versioning:** có cần đọc phiên bản cũ, tạo nhánh hay merge hai nhánh không?
2. **Chọn mô hình cập nhật:** mutable, immutable, partial persistence hay full persistence?
3. **Chọn cấu trúc:** persistent list/tree/map phù hợp với thao tác và độ phức tạp mong muốn.
4. **Tận dụng structural sharing:** chỉ tạo node mới ở phần thay đổi; giữ root cho từng phiên bản cần truy cập.
5. **Đặt chính sách retention:** xác định khi nào root cũ được giữ, xóa hoặc thu hồi node.
6. **Xác định durability contract:** dữ liệu cần sống sót sau process crash, OS crash hay mất điện?
7. **Thiết kế write protocol:** file snapshot, atomic replace, WAL hoặc database transaction.
8. **Xác định thời điểm ACK:** chỉ báo durable sau khi các bước đồng bộ cần thiết hoàn tất.
9. **Thiết kế recovery:** snapshot, log replay, checksum, commit marker và checkpoint.
10. **Kiểm thử lỗi:** dừng tiến trình ở từng ranh giới ghi và xác nhận trạng thái phục hồi.

### Câu hỏi tự kiểm tra

1. Persistent data structure có nghĩa gì trong lý thuyết cấu trúc dữ liệu?
2. Durability khác versioning ở điểm nào?
3. Vì sao immutable object chưa chắc còn tồn tại nếu không có root tham chiếu?
4. Structural sharing giúp giảm chi phí tạo phiên bản như thế nào?
5. Partial persistence khác full persistence ra sao?
6. Confluent persistence cần giải quyết thêm vấn đề gì?
7. Vì sao một persistent stack trong RAM không tự sống sót sau mất điện?
8. MVCC giữ nhiều version để phục vụ mục đích nào?
9. write, flush, fsync và close khác nhau thế nào?
10. Atomicity khác durability ra sao?
11. Vì sao atomic rename chưa chắc đủ để bảo đảm file mới sống sót sau power loss?
12. Write-ahead log yêu cầu thứ tự ghi nào?
13. Vì sao commit record cần bền trước khi database xác nhận synchronous commit?
14. Snapshot và WAL phối hợp thế nào trong recovery?
15. Làm thế nào kết hợp persistent tree với durable storage mà không nhầm thời điểm created, published, committed và durable?

**Ghi nhớ:** Lưu phiên bản là giữ các trạng thái logic cũ để có thể đọc hoặc tạo nhánh mới; persistent data structures thường dùng immutability và structural sharing để làm việc đó hiệu quả. Ghi bền là bảo đảm dữ liệu đã được xác nhận có thể phục hồi sau sự cố theo storage contract; nó cần giao thức như flush/fsync, atomic replace, WAL và checkpoint. Một phiên bản trong RAM chưa chắc durable, còn một file durable chưa chắc giữ lịch sử phiên bản. Hãy thiết kế và kiểm thử hai bảo đảm này riêng biệt, rồi xác định rõ thời điểm phiên bản được tạo, công bố, commit và ghi bền.

