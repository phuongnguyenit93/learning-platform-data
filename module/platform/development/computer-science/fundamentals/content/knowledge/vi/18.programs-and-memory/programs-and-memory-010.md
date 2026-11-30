# Quản lý tệp, socket, khóa và thu dọn tài nguyên có giới hạn

Một chương trình có thể còn nhiều RAM nhưng vẫn dừng hoạt động vì **mở quá nhiều tệp**, **không đóng kết nối socket**, **giữ khóa quá lâu** hoặc **không trả kết nối về pool**. Các sự cố này có điểm chung: chương trình đã chiếm một **tài nguyên có giới hạn** nhưng chưa giải phóng đúng thời điểm.

Ví dụ một nền tảng học tập mỗi lần sinh báo cáo đều mở tệp CSV. Nếu một nhánh lỗi quên đóng tệp, mỗi yêu cầu có thể giữ thêm một file handle. Sau nhiều yêu cầu, tiến trình chạm giới hạn handle/file descriptor của hệ điều hành. Một dịch vụ mạng khác có thể chấp nhận kết nối TCP nhưng không đóng socket khi khách ngắt giữa chừng. Một luồng có thể giữ mutex khi gọi API chậm, khiến các yêu cầu khác chờ hoặc dẫn tới deadlock.

Quản lý tài nguyên liên kết **mô hình trạng thái**, **tính đúng chương trình**, **hệ điều hành**, **mạng**, **cơ sở dữ liệu**, **lập trình đồng thời** và **thiết kế lỗi an toàn**. Trong chương **Chương trình và bộ nhớ** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, ta xây dựng mô hình vòng đời và các mẫu code giúp bảo đảm thu dọn khi chương trình gặp ngoại lệ, timeout, hủy tác vụ hoặc tranh chấp đồng thời.

**Nguyên tắc:** Mỗi lần chiếm tài nguyên phải có **chủ sở hữu**, **phạm vi sử dụng** và **đường giải phóng** rõ ràng. Không được xem “hàm sẽ kết thúc bình thường” là lý do đủ để bỏ qua cleanup.

## 1. Tài nguyên có giới hạn là gì?

**Tài nguyên (resource)** là thứ chương trình cần chiếm hoặc quản lý để làm việc. Một số tài nguyên là đối tượng logic của runtime; nhiều tài nguyên được cấp bởi hệ điều hành hoặc hệ thống bên ngoài.

| Tài nguyên | Hành động chiếm | Hành động khi dùng xong | Rủi ro khi quên |
| --- | --- | --- | --- |
| Tệp/file descriptor | open tệp | close; kiểm tra flush/sync theo mục tiêu | Cạn handle, lỗi ghi đệm |
| Socket TCP/UDP | socket/connect/accept | close; kết thúc giao thức nếu cần | Cạn descriptor, giữ kết nối |
| Mutex/lock | acquire | release đúng giao thức | Chờ vô hạn, deadlock |
| Semaphore permit | acquire một suất | release suất đã giữ | Cạn khả năng nhận việc |
| Kết nối DB trong pool | borrow connection | Trả đúng pool | Cạn pool, request treo |
| Transaction | BEGIN | COMMIT/ROLLBACK | Khóa tồn đọng, trạng thái không rõ |
| Luồng/tác vụ/tiến trình | start/spawn | join/await/cancel/terminate theo hợp đồng | CPU/RAM/handle bị giữ |
| Bộ nhớ quản lý thủ công | malloc/new/mmap | free/delete/munmap tương ứng | Rò rỉ hoặc lỗi truy cập bộ nhớ |
| Subscription/listener | Đăng ký callback | unsubscribe/remove listener | Xử lý lặp, giữ tham chiếu |
| Tệp tạm | Tạo artifact trung gian | Xóa hoặc bàn giao | Chiếm đĩa, rò rỉ thông tin |

**Không phải mọi tài nguyên có cách giải phóng giống nhau.** Đóng socket là kết thúc quyền dùng handle ở tiến trình, không bảo đảm mọi trạng thái TCP trên mạng biến mất ngay. Release lock không phải commit transaction. Đóng file không mặc nhiên nghĩa dữ liệu bền vững qua mất điện.

### 1.1. Bộ nhớ heap và tài nguyên hệ điều hành khác nhau

Trong môi trường có **garbage collector (GC)**, runtime có thể tự thu hồi bộ nhớ của object không còn tham chiếu. Nhưng việc thu hồi object không đảm bảo file/socket được đóng **kịp thời**, hoặc transaction đã được commit theo ý nghiệp vụ.

Thời điểm GC chạy trong nhiều runtime **không tất định**. Object bọc socket có thể tồn tại lâu sau khi code đã ngừng sử dụng; finalizer có thể không chạy trước khi tiến trình chấm dứt bất thường.

**Phân biệt:**
- Thu hồi **bộ nhớ của đối tượng**.
- Giải phóng **quyền sở hữu tài nguyên bên ngoài**.
- Hoàn thành **tác dụng phụ có cam kết**, ví dụ flush, commit, gửi thông điệp.

Ba việc liên quan nhưng **không tương đương**.

### 1.2. Các giới hạn là đa chiều

Một dịch vụ có thể đủ RAM nhưng không mở được descriptor; hoặc đủ descriptor nhưng hết kết nối pool DB; hoặc có socket nhưng thiếu băng thông, CPU hoặc khả năng nhận request.

Mô hình một loại tài nguyên:

\[
0\le U(t)\le C,
\]

với \(U(t)\) là số tài nguyên đang chiếm tại thời điểm t và C là năng lực tối đa trong môi trường đang xét. Một yêu cầu thực tế có thể cùng lúc chiếm socket, kết nối DB, worker slot và bộ nhớ. Tăng C của một loại không tự giải quyết nghẽn ở các loại còn lại.

Giới hạn file descriptor/handle **phụ thuộc hệ điều hành, cấu hình và chính sách**; không có một con số áp dụng cho mọi máy.

## 2. Vòng đời tài nguyên: acquire, use, release

Sơ đồ khái niệm:

~~~text
          Acquire
Unowned ----------> Owned / Active
                         |
                         | Use
                         v
                    Owned / Active
                         |
                         | Release / Close
                         v
                     Released
~~~

Có thêm các nhánh lỗi:

~~~text
Acquire thất bại  -> không sở hữu tài nguyên vừa xin
Use thất bại      -> vẫn cần cleanup tài nguyên đã cấp
Release thất bại  -> phải có chính sách báo lỗi/khôi phục
~~~

Đối với pool, release có thể nghĩa **trả kết nối về pool**, không phải đóng kết nối vật lý. Với lock, release là bỏ quyền độc chiếm, không phải hủy đối tượng mutex.

### 2.1. Những bất biến về quyền sở hữu

Trong một phạm vi quản lý handle, cần giữ:

1. **Không sử dụng trước khi acquire thành công.**
2. **Không sử dụng sau release**, trừ khi acquire lại theo hợp đồng.
3. **Mỗi acquire thành công có đường release**, kể cả exception/return sớm.
4. **Không release tài nguyên không sở hữu** khi không được phép bàn giao quyền.
5. **Không đóng tài nguyên chia sẻ trong lúc thành phần khác còn dùng** nếu không có đồng bộ.
6. **Khi bàn giao quyền, bên nhận phải biết nghĩa vụ giải phóng.**

Có thể phát biểu yêu cầu vòng đời:

\[
Acquire(r)\Rightarrow Eventually\,Release(r),
\]

trong những điều kiện runtime còn khả năng thực hiện cleanup. Đây không phải bảo đảm tuyệt đối khi tiến trình bị kill cứng, mất điện hoặc thiết bị hỏng.

### 2.2. Mẫu không an toàn: chỉ cleanup ở đường thành công

~~~python
def read_bad(path: str) -> str:
    file = open(path, "r", encoding="utf-8")
    data = file.read()
    file.close()
    return data
~~~

Nếu file.read() ném exception, dòng close sẽ bị bỏ qua. Một return sớm hoặc nhánh lỗi khác cũng có thể khiến tài nguyên không được đóng theo kế hoạch.

### 2.3. Mẫu an toàn: phạm vi sở hữu

~~~python
def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read()
~~~

with tạo **phạm vi sở hữu**: khi rời khối bình thường hoặc bởi exception Python thông thường, context manager thực thi phần exit/cleanup.

Điều này không bảo đảm **phép đọc thành công**. Exception vẫn có thể phát ra, nhưng đường thu dọn được xác định.

### 2.4. Phân biệt lỗi khi acquire và lỗi khi sử dụng

~~~python
def process(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read().strip()
~~~

Nếu open lỗi, chưa có file hợp lệ để đóng. Nếu open thành công nhưng read lỗi, context manager sẽ gọi thao tác đóng khi thoát khối.

Trường hợp khó hơn là acquire **nhiều tài nguyên liên tiếp**: nếu tài nguyên thứ hai thất bại, tài nguyên thứ nhất vẫn phải được giải phóng.

## 3. Quyền sở hữu, alias và hợp đồng API

Một handle có thể được gán cho nhiều tên hoặc truyền qua nhiều hàm. Cần phân biệt **tham chiếu tới đối tượng** với **quyền đóng tài nguyên**.

### 3.1. Một socket, nhiều tên

~~~python
import socket

sock = socket.socket()
alias = sock

assert alias is sock
sock.close()
assert alias.fileno() == -1
~~~

sock và alias là hai tên cùng tham chiếu một đối tượng socket. Đóng qua sock khiến alias không còn một socket hợp lệ để tiếp tục thao tác. Không thể dùng quy ước “hàm nào nhận handle thì có thể tự đóng” khi không xác định ownership.

### 3.2. Owned, borrowed và transferred

| Vai trò | Quyền điển hình | Trách nhiệm |
| --- | --- | --- |
| **Owned** | Sử dụng và quyết định vòng đời | Cleanup khi không còn cần |
| **Borrowed** | Sử dụng trong phạm vi được cấp | Không tự đóng tài nguyên của chủ |
| **Transferred** | Nhận quyền sở hữu được bàn giao | Bên nhận chịu nghĩa vụ giải phóng |

Trong C++/Rust, kiểu và cơ chế ownership thể hiện được một số quy tắc tại thời điểm biên dịch. Trong Python/JavaScript, truyền một tham chiếu thường **không tự thể hiện việc chuyển quyền**, nên API và tài liệu phải rõ ràng.

### 3.3. Trả handle ra ngoài khối with

~~~python
def return_closed_file(path: str):
    with open(path, "r", encoding="utf-8") as file:
        return file
~~~

Hàm trả tham chiếu tới file, nhưng khi return rời khối, file đã bị đóng. Bên gọi có object **không còn dùng để đọc**. Có thể thiết kế tốt hơn bằng cách trả nội dung đã xử lý, để bên gọi sở hữu with, hoặc trả một context manager mà bên gọi sử dụng trong phạm vi riêng.

### 3.4. Phân biệt hàm mượn và hàm mở

~~~python
def count_lines(file) -> int:
    return sum(1 for _ in file)


def count_lines_in_path(path: str) -> int:
    with open(path, "r", encoding="utf-8") as file:
        return count_lines(file)
~~~

count_lines **mượn** file, không đóng; count_lines_in_path **mở và sở hữu** file, rồi đóng. Bên gọi biết chính xác hàm nào chịu trách nhiệm vòng đời.

### 3.5. Handle số nguyên không phải định danh tồn tại mãi

Trong một số hệ điều hành, descriptor là **một số nguyên do tiến trình quản lý**. Sau close, hệ điều hành có thể cấp lại cùng con số cho một tài nguyên khác. Nếu chương trình giữ descriptor cũ và vô tình dùng nó sau close, có thể thao tác lên **tài nguyên mới**, không đơn thuần là một thao tác vô hại.

Bởi vậy phải tránh **double-close**, use-after-close và lưu trữ descriptor thô không có ownership rõ ràng. Với code hệ thống, một cơ chế wrapper/RAII hoặc quyền sở hữu duy nhất giúp giảm rủi ro.

## 4. Thu dọn có cấu trúc trong Python: with và try/finally

### 4.1. try/finally

~~~python
def read_with_finally(path: str) -> str:
    file = open(path, "r", encoding="utf-8")
    try:
        return file.read()
    finally:
        file.close()
~~~

finally được chạy khi luồng điều khiển rời try qua đường bình thường, return hay exception Python thông thường. Đây là cách viết rõ cleanup không phụ thuộc đường thành công. Với tài nguyên hỗ trợ context manager, with thường ngắn hơn.

### 4.2. Context manager có enter và exit

Về mặt ý tưởng:

~~~text
manager.__enter__()
    |
    v
thực hiện công việc trong phạm vi
    |
    v
manager.__exit__(thông tin exception nếu có)
~~~

Đây không phải toàn bộ ngữ nghĩa của with. Phương thức __exit__ nhận thông tin lỗi; nếu nó trả truthy cho một exception, exception có thể **bị suppress**. Không nên vô tình nuốt lỗi chỉ để cleanup.

### 4.3. Context manager tự định nghĩa

~~~python
from contextlib import contextmanager


@contextmanager
def traced_section(name: str):
    print(f"BEGIN {name}")
    try:
        yield name
    finally:
        print(f"END {name}")


with traced_section("parse-report"):
    print("Đang xử lý")
~~~

Khối finally được gọi khi thoát phạm vi trong những trường hợp Python thông thường. print vẫn là tác dụng phụ và có thể thất bại do I/O; việc log thành công không chứng minh nghiệp vụ thành công.

### 4.4. Vì sao không dựa vào __del__?

~~~python
class FileHolderBad:
    def __init__(self, path: str):
        self.file = open(path, "r", encoding="utf-8")

    def __del__(self):
        self.file.close()
~~~

**Không nên dùng mẫu này làm cơ chế chính**: finalization phụ thuộc runtime, chu kỳ tham chiếu, thời điểm GC và tiến trình shutdown. __del__ có thể gặp lỗi. Dùng with, try/finally hoặc kiểu quản lý ownership có cleanup xác định.

### 4.5. Cleanup cũng có giới hạn

Khi mất điện, bị kill không thể xử lý hoặc runtime gặp sự cố nghiêm trọng, cleanup trong mã nguồn có thể **không chạy**. Hệ điều hành thường thu hồi tài nguyên tiến trình khi tiến trình thật sự chấm dứt, nhưng hệ thống bên ngoài có thể còn trạng thái cần timeout, lease, heartbeat hoặc phục hồi.

Đối với file/DB, **thu hồi handle không giống dữ liệu đã commit hay ghi bền vững**. Cần chính sách flush/sync, transaction hoặc giao thức phù hợp.

## 5. Tệp: open, read, write, close và lỗi I/O

Tệp là tài nguyên quen thuộc nhưng dễ bị quản lý sai: không chỉ có **handle**, mà còn **chế độ mở**, **vị trí đọc/ghi**, **buffer**, **encoding** và **tác dụng bền vững** trên hệ thống tệp.

### 5.1. Chọn đúng chế độ mở

| Mode Python | Ý nghĩa thường gặp | Điều cần nhớ |
| --- | --- | --- |
| r | Đọc tệp đã có | Lỗi nếu không tồn tại |
| w | Tạo mới hoặc truncate để ghi | Có thể làm mất nội dung cũ ngay khi mở |
| a | Ghi nối tiếp cuối tệp | Không dùng để thay thế toàn nội dung |
| x | Chỉ tạo nếu chưa có | Không ghi đè tệp đã tồn tại |
| rb / wb | Đọc/ghi bytes | Không tự giải mã hoặc mã hóa text |
| r+ / w+ | Đọc và ghi theo mode | Quy tắc truncate/vị trí tệp khác nhau |

Mở bằng mode w để “kiểm tra trước xem tệp có ghi được không” có thể làm mất dữ liệu. Chế độ mở là một phần **hợp đồng tác dụng phụ**, không phải chỉ tham số kỹ thuật.

### 5.2. Đọc văn bản và encoding

~~~python
def read_utf8(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read()
~~~

Nếu tệp không chứa UTF-8 hợp lệ, phép đọc có thể gây UnicodeDecodeError. Không nên chọn errors="ignore" chỉ để bỏ qua byte lỗi khi dữ liệu cần chính xác. Hệ thống phải quyết định **từ chối, thay thế ký tự hay xử lý định dạng khác**.

Đối với tệp lớn, read() toàn bộ có thể làm chiếm nhiều RAM. Có thể duyệt theo dòng trong đúng phạm vi:

~~~python
def count_nonempty_lines(path: str) -> int:
    count = 0
    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                count += 1
    return count
~~~

Đọc theo dòng giúp tránh giữ **toàn bộ nội dung** trong bộ nhớ, nhưng một dòng đơn lẻ cực dài vẫn có thể tạo áp lực bộ nhớ. Với đầu vào không tin cậy, có thể cần giới hạn kích thước và cách đọc theo khối.

### 5.3. Ghi tệp và close không tự bảo đảm durability

~~~python
def write_report(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as file:
        file.write(content)
~~~

with giúp đóng file khi rời khối; close thường xử lý buffer của đối tượng file. Nhưng **write/close thành công không đồng nghĩa dữ liệu vẫn nguyên vẹn qua mất điện**, và mode w có thể đã truncate tệp trước khi ghi đủ nội dung mới.

Có thể phân biệt:

1. **Buffer cấp chương trình** nhận bytes.
2. **Hệ điều hành** tiếp nhận yêu cầu ghi, có thể giữ trong page cache.
3. **Thiết bị lưu trữ** xác nhận tính bền vững theo giao thức và hệ thống tệp.
4. **Ứng dụng** kiểm tra tính nhất quán logic của toàn bộ dữ liệu.

Các tầng có thể xác nhận ở thời điểm khác nhau. flush() thường đưa buffer của lớp file xuống tầng dưới; os.fsync() yêu cầu đồng bộ descriptor theo giao thức OS; không phải tất cả thiết bị, FS hoặc loại tệp đều có cùng bảo đảm.

### 5.4. flush và fsync: hai cam kết khác nhau

~~~python
import os


def write_and_request_sync(path: str, data: bytes) -> None:
    with open(path, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
~~~

Đây là ví dụ yêu cầu đồng bộ **nội dung tệp** sau khi ghi; nó có thể ném OSError. Mức bảo đảm thực tế phụ thuộc hệ điều hành, hệ thống tệp và phần cứng.

Nếu chương trình thay thế một tệp quan trọng bằng tệp mới qua rename/replace, độ bền của **thay đổi tên trong thư mục** có thể cần cơ chế đồng bộ metadata/thư mục riêng tùy nền tảng. Không nên đồng nhất “đã fsync file” với “toàn bộ giao dịch cập nhật nhiều tệp luôn bền vững”.

### 5.5. Ghi tạm rồi thay thế

Giả sử cần tạo một tệp cấu hình hoàn chỉnh, tránh trường hợp độc giả thấy một tệp mới chỉ được ghi một nửa. Một chiến lược phổ biến:

~~~text
1. Tạo tệp tạm ở cùng filesystem/thư mục phù hợp.
2. Ghi toàn bộ nội dung mới.
3. Flush và sync theo yêu cầu durability.
4. Đóng tệp tạm.
5. Thay thế tệp đích bằng thao tác replace/rename phù hợp.
6. Nếu cần độ bền sau crash, xử lý sync metadata thư mục
   theo nền tảng.
7. Xóa tệp tạm còn sót nếu thất bại, theo chính sách.
~~~

**Atomic replace** (khi nền tảng và điều kiện cho phép) giúp người đọc nhìn thấy **phiên bản cũ hoặc phiên bản mới**, thay vì nội dung một phần trong tệp đích. Nhưng atomicity của thao tác thay tên **khác** durability qua mất điện, và không phải mọi mạng filesystem, cross-device move hoặc trường hợp Windows/POSIX có cùng quy tắc.

Cũng cần bảo đảm quyền, ownership, metadata, symlink, đường dẫn và bảo mật tệp tạm được xử lý đúng. Không tùy tiện ghi đè tệp ngoài phạm vi được phép.

### 5.6. Lỗi ghi hoặc đóng cũng là lỗi cần báo

Một lỗi I/O có thể xuất hiện **muộn** khi flush hoặc close, do dữ liệu được buffer. Nếu exception trong cleanup che exception xử lý chính, việc chẩn đoán khó hơn.

Hợp đồng của một tác vụ ghi tệp quan trọng cần chỉ ra:

- Khi nào tác vụ được báo thành công?
- Có dữ liệu nào đã được ghi một phần không?
- Khi lỗi, kết quả trên đĩa là gì?
- Có thể retry mà không gây trùng hoặc ghi đè sai không?
- Có phải ghi lại cả lỗi chính và lỗi cleanup không?

**Đóng tài nguyên là việc cần làm; nó không phải giấy chứng nhận toàn bộ nghiệp vụ đã thành công.**

## 6. File descriptor, handle và hiện tượng rò rỉ

File descriptor (thường là một số nguyên trong tiến trình trên POSIX) và handle (khái niệm khác nhau ở các hệ điều hành) giúp chương trình tham chiếu tài nguyên do kernel quản lý. Socket có thể tiêu thụ một descriptor/handle tương tự file.

### 6.1. Rò rỉ tài nguyên khác rò rỉ bộ nhớ thông thường

Một chương trình có thể giữ rất ít đối tượng Python nhưng liên tục mở tệp/sockets mà không đóng. Khi tiến trình chạm giới hạn descriptor, việc mở tiếp có thể thất bại với lỗi tương đương **too many open files** trên môi trường áp dụng.

Các hậu quả:

- Không mở được log khi cần chẩn đoán.
- Không nhận thêm kết nối mới.
- Thao tác DNS hoặc kết nối DB thất bại.
- Một số tài nguyên dùng gián tiếp cũng không được cấp.
- Dịch vụ có thể suy giảm dần theo tải dù CPU còn rảnh.

Nếu chỉ tăng giới hạn descriptor mà không sửa nguyên nhân, rò rỉ có thể tiếp tục đến một giới hạn mới.

### 6.2. Cách một lỗ rò hình thành theo lưu lượng

Giả sử mỗi yêu cầu quên đóng trung bình một descriptor và không có cơ chế khác dọn chúng. Sau r yêu cầu:

\[
U(r)=U_0+r.
\]

Nếu C là giới hạn hiện hữu, số yêu cầu trước khi đạt giới hạn xấp xỉ:

\[
r_{\max}\approx C-U_0.
\]

Đây là **mô hình lý tưởng hóa**, không phản ánh đầy đủ GC, giới hạn theo loại, descriptor bị tái sử dụng hoặc tài nguyên đã mở đồng thời. Nhưng nó cho thấy rò rỉ tỷ lệ theo số yêu cầu sẽ tích lũy ngay cả khi mỗi yêu cầu chạy rất nhanh.

### 6.3. Cấp nhiều tài nguyên và thất bại ở giữa

~~~python
def unsafe_two_files(path_a: str, path_b: str):
    first = open(path_a, "rb")
    second = open(path_b, "rb")   # Nếu lỗi, first không được đóng.
    try:
        return first.read(), second.read()
    finally:
        second.close()
        first.close()
~~~

Nếu open(path_b) thất bại **trước khi vào try**, finally không được thực thi. Cách viết này có lỗ rò dù tác giả đã nhớ finally.

Sửa bằng **with lồng** hoặc ExitStack:

~~~python
def read_two_files(path_a: str, path_b: str):
    with open(path_a, "rb") as first:
        with open(path_b, "rb") as second:
            return first.read(), second.read()
~~~

Nếu mở second lỗi, khối with của first vẫn được thoát, giúp đóng first. Đây là ví dụ quan trọng: **cleanup phải được gắn ngay sau mỗi acquire thành công**, không đợi đến khi cấp xong tất cả.

### 6.4. Không đóng thứ mà mình chỉ mượn

Một hàm nhận file đã mở:

~~~python
def first_line(file) -> str:
    return file.readline()
~~~

Hàm này thường **không nên tự đóng file** nếu bên gọi vẫn cần các dòng tiếp theo. Nếu đóng, nó phá vòng đời thuộc trách nhiệm bên gọi. Trường hợp hàm được thiết kế để **nhận quyền sở hữu** cần được ghi rõ, như hàm consume_and_close hoặc dùng object biểu diễn ownership.

### 6.5. Dấu hiệu vận hành và cách quan sát

Các chỉ số hữu ích:

- Số descriptor/handle mở theo thời gian.
- Số socket hoạt động và socket theo trạng thái TCP.
- Số connection đang mượn trong pool, số request phải chờ.
- Tỷ lệ lỗi mở tệp/kết nối mới.
- Số tác vụ treo hoặc timeout khi chờ một resource.
- Dung lượng tệp tạm và số artifact tồn dư.

Công cụ chẩn đoán thay đổi theo hệ điều hành và runtime. Trên một số hệ POSIX có thể kiểm tra descriptor tiến trình qua giao diện hệ điều hành hoặc công cụ quản lý tiến trình; trên Windows dùng các công cụ handle thích hợp. **Không được suy rằng một số lượng socket ở trạng thái TIME_WAIT đồng nghĩa có rò rỉ ứng dụng**: TIME_WAIT là một phần bình thường của TCP sau khi đóng kết nối, cần phân tích ngữ cảnh và xu hướng.

## 7. Socket: tạo, kết nối, trao đổi và đóng

Socket là tài nguyên kết nối chương trình với mạng. Một **TCP socket** cung cấp dòng byte hai chiều với các bảo đảm của TCP; một **UDP socket** sử dụng datagram, không có cùng ngữ nghĩa kết nối và truyền tin.

### 7.1. Mẫu TCP client với phạm vi sở hữu

~~~python
import socket


def request_bytes(host: str, port: int, payload: bytes) -> bytes:
    with socket.create_connection((host, port), timeout=5.0) as sock:
        sock.settimeout(5.0)
        sock.sendall(payload)
        return sock.recv(4096)
~~~

Ý tưởng chính:

- create_connection tạo kết nối và trả socket hoặc ném exception.
- with giúp đóng socket khi rời khối.
- settimeout giới hạn thời gian cho nhiều thao tác socket blocking thích hợp.
- sendall cố gửi toàn bộ bytes; recv nhận **tối đa** 4096 bytes mỗi lần.

**Đây không phải client giao thức ứng dụng hoàn chỉnh.** Một lần recv có thể trả ít hơn một thông điệp logic, kể cả khi server dự định gửi nhiều bytes. Muốn nhận một phản hồi có framing, phải có quy tắc xác định **đủ thông điệp**.

Nếu timeout xảy ra sau sendall, bên kia có thể đã nhận và xử lý yêu cầu. Đóng socket không tự đảo ngược tác dụng như tạo đơn hàng hoặc trừ tiền.

### 7.2. TCP server: listener và socket đã accept

~~~python
import socket


def serve_one_connection() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(10.0)

        conn, address = listener.accept()
        with conn:
            conn.settimeout(5.0)
            data = conn.recv(4096)
            if data:
                conn.sendall(data)
~~~

Có **hai socket có vòng đời riêng**:

1. listener là socket đang lắng nghe; với listener bao ngoài.
2. conn là socket đại diện **một kết nối đã chấp nhận**; với conn riêng.

Nếu chỉ đóng listener mà quên conn, kết nối được accept có thể còn giữ tài nguyên. Nếu chỉ đóng conn mà không đóng listener, cổng lắng nghe còn được sử dụng. Trong dịch vụ thật có nhiều kết nối và xử lý song song, cần quản lý cả hai cấp.

Ví dụ chỉ phục vụ một kết nối tại localhost để minh họa cleanup; không phải một server production đầy đủ về framing, authentication, concurrency hoặc shutdown.

### 7.3. Đóng socket và half-close khác nhau

Với TCP:

- **close()** giải phóng quyền sử dụng socket object/handle theo ngữ nghĩa API, khởi động quy trình đóng tương ứng.
- **shutdown(SHUT_WR)** yêu cầu ngừng gửi thêm dữ liệu trên một chiều, vẫn có thể tiếp tục đọc theo giao thức.
- **shutdown(SHUT_RD)** và **SHUT_RDWR** có các ngữ nghĩa khác theo API.

Không cần luôn gọi shutdown trước close. Nhưng nếu giao thức có bước “đã gửi hết request, chờ response”, **half-close có thể là tín hiệu kết thúc đầu vào** được thiết kế. Không nên dùng shutdown tùy tiện rồi xem nó thay cho một cơ chế framing rõ ràng.

Đóng socket phía client không có nghĩa phía server chưa xử lý yêu cầu, và một socket object đã đóng không được dùng tiếp.

### 7.4. Socket nhận dữ liệu rỗng

Với TCP socket và một lệnh recv(size) có size dương, việc nhận b"" ở điều kiện bình thường thường biểu thị **đầu bên kia đã đóng hướng gửi và không còn bytes để đọc**, tức dấu EOF ở luồng này.

Một lệnh recv có thể trả:

- Một số bytes **ít hơn** size được yêu cầu.
- Đúng size bytes.
- Bytes rỗng khi gặp EOF ở điều kiện tương ứng.
- Exception khi timeout, lỗi mạng hoặc socket không hợp lệ.

**Không được hiểu “recv trả ít bytes” là “thông điệp đã kết thúc”.** TCP là dòng byte, không có ranh giới thông điệp ứng dụng sẵn có.

### 7.5. Vì sao close không đủ thay thế giao thức?

Một client có thể gửi một lệnh và đóng kết nối ngay. Server có thể:

- Chưa nhận đủ bytes.
- Nhận đủ và xử lý thành công.
- Đang xử lý khi client đóng.
- Xử lý xong nhưng phản hồi không đến client.

Nếu nghiệp vụ yêu cầu biết lệnh đã commit, phải có **acknowledgment ở tầng ứng dụng**, định danh yêu cầu, kiểm tra trạng thái hoặc idempotency. Quản lý socket giải quyết **vòng đời kết nối**, không tự giải quyết **giao dịch phân tán**.

## 8. Đọc/ghi socket đúng ranh giới thông điệp

### 8.1. send và sendall

Với socket TCP, send(data) **có thể gửi ít bytes hơn** len(data); bên gọi phải xem giá trị trả và tiếp tục gửi phần còn lại nếu cần. sendall(data) cố gửi tất cả bytes hoặc báo lỗi.

Nhưng nếu sendall ném exception, ứng dụng thường **không biết chính xác bao nhiêu bytes đã được gửi** trước lỗi. Không thể từ đó kết luận server chưa làm gì. Retry một request có tác dụng phụ cần idempotency và logic ứng dụng.

### 8.2. Đọc đúng n bytes

~~~python
def recv_exact(sock, size: int) -> bytes:
    if size < 0:
        raise ValueError("size phải không âm")

    chunks = []
    remaining = size

    while remaining > 0:
        part = sock.recv(remaining)
        if not part:
            raise EOFError("Kết nối kết thúc trước khi đủ dữ liệu")
        chunks.append(part)
        remaining -= len(part)

    return b"".join(chunks)
~~~

Hàm này đọc cho đến khi có đúng size bytes hoặc gặp lỗi/EOF. Nó giả định sock có hành vi recv của một socket blocking phù hợp. Nếu socket có timeout, khi timeout xảy ra trước khi đủ dữ liệu, hàm ném exception và bytes đã nhận nằm trong các biến cục bộ; ứng dụng cần quy tắc riêng nếu muốn bảo toàn dữ liệu giữa các lần gọi.

Không cho phép một đầu vào mạng không tin cậy tùy ý yêu cầu size cực lớn. Đọc đủ n bytes có thể chiếm O(n) bộ nhớ.

### 8.3. Một giao thức length-prefixed đơn giản

~~~python
import struct


def send_frame(sock, payload: bytes) -> None:
    if len(payload) > 1_000_000:
        raise ValueError("Frame vượt giới hạn")
    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)


def receive_frame(sock) -> bytes:
    header = recv_exact(sock, 4)
    length = struct.unpack("!I", header)[0]
    if length > 1_000_000:
        raise ValueError("Frame vượt giới hạn")
    return recv_exact(sock, length)
~~~

Giao thức trên sử dụng 4 bytes big-endian unsigned integer làm **độ dài payload**, rồi đúng số bytes payload. Giới hạn 1.000.000 bytes ở ví dụ là **chính sách minh họa**, không phải chuẩn mạng bắt buộc.

Các lưu ý:

- TCP có thể chia header/payload qua nhiều gói; recv_exact xử lý việc đọc thiếu.
- Phải kiểm tra length **trước khi cấp phát/đọc theo length** để tránh đầu vào lạm dụng tài nguyên.
- Cần quy định encoding nếu payload là văn bản, và phiên bản schema nếu payload là dữ liệu cấu trúc.
- Socket phải được đóng theo phạm vi ownership; các hàm send_frame/receive_frame **mượn socket**, không tự đóng.

### 8.4. Dùng makefile và ownership nhiều lớp

Một socket Python có thể tạo file-like object qua makefile. Khi kết hợp các lớp wrapper, cần biết tài nguyên nào đang giữ tham chiếu và **thứ tự đóng** phù hợp. Một mẫu:

~~~python
import socket


def read_first_line(host: str, port: int) -> bytes:
    with socket.create_connection((host, port), timeout=5.0) as sock:
        with sock.makefile("rb") as reader:
            return reader.readline()
~~~

Đây là ví dụ đọc một dòng theo quy tắc dữ liệu kết thúc bởi newline hoặc EOF. Nếu phía kia không gửi newline và không đóng hướng gửi, tác vụ có thể chờ; timeout/makefile còn có các caveat khi thao tác bị gián đoạn. Với giao thức quan trọng, chọn một kiểu framing nhất quán và không tùy tiện trộn buffered reader với các lệnh recv thô trên cùng luồng vì buffer có thể đã đọc trước dữ liệu.

## 9. Timeout và giới hạn mạng

Socket không có timeout thích hợp có thể chờ lâu hơn dự kiến nếu phía kia không phản hồi. Nhưng timeout **không** là một phép cleanup tự động trong mọi thư viện: phải bảo đảm đường exception vẫn thoát khỏi phạm vi sở hữu.

### 9.1. Các loại timeout không hoàn toàn giống nhau

- **Connection timeout:** Hạn chế thời gian thiết lập kết nối.
- **Read timeout:** Hạn chế chờ bytes trong một thao tác đọc.
- **Write timeout:** Hạn chế chờ ghi trong điều kiện nhất định.
- **Overall deadline:** Hạn chế toàn bộ một yêu cầu hoặc giao dịch.
- **Idle timeout:** Ngừng phiên khi không có hoạt động quá lâu.

Chỉ đặt timeout cho **một recv** không nhất thiết giới hạn **tổng thời gian của nhiều recv**. Nếu mỗi byte đến ngay trước hạn, một chương trình cứ đặt lại timeout có thể chờ rất lâu. Khi có SLA tổng, cần **deadline chung** và tính thời gian còn lại theo đồng hồ đơn điệu.

### 9.2. Retry có thể tăng số tài nguyên đang mở

Một ứng dụng gặp timeout rồi retry nhưng quên đóng socket cũ có thể nhanh chóng tích lũy kết nối. Thậm chí đã đóng đúng, việc retry quá dày có thể làm **tăng tải lên server** và gây thác lỗi.

Một chiến lược thường xem xét:

- Giới hạn số lần và tổng thời gian retry.
- Backoff có kiểm soát và jitter khi phù hợp.
- Idempotency cho thao tác có tác dụng phụ.
- Giải phóng tài nguyên của lần thử trước.
- Circuit breaker/bulkhead hoặc giới hạn đồng thời theo thiết kế.
- Ghi nhận lỗi và trạng thái không xác định.

### 9.3. Pool và giới hạn đồng thời

Một service có thể dùng connection pool để tái sử dụng kết nối, thay vì tạo socket/DB connection mới cho mỗi yêu cầu. Pool có số slot hữu hạn. Khi pool đầy, người gọi có thể phải chờ hoặc bị từ chối theo timeout; điều này có thể là **backpressure**, không nhất thiết là lỗi của pool.

Việc giữ một connection pool quá lâu trong lúc thực hiện phép tính CPU nặng hoặc gọi dịch vụ khác sẽ làm tăng thời gian giữ tài nguyên. Cần **thu hẹp thời gian borrow** nhưng không làm mất các yêu cầu về transaction và tính nhất quán.

## 10. Khóa (mutex): bảo vệ trạng thái chia sẻ

**Mutex (mutual exclusion lock)** là một công cụ đồng bộ nhằm giới hạn việc các tác vụ đi vào **vùng găng (critical section)** cùng lúc, theo phạm vi của lock.

Một race condition có thể xảy ra khi thao tác tưởng như đơn giản thực chất gồm nhiều bước:

~~~text
counter ban đầu = 0

A: đọc counter -> 0
B: đọc counter -> 0
A: tính 0 + 1
B: tính 0 + 1
A: ghi 1
B: ghi 1

Kết quả: counter = 1 dù đã có hai lần tăng.
~~~

Đây là **lost update**. Một mutex có thể bảo đảm đoạn đọc–sửa–ghi trong cùng tiến trình được thực hiện không chồng lấn giữa những luồng **đều tuân thủ cùng lock**.

### 10.1. Python threading.Lock và with

~~~python
import threading


class SafeCounter:
    def __init__(self) -> None:
        self._count = 0
        self._lock = threading.Lock()

    def increment(self) -> int:
        with self._lock:
            self._count += 1
            return self._count

    def get(self) -> int:
        with self._lock:
            return self._count


counter = SafeCounter()
assert counter.increment() == 1
assert counter.get() == 1
~~~

Khối with lock.acquire và lock.release theo giao thức context manager. Nếu code trong khối ném exception Python thông thường, lock sẽ được release khi thoát khối.

Cần bảo vệ **cả thao tác đọc** nếu cần một snapshot nhất quán. Nếu mọi phép tăng được khóa mà phép đọc phức tạp không khóa, code có thể quan sát trạng thái trung gian của một cấu trúc gồm nhiều trường.

### 10.2. Vì sao không nên khóa rồi release thủ công ở cuối?

~~~python
def update_bad(lock, state):
    lock.acquire()
    state["count"] += 1
    might_fail()
    lock.release()
~~~

Nếu might_fail() ném exception, release không chạy. Những luồng khác có thể chờ mãi.

Nếu phải tự acquire, dùng try/finally:

~~~python
def update_safely(lock, state):
    lock.acquire()
    try:
        state["count"] += 1
        might_fail()
    finally:
        lock.release()
~~~

Đây là **giả định** lock.acquire đã thành công. Các thao tác acquire có timeout hoặc try-lock thường trả trạng thái, và chỉ được release nếu đã chiếm lock.

### 10.3. Acquire có timeout

~~~python
import threading


def try_update(lock: threading.Lock, state: dict, delta: int) -> bool:
    acquired = lock.acquire(timeout=0.2)
    if not acquired:
        return False

    try:
        state["value"] += delta
        return True
    finally:
        lock.release()
~~~

Nếu timeout mà không chiếm được lock, code trả False và **không release**. Nếu đã chiếm, finally release cả khi cập nhật lỗi.

Chú thích kiểu ở đây mang ý minh họa; tùy phiên bản và công cụ kiểm tra kiểu, nên dùng kiểu cho đối tượng lock phù hợp. Điều trọng tâm là mẫu **acquired flag + try/finally**.

### 10.4. GIL không thay thế khóa ứng dụng

Trong một số triển khai CPython có **Global Interpreter Lock**, nhưng GIL không phải một lời hứa rằng mọi cập nhật nhiều bước trên dữ liệu chia sẻ là nguyên tử, hay rằng logic nghiệp vụ của chương trình đa luồng luôn đúng.

Các bước của một thao tác có thể xen kẽ theo cách cần phân tích; extension, I/O và các runtime/cấu hình Python khác nhau có khả năng thực thi khác nhau. **Không dùng GIL thay cho thiết kế đồng bộ rõ ràng.**

### 10.5. Khóa trong tiến trình khác khóa giữa tiến trình và giữa máy

- threading.Lock thông thường được dùng để phối hợp các luồng trong cùng tiến trình.
- multiprocessing có các primitive dành cho phối hợp giữa tiến trình theo cơ chế tương ứng.
- File lock phụ thuộc API hệ điều hành và quy tắc advisory/mandatory, không giống Python threading.Lock.
- Distributed lock cần cơ chế lease, fencing token và xử lý lỗi mạng theo một hợp đồng riêng.

Một mutex trong một web server process **không tự bảo vệ** bản ghi DB khi có hai server instance khác nhau cùng cập nhật. Đối với dữ liệu chia sẻ giữa máy, cần giao dịch/cập nhật nguyên tử từ nơi sở hữu trạng thái hoặc giao thức điều phối phù hợp.

## 11. Thời gian giữ khóa và deadlock

### 11.1. Thu hẹp critical section

Một lỗi thiết kế:

~~~python
with lock:
    shared_state["count"] += 1
    slow_network_call()  # Gọi mạng khi giữ lock.
~~~

Nếu slow_network_call() chờ nhiều giây, tất cả tác vụ khác muốn cùng lock có thể bị chặn. Nếu cuộc gọi này phụ thuộc một tác vụ cũng cần lock, nguy cơ deadlock.

Một lựa chọn khi ngữ nghĩa cho phép:

~~~python
with lock:
    shared_state["count"] += 1
    snapshot = shared_state["count"]

slow_network_call(snapshot)
~~~

Ta lấy một snapshot đủ thông tin trong critical section rồi làm I/O ngoài lock. **Không tự ý chuyển tất cả I/O ra ngoài lock** nếu thứ tự tác dụng phụ hoặc tính nhất quán nghiệp vụ yêu cầu serialize: cần xem hợp đồng và cách thay thế như queue, transaction hoặc version check.

### 11.2. Deadlock do thứ tự acquire ngược nhau

Hai khóa A và B:

~~~text
Thread 1: acquire(A)
Thread 2: acquire(B)

Thread 1: chờ acquire(B)
Thread 2: chờ acquire(A)
~~~

Cả hai cùng chờ tài nguyên do bên kia giữ. Nếu không có timeout hoặc cơ chế khôi phục, chúng có thể bị kẹt vĩnh viễn.

Một chiến lược phòng tránh là **thứ tự khóa toàn cục**: mọi code cần A và B phải acquire theo A→B và release theo chiều ngược lại. Đây không phải cách duy nhất, nhưng giúp loại bỏ một dạng chu trình chờ.

### 11.3. Bốn điều kiện thường được nêu cho deadlock

Theo mô hình hệ thống tài nguyên kinh điển, deadlock có liên hệ với:

1. **Mutual exclusion:** một số tài nguyên chỉ một tác vụ sở hữu tại một thời điểm.
2. **Hold and wait:** tác vụ giữ tài nguyên này khi chờ tài nguyên khác.
3. **No preemption:** tài nguyên không thể bị cưỡng bức thu hồi an toàn trong mô hình đó.
4. **Circular wait:** có chu trình chờ giữa các tác vụ.

Ngăn một điều kiện phù hợp có thể giúp phòng tránh loại deadlock theo mô hình. Tuy nhiên ứng dụng thực tế có nhiều dạng chờ, thiết bị và cơ chế retry; cần phân tích **đồ thị chờ tài nguyên** cụ thể.

### 11.4. RLock và reentrancy

Python threading.RLock là **khóa tái nhập (reentrant lock)**: một luồng đang sở hữu lock có thể acquire thêm lần nữa, với trách nhiệm release số lần tương ứng.

RLock có ích khi một hàm giữ lock gọi hàm khác cũng cần lock ấy. Nhưng nó không sửa deadlock **giữa các khóa khác nhau**, không bảo đảm code an toàn đồng thời theo mọi bất biến, và có chi phí/đặc điểm riêng. **Không đổi mọi Lock thành RLock để che lỗi thiết kế**.

### 11.5. Deadlock, livelock và starvation khác nhau

| Hiện tượng | Mô tả | Ví dụ |
| --- | --- | --- |
| Deadlock | Các tác vụ chờ nhau, không tiến triển | A giữ lock 1 chờ 2; B giữ 2 chờ 1 |
| Livelock | Các tác vụ vẫn hoạt động nhưng không tiến triển hữu ích | Hai bên liên tục nhường nhau rồi thử lại đồng thời |
| Starvation | Một tác vụ không được phục vụ đủ lâu | Luôn bị tác vụ ưu tiên cao vượt qua |
| Contention | Nhiều tác vụ cạnh tranh cùng tài nguyên | Nhiều request cùng cần một mutex |
| Priority inversion | Tác vụ ưu tiên cao phải chờ tài nguyên do tác vụ ưu tiên thấp giữ | Lock đang bị giữ bởi luồng bị trì hoãn |

Giải pháp có thể là thứ tự khóa, giảm phạm vi giữ, timeout, backoff, fairness policy hoặc thiết kế trao đổi thông điệp. Không có một primitive duy nhất bảo đảm xử lý mọi tình huống.

## 12. Semaphore, connection pool và giới hạn số việc đồng thời

Mutex thường mô tả quyền vào một vùng găng, còn **semaphore** có thể đại diện cho một **số lượng permit** có hạn.

Nếu pool tối đa 5 tác vụ cùng dùng một dịch vụ bên ngoài, có thể dùng semaphore ban đầu bằng 5 để giới hạn số thao tác đang active.

### 12.1. Python BoundedSemaphore

~~~python
import threading


limit = threading.BoundedSemaphore(value=5)


def call_limited_service(payload):
    with limit:
        return call_remote_service(payload)
~~~

with semaphore acquire trước khi vào vùng giới hạn và release khi ra. BoundedSemaphore có thể báo lỗi nếu release vượt số permit ban đầu trong những tình huống kiểm soát của primitive; điều này giúp phát hiện một số lỗi release quá mức.

**Tuy nhiên:** trong ví dụ, các lệnh call_remote_service là giả mã ứng dụng, cần được triển khai. Semaphore giới hạn **số lời gọi đồng thời**, không tự đặt timeout mạng, không tự retry và không xác định chính sách ghi trạng thái.

### 12.2. Acquire timeout và release đúng điều kiện

~~~python
import threading


def borrow_slot(
    sem: threading.BoundedSemaphore,
    task,
) -> bool:
    acquired = sem.acquire(timeout=1.0)
    if not acquired:
        return False

    try:
        task()
        return True
    finally:
        sem.release()
~~~

Không release nếu acquire thất bại. Khi task() ném exception, finally vẫn trả permit rồi exception tiếp tục lan truyền.

Nếu một lời gọi giữ permit trong lúc xử lý không còn liên quan đến tài nguyên được giới hạn, nó làm giảm thông lượng. Hãy giữ permit đúng trong khoảng thời gian thật sự cần.

### 12.3. Chỉ dùng semaphore chưa đủ cho thread safety

Semaphore 5 cho phép **tối đa năm tác vụ** cùng chạy trong khu vực bảo vệ; nó **không bảo đảm chỉ một** tác vụ sửa một biến chia sẻ. Nếu cần cập nhật bộ đếm nguyên tử, dùng mutex hoặc một cấu trúc đồng bộ khác thích hợp.

Tương tự, giới hạn 5 kết nối DB giúp tránh quá tải pool nhưng không giải quyết hai transaction cùng ghi đè một bản ghi.

### 12.4. Pool: borrow/release không đồng nghĩa connect/close

Một pool có thể giữ các kết nối vật lý lâu hơn vòng đời của một request. Khi ứng dụng gọi **release**, kết nối được trả cho pool để tái sử dụng, có thể cần reset session, rollback transaction chưa hoàn tất và kiểm tra trạng thái connection.

Đừng cho rằng một API pool tên close luôn đóng socket vật lý; nhiều thư viện dùng close để chỉ việc **trả về pool**. Phải đọc hợp đồng cụ thể của driver/pool.

### 12.5. Tắc nghẽn lan truyền qua hệ thống

Giả sử 100 request đang chờ một pool 10 kết nối, mỗi yêu cầu có thể giữ một worker/thread khi chờ. Nếu không có timeout, queue hoặc backpressure, số tác vụ chờ có thể tăng, tiêu tốn RAM, FD và cuối cùng làm toàn dịch vụ suy giảm.

Một hệ thống có giới hạn tốt thường cần:

- Giới hạn concurrent work phù hợp năng lực.
- Timeout hoặc deadline cho thời gian chờ cấp tài nguyên.
- Queue có giới hạn và chính sách từ chối khi đầy.
- Ghi nhận độ trễ chờ pool/lock.
- Trả tài nguyên ngay khi hết phạm vi cần thiết.

## 13. Condition, event và chờ đúng điều kiện

Không phải mọi chờ đợi đều nên giải quyết bằng cách giữ lock và ngủ. **Condition variable** cho phép một luồng chờ một điều kiện trạng thái, đồng thời tạm nhả lock theo quy tắc primitive.

### 13.1. Condition với predicate

~~~python
import threading


queue = []
condition = threading.Condition()


def put_item(item):
    with condition:
        queue.append(item)
        condition.notify()


def take_item():
    with condition:
        condition.wait_for(lambda: len(queue) > 0)
        return queue.pop(0)
~~~

Trong ví dụ, condition dùng lock gắn với nó. wait_for kiểm tra predicate trong lúc giữ lock, và trong thời gian chờ condition sẽ giải phóng lock theo cơ chế của nó để bên sản xuất có thể vào put_item, thêm dữ liệu và notify.

Một số hệ có **spurious wakeups**, nên chờ cần **vòng lặp kiểm tra predicate**, không chỉ “nhận notify thì chắc chắn đã có dữ liệu”. wait_for hỗ trợ mẫu này.

### 13.2. Chờ không có thời hạn có thể không kết thúc

take_item ở trên có thể chờ mãi nếu không có bên sản xuất. Trong ứng dụng thật, có thể cần:

- Timeout và cách phân biệt hết giờ.
- Tín hiệu shutdown làm các waiter thức dậy.
- Queue có giới hạn dung lượng.
- Chính sách bỏ cuộc hoặc điều phối hủy.
- Bảo đảm không giữ mutex khi thực hiện công việc chậm.

Python queue.Queue và các primitive cấp cao khác thường an toàn hơn tự dựng một queue dùng list cho ứng dụng thực tế.

### 13.3. Thời điểm cần notify

Thông thường cần **thay đổi trạng thái** làm predicate đúng trong phạm vi đồng bộ, rồi notify để luồng đang chờ có cơ hội kiểm tra lại. Nếu phát tín hiệu nhưng không thay đổi dữ liệu hoặc thay đổi dữ liệu không đồng bộ, điều kiện có thể vẫn sai.

Không nên xem notify là “một phần tử công việc đã được giao cho một waiter cụ thể”; condition đại diện cho **thông báo có thể có thay đổi**, predicate mới là nguồn chân lý.

## 14. Thu dọn theo phạm vi trong C++: RAII

**RAII (Resource Acquisition Is Initialization)** liên kết vòng đời tài nguyên với vòng đời một object. Khi object tự động ra khỏi phạm vi, destructor được gọi theo quy tắc ngôn ngữ trong các đường thoát bình thường và stack unwinding do exception.

### 14.1. std::lock_guard quản lý mutex

~~~cpp
#include <mutex>

std::mutex m;
int counter = 0;

void increment() {
    std::lock_guard<std::mutex> guard(m);
    ++counter;
}
~~~

Tạo guard sẽ acquire mutex theo hợp đồng; khi guard ra khỏi scope, destructor release. Không cần tự viết unlock ở mọi đường return/exception. Đây là ý tưởng tương tự Python with nhưng **được gắn với lifetime của đối tượng** trong C++.

### 14.2. std::unique_lock và nhiều tình huống điều khiển

std::unique_lock có thể hỗ trợ defer_lock, try_lock, unlock/relock hoặc chuyển ownership của lock wrapper theo hợp đồng. Nó hữu ích với condition_variable và những trường hợp phải điều khiển lock linh hoạt hơn std::lock_guard.

Nhưng việc dùng unlock thủ công trong lúc dữ liệu chia sẻ chưa nhất quán có thể phá bất biến. Càng linh hoạt càng cần nêu rõ **điểm nào dữ liệu được bảo vệ**.

### 14.3. File và con trỏ quản lý bằng RAII

~~~cpp
#include <fstream>
#include <stdexcept>
#include <string>

std::string first_token(const std::string& path) {
    std::ifstream input(path);
    if (!input.is_open()) {
        throw std::runtime_error("Cannot open file");
    }

    std::string token;
    input >> token;
    return token;
}
~~~

Đối tượng input được hủy khi rời scope, giúp đóng file theo quy tắc thư viện. Tuy nhiên thao tác I/O **có thể báo lỗi hoặc đặt trạng thái lỗi của stream**; nếu bắt buộc bảo đảm flush/durability cho ghi, phải kiểm tra trạng thái và dùng giao thức tương ứng.

### 14.4. Move ownership và tránh double-free

Trong C++, std::unique_ptr biểu diễn quyền sở hữu duy nhất đối với một đối tượng động và có thể **chuyển ownership bằng move**. Các wrapper RAII cho file descriptor thường vô hiệu hóa bản sao và hỗ trợ move để không có hai destructor cùng đóng một descriptor.

Mẫu ý tưởng:

~~~text
Owner A giữ fd=7
        |
        | move quyền sở hữu
        v
Owner B giữ fd=7
Owner A trở thành empty/invalid
        |
        v
Owner B destructor -> close(fd)
~~~

Nếu code cho phép copy tùy ý một wrapper sở hữu duy nhất, hai bản sao có thể cùng đóng một descriptor, gây **double-close** và thậm chí ảnh hưởng tài nguyên mới được cấp lại cùng số fd. Ownership phải được thiết kế ngay tại kiểu dữ liệu.

### 14.5. Giới hạn của RAII

RAII giúp cleanup xác định khi destructor **được gọi**, nhưng vẫn có các trường hợp tiến trình bị kill, crash nặng hoặc hệ thống mất điện khiến destructor không chạy. Destructor cho thao tác I/O cũng không phải chỗ lý tưởng để báo lỗi dễ kiểm soát: **hoạt động commit/flush có thể cần phương thức tường minh** với cơ chế báo lỗi riêng, còn destructor là mạng an toàn thu dọn.

**RAII không thay thế transaction, durability hoặc giao thức phân tán.**

## 15. Java, Go và Rust: ba cách gắn cleanup với vòng đời

Cùng yêu cầu “đảm bảo giải phóng tài nguyên dù lỗi” nhưng các ngôn ngữ có các cơ chế riêng. Hiểu cơ chế giúp tránh sao chép một mẫu code mà không xét ngữ nghĩa thực tế.

### 15.1. Java try-with-resources

Trong Java, một đối tượng thực hiện AutoCloseable có thể được dùng trong **try-with-resources**:

~~~java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;

class Example {
    static String firstLine(String path) throws IOException {
        try (BufferedReader reader =
                 new BufferedReader(new FileReader(path))) {
            return reader.readLine();
        }
    }
}
~~~

Khi rời try do return hoặc exception, Java gọi close theo quy tắc try-with-resources. Nếu có **nhiều resource**, chúng được đóng theo thứ tự ngược với thứ tự khai báo khi đã được khởi tạo thành công.

Nếu cả code trong khối và close ném exception, cơ chế suppressed exceptions của Java cho phép ghi nhận lỗi đóng bổ sung mà không tùy tiện thay thế hoàn toàn lỗi chính. Điều này hữu ích khi chẩn đoán lỗi I/O nhiều tầng.

**Lưu ý:** một API implement AutoCloseable không luôn có cùng ý nghĩa vật lý của close. Đối với đối tượng pool/transaction, phải đọc hợp đồng thư viện.

### 15.2. Go defer

Go có **defer** để đăng ký thao tác thực hiện khi hàm bao quanh trả về:

~~~go
package example

import (
    "io"
    "os"
)

func readAll(path string) ([]byte, error) {
    f, err := os.Open(path)
    if err != nil {
        return nil, err
    }
    defer f.Close()

    return io.ReadAll(f)
}
~~~

defer giúp close được gọi khi hàm kết thúc theo đường bình thường, lỗi return hoặc panic trong những trường hợp unwind phù hợp. Nhưng ví dụ trên **bỏ qua lỗi do Close trả về**; với tác vụ ghi cần biết lỗi flush/close, phải xử lý theo chính sách, không chỉ viết defer rồi xem là xong.

Đặc biệt, defer được thực hiện **khi hàm hiện tại kết thúc**, không phải ngay khi một vòng lặp hoàn thành mỗi lần lặp:

~~~text
for mỗi tệp:
    open tệp
    defer close tệp

# Nếu vòng lặp trong cùng một hàm rất dài:
# nhiều tệp có thể còn mở cho đến khi hàm trả về.
~~~

Một cách khắc phục là đặt thân xử lý mỗi tệp trong **một hàm con** để mỗi lần gọi có phạm vi defer riêng, hoặc đóng đúng thời điểm qua cơ chế tường minh.

### 15.3. Rust ownership và Drop

Rust quản lý tài nguyên thông qua **ownership, borrowing** và trait **Drop**. Với object sở hữu tài nguyên, khi biến ra khỏi scope theo quy tắc bình thường hoặc unwinding thích hợp, quá trình drop có thể giải phóng tài nguyên.

~~~rust
use std::fs::File;
use std::io::{self, Read};

fn read_all(path: &str) -> io::Result<String> {
    let mut file = File::open(path)?;
    let mut text = String::new();
    file.read_to_string(&mut text)?;
    Ok(text)
}
~~~

Tại đường return hoặc operator ?, đối tượng File sẽ được drop theo scope, giúp giải phóng handle. Hệ borrow checker cũng giúp ngăn nhiều kiểu dùng tài nguyên sai vòng đời ở compile time.

Tuy nhiên **Drop không thể tùy tiện trả lỗi tới bên gọi**; nếu việc flush/sync cần báo lỗi rõ, nên dùng phương thức tường minh trước khi rời scope. Rust có chế độ panic abort hoặc các tình huống hủy tiến trình không thực hiện cleanup bằng destructor.

### 15.4. C++ RAII, Java try-with-resources, Go defer và Python with

| Cơ chế | Điểm gắn cleanup | Ưu điểm | Điều phải nhớ |
| --- | --- | --- | --- |
| Python with | Rời context block | Gần nơi acquire, rõ phạm vi | __exit__ có thể suppress exception |
| Python try/finally | Rời try | Linh hoạt cho nhiều tình huống | Phải đặt try ngay sau acquire |
| C++ RAII | Destructor theo scope object | Tự nhiên với ownership và move | Không phải commit/durability |
| Java try-with-resources | Rời try | AutoCloseable, suppressed exception | Đối tượng phải được quản lý đúng |
| Go defer | Hàm chứa defer trả về | Đăng ký cleanup gần acquire | Vòng lặp trong cùng hàm có thể giữ lâu |
| Rust ownership/Drop | Kết thúc lifetime sở hữu | Kiểm soát ownership/borrow mạnh | Drop không báo lỗi commit tùy ý |

**Cơ chế tốt là cơ chế gắn nghĩa vụ giải phóng vào vòng đời**. Tên cú pháp không quan trọng bằng các trường hợp **bị hủy, exception, return sớm, cấp phát thất bại giữa chừng và chuyển quyền sở hữu**.

## 16. Bất đồng bộ (async), hủy tác vụ và cleanup

Khi một chương trình dùng asyncio hoặc một runtime bất đồng bộ, tác vụ có thể bị **cancel** trong lúc đang đợi mạng hoặc lock. Một thiết kế chỉ nghĩ đến return bình thường sẽ dễ bỏ sót cleanup.

### 16.1. async with cho tài nguyên bất đồng bộ

Một tài nguyên có thể cần thao tác mở/đóng bất đồng bộ, ví dụ connection tới dịch vụ mạng hoặc pool:

~~~python
async def use_connection(pool):
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT 1")
~~~

Đây là **mẫu khái niệm của một API pool có async context manager**; tên acquire/fetch phụ thuộc thư viện thực tế. async with gọi quy tắc enter/exit bất đồng bộ; thông thường exit được yêu cầu khi rời khối, kể cả exception/cancellation được chuyển tới phạm vi tương ứng.

Không đồng nghĩa mọi callback đóng kết nối đều **hoàn thành bất kể mọi kiểu hủy**: cleanup bất đồng bộ có thể tiếp tục gặp exception hoặc bị cancel, cần hợp đồng runtime và kỹ thuật phù hợp.

### 16.2. asyncio.Lock

~~~python
import asyncio


class AsyncCounter:
    def __init__(self) -> None:
        self.value = 0
        self.lock = asyncio.Lock()

    async def increment(self) -> int:
        async with self.lock:
            self.value += 1
            return self.value
~~~

asyncio.Lock dành cho **đồng bộ các task trong event loop phù hợp**, không phải mutex liên tiến trình hay giữa nhiều server. Không dùng nó làm bảo đảm an toàn DB giữa nhiều instance.

### 16.3. Cancel giữa lúc giữ tài nguyên

~~~python
import asyncio


async def worker(lock: asyncio.Lock, operation):
    async with lock:
        await operation()
~~~

Nếu task bị cancel khi await operation() và việc hủy được lan truyền theo cơ chế asyncio, async with được yêu cầu thực hiện exit để release lock.

Tuy nhiên nếu operation() bỏ qua cancellation hoặc chặn event loop bằng thao tác blocking, việc hủy có thể không xảy ra kịp thời. Để hệ thống đáng tin cậy, tránh blocking lâu trên event loop và xác định timeout/deadline.

### 16.4. finally có thể chứa await, nhưng phải xét hủy lặp

~~~python
async def work_with_cleanup(resource):
    try:
        return await resource.read()
    finally:
        await resource.aclose()
~~~

Cách viết nhằm gọi cleanup bất đồng bộ dù read lỗi/hủy. Nhưng cleanup **cũng có thể thất bại hoặc bị hủy**. Nếu yêu cầu mạnh hơn, có thể cần giới hạn riêng, shield hoặc một supervisor quản lý vòng đời; những công cụ này có caveat về việc task cleanup có còn chạy sau khi bên gọi bị hủy không.

Không nên khuyên “cứ shield mọi cleanup là xong”: có thể tạo task sống lâu không kiểm soát hoặc ngăn ứng dụng shutdown đúng thời điểm.

### 16.5. Structured concurrency

Một lỗi phổ biến:

~~~python
async def start_bad():
    asyncio.create_task(do_background_work())
    return "done"
~~~

Task nền được tạo và không được lưu/await trong hợp đồng quản lý. Bên gọi có thể tưởng chức năng kết thúc, trong khi tác vụ vẫn chạy, dùng socket/connection hoặc gây exception không được giám sát.

Một ý tưởng của **structured concurrency** là quản lý các task con trong **phạm vi của task cha**; khi cha kết thúc, các task con được chờ/cancel theo chính sách rõ, tránh công việc “mồ côi”.

Trong Python hiện đại có asyncio.TaskGroup ở những phiên bản hỗ trợ:

~~~python
import asyncio


async def run_both(first, second):
    async with asyncio.TaskGroup() as group:
        group.create_task(first())
        group.create_task(second())
~~~

TaskGroup quản lý vòng đời hai task con. Nhưng **không** tự bảo đảm các task con đã dùng đúng transaction, không có tác dụng phụ trùng, hoặc tài nguyên ngoài đã cleanup khi task bị kill cứng.

### 16.6. Async generator và aclosing

Một async generator có thể giữ tài nguyên qua nhiều lần yield. Nếu consumer dừng sớm, cần bảo đảm vòng đời được kết thúc:

~~~python
from contextlib import aclosing


async def consume_first(source):
    async with aclosing(source) as stream:
        async for item in stream:
            return item
    return None
~~~

aclosing yêu cầu gọi aclose của async generator trong phạm vi được quản lý, kể cả khi rời vòng lặp sớm. Nên dùng khi generator có cleanup trong finally hoặc giữ kết nối/stream cần đóng.

## 17. Database connection, transaction và connection pool

Kết nối DB là một **tài nguyên hệ thống**; transaction là **một phạm vi nhất quán nghiệp vụ**. Hai vòng đời có thể liên quan nhưng không đồng nhất.

### 17.1. Đóng connection không giống commit

Một đoạn code:

~~~text
conn = pool.borrow()
update_row(conn)
pool.release(conn)
~~~

chưa đủ để biết dữ liệu đã commit hay rollback. Tùy driver và chế độ autocommit, thay đổi có thể được xử lý khác nhau. Khi dùng transaction tường minh, cần xác định:

~~~text
BEGIN
    kiểm tra tiền điều kiện trong giao dịch
    cập nhật hàng A
    cập nhật hàng B
COMMIT nếu cả hai thành công

ROLLBACK nếu không thể hoàn thành
~~~

**Commit/rollback là một phần tính đúng nghiệp vụ**, không chỉ cleanup. Nếu transaction thất bại hoặc trạng thái chưa được xác nhận, cần báo lỗi/đối soát phù hợp.

### 17.2. Cảnh báo quan trọng với sqlite3 của Python

Trong Python, context manager của sqlite3.Connection quản lý **việc commit/rollback một transaction theo hợp đồng tương ứng**, nhưng **không tự đóng connection** khi rời khối.

Một mẫu thể hiện cả hai phạm vi:

~~~python
import sqlite3
from contextlib import closing


def add_course(path: str, course_id: int, title: str) -> None:
    with closing(sqlite3.connect(path)) as conn:
        with conn:
            conn.execute(
                "INSERT INTO courses(course_id, title) VALUES (?, ?)",
                (course_id, title),
            )
~~~

- with conn liên quan đến phạm vi transaction của sqlite3 và cơ chế commit/rollback theo trạng thái kết nối/chế độ giao dịch.
- with closing(...) yêu cầu conn.close() khi rời phạm vi bên ngoài.
- Dùng placeholder ? tránh tự nối chuỗi SQL với dữ liệu người dùng.

Ví dụ giả định bảng courses đã tồn tại, schema phù hợp và người gọi có quyền ghi. Đây **không** phải đoạn code cần chạy trên dữ liệu thật khi chưa kiểm tra.

Đừng áp một kết luận “with connection luôn đóng connection” cho tất cả driver: **hợp đồng context manager là đặc thù của từng thư viện**.

### 17.3. Connection pool cần reset phiên trước khi tái sử dụng

Khi connection được trả về pool, pool/driver có thể phải rollback transaction còn mở, phục hồi thiết lập session hoặc xác định connection còn hợp lệ trước khi đưa cho người khác. Nếu một request để lại transaction chưa kết thúc, request sau có thể bị ảnh hưởng.

**Không tự đóng kết nối vật lý** nếu thư viện pool yêu cầu return/release để tái sử dụng; và không tự cho rằng release xử lý đủ mọi trạng thái nghiệp vụ nếu chưa đọc hợp đồng.

### 17.4. Mẫu connection được mượn

~~~python
def read_student_count(conn) -> int:
    cursor = conn.execute("SELECT COUNT(*) FROM students")
    row = cursor.fetchone()
    return int(row[0])
~~~

Hàm này **mượn conn** và không quyết định đóng/commit. Bên gọi sở hữu connection:

~~~text
with pool.acquire() as conn:
    count = read_student_count(conn)
~~~

Tên API là ví dụ khái niệm; pool cụ thể có thể hỗ trợ context manager hoặc phải release thủ công. Hợp đồng nên nêu **ai đóng cursor**, connection có autocommit hay transaction, và kết quả có cần snapshot nhất quán không.

### 17.5. Deadlock DB và deadlock mutex không giống hệt

Hai transaction có thể cập nhật hai bản ghi theo thứ tự ngược nhau, tạo vòng chờ lock của DBMS. DBMS có thể phát hiện deadlock, hủy một transaction và trả lỗi. Ứng dụng phải **rollback/retry toàn bộ transaction khi phù hợp**, không giữ nguyên những kết quả tính dựa trên snapshot cũ mà không kiểm tra.

Tương tự mutex, một chiến lược giảm deadlock là cập nhật các tài nguyên theo **thứ tự nhất quán**. Nhưng các engine, mức cô lập và chỉ mục tạo nhiều loại khóa khác nhau; không nên tự suy rằng thứ tự câu SQL ở source là toàn bộ thứ tự khóa vật lý.

## 18. Nhiều tài nguyên một lúc: cleanup từng phần và thứ tự ngược

Một tác vụ có thể mở ba file, mượn DB connection và khóa một cấu trúc dữ liệu. Nếu acquire thứ ba thất bại, hai tài nguyên trước **vẫn phải được giải phóng**.

### 18.1. Vấn đề khi dùng một try quá muộn

~~~python
def unsafe(paths):
    a = open(paths[0], "rb")
    b = open(paths[1], "rb")
    c = open(paths[2], "rb")  # Nếu lỗi, a và b còn mở.
    try:
        return a.read(), b.read(), c.read()
    finally:
        c.close()
        b.close()
        a.close()
~~~

Khối finally chưa được thiết lập cho hai lần acquire đầu. Cần gắn cleanup với **mỗi thành công riêng lẻ**.

### 18.2. contextlib.ExitStack

~~~python
from contextlib import ExitStack


def read_many(paths: list[str]) -> list[bytes]:
    with ExitStack() as stack:
        files = [
            stack.enter_context(open(path, "rb"))
            for path in paths
        ]
        return [file.read() for file in files]
~~~

ExitStack đăng ký cleanup mỗi khi enter_context thành công. Nếu mở tệp tiếp theo thất bại, những context manager đã được đăng ký sẽ thoát theo **thứ tự ngược**.

Một ưu điểm là xử lý được số lượng tài nguyên **chỉ biết khi runtime**, không cần viết nhiều tầng with cố định.

Tuy nhiên read_many giữ toàn bộ nội dung các file trong RAM qua list bytes. Với dữ liệu rất lớn, có thể xử lý streaming thay vì giữ tất cả.

### 18.3. LIFO và thứ tự phụ thuộc

Giả sử tạo một socket, rồi tạo file-like reader bọc socket, rồi tạo một parser dùng reader:

~~~text
Acquire socket
    Acquire reader
        Acquire parser
        Release parser
    Release reader
Release socket
~~~

Thu dọn **ngược thứ tự acquire** giúp các wrapper được dọn trước khi tài nguyên nền bị đóng. Nhưng không phải mọi hệ có cùng ownership; một parser có thể không sở hữu reader và việc release parser có thể chỉ giải phóng buffer nội bộ.

**Thứ tự cleanup đúng phải theo đồ thị phụ thuộc tài nguyên**, không phải chỉ máy móc gọi close ngược trong mọi hoàn cảnh.

### 18.4. AsyncExitStack

Với nhiều tài nguyên có async context manager, Python cung cấp AsyncExitStack:

~~~python
from contextlib import AsyncExitStack


async def read_from_sources(sources):
    async with AsyncExitStack() as stack:
        resources = []
        for source in sources:
            resource = await stack.enter_async_context(source.open())
            resources.append(resource)

        return [await resource.read() for resource in resources]
~~~

Ví dụ giả định source.open() trả async context manager, resource.read() là awaitable. Nếu một lần mở thất bại sau khi một số lần đã thành công, các async exit đã đăng ký sẽ được yêu cầu thực hiện.

Lại cần xét **cancellation trong cleanup** và các lỗi ở tầng network nếu muốn bảo đảm cao hơn.

### 18.5. Cleanup ở phạm vi chứa

Một lớp có thể sở hữu nhiều tài nguyên trong suốt vòng đời dịch vụ, ví dụ listener socket, một pool kết nối, một task supervisor. Khi shutdown:

1. Ngừng nhận request mới.
2. Phát tín hiệu hủy hoặc hoàn thành cho tác vụ đang chạy.
3. Chờ một khoảng grace period có giới hạn.
4. Thu hồi connection/sockets và các task còn lại theo chính sách.
5. Flush/ghi nhận trạng thái cần thiết.
6. Báo mức độ hoàn tất và lỗi.

Đây là **graceful shutdown** ở mức kiến trúc. Không thể luôn thu dọn hoàn hảo khi server bị tắt đột ngột, nhưng một quy trình có thứ tự giúp giảm rủi ro và dễ giám sát.

## 19. Cleanup khi có lỗi: bảo đảm tới đâu là đủ?

Một chương trình có thể gặp lỗi trong **quá trình xử lý chính**, hoặc trong **chính quá trình giải phóng**. Nếu bỏ qua điểm thứ hai, code có thể báo thành công sai hoặc làm mất thông tin chẩn đoán.

### 19.1. Lỗi xử lý và lỗi close xảy ra cùng lúc

Giả sử một parser đang đọc dữ liệu thì ném ValueError, sau đó file.close cũng ném OSError vì lỗi I/O. Cả hai sự kiện quan trọng:

- ValueError cho biết dữ liệu không thỏa đặc tả.
- OSError cho biết quá trình cleanup hoặc ghi buffer có lỗi.

Trong một số cách viết thủ công, exception ở finally có thể làm exception chính bị che khỏi luồng trả lỗi ở cấp cao. Một số ngôn ngữ/framework có cơ chế **suppressed exception** hoặc exception chaining để giữ ngữ cảnh.

**Nguyên tắc thiết kế:** Không tự nuốt mọi lỗi cleanup; cũng không tùy tiện làm mất lỗi chính. Chọn cách ghi nhận và báo lỗi dựa trên khả năng khôi phục và yêu cầu nghiệp vụ.

### 19.2. cleanup nên chịu được việc gọi lại?

Một số API close được thiết kế **idempotent** ở phạm vi object: đóng lại có thể không gây tác dụng thêm. Một số API release lock, semaphore hoặc free vùng nhớ **không chấp nhận** release lần hai.

Ví dụ:

~~~python
import threading

lock = threading.Lock()
lock.acquire()
lock.release()

# Không gọi release lần nữa: không còn sở hữu lock.
~~~

Cách làm an toàn là **gọi release đúng một lần sau acquire thành công**, không phải tự thử gọi lặp rồi bắt lỗi. Với file/socket, dù wrapper nào đó cho phép close lặp, quản lý vòng đời vẫn cần rõ để tránh use-after-close và sai ownership.

### 19.3. Thu dọn không đồng nghĩa hoàn tác tác dụng nghiệp vụ

Nếu server gửi email rồi gặp lỗi khi đóng socket, cleanup socket không thể **thu hồi email đã gửi**. Nếu một transaction DB đã commit, release connection không tự rollback commit đó. Nếu tệp đã bị truncate, close không khôi phục nội dung cũ.

Đặt ba câu hỏi riêng:

1. **Resource cleanup:** Handle/lock/permit đã được trả chưa?
2. **Atomicity/consistency:** Trạng thái dữ liệu có đáp ứng bất biến không?
3. **External effects:** Email, thanh toán hoặc sự kiện có thể đã xảy ra chưa?

Một thiết kế lỗi an toàn phải trả lời từng câu; không dùng một finally để xem như đã giải quyết mọi thứ.

### 19.4. Hành động bù trừ không phải rollback tức thời

Trong workflow phân tán, có khi phải thực hiện **compensating action**, ví dụ hoàn tiền sau khi một giao dịch đã được ghi. Bù trừ cũng là tác dụng phụ có thể thất bại và cần theo dõi/idempotency.

Không có phép đảo tổng quát cho mọi thao tác bên ngoài: một thông báo đã tới người nhận không thể xóa khỏi trí nhớ của họ; một email đã gửi không thể thu hồi đáng tin. Vì vậy nên **giới hạn thời điểm commit các tác dụng không thể đảo ngược** khi kiến trúc cho phép.

### 19.5. Thứ tự shutdown và khả năng hoàn tất

Nếu một dịch vụ nhận SIGTERM, nó có thể có thời gian nhất định để hoàn thành request. Một số môi trường cung cấp grace period trước khi buộc dừng; khoảng thời gian cụ thể phụ thuộc nền tảng/cấu hình.

Quy trình shutdown tốt:

~~~text
Nhận tín hiệu dừng
    |
    v
Ngừng nhận việc mới
    |
    v
Yêu cầu công việc đang chạy hoàn tất/hủy
    |
    v
Chờ với deadline hợp lý
    |
    v
Đóng listener và kết nối còn giữ
    |
    v
Trả pool, flush dữ liệu khi phù hợp
    |
    v
Đóng tài nguyên quản lý và báo trạng thái
~~~

Nếu cleanup vượt deadline, hệ có thể buộc dừng; cần dựa vào transaction, recovery log, lease, timeout để phục hồi đúng. **Một quy trình shutdown không thể thay thế thiết kế chịu sự cố.**

## 20. Kiểm thử tính đúng của thu dọn tài nguyên

Đối với tài nguyên, chỉ kiểm tra **giá trị trả về** chưa đủ. Có thể có một hàm trả đúng nội dung tệp nhưng quên đóng handle, hoặc một hàm xử lý thành công nhưng để lock bị giữ.

### 20.1. Kiểm thử cả đường thành công lẫn đường lỗi

Với một tài nguyên test giả:

~~~python
class FakeResource:
    def __init__(self) -> None:
        self.closed = False
        self.used = False

    def use(self) -> None:
        self.used = True

    def close(self) -> None:
        self.closed = True


def run_task(resource: FakeResource, fail: bool) -> None:
    try:
        resource.use()
        if fail:
            raise ValueError("Lỗi minh họa")
    finally:
        resource.close()


r1 = FakeResource()
run_task(r1, fail=False)
assert r1.used and r1.closed

r2 = FakeResource()
try:
    run_task(r2, fail=True)
except ValueError:
    pass

assert r2.used and r2.closed
~~~

Bộ test xác nhận **cả khi lỗi, close vẫn được gọi**. Nhưng FakeResource chưa mô phỏng lỗi trong close, aliasing hoặc tranh chấp đồng thời. Cần test thêm các tình huống theo mức rủi ro.

### 20.2. Test khi acquire tài nguyên thứ hai thất bại

Một test giá trị cao: tạo hai context manager giả, cái đầu enter thành công, cái sau ném exception. Xác nhận cái đầu được exit đúng một lần:

~~~python
from contextlib import ExitStack


class FakeManager:
    def __init__(self, *, fail_enter=False):
        self.fail_enter = fail_enter
        self.exits = 0

    def __enter__(self):
        if self.fail_enter:
            raise RuntimeError("Không cấp được tài nguyên")
        return self

    def __exit__(self, exc_type, exc, tb):
        self.exits += 1
        return False


first = FakeManager()
second = FakeManager(fail_enter=True)

try:
    with ExitStack() as stack:
        stack.enter_context(first)
        stack.enter_context(second)
except RuntimeError:
    pass

assert first.exits == 1
assert second.exits == 0
~~~

Điểm cần chứng minh: **tài nguyên đã acquire trước đó được trả**, còn tài nguyên chưa cấp thành công không bị release như thể đã sở hữu.

### 20.3. Test lock không còn bị giữ sau exception

~~~python
import threading


lock = threading.Lock()

try:
    with lock:
        raise RuntimeError("Lỗi trong critical section")
except RuntimeError:
    pass

acquired = lock.acquire(blocking=False)
assert acquired
if acquired:
    lock.release()
~~~

Test dùng try-lock để xác nhận sau khi exception rời khối with, lock có thể acquire lại. **Không dùng test này để chứng minh không có deadlock trong mọi lịch trình chạy**; race condition cần những test và lập luận riêng.

### 20.4. Tài nguyên thật cần integration test

Fake giúp kiểm tra **logic gọi close/release**, nhưng không thể thay thế kiểm thử thực tế:

- Mở một tệp tạm và kiểm tra thao tác ghi/đóng trong môi trường tương ứng.
- Tạo kết nối TCP cục bộ với timeout, kiểm tra EOF và các nhánh kết thúc.
- Đo số handle trước/sau một vòng yêu cầu đủ lớn.
- Thử DB pool trong điều kiện concurrency, query lỗi và transaction rollback.
- Thử cancel task khi nó đang giữ lock hoặc connection.
- Thử dừng dịch vụ khi có request đang chạy.

Trong một hệ thử nghiệm, tránh dùng dữ liệu production hoặc phá môi trường người dùng. Đối với tệp quan trọng, ưu tiên tài nguyên test được cô lập với tên/đường dẫn tạm phù hợp.

### 20.5. Không chỉ đo số tài nguyên còn mở tại cuối test

Một chương trình có thể giải phóng tất cả sau 60 giây nhưng trong 1 giây đầu mở **một lượng quá lớn**, gây lỗi trước khi kịp cleanup. Nên đo:

- **Peak active handles/connections**.
- **Thời gian giữ** lock, permit và connection.
- Số request **đang chờ** cấp tài nguyên.
- Tỷ lệ lỗi **acquire/close**.
- Thời gian graceful shutdown và số task còn sống.
- Tốc độ tăng lâu dài của các tài nguyên theo lưu lượng.

Kết quả đúng ở cuối không đủ nếu hệ thống bị **cạn tài nguyên giữa chừng**.

## 21. Phân tích năng lực, tải và áp lực tài nguyên

### 21.1. Định luật Little và lượng công việc đồng thời

Trong một hệ thống ổn định và theo những giả định của lý thuyết hàng đợi, **định luật Little** liên hệ:

\[
L=\lambda W,
\]

với L là số yêu cầu trung bình trong hệ, \(\lambda\) là thông lượng trung bình và W là thời gian trung bình một yêu cầu ở trong hệ.

Nếu mỗi request chiếm **một kết nối DB** trong suốt thời gian xử lý của nó, số connection cần đang được chiếm có thể tăng theo **thời gian giữ kết nối**. Ví dụ:

- Dịch vụ xử lý 100 request/giây.
- Mỗi request giữ connection trung bình 0,05 giây.
- Nhu cầu kết nối đang dùng trung bình xấp xỉ \(100\times0{,}05=5\).

Đây là **giá trị trung bình**, không phải cấu hình pool tối ưu tự động. Cần xét burst, phân phối thời gian xử lý, độ trễ đuôi, giới hạn DB và những request không cần connection.

### 21.2. Thu hẹp thời gian giữ tài nguyên có thể tăng thông lượng

Nếu một request giữ connection 0,5 giây thay vì 0,05 giây, với cùng thông lượng trong ví dụ lý tưởng, lượng connection trung bình đang dùng tăng từ khoảng 5 lên 50. Chuyển những phép tính CPU độc lập ra **ngoài phạm vi borrow** có thể giảm số connection cần đồng thời.

Tuy vậy, nếu các phép tính ấy phải đọc một snapshot nhất quán trong transaction, thu hẹp phạm vi không được phá **đúng đắn nghiệp vụ**. Mọi tối ưu tài nguyên phải giữ tính đúng.

### 21.3. Giới hạn buffer và kích thước dữ liệu

Bài toán tải tệp lên server có thể cần:

- Giới hạn kích thước request.
- Đọc theo khối, tránh nạp toàn bộ vào RAM.
- Tệp tạm hoặc streaming đến nơi lưu phù hợp.
- Timeout, quota và backpressure.
- Cleanup tệp tạm khi upload bị hủy.
- Kiểm tra định dạng và quyền truy cập.

Một cách đọc toàn bộ:

~~~python
payload = request_body.read()
~~~

có thể không thích hợp nếu client gửi vài GB và ứng dụng có RAM giới hạn. Thiết kế streaming giúp giảm bộ nhớ cực đại, nhưng **cũng phải bảo đảm đóng stream và dọn tệp tạm khi lỗi**.

### 21.4. Khóa là tài nguyên có thời gian giữ

Với một mutex bảo vệ cache, một thao tác đọc nhanh có thể giữ khóa trong thời gian rất ngắn; nếu code vô tình gọi database trong critical section, thời gian giữ có thể tăng hàng nghìn lần.

Các chỉ số gồm **lock hold time**, **wait time**, **contention rate** và số lần timeout. Cũng nên xem phân phối (p95, p99) thay vì chỉ trung bình: một số lần giữ khóa rất lâu có thể gây nghẽn cho nhiều tác vụ.

### 21.5. Quota là một phần giao thức an toàn

Khi đối mặt với đầu vào không tin cậy, cần quy định:

- Tối đa bao nhiêu socket đồng thời?
- Một client được mở bao nhiêu luồng tải?
- Frame mạng tối đa bao nhiêu bytes?
- Một request được giữ DB connection bao lâu?
- Có bao nhiêu tác vụ được xếp hàng?
- Nếu giới hạn bị chạm, hệ thống trả mã lỗi hay chờ?

**Giới hạn** là một phần của thiết kế chống cạn tài nguyên. Tăng tài nguyên mà không đặt quota có thể khiến hệ thống vẫn dễ bị quá tải bởi nguồn dữ liệu hoặc hành vi bên ngoài.

## 22. Tình huống thực tế: dịch vụ nhận bài tập và trả kết quả

Giả sử một nền tảng học tập có endpoint nhận tệp bài làm, lưu metadata vào DB và gửi thông điệp cho worker chấm bài. Trong một yêu cầu, ứng dụng có thể cần:

1. Một socket HTTP do web server/framework quản lý.
2. Một stream đọc dữ liệu upload.
3. Một tệp tạm để nhận nội dung.
4. Một connection DB từ pool và transaction ghi metadata.
5. Một producer gửi message sang queue.
6. Một semaphore để giới hạn số upload đang chạy.

### 22.1. Quyền sở hữu theo từng lớp

| Tài nguyên | Chủ sở hữu thích hợp | Khi nào giải phóng |
| --- | --- | --- |
| Socket HTTP được framework nhận | Web server/framework | Khi request/connection kết thúc theo giao thức |
| Request stream | Framework hoặc handler theo hợp đồng | Khi đọc xong/hủy request |
| Temporary file | Handler/job quản lý upload | Sau khi chuyển vào kho bền vững hoặc khi lỗi |
| DB connection pool | Pool; handler mượn | Sau transaction và trước khi request hoàn tất |
| Message producer | Dịch vụ hoặc pool riêng | Theo vòng đời producer, không tự đóng mỗi lần nếu chia sẻ |
| Semaphore permit | Bộ giới hạn ở handler | Khi hết vùng upload cần giới hạn |

Không có quy tắc “một hàm nhận reference thì phải close” áp dụng cho toàn bộ danh sách. **Chủ sở hữu của từng resource khác nhau**.

### 22.2. Dòng xử lý lý tưởng hóa

~~~text
REQUEST ARRIVES
    |
    v
Kiểm tra quyền + giới hạn kích thước
    |
    v
Acquire upload permit
    |
    v
Mở tệp tạm -> stream theo khối -> kiểm tra dữ liệu
    |
    v
Đưa tệp sang nơi lưu bền vững theo giao thức
    |
    v
Borrow DB connection
    |
    v
BEGIN -> ghi metadata -> COMMIT
    |
    v
Tạo/đẩy yêu cầu chấm bài theo quy tắc tin cậy
    |
    v
Trả kết quả cho người dùng
    |
    v
Release connection / tệp tạm / permit theo ownership
~~~

Sơ đồ mô tả các bước logic, **không tự bảo đảm tất cả nguyên tử như một transaction duy nhất**. Đặc biệt, lưu tệp vào object storage, commit DB và phát message thường thuộc **những hệ thống khác nhau**.

### 22.3. Những lỗi phải phân biệt

- **Upload vượt quota:** Không tiếp tục giữ dữ liệu không kiểm soát; trả lỗi phù hợp, dọn phần tạm theo hợp đồng.
- **Client ngắt kết nối:** Handler phải biết cancel/EOF và cleanup stream/tệp tạm.
- **Không ghi được tệp:** Không báo bài đã lưu; dọn tài nguyên đã acquire.
- **DB timeout:** Không giữ connection mãi; xác định transaction đã commit hay chưa nếu phản hồi không rõ.
- **Queue không truy cập được:** Không mặc nhiên báo chấm bài đã được xếp hàng; cần cơ chế lưu ý định bền vững hoặc retry.
- **Worker chấm bài nhận cùng message hai lần:** Phải có idempotency của job/chấm bài.
- **Server bị kill:** Cleanup trong mã có thể không chạy; cần dọn tệp tạm tồn dư và job chưa hoàn tất theo chính sách recovery.

### 22.4. Transactional outbox: một phương án cho ranh giới DB và queue

Nếu muốn bảo đảm một record đã commit sẽ có **ý định phát sự kiện** được lưu bền trong cùng DB transaction, có thể áp dụng mô hình **transactional outbox**:

~~~text
BEGIN DB transaction
    lưu metadata bài nộp
    lưu outbox event SubmissionCreated
COMMIT

Một worker riêng:
    đọc outbox đã commit
    phát message
    đánh dấu trạng thái phát theo chính sách
~~~

Mẫu này giảm nguy cơ **DB commit thành công nhưng process chết trước khi lưu ý định gửi message**, nếu cả metadata và outbox ở cùng phạm vi transaction đúng.

Tuy vậy, worker phát message có thể bị crash sau khi gửi nhưng trước khi đánh dấu outbox, khiến message được gửi **lặp lại**. Bên nhận phải có cơ chế idempotent/dedup phù hợp. Outbox không tự cam kết exactly-once end-to-end.

### 22.5. Quy trình phục hồi sau crash

Một hệ thống đáng tin cần xử lý tài nguyên không thể cleanup kịp:

- Tệp tạm có **tuổi thọ/TTL** và cơ chế dọn tồn dư khi chắc chắn không còn được sử dụng.
- Job có **ID ổn định** và trạng thái bền, để phát hiện retry/trùng.
- DB có transaction và ràng buộc trạng thái.
- Queue có cơ chế xác nhận/đặt lại nhiệm vụ khi worker chết.
- Object storage/tệp đã lưu có chính sách đối soát với DB.
- Các cleanup job cũng cần quyền tối thiểu, quota và giám sát.

Các chi tiết phụ thuộc dịch vụ thực tế. **Một finally không thể thay thế cơ chế phục hồi sau process crash hoặc phân tán.**

## 23. Quy trình thiết kế vòng đời tài nguyên cho một chức năng

Một chức năng mới có thể áp dụng quy trình dưới đây ngay từ lúc thiết kế, thay vì đợi production báo lỗi cạn handle.

**Bước 1 — Liệt kê mọi tài nguyên.** Không chỉ RAM: file, socket, DB connection, transaction, mutex, semaphore permit, subprocess, timer, subscription, tệp tạm, cache và khả năng ghi ra bên ngoài.

**Bước 2 — Xác định chủ sở hữu.** Tài nguyên do hàm hiện tại tạo, được mượn từ bên gọi hay được chuyển quyền sang một thành phần khác? Ai có quyền close/release? Tránh hai chủ cùng nghĩ mình phải đóng hoặc không ai nhận trách nhiệm.

**Bước 3 — Xác định chính xác thời điểm acquire.** Nếu có thể dùng dữ liệu từ cache trước, có cần mượn DB connection ngay đầu request không? Thu hẹp thời gian giữ tài nguyên nếu không phá giao dịch.

**Bước 4 — Gắn cleanup ngay sau acquire thành công.** Với Python, ưu tiên with/async with/ExitStack; với C++ dùng RAII; Java dùng try-with-resources; Go dùng defer đúng phạm vi; Rust dùng ownership và Drop phù hợp.

**Bước 5 — Xác định khi acquire từng phần thất bại.** Nếu file A đã mở nhưng mở file B lỗi, A vẫn phải đóng. Nếu đã giữ semaphore mà không mượn được connection, phải trả permit.

**Bước 6 — Xác định đường lỗi và hủy.** Có return sớm, exception, timeout, cancel, EOF, retry hoặc shutdown không? Mỗi đường có cleanup tương ứng hay không?

**Bước 7 — Nêu ranh giới commit của dữ liệu.** Đóng file khác fsync; trả connection khác commit; đóng socket khác xác nhận lệnh đã xử lý. Định nghĩa mức thành công từng thao tác.

**Bước 8 — Xác định thứ tự giải phóng.** Resource wrapper thường giải phóng trước resource nền; lock phải nhả sau khi dữ liệu trong critical section đạt bất biến; transaction cần kết thúc trước khi connection về pool.

**Bước 9 — Đặt timeout/deadline/quota.** Một lần chờ cấp lock, pool hoặc socket có thể treo; đặt giới hạn phù hợp, số retry và chính sách backpressure. Timeout phải được xử lý như **một nhánh thất bại**, không phải giả định tài nguyên đã được giải phóng.

**Bước 10 — Xét đồng thời.** Tài nguyên có được chia sẻ giữa threads, tasks, processes hoặc máy không? Một mutex trong tiến trình có đủ phạm vi không? Có deadlock do thứ tự acquire khác nhau không?

**Bước 11 — Thiết kế giám sát.** Đếm active handle, connection checked-out, lock wait time, pending queue, cleanup errors và tài nguyên tồn dư sau restart.

**Bước 12 — Kiểm thử trên cả đường thành công và lỗi.** Gây lỗi sau từng mốc acquire, test partial initialization, timeouts, cancel, nhiều request đồng thời và graceful shutdown.

**Bước 13 — Chuẩn bị recovery.** Vì chương trình có thể bị kill/mất điện, những tài nguyên hay trạng thái bên ngoài nào phải có lease, TTL, transaction log, sweeper hoặc cơ chế đối soát?

**Bước 14 — Tài liệu hóa hợp đồng API.** Ví dụ: “Hàm nhận file đang mở chỉ mượn, không đóng”; “Hàm trả một context manager, bên gọi phải dùng with”; “Mỗi request phải release connection về pool”; “Trả thành công chỉ sau khi DB commit”.

### 23.1. Mẫu hợp đồng quản lý tài nguyên

~~~text
Resource:
  Loại tài nguyên:
  Hệ thống cấp phát:
  Giới hạn/quota:

Ownership:
  Ai acquire:
  Ai sở hữu:
  Có được borrow không:
  Khi nào transfer ownership:

Lifecycle:
  Khi acquire:
  Phạm vi use:
  Khi release:
  Thứ tự giải phóng:
  Release có thể báo lỗi không:

Failure paths:
  Acquire thất bại:
  Use thất bại:
  Timeout:
  Cancellation:
  Process crash:

Correctness:
  Bất biến cần giữ:
  Trạng thái commit/rollback:
  Retry và idempotency:
  Quy tắc đồng thời:

Observability:
  Metric:
  Log/event:
  Test thành công:
  Test lỗi và recovery:
~~~

Mẫu này hữu ích cả với một hàm đọc tệp nhỏ và một dịch vụ xử lý hàng trăm kết nối. Mục tiêu không phải tạo nhiều tài liệu hình thức, mà là **không để các câu hỏi sống còn của vòng đời bị bỏ trống**.

### 23.2. Thứ tự ưu tiên khi xử lý sự cố cạn tài nguyên

Nếu một dịch vụ mới xuất hiện lỗi “too many open files” hoặc “connection pool exhausted”, có thể:

1. Xác nhận **loại tài nguyên thật sự bị cạn** và giới hạn hiện hành.
2. Quan sát xu hướng tài nguyên đang mở theo thời gian/request.
3. Xác định nơi acquire và nơi cleanup trong đường thành công/lỗi.
4. Đặt chỉ số đo **active, pending, hold time** theo thành phần.
5. Kiểm tra các nhánh timeout/cancel/retry/exception và partial acquisition.
6. Sửa ownership, scope hoặc backpressure; kiểm thử trên tải tương tự.
7. Chỉ sau đó cân nhắc tăng quota/pool size dựa trên năng lực hệ thống.

Không nên chỉ tăng số file descriptor tối đa rồi kết luận đã sửa rò rỉ. Nhưng cũng không nên quy tất cả tình huống đạt giới hạn là leak: **tải đồng thời thật sự tăng** có thể đòi thêm năng lực hoặc giới hạn công việc.

## 24. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai hoặc thiếu | Cách hiểu đúng |
| --- | --- | --- |
| “Có GC nên không cần đóng file/socket” | GC xử lý bộ nhớ, thời điểm finalization có thể trễ | Đóng bằng scope/ownership rõ ràng |
| “Chỉ cần close sau return” | Code sau return không được thực thi | Dùng with, finally hoặc RAII |
| “finally chỉ chạy nếu không có exception” | finally dành cho cả đường exception thông thường | Vẫn phải xét kill/crash và lỗi trong finally |
| “Mở nhiều tài nguyên rồi đặt một try là đủ” | Acquire thứ hai có thể lỗi trước khi vào try | Gắn cleanup sau từng lần acquire, dùng ExitStack |
| “File đã close thì dữ liệu chắc chắn bền qua mất điện” | Close khác flush/fsync/durability | Chọn cam kết ghi theo hệ điều hành và FS |
| “Mode w không ảnh hưởng tệp cũ trước khi write” | Có thể truncate ngay khi mở | Chọn mode đúng; cân nhắc temp + replace |
| “Socket recv(4096) chắc chắn trả một thông điệp hoàn chỉnh” | TCP là byte stream | Dùng framing và vòng đọc đủ dữ liệu |
| “sendall thành công nghĩa là bên nhận xử lý nghiệp vụ thành công” | Chỉ có cam kết gửi bytes theo API, không phải commit từ server | Cần phản hồi ở tầng ứng dụng |
| “Timeout nghĩa là lệnh chưa được xử lý” | Phản hồi có thể mất sau khi phía kia đã commit | Dùng ID yêu cầu, đối soát, idempotency |
| “Đóng socket xóa ngay mọi trạng thái TCP” | TCP có quá trình kết thúc và trạng thái kernel | Phân biệt handle và giao thức |
| “TIME_WAIT luôn là leak” | Đây có thể là trạng thái TCP bình thường | Đọc xu hướng, loại kết nối, lưu lượng |
| “Mọi lock release lặp đều an toàn” | Release lock/semaphore sai có thể báo lỗi hoặc phá đồng bộ | Chỉ release sau acquire thành công |
| “with lock bảo vệ mọi tiến trình” | Lock trong tiến trình có phạm vi giới hạn | Dùng cơ chế đồng bộ đúng phạm vi |
| “GIL làm counter += 1 luôn an toàn nghiệp vụ” | Nhiều bước vẫn cần đồng bộ, tùy runtime | Dùng lock/atomic/transaction phù hợp |
| “Cứ giữ mutex khi gọi API sẽ an toàn hơn” | I/O chậm làm tăng contention và deadlock | Thu hẹp critical section nếu ngữ nghĩa cho phép |
| “Đổi Lock thành RLock giải quyết mọi deadlock” | RLock không giải chu trình giữa nhiều khóa | Phân tích thứ tự acquire và đồ thị chờ |
| “Semaphore 5 đồng nghĩa mutual exclusion” | Cho phép tới 5 tác vụ cùng vào | Dùng mutex khi cần độc quyền |
| “notify là điều kiện đã đúng vĩnh viễn” | Condition cần kiểm tra lại predicate | Dùng wait_for/vòng while theo giao thức |
| “Trả DB connection về pool nghĩa là transaction đã commit” | Transaction và connection có vòng đời khác | Kết thúc transaction tường minh |
| “with sqlite3.connect sẽ tự close connection” | Context manager sqlite3 có trọng tâm transaction, không đóng | Dùng closing/close ở phạm vi sở hữu |
| “async with bảo đảm cleanup bất kể process kill” | Cleanup cần runtime chạy và có thể bị cancel/lỗi | Thiết kế cancellation và recovery |
| “Tạo task nền rồi return là đã hoàn thành” | Task có thể còn sống hoặc lỗi không được giám sát | Quản lý task bằng structured concurrency/supervisor |
| “RAII là bằng chứng đã commit dữ liệu bền vững” | Destructor chủ yếu giải phóng, lỗi commit cần báo tường minh | Tách cleanup và dữ liệu bền |
| “Chỉ kiểm tra return value là đã test cleanup” | Handle/lock có thể vẫn mở dù return đúng | Test trạng thái release và lỗi ở mọi điểm |
| “Tăng pool size là cách sửa mọi timeout” | Có thể làm quá tải DB và giữ nguyên leak | Đo hold time, leak, throughput và năng lực |
| “Resource cleanup đồng nghĩa rollback mọi hiệu ứng” | Email, thanh toán, commit có thể không đảo ngược | Thiết kế transaction, idempotency, compensation |

## 25. Bài tập thực hành và hướng giải

### Bài tập 1 — Tìm lỗi trong hàm đọc tệp

Cho:

~~~python
def read_first(path):
    f = open(path, "r", encoding="utf-8")
    text = f.read()
    if not text:
        return "EMPTY"
    f.close()
    return text
~~~

Hàm có thể rò tài nguyên ở đâu? Hãy sửa.

**Đáp án:** Nếu file rỗng thì return "EMPTY" trước close. Nếu read ném exception, close cũng bị bỏ qua. Sửa bằng:

~~~python
def read_first_safe(path):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
        return text if text else "EMPTY"
~~~

Phạm vi with yêu cầu close dù return sớm hoặc exception Python thông thường.

### Bài tập 2 — Hai tệp và lỗi cấp tài nguyên thứ hai

Cho:

~~~python
a = open("first.txt", "r", encoding="utf-8")
b = open("second.txt", "r", encoding="utf-8")
try:
    print(a.read(), b.read())
finally:
    b.close()
    a.close()
~~~

Nếu open second.txt lỗi, điều gì xảy ra?

**Đáp án:** Chương trình chưa bước vào try/finally, nên **a có thể còn mở**. Dùng with lồng nhau hoặc ExitStack. Ví dụ:

~~~python
with open("first.txt", "r", encoding="utf-8") as a:
    with open("second.txt", "r", encoding="utf-8") as b:
        print(a.read(), b.read())
~~~

Nếu open thứ hai lỗi, khối with của a vẫn thực hiện exit/close.

### Bài tập 3 — Handle đã được đóng nhưng còn alias

~~~python
f = open("lesson.txt", "r", encoding="utf-8")
g = f
f.close()
~~~

Có thể tiếp tục dùng g.readline() không?

**Đáp án:** Không theo hợp đồng file còn mở. f và g cùng trỏ một đối tượng file; đóng qua f khiến đối tượng bị đóng. Có thể nhận exception khi đọc qua g. **Alias không tự có một tài nguyên độc lập**.

### Bài tập 4 — Phân biệt flush, fsync và close

Một ứng dụng ghi nội dung tệp cấu hình rồi close, sau đó báo “chắc chắn sống sót qua mất điện”. Nhận định có được bảo đảm không?

**Đáp án:** Không. Close có thể flush buffer của file object nhưng không mặc nhiên cam kết dữ liệu đã bền vững trên thiết bị trong mọi hệ. Nếu yêu cầu durability cao, cần cơ chế flush/fsync và quy tắc cập nhật tên/metadata phù hợp nền tảng; đồng thời vẫn cần tính nhất quán, sao lưu hoặc giao thức recovery theo yêu cầu.

### Bài tập 5 — TCP recv một lần

Client dự kiến nhận một thông điệp 10.000 bytes nhưng gọi recv(10000) đúng một lần và nhận 900 bytes. Có thể kết luận server chỉ gửi 900 bytes không?

**Đáp án:** Không. TCP là byte stream; recv có thể trả ít hơn số bytes yêu cầu dù dữ liệu còn đang đến. Cần một giao thức framing và vòng nhận tới khi đủ bytes hoặc gặp EOF/lỗi/deadline.

### Bài tập 6 — sendall và lỗi sau một phần truyền

Một client gửi lệnh thanh toán bằng sendall, gặp timeout rồi muốn gửi lại ngay. Điều gì có thể sai?

**Đáp án:** sendall/timeout không cho biết chắc server đã nhận và xử lý đến đâu. Lần đầu có thể đã commit thanh toán, retry tạo thanh toán thứ hai. Cần idempotency key, cơ chế đối soát trạng thái giao dịch và policy retry. Đóng socket cũ trước khi retry là cần nhưng **không tự giải quyết trùng tác dụng nghiệp vụ**.

### Bài tập 7 — Lock và exception

~~~python
lock.acquire()
state["balance"] -= 10
validate()
lock.release()
~~~

Nếu validate() ném exception, hậu quả gì?

**Đáp án:** Lock không được release, tác vụ khác có thể bị chặn; state có thể đã bị sửa trước khi validation hoàn thành. Dùng with lock/try-finally để bảo đảm release; đồng thời xem lại thứ tự **validate trước khi sửa trạng thái** hoặc dùng transaction/rollback tương ứng để giữ bất biến nghiệp vụ.

### Bài tập 8 — Acquire timeout

Một hàm gọi lock.acquire(timeout=1) và kết quả trả False. Có được gọi lock.release() trong finally không?

**Đáp án:** Không. Hàm không acquire được lock nên không được release như thể mình sở hữu nó. Cần ghi nhận acquired và chỉ release nếu True. Các API lock có những hợp đồng riêng, nhưng mẫu ownership này là nguyên tắc chung.

### Bài tập 9 — Hai khóa và deadlock

Thread A lấy lock X rồi chờ Y; Thread B lấy Y rồi chờ X. Vì sao chương trình có thể treo? Nêu một phương án phòng tránh.

**Đáp án:** Hai luồng có thể hình thành chu trình chờ tài nguyên. Một giải pháp là mọi luồng acquire các khóa theo **thứ tự toàn cục X rồi Y** và release ngược. Ngoài ra có thể dùng try-lock có timeout, thay đổi kiến trúc hoặc giảm nhu cầu giữ nhiều khóa cùng lúc.

### Bài tập 10 — Semaphore không phải mutex

Một semaphore có giá trị ban đầu là 4. Có thể có bao nhiêu tác vụ trong vùng được giới hạn cùng lúc? Nó có ngăn hai tác vụ đồng thời sửa sai một biến toàn cục không?

**Đáp án:** Tối đa 4 tác vụ giữ permit trong điều kiện đúng hợp đồng. **Không** tự bảo vệ cập nhật độc quyền, vì vẫn có thể có nhiều tác vụ vào cùng lúc. Nếu cần một thao tác đọc–sửa–ghi không chồng lấn, dùng mutex/atomic tương ứng.

### Bài tập 11 — Condition variable

Một consumer được notify nhưng khi thức dậy queue vẫn rỗng. Đó có nhất thiết là lỗi của condition không?

**Đáp án:** Không. Consumer cần kiểm tra lại predicate theo vòng while hoặc wait_for; có thể có spurious wakeup hoặc consumer khác đã lấy phần tử trước. Notify chỉ báo **có khả năng điều kiện thay đổi**, không cam kết một item dành riêng.

### Bài tập 12 — Go defer trong vòng lặp

Một hàm Go xử lý 10.000 file, với mỗi file gọi os.Open và defer f.Close ngay trong cùng vòng lặp của một hàm. Tại sao vẫn có thể cạn descriptor dù đã viết defer?

**Đáp án:** Các defer được thực hiện khi **hàm chứa defer** trở về, không phải ngay cuối mỗi lượt lặp. Trong lúc vòng lặp còn chạy, nhiều file có thể vẫn mở. Dùng hàm con xử lý từng file với defer riêng, hoặc close sau mỗi lượt theo đúng hợp đồng.

### Bài tập 13 — SQLite context manager

Trong Python, có thể kết luận with sqlite3.connect(path) as conn sẽ **đóng** conn khi rời with không?

**Đáp án:** Không. Với sqlite3.Connection, context manager liên quan đến commit/rollback của transaction theo quy tắc thư viện; nó **không tự close connection**. Cần conn.close() hoặc contextlib.closing ở phạm vi sở hữu.

### Bài tập 14 — Async cancellation

Một task asyncio đang chạy trong async with lock và bị cancel khi await một phép I/O. Với cơ chế hủy Python thông thường, điều gì giúp lock được release? Có trường hợp nào vẫn cần xem xét?

**Đáp án:** Exit của async context manager được thực hiện khi task thoát khối do cancellation được lan truyền đúng cách, giúp release lock. Nhưng cleanup bất đồng bộ có thể bị lỗi/hủy lại; thao tác blocking hoặc code nuốt cancellation có thể cản task dừng; process kill không chạy cleanup. Cần deadline và chính sách shutdown/recovery.

### Bài tập 15 — Connection pool

Pool có 8 kết nối, mỗi request mượn một connection rồi gọi API ngoài mất 5 giây mới trả connection. Có vấn đề gì? Hướng cải thiện?

**Đáp án:** Pool chỉ phục vụ tối đa khoảng 8 request đang giữ connection; request khác có thể phải chờ hoặc timeout dù không dùng DB trong 5 giây gọi API. Nếu nghiệp vụ cho phép, kết thúc transaction và trả connection **trước khi gọi API ngoài**, sau đó mượn lại khi cần. Nếu bắt buộc tính nhất quán liên tục, phải thiết kế workflow/transaction khác; không tự rời transaction giữa chừng.

### Bài tập 16 — Quy mô và định luật Little

Một tác vụ giữ connection trong 0,1 giây trung bình; dịch vụ xử lý 200 yêu cầu/giây. Theo mô hình ổn định mỗi yêu cầu dùng một connection trong khoảng đó, số kết nối bận trung bình xấp xỉ bao nhiêu?

**Đáp án:**

\[
L=\lambda W=200\times0{,}1=20.
\]

Khoảng 20 kết nối bận **trung bình**. Đây không phải pool size tối ưu mặc định; cần xét burst, thời gian đuôi, lỗi, giao dịch và giới hạn DB.

### Bài tập 17 — Tệp tạm sau request bị hủy

Một API upload ghi tệp tạm rồi nhận cancellation. Nếu cleanup trong finally được thực hiện, vấn đề đã giải quyết triệt để chưa?

**Đáp án:** Chưa. finally giúp ở những lần hủy được runtime xử lý bình thường. Nhưng process crash/kill có thể để lại tệp tạm. Cần TTL hoặc sweeper được thiết kế an toàn, gắn ID trạng thái để tránh xóa nhầm tệp vẫn đang được dùng và chính sách đối soát nơi lưu bền vững.

### Bài tập 18 — Phân biệt cleanup và commit

Một request đã ghi transaction DB thành công, sau đó không đóng được socket gửi response. Có thể rollback chỉ bằng socket.close() không? Có được kết luận nghiệp vụ chưa xảy ra không?

**Đáp án:** Không. Transaction đã commit theo giả định bài toán; socket.close không đảo commit. Client có thể không nhận được phản hồi và retry, do đó cần request ID/idempotency và truy vấn trạng thái. Cleanup socket và tính đúng transaction là hai trách nhiệm khác nhau.

### Bài tập 19 — Lập kế hoạch nhiều tài nguyên

Một hàm cần acquire semaphore, mở file, mượn DB connection; sau đó có thể gặp exception ở bất kỳ bước nào. Hãy mô tả thứ tự cleanup hợp lý và cách thể hiện trong Python.

**Hướng giải:** Gắn cleanup cho mỗi acquire thành công ngay tại điểm cấp; dùng với semaphore, với file, context manager pool phù hợp hoặc ExitStack nếu số lượng động. Thường cleanup theo thứ tự ngược (connection, file, permit) sau khi kết thúc transaction theo chính sách. Không release connection/permit nếu acquire thất bại; không xem release là commit.

### Bài tập 20 — Tìm nguyên nhân lỗi cạn descriptor

Sau 100.000 yêu cầu, dịch vụ tăng từ 100 descriptor lên 10.000, trong khi không có nhiều request đang chạy. Những bước điều tra nào hữu ích?

**Gợi ý:** Đo descriptor theo thời gian và từng loại tài nguyên; kiểm tra nơi mở socket/file, các nhánh exception/timeout/retry/cancel, những wrapper giữ tham chiếu và các task nền không được quản lý. Thử một workload lặp có đo handle trước/sau. Không chỉ tăng giới hạn OS; xác định đó là leak hay tải thật bằng dữ liệu quan sát.

## 26. Tổng kết

**Tệp, socket, khóa, semaphore và kết nối DB** đều là những tài nguyên có **giới hạn, vòng đời và hợp đồng sở hữu**. Một chương trình đúng không chỉ tính ra kết quả mà còn phải **thu hồi những gì đã chiếm** theo đúng quy tắc, kể cả khi xảy ra ngoại lệ, timeout, cancellation hoặc thất bại khi cấp nhiều tài nguyên.

Các nguyên tắc thực hành:

- **Mỗi acquire thành công phải có đường release tương ứng.** Gắn cleanup sát điểm acquire bằng with, finally, ExitStack, RAII, try-with-resources, defer hoặc ownership/Drop phù hợp ngôn ngữ.
- **Phân biệt owned, borrowed và transferred.** Không đóng tài nguyên của bên gọi nếu chỉ mượn; không trả một handle đã bị đóng như thể nó vẫn đang dùng được.
- **Xác định rõ giới hạn của cleanup.** GC không thay thế đóng kịp thời; file.close khác fsync/durability; trả connection khác commit; socket.close khác xác nhận tác vụ mạng đã được xử lý.
- **Giữ lock và permit trong phạm vi nhỏ nhất hợp lệ.** Không release nếu chưa acquire; tránh giữ khóa khi chờ I/O chậm; phân tích deadlock, starvation và thứ tự acquire.
- **Tôn trọng bản chất TCP là byte stream.** Một recv không đồng nghĩa một thông điệp; phải có framing, timeout/deadline và kích thước tối đa.
- **Xử lý hủy và lỗi ở mọi bước.** Async với cancellation, retry và graceful shutdown đều cần chính sách cleanup; process kill vẫn đòi cơ chế recovery bên ngoài.
- **Đo và đặt hạn mức.** Quan sát active handles, time-in-use, queue, lock contention và lỗi acquire; giới hạn concurrent work để tránh rò rỉ hoặc quá tải lan truyền.
- **Kiểm thử trên đường lỗi.** Không chỉ kiểm tra giá trị trả; cần chứng minh tệp được đóng, lock được nhả, connection được trả, transaction có trạng thái đúng và tác dụng ngoài không bị phát trùng.

Câu hỏi thiết kế nên thành thói quen: **“Tài nguyên này ai cấp, ai sở hữu, được giữ đến lúc nào, ai giải phóng, điều gì xảy ra nếu bước tiếp theo thất bại, và làm sao chứng minh trạng thái cuối đúng?”** Trả lời rõ những câu hỏi đó là nền tảng để chương trình vận hành an toàn, ổn định và đáng tin cậy trên hệ điều hành, mạng và cơ sở dữ liệu thực tế.