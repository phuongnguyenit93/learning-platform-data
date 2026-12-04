# Nhận diện shell thực tế và phiên bản đang dùng

Khi mở Terminal, Windows Terminal, một terminal tích hợp trong IDE hoặc kết nối SSH, ta thường nhìn thấy một dấu nhắc lệnh và bắt đầu gõ lệnh. Nhưng tên ứng dụng mở cửa sổ **không nhất thiết là tên shell** đang diễn giải lệnh. Muốn chọn đúng cú pháp, script và cách xử lý lỗi, trước tiên phải xác định được **shell thực sự chạy trong phiên hiện tại** và **phiên bản của chính shell đó**.

Trong chương **Phiên làm việc**, bài này xây dựng một quy trình kiểm tra có thể áp dụng khi làm việc với Bash, Zsh, PowerShell và Command Prompt (CMD). Đây là nền tảng để sử dụng chính xác đường dẫn, quoting, biến môi trường, chuyển hướng đầu vào/đầu ra, pipeline và mã thoát trong các bài sau.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt **terminal**, **shell**, **hệ điều hành** và **chương trình đang chạy trong shell**.
- Nhận diện shell của phiên hiện tại bằng dấu hiệu bên trong tiến trình, thay vì dựa vào giao diện hoặc biến môi trường dễ gây hiểu lầm.
- Kiểm tra phiên bản Bash, Zsh, PowerShell; hiểu giới hạn khi hỏi “phiên bản CMD”.
- Phân biệt **shell đang chạy** với **shell được cài đặt hoặc được cấu hình làm mặc định**.
- Kiểm tra lại khi chạy shell lồng nhau, script, SSH, WSL hoặc container.

## 2. Phiên terminal gồm những lớp nào?

Một phiên làm việc thường có chuỗi quan hệ sau:

```text
Ứng dụng terminal / terminal của IDE
              │
              ▼
     Tiến trình shell hiện tại
       (bash / zsh / pwsh / cmd)
              │
              ▼
       Lệnh hoặc chương trình
      (git, python, ssh, ...)
```

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Terminal** | Nhận phím, hiển thị chữ và kết quả | Windows Terminal, Terminal.app, terminal VS Code |
| **Shell** | Đọc, phân tích cú pháp, thực thi lệnh và script | Bash, Zsh, PowerShell, CMD |
| **Hệ điều hành / môi trường** | Cung cấp tiến trình, tệp, quyền và API | Linux, macOS, Windows, WSL |
| **Chương trình con** | Công việc được shell gọi ra | `git`, `node`, `python`, `curl` |

Ví dụ, một cửa sổ Windows Terminal có thể chạy `pwsh.exe`, sau đó người dùng vào WSL để chạy Bash. Khi đó “Windows Terminal” vẫn là ứng dụng hiển thị, nhưng lệnh tiếp theo lại được Bash giải thích. Tên tab, biểu tượng hoặc dấu nhắc lệnh chỉ là gợi ý, không phải bằng chứng chắc chắn.

**Tại sao cần xác định đúng?** Cú pháp truy cập biến môi trường khác nhau rõ rệt:

```bash
# Bash hoặc Zsh
printf '%s\n' "$PATH"
```

```powershell
# PowerShell
$env:PATH
```

```bat
REM Command Prompt (CMD)
echo %PATH%
```

Sao chép nhầm cú pháp có thể khiến biến không được mở rộng, đường dẫn bị phân tích sai hoặc script không hoạt động.

## 3. Nhận diện phiên Bash đang chạy

Trong **một phiên Bash**, chạy lần lượt:

```bash
# Phiên bản của chính Bash đang diễn giải lệnh này
printf 'Bash hiện tại: %s\n' "$BASH_VERSION"

# Tên mà shell nhận khi được khởi động
printf 'Tên khởi chạy: %s\n' "$0"

# Tên tiến trình có PID của shell này (Linux/macOS có lệnh ps)
ps -p "$$" -o pid= -o comm=
```

Ý nghĩa của ba cách kiểm tra:

1. **`$BASH_VERSION`** là biến đặc biệt do Bash cung cấp trong phiên đang chạy. Nếu hiển thị chuỗi phiên bản, đó là bằng chứng trực tiếp rằng lệnh hiện được Bash diễn giải. Có thể dùng `${BASH_VERSINFO[0]}` và `${BASH_VERSINFO[1]}` khi script cần so sánh phiên bản chính và phụ.
2. **`$0`** cho biết cách shell hoặc script được gọi. Trong shell tương tác nó có thể là `bash`, `/bin/bash`, `-bash`; dấu `-` ở đầu thường biểu thị login shell. Trong **script**, `$0` thường là tên/đường dẫn script, nên không thể luôn dùng nó để xác định shell.
3. **`$$`** là PID mà Bash gán cho shell; `ps` tra tiến trình theo PID. Đây là phép đối chiếu hữu ích khi cần xem tên tiến trình. Tên tiến trình không luôn thể hiện đường dẫn thực và có thể khác với cách chương trình được gọi.

Muốn tìm tệp thực thi của **tiến trình Bash hiện tại** trên Linux có hệ thống `/proc`, có thể dùng:

```bash
readlink /proc/$$/exe
```

Đường dẫn `/proc/$$/exe` là đặc trưng của Linux, **không dùng nguyên xi trên macOS** và có thể không sẵn trong container tối giản. Đây là cách kiểm tra sâu khi cần, không phải bước bắt buộc.

### Cạm bẫy: `$SHELL` và `bash --version`

```bash
printf 'Shell mặc định khai báo: %s\n' "$SHELL"
bash --version
```

- **`$SHELL`** thường là shell đăng nhập mặc định của tài khoản, có thể vẫn là `/bin/zsh` dù bạn vừa chạy `bash` lồng trong phiên đó. Biến này **không chứng minh** shell hiện tại.
- **`bash --version`** chạy hoặc tra phiên bản của chương trình `bash` tìm thấy qua cơ chế gọi lệnh (thường là `PATH`). Nếu phiên hiện tại là Zsh nhưng máy có cài Bash, lệnh này vẫn có thể in phiên bản Bash. Nó **không chứng minh** bạn đang ở trong Bash.

Vì thế, nếu câu hỏi là “phiên đang diễn giải lệnh này là gì?”, hãy ưu tiên `$BASH_VERSION` và thông tin tiến trình; nếu câu hỏi là “máy có cài Bash nào?”, `bash --version` mới là phép kiểm tra phù hợp.

## 4. Khi phiên hiện tại là Zsh hoặc một shell Unix khác

**Zsh** cung cấp biến phiên bản riêng:

```zsh
print -r -- "Zsh hiện tại: $ZSH_VERSION"
print -r -- "Tên khởi chạy: $0"
ps -p $$ -o comm=
```

Giống Bash, `$0` chỉ mang tính tham khảo. `zsh --version` trả về phiên bản chương trình Zsh được gọi, chứ không tự xác nhận rằng phiên hiện tại là Zsh. Trên nhiều máy macOS, shell mặc định của tài khoản là Zsh, nhưng bạn vẫn có thể mở Bash trong cùng ứng dụng Terminal.

Với shell tối giản như `sh`/`dash`, không nhất thiết tồn tại biến phiên bản chuẩn tương đương `$BASH_VERSION` hay `$ZSH_VERSION`. Lệnh tương thích POSIX sau thường giúp quan sát tiến trình trên Unix:

```sh
printf 'Cách gọi shell/script: %s\n' "$0"
ps -p "$$" -o comm=
```

Lưu ý: `sh` có thể là một liên kết đến nhiều chương trình khác nhau tùy hệ điều hành. Không suy ra “đang chạy Bash” chỉ vì script được chạy bằng `sh` hoặc file thực thi `sh` tồn tại. Nếu cần xác định phiên bản chính xác, hãy xác minh chương trình đích sau khi biết triển khai `sh` đang sử dụng.

## 5. Nhận diện PowerShell và phiên bản engine

Trong **PowerShell**, bộ kiểm tra ưu tiên là:

```powershell
# Phiên bản engine PowerShell của phiên hiện tại
$PSVersionTable.PSVersion

# Dòng sản phẩm/kiểu tương thích: Desktop hoặc Core
$PSVersionTable.PSEdition

# Thư mục cài PowerShell đang dùng
$PSHOME

# Tiến trình lưu trữ phiên này
Get-Process -Id $PID | Select-Object ProcessName, Path
```

`$PSVersionTable` là thông tin do **engine của PowerShell hiện tại** cung cấp. Trường `PSVersion` là nguồn thích hợp khi một lệnh hoặc module yêu cầu “PowerShell phiên bản bao nhiêu?”. Có thể dùng dạng ngắn để lấy chuỗi phiên bản:

```powershell
$PSVersionTable.PSVersion.ToString()
```

Phân biệt hai trường hợp thường gặp trên Windows:

| Dòng PowerShell | Tên chương trình thường thấy | `PSEdition` | Ghi chú |
| --- | --- | --- | --- |
| Windows PowerShell 5.1 | `powershell.exe` | `Desktop` | Dòng tích hợp với Windows truyền thống |
| PowerShell hiện đại (6 trở lên, thường là 7+) | `pwsh.exe` | `Core` | Có trên Windows, Linux, macOS |

`$PID` là biến tự động chỉ PID của tiến trình lưu trữ PowerShell. Trong một số môi trường nhúng, tên tiến trình có thể khác `pwsh` hay `powershell`; lúc đó `$PSVersionTable.PSVersion` vẫn là câu trả lời đáng tin cậy về **phiên bản engine**. Trường `Path` cũng có thể không khả dụng khi hệ điều hành giới hạn truy cập tiến trình.

Các lệnh sau trả lời **câu hỏi khác**:

```powershell
# Những lệnh/chương trình PowerShell có thể được tìm thấy qua PATH
Get-Command pwsh, powershell -ErrorAction SilentlyContinue |
    Select-Object Name, Source

# Tên của host đang cung cấp phiên tương tác
$Host.Name
```

`Get-Command` giúp tìm chương trình có thể gọi tiếp; `$Host.Name` mô tả host (ví dụ ConsoleHost), không thay thế `PSVersion`. `Get-Host` cũng có thông tin host và không nên được xem là phép xác định phiên bản engine chính xác hơn `$PSVersionTable`.

## 6. Trường hợp Command Prompt (`cmd.exe`)

CMD không có biến phiên bản shell tương đương `$PSVersionTable.PSVersion`. Khi đã ở **Command Prompt**, có thể kiểm tra:

```bat
REM Dòng lệnh được dùng để khởi động tiến trình CMD hiện tại
echo %CMDCMDLINE%

REM Đường dẫn trình thông dịch lệnh mặc định được khai báo
echo %ComSpec%

REM Phiên bản hệ điều hành Windows (không phải phiên bản CMD)
ver
```

`%CMDCMDLINE%` có ích để đối chiếu một phiên `cmd.exe` đang chạy. `%ComSpec%` thường trỏ tới `cmd.exe` mặc định của hệ thống, nhưng **không phải bằng chứng tuyệt đối** về tệp thực thi của tiến trình đang chạy. Đặc biệt, `ver` cho biết **phiên bản Windows**, không phải số phiên bản độc lập của CMD.

Nếu cần kiểm tra phiên bản **tệp `cmd.exe` trên đĩa**, bạn có thể mở PowerShell và truy vấn thuộc tính tệp, ví dụ:

```powershell
(Get-Item $env:ComSpec).VersionInfo.FileVersion
```

Kết quả trên thuộc tệp được `ComSpec` khai báo; không mặc nhiên chứng minh đó chính là binary của mọi tiến trình CMD hiện có.

## 7. Cùng một máy, nhiều phiên shell

Hãy xét tình huống minh họa:

```text
Terminal (giao diện)
└── zsh (shell ban đầu)
    └── bash (gõ lệnh bash)
        └── pwsh (gõ lệnh pwsh, nếu đã cài)
```

Mỗi lần mở một shell lồng nhau, **shell mới là nơi diễn giải lệnh tiếp theo**. Biến `$SHELL` và nhãn tab có thể vẫn nói về phiên ban đầu. Sau khi thoát khỏi shell lồng nhau bằng `exit`, bạn quay lại shell cha; nếu `exit` ở shell ngoài cùng thì phiên terminal có thể kết thúc.

Để kiểm tra loại **phiên Bash**, chạy trong Bash:

```bash
# Có tương tác trực tiếp với người dùng không?
if [[ $- == *i* ]]; then
  printf 'Phiên tương tác\n'
else
  printf 'Phiên không tương tác\n'
fi

# Có được khởi động như login shell không?
if shopt -q login_shell; then
  printf 'Login shell\n'
else
  printf 'Non-login shell\n'
fi
```

**Interactive** và **login** là hai thuộc tính riêng: một shell có thể tương tác nhưng không phải login shell, hoặc là login shell khi chạy lệnh tự động. Sự phân biệt này có tác động đến việc nạp cấu hình (chẳng hạn `.bashrc` và các tệp profile), biến môi trường và `PATH`; đừng suy ra thuộc tính phiên chỉ từ cửa sổ terminal.

### Khi đi qua SSH, WSL, container và IDE

- **SSH:** Sau khi đăng nhập vào máy từ xa, phải chạy lệnh kiểm tra trên **phiên ở máy từ xa**. Phiên bản Bash trên laptop không đại diện cho phiên bản Bash của server.
- **WSL:** Dù cửa sổ chạy trên Windows, các lệnh bên trong WSL được shell Linux xử lý. `uname` có thể xác nhận lớp hệ điều hành, nhưng không cho biết phiên bản shell.
- **Container:** Container có thể chỉ cài `sh`/`ash` và không có Bash hay `ps`. Hãy dựa vào biến shell có mặt và công cụ sẵn có, không giả định môi trường container giống máy chủ.
- **Terminal tích hợp IDE:** Hồ sơ terminal có thể khởi động PowerShell, Bash, Zsh hoặc CMD. Nếu task/script mở shell phụ, hãy kiểm tra lại ngay trong tác vụ đó.

Trong một script, xác định rõ interpreter ngay từ cách gọi hoặc dòng shebang. Ví dụ `#!/usr/bin/env bash` yêu cầu tìm Bash qua `PATH`; `#!/bin/sh` yêu cầu shell tương thích `sh`. Với script được gọi bằng `sh file.sh`, chương trình `sh` được yêu cầu diễn giải file cho dù shebang trong file ghi Bash. Tránh dùng tính năng chỉ Bash khi shell chạy thật là `sh`.

## 8. Quy trình kiểm tra nhanh trước khi chạy script

Khi nhận một terminal lạ, bạn có thể làm theo trình tự sau:

1. **Xác định mục tiêu:** Bạn muốn biết shell *hiện tại*, shell *mặc định* hay một shell *đã cài*? Ba câu hỏi cần phép kiểm tra khác nhau.
2. **Dùng biến/đối tượng do shell hiện tại cung cấp:** Trong Bash xem `$BASH_VERSION`; trong Zsh xem `$ZSH_VERSION`; trong PowerShell xem `$PSVersionTable.PSVersion`.
3. **Đối chiếu tiến trình nếu cần:** Unix dùng `ps -p "$$" -o comm=` (nếu có `ps`); PowerShell dùng `Get-Process -Id $PID`.
4. **Kiểm tra phiên bản ở đúng môi trường thực thi:** Mở SSH, WSL, container hoặc CI thì lặp lại phép kiểm tra ngay ở đó.
5. **Mới chọn cú pháp và chạy script:** Ví dụ, `[[ ... ]]` là cú pháp quen thuộc của Bash/Zsh nhưng không phải cú pháp POSIX `sh` chung; `$env:NAME` là cách truy cập biến môi trường trong PowerShell.

| Dấu hiệu hoặc lệnh | Trả lời đáng tin nhất cho câu hỏi nào? | Không nên suy ra |
| --- | --- | --- |
| `$BASH_VERSION` trong Bash | Phiên bản Bash đang diễn giải | Máy chỉ cài một bản Bash |
| `$ZSH_VERSION` trong Zsh | Phiên bản Zsh đang diễn giải | Shell mặc định của người dùng |
| `$PSVersionTable.PSVersion` trong PowerShell | Phiên bản engine PowerShell hiện tại | Phiên bản Windows |
| `ps -p "$$" -o comm=` trên Unix | Tên tiến trình gắn với PID shell | Đường dẫn binary chính xác trong mọi môi trường |
| `$SHELL`, `%ComSpec%` | Shell đăng nhập mặc định hoặc trình thông dịch mặc định được khai báo | Shell hiện tại chắc chắn trùng giá trị |
| `bash --version`, `zsh --version`, `pwsh --version` | Phiên bản chương trình vừa được gọi | Phiên trước đó đang chạy bằng shell ấy |
| `ver`, `uname`, `$TERM` | Thông tin Windows, Unix/kernel hoặc loại terminal | Phiên bản shell đang diễn giải |

## 9. Thực hành có hướng dẫn

**Bài 1 – Phân tích sự khác nhau giữa mặc định và hiện tại.** Trên một máy Unix có Zsh, mở Zsh rồi khởi chạy Bash bằng lệnh `bash`. Trong Bash, chạy:

```bash
printf 'default=%s\n' "$SHELL"
printf 'current=%s\n' "$BASH_VERSION"
printf 'called-as=%s\n' "$0"
```

**Câu hỏi:** Tại sao `default` vẫn có thể là `/bin/zsh` trong khi `current` báo phiên bản Bash?

**Đáp án gợi ý:** `$SHELL` phản ánh shell mặc định được khai báo; phiên con Bash đang thực thi lệnh và cung cấp `$BASH_VERSION`. Đây là hai thông tin khác nhau, không có mâu thuẫn.

**Bài 2 – Chọn đúng thông tin phiên bản trên Windows.** Mở PowerShell và chạy:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
Get-Process -Id $PID | Select-Object ProcessName
```

Sau đó, nếu Windows có cả `powershell.exe` và `pwsh.exe`, mở **mỗi chương trình thành một phiên riêng** và so sánh kết quả. **Đáp án gợi ý:** Phiên Windows PowerShell 5.1 thường báo `Desktop`; PowerShell 6+ thường báo `Core`. Cần dựa vào kết quả của phiên vừa mở, không dựa vào chương trình khác đang được cài.

**Bài 3 – Phát hiện kết luận sai.** Một đồng nghiệp mở Terminal rồi chạy `bash --version`, nhận được số phiên bản và kết luận: “Mọi lệnh tôi đang gõ đều được Bash xử lý.” Nhận định này đúng hay sai?

**Đáp án:** Chưa đủ cơ sở. Shell hiện tại có thể là Zsh hoặc PowerShell đang gọi một tiến trình Bash mới chỉ để in phiên bản. Cần kiểm tra bên trong phiên đang nhận lệnh hoặc nhìn vào tiến trình đang chạy.

## 10. Những lỗi hay gặp và cách xử lý

| Hiện tượng | Khả năng thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `$BASH_VERSION` rỗng hoặc in nguyên văn | Không phải Bash, hoặc đang ở cú pháp shell khác | Xác định tiến trình; thử cú pháp phù hợp với PowerShell/Zsh/CMD |
| `$SHELL` là `/bin/zsh` nhưng lệnh Bash vẫn chạy | Đang ở shell Bash lồng trong Zsh | Kiểm tra `$BASH_VERSION`, `$0`, tiến trình |
| `pwsh --version` báo bản mới nhưng `$PSVersionTable` báo 5.1 | Phiên hiện tại là Windows PowerShell; bản `pwsh` khác cũng được cài | Mở phiên `pwsh` rồi xem lại `$PSVersionTable` |
| `ver` trả số phiên bản nhưng chưa biết bản CMD | `ver` đang báo Windows | Xác định tiến trình CMD; tra thông tin tệp thực thi nếu thật sự cần |
| `ps` hoặc `/proc` không có | Hệ điều hành hoặc image tối giản không hỗ trợ cách kiểm tra đó | Dùng thông tin nội tại của shell và công cụ sẵn có |

**Ghi nhớ:** Để nhận diện shell thực tế, hãy lấy bằng chứng từ **phiên đang diễn giải lệnh**. Để kiểm tra phiên bản, hãy dùng thông tin do **engine của phiên ấy** cung cấp nếu có. Kiểm tra lại sau mỗi lần đổi phiên, kết nối máy khác hoặc đi vào môi trường chạy mới; đây là bước nhỏ giúp tránh nhiều lỗi về quoting, biến môi trường, pipeline và script.
