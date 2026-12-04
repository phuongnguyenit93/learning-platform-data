# Phân biệt biến SHELL và chương trình đang thực thi

> **Chương:** Phiên làm việc
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Trên Linux hoặc macOS, bạn có thể chạy `echo "$SHELL"` và thấy `/bin/zsh`, trong khi đang gõ lệnh ở **Bash**. Hai thông tin này không nhất thiết mâu thuẫn: `SHELL` là một **giá trị trong môi trường của tiến trình**, còn shell đang chạy là **một chương trình/tiến trình cụ thể**. Chúng được xác định bằng những cơ chế khác nhau và có thể thay đổi độc lập.

Việc phân biệt hai khái niệm giúp chẩn đoán đúng lỗi cú pháp, lựa chọn trình thông dịch script, cấu hình terminal/IDE, và tránh giả định sai khi tự động hóa trên Bash, Zsh hay PowerShell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `SHELL` thường biểu thị điều gì trong môi trường Unix-like và vì sao nó có thể không trùng với shell đang chạy.
2. Phân biệt **shell đăng ký cho tài khoản**, **shell đang thực thi**, **tiến trình chạy lệnh**, và **trình thông dịch của script**.
3. Dùng các công cụ quan sát phù hợp để xác định shell và PID trên Bash/Zsh hoặc PowerShell, đồng thời hiểu giới hạn của từng công cụ.
4. Nhận biết tình huống chạy shell lồng nhau, gọi shell qua script, SSH, container, IDE hay Windows Terminal.
5. Chọn trình thông dịch tường minh cho script và xử lý sự khác biệt giữa Bash, Zsh, `sh` và PowerShell.

## 2. Hai câu hỏi khác nhau

Khi nói “tôi đang dùng shell nào?”, cần làm rõ bạn hỏi về **cấu hình đăng nhập** hay **chương trình thực sự đang xử lý lệnh**.

| Khía cạnh | `SHELL` trong môi trường | Chương trình shell đang chạy |
| --- | --- | --- |
| Bản chất | Chuỗi giá trị của một biến môi trường, thường là đường dẫn. | Tiến trình có mã thực thi, PID, đối số, trạng thái và quyền truy cập. |
| Thông tin thường thể hiện | Shell đăng nhập/mặc định được thiết lập cho tài khoản trong một số môi trường Unix-like. | Shell cụ thể đang phân tích cú pháp và chạy lệnh ở thời điểm được xét. |
| Cách quan sát | `printf '%s\n' "$SHELL"` hoặc `printenv SHELL` trên hệ Unix-like. | Tên shell qua `$0` (có giới hạn), PID và thông tin tiến trình qua `ps`, hoặc thông tin của PowerShell. |
| Có thể thay đổi khi nào? | Khi tiến trình tạo/sửa môi trường; tiến trình con có thể kế thừa giá trị cũ. | Khi khởi chạy shell khác, chuyển chương trình bằng `exec`, hoặc kết thúc/chuyển phiên. |
| Độ tin cậy để chọn cú pháp | **Không đủ:** không bảo đảm mô tả shell hiện tại. | Đáng tin hơn khi kiểm tra đúng tiến trình; vẫn cần biết script đang chạy bởi trình thông dịch nào. |

Ví dụ: tài khoản được cấu hình đăng nhập bằng Zsh. Một cửa sổ terminal mở Zsh, sau đó người dùng chạy `bash`. Trong Bash mới, `$SHELL` vẫn có thể là `/bin/zsh` vì giá trị đó được kế thừa. Lệnh đang gõ lúc này lại do **Bash** phân tích.

> **Quy tắc thực hành:** Đừng dùng giá trị `SHELL` làm bằng chứng duy nhất để kết luận cú pháp script hoặc chương trình shell đang chạy.

## 3. Biến môi trường `SHELL` thực chất là gì?

Trong nhiều môi trường Unix-like, `SHELL` thường chứa đường dẫn tới **login shell** (shell được cấu hình làm mặc định cho tài khoản), ví dụ `/bin/bash`, `/bin/zsh` hoặc `/usr/bin/fish`. Dịch vụ đăng nhập, trình quản lý phiên hoặc công cụ khởi tạo môi trường có thể đặt giá trị này.

Tuy nhiên, `SHELL`:

- Là một **biến môi trường thông thường**, không phải API bắt buộc cho biết tiến trình hiện tại.
- **Có thể vắng mặt**, rỗng, được gán giá trị khác, hoặc trỏ đến đường dẫn không còn tồn tại.
- Thường được **sao chép sang tiến trình con** khi một chương trình khởi chạy chương trình khác với môi trường được kế thừa.
- Không tự cập nhật chỉ vì bạn gõ `bash`, `zsh` hay chạy chương trình không phải shell.
- Không phải cơ chế xác thực danh tính, quyền truy cập hoặc bằng chứng rằng tệp thực thi ở đường dẫn đó đang chạy.

Trong Bash, kiểm tra giá trị bằng:

```bash
# Chỉ đọc giá trị, không thay đổi cấu hình
printf 'SHELL = %s\n' "${SHELL-<chua-duoc-dat>}"
printenv SHELL
```

Lệnh `printenv SHELL` có thể không in kết quả (và trả trạng thái khác 0) nếu biến không có trong môi trường. Mẫu `${SHELL-<chua-duoc-dat>}` hiển thị chú thích khi biến chưa được đặt; một biến đã được đặt nhưng có chuỗi rỗng vẫn sẽ được in là rỗng.

### Biến môi trường được kế thừa như thế nào?

Giả sử terminal đang chạy Bash với `SHELL=/bin/zsh`. Khi Bash tạo một tiến trình con, biến môi trường `SHELL` có thể được chuyển tiếp dưới dạng cùng chuỗi `/bin/zsh`. Việc tạo tiến trình Bash mới không tự chuyển chuỗi đó sang `/bin/bash`.

```mermaid
flowchart TD
    L["Tài khoản hoặc cơ chế đăng nhập: ví dụ SHELL=/bin/zsh"] --> T["Terminal / phiên SSH / IDE"]
    T --> Z["Tiến trình Zsh (PID A)"]
    Z -->|Người dùng chạy bash| B["Tiến trình Bash (PID B)"]
    B -->|Chạy chương trình| G["Tiến trình git (PID C)"]
    E["Môi trường được kế thừa: ví dụ SHELL=/bin/zsh"] -.-> Z
    E -.-> B
    E -.-> G
```

Sơ đồ mô tả **một tình huống có thể xảy ra**, không phải cấu trúc bắt buộc trên mọi hệ thống. Giá trị `SHELL` trong từng tiến trình có thể được sửa hoặc không được truyền tiếp. Terminal, SSH, trình khởi chạy chương trình và script đều có thể ảnh hưởng tới cây tiến trình thực tế.

### Shell đăng ký cho tài khoản không phải shell hiện tại

Trên **một số hệ Linux có công cụ `getent`**, có thể xem shell được đăng ký cho người dùng hiện tại từ cơ sở dữ liệu tài khoản:

```bash
getent passwd "$(id -un)" | cut -d: -f7
```

Kết quả thường là đường dẫn shell mặc định của tài khoản; đây không phải phép đo trực tiếp tiến trình shell đang chạy. Công cụ và nguồn thông tin tài khoản có thể khác trên macOS, hệ Unix khác, container hoặc môi trường tích hợp.

Thay đổi shell mặc định của tài khoản (chẳng hạn thông qua `chsh` khi hệ thống hỗ trợ) thường chỉ áp dụng cho **phiên đăng nhập phù hợp về sau**, không tự biến tiến trình shell đang chạy thành chương trình khác.

## 4. Chương trình đang thực thi được xác định bằng gì?

**Tiến trình** là một thể hiện đang chạy của chương trình, được hệ điều hành quản lý bằng định danh tiến trình (**PID**). Tiến trình có thông tin như tệp thực thi, tham số khởi chạy, tiến trình cha và môi trường. Bash, Zsh, PowerShell và các ứng dụng CLI như Git đều có thể là tiến trình.

Trong một phiên tương tác, “shell hiện tại” thường là tiến trình shell đang nhận và phân tích lệnh. Nhưng khi shell chạy `git status`, hệ điều hành còn có một tiến trình Git; khi chạy script qua `python`, lại có tiến trình Python. Vì thế, cần xác định **tiến trình nào** bạn muốn xem.

### Nhận diện shell khi đang ở Bash

```bash
# Các lệnh dưới đây chạy trong Bash trên hệ có ps
printf 'Bien SHELL  : %s\n' "${SHELL-<khong-duoc-dat>}"
printf 'Gia tri $0 : %s\n' "$0"
printf 'Bash       : %s\n' "$BASH_VERSION"
printf 'BASHPID    : %s\n' "$BASHPID"
printf 'PID $$     : %s\n' "$$"
ps -p "$BASHPID" -o pid=,ppid=,comm=,args=
```

Các thành phần của kết quả có ý nghĩa khác nhau:

| Cách kiểm tra | Cho biết gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| `$SHELL` | Giá trị biến môi trường. | Có thể giữ tên shell đăng nhập cũ. |
| `$0` | Tên mà shell/script dùng làm đối số số 0 khi được gọi. | Trong script có thể là tên tệp script; khi dùng `bash -c` có thể đặt `$0` tùy ý. |
| `$BASH_VERSION` | Phiên bản Bash đang phân tích biểu thức, trong Bash. | Chỉ hữu ích khi thực sự đang chạy Bash; không phải biến môi trường chung. |
| `$BASHPID` | PID của tiến trình Bash đang thực thi đoạn lệnh. | Là biến đặc thù Bash; không dùng để kiểm tra Zsh hoặc PowerShell. |
| `$$` | PID liên quan đến phiên shell theo ngữ nghĩa của Bash. | Trong một số Bash subshell được tạo bằng `(...)`, `$$` vẫn là PID của shell gốc; `BASHPID` phản ánh tiến trình Bash con. |
| `ps -p ...` | Thông tin tiến trình tại thời điểm quan sát. | Tùy triển khai `ps` trên hệ điều hành; có thể thiếu quyền xem một số trường. |

Lệnh `ps` kiểm tra PID được yêu cầu, vì thế có ích hơn việc suy từ một chuỗi môi trường. Tuy vậy, thông tin tiến trình cũng là ảnh chụp **tại một thời điểm**, và lệnh in ra từ script không luôn mô tả shell tương tác đã khởi chạy script.

### Nhận diện PowerShell đang chạy

Trong PowerShell 5.1 hoặc PowerShell 7+, có thể quan sát:

```powershell
# Phiên bản và PID của chính phiên PowerShell
$PSVersionTable.PSVersion
$PID

# Thông tin tiến trình PowerShell hiện tại
Get-Process -Id $PID | Select-Object Id, ProcessName, Path

# Biến môi trường, nếu được đặt
Write-Output "SHELL environment: $env:SHELL"
```

`$PID` là biến tự động của PowerShell cho biết PID tiến trình đang chạy PowerShell. `$PSVersionTable` mô tả phiên bản PowerShell; `Get-Process` có thể xác nhận tên tiến trình như `powershell` hoặc `pwsh` và đường dẫn nếu hệ thống cho phép đọc.

**Quan trọng với Windows:** `$env:SHELL` có thể không tồn tại. PowerShell có `$SHELL` là cách viết tên **biến PowerShell thông thường** nếu người dùng tự đặt, nhưng nó không phải biến tự động chuẩn để xác định shell hiện tại. Đừng thay `$PSVersionTable` hoặc `$PID` bằng `$SHELL` để đoán shell.

Trên Windows còn có biến môi trường `ComSpec` thường chỉ tới `cmd.exe`:

```powershell
Write-Output "ComSpec: $env:ComSpec"
Get-Process -Id $PID | Select-Object Id, ProcessName
```

Nếu `ComSpec` trỏ đến `cmd.exe` trong khi kết quả tiến trình là `pwsh`, hai kết quả hoàn toàn có thể đúng. `ComSpec` **không định danh shell tương tác hiện tại**.

## 5. Thí nghiệm: biến `SHELL` có thể không phản ánh chương trình thực thi

Thí nghiệm dưới đây dùng **Bash** và chỉ tạm đặt biến môi trường cho một tiến trình con. Nó không sửa shell mặc định của tài khoản, không sửa tệp cấu hình và không yêu cầu quyền quản trị.

```bash
printf 'Truoc khi goi Bash con: SHELL=%s\n' "$SHELL"

SHELL=/duong-dan/khong-ton-tai bash --noprofile --norc -c '
  printf "Trong tien trinh con: SHELL=%s\n" "$SHELL"
  printf "Trong tien trinh con: BASH_VERSION=%s\n" "$BASH_VERSION"
  printf "Trong tien trinh con: BASHPID=%s\n" "$BASHPID"
'

printf 'Sau khi Bash con ket thuc: SHELL=%s\n' "$SHELL"
```

Ở tiến trình con, `SHELL` in ra `/duong-dan/khong-ton-tai`, nhưng `BASH_VERSION` vẫn thể hiện Bash đang thực thi. Đường dẫn giả cố tình **không cần tồn tại**: lệnh được thực thi là `bash`, do cơ chế tìm lệnh của môi trường hiện tại xác định. Giá trị `SHELL=...` chỉ là dữ liệu được gán cho tiến trình đó.

Các điểm cần quan sát:

1. **Cú pháp chỉ định môi trường tạm thời:** Trong Bash, `NAME=value command` áp dụng giá trị `NAME` cho lệnh được gọi. Đây là cách gán có phạm vi cho câu lệnh, không làm biến `SHELL` của shell cha đổi theo.
2. **Chương trình được chạy:** `bash` là lệnh ở vị trí thực thi, còn `SHELL` chỉ là tên biến được truyền vào.
3. **Kế thừa không đồng nghĩa xác thực:** Một giá trị môi trường có thể sai, cũ hoặc do ứng dụng tự đặt.

Bạn có thể kiểm tra thêm một trường hợp khác, khi máy **đã cài Zsh**:

```bash
if command -v zsh >/dev/null 2>&1; then
  zsh -f -c 'print -r -- "ZSH_VERSION=$ZSH_VERSION; SHELL=$SHELL"'
else
  printf 'Khong co zsh trong PATH; bo qua thu nghiem.\n'
fi
```

Việc chạy Zsh làm thay đổi trình thông dịch của đoạn lệnh con, nhưng giá trị `SHELL` có thể vẫn là giá trị nhận từ môi trường. Khởi tạo cấu hình ở mỗi hệ thống có thể thay đổi môi trường, nên không có bảo đảm `SHELL` luôn giữ nguyên trong mọi cách chạy Zsh.

## 6. Vì sao chỉ dùng `echo "$0"` vẫn chưa đủ?

Trong shell tương tác, `$0` thường có thể gợi ý tên shell, ví dụ `bash`, `-bash` hoặc `zsh`. Nhưng nó không phải “câu lệnh chuẩn xác tuyệt đối để tìm đường dẫn shell đang chạy”.

**Trường hợp 1 — Khi chạy script:** Với Bash script `report.sh`, `$0` thường là cách script được gọi (chẳng hạn `./report.sh`), chứ không phải chuỗi `bash`.

**Trường hợp 2 — Khi dùng `-c`:** Người gọi có thể cung cấp tên cho `$0`:

```bash
bash -c 'printf "BASH_VERSION=%s; argv0=%s\n" "$BASH_VERSION" "$0"' ten-tu-dat
```

Ví dụ này chạy Bash nhưng `$0` được đặt thành `ten-tu-dat`.

**Trường hợp 3 — Login shell:** Một số shell có thể thêm tiền tố `-` vào `argv[0]` để biểu thị cách khởi chạy dạng login shell. Đây là dấu hiệu theo quy ước, không thể dùng một mình để chứng minh tài khoản đã xác thực theo cơ chế nào.

**Trường hợp 4 — Tiến trình con:** Nếu đang đọc thông tin trong một script hoặc command substitution, thông tin bạn nhận có thể thuộc **script hoặc subshell**, chứ không phải tiến trình terminal tương tác mà bạn tưởng mình đang kiểm tra.

Khi cần xác định để debug, nên **kết hợp** nhiều nguồn: phiên bản/biến nội tại của shell, PID, thông tin tiến trình, câu lệnh khởi chạy và bối cảnh terminal/IDE.

## 7. Shell nào thực sự chạy một script?

Khi một script được thực thi, **trình thông dịch được gọi để chạy script** mới quyết định phần lớn cú pháp được hiểu như thế nào; `SHELL` không tự chọn trình thông dịch.

| Cách khởi chạy | Điều quyết định trình thông dịch |
| --- | --- |
| `bash check.sh` | Chương trình `bash` được gọi trực tiếp, bất kể `SHELL` đang có giá trị nào. |
| `sh check.sh` | Chương trình mang tên `sh` được gọi trực tiếp; có thể là Dash, Bash ở chế độ tương thích, hoặc shell khác tùy hệ thống. |
| `zsh check.zsh` | Chương trình `zsh`, nếu được cài và tìm thấy. |
| `./check.sh` trên Unix-like | Khi tệp có quyền thực thi và shebang phù hợp, hệ thống sử dụng trình thông dịch mà shebang chỉ định; cách xử lý tệp không có shebang còn tùy trình gọi. |
| `pwsh -File check.ps1` | PowerShell 7+ khi `pwsh` được cài và gọi thành công. |
| `powershell.exe -File check.ps1` | Windows PowerShell (thường 5.1 trên Windows có sẵn chương trình này). |

Ví dụ script dành cho Bash:

```bash
#!/usr/bin/env bash

printf 'Interpreter Bash version: %s\n' "$BASH_VERSION"
printf 'SHELL from environment: %s\n' "$SHELL"
```

Dòng `#!/usr/bin/env bash` là **shebang**. Trên các hệ hỗ trợ cơ chế này, khi tệp được thực thi trực tiếp, `env` sẽ tìm `bash` theo `PATH`. Sự lựa chọn này **phụ thuộc PATH**, vì vậy trong môi trường cần kiểm soát nghiêm ngặt chương trình được gọi, có thể cần đường dẫn tuyệt đối đã được xác minh. Nếu chạy `sh check.sh`, chính `sh` là trình thông dịch được gọi; shebang không biến lệnh đó thành `bash`.

Đối với PowerShell, phần mở rộng `.ps1` là quy ước của script PowerShell, nhưng việc tệp được chạy hay không còn phụ thuộc cách gọi, chính sách thực thi và cấu hình nền tảng. `SHELL` không thay thế được quyết định đó.

### Không chọn cú pháp bằng cách nhìn `SHELL`

Đây là cách dễ gây lỗi:

```text
Nếu SHELL chứa "/bin/bash" thì giả định mọi dòng lệnh hiện tại là Bash.
```

Giả định này hỏng ngay khi người dùng mở Zsh bên trong Bash, IDE khởi chạy shell khác, hoặc script được gọi rõ bằng `sh` hay `pwsh`. Thay vào đó, hãy xác định **trình thông dịch mục tiêu** và viết cú pháp phù hợp với nó; với script, khai báo và gọi trình thông dịch nhất quán.

## 8. Các tình huống gây nhầm lẫn phổ biến

| Tình huống | Có thể thấy | Cách hiểu đúng |
| --- | --- | --- |
| Tài khoản dùng Zsh làm login shell, người dùng gọi `bash` | `SHELL=/bin/zsh` nhưng `BASH_VERSION` tồn tại. | Biến môi trường ghi nhận cấu hình/kế thừa; tiến trình mới là Bash. |
| Chạy `bash -c '...'` trong phiên Zsh | Shell tương tác là Zsh; đoạn `-c` chạy bằng Bash. | Cần phân biệt shell cha với shell thực thi đoạn lệnh con. |
| Chạy `sh script.sh` dù `SHELL=/bin/bash` | Script có thể không chấp nhận tính năng chỉ dành cho Bash. | `sh` được gọi trực tiếp và quyết định ngôn ngữ script. |
| Mở Windows Terminal với profile PowerShell | `ComSpec` có thể vẫn chỉ tới `cmd.exe`. | `ComSpec` không có nghĩa PowerShell đã chuyển thành CMD. |
| Mở shell qua VS Code, SSH, container hoặc WSL | Giá trị `SHELL` và shell thực tế có thể khác nhau. | Trình khởi chạy, phiên từ xa và cấu hình bên trong môi trường đều có tác động. |
| Thay shell mặc định của tài khoản nhưng chưa đăng nhập lại | `SHELL` hoặc shell đang chạy vẫn phản ánh phiên cũ. | Phiên hiện tại không tự động chuyển chương trình sau khi thay cấu hình tài khoản. |
| Chạy `exec bash` từ một shell Unix-like | Tiến trình có thể giữ nguyên PID nhưng đổi chương trình thực thi. | Cùng PID không bảo đảm chương trình ban đầu còn chạy. |

Với `exec`, shell có thể **thay thế chính tiến trình của mình** bằng chương trình khác. Đây là ví dụ cho thấy PID là danh tính của tiến trình, nhưng tệp thực thi đang gắn với PID đó vẫn có thể thay đổi trong vòng đời tiến trình.

## 9. Quy trình chẩn đoán nhanh khi thông tin không khớp

Giả sử bạn gõ cú pháp Bash nhưng nhận lỗi, trong khi `echo "$SHELL"` in ra `/bin/bash`. Hãy kiểm tra từng lớp:

1. **Bối cảnh:** Bạn đang gõ trong terminal tương tác, chạy script, task của IDE, container hay phiên SSH? Thư mục và máy đích có đúng như bạn nghĩ không?
2. **Môi trường:** Trên Bash/Zsh, kiểm tra `SHELL`, nhưng chỉ xem đó là một giá trị cấu hình.
3. **Tiến trình/trình thông dịch:** Trong Bash dùng `$BASH_VERSION`, `$BASHPID` và `ps`; trong PowerShell dùng `$PSVersionTable`, `$PID` và `Get-Process`. Đối với shell khác, dùng công cụ phù hợp với chính shell đó.
4. **Cách lệnh được gọi:** Kiểm tra bạn đã chạy `bash script.sh`, `sh script.sh`, `pwsh -File script.ps1` hay chạy tệp trực tiếp. Đây là nơi xác định script được diễn giải bởi chương trình nào.
5. **Cú pháp và công cụ:** Xem biến, quoting, pipeline, expansion và lệnh nội bộ có thuộc shell hiện tại không. Khi gọi chương trình theo tên, kiểm tra `PATH` hoặc công cụ tìm lệnh như `command -v` / `Get-Command`.
6. **Kết quả:** Đọc stderr, mã thoát và log đúng chương trình. Một lệnh thất bại có thể do tệp, quyền, đường dẫn hoặc môi trường, không nhất thiết do shell.

Trong Bash, bộ kiểm tra tối thiểu chủ yếu để quan sát:

```bash
printf 'SHELL=%s\n' "${SHELL-<unset>}"
printf 'argv0=%s\n' "$0"
printf 'Bash=%s; BASHPID=%s\n' "$BASH_VERSION" "$BASHPID"
ps -p "$BASHPID" -o pid=,ppid=,comm=,args=
```

Trong PowerShell:

```powershell
Write-Output "Environment SHELL = $env:SHELL"
Write-Output "PowerShell version = $($PSVersionTable.PSVersion)"
Get-Process -Id $PID | Select-Object Id, ProcessName, Path
```

Các lệnh trên phục vụ việc **quan sát**. Không cần thay `PATH`, sửa cấu hình khởi động hoặc chuyển login shell chỉ để kiểm tra vấn đề.

## 10. Lưu ý khi tự động hóa và bảo mật

Trong script, CI/CD và môi trường nhiều người dùng, việc đoán trình thông dịch từ `SHELL` tạo ra rủi ro đáng tránh:

- **Chỉ định shell rõ ràng:** Chọn `bash`, `sh`, `pwsh` hoặc đường dẫn thông dịch phù hợp; ghi rõ môi trường đích trong tài liệu dự án và cấu hình CI.
- **Không xem biến môi trường là nguồn tin cậy về chương trình:** `SHELL` và `PATH` có thể được tiến trình khác sửa. Với tác vụ nhạy cảm, xác minh chương trình thực sự được gọi và dùng đường dẫn/nguồn triển khai đáng tin cậy.
- **Phân biệt biến shell và biến môi trường:** Trong Bash, không phải mọi biến shell đều tự động được truyền cho tiến trình con; `export` (hoặc gán biến ngay trước lệnh) quyết định việc đưa giá trị vào môi trường. Trong PowerShell, truy cập biến môi trường qua `$env:NAME`.
- **Đặt đúng kỳ vọng về phiên tương tác:** Shell chạy theo script không tương tác có thể đọc tệp khởi tạo khác hoặc không đọc cùng các tệp với shell tương tác; alias, function và biến có thể khác.
- **Tách dữ liệu khỏi cú pháp lệnh:** Đường dẫn, tên tệp và giá trị biến từ người dùng nên được truyền bằng quoting/cách truyền đối số phù hợp; không ghép chuỗi đầu vào chưa tin cậy vào `eval` hoặc `Invoke-Expression`.

Đối với pipeline xử lý tệp hoặc triển khai ứng dụng, xác định đúng shell ngay từ đầu giúp kiểm soát quoting, biến môi trường, luồng stdout/stderr và mã thoát, tránh lỗi chỉ xuất hiện khi chuyển từ máy phát triển sang máy CI.

## 11. Bài tập thực hành

### Bài 1 — Diễn giải kết quả

Một phiên trên máy Unix-like trả về:

```text
SHELL=/bin/zsh
argv0=bash
Bash=5.x
```

**Câu hỏi:** Người dùng đang làm việc với shell nào? Vì sao biến `SHELL` khác?

**Đáp án gợi ý:** Đoạn lệnh đang được Bash thực thi, thể hiện qua `BASH_VERSION` và `argv0` trong bối cảnh tương tác. `SHELL=/bin/zsh` có thể phản ánh login shell của tài khoản hoặc môi trường được kế thừa; không đủ để kết luận tiến trình hiện tại là Zsh.

### Bài 2 — Phân tích script

Một tệp dùng cú pháp riêng của Bash nhưng được gọi bằng `sh script.sh`. Máy có `SHELL=/bin/bash`.

**Câu hỏi:** Vì sao script vẫn có thể lỗi? Cần thay đổi cách chạy thế nào?

**Đáp án gợi ý:** `sh` là trình thông dịch thực sự được gọi; nó có thể không hỗ trợ cú pháp riêng của Bash. Nếu script cần Bash, dùng `bash script.sh` hoặc, khi chạy trực tiếp trên hệ phù hợp, khai báo shebang Bash và quyền thực thi cần thiết.

### Bài 3 — Kiểm tra PowerShell

Trong PowerShell, `$env:ComSpec` là `C:\Windows\System32\cmd.exe`, còn `(Get-Process -Id $PID).ProcessName` là `pwsh`.

**Câu hỏi:** Kết luận nào hợp lý?

**Đáp án gợi ý:** Tiến trình PowerShell đang chạy là `pwsh`. `ComSpec` mô tả một đường dẫn liên quan đến CMD trong môi trường Windows, không khẳng định CMD là shell hiện tại.

### Bài 4 — Kiểm tra giá trị không đáng tin

Thực hiện thí nghiệm đặt `SHELL=/duong-dan/khong-ton-tai` cho Bash con trong phần 5.

**Câu hỏi:** Vì sao Bash vẫn chạy được dù đường dẫn trong `SHELL` không tồn tại? Giá trị đó có làm đổi shell của tài khoản không?

**Đáp án gợi ý:** Chương trình được gọi là `bash`, độc lập với giá trị `SHELL` đã gán. Gán biến môi trường tạm thời cho lệnh con không sửa shell đăng nhập của tài khoản hoặc biến của shell cha.

### Bài 5 — Chọn công cụ kiểm tra

Bạn nhận lỗi cú pháp ở một bước CI. Người viết script khẳng định “đã đúng Bash, vì `echo "$SHELL"` cho ra `/bin/bash`”.

**Câu hỏi:** Cần xem thêm những thông tin gì?

**Đáp án gợi ý:** Kiểm tra cấu hình shell của bước CI, lệnh khởi chạy script, shebang nếu chạy trực tiếp, shell thực sự đang chạy, phiên bản công cụ và phần lỗi cụ thể. `SHELL` chỉ là một biến môi trường nên không đủ chứng minh script được Bash diễn giải.

## 12. Ghi nhớ

`SHELL` thường là **thông tin môi trường về shell đăng nhập hoặc shell được ưu tiên**, còn shell đang chạy là **tiến trình thực tế** xử lý lệnh. Biến môi trường có thể được kế thừa hoặc gán lại mà không làm thay đổi chương trình đang thực thi. Muốn xác định trình thông dịch, hãy dựa vào **cách lệnh được gọi**, biến nội tại của shell và thông tin tiến trình tương ứng. Thói quen này là nền tảng để chọn cú pháp đúng, xử lý đường dẫn, quoting, `PATH`, pipeline và mã thoát khi viết script tự động hóa.
