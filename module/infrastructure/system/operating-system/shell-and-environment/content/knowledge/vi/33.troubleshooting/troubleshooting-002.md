# Xác minh chương trình thực tế được tìm từ PATH

Bạn gõ `python --version`, nhưng terminal và CI báo hai phiên bản khác nhau. Bạn cài CLI mới rồi vẫn chạy bản cũ. `where.exe node` hiện một đường dẫn, trong khi PowerShell `Get-Command node` lại cho kết quả có vẻ khác. Hoặc một lệnh có tên giống executable nhưng thực chất là **alias, function, builtin, script shim hoặc đường dẫn symlink**. Để giải thích chính xác, ta phải **xác minh quá trình phân giải tên lệnh** chứ không chỉ nhìn kết quả `--version` hoặc đoán theo thư mục cài đặt.

Bài **“Xác minh chương trình thực tế được tìm từ PATH”** thuộc chương **Chẩn đoán** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng I/O, pipeline và mã thoát, tập viết script, quản lý tiến trình và cấu hình PATH, đồng thời phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Bài này cung cấp quy trình điều tra có thể tái hiện để xác định **lệnh nào được shell chọn, file nào nằm sau lệnh đó, và process nào cuối cùng được thực thi**.

**Sau khi học, bạn có thể:**

- Phân biệt **tên command**, **command resolution**, **PATH search**, **executable file**, **launcher/shim**, **process image**, và **phiên bản runtime thực sự**.
- Phân biệt kết quả `type`/`command -v`/`hash` trong Bash với `Get-Command` trong PowerShell và `where.exe`/`where` trong CMD.
- Nhận ra vì sao alias, function, builtin và PATH cache có thể khiến việc kiểm tra bằng `which` không đủ.
- Hiểu thứ tự PATH, current working directory, phần mở rộng, `PATHEXT`, symbolic links, wrappers và version managers.
- Xác minh Python interpreter từ `sys.executable` và liên hệ đúng `pip`, `python -m pip`, virtual environment hoặc version manager.
- Xác định đúng context **shell tương tác, shell không tương tác, service, SSH, container, CI runner hoặc job scheduler**.
- Kiểm tra file executable, real path, ownership/permission/provenance một cách thận trọng, tránh PATH hijacking và cài nhầm phiên bản.
- Tách lỗi “command not found”, “permission denied”, “wrong version”, “wrong dependency” và “different runtime context”.
- Viết một runbook chỉ đọc, có bảng chứng cứ, bài lab, bài tập và checklist kiểm tra lại sau sửa cấu hình.

**Phạm vi an toàn:** Các câu lệnh chính trong bài chỉ đọc trạng thái. Ví dụ sửa PATH hoặc tạo wrapper được ghi rõ là **minh họa**, không yêu cầu áp dụng cho máy production. Đường dẫn chỉ mang tính ví dụ; không khẳng định các chương trình đã được cài trên thiết bị hiện tại.

## 1. “Chạy chương trình từ PATH” có nghĩa chính xác là gì?

Khi shell nhận một command word, nó phải tìm đối tượng tương ứng. Trong trường hợp phổ biến, nếu tên không chứa đường dẫn chỉ định rõ, shell có thể tìm executable trong các thư mục được liệt kê trong biến môi trường `PATH`. Nhưng **PATH không phải bước tìm kiếm duy nhất**.

~~~text
Người dùng nhập:  tool --help
                      |
                      v
         Shell phân tích syntax trước
                      |
                      v
         Tìm command được gọi là "tool"
                      |
        +-------------+---------------+
        |             |               |
       Alias       Function        Builtin
        |             |               |
        +-------------+---------------+
                      |
          Nếu cần executable bên ngoài
                      |
                      v
              Tìm kiếm theo PATH
                      |
                      v
              Resolved file / shim
                      |
                      v
            OS tạo hoặc thay process
                      |
                      v
           Program/process thực chạy
~~~

Đây là sơ đồ khái niệm, **không phải thuật toán tuyệt đối của mọi shell**. Trình tự ưu tiên, khả năng hash đường dẫn, tên có extension, phần mở rộng và cơ chế thực thi khác nhau giữa Bash, POSIX sh, PowerShell, CMD và OS.

### 1.1. PATH là một phần của environment process

`PATH` là chuỗi environment mà một process nhận được khi được tạo, có thể sửa theo phiên hiện tại hoặc cho child. Nó **không phải** “danh sách chương trình đã cài đặt” và cũng không phải một database toàn hệ thống mà mọi process phải đọc đồng thời.

### 1.2. PATH thường chỉ liệt kê thư mục

Ví dụ POSIX:

~~~text
/usr/local/bin:/usr/bin:/bin
~~~

Ví dụ Windows:

~~~text
C:\Program Files\Tools;C:\Windows\System32;C:\Windows
~~~

Trên POSIX-like shells, các directory entries thường được tách bằng dấu hai chấm `:`; trên Windows thường dùng dấu chấm phẩy `;`. Đừng lấy một chuỗi từ OS này rồi áp y nguyên cho OS kia.

### 1.3. Shell chọn cái gì khác app tự báo phiên bản

`tool --version` nói điều mà **chương trình được gọi** tự in. Nó không đủ chứng minh đường dẫn tìm thấy, symlink target, executable đã được sửa khi nào, hoặc tool đang dùng runtime/plugin nào. Muốn chắc, phải kết hợp lookup + file identity + process/runtime evidence.

### 1.4. Một lời gọi qua đường dẫn rõ có thể bỏ qua PATH lookup

Ví dụ:

~~~bash
# Chỉ là ví dụ đường dẫn, không chạy nếu file không tồn tại.
/usr/local/bin/tool --version
~~~

Khi command word chứa slash trong Bash/POSIX shell, shell không cần dò danh sách PATH để chọn executable đó. Tuy vậy tệp đó vẫn có thể là symlink, script có shebang hoặc wrapper gọi chương trình khác.

### 1.5. Không thấy trong PATH chưa chắc không cài

Một binary có thể tồn tại ở thư mục ngoài PATH, là module được load thông qua runtime, do trình khởi chạy GUI gọi, hoặc chỉ có dưới tên khác. `command not found` thường có nghĩa **cơ chế tra cứu của command trong đúng context đó thất bại**, không tự chứng minh package chưa tồn tại.

## 2. Phân biệt sáu đối tượng dễ bị gọi chung là “chương trình”

| Khái niệm | Ví dụ | Điều nó chứng minh |
| --- | --- | --- |
| Command name | `python`, `node`, `git` | Chuỗi tên người gọi yêu cầu shell xử lý |
| Alias | `alias python=...` | Tên được shell mở rộng theo cấu hình |
| Shell function/builtin | `cd`, `type`, function `python()` | Có thể không cần external executable |
| Executable/launcher path | `/usr/bin/python3` hoặc `C:\Tools\python.exe` | File được chọn ở một bước tra cứu |
| Wrapper/shim/symlink | Một file nhỏ hoặc link tới runtime khác | Lớp trung gian có thể chuyển tiếp command |
| Actual running process | PID, image/path, arguments, interpreter | Đối tượng thực đang chạy trong OS context |

### 2.1. Alias không nhất thiết là executable

Một alias có thể mở rộng tên thành một chuỗi command khác hoặc thêm options; `which` từ một external executable có thể không biết alias của shell đang dùng.

### 2.2. Function có thể che executable cùng tên

Một shell function tên `python` có thể chạy logging, chọn interpreter hoặc không chạy Python gì cả. Phải xem loại đối tượng mà shell chọn **trước khi** suy về PATH.

### 2.3. Builtin không nhất thiết có file độc lập

`cd`, `export` hoặc `type` trong Bash thường là shell builtins. `which cd` có thể không trả cùng khái niệm như `type cd`.

### 2.4. Một executable path có thể chỉ là điểm khởi đầu

Script có shebang `#!/usr/bin/env python3` phụ thuộc PATH để tìm interpreter khi chạy theo cơ chế phù hợp; wrapper có thể gọi child khác hoặc version manager shim có thể tự quyết định runtime theo thư mục dự án.

### 2.5. Thư mục cài đặt không bằng executable đã chọn

Có thể máy chứa ba bản của cùng tool trong `/usr/bin`, `/usr/local/bin` và một virtual environment. “Đã cài tool X” chưa trả lời **shell nào dùng bản nào**.

### 2.6. Process đang chạy khác lookup ở thời điểm hiện tại

Một service đã được tạo trước khi PATH thay đổi có thể vẫn chạy binary cũ. Shell mới nhìn thấy phiên bản mới không chứng minh process service đã được restart hoặc dùng image mới.

## 3. Bản đồ điều tra ba tầng

Để tránh kết luận nhầm, hãy chia vấn đề thành ba câu hỏi:

**Tầng A — Shell đang chọn tên nào?** Cần biết alias/function/builtin/file, và cơ chế tìm kiếm nào được áp dụng trong **shell hiện tại**.

**Tầng B — File nào đứng sau lựa chọn đó?** Cần biết absolute path, symlink target, shim/wrapper, file type, permissions và provenance.

**Tầng C — Khi chạy, process thực dùng gì?** Cần biết interpreter/runtime, arguments, PID/path, environment và tài nguyên tải động; xác nhận từ ứng dụng hoặc OS khi được phép.

~~~text
A. command word
        |
        v
  type / command -v / Get-Command / where
        |
        v
B. filesystem path
        |
        v
  symlink / script header / shim / ownership
        |
        v
C. process/runtime evidence
        |
        v
  sys.executable / process image / --version / logs
~~~

### 3.1. Không lẫn kết quả từng tầng

`where.exe python` có thể đưa danh sách **ứng viên file trên đường tìm kiếm Windows**, nhưng không tự chứng minh PowerShell chọn file đầu tiên đó khi đang có alias/function tên `python`.

### 3.2. “Actual” luôn gắn với một lời gọi cụ thể

Thông tin chính xác cần nêu: tại thời điểm T, trong shell/process S, working directory D, environment PATH P, lời gọi C được phân giải thành X. Nói “máy đang dùng Python 3.12” mà thiếu context có thể gây hiểu nhầm.

### 3.3. Quyết định trước có cần chạy binary hay không

Nếu nghi ngờ executable bị thay bằng file không tin cậy, **đừng chạy `--version` của nó ngay**. Bắt đầu bằng metadata chỉ đọc, nguồn cài đặt, quyền sở hữu, hash/chữ ký theo chính sách và đánh giá rủi ro. Chính `--version` cũng có thể thực thi mã.

## 4. PATH order: mục nào được tìm trước?

Trong một tình huống tìm kiếm executable ngoài theo PATH, nhiều shell thường xét directory entries **theo thứ tự**. Directory xuất hiện sớm có thể quyết định phiên bản.

~~~text
PATH=/home/user/tools:/usr/local/bin:/usr/bin

Ứng viên:
  /home/user/tools/mytool
  /usr/local/bin/mytool
  /usr/bin/mytool

Khi các ứng viên phù hợp điều kiện tìm kiếm:
  mục đứng trước thường thắng trong cơ chế PATH search.
~~~

Đây là ví dụ khái niệm. Kiểm tra file nào thật sự tồn tại/được phép execute, hash cache và quy tắc riêng của shell trước khi tuyên bố file được chọn.

### 4.1. Thêm vào trước khác thêm vào cuối

~~~bash
# Ví dụ Bash/POSIX; minh họa, không chạy trên máy người dùng:
# PATH="/opt/new/bin:$PATH"     # ưu tiên thư mục mới
# PATH="$PATH:/opt/new/bin"     # ưu tiên những thư mục cũ
~~~

Hai cách có thể tạo ra kết quả chọn executable khác nhau. Không sửa PATH chỉ để ép kết quả khi chưa biết lý do tool cần bản nào.

### 4.2. Entry trống có thể nguy hiểm

Trong một số cơ chế POSIX PATH search, thành phần rỗng (ví dụ `::` hoặc dấu `:` đầu/cuối) có thể biểu diễn **current working directory**. Điều đó tạo rủi ro nếu thư mục hiện tại được bên ngoài ghi. Không tạo empty entries một cách vô ý.

### 4.3. Relative directory entries thay đổi theo cwd

`PATH=./bin:/usr/bin` khiến ý nghĩa `./bin` phụ thuộc working directory. Với service/automation quan trọng, dùng trusted absolute directories thay vì relative entries hoặc dấu `.`.

### 4.4. PATH chỉ áp dụng trong lúc tra cứu cần PATH

Nếu script gọi `/opt/app/bin/tool` bằng absolute path, sự thay đổi thứ tự PATH không thay lựa chọn **tệp ở bước đó**. Tuy nhiên script/file đó có thể tiếp tục gọi các command khác qua PATH.

### 4.5. Tên trùng là bình thường, không tự là lỗi

Các package managers và version managers có thể cố ý cung cấp multiple versions. Điều quan trọng là **lời gọi nào muốn phiên bản nào**, và ứng viên được chọn có phù hợp với yêu cầu hay không.

## 5. Bash: dùng type để biết command thuộc loại nào

Trong Bash, `type` là điểm bắt đầu đáng tin hơn việc mặc định gọi `which` từ bên ngoài. Nó cho biết shell đang phân loại một tên thành alias, function, builtin, keyword hay file command.

### 5.1. Lệnh đầu tiên nên thử

~~~bash
# Chỉ đọc metadata trong chính Bash shell hiện tại.
type python3
type -a python3
~~~

- `type python3` mô tả shell hiểu command name như thế nào.
- `type -a python3` có thể liệt kê nhiều nghĩa/candidate, bao gồm alias, functions, builtins và files trên PATH.
- Kết quả phụ thuộc Bash, PATH và session; không nên dự đoán sẵn path.

### 5.2. Kết quả minh họa

~~~text
python3 is /home/student/venv/bin/python3
python3 is /usr/bin/python3
~~~

Đây là output **giả định**, không phải kết quả kiểm tra của máy hiện tại. Nếu một dòng báo `python3 is a function` hoặc `python3 is aliased to ...`, đó là bằng chứng cần điều tra trước khi xem danh sách file.

### 5.3. Khi là alias

~~~bash
# Chỉ đọc nếu alias python3 tồn tại trong session:
alias python3
~~~

Alias thuộc shell context, thường được định nghĩa trong profile/startup files. `which` chạy như external executable thường không biết aliases của shell cha.

### 5.4. Khi là function

~~~bash
# Chỉ đọc Bash function nếu đã có:
declare -f python3
~~~

Function có thể thêm flags, gọi version manager hoặc chạy một executable khác. Đọc code function có thể giải thích hành vi, nhưng một function vẫn có thể chọn nhánh khác tùy input/environment.

### 5.5. Khi là builtin

~~~bash
type cd
type export
type printf
~~~

`cd`, `export` là builtins phổ biến; `printf` có thể có cả builtin và external variant. Không suy một lệnh luôn được tìm trong PATH.

### 5.6. Lấy loại command

~~~bash
type -t python3
~~~

Kết quả có thể là `alias`, `keyword`, `function`, `builtin` hoặc `file`. `file` chỉ là loại, chưa đủ để nói symlink trỏ đâu hoặc file nào thực chạy.

### 5.7. Yêu cầu PATH file lookup

~~~bash
type -P python3
~~~

`type -P` yêu cầu Bash tìm file command qua PATH ngay khi tên còn có nghĩa khác. Nhưng nếu một path đã được hash, việc báo cáo path có thể còn chịu ảnh hưởng cached entry. Đối chiếu `type -a` và `hash` khi có nghi vấn.

## 6. Bash và POSIX: command -v, command -V, which

### 6.1. command -v thuộc shell

~~~sh
command -v python3
command -V python3
~~~

`command -v` tra cứu tên command theo cơ chế của shell gọi và có thể in path, tên builtin/function hoặc mô tả alias; **không bảo đảm luôn là absolute executable path**. `command -V` cho thông tin mô tả chi tiết hơn tùy shell.

### 6.2. which không thay type

~~~bash
# Nếu hệ có công cụ which:
which python3
~~~

Một external `which` chủ yếu tra PATH file entries, không biết Bash function/alias ở shell cha. Một số hệ lại cung cấp which như shell alias/function. Không coi kết quả which duy nhất là bằng chứng chắc chắn command sẽ chọn gì.

### 6.3. Kiểm tra một command có thể được shell tìm

~~~bash
if command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'Shell có thể phân giải tên python3'
else
    printf '%s\n' 'Không tìm thấy python3 ở context này' >&2
fi
~~~

Đây chỉ kiểm tra **resolution**, không bảo đảm chương trình đúng phiên bản hoặc đáng tin; `python3` có thể trỏ tới shim.

### 6.4. command -p không phải command -v

Trong POSIX command utility, `-p` chọn default search path cho một số standard utilities; nó không liệt kê đường dẫn của bất kỳ chương trình nào. Phân biệt chức năng này với `-v` và `-V`.

### 6.5. Tên có slash thường bỏ qua PATH

~~~bash
# Nếu file /usr/local/bin/tool tồn tại:
# /usr/local/bin/tool --help
# ./tool --help
~~~

Bash/POSIX shell thường không tìm một tên chứa slash trên các PATH entries. `./tool` không tìm thấy không đồng nghĩa `tool` trên PATH cũng không có.

### 6.6. Không cho input ngoài chọn arbitrary executable

Ngay cả khi `command -v "$userInput"` trả một command, điều đó không chứng minh ứng dụng nên cho người gửi request **chạy lệnh đó**. Map operation IDs sang trusted executables và xác thực quyền của caller.

## 7. Bash hash table: đường dẫn đã được ghi nhớ

Bash thường nhớ path của một số external commands để không tìm lại PATH ở mỗi lần gọi.

### 7.1. Xem cache hiện tại

~~~bash
# Chỉ đọc; hash -t có thể trả mã khác 0 nếu chưa có entry.
hash
hash -t python3
~~~

Không có entry **không có nghĩa tool chưa cài**; có thể Bash chưa từng hash tên đó hoặc cache đã bị làm mới.

### 7.2. Khi phát hiện path đã nhớ không còn phù hợp

So sánh `hash -t`, `type -a`, PATH hiện tại và file metadata. Có thể vấn đề là cache, hoặc function/alias/shim gọi phiên bản khác. Không đoán cache khi chưa có bằng chứng.

### 7.3. Clear cache chỉ khi đã ghi nhận đủ chứng cứ

~~~bash
# Minh họa thao tác thay đổi state của Bash session, không xóa file.
# hash -r
# type -a python3
~~~

`hash -r` làm Bash quên các path đã nhớ của phiên hiện tại. Nó **không gỡ phần mềm**, nhưng có thể làm lời gọi kế tiếp chọn file khác.

### 7.4. Gán lại PATH có thể xóa cache của Bash

Bash thường bỏ các hashed paths khi `PATH` được gán lại. Vì vậy một session đã thay PATH không nhất thiết giữ “stale hash”. Các shell khác có cache rules khác; kiểm tra bản shell đang chạy.

### 7.5. Một shell mới là một cache context mới

Tab/session/CI step khác có thể có hash table riêng. Nếu lỗi vẫn tái hiện trên mọi process mới, hãy điều tra launcher, PATH source, symlink hoặc version manager thay vì chỉ đổ lỗi cho cache.

### 7.6. Cached path và executable thực vẫn khác nhau

Một cached path có thể trỏ tới symlink đã đổi target hoặc wrapper quyết định runtime theo project. Xem cache chỉ giải quyết **tầng lookup**, không thay xác minh final process.

## 8. PATH thực tế khác PATH bạn nghĩ

Biến `PATH` mang tính **process-local**. Những gì bạn nhìn thấy trong terminal có thể khác service, cron, IDE, container, SSH và CI.

### 8.1. Đọc PATH của đúng Bash đang kiểm tra

~~~bash
# Đọc PATH. Tránh chia sẻ output nếu nó chứa đường dẫn nội bộ.
printf 'PATH=%s\n' "$PATH"
~~~

Nó chỉ phản ánh PATH của shell process này. Một ứng dụng đang chạy trước đó **không tự nhận PATH mới** do bạn export trong tab hiện tại.

### 8.2. Login, interactive và non-interactive khác nhau

Bash nạp startup files theo cách được khởi động: login/non-login, interactive/non-interactive và các điều kiện runtime. Không mặc định mọi lời gọi đọc tất cả các file `.bashrc`, `.bash_profile` hoặc `.profile`. Một startup file cũng có thể chỉ nạp khi có TTY.

### 8.3. Đừng suy interpreter của script là Bash

Một script có shebang `#!/bin/sh` có thể chạy bằng shell khác; những đặc tính Bash như arrays, `type -a`, `hash -t` có thể không tồn tại hoặc khác behavior. Shebang `#!/usr/bin/env bash` lại dùng một chương trình `env` để tìm Bash theo PATH của process đang gọi.

### 8.4. Environment của service và automation khác terminal

Cron, systemd, launchd, Windows Task Scheduler, container entrypoint và CI runner tạo process theo cơ chế riêng. Việc bạn thêm `/opt/tool/bin` vào PATH shell hiện tại không sửa PATH của service đã chạy.

### 8.5. Remote shell và local shell có thể dùng hai PATH

~~~bash
# Cú pháp minh họa; chỉ gọi server được phép:
# ssh approved-host 'command -v python3; printf "%s\n" "$PATH"'
~~~

Đây là việc tra cứu **trên remote host**, với shell do SSH server cấu hình. Kết quả không phải PATH laptop và không chứng minh môi trường của app/service khác trên remote node.

### 8.6. IDE và terminal tích hợp cũng là process con

IDE có thể được mở từ GUI launcher với PATH cũ, trong khi terminal standalone được mở sau khi config đổi. Khi lỗi chỉ xảy ra trong IDE, phải điều tra launcher parent/environment, không chỉ lặp lại lệnh từ một terminal khác.

## 9. Bảng câu lệnh chẩn đoán Bash/POSIX

| Câu hỏi | Lệnh gợi ý | Giới hạn |
| --- | --- | --- |
| Shell có biết command? | `command -v NAME` | Có thể trả builtin/function/alias |
| Shell giải thích tên ra sao? | `type NAME`, `command -V NAME` | Shell-specific output |
| Có các ứng viên nào? | `type -a NAME` (Bash) | Có thể lẫn alias/function/file |
| Thuộc loại command nào? | `type -t NAME` (Bash) | Chưa cho final executable |
| File candidate nằm ở đâu? | `type -P NAME` (Bash) | Cần kiểm tra hash và path |
| Có alias không? | `alias NAME` | Chỉ alias shell hiện tại |
| Có function không? | `declare -f NAME` (Bash) | Function có thể gọi tiếp child |
| PATH cache chứa gì? | `hash -t NAME` (Bash) | Có thể nonzero nếu chưa hash |
| PATH của process này? | `printf '%s\n' "$PATH"` | Không phản ánh process khác |
| Binary version? | `NAME --version` | **Có thực thi file**, cần tin cậy trước |
| Shell version? | `printf '%s\n' "$BASH_VERSION"` | Không là version của NAME |

### 9.1. Chuỗi quan sát gợi ý

~~~bash
type python3
type -a python3
command -v python3
hash -t python3 2>/dev/null || :
~~~

Dòng cuối chỉ tránh làm chuỗi kiểm tra hỏng khi hash entry chưa có; không có nghĩa xác minh executable đã thành công. Không gọi `python3` bằng các lệnh này.

### 9.2. Khi nào mới chạy --version?

Chỉ sau khi xác minh command/file có thể tin cậy. Flag `--version` vẫn thực thi code của chương trình; nếu một binary bị thay bằng file không tin cậy, chạy flag “chỉ đọc” vẫn có thể nguy hiểm.

## 10. Symlink, wrapper và shim: đường dẫn tìm thấy chưa là điểm cuối

Một `type -a` hoặc `Get-Command` có thể chỉ tới file launcher, script shim hay symbolic link. Để hiểu actual program, phải đi thêm một bước.

### 10.1. Symlink trên Linux/POSIX

~~~text
/usr/local/bin/python3 -> /opt/python/current/bin/python3
/opt/python/current/bin/python3 -> /opt/python/3.12.4/bin/python3
~~~

Đây là chuỗi minh họa. Một symlink có thể nhiều tầng, relative target hoặc bị thay theo quá trình update package/version manager.

### 10.2. Chỉ đọc thông tin link

~~~bash
# Chỉ khi đã có đúng path/file cần kiểm tra:
# ls -l -- /usr/local/bin/python3
# readlink -- /usr/local/bin/python3
~~~

`readlink` có biến thể khác nhau giữa GNU, BSD và macOS; flag `-f` để canonicalize không portable cho mọi hệ. Nếu dùng `realpath`, cần xác minh tool có tồn tại và semantics của nó.

### 10.3. Chỉ nhìn realpath chưa biết executable thực chạy

Một script chứa `#!/usr/bin/env python3` dùng `env` để tìm interpreter; wrapper có thể chạy Node hoặc Java runtime. Một file `python` có thể là shell script chọn interpreter theo project. Dùng cả file identity và **nội dung wrapper/source đã được cấp phép xem** khi cần; không thực thi file không tin cậy.

### 10.4. File type giúp phân biệt binary và script

~~~bash
# Nếu file có thật và có quyền đọc metadata:
# file -- /path/to/candidate
# stat -- /path/to/candidate
~~~

Cú pháp `file`/`stat` khác GNU/BSD/Windows; đừng dùng nguyên flags ở tất cả OS. Các lệnh báo metadata/type, không xác nhận chương trình không có hành vi độc hại.

### 10.5. Shebang lại có thể tạo một lần lookup nữa

~~~text
#!/usr/bin/env python3
~~~

Khi một script được gọi theo cơ chế Unix shebang, `env` có thể tìm `python3` trong PATH của process được tạo. Vậy **script path** và **interpreter path** là hai đối tượng khác nhau, cần ghi chứng cứ cho cả hai.

### 10.6. Script có thể gọi những lệnh khác qua PATH

Một script wrapper đáng tin có thể viết `exec python3 "$@"` và phụ thuộc PATH lúc nó chạy. Nếu PATH bị shadow, wrapper có thể gọi sai binary dù bản thân wrapper có absolute path.

### 10.7. Version-manager shim có thể chọn theo thư mục

Các công cụ như pyenv, asdf, rbenv, nvm, conda hoặc các launcher tương tự có thể quyết định executable/runtime theo workspace, config hoặc biến môi trường. Cùng một shim path nhưng `cd` sang repo khác có thể dẫn tới version khác. Hãy kiểm tra **effective interpreter** chứ không chỉ shim.

## 11. Quyền, provenance và executable giả mạo

Một ứng viên file có thể tồn tại nhưng không đáng tin hoặc không thể chạy.

### 11.1. OS permission là điều kiện riêng

Trên Unix, execute permission, mount options, interpreter availability và OS security policies có thể làm lời gọi thất bại. File trong PATH không đồng nghĩa có quyền thực thi; file symlink có thể trỏ tới target không đọc/execute được.

### 11.2. PATH hijacking là gì?

Nếu một thư mục có thể bị bên không tin cậy ghi nhưng đứng **trước** thư mục chứa trusted tool trên PATH, một file có cùng tên được đặt vào đó có thể được shell tìm thấy trước. Rủi ro phụ thuộc shell search rules, quyền, filename và context người thực thi.

### 11.3. Chẩn đoán thứ tự và quyền, không tự chạy file nghi vấn

~~~text
PATH=/home/shared/bin:/usr/bin
Candidate "backup-tool": /home/shared/bin/backup-tool
Expected trusted path: /usr/bin/backup-tool
~~~

Ví dụ giả định này yêu cầu kiểm tra ownership/ACL/source của file đầu tiên, chứ **không chạy ngay** để hỏi version.

### 11.4. Trusted absolute path giúp giảm sự mơ hồ

Với automation nhạy cảm, có thể dùng path absolute đã được deploy/kiểm tra provenance và permission, hoặc operation-to-binary allowlist. Tuy nhiên symlink ở path đó, package updates, executable load dependencies và file replacement vẫn có thể ảnh hưởng tính toàn vẹn.

### 11.5. Quyền root/Administrator làm tăng tác động

Một service có đặc quyền cao dùng PATH chứa directory writable bởi bên ít tin cậy là một cấu hình rủi ro. Không sửa bằng cách cấp write/execute permissions rộng hơn; xét giảm quyền, cố định executable và kiểm soát thư mục PATH.

### 11.6. Kiểm chứng file identity theo policy

Một ứng dụng có yêu cầu supply-chain có thể xác minh package origin, chữ ký số, digest, ownership và expected release. **Digest không tự giải quyết** race file bị thay sau lúc kiểm tra; dùng cơ chế deployment và filesystem permissions đảm bảo file thực thi không bị thay ngoài ý muốn.

### 11.7. DLL/shared-library lookup là một lớp khác

Tìm executable qua PATH không cùng nghĩa với tìm shared libraries/DLLs mà executable nạp sau đó. Chương trình đúng file nhưng vẫn có thể dùng sai library/runtime vì `LD_LIBRARY_PATH`, `DYLD_*`, DLL search order, RPATH hoặc policy OS tương ứng. Điều tra như một lớp dependency riêng khi cần.

## 12. PowerShell: Get-Command tìm được gì?

Trong PowerShell, `Get-Command` là công cụ chính để xem cách PowerShell nhận diện command, bao gồm alias, function, cmdlet, script và external application. Nó không tương đương hoàn toàn `which` ở Unix hoặc `where.exe` ở Windows.

### 12.1. Kiểm tra tên command

~~~powershell
# Chỉ đọc command discovery trong PowerShell hiện tại.
Get-Command python
Get-Command python -All
~~~

- `Get-Command python` cho kết quả theo command-discovery rules của PowerShell.
- `Get-Command python -All` giúp liệt kê **nhiều matching commands**, có thể gồm alias/function/application.
- Không mặc định kết quả đầu tiên của `-All` là “executable mà CMD sẽ chạy” hoặc “file process app đã chạy từ trước”.

### 12.2. Xem thuộc tính hữu ích

~~~powershell
Get-Command python -All |
    Select-Object Name, CommandType, Source, Path, Definition
~~~

Thuộc tính `Path` thường có ý nghĩa với external application/script command info, không phải mọi alias/function/cmdlet. `Definition` của alias hoặc function có thể là tên target/script body; `Source` có semantics riêng theo CommandType, nên **không lấy một thuộc tính làm absolute executable path trong mọi trường hợp**.

### 12.3. Chỉ liệt kê external applications

~~~powershell
Get-Command python -All -CommandType Application |
    Select-Object Name, Path, Source
~~~

Lệnh này hữu ích để xem các **ứng viên executable** PowerShell phát hiện, nhưng không chứng minh lời gọi `python` không bị alias/function che. Hãy xem `Get-Command python -All` trước.

### 12.4. Alias/function/cmdlet được phân biệt

~~~powershell
Get-Command Get-ChildItem
Get-Command dir
Get-Command where
~~~

Trên nhiều PowerShell sessions, `dir` là alias tới `Get-ChildItem`; `where` thường là alias tới `Where-Object`, **không phải tiện ích Windows `where.exe`**. Vì vậy muốn dùng Windows locator, viết rõ `where.exe`.

### 12.5. Function định nghĩa cùng tên chương trình

Nếu có function `python` do profile/module tạo, PowerShell có thể chọn function thay cho executable khi gọi tên trần. `Get-Command -All` giúp nhìn ra cạnh tranh tên; function có thể gọi tool thật hoặc phiên bản khác.

### 12.6. Module auto-loading và command discovery

PowerShell có module command discovery/auto-loading, nên gọi một command có thể khiến module được nạp theo cấu hình, không chỉ kiểm tra PATH. Bởi vậy một danh sách file từ `where.exe` không mô tả toàn bộ cách PowerShell chọn command.

## 13. PowerShell: PATH là environment của process nào?

### 13.1. Xem giá trị PATH trong process PowerShell

~~~powershell
# Có thể lộ đường dẫn nội bộ: chỉ đọc ở môi trường được phép.
$env:PATH
~~~

`$env:PATH` là environment process hiện tại. Không tự phản ánh toàn bộ Machine/User PATH registry values hoặc PATH của process đã chạy trước đây.

### 13.2. Tách PATH entries trên Windows

~~~powershell
$env:PATH -split [Regex]::Escape([IO.Path]::PathSeparator)
~~~

`[IO.Path]::PathSeparator` là ký tự phân cách PATH theo nền tảng .NET hiện tại (thường `;` trên Windows và `:` trên Unix-like). Dùng cách phù hợp OS; không áp dấu chấm phẩy khi PowerShell đang chạy trên Linux.

### 13.3. Process/User/Machine scopes

Trên Windows, environment của process thường được tạo từ các nguồn user/machine/launcher khi process bắt đầu. Có thể quan sát:

~~~powershell
[Environment]::GetEnvironmentVariable('Path', 'Process')
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
~~~

Các giá trị không nhất thiết giống nhau; process có thể được tạo trước khi Machine/User PATH thay đổi. Trên Unix-like .NET, User/Machine environment scopes có quy tắc/khả năng khác; đừng suy đây là API hợp nhất mọi môi trường Linux.

### 13.4. Profile PowerShell cũng tùy host và scope

Một profile cho Windows PowerShell 5.1 có thể khác profile PowerShell 7 hoặc VS Code integrated terminal. Một script chạy trong scheduled task/service không tự đọc profile tương tác. Hãy xác định shell executable và `$PROFILE` của **phiên đang xét**, không suy tất cả môi trường dùng chung.

### 13.5. PATH sửa trong một PowerShell không sửa process khác

~~~powershell
# Ví dụ, không thực thi:
# $env:PATH = 'C:\ApprovedTools;' + $env:PATH
~~~

Đây là thay đổi trong **process PowerShell hiện tại** và có thể được child tạo sau kế thừa. Nó không sửa environment của service đang chạy hoặc một terminal đã mở trước đó.

### 13.6. Lệnh không tìm thấy có thể do alias, module, executable path hoặc quyền

Thay vì “thêm thư mục cài đặt vào PATH” theo phản xạ, kiểm tra `Get-Command`, host architecture, alias/function, phiên bản PowerShell, parent launcher và permissions trước.

## 14. PowerShell: xác minh đúng executable mà ứng dụng native nhận

### 14.1. Khi có path rõ, dùng call operator

~~~powershell
# Chỉ minh họa; không chạy file không tin cậy:
# $exe = 'C:\Program Files\Approved\tool.exe'
# & $exe --version
~~~

`&` cho phép gọi executable path có spaces và truyền argument rõ. Nếu chỉ đọc metadata thì dùng `Get-Item -LiteralPath` thay vì chạy.

### 14.2. Gọi một file khác với gọi tên trần

~~~powershell
# Hai câu lệnh có thể chọn khác nhau khi PATH/alias/function khác:
# python --version
# & 'C:\Python\python.exe' --version
~~~

Lời gọi có path rõ bỏ qua bước chọn tên `python` từ các candidates. Tuy nhiên file đó có thể là launcher hoặc nạp DLLs/runtime khác.

### 14.3. Nhìn file metadata trước khi chạy

~~~powershell
# Chỉ dùng khi path đã được xác minh và người dùng có quyền đọc:
# Get-Item -LiteralPath 'C:\Approved\tool.exe' |
#     Select-Object FullName, Length, LastWriteTime, Attributes
~~~

`LastWriteTime` không phải chữ ký bảo mật; ACLs/owner và package provenance mới cung cấp thêm chứng cứ về độ tin cậy. Windows có code-signing/Authenticode với các điều kiện validation chính sách cần xét riêng.

### 14.4. Get-Command khác process đang chạy

PowerShell có thể hiện file mới sau khi PATH đổi, trong khi process service cũ vẫn còn image đã khởi chạy trước đó. `Get-Command` nói về **khả năng resolution hiện tại**, không trực tiếp đo process binary đang chạy.

### 14.5. PATH không quyết định mọi ứng dụng GUI

Windows có những cơ chế khởi chạy như file associations, App Paths registry, Start Menu shortcuts, MSIX/App Execution Aliases hoặc application-specific launchers. Những cơ chế đó không đồng nghĩa tìm file bằng `Get-Command -CommandType Application` hay `where.exe`.

### 14.6. Native exit status là bằng chứng bổ sung

Khi đã được phép chạy chương trình tin cậy, chụp `$LASTEXITCODE` ngay sau native command, đối chiếu version output và program-specific runtime identity. Không coi command type/path là bằng chứng đủ nếu app có nhiều internal modes.

## 15. PowerShell trên Linux/macOS khác Windows PowerShell

PowerShell 7 là cross-platform; logic command discovery được PowerShell thực hiện, nhưng executable suffix, case sensitivity, PATH syntax và OS process APIs khác nền tảng.

### 15.1. Không mặc định có where.exe

~~~powershell
# Có thể dùng trên Windows:
# where.exe python

# Portable hơn về phía PowerShell command discovery:
Get-Command python -All
~~~

`where.exe` là tiện ích Windows, thường không tồn tại trên Linux/macOS. Chọn công cụ đúng nền tảng.

### 15.2. Cách tách PATH theo nền tảng

~~~powershell
[IO.Path]::PathSeparator
$env:PATH -split [Regex]::Escape([IO.Path]::PathSeparator)
~~~

Trên Windows thường là `;`, Unix-like `:`. Vẫn cần xét current process PATH có thể chứa entries rỗng hoặc relative path.

### 15.3. Script thực thi trên Linux cần đúng shebang/quyền

Một `.ps1` được chạy qua `pwsh -File` khác việc OS thực thi script trực tiếp. Xem shebang/execute bit và executable path của `pwsh` khi lời gọi dùng Unix process launcher.

### 15.4. Kiểm tra version shell trước khi suy behavior

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
~~~

Khác phiên bản có thể ảnh hưởng native argument passing, command discovery, profile paths và startup behavior. Không suy một PowerShell 5.1 Windows script sẽ chạy y hệt PowerShell 7 trên Linux.

### 15.5. Name collision không chỉ xảy ra ở PATH

Aliases/functions/modules của PowerShell có thể che names của native programs cả trên Unix-like OS. Vì vậy `Get-Command -All` vẫn quan trọng dù hệ không có PATHEXT.

## 16. Windows CMD: where.exe tìm file candidates nào?

Trong CMD, `where.exe` tìm các file khớp tên/pattern từ current directory và PATH theo quy tắc tiện ích. Nó rất hữu ích nhưng **không chứng minh chắc chắn mọi launcher/shell sẽ chạy file đó**.

### 16.1. Các lệnh quan sát

~~~bat
@echo off
where.exe python
where.exe node
where.exe git
~~~

Nếu tên chưa được cài hoặc không nằm trong vùng tìm kiếm, tiện ích có thể trả nonzero. Đây là các lệnh ví dụ; không tự cho rằng chương trình có sẵn.

### 16.2. Phân biệt CMD where và PowerShell where

- Trong CMD, `where` thường là tên của `where.exe`.
- Trong PowerShell, `where` thường là alias tới `Where-Object`.
- Khi muốn gọi locator trên Windows từ PowerShell, viết rõ `where.exe`.

### 16.3. Nhiều ứng viên khác nhau

~~~text
C:\Users\sample\Apps\Python312\python.exe
C:\Users\sample\AppData\Local\Microsoft\WindowsApps\python.exe
~~~

Đây là **output giả định**. File `python.exe` tại WindowsApps có thể là app execution alias/launcher, không phải interpreter cuối cùng. `where.exe` cũng không kể ra PowerShell functions/aliases.

### 16.4. Current directory có vai trò

CMD và một số cơ chế Windows command lookup có thể xét current directory, không giống giả định đơn giản “chỉ dò PATH” trên nhiều shell Unix. File trùng tên trong working directory có thể là một candidate và là rủi ro nếu directory không đáng tin.

### 16.5. CMD internal commands không phải files

`dir`, `cd`, `echo` và `set` thường là internal commands của CMD. `where.exe dir` không phải công cụ xác định builtin nào sẽ chạy, bởi where chỉ tra files.

### 16.6. where.exe không phải kiểm chứng nguồn gốc

Đường dẫn do where báo không tự có nghĩa file được ký số, đúng publisher, đúng kiến trúc hoặc không bị chỉnh sửa. Kiểm tra ownership/ACL, source package/signature/digest theo policy trước khi chạy file đáng ngờ.

## 17. Windows PATHEXT và executable suffix

Trên Windows/CMD, `PATHEXT` thường liệt kê những extension được xét khi gọi command không ghi đuôi, ví dụ `.COM`, `.EXE`, `.BAT` và `.CMD` theo cấu hình.

### 17.1. Xem PATH và PATHEXT trong CMD

~~~bat
@echo off
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
~~~

Output có thể chứa đường dẫn nội bộ. Đây là environment của **process CMD hiện tại**, không phản ánh service process khác.

### 17.2. Xem trên PowerShell Windows

~~~powershell
$env:PATH
$env:PATHEXT
~~~

Trên Linux/macOS với PowerShell 7, `PATHEXT` có thể không tồn tại hoặc không có vai trò Windows; đừng mặc định cùng semantics.

### 17.3. Cùng tên, nhiều phần mở rộng

~~~text
C:\Tools\report.exe
C:\Tools\report.cmd
C:\Tools\report.bat
~~~

Lời gọi `report` có thể chọn khác nhau tùy PATHEXT, directory order, shell và API. Với script automation cần file cụ thể, cân nhắc **absolute path kèm extension** đã được xác minh.

### 17.4. Batch file không giống native executable

`report.cmd` là script do CMD xử lý. File được tìm thấy có thể chỉ là wrapper gọi `report.exe`, Java, Python hoặc tool khác. Cần xem logic wrapper/process thực khi chẩn đoán sai version.

### 17.5. PATHEXT không được mọi API Windows dùng giống nhau

`where.exe`, CMD, PowerShell, `CreateProcess`, ShellExecute và application launcher có search rules khác nhau. Không suy một kết quả của where biểu diễn đường chọn của **mọi** launcher.

### 17.6. Đừng sửa PATHEXT để che lỗi

Nếu script cần `tool.exe` nhưng lookup hiện ra `tool.cmd`, hãy xác minh thiết kế/dependency thay vì tùy ý đưa `.CMD` lên đầu PATHEXT. Đây là thay đổi có thể ảnh hưởng nhiều lệnh khác.

## 18. CMD session, PATH, cwd và exit status

### 18.1. Chụp context của CMD hiện tại

~~~bat
@echo off
cd
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
where.exe python
~~~

`cd` báo working directory hiện tại. `where.exe` cho file candidates trong context này, không phải executable đang chạy ở một Windows Service khác.

### 18.2. SET thay environment của CMD process

~~~bat
rem Chỉ minh họa; KHÔNG sửa PATH trên hệ thống:
rem set "PATH=C:\Approved\Tools;%PATH%"
~~~

Child processes được tạo sau có thể kế thừa giá trị mới; service/task đã chạy không tự được cập nhật. `setx` và GUI environment settings có cơ chế persistent scope khác; không dùng như một lệnh chẩn đoán đầu tiên.

### 18.3. Percent expansion và delayed expansion

CMD mở rộng `%PATH%` theo thời điểm parse. Trong block `(...)`, expansion có thể diễn ra trước khi lệnh `set` bên trong thực sự thay biến; `!PATH!` khi bật delayed expansion có timing khác. Đừng tạo script sửa PATH dựa trên hiểu nhầm expansion.

### 18.4. ERRORLEVEL không phải một bảng lỗi duy nhất

CMD lưu trạng thái command; `if errorlevel N` là so sánh **>= N**, không phải bằng N. Không dùng một mã chung để khẳng định “program not found” khi còn có thể là permission denied, shell parsing hoặc lỗi tự trả của executable.

### 18.5. App Execution Aliases

Một `python.exe` trong thư mục WindowsApps có thể là alias/launcher liên quan đến Microsoft Store chứ chưa phải Python interpreter muốn dùng. Khi phát hiện, xác minh cấu hình Windows App Execution Aliases và thư mục interpreter thật theo chính sách.

### 18.6. File associations, App Paths và GUI launching

Windows Shell/Explorer/Run dialog có thể khởi chạy app thông qua App Paths registry, shortcuts hoặc file associations. Việc GUI mở được ứng dụng không chứng minh CMD/PowerShell tìm được tên đó theo PATH search.

### 18.7. Khác kết quả giữa CMD và PowerShell là tín hiệu quan trọng

Nếu CMD `where.exe python` trả file A, còn PowerShell `Get-Command python -All` có alias/function/file B, **đừng sửa PATH ngay**. Ghi rõ shell/process/version, các ứng viên, precedence và launcher trước khi kết luận.

## 19. Python: tìm đúng interpreter, không chỉ đúng tên python

Một trong những lỗi phổ biến nhất là cài package vào Python A nhưng chạy chương trình bằng Python B. `python`, `python3`, `py`, `pip` và `pip3` có thể trỏ tới **các launcher/interpreters khác nhau**.

### 19.1. Truy vấn shell trước, interpreter sau

Trên Bash:

~~~bash
type -a python python3 pip pip3
command -v python3
~~~

Trên PowerShell:

~~~powershell
Get-Command python, python3, pip -All |
    Select-Object Name, CommandType, Path, Source
~~~

Cả hai nhóm câu lệnh chỉ làm command discovery; chúng không tự mở Python interpreter.

### 19.2. Interpreter thật tự báo qua sys.executable

Khi file đã được xác minh là đáng tin và bạn **được phép chạy Python**, có thể hỏi:

~~~bash
python3 -c 'import sys; print(sys.executable)'
~~~

Ví dụ output giả định:

~~~text
/home/student/.venvs/report/bin/python3
~~~

`sys.executable` là đường dẫn executable của Python interpreter theo thông tin runtime; nó là bằng chứng tốt về **interpreter được tiến trình đó dùng**, nhưng không tự xác minh signature hoặc phân biệt mọi launcher/symlink target.

### 19.3. sys.prefix và sys.base_prefix cho virtual environment

~~~bash
python3 -c 'import sys; print("exe:", sys.executable); print("prefix:", sys.prefix); print("base:", sys.base_prefix)'
~~~

Với `venv` tiêu chuẩn, `sys.prefix != sys.base_prefix` thường cho biết interpreter đang chạy trong virtual environment. Những hệ environment khác như conda hoặc custom runtimes có thể có semantics riêng; không coi đây là detector mọi loại môi trường Python.

### 19.4. python -m pip gắn pip với đúng interpreter

~~~bash
# Chỉ chạy khi Python/interpreter đã được xác minh:
# python3 -m pip --version
~~~

Dùng `python3 -m pip` để gọi pip module của **đúng interpreter được chọn bởi python3**. Lệnh `pip --version` có thể đến từ một executable/shim khác nằm sớm trong PATH.

### 19.5. Cài đặt package cũng cần chọn interpreter đúng

~~~bash
# Minh họa, KHÔNG yêu cầu cài package trong bài:
# /path/to/approved/venv/bin/python -m pip install package-name
~~~

Nếu muốn sửa một project venv, dùng path interpreter của venv đó, requirements/lockfile và policy dependency. Không dùng `sudo pip install` hoặc thay Python hệ thống như một bước chẩn đoán tự động.

### 19.6. Virtual environment activation không đổi mọi process

`source .venv/bin/activate` thường thay PATH và một số biến trong shell hiện tại; process đã chạy hoặc terminal khác không tự nhận. Trên Windows, cách activate khác theo CMD/PowerShell. Không cần activate để chạy **đúng interpreter path** nếu bạn biết nó.

### 19.7. Python launcher trên Windows

Trên một số máy Windows có classic Python launcher, `py -0p` có thể liệt kê các Python installations được launcher nhận biết. Nhưng không phải mọi máy/phiên bản launcher có cùng syntax, và cơ chế Python install manager mới có thể khác. Chỉ dùng sau khi đã xác minh `py` là công cụ nào.

### 19.8. pip --version và import location là hai bằng chứng

`python -m pip --version` thường thể hiện pip package path/interpreter; riêng module thực tế có thể được import từ paths do `sys.path`, `PYTHONPATH`, project working dir hoặc packages ảnh hưởng. Khi bị `ModuleNotFoundError` hoặc import sai phiên bản, kiểm tra cả interpreter và **module search path**.

## 20. Node.js, npm và CLI shims

Trong hệ Node.js, tên `node`, `npm` và các CLI như `eslint` hay `tsc` có thể được tìm từ PATH khác nhau, qua shims của version manager hoặc `node_modules/.bin`.

### 20.1. Trước tiên xác định command lookup

~~~bash
# Bash: chỉ kiểm tra nơi tìm ứng viên
type -a node npm
~~~

~~~powershell
# PowerShell: xem mọi command candidate
Get-Command node, npm -All |
    Select-Object Name, CommandType, Path, Source
~~~

Một lệnh tên `npm` có thể là shell/batch shim gọi Node.js, không nhất thiết là native binary.

### 20.2. Node runtime có thể tự báo executable path

~~~bash
# Chỉ chạy khi node executable được tin cậy:
# node -p 'process.execPath'
~~~

`process.execPath` là thông tin runtime về Node executable của process; kết hợp với `process.version` để biết phiên bản khi cần. Điều này hữu ích nếu PATH trỏ tới version-manager shim.

### 20.3. node_modules/.bin là một lớp tra cứu riêng

Npm scripts thường bổ sung những directory như `node_modules/.bin` vào PATH trong lúc chạy, nên `eslint` gọi qua npm script có thể là **local dependency binary**, còn `eslint` trong terminal ngoài repo là global tool khác.

### 20.4. Version managers thay đổi sự lựa chọn theo shell/project

nvm, fnm, volta, asdf và các công cụ khác có thể thay PATH, dùng shims hoặc chọn Node theo project. Để tái hiện lỗi, ghi tool manager/version, current directory, config của repo và interpreter thực sự được gọi.

### 20.5. Không dùng npx như lệnh quan sát vô hại

Một số cách dùng `npx`/package executors có thể tải/cài/chạy package nếu thiếu local binary, tùy tool/version/options. Với môi trường nhạy cảm, **không chạy tùy ý `npx TOOL --version`** chỉ để kiểm tra đã có tool hay chưa. Dùng command lookup và local package metadata đã được phép xem.

### 20.6. CLI shim có thể chọn executable khác theo nền tảng

Trên Windows, npm thường tạo `.cmd`/`.ps1` shims; PowerShell, CMD và Bash trong WSL có thể gọi khác nhau. Một npm global install không đảm bảo CI/Linux container có cùng shim.

## 21. Java, Go, Rust và các công cụ có launcher

### 21.1. Java launcher và runtime

Tên `java` trên PATH có thể trỏ vào JDK/JRE directory, symlink hoặc wrapper. Các lệnh `java -version`, `java -XshowSettings:properties -version` nếu được phép chạy có thể cung cấp runtime information, nhưng output cần được hiểu theo phiên bản/OS; đừng dùng chúng trên file không tin cậy.

### 21.2. JAVA_HOME không tự chứng minh command resolution

`JAVA_HOME` có thể được đặt là một JDK, trong khi `java` trên PATH trỏ tới bản khác. Build tool như Maven/Gradle/IDE có thể dùng Java theo launcher/settings riêng. Kiểm tra `JAVA_HOME`, `Get-Command java`/`type -a java` và runtime mà **build process thực** đã dùng.

### 21.3. Go/Rust toolchains có executable và wrappers riêng

`go`, `cargo`, `rustc` có thể nằm trong home toolchain directories hoặc shims, trong khi compiled application là file khác được tạo tại build output. PATH chọn toolchain không tự chứng minh app binary deploy được build bằng toolchain đó; cần build metadata/reproducibility khi bài toán yêu cầu.

### 21.4. Java command khác Java application image

`java -jar service.jar` khởi chạy một JVM; file được PATH chọn là `java`, còn application logic trong JAR. Một chẩn đoán “service dùng Java nào?” cần biết process JVM path và JVM properties, không chỉ thư mục của JAR.

### 21.5. Shell scripts khởi động build tools thường có thể pin runtime

Một wrapper `./gradlew` hoặc `./mvnw` không dùng PATH để tìm script file đó, nhưng có thể tìm Java/toolchain theo environment hoặc file config bên trong. Vì vậy “script wrapper có đúng path” chưa đủ để giải thích runtime.

### 21.6. Package-manager aliases và desktop launchers không luôn là PATH files

Một số hệ có symlinks qua package alternatives; Windows có file associations, App Execution Aliases và MSIX shims; macOS có app bundles. Với GUI application, đường chạy từ Finder/Explorer có thể khác CLI resolution; cần kiểm tra launcher chain.

## 22. Xác minh process đang chạy thay vì chỉ tra cứu command hiện tại

Nếu sự cố ở một **process đã khởi động**, kiểm tra PATH trong terminal bây giờ chỉ là bằng chứng gián tiếp. Cần phân biệt lookup dự kiến với executable image của process thật.

### 22.1. Linux: /proc có thể giúp quan sát process path

~~~bash
# Mẫu chỉ đọc, thay PID bằng process được phép xem:
# ls -l /proc/PID/exe
# readlink /proc/PID/exe
~~~

Trên Linux, `/proc/PID/exe` thường là symlink đặc biệt trỏ tới executable image của process. Quyền xem phụ thuộc OS/security settings, PID namespace và procfs mount. Nếu PID thuộc Python script, đường dẫn này thường là **Python interpreter**, không phải tên file `.py`.

### 22.2. Linux ps có giới hạn chứng cứ

~~~bash
# Mẫu chỉ đọc:
# ps -p PID -o pid,ppid,comm,args
~~~

`args` có thể bị process thay đổi hoặc không đủ để khẳng định file identity; `comm` có độ dài/semantics riêng. PID có thể được tái sử dụng. Dùng start time/container identity hoặc procfs khi cần phân biệt process.

### 22.3. Windows: Get-Process có thể cho Path

~~~powershell
# Chỉ truy vấn process được phép xem:
# Get-Process -Id 1234 | Select-Object Id, ProcessName, Path, StartTime
~~~

`Path`/`StartTime` có thể rỗng hoặc bị từ chối tùy quyền, 32/64-bit context và process protection. Không coi giá trị trống là bằng chứng process không có executable.

### 22.4. Interpreter image khác script/module

Nếu process được chạy bằng `python app.py`, OS process executable thường là Python binary. Script path cần lấy qua arguments/app diagnostics, không suy từ `/proc/PID/exe`. Tương tự `java -jar` trỏ JVM binary, app code nằm trong JAR.

### 22.5. Container PID namespace và host PID có thể khác

Một app là PID 1 trong container nhưng có host PID khác; nếu thực thi lệnh từ host, phải map đúng process/container. `docker exec env` hoặc `kubectl exec env` tạo process mới, **không đo environment runtime của application process cũ**.

### 22.6. Process metadata có thể nhạy cảm

Arguments/environment đôi khi chứa token hoặc endpoint nội bộ. Không dump toàn bộ `/proc/PID/environ` hoặc full process command line vào report công khai. Chỉ lấy fields cần thiết, redact theo policy và giữ quyền truy cập tối thiểu.

## 23. SSH, container, Kubernetes và CI: PATH thuộc context nào?

Lỗi PATH thường thực chất là lỗi **nhầm nơi thực thi**. Local terminal, SSH remote shell, container shell, Pod app process và CI runner có thể có PATH, cwd và users khác nhau.

### 23.1. SSH remote command không dùng PATH của laptop

~~~text
Local laptop (Bash)
     |
     +-- ssh approved-node 'command -v python3'
                |
                v
       Remote shell / account / PATH
~~~

Nếu remote output báo `/usr/bin/python3`, đó là kết quả ở **remote shell**. Một ứng dụng chạy trong container trên node đó vẫn có thể nhận interpreter khác hoặc không có Python.

### 23.2. Docker CLI context quan trọng

~~~bash
# Chỉ xem metadata khi có quyền:
# docker context show
# docker ps
~~~

Docker CLI có thể trỏ tới local daemon, remote daemon hoặc Docker Desktop backend. Xác định đúng context/daemon/container trước khi kết luận container đang dùng image hoặc file nào.

### 23.3. Docker exec tạo process mới trong container

~~~bash
# Chỉ minh họa; yêu cầu container có /bin/sh và đã được phép exec:
# docker exec APPROVED_CONTAINER /bin/sh -c 'command -v python3; printf "%s\n" "$PATH"'
~~~

Lệnh này đọc PATH của **shell exec mới**, không nhất thiết bằng PATH hoặc cwd của app process đã chạy trước đó. Container minimal/distroless có thể không có `/bin/sh`; thiếu shell không đồng nghĩa app lỗi.

### 23.4. Kubectl exec cần chọn đúng Pod và container

~~~bash
# Mẫu cú pháp, không chạy khi thiếu quyền:
# kubectl exec -n training POD -c app -- /bin/sh -c 'command -v python3'
~~~

Cần biết cluster context, Kubernetes namespace, Pod và container. Một Pod có sidecar; `kubectl exec` vào sidecar có thể cho PATH hoàn toàn khác app. `--` ngăn cách kubectl flags với command chạy bên trong.

### 23.5. Kubernetes config ở app không đồng nghĩa shell

App có thể nhận biến env qua Pod spec rồi thay nó trong entrypoint, nạp config file hoặc dùng CLI flags. `kubectl exec env` là environment của process exec mới, không tự chứng minh app đang dùng executable nào.

### 23.6. CI runner có PATH riêng từng step/job

Một CI runner có thể cài một tool qua setup action, dùng virtual environment hoặc đưa local package bin vào PATH **chỉ cho những step nhất định**. Khi khác local, ghi toolchain image/version, shell dùng cho từng step, cwd và output command discovery trong đúng step bị lỗi.

### 23.7. Container image path khác host path

Host có `/usr/local/bin/python3` không nghĩa image có file này. Một container image có thể chỉ chứa ứng dụng biên dịch và không có Python/Bash/which. PATH của host không tự được mount hoặc export vào container.

### 23.8. WSL và Windows khác nhau

Windows PowerShell `Get-Command python` và Bash trong WSL `type -a python3` tra cứu ở hai OS/process contexts khác. Windows-style path `C:\Python` không tự trở thành Linux `/usr/bin`, dù interoperability có thể hỗ trợ một số paths theo cấu hình.

## 24. Từ lỗi chung đến nguyên nhân: ma trận triệu chứng

| Triệu chứng | Các khả năng chính | Kiểm chứng phù hợp |
| --- | --- | --- |
| `command not found` | PATH không chứa directory; sai shell; tên sai | `type -a`, `command -v`, PATH process |
| `Permission denied` | File/mount/ACL thiếu quyền; interpreter | File identity, OS access, mount flags |
| `Exec format error` | Sai kiến trúc/format, shebang | File type, platform/ABI |
| Bash chạy version cũ | PATH precedence, alias/function, cache, shim | `type -a`, `hash -t`, real path |
| PowerShell dùng cmdlet thay exe | Alias/function/cmdlet collision | `Get-Command -All` |
| CMD thấy exe, PowerShell không | Process PATH khác, alias/module, PATHEXT | Cả `where.exe` và `Get-Command` |
| `which` và `type` khác nhau | Shell function/alias/builtin | `type -a`, `command -V` |
| `pip` cài package sai Python | pip wrapper thuộc env khác | `python -m pip`, `sys.executable` |
| Python version đổi khi cd | Version-manager shim/project config | cwd, manager, `sys.executable` |
| npm script khác terminal | node_modules/.bin PATH injection | Script environment, command path |
| `java` trên PATH không cùng JAVA_HOME | Launcher precedence, tool-specific Java | PATH vs build process runtime |
| Windows Python bật Store | App Execution Alias stub | `Get-Command -All`, WindowsApps path |
| Tool chỉ lỗi trong IDE | IDE parent env / integrated terminal | Inspect launcher/terminal process |
| Tool chỉ lỗi trong cron/systemd | Different service PATH/identity | Service unit/start context |
| Docker exec có tool, app không | Process env khác hoặc app path | Container spec + app runtime |
| Kubernetes Pod khác node | Image/config/node architecture | Pod placement, image/version |
| Container app không có shell | Distroless/minimal image | Logs/metrics/approved debug method |
| Symlink target bất ngờ | Alternatives/version manager/update | Link chain, owner, package origin |
| Candidate nằm trong writable dir | PATH hijacking risk | Directory ACL/order/ownership |
| PATH đã thay mà service chưa đổi | Process environment snapshot | Process start time/launcher |
| Đúng executable nhưng DLL lỗi | Dependency lookup/runtime library | DLL search/RPATH/env/loader logs |
| `--version` đúng nhưng app sai | Wrapper picks per-project runtime | Runtime/app diagnostics and arguments |

### 24.1. Đừng sửa PATH khi lỗi là permission denied

Nếu executable đã được tìm đúng nhưng OS không cho execute, thêm directory đó nhiều lần vào PATH không giải quyết. Cần đánh giá filesystem mode/ACL/mount policy, interpreter availability và identity của process.

### 24.2. Đừng sửa PATH khi app đã chạy từ lâu

PATH mới trong terminal không thể thay image đã load của process cũ. Khi cần thay executable app, thực hiện rollout/restart có kiểm soát theo quy trình, không chỉ sửa profile.

### 24.3. Đừng đoán từ một dòng version output

Wrapper có thể in version của manager, launcher hoặc runtime khác. Nếu pipeline cần chứng minh binary nào được dùng, lưu **context + resolved path + final process evidence**.

### 24.4. Đừng lấy metadata công khai hóa credentials

PATH và command arguments có thể chứa tên người dùng, path repository hoặc token khi các launcher dùng URL/flags. Chỉ trích xuất trường cần, redact before sharing.

## 25. Lab chỉ đọc: so sánh lệnh mà shell thực sự chọn

Các lab không cần quyền root/Administrator và **không yêu cầu cài package, thay PATH, tạo file hay chạy chương trình chưa được kiểm chứng**. Chọn chương trình **có thật và được phép quan sát** ở máy học tập; `python3` hoặc `python` chỉ là tên mẫu.

### 25.1. Lab Bash: ba câu hỏi đầu tiên

~~~bash
# Lệnh builtins/query; nếu python3 chưa có thì kết quả cũng hữu ích.
type python3
type -a python3
command -v python3
~~~

Phiếu trả lời:

| Câu hỏi | Ghi dựa trên output |
| --- | --- |
| Shell đã chọn loại nào? | alias/function/builtin/file/không tìm thấy |
| Có bao nhiêu candidate được báo? | Đếm các kết quả `type -a` |
| Có path khác nhau không? | Không/ Có: đường dẫn nào |
| Có cần tra cache không? | Nếu có dấu hiệu stale path |
| Đã chứng minh interpreter thực chạy chưa? | Chưa: đây mới là command discovery |

### 25.2. Lab Bash: builtins và external names

~~~bash
type cd
type printf
command -v printf
~~~

`printf` thường là builtin. Nếu shell biết cả external version, một output `which printf` có thể trỏ file khác. Đây là minh chứng vì sao `which` không thay `type`.

### 25.3. Lab PowerShell: alias khác application

~~~powershell
Get-Command where -All |
    Select-Object Name, CommandType, Definition
Get-Command where.exe -All |
    Select-Object Name, CommandType, Path
~~~

Trên Windows PowerShell phổ biến, `where` là alias `Where-Object`, còn `where.exe` là native executable. Nếu platform không có `where.exe`, ghi đúng kết quả thay vì sửa PATH.

### 25.4. Lab Windows: hai câu hỏi khác nhau

~~~powershell
Get-Command python -All |
    Select-Object Name, CommandType, Path, Source
# Chỉ trên Windows, nếu where.exe có:
# where.exe python
~~~

Câu thứ nhất: PowerShell biết những command nào. Câu thứ hai: Windows locator tìm được những file nào. So sánh mà **không gộp chúng thành một thuật toán resolution**.

### 25.5. Lab PATH: chỉ đếm entries, không cần công bố full PATH

~~~powershell
# PowerShell (đa nền tảng):
$paths = $env:PATH -split [Regex]::Escape([IO.Path]::PathSeparator)
"Number of PATH entries: $($paths.Count)"
~~~

Nhiều PATH entries không tự là tốt hay xấu. Khi cần kiểm tra trust, xem thứ tự và ACL trong phạm vi được phép, không chia sẻ full nội dung vào nơi không an toàn.

### 25.6. Lab phân tích giả lập: hai ứng viên

~~~text
PATH=/home/student/bin:/usr/bin
/home/student/bin/tool        exists, executable
/usr/bin/tool                 exists, executable
Alias tool                    absent
Function tool                 absent
Bash hash entry               absent
~~~

**Đáp án dự kiến:** Với PATH search thường gặp, shell có khả năng chọn `/home/student/bin/tool` trước. Nhưng để xác minh **thực tế**, cần chạy command-resolution query trên đúng shell, kiểm tra file trust và xác định liệu tool có wrapper/symlink hoặc interpreter khác không.

### 25.7. Lab phiên bản: chỉ khi file đã tin cậy

~~~bash
# Sau khi xác minh interpreter được phép chạy:
# python3 -c 'import sys; print(sys.executable)'
~~~

So sánh output với `type -a python3`. Nếu `sys.executable` khác candidate ban đầu, có thể có shim/redirect/interpreter-level behavior; cần điều tra, không coi sai khác là lỗi tự động.

### 25.8. Lab không tự kết luận những gì?

- Không chứng minh process service đang chạy dùng file nào.
- Không chứng minh file an toàn chỉ vì có path hoặc `--version`.
- Không chứng minh environment của container bằng câu lệnh host shell.
- Không chứng minh `pip` cài package vào interpreter đang chạy app.
- Không chứng minh một GUI launcher dùng PATH giống CMD/PowerShell.

## 26. Runbook: xác minh đúng executable trước khi sửa cấu hình

Runbook dưới đây ưu tiên **thu thập chứng cứ chỉ đọc**, xác định nguyên nhân, sau đó mới đề xuất thay đổi theo quyền được phê duyệt. Các bước không bắt buộc chạy trên mọi hệ; chọn nhánh phù hợp với shell/process thực tế.

### 26.1. Giai đoạn A — Xác định mục tiêu và phạm vi

1. Ghi **tên command chính xác**, case, options và lỗi quan sát.
2. Ghi OS và shell thực thi: Bash, POSIX sh, PowerShell phiên bản nào, CMD hay launcher riêng.
3. Ghi cwd và thời điểm process/shell được tạo nếu biết.
4. Ghi user/process identity, context local/remote/CI/container nếu có.
5. Xác định người dùng muốn **bản nào** (version, package, checksum, toolchain) theo project requirements.
6. Không chạy file đáng ngờ chỉ để thử `--version`; trước hết xác minh origin và quyền.

### 26.2. Giai đoạn B — Hỏi shell chọn cái gì

7. Bash: dùng `type -a NAME`, `command -v NAME`, `hash -t NAME` khi phù hợp.
8. PowerShell: dùng `Get-Command NAME -All`, xem `CommandType` và `Path/Definition`.
9. CMD: dùng `where.exe NAME`, xem `PATH`, `PATHEXT`, current directory và có internal command không.
10. Kiểm tra alias/function/builtin; đừng mặc định mọi tên đều chọn file trong PATH.
11. Nếu có nhiều candidates, ghi thứ tự và quy tắc lựa chọn cụ thể của shell/launcher.
12. Không sửa PATH trước khi lưu chứng cứ đang có, tránh làm mất khả năng tái hiện lỗi.

### 26.3. Giai đoạn C — Xác minh file và nguồn

13. Nếu có path, xem đó là executable, symlink, script, launcher hay shim.
14. Theo dõi symlink chain/cấu hình version manager bằng công cụ **chỉ đọc** thích hợp nền tảng.
15. Xem owner, ACL/mode, khả năng bị người không tin cậy ghi, package origin và signatures/digest khi chính sách cần.
16. Với script, kiểm tra shebang/interpreter và các lệnh con có còn tra PATH.
17. Với Windows, xem suffix `.exe`/`.cmd`/`.bat`, `PATHEXT`, App Execution Aliases và launcher.
18. Với Python/Node/Java, xác minh runtime identity riêng khi đã có quyền chạy trusted binary.

### 26.4. Giai đoạn D — Đối chiếu process đang chạy

19. Nếu lỗi thuộc service/daemon, lấy process ID/start time và image/interpreter identity từ OS/app diagnostics được phép.
20. Xác định process đã chạy trước hay sau thay đổi PATH, image hoặc venv.
21. Với container/Pod, map đúng daemon/cluster/context, namespace, container và process.
22. Đừng dùng env của `docker exec`/`kubectl exec` như bằng chứng tuyệt đối về app process cũ.
23. So sánh actual runtime với project config: `sys.executable`, app version/runtime logs, dependency path và startup args.

### 26.5. Giai đoạn E — Sửa phạm vi nhỏ nhất và xác minh

24. Viết giả thuyết cụ thể, ví dụ: “function `node` che executable trong PATH”.
25. Kiểm tra ít nhất một chứng cứ có thể **bác bỏ** giả thuyết trước khi đổi state.
26. Chọn biện pháp ở source of truth phù hợp: version manager config, venv interpreter path, CI environment, service unit, image build hoặc trusted PATH.
27. Đánh giá ảnh hưởng/rollback và xin phê duyệt theo quy trình trước khi thay đổi service/system PATH hoặc process.
28. Sau thay đổi, kiểm tra lại **cùng command, cùng shell, cùng context**, sau đó runtime identity và test nghiệp vụ.
29. Ghi lại command discovery outputs, versions, file origin và exit status **sau redaction**.
30. Chốt bài học: bug do PATH precedence, alias/function, cache, launcher, permission hay process lifecycle?

### 26.6. Mẫu biên bản điều tra

~~~text
incident: <id>
time_utc: <observed timestamp>
target_command: <exact name>
expected_version: <project requirement>
OS_and_shell: <version>
exec_context: <local, SSH, CI, container, service>
user_identity: <approved non-sensitive form>
working_directory: <when relevant>
PATH_source: <parent, profile, service, image, CI>
shell_resolution_type: <alias/function/builtin/file/none>
resolved_candidate: <verified path if safe to share>
all_candidates: <redacted list if needed>
symlink_or_shim: <yes/no/unknown>
actual_process_interpreter: <verified value if available>
file_origin_and_permission: <verified metadata>
result_and_exit_code: <actual outcome>
root_cause: <evidence, not guess>
fix_scope_and_rollback: <approved plan>
~~~

Không điền thông tin bịa vào báo cáo. Các giá trị trong ngoặc nhọn là **trường cần thu thập**, không phải những kết quả sẵn có.

## 27. Bảo mật khi kiểm tra và sửa PATH

PATH là một dạng **chính sách lựa chọn executable** của process. Một lỗi cấu hình PATH có thể chỉ gây sai version, nhưng cũng có thể tạo điều kiện cho **PATH hijacking**.

### 27.1. Xem xét mức tin cậy của các thư mục đứng trước

Không đặt thư mục writable bởi user ít tin cậy ở phía trước system/approved executables trong PATH của service có quyền cao. Một command name trùng có thể được chọn trước nếu lookup cần PATH.

### 27.2. Không thêm dấu chấm vào PATH để “dễ chạy tool”

Dấu `.`, relative entries hoặc empty entries có thể khiến current working directory được xét. Nếu cwd được bên ngoài kiểm soát, nguy cơ executable shadowing tăng. Với file trong cwd mà bạn cố ý chạy, dùng path tường minh và xác minh file.

### 27.3. Đường dẫn có quote đúng không xác nhận file tin cậy

Một `/trusted/bin/tool` viết tuyệt đối vẫn có thể là symlink trỏ đến file khác, hoặc directory bị thay file bởi bên có quyền ghi. Kiểm tra file owner/ACL/provenance và cách deployment ngăn sửa ngoài ý muốn.

### 27.4. Không chạy command chưa tin cậy để tìm hiểu nó

`--help`, `--version` và `-V` đều có thể thực thi code. Nếu nghi ngờ path lạ, ưu tiên metadata/source/package signature dưới quyền phù hợp; không chạy bằng quyền cao chỉ để lấy version.

### 27.5. DLL search và executable PATH là hai tầng khác nhau

Ngay cả khi file executable đúng, dynamic library search có thể tải sai dependency do environment hoặc library lookup rules. Điều tra loader configuration riêng, thay vì sửa PATH một cách mò mẫm.

### 27.6. PATH của service cần thuộc cấu hình được quản lý

Không ghi đè PATH hệ thống qua một lệnh thử, không sửa Windows registry hay shell profile của người dùng khác ngoài scope. Trong CI/service, sửa source-of-truth đã review (manifest/unit/job config) và kiểm tra rollout/restart behavior.

### 27.7. Không phát tán full environment khi debug

PATH có thể chứa username, repository paths, network mounts hoặc đường dẫn phần mềm nội bộ. Những biến khác có thể chứa token. Chỉ lưu path entries cần điều tra, ẩn thông tin nhận dạng và không dump toàn bộ env vào logs công khai.

### 27.8. Least privilege còn quan trọng hơn version đúng

Một CLI chạy đúng phiên bản nhưng dưới user có quyền rộng không cần thiết vẫn có rủi ro. Chọn tài khoản/permissions ít quyền cho automation; kiểm soát executable path, options và input theo nghiệp vụ.

### 27.9. Phân biệt integrity và availability

Một file bị mất, không có quyền execute hoặc library lỗi là vấn đề availability. File nằm trên writable directory không đáng tin là vấn đề integrity. Cả hai có thể tạo triệu chứng “tool chạy sai” nhưng cách xử lý khác nhau.

### 27.10. Lưu ý kiểm tra process đang chạy

Linux procfs và Windows process APIs có thể không cho đọc path/arguments của process khác do permissions/security. Không nâng đặc quyền tùy tiện; xin quyền hoặc dùng application diagnostics có phạm vi hẹp.

## 28. Tình huống thực tế và cách kết luận

### 28.1. Trường hợp A — Cài Python mới nhưng vẫn chạy bản cũ

**Hiện tượng:** Installer báo thành công; Bash `python3 --version` vẫn là phiên bản trước.

**Khả năng:** PATH directory order, symlink/version manager, alias/function, Bash hash table hoặc shell chưa nhận cấu hình mới.

**Kiểm chứng:** `type -a python3`, `hash -t python3`, PATH hiện tại; sau khi xác minh file tin cậy thì `python3 -c 'import sys; print(sys.executable)'`. Chỉ sửa đúng layer đã được xác nhận.

### 28.2. Trường hợp B — pip báo installed nhưng import lỗi

**Hiện tượng:** `pip install` báo package có mặt, app `ModuleNotFoundError`.

**Khả năng:** `pip` và app dùng hai interpreters/venvs khác nhau, hoặc module import path bị ảnh hưởng bởi cwd/`PYTHONPATH`.

**Kiểm chứng:** `type -a python pip` (hoặc `Get-Command`), `python -m pip --version` với đúng interpreter app và `sys.executable`/`sys.path` đã redacted. Không dùng system-wide install bừa bãi.

### 28.3. Trường hợp C — PowerShell và CMD thấy khác nhau

**Hiện tượng:** CMD `where.exe foo` báo file A nhưng PowerShell `Get-Command foo` trả alias/function B.

**Khả năng:** Command precedence trong PowerShell, alias/module, PATH process khác hoặc PATHEXT.

**Kiểm chứng:** `Get-Command foo -All` và `where.exe foo` trên đúng Windows session, xem `CommandType`/`Path`. Không mặc định công cụ nào “sai”; chúng trả lời các câu hỏi khác nhau.

### 28.4. Trường hợp D — npm script thấy eslint nhưng terminal không

**Hiện tượng:** `npm run lint` chạy thành công nhưng `eslint` ở terminal báo not found.

**Khả năng:** npm đã thêm `node_modules/.bin` vào PATH khi chạy script; terminal không có local binary directory đó.

**Kiểm chứng:** Kiểm tra package scripts, local dependency metadata và PATH của script runner. Không cần cài global eslint chỉ để che sự khác biệt.

### 28.5. Trường hợp E — Tool hoạt động khi SSH trực tiếp, cron không

**Hiện tượng:** Script dùng từ terminal remote được, lịch cron báo command not found.

**Khả năng:** Cron có PATH, shell và cwd khác login interactive session.

**Kiểm chứng:** Ghi PATH/shell từ đúng cron job bằng cơ chế log an toàn, so với shell tương tác và script shebang; dùng absolute trusted executable paths hoặc env config của scheduler theo policy.

### 28.6. Trường hợp F — App trong container không thấy chương trình host

**Hiện tượng:** Node có `/usr/bin/curl`, app container báo `curl not found`.

**Khả năng:** Image không chứa curl hoặc PATH container khác, hoặc image tối giản không có shell.

**Kiểm chứng:** Image metadata, app runtime requirements và log đúng container; không cài debug package vào production instance tự phát.

### 28.7. Trường hợp G — Windows Python mở Microsoft Store

**Hiện tượng:** Gõ `python` đưa người dùng tới gợi ý cài đặt thay vì interpreter mong đợi.

**Khả năng:** Windows App Execution Alias ở `WindowsApps` hoặc launcher khác được chọn trước.

**Kiểm chứng:** `Get-Command python -All` và `where.exe python`, xem alias settings/installed Python path; chọn interpreter theo path sau khi xác minh.

### 28.8. Trường hợp H — Java version đúng nhưng Gradle sai

**Hiện tượng:** Terminal `java -version` đúng, nhưng build dùng một JDK khác.

**Khả năng:** `JAVA_HOME`, Gradle daemon/toolchain/IDE settings hoặc wrapper được cấu hình JDK riêng.

**Kiểm chứng:** Phân biệt Java launcher trên PATH với Java executable của **build process**, xem toolchain/daemon metadata đáng tin; không đổi PATH toàn máy trước.

### 28.9. Trường hợp I — Bash báo function, which báo file

**Hiện tượng:** `which tool` cho `/usr/bin/tool` nhưng `type tool` cho function.

**Khả năng:** Bash function cùng tên che external binary.

**Kiểm chứng:** `declare -f tool` và `type -a tool`, biết function gọi binary nào/bao giờ; không khẳng định `which` sai về PATH file candidates.

### 28.10. Trường hợp J — PATH ưu tiên directory chung có executable lạ

**Hiện tượng:** `type -a backup-tool` báo file ở shared directory đứng trước bản approved.

**Khả năng:** PATH shadowing và nguy cơ integrity của directory.

**Kiểm chứng:** Xem ownership/ACL/provenance chỉ đọc, không chạy file đáng ngờ; báo security owner nếu có dấu hiệu tampering. Sửa PATH/permissions bằng quy trình, không tự xóa file.

### 28.11. Trường hợp K — App đã restart container nhưng vẫn dùng shim cũ

**Hiện tượng:** Image mới nhưng phiên bản app không đổi.

**Khả năng:** Container không được recreate từ image digest mong muốn, mount che tool, entrypoint wrapper gọi runtime ở path khác, hoặc app không phải container đã restart.

**Kiểm chứng:** Đúng context/Pod/container, image digest, mounts, entrypoint, app effective interpreter/process path; không suy từ image tag hoặc docker exec alone.

### 28.12. Trường hợp L — File đúng trên PATH nhưng không chạy

**Hiện tượng:** `type -P tool` hoặc `where.exe tool` thấy file, gọi lỗi permission/format.

**Khả năng:** Missing executable permission, mount policy, wrong architecture, missing interpreter/shebang, OS loader hoặc security policy.

**Kiểm chứng:** File type, permissions, platform, process identity và diagnostic status. **Đã được tìm thấy** không đồng nghĩa **có thể thực thi thành công**.

## 29. Bài tập thực hành và đáp án

Các bài tập giả định môi trường thông thường nếu không có mô tả riêng. Khi trả lời hãy nêu **shell/process context**, không chỉ đưa đường dẫn đoán trước.

### Bài tập A — PATH là gì?

**Hỏi:** PATH có phải danh sách mọi chương trình đã cài trên máy không?

**Đáp án:** Không. PATH là tập directory entries dùng trong một số command search rules và thuộc environment process. Chương trình ngoài PATH vẫn có thể tồn tại hoặc được chạy bằng path/launcher khác.

### Bài tập B — Builtin hay executable?

**Hỏi:** Bash `type cd` báo builtin, `which cd` không tìm file. Mâu thuẫn không?

**Đáp án:** Không. `cd` là shell builtin phổ biến; external `which` thường chỉ tìm files trên PATH.

### Bài tập C — Alias che executable

**Hỏi:** `type python3` báo alias, `which python3` báo `/usr/bin/python3`. Lời gọi tên `python3` có chắc chạy file đó không?

**Đáp án:** Không. Cần xem alias definition và lời gọi thực; `which` trả file candidate, không nhất thiết phản ánh alias shell.

### Bài tập D — Function cùng tên binary

**Hỏi:** Bash `type -a report` báo một function và hai paths. Bước tiếp theo?

**Đáp án:** Xem function definition trong scope được phép, đường lệnh/function thực gọi và PATH/hash. Chưa được coi file đầu là chương trình thực.

### Bài tập E — command -v trả builtin

**Hỏi:** `command -v printf` có thể không trả absolute path không?

**Đáp án:** Có. Nó tra cứu shell command, có thể trả builtin/function/alias, không hứa trả executable file.

### Bài tập F — Hai thư mục trùng command

~~~text
PATH=/opt/old/bin:/opt/new/bin:/usr/bin
/opt/old/bin/tool exists
/opt/new/bin/tool exists
No alias, function or cached path
~~~

**Đáp án:** Với tìm kiếm PATH thông dụng và cả hai đều executable hợp lệ, `/opt/old/bin/tool` có ưu tiên theo thứ tự. Vẫn phải kiểm chứng actual shell context.

### Bài tập G — hash -t không có entry

**Hỏi:** Bash `hash -t tool` trả nonzero. Có chứng minh tool chưa cài không?

**Đáp án:** Không. Chỉ chưa có entry trong Bash command hash table; binary có thể tồn tại ngoài cache.

### Bài tập H — PATH được gán lại

**Hỏi:** Bash luôn giữ cached path cũ sau gán `PATH` mới phải không?

**Đáp án:** Không. Bash thường quên hashed paths khi PATH được gán lại; kiểm tra thực tế trước khi chẩn đoán stale cache.

### Bài tập I — which khác type

**Hỏi:** Vì sao `which tool` và `type tool` có thể khác nhau?

**Đáp án:** External which tìm file candidates theo PATH; Bash type biết alias/function/builtin/file command của chính shell. Chúng không có cùng nghĩa.

### Bài tập J — Gọi ./tool

**Hỏi:** Có `/usr/bin/tool` nhưng `./tool` ở cwd hiện tại báo không thấy. Thêm PATH sửa được không?

**Đáp án:** Không. `./tool` chỉ định relative path cụ thể, thường không tra PATH.

### Bài tập K — Symlink target

**Hỏi:** `type -P tool` trả `/usr/local/bin/tool` là symlink. Đã xác minh binary cuối chưa?

**Đáp án:** Chưa. Xem symlink chain, file type, wrapper/interpreter và provenance/runtime identity.

### Bài tập L — Python/pip mismatch

**Hỏi:** `pip --version` thuộc env A, app import module bằng interpreter env B.

**Đáp án:** Kiểm tra `sys.executable` từ app runtime, dùng `/path/to/envB/python -m pip` cho đúng môi trường; không cài global để che sai khác.

### Bài tập M — Venv activation

**Hỏi:** Activate virtualenv trong terminal A có tự sửa PATH terminal B đã mở không?

**Đáp án:** Không. Environment là thuộc tính của từng process; cần dùng interpreter/launcher đúng context B.

### Bài tập N — PowerShell where

**Hỏi:** Gõ `where` trong PowerShell có chắc chạy Windows locator không?

**Đáp án:** Không. Trong nhiều PowerShell sessions, `where` là alias `Where-Object`. Dùng `where.exe` trên Windows nếu cần file locator.

### Bài tập O — Get-Command -All

**Hỏi:** `Get-Command python -All` cho alias và external application. Chỉ có một kết quả `where.exe python`. Hai tool mâu thuẫn không?

**Đáp án:** Không. PowerShell command discovery gồm nhiều loại command; `where.exe` chủ yếu tìm files. Cần xem precedence trong PowerShell.

### Bài tập P — PATHEXT

**Hỏi:** Cùng thư mục chứa `report.exe` và `report.cmd`. Lời gọi `report` luôn chọn EXE trong mọi API Windows phải không?

**Đáp án:** Không. Extension search order và API/launcher khác nhau. Kiểm tra PATHEXT/CMD/PowerShell/OS behavior thực; pin path+extension nếu cần.

### Bài tập Q — App Execution Alias

**Hỏi:** `where.exe python` chỉ tới một file trong WindowsApps, gõ python lại mở hướng dẫn Store.

**Đáp án:** Có thể đó là Windows App Execution Alias/launcher, không phải interpreter cần dùng. Kiểm tra alias settings và Python installation; xác minh file trước khi thực thi.

### Bài tập R — Process vs lookup hiện tại

**Hỏi:** PATH mới chọn Java 21, service đã chạy hai ngày báo Java 17.

**Đáp án:** Service process có thể đã được tạo từ interpreter cũ; command lookup ở terminal bây giờ không thay JVM đang chạy. Xem process identity/start time và service deployment.

### Bài tập S — Linux procfs

**Hỏi:** `/proc/1234/exe` của `python app.py` trỏ Python interpreter, không trỏ `app.py`. Có sai không?

**Đáp án:** Không. OS executable image là interpreter; script path thường là argument/app-level metadata.

### Bài tập T — Container có PATH khác

**Hỏi:** `python3` trên host tồn tại, nhưng container không chạy được.

**Đáp án:** Image/instance có filesystem/environment riêng. Kiểm tra đúng container/Pod, image, PATH của process liên quan; không tự đồng bộ PATH từ host.

### Bài tập U — Npm script tìm local CLI

**Hỏi:** Tại sao `npm run lint` tìm `eslint` nhưng shell ngoài repo không thấy?

**Đáp án:** Npm script runner thường bổ sung local `node_modules/.bin` vào PATH. Không bắt buộc cài global để khắc phục.

### Bài tập V — Shebang qua env

**Hỏi:** Script có `#!/usr/bin/env python3`. Đã xác định interpreter bằng script path chưa?

**Đáp án:** Chưa. `env` có thể tìm `python3` qua PATH của process tại lúc thực thi; cần kiểm tra interpreter/runtime.

### Bài tập W — PATH hijacking

**Hỏi:** Service quyền cao có PATH bắt đầu bằng shared writable directory chứa file cùng tên với trusted binary.

**Đáp án:** Có nguy cơ chọn executable không tin cậy. Ưu tiên quan sát ACL/owner/provenance, báo đúng security channel, dùng trusted path/restrict PATH theo policy; không chạy file nghi vấn.

### Bài tập X — which và process image

**Hỏi:** `which node` báo `/usr/bin/node` nhưng process hiện chạy dưới phiên bản khác. Kết luận which sai được không?

**Đáp án:** Chưa. Process có thể được tạo từ path khác trước khi env đổi, dùng shim hoặc version manager. So sánh context và process evidence.

### Bài tập Y — File tồn tại nhưng không execute được

**Hỏi:** `where.exe tool` hoặc `type -P tool` tìm thấy file, gọi lệnh báo lỗi quyền hoặc format.

**Đáp án:** Lookup và execution là hai điều kiện khác nhau. Kiểm tra execute permission/ACL, mount, shebang/interpreter, platform architecture và OS security policy.

### Bài tập Z — Hoàn thành xác minh?

**Hỏi:** Đã có PATH và path candidate, nhưng tool là wrapper gọi runtime khác. Có thể chốt nguyên nhân chưa?

**Đáp án:** Chưa. Cần xem wrapper/symlink chain và runtime/process identity cùng project requirement trước khi kết luận phiên bản nào thực sự chạy.

### 29.1. Bảng tự kiểm tra Đúng/Sai

| Nhận định | Đúng/Sai | Giải thích |
| --- | --- | --- |
| PATH liệt kê mọi ứng dụng đã cài | Sai | Chỉ là search directories trong một context |
| Mọi lệnh gõ tên trần đều là executable trên PATH | Sai | Alias/function/builtin |
| `which` external luôn biết Bash aliases | Sai | Thường không biết shell state |
| `type -a` giúp xem nhiều nghĩa của command | Đúng | Bash command resolution |
| `command -v` luôn trả absolute filename | Sai | Có thể builtin/function/alias |
| `hash -t` không có entry chứng minh chưa cài | Sai | Chỉ không có cached entry |
| Bash có thể quên hash khi PATH được gán lại | Đúng | Không áp stale-cache cứng |
| PATH thêm đầu và cuối luôn tương đương | Sai | Thứ tự ảnh hưởng ưu tiên |
| File đã được tìm thấy chắc chạy được | Sai | Quyền/format/interpreter có thể lỗi |
| Symlink path luôn bằng final runtime executable | Sai | Link/wrapper/interpreter |
| `sys.executable` hữu ích để xác định Python runtime | Đúng | Thuộc process Python thực |
| `pip` luôn dùng interpreter của `python` | Sai | Có thể là wrapper khác |
| `python -m pip` gắn pip với interpreter đã chọn | Đúng | Nếu pip module có trong interpreter |
| PowerShell `where` thường là `Where-Object` | Đúng | Cần where.exe khi muốn Windows locator |
| `Get-Command -All` chỉ trả native executables | Sai | Nhiều CommandType |
| PATHEXT được mọi Windows API dùng giống CMD | Sai | API search behavior khác |
| WindowsApps python.exe luôn là interpreter Python thật | Sai | Có thể là App Execution Alias |
| Current directory không bao giờ liên quan CMD lookup | Sai | Có thể được xét |
| Shell PATH mới tự cập nhật mọi process đã chạy | Sai | Environment process-local |
| Docker exec env luôn là app process environment | Sai | Process exec mới |
| Pod sidecar và app chắc có cùng executable | Sai | Image/process context khác |
| `/proc/PID/exe` của Python script thường là interpreter | Đúng | OS executable image |
| `--version` hoàn toàn vô hại với file không tin cậy | Sai | Vẫn thực thi program |
| Directory writable đứng sớm trong PATH có thể rủi ro | Đúng | PATH hijacking |
| Absolute path xóa mọi rủi ro supply chain | Sai | Link/file replacement/dependencies |
| PID và executable name một mình đủ xác định process | Sai | PID reuse/wrapper/context |

## 30. Checklist xác minh chương trình được tìm và thực thi

- [ ] Tôi đã xác định **command name chính xác** và yêu cầu phiên bản của project?
- [ ] Tôi đã xác định shell thực tế: Bash, POSIX sh, PowerShell, CMD hay launcher khác?
- [ ] Tôi đã ghi shell/OS version và context local, remote, CI, service hoặc container?
- [ ] Tôi biết PATH là environment của **process nào**, không gọi chung là PATH toàn máy?
- [ ] Tôi phân biệt interactive/login/noninteractive startup khi chẩn đoán Bash?
- [ ] Tôi không tự suy mọi shell đọc cùng các profile/startup files?
- [ ] Tôi biết PATH directories có thứ tự và tiền tố/đuôi khác nhau?
- [ ] Tôi đã kiểm tra relative/empty PATH entries và ảnh hưởng current directory?
- [ ] Tôi không thêm current directory/writable directories lên đầu PATH của job đặc quyền?
- [ ] Tôi biết lệnh có slash như `./tool` thường bỏ qua PATH search kiểu Unix?
- [ ] Với Bash, tôi đã xem `type NAME` để phân biệt alias/function/builtin/file?
- [ ] Tôi đã xem `type -a NAME` khi có thể có nhiều candidates?
- [ ] Tôi không coi output của `which` luôn tương đương Bash `type`?
- [ ] Tôi biết `command -v` có thể không trả absolute file path?
- [ ] Tôi đã phân biệt `command -p` và `command -v`?
- [ ] Tôi đã kiểm tra alias definition nếu shell chọn alias?
- [ ] Tôi đã kiểm tra function definition nếu shell chọn function?
- [ ] Tôi không ép một builtin phải có external executable cùng tên?
- [ ] Tôi đã xem Bash `hash -t` khi nghi stale lookup?
- [ ] Tôi không coi hash cache trống là bằng chứng tool chưa cài?
- [ ] Tôi hiểu Bash có thể clear cached paths khi PATH được gán lại?
- [ ] Tôi không chạy `hash -r` trước khi ghi nhận chứng cứ cần thiết?
- [ ] Tôi đã kiểm tra executable có thật/đúng path/đúng extension?
- [ ] Tôi đã xem symbolic link và wrapper/shim chain khi cần?
- [ ] Tôi không coi link path là final runtime identity?
- [ ] Tôi đã xác minh script interpreter trong shebang, nhất là `/usr/bin/env`?
- [ ] Tôi biết wrapper có thể gọi child executable khác qua PATH?
- [ ] Tôi biết version manager có thể chọn runtime theo cwd/project config?
- [ ] Tôi không coi tên `python`, `python3`, `py`, `pip` và `pip3` là cùng interpreter?
- [ ] Nếu cần Python runtime, tôi đã kiểm tra `sys.executable` từ đúng process?
- [ ] Với venv, tôi đã đối chiếu `sys.prefix` và `sys.base_prefix` khi phù hợp?
- [ ] Tôi dùng `python -m pip` của đúng interpreter khi kiểm tra cài package?
- [ ] Tôi không cài global package để che lỗi interpreter mismatch?
- [ ] Tôi đã xét `PYTHONPATH`/module import path khi app import sai dependency?
- [ ] Với Node, tôi đã kiểm tra PATH của npm script và local `node_modules/.bin`?
- [ ] Tôi không chạy package executor có thể tải phần mềm như phép thử vô hại?
- [ ] Tôi kiểm tra version manager/shims cho Node, Python, Ruby hoặc toolchains khác?
- [ ] Với Java, tôi đã phân biệt `JAVA_HOME`, launcher `java` và build-tool runtime?
- [ ] Với PowerShell, tôi đã xem `Get-Command NAME -All`?
- [ ] Tôi đã đọc `CommandType`, `Path`, `Source` và `Definition` theo loại command?
- [ ] Tôi không nhầm PowerShell `where` với Windows `where.exe`?
- [ ] Tôi phân biệt `Get-Command -CommandType Application` với mọi command PowerShell?
- [ ] Tôi đã xác định `$env:PATH` thuộc process PowerShell, không luôn là Machine/User PATH?
- [ ] Trên Windows, tôi đã kiểm tra `PATHEXT` nếu tên không có suffix?
- [ ] Tôi đã xét current directory và internal commands khi dùng CMD?
- [ ] Tôi biết `where.exe` không mô tả toàn bộ Windows App Paths/ShellExecute behavior?
- [ ] Tôi đã xét Windows App Execution Aliases/WindowsApps khi Python mở Store?
- [ ] Tôi không mặc định `.cmd`/`.bat` giống native `.exe`?
- [ ] Tôi không áp PATHEXT/CMD rules vào mọi Windows API launcher?
- [ ] Tôi không áp Windows PATH separator `;` vào Linux/macOS PATH `:`?
- [ ] Tôi không suy WSL, Docker Desktop và Windows PowerShell cùng filesystem/PATH?
- [ ] Tôi biết SSH command discovery nói về remote shell, không phải local shell?
- [ ] Tôi xác định đúng Docker daemon/context và container khi debug?
- [ ] Tôi biết `docker exec` tạo process mới, không tự là app process đã chạy?
- [ ] Tôi xác định đúng Kubernetes cluster/namespace/Pod/container?
- [ ] Tôi không suy host PATH có trong container hoặc sidecar?
- [ ] Tôi đã phân biệt process đã chạy trước PATH change với lookup hiện tại?
- [ ] Khi cần, tôi đối chiếu process image/interpreter, PID/start time và arguments an toàn?
- [ ] Tôi không coi `/proc/PID/exe` của Python script là path file `.py`?
- [ ] Tôi đã xét quyền/ACL/mount/ABI/interpreter khi tìm được file mà vẫn không chạy?
- [ ] Tôi đã kiểm tra directory owner/permissions nếu có nguy cơ PATH hijacking?
- [ ] Tôi không chạy `--version`/`--help` của binary chưa tin cậy chỉ để kiểm tra?
- [ ] Tôi không chia sẻ full environment, argv chứa secret hoặc metadata nhạy cảm?
- [ ] Tôi đã phân biệt executable lookup với dynamic library/DLL dependency lookup?
- [ ] Tôi biết version output không đủ xác minh file provenance và app runtime?
- [ ] Tôi đã xác định root cause bằng chứng thay vì đoán “PATH sai”?
- [ ] Tôi ưu tiên sửa source of truth ở project/toolchain/launcher trước khi sửa PATH toàn hệ thống?
- [ ] Tôi có scope/phê duyệt/rollback nếu phải sửa service hoặc CI configuration?
- [ ] Tôi đã lặp lại cùng test trong **đúng shell, cwd và process context** sau khi sửa?
- [ ] Tôi đã xác minh cả executable identity, runtime version và business outcome?
- [ ] Tôi đã ghi một runbook ngắn đủ để người khác tái hiện mà không cần suy đoán?

### 30.1. Sơ đồ ra quyết định cuối cùng

~~~text
             Tên command NAME
                     |
                     v
     Đúng shell/process/OS/cwd/PATH?
                     |
                 +---+----+
                 |        |
                No       Yes
                 |        |
       Xác định context  Shell chọn alias/function/builtin?
                          |
                      +---+----+
                      |        |
                     Yes       No
                      |        |
               Xem định nghĩa  PATH/PATHEXT lookup
                      |        |
                      +---+----+
                          |
                          v
              Candidate file đã tin cậy?
                          |
                      +---+----+
                      |        |
                     No       Yes
                      |        |
             Kiểm tra metadata  Link/wrapper/interpreter?
                      |        |
                      +---+----+
                          |
                          v
                 Actual process/runtime
                          |
                          v
                Đúng version và scope?
                          |
                      +---+----+
                      |        |
                     No       Yes
                      |        |
              Sửa đúng layer  Kiểm tra business task
~~~

### 30.2. Ba kết luận cần phân biệt

| Kết luận | Cần bằng chứng |
| --- | --- |
| **Shell có thể phân giải tên** | Command discovery theo đúng shell/process |
| **File được chọn có đúng và tin cậy** | Absolute path, type, symlink/shim, provenance, permissions |
| **Ứng dụng thực chạy đúng runtime** | Process image/interpreter, phiên bản, arguments/context và kết quả nghiệp vụ |

**Kết luận:** khi chẩn đoán **chương trình thực tế được tìm từ PATH**, không dừng lại ở câu “`which` trả đường dẫn này” hoặc “`--version` cho phiên bản kia”. Trong Bash, dùng `type`, `type -a`, `command -v` và `hash` để hiểu command lookup cùng aliases/functions; trong PowerShell, dùng `Get-Command -All` và phân biệt cmdlet/alias/function/application; trên Windows CMD, xét `where.exe`, `PATHEXT` và current directory. Sau lookup, còn phải kiểm tra **symlink, wrapper, shim, virtual environment, interpreter và process thực sự đang chạy**, đặc biệt khi có SSH, container, IDE hoặc CI. Mỗi process có PATH riêng và executable được tìm thấy chưa chắc được phép hoặc an toàn để thực thi. Một quy trình chỉ đọc, có chứng cứ về context, file identity, nguồn cài đặt, exit status và kết quả nghiệp vụ sẽ giúp sửa **đúng tầng nguyên nhân**, tránh PATH hijacking và duy trì tự động hóa đáng tin cậy.
