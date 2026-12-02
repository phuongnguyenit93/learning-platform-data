# Kiểm tra đầu vào, chuẩn hóa đường dẫn và tránh chèn lệnh

Một ứng dụng có thể nhận tên tệp từ người dùng, giải nén một gói tin, tạo báo cáo hoặc gọi một công cụ hệ thống để xử lý dữ liệu. Nếu đầu vào được ghép trực tiếp vào đường dẫn hoặc chuỗi lệnh, người dùng có thể khiến chương trình đọc/ghi ra ngoài thư mục dự kiến hoặc thực thi thêm lệnh ngoài ý muốn. Những lỗi này thường xuất hiện ở ranh giới giữa dữ liệu không đáng tin cậy và thao tác có quyền trên hệ điều hành.

**Kiểm tra đầu vào (input validation)** xác định dữ liệu có đúng định dạng, kiểu, giới hạn và quy tắc nghiệp vụ hay không. **Chuẩn hóa đường dẫn (path canonicalization)** đưa đường dẫn về cách biểu diễn nhất quán trước khi kiểm tra phạm vi truy cập. **Tránh chèn lệnh (command injection prevention)** bảo đảm dữ liệu người dùng được truyền như dữ liệu, không bị diễn giải thành cú pháp của shell hoặc tùy chọn nguy hiểm của chương trình con.

Bài này thuộc chương **Bảo vệ hệ thống** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ xác định trust boundary, thiết kế allowlist, phân tích path traversal và symlink/TOCTOU, mở tệp tương đối với thư mục gốc đáng tin cậy, phân biệt shell injection với argument injection, gọi chương trình bằng argv an toàn và kiểm thử các trường hợp đầu vào đối kháng.

## 1. Ranh giới tin cậy và bề mặt tấn công

Đầu vào không đáng tin cậy có thể đến từ:

- Form, query parameter, header, cookie và nội dung HTTP request.
- Tên tệp upload, tên entry trong ZIP/TAR và metadata của tài liệu.
- Message từ queue, dữ liệu socket, RPC hoặc webhook.
- Biến môi trường, file cấu hình, tham số dòng lệnh.
- Dữ liệu do một dịch vụ khác gửi tới, kể cả dịch vụ nội bộ.

Một dữ liệu đã đi qua frontend hoặc một dịch vụ xác thực vẫn cần được kiểm tra ở nơi thực hiện thao tác nhạy cảm. Client có thể bị sửa đổi; request có thể được gửi trực tiếp; dữ liệu trong queue có thể cũ hoặc được tạo bởi phiên bản dịch vụ khác.

~~~mermaid
flowchart LR
    U["Người dùng / dịch vụ ngoài"] --> RAW["Đầu vào chưa tin cậy"]
    RAW --> PARSE["Parse và kiểm tra kiểu"]
    PARSE --> VALID["Validate theo allowlist và giới hạn"]
    VALID --> AUTH["Kiểm tra quyền truy cập"]
    AUTH --> ACTION["Mở tệp / gọi tiến trình / cập nhật dữ liệu"]
    ACTION --> AUDIT["Log kết quả an toàn"]
~~~

Kiểm tra đầu vào không thay thế xác thực và phân quyền. Một đường dẫn có cú pháp hợp lệ vẫn có thể trỏ tới tệp mà người dùng không được phép đọc. Một tên lệnh hợp lệ vẫn có thể gọi một thao tác mà người dùng không được quyền thực hiện.

## 2. Kiểm tra đầu vào theo kiểu và quy tắc

Đừng coi mọi dữ liệu là chuỗi tùy ý. Hãy parse thành kiểu rõ ràng rồi kiểm tra:

- **Kiểu:** số nguyên, boolean, ngày giờ, enum, đường dẫn tương đối, mã định danh.
- **Cú pháp:** định dạng email, UUID, timestamp hoặc mã đơn hàng theo grammar đã định.
- **Miền giá trị:** số lượng từ 1 đến 100; độ dài tên tối đa; ngày nằm trong khoảng hợp lệ.
- **Ngữ nghĩa:** trạng thái có cho phép chuyển bước này không; file có đúng loại được chấp nhận không.
- **Giới hạn tài nguyên:** số phần tử, kích thước file, độ sâu JSON, số lần lặp và thời gian xử lý.

Ví dụ, trường page_size nên được parse thành số nguyên và giới hạn trong một miền:

~~~python
def parse_page_size(raw: str) -> int:
    try:
        value = int(raw, 10)
    except ValueError:
        raise ValueError("page_size must be an integer")

    if not 1 <= value <= 100:
        raise ValueError("page_size is outside the allowed range")
    return value
~~~

Không nên chỉ kiểm tra chuỗi có chứa ký tự số rồi chuyển kiểu sau đó. Chuỗi rỗng, dấu âm, số quá lớn, dấu phân cách hoặc biểu diễn Unicode có thể gây khác biệt giữa parser và phần xử lý tiếp theo.

## 3. Allowlist thường an toàn hơn denylist

**Allowlist** liệt kê những giá trị hoặc cấu trúc được phép. **Denylist** cố tìm các giá trị nguy hiểm để từ chối.

Ví dụ:

| Yêu cầu | Allowlist | Denylist dễ sai |
|---|---|---|
| Loại báo cáo | pdf, csv, json | Chặn một vài phần mở rộng như .exe |
| Sort field | created_at, name, size | Xóa dấu chấm phẩy hoặc dấu ngoặc |
| Khu vực | north, central, south | Chặn vài chuỗi lạ |
| Tên action | Enum các action hỗ trợ | Chặn từ delete, admin |

Denylist thường bỏ sót cách mã hóa, ký tự thay thế hoặc cú pháp mới. Allowlist thu hẹp miền đầu vào ngay từ đầu. Khi miền dữ liệu mở như tên tệp, hãy dùng parser và quy tắc đường dẫn đúng với nền tảng, không cố liệt kê mọi chuỗi xấu.

## 4. Kiểm tra sau khi giải mã và chuẩn hóa

Một request có thể đi qua nhiều lớp giải mã. Ví dụ %2e%2e%2f có thể trở thành ../; nếu một lớp kiểm tra trước giải mã còn lớp sau giải mã thêm lần nữa, hai lớp có thể hiểu khác nhau.

Quy trình an toàn cần thống nhất cách diễn giải:

1. Xác định encoding và grammar của giao thức đầu vào.
2. Giải mã đúng số lần theo giao thức, không tự giải mã lặp.
3. Từ chối encoding sai, byte NUL và ký tự điều khiển không được hỗ trợ.
4. Chuẩn hóa dạng biểu diễn theo quy tắc của ứng dụng và hệ điều hành.
5. Kiểm tra allowlist, giới hạn và phạm vi.
6. Thực hiện thao tác bằng API giữ nguyên ranh giới an toàn.

~~~mermaid
flowchart TD
    RAW["Raw request"] --> DECODE["Decode đúng một lần theo giao thức"]
    DECODE --> UTF["Kiểm tra encoding và ký tự"]
    UTF --> NORMAL["Normalize theo grammar/path semantics"]
    NORMAL --> VALID["Validate cấu trúc và giới hạn"]
    VALID --> CONTAIN["Kiểm tra containment và quyền"]
    CONTAIN --> OPEN["Mở bằng API an toàn"]
~~~

Không dùng một hàm sanitize chung cho mọi ngữ cảnh. Quy tắc hợp lệ của URL, tên tệp, SQL identifier và shell argument khác nhau. Hãy kiểm tra sau khi dữ liệu đã được diễn giải theo đúng grammar mà thao tác cuối cùng sử dụng.

## 5. Path traversal là gì?

Path traversal xảy ra khi đầu vào làm đường dẫn thoát khỏi thư mục mà ứng dụng dự định giới hạn. Ký hiệu .. biểu thị thư mục cha trên nhiều hệ thống tệp.

Ví dụ ứng dụng muốn đọc file trong /srv/app/public:

~~~text
public/report.txt
public/../../etc/passwd
~~~

Nếu ghép tên người dùng vào thư mục gốc mà không kiểm tra, đường dẫn thứ hai có thể trỏ ra ngoài /srv/app/public.

Các dạng đầu vào cần quan tâm:

- ../secret, ../../config.
- Dùng dấu gạch chéo ngược ..\secret trên nền tảng coi dấu gạch chéo ngược là separator.
- Đường dẫn tuyệt đối như /etc/passwd.
- Windows drive path như C:\Windows\...
- UNC path như \\server\share\...
- Percent-encoded separator hoặc dot segment.
- NUL byte hoặc ký tự điều khiển nếu parser/API xử lý khác nhau.

Không nên chỉ chặn chuỗi con gồm hai dấu chấm. Tên hợp lệ như version..old.txt không phải traversal; điều cần kiểm tra là các path component sau khi parse.

## 6. Đường dẫn tương đối và đường dẫn tuyệt đối

Đường dẫn tuyệt đối xác định vị trí từ root hoặc namespace của hệ điều hành. Đường dẫn tương đối được diễn giải từ current working directory hoặc từ một directory handle cụ thể.

Current working directory có thể thay đổi trong tiến trình và không phải ranh giới bảo mật. Nếu nhiều thư viện cùng dùng chdir(), đường dẫn tương đối có thể trỏ tới nơi khác với dự định.

Với thao tác trong một vùng dữ liệu, nên dùng directory file descriptor/handle làm gốc rồi mở đường dẫn tương đối từ handle đó. Cách này giảm phụ thuộc vào working directory và cho phép kernel áp dụng quy tắc phân giải bên dưới đúng thư mục đã mở.

## 7. Chuẩn hóa các thành phần đường dẫn

Một đường dẫn nên được tách thành các component theo quy tắc nền tảng trước khi đánh giá:

~~~text
reports/2026/january.csv
    -> ["reports", "2026", "january.csv"]

reports/../secrets.txt
    -> ["reports", "..", "secrets.txt"]
~~~

Với đường dẫn do người dùng cung cấp để truy cập bên trong một root:

- Thường chỉ chấp nhận đường dẫn tương đối.
- Từ chối component .. nếu nghiệp vụ không cần đi lên thư mục cha.
- Bỏ component . hoặc chuẩn hóa theo một quy tắc nhất quán.
- Từ chối separator kép hoặc tên rỗng nếu grammar không hỗ trợ.
- Kiểm tra giới hạn độ dài toàn đường dẫn và từng component.
- Xử lý cả separator của nền tảng đang triển khai.

Đừng tự viết một parser POSIX rồi dùng nguyên xi trên Windows. Windows có drive prefix, UNC path, separator và quy tắc thiết bị riêng; filesystem cũng có thể không phân biệt hoa/thường như Linux.

## 8. Unicode, encoding và tên tệp

Tên tệp có thể chứa Unicode. Một ký tự hiển thị giống nhau có thể có nhiều biểu diễn code point, ví dụ ký tự có dấu dựng sẵn và dạng chữ cái cộng dấu kết hợp. Filesystem hoặc runtime có thể chuẩn hóa hoặc so sánh chúng khác nhau.

Nguyên tắc:

- Chỉ chấp nhận encoding mà ứng dụng hỗ trợ, thường là UTF-8 ở ranh giới giao thức.
- Quyết định rõ có chuẩn hóa Unicode (ví dụ NFC) cho định danh nghiệp vụ hay không.
- Không giả định chuẩn hóa Unicode thay thế kiểm tra path traversal.
- Tránh dùng tên hiển thị làm định danh quyền truy cập; dùng ID nội bộ ổn định.
- Cân nhắc ký tự điều khiển, dấu xuống dòng và ký tự gây nhầm lẫn trong log hoặc giao diện.

Không có một phép chuẩn hóa Unicode duy nhất phù hợp mọi filesystem. Chính sách phải nhất quán giữa lúc tạo, kiểm tra, lưu trữ, truy xuất và ghi log.

## 9. Kiểm tra lexical containment chưa đủ

Một cách làm thường thấy là ghép root với đường dẫn, chuẩn hóa . và .., rồi kiểm tra kết quả còn nằm dưới root. Điều này chỉ kiểm tra cấu trúc chuỗi/đường dẫn tại một thời điểm.

Ví dụ:

~~~text
root: /srv/app/uploads
candidate: /srv/app/uploads/user/file.txt
~~~

Nếu uploads/user là symlink trỏ tới /etc, đường dẫn nhìn có vẻ nằm dưới root nhưng khi kernel theo symlink, thao tác có thể truy cập /etc/file.txt.

Vì vậy:

- Chuẩn hóa lexical giúp phát hiện traversal trực tiếp.
- Canonicalization qua filesystem có thể phát hiện symlink tại thời điểm kiểm tra.
- Mở file bằng directory handle và giới hạn resolution ngay trong kernel giúp tránh nhiều race giữa kiểm tra và sử dụng.

Không xem startsWith(root) là phép kiểm tra containment an toàn. Ví dụ /srv/app/uploads-evil cũng bắt đầu bằng chuỗi /srv/app/uploads nhưng không nằm trong thư mục đó.

## 10. Symlink và symbolic link attack

Symlink là một filesystem object chứa đường dẫn tham chiếu tới một mục khác. Khi mở một path, kernel thường đi theo symlink trừ khi API/cờ mở yêu cầu khác.

Kẻ tấn công có thể thay một thư mục con bằng symlink trỏ ra ngoài vùng dữ liệu. Nếu ứng dụng chỉ kiểm tra chuỗi đường dẫn rồi mở sau, nó có thể bị dẫn tới file ngoài root.

~~~mermaid
flowchart TD
    APP["Ứng dụng tin rằng đang mở uploads/user/a.txt"] --> PATH["uploads/user/a.txt"]
    PATH --> LINK["uploads/user là symlink"]
    LINK --> OUT["/etc hoặc thư mục ngoài root"]
    OUT --> FILE["File ngoài vùng cho phép"]
~~~

Đối với thư mục upload, cân nhắc không cho phép symlink do người dùng tạo; dùng thư mục riêng với quyền filesystem chặt chẽ; và dùng API mở tương đối với directory handle có chính sách cấm symlink hoặc cấm thoát root.

## 11. TOCTOU: thời điểm kiểm tra và thời điểm sử dụng

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi đối tượng thay đổi giữa lúc ứng dụng kiểm tra và lúc sử dụng.

Một ví dụ không an toàn:

1. Ứng dụng gọi realpath() để xác nhận file nằm dưới /srv/uploads.
2. Một tiến trình khác thay thư mục con bằng symlink.
3. Ứng dụng gọi open() theo đường dẫn đã kiểm tra.
4. Kernel phân giải path mới và có thể mở file ngoài root.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant FS as Filesystem
    participant X as Tiến trình khác
    A->>FS: Kiểm tra realpath(path)
    FS-->>A: Nằm trong root
    X->>FS: Thay thư mục con bằng symlink
    A->>FS: open(path)
    FS-->>A: Có thể mở đối tượng khác
~~~

Giải pháp là gắn thao tác mở với directory handle và để kernel thực hiện resolution có giới hạn. Sau khi mở, thao tác trên file descriptor đã nhận thay vì kiểm tra lại tên rồi mở lần nữa. Cũng cần bảo vệ quyền ghi vào thư mục gốc để người dùng không thể thay cấu trúc trong lúc thao tác.

## 12. Mở tệp an toàn trên Linux với openat2

Trên Linux 5.6 trở lên, openat2() cho phép chỉ định các quy tắc phân giải đường dẫn. Ví dụ sau minh họa mở file tương đối bên dưới một thư mục root đã mở, cấm symlink và magic link:

~~~c
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/openat2.h>
#include <stdio.h>
#include <sys/syscall.h>
#include <unistd.h>

int open_upload_file(int root_fd, const char *relative_path) {
    struct open_how how = {
        .flags = O_RDONLY | O_CLOEXEC,
        .resolve = RESOLVE_BENEATH |
                   RESOLVE_NO_SYMLINKS |
                   RESOLVE_NO_MAGICLINKS
    };

    return (int)syscall(SYS_openat2, root_fd, relative_path,
                        &how, sizeof(how));
}

int main(void) {
    int root_fd = open("/srv/uploads", O_PATH | O_DIRECTORY | O_CLOEXEC);
    if (root_fd == -1) {
        perror("open upload root");
        return 1;
    }

    int fd = open_upload_file(root_fd, "customer-42/report.pdf");
    if (fd == -1) {
        perror("openat2");
        close(root_fd);
        return 1;
    }

    /* Dùng fd đã mở; kiểm tra loại file bằng fstat nếu cần. */
    close(fd);
    close(root_fd);
    return 0;
}
~~~

RESOLVE_BENEATH yêu cầu resolution không thoát khỏi directory fd và từ chối một số dạng absolute path/absolute symlink. RESOLVE_NO_SYMLINKS cấm đi qua symlink ở mọi thành phần và cũng bao hàm việc cấm magic link; RESOLVE_NO_MAGICLINKS được nêu riêng trong ví dụ để làm rõ chính sách. Nếu cần cho phép symlink nội bộ, phải thiết kế chính sách khác và kiểm tra kỹ; không đơn giản bỏ mọi cờ.

Ví dụ cần header Linux phù hợp và kernel hỗ trợ openat2; syscall có thể thất bại trên kernel cũ hoặc môi trường sandbox. Có thể cân nhắc RESOLVE_NO_XDEV nếu chính sách cần cấm đi qua mount point, nhưng điều này cũng có thể chặn mount hợp lệ. Sau khi mở, dùng fstat() để xác nhận loại đối tượng (regular file, directory...) và áp dụng quyền truy cập nghiệp vụ.

## 13. Fallback bằng openat và O_NOFOLLOW

Trên hệ POSIX không có openat2, openat() cho phép mở tương đối với directory descriptor. O_NOFOLLOW thường ngăn theo symlink ở thành phần cuối cùng, nhưng không tự cấm symlink ở mọi thư mục cha.

Một cách triển khai chặt hơn là duyệt từng component:

1. Mở root directory một lần và giữ file descriptor.
2. Parse path thành component; từ chối absolute path, .., component rỗng và tên không hợp lệ.
3. Với mỗi thư mục trung gian, dùng openat() với O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC.
4. Mở component cuối tương đối với directory fd cuối cùng, dùng O_NOFOLLOW và cờ phù hợp.
5. Kiểm tra đối tượng bằng fstat() và chỉ dùng descriptor đã mở.

Pseudo-code:

~~~text
dirfd = open(trusted_root, O_DIRECTORY)
for component in parent_components:
    nextfd = openat(dirfd, component,
                    O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC)
    close(dirfd)
    dirfd = nextfd
filefd = openat(dirfd, final_component,
                O_RDONLY | O_NOFOLLOW | O_CLOEXEC)
fstat(filefd)
~~~

Đây là mô hình để thiết kế, không phải hàm portable hoàn chỉnh. Cần xử lý lỗi ở từng bước, giới hạn số component, xác minh directory fd không bị thay thế và xem xét mount point/hard link theo threat model. Trên Linux, openat2() thường biểu đạt chính sách resolution rõ hơn.

## 14. Giải nén archive và Zip Slip

Archive ZIP/TAR chứa tên entry do người tạo gói cung cấp. Nếu chương trình ghép tên entry vào thư mục đích mà không kiểm tra, entry như ../../startup/script có thể ghi ra ngoài thư mục giải nén. Lỗi này thường được gọi là **Zip Slip**.

Khi giải nén:

- Parse entry name theo quy tắc đường dẫn của nền tảng đích.
- Từ chối absolute path, drive prefix, UNC path và component gồm hai dấu chấm.
- Xử lý separator / và \ theo cả format archive lẫn hệ điều hành.
- Không cho archive tạo symlink/hard link tùy ý nếu nghiệp vụ không cần.
- Mở file tương đối với directory handle đã cố định và dùng cơ chế containment an toàn.
- Giới hạn tổng dung lượng giải nén, số entry, độ sâu thư mục và kích thước từng file để tránh archive bomb.
- Không ghi đè file nhạy cảm hoặc file đã tồn tại nếu chính sách không cho phép.

Không chỉ kiểm tra tên entry trước khi giải nén rồi gọi hàm extract tổng quát mà không biết hàm đó xử lý symlink thế nào. Cần hiểu cách thư viện archive tạo thư mục, link và file.

## 15. Quyền truy cập khác với tính hợp lệ của đường dẫn

Giả sử reports/2026/summary.pdf là path hợp lệ và nằm trong thư mục gốc. Điều đó chưa chứng minh user hiện tại có quyền đọc báo cáo.

Kiểm tra phân quyền cần xét:

- Danh tính người dùng hoặc service account.
- Tenant/owner của tài liệu.
- Quyền hành động: read, write, delete, execute, share.
- Trạng thái tài nguyên và chính sách nghiệp vụ.
- Quyền filesystem của process như một lớp bảo vệ bổ sung.

Không để client tự gửi user_id hoặc tenant_id rồi dùng giá trị đó làm căn cứ phân quyền. Lấy principal từ context xác thực đáng tin cậy và kiểm tra quyền trên đối tượng đã được định danh.

## 16. Command injection là gì?

Command injection xảy ra khi dữ liệu không đáng tin cậy được đưa vào câu lệnh mà một shell hoặc bộ phân tích lệnh diễn giải. Kẻ tấn công có thể thay đổi cấu trúc lệnh, nối lệnh mới hoặc thay đổi tham số.

Ví dụ không an toàn:

~~~python
import os

filename = user_input
os.system("cat " + filename)
~~~

Nếu đầu vào chứa ký tự shell như ;, &&, |, $(), backtick hoặc newline, shell có thể diễn giải thêm cú pháp ngoài tên file dự định.

Ví dụ đầu vào:

~~~text
report.txt; touch /tmp/marker
~~~

Trong lệnh ghép chuỗi, dấu chấm phẩy có thể kết thúc lệnh cat và bắt đầu một lệnh khác. Không nên dùng shell để xử lý dữ liệu người dùng nếu có API trực tiếp phù hợp.

## 17. Shell injection và argument injection khác nhau

Hai loại lỗi cần phân biệt:

- **Shell injection:** đầu vào được shell phân tích thành toán tử, redirect, substitution hoặc command mới.
- **Argument/option injection:** không cần shell; đầu vào trở thành một argument nhưng chương trình đích diễn giải nó như một option hoặc cú pháp điều khiển.

Ví dụ argument injection: ứng dụng gọi grep với tên file do người dùng chọn. Nếu tên bắt đầu bằng -, chương trình có thể hiểu đó là option thay vì tên file. Dùng argv riêng đã loại bỏ shell parsing nhưng chưa loại bỏ cách chương trình đích diễn giải option.

~~~mermaid
flowchart TD
    INPUT["Dữ liệu người dùng"] --> SHELL{"Có gọi qua shell?"}
    SHELL -->|"Có"| PARSE["Shell parse metacharacters"]
    PARSE --> INJECT["Có thể thay đổi cấu trúc lệnh"]
    SHELL -->|"Không, truyền argv"| ARGV["Mỗi argument tách biệt"]
    ARGV --> OPTION{"Chương trình đích parse argument"}
    OPTION -->|"Đầu vào thành option"| ARG_INJECT["Argument / option injection"]
    OPTION -->|"Được coi là dữ liệu"| SAFE["Xử lý theo API dự kiến"]
~~~

Giải pháp cần cả hai lớp: không gọi shell khi không cần, và kiểm tra/đặt ranh giới argument theo cú pháp của chương trình đích.

## 18. Gọi chương trình bằng argv thay vì ghép chuỗi

Trên Unix, execve() nhận:

- Đường dẫn executable.
- Mảng argv gồm từng argument riêng biệt.
- Mảng envp chứa environment.

Kernel không tự chạy shell khi gọi execve(). Nếu chương trình cần shell, nó phải gọi shell một cách tường minh, ví dụ /bin/sh -c.

Mẫu tư duy an toàn:

~~~c
char *const argv[] = {
    "/usr/bin/grep",
    "--",
    "ERROR",
    user_supplied_filename,
    NULL
};
execve("/usr/bin/grep", argv, safe_environment);
~~~

Mỗi phần tử argv là một argument độc lập; dấu chấm phẩy trong filename không tự trở thành dấu phân tách lệnh. -- được nhiều công cụ hỗ trợ để kết thúc option parsing, nhưng cần kiểm tra tài liệu của executable cụ thể. Đường dẫn executable nên được xác định đáng tin cậy, không lấy tùy ý từ input.

Đoạn trên minh họa cách bố trí argument; user_supplied_filename phải được kiểm tra trước và safe_environment phải là mảng environment do ứng dụng kiểm soát. Khi execve thành công, image tiến trình hiện tại bị thay thế và lời gọi không trở về; chỉ khi có lỗi, execve mới trả -1.

## 19. Ví dụ Python subprocess an toàn

Dùng danh sách argument và tắt shell:

~~~python
import subprocess

def search_error(filename: str) -> str:
    # filename đã được kiểm tra theo chính sách file của ứng dụng.
    result = subprocess.run(
        ["/usr/bin/grep", "-n", "--", "ERROR", filename],
        shell=False,
        check=True,
        text=True,
        capture_output=True,
        timeout=5,
    )
    return result.stdout
~~~

Với shell=False, Python tạo process và truyền các phần tử danh sách thành argument riêng. Dấu ; hoặc $(...) trong filename không được shell thực thi. -- yêu cầu grep ngừng phân tích option sau đó; vị trí -- phải phù hợp cú pháp của chương trình đích.

Đoạn này vẫn cần kiểm tra filename là tệp mà user được phép truy cập, có nằm trong root được phép và không phải option. Nếu API có thể đọc file trực tiếp thì không cần gọi grep; loại bỏ subprocess thường làm giảm bề mặt tấn công.

Với grep, exit status 0 thường nghĩa là có dòng khớp, 1 nghĩa là không có dòng khớp và giá trị lớn hơn thường biểu thị lỗi. Vì ví dụ dùng check=True, trường hợp không có dòng khớp sẽ phát sinh CalledProcessError; ứng dụng cần xử lý kết quả này theo contract thay vì coi mọi mã khác 0 là lỗi hệ thống.

## 20. Chặn option injection

Ngay cả khi truyền argv, argument bắt đầu bằng - có thể bị hiểu là option:

~~~text
filename = "--output=/tmp/overwrite"
~~~

Các biện pháp:

- Dùng -- nếu executable hỗ trợ và đặt đúng vị trí.
- Chuyển path thành dạng tương đối/được kiểm tra, không cho user kiểm soát option.
- Dùng API thư viện thay cho executable khi có thể.
- Dùng executable path cố định, không để input chọn command.
- Xác thực số lượng và thứ tự argument.
- Với công cụ có cú pháp phức tạp, dùng API riêng hoặc wrapper có allowlist.

Không phải mọi chương trình đều tuân theo quy ước --. Một số công cụ có option parser hoặc cú pháp đặc biệt riêng; cần đọc contract của lệnh được gọi.

## 21. Nếu bắt buộc phải dùng shell

Một số tác vụ thực sự cần shell features như pipeline hoặc wildcard. Khi không thể loại bỏ shell:

1. Giữ phần command/script cố định do ứng dụng kiểm soát.
2. Truyền dữ liệu người dùng qua stdin, file descriptor hoặc file tạm an toàn thay vì nội suy vào script.
3. Nếu phải nội suy, dùng quoting dành riêng cho đúng shell và đúng vị trí cú pháp; không có một hàm escape dùng chung cho mọi shell.
4. Không ghép tên file, URL hoặc input thô vào đoạn sh -c, PowerShell hoặc cmd.
5. Kiểm tra exit status, timeout, signal và giới hạn output.
6. Chạy dưới tài khoản có quyền tối thiểu và trong môi trường bị giới hạn.

Quoting đúng có thể khó khi có nhiều lớp diễn giải (ví dụ ứng dụng → shell → chương trình con). Cách an toàn hơn thường là bỏ lớp shell và gọi executable với argv.

## 22. Environment, PATH và working directory

Một lệnh không chỉ phụ thuộc argv. Môi trường tiến trình cũng có thể thay đổi chương trình được chạy và cách nó hoạt động:

- PATH quyết định cách tìm executable khi dùng tên lệnh tương đối.
- HOME, TMPDIR, locale và biến cấu hình có thể thay đổi hành vi công cụ.
- LD_PRELOAD và một số biến runtime có thể ảnh hưởng loader trong các môi trường không được bảo vệ.
- Current working directory quyết định ý nghĩa path tương đối.
- File descriptor kế thừa có thể làm lộ socket, file hoặc pipe không cần thiết.

Khi tạo subprocess nhạy cảm:

- Dùng đường dẫn executable tuyệt đối.
- Tạo environment allowlist tối thiểu thay vì kế thừa toàn bộ nếu phù hợp.
- Chọn working directory đáng tin cậy.
- Đặt close-on-exec cho descriptor không cần kế thừa.
- Không chạy với quyền root nếu không cần.
- Kiểm soát umask và quyền file đầu ra.

## 23. Least privilege và sandbox tiến trình con

Nếu một công cụ con bị khai thác, quyền của nó quyết định phạm vi thiệt hại. Hãy giới hạn:

- User/group chạy tiến trình.
- Thư mục và file được phép truy cập.
- Network access nếu không cần.
- CPU, memory, số process, file size và thời gian chạy.
- System call hoặc capability theo nền tảng.
- Quyền ghi và quyền thực thi.

Trên Linux, có thể dùng container, namespace, seccomp, cgroup và filesystem permission để tạo lớp cô lập bổ sung. Các lớp này không thay thế validate input; chúng giảm tác động nếu một lỗi vẫn xảy ra.

## 24. Kiểm tra đầu vào không phải output encoding

Input validation xác định dữ liệu có được chấp nhận hay không. Output encoding biến dữ liệu thành dạng an toàn trong ngữ cảnh sử dụng:

- HTML cần HTML escaping.
- JavaScript cần encoding đúng ngữ cảnh JavaScript.
- SQL dùng parameterized query cho giá trị.
- Shell nên tránh shell; nếu cần thì quoting theo shell cụ thể.
- Log cần xử lý newline/control character để tránh log forging.

Một chuỗi hợp lệ làm tên hiển thị vẫn có thể cần HTML escaping khi đưa vào trang. Một filename hợp lệ không tự động an toàn để ghép vào shell command.

## 25. Error handling và phản hồi

Khi đầu vào không hợp lệ:

- Từ chối trước khi thực hiện thao tác có side effect.
- Trả lỗi rõ ràng nhưng không tiết lộ path nội bộ, command line, secret hoặc stack trace cho client.
- Ghi log mã lỗi và context cần thiết đã được làm sạch.
- Không tự sửa dữ liệu theo cách làm thay đổi ý nghĩa mà người dùng không biết.
- Không retry một input sai cú pháp như thể đó là lỗi mạng tạm thời.

Phân biệt lỗi validation, authorization, filesystem và process execution. Ví dụ EACCES có thể là quyền filesystem; ENOENT có thể là file không tồn tại hoặc component path sai; lỗi timeout của subprocess là một loại khác.

## 26. Logging an toàn

Log hữu ích cho điều tra nhưng cũng có thể trở thành bề mặt tấn công:

- Không ghi password, token, private key hoặc nội dung nhạy cảm.
- Escape newline, tab và control character để input không tạo dòng log giả.
- Ghi request ID, user/service identity, operation và mã kết quả.
- Với đường dẫn, có thể log ID tài nguyên hoặc đường dẫn tương đối đã chuẩn hóa thay vì path tuyệt đối nhạy cảm.
- Với subprocess, log executable đã chọn, exit code và thời gian; tránh log secret trong argv/environment.
- Giới hạn kích thước trường log để tránh log flooding.

Không ghi nguyên chuỗi command đã ghép từ dữ liệu không tin cậy rồi xem đó là bằng chứng an toàn. Tốt hơn là log executable và từng argument dưới dạng trường có cấu trúc, đã redact và escape.

## 27. Các trường hợp kiểm thử đối kháng

Một bộ kiểm thử cho path và command nên có:

| Nhóm | Ví dụ cần thử |
|---|---|
| Traversal | ../x, a/../../x, a/.. |
| Encoding | %2e%2e%2f, %252e%252e%252f và encoding sai |
| Separator | /, \, separator kép, drive prefix, UNC path |
| Unicode | NFC/NFD, ký tự kết hợp, tên gần giống, byte UTF-8 sai |
| Control | NUL, newline, carriage return, tab |
| Độ dài | Chuỗi rất dài, component dài, path sâu |
| Symlink | Symlink trong root trỏ ra ngoài, symlink bị thay khi chạy |
| Archive | ZIP entry absolute path, ../, symlink entry, archive bomb |
| Shell syntax | ;, &&, |, $(), backtick, quote, newline |
| Argument | Tên bắt đầu bằng -, --help, option có dấu = |
| Race | Thay directory/file giữa check và open |

Kiểm thử phải chạy trong thư mục tạm, với tài khoản ít quyền và dữ liệu giả. Với test traversal, tạo một file sentinel bên ngoài root và xác nhận ứng dụng không thể đọc, sửa hoặc xóa file đó.

## 28. Bài thực hành: path traversal

Tạo một thư mục lab:

~~~bash
mkdir -p /tmp/path-lab/root/public
mkdir -p /tmp/path-lab/outside
printf 'public data\n' > /tmp/path-lab/root/public/readme.txt
printf 'secret sentinel\n' > /tmp/path-lab/outside/secret.txt
~~~

Thử các input:

~~~text
public/readme.txt
../outside/secret.txt
public/../../outside/secret.txt
/tmp/path-lab/outside/secret.txt
~~~

Yêu cầu:

1. Parse path thành component.
2. Từ chối absolute path và component gồm hai dấu chấm.
3. Xác định containment dưới root.
4. Tạo một symlink trong root/public trỏ tới outside.
5. Kiểm tra rằng kiểm tra chuỗi thuần túy có thể bị đánh lừa bởi symlink.
6. Dùng directory-handle API phù hợp để từ chối symlink hoặc ngăn resolution thoát root.
7. Kiểm tra bằng file descriptor đã mở, không kiểm tra path rồi mở lại.

Không chạy thử nghiệm với thư mục dữ liệu thật hoặc file hệ thống. Dọn thư mục lab sau khi hoàn thành.

## 29. Bài thực hành: command injection

Viết một chương trình nhỏ nhận tên file và tìm chuỗi ERROR. Tạo hai phiên bản:

- Phiên bản không an toàn ghép filename vào system() hoặc shell=True để quan sát vì sao shell có thể diễn giải metacharacter.
- Phiên bản an toàn gọi executable cố định với argv riêng, shell=False, -- nếu công cụ hỗ trợ và validation đường dẫn trước khi chạy.

Thử các filename:

~~~text
normal.log
file with spaces.log
semi;colon.log
$(touch marker).log
-rf
--help
name
with
newlines.log
~~~

Xác nhận phiên bản an toàn không tạo file marker, không chạy command phụ và không cho filename bị hiểu thành option. Không dùng payload có tác động ngoài thư mục lab.

## 30. Quy trình thiết kế an toàn

Khi một tính năng nhận path hoặc gọi chương trình hệ thống:

1. Xác định nguồn đầu vào và trust boundary.
2. Parse dữ liệu thành kiểu/grammar cụ thể.
3. Giải mã đúng một lần và chuẩn hóa theo đúng ngữ cảnh.
4. Áp dụng allowlist, giới hạn độ dài và giới hạn tài nguyên.
5. Xác định root directory hoặc executable đáng tin cậy.
6. Kiểm tra authorization trên tài nguyên.
7. Mở path tương đối với directory handle và giới hạn resolution trong kernel.
8. Truyền subprocess arguments bằng argv, không ghép command string.
9. Kiểm soát option parsing, environment, working directory và file descriptor.
10. Chạy với quyền tối thiểu, timeout và resource limit.
11. Kiểm tra kết quả, exit status và lỗi một cách rõ ràng.
12. Ghi log có cấu trúc, redact và escape.
13. Kiểm thử traversal, symlink, TOCTOU, encoding, shell metacharacter và option injection.

## 31. Những nhầm lẫn thường gặp

1. **Chặn chuỗi .. là đủ:** traversal phải được kiểm tra theo path component và cách kernel phân giải.
2. **startsWith(root) bảo đảm containment:** tiền tố chuỗi có thể khớp thư mục anh em và không xử lý symlink.
3. **realpath() rồi open() là an toàn tuyệt đối:** đối tượng có thể thay đổi giữa check và use.
4. **Đường dẫn tương đối luôn nằm trong thư mục ứng dụng:** current working directory có thể thay đổi.
5. **Đã validate ở frontend thì backend không cần kiểm tra:** client có thể bị bỏ qua hoặc sửa đổi.
6. **Unicode normalize giải quyết path traversal:** normalization không thay thế kiểm tra component và containment.
7. **shell=False giải quyết mọi injection:** argument vẫn có thể bị chương trình đích hiểu thành option.
8. **Escape dấu nháy là cách an toàn chung:** quoting phụ thuộc shell, encoding và vị trí cú pháp.
9. **Dùng -- ở mọi lệnh là đủ:** không phải executable nào cũng hỗ trợ hoặc đặt delimiter giống nhau.
10. **Tên file hợp lệ nghĩa là được phép truy cập:** authorization là kiểm tra riêng.
11. **Symlink chỉ là shortcut vô hại:** symlink có thể làm resolution thoát khỏi root.
12. **Non-root là không cần validate:** least privilege giảm tác động, không loại bỏ lỗi.
13. **Log command nguyên văn giúp debug:** có thể lộ secret hoặc tạo log injection.
14. **Retry mọi lỗi là an toàn:** input sai hoặc side effect đã xảy ra không nên bị retry mù quáng.

## 32. Ghi nhớ

Kiểm tra đầu vào phải bắt đầu từ trust boundary, parse dữ liệu thành kiểu rõ ràng, dùng allowlist, giới hạn kích thước và xác minh quy tắc nghiệp vụ. Với đường dẫn, cần giải mã và chuẩn hóa theo một cách nhất quán, kiểm tra component, từ chối đường dẫn tuyệt đối hoặc .. khi không cần, rồi giới hạn thao tác dưới một root đáng tin cậy. Kiểm tra chuỗi hoặc gọi realpath() đơn lẻ không ngăn được symlink và TOCTOU; directory handle cùng API resolution an toàn giúp gắn thao tác mở với đúng vùng dữ liệu.

Với lệnh hệ thống, tránh ghép input vào command string và tránh shell khi có thể. Gọi executable cố định với argv riêng; kiểm soát option injection bằng allowlist và delimiter -- khi được hỗ trợ. Kiểm soát cả environment, PATH, working directory, file descriptor, quyền tiến trình và timeout. Validation, authorization, output encoding và sandbox là các lớp bảo vệ khác nhau.

**Hãy giữ dữ liệu ở dạng dữ liệu từ lúc nhận tới lúc sử dụng: parse đúng, kiểm tra đúng ngữ cảnh, mở tệp dưới root bằng handle an toàn và truyền đối số riêng cho tiến trình con.**
