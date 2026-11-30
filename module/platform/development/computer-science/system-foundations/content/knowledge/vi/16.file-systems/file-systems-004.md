# Bộ mô tả tệp, open file description và vị trí đọc, ghi

Khi một tiến trình mở tệp, hệ điều hành trả về một số nguyên nhỏ gọi là **file descriptor (FD)**. Chương trình dùng FD đó trong các thao tác như đọc, ghi, đổi vị trí truy cập hoặc đóng tệp. Tuy nhiên, FD không trực tiếp chứa toàn bộ trạng thái của tệp. Nó là một mục trong bảng mô tả tệp của tiến trình, trỏ tới một đối tượng kernel gọi là **open file description**.

Sự phân biệt này giải thích nhiều hành vi dễ gây nhầm lẫn: hai FD có thể cùng trỏ tới một open file description và vì thế chia sẻ vị trí đọc/ghi; hai lần gọi open riêng biệt thường tạo hai open file description độc lập dù cùng mở một đường dẫn; các FD được kế thừa qua fork cũng có thể cùng chia sẻ một vị trí tệp. Nếu không hiểu quan hệ này, chương trình nhiều luồng hoặc nhiều tiến trình có thể đọc thiếu dữ liệu, ghi đè ngoài dự kiến hoặc gặp lỗi khi đóng và tái sử dụng FD.

Bài này thuộc chương **Hệ thống tệp** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ theo dõi quan hệ giữa bảng FD của tiến trình, open file description và đối tượng tệp; hiểu cách read, write, lseek, dup, fork và pread/pwrite tác động tới vị trí đọc/ghi; đồng thời nhận diện các cờ trạng thái và rủi ro khi chia sẻ FD.

## 1. File descriptor là gì?

**File descriptor** là một số nguyên không âm mà tiến trình dùng để tham chiếu tới một tài nguyên I/O do kernel quản lý. Trong Unix-like, FD thường được dùng với tệp thông thường, thư mục, pipe, socket, thiết bị và một số đối tượng kernel khác.

Ba FD chuẩn thường có sẵn khi một tiến trình bắt đầu:

| FD | Tên quy ước | Mục đích mặc định |
|---:|---|---|
| 0 | Standard input (stdin) | Đọc dữ liệu đầu vào |
| 1 | Standard output (stdout) | Ghi kết quả thông thường |
| 2 | Standard error (stderr) | Ghi thông báo lỗi |

Các hằng số tương ứng trong C là STDIN_FILENO, STDOUT_FILENO và STDERR_FILENO, được khai báo trong unistd.h trên môi trường POSIX.

Khi gọi open thành công, kernel chọn một FD còn trống trong bảng FD của tiến trình và trả số đó về. Ví dụ:

~~~c
int fd = open("notes.txt", O_RDONLY);
if (fd == -1) {
    perror("open");
}
~~~

Biến fd chỉ giữ một số nguyên. Chương trình không nên diễn giải số này như địa chỉ bộ nhớ, inode hay đường dẫn. FD chỉ có ý nghĩa trong bảng FD của tiến trình đang sở hữu nó; FD số 3 của tiến trình A có thể trỏ tới tài nguyên hoàn toàn khác FD số 3 của tiến trình B.

## 2. Ba lớp cần phân biệt

Để hiểu trạng thái I/O, hãy tách ba lớp:

1. **File descriptor table:** bảng riêng của tiến trình, ánh xạ số FD sang một tham chiếu kernel.
2. **Open file description:** trạng thái của một lần mở tài nguyên, gồm vị trí đọc/ghi hiện tại và các file status flags.
3. **Đối tượng tệp hoặc tài nguyên nền:** tệp được nhận diện trong hệ thống tệp, pipe, socket, thiết bị hoặc đối tượng I/O khác.

~~~mermaid
flowchart TB
    subgraph P1["Tiến trình A"]
        FD0["FD 0"]
        FD3["FD 3"]
        FD4["FD 4"]
    end
    subgraph P2["Tiến trình B"]
        FD5["FD 5"]
    end
    OFD1["Open file description 1<br/>offset + status flags"]
    OFD2["Open file description 2<br/>offset + status flags"]
    FILE["Đối tượng tệp / tài nguyên kernel"]
    FD0 --> OFD1
    FD3 --> OFD1
    FD5 --> OFD1
    FD4 --> OFD2
    OFD1 --> FILE
    OFD2 --> FILE
~~~

Trong sơ đồ, FD 0, FD 3 và FD 5 cùng tham chiếu một open file description. Chúng chia sẻ offset và file status flags. FD 4 trỏ tới open file description khác, nhưng đối tượng nền có thể vẫn là cùng một tệp.

Một open file description không đồng nghĩa với inode. Inode mô tả metadata và danh tính tệp trong một hệ thống tệp; open file description mô tả trạng thái của một lần mở. Nhiều lần mở cùng inode có thể tạo nhiều open file description khác nhau.

## 3. open() tạo FD và open file description

Khi tiến trình gọi open:

1. Kernel phân giải đường dẫn và kiểm tra quyền truy cập.
2. Kernel tìm hoặc tạo đối tượng biểu diễn tệp trong hệ thống tệp.
3. Kernel tạo một open file description cho lần mở này, với offset ban đầu và các file status flags.
4. Kernel cấp một FD trong bảng của tiến trình và liên kết FD đó với open file description.
5. open trả FD về cho chương trình.

Với một lần open thành công thông thường, FD mới tham chiếu một open file description mới. Ví dụ:

~~~c
int fd_a = open("report.txt", O_RDONLY);
int fd_b = open("report.txt", O_RDONLY);
~~~

Nếu cả hai lời gọi thành công, fd_a và fd_b thường là hai FD khác nhau và trỏ tới hai open file description riêng. Vì thế, chúng có vị trí đọc/ghi độc lập dù cùng mở một tệp.

Giả sử cả hai bắt đầu ở offset 0:

- read(fd_a, ...) làm offset của open file description A tăng.
- read(fd_b, ...) làm offset của open file description B tăng độc lập.

~~~mermaid
flowchart LR
    FDA["FD A"] --> OFDA["OFD A<br/>offset = 4"]
    FDB["FD B"] --> OFDB["OFD B<br/>offset = 0"]
    OFDA --> FILE["Cùng một tệp"]
    OFDB --> FILE
~~~

Hai open file description độc lập không có nghĩa dữ liệu tệp được nhân đôi. Chúng cùng tham chiếu một đối tượng tệp nền; một lần ghi qua FD A có thể làm dữ liệu mà FD B đọc được thay đổi, nhưng offset của B vẫn là trạng thái riêng.

## 4. Vị trí đọc/ghi (file offset)

Với tệp thông thường có thể định vị, **file offset** là vị trí byte mà thao tác đọc hoặc ghi tiếp theo sẽ sử dụng trong open file description. Offset thường bắt đầu ở byte 0 sau khi mở tệp, trừ khi cờ mở hoặc thao tác trước đó quy định khác.

Ví dụ, tệp có nội dung:

~~~text
COMPUTER
01234567
~~~

Nếu offset ban đầu là 0 và chương trình đọc 3 byte, nó nhận các byte đầu tiên và offset tăng lên 3. Lần đọc tiếp theo tiếp tục từ byte thứ 3.

Với thao tác đọc thành công n byte, offset thường tăng thêm n. Với thao tác ghi thành công n byte, offset cũng được cập nhật theo số byte đã ghi, trừ khi chế độ như O_APPEND làm vị trí ghi được chọn theo quy tắc append.

Không phải mọi FD đều có file offset. Pipe, FIFO và socket là luồng dữ liệu không hỗ trợ định vị tùy ý bằng lseek; gọi lseek trên chúng thường thất bại với lỗi ESPIPE. Vì vậy, cần phân biệt file offset của tệp có thể seek với trạng thái đọc/ghi của một socket hoặc pipe.

## 5. read(), write() và lseek()

### read()

read đọc tối đa số byte được yêu cầu từ FD vào bộ đệm của chương trình:

~~~c
char buffer[128];
ssize_t n = read(fd, buffer, sizeof(buffer));
if (n == -1) {
    perror("read");
} else if (n == 0) {
    /* Đã tới EOF */
} else {
    /* Có n byte dữ liệu */
}
~~~

read không bảo đảm luôn trả đủ số byte yêu cầu. Nó có thể trả ít hơn vì EOF, pipe/socket hiện có ít dữ liệu, tín hiệu hoặc đặc tính của tài nguyên. Chương trình cần kiểm tra giá trị trả về và lặp lại nếu giao thức ứng dụng yêu cầu đọc đủ một lượng dữ liệu nhất định.

Với tệp thông thường, một lần read thành công cập nhật offset của open file description dùng chung. Nếu hai FD cùng tham chiếu một open file description, thao tác đọc qua FD thứ nhất ảnh hưởng vị trí mà FD thứ hai sẽ đọc tiếp.

### write()

write ghi tối đa số byte từ bộ đệm vào tài nguyên:

~~~c
const char message[] = "hello\n";
ssize_t n = write(fd, message, sizeof(message) - 1);
if (n == -1) {
    perror("write");
} else if ((size_t)n < sizeof(message) - 1) {
    /* Ghi chưa đủ; cần xử lý phần còn lại */
}
~~~

write cũng có thể ghi ít byte hơn số yêu cầu. Chương trình cần xử lý partial write, lỗi và trường hợp bị ngắt. Với tệp thông thường, vị trí ghi gắn với offset của open file description, trừ các chế độ như O_APPEND.

### lseek()

lseek thay đổi offset của open file description:

~~~c
off_t pos = lseek(fd, 0, SEEK_SET);
if (pos == (off_t)-1) {
    perror("lseek");
}
~~~

Các mốc phổ biến:

- SEEK_SET: tính từ đầu tệp.
- SEEK_CUR: tính từ offset hiện tại.
- SEEK_END: tính từ cuối tệp.

Ví dụ lseek(fd, 5, SEEK_SET) đặt offset tới byte thứ 5 tính từ đầu tệp (byte có chỉ số 5, tức byte thứ sáu nếu đếm từ 1). lseek(fd, 0, SEEK_CUR) có thể dùng để hỏi offset hiện tại mà không thay đổi nó.

Nếu hai FD cùng trỏ tới một open file description, lseek qua FD này làm thay đổi offset mà FD kia sẽ dùng. Đây là một trong những điểm quan trọng nhất khi chia sẻ FD.

## 6. dup() và dup2(): nhiều FD cùng tham chiếu một open file description

dup tạo một FD mới tham chiếu cùng open file description với FD gốc:

~~~c
int copy_fd = dup(fd);
if (copy_fd == -1) {
    perror("dup");
}
~~~

FD mới thường là số FD nhỏ nhất còn trống trong bảng FD của tiến trình. Hai FD chia sẻ:

- File offset.
- File status flags, ví dụ O_APPEND và O_NONBLOCK.
- Trạng thái mở của cùng open file description.

Hai FD không chia sẻ descriptor flags như FD_CLOEXEC; đây là thuộc tính của từng mục FD.

dup2(oldfd, newfd) làm cho newfd tham chiếu cùng open file description với oldfd. Nếu newfd đang mở, dup2 đóng nó và thay thế trong một thao tác nguyên tử theo quy tắc của API. Nếu oldfd bằng newfd và hợp lệ, dup2 trả lại newfd mà không đóng nó.

~~~mermaid
flowchart TB
    FD1["FD 3"] --> OFD["Một open file description<br/>offset = 8"]
    FD2["FD 7 (dup)"] --> OFD
    OFD --> FILE["report.txt"]
    READ["read(FD 3, 2 byte)"] --> OFD
    OFD --> UPDATE["offset tăng từ 8 lên 10"]
    UPDATE --> BOTH["FD 3 và FD 7 cùng thấy offset = 10"]
~~~

Ví dụ, nếu offset đang là 0:

1. read(fd, buf, 2) đọc byte 0 và 1, offset thành 2.
2. read(copy_fd, buf, 2) tiếp tục đọc byte 2 và 3, offset thành 4.

Nếu hai FD có offset độc lập thì lần đọc thứ hai sẽ lại bắt đầu từ byte 0. Nhưng vì dup chia sẻ open file description, lần đọc thứ hai tiếp tục tại byte 2.

## 7. fork(): FD được kế thừa và tiếp tục chia sẻ open file description

Khi tiến trình gọi fork, tiến trình con nhận bản sao các mục FD đang mở của tiến trình cha. Các FD ở cha và con tham chiếu cùng open file description, nên chia sẻ file offset và file status flags.

~~~mermaid
flowchart TB
    subgraph PARENT["Sau fork: tiến trình cha"]
        PFD["FD 3"]
    end
    subgraph CHILD["Tiến trình con"]
        CFD["FD 3"]
    end
    OFD["Open file description<br/>offset chung"]
    FILE["Tệp nền"]
    PFD --> OFD
    CFD --> OFD
    OFD --> FILE
~~~

Ví dụ: cha mở tệp, đặt offset về 0 rồi fork. Nếu con đọc 4 byte trước, offset chung tăng lên 4. Khi cha tiếp tục đọc, nó bắt đầu từ byte 4 thay vì byte 0.

Điều này thường hữu ích khi cha và con phối hợp trên cùng một luồng tệp, nhưng có thể gây lỗi nếu cả hai giả định mình có offset riêng. Nếu cần offset độc lập, mỗi tiến trình có thể mở tệp riêng sau fork hoặc dùng pread/pwrite để chỉ định vị trí tường minh.

Lưu ý: fork sao chép bảng FD của tiến trình, nhưng các mục tương ứng vẫn tham chiếu cùng open file description. Sau fork, close FD ở tiến trình cha không tự đóng tài nguyên khi tiến trình con vẫn còn giữ tham chiếu; open file description được giải phóng khi không còn FD tham chiếu tới nó và các quy tắc vòng đời tài nguyên liên quan đã hoàn tất.

## 8. Hai lần open độc lập và dup khác nhau thế nào?

Đây là khác biệt cốt lõi:

| Thao tác | FD mới? | Open file description mới? | Chia sẻ offset? |
|---|---|---|---|
| open(path, ...) lần thứ nhất | Có | Có | Không với lần mở khác |
| open(path, ...) lần thứ hai | Có | Có | Không với lần mở thứ nhất |
| dup(fd) | Có | Không | Có |
| dup2(fd, newfd) | Có hoặc thay thế FD đích | Không | Có |
| fork() | Bảng FD được kế thừa | Không tạo OFD mới cho các FD kế thừa | Có giữa cha và con |

Hai lần open cùng đường dẫn thường tạo hai offset riêng. dup và fork tạo thêm tham chiếu tới open file description hiện có, nên dùng chung offset. Đối tượng tệp nền vẫn có thể là cùng một tệp trong cả hai trường hợp.

### Ví dụ suy luận

Giả sử tệp chứa chuỗi ABCDE và offset ban đầu của mỗi lần mở là 0:

- FD A mở bằng open thứ nhất.
- FD B được tạo bằng dup(FD A).
- FD C được tạo bằng open thứ hai.

Nếu lần lượt đọc 2 byte từ A, 2 byte từ B và 2 byte từ C:

| Thao tác | Kết quả đọc | Offset sau thao tác |
|---|---|---:|
| read(A, 2) | AB | OFD A/B = 2 |
| read(B, 2) | CD | OFD A/B = 4 |
| read(C, 2) | AB | OFD C = 2 |

A và B chia sẻ offset; C có offset riêng dù cùng mở tệp đó.

## 9. pread() và pwrite(): truy cập tại vị trí chỉ định

Trong chương trình nhiều luồng, nhiều tiến trình hoặc khi cần đọc dữ liệu ở nhiều vị trí, việc chia sẻ offset có thể gây tranh chấp. POSIX cung cấp:

- **pread(fd, buffer, count, offset):** đọc tại offset chỉ định mà không thay đổi file offset dùng chung.
- **pwrite(fd, buffer, count, offset):** ghi tại offset chỉ định mà không thay đổi file offset dùng chung theo ngữ nghĩa POSIX.

Ví dụ:

~~~c
char buffer[16];
ssize_t n = pread(fd, buffer, sizeof(buffer), 100);
if (n == -1) {
    perror("pread");
}
~~~

Lệnh trên đọc từ byte offset 100. File offset chung của open file description không bị thay đổi bởi pread. Vì vậy, một luồng có thể đọc vùng đầu tệp trong khi luồng khác đọc vùng sau mà không phải tranh nhau lseek rồi read.

~~~mermaid
flowchart LR
    OFD["Open file description<br/>offset hiện tại = 20"]
    FD["FD"]
    READ["pread(fd, ..., 100)"]
    FILE["Tệp"]
    FD --> OFD
    OFD --> FILE
    READ -->|"Đọc tại offset 100"| FILE
    READ -.->|"Không đổi offset chung"| OFD
~~~

pread/pwrite không tự giải quyết mọi race condition. Nếu nhiều luồng ghi chồng lên cùng vùng byte, dữ liệu vẫn có thể bị ghi đè. Chương trình cần phân chia vùng dữ liệu hoặc đồng bộ phù hợp. Các lời gọi này cũng không áp dụng cho mọi loại FD; chúng yêu cầu tài nguyên hỗ trợ truy cập theo vị trí và thường thất bại với ESPIPE trên pipe/socket.

## 10. Ví dụ C: quan sát offset dùng chung và độc lập

Chương trình dưới đây tạo một tệp nhỏ có nội dung ABCDE, sau đó:

1. Mở tệp một lần và đặt offset về đầu.
2. Tạo FD thứ hai bằng dup.
3. Đọc 2 byte qua FD đầu và 2 byte qua FD dup để thấy offset được chia sẻ.
4. Mở cùng đường dẫn lần thứ hai để tạo offset độc lập.
5. Dùng pread đọc ở offset 0 và xác nhận offset chung không đổi.

~~~c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

static int write_all(int fd, const char *data, size_t length) {
    while (length > 0) {
        ssize_t n = write(fd, data, length);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (n == 0) {
            errno = EIO;
            return -1;
        }
        data += n;
        length -= (size_t)n;
    }
    return 0;
}

static int read_two(int fd, char out[3]) {
    size_t used = 0;
    while (used < 2) {
        ssize_t n = read(fd, out + used, 2 - used);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (n == 0)
            break;
        used += (size_t)n;
    }
    out[used] = '\0';
    return (int)used;
}

int main(void) {
    const char *path = "fd-demo.txt";
    int fd = open(path, O_RDWR | O_CREAT | O_TRUNC, 0644);
    if (fd == -1) {
        perror("open");
        return EXIT_FAILURE;
    }

    if (write_all(fd, "ABCDE", 5) == -1) {
        perror("write");
        close(fd);
        return EXIT_FAILURE;
    }
    if (lseek(fd, 0, SEEK_SET) == (off_t)-1) {
        perror("lseek");
        close(fd);
        return EXIT_FAILURE;
    }

    int dup_fd = dup(fd);
    if (dup_fd == -1) {
        perror("dup");
        close(fd);
        return EXIT_FAILURE;
    }

    char first[3], second[3], independent[3], positioned[3];
    if (read_two(fd, first) != 2 || read_two(dup_fd, second) != 2) {
        perror("read through duplicated descriptors");
        close(dup_fd);
        close(fd);
        return EXIT_FAILURE;
    }

    int separate_fd = open(path, O_RDONLY);
    if (separate_fd == -1) {
        perror("second open");
        close(dup_fd);
        close(fd);
        return EXIT_FAILURE;
    }
    if (read_two(separate_fd, independent) != 2) {
        perror("read through independent open");
        close(separate_fd);
        close(dup_fd);
        close(fd);
        return EXIT_FAILURE;
    }

    ssize_t positioned_count = pread(fd, positioned, 2, 0);
    if (positioned_count == -1) {
        perror("pread");
        close(separate_fd);
        close(dup_fd);
        close(fd);
        return EXIT_FAILURE;
    }
    positioned[positioned_count] = '\0';

    off_t shared_offset = lseek(fd, 0, SEEK_CUR);
    if (shared_offset == (off_t)-1) {
        perror("lseek current");
        close(separate_fd);
        close(dup_fd);
        close(fd);
        return EXIT_FAILURE;
    }

    printf("read(fd):       %s\n", first);
    printf("read(dup_fd):   %s\n", second);
    printf("read(open again): %s\n", independent);
    printf("pread at 0:     %s\n", positioned);
    printf("shared offset after reads and pread: %lld\n",
           (long long)shared_offset);

    close(separate_fd);
    close(dup_fd);
    close(fd);
    return EXIT_SUCCESS;
}
~~~

Biên dịch và chạy trên Linux hoặc môi trường POSIX:

~~~bash
gcc -Wall -Wextra -std=c11 fd_demo.c -o fd_demo
./fd_demo
~~~

Kết quả dự kiến:

~~~text
read(fd):       AB
read(dup_fd):   CD
read(open again): AB
pread at 0:     AB
shared offset after reads and pread: 4
~~~

Kết quả cho thấy FD tạo bằng dup dùng chung offset với FD ban đầu. Lần open thứ hai bắt đầu ở offset 0 riêng. pread đọc lại từ offset 0 nhưng không làm thay đổi offset chung đang ở 4. Tệp fd-demo.txt được tạo trong thư mục chạy chương trình; có thể xóa sau khi thực hành.

## 11. File descriptor flags và file status flags

Không phải mọi cờ liên quan FD đều được lưu ở cùng một nơi. Cần phân biệt:

### Descriptor flags

Descriptor flags gắn với từng mục FD trong bảng của tiến trình. Ví dụ quan trọng:

- **FD_CLOEXEC:** yêu cầu đóng FD khi tiến trình thực hiện exec thành công.

Khi dùng dup thông thường, FD mới không kế thừa FD_CLOEXEC từ FD gốc. Có thể tạo bản sao với cờ close-on-exec bằng F_DUPFD_CLOEXEC hoặc dùng API phù hợp. Với open, O_CLOEXEC đặt cờ này ngay lúc tạo FD, tránh khoảng đua giữa open và fcntl trong chương trình nhiều luồng.

### File status flags

File status flags gắn với open file description và được chia sẻ giữa các FD tham chiếu cùng description. Ví dụ:

- **O_APPEND:** mỗi thao tác ghi được định vị ở cuối tệp theo ngữ nghĩa append.
- **O_NONBLOCK:** điều khiển hành vi không chặn với các loại tài nguyên hỗ trợ.
- **O_ASYNC:** yêu cầu cơ chế thông báo bất đồng bộ trong các trường hợp nền tảng hỗ trợ.

Có thể đọc hoặc thay đổi file status flags bằng fcntl với F_GETFL và F_SETFL. Các thay đổi này có thể ảnh hưởng mọi FD đang chia sẻ open file description.

| Thuộc tính | Nơi gắn | dup() có chia sẻ? | Ví dụ |
|---|---|---|---|
| File offset | Open file description | Có | Vị trí đọc/ghi |
| File status flags | Open file description | Có | O_APPEND, O_NONBLOCK |
| Descriptor flags | Mục FD trong bảng tiến trình | Không; FD mới có cờ riêng theo quy tắc dup | FD_CLOEXEC |

## 12. O_APPEND và ghi đồng thời

Nếu mở tệp với O_APPEND, mỗi lần ghi được thực hiện ở cuối tệp theo ngữ nghĩa append: vị trí cuối được xác định cho thao tác ghi thay vì dùng offset hiện tại như một vị trí tùy ý. Cờ O_APPEND là file status flag của open file description; các FD được dup hoặc kế thừa qua fork sẽ cùng thấy trạng thái này.

Ví dụ:

~~~c
int fd = open("events.log",
              O_WRONLY | O_CREAT | O_APPEND,
              0644);
if (fd == -1) {
    perror("open");
}
~~~

O_APPEND hữu ích khi nhiều lần ghi cần thêm dữ liệu vào cuối tệp. Tuy nhiên, không nên suy ra rằng một chuỗi nhiều lời gọi write luôn được ghép thành một bản ghi nguyên vẹn nếu các tiến trình khác cũng ghi xen kẽ. Nếu cần bản ghi không bị xen giữa, hãy thiết kế mỗi bản ghi thành một thao tác ghi phù hợp, dùng khóa hoặc một cơ chế ghi tập trung. Hành vi append trên hệ thống tệp mạng còn có thể khác với hệ thống tệp cục bộ; cần xem bảo đảm của nền tảng triển khai.

O_APPEND không làm cho hai open file description trở thành một. Hai lần open riêng có thể đều bật O_APPEND nhưng vẫn có offset và trạng thái mở riêng.

## 13. Chia sẻ FD giữa các luồng và các tiến trình

Trong một tiến trình đa luồng thông thường, các luồng dùng chung bảng FD của tiến trình. Vì vậy, nếu một luồng đóng FD, luồng khác có thể thấy FD đó không còn hợp lệ. Nếu FD được dup, các luồng có thể dùng các số FD khác nhau nhưng cùng thao tác trên một open file description.

Một số rủi ro:

- Hai luồng gọi read qua hai FD được dup có thể cùng tiêu thụ một luồng byte vì offset chung.
- Một luồng gọi lseek có thể làm thay đổi vị trí mà luồng khác sẽ đọc tiếp.
- Một luồng đóng FD trong khi luồng khác đang chuẩn bị dùng nó có thể tạo lỗi hoặc race với việc tái sử dụng số FD.
- Thay đổi O_NONBLOCK hoặc O_APPEND qua một FD có thể ảnh hưởng FD khác đang chia sẻ open file description.

Nếu cần các luồng đọc những vùng riêng, pread thường dễ kiểm soát hơn. Nếu cần thao tác tuần tự trên một luồng dữ liệu chung, hãy đồng bộ việc đọc/ghi và quản lý vòng đời FD bằng mutex hoặc một thành phần sở hữu I/O duy nhất.

Giữa các tiến trình, fork tạo các FD kế thừa cùng tham chiếu open file description. Các tiến trình độc lập cũng có thể chia sẻ FD qua cơ chế truyền FD như Unix domain socket với SCM_RIGHTS. Khi chia sẻ, cần quy định tiến trình nào sở hữu trách nhiệm đóng, cách phân chia vùng dữ liệu và cách đồng bộ.

## 14. close() và vòng đời file descriptor

close(fd) giải phóng mục FD trong bảng của tiến trình. Nếu đây là tham chiếu cuối cùng tới open file description và không còn thành phần kernel nào giữ tham chiếu cần thiết, trạng thái mở tương ứng có thể được giải phóng.

Một số điểm cần nhớ:

- Đóng một FD được dup không tự đóng FD còn lại; open file description tiếp tục tồn tại khi còn tham chiếu.
- Đóng FD ở tiến trình cha sau fork không làm FD trong tiến trình con biến mất.
- Sau khi close thành công, số FD có thể được tái sử dụng cho một lần open/socket/pipe khác.
- Không được tiếp tục dùng một số FD đã đóng; nếu số đó được tái sử dụng, thao tác có thể vô tình tác động tới tài nguyên khác.
- Với một số hệ thống tệp hoặc thiết bị, lỗi ghi dữ liệu có thể chỉ được báo khi close hoặc fsync; cần xử lý giá trị trả về khi yêu cầu độ bền dữ liệu.

Trong chương trình nhiều luồng, tránh mẫu một luồng đóng FD trong khi luồng khác có thể đang dùng số FD đó. Cần đồng bộ quyền sở hữu và vòng đời FD. Không nên lặp lại close một cách mù quáng sau khi nhận lỗi; cách xử lý EINTR và trạng thái FD sau close phụ thuộc nền tảng, và trên Linux FD thường đã được giải phóng dù close trả EINTR.

## 15. exec() và close-on-exec

Các hàm thuộc họ exec thay ảnh tiến trình hiện tại bằng một chương trình mới. Theo mặc định, các FD đang mở được giữ lại qua exec, trừ FD có cờ FD_CLOEXEC.

Điều này cho phép shell hoặc chương trình cha thiết lập stdin, stdout, stderr, pipe và socket cho chương trình con trước khi exec. Nhưng nếu không muốn một FD nội bộ rò rỉ sang chương trình mới, cần bật close-on-exec.

Ví dụ:

~~~c
int fd = open("secret.tmp", O_RDONLY | O_CLOEXEC);
~~~

O_CLOEXEC đặt FD_CLOEXEC khi FD được tạo. Đây là cách an toàn hơn so với gọi open rồi mới gọi fcntl để đặt cờ trong ứng dụng đa luồng, vì luồng khác có thể thực hiện fork/exec trong khoảng giữa hai thao tác.

## 16. Các lỗi thường gặp khi dùng FD

1. **Cho rằng FD là tệp:** FD chỉ là chỉ số tham chiếu tài nguyên kernel trong bảng của tiến trình.
2. **Cho rằng dup tạo offset riêng:** dup tạo FD mới nhưng chia sẻ open file description và offset.
3. **Cho rằng hai lần open chia sẻ offset:** hai lần open thành công thường tạo hai open file description độc lập.
4. **Quên fork kế thừa tham chiếu chung:** cha và con có thể làm thay đổi cùng một offset sau fork.
5. **Dùng lseek với pipe/socket:** các tài nguyên luồng thường không hỗ trợ seek và có thể trả ESPIPE.
6. **Dùng read/write như thể luôn đủ byte:** cần xử lý partial read, partial write, EOF và EINTR.
7. **Nhầm descriptor flags với status flags:** FD_CLOEXEC gắn với mục FD; O_APPEND và O_NONBLOCK gắn với open file description.
8. **Cho rằng pread làm thay đổi offset:** pread dùng offset chỉ định và không cập nhật offset chung.
9. **Đóng FD quá sớm:** luồng hoặc tiến trình khác có thể còn cần dùng FD được chia sẻ.
10. **Giả định O_APPEND làm cả chuỗi nhiều write thành một bản ghi nguyên tử:** bảo đảm phụ thuộc từng thao tác ghi và nền tảng.

## 17. Quy trình phân tích một lỗi đọc/ghi

Khi hai luồng hoặc hai tiến trình đọc/ghi sai vị trí, hãy lần lượt kiểm tra:

1. **Xác định số FD:** FD nào thuộc tiến trình nào? Có bị đóng và tái sử dụng không?
2. **Xác định cách tạo FD:** bằng open riêng, dup/dup2 hay kế thừa qua fork?
3. **Xác định open file description:** các FD có đang chia sẻ cùng một description không?
4. **Kiểm tra offset:** đọc offset bằng lseek(fd, 0, SEEK_CUR) nếu tài nguyên hỗ trợ seek.
5. **Kiểm tra status flags:** xem O_APPEND, O_NONBLOCK và các cờ khác qua F_GETFL.
6. **Kiểm tra descriptor flags:** xem FD_CLOEXEC qua F_GETFD.
7. **Kiểm tra kiểu tài nguyên:** tệp thường, pipe, socket hay thiết bị; không phải loại nào cũng có offset.
8. **Kiểm tra đồng bộ:** có lseek rồi read trong khi luồng khác cũng thao tác cùng OFD không?
9. **Cân nhắc I/O theo vị trí:** dùng pread/pwrite nếu mỗi tác vụ cần vùng byte độc lập.
10. **Kiểm tra vòng đời:** ai tạo, ai dùng và ai có trách nhiệm close FD?

## 18. Ghi nhớ

File descriptor là số nguyên trong bảng FD của tiến trình. Nó trỏ tới open file description, nơi lưu file offset và file status flags. Đối tượng tệp nền có thể được nhiều open file description cùng tham chiếu.

Hai lần open cùng tệp thường tạo hai open file description và hai offset độc lập. dup/dup2 và các FD kế thừa qua fork tham chiếu cùng open file description nên chia sẻ offset và status flags. read, write và lseek làm việc với offset chung; pread/pwrite dùng vị trí chỉ định mà không thay đổi offset chung. Descriptor flags như FD_CLOEXEC lại gắn với từng mục FD.

Khi thiết kế I/O đồng thời, hãy xác định rõ FD nào chia sẻ open file description, phân chia quyền sở hữu và vùng dữ liệu, đồng bộ thao tác có trạng thái, xử lý partial read/write và đóng FD đúng lúc. **Hiểu đúng ba lớp FD table, open file description và đối tượng tệp là nền tảng để tránh lỗi vị trí đọc/ghi trong chương trình nhiều luồng và nhiều tiến trình.**
