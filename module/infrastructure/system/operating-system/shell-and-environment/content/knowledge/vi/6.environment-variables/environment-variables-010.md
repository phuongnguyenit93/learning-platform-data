# Tạo môi trường tối thiểu cho một tiến trình

Một lệnh chạy thành công trong terminal cá nhân nhưng thất bại trên CI, container hoặc máy đồng nghiệp thường không phải vì nội dung lệnh đã thay đổi. Nguyên nhân có thể nằm ở **môi trường mà tiến trình nhận được**: `PATH` khác, locale khác, có biến cấu hình cũ, proxy được tự động kế thừa, hay chương trình vô tình đọc một khóa bí mật tồn tại trong phiên làm việc.

Trong chương **Biến môi trường** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn cách khởi chạy **một tiến trình với tập biến môi trường được chọn rõ ràng**. Trọng tâm là `env -i` trong Bash/Linux/macOS và `ProcessStartInfo` trong PowerShell, kèm các điểm khác biệt trên Windows/CMD. Mục tiêu là làm cho thao tác dòng lệnh và script **dễ kiểm tra, dễ tái hiện và giảm phụ thuộc vào cấu hình ngầm**.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Giải thích biến môi trường được **kế thừa khi tạo tiến trình** và khác gì với biến cục bộ trong shell.
- Xác định tập biến thật sự cần cho một chương trình, thay vì sao chép toàn bộ môi trường của máy.
- Dùng `env -i` để chạy lệnh trong môi trường gần như trống trên hệ Unix, rồi bổ sung `PATH`, locale và biến ứng dụng theo nhu cầu.
- Dùng PowerShell/.NET để tạo **tiến trình con có tập biến môi trường được kiểm soát** trên Windows, Linux hoặc macOS.
- Phân biệt **làm sạch môi trường tiến trình** với thay đổi môi trường của cả terminal, thay đổi profile hay tạo cơ chế cách ly bảo mật.
- Kiểm tra đầu ra, mã thoát và xử lý lỗi khi tiến trình thiếu một biến thiết yếu.

## 2. Môi trường của một tiến trình thực chất là gì?

Biến môi trường là các cặp **tên → chuỗi giá trị** mà hệ điều hành và cơ chế khởi chạy tiến trình cho phép truyền sang tiến trình con. Ví dụ:

```text
PATH=/usr/bin:/bin
LANG=C
APP_MODE=demo
```

Khi một shell khởi chạy chương trình, chương trình thường nhận một **bản sao của môi trường được shell xuất cho tiến trình con tại thời điểm khởi chạy**:

```text
Terminal / Bash / PowerShell (tiến trình cha)
  PATH, HOME, LANG, TOKEN, ...
                  |
                  | Khởi chạy thông thường:
                  | thừa hưởng các biến môi trường
                  v
             Tiến trình con
       PATH, HOME, LANG, TOKEN, ...

Terminal / Bash / PowerShell (tiến trình cha)
  PATH, HOME, LANG, TOKEN, ...
                  |
                  | Tạo môi trường mới có chọn lọc
                  v
             Tiến trình con
           PATH, LANG, APP_MODE
```

Những điểm quan trọng:

- **Biến shell thông thường không nhất thiết là biến môi trường.** Trong Bash, `name='Lan'` tạo biến shell; `export name` mới đưa nó vào môi trường của tiến trình con. Trong PowerShell, `$name` là biến PowerShell; `$env:NAME` là biến môi trường.
- **Thay đổi môi trường của tiến trình con không sửa môi trường của tiến trình cha.** Con có thể đổi `PATH` của nó, nhưng shell gọi con không tự nhận thay đổi đó.
- **Môi trường không phải mọi thứ của tiến trình.** Thư mục làm việc hiện tại, đối số dòng lệnh, quyền hệ điều hành, tệp đang mở và các luồng stdin/stdout/stderr là những thành phần riêng.
- Một chương trình hoặc shell con **có thể tự thêm, thay đổi hoặc suy ra biến môi trường** sau khi khởi chạy. Vì vậy, “môi trường lúc gọi tiến trình” và “những biến chương trình in ra sau khi khởi động” đôi khi không trùng hoàn toàn.

### 2.1. Tại sao cần thu hẹp môi trường?

Tạo môi trường tối thiểu hữu ích khi:

1. **Tái hiện lỗi:** loại trừ cấu hình ngầm của máy phát triển khi chạy công cụ build/test.
2. **Tự động hóa:** đặt rõ phiên bản công cụ tìm bằng `PATH`, locale và chế độ ứng dụng.
3. **Kiểm thử:** kiểm tra ứng dụng có phát sinh lỗi đúng cách khi thiếu biến bắt buộc hay không.
4. **Giảm lộ thông tin không cần thiết:** tránh truyền vô tình các biến token, proxy hoặc cấu hình nội bộ cho chương trình con không cần dùng đến.
5. **Triển khai:** xác định chính xác cấu hình nào phải được khai báo trong CI, container hoặc service.

**Giới hạn cần hiểu:** làm rỗng biến môi trường **không tạo ra sandbox bảo mật**. Tiến trình vẫn có các quyền truy cập file, mạng và tài nguyên theo tài khoản/hệ điều hành của nó. Không dùng bước này để thay cho cơ chế phân quyền, cách ly hoặc quản lý bí mật.

## 3. “Tối thiểu” là tập vừa đủ cho chương trình cụ thể

Không tồn tại một danh sách biến môi trường tối thiểu đúng cho mọi chương trình và mọi nền tảng. Một chương trình native nhỏ có thể chạy với rất ít biến; trong khi trình biên dịch, trình quản lý gói, ứng dụng giao diện hay lệnh gọi mạng cần nhiều thông tin hơn.

| Biến thường gặp | Công dụng | Khi nào có thể cần |
| --- | --- | --- |
| `PATH` | Các thư mục tìm chương trình gọi **bằng tên** | Khi tiến trình hoặc shell con còn gọi chương trình phụ |
| `HOME` | Thư mục nhà trên Unix; vị trí cấu hình người dùng | Công cụ cần đọc cấu hình/cache trong home |
| `LANG` | Locale mặc định | Chương trình xử lý ngôn ngữ/định dạng dữ liệu |
| `LC_ALL` | Ghi đè các nhóm locale thông thường | Khi cần kiểm thử hoặc cố định locale, ví dụ `C` |
| `TZ` | Múi giờ theo cách nhiều runtime diễn giải | Chương trình có phép tính/hiển thị ngày giờ phụ thuộc múi giờ |
| `TMPDIR` / `TEMP` / `TMP` | Vị trí lưu tệp tạm theo quy ước của chương trình/nền tảng | Khi chương trình cần tạo tệp tạm |
| `SystemRoot` | Thư mục hệ thống Windows | Một số chương trình/thành phần hệ thống Windows cần để chạy đúng |
| `USERPROFILE` / `APPDATA` / `LOCALAPPDATA` | Thư mục hồ sơ và dữ liệu ứng dụng Windows | Phần mềm Windows đọc cấu hình hoặc lưu trạng thái người dùng |
| `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY` | Cấu hình proxy thường được công cụ mạng đọc | Chỉ khi chính sách mạng và ứng dụng đòi hỏi |
| `SSL_CERT_FILE` / biến chứng chỉ khác | Cấu hình kho chứng chỉ cho một số công cụ | Chỉ khi ứng dụng TLS sử dụng các biến đó |
| `APP_MODE`, `APP_CONFIG`... | Cấu hình riêng của ứng dụng | Theo hợp đồng cấu hình của phần mềm |

**Quy trình chọn biến:** bắt đầu từ chương trình cụ thể, đọc yêu cầu cấu hình của nó, thử với tập nhỏ rồi bổ sung **từng biến có lý do**. Đừng sao chép `PATH`, `HOME`, token hoặc proxy từ môi trường cha một cách máy móc nếu mục tiêu là cô lập chúng.

Nếu muốn kết quả ổn định, hãy chọn một `PATH` có chủ đích và cân nhắc gọi **đường dẫn tuyệt đối** cho công cụ quan trọng. `PATH` tùy tiện hoặc có mục `.`/đoạn rỗng có thể khiến chương trình tìm tệp thực thi không mong muốn trong thư mục làm việc.

## 4. Bash/Linux/macOS: tạo môi trường mới bằng `env -i`

Trên hệ Unix, tiện ích `env` cho phép thiết lập môi trường trước khi chạy một chương trình. Tùy chọn **`-i`** yêu cầu bắt đầu với môi trường trống, rồi chỉ thêm các cặp `NAME=value` được chỉ định.

### 4.1. Thử nghiệm cơ bản: chỉ truyền một biến

```bash
# Kiểm tra đường dẫn của chương trình env đang dùng
command -v env

# Trên nhiều máy Linux/macOS, env nằm tại /usr/bin/env
env -i DEMO_MODE='sandbox' /usr/bin/env
```

Nếu có `/usr/bin/env`, lệnh trên yêu cầu chạy một bản `env` mới trong môi trường chỉ chứa `DEMO_MODE=sandbox`. Kết quả thường là:

```text
DEMO_MODE=sandbox
```

Nếu `command -v env` cho đường dẫn khác `/usr/bin/env`, hãy **dùng đường dẫn thật** trong ví dụ hoặc kiểm tra vị trí công cụ trước. Không giả định mọi Unix đều bố trí công cụ giống nhau.

Điểm quan trọng: chương trình `env` đầu tiên được shell hiện tại tìm thấy **trước khi** môi trường mới được áp dụng cho chương trình đích. Khi phải kiểm soát nghiêm ngặt tệp thực thi nào được chạy, dùng **đường dẫn tuyệt đối đã kiểm tra** cho cả công cụ khởi chạy và chương trình đích.

### 4.2. Chạy một shell con với `PATH` và locale được chọn

```bash
env -i \
  PATH='/usr/bin:/bin' \
  LC_ALL='C' \
  DEMO_MODE='test' \
  /bin/sh -c '
    printf "DEMO_MODE=%s\n" "$DEMO_MODE"
    printf "PATH=%s\n" "$PATH"
    printf "LC_ALL=%s\n" "$LC_ALL"
    command -v ls
  '
```

Đoạn mã:

1. `env -i` yêu cầu bỏ môi trường kế thừa.
2. `PATH='/usr/bin:/bin'` chỉ định đường tìm chương trình mới, thay vì dùng `PATH` của máy cha.
3. `LC_ALL='C'` chọn locale C phổ biến cho thử nghiệm có kết quả dễ dự đoán; nếu cần Unicode/UTF-8, hãy chọn locale thực sự được cài trên máy.
4. `/bin/sh` là **đường dẫn tuyệt đối của shell đích**; `-c` yêu cầu shell thực hiện chuỗi lệnh.
5. `command -v ls` kiểm tra có thể tìm thấy công cụ phụ theo `PATH` vừa đặt không.

**Lưu ý kết quả:** `/bin/sh` có thể tự đặt một số biến như `PWD` sau khi khởi chạy. Việc in môi trường từ bên trong shell con không nhất thiết chỉ cho thấy ba biến đã truyền; điều đó không có nghĩa `env -i` đã kế thừa mọi biến cũ.

### 4.3. Không cần shell con nếu chạy trực tiếp chương trình

```bash
# Chương trình /usr/bin/env minh họa việc nhận môi trường mới
env -i PATH='/usr/bin:/bin' APP_MODE='demo' /usr/bin/env
```

Khi không có toán tử shell, pipeline, glob hoặc lệnh tích hợp nào cần diễn giải, **gọi trực tiếp chương trình đích** thường đơn giản hơn mở `/bin/sh -c`. Điều này cũng tránh một tầng quoting và giảm tác động từ cơ chế khởi tạo shell.

Nếu phải truyền các tham số có dấu cách, để chúng thành **các đối số riêng**:

```bash
file='báo cáo cuối.txt'

# Ví dụ dùng /usr/bin/printf làm chương trình ngoài, nếu tệp này tồn tại
env -i LC_ALL=C /usr/bin/printf '<%s>\n' "$file"
```

Không ghép một chuỗi dài rồi đưa vào `sh -c` chỉ để gọi công cụ nhận tham số. Với Bash, dùng mảng và `"${args[@]}"` khi một chương trình cần nhiều đối số.

## 5. `env -i`, `env -u`, `export` và phép gán trước lệnh khác gì nhau?

Các cách sau có mục tiêu khác nhau:

| Cách viết trong Bash/Unix | Tác dụng chính | Có bỏ toàn bộ biến kế thừa? |
| --- | --- | --- |
| `env -i A=1 command` | Chạy command với môi trường mới, bắt đầu trống | **Có**, trước khi thêm `A=1` |
| `env -u A command` | Chạy command không có biến `A` nhưng giữ môi trường khác | **Không** |
| `A=1 command` | Gán `A` cho việc gọi một command (theo quy tắc shell) | **Không** |
| `export A=1` | Đưa `A` vào môi trường cho các tiến trình con gọi sau đó | **Không** |
| `unset A` | Bỏ biến khỏi shell hiện tại và môi trường xuất về sau | **Không**, chỉ bỏ tên đó |

Ví dụ có thể chạy trong Bash, không sửa lâu dài môi trường của terminal cha:

```bash
(
  export DEMO_PARENT='giá trị từ cha'

  env -i DEMO_CHILD='giá trị được chọn' /bin/sh -c '
    printf "Child=%s\n" "$DEMO_CHILD"
    printf "Parent=%s\n" "${DEMO_PARENT-không có}"
  '
)
```

Đầu ra minh họa:

```text
Child=giá trị được chọn
Parent=không có
```

**Tại sao phải dùng `(...)` bên ngoài?** Đó là một *subshell* Bash, để việc `export DEMO_PARENT` không để lại thay đổi trong shell cha khi ví dụ kết thúc. Lệnh `env -i` bên trong tiếp tục loại bỏ biến `DEMO_PARENT` khi tạo môi trường cho tiến trình đích.

Nếu mục tiêu chỉ là loại bỏ một biến:

```bash
env -u DEMO_PARENT /usr/bin/env
```

Lệnh này **giữ lại tất cả biến khác của tiến trình cha**. Vì thế, nó là phép loại trừ có chọn lọc, **không phải môi trường tối thiểu**. Tùy phiên bản `env`, `-u` có thể có mức hỗ trợ khác nhau; xác minh bằng `env --help` hoặc `man env` trên môi trường đang dùng.

## 6. Xây một bộ khởi chạy có cấu hình rõ ràng trong Bash

Khi có chương trình cần chạy thường xuyên, hãy chọn danh sách biến được phép truyền và tổ chức chúng trong script dễ đọc:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Các đường dẫn và locale là ví dụ cho Linux/Unix có các tệp tương ứng.
app='/usr/bin/env'
base_path='/usr/bin:/bin'
mode='demo'

if [[ ! -x "$app" ]]; then
  printf 'Không tìm thấy chương trình minh họa: %s\n' "$app" >&2
  exit 1
fi

env -i \
  PATH="$base_path" \
  LC_ALL='C' \
  APP_MODE="$mode" \
  "$app"
```

Những nguyên tắc trong ví dụ:

- Đặt `PATH` bằng một giá trị **đã chọn**, không vô thức dùng `PATH="$PATH"` nếu muốn tránh phụ thuộc vào máy cha.
- Đặt `"${name}"` hoặc `"$name"` khi mở rộng giá trị chứa khoảng trắng; ví dụ truyền `APP_MODE="$mode"` là một cặp tên–giá trị.
- Dùng đường dẫn tuyệt đối của chương trình đích khi cần chắc chắn không gọi nhầm chương trình trùng tên.
- Không dùng `eval` để tạo lệnh từ một chuỗi chứa tên chương trình, tham số hoặc dữ liệu người dùng.
- Kiểm tra mã thoát của chương trình đích khi điều phối build/test, và xử lý việc thiếu biến theo hợp đồng của ứng dụng.

### 6.1. Cẩn thận với `set -e` và mã thoát

Một chương trình có thể trả mã thoát khác `0`. Khi muốn tự xử lý lỗi thay vì để `set -e` kết thúc sớm, dùng ngữ cảnh kiểm tra rõ ràng:

```bash
if env -i PATH='/usr/bin:/bin' /bin/sh -c 'exit 7'; then
  printf 'Thành công\n'
else
  status=$?
  printf 'Tiến trình đích thất bại, mã thoát %s\n' "$status" >&2
fi
```

`$?` phải được đọc **ngay trong nhánh `else`**, trước lệnh khác có thể thay đổi trạng thái. Nếu bạn đang xây một wrapper thực tế, hãy quyết định có **trả lại mã thoát của chương trình con** cho hệ thống gọi script hay không.

### 6.2. Những tình huống chương trình cần biến bổ sung

Nếu chương trình đích cần tạo file cache trong home, không có `HOME` có thể làm nó thất bại hoặc chuyển sang giá trị dự phòng không mong muốn. Nếu nó gọi một trình biên dịch nằm ngoài `/usr/bin:/bin`, `PATH` của ví dụ không đủ. Nếu nó giao tiếp qua TLS/proxy, việc bỏ biến cấu hình mạng có thể đổi kết quả.

Giải pháp là **bổ sung đúng biến có lý do** và kiểm tra lại:

```bash
env -i \
  PATH='/usr/bin:/bin' \
  HOME="$HOME" \
  LC_ALL='C' \
  APP_MODE='test' \
  /bin/sh -c 'printf "HOME=%s; mode=%s\n" "$HOME" "$APP_MODE"'
```

Trong ví dụ này, `HOME="$HOME"` **cố ý kế thừa duy nhất giá trị HOME từ cha**. Cách đó phù hợp nếu chương trình thực sự cần home của người dùng, nhưng làm giảm mức độ tái hiện độc lập giữa các máy. Với workflow cần hoàn toàn độc lập, hãy tạo thư mục cấu hình/cache tách biệt và đặt `HOME` theo hợp đồng của công cụ, thay vì mang nguyên home cá nhân vào.

## 7. PowerShell: biến của phiên hiện tại không phải môi trường mới của tiến trình

Trong PowerShell, cú pháp `$env:NAME` đọc hoặc thay đổi biến môi trường của **tiến trình PowerShell hiện tại**:

```powershell
$env:APP_MODE = 'demo'
$env:APP_MODE
```

Phép gán này ảnh hưởng đến những tiến trình con được khởi chạy **về sau** (nếu chúng kế thừa môi trường), nhưng cũng thay đổi chính phiên PowerShell hiện tại. Ngay cả khi bạn chạy lệnh trong `& { ... }`, thay đổi `$env:APP_MODE` vẫn có thể còn sau khi script block kết thúc.

Để chỉ thay môi trường **một lần khởi chạy** mà không sửa môi trường của PowerShell cha, dùng API tạo tiến trình với danh sách biến được cấu hình trước.

## 8. PowerShell/.NET: tạo tiến trình con với môi trường chọn lọc

`System.Diagnostics.ProcessStartInfo` hỗ trợ thiết lập **tên tệp thực thi, tham số và biến môi trường riêng của một tiến trình con**. Cách sau phù hợp cho PowerShell chạy trên Windows hoặc trên Unix, nhưng chọn chương trình minh họa theo nền tảng.

```powershell
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true

# Mặc định ProcessStartInfo có thể chứa môi trường kế thừa.
# Xóa trước rồi chỉ thêm những biến thật sự muốn truyền.
$psi.EnvironmentVariables.Clear()
$psi.EnvironmentVariables['DEMO_MODE'] = 'test'

$onWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
if ($onWindows) {
    $systemRoot = [Environment]::GetEnvironmentVariable('SystemRoot', 'Process')
    if ([string]::IsNullOrEmpty($systemRoot)) {
        throw 'Không xác định được SystemRoot trên Windows.'
    }

    # Dùng đường dẫn tuyệt đối đến cmd.exe để xem môi trường tiến trình.
    $psi.FileName = Join-Path $systemRoot 'System32\cmd.exe'
    $psi.Arguments = '/d /c set'
    $psi.EnvironmentVariables['SystemRoot'] = $systemRoot
}
else {
    # Kiểm tra đường dẫn trước khi dùng trong môi trường Unix thực tế.
    $psi.FileName = '/usr/bin/env'
}

$process = [System.Diagnostics.Process]::Start($psi)
try {
    $stdout = $process.StandardOutput.ReadToEnd()
    $stderr = $process.StandardError.ReadToEnd()
    $process.WaitForExit()

    $stdout
    if ($process.ExitCode -ne 0) {
        throw "Tiến trình trả mã thoát $($process.ExitCode): $stderr"
    }
}
finally {
    $process.Dispose()
}
```

Đoạn mã tạo **một tiến trình mới** để liệt kê môi trường, không ghi file và không thay `$env:...` của phiên PowerShell cha. Trên Unix, `/usr/bin/env` là đường dẫn thường gặp; nếu công cụ nằm ở nơi khác, phải thay bằng tệp thực thi phù hợp.

Trên Windows, `cmd.exe /d /c set` in các biến môi trường của **phiên CMD con**. `SystemRoot` được truyền có chủ đích vì là biến nền tảng mà một số thành phần Windows cần. Hệ điều hành hoặc chương trình con có thể thêm biến phục vụ runtime; hãy tập trung kiểm tra biến tùy chọn mong muốn và biến nào **không được kế thừa từ cha**.

### 8.1. Vì sao cần `UseShellExecute = $false`?

Khi thiết lập môi trường riêng và muốn thu các luồng đầu ra bằng .NET `ProcessStartInfo`, `UseShellExecute = $false` là điều kiện quan trọng. Nó cho phép khởi chạy tiến trình theo API thay vì thông qua shell hệ điều hành và hỗ trợ `RedirectStandardOutput`/`RedirectStandardError`.

`EnvironmentVariables.Clear()` loại bỏ các mục hiện tại của **cấu hình tiến trình sắp khởi chạy**. Nó không xóa `$env:PATH`, `$env:HOME` hay bất kỳ biến nào khỏi môi trường đang dùng của terminal.

Trong PowerShell mới có thêm những tùy chọn khởi chạy tiến trình, nhưng không nên mặc định rằng một tham số cấu hình biến môi trường tự động **xóa hết những biến được kế thừa**. Với mục tiêu môi trường thực sự có chọn lọc, hãy xác minh cơ chế merge/replace của phiên bản đang chạy hoặc sử dụng API thể hiện rõ bước `Clear()` như trên.

### 8.2. Khi cần chạy chương trình ngoài thật

Trong script tự động hóa, thay `FileName` bằng **đường dẫn tuyệt đối tới chương trình cần gọi**, đặt `Arguments` hoặc cơ chế truyền đối số phù hợp với runtime, và chỉ thêm những biến nó đòi hỏi. Với tham số chứa dấu cách hoặc ký tự đặc biệt, phải kiểm tra **quy tắc quoting của Windows/Unix và phiên bản .NET**, vì `ProcessStartInfo.Arguments` là một chuỗi tham số có quy tắc phân tách riêng.

Một số công cụ cần `PATH`, thư mục tạm, home, locale hoặc biến phục vụ loader. Việc bỏ sạch chúng có thể gây lỗi khởi chạy; đây là tín hiệu để kiểm tra **phụ thuộc được tài liệu hóa**, không phải lý do để phục hồi toàn bộ môi trường cha.

## 9. CMD và Windows: `setlocal` không đồng nghĩa với làm sạch môi trường

Trong CMD, `set` thay đổi biến của phiên CMD; `setlocal` chỉ giúp **giới hạn thay đổi để khôi phục khi batch kết thúc**, chứ **không xóa các biến đã kế thừa**:

```bat
@echo off
setlocal
set "APP_MODE=demo"

REM CMD con được gọi từ đây vẫn kế thừa các biến khác của CMD cha.
cmd /d /c set APP_MODE

endlocal
```

Lệnh này có thể hữu ích khi chạy batch ngắn, nhưng nó **không tạo môi trường tối thiểu**. Để kiểm soát chính xác tập biến mà một tiến trình Windows nhận được, dùng cơ chế tạo tiến trình có cấu hình môi trường riêng như `ProcessStartInfo` ở mục trước, hoặc một launcher chuyên dụng được kiểm chứng.

Môi trường Windows thường **không phân biệt hoa/thường khi tra tên biến**, chẳng hạn `PATH` và `Path` thường được xem là cùng một tên. Trên Unix, tên biến môi trường thường **phân biệt hoa/thường**. Vì vậy, script chạy xuyên nền tảng nên thống nhất tên biến và tránh dùng hai tên chỉ khác chữ hoa.

Trên Windows, một số thành phần yêu cầu `SystemRoot`, `TEMP`/`TMP`, `USERPROFILE`, `COMSPEC` hoặc đường dẫn trong `PATH` tùy chương trình. **Không có bộ biến Windows chung tối thiểu** phù hợp cho mọi executable; thử nghiệm thực tế trên đúng phiên bản hệ điều hành và ứng dụng là cần thiết.

## 10. Môi trường tối thiểu không tách khỏi shell, đối số và đường dẫn

### 10.1. Một chương trình không nằm trong `PATH`

```bash
# Có thể tìm thấy ls theo PATH đã đặt:
env -i PATH='/usr/bin:/bin' /bin/sh -c 'command -v ls'

# Với PATH không chứa thư mục công cụ phụ, câu lệnh này có thể thất bại:
env -i PATH='/duong-dan-khong-ton-tai' /bin/sh -c 'command -v ls'
```

Ở cả hai trường hợp, `/bin/sh` vẫn có thể được khởi chạy vì đã dùng **đường dẫn tuyệt đối**. Nhưng lệnh `ls` tra theo `PATH` của shell con. Đây là nguyên nhân phổ biến khiến script chạy trong terminal thường nhưng hỏng khi môi trường đã bị thu hẹp.

### 10.2. Shebang `/usr/bin/env` cũng cần một `PATH` phù hợp

Script có dòng:

```bash
#!/usr/bin/env python3
```

thường dựa vào `/usr/bin/env` để tìm `python3` qua `PATH` của tiến trình được gọi. Nếu chạy script đó trong môi trường không có `PATH` chứa Python, nó có thể thất bại dù máy đã cài Python.

Ngược lại, `#!/bin/sh` dùng đường dẫn interpreter rõ ràng hơn; nhưng bản thân script vẫn có thể cần `PATH` để gọi những lệnh con. Chọn shebang và `PATH` theo **môi trường đích**, không dựa vào những gì có sẵn trong shell phát triển.

### 10.3. Quoting và chuyển hướng vẫn được shell cha xử lý

```bash
output_file='kết quả thử nghiệm.txt'
env -i APP_MODE=demo /usr/bin/env > "$output_file"
```

Ở đây `> "$output_file"` là **chuyển hướng do Bash cha thực hiện**, không phải một biến môi trường được gửi tới tiến trình `env`. Bash mở rộng đường dẫn và mở file kết quả **trước hoặc trong quá trình chuẩn bị khởi chạy** chương trình đích. Lệnh có thể tạo/ghi đè file; chỉ thực hành với file do bạn chủ động chọn.

Nếu đích là một lệnh có pipeline:

```bash
env -i APP_MODE=demo /usr/bin/env | grep '^APP_MODE='
```

Bash cha vẫn xử lý ký tự `|` để nối stdout của chương trình thứ nhất tới stdin chương trình thứ hai. **`grep` bên phải pipeline là một tiến trình khác**, thường nhận môi trường của Bash cha, không tự nhận môi trường tối thiểu của lệnh `env -i` bên trái.

Nếu cần cả chuỗi lệnh cùng dùng một môi trường có chọn lọc, có thể chạy chúng **trong một shell con**:

```bash
env -i PATH='/usr/bin:/bin' APP_MODE=demo /bin/sh -c '
  /usr/bin/env | grep "^APP_MODE="
'
```

Lúc này các lệnh được gọi từ shell con sẽ thừa hưởng môi trường của shell con (trừ khi lệnh còn thay đổi nó). Đổi lại, cần chú ý thêm một lớp cú pháp và quoting; không đưa dữ liệu ngoài vào chuỗi `sh -c` bằng nối chuỗi thiếu kiểm soát.

## 11. Kiểm tra môi trường thật sự mà tiến trình nhận

### 11.1. Trên Unix

Đối chiếu bản thông thường và bản chọn lọc:

```bash
# Đếm số biến do môi trường hiện tại hiển thị:
env | wc -l

# Chỉ định rõ biến duy nhất cho một chương trình đọc môi trường:
env -i APP_MODE=demo /usr/bin/env
```

Đừng dùng phép đếm làm tiêu chí tuyệt đối; một biến môi trường có thể chứa ký tự xuống dòng, nên số dòng chưa chắc bằng số biến. Khi cần xác nhận cụ thể, nên kiểm tra **sự có mặt/không có mặt của tên biến quan trọng**.

Kiểm tra rằng một biến ở cha không được truyền sang con:

```bash
(
  export DEMO_FROM_PARENT='không được truyền'
  env -i APP_MODE='demo' /bin/sh -c '
    printf "APP_MODE=%s\n" "$APP_MODE"
    printf "DEMO_FROM_PARENT=%s\n" "${DEMO_FROM_PARENT-chưa đặt}"
  '
)
```

Chạy trong subshell `(...)` để tránh để lại `DEMO_FROM_PARENT` ở phiên cha.

### 11.2. Trên PowerShell

Trong PowerShell, các lệnh như:

```powershell
Get-ChildItem Env:
[Environment]::GetEnvironmentVariable('PATH', 'Process')
```

đọc môi trường của **tiến trình PowerShell đang chạy**. Muốn biết **tiến trình con trong môi trường chọn lọc** nhận gì, hãy cho chính tiến trình con in các biến, như ví dụ `ProcessStartInfo` ở mục 8.

Với chương trình nội bộ, một cách đơn giản và an toàn là ghi một thông báo chỉ gồm **tên biến đang có**, rồi kiểm tra những biến cấu hình bắt buộc. Hạn chế in toàn bộ môi trường vào log chia sẻ: giá trị có thể chứa token hoặc dữ liệu bí mật.

### 11.3. Ghi nhận mã thoát và luồng lỗi

Môi trường quá ít biến có thể khiến chương trình không khởi chạy được hoặc thoát với mã lỗi. Hãy phân biệt:

- **Không tạo được tiến trình:** sai đường dẫn executable, thiếu quyền, thành phần runtime thiết yếu; launcher có thể báo exception ngay khi gọi tạo tiến trình.
- **Tiến trình khởi chạy nhưng báo lỗi:** thiếu biến cấu hình, không tìm thấy executable phụ trong `PATH`, thiếu thư mục ghi file tạm...; cần đọc stderr và mã thoát.
- **Tiến trình chạy nhưng cho kết quả khác:** locale, múi giờ, proxy, home hoặc đường dẫn tương đối khác.

Khi chẩn đoán, log **tên các biến đã chủ động truyền** và đường dẫn chương trình đích; tránh log giá trị bí mật. Phân biệt stdout, stderr và mã thoát theo shell đang dùng.

## 12. Thiết kế môi trường tối thiểu cho CI, service và container

Một tập biến tối thiểu hiệu quả thường được thiết kế theo ba nhóm:

| Nhóm | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| **Cần để khởi chạy** | Đường dẫn chương trình, `PATH` có chọn lọc, `SystemRoot` nếu cần trên Windows | Chỉ bổ sung điều kiện thực sự bắt buộc |
| **Cần cho hành vi ổn định** | Locale, múi giờ, thư mục tạm, home riêng | Cố định theo yêu cầu của bài test và môi trường đích |
| **Cần cho nghiệp vụ** | `APP_MODE`, `APP_CONFIG`, endpoint, biến xác thực theo chính sách | Khai báo trong hợp đồng cấu hình, tránh rò rỉ và có phạm vi rõ |

Ví dụ, một pipeline CI có thể chạy chương trình test với locale `C` để chuẩn hóa thông báo hoặc thứ tự sắp xếp, nhưng ứng dụng cần kiểm tra Unicode lại phải chạy trong locale UTF-8 hợp lệ. Một service mạng có thể cần proxy nội bộ, trong khi bài test xử lý file cục bộ không nên vô tình chịu ảnh hưởng của proxy.

**Không sao chép môi trường từ một phiên đăng nhập đầy đủ** chỉ vì công cụ gặp lỗi khi thiếu biến. Cách tốt hơn là xác định đúng yêu cầu, bổ sung từng biến và ghi lại lựa chọn đó trong script hoặc cấu hình runner.

### 12.1. Môi trường trong container không phải môi trường của máy chủ

Container thường nhận tập biến được cấu hình lúc tạo container, cộng với các giá trị mặc định từ image/runtime. Chúng có thể khác với shell ở host. Bên trong container, việc chạy tiếp `env -i` vẫn tạo **môi trường khác cho một tiến trình con**, chứ không thay đổi cấu hình của container đã chạy.

Dockerfile, entrypoint, runner CI và process manager có cách tạo môi trường riêng; hãy xem **môi trường tại điểm chương trình đích thực sự được gọi**, không chỉ xem `env` ở terminal của người vận hành.

### 12.2. Dữ liệu bí mật và biến môi trường

Biến môi trường có thể chứa khóa API hoặc thông tin xác thực khi chính sách công cụ cho phép. Việc **không truyền các biến không cần thiết cho tiến trình con** giúp giảm khả năng lộ dữ liệu ngoài ý muốn, nhưng các biến được truyền vẫn có thể bị chương trình, tiến trình con hoặc hệ thống giám sát ghi lại.

Không đặt bí mật cứng trong ví dụ hoặc commit; dùng hệ thống quản lý bí mật của tổ chức và quyền truy cập phù hợp. Không coi `env -i` là công cụ che giấu bí mật khỏi chính tiến trình nhận được chúng.

## 13. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `env -i ... command` báo không tìm thấy command | `PATH` rỗng hoặc thiếu thư mục chứa công cụ | Gọi bằng đường dẫn tuyệt đối hoặc đặt `PATH` đủ dùng |
| Script dùng `#!/usr/bin/env python3` không khởi chạy | `env` không tìm được `python3` trong `PATH` mới | Bổ sung đường dẫn Python phù hợp |
| Test cho kết quả khác nhau theo máy | Locale, múi giờ, home hoặc cache khác | Chọn và khai báo biến thực sự ảnh hưởng |
| Lệnh chạy thường thành công nhưng dưới `env -i` thất bại | Công cụ phụ thuộc biến cấu hình đã vô thức kế thừa | Kiểm tra stderr và tài liệu công cụ; thêm biến có lý do |
| Dùng `env -u TOKEN` rồi nghĩ mọi biến khác đã bị loại | `-u` chỉ bỏ một tên biến | Dùng `env -i` nếu cần bắt đầu với môi trường trống |
| Gán `$env:APP_MODE` rồi thấy vẫn có sau hàm PowerShell | Biến môi trường thuộc tiến trình PowerShell | Tạo tiến trình con với `ProcessStartInfo`, hoặc chủ động khôi phục |
| Dùng `setlocal` trong CMD nhưng CMD con vẫn thấy nhiều biến cũ | `setlocal` chỉ giới hạn thay đổi, không xóa kế thừa | Dùng launcher có môi trường được thiết lập riêng |
| Một số chương trình Windows lỗi khi môi trường quá trống | Thiếu `SystemRoot`, temp, home hoặc biến đặc thù | Bổ sung đúng các biến hệ thống được ứng dụng yêu cầu |
| Dùng `env -i` rồi `grep` sau dấu `|` vẫn thấy cấu hình của cha | Vế phải pipeline do shell cha khởi chạy riêng | Chạy toàn bộ pipeline trong shell con có môi trường chọn lọc |
| In `env` vào log làm lộ cấu hình riêng tư | Log giá trị môi trường không cần thiết | Chỉ log tên biến hoặc giá trị không nhạy cảm |

## 14. Bài tập có lời giải

### Bài 1 — Dự đoán biến nào được truyền trong Bash

```bash
(
  export FROM_PARENT='old'
  env -i FROM_CHILD='new' /bin/sh -c '
    printf "CHILD=%s; PARENT=%s\n" "$FROM_CHILD" "${FROM_PARENT-unset}"
  '
)
```

**Câu hỏi:** Vì sao `FROM_PARENT` không còn trong shell con dù đã `export`?

**Đáp án:** `env -i` yêu cầu bỏ toàn bộ biến môi trường kế thừa, rồi chỉ thêm `FROM_CHILD=new`. `export FROM_PARENT` ở shell cha không vượt qua được bước làm sạch đó. Shell con còn có thể tự tạo biến nội bộ riêng, nhưng không nhận giá trị `FROM_PARENT=old` từ cha.

### Bài 2 — Chọn `PATH` để có thể gọi công cụ phụ

```bash
env -i PATH='/usr/bin:/bin' /bin/sh -c 'command -v ls'
```

**Câu hỏi:** Có bắt buộc khai báo `PATH` để thực thi `/bin/sh` không? Có lý do gì để khai báo `PATH`?

**Đáp án:** `/bin/sh` là đường dẫn tuyệt đối nên không cần tìm qua `PATH`. Nhưng trong shell con, `ls` được gọi bằng tên không có đường dẫn, nên `PATH` giúp tìm tệp thực thi tương ứng.

### Bài 3 — `env -u` có đủ cô lập môi trường không?

```bash
env -u HTTP_PROXY /usr/bin/env
```

**Câu hỏi:** Lệnh này đã xóa tất cả biến môi trường trừ `HTTP_PROXY` chưa?

**Đáp án:** Chưa. `-u HTTP_PROXY` bỏ riêng biến đó; các biến khác của môi trường cha vẫn được kế thừa. Muốn bắt đầu từ tập trống, dùng `env -i` và thêm lại các biến được phép.

### Bài 4 — Phân biệt PowerShell cha với tiến trình con

Một script PowerShell đang có `$env:APP_MODE = 'development'`. Script dùng `ProcessStartInfo`, gọi `.EnvironmentVariables.Clear()` rồi thêm `APP_MODE='test'` và khởi chạy chương trình mới.

**Câu hỏi:** Chương trình con sẽ nhận `APP_MODE` nào? Sau khi chương trình con kết thúc, PowerShell cha có tự đổi `APP_MODE` thành `test` không?

**Đáp án:** Chương trình con được yêu cầu nhận `APP_MODE=test`. PowerShell cha vẫn giữ `APP_MODE=development`, vì `.Clear()` và phép thêm biến chỉ thay đổi **cấu hình của tiến trình sắp tạo**, không sửa môi trường của tiến trình cha.

### Bài 5 — Chẩn đoán pipeline

```bash
env -i APP_MODE=demo /usr/bin/env | grep '^APP_MODE='
```

**Câu hỏi:** `grep` có tự nhận môi trường chỉ chứa `APP_MODE=demo` không?

**Đáp án:** Không. Bash cha tạo hai nhánh của pipeline, nên `grep` được khởi chạy riêng và thường kế thừa môi trường của Bash cha. Nó chỉ **đọc dữ liệu stdout** từ tiến trình `env` ở vế trái; dữ liệu pipeline không phải tập biến môi trường của `grep`.

### Bài 6 — Thiết kế môi trường cho chương trình build

Một công cụ build cần tìm trình biên dịch ở `/opt/toolchain/bin`, ghi file tạm và chạy trong chế độ test. Bạn sẽ bắt đầu từ những biến nào?

**Gợi ý đáp án:** Xác định executable đích và các phụ thuộc, thêm `PATH` chứa `/opt/toolchain/bin` cùng các thư mục hệ thống cần thiết, chọn thư mục tạm theo hợp đồng của công cụ (nếu cần), và thêm `APP_MODE=test` hoặc biến cấu hình tương ứng. Cố định locale nếu đầu ra test phụ thuộc locale. Chạy thử, đọc stderr và mã thoát rồi mới bổ sung biến khác, thay vì kế thừa toàn bộ môi trường cá nhân.

## 15. Ghi nhớ

- **Môi trường tiến trình** là tập các cặp tên–giá trị mà chương trình nhận khi được tạo; tiến trình con thường kế thừa một bản sao từ cha.
- **`env -i`** tạo một môi trường bắt đầu trống cho lần chạy lệnh trên Unix; `env -u` chỉ bỏ tên được chỉ định. Hai cơ chế này không đồng nghĩa với `export` hoặc `unset` trong phiên shell.
- **PowerShell:** Gán `$env:NAME` thay đổi môi trường của tiến trình PowerShell hiện tại; muốn chỉ kiểm soát một lần gọi, dùng launcher có môi trường tiến trình con riêng như `ProcessStartInfo` với bước `EnvironmentVariables.Clear()`.
- **Tập biến tối thiểu phụ thuộc chương trình:** `PATH`, locale, home, temp, thư mục Windows, proxy và cấu hình ứng dụng chỉ nên xuất hiện khi có nhu cầu rõ ràng.
- **Môi trường không phải sandbox** và không thay thế quyền hệ thống, quoting, kiểm soát đối số, quản lý bí mật hay kiểm tra mã thoát. Hãy kiểm tra ngay tại tiến trình đích để bảo đảm script có thể tái hiện.
