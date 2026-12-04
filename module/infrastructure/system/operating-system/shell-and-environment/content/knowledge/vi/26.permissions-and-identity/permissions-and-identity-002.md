# UID, GID và quyền hiệu lực trong môi trường Unix

> **Chương:** Quyền và danh tính
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script chạy tốt khi bạn mở terminal nhưng bị `Permission denied` trong cron, systemd, container hoặc pipeline CI. File hiển thị `-rw-r-----` nhưng một người dùng vẫn đọc được vì thuộc nhóm của file; người khác dù biết chính xác đường dẫn vẫn không thể mở vì thiếu quyền **đi xuyên qua một thư mục cha**. Cùng tên tài khoản xuất hiện trong log không có nghĩa mọi process mang tên đó đều có cùng quyền trên cùng filesystem. Các hiện tượng này có thể hiểu rõ hơn khi phân biệt **UID, GID, nhóm bổ sung, quyền hiệu lực của process và quyền truy cập do kernel quyết định**.

Trên các hệ Unix-like, quyền truy cập truyền thống dựa vào **định danh số** và metadata của đối tượng filesystem. Kernel thường không kiểm tra câu chữ “alice”, “webapp” hay “deploy” như một quyền trừu tượng: nó đối chiếu UID/GID và các thông tin bảo mật của process với UID/GID chủ sở hữu, mode bits, ACL và những cơ chế chính sách khác. Trong Linux còn có các yếu tố riêng như filesystem UID/GID, capabilities, user namespaces, mount flags, Linux Security Modules và cấu hình NFS.

Bài này hướng đến người viết và vận hành shell script: hiểu **lệnh đang thực sự chạy với danh tính nào**, lý do `chmod 644` không giải quyết mọi lỗi, khi nào dùng `sudo -u`, vì sao không nên `sudo` toàn bộ script và cách xác minh quyền mà **không cần chạy một thao tác có rủi ro trên hệ thống**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích UID, GID là số nhận dạng của user/group và phân biệt với tên hiển thị.
2. Phân biệt user đăng nhập, real UID, effective UID, saved set-user-ID và filesystem UID trong những môi trường có hỗ trợ.
3. Phân biệt real/effective GID và supplementary groups.
4. Dùng `id`, `whoami`, `groups` để đọc danh tính tiến trình trong một số trường hợp.
5. Hiểu vì sao thay group membership có thể không tác động tới process đã chạy.
6. Đọc `ls -l`, mode `rwx`, các quyền theo owner/group/other và quyền đặc biệt.
7. Áp dụng thứ tự kiểm tra owner → group → other ở cơ chế DAC cơ bản.
8. Giải thích vai trò khác nhau của `r`, `w`, `x` trên **file** và **directory**.
9. Hiểu vì sao đường dẫn còn phụ thuộc **quyền đi xuyên từng thư mục cha**.
10. Phân biệt `chmod`, `chown`, `chgrp`, `umask` và owner khi file mới được tạo.
11. Hiểu ý nghĩa của setuid, setgid trên executable và setgid trên directory.
12. Phân biệt sticky bit của thư mục chia sẻ với quyền ghi dữ liệu.
13. Nhận biết POSIX ACL, ACL mask và giới hạn của cách nhìn chỉ qua `ls -l`.
14. Hiểu ngoại lệ Linux: capabilities, fsuid/fsgid, user namespaces, mount options và MAC.
15. Phân tích `sudo`, `su`, `runuser` theo phạm vi danh tính, không coi mọi lệnh elevated là an toàn.
16. Viết lệnh kiểm tra danh tính và quyền trước khi chạy tác vụ automation.
17. Tránh nhầm lệnh chạy dưới user khác với thay owner của file.
18. Phát hiện lỗi path, group, mount và ACL thay vì chữa bằng `chmod 777`.
19. Thực hành trong thư mục riêng không cần quyền root và không sửa file hệ thống.
20. Thiết kế quy trình cấp quyền tối thiểu, có thể kiểm tra và truy vết.

## 2. Hai thực thể cần phân biệt: process và file

Một lỗi permission thường liên quan **hai phía**:

| Phía | Thông tin tiêu biểu | Vai trò |
| --- | --- | --- |
| **Process đang truy cập** | Real/effective UID, GID, supplementary groups, khả năng đặc biệt, namespace, security policy. | Xác định danh tính và quyền mà hệ thống dùng để kiểm tra. |
| **Đối tượng được truy cập** | Owner UID, group GID, mode bits, ACL, filesystem/mount policy. | Xác định đối tượng cho phép những loại thao tác nào. |

Ví dụ file:

```text
-rw-r----- 1 appuser reports 4280 Dec  4  report.csv
```

Một process có UID hiệu lực thuộc `appuser` có thể phù hợp nhánh owner. Một process có nhóm thích hợp thuộc `reports` có thể phù hợp nhánh group, nhưng vẫn cần điều kiện khác như quyền đi xuyên directory. Một process không thuộc hai trường hợp đó thường rơi vào nhánh other khi chỉ xét mode bits cơ bản.

**Không thể kết luận chỉ từ một phía.** `ls -l` không cho biết ai đang cố truy cập, còn `id` không cho biết mode/ACL của đường dẫn.

## 3. UID là gì?

**UID** (*User ID*) là số nhận dạng người dùng trong môi trường Unix. Ví dụ minh họa:

```text
Tên tài khoản: deploy
UID:           1050
```

Tên `deploy` là nhãn do cơ chế tra cứu danh tính gán cho một UID. Kernel sử dụng các giá trị nhận dạng và credentials của process trong nhiều phép kiểm soát; tên dạng text chủ yếu thuận tiện cho con người và công cụ quản trị.

### Không nên suy UID từ tên

- Cùng tên user trên hai máy có thể có **UID khác nhau**.
- Cùng UID trên hai máy có thể được ánh xạ sang **tên khác nhau**.
- UID trong container có thể được **ánh xạ** sang UID khác trên host.
- File lưu owner bằng **giá trị số**, không phải tên text.
- Một user có thể đến từ local database, LDAP/SSSD/NSS hoặc nhà cung cấp danh tính khác.

Khi điều tra permission giữa host, container và network filesystem, **ghi cả UID số và tên được resolve** thay vì chỉ ghi tên.

## 4. GID là gì?

**GID** (*Group ID*) là số nhận dạng nhóm. Một nhóm có thể được hệ thống đặt tên như `reports`, `developers` hoặc `operators`.

Một process có:

- **Real GID** và **effective GID**.
- Một danh sách **supplementary group IDs** ngoài nhóm chính/hiệu lực.

Ví dụ:

```text
uid=1050(deploy) gid=1050(deploy) groups=1050(deploy),2200(reports)
```

Ví dụ cho thấy user có primary GID `1050` và một nhóm bổ sung `2200`. Tên/giá trị chỉ dùng để minh họa, **không phải thông tin của máy bạn**.

### Nhóm chính và nhóm bổ sung

Group membership cho phép nhiều user cùng truy cập tài nguyên bằng **group permissions** mà không phải gán cùng UID. Nhưng thao tác tạo file mới có thể còn phụ thuộc group của directory cha hoặc setgid bit, không chỉ primary GID.

## 5. Sơ đồ xác định quyền truy cập ở mức cơ bản

```mermaid
flowchart TD
    A["Process yêu cầu mở / ghi / chạy file"] --> B["Xác định credentials\nEUID/EGID, groups; Linux: FSUID/FSGID"]
    B --> C["Kiểm tra khả năng đi xuyên đường dẫn"]
    C -->|Không đạt| X["Từ chối truy cập"]
    C -->|Đạt| D{"Cơ chế quyền áp dụng?"}
    D -->|DAC cơ bản| E{"Process khớp owner UID?"}
    E -->|Có| F["Xét owner bits"]
    E -->|Không| G{"Khớp group phù hợp?"}
    G -->|Có| H["Xét group bits"]
    G -->|Không| I["Xét other bits"]
    D -->|ACL / policy / capability| J["Áp các quy tắc bổ sung\nphụ thuộc hệ điều hành"]
    F --> K["Kết quả còn chịu mount/MAC và điều kiện khác"]
    H --> K
    I --> K
    J --> K
```

Sơ đồ là **mô hình tư duy**, không phải giả lập tất cả nhánh kernel. Trên Linux còn có POSIX ACL, capabilities, security modules, namespace và đặc thù filesystem. Không suy “owner bit cho phép là chắc chắn thao tác thành công” nếu mount read-only hoặc có policy khác chặn.

## 6. Xem danh tính bằng `id`

Lệnh phổ biến:

```sh
id
```

Ví dụ output:

```text
uid=1050(deploy) gid=1050(deploy) groups=1050(deploy),2200(reports)
```

Trong các triển khai `id` phổ biến, các tùy chọn sau giúp xem từng phần:

```sh
id -u          # effective user ID
id -ru         # real user ID
id -g          # effective group ID
id -rg         # real group ID
id -G          # các group IDs theo hợp đồng của tiện ích
id -un         # tên user tương ứng với effective UID
id -gn         # tên group tương ứng với effective GID
```

Đa số shell thông thường có real và effective IDs bằng nhau. Khi chạy chương trình setuid, tool nâng quyền hoặc đổi credentials, các giá trị có thể khác.

### Ghi chú portability

Cú pháp `id -ru`, `id -rg` và các tùy chọn `-r`, `-n` phổ biến trên GNU/BSD và được chuẩn hóa trong các phạm vi POSIX thích hợp, nhưng kết quả hiển thị/độ hỗ trợ cụ thể vẫn nên kiểm thử trên OS đích. Trong script tự động, nên lấy **giá trị số** khi cần so sánh ID; đừng parse tên khi có thể dùng numeric output trực tiếp.

## 7. `whoami` không trả lời tất cả câu hỏi về quyền

Thử:

```sh
whoami
```

Trên các hệ phổ biến, lệnh này hiển thị **tên người dùng hiệu lực** (*effective user name*), gần với:

```sh
id -un
```

Nó **không** nói hết:

- Real UID có khác effective UID không.
- Process có supplementary groups gì.
- Có capabilities đặc biệt nào.
- Linux process có FSUID khác EUID không.
- Đang ở user namespace nào.
- Quyền truy cập path cụ thể có bị ACL/MAC/mount từ chối không.

Khi debug `Permission denied`, sử dụng `id` và kiểm tra path thường hữu ích hơn chỉ ghi `whoami`.

## 8. Real UID và effective UID khác nhau thế nào?

Một process Unix-like có thể có nhiều giá trị liên quan danh tính user.

**Real UID (RUID)** thường gắn với nguồn gốc/định danh thực của process và tham gia một số quyết định về quản lý process hoặc credentials.

**Effective UID (EUID)** là một trong các credentials chính dùng cho kiểm tra quyền và đặc quyền theo cơ chế OS. Linux còn có **filesystem UID (FSUID)** phục vụ những kiểm tra quyền filesystem cụ thể.

Trong phiên shell bình thường:

```text
RUID = EUID = UID của tài khoản đang chạy shell
```

Nhưng khi thực thi một executable có setuid, hoặc một chương trình đặc quyền chủ động đổi credentials:

```text
RUID và EUID có thể khác
```

**Không suy `sudo` luôn tạo ra RUID khác EUID**. Chính sách và cách chương trình khởi chạy có thể làm các ID trở nên bằng nhau hoặc khác nhau; hãy **đo process đang chạy**, không đoán từ lệnh cha.

## 9. Saved set-user-ID và saved set-group-ID

Nhiều hệ POSIX/Linux hỗ trợ **saved set-user-ID** và **saved set-group-ID**. Chúng lưu thông tin cần thiết để một số chương trình có thể thay đổi qua lại giữa các identity được cho phép trong vòng đời process.

Ví dụ về nguyên tắc:

1. Một executable có privilege đặc biệt được exec.
2. Chương trình thực hiện một thao tác cần credential phù hợp.
3. Nó có thể hạ **effective ID** theo thiết kế.
4. Tùy API, saved ID và chính sách, nó có thể hoặc không thể lấy lại credential trước đó.

### Điều quan trọng cho shell script

- Đừng tự triển khai logic nâng/hạ quyền bằng cách sửa biến môi trường.
- `UID=0` trong một biến shell **không** đổi kernel credentials.
- `id -u` chỉ hiển thị effective UID thông thường, không phải toàn bộ saved IDs.
- Việc đổi credentials là API của OS/process và phải được xử lý bởi chương trình được thiết kế cho mục đích đó.

**Saved ID là khái niệm về process credentials**, không phải quyền sở hữu của file trên đĩa.

## 10. Real GID, effective GID và supplementary groups

Tương tự UID, GID có nhiều vai trò:

- **Real GID (RGID)**.
- **Effective GID (EGID)**.
- **Saved set-group-ID** ở các hệ có hỗ trợ.
- **Supplementary groups** do process mang theo.

Một user có thể có nhiều group nhưng chỉ một EGID tại một thời điểm. Đối với kiểm tra file theo group, hệ thống có thể xét EGID và danh sách supplementary groups.

### Ví dụ

```text
Process:
  effective UID = 1050
  effective GID = 1050
  supplementary groups = [2200, 2300]

File:
  owner UID = 2000
  group GID = 2200
  mode = 0640
```

Ở mô hình DAC cơ bản, nếu process không khớp owner nhưng nằm trong group `2200`, group read bit cho phép **đọc file** nếu các điều kiện path, ACL, mount và policy khác cũng cho phép.

## 11. Group membership của process là trạng thái đã nhận

Sau khi quản trị viên thêm user vào một nhóm, process đã chạy từ trước **không nhất thiết tự cập nhật supplementary group list**.

Vì vậy có thể gặp tình huống:

```text
/etc/group hoặc directory service đã đổi
nhưng terminal/daemon cũ vẫn giữ groups cũ
```

**Không có mâu thuẫn**: quyền của process phụ thuộc credentials nó hiện mang. Để process mới nhận group list cập nhật, có thể cần **login session mới**, tái khởi động dịch vụ hoặc cơ chế chuyên dụng như `newgrp` trong tình huống phù hợp.

### Điều không nên làm

- Không tự ý sửa `/etc/group` để khắc phục lỗi trong một lab.
- Không giả định đóng/mở **tab** terminal luôn đủ nếu terminal cha vẫn mang nhóm cũ.
- Không sửa file permissions thành world-writable vì process chưa nhận group membership.
- Đừng nhầm output `id username` tra cơ sở dữ liệu người dùng với `id` của **process hiện tại**.

## 12. `id user` khác `id` của process hiện hành

Trên một số hệ:

```sh
id
```

mô tả credentials của caller.

Trong khi:

```sh
id someuser
```

tra cứu thông tin danh tính và membership của **tài khoản được nêu**, theo NSS và cấu hình hiện tại.

Hai câu hỏi khác nhau:

1. “Process này **đang mang groups nào**?”
2. “Cơ sở dữ liệu tài khoản **đang ghi nhận user này thuộc nhóm nào**?”

Không dùng output của câu hỏi thứ hai để suy rằng một service đã chạy nhiều ngày chắc chắn nhận được group membership mới nhất.

## 13. `groups` và danh sách nhóm

Một số hệ hỗ trợ:

```sh
groups
```

hoặc:

```sh
id -G
id -nG
```

để hiển thị nhóm theo số hoặc tên.

### Giới hạn

- `groups` có thể là chương trình ngoài hoặc shell builtin tùy môi trường.
- Kết quả khi có **tên người dùng làm đối số** có thể tra dữ liệu tài khoản, khác nhóm process hiện tại.
- Tên group có thể không resolve được dù số GID vẫn tồn tại.
- Group membership không tự chứng minh **file access** nếu directory path thiếu search permission hoặc ACL khác.

Trong script cần quyết định một nhóm cụ thể, tránh grep một substring tên group từ chuỗi output; cần kiểm tra **entry/group ID đầy đủ** và các ràng buộc quyền khác.

## 14. Tên user/group và bộ tra cứu NSS

Trên Linux và nhiều Unix-like, tên người dùng và nhóm có thể được resolve qua cơ chế **Name Service Switch (NSS)**, không chỉ từ file cục bộ.

Những nguồn thường gặp:

- `/etc/passwd`.
- `/etc/group`.
- LDAP hoặc directory service.
- SSSD, NIS hoặc các provider khác tùy hệ thống.

Vì thế, **không đọc riêng `/etc/passwd` rồi kết luận mọi user đều nằm ở đó**. Cũng không giả định thiếu tên tương ứng nghĩa UID không tồn tại trong inode/credentials.

### Công cụ chỉ đọc tùy chọn

Trên hệ Linux có `getent`:

```sh
getent passwd
getent group
```

Những lệnh này có thể in nhiều dữ liệu; không ghi toàn bộ output vào log công khai nếu chứa thông tin nội bộ. Với tài khoản cụ thể, có thể dùng key được cấp phép:

```sh
getent passwd 1050
```

`getent` không bắt buộc tồn tại trên mọi Unix-like. Nếu không có, hãy sử dụng công cụ truy vấn identity chính thức của nền tảng đó.

## 15. File owner và group owner là metadata số

Lệnh quan sát:

```sh
ls -l some-file
```

Ví dụ:

```text
-rw-r----- 1 deploy reports 2718 Dec  4  some-file
```

Trường `deploy` và `reports` thường là tên hiển thị được resolve từ **owner UID/GID số** lưu trong metadata filesystem.

Dùng:

```sh
ls -ln some-file
```

để xem owner/group bằng **số**, ví dụ:

```text
-rw-r----- 1 1050 2200 2718 Dec  4  some-file
```

Hai cách hiển thị cùng một đối tượng có thể khác do hệ thống phân giải tên. Khi chuyển disk giữa máy, UID/GID **không được tự động dịch theo tên** trừ khi lớp filesystem hoặc công cụ chuyển dữ liệu có cơ chế ánh xạ riêng.

## 16. Phân tích `ls -l` và mode bits

Ví dụ:

```text
-rwxr-x--- 1 deploy reports 9180 Dec  4  deploy.sh
```

Phần đầu:

```text
-  rwx  r-x  ---
|   |    |    |
|   |    |    +-- Other
|   |    +------- Group
|   +------------ Owner
+---------------- File type (regular file)
```

Quyền truyền thống chia thành **ba nhóm ba bit**:

| Loại | Owner | Group | Other |
| --- | --- | --- | --- |
| Read (`r`) | Có/không | Có/không | Có/không |
| Write (`w`) | Có/không | Có/không | Có/không |
| Execute (`x`) | Có/không | Có/không | Có/không |

`rwxr-x---` là **0750** trong biểu diễn octal. Nhưng quyền thực tế còn chịu ACL, permission của thư mục cha, mount, security policy và đặc quyền.

## 17. Quyền theo số: `4`, `2`, `1`

Mỗi bộ ba bit có thể biểu diễn bằng số octal:

| Ký tự | Giá trị |
| --- | --- |
| `r` | 4 |
| `w` | 2 |
| `x` | 1 |
| Không có quyền | 0 |

Ví dụ:

```text
7 = 4+2+1 = rwx
6 = 4+2   = rw-
5 = 4+1   = r-x
4 = 4     = r--
0 = 0     = ---
```

Một số ví dụ phổ biến:

- `0644`: owner đọc/ghi; group và other chỉ đọc.
- `0600`: owner đọc/ghi; group và other không có quyền.
- `0750`: owner `rwx`; group `r-x`; other `---`.
- `0700`: chỉ owner có quyền `rwx`.

**Số `0644` không chứa thông tin về UID/GID chủ sở hữu**; phải xem thêm owner/group và credentials của process.

## 18. Quyền trên file không giống quyền trên directory

| Bit | Với regular file | Với directory |
| --- | --- | --- |
| `r` | Đọc nội dung file theo điều kiện khác. | Đọc danh sách tên entry trong directory. |
| `w` | Ghi/sửa nội dung file, phụ thuộc flags/mount. | Tạo, xóa hoặc đổi tên entry **khi kết hợp quyền search/execute** và policy phù hợp. |
| `x` | Cho phép thực thi file như chương trình/script qua cơ chế phù hợp. | **Search/traverse**: đi qua directory và tra cứu entry đã biết. |

### Lỗi trực giác rất thường gặp

Một user có thể **đọc file** theo mode bits nhưng vẫn không mở được, vì thiếu `x` trên directory cha.

Ngược lại, một user có thể có `x` trên directory nhưng không có `r`: nếu **biết tên entry**, có thể tra cứu/truy cập theo quyền của entry, nhưng không thể liệt kê đầy đủ tên trong directory chỉ nhờ `x`.

**Không xem `x` trên directory là “cho phép chạy mọi file nằm trong directory đó”.** Nó là quyền đi xuyên/tra cứu tên.

## 19. Đường dẫn cần quyền search ở mọi cấp

Giả sử cần mở:

```text
/srv/reports/2026/summary.txt
```

Process phải có quyền tương ứng để **đi qua** các directory thành phần:

```text
/
└── srv
    └── reports
        └── 2026
            └── summary.txt
```

Ngay cả khi `summary.txt` có `0644`, process có thể bị `EACCES` nếu không có search permission ở `/srv/reports` hoặc `/srv/reports/2026`.

### Kiểm tra có phạm vi

```sh
ls -ld /srv /srv/reports /srv/reports/2026
ls -l /srv/reports/2026/summary.txt
```

Đây là ví dụ **chỉ đọc**, nhưng những path này không bắt buộc tồn tại. Nếu thiếu quyền liệt kê, `ls` có thể thất bại ngay tại directory cha. Trên Linux có `namei -l` để xem từng thành phần path khi công cụ được cài đặt:

```sh
namei -l /srv/reports/2026/summary.txt
```

`namei` không phải tiện ích POSIX có trên mọi Unix-like; nếu không có, kiểm tra từng directory theo quyền được cấp.

## 20. Quyền đọc directory và tra cứu tên có thể khác nhau

Một directory chỉ có quyền `x` cho một nhóm:

```text
d--x--x---
```

Những process phù hợp có thể **đi xuyên** và tra cứu tên đã biết, nhưng không thể liệt kê tên theo yêu cầu chỉ cần quyền `r`.

Ngược lại, có quyền `r` nhưng không `x` có thể cho phép liệt kê tên ở một số thao tác, nhưng không cho phép truy cập thuộc tính/nội dung entry đã biết theo cách bình thường.

### Ví dụ suy luận

- `ls directory` có thể liệt kê tên hoặc báo lỗi từng entry tùy bit và options.
- `cat directory/known.txt` phụ thuộc `x` trên directory **và** `r` trên file.
- `touch directory/new.txt` cần quyền tạo entry trên directory và điều kiện khác.
- `rm directory/file.txt` chủ yếu dựa vào quyền **directory chứa entry**, không dựa đơn thuần vào `w` của nội dung file.

Đây là lý do không thể đọc một dòng quyền file rồi kết luận đầy đủ nguyên nhân lỗi.

## 21. Xóa/đổi tên file thường xét quyền của directory

Trong mô hình Unix permission truyền thống:

- `write` trên regular file cho phép sửa nội dung file theo điều kiện.
- **Unlink/rename** thay đổi entry trong directory cha; do đó phụ thuộc quyền trên **directory** và policy như sticky bit.

Ví dụ:

```text
Directory: drwxrwx---  owner=alice group=team
File:      -r--r--r--  owner=bob   group=team
```

Một user trong `team` có `w+x` trên directory có thể được phép xóa/đổi tên entry dù bản thân file không có `w` cho họ, **nếu không bị sticky bit, ACL, immutable flag, mount hoặc các quy tắc khác chặn**.

### Tác động vận hành

- `chmod 444 file` không tự bảo vệ file khỏi việc bị xóa từ directory writable.
- Muốn bảo vệ cấu trúc output, phải quản lý **directory permissions** và ownership.
- Trên shared directory, cân nhắc sticky bit hoặc cơ chế lưu trữ riêng.

## 22. Thứ tự owner/group/other trong DAC cơ bản

Giả sử:

```text
File:
  owner UID = 1050
  group GID = 2200
  mode = 0640
```

Process:

```text
effective UID = 1050
groups = [2200]
```

Trong mô hình mode bits truyền thống, process **khớp owner** trước nên owner bits được dùng cho phép kiểm tra. Không “cộng” quyền group vào owner chỉ vì process đồng thời nằm trong group của file.

Một ví dụ đặc biệt:

```text
File mode = 0040
owner UID = 1050
group GID = 2200
```

Owner không có bit `r`, group có `r`. Nếu caller vừa là owner UID `1050` vừa thuộc group `2200`, **owner match** có thể khiến request đọc bị từ chối theo DAC cơ bản; group read không tự bổ sung quyền cho owner.

**Điểm cốt lõi:** Không cộng tất cả cột quyền của những nhóm process tham gia. Đánh giá đúng nhánh và cơ chế ACL liên quan.

## 23. POSIX ACL bổ sung điều kiện cho mode bits

Nhiều hệ Linux và một số Unix-like hỗ trợ **Access Control Lists (ACL)** ngoài ba bộ bit owner/group/other.

ACL có thể gán quyền cho:

- Chủ sở hữu file.
- User có tên/UID cụ thể.
- Group chủ sở hữu.
- Group bổ sung cụ thể.
- Other.
- ACL mask giới hạn quyền hiệu lực của một số mục.

Trên Linux có công cụ tùy chọn:

```sh
getfacl -- file.txt
```

Output có thể giống:

```text
user::rw-
user:reviewer:r--
group::r--
mask::r--
other::---
```

Đây chỉ là **ví dụ minh họa**, không cần chỉnh ACL để học. `getfacl` không bắt buộc có trên mọi máy hoặc filesystem.

## 24. ACL mask và chữ “effective”

Một ACL có thể chứa:

```text
user:reviewer:rwx
mask::r--
```

Trong hệ POSIX ACL trên Linux, named user entry bị mask hạn chế, nên quyền hiệu lực của `reviewer` từ entry này có thể chỉ còn **read**.

`getfacl` có thể hiển thị chú thích như:

```text
user:reviewer:rwx  #effective:r--
```

### Vì sao dễ chẩn đoán sai?

- Người học nhìn thấy `rwx` trong ACL entry rồi nghĩ user có đủ quyền.
- Nhưng mask có thể giới hạn quyền thực tế.
- `ls -l` thường thêm dấu `+` sau mode khi có ACL mở rộng; các trường hợp hiển thị khác nhau theo OS/tool.
- Group permission bits hiển thị ở `ls -l` có thể phản ánh **ACL mask** thay vì chỉ entry `group::` theo quy tắc ACL trên Linux.

**Hai nghĩa của “effective” cần tách:** *effective UID/GID* thuộc **process identity**, còn *effective permissions sau ACL mask* là **kết quả xét quyền của ACL entry**.

## 25. ACL không bỏ qua search permission của directory cha

Giả sử ACL trên file cho phép named user `reviewer` đọc, nhưng một directory cha không cho phép user đó traverse.

Kết quả: user vẫn có thể không mở được file.

Để debug:

1. Xác định EUID/EGID và groups của process.
2. Xác định owner/group/mode/ACL của **file đích**.
3. Kiểm tra các directory cha.
4. Kiểm tra ACL mask của đường dẫn liên quan.
5. Kiểm tra mount, MAC và điều kiện ngoài DAC.

**Không “chữa” bằng cách mở ACL toàn bộ directory tree** nếu chưa xác minh nhánh quyền thiếu.

## 26. `umask`: tạo file mới chứ không đổi owner đang có

`umask` là mặt nạ quyền mặc định khi process tạo file/directory bằng các API thông thường.

Quan sát:

```sh
umask
umask -S
```

Trong nhiều shell, ví dụ:

```text
0022
```

Nếu chương trình yêu cầu mode cơ sở:

```text
regular file: 0666
directory:    0777
```

thì sau khi áp `umask 0022`, mode phổ biến có thể là:

```text
regular file: 0644
directory:    0755
```

### Giới hạn

- Đây là ví dụ cho lời gọi tạo file thông thường, **không phải cam kết của mọi ứng dụng**.
- Chương trình có thể yêu cầu mode hạn chế hơn, ví dụ `0600`.
- Default ACL trên directory cha có thể ảnh hưởng mode/ACL tạo mới theo luật filesystem.
- `umask` không tự thay UID/GID owner.
- `umask` không tự sửa file đã tồn tại.

Một file `0644` không chứng minh người dùng có `umask 0022`; phải xem cả mode được chương trình yêu cầu.

## 27. `umask` là trạng thái process, cần cân nhắc khi source script

Nếu gõ:

```sh
umask 077
```

trực tiếp trong shell đang dùng, các file/directory mới do shell và child process tạo sau có thể nhận quyền hạn chế hơn theo điều kiện.

Điều này có thể hữu ích cho job xử lý dữ liệu bí mật, nhưng không nên thay `umask` **vô điều kiện trong file được source** mà không giải thích, vì nó ảnh hưởng các thao tác khác của phiên.

Một cách tránh thay đổi terminal hiện tại là chạy script trong **shell con**:

```sh
sh -c '
    umask 077
    printf "umask in child: "
    umask
'
```

Process cha giữ `umask` của mình. Nhưng script đó cũng phải hiểu permissions của những file đã tạo và bảo vệ đường dẫn đầu ra trước race.

## 28. Owner/group của file mới do đâu mà có?

Với file mới được tạo, owner UID thường được gán theo **credential của process tạo file** (trên Linux, filesystem UID là một yếu tố quan trọng). Group GID của file mới có thể phụ thuộc:

- Effective/filesystem GID của process.
- **Setgid bit trên directory cha**.
- Quy tắc filesystem/mount, ví dụ group-inheritance policy.
- Default ACL hoặc chính sách khác ở lớp filesystem.

### Sai lầm phổ biến

“User `deploy` thuộc group `reports`, nên mọi file user đó tạo đều có group `reports`.”

**Không đúng chung.** Thuộc nhóm bổ sung thường giúp **truy cập** file của nhóm, nhưng group owner của file mới thường lấy từ nhóm được chọn theo rule tạo file/directory, không tự chọn mọi supplementary group.

## 29. Setgid bit trên directory giúp chia sẻ group

Một thư mục dự án có thể được cấu hình:

```text
drwxrws--- owner=alice group=project
```

Ký tự `s` ở vị trí execute của **group** cho biết setgid bit được bật khi group execute bit cũng được bật.

Trên nhiều Unix-like, file và subdirectory mới tạo dưới directory setgid có thể thừa hưởng **group owner của directory cha**, giúp nhiều thành viên nhóm cộng tác.

Ví dụ về ý tưởng:

```text
project/               owner=alice group=project mode=2770
project/report.csv      owner=bob   group=project
```

### Không coi setgid là “bật toàn quyền”

- File mới còn chịu `umask`, mode yêu cầu và default ACL.
- Không tự bảo đảm mọi người trong group có quyền ghi file mới.
- Không vượt qua thiếu search permission ở directory cha.
- Người ngoài group không tự được truy cập.
- Các filesystem khác nhau có thể có chi tiết inheritance khác.

Dùng setgid directory theo chính sách của thư mục cộng tác, không gán trên toàn cây hệ thống tùy tiện.

## 30. Setuid bit trên executable

Với một **executable file** thích hợp, setuid bit có thể khiến process được khởi chạy với **effective UID** tương ứng owner của file theo cơ chế hệ điều hành.

Ví dụ mode hiển thị:

```text
-rwsr-xr-x 1 root root ... trusted-helper
```

Chữ `s` ở vị trí owner execute phản ánh setuid bit khi owner execute bit bật.

### Tại sao đây là chủ đề bảo mật quan trọng?

Một executable đặc quyền có thể thao tác với quyền không giống user ban đầu, do đó:

- Code phải được review và thiết kế cẩn thận.
- Không tin dữ liệu từ argv/env/PATH/CWD.
- Tránh gọi shell và xây command string không tin cậy.
- Hạn chế quyền và hạ quyền theo API được kiểm chứng.
- Không chạy executable setuid từ thư mục không đáng tin.

**Không thực hành tạo file setuid-root** trong bài này. Chỉ quan sát file đã có quyền đọc metadata, không nâng đặc quyền.

## 31. Setuid trên shell script không phải cách nâng quyền đáng tin

Trên Linux và nhiều môi trường Unix hiện đại, setuid bit của **interpreted script** không hoạt động như người mới học kỳ vọng; kernel thường bỏ qua setuid cho script theo cơ chế an toàn tương ứng.

Vì vậy:

```text
chmod u+s helper.sh
```

không phải một phương pháp portable/an toàn để chạy script với quyền owner. Nó còn có thể tạo hiểu nhầm hoặc rủi ro khi file được thực thi qua những wrapper khác.

Nếu script cần làm một thao tác có đặc quyền:

- Thiết kế chức năng tối thiểu.
- Dùng `sudo` với policy kiểm soát rõ command/user.
- Cân nhắc service/API hoặc privileged helper được thiết kế và kiểm toán phù hợp.
- Không dùng wildcard sudoers hoặc setuid-script workaround để mở rộng quyền tùy tiện.

## 32. Setgid trên executable khác setgid trên directory

Hai ngữ cảnh cần phân biệt:

| Đối tượng | Setgid có thể ảnh hưởng |
| --- | --- |
| **Executable file** | Effective GID của process khi exec theo rule của OS. |
| **Directory** | Group owner của file/subdirectory mới và cơ chế kế thừa group tùy hệ. |

Cùng tên “setgid” nhưng **mục đích và rủi ro khác nhau**. Đừng lấy ý nghĩa setgid directory để suy rằng nó sẽ “chạy script bằng group đó” khi source một file.

### Khi source shell file

```sh
. './helpers.sh'
```

file được thực thi **trong shell hiện tại** về mặt shell code, không exec một executable setgid mới. Nó không tự đổi kernel credentials chỉ vì metadata setgid của file.

## 33. Sticky bit trên directory chung

Một directory chia sẻ thường được thấy:

```text
drwxrwxrwt ...
```

Chữ `t` ở vị trí other execute phản ánh **sticky bit** khi other execute bật. Trên Linux và nhiều Unix-like, sticky bit trên directory có thể hạn chế việc **xóa/đổi tên entry** bởi user không phải owner file/owner directory hoặc không có đặc quyền phù hợp, dù directory writable bởi nhiều người.

Ví dụ quen thuộc là các thư mục tạm public do hệ thống quản lý.

### Sticky bit không làm gì?

- Không mã hóa nội dung.
- Không tự cấp quyền đọc file.
- Không thay owner UID/GID.
- Không ngăn owner file tự sửa nội dung nếu có quyền ghi.
- Không thay kiểm tra quyền `w+x` của directory.
- Không tự ngăn mọi kiểu race hoặc symlink attack.

**Không tạo directory world-writable rồi chỉ dựa vào sticky bit** để bảo vệ dữ liệu nhạy cảm. Với job bí mật, dùng directory riêng `0700` theo chính sách an toàn.

## 34. Chữ `s`, `S`, `t`, `T` trên `ls -l`

Một số ký tự đặc biệt được hiển thị ở vị trí execute:

| Ký tự | Ý nghĩa thường gặp |
| --- | --- |
| `s` ở owner execute | Setuid và owner execute cùng bật. |
| `S` ở owner execute | Setuid bật, owner execute không bật. |
| `s` ở group execute | Setgid và group execute cùng bật. |
| `S` ở group execute | Setgid bật, group execute không bật. |
| `t` ở other execute | Sticky bit và other execute cùng bật. |
| `T` ở other execute | Sticky bit bật, other execute không bật. |

Ví dụ mode đặc biệt:

```text
-rwsr-xr-x
drwxrws---
drwxrwxrwt
```

Không đánh đồng `S` với quyền thực thi. **Chữ hoa thường báo bit đặc biệt bật nhưng bit execute tương ứng tắt.**

## 35. `chmod`: thay mode, không thay owner

Trong thư mục do bạn sở hữu, các lệnh như:

```sh
chmod 600 private.txt
chmod 700 private-dir
```

có thể thay mode của file/directory được chỉ định theo quyền hiện có.

**Không chạy các câu này trên đường dẫn hệ thống hoặc file của người khác** để “thử phép”. Một thay đổi mode có thể cắt quyền của service/ứng dụng đang hoạt động.

### Phân biệt tác dụng

- `chmod`: thay **permission/mode bits**.
- `chown`: thay owner UID và có thể group owner theo cú pháp.
- `chgrp`: thay group owner theo quyền và chính sách.
- `umask`: ảnh hưởng mode khi **tạo mới**.
- `sudo`: chạy một command trong **credential context khác** theo policy.
- `setfacl`: sửa ACL nếu tiện ích/filesystem hỗ trợ.

Đây là những thao tác khác nhau; không một lệnh nào thay thế hoàn toàn lệnh còn lại.

## 36. `chown` và `chgrp` là thay metadata có quyền kiểm soát

Ví dụ chỉ để hiểu cú pháp:

```text
chown alice:project report.csv
chgrp project report.csv
```

Những thao tác này thay owner/group của file khi người thực hiện **được phép**. Trên nhiều hệ, đổi owner UID cần quyền đặc biệt; user có thể được phép đổi group của file mình sở hữu trong tập nhóm nhất định, tùy OS và policy.

### Điều cần tránh

- Không chạy `sudo chown -R` trên đường dẫn mơ hồ hoặc có symlink không kiểm soát.
- Không `chown` toàn bộ `/var`, `/etc`, home của người khác chỉ vì một service lỗi.
- Không sửa owner file thuộc package manager hoặc service system nếu chưa hiểu hợp đồng.
- Không dùng `chmod 777` để bỏ qua lỗi owner/group.

Hãy tìm **đúng path, UID/GID kỳ vọng và lý do** trước bất cứ thay đổi metadata nào.

## 37. `sudo`: đổi execution context theo policy

`sudo` cho phép thực thi một command với danh tính được chính sách cho phép. Ví dụ chỉ đọc:

```sh
sudo -n -u someuser id
```

Câu lệnh thử `id` dưới user `someuser` **nếu** policy cho phép và không đòi prompt. `-n` yêu cầu non-interactive: nếu cần xác thực tương tác, lệnh thất bại thay vì chờ nhập mật khẩu.

**Không chạy lệnh sudo trong lab nếu bạn chưa được cấp quyền hoặc không cần kiểm tra user khác.** Chủ đề bài học có thể hiểu đầy đủ với `id` của process hiện tại.

### Nguyên tắc không được bỏ qua

- `sudo` là **cơ chế policy**, không phải lệnh “được phép làm mọi thứ”.
- `sudo -u target` không nhất thiết là root; nó chọn user mục tiêu.
- Môi trường `PATH`, `HOME`, current directory và các biến khác có thể bị sudo policy điều chỉnh.
- Process được tạo có credentials thực tế do sudo và OS thiết lập; **đo bằng `id` trong process đó**.
- Thành công khi `sudo` gọi `id` không tự chứng minh truy cập file trên một mount/namespace khác sẽ được cho phép.

## 38. `sudo -n` trong automation

Trong cron, CI, systemd hoặc script chạy headless, prompt mật khẩu có thể làm job treo hoặc thất bại khó hiểu.

Một mẫu kiểm tra có chủ đích nếu policy đã cho phép:

```sh
if sudo -n -u serviceuser id >/dev/null 2>&1; then
    printf 'Non-interactive credential change was permitted\n'
else
    printf 'Cannot use sudo non-interactively for this user\n' >&2
fi
```

Đây chỉ là **kiểm tra khả năng chạy `id`**, không chứng minh một command khác cũng được sudoers cho phép. `sudoers` có thể giới hạn theo **command và arguments**.

### Không làm gì?

- Không tự thêm `NOPASSWD: ALL` vào sudoers.
- Không dùng `echo password | sudo -S` để tự động hóa.
- Không lưu password trong script, argv hoặc log.
- Không thử quyền trên tài khoản không được ủy quyền.

Khi job cần chạy lâu dài dưới service account, hãy xem cấu hình **User/Group của service manager** thay vì khởi chạy toàn bộ script rồi nâng quyền cho nhiều lệnh không cần thiết.

## 39. `su`, `runuser`, login shell và environment

Tùy Unix/Linux distribution, có thể gặp:

```text
su - user
su user
runuser -u user -- command
```

Chúng khác nhau về xác thực, user đích, hành vi môi trường, session/PAM và tính khả dụng. Không phải mọi hệ Unix đều có `runuser`.

### Vì sao cần phân biệt?

Một script chạy qua `su -` có thể nhận environment **gần login session** hơn so với một cơ chế đổi user không-login. `HOME`, `PATH`, `SHELL` hoặc working directory có thể khác, làm script đọc file/config khác.

**Lệnh đổi danh tính không đồng nghĩa tự đổi owner file**. File tạo mới sử dụng credentials process đang chạy tại thời điểm tạo và rule filesystem tương ứng.

Khi debug, ghi cả:

```sh
id
pwd
printf 'HOME=%s\n' "${HOME-}"
```

trong **process thực sự thực hiện tác vụ**, thay vì chỉ kiểm tra shell khởi chạy.

## 40. Danh tính “hiệu lực” và Linux FSUID/FSGID

Linux có **filesystem UID (FSUID)** và **filesystem GID (FSGID)** liên quan những phép kiểm tra quyền filesystem. Trong tình huống thông thường, chúng thường song hành với effective UID/GID, nhưng chương trình có đặc quyền có thể điều chỉnh theo API cụ thể.

Một sơ đồ khái niệm:

```text
Process
  real UID / real GID
  effective UID / effective GID
  saved IDs
  supplementary groups
  Linux: FSUID / FSGID
  Linux: capabilities and other security state
```

Vì vậy:

- `id -u` là phép quan sát **effective UID**, không chứng minh mọi trạng thái FSUID trong kernel.
- Một program đã đổi FSUID có thể có hành vi file access không suy ra chỉ bằng `whoami`.
- **Không tự thay FSUID** chỉ để vượt qua permission error.
- Khi bug liên quan chương trình đặc quyền, xem tài liệu API của process và công cụ debug phù hợp, không chỉ shell output.

Đối với phần lớn shell scripts thông thường, EUID/EGID/groups là điểm khởi đầu đủ tốt để tìm nguyên nhân.

## 41. Linux capabilities: quyền đặc biệt không đồng nghĩa UID 0

Linux phân tách nhiều quyền đặc biệt thành các **capabilities**. Một số capability liên quan kiểm tra DAC bao gồm:

- `CAP_DAC_OVERRIDE`: có thể bỏ qua một số permission checks theo quy tắc của Linux.
- `CAP_DAC_READ_SEARCH`: có thể bỏ qua một số kiểm tra đọc/search directory/file theo phạm vi capability.

Có thêm những capability khác liên quan đổi identity, quản lý file hoặc hệ thống. **Không nên học thuộc capability bằng suy đoán từ tên**; xem man pages của Linux và policy thực tế.

### Hai hệ quả

1. Process **không có UID 0** vẫn có thể có capability nhất định trong hoàn cảnh phù hợp.
2. Process **có UID 0** không bảo đảm có mọi capability trong container hoặc môi trường bị hạn chế.

Lệnh tùy chọn trên Linux:

```sh
getcap some-executable
```

chỉ có ích nếu hệ thống có công cụ và cho phép đọc metadata. Không thực hành gán file capability vào executable thật trong bài này.

## 42. “Root luôn đọc được mọi thứ” là suy luận sai

Trên nhiều hệ Unix-like, UID 0 hoặc quyền phù hợp có thể bỏ qua một số kiểm tra DAC. Nhưng không nên kết luận mọi thao tác chắc chắn thành công.

Những hạn chế khác có thể gồm:

- Mount read-only.
- Linux Security Modules như SELinux/AppArmor.
- Filesystem permissions/ACL và capability sets thực tế.
- User namespaces hoặc container restrictions.
- Filesystem flags (immutable, append-only).
- NFS/root-squash và chính sách server.
- File không tồn tại, path lỗi, quota hoặc hết không gian.
- Một số yêu cầu execute permission có điều kiện riêng.
- Seccomp hoặc hạn chế syscall.

Một script không nên “thử sudo trước” rồi bỏ qua việc xác định **loại lỗi chính xác**. Cấp quyền cao còn làm tăng hậu quả khi thao tác sai file.

## 43. User namespace và UID 0 trong container

Linux có **user namespaces**, cho phép ánh xạ UID/GID bên trong namespace sang UID/GID khác ở bên ngoài.

Ví dụ khái niệm:

```text
Container: UID 0 (root trong namespace)
Host:      UID không đặc quyền được ánh xạ
```

Vì vậy:

```sh
id -u
```

trong container có thể in `0`, nhưng điều đó **không tự chứng minh process có host-root privileges**.

### Hệ quả khi mount volume

- File trên bind mount có owner UID/GID được nhìn qua lớp ánh xạ.
- Một user trong container có thể thấy tên user khác với host.
- Khả năng chown/chmod trên mount còn phụ thuộc user namespace, filesystem và quyền host.
- Nhiều runtime bỏ capabilities hoặc áp seccomp/LSM.
- Docker/Podman/Kubernetes có cơ chế riêng xác định user/group/security context.

Khi debug, ghi **UID/GID trong container** và xác định **mapping/owner trên host** bằng công cụ được ủy quyền.

## 44. Network filesystem và NFS

Trên NFS hoặc network storage, việc kiểm tra quyền có thể liên quan UID/GID, nhóm, ACL và policy của **server**.

Một số cấu hình NFS có **root squash**, ánh xạ request của UID 0 từ client sang danh tính ít đặc quyền trên server. Vì vậy `sudo cat file` ở client vẫn có thể bị từ chối.

### Những câu hỏi đúng

- File nằm trên local filesystem hay network mount?
- Server đang dùng NFSv3, NFSv4 hoặc giao thức khác?
- Danh tính được ánh xạ ra sao?
- User/group IDs nhất quán giữa client và server không?
- Server có ACL/policy khác local mode không?
- Có `root_squash` hoặc policy identity mapping không?

**Không đổi permission hàng loạt ở client** khi vấn đề nằm ở identity mapping phía server.

## 45. Mount options có thể chặn thực thi hoặc ghi

Ngay cả khi file có `0755`, mount có thể có option như:

- `noexec`: hạn chế thực thi file từ mount theo semantics OS.
- `ro`: mount read-only, chặn các thao tác ghi.
- `nosuid`: bỏ qua hoặc hạn chế tác dụng setuid/setgid và một số file capabilities theo OS.
- `nodev`: ảnh hưởng sử dụng device files.

Một process có EUID phù hợp và file mode đúng vẫn có thể bị lỗi vì các option đó.

### Chẩn đoán

Trên Linux có thể tham khảo:

```sh
mount
```

hoặc các công cụ mount-specific; output có thể rất dài. Không cần thay mount options để làm bài.

Chỉ **quan sát** mount liên quan khi được cấp quyền; thay mount policy có thể ảnh hưởng hệ thống đang chạy.

## 46. MAC khác DAC

Các mode bits và POSIX ACL thường được xem là phần của **Discretionary Access Control (DAC)**. Linux còn có thể áp cơ chế **Mandatory Access Control (MAC)** qua SELinux, AppArmor hoặc LSM khác.

Hệ quả:

```text
DAC cho phép
MAC từ chối
→ thao tác vẫn thất bại
```

Một path có `rwx` không tự vô hiệu MAC policy.

### Quy trình thực tế

- Kiểm tra DAC trước bằng identity, path mode, ACL.
- Nếu DAC có vẻ đúng, xem policy/security logs theo quyền được cấp.
- Không vô hiệu SELinux/AppArmor chỉ để “chạy cho được”.
- Phân biệt lỗi policy với lỗi file không tồn tại hoặc mount read-only.
- Chuyển vấn đề tới quản trị viên có trách nhiệm khi cần chỉnh policy.

**Cấp `chmod 777` không giải quyết mọi lỗi MAC**, đồng thời làm yếu DAC không cần thiết.

## 47. `test -r`, `test -w`, `test -x` là kiểm tra tiện lợi, không phải bảo đảm

Trong shell:

```sh
if [ -r "$file" ]; then
    printf 'Looks readable now\n'
fi
```

Các toán tử kiểm tra của shell có thể xem quyền theo cách triển khai hiện tại và OS. Kết quả phản ánh **một thời điểm**, không bảo đảm thao tác mở file ngay sau đó sẽ thành công.

### Tại sao?

- Quyền có thể đổi giữa kiểm tra và mở file.
- File có thể bị đổi sang symlink hoặc đổi target.
- ACL, mount và security policy có thể tác động ở lần mở.
- Process có thể đổi credentials.
- Check implementation có thể dùng real/effective IDs theo cơ chế khác nhau.
- Việc kiểm tra cần `x` trên các directory cha.

Khi cần thao tác thật, **cứ thực hiện thao tác và xử lý lỗi**, thay vì coi check trước là cam kết.

## 48. `access()` và `open()`: nguy cơ TOCTOU

Một mô hình sai trong chương trình:

```text
Check file permission
        ↓
Có vẻ OK
        ↓
Thực hiện thao tác mở/sửa file sau đó
```

Giữa hai bước, metadata hoặc path có thể thay đổi. Đây là **time-of-check-to-time-of-use (TOCTOU)**.

Đặc biệt với chương trình đặc quyền, một attacker có thể lợi dụng việc thay symlink hoặc directory nếu chương trình kiểm tra bằng một path rồi sau đó mở lại path đó theo cách không an toàn.

### Giảm rủi ro

- Mở/tạo bằng API phù hợp và kiểm tra **kết quả của thao tác thật**.
- Sử dụng descriptor-based operations khi cần đảm bảo đối tượng nhất quán.
- Dùng flags chống theo symlink phù hợp với OS/API khi cần.
- Không đặt temporary file có tên dự đoán được trong directory không tin cậy.
- Không dùng shell glob/path động để sửa quyền hoặc xóa file ở nơi có attacker.
- Giảm đặc quyền và chọn directory do process sở hữu.

Bài shell cơ bản chỉ cần hiểu **test trước không thay thế error handling của thao tác thật**.

## 49. Symlink và permission

Trên Linux, permission bits của symbolic link thường không được dùng như quyền truy cập đích theo cách regular file; quyền được kiểm tra trên path/target và các directory liên quan. Trên các Unix khác, chi tiết có thể khác.

Ví dụ:

```text
/current/report.txt -> /archive/2026/report.txt
```

Process cần quyền tra cứu các directory trong đường dẫn phù hợp và đọc **file target**, không chỉ xem metadata link.

### Cạm bẫy shell

- `ls -l link` thường hiển thị metadata **link** và target text.
- Một số công cụ `stat` theo link hoặc target tùy option/nền tảng.
- `chmod`/`chown` với symlink có ngữ nghĩa khác nhau theo OS, options và recursive behavior.
- Không chạy lệnh recursive với input không tin cậy khi có symlink.

Nếu permission error liên quan symlink, xác định **đối tượng thực sự được mở**, chứ không chỉ mode của tên link.

## 50. `stat`: xem metadata bằng số và khác biệt GNU/BSD

Trên GNU/Linux thường dùng:

```sh
stat -c 'uid=%u gid=%g mode=%a type=%F' -- "$file"
```

Lệnh hiển thị owner UID, group GID, permission mode và file type theo format GNU `stat`.

Trên BSD/macOS, cú pháp format thường khác, ví dụ:

```sh
stat -f 'uid=%u gid=%g mode=%Lp' "$file"
```

**Không coi `stat -c` là POSIX portable.** Với ví dụ đa nền tảng cần đơn giản, `ls -ln` hoặc API runtime được lựa chọn thường dễ duy trì hơn, dù output của `ls` cũng có đặc thù theo nền tảng.

### Vì sao số quan trọng?

Khi name service tạm thời lỗi, một file vẫn có UID/GID số. Việc `ls -l` in số thay tên có thể do không resolve được tên; không nhất thiết metadata chủ sở hữu đã mất.

## 51. Quy trình debug `Permission denied`

Một quy trình không sửa dữ liệu:

1. **Xác định command và process thực sự bị từ chối.** Shell, executable trực tiếp, subprocess hay service?
2. **Ghi credentials ở đúng nơi**: `id`, `id -u`, `id -g`, `id -G`.
3. **Kiểm tra đường dẫn tuyệt đối** và current directory.
4. **Xem mode/owner số** của file đích: `ls -ln`.
5. **Kiểm tra các directory cha** và quyền `x`/search.
6. **Xem ACL/mask** nếu filesystem hỗ trợ.
7. **Kiểm tra type thao tác**: đọc file, ghi nội dung, tạo entry, xóa, rename hay execute?
8. **Kiểm tra mount** read-only/noexec/nosuid, container namespace và filesystem server khi phù hợp.
9. **Kiểm tra MAC/capabilities** nếu DAC không giải thích được lỗi.
10. **Sửa đúng phạm vi tối thiểu** sau khi xác định nguyên nhân, có backup và quyền được cấp.

### Điều không nên làm

Không bắt đầu bằng:

```text
sudo chmod -R 777 /some/path
```

Đó là giải pháp phá vỡ ranh giới quyền, có thể ảnh hưởng file khác và vẫn không sửa được mount/MAC hoặc sai identity.

## 52. Lab 1 — Chỉ đọc danh tính tiến trình

Trong terminal Unix-like của chính bạn:

```sh
printf 'Username (effective): '
id -un

printf 'Effective UID: '
id -u

printf 'Real UID: '
id -ru

printf 'Effective GID: '
id -g

printf 'Real GID: '
id -rg

printf 'Groups: '
id -G

printf 'Full credentials: '
id
```

Bài lab chỉ **quan sát**. Không chạy dưới `sudo`; không cần đổi user.

### Câu hỏi quan sát

- RUID và EUID có bằng nhau không?
- RGID và EGID có bằng nhau không?
- Có mấy group IDs trong output?
- `whoami` có thể trả tên tương ứng với `id -un` không?
- Lệnh nào giúp trả **số** để so sánh chính xác?

Kết quả phụ thuộc host/namespace/process, không có một UID bắt buộc phải giống ví dụ trong bài.

## 53. Lab 2 — Tạo thư mục cá nhân với umask riêng

Bài lab sau dùng **shell con** để không thay `umask` của terminal hiện tại và sử dụng `mktemp -d` nếu tool đã có.

```sh
sh -c '
    set -eu
    umask 077

    lab_dir=$(mktemp -d "${TMPDIR:-/tmp}/unix-identity-lab.XXXXXXXX")
    printf "LAB=%s\n" "$lab_dir"

    mkdir "$lab_dir/private-dir"
    : > "$lab_dir/private.txt"

    printf "Owner/group and mode:\n"
    ls -ldn "$lab_dir" "$lab_dir/private-dir"
    ls -ln "$lab_dir/private.txt"

    printf "Process identity:\n"
    id
'
```

### Giới hạn và an toàn

- `mktemp -d` phổ biến trên GNU/BSD nhưng không phải một option/tiện ích POSIX bảo đảm trên mọi hệ.
- Chương trình chỉ tạo file/directory trong **thư mục tạm mới được trả về**; nó không sửa file hệ thống.
- Nếu `mktemp` hoặc permission lỗi, `set -e` có thể kết thúc trước khi mọi output được in.
- Thư mục lab còn lại để người học quan sát; **không tự chạy lệnh xóa đệ quy**.
- Các mode thực tế có thể khác nếu filesystem có default ACL hoặc chính sách riêng.
- Vì shell con có `umask 077`, các đối tượng tạo mới thường chỉ owner truy cập theo các quyền cơ bản.

**Khi dọn lab**, xác minh chính xác directory được tạo và chỉ xóa những file do bạn sở hữu theo quy trình an toàn của môi trường.

## 54. Lab 3 — Quan sát khác biệt file/directory mode

Trong **thư mục lab riêng đã được tạo** ở mục trước, có thể thử:

```sh
# Thay bằng đường dẫn LAB thực tế được lệnh trên in ra.
lab_dir='/tmp/unix-identity-lab.EXAMPLE'

ls -ldn "$lab_dir"
ls -ldn "$lab_dir/private-dir"
ls -ln "$lab_dir/private.txt"
```

`EXAMPLE` là placeholder, **không phải path thật**. Đừng chạy lệnh thay quyền trên file hệ thống.

### Câu hỏi

- File regular có `x` không?
- Directory có `x` để traverse không?
- UID/GID owner của file và directory là bao nhiêu?
- Có giống credentials người đã tạo file không?
- Nếu mode không giống dự đoán, có default ACL không?

Chỉ cần **quan sát** là đủ để học khác biệt cơ bản.

## 55. Lab 4 — Dùng `chmod` chỉ trên file tự tạo

Trong **một thư mục lab bạn sở hữu và đã xác minh đường dẫn**, ví dụ:

```sh
# Đặt đúng đường dẫn lab do bạn tạo, không dùng một đường dẫn hệ thống.
lab_dir='/tmp/unix-identity-lab.EXAMPLE'
```

Sau khi kiểm tra `$lab_dir` là thư mục riêng của bạn, trên file lab:

```sh
chmod 600 "$lab_dir/private.txt"
ls -ln "$lab_dir/private.txt"

chmod 640 "$lab_dir/private.txt"
ls -ln "$lab_dir/private.txt"
```

### Điều cần nhận ra

- `chmod` làm thay **mode bits**, không làm đổi UID/GID owner.
- Nếu file group không phù hợp với một người dùng khác, `0640` chưa chắc cho họ đọc.
- Nếu thiếu `x` trên directory cha, group read trên file không đủ.
- Trên filesystem có ACL, thay mode có thể ảnh hưởng ACL mask.
- `chmod` trên file bạn không sở hữu có thể thất bại; đừng dùng `sudo` để ép chạy bài lab.

**Không sao chép ví dụ này sang path production**. Mục đích là quan sát, không thay chính sách quyền của ứng dụng thật.

## 56. Lab 5 — Chứng minh shell con giữ credentials trong phạm vi riêng

Chạy:

```sh
printf 'Parent identity:\n'
id

printf 'Child identity:\n'
sh -c 'id'
```

Trong trường hợp bình thường, child shell kế thừa danh tính phù hợp từ parent, nên output có thể gần như giống nhau. Đây là **kế thừa credentials của process**, không phải bằng chứng mọi child process luôn giữ EUID nếu executable có setuid hoặc chương trình tự đổi credentials.

### Mở rộng về môi trường

```sh
sh -c '
    printf "Child UID: "
    id -u
    printf "Child CWD: "
    pwd
'
```

Không có lệnh nâng quyền hay thay owner file. Nếu chạy trong container/CI, hãy ghi nhận process identity **ở chính nơi job chạy**, không dùng giả định từ terminal host.

## 57. Lab 6 — Dự đoán quyền dựa trên bảng

Cho thông tin giả định:

```text
Process: euid=2001 egid=2001 groups=[2001,3001]
File:    uid=1001 gid=3001 mode=0640
Parent directories: all searchable
No ACL override, no special capabilities, no MAC/mount denial
```

**Hỏi:** Process có thể đọc file không?

**Đáp án:** Có, trong mô hình DAC cơ bản. Không khớp owner UID `1001`, nhưng supplementary group `3001` khớp file group và group read bit bật.

**Hỏi:** Process có thể ghi file không?

**Đáp án:** Không, vì group write bit của `0640` tắt.

**Hỏi:** Nếu một directory cha thiếu search permission thì sao?

**Đáp án:** Việc đọc file có thể bị từ chối trước khi tới kiểm tra read bit của file.

### Bài học

Đọc permissions đòi hỏi ghép **identity của process + metadata file + quyền path**.

## 58. Ma trận chẩn đoán nhanh

| Triệu chứng | Cần kiểm tra | Không nên kết luận vội |
| --- | --- | --- |
| `whoami` đúng nhưng không đọc được file. | EUID, groups, file owner/mode, ACL, directory `x`, mount/MAC. | “Tên đúng thì permission phải đủ.” |
| User đã thêm vào group nhưng service vẫn lỗi. | Group list của process đã chạy và session/service restart. | “/etc/group cập nhật là mọi process cập nhật.” |
| File mode `0644` nhưng `cat` thất bại. | Directory cha, ACL, NFS, MAC, path/symlink. | “File mode phải đổi thành 777.” |
| `rm` được file read-only. | Directory write+search, sticky bit, owner và policy. | “File không có w thì không xóa được.” |
| Root trong container không `chown` được volume. | User namespace/mapping, capabilities, host mount. | “UID 0 luôn là host root.” |
| `chmod +x` vẫn không chạy được file. | Mount noexec, interpreter/shebang, format, path, MAC. | “Chỉ cần x bit.” |
| File mới không thuộc group bổ sung mong muốn. | EGID, directory setgid, filesystem inheritance. | “Supplementary group tự chọn group owner.” |
| ACL hiển thị `rwx` nhưng thao tác bị chặn. | ACL mask, matching entry, directory và policy khác. | “ACL entry có rwx là đủ.” |
| `sudo -u` chạy khác phiên thường. | Credential context, HOME, PATH, umask, CWD, sudo policy. | “sudo chỉ thay tên hiển thị.” |
| NFS từ chối root. | Server identity mapping, root squash và ACL. | “Host root vượt mọi network policy.” |
| `test -r` thành công, `open` thất bại. | Race, symlink, credential, mount, actual syscall error. | “test trước bảo đảm open.” |

## 59. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| So sánh username nhưng không xem UID. | Nhầm chủ file giữa host/container. | Ghi UID số và namespace. |
| Chỉ dùng `whoami` để đo quyền. | Bỏ qua EGID, groups, ACL/capabilities. | Dùng `id` và metadata path. |
| Đọc `/etc/passwd` như danh sách tất cả account. | Bỏ sót NSS/LDAP. | Dùng identity provider phù hợp. |
| Xem group membership của user thay vì process. | Service dùng nhóm cũ. | Kiểm tra group list của process thực. |
| Cộng owner/group/other bit của cùng file. | Dự đoán sai DAC. | Xét nhánh phù hợp và ACL. |
| Hiểu `x` của directory là chạy executable. | Cấp quyền sai. | Xem `x` directory là search/traverse. |
| Thấy file `0644` rồi bỏ qua parent path. | Không tìm ra EACCES. | Kiểm tra `x` từng directory. |
| `chmod 777` để chữa mọi lỗi. | Mở rộng quyền rủi ro. | Sửa identity/group/mode tối thiểu. |
| Chỉ chỉnh file mode khi lỗi xóa. | Không giải quyết directory write/search. | Xét quyền parent directory/sticky. |
| Dùng `umask` để sửa file cũ. | Không có tác dụng như nghĩ. | `umask` cho object tạo mới. |
| Coi file owner luôn lấy từ effective GID. | Nhầm group owner. | Xét setgid directory/inheritance. |
| Gắn setuid lên `.sh` để nâng quyền. | Không portable, nguy hiểm. | Dùng policy/privileged helper đúng. |
| Coi sticky bit là mã hóa. | Dữ liệu vẫn có thể bị đọc theo quyền. | Dùng directory riêng/ACL phù hợp. |
| Không xem ACL mask. | Named-user entry có quyền khác tưởng. | Dùng `getfacl`, xem effective. |
| Coi UID 0 luôn có mọi quyền. | Lỗi trong container/LSM/mount. | Kiểm tra capabilities/namespace. |
| Sửa permission client để chữa NFS root squash. | Không giải quyết server policy. | Kiểm tra ánh xạ identity phía server. |
| `sudo` toàn bộ script thay vì một thao tác. | Tăng bề mặt tác động đặc quyền. | Least privilege, scope hẹp. |
| Dùng sudo tương tác trong cron. | Treo/hỏng headless job. | `sudo -n` khi policy cho phép. |
| Tin `[ -r ]` là cam kết quyền. | Race và actual open vẫn lỗi. | Thực hiện thao tác, xử lý failure. |
| Ghi log mọi đường dẫn/nhóm nhạy cảm. | Lộ thông tin nội bộ. | Log metadata cần thiết, redaction. |
| `chown -R` từ biến đường dẫn không tin cậy. | Sửa owner ngoài phạm vi. | Xác minh đường dẫn, quyền và phạm vi. |

## 60. Bài tập tự kiểm tra

### Bài 1 — UID là gì?

**Hỏi:** UID là username hay số nhận dạng?

**Đáp án:** UID là **số nhận dạng user**; username là nhãn được hệ thống resolve qua nguồn danh tính.

### Bài 2 — GID

**Hỏi:** Một user có thể có nhiều group IDs không?

**Đáp án:** Có. Process có real/effective GID và có thể có **supplementary groups**.

### Bài 3 — `id -u`

**Hỏi:** `id -u` thường in thông tin nào?

**Đáp án:** **Effective UID** của caller. Dùng `id -ru` nếu cần real UID trong triển khai phù hợp.

### Bài 4 — `whoami`

**Hỏi:** `whoami` cho biết toàn bộ quyền hiệu lực trên file?

**Đáp án:** Không. Nó thường hiển thị tên effective user; còn group, ACL, capabilities, path permissions và policy khác chưa được xét.

### Bài 5 — Supplementary groups

**Hỏi:** Process có EGID 1000, supplementary group 2000, file group 2000 mode 0640. Có thể đọc file không?

**Đáp án:** Trong DAC cơ bản, có group read, nếu directory path/search và các policy khác cho phép.

### Bài 6 — Owner trước group

**Hỏi:** Process vừa khớp owner vừa thuộc group của file. Có cộng hai bộ quyền không?

**Đáp án:** Không theo mode bits DAC cơ bản; owner matching được xét theo nhánh của owner, không cộng group bits.

### Bài 7 — Mode 0640

**Hỏi:** `0640` nghĩa gì?

**Đáp án:** Owner `rw-`, group `r--`, other `---`.

### Bài 8 — Directory `x`

**Hỏi:** `x` trên directory cho phép làm gì?

**Đáp án:** **Search/traverse** để tra cứu entry đã biết và đi qua directory theo điều kiện.

### Bài 9 — Đọc file khi thiếu directory search

**Hỏi:** File `0644` nhưng directory cha không cho process `x`. Có chắc đọc được không?

**Đáp án:** Không. Thiếu search permission ở directory cha có thể làm việc mở file bị từ chối.

### Bài 10 — Xóa file

**Hỏi:** File có `0444` thì user đủ quyền directory có thể xóa nó không?

**Đáp án:** Có thể, vì unlink phụ thuộc chủ yếu quyền **directory chứa entry** và policy như sticky bit, không chỉ `w` của file.

### Bài 11 — `umask`

**Hỏi:** `umask 0022` thường biến mode yêu cầu 0666 thành gì?

**Đáp án:** Thường là `0644`, nếu không có ACL/quy tắc đặc biệt và chương trình yêu cầu đúng `0666`.

### Bài 12 — Setgid directory

**Hỏi:** Lợi ích của setgid trên directory nhóm là gì?

**Đáp án:** Giúp file/subdirectory mới thừa hưởng group owner phù hợp theo semantics filesystem, hỗ trợ cộng tác nhóm.

### Bài 13 — Setuid script

**Hỏi:** Có nên dùng setuid bit trên shell script để chạy root portable không?

**Đáp án:** Không. Linux và nhiều hệ hiện đại không hỗ trợ như cách người mới nghĩ; dùng cơ chế privilege được thiết kế và kiểm soát.

### Bài 14 — Sticky bit

**Hỏi:** Sticky bit trên shared directory có tự cấm mọi user đọc file người khác không?

**Đáp án:** Không. Nó chủ yếu hạn chế xóa/rename entry trong directory; đọc nội dung vẫn dựa trên quyền và policy phù hợp.

### Bài 15 — ACL mask

**Hỏi:** ACL `user:reviewer:rwx`, `mask::r--` có thể cho reviewer quyền gì?

**Đáp án:** Với named-user ACL entry chịu mask trên Linux, quyền hiệu lực có thể chỉ là **read**.

### Bài 16 — `sudo -n`

**Hỏi:** `sudo -n` có lợi thế nào trong automation?

**Đáp án:** Tránh chờ prompt password; nếu cần tương tác, command có thể thất bại rõ ràng. Nó vẫn cần sudoers policy cho phép.

### Bài 17 — Group update

**Hỏi:** Tại sao một service không nhận nhóm mới ngay sau khi thêm user vào group?

**Đáp án:** Process có thể giữ **supplementary groups đã nhận lúc tạo/session**; cần cơ chế tái tạo credentials phù hợp.

### Bài 18 — Container root

**Hỏi:** `id -u` bằng 0 trong container có đồng nghĩa quyền root trên host không?

**Đáp án:** Không. User namespace, capability sets, runtime restrictions và mount có thể giới hạn.

### Bài 19 — NFS root squash

**Hỏi:** Vì sao `sudo` trên NFS client có thể vẫn bị từ chối?

**Đáp án:** Server có thể áp root squash/identity mapping hoặc ACL khiến client UID 0 không có quyền tương ứng.

### Bài 20 — `test -r`

**Hỏi:** `[ -r "$file" ]` pass có bảo đảm `cat "$file"` chạy được không?

**Đáp án:** Không. Có thể có race, symlink/mount/policy/credential thay đổi hoặc khác biệt cách kiểm tra.

### Bài 21 — FSUID

**Hỏi:** FSUID trên Linux là gì?

**Đáp án:** Là một credential dùng cho một số **filesystem permission checks**, thường liên quan nhưng không nhất thiết luôn bằng EUID.

### Bài 22 — `chmod` so với `chown`

**Hỏi:** `chmod 600 report.txt` có chuyển owner của file không?

**Đáp án:** Không. Nó thay mode. `chown` có mục đích đổi owner theo quyền được cấp.

### Bài 23 — `noexec`

**Hỏi:** File có execute bit nhưng mount `noexec` thì có chắc chạy được không?

**Đáp án:** Không. Mount policy có thể ngăn thực thi trực tiếp, ngoài các điều kiện file mode.

### Bài 24 — Lỗi từ ACL/MAC

**Hỏi:** Vì sao `chmod 777` vẫn có thể không giải quyết `Permission denied`?

**Đáp án:** Vì nguyên nhân có thể là ACL/mask, directory cha, mount, MAC, capabilities, namespace hoặc policy phía server.

## 61. Checklist vận hành trước khi đổi quyền

- [ ] Đã xác định **process thật sự** đang bị lỗi, không chỉ shell gọi?
- [ ] Đã ghi effective UID, real UID, effective GID và groups theo nhu cầu?
- [ ] Có nhầm tên user với UID số hoặc user namespace không?
- [ ] File/directory owner UID/GID được kiểm tra bằng số?
- [ ] Đã đọc chính xác owner/group/other mode bits?
- [ ] Đã phân biệt quyền file với quyền directory?
- [ ] Đã kiểm tra search `x` trên các directory cha?
- [ ] Nếu tác vụ xóa/rename, đã kiểm tra parent directory và sticky bit?
- [ ] Nếu file vừa tạo sai group, đã kiểm tra EGID và setgid directory?
- [ ] Đã xác định `umask`, default ACL và create mode khi cần?
- [ ] Đã kiểm tra ACL và mask nếu filesystem hỗ trợ?
- [ ] Có symlink hoặc path có thể thay đổi giữa kiểm tra và sử dụng?
- [ ] Nếu process có quyền đặc biệt, đã xét capabilities/FSUID?
- [ ] Nếu chạy trong container, đã xét UID/GID mapping trên host?
- [ ] Nếu trên NFS, đã xét server policy và root squash?
- [ ] Đã kiểm tra mount `ro`, `noexec`, `nosuid` khi phù hợp?
- [ ] Đã xem MAC/LSM policy nếu DAC không giải thích được?
- [ ] Có tránh dùng `chmod 777` làm lối tắt?
- [ ] Có tránh `chown -R`/`chmod -R` trên path không xác minh?
- [ ] Có dùng least privilege thay vì nâng quyền toàn bộ script?
- [ ] Nếu cần `sudo`, policy có cho phép **command cụ thể** không?
- [ ] Nếu job headless, có tránh prompt tương tác bằng thiết kế đúng?
- [ ] Có xử lý lỗi của thao tác thật thay vì chỉ tin vào `[ -r ]`?
- [ ] Có backup/rollback nếu phải sửa quyền production?
- [ ] Có tránh ghi log thông tin nhận dạng/đường dẫn nhạy cảm quá mức?
- [ ] Đã thử nghiệm trên thư mục tạm **do mình sở hữu** trước khi sửa file thật?
- [ ] Đã xác nhận service/CI chạy trong đúng user/group context sau thay đổi?

## 62. Tài liệu tham khảo

Những tài liệu sau có ích khi cần kiểm tra theo **đúng hệ điều hành và phiên bản**:

1. [POSIX — `id`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/id.html): định danh user/group qua tiện ích.
2. [POSIX — `chmod`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/chmod.html): quyền và mode.
3. [Linux man-pages — `credentials(7)`](https://man7.org/linux/man-pages/man7/credentials.7.html): real/effective/saved IDs và supplementary groups.
4. [Linux man-pages — `path_resolution(7)`](https://man7.org/linux/man-pages/man7/path_resolution.7.html): search/traverse directory, path lookup.
5. [Linux man-pages — `inode(7)`](https://man7.org/linux/man-pages/man7/inode.7.html): owner/group/mode và bit đặc biệt.
6. [Linux man-pages — `acl(5)`](https://man7.org/linux/man-pages/man5/acl.5.html): ACL entries, mask và effective permissions.
7. [Linux man-pages — `capabilities(7)`](https://man7.org/linux/man-pages/man7/capabilities.7.html): quyền đặc biệt theo capability.
8. [Linux man-pages — `user_namespaces(7)`](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): mapping danh tính và quyền trong namespaces.
9. [Linux man-pages — `umask(2)`](https://man7.org/linux/man-pages/man2/umask.2.html): mode mask lúc tạo đối tượng.
10. [Linux man-pages — `access(2)`](https://man7.org/linux/man-pages/man2/access.2.html): kiểm tra quyền và khác biệt so với thao tác thực.
11. [sudo project documentation](https://www.sudo.ws/docs/): chính sách `sudo`, xác thực và môi trường.

**Giới hạn:** Những chi tiết Linux-specific như FSUID, capabilities, user namespaces hoặc cách POSIX ACL hiển thị không phải chuẩn chung của mọi Unix. Với macOS, BSD, Solaris, AIX, NFS và container runtime cụ thể, phải kiểm tra man pages và policy của **hệ đích**. Trong bài lab không cần quyền root để quan sát các nguyên tắc cơ bản.

## 63. Tổng kết

**UID và GID là những định danh số; quyền hiệu lực là kết quả của credentials process, metadata filesystem và chính sách bảo mật ở thời điểm truy cập.** Một username xuất hiện trong prompt không đủ chứng minh process có nhóm hoặc đặc quyền cần thiết. Cần phân biệt real/effective IDs, supplementary groups và, trên Linux khi thích hợp, FSUID/FSGID, capabilities và user namespace.

Với mô hình DAC truyền thống, `owner`, `group`, `other` quyết định quyền `rwx` theo các nhánh phù hợp, nhưng **directory permissions** rất quan trọng: `x` cho phép đi xuyên/tra cứu, `w+x` có thể cho phép tạo hoặc xóa entry, còn `r` cho phép liệt kê tên. File có `0644` vẫn có thể bị từ chối nếu parent directory thiếu search permission. ACL mask, setgid directory, sticky bit, `umask`, mount flags, MAC và NFS policy còn làm bài toán có nhiều điều kiện hơn.

Trong tự động hóa, hãy **đo danh tính ngay trong process thực hiện công việc**, xem UID/GID số của file và từng directory cha, xử lý lỗi của thao tác thật, và chỉ cấp quyền tối thiểu. Không dùng `chmod 777`, `sudo` vô điều kiện hoặc đệ quy thay owner như cách sửa nhanh. Cách làm đúng là chẩn đoán theo **process identity → path traversal → file mode/ACL → filesystem và security policy**, sau đó thay đổi nhỏ nhất trong phạm vi được cho phép và kiểm chứng kết quả.
