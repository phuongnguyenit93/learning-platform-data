# I/O có đệm, chặn, không chặn và bất đồng bộ

## 1. Một lời gọi I/O thực sự làm gì?

Một chương trình có thể tính toán rất nhanh trên thanh ghi, cache hoặc RAM, nhưng để đọc tệp, nhận gói tin, ghi log hay gửi kết quả qua mạng, nó phải tương tác với **thiết bị hoặc một thành phần khác**. Những hoạt động này thường được gọi chung là **I/O (Input/Output)**.

Hãy xét:

~~~python
data = connection.recv(1024)
process(data)
~~~

Mã trông như hai câu lệnh tuần tự, nhưng thời điểm `recv` trả về phụ thuộc trạng thái kết nối, dữ liệu đã đến hay chưa, chế độ socket, timeout và cách hệ điều hành thực hiện lời gọi. Dòng `process(data)` có thể chạy ngay, phải chờ lâu, hoặc không chạy do lỗi.

Một ví dụ khác:

~~~python
with open("result.txt", "w", encoding="utf-8") as file:
    file.write("Hoàn thành\n")
~~~

Hàm `write` có thể chỉ đưa chuỗi đã mã hóa vào **bộ đệm của thư viện**; khi thoát khối `with`, dữ liệu được đẩy tiếp xuống tầng dưới và tệp được đóng. Nhưng việc thoát khối bình thường **không tự chứng minh dữ liệu đã được ghi bền vững lên thiết bị lưu trữ** nếu mất điện ngay sau đó.

Bốn khái niệm thường xuất hiện cùng nhau nhưng phải **phân biệt rõ**:

1. **I/O có đệm (buffered I/O):** dữ liệu được giữ tạm ở một hay nhiều bộ đệm để gom, tái sử dụng hoặc điều hòa tốc độ.
2. **I/O chặn (blocking I/O):** thao tác gọi có thể phải chờ cho điều kiện hoàn tất mà API quy định, trước khi trả quyền điều khiển về cho mã gọi.
3. **I/O không chặn (non-blocking I/O):** thao tác được thiết kế để không đợi một điều kiện sẵn sàng cụ thể; khi chưa thể tiến hành, nó thường báo trạng thái *would block* hoặc kết quả chưa đủ.
4. **I/O bất đồng bộ (asynchronous I/O):** chương trình bắt đầu/cấu hình công việc I/O rồi nhận kết quả tại một thời điểm sau qua callback, future, sự kiện hoàn tất hoặc một cơ chế tương tự.

**Điểm mấu chốt:** *có đệm*, *chặn*, *không chặn* và *bất đồng bộ* **không phải bốn nhãn loại trừ nhau**. Chúng nói tới các khía cạnh khác nhau: **đường đi dữ liệu**, **hành vi chờ**, **cách báo kết quả**.

Bài nằm trong chương **Hệ điều hành** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Kiến thức kết nối cách chương trình thực thi với cấu trúc dữ liệu, độ phức tạp, bộ nhớ, mạng, file system, cơ sở dữ liệu và thiết kế dịch vụ thực tế.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt các bộ đệm **ứng dụng/thư viện**, **kernel**, **page cache** và **thiết bị**.
- Giải thích một lời gọi `read/recv/write/send` có thể chờ, trả ít byte hơn yêu cầu, báo EOF hoặc lỗi.
- Phân biệt **blocking** với **non-blocking**, **readiness notification** với **completion notification**.
- Đọc và giải thích trạng thái `EAGAIN`/`EWOULDBLOCK`, `EINTR`, EOF và *partial I/O* theo hợp đồng POSIX phù hợp.
- Nhận biết luồng điều khiển của `select/poll/epoll/kqueue`, event loop, future, coroutine và những API completion-based.
- Hiểu **backpressure**, hàng đợi, timeout, cancellation và quyền sở hữu buffer.
- Lựa chọn mô hình I/O cho đọc file, socket mạng, ghi log, DB và máy chủ nhiều kết nối.
- Biết vì sao `flush` không đồng nghĩa `fsync` và `send` trả thành công không đồng nghĩa người nhận đã xử lý thông điệp.
- Phân tích một luồng I/O bằng bảng trạng thái và thiết kế phép đo hiệu năng công bằng.

## 2. I/O gồm nhiều tầng, không chỉ một lời gọi

Một yêu cầu I/O có thể đi qua những tầng khác nhau:

~~~text
Mã ứng dụng
    |
    v
Thư viện / runtime / bộ đệm ứng dụng
    |
    v
Lời gọi hệ thống / API hệ điều hành
    |
    v
Kernel: buffer, cache, hàng đợi, scheduler, driver
    |
    v
Thiết bị hoặc stack mạng
    |
    v
Ổ đĩa / card mạng / peer từ xa / dịch vụ khác
~~~

Đường đi thực tế phụ thuộc loại I/O. Với file đã nằm trong page cache, lần đọc có thể không cần thiết bị lưu trữ. Với TCP, kernel duy trì các buffer gửi/nhận và giao thức truyền dữ liệu. Với `mmap`, ứng dụng có thể đọc qua ánh xạ địa chỉ thay vì gọi `read` trên mỗi đoạn dữ liệu.

### 2.1. Ba câu hỏi để không nhầm cơ chế

Khi gặp một thao tác I/O, hãy hỏi:

- **Dữ liệu ở đâu?** Đang trong buffer thư viện, buffer kernel, page cache, thiết bị hay đã đến chương trình nhận?
- **Ai phải chờ?** Thread gọi có dừng để chờ không? Event loop có còn xử lý việc khác được không?
- **Khi nào API tuyên bố thành công?** Khi sao chép vào bộ đệm? Khi kernel tiếp nhận? Khi I/O thiết bị hoàn tất? Hay khi bên kia xác nhận ở tầng ứng dụng?

Không có một câu trả lời chung cho mọi loại file/socket và mọi API.

### 2.2. Đồng bộ không đồng nghĩa “chặn mãi”

**Synchronous** thường mô tả việc kết quả thao tác xuất hiện trực tiếp trong luồng gọi hiện tại. Một lời gọi đồng bộ có thể nhanh chóng trả lỗi `EAGAIN` khi sử dụng non-blocking descriptor. Vì vậy **đồng bộ** và **blocking** có quan hệ nhưng không phải cùng định nghĩa.

Tương tự, API bất đồng bộ có thể trả về một future đã hoàn tất ngay nếu dữ liệu sẵn; không có nghĩa nó luôn tạo một luồng mới hay luôn cần chờ.

### 2.3. “Không chặn” phải có phạm vi cụ thể

Một API nói “non-blocking” thường đề cập đến **việc không chờ dữ liệu sẵn sàng trên descriptor** trong một thao tác nhất định, **không hứa rằng không có syscall nào, lock nào hoặc khâu cấp phát nào có thể mất thời gian**.

Ví dụ, một thư viện bất đồng bộ có thể dùng worker thread thực hiện thao tác file **chặn ở bên trong**, nhưng người gọi `await` hoặc event loop không bị chặn theo cùng cách. Phải tách **mô hình lập trình bề mặt** khỏi **cơ chế thực hiện bên dưới**.

## 3. I/O có đệm là gì?

**Buffer (bộ đệm)** là vùng lưu trữ tạm để giữ dữ liệu trong khi hai thành phần có tốc độ, kích thước thao tác hoặc lịch xử lý khác nhau trao đổi thông tin.

Ví dụ đơn giản, ứng dụng ghi từng ký tự:

~~~text
Ứng dụng phát:
"A"  "B"  "C"  "D"
  \   |   |   /
   \  |   |  /
     Buffer
    [ A B C D ]
         |
         v
   Một thao tác ghi lớn hơn
~~~

Thay vì thực hiện nhiều lần I/O nhỏ, thư viện có thể gom dữ liệu rồi gửi theo một lần ghi ở tầng dưới. Điều này thường giảm số lần chuyển từ user mode sang kernel mode hoặc giảm overhead cố định trên mỗi lần I/O.

### 3.1. Bộ đệm thường giải quyết những vấn đề nào?

- **Batching:** gom nhiều thao tác nhỏ thành thao tác lớn.
- **Rate matching:** bên sản xuất có thể tạo dữ liệu theo đợt, bên tiêu thụ xử lý theo nhịp khác.
- **Read-ahead:** tải trước dữ liệu có khả năng sẽ được dùng.
- **Write-behind:** giữ tạm dữ liệu đã thay đổi để ghi xuống tầng sau.
- **Caching:** tái sử dụng dữ liệu đã có; một cache có thể đóng vai trò bộ đệm, nhưng không phải mọi buffer đều có chính sách cache.
- **Chuyển đổi định dạng:** gom đủ byte để giải mã UTF-8, parse frame hoặc tách dòng.

### 3.2. Buffer nằm ở những đâu?

| Tầng | Ví dụ | Điểm cần phân biệt |
| --- | --- | --- |
| **Ứng dụng** | List chứa thông điệp chờ gửi | Do chương trình tự quản lý |
| **Thư viện ngôn ngữ** | `io.BufferedWriter`, stdio `FILE*` | Có thể gom byte trước syscall |
| **Kernel socket send buffer** | Dữ liệu TCP chờ giao thức gửi | `send` thành công chưa phải ứng dụng nhận đã xử lý |
| **Kernel socket receive buffer** | Dữ liệu TCP đã nhận, ứng dụng chưa đọc | Buffer có giới hạn và chịu flow control |
| **OS page cache** | Trang nội dung file trong RAM | Có thể giảm I/O tới ổ đĩa |
| **Thiết bị** | Cache/buffer của SSD, NIC | Chính sách và bảo đảm riêng theo thiết bị |

Một lời gọi có thể liên quan **nhiều bộ đệm liên tiếp**. Tăng một buffer không tự giải quyết mọi nút thắt ở tầng khác.

### 3.3. Buffer khác một hàng đợi vô hạn

Buffer luôn có giới hạn thực tế về bộ nhớ hoặc dung lượng tài nguyên. Nếu bên tạo dữ liệu nhanh hơn bên tiêu thụ trong thời gian dài, buffer sẽ đầy, gây:

- Chặn bên sản xuất.
- Trả trạng thái chưa thể ghi.
- Tăng hàng đợi/bộ nhớ nếu cho phép mở rộng.
- Loại bỏ dữ liệu hoặc báo lỗi theo chính sách ứng dụng.

Vì vậy hiểu **buffer capacity** và **backpressure** là điều thiết yếu, nhất là với dịch vụ nhiều kết nối.

## 4. Bộ đệm ở user space và kernel space

Hai loại buffer dễ bị gọi chung là “buffer của file”.

### 4.1. Bộ đệm thư viện

Với thư viện như C stdio hoặc Python buffered I/O, lời gọi `write` ở cấp ngôn ngữ có thể chép dữ liệu vào buffer của thư viện và trả về **trước khi syscall tương ứng được gọi**.

Ví dụ C minh họa:

~~~c
#include <stdio.h>

int main(void) {
    FILE *f = fopen("output.txt", "w");
    if (f == NULL) {
        return 1;
    }

    fputs("A", f);
    fputs("B", f);
    fputs("C", f);

    if (fclose(f) == EOF) {
        return 1;
    }
    return 0;
}
~~~

Ba lời gọi `fputs` không nhất thiết gây **ba syscall ghi tệp**. Các byte có thể được gom trong bộ đệm stdio và được đẩy xuống tầng dưới khi buffer đầy, được flush hoặc đóng stream.

Kết quả về số syscall phụ thuộc cách triển khai, kích thước buffer và trạng thái stream; không nên tuyên bố tuyệt đối “đúng một syscall” cho ví dụ này.

### 4.2. Bộ đệm kernel và page cache

Ngay cả sau khi thư viện chuyển byte xuống kernel, hệ điều hành vẫn có thể lưu dữ liệu file trong **page cache** hoặc hàng đợi ghi. Kernel sau đó quyết định thời điểm cần đẩy dữ liệu xuống thiết bị theo chính sách và những yêu cầu đồng bộ hóa.

~~~text
Ứng dụng ghi "ABC"
     |
     v
stdio/user buffer
     | (fflush hoặc buffer đầy/đóng)
     v
kernel: file cache / dirty pages
     | (writeback, đồng bộ...)
     v
storage controller / thiết bị
~~~

**Một syscall `write` thành công không tự chứng minh dữ liệu đã bền vững trước mất điện.**

### 4.3. Bộ đệm socket khác bộ đệm file

Với TCP, dữ liệu mà `send` đã giao cho kernel có thể chờ trong **send buffer**, sau đó được TCP chia thành segment phù hợp, truyền qua mạng và được bên nhận xử lý trong các tầng khác.

Thành công tại `send` thường có nghĩa kernel **đã tiếp nhận số byte mà API báo**, không có nghĩa:

- Bên kia đã nhận tất cả byte.
- Bên kia đã đọc chúng từ socket.
- Bên kia đã parse một thông điệp hoàn chỉnh.
- Bên kia đã ghi dữ liệu vào DB hoặc xử lý xong nghiệp vụ.

Muốn biết bên kia đã hoàn thành công việc, thường cần **giao thức xác nhận ở tầng ứng dụng**.

## 5. Flush, close, sync: những mốc hoàn tất khác nhau

Các thao tác mang tên “ghi xong” có thể chỉ xong ở một tầng.

### 5.1. Flush của thư viện

~~~python
with open("events.log", "w", encoding="utf-8") as f:
    f.write("started\n")
    f.flush()
~~~

`f.flush()` đẩy dữ liệu trong buffer của Python xuống tầng file bên dưới theo hợp đồng stream. Nó **không** đồng nghĩa dữ liệu đã được thiết bị xác nhận lưu bền sau khi mất điện.

### 5.2. Sync dữ liệu file về lưu trữ

Trên hệ thống hỗ trợ, Python cung cấp `os.fsync` để yêu cầu đồng bộ trạng thái tệp liên quan tới descriptor:

~~~python
import os

with open("events.log", "w", encoding="utf-8") as f:
    f.write("started\n")
    f.flush()
    os.fsync(f.fileno())
~~~

Ở đây, thứ tự quan trọng:

1. `f.write` đưa dữ liệu vào stream.
2. `f.flush()` đẩy buffer của Python xuống OS.
3. `os.fsync(...)` yêu cầu đồng bộ theo hợp đồng filesystem/OS.

**Giới hạn:** điều kiện bền vững còn phụ thuộc filesystem, thiết bị, chính sách mount và trường hợp lỗi. Nếu ghi đè tệp qua cơ chế tạo tệp tạm rồi đổi tên, có thể cần quy trình đồng bộ thêm **metadata/thư mục** để đáp ứng hợp đồng crash consistency cụ thể. Không được dùng riêng `fsync` như bảo đảm “giao dịch DB đã commit”.

### 5.3. Close không phải commit nghiệp vụ

`close` thường giải phóng tài nguyên stream, và có thể flush buffer theo hợp đồng. Nhưng:

- Lỗi khi flush/close có thể xảy ra và phải được xử lý.
- Đóng một socket không chứng minh peer đã xử lý thông điệp.
- Đóng file không phải thao tác commit của mọi cơ sở dữ liệu.

Cần phân biệt **I/O completion**, **durability** và **business acknowledgment**.

### 5.4. Khi nào flush giúp quan sát dữ liệu sớm?

Nếu ghi log vào một stream buffered, người vận hành có thể không thấy dòng mới ngay. `flush=True` hoặc flush rõ ràng có thể làm dữ liệu được chuyển xuống tầng kế tiếp sớm hơn, đổi lại **tăng chi phí** khi làm nhiều lần.

Đối với log quan trọng, cần cân bằng độ trễ quan sát, lưu lượng ghi, an toàn khi crash và mục tiêu thông lượng.

## 6. Buffering của stdout: tại sao print không hiện ngay?

Trong C stdio/Python, **stdout** có thể có chiến lược buffer khác nhau tùy được nối tới terminal tương tác hay pipe/file, cũng như cấu hình runtime và hệ điều hành.

Các chế độ thường gặp:

- **Unbuffered:** dữ liệu được chuyển xuống tầng dưới theo từng thao tác theo quy tắc stream, vẫn có thể gặp buffer ở tầng OS.
- **Line-buffered:** nội dung được flush theo những sự kiện như xuống dòng trong điều kiện áp dụng.
- **Block-buffered:** gom đến khi buffer đầy hoặc flush theo sự kiện khác.

### 6.1. Python flush=True

~~~python
import time

print("Đang xử lý...", end="", flush=True)
time.sleep(1)
print(" xong")
~~~

`flush=True` yêu cầu stream flush sau lệnh `print`, nên giảm khả năng chữ `Đang xử lý...` bị giữ trong buffer của Python đến khi lệnh print tiếp theo hoặc chương trình kết thúc.

Tuy nhiên, **nơi hiển thị** có thể còn buffer riêng (terminal, IDE, logging collector); flush của chương trình không điều khiển được mọi tầng sau.

### 6.2. stdout và stderr có hành vi khác nhau

`stderr` thường được thiết kế để thông báo lỗi xuất hiện sớm, nhưng chế độ buffer thực tế còn phụ thuộc runtime/phiên bản/cấu hình.

Khi một chương trình bị crash, một số dòng đã ghi tới stdout buffered có thể chưa được chuyển tới tầng tiếp theo; trong khi stderr có thể đã được gửi đi. Đừng suy rằng thứ tự hiện trên màn hình giữa hai stream phản ánh chính xác thứ tự tất cả lệnh của chương trình nếu hệ thống thu thập chúng riêng.

### 6.3. Vì sao in nhiều dòng nhỏ có thể chậm?

Nếu một chương trình flush từng dòng hoặc ghi từng ký tự xuống tầng dưới, nó có thể tạo rất nhiều syscall và thao tác hiển thị. Gom dữ liệu trong buffer rồi ghi theo lô thường tiết kiệm overhead.

Nhưng **gom quá lâu** có thể làm log quan trọng bị trễ. Đây là ví dụ điển hình của đánh đổi **thông lượng–độ trễ**.

## 7. Blocking I/O: thread gọi có thể phải chờ

**Blocking I/O** mô tả lời gọi mà trong một số điều kiện nó có thể **đợi** cho đến khi có dữ liệu, có chỗ ghi, hoàn tất thao tác, gặp timeout/tín hiệu hoặc lỗi theo hợp đồng.

Ví dụ:

~~~python
data = sock.recv(1024)
print("received", len(data))
~~~

Với socket TCP đang ở chế độ blocking, `recv` có thể đợi khi **chưa có dữ liệu sẵn** và kết nối vẫn mở. Trong khi lời gọi đang đợi, thread thực thi đoạn code ấy **không chạy câu lệnh print tiếp theo**.

### 7.1. Chặn thread không đồng nghĩa khóa cả máy

Khi một thread đợi I/O, scheduler có thể cho thread khác hoặc process khác sử dụng CPU. Một tiến trình nhiều thread có thể vẫn làm việc ở các thread khác.

Vì vậy câu “blocking I/O giữ CPU bận quay vòng trong mọi trường hợp” là sai. Trong nhiều tình huống, hệ điều hành đưa thread vào trạng thái ngủ/chờ thay vì thực thi một vòng lặp chiếm CPU.

### 7.2. Các kết quả có thể của read chặn

Một lời gọi đọc có thể:

- Trả **một số byte dương** nhỏ hơn hoặc bằng giới hạn yêu cầu.
- Trả **0** để báo EOF trên stream/file theo hợp đồng thích hợp.
- Bị ngắt bởi tín hiệu hoặc trả lỗi.
- Đợi lâu khi chưa có điều kiện để hoàn tất.
- Trả một lượng ít hơn yêu cầu dù vẫn còn khả năng đọc thêm sau đó.

**Blocking không có nghĩa `read(n)` sẽ đợi cho đủ đúng n byte** với mọi descriptor. Chẳng hạn đọc socket TCP có thể trả ít hơn `n` khi một phần dữ liệu đã sẵn.

### 7.3. Blocking write cũng có thể chờ

Một pipe hoặc socket có buffer hữu hạn. Khi bên nhận không đọc kịp và buffer gửi đầy, `write/send` ở chế độ blocking có thể phải chờ có chỗ trống hoặc trả lỗi/timeout.

Vì vậy *chỉ các thao tác đọc mới blocking* là một ngộ nhận.

### 7.4. Blocking I/O có điểm mạnh

Nó thường:

- Dễ viết như một chuỗi câu lệnh từ trên xuống.
- Dễ mô tả luồng điều khiển.
- Phù hợp chương trình nhỏ, batch, công cụ dòng lệnh hoặc thread riêng xử lý một tác vụ.
- Không cần tự quản lý event loop cho các thao tác đơn giản.

Hạn chế xuất hiện khi **một thread duy nhất** phải phục vụ rất nhiều kết nối hoặc tác vụ cùng lúc: nếu đợi ở một kết nối, thread ấy không tiếp tục công việc khác cho tới khi lời gọi trả về.

## 8. Non-blocking I/O: báo “chưa sẵn sàng” thay vì đợi

**Non-blocking I/O** cho phép một thao tác trên descriptor phù hợp báo ngay rằng hiện **chưa có dữ liệu để đọc** hoặc **chưa có khả năng nhận thêm byte để ghi**, thay vì đợi điều kiện ấy.

Một kết quả phổ biến trên POSIX cho socket, pipe hoặc descriptor hỗ trợ là lỗi:

- `EAGAIN` hoặc
- `EWOULDBLOCK`.

Hai tên này **có thể có giá trị số giống hoặc khác** tùy hệ thống; code POSIX muốn xử lý cả hai nên kiểm tra cả hai theo cách phù hợp.

### 8.1. Ví dụ khái niệm với socket

~~~text
Socket TCP, chưa có dữ liệu đọc:

blocking recv:
    gọi recv -> chờ ... -> có dữ liệu -> trả byte

non-blocking recv:
    gọi recv -> báo would-block -> trả điều khiển
    về sau có dữ liệu -> gọi lại recv -> trả byte
~~~

### 8.2. Python setblocking(False)

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.setblocking(False)

# Cần kết nối và xử lý readiness/error trước khi recv thực tế.
# Khi đã có một kết nối hợp lệ nhưng chưa có byte để đọc:
try:
    chunk = sock.recv(4096)
except BlockingIOError:
    chunk = None  # Chưa sẵn dữ liệu; KHÔNG phải EOF.
~~~

Đây là **đoạn minh họa trạng thái**, chưa phải một chương trình client hoàn chỉnh. Một socket non-blocking muốn kết nối TCP cần xử lý **connect-in-progress** và kiểm tra kết quả hoàn tất, không được giả định kết nối đã sẵn chỉ vì gọi `connect`.

### 8.3. Would-block khác EOF

Với lời gọi `recv(n)` trên socket TCP hợp lệ, `n>0`:

- Trả `b""` trong trường hợp peer đã đóng chiều gửi một cách trật tự và mọi byte còn chờ đã được đọc thường biểu thị **EOF**.
- Ném `BlockingIOError` với lỗi would-block biểu thị **hiện chưa có byte sẵn**, nhưng kết nối có thể vẫn hoạt động.
- Trả `b"abc"` biểu thị đã nhận **3 byte**, không tự là một thông điệp hoàn chỉnh.

Nếu nhầm would-block thành EOF, chương trình có thể **đóng kết nối khi peer chỉ đang gửi chậm**.

### 8.4. Non-blocking không có nghĩa “lúc nào cũng thực hiện được”

Khi buffer kernel hết chỗ, một thao tác ghi có thể không thể tiến thêm. Non-blocking **không biến buffer thành vô hạn**; nó chỉ thay đổi hành vi chờ và cách trả trạng thái cho bên gọi.

### 8.5. Không áp dụng máy móc lên mọi loại file

Trên nhiều hệ POSIX, cờ `O_NONBLOCK` có ý nghĩa rõ với socket, pipe và thiết bị phù hợp, nhưng thao tác I/O trên **regular file** không nhất thiết trở nên không chặn theo kỳ vọng. Tác vụ file có thể phải đợi page fault, I/O thiết bị hoặc tài nguyên khác.

Không được chỉ đặt `O_NONBLOCK` trên file rồi tuyên bố mọi `read/write` của file chắc chắn không bao giờ chờ.

## 9. Một ma trận ba chiều: buffering, blocking và completion

Ba thuộc tính này trả lời những câu hỏi **khác nhau**, do đó có thể kết hợp.

| Tình huống | Có buffer? | Blocking hay non-blocking? | Cách lấy kết quả |
| --- | --- | --- | --- |
| Python ghi vào buffered file | Có thể có buffer Python và page cache | Thao tác có thể chặn khi flush hoặc I/O | Hàm trả về đồng bộ |
| TCP socket blocking | Có buffer kernel | Có thể chờ dữ liệu/chỗ ghi | `recv/send` trả trực tiếp |
| TCP socket non-blocking | Vẫn có buffer kernel | Would-block khi chưa sẵn | `recv/send` trả ngay hoặc lỗi trạng thái |
| Event loop theo readiness | Vẫn có buffer kernel | Descriptor thường non-blocking | Đợi sự kiện, sau đó thử I/O |
| API asynchronous completion | Có thể dùng buffer kernel/ứng dụng | Submit rồi xử lý việc khác | Future/callback/completion queue |
| Worker thread đọc file blocking | Buffer tùy API | Thread worker có thể bị chặn | Luồng gọi nhận future về sau |

**Không có quy tắc:** “hễ buffered thì blocking”, “hễ non-blocking thì không buffer” hay “hễ dùng `async/await` thì kernel chắc chắn chạy async I/O thật”.

### 9.1. Synchronous non-blocking

Một lời gọi `recv` trên socket non-blocking vẫn là **lời gọi đồng bộ**: nó được thực hiện trong thread hiện tại và trả ngay kết quả/điều kiện would-block. Chương trình chịu trách nhiệm **gọi lại khi có dấu hiệu sẵn sàng**.

### 9.2. Asynchronous có thể dựa vào thread pool

Một API trả future ngay có thể đưa công việc cho một **worker thread** gọi `read` blocking. Đối với bên gọi, mô hình là bất đồng bộ; đối với worker, syscall vẫn có thể chặn. Điều này phổ biến với những nền tảng/thiết bị chưa có giao diện async phù hợp hoặc để đơn giản hóa thiết kế.

### 9.3. Buffering cũng tồn tại trong hệ thống bất đồng bộ

Event loop vẫn cần buffer cho dữ liệu đã nhận, dữ liệu chờ gửi, bộ giải mã giao thức và các tác vụ đang chờ. Async không tự làm biến mất bộ nhớ hoặc giải quyết vấn đề producer nhanh hơn consumer.

## 10. Partial read: một lần đọc không luôn nhận đủ n byte

Một nguồn stream như TCP cung cấp **một luồng byte**, không bảo đảm ranh giới giữa các lần `send` ở bên gửi trùng ranh giới giữa các lần `recv` ở bên nhận.

Giả sử bên gửi viết chuỗi byte:

~~~text
HELLO
~~~

Bên nhận gọi `recv(5)` có thể quan sát các nhóm:

~~~text
Lần 1: HELLO
~~~

hoặc:

~~~text
Lần 1: HE
Lần 2: LLO
~~~

hoặc nhiều cách chia khác, miễn phù hợp hợp đồng của stream và tình trạng kết nối.

### 10.1. recv(n) biểu thị giới hạn tối đa, không mặc nhiên là lời hứa đúng n

Với socket TCP, `recv(4096)` có thể trả 1, 20 hoặc 4096 byte, hay lỗi/EOF theo tình huống. **Không được** viết parser giả định một lần `recv(header_size)` chắc chắn mang đủ header.

### 10.2. Đọc đủ số byte cần thiết với socket blocking

~~~python
def recv_exactly(sock, n: int) -> bytes:
    if n < 0:
        raise ValueError("n phải không âm")

    parts = []
    remaining = n

    while remaining > 0:
        chunk = sock.recv(remaining)
        if chunk == b"":
            raise EOFError("Kết nối đóng trước khi nhận đủ dữ liệu")

        parts.append(chunk)
        remaining -= len(chunk)

    return b"".join(parts)
~~~

**Tiền điều kiện:** socket đang kết nối và ở chế độ blocking phù hợp; các lỗi và timeout có thể được truyền ra ngoài, và hàm có thể chờ lâu nếu peer không gửi đủ. Với `n=0`, hàm trả `b""` mà không gọi `recv`.

Hàm này chỉ bảo đảm nhận đủ **n byte** hoặc phát hiện EOF/lỗi, không bảo đảm dữ liệu có ý nghĩa nghiệp vụ. Nếu `n` không được giới hạn và xuất phát từ đầu vào không tin cậy, tích lũy trong `parts` có thể tiêu tốn lượng bộ nhớ không kiểm soát.

### 10.3. Đọc từ file cũng có thể nhận ít byte hơn

POSIX `read(fd, buffer, count)` có thể trả số byte dương **nhỏ hơn `count`** khi gần cuối tệp, khi gặp tín hiệu sau khi đã đọc một phần, hoặc vì thuộc tính của descriptor/thiết bị. Code muốn đọc đủ kích thước phải theo dõi **số byte đã đọc** và lý do dừng.

### 10.4. EOF là trạng thái của nguồn, không phải một byte dữ liệu

EOF có nghĩa **không còn byte để đọc theo trạng thái nguồn** trong tình huống được xét, không có một ký tự “EOF” được gửi như dữ liệu TCP. Khi `recv(n)` với `n>0` trả `b""` trên TCP, thường nghĩa là peer đã đóng chiều gửi có trật tự và mọi byte đang chờ đã hết.

Một socket TCP khác có thể vẫn còn khả năng ghi sau khi chiều nhận gặp EOF, tùy trạng thái half-close và hợp đồng giao thức.

## 11. Partial write: một lần ghi cũng có thể chỉ gửi được một phần

Giả sử ứng dụng muốn gửi `10000` byte nhưng kernel chỉ tiếp nhận được `3000` byte trong lần `send` hiện tại. Lời gọi có thể trả **3000**, và ứng dụng phải gửi tiếp **7000 byte còn lại** khi điều kiện thích hợp.

### 11.1. Mô hình vòng lặp gửi

~~~text
payload length = 10000
sent = 0

send(payload[0:])       -> 3000
sent = 3000

send(payload[3000:])    -> 5000
sent = 8000

send(payload[8000:])    -> 2000
sent = 10000
~~~

Mỗi kết quả biểu thị số byte **được lời gọi tiếp nhận**, không chứng minh phía nhận đã xử lý thông điệp. Không được gửi lại từ offset 0 sau một partial send nếu không muốn **lặp dữ liệu**.

### 11.2. Python socket.send và socket.sendall

~~~python
# Ví dụ giả định sock là TCP socket đã kết nối.
payload = b"HELLO"

sent = sock.send(payload)
# sent có thể < len(payload); phải xử lý phần còn lại theo API.
~~~

Python cung cấp `sendall` để lặp gửi cho tới khi **tất cả byte được chuyển vào kết nối theo hợp đồng API** hoặc gặp lỗi:

~~~python
sock.sendall(payload)
~~~

`sendall` trả `None` khi thành công trong Python; nó **không** trả số byte bên nhận đã xử lý, không đợi application-level acknowledgment, và ở trường hợp lỗi có thể không xác định chính xác bên nhận đã nhận được bao nhiêu byte.

### 11.3. Một vòng lặp send non-blocking phải xử lý would-block

~~~python
def try_send_available(sock, data: bytes, offset: int = 0) -> int:
    """Gửi tối đa lượng hiện có thể gửi; trả offset mới."""
    view = memoryview(data)
    if not (0 <= offset <= len(view)):
        raise ValueError("offset không hợp lệ")

    while offset < len(view):
        try:
            sent = sock.send(view[offset:])
        except BlockingIOError:
            return offset

        if sent == 0:
            raise ConnectionError("Không có tiến độ gửi trên kết nối")

        offset += sent

    return offset
~~~

**Hợp đồng:** socket đã kết nối, đang non-blocking, và phía gọi sẽ đăng ký **khả năng ghi** trước khi thử tiếp nếu hàm trả offset chưa đủ. Đoạn code không tự đợi event, không xử lý hết mọi loại lỗi mạng, không thay thế đầy đủ một protocol writer.

Giữ `offset` là cần thiết để **không gửi lại prefix đã được tiếp nhận**, kể cả khi có nhiều lượt would-block.

## 12. EOF, would-block, timeout và lỗi: đừng gộp thành một trạng thái

Khi thiết kế state machine I/O, hãy phân biệt:

| Kết quả | Ý nghĩa thông thường ở API phù hợp | Hành động thường cần |
| --- | --- | --- |
| `n > 0` byte đã đọc | Có dữ liệu được cung cấp | Xử lý dữ liệu, cập nhật offset |
| `n = 0` khi đọc TCP với yêu cầu >0 | Peer đóng chiều gửi sau khi hết dữ liệu | Hoàn tất/đóng theo protocol |
| `EAGAIN/EWOULDBLOCK` | Thao tác hiện không thể tiến mà không chờ | Đợi readiness, rồi thử lại |
| `EINTR` | Lời gọi bị tín hiệu ngắt trong điều kiện được báo | Xem hợp đồng rồi thử lại khi phù hợp |
| Timeout | Vượt thời gian chờ cho phép | Hủy/đóng/đánh dấu thất bại theo nghiệp vụ |
| Connection reset | Kết nối bị đặt lại/đứt | Xử lý lỗi kết nối, kiểm tra retry |
| Short read/write | Đã tiến một phần | Cập nhật offset, đừng giả định hoàn tất |
| Cancellation | Tác vụ bị yêu cầu dừng | Dọn tài nguyên, hiểu những phần đã xảy ra |

### 12.1. Timeout không đồng nghĩa “không có tác dụng phụ”

Giả sử client gửi yêu cầu ghi điểm học viên lên server, nhưng không nhận được phản hồi trước deadline. Điều đó có thể có nghĩa:

- Yêu cầu chưa tới server.
- Server đã nhận, đang xử lý.
- Server đã commit DB nhưng phản hồi bị trễ hoặc mất.
- Kết nối bị lỗi trên đường về.

**Timeout không cho biết chắc chắn giao dịch đã xảy ra hay chưa.** Muốn retry an toàn, cần thiết kế idempotency key, giao dịch hoặc tra cứu trạng thái theo protocol.

### 12.2. Would-block khác lỗi vĩnh viễn

`EAGAIN` không có nghĩa kết nối đã hỏng. Nó thường chỉ mô tả **trạng thái sẵn sàng tạm thời**, và một lần chờ event/readiness có thể cho phép thử lại.

### 12.3. EINTR không có nghĩa luôn thử lại vô hạn

Một lời gọi POSIX có thể báo `EINTR` khi bị tín hiệu ngắt trước khi tiến hành theo quy tắc cụ thể. Thư viện bậc cao có thể tự thử lại trong một số tình huống. Cần đọc hợp đồng API và tôn trọng **deadline, cancellation, tín hiệu dừng chương trình**; không biến mọi `EINTR` thành vòng lặp không thoát.

## 13. POSIX read/write: hợp đồng ở mức syscall

Ở mức POSIX, một giao diện đọc/ghi cơ bản có dạng:

~~~c
ssize_t read(int fd, void *buf, size_t count);
ssize_t write(int fd, const void *buf, size_t count);
~~~

- `fd` là **file descriptor**, một định danh số của handle tài nguyên trong tiến trình.
- `buf` là bộ nhớ hợp lệ do bên gọi cung cấp, tương ứng chiều đọc/ghi.
- `count` là số byte yêu cầu tối đa.
- Giá trị trả `ssize_t` dương chỉ **số byte thực sự được xử lý**.
- `-1` thường biểu thị lỗi; chi tiết qua `errno`.
- `read` trả 0 theo quy tắc EOF hoặc một số trường hợp đặc biệt như yêu cầu 0 byte.
- `write` trả 0 cho một yêu cầu không rỗng có thể cần xử lý riêng tùy descriptor/API; đừng tạo vòng lặp vô hạn không tiến độ.

### 13.1. Vì sao phải dùng vòng lặp?

Một hàm ghi muốn gửi hết buffer qua descriptor blocking, trong điều kiện phù hợp, có thể được viết như sau:

~~~c
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

int write_all(int fd, const unsigned char *data, size_t size) {
    size_t offset = 0;

    while (offset < size) {
        ssize_t n = write(fd, data + offset, size - offset);

        if (n > 0) {
            offset += (size_t)n;
        } else if (n == -1 && errno == EINTR) {
            continue;
        } else {
            return -1; /* error hoặc không có tiến độ */
        }
    }
    return 0;
}
~~~

**Giới hạn ví dụ:** dùng cho descriptor blocking thích hợp, buffer hợp lệ, `size` và mỗi `count` trong giới hạn syscall/`SSIZE_MAX` theo môi trường; trong trường hợp lỗi trả -1, có thể **đã ghi một prefix dữ liệu** và phải ghi nhận điều đó ở hợp đồng cao hơn nếu cần. Với descriptor non-blocking, lỗi `EAGAIN` cần đợi khả năng ghi chứ không phải coi là hỏng vĩnh viễn hoặc quay vòng tức thời.

Trong thư viện sản xuất, cũng cần xem deadline, cancellation, signal policy, kiểu tài nguyên (file/socket/pipe) và khả năng dùng API chuyên biệt như `sendall`.

### 13.2. O_NONBLOCK thay đổi chế độ descriptor ở đâu?

Trên hệ POSIX, có thể sử dụng `fcntl` với `F_GETFL` và `F_SETFL` để điều chỉnh cờ như `O_NONBLOCK` khi descriptor hỗ trợ:

~~~c
#include <fcntl.h>

int enable_nonblocking(int fd) {
    int flags = fcntl(fd, F_GETFL);
    if (flags == -1) {
        return -1;
    }

    return fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}
~~~

Hàm phải kiểm tra mã lỗi; cờ thường gắn với **open file description** theo quy tắc POSIX, nên những descriptor có chung open file description có thể quan sát thay đổi chế độ.

Việc bật `O_NONBLOCK` **không** có nghĩa descriptor tự thông báo khi nào đọc/ghi được. Để không busy wait, thường cần kết hợp với cơ chế readiness như `select/poll/epoll/kqueue`.

### 13.3. Descriptor và stream thư viện không phải cùng đối tượng

C stdio `FILE *` có buffer/trạng thái riêng, trong khi `fd` là descriptor ở tầng OS. Một stream có thể bao bọc descriptor; xử lý đồng thời qua `fread/fwrite` và `read/write` trên cùng tài nguyên cần tuân thủ quy tắc phối hợp **buffer và offset** để tránh dữ liệu/độ lệch bất ngờ.

## 14. Busy polling: non-blocking sai cách vẫn đốt CPU

Một cách làm sai thường gặp:

~~~python
while True:
    try:
        data = sock.recv(4096)
        break
    except BlockingIOError:
        pass
~~~

Nếu chưa có dữ liệu, vòng lặp thực hiện `recv` và bắt ngoại lệ **liên tục**, có thể tiêu thụ CPU cao và gây nhiều syscall. Đây là **busy polling**, không phải lợi ích tự động của non-blocking.

### 14.1. Sleep cố định có giải quyết triệt để không?

Một số chương trình thêm:

~~~python
except BlockingIOError:
    time.sleep(0.01)
~~~

Việc ngủ giảm CPU nhưng tạo **độ trễ nhân tạo** và cần chọn khoảng kiểm tra. Nó có thể chấp nhận trong một số công cụ đơn giản, nhưng không phải cách tổng quát hiệu quả cho máy chủ có hàng nghìn kết nối.

### 14.2. Đợi sự kiện readiness

Cách phổ biến là nhờ OS thông báo khi descriptor **có dấu hiệu đọc/ghi được**, rồi thử syscall:

~~~text
Không có dữ liệu
      |
      v
Đăng ký / đợi read readiness
      |
      v
OS báo có khả năng đọc
      |
      v
Gọi recv trên socket non-blocking
      |
      +-- Có byte: xử lý
      +-- EOF: kết thúc
      +-- Would-block: quay lại đợi readiness
~~~

Điều này kết hợp **non-blocking I/O** với **event notification**, tránh vòng lặp quay nóng.

## 15. Readiness notification: select, poll, epoll và kqueue

Các hệ điều hành có những API khác nhau để đợi descriptor/event sẵn sàng.

| Cơ chế | Nền tảng phổ biến | Ý tưởng |
| --- | --- | --- |
| **select** | POSIX và API tương tự nhiều nền tảng | Đợi tập descriptor đọc/ghi hoặc ngoại lệ theo quy tắc |
| **poll** | POSIX | Đợi trên danh sách descriptor, nhận flags trạng thái |
| **epoll** | Linux | Đăng ký tập descriptor rồi nhận các sự kiện sẵn sàng |
| **kqueue** | Họ BSD/macOS và môi trường hỗ trợ | Theo dõi các nguồn sự kiện/kích hoạt phù hợp |
| **IOCP** | Windows | Nhận thông báo hoàn tất I/O theo mô hình completion |
| **io_uring** | Linux, ở hệ thống hỗ trợ | Giao diện submit/completion dùng các hàng đợi vòng, với khả năng khác nhau theo loại I/O và kernel |

Không thể coi chúng là API tương đương một-một trong mọi khía cạnh. Đặc biệt, **epoll/kqueue thường được dùng theo readiness**, còn **IOCP** là ví dụ nổi bật của completion-based I/O.

### 15.1. select là công cụ đơn giản để nhìn mô hình

Một cách hiểu:

~~~text
read_fds  = [socketA, socketB]
write_fds = [socketC]

ready_read, ready_write, errors = select(...)

for s in ready_read:
    thử recv(s)

for s in ready_write:
    thử send(s) nếu có dữ liệu chờ
~~~

Lời gọi `select` có thể **chặn chính thread của event loop** trong lúc đợi sự kiện. Điều này **không mâu thuẫn** với non-blocking ở các socket: khác biệt là event loop chờ **nhiều nguồn sự kiện cùng lúc**, thay vì chặn một thread ở một `recv` của một kết nối duy nhất.

### 15.2. Readable không luôn nghĩa có payload dương

Một socket “readable” có thể do:

- Có dữ liệu để đọc.
- Peer đã đóng chiều gửi/EOF.
- Có lỗi hoặc trạng thái cần xử lý theo API.

Vì vậy sau readiness phải **thực hiện syscall và kiểm tra kết quả**, không được tự viết rằng “readable ⇒ chắc chắn nhận 4096 byte”.

### 15.3. Writable không đồng nghĩa gửi được mọi byte

Writable thường chỉ nghĩa là có khả năng tiến hành một số thao tác ghi mà không chặn theo tiêu chí của OS. Nếu ứng dụng có buffer rất lớn, vẫn cần **lặp partial send** và quay lại đợi khi gặp `EAGAIN`.

## 16. Level-triggered và edge-triggered: quan hệ giữa sự kiện và trạng thái

Một cơ chế readiness có thể sử dụng chính sách **level-triggered** hoặc **edge-triggered** trong những API hỗ trợ.

### 16.1. Level-triggered (LT)

Theo mô hình LT, khi điều kiện còn sẵn sàng, lời đợi sự kiện tiếp theo có thể tiếp tục báo readiness.

~~~text
Socket còn 100 byte có thể đọc
  |
  +--> event báo readable
  |        ứng dụng chỉ đọc 20 byte
  |
  +--> socket còn 80 byte
  |        đợi event tiếp
  |
  +--> có thể tiếp tục báo readable
~~~

Điều này thường dễ lập trình hơn, vì ứng dụng không buộc đọc hết mọi dữ liệu trong một lần nhận event, dù vẫn phải xử lý EOF và trạng thái lỗi đúng cách.

### 16.2. Edge-triggered (ET)

Trong mô hình ET, sự kiện tập trung vào **chuyển trạng thái**. Ứng dụng có thể phải **drain** nguồn dữ liệu trên descriptor non-blocking cho tới khi không thể tiến thêm (thường gặp `EAGAIN`) để tránh bỏ sót cơ hội xử lý.

~~~text
event readable
    |
    v
recv nhiều lần:
   bytes >0 -> tích lũy / xử lý
   bytes >0 -> tiếp tục
   EAGAIN   -> đã drain tạm thời, quay lại đợi
   EOF/lỗi  -> xử lý kết thúc
~~~

**Ngộ nhận nguy hiểm:** nhận một event ET rồi chỉ gọi `recv` một lần, đọc một phần, sau đó đợi một edge mới. Nếu dữ liệu cũ vẫn còn trong buffer mà không có chuyển trạng thái phù hợp, ứng dụng có thể **bị treo** dù socket còn dữ liệu.

Chi tiết giao thức và hành vi của ET khác nhau theo API/OS. Phải đọc đúng tài liệu của hệ thống đang dùng; sơ đồ chỉ thể hiện quy tắc thiết kế thường gặp.

### 16.3. Khi nào đăng ký writable?

Một socket còn sẵn khả năng ghi thường xuyên có thể liên tục tạo writable events nếu ứng dụng luôn theo dõi mà **không có dữ liệu cần gửi**. Một cách tổ chức là:

- Chỉ theo dõi writable khi **hàng đợi gửi còn dữ liệu**.
- Khi gửi hết, ngừng theo dõi writable để giảm sự kiện dư.
- Khi có thêm dữ liệu, kích hoạt/đăng ký lại theo cơ chế selector tương ứng.

Điều này giúp event loop phục vụ nhiều kết nối mà không bận xử lý những event không có việc hữu ích.

## 17. Event loop: một thread có thể quản lý nhiều kết nối

**Event loop** thường lặp:

1. Đăng ký hoặc cập nhật các nguồn I/O/event cần quan tâm.
2. Đợi OS báo một hoặc nhiều sự kiện.
3. Xác định handler tương ứng.
4. Thực hiện một lượng công việc **không chặn quá lâu**.
5. Quay lại xử lý các sự kiện khác.

Sơ đồ:

~~~text
            +----------------------+
            | selector / event loop|
            +----------+-----------+
                       |
               OS báo readiness
                       |
          +------------+------------+
          |            |            |
       socket A      socket B      socket C
       read          writable      error/EOF
          |            |            |
          v            v            v
       handler A     handler B     handler C
          \            |            /
           +-----------+-----------+
                       |
                Quay lại đợi
~~~

### 17.1. Một event loop không đồng nghĩa một CPU thực hiện song song mọi handler

Nếu một handler chạy phép tính CPU nặng trong một thread event loop, những handler khác trên **cùng thread** có thể phải chờ. Async I/O hỗ trợ **chồng lấp các khoảng chờ I/O**, không tự biến một CPU-bound task thành thao tác song song trên nhiều lõi.

### 17.2. Fairness giữa các kết nối

Một kết nối có dòng dữ liệu liên tục có thể chiếm phần lớn thời gian xử lý nếu handler cứ drain/tính toán không giới hạn. Event loop thường cần tổ chức **giới hạn work per tick, queue hoặc scheduling policy** để các kết nối khác không bị bỏ đói.

### 17.3. State machine cho mỗi kết nối

Một TCP connection trong server có thể có trạng thái:

~~~text
CONNECTING -> OPEN -> HALF_CLOSED -> CLOSED
                  \       /
                   ERROR
~~~

Ngoài trạng thái kết nối, chương trình cần:

- Buffer dữ liệu nhận chưa đủ message.
- Buffer dữ liệu gửi chưa hết.
- Độ dài frame dự kiến.
- Deadline và timeout.
- Chính sách retry/cancellation.
- Quyền sở hữu tài nguyên.

**Event loop thay đổi cách tổ chức điều khiển**, không thay thế công việc parse, xác thực giao thức hay dọn tài nguyên.

## 18. Readiness khác completion: “có thể thử” và “đã hoàn tất”

Hai mô hình thông báo được dùng rộng rãi:

- **Readiness-based I/O:** OS báo descriptor có dấu hiệu **sẵn sàng**, ứng dụng thực hiện syscall đọc/ghi và tự kiểm tra lượng công việc đã thực hiện.
- **Completion-based I/O:** ứng dụng **gửi yêu cầu** I/O rồi sau đó nhận thông báo **hoàn thành** cùng kết quả thực hiện, qua completion queue, callback hoặc cấu trúc tương ứng.

### 18.1. Mô hình readiness

~~~text
Ứng dụng                    Kernel / thiết bị
    |                              |
    | đăng ký quan tâm readable    |
    |----------------------------->|
    |                              |
    | đợi sự kiện                  |
    |<------- readiness -----------|
    |                              |
    | recv()                       |
    |----------------------------->|
    |<---- bytes / EOF / EAGAIN ---|
~~~

**Readiness** không cho biết trước chính xác bao nhiêu byte sẽ nhận. Trạng thái có thể thay đổi giữa lúc được báo và lúc syscall thực hiện (chẳng hạn một consumer khác đã đọc trước), nên ứng dụng vẫn cần xử lý would-block.

### 18.2. Mô hình completion

~~~text
Ứng dụng                    Kernel / I/O subsystem
    |                              |
    | submit operation + buffer    |
    |----------------------------->|
    |                              |
    | làm việc khác                |
    |                              | thực hiện I/O
    |<------- completion ----------|
    | nhận kết quả: n bytes/error  |
~~~

Completion cho biết **thao tác được submit** đã đạt trạng thái hoàn tất theo hợp đồng API. Điều đó vẫn không có nghĩa dữ liệu đã được bên kia xử lý ở cấp ứng dụng hoặc đã bền vững trên SSD.

### 18.3. Một sự kiện hoàn tất có thể là kết quả một phần

Tùy API và loại thao tác, completion có thể báo **ít byte hơn yêu cầu** hoặc lỗi. Lập trình viên vẫn phải đọc **mã trạng thái và số byte hoàn tất** thay vì luôn coi một completion bằng một message hoàn chỉnh.

### 18.4. Những API có cách tổ chức khác nhau

| Nhóm | Ví dụ | Người học cần biết |
| --- | --- | --- |
| Readiness multiplexing | `select`, `poll`, `epoll`, `kqueue` với nguồn tương ứng | Event báo khả năng I/O, rồi thường phải gọi read/write |
| Completion notification | Windows IOCP và các API overlapped I/O phù hợp | Completion báo kết quả thao tác được yêu cầu |
| Submission/completion queues | Linux `io_uring` trên kernel hỗ trợ | Có thể submit nhiều thao tác và nhận completion theo tính năng hỗ trợ |
| High-level async | Python `asyncio`, JavaScript Promise, thư viện async | Bề mặt ngôn ngữ thống nhất chờ kết quả; cơ chế dưới tầng có thể khác |

Không thể kết luận mọi lời gọi qua `io_uring` đều hoàn toàn không dùng worker thread hoặc mọi nguồn I/O đều hỗ trợ cùng tính năng trên mọi kernel; khả năng phụ thuộc phiên bản, opcode, descriptor, filesystem và thiết kế runtime.

## 19. Asynchronous I/O: khởi động công việc rồi lấy kết quả sau

Một quy trình bất đồng bộ điển hình:

1. **Submit/start:** bắt đầu hoặc đăng ký thao tác I/O.
2. **Continue:** tiến hành việc khác hoặc cho tác vụ khác chạy.
3. **Completion:** hệ thống báo kết quả sẵn sàng.
4. **Resume/handle:** chương trình xử lý dữ liệu, lỗi, timeout hoặc cancellation.

Với pseudo-code:

~~~text
future = async_read(resource, 4096)
do_other_work()
result = await future
process(result)
~~~

`await` ở đây biểu diễn ý tưởng **đợi kết quả của một công việc đã được biểu diễn bằng future**, không quy định mỗi ngôn ngữ đều có cùng cú pháp hoặc cùng cơ chế I/O bên dưới.

### 19.1. Async không có nghĩa “mọi thứ chạy song song”

Nếu một coroutine `await` I/O và event loop chuyển sang coroutine khác, ta có **concurrency**: nhiều công việc có thể tiến triển xen kẽ. Điều này **khác** việc hai phép tính CPU thật sự chạy đồng thời trên hai lõi (**parallelism**).

### 19.2. Async không đồng nghĩa nhanh hơn với mọi workload

Một chương trình đọc một file rồi xử lý ngay có thể đơn giản và nhanh hơn khi dùng blocking I/O nếu không có công việc độc lập để chồng lấp.

Async thường hữu ích khi có **nhiều thời gian chờ I/O độc lập**: nhiều kết nối mạng, nhiều request DB hoặc nhiều thao tác thiết bị có thể tiến triển trong lúc cùng một thread điều phối.

### 19.3. Một future đã hoàn tất cũng là trường hợp hợp lệ

Nếu dữ liệu đã có sẵn và runtime cho phép, một thao tác async có thể hoàn tất rất nhanh hoặc future đã ở trạng thái completed trước khi bên gọi `await`. Không nên giả định “mỗi `await` chắc chắn nhường CPU cho một task khác”.

## 20. Python asyncio: mô hình coroutine và event loop

Python `asyncio` cung cấp một API mức cao để viết chương trình I/O concurrent, thường dựa trên event loop và những cơ chế khác nhau tùy nền tảng.

~~~python
import asyncio


async def fetch_mock(name: str, delay: float) -> str:
    print("start", name)
    await asyncio.sleep(delay)
    print("finish", name)
    return name


async def main():
    results = await asyncio.gather(
        fetch_mock("A", 0.1),
        fetch_mock("B", 0.1),
    )
    print(results)


asyncio.run(main())
~~~

`asyncio.sleep` mô phỏng **một khoảng đợi không chặn event loop**; nó không thực hiện I/O mạng thật. Nếu các tác vụ được chạy concurrent như trong `gather`, tổng thời gian lý tưởng có thể gần hơn độ trễ của một tác vụ thay vì tổng các độ trễ, nhưng thời gian thực còn phụ thuộc scheduling và overhead.

Thứ tự bắt đầu/kết thúc được hiển thị trong ví dụ có thể tùy cách điều phối khi các thời điểm sát nhau; không nên dùng chính xác thứ tự các dòng log làm một bảo đảm API nếu không có đồng bộ rõ ràng.

### 20.1. async def định nghĩa coroutine function

~~~python
async def read_data():
    return 42

coroutine_object = read_data()
~~~

Gọi `read_data()` tạo **coroutine object**; thân coroutine không tự được thực thi trọn vẹn chỉ vì tạo đối tượng. Muốn nó được thực thi cần `await` hoặc lập lịch bằng task/runner phù hợp.

### 20.2. await là điểm phối hợp tác vụ

~~~python
async def task():
    data = await some_async_operation()
    return process(data)
~~~

Khi awaitable chưa hoàn tất, coroutine có thể nhường điều khiển cho event loop để công việc khác chạy. Nhưng nếu `process(data)` là một hàm CPU-bound kéo dài và không nhường, nó có thể **chặn chính thread event loop**.

### 20.3. create_task: lập lịch công việc có vòng đời riêng

~~~python
async def main():
    task = asyncio.create_task(fetch_mock("A", 0.1))

    # Có thể thực hiện những việc khác ở đây.
    result = await task
    print(result)
~~~

`create_task` đăng ký coroutine để được event loop thực thi. Phải **quản lý vòng đời task**, đợi/thu lỗi hoặc hủy đúng cách. Việc tạo task rồi “quên luôn” có thể làm lỗi không được xử lý hoặc tác vụ sống lâu hơn request ban đầu.

### 20.4. Không dùng time.sleep trong event loop cho việc đợi

~~~python
# SAI nếu mục tiêu là đợi mà không giữ event loop:
async def bad():
    import time
    time.sleep(1)

# Cách thích hợp khi cần nhường event loop:
async def good():
    await asyncio.sleep(1)
~~~

`time.sleep` chặn thread đang chạy event loop; `asyncio.sleep` là primitive lập lịch để nhường. Trong ứng dụng thật, không phải thay mọi `sleep` bằng await là giải quyết xong blocking: các thư viện DB/file/network cũng phải được chọn và tích hợp đúng với runtime.

## 21. Asyncio streams: đọc và ghi một message có ranh giới

Để thiết kế giao thức TCP, hãy phân biệt **stream byte** với **message ứng dụng**. Một cách tạo ranh giới message là **length prefix**: gửi bốn byte unsigned big-endian mang độ dài payload, rồi gửi đúng payload ấy.

~~~text
+-------------------------------+-----------------------+
| 4-byte length (big-endian)    | payload length bytes  |
+-------------------------------+-----------------------+
~~~

### 21.1. Ví dụ server echo với giới hạn dữ liệu

~~~python
import asyncio

MAX_FRAME = 1_048_576  # Giới hạn payload 1 MiB theo giao thức ví dụ


async def handle_client(reader, writer):
    try:
        while True:
            try:
                header = await reader.readexactly(4)
            except asyncio.IncompleteReadError as exc:
                if exc.partial == b"":
                    break  # EOF trước khi bắt đầu một header mới
                raise ConnectionError("Header bị cắt giữa chừng") from exc

            length = int.from_bytes(header, byteorder="big")
            if length > MAX_FRAME:
                raise ValueError("Frame vượt giới hạn")

            payload = await reader.readexactly(length)

            response = len(payload).to_bytes(4, "big") + payload
            writer.write(response)
            await writer.drain()

    except (asyncio.IncompleteReadError, ConnectionError, ValueError):
        pass  # Ví dụ minh họa: production phải log và có policy rõ.
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass


async def main():
    server = await asyncio.start_server(handle_client, "127.0.0.1", 8765)

    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
~~~

**Phạm vi ví dụ:** server chỉ lắng nghe loopback, không có authentication/TLS, rate limit, idle timeout, xử lý đầy đủ các lỗi vận hành hay quản lý lượng kết nối. Không dùng nguyên vẹn làm máy chủ Internet công khai.

### 21.2. Vì sao cần readexactly?

`readexactly(4)` giúp lấy đủ bốn byte header hoặc ném `IncompleteReadError` nếu stream đóng trước khi đủ. Sau đó `readexactly(length)` thu thập đủ payload được khai báo.

**Giới hạn `MAX_FRAME` phải được kiểm tra trước khi cấp/tích lũy payload**, để tránh peer không tin cậy khai báo độ dài cực lớn khiến chương trình dùng bộ nhớ quá mức.

### 21.3. writer.write và writer.drain có vai trò khác nhau

- `writer.write(data)` đưa byte vào lớp đệm gửi của transport/runtime theo hợp đồng của asyncio.
- `await writer.drain()` áp dụng cơ chế flow control: có thể đợi khi buffer vượt ngưỡng cao và tiếp tục khi giảm đến mức thích hợp.

`drain` **không phải một ACK của ứng dụng nhận**, không cho biết đối tác đã parse message, và càng không chứng minh message đã được lưu bền vững.

### 21.4. Bất đồng bộ vẫn phải xử lý EOF, timeout và lỗi

Nếu peer chỉ gửi 2 byte rồi im lặng mà không đóng, `readexactly(4)` có thể chờ mãi nếu ứng dụng không đặt deadline/timeout. Với server thật cần **idle timeout**, bảo vệ chống client gửi rất chậm, giới hạn kết nối và cơ chế dừng hủy.

### 21.5. “Tạo một coroutine” không phải “tạo một thread”

`asyncio.start_server` thường phục vụ nhiều connection bằng event loop; coroutine riêng có thể cùng tiến triển nhờ các điểm await. Một event loop có thể phục vụ nhiều tác vụ trên **một thread**, trong khi CPU-bound handler vẫn có thể cản những tác vụ khác.

## 22. I/O file và bất đồng bộ: phải nhìn cơ chế phía dưới

Một thao tác file có thể:

- Được thực hiện **blocking** trong thread hiện tại.
- Được đưa tới **worker thread pool** và trả future cho event loop.
- Dùng cơ chế async/completion ở mức OS nếu API, kernel và filesystem hỗ trợ theo điều kiện.
- Truy cập qua `mmap`, khi đọc có thể gặp page fault mà mã nguồn không có syscall `read` ở mỗi đoạn.

### 22.1. Python asyncio.to_thread với file blocking

~~~python
import asyncio


def count_lines(path: str) -> int:
    with open(path, "r", encoding="utf-8") as f:
        return sum(1 for _ in f)


async def main():
    count = await asyncio.to_thread(count_lines, "sample.txt")
    print("lines =", count)


# asyncio.run(main()) chỉ thực thi khi đã có sample.txt hợp lệ.
~~~

Ở đây `count_lines` thực hiện thao tác file **đồng bộ trong worker thread**, còn event loop có thể làm việc khác trong khi `await` chưa có kết quả. Không được gọi đây là bằng chứng rằng kernel đã thực thi thao tác file theo một kiểu async thuần không có thread.

### 22.2. Worker pool không vô hạn

Nếu có 10000 yêu cầu file đồng thời nhưng pool chỉ có một số worker hữu hạn, tác vụ có thể phải xếp hàng. Một API trả future nhanh không có nghĩa mọi I/O ngay lập tức chạy song song; cần quản lý:

- Số worker.
- Kích thước hàng đợi.
- Độ lớn buffer và đối tượng chờ.
- Deadline và cancellation.
- Chi phí context switching và tài nguyên file.

### 22.3. Hủy await không tự dừng syscall đang chạy trong thread

Nếu một coroutine chờ `to_thread(...)` bị hủy, không được suy rằng lệnh `read` đã bắt đầu ở worker **chắc chắn dừng tức thì**. Worker có thể tiếp tục chạy tới khi công việc blocking kết thúc; phải thiết kế khả năng hủy/đóng tài nguyên phù hợp với API.

### 22.4. Page cache không đồng nghĩa non-blocking

Một lần đọc file có thể nhanh vì page cache hit, nhưng lời gọi vẫn là **blocking API** theo hợp đồng; nếu trang không sẵn hoặc cần xử lý metadata, nó có thể mất thời gian. “Thông thường trả nhanh” không đồng nghĩa “không bao giờ chờ”.

## 23. So sánh bốn mô hình điều phối I/O

| Mô hình | Cách tổ chức | Điểm mạnh | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| **Blocking tuần tự** | Một thread lần lượt gọi read/write | Dễ hiểu, code trực tiếp | Một I/O chậm giữ luồng chính không làm việc khác |
| **Blocking nhiều thread** | Mỗi công việc/nhóm kết nối ở thread riêng | Dùng API đơn giản, tích hợp thư viện sync | Thread, stack, scheduling, tranh chấp và giới hạn pool |
| **Non-blocking + readiness loop** | Ít thread quản lý nhiều descriptor, phản ứng với events | Phù hợp nhiều kết nối I/O-bound | State machine, partial I/O, backpressure, fairness |
| **Async completion/coroutine** | Submit I/O và nhận completion, chương trình dùng future/await | Dễ biểu đạt nhiều việc chờ đồng thời | Phụ thuộc runtime/API, cancellation và quản lý task |
| **Hybrid** | Event loop + pool CPU/file + DB async | Linh hoạt giữa I/O và tính toán | Nhiều loại hàng đợi, độ phức tạp quản trị |

### 23.1. Không có một mô hình “luôn tốt nhất”

Một công cụ CLI đọc file rồi in kết quả có thể không cần event loop. Một server hàng chục nghìn kết nối ít dữ liệu mỗi kết nối có thể hưởng lợi từ readiness/async. Một workload tính toán nặng cần thread/process hoặc accelerator phù hợp để thực sự tận dụng nhiều lõi.

### 23.2. Chi phí cần đo

- Số connection/task đang mở.
- Thread count và memory overhead.
- Số syscall và context switches.
- Throughput và latency p50/p95/p99.
- Queue length, số sự kiện would-block.
- CPU utilization và những task bị đói.
- I/O bytes, cache hit, page faults và độ trễ DB/mạng.

Không thể chỉ nhìn số request/s mà bỏ qua lỗi, timeout, dữ liệu hỏng hoặc resource leak.

## 24. Backpressure: khi producer nhanh hơn consumer

Giả sử client tạo 100 MB/s dữ liệu nhưng server chỉ xử lý 10 MB/s trong một thời gian dài. Nếu không có cách **làm chậm producer** hoặc giới hạn hàng đợi, lượng dữ liệu chờ tăng trung bình khoảng:

\[
100-10=90\text{ MB/s}
\]

trong mô hình không có ràng buộc khác. Sau 10 giây, lượng tồn đọng có thể lên tới khoảng **900 MB** nếu hệ thống vẫn nhận hết và chưa tràn giới hạn.

### 24.1. Backpressure là một dạng tín hiệu điều hòa tốc độ

Backpressure có thể xuất hiện dưới nhiều hình thức:

- Buffer socket đầy khiến blocking `send` phải đợi.
- Non-blocking `send` trả would-block.
- Event-loop writer `drain` tạm chờ.
- Bounded application queue đầy khiến producer phải đợi/được báo từ chối.
- Giao thức nhận giảm cửa sổ nhận hoặc gửi tín hiệu ứng dụng giảm tốc.
- API trả lỗi quá tải (ví dụ một HTTP status phù hợp) thay vì tiếp tục nhận vô hạn.

### 24.2. Hàng đợi có giới hạn trong asyncio

~~~python
import asyncio

queue = asyncio.Queue(maxsize=100)


async def producer(items):
    for item in items:
        await queue.put(item)  # Có thể chờ khi queue đầy.


async def consumer():
    while True:
        item = await queue.get()
        try:
            await process_item(item)
        finally:
            queue.task_done()
~~~

Đây là **mẫu khái niệm**: `process_item` chưa được định nghĩa, thiếu tín hiệu dừng consumer và phối hợp task lifetime. Điểm đáng học là `maxsize` tạo giới hạn số phần tử hàng đợi, còn `await queue.put` tạo cơ chế đợi khi đầy.

**Chú ý:** giới hạn 100 **phần tử** không phải giới hạn 100 byte. Nếu mỗi phần tử chứa một payload vài MB, RAM vẫn có thể tăng mạnh. Cần cân nhắc quota theo **tổng số byte**, số request và các tài nguyên khác.

### 24.3. Backpressure khác bỏ dữ liệu

Một hệ thống có thể chọn:

1. **Đợi:** bảo toàn dữ liệu nhưng tăng độ trễ.
2. **Từ chối:** báo quá tải rõ ràng.
3. **Loại bỏ:** chấp nhận mất dữ liệu theo hợp đồng, ví dụ telemetry không quan trọng.
4. **Gom/ghi đè:** giữ giá trị mới nhất thay vì mọi sự kiện trung gian.
5. **Spill-to-disk:** chuyển hàng chờ sang lưu trữ, tăng độ bền nhưng thêm I/O/chi phí quản lý.

Không được tự bỏ sự kiện thanh toán/ghi điểm nếu hợp đồng yêu cầu xử lý chính xác từng bản ghi. Chính sách overflow là một **quyết định nghiệp vụ**.

## 25. TCP flow control, congestion control và bộ đệm

Một TCP connection có thể có các bộ đệm ở hai phía:

~~~text
Ứng dụng gửi
    |
    v
send buffer của kernel
    |
    v
TCP stack / mạng
    |
    v
receive buffer của peer
    |
    v
Ứng dụng nhận
~~~

### 25.1. Flow control

**Receive window** và cơ chế TCP flow control giúp bên gửi không làm bên nhận tràn khả năng nhận dữ liệu TCP theo giao thức. Nếu ứng dụng nhận đọc chậm, receive buffer có thể đầy và bên gửi bị giới hạn khả năng đẩy thêm.

### 25.2. Congestion control

**Congestion control** là cơ chế khác: điều chỉnh tốc độ theo tình trạng nghẽn mạng trên đường truyền. Có thể xảy ra trường hợp bên nhận còn chỗ nhưng mạng đang nghẽn, khiến việc truyền vẫn bị giới hạn.

### 25.3. send thành công không phải receipt từ ứng dụng

Ngay cả khi kernel báo đã tiếp nhận toàn bộ bytes, vẫn chưa biết peer:

- Có nhận đủ ở tầng TCP hay chưa.
- Có gọi `recv` hay chưa.
- Có xử lý xong message hay chưa.
- Có commit thay đổi xuống DB hay chưa.

Muốn có **end-to-end guarantee**, ứng dụng phải thiết kế message ID, acknowledgment, timeout/retry và xử lý trùng lặp phù hợp.

### 25.4. TCP không giữ ranh giới message

Hai lần `send(b"A")` và `send(b"B")` có thể được `recv` ở bên kia trả `b"AB"` trong một lần, hoặc chia thành các byte riêng. Ngược lại một lần `send(b"HELLO")` có thể được đọc qua nhiều `recv`.

Không dùng “mỗi recv là một message” như quy tắc chung của TCP.

## 26. Buffer, text encoding và việc dữ liệu bị chia tại ranh giới byte

Giao thức mạng truyền **byte**, còn ứng dụng có thể làm việc với **chuỗi Unicode**. Một ký tự Unicode có thể được biểu diễn bằng nhiều byte UTF-8.

Ví dụ:

~~~python
message = "đ"
encoded = message.encode("utf-8")
print(encoded)       # b'\xc4\x91' trong biểu diễn bytes
print(len(encoded))  # 2
~~~

Hai byte UTF-8 có thể đến qua **hai lần recv khác nhau**. Nếu giải mã riêng từng chunk mà không giữ trạng thái, chương trình có thể gặp lỗi giải mã hoặc thay thế ký tự không mong muốn.

### 26.1. Dùng incremental decoder hoặc tích lũy frame trước

Hai hướng hợp lý:

- Tích lũy byte cho **một frame đã biết độ dài**, rồi giải mã cả frame.
- Dùng một **incremental decoder** giữ trạng thái những byte của ký tự chưa hoàn tất giữa các chunk.

Không được suy rằng `len(text)` (số ký tự theo ngữ nghĩa Python) luôn bằng `len(text.encode("utf-8"))` (số byte mã hóa).

### 26.2. Buffer không tự quyết định message boundaries

Một buffered reader có thể trả byte theo line, độ dài cố định hoặc một lượng hiện có, nhưng ứng dụng phải xác định **định dạng giao thức**:

- Delimiter như `\n`, với quy tắc escape nếu delimiter có thể có trong payload.
- Length prefix.
- Định dạng record có header và checksum.
- Định dạng streaming với parser lưu trạng thái.

Một protocol parser cần kiểm tra **giới hạn độ dài**, dữ liệu cắt cụt, byte không hợp lệ, timeout và khả năng DoS do đối tác gửi chậm.

## 27. Timeout và deadline: giới hạn thời gian chờ

Một thao tác I/O có thể chờ rất lâu khi peer chậm, mất mạng, thiết bị treo hoặc hệ thống quá tải. **Timeout** đặt giới hạn cho một thao tác/chặng cụ thể; **deadline** xác định thời điểm muộn nhất mà **cả công việc** được phép tiếp tục.

### 27.1. Per-operation timeout khác end-to-end deadline

Giả sử đọc một message cần:

1. Nhận 4 byte header.
2. Nhận 100 byte payload.
3. Ghi kết quả ra socket.

Nếu mỗi bước có timeout riêng **5 giây**, tổng thời gian có thể vượt 5 giây đáng kể (ít nhất 15 giây trong mô hình ba bước), mặc dù từng bước đều “đúng timeout”.

Nếu yêu cầu toàn bộ hoàn thành trong **5 giây**, cần một **deadline chung** được kiểm tra trên tất cả chặng, thay vì làm mới đồng hồ cho mỗi lượt partial read/write.

### 27.2. Python asyncio.timeout cho một nhóm thao tác

Với **Python 3.11 trở lên**, có thể dùng:

~~~python
import asyncio


async def exchange(reader, writer, payload: bytes) -> bytes:
    async with asyncio.timeout(5.0):
        writer.write(len(payload).to_bytes(4, "big") + payload)
        await writer.drain()

        header = await reader.readexactly(4)
        length = int.from_bytes(header, "big")
        if length > 1_048_576:
            raise ValueError("Phản hồi quá dài")
        return await reader.readexactly(length)
~~~

`asyncio.timeout(5.0)` đặt giới hạn thời gian tương đối cho **vùng lệnh bên trong**, không riêng từng `await`. Khi hết hạn và việc hủy được xử lý bình thường, ngữ cảnh chuyển thành `TimeoutError` bên ngoài.

Ví dụ giả định `reader`, `writer` là streams đã kết nối theo một protocol có phản hồi length-prefix. Code sản xuất phải xử lý connection cleanup, lỗi transport, validation dữ liệu, logic retry và đặc điểm API.

### 27.3. Timeout không bảo đảm hủy công việc bên ngoài

Timeout phía client chỉ nói **client không nhận kết quả đúng thời điểm cần**. Server có thể đã:

- Nhận một phần hoặc tất cả request.
- Đang chờ DB.
- Ghi dữ liệu và commit thành công.
- Gửi response nhưng đường mạng làm response không tới.

Vì thế, timeout không tự có nghĩa “không có tác dụng phụ”, đặc biệt khi thao tác là **tạo đơn hàng, ghi điểm hoặc chuyển tiền**.

### 27.4. Dùng đồng hồ monotonic cho deadline

Để tính khoảng thời gian, đồng hồ **monotonic** thường phù hợp hơn wall-clock vì không bị chỉnh ngược/tiến bởi thay đổi giờ hệ thống theo cùng cách.

Ý tưởng:

~~~text
deadline = monotonic_now + 5s

trước mỗi lần đợi:
    remaining = deadline - monotonic_now
    if remaining <= 0:
        timeout
    else:
        wait(maximum=remaining)
~~~

Không tự cộng các timeout độc lập nếu muốn giới hạn **tổng thời gian**.

## 28. Cancellation: dừng chờ không đồng nghĩa hoàn tác thao tác I/O

**Cancellation** là yêu cầu dừng một tác vụ. Trong bất đồng bộ, việc hủy có thể được chuyển tới coroutine ở điểm `await` và buộc nó giải phóng tài nguyên.

### 28.1. finally để cleanup

~~~python
import asyncio


async def communicate(reader, writer):
    try:
        data = await reader.read(4096)
        return data
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass
~~~

Khi coroutine hoàn tất bình thường, lỗi hoặc bị hủy theo cơ chế hủy task, `finally` giúp bắt đầu cleanup. Nhưng **không có bảo đảm mọi kiểu kết thúc tiến trình** đều thực thi `finally` (ví dụ tiến trình bị kill ngay lập tức).

### 28.2. Hủy task async khác dừng thread worker

Nếu thao tác file được giao cho `asyncio.to_thread`, việc hủy coroutine đang chờ **không buộc syscall blocking trong worker dừng ngay**. Worker có thể tiếp tục thao tác và gây tác dụng phụ ngay cả khi request bên ngoài đã timeout.

### 28.3. Hủy request có thể cần phối hợp protocol

Với một yêu cầu DB hoặc server từ xa, một lệnh cancel phía client chỉ chắc chắn thay đổi trạng thái phía client trong phạm vi API cho phép. Để biết phía server có dừng thật hay không cần hợp đồng protocol/driver.

Nếu hủy sau khi server đã commit, cancellation không tự rollback kết quả đã lưu.

### 28.4. Dọn các buffer có chứa dữ liệu nhạy cảm

Một buffer của request bị hủy có thể còn chứa dữ liệu trong RAM cho đến khi được tái sử dụng/thu hồi. Nếu xử lý bí mật, cần dùng thư viện và cơ chế quản lý dữ liệu nhạy cảm phù hợp, không cho rằng `del data` hoặc GC tự bảo đảm zeroization trong mọi runtime.

## 29. Retry, idempotency và “không biết bên kia đã làm gì”

Khi I/O lỗi hoặc timeout, nhiều chương trình thử lại. Nhưng **thử lại vô điều kiện** có thể tạo tác dụng phụ trùng.

### 29.1. Một request ghi điểm bị timeout

~~~text
Client                     Server                    Database
  | POST complete S-101       |                         |
  |-------------------------->|                         |
  |                           | COMMIT completed=true   |
  |                           |------------------------>|
  |                           |       OK                |
  |                           |<------------------------|
  |<--- response bị mất ------X                         |
  |                           |                         |
  | TIMEOUT                   |                         |
  | retry POST ...            |                         |
~~~

Nếu server thiết kế “mỗi POST tăng completed_count lên 1”, retry có thể **tăng hai lần**. Client không thể suy từ timeout rằng transaction ban đầu đã thất bại.

### 29.2. Idempotency key

Một cách thiết kế an toàn hơn là mỗi thao tác nghiệp vụ mang **định danh yêu cầu duy nhất**:

~~~json
{
  "request_id": "req-2026-0001",
  "student_id": "S-101",
  "lesson_id": "CS-05",
  "action": "complete"
}
~~~

Server có thể lưu `request_id` cùng kết quả trong một giao dịch phù hợp. Khi nhận lại đúng cùng id, server trả kết quả đã biết thay vì thực hiện một lần cập nhật nghiệp vụ mới.

**Điều kiện quan trọng:** cơ chế dedup phải được triển khai **bền vững, nguyên tử với tác dụng phụ liên quan** theo yêu cầu. Chỉ tạo một UUID rồi không lưu/kiểm tra ở server không làm retry trở nên idempotent.

### 29.3. At-most-once và at-least-once

- **At-most-once:** hệ thống cố tránh thực hiện thao tác hơn một lần, nhưng có thể bỏ lỡ việc thực hiện nếu lỗi.
- **At-least-once:** hệ thống có thể gửi/thi hành lặp lại để tăng khả năng xử lý, nên bên tiêu thụ phải chấp nhận duplicate.
- Cụm “exactly-once” cần xác định rõ **phạm vi và cơ chế** (ví dụ hiệu ứng được deduplicate trong một transaction), không thể suy từ việc dùng TCP hoặc một thư viện async.

### 29.4. Retry có giới hạn và backoff

Khi server quá tải, client retry ngay hàng nghìn lần có thể khiến hệ thống càng tệ. Một chính sách thường cân nhắc:

- Chỉ retry lỗi **tạm thời** hoặc thao tác có hợp đồng an toàn khi retry.
- Dùng **exponential backoff** có jitter thích hợp.
- Đặt tổng số lần thử và **deadline chung**.
- Chú ý idempotency.
- Quan sát retry rate và trạng thái quá tải của server.

Không phải mọi lỗi như authentication failed, dữ liệu không hợp lệ hay xung đột nghiệp vụ đều nên retry.

## 30. I/O cơ sở dữ liệu: đợi truy vấn cũng là đợi I/O

Một truy vấn DB từ dịch vụ có thể trải qua:

~~~text
App
 |
 v
DB driver / connection pool
 |
 v
Socket + network
 |
 v
DB server: parse, lock, buffer pool, disk, CPU
 |
 v
Result packets
 |
 v
App parse / xử lý
~~~

### 30.1. Driver blocking

Trong một dịch vụ dùng **driver đồng bộ**, lời gọi:

~~~python
rows = db_connection.execute(query)
~~~

có thể giữ thread chờ network/server trả kết quả theo API. Trong thời gian ấy, scheduler có thể cho thread khác chạy, nhưng thread hiện tại không thực hiện câu lệnh tiếp theo cho đến khi lời gọi trả.

### 30.2. Driver async

Một driver async có thể cung cấp một API kiểu:

~~~text
rows = await db.execute(query, params)
~~~

Cú pháp này là **mã minh họa**, không phải API có thật của mọi thư viện DB. Nó cho phép coroutine đợi kết quả mà event loop có thể tiến hành tác vụ khác, với điều kiện driver/runtime tích hợp đúng.

**Async DB driver không tự làm câu SQL chạy nhanh hơn trên DB server.** Nếu DB lock lâu, scan bảng lớn hoặc chờ ổ đĩa, độ trễ truy vấn vẫn có thể cao.

### 30.3. Connection pool là tài nguyên hữu hạn

Nếu có 10 kết nối DB trong pool và 1000 coroutine cùng yêu cầu query, nhiều coroutine phải **đợi có connection rảnh**. Dùng async không tạo vô hạn kết nối mà không có chi phí.

Một pool quá lớn có thể làm DB quá tải; pool quá nhỏ tạo hàng chờ. Kích thước phù hợp cần đo theo tải, giới hạn DB, độ trễ và số giao dịch đồng thời.

### 30.4. Streaming kết quả thay vì đọc hết

Một số driver hỗ trợ **streaming/cursor**, đọc kết quả theo lô. Điều này có thể giảm peak memory khi query trả nhiều dòng, đổi lại cần quản lý lifetime cursor/transaction và giữ connection lâu hơn trong lúc tiêu thụ.

### 30.5. Transaction và I/O completion

`await db.execute(...)` hoàn tất không đồng nghĩa transaction đã commit nếu API/DB đang dùng giao dịch tường minh. Và `commit` thành công theo driver phải được hiểu trong hợp đồng DB, không tự suy ra mọi replica đã áp dụng hay backup đã hoàn thành.

## 31. Ghi log và file: thông lượng, độ trễ và độ bền

Một dịch vụ thường ghi rất nhiều dòng log hoặc sự kiện. Ba mục tiêu có thể xung đột:

1. **Thông lượng:** ghi được nhiều bản ghi mỗi giây.
2. **Độ trễ quan sát:** log xuất hiện nhanh cho người theo dõi.
3. **Độ bền:** bản ghi sống qua crash/mất điện trong phạm vi hợp đồng.

### 31.1. Buffering theo lô

Gom log thành những block rồi ghi có thể giảm syscall và chi phí I/O. Nhưng nếu process bị kill trước khi flush, dữ liệu còn ở **buffer user space** có thể không được chuyển xuống kernel.

### 31.2. Flush từng dòng

Flush mỗi dòng giảm độ trễ chuyển dữ liệu qua tầng thư viện, nhưng có thể tăng overhead và không đồng nghĩa lưu bền ở thiết bị.

### 31.3. fsync theo lô

Một ứng dụng yêu cầu durability có thể chọn đồng bộ theo **mỗi bản ghi** hoặc **mỗi batch**, tùy hợp đồng chấp nhận mất mát tối đa và thiết kế journal. Đồng bộ mỗi bản ghi có thể tốn đáng kể thông lượng, nhưng đồng bộ theo lô có thể để lại cửa sổ rủi ro nếu mất điện.

Không có một tần suất flush/fsync tối ưu chung cho mọi hệ thống.

### 31.4. Không để logging blocking giữ event loop lâu

Nếu event loop gọi trực tiếp một logger có thể chờ file I/O đáng kể, nó có thể trì hoãn những connection khác. Có thể dùng logger bất đồng bộ với **bounded queue**, nhưng phải quyết định khi đầy: chặn, loại bỏ loại log ít quan trọng hoặc báo lỗi. Với log kiểm toán bắt buộc, không được âm thầm bỏ dữ liệu.

## 32. Zero-copy và mmap: tránh một số lượt sao chép không cần thiết

**Zero-copy** là tên chung cho những kỹ thuật cố **giảm số lần sao chép dữ liệu qua các buffer user/kernel hoặc giữa các thành phần**, không nhất thiết nghĩa là toàn bộ dữ liệu không bao giờ được di chuyển trong phần cứng.

### 32.1. Đường đi thông thường

Một đường đọc file rồi gửi socket có thể gồm:

~~~text
Storage -> page cache -> user buffer -> socket buffer -> NIC
~~~

Sơ đồ mang tính khái niệm: các hệ điều hành/driver có thể dùng DMA, scatter-gather và cơ chế riêng; không phải mọi mũi tên đều đại diện đúng một lần CPU memcpy.

### 32.2. sendfile và các cơ chế tương tự

Trên OS hỗ trợ, API như `sendfile` có thể chuyển dữ liệu giữa file và socket theo đường giảm sao chép vào **buffer của ứng dụng**.

Lợi ích tiềm năng:

- Ít CPU dùng cho copy.
- Ít áp lực bộ nhớ ứng dụng.
- Phục vụ file tĩnh lớn hiệu quả hơn trong một số trường hợp.

Giới hạn: hỗ trợ và semantics phụ thuộc OS, descriptor, phiên bản và những lớp như TLS. Không được kết luận sendfile luôn zero-copy tuyệt đối ở mọi cấu hình.

### 32.3. mmap

`mmap` ánh xạ file hoặc vùng bộ nhớ theo cơ chế virtual memory, giúp ứng dụng truy cập nội dung theo địa chỉ thay vì gọi `read` từng đoạn. Nhưng:

- Lần đọc có thể gây **page fault**.
- Trang có thể được OS nạp từ storage.
- Bộ nhớ còn phải có lifetime hợp lệ.
- Đồng bộ nội dung sửa đổi cần cơ chế phù hợp.
- File bị thu nhỏ hoặc lỗi I/O có thể gây hành vi/lỗi đặc thù nền tảng.

**Memory-mapped I/O không có nghĩa mọi truy cập là không chặn hoặc không tốn I/O.**

### 32.4. Buffer ownership với async completion

Khi một API submit thao tác I/O bất đồng bộ mà dữ liệu nguồn/đích được cung cấp qua con trỏ/buffer, chương trình cần giữ buffer **còn sống và không bị sửa trái hợp đồng** cho tới mốc completion phù hợp.

Nếu giải phóng hoặc tái sử dụng buffer quá sớm, kernel/driver có thể ghi/đọc vào vùng không còn hợp lệ. High-level runtime có thể quản lý phần này, nhưng raw async APIs thường đòi người lập trình giữ đúng lifetime.

## 33. An toàn và bảo mật khi xử lý I/O không tin cậy

Các lỗi phổ biến ở I/O mạng/file không chỉ là hiệu năng; chúng còn ảnh hưởng **tính đúng và an toàn**.

### 33.1. Length prefix không được tin mù quáng

Nếu peer khai frame dài 4 GiB nhưng ứng dụng chỉ cho phép 1 MiB, parser phải **từ chối trước khi cấp bộ nhớ tương ứng**. Không được cấp một buffer theo số nguyên từ mạng rồi mới quyết định kiểm tra giới hạn.

### 33.2. Slow client

Một client có thể gửi từng byte rất chậm để giữ connection lâu và chiếm tài nguyên. Server nên cân nhắc:

- Idle timeout.
- Deadline cho header/payload.
- Giới hạn connection đồng thời.
- Byte-rate hoặc quota phù hợp.
- Bounded receive/send buffers.
- Admission control và chính sách quá tải.

### 33.3. Compression bombs và decode

Giới hạn độ dài **dữ liệu nén** không đủ nếu giải nén có thể tạo dữ liệu cực lớn. Cần quota theo cả dữ liệu đầu vào, kích thước giải nén, thời gian CPU và mức độ lồng nhau nếu format hỗ trợ.

### 33.4. Dữ liệu UTF-8 có thể chia ở biên chunk

Nếu nhận một phần byte của ký tự đa byte, parser phải đợi byte còn lại hoặc dùng incremental decoder. Không tùy tiện bỏ byte lỗi theo chính sách không được đặc tả.

### 33.5. TLS là một lớp I/O có trạng thái riêng

Khi dùng TLS, việc socket ở tầng TCP có dấu hiệu readable/writable **không đủ** để kết luận rằng thao tác ứng dụng tương ứng chắc chắn không chặn theo mô hình của thư viện TLS; quá trình handshake và mã hóa có thể cần thêm lượt đọc/ghi.

Thư viện TLS có thể trả trạng thái “cần đọc thêm” hoặc “cần ghi thêm” theo API tương ứng. Cần tích hợp với event loop/driver theo tài liệu, không thao tác raw socket như thể byte TCP là dữ liệu application plaintext.

### 33.6. Không coi event-driven là biện pháp phòng thủ đầy đủ

Event loop giúp giảm overhead nhiều thread trong một số workload, nhưng không tự cung cấp authentication, authorization, chống request flood, parsing an toàn hay transaction. Các lớp bảo vệ cần được thiết kế riêng.

## 34. Đo hiệu năng I/O: throughput, latency và Little's Law

Phân tích I/O nên dùng ít nhất hai trục:

- **Throughput:** số byte hoặc request xử lý mỗi giây.
- **Latency:** thời gian một request mất từ điểm bắt đầu tới điểm hoàn tất đã định nghĩa.

Một hệ thống có throughput cao vẫn có thể có **tail latency** xấu khi hàng đợi dài.

### 34.1. Latency trung bình và percentiles

Một hệ thống có 99 request xử lý trong 10 ms nhưng 1 request mất 5 giây không thể được mô tả đầy đủ bằng một con số trung bình đơn lẻ. Các chỉ số `p50`, `p95`, `p99` và số timeout giúp quan sát **đuôi phân bố**.

### 34.2. Little's Law ở hệ thống ổn định

Với một hệ thống ổn định, theo điều kiện thích hợp:

\[
L=\lambda W,
\]

trong đó:

- `L` là số công việc trung bình đang ở trong hệ thống.
- `\lambda` là tốc độ hoàn thành/đến trung bình nhất quán theo phạm vi đo.
- `W` là thời gian một công việc ở trong hệ thống theo cùng phạm vi.

Ví dụ, nếu dịch vụ ổn định xử lý trung bình **200 request/giây** và mỗi request mất trung bình **0,05 giây**, số request đồng thời trung bình trong hệ thống:

\[
L=200\times0.05=10.
\]

Đây là quan hệ giữa **các trung bình ở trạng thái ổn định**, không tự cho kích thước queue tối ưu hay bảo đảm p99 latency của workload biến động.

### 34.3. Async nhiều request làm tăng yêu cầu buffer

Giả sử **1000 kết nối** mỗi kết nối giữ **256 KiB** dữ liệu chờ trong bộ nhớ:

\[
1000\times256\text{ KiB}=250\text{ MiB}.
\]

Chỉ riêng các payload đã cần khoảng **250 MiB**, chưa tính object runtime, socket, task, metadata và các buffer ở tầng khác. Một event loop ít thread **không có nghĩa mức dùng RAM tự rất thấp**.

### 34.4. Hệ thống có thể bị giới hạn ở các tầng khác nhau

| Quan sát | Giả thuyết cần kiểm tra |
| --- | --- |
| CPU thấp, nhiều thread đang đợi | I/O blocking hoặc lock |
| CPU cao, vòng lặp bắt `EAGAIN` liên tục | Busy polling, thiếu đợi readiness |
| Queue length tăng liên tục | Producer nhanh hơn consumer |
| Kết nối TCP có send buffer đầy | Peer/mạng không tiêu thụ kịp |
| Read latency file lần đầu cao, lần sau thấp | Page cache và I/O storage |
| Event loop lag cao | CPU-bound handler hoặc API blocking trên event loop |
| Tail latency DB lớn | Pool wait, lock, query plan hoặc server/storage |
| RSS tăng theo số connection | Buffer/task không giới hạn hoặc retention |
| Throughput lớn nhưng người dùng thấy chậm | Batching/queueing làm tăng latency |

Mỗi hàng là **giả thuyết**, không phải kết luận; cần đối chiếu metrics, traces và workload thật.

### 34.5. Benchmark các mô hình I/O phải công bằng

Muốn so blocking thread pool với event loop:

1. Đảm bảo cùng protocol và cùng validation.
2. Dùng cùng kích thước payload, connection count và dữ liệu.
3. Xác nhận kết quả và tỷ lệ lỗi tương đương.
4. Đo cả throughput, latency, RAM, CPU và timeout.
5. Phân biệt CPU-bound với I/O-bound.
6. Không đưa I/O log nặng vào vòng xử lý của riêng một biến thể.
7. Theo dõi giới hạn fd, connection pool, hệ điều hành và tài nguyên bên nhận.
8. Lặp lại dưới nhiều mức tải; tránh chỉ báo cáo điểm đỉnh tốt nhất.

**Không kết luận async luôn nhanh hơn**: lợi ích và overhead phụ thuộc số công việc chờ có thể chồng lấp, độ phức tạp handler, runtime, tài nguyên và hệ thống bên ngoài.

## 35. Ví dụ readiness với select: chỉ đọc socket đang có sự kiện

Để thấy khác biệt giữa **đợi readiness** và **đọc dữ liệu**, xét đoạn Python sau:

~~~python
import select

def handle_ready(sockets):
    """sockets là danh sách socket TCP đã kết nối, non-blocking."""
    readable, _, _ = select.select(sockets, [], [], 1.0)

    for sock in readable:
        try:
            data = sock.recv(4096)
        except BlockingIOError:
            continue  # Readiness có thể thay đổi trước khi recv.

        if data == b"":
            print("peer closed sending")
        else:
            print("received", len(data), "bytes")
~~~

**Giả định**: `sockets` chứa những socket TCP hợp lệ đã thiết lập kết nối và ở chế độ non-blocking; code chỉ minh họa một lượt xử lý, chưa có đăng ký liên tục, dọn socket, lỗi kết nối, protocol framing hoặc xử lý những trạng thái OS khác.

### 35.1. Từng bước

1. `select.select(..., 1.0)` có thể **đợi tối đa khoảng 1 giây** cho sự kiện phù hợp; nếu không có, trả những danh sách rỗng theo hợp đồng.
2. Với mỗi socket trong `readable`, ứng dụng **gọi `recv`** để thực sự lấy byte.
3. Nếu trong lúc ấy trạng thái thay đổi và `recv` báo would-block, vòng xử lý **không giả định đây là EOF**.
4. Nếu `recv` trả `b""` trong tình huống đọc TCP với `n>0`, cần xử lý half-close/EOF.
5. Nếu trả byte dương, cần đưa vào **buffer parse**; không tự coi đó là một message hoàn chỉnh.

### 35.2. Vì sao ví dụ này không tự hoàn chỉnh một server?

Một server cần thêm:

- Socket listen và chấp nhận connection mới.
- Đăng ký/tháo đăng ký sự kiện khi socket mở/đóng.
- Hàng đợi gửi theo connection và xử lý partial send.
- Bộ phân tích message, giới hạn độ dài và timeout.
- Đảm bảo không có handler CPU-heavy chạy quá lâu.
- Logging, metrics, xử lý lỗi và cleanup.
- Giới hạn số connection và backpressure.

**Readiness là một kỹ thuật điều phối**, không phải một giao thức ứng dụng hoặc framework đầy đủ.

## 36. Ca tổng hợp: nhập kết quả học tập qua mạng

Giả sử dịch vụ **COMPUTER_SCIENCE_FUNDAMENTALS** nhận hàng nghìn sự kiện:

~~~text
student_id = S-101
lesson_id  = OS-07
event      = completed
request_id = evt-0001
~~~

Mỗi sự kiện cần được xác thực, ghi xuống DB theo quy tắc chống trùng và trả xác nhận cho client.

### 36.1. Đường dữ liệu

~~~text
                  CLIENT
                    |
                    | TCP/TLS: length + payload
                    v
             RECV SOCKET BUFFER
                    |
                    v
           APP RECEIVE/FRAME BUFFER
                    |
                    | đủ header + đủ payload
                    v
          PARSE / AUTH / VALIDATE
                    |
                    v
        BOUNDED WORK QUEUE / LIMITER
                    |
                    v
             ASYNC DB QUERY
                    |
                    | transaction + request_id
                    v
             COMMIT RESULT
                    |
                    v
             RESPONSE BUFFER
                    |
                    v
         TCP SEND + writer.drain
                    |
                    v
                  CLIENT
~~~

Mỗi mũi tên có thể có **buffer, chờ, lỗi và giới hạn riêng**. Chưa có gì bảo đảm toàn bộ chuỗi chạy trong một thao tác nguyên tử.

### 36.2. Mô hình trạng thái của một request

~~~text
NEW
 |
 v
RECEIVING_HEADER
 | đủ 4 byte
 v
RECEIVING_PAYLOAD
 | đủ n byte, n không vượt giới hạn
 v
VALIDATING
 | hợp lệ và có quyền
 v
WAITING_FOR_DB_CAPACITY
 | lấy được slot/connection
 v
COMMITTING
 | commit hoặc xác định kết quả cũ theo request_id
 v
QUEUED_RESPONSE
 | có chỗ trong send buffer
 v
SENDING
 | hoàn tất gửi theo API transport
 v
FINISHED

Bất kỳ bước nào cũng có thể chuyển tới ERROR / TIMEOUT / CANCELLED.
~~~

**FINISHED** trong sơ đồ chỉ nói tới trạng thái **xử lý request của server** theo hợp đồng; phía client muốn xác nhận nghiệp vụ phải đọc và giải mã phản hồi. Trạng thái server không thể được suy trực tiếp từ một lần `send` của client.

### 36.3. Vì sao cần nhiều giới hạn?

| Tài nguyên | Giới hạn minh họa | Lý do |
| --- | --- | --- |
| Header | Cố định 4 byte | Không cần cấp buffer lớn trước khi biết độ dài |
| Payload | Tối đa 1 MiB | Hạn chế cấp phát theo dữ liệu client |
| Kết nối | Số lượng tối đa theo capacity | Ngăn cạn file descriptor/RAM |
| Request đang xử lý DB | Ví dụ semaphore/pool giới hạn | Không dồn vô hạn vào DB |
| Hàng đợi ứng dụng | Bounded queue, quota theo byte | Tạo backpressure |
| Thời gian nhận | Deadline cho header/payload | Chống client gửi quá chậm |
| Thời gian DB | Timeout theo quy tắc driver | Giữ ngân sách request |
| Response queue | Quota theo connection | Tránh peer đọc chậm gây tăng RAM |

**Các giới hạn cụ thể là quyết định thiết kế**, không có một con số tối ưu chung. Một payload 1 MiB trong ví dụ server ở mục trước chỉ là lựa chọn minh họa.

### 36.4. Một lỗi thường gặp: coi socket writable là request đã xử lý

Giả sử server đã gọi `writer.write(response)` và `await writer.drain()` thành công. Điều này có thể cho thấy tiến độ trong **các buffer gửi của server**, nhưng không chứng minh:

- Client đã nhận và đọc phản hồi.
- Client đã lưu kết quả trong máy.
- Client không bị ngắt trước khi xử lý message.
- Tác vụ bên ngoài liên quan đã hoàn tất nếu chưa có transaction acknowledgment.

Do đó logic về **thành công nghiệp vụ** phải gắn với trạng thái transaction/commit được định nghĩa, không phụ thuộc vào thời điểm đẩy bytes qua socket.

### 36.5. Khi bị timeout ở giữa giao dịch

Giả sử client timeout khi chờ DB commit và thử lại `request_id="evt-0001"`:

1. Server kiểm tra `request_id` trong kho dữ liệu chống trùng.
2. Nếu request đã được áp dụng, trả lại kết quả tương ứng.
3. Nếu chưa, thực hiện update với kiểm soát đồng thời và ghi dấu request trong transaction phù hợp.
4. Nếu DB chưa thể cho kết luận, trả trạng thái cần retry/tra cứu theo hợp đồng.

Chỉ tạo một biến `seen = set()` trong process **không đủ** bảo vệ khi có nhiều instance hoặc process khởi động lại.

### 36.6. Chọn mô hình I/O nào?

- **Rất ít kết nối:** blocking I/O với một hoặc vài thread có thể đơn giản và đủ tốt.
- **Nhiều kết nối thời gian chờ dài:** non-blocking + event loop hoặc API async phù hợp thường giúp giảm số thread cần thiết.
- **Thao tác file hoặc thư viện legacy chỉ hỗ trợ blocking:** có thể cân nhắc worker pool có giới hạn.
- **CPU-bound parse/biến đổi dữ liệu lớn:** cần quản lý tài nguyên tính toán riêng, tránh giữ event loop.
- **DB là nút thắt:** giảm số request vào DB, tối ưu query/transaction, giới hạn concurrency; đổi từ sync sang async không tự làm query nhanh hơn.

### 36.7. Cách đo sau khi triển khai

Trước khi kết luận phương án tốt hơn, đo:

- End-to-end latency `p50/p95/p99` và tỷ lệ timeout.
- Số connection, số task, số bytes đang chờ.
- Queue wait time, thời gian chờ DB pool.
- Tỷ lệ would-block/partial I/O, event-loop lag.
- Dung lượng RAM theo connection/request.
- Số lỗi parse, reset và retry.
- Số update trùng bị deduplicate thành công.
- Tỷ lệ thành công nghiệp vụ có đối soát dữ liệu.

**Một hệ thống nhanh nhưng ghi trùng hoàn thành bài học không phải hệ thống đúng.** I/O tối ưu phải bảo toàn tính đúng và hợp đồng nghiệp vụ.

## 37. Bài tập có đáp án và lời giải

Hãy tự trả lời trước khi xem đáp án. Những bài có số liệu dùng **mô hình được cho trong đề**, không coi đó là thông số cố định của một hệ điều hành thực.

### Bài 1. Buffered có đồng nghĩa blocking không?

**Đề:** Một socket TCP non-blocking vẫn dùng send buffer/receive buffer của kernel. Nó là I/O có đệm hay không có đệm?

**Đáp án:** Nó vẫn **có buffer**. “Non-blocking” nói về cách lời gọi ứng xử khi chưa thể tiến, còn “buffered” nói về nơi dữ liệu được lưu tạm. Hai tính chất **độc lập**.

### Bài 2. Flush đã bền vững chưa?

**Đề:** Python gọi `f.write(...)` rồi `f.flush()`. Có thể khẳng định dữ liệu đã nằm bền trên SSD không?

**Đáp án:** **Không.** `flush` đẩy buffer thư viện xuống tầng dưới theo hợp đồng stream; kernel và thiết bị có thể còn cache. Cần cơ chế durability phù hợp, ví dụ `fsync` cùng hợp đồng filesystem/OS/thiết bị, nếu yêu cầu lưu bền.

### Bài 3. Print bị đệm

**Đề:**

~~~python
print("A", end="")
print("B")
~~~

Vì sao trong một số trường hợp người dùng không thấy `A` ngay sau lệnh đầu?

**Đáp án:** Vì stdout có thể được buffer ở thư viện/runtime; lệnh đầu không có newline và không yêu cầu flush. Chế độ line/block buffering phụ thuộc môi trường. Lệnh thứ hai hoặc flush có thể làm nội dung xuất hiện tùy stream.

### Bài 4. Blocking thread và CPU

**Đề:** Một thread đang blocking ở `recv`. Có thể kết luận CPU của máy bị thread ấy chiếm 100% không?

**Đáp án:** **Không.** OS thường có thể cho thread ngủ/chờ và lập lịch các thread/process khác. Một vòng **busy polling non-blocking** mới dễ tiêu tốn CPU cao nếu không đợi sự kiện.

### Bài 5. Một lần recv có đủ message không?

**Đề:** Peer gửi 100 byte trong một lần `send`, bên nhận dùng TCP `recv(100)`. Có bảo đảm nhận đủ đúng 100 byte trong một lần không?

**Đáp án:** **Không.** TCP là byte stream; lời gọi có thể trả ít hơn 100 byte. Muốn đọc đủ, cần lặp và xử lý EOF/lỗi hoặc dùng API `readexactly` với quy tắc tương ứng.

### Bài 6. Phân biệt EOF và would-block

**Đề:** Socket TCP non-blocking đang mở, không có byte sẵn. `recv` thông thường trả `b""` hay báo would-block?

**Đáp án:** Trong trường hợp chưa có dữ liệu nhưng kết nối vẫn còn mở, thường báo **`EAGAIN/EWOULDBLOCK`** qua API. `b""` với yêu cầu đọc dương có ý nghĩa EOF/peer đóng chiều gửi ở tình huống thích hợp. Không được đồng nhất hai trạng thái.

### Bài 7. Partial read

**Đề:** Cần nhận đúng 10 byte. Lần `recv` đầu trả 4 byte, lần sau trả 3 byte. Còn cần bao nhiêu byte?

**Đáp án:** `10−4−3=3` byte. Những byte đã nhận phải được ghép **đúng thứ tự**; không được đọc lại từ offset ban đầu hoặc coi 7 byte là thông điệp hoàn chỉnh.

### Bài 8. Partial send

**Đề:** Payload 12 byte. `send` trả lần lượt 5, 4 và 3. Sau mỗi lượt, offset là gì?

**Đáp án:** Lần lượt **5, 9, 12**. Đến offset 12 mới hoàn tất việc giao toàn bộ byte cho API gửi theo mô hình. Điều đó chưa chứng minh peer đã đọc.

### Bài 9. Would-block khi ghi

**Đề:** Một socket non-blocking đã gửi được 5/12 byte rồi gặp `EAGAIN`. Có nên bắt đầu gửi lại từ byte 0 sau khi writable không?

**Đáp án:** **Không.** Phải gửi từ **offset 5**, nếu không sẽ lặp prefix 5 byte đã được socket tiếp nhận.

### Bài 10. EINTR

**Đề:** POSIX `write` báo `-1` và `errno=EINTR` trong tình huống được phép thử lại. Có nên coi đây chắc chắn là lỗi file bị hỏng?

**Đáp án:** **Không.** `EINTR` thường liên quan lời gọi bị tín hiệu ngắt. Có thể thử lại theo hợp đồng phù hợp, nhưng phải tôn trọng deadline, cancellation và chính sách xử lý tín hiệu.

### Bài 11. O_NONBLOCK của regular file

**Đề:** Bật `O_NONBLOCK` trên regular file rồi đọc. Có thể hứa mọi lần đọc không phải chờ thiết bị không?

**Đáp án:** **Không.** Hiệu lực và tính hữu ích của cờ này khác nhau theo loại descriptor và OS; I/O file còn chịu page cache, page fault, thiết bị và những khâu khác.

### Bài 12. Busy polling

**Đề:**

~~~python
while True:
    try:
        sock.recv(1024)
    except BlockingIOError:
        continue
~~~

Tại sao cách này có thể tốn CPU?

**Đáp án:** Khi không có dữ liệu, chương trình gọi syscall và bắt ngoại lệ **liên tục** mà không đợi readiness. Đây là busy polling. Cần event notification hoặc cách đợi phù hợp.

### Bài 13. select báo readable

**Đề:** `select` trả một socket readable. Có thể kết luận `recv(4096)` chắc chắn trả 4096 byte không?

**Đáp án:** **Không.** Socket readable có thể do có ít byte, EOF hoặc trạng thái lỗi. Phải gọi `recv` và kiểm tra kết quả thực tế.

### Bài 14. select có chặn không?

**Đề:** Một event loop gọi `select` với timeout chưa hết và không có descriptor sẵn sàng. Thread đó có thể ngủ/chờ không? Điều này có mâu thuẫn với dùng non-blocking sockets không?

**Đáp án:** Có thể **chờ ở `select`**, và **không mâu thuẫn**. Event loop chờ **nhiều nguồn sự kiện** cùng lúc; socket vẫn được dùng non-blocking khi thực hiện `recv/send`.

### Bài 15. Level-triggered

**Đề:** Socket còn 100 byte. Handler level-triggered đọc 20 byte và quay lại chờ. Vì sao có thể tiếp tục nhận readable event?

**Đáp án:** Vì còn **80 byte** trong buffer; điều kiện readable vẫn còn theo mô hình LT.

### Bài 16. Edge-triggered

**Đề:** Với epoll ET, handler đọc một phần dữ liệu rồi đợi event mới mà không drain tới `EAGAIN`. Điều gì có thể sai?

**Đáp án:** Phần dữ liệu còn lại có thể không tự gây edge mới, khiến chương trình **bỏ sót tiến độ/treo**. Cần theo quy tắc ET, thường dùng socket non-blocking và đọc tới would-block, EOF hoặc lỗi phù hợp.

### Bài 17. Readiness so với completion

**Đề:** API A thông báo “socket có thể đọc”; API B thông báo “yêu cầu đọc số 17 hoàn tất với 200 byte”. A và B thuộc hai mô hình nào?

**Đáp án:** A là **readiness notification**, B là **completion notification**. A đòi ứng dụng tự thực hiện/kiểm tra `read`, còn B cung cấp trạng thái của thao tác đã được submit.

### Bài 18. await có tạo thread mới không?

**Đề:** Mỗi lần Python chạy `await reader.read(...)`, có chắc OS tạo thêm một thread không?

**Đáp án:** **Không.** Nhiều coroutine có thể được điều phối trên một event loop/thread. Cơ chế bên dưới tùy API và runtime.

### Bài 19. time.sleep trong coroutine

**Đề:** Một coroutine gọi `time.sleep(2)` trên thread event loop. Các coroutine khác trong cùng thread có thể bị chậm không?

**Đáp án:** **Có.** `time.sleep` chặn thread. Nếu mục tiêu là đợi bằng timer mà nhường event loop, dùng `await asyncio.sleep(2)`.

### Bài 20. File async qua thread

**Đề:** `await asyncio.to_thread(read_big_file, path)` có chứng minh I/O file do kernel thực hiện theo một async syscall không?

**Đáp án:** **Không.** Hàm `read_big_file` có thể blocking bên trong worker thread; coroutine gọi đợi tương lai kết quả mà event loop vẫn xử lý task khác.

### Bài 21. Hủy tác vụ

**Đề:** Client hủy coroutine đang chờ `to_thread(write_file)`. Có thể kết luận file không bị ghi không?

**Đáp án:** **Không.** Worker có thể tiếp tục chạy. Phải hiểu hợp đồng cancellation và tác dụng phụ đã/đang xảy ra.

### Bài 22. Frame length-prefix

**Đề:** Bốn byte header là `00 00 01 02` theo hệ hex, big-endian. Payload dài bao nhiêu byte?

**Đáp án:**

\[
0x0102=1\times256+2=258.
\]

Server phải kiểm tra **258** không vượt giới hạn và có đủ byte payload trước khi coi frame hoàn chỉnh.

### Bài 23. Header bị chia

**Đề:** Peer gửi header 4 byte nhưng TCP trao 2 byte trong lần đọc đầu, 2 byte trong lần sau. Có phải dữ liệu hỏng không?

**Đáp án:** Không nhất thiết. TCP có thể chia byte stream thành các chunk bất kỳ. Parser cần **tích lũy đủ header** hoặc dùng `readexactly(4)` với xử lý EOF/timeout.

### Bài 24. UTF-8 nhiều byte

**Đề:** Ký tự `"đ"` được mã hóa UTF-8 bằng hai byte. Nếu mỗi byte đến trong một lần recv riêng, có nên dùng `chunk.decode("utf-8")` độc lập cho từng byte không?

**Đáp án:** **Không.** Mỗi chunk có thể chứa một phần ký tự; cần tích lũy frame hoặc dùng **incremental decoder**.

### Bài 25. Buffer capacity

**Đề:** Một producer tạo 80 MB/s, consumer xử lý 30 MB/s và hệ thống tiếp tục nhận toàn bộ dữ liệu. Sau 4 giây, lượng tồn đọng tăng khoảng bao nhiêu, bỏ qua yếu tố khác?

**Đáp án:**

\[
(80-30)\times4=200\text{ MB}.
\]

Nếu không backpressure/giới hạn, hàng đợi có thể tăng không bền vững.

### Bài 26. Queue maxsize

**Đề:** `asyncio.Queue(maxsize=100)` có bảo đảm dung lượng dữ liệu không vượt 100 byte không?

**Đáp án:** **Không.** `maxsize` giới hạn **số phần tử**, không giới hạn tổng kích thước byte của payload trong những phần tử ấy.

### Bài 27. writer.drain

**Đề:** `await writer.drain()` hoàn tất; có chắc peer đã ghi phản hồi vào database không?

**Đáp án:** **Không.** `drain` liên quan flow control của transport. Muốn biết peer đã xử lý nghiệp vụ, cần **application-level acknowledgment**.

### Bài 28. Timeout với retry

**Đề:** Client POST cập nhật điểm bị timeout, sau đó gửi lại cùng nội dung. Có chắc POST đầu không thực hiện không?

**Đáp án:** **Không.** Server có thể đã commit. Cần idempotency/transaction hoặc tra cứu trạng thái theo request ID để retry an toàn.

### Bài 29. Timeout theo chặng

**Đề:** Ba chặng mỗi chặng timeout 5 giây. Có đảm bảo request tổng thể không vượt 5 giây không?

**Đáp án:** **Không.** Tổng có thể vượt 5 giây đáng kể. Cần deadline chung và giới hạn thời gian còn lại ở mỗi chặng.

### Bài 30. Little's Law

**Đề:** Hệ thống ổn định hoàn thành trung bình 150 request/giây; thời gian trong hệ thống trung bình 80 ms. Số request trong hệ thống trung bình bằng bao nhiêu?

**Đáp án:**

\[
L=150\times0.08=12.
\]

Đây là trung bình theo điều kiện Little's Law, không phải p99 concurrency hoặc capacity tối đa.

### Bài 31. File write và fsync

**Đề:** Vì sao một service ghi `f.write(...); f.flush()` vẫn có thể cần `os.fsync`?

**Đáp án:** `flush` giải quyết buffer thư viện, còn `fsync` yêu cầu đồng bộ xuống tầng lưu trữ theo hợp đồng OS/filesystem. Những bảo đảm bền vững cụ thể phải xét thiết bị và metadata liên quan.

### Bài 32. Mô hình phù hợp cho ít kết nối

**Đề:** Một công cụ chỉ đọc một file nhỏ rồi kết thúc. Có bắt buộc dùng event loop để nhanh hơn không?

**Đáp án:** **Không.** Blocking I/O đơn giản có thể dễ hiểu và đủ nhanh. Async hữu ích khi có những thao tác chờ có thể chồng lấp đáng kể.

### Bài 33. Mô hình cho nhiều kết nối mạng

**Đề:** Một dịch vụ giữ rất nhiều socket mostly idle. Tại sao một event loop readiness/async có thể giúp?

**Đáp án:** Nó cho phép ít thread **đợi nhiều socket** và chỉ xử lý khi có sự kiện, thay vì giữ một thread blocking riêng cho từng kết nối. Nhưng vẫn cần quản lý task/buffer, backpressure và CPU-bound work.

### Bài 34. CPU-bound handler

**Đề:** Handler bất đồng bộ thực hiện 2 giây tính toán không có điểm nhường trên thread event loop. Những kết nối khác có bị ảnh hưởng không?

**Đáp án:** **Có.** Async I/O không tự song song hóa tính toán CPU. Có thể cần thiết kế chia việc hoặc dùng worker/process thích hợp.

### Bài 35. Completion không phải durability

**Đề:** Một API báo “đã hoàn tất thao tác ghi vào buffer kernel”. Có đủ để khẳng định dữ liệu vẫn tồn tại sau mất điện không?

**Đáp án:** Không. Cần biết **mốc completion** đang nói tới và hợp đồng đồng bộ lưu bền ở tầng thiết bị/file/DB.

### Bài 36. TLS và readiness

**Đề:** TCP socket đã writable; một thao tác gửi plaintext qua thư viện TLS có chắc thực hiện được mà không cần thêm bước đọc mạng không?

**Đáp án:** Không. TLS handshake và trạng thái mã hóa có thể yêu cầu đọc/ghi ở nhiều bước; phải tuân theo hợp đồng thư viện TLS và event loop.

## 38. Các ngộ nhận phổ biến và cách sửa

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Buffered, blocking và async là ba kiểu loại trừ nhau.” | Chúng mô tả những **khía cạnh khác nhau**, có thể kết hợp. |
| “Có buffer nghĩa là lời gọi không bao giờ chặn.” | Buffer hữu hạn; khi đầy, flush hoặc I/O tầng dưới có thể phải chờ. |
| “Non-blocking có nghĩa không còn buffer.” | Socket non-blocking vẫn sử dụng buffer kernel. |
| “Non-blocking nghĩa là chắc chắn không có syscall tốn thời gian.” | Cờ non-blocking có phạm vi riêng; lock, page fault, thiết bị vẫn có thể tốn thời gian. |
| “Blocking recv giữ CPU ở 100%.” | OS thường cho thread ngủ/chờ và lập lịch công việc khác. |
| “Blocking read(n) luôn trả đủ n byte.” | Có thể trả ít hơn do trạng thái nguồn, EOF, tín hiệu hoặc loại descriptor. |
| “TCP giữ nguyên ranh giới từng send thành từng recv.” | TCP cung cấp **luồng byte**, parser phải tự xác định message. |
| “recv trả rỗng và EAGAIN là như nhau.” | EOF thường là kết thúc chiều đọc; would-block là tạm thời chưa sẵn. |
| “Một lần send luôn gửi hết buffer.” | Có thể partial send, phải theo dõi offset. |
| “Gửi tiếp nên bắt đầu lại từ byte đầu.” | Làm vậy lặp prefix đã gửi; phải tiếp tục từ offset còn lại. |
| “EINTR luôn là lỗi không thể phục hồi.” | Có thể thử lại theo hợp đồng, nhưng phải tôn trọng deadline/cancellation. |
| “Đặt O_NONBLOCK cho regular file là đủ để file I/O không chặn.” | Hiệu lực trên file thường khác socket/pipe, có thể còn đợi tầng khác. |
| “Bắt EAGAIN trong vòng while vô hạn là event-driven.” | Đó thường là **busy polling**; cần đợi readiness. |
| “select trả readable nghĩa recv chắc chắn có payload đầy đủ.” | Readable có thể là một ít byte, EOF hoặc lỗi. |
| “select chặn nên không thể dùng với non-blocking sockets.” | Có thể **đợi nhiều nguồn sẵn sàng** trong select, rồi thao tác socket non-blocking. |
| “ET giống LT, chỉ cần read một lần sau mỗi event.” | ET thường đòi drain đến would-block/EOF để không bỏ sót. |
| “Writable event nghĩa buffer vô hạn.” | Thường chỉ có cơ hội ghi một lượng nào đó; partial write vẫn xảy ra. |
| “Readiness là notification thao tác đã hoàn tất.” | Readiness cho biết **nên thử**; completion cho biết kết quả thao tác submit. |
| “Completion luôn trả đủ số byte yêu cầu.” | Có API/điều kiện trả số byte ít hơn hoặc lỗi, cần kiểm tra. |
| “Async nghĩa là tự tạo thread mới cho mỗi await.” | Nhiều coroutine có thể chạy trên một event loop/thread. |
| “Async nghĩa mọi tính toán CPU tự chạy song song.” | Async thường cải thiện chồng lấp khoảng chờ I/O, không tự tăng số lõi tính toán. |
| “Có async def là thân hàm chạy ngay khi gọi.” | Gọi hàm async Python tạo coroutine object, cần await/lập lịch. |
| “await luôn nhường event loop.” | Awaitable đã hoàn tất có thể trả kết quả ngay; hành vi phụ thuộc trạng thái. |
| “time.sleep trong coroutine là non-blocking.” | Nó chặn thread, bao gồm thread event loop nếu gọi ở đó. |
| “to_thread dùng async syscall file của kernel.” | Nó thường chạy hàm blocking trong worker thread. |
| “Cancel await chắc chắn rollback I/O bên ngoài.” | Công việc đã/đang diễn ra ở thread/server có thể tiếp tục. |
| “writer.drain xác nhận peer đã xử lý response.” | Nó liên quan flow control ở transport, không phải ACK nghiệp vụ. |
| “Flush bảo đảm dữ liệu file bền trước mất điện.” | Flush thư viện và sync bền vững ở OS/thiết bị là hai mốc khác nhau. |
| “Close socket chứng minh server commit.” | Giao thức ứng dụng cần acknowledgment/transaction riêng. |
| “Timeout nghĩa request chắc chắn chưa chạy.” | Server có thể đã commit nhưng response bị mất. |
| “Retry mọi POST là an toàn.” | Cần idempotency, xác nhận trạng thái hoặc hợp đồng riêng. |
| “Async DB driver khiến query SQL chạy nhanh hơn trong DB.” | Nó giúp event loop không chặn; query vẫn chịu DB CPU/I/O/lock/pool. |
| “Queue maxsize giới hạn số byte.” | Nhiều queue giới hạn số **phần tử**, không phải tổng byte. |
| “Producer nhanh hơn consumer vẫn ổn nhờ buffer lớn.” | Buffer hữu hạn; backlog tăng nếu không điều hòa tốc độ. |
| “TLS có thể coi như socket plaintext trong mọi bước non-blocking.” | Handshake và TLS state machine có thể cần read/write xen kẽ. |
| “Không lỗi trong benchmark nghĩa server an toàn.” | Cần validation, timeout, quota, cancellation, security và correctness. |
| “Async luôn nhanh hơn blocking.” | Tùy workload, số kết nối, CPU, I/O, runtime và overhead. |

## 39. Checklist thiết kế I/O có đệm, chặn và bất đồng bộ

Trước khi chọn API hoặc review một luồng I/O, hãy hỏi:

1. **Tài nguyên là gì?** Regular file, pipe, TCP socket, UDP socket, thiết bị, DB hay API mạng?
2. **Đang dùng API nào?** stdio, POSIX syscall, Python streams, event loop, completion queue?
3. **Có buffer ở tầng nào?** Ứng dụng, thư viện, kernel, page cache, thiết bị?
4. **API báo hoàn tất tại mốc nào?** Đã chép vào buffer, syscall hoàn tất, thiết bị xong hay peer ACK?
5. **Thread gọi có thể chặn không?** Nếu có, chặn ở điều kiện nào?
6. **Descriptor có non-blocking hợp lệ không?** Loại tài nguyên có hỗ trợ đúng ngữ nghĩa mong muốn?
7. **Would-block có được xử lý riêng với EOF và lỗi không?**
8. **Partial read/write có được cộng offset chính xác không?**
9. **Có giả định nhầm mỗi recv ứng với một message không?**
10. **Framing đã rõ chưa?** Delimiter, length prefix hoặc parser streaming?
11. **Giới hạn frame có được kiểm tra trước cấp phát không?**
12. **UTF-8/encoding có thể bị tách giữa các chunk không?**
13. **Có xử lý EINTR và các lỗi transport phù hợp không?**
14. **Nếu dùng readiness, có xử lý event rồi thử syscall không?**
15. **Nếu dùng ET, có drain đúng tới would-block/EOF không?**
16. **Có tránh đăng ký writable vô ích khi không có dữ liệu chờ không?**
17. **Nếu dùng async completion, buffer có còn hợp lệ cho tới completion không?**
18. **Có điểm blocking/CPU-heavy nào nằm trên event-loop thread không?**
19. **Tác vụ được tạo ra có được await/thu lỗi/cleanup không?**
20. **Worker pool, socket pool, DB pool có giới hạn phù hợp không?**
21. **Buffer ứng dụng và queue có giới hạn số byte, không chỉ số phần tử, khi cần không?**
22. **Producer nhanh hơn consumer thì áp backpressure thế nào?**
23. **Có deadline end-to-end và timeouts từng chặng thích hợp không?**
24. **Cancellation có dọn resource và nêu rõ tác dụng phụ có thể đã xảy ra không?**
25. **Retry có giới hạn, backoff và điều kiện idempotency không?**
26. **Đã phân biệt flush với fsync/durability chưa?**
27. **Kết quả DB đã commit chưa hay chỉ query/transport hoàn tất?**
28. **Có protocol ACK nếu cần biết bên kia xử lý nghiệp vụ không?**
29. **Có quota bảo vệ khỏi slow client, payload dài và hàng đợi tăng không?**
30. **Đang dùng TLS thì có tích hợp handshake với readiness/async không?**
31. **Đã kiểm tra log và xử lý lỗi đầy đủ nhưng không làm event loop nghẽn không?**
32. **Đã phân biệt concurrency I/O với parallelism CPU không?**
33. **Metrics nào xác nhận nút thắt?** Queue wait, event-loop lag, DB latency, CPU, bandwidth, p99?
34. **Benchmark có giữ cùng protocol, input và kết quả đúng không?**
35. **Khi kết thúc connection/request, tài nguyên và buffer có được giải phóng hợp lệ không?**
36. **Phạm vi kết luận có đúng OS, runtime, descriptor và driver thực tế không?**

## 40. Thuật ngữ cốt lõi

| Thuật ngữ | Giải thích ngắn |
| --- | --- |
| **I/O** | Hoạt động đọc/ghi giữa chương trình và thiết bị/dịch vụ |
| **Buffer** | Vùng lưu dữ liệu tạm để gom, điều hòa hoặc giữ chờ |
| **Buffered I/O** | I/O qua một hay nhiều tầng đệm dữ liệu |
| **Unbuffered I/O** | API không dùng tầng đệm thư viện theo định nghĩa của nó; không phủ nhận buffer kernel |
| **User space** | Không gian thực thi của ứng dụng với quyền truy cập thông thường |
| **Kernel space** | Không gian hệ điều hành quản lý tài nguyên/thiết bị |
| **Page cache** | Cache nội dung trang file do OS quản lý |
| **Blocking I/O** | Lời gọi có thể chờ điều kiện I/O trước khi trả về |
| **Non-blocking I/O** | API có thể báo chưa sẵn thay vì chờ điều kiện I/O cụ thể |
| **Synchronous I/O** | Kết quả thao tác được nhận trực tiếp trong luồng gọi theo hợp đồng |
| **Asynchronous I/O** | Công việc được bắt đầu/submit, kết quả được nhận về sau qua cơ chế tương ứng |
| **File descriptor** | Định danh handle tài nguyên I/O trong tiến trình POSIX |
| **System call** | Lời gọi tới chức năng kernel qua giao diện OS |
| **Stream** | Dòng byte/giá trị được đọc hoặc ghi theo trình tự, không nhất thiết giữ message boundaries |
| **Partial read** | Một lần đọc nhận ít byte hơn giới hạn yêu cầu |
| **Partial write** | Một lần ghi chỉ tiếp nhận một phần dữ liệu |
| **EOF** | End of File/Stream theo ngữ nghĩa API, biểu thị hết dữ liệu theo trạng thái nguồn |
| **EAGAIN/EWOULDBLOCK** | Trạng thái thao tác không thể tiến mà không chờ trong tình huống phù hợp |
| **EINTR** | Lỗi POSIX thường chỉ syscall bị tín hiệu ngắt theo điều kiện quy định |
| **O_NONBLOCK** | Cờ POSIX yêu cầu non-blocking theo kiểu descriptor hỗ trợ |
| **Readiness** | Tín hiệu cho biết có khả năng thực hiện thao tác đọc/ghi theo API |
| **Completion** | Tín hiệu báo thao tác I/O submit đã hoàn tất với trạng thái/kết quả |
| **select/poll** | Nhóm API đợi readiness trên nhiều descriptor |
| **epoll/kqueue** | Nhóm API sự kiện/readiness ở các OS hỗ trợ |
| **IOCP** | Cơ chế completion notification nổi bật của Windows |
| **io_uring** | Giao diện Linux dùng submission/completion queues theo khả năng hỗ trợ |
| **Event loop** | Bộ điều phối đợi sự kiện và chạy các handler/tác vụ |
| **Level-triggered** | Báo readiness khi điều kiện vẫn đang tồn tại theo API |
| **Edge-triggered** | Báo theo chuyển trạng thái readiness; thường cần drain tới would-block |
| **Busy polling** | Liên tục thử thao tác khi chưa sẵn, dễ tiêu tốn CPU |
| **Callback** | Hàm được gọi khi sự kiện/kết quả sẵn sàng |
| **Future/Promise** | Đối tượng đại diện kết quả hiện tại hoặc tương lai của công việc |
| **Coroutine** | Hàm/tác vụ có thể tạm dừng và tiếp tục theo ngữ nghĩa runtime |
| **async/await** | Cú pháp hỗ trợ tổ chức các công việc bất đồng bộ ở ngôn ngữ phù hợp |
| **Concurrency** | Nhiều tác vụ cùng tiến triển trong một khoảng thời gian, có thể xen kẽ |
| **Parallelism** | Nhiều công việc thực sự chạy cùng thời điểm trên nhiều đơn vị thực thi |
| **Thread pool** | Tập worker thread phục vụ các tác vụ được giao |
| **Backpressure** | Cơ chế điều hòa producer khi consumer không theo kịp |
| **Flow control** | Cơ chế hạn chế lượng dữ liệu gửi theo khả năng nhận |
| **Congestion control** | Cơ chế điều chỉnh truyền dữ liệu theo trạng thái nghẽn mạng |
| **High/low watermarks** | Ngưỡng buffer để kích hoạt/giải phóng chờ theo chính sách |
| **Message framing** | Cách xác định ranh giới message trong byte stream |
| **Length prefix** | Header ghi độ dài message/payload theo định dạng |
| **Flush** | Đẩy dữ liệu qua tầng đệm cụ thể theo hợp đồng stream |
| **fsync** | API yêu cầu đồng bộ dữ liệu tệp theo hợp đồng OS/filesystem |
| **Durability** | Tính bền vững dữ liệu sau các lỗi/crash thuộc phạm vi đã cam kết |
| **Timeout** | Giới hạn thời gian chờ cho một thao tác/vùng xử lý |
| **Deadline** | Thời điểm muộn nhất mà công việc được phép chờ/tiếp tục |
| **Cancellation** | Yêu cầu dừng tác vụ, không tự đảo ngược mọi tác dụng phụ |
| **Retry** | Thử lại khi lỗi, phải xét trùng lặp và giới hạn |
| **Idempotency** | Thực hiện lại thao tác theo hợp đồng không gây hiệu ứng nghiệp vụ lặp |
| **Acknowledgment** | Xác nhận ở một tầng protocol rằng điều kiện đã nêu đạt được |
| **Queue length** | Số công việc/byte đang chờ theo cách đo đã định nghĩa |
| **Throughput** | Số request hoặc byte xử lý mỗi giây |
| **Latency** | Thời gian một request/thao tác đi qua phạm vi đang đo |
| **Tail latency** | Phần đuôi của phân bố độ trễ như p95/p99 |
| **Zero-copy** | Nhóm kỹ thuật giảm số lượt sao chép dữ liệu không cần thiết |
| **mmap** | Ánh xạ vùng file/bộ nhớ vào không gian địa chỉ ảo |
| **TLS** | Giao thức bảo vệ dữ liệu trên đường truyền với state machine riêng |

## 41. Tổng kết: hỏi đúng “đợi ở đâu” và “hoàn tất ở tầng nào”

**Buffered I/O** nói tới **dữ liệu đi qua những vùng đệm nào**. Nó có thể giảm syscall, tăng thông lượng hoặc làm chậm thời điểm dữ liệu xuất hiện, nhưng không tự làm thao tác đồng bộ hay bất đồng bộ.

**Blocking I/O** cho phép thread gọi **đợi** tới khi điều kiện của thao tác được đáp ứng, còn **non-blocking I/O** thường báo trạng thái tạm chưa sẵn và trao lại quyền điều khiển. Kết hợp non-blocking descriptor với **readiness notification** giúp một event loop quản lý nhiều nguồn I/O mà không giữ một thread riêng chờ ở mỗi socket.

**Asynchronous I/O** tổ chức việc **bắt đầu công việc rồi nhận kết quả sau**, qua completion, future, callback hoặc coroutine. Nó không mặc định tạo thêm thread, không biến CPU-bound task thành song song và không làm biến mất các buffer hoặc hàng đợi.

Những nguyên tắc quan trọng nhất khi thiết kế thực tế là:

- **Kiểm tra số byte thật sự đọc/ghi**: stream có partial I/O, EOF, would-block và lỗi.
- **Định nghĩa message framing**: TCP chuyển byte, không tự giữ ranh giới thông điệp.
- **Tạo backpressure**: producer không được dùng RAM vô hạn khi consumer chậm.
- **Giữ deadline, cancellation và retry đúng hợp đồng**: timeout không chứng minh tác vụ đã bị hủy hoặc transaction chưa commit.
- **Phân biệt hoàn tất từng tầng**: flush, syscall completion, thiết bị lưu bền và ACK ứng dụng là các mốc khác nhau.
- **Đo đúng nút thắt**: async chỉ có ích khi giúp các khoảng chờ được chồng lấp hoặc giảm tài nguyên, không phải vì cú pháp hiện đại hơn.

Câu hỏi thực hành cần giữ khi đọc một đoạn chương trình là: **“Dữ liệu hiện nằm trong buffer nào, thread nào phải chờ, thao tác này báo hoàn tất theo mốc nào, và điều gì phải xảy ra trước khi ứng dụng được phép coi công việc nghiệp vụ là thành công?”**






