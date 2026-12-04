# Quyền chạy script và giới hạn của shell hạn chế

Một script `deploy.sh` có nội dung hợp lệ, nhưng lệnh `./deploy.sh` trả về `Permission denied`. Khi gọi `bash deploy.sh`, nó lại chạy. Trên Windows, một file `setup.ps1` bị PowerShell từ chối theo execution policy, trong khi một chương trình thực thi khác vẫn khởi chạy. Một tổ chức dùng **restricted shell** để giảm những lệnh tài khoản có thể gõ, rồi nhận ra nó không phải sandbox để chạy mã không tin cậy.

Ba hiện tượng có vẻ cùng tên “không được phép chạy script”, nhưng thực chất thuộc những lớp khác nhau: **file mode/ACL, interpreter, mount policy, execution policy, hệ thống kiểm soát ứng dụng và giới hạn của shell**. Phân biệt được chúng là điều kiện để viết automation vừa chạy đúng vừa không vượt quyền.

Bài **“Quyền chạy script và giới hạn của shell hạn chế”** thuộc chương **Bảo mật** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Module bao quát shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, mã thoát, tiến trình, PATH, Bash và PowerShell. Bài này áp dụng các kiến thức đó để chọn quyền chạy script, nhận diện phạm vi của restricted shell và thiết kế các ranh giới bảo mật thực sự.

> **Nguyên tắc cốt lõi:** Việc một shell **không cho chạy một kiểu lệnh** không tự chứng minh user/process bị cách ly. Hãy phân biệt câu hỏi “script có được kernel khởi chạy trực tiếp không?” với “interpreter có đọc được file không?”, “process có quyền thao tác tài nguyên gì?” và “chính sách doanh nghiệp có cho thực thi mã đó không?”.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt quyền đọc, ghi, thực thi trên file và quyền tìm kiếm/traverse trên directory ở Unix-like.
- Giải thích sự khác nhau giữa `./script.sh`, `bash script.sh`, `sh script.sh` và `source script.sh`.
- Hiểu shebang, interpreter selection, `ENOEXEC`, `EACCES`, mount `noexec` và exit status.
- Xác định tác động của owner, group, mode bits, ACL, `umask`, mount/filesystem và `sudo`.
- Giải thích vì sao `chmod +x` không cấp quyền root, không sửa interpreter và không khắc phục mọi `Permission denied`.
- Hiểu executable lookup qua `PATH` và nguy cơ đặt directory có thể ghi vào PATH.
- Phân biệt Bash restricted mode/`rbash` với sandbox, container, user isolation và mandatory access control.
- Biết những giới hạn điển hình của restricted Bash, mục đích sử dụng, điều kiện tin cậy và rủi ro thiết kế sai.
- Hiểu restricted shell có thể giới hạn shell built-ins nhưng không tự ràng buộc mọi chương trình con.
- Phân biệt PowerShell ExecutionPolicy với quyền OS, application control và Constrained Language Mode.
- Biết các khái niệm Process/CurrentUser/LocalMachine scope, Group Policy, script signatures và Mark-of-the-Web.
- Nhận diện khác biệt Windows ACL, CMD batch files, PowerShell scripts, Win32 executables và Unix execute bit.
- Hiểu các điểm giao thoa với SSH forced commands, chroot, containers, AppArmor/SELinux, seccomp và WDAC/AppLocker.
- Thiết kế privilege separation, quyền tối thiểu, trusted PATH, script provenance và kiểm tra integrity.
- Chẩn đoán lỗi không chạy được script mà không nới lỏng chính sách tùy tiện.
- Thực hành ví dụ read-only hoặc trong thư mục lab riêng, có các đáp án kiểm chứng.

## 2. Bản đồ các lớp “được phép chạy”

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu chạy script"] --> B{"Shell tìm đúng command/path?"}
    B -->|Không| C["PATH/cwd/command lookup error"]
    B -->|Có| D{"OS file access / mount / policy cho phép?"}
    D -->|Không| E["Permission denied / policy block"]
    D -->|Có| F{"Interpreter/format phù hợp?"}
    F -->|Không| G["Bad interpreter / exec format error"]
    F -->|Có| H["Process đã khởi chạy"]
    H --> I{"Process được phép truy cập tài nguyên đích?"}
    I -->|Không| J["Access denied during execution"]
    I -->|Có| K["Thực thi theo logic application"]
~~~

| Lớp | Kiểm soát | Ví dụ |
| --- | --- | --- |
| **Shell parsing/lookup** | Command name, alias, function, PATH, quote/expansion | `command not found` |
| **Filesystem discretionary permissions** | Owner/group/mode/ACL và directory access | `EACCES`, `Permission denied` |
| **Mount policy** | `noexec`, `nosuid`, read-only mounts theo OS | File không được exec trực tiếp |
| **Interpreter/loader** | Shebang, executable format, dynamic loader | `bad interpreter`, `exec format error` |
| **Account/process identity** | UID/GID, groups, token, capabilities, privileges | Script chạy nhưng không đọc được secret |
| **Application control** | WDAC, AppLocker, MAC/sandbox policy | Policy chặn executable/script |
| **Shell restriction** | Hạn chế lệnh/shell features | Restricted Bash từ chối `cd` |
| **Operational policy** | CI approvals, script signing, audit, allowlist | Chỉ chạy artifact được phê duyệt |

Một thất bại tại lớp trên **không thể được chẩn đoán chính xác** chỉ bằng chuỗi “không được phép”; cần xem thông báo cụ thể, OS, interpreter, path, identity và policy.

## 3. Quyền Unix-like: user, group, other

Trên nhiều filesystem Unix-like, quyền truyền thống cho một file có ba bộ bit: **owner (u)**, **group (g)** và **others (o)**.

~~~text
-rwxr-x---  owner group filename
 |||||||||
 rwx rwx rwx
  u   g   o
~~~

Các chữ cái:

- `r`: đọc nội dung file.
- `w`: ghi/sửa nội dung file, theo quyền và filesystem constraints.
- `x` trên **regular file**: file được xem là có quyền execute tương ứng, nhưng vẫn phụ thuộc executable format, mount và security policies.
- `-`: quyền tương ứng không được cấp qua bộ mode bits đó.

### Không kết luận từ một dòng `ls -l`

Cần xét effective UID/GID, supplementary groups, directory access, ACLs, mount options, symlink target, Linux capabilities/MAC policies và possible root privileges. `ls -l` là bằng chứng ban đầu, không phải permission oracle hoàn chỉnh.

### Quan sát read-only

~~~bash
id
ls -l -- ./script.sh
~~~

`id` cho biết user/group context trong shell hiện tại; `ls` phản ánh metadata path đích theo implementation. `--` được nhiều GNU utilities hỗ trợ, nhưng không phải mọi command ở mọi Unix OS chấp nhận đồng nhất.

## 4. Trên directory, `x` thường nghĩa là traverse/search

Với directory trong POSIX-like permission model:

- `r`: có thể liệt kê tên entries theo tình huống.
- `w`: có thể sửa directory entries khi kết hợp quyền cần thiết.
- `x`: có thể **traverse/search** directory, đi qua để truy cập tên biết trước.

Một file có `rwx` nhưng parent directory không cho user traverse thì process có thể **không mở/exec file được**.

### Vì sao `chmod +x script.sh` không giải quyết mọi lỗi?

Ví dụ conceptual:

~~~text
/srv/private/scripts/deploy.sh
         ^
   directory access ở từng cấp
~~~

Kernel/process phải đi qua `/`, `srv`, `private` và `scripts` theo quyền phù hợp; không chỉ nhìn mode của `deploy.sh`.

### Quyền xóa/rename file

Trên POSIX, việc xóa hay rename một directory entry thường phụ thuộc **parent directory permissions** (và sticky bit, policy, filesystem), không chỉ `w` của chính file. Điều này quan trọng khi thiết kế thư mục scripts do nhiều users dùng chung.

## 5. Dấu `+x` không khiến mọi file tự chạy được

Một file dữ liệu có executable bit vẫn không tự thành một chương trình hợp lệ.

~~~bash
ls -l ./report.txt
file ./report.txt
~~~

`file` (nếu được cài) suy đoán định dạng từ nội dung; nó không cấp quyền hay bảo đảm file chạy hợp lệ.

Để một script chạy qua cơ chế kernel trực tiếp, thường cần:

1. Path được phân giải chính xác.
2. Identity và ACL/mount/policy cho phép exec.
3. File có executable permission theo OS/filesystem.
4. Nội dung có **shebang hợp lệ** hoặc là một executable format được kernel/loader hỗ trợ.
5. Interpreter hoặc loader được trỏ tới tồn tại và có quyền thực thi.
6. Dependencies và runtime resource permissions phù hợp.

Nếu script khởi chạy nhưng lệnh trong script thất bại vì bị thiếu quyền đọc config, đó là **lỗi runtime resource access**, không phải lỗi executable bit của script.

## 6. Chạy trực tiếp khác gọi interpreter đọc file

Giả sử file `hello.sh` chứa:

~~~bash
#!/usr/bin/env bash
printf 'Hello from Bash\n'
~~~

Có hai kiểu gọi:

~~~bash
./hello.sh
bash ./hello.sh
~~~

### `./hello.sh`: yêu cầu OS khởi chạy file

Shell yêu cầu OS thực thi path `./hello.sh`. Với một script có shebang, kernel/shell execution machinery sẽ dùng interpreter được chỉ định. Quyền execute của file, mount policy và interpreter path cùng tham gia.

### `bash ./hello.sh`: chạy Bash rồi đọc script như input

Đầu tiên shell khởi chạy **Bash interpreter**; Bash sau đó mở `./hello.sh` làm dữ liệu script. Quyền **đọc** file, quyền traverse parent directory và quyền khởi chạy chính Bash đều liên quan.

Vì vậy một script thiếu executable bit có thể vẫn được **đọc bởi interpreter** nếu file readable và chính interpreter được phép chạy. Điều này cho thấy `x` không tự là cơ chế cấm mọi cách đọc/chạy logic từ file.

### Điều không được suy ra

Đừng coi gọi interpreter bằng tay là một phương pháp hợp lệ để vượt chính sách của tổ chức. Nếu policy quy định script không được thực thi, cần sửa **policy/ownership/deployment** theo đúng quy trình, không tìm lối đi khác. Một số enforcement mechanisms có thể chặn cả interpreter hoặc scripts dù executable bit thay đổi.

## 7. `source`/`.` chạy code trong shell hiện tại

Bash:

~~~bash
source ./trusted-setup.sh
# hoặc:
. ./trusted-setup.sh
~~~

Khác với `bash trusted-setup.sh` chạy shell process mới, `source` thực thi script trong **current shell**. Nó có thể thay:

- Current working directory (ví dụ `cd`).
- Shell variables và export attributes.
- Shell options và traps.
- Functions/aliases.
- PATH và những shell state khác.
- `return` status của sourced file.

### Rủi ro

Một file có tên `.env`, `setup.sh` hoặc `profile` vẫn là **code** nếu được source. Shell có thể thực hiện command substitutions, redirects, destructive operations hoặc network calls chứa trong file. Không source input không tin cậy chỉ vì nó trông như các dòng `KEY=value`.

### Quy tắc thiết kế

Khi cần nạp **dữ liệu cấu hình**, dùng parser/schema được thiết kế cho định dạng đó. Khi cần nạp **shell code**, chỉ source file đã tin cậy, được kiểm soát quyền ghi và có review.

## 8. Shebang: interpreter được chọn như thế nào?

Dòng đầu script có thể là:

~~~bash
#!/usr/bin/env bash
~~~

hoặc:

~~~sh
#!/bin/sh
~~~

Shebang hướng đến interpreter được OS dùng khi file được execute trực tiếp theo platform support. Đây không phải comment đơn thuần nếu script được launch qua exec path.

### `/usr/bin/env bash` vs `/bin/bash`

- `#!/bin/bash` phụ thuộc đường dẫn interpreter cố định ở target.
- `#!/usr/bin/env bash` gọi `env` tại path đó, rồi tìm `bash` theo PATH đang được truyền.
- PATH-based lookup có thể giúp tương thích những hệ có Bash ở nhiều nơi nhưng **làm tăng yêu cầu trust PATH**, vì interpreter được chọn có thể khác.
- `/bin/sh` thường là POSIX-like shell, **không bảo đảm là Bash**.

### Không lẫn interpreter syntax

Một script dùng Bash arrays, `[[ ... ]]` hoặc process substitution không được giả định chạy được bằng `sh`. Nếu script cần Bash, chỉ định Bash có chủ đích, kiểm thử version và môi trường.

### Shebang không thay quyền truy cập

Dòng `#!/bin/bash` không tự cấp quyền execute cho file, không thay ACL hoặc mount `noexec` và không cấp quyền root.

## 9. `bad interpreter`, CRLF và executable format

Một script copy từ Windows có thể lưu CRLF. Nếu shebang chứa carriage return không được xử lý, interpreter path có thể bị hiểu sai.

~~~text
#!/bin/bash\r\n
~~~

Một Linux shell có thể báo lỗi tương tự:

~~~text
bad interpreter: No such file or directory
~~~

tùy launcher và tình huống.

### Chẩn đoán trước khi thay quyền

- File có shebang không? Path interpreter có tồn tại?
- Có BOM/CRLF hoặc ký tự lạ ở đầu dòng không?
- Interpreter được chọn có thể execute theo OS/mount/ACL không?
- Script dùng POSIX `sh` hay cần Bash?
- File có phải data/binary của OS/CPU khác không?
- Lỗi xuất hiện tại exec hay khi interpreter đã chạy?

### Không dùng `chmod 777`

Thay mọi file thành world-writable/executable không sửa lỗi encoding/interpreter path và mở thêm đường tấn công. Sửa đúng định dạng file và build/source-control line endings theo policy.

## 10. Quyền execute khác quyền đọc script

Các tình huống:

| File | Gọi trực tiếp `./tool.sh` | Gọi `bash tool.sh` |
| --- | --- | --- |
| Readable, không có execute bit | Thường không được exec trực tiếp | Có thể được Bash đọc và chạy theo quyền process |
| Executable, không readable với user | Tùy OS/interpreter; script interpreter thường cần đọc file | Không đọc được nếu access denied |
| Executable+readable | Có thể chạy nếu shebang, mount, policy đều phù hợp | Có thể chạy nếu Bash đọc được |
| Nằm trên mount `noexec` | Direct execution có thể bị từ chối | Interpreter được khởi chạy ngoài mount có thể vẫn mở file như data, tùy policy |
| File bị policy/MAC cấm truy cập | Tùy rule, có thể bị chặn | Đọc cũng có thể bị chặn |

Bảng là **mô hình nhận diện lỗi**, không phải chỉ dẫn vượt controls. Quyền file trên Unix không kiểm soát toàn bộ ý nghĩa “thực thi code”; chương trình interpreter có logic riêng và OS có những policy bổ sung.

### Lưu ý với script chỉ x nhưng không r

Một script text thường cần interpreter **mở để đọc** nội dung, vì thế việc chỉ thêm x không đủ cho mọi trường hợp. Ngược lại, native binary có thể có loading semantics khác. Nên dùng quyền least privilege phù hợp với cách phân phối code, không dựa vào một tổ hợp bit như công thức chung.

## 11. Mount `noexec` không phải sandbox thực thi mã

Trên Linux/Unix-like, mount option `noexec` thường ngăn **direct execution** các files từ filesystem được mount. Tuy nhiên nó không tự ngăn mọi chương trình:

- Mở/đọc file như dữ liệu.
- Diễn giải script text qua một interpreter đang chạy và được phép đọc.
- Load/execute logic theo những cơ chế khác tùy OS/policy.
- Gọi executable từ filesystem khác.

### Vì sao `noexec` vẫn hữu ích?

Nó giúp giảm một nhóm rủi ro direct execution trong những directory không dự kiến chứa executables. Nhưng cần kết hợp với filesystem permissions, MAC controls, process isolation, trusted interpreters và application policy nếu mục tiêu là **cách ly mã không tin cậy**.

### Quan sát read-only trên máy Linux

Khi có công cụ và quyền đọc metadata:

~~~bash
findmnt -T ./script.sh -o TARGET,OPTIONS
~~~

`findmnt` là utility có trên nhiều Linux distributions, không portable cho mọi Unix host. Việc xem mount options là chẩn đoán, không tự sửa. Không remount filesystem với `exec` để chữa lỗi mà không có phê duyệt từ quản trị hệ thống.

## 12. Quyền directory, `umask` và tạo script mới

`umask` ảnh hưởng cách quyền được gán khi **tạo** file/directory trong POSIX-like environments.

~~~bash
umask
umask -S
~~~

Hai cách trên thường **đọc** umask hiện hành của shell (dạng numeric/symbolic theo utility). `umask` không phải một tiện ích thay quyền của mọi tệp đã tồn tại.

### Một điểm dễ hiểu sai

Trên Unix, khi chương trình tạo regular file theo mode phổ biến `0666` rồi áp umask, file thường không tự có executable bits. Người tạo cần cấp quyền execute **có chủ đích** khi file là script executable.

### Permission defaults còn phụ thuộc

- Default ACL của parent directory.
- File creation mode do application chỉ định.
- Mount options và filesystem semantics.
- Ownership/SGID directory.
- Chính sách của container/CI/remote host.

Không dựa hoàn toàn vào `umask` để chứng minh secret files sẽ chỉ user hiện tại đọc được; hãy chọn API tạo tệp với mode bảo mật và kiểm tra policy khi phù hợp.

## 13. Owner, group, ACL và quyền hiệu lực

Trên Linux, `ls -l` chỉ cho thấy phần chính của UNIX mode bits. Một số filesystems và cấu hình sử dụng **POSIX ACLs**, cho phép cấp quyền cụ thể cho named users/groups ngoài u/g/o bits.

### Các kiểm tra chỉ đọc

~~~bash
id
ls -ld -- .
ls -l -- ./script.sh
getfacl -- ./script.sh
~~~

`getfacl` không có sẵn trên mọi hệ hoặc có syntax khác; tránh coi lỗi “command not found” là file không có ACL.

### Vì sao owner không quyết định tất cả?

- Effective UID/GID và supplementary groups của process có thể khác login name bạn nhìn thấy.
- ACL mask có thể giới hạn permissions dù ACL entry riêng trông đã cho quyền.
- Parent directories có quyền traverse riêng.
- MAC như SELinux/AppArmor có thể từ chối dù mode bits cho phép.
- File nằm trên NFS/SMB có server-side permissions và identity mapping khác.

Không kết luận “chạy dưới đúng user” chỉ từ `whoami` của terminal khác. Cần xem **process thực thi script** với identity thực tế và chính sách đang áp dụng.

## 14. Symbolic mode và numeric mode: cách đọc, không phải phép mở quyền vô hạn

Ví dụ mode truyền thống:

| Mode | File permissions theo u/g/o | Ý nghĩa điển hình |
| --- | --- | --- |
| `0644` | owner read/write; group/others read | Data/script file không direct execute |
| `0755` | owner rwx; group/others rx | Executable phổ biến khi mọi user được phép đọc/chạy |
| `0700` | chỉ owner rwx | Script/directory riêng cho owner |
| `0600` | chỉ owner read/write | Config chứa dữ liệu riêng; không direct exec |
| `0777` | mọi bên rwx theo mode bits | Thường **quá rộng** và nguy hiểm |

### `chmod +x` tác động cụ thể ra sao?

`chmod +x filename` là lệnh thay mode, nên chỉ chạy **khi bạn sở hữu file/được phép và thực sự muốn cấp quyền execute**. Trên POSIX, hành vi symbolic mode `+x` có thể chịu umask khi không nêu `u/g/o`, khác với `u+x` chỉ chọn quyền owner rõ ràng.

Trong tài liệu triển khai, nên nêu rõ ai được execute và ai được write; không dùng `chmod 777` như bước sửa lỗi tổng quát.

### Quyền ghi nguy hiểm hơn tưởng tượng

Một executable trong directory mà untrusted user có thể sửa/replace sẽ không an toàn chỉ vì bản thân file hiện là `0755`. Parent directory write permissions và symlink/rename behavior có thể cho phép **thay file** trước khi người có quyền cao chạy nó.

## 15. Vì sao không nên chạy script với `sudo` chỉ vì `Permission denied`?

`sudo` thay execution identity/privilege theo policy được cấp, không phải công cụ “sửa quyền” chung.

### Ba lỗi phải phân biệt

1. **Script không được exec trực tiếp** vì thiếu x bit, mount `noexec` hoặc shebang sai.
2. **Script chạy được nhưng không truy cập tài nguyên** do quyền file/ACL/resource.
3. **User không được phép thực hiện tác vụ quản trị** theo sudoers, OS privileges hoặc application policy.

Thêm `sudo` vào cả command có thể che nguồn lỗi, thay ownership của file output, đổi HOME/PATH/env, và tăng rủi ro khi script có bug hoặc input không tin cậy.

### Nguyên tắc least privilege

- Chỉ nâng quyền cho **thao tác cần quyền**, không cho toàn bộ pipeline nếu không cần.
- Chỉ dùng lệnh được policy cho phép và script đã được kiểm soát nguồn.
- Không dùng interactive password trong CI như một dependency ngầm.
- Tránh cấp quyền sudo toàn phần cho một shell hoặc script tùy ý chỉ để giải quyết một lỗi file mode.

### Không tin vào PATH khi chạy privileged operations

Quyền cao và PATH do người dùng kiểm soát là tổ hợp rủi ro. Với command privileged, quản lý executable path/environment theo policy, không trông đợi shell tự tìm “đúng chương trình”.

## 16. PATH và đường dẫn script: lỗi tìm lệnh khác lỗi quyền chạy

Một số biểu hiện:

~~~text
mytool: command not found
./mytool: Permission denied
./mytool: No such file or directory
~~~

- `command not found` thường liên quan lookup, PATH, alias/function và shell context.
- `Permission denied` có thể liên quan execute/traverse/mount/ACL/policy.
- `No such file or directory` có thể vì path thiếu, **hoặc interpreter/loader của executable không tồn tại** dù file script chính có thật.

### Mẫu chẩn đoán read-only

~~~bash
printf 'shell=%s\n' "${SHELL-unknown}"
pwd
command -v mytool || true
ls -l -- ./mytool
~~~

Đừng log full `PATH` hoặc environment nếu có paths/secrets nhạy cảm và không cần thiết. Bằng chứng cần lấy tại đúng shell/process của CI, không phải terminal developer khác.

## 17. Shebang với `env` làm PATH thành một phần trust boundary

Khi script có:

~~~bash
#!/usr/bin/env bash
~~~

`env` sẽ tìm `bash` bằng PATH phù hợp theo hệ. Nếu PATH chứa directory người không tin cậy có quyền ghi, executable được tìm có thể không phải interpreter mong muốn.

### Khác biệt giữa thuận tiện và an toàn

- Shebang dựa `env` tăng khả năng chạy trên hệ có Bash ở vị trí khác nhau.
- Shebang có absolute interpreter path rõ provenance hơn, nhưng vẫn cần bảo đảm file interpreter an toàn và tồn tại trên target.
- Một script privileged không được dựa vào arbitrary user-writable PATH entries để chọn interpreter/tool.
- PATH ở CI/container có thể khác PATH trong login shell, nên **test tool provenance** khi cần.

### Quản lý PATH đúng

- Cấu hình môi trường từ nguồn tin cậy.
- Tránh đặt current directory hoặc world-writable directories trước trusted system paths.
- Sử dụng explicit paths cho những executable nhạy cảm.
- Kiểm tra chữ ký/hash/dependency provenance theo deployment policy.
- Không chèn user input vào executable command name hoặc PATH mà không validate.

## 18. Git, checkout và executable bit

Git trên Unix-like lưu một số thông tin executable mode cho regular files, thường thể hiện qua mode `100644` và `100755` trong index/tree.

### Vì sao local chạy mà CI báo không executable?

- File chạy được trên máy developer do dùng `bash script.sh` thay vì direct exec.
- Executable bit chưa được commit theo index.
- Checkout trên filesystem/OS không giữ mode như kỳ vọng.
- CI mount có `noexec`, hoặc permission/ownership khác.
- Script có CRLF/shebang interpreter lỗi sau checkout.
- Windows NTFS/CMD không dùng cùng Unix execute-bit semantics.

### Kiểm tra read-only trong repository của bạn

~~~bash
git ls-files --stage -- scripts/deploy.sh
git status --short
~~~

Các lệnh chỉ phù hợp khi đang ở một Git repository hợp lệ, không yêu cầu thay index. Đừng sửa bằng `chmod -R 777 .`; cần xác định mode do Git tracking, target filesystem và quyền thực thi thực.

## 19. Restricted shell là gì?

**Restricted shell** là một chế độ shell được thiết kế để hạn chế một số hành động người dùng thực hiện **qua shell interface**. Ví dụ Bash có restricted mode (`rbash` hay các cách khởi chạy phù hợp), còn hệ Unix có những shell/wrapper giới hạn khác.

Mục đích có thể là giới hạn giao diện commands của tài khoản dịch vụ, giảm khả năng thay cwd/PATH, cung cấp menu nghiệp vụ cố định, hoặc tăng **defense in depth** khi kết hợp OS access control.

### Điều không được cam kết

Restricted shell tự nó không:

- Đổi UID/GID hay giảm OS privileges của process.
- Tạo filesystem namespace hoặc giới hạn syscalls của mọi process con.
- Ngăn file access mà user vốn có quyền bằng kernel.
- Ngăn những tính năng thực thi trong các công cụ bên ngoài được phép gọi.
- Giới hạn mọi entry point khác như SSH subsystems, scheduler hoặc API.
- Cách ly mã không tin cậy như một security sandbox đầy đủ.

**Restricted shell là giới hạn giao diện, không phải kernel security boundary.**

## 20. Restricted Bash: những ràng buộc điển hình

Bash restricted mode được mô tả trong Bash manual. Trong các cách khởi chạy phù hợp, mode có thể cấm các thao tác như:

| Hành vi tại shell | Tác động điển hình |
| --- | --- |
| `cd` thay working directory | Bị hạn chế |
| Thay/unset PATH và một số shell env variables quan trọng | Bị hạn chế |
| Gọi command bằng tên chứa `/` | Bị hạn chế |
| Các output redirections `>`/`>>` và biến thể | Bị hạn chế |
| Đặt/đổi `SHELL`, `ENV`, `BASH_ENV` theo những trường hợp nhất định | Bị hạn chế |
| Một số shell features không phù hợp restricted mode | Báo lỗi tương ứng |

Đây là mô hình tổng quan; **danh sách chính xác phụ thuộc Bash version và cách kích hoạt mode**. Không suy một command bị cấm khi chưa kiểm tra đúng tài liệu/phiên.

### Ví dụ chỉ để hình dung

~~~text
restricted-shell> cd /tmp
restricted-shell: cd: restricted
~~~

Đây là output minh họa, không phải yêu cầu thử trên một tài khoản giới hạn thật.

### Startup files cũng thuộc trust boundary

Trong một số startup sequences, những thao tác khởi tạo có thể chạy trước khi restricted mode áp dụng toàn bộ restrictions. Vì vậy, **startup scripts/config và quyền ghi** phải được kiểm soát chặt, tránh người dùng chưa tin cậy chỉnh file được launcher source.

## 21. Restricted mode không tự confinement chương trình con

Phải phân biệt:

- **Bash built-in** bị từ chối trong current shell.
- **External executable** được shell cho phép gọi.
- **Tính năng nội bộ của executable** như mở file, sử dụng helper process, plugins hoặc chạy hooks.
- **OS identity/permissions** mà executable vẫn thừa hưởng.

Ví dụ một tool “xem file” có thể có nhiều tính năng khác ngoài xem. Một command-name allowlist đơn giản không đồng nghĩa quyền thực của tool chỉ là quyền “read-only”.

### Thiết kế vững hơn

- Đặt OS identity và filesystem permissions theo least privilege.
- Giữ binaries/startup files do trusted deployment kiểm soát.
- Chọn PATH chỉ gồm trusted directories, không user-writable.
- Dùng **giao diện nghiệp vụ tối thiểu**, không cấp general-purpose interpreter cho untrusted actors.
- Dùng OS confinement khi cần: namespaces, MAC, seccomp, sandbox/container policy, application control.
- Có audit, timeout, quota và tests xác nhận boundary.

## 22. Login shell hạn chế không tự bảo vệ mọi entry point

Một account có restricted login shell vẫn có thể có những entry points khác theo chính sách máy:

- SSH remote commands và SSH subsystems.
- Scheduled jobs, daemons và service managers.
- File transfer accounts.
- APIs hoặc tools chạy cùng credentials.
- Quy trình tự động hóa khởi chạy commands không đi qua login shell.

### Câu hỏi thiết kế

“Entry point nào tạo process và áp policy?” quan trọng hơn “tên login shell có là `rbash` không?”. Nếu một entry point bỏ qua shell, shell-specific restrictions không áp dụng cho đường đó.

### SSH có cơ chế riêng

OpenSSH deployments có thể dùng forced command, SFTP-only mode, key options, chroot (nếu phù hợp), account controls và OS permissions. Không cơ chế nào thay thế toàn bộ threat modeling; phải kiểm tra **cả transport, filesystem, process identity và tools được gọi**.

## 23. PATH trong restricted shell là security-sensitive

Một restricted shell có thể chặn việc user sửa `PATH` sau khi khởi động; nhưng nếu **PATH ban đầu** chứa directory user-writable, lệnh được resolve có thể không còn là binary trusted.

### Kiểm tra về thiết kế

- PATH được set từ nguồn trusted hay inherited từ user?
- Directory entries do ai sở hữu và ai có thể replace files?
- Có current directory/relative path trong PATH không?
- Startup files có do user không tin cậy chỉnh sửa được không?
- External commands có gọi helper binaries hoặc plugins theo PATH không?
- Account có entry points khác ngoài restricted shell không?

Một executable mode `0755` trong directory có quyền ghi không an toàn nếu người khác có thể thay directory entry của nó. **Provenance toàn bộ dependency chain** quan trọng hơn riêng mode của file chính.

## 24. Redirect bị cấm không đồng nghĩa không thể ghi file

Bash restricted mode có thể cấm **một số shell redirection operators** nhưng đó là shell parsing restriction, khác OS file access.

~~~text
Restricted shell:
  một số redirect syntax có thể bị từ chối

External program:
  vẫn có thể mở file bằng API của nó
  nếu OS identity, ACL và confinement cho phép
~~~

Nếu mục tiêu là **cấm user sửa file**, phải kiểm soát OS permissions và sandbox, không chỉ cấm ký tự `>` ở shell prompt.

### Tác động tới automation

Khi xây một command gateway hạn chế, hãy cung cấp giao diện input/output rõ: stdin/stdout/stderr, command arguments, allowed resource IDs, logging, rate limits và error contracts. Đừng cấm shell syntax tùy ý rồi coi giao diện đó tự an toàn.

## 25. Windows: “được chạy script” là tập hợp nhiều cơ chế

Windows không dùng một UNIX execute bit chung cho mọi `.ps1`, `.cmd`, `.bat` và `.exe`. Khi chạy một script, cần phân biệt:

| Lớp | Ví dụ | Điều nó kiểm soát |
| --- | --- | --- |
| **NTFS/SMB ACL** | Read & Execute/Write permissions | Process/user được mở, đọc, ghi, execute resource theo Windows security model |
| **Command interpreter** | CMD, PowerShell, Windows Script Host | Syntax và cách thực thi script theo file type |
| **PowerShell ExecutionPolicy** | Restricted, RemoteSigned, AllSigned | Điều kiện PowerShell chọn để chạy một số scripts/config files theo platform |
| **App Control** | WDAC/App Control for Business, AppLocker | Rules cho ứng dụng/scripts theo trust/publisher/path/hash và integration |
| **Mark-of-the-Web** | Zone.Identifier metadata | Dấu nguồn tải xuống ảnh hưởng một số policy/SmartScreen/workflows |
| **Process token/elevation** | Standard user, administrator, UAC | Privileges và tài nguyên process được OS cho phép |
| **Shell language mode** | FullLanguage, ConstrainedLanguage | Một số khả năng của PowerShell language/runtime |

**Không đồng nhất** lỗi `running scripts is disabled on this system` với NTFS `Access denied`. Hai thông báo có thể đến từ **hai lớp bảo vệ khác nhau**.

## 26. PowerShell ExecutionPolicy là gì?

ExecutionPolicy là cấu hình giúp PowerShell quyết định cách xử lý việc chạy scripts và một số configuration files theo platform, origin/signature và policy scope.

Các policy values thường gặp:

| Policy | Ý nghĩa khái quát |
| --- | --- |
| `Restricted` | Hạn chế chạy script files, interactive commands vẫn có thể dùng theo context |
| `AllSigned` | Yêu cầu scripts thuộc phạm vi policy được ký bởi trusted publisher theo rules |
| `RemoteSigned` | Scripts bị đánh dấu đến từ Internet/untrusted remote zone thường cần trusted signature; local scripts có behavior khác |
| `Unrestricted` | Ít hạn chế hơn nhưng có thể cảnh báo khi xử lý scripts nguồn remote |
| `Bypass` | Không yêu cầu prompts/warnings tương ứng trong policy engine |
| `Undefined` | Scope đó không định nghĩa policy cụ thể |

### Không phải security boundary

PowerShell ExecutionPolicy được Microsoft mô tả là tính năng giúp người dùng tránh vô ý chạy scripts không tin cậy, **không phải ranh giới bảo mật chống actor cố ý chạy code**. Vì thế không dùng một giá trị `Restricted` hay `AllSigned` làm bằng chứng Windows host đã chống code execution toàn diện.

### Cẩn trọng với lời khuyên “đổi policy để chạy ngay”

Không tự đổi máy sang `Unrestricted` hoặc `Bypass` chỉ để làm một script chạy. Hãy xác định origin, signing requirements, administrator/GPO policy và cách deploy được tổ chức cho phép. Nếu bị Group Policy áp đặt, đó có thể là quyết định quản trị cố ý, không phải “lỗi PowerShell” để né.

## 27. PowerShell ExecutionPolicy scopes và thứ tự ưu tiên

Các scopes thường gặp trên Windows PowerShell/PowerShell:

1. `MachinePolicy` — chính sách qua Group Policy cho máy.
2. `UserPolicy` — chính sách qua Group Policy cho user.
3. `Process` — policy cho phiên process.
4. `CurrentUser` — policy user hiện hành.
5. `LocalMachine` — policy local machine.

Scopes có **precedence** theo engine và môi trường; group policies thường được ưu tiên cao hơn scopes do user/process tự đặt.

### Đọc cấu hình, không sửa

~~~powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
$PSVersionTable.PSVersion
~~~

- `Get-ExecutionPolicy` không kèm `-List` giúp xem effective policy.
- `-List` cho thấy các scopes/values.
- `$PSVersionTable` cho biết PowerShell version để đối chiếu tài liệu.

### Không suy từ một scope

Nếu `CurrentUser` là `RemoteSigned` nhưng `MachinePolicy` áp `AllSigned`, effective policy có thể chịu policy ưu tiên cao. Chỉ nhìn một dòng cấu hình dễ dẫn đến sửa sai.

### Trên Linux/macOS

PowerShell 7+ trên non-Windows platforms có implementation/behavior ExecutionPolicy khác Windows và thường không dùng chính sách này để chặn script files theo cùng cách. Phải phân biệt PowerShell **language** chạy trên hệ nào với Windows Group Policy. Không lấy policy trên Windows áp nguyên xi cho Linux `pwsh`.

## 28. RemoteSigned, nguồn tải xuống và Mark-of-the-Web

Trên Windows, một số files tải từ Internet có metadata **Mark-of-the-Web (MotW)**, thường liên quan Windows Zone information. Trong nhiều trường hợp NTFS, thông tin này được lưu qua alternate data stream `Zone.Identifier`.

### Vì sao hai file cùng nội dung có thể được xử lý khác nhau?

- Một file được tạo trực tiếp trên máy.
- Một file khác được tải từ Internet và mang zone marker.
- File được giải nén qua công cụ giữ/không giữ MotW theo behavior cụ thể.
- File lưu trên share/network drive có zone mapping riêng.
- PowerShell policy `RemoteSigned` phản ứng khác tùy nguồn được nhận diện.

### Kiểm tra metadata read-only khi được phép

~~~powershell
Get-Item -LiteralPath '.\setup.ps1' -Stream * -ErrorAction SilentlyContinue
~~~

`-Stream` là tham số liên quan FileSystem provider trên Windows với hỗ trợ ADS phù hợp; không hoạt động đồng nhất trên mọi provider/filesystem/OS. Khi không có stream, không được kết luận file đáng tin.

### Sửa bằng provenance, không bằng xóa dấu nguồn

Để triển khai script bị chặn do origin policy: kiểm tra nơi tải, publisher, integrity, chữ ký, yêu cầu tổ chức, rồi dùng kênh phân phối script được phê duyệt. **Không khuyến nghị xóa MotW hoặc nới ExecutionPolicy như phản xạ** vì có thể xóa tín hiệu an toàn cần thiết.

## 29. Chữ ký script, tin cậy publisher và giới hạn

Trong những policy như `AllSigned`, Authenticode signature có thể là điều kiện để PowerShell cho chạy script. Nhưng:

- Có chữ ký **không đồng nghĩa nội dung không độc hại**.
- Chữ ký chỉ có giá trị nếu chain, publisher trust, revocation và integrity checks hợp lệ theo policy.
- File bị sửa sau khi ký có thể làm signature validation thất bại.
- Một script có chữ ký hợp lệ vẫn chạy dưới **quyền OS của process**, không tự là quyền admin.
- Signing không ngăn script đọc resources mà user vốn có quyền truy cập.

### Kiểm tra signature chỉ đọc

~~~powershell
Get-AuthenticodeSignature -LiteralPath '.\setup.ps1'
~~~

Trường hợp tham số/behavior có khác theo phiên và file type; hãy đối chiếu output `Status`, signer, policy của tổ chức và trust store. Không tin vào hiển thị tên publisher đơn thuần khi integrity/chain chưa được kiểm tra.

### Quy trình phát hành tốt

Source reviewed → build artifact/hash → ký qua khóa được quản trị → phân phối kênh tin cậy → xác minh chính sách ở endpoint → log/audit. Nếu khóa ký bị lộ, phải có incident response và rotation/revocation theo policy.

## 30. ExecutionPolicy không giống AppLocker/WDAC

Windows có những application-control frameworks có thể áp policy lên việc chạy binaries và một số loại scripts thông qua OS/engine integration.

### Ví dụ phạm vi

- **AppLocker** có rules theo publisher/path/hash và enforcement/audit modes tùy Windows edition/policy và file type.
- **Windows Defender Application Control / App Control for Business (WDAC)** có chính sách code integrity và integration để kiểm soát trusted software.
- **PowerShell ConstrainedLanguageMode** có thể được tự động áp cho untrusted scripts trong những tình huống system-wide application control policy, tùy phiên và cấu hình.

### Không tự chuyển tên gọi thành bảo đảm

Một policy được cài nhưng chạy ở **Audit** mode không giống enforcement. Một file type được kiểm soát không có nghĩa tất cả interpreters, plugins, scripts, processes và child operations đều bị hạn chế tương tự. Cần đánh giá **coverage, identity, trust rules, event logs và policy deployment**.

**Security boundary phải được xác định bởi chính sách OS/app control có enforcement được kiểm thử**, không chỉ setting trong shell interactive.

## 31. PowerShell Constrained Language Mode: hạn chế ngôn ngữ, không thay token quyền

PowerShell có nhiều language modes, trong đó `FullLanguage` cung cấp khả năng ngôn ngữ đầy đủ, còn `ConstrainedLanguage` hạn chế một số operations để giảm rủi ro thực thi tùy ý qua language features.

### Quan sát read-only

~~~powershell
$ExecutionContext.SessionState.LanguageMode
~~~

Output có thể là `FullLanguage`, `ConstrainedLanguage` hoặc mode khác. Giá trị này cho biết **session hiện tại** được cấu hình ở mode nào, không chứng minh toàn bộ host đã có enforced application control.

### Những điều cần phân biệt

- Language mode: tính năng ngôn ngữ PowerShell được interpreter cho phép.
- ExecutionPolicy: điều kiện PowerShell chạy scripts theo scope, signatures/origin.
- Windows access token/ACL: process có quyền thao tác resource nào.
- App control/system policy: loại code/ứng dụng được phép chạy, khả năng ép language mode khi policy hỗ trợ.
- Constrained endpoint/JEA: interface cmdlets/roles được cung cấp qua một endpoint quản trị cụ thể.

### Không coi tự chỉnh session là sandbox

Một session tự chọn `ConstrainedLanguage` không phải security boundary chống untrusted actor nếu các entry points khác vẫn cho chạy code với quyền tương đương. Muốn bảo vệ tài nguyên, phải kết hợp system-enforced policy, least privilege và endpoint controls.

## 32. JEA: giao diện quản trị giới hạn khác shell hạn chế

**Just Enough Administration (JEA)** trong PowerShell là một mô hình endpoint management cho phép quản trị viên định nghĩa roles/cmdlets được tiếp cận trong một phiên remote phù hợp.

### Ý tưởng

Thay vì cho user một shell general-purpose với quyền cao:

~~~text
User -> constrained administration endpoint
         -> allowlisted commands / approved parameters
         -> execution under controlled identity
         -> logging and audit policy
~~~

### Vì sao khác đổi ExecutionPolicy?

ExecutionPolicy không tạo role-based command interface; JEA tập trung vào **những commands/parameters/tasks người dùng được phép thực hiện** thông qua endpoint đã cấu hình.

### Điều kiện triển khai

- Endpoint configuration phải được admin quản lý và kiểm thử.
- Chỉ cho commands/parameters thực sự cần thiết.
- Tránh phơi các công cụ general-purpose mang tính interpreter nếu không cần.
- Hiểu những gì chạy dưới run-as identity và quyền OS tương ứng.
- Có logging, audit, credential isolation và chính sách xử lý sự cố.
- Không coi JEA là đủ nếu các entry points khác vào host vẫn không kiểm soát.

## 33. Windows ACL, UAC và quyền “Run as administrator”

Trên Windows, NTFS ACLs và Windows access tokens xác định quyền resource access của một process. UAC và elevation có thể thay token/privileges cho tiến trình có quyền quản trị.

### Khi một script chạy nhưng báo Access denied

Một `.ps1` có thể được PowerShell cho phép tải, nhưng lệnh trong script không thể ghi `C:\Program Files` hay thay service configuration. Đây là lỗi **resource permission**, không nhất thiết ExecutionPolicy.

Ngược lại, một script có quyền đọc và chạy theo OS có thể vẫn bị PowerShell policy hoặc WDAC từ chối.

### Nguyên tắc

- Không bật “Run as administrator” cho mọi script chỉ để chạy nhanh.
- Xác định resource cần quyền đặc biệt và ủy quyền đúng operation.
- Không đưa untrusted script hoặc untrusted arguments vào elevated interpreter.
- Kiểm tra file ACL và inherited permissions trước khi sửa.
- Không dùng `Everyone:FullControl` cho một directory executable hay config chỉ để vượt một lỗi.

### Quyền của script không bằng quyền của nội dung

Một file `setup.ps1` không “mang sẵn” quyền admin vì được lưu trong thư mục có tên `Admin`. Process chạy script có token/identity do launcher/policy quyết định.

## 34. CMD và batch files không dùng ExecutionPolicy của PowerShell

Windows CMD chạy `.cmd`/`.bat` theo cmd.exe semantics; PowerShell `.ps1` đi qua PowerShell engine. Một thiết lập ExecutionPolicy của PowerShell không tự đặt cùng điều kiện lên mọi CMD batch file.

### Ví dụ minh họa

~~~bat
@echo off
echo Hello from CMD
~~~

Đây là **batch script**. Việc chạy nó còn phụ thuộc Windows ACLs, application-control policy và executor identity.

### Command name lookup

CMD có `PATHEXT` và có thể tìm `.COM`, `.EXE`, `.BAT`, `.CMD` theo rules của nó. PowerShell có command precedence riêng, bao gồm aliases/functions/cmdlets/native commands. Vì vậy `setup` có thể resolve tới loại command khác nhau.

### Tránh nhầm cú pháp

- Bash: `./script.sh` hoặc `bash script.sh`.
- PowerShell: `.\script.ps1` trong directory hiện tại khi được policy cho phép.
- CMD: `script.cmd` hoặc path tương ứng.

Việc khác cú pháp launch không phải một lý do để nới quyền OS hoặc bypass policy.

## 35. WSL và Windows scripts dùng hai lớp bảo vệ khác nhau

WSL cho phép Linux distributions chạy Linux processes với file modes và Linux process semantics. Khi WSL Linux process truy cập Windows-mounted filesystem, permission/case/mount semantics còn chịu ảnh hưởng DrvFs/NTFS/config.

### Những điều dễ nhầm

- `chmod +x` trên WSL/Linux path không thay `ExecutionPolicy` của Windows PowerShell.
- Windows `.ps1` policy không quyết định mọi Bash `.sh` được execute trong Linux runtime.
- NTFS ACL và Linux mode mapping trên `/mnt/c` có thể khác ext4 filesystem trong WSL distro.
- Một Windows executable được gọi từ WSL còn đi qua Windows process creation/security policy.
- Linux `sudo` trong WSL không đồng nghĩa nâng quyền thành Windows Administrator.

### Chẩn đoán đúng

Xác định **process thực sự** là Linux ELF/script interpreter, Windows PowerShell, Windows native executable hay một launcher. Sau đó chọn permission/policy của runtime đó, không kết hợp những lệnh nới quyền không liên quan.

## 36. Container: root trong container không tự tương đương root host

Container chạy process trong môi trường cô lập một phần bằng namespaces, cgroups, filesystem mounts và các policies tùy runtime/config.

### Những biện pháp liên quan tới thực thi code

- User identity trong container, rootless/user namespaces khi được cấu hình.
- Linux capabilities thay vì root powers toàn phần.
- Read-only root filesystem và writable mounts có kiểm soát.
- Seccomp system-call filters.
- AppArmor/SELinux labels/profiles.
- No-new-privileges và security options phù hợp.
- Network/resource isolation, process count/timeouts, image provenance.

### Không coi container là shell restriction

Container isolation nằm ở runtime/kernel boundary, nhưng **mức an toàn phụ thuộc cấu hình**. Một container privileged, host mounts nhạy cảm, network/secret access rộng hoặc runtime vulnerability có thể làm threat model thất bại.

### Dockerfile `USER` không bảo đảm mọi runtime giữ identity

Image có thể khai báo default user, nhưng orchestrator/runtime có thể override theo policy. Khi đánh giá, kiểm tra effective user và security context **ở process đang chạy**, không chỉ đọc Dockerfile.

## 37. Chroot, namespaces, MAC và sandbox: khác nhau về boundary

| Cơ chế | Mục tiêu chính | Không nên suy |
| --- | --- | --- |
| `chroot` | Thay filesystem root view cho process theo OS support | Không tự cô lập toàn bộ kernel, network, UID, privileged process |
| Mount/user/PID namespaces | Cách ly một số namespace resources | Không tự giới hạn mọi syscall hoặc data flow |
| Linux seccomp | Giới hạn syscalls theo filter/program policy | Không xác thực path-level data access thay ACL/MAC |
| SELinux/AppArmor | Mandatory access control cho resource/process theo policy | Không tự sửa shell quoting hay script bugs |
| Cgroups/quotas | Giới hạn tài nguyên như CPU/memory/processes | Không tự cho phép/từ chối mọi file access |
| Windows App Control/WDAC | Kiểm soát thực thi trusted code theo policy | Không đồng nghĩa toàn bộ filesystem sandbox |
| Restricted Bash | Giới hạn một số shell features | Không phải user/process isolation |

### Thiết kế nhiều lớp

Nếu mục tiêu là chạy **plugin hoặc script không tin cậy**, hãy tạo ranh giới riêng: OS identity ít quyền, filesystem mounts chỉ cần thiết, process/network constraints, resource quotas, monitor/audit và khả năng thu hồi. Đừng chọn `rbash` hay `noexec` như một giải pháp duy nhất.

## 38. SSH forced commands và restricted accounts

Khi chỉ muốn cho đối tác thực hiện một chức năng từ xa, cấp một interactive shell toàn quyền thường không phù hợp.

~~~text
SSH authentication -> forced command / specialized service
                   -> validated operation + arguments
                   -> least-privilege OS identity
                   -> confined resources + audit
~~~

OpenSSH có các cơ chế như `ForceCommand`, key restrictions, SFTP-only workflows, chroot (khi thích hợp) và account controls. Tính an toàn phụ thuộc cách command xử lý input, environment, shell quoting, filesystem permissions và policy toàn bộ host.

### Điều cần xác nhận

- Có cho phép interactive shell hoặc arbitrary remote command không?
- Input do client cung cấp được validate theo schema nào?
- External command có thể gọi helper processes/plugins không?
- Process identity có thực sự bị giới hạn tài nguyên không?
- SSH keys, authorized commands và logs do ai quản trị?
- Nếu command lỗi hoặc disconnect, cleanup/audit có đảm bảo không?

“Dùng SSH key” hoặc “có forced command” không phải bằng chứng đủ để kết luận tài khoản không thể ảnh hưởng ngoài phạm vi nghiệp vụ.

## 39. Tách quyền phát hành script khỏi quyền chạy script

Một script deploy quan trọng cần hai câu hỏi:

1. **Ai được sửa/phát hành** code?
2. **Ai được khởi chạy** code, với identity/resources nào?

~~~mermaid
flowchart LR
    A["Developer source"] --> B["Review + CI"]
    B --> C["Signed or pinned artifact"]
    C --> D["Deployment service account"]
    D --> E["Approved runtime"]
    E --> F["Minimal permitted resources"]
~~~

Một service account có thể được phép chạy một artifact đã phê duyệt nhưng **không được sửa artifact**. Nếu script nằm trong directory user-writable, review/signing ban đầu có thể mất tác dụng do file bị replace.

### Cần kiểm soát toàn chuỗi

- Source review, branch protections.
- Build runner và dependencies.
- Artifact integrity, signatures/provenance.
- Ownership/ACL của script và parent directories.
- PATH và cách resolve interpreter/external tools.
- Secret management/runtime identity.
- Audit, rollback, incident response.

## 40. CI runner: quyền execute phải khớp execution context

| Triệu chứng | Khả năng | Bằng chứng |
| --- | --- | --- |
| `./scripts/test.sh: Permission denied` | Mode/ACL/parent directory/mount | `ls -l`, Git index, mount info |
| `script not found` | Cwd/path hoặc interpreter missing | `pwd`, shebang, file type |
| `bash script.sh` chạy nhưng `./script.sh` lỗi | Exec-vs-read boundary | Mode và policy |
| Script chạy rồi không ghi được report | Output path/identity/ACL | User và output directory |
| PowerShell `running scripts is disabled` | ExecutionPolicy | `Get-ExecutionPolicy -List` |
| System blocks executable/script | WDAC/AppLocker/system rules | Admin policy/events |
| Tool có local nhưng CI thiếu | PATH/image/version | Exact resolved command |
| Chạy nhầm binary khác | PATH provenance | Which executable được gọi |
| Command đợi password trong CI | Interactive authentication | Noninteractive auth policy |

CI thường không có interactive profile, TTY hoặc identity giống developer laptop. **Sửa build/deploy contract**, không sửa bằng cách nới toàn bộ quyền, in secrets hoặc ép interactive prompts.

## 41. Exit status 126 và 127 chỉ là gợi ý

Nhiều POSIX-like shells dùng:

- `127` khi **command không được tìm thấy**.
- `126` khi command được tìm thấy nhưng **không thể invoke** theo cách shell định nghĩa.

Nhưng chương trình cũng có thể **chủ động trả** các số đó; shell messages/edge cases khác OS, và pipeline có thể che status của lệnh lỗi.

### Cách chẩn đoán chính xác

1. Lưu stderr message của command, không chỉ số status.
2. Xác định tên/path command và cwd.
3. Kiểm tra OS/shell, interpreter, file type.
4. Kiểm tra quyền file, parent directories, ACL, mount.
5. Xác định process identity và system policy.
6. Phân biệt exec-time failure với runtime resource access.
7. Giữ status đúng khi trả về CI runner.

### Bash capture phù hợp với `set -e`

~~~bash
if ./scripts/check.sh; then
    printf 'check succeeded\n'
else
    code=$?
    printf 'check failed: status=%s\n' "$code" >&2
    exit "$code"
fi
~~~

Đây là ví dụ chỉ dùng khi script hợp lệ, tin cậy và được phép chạy. Không suy từ status 126 rằng mọi nguyên nhân chắc chắn là thiếu x bit.

## 42. Log chẩn đoán mà không lộ secrets

Không nên debug CI bằng `env | sort` hoặc bật `set -x` vô điều kiện khi job chứa token/credentials.

### Quan sát tối thiểu trên Bash

~~~bash
printf 'cwd: '
pwd

if [[ -e ./scripts/check.sh ]]; then
    printf 'script exists\n'
else
    printf 'script missing\n'
fi

if [[ -x ./scripts/check.sh ]]; then
    printf 'shell x-test: yes\n'
else
    printf 'shell x-test: no\n'
fi
~~~

`[[ -x ]]` phản ánh khả năng execute ở thời điểm kiểm tra, **không bảo đảm script chạy được** vì còn shebang/loader/policy/mount/races.

### Quan sát tối thiểu trên PowerShell

~~~powershell
Get-ExecutionPolicy -List
$ExecutionContext.SessionState.LanguageMode
Get-Item -LiteralPath '.\setup.ps1' -ErrorAction SilentlyContinue
~~~

Không in full `$env:*`, raw secret values hoặc nội dung secret file. Log nên giữ đủ evidence nhưng giới hạn quyền đọc và retention.

## 43. Đổi quyền hàng loạt có thể làm hỏng security posture

Một thao tác “thêm execute bit cho mọi thứ trong repository” có thể làm cả data/config files trở thành executables hoặc tạo Git index changes ngoài ý định.

### Cách triển khai đúng

- Chỉ thay **đúng file** đã xác định là script executable.
- Nếu script nằm trong package/image, fix mode ở **build/deploy recipe**.
- Khi thay nhiều files, có manifest/allowlist và review danh sách trước.
- Không đặt `chmod 777` cho directory tree chỉ để một app ghi log.
- Không nới quyền source tree khi lỗi thật nằm ở output directory.
- Với directory dùng chung, thiết kế owner/group/ACL và default ACL theo policy.

### Khác biệt trên Windows

`chmod` của Git Bash/WSL trên NTFS có thể là compatibility/mapping, không thay thế management của Windows ACL. Dùng các công cụ/quy trình ACL được tổ chức cho phép thay vì sao chép POSIX chmod semantics một cách máy móc.

## 44. Phòng lab Bash: đọc file khác direct execution

Phòng lab sau chỉ thao tác trong **thư mục tạm vừa tạo**, không đổi quyền file của người khác. Chỉ chạy trên Unix-like host được phép; nếu filesystem temp có `noexec` hoặc policy khác, kết quả có thể khác.

~~~bash
#!/usr/bin/env bash
set -eu

lab_dir=$(mktemp -d) || exit 1
cleanup() {
    rm -f -- "$lab_dir/hello.sh"
    rmdir -- "$lab_dir"
}
trap cleanup EXIT

printf '#!/usr/bin/env bash\nprintf "lab OK\\n"\n' > "$lab_dir/hello.sh"
chmod u=rw,go= "$lab_dir/hello.sh"

printf 'Step 1: interpreter reads script\n'
bash "$lab_dir/hello.sh"

chmod u+x "$lab_dir/hello.sh"
printf 'Step 2: direct execution of trusted lab script\n'
"$lab_dir/hello.sh"
~~~

### Quan sát

- File lab do người học tạo đầu tiên có quyền đọc/ghi cho owner, không có execute bit.
- Bash có thể đọc nội dung file như script khi quyền đọc phù hợp.
- Direct launch cần mode, interpreter, mount và policy phù hợp.
- Cleanup chỉ xóa **tệp và directory của lab**; không dùng sudo hoặc recursive chmod.

**Giới hạn:** `mktemp`/`chmod` có behavior tùy OS, mount/ACL. Không dùng production scripts hoặc folder chia sẻ làm đối tượng thử nghiệm.

## 45. Chẩn đoán repository bằng lệnh chỉ đọc

Nếu được phép đọc repository đang làm việc:

~~~bash
printf 'cwd: '
pwd
id
ls -l -- ./scripts/check.sh
git ls-files --stage -- scripts/check.sh
~~~

### Những câu hỏi cần trả lời

- Exact path và case đúng chưa?
- Script có trong Git index không?
- Executable mode trong Git index là gì?
- Checkout filesystem giữ mode như kỳ vọng không?
- User có directory traverse và script read/exec permission không?
- Shebang trỏ đúng interpreter không?
- Filesystem có `noexec`/ACL/MAC restrictions không?
- CI shell, runner và cwd có khác local không?

Lệnh `git` chỉ hoạt động khi có repository; thiếu command hoặc file cũng là evidence. **Không thay mode trước khi xác định lỗi**.

## 46. Phòng lab PowerShell chỉ đọc

Trên Windows PowerShell hoặc PowerShell được cấp phép đọc policy:

~~~powershell
Write-Output 'PowerShell version:'
$PSVersionTable.PSVersion

Write-Output 'Effective ExecutionPolicy:'
Get-ExecutionPolicy

Write-Output 'Policy scopes:'
Get-ExecutionPolicy -List

Write-Output 'Language mode:'
$ExecutionContext.SessionState.LanguageMode
~~~

Đoạn này không gọi `Set-ExecutionPolicy`, không xóa MotW, không đụng Group Policy hoặc trust store.

### Diễn giải

- Nếu có `MachinePolicy`/`UserPolicy`, kiểm tra quyết định quản trị tương ứng.
- Nếu một scope `Undefined`, chưa chắc effective policy Undefined.
- Language mode chỉ mô tả session hiện tại, không chứng minh host có WDAC enforcement.
- Trên Linux/macOS, PowerShell ExecutionPolicy behavior khác Windows.
- Nếu lỗi do ACL/resource access, thay ExecutionPolicy không chữa được.

## 47. Tình huống A: script thiếu x bit nhưng Bash đọc được

**Dấu hiệu:** `./test.sh` báo Permission denied, nhưng `bash test.sh` có thể chạy nếu file readable.

**Cơ chế:** Direct exec và interpreter đọc script là **hai đường khác nhau**. File mode x bit không phải cơ chế ngăn mọi cách chạy logic text.

**Hướng xử lý:** Nếu dự án cần direct launch, xác minh mode trong Git/build recipe và cấp đúng owner/group execute theo policy. Nếu tổ chức có chủ đích hạn chế execution, không coi interpreter invocation là cách hợp lệ để né chính sách.

## 48. Tình huống B: có x bit nhưng vẫn Permission denied

**Giả thuyết:** Parent directory thiếu traverse, ACL, mount `noexec`, MAC, identity mismatch, interpreter bị chặn hoặc filesystem behavior khác.

**Chẩn đoán:** Kiểm tra exact path, OS shell/loader, parent permissions, mount, interpreter, effective user và security audit logs khi phù hợp.

**Không làm:** Tự thêm `sudo` hoặc `chmod 777` để “thử xem hết lỗi chưa”. Điều đó có thể tạo side effects, sai ownership và làm mất trust boundary.

## 49. Tình huống C: PowerShell policy chặn `setup.ps1`

**Dấu hiệu:** `.\setup.ps1` bị thông báo execution-policy restriction, file tồn tại và có quyền đọc.

**Kiểm tra:** `Get-ExecutionPolicy -List`, platform/version, source zone/MotW và Authenticode signature theo policy.

**Sửa có kiểm soát:** Xác minh publisher/source, triển khai/ký script theo policy, hoặc yêu cầu admin cung cấp execution route đã được phê duyệt. Không nới máy thành `Unrestricted`/`Bypass` và không xóa provenance marker theo thói quen.

## 50. Tình huống D: user bị giới hạn bởi `rbash` nhưng còn quá nhiều khả năng

**Bối cảnh:** Một operator account dùng restricted shell, nhưng được phép chạy một tool general-purpose có nhiều tính năng mở file/extension/child process.

**Vấn đề:** Restrictions của shell chỉ áp dụng cho interpreter đó; tool có quyền OS của account, nên command-name allowlist không đảm bảo resource confinement.

**Thiết kế lại:** Chọn tool chuyên biệt có API allowlist thao tác rõ, identity ít quyền, filesystem read-only nơi phù hợp, trusted binary dirs, network/resource controls và logging. Kiểm thử đầy đủ các entry points, không chỉ phiên interactive.

## 51. Tình huống E: Windows `.cmd` vẫn chạy trong khi PowerShell `.ps1` bị chặn

**Giải thích:** `.cmd` được CMD xử lý; `.ps1` do PowerShell engine kiểm soát, và ExecutionPolicy không tự là application-control policy cho mọi script format.

**Không kết luận:** “Máy không có security controls” hoặc “ExecutionPolicy đã bị vô hiệu”. Phải kiểm tra Windows ACL, AppLocker/WDAC, signer/trust rules và process token theo từng executable/script type.

## 52. Tình huống F: CI runner “không có quyền” dù local admin chạy được

**Dấu hiệu:** Script cần ghi một directory của hệ thống; máy developer chạy elevated nên thành công, CI standard-user container thất bại.

**Nguyên nhân:** Runner identity/resource scope khác. Thêm execute bit vào script không cấp quyền ghi resource đích.

**Sửa:** Chọn output directory do job sở hữu hoặc tạo một bước deploy privileged tối thiểu được policy phê duyệt. Tách build/test (quyền thấp) khỏi deploy (quyền được kiểm soát), không chạy toàn job bằng admin/root.

## 53. Bài tập thực hành có đáp án

Bộ bài tập chỉ dùng dữ liệu giả lập, các lệnh quan sát hoặc phòng lab tạm của chính người học. Không áp dụng thay quyền trên thư mục hệ thống, không nới PowerShell policy, không dùng sudo/admin để thử bypass, không thực thi file hoặc remote command không tin cậy. Khi một thao tác phụ thuộc OS, hãy nói rõ Bash/Linux, PowerShell/Windows hay CI runner cụ thể.

### Bài 1 — Quyền `r/w/x`

**Câu hỏi:** Với regular file trên POSIX, `r`, `w` và `x` thường có ý nghĩa gì?

**Đáp án:** `r` đọc, `w` ghi/sửa, `x` cho phép direct execution khi các điều kiện OS/interpreter/policy khác cũng thỏa. Không coi `x` đồng nghĩa có root privilege.

### Bài 2 — `x` của directory

**Câu hỏi:** Parent directory không cho user traverse, nhưng script bên trong có `0755`. Có chắc direct execution thành công không?

**Đáp án:** Không. Process phải traverse các parent directories và đủ file/mount/policy permissions.

### Bài 3 — Mode `0644`

**Câu hỏi:** `0644` thường tương ứng quyền nào?

**Đáp án:** Owner read/write, group/others read. Không có execute bit trong ba nhóm mode bits.

### Bài 4 — Mode `0700`

**Câu hỏi:** `0700` cho một regular file/directory thường cấp những quyền truyền thống nào?

**Đáp án:** Owner rwx, group và others không có mode-bit access. ACL, root privileges và filesystem policy vẫn có thể ảnh hưởng quyền thực.

### Bài 5 — Thiếu x bit

**Tình huống:** `./hello.sh` bị Permission denied nhưng `bash hello.sh` có thể đọc script.

**Đáp án:** Direct execution và interpreter đọc file khác nhau. Kiểm tra mode/ACL/mount/shebang; không cố dùng interpreter để né tổ chức cấm thực thi script.

### Bài 6 — `source` khác `bash`

**Câu hỏi:** `source ./setup.sh` có thể thay PATH/cwd của current shell không?

**Đáp án:** Có. `source` thực thi trong current shell, không khởi tạo shell process mới như `bash setup.sh`. Chỉ source file được tin cậy.

### Bài 7 — Shebang

**Câu hỏi:** `#!/usr/bin/env bash` chỉ định interpreter như thế nào?

**Đáp án:** Kernel/launch cơ chế script gọi `/usr/bin/env`; `env` tìm `bash` theo PATH được cung cấp. Interpreter provenance cần được kiểm soát.

### Bài 8 — POSIX `sh` và Bash

**Tình huống:** Script có Bash arrays nhưng shebang `#!/bin/sh`. Có portable không?

**Đáp án:** Không bảo đảm. `/bin/sh` không phải lúc nào là Bash; cần dùng POSIX syntax hoặc chỉ định Bash có chủ đích.

### Bài 9 — CRLF

**Tình huống:** Script Linux có shebang nhưng báo `bad interpreter` sau checkout từ Windows.

**Đáp án:** Kiểm tra bytes/CRLF, path interpreter, BOM/file encoding trước khi thay permissions.

### Bài 10 — `umask`

**Câu hỏi:** `umask` có tự sửa quyền của tất cả files đã tồn tại không?

**Đáp án:** Không. Nó ảnh hưởng quyền lúc **tạo** files/directories theo file creation mode và policies/ACL liên quan.

### Bài 11 — ACL

**Câu hỏi:** `ls -l` hiển thị mode bits; có đủ để kết luận quyền effective của một user trên Linux không?

**Đáp án:** Không. Cần xem identity/groups, ACL masks, parent traversal, filesystem, mount và MAC policies. `getfacl` có thể hữu ích nếu supported.

### Bài 12 — `sudo`

**Tình huống:** Script không mở được `./config.json` từ cwd. Có nên thêm `sudo` ngay?

**Đáp án:** Không. Xác minh exact path, file permissions và nguyên nhân; sudo thay identity/quyền có thể gây side effects, không phải sửa chung.

### Bài 13 — `noexec`

**Câu hỏi:** Mount `noexec` có phải sandbox ngăn mọi cách diễn giải code không?

**Đáp án:** Không. Nó thường chặn direct execution từ mount; các cơ chế đọc file/interpreter khác và OS access vẫn cần policy riêng.

### Bài 14 — Git executable mode

**Yêu cầu:** Chọn lệnh read-only xem Git index mode của `scripts/deploy.sh`.

**Đáp án:**

~~~bash
git ls-files --stage -- scripts/deploy.sh
~~~

Thông tin Git index không thay toàn bộ OS permissions hoặc mount policy.

### Bài 15 — Status 126/127

**Câu hỏi:** POSIX-like shell thường dùng 126 và 127 khi nào?

**Đáp án:** 126 là command tìm thấy nhưng không invoke được; 127 là command not found. Chúng chỉ là gợi ý, application có thể trả cùng codes.

### Bài 16 — Runtime file access

**Tình huống:** Script chạy thành công nhưng không ghi được log directory.

**Đáp án:** Đây có thể là lỗi resource permissions trong quá trình chạy, không phải thiếu executable bit của script.

### Bài 17 — Command provenance

**Câu hỏi:** Vì sao PATH có user-writable directory đầu danh sách nguy hiểm cho script privileged?

**Đáp án:** Command/interpreter/helper được resolve có thể bị thay bởi user không tin cậy. Giữ trusted paths, ownership và dependency provenance.

### Bài 18 — Quyền thay file

**Câu hỏi:** Một binary mode `0755` nằm trong parent directory user-writable có chắc không thể bị thay không?

**Đáp án:** Không. Directory entry có thể bị rename/replace theo permissions và policy. Bảo vệ parent directories.

### Bài 19 — User identity

**Câu hỏi:** `whoami` trong laptop của developer có chứng minh CI process chạy dưới cùng user không?

**Đáp án:** Không. Phải quan sát identity của process thực tế ở runner/container.

### Bài 20 — Quyền tối thiểu

**Yêu cầu:** Một job build chỉ cần đọc source và ghi output trong workspace. Có cần chạy toàn job bằng root không?

**Đáp án:** Không. Dùng standard user/quyền workspace phù hợp; tách deployment quyền cao thành bước được phê duyệt khi cần.

### Bài 21 — Restricted Bash

**Câu hỏi:** `rbash` có tự thay UID/GID và áp syscall sandbox cho mọi process con không?

**Đáp án:** Không. Nó hạn chế một số shell features. Quyền thực tế vẫn thuộc OS identity và các confinement policies.

### Bài 22 — `cd` trong restricted Bash

**Câu hỏi:** `cd` có thể bị từ chối trong restricted Bash. Vậy external process có tự không thể mở file ở directory khác không?

**Đáp án:** Không. Cấm shell `cd` khác với cấm OS file access qua absolute paths/APIs.

### Bài 23 — Redirect

**Câu hỏi:** Shell cấm `> file` có đủ cấm external tools ghi file không?

**Đáp án:** Không. External tools có file I/O APIs, bị giới hạn bởi OS permissions/MAC/sandbox, không chỉ shell parser.

### Bài 24 — Restricted account SSH

**Tình huống:** Account login shell `rbash`, nhưng SSH còn cho một subsystem khác. Có thể coi toàn account đã bị chặn mọi entry point không?

**Đáp án:** Không. Kiểm tra mọi transport/entry point, forced command, key policy, OS identity và filesystem confinement.

### Bài 25 — ExecutionPolicy

**Câu hỏi:** PowerShell `ExecutionPolicy=Restricted` có phải kernel code-execution sandbox không?

**Đáp án:** Không. Nó giúp ngăn việc vô ý chạy scripts theo policy; không phải security boundary chống cố tình chạy code.

### Bài 26 — Policy scopes

**Yêu cầu:** Lệnh PowerShell read-only xem các ExecutionPolicy scopes.

**Đáp án:**

~~~powershell
Get-ExecutionPolicy -List
~~~

Effective policy phụ thuộc precedence và Group Policy.

### Bài 27 — MachinePolicy

**Tình huống:** `MachinePolicy` được áp từ Group Policy, local scope có setting khác. Nên xử lý thế nào?

**Đáp án:** Xem effective policy/precedence, trao đổi với admin nếu deployment cần thay đổi. Không nới một scope khác rồi coi đã tuân thủ policy.

### Bài 28 — RemoteSigned

**Câu hỏi:** Hai scripts nội dung giống nhau nhưng một có Mark-of-the-Web. Vì sao PowerShell có thể xử lý khác?

**Đáp án:** Origin/zone metadata có thể ảnh hưởng policy như RemoteSigned. Cần xác minh nguồn, signing và platform.

### Bài 29 — Script signature

**Câu hỏi:** Một file có Authenticode signature hợp lệ có chắc an toàn và chạy với quyền admin không?

**Đáp án:** Không. Signature liên quan integrity/publisher trust, không đánh giá mọi hành vi logic hoặc nâng quyền OS.

### Bài 30 — Lệnh kiểm tra signature

**Yêu cầu:** Chọn lệnh PowerShell để xem signature status của file đã được phép đọc.

**Đáp án:**

~~~powershell
Get-AuthenticodeSignature -LiteralPath '.\setup.ps1'
~~~

Đối chiếu chain/trust/policy thay vì chỉ xem tên publisher.

### Bài 31 — AppLocker/WDAC

**Câu hỏi:** ExecutionPolicy có tương đương AppLocker/WDAC không?

**Đáp án:** Không. App control có chính sách trust/enforcement riêng; cần xét rule coverage, mode audit/enforce và engine integration.

### Bài 32 — Constrained Language Mode

**Yêu cầu:** Xem language mode hiện tại của PowerShell session.

**Đáp án:**

~~~powershell
$ExecutionContext.SessionState.LanguageMode
~~~

Không dùng kết quả này làm bằng chứng toàn host đã có enforced app-control policy.

### Bài 33 — JEA

**Câu hỏi:** JEA hướng đến vấn đề nào khác với ExecutionPolicy?

**Đáp án:** JEA xây remote administration endpoint có roles/commands được cấp phép; ExecutionPolicy chủ yếu quản lý điều kiện chạy script files trong PowerShell.

### Bài 34 — CMD batch

**Tình huống:** `.ps1` bị ExecutionPolicy chặn nhưng `.cmd` vẫn có thể chạy. Có mâu thuẫn không?

**Đáp án:** Không. CMD và PowerShell là interpreters khác nhau; app control/ACL cũng có rules khác. Không coi một setting áp cho mọi file type.

### Bài 35 — Windows UAC

**Câu hỏi:** File ở folder mang chữ “Admin” có tự chạy với elevated token không?

**Đáp án:** Không. Process token/elevation do launcher/OS policies xác định; tên path không cấp quyền.

### Bài 36 — WSL

**Câu hỏi:** `chmod +x` cho Linux script trong WSL có tự thay PowerShell ExecutionPolicy trên Windows không?

**Đáp án:** Không. Linux mode và Windows PowerShell policy thuộc hai runtime/security layers khác nhau.

### Bài 37 — Container

**Câu hỏi:** Container process chạy root bên trong có tự được quyền root toàn host không?

**Đáp án:** Không nhất thiết. Quyền thực phụ thuộc namespaces, mounts, capabilities, privileged settings và host/runtime security.

### Bài 38 — `chroot`

**Câu hỏi:** `chroot` có tự ngăn toàn bộ network/syscalls và đặc quyền root không?

**Đáp án:** Không. Nó thay filesystem root view theo OS semantics; cần các confinement controls bổ sung cho untrusted workloads.

### Bài 39 — SSH forced command

**Tình huống:** SSH chỉ cho một forced command nhưng external tool có nhiều chức năng hơn nhiệm vụ. Có chắc đã giới hạn OS resource access không?

**Đáp án:** Không. Phải thiết kế giao diện allowlisted, kiểm soát command/parameters, account rights, PATH, filesystem và mọi entry points.

### Bài 40 — Phân loại lỗi trước khi sửa

**Yêu cầu:** Nêu sáu bằng chứng cần thu thập khi script bị chặn.

**Đáp án:** Exact command/path + cwd; OS và shell/version; interpreter/shebang/file type; identity/group/ACL/parent permissions; mount/noexec/MAC/app-control policy; Git mode/line endings; lỗi stderr/exit status và audit logs. Chỉ sửa đúng lớp, không tự cấp quyền rộng.

## 54. Checklist trước khi chạy hoặc cấp quyền cho script

- [ ] Tôi biết shell/parser, OS và filesystem đang xử lý file.
- [ ] Tôi phân biệt command lookup với file mở như resource.
- [ ] Tôi biết `./script.sh` khác `bash script.sh` và `source script.sh`.
- [ ] Tôi chỉ source shell code từ nguồn được kiểm soát.
- [ ] Tôi hiểu shebang chọn interpreter, không tự cấp quyền execute.
- [ ] Tôi kiểm tra đúng interpreter path/version và line endings.
- [ ] Tôi phân biệt quyền r/w/x trên regular file.
- [ ] Tôi biết `x` trên directory thường liên quan traverse/search.
- [ ] Tôi xem cả parent directory ACL/mode, không chỉ mode file chính.
- [ ] Tôi xét owner, effective UID/GID và supplementary groups.
- [ ] Tôi không coi `ls -l` là phép tính quyền hiệu lực hoàn chỉnh.
- [ ] Tôi hiểu ACL masks, mount policy và MAC có thể từ chối access.
- [ ] Tôi biết `umask` ảnh hưởng file creation, không sửa mọi file cũ.
- [ ] Tôi không dùng `chmod 777` hoặc recursive chmod để chữa lỗi đoán mò.
- [ ] Tôi không thêm `sudo` khi chưa hiểu privilege thực sự cần.
- [ ] Tôi chỉ nâng quyền cho operation cần thiết, không cho toàn pipeline.
- [ ] Tôi không coi execute bit là quyền root hoặc script integrity.
- [ ] Tôi biết `noexec` chủ yếu hạn chế direct execution chứ không tự sandbox code.
- [ ] Tôi bảo vệ write access của script và parent directories.
- [ ] Tôi xác minh executable được lookup qua PATH do trusted source cấu hình.
- [ ] Tôi không đặt user-writable directories ở đầu trusted PATH.
- [ ] Tôi xác định Git executable mode, checkout, shebang và mount khi CI lỗi.
- [ ] Tôi phân biệt restricted shell với OS sandbox/process isolation.
- [ ] Tôi không coi cấm `cd` hay redirection là cấm mọi filesystem access.
- [ ] Tôi kiểm tra commands bên ngoài có helper/plugins/extension features không.
- [ ] Tôi biết restricted Bash restrictions phụ thuộc version/startup configuration.
- [ ] Tôi không để untrusted user ghi startup files hoặc binary dirs của restricted account.
- [ ] Tôi kiểm tra tất cả SSH/subsystem/API/scheduler entry points.
- [ ] Tôi dùng forced-command/service interface chuyên biệt khi cần giới hạn nhiệm vụ.
- [ ] Tôi hiểu tài khoản vẫn có OS permissions dù shell bị hạn chế.
- [ ] Tôi dùng application confinement, MAC và identity ít quyền khi chạy untrusted code.
- [ ] Tôi hiểu `chroot`, namespaces, seccomp và cgroups kiểm soát các mặt khác nhau.
- [ ] Tôi không coi Docker container mặc định là sandbox an toàn cho mọi threat model.
- [ ] Tôi không bật privileged container hoặc host mounts nhạy cảm theo thói quen.
- [ ] Tôi xác định Windows `ps1`, `cmd`, `bat`, `exe` có launch engines/policies khác.
- [ ] Tôi phân biệt Windows ACL/UAC/token với PowerShell ExecutionPolicy.
- [ ] Tôi dùng `Get-ExecutionPolicy -List` để hiểu các scopes.
- [ ] Tôi biết Group Policy có thể ưu tiên hơn user/local settings.
- [ ] Tôi không nới ExecutionPolicy để vượt policy của tổ chức.
- [ ] Tôi biết RemoteSigned có thể phụ thuộc source zone/Mark-of-the-Web.
- [ ] Tôi xác minh signer/chain/trust theo policy khi dùng signed scripts.
- [ ] Tôi không coi chữ ký hợp lệ là bảo đảm logic code vô hại.
- [ ] Tôi phân biệt AppLocker/WDAC enforcement với audit-only configuration.
- [ ] Tôi không coi session LanguageMode tự chứng minh host đã có system-wide confinement.
- [ ] Tôi hiểu JEA cần endpoint/roles/commands được quản trị và kiểm thử.
- [ ] Tôi không áp Linux `chmod` semantics lên Windows ACL một cách máy móc.
- [ ] Tôi biết WSL Linux file modes và Windows ExecutionPolicy khác runtime.
- [ ] Tôi kiểm tra effective CI runner identity thay vì suy từ laptop.
- [ ] Tôi không in toàn bộ environment hoặc bật shell trace cạnh secrets.
- [ ] Tôi ghi status và stderr của đúng command, không ghi đè `$?` tùy tiện.
- [ ] Tôi biết mã thoát 126/127 là gợi ý, không xác định duy nhất nguyên nhân.
- [ ] Tôi phân biệt lỗi direct exec với lỗi resource access sau khi process đã chạy.
- [ ] Tôi giữ riêng quyền sửa/phát hành script và quyền chạy artifact đã kiểm soát.
- [ ] Tôi kiểm soát artifact provenance và dependency chain tới runtime.
- [ ] Tôi biết signing và trusted source không tự bảo đảm business logic đúng.
- [ ] Tôi dùng least-privilege service accounts và scoped credentials.
- [ ] Tôi tách build/test khỏi deploy operations cần privilege cao.
- [ ] Tôi kiểm tra logs, audit events, mount/ACL và app-control policy có liên quan.
- [ ] Tôi không thực hiện thay quyền, chạy code hay remote commands ngoài phạm vi được cấp.
- [ ] Tôi có thể giải thích sự cố bằng đúng lớp: lookup, file access, exec format, interpreter, policy, resource permission.

## 55. Ghi nhớ

**Quyền chạy script có nhiều lớp và phải chẩn đoán đúng lớp.** Trên Unix-like, `r/w/x` có ý nghĩa khác nhau giữa regular files và directories; `./script.sh` yêu cầu OS launch file, trong khi `bash script.sh` dùng Bash mở file như dữ liệu, còn `source script.sh` chạy code ngay trong current shell. Shebang, executable bit, directory traversal, ACL, mount `noexec`, interpreter availability, MAC và runtime permissions đều ảnh hưởng kết quả. Chỉ `chmod +x` hoặc thêm `sudo` không sửa được mọi lỗi; nới rộng quyền tùy tiện còn làm tăng rủi ro.

**Restricted Bash là giới hạn của shell interface, không phải sandbox.** Nó có thể từ chối `cd`, thay PATH hoặc một số redirects, nhưng không tự giảm quyền OS, không áp chính sách lên tất cả executable bên ngoài và không kiểm soát mọi SSH/API entry point. Với người dùng hay script không tin cậy, cần ranh giới được kernel hoặc application-control framework thực thi: identity ít quyền, filesystem/resource confinement, trusted PATH/binaries, network/process constraints, quota và audit. `chroot`, namespaces, seccomp, MAC và containers cũng khác phạm vi; chỉ có một thành phần không đồng nghĩa có cách ly toàn diện.

**Windows có nhiều policy không thể gộp làm một.** NTFS ACL/UAC/token quyết định quyền hệ điều hành; CMD xử lý `.cmd/.bat`; PowerShell ExecutionPolicy quản lý những điều kiện chạy script theo scope và source/signature; AppLocker/WDAC có những application-control rules riêng; ConstrainedLanguageMode và JEA giới hạn năng lực ngôn ngữ/endpoint trong contexts phù hợp. ExecutionPolicy **không phải ranh giới bảo mật chống cố tình thực thi code**. Khi script bị chặn, xem effective policy, source/Mark-of-the-Web, signing/trust và rules doanh nghiệp; không tự xóa dấu nguồn hay đổi máy sang policy lỏng hơn.

**Một script an toàn cần bảo vệ cả nguồn và môi trường chạy.** Giới hạn ai được sửa/phát hành, giữ artifacts được review/ký/kiểm chứng, không để scripts hoặc parent directories user-writable ngoài ý muốn, kiểm soát interpreter và PATH provenance, phân biệt build/test quyền thấp với deploy quyền cao, không truyền credentials rộng cho child processes hoặc bật verbose logs lộ secrets. Git executable mode, line endings và CI runner identity phải được xử lý ở build contract, không phải giải quyết bằng recursive chmod.

**Khi gặp lỗi, ghi đủ chứng cứ trước khi sửa:** exact command và path/cwd; OS/shell/version; shebang, file type, encoding; user/group/ACL và parent directories; mount/noexec/MAC; PowerShell/group/app-control policies; stderr và exit status của đúng lệnh. Sau đó chỉ thay đổi **đúng nguyên nhân với quyền tối thiểu**. Thiết kế đó giúp shell automation dễ kiểm tra, portable, vận hành được và có ranh giới bảo mật rõ ràng.




