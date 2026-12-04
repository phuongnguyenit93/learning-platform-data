# Phân biệt môi trường hiện tại và cấu hình lưu lâu dài

## 1. Mục tiêu: biết thay đổi có hiệu lực ở đâu và trong bao lâu

Bạn đặt biến môi trường trong terminal:

```bash
export APP_MODE=development
```

Một chương trình khởi chạy từ terminal ấy thấy `APP_MODE=development`, nhưng sau khi đóng terminal rồi mở lại, biến có thể biến mất. Nếu thêm một dòng vào file cấu hình, phiên shell mới có thể nhận giá trị đó, trong khi tiến trình đã chạy từ trước vẫn giữ môi trường cũ. Hai hiện tượng này không mâu thuẫn: **môi trường đang chạy** và **cấu hình dành cho lần khởi tạo sau** là hai thứ khác nhau.

Bài học thuộc chương **Biến môi trường** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trong quá trình làm chủ shell, đường dẫn, quoting, luồng vào/ra, pipeline, mã thoát, cấu hình `PATH`, tiến trình và script Bash/PowerShell, phân biệt hai loại trạng thái giúp bạn tự động hóa công việc an toàn, dễ tái hiện và dễ chẩn đoán.

Sau bài học, bạn có thể:

- Giải thích môi trường của một tiến trình là gì, khi nào tiến trình con nhận bản sao và vì sao không thể mặc nhiên sửa ngược môi trường tiến trình cha.
- Phân biệt **biến shell**, **biến môi trường hiện tại**, **cấu hình khởi động shell** và **thiết lập môi trường lưu lâu dài của hệ điều hành**.
- Thay đổi và kiểm tra biến tạm thời bằng Bash hoặc PowerShell, đồng thời tránh tạo thay đổi ngoài phạm vi bài thực hành.
- Chọn vị trí cấu hình bền vững phù hợp trên Linux/macOS và Windows, có xét loại shell, phiên đăng nhập, dịch vụ hoặc tác vụ nền.
- Xử lý những lỗi phổ biến như “terminal mới không thấy biến”, “ứng dụng vẫn dùng `PATH` cũ”, “script chạy tương tác nhưng fail trong service/CI”.
- Nhận diện tác động bảo mật khi lưu đường dẫn, khóa truy cập hoặc bí mật vào biến môi trường và file profile.

## 2. Mô hình ba lớp: giá trị hiện tại, môi trường được kế thừa và cấu hình nguồn

Một biến môi trường là cặp **tên → giá trị** tồn tại trong môi trường của **một tiến trình**. Khi tạo tiến trình con, tiến trình cha thường truyền cho con một bản môi trường tại thời điểm khởi tạo; con có thể nhận bản đầy đủ, bản sửa đổi hoặc môi trường được chỉ định tường minh.

Ngược lại, một file profile hoặc cấu hình User/Machine trên Windows là **nguồn thiết lập trạng thái trong tương lai**. Việc ghi vào nguồn cấu hình đó không tự làm cho mọi tiến trình hiện hữu cập nhật giá trị trong bộ nhớ.

```mermaid
flowchart TD
    A["Cấu hình trên đĩa / thiết lập hệ điều hành"] -->|"được nạp khi khởi tạo phù hợp"| B["Shell hoặc ứng dụng cha"]
    B --> C["Môi trường đang tồn tại trong tiến trình cha"]
    C -->|"khi tạo tiến trình con"| D["Bản môi trường truyền cho tiến trình con"]
    D --> E["Ứng dụng con sử dụng hoặc sửa môi trường của nó"]
    E -. "thay đổi không tự quay ngược" .-> C
    A -. "ghi cấu hình không tự cập nhật" .-> C
    A -->|"phiên mới đọc cấu hình phù hợp"| F["Môi trường phiên mới"]
```

Một ví dụ theo thời gian:

1. Lúc 09:00, terminal A khởi động với `APP_MODE=dev`.
2. Lúc 09:05, người dùng lưu cấu hình mới `APP_MODE=test` vào một nguồn cấu hình.
3. Terminal A **thường vẫn** giữ `dev` nếu không tự tải lại hoặc sửa biến.
4. Terminal B được mở theo cơ chế có đọc thiết lập mới có thể nhận `test`.
5. Tiến trình con tạo từ terminal A lúc 09:10 có thể tiếp tục nhận `dev` nếu nó kế thừa môi trường của A.

Vì vậy, “đã lưu lâu dài” không đồng nghĩa với “đã áp dụng ngay mọi nơi”; “đã gán ở terminal” cũng không đồng nghĩa với “đã lưu cho lần mở lại”.

## 3. Bốn khái niệm dễ bị gọi chung là “biến môi trường”

| Khái niệm | Phạm vi thực tế | Có tự còn sau khi đóng shell? | Ví dụ |
|---|---|---|---|
| **Biến shell thông thường** | Trạng thái do một shell quản lý | Không | Bash `project='demo'`; PowerShell `$project = 'demo'` |
| **Biến môi trường của tiến trình hiện tại** | Môi trường tiến trình, có thể truyền cho tiến trình con | Không, nếu chỉ sửa trong bộ nhớ | Bash `export APP_MODE=test`; PowerShell `$env:APP_MODE='test'` |
| **Thiết lập trong file khởi động shell** | Lệnh được shell chạy khi chế độ khởi động thích hợp đọc file | Có, trên đĩa; tác dụng còn tùy file có được đọc không | Dòng `export ...` trong `~/.bashrc`; dòng `$env:...` trong PowerShell profile |
| **Cấu hình bền vững của hệ điều hành hoặc dịch vụ** | Nguồn thiết lập môi trường cho nhóm tiến trình/phiên theo cơ chế của nền tảng | Có, đến khi sửa/xóa | Windows User environment; cấu hình môi trường của service hoặc ứng dụng |

**Phân biệt “lưu lâu dài” với “được áp dụng toàn hệ thống”.** Một cấu hình được lưu trong file thuộc một tài khoản vẫn có thể chỉ được một shell hoặc một ứng dụng đọc. Tương tự, cấu hình User trong Windows không phải cấu hình Machine, và thay đổi vào Machine thường cần quyền phù hợp.

`PATH` là ví dụ quan trọng: đây vừa là biến môi trường của tiến trình, vừa là một thiết lập có thể được tạo từ nhiều nguồn lúc phiên bắt đầu. Giá trị `PATH` một tiến trình đang dùng mới quyết định nó tìm chương trình ở đâu tại thời điểm tra cứu; việc cập nhật file profile không tự sửa `PATH` của tiến trình đã chạy.

## 4. Bash: giá trị chỉ tồn tại trong phiên hiện tại

### 4.1. Biến thường và biến được export

```bash
project='lesson-08'
export APP_MODE='practice'

printf 'Biến shell: %s\n' "$project"
printf 'Biến môi trường: %s\n' "$APP_MODE"
```

Trong Bash, `project` chỉ là một biến shell thông thường; `APP_MODE` đã được đánh dấu `export` nên Bash đưa nó vào môi trường truyền cho chương trình con theo cơ chế thông thường.

Để quan sát tiến trình con một cách rõ ràng:

```bash
project='lesson-08'
export APP_MODE='practice'

bash -c 'printf "Con thấy APP_MODE=<%s>\n" "$APP_MODE"; printf "Con thấy project=<%s>\n" "${project-<không có>}"'
```

Dự kiến, Bash con thấy `APP_MODE=practice` nhưng không có `project`, trừ khi tên đó đã được export bởi một nguồn khác. Chỉ định một tên biến để kiểm tra an toàn hơn việc in toàn bộ môi trường, vì môi trường có thể chứa thông tin nhạy cảm.

Bạn có thể kiểm tra một biến môi trường cụ thể:

```bash
printenv APP_MODE
```

`printenv` có mặt trên nhiều hệ Unix nhưng không phải Bash builtin. Trong Bash, có thể xem biến export bằng `declare -p APP_MODE` hoặc danh sách thuộc tính export bằng `export -p`; tránh đưa danh sách đầy đủ vào log công khai.

### 4.2. Gán tạm cho một lần gọi, không sửa lâu dài phiên cha

Nếu chỉ muốn một lần chạy dùng giá trị cụ thể:

```bash
APP_MODE=test bash -c 'printf "Con dùng: %s\n" "$APP_MODE"'
```

Trong một lời gọi lệnh ngoài thông thường, phép gán đứng ngay trước tên lệnh đưa giá trị đó vào **môi trường của lần gọi**. Nó không cần thêm một dòng `export APP_MODE=test` vĩnh viễn ở shell cha.

Để tránh ảnh hưởng đến phiên hiện tại khi thực hành, cũng có thể dùng subshell:

```bash
(
  export APP_MODE='isolated'
  printf 'Bên trong: %s\n' "$APP_MODE"
)
printf 'Bên ngoài: %s\n' "${APP_MODE-<chưa đặt>}"
```

Nếu `APP_MODE` đã có trước đó ở shell cha, dòng cuối sẽ in **giá trị cũ**; nếu chưa có, nó in `<chưa đặt>`. Subshell nhận trạng thái ban đầu nhưng thay đổi biến của nó không tự quay về shell cha.

### 4.3. Xóa hoặc đổi biến ở phiên hiện tại

```bash
export LP_LESSON_MODE=demo
printf '%s\n' "$LP_LESSON_MODE"
unset LP_LESSON_MODE
```

`unset` loại bỏ biến khỏi Bash đang chạy; các tiến trình con được tạo **trước khi xóa** vẫn có bản môi trường của chúng. Một shell khác không bị thay đổi chỉ vì bạn gọi `unset` tại đây.

## 5. Bash: cấu hình khởi động chỉ được đọc trong ngữ cảnh phù hợp

Muốn một biến được thiết lập lại ở các phiên tương lai, bạn có thể đưa lệnh thiết lập vào file cấu hình shell **được shell thực sự đọc**. Với Bash, file được đọc phụ thuộc chế độ *login/non-login* và *interactive/non-interactive*.

| Chế độ Bash thường gặp | File cấu hình Bash hay đọc | Điều cần nhớ |
|---|---|---|
| Login shell | `/etc/profile`, rồi **file đầu tiên có thể đọc** trong `~/.bash_profile`, `~/.bash_login`, `~/.profile` | Không mặc định Bash đọc cả ba file người dùng |
| Interactive non-login shell | `~/.bashrc` | Nhiều terminal Linux thường mở loại phiên này |
| Non-interactive shell | Thường không đọc `~/.bashrc` theo cơ chế thông thường; có cơ chế `BASH_ENV` khi phù hợp | Script không nhất thiết thấy mọi alias/biến từ phiên tương tác |
| Bash với `--noprofile`/`--norc` | Bỏ qua những file tương ứng | Có ích khi xác minh phụ thuộc profile |

Bảng mô tả hành vi Bash phổ biến, còn cấu hình hệ điều hành, terminal, SSH hoặc bản phân phối có thể thêm các bước khởi tạo khác. Đặc biệt, shell login có thể **chủ động source `~/.bashrc` từ `~/.bash_profile`**, nhưng điều đó là do nội dung file profile, không phải quy tắc bắt buộc cho mọi máy.

### Ví dụ cấu hình cố định trong file người dùng

Nếu bạn quyết định một giá trị **không nhạy cảm** nên tồn tại trong mỗi Bash tương tác đọc `~/.bashrc`, có thể đặt dòng sau vào file đó sau khi kiểm tra nội dung:

```bash
# Ví dụ dòng cấu hình trong ~/.bashrc:
export LP_LESSON_THEME='light'
```

Dòng này là **nội dung dự kiến của file cấu hình**; việc nhìn thấy nó trong tài liệu không làm thay đổi hệ thống. Sau khi được lưu vào đúng file, các phiên Bash có đọc file ấy sẽ thực thi câu lệnh để thiết lập môi trường.

Trong một phiên đang mở, có thể chủ động nạp lại **file đã kiểm tra và tin cậy**:

```bash
if [[ -r ~/.bashrc ]]; then
  source ~/.bashrc
fi
```

`source` thực thi nội dung file **trong shell hiện tại**, nên có thể đổi biến, thư mục làm việc, alias, hàm hoặc tùy chọn. Nó không tự làm thay đổi môi trường của các ứng dụng khác đã chạy. Đồng thời, nếu profile thêm đường dẫn vào `PATH` bằng phép nối chuỗi không kiểm tra, mỗi lần `source` có thể làm `PATH` bị lặp mục.

### Khi nào không nên dùng `~/.bashrc`?

Nếu ứng dụng được khởi động bằng service manager, cron, container hoặc trình chạy CI, nó có thể không mở Bash tương tác và vì vậy không đọc `~/.bashrc`. Trong những trường hợp ấy, hãy cấu hình môi trường bằng **cơ chế của dịch vụ/tác vụ**, không dựa vào việc sửa profile để “mọi ứng dụng” đều thấy biến.

## 6. Linux và macOS: nơi cấu hình lâu dài phụ thuộc cách phiên được tạo

Không tồn tại một file duy nhất trên Unix được mọi chương trình đọc. Hãy xác định **ai tạo tiến trình** và **nguồn cấu hình nào được cơ chế đó nạp**.

| Trường hợp | Nguồn cấu hình có thể phù hợp | Giới hạn cần nhớ |
|---|---|---|
| Bash tương tác của một người dùng | `~/.bashrc` hoặc file login tương ứng | Chỉ áp dụng với Bash thực sự đọc file |
| Phiên đăng nhập người dùng | File login/profile hoặc cơ chế quản lý phiên của hệ điều hành | Cơ chế desktop/SSH có thể khác |
| Dịch vụ systemd | `Environment=`, `EnvironmentFile=` hoặc thiết lập của manager tương ứng | Không tự đọc `~/.bashrc` |
| Tác vụ cron | Môi trường khai báo trong crontab hoặc wrapper/script được chỉ định | Thường có môi trường tối giản |
| Container | Khai báo môi trường khi tạo container hoặc cấu hình trong hệ điều phối | Đổi file cấu hình bên ngoài không tự cập nhật container đã chạy |
| CI runner | Biến được khai báo trong cấu hình workflow/job/runner hoặc kho bí mật hỗ trợ | Biến chỉ có hiệu lực trong phạm vi job/step phù hợp |
| Ứng dụng GUI | Môi trường do trình quản lý phiên/launcher truyền | Không nhất thiết nhận biến được export ở terminal riêng |

### Một số điểm cần phân biệt trên Linux

Trên một số hệ Linux, `/etc/environment` được cơ chế đăng nhập/PAM đọc dưới dạng **danh sách gán biến**, không phải script Bash. Không đưa dòng `export VAR=...` hoặc kỳ vọng thay thế lệnh shell hoạt động ở đó; cách phân tích chính xác phụ thuộc thành phần đọc file.

Với systemd, đơn vị dịch vụ có thể khai báo:

```ini
[Service]
Environment="APP_MODE=production"
```

Đoạn trên chỉ minh họa một phần cấu hình **service unit**. Sau khi thay cấu hình của service thật, cần áp dụng quy trình quản lý service phù hợp (thường gồm việc nạp lại định nghĩa khi cần và khởi động lại service) để tiến trình dịch vụ mới nhận môi trường. Việc sửa unit không đổi môi trường một tiến trình service đang chạy.

Một số hệ systemd còn hỗ trợ file `environment.d` hoặc môi trường của user manager, với quy tắc và phạm vi riêng; chúng không đồng nhất với cách Bash đọc `.bashrc`.

**macOS cũng có nhiều trường hợp riêng:** shell mặc định ở các phiên bản macOS hiện đại thường là Zsh, không nhất thiết Bash. Terminal, ứng dụng GUI và dịch vụ `launchd` có thể nhận môi trường từ các nguồn khác nhau. Nếu đang dùng Zsh, đừng sao chép quy tắc `.bashrc` như thể nó là file khởi tạo của Zsh.

## 7. PowerShell: `$env:NAME` thay đổi môi trường tiến trình hiện tại

Trong PowerShell, cú pháp `$env:NAME` truy cập biến môi trường qua **Environment provider** của tiến trình PowerShell đang chạy.

```powershell
$env:LP_LESSON_MODE = 'practice'
Write-Output "Trong PowerShell: $env:LP_LESSON_MODE"
Get-Item Env:LP_LESSON_MODE
```

Một chương trình native hoặc phiên PowerShell con được tạo **sau đó** thường nhận giá trị này qua môi trường được kế thừa. Nhưng gán `$env:...` **không tự ghi** vào cấu hình User/Machine của Windows hoặc một file profile.

Có thể quan sát môi trường của tiến trình hiện tại bằng API .NET:

```powershell
[Environment]::GetEnvironmentVariable('LP_LESSON_MODE', 'Process')
```

Để xóa biến môi trường đang có:

```powershell
Remove-Item Env:LP_LESSON_MODE
```

Nếu trước đó biến có giá trị cần giữ lại, hãy lưu và khôi phục đúng giá trị trong bài thực hành. Không nên sử dụng tên chung như `PATH`, `TEMP` hoặc `HOME` để thử nghiệm phép xóa, vì các chương trình khác trong phiên có thể phụ thuộc vào chúng.

### Biến PowerShell thường khác biến môi trường

```powershell
$lessonMode = 'shell-state'
$env:LP_LESSON_MODE = 'process-environment'

Write-Output $lessonMode
Write-Output $env:LP_LESSON_MODE
```

`$lessonMode` là biến trong hệ thống scope của PowerShell; `$env:LP_LESSON_MODE` là biến môi trường tiến trình. Biến PowerShell thông thường không tự biến thành môi trường của executable mà bạn gọi.

Một điểm tinh tế: một **child scope PowerShell** (chẳng hạn một script block gọi bằng `& { }`) có thể có biến cục bộ riêng, nhưng nó vẫn chạy trong **cùng tiến trình PowerShell**, nên thao tác thay đổi `$env:...` trong child scope có thể vẫn còn sau khi khối kết thúc. **Scope biến PowerShell và ranh giới tiến trình là hai cơ chế khác nhau.**

## 8. Windows: cấu hình User/Machine lưu lâu dài khác Process

Windows có những phạm vi môi trường thường được nhắc đến:

| Phạm vi | Ý nghĩa | Ảnh hưởng sau khi thay đổi |
|---|---|---|
| **Process** | Môi trường của tiến trình đang chạy | Có thể tác động ngay đến lời gọi con từ tiến trình đó |
| **User** | Thiết lập môi trường được lưu cho tài khoản người dùng | Được dùng khi tạo những môi trường phiên/tiến trình phù hợp sau đó |
| **Machine** | Thiết lập môi trường mức máy | Đòi hỏi quyền và quy trình quản lý phù hợp; có thể tác động nhiều tài khoản trong các phiên tương lai |

Trong Windows PowerShell hoặc PowerShell 7 chạy **trên Windows**, .NET cung cấp các API đọc giá trị theo phạm vi:

```powershell
$name = 'LP_LESSON_MODE'
[Environment]::GetEnvironmentVariable($name, 'Process')
[Environment]::GetEnvironmentVariable($name, 'User')
[Environment]::GetEnvironmentVariable($name, 'Machine')
```

Ba giá trị này có thể **khác nhau**. Ví dụ, Process có thể đang là `practice` trong khi User là `production`, hoặc một trong các giá trị chưa tồn tại.

Nếu **chủ động muốn ghi giá trị không nhạy cảm và có thể xóa** vào cấu hình User trên Windows, có thể sử dụng:

```powershell
# Chỉ thực hiện khi đã quyết định thay đổi cấu hình User lâu dài:
[Environment]::SetEnvironmentVariable('LP_LESSON_MODE', 'training', 'User')
```

Lệnh này có tác dụng lưu cấu hình của tài khoản; nó **không tự gán** `$env:LP_LESSON_MODE` trong PowerShell hiện tại. Để xóa cấu hình User do ví dụ tạo ra khi không cần nữa:

```powershell
# Cần xác minh đây là biến bạn đã tạo và có thể xóa:
[Environment]::SetEnvironmentVariable('LP_LESSON_MODE', $null, 'User')
```

Các thao tác phạm vi `User` và `Machine` ở ví dụ này dành cho **Windows**. Trên Unix, PowerShell/.NET không cung cấp cùng cơ chế lưu lâu dài qua Windows registry; cách cấu hình cần phù hợp với hệ điều hành.

### Vì sao mở “một tiến trình mới” vẫn có thể thấy giá trị cũ?

Khi một tiến trình con được tạo, nó thường **kế thừa môi trường từ tiến trình cha đang chạy**. Do đó, sau khi sửa cấu hình User:

- Một cửa sổ terminal/ứng dụng đã mở vẫn có môi trường cũ.
- Một PowerShell mới được khởi chạy **từ cửa sổ cũ ấy** có thể kế thừa giá trị cũ.
- Một phiên được mở từ launcher/trình quản lý phiên đã cập nhật môi trường có thể nhận giá trị mới.
- Trong một số trường hợp cần khởi động lại ứng dụng cha, terminal, trình khởi chạy hoặc đăng xuất/đăng nhập để bảo đảm môi trường được xây dựng từ thiết lập mới.

Windows có cơ chế thông báo khi thiết lập môi trường thay đổi, nhưng **không có nghĩa toàn bộ tiến trình đang chạy tự thay đổi environment block**. Vì vậy, không nên kết luận cấu hình User không được ghi chỉ vì một shell con từ cửa sổ cũ chưa thấy giá trị mới.

## 9. PowerShell profile: bền vững cho shell, khác cấu hình Windows User

PowerShell có các **profile script** được chạy khi bắt đầu phiên phù hợp, trừ khi shell được mở với tùy chọn như `-NoProfile`. Có nhiều profile theo mức người dùng, shell host và nhóm người dùng; đường dẫn thông dụng cho profile hiện tại được cung cấp qua `$PROFILE`.

```powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
Test-Path -LiteralPath $PROFILE
```

Nếu muốn đặt biến cho những phiên **PowerShell có đọc profile đó**, bạn có thể thêm một dòng rõ ràng vào profile đã lựa chọn:

```powershell
# Ví dụ dòng đặt trong PowerShell profile tin cậy:
$env:LP_LESSON_THEME = 'light'
```

Đây là lệnh **PowerShell** thực thi khi profile được nạp, không phải cấu hình User/Machine chung cho mọi ứng dụng Windows. Phần mềm mở từ nơi khác có thể không nhận biến này nếu nó không phải tiến trình con của PowerShell đã chạy profile.

Có thể dùng `pwsh -NoProfile` (PowerShell 7+) hoặc `powershell.exe -NoProfile` (Windows PowerShell) để kiểm tra hành vi khi **bỏ qua profile**.

Không mặc định sửa `$PROFILE` là cách duy nhất hoặc tốt nhất để lưu biến. Trước tiên hãy hỏi: **giá trị này cần có ở mọi chương trình thuộc tài khoản hay chỉ trong những shell PowerShell?** Nếu chỉ một ứng dụng cần giá trị, cấu hình ứng dụng hoặc truyền môi trường lúc khởi chạy có thể phù hợp hơn.

## 10. Trường hợp quan trọng: thay đổi `PATH` ngay bây giờ hay lưu lâu dài?

`PATH` chứa danh sách thư mục dùng để tìm executable theo tên. Nếu bạn cài một công cụ ở `~/tools/bin` và chỉ sửa `PATH` trong shell hiện tại, terminal đang dùng có thể tìm được công cụ ngay, trong khi terminal khác chưa chắc tìm thấy.

### Bash: thêm vào `PATH` của phiên hiện tại

```bash
tool_dir="$HOME/tools/bin"
if [[ -d "$tool_dir" ]]; then
  export PATH="$tool_dir:$PATH"
fi

command -v tool-name  # thay tool-name bằng chương trình thực có
```

Trên hệ Unix, các mục `PATH` thường được ngăn bằng dấu `:`. Đoạn trên chỉ tác động tới Bash hiện tại và những tiến trình con được tạo sau đó; nó không sửa các file cấu hình.

Nếu đưa cùng một phép nối `PATH` vào file profile rồi source nhiều lần, đường dẫn có thể bị lặp lại. Với Bash, có thể kiểm tra một mục trước khi thêm:

```bash
tool_dir="$HOME/tools/bin"
if [[ -d "$tool_dir" ]]; then
  case ":$PATH:" in
    *":$tool_dir:"*) ;;
    *) export PATH="$tool_dir:$PATH" ;;
  esac
fi
```

Mẫu dùng dấu `:` làm ranh giới đơn giản, phù hợp với đường dẫn Unix thông thường không chứa ký tự phân tách `PATH`. Script sản xuất cần xác định rõ nguồn đường dẫn đáng tin cậy và thứ tự ưu tiên công cụ trong `PATH`.

### PowerShell: chỉnh `Path` của tiến trình hiện tại

```powershell
$toolDir = Join-Path $HOME 'tools/bin'
if (Test-Path -LiteralPath $toolDir -PathType Container) {
    $separator = [IO.Path]::PathSeparator
    $pathEntries = $env:Path -split [regex]::Escape([string]$separator)
    if ($pathEntries -notcontains $toolDir) {
        $env:Path = $toolDir + $separator + $env:Path
    }
}

Get-Command tool-name -ErrorAction SilentlyContinue
```

Đây là ví dụ thay đổi **Process Path**; `[IO.Path]::PathSeparator` giúp chọn dấu `;` trên Windows và dấu `:` trên Unix. `Get-Command` được dùng để xác minh lệnh tìm thấy, thay `tool-name` bằng tên chương trình thực tế. Việc so sánh các đường dẫn ở đây là mẫu đơn giản; nhiều đường dẫn khác chuỗi vẫn có thể trỏ cùng vị trí, nhất là trên Windows.

### Lưu `PATH` lâu dài cần thận trọng hơn

Đừng lấy toàn bộ `$env:Path` (giá trị có thể đã được ghép từ nhiều nguồn) rồi **ghi đè trực tiếp** vào cấu hình User/Machine mà không kiểm tra. Trên Windows, `Path` hiệu lực có thể được kết hợp từ cấu hình Machine, User và môi trường tiến trình; ghi cả giá trị hợp nhất vào User có thể gây trùng, che khuất công cụ hoặc mất cơ chế mở rộng đường dẫn.

Khi cần thay đổi lâu dài, hãy chọn đúng nơi cấu hình và **chỉ thêm thư mục đã xác minh**. Kiểm tra kết quả từ một phiên mới thực sự dùng cấu hình đó; nếu cần, dùng công cụ chỉnh sửa biến môi trường của hệ điều hành hoặc API phù hợp thay vì sửa tay toàn bộ chuỗi phức tạp.

## 11. Script, tiến trình con, dịch vụ và tự động hóa: phạm vi phải được khai báo

Một script thường “chạy được khi gõ tay” nhờ đang thừa hưởng môi trường của terminal. Khi chuyển sang cron, systemd, IDE, service Windows hoặc CI, script có thể không nhận biến đó.

Giả sử tác vụ cần `APP_MODE=production` và một executable trong `PATH`. Một script bền vững nên:

1. Nhận cấu hình từ nơi được chỉ định: tham số, file cấu hình ứng dụng, biến môi trường của job/service hoặc kho bí mật phù hợp.
2. Kiểm tra biến bắt buộc trước khi xử lý dữ liệu hoặc thao tác có tác dụng phụ.
3. Không giả định một service sẽ tự đọc `~/.bashrc` hay PowerShell profile.
4. Log thông tin kiểm tra hữu ích nhưng không ghi giá trị bí mật.
5. Truyền môi trường cụ thể cho tiến trình con, nếu cần môi trường khác với tiến trình cha.

Ví dụ Bash kiểm tra biến bắt buộc:

```bash
#!/usr/bin/env bash

if [[ -z "${APP_MODE-}" ]]; then
  printf 'Thiếu biến APP_MODE; dừng tác vụ.\n' >&2
  exit 2
fi

printf 'Đã có APP_MODE; bắt đầu tác vụ.\n'
```

Đoạn này yêu cầu chạy với Bash và phân biệt biến chưa có/rỗng với biến hợp lệ; không in nội dung giá trị để tránh lộ cấu hình. Nếu ứng dụng nhận nhiều trạng thái hợp lệ, bạn có thể kiểm tra chính xác những giá trị được cho phép.

Trong PowerShell:

```powershell
if ([string]::IsNullOrWhiteSpace($env:APP_MODE)) {
    throw 'Thiếu biến môi trường APP_MODE.'
}

Write-Output 'Đã nhận được APP_MODE; bắt đầu tác vụ.'
```

Dù cả hai script cùng đọc tên `APP_MODE`, **môi trường truyền vào phụ thuộc vào tiến trình khởi chạy chúng**. Chỉ viết file cấu hình cho một terminal không bảo đảm tác vụ nền sẽ được cung cấp biến.

## 12. Tạo môi trường riêng cho chương trình con từ code

Khi ứng dụng cần một chương trình chạy với giá trị tạm thời, cách rõ ràng là truyền **bản môi trường riêng** cho tiến trình con mà không sửa môi trường toàn cục hay file profile.

Ví dụ Python chạy trên Windows, Linux hoặc macOS:

```python
import os
import subprocess
import sys

child_environment = os.environ.copy()
child_environment["LP_LESSON_MODE"] = "child-only"

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import os; print(os.environ.get('LP_LESSON_MODE'))",
    ],
    env=child_environment,
    capture_output=True,
    text=True,
    check=True,
)

print(result.stdout.strip())  # child-only
print(os.environ.get("LP_LESSON_MODE"))  # giá trị của tiến trình cha (nếu có)
```

`child_environment` là bản sao từ môi trường Python hiện tại, có thêm một giá trị dành riêng cho lần gọi. `os.environ` của tiến trình Python cha **không bị thay đổi** bởi phép gán vào bản sao. Sau khi chương trình con hoàn thành, không có cấu hình bền vững nào được tạo bởi đoạn code này.

Ví dụ minh họa cách một ứng dụng không dùng shell vẫn có thể nhận biến môi trường. Lưu ý các hệ điều hành có giới hạn về tên/giá trị và cách biểu diễn môi trường; không dùng môi trường làm nơi truyền lượng dữ liệu rất lớn.

## 13. Thực hành A: xác nhận môi trường chỉ tồn tại trong Bash con

Mục tiêu: không sửa profile và không cần tạo file.

```bash
printf 'Giá trị trong shell cha trước: <%s>\n' "${LP_LESSON_SCOPE-<chưa đặt>}"

LP_LESSON_SCOPE='child' bash -c '
  printf "Trong Bash con: <%s>\n" "$LP_LESSON_SCOPE"
'

printf 'Giá trị trong shell cha sau: <%s>\n' "${LP_LESSON_SCOPE-<chưa đặt>}"
```

**Kết quả dự kiến:** Bash con in `child`; Bash cha giữ nguyên giá trị trước đó hoặc không có biến. Không cần `unset` ở cuối vì mẫu không thay đổi `LP_LESSON_SCOPE` trong shell cha.

Có thể lặp lại với một subshell Bash:

```bash
(
  export LP_LESSON_SCOPE='subshell'
  printf 'Bên trong: <%s>\n' "$LP_LESSON_SCOPE"
)
printf 'Bên ngoài: <%s>\n' "${LP_LESSON_SCOPE-<chưa đặt>}"
```

**Kết luận quan sát:** môi trường được truyền/sao chép theo ranh giới tiến trình; việc con sửa biến không khiến môi trường shell cha đổi.

## 14. Thực hành B: quan sát PowerShell Process và khôi phục trạng thái

Để tránh thay đổi không mong muốn ở phiên PowerShell, lưu giá trị ban đầu rồi dùng `try/finally`:

```powershell
$name = 'LP_LESSON_MODE'
$before = [Environment]::GetEnvironmentVariable($name, 'Process')

try {
    $env:LP_LESSON_MODE = 'temporary'
    Write-Output "Trong Process hiện tại: $env:LP_LESSON_MODE"

    $persistedUserValue = if ($IsWindows -or ($PSVersionTable.PSEdition -eq 'Desktop')) {
        [Environment]::GetEnvironmentVariable($name, 'User')
    } else {
        '(không sử dụng Windows User scope)'
    }
    Write-Output "Nguồn User được xem riêng: $persistedUserValue"
}
finally {
    if ($null -eq $before) {
        Remove-Item Env:LP_LESSON_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:LP_LESSON_MODE = $before
    }
    Remove-Variable name, before, persistedUserValue -ErrorAction SilentlyContinue
}
```

Mẫu tránh ghi thiết lập User/Machine, chỉ thay đổi Process rồi khôi phục. Trên PowerShell 7+, `$IsWindows` thường có giá trị Boolean chỉ nền tảng. Trên Windows PowerShell 5.1, biến đó có thể không tồn tại, nên ví dụ bổ sung kiểm tra `PSEdition -eq 'Desktop'` để nhận biết bối cảnh Windows PowerShell. Đây chỉ là ví dụ minh họa; không nên dựa vào biến `$IsWindows` làm mã phân biệt nền tảng cho tất cả các bản PowerShell.

Nếu muốn kiểm tra phiên PowerShell con nhận môi trường của cha, bạn có thể chạy `pwsh -NoProfile -Command ...` khi có PowerShell 7+; trên Windows PowerShell dùng `powershell.exe -NoProfile -Command ...`. Hãy đảm bảo executable có sẵn trước khi gọi, vì tên lệnh phụ thuộc máy.

## 15. Chẩn đoán: “đã cấu hình mà chương trình vẫn không thấy”

| Triệu chứng | Giả thuyết nên kiểm tra | Bước kiểm chứng |
|---|---|---|
| Đặt biến trong Bash, đóng terminal rồi mất | Chỉ `export` trong phiên, không có nguồn cấu hình bền vững | Mở shell mới phù hợp rồi xem `printenv TEN_BIEN` |
| Thêm vào `~/.bashrc` nhưng script tự động không thấy | Script chạy Bash không tương tác hoặc được ứng dụng khác tạo | Xác định chương trình cha và file startup thực sự được đọc |
| Source profile rồi ứng dụng GUI cũ vẫn thấy giá trị cũ | Môi trường của GUI đã được tạo từ trước | Khởi chạy tiến trình mới từ môi trường đúng hoặc cập nhật môi trường theo cơ chế của ứng dụng |
| Windows User đã có giá trị mới nhưng PowerShell con chưa thấy | PowerShell cha còn môi trường cũ | So sánh `Process` với `User`; thử phiên từ launcher đã cập nhật |
| `PATH` sửa xong nhưng executable vẫn không tìm thấy | Sai thư mục, sai thứ tự hoặc tiến trình đang dùng `PATH` khác | Bash `command -v`; PowerShell `Get-Command -All`; kiểm tra từng mục `PATH` |
| Biến thấy trong terminal nhưng không thấy ở systemd service | Service có nguồn môi trường riêng | Kiểm tra cấu hình unit, cơ chế Environment/EnvironmentFile, restart phù hợp |
| Tác vụ cron/CI không có biến | Công việc không nhận profile/môi trường phiên của người dùng | Khai báo biến trong job/runner hoặc cấu hình tác vụ |
| PowerShell profile không được đọc | Dùng `-NoProfile`, sai host hoặc sai file profile | Xem `$PROFILE`, chế độ launch và profile tồn tại |
| Một script dùng tên biến đúng nhưng giá trị trống | Biến chưa export hoặc biến shell khác env | Bash `declare -p`; PowerShell so `$name` với `$env:NAME` |
| Biến của tiến trình con không đổi khi cha sửa sau lúc chạy | Con đã nhận bản môi trường tại thời điểm khởi chạy | Kiểm tra thời điểm tạo tiến trình và cơ chế cập nhật riêng của ứng dụng |

Nên chẩn đoán theo chuỗi: **tiến trình nào đang đọc biến → tiến trình cha của nó là ai → môi trường đã được truyền lúc nào → nguồn cấu hình nào thực sự được nạp → thao tác sửa đã áp dụng tới nguồn hay chỉ tới tiến trình hiện tại**.

## 16. Lưu lâu dài an toàn: quyền, bí mật và khả năng tái hiện

Một cấu hình bền vững giúp giảm thao tác gõ lặp lại, nhưng cũng tạo rủi ro nếu không xác định rõ phạm vi và nội dung.

- **Không đặt secret vào profile chung hoặc commit lên repository.** Token, mật khẩu và khóa truy cập có thể lộ qua file cấu hình, log, phiên debug hoặc tiến trình con. Với thông tin nhạy cảm, ưu tiên cơ chế quản lý bí mật và kiểm soát quyền phù hợp môi trường chạy.
- **Không in toàn bộ môi trường vào log** khi đang gỡ lỗi; biến môi trường có thể chứa thông tin cần giữ kín. Chỉ ghi trạng thái tồn tại hoặc danh sách tên đã được kiểm tra khi thực sự cần.
- **Tránh cấu hình Machine khi chỉ cần User hoặc một tác vụ.** Phạm vi càng rộng, nguy cơ ảnh hưởng ứng dụng khác càng lớn.
- **Kiểm tra trước khi sửa `PATH`**: thứ tự tìm kiếm có thể khiến hệ thống gọi nhầm executable cùng tên từ thư mục khác. Không tự chèn thư mục không đáng tin vào đầu `PATH`.
- **Giữ cấu hình lặp lại được**: tránh thêm trùng `PATH` khi source profile nhiều lần; cung cấp hướng dẫn hoàn tác nếu script tự thiết lập biến cho người dùng.
- **Không dựa vào thay đổi môi trường để “điều khiển” tiến trình đã chạy.** Chương trình đang hoạt động chỉ đổi cấu hình khi chính nó có cơ chế đọc lại hoặc khi được khởi động lại trong môi trường mới.
- **Ghi nhận phạm vi trong tài liệu triển khai**: biến dùng cho một lệnh, một shell, một tài khoản, một dịch vụ, một container hay toàn hệ thống cần được khai báo rõ.
- **Tách cấu hình khỏi cú pháp shell nếu muốn đa nền tảng**: một file `.bashrc` là Bash script, không phải file chung cho PowerShell, `cmd.exe` và service manager.

Đối với tự động hóa có tác dụng thay đổi dữ liệu, hãy xác minh các biến bắt buộc trước khi chạy và kiểm tra mã thoát của chương trình. Một biến tồn tại không có nghĩa giá trị của nó hợp lệ hoặc executable theo `PATH` đã được kiểm tra.

## 17. Câu hỏi tự kiểm tra

1. Vì sao `export APP_MODE=test` trong Bash không bảo đảm biến vẫn còn sau khi mở terminal mới?
2. Tại sao tiến trình con thường thấy giá trị môi trường của cha tại thời điểm khởi chạy nhưng không tự cập nhật khi cha đổi biến về sau?
3. `project=demo` và `export APP_MODE=test` của Bash khác nhau như thế nào đối với Bash con?
4. Nếu muốn đặt giá trị cho **một lần gọi chương trình** mà không sửa shell cha, nên dùng cú pháp Bash nào?
5. Tại sao `~/.bashrc` có thể hoạt động khi gõ lệnh tương tác nhưng không hoạt động trong cron hoặc service?
6. Phân biệt `$env:APP_MODE` trong PowerShell với giá trị cấu hình `User` trên Windows. Khi ghi một giá trị User mới, Process hiện tại có tự thay đổi không?
7. Nếu lưu Windows User environment thành công nhưng shell con từ terminal cũ vẫn nhận giá trị cũ, điều gì có thể giải thích hiện tượng này?
8. `$PROFILE` của PowerShell có phải một tệp cấu hình được mọi chương trình Windows tự đọc không?
9. Vì sao ghi toàn bộ `$env:Path` hiện tại vào cấu hình User có thể gây trùng lặp hoặc làm sai `PATH`?
10. Một ứng dụng chạy trong systemd service hoặc container nên lấy biến môi trường từ đâu?
11. Nếu bạn cần chạy một công cụ con với `APP_MODE=temporary` nhưng không thay môi trường ứng dụng cha, nên dùng cơ chế gì trong Python?
12. Khi kiểm tra một biến lỗi, vì sao không nên in toàn bộ các biến môi trường hoặc nội dung file profile vào log công khai?

**Gợi ý đáp án:** (1) `export` chỉ thay đổi shell hiện tại và những tiến trình con; (2) môi trường thường được sao chép lúc tạo tiến trình; (3) biến thường không tự được export, biến export có thể được truyền; (4) `APP_MODE=test command`; (5) cơ chế khởi chạy không đọc profile tương tác; (6) Process là hiện tại, User là cấu hình lưu, ghi User không tự cập nhật Process; (7) shell cha vẫn giữ môi trường cũ; (8) không, chỉ PowerShell đọc khi chế độ khởi động phù hợp; (9) đó có thể là giá trị đã ghép từ nhiều nguồn; (10) cơ chế cấu hình của service/container; (11) truyền `env=...` vào `subprocess.run`; (12) môi trường và profile có thể chứa bí mật.

**Ghi nhớ:** “đặt biến”, “export biến”, “lưu biến vào profile” và “cấu hình môi trường mức User/Machine hoặc dịch vụ” là **những thao tác khác nhau**. Cần xác định **tiến trình nào đang dùng giá trị, tiến trình đó được tạo từ đâu và nguồn cấu hình nào sẽ được nạp trong lần chạy tiếp theo**. Khi hiểu ranh giới này, bạn có thể thiết lập Bash, PowerShell và `PATH` đúng phạm vi, tránh những sai khác khó phát hiện giữa terminal tương tác và môi trường tự động hóa.
