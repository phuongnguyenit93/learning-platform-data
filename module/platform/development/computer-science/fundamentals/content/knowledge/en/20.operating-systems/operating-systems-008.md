# Giao tiếp giữa tiến trình và các cơ chế chia sẻ dữ liệu

Hãy hình dung một nền tảng học tập: tiến trình máy chủ nhận yêu cầu nộp bài, tiến trình chấm bài chạy tác vụ nặng, tiến trình thống kê cập nhật tiến độ, và một dịch vụ khác gửi thông báo. Chúng cần trao đổi dữ liệu như **ID bài làm**, **kết quả chấm**, **trạng thái công việc** và **thông báo lỗi**. Nếu mỗi tiến trình có vùng nhớ riêng, làm thế nào một tiến trình gửi thông tin cho tiến trình khác? Nếu cùng nhìn thấy một vùng dữ liệu, ai bảo đảm các thao tác ghi không đè lên nhau?

Những câu hỏi này thuộc **giao tiếp giữa tiến trình** (*inter-process communication*, **IPC**) và **chia sẻ dữ liệu có đồng bộ**. Hệ điều hành cung cấp những cơ chế như **pipe**, **socket**, **bộ nhớ dùng chung** và các đối tượng đồng bộ. Các thư viện, message broker, tệp và cơ sở dữ liệu xây những cách trao đổi ở tầng cao hơn. Việc chọn cơ chế không chỉ là vấn đề tốc độ: còn liên quan đến **vòng đời dữ liệu, ranh giới tin cậy, thứ tự, tính nguyên tử, giới hạn bộ nhớ, xử lý lỗi và khả năng mở rộng**.

Bài học thuộc chương **Hệ điều hành** trong **COMPUTER_SCIENCE_FUNDAMENTALS**. Ta kết nối các khái niệm với cấu trúc dữ liệu (hàng đợi, bộ đệm vòng), thuật toán (bất biến, điều kiện dừng), biểu diễn thông tin (byte và tuần tự hóa), chương trình và bộ nhớ, hệ điều hành, mạng và cơ sở dữ liệu. Các ví dụ tập trung vào Python và giao diện kiểu Unix; tính khả dụng và bảo đảm chính xác có thể khác giữa các nền tảng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **tiến trình thường có không gian địa chỉ ảo riêng**, còn các luồng trong một tiến trình chia sẻ nhiều vùng nhớ.
2. Phân biệt **trao đổi thông điệp** (*message passing*) với **chia sẻ bộ nhớ** (*shared memory*) và nhận ra chi phí đồng bộ của mỗi cách.
3. So sánh **anonymous pipe**, **named pipe/FIFO**, **socket**, **message queue**, **shared memory**, **memory-mapped file**, tệp thông thường và cơ sở dữ liệu.
4. Hiểu **luồng byte so với thông điệp có ranh giới**, cách đóng gói khung, tuần tự hóa, phiên bản giao thức và kiểm tra đầu vào.
5. Phân tích **race condition**, **lost update**, **critical section**, **mutex**, **semaphore**, **condition variable**, **event**, **atomicity** và **deadlock**.
6. Sử dụng các ví dụ Python để gửi thông điệp qua `multiprocessing.Pipe`/`Queue` và chia sẻ dữ liệu bằng `shared_memory` hoặc `Value` với khóa.
7. Nhận diện tác động của **backpressure**, timeout, hủy tác vụ, crash, retry, thông điệp trùng và thông điệp mất.
8. Thiết kế ranh giới bảo mật cho IPC: quyền, xác thực, phân quyền, độ tin cậy của payload, giới hạn tài nguyên và bí mật.
9. Lựa chọn cơ chế IPC theo nhu cầu thật của một ứng dụng học tập và biết cách kiểm thử, đo hiệu năng, quan sát lỗi.

## 1. Tiến trình, luồng và ranh giới bộ nhớ

**Tiến trình** (*process*) là một ngữ cảnh thực thi do hệ điều hành quản lý. Một tiến trình có trạng thái thực thi, thông tin quyền, tài nguyên và **không gian địa chỉ ảo** theo mô hình OS. **Luồng** (*thread*) là một luồng điều khiển bên trong tiến trình; các luồng cùng tiến trình thường chia sẻ không gian địa chỉ của tiến trình đó.

```text
Tiến trình A                         Tiến trình B
┌───────────────────────────┐       ┌───────────────────────────┐
│ Mã, dữ liệu, heap của A    │       │ Mã, dữ liệu, heap của B    │
│ Luồng A1   Luồng A2       │       │ Luồng B1                  │
│    ↘          ↙           │       │     │                     │
│  Cùng địa chỉ trong A      │       │  Địa chỉ riêng của B       │
└────────────┬──────────────┘       └────────────┬──────────────┘
             │                                   │
             └──── IPC / tài nguyên chia sẻ ─────┘
```

Hai biến trong hai tiến trình có thể in ra **cùng một giá trị địa chỉ ảo**, nhưng điều này **không có nghĩa chúng trỏ tới cùng trang bộ nhớ vật lý hoặc cùng đối tượng**. Việc ánh xạ địa chỉ được quản lý theo từng không gian địa chỉ và các cơ chế chia sẻ được cấu hình.

### 1.1. Cô lập để bảo vệ và quản lý lỗi

Ranh giới tiến trình giúp OS giới hạn truy cập bộ nhớ và tài nguyên. Nếu tiến trình xử lý ảnh bị lỗi, sự cố không nhất thiết phá trực tiếp toàn bộ heap của tiến trình HTTP khác. Nhưng một tiến trình **vẫn có thể gây hại thông qua IPC** nếu giao diện không kiểm tra quyền, dữ liệu đầu vào hay giới hạn tài nguyên.

### 1.2. Luồng không cần cùng cơ chế IPC để dùng biến chung

Hai luồng trong một tiến trình có thể dùng trực tiếp một cấu trúc dữ liệu được chia sẻ, nhưng phải đồng bộ khi có cập nhật cạnh tranh. Hai tiến trình **không tự** nhìn thấy cùng đối tượng list Python chỉ vì hai chương trình import cùng module.

### 1.3. `fork` và copy-on-write không phải «shared mutable memory»

Trong một số hệ Unix-like, `fork` tạo tiến trình con từ tiến trình hiện tại. OS có thể dùng **copy-on-write (COW)** để các trang ban đầu chia sẻ cơ chế lưu trữ vật lý cho tới khi có ghi phù hợp. Tuy vậy, với bộ nhớ thông thường, sửa biến trong tiến trình con **không làm biến tương ứng ở tiến trình cha được cập nhật**.

```python
# Ví dụ chỉ dành cho môi trường hỗ trợ os.fork();
# không phải giải pháp Python chạy mọi nền tảng.
import os

value = 10
pid = os.fork()
if pid == 0:
    value = 99
    print("Child:", value, flush=True)
    os._exit(0)
else:
    os.waitpid(pid, 0)
    print("Parent:", value)  # 10
```

Ví dụ nhằm minh họa **khác biệt trạng thái**, không khuyến nghị gọi `fork` tùy tiện trong ứng dụng đã có nhiều luồng hoặc runtime phức tạp. Các nền tảng/phiên bản Python có chính sách start method khác nhau.

### 1.4. Ranh giới bài toán IPC

Để hai tiến trình cộng tác, ta phải chọn cách truyền **nội dung** hoặc cung cấp một **tài nguyên mà cả hai có thể truy cập**:

- **Message passing:** bên gửi chuyển byte/thông điệp, bên nhận tạo dữ liệu theo cách của mình.
- **Shared state:** hai bên cùng ánh xạ hoặc truy cập một nguồn dữ liệu có trạng thái chung, rồi cần giao thức đồng bộ.

Hai cách này có thể phối hợp. Ví dụ một tiến trình đặt dữ liệu lớn vào shared memory nhưng gửi **tên vùng, vị trí và kích thước** qua một socket.

## 2. Các nhóm cơ chế giao tiếp

| Cơ chế | Đơn vị trao đổi | Phạm vi thường gặp | Đồng bộ hoặc đặc điểm quan trọng |
| --- | --- | --- | --- |
| **Anonymous pipe** | Luồng byte một chiều | Các tiến trình có quan hệ tạo/kế thừa descriptor | Có bộ đệm giới hạn, EOF theo vòng đời đầu ghi |
| **Named pipe/FIFO** | Luồng byte | Các tiến trình trên cùng máy có thể mở một tên FIFO | Có thể chặn khi mở/đọc/ghi; không phải kho lưu bền vững |
| **Unix-domain socket** | Luồng byte hoặc datagram tùy loại | Cùng máy trên nền tảng hỗ trợ | Kết nối hai chiều, kiểm soát quyền/định danh peer tùy OS |
| **TCP socket** | Luồng byte có thứ tự trong một kết nối | Cùng máy hoặc qua mạng | Không bảo toàn ranh giới thông điệp ứng dụng |
| **UDP socket** | Datagram | Cùng máy hoặc qua mạng | Có ranh giới datagram, nhưng không bảo đảm giao hàng/thứ tự |
| **Message queue OS** | Thông điệp theo cơ chế hàng đợi | Cùng máy hoặc môi trường hỗ trợ | Giới hạn kích thước, quyền, quy tắc ưu tiên tùy API |
| **Queue thư viện tiến trình** | Đối tượng được serialize hoặc payload theo API | Tiến trình được tổ chức qua thư viện | Khả năng chạy xuyên host hoặc bền vững tùy hiện thực |
| **Shared memory** | Byte/vùng nhớ | Chủ yếu trên cùng máy | Nhiều bên cùng đọc/ghi, phải đồng bộ |
| **Memory-mapped file** | Byte trên vùng ánh xạ | Có thể chia sẻ giữa tiến trình trên cùng hệ thống file | Hiển thị ghi, flush và độ bền tùy mô hình OS |
| **File / database** | Bản ghi hoặc tài liệu | Cục bộ hoặc mạng | Quyền, khóa/giao dịch, hiệu năng và tính bền vững |
| **Message broker** | Thông điệp ứng dụng | Nhiều tiến trình/máy | Hàng đợi, retry, xác nhận, lưu bền tùy sản phẩm/cấu hình |

Đây là bản đồ khái niệm, không phải khẳng định mọi hệ điều hành có đầy đủ tất cả API. Ví dụ **Unix-domain socket** không được hỗ trợ giống nhau trên mọi nền tảng; **Windows named pipe** có tính năng riêng và không đồng nhất hoàn toàn với FIFO kiểu POSIX.

### 2.1. Các trục lựa chọn thực tế

Trước khi chọn cơ chế, hỏi:

1. Hai bên có ở **cùng máy** hay **khác máy**?
2. Cần truyền **luồng byte**, **thông điệp nhỏ**, hay **khối dữ liệu lớn**?
3. Dữ liệu chỉ cần sống khi cả hai tiến trình còn chạy, hay phải **bền vững khi crash**?
4. Cần truyền **một chiều**, **hai chiều**, hay **một-nhiều**?
5. Có nhiều bên ghi đồng thời không? **Ai là chủ sở hữu trạng thái?**
6. Nếu bên nhận chậm hoặc chết, bên gửi sẽ **chặn, bỏ dữ liệu, lưu lại hay báo lỗi**?

Một lựa chọn ít lời gọi hệ thống không đương nhiên là lựa chọn tốt nhất nếu nó đẩy gánh nặng đồng bộ và khôi phục lỗi sang ứng dụng.

## 3. Luồng byte không tự có ranh giới thông điệp

Khi bên gửi viết hai đoạn:

```text
Gửi:  "ABC"      sau đó "DEF"
```

bên nhận một **stream** có thể quan sát:

```text
Đọc lần 1: "AB"
Đọc lần 2: "CDEF"
```

hoặc một cách phân mảnh/gộp khác. Số lần `send`/`write` ở bên gửi không phải số lần `recv`/`read` ở bên nhận.

### 3.1. Cần một cách đóng khung (*framing*)

Các giao thức thường dùng:

- **Độ dài cố định:** mỗi bản ghi có kích thước đã biết.
- **Tiền tố độ dài:** gửi kích thước rồi đúng số byte dữ liệu.
- **Dấu phân cách:** ví dụ một dòng JSON kết thúc bằng newline, có quy tắc escape phù hợp.
- **Cấu trúc giao thức có header:** có version, loại thông điệp, độ dài, checksum hoặc các trường liên quan.

Ví dụ khung đơn giản:

```text
┌───────────────────┬──────────────────────────────────┐
│ 4 byte độ dài N   │ N byte payload UTF-8/JSON        │
└───────────────────┴──────────────────────────────────┘
```

Nếu không giới hạn `N`, bên gửi không đáng tin cậy có thể yêu cầu cấp phát một lượng bộ nhớ rất lớn. **Đóng khung và giới hạn kích thước** là một phần của hợp đồng an toàn.

### 3.2. Ranh giới datagram có điểm khác

UDP và socket datagram bảo toàn ý niệm **một datagram** ở tầng vận chuyển, nhưng vẫn có thể bị mất, đến lệch thứ tự hoặc bị cắt bớt nếu bộ đệm nhận quá nhỏ theo cơ chế API. Nó không tự biến payload thành một đối tượng Python/JSON hợp lệ.

**Đơn vị chuyển tải** và **ý nghĩa nội dung** là hai tầng riêng.

## 4. Anonymous pipe: nối đầu ra của tiến trình với đầu vào tiến trình khác

**Pipe** kiểu Unix thường có một đầu đọc và một đầu ghi. Một bên gửi byte vào bộ đệm do kernel quản lý; một bên khác đọc byte từ đó. Thường dùng khi shell hoặc chương trình cha thiết lập đường giao tiếp giữa những tiến trình.

### 4.1. Pipeline trong shell

```bash
# Minh họa trên shell Unix-like:
printf '%s\n' 'lesson:71' 'lesson:72' 'course:7' | grep '^lesson:'
```

Ý tưởng: stdout của `printf` nối với stdin của `grep` qua pipe. Phần lọc dữ liệu do chương trình nhận thực hiện; kernel không hiểu ý nghĩa «lesson».

### 4.2. EOF phụ thuộc số đầu ghi còn mở

Giả sử tất cả bên ghi đã **đóng descriptor đầu ghi**, bên đọc có thể nhận EOF sau khi dữ liệu trong pipe đã hết. Nếu một tiến trình vô tình **giữ bản sao descriptor đầu ghi**, bên đọc có thể chờ EOF mãi dù tiến trình gửi chính đã kết thúc.

Việc dọn dẹp **cả hai đầu pipe không dùng nữa** là một phần của thiết kế đúng.

### 4.3. Bộ đệm hữu hạn và chặn

Pipe có **dung lượng hữu hạn**, không phải vùng RAM vô hạn. Nếu bên ghi đẩy dữ liệu nhanh hơn bên đọc, thao tác ghi có thể **chặn** hoặc trả tín hiệu lỗi/thông báo không sẵn sàng ở chế độ nonblocking.

Nếu bên đọc đóng đầu đọc, ghi vào pipe không còn người đọc có thể gây `SIGPIPE` hoặc lỗi tương ứng trên Unix-like. Không phải mọi lỗi pipe đều là «hết dữ liệu».

### 4.4. Python `subprocess`: giao tiếp với tiến trình con

```python
import subprocess
import sys

script = (
    "import sys\n"
    "for line in sys.stdin:\n"
    "    print(line.strip().upper())\n"
)

completed = subprocess.run(
    [sys.executable, "-c", script],
    input="lesson 71\nlesson 72\n",
    text=True,
    capture_output=True,
    timeout=5,
    check=True,
)
print(completed.stdout)
# LESSON 71
# LESSON 72
```

Trong ví dụ, thư viện tạo tiến trình con, cung cấp stdin, nhận stdout/stderr và chờ kết thúc theo hợp đồng `subprocess.run`. `text=True` xử lý mã hóa/giải mã văn bản theo cấu hình hiện hành; đối với giao thức nhị phân, cần quản lý `bytes` và encoding tường minh.

**Lưu ý bảo mật:** danh sách tham số `[sys.executable, "-c", script]` tránh việc nhờ shell phân tích một chuỗi lệnh tổng hợp. Nhưng nếu `script` hoặc đường dẫn chương trình lấy từ nguồn không tin cậy, ứng dụng vẫn có thể **thực thi mã độc**; không được coi `subprocess` tự động an toàn.

### 4.5. Deadlock khi dùng pipe thủ công

Nếu bên cha đang chờ tiến trình con kết thúc mà không đọc stdout, trong khi stdout của con đã đầy và con đang chờ được đọc, **hai bên có thể chờ nhau**.

Với `Popen`, khi cần trao đổi stdin/stdout/stderr, `communicate` thường là API thích hợp để cấp dữ liệu, đọc các pipe và chờ, kèm giới hạn đầu ra/timeout theo yêu cầu. `communicate` có thể **đưa đầu ra vào bộ nhớ**, nên với dữ liệu rất lớn vẫn cần thiết kế đọc theo luồng hoặc chuyển vào tệp phù hợp.

## 5. Named pipe/FIFO: hai tiến trình không cần cùng cha

Một **FIFO** kiểu POSIX có tên trong hệ thống file và có thể được mở bởi các tiến trình biết vị trí đó. Kernel vẫn dùng cơ chế pipe để trao đổi byte; **tên FIFO không phải tệp chứa lịch sử thông điệp bền vững**.

### 5.1. Ví dụ lệnh minh họa

```bash
# Chỉ chạy trong môi trường thử nghiệm Unix-like do bạn kiểm soát.
mkfifo ./course-events.fifo

# Terminal 1: chờ và đọc dữ liệu.
cat ./course-events.fifo

# Terminal 2: gửi một dòng.
printf '%s\n' '{"course_id":7,"event":"completed"}' > ./course-events.fifo

# Khi đã kết thúc thí nghiệm: đóng các chương trình rồi dọn tên FIFO.
rm ./course-events.fifo
```

Việc **mở** một FIFO có thể chặn khi chưa có đầu bên kia, tùy chế độ và hệ điều hành. Nếu dùng chế độ nonblocking, cần xử lý trạng thái không có peer. Đây là ví dụ học cơ chế, không phải một thiết kế bảo đảm lưu sự kiện sau crash.

### 5.2. Quyền đường dẫn không thay xác thực nghiệp vụ

Đối với FIFO có tên, quyền truy cập filesystem giúp giới hạn một số tiến trình nào được mở nó. Nhưng ứng dụng có thể vẫn cần **xác thực/ủy quyền** nếu các bên có nhiều vai trò hoặc chia sẻ một tài khoản OS.

### 5.3. Windows named pipe là một họ cơ chế riêng

Windows có named pipe với các API và khả năng duplex, mô hình truy cập, message/byte mode cụ thể. Không nên cho rằng `mkfifo` hoặc `os.mkfifo` hoạt động trên Windows, cũng không nên đánh đồng mọi tính năng của Windows named pipes với POSIX FIFO.

## 6. Socket: IPC hai chiều và cầu nối sang mạng

**Socket** là điểm cuối giao tiếp do OS/runtime cung cấp. Có nhiều họ địa chỉ và kiểu socket.

### 6.1. Unix-domain socket và TCP socket

| Khía cạnh | Unix-domain socket | TCP socket |
| --- | --- | --- |
| Phạm vi | Thường trên cùng máy | Cùng máy hoặc qua mạng |
| Định danh | Đường dẫn socket hoặc cơ chế tên nội bộ tùy OS | Địa chỉ IP + cổng |
| Truyền | Stream, datagram hoặc kiểu khác tùy OS | Luồng byte có thứ tự trong kết nối |
| Xác thực peer | Có thể có API lấy thông tin peer nội bộ theo OS | Cần thiết kế xác thực ứng dụng và thường TLS qua mạng |
| Chi phí | Thường tránh một phần đường truyền mạng | Có stack mạng, routing và điều kiện mạng |
| Bảo mật | Quyền socket/OS và kiểm tra peer phù hợp | Firewall, TLS, identity, phân quyền |

**Không có kết luận tuyệt đối về tốc độ** nếu chưa đo trong môi trường phù hợp. Một socket cùng host vẫn chịu chi phí copy/buffer/context switching; một server TCP địa phương có thể đủ nhanh và dễ vận hành hơn các cơ chế phức tạp.

### 6.2. Kết nối hai chiều

Khác pipe một chiều kiểu đơn giản, một **stream socket** thường cho hai bên gửi và nhận trên cùng kết nối. Điều này phù hợp với:

- **Request/response:** yêu cầu tính tiến độ rồi chờ kết quả.
- Truyền lệnh điều khiển và nhận trạng thái.
- Một giao thức có nhiều bản ghi, heartbeat hoặc thông báo lỗi.

Tuy nhiên, tính hai chiều cũng làm xuất hiện bài toán **ai được phép gửi loại thông điệp nào, khi nào kết nối kết thúc, và xác định thông điệp nào là phản hồi của yêu cầu nào**.

### 6.3. Phần mềm người dùng cần đóng kết nối

Từ bỏ một biến Python không phải giao thức đóng kết nối đầy đủ. Với socket cần có vòng đời `close`, xử lý các thao tác đang chờ, lỗi kết nối và trong nhiều giao thức phải thông báo **kết thúc ứng dụng** trước khi đóng.

## 7. Ví dụ Python với `socket.socketpair` và xử lý luồng byte

`socket.socketpair` tạo một cặp endpoint socket đã kết nối trên những môi trường hỗ trợ. Đoạn sau chạy cả hai endpoint trong một tiến trình để dễ minh họa **ngữ nghĩa stream**; cùng loại endpoint có thể được dùng giữa các tiến trình khi thiết lập và chuyển giao handle phù hợp.

```python
import socket


def recv_exact(sock: socket.socket, count: int) -> bytes:
    """Đọc đúng count byte; báo EOF nếu peer đóng quá sớm."""
    chunks = []
    remaining = count
    while remaining > 0:
        piece = sock.recv(remaining)
        if not piece:
            raise EOFError("Kết nối đóng khi đang đọc thông điệp")
        chunks.append(piece)
        remaining -= len(piece)
    return b"".join(chunks)


left, right = socket.socketpair()
try:
    left.sendall(b"HELLO")
    print(recv_exact(right, 5))  # b'HELLO'
finally:
    left.close()
    right.close()
```

Vì `recv` có thể trả **ít byte hơn yêu cầu**, helper phải đọc lặp. Trên một stream, một lời gọi `recv(5)` không được bảo đảm trả đủ 5 byte ngay lập tức.

### 7.1. Vì sao `sendall` thuận tiện?

`send` có thể chỉ gửi một phần buffer rồi trả số byte đã gửi; `sendall` cố gắng gửi hết hoặc báo lỗi theo hợp đồng của socket. Điều đó **không bảo đảm ứng dụng nhận đã xử lý dữ liệu hoặc ghi bền vững**. Nếu kết nối đứt ở thời điểm khó xác định, bên gửi có thể không biết phía nhận đã xử lý bao nhiêu.

### 7.2. Cần giới hạn thời gian chờ

Một socket có thể chờ dữ liệu lâu nếu peer không gửi. Trong dịch vụ thực, nên có **timeout hoặc deadline**, chính sách hủy công việc, giới hạn số kết nối và xử lý trường hợp ngắt kết nối.

### 7.3. Đừng giả định dữ liệu nhận là văn bản hợp lệ

Socket truyền **byte**, không truyền object Python hay chuỗi Unicode theo một phép màu. Khi nhận, ứng dụng phải xác định:

- Encoding (ví dụ UTF-8) và lỗi decoding.
- Định dạng (JSON, protobuf, CSV...) và version.
- Giới hạn độ dài và cấu trúc.
- Trường bắt buộc, miền giá trị, phân quyền và ý nghĩa nghiệp vụ.

## 8. TCP, UDP và giới hạn của các bảo đảm vận chuyển

Một dịch vụ chấm bài ở máy khác có thể trao đổi qua **TCP** hoặc một giao thức ứng dụng chạy trên đó. TCP cung cấp **luồng byte có thứ tự và truyền đáng tin cậy trong một kết nối còn hợp lệ**, với các cơ chế kiểm soát luồng và truyền lại ở tầng TCP.

Điều này **không phải cam kết rằng một thao tác nghiệp vụ được thực hiện đúng một lần**, đặc biệt khi kết nối đứt hoặc tiến trình bị crash.

### 8.1. «Đã gửi» không đồng nghĩa «đã xử lý»

Giả sử phía gửi gọi `sendall` thành công, nhưng phía nhận chết ngay sau khi kernel nhận byte, trước khi ghi kết quả vào DB. Bên gửi không thể suy ra **giao dịch đã commit** chỉ từ thành công của lệnh gửi.

Ứng dụng cần một **phản hồi theo hợp đồng**, ví dụ:

```text
request_id = "grade-9381"
  → server nhận
  → kiểm tra quyền, tính kết quả, ghi DB
  → trả trạng thái gắn với request_id
```

Ngay cả khi phản hồi bị mất, thao tác phía server có thể đã hoàn tất. Retry phải cân nhắc **trùng lặp**.

### 8.2. UDP có ranh giới datagram nhưng không đảm bảo thứ tự

UDP có thể phù hợp với một số tác vụ ưu tiên thời gian hoặc giao thức được thiết kế cho mất gói, nhưng ứng dụng phải tự quyết định:

- Có cần retransmit?
- Có cần phát hiện datagram trùng?
- Có cần sắp xếp lại theo sequence number?
- Kích thước bản tin có phù hợp MTU và giới hạn mạng không?

**UDP không tự có bảo đảm giao hàng, thứ tự hay chống trùng**. Một giao thức chạy trên UDP có thể thêm những đặc tính đó, nhưng không phải vì UDP sẵn có.

### 8.3. IPC local và mạng khác miền lỗi

Trên cùng máy, các tiến trình có thể cùng bị ảnh hưởng bởi lỗi kernel, hết RAM hoặc đóng process. Qua mạng còn có:

- DNS và định tuyến.
- Mạng bị phân vùng hoặc mất kết nối tạm thời.
- Độ trễ biến thiên, retransmission.
- Chứng chỉ, bảo mật truyền tải, xác thực dịch vụ.
- Đồng hồ và thời hạn chờ không đồng nhất.

Vì vậy, quyết định chuyển một API nội bộ từ Unix socket sang TCP đa máy không chỉ là thay một kiểu địa chỉ.

## 9. Message passing bằng `multiprocessing.Pipe`

Python `multiprocessing` hỗ trợ chạy các tiến trình cộng tác. `Pipe` trả về hai endpoint `Connection`; mặc định cả hai có thể gửi và nhận object theo hợp đồng thư viện.

```python
from multiprocessing import Pipe, Process


def child_worker(conn) -> None:
    try:
        job = conn.recv()
        if not isinstance(job, dict) or job.get("kind") != "grade":
            conn.send({"ok": False, "error": "invalid job"})
            return

        completed = job["completed"]
        total = job["total"]
        if (
            type(completed) is not int
            or type(total) is not int
            or not 0 <= completed <= total
            or total == 0
        ):
            conn.send({"ok": False, "error": "invalid progress"})
        else:
            conn.send({"ok": True, "rate": completed / total})
    finally:
        conn.close()


if __name__ == "__main__":
    parent_end, child_end = Pipe()
    worker = Process(target=child_worker, args=(child_end,))
    worker.start()
    child_end.close()  # Cha không dùng bản sao endpoint của con.

    try:
        parent_end.send({"kind": "grade", "completed": 3, "total": 4})
        answer = parent_end.recv()
        print(answer)  # {'ok': True, 'rate': 0.75}
    finally:
        parent_end.close()
        worker.join()

    if worker.exitcode != 0:
        raise RuntimeError("Worker kết thúc bất thường")
```

**Chạy minh họa trong file script**, không mặc định sẽ hoạt động đúng nếu chép nguyên vào môi trường notebook/REPL sử dụng spawn method. Hàm đích phải được nạp/import theo quy tắc của multiprocessing. Các trường hợp worker crash, timeout, payload quá lớn cần bổ sung xử lý riêng trong sản phẩm.

### 9.1. Một số đặc tính khác pipe byte

`Connection.send`/`recv` hỗ trợ trao đổi **object Python bằng serialization** theo cơ chế của thư viện (thông thường liên quan `pickle`), và do đó có ranh giới object theo API. Đây không phải một giao thức byte trung lập giữa mọi ngôn ngữ.

**Không dùng `Connection.recv` trên dữ liệu từ một peer không tin cậy**: payload pickle có thể tạo rủi ro thực thi mã trong lúc deserialize. Dùng khi các tiến trình thuộc **cùng miền tin cậy và quyền kiểm soát** hoặc chọn giao thức an toàn hơn có validation.

### 9.2. Hai phía phải thống nhất thứ tự thao tác

Nếu cả cha và con đều gọi `recv` trước khi ai gửi, hai bên sẽ chờ. Một giao thức đúng cần định nghĩa:

```text
Cha: send(job) ──────► Con: recv(job)
Cha: recv(result) ◄── Con: send(result)
```

Đây là yêu cầu **luồng điều khiển**, không chỉ là vấn đề kiểu dữ liệu.

## 10. Hàng đợi tiến trình: mô hình producer–consumer

Một **queue** thích hợp khi nhiều công việc được tạo ra và những worker lấy công việc ra xử lý. Hàng đợi giúp tách thời điểm **sản xuất** khỏi thời điểm **tiêu thụ**, nhưng không tự loại bỏ nhu cầu quản lý lỗi.

```mermaid
flowchart LR
    A["HTTP/API producer"] --> Q["Hàng đợi công việc"]
    B["Batch import producer"] --> Q
    Q --> W1["Worker 1: chấm bài"]
    Q --> W2["Worker 2: chấm bài"]
    W1 --> R["Kho kết quả"]
    W2 --> R
```

### 10.1. Ví dụ `multiprocessing.Queue`

```python
from multiprocessing import Process, Queue


def sum_worker(queue: Queue) -> None:
    total = 0
    while True:
        item = queue.get()
        if item is None:  # Sentinel báo kết thúc luồng công việc.
            break
        total += item
    print("Worker total:", total, flush=True)


if __name__ == "__main__":
    queue = Queue()
    process = Process(target=sum_worker, args=(queue,))
    process.start()

    for value in [5, 7, 9]:
        queue.put(value)
    queue.put(None)

    process.join()
    queue.close()
    queue.join_thread()

    if process.exitcode != 0:
        raise RuntimeError("Worker lỗi")
    # Worker total: 21 (thứ tự in với output khác tùy chương trình).
```

Ví dụ truyền ba số rồi dùng **sentinel `None`** để yêu cầu worker ngừng. Trong mô hình nhiều worker, cần thiết kế đủ tín hiệu dừng theo số consumer và chính sách phân phối.

### 10.2. Queue của `multiprocessing` không phải message broker bền vững

Queue này thường phục vụ những tiến trình do **một ứng dụng tổ chức**, không tự cung cấp:

- Lưu sự kiện qua việc hệ thống bị tắt đột ngột.
- Xác nhận xử lý có giao dịch với DB.
- Retry theo chính sách phân tán.
- Phân quyền giữa các máy khác nhau.
- Lưu lịch sử lâu dài và truy vấn lại.

**Không lấy ví dụ trên làm bằng chứng rằng công việc luôn được xử lý đúng một lần hoặc không thể mất khi tiến trình crash.**

### 10.3. Hàng đợi hữu hạn và backpressure

Một queue cho phép producer viết vô hạn sẽ có nguy cơ **bộ nhớ tăng theo lượng công việc chờ**. Khi biết tốc độ nhận có thể lớn hơn tốc độ xử lý, nên thiết kế:

- Số mục tối đa hoặc ngân sách byte.
- Chế độ chặn/timeout khi queue đầy.
- Trả mã lỗi hoặc phản hồi `busy/retry later`.
- Chính sách bỏ các công việc ít quan trọng (nếu nghiệp vụ cho phép).
- Tăng số worker có kiểm soát, không mở vô hạn.

`Queue(maxsize=k)` có thể hỗ trợ giới hạn theo API, nhưng quy mô bộ đệm thực và hành vi tại `qsize` không được bảo đảm giống nhau trên mọi OS. Không dùng `qsize()` như một phép đo chính xác để đồng bộ logic.

## 11. Message broker và mức bảo đảm giao hàng

Một **message broker** là dịch vụ trung gian có thể hỗ trợ hàng đợi hoặc luồng sự kiện giữa nhiều tiến trình/máy. Tính năng cụ thể phụ thuộc sản phẩm, giao thức, cấu hình và mô hình lỗi.

Ba thuật ngữ thường gặp:

| Cách mô tả | Ý nghĩa thực dụng | Hệ quả thiết kế |
| --- | --- | --- |
| **At-most-once** | Không cố giao lại theo một số mô hình, có thể mất | Consumer đơn giản hơn nhưng không phù hợp khi không được mất việc |
| **At-least-once** | Có thể giao lại để giảm nguy cơ mất khi lỗi | Consumer phải xử lý **trùng lặp** |
| **Exactly-once** | Bảo đảm theo phạm vi giao thức/hệ thống xác định | Không tự suy ra một tác động ngoài như gửi email hay ghi DB khác đúng một lần |

### 11.1. Vì sao retry tạo trùng?

```text
Broker giao job #9381
    ↓
Worker ghi DB thành công
    ↓
Worker crash trước khi gửi ACK
    ↓
Broker không thấy ACK → giao lại job #9381
```

Nếu worker tăng số điểm hoặc gửi thông báo **không kiểm tra tính lặp**, lần giao lại có thể làm hiệu ứng xuất hiện hai lần.

### 11.2. Định danh yêu cầu và idempotency

Một giao diện xử lý có thể dùng `job_id`/`request_id` duy nhất để ghi nhận đã xử lý:

```text
job_id = "submission-9381"

Nếu job_id đã commit kết quả:
    trả kết quả cũ, không chấm/ghi lặp ngoài ý muốn.
Nếu chưa:
    kiểm tra quyền và dữ liệu
    tính kết quả
    ghi kết quả + dấu đã xử lý trong giao dịch phù hợp
    xác nhận thành công
```

**Idempotency** nghĩa là lặp lại cùng một thao tác theo hợp đồng không làm thay đổi kết quả quan sát cuối theo cách ngoài ý muốn. Cần định nghĩa rõ **phạm vi khóa, thời hạn lưu khóa và hành vi khi payload của cùng ID khác nhau**.

### 11.3. Thứ tự có thể chỉ được bảo đảm theo partition/consumer

Một broker có thể giữ thứ tự theo một partition/queue, nhưng nhiều worker xử lý song song có thể **hoàn thành** theo thứ tự khác lúc gửi. Nếu một bài nộp có các sự kiện `Created → Updated → Graded`, ứng dụng phải quyết định:

- Có yêu cầu xử lý đúng thứ tự không?
- Có trường `version` hoặc `sequence_number` không?
- Nếu nhận một thông điệp cũ sau mới, có bỏ qua không?

Không nên suy ra «hàng đợi FIFO» tự bảo đảm mọi hiệu ứng nghiệp vụ hoàn tất theo thứ tự toàn cục.

## 12. Shared memory: cùng truy cập một vùng byte

**Bộ nhớ dùng chung** cho phép những tiến trình được cấp quyền cùng ánh xạ một vùng nhớ để truy cập dữ liệu mà không cần serialize/copy toàn bộ qua socket cho mỗi lần trao đổi.

Mô hình khái niệm:

```text
Tiến trình A                       Tiến trình B
Vùng địa chỉ ảo A                 Vùng địa chỉ ảo B
       │                                 │
       ▼                                 ▼
   Mapping A ────────┐      ┌──────── Mapping B
                     ▼      ▼
               ┌───────────────────┐
               │ Cùng vùng lưu trữ │
               │ có dữ liệu chia sẻ│
               └───────────────────┘
```

**Hai địa chỉ ảo không bắt buộc giống nhau**. Chia sẻ là quan hệ do OS thiết lập tới cùng tài nguyên nền, không phải giả định rằng con trỏ từ tiến trình A có thể gửi nguyên giá trị sang tiến trình B rồi dereference.

### 12.1. Lợi ích

- Giảm số lần serialize/copy payload lớn giữa các tiến trình, tùy thiết kế.
- Cho phép nhiều tiến trình đọc một dữ liệu lớn có cấu trúc.
- Có thể xây bộ đệm vòng (*ring buffer*) hoặc vùng ảnh dùng chung.

### 12.2. Chi phí ẩn

- Đồng bộ và bảo đảm tính nhất quán dữ liệu.
- Định nghĩa **layout nhị phân**, alignment, version và endian khi cần.
- Quản lý vòng đời tài nguyên shared memory.
- Quyền truy cập, bảo mật, xử lý crash.
- Cache coherence, memory ordering và tranh chấp khi nhiều bên ghi.

**Shared memory không có nghĩa tự động lock-free, an toàn hay nhanh hơn mọi message passing.**

## 13. Python `multiprocessing.shared_memory`

Thư viện chuẩn Python có `multiprocessing.shared_memory` trên những phiên bản/nền tảng hỗ trợ. Nó có thể tạo một vùng byte được nhiều tiến trình mở bằng tên.

### 13.1. Ví dụ hai tiến trình trao đổi một byte

```python
from multiprocessing import Process, shared_memory


def child_write(name: str) -> None:
    segment = shared_memory.SharedMemory(name=name)
    try:
        segment.buf[0] = 42
    finally:
        segment.close()


if __name__ == "__main__":
    segment = shared_memory.SharedMemory(create=True, size=1)
    try:
        segment.buf[0] = 0
        child = Process(target=child_write, args=(segment.name,))
        child.start()
        child.join()

        if child.exitcode != 0:
            raise RuntimeError("Tiến trình con không ghi thành công")
        print(segment.buf[0])  # 42
    finally:
        segment.close()
        segment.unlink()
```

Đoạn ví dụ cần chạy như **script Python trong môi trường hỗ trợ**; dưới cơ chế spawn, phần `if __name__ == "__main__"` và hàm đích cấp module giúp tránh khởi tạo tiến trình đệ quy. `close()` đóng handle/mapping của tiến trình hiện tại; `unlink()` yêu cầu xóa định danh/tài nguyên shared memory theo cơ chế OS. **Không nên gọi `unlink` nhiều lần từ nhiều bên khi chưa thống nhất chủ sở hữu**.

### 13.2. Tại sao dùng `join` trước khi đọc?

Trong ví dụ, tiến trình cha chỉ đọc kết quả **sau khi con đã kết thúc thành công**. Đây là một cách tạo quan hệ thứ tự rõ cho một lần ghi đơn giản.

Nếu hai tiến trình cần **đọc/ghi đồng thời trong lúc vẫn hoạt động**, chúng cần cơ chế đồng bộ phù hợp để tránh đọc giữa lần cập nhật hoặc thấy trạng thái không nhất quán.

### 13.3. Byte chia sẻ không phải một dict Python dùng chung

`segment.buf` cung cấp một vùng byte được ánh xạ. Nó không tự động biến một `dict` phức tạp thành object có thể truy cập an toàn từ mọi tiến trình.

Muốn lưu bản ghi, phải có hợp đồng:

```text
offset 0..3:    độ dài payload
offset 4..N:    nội dung đã serialize
version:       quy định cách đọc
lock/sequence:  bảo đảm khi nào bản ghi hoàn chỉnh
```

Các trường như độ dài và dữ liệu phải được cập nhật/đọc theo **giao thức đồng bộ**, tránh để reader lấy độ dài mới nhưng đọc nửa payload cũ.

## 14. Đồng bộ: không chỉ chia sẻ dữ liệu, còn phải chia sẻ quy tắc truy cập

Giả sử hai tiến trình cùng tăng một bộ đếm:

```text
counter = 0

Tiến trình A đọc 0
Tiến trình B đọc 0
Tiến trình A ghi 1
Tiến trình B ghi 1

Kết quả = 1, mặc dù có hai lượt tăng.
```

Đây là **lost update**, một dạng **race condition**. Phép `counter = counter + 1` gồm nhiều công việc logic: đọc giá trị, cộng, ghi kết quả; **không được giả định toàn bộ phép này nguyên tử** giữa các tiến trình.

### 14.1. Critical section

**Critical section** là đoạn mã cần được bảo vệ khi truy cập trạng thái chung có thể bị cạnh tranh.

```text
lock.acquire()
    đọc counter
    tính counter + 1
    ghi counter
lock.release()
```

Một **mutex/lock** bảo đảm theo hợp đồng của nó rằng chỉ có bên giữ khóa được vào vùng bảo vệ phù hợp trong một thời điểm. Quan trọng là **mọi bên truy cập trạng thái chung phải tuân theo cùng giao thức khóa**.

### 14.2. Ví dụ `multiprocessing.Value` và `Lock`

```python
from multiprocessing import Lock, Process, Value


def increment_many(counter, lock, times: int) -> None:
    for _ in range(times):
        with lock:
            counter.value += 1


if __name__ == "__main__":
    counter = Value("i", 0)
    lock = Lock()
    workers = [
        Process(target=increment_many, args=(counter, lock, 1_000))
        for _ in range(4)
    ]

    for process in workers:
        process.start()
    for process in workers:
        process.join()
        if process.exitcode != 0:
            raise RuntimeError("Một worker không thành công")

    print(counter.value)  # 4000
```

`Value` là một dạng chia sẻ dữ liệu từ `multiprocessing`. Khóa được sử dụng để bao trọn **đọc–sửa–ghi**. Ngay cả khi một wrapper có khóa bảo vệ một số thao tác riêng, không được suy ra biểu thức kết hợp nhiều thao tác như `+=` mặc nhiên nguyên tử.

### 14.3. Vì sao Python GIL không phải lời giải?

Trong những hiện thực Python có **Global Interpreter Lock** và cách cấu hình tương ứng, GIL ảnh hưởng thực thi bytecode của các luồng **trong một interpreter**. Nó **không phải mutex dùng chung giữa các tiến trình**, không thay thế khóa bảo vệ vùng `shared_memory` và không bảo đảm một giao dịch DB.

## 15. Mutex, semaphore, condition và event khác nhau thế nào?

| Cơ chế | Vai trò chính | Bài toán minh họa |
| --- | --- | --- |
| **Mutex/lock** | Quyền vào độc quyền một vùng xử lý | Một bên sửa bộ đếm shared memory |
| **Semaphore đếm** | Quản lý số suất tài nguyên khả dụng | Tối đa 5 worker dùng bộ xử lý đắt |
| **Condition variable** | Chờ trạng thái/điều kiện của dữ liệu thay đổi | Consumer chờ queue có phần tử |
| **Event** | Thông báo một trạng thái/tín hiệu theo hợp đồng | Worker chờ cờ cho phép bắt đầu |
| **Read–write lock** | Phân biệt nhiều reader với writer độc quyền theo API | Bảng tra cứu chủ yếu đọc |
| **Atomic operations** | Thao tác nguyên tử và thứ tự bộ nhớ theo mô hình được quy định | Bộ đếm hoặc cờ trạng thái đơn giản |

Tên và tính sẵn có của các primitive có thể khác giữa **threading**, **multiprocessing**, POSIX, Windows và các thư viện. Không được mặc định một khóa chỉ dùng trong cùng tiến trình có thể chia sẻ với tiến trình khác.

### 15.1. Condition variable luôn đi kèm điều kiện dữ liệu

Một consumer chờ queue có hàng nên dùng kiểu logic:

```text
giữ mutex
while queue rỗng và chưa có tín hiệu đóng:
    condition.wait()  # Nhả rồi lấy lại mutex theo cơ chế condition.
nếu queue có item:
    lấy item
nếu đã đóng và rỗng:
    kết thúc
nhả mutex
```

**Kiểm tra điều kiện trong vòng `while`**, không phải mặc nhiên sau một `notify` có dữ liệu. Tín hiệu có thể đến lúc trạng thái đã đổi, nhiều consumer cùng thức dậy, hoặc có lần thức dậy không tương ứng với điều kiện mong muốn.

### 15.2. Semaphore không tự xác định chủ sở hữu của dữ liệu

Một semaphore với giá trị ban đầu 5 có thể giới hạn **năm suất sử dụng tài nguyên**, nhưng nếu cả năm worker cùng sửa một biến mà không có đồng bộ bổ sung, biến đó vẫn có thể bị race.

### 15.3. Atomic không tự làm mọi chuỗi thao tác thành giao dịch

Một phép ghi biến đếm có thể nguyên tử trên một nền tảng, nhưng thao tác «đọc trạng thái → kiểm tra điều kiện → sửa hai trường» không được đảm bảo nguyên tử chỉ vì các lần đọc/ghi riêng lẻ là atomic.

**Tính nguyên tử của một ô nhớ** và **tính nguyên tử của một quy tắc nghiệp vụ** là hai mức khác nhau.

## 16. Deadlock, starvation và memory ordering

Chia sẻ dữ liệu an toàn đòi hỏi xét cả **tiến trình có tiếp tục chạy được không**, chứ không chỉ kết quả khi chạy xong.

### 16.1. Deadlock do thứ tự khóa

Giả sử có hai khóa A và B:

```text
Worker 1: giữ khóa A → chờ khóa B
Worker 2: giữ khóa B → chờ khóa A
```

Nếu không ai nhả khóa đang giữ, hai bên có thể bị **deadlock**. Một giải pháp phổ biến là quy ước **thứ tự lấy khóa toàn cục**, ví dụ luôn lấy A trước B, cùng với timeout/thiết kế hủy thích hợp.

### 16.2. Starvation khác deadlock

**Starvation** là một tác vụ bị trì hoãn rất lâu vì những tác vụ khác liên tục được phục vụ, dù hệ thống vẫn có tiến triển. **Livelock** là các tác vụ tiếp tục thay đổi trạng thái nhưng không hoàn tất công việc hữu ích. Các lỗi này có thể xuất hiện trong cơ chế retry, ưu tiên hoặc khóa.

### 16.3. Memory ordering và cache coherence

Hai CPU/core có thể có cache và tối ưu thực thi riêng. Việc **cùng nhìn vào bộ nhớ vật lý** không có nghĩa mọi cập nhật nhiều trường được quan sát đúng thứ tự mong muốn nếu thiếu giao thức đồng bộ hợp lệ.

Trong mã thấp cấp, cần dùng **atomic operations, memory fences hoặc mutex** theo mô hình bộ nhớ của ngôn ngữ và nền tảng. Các chi tiết như acquire/release/relaxed ordering là chủ đề nâng cao, nhưng nguyên lý căn bản là:

> Đừng dùng một biến cờ không được đồng bộ để tự khẳng định các byte dữ liệu khác đã được ghi xong và mọi tiến trình đều thấy nhất quán.

### 16.4. Crash khi giữ mutex

Nếu một tiến trình chết giữa critical section, khóa có thể cần cơ chế **phát hiện owner chết**, phục hồi trạng thái hoặc khởi tạo lại theo API tương ứng. Không phải mọi mutex liên tiến trình đều có cơ chế robust tự động; timeout không bảo đảm dữ liệu chia sẻ còn nhất quán.

Khi trạng thái cần tồn tại qua crash, có thể cần **giao dịch hoặc log khôi phục**, không chỉ một mutex bảo vệ RAM.

## 17. Bộ đệm vòng (*ring buffer*) trên shared memory

Một tình huống IPC phổ biến là **một producer liên tục tạo mẫu dữ liệu, một consumer đọc chúng**. Có thể lưu các phần tử trong một mảng cố định và dùng hai vị trí đọc/ghi di chuyển theo vòng.

```text
Dung lượng K = 5 phần tử (minh họa)

           index 0    1    2    3    4
                ┌────┬────┬────┬────┬────┐
Buffer          │ A  │ B  │ C  │    │    │
                └────┴────┴────┴────┴────┘
                ↑                   ↑
             read_pos           write_pos

Sau khi ghi tới cuối mảng, vị trí quay lại đầu:
next = (position + 1) % K
```

### 17.1. Những bất biến phải rõ

Nếu dùng hai bộ đếm thứ tự **tăng liên tục** `write_seq` và `read_seq` trong một mô hình đơn giản:

$$
0 \leq \text{write\_seq}-\text{read\_seq} \leq K.
$$

- `write_seq - read_seq = 0`: chưa có phần tử để đọc.
- `write_seq - read_seq = K`: buffer đã đầy.
- Slot ở vị trí `sequence % K` chứa dữ liệu ứng với số thứ tự đó theo giao thức.

Các bộ đếm hữu hạn có thể **tràn số** sau nhiều thao tác; hệ thống thật cần quy tắc kiểu số và phép so sánh an toàn khi wraparound.

### 17.2. Thứ tự công bố dữ liệu

Một producer phải bảo đảm:

1. Có chỗ trống hợp lệ.
2. Ghi **đầy đủ payload** vào slot.
3. Công bố rằng slot đã sẵn sàng theo cơ chế đồng bộ.

Consumer phải bảo đảm:

1. Có dữ liệu đã công bố.
2. Đọc payload hợp lệ, không bị ghi đè trong lúc đọc.
3. Công bố đã tiêu thụ slot để producer được dùng lại.

Nếu producer cập nhật `write_seq` trước khi ghi xong payload và consumer nhìn thấy giá trị đó, consumer có thể đọc **dữ liệu chưa hoàn chỉnh**.

### 17.3. Khóa hay lock-free?

Phiên bản có **mutex và condition/semaphore** thường dễ xác định tính đúng hơn. Một thiết kế lock-free cần phân tích **memory ordering, atomic operations, số producer/consumer, false sharing, wraparound và vòng đời slot**.

Đừng tự bỏ khóa chỉ vì «shared memory đã nhanh»: chi phí debug một race khó tái hiện có thể lớn hơn lợi ích microbenchmark.

### 17.4. Khi nào ring buffer phù hợp?

Nó hữu ích cho luồng mẫu dữ liệu khối lượng lớn, kích thước phần tử tương đối ổn định, độ trễ thấp và các tiến trình trên cùng máy. Một hàng đợi thông điệp có API sẵn có thường dễ triển khai hơn nếu tác vụ nhỏ, cần retry hoặc phải lưu qua crash.

## 18. Memory-mapped file và chia sẻ qua hệ thống tệp

**Memory mapping** cho phép ánh xạ một phần tệp hoặc vùng bộ nhớ vào không gian địa chỉ của tiến trình. Tùy chế độ, các tiến trình có thể ánh xạ cùng một tệp và quan sát những thay đổi theo hợp đồng OS.

### 18.1. Mapping có thể chia sẻ hoặc riêng

Trên các hệ kiểu POSIX:

- Ánh xạ có chia sẻ, như ý tưởng `MAP_SHARED`, có thể làm thay đổi vùng được chia sẻ theo những quy tắc của mapping.
- Ánh xạ riêng kiểu `MAP_PRIVATE` thường dùng cơ chế copy-on-write cho các lần ghi riêng; **không nên coi các sửa đổi đó là cập nhật chung cho mọi tiến trình**.

Các API và cờ của Windows khác tên và có quy tắc tương ứng; không nên suy ra mọi máy đều cung cấp chính xác các cờ POSIX.

### 18.2. File là nơi lưu, mapping là cách truy cập

Một ánh xạ **không tự giải quyết**:

- Nhiều writer cùng cập nhật một bản ghi.
- Việc mở rộng/thu nhỏ tệp trong lúc có mapping.
- Tính nguyên tử của cập nhật nhiều byte.
- Tính bền vững khi mất điện.

**Dữ liệu thấy được bởi tiến trình khác** và **dữ liệu đã an toàn trên thiết bị lưu trữ** là hai bảo đảm khác nhau. Tùy API/OS và phần cứng, có thể cần flush, đồng bộ metadata và giao thức ghi bền phù hợp.

### 18.3. Tệp thường như một kênh chia sẻ

Hai tiến trình có thể trao đổi qua một tệp JSON:

```text
Producer ghi kết quả vào file tạm
  → flush/sync nếu cần bảo đảm bền vững
  → thay thế tên file đích theo cơ chế phù hợp
Consumer mở file đích
  → đọc và xác thực phiên bản/nội dung
```

Cách ghi file tạm rồi **thay thế tên đích** có thể giảm nguy cơ consumer đọc một file đang được ghi dở trên cùng filesystem khi dùng API có tính nguyên tử thích hợp. Nhưng **atomic rename không mặc nhiên là một giao dịch bền vững trước mất điện**, và không phải mọi filesystem/đường dẫn hỗ trợ cùng bảo đảm.

### 18.4. Khóa tệp (*file lock*)

File locking có thể điều phối các tiến trình cùng mở tệp. Một số OS dùng **advisory locking**: các bên phải **tự hợp tác tuân thủ khóa**; tiến trình bỏ qua khóa vẫn có thể thao tác tệp tùy chính sách.

Không dùng một cơ chế file lock chưa tìm hiểu như thể nó luôn khóa được mọi lời gọi đọc/ghi và mọi tiến trình trên các filesystem mạng.

## 19. Cơ sở dữ liệu cũng là kênh chia sẻ trạng thái giữa tiến trình

Một dịch vụ HTTP và một worker chấm bài có thể **không gửi trực tiếp bộ nhớ hay object cho nhau**, mà cùng đọc/ghi một DB theo giao dịch. Đây là một cách chia sẻ dữ liệu có độ bền, ràng buộc và khả năng truy vấn, với chi phí I/O và quản trị riêng.

### 19.1. Ví dụ bảng trạng thái công việc

```sql
CREATE TABLE grading_job (
    job_id VARCHAR(100) PRIMARY KEY,
    learner_id BIGINT NOT NULL,
    submission_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    result_score INTEGER,
    version_no BIGINT NOT NULL DEFAULT 0
);
```

Bảng này chỉ là **lược đồ minh họa**. Hệ thống thực cần khóa ngoại, ràng buộc miền trạng thái, quy tắc phân quyền, thời hạn dữ liệu và migration phù hợp.

### 19.2. Tránh lost update bằng giao dịch/điều kiện phiên bản

Hai worker có thể cùng đọc `version_no = 4` rồi sửa kết quả. Một hướng xử lý dùng **optimistic concurrency control**:

```sql
UPDATE grading_job
SET status = 'GRADED',
    result_score = 85,
    version_no = version_no + 1
WHERE job_id = 'submission-9381'
  AND version_no = 4;
```

Nếu **số hàng thực sự cập nhật bằng 0**, trạng thái hoặc phiên bản có thể đã đổi; ứng dụng phải kiểm tra và quyết định đọc lại, retry hay báo xung đột. Không được coi mọi `UPDATE` không phát lỗi là chắc chắn đã sửa đúng bản ghi.

### 19.3. Cập nhật nhiều bảng phải có ranh giới giao dịch

Giả sử chấm bài thành công cần:

1. Ghi điểm.
2. Đổi trạng thái job.
3. Thêm sự kiện kết quả đã sẵn sàng.

Nếu các bước phải **cùng thành công hoặc cùng hủy**, một giao dịch DB phù hợp có thể giúp thực hiện các cập nhật thuộc **cùng hệ quản trị và phạm vi giao dịch** một cách nguyên tử. Nhưng nó không mặc nhiên bao trùm một **message broker** hay hệ thống email bên ngoài.

### 19.4. Transactional outbox

Một mẫu thiết kế xử lý ranh giới DB–broker:

```mermaid
flowchart TD
    A["Worker chấm bài"] --> B["DB transaction"]
    B --> C["Ghi điểm và trạng thái"]
    B --> D["Thêm bản ghi outbox trong cùng DB"]
    C --> E["Commit"]
    D --> E
    E --> F["Outbox publisher đọc bản ghi chưa phát"]
    F --> G["Message broker"]
    G --> H["Consumer có xử lý idempotent"]
```

Outbox giúp tránh tình huống **DB commit thành công nhưng tiến trình chết trước khi lưu ý định phát sự kiện**. Tuy nhiên, publisher có thể phát trùng nếu crash sau khi gửi trước khi đánh dấu đã phát; consumer vẫn cần **deduplication/idempotency** theo phạm vi thiết kế.

### 19.5. DB và shared memory không thay thế nhau hoàn toàn

| Vấn đề | Shared memory | Database |
| --- | --- | --- |
| Truy cập cùng host | Rất phù hợp khi cần xử lý byte nhanh | Phù hợp cho dữ liệu có schema/query |
| Dữ liệu qua crash | Không mặc nhiên bền vững | Có thể có commit và log bền theo cấu hình |
| Cập nhật đồng thời | App cần mutex/atomic và giao thức | DB có giao dịch, khóa, isolation |
| Truy vấn theo thuộc tính | Phải tự xây cấu trúc/index | Có SQL/index và công cụ quản trị |
| Quyền truy cập | Quyền tài nguyên OS + giao thức | Xác thực/ủy quyền theo DB và ứng dụng |
| Chi phí | Đồng bộ bộ nhớ, bảo trì layout | I/O, kết nối, transaction, tài nguyên DB |

Nếu một tác vụ cần **kết quả bền vững và có thể truy vấn từ nhiều máy**, database thường phù hợp hơn việc xây một giao thức shared memory phức tạp.

## 20. Thiết kế giao thức: schema, encoding, framing và validation

IPC thành công ở mức OS chỉ chứng minh byte đã đi qua một kênh theo bảo đảm của kênh. **Hai tiến trình vẫn cần thống nhất ý nghĩa dữ liệu**.

### 20.1. Một envelope thông điệp đơn giản

```json
{
  "version": 1,
  "message_id": "evt-9381",
  "type": "LessonCompleted",
  "course_id": 7,
  "lesson_id": 71,
  "learner_id": 101
}
```

Các trường có vai trò khác nhau:

- `version`: xác định hợp đồng schema.
- `message_id`: hỗ trợ truy vết và loại trùng theo chính sách.
- `type`: phân biệt loại thông điệp được cho phép.
- ID nghiệp vụ: xác định đối tượng được nhắc tới.

Không nên đưa **mật khẩu, token hoặc dữ liệu cá nhân không cần thiết** vào mọi sự kiện chỉ để tiện debug.

### 20.2. Byte encoding và endianness

Nếu truyền một số nguyên qua giao thức nhị phân, hai bên phải đồng ý:

- Có dấu hay không dấu; độ rộng bao nhiêu bit?
- Thứ tự byte (*byte order*): big-endian hay little-endian?
- Có padding/alignment không?
- Giá trị nào bị cấm hoặc nằm ngoài miền?

**Không gửi thẳng byte của một C `struct` tùy ABI** rồi giả định chương trình khác máy sẽ đọc đúng. Padding, endian và cách biểu diễn kiểu có thể khác.

### 20.3. Ví dụ đóng khung JSON trên stream TCP

```python
import json
import socket
import struct

MAX_PAYLOAD = 1_000_000


def receive_exact(sock: socket.socket, size: int) -> bytes:
    parts: list[bytes] = []
    while size > 0:
        part = sock.recv(size)
        if not part:
            raise EOFError("Peer đóng giữa thông điệp")
        parts.append(part)
        size -= len(part)
    return b"".join(parts)


def send_json(sock: socket.socket, payload: dict) -> None:
    encoded = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    if len(encoded) > MAX_PAYLOAD:
        raise ValueError("Thông điệp quá lớn")
    sock.sendall(struct.pack("!I", len(encoded)) + encoded)


def read_json(sock: socket.socket) -> dict:
    (size,) = struct.unpack("!I", receive_exact(sock, 4))
    if size > MAX_PAYLOAD:
        raise ValueError("Độ dài thông điệp vượt giới hạn")
    data = json.loads(receive_exact(sock, size).decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Payload phải là object JSON")
    return data
```

`"!I"` mã hóa số nguyên không dấu 32-bit theo **network byte order** (big-endian). Đoạn mã mới xử lý framing và giới hạn byte, **chưa** xử lý xác thực peer, quyền, schema cụ thể, timeout hay tính toàn vẹn trên mạng không tin cậy.

### 20.4. Test framing với `socketpair`

```python
import socket

left, right = socket.socketpair()
try:
    send_json(left, {"version": 1, "type": "Ping"})
    print(read_json(right))
    # {'version': 1, 'type': 'Ping'}
finally:
    left.close()
    right.close()
```

Đoạn này kiểm tra **lớp mã hóa và framing** với hai endpoint trong cùng tiến trình; khi triển khai giữa tiến trình, phải thiết lập socket/handle và vòng đời phù hợp. `sendall` cũng có thể chặn nếu dữ liệu quá lớn trong mô hình gọi tuần tự một tiến trình, vì vậy ví dụ chỉ gửi bản tin nhỏ.

### 20.5. JSON không mặc nhiên là giao thức an toàn hoàn chỉnh

JSON không nạp đối tượng Python tùy ý theo cách `pickle` có thể làm, nhưng nội dung JSON vẫn có thể không hợp lệ:

```text
{"version": 1, "type": "LessonCompleted",
 "learner_id": -999999, "lesson_id": "not-an-id"}
```

Cần kiểm tra kiểu chính xác, miền giá trị, trường bắt buộc, độ dài chuỗi và **quyền người gửi được phép yêu cầu thao tác nào**.

Với nguồn không tin cậy, cũng cần giới hạn **độ sâu và độ phức tạp cấu trúc**, không chỉ số byte, để tránh tốn CPU/bộ nhớ trong parser hoặc logic phía sau.

### 20.6. Tiến hóa giao thức

Khi thêm một trường:

1. Xác định trường mới **bắt buộc hay tùy chọn**.
2. Chọn default hợp lệ hoặc nâng phiên bản.
3. Đảm bảo consumer cũ xử lý được thông điệp mới theo hợp đồng (hoặc có kế hoạch chuyển đổi).
4. Tránh thay đổi **ý nghĩa của trường cũ** một cách âm thầm.
5. Triển khai producer và consumer theo thứ tự tương thích.

Việc cả hai đều dùng JSON không đồng nghĩa cùng hiểu một version schema.

## 21. Request–response, correlation ID và hạn chót

Một mô hình quen thuộc:

```mermaid
sequenceDiagram
    participant API as API process
    participant Worker as Grading worker
    API->>Worker: GradeRequest(request_id=9381, submission=...)
    Note over Worker: Validate, compute, persist
    Worker-->>API: GradeResponse(request_id=9381, status=...)
```

**Correlation ID** giúp bên gọi ghép response với request, đặc biệt khi có **nhiều yêu cầu đồng thời trên cùng kênh**.

### 21.1. Timeout không có nghĩa request bị hủy ở phía server

Nếu API đặt deadline 2 giây rồi trả lỗi timeout, worker có thể **vẫn đang xử lý** và commit kết quả sau đó. Khi retry, cần biết:

- Request đã được gửi hay chưa?
- Có khả năng đã được nhận?
- Nếu đã ghi DB rồi mất response, retry xử lý ra sao?
- Có cơ chế tra cứu kết quả theo `request_id` không?

Không gộp «không nhận được phản hồi» với «chắc chắn chưa thực hiện».

### 21.2. Cancellation là một giao thức

Gửi thông điệp `Cancel(request_id)` không tự chứng minh worker đã ngừng. Worker cần xác định điểm hủy an toàn, xử lý việc đang nắm khóa, giải phóng tài nguyên và thông báo trạng thái.

Nếu một giao dịch **đã commit**, hủy sau đó có thể không còn hợp lý; có thể cần một **thao tác bù** khác theo nghiệp vụ.

### 21.3. Mã lỗi có cấu trúc

Thay vì chỉ truyền `"Something went wrong"`, một giao thức có thể phân biệt:

- `INVALID_REQUEST`: sai schema/đầu vào.
- `UNAUTHORIZED` hoặc `FORBIDDEN`: xác thực/phân quyền.
- `NOT_FOUND`: đối tượng không tồn tại trong phạm vi hợp lệ.
- `BUSY`: không nhận thêm tải tại thời điểm này.
- `TEMPORARY_FAILURE`: có thể retry theo chính sách.
- `PERMANENT_FAILURE`: không retry mù quáng.

Mỗi mã cần **hợp đồng hành vi rõ**, tránh để client retry vô hạn một request sai.

## 22. Publish–subscribe, fan-out và consumer group

**Queue công việc** và **publish–subscribe (pub/sub)** có mục tiêu khác nhau.

### 22.1. Một công việc cho một worker

```text
GradeJob #9381
      │
      ▼
 Work queue
      │
  ┌───┴────┐
  ▼        ▼
Worker A  Worker B

Chỉ một worker xử lý job theo hợp đồng phân phối của queue.
```

Trong hệ thực, job vẫn có thể được giao **lại** sau lỗi theo delivery guarantee; «một worker xử lý» là mục tiêu cạnh tranh công việc, không mặc nhiên đúng một lần về nghiệp vụ.

### 22.2. Một sự kiện cho nhiều consumer

```text
LessonCompleted #9381
       │
       ▼
   Event broker
    ┌──┼────────┐
    ▼  ▼        ▼
 Stats  Email   Audit
```

Ba consumer có trách nhiệm khác nhau, mỗi bên có thể nhận một bản biểu diễn của cùng sự kiện theo cấu hình subscription. Chúng không nên cùng sửa một biến toàn cục tùy tiện để «tiết kiệm thông điệp».

### 22.3. Phân tách tác vụ quan trọng và không quan trọng

Ví dụ **ghi điểm** là kết quả nghiệp vụ phải bền vững; **gửi thông báo** có thể được xử lý sau theo queue. Nếu hệ thống quyết định email không được làm hỏng giao dịch điểm, ranh giới giữa hai trách nhiệm cần được thể hiện trong kiến trúc và xử lý lỗi.

### 22.4. Event log khác queue xóa sau khi nhận

Một **event log** có thể lưu các bản ghi có thứ tự để consumer đọc lại theo vị trí của mình. Một queue khác có thể xóa job sau khi hoàn tất theo hợp đồng. Khả năng **replay, lưu bền, retention, offset** tùy sản phẩm/cấu hình, không phải thuộc tính bắt buộc của từ «broker».

## 23. Xử lý sự cố: crash, mất kết nối, trùng và thông điệp độc

Một thiết kế IPC cần mô hình hóa cả tình huống hệ thống **không chạy theo đường hạnh phúc**.

| Tình huống | Điều có thể xảy ra | Phản ứng cần cân nhắc |
| --- | --- | --- |
| Producer chết trước khi gửi | Không có thông điệp | Ghi ý định bền vững nếu bắt buộc |
| Producer chết giữa việc gửi stream | Frame không hoàn chỉnh | Kiểm tra độ dài, EOF, timeout |
| Consumer chết trước khi xử lý | Job còn chờ hoặc bị mất theo cơ chế | Lease/ACK/retry phù hợp |
| Consumer chết sau khi commit DB, trước ACK | Job có thể được giao lại | Idempotency/unique key |
| Message không hợp lệ | Parser/validation thất bại | Từ chối, ghi log an toàn, không retry vô hạn |
| Một worker treo | Queue tích tụ, deadline hết | Health check, timeout, restart có kiểm soát |
| Shared memory writer chết giữa ghi | Bản ghi có thể dở dang | Protocol commit/version/khôi phục |
| Hai writer sửa cùng bản ghi | Race/lost update | Khóa, atomic hoặc transaction |

### 23.1. Thông điệp độc (*poison message*)

Một thông điệp luôn làm consumer lỗi, nếu bị retry mãi, có thể khiến queue không tiến triển hoặc đốt CPU. Nên có:

- Giới hạn số lần thử.
- Phân biệt lỗi tạm thời và lỗi không thể khắc phục.
- Kho lưu cách ly/dead-letter theo sản phẩm phù hợp.
- Quy trình điều tra và quyết định sửa/replay.

### 23.2. Heartbeat và lease

Một worker có thể gửi heartbeat để hệ thống biết nó còn hoạt động. Một **lease** cho phép giữ quyền xử lý một job trong khoảng thời gian và hết hạn nếu không được gia hạn.

Nhưng **heartbeat thành công không chứng minh một giao dịch đã commit**. Lease hết hạn cũng không chắc worker cũ đã ngừng mọi tác động; có thể cần **fencing token/version** để chặn worker hết quyền ghi trạng thái mới.

### 23.3. Điều kiện shutdown đúng

Một hệ thống nên xác định:

1. Ngừng nhận job mới.
2. Cho các job đang chạy hoàn thành hoặc hủy có kiểm soát.
3. Flush/commit những trạng thái cần bền.
4. Đóng producer/consumer, socket, mapping và handle.
5. Bàn giao những job chưa xử lý theo hợp đồng queue.

Chỉ gửi `SIGKILL` hoặc đóng tiến trình ngay không bảo đảm các bước dọn dẹp ứng dụng được thực hiện.

## 24. Backpressure: bên nhận chậm hơn bên gửi thì sao?

Nếu producer tạo 120 job/giây nhưng consumer chỉ xử lý được 90 job/giây, backlog tăng trung bình khoảng:

$$
120 - 90 = 30\ \text{job/giây}.
$$

Sau 10 phút, trong mô hình bỏ qua biến động và sự thay đổi tốc độ:

$$
30\times600 = 18\,000\ \text{job chờ}.
$$

Nếu mỗi job giữ khoảng 2 KiB payload chưa tính overhead:

$$
18\,000\times2\ \text{KiB}
=36\,000\ \text{KiB}
\approx35.16\ \text{MiB}.
$$

Đây là **mô hình minh họa**, không phải dự đoán chính xác bộ nhớ. Queue thực có metadata, index, buffer, bản sao dữ liệu và giới hạn tài nguyên riêng.

### 24.1. Tốc độ và độ trễ

Ký hiệu:

- `λ`: tốc độ công việc đến trung bình.
- `μ`: tốc độ xử lý trung bình của một worker trong điều kiện giả định.
- `c`: số worker tương đương.

Một điều kiện cần để queue có khả năng ổn định lâu dài trong mô hình đơn giản là **tốc độ xử lý tổng đủ lớn so với tốc độ đến**, ví dụ `λ < cμ` với các giả định về tải và sự phân phối công việc. Đây **không phải** điều kiện đủ cho mọi hệ thống vì còn biến động tải, tranh chấp DB, giới hạn chung và burst.

### 24.2. Định luật Little

Trong một hệ thống ổn định ở trạng thái dài hạn với cách đo nhất quán:

$$
L=\lambda W,
$$

trong đó `L` là số công việc trung bình **trong hệ thống**, `λ` là tốc độ hoàn thành/đến trung bình theo giả định ổn định, và `W` là thời gian trung bình một công việc ở trong hệ thống.

Định luật **không tự cho biết hệ thống có ổn định hay không** và không nên dùng với backlog tăng mãi mà không xét điều kiện áp dụng.

### 24.3. Các chiến lược thực tế

- **Bounded queue:** giới hạn job chờ.
- **Admission control:** từ chối/hoãn yêu cầu khi quá tải.
- **Rate limiting:** giới hạn tốc độ vào theo người dùng/tenant.
- **Batch processing:** giảm overhead khi nhiều job nhỏ tương tự.
- **Tăng worker:** chỉ khi DB, CPU, mạng và bộ nhớ còn đủ khả năng.
- **Ưu tiên:** bảo đảm job quan trọng không bị job ít quan trọng chiếm hết tài nguyên.
- **Giảm payload:** truyền ID tham chiếu tới kho dữ liệu thay vì nhét file lớn vào queue.

**Backpressure** là một đặc tính thiết kế quan trọng, không phải lỗi cần che bằng cách tăng kích thước queue vô hạn.

## 25. Hiệu năng IPC: copy, syscall, context switch và đồng bộ

Thời gian của một thao tác IPC có thể gồm:

```text
Mã hóa/serialize
  + copy vào buffer hoặc mapping
  + kernel/syscall và chuyển ngữ cảnh nếu có
  + chờ queue/socket/lock
  + copy/đọc và deserialize
  + xử lý nghiệp vụ
  + I/O phụ thuộc DB/mạng/đĩa
```

Những khoản này có thể chồng lấp theo kiến trúc và cơ chế bất đồng bộ; không nên coi tổng dòng trên là một công thức tính chính xác trong mọi trường hợp.

### 25.1. Thông điệp nhỏ vs khối dữ liệu lớn

| Dạng tải | Hướng giải pháp thường phù hợp |
| --- | --- |
| Lệnh điều khiển nhỏ giữa hai tiến trình | Pipe hoặc Unix socket |
| Request/response tới dịch vụ khác host | TCP/TLS, HTTP/gRPC hay giao thức phù hợp |
| Nhiều job độc lập | Queue/broker, giới hạn backlog |
| Ảnh/khối dữ liệu lớn cùng host | Shared memory/mmap + metadata channel khi có nhu cầu |
| Trạng thái bền cần truy vấn và giao dịch | Database |
| Sự kiện nhiều consumer | Pub/sub hoặc event log theo yêu cầu |

Đây là gợi ý ban đầu, không phải bảng xếp hạng hiệu năng. Với một payload 1 KiB, chi phí quản lý shared memory có thể lớn hơn chi phí gửi qua socket đơn giản; với khối 100 MiB nhiều lần, tránh serialize/copy không cần thiết có thể quan trọng hơn.

### 25.2. Truy cập chung có thể gây tranh chấp cache

Shared memory cho nhiều core truy cập cùng vùng có thể gặp **cache-line contention**, bao gồm cả **false sharing**: hai biến độc lập ở gần nhau nhưng nằm cùng cache line bị các core liên tục cập nhật.

Một thiết kế dùng chung bộ đếm toàn cục có thể tạo điểm nghẽn dù mỗi phép tăng rất ngắn. Có thể giảm bằng cách tách bộ đếm theo worker rồi tổng hợp, nếu hợp đồng nghiệp vụ cho phép.

### 25.3. Benchmark có ý nghĩa

Khi so sánh pipe, socket và shared memory, cần ghi:

- Kích thước payload và số lượng message.
- Một hay nhiều producer/consumer.
- Có serialize/compress/encrypt không?
- Có durable write hoặc ACK ở tầng ứng dụng không?
- Hệ điều hành, CPU, runtime và phiên bản thư viện.
- Throughput, latency trung bình, p95/p99, CPU, bộ nhớ và số context switch.
- Tình huống bình thường lẫn khi backlog và lỗi.

**Đừng so một shared-memory benchmark chỉ ghi byte với một broker có lưu đĩa, replication và ACK**, rồi kết luận cơ chế đầu luôn tốt hơn: hai bài toán có hợp đồng khác nhau.

## 26. Bảo mật giao tiếp giữa tiến trình

IPC là một **ranh giới tin cậy**. Cùng máy không có nghĩa cùng quyền, và cùng mạng nội bộ không tự làm dữ liệu đáng tin.

### 26.1. Các câu hỏi bảo mật tối thiểu

1. Ai được tạo kênh? Ai được kết nối/đọc/ghi?
2. Peer được **xác thực** thế nào?
3. Một peer đã xác thực được phép yêu cầu **thao tác nào**?
4. Payload có bị sửa, replay hoặc gửi lại không?
5. Có giới hạn số kết nối, byte, job và tốc độ không?
6. Bí mật và dữ liệu cá nhân có được truyền/lưu theo phạm vi tối thiểu không?

### 26.2. Quyền của Unix socket và shared memory

Một Unix-domain socket có tên file có thể chịu ảnh hưởng quyền đường dẫn và cơ chế OS. Các nền tảng phù hợp có thể cung cấp API để kiểm tra **UID/GID/credentials của peer**.

Shared memory cũng có định danh và quyền truy cập riêng theo cơ chế OS/runtime. Không nên tạo tên dự đoán được hoặc quyền ghi toàn hệ thống cho vùng chứa điểm học viên hay token.

Trên Windows, cơ chế bảo mật object kernel có mô hình **access token/security descriptor**, không nhất thiết dùng trực tiếp các quyền Unix như `chmod`.

### 26.3. IPC qua mạng

TCP không tự mã hóa hoặc xác thực ứng dụng. Qua ranh giới mạng không tin cậy, thường cần **TLS**, quản lý chứng chỉ/khóa và xác thực/ủy quyền ở tầng dịch vụ.

**Mã hóa truyền tải** không thay thế kiểm tra payload: một peer có chứng chỉ hợp lệ vẫn có thể gửi request sai kiểu, quá lớn hoặc không có quyền truy cập hồ sơ người khác.

### 26.4. Deserialization không đáng tin

**Đặc biệt tránh `pickle.loads` hoặc API nhận object qua pickle từ peer không tin cậy**. Dữ liệu pickle có thể kích hoạt hành vi nguy hiểm khi giải mã.

Các lựa chọn như JSON hoặc định dạng nhị phân có schema giúp tách dữ liệu khỏi khả năng dựng tùy ý đối tượng, nhưng vẫn cần **giới hạn kích thước, số phần tử, độ sâu, kiểu dữ liệu và authorization**.

### 26.5. Tài nguyên là một phần bảo mật

Một peer được phép gửi có thể gây từ chối dịch vụ nếu gửi hàng triệu job hoặc giữ kết nối không hoạt động. Giới hạn dung lượng, timeout, quota theo tenant và backpressure là các biện pháp liên quan **an toàn tài nguyên**, không chỉ hiệu năng.

## 27. Tình huống ứng dụng: chấm bài và cập nhật tiến độ

Yêu cầu:

- HTTP API tiếp nhận bài nộp.
- Chấm bài có thể tốn CPU, không nên chặn mọi request.
- Kết quả phải tồn tại khi máy chủ khởi động lại.
- Học viên có thể xem tiến độ và không được thấy dữ liệu của học viên khác.
- Một bài nộp có thể bị gửi lại do client timeout.

### 27.1. Kiến trúc tối giản khi chạy một ứng dụng trên một máy

```mermaid
flowchart LR
    A["API process"] --> B["DB: submission + status"]
    A --> Q["Local bounded queue"]
    Q --> W["Worker process"]
    W --> B
    W --> N["Notification trigger nếu cần"]
```

Local queue giúp tách xử lý CPU khỏi request, còn DB giữ **trạng thái bền**. Nhưng nếu API crash **sau khi ghi DB mà trước khi enqueue**, công việc có thể không được xếp hàng. Một cơ chế quét job `PENDING`, transactional outbox hoặc worker trực tiếp nhận job từ DB có thể cần để bảo đảm khôi phục.

### 27.2. Kiến trúc khi có nhiều máy và nhiều worker

```mermaid
flowchart LR
    A["API cluster"] --> DB["DB: nguồn sự thật và idempotency"]
    A --> O["Outbox"]
    O --> P["Publisher"]
    P --> Q["Broker: job queue"]
    Q --> W1["Worker A"]
    Q --> W2["Worker B"]
    W1 --> DB
    W2 --> DB
    DB --> R["API tra cứu trạng thái"]
```

Ở đây broker phục vụ **phân phối công việc**, DB giữ **trạng thái** và idempotency, API chịu **quyền truy cập**. Đặt tất cả vào shared memory giữa nhiều máy sẽ không phù hợp với mục tiêu bền vững và ranh giới host.

### 27.3. Một luồng trạng thái có nghĩa

```text
PENDING → RUNNING → GRADED
              │
              └── FAILED_RETRYABLE → PENDING (theo chính sách)

PENDING/RUNNING/FAILED không phải tên bắt buộc của mọi hệ thống.
```

Nếu job được xử lý lại, worker phải kiểm tra **submission_id, job_id và phiên bản trạng thái**. Chấm lại là thao tác có thể đúng theo nghiệp vụ, nhưng phải phân biệt **chấm lại được yêu cầu** với **lặp lại do mạng/worker lỗi**.

### 27.4. Chia sẻ dữ liệu lớn hợp lý

Nếu bài nộp có video hoặc tệp lớn, thường không nên đẩy toàn bộ nội dung vào một message broker chỉ để truyền job. Có thể ghi file vào kho lưu trữ có quyền thích hợp và gửi **ID/URI nội bộ cùng checksum, kích thước, quyền truy cập và phiên bản**; worker tự truy xuất theo quyền được cấp.

Điều này tách **control plane** (thông điệp điều phối) khỏi **data plane** (payload lớn). Tuy nhiên, nó bổ sung yêu cầu về vòng đời file, thời hạn liên kết và quyền tải dữ liệu.

## 28. Bài thực hành Python: hàng đợi tác vụ với hai worker

Ví dụ sau mô phỏng **phân phối job, nhận kết quả và dừng worker**. Nó không lưu DB hoặc cung cấp bảo đảm job tồn tại sau crash; mục đích là hiểu sự cộng tác giữa các tiến trình.

```python
from multiprocessing import Process, Queue
from queue import Empty


def grade_worker(jobs: Queue, results: Queue) -> None:
    while True:
        job = jobs.get()
        if job is None:
            return

        job_id, correct, total = job
        if not 0 <= correct <= total or total == 0:
            results.put((job_id, "ERROR", None))
        else:
            results.put((job_id, "OK", correct / total))


if __name__ == "__main__":
    jobs = Queue(maxsize=4)
    results = Queue()
    workers = [
        Process(target=grade_worker, args=(jobs, results))
        for _ in range(2)
    ]

    for worker in workers:
        worker.start()

    tasks = [
        ("sub-71", 3, 4),
        ("sub-72", 5, 5),
        ("sub-73", 0, 0),
        ("sub-74", 2, 3),
    ]

    try:
        for task in tasks:
            jobs.put(task, timeout=5)

        # Hai sentinel: mỗi worker nhận đúng một tín hiệu dừng
        # sau khi các job đã được xếp vào queue theo thứ tự producer này.
        for _ in workers:
            jobs.put(None, timeout=5)

        received = {}
        for _ in tasks:
            job_id, status, rate = results.get(timeout=10)
            received[job_id] = (status, rate)

        for worker in workers:
            worker.join(timeout=10)
            if worker.is_alive() or worker.exitcode != 0:
                raise RuntimeError("Worker không hoàn tất bình thường")

        for job_id in sorted(received):
            print(job_id, received[job_id])
    finally:
        # Ví dụ minh họa: nếu timeout/exception xảy ra, cần một
        # chiến lược shutdown/cancel worker hoàn chỉnh trong ứng dụng thực.
        jobs.close()
        results.close()
```

Kết quả logic mong đợi, không phụ thuộc worker nào xử lý trước:

```text
sub-71 ('OK', 0.75)
sub-72 ('OK', 1.0)
sub-73 ('ERROR', None)
sub-74 ('OK', 0.6666666666666666)
```

### 28.1. Những điều ví dụ đã làm

- **Hai tiến trình worker** nhận job từ cùng queue.
- **Một queue kết quả** gửi lại dữ liệu cho cha.
- Mỗi job có **ID** để không dựa vào thứ tự hoàn thành.
- Có **giới hạn queue đầu vào** và timeout minh họa.
- Có tín hiệu dừng riêng cho từng worker.
- Kiểm tra exit code trước khi coi kết quả hoàn chỉnh.

### 28.2. Những điều chưa làm

Đây **không phải mã production an toàn lỗi hoàn chỉnh**:

- Nếu worker chết, parent có thể thiếu kết quả và bị timeout.
- Nếu exception phát sinh khi put hoặc get, cần logic hủy, chờ, đóng pipe và phục hồi.
- Payload trong multiprocessing queue sử dụng serialization và chỉ phù hợp với môi trường tin cậy.
- Không có kho job bền, ACK, retry, kiểm tra quyền hay cơ chế xử lý trùng.
- Giới hạn số mục không đồng nghĩa giới hạn byte của payload.

Để có một dịch vụ thực, nên định nghĩa rõ **khi nào job được coi là đã chấp nhận, đã xử lý, có thể giao lại hoặc bị từ chối**.

## 29. Những sai lầm phổ biến và cách sửa

| Hiểu sai / thiết kế yếu | Vì sao có vấn đề | Cách tiếp cận đúng hơn |
| --- | --- | --- |
| «Hai process cùng có biến `counter` nên giá trị giống nhau» | Không gian địa chỉ thường tách biệt | IPC hoặc shared memory được thiết lập rõ |
| «`fork` tự cho phép sửa chung mọi object» | Copy-on-write thường tách lần ghi | Dùng vùng chia sẻ thật nếu cần |
| «Mỗi lần `send` tạo một lần `recv` tương ứng» | Stream không giữ ranh giới message | Framing và `recv_exact` |
| «`sendall` thành công nghĩa là DB phía nhận đã commit» | Chỉ là bảo đảm tầng gửi/stream | Response theo giao thức, idempotency |
| «Queue trong RAM không bao giờ mất» | Process crash/OS restart có thể làm mất dữ liệu | Kho bền hoặc broker phù hợp |
| «FIFO có tên sẽ lưu lịch sử» | FIFO không phải log bền vững | File/DB/event log khi cần replay |
| «Shared memory không cần khóa vì là RAM» | Race/lost update, memory ordering | Mutex/atomic và hợp đồng publish |
| «GIL thay khóa giữa các tiến trình» | GIL không đồng bộ nhiều process | Primitives liên tiến trình |
| «`qsize()` là tín hiệu chính xác để quyết định ghi» | Giá trị có thể thay đổi ngay và không portable | Bounded queue + xử lý put timeout |
| «Mọi consumer của một queue phải nhận mọi job» | Work queue phân phối cạnh tranh | Dùng pub/sub nếu cần fan-out |
| «Broker giao at-least-once sẽ không trùng» | Retry có thể giao lại | Idempotency/unique key |
| «Giao hàng theo thứ tự nghĩa là hoàn tất theo thứ tự» | Worker có thể chạy song song | Version/sequence và xử lý sắp xếp |
| «Mutex tự sửa lỗi dữ liệu sau crash» | Trạng thái có thể đã ghi dở | Recovery protocol, transaction nếu cần |
| «Database là chậm nên dùng shared memory cho tất cả» | Mất bền vững/query/giao dịch | Chọn theo yêu cầu đúng đắn và chi phí |
| «JSON là dữ liệu đáng tin» | Có thể sai schema/quyền hoặc quá lớn | Validation, size/depth cap và authorization |
| «Pickle là format mạng phổ thông an toàn» | Deserialization có thể thực thi mã | Không nhận pickle từ peer không tin cậy |
| «TCP tự mã hóa và xác thực» | TCP không cung cấp hai thuộc tính đó | TLS/identity và phân quyền |
| «Tăng queue vô hạn là giải quyết quá tải» | Backlog có thể ăn hết bộ nhớ | Backpressure/admission control |
| «Một lần benchmark nhanh nhất quyết định kiến trúc» | Hợp đồng, dữ liệu, tải và lỗi khác nhau | Đo trong bối cảnh có yêu cầu tương đương |

## 30. Quan sát và chẩn đoán IPC

### 30.1. Cần theo dõi gì?

Trong một hệ thống worker/queue, các số đo hữu ích gồm:

- **Queue depth** và **tuổi của job chờ lâu nhất**.
- Tốc độ job đến, xử lý thành công, thất bại, retry.
- **Thời gian chờ trong queue** và **thời gian xử lý**.
- Số worker sống, số job đang xử lý.
- Số socket/connection, lỗi connect/read/write, timeout.
- CPU, RAM, file descriptor, context switch và throughput.
- Tỷ lệ job bị xử lý trùng, bị từ chối hoặc cần điều tra.

### 30.2. Log nên có correlation

Ví dụ log có cấu trúc khái niệm:

```json
{
  "timestamp": "2026-01-01T00:00:00Z",
  "service": "grading-worker",
  "job_id": "submission-9381",
  "event": "job_completed",
  "duration_ms": 41
}
```

Thời gian ở ví dụ là **dữ liệu minh họa**, không phải quan sát thật. ID giúp nối log từ API, queue và worker. Cần tránh log payload có thông tin cá nhân/bí mật không cần thiết.

### 30.3. Công cụ OS theo nền tảng

Trên một số hệ Linux:

```bash
# Lệnh minh họa, không thực hiện trong bài viết.
ps -ef                  # Tiến trình.
ss -x                   # Một số Unix-domain sockets.
ss -t                   # Một số TCP sockets.
ipcs                   # Một số đối tượng IPC kiểu System V.
```

Các công cụ như `lsof`, công cụ tracing, profiler hoặc quan sát trong container có thể giúp điều tra handle, socket và file mapping nếu được cài đặt và cấp quyền phù hợp. **Không phải mọi shared memory hoặc queue đều xuất hiện trong `ipcs`**: ví dụ cơ chế POSIX và đối tượng qua runtime có đường quan sát khác.

### 30.4. Dấu hiệu theo từng nhóm lỗi

| Hiện tượng | Giả thuyết ban đầu |
| --- | --- |
| Parent chờ EOF mãi | Có đầu ghi pipe chưa được đóng |
| Stream nhận JSON bị cắt | Chưa xử lý partial read/length framing |
| Kết quả sai khi tăng bộ đếm | Race/lost update trên state chung |
| Queue tăng mãi | Tốc độ đến vượt tốc độ xử lý hoặc worker lỗi |
| CPU cao nhưng throughput thấp | Retry vô hạn, lock contention hoặc công việc lặp |
| Job đã chấm hai lần | Redelivery, thiếu idempotency |
| Shared memory còn sau khi app thoát | Thiếu cleanup/vòng đời ownership |
| Thường xuyên timeout dù server vẫn sống | Backpressure, chờ khóa, I/O hoặc deadline quá nhỏ |

## 31. Kiểm thử tính đúng, không chỉ kiểm thử happy path

Một giao thức IPC có thể chạy đúng với **một producer, một consumer, một message**, nhưng hỏng khi có tải hoặc crash.

### 31.1. Nhóm test nên có

1. **Schema:** payload hợp lệ, thiếu trường, trường sai kiểu, phiên bản lạ.
2. **Framing:** header bị cắt, payload bị cắt, độ dài vượt giới hạn.
3. **Thứ tự:** nhận hai message liên tiếp hoặc xen kẽ nhiều request.
4. **Concurrency:** nhiều producer cùng cập nhật/cùng gửi, nhiều consumer cạnh tranh.
5. **Race:** lặp hàng nghìn lần những thao tác đọc–ghi chung.
6. **Crash:** worker chết trước/sau ghi DB, trước/sau ACK.
7. **Retry:** gửi cùng `message_id` nhiều lần, xác minh idempotency.
8. **Overload:** queue đầy, timeout, phản hồi từ chối.
9. **Shutdown:** đóng socket, gửi sentinel, worker kết thúc, tài nguyên được giải phóng.
10. **Security:** peer không có quyền, payload quá lớn, nội dung không tin cậy.

### 31.2. Bất biến trong hệ thống chấm bài

Một số bất biến ví dụ:

- Mỗi `submission_id` chỉ có một **kết quả hiện hành** theo chính sách hệ thống.
- Không bao giờ trả kết quả của học viên khác khi không được cấp quyền.
- `0 ≤ correct_answers ≤ total_questions` đối với bài hợp lệ.
- Một job có trạng thái `GRADED` đã commit có thể được truy vấn lại.
- Thông điệp giao lại với cùng `job_id` không tự tạo điểm cộng thêm.

Các bất biến nên được kiểm tra ở **tầng có khả năng bảo đảm**: validation đầu vào, khóa/transaction DB, đồng bộ bộ nhớ và kiểm thử tích hợp.

### 31.3. Test concurrency cần quan sát nhiều lần

Race phụ thuộc interleaving và tải. Một lần test thành công **không chứng minh không có race**. Có thể dùng kiểm tra cạnh tranh, instrumented runtime, logging có correlation và mô hình hóa trạng thái khi phù hợp.

### 31.4. Độ bền không thể kiểm tra chỉ bằng dừng bình thường

Nếu cần bảo đảm sau crash, test chỉ gọi `close`/`join` theo đường bình thường là chưa đủ. Cần mô phỏng **mất tiến trình, restart, gián đoạn mạng hoặc lỗi giữa các bước commit/ACK** trong môi trường kiểm soát.

## 32. Bài tập tự luyện có đáp án gợi ý

### Bài 1 — Process hay thread?

Hai thread của cùng một tiến trình cùng sửa một list. Hai tiến trình độc lập cùng import module tạo list `items = []`. Tình huống nào mặc nhiên có cùng list trong một không gian địa chỉ?

**Đáp án:** hai thread thường chia sẻ đối tượng trong tiến trình; hai process thường có không gian địa chỉ riêng và **không tự** dùng chung list.

### Bài 2 — `fork` và copy-on-write

Parent đặt `x=10`, fork child rồi child đặt `x=50`. Có thể suy ra parent thấy `x=50` không?

**Đáp án:** không. Bộ nhớ thông thường có trạng thái riêng sau fork; COW không phải shared mutable memory.

### Bài 3 — Ranh giới stream

Bên gửi gửi `b"abc"` rồi `b"def"` trên TCP. Bên nhận có được bảo đảm lần `recv(3)` đầu trả chính xác `b"abc"` không?

**Đáp án:** không. `recv` có thể trả ít byte hơn hoặc dữ liệu được gộp/phân đoạn khác; cần đọc đủ và đóng khung ở tầng ứng dụng.

### Bài 4 — FIFO có bền không?

Một tiến trình gửi một dòng vào FIFO rồi các bên đóng. Ngày mai tiến trình khác mở FIFO và muốn đọc lại. Vì sao không phù hợp?

**Đáp án:** FIFO không phải message log lưu bền. Cần file, DB hoặc broker có retention phù hợp.

### Bài 5 — Hai endpoint cùng chờ

Parent và child cùng gọi `conn.recv()` trên hai đầu Pipe, không ai `send`. Điều gì xảy ra?

**Đáp án:** có thể chờ vô hạn/deadlock vì không có thông điệp. Giao thức phải quy định thứ tự gửi–nhận và timeout.

### Bài 6 — Sentinel

Có ba worker đang lấy job từ một queue. Parent gửi đúng một sentinel `None`. Có thể bảo đảm cả ba worker đều kết thúc không?

**Đáp án:** không. Với mô hình mỗi worker tự dừng khi nhận một sentinel, cần ba tín hiệu dừng hoặc cơ chế shutdown khác được thiết kế rõ.

### Bài 7 — Lost update

Hai tiến trình cùng đọc `counter=7` rồi đều tính 8 và ghi lại. Kết quả có thể là gì? Cách khắc phục?

**Đáp án:** có thể vẫn là 8 thay vì 9. Dùng khóa liên tiến trình bao trọn read–modify–write hoặc một atomic operation theo hợp đồng.

### Bài 8 — Mutex và semaphore

Một semaphore cho phép tối đa 4 worker truy cập hệ thống. Nó có tự bảo vệ biến `sum_result` khỏi cập nhật cạnh tranh không?

**Đáp án:** không, nếu cả 4 có thể sửa đồng thời biến đó. Cần đồng bộ bảo vệ thao tác cập nhật chung hoặc một cách tổ chức kết quả không cần chia sẻ mutable state.

### Bài 9 — Chia sẻ byte khác chia sẻ object

Hai tiến trình cùng mở một vùng `SharedMemory`. Có thể đặt địa chỉ object Python của process A vào vùng đó và cho B dereference trực tiếp không?

**Đáp án:** không được giả định. Địa chỉ ảo và vòng đời object thuộc từng tiến trình. Phải chia sẻ dữ liệu theo layout/encoding và giao thức đồng bộ phù hợp.

### Bài 10 — Thông điệp trùng sau crash

Worker ghi DB thành công nhưng chết trước ACK; broker giao lại. Vì sao cần idempotency?

**Đáp án:** lần giao lại có thể làm thao tác bị lặp. Unique key/transaction và logic theo `job_id` giúp xử lý lại mà không tạo tác động thừa.

### Bài 11 — Queue với pub/sub

Một sự kiện `LessonCompleted` cần đến cả hệ thống thống kê và hệ thống thông báo. Một work queue có hai consumer cạnh tranh có bảo đảm cả hai nhận cùng sự kiện không?

**Đáp án:** không. Cần mô hình fan-out/pub-sub hoặc hai luồng công việc được tạo có chủ đích.

### Bài 12 — Backpressure

Producer tạo 50 job/giây, consumer chỉ xử lý được 40 job/giây. Trong 5 phút, backlog lý thuyết tăng khoảng bao nhiêu?

**Đáp án:** `(50-40)×300 = 3.000` job, nếu tốc độ giữ nguyên và không bị từ chối/bỏ. Hệ thống thực cần giới hạn queue và xử lý quá tải.

### Bài 13 — Tính bền của `mmap`

Hai tiến trình đọc được cùng dữ liệu ánh xạ ngay sau một lần ghi. Điều đó có chứng minh dữ liệu sẽ còn nguyên sau mất điện không?

**Đáp án:** không. Nhìn thấy ghi giữa process và flush/durability trên thiết bị lưu trữ là hai bảo đảm khác nhau.

### Bài 14 — Độ dài thông điệp nguy hiểm

Ứng dụng đọc tiền tố 4 byte báo payload dài 3 GiB rồi cấp phát đúng lượng đó. Có nguy cơ gì? Cần xử lý trước khi cấp phát?

**Đáp án:** có thể gây cạn bộ nhớ/DoS. Phải đặt **giới hạn độ dài nhỏ và rõ**, kiểm tra số byte hợp lệ và chính sách tài nguyên trước khi đọc/cấp phát.

### Bài 15 — TCP và xác thực

Hai dịch vụ kết nối TCP thành công. Có thể suy ra bên kia đúng là worker được ủy quyền và payload đã được mã hóa không?

**Đáp án:** không. Cần xác thực peer, TLS theo phạm vi mạng, và phân quyền ở tầng ứng dụng.

### Bài 16 — Đọc mã `multiprocessing.Value`

Vì sao `counter.value += 1` ở hai tiến trình không mặc nhiên an toàn dù `counter` là một `Value` chia sẻ?

**Đáp án:** biểu thức gồm đọc, cộng, ghi; phải khóa **cả chuỗi thao tác** hoặc dùng primitive nguyên tử thích hợp theo hợp đồng.

### Bài 17 — DB làm nguồn sự thật

API nhận job chấm bài, ghi `PENDING` vào DB rồi chết trước khi đặt job vào queue local. Có thể mất công việc không? Đề xuất cách khôi phục.

**Gợi ý:** queue local không nhất thiết chứa job sau crash; cần quét các job `PENDING`, outbox trong DB, hoặc giao thức nhận việc bền phù hợp.

### Bài 18 — Phân tích hai tầng ACK

TCP `sendall` thành công nhưng client không nhận GradeResponse. Có thể khẳng định điểm chưa được lưu không? Vì sao?

**Đáp án:** không. Có thể server đã commit nhưng response mất. Tra cứu theo `request_id` và retry idempotent theo chính sách.

### Bài 19 — Chọn cơ chế cho ba bài toán

Hãy chọn cơ chế ban đầu phù hợp:

1. Hai chương trình cùng máy truyền lệnh ngắn, hai chiều.
2. Ba consumer độc lập cần cùng nhận sự kiện.
3. Hai tiến trình xử lý ảnh lớn cùng host, cần tránh copy dữ liệu lặp.

**Gợi ý:** (1) Unix-domain socket hoặc socket/pipe có giao thức phù hợp; (2) pub/sub hoặc fan-out; (3) shared memory/mmap + thông điệp điều phối và đồng bộ, nếu đo lường cho thấy đáng đầu tư.

### Bài 20 — Phân tích deadlock

Worker A khóa `L1` rồi chờ `L2`; worker B khóa `L2` rồi chờ `L1`. Hãy nêu một nguyên tắc sửa.

**Đáp án:** áp dụng thứ tự lấy khóa toàn cục thống nhất (ví dụ luôn L1 trước L2), hoặc tái thiết kế giảm số khóa; cần cân nhắc timeout và khôi phục trạng thái.

### Bài 21 — Nhận diện ranh giới bảo mật

Một worker nhận object Python từ kết nối ngoài tổ chức rồi gọi `pickle.loads`. Đây có chỉ là nguy cơ dữ liệu sai kiểu?

**Đáp án:** không. Pickle từ nguồn không tin cậy có thể gây thực thi mã khi deserialize. Chọn format dữ liệu an toàn hơn kèm schema validation/authorization.

### Bài 22 — Đề xuất thiết kế hoàn chỉnh

Nền tảng học tập có API nhận 500 bài nộp/giây, nhiều worker, DB kết quả và yêu cầu không trùng điểm khi retry. Hãy đề xuất các trách nhiệm chính.

**Gợi ý:** API xác thực và cấp `submission/job_id`; DB giữ trạng thái và unique constraint/idempotency; broker/queue phân phối có backpressure; worker xử lý có transaction và ACK; outbox cho sự kiện thông báo nếu cần; quan sát queue depth/lag/timeout và test crash/retry. Không có lý do áp dụng shared memory xuyên nhiều host chỉ để tránh serialization của metadata nhỏ.

## 33. Bảng kiểm thiết kế IPC

1. **Vị trí:** các bên chạy cùng host, khác host hay khác vùng tin cậy?
2. **Dữ liệu:** thông điệp nhỏ, byte stream, object có schema hay payload rất lớn?
3. **Ranh giới:** stream có framing, max size và quy tắc EOF chưa?
4. **Giao diện:** loại message, version, kiểu dữ liệu và hợp đồng lỗi có rõ không?
5. **Quyền:** ai được mở kênh, đọc, ghi, tạo và xóa tài nguyên?
6. **Xác thực:** peer được nhận diện thế nào; mỗi thao tác được ủy quyền ở đâu?
7. **Bảo mật payload:** có mã hóa trên ranh giới mạng, tránh deserialize nguy hiểm và giới hạn độ phức tạp không?
8. **Vòng đời:** ai tạo, đóng socket, queue, mapping và unlink shared memory?
9. **Thứ tự:** thông điệp cần theo thứ tự nào, ở phạm vi global hay partition/job?
10. **Đồng bộ:** mọi writer/reader của shared state có cùng giao thức lock/atomic không?
11. **Điều kiện chờ:** có vòng `while` kiểm tra điều kiện, timeout và cách đánh thức không?
12. **Deadlock:** có quy tắc thứ tự khóa, chính sách hủy và phục hồi không?
13. **Crash:** các bên chết giữa gửi, ghi hoặc ACK thì điều gì xảy ra?
14. **Retry:** có request ID, idempotency và deduplication theo miền nghiệp vụ không?
15. **Độ bền:** dữ liệu cần tồn tại qua restart không, và kho nào chịu trách nhiệm?
16. **Backpressure:** queue/buffer có giới hạn và cơ chế xử lý quá tải không?
17. **Hiệu năng:** copy/serialize, lock contention, I/O và chi phí durable đã được đo công bằng chưa?
18. **Quan sát:** có trace/log với correlation ID, queue lag, lỗi và thời gian xử lý không?
19. **Kiểm thử:** có test partial read, duplicate, crash, starvation, rỗng, tải lớn và shutdown không?
20. **Nâng cấp:** các tiến trình dùng phiên bản schema khác nhau có cách tương thích rõ không?
21. **Tái lập:** môi trường OS/runtime và cấu hình IPC của dev/test/production có được tài liệu hóa không?
22. **Sở hữu trạng thái:** nguồn sự thật của tiến độ/kết quả học viên là ai, và ai chỉ giữ bản sao/cache?

## 34. Tổng kết

**IPC** cho phép tiến trình có không gian địa chỉ riêng **trao đổi thông tin** hoặc **cùng truy cập trạng thái** có kiểm soát. Pipe, FIFO và socket truyền dữ liệu theo giao thức; queue/broker giúp điều phối công việc và sự kiện; shared memory và `mmap` cung cấp đường chia sẻ byte; file và cơ sở dữ liệu cung cấp những cơ chế lưu trữ và phối hợp khác, thường phù hợp khi cần tính bền hoặc giao dịch.

Không có cơ chế nào tự giải quyết mọi khía cạnh của hệ thống. **Stream cần đóng khung**, **shared memory cần đồng bộ**, **queue cần backpressure**, **retry cần idempotency**, **DB cần giao dịch**, **IPC qua ranh giới tin cậy cần xác thực và giới hạn tài nguyên**. Càng nhiều tiến trình hoặc máy, càng quan trọng việc làm rõ **ai sở hữu dữ liệu, khi nào một thao tác được coi là hoàn tất, và hệ thống phục hồi thế nào sau lỗi**.

**Ghi nhớ:** hãy bắt đầu từ **hợp đồng nghiệp vụ và mô hình lỗi**, sau đó chọn IPC. Khi chỉ cần lệnh nhỏ giữa hai process cùng máy, pipe hoặc socket có thể đủ; khi cần công việc phân phối và retry, cân nhắc queue/broker; khi cần chia sẻ payload lớn với độ trễ thấp trên cùng host, shared memory có thể hợp lý **nếu có đồng bộ đúng**; khi cần kết quả bền vững, toàn vẹn và có thể truy vấn, dùng nguồn dữ liệu có giao dịch phù hợp. **Đúng đắn, giới hạn tài nguyên, bảo mật và khả năng khôi phục** quan trọng không kém số byte truyền mỗi giây.
