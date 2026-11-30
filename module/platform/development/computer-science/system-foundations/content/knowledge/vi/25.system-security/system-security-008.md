# Tranh chấp TOCTOU và thao tác với tài nguyên không đáng tin

Một chương trình thường phải kiểm tra tài nguyên trước khi sử dụng: xác minh file có tồn tại, người dùng có quyền ghi, đường dẫn nằm trong thư mục cho phép, process còn sống, bản ghi vẫn ở trạng thái hợp lệ hoặc địa chỉ mạng thuộc danh sách tin cậy. Nguy hiểm xuất hiện khi trạng thái được kiểm tra có thể thay đổi trước lúc chương trình thật sự sử dụng tài nguyên.

Lỗi này gọi là **TOCTOU (Time Of Check To Time Of Use)**: trạng thái hoặc danh tính tài nguyên tại thời điểm kiểm tra khác với trạng thái hoặc tài nguyên tại thời điểm sử dụng. Kẻ tấn công có thể thay file bằng symbolic link, đổi directory entry, thay DNS record, giành một PID vừa được tái sử dụng hoặc cập nhật bản ghi giữa hai thao tác.

TOCTOU là một dạng race condition. Lỗi không nhất thiết cần nhiều thread trong cùng chương trình: một process khác, user khác, job nền, client mạng hoặc thành phần quản trị có thể thay đổi trạng thái dùng chung đúng vào khoảng thời gian giữa check và use.

Bài học quan trọng là **kiểm tra một tên hoặc một trạng thái rồi dùng lại tên đó không bảo đảm bạn đang sử dụng chính tài nguyên đã kiểm tra**. Thiết kế an toàn cần gắn thao tác kiểm tra với một handle hoặc một giao dịch ổn định, dùng API nguyên tử khi có thể và giới hạn khả năng thay đổi tài nguyên trong suốt thời gian xử lý.

## 1. TOCTOU là gì?

Một thao tác có thể được chia thành hai bước:

1. **Check:** xác minh điều kiện bảo mật hoặc tính hợp lệ.
2. **Use:** thực hiện hành động dựa trên kết quả kiểm tra.

Nếu trạng thái có thể bị thay đổi giữa hai bước, kết quả check có thể không còn đúng khi use xảy ra.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant R as Tài nguyên dùng chung
    participant X as Tiến trình khác
    A->>R: Check: stat(path), kiểm tra quyền
    R-->>A: File hợp lệ
    Note over A,R: Khoảng thời gian TOCTOU
    X->>R: Thay directory entry bằng symlink
    A->>R: Use: open(path) rồi ghi
    R-->>A: Mở nhầm đối tượng
~~~

Khoảng thời gian giữa check và use đôi khi chỉ vài micro giây, nhưng một tiến trình khác có thể lặp thao tác thay thế liên tục để tăng xác suất thắng race. Tốc độ nhỏ không làm lỗi biến mất.

### Ví dụ đơn giản

Một chương trình kiểm tra file có thể ghi rồi mở lại bằng đường dẫn:

~~~c
if (access(path, W_OK) == 0) {
    int fd = open(path, O_WRONLY | O_TRUNC);
    if (fd >= 0) {
        write(fd, data, size);
        close(fd);
    }
}
~~~

Giả sử tại thời điểm kiểm tra, đường dẫn trỏ đến file tạm hợp lệ. Ngay sau đó, attacker thay file đó bằng symbolic link trỏ đến một file nhạy cảm mà tiến trình có quyền ghi. Lệnh mở file phân giải đường dẫn lại và có thể mở file khác. Cờ O_TRUNC còn làm file đích bị cắt ngắn ngay khi mở thành công.

Kết quả kiểm tra quyền của đối tượng thứ nhất không bảo vệ thao tác trên đối tượng thứ hai.

### Điều kiện để có TOCTOU

- Có ít nhất hai thao tác tách rời: check và use.
- Cả hai thao tác dựa vào tên, ID hoặc trạng thái có thể thay đổi.
- Có tác nhân khác có khả năng thay đổi trạng thái trong khoảng giữa.
- Chương trình không giữ được một tham chiếu ổn định hoặc không thực hiện check và use nguyên tử.

Nếu tài nguyên không thể thay đổi trong khoảng thời gian đó, hoặc check và use nằm trong cùng một thao tác nguyên tử được hệ thống bảo đảm, race này không hình thành theo cách trên.

## 2. Vì sao kiểm tra đường dẫn rồi mở lại là nguy hiểm?

Trong filesystem, đường dẫn là một chuỗi tên được phân giải qua nhiều directory entry. Nó không phải định danh bất biến của file.

Ví dụ đường dẫn:

~~~text
/srv/app/uploads/report.txt
~~~

Kernel lần lượt tìm các thành phần thư mục rồi tìm entry cuối cùng. Một tiến trình có quyền sửa thư mục có thể đổi entry report.txt, thay một thành phần đường dẫn bằng symbolic link hoặc rename thư mục trong khi ứng dụng đang xử lý.

### Symbolic link race

Symbolic link chứa một đường dẫn khác. Khi chương trình mở symlink thông thường, kernel tiếp tục phân giải đường dẫn đích.

Một tình huống điển hình:

1. Ứng dụng gọi lstat() để xác nhận report.txt là file thường.
2. Attacker xóa hoặc đổi tên entry đó.
3. Attacker tạo symlink cùng tên trỏ đến file khác.
4. Ứng dụng gọi open("report.txt", ...).
5. Kernel phân giải symlink mới.

lstat() đã kiểm tra đúng entry ở thời điểm check, nhưng không khóa entry đó cho lần mở sau.

### Kiểm tra canonical path cũng có thể bị race

Một cách thường gặp là gọi realpath() để chuẩn hóa đường dẫn, xác nhận kết quả nằm trong thư mục cho phép rồi mở lại chuỗi đường dẫn. Nếu attacker có thể thay đổi directory entry hoặc symlink sau realpath(), lần mở sau có thể đi đến đối tượng khác.

Canonicalization giúp phát hiện một số path traversal, nhưng tự nó không giữ nguyên danh tính đối tượng. Không nên coi chuỗi đường dẫn đã chuẩn hóa là một handle bảo đảm an toàn.

### Kiểm tra quyền bằng access()

access() kiểm tra quyền theo danh tính thực (real UID/GID) trong khi thao tác mở file thông thường thường dùng effective credentials. Ngoài khác biệt về danh tính, access() và open() vẫn là hai lần phân giải/kiểm tra tách rời. Vì vậy, mẫu access() rồi open() vừa có thể kiểm tra sai ngữ cảnh quyền, vừa tạo TOCTOU.

Hãy thử trực tiếp thao tác cần làm và xử lý lỗi từ thao tác đó. Nếu cần kiểm tra thuộc tính của đối tượng đã mở, hãy dùng fstat() trên descriptor vừa nhận.

## 3. Tác động bảo mật

TOCTOU có thể ảnh hưởng nhiều thuộc tính an toàn:

| Thuộc tính | Tác động có thể xảy ra |
|---|---|
| Integrity | Ghi đè cấu hình, binary, dữ liệu hoặc file của người dùng khác. |
| Confidentiality | Đọc file nhạy cảm thay vì file được phép. |
| Availability | Cắt ngắn, xóa, thay thế hoặc khóa tài nguyên quan trọng. |
| Authorization | Vượt qua kiểm tra quyền vì đối tượng tại thời điểm use khác đối tượng đã được kiểm tra. |
| Isolation | Tác động sang thư mục, tenant, container hoặc process khác. |

Mức độ ảnh hưởng phụ thuộc quyền của tiến trình. Một service chạy với quyền cao nhưng xử lý đường dẫn do người dùng kiểm soát có thể biến lỗi race nhỏ thành ghi file tùy ý với quyền service.

## 4. Nguyên tắc thiết kế để tránh TOCTOU

Các nguyên tắc sau giúp giảm khoảng cách giữa kiểm tra và sử dụng:

1. **Ưu tiên thao tác nguyên tử:** dùng một syscall hoặc một câu lệnh có điều kiện thay cho check rồi act.
2. **Giữ handle ổn định:** mở tài nguyên trước, sau đó kiểm tra và sử dụng qua cùng descriptor/handle.
3. **Neo đường dẫn vào thư mục tin cậy:** dùng directory file descriptor và API tương đối như openat().
4. **Chặn symlink và path escape:** dùng cờ phù hợp như O_NOFOLLOW hoặc openat2() với resolve restrictions.
5. **Không dùng tên tạm dự đoán được:** tạo file tạm bằng API tạo duy nhất và quyền truy cập riêng tư.
6. **Giảm quyền ghi của attacker:** đặt thư mục staging ở chế độ riêng tư và chỉ cho đúng thành phần sửa đổi.
7. **Giữ nội dung ổn định:** nếu nội dung có thể bị sửa sau khi mở, dùng lock có giao thức, snapshot hoặc bản sao riêng để validate và process cùng một dữ liệu.
8. **Kiểm tra lại tại ranh giới tin cậy:** sau khi mở hoặc nhận handle, xác minh loại đối tượng, owner, mode, kích thước và chính sách cần thiết.
9. **Không nhầm atomicity với durability:** thao tác đổi tên nguyên tử không tự bảo đảm dữ liệu đã bền vững sau mất điện.
10. **Thiết kế lỗi có chủ đích:** khi phát hiện trạng thái thay đổi hoặc không thể giữ điều kiện, từ chối thao tác an toàn thay vì tiếp tục với kết quả check cũ.

Không có một cờ duy nhất giải quyết mọi dạng TOCTOU. Cần chọn biện pháp theo loại tài nguyên và mô hình đối thủ.

## 5. Mở file trước, kiểm tra trên descriptor sau

Một hướng tốt là mở đối tượng một lần rồi kiểm tra chính đối tượng được mở:

1. Mở file bằng API hạn chế symlink phù hợp.
2. Nhận file descriptor.
3. Gọi fstat(fd) để kiểm tra loại file; kiểm tra owner, mode và kích thước nếu policy yêu cầu.
4. Đọc/ghi qua chính fd, không mở lại đường dẫn.

fstat() truy vấn object được descriptor tham chiếu, do đó một thay đổi tên trong thư mục không khiến descriptor chuyển sang file khác.

### Ví dụ C với openat()

Đoạn sau giả định dirfd đã được mở tới thư mục gốc tin cậy, còn name chỉ là một tên entry đơn lẻ, không chứa dấu /:

~~~c
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>

int open_regular_file_at(int dirfd, const char *name) {
    int fd = openat(
        dirfd,
        name,
        O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK
    );
    if (fd == -1) {
        return -1;
    }

    struct stat st;
    if (fstat(fd, &st) == -1) {
        int saved_errno = errno;
        close(fd);
        errno = saved_errno;
        return -1;
    }

    if (!S_ISREG(st.st_mode)) {
        close(fd);
        errno = EINVAL;
        return -1;
    }

    return fd; /* Caller sở hữu fd và phải close(). */
}
~~~

Ở đây:

- openat() phân giải tên tương đối từ dirfd.
- O_NOFOLLOW từ chối symlink ở thành phần cuối cùng.
- O_CLOEXEC tránh vô tình để descriptor lọt sang chương trình mới qua execve().
- O_NONBLOCK tránh treo khi mở một số loại FIFO trong lúc chưa biết loại file; với file thường, cờ này không làm thay đổi cách đọc thông thường.
- fstat() kiểm tra chính object đã mở.

Ví dụ này giả định dirfd trỏ tới thư mục do service kiểm soát, nơi user không tin cậy không thể tạo device node hoặc thay đổi policy của thư mục; name chỉ là tên entry đơn lẻ. O_NOFOLLOW không tự chặn symlink ở các thành phần thư mục trung gian của một đường dẫn nhiều cấp. O_NONBLOCK tránh chờ vô hạn khi mở FIFO nhưng không loại bỏ mọi side effect có thể có khi mở device node. Nếu nhận đường dẫn tương đối phức tạp từ nguồn không tin cậy, cần kiểm soát từng thành phần hoặc dùng openat2() với resolve policy phù hợp.

### Vì sao không mở rồi đóng, sau đó mở lại?

Nếu chương trình làm:

1. open() file.
2. fstat() kiểm tra file.
3. close().
4. open() lại cùng path để xử lý.

thì bước 4 vẫn có thể mở đối tượng khác. Cần giữ descriptor từ lúc kiểm tra đến hết quá trình sử dụng.

### Descriptor cũng có lifetime

Giữ descriptor ổn định chỉ có ích khi ownership của descriptor được quản lý đúng. Nếu thread khác đóng descriptor trong lúc thread hiện tại đang dùng, số FD đó có thể được kernel tái sử dụng cho một socket hoặc file khác. Hãy đồng bộ quyền sở hữu descriptor và không chia sẻ một số nguyên FD trần mà thiếu hợp đồng lifetime.

## 6. Directory file descriptor và openat()

openat(dirfd, path, ...) cho phép phân giải đường dẫn tương đối từ một directory descriptor. Cách này giúp ứng dụng neo thao tác vào một thư mục đã mở, thay vì phụ thuộc vào current working directory hoặc phân giải một đường dẫn tuyệt đối từ gốc filesystem mỗi lần. Nếu path là đường dẫn tuyệt đối, dirfd bị bỏ qua; thành phần .. cũng có thể đi lên khỏi thư mục neo. Vì vậy, openat() đơn lẻ không phải sandbox cho một path tùy ý.

Ví dụ mở thư mục dữ liệu:

~~~c
int dirfd = open(
    "/srv/app/uploads",
    O_RDONLY | O_DIRECTORY | O_CLOEXEC
);
if (dirfd == -1) {
    perror("open upload directory");
    return 1;
}

int filefd = openat(
    dirfd,
    "report.txt",
    O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK
);
~~~

Directory descriptor tiếp tục tham chiếu đến directory object đã mở ngay cả khi tên đường dẫn của thư mục bị rename. Tuy nhiên, entry bên trong thư mục vẫn có thể thay đổi nếu attacker có quyền ghi vào thư mục đó. Vì vậy, cần kết hợp quyền thư mục, kiểm tra trên descriptor và thao tác nguyên tử.

### Walk từng thành phần đường dẫn

Nếu không có openat2(), có thể mở từng thành phần bằng openat() với O_DIRECTORY | O_NOFOLLOW, rồi dùng descriptor của thư mục con làm dirfd cho bước kế tiếp. Mỗi thành phần được kiểm tra và mở trước khi đi sâu hơn.

Không nên ghép chuỗi dir + "/" + untrusted_path rồi cho rằng nó bị giới hạn trong thư mục gốc. Chuỗi có .., absolute path hoặc symlink có thể làm thao tác thoát khỏi thư mục dự kiến.

## 7. openat2() và resolve restrictions trên Linux

Linux cung cấp openat2() để kiểm soát cách kernel phân giải đường dẫn. Ứng dụng truyền cấu trúc open_how, trong đó trường resolve có thể giới hạn path traversal.

Một số cờ quan trọng:

- RESOLVE_BENEATH: không cho đường dẫn thoát ra ngoài directory descriptor bằng absolute path hoặc ..; symlink không được phép dẫn ra ngoài.
- RESOLVE_IN_ROOT: xử lý directory descriptor như root tạm thời cho lần phân giải đó, với semantics gần như một root directory riêng.
- RESOLVE_NO_SYMLINKS: không đi qua symlink ở bất kỳ thành phần nào.
- RESOLVE_NO_MAGICLINKS: chặn magic link như một số entry trong /proc.
- RESOLVE_NO_XDEV: không đi qua mount point hoặc bind mount khác.

Các cờ có thể kết hợp theo chính sách. Không nên bật RESOLVE_NO_XDEV nếu ứng dụng hợp lệ cần đi qua mount con; không nên dùng RESOLVE_IN_ROOT và RESOLVE_BENEATH như hai cách đồng nghĩa.

### Ví dụ khái niệm với openat2()

~~~c
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/openat2.h>
#include <sys/syscall.h>
#include <unistd.h>

int open_beneath(int dirfd, const char *relative_path) {
    struct open_how how = {
        .flags = O_RDONLY | O_CLOEXEC | O_NONBLOCK,
        .resolve = RESOLVE_BENEATH |
                   RESOLVE_NO_SYMLINKS |
                   RESOLVE_NO_MAGICLINKS
    };

    return syscall(
        SYS_openat2,
        dirfd,
        relative_path,
        &how,
        sizeof(how)
    );
}
~~~

openat2() được hỗ trợ từ Linux 5.6. Chương trình cần xử lý trường hợp kernel không hỗ trợ syscall, header hoặc cờ cần dùng không có, hay filesystem/runtime có giới hạn. Không nên tự động fallback sang một cách phân giải yếu hơn mà không đánh giá lại chính sách bảo mật.

## 8. O_NOFOLLOW, O_EXCL và giới hạn của chúng

Các cờ mở file giúp giảm một số race nhưng mỗi cờ có phạm vi riêng.

| Cờ | Tác dụng | Giới hạn |
|---|---|---|
| O_NOFOLLOW | Không theo symbolic link ở thành phần cuối của path. | Không chặn symlink ở các thành phần trước đó. |
| O_CREAT + O_EXCL | Tạo mới nếu tên chưa tồn tại; thất bại nếu entry đã có. | Cần thư mục cha an toàn; semantics có khác biệt trên một số filesystem/network FS. |
| O_CLOEXEC | Đặt close-on-exec ngay khi tạo FD. | Ngăn kế thừa qua exec, không ngăn process khác thay đổi file. |
| O_DIRECTORY | Yêu cầu đối tượng mở là directory. | Không tự bảo vệ các thành phần đường dẫn trước đó. |
| O_PATH | Lấy descriptor tham chiếu path object trên Linux mà không mở nội dung thông thường. | Không thay thế mọi quyền truy cập; các thao tác tiếp theo có giới hạn riêng. |

### O_NOFOLLOW không chặn hard link

Hard link là một directory entry khác cùng tham chiếu một inode; nó không phải symbolic link. O_NOFOLLOW không ngăn mở hard link. Nếu ứng dụng không muốn chấp nhận file do user khác sở hữu, cần kiểm tra st_uid, mode, loại file, filesystem hoặc dùng một thư mục riêng tư với quyền phù hợp.

Linux có một số cơ chế như fs.protected_hardlinks để hạn chế hard link tới file mà người tạo không sở hữu hoặc không có quyền phù hợp, nhưng không nên dựa duy nhất vào một thiết lập hệ thống này.

### O_CREAT + O_EXCL để tạo mới

Nếu cần một tên file mới và không muốn ghi đè entry hiện có, dùng thao tác tạo độc quyền:

~~~c
int fd = openat(
    dirfd,
    "upload-unique.bin",
    O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW,
    0600
);
~~~

Nếu entry đã tồn tại, thao tác thất bại thay vì mở đối tượng do người khác đặt sẵn. Tên cần được tạo trong thư mục mà attacker không thể thay directory entry tùy ý.

## 9. File tạm và thao tác ghi an toàn

File tạm thường được dùng khi nhận upload, tạo báo cáo hoặc cập nhật cấu hình. Tạo tên dễ đoán rồi kiểm tra trước khi mở là mẫu nguy hiểm.

### Không dùng tên tạm dễ đoán

Tránh các mẫu:

- /tmp/report.tmp
- /tmp/report-<pid>.tmp
- Tên dựa trên timestamp ngắn hoặc counter dễ đoán.
- tmpnam() hoặc tự tạo tên rồi gọi open().

Attacker có thể tạo trước symlink hoặc file cùng tên để chuyển hướng thao tác.

### Dùng API tạo file tạm an toàn

Trên POSIX, mkstemp() tạo file duy nhất bằng cách thay mẫu XXXXXX và mở file với chế độ độc quyền phù hợp. Trên Linux, O_TMPFILE có thể tạo file tạm không có tên trong directory entry nếu filesystem hỗ trợ.

Ví dụ Python:

~~~python
import tempfile
from pathlib import Path

upload_dir = Path("/srv/app/private-uploads")

with tempfile.NamedTemporaryFile(
    mode="wb",
    dir=upload_dir,
    prefix="upload-",
    delete=True,
) as temporary:
    temporary.write(b"validated payload")
    temporary.flush()
    temporary.seek(0)
    data = temporary.read()
~~~

Thư mục đích phải có quyền truy cập phù hợp, tốt nhất chỉ service sở hữu có thể ghi. Không đặt file tạm trong thư mục chia sẻ mà attacker có thể đổi entry tùy ý nếu ứng dụng còn thao tác với path sau đó.

### Quy trình cập nhật file an toàn

Khi cần thay nội dung file cấu hình:

1. Mở thư mục cha tin cậy bằng directory descriptor.
2. Tạo file tạm mới với tên duy nhất trong cùng filesystem và quyền tối thiểu.
3. Ghi toàn bộ nội dung vào descriptor.
4. Kiểm tra nội dung trước khi công bố.
5. fsync() file nếu cần durability.
6. Dùng renameat() hoặc thao tác replace phù hợp để công bố tên mới một cách nguyên tử. Nếu không được phép ghi đè tên đã tồn tại, dùng cơ chế no-replace như renameat2() với RENAME_NOREPLACE trên Linux hoặc một quy trình tạo độc quyền tương ứng.
7. fsync() thư mục cha nếu cần bảo đảm thay đổi tên được lưu bền vững.

Rename nguyên tử giúp reader mở tên đích thấy phiên bản cũ hoặc phiên bản mới, thay vì file bị ghi dở giữa chừng, khi nguồn và đích nằm trên cùng filesystem và thao tác được filesystem hỗ trợ. Nó không tự bảo đảm dữ liệu đã được lưu bền vững nếu mất điện; đó là lý do cần đồng bộ file và thư mục theo yêu cầu durability. Thư mục cha phải được bảo vệ khỏi việc attacker thay entry; nếu không, một thao tác publish sau cùng vẫn có thể nhắm tới tên không còn đúng như dự kiến.

### Atomicity không khóa nội dung sau khi mở

Một reader đã mở file cũ trước rename có thể tiếp tục đọc inode cũ. Một reader mở tên sau rename sẽ thấy phiên bản mới. Đây là hành vi hữu ích, nhưng nếu một writer khác còn giữ descriptor cũ và tiếp tục ghi, nội dung inode cũ vẫn có thể thay đổi. Rename chỉ thay đổi directory entry, không biến inode thành immutable.

## 10. Validate nội dung và sử dụng cùng một snapshot

Giữ cùng file descriptor bảo vệ danh tính object nhưng không tự đóng băng nội dung. Một process khác có thể ghi, truncate hoặc thay đổi vùng dữ liệu của cùng file qua descriptor khác.

Ví dụ:

1. Service mở file upload và kiểm tra magic bytes.
2. Service quay lại sau đó để parse file.
3. Một writer khác sửa nội dung file giữa hai lần đọc.
4. Parser xử lý nội dung chưa được kiểm tra.

Đây là race trên nội dung dù descriptor vẫn trỏ tới cùng inode.

### Các cách giữ snapshot ổn định

- Chuyển file hoàn tất vào vùng staging riêng tư mà attacker không thể sửa, rồi chỉ xử lý bản đã bàn giao.
- Nếu phải copy từ nguồn có thể bị sửa, cần khóa hoặc giao thức bàn giao bảo đảm writer không tiếp tục thay đổi nguồn trong lúc copy; nếu không, bản sao có thể chứa dữ liệu pha trộn từ nhiều thời điểm.
- Trong lúc copy, giới hạn kích thước và xác thực định dạng; sau copy chỉ xử lý bản staging đã được cố định.
- Dùng file immutable hoặc snapshot mechanism do filesystem/storage cung cấp khi phù hợp.
- Dùng memfd_create() và file seals trên Linux cho một số workflow cần buffer/file-like object không bị thay đổi sau khi seal.
- Dùng lock hoặc protocol phối hợp nếu tất cả writer đều đáng tin và bắt buộc tuân theo cùng giao thức.

File lock thông thường trên Unix thường là advisory. Một writer không tuân thủ lock vẫn có thể sửa file. Vì vậy, lock không phải biện pháp chống attacker có quyền ghi trực tiếp nếu attacker không tham gia giao thức.

### Hash có giải quyết được không?

Hash giúp xác định nội dung tại thời điểm tính hash, nhưng nếu ứng dụng tính hash rồi đọc lại từ nguồn có thể thay đổi, TOCTOU vẫn còn. Hãy hash bản sao đã giữ ổn định rồi parse chính bản sao đó; hoặc dùng một storage protocol bảo đảm version/content-addressed object bất biến.

## 11. Path traversal và archive extraction

Path traversal xảy ra khi dữ liệu đầu vào chứa thành phần đường dẫn làm ứng dụng truy cập ra ngoài thư mục dự kiến. Các chuỗi như ../secret.txt, absolute path hoặc dấu phân cách theo nền tảng có thể vượt qua kiểm tra đơn giản.

TOCTOU có thể kết hợp với path traversal:

- Ứng dụng chuẩn hóa tên archive entry.
- Attacker thay symlink trong thư mục đích.
- Ứng dụng mở đường dẫn đã kiểm tra bằng path string.

### Rủi ro khi giải nén archive

Archive không đáng tin có thể chứa:

- Tên file tuyệt đối.
- Thành phần ..
- Symbolic link trỏ ra ngoài thư mục giải nén.
- Hard link tới file khác.
- Device node hoặc loại entry không được phép.
- Rất nhiều file nhỏ hoặc file nén có tỉ lệ giải nén cực lớn.
- Tên trùng nhau, khác nhau chỉ bởi chữ hoa/thường hoặc Unicode normalization.

### Quy trình giải nén an toàn

1. Tạo thư mục staging riêng tư với quyền chỉ service truy cập.
2. Chuẩn hóa và kiểm tra từng entry theo quy tắc của nền tảng.
3. Từ chối absolute path, .., drive prefix, UNC path và tên không hợp lệ.
4. Chỉ cho phép loại entry cần thiết, thường là regular file và directory.
5. Từ chối symlink, hard link và device entry nếu không có nhu cầu đã được đánh giá.
6. Tạo file mới bằng API độc quyền tương đối với directory descriptor.
7. Áp dụng giới hạn số entry, tổng kích thước sau giải nén, kích thước từng file và độ sâu thư mục.
8. Chỉ công bố kết quả sau khi toàn bộ nội dung được kiểm tra thành công.

Không nên chỉ ghép destination + entry_name rồi kiểm tra prefix chuỗi. Prefix string không mô tả chính xác ranh giới path trên mọi nền tảng và không chống được symlink race.

## 12. TOCTOU ngoài filesystem

Nguyên tắc check-use áp dụng cho mọi tài nguyên có trạng thái thay đổi được.

### PID reuse

Một chương trình có thể đọc /proc/<pid>/status, xác minh process có tên mong đợi rồi gọi kill(pid, signal). Nếu process kết thúc và PID được tái sử dụng giữa hai thao tác, signal có thể gửi tới process khác.

Trên Linux, pidfd_open() tạo file descriptor tham chiếu tới một process cụ thể; pidfd_send_signal() gửi signal qua descriptor đó. Sau khi pidfd đã được lấy, nó tiếp tục tham chiếu cùng process dù PID số nguyên có thể được tái sử dụng. Tuy nhiên, nếu ứng dụng kiểm tra một PID rồi mới gọi pidfd_open(), race tái sử dụng PID vẫn có thể xảy ra trước lúc lấy handle. Khi tạo process mới, ưu tiên nhận pidfd ngay lúc tạo bằng cơ chế như clone3() với CLONE_PIDFD hoặc lấy pidfd từ supervisor đáng tin cậy. Cần kiểm tra phiên bản kernel và xử lý lỗi khi API không có.

### DNS rebinding và địa chỉ mạng

Một service kiểm tra hostname resolve thành IP thuộc danh sách cho phép, rồi gọi HTTP client bằng hostname đó. Nếu client resolve DNS lần nữa khi kết nối, kết quả có thể khác. Attacker có thể thay đổi DNS response giữa check và connect.

Biện pháp:

- Resolve và kiểm tra tất cả địa chỉ theo policy.
- Kết nối tới địa chỉ đã kiểm tra thay vì để client resolve lại tùy ý; vẫn giữ hostname gốc cho TLS SNI, chứng thư và HTTP Host header.
- Sau khi kết nối, kiểm tra peer address bằng API socket phù hợp trước khi gửi dữ liệu nhạy cảm.
- Giữ TLS hostname verification theo hostname dự kiến; không tắt xác thực chứng thư chỉ vì đã kiểm tra IP.
- Kiểm tra lại đích sau mỗi HTTP redirect.
- Áp dụng egress firewall/network policy để giới hạn địa chỉ mà service có thể kết nối.

Một hostname có thể trả nhiều địa chỉ IPv4/IPv6. Chính sách phải xử lý tất cả kết quả, tránh chỉ kiểm tra một địa chỉ rồi client chọn địa chỉ khác.

### Database check-then-update

Một ứng dụng đọc bản ghi thấy status = pending, sau đó ở câu lệnh riêng mới cập nhật thành approved. Một worker khác có thể thay đổi trạng thái giữa hai thao tác.

Thay vì:

~~~sql
SELECT status FROM jobs WHERE id = 42;
-- Ứng dụng kiểm tra status ở đây.
UPDATE jobs SET status = 'approved' WHERE id = 42;
~~~

hãy gắn điều kiện vào chính thao tác cập nhật:

~~~sql
UPDATE jobs
SET status = 'approved',
    version = version + 1
WHERE id = 42
  AND status = 'pending'
  AND version = 7;
~~~

Sau đó kiểm tra số hàng được cập nhật. Nếu không có hàng nào, trạng thái đã thay đổi hoặc điều kiện không còn đúng. Với nhiều thao tác phụ thuộc, dùng transaction và mức isolation/locking phù hợp; vẫn cần hiểu giới hạn của transaction khi có external side effect.

### Kiểm tra quyền rồi dùng object

Một service kiểm tra user có quyền truy cập object ID, rồi thực hiện thao tác sau khi object được chuyển tenant hoặc đổi owner. Có thể giải quyết bằng transaction, row-level locking, version check hoặc đưa authorization predicate vào câu lệnh thao tác cuối cùng.

Đừng chỉ xác thực một ID rồi dùng lại trong một context có thể thay đổi quyền sở hữu.

## 13. Atomic operation, lock và transaction

Một cách xử lý tốt là chuyển điều kiện và hành động thành một thao tác nguyên tử hoặc một transaction có ranh giới rõ ràng.

### Atomic create

Tạo file mới bằng O_CREAT | O_EXCL thay vì kiểm tra exists() rồi mới tạo. Tạo thư mục bằng mkdir() thay vì kiểm tra trước xem thư mục có tồn tại. Nếu thao tác trả EEXIST, xử lý trạng thái xung đột.

### Compare-and-swap

Trong bộ nhớ chia sẻ, atomic compare-and-swap thay đổi giá trị chỉ khi nó vẫn bằng giá trị kỳ vọng. Đây là cách kết hợp check và update ở một primitive nguyên tử. Tuy nhiên, phải xem xét ABA problem: giá trị có thể đổi A → B → A khiến phép so sánh thấy A nhưng không biết trạng thái đã thay đổi. Version counter hoặc tagged pointer có thể giúp phát hiện.

### Mutex và lock

Lock có thể bảo vệ một vùng critical section nếu mọi actor có khả năng sửa trạng thái đều tuân thủ cùng giao thức. Lock trong process không bảo vệ được file hoặc database nếu process khác không dùng lock đó.

Với filesystem, advisory lock chỉ hữu ích khi tất cả writer hợp tác. Với database, transaction và row lock do database quản lý thường phù hợp hơn cho cập nhật đồng thời bản ghi.

### Transaction và external side effect

Transaction có thể làm nhiều thao tác database thành một đơn vị commit/rollback. Nhưng nếu transaction gọi email, HTTP API hoặc ghi file bên ngoài, các side effect đó không tự rollback theo database. Cần idempotency key, outbox pattern, saga hoặc quy trình bù trừ phù hợp.

## 14. Tài nguyên không đáng tin trong upload và xử lý file

File upload là một ranh giới tin cậy quan trọng. Tên file, phần mở rộng, MIME type và metadata do client gửi đều có thể giả mạo.

### Không tin tên file từ client

Không dùng tên do client cung cấp làm path trực tiếp trên filesystem. Tạo ID ngẫu nhiên hoặc định danh do server cấp, lưu tên gốc như metadata đã được encode/escape. Tên hiển thị không nên điều khiển vị trí lưu file.

### Kiểm tra nhiều lớp

- Giới hạn kích thước request và kích thước file sau giải nén.
- Kiểm tra nội dung thực tế bằng parser phù hợp, không chỉ dựa vào extension.
- Đưa file vào thư mục staging không thể được thực thi hoặc phục vụ công khai.
- Quét malware nếu mô hình triển khai yêu cầu.
- Chuyển dữ liệu đã xác thực sang vùng lưu trữ chính bằng thao tác publish có kiểm soát.
- Không để file đang upload bị worker khác xử lý trước khi hoàn tất.

### Trạng thái upload

Một workflow có thể dùng trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Receiving
    Receiving --> Staged: upload complete
    Staged --> Validating: parser / scanner
    Validating --> Accepted: checks pass
    Validating --> Rejected: checks fail
    Accepted --> Published: atomic publish
    Rejected --> Quarantined
    Published --> [*]
    Quarantined --> [*]
~~~

Worker chỉ xử lý file ở trạng thái Accepted, và chỉ sau khi nội dung đã được cố định trong staging. Trạng thái phải được cập nhật bằng thao tác nguyên tử hoặc transaction để hai worker không cùng nhận một job ngoài ý muốn.

## 15. Windows và các tài nguyên dựa trên handle

Windows cũng có các race khi kiểm tra path rồi mở lại. File path có thể chứa reparse point như symbolic link, junction hoặc mount point.

### Handle-based workflow

Thay vì xác minh chuỗi path rồi mở lại, hãy mở handle với flags và sharing mode phù hợp, sau đó truy vấn thông tin qua handle như file ID, loại file và thuộc tính. API như GetFileInformationByHandle() và GetFinalPathNameByHandle() có thể hỗ trợ kiểm tra object đang được tham chiếu.

FILE_FLAG_OPEN_REPARSE_POINT cho phép mở reparse point cuối cùng thay vì tự động theo nó trong một số tình huống. Nó không tự giải quyết mọi reparse point ở các thành phần trước đó; cần kiểm soát cả quá trình phân giải.

### Share modes

CreateFile() nhận các cờ share read/write/delete. Việc không cho phép chia sẻ một số quyền có thể ngăn process khác mở file để sửa hoặc xóa trong thời gian handle còn mở, tùy cách các handle khác được tạo. Đây là một phần của concurrency policy, không phải thay thế kiểm tra danh tính và quyền.

### Thay thế file

Các API như ReplaceFile() hoặc MoveFileEx() hỗ trợ một số workflow thay file, nhưng cần hiểu semantics, filesystem và yêu cầu durability cụ thể. Không nên giả định mọi thao tác rename/replace trên mọi nền tảng có cùng bảo đảm.

## 16. Kiểm thử và tái hiện TOCTOU

TOCTOU thường khó tái hiện vì race phụ thuộc timing. Một test chỉ chạy một lần có thể không phát hiện lỗi.

### Kiểm thử có phối hợp

Tạo hai tiến trình:

- Process A thực hiện check, rồi chờ một barrier trước khi use.
- Process B thay đổi directory entry hoặc trạng thái tài nguyên sau barrier.
- Process A tiếp tục use.

Barrier giúp tái hiện chính xác khoảng check-use mà không phải dựa vào timing ngẫu nhiên.

### Stress test

Sau test có phối hợp, lặp lại thao tác dưới tải đồng thời:

- Thay symlink và rename file liên tục trong thư mục thử nghiệm.
- Tạo/xóa entry cạnh tranh với worker xử lý upload.
- Chạy nhiều worker cùng cập nhật một bản ghi versioned.
- Thay đổi DNS response trong môi trường mô phỏng được kiểm soát.

Chỉ thực hiện thử nghiệm trong thư mục và môi trường kiểm thử. Không dùng file hệ thống thật hoặc dữ liệu production để tạo race.

### Điều cần xác minh

- Không có file ngoài thư mục gốc bị đọc/ghi.
- Không có symlink hoặc reparse point thoát khỏi vùng cho phép.
- File được xử lý là cùng object hoặc cùng snapshot đã được kiểm tra.
- Tạo file độc quyền không ghi đè entry hiện có.
- Chỉ một worker chuyển trạng thái job thành công khi điều kiện yêu cầu single owner.
- Lỗi và cancellation không để lại file staging hoặc lock ngoài dự kiến.
- Log có đủ thông tin để biết thao tác nào bị từ chối và vì sao.

## 17. Quan sát và xử lý sự cố

Khi nghi có TOCTOU, hãy tìm chuỗi thao tác thay vì chỉ xem một lỗi đơn lẻ.

### Dấu hiệu đáng chú ý

- File đích hoặc inode thay đổi giữa log check và log use.
- Service có quyền cao ghi vào thư mục mà user không tin cậy có thể sửa.
- Có symlink, hard link hoặc reparse point bất ngờ.
- Một process khác có thể rename hoặc unlink file trong lúc xử lý.
- Một hostname resolve ra địa chỉ khác giữa validation và connection.
- Cập nhật database không có điều kiện version/state ở câu lệnh cuối.
- Worker xử lý cùng một job hoặc file nhiều lần.

### Logging có ích

Ghi lại:

- Request/job ID và actor thực hiện.
- Directory hoặc object ID đã mở.
- File type, owner, device/inode hoặc file ID nếu phù hợp.
- Version của bản ghi và kết quả compare-and-swap.
- Peer address thực tế sau khi kết nối.
- Kết quả thao tác nguyên tử và lỗi hệ thống.

Không log nội dung bí mật, token, dữ liệu cá nhân hoặc đường dẫn có thể chứa thông tin nhạy cảm nếu không cần thiết. Log cần hỗ trợ điều tra nhưng không tạo thêm kênh rò rỉ.

## 18. Các cách làm sai thường gặp

- **stat() rồi open() cùng path:** entry có thể bị thay giữa hai lần phân giải.
- **access() rồi fopen():** vừa có khác biệt real/effective credentials, vừa có race check-use.
- **realpath() rồi mở lại chuỗi:** chuẩn hóa tên không giữ ổn định object.
- **Chỉ dùng O_NOFOLLOW:** cờ này chủ yếu bảo vệ thành phần cuối, không tự chặn symlink ở mọi thành phần hoặc hard link.
- **Kiểm tra prefix chuỗi:** không đủ để chống path traversal, separator khác nền tảng và symlink.
- **Dùng file name tạm dễ đoán:** attacker có thể tạo entry trước.
- **Mở file, kiểm tra, đóng rồi mở lại:** lần mở thứ hai có thể trỏ tới object khác.
- **Hash file rồi đọc lại path:** nội dung có thể đổi sau khi hash.
- **Dùng advisory lock như rào chắn trước attacker:** actor không hợp tác có thể bỏ qua lock.
- **Tin DNS chỉ resolve một lần:** HTTP client có thể resolve lại hoặc redirect tới host khác.
- **Kiểm tra PID rồi signal PID:** PID có thể được tái sử dụng.
- **Dùng transaction cho DB rồi giả định email/file cũng rollback:** external side effect nằm ngoài transaction.

## 19. Quy trình xử lý tài nguyên không đáng tin

Một quy trình tổng quát:

1. **Xác định nguồn đầu vào:** ai kiểm soát path, hostname, ID, file, archive hoặc metadata?
2. **Xác định quyền của tiến trình:** nếu bị khai thác, process có thể đọc/ghi tài nguyên nào?
3. **Mở hoặc nhận handle an toàn:** dùng directory FD, file handle, socket hoặc transaction có lifetime rõ.
4. **Giới hạn phạm vi:** chặn path escape, symlink, reparse point, mount crossing hoặc địa chỉ mạng không cho phép.
5. **Kiểm tra object thực tế:** dùng fstat(), file ID, getpeername() hoặc điều kiện transaction trên chính đối tượng đang giữ.
6. **Giữ ổn định trạng thái:** snapshot, staging riêng, lock có giao thức hoặc version check.
7. **Thực hiện use qua cùng handle/transaction:** tránh quay lại phân giải tên không tin cậy.
8. **Công bố kết quả nguyên tử:** dùng rename, exclusive create, conditional update hoặc commit.
9. **Cleanup:** đóng handle, xóa staging, rollback transaction và giải phóng lock theo đúng owner.
10. **Ghi log và kiểm thử:** quan sát kết quả dưới concurrency và các nhánh lỗi.

## 20. Checklist rà soát bảo mật

- [ ] Không dùng mẫu check-then-open trên cùng path không tin cậy.
- [ ] Tài nguyên được mở trước khi kiểm tra thuộc tính nhạy cảm.
- [ ] Kiểm tra metadata qua descriptor/handle đang sử dụng.
- [ ] Directory gốc được mở và giữ bằng directory FD/handle tin cậy.
- [ ] Path traversal, absolute path và thành phần .. được xử lý theo policy.
- [ ] Symlink, magic link, hard link và mount crossing được xem xét riêng.
- [ ] File tạm được tạo bằng API an toàn trong thư mục riêng tư.
- [ ] Tạo mới dùng thao tác độc quyền thay cho exists-then-create.
- [ ] Nội dung được validate và process từ cùng snapshot.
- [ ] Mọi descriptor/handle có owner và lifetime rõ ràng.
- [ ] Database update dùng transaction, version hoặc điều kiện nguyên tử.
- [ ] PID và network peer được xác minh bằng tham chiếu ổn định.
- [ ] Redirect và DNS resolution được kiểm tra theo từng đích thực tế.
- [ ] Advisory lock không bị coi là rào chắn với actor không hợp tác.
- [ ] Rename/replace được đánh giá riêng về atomicity và durability.
- [ ] Có test đồng thời, test barrier và stress test trong môi trường riêng.
- [ ] Logging đủ phục vụ điều tra nhưng không làm lộ bí mật.

## 21. Câu hỏi tự kiểm tra

1. TOCTOU là gì? Vì sao nó là một dạng race condition?
2. Vì sao stat() rồi open() cùng một path có thể thao tác trên hai file khác nhau?
3. access() có thể khác open() về danh tính được dùng để kiểm tra quyền như thế nào?
4. fstat(fd) giải quyết vấn đề gì so với stat(path)?
5. Vì sao giữ cùng file descriptor vẫn chưa bảo đảm nội dung file bất biến?
6. O_NOFOLLOW bảo vệ thành phần nào của đường dẫn?
7. O_CREAT + O_EXCL ngăn kiểu race nào?
8. Directory FD giúp neo đường dẫn vào thư mục tin cậy như thế nào?
9. RESOLVE_BENEATH và RESOLVE_NO_SYMLINKS của openat2() có vai trò gì?
10. Vì sao canonical path hoặc prefix string không đủ để ngăn path traversal?
11. Hard link khác symbolic link ở điểm nào?
12. Tại sao file tạm cần tên ngẫu nhiên và thư mục riêng tư?
13. Rename nguyên tử khác durability như thế nào?
14. Vì sao hash rồi mở lại path vẫn có thể bị TOCTOU?
15. DNS rebinding có thể làm sai lệch kết quả kiểm tra địa chỉ ra sao?
16. pidfd giúp tránh PID reuse như thế nào?
17. Database conditional update khác SELECT rồi UPDATE ở điểm nào?
18. Vì sao advisory lock không đủ nếu attacker không tuân thủ lock?
19. Làm thế nào thiết kế quy trình giải nén archive chống path traversal và symlink?
20. Cần những test nào để tái hiện và phát hiện TOCTOU?

Nếu có thể giải thích vì sao tên tài nguyên có thể đổi giữa check và use, giữ một handle ổn định, giới hạn path resolution, xử lý nội dung có thể bị sửa và dùng thao tác nguyên tử cho cập nhật trạng thái, bạn đã có nền tảng để thiết kế chương trình an toàn trước TOCTOU.

## Kết luận

TOCTOU xuất hiện khi chương trình dựa vào một kết quả kiểm tra cũ để thao tác với tài nguyên có thể đã thay đổi. Trong filesystem, path là tên được phân giải lại chứ không phải định danh bất biến; symlink, rename, hard link và path traversal có thể khiến thao tác sau cùng tác động lên object khác. Ngay cả khi giữ cùng descriptor, nội dung file vẫn có thể bị writer khác sửa nếu không có snapshot hoặc giao thức đồng bộ.

Thiết kế an toàn ưu tiên thao tác nguyên tử, mở tài nguyên qua directory descriptor tin cậy, kiểm tra bằng fstat() hoặc handle tương ứng và sử dụng chính handle đó đến hết vòng đời. Với dữ liệu không tin cậy, cần staging riêng tư, giới hạn path và kích thước, xác thực nội dung trên cùng snapshot rồi mới publish. Cùng nguyên tắc áp dụng cho PID, DNS, database và các tài nguyên đồng thời khác: giữ danh tính ổn định, ràng buộc điều kiện với thao tác cuối và kiểm thử dưới concurrency.
