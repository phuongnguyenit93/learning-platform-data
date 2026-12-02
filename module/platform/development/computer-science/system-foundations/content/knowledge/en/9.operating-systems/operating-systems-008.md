# Quyền sở hữu, vòng đời tài nguyên và rò rỉ tài nguyên

Một tiến trình không chỉ thực hiện phép tính. Nó còn mở file, tạo socket, cấp phát bộ nhớ, giữ khóa, tạo thread, khởi chạy tiến trình con và dùng các đối tượng kernel khác. Mỗi tài nguyên đều có vòng đời: được tạo hoặc nhận quyền sử dụng, được dùng, rồi phải được giải phóng hoặc chuyển giao đúng cách.

Nếu chương trình quên đóng file descriptor, socket hoặc handle, số tài nguyên đang bị giữ có thể tăng dần dù công việc đã hoàn tất. Nếu quên giải phóng bộ nhớ, heap có thể phình to theo thời gian. Nếu không thu hồi tiến trình con, hệ thống có thể tích lũy zombie process. Các lỗi này thường không làm chương trình thất bại ngay lập tức; chúng xuất hiện dần dưới tải dài hạn, đến khi chạm giới hạn file descriptor, bộ nhớ, PID hoặc một tài nguyên hữu hạn khác.

Để quản lý tốt, cần trả lời bốn câu hỏi:

1. Ai đang sở hữu tài nguyên và chịu trách nhiệm giải phóng nó?
2. Tài nguyên được tạo, mượn, chia sẻ hoặc chuyển giao ở thời điểm nào?
3. Sự kiện nào kết thúc vòng đời: đóng handle, bỏ tham chiếu cuối cùng, unmap, wait hay unlink?
4. Làm thế nào quan sát và chứng minh tài nguyên được thu hồi khi luồng xử lý thành công, lỗi hoặc bị hủy?

## 1. Tài nguyên là gì?

Tài nguyên hệ thống là đối tượng hữu hạn mà chương trình cần để thực hiện công việc. Có thể chia thành hai nhóm lớn.

### Tài nguyên do tiến trình quản lý

- Bộ nhớ heap được cấp phát động.
- Buffer, object, cấu trúc dữ liệu và vùng nhớ ánh xạ.
- Thread, task và tiến trình con do ứng dụng tạo.
- Các đối tượng thư viện như connection pool, transaction hoặc stream.

### Tài nguyên do kernel hoặc hệ điều hành quản lý

- File descriptor trên Unix-like và HANDLE trên Windows.
- File, directory, pipe, socket và device.
- Shared memory, semaphore, message queue và các đối tượng IPC.
- Lock, timer, event, process handle và thread handle.
- Vùng nhớ ánh xạ, memory pinning và các tài nguyên kernel khác.

Một số tài nguyên có nhiều lớp cùng tồn tại. Ví dụ, một socket có thể gồm object trong ứng dụng, file descriptor trong bảng của tiến trình, socket object trong kernel và trạng thái TCP trong stack mạng. Đóng một lớp không nhất thiết làm các lớp khác biến mất ngay.

## 2. Ownership và lifetime

**Ownership (quyền sở hữu)** là hợp đồng xác định thành phần nào chịu trách nhiệm quản lý vòng đời của tài nguyên. **Lifetime (vòng đời)** là khoảng thời gian tài nguyên còn hợp lệ và được phép sử dụng.

Một hợp đồng ownership tốt cần quy định:

- Ai tạo hoặc nhận tài nguyên?
- Thành phần nào được phép đóng, giải phóng hoặc hủy tài nguyên?
- Có thể chuyển quyền sở hữu cho thành phần khác không?
- Thành phần khác được mượn tài nguyên trong bao lâu?
- Khi thao tác lỗi hoặc bị hủy, ai thực hiện cleanup?
- Có nhiều tham chiếu cùng tồn tại không, và khi nào tham chiếu cuối cùng kết thúc?

### Một ví dụ về quyền sở hữu không rõ ràng

Một hàm mở file rồi trả file descriptor cho caller. Nếu tài liệu không nói caller có trách nhiệm gọi `close()` hay hàm sẽ tự đóng, cả hai bên có thể cùng cho rằng bên kia chịu trách nhiệm. Kết quả là descriptor bị rò rỉ.

Ngược lại, nếu cả hai bên cùng nghĩ mình sở hữu file descriptor, một bên có thể đóng nó trong khi bên kia vẫn đang sử dụng. Đây là lỗi use-after-close hoặc double-close ở cấp tài nguyên.

### Bốn mẫu ownership phổ biến

| Mẫu | Ý nghĩa | Ví dụ |
|---|---|---|
| Exclusive ownership | Một thành phần chịu trách nhiệm giải phóng | Một đối tượng RAII sở hữu file handle. |
| Borrowing | Thành phần khác dùng tạm, không được giải phóng | Hàm nhận file descriptor chỉ để đọc. |
| Ownership transfer | Quyền quản lý được chuyển sang thành phần mới | Hàm trả socket mới tạo cho caller. |
| Shared ownership | Nhiều thành phần cùng giữ tham chiếu; giải phóng khi không còn chủ sở hữu | Reference counting hoặc shared pointer. |

Shared ownership cần quy tắc rõ ràng. Nếu mỗi thành phần đều nghĩ mình có thể đóng tài nguyên bất kỳ lúc nào, hệ thống dễ gặp race condition. Nếu các tham chiếu giữ nhau theo vòng tròn, tài nguyên có thể không bao giờ được giải phóng.

## 3. Vòng đời tổng quát của tài nguyên

Một vòng đời phổ biến gồm các giai đoạn:

~~~mermaid
stateDiagram-v2
    [*] --> Unallocated
    Unallocated --> Acquired: create / open / allocate
    Acquired --> InUse: initialize successfully
    InUse --> Transferred: ownership transfer
    Transferred --> InUse: new owner uses resource
    InUse --> Released: close / free / unmap
    Acquired --> Released: initialization fails
    InUse --> Released: error / cancellation / shutdown
    Released --> [*]
~~~

Không phải mọi loại tài nguyên đều có đúng các trạng thái trên, nhưng mô hình giúp xác định nơi cần cleanup.

### Acquire

Tài nguyên được tạo hoặc nhận từ hệ điều hành:

- `open()` tạo file descriptor.
- `socket()` tạo socket descriptor.
- `malloc()` cấp phát vùng nhớ.
- `pthread_create()` tạo thread.
- `fork()` tạo tiến trình con.
- `mmap()` ánh xạ vùng nhớ.

Một lời gọi acquire có thể thất bại. Khi thất bại, chương trình phải kiểm tra giá trị trả về và không sử dụng tài nguyên chưa được tạo.

### Initialize và use

Sau khi acquire, chương trình có thể cần khởi tạo trạng thái, kiểm tra quyền, cấu hình timeout hoặc thiết lập callback. Nếu một bước giữa chừng thất bại, mọi tài nguyên đã acquire trước đó phải được thu hồi.

### Transfer hoặc borrow

Tài nguyên có thể được chuyển quyền sở hữu hoặc chỉ cho thành phần khác mượn. Hai trường hợp này phải được phân biệt trong API và tài liệu.

### Release

Tài nguyên được trả về hệ điều hành hoặc bộ cấp phát:

- `close(fd)` đóng một file descriptor.
- `free(ptr)` trả vùng nhớ đã cấp phát cho allocator.
- `munmap()` bỏ ánh xạ vùng nhớ.
- `pthread_join()` chờ thread kết thúc và thu hồi một số tài nguyên thread có thể join.
- `wait()`/`waitpid()` thu thập trạng thái tiến trình con.
- `shm_unlink()` gỡ tên đối tượng shared memory POSIX.

Một lời gọi release không phải lúc nào cũng đồng nghĩa mọi dữ liệu vật lý biến mất ngay. Ví dụ, `free()` có thể đưa block về allocator để tái sử dụng; `unlink()` có thể xóa tên file nhưng inode còn tồn tại khi descriptor vẫn mở.

## 4. File descriptor và vòng đời file

Trên Unix-like, file descriptor (FD) là một số nguyên nhỏ mà tiến trình dùng để tham chiếu đến đối tượng I/O. Ba descriptor phổ biến:

- `0`: standard input (`stdin`).
- `1`: standard output (`stdout`).
- `2`: standard error (`stderr`).

Các lời gọi `open()`, `socket()`, `pipe()` và một số API khác trả về FD. Bảng FD thuộc về tiến trình, còn kernel quản lý open file description hoặc object tương ứng phía sau.

### Descriptor và open file description

Một FD là tham chiếu trong bảng descriptor của tiến trình. Nhiều descriptor có thể cùng trỏ tới một open file description, ví dụ sau `dup()` hoặc khi descriptor được kế thừa qua `fork()`.

Open file description giữ một số trạng thái dùng chung như file offset và file status flags. Vì vậy, hai descriptor được nhân bản có thể cùng ảnh hưởng đến vị trí đọc/ghi của một file.

~~~mermaid
flowchart TB
    P["Process FD table"] --> F0["fd 3"]
    P --> F1["fd 4"]
    F0 --> O["Open file description"]
    F1 --> O
    O --> I["Kernel file / inode"]
~~~

### close() làm gì?

`close(fd)` loại bỏ một tham chiếu FD khỏi bảng của tiến trình. Khi không còn tham chiếu phù hợp, kernel có thể giải phóng object liên quan. Nếu một FD khác vẫn tham chiếu cùng open file description hoặc object, tài nguyên nền có thể tiếp tục tồn tại.

Đóng FD không nhất thiết làm file bị xóa. Nó chỉ kết thúc một tham chiếu đang mở.

### Xóa tên file khác với đóng file

Trên POSIX, `unlink(path)` xóa directory entry. Nếu một tiến trình vẫn mở file, dữ liệu vẫn có thể được truy cập qua FD cho đến khi tham chiếu cuối cùng được đóng. Dung lượng file chỉ được thu hồi khi không còn tên và không còn tham chiếu đang mở.

Vì vậy, `df` có thể cho thấy filesystem vẫn đầy dù `du` không tìm thấy file lớn tương ứng: một file đã bị unlink nhưng còn được tiến trình giữ mở là một nguyên nhân có thể xảy ra.

### Rò rỉ FD

Nếu chương trình mở file hoặc socket trong một vòng lặp mà không đóng, số FD đang dùng tăng dần. Khi chạm giới hạn, thao tác tạo FD mới có thể thất bại với `EMFILE` (vượt giới hạn của tiến trình) hoặc `ENFILE` (hết file table toàn hệ thống).

Một lỗi khác là quên đóng một đầu pipe. Reader có thể không nhận được EOF vì vẫn còn một writer descriptor mở ở đâu đó, dù tiến trình tạo pipe nghĩ rằng công việc đã kết thúc.

### Close-on-exec

Sau `fork()`, tiến trình con kế thừa các descriptor đang mở. Sau `execve()`, các descriptor không có cờ close-on-exec vẫn có thể tiếp tục mở trong chương trình mới. Điều này có thể làm rò rỉ quyền truy cập file, socket hoặc pipe sang tiến trình không cần chúng.

Sử dụng `O_CLOEXEC` khi tạo FD nếu không cần kế thừa qua exec, hoặc đặt `FD_CLOEXEC` bằng `fcntl()`. Ưu tiên cách thiết lập close-on-exec ngay khi tạo descriptor để tránh race giữa tạo FD và bật cờ trong chương trình đa luồng.

~~~c
int fd = open(path, O_RDONLY | O_CLOEXEC);
if (fd == -1) {
    perror("open");
    return -1;
}
~~~

Không phải mọi API đều có cờ `O_CLOEXEC`; với API khác, hãy tìm biến thể có close-on-exec hoặc thiết lập cờ phù hợp.

### Lưu ý khi close() báo lỗi

Một số lỗi ghi trễ có thể chỉ được báo khi đóng file. Ứng dụng cần kiểm tra kết quả `close()` nếu độ bền dữ liệu quan trọng. Trên Linux, không nên lặp lại `close(fd)` một cách mù quáng khi nó trả `EINTR`, vì descriptor có thể đã được giải phóng và số FD có thể được tái sử dụng cho tài nguyên khác. Cách xử lý cần theo semantics nền tảng và API cụ thể.

## 5. Socket, TCP và trạng thái sau khi đóng

Socket có vòng đời riêng:

1. `socket()` tạo endpoint.
2. `bind()` gắn địa chỉ local nếu cần.
3. `listen()` hoặc `connect()` thiết lập vai trò server/client.
4. `accept()`, `send()` và `recv()` trao đổi dữ liệu.
5. `shutdown()` có thể đóng một chiều truyền/nhận.
6. `close()` giải phóng descriptor.

Đóng socket descriptor không có nghĩa mọi trạng thái TCP biến mất ngay. TCP có thể giữ trạng thái như `TIME_WAIT` để xử lý gói trễ và bảo vệ việc tái sử dụng kết nối theo quy tắc giao thức.

`TIME_WAIT` thường là trạng thái trong TCP stack, không phải FD ứng dụng còn mở. Không nên kết luận có rò rỉ FD chỉ vì thấy nhiều kết nối `TIME_WAIT` trong `ss`.

### Half-close và close

`shutdown(fd, SHUT_WR)` ngừng gửi dữ liệu theo chiều ghi nhưng vẫn có thể cho phép nhận dữ liệu. `close(fd)` loại bỏ descriptor hiện tại. Khi có nhiều descriptor tham chiếu cùng socket, socket có thể tiếp tục tồn tại đến khi các tham chiếu phù hợp được đóng.

### Socket leak và connection pool

Một connection pool giữ socket mở có chủ đích để tái sử dụng. Đây không phải leak nếu số kết nối bị giới hạn, có timeout, health check và quy tắc đóng khi shutdown. Nó trở thành vấn đề nếu pool không giới hạn, không loại bỏ kết nối lỗi hoặc không đóng khi ứng dụng dừng.

## 6. Bộ nhớ và vòng đời cấp phát

Bộ nhớ động thường được quản lý theo cặp acquire-release:

| Cấp phát | Giải phóng |
|---|---|
| `malloc()` | `free()` |
| `calloc()` | `free()` |
| `realloc()` trả vùng mới | Dùng con trỏ trả về; vùng cũ được xử lý theo semantics của `realloc()`. |
| `mmap()` | `munmap()` |
| `new` trong C++ | `delete` tương ứng |
| `new[]` trong C++ | `delete[]` tương ứng |

### Memory leak

Memory leak xảy ra khi một allocation vẫn còn tồn tại dù chương trình không còn cần dùng nó hoặc đã mất đường tham chiếu để giải phóng. Vùng nhớ có thể vẫn reachable nhưng bị giữ nhầm, hoặc đã bị mất pointer nên không thể gọi `free()` đúng cách.

Ví dụ C:

~~~c
void process_request(void) {
    char *buffer = malloc(4096);
    if (buffer == NULL) {
        return;
    }

    if (load_data(buffer) < 0) {
        return; /* Leak: thiếu free(buffer). */
    }

    handle_data(buffer);
    free(buffer);
}
~~~

Nếu `load_data()` thất bại, hàm trả về mà không gọi `free()`. Lỗi có thể chỉ xuất hiện khi request lỗi lặp lại nhiều lần.

### Sửa bằng một đường cleanup

~~~c
void process_request(void) {
    char *buffer = malloc(4096);
    if (buffer == NULL) {
        return;
    }

    if (load_data(buffer) < 0) {
        goto cleanup;
    }

    handle_data(buffer);

cleanup:
    free(buffer);
}
~~~

Đối với C, một nhãn cleanup hoặc cấu trúc quản lý tài nguyên có kỷ luật giúp mọi nhánh thoát đi qua đúng thao tác release. Khi có nhiều tài nguyên, cần giải phóng theo thứ tự ngược với thứ tự acquire.

### Các lỗi bộ nhớ liên quan

- **Leak:** không giải phóng vùng nhớ không còn dùng.
- **Double free:** giải phóng cùng vùng nhớ nhiều lần.
- **Use-after-free:** truy cập vùng nhớ sau khi đã giải phóng.
- **Invalid free:** giải phóng con trỏ không do allocator tương ứng trả về.
- **Buffer overflow:** truy cập vượt giới hạn vùng nhớ.
- **Fragmentation:** bộ nhớ còn trống nhưng bị chia thành các mảnh khó đáp ứng yêu cầu cấp phát.

Các lỗi này có thể làm hỏng heap, gây crash hoặc tạo lỗ hổng bảo mật.

### free() không nhất thiết làm RSS giảm ngay

Allocator có thể giữ các block đã được giải phóng trong arena hoặc cache nội bộ để phục vụ lần cấp phát sau. Do đó, `free()` thành công không có nghĩa hệ điều hành lập tức thu hồi cùng lượng physical memory từ tiến trình.

Phân biệt:

- Bộ nhớ không còn thuộc object của ứng dụng.
- Bộ nhớ đã trả về allocator.
- Trang nhớ đã được trả về kernel.
- RSS hoặc memory usage quan sát từ bên ngoài.

Một chương trình có RSS cao chưa đủ chứng minh có memory leak. Cần quan sát xu hướng, heap profile, allocation/free và working set.

## 7. Ownership trong các ngôn ngữ lập trình

Các ngôn ngữ cung cấp những cách khác nhau để biểu diễn ownership, nhưng nguyên tắc hệ điều hành vẫn giống nhau: tài nguyên phải có thời điểm release rõ ràng.

### C và C++

C thường dùng hợp đồng API và quy ước thủ công: hàm nào tạo tài nguyên, hàm nào phải giải phóng. C++ dùng RAII (Resource Acquisition Is Initialization): đối tượng sở hữu tài nguyên và giải phóng trong destructor khi đối tượng rời lifetime.

Ví dụ C++:

~~~cpp
#include <fstream>
#include <stdexcept>
#include <string>

void write_report(const std::string& path) {
    std::ofstream file(path);
    if (!file) {
        throw std::runtime_error("cannot open report");
    }

    file << "report data\n";
} // Destructor đóng file khi file rời scope.
~~~

RAII cũng áp dụng cho mutex lock, socket wrapper, memory mapping và nhiều tài nguyên khác. Cần dùng đúng kiểu sở hữu; không tạo hai wrapper độc lập cùng nghĩ mình sở hữu một raw handle nếu không có cơ chế shared ownership.

### Rust

Rust biểu diễn ownership ở cấp kiểu dữ liệu. Một giá trị có một owner chính; khi owner rời scope, `Drop` chạy để giải phóng tài nguyên. Borrowing cho phép dùng tham chiếu mà không chuyển ownership; quy tắc borrow checker giúp ngăn nhiều trường hợp use-after-free và data race ở compile time.

`Rc`/`Arc` cung cấp shared ownership bằng reference counting. `Arc` phù hợp khi cần chia sẻ giữa thread; nó không tự giải quyết deadlock, logic race hoặc reference cycle. Với cycle, cần thiết kế lại đồ thị tham chiếu hoặc dùng `Weak`.

### Java, Go và garbage collection

Garbage collector tự động thu hồi một số object heap khi chúng không còn reachable. Nhưng file descriptor, socket, database connection, lock và handle bên ngoài heap vẫn cần đóng theo thời điểm xác định.

Nếu chỉ chờ GC:

- FD có thể bị giữ lâu hơn dự kiến.
- Connection pool có thể cạn.
- Transaction có thể giữ lock.
- File có thể không flush/close đúng thời điểm.
- Native memory hoặc handle ngoài heap có thể không được quản lý như object thông thường.

Hãy dùng `try-with-resources` trong Java, `defer` trong Go hoặc context manager trong Python để đóng tài nguyên xác định.

### Python context manager

~~~python
with open("report.txt", "w", encoding="utf-8") as file:
    file.write("report data\n")
~~~

Khi rời khỏi khối `with`, Python gọi giao thức cleanup của file object, kể cả khi có exception trong khối. Với nhiều tài nguyên, có thể dùng `contextlib.ExitStack` để quản lý tập tài nguyên được tạo động.

## 8. Tài nguyên chia sẻ và reference counting

Một tài nguyên có thể được nhiều thành phần cùng sử dụng. Ví dụ connection pool chia sẻ socket cho nhiều request, hoặc nhiều object giữ tham chiếu đến cùng buffer.

### Reference counting

Reference counting giữ một bộ đếm số tham chiếu đang sở hữu tài nguyên. Khi bộ đếm về 0, tài nguyên được giải phóng.

Ưu điểm:

- Thời điểm giải phóng thường xác định hơn tracing GC.
- Phù hợp với shared ownership đơn giản.

Nhược điểm:

- Mỗi thay đổi tham chiếu cần cập nhật bộ đếm.
- Có chi phí đồng bộ khi chia sẻ giữa thread.
- Vòng tham chiếu có thể giữ tài nguyên mãi mãi.
- Bộ đếm sai có thể gây leak hoặc giải phóng quá sớm.

### Ownership transfer

Một cách giảm phức tạp là chuyển quyền sở hữu rõ ràng. Ví dụ, một hàm tạo socket và trả về wrapper sở hữu socket; caller nhận wrapper và là bên duy nhất chịu trách nhiệm đóng. Thành phần khác chỉ mượn tham chiếu trong thời gian ngắn.

### Shared resource cần một giao thức

Nếu nhiều thread cùng dùng một socket hoặc file, cần quy định:

- Ai được đóng tài nguyên?
- Khi nào không còn request nào dùng?
- Có cần reference count, lock hoặc cancellation token không?
- Shutdown có chờ các thao tác đang chạy không?
- Nếu một thread lỗi, tài nguyên chia sẻ có còn hợp lệ không?

Không nên đóng một descriptor từ thread khác chỉ để “hủy” thao tác đang chờ mà không hiểu semantics của API và khả năng descriptor number được tái sử dụng.

## 9. Lock, mutex và vòng đời đồng bộ

Lock cũng là tài nguyên. Nếu một thread lấy mutex rồi trả về sớm mà không unlock, các thread khác có thể chờ vô hạn.

Ví dụ C:

~~~c
pthread_mutex_lock(&mutex);

if (operation_failed()) {
    pthread_mutex_unlock(&mutex);
    return -1;
}

update_shared_state();
pthread_mutex_unlock(&mutex);
~~~

Mọi đường thoát sau khi acquire lock đều phải release đúng một lần, trừ khi lock được chuyển giao theo một giao thức đã định nghĩa.

### Deadlock không giống resource leak

- Resource leak: tài nguyên vẫn bị giữ nhưng không còn được dùng hoặc không còn đường giải phóng.
- Deadlock: các thread giữ và chờ tài nguyên theo chu trình, không thể tiếp tục.

Deadlock có thể khiến lock không bao giờ được giải phóng dù chương trình vẫn giữ reference hợp lệ. Một số loại lock kernel tự được giải phóng khi tiến trình kết thúc; mutex trong shared memory hoặc lock do ứng dụng quản lý có thể cần cơ chế recovery riêng.

### Lock file và process exit

Các loại file lock có semantics khác nhau:

- POSIX record lock truyền thống gắn với process. Trên Linux, khi process đóng bất kỳ FD nào tham chiếu tới file đó, các record lock process-associated của process trên file có thể bị giải phóng, kể cả FD khác vẫn mở.
- Open-file-description lock gắn với open file description và tồn tại cho đến khi tham chiếu cuối cùng tới description được đóng.
- Trên Linux, `flock()` gắn với open file table entry; các descriptor được nhân bản chia sẻ cùng lock và lock được giải phóng khi tham chiếu cuối cùng đóng.

Không nên khái quát rằng mọi file lock đều được giải phóng theo cùng một sự kiện; hãy kiểm tra semantics của hệ điều hành và API cụ thể.

Nếu ứng dụng dùng lock để điều phối nhiều process, hãy đọc semantics của API cụ thể và kiểm thử các tình huống `fork()`, `dup()`, `close()` và process crash.

### Robust mutex

Robust mutex trên một số hệ POSIX cho phép thread nhận biết mutex owner đã chết. Thread nhận `EOWNERDEAD` có thể kiểm tra và phục hồi trạng thái chia sẻ rồi đánh dấu mutex nhất quán. Robust mutex không tự khôi phục dữ liệu; ứng dụng vẫn phải thiết kế quy trình recovery.

## 10. Process, thread và tài nguyên con

Tiến trình tạo tiến trình con bằng `fork()` hoặc API tương ứng. Parent có trách nhiệm thu thập trạng thái child bằng `wait()`, `waitpid()` hoặc cơ chế quản lý tương đương.

### Zombie process

Khi child kết thúc, kernel giữ lại một lượng thông tin tối thiểu như PID và exit status để parent có thể thu thập. Child ở trạng thái zombie cho đến khi được `wait()` thu hồi. Zombie không tiếp tục chạy và thường không giữ toàn bộ memory hay file descriptor như một tiến trình đang hoạt động, nhưng vẫn chiếm một entry PID/process table.

Nếu parent không wait child, zombie có thể tích lũy và góp phần cạn PID.

~~~c
pid_t pid = fork();
if (pid == 0) {
    _exit(0);
} else if (pid > 0) {
    int status;
    if (waitpid(pid, &status, 0) == -1) {
        perror("waitpid");
    }
} else {
    perror("fork");
}
~~~

Trong server tạo nhiều child, có thể dùng vòng lặp xử lý `SIGCHLD` và gọi `waitpid(-1, ..., WNOHANG)` cho đến khi không còn child đã kết thúc cần thu hồi. Cần tránh làm công việc phức tạp không async-signal-safe bên trong signal handler; một event loop hoặc self-pipe/signalfd có thể phù hợp hơn.

### Thread lifetime

Thread có thể là joinable hoặc detached:

- Joinable thread cần được `pthread_join()` để thu thập kết quả và thu hồi tài nguyên thread ở user/kernel runtime.
- Detached thread tự giải phóng một số tài nguyên khi kết thúc, nhưng caller không thể join để lấy kết quả.

Nếu tạo thread liên tục mà không join hoặc detach, tài nguyên quản lý thread có thể tích lũy.

### Process exit có tự giải phóng mọi thứ không?

Khi một process kết thúc, kernel thu hồi phần lớn tài nguyên gắn với process như FD, address space và nhiều kernel object. Tuy nhiên:

- IPC object có thể tồn tại ngoài lifetime của process.
- File đã unlink nhưng còn được process khác mở vẫn tồn tại.
- Child process có thể tiếp tục chạy hoặc được reparent.
- Tài nguyên bên ngoài kernel như lease, transaction hoặc remote session có thể cần protocol cleanup.
- Dữ liệu chưa flush hoặc commit có thể mất.

Vì vậy, không nên dùng process exit làm chiến lược cleanup duy nhất cho ứng dụng chạy lâu dài.

## 11. IPC và tài nguyên tồn tại ngoài tiến trình

Một số đối tượng IPC có lifetime độc lập với một process cụ thể.

### POSIX shared memory

`shm_open()` tạo hoặc mở đối tượng shared memory theo tên. `mmap()` ánh xạ nó vào address space. `shm_unlink()` xóa tên; vùng nhớ được thu hồi sau khi không còn mapping hoặc reference phù hợp.

Nếu chỉ `munmap()` mà quên `shm_unlink()`, tên shared memory có thể còn tồn tại và chiếm tài nguyên hệ thống. Nếu unlink quá sớm, process khác có thể không mở được tên dù mapping hiện tại vẫn hoạt động.

### System V IPC

Shared memory, semaphore và message queue System V có thể tồn tại sau khi process tạo ra kết thúc cho đến khi được xóa bằng API `IPC_RMID` hoặc cơ chế quản trị hệ thống. Một ứng dụng cần có quy tắc tạo, attach, detach và remove rõ ràng.

### Named semaphore

POSIX named semaphore được mở bằng `sem_open()` và gỡ tên bằng `sem_unlink()`. `sem_close()` đóng tham chiếu của process. Hai thao tác có mục đích khác nhau: đóng handle hiện tại và xóa tên để không mở mới.

### Pipe và EOF

Pipe chỉ trả EOF cho reader khi mọi file descriptor tham chiếu đầu ghi đã được đóng. Nếu process con vô tình kế thừa write end và giữ nó mở, parent có thể chờ EOF vô hạn dù writer chính đã kết thúc.

Đây là ví dụ điển hình cho thấy một FD bị quên đóng có thể gây lỗi đồng bộ, không chỉ làm tăng số descriptor.

## 12. Error path, cancellation và shutdown

Rò rỉ thường xuất hiện ở nhánh lỗi vì chương trình chỉ kiểm tra cleanup trên đường thành công.

Các điểm dễ bỏ sót:

- Lỗi sau khi mở file nhưng trước khi parse xong.
- Exception giữa hai lần acquire.
- Timeout khi chờ network hoặc lock.
- Hủy coroutine/task đang giữ socket, lock hoặc transaction.
- Thread bị cancel khi đang giữ mutex.
- Shutdown khi còn request đang chạy.
- Lỗi một phần khi tạo nhiều tài nguyên theo chuỗi.

### Quy tắc cleanup

1. Ghi nhận tài nguyên ngay sau khi acquire thành công.
2. Nếu bước khởi tạo tiếp theo thất bại, giải phóng mọi tài nguyên đã tạo.
3. Giải phóng theo thứ tự ngược với thứ tự acquire khi các tài nguyên phụ thuộc nhau.
4. Cleanup phải an toàn khi được gọi nhiều lần nếu API có thể cần idempotency.
5. Không dùng một biến trạng thái mơ hồ để biểu diễn nhiều quyền sở hữu.
6. Shutdown phải ngừng nhận việc mới, chờ hoặc hủy việc đang chạy theo chính sách, rồi mới đóng tài nguyên dùng chung.

### Ví dụ Python với nhiều tài nguyên

~~~python
from contextlib import ExitStack
import socket


def fetch_report(path: str, host: str, port: int) -> bytes:
    with ExitStack() as stack:
        report = stack.enter_context(open(path, "rb"))

        conn = socket.create_connection((host, port), timeout=3.0)
        stack.callback(conn.close)

        payload = report.read()
        conn.sendall(payload)
        return conn.recv(4096)
~~~

`ExitStack` ghi nhận callback cleanup ngay khi tài nguyên được acquire. Khi thoát khỏi scope, các callback được gọi theo thứ tự ngược, kể cả khi có exception. Trong code thực tế, giao thức network cần định dạng request/response và xử lý partial response phù hợp; ví dụ chỉ minh họa quản lý lifetime.

### Async cancellation

Trong hệ thống async, task có thể bị cancel tại điểm `await`. Nếu task đang sở hữu socket, lock hoặc transaction, cleanup cần được bảo đảm qua `try/finally` hoặc async context manager. Không nên nuốt cancellation vô hạn hoặc giữ lock trong lúc thực hiện cleanup có thể chờ lâu.

## 13. Resource leak và các trạng thái dễ nhầm

Không phải mọi tài nguyên đang được giữ đều là leak.

| Hiện tượng | Có phải leak? | Cách phân biệt |
|---|---|---|
| Connection pool giữ số socket giới hạn | Không, nếu có owner và policy rõ | Số lượng ổn định, có idle timeout và shutdown cleanup. |
| TCP `TIME_WAIT` tăng sau nhiều kết nối | Không nhất thiết | Đây là trạng thái TCP trong kernel, không chứng minh FD ứng dụng còn mở. |
| RSS cao sau `free()` | Không nhất thiết | Allocator có thể giữ arena/cache; cần heap profile và xu hướng. |
| File đã unlink nhưng vẫn chiếm dung lượng | Có thể là FD leak hoặc tham chiếu hợp lệ chưa đóng | Kiểm tra `lsof +L1` và process đang giữ file. |
| Zombie process | Process chưa được wait | Kiểm tra PPID và trạng thái `Z`; không phải process còn chạy. |
| Shared memory name còn sau shutdown | Có thể là IPC leak | Kiểm tra tên/object và quy tắc unlink/remove. |
| Cache tăng rồi ổn định | Thường không phải leak | Dung lượng đạt plateau và được tái sử dụng/evict. |

### Định nghĩa vận hành

Một resource leak có thể nhận diện qua ba dấu hiệu:

1. Tài nguyên còn bị giữ hoặc chiếm chỗ.
2. Công việc cần tài nguyên đã kết thúc hoặc không còn chủ thể hợp lệ cần dùng nó.
3. Không có đường giải phóng hoặc thu hồi tự động phù hợp.

Trong thực tế, có thể khó biết một cache là chủ đích hay leak. Hãy xác định hợp đồng lifetime, giới hạn tối đa và hành vi sau khi workload giảm.

## 14. Giới hạn tài nguyên và biểu hiện khi cạn

Hệ điều hành đặt nhiều giới hạn để bảo vệ process và toàn hệ thống.

Trên Linux, một số giới hạn thường gặp:

- `RLIMIT_NOFILE`: số file descriptor tối đa một process có thể mở.
- `RLIMIT_NPROC`: giới hạn số process/thread theo user trong điều kiện áp dụng.
- `RLIMIT_AS`: giới hạn virtual address space.
- `RLIMIT_FSIZE`: giới hạn kích thước file mà process có thể tạo.
- `RLIMIT_CORE`: giới hạn kích thước core dump.
- cgroup `memory.max`: giới hạn memory của cgroup.
- cgroup `pids.max`: giới hạn số task trong cgroup.

Khi chạm giới hạn, chương trình có thể nhận lỗi như `EMFILE`, `ENOMEM`, `EAGAIN` hoặc bị OOM killer xử lý tùy loại tài nguyên và cấu hình.

### Giới hạn theo process và theo cgroup

RLIMIT thường áp dụng cho process hoặc user theo loại giới hạn; cgroups quản lý một nhóm process. Một container có thể không chạm RLIMIT_NOFILE nhưng vẫn chạm cgroup memory limit. Ngược lại, process có thể hết FD dù host còn rất nhiều descriptor trống.

### Vì sao cần giới hạn cả pool?

Nếu mỗi request tạo một kết nối và pool không giới hạn, lượng FD có thể tăng theo concurrency. Đặt connection limit, queue limit, timeout và backpressure giúp hệ thống giữ tài nguyên trong một miền có thể dự đoán.

Giới hạn không sửa lỗi leak, nhưng giảm tốc độ cạn tài nguyên và giúp sự cố ít lan rộng hơn.

## 15. Chẩn đoán rò rỉ tài nguyên trên Linux

Chẩn đoán bắt đầu bằng việc xác định loại tài nguyên tăng bất thường, process sở hữu và thời điểm bắt đầu.

### File descriptor

~~~bash
ls /proc/<pid>/fd | wc -l
ls -l /proc/<pid>/fd
lsof -p <pid>
~~~

`/proc/<pid>/fd` cho biết các descriptor mà process đang giữ. `lsof` hiển thị file, socket, pipe và một số đối tượng khác. Nếu nghi file đã unlink nhưng vẫn mở:

~~~bash
lsof +L1
~~~

### Bộ nhớ

~~~bash
cat /proc/<pid>/status | grep -E '^(VmRSS|VmSize|VmData|VmSwap):'
cat /proc/<pid>/smaps_rollup
~~~

RSS, virtual size và heap allocation đo các khía cạnh khác nhau. Dùng heap profiler, AddressSanitizer hoặc Valgrind để tìm allocation không được giải phóng; dùng `smaps` để xem mapping và phân tích bộ nhớ native/shared.

### Process và thread

~~~bash
ps -o pid,ppid,stat,cmd -p <pid>
ps -eLf | grep <process-name>
cat /proc/<pid>/status | grep -E '^(Threads|State):'
~~~

Đếm thread và process theo thời gian. Tìm zombie bằng trạng thái `Z`, kiểm tra PPID và xác định parent có gọi wait hay không.

### Socket và network

~~~bash
ss -tanp
ss -uanp
lsof -i -a -p <pid>
~~~

Phân biệt socket FD đang mở trong process với TCP state tồn tại trong kernel. `ss` có thể hiển thị `TIME_WAIT` dù không có process giữ FD tương ứng.

### Theo dõi system call

~~~bash
strace -f -e trace=openat,close,socket,accept,connect,dup,dup2,pipe,clone,execve -p <pid>
~~~

Tracing giúp tìm đường tạo tài nguyên mà không có release tương ứng. Không nên bật tracing nặng liên tục trên production nếu chưa đánh giá overhead và dữ liệu nhạy cảm trong trace.

### Xác định xu hướng

Đo định kỳ số FD, RSS, thread, child process, socket, queue length và số object trong pool. So sánh sau mỗi chu kỳ workload giống nhau. Một đường tăng đều không quay về plateau sau khi tải giảm là dấu hiệu cần điều tra.

## 16. Chẩn đoán trên Windows

Windows dùng HANDLE để tham chiếu nhiều đối tượng kernel như file, process, thread, event, mutex và registry key.

### Đóng handle

API tạo handle thường trả về `HANDLE`; ứng dụng phải gọi `CloseHandle()` khi không còn sử dụng. Một số API có hàm release riêng như `FindClose()`, `RegCloseKey()` hoặc `closesocket()` cho Winsock. Cần dùng đúng hàm theo loại handle; không áp dụng `CloseHandle()` cho mọi loại tài nguyên.

### Handle inheritance

Handle có thể được đánh dấu cho phép kế thừa qua tạo process. Nếu child không cần handle đó, hãy tạo handle không inheritable hoặc cấu hình danh sách handle được kế thừa khi tạo process. Việc kế thừa ngoài ý muốn có thể làm file hoặc pipe tiếp tục mở sau khi parent nghĩ rằng đã đóng.

### Công cụ quan sát

- Task Manager hoặc Process Explorer: xem handle count, thread count và memory.
- Resource Monitor: quan sát file, disk, network và process.
- Handle utility: tìm process đang giữ một file hoặc object.
- Windows Performance Recorder/Analyzer: thu thập và phân tích trace.
- Application Verifier hoặc công cụ debug: tìm lỗi handle và heap theo môi trường phát triển.

Job Object có thể nhóm process và áp dụng một số giới hạn tài nguyên/quản lý vòng đời cho process group. Nó không thay thế việc đóng handle và giải phóng object do ứng dụng sở hữu.

## 17. Thiết kế API để ownership rõ ràng

API tốt cần thể hiện ownership trong tên hàm, kiểu trả về, tài liệu và hành vi lỗi.

Ví dụ hợp đồng:

| API | Hợp đồng nên nói rõ |
|---|---|
| `open_connection()` | Trả về connection do caller sở hữu; caller phải close. |
| `borrow_connection()` | Trả tham chiếu mượn; caller không được close. |
| `take_connection()` | Chuyển ownership cho caller. |
| `register_callback()` | Ai hủy đăng ký và callback có thể còn được gọi sau shutdown không? |
| `start_worker()` | Ai stop worker, join thread và xử lý exception? |
| `map_file()` | Ai gọi unmap và file descriptor có được giữ lại không? |

### Nguyên tắc thiết kế

1. Ưu tiên kiểu dữ liệu sở hữu tài nguyên thay vì truyền raw handle không có hợp đồng.
2. Dùng tên `take`, `adopt`, `borrow` hoặc `clone` khi chúng phản ánh đúng semantics.
3. Không trả raw pointer/FD rồi giấu mất trách nhiệm release.
4. Với shared ownership, xác định chính xác thời điểm owner cuối cùng kết thúc.
5. Cleanup phải an toàn khi exception, timeout và cancellation xảy ra.
6. API shutdown nên có thể gọi lặp lại hoặc có trạng thái rõ ràng nếu không idempotent.
7. Đưa giới hạn pool và timeout vào cấu hình có thể quan sát.

## 18. Bài thực hành: tìm FD leak

### Chuẩn bị

Trên Linux, tạo một chương trình nhỏ mở file lặp lại mà cố ý không đóng để quan sát FD tăng:

~~~python
import time

handles = []
while True:
    handles.append(open("/dev/null", "rb"))
    print("open descriptors:", len(handles))
    time.sleep(0.2)
~~~

Chạy chương trình trong môi trường thử nghiệm. Ở terminal khác, tìm PID rồi quan sát:

~~~bash
ls /proc/<pid>/fd | wc -l
~~~

Số descriptor tăng theo thời gian. Dừng chương trình sẽ khiến kernel thu hồi descriptor gắn với process, nhưng đây không phải cách sửa lỗi trong ứng dụng chạy lâu dài.

### Sửa lỗi

~~~python
import time

while True:
    with open("/dev/null", "rb") as handle:
        handle.read(1)
    time.sleep(0.2)
~~~

Với `with`, descriptor được đóng sau mỗi vòng lặp. Chạy lại và quan sát số FD: số lượng nên ổn định, không tăng tuyến tính theo số vòng lặp.

### Câu hỏi phân tích

- Vì sao giữ object file trong list làm descriptor tiếp tục mở?
- Vì sao GC không nên là cơ chế duy nhất để đóng file?
- Nếu process bị kill, vì sao descriptor được thu hồi nhưng lỗi thiết kế vẫn còn?
- Nếu file đã bị unlink nhưng process vẫn giữ FD, dung lượng có được thu hồi ngay không?
- Vì sao `TIME_WAIT` không đồng nghĩa socket FD leak?
- Cần đo thêm chỉ số nào để phân biệt leak với connection pool có giới hạn?

## 19. Checklist quản lý vòng đời

Trước khi đưa một thành phần vào production, hãy kiểm tra:

- [ ] Mỗi tài nguyên có owner rõ ràng.
- [ ] API phân biệt ownership transfer với borrowing.
- [ ] Mỗi acquire thành công đều có release tương ứng.
- [ ] Mọi nhánh lỗi và cancellation đều cleanup.
- [ ] Tài nguyên được release theo thứ tự ngược với thứ tự acquire khi có phụ thuộc.
- [ ] File descriptor không bị kế thừa ngoài ý muốn qua exec.
- [ ] Pipe, socket và file được đóng đúng thời điểm.
- [ ] Thread được join hoặc detach theo đúng hợp đồng.
- [ ] Child process được wait để thu hồi exit status.
- [ ] IPC object có quy tắc unlink/remove rõ ràng.
- [ ] Lock luôn được release; deadlock và owner death có kế hoạch xử lý.
- [ ] Connection pool, queue và cache có giới hạn.
- [ ] Có timeout và backpressure cho tài nguyên chờ.
- [ ] Metrics theo dõi FD, memory, thread, PID, socket và pool size.
- [ ] Có kiểm thử chạy lâu và lặp lại đường lỗi.

## 20. Câu hỏi tự kiểm tra

1. Ownership khác lifetime như thế nào?
2. Phân biệt exclusive ownership, borrowing, ownership transfer và shared ownership.
3. Vì sao file descriptor là tham chiếu chứ không phải chính file?
4. `dup()` và `fork()` có thể làm nhiều descriptor cùng tham chiếu một open file description như thế nào?
5. Vì sao `unlink()` không nhất thiết thu hồi dung lượng file ngay?
6. `O_CLOEXEC` ngăn loại rò rỉ nào?
7. Vì sao không nên retry `close()` một cách mù quáng sau `EINTR` trên Linux?
8. TCP `TIME_WAIT` khác socket FD leak ra sao?
9. Memory leak khác fragmentation và allocator caching như thế nào?
10. Vì sao garbage collection không thay thế việc đóng socket hoặc file?
11. RAII giúp cleanup khi exception xảy ra như thế nào?
12. Reference cycle có thể giữ tài nguyên ra sao?
13. Zombie process là gì và vì sao parent phải gọi `wait()`?
14. POSIX shared memory cần `shm_unlink()` trong trường hợp nào?
15. Vì sao quên đóng write end của pipe có thể khiến reader không nhận EOF?
16. Lock leak khác deadlock như thế nào?
17. `RLIMIT_NOFILE` và cgroup memory limit kiểm soát hai loại tài nguyên nào?
18. Dùng công cụ nào để tìm FD, memory, thread, child process và socket bất thường?

Nếu có thể chỉ ra owner của từng tài nguyên, xác định thời điểm acquire/release, xử lý mọi đường lỗi và chứng minh số lượng tài nguyên ổn định sau workload lặp lại, bạn đã nắm được cách quản lý vòng đời tài nguyên ở cấp hệ điều hành.

## Kết luận

Rò rỉ tài nguyên thường bắt đầu từ một hợp đồng ownership không rõ ràng hoặc một đường xử lý quên cleanup. File descriptor, socket, bộ nhớ, lock, thread, process và IPC object đều có vòng đời riêng; thao tác release cũng có semantics khác nhau. `close()`, `free()`, `unlink()`, `wait()` và `shm_unlink()` không thể thay thế cho nhau, và một số trạng thái còn tồn tại hợp lệ sau khi ứng dụng đóng tham chiếu.

Thiết kế tốt xác định owner, phân biệt mượn với chuyển giao, cleanup trên cả đường thành công lẫn lỗi, giới hạn pool và theo dõi xu hướng tài nguyên. RAII, context manager, `defer`, ownership type và reference counting giúp tự động hóa một phần hợp đồng, nhưng vẫn cần hiểu tài nguyên kernel và giao thức bên ngoài. Đo FD, memory, thread, process, socket và IPC theo thời gian sẽ giúp phân biệt leak với cache hoặc trạng thái hệ thống bình thường, từ đó tìm đúng nguyên nhân trước khi tài nguyên cạn kiệt.
