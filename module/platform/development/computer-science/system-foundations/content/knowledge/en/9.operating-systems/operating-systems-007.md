# Tài nguyên được đặt tên bằng handle, bộ mô tả tệp và định danh

Hệ điều hành quản lý nhiều loại tài nguyên: tệp, thư mục, socket mạng, pipe, tiến trình, luồng, thiết bị và đối tượng đồng bộ. Ứng dụng cần một cách chỉ ra tài nguyên đang muốn sử dụng, yêu cầu thao tác trên tài nguyên đó và báo cho hệ điều hành khi không còn cần nữa.

Ba khái niệm thường gặp là **name (tên)**, **identifier (định danh)** và **handle (tay cầm/tham chiếu quản lý)**. Tên giúp tìm tài nguyên trong một namespace; định danh dùng để phân biệt hoặc tra cứu một đối tượng; handle là giá trị mà tiến trình giữ để tham chiếu tới một tài nguyên đã được hệ điều hành mở hoặc cấp quyền sử dụng. Trên Unix/Linux, file descriptor là một loại handle; trên Windows, ứng dụng thường làm việc với kiểu `HANDLE`.

Các khái niệm này liên quan nhưng không đồng nghĩa. Một đường dẫn như `/var/log/app.log` là tên được phân giải qua hệ thống tệp. PID `4200` là định danh tiến trình tại một thời điểm. File descriptor `3` là một mục trong bảng descriptor của tiến trình hiện tại, trỏ tới một đối tượng kernel đang mở. Hiểu đúng sự khác biệt giúp tránh lỗi dùng nhầm tài nguyên, rò rỉ handle, lỗi đồng bộ và lỗ hổng bảo mật.

## 1. Name, identifier và handle khác nhau thế nào?

| Khái niệm | Mục đích | Ví dụ | Đặc điểm |
| --- | --- | --- | --- |
| Name (tên) | Tìm tài nguyên thông qua namespace hoặc quy tắc phân giải | `/home/mai/report.txt`, tên pipe `\\.\pipe\orders` | Có thể đổi tên, có alias hoặc phụ thuộc namespace hiện tại. |
| Identifier (định danh) | Nhận diện hoặc tra cứu một đối tượng | PID, UID, GID, inode number, socket port | Thường là số hoặc chuỗi; không nhất thiết giữ tài nguyên sống hay cấp quyền thao tác. |
| Handle | Tham chiếu tới tài nguyên đã được mở/cấp cho tiến trình | POSIX file descriptor `3`, Windows `HANDLE` | Được hệ điều hành quản lý; thường có vòng đời và quyền truy cập gắn với nó. |

Ví dụ với một tệp:

1. Ứng dụng gọi `open("/data/report.txt", ...)` bằng tên đường dẫn.
2. Kernel phân giải tên qua các thư mục và tìm đối tượng tệp.
3. Kernel kiểm tra quyền, tạo hoặc tham chiếu trạng thái mở và trả về file descriptor.
4. Ứng dụng dùng descriptor đó với `read()`, `write()` hoặc `fstat()` mà không cần phân giải lại đường dẫn ở mỗi thao tác.
5. Khi hoàn tất, ứng dụng gọi `close()` để giải phóng descriptor.

```mermaid
flowchart LR
    N[Path name] --> R[Kernel name resolution]
    R --> O[Open file description / kernel object]
    O --> F[Process file descriptor table]
    F --> H[Integer handle, e.g. fd 3]
    H --> A[read / write / ioctl / close]
```

Tên thường được dùng lúc mở tài nguyên; handle được dùng trong suốt thời gian thao tác. Tài nguyên có thể tiếp tục được tham chiếu bằng handle ngay cả khi tên ban đầu thay đổi hoặc bị xóa, tùy semantics của hệ điều hành.

## 2. Namespace và phân giải tên

**Namespace** là phạm vi trong đó tên được diễn giải. Một đường dẫn tệp không tự chứa toàn bộ danh tính của đối tượng; kernel phải phân giải từng thành phần dựa trên namespace và thư mục hiện hành hoặc thư mục gốc của tiến trình.

Với đường dẫn POSIX:

- Đường dẫn tuyệt đối bắt đầu bằng `/` và được phân giải từ root directory của tiến trình.
- Đường dẫn tương đối được phân giải từ current working directory hoặc một directory file descriptor khi dùng API như `openat()`.
- Mỗi thành phần thư mục được tra cứu qua directory entry.
- Symbolic link có thể chuyển việc phân giải sang một đường dẫn khác.

Hai đường dẫn khác nhau có thể dẫn tới cùng một đối tượng, ví dụ qua hard link hoặc symbolic link. Một đường dẫn cũng có thể trỏ tới đối tượng khác sau khi file bị thay thế hoặc tên được đổi.

Trong Linux, mount namespace có thể làm cùng một đường dẫn hiển thị các cây hệ thống tệp khác nhau cho các tiến trình khác nhau. Container thường dùng namespace để cô lập góc nhìn về filesystem, PID, network và các tài nguyên khác. Vì vậy, tên đường dẫn chỉ có ý nghĩa trong namespace mà tiến trình đang sử dụng.

## 3. Định danh không phải handle

Identifier giúp gọi tên một đối tượng, nhưng thường không giữ tham chiếu sống tới đối tượng đó và không tự cấp quyền thao tác.

Ví dụ:

- **PID:** định danh tiến trình trong một PID namespace. PID có thể được tái sử dụng sau khi tiến trình kết thúc.
- **UID/GID:** định danh user và group dùng trong kiểm tra quyền; chúng không phải handle tới phiên đăng nhập hay đối tượng user đang hoạt động.
- **Inode number:** định danh inode trong phạm vi filesystem; số inode có thể được tái sử dụng sau khi đối tượng cũ bị giải phóng.
- **Port number:** một thành phần của địa chỉ endpoint mạng; chỉ biết port không đồng nghĩa có quyền truy cập socket đang lắng nghe.
- **File descriptor:** khác với các identifier trên, nó là một handle cục bộ trong bảng descriptor của tiến trình.

### Rủi ro identifier bị tái sử dụng

Giả sử một chương trình lưu PID `4200` để gửi tín hiệu sau vài phút. Tiến trình có PID 4200 có thể đã kết thúc; hệ điều hành có thể cấp lại PID đó cho tiến trình khác. Nếu chương trình chỉ dựa vào số PID cũ, nó có thể tác động nhầm tiến trình mới.

Đây là lỗi **identifier reuse**. Cách xử lý là dùng một cơ chế tham chiếu có vòng đời ổn định hơn nếu hệ điều hành cung cấp, hoặc xác minh danh tính và trạng thái tại thời điểm thao tác.

Trên Linux hiện đại, `pidfd_open()` có thể mở một file descriptor tham chiếu tới một tiến trình cụ thể. PIDFD không biến PID thành giá trị không bao giờ đổi; nó cung cấp handle tới đối tượng tiến trình để tránh nhầm lẫn do PID được tái sử dụng trong các thao tác tiếp theo. Có thể dùng `poll()` để theo dõi tiến trình kết thúc và API phù hợp như `pidfd_send_signal()` để gửi tín hiệu qua handle.

## 4. File descriptor trên Unix/Linux

**File descriptor (FD)** là một số nguyên không âm do kernel cấp cho tiến trình khi mở tệp hoặc tạo một số loại đối tượng I/O. Tiến trình dùng số đó trong các system call như `read()`, `write()`, `fstat()`, `fcntl()` và `close()`.

Ba descriptor chuẩn thường có sẵn khi chương trình bắt đầu:

| FD | Tên quy ước | Mục đích thường dùng |
| ---: | --- | --- |
| `0` | Standard input (`stdin`) | Nhận dữ liệu đầu vào. |
| `1` | Standard output (`stdout`) | Ghi kết quả thông thường. |
| `2` | Standard error (`stderr`) | Ghi thông báo lỗi/chẩn đoán. |

Các descriptor mới thường được cấp từ số nhỏ nhất đang còn trống trong bảng của tiến trình. Vì vậy, FD `3` không có ý nghĩa toàn cục; FD `3` của process A và FD `3` của process B có thể trỏ tới hai tài nguyên hoàn toàn khác nhau.

File descriptor cũng không chỉ đại diện cho tệp thông thường. Trên Unix/Linux, FD có thể tham chiếu:

- Regular file hoặc directory.
- Pipe hoặc FIFO.
- TCP/UDP socket.
- Terminal hoặc thiết bị.
- Eventfd, timerfd, signalfd, epoll instance và các đối tượng kernel khác.

Đây là một phần của triết lý Unix: nhiều loại tài nguyên có thể được thao tác qua giao diện I/O dựa trên descriptor, dù từng loại vẫn có system call hoặc ioctl riêng.

## 5. Ba lớp đối tượng phía sau file descriptor

Để hiểu chính xác FD, cần phân biệt descriptor trong tiến trình, open file description trong kernel và đối tượng hệ thống tệp.

```mermaid
flowchart TD
    subgraph P[Process A]
        FD3[fd 3]
        FD4[fd 4]
        FDT[File descriptor table]
        FD3 --> FDT
        FD4 --> FDT
    end
    FDT --> OFD[Open file description]
    OFD --> OBJ[Underlying kernel object / inode]
```

### File descriptor table

Mỗi tiến trình có một bảng descriptor về mặt logic. Bảng ánh xạ số FD sang entry kernel tương ứng. Entry có các descriptor flags, ví dụ `FD_CLOEXEC`.

Các thread trong cùng tiến trình thông thường chia sẻ bảng FD. Trong Linux, các thread tạo theo mô hình chia sẻ file table có thể cùng nhìn thấy thao tác mở/đóng descriptor của nhau. Vì vậy, thao tác `close()` ở một thread có thể ảnh hưởng thread khác đang dùng cùng số FD nếu chương trình không đồng bộ.

### Open file description

Khi `open()` thành công, kernel tạo một **open file description** (trên Linux gắn với đối tượng `struct file`) hoặc tham chiếu tới trạng thái mở tương ứng. Nó lưu trạng thái dùng chung cho lần mở, chẳng hạn:

- File offset hiện tại.
- File status flags như `O_APPEND` hoặc `O_NONBLOCK`.
- Tham chiếu tới đối tượng file/socket/pipe cụ thể.

Nhiều FD có thể trỏ tới cùng một open file description, ví dụ sau `dup()` hoặc `fork()`.

### Đối tượng nền tảng

Với regular file, open file description tham chiếu tới đối tượng trong filesystem, thường được biểu diễn qua inode và các cấu trúc kernel liên quan. Với socket hoặc pipe, đối tượng nền tảng có cấu trúc và trạng thái khác. Không phải mọi FD đều có inode thông thường.

## 6. File name, directory entry và inode

Trong filesystem kiểu Unix, tên tệp nằm trong directory entry. Directory entry liên kết tên trong thư mục với inode hoặc đối tượng tương ứng. Inode chứa metadata như loại tệp, owner, mode, kích thước và các tham chiếu tới dữ liệu.

Một inode có thể có nhiều hard link, tức nhiều tên directory entry cùng tham chiếu một inode. Vì vậy, tên không phải danh tính duy nhất của nội dung tệp.

```mermaid
flowchart LR
    D1[Directory entry: report.txt] --> I[Inode 81234]
    D2[Directory entry: report-backup.txt] --> I
    I --> DATA[File data blocks]
```

Hai tên trong ví dụ có thể là hai hard link tới cùng một inode. Sửa nội dung qua một tên sẽ thay đổi dữ liệu nhìn thấy qua tên còn lại. Xóa một tên bằng `unlink()` chỉ loại bỏ directory entry đó; inode và dữ liệu chỉ được giải phóng khi không còn hard link và không còn tham chiếu mở cần giữ đối tượng.

### FD tiếp tục dùng được sau rename hoặc unlink

Trên POSIX, nếu một tiến trình đã mở tệp rồi tên tệp bị đổi hoặc bị unlink, FD đang mở vẫn tham chiếu tới đối tượng đã mở. Tiến trình có thể tiếp tục đọc/ghi qua FD theo quyền và trạng thái mở còn hiệu lực, dù không còn đường dẫn ban đầu để mở lại.

Điều này rất hữu ích cho log rotation: daemon có thể tiếp tục ghi vào inode cũ qua FD đã mở cho tới khi đóng nó, trong khi tên log được tạo lại để các lần mở sau nhận inode mới. Công cụ quản trị thường cần yêu cầu tiến trình reopen log nếu muốn chuyển sang tệp mới.

## 7. Mở và sử dụng file descriptor

Ví dụ C tối giản:

```c
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>

int main(void)
{
    int fd = open("report.txt", O_RDONLY | O_CLOEXEC);
    if (fd == -1) {
        perror("open");
        return 1;
    }

    char buffer[4096];
    ssize_t n = read(fd, buffer, sizeof buffer);
    if (n == -1) {
        perror("read");
        close(fd);
        return 1;
    }

    /* Xử lý n byte dữ liệu đã đọc. */
    (void)n;

    if (close(fd) == -1) {
        perror("close");
        return 1;
    }
    return 0;
}
```

Các system call chính:

- `open()` hoặc `openat()` phân giải tên và tạo FD.
- `read()` đọc dữ liệu từ tài nguyên được FD tham chiếu.
- `write()` ghi dữ liệu.
- `lseek()` thay đổi file offset của open file description nếu tài nguyên hỗ trợ seek.
- `fstat()` lấy metadata của đối tượng đang mở mà không cần phân giải lại pathname.
- `fcntl()` đọc hoặc thay đổi một số descriptor/status flags và thực hiện thao tác quản lý FD.
- `close()` đóng descriptor trong bảng của tiến trình.

Trong chương trình thực tế, `read()` và `write()` có thể xử lý ít byte hơn số yêu cầu, bị gián đoạn bởi signal (`EINTR`) hoặc trả lỗi. Ứng dụng cần vòng lặp đọc/ghi phù hợp thay vì giả định một lần gọi luôn hoàn tất toàn bộ dữ liệu.

## 8. Descriptor flags và file status flags

POSIX phân biệt **file descriptor flags** với **file status flags**.

| Loại | Ví dụ | Gắn với |
| --- | --- | --- |
| Descriptor flag | `FD_CLOEXEC` | Một mục FD cụ thể trong bảng descriptor. |
| File status flag | `O_APPEND`, `O_NONBLOCK` | Open file description được các FD có thể chia sẻ. |

`fcntl(fd, F_GETFD)` và `fcntl(fd, F_SETFD, ...)` làm việc với descriptor flags. `fcntl(fd, F_GETFL)` và `fcntl(fd, F_SETFL, ...)` làm việc với file status flags.

Nếu hai FD được tạo bằng `dup()` và trỏ tới cùng open file description, thay đổi status flag dùng chung có thể được quan sát qua cả hai FD. Nhưng `FD_CLOEXEC` là thuộc tính riêng của từng descriptor.

### Close-on-exec

Khi tiến trình gọi `exec()`, chương trình mới thay thế image của tiến trình. Theo mặc định, các FD đang mở được giữ lại qua exec, trừ những FD có `FD_CLOEXEC`.

Nếu ứng dụng quên đóng FD không cần thiết trước exec, tiến trình con có thể vô tình giữ file, socket hoặc pipe mở. Điều này gây rò rỉ tài nguyên, làm pipe không nhận EOF hoặc khiến socket không đóng khi ứng dụng mong đợi.

Có thể đặt close-on-exec khi mở:

```c
int fd = open("secret.txt", O_RDONLY | O_CLOEXEC);
```

Đặt `O_CLOEXEC` ngay trong `open()` thường an toàn hơn mở trước rồi mới gọi `fcntl()` để đặt `FD_CLOEXEC`, đặc biệt trong chương trình đa luồng có thể đồng thời tạo tiến trình con. Cờ được đặt nguyên tử cùng thao tác mở nên giảm cửa sổ race.

Các API tạo FD khác có biến thể close-on-exec, ví dụ `pipe2(O_CLOEXEC)`, `socket(..., SOCK_CLOEXEC)` và `accept4(..., SOCK_CLOEXEC)` trên Linux.

## 9. dup và chia sẻ trạng thái mở

`dup(oldfd)` tạo một descriptor mới tham chiếu cùng open file description với descriptor cũ. Hai FD có số khác nhau nhưng chia sẻ file offset và file status flags.

```c
int fd1 = open("data.bin", O_RDONLY);
int fd2 = dup(fd1);
```

Nếu `read(fd1, buffer, 10)` đọc 10 byte, một lần `read(fd2, ...)` tiếp theo thường bắt đầu từ offset mới sau 10 byte, vì hai FD dùng chung open file description.

Ngược lại, hai lần gọi `open()` độc lập cho cùng pathname thường tạo hai open file description riêng, mỗi lần có file offset riêng, dù chúng tham chiếu cùng inode.

### dup2 và chuyển hướng I/O

`dup2(oldfd, newfd)` làm cho `newfd` tham chiếu cùng open file description với `oldfd`. Nếu `newfd` đang mở, nó được đóng trong thao tác thay thế theo semantics của `dup2()`. Việc thay thế được thực hiện nguyên tử đối với thao tác dup2, tránh khoảng trống giữa close và dup trong trường hợp nhiều thread hoặc signal handler.

Shell dùng ý tưởng này để chuyển hướng output:

```text
command > output.txt
```

Ở mức khái niệm, shell mở `output.txt`, sắp xếp descriptor để FD 1 trỏ tới file mới, rồi thực thi chương trình. Chương trình ghi vào standard output nhưng dữ liệu đi tới tệp.

Không nên tự mô phỏng `dup2()` bằng `close(newfd); dup(oldfd);` trong chương trình đa luồng vì một FD khác có thể được cấp vào khoảng giữa hai thao tác.

## 10. fork, exec và vòng đời descriptor

Khi `fork()` tạo tiến trình con, child nhận các descriptor tương ứng với descriptor của parent. Các descriptor trong hai tiến trình tham chiếu cùng open file descriptions; do đó file offset và một số trạng thái mở được chia sẻ.

```mermaid
flowchart TD
    O[Open file description]
    P[Parent fd 3] --> O
    C[Child fd 3 after fork] --> O
    O --> F[Underlying file]
```

Sau `fork()`:

- Parent và child có descriptor table riêng về mặt tiến trình.
- Các entry tương ứng giữ tham chiếu tới cùng open file description.
- `read()` ở parent có thể làm thay đổi offset mà child quan sát qua FD tương ứng, và ngược lại.
- `close()` ở một tiến trình chỉ đóng descriptor của tiến trình đó; open file description còn tồn tại khi vẫn có tham chiếu khác.

Sau `exec()`:

- Image chương trình được thay thế.
- FD không có `FD_CLOEXEC` vẫn được giữ lại.
- FD có close-on-exec được đóng tự động.

Mô hình này hỗ trợ shell pipeline và chương trình cha tạo worker, nhưng cần đóng các đầu pipe không dùng ở cả parent và child. Nếu một tiến trình giữ thừa đầu ghi pipe, đầu đọc có thể không nhận EOF dù writer thực sự đã hoàn tất.

## 11. File descriptor và C stdio FILE*

Trong C, `FILE *` là đối tượng stream của thư viện chuẩn, thường có buffer ở user space. File descriptor là số nguyên do kernel quản lý.

| Khái niệm | Ví dụ | Lớp quản lý |
| --- | --- | --- |
| File descriptor | `int fd = open(...)` | Kernel interface qua system call. |
| C stream | `FILE *fp = fopen(...)` | C standard library, thường bọc một FD trên Unix. |

Các hàm liên quan:

- `fopen()` mở stream theo giao diện stdio.
- `fread()` và `fwrite()` đọc/ghi qua buffer của stream.
- `fclose()` đóng stream và thường đóng FD nền tảng.
- `fileno(fp)` lấy FD của stream trên hệ POSIX.
- `fdopen(fd, mode)` tạo stream bọc một FD hiện có; stream nhận quyền quản lý FD đó và `fclose()` sẽ đóng nó.

Không nên đồng thời dùng stdio và system call `read()`/`write()` trên cùng open file description mà không quản lý đồng bộ và buffering. Buffer của stdio có thể khiến thứ tự đọc/ghi quan sát được khác dự kiến.

## 12. Handle trên Windows

Windows cung cấp nhiều API dùng kiểu **`HANDLE`** để tham chiếu tới đối tượng kernel. Ví dụ:

- `CreateFile()` mở tệp, thiết bị hoặc một số endpoint I/O và trả về handle.
- `ReadFile()` và `WriteFile()` thao tác với handle phù hợp.
- `CreateProcess()` có thể trả process handle và thread handle.
- `CreateEvent()` tạo event object và trả handle.
- `CreateMutex()` tạo mutex object và trả handle.
- `CloseHandle()` đóng một handle hợp lệ thuộc nhóm API quản lý bằng hàm này.

Ví dụ mở và đóng tệp:

```c
#include <windows.h>
#include <stdio.h>

int main(void)
{
    HANDLE h = CreateFileW(
        L"report.txt",
        GENERIC_READ,
        FILE_SHARE_READ,
        NULL,
        OPEN_EXISTING,
        FILE_ATTRIBUTE_NORMAL,
        NULL
    );

    if (h == INVALID_HANDLE_VALUE) {
        printf("CreateFileW failed: %lu\n", GetLastError());
        return 1;
    }

    char buffer[4096];
    DWORD bytes_read = 0;
    if (!ReadFile(h, buffer, sizeof buffer, &bytes_read, NULL)) {
        printf("ReadFile failed: %lu\n", GetLastError());
        CloseHandle(h);
        return 1;
    }

    if (!CloseHandle(h)) {
        printf("CloseHandle failed: %lu\n", GetLastError());
        return 1;
    }
    return 0;
}
```

`CreateFileW()` trả `INVALID_HANDLE_VALUE` khi thất bại, không phải `NULL`. Không phải mọi API Windows đều dùng cùng một giá trị lỗi; phải kiểm tra theo hợp đồng của API cụ thể.

## 13. Windows handle table, kernel object và access rights

Một giá trị `HANDLE` là giá trị opaque đối với ứng dụng. Nó được Windows diễn giải qua handle table của tiến trình để tìm đối tượng kernel và quyền truy cập gắn với handle.

Khi mở hoặc tạo đối tượng, ứng dụng yêu cầu các quyền phù hợp. Ví dụ, một handle tệp có thể được mở với `GENERIC_READ`, `GENERIC_WRITE` hoặc quyền cụ thể hơn. Một process handle có các quyền như query thông tin hoặc terminate process; việc có PID không tự động cấp các quyền này.

Kernel object có thể được tham chiếu bởi nhiều handle. Khi handle được đóng, tham chiếu tương ứng được giải phóng; đối tượng được hệ thống thu hồi khi không còn tham chiếu và các điều kiện vòng đời khác đã kết thúc.

`DuplicateHandle()` có thể tạo handle mới tham chiếu cùng đối tượng kernel, có thể điều chỉnh quyền theo API và quy tắc bảo mật. Một handle cũng có thể được kế thừa qua `CreateProcess()` nếu được cấu hình cho phép. Vì vậy, cần quản lý rõ handle nào được truyền cho tiến trình con.

Windows cũng có named kernel objects như named event hoặc named mutex. Tên giúp các tiến trình tìm cùng đối tượng trong namespace phù hợp; sau khi mở, mỗi tiến trình nhận handle riêng để thao tác.

## 14. So sánh POSIX file descriptor và Windows HANDLE

| Khía cạnh | POSIX/Unix file descriptor | Windows HANDLE |
| --- | --- | --- |
| Kiểu giá trị | Số nguyên không âm | Kiểu opaque do API định nghĩa |
| Phạm vi | Bảng descriptor của tiến trình | Handle table của tiến trình |
| Tài nguyên | Tệp, socket, pipe, thiết bị và nhiều đối tượng I/O | Tệp, process, thread, event, mutex, pipe và kernel objects khác |
| Tạo/mở | `open()`, `socket()`, `pipe()`... | `CreateFile()`, `CreateEvent()`, `CreateProcess()`... |
| Đóng | `close(fd)` | `CloseHandle(handle)` với loại handle tương ứng |
| Nhân bản/truyền | `dup()`, `fork()`, Unix domain socket `SCM_RIGHTS` | `DuplicateHandle()`, handle inheritance |
| Close-on-exec/inherit | `FD_CLOEXEC` | Inherit flag và danh sách handle được kế thừa khi tạo process |
| Trạng thái chia sẻ | Nhiều FD có thể chia sẻ open file description | Nhiều handle có thể tham chiếu cùng kernel object; semantics phụ thuộc object/API |

Hai hệ điều hành khác nhau về API và mô hình nội bộ, nhưng ý tưởng chung giống nhau: tiến trình giữ một giá trị handle do kernel quản lý để thao tác với tài nguyên đã mở.

## 15. Chuyển handle giữa các tiến trình

Một tiến trình có thể cần trao tài nguyên đã mở cho tiến trình khác. Truyền handle thường an toàn và hiệu quả hơn truyền tên rồi yêu cầu tiến trình nhận tự mở lại, đặc biệt khi tài nguyên không có tên hoặc namespace không giống nhau.

### POSIX: truyền FD qua Unix domain socket

Trên Linux/Unix, Unix domain socket hỗ trợ gửi descriptor qua ancillary data với `SCM_RIGHTS`. Bên nhận nhận được FD mới trong bảng descriptor của mình, tham chiếu tới cùng open file description hoặc đối tượng được truyền theo semantics của hệ thống.

Các trường hợp sử dụng:

- Process supervisor mở log/config rồi truyền FD cho worker.
- Server mở socket lắng nghe rồi chuyển socket cho worker process.
- Một tiến trình đặc quyền mở tệp, sau đó truyền FD đã mở cho tiến trình ít quyền hơn.

Truyền FD không đồng nghĩa gửi một số nguyên qua TCP. Descriptor là tham chiếu kernel cần được chuyển bằng cơ chế IPC được hệ điều hành hỗ trợ; gửi chuỗi `"3"` cho tiến trình khác không làm FD 3 của tiến trình gửi trở thành FD 3 của tiến trình nhận.

### Windows: DuplicateHandle và inheritance

Windows hỗ trợ `DuplicateHandle()` để tạo handle tham chiếu đối tượng trong tiến trình đích. Khi tạo process, ứng dụng cũng có thể cấu hình handle inheritance cho các handle được phép kế thừa.

Trước khi truyền handle, cần xác định:

- Tiến trình nhận có cần quyền nào trên đối tượng?
- Handle có được phép kế thừa hoặc duplicate không?
- Ai chịu trách nhiệm đóng handle sau khi dùng?
- Có cần giới hạn quyền để tránh cấp quá mức không?

## 16. Handle như một tham chiếu có quyền

Handle thường mang nhiều ý nghĩa hơn một identifier thuần túy. Nó tham chiếu tới đối tượng đã được mở và có thể gắn với quyền truy cập đã được kernel kiểm tra lúc mở hoặc tạo.

Ví dụ, nếu một dịch vụ mở tệp với quyền chỉ đọc và truyền FD cho worker, worker có thể đọc qua FD mà không cần có quyền phân giải lại pathname ban đầu. Đây là một dạng **capability-like reference**: sở hữu handle cho phép thao tác trong phạm vi quyền gắn với handle.

Tuy nhiên, không nên đồng nhất mọi handle với capability security hoàn chỉnh. Quyền có thể còn phụ thuộc credentials, namespace, kiểm tra bổ sung của kernel và chính sách bảo mật. Một số handle chỉ là tham chiếu tới đối tượng; một số API cho phép yêu cầu quyền rộng hơn khi mở.

### Quyền được kiểm tra khi mở

Với tệp POSIX, kernel kiểm tra quyền khi mở pathname và tạo FD. Sau đó FD đại diện cho trạng thái mở với access mode đã chọn, chẳng hạn `O_RDONLY` hoặc `O_RDWR`. Nếu tên bị đổi hoặc xóa, FD vẫn có thể dùng theo trạng thái mở.

Điều này có hệ quả bảo mật: một tiến trình có thể truyền FD cho tiến trình khác để trao quyền truy cập đã mở. Vì vậy, kiểm soát IPC và quyền truyền handle cũng quan trọng như kiểm soát quyền trên pathname.

## 17. Race condition do đóng và tái sử dụng descriptor

FD là số nguyên có thể được tái sử dụng sau khi đóng. Ví dụ:

1. Thread A đang giữ FD `7` cho socket.
2. Thread B gọi `close(7)`.
3. Một thao tác `open()` khác cấp lại số `7` cho tệp mới.
4. Thread A tiếp tục gọi `write(7, ...)` và vô tình ghi vào tệp mới thay vì socket cũ.

Đây là một dạng **stale descriptor race**. Nguyên nhân là chương trình dùng lại một số FD sau khi quyền sở hữu/lifetime đã thay đổi.

Biện pháp:

- Xác định rõ thread hoặc thành phần nào sở hữu FD.
- Đồng bộ việc đóng với mọi thao tác đang dùng FD.
- Không lưu FD lâu hơn vòng đời tài nguyên.
- Dùng cấu trúc quản lý tài nguyên có ownership rõ ràng.
- Tránh đóng FD từ thread khác khi không có giao thức đồng bộ.

Trên Linux, khi `close()` báo lỗi, descriptor thường đã được giải phóng sớm trong quá trình gọi. Không nên lặp lại `close(fd)` một cách mù quáng sau lỗi vì số FD có thể đã được cấp lại cho tài nguyên khác. Cách xử lý lỗi close cần tuân theo semantics của hệ điều hành và ứng dụng.

## 18. Resource leak và quản lý vòng đời

Mỗi handle mở thường tiêu thụ tài nguyên kernel: một descriptor table entry, tham chiếu object, socket state, pipe buffer hoặc tài nguyên liên quan. Nếu ứng dụng mở liên tục mà không đóng, nó có thể gặp:

- `EMFILE`: tiến trình vượt giới hạn số file descriptor.
- `ENFILE`: hệ thống vượt giới hạn file table toàn cục trên một số Unix.
- Cạn socket hoặc connection pool.
- Pipe không phát EOF vì còn FD đầu ghi bị giữ.
- Tệp không được giải phóng sau unlink vì còn open reference.
- Kernel object hoặc bộ nhớ không được thu hồi đúng lúc.

### Nguyên tắc quản lý

1. Đóng handle trên mọi đường thoát, kể cả lỗi.
2. Dùng RAII trong C++ hoặc wrapper có destructor để đóng tự động.
3. Trong C, gom cleanup path hoặc dùng helper để tránh bỏ sót `close()`.
4. Đặt close-on-exec cho FD không cần truyền qua exec.
5. Không nhân bản handle nếu không cần; nếu duplicate, xác định ai đóng bản nào.
6. Theo dõi số lượng FD/handle đang mở bằng công cụ hệ điều hành.

Ví dụ kiểm tra FD trên Linux:

```bash
ls -l /proc/<pid>/fd
cat /proc/<pid>/limits
ulimit -n
```

`/proc/<pid>/fd` hiển thị các descriptor của tiến trình và đích mà chúng tham chiếu, nếu quyền truy cập cho phép. `ulimit -n` cho biết giới hạn FD của shell hiện tại, không nhất thiết là giới hạn của mọi tiến trình.

## 19. openat và directory FD: thao tác tương đối với thư mục đã mở

`openat(dirfd, path, flags, ...)` cho phép phân giải đường dẫn tương đối từ một directory FD thay vì phụ thuộc current working directory. Điều này hữu ích cho chương trình quản lý cây thư mục hoặc xử lý tên do người dùng cung cấp.

Ví dụ:

```c
int dirfd = open("/srv/data", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
if (dirfd == -1) {
    /* handle error */
}

int filefd = openat(dirfd, "report.txt", O_RDONLY | O_CLOEXEC);
if (filefd == -1) {
    /* handle error */
}

close(filefd);
close(dirfd);
```

Directory FD giữ tham chiếu tới thư mục đã mở. Nếu current working directory thay đổi hoặc tên thư mục bị rename, chương trình vẫn có thể thao tác tương đối với directory FD đó.

### Giảm rủi ro path traversal và TOCTOU

Nếu chương trình kiểm tra một pathname rồi mở lại pathname sau đó, đối tượng tại đường dẫn có thể bị thay thế giữa hai thao tác. Đây là dạng **time-of-check to time-of-use (TOCTOU)**.

Các API dựa trên directory FD như `openat()` giúp neo việc phân giải vào thư mục đã mở. Trên Linux, `openat2()` cung cấp thêm resolve flags như giới hạn không đi ra ngoài directory tree hoặc không theo symlink theo các chính sách cụ thể. Cần chọn flag đúng với mục tiêu bảo mật; chỉ dùng `openat()` không tự động loại bỏ mọi path traversal.

## 20. Định danh tiến trình và pidfd

PID là identifier thuận tiện cho lệnh quản trị như `ps`, `kill` hoặc theo dõi tiến trình. Nhưng PID có thể được tái sử dụng, và kiểm tra PID rồi thao tác sau đó có thể tạo race.

Linux cung cấp pidfd để giữ một tham chiếu tới tiến trình cụ thể:

```c
int pfd = pidfd_open(pid, 0);
if (pfd == -1) {
    /* handle error */
}

/* Có thể poll pfd để biết tiến trình kết thúc. */
close(pfd);
```

Ví dụ chỉ minh họa ý tưởng; cần kiểm tra hỗ trợ kernel, quyền và lỗi cụ thể. Pidfd có thể dùng với poll/epoll để theo dõi vòng đời tiến trình và với API tương ứng để gửi tín hiệu. Khi giữ pidfd, ứng dụng có tham chiếu ổn định tới tiến trình được mở, tránh nhầm một tiến trình mới chỉ vì PID số cũ được tái sử dụng.

PID vẫn hữu ích để hiển thị và tra cứu ban đầu; pidfd cung cấp một handle có vòng đời rõ hơn cho thao tác cần an toàn trước PID reuse.

## 21. Các lỗi thường gặp khi dùng handle và descriptor

- **Dùng FD của tiến trình khác:** số FD chỉ có ý nghĩa trong bảng descriptor của tiến trình sở hữu nó; cần IPC chuyển descriptor đúng cách.
- **Quên close:** gây resource leak, giữ socket/pipe mở hoặc giữ tệp đã unlink.
- **Đóng quá sớm:** thread khác có thể đang dùng descriptor; cần đồng bộ lifetime.
- **Dùng lại FD cũ:** số FD có thể được tái sử dụng cho tài nguyên khác sau close.
- **Quên CLOEXEC:** child process có thể vô tình kế thừa socket, pipe hoặc tệp nhạy cảm.
- **Nhầm `dup()` với mở độc lập:** hai FD từ `dup()` chia sẻ open file description và file offset.
- **Nhầm inode number với tên tệp:** nhiều tên có thể trỏ cùng inode; inode number cũng có thể được tái sử dụng.
- **Nhầm PID với handle:** PID là identifier có thể tái sử dụng; pidfd hoặc process handle giữ tham chiếu ổn định hơn.
- **Nhầm C `FILE *` với FD:** stream có buffer user-space và vòng đời riêng; `fclose()` thường đóng FD nền tảng.
- **Không kiểm tra giá trị lỗi đúng API:** `open()` trả `-1`; `CreateFileW()` trả `INVALID_HANDLE_VALUE`; các API Windows khác có thể dùng `NULL` hoặc mã lỗi riêng.

## 22. Quy trình chẩn đoán sự cố handle

Khi chương trình báo lỗi I/O, cạn descriptor hoặc giữ tài nguyên không được giải phóng, có thể kiểm tra theo thứ tự:

1. Xác định process/thread sở hữu tài nguyên và namespace đang dùng.
2. Ghi nhận handle/FD được cấp từ API nào và giá trị lỗi theo hợp đồng API.
3. Xác định đối tượng nền tảng qua `fstat()`, `/proc/<pid>/fd`, công cụ hệ điều hành hoặc API tương ứng.
4. Kiểm tra handle có bị duplicate, inherit qua fork/exec hoặc truyền qua IPC không.
5. Kiểm tra `FD_CLOEXEC`, handle inheritance và quyền truy cập được cấp.
6. Tìm mọi đường code có thể đóng handle; xác minh không có thread nào dùng sau close.
7. Theo dõi số handle mở theo thời gian để tìm leak.
8. Kiểm tra giới hạn per-process và system-wide.
9. Với lỗi PID reuse, cân nhắc pidfd hoặc process handle thay vì lưu PID lâu dài.
10. Với lỗi path race, cân nhắc directory FD và API phân giải đường dẫn có ràng buộc.

Không nên chỉ tăng giới hạn FD để che resource leak. Cần tìm nơi không đóng, duplicate không cần thiết hoặc giữ tham chiếu lâu hơn dự kiến.

## 23. Bài tập tự kiểm tra

### Bài 1: Name hay handle?

Ứng dụng có chuỗi `/data/report.txt` và số nguyên `5` trả về từ `open()`. Giá trị nào là tên, giá trị nào là file descriptor?

**Lời giải:** `/data/report.txt` là pathname; `5` là file descriptor trong bảng của tiến trình hiện tại.

### Bài 2: Hai FD sau dup

Ứng dụng gọi `fd2 = dup(fd1)`, rồi đọc 10 byte qua `fd1`. Lần đọc tiếp theo qua `fd2` bắt đầu ở đâu?

**Lời giải:** Thường bắt đầu sau 10 byte vừa đọc vì hai FD chia sẻ cùng open file description và file offset.

### Bài 3: Hai lần open

Hai lần `open()` độc lập cùng pathname có nhất thiết chia sẻ file offset không?

**Lời giải:** Không. Mỗi lần mở thường tạo open file description riêng, nên offset độc lập dù có thể cùng tham chiếu một inode.

### Bài 4: fork và pipe EOF

Parent tạo pipe rồi fork child. Child đã đóng đầu ghi nhưng parent quên đóng bản đầu ghi của mình. Vì sao reader có thể không nhận EOF?

**Lời giải:** EOF chỉ xuất hiện khi mọi tham chiếu tới đầu ghi pipe đã đóng. Parent vẫn giữ đầu ghi nên kernel chưa báo EOF cho reader.

### Bài 5: PID reuse

Một dịch vụ lưu PID của worker rồi gửi tín hiệu sau một khoảng thời gian dài. Rủi ro là gì?

**Lời giải:** Worker cũ có thể đã kết thúc và PID được cấp lại cho tiến trình khác. Dùng pidfd hoặc handle tiến trình phù hợp giúp giữ tham chiếu ổn định hơn.

### Bài 6: Close-on-exec

Một server mở socket lắng nghe rồi tạo worker bằng `exec()`. Nếu socket không có `FD_CLOEXEC`, điều gì có thể xảy ra?

**Lời giải:** Worker có thể kế thừa socket ngoài ý muốn, giữ tài nguyên mở và làm thay đổi vòng đời socket. Dùng `SOCK_CLOEXEC` hoặc đặt close-on-exec nguyên tử khi tạo FD nếu worker không cần socket đó.

## Ghi nhớ

- Name được phân giải qua namespace; identifier dùng để phân biệt/tra cứu; handle là tham chiếu do hệ điều hành quản lý tới tài nguyên đã mở.
- POSIX file descriptor là số nguyên cục bộ trong bảng của tiến trình; cùng một số ở hai tiến trình không nhất thiết chỉ cùng tài nguyên.
- File descriptor table entry, open file description và đối tượng nền tảng là các lớp khác nhau.
- `dup()` và `fork()` có thể tạo nhiều FD cùng tham chiếu open file description; file offset và file status flags được chia sẻ.
- Hai lần `open()` độc lập thường có open file description và file offset riêng, dù cùng pathname/inode.
- `FD_CLOEXEC` ngăn descriptor được giữ qua `exec()`; dùng `O_CLOEXEC` hoặc biến thể tương ứng để tránh race khi tạo FD.
- Windows dùng `HANDLE` opaque, handle table và access rights; phải đóng bằng API đúng loại như `CloseHandle()`.
- PID, inode number và các identifier khác có thể được tái sử dụng; pidfd là ví dụ handle giúp tham chiếu tiến trình ổn định hơn.
- Handle có thể được duplicate hoặc truyền giữa tiến trình; truyền handle cũng là truyền khả năng truy cập nên cần giới hạn quyền.
- Quản lý ownership và lifetime rõ ràng để tránh stale handle, double close, descriptor reuse và resource leak.
