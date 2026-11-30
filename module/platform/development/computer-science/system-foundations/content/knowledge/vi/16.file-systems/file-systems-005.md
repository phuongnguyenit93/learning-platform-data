# Tạo, mở, đọc, ghi, đổi tên, xóa và đóng tệp

Hầu hết chương trình đều cần làm việc với dữ liệu nằm ngoài bộ nhớ RAM: đọc cấu hình, lưu kết quả, ghi log, tải tài liệu hoặc cập nhật trạng thái. Hệ điều hành cung cấp các thao tác để tạo, mở, đọc, ghi, đổi tên, xóa và đóng tệp. Những thao tác này có vẻ đơn giản, nhưng mỗi thao tác liên quan tới đường dẫn, quyền truy cập, trạng thái kernel, bộ đệm và độ bền dữ liệu.

Trên hệ thống Unix-like, chương trình thường dùng các system call như open, read, write, rename, unlink và close. Thư viện C cung cấp lớp tiện ích cao hơn như fopen, fread, fwrite và fclose. Hai lớp có liên hệ nhưng có cách quản lý bộ đệm và lỗi khác nhau.

Bài này thuộc chương **Hệ thống tệp** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ theo dõi vòng đời của một tệp, lựa chọn cờ mở phù hợp, xử lý đọc/ghi từng phần, đổi tên và xóa đúng ngữ nghĩa, phân biệt close với ghi bền vững, rồi áp dụng quy trình cập nhật tệp an toàn trong chương trình C.

## 1. Đường dẫn, thư mục và đối tượng tệp

Một **đường dẫn (path)** xác định vị trí một mục trong cây thư mục. Đường dẫn có thể là:

- **Tuyệt đối:** bắt đầu từ thư mục gốc, ví dụ /var/log/app.log.
- **Tương đối:** được diễn giải từ thư mục làm việc hiện tại, ví dụ data/report.txt.

Thư mục chứa các mục tên (directory entries) ánh xạ tên sang đối tượng tệp trong hệ thống tệp. Trên nhiều hệ thống Unix, đối tượng tệp thông thường được mô tả bằng inode hoặc cấu trúc tương đương. Inode lưu metadata như loại tệp, quyền, chủ sở hữu, kích thước, timestamp và tham chiếu tới các khối dữ liệu.

Tên tệp và đối tượng tệp là hai khái niệm khác nhau. Một đối tượng có thể có nhiều hard link (nhiều tên thư mục cùng tham chiếu inode). Đường dẫn cũng có thể đi qua symbolic link, là một mục chứa đường dẫn khác.

~~~mermaid
flowchart TD
    PATH["Đường dẫn: /home/user/report.txt"] --> DIR["Directory entry: report.txt"]
    DIR --> INODE["Inode / metadata của tệp"]
    INODE --> DATA["Các khối dữ liệu"]
    FD["File descriptor của tiến trình"] --> OFD["Open file description"]
    OFD --> INODE
~~~

Sơ đồ thể hiện quan hệ khái niệm. File descriptor là tham chiếu mà tiến trình dùng sau khi mở; directory entry là tên trong thư mục; inode đại diện cho đối tượng tệp trong hệ thống tệp.

## 2. Vòng đời cơ bản của một tệp

Một quy trình thường gặp:

1. Chọn đường dẫn và kiểm tra thư mục cha.
2. Tạo tệp mới hoặc mở tệp đã tồn tại.
3. Đọc hoặc ghi dữ liệu.
4. Nếu cần, đổi tên hoặc di chuyển mục thư mục.
5. Đóng file descriptor.
6. Khi không còn cần tên tệp, xóa directory entry bằng unlink.

~~~mermaid
flowchart LR
    CREATE["Tạo / mở"] --> ACCESS["Đọc / ghi"]
    ACCESS --> RENAME["Đổi tên nếu cần"]
    RENAME --> CLOSE["Đóng FD"]
    CLOSE --> DELETE["Xóa tên bằng unlink khi cần"]
~~~

Không phải mọi chương trình đều thực hiện đủ các bước theo thứ tự này. Ví dụ, chương trình có thể mở tệp chỉ để đọc rồi đóng; có thể xóa tên tệp trong khi vẫn giữ FD đang mở; hoặc tạo tệp tạm, ghi xong rồi rename để công bố kết quả.

## 3. Tạo và mở tệp bằng open()

Trong POSIX, open() mở một đường dẫn và trả về file descriptor (FD). Nếu thất bại, hàm trả về -1 và đặt errno để mô tả lỗi.

Ví dụ mở tệp chỉ để đọc:

~~~c
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("input.txt", O_RDONLY);
    if (fd == -1) {
        perror("open");
        return 1;
    }

    /* Đọc dữ liệu qua fd */

    if (close(fd) == -1) {
        perror("close");
        return 1;
    }
    return 0;
}
~~~

open không đọc toàn bộ tệp vào RAM. Nó tạo trạng thái mở trong kernel và trả FD để chương trình thực hiện các thao tác tiếp theo.

### Các access mode

Ba chế độ truy cập cơ bản:

| Cờ | Ý nghĩa |
|---|---|
| O_RDONLY | Chỉ đọc |
| O_WRONLY | Chỉ ghi |
| O_RDWR | Đọc và ghi |

Chỉ chọn một access mode. Không ghép O_RDONLY với O_WRONLY để tạo chế độ đọc/ghi; hãy dùng O_RDWR.

### Các cờ tạo và xử lý tệp

| Cờ | Ý nghĩa |
|---|---|
| O_CREAT | Tạo tệp nếu chưa tồn tại |
| O_EXCL | Khi đi cùng O_CREAT, thất bại nếu tên đã tồn tại |
| O_TRUNC | Cắt tệp về kích thước 0 khi mở để ghi phù hợp |
| O_APPEND | Mỗi thao tác ghi đặt vị trí ở cuối tệp theo ngữ nghĩa append |
| O_CLOEXEC | Đặt close-on-exec cho FD ngay lúc tạo |
| O_SYNC | Yêu cầu hoàn tất ghi đồng bộ theo định nghĩa nền tảng |
| O_DSYNC | Yêu cầu đồng bộ dữ liệu và metadata cần thiết để đọc lại dữ liệu đó |
| O_NONBLOCK | Chế độ không chặn với các loại tài nguyên hỗ trợ |

O_TRUNC cần được dùng thận trọng. Mở một tệp quan trọng với O_WRONLY | O_TRUNC có thể xóa toàn bộ nội dung cũ ngay khi open thành công.

## 4. Tạo tệp mới và quyền truy cập

Khi dùng O_CREAT, open nhận thêm tham số mode để chỉ định quyền ban đầu:

~~~c
int fd = open("new-file.txt",
              O_WRONLY | O_CREAT | O_EXCL,
              0644);
~~~

0644 thường tương ứng:

- Chủ sở hữu: đọc và ghi.
- Nhóm: đọc.
- Người dùng khác: đọc.

Quyền thực tế còn chịu ảnh hưởng của **umask** của tiến trình. Có thể hình dung:

\[
\text{mode thực tế}=\text{mode yêu cầu}\;\&\;\sim\text{umask}.
\]

Ví dụ mode yêu cầu là 0666 và umask là 0022 thì quyền tạo thường thành 0644. Không nên giả định mọi máy có cùng umask; có thể xem bằng lệnh umask trong shell.

Khi ghép O_CREAT với O_EXCL, kernel kiểm tra và tạo tên mới theo cách tránh race kiểu “kiểm tra chưa tồn tại rồi mới tạo”. Nếu tệp đã tồn tại, open thất bại với EEXIST. Đây là mẫu phù hợp khi chương trình cần tạo một tên mới mà không ghi đè tệp hiện hữu.

Nếu chỉ dùng O_CREAT mà không có O_EXCL, open có thể mở tệp đã tồn tại. Mode chỉ được dùng khi tạo mới, không tự thay đổi quyền của tệp đã có.

## 5. Đọc tệp bằng read()

read() nhận FD, địa chỉ bộ đệm và số byte tối đa cần đọc:

~~~c
char buffer[4096];
ssize_t n = read(fd, buffer, sizeof(buffer));

if (n == -1) {
    perror("read");
} else if (n == 0) {
    /* End of file (EOF) */
} else {
    /* Có n byte dữ liệu trong buffer */
}
~~~

Giá trị trả về:

- Số dương: số byte thực tế đã đọc.
- 0: đã tới EOF đối với tệp thông thường hoặc phía ghi của pipe/socket đã đóng theo ngữ nghĩa tương ứng.
- -1: lỗi; xem errno.

read chỉ cam kết đọc **tối đa** số byte yêu cầu. Nó có thể trả ít hơn vì gần EOF, dữ liệu pipe/socket hiện có ít, tín hiệu hoặc đặc tính của thiết bị. Chương trình cần lặp cho tới khi đủ dữ liệu, gặp EOF hoặc gặp lỗi.

### Đọc toàn bộ tệp theo từng khối

~~~c
char buffer[4096];
for (;;) {
    ssize_t n = read(fd, buffer, sizeof(buffer));
    if (n == 0) {
        break; /* EOF */
    }
    if (n < 0) {
        if (errno == EINTR) {
            continue;
        }
        perror("read");
        break;
    }

    /* Xử lý đúng n byte, không giả định buffer kết thúc bằng NUL */
}
~~~

Đoạn mã dùng errno và EINTR nên cần include errno.h. Dữ liệu đọc từ tệp có thể là văn bản hoặc nhị phân; không được dùng strlen hoặc các hàm chuỗi nếu dữ liệu không được bảo đảm kết thúc bằng byte NUL.

## 6. Ghi tệp bằng write()

write() ghi tối đa số byte được yêu cầu từ bộ đệm:

~~~c
const char message[] = "Hello, file system\n";
ssize_t n = write(fd, message, sizeof(message) - 1);
if (n == -1) {
    perror("write");
} else if ((size_t)n < sizeof(message) - 1) {
    /* Partial write: còn dữ liệu chưa ghi */
}
~~~

write có thể ghi ít byte hơn số yêu cầu. Điều này có thể xảy ra với pipe, socket, tín hiệu, giới hạn tài nguyên hoặc thiết bị. Chương trình cần lặp lại để ghi phần còn lại.

### Hàm write_all()

~~~c
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

int write_all(int fd, const void *buffer, size_t length) {
    const char *p = buffer;
    size_t done = 0;

    while (done < length) {
        ssize_t n = write(fd, p + done, length - done);
        if (n < 0) {
            if (errno == EINTR) {
                continue;
            }
            return -1;
        }
        if (n == 0) {
            errno = EIO;
            return -1;
        }
        done += (size_t)n;
    }
    return 0;
}
~~~

Hàm xử lý partial write và thử lại khi lời gọi bị ngắt bởi tín hiệu trước khi ghi được byte nào. Nếu write đã ghi một phần rồi bị ngắt, nó thường trả số byte đã ghi; vòng lặp cập nhật con trỏ và tiếp tục phần còn lại.

## 7. Vị trí đọc/ghi, lseek() và O_APPEND

Với tệp thông thường, open file description giữ **file offset** — vị trí byte của thao tác đọc hoặc ghi tiếp theo. Sau read hoặc write thành công, offset thường tăng theo số byte thực tế đã xử lý.

lseek() thay đổi offset:

~~~c
off_t position = lseek(fd, 0, SEEK_SET);
if (position == (off_t)-1) {
    perror("lseek");
}
~~~

Các mốc:

- SEEK_SET: tính từ đầu tệp.
- SEEK_CUR: tính từ vị trí hiện tại.
- SEEK_END: tính từ cuối tệp.

Nếu nhiều FD chia sẻ cùng open file description, chúng dùng chung offset. Pipe và socket không hỗ trợ seek thông thường; lseek có thể thất bại với ESPIPE.

O_APPEND yêu cầu mỗi thao tác ghi đặt vị trí ghi ở cuối tệp theo ngữ nghĩa append. Điều này hữu ích cho log, nhưng không biến một chuỗi nhiều lần write thành một bản ghi nguyên tử. Nếu nhiều tiến trình cùng ghi, cần thiết kế kích thước và số lần write, dùng khóa hoặc một writer chuyên trách khi cần tránh nội dung xen kẽ.

## 8. Đóng tệp bằng close()

close(fd) giải phóng file descriptor trong bảng FD của tiến trình. Khi không còn tham chiếu nào tới open file description, kernel có thể giải phóng trạng thái mở tương ứng.

~~~c
if (close(fd) == -1) {
    perror("close");
}
~~~

Đóng FD đúng lúc giúp tránh rò rỉ tài nguyên. Mỗi lần open thành công nên có một đường đi bảo đảm close, kể cả khi một thao tác đọc/ghi giữa chừng thất bại.

Tuy nhiên, **close không đồng nghĩa dữ liệu đã bền vững trên thiết bị lưu trữ**. Với tệp thông thường, write có thể chỉ cập nhật page cache; kernel có thể ghi dữ liệu xuống thiết bị sau đó. Nếu ứng dụng cần yêu cầu đồng bộ dữ liệu, cần xem fsync hoặc fdatasync.

Một số lỗi ghi trễ có thể chỉ được báo khi fsync hoặc close. Vì vậy, nếu dữ liệu quan trọng, không nên bỏ qua giá trị trả về của các thao tác này.

Trên Linux, khi close trả EINTR, FD thường đã được giải phóng; không lặp lại close một cách mù quáng vì số FD có thể đã được tái sử dụng. Hành vi chi tiết có khác biệt giữa các hệ Unix-like; chương trình đa nền tảng cần theo tài liệu của hệ đích.

## 9. Đổi tên hoặc di chuyển tệp bằng rename()

rename(oldpath, newpath) thay đổi tên hoặc vị trí directory entry:

~~~c
if (rename("draft.txt", "final.txt") == -1) {
    perror("rename");
}
~~~

Nếu hai đường dẫn nằm trên cùng hệ thống tệp, rename thường là thao tác nguyên tử đối với việc quan sát namespace: tiến trình khác thấy tên cũ hoặc tên mới theo trạng thái trước/sau, không thấy một giai đoạn tệp bị sao chép từng phần. Điều này rất hữu ích khi công bố một tệp đã ghi hoàn chỉnh.

Các điểm cần lưu ý:

- Nếu đích là một tệp thường đã tồn tại, rename có thể thay thế directory entry đích theo quy tắc của hệ thống.
- Nếu nguồn và đích nằm trên hai filesystem khác nhau, rename thường thất bại với EXDEV.
- Quyền trên thư mục cha và các điều kiện loại tệp có thể khiến rename thất bại.
- Rename symbolic link di chuyển mục liên kết; nó không tự đổi tên mục tiêu mà link trỏ tới.
- Rename nguyên tử về namespace không tự bảo đảm thay đổi đã được ghi bền vững sau mất điện.

Không nên dùng quy trình “xóa đích trước rồi rename nguồn” nếu cần cập nhật nguyên tử: giữa hai thao tác, tên đích có thể không tồn tại. Hãy dùng rename trực tiếp khi ngữ nghĩa thay thế là phù hợp.

## 10. Xóa tên tệp bằng unlink()

unlink(path) loại bỏ một directory entry:

~~~c
if (unlink("old-report.txt") == -1) {
    perror("unlink");
}
~~~

Với tệp thường, unlink xóa một tên tham chiếu tới inode. Nếu inode không còn hard link nào và không còn tiến trình giữ tệp mở, hệ thống tệp có thể thu hồi dữ liệu và metadata tương ứng.

Nếu một tiến trình vẫn giữ FD mở, nó có thể tiếp tục đọc/ghi qua FD đó sau khi tên tệp bị unlink. Tệp không còn truy cập được bằng tên đã xóa, nhưng đối tượng dữ liệu vẫn tồn tại cho tới khi tham chiếu mở cuối cùng được đóng và các điều kiện thu hồi khác được đáp ứng.

~~~mermaid
flowchart TD
    NAME["Directory entry: data.log"] --> INODE["Inode"]
    FD["FD đang mở"] --> OFD["Open file description"]
    OFD --> INODE
    UNLINK["unlink(data.log)"] --> REMOVE["Xóa directory entry"]
    REMOVE -.->|"FD vẫn còn mở"| INODE
    INODE --> FREE["Thu hồi khi không còn link và tham chiếu mở"]
~~~

unlink không phải công cụ xóa an toàn tuyệt đối. Trên filesystem có journal, copy-on-write, snapshot, SSD hoặc backup, dữ liệu cũ có thể còn trong các bản sao hoặc vùng vật lý khác. Muốn bảo vệ dữ liệu nhạy cảm cần thiết kế mã hóa và quản lý khóa phù hợp, không dựa vào unlink để bảo đảm ghi đè vật lý.

Để xóa thư mục rỗng, dùng rmdir(). unlink thông thường không xóa thư mục. Việc xóa cây thư mục đòi hỏi duyệt từng mục và xử lý symlink cẩn thận; không nên đi theo symlink ngoài phạm vi dự kiến.

## 11. Tạo tệp tạm và cập nhật tệp an toàn

Một lỗi phổ biến là ghi đè trực tiếp tệp cấu hình hoặc dữ liệu đang được ứng dụng khác đọc. Nếu tiến trình bị dừng giữa lúc ghi, tệp có thể chỉ còn một phần nội dung mới.

Một mẫu cập nhật thường dùng:

1. Tạo tệp tạm mới trong cùng thư mục với tệp đích.
2. Ghi toàn bộ nội dung mới vào tệp tạm.
3. Gọi fsync nếu cần yêu cầu dữ liệu tệp được đẩy tới thiết bị lưu trữ.
4. Đóng tệp tạm và kiểm tra lỗi.
5. Dùng rename để thay tên đích bằng tệp mới.
6. Nếu cần độ bền của thay đổi tên qua sự cố, fsync thư mục cha.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Tmp as Tệp tạm
    participant FS as Hệ thống tệp
    App->>FS: open temp với O_CREAT | O_EXCL
    FS-->>App: FD
    App->>Tmp: write toàn bộ nội dung mới
    App->>FS: fsync(temp FD)
    App->>FS: close(temp FD)
    App->>FS: rename(temp, target)
    FS-->>App: Tên target trỏ tới nội dung mới
    App->>FS: fsync(parent directory) nếu cần durability
~~~

Tệp tạm nên nằm trên cùng filesystem với đích để rename không gặp EXDEV. O_CREAT | O_EXCL giúp tránh vô tình mở và ghi đè một tên tạm đã tồn tại. Trong ứng dụng thực tế, dùng mkstemp hoặc API tạo tệp tạm an toàn để sinh tên duy nhất; không tự tạo tên dựa trên thời gian mà không kiểm tra race.

Rename cho tính nguyên tử của thay đổi tên trong namespace, nhưng độ bền sau sự cố là vấn đề riêng. Nếu yêu cầu chịu được crash hoặc mất điện, thứ tự fsync tệp, rename và fsync thư mục cần tuân theo tài liệu filesystem/hệ điều hành.

## 12. Thư viện C stdio: fopen(), fread(), fwrite(), fclose()

Thư viện C cung cấp API mức cao hơn POSIX FD. fopen() trả về FILE pointer thay vì số FD:

~~~c
FILE *fp = fopen("notes.txt", "r");
if (fp == NULL) {
    perror("fopen");
    return 1;
}

char buffer[256];
size_t n = fread(buffer, 1, sizeof(buffer), fp);
if (ferror(fp)) {
    perror("fread");
}

if (fclose(fp) == EOF) {
    perror("fclose");
}
~~~

Một số mode fopen thường dùng:

| Mode | Ý nghĩa |
|---|---|
| r | Mở tệp có sẵn để đọc |
| w | Mở để ghi; tạo mới hoặc cắt tệp cũ |
| a | Mở để ghi ở cuối; tạo nếu chưa có |
| r+ | Mở tệp có sẵn để đọc và ghi |
| w+ | Đọc/ghi; tạo mới hoặc cắt tệp cũ |
| a+ | Đọc và ghi; thao tác ghi ở cuối tệp |

fread và fwrite làm việc theo số phần tử, không nhất thiết theo byte nếu size lớn hơn 1. Với dữ liệu nhị phân, thường dùng size bằng 1 để nhận số byte.

### Buffering trong stdio

FILE stream thường có bộ đệm ở user space:

- **Fully buffered:** dữ liệu ghi được giữ trong buffer cho tới khi buffer đầy hoặc được flush.
- **Line buffered:** thường flush khi gặp newline trên một số stream như terminal.
- **Unbuffered:** dữ liệu được chuyển xuống lớp thấp hơn ngay theo cơ chế thư viện.

fflush(fp) đẩy dữ liệu trong buffer của thư viện C xuống lớp I/O bên dưới, nhưng không tự bảo đảm dữ liệu đã bền vững trên thiết bị. Nếu cần đồng bộ với thiết bị, cần flush stream rồi dùng fsync(fileno(fp)) khi phù hợp. fclose cũng flush và đóng stream; cần kiểm tra giá trị trả về vì lỗi có thể xuất hiện ở bước này.

Không trộn lẫn thao tác stdio và read/write trực tiếp trên cùng một tệp mà không đồng bộ đúng cách. Hai lớp có bộ đệm và trạng thái vị trí riêng; trộn chúng có thể dẫn tới thứ tự dữ liệu hoặc offset không như dự kiến.

## 13. Phân biệt close, fflush, fsync và fdatasync

| Thao tác | Tác dụng chính | Bảo đảm điều gì? |
|---|---|---|
| fflush(FILE *) | Đẩy buffer user-space của stdio xuống lớp I/O | Không bảo đảm dữ liệu đã xuống thiết bị |
| close(fd) | Đóng FD, giải phóng tham chiếu của tiến trình | Không mặc nhiên bảo đảm dữ liệu bền vững |
| fsync(fd) | Yêu cầu đồng bộ dữ liệu và metadata cần thiết của tệp | Yêu cầu kernel đẩy thay đổi xuống storage theo hợp đồng hệ thống |
| fdatasync(fd) | Đồng bộ dữ liệu và metadata cần thiết để truy xuất dữ liệu | Có thể tránh đồng bộ metadata không cần cho việc đọc lại dữ liệu |

fsync không phải cam kết tuyệt đối trước mọi lỗi phần cứng, firmware hoặc thiết bị báo sai trạng thái. Độ bền thực tế còn phụ thuộc filesystem, driver, thiết bị lưu trữ và write cache của thiết bị.

Khi tạo hoặc đổi tên tệp, fsync trên FD của tệp không nhất thiết làm directory entry bền vững. Nếu cần đảm bảo tên mới còn tồn tại sau crash, ứng dụng thường cần fsync cả thư mục cha sau rename trên hệ thống hỗ trợ.

## 14. Quyền truy cập và lỗi thường gặp

Các lỗi phổ biến khi thao tác tệp:

| errno | Tình huống thường gặp | Hướng kiểm tra |
|---|---|---|
| ENOENT | Đường dẫn hoặc thành phần thư mục không tồn tại | Kiểm tra path và working directory |
| EEXIST | Tạo với O_CREAT \| O_EXCL nhưng tên đã có | Dùng tên mới hoặc xử lý file hiện hữu |
| EACCES / EPERM | Thiếu quyền hoặc bị chính sách bảo vệ từ chối | Kiểm tra quyền file, thư mục cha và user |
| EISDIR | Thao tác ghi không phù hợp với thư mục | Kiểm tra loại đối tượng |
| ENOTDIR | Thành phần trung gian của path không phải thư mục | Kiểm tra từng thành phần path |
| ENOSPC | Hết dung lượng hoặc inode | Kiểm tra filesystem và quota |
| EDQUOT | Vượt quota người dùng/nhóm | Kiểm tra quota |
| EMFILE | Tiến trình đã dùng hết FD được phép | Kiểm tra rò rỉ FD và giới hạn |
| ENFILE | Hệ thống hết mục file mở | Kiểm tra tải và cấu hình hệ thống |
| EROFS | Filesystem chỉ đọc | Kiểm tra trạng thái mount |
| EXDEV | rename giữa hai filesystem | Dùng copy có kiểm tra rồi thay thế trong filesystem đích |
| EIO | Lỗi I/O từ tầng dưới | Kiểm tra thiết bị, kernel log và dữ liệu |

errno mô tả lỗi của lần gọi gần nhất khi hàm trả giá trị lỗi. Hãy đọc errno trước khi gọi hàm khác có thể thay đổi nó. perror giúp in thông báo dễ đọc; strerror có thể chuyển mã errno thành chuỗi.

## 15. Bảo vệ đường dẫn và tránh race condition

Không nên giả định đường dẫn đầu vào luôn đáng tin cậy. Nếu chương trình chạy với quyền cao và mở path do người dùng cung cấp, kẻ tấn công có thể thay đổi symbolic link hoặc directory entry giữa bước kiểm tra và bước open.

Một số nguyên tắc:

- Tránh mẫu kiểm tra access() rồi mới open(); trạng thái path có thể đổi giữa hai lời gọi.
- Khi cần tạo tệp mới không ghi đè, dùng O_CREAT | O_EXCL.
- Đặt O_CLOEXEC ngay khi tạo FD để tránh rò rỉ qua exec.
- Dùng thư mục riêng có quyền phù hợp cho tệp tạm.
- Với chương trình xử lý path không tin cậy, cân nhắc openat() tương đối với directory FD đã tin cậy và các cờ như O_NOFOLLOW theo nền tảng.
- Kiểm tra loại tệp bằng fstat() trên FD đã mở nếu quyết định bảo mật phụ thuộc đối tượng thực sự được mở.

O_NOFOLLOW trên Linux/POSIX thường chỉ tác động tới thành phần cuối của đường dẫn; nó không tự giải quyết mọi trường hợp symlink trong các thư mục cha. Linux có openat2 với các resolve flags mạnh hơn, nhưng đây là API đặc thù Linux và không có trên mọi hệ Unix-like.

## 16. Thực hành bằng lệnh shell

Trong một thư mục lab riêng, có thể quan sát các thao tác tương đương ở mức shell:

~~~bash
mkdir -p file-lab
cd file-lab
printf 'first line\nsecond line\n' > sample.txt
cat sample.txt
printf 'third line\n' >> sample.txt
cat sample.txt
cp sample.txt backup.txt
mv backup.txt renamed.txt
ls -l
rm renamed.txt
rm sample.txt
~~~

Ý nghĩa:

- Dấu > tạo hoặc cắt tệp trước khi ghi.
- Dấu >> mở theo kiểu append.
- cat đọc và in nội dung.
- cp tạo bản sao tệp.
- mv đổi tên hoặc di chuyển mục thư mục; khi khác filesystem, công cụ có thể phải copy rồi xóa thay vì một rename nguyên tử.
- rm xóa tên tệp bằng thao tác tương đương unlink đối với tệp thường.

Chỉ chạy lệnh xóa trong thư mục lab do bạn tạo. Không thay path ví dụ bằng thư mục dữ liệu quan trọng nếu chưa kiểm tra kỹ.

## 17. Ví dụ C tích hợp: tạo, ghi, đọc, đổi tên và xóa

Chương trình sau thực hiện toàn bộ vòng đời trong một thư mục làm việc:

1. Tạo tệp tạm bằng O_CREAT | O_EXCL để không ghi đè tệp cùng tên.
2. Ghi toàn bộ nội dung, xử lý partial write và EINTR.
3. Gọi fsync trước khi đóng tệp.
4. Mở lại và đọc dữ liệu theo từng khối.
5. Đổi tên tệp bằng rename.
6. Xóa tên mới bằng unlink.

~~~c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <unistd.h>

static int write_all(int fd, const void *buffer, size_t length) {
    const char *p = buffer;
    size_t done = 0;

    while (done < length) {
        ssize_t n = write(fd, p + done, length - done);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (n == 0) {
            errno = EIO;
            return -1;
        }
        done += (size_t)n;
    }
    return 0;
}

int main(void) {
    char temporary[128];
    char final_name[128];
    const char content[] = "File lifecycle demo\nSecond line\n";
    char buffer[64];
    int fd = -1;
    int result = EXIT_FAILURE;

    int n = snprintf(temporary, sizeof(temporary),
                     "lifecycle-%ld.tmp", (long)getpid());
    if (n < 0 || (size_t)n >= sizeof(temporary)) {
        fprintf(stderr, "temporary path is too long\n");
        return EXIT_FAILURE;
    }
    n = snprintf(final_name, sizeof(final_name),
                 "lifecycle-%ld.txt", (long)getpid());
    if (n < 0 || (size_t)n >= sizeof(final_name)) {
        fprintf(stderr, "final path is too long\n");
        return EXIT_FAILURE;
    }

    fd = open(temporary,
              O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC,
              0600);
    if (fd == -1) {
        perror("open temporary");
        return EXIT_FAILURE;
    }

    if (write_all(fd, content, sizeof(content) - 1) == -1) {
        perror("write");
        goto cleanup;
    }
    if (fsync(fd) == -1) {
        perror("fsync");
        goto cleanup;
    }
    if (close(fd) == -1) {
        fd = -1;
        perror("close after write");
        goto cleanup;
    }
    fd = -1;

    fd = open(temporary, O_RDONLY | O_CLOEXEC);
    if (fd == -1) {
        perror("open for read");
        goto cleanup;
    }

    for (;;) {
        ssize_t count = read(fd, buffer, sizeof(buffer));
        if (count == 0)
            break;
        if (count < 0) {
            if (errno == EINTR)
                continue;
            perror("read");
            goto cleanup;
        }
        if (write_all(STDOUT_FILENO, buffer, (size_t)count) == -1) {
            perror("write stdout");
            goto cleanup;
        }
    }

    if (close(fd) == -1) {
        fd = -1;
        perror("close after read");
        goto cleanup;
    }
    fd = -1;

    if (rename(temporary, final_name) == -1) {
        perror("rename");
        goto cleanup;
    }

    if (unlink(final_name) == -1) {
        perror("unlink");
        goto cleanup;
    }

    puts("rename and unlink completed");
    result = EXIT_SUCCESS;

cleanup:
    if (fd >= 0)
        (void)close(fd);
    if (result != EXIT_SUCCESS)
        (void)unlink(temporary);
    return result;
}
~~~

Biên dịch và chạy:

~~~bash
gcc -Wall -Wextra -std=c11 lifecycle.c -o lifecycle
./lifecycle
~~~

Chương trình dùng tên tạm và tên đích gắn với PID để giảm nguy cơ đụng tên trong thư mục lab. Tệp được tạo với mode 0600, tức chỉ chủ sở hữu có quyền đọc/ghi trước khi xét umask. Chương trình gọi fsync cho dữ liệu tệp; ví dụ không gọi fsync thư mục cha nên không minh họa đầy đủ bảo đảm tên tệp tồn tại sau mất điện. Sau khi chạy thành công, tên tệp đã được rename rồi unlink.

rename có thể thay thế tệp thường đã tồn tại tại final_name. Hãy chạy ví dụ trong thư mục lab riêng; nếu cần giữ một tệp đích hiện có, hãy chọn tên đích khác hoặc dùng cơ chế rename không thay thế phù hợp với hệ điều hành.

## 18. Bài lab và câu hỏi phân tích

Thực hiện trong thư mục riêng:

1. Tạo một tệp văn bản và ghi ba dòng.
2. Mở tệp chỉ đọc, đọc theo buffer 8 byte và in số byte mỗi lần read trả về.
3. Mở tệp với O_WRONLY | O_APPEND và thêm một dòng.
4. Mở lại tệp với O_WRONLY | O_TRUNC và quan sát nội dung cũ bị xóa. Chỉ thực hiện trên tệp lab.
5. Tạo một tệp mới với O_CREAT | O_EXCL; thử tạo lại cùng tên và quan sát EEXIST.
6. Đổi tên tệp rồi xóa tên bằng unlink.
7. Mở một tệp, unlink tên của nó trong khi FD còn mở, sau đó tiếp tục đọc qua FD và cuối cùng close.
8. So sánh fflush, fclose và fsync bằng cách đọc tài liệu API và xác định mỗi thao tác đảm nhiệm lớp nào.

Trả lời:

1. Vì sao read có thể trả ít byte hơn số byte yêu cầu mà không phải lỗi?
2. Vì sao phải lặp write để xử lý partial write?
3. O_CREAT khác O_EXCL như thế nào? Vì sao thường kết hợp hai cờ khi tạo tên mới?
4. Điều gì xảy ra khi mở tệp hiện hữu với O_TRUNC?
5. rename cùng filesystem khác copy rồi xóa ở điểm nào?
6. Vì sao một tệp đã unlink vẫn có thể được đọc qua FD đang mở?
7. close có bảo đảm dữ liệu đã nằm trên thiết bị lưu trữ không?
8. Khi cập nhật cấu hình quan trọng, vì sao nên ghi tệp tạm rồi rename?
9. Tại sao fsync tệp và fsync thư mục có mục đích khác nhau?
10. Vì sao không nên dùng access() rồi mới open() để kiểm tra quyền trên path không tin cậy?

## 19. Những nhầm lẫn thường gặp

1. **Cho rằng open đọc toàn bộ tệp:** open chỉ thiết lập trạng thái mở và trả FD.
2. **Cho rằng read luôn trả đủ byte:** read trả tối đa số byte yêu cầu; cần xử lý partial read và EOF.
3. **Cho rằng write luôn ghi đủ:** write có thể trả số byte nhỏ hơn yêu cầu.
4. **Cho rằng O_CREAT luôn tạo tệp mới:** nếu tên đã tồn tại, open có thể mở tệp đó trừ khi dùng O_EXCL.
5. **Cho rằng O_TRUNC chỉ xóa khi gọi write:** tệp có thể bị cắt ngay khi open thành công với cờ phù hợp.
6. **Cho rằng rename luôn copy dữ liệu:** rename cùng filesystem thường đổi directory entry; khác filesystem có thể thất bại với EXDEV.
7. **Cho rằng unlink lập tức xóa dữ liệu vật lý:** unlink xóa tên; dữ liệu được thu hồi khi không còn link và tham chiếu mở, theo cơ chế filesystem.
8. **Cho rằng close tương đương fsync:** close giải phóng FD, không mặc nhiên đồng bộ dữ liệu xuống thiết bị.
9. **Cho rằng fflush bảo đảm durability:** fflush chỉ đẩy buffer stdio xuống lớp I/O bên dưới.
10. **Cho rằng xóa tệp đồng nghĩa xóa an toàn:** journal, snapshot, copy-on-write và SSD có thể giữ bản sao dữ liệu.
11. **Cho rằng kiểm tra path trước open là đủ an toàn:** path có thể bị thay đổi giữa hai thao tác.
12. **Cho rằng mọi FD đều seek được:** pipe và socket là luồng, không hỗ trợ lseek thông thường.

## 20. Ghi nhớ

Tạo và mở tệp bằng open với access mode và cờ phù hợp; O_CREAT tạo khi chưa có, O_EXCL ngăn ghi đè tên đã tồn tại, O_TRUNC cắt nội dung cũ và O_APPEND ghi ở cuối. read và write xử lý số byte thực tế, vì vậy chương trình phải xử lý partial I/O, EINTR và EOF. close giải phóng FD nhưng không tự bảo đảm dữ liệu bền vững.

rename thay đổi directory entry và thường nguyên tử trong cùng filesystem; unlink loại bỏ tên nhưng đối tượng tệp có thể tiếp tục tồn tại khi còn FD mở hoặc hard link khác. fopen/fread/fwrite/fclose cung cấp lớp stdio có bộ đệm; fflush, close và fsync có vai trò khác nhau. Với dữ liệu quan trọng, hãy tạo tệp tạm, ghi đủ, đồng bộ khi cần rồi rename để công bố nội dung mới. **Hiểu rõ khác biệt giữa tên tệp, đối tượng tệp, FD, bộ đệm và độ bền dữ liệu giúp chương trình thao tác tệp đúng đắn và an toàn hơn.**
