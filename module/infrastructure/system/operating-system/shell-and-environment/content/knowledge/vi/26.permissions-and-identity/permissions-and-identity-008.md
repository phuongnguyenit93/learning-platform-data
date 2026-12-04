# Quyền truy cập tệp tạm hoặc tệp cấu hình

Một script chạy tốt trong terminal nhưng lại báo **Permission denied** khi chạy dưới tài khoản dịch vụ. Một job CI không đọc được tệp `config.yml` dù `ls -l` cho thấy file có quyền đọc. Một công cụ tạo tệp tạm trong `/tmp` rồi vô tình để lại token có thể đọc được; một batch Windows ghi `C:\ProgramData\...` nhưng process chạy thường không có quyền. Những lỗi này đều đòi hỏi phân biệt **danh tính của process, quyền trên tệp, quyền trên thư mục cha, môi trường chạy và cách tạo/ghi file**.

Bài thuộc chương **Quyền và danh tính** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Chúng ta tập trung vào quyền truy cập **tệp tạm (temporary files)** và **tệp cấu hình (configuration files)** khi vận hành shell/script trên Unix/Linux, Windows CMD và PowerShell; liên hệ với `PATH`, biến môi trường, quoting, luồng vào/ra và mã thoát để tự động hóa an toàn, có thể tái hiện.

> **Nguyên tắc trung tâm:** Không đủ để hỏi “file có tồn tại không?” hoặc “script đang chạy bằng user nào?”. Quyền truy cập thực tế phụ thuộc **danh tính và quyền của process tại thời điểm thao tác**, quyền trên **mọi thành phần đường dẫn**, cơ chế ACL/mount/chính sách hệ thống, và **cách mở/tạo file**. Với tệp tạm hoặc cấu hình có secret, phải bảo vệ ngay **trước và trong lúc tạo**, không chỉ `chmod` sau khi đã ghi xong.

## 1. Hai loại tệp, hai kiểu rủi ro

| Loại | Dữ liệu thường gặp | Lỗi chức năng | Rủi ro bảo mật |
| --- | --- | --- | --- |
| Tệp tạm | Output trung gian, dữ liệu chuyển đổi, cache, credentials ngắn hạn | Không tạo/đọc/đổi tên/xóa được | Lộ dữ liệu, symlink race, trùng tên, bỏ sót cleanup |
| Tệp cấu hình | Endpoint, option, token tham chiếu, key/cert path | Process không đọc được hoặc đọc nhầm file | Lộ secret, cấu hình bị sửa trái phép, code execution khi `source` |
| Directory tạm | Nhiều file trung gian, socket, lock | Không thể tạo/duyệt nội dung | Người khác thay thế entry, đọc file, race |
| Directory cấu hình | Các file config, credential, certificate | Không tìm thấy file dù file có `r` | ACL cha sai, người lạ thay file đáng tin |
| Log/output | Thông báo chẩn đoán, artifact | Không ghi được, ghi sai nơi | Secret rò qua log, overwrite dữ liệu |

### 1.1. Phân biệt ba hành động

1. **Đọc:** Chương trình mở file để lấy dữ liệu; file và đường dẫn cha phải cho phép thao tác theo cơ chế OS.
2. **Ghi:** Chương trình có thể cần mở file để sửa nội dung, hoặc tạo file mới trong directory; hai yêu cầu này không tương đương.
3. **Xóa/đổi tên:** Trên hệ POSIX thường phụ thuộc chủ yếu **quyền directory chứa entry**, không chỉ quyền ghi trên file; trên Windows phụ thuộc NTFS ACL và cơ chế delete/share mode.

Tệp cấu hình chỉ đọc lúc khởi động có thể cần `r` nhưng **không nên** có `w` đối với identity chạy ứng dụng. Ngược lại, job tạo tệp tạm cần được cấp quyền ghi vào directory tạm **dành cho chính job**, không nên mở quyền trên thư mục cấu hình hệ thống.

## 2. Danh tính đang được kiểm tra là danh tính của process

Một shell có thể được mở bởi user tương tác, nhưng script có thể chạy bằng **user khác** khi đi qua `sudo`, `su`, cron, systemd, container, Task Scheduler, Windows Service hoặc CI runner.

### 2.1. Kiểm tra POSIX identity

```sh
id
id -u
id -g
id -Gn
whoami
```

- `id -u`: numeric user ID theo cơ chế utility.
- `id -g`: primary group ID.
- `id -Gn`: danh sách tên nhóm liên quan theo implementation.
- `whoami`: tên user tương ứng effective identity theo công cụ.

Một số process có **real/effective UID/GID** khác nhau do setuid/setgid hoặc cơ chế đặc quyền. Danh sách supplementary groups cũng ảnh hưởng ACL/quyền nhóm. Vì vậy, log chỉ một username chưa đủ để mô tả đầy đủ phép kiểm tra quyền.

### 2.2. Quyền thực thi không tự bằng quyền truy cập data

Một script `build.sh` có quyền thực thi không có nghĩa nó được đọc `/etc/app/credentials.json`. Quyền được kiểm tra với process chạy **command đọc file**, theo filesystem và chính sách đang áp dụng.

### 2.3. Windows identity và token

Trong CMD hoặc PowerShell trên Windows:

```powershell
whoami
whoami /user
whoami /groups
```

`whoami /groups` cho thấy thông tin nhóm/trạng thái liên quan access token. UAC elevation, service account, `runas`, scheduled task và nhóm có thể làm kết quả khác. **Cùng Windows username không bảo đảm hai process có cùng access token và khả năng truy cập**, nhất là khi elevation hoặc policy khác.

## 3. POSIX: quyền file phải đi cùng quyền trên đường dẫn cha

Trên filesystem Unix thông dụng, quyền cơ bản thường được chia cho **owner**, **group**, **others**, với ba bit:

| Bit | Với tệp thường | Với directory |
| --- | --- | --- |
| `r` | Cho phép đọc nội dung file | Cho phép liệt kê tên entry trong directory |
| `w` | Cho phép sửa nội dung file (nếu được mở đúng cách) | Cho phép thay đổi directory entries, khi có quyền cần thiết khác |
| `x` | Cho phép thực thi file phù hợp | Cho phép **traverse/search** đi qua directory để truy cập entry |

Ví dụ:

```text
-rw-------  1 alice staff  1200 app.conf
drwx------  2 alice staff  4096 private/
drwxr-xr-x  5 root  root   4096 /opt/app/
```

Đây là output minh họa, không được coi là quyền trên máy người học. Với `app.conf` ở `private/`, process phải đi qua các thư mục cha trong path; **file có `r` nhưng directory thiếu `x` phù hợp vẫn có thể không mở được**.

### 3.1. Quy tắc đọc file từ đường dẫn nhiều tầng

Giả sử file là `/srv/app/secrets/config.json`. Một process cần quyền search/traverse trên:

```text
/
└── srv/
    └── app/
        └── secrets/
            └── config.json
```

Không nhất thiết cần `r` trên tất cả directory để biết **tên chính xác** và mở file, nhưng thường cần `x` phù hợp trên chúng. Quyền `r` trên directory chủ yếu dùng để **liệt kê tên entries**. Đây là phân biệt quan trọng khi `ls` báo lỗi nhưng một đường dẫn cụ thể vẫn có thể mở, hoặc ngược lại.

### 3.2. Vì sao quyền ghi file không đủ để tạo file mới?

```text
dr-xr-xr-x  root root /srv/app/config/
-rw-rw-rw-  root root /srv/app/config/existing.conf
```

Có `w` trên `existing.conf` có thể cho phép sửa nội dung file đó, nhưng process thiếu quyền tạo entry mới dưới directory `config/`. Để tạo `new.conf`, cần quyền ghi/search thích hợp **trên directory cha** và không bị policy khác chặn.

### 3.3. Xóa file và quyền directory

Trên POSIX, xóa một directory entry thường cần `w+x` trên **directory cha** (và các điều kiện về sticky bit/chính sách khác), không nhất thiết cần `w` trên bản thân file. Vì vậy, một file mode `0444` trong directory người dùng có thể vẫn bị người có quyền directory xóa hoặc thay thế.

**Hệ quả đối với config:** Quyền file `0444` không chống sửa cấu hình bằng cách thay cả file nếu directory cha bị user không tin cậy ghi được.

## 4. Đọc permission và owner bằng lệnh chỉ quan sát

Trên Linux/Unix có các công cụ thông dụng:

```sh
ls -ld /path/to/config-dir
ls -l /path/to/config-dir/app.conf
stat /path/to/config-dir/app.conf
```

`ls -ld` kiểm tra **directory được nêu tên** thay vì liệt kê nội dung bên trong. `stat` có output khác nhau giữa GNU/Linux, BSD/macOS; không viết script portable dựa vào format cố định mà chưa xác minh.

### 4.1. Đọc octal mode cơ bản

| Mode | Ký hiệu | Ý nghĩa phổ biến |
| --- | --- | --- |
| `0600` | `rw-------` | Chỉ owner đọc/ghi file |
| `0640` | `rw-r-----` | Owner đọc/ghi, group đọc |
| `0644` | `rw-r--r--` | Owner đọc/ghi, mọi người có thể đọc |
| `0400` | `r--------` | Owner chỉ đọc |
| `0700` | `rwx------` | Directory chỉ owner quản lý/traverse |
| `0750` | `rwxr-x---` | Directory owner toàn quyền, group duyệt/đọc |
| `1777` | `rwxrwxrwt` | Directory dùng chung có sticky bit, ví dụ nhiều `/tmp` |

Các mode thể hiện **bit POSIX cơ bản**, không bao quát ACL mở rộng, capabilities, SELinux/AppArmor, mount policy hoặc network filesystem behavior.

### 4.2. Dùng `namei` khi cần kiểm tra đường dẫn nhiều tầng

Trên nhiều bản Linux có:

```sh
namei -l /srv/app/secrets/config.json
```

Lệnh có thể hiện quyền theo từng thành phần của path, giúp phát hiện directory thiếu `x`. `namei` không phải utility POSIX bắt buộc; nếu không có, dùng `ls -ld` trên **các đường dẫn đã được xác định đúng** và quan sát theo quyền của identity liên quan.

### 4.3. Dấu `+` hoặc `@` sau mode có thể là manh mối

Một số hệ hiển thị marker cho POSIX ACL/extended attributes ở cuối chuỗi quyền, ví dụ `-rw-r-----+`. Không suy rằng 9 bit từ `ls -l` đã mô tả toàn bộ access-control state; cần công cụ ACL tương ứng và kiểm tra quyền hệ thống.

## 5. Thư mục cấu hình: bảo vệ cả nội dung và tên file

Hai cấu hình thường gặp:

**Tình huống A — cấu hình không có secret:**

```text
/etc/example/
  app.conf      # 0644 hoặc 0640 theo chính sách
```

File có thể được đọc bởi nhiều process nếu đó là cấu hình không nhạy cảm, nhưng **đường dẫn và directory chứa file không được user không tin cậy thay đổi**. Đặt mode `0644` trên file không có secret **không phải lỗi bảo mật tự thân**; nó phụ thuộc dữ liệu và trust model.

**Tình huống B — cấu hình có secret:**

```text
/home/alice/.config/example/
  credentials.json    # 0600 (minh họa)
```

Directory riêng thường dùng `0700`; file secret thường dùng `0600` hoặc quyền cụ thể ít nhất đủ cho service. Không đưa secret vào file `0644` chỉ vì công cụ dễ đọc hơn.

### 5.1. Quyền tối thiểu theo vai trò

- **Identity deploy:** có thể tạo/thay config qua quy trình quản lý.
- **Identity runtime:** thường chỉ cần **đọc**, không được sửa config nếu không cần.
- **Identity backup:** có thể cần đọc theo quy trình riêng.
- **User không liên quan:** không được truy cập secret hoặc thay config.
- **Root/Administrator:** có quyền đặc biệt theo OS/policy; không thể bảo vệ secret khỏi mọi đặc quyền bằng mode đơn giản.

Không đẩy tất cả identity chạy cùng `root` chỉ để tránh thiết kế owner/group/ACL.

### 5.2. File config chứa cả public và secret

Nếu một file có cả option công khai và credential, cấp quyền đọc file đồng nghĩa cấp quyền đọc **tất cả** các trường. Cân nhắc tách:

```text
app.conf             # option không bí mật
credentials.conf     # quyền đọc hạn chế
```

Hoặc dùng secret manager của nền tảng. Phân tách giúp ứng dụng không phải cấp quyền đọc secret cho thành phần chỉ cần option thường.

### 5.3. Đường dẫn tuyệt đối không tự là đường dẫn tin cậy

Một đường dẫn cố định như `/etc/app/config.yml` vẫn có thể trỏ đến đối tượng bị thay nếu directory cha writable bởi attacker, tồn tại symlink không mong muốn hoặc có mount overlay. Xác minh ownership, quyền directory, loại file, chính sách symlink và nơi process thực sự chạy.

## 6. `umask`: mode khi tạo file không chỉ do chương trình yêu cầu

Trên Unix, khi một process tạo file mới, mode hiệu lực thường chịu tác động của **requested mode**, **umask** và có thể là default ACL hoặc filesystem policy. Với phép tạo file POSIX truyền mode, một cách hình dung nền tảng là:

```text
permission bits ban đầu = requested_mode & ~umask
```

Điều này chỉ mô tả **các bit permission thông thường** trong trường hợp không có các quy tắc ACL/FS bổ sung. Không xem là phép tính đầy đủ cho mọi hệ.

### 6.1. Ví dụ file và directory

Nếu một chương trình tạo file với mode yêu cầu `0666`, umask `0022` có thể dẫn tới `0644`; umask `0077` có thể dẫn tới `0600`.

Nếu chương trình tạo directory với mode yêu cầu `0777`, umask `0022` có thể cho `0755`, còn `0077` có thể cho `0700`.

| Requested | Umask | Mode cơ bản có thể nhận |
| --- | --- | --- |
| File `0666` | `0022` | `0644` |
| File `0666` | `0077` | `0600` |
| Directory `0777` | `0022` | `0755` |
| Directory `0777` | `0077` | `0700` |
| File `0600` | `0022` | `0600` |

`umask` chỉ **loại bớt bit** so với mode được yêu cầu; không tự cấp quyền execute cho file mà chương trình chưa yêu cầu.

### 6.2. Quan sát và giới hạn umask cho một script

```sh
umask
```

Trong một script tạo file nhạy cảm:

```sh
#!/bin/sh
umask 077

# Các file mới tạo bằng mode tương ứng về sau
# không cấp quyền group/other theo umask này.
```

`umask 077` hữu ích nhưng **không thay** việc tạo file bằng API an toàn, xác minh directory và tránh collision. Trên những filesystem có default ACL hoặc chính sách đặc biệt, mode cuối phải được kiểm tra trên chính runtime.

### 6.3. Đặt umask trong subshell khi thử nghiệm

```sh
(
  umask 077
  umask
)
```

Các thay đổi của umask trong subshell không sửa umask của shell cha. Nếu một thư viện bị `source` và gọi `umask 077`, umask **của caller** có thể bị thay đổi; thiết kế thư viện phải công bố side effect hoặc khôi phục trạng thái.

## 7. Directory tạm dùng chung không đồng nghĩa file bên trong được an toàn

Trên nhiều Unix-like OS, `/tmp` là directory dùng chung, thường có mode `1777`: cho phép nhiều user tạo file nhưng có **sticky bit** để hạn chế xóa/đổi tên entry của user khác theo quy tắc áp dụng.

```sh
ls -ld /tmp
```

Chỉ quan sát, không tự chỉnh `chmod` của `/tmp` hệ thống. Một số môi trường không sử dụng `/tmp` hoặc có mount namespace riêng; đường dẫn thực có thể do `TMPDIR`, container hoặc ứng dụng cung cấp.

### 7.1. Sticky bit giúp gì và không giúp gì?

Trên directory writable nhiều người, sticky bit hạn chế một số thao tác delete/rename entry đối với user không phù hợp. Nó **không**:

- Tự biến file mới thành `0600`.
- Chặn người khác đọc file nếu permission/ACL cho phép.
- Chặn một attacker **tạo sẵn tên** chưa tồn tại mà script định dùng.
- Thay thế kiểm soát symlink/hardlink race.
- Ngăn mọi user có quyền đặc biệt thao tác trên file.
- Bảo đảm dọn hết file khi process crash.

Vì vậy, `/tmp` có sticky bit vẫn đòi mỗi script **tạo file bằng cơ chế không đoán tên và kiểm soát mode ngay lúc tạo**.

### 7.2. Directory tạm riêng phù hợp hơn cho nhiều file

Một directory mode `0700` do job tạo có thể chứa nhiều file tạm mà user khác không thể đi vào, miễn directory và parent được tạo đúng cách.

```text
/tmp/worker.XXXXXXXX/       (mode 0700, minh họa)
    input.part
    intermediate.dat
    result.pending
```

Tuy nhiên, một directory riêng không bảo vệ khỏi chính process bị xâm nhập, owner, privileged user, backup/monitoring có quyền hoặc host khác truy cập qua shared volume. Quyền tối thiểu giảm phạm vi rủi ro chứ không phải bảo đảm bí mật tuyệt đối.

## 8. `TMPDIR`, `TEMP`, `TMP` và quyền chọn nơi đặt tệp tạm

Trên POSIX, nhiều utility quan tâm `TMPDIR` như một **gợi ý thư mục tạo tệp tạm**. Trên Windows, các API thường cung cấp temporary path từ cấu hình môi trường và OS, với các biến như `TEMP`/`TMP` tùy tool/runtime.

### 8.1. Không xem biến environment là nguồn đáng tin tuyệt đối

```sh
printf 'TMPDIR=%s\n' "${TMPDIR-<unset>}"
```

Một process có thể nhận `TMPDIR` do caller đặt. Nếu path đó trỏ tới directory bị user lạ kiểm soát hoặc không writable, tạo file có thể thất bại hay gây rủi ro.

Với job nhạy cảm, phải xét **trust boundary** và validate directory được cấp: nó có thuộc phạm vi cho phép, quyền/owner thích hợp, có là symlink bất ngờ, nằm trên volume mong muốn không?

### 8.2. Không hardcode `/tmp` ở mọi nền tảng

- Linux/Unix thường dùng `/tmp`, nhưng có thể có tmpfs, namespace hoặc policy riêng.
- macOS có location tạm do OS quyết định, thường không nên tự suy từ tên folder.
- Windows dùng temporary directory theo user/runtime API; `C:\Windows\Temp` không phải lựa chọn an toàn chung cho mọi account.
- CI/container có thể mount một writable temp volume khác.
- Một hệ bị khóa quyền ghi root filesystem có thể cần volume hoặc đường dẫn scratch được khai báo.

### 8.3. Tệp tạm có thể nằm trên ổ lưu trữ lâu dài

Tên “temporary” không có nghĩa **được mã hóa**, **nằm trong RAM**, hay **chắc chắn bị xóa khi reboot**. Nó có thể tồn tại trên filesystem thường, được snapshot/backup hoặc còn lại khi job crash. Không ghi token/secret vào temp file trừ khi thật sự cần và có retention/cleanup policy rõ ràng.

## 9. Tạo tệp tạm: tránh dự đoán tên và race

Ví dụ **không an toàn** nếu dùng trên directory dùng chung:

```sh
# Không chạy trong workflow thật:
# tmp=/tmp/report.$$.txt
# echo 'secret' > "$tmp"
```

`$$` có thể biểu diễn PID của shell, nhưng tên dễ dự đoán; attacker có thể tạo trước một file/symlink với tên đó. Một lệnh `>` có thể mở và truncate mục tiêu hiện có, làm dữ liệu đi sai nơi.

### 9.1. Một thiết kế đúng cần những thuộc tính gì?

- **Tạo nguyên tử**: kiểm tra “chưa tồn tại” và tạo file diễn ra như một operation không có cửa sổ race giữa chúng.
- **Tên khó đoán và không đụng nhau**: sử dụng nguồn ngẫu nhiên thích hợp do OS/tool quản lý.
- **Quyền ngay lúc tạo**: file riêng tư thường `0600`, directory riêng `0700`.
- **Đường dẫn directory tin cậy**: không tạo vào chỗ attacker hoàn toàn kiểm soát nếu có thể tránh.
- **Cleanup có kiểm soát**: chỉ xóa file/directory do process tạo và vẫn sở hữu.
- **Không follow symlink tùy ý**: dùng API có flags thích hợp khi rủi ro yêu cầu.
- **Không tự đổi file không thuộc job** khi path bị thao túng.

### 9.2. Vì sao `test -e` rồi `touch` không đủ?

```sh
# KHÔNG an toàn trong shared directory:
# if [ ! -e "$tmp" ]; then
#   : > "$tmp"
# fi
```

Giữa câu “không tồn tại” và “mở file”, một process khác có thể tạo file/symlink. Đây là **TOCTOU — time-of-check to time-of-use**. Cần dùng operation tạo có flag từ chối tên đã tồn tại, ví dụ `O_CREAT|O_EXCL` ở API thích hợp hoặc utility đáng tin như `mktemp` theo contract trên hệ đang dùng.

### 9.3. `mktemp` giúp gì?

Trên nhiều hệ Unix, `mktemp` tạo file/directory với tên được chọn an toàn hơn và mode hạn chế, theo thiết kế utility. Dù vậy, cú pháp template, flag và nơi đặt file có thể khác giữa GNU/Linux và BSD/macOS. **Không được giả định mọi implementation hỗ trợ mọi switch**; thử trên OS đích.

## 10. Mẫu Bash/POSIX shell dùng `mktemp` và cleanup

Ví dụ chỉ nên chạy trong môi trường thử được phép, nơi có `mktemp` hỗ trợ cách dùng này:

```sh
#!/bin/sh
set -eu
umask 077

tmp_file=$(mktemp) || {
    printf 'ERROR: cannot create temporary file\n' >&2
    exit 1
}

cleanup() {
    rm -f -- "$tmp_file"
}

trap 'cleanup' 0

printf '%s\n' 'sample output' > "$tmp_file"
cat "$tmp_file"
```

**Lưu ý về portability:** `mktemp` và cú pháp `rm --` có thể khác giữa utility/`sh` implementation. Trap `0` là cách biểu diễn hành động khi shell thoát trong POSIX `sh`; trên Bash, `EXIT` là tên thay thế quen thuộc. Ví dụ chỉ minh họa quy trình, không thay cho thư viện tạo temp file an toàn của ứng dụng production.

### 10.1. Sự an toàn nằm ở bước **tạo**, không chỉ ở `umask`

`mktemp` trên những implementation thường dùng tạo file mode `0600` và chọn tên không collision. `umask 077` là một lớp bảo vệ thêm cho file mới khác mà script tạo. Nếu bạn thay `mktemp` bằng `touch /tmp/fixed-name` rồi `chmod 600`, khoảng thời gian file được tạo/chứa dữ liệu trước `chmod` vẫn có thể nguy hiểm.

### 10.2. Chỉ dọn đúng đối tượng vừa tạo

Biến `tmp_file` phải đến từ **thao tác tạo thành công**; không tin giá trị input có thể trỏ tới file tùy ý. Lệnh `rm -f -- "$tmp_file"` chỉ phù hợp khi path vẫn được quản lý trong trust boundary thích hợp. Với môi trường chứa attacker có quyền thao túng directory, nên ưu tiên **directory tạm riêng** và API/file descriptor để giảm rủi ro path substitution.

### 10.3. Exit, signal và sự cố bất thường

Trap có thể giúp cleanup khi shell thoát qua những đường bình thường và một số signal nếu được xử lý. Nhưng **SIGKILL**, power loss, kernel crash hoặc process bị terminate không chạy được cleanup script. Không hứa “trap luôn xóa tệp tạm”. Với dữ liệu nhạy cảm, cần chính sách retention/garbage collection và tránh viết secret ra ổ nếu không cần.

### 10.4. Có thể dùng directory riêng cho nhiều artifact

Ví dụ trên hệ hỗ trợ `mktemp -d`:

```sh
#!/bin/sh
set -eu
umask 077

work_dir=$(mktemp -d) || exit 1
trap 'rm -rf -- "$work_dir"' EXIT

printf 'temporary result\n' > "$work_dir/result.txt"
cat "$work_dir/result.txt"
```

**Cảnh báo:** `rm -rf` là thao tác xóa đệ quy. Chỉ dùng trên directory **đã được tạo thành công, path được giữ nguyên và chưa bị attacker chiếm quyền**. Với dữ liệu production hay thư mục được chia sẻ, cách an toàn hơn là API cleanup theo danh sách file biết chắc hoặc thư viện quản lý lifecycle, không ghép một biến không tin cậy vào `rm -rf`.

## 11. Symlink, hardlink và TOCTOU: quyền đúng chưa đủ

Giả sử một job tin rằng `/tmp/job-output` là tệp của nó, vì “tên này chưa được dùng”. Nếu một process khác có thể tạo symlink mang tên đó tới một file nhạy cảm trước lúc job ghi, thao tác redirect có thể chạm vào **đối tượng khác ý định**.

### 11.1. Vì sao kiểm tra trước không bảo vệ thao tác sau?

```sh
# VÍ DỤ KHÔNG AN TOÀN; không áp dụng cho shared directory:
# if [ ! -L "$target" ] && [ ! -e "$target" ]; then
#     printf 'data\n' > "$target"
# fi
```

Hai lệnh kiểm tra `-L` và `-e` không khóa đường dẫn. Đối tượng filesystem có thể đổi giữa lần kiểm tra và lần mở. Với chương trình có yêu cầu bảo mật cao, phải dùng **API mở file dựa trên directory descriptor**, flags như `O_NOFOLLOW` / `O_EXCL` khi được hỗ trợ, và cơ chế hạn chế path traversal phù hợp OS. Shell script đơn giản không thể tái tạo mọi bảo đảm của API chỉ bằng nhiều lệnh `test` hơn.

### 11.2. Symlink ảnh hưởng cả tệp cấu hình

Một config path như `/srv/app/config/current.yaml` có thể là symlink trỏ tới một phiên bản. Điều này đôi khi là thiết kế deploy hợp lệ. Nhưng nếu attacker sửa được symlink hoặc directory cha, họ có thể khiến service đọc **cấu hình không mong muốn**.

Cần phân biệt:

- Symlink nằm trong trust boundary do deploy tool đáng tin quản lý.
- Symlink do user khác có thể thay trong shared directory.
- Path chứa nhiều thành phần có thể là symlink.
- Hardlink hoặc bind mount làm một path cùng trỏ đối tượng khác theo chính sách filesystem.

**Không tự xóa symlink production** khi chưa hiểu cách deploy/version rollback.

### 11.3. Xác minh pathname không thay thế file descriptor

Đối với phần mềm hệ thống cần bảo vệ chống attacker chủ động, mở file một lần bằng API kiểm tra flag/quyền thích hợp rồi sử dụng **file descriptor/handle đã mở** thường vững hơn so với liên tục re-resolve tên file giữa các thao tác. Việc chỉ chạy `realpath` rồi mở lại bằng path vẫn có thể chứa race nếu directory bị đối phương sửa.

## 12. Ghi tệp cấu hình mới: atomic replacement và quyền tối thiểu

Khi cập nhật config, kiểu ghi trực tiếp:

```sh
# Tránh dùng trong deploy quan trọng:
# printf '%s\n' "$new_config" > /srv/app/config/app.conf
```

có thể truncate file ngay lập tức; nếu process bị dừng giữa chừng, consumer có thể nhận config chưa đầy đủ. Giải pháp phổ biến là **tạo file mới trong cùng directory/FS**, thiết lập quyền/owner đúng, ghi hoàn tất, validate, rồi đổi tên/replace theo cơ chế atomic của filesystem.

### 12.1. Các bước logic cần đạt

1. Chọn directory chứa config mà **identity update được phép ghi**, nhưng user không tin cậy không thể thay thế file.
2. Tạo tệp staging với tên không collision và **quyền hạn chế ngay từ lúc tạo**.
3. Ghi nội dung đúng định dạng, encoding và newline.
4. Validate schema, không chứa secret bị in ra log.
5. Đặt owner/group/mode/ACL theo chính sách **trước khi publish**.
6. Khi các điều kiện thỏa, thực hiện rename/replace **trong cùng filesystem** theo tính năng OS.
7. Xác minh process runtime có thể đọc và parse config mới.
8. Có backup/rollback và phân biệt lỗi replace với lỗi ứng dụng reload.

### 12.2. Atomic rename không đồng nghĩa giao dịch hoàn chỉnh

Một phép `rename` trên cùng filesystem thường cho thấy **tên đích trỏ tới file cũ hoặc file mới**, tránh file bị ghi dở trên tên đích. Nhưng nó không tự bảo đảm:

- Data/metadata đã được flush bền vững qua power loss; có thể cần `fsync` file và directory.
- Consumer đã **reload** config mới.
- Các file config liên quan được update như một transaction nhiều file.
- ACL, ownership, SELinux label, xattrs đúng sau replace.
- Trên Windows, các sharing locks cho phép replace.
- Sự an toàn chống race nếu directory được attacker ghi.

Hãy dùng library/deployment mechanism có hợp đồng atomic/durable rõ khi config có tính sống còn. Không coi `mv` qua hai filesystem là atomic rename.

### 12.3. File bị replace có thể đổi owner, ACL và label

Quyền của file staging có thể **được mang theo** vào tên đích khi rename, thay vì giữ toàn bộ metadata của file đích cũ. Vì vậy, mặc dù nội dung config đúng, service có thể bất ngờ mất quyền đọc sau update. Một pipeline deploy phải kiểm tra **quyền, chủ sở hữu, ACL và security label của file mới** sau publish.

## 13. Tệp cấu hình riêng của người dùng và đường dẫn lựa chọn

Không phải mọi config đều ở `/etc`. Với ứng dụng per-user, đường dẫn thông dụng có thể được xác định bởi chuẩn **XDG Base Directory** trên nhiều Linux desktop hoặc quy tắc riêng của ứng dụng.

### 13.1. `HOME` và `XDG_CONFIG_HOME`

Trên môi trường hỗ trợ XDG:

```sh
printf 'HOME=%s\n' "${HOME-<unset>}"
printf 'XDG_CONFIG_HOME=%s\n' "${XDG_CONFIG_HOME-<unset>}"
```

`XDG_CONFIG_HOME` thường được ứng dụng tương ứng dùng để chọn directory cấu hình user (fallback thông dụng `$HOME/.config`). Tuy nhiên, một số ứng dụng không tuân XDG, và theo đặc tả XDG, đường dẫn tương đối trong biến môi trường này không có giá trị như path cấu hình chuẩn. Không tự áp quy tắc XDG cho mọi tool.

### 13.2. Chạy bằng `sudo` có thể làm đổi HOME và config

Nếu người dùng chạy:

```sh
# Ví dụ chỉ đọc:
id
printf 'HOME=%s\n' "$HOME"
```

trong terminal bình thường, rồi so với process khác chạy qua `sudo`, `HOME`, config path và credential **có thể khác** do policy. Không kết luận service không đọc được config vì mode sai khi thực ra nó đang tìm **file khác**.

### 13.3. Config file do env path chỉ định

Một ứng dụng có thể nhận biến `APP_CONFIG=/path/app.conf`. Hãy coi **giá trị path** là input cần xác minh:

- Có phải absolute path theo platform không?
- Có trỏ ra ngoài directory được cho phép qua `..` hoặc symlink không?
- File thuộc user đáng tin không?
- Directory cha có writable bởi attacker không?
- App có thể đọc file dưới identity thực không?
- File có được parse như **dữ liệu** thay vì thực thi shell code không?

Path xuất phát từ env không tự an toàn chỉ vì nó nằm trong một biến có tên hợp lệ.

## 14. Đừng `source` tệp cấu hình chưa đáng tin

Trong Bash hoặc POSIX shell:

```sh
# Chỉ dùng nếu đây là mã shell đáng tin, không phải dữ liệu tùy ý:
# . "/path/to/trusted-library.sh"
```

Dấu `.`/`source` **thực thi nội dung** trong shell hiện tại. Nếu một file “config” chứa dòng như `rm`, `curl`, function override hoặc `exit`, chúng có thể chạy với quyền của job. Đổi mode thành `0600` không tự làm **nội dung code** của file an toàn; attacker có quyền sửa từ trước vẫn có thể chèn mã.

### 14.1. Config có schema rõ tốt hơn shell code

Dữ liệu JSON/TOML/INI/YAML cần dùng **parser đúng định dạng** và validate kiểu, key, range, path, quyền. Không dùng `eval` hoặc biến input thành code để tránh viết parser.

### 14.2. Secret không nên nằm trong repo hay log

Một file chỉ đọc `0600` vẫn có thể bị lộ nếu:

- Nó được commit vào Git hoặc upload như artifact.
- Một dòng `set -x` in lệnh có token ra stderr.
- Script `cat` nội dung vào CI log.
- Tool crash sinh core dump/diagnostic chứa secret.
- Backup/monitoring có quyền ghi nhận nội dung theo chính sách.
- Process có quyền đọc bị xâm nhập.

Vì vậy “`chmod 600` xong là bí mật tuyệt đối” là kết luận sai. Với credential, cân nhắc secret manager, socket/FD, metadata service hoặc credential helper được phê duyệt.

## 15. ACL mở rộng trên Unix: kết quả không chỉ nằm ở `rwx`

Trên nhiều Linux có POSIX ACL, một file có thể cấp quyền cho user/group cụ thể ngoài owner/group/other cơ bản.

Ví dụ các lệnh **chỉ đọc**:

```sh
getfacl /path/to/app.conf
getfacl /path/to/config-dir
```

`getfacl` không phải utility POSIX phổ quát, có thể không có trong image. Nếu có, nó có thể hiển thị các entry như `user:service:r--`, `group:ops:r--` và `mask::r--`.

### 15.1. ACL mask có thể hạn chế quyền được cấp

Một named-user ACL entry ghi `rwx` không có nghĩa quyền hiệu lực luôn `rwx`: ACL mask có thể giới hạn effective access cho những entry thuộc nhóm liên quan. Đọc cả `mask`/`effective`, không chỉ một dòng.

### 15.2. Default ACL ảnh hưởng file sinh ra trong directory

Một directory có **default ACL** có thể ảnh hưởng ACL được thừa hưởng bởi file/child directory mới. Điều này giải thích vì sao `umask 077` hoặc `chmod` được dùng nhưng kết quả ACL thực tế khác kỳ vọng trên một filesystem hỗ trợ ACL.

**Không giải quyết bằng cách `chmod -R 777`**. Lệnh đó mở quyền quá rộng và có thể phá policy. Phải biết ai cần quyền nào và điều chỉnh ở cấp owner/group/ACL/default ACL theo quy trình được ủy quyền.

### 15.3. Những hạn chế khác ngoài ACL

- **SELinux/AppArmor**: policy có thể deny dù POSIX bits có vẻ cho phép.
- **Mount read-only**: không ghi được dù directory có `w`.
- **Filesystem/network share**: permission server-side, root squash hoặc ACL mapping.
- **Immutable attributes** (hệ hỗ trợ): file có thể không sửa/xóa được.
- **Quota/disk full**: có thể báo lỗi không ghi được nhưng không phải lỗi permission.
- **Container bind mount**: UID/GID bên trong và bên ngoài có thể map khác.

Lệnh `ls -l` chỉ là **một phần bằng chứng** của access check, không phải toàn bộ verdict.

## 16. Redirect stdout và lỗi “Permission denied” do shell mở file

Trong shell, một câu:

```sh
some-command > /path/to/output.txt
```

thường khiến **shell thực hiện việc mở file đích để redirect** trước khi chạy command. Vì vậy, quyền cần thiết để mở `output.txt` thuộc context của shell thực hiện redirection, không nhất thiết thuộc executable `some-command`.

### 16.1. Vì sao `sudo echo ... > file` có thể thất bại?

```sh
# Ví dụ minh họa; KHÔNG chạy trên file cấu hình thật:
# sudo echo 'value' > /etc/example/app.conf
```

Trong một shell thông thường, dấu `>` được shell gọi `sudo` xử lý, **trước khi** chương trình `echo` được chạy qua `sudo`. Nếu shell ban đầu không có quyền ghi `/etc/example/app.conf`, redirection vẫn thất bại dù `echo` được yêu cầu chạy với quyền cao.

Không sửa bằng cách cấp write-to-everyone cho config. Nếu thực sự được ủy quyền thay file hệ thống, dùng quy trình deploy/privileged helper rõ ràng, staging + validation, backup và quyền chính xác.

### 16.2. `tee` cũng có trust boundary của riêng nó

Lệnh `tee` có thể mở file dưới identity của **process tee** thay vì shell dùng redirection. Nhưng điều đó **không** làm nó an toàn để ghi secret tùy ý: nội dung qua stdin/stdout, quyền elevated và việc truncate file vẫn cần kiểm soát. Đừng sử dụng `sudo tee` như “đường tắt” thay quy trình triển khai có phê duyệt.

### 16.3. Đừng để `set -x` làm rò dữ liệu

```sh
# Không bật trace khi lệnh chứa secret:
# set -x
# printf '%s\n' "$APP_TOKEN" > "$config"
```

Shell xtrace có thể ghi command cùng giá trị đã mở rộng lên stderr/log. Một secret file `0600` vẫn có thể bị lộ qua log. Với job tự động, giảm lượng dữ liệu chẩn đoán và mask secret ở cả stdout/stderr theo chính sách.

## 17. Script đọc config và lỗi “tồn tại nhưng không mở được”

Trường hợp giả định:

```text
/srv/app/                 drwxr-xr-x root root
/srv/app/private/         drwx------ root root
/srv/app/private/app.yml  -rw-r--r-- root root
```

Process chạy bằng `appuser` không thuộc root. Dù file `app.yml` có `r` cho others, `appuser` thiếu `x` trên `private/`, vì vậy không đi qua directory để mở file theo path trên.

### 17.1. Cách sửa không phải mở toàn bộ directory

Các hướng hợp lý (cần quyền sở hữu/phê duyệt) gồm:

- Cho process runtime một **group** được phép traverse/read directory/config đúng phạm vi.
- Dùng ACL cấp `x` trên directory và `r` trên file cho service identity khi phù hợp.
- Di chuyển config sang location được thiết kế cho ứng dụng với quyền đúng.
- Dùng secret manager/credential injection phù hợp thay vì cho service đọc file trực tiếp.
- Kiểm tra lại runtime UID/GID, ACL mask, mount và policy.

Mở `chmod 755` cho một directory chứa nhiều secret có thể làm lộ cả **tên file và cấu trúc**, kể cả khi file riêng bị hạn chế. Cân nhắc `--x` (traverse mà không list) trong một số trust model và ACL phù hợp.

### 17.2. Sai user có thể trông giống sai permission

Một config thuộc `alice` mode `0600` sẽ không được đọc bởi job chạy `ci-agent` nếu không được cấp thêm quyền. Không sửa mode thành `0644` chỉ vì đã thấy “Permission denied”: trước hết xác định job **đáng lẽ phải chạy dưới identity nào**.

## 18. Windows: NTFS ACL và access token mới là mô hình chính

Windows NTFS sử dụng **Access Control Lists (ACL)** và security descriptors. Một file có owner và **DACL** (discretionary access control list) gồm các entry allow/deny cho user, group hoặc principal. Process truy cập theo **access token**, loại quyền được yêu cầu và các cơ chế bảo vệ khác của Windows.

| Khái niệm Unix | Khái niệm Windows gần tương ứng | Không được đồng nhất |
| --- | --- | --- |
| UID/GID | User SID, group SIDs trong access token | Token có trạng thái enabled/deny-only, UAC và privileges |
| File mode `0600` | NTFS ACL giới hạn đọc/ghi cho owner/principals | Không có phép chuyển 1:1 giữa rwx mode và mọi NTFS rights |
| Directory `x`/search | Traverse/check directory và quyền enumerate | Windows có chi tiết traverse privilege/ACL riêng |
| `chmod`/`chown` | ACL editor, `icacls`, owner/security APIs | Ownership không tự đồng nghĩa Full Control |
| POSIX ACL | NTFS DACL/ACE | Inheritance và deny/allow semantics khác |
| Sticky bit | Các quyền delete/child và share semantics | Không có phép tương đương trực tiếp |

### 18.1. Đọc ACL bằng PowerShell

Trong PowerShell trên Windows, khi file tồn tại và identity có quyền đọc metadata:

```powershell
$path = 'C:\Example\config\app.json'
Get-Acl -LiteralPath $path | Format-List Owner, Access
```

`C:\Example\...` chỉ minh họa và có thể chưa tồn tại. `Get-Acl` giúp đọc security descriptor/ACE, nhưng **không tự chứng minh** một account cụ thể sẽ mở file thành công: phải xét token, inheritance, policy, sharing mode, loại access, deny ACE và file system.

### 18.2. Đọc ACL bằng `icacls`

```bat
rem Chỉ minh họa khi đường dẫn có thật:
rem icacls "C:\Example\config\app.json"
rem icacls "C:\Example\config"
```

Chạy `icacls` không có tham số thay ACL là cách quan sát. **Không copy** các lệnh `/grant Everyone:F`, `/reset` hoặc `/inheritance:r` từ ví dụ Internet vào directory cấu hình production. Chúng có thể thay phạm vi truy cập của nhiều principal và ảnh hưởng ứng dụng.

### 18.3. Ký hiệu rights Windows

Những ký hiệu thường gặp trong output `icacls`:

- `(F)`: Full control.
- `(M)`: Modify.
- `(RX)`: Read and execute.
- `(R)`: Read.
- `(W)`: Write.
- `(I)`: ACE được thừa hưởng.
- `(OI)` / `(CI)`: cờ inheritance theo object/container trong các ACL áp dụng.

Không suy ký hiệu này thay thế toàn bộ quyền NTFS chi tiết; ACE có thể chứa advanced rights, deny, inheritance flags và restrictions theo security descriptor.

### 18.4. Owner chưa chắc có thể mở file đọc dữ liệu

Trên Windows, **là owner** không phải bảo đảm sẽ được cấp mọi data access right. Owner có những khả năng nhất định đối với security descriptor theo policy, nhưng thao tác mở file để đọc/ghi vẫn phải vượt access checks và restriction liên quan. Không coi `Owner: Alice` trong `Get-Acl` là bằng chứng Alice luôn đọc được secret.

## 19. NTFS inheritance và thư mục tạm trên Windows

Các file mới trên NTFS thường có ACL chịu tác động của security descriptor khi tạo và **ACE thừa hưởng** từ directory cha theo cơ chế của Windows. Do đó, một file mới trong directory shared có thể có quyền đọc rộng hơn bạn nghĩ, kể cả khi app chỉ định một tên ngẫu nhiên.

### 19.1. Random name khác private ACL

Một tên `Temp\file-8F4...tmp` khó đoán không tự bảo vệ nội dung nếu DACL cho phép các user khác đọc directory/file. Ngược lại, directory riêng được ACL bảo vệ giúp giới hạn ai có thể enumerate/traverse/open các file bên trong.

**Quy tắc:** Kiểm soát **cả nơi tạo, ACL của directory và ACL của file**, không dựa vào tính ngẫu nhiên của filename như security boundary duy nhất.

### 19.2. Chọn đúng temp directory từ API

Trong PowerShell/.NET trên Windows:

```powershell
[System.IO.Path]::GetTempPath()
```

API trả temp path theo cơ chế runtime/OS, không tự xác nhận mọi process được phép ghi, không chứng minh path đã có ACL chỉ dành riêng cho user, và không nói file đã được tạo.

Không hardcode `C:\Windows\Temp`, `C:\Temp` hoặc đường dẫn user profile khác mà không có hợp đồng rõ.

### 19.3. `GetTempFileName` khác `GetRandomFileName`

Trong .NET:

```powershell
[System.IO.Path]::GetTempFileName()
```

API này **tạo một file tạm trống** trong temp directory theo hợp đồng runtime được dùng và trả path; điều đó khác với việc chỉ sinh tên. Nó có thể gây side effect tạo file thật, nên không chạy chỉ để “in một tên đẹp” trên máy production.

Ngược lại:

```powershell
[System.IO.Path]::GetRandomFileName()
```

trả một tên ngẫu nhiên dạng chuỗi **mà không tạo file**; nếu sau đó ghép path rồi mở file bằng cách không kiểm tra collision nguyên tử, vẫn có race. Cũng cần lưu ý `GetTempFileName` có giới hạn/behavior khác nhau theo phiên bản .NET; ứng dụng production phải kiểm tra API/runtime cụ thể.

### 19.4. Temp ACL có thể khác khi chạy với service account

Temp path và DACL có thể khác giữa interactive user, Administrator, scheduled task, LocalSystem, container và CI service. Một file temp được user tương tác tạo sẵn có thể không thể đọc bởi service — hoặc ngược lại. **Đừng dùng một temp directory per-user làm kênh chia sẻ giữa hai identity** trừ khi thiết kế ACL/lifecycle cho việc chia sẻ ấy.

## 20. Windows: quyền xóa/đổi tên và file đang mở

Trên Windows, xóa hoặc replace file có thể phụ thuộc:

- NTFS rights như **Delete** đối với file và/hoặc **Delete Child** trên directory theo quy tắc.
- Những **sharing modes** mà process đang giữ file handle cho phép hay từ chối.
- File được antivirus/indexer/backup/app khác mở.
- Reparse points, ACL inheritance và filesystem policy.
- Controlled Folder Access và những cơ chế bảo vệ bổ sung.

Do đó, lỗi “file is being used by another process” **không đồng nghĩa** file thiếu quyền POSIX `w`. Một script retry khi file bị lock cần timeout, backoff và log rõ; không tự cấp `Full Control` cho mọi principal để giải lỗi share violation.

### 20.1. PowerShell đọc file config

```powershell
$path = 'C:\Example\config\app.json'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    # Chỉ đọc nếu đây là file bạn được phép xem:
    Get-Content -LiteralPath $path -ErrorAction Stop
}
```

**Lưu ý bảo mật:** Đừng in file chứa token/secret vào console/log. `Test-Path` chỉ là phép kiểm tra tồn tại/loại đối tượng lúc quan sát, **không bảo đảm** lần `Get-Content` sau không gặp race hoặc quyền đã đổi.

### 20.2. `Remove-Item` và symlink/reparse point

Các thao tác xóa trong PowerShell có hành vi phụ thuộc phiên bản, provider và loại reparse point. Nếu một path từ user input hoặc directory shared có thể bị thay, không thực hiện `Remove-Item -Recurse -Force` theo path đó mà thiếu kiểm tra ownership/trust boundary. Dùng API/lifecycle quản lý temp của ứng dụng khi cần bảo đảm mạnh.

## 21. CMD: redirect và file cấu hình trên Windows

Trong CMD, những lệnh sau có thể ghi file:

```bat
rem Chỉ minh họa, không thực thi trên dữ liệu quan trọng:
rem echo demo> "C:\Example\output.txt"
rem echo more>> "C:\Example\output.txt"
```

- `>` thường tạo/truncate file output theo quyền process CMD.
- `>>` nối thêm, nếu có quyền mở/append tương ứng.
- Dấu quote giúp bảo vệ đường dẫn có khoảng trắng; quote **không cấp thêm quyền**.
- Nếu path trỏ tới directory được bảo vệ, lỗi access vẫn xảy ra dù lệnh `echo` là builtin.

### 21.1. CMD `set` không cập nhật ACL

```bat
set "TEMP=C:\Example\Temp"
```

chỉ sửa environment của CMD process hiện tại; nó **không tạo directory**, không cấp quyền ghi và không chứng minh temp path an toàn. Một chương trình con được CMD tạo sau đó có thể nhận TEMP mới rồi thất bại vì path không tồn tại/không writable.

### 21.2. Chạy CMD bằng Administrator không sửa cấu hình root cause

Nếu một batch cần ghi vào `C:\ProgramData\App\Config`, trước hết hãy xác định **identity runtime**, quyền cần cấp và owner của directory, không vội chạy toàn batch với UAC elevation. Quyền cao có thể khiến batch làm được nhiều thao tác ngoài mong muốn và lấy environment/credential khác user thường.

### 21.3. Không đặt secret trong command line hoặc tệp tạm qua `echo` bừa bãi

```bat
rem KHÔNG khuyến nghị:
rem echo SUPER_SECRET> "%TEMP%\token.txt"
```

Command line, command echo, history/log của launcher và ACL temp directory có thể khiến secret bị lộ. Nên dùng credential store/secret manager hoặc một API trao đổi secret được thiết kế cho mục tiêu.

## 22. File tạm và file config khi chạy dưới cron, CI, container, service

| Runtime | Nguyên nhân thường gặp của lỗi | Điều cần xác minh |
| --- | --- | --- |
| Cron trên Linux | UID, HOME, umask, TMPDIR/PWD khác terminal | `id`, umask, path tuyệt đối, process env |
| systemd service | `User=`/`Group=`, DynamicUser, sandbox, ProtectSystem, directory access | Unit policy, runtime identity, writable state dirs |
| CI runner | Shared workspace, artifact ACL, job user, secret injection | Runner user, job isolation, temp path, cleanup |
| Container | UID/GID mapping, read-only root FS, bind mount ownership | UID/GID bên trong/host, mount options |
| Kubernetes workload | `runAsUser`, `fsGroup`, volume modes, projected secrets | Pod security context và volume policy |
| Task Scheduler | Tài khoản, “Start in”, UAC, profile/temp path | Task action/account và ACL thực tế |
| Windows Service | Service SID, access token, NTFS inheritance | DACL, service account, share mode |
| SSH remote command | User, HOME, permission/policy host khác | Đo trên remote process, không chỉ local |
| NFS/SMB shared volume | Server ACL, root squash, identity mapping | Quy tắc ở server và client cùng lúc |

### 22.1. Container: root trong container không phải bảo đảm quyền trên mount

Một container có process UID `0` nhưng bind mount tới filesystem host có mapping/ACL khác. Trên các hệ có user namespace hoặc rootless container, “root” bên trong có thể ánh xạ UID khác bên ngoài. Vì vậy, lỗi permission khi ghi volume cần kiểm tra **UID/GID mappings, owner, mount mode và policy**, không chỉ chạy `id -u`.

### 22.2. Read-only filesystem và writable scratch

Một container root filesystem được cấu hình read-only có thể đọc ứng dụng nhưng không ghi tệp tạm trong đường dẫn mặc định. Cách phù hợp là cung cấp **writable temp/work volume** hoặc sử dụng memory-backed storage theo policy, với owner/permissions đúng, thay vì tắt toàn bộ cơ chế read-only để tránh một file tạm.

### 22.3. Secret được mount như file có vòng đời riêng

Kubernetes/projected secrets, service managers và một số secret stores có thể mount secret files dưới dạng read-only, cập nhật bằng cơ chế thay symlink/volume, hoặc đặt owner/mode theo runtime policy. Application chỉ nên **đọc**, không cố `chmod`/`chown`/ghi đè trực tiếp lên nơi mount. Xác định hợp đồng về rotation/reload và quyền đọc thực tế.

### 22.4. Shared CI workspace và cleanup giữa jobs

Nếu nhiều job tái sử dụng workspace:

- Không tạo tên tạm cố định trùng nhau.
- Không để file chứa token tồn tại ngoài lifecycle của job.
- Không cho job user khác đọc artifact nhạy cảm.
- Không tự xóa `/tmp/*` hoặc workspace của job khác.
- Không cho phép PR/input chưa tin cậy chọn tùy ý config path chạy với credential đặc quyền.
- Không đặt path do worker khác kiểm soát lên `PATH` khi chạy công cụ có secret.

Một bước “dọn dẹp” sai path có thể nghiêm trọng hơn lỗi tạo file ban đầu; quyền và ownership phải nằm trong thiết kế cleanup.

## 23. Logging và chẩn đoán mà không làm lộ secret

Một job báo lỗi:

```text
ERROR: Permission denied: /srv/app/private/credentials.json
```

Để điều tra, bạn có thể cần đường dẫn, UID/GID, file mode, ACL và mount policy; **không cần** in nội dung file secret.

### 23.1. Mức log có ích

- Operation thất bại: read, create, append, replace, delete?
- Path đã được chuẩn hóa theo chính sách nhưng **đã mask thông tin nhạy cảm** nếu cần.
- Runtime user, group, process, container/service identity phù hợp.
- Owner, permission bits/ACL của file **và parent directory**.
- Filesystem/mount state hoặc service security policy có liên quan.
- Error code/errno hoặc exception cụ thể.
- Lần tạo/mở file nào thực sự thất bại, trước hay sau khi có dữ liệu?

### 23.2. Những thứ không nên đưa vào log

- Nội dung `credentials.json`/private key.
- Toàn environment chứa `TOKEN`, `PASSWORD`, `SECRET`.
- File names nội bộ quá nhạy cảm nếu log công khai.
- `set -x` hoặc verbose dump mà chưa kiểm tra masking.
- Full command line chứa credential.
- Output `Get-Content` cho secret chỉ để chứng minh quyền đọc.

### 23.3. “Permission denied” có thể là tên chung của nhiều lỗi

Trên Unix, `EACCES` và `EPERM` có thể xuất hiện theo trường hợp khác nhau. Trên Windows, `UnauthorizedAccessException` và `IOException` có thể mô tả thiếu quyền, share violation, path là directory, hoặc policy khác nhau.

Không suy “thiếu write bit” chỉ vì mọi ứng dụng đều dịch exception thành “permission error”. Hãy giữ nguyên mã lỗi gốc, path operation và bước tái hiện.

## 24. Quy trình chẩn đoán có hệ thống

### Bước 1 — Xác định đúng thao tác thất bại

Lệnh được yêu cầu **đọc config có sẵn**, **tạo temp file**, **append log**, **replace config** hay **cleanup**? Mỗi thao tác có yêu cầu quyền khác nhau.

### Bước 2 — Xác định process thực hiện thao tác

- POSIX: `id`, `id -u`, `id -Gn` và process launcher.
- Windows: `whoami`, token/UAC, service/task identity.
- CI/container: UID/GID mappings, runner account, mount/volume identity.

Đừng thay đổi quyền dựa trên user của **terminal local** nếu lỗi xảy ra trong process remote/service.

### Bước 3 — Xác minh path tuyệt đối và working directory

Một script dùng `./config.yml` có thể tìm nhầm file do `PWD`/“Start in” khác. Với ứng dụng cần config cạnh script, resolve path theo interpreter hỗ trợ; đừng tự `cd` trong profile để che lỗi.

### Bước 4 — Kiểm tra file **và directory cha**

- File có tồn tại và là regular file không?
- Directory cha và tất cả ancestor cho phép traverse/search không?
- Parent có quyền tạo/xóa entry theo operation không?
- Owner/group/mode/ACL có phù hợp runtime identity không?
- Có symlink, reparse point hoặc mount bất thường không?

### Bước 5 — Kiểm tra các lớp kiểm soát bổ sung

- POSIX ACL mask/default ACL.
- SELinux/AppArmor hoặc filesystem flags.
- Read-only mount, quota/full disk, bind mount.
- Windows DACL inheritance, deny entries, sharing locks, UAC/policy.
- Network share ACL/server permission.

### Bước 6 — Kiểm tra cách tạo và vòng đời

- Tên file tạm có được tạo **nguyên tử** không?
- Mode/ACL có đủ hạn chế **ngay tại tạo** không?
- Có thể bị TOCTOU/path substitution không?
- Cleanup có chỉ xóa đúng file/directory của job không?
- Config update có staging, validate và replace đúng không?

### Bước 7 — Sửa đúng lớp, không mở quyền quá rộng

Một kết quả hợp lệ có thể là đổi identity runner, sửa group/ACL theo policy, chọn temp directory riêng, sửa mount, hoặc thay cách tạo file bằng API an toàn. Không mặc định giải pháp là `chmod -R 777`, `sudo` hay cấp `Everyone:F`.

### Bước 8 — Kiểm chứng bằng runtime thực

Sau sửa, chạy lại **chính process/job** thất bại. Xác minh thao tác read/write/replace/cleanup, quyền của **file mới tạo**, mã thoát, stderr và dữ liệu không bị lộ.

## 25. Ma trận chẩn đoán nhanh

| Triệu chứng | Nguyên nhân đáng kiểm tra đầu tiên | Điều không nên làm |
| --- | --- | --- |
| File `0644` nhưng service không đọc được | Parent directory thiếu `x`/ACL/policy | `chmod 777` toàn cây |
| Directory có `r` nhưng không vào được | Thiếu `x`/traverse | Chỉ tăng `r` trên file |
| `/tmp` có `1777`, secret vẫn lộ | Temp file mode/ACL quá rộng | Tin sticky bit là mã hóa |
| Job tạo `/tmp/job.$$` lỗi bất thường | Collision/symlink/TOCTOU | Kiểm tra rồi `touch` lần nữa |
| `chmod 600` sau khi ghi | Giai đoạn tạo có thể đã lộ dữ liệu | Chỉ bảo vệ sau khi write |
| `sudo echo ... > file` báo deny | Redirect do shell caller mở | Mở quyền config ra cho everyone |
| File mới thay thế đọc không được | Staging owner/mode/ACL/label khác | Kết luận parser bị lỗi ngay |
| Script đọc config khác khi chạy `sudo` | HOME/identity/config path đổi | Copy secret sang HOME của root bừa |
| CI cleanup xóa file job khác | Path/scope cleanup sai | `rm -rf "$UNKNOWN"` |
| Container không ghi được `/tmp` | Read-only FS hoặc temp mount khác | Tắt toàn bộ security policy |
| Windows file có owner đúng nhưng deny | NTFS ACL/token/share policy | Cho owner Full Control bừa |
| `GetTempFileName` tạo file ở chỗ shared | Temp directory và ACL cần xác minh | Coi random name là private |
| Config secret xuất hiện trong CI log | `set -x`/`cat`/tool verbose | Chỉ `chmod 600` rồi bỏ qua log |
| Xóa file Windows báo file in use | Handle sharing lock | Cấp `Everyone:F` |
| Directory config có write bởi untrusted user | Có thể thay config dù file readonly | Chỉ nhìn mode file |

## 26. Mẫu thực hành an toàn và giới hạn của phép kiểm tra

### 26.1. Kiểm tra một config trong shell POSIX (không in secret)

```sh
#!/bin/sh
set -eu

config=${APP_CONFIG:-"$HOME/.config/example/app.conf"}

if [ ! -f "$config" ]; then
    printf 'ERROR: config is missing or inaccessible\n' >&2
    exit 2
fi

if [ ! -r "$config" ]; then
    printf 'ERROR: config is not readable\n' >&2
    exit 3
fi

# Tiếp tục bằng parser dữ liệu đáng tin, không in secret.
printf 'Config passed preliminary checks\n'
```

Giới hạn:

- `-f` và `-r` là **kiểm tra sơ bộ**, không khóa file hoặc bảo đảm path/ACL vẫn giữ nguyên khi mở.
- `APP_CONFIG`/`HOME` có thể bị override; phải kiểm soát trust boundary của config path.
- `-f` có thể thất bại do thiếu quyền traverse, không chỉ do file thật sự không tồn tại.
- Chương trình thực phải **mở file và xử lý lỗi mở/parse**. Không dùng kết quả `test -r` thay access check.
- Nếu attacker có thể thay path, ưu tiên API mở file với handle/descriptor và policy symlink thay vì kiểm tra rồi mở lại bằng tên.

### 26.2. Temp directory riêng và cleanup

```sh
#!/bin/sh
set -eu
umask 077

# Yêu cầu implementation mktemp có hỗ trợ -d.
workdir=$(mktemp -d) || {
    printf 'ERROR: cannot create temp work directory\n' >&2
    exit 1
}

trap 'rm -rf -- "$workdir"' 0

printf '%s\n' 'intermediate data' > "$workdir/step.txt"
```

`workdir` phải là path do job **tự tạo thành công**, không nhận từ user input hoặc overwrite ngẫu nhiên. `rm -rf` xóa đệ quy, cần kiểm soát ownership và trust boundary của temp location; trap không chạy khi power loss/SIGKILL. Với threat model attacker có thể thay directory path, dùng API/library quản lý file descriptor và cleanup an toàn hơn.

### 26.3. PowerShell đọc thông tin temp path và ACL

Trên Windows PowerShell có WindowsIdentity:

```powershell
$path = [System.IO.Path]::GetTempPath()

[pscustomobject]@{
    TempPath = $path
    User     = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
} | Format-List

Get-Acl -LiteralPath $path | Format-List Owner, Access
```

`GetTempPath` chỉ trả path; nó **không tạo file** hay bảo đảm DACL private. `Get-Acl` là thông tin ACL tại thời điểm đọc, không khẳng định process có token khác cũng truy cập được.

### 26.4. Sơ đồ cấp config cho process runtime

```text
Launcher / secret manager được ủy quyền
             |
             +-- xác nhận identity và quyền
             |
             +-- tạo nguồn secret có ACL phù hợp
                      |
                      +-- cấp path hoặc handle cho process cần đọc
                      |
                      +-- app đọc/parse mà không in secret
                      |
                      +-- rotation và cleanup theo chính sách
```

Truyền path không tự cấp quyền: process vẫn cần traverse directory và mở file. API handle/socket hoặc secret manager có thể giúp giảm sự tồn tại của secret trên ổ lưu trữ.

## 27. Bài thực hành theo tình huống

Các bài chủ yếu yêu cầu **giải thích kết quả**, không cần thay quyền trên máy thật hoặc đọc secret production.

### Bài A — Owner đọc được nhưng service bị deny

File mode `0600` thuộc `alice`, service chạy `appuser`.

**Đáp án:** `0600` chỉ cho owner read/write. `appuser` thường không có quyền đọc; cần thiết kế service identity, group/ACL hoặc secret injection, không tự đổi `0644` nếu chứa secret.

### Bài B — File có quyền `r` cho others, sao vẫn không mở được?

```text
drwx------ root root /srv/app/private
-rw-r--r-- root root /srv/app/private/data.conf
```

**Đáp án:** User khác root thiếu `x` trên `private` để traverse path. `0644` trên file không đủ.

### Bài C — Directory mode `0711`

Một user thuộc nhóm others biết tên file nằm trong directory `0711`.

**Đáp án:** Others có `x` để traverse path đã biết nhưng không có `r` để liệt kê entry. Mở file còn phụ thuộc quyền của chính file và các ancestor.

### Bài D — File mode `0444` vẫn bị xóa

User có `w+x` trên directory cha và không có sticky bit/policy cản.

**Đáp án:** Unlink entry thường cần quyền trên **directory cha**; mode file `0444` không đủ chống xóa.

### Bài E — Umask `0077`

Chương trình tạo regular file với requested mode `0666`.

**Đáp án:** Mode cơ bản thường thành `0600` trước khi xét default ACL/chính sách bổ sung.

### Bài F — Umask và directory mới

Process yêu cầu mode `0777` để tạo directory, umask là `0027`.

**Đáp án:** Mode cơ bản thường thành `0750`: owner toàn quyền, group đọc/traverse, others không có quyền.

### Bài G — Vì sao `chmod 600` sau khi ghi secret chưa đủ?

**Đáp án:** Trước khi `chmod` chạy, file có thể đã được tạo với mode/ACL rộng hơn và nội dung bị đọc. Cần tạo với quyền hạn chế ngay từ đầu, không chỉ sửa sau khi đã có dữ liệu.

### Bài H — `/tmp` có sticky bit thì secret có an toàn?

**Đáp án:** Không mặc định. Sticky bit hạn chế một số thao tác unlink/rename của user khác, không tự cấp mode `0600` hoặc mã hóa nội dung file.

### Bài I — Tên temp chứa PID

```text
/tmp/report.12345
```

**Đáp án:** PID là giá trị dễ đoán; process khác có thể tạo sẵn file/symlink. Dùng utility/API tạo nguyên tử với tên không collision.

### Bài J — `test -e` rồi `touch`

**Đáp án:** Không đủ an toàn trong directory dùng chung vì TOCTOU. Giữa test và open, đối tượng có thể được thay.

### Bài K — `mktemp` có tự bảo đảm cleanup sau SIGKILL?

**Đáp án:** Không. Trap không chạy khi `SIGKILL`, power loss hoặc OS crash; cần retention/cleanup policy nếu file có thể bị bỏ lại.

### Bài L — `TMPDIR` trỏ tới directory không writable

**Đáp án:** Một utility dùng TMPDIR có thể không tạo temp được. Kiểm tra path, owner/mode, ACL và runtime identity; không tự thay quyền directory shared.

### Bài M — Tệp temporary có mặc định nằm trong RAM?

**Đáp án:** Không. Temp có thể nằm trên filesystem lưu trữ dài hạn, bị backup/snapshot hoặc còn lại sau crash.

### Bài N — Thư mục config có quyền ghi bởi user lạ

File `app.conf` mode `0400` nhưng directory cha writable bởi attacker.

**Đáp án:** Attacker có thể thay directory entry trong những điều kiện phù hợp. Chỉ làm file readonly không bảo vệ khỏi replace khi directory không đáng tin.

### Bài O — Vì sao `sudo echo value > config` bị deny?

**Đáp án:** Shell của caller thường mở target cho `>` **trước khi** chạy `echo` qua `sudo`. Quyền shell caller có thể không đủ. Sửa bằng quy trình deploy có thẩm quyền, không mở write-to-everyone.

### Bài P — `set -x` trong shell có thể lộ secret?

**Đáp án:** Có. Trace có thể ghi các biến đã expand hoặc command chứa token ra stderr/log; `chmod 600` trên file đích không ngăn được leak qua log.

### Bài Q — `mktemp -d` thường tạo directory với mode nào?

**Đáp án:** Các implementation phổ biến cố tạo directory private với quyền hạn chế, thường `0700` trước các policy bổ sung. Kiểm tra contract và mode thực trên OS đích, không giả định mọi variant như nhau.

### Bài R — ACL mask hạn chế named user?

ACL có `user:app:rwx` nhưng effective permission chỉ `r--` theo mask.

**Đáp án:** ACL mask có thể hạn chế quyền có hiệu lực; phải đọc `mask`/`effective` chứ không chỉ dòng `user:app:rwx`.

### Bài S — Tệp vẫn bị deny dù mode và group đúng

Máy Linux có SELinux/AppArmor policy hoặc mount read-only.

**Đáp án:** Access control ngoài mode bits có thể chặn thao tác. Kiểm tra chính sách/mount ở đúng runtime thay vì `chmod -R 777`.

### Bài T — Container root nhưng không ghi được bind mount

**Đáp án:** UID/GID mapping, rootless container, host ACL hoặc mount read-only có thể chặn. Không tự kết luận root trong container phải ghi được mọi file của host.

### Bài U — File config bị replace, service bỗng không đọc được

**Đáp án:** File staging có thể mang owner, mode, ACL hoặc security label khác file cũ. Validate nội dung thôi chưa đủ; phải kiểm tra metadata và identity của service sau publish.

### Bài V — `mv` có bảo đảm bền vững sau mất điện?

**Đáp án:** Rename trong cùng filesystem thường atomic về tên, nhưng không bảo đảm durability khi power loss nếu thiếu quy trình flush phù hợp. Nó cũng không làm service tự reload config.

### Bài W — Windows temp file có tên ngẫu nhiên, người khác có đọc được?

**Đáp án:** Tùy NTFS DACL của file/directory và access token. Tên khó đoán không thay thế private ACL.

### Bài X — `GetTempFileName` có tạo file thật không?

**Đáp án:** Có, theo API của .NET nó tạo tệp tạm trống và trả tên. `GetRandomFileName` chỉ sinh tên, không tự tạo.

### Bài Y — PowerShell `Get-Acl` thấy owner là Alice

**Đáp án:** Không tự kết luận Alice có quyền đọc/ghi mọi thứ. Phải xét DACL, deny ACE, token, sharing mode và policy khác.

### Bài Z — Windows báo “file in use” khi xóa

**Đáp án:** Có thể do handle của process khác không cho phép share-delete; không đơn giản là thiếu `Write`. Cần quản lý handle/lifecycle và retry giới hạn, không cấp `Everyone:F`.

### Bài AA — Task Scheduler đọc config khác terminal

**Đáp án:** Kiểm tra account/token, HOME/profile, working directory, config path và DACL trong task process. Đừng suy từ user đang mở CMD.

### Bài AB — Secret file được mount read-only trong Kubernetes

**Đáp án:** Application thường chỉ nên đọc; không cố `chmod`/ghi trực tiếp lên mount. Quản lý quyền và rotation theo Kubernetes/secret delivery policy.

### Bài AC — Config là YAML, có nên `source` trong Bash?

**Đáp án:** Không. `source` chạy **shell code**, không parse YAML an toàn. Dùng parser YAML đáng tin và validate cấu hình.

### Bài AD — Cách khắc phục một lỗi temp permission đáng tin nhất?

**Đáp án:** Ghi operation lỗi → xác định runtime identity → kiểm tra path, directory cha, ACL/mount/policy → kiểm tra cách tạo nguyên tử, temp mode và cleanup → sửa **phạm vi nhỏ nhất** → kiểm chứng bằng job thật, không chỉ dùng root để “thử cho chạy”.

## 28. Câu hỏi tự kiểm tra

1. **Vì sao kiểm tra file tồn tại không đủ?** Tên file có thể được thay, thiếu quyền hoặc thao tác cần quyền khác.
2. **Khác biệt chính giữa file tạm và config?** Temp thường có lifecycle ngắn và cần tạo/cleanup; config là input được quản lý, có thể chứa secret.
3. **Quyền thực tế phụ thuộc identity nào?** Danh tính/access token của process thực hiện operation.
4. **`id -u` cho biết gì?** UID theo utility/system tại process đang chạy.
5. **Trên Windows, `whoami /groups` hữu ích gì?** Quan sát nhóm/token của user process.
6. **Một file có `r` vẫn không mở được vì sao?** Directory cha thiếu traverse hoặc ACL/policy khác.
7. **`r` trên directory để làm gì?** Thường cho phép liệt kê tên entry.
8. **`x` trên directory để làm gì?** Traverse/search entry theo path.
9. **`w` trên directory liên quan gì?** Tạo/xóa/đổi tên entry theo điều kiện permission/ACL.
10. **File mode `0444` chống unlink tuyệt đối không?** Không; unlink phụ thuộc directory cha và chính sách bổ sung.
11. **Mode `0600` thường dùng cho gì?** File riêng của owner có quyền đọc/ghi.
12. **Mode `0700` thường dùng cho gì?** Directory private chỉ owner có quyền traverse/list/write.
13. **Umask có thể thêm quyền cho requested mode không?** Không; nó chủ yếu loại bit permission.
14. **Requested mode `0666`, umask `0077` cho kết quả cơ bản nào?** `0600`.
15. **Requested directory `0777`, umask `0022` cho kết quả cơ bản nào?** `0755`.
16. **Sticky bit trên `/tmp` bảo vệ điều gì?** Hạn chế một số unlink/rename entry trong shared directory.
17. **Sticky bit có mã hóa file temp không?** Không.
18. **Filename chứa PID có an toàn trước attacker không?** Không; dễ đoán và collision.
19. **TOCTOU là gì?** Race giữa kiểm tra path/trạng thái và thao tác sử dụng thực.
20. **Operation `O_CREAT|O_EXCL` có ích gì?** Hỗ trợ tạo file từ chối tên đã tồn tại một cách nguyên tử theo điều kiện OS/API.

21. **`mktemp` thường giúp giảm rủi ro gì?** Trùng tên/tên đoán được và việc tạo file không nguyên tử theo contract implementation.
22. **`mktemp -d` phù hợp khi nào?** Cần workspace private chứa nhiều file tạm.
23. **`TMPDIR` có tự bảo đảm writable/private không?** Không; phải xét path, ACL và runtime.
24. **Trap có chạy khi process bị `SIGKILL` không?** Không.
25. **Tệp “temporary” có chắc nằm trong RAM không?** Không.
26. **Symlink trong config path có thể gây điều gì?** Process đọc/ghi đối tượng khác dự định nếu link bị kiểm soát.
27. **`realpath` rồi mở lại có chống race tuyệt đối không?** Không; path có thể thay giữa hai operation.
28. **Vì sao file descriptor đã mở hữu ích?** Giảm nhu cầu re-resolve path có thể bị thay.
29. **Ghi config trực tiếp bằng `>` có rủi ro gì?** Truncate và dữ liệu dở dang khi process bị ngắt.
30. **Rename trên cùng filesystem có đủ mọi tính chất transaction không?** Không; cần xét durability/metadata/reload.
31. **Staging file có thể đổi ACL của config sau publish không?** Có, vì metadata của file được replace có thể khác.
32. **`XDG_CONFIG_HOME` có nghĩa trên mọi app không?** Không; chỉ app tuân quy tắc tương ứng.
33. **`APP_CONFIG` nhận path từ env có tự đáng tin không?** Không; phải validate trust boundary.
34. **Vì sao không `source` YAML chưa tin cậy?** `source` chạy shell code thay vì parse dữ liệu.
35. **`getfacl` cho biết gì?** POSIX ACL trên hệ có hỗ trợ utility.
36. **ACL mask có thể làm giảm quyền hiệu lực không?** Có.
37. **`SELinux` hoặc mount read-only có ảnh hưởng không?** Có, ngoài mode bits.
38. **`sudo echo secret > file` thường bị kiểm tra quyền ở đâu?** Shell caller mở redirection trước khi chương trình `echo` chạy qua sudo.
39. **`set -x` có làm lộ secret không?** Có thể ghi expanded command/giá trị ra stderr.
40. **NTFS DACL và POSIX mode có chuyển đổi 1:1 không?** Không.
41. **Owner của file Windows luôn có Full Control không?** Không.
42. **`Get-Acl` có chứng minh quyền của process khác không?** Không; cần xét token và policy.
43. **`GetTempFileName` có tạo file không?** Có, theo contract .NET; `GetRandomFileName` chỉ sinh tên.
44. **Root trong container có luôn ghi được host bind mount không?** Không; mapping, ACL và mount option có thể chặn.
45. **Phương pháp chẩn đoán đáng tin nhất?** Xác định operation và process thật, xem file + parent + ACL/mount, sửa phạm vi tối thiểu và test lại.

## 29. Checklist kiểm soát quyền tệp tạm và cấu hình

### 29.1. Identity và đường dẫn

- [ ] Đã xác định process nào **thực sự mở/tạo/xóa** tệp?
- [ ] Đã biết UID/GID/supplementary groups hoặc Windows access token của process?
- [ ] Đã phân biệt user terminal với user của cron, CI, service, container, task?
- [ ] Đã xác định path tuyệt đối, working directory và HOME/config root?
- [ ] Đã kiểm tra source của `TMPDIR`/`TEMP`/`TMP` hoặc config path?
- [ ] Không lấy path chưa tin cậy làm directory cleanup hay nguồn config có quyền cao?
- [ ] Đã xác định pathname có thể chứa symlink/reparse point không?
- [ ] Đã kiểm tra quyền trên **mọi ancestor directory**, không chỉ trên file?
- [ ] Đã phân biệt quyền đọc file, quyền tạo entry và quyền delete/rename?
- [ ] Đã xem account/service thực có quyền cần thiết theo policy không?

### 29.2. Unix/POSIX permissions

- [ ] Đã đọc owner/group/mode của file và parent directory?
- [ ] Đã hiểu `r`, `w`, `x` trên file khác ý nghĩa trên directory?
- [ ] Đã kiểm tra directory thiếu `x`/search khi file có `r` nhưng bị deny?
- [ ] Đã kiểm tra umask và requested mode tại thời điểm tạo?
- [ ] Đã dùng private `0600` file/`0700` directory khi có dữ liệu nhạy cảm phù hợp?
- [ ] Đã xem sticky bit có mặt nhưng không coi nó là bảo vệ nội dung?
- [ ] Đã kiểm tra ACL/mask/default ACL nếu filesystem hỗ trợ?
- [ ] Đã cân nhắc SELinux/AppArmor, immutable flags và mount read-only?
- [ ] Đã kiểm tra UID/GID mapping trên bind mount/container/rootless?
- [ ] Không đề xuất `chmod -R 777` hoặc chạy root như giải pháp mặc định?

### 29.3. Tạo và dọn temp files an toàn

- [ ] Temp file/directory được tạo nguyên tử, tên không đoán đơn giản?
- [ ] Không dùng `/tmp/fixed-name` hoặc `/tmp/file.$$` làm bí mật bảo vệ file?
- [ ] Không dùng `test -e` rồi `touch` thay operation tạo an toàn?
- [ ] Đã dùng `mktemp`/API temp file đáng tin theo runtime được kiểm chứng?
- [ ] Quyền file/directory hạn chế ngay từ lúc tạo, không đợi `chmod` sau ghi?
- [ ] Temp directory có owner/ACL và vị trí filesystem phù hợp?
- [ ] Không mặc định tệp tạm ở RAM, được mã hóa hoặc tự dọn sau reboot?
- [ ] Cleanup chỉ xóa đối tượng do job tạo/sở hữu và path không bị attacker thay?
- [ ] Không dùng `rm -rf` trên path đến từ user input hoặc biến chưa xác minh?
- [ ] Đã xử lý lỗi create/write/close/cleanup và mã thoát của bước nghiệp vụ?
- [ ] Đã có chính sách cleanup orphan files khi process bị kill/crash?
- [ ] Không ghi secret vào temp nếu có thể dùng handle/socket/secret store an toàn hơn?

### 29.4. Quyền trên config và cách cập nhật

- [ ] Đã phân loại config có secret hay chỉ là dữ liệu không nhạy cảm?
- [ ] Runtime identity chỉ có **quyền tối thiểu** cần thiết?
- [ ] Directory config không writable bởi user chưa tin cậy?
- [ ] File có đúng owner/group/ACL và quyền đọc cho service identity?
- [ ] Không source/eval config được cung cấp bởi bên không tin cậy?
- [ ] Đã có parser đúng định dạng, validation và error handling?
- [ ] Khi cập nhật, đã dùng staging/validation/atomic replace phù hợp?
- [ ] Đã xem metadata của staging file có thể thay owner/ACL/SELinux label khi publish?
- [ ] Đã kiểm tra reload/rotation và durability nếu hệ thống yêu cầu?
- [ ] Đã có backup/rollback hợp lệ mà không lộ secret?
- [ ] Không in nội dung config chứa credential vào stdout/stderr/CI log?

### 29.5. Windows và môi trường tự động

- [ ] Đã kiểm tra NTFS DACL, inheritance, deny ACE và token, không chỉ owner?
- [ ] `Get-Acl`/`icacls` dùng để quan sát; thay ACL phải qua quy trình được ủy quyền?
- [ ] Đã xác định temp path bằng API nhưng không coi path/tên random là private ACL?
- [ ] Đã phân biệt `GetTempFileName` (tạo file) với `GetRandomFileName` (chỉ tạo tên)?
- [ ] Đã phân biệt thiếu quyền với sharing violation/file lock?
- [ ] Không cấp `Everyone:F` hay nâng UAC chỉ để “chạy thử”?
- [ ] Đã xem Task Scheduler/Windows Service chạy bằng account/token nào?
- [ ] Đã kiểm tra mount, volume và namespace của CI/Kubernetes/container?
- [ ] Config secret mount read-only được dùng theo policy, không tự chmod/overwrite?
- [ ] Đã chạy lại job/runtime **thực tế** và xác minh quyền của file **mới tạo**?

**Ghi nhớ:** Quyền truy cập tệp tạm hoặc tệp cấu hình không được quyết định chỉ bởi tên file hay một dòng `ls -l`. Hãy nhìn **identity của process**, khả năng **traverse các thư mục cha**, quyền trên file/ACL, mount/chính sách OS và **cách file được tạo**. Với temp data, ưu tiên tạo nguyên tử, private permission và cleanup theo đúng ownership; với config, bảo vệ cả file lẫn directory, parse như dữ liệu, và cập nhật bằng quy trình có staging/validation. Trong Unix lẫn Windows, giải pháp tốt là **cấp đúng quyền tối thiểu và kiểm chứng trên runtime thật**, không mở quyền cho tất cả hoặc tăng đặc quyền để che một lỗi chưa được xác định.
