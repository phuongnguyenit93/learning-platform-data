# umask và quyền mặc định khi tạo dữ liệu

Một script tạo file cấu hình có chứa thông tin riêng tư. Trên máy A, file mới có quyền `-rw-------` (`0600`), nhưng trên máy B lại thành `-rw-r--r--` (`0644`). Bạn không hề gọi `chmod`. Hoặc một nhóm cùng làm việc trong thư mục chung nhưng người thứ hai không sửa được file vừa được tạo, dù cả hai thuộc cùng nhóm Unix. Một nguyên nhân cần kiểm tra là **umask**: mặt nạ loại bỏ các bit quyền khi tiến trình tạo file hoặc thư mục.

Trong chương **Quyền và danh tính** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giải thích `umask` từ phép tính bit, vòng đời của tiến trình, thư mục chung và thiết kế script an toàn. Đây là phần thiết yếu khi làm chủ Bash, shell startup, đường dẫn, môi trường, pipeline, mã thoát, cấu hình dịch vụ và phân biệt Bash với PowerShell.

**Lưu ý an toàn:** ví dụ có lệnh `umask`, `touch`, `mkdir`, `chmod`, `install` hoặc tạo file là để học cơ chế. Không thử bằng cách thay `umask` của phiên quản trị đang chạy hoặc sửa quyền file thật. Các bài thực hành có thay đổi file phải được thực hiện trong thư mục thử riêng đã được phép; các lệnh chỉ đọc như `umask`, `id`, `stat` có thể quan sát mà không đổi đối tượng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc quyền kiểu Unix `rwx` của **owner, group, others** và chuyển giữa dạng ký hiệu với dạng bát phân.
- Giải thích **umask là mặt nạ loại quyền**, không phải “quyền mặc định” được gán trực tiếp.
- Tính quyền kết quả điển hình bằng công thức `requested_mode & ~umask`, phân biệt base mode thường gặp **`0666` cho file thường**, **`0777` cho thư mục**.
- Phân tích `0022`, `0002`, `0027`, `0077`, `0000` và biết vì sao `umask 077` hay dùng với dữ liệu riêng.
- Quan sát và thay đổi `umask` **trong phạm vi thích hợp**; hiểu khả năng kế thừa khi shell sinh tiến trình con.
- Phân biệt **umask, chmod, owner, nhóm, setgid directory, ACL và default ACL**; nhận ra lúc nào công thức đơn giản không đủ.
- Nêu tác động của shell startup, login session, `sudo`, service manager, container và công cụ ghi file có mode riêng.
- Thiết kế script tạo file/thư mục một cách an toàn, tránh cửa sổ lộ quyền khi tạo xong mới `chmod`.
- Giải thích vì sao Windows ACL và NTFS không có cơ chế POSIX `umask` tương đương hoàn toàn.
- Tự chẩn đoán file mới có quyền khác mong đợi, thực hành với dữ liệu tạm và kiểm tra bằng `stat`/`ls` phù hợp nền tảng.

## 2. Nhắc lại quyền Unix: owner, group, others

Một file thường trên hệ thống POSIX có thể được hiển thị bằng:

```text
-rw-r-----  1 alice dev  ... config.ini
│└─┘└─┘└─┘
│ u  g  o
│
└── Loại đối tượng: "-" là file thường, "d" là thư mục
```

Ba nhóm bit quyền:

| Nhóm | Viết tắt | Ý nghĩa |
| --- | --- | --- |
| **User/Owner** | `u` | Chủ sở hữu file hoặc thư mục |
| **Group** | `g` | Nhóm sở hữu đối tượng |
| **Others** | `o` | Người dùng không thuộc owner hoặc nhóm được áp dụng |

Mỗi nhóm có các quyền cơ bản:

| Bit | Giá trị bát phân | File thường | Thư mục |
| --- | --- | --- | --- |
| `r` (read) | `4` | Đọc nội dung file | Liệt kê tên các mục, khi có điều kiện truy cập phù hợp |
| `w` (write) | `2` | Sửa nội dung file | Thêm/xóa/đổi tên entry, thường cần cả `x` |
| `x` (execute/search) | `1` | Quyền thực thi theo cơ chế file/OS | **Traverse/search**: đi qua thư mục, truy cập mục theo tên |

Ví dụ:

```text
rw- = 4 + 2     = 6
r-x = 4 + 1     = 5
r-- = 4         = 4
--- = 0         = 0

0644 → u=rw-, g=r--, o=r--
0755 → u=rwx, g=r-x, o=r-x
0600 → u=rw-, g=---, o=---
0700 → u=rwx, g=---, o=---
```

Số `0644` được viết theo **bát phân** (octal): `6` là `rw-`, hai chữ số `4` là chỉ đọc. Số `0` ở đầu thường được viết để nhắc đây là mode theo hệ tám; đừng nhầm với số thập phân trong bài toán tiền tệ.

### 2.1. Quyền thư mục không giống quyền file

Một thư mục cần bit **`x` để đi qua đường dẫn** và tìm một tên entry cụ thể; chỉ có `r` không đồng nghĩa bạn truy cập mọi file bên trong. Để tạo/xóa entry trong thư mục, thường cần `w` **và** `x` trên chính thư mục, đồng thời vẫn chịu các ràng buộc khác như sticky bit, ACL và chính sách filesystem.

Vì thế, tạo file `0644` và tạo thư mục `0755` dưới cùng một `umask 0022` là hoàn toàn hợp lý: thư mục cần search/traverse, còn file dữ liệu thông thường không cần được cấp execute.

### 2.2. Quyền theo mode không phải toàn bộ quyết định truy cập

Khi thực thi, OS còn xét **effective UID/GID, supplementary groups, ACL, capabilities, mount options, MAC frameworks** (như SELinux/AppArmor), hệ thống tệp và ngữ cảnh tiến trình. `umask` chỉ tham gia vào **quyền lúc tạo đối tượng** trong những trường hợp hỗ trợ; nó không được dùng để thay thế kiểm soát truy cập hoàn chỉnh.

## 3. umask là gì?

**umask** là *file mode creation mask*: một giá trị liên quan tới tiến trình, chỉ ra các bit quyền nào sẽ **bị loại bỏ** khỏi mode mà chương trình yêu cầu khi tạo đối tượng.

```text
                  Chương trình yêu cầu tạo file
                             mode
                               │
                         Loại các bit
                         có trong umask
                               │
                               ▼
                Quyền khởi tạo được hệ thống xét
                     (nếu không có ACL/mô hình
                      đặc biệt điều chỉnh thêm)
```

Hai cách nghĩ **không đúng**:

- “`umask 022` có nghĩa tạo file với mode `0022`.” **Sai:** `022` là những quyền cần loại bỏ.
- “`umask 000` sẽ làm mọi file mới có quyền `0777`.” **Sai:** `umask` không tự **thêm** bit execute mà chương trình không yêu cầu. Một file thường được yêu cầu với mode `0666` sẽ không vì `umask 000` mà thành executable.

### 3.1. Phép tính bit cơ bản

Trong trường hợp tạo file/thư mục theo mode POSIX thông thường, không có default ACL hoặc cơ chế riêng chi phối, mô hình là:

```text
final_permission_bits = requested_mode & (~umask)
```

Trong đó:

- `requested_mode`: các quyền mà chương trình yêu cầu khi gọi `open(..., mode)`, `creat`, `mkdir(..., mode)` hoặc API tương ứng.
- `umask`: các bit bị loại khỏi `requested_mode`.
- `~`: phép đảo bit.
- `&`: phép AND bitwise.

Để dễ tính trong ba chữ số quyền `rwx`:

```text
Quyền file được yêu cầu:      0666  rw-rw-rw-
Mặt nạ cần loại bỏ:          0022  ----w--w-
Kết quả sau khi loại:        0644  rw-r--r--
```

**Không nên trừ số bát phân bằng số học thông thường** như một quy tắc tổng quát. Vì các bit trùng nhau mới bị loại, phép tính đúng là **AND với phần bù của mask**, không phải `mode - umask` cho mọi tổ hợp.

### 3.2. Bốn chữ số có ý nghĩa gì?

Nhiều shell hiển thị:

```bash
umask
```

thành dạng như:

```text
0022
```

Ba chữ số cuối lần lượt liên quan owner/group/others. Chữ số đầu có thể thể hiện bit đặc biệt trong cách biểu diễn mode. Thực tế tính quyền tạo mới trong bài tập cơ bản thường tập trung **`u/g/o` permission bits**. Các bit **setuid, setgid, sticky** và ngữ nghĩa của chúng cần xét theo loại đối tượng và API, không suy chỉ từ bảng `0666`/`0777`.

### 3.3. umask là thuộc tính của tiến trình, không phải một biến môi trường

Nhiều shell cung cấp `umask` như **shell builtin** vì việc đổi mask phải tác động đến **chính tiến trình shell**, qua đó ảnh hưởng những child processes được tạo về sau.

```text
Parent shell (umask 0022)
        |
        +-- Child A sinh ra, kế thừa 0022
        |
        | [Parent đổi umask thành 0077]
        |
        +-- Child B sinh ra, kế thừa 0077
```

Một tiến trình con **không thể dùng lệnh `umask` thông thường để thay đổi umask của tiến trình cha đã tồn tại**. `umask` cũng không phải biến môi trường mà bạn chỉ cần `export UMASK=...` là mọi chương trình tự hiểu.

## 4. Vì sao thường tính từ file `0666` và directory `0777`?

Nhiều API và chương trình Unix khi tạo đối tượng thông thường **yêu cầu**:

```text
File thường:   0666  → rw-rw-rw- (không yêu cầu x)
Thư mục:       0777  → rwxrwxrwx (cho phép traverse/search)
```

Đây là **requested base mode thường gặp**, không phải cam kết **mọi** chương trình đều gọi tạo file với chính mode đó. Một công cụ có thể yêu cầu `0600` cho file tạm riêng, `0700` cho thư mục tạm hoặc chọn mode cụ thể bằng API/flag.

### 4.1. Với `umask 0022`

```text
File:
   0666 & ~0022 = 0644
   rw-rw-rw-  →  rw-r--r--

Directory:
   0777 & ~0022 = 0755
   rwxrwxrwx  →  rwxr-xr-x
```

Mode này thường phục vụ **cá nhân có quyền ghi**, người khác có quyền đọc/traverse nếu đường dẫn cha cho phép và không có lớp hạn chế bổ sung.

### 4.2. Với `umask 0077`

```text
File:       0666 & ~0077 = 0600
Directory:  0777 & ~0077 = 0700
```

Điều này phù hợp với nhiều **tệp cấu hình riêng, khóa hoặc dữ liệu nhạy cảm**, nhưng chưa đủ nếu nội dung đã bị ghi vào log, lộ qua arguments, gửi mạng hoặc được tạo trước khi mask được thiết lập.

### 4.3. Với `umask 0002`

```text
File:       0666 & ~0002 = 0664
Directory:  0777 & ~0002 = 0775
```

Đây là lựa chọn có thể hỗ trợ **cộng tác nhóm**: group cũng có quyền ghi. Tuy nhiên, quyền group chỉ hữu ích khi **group ownership và membership** đúng; nó có thể gây rủi ro trong những thư mục mà nhóm chứa tài khoản không nên sửa dữ liệu.

### 4.4. Với `umask 0027`

```text
File:       0666 & ~0027 = 0640
Directory:  0777 & ~0027 = 0750
```

Owner có quyền đầy đủ theo base mode, group thường được đọc/traverse nhưng không ghi, others không có quyền. Một file `0640` **không thể tự được đọc** bởi người dùng nhóm nếu đường dẫn thư mục cha không cho traverse.

### 4.5. Với `umask 0000`

```text
File:       0666 & ~0000 = 0666
Directory:  0777 & ~0000 = 0777
```

Đây là cấu hình **rất rộng**, có thể tạo file/dir cho others ghi tùy quyền thư mục cha và hệ thống tệp. Nó **không tự cấp x cho file thường** khi base mode là `0666`; nhưng directory `0777` có thể cho nhiều người tạo/xóa entry. Tránh dùng `0000` để “sửa lỗi permission” mà không phân tích chủ sở hữu, nhóm và bảo vệ dữ liệu.


## 5. Bảng tính nhanh các umask phổ biến

Giả sử chương trình yêu cầu mode `0666` cho file và `0777` cho directory; không có default ACL hay cơ chế tạo mode đặc biệt:

| umask | File mới | Quyền file | Thư mục mới | Quyền thư mục | Tình huống |
| --- | --- | --- | --- | --- | --- |
| `0000` | `0666` | `rw-rw-rw-` | `0777` | `rwxrwxrwx` | Rộng quyền, không phù hợp dữ liệu quan trọng |
| `0002` | `0664` | `rw-rw-r--` | `0775` | `rwxrwxr-x` | Cộng tác nhóm đã tổ chức tốt |
| `0022` | `0644` | `rw-r--r--` | `0755` | `rwxr-xr-x` | Owner ghi, người khác đọc/traverse |
| `0027` | `0640` | `rw-r-----` | `0750` | `rwxr-x---` | Owner và nhóm tin cậy |
| `0077` | `0600` | `rw-------` | `0700` | `rwx------` | Dữ liệu riêng tư |

### 5.1. `umask 077` khác `chmod 077`

`chmod` đổi quyền **của đối tượng đang tồn tại**; `umask` xác định các bit cần loại khi tạo **đối tượng về sau**:

```text
chmod 600 secret.txt    → đổi quyền file đã tồn tại
umask 077               → loại các bit group/others
                          khi tạo đối tượng mới
```

Hai câu lệnh dùng số bát phân nhưng **khác ngữ nghĩa**.

### 5.2. umask không tự đổi file cũ

Giả sử `old.txt` đã có mode `0644`. Sau `umask 0077`, mode của **file cũ** không tự thành `0600`. Chỉ đọc mode khi được phép:

```bash
ls -l old.txt
```

Muốn đổi mode file đã tồn tại cần `chmod` hoặc cơ chế ACL/permission khác với quyền thích hợp. Không nên sửa file thật chỉ để thử.

### 5.3. umask chỉ lọc bit chương trình yêu cầu

Nếu chương trình yêu cầu file mode `0600`, với `umask 0022` kết quả vẫn là `0600` theo phép bit:

```text
0600 & ~0022 = 0600
```

umask **không tự thêm quyền** cho group/others. Nếu app yêu cầu `0640`, `umask 0077` có thể đưa xuống `0600`.
## 6. Đọc và thay umask trong Bash

Trong Bash tương tác, `umask` là **shell builtin**. Để quan sát, không đổi cấu hình:

```bash
umask
```

Ví dụ đầu ra:

```text
0022
```

Tùy shell, có thể in ba hoặc bốn chữ số; chúng thường được hiểu theo **bát phân**. Dạng symbolic dễ đọc:

```bash
umask -S
```

Với mask `0022`, một số shell in:

```text
u=rwx,g=rx,o=rx
```

**Điểm dễ nhầm:** `umask -S` thường mô tả các quyền còn được cho phép theo dạng ký hiệu, không phải những bit bị chặn của `0022`. Dòng `g=rx` cũng **không bảo đảm** file thường có bit execute, vì file có thể chỉ được yêu cầu với mode `0666`.

### 6.1. Thay umask trong chính phiên

```bash
# CÓ TÁC DỤNG tới file/dir tạo sau đó trong shell và child:
umask 077

# Chỉ đọc mask vừa thiết lập:
umask
```

`umask 077` thay mặt nạ của **shell hiện tại** khi dùng như builtin. Nó không đòi quyền Administrator để sửa mask của chính tiến trình, nhưng có thể ảnh hưởng các lệnh tiếp theo trong cùng terminal. Tránh thay umask của phiên đang dùng để vận hành rồi quên hoàn nguyên.

### 6.2. Khoanh vùng bằng subshell

```bash
(
    umask 077
    # Chạy công việc cần tạo dữ liệu riêng ở đây.
    # Ví dụ: my_secure_job
)

# Mask của shell cha vẫn như cũ:
umask
```

Trong Bash, nhóm lệnh `(...)` tạo **subshell environment**. Umask thay bên trong không sửa shell cha. Các đối tượng được tạo trong subshell vẫn tồn tại sau khi subshell thoát; chỉ **trạng thái tiến trình** là tạm thời.

### 6.3. Lưu và khôi phục giá trị

```bash
old_umask=$(umask)

umask 077
# ... công việc đã được kiểm tra ...

umask "$old_umask"
```

Cách này minh họa snapshot/restore, nhưng nếu script dừng bất thường trước dòng cuối, cleanup có thể không chạy. Với script vận hành nên ưu tiên subshell, hoặc thiết kế xử lý lỗi/tín hiệu và `trap` nếu thật sự cần thay umask của shell hiện tại. Một handler cũng chỉ chạy được khi tiến trình **còn cơ hội thực hiện nó**.

### 6.4. `umask -p` và symbolic form

Trong Bash, có thể xem dạng sử dụng lại:

```bash
umask -p
```

Ví dụ:

```text
umask 0022
```

Bash và một số shell hỗ trợ cách đặt symbolic mask thông qua **những quyền được cho phép**; tuy nhiên cú pháp shell khác nhau, nhất là ngoài Unix. Không suy rằng CMD hoặc PowerShell Windows có `umask -p`/`umask -S` như Bash.

### 6.5. `umask` không phải biến môi trường

```bash
export UMASK=077
```

Lệnh trên chỉ tạo hoặc xuất **biến môi trường tên `UMASK`**, không buộc kernel đặt umask tương ứng cho mọi tiến trình. Một ứng dụng cụ thể có thể tự đọc biến do nó định nghĩa, nhưng đây **không phải cơ chế POSIX umask chuẩn**. Cần gọi builtin/API đặt umask ở đúng tiến trình.

## 7. Script an toàn: chọn mask trước khi tạo dữ liệu

Một script có thể đặt umask ở phần khởi đầu trước những lệnh tạo dữ liệu:

```bash
#!/usr/bin/env bash
set -e

# Quyền tạo mới được giới hạn trong process script và child:
umask 077

# Các thao tác ghi dữ liệu nhạy cảm đặt phía sau.
# Không đặt access token thật vào ví dụ hoặc stdout.
```

Mẫu trên chưa tạo file khi chỉ được đọc như tài liệu. Nếu dùng trong script thực, vẫn cần kiểm tra tool ghi file có mode/ACL/logic `chmod` riêng hay không.

### 7.1. Vì sao “tạo xong mới chmod” có khoảng hở?

Thiết kế kém an toàn cho secret:

```bash
# PHẢN DIỆN: không chạy với dữ liệu nhạy cảm:
generate_secret > secret.txt
chmod 600 secret.txt
```

Nếu lúc tạo file có quyền rộng, trong khoảng giữa **create và chmod** người khác có thể đọc dữ liệu. Nếu script lỗi hoặc bị ngắt trước `chmod`, quyền rộng có thể còn tồn tại. Tốt hơn là **chọn umask trước khi tạo** hoặc dùng API tạo file riêng với mode chặt như `0600` và kiểm soát path/race.

```bash
# MẪU Ý TƯỞNG trong môi trường thử:
(
    umask 077
    # generate_secret > secret.txt
)
```

`umask 077` không đủ nếu chương trình tự nới mode sau khi tạo, ghi secret vào log hoặc dùng một path bị người khác kiểm soát.

### 7.2. Shell redirection và mode của file được tạo

```bash
# MẪU CÓ THỂ GHI ĐÈ file, không chạy với dữ liệu thật:
printf '%s\n' 'demo' > output.txt
```

Trong Bash, **shell** thường mở file đích khi xử lý `>` trước khi chạy lệnh. Nếu file **chưa tồn tại**, mode khởi tạo chịu quyền được yêu cầu và umask. Nếu file **đã có**, `>` thường truncate nội dung nhưng **không tái tạo file để áp umask mới**.

Bởi vậy, đừng dùng `>` vào file quan trọng chỉ để xem quyền. Nếu cần thực hành, chọn một tên file mới trong thư mục thử riêng và kiểm tra path trước.

### 7.3. `touch` trên file mới khác file cũ

```bash
touch note.txt
```

Nếu chưa có `note.txt`, `touch` có thể tạo file. Nếu đã tồn tại, `touch` chủ yếu cập nhật timestamps, không tái áp umask để đổi quyền. Một ca thực hành umask phải bảo đảm đối tượng thực sự **được tạo mới**.

### 7.4. `mkdir` và option `-m`

```bash
mkdir new-data
```

Với thư mục mới, requested mode thường là `0777` rồi lọc qua umask. Nhiều implementation `mkdir` hỗ trợ `-m` để yêu cầu mode khác và có thể **điều chỉnh mode sau bước tạo** để đáp ứng option. Khi có `mkdir -m`, ACL/default ACL hoặc quy tắc tool riêng, bảng `0777 & ~umask` **không đủ để bảo đảm mode cuối**. Cần xem mode thực tế.
## 8. Kế thừa umask qua tiến trình

Umask là thuộc tính của **process**, thường được kế thừa khi tạo process con theo mô hình `fork`/`exec` hoặc cơ chế tương ứng:

```text
Login manager
    |
    +--> Bash A (umask 0022)
    |        |
    |        +--> Script A (kế thừa 0022)
    |        |      |
    |        |      +--> Native tool (có thể tự đổi umask)
    |        |
    |        +--> Shell B (kế thừa 0022)
    |
    +--> Phiên/launcher khác (có thể là 0077 hoặc 0002)
```

**Cùng tài khoản không bảo đảm cùng umask** khi hai phiên được tạo bởi launcher, login manager hoặc service khác nhau. Đồng thời, một chương trình con **không sửa umask của tiến trình cha bằng lệnh thông thường**.

### 8.1. Script chạy như tiến trình con không đổi shell gọi

Giả sử một script đáng tin chứa `umask 077`:

```bash
# MẪU khi script.sh thực sự tồn tại và đã được xem code:
umask
./script.sh
umask
```

Nếu `./script.sh` được chạy như một child process, mask của shell cha thường giữ nguyên. Nhưng nếu gọi:

```bash
# CÓ THỂ SỬA umask của shell cha nếu script chứa umask:
. ./script.sh
```

dấu `.` là **source/dot-sourcing trong shell**, khiến lệnh chạy trong shell hiện tại. Không source file chưa được kiểm tra.

### 8.2. Đừng đặt umask qua một pipeline rồi mong tác động tới cha

```bash
# PHẢN DIỆN:
umask 077 | cat
```

Các phần tử pipeline trong Bash thường thực thi ở subprocess/subshell, với ngoại lệ tùy cấu hình như `lastpipe`. Lệnh trên **không phải cách đáng tin** để đặt umask của shell cha; `umask` cũng không phải dữ liệu cần chuyển qua `cat`.

Nếu muốn giới hạn scope, hãy dùng **subshell tường minh**; nếu cần đặt cho shell hiện tại, gọi builtin trực tiếp.

### 8.3. Mỗi create có thể có trạng thái khác

Hai file trong cùng thư mục có thể có mode khác nhau vì:

- Được tạo vào **thời điểm khác** với umask khác nhau.
- Chương trình yêu cầu initial mode `0666`, `0600` hoặc giá trị khác.
- File đã có nên lệnh chỉ ghi đè/touch, **không tạo mới**.
- Có default ACL, chế độ mount, policy hoặc lệnh `chmod` sau create.
- File được chuyển đến qua **copy/move/extract** theo cơ chế bảo toàn metadata.

Đọc `umask` ở shell hiện tại **không cho biết chắc** umask tại thời điểm một file cũ được tạo.

## 9. Quan sát quyền thực tế: `ls`, `stat`, `id`

Đọc thông tin trong Unix/Bash:

```bash
umask
id
ls -ld .
ls -l example.txt
```

- `umask`: mặt nạ **của shell hiện tại**.
- `id`: UID, primary group và supplementary groups của tiến trình theo công cụ.
- `ls -l`: thông tin quyền, owner và group hiển thị.
- `ls -ld dir`: xem **mode của thư mục**, không liệt kê các mục bên trong.

Với Linux dùng GNU coreutils, có thể đọc quyền dưới dạng bát phân:

```bash
stat -c '%a %A %U %G %n' example.txt
```

Trên macOS/BSD, tùy chọn `stat` **khác**:

```bash
# Trên macOS/BSD khi option được hỗ trợ:
stat -f '%Sp %Su %Sg %N' example.txt
```

Không gộp hai ví dụ như một lệnh portable. Trong script đa nền tảng, kiểm tra OS/tool và output contract; không parse cột `ls -l` nếu có API ổn định hơn.

### 9.1. Mode nhìn thấy không đồng nghĩa mọi người truy cập được

Một file có mode `0644` vẫn có thể **không truy cập được** bởi người khác nếu thư mục cha là `0700`:

```text
/home/alice/private/              0700
/home/alice/private/report.txt    0644
```

Người khác không có `x` trên thư mục `private` sẽ không đi qua được đường dẫn chỉ vì file có `o+r`.

Ngược lại, chế độ directory `0777` không bảo đảm mọi thao tác xóa/đổi tên được phép nếu có **sticky bit**, ACL hoặc bảo vệ khác.

### 9.2. `id` và owner/group của file

Hệ thống xét owner/group và supplementary groups của chủ thể thao tác. File mới thường được gán UID của tiến trình tạo; group có thể dựa trên effective GID, parent directory SGID hoặc chính sách filesystem.

**Umask không chọn group ownership.** Nếu một file mới có `0664` nhưng group không phải nhóm cộng tác, các thành viên nhóm mong muốn vẫn có thể không ghi được.

### 9.3. `ls -l` có ký hiệu ACL

Ở một số Unix/Linux, `ls -l` có thể hiển thị ký hiệu như `+` sau mode khi file có extended ACL. Đây là dấu hiệu cần kiểm tra bằng công cụ ACL thích hợp, không suy ba chữ số mode đã mô tả toàn bộ quyền.

Các công cụ như `getfacl`/`setfacl` **không mặc định cài trên mọi hệ Unix**. Hãy dùng `getfacl` để **đọc** khi có sẵn và được phép; không tự sửa ACL chỉ để kết quả khớp bảng umask.

## 10. Default ACL: khi công thức umask không còn đủ

Trong mô hình file creation **không có default ACL**, quyền được lọc qua `requested_mode & ~umask`. Nhưng một thư mục cha có thể được cấu hình **default ACL** để truyền quyền xuống file và directory mới.

Trên **Linux với POSIX ACL**, khi thư mục cha có default ACL, quá trình tạo file thường dựa trên **ACL thừa kế từ thư mục cha** thay vì áp dụng umask theo cách đơn giản; các quyền còn bị giới hạn bởi requested mode mà chương trình truyền vào. Cách biểu diễn permission bits và ACL mask có thể làm mode cuối khác dự đoán bằng bảng umask.

```text
Parent directory
  access ACL: quyền truy cập vào parent
  default ACL: quy tắc được thừa kế bởi child mới
                         |
                         v
     File/dir mới thừa kế ACL phù hợp
                         |
          Requested mode vẫn là giới hạn
                         |
                         v
       Mode + access ACL của đối tượng mới
```

### 10.1. Access ACL khác default ACL

- **Access ACL:** áp dụng khi kiểm tra truy cập vào **chính đối tượng**.
- **Default ACL:** trên directory, quy định ACL kế thừa khi tạo child bên dưới; không trực tiếp cấp thêm quyền truy cập vào directory đó cho người dùng hiện tại.

Nếu bạn chỉ đặt default ACL nhưng không có access ACL cho phép traverse directory cha, người dùng khác vẫn có thể không truy cập được file con theo đường dẫn.

### 10.2. Xem ACL khi công cụ hỗ trợ

```bash
# Chỉ đọc; yêu cầu getfacl có trên hệ thống:
getfacl shared-dir
```

Đầu ra có thể chứa entries `default:user::`, `default:group::`, `default:mask::` và named user/group. Không đủ để chỉ nhìn `umask 0022` rồi khẳng định mọi file dưới `shared-dir` phải là `0644`.

### 10.3. ACL mask khác process umask

Trong POSIX ACL, entry **`mask::`** giới hạn quyền hữu hiệu của nhóm/named user/group ACL entries tương ứng. Tên có chữ “mask” nhưng **đây không phải** process `umask`:

| Khái niệm | Nơi lưu/áp dụng | Vai trò |
| --- | --- | --- |
| Process `umask` | Thuộc tính tiến trình | Lọc bit quyền khi tạo đối tượng theo cơ chế hỗ trợ |
| ACL `mask::` | Thuộc tính ACL của đối tượng | Giới hạn effective permission của các ACL entries áp dụng |
| Default ACL | Thuộc tính của directory | Là nguồn quyền/ACL cho child được tạo bên trong |

Một lệnh `chmod` có thể thay đổi permission bits và tác động tới ACL mask trên filesystem hỗ trợ POSIX ACL. Vì vậy, khi phối hợp `umask`, default ACL và `chmod`, nên xác minh **cả `stat` và `getfacl`** trong môi trường thật.

### 10.4. Tránh tuyên bố quá rộng

Không phải mọi filesystem hỗ trợ POSIX ACL theo cùng cách: ext4, XFS, NFS, SMB, CIFS và các mount đặc thù có thể có cơ chế ACL/permission khác nhau. Không nói “default ACL luôn thắng umask” cho **mọi OS và filesystem**. Bảng `0666/0777` chỉ là **mô hình cơ bản khi không có policy đặc biệt**.
## 11. Làm việc theo nhóm: umask, group ownership và setgid directory

Một nhóm cần chỉnh sửa chung file trong `shared-project/`. `umask 0002` có thể tạo file `0664` và directory `0775`, nhưng **không tự bảo đảm** file mới thuộc đúng nhóm cộng tác hoặc mọi user có quyền truy cập directory cha.

```text
Mục tiêu nhóm:
  Alice tạo report.txt
  Bob cùng nhóm có thể sửa report.txt

Cần xét:
  Alice process umask  → 0002?
  Parent group         → project-team?
  New file group       → project-team?
  Parent path          → members có traverse?
  ACL và mount         → cho write?
```

### 11.1. setgid trên directory giúp giữ nhóm

Trên nhiều Unix/Linux, đặt **setgid bit** trên directory khiến file/dir con mới **kế thừa group ownership** từ directory cha theo cơ chế filesystem:

```text
Directory mode: 2775
  "2"   → setgid directory
  "775" → u=rwx,g=rwx,o=rx
```

Một đường cộng tác thường phối hợp:

- Directory cha do **nhóm cộng tác tin cậy** sở hữu.
- **setgid bit** được áp dụng đúng theo hệ thống tệp.
- Các tiến trình tạo dữ liệu có **umask `0002`**, nếu quyền rộng đến group là mong muốn.
- Các thành viên được cấp membership/group/ACL phù hợp.
- Các directory cha cho phép traverse.

Đó là **mô hình cần được quản trị viên cấu hình và kiểm tra**, không phải lời yêu cầu chạy `chmod 2775` lên thư mục bất kỳ.

### 11.2. setgid không tự cấp group write

Một directory có setgid thường giúp **giữ nhóm sở hữu**. Nếu process tạo file với `umask 0022`, file mới vẫn có thể `0644`, tức group **không được ghi**. Do đó, setgid directory và umask giải quyết **hai câu hỏi khác nhau**:

| Câu hỏi | Cơ chế hay dùng |
| --- | --- |
| File mới thuộc nhóm nào? | setgid directory / group ownership policy |
| Nhóm có được ghi file mới không? | initial mode, umask, ACL |
| Người dùng có đi vào thư mục cha được không? | Directory execute/search permissions và ACL |
| Ai được xóa/đổi tên file trong thư mục dùng chung? | Directory permissions, sticky bit, ACL và các hạn chế khác |

### 11.3. Sticky bit không phải umask

Với directory dùng chung như `/tmp` trên nhiều Linux, bạn có thể gặp mode `1777`:

```text
drwxrwxrwt ...
```

Số đầu `1` là **sticky bit**. Theo ngữ nghĩa thường gặp ở Unix, nó hạn chế ai được xóa/đổi tên entry trong directory world-writable, ngoài các trường hợp quyền owner/directory owner/privileged user phù hợp.

**Sticky bit không tự làm file mới thành riêng tư.** Một file `0666` nằm trong directory sticky vẫn có thể bị đọc/ghi theo mode/ACL của chính file đó; sticky bit chủ yếu liên quan thao tác xóa/đổi tên entry.

### 11.4. Khi nào chọn default ACL thay vì umask?

Nếu nhiều user, nhóm hoặc service account cần mức quyền khác nhau, **default ACL** có thể biểu đạt chính sách cộng tác tốt hơn một umask duy nhất. Nhưng ACL cần được thiết kế, kiểm thử và quản lý ở **đúng directory**; việc có default ACL còn làm phép tính umask cơ bản kém dự đoán.

Đừng tự thêm ACL toàn bộ cây thư mục production khi chưa có kế hoạch bảo toàn quyền cũ và rollback.

## 12. File tạm, secrets và quyền lúc tạo

**Dữ liệu nhạy cảm cần bảo vệ ngay từ thời điểm create**. Một umask hạn chế có ích, nhưng không thay thế việc dùng API/công cụ tạo file tạm an toàn.

### 12.1. `mktemp` thường tạo file và thư mục riêng

Trên nhiều Unix có `mktemp`:

```bash
# MẪU CÓ TẠO FILE TẠM khi chạy:
mktemp

# MẪU CÓ TẠO DIRECTORY TẠM:
mktemp -d
```

Nhiều implementation tạo file mode `0600`, directory mode `0700` theo cơ chế an toàn, bất kể umask đang rộng. Nhưng template, vị trí mặc định, option và chính sách có thể khác theo OS. Trước khi dùng trong script portable, xác minh **implementation `mktemp`** của hệ thống đích.

Không đoán trước tên file kiểu `/tmp/mysecret-123` rồi redirect vào đó: tên có thể đã tồn tại hoặc do người khác kiểm soát; có rủi ro symlink/race.

### 12.2. Cẩn thận khi thử umask trong thư mục `mktemp -d`

Nếu thư mục tạm được tạo mode `0700`, file bên trong có mode `0644` vẫn **không thể được user khác truy cập qua directory đó**. Đây là một lớp bảo vệ tốt, nhưng có thể làm người học lầm tưởng file mode `0644` đã tự trở thành bí mật.

Muốn kiểm chứng umask, cần đọc **mode file** bằng `stat` và kiểm tra **permission của các directory cha**. Đừng nới quyền của directory tạm thật chỉ để người khác nhìn thấy file thử.

### 12.3. `umask 077` không thay thế bảo vệ secret

Một file `0600` vẫn có nguy cơ lộ thông tin qua:

- Backup/snapshot được cấp quyền quá rộng.
- Log, stdout/stderr hoặc console recording.
- Process arguments hoặc biến môi trường của child process.
- Chương trình đọc file rồi gửi đi qua mạng.
- Tài khoản bị chiếm quyền hoặc quá nhiều tiến trình chạy cùng UID.
- Một app chủ động thay mode/ACL hoặc copy dữ liệu ra thư mục khác.

Đối với credentials, ưu tiên credential manager/vault hoặc API quản lý secret chính thức; `umask 077` chỉ là **một lớp giảm lộ quyền filesystem**.

### 12.4. Cấp quyền ngay từ create an toàn hơn sửa sau

Các API như `open(path, O_CREAT, mode)` hoặc `mkdir(path, mode)` cho phép chương trình yêu cầu mode ban đầu. Với file nhạy cảm, chọn mode như `0600` và cách mở **chống race/symlink khi cần** tốt hơn việc tạo quá rộng rồi `chmod`.

Tuy nhiên, ứng dụng, thư mục cha có default ACL và filesystem có thể áp thêm quy tắc. **Đừng khẳng định `umask 077` sẽ bảo vệ mọi tài nguyên trên mọi mount**.

## 13. `cp`, `mv`, archive và mode của đối tượng đã tồn tại

Không phải mọi lệnh xuất dữ liệu đều **tạo file mới với mode `0666`**. Một tool có thể sao chép metadata hoặc di chuyển chính đối tượng đang có.

### 13.1. `cp` có nhiều hành vi tùy option

- `cp source dest` khi **dest chưa tồn tại** thường tạo đối tượng theo quy tắc tool, filesystem và umask; chi tiết quyền có thể phụ thuộc mode của source và implementation.
- `cp -p` thường yêu cầu **giữ lại metadata** như mode/owner/timestamp tùy quyền và implementation.
- `cp -a` ở GNU coreutils là dạng sao chép bảo toàn nhiều thuộc tính, không nên coi là “tạo file mặc định qua umask”.
- Nếu **dest đã tồn tại**, thao tác có thể ghi nội dung file cũ mà không tạo inode mới, hoặc thay đối tượng tùy option.

Do đó, trước khi kết luận `umask 077` khiến bản sao luôn `0600`, phải xem **cách copy, option, trạng thái dest và ACL**.

### 13.2. `mv` cùng filesystem thường giữ inode và mode

Nếu `mv` thực hiện **rename** trên cùng filesystem, nó có thể chuyển entry tới tên/thư mục mới mà **không tạo lại file**. Umask của process thực hiện `mv` không tự đổi mode đang có.

Nếu di chuyển xuyên filesystem, công cụ có thể phải **copy rồi xóa source**, với chiến lược preserve mode khác nhau. Không coi `mv` là một phép luôn áp umask mới.

### 13.3. Archive extraction có thể giữ permission từ archive

Các chương trình như `tar`, `unzip` và `rsync` có nhiều option liên quan permission/ownership. Tùy tool, quyền user, flags và filesystem, nội dung được giải nén/sao chép có thể mang **mode được lưu trong archive**, bị lọc bởi umask hoặc được `chmod` sau create.

**Đừng dựa vào `umask` như hàng rào duy nhất khi giải nén archive không đáng tin.** Nên xem khả năng path traversal/symlink, quyền, ownership và destination trong môi trường cô lập.

### 13.4. Một mode file có thể được thay sau create

Trong quá trình tạo, ứng dụng có thể:

1. Tạo file với mode bị lọc bởi umask.
2. Ghi dữ liệu.
3. Gọi `chmod`, `fchmod`, `setfacl` hoặc API riêng.
4. Đổi owner/group hoặc move file.

Mode cuối cùng khi `ls -l` có thể phản ánh **bước 3**, không phải chỉ umask ở bước 1. Nếu cần chẩn đoán, tìm **lệnh/API thực sự tạo và sửa quyền**.

## 14. Umask của shell login, script, service và container

Một câu hỏi thường gặp: “Tại sao tôi chạy `umask` thấy `0022`, nhưng file do service tạo lại `0600`?”

Bởi shell tương tác của bạn **không phải tiến trình cha trực tiếp** của service đó. Umask có thể được thiết lập bởi:

- Login process, PAM/session policy hoặc cấu hình tài khoản.
- Shell startup files tương ứng với loại phiên (`login`, `interactive`, `non-interactive`).
- Script khởi tạo dịch vụ hoặc process supervisor.
- Service manager, như tùy chọn `UMask=` của **systemd** trong đơn vị dịch vụ thích hợp.
- Container runtime, entrypoint, image hoặc daemon.
- Chính chương trình tạo file.

### 14.1. systemd có thể quản lý umask cho service

Trong các hệ Linux dùng systemd, thuộc tính **`UMask=`** trong cấu hình service có thể quyết định mask cho tiến trình được thực thi bởi unit đó, theo tài liệu phiên bản systemd. Ví dụ khái niệm:

```ini
[Service]
UMask=0077
```

**Đây là cấu hình mẫu**, không phải yêu cầu sửa unit thật. Việc sửa service cần quyền và quy trình quản trị. Sau thay đổi phải kiểm tra đơn vị đã được reload/restart theo runbook và không làm gián đoạn workload.

Cấu hình shell `~/.bashrc` của người quản trị **không tự áp dụng** lên mọi daemon do systemd khởi tạo.

### 14.2. `sudo` có thể thay bối cảnh

Khi gọi:

```bash
# CHỈ MINH HỌA, không yêu cầu chạy command có quyền cao:
sudo some_command
```

Umask của command thực thi có thể chịu cấu hình `sudoers`, PAM, môi trường quản trị hoặc chương trình đích. **Đừng mặc định** nó giống umask của shell thường, và đừng dựa vào `sudo` chỉ để “có quyền tạo file với mode đúng”.

Kiểm tra umask dưới **đúng security identity và launcher** của workload, đồng thời tôn trọng quyền thực thi/điều tra được cấp.

### 14.3. Cron, CI và job runners

`cron`, runner CI hoặc scheduled jobs có thể không đọc cùng shell startup files của terminal. Chúng được khởi chạy với environment, working directory, user và umask khác.

Một script nghiêm túc nên:

- Tự xác định umask ở đầu khi cần quyền tạo cố định.
- Kiểm tra owner/group/path và default ACL của target.
- Không dựa vào profile cá nhân.
- Có thông báo lỗi rõ khi thiếu quyền hoặc output directory không hợp lệ.
- Không thay đổi quyền Machine/production bằng mẹo chạy với đặc quyền quá rộng.

### 14.4. Process umask và container security context

File mới được tạo trong container có thể nằm trên volume bind mount/NFS/SMB. Quyền hữu hiệu còn phụ thuộc UID/GID mapping, mount options, ACL và policy host. Umask trong container **không tự cấp quyền** ghi vào thư mục mà user của container không được truy cập.

Một lỗi `Permission denied` trên volume cần kiểm tra **UID/GID, group ownership, ACL, mount**, không chỉ đổi umask thành `0000`.
## 15. Một bài thực hành cô lập về umask

Bài thực hành sau minh họa cách **đo mode của đối tượng mới**, không cần sudo. Nó có tạo file và directory tạm, nên chỉ chạy khi bạn được phép sử dụng filesystem đích và đã kiểm tra công cụ `mktemp`/`stat`/`ls`.

### 15.1. Mẫu Bash dùng thư mục riêng

```bash
#!/usr/bin/env bash
set -eu

# mktemp tạo thư mục tạm riêng; tùy OS cần xác nhận tùy chọn.
tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/umask-demo.XXXXXX")
printf 'Thư mục thử: %s\n' "$tmp_dir"

(
    umask 027

    # Tạo file mới rỗng, Bash dùng redirection.
    : > "$tmp_dir/example.txt"

    # Tạo thư mục mới.
    mkdir "$tmp_dir/example-dir"
)

# Chỉ đọc mode của những đối tượng vừa tạo.
ls -l "$tmp_dir/example.txt"
ls -ld "$tmp_dir/example-dir"

# Không tự xóa bằng lệnh được viết cứng trong ví dụ.
# Chỉ dọn thư mục khi đã xác minh đúng đường dẫn của thử nghiệm.
```

Với hệ POSIX thông thường không có default ACL liên quan, kết quả **mong đợi**:

```text
example.txt  → 0640 (rw-r-----)
example-dir  → 0750 (rwxr-x---)
```

Không dựa vào **dấu `-`/`d` của `ls`** để suy những thuộc tính ACL ngoài mô hình cơ bản. Cần lưu ý **thư mục `tmp_dir` do `mktemp -d` tạo thường có mode `0700`**, nên người ngoài không tự đi vào xem file bên trong dù file là `0640`.

### 15.2. Tại sao không tự động `rm -rf`?

Ví dụ chủ ý không tự dọn bằng chuỗi `rm -rf "$tmp_dir"` copy-paste từ tài liệu, vì một biến sai, path bị ghi đè hoặc tái sử dụng có thể gây mất dữ liệu ngoài phạm vi thử. Sau khi đã đọc và xác minh `tmp_dir` là thư mục **riêng của đúng ca thử**, bạn có thể dọn theo cách được phép trong môi trường đó.

Với script production, cleanup cần có **ràng buộc đường dẫn, tránh symlink/path traversal**, error handling và quy trình phù hợp; không chỉ thay một lệnh xóa nguy hiểm bằng một biến mà không kiểm tra.

### 15.3. Kiểm thử một mặt nạ khác

Trong thư mục thử **đã xác minh** và với **tên file mới khác**, đổi `umask 027` thành `umask 077` trong subshell:

```text
File expected:      0600
Directory expected: 0700
```

Không sử dụng lại file có sẵn rồi kỳ vọng `: > file` sẽ thay mode, bởi redirection trên file hiện có **không tạo inode mới**.

### 15.4. Bài thực hành không nên làm ở đâu?

- Không thử trong `/etc`, `/usr`, thư mục cài đặt hệ thống hoặc thư mục chứa secrets thật.
- Không chạy với root/sudo chỉ để quan sát phép tính umask.
- Không tạo file thử trong một shared directory có permission/default ACL không hiểu rõ rồi phân tích như mô hình cơ bản.
- Không gọi `chmod -R` hoặc `chown -R` trên cây đang dùng để “đưa mọi thứ về mặc định”.
- Không ghi đè log/script thực bằng `>` chỉ để xem mode của file sau khi umask đổi.

## 16. PowerShell, CMD và Windows: không thể bê umask nguyên xi

**POSIX umask** là cơ chế của Unix-like processes. Trong PowerShell trên **Windows**, không có cmdlet chuẩn mặc định `umask` của Bash với cùng contract. Windows NTFS permissions dùng **security descriptors, DACL/ACL inheritance, access tokens** và các APIs khác.

### 16.1. So sánh nhanh

| Vấn đề | Bash/Unix | PowerShell trên Windows |
| --- | --- | --- |
| Tên cơ chế quyền thường gặp | POSIX permission bits + umask, ACL | NTFS DACL/ACL, access token, inheritance |
| Kiểm tra process mask | `umask` shell builtin | Không có `umask` POSIX phổ quát trong console |
| Đọc quyền file | `ls -l`, `stat`, `getfacl` khi có | `Get-Acl`, Windows Properties/Security, `icacls` khi thích hợp |
| Quyền tạo mới | Requested mode lọc bởi umask, có ACL exceptions | Parent ACL inheritance, explicit security descriptors và policy |
| Danh tính | UID/GID, supplementary groups | SID, token, groups và privileges |
| Đặc quyền | UID/root/sudo/capabilities | ACL, UAC/elevation, security privileges |
| `chmod`/`umask` | Các công cụ/cơ chế POSIX | Không nên coi đó là cơ chế quản trị NTFS ACL chuẩn trên Windows |

Một file tạo từ CMD hoặc PowerShell trên NTFS thường chịu **quy tắc kế thừa ACL của folder cha**; không thể tính chính xác bằng công thức `0666 & ~0022` chỉ vì bạn thấy một shell Unix đang chạy trong terminal khác.

### 16.2. PowerShell trên Linux là câu chuyện khác

PowerShell 7+ chạy trên Linux/macOS có thể khởi tạo tiến trình **trong môi trường POSIX**, nên native child process chịu process umask của OS, dù PowerShell không có builtin `umask` chuẩn như Bash trên Windows.

Cách **một cmdlet .NET hoặc PowerShell tạo file** còn phụ thuộc runtime, API, filesystem/default ACL và mode nó yêu cầu. Không khẳng định mọi `New-Item`/`Set-Content` trên mọi OS tự tạo đúng theo base `0666`.

Khi cần umask ổn định trong workflow PowerShell trên Unix, hãy kiểm tra cơ chế **launcher/service/container** đặt mask cho tiến trình và cách runtime thực sự tạo đối tượng.

### 16.3. WSL, Git Bash và NTFS mount

Bash bên trong WSL có umask kiểu Linux cho tiến trình thuộc môi trường đó. Nhưng khi truy cập các ổ Windows qua mounts như `/mnt/c`, mode và cách ánh xạ quyền có thể phụ thuộc **mount options, DrvFs metadata, NTFS ACL và cấu hình WSL**.

Git Bash/MSYS2 trên Windows có thể **mô phỏng** một phần POSIX semantics trên Windows filesystems; kết quả hiển thị của `ls -l`, `chmod` hay `umask` có thể không phản ánh đầy đủ NTFS DACL như trên Linux ext4.

Do đó, không áp dụng bảng mode POSIX cho một file trên NTFS mà không kiểm chứng môi trường tạo file cụ thể.

### 16.4. Bảo mật Windows tương đương về mục tiêu, khác về công cụ

Nếu mục tiêu là chỉ cho chủ tài khoản đọc một tệp Windows:

- Chọn nơi lưu phù hợp trong user profile hoặc thư mục có ACL hạn chế.
- Kiểm tra quyền NTFS thực tế bằng công cụ Windows được quản trị cho phép.
- Khi ứng dụng hỗ trợ, yêu cầu **security descriptor phù hợp ngay khi tạo**.
- Không cài thêm `umask` giả rồi nghĩ đó là ACL policy chung cho mọi process.

**Mục tiêu có thể giống nhau (least privilege)** nhưng kỹ thuật thực hiện khác.

## 17. Những hiểu lầm thường gặp về umask

### 17.1. “Tôi đặt umask 077 nên script sẽ không tạo file executable”

**Sai cách suy.** `umask 077` loại quyền group/others nhưng **không loại** execute của owner (`u+x`). Nếu chương trình tạo file với requested mode cho phép `u+x`, file cuối có thể vẫn executable cho owner. File thường `0666` không có `x` theo base mode thường gặp vì **chương trình không yêu cầu**, không phải vì `077` tự cấm mọi execute.

### 17.2. “umask 0022 nghĩa là file luôn 0644”

**Không chắc.** Chỉ đúng với file mới được tạo bằng requested mode `0666` trong mô hình không có default ACL/điều chỉnh khác. File `0600` được tạo bởi app vẫn có thể là `0600`; file do `cp -p` tạo có thể theo mode từ source; file cũ bị truncate vẫn giữ mode cũ.

### 17.3. “umask 0000 giúp mọi người truy cập mọi file”

**Sai.** Có thể file thường được tạo `0666`, nhưng ACL, directory path permissions, ownership, mount policy hoặc chương trình vẫn có thể chặn. Umask không tự cấp quyền cho file cũ.

### 17.4. “`chmod 600` sau create cũng an toàn như `umask 077` trước create”

**Không bảo đảm.** Có thể có **khoảng hở lộ dữ liệu** giữa hai thao tác, và file có thể bị tạo ở path do người khác kiểm soát. Chọn mode/umask phù hợp trước khi tạo và kiểm soát path ngay từ đầu.

### 17.5. “Đặt umask ở `.bashrc` nghĩa mọi service đều dùng nó”

**Sai.** Service manager, cron, container và non-interactive shells không nhất thiết đọc `.bashrc`. Đặt umask trong **đúng execution context**, qua cấu hình dịch vụ hoặc script khởi tạo có chủ đích.

### 17.6. “Tôi thấy file 0664, chắc chắn process dùng umask 0002”

**Không đủ dữ kiện.** Chương trình có thể yêu cầu mode `0664` và mask `0000`, chmod sau create hoặc thừa kế default ACL. Chỉ nhìn **mode cuối** không suy duy nhất ra mask lúc create.

### 17.7. “`umask` là permission của tài khoản”

**Không chính xác.** Umask là trạng thái **process**. Login policy có thể tạo giá trị mặc định cho nhiều process của tài khoản, nhưng mỗi process có thể đổi riêng và child process có thể kế thừa giá trị khác.

### 17.8. “Nhóm có ghi vì file mode 0664”

**Chưa đủ.** Cần group owner phù hợp, membership hiệu lực, quyền đi qua directory cha và không bị ACL/mount policy hạn chế. `umask 0002` **không tự gán đúng nhóm**.

## 18. Quy trình chẩn đoán lỗi quyền của dữ liệu mới

Khi file vừa tạo có mode quá rộng/quá hẹp, nên theo trình tự:

1. **Xác định đối tượng thật.** File hay directory? Có vừa được tạo mới, hay chỉ ghi đè/chỉnh nội dung của file cũ?
2. **Xác định tiến trình tạo.** Shell, native tool, script, service, job hay container nào gọi create? Tài khoản/UID/GID nào?
3. **Xác định requested mode.** Công cụ tạo có chọn `0666`, `0600`, dùng option `-m` hoặc chế độ bảo toàn metadata không?
4. **Tìm umask trong đúng context.** Xem mask của process tạo hoặc thiết lập launcher, không lấy shell khác làm bằng chứng thay thế.
5. **Kiểm tra parent directory.** Mode, owner, group, SGID bit, default ACL, sticky bit và quyền traverse.
6. **Kiểm tra filesystem/mount.** ext4, XFS, NFS, SMB, WSL mount hoặc filesystem emulation có thể khác.
7. **Tìm thao tác hậu tạo.** `chmod`, `setfacl`, extract, copy-preserve, rename hoặc umask do chương trình tự đổi.
8. **Sửa tại nguồn và xác minh.** Thay cấu hình nhỏ nhất, tạo **đối tượng thử mới**, đọc mode/ACL và test đúng principal.
9. **Ghi nhận rollback.** Không tự `chmod -R` hoặc đổi ACL hàng loạt để “đưa về mặc định” khi chưa biết tác động.

### 18.1. Bảng xử lý nhanh

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| File mới thành `0644`, muốn `0600` | Mask `0022` và requested `0666` | Đặt mask trong process tạo hoặc API mode chặt |
| File đã có không đổi quyền sau `umask 077` | Umask chỉ áp khi **tạo mới** | Kiểm tra `stat` file cũ; thay quyền có kiểm soát nếu cần |
| Directory mới là `0755`, file mới là `0644` | Base mode directory `0777`, file `0666` | So công thức bit và loại đối tượng |
| File `0664` nhưng Bob không ghi được | Group owner sai hoặc ACL/traverse thiếu | `id`, `ls -l`, `ls -ld`, `getfacl` khi có |
| File trong SGID directory vẫn `0644` | SGID ảnh hưởng group, không tự thêm group write | Kiểm tra umask/default ACL |
| Bảng `umask 0022` không khớp | Default ACL, mode riêng, post-create chmod | Kiểm tra parent ACL và tool tạo |
| Script chạy trong terminal đúng, CI sai | Launcher/job dùng umask khác | Đặt mask tường minh cho job phù hợp |
| `sudo` tạo file khác dự kiến | Token, sudoers/PAM/target program khác | Kiểm tra context với quyền được phép |
| `mv` không áp mask mới | Rename giữ đối tượng cũ | Xem filesystem và cơ chế move |
| Giải nén cho quyền rộng | Archive/extractor preserve mode | Xem flags và destination, xử lý có kiểm soát |
| Umask Unix không giống trên `C:` của WSL | DrvFs/NTFS mount mapping | Xem mount options, ACL và WSL metadata |
| `touch` xong file cũ vẫn mode cũ | Không có create mới | Thử tên mới trong vùng tạm được phép |
| `mktemp` tạo file `0600` dù umask `0022` | Công cụ yêu cầu mode riêng để an toàn | Không suy mọi tool yêu cầu `0666` |
| Có mode đúng mà app vẫn lỗi `Permission denied` | ACL, UID/GID, SELinux/AppArmor, mount | Kiểm tra nhiều lớp quyền thay vì nới mask |

### 18.2. Công cụ quan sát theo lớp

| Điều cần biết | Công cụ thường gặp | Ghi chú |
| --- | --- | --- |
| Umask của shell | `umask`, `umask -S` | Chỉ phản ánh **shell đang chạy** |
| User và các nhóm | `id` | Phù hợp Unix/Linux |
| Mode và owner | `ls -l`, `stat` | Option `stat` khác GNU/BSD |
| Quyền directory cha | `ls -ld path` | Phải xét toàn bộ đường path |
| Access/default ACL | `getfacl path` | Khi filesystem/công cụ hỗ trợ |
| Cấu hình service | systemd unit `UMask=` | Chỉ khi dùng systemd và được phép xem |
| Các lớp MAC | Công cụ SELinux/AppArmor của hệ | Tùy OS/chính sách, không cùng một API |
| NTFS rights trên Windows | ACL/security properties/`icacls` | Không coi là POSIX umask |
## 19. Bài tập thực hành có lời giải

### Bài 1 — Tính mode từ `umask 0022`

Chương trình tạo file mode `0666` và directory mode `0777`, không có default ACL.

**Đáp án:** File là `0644` (`rw-r--r--`), directory là `0755` (`rwxr-xr-x`), vì group/others bị loại bit write (`2`).

### Bài 2 — Tính mode từ `umask 0077`

**Đáp án:** Từ base `0666` và `0777`, file mới thường là `0600`, directory mới thường là `0700`. Đây là mức phù hợp cho nhiều dữ liệu riêng tư, nhưng phải kiểm tra ACL/path và ứng dụng có thực sự yêu cầu base mode đó.

### Bài 3 — Quyền tạo mới với `umask 0002`

**Đáp án:** File `0664` (`rw-rw-r--`), directory `0775` (`rwxrwxr-x`) theo mô hình cơ bản. Group có thể ghi nhưng chỉ khi **group ownership, membership và các permissions khác** cho phép.

### Bài 4 — `umask 0027` cho kết quả nào?

**Đáp án:**

```text
file      0666 & ~0027 → 0640   rw-r-----
directory 0777 & ~0027 → 0750   rwxr-x---
```

Owner có thể ghi, group có quyền đọc/traverse; others không có permission từ các mode này.

### Bài 5 — Vì sao `umask 0000` không tạo file executable?

Một tool tạo file thường bằng mode `0666`.

**Đáp án:** File cuối là `0666`, không có bit `x`. Umask chỉ **loại** bit, không thêm execute khi chương trình không yêu cầu.

### Bài 6 — File mode `0600` có thể xuất hiện với `umask 0022`?

**Đáp án:** Có. Nếu tool yêu cầu **`0600` ngay khi create**, kết quả vẫn `0600` vì mask không thêm bất kỳ bit nào. `mktemp` là ví dụ thường chọn mode riêng chặt để tạo tạm an toàn.

### Bài 7 — `chmod 600` có giống `umask 077` không?

**Đáp án:** Không. `chmod 600` đổi quyền **đối tượng hiện có**; `umask 077` đặt mặt nạ cho **những lần create về sau** của process và child theo ngữ cảnh. Trên file đã tồn tại, đổi umask không tự sửa mode.

### Bài 8 — Cách chỉ xem mask hiện tại trong Bash

**Đáp án:**

```bash
umask
umask -S
```

Dạng số biểu thị các bit bị loại. Dạng symbolic thường hiển thị các quyền được cho phép ở mỗi nhóm; không suy một file thường nhất định có `x`.

### Bài 9 — Cách hạn chế umask của một công việc con

**Yêu cầu:** Chỉ muốn child job tạo dữ liệu với mask `0077`, không sửa mask của shell gọi.

**Đáp án gợi ý:**

```bash
(
    umask 077
    # my_job
)
```

Subshell có mask riêng; shell cha giữ mask trước đó. Mẫu không chạy công việc nếu chỉ để xem cơ chế.

### Bài 10 — `export UMASK=077` có chắc đổi umask kernel?

**Đáp án:** Không. Nó tạo biến môi trường `UMASK`, không phải POSIX umask API. Chỉ một phần mềm được viết để đọc biến đó mới có thể tự điều chỉnh; muốn đặt process umask theo shell, dùng builtin `umask` ở đúng process.

### Bài 11 — Vì sao `touch` không làm file cũ thành `0600`?

**Đáp án:** Nếu file đã tồn tại, `touch` thường chỉ cập nhật thời gian. Không có **create mới** thì umask không tự áp lại. Để quan sát mask, phải tạo một **đối tượng mới** trong vùng thử được phép.

### Bài 12 — Nguy cơ khi `generate_secret > file; chmod 600 file`

**Đáp án:** File có thể bị tạo với mode rộng, làm lộ secrets giữa hai bước hoặc sau khi script dừng trước `chmod`. Thiết lập mask chặt **trước create**, hoặc dùng API file mode riêng/chống race; không tạo file tại path bị bên không tin cậy kiểm soát.

### Bài 13 — `ls -l` thấy `0664` nhưng người cùng nhóm không sửa được

**Đáp án:** Kiểm tra **group owner của file**, user có thuộc group đó không (`id`), quyền đi qua các directory cha, ACL mask/default ACL và các hạn chế filesystem. Mode `0664` chỉ là một phần dữ kiện; umask không tự chọn group owner.

### Bài 14 — Thư mục `2775` có thêm group write cho file mới không?

**Đáp án:** Không tự động. `2` là setgid directory, thường tác động **group inheritance**; umask/initial mode/ACL vẫn quyết định group write. File được tạo với mask `0022` có thể vẫn `0644`.

### Bài 15 — Sticky bit `1777` là gì?

**Đáp án:** `1` ở chữ số đặc biệt đại diện **sticky bit** của directory theo mô hình Unix. Nó hạn chế thao tác xóa/đổi tên entries trong thư mục shared world-writable theo ownership/quyền phù hợp, **không biến mọi file mới thành bí mật**.

### Bài 16 — Parent directory có default ACL

Bạn tính `0666 & ~0022 = 0644`, nhưng file vừa tạo có ACL và mode khác dự kiến.

**Đáp án:** Trên filesystem có POSIX default ACL (ví dụ Linux), child có thể **kế thừa ACL từ parent**; requested mode còn giới hạn quyền, nhưng mô hình umask đơn giản có thể không áp đúng. Dùng `getfacl`/`stat` ở môi trường thực, không kết luận kernel tính sai.

### Bài 17 — Vì sao `mv` không làm file đổi mode?

**Đáp án:** Khi `mv` thực hiện rename trên cùng filesystem, đối tượng có thể giữ inode/mode cũ, **không đi qua create file mới**. Nếu chuyển qua filesystem khác có thể có copy/delete và behavior khác, cần kiểm tra implementation.

### Bài 18 — Vì sao service tạo mode khác terminal của user?

**Đáp án:** Service có launcher và process riêng; systemd có thể hỗ trợ `UMask=` hoặc process tự đặt mask. `.bashrc` của user không tự chi phối service. Xác định **process thực sự tạo file**, UID/GID, unit config và parent directory ACL.

### Bài 19 — PowerShell Windows có chạy `umask 077` để đổi NTFS ACL không?

**Đáp án:** Không theo cùng contract. Native Windows PowerShell không có builtin POSIX `umask` mặc định; NTFS dùng DACL/inheritance và Windows security tokens. WSL/Git Bash có lớp POSIX/emulation riêng, phải xét filesystem và mount options trước khi áp phép tính Unix.

### Bài 20 — Thiết kế tạo dữ liệu riêng trên CI

Một job chạy trên Linux tạo file report có nội dung nhạy cảm. Nó phải hoạt động ổn định dù runner có umask khác laptop.

**Đáp án đề xuất:**

1. Dùng **security identity ít quyền** và output directory có owner/ACL đúng.
2. Đặt mask `0077` **ở đầu process script** hoặc trong subprocess riêng, trước mọi bước create.
3. Kiểm tra công cụ tạo file dùng requested mode nào, có `chmod`/ACL sau create không.
4. Tạo tệp ở path không bị bên khác kiểm soát; tránh race/symlink và file tồn tại bất ngờ.
5. Kiểm tra mode `0600` và directory `0700` khi là mục tiêu thích hợp; nếu dùng default ACL thì kiểm tra ACL thay vì chỉ `ls`.
6. Không in secrets vào stdout/stderr, artifact hoặc logs có phạm vi rộng.
7. Thử nghiệm trên **runner/filesystem thật**, xác nhận quyền người dùng không được phép truy cập, không tự thêm `sudo` để che lỗi.
8. Có cơ chế cleanup/retention và rollback rõ, không dùng lệnh xóa dựa trên path chưa xác minh.

## 20. Ghi nhớ

- **umask là mặt nạ loại bỏ quyền khi tạo mới**, không phải mode được gán trực tiếp. Mô hình cơ bản: `requested_mode & ~umask`.
- **File thường thường được yêu cầu với `0666`, directory thường `0777`**; đó là requested base mode phổ biến, không bảo đảm mọi API/tool chọn chính xác như vậy.
- **`0022` → file `0644`, directory `0755`; `0002` → `0664`, `0775`; `0027` → `0640`, `0750`; `0077` → `0600`, `0700`**, trong mô hình không có default ACL/ngoại lệ.
- **umask không thêm bit execute**, không đổi quyền file đã tồn tại và không sửa group ownership. `chmod`, owner/group, setgid directory và sticky bit có vai trò riêng.
- **umask là trạng thái process**, thường được child kế thừa; không phải biến môi trường `export`. Thay trong subshell giúp giới hạn phạm vi; source script có thể đổi mask shell hiện tại.
- **Tạo với mode an toàn ngay từ đầu** tốt hơn tạo file quyền rộng rồi `chmod` vì có nguy cơ lộ dữ liệu trong khoảng giữa hai bước.
- **`mktemp`, `cp -p`, `mv`, archive và tool có option `-m` không nhất thiết dùng đúng base mode `0666/0777`**. Đừng suy tất cả file mới từ một giá trị umask.
- **Default ACL, mount rules và service identity** có thể làm mode cuối khác phép tính đơn giản. Kiểm tra `id`, `stat`, `ls -ld`, `getfacl` cùng ngữ cảnh thực sự tạo file.
- **systemd, cron, CI, container và `sudo` có thể đặt/nhận umask khác terminal**. Một shell startup file không tự cấu hình mọi service trên máy.
- **Windows NTFS ACL khác POSIX umask**; PowerShell Windows không tự có builtin `umask` như Bash. WSL/Git Bash cần xét filesystem và lớp tương thích.
- **Thực hành ít quyền và xác minh được:** thử trong thư mục tạm đã được phép, tạo đối tượng mới, so mode/ACL thực tế; tránh tự nới quyền hàng loạt hoặc xóa dữ liệu chưa kiểm tra.

## Tài liệu tham khảo

- [POSIX `umask` utility — The Open Group](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/umask.html): cú pháp builtin/symbolic mode và mô hình process file creation mask.
- [Linux `umask(2)` — man-pages](https://man7.org/linux/man-pages/man2/umask.2.html): syscall, kế thừa qua fork/exec, mode calculation và lưu ý default ACL.
- [GNU Coreutils manual — File permissions](https://www.gnu.org/software/coreutils/manual/html_node/File-permissions.html): phân biệt mode, `chmod`, thuộc tính tạo/sao chép file.
- [systemd.exec — UMask=](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): umask cho tiến trình dịch vụ được quản lý bởi systemd.
- [Microsoft Learn — File security and access rights](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights): cách kiểm soát quyền file trên Windows/NTFS.

**Lưu ý:** tài liệu POSIX/Linux, BSD/macOS, WSL và Windows nói về **các mô hình và implementation khác nhau**. Luôn xác minh shell, filesystem, công cụ và quyền hiện có trước khi chuyển hướng dẫn thành thay đổi hệ thống thật.
